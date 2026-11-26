from datetime import date

import pytest
import yaml
from pathlib import Path

from reports.engine import PollPolicy, ReportBackend, ReportFailed, ReportSpec, ReportTimeout, Status, parse_csv, run_report
from reports.job import build_specs

SPEC = ReportSpec("r", ["date"], ["impressions"], date(2026, 1, 1), date(2026, 1, 2))
CSV = "date,impressions\n2026-01-01,10\n2026-01-02,20\n,\nTotal,30\n"


class Fake(ReportBackend):
    def __init__(self, states):
        self.states, self.created = list(states), 0

    def create(self, spec):
        self.created += 1
        return "run-1"

    def status(self, run_id):
        return self.states.pop(0)

    def download(self, url):
        assert url == "https://dl"
        return CSV


class Clock:
    def __init__(self):
        self.t, self.slept = 0.0, []

    def sleep(self, s):
        self.slept.append(s)
        self.t += s

    def now(self):
        return self.t


def test_polls_with_backoff_until_done():
    c = Clock()
    be = Fake([(Status.RUNNING, None)] * 3 + [(Status.DONE, "https://dl")])
    rows = run_report(be, SPEC, PollPolicy(first_wait=1, factor=2, max_wait=3), c.sleep, c.now, footer_marker="Total")
    assert rows == [{"date": "2026-01-01", "impressions": "10"}, {"date": "2026-01-02", "impressions": "20"}]
    assert c.slept == [1, 2, 3]  # backoff limitado ao max_wait


def test_failed_report_raises():
    with pytest.raises(ReportFailed, match="quota"):
        run_report(Fake([(Status.FAILED, "quota")]), SPEC, sleep=lambda s: None)


def test_timeout():
    c = Clock()
    be = Fake([(Status.RUNNING, None)] * 100)
    with pytest.raises(ReportTimeout):
        run_report(be, SPEC, PollPolicy(first_wait=10, factor=1, timeout=35), c.sleep, c.now)
    assert c.t <= 35


def test_parse_csv_skips_blank_rows():
    assert parse_csv("a,b\n1,2\n,\n") == [{"a": "1", "b": "2"}]


def test_build_specs_window():
    cfg = yaml.safe_load((Path(__file__).resolve().parents[1] / "configs/example.yaml").read_text())
    specs = build_specs(cfg, days=7, today=date(2026, 1, 10))
    assert [s.name for s in specs] == ["delivery_by_device", "delivery_by_region"]
    assert (specs[0].start, specs[0].end) == (date(2026, 1, 3), date(2026, 1, 9))
