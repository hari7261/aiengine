# AI Accounting Assistant Backend

![AI Accounting Assistant](assets/banner.svg)

[![CI](https://github.com/hari7261/aiengine/actions/workflows/ci.yml/badge.svg)](https://github.com/hari7261/aiengine/actions/workflows/ci.yml)

Version: `0.1.0`

Production-ready FastAPI backend for a WhatsApp/Telegram-style AI accounting assistant for Indian MSMEs such as kirana shops and small traders.

The assistant accepts plain chat messages like `paid 500 diesel`, `received 2000 from Ravi`, or invoice images, then records structured accounting transactions in PostgreSQL.

## What This Does

- Accepts Telegram webhook messages.
- Handles text and image inputs.
- Runs OCR for invoice images through a Tesseract provider.
- Parses transaction details into strict JSON.
- Uses deterministic parsing first and Gemini only as a fallback.
- Validates type, amount, and confidence before database writes.
- Stores users, businesses, transactions, and message audit rows.
- Sends confirmation or clarification responses.
- Supports Redis queue processing in production.
- Supports keyless local testing without Gemini, Telegram, Redis, or Docker.

## Architecture

```text
Telegram webhook
  -> FastAPI /webhook
  -> Redis queue
  -> worker
  -> OCR if image
  -> deterministic parser / Gemini fallback
  -> validation
  -> PostgreSQL write
  -> Telegram response
```

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Tech Stack

- FastAPI
- PostgreSQL
- Redis
- SQLAlchemy async ORM
- Gemini API through a pluggable LLM provider
- Tesseract through a pluggable OCR provider
- Telegram through a pluggable messaging provider
- Local/S3-compatible storage abstraction

## Project Structure

```text
app/
  api/          FastAPI routes
  core/         config and logging
  db/           async DB session, init, portable UUID type
  models/       SQLAlchemy models
  prompts/      LLM prompt templates
  schemas/      Pydantic request/response schemas
  services/     OCR, LLM, workflow, queue, messaging, repositories
  workers/      Redis worker
assets/         SVG banner
docs/           architecture notes
scripts/        setup and smoke-test scripts
tests/          unit and end-to-end tests
```

## Quick Start With Local PostgreSQL

Create `.env` from the example:

```powershell
Copy-Item .env.example .env
```

If PostgreSQL is running locally with `postgres/postgres`, create the app role and database:

```powershell
python scripts/setup_postgres.py
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Run the API:

```powershell
python -m uvicorn app.main:app --reload
```

Open:

```text
http://127.0.0.1:8000/docs
```

## Redis Worker

For production-style async processing, set `REDIS_URL` to a real Redis server and run:

```powershell
python -m app.workers.redis_worker
```

When `REDIS_URL=memory://local`, `/webhook` processes inline so the app remains testable without Redis.

## Keyless Local Test Mode

Use this when Gemini, Telegram, Redis, or Docker are unavailable:

```powershell
$env:DATABASE_URL="sqlite+aiosqlite:///./local_test.db"
$env:REDIS_URL="memory://local"
$env:GEMINI_API_KEY=""
$env:TELEGRAM_BOT_TOKEN=""
python scripts/local_smoke_test.py
python -m pytest -q
```

## PostgreSQL Smoke Test

```powershell
python scripts/postgres_smoke_test.py
```

This starts FastAPI on a temporary local port, sends a real HTTP request, and verifies the inserted PostgreSQL transaction.

## API Endpoints

- `GET /health`
- `POST /webhook`
- `POST /process-message`
- `GET /transactions?business_id=<uuid>`
- `GET /summary?business_id=<uuid>`

## Example Request

```powershell
Invoke-RestMethod http://127.0.0.1:8000/process-message -Method Post -ContentType "application/json" -Body '{
  "phone_number": "919999999999",
  "business_name": "Hariom Kirana",
  "text": "paid 500 diesel"
}'
```

Example response:

```json
{
  "status": "processed",
  "response": "Rs.500 diesel expense recorded.",
  "parsed_output": {
    "type": "expense",
    "amount": 500,
    "category": "diesel",
    "description": "paid 500 diesel",
    "confidence": 0.92,
    "gst_amount": null
  },
  "duplicate": false
}
```

## Environment Variables

```text
DATABASE_URL=postgresql+asyncpg://accounting:accounting@localhost:5432/accounting
REDIS_URL=redis://localhost:6379/0
GEMINI_API_KEY=
GEMINI_MODEL=gemini-1.5-flash
TELEGRAM_BOT_TOKEN=
STORAGE_DIR=storage
QUEUE_NAME=message_jobs
IDEMPOTENCY_WINDOW_SECONDS=300
```

## Validation Rules

Transactions are rejected when:

- `amount <= 0`
- `type` is not `sale`, `expense`, or `purchase`
- `confidence < 0.6`

Rejected messages are stored with `failed` status and receive a clarification response.

## Tests

```powershell
python -m compileall app tests scripts
python -m pytest -q
```

Current verified status:

```text
11 passed
```

## License

MIT License. See [LICENSE](LICENSE).
