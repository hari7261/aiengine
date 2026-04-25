import logging
import time

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.schemas.messages import ParsedTransaction, ProcessMessageRequest, ProcessMessageResponse
from app.services.idempotency import build_idempotency_key
from app.services.llm import TransactionParser
from app.services.ocr import OcrProvider, TesseractOcrProvider
from app.services.queue import RedisQueue
from app.services.repositories import (
    create_message,
    create_transaction,
    get_or_create_business,
    get_or_create_user,
)
from app.services.response_generator import clarification_message, confirmation_message, duplicate_message
from app.services.storage import LocalStorage
from app.services.validation import validate_transaction

logger = logging.getLogger(__name__)


class AccountingWorkflow:
    def __init__(
        self,
        parser: TransactionParser | None = None,
        ocr_provider: OcrProvider | None = None,
        queue: RedisQueue | None = None,
    ) -> None:
        self.settings = get_settings()
        self.parser = parser or TransactionParser()
        self.ocr_provider = ocr_provider or TesseractOcrProvider()
        self.queue = queue or RedisQueue()
        self.storage = LocalStorage()

    async def process(self, session: AsyncSession, request: ProcessMessageRequest) -> ProcessMessageResponse:
        try:
            user = await get_or_create_user(session, request.phone_number)
            business = await get_or_create_business(session, user, request.business_name)
            raw_input = await self._raw_input(request)
            logger.info("raw input user=%s raw=%s", user.id, raw_input)

            idempotency_key = build_idempotency_key(
                raw_input,
                request.timestamp or int(time.time()),
                self.settings.idempotency_window_seconds,
            )
            try:
                duplicate = await self.queue.mark_duplicate_if_exists(
                    idempotency_key,
                    self.settings.idempotency_window_seconds,
                )
            except Exception:
                logger.exception("idempotency check failed; continuing without duplicate guard")
                duplicate = False
            if duplicate:
                await create_message(session, user.id, raw_input, "processed", {"duplicate": True})
                await session.commit()
                return ProcessMessageResponse(status="processed", response=duplicate_message(), duplicate=True)

            parse_result = await self.parser.parse(raw_input)
            parsed = parse_result.parsed
            logger.info("parsed json source=%s parsed=%s", parse_result.source, parsed.model_dump())
            validation = validate_transaction(parsed)
            logger.info("validation result ok=%s reason=%s", validation.ok, validation.reason)

            if not validation.ok:
                await create_message(session, user.id, raw_input, "failed", parsed.model_dump())
                await session.commit()
                return ProcessMessageResponse(
                    status="failed",
                    response=clarification_message(validation.reason),
                    parsed_output=parsed,
                )

            await self._execute_flow(session, business.id, parsed)
            await create_message(session, user.id, raw_input, "processed", parsed.model_dump())
            await session.commit()
            logger.info("db write status=success business=%s", business.id)
            return ProcessMessageResponse(
                status="processed",
                response=confirmation_message(parsed),
                parsed_output=parsed,
            )
        except Exception:
            logger.exception("processing failed")
            await session.rollback()
            raw_input = request.text or request.image_url or ""
            try:
                async with session.begin():
                    user = await get_or_create_user(session, request.phone_number)
                    await create_message(session, user.id, raw_input, "failed", None)
            except Exception:
                logger.exception("failed message persistence failed")
            return ProcessMessageResponse(
                status="failed",
                response="Something went wrong while recording this. Please try again.",
            )

    async def _execute_flow(self, session: AsyncSession, business_id, parsed: ParsedTransaction) -> None:
        await create_transaction(session, business_id, parsed)

    async def _raw_input(self, request: ProcessMessageRequest) -> str:
        parts = []
        if request.text:
            parts.append(request.text)
        if request.image_url:
            image_path = await self._download_image(request.image_url)
            ocr_result = await self.ocr_provider.extract_text(image_path)
            parts.append(ocr_result.text)
            if ocr_result.low_confidence:
                parts.append("[low confidence OCR]")
        return " ".join(part for part in parts if part).strip()

    async def _download_image(self, image_url: str):
        if image_url.startswith("data:image/"):
            return await self.storage.save_base64_image(image_url)
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(image_url)
            response.raise_for_status()
        path = self.settings.storage_dir / f"{int(time.time() * 1000)}.jpg"
        path.write_bytes(response.content)
        return path
