from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ParsedTransaction(BaseModel):
    type: str
    amount: float
    category: str
    description: str
    confidence: float = Field(ge=0, le=1)
    gst_amount: float | None = None


class ProcessMessageRequest(BaseModel):
    phone_number: str = Field(min_length=3, max_length=32)
    business_name: str = Field(default="Default Business", min_length=1, max_length=120)
    text: str | None = None
    image_url: str | None = None
    telegram_chat_id: str | None = None
    timestamp: int | None = None


class ProcessMessageResponse(BaseModel):
    status: str
    response: str
    parsed_output: ParsedTransaction | None = None
    duplicate: bool = False


class TelegramWebhookResponse(BaseModel):
    enqueued: bool
    job_id: str | None = None


class TransactionOut(BaseModel):
    id: UUID
    business_id: UUID
    type: str
    amount: float
    category: str
    description: str
    gst_amount: float | None
    created_at: str


class SummaryOut(BaseModel):
    business_id: UUID
    totals: dict[str, float]


class TelegramUpdate(BaseModel):
    update_id: int | None = None
    message: dict[str, Any] | None = None
    edited_message: dict[str, Any] | None = None
