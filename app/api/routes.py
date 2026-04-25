import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.config import get_settings
from app.schemas.messages import (
    ProcessMessageRequest,
    ProcessMessageResponse,
    SummaryOut,
    TelegramWebhookResponse,
    TransactionOut,
)
from app.services.messaging import extract_telegram_message
from app.services.messaging import TelegramMessagingProvider
from app.services.queue import MessageJob, RedisQueue
from app.services.repositories import list_transactions, summarize_transactions
from app.services.workflow import AccountingWorkflow

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/webhook", response_model=TelegramWebhookResponse)
async def webhook(update: dict, session: AsyncSession = Depends(get_db)) -> TelegramWebhookResponse:
    try:
        incoming = await extract_telegram_message(update)
        if not incoming or not (incoming.text or incoming.image_url):
            return TelegramWebhookResponse(enqueued=False)
        settings = get_settings()
        if settings.redis_url.startswith("memory://"):
            queue = RedisQueue()
            workflow = AccountingWorkflow(queue=queue)
            result = await workflow.process(
                session,
                ProcessMessageRequest(
                    phone_number=incoming.phone_number,
                    business_name=incoming.business_name,
                    text=incoming.text,
                    image_url=incoming.image_url,
                    telegram_chat_id=incoming.chat_id,
                    timestamp=incoming.timestamp,
                ),
            )
            if incoming.chat_id:
                await TelegramMessagingProvider().send_message(incoming.chat_id, result.response)
            await queue.close()
            return TelegramWebhookResponse(enqueued=False, job_id=None)
        job = MessageJob(
            phone_number=incoming.phone_number,
            business_name=incoming.business_name,
            text=incoming.text,
            image_url=incoming.image_url,
            telegram_chat_id=incoming.chat_id,
            timestamp=incoming.timestamp,
        )
        queue = RedisQueue()
        job_id = await queue.enqueue(job)
        await queue.close()
        return TelegramWebhookResponse(enqueued=True, job_id=job_id)
    except Exception:
        logger.exception("webhook failed")
        return TelegramWebhookResponse(enqueued=False)


@router.post("/process-message", response_model=ProcessMessageResponse)
async def process_message(
    request: ProcessMessageRequest,
    session: AsyncSession = Depends(get_db),
) -> ProcessMessageResponse:
    queue = RedisQueue()
    workflow = AccountingWorkflow(queue=queue)
    try:
        return await workflow.process(session, request)
    except Exception:
        logger.exception("process-message failed")
        return ProcessMessageResponse(
            status="failed",
            response="Something went wrong while recording this. Please try again.",
        )
    finally:
        await queue.close()


@router.get("/transactions", response_model=list[TransactionOut])
async def get_transactions(
    business_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> list[TransactionOut]:
    try:
        rows = await list_transactions(session, business_id)
        return [
            TransactionOut(
                id=row.id,
                business_id=row.business_id,
                type=row.type.value,
                amount=float(row.amount),
                category=row.category,
                description=row.description,
                gst_amount=float(row.gst_amount) if row.gst_amount is not None else None,
                created_at=row.created_at.isoformat(),
            )
            for row in rows
        ]
    except Exception as exc:
        logger.exception("transactions query failed")
        raise HTTPException(status_code=500, detail="Unable to fetch transactions") from exc


@router.get("/summary", response_model=SummaryOut)
async def get_summary(
    business_id: UUID,
    session: AsyncSession = Depends(get_db),
) -> SummaryOut:
    try:
        totals = await summarize_transactions(session, business_id)
        return SummaryOut(business_id=business_id, totals=totals)
    except Exception as exc:
        logger.exception("summary query failed")
        raise HTTPException(status_code=500, detail="Unable to fetch summary") from exc
