"""connectorType -> classe. Registrar é decorar a classe; o worker não muda."""
from __future__ import annotations

from .contracts import InvalidMessage

SOURCES: dict[str, type] = {}
TRANSFORMS: dict[str, type] = {}
DESTINATIONS: dict[str, type] = {}


def _register(table: dict, name: str):
    def deco(cls):
        table[name] = cls
        return cls
    return deco


def source(name):
    return _register(SOURCES, name)


def transform(name):
    return _register(TRANSFORMS, name)


def destination(name):
    return _register(DESTINATIONS, name)


def resolve(table: dict, name: str, kind: str):
    if name not in table:
        raise InvalidMessage(f"{kind} desconhecido: {name}")
    return table[name]


def load_builtins() -> None:
    from .sources import http_json  # noqa: F401
    from .sources import taxonomy  # noqa: F401
    from .destinations import bigquery, memory  # noqa: F401
