"""Job: lê um YAML de relatórios, roda cada um e carrega no BigQuery (upsert por dia).

python -m reports.job configs/example.yaml [--days 7] [--dry-run]
"""
from __future__ import annotations

import argparse
import logging
import os
from datetime import date, timedelta

import yaml

from .backends import RestReportBackend
from .engine import ReportSpec, run_report

log = logging.getLogger("reports")


def build_specs(cfg: dict, days: int, today: date | None = None) -> list[ReportSpec]:
    end = (today or date.today()) - timedelta(days=1)
    start = end - timedelta(days=days - 1)
    return [ReportSpec(name=r["name"], dimensions=r["dimensions"], metrics=r["metrics"],
                       start=start, end=end, filters=r.get("filters", {})) for r in cfg["reports"]]


def load_bq(rows: list[dict], table: str, date_field: str) -> None:
    from google.cloud import bigquery as bq
    client = bq.Client()
    days = sorted({r[date_field] for r in rows if r.get(date_field)})
    try:
        client.get_table(table)
        client.query(f"DELETE FROM `{table}` WHERE CAST({date_field} AS STRING) IN UNNEST(@d)",
                     job_config=bq.QueryJobConfig(query_parameters=[bq.ArrayQueryParameter("d", "STRING", days)])).result()
    except Exception:
        log.info("tabela %s ainda não existe, será criada", table)
    client.load_table_from_json(rows, table, job_config=bq.LoadJobConfig(
        autodetect=True, write_disposition="WRITE_APPEND")).result()


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("config")
    p.add_argument("--days", type=int, default=int(os.environ.get("DAYS_BACK", 7)))
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    cfg = yaml.safe_load(open(a.config, encoding="utf-8"))
    backend = RestReportBackend(cfg["api_base_url"], os.environ[cfg["token_env"]], cfg["account_id"])
    failures = []
    for spec, rcfg in zip(build_specs(cfg, a.days), cfg["reports"]):
        try:
            rows = run_report(backend, spec, footer_marker=rcfg.get("footer_marker"))
            if rows and not a.dry_run:
                load_bq(rows, rcfg["table"], rcfg.get("date_field", "date"))
        except Exception as exc:  # um relatório ruim não impede os outros
            log.exception("falha em %s", spec.name)
            failures.append(f"{spec.name}: {exc}")
    if failures:
        raise SystemExit("relatórios com falha:\n" + "\n".join(failures))
    return 0


if __name__ == "__main__":
    main()
