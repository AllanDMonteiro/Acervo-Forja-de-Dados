"""python -m exporter.main configs/partners.yaml"""
from __future__ import annotations

import json
import logging
import sys
from datetime import date
from pathlib import Path

import yaml

from .core import Partner, export_partner
from .gcp import BigQueryWarehouse, GoogleDrive


def load_partners(path: str) -> list[Partner]:
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    base = Path(path).parent
    return [Partner(slug=p["slug"], folder_id=p["folder_id"], period=p.get("period", "monthly"),
                    fmt=p.get("format", "csv"), sql=(base / p["sql_file"]).read_text(encoding="utf-8"))
            for p in cfg["partners"]]


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    path = (argv or sys.argv[1:] or ["configs/partners.yaml"])[0]
    wh, drive, failed = BigQueryWarehouse(), GoogleDrive(), []
    for p in load_partners(path):
        try:
            logging.info(json.dumps(export_partner(p, wh, drive, date.today()), ensure_ascii=False))
        except Exception:
            logging.exception("falha no parceiro %s", p.slug)
            failed.append(p.slug)
    if failed:
        raise SystemExit(f"falharam: {failed}")
    return 0


if __name__ == "__main__":
    main()
