from datetime import date

from mmp.pull import MmpClient, PullRequest, find_gaps, run
from mmp.sinks import MemorySink


class Resp:
    def __init__(self, status, text="", headers=None):
        self.status_code, self.text, self.headers = status, text, headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class Http:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def get(self, url, **kw):
        self.calls.append((url, kw["params"]))
        return self.responses.pop(0)


CSV = "﻿Install Time,Media Source,Event Name\n2026-01-01 10:00,meta,\n"


def test_retry_respects_retry_after():
    slept = []
    http = Http([Resp(429, headers={"Retry-After": "7"}), Resp(200, CSV)])
    rows = MmpClient("t", http, sleep=slept.append).fetch(PullRequest("app", "installs_report", date(2026, 1, 1)))
    assert slept == [7.0]
    assert rows == [{"install_time": "2026-01-01 10:00", "media_source": "meta", "event_name": None,
                     "app_id": "app", "report": "installs_report", "report_date": "2026-01-01"}]


def test_reprocess_does_not_duplicate_and_reports_gaps():
    sink = MemorySink()
    for _ in range(2):  # roda duas vezes a mesma janela
        http = Http([Resp(200, CSV), Resp(200, "Install Time\n")])
        s = run(MmpClient("t", http, sleep=lambda s: None), sink, ["app"], {"installs_report": "t"},
                date(2026, 1, 1), date(2026, 1, 2))
    assert len(sink.tables["t"]) == 1
    assert s["gaps"] == {"app/installs_report": ["2026-01-02"]}


def test_one_failing_day_does_not_stop_others():
    http = Http([Resp(400), Resp(200, CSV)])
    s = run(MmpClient("t", http, retries=0), MemorySink(), ["app"], {"installs_report": "t"},
            date(2026, 1, 1), date(2026, 1, 2))
    assert len(s["failed"]) == 1 and s["rows"] == 1


def test_find_gaps():
    assert find_gaps({"2026-01-01"}, date(2026, 1, 1), date(2026, 1, 3)) == ["2026-01-02", "2026-01-03"]
