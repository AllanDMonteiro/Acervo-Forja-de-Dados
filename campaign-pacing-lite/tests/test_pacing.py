from datetime import date

import pytest

from pacing.core import Flag, Line, Thresholds, alerts, evaluate, format_alert
from pacing.io import _num, parse_control_rows

L = Line("L1", "Camp A", date(2026, 1, 1), date(2026, 1, 10), goal=10_000)


@pytest.mark.parametrize("delivered,flag", [(5_000, Flag.OK), (3_000, Flag.UNDER), (7_000, Flag.OVER), (0, Flag.NO_DELIVERY)])
def test_flags_mid_flight(delivered, flag):
    # hoje = dia 6 -> 5 dias consolidados -> esperado 5.000
    s = evaluate(L, delivered, date(2026, 1, 6))
    assert s.expected == 5_000 and s.flag is flag


def test_remaining_daily():
    s = evaluate(L, 4_000, date(2026, 1, 6))
    assert s.remaining_daily == 6_000 / 5


def test_not_started_grace_and_ended():
    assert evaluate(L, 0, date(2025, 12, 31)).flag is Flag.NOT_STARTED
    assert evaluate(L, 0, date(2026, 1, 1)).notes == ["período de carência"]
    ended = evaluate(L, 9_000, date(2026, 1, 15))
    assert ended.flag is Flag.ENDED and ended.notes == ["encerrou com 90% da meta"]


def test_alerts_sorted_by_severity_and_message():
    sts = [evaluate(L, d, date(2026, 1, 6)) for d in (5_000, 4_000, 1_000, 6_500)]
    out = alerts(sts)
    assert [s.delivered for s in out] == [1_000, 6_500, 4_000]
    assert format_alert(out[0]).startswith("[SUBENTREGA] Camp A / L1: entregue 1.000 de 5.000 esperados (20%)")


def test_custom_thresholds():
    assert evaluate(L, 4_000, date(2026, 1, 6), Thresholds(under=0.7)).flag is Flag.OK


@pytest.mark.parametrize("raw,val", [("1.234.567", 1234567), ("1,234,567", 1234567), ("1.234,5", 1234.5), ("", 0), ("2500.0", 2500)])
def test_number_formats(raw, val):
    assert _num(raw) == val


def test_parse_control_rows_reports_bad_lines():
    rows = [
        {"Line_ID": "L1", "Campaign": "A", "Start": "01/01/2026", "End": "2026-01-31", "Goal": "1.000.000", "KPI": "Impressions"},
        {"Line_ID": "L2", "Campaign": "B", "Start": "", "End": "2026-01-31", "Goal": "10"},
        {"Line_ID": "", "Campaign": "", "Start": "", "End": "", "Goal": ""},  # linha vazia: ignorada
        {"Line_ID": "L3", "Campaign": "C", "Start": "31/02/2026", "End": "2026-03-31", "Goal": "10"},
    ]
    lines, errors = parse_control_rows(rows)
    assert [l.line_id for l in lines] == ["L1"] and lines[0].goal == 1_000_000 and lines[0].kpi == "impressions"
    assert errors[0].startswith("linha 3: faltando ['start']") and errors[1].startswith("linha 5:")
