import json, sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
import duckdb

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config" / "thresholds.json"
DUCKDB_PATH = BASE_DIR / "data" / "telemetry.duckdb"
SQLITE_PATH = BASE_DIR / "data" / "state.db"

def load_config() -> dict:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)

def get_duckdb():
    conn = duckdb.connect(str(DUCKDB_PATH))
    conn.execute("""CREATE TABLE IF NOT EXISTS telemetry_events (event_id VARCHAR PRIMARY KEY, ingested_at TIMESTAMP, event_ts TIMESTAMP, channel_id VARCHAR, region VARCHAR, device_type VARCHAR, source_frames BIGINT, delivered_frames BIGINT, bitrate_kbps DOUBLE, rebuffer_ratio DOUBLE, error_rate_pct DOUBLE, lufs DOUBLE, sync_drift_ms DOUBLE, active_viewers BIGINT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS quarantine_events (quarantine_id VARCHAR PRIMARY KEY, ingested_at TIMESTAMP, raw_payload VARCHAR, rejection_reason VARCHAR, channel_id VARCHAR)""")
    return conn

def get_sqlite():
    conn = sqlite3.connect(str(SQLITE_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("""CREATE TABLE IF NOT EXISTS incidents (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, channel_id TEXT NOT NULL, metric_name TEXT NOT NULL, severity TEXT NOT NULL, metric_value REAL NOT NULL, baseline_value REAL NOT NULL, zscore REAL, message TEXT NOT NULL, status TEXT NOT NULL DEFAULT "OPEN")""")
    conn.execute("""CREATE TABLE IF NOT EXISTS shift_reports (id INTEGER PRIMARY KEY AUTOINCREMENT, generated_at TEXT NOT NULL, window_hours INTEGER NOT NULL, total_events INTEGER NOT NULL, quarantined_events INTEGER NOT NULL, open_incidents INTEGER NOT NULL, summary_json TEXT NOT NULL)""")
    conn.commit()
    return conn

def prune_old_data(retention_days=None, max_db_mb=None) -> dict:
    cfg = load_config()
    days = retention_days if retention_days is not None else int(cfg.get("retention_days", 7))
    cap_mb = max_db_mb if max_db_mb is not None else int(cfg.get("max_duckdb_mb", 2048))
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    deleted_rows = 0
    with get_duckdb() as dconn:
        res = dconn.execute(f"SELECT COUNT(*) FROM telemetry_events WHERE event_ts < ?", [cutoff]).fetchone()
        deleted_rows = int(res[0]) if res else 0
        if deleted_rows > 0:
            dconn.execute(f"DELETE FROM telemetry_events WHERE event_ts < ?", [cutoff])
            dconn.execute("CHECKPOINT;")
    size_mb = round(DUCKDB_PATH.stat().st_size / (1024 * 1024), 2) if DUCKDB_PATH.exists() else 0.0
    return {"cutoff_utc": cutoff.isoformat(), "pruned_rows": deleted_rows, "duckdb_size_mb": size_mb, "cap_mb": cap_mb}

def init_databases() -> dict:
    sconn = get_sqlite()
    sconn.close()
    with get_duckdb() as dconn:
        tables = [r[0] for r in dconn.execute("SHOW TABLES").fetchall()]
    return {"duckdb_tables": tables, "sqlite_ready": SQLITE_PATH.exists(), "duckdb_ready": DUCKDB_PATH.exists()}