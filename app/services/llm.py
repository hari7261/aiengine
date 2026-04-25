import json
import re
from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.schemas.messages import ParsedTransaction


AMOUNT_RE = re.compile(r"(?P<num>\d+(?:\.\d+)?)\s*(?P<unit>k|K|thousand|lakh|lac)?")


@dataclass(frozen=True)
class ParseResult:
    parsed: ParsedTransaction
    source: str


class LlmProvider:
    async def parse_transaction(self, text: str) -> ParsedTransaction:
        raise NotImplementedError


def _amount_from_text(text: str) -> float | None:
    match = AMOUNT_RE.search(text.replace(",", ""))
    if not match:
        return None
    amount = float(match.group("num"))
    unit = (match.group("unit") or "").lower()
    if unit in {"k", "thousand"}:
        amount *= 1000
    if unit in {"lakh", "lac"}:
        amount *= 100000
    return amount


def deterministic_parse(text: str) -> ParsedTransaction | None:
    lowered = text.lower()
    amount = _amount_from_text(lowered)
    if amount is None:
        return None

    expense_words = {"paid", "diya", "diesel", "rent", "salary", "transport", "fuel", "expense"}
    sale_words = {"received", "mila", "sold", "sale", "customer", "from"}
    purchase_words = {"bought", "purchase", "maal", "goods", "stock", "inventory", "supplier"}

    scores = {
        "expense": sum(word in lowered for word in expense_words),
        "sale": sum(word in lowered for word in sale_words),
        "purchase": sum(word in lowered for word in purchase_words),
    }
    tx_type = max(scores, key=scores.get)
    confidence = 0.92 if scores[tx_type] >= 2 else 0.7 if scores[tx_type] == 1 else 0.45

    category = "general"
    for candidate in ["diesel", "fuel", "transport", "rent", "salary", "goods", "stock"]:
        if candidate in lowered:
            category = "goods" if candidate == "stock" else candidate
            break
    if tx_type == "sale" and category == "general":
        category = "sales"
    if tx_type == "purchase" and category == "general":
        category = "goods"

    return ParsedTransaction(
        type=tx_type,
        amount=amount,
        category=category,
        description=text.strip(),
        confidence=confidence,
    )


class GeminiLlmProvider(LlmProvider):
    def __init__(self) -> None:
        self.settings = get_settings()

    async def parse_transaction(self, text: str) -> ParsedTransaction:
        if not self.settings.gemini_api_key:
            parsed = deterministic_parse(text)
            if parsed:
                return parsed
            return ParsedTransaction(
                type="expense",
                amount=0,
                category="unknown",
                description=text,
                confidence=0.0,
            )

        prompt = (
            "Return only valid JSON with keys type, amount, category, description, confidence, gst_amount. "
            "type must be one of expense, sale, purchase. If unsure lower confidence. Input: "
            f"{text}"
        )
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
        )
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.post(url, json={"contents": [{"parts": [{"text": prompt}]}]})
            response.raise_for_status()
            payload = response.json()
        raw = payload["candidates"][0]["content"]["parts"][0]["text"].strip()
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return ParsedTransaction.model_validate(json.loads(raw))


class TransactionParser:
    def __init__(self, llm_provider: LlmProvider | None = None) -> None:
        self.llm_provider = llm_provider or GeminiLlmProvider()

    async def parse(self, text: str) -> ParseResult:
        parsed = deterministic_parse(text)
        if parsed and parsed.confidence >= 0.6:
            return ParseResult(parsed=parsed, source="deterministic")
        return ParseResult(parsed=await self.llm_provider.parse_transaction(text), source="llm")
