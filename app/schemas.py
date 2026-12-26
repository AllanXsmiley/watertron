from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator 

ProfileType = Literal["domestic", "farm"]
SourceType = Literal[
    "photo_ocr",
    "acoustic_check",
    "csv_import",
    "simulated_stream",
    "iot_sensor"
]
 
class TelemetryEvent(BaseModel):
    model_config = ConfigDict(str_strip_whitespace = True)
    device_id: str = Field(...,min_length=2, max_length=64, pattern = r"^[A-Za-z0-9_-]+$")
    recorded_at: datetime
    liters_delta: float = Field(...,ge=0.0, le=1_000_000.0)
    flow_lpm: float | None = Field(default=None, ge=0.0, le=10_000.0)
    source_type: SourceType
    profile: ProfileType
    event_id: str | None = Field(default=None, max_length=128)

    @field_validator("recorded_at")
    @classmethod
    def ensure_utc(cls, value:datetime)-> datetime:
        if value.tzinfo is None:
            raise ValueError("recorded at must include timezone info(prefer UTC)")
        return value.astimezone(timezone.utc)

class IngestResponse(BaseModel):
    status: Literal["accepted", "duplicate"]
    device_id: str
    profile: ProfileType
    recorded_at: datetime
    liters_delta: float

class TelemetryEventOut(BaseModel):
    model_config = ConfigDict(from_attributes = True)
    
    event_key: str
    device_id: str
    profile: str
    source_type: str
    recorded_at: str
    liters_delta: float
    flow_lpm: float | None = None
    event_id: str | None = None

class TelemetrySummaryOut(BaseModel):
    device_id : str | None = None
    event_count: int
    total_liters: float