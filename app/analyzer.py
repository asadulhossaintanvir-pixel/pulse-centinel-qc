from datetime import datetime, timezone
import math
from app.database import get_duckdb, get_sqlite, load_config

def run_qc_analysis(limit_per_channel: int = 200) -> dict:
    cfg = load_config()
    sla = cfg.get("sla", {})
    win = int(cfg.get("zscore_window", 20))
    z_warn = float(cfg.get("zscore_warning", 2.5))
    z_crit = float(cfg.get("zscore_critical", 3.5))
    now_iso = datetime.now(timezone.utc).isoformat()
    findings = []
    with get_duckdb() as dconn:
        rows = dconn.execute("SELECT event_ts, channel_id, source_frames, delivered_frames, bitrate_kbps, rebuffer_ratio, error_rate_pct, lufs, sync_drift_ms FROM telemetry_events ORDER BY event_ts DESC LIMIT 2000").fetchall()
    by_ch = {}
    for r in rows:
        ch = r[1]
        by_ch.setdefault(ch, []).append(r)
        if len(by_ch[ch]) > limit_per_channel: by_ch[ch].pop()
    for ch, ch_rows in by_ch.items():
        ch_rows = list(reversed(ch_rows))
        metrics = {"bitrate_kbps": [float(x[4]) for x in ch_rows], "rebuffer_ratio": [float(x[5]) for x in ch_rows], "error_rate_pct": [float(x[6]) for x in ch_rows], "lufs": [float(x[7]) for x in ch_rows], "sync_drift_ms": [abs(float(x[8])) for x in ch_rows], "frame_loss_pct": [max(0.0, (1.0 - (float(x[3]) / float(x[2]))) * 100.0) if float(x[2]) > 0 else 0.0 for x in ch_rows]}
        for m_name, series in metrics.items():
            val = series[-1]
            hist = series[-win:] if len(series) >= 2 else series
            mean = sum(hist) / len(hist)
            std = math.sqrt(sum((v - mean) ** 2 for v in hist) / len(hist))
            z = ((val - mean) / std) if std > 1e-9 else 0.0
            sla_breach = (m_name == "bitrate_kbps" and val < float(sla.get("min_bitrate_kbps", 1500))) or (m_name == "rebuffer_ratio" and val > float(sla.get("max_rebuffer_ratio", 0.05))) or (m_name == "error_rate_pct" and val > float(sla.get("max_error_rate_pct", 2.0))) or (m_name == "lufs" and (val < float(sla.get("min_lufs", -26.0)) or val > float(sla.get("max_lufs", -12.0)))) or (m_name == "sync_drift_ms" and val > float(sla.get("max_sync_drift_ms", 80.0))) or (m_name == "frame_loss_pct" and val > 5.0)
            sev = "CRITICAL" if (sla_breach or abs(z) >= z_crit) else ("WARNING" if abs(z) >= z_warn else None)
            if sev:
                findings.append((now_iso, now_iso, ch, m_name, sev, round(val, 4), round(mean, 4), round(z, 2), f"{ch} {m_name}={round(val,3)} (base={round(mean,3)}, z={round(z,2)})", "OPEN"))
    sconn = get_sqlite()
    try:
        for item in findings:
            ex = sconn.execute("SELECT id FROM incidents WHERE channel_id=? AND metric_name=? AND status=?", (item[2], item[3], "OPEN")).fetchone()
            if ex: sconn.execute("UPDATE incidents SET updated_at=?, severity=?, metric_value=?, baseline_value=?, zscore=?, message=? WHERE id=?", (item[1], item[4], item[5], item[6], item[7], item[8], ex["id"]))
            else: sconn.execute("INSERT INTO incidents (created_at, updated_at, channel_id, metric_name, severity, metric_value, baseline_value, zscore, message, status) VALUES (?,?,?,?,?,?,?,?,?,?)", item)
        sconn.commit()
        open_cnt = sconn.execute("SELECT COUNT(*) AS c FROM incidents WHERE status=?", ("OPEN",)).fetchone()["c"]
    finally: sconn.close()
    return {"evaluated_channels": len(by_ch), "triggered_findings": len(findings), "open_incidents": open_cnt}
