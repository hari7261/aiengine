# Architecture

This backend is a modular monolith. It keeps deployment simple while isolating external providers behind small interfaces.

## Runtime Flow

1. Telegram sends an update to `POST /webhook`.
2. The webhook extracts text or image metadata.
3. In production Redis mode, the message is enqueued for the worker.
4. The worker downloads images when needed and runs OCR.
5. Text is parsed deterministically first, then Gemini is used only when confidence is low.
6. The validation layer rejects invalid type, non-positive amount, or confidence below `0.6`.
7. The workflow writes a transaction and message audit row to PostgreSQL.
8. The messaging provider sends a confirmation or clarification reply.

## Design Principles

- Deterministic-first parsing for predictable MSME transaction phrases.
- LLM usage is pluggable and optional.
- OCR is pluggable and returns confidence metadata.
- Messaging is abstracted so WhatsApp can be added later.
- PostgreSQL is the production database.
- Redis is the production queue and idempotency cache.
- `memory://local` exists only for keyless local smoke testing.

## Core Tables

- `users`: chat user identity.
- `businesses`: one or more businesses per user.
- `transactions`: validated sales, expenses, and purchases.
- `messages`: audit log of raw and parsed input.
