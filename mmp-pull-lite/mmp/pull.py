"""Pull de relatórios brutos de MMP (padrão AppsFlyer Pull API) para o BigQuery.

- janela dividida em fatias de 1 dia (a API limita volume/linhas por chamada);
- retry com backoff em 429/5xx, respeitando Retry-After;
- carga idempotente por (app, relatório, dia): reprocessar não duplica;
- checagem de buracos: dias sem dado na janela viram alerta, não silêncio.
"""
from __future__ import annotations

import csv
import io
import logging
import time
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Callable, Iterator, Protocol

import requests

log = logging.getLogger("mmp")
RETRY = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class PullRequest:
    app_id: str
    report: str          # ex.: installs_report, in_app_events_report
    day: date


def daily_slices(start: date, end: date) -> Iterator[date]:
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


class Http(Protocol):
    def get(self, url: str, **kw) -> requests.Response: ...


class MmpClient:
    BASE = "https://hq1.appsflyer.com/api/raw-data/export/app/{app}/{report}/v5"

    def __init__(self, token: str, http: Http | None = None, retries: int = 5,
                 sleep: Callable[[float], None] = time.sleep):
        self.token, self.http, self.retries, self.sleep = token, http or requests.Session(), retries, sleep

    def fetch(self, req: PullRequest, extra_params: dict | None = None) -> list[dict]:
        url = self.BASE.format(app=req.app_id, report=req.report)
        params = {"from": str(req.day), "to": str(req.day), **(extra_params or {})}
        for attempt in range(self.retries + 1):
            resp = self.http.get(url, params=params, timeout=300,
                                 headers={"Authorization": f"Bearer {self.token}", "accept": "text/csv"})
            if resp.status_code in RETRY and attempt < self.retries:
                wait = float(resp.headers.get("Retry-After", 2 ** attempt * 5))
                log.warning("%s %s %s: HTTP %s, aguardando %.0fs", req.app_id, req.report, req.day, resp.status_code, wait)
                self.sleep(wait)
                continue
            resp.raise_for_status()
            return to_rows(resp.text, req)
        raise RuntimeError("inalcançável")  # pragma: no cover


def to_rows(text: str, req: PullRequest) -> list[dict]:
    rows = []
    for r in csv.DictReader(io.StringIO(text.lstrip("﻿"))):
        clean = {k.strip().lower().replace(" ", "_"): (v if v != "" else None) for k, v in r.items() if k}
        clean.update(app_id=req.app_id, report=req.report, report_date=str(req.day))
        rows.append(clean)
    return rows


def find_gaps(days_with_data: set[str], start: date, end: date) -> list[str]:
    return [str(d) for d in daily_slices(start, end) if str(d) not in days_with_data]


class Sink(Protocol):
    def replace_day(self, table: str, req: PullRequest, rows: list[dict]) -> None: ...


def run(client: MmpClient, sink: Sink, apps: list[str], reports: dict[str, str],
        start: date, end: date) -> dict:
    """reports: {nome_do_relatorio: tabela_destino}. Devolve um resumo para log/alerta."""
    summary = {"rows": 0, "failed": [], "gaps": {}}
    for app in apps:
        for report, table in reports.items():
            got = set()
            for day in daily_slices(start, end):
                req = PullRequest(app, report, day)
                try:
                    rows = client.fetch(req)
                    sink.replace_day(table, req, rows)
                    summary["rows"] += len(rows)
                    if rows:
                        got.add(str(day))
                except Exception as exc:
                    log.exception("falha %s", req)
                    summary["failed"].append(f"{app}/{report}/{day}: {exc}")
            gaps = find_gaps(got, start, end)
            if gaps:
                summary["gaps"][f"{app}/{report}"] = gaps
    return summary
