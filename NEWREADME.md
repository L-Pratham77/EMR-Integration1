# Terminology Microservice + Frontend (FHIR R4, NAMASTE + ICD-11 TM2)

This document summarizes everything implemented so far and how to run, test, and extend it.

## What's included

- Backend: FastAPI microservice exposing FHIR-friendly endpoints
  - OAuth2 WHO ICD-11 integration (client-credentials, auto token cache + refresh)
  - NAMASTE CSV ingestion with lazy in-memory index
  - Unified terminology search across NAMASTE and ICD-11 (MMS/TM2)
  - Translate operation (stubbed ConceptMap; ready to ingest real mappings)
  - FHIR Bundle ingest endpoint (adds audit meta.lastUpdated)
  - Static bearer auth for dev; CORS enabled for local frontends
  - Structured startup + per-request logging for easy debugging
- Frontend: Lightweight UI
  - Search box + checkboxes for NAMASTE, ICD-11 TM2, ICD-11 Biomedicine
  - Results rendered as cards with system, code, display, definition
  - Map button to call translate and show the mapping inline
  - Configurable API base URL and token via window.ENV

## Repository layout

```
.
├─ backend/
│  ├─ main.py              # FastAPI app, routers, auth, logging, search/translate/bundle endpoints
│  └─ icd.py               # WHO OAuth2 token + ICD-11 search client with logging
├─ frontend/
│  ├─ index.html           # UI page; sets window.ENV and loads js
│  ├─ css/style.css        # Optional stylesheet (can be empty)
│  └─ js/
│     ├─ api.js            # Calls backend: search + translate, adds bearer header
│     ├─ main.js           # Wires UI events, renders results, handles map button
│     └─ ui.js             # Rendering helpers
├─ namaste.csv             # Example NAMASTE data (CSV)
├─ requirements.txt        # Python deps
├─ README.md               # Original readme
└─ NEWREADME.md            # This file
```

## Environment setup

Create a.env (auto-loaded) at repo root, or use .env.

```
API_BEARER_TOKEN=dev-token-123
API_PREFIX=/api
WHO_CLIENT_ID=<your_client_id>
WHO_CLIENT_SECRET=<your_client_secret>
NAMASTE_CSV_PATH=./namaste.csv
```

Notes:
- WHO credentials are required for ICD-11 results. Without them, ICD-11 search returns none (see logs).
- NAMASTE_CSV_PATH can point to your own export.

## Install and run backend

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.main:app --reload
```

- API root: http://127.0.0.1:8000
- Docs: http://127.0.0.1:8000/docs

## Serve the frontend

Option A: Open the file directly (works after we switched to relative paths)
- Double-click frontend/index.html

Option B: Use a local static server (recommended)
```powershell
python -m http.server 8080
# Then open http://127.0.0.1:8080/frontend/index.html
```

index.html sets:
```html
<script>
  window.ENV = {
    API_TOKEN: 'dev-token-123',
    API_BASE_URL: 'http://127.0.0.1:8000/api'
  };
</script>
```

## API endpoints

- POST {API_PREFIX}/terminology/search
  - Body: { "query": string, "systems": ["NAMASTE", "ICD-11 TM2", "ICD-11"] }
  - Returns mixed results with fields: system, code, display, definition
  - ICD-11: uses WHO API with OAuth2 token; NAMASTE: substring match on CSV

- POST {API_PREFIX}/terminology/translate
  - Body: { "code": string, "sourceSystem": string, "targetSystem": string }
  - Currently stubbed mapping (example NM-0001 <-> TM2-XY01). Ready to ingest real ConceptMap CSV.

- POST {API_PREFIX}/fhir/bundle
  - Body: FHIR Bundle JSON
  - Returns { status: 'accepted', entries: N } and stamps meta.lastUpdated

- POST /record-diagnosis
  - Converts a simple input into a FHIR Condition resource (plain dict)

## FHIR coding systems

- ICD-11 MMS: http://id.who.int/icd/release/11/mms
- ICD-11 TM2: http://id.who.int/icd/release/11/tm2
- SNOMED CT: http://snomed.info/sct
- NAMASTE (placeholder until official): https://example.org/fhir/CodeSystem/namaste

## Data formats

- NAMASTE CSV (sample):
```
code,term,definition,system
NM-0001,Jwara (Fever),Ayurvedic concept corresponding to fever,NAMASTE
```

- Translate ConceptMap CSV (proposed):
```
sourceSystem,sourceCode,targetSystem,targetCode,relation
NAMASTE,NM-0001,ICD-11 TM2,TM2-XY01,equivalent
```
Once provided, we will ingest and replace the stub logic.

## Security and auth

- Dev mode: static bearer token via API_BEARER_TOKEN. The frontend attaches it automatically.
- Production: replace with ABHA/NDHM OAuth 2.0 and JWT validation. The auth hook is centralized in require_bearer.
- CORS is enabled for common local dev ports.

## Logging and diagnostics

On startup, backend logs:
- API_PREFIX
- NAMASTE_CSV_PATH and whether it exists
- Whether WHO credentials are set
- Whether an initial WHO token was obtained

On each request:
- Method, path, status, latency

WHO client logs:
- Token acquisition success/failure + expires_in
- WHO search results count and exceptions

Search logs:
- NAMASTE match counts
- ICD-11 match counts

## Troubleshooting

- "No results found" for ICD-11:
  - Check backend logs for "WHO token acquired ..."
  - If not set, verify WHO_CLIENT_ID and WHO_CLIENT_SECRET in a.env
- Frontend cannot call API:
  - Ensure backend is running at 127.0.0.1:8000
  - Ensure window.ENV.API_BASE_URL points to http://127.0.0.1:8000/api
- 404 for style.css:
  - Create frontend/css/style.css (can be empty) or remove the link

## Next steps (ready to implement)

- Ingest real ConceptMap CSV for NAMASTE <-> TM2 and Biomedicine
- Persist CodeSystem/ConceptMap as FHIR resources for versioning
- Add ABHA OAuth 2.0 validation and consent/audit per ISO 22600
- Add /metadata and /healthz endpoints for ops visibility
