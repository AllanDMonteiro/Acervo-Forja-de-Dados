"""Export recorrente de relatórios do BigQuery para pastas do Google Drive, um destino por parceiro.

- cada parceiro tem uma query parametrizada e uma pasta;
- nome do arquivo determinístico (parceiro + período): reexecutar SUBSTITUI o arquivo, não duplica;
- arquivo vazio não é enviado (vira aviso), para o parceiro não receber planilha em branco.
"""
from __future__ import annotations

import csv
import io
import logging
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Protocol

log = logging.getLogger("exporter")


@dataclass(frozen=True)
class Partner:
    slug: str
    folder_id: str
    sql: str
    period: str = "monthly"        # monthly | weekly | daily
    fmt: str = "csv"


def period_for(kind: str, today: date) -> tuple[date, date]:
    """Período FECHADO anterior a hoje."""
    if kind == "daily":
        d = today - timedelta(days=1)
        return d, d
    if kind == "weekly":
        end = today - timedelta(days=today.weekday() + 1)      # domingo passado
        return end - timedelta(days=6), end
    if kind == "monthly":
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end
    raise ValueError(f"período desconhecido: {kind}")


def file_name(p: Partner, start: date, end: date) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", p.slug.lower()).strip("-")
    label = f"{start:%Y-%m}" if p.period == "monthly" else f"{start:%Y%m%d}_{end:%Y%m%d}"
    return f"{slug}_{label}.{p.fmt}"


def to_csv(rows: list[dict]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), delimiter=";")   # ';' abre certo no Excel pt-BR
    w.writeheader()
    w.writerows(rows)
    return ("﻿" + buf.getvalue()).encode("utf-8")                  # BOM: acentos certos no Excel


def to_xlsx(rows: list[dict]) -> bytes:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(list(rows[0]))
    for r in rows:
        ws.append(list(r.values()))
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


class Warehouse(Protocol):
    def query(self, sql: str, params: dict) -> list[dict]: ...


class Drive(Protocol):
    def find(self, folder_id: str, name: str) -> str | None: ...
    def upload(self, folder_id: str, name: str, content: bytes, mime: str, file_id: str | None) -> str: ...


MIME = {"csv": "text/csv", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


def export_partner(p: Partner, wh: Warehouse, drive: Drive, today: date) -> dict:
    start, end = period_for(p.period, today)
    rows = wh.query(p.sql, {"start_date": start, "end_date": end})
    name = file_name(p, start, end)
    if not rows:
        log.warning("%s: sem linhas em %s..%s, nada enviado", p.slug, start, end)
        return {"partner": p.slug, "file": name, "rows": 0, "status": "vazio"}
    content = to_csv(rows) if p.fmt == "csv" else to_xlsx(rows)
    existing = drive.find(p.folder_id, name)
    drive.upload(p.folder_id, name, content, MIME[p.fmt], existing)
    return {"partner": p.slug, "file": name, "rows": len(rows), "status": "substituido" if existing else "criado"}
