"""BigQuery: truncate_insert, append ou upsert (staging + MERGE pelas chaves)."""
from __future__ import annotations

import uuid

from ..contracts import Destination
from ..registry import destination


def merge_sql(target: str, staging: str, keys: list[str], columns: list[str]) -> str:
    on = " AND ".join(f"T.`{k}` = S.`{k}`" for k in keys)
    updates = ", ".join(f"`{c}` = S.`{c}`" for c in columns if c not in keys)
    cols = ", ".join(f"`{c}`" for c in columns)
    vals = ", ".join(f"S.`{c}`" for c in columns)
    update_clause = f"WHEN MATCHED THEN UPDATE SET {updates}\n" if updates else ""
    return (f"MERGE `{target}` T\nUSING `{staging}` S\nON {on}\n"
            f"{update_clause}WHEN NOT MATCHED THEN INSERT ({cols}) VALUES ({vals})")


@destination("BIGQUERY")
class BigQuery(Destination):
    def load(self, rows):
        from google.cloud import bigquery as bq
        client = bq.Client(project=self.cfg["project"])
        target = f"{self.cfg['project']}.{self.cfg['dataset']}.{self.cfg['table']}"
        mode = self.cfg.get("mode", "truncate_insert")
        client.create_dataset(f"{self.cfg['project']}.{self.cfg['dataset']}", exists_ok=True)

        if mode in {"truncate_insert", "append"}:
            disp = bq.WriteDisposition.WRITE_TRUNCATE if mode == "truncate_insert" else bq.WriteDisposition.WRITE_APPEND
            client.load_table_from_json(rows, target, job_config=bq.LoadJobConfig(
                write_disposition=disp, autodetect=True)).result()
            return len(rows)

        staging = f"{target}__stg_{uuid.uuid4().hex[:8]}"
        try:
            client.load_table_from_json(rows, staging, job_config=bq.LoadJobConfig(
                write_disposition=bq.WriteDisposition.WRITE_TRUNCATE, autodetect=True)).result()
            columns = [f.name for f in client.get_table(staging).schema]
            try:
                client.get_table(target)
            except Exception:  # primeira carga: cria a tabela com o schema do staging
                client.query(f"CREATE TABLE `{target}` AS SELECT * FROM `{staging}` WHERE FALSE").result()
            client.query(merge_sql(target, staging, self.cfg["keys"], columns)).result()
        finally:
            client.delete_table(staging, not_found_ok=True)
        return len(rows)
