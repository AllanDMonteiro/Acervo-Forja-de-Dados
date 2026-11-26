"""Contrato da mensagem e interfaces de fonte/destino.

Mensagem (JSON no Pub/Sub):
{
  "flow_id": "f-123",
  "source":      {"type": "HTTP_JSON", "params": {...}, "credential": "SECRET_NAME"},
  "transform":   [{"type": "TAXONOMY", "field": "campaign_name", "separator": "_", "columns": [...]}],
  "destination": {"type": "BIGQUERY", "project": "p", "dataset": "d", "table": "t",
                  "mode": "upsert", "keys": ["date", "campaign_id"]}
}
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class InvalidMessage(ValueError):
    """Erro permanente: a mensagem nunca vai funcionar, não adianta reentregar."""


class AuthExpired(RuntimeError):
    """Fonte respondeu 401: renovar credencial e tentar uma vez de novo."""


@dataclass
class FlowRequest:
    flow_id: str
    source: dict
    destination: dict
    transform: list[dict] = field(default_factory=list)

    @classmethod
    def parse(cls, data: dict) -> "FlowRequest":
        try:
            req = cls(flow_id=str(data["flow_id"]), source=dict(data["source"]),
                      destination=dict(data["destination"]), transform=list(data.get("transform", [])))
        except (KeyError, TypeError) as exc:
            raise InvalidMessage(f"mensagem incompleta: {exc}") from exc
        for part, name in ((req.source, "source"), (req.destination, "destination")):
            if "type" not in part:
                raise InvalidMessage(f"{name} sem 'type'")
        mode = req.destination.get("mode", "truncate_insert")
        if mode not in {"truncate_insert", "upsert", "append"}:
            raise InvalidMessage(f"mode inválido: {mode}")
        if mode == "upsert" and not req.destination.get("keys"):
            raise InvalidMessage("upsert exige 'keys'")
        return req


class Source(ABC):
    def __init__(self, params: dict, credential: str | None):
        self.params, self.credential = params, credential

    @abstractmethod
    def extract(self) -> list[dict]: ...


class Transform(ABC):
    def __init__(self, cfg: dict):
        self.cfg = cfg

    @abstractmethod
    def apply(self, rows: list[dict]) -> list[dict]: ...


class Destination(ABC):
    def __init__(self, cfg: dict):
        self.cfg = cfg

    @abstractmethod
    def load(self, rows: list[dict]) -> int: ...
