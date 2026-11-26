"""Executa um FlowRequest e publica eventos de log (info / success / error).

Política de reentrega do Pub/Sub:
- sucesso ou erro PERMANENTE (mensagem inválida)  -> ack (não reentregar)
- erro TRANSITÓRIO (API fora, timeout, quota)     -> nack (Pub/Sub tenta de novo com backoff)
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Callable, Protocol

from .contracts import AuthExpired, FlowRequest, InvalidMessage
from .registry import DESTINATIONS, SOURCES, TRANSFORMS, load_builtins, resolve

log = logging.getLogger("runner")


class LogPublisher(Protocol):
    def publish(self, flow_id: str, level: str, message: str, **extra) -> None: ...


class ListPublisher:
    def __init__(self):
        self.events: list[dict] = []

    def publish(self, flow_id, level, message, **extra):
        self.events.append({"flow_id": flow_id, "level": level, "message": message, **extra})


class PubSubPublisher:
    """Publica no tópico de logs que a API de controle consome para mostrar ao usuário."""

    def __init__(self, topic_path: str):
        import json

        from google.cloud import pubsub_v1
        self._json, self._client, self._topic = json, pubsub_v1.PublisherClient(), topic_path

    def publish(self, flow_id, level, message, **extra):
        payload = self._json.dumps({"flow_id": flow_id, "level": level, "message": message, **extra})
        self._client.publish(self._topic, payload.encode())


@dataclass
class Outcome:
    ack: bool
    rows: int = 0
    error: str | None = None


def run_flow(data: dict, logs: LogPublisher,
             renew_credential: Callable[[str], None] | None = None) -> Outcome:
    load_builtins()
    try:
        req = FlowRequest.parse(data)
    except InvalidMessage as exc:
        logs.publish(str(data.get("flow_id", "?")), "error", f"mensagem inválida: {exc}")
        return Outcome(ack=True, error=str(exc))

    started = time.monotonic()
    logs.publish(req.flow_id, "info", f"extraindo de {req.source['type']}")
    try:
        src_cls = resolve(SOURCES, req.source["type"], "source")
        dst_cls = resolve(DESTINATIONS, req.destination["type"], "destination")
        transforms = [resolve(TRANSFORMS, t["type"], "transform")(t) for t in req.transform]

        source = src_cls(req.source.get("params", {}), req.source.get("credential"))
        try:
            rows = source.extract()
        except AuthExpired as exc:  # token expirado: renova e tenta UMA vez
            if not renew_credential:
                raise
            logs.publish(req.flow_id, "info", "credencial expirada, renovando")
            renew_credential(str(exc))
            rows = source.extract()

        for t in transforms:
            rows = t.apply(rows)
        n = dst_cls(req.destination).load(rows) if rows else 0
    except InvalidMessage as exc:
        logs.publish(req.flow_id, "error", str(exc))
        return Outcome(ack=True, error=str(exc))
    except Exception as exc:
        log.exception("flow %s falhou", req.flow_id)
        logs.publish(req.flow_id, "error", f"{type(exc).__name__}: {exc}")
        return Outcome(ack=False, error=str(exc))

    logs.publish(req.flow_id, "success", f"{n} linhas carregadas",
                 rows=n, seconds=round(time.monotonic() - started, 2))
    return Outcome(ack=True, rows=n)
