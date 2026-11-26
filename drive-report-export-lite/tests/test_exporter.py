from datetime import date
from pathlib import Path

import pytest

from exporter.core import Partner, export_partner, file_name, period_for, to_csv
from exporter.main import load_partners


@pytest.mark.parametrize("kind,today,expected", [
    ("daily", date(2026, 3, 1), (date(2026, 2, 28), date(2026, 2, 28))),
    ("weekly", date(2026, 1, 14), (date(2026, 1, 5), date(2026, 1, 11))),      # quarta -> seg..dom anteriores
    ("monthly", date(2026, 3, 15), (date(2026, 2, 1), date(2026, 2, 28))),
    ("monthly", date(2026, 1, 3), (date(2025, 12, 1), date(2025, 12, 31))),
])
def test_closed_periods(kind, today, expected):
    assert period_for(kind, today) == expected


def test_file_names_are_deterministic():
    p = Partner("Partner A / BR", "f", "sql")
    assert file_name(p, date(2026, 2, 1), date(2026, 2, 28)) == "partner-a-br_2026-02.csv"


def test_csv_excel_friendly():
    out = to_csv([{"campanha": "Ação", "imp": 1}])
    assert out.startswith("﻿".encode()) and b"campanha;imp" in out


class WH:
    def __init__(self, rows):
        self.rows, self.params = rows, None

    def query(self, sql, params):
        self.params = params
        return self.rows


class Drive:
    def __init__(self, existing=None):
        self.existing, self.uploads = existing, []

    def find(self, folder, name):
        return self.existing

    def upload(self, folder, name, content, mime, file_id):
        self.uploads.append((folder, name, file_id))
        return file_id or "new"


def test_export_creates_then_replaces():
    p = Partner("pa", "folder", "SELECT 1", period="monthly")
    r = export_partner(p, WH([{"a": 1}]), d := Drive(), date(2026, 3, 10))
    assert r["status"] == "criado" and d.uploads == [("folder", "pa_2026-02.csv", None)]
    r = export_partner(p, WH([{"a": 1}]), d := Drive(existing="id-1"), date(2026, 3, 10))
    assert r["status"] == "substituido" and d.uploads[0][2] == "id-1"


def test_empty_result_is_not_uploaded():
    d = Drive()
    assert export_partner(Partner("pa", "f", "q"), WH([]), d, date(2026, 3, 10))["status"] == "vazio"
    assert d.uploads == []


def test_shipped_config_loads():
    ps = load_partners(str(Path(__file__).resolve().parents[1] / "configs/partners.yaml"))
    assert [p.fmt for p in ps] == ["xlsx", "csv"] and "@start_date" in ps[0].sql
