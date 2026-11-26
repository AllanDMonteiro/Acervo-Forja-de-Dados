"""Destinos de carga. O motor só conhece a interface `Loader`."""
from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Protocol, TYPE_CHECKING

if TYPE_CHECKING:
    from .base import DateWindow
    from .flow import Flow

log = logging.getLogger("adflow")


class Loader(Protocol):
    def load(self, flow: "Flow", rows: list[dict], window: "DateWindow") -> int: ...


def dates_in(rows: list[dict], date_field: str = "date") -> list[str]:
    return sorted({str(r[date_field]) for r in rows if r.get(date_field)})


class MemoryLoader:
    """Usado nos testes e em dry-run: guarda as linhas e aplica a mesma semântica de escrita."""

    def __init__(self) -> None:
        self.tables: dict[str, list[dict]] = {}

    def load(self, flow, rows, window) -> int:
        current = self.tables.get(flow.table, [])
        if flow.write_mode == "WRITE_TRUNCATE":
            current = []
        elif flow.write_mode == "WRITE_UPSERT":
            days = set(dates_in(rows))
            current = [r for r in current if str(r.get("date")) not in days]
        self.tables[flow.table] = current + rows
        return len(rows)


class CsvLoader:
    """Execução local sem GCP: grava out/<tabela>.csv."""

    def __init__(self, out_dir: str = "out") -> None:
        self.out = Path(out_dir)

    def load(self, flow, rows, window) -> int:
        self.out.mkdir(exist_ok=True)
        path = self.out / f"{flow.table}.csv"
        cols = sorted({k for r in rows for k in r})
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        log.info("%d linhas -> %s", len(rows), path)
        return len(rows)


class BigQueryLoader:
    """WRITE_UPSERT idempotente por dia: apaga só os dias presentes no lote e faz append.

    Reprocessar uma janela móvel (as plataformas revisam métricas) não duplica e
    não apaga dias que a extração não trouxe.
    """

    def __init__(self, date_field: str = "date") -> None:
        from google.cloud import bigquery  # import tardio: testes não precisam do SDK
        self.bq = bigquery
        self.client = bigquery.Client()
        self.date_field = date_field

    def load(self, flow, rows, window) -> int:
        bq = self.bq
        table_id = f"{flow.project}.{flow.dataset}.{flow.table}"
        self.client.create_dataset(f"{flow.project}.{flow.dataset}", exists_ok=True)

        disposition = bq.WriteDisposition.WRITE_APPEND
        if flow.write_mode == "WRITE_TRUNCATE":
            disposition = bq.WriteDisposition.WRITE_TRUNCATE
        elif flow.write_mode == "WRITE_UPSERT":
            days = dates_in(rows, self.date_field)
            if days and self._exists(table_id):
                job = self.client.query(
                    f"DELETE FROM `{table_id}` WHERE CAST({self.date_field} AS STRING) IN UNNEST(@days)",
                    job_config=bq.QueryJobConfig(query_parameters=[bq.ArrayQueryParameter("days", "STRING", days)]),
                )
                job.result()

        cfg = bq.LoadJobConfig(write_disposition=disposition, autodetect=True,
                               schema_update_options=None if disposition == bq.WriteDisposition.WRITE_TRUNCATE
                               else [bq.SchemaUpdateOption.ALLOW_FIELD_ADDITION])
        self.client.load_table_from_json(rows, table_id, job_config=cfg).result()
        log.info("%d linhas -> %s (%s)", len(rows), table_id, flow.write_mode)
        return len(rows)

    def _exists(self, table_id: str) -> bool:
        from google.api_core.exceptions import NotFound
        try:
            self.client.get_table(table_id)
            return True
        except NotFound:
            return False
