import asyncio
import sys
import time
from pathlib import Path

import httpx
import uvicorn
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


async def main() -> None:
    from app.db.init_db import init_db
    from app.db.session import AsyncSessionLocal
    from app.main import app
    from app.models import Business, Transaction

    await init_db()

    config = uvicorn.Config(app, host="127.0.0.1", port=8766, log_level="warning")
    server = uvicorn.Server(config)
    server_task = asyncio.create_task(server.serve())
    await asyncio.sleep(1)

    unique_amount = int(time.time()) % 10000 + 100
    business_name = f"Postgres Smoke Shop {unique_amount}"

    try:
        async with httpx.AsyncClient(base_url="http://127.0.0.1:8766", timeout=8) as client:
            health = await client.get("/health")
            assert health.status_code == 200
            assert health.json() == {"status": "ok"}

            processed = await client.post(
                "/process-message",
                json={
                    "phone_number": "919000000000",
                    "business_name": business_name,
                    "text": f"paid {unique_amount} diesel",
                    "timestamp": int(time.time()),
                },
            )
            processed.raise_for_status()
            payload = processed.json()
            assert payload["status"] == "processed"
            assert payload["parsed_output"]["type"] == "expense"

        async with AsyncSessionLocal() as session:
            business = (
                await session.execute(select(Business).where(Business.name == business_name))
            ).scalar_one()
            transaction = (
                await session.execute(select(Transaction).where(Transaction.business_id == business.id))
            ).scalar_one()
            assert float(transaction.amount) == unique_amount
            assert transaction.type.value == "expense"

        print("Postgres smoke test passed")
    finally:
        server.should_exit = True
        await server_task


if __name__ == "__main__":
    asyncio.run(main())
