"""python -m adflow.cli configs/meta_ads/agency_a/brand_a/flow_campaign.yaml [--sink csv|bq|memory]

No contêiner, o caminho vem de FLOW_CONFIG_PATH: uma imagem, N jobs.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys

from adflow.connectors import get_connector
from adflow.core.flow import load_flow
from adflow.core.loaders import BigQueryLoader, CsvLoader, MemoryLoader
from adflow.core.secrets import SecretSource


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="adflow")
    p.add_argument("flow", nargs="?", default=os.environ.get("FLOW_CONFIG_PATH"))
    p.add_argument("--sink", choices=["bq", "csv", "memory"], default=os.environ.get("SINK", "csv"))
    args = p.parse_args(argv)
    if not args.flow:
        p.error("informe o flow ou defina FLOW_CONFIG_PATH")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    flow = load_flow(args.flow)
    loader = {"bq": BigQueryLoader, "csv": CsvLoader, "memory": MemoryLoader}[args.sink]()
    connector = get_connector(flow.connector)(flow, loader, SecretSource())
    connector.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
