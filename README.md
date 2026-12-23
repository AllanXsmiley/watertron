# Watertron v0.1

[![Run Tests](https://github.com/AllanXsmiley/watertron/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/AllanXsmiley/watertron/actions/workflows/tests.yml)

A small FastAPI + SQLite service for ingesting water telemetry without duplicates and reading stored events back.

## Endpoints
- `POST /v1/telemetry` — validates a reading and ignores duplicates using an event key.
- `GET /v1/telemetry` — fetches stored rows from SQLite (with optional `limit` and `device_id`).

## What Tripped Me Up Building v0.1
- **Liters vs. litres:** A spelling mismatch between my response code and schema caused a `500` error.
- **Test folder placement:** Putting tests inside `app/tests/` broke imports; moving them to `tests/` and running `python -m pytest -v` fixed it.
- **Payload values:** My first test payloads used values outside the allowed `Literal` choices (`domestic`/`farm`, `iot_sensor`, etc.), giving `422`.
- **DB bleed in tests:** Default `db_path=DB_PATH` arguments locked onto `watertron.db` at import time until we routed writes through `get_connection()` and swapped `DB_PATH` during tests.

## Run
```powershell
uvicorn app.main:app --reload
python -m pytest -v
