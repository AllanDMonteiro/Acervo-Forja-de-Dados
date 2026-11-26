"""Cloud Run Job diário.

env: CONTROL_SHEET_ID, CONTROL_TAB, DELIVERED_SQL (default sql/delivered.sql), ALERT_WEBHOOK (opcional)
"""
from __future__ import annotations

import logging
import os
from datetime import date

from .core import Thresholds, alerts, evaluate, format_alert
from .io import notify, parse_control_rows, read_delivered, read_sheet


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    lines, errors = parse_control_rows(read_sheet(os.environ["CONTROL_SHEET_ID"], os.environ.get("CONTROL_TAB", "controle")))
    for e in errors:
        logging.warning("planilha: %s", e)
    delivered = read_delivered(os.environ.get("DELIVERED_SQL", "sql/delivered.sql"), [l.line_id for l in lines])
    th = Thresholds(under=float(os.environ.get("UNDER", 0.9)), over=float(os.environ.get("OVER", 1.15)))
    statuses = [evaluate(l, delivered.get((l.line_id, l.kpi), 0.0), date.today(), th) for l in lines]
    msgs = [format_alert(s) for s in alerts(statuses)] + [f"[PLANILHA] {e}" for e in errors]
    logging.info("%d linhas avaliadas, %d alertas", len(statuses), len(msgs))
    if os.environ.get("ALERT_WEBHOOK"):
        notify(os.environ["ALERT_WEBHOOK"], msgs)


if __name__ == "__main__":
    main()
