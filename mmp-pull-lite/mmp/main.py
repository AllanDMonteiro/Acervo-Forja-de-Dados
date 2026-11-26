"""Cloud Run Job: python -m mmp.main  (config via env)

MMP_TOKEN, APP_IDS=app1,app2, BQ_DATASET=project.dataset, DAYS_BACK=3
"""
from __future__ import annotations

import json
import logging
import os
from datetime import date, timedelta

from .pull import MmpClient, run
from .sinks import BigQuerySink

REPORTS = ["installs_report", "in_app_events_report"]


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    end = date.fromisoformat(os.environ["DATE_END"]) if os.environ.get("DATE_END") else date.today() - timedelta(days=1)
    start = date.fromisoformat(os.environ["DATE_START"]) if os.environ.get("DATE_START") else end - timedelta(days=int(os.environ.get("DAYS_BACK", 3)) - 1)
    ds = os.environ["BQ_DATASET"]
    summary = run(MmpClient(os.environ["MMP_TOKEN"]), BigQuerySink(), os.environ["APP_IDS"].split(","),
                  {r: f"{ds}.{r}" for r in REPORTS}, start, end)
    logging.info("resumo: %s", json.dumps(summary))
    if summary["failed"]:
        raise SystemExit(f"{len(summary['failed'])} fatia(s) falharam")


if __name__ == "__main__":
    main()
