"""Ponto de entrada lido pelo scheduler do Airflow: 1 entrada do YAML = 1 DAG."""
from pathlib import Path

from dag_factory.airflow_builder import to_airflow
from dag_factory.spec import load_yaml

for _spec in load_yaml(Path(__file__).parent / "config" / "pipelines.yaml"):
    globals()[_spec.dag_id] = to_airflow(_spec)
