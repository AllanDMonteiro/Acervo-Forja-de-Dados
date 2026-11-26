"""Implementações reais de Warehouse (BigQuery) e Drive (Drive API v3, Shared Drives incluídos)."""
from __future__ import annotations

import io


class BigQueryWarehouse:
    def __init__(self):
        from google.cloud import bigquery
        self.bq, self.client = bigquery, bigquery.Client()

    def query(self, sql, params):
        qp = [self.bq.ScalarQueryParameter(k, "DATE", v) for k, v in params.items()]
        rows = self.client.query(sql, job_config=self.bq.QueryJobConfig(query_parameters=qp)).result()
        return [dict(r.items()) for r in rows]


class GoogleDrive:
    def __init__(self):
        import google.auth
        from googleapiclient.discovery import build
        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/drive"])
        self.svc = build("drive", "v3", credentials=creds, cache_discovery=False)

    def find(self, folder_id, name):
        q = f"'{folder_id}' in parents and name = '{name.replace(chr(39), chr(92) + chr(39))}' and trashed = false"
        files = self.svc.files().list(q=q, fields="files(id)", supportsAllDrives=True,
                                      includeItemsFromAllDrives=True).execute().get("files", [])
        return files[0]["id"] if files else None

    def upload(self, folder_id, name, content, mime, file_id):
        from googleapiclient.http import MediaIoBaseUpload
        media = MediaIoBaseUpload(io.BytesIO(content), mimetype=mime, resumable=False)
        if file_id:  # mesma id: link compartilhado com o parceiro continua valendo
            return self.svc.files().update(fileId=file_id, media_body=media, supportsAllDrives=True).execute()["id"]
        meta = {"name": name, "parents": [folder_id]}
        return self.svc.files().create(body=meta, media_body=media, fields="id", supportsAllDrives=True).execute()["id"]
