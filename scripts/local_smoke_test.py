import asyncio
import os
import sys
from pathlib import Path

import httpx
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


async def main() -> None:
    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./local_test.db")
    os.environ.setdefault("REDIS_URL", "memory://local")
    os.environ.setdefault("GEMINI_API_KEY", "")
    os.environ.setdefault("TELEGRAM_BOT_TOKEN", "")

    from app.db.init_db import init_db
    from app.main import app

    db_path = Path("local_test.db")
    if db_path.exists():
        db_path.unlink()
    await init_db()

    config = uvicorn.Config(app, host="127.0.0.1", port=8765, log_level="warning")
    server = uvicorn.Server(config)
    server_task = asyncio.create_task(server.serve())
    await asyncio.sleep(1)

    try:
        async with httpx.AsyncClient(base_url="http://127.0.0.1:8765", timeout=5) as client:
            health = await client.get("/health")
            assert health.json() == {"status": "ok"}

            processed = await client.post(
                "/process-message",
                json={
                    "phone_number": "919999999999",
                    "business_name": "Local Smoke Kirana",
                    "text": "received 2000 from Ravi",
                    "timestamp": 3000,
                },
            )
            processed.raise_for_status()
            assert processed.json()["status"] == "processed"

        print("Local smoke test passed")
    finally:
        server.should_exit = True
        await server_task


if __name__ == "__main__":
    asyncio.run(main())
