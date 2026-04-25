import asyncio
import logging

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import AsyncSessionLocal
from app.schemas.messages import ProcessMessageRequest
from app.services.messaging import TelegramMessagingProvider
from app.services.queue import RedisQueue
from app.services.workflow import AccountingWorkflow

logger = logging.getLogger(__name__)


async def handle_job(queue: RedisQueue, workflow: AccountingWorkflow, job) -> None:
    settings = get_settings()
    try:
        request = ProcessMessageRequest(
            phone_number=job.phone_number,
            business_name=job.business_name,
            text=job.text,
            image_url=job.image_url,
            telegram_chat_id=job.telegram_chat_id,
            timestamp=job.timestamp,
        )
        async with AsyncSessionLocal() as session:
            result = await workflow.process(session, request)
        if job.telegram_chat_id:
            await TelegramMessagingProvider().send_message(job.telegram_chat_id, result.response)
    except Exception:
        logger.exception("job failed job_id=%s attempts=%s", job.job_id, job.attempts)
        job.attempts += 1
        if job.attempts < settings.worker_max_retries:
            await queue.enqueue(job)
        else:
            logger.error("job exhausted retries job_id=%s", job.job_id)


async def main() -> None:
    configure_logging()
    queue = RedisQueue()
    workflow = AccountingWorkflow(queue=queue)
    logger.info("worker started")
    try:
        while True:
            job = await queue.pop(timeout=5)
            if not job:
                continue
            await handle_job(queue, workflow, job)
    finally:
        await queue.close()


if __name__ == "__main__":
    asyncio.run(main())
