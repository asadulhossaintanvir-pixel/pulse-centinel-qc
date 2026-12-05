import json, uuid
from datetime import datetime, timezone
from pydantic import ValidationError
from app.database import get_duckdb
from app.schemas import BatchIngestResult, TelemetryEventIn

def ingest_batch(raw_events: list[dict]) -> BatchIngestResult:
    ingested_at = datetime.now(timezone.utc)
    valid_rows, quarantine_rows, samples = [], [], []
    for raw in raw_events:
        ch = str(raw.get("channel_id")) if raw.get("channel_id") is not None else None
        try:
            ev = TelemetryEventIn.model_validate(raw)
            valid_rows.append((ev.event_id, ingested_at, ev.event_ts, ev.channel_id, ev.region, ev.device_type, ev.source_frames, ev.delivered_frames, ev.bitrate_kbps, ev.rebuffer_ratio, ev.error_rate_pct, ev.lufs, ev.sync_drift_ms, ev.active_viewers))
        except ValidationError as exc:
            qid = f"Q-{uuid.uuid4().hex[:12]}"
            reason = exc.errors()[0].get("msg", "validation error") if exc.errors() else "validation error"
            quarantine_rows.append((qid, ingested_at, json.dumps(raw, default=str), reason, ch))
            if len(samples) < 5:
                samples.append({"quarantine_id": qid, "channel_id": ch, "reason": reason})
    with get_duckdb() as dconn:
        if valid_rows:
            dconn.executemany("INSERT OR REPLACE INTO telemetry_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", valid_rows)
        if quarantine_rows:
            dconn.executemany("INSERT INTO quarantine_events VALUES (?,?,?,?,?)", quarantine_rows)
    return BatchIngestResult(accepted_count=len(valid_rows), quarantined_count=len(quarantine_rows), quarantine_samples=samples)
