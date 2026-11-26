"""Motor para APIs de relatório ASSÍNCRONO (padrão DV360 / Google Ad Manager / Amazon):

    criar relatório -> aguardar (polling com backoff) -> baixar CSV -> parsear -> carregar

A API concreta entra como um `ReportBackend`; o motor cuida de timeout, backoff,
relatório vazio e da janela de datas.
"""
from __future__ import annotations

import csv
import io
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Callable

log = logging.getLogger("reports")


class Status(str, Enum):
    RUNNING = "RUNNING"
    DONE = "DONE"
    FAILED = "FAILED"


class ReportTimeout(TimeoutError):
    pass


class ReportFailed(RuntimeError):
    pass


@dataclass(frozen=True)
class ReportSpec:
    name: str
    dimensions: list[str]
    metrics: list[str]
    start: date
    end: date
    filters: dict = field(default_factory=dict)


class ReportBackend(ABC):
    @abstractmethod
    def create(self, spec: ReportSpec) -> str:
        """Dispara o relatório e devolve o id da execução."""

    @abstractmethod
    def status(self, run_id: str) -> tuple[Status, str | None]:
        """Devolve (status, url_de_download|mensagem_de_erro)."""

    @abstractmethod
    def download(self, url: str) -> str:
        """Baixa o conteúdo CSV."""


@dataclass
class PollPolicy:
    first_wait: float = 5.0
    factor: float = 1.6
    max_wait: float = 60.0
    timeout: float = 1800.0

    def waits(self):
        w = self.first_wait
        while True:
            yield w
            w = min(w * self.factor, self.max_wait)


def parse_csv(text: str, footer_marker: str | None = None) -> list[dict]:
    """CSV -> linhas. Corta rodapés de total que algumas APIs anexam ao arquivo."""
    lines = text.splitlines()
    if footer_marker:
        lines = [ln for ln in lines if ln.strip() and not ln.startswith(footer_marker)]
    rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
    return [r for r in rows if any(v not in ("", None) for v in r.values())]


def run_report(backend: ReportBackend, spec: ReportSpec, policy: PollPolicy | None = None,
               sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
               footer_marker: str | None = None) -> list[dict]:
    policy = policy or PollPolicy()
    run_id = backend.create(spec)
    log.info("relatório %s criado: %s", spec.name, run_id)
    started = clock()
    for wait in policy.waits():
        state, info = backend.status(run_id)
        if state is Status.DONE:
            rows = parse_csv(backend.download(info), footer_marker)
            log.info("relatório %s: %d linhas", spec.name, len(rows))
            return rows
        if state is Status.FAILED:
            raise ReportFailed(f"{spec.name}: {info}")
        if clock() - started + wait > policy.timeout:
            raise ReportTimeout(f"{spec.name} não terminou em {policy.timeout:.0f}s")
        sleep(wait)
    raise AssertionError("inalcançável")  # pragma: no cover
