"""Fonte genérica REST/JSON com paginação por cursor — base para conectores simples."""
from __future__ import annotations

import os

import requests

from ..contracts import AuthExpired, Source
from ..registry import source


def dig(obj, path: str):
    for key in filter(None, path.split(".")):
        obj = obj.get(key) if isinstance(obj, dict) else None
    return obj


@source("HTTP_JSON")
class HttpJson(Source):
    """params: url, records_path ('data'), next_path ('paging.next'), query {..}"""

    def extract(self) -> list[dict]:
        headers = {}
        if self.credential:
            headers["Authorization"] = f"Bearer {os.environ.get(self.credential, '')}"
        url, query, rows = self.params["url"], dict(self.params.get("query", {})), []
        while url:
            resp = requests.get(url, headers=headers, params=query, timeout=60)
            if resp.status_code == 401:
                raise AuthExpired(self.credential or "sem credencial")
            resp.raise_for_status()
            body = resp.json()
            rows.extend(dig(body, self.params.get("records_path", "data")) or [])
            url, query = dig(body, self.params.get("next_path", "paging.next")), None
        return rows
