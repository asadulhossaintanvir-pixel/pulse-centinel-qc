from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator

class TelemetryEventIn(BaseModel):
    event_id: str = Field(..., min_length=3, max_length=128)
    event_ts: datetime
    channel_id: str = Field(..., min_length=1, max_length=64)
    region: str = Field(default="GLOBAL", min_length=1, max_length=64)
    device_type: Literal["WEB", "MOBILE", "TV", "STB", "ENCODER"] = "WEB"
    source_frames: int = Field(..., ge=0)
    delivered_frames: int = Field(..., ge=0)
    bitrate_kbps: float = Field(..., ge=0.0)
    rebuffer_ratio: float = Field(..., ge=0.0, le=1.0)
    error_rate_pct: float = Field(..., ge=0.0, le=100.0)
    lufs: float = Field(..., ge=-70.0, le=5.0)
    sync_drift_ms: float = Field(..., ge=-5000.0, le=5000.0)
    active_viewers: int = Field(default=0, ge=0)

    @field_validator("delivered_frames")
    @classmethod
    def check_frames(cls, v: int, info) -> int:
        src = info.data.get("source_frames")
        if src is not None and v > src:
            raise ValueError("delivered_frames cannot exceed source_frames")
        return v

class TelemetryBatchIn(BaseModel):
    events: list[dict[str, Any]] = Field(..., min_length=1, max_length=5000)

class QuarantineRecord(BaseModel):
    quarantine_id: str
    ingested_at: datetime
    raw_payload: str
    rejection_reason: str
    channel_id: str | None = None

class BatchIngestResult(BaseModel):
    accepted_count: int
    quarantined_count: int
    quarantine_samples: list[dict[str, Any]]