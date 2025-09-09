# main.py (full file)
import os
from datetime import datetime
from fastapi import FastAPI, Depends, Header, HTTPException, status
from fastapi.routing import APIRouter
from typing import Optional, List, Dict
from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
import logging
from pydantic import BaseModel

# Import FHIR resources
from typing import Optional, List, Dict
import csv
from pathlib import Path
try:
    from . import icd as icd_client
except Exception:
    import icd as icd_client

# --- Pydantic Model for Input Data ---
class DiagnosisInput(BaseModel):
    patient_id: str
    code: str
    system: str  # e.g., "icd-11" or "namaste"
    display: str

# --- FastAPI App Instance ---
_project_root = Path(__file__).resolve().parent.parent
# Load a.env first (your current file), then .env as fallback
load_dotenv(dotenv_path=_project_root / 'a.env')
load_dotenv(dotenv_path=_project_root / '.env')

app = FastAPI(
    title="Health Data Integration API",
    description="An API to translate medical codes into FHIR resources."
)

# Allow local dev frontends to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1",
        "http://localhost",
        "http://127.0.0.1:3000",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8080",
        "http://localhost:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Configure logging
logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s %(name)s: %(message)s')


@app.on_event('startup')
def on_startup():
    logging.info('Service starting…')
    logging.info('API_PREFIX=%s', API_PREFIX)
    logging.info('NAMASTE_CSV_PATH=%s exists=%s', NAMASTE_CSV_PATH, Path(NAMASTE_CSV_PATH).exists())
    has_id = bool(os.getenv('WHO_CLIENT_ID'))
    has_secret = bool(os.getenv('WHO_CLIENT_SECRET'))
    logging.info('WHO_CLIENT_ID set=%s WHO_CLIENT_SECRET set=%s', has_id, has_secret)
    # Warm-up: try loading NAMASTE and fetching a WHO token once
    try:
        global _NAMASTE_CACHE
        _ = len(_NAMASTE_CACHE) if '_NAMASTE_CACHE' in globals() else 0
    except Exception:
        pass
    try:
        token = icd_client.get_icd_access_token()
        logging.info('WHO token available on startup=%s', bool(token))
    except Exception:
        logging.exception('WHO token warm-up failed')


# Simple request logging
@app.middleware('http')
async def log_requests(request, call_next):
    start = datetime.utcnow()
    path = request.url.path
    method = request.method
    try:
        response = await call_next(request)
        duration_ms = (datetime.utcnow() - start).total_seconds() * 1000
        logging.info('%s %s -> %s (%.1f ms)', method, path, response.status_code, duration_ms)
        return response
    except Exception:
        logging.exception('Unhandled error for %s %s', method, path)
        raise

# --- Simple Config and Auth ---
API_PREFIX = os.getenv('API_PREFIX', '/api')
ABHA_REQUIRED_AUDIENCE = os.getenv('ABHA_AUD', 'abdm')
STATIC_BEARER_TOKEN = os.getenv('API_BEARER_TOKEN')
_default_csv = Path(__file__).resolve().parent.parent / 'data' / 'namaste.csv'
_fallback_csv = Path(__file__).resolve().parent.parent / 'namaste.csv'
NAMASTE_CSV_PATH = os.getenv('NAMASTE_CSV_PATH', str(_default_csv if _default_csv.exists() else _fallback_csv))


def require_bearer(token: Optional[str] = Header(None, alias='Authorization')):
    if STATIC_BEARER_TOKEN:
        if not token or not token.startswith('Bearer '):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Missing bearer token')
        provided = token.split(' ', 1)[1]
        if provided != STATIC_BEARER_TOKEN:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='Invalid token')
    return True

# --- Helper function for FHIR system URL ---
def get_system_url(system_name: str):
    name = (system_name or '').lower().strip()
    # Canonical systems
    if name in ("icd-11", "icd11", "icd-11 mms", "icd11 mms", "icd-11 biomedicine"):
        return "http://id.who.int/icd/release/11/mms"
    if name in ("icd-11 tm2", "icd11 tm2", "tm2"):
        return "http://id.who.int/icd/release/11/tm2"
    if name in ("snomed", "snomed-ct", "sct"):
        return "http://snomed.info/sct"
    if name in ("namaste", "ayush-namaste"):
        # Until an official CodeSystem URL is published, use a stable, service-local canonical
        return "https://example.org/fhir/CodeSystem/namaste"
    # Default to SNOMED CT canonical
    return "http://snomed.info/sct"

