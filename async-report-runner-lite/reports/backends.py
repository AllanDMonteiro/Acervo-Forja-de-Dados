"""Backends concretos. O exemplo REST abaixo segue o formato genérico
'POST /reports -> GET /reports/{id} -> GET downloadUrl', comum a várias APIs de mídia.
"""
from __future__ import annotations

import requests

from .engine import ReportBackend, ReportSpec, Status

STATUS_MAP = {"QUEUED": Status.RUNNING, "RUNNING": Status.RUNNING, "PENDING": Status.RUNNING,
              "DONE": Status.DONE, "COMPLETED": Status.DONE, "SUCCESS": Status.DONE,
              "FAILED": Status.FAILED, "ERROR": Status.FAILED, "CANCELLED": Status.FAILED}


class RestReportBackend(ReportBackend):
    def __init__(self, base_url: str, token: str, account_id: str, session: requests.Session | None = None):
        self.base, self.account = base_url.rstrip("/"), account_id
        self.http = session or requests.Session()
        self.http.headers["Authorization"] = f"Bearer {token}"

    def create(self, spec: ReportSpec) -> str:
        body = {"name": spec.name, "accountId": self.account, "dimensions": spec.dimensions,
                "metrics": spec.metrics, "dateRange": {"start": str(spec.start), "end": str(spec.end)},
                "filters": spec.filters, "format": "CSV"}
        resp = self.http.post(f"{self.base}/reports", json=body, timeout=60)
        resp.raise_for_status()
        return resp.json()["id"]

    def status(self, run_id: str):
        resp = self.http.get(f"{self.base}/reports/{run_id}", timeout=60)
        resp.raise_for_status()
        data = resp.json()
        state = STATUS_MAP.get(str(data.get("status", "")).upper(), Status.RUNNING)
        return state, data.get("downloadUrl") if state is Status.DONE else data.get("error")

    def download(self, url: str) -> str:
        resp = self.http.get(url, timeout=300)
        resp.raise_for_status()
        return resp.content.decode("utf-8-sig")  # várias APIs mandam BOM no CSV
