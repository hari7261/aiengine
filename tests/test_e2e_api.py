import os
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_accounting.db"
os.environ["REDIS_URL"] = "memory://local"
os.environ["GEMINI_API_KEY"] = ""
os.environ["TELEGRAM_BOT_TOKEN"] = ""

from app.db.init_db import init_db  # noqa: E402
from app.db.session import AsyncSessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Business, Transaction  # noqa: E402


@pytest_asyncio.fixture(scope="module", autouse=True)
async def db_setup():
    db_path = Path("test_accounting.db")
    if db_path.exists():
        db_path.unlink()
    await init_db()
    yield
    if db_path.exists():
        db_path.unlink()


@pytest.mark.asyncio
async def test_process_message_writes_transaction_and_summary():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/process-message",
            json={
                "phone_number": "919999999999",
                "business_name": "Hariom Kirana",
                "text": "paid 500 diesel",
                "timestamp": 1000,
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "processed"
        assert payload["parsed_output"]["type"] == "expense"

        async with AsyncSessionLocal() as session:
            business = (
                await session.execute(select(Business).where(Business.name == "Hariom Kirana"))
            ).scalar_one()
            transactions = (
                await session.execute(select(Transaction).where(Transaction.business_id == business.id))
            ).scalars().all()

        assert len(transactions) == 1
        assert float(transactions[0].amount) == 500

        summary = await client.get(f"/summary?business_id={business.id}")
        assert summary.status_code == 200
        assert summary.json()["totals"]["expense"] == 500


@pytest.mark.asyncio
async def test_low_confidence_message_is_failed_not_inserted():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/process-message",
            json={
                "phone_number": "918888888888",
                "business_name": "Test Shop",
                "text": "500",
                "timestamp": 2000,
            },
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "failed"
    assert "understand" in payload["response"] or "clarify" in payload["response"]


@pytest.mark.asyncio
async def test_telegram_webhook_processes_inline_in_memory_mode():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/webhook",
            json={
                "update_id": 1,
                "message": {
                    "date": 4000,
                    "text": "received 2000 from Ravi",
                    "chat": {"id": 12345, "first_name": "Webhook Shop"},
                },
            },
        )

    assert response.status_code == 200
    assert response.json()["enqueued"] is False

    async with AsyncSessionLocal() as session:
        business = (
            await session.execute(select(Business).where(Business.name == "Webhook Shop"))
        ).scalar_one()
        transaction = (
            await session.execute(select(Transaction).where(Transaction.business_id == business.id))
        ).scalar_one()

    assert transaction.type.value == "sale"
    assert float(transaction.amount) == 2000
