"""Segredos: variável de ambiente em dev; Secret Manager em produção.

No Cloud Run os secrets são montados como env, então o caminho normal é o mesmo
nos dois casos. O Secret Manager direto só é usado se a env não existir.
"""
from __future__ import annotations

import os


class SecretMissing(KeyError):
    pass


class SecretSource:
    def __init__(self, env: dict[str, str] | None = None, project: str | None = None):
        self.env = os.environ if env is None else env
        self.project = project or self.env.get("GCP_PROJECT")

    def get(self, name: str) -> str:
        if self.env.get(name):
            return self.env[name]
        if self.env.get("ENV") == "production" and self.project:
            from google.cloud import secretmanager
            client = secretmanager.SecretManagerServiceClient()
            path = f"projects/{self.project}/secrets/{name}/versions/latest"
            return client.access_secret_version(name=path).payload.data.decode()
        raise SecretMissing(f"segredo {name} não encontrado (defina no .env ou no Secret Manager)")
