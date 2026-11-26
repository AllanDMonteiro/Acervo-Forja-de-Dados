"""HTTP com retry exponencial para 429/5xx — o erro mais comum das APIs de mídia."""
from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger("adflow")
RETRY_STATUS = {429, 500, 502, 503, 504}


def request_json(method: str, url: str, *, retries: int = 4, backoff: float = 2.0,
                 session: requests.Session | None = None, **kwargs) -> dict:
    s = session or requests
    kwargs.setdefault("timeout", 60)
    for attempt in range(retries + 1):
        resp = s.request(method, url, **kwargs)
        if resp.status_code not in RETRY_STATUS or attempt == retries:
            resp.raise_for_status()
            return resp.json()
        wait = float(resp.headers.get("Retry-After", backoff ** attempt))
        log.warning("HTTP %s em %s, nova tentativa em %.0fs", resp.status_code, url, wait)
        time.sleep(wait)
    raise RuntimeError("inalcançável")  # pragma: no cover
