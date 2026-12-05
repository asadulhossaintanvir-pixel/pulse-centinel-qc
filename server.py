import json
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

app = FastAPI(title='Pulse Centinel QC')
TEMPLATE_PATH = Path(__file__).parent / 'templates' / 'dashboard.html'

STATE = {'channels': [], 'quarantine': []}

@app.get('/', response_class=HTMLResponse)
def index():
    if not TEMPLATE_PATH.exists():
        return HTMLResponse('<h3>Missing templates/dashboard.html</h3>', status_code=404)
    return HTMLResponse(TEMPLATE_PATH.read_text(encoding='utf-8'))

@app.get('/api/v1/channels')
def get_channels():
    return JSONResponse(STATE['channels'])

@app.get('/api/v1/quarantine')
def get_quarantine(limit: int = 30):
    return JSONResponse(STATE['quarantine'][:limit])

@app.post('/api/v1/ingest/channels')
async def ingest_channels(req: Request):
    data = await req.json()
    STATE['channels'] = data.get('channels', [])
    return {'ok': True, 'count': len(STATE['channels'])}

@app.post('/api/v1/ingest/quarantine')
async def ingest_quarantine(req: Request):
    data = await req.json()
    STATE['quarantine'] = data.get('items', [])
    return {'ok': True, 'count': len(STATE['quarantine'])}

@app.post('/api/v1/simulate')
async def simulate_batch():
    return {'ok': True}

@app.post('/api/v1/analyze')
async def run_analyze():
    return {'ok': True}

@app.post('/api/v1/incidents/{incident_id}/resolve')
async def resolve_incident(incident_id: str):
    return {'ok': True, 'id': incident_id}
