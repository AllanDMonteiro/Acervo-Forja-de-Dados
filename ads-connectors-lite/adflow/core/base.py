"""Motor genérico: todo conector segue o mesmo ciclo (Template Method).

    authenticate -> extract (por conta) -> parse -> normalize -> load

O conector implementa só o que é específico da API. O motor cuida de janela de
datas, normalização de colunas, contagem de sucesso/falha e da carga.
"""
from __future__ import annotations

import logging
import os
import re
import unicodedata
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Iterable

from .flow import Flow
from .loaders import Loader

log = logging.getLogger("adflow")


class ExtractionFailed(RuntimeError):
    """Nenhuma conta foi extraída com sucesso: falha de coleta, não "sem entrega"."""


@dataclass
class Tally:
    ok: int = 0
    failed: int = 0


@dataclass(frozen=True)
class DateWindow:
    start: date
    end: date

    @classmethod
    def from_env_or_days(cls, days_back: int, today: date | None = None) -> "DateWindow":
        """DATE_START/DATE_END permitem backfill sem editar YAML."""
        if os.environ.get("DATE_START") and os.environ.get("DATE_END"):
            log.warning("janela sobrescrita por DATE_START/DATE_END")
            return cls(date.fromisoformat(os.environ["DATE_START"]), date.fromisoformat(os.environ["DATE_END"]))
        end = (today or date.today()) - timedelta(days=1)
        return cls(end - timedelta(days=days_back - 1), end)


def snake(name: str) -> str:
    """'Cost Per Click (BRL)' -> 'cost_per_click_brl'."""
    name = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    name = re.sub(r"[^a-zA-Z0-9]+", "_", name).strip("_").lower()
    return f"c_{name}" if name[:1].isdigit() else name or "col"


class Connector(ABC):
    name: str = "base"

    def __init__(self, flow: Flow, loader: Loader, secrets: "SecretSource"):
        self.flow = flow
        self.loader = loader
        self.secrets = secrets
        self.tally = Tally()

    # --- o que cada conector implementa -------------------------------------
    @abstractmethod
    def authenticate(self) -> None: ...

    @abstractmethod
    def extract(self, account: dict, window: DateWindow) -> Any:
        """Chama a API para UMA conta e devolve a resposta bruta."""

    @abstractmethod
    def parse(self, raw: Any, account: dict) -> Iterable[dict]:
        """Transforma a resposta bruta em linhas planas."""

    # --- o ciclo, igual para todos -------------------------------------------
    def run(self, today: date | None = None) -> int:
        window = DateWindow.from_env_or_days(self.flow.days_back, today)
        log.info("flow %s | janela %s..%s", self.flow.job_name, window.start, window.end)
        self.authenticate()

        rows: list[dict] = []
        for account in self.flow.accounts:
            try:
                raw = self.extract(account, window)
                rows.extend(self.parse(raw, account))
                self.tally.ok += 1
            except Exception:  # uma conta ruim não derruba as outras...
                log.exception("falha na conta %s", account.get("id"))
                self.tally.failed += 1

        if self.tally.ok == 0:  # ...mas nenhuma conta OK vira job vermelho
            raise ExtractionFailed(f"{self.tally.failed} conta(s) falharam, nenhuma extraída")
        if not rows:
            log.info("chamadas OK e zero linhas: sem entrega no período")
            return 0

        rows = [{snake(k): v for k, v in r.items()} for r in rows]
        loaded = self.loader.load(self.flow, rows, window)
        if self.tally.failed:
            # carregou o que deu, mas sinaliza para o retry do job
            raise ExtractionFailed(f"{self.tally.failed} conta(s) falharam ({loaded} linhas carregadas)")
        return loaded


from .secrets import SecretSource  # noqa: E402  (evita import circular na anotação)
