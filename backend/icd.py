import os
import time
import requests
import logging
from typing import Dict, List, Optional, Tuple

TOKEN_ENDPOINT = 'https://icdaccessmanagement.who.int/connect/token'
ICD_API_BASE = 'https://id.who.int'


_TOKEN_CACHE: Tuple[Optional[str], float] = (None, 0.0)


def get_icd_access_token(
    client_id: Optional[str] = None,
    client_secret: Optional[str] = None,
    scope: str = 'icdapi_access'
) -> Optional[str]:
    """Obtain an OAuth2 access token for the WHO ICD API using client_credentials.

    Reads credentials from arguments or environment variables WHO_CLIENT_ID/WHO_CLIENT_SECRET.
    Returns None if credentials are missing or request fails.
    """
    # Return cached token if still valid (10 minutes safety window)
    token, expires_at = _TOKEN_CACHE
    if token and time.time() < (expires_at - 600):
        return token

    cid = client_id or os.getenv('WHO_CLIENT_ID')
    csecret = client_secret or os.getenv('WHO_CLIENT_SECRET')
    if not cid or not csecret:
        return None
    payload = {
        'client_id': cid,
        'client_secret': csecret,
        'scope': scope,
        'grant_type': 'client_credentials'
    }
    try:
        resp = requests.post(TOKEN_ENDPOINT, data=payload, timeout=20)
        resp.raise_for_status()
        body = resp.json()
        access_token = body.get('access_token')
        expires_in = body.get('expires_in') or 3600
        # Cache with expiry time
        if access_token:
            expires_at = time.time() + int(expires_in)
            globals()['_TOKEN_CACHE'] = (access_token, expires_at)
            logging.info('WHO token acquired; expires_in=%s sec', expires_in)
        return access_token
    except Exception:
        logging.exception('Failed to acquire WHO token')
        return None


def search_icd11_entities(
    query: str,
    access_token: Optional[str],
    language: str = 'en',
    api_version: str = 'v2'
) -> List[Dict]:
    """Search ICD-11 entities (MMS or TM2) using the public WHO API.

    If access_token is None, returns an empty list.
    """
    if not access_token:
        return []
    # Search endpoint per WHO API docs
    uri = f"{ICD_API_BASE}/icd/release/11/2024/search"
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Accept': 'application/json',
        'Accept-Language': language,
        'API-Version': api_version
    }
    params = {
        'q': query,
        'flatResults': 'true',
        'useFlexisearch': 'true'
    }
    try:
        resp = requests.get(uri, headers=headers, params=params, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        # Normalize results
        results = []
        for item in data.get('destinationEntities', []):
            results.append({
                'id': item.get('id'),
                'title': item.get('title', ''),
                'theCode': item.get('theCode') or item.get('code'),
                'browserUrl': item.get('browserUrl')
            })
        logging.info('WHO search query="%s" results=%d', query, len(results))
        return results
    except Exception:
        logging.exception('WHO search failed for query="%s"', query)
        return []

