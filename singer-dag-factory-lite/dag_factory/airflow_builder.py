"""Traduz DagSpec -> DAG do Airflow, com um KubernetesPodOperator por conta."""
from __future__ import annotations

from datetime import datetime, timedelta

from .spec import DagSpec


def to_airflow(spec: DagSpec, variable_getter=None):
    from airflow import DAG
    from airflow.models import Variable
    from airflow.providers.cncf.kubernetes.operators.pod import KubernetesPodOperator
    from kubernetes.client import models as k8s

    get_var = variable_getter or (lambda name: Variable.get(name))

    dag = DAG(
        dag_id=spec.dag_id,
        schedule=spec.schedule,
        start_date=datetime(2024, 1, 1),
        catchup=False,
        max_active_runs=1,
        tags=list(spec.tags),
        default_args={"retries": spec.retries, "retry_delay": timedelta(minutes=spec.retry_delay_minutes)},
    )
    for t in spec.tasks:
        # segredos resolvidos em tempo de execução via template Jinja: nunca ficam no código nem no YAML
        secret_env = {env: f"{{{{ var.value.{var} }}}}" for env, var in t.secret_env.items()}
        KubernetesPodOperator(
            task_id=t.task_id,
            name=t.task_id.replace("_", "-"),
            namespace=spec.namespace,
            image=t.image,
            env_vars={**t.env, **secret_env},
            container_resources=k8s.V1ResourceRequirements(
                requests={"cpu": t.resources["request_cpu"], "memory": t.resources["request_memory"]},
                limits={"cpu": t.resources["limit_cpu"], "memory": t.resources["limit_memory"]},
            ),
            get_logs=True,
            on_finish_action="delete_pod",
            dag=dag,
        )
    return dag
