from contextlib import asynccontextmanager
from hashlib import sha256
from fastapi import FastAPI, HTTPException
from app.schemas import TelemetryEvent, IngestResponse, TelemetryEventOut, TelemetrySummaryOut
from app.db import init_db, list_telemetry_events, record_telemetry_if_new, get_telemetry_summary
from fastapi import Query
from app import db
from app.db import check_db_health
import sqlite3

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield

app= FastAPI(
    title="Watertron Telemetry API",
    version = "0.1.0",
    lifespan = lifespan,
)


def _build_idempotency_key(event:TelemetryEvent)-> str:
    basis = event.event_id or f"{event.recorded_at.isoformat()} | {event.liters_delta}"
    raw = f"{event.profile}:{event.device_id}:{basis}"
    return sha256(raw.encode("utf-8")).hexdigest()

@app.get("/health")
def health_check():
    try:
        if not check_db_health():
            raise HTTPException(status_code=503, detail="database unavailable")
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail="database unavailable") from exc
    return {"status": "ok"}

@app.post("/v1/telemetry", response_model=IngestResponse)
def ingest_telemetry(event:TelemetryEvent) -> IngestResponse:
    key = _build_idempotency_key(event)
    status = record_telemetry_if_new(
        event_key = key,
        device_id = event.device_id,
        profile = event.profile,
        source_type = event.source_type,
        recorded_at_iso = event.recorded_at.isoformat(),
        liters_delta = event.liters_delta,
        flow_lpm = event.flow_lpm,
        event_id = event.event_id
    )

    return IngestResponse(
        status = status,
        device_id = event.device_id,
        profile = event.profile,
        recorded_at = event.recorded_at,
        liters_delta = event.liters_delta
        )

@app.get("/v1/telemetry", response_model = list[TelemetryEventOut])
def get_telemetry(
    limit: int = Query(default=50, ge=1, le=500),
    device_id: str |None = None,
):
    return list_telemetry_events(limit=limit, device_id=device_id)

@app.get("/v1/telemetry/summary", response_model = TelemetrySummaryOut)
def telemetry_summary(device_id:str | None =None):
    return get_telemetry_summary(device_id=device_id)