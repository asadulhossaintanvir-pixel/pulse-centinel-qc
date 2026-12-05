import random, uuid
from datetime import datetime, timedelta, timezone

CHANNELS = ["CH-NEWS-HD", "CH-SPORTS-4K", "CH-DRAMA-HD", "CH-MUSIC-OTT"]
REGIONS = ["DHAKA", "CHATTOGRAM", "SYLHET", "GLOBAL"]
DEVICES = ["WEB", "MOBILE", "TV", "STB", "ENCODER"]

def generate_telemetry_batch(count: int = 50, anomaly_rate: float = 0.15, malformed_rate: float = 0.05) -> list[dict]:
    now = datetime.now(timezone.utc)
    events = []
    for i in range(count):
        ch = random.choice(CHANNELS)
        reg = random.choice(REGIONS)
        dev = random.choice(DEVICES)
        ts = (now - timedelta(seconds=(count - i) * 15)).isoformat()
        eid = f"EVT-{uuid.uuid4().hex[:10]}"
        if random.random() < malformed_rate:
            events.append({"event_id": eid, "event_ts": ts, "channel_id": ch, "source_frames": 100, "delivered_frames": 150, "bitrate_kbps": -50.0})
            continue
        src_f = random.randint(400, 600)
        del_f = src_f
        bitrate = random.uniform(3200.0, 6500.0)
        rebuf = random.uniform(0.001, 0.02)
        err = random.uniform(0.0, 0.8)
        lufs = random.uniform(-24.0, -14.0)
        drift = random.uniform(-25.0, 25.0)
        viewers = random.randint(120, 9500)
        if random.random() < anomaly_rate:
            mode = random.choice(["bitrate_drop", "rebuffer_spike", "frame_drop", "loudness_jump", "sync_drift"])
            if mode == "bitrate_drop": bitrate = random.uniform(400.0, 1100.0)
            elif mode == "rebuffer_spike": rebuf = random.uniform(0.12, 0.45)
            elif mode == "frame_drop": del_f = max(0, int(src_f * random.uniform(0.55, 0.82)))
            elif mode == "loudness_jump": lufs = random.uniform(-9.5, -5.0)
            elif mode == "sync_drift": drift = random.uniform(130.0, 340.0)
        events.append({"event_id": eid, "event_ts": ts, "channel_id": ch, "region": reg, "device_type": dev, "source_frames": src_f, "delivered_frames": del_f, "bitrate_kbps": round(bitrate, 2), "rebuffer_ratio": round(rebuf, 4), "error_rate_pct": round(err, 3), "lufs": round(lufs, 2), "sync_drift_ms": round(drift, 2), "active_viewers": viewers})
    return events
