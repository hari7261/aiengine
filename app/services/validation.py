from dataclasses import dataclass

from app.schemas.messages import ParsedTransaction

VALID_TYPES = {"sale", "expense", "purchase"}


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    reason: str | None = None


def validate_transaction(parsed: ParsedTransaction) -> ValidationResult:
    if parsed.type not in VALID_TYPES:
        return ValidationResult(False, "unsupported type")
    if parsed.amount <= 0:
        return ValidationResult(False, "amount must be greater than zero")
    if parsed.confidence < 0.6:
        return ValidationResult(False, "low confidence")
    return ValidationResult(True)
