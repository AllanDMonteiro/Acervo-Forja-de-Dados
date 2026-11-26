import base64
import json

import pytest

from runner.contracts import AuthExpired, Source
from runner.destinations.bigquery import merge_sql
from runner.destinations.memory import STORE
from runner.registry import source
from runner.worker import ListPublisher, run_flow
from runner.app import create_app

CALLS = {"n": 0}


@source("STATIC")
class Static(Source):
    def extract(self):
        return list(self.params["rows"])


@source("BROKEN")
class Broken(Source):
    def extract(self):
        raise TimeoutError("api fora")


@source("EXPIRING")
class Expiring(Source):
    def extract(self):
        CALLS["n"] += 1
        if CALLS["n"] == 1:
            raise AuthExpired("TOKEN")
        return [{"id": 1}]


def msg(src_type="STATIC", rows=None, **dest):
    return {"flow_id": "f1",
            "source": {"type": src_type, "params": {"rows": rows or []}},
            "destination": {"type": "MEMORY", "table": "t", **dest}}


@pytest.fixture(autouse=True)
def clean():
    STORE.clear()
    CALLS["n"] = 0


def test_success_publishes_info_and_success():
    logs = ListPublisher()
    out = run_flow(msg(rows=[{"a": 1}]), logs)
    assert out.ack and out.rows == 1 and STORE["t"] == [{"a": 1}]
    assert [e["level"] for e in logs.events] == ["info", "success"]


def test_invalid_message_is_acked_not_retried():
    out = run_flow({"flow_id": "x", "source": {}}, ListPublisher())
    assert out.ack and ("incompleta" in out.error or "type" in out.error)


def test_unknown_connector_is_permanent():
    out = run_flow(msg(src_type="NOPE"), ListPublisher())
    assert out.ack and "desconhecido" in out.error


def test_transient_error_is_nacked():
    logs = ListPublisher()
    out = run_flow(msg(src_type="BROKEN"), logs)
    assert not out.ack and logs.events[-1]["level"] == "error"


def test_auth_expired_renews_once():
    renewed = []
    out = run_flow(msg(src_type="EXPIRING"), ListPublisher(), renew_credential=renewed.append)
    assert out.ack and out.rows == 1 and renewed == ["TOKEN"]


def test_upsert_requires_keys_and_replaces_by_key():
    assert run_flow(msg(rows=[{"k": 1}], mode="upsert"), ListPublisher()).error.startswith("upsert")
    run_flow(msg(rows=[{"k": 1, "v": "a"}, {"k": 2, "v": "a"}], mode="upsert", keys=["k"]), ListPublisher())
    run_flow(msg(rows=[{"k": 2, "v": "b"}], mode="upsert", keys=["k"]), ListPublisher())
    assert sorted((r["k"], r["v"]) for r in STORE["t"]) == [(1, "a"), (2, "b")]


def test_taxonomy_transform():
    m = msg(rows=[{"campaign_name": "BR_AWARENESS_VIDEO"}, {"campaign_name": "fora-do-padrao"}])
    m["transform"] = [{"type": "TAXONOMY", "field": "campaign_name", "columns": ["pais", "objetivo", "formato"]}]
    run_flow(m, ListPublisher())
    ok, bad = STORE["t"]
    assert (ok["pais"], ok["formato"], ok["taxonomy_ok"]) == ("BR", "VIDEO", True)
    assert bad["taxonomy_ok"] is False


def test_merge_sql():
    sql = merge_sql("p.d.t", "p.d.s", ["date", "id"], ["date", "id", "spend"])
    assert "ON T.`date` = S.`date` AND T.`id` = S.`id`" in sql
    assert "UPDATE SET `spend` = S.`spend`" in sql


def test_push_endpoint_ack_and_nack():
    client = create_app(ListPublisher()).test_client()
    def push(m):
        return client.post("/pubsub", json={"message": {"data": base64.b64encode(json.dumps(m).encode()).decode()}})
    assert push(msg(rows=[{"a": 1}])).status_code == 200
    assert push(msg(src_type="BROKEN")).status_code == 500
    assert client.post("/pubsub", json={"bad": 1}).status_code == 204
