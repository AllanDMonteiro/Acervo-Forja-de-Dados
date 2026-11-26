from datetime import date

import pytest

from adflow.core.base import Connector, DateWindow, ExtractionFailed, snake
from adflow.core.flow import Flow
from adflow.core.loaders import MemoryLoader
from adflow.core.secrets import SecretSource


def make_flow(**kw):
    base = dict(connector="fake", client="c", brand="b", slug="s", table="t", project="p",
                dataset="d", accounts=[{"id": "1"}, {"id": "2"}], days_back=3)
    return Flow(**{**base, **kw})


class Fake(Connector):
    def __init__(self, *a, payload=None, broken=(), **kw):
        super().__init__(*a, **kw)
        self.payload, self.broken = payload or {}, set(broken)

    def authenticate(self):
        pass

    def extract(self, account, window):
        if account["id"] in self.broken:
            raise RuntimeError("api down")
        return self.payload.get(account["id"], [])

    def parse(self, raw, account):
        return raw


def run(flow, **kw):
    loader = MemoryLoader()
    n = Fake(flow, loader, SecretSource({}), **kw).run(today=date(2026, 1, 10))
    return n, loader


def test_happy_path_normalizes_columns():
    n, loader = run(make_flow(), payload={"1": [{"date": "2026-01-09", "Cost (BRL)": 1}]})
    assert n == 1 and loader.tables["t"] == [{"date": "2026-01-09", "cost_brl": 1}]


def test_empty_but_successful_is_not_failure():
    n, _ = run(make_flow())
    assert n == 0


def test_all_accounts_failing_raises():
    with pytest.raises(ExtractionFailed, match="nenhuma"):
        run(make_flow(), broken={"1", "2"})


def test_partial_failure_loads_then_raises():
    with pytest.raises(ExtractionFailed, match="1 linhas"):
        run(make_flow(), payload={"1": [{"date": "2026-01-09"}]}, broken={"2"})


def test_upsert_replaces_only_days_in_batch():
    loader = MemoryLoader()
    flow = make_flow(accounts=[{"id": "1"}])
    loader.tables["t"] = [{"date": "2026-01-01", "v": "old"}, {"date": "2026-01-09", "v": "old"}]
    Fake(flow, loader, SecretSource({}), payload={"1": [{"date": "2026-01-09", "v": "new"}]}).run()
    assert sorted(r["v"] for r in loader.tables["t"]) == ["new", "old"]
    assert {"date": "2026-01-01", "v": "old"} in loader.tables["t"]


def test_window_default_and_override(monkeypatch):
    assert DateWindow.from_env_or_days(3, date(2026, 1, 10)) == DateWindow(date(2026, 1, 7), date(2026, 1, 9))
    monkeypatch.setenv("DATE_START", "2025-01-01")
    monkeypatch.setenv("DATE_END", "2025-01-31")
    assert DateWindow.from_env_or_days(3).end == date(2025, 1, 31)


def test_snake():
    assert snake("Custo por Clique (R$)") == "custo_por_clique_r"
    assert snake("7d_click") == "c_7d_click"
