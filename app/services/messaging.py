import logging
from dataclasses import dataclass

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IncomingMessage:
    phone_number: str
    business_name: str
    text: str | None = None
    image_url: str | None = None
    chat_id: str | None = None
    timestamp: int | None = None


class MessagingProvider:
    async def send_message(self, recipient_id: str, text: str) -> None:
        raise NotImplementedError


class TelegramMessagingProvider(MessagingProvider):
    def __init__(self) -> None:
        self.settings = get_settings()

    async def send_message(self, recipient_id: str, text: str) -> None:
        if not self.settings.telegram_bot_token:
            logger.info("telegram token missing, response not sent recipient=%s text=%s", recipient_id, text)
            return
        url = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}/sendMessage"
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(url, json={"chat_id": recipient_id, "text": text})
            response.raise_for_status()

    async def download_file_url(self, file_id: str) -> str | None:
        if not self.settings.telegram_bot_token:
            return None
        base = f"https://api.telegram.org/bot{self.settings.telegram_bot_token}"
        async with httpx.AsyncClient(timeout=10) as client:
            meta = await client.get(f"{base}/getFile", params={"file_id": file_id})
            meta.raise_for_status()
            file_path = meta.json()["result"]["file_path"]
        return f"https://api.telegram.org/file/bot{self.settings.telegram_bot_token}/{file_path}"


async def extract_telegram_message(update: dict) -> IncomingMessage | None:
    message = update.get("message") or update.get("edited_message") or {}
    chat = message.get("chat") or {}
    chat_id = str(chat.get("id")) if chat.get("id") is not None else None
    if not chat_id:
        return None

    text = message.get("text") or message.get("caption")
    phone_number = str(chat.get("id"))
    business_name = chat.get("title") or chat.get("first_name") or "Telegram Business"
    image_url = None
    photos = message.get("photo") or []
    if photos:
        largest = photos[-1]
        image_url = await TelegramMessagingProvider().download_file_url(largest["file_id"])

    return IncomingMessage(
        phone_number=phone_number,
        business_name=business_name,
        text=text,
        image_url=image_url,
        chat_id=chat_id,
        timestamp=message.get("date"),
    )
