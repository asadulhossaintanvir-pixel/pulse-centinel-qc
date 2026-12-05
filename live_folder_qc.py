import json, os, subprocess, time, urllib.request
from pathlib import Path

BASE_DIR = Path(r'F:\##00##Broadcast Test via Youtube')
PCR_DIR = BASE_DIR / 'PCR'
MCR_DIR = BASE_DIR / 'MCR'
API_BASE = os.environ.get('PULSE_API_BASE', 'http://127.0.0.1:8000')
POLL_SECONDS = 5
MEDIA_EXTS = {'.mp4', '.mov', '.mxf', '.mkv', '.ts', '.wav'}

def probe_file(path: Path) -> dict:
    cmd = ['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_streams', '-show_format', str(path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    if proc.returncode != 0:
        raise RuntimeError(f'ffprobe failed ({proc.returncode}): {proc.stderr.strip()}')
    data = json.loads(proc.stdout or '{}')
    streams = data.get('streams', [])
    fmt = data.get('format', {})
    v_stream = next((s for s in streams if s.get('codec_type') == 'video'), {})
    a_stream = next((s for s in streams if s.get('codec_type') == 'audio'), {})
    v_bitrate_kbps = round(float(fmt.get('bit_rate') or v_stream.get('bit_rate') or 0) / 1000.0, 1)
    fps_val = 25.0
    r_fps = v_stream.get('r_frame_rate', '25/1')
    if '/' in r_fps:
        num, den = r_fps.split('/', 1)
        if float(den) != 0:
            fps_val = round(float(num) / float(den), 2)
    a_sample_khz = round(float(a_stream.get('sample_rate') or 48000) / 1000.0, 1)
    a_bitrate_kbps = round(float(a_stream.get('bit_rate') or 256000) / 1000.0, 1)
    return {'file': path.name, 'video_codec': v_stream.get('codec_name', 'unknown'), 'bitrate_kbps': v_bitrate_kbps, 'fps': fps_val, 'color_sampling': v_stream.get('pix_fmt', 'unknown'), 'color_tone': v_stream.get('color_transfer') or v_stream.get('color_space') or 'Rec. 709', 'audio_codec': a_stream.get('codec_name', 'unknown'), 'audio_sample_rate_khz': a_sample_khz, 'audio_bitrate_kbps': a_bitrate_kbps}

def post_json(endpoint: str, payload: dict) -> None:
    req = urllib.request.Request(f'{API_BASE}{endpoint}', data=json.dumps(payload).encode('utf-8'), headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, timeout=5) as resp:
        resp.read()

def scan_once() -> None:
    channels, quarantine = [], []
    for stage_tag, folder in [('PCR', PCR_DIR), ('MCR', MCR_DIR)]:
        folder.mkdir(parents=True, exist_ok=True)
        for p in sorted(folder.iterdir()):
            if not p.is_file() or p.suffix.lower() not in MEDIA_EXTS:
                continue
            try:
                info = probe_file(p)
                channels.append({'channel_id': f'{stage_tag}:{p.stem[:24]}', 'events': 1, 'bitrate_kbps': info['bitrate_kbps'], 'rebuffer': 0.0, 'err_pct': 0.0, 'lufs': -24.0, 'lkfs': -24.0, 'drift_ms': 0.0, 'viewers': 0, 'video_codec': info['video_codec'], 'fps': info['fps'], 'color_sampling': info['color_sampling'], 'color_tone': info['color_tone'], 'audio_codec': info['audio_codec'], 'audio_sample_rate_khz': info['audio_sample_rate_khz'], 'audio_bitrate_kbps': info['audio_bitrate_kbps']})
            except Exception as exc:
                quarantine.append({'quarantine_id': f'Q-{stage_tag}-{int(time.time())}', 'event_ts': time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime()), 'channel_id': stage_tag, 'reason': str(exc)[:120], 'raw_payload': json.dumps({'stage': stage_tag, 'file': p.name, 'error': str(exc)})})
    print(f'[Watcher] Scanned PCR & MCR -> {len(channels)} media items, {len(quarantine)} quarantined.')
    for ep, body in [('/api/v1/ingest/channels', {'channels': channels}), ('/api/v1/ingest/quarantine', {'items': quarantine})]:
        try:
            post_json(ep, body)
        except Exception as exc:
            print(f'[Watcher] Note: {ep} not bound yet ({exc})')

if __name__ == '__main__':
    print(f'[Watcher] Monitoring {PCR_DIR} and {MCR_DIR} every {POLL_SECONDS}s...')
    while True:
        scan_once()
        time.sleep(POLL_SECONDS)
