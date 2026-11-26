"""Endpoint de push do Pub/Sub para Cloud Run.

Push em vez de pull: o Cloud Run escala por requisição (inclusive para zero) e a
concorrência/backpressure fica com o próprio serviço (--concurrency).
O status HTTP é o ack: 2xx confirma, 5xx faz o Pub/Sub reentregar.
"""
from __future__ import annotations

import base64
import json
import os

from flask import Flask, jsonify, request

from .worker import ListPublisher, PubSubPublisher, run_flow


def create_app(publisher=None) -> Flask:
    app = Flask(__name__)
    topic = os.environ.get("LOGS_TOPIC")
    logs = publisher or (PubSubPublisher(topic) if topic else ListPublisher())

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.post("/pubsub")
    def pubsub_push():
        envelope = request.get_json(silent=True) or {}
        try:
            data = json.loads(base64.b64decode(envelope["message"]["data"]))
        except (KeyError, ValueError, TypeError):
            return jsonify(error="envelope Pub/Sub inválido"), 204  # ack: lixo não deve voltar
        outcome = run_flow(data, logs)
        body = {"rows": outcome.rows, "error": outcome.error}
        return jsonify(body), (200 if outcome.ack else 500)

    @app.post("/run")  # execução manual/síncrona para testes (sem Pub/Sub)
    def run_direct():
        outcome = run_flow(request.get_json(force=True), logs)
        return jsonify(rows=outcome.rows, error=outcome.error), (200 if outcome.ack else 500)

    return app


app = create_app()
