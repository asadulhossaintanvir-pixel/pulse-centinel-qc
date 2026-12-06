# Pulse Centinel QC

Real-time, dual-stage broadcast Quality Control (QC) and telemetry monitor built with Python, FastAPI, Uvicorn, and FFmpeg/ffprobe.

## Overview
Pulse Centinel QC acts as an automated technical guardrail between Production Control Room (PCR) editing exports and Master Control Room (MCR) playout/transmission pipelines.
## Live Dashboard & Telemetry Views

### Full HD Dual-Stage Broadcast Analyzer
![Full HD Dual-Stage Broadcast Analyzer](docs/Pulse%20Centinel%20QC%20Full%20HD%20Dual%20Stage%20Broadcast%20Analyzer.png)

### Reference Spec & Compliance Thresholds
![Reference Spec Section](docs/Reference%20section.png)

### Channel Telemetry & Bandwidth Headroom
![Channel Telemetry](docs/Channel%20telemetry.png)

### Quarantine & Incident Queue
![Incidents and Quarantine](docs/incidents.png)

### Live Watcher & Audit Log
![Live Watcher Log](docs/log.png)

### Target Spec Profile (Full HD Broadcast)
- **Video:** 1920x1080, 25.00 fps, H.265/HEVC (10,000 kbps target), Rec. 709
- **Audio:** AAC-LC / AC-3, 48.0 kHz, 192-384 kbps, -24.0 LKFS
- **Transmission Ceiling:** 20,000 kbps max mux bandwidth

## Quickstart
1. Install Python dependencies:
   ```bash
   pip install fastapi uvicorn
   ```
2. Ensure `ffprobe` (FFmpeg) is installed and available on your system `PATH`.
3. Start the FastAPI dashboard server:
   ```bash
   python -m uvicorn server:app --host 127.0.0.1 --port 8000 --reload
   ```
4. Start the folder watcher in a second terminal:
   ```bash
   python live_folder_qc.py
   ```
5. Open `http://127.0.0.1:8000` in your browser.
