"""Parte pura do gerador: YAML -> especificação de DAGs/tasks.

Não importa Airflow, então dá para testar e validar o YAML no CI sem subir um
Composer. A camada `airflow_builder` só traduz esta spec em objetos do Airflow.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

DEFAULTS = {
    "schedule": "0 6 * * *",
    "retries": 3,
    "retry_delay_minutes": 5,
    "resources": {"request_cpu": "100m", "request_memory": "256Mi", "limit_cpu": "500m", "limit_memory": "1Gi"},
    "namespace": "singer",
}
REQUIRED = ("client", "source", "image", "stream", "project_id", "dataset", "table_template", "accounts")
_SLUG = re.compile(r"[^a-z0-9_]+")


class SpecError(ValueError):
    pass


def slug(text: str) -> str:
    return _SLUG.sub("_", str(text).lower()).strip("_")


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    image: str
    env: dict[str, str]                 # config não sensível -> env var do pod
    secret_env: dict[str, str]          # ENV_DO_POD -> nome da Airflow Variable / secret
    resources: dict[str, str]


@dataclass(frozen=True)
class DagSpec:
    dag_id: str
    schedule: str
    retries: int
    retry_delay_minutes: int
    tags: tuple[str, ...]
    namespace: str
    tasks: list[TaskSpec] = field(default_factory=list)


def build_specs(pipelines: list[dict], defaults: dict | None = None) -> list[DagSpec]:
    base = {**DEFAULTS, **(defaults or {})}
    specs, seen = [], set()
    for i, p in enumerate(pipelines):
        missing = [k for k in REQUIRED if not p.get(k)]
        if missing:
            raise SpecError(f"pipeline #{i} sem {missing}")
        if any(k.lower() in {"token", "access_token", "password", "secret"} for k in p.get("config", {})):
            raise SpecError(f"pipeline #{i}: segredo em 'config'; use o bloco 'secrets'")

        cfg = {**base, **p}
        dag_id = f"{slug(p['client'])}__{slug(p['source'])}__{slug(p['stream'])}"
        if dag_id in seen:
            raise SpecError(f"dag_id duplicado: {dag_id}")
        seen.add(dag_id)

        tasks = []
        for acc in p["accounts"]:
            acc_id = str(acc["id"] if isinstance(acc, dict) else acc)
            table = p["table_template"].format(account_id=slug(acc_id), client=slug(p["client"]))
            env = {
                "TAP_STREAM": p["stream"],
                "ACCOUNT_ID": acc_id,
                "START_DATE": str(p.get("start_date", "")),
                "TARGET_PROJECT": p["project_id"],
                "TARGET_DATASET": p["dataset"],
                "TARGET_TABLE": table,
                **{k.upper(): str(v) for k, v in p.get("config", {}).items()},
            }
            tasks.append(TaskSpec(
                task_id=f"sync_{slug(acc_id)}",
                image=p["image"],
                env=env,
                secret_env=dict(p.get("secrets", {})),
                resources={**base["resources"], **p.get("resources", {})},
            ))
        specs.append(DagSpec(
            dag_id=dag_id, schedule=cfg["schedule"], retries=int(cfg["retries"]),
            retry_delay_minutes=int(cfg["retry_delay_minutes"]),
            tags=("singer", slug(p["client"]), slug(p["source"])), namespace=cfg["namespace"], tasks=tasks,
        ))
    return specs


def load_yaml(path: str | Path) -> list[DagSpec]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return build_specs(data.get("pipelines", []), data.get("defaults"))
