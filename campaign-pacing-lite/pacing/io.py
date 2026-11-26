"""Entradas e saídas: planilha de controle (contratado), BigQuery (entregue) e alerta."""
from __future__ import annotations

import logging
from datetime import date

from .core import Line

log = logging.getLogger("pacing")
REQUIRED = {"line_id", "campaign", "start", "end", "goal"}


def _num(v) -> float:
    """Aceita '1.234.567', '1,234,567', '1234567.0' e células vazias."""
    s = str(v or "0").strip().replace(" ", "")
    if s.count(",") == 1 and s.count(".") >= 1 and s.rfind(",") > s.rfind("."):
        s = s.replace(".", "").replace(",", ".")      # 1.234,56
    elif s.count(".") > 1 or (s.count(",") >= 1 and s.count(".") == 0 and len(s.split(",")[-1]) == 3):
        s = s.replace(".", "").replace(",", "")        # 1.234.567 / 1,234,567
    else:
        s = s.replace(",", ".")
    return float(s or 0)


def _date(v) -> date:
    s = str(v).strip()
    if "/" in s:
        d, m, y = s.split("/")
        return date(int(y), int(m), int(d))
    return date.fromisoformat(s[:10])


def parse_control_rows(rows: list[dict]) -> tuple[list[Line], list[str]]:
    """Linhas da planilha -> Line. Linhas inválidas viram erro legível em vez de derrubar tudo."""
    lines, errors = [], []
    for i, raw in enumerate(rows, start=2):           # linha 1 = cabeçalho
        r = {str(k).strip().lower(): v for k, v in raw.items()}
        missing = REQUIRED - {k for k, v in r.items() if str(v or "").strip()}
        if missing:
            if any(str(v or "").strip() for v in r.values()):
                errors.append(f"linha {i}: faltando {sorted(missing)}")
            continue
        try:
            lines.append(Line(line_id=str(r["line_id"]).strip(), campaign=str(r["campaign"]).strip(),
                              start=_date(r["start"]), end=_date(r["end"]), goal=_num(r["goal"]),
                              kpi=str(r.get("kpi") or "impressions").strip().lower(),
                              budget=_num(r["budget"]) if r.get("budget") else None))
        except (ValueError, TypeError) as exc:
            errors.append(f"linha {i}: {exc}")
    return lines, errors


def read_sheet(sheet_id: str, tab: str) -> list[dict]:
    import google.auth
    from googleapiclient.discovery import build
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"])
    values = build("sheets", "v4", credentials=creds).spreadsheets().values().get(
        spreadsheetId=sheet_id, range=f"'{tab}'").execute().get("values", [])
    if not values:
        return []
    header = values[0]
    return [dict(zip(header, row + [""] * (len(header) - len(row)))) for row in values[1:]]


def read_delivered(sql_path: str, line_ids: list[str]) -> dict[tuple[str, str], float]:
    from google.cloud import bigquery as bq
    client = bq.Client()
    job = client.query(open(sql_path, encoding="utf-8").read(), job_config=bq.QueryJobConfig(
        query_parameters=[bq.ArrayQueryParameter("line_ids", "STRING", line_ids)]))
    return {(r["line_id"], r["kpi"]): float(r["delivered"] or 0) for r in job.result()}


def notify(webhook_url: str, lines: list[str]) -> None:
    """Webhook genérico (Google Chat / Slack aceitam {'text': ...})."""
    import requests
    if lines:
        requests.post(webhook_url, json={"text": "\n".join(lines)}, timeout=30).raise_for_status()
