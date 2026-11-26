from __future__ import annotations

from .pull import PullRequest


class MemorySink:
    def __init__(self):
        self.tables: dict[str, list[dict]] = {}

    def replace_day(self, table, req: PullRequest, rows):
        keep = [r for r in self.tables.get(table, [])
                if (r["app_id"], r["report"], r["report_date"]) != (req.app_id, req.report, str(req.day))]
        self.tables[table] = keep + rows


class BigQuerySink:
    """Idempotência por (app, relatório, dia): DELETE da fatia + append, na tabela particionada por report_date."""

    def __init__(self):
        from google.cloud import bigquery
        self.bq, self.client = bigquery, bigquery.Client()

    def replace_day(self, table, req, rows):
        bq = self.bq
        try:
            self.client.get_table(table)
            self.client.query(
                f"DELETE FROM `{table}` WHERE app_id=@a AND report=@r AND report_date=@d",
                job_config=bq.QueryJobConfig(query_parameters=[
                    bq.ScalarQueryParameter("a", "STRING", req.app_id),
                    bq.ScalarQueryParameter("r", "STRING", req.report),
                    bq.ScalarQueryParameter("d", "STRING", str(req.day))])).result()
        except Exception:
            pass  # primeira carga cria a tabela
        if rows:
            self.client.load_table_from_json(rows, table, job_config=bq.LoadJobConfig(
                autodetect=True, write_disposition="WRITE_APPEND",
                schema_update_options=[bq.SchemaUpdateOption.ALLOW_FIELD_ADDITION])).result()
