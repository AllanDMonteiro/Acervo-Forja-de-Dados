from pathlib import Path

import pytest

from dag_factory.spec import SpecError, build_specs, load_yaml

YAML = Path(__file__).resolve().parents[1] / "dags/config/pipelines.yaml"


def base(**kw):
    p = dict(client="Client A", source="facebook", image="img:1", stream="ads_insights",
             project_id="p", dataset="d", table_template="t_{account_id}", accounts=[{"id": "act-1"}])
    return {**p, **kw}


def test_shipped_yaml_is_valid():
    specs = load_yaml(YAML)
    assert [s.dag_id for s in specs] == ["client_a__facebook__ads_insights", "client_a__tiktok__ad_insights_daily"]
    fb, tt = specs
    assert len(fb.tasks) == 2 and fb.schedule == "15 6 * * *" and tt.schedule == "45 6 * * *"
    assert tt.tasks[0].resources["limit_memory"] == "2Gi" and tt.tasks[0].resources["request_cpu"] == "100m"


def test_one_task_per_account_with_env():
    (spec,) = build_specs([base(accounts=["1", {"id": "2"}], config={"window": 7})])
    assert [t.task_id for t in spec.tasks] == ["sync_1", "sync_2"]
    assert spec.tasks[1].env["TARGET_TABLE"] == "t_2" and spec.tasks[1].env["WINDOW"] == "7"


def test_missing_field():
    with pytest.raises(SpecError, match="image"):
        build_specs([base(image="")])


def test_secret_in_config_is_rejected():
    with pytest.raises(SpecError, match="segredo"):
        build_specs([base(config={"access_token": "abc"})])


def test_duplicate_dag_id():
    with pytest.raises(SpecError, match="duplicado"):
        build_specs([base(), base()])


def test_secrets_are_references_only():
    (spec,) = build_specs([base(secrets={"ACCESS_TOKEN": "var_name"})])
    assert spec.tasks[0].secret_env == {"ACCESS_TOKEN": "var_name"}
    assert "ACCESS_TOKEN" not in spec.tasks[0].env
