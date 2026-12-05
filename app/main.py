from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from app.analyzer import run_qc_analysis
from app.database import get_duckdb, get_sqlite, init_databases, prune_old_data
from app.ingest import ingest_batch
from app.schemas import BatchIngestResult, TelemetryBatchIn
from app.simulator import generate_telemetry_batch

BASE_DIR = Path(__file__).resolve().parent.parent
app = FastAPI(title="SignalPulse QC", version="0.1.0")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

@app.on_event("startup")
def on_startup():
    init_databases()
    prune_old_data()

@app.post("/api/v1/telemetry/batch", response_model=BatchIngestResult)
def post_telemetry_batch(payload: TelemetryBatchIn, analyze: bool = True):
    res = ingest_batch(payload.events)
    if analyze: run_qc_analysis()
    return res

@app.post("/api/v1/simulate")
def post_simulate(count: int = Query(default=100, ge=1, le=5000), anomaly_rate: float = Query(default=0.25, ge=0.0, le=1.0), malformed_rate: float = Query(default=0.05, ge=0.0, le=1.0)):
    batch = generate_telemetry_batch(count=count, anomaly_rate=anomaly_rate, malformed_rate=malformed_rate)
    ing = ingest_batch(batch)
    ana = run_qc_analysis()
    return {"ingestion": ing.model_dump(), "analysis": ana}

@app.post("/api/v1/analyze")
def post_analyze(limit_per_channel: int = Query(default=200, ge=10, le=2000)):
    return run_qc_analysis(limit_per_channel=limit_per_channel)

@app.get("/api/v1/metrics/overview")
def get_metrics_overview():
    with get_duckdb() as dconn:
        total_ev = dconn.execute("SELECT COUNT(*) FROM telemetry_events").fetchone()[0]
        quar_ev = dconn.execute("SELECT COUNT(*) FROM quarantine_events").fetchone()[0]
        ch_stats = dconn.execute("SELECT channel_id, COUNT(*) AS events, ROUND(AVG(bitrate_kbps), 1) AS avg_bitrate, ROUND(AVG(rebuffer_ratio), 4) AS avg_rebuffer, ROUND(AVG(error_rate_pct), 3) AS avg_err, ROUND(AVG(lufs), 2) AS avg_lufs, ROUND(AVG(ABS(sync_drift_ms)), 1) AS avg_drift_ms, SUM(active_viewers) AS total_viewers FROM telemetry_events GROUP BY channel_id ORDER BY channel_id").fetchall()
    sconn = get_sqlite()
    try:
        open_inc = sconn.execute("SELECT COUNT(*) AS c FROM incidents WHERE status=?", ("OPEN",)).fetchone()["c"]
        resolved_inc = sconn.execute("SELECT COUNT(*) AS c FROM incidents WHERE status=?", ("RESOLVED",)).fetchone()["c"]
    finally: sconn.close()
    channels = [{"channel_id": r[0], "events": r[1], "avg_bitrate": r[2], "avg_rebuffer": r[3], "avg_err": r[4], "avg_lufs": r[5], "avg_drift_ms": r[6], "total_viewers": r[7]} for r in ch_stats]
    return {"total_events": total_ev, "quarantined_events": quar_ev, "open_incidents": open_inc, "resolved_incidents": resolved_inc, "channels": channels}

@app.get("/api/v1/incidents")
def list_incidents(status: str | None = None, limit: int = Query(default=100, ge=1, le=500)):
    sconn = get_sqlite()
    try:
        if status:
            rows = sconn.execute("SELECT * FROM incidents WHERE status=? ORDER BY id DESC LIMIT ?", (status.upper(), limit)).fetchall()
        else:
            rows = sconn.execute("SELECT * FROM incidents ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally: sconn.close()

@app.post("/api/v1/incidents/{incident_id}/resolve")
def resolve_incident(incident_id: int):
    now_iso = datetime.now(timezone.utc).isoformat()
    sconn = get_sqlite()
    try:
        cur = sconn.execute("UPDATE incidents SET status=?, updated_at=? WHERE id=?", ("RESOLVED", now_iso, incident_id))
        sconn.commit()
        if cur.rowcount == 0: raise HTTPException(status_code=404, detail="Incident not found")
        row = sconn.execute("SELECT * FROM incidents WHERE id=?", (incident_id,)).fetchone()
        return dict(row)
    finally: sconn.close()

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    overview = get_metrics_overview()
    incidents = list_incidents(limit=50)
    return templates.TemplateResponse(request, "dashboard.html", {"overview": overview, "incidents": incidents})


@app.get("/api/v1/quarantine")
def list_quarantine(limit: int = Query(default=50, ge=1, le=500)):
    with get_duckdb() as dconn:
        cur = dconn.execute("SELECT * FROM quarantine_events LIMIT ?", [limit])
        cols = [c[0] for c in cur.description]
        rows = cur.fetchall()
    out = []
    for r in rows:
        d = dict(zip(cols, r))
        out.append({"quarantine_id": str(d.get("quarantine_id") or d.get("id") or ""), "event_ts": str(d.get("event_ts") or d.get("created_at") or ""), "channel_id": str(d.get("channel_id") or ""), "reason": str(d.get("reason") or d.get("error_reason") or ""), "raw_payload": str(d.get("raw_payload") or d.get("payload") or d)})
    return out