# --- API Endpoints ---
@app.get("/")
def read_root():
    return {"message": "Welcome to the FHIR Integration API!"}


@app.post("/record-diagnosis")
def create_diagnosis_record(data: DiagnosisInput):
    """
    Receives diagnosis data and converts it into a FHIR Condition resource.
    """
    # Assemble FHIR Condition (R4) as plain dict to avoid extra deps
    condition: Dict = {
        "resourceType": "Condition",
        "clinicalStatus": {
            "coding": [
                {
                    "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                    "code": "active"
                }
            ]
        },
        "code": {
            "coding": [
                {
                    "system": get_system_url(data.system),
                    "code": data.code,
                    "display": data.display
                }
            ],
            "text": data.display
        },
        "subject": {"reference": f"Patient/{data.patient_id}"}
    }
    return condition


# --- Terminology Router ---
router = APIRouter(prefix=API_PREFIX, dependencies=[Depends(require_bearer)])


class SearchRequest(BaseModel):
    query: str
    systems: List[str]


@router.post('/terminology/search')
def terminology_search(req: SearchRequest) -> List[Dict]:
    # NAMASTE CSV-backed simple substring search; WHO ICD search will be added next
    query_lower = (req.query or '').lower()
    results: List[Dict] = []
    if not query_lower:
        return results

    # Load NAMASTE lazily on first call
    global _NAMASTE_CACHE
    if '_NAMASTE_CACHE' not in globals():
        _NAMASTE_CACHE = []
        try:
            if Path(NAMASTE_CSV_PATH).exists():
                with open(NAMASTE_CSV_PATH, 'r', encoding='utf-8') as fh:
                    reader = csv.DictReader(fh)
                    for row in reader:
                        _NAMASTE_CACHE.append({
                            'system': row.get('system') or 'NAMASTE',
                            'code': row.get('code') or '',
                            'display': row.get('term') or row.get('display') or '',
                            'definition': row.get('definition') or ''
                        })
        except Exception:
            _NAMASTE_CACHE = []

    if any(s for s in req.systems if s.upper().startswith('NAMASTE')):
        for item in _NAMASTE_CACHE:
            if query_lower in (item.get('display') or '').lower() or query_lower in (item.get('code') or '').lower():
                results.append(item)
        logging.info('NAMASTE search query="%s" matches=%d', req.query, len(results))

    # TODO: add WHO ICD-11 search (TM2/Biomedicine)
    try:
        if any(s for s in req.systems if 'ICD-11' in s):
            token = icd_client.get_icd_access_token()
            added = 0
            if token:
                icd_results = icd_client.search_icd11_entities(req.query, token)
                for r in icd_results:
                    results.append({
                        'system': 'ICD-11',
                        'code': r.get('theCode') or r.get('id'),
                        'display': r.get('title'),
                        'definition': r.get('browserUrl') or ''
                    })
                    added += 1
            logging.info('ICD-11 search query="%s" matches=%d', req.query, added)
    except Exception:
        logging.exception('ICD-11 search error for query="%s"', req.query)

    return results


class TranslateRequest(BaseModel):
    code: str
    sourceSystem: str
    targetSystem: str


@router.post('/terminology/translate')
def terminology_translate(req: TranslateRequest) -> Dict:
    # Stubbed translate logic; demonstrates dual-coding mapping
    mappings = {
        ('NAMASTE', 'ICD-11 TM2'): {'NM-0001': 'TM2-XY01', 'NM-0002': 'TM2-AB10'},
        ('ICD-11 TM2', 'NAMASTE'): {'TM2-XY01': 'NM-0001', 'TM2-AB10': 'NM-0002'}
    }
    key = (req.sourceSystem, req.targetSystem)
    mapped_code = mappings.get(key, {}).get(req.code)
    return {
        'source': {'system': req.sourceSystem, 'code': req.code},
        'target': {'system': req.targetSystem, 'code': mapped_code or f'{req.code}-X'},
        'status': 'equivalent' if mapped_code else 'unknown'
    }


@router.post('/fhir/bundle')
def ingest_fhir_bundle(bundle: Dict) -> Dict:
    # Minimal validation
    resource_type = bundle.get('resourceType')
    if resource_type != 'Bundle':
        raise HTTPException(status_code=400, detail='Expected FHIR Bundle')
    # Add audit metadata minimal
    bundle['meta'] = bundle.get('meta', {})
    bundle['meta']['lastUpdated'] = datetime.utcnow().isoformat() + 'Z'
    return {'status': 'accepted', 'entries': len(bundle.get('entry', []))}


app.include_router(router)
