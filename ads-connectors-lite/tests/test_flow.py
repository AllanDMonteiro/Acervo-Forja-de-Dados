from pathlib import Path

import pytest

from adflow.core.flow import FlowError, expand_vars, load_flow

ROOT = Path(__file__).resolve().parents[1] / "configs"
ENV = {"BQ_DEST_PROJECT": "my-proj"}


def test_loads_flow_and_derives_identity_from_path():
    f = load_flow(ROOT / "meta_ads/agency_a/brand_a/flow_campaign_age_gender.yaml", ENV)
    assert (f.connector, f.client, f.brand, f.slug) == ("meta_ads", "agency_a", "brand_a", "campaign_age_gender")
    assert f.project == "my-proj" and f.dataset == "raw_meta_ads"
    assert f.report["breakdowns"] == ["age", "gender"]
    assert f.job_name == "agency_a-brand_a-meta_ads-campaign_age_gender".replace("_", "-")


def test_missing_env_var_fails_fast():
    with pytest.raises(FlowError, match="BQ_DEST_PROJECT"):
        load_flow(ROOT / "meta_ads/agency_a/brand_a/flow_campaign_age_gender.yaml", {})


def test_missing_destination_fails(tmp_path):
    d = tmp_path / "meta_ads/a/b"
    d.mkdir(parents=True)
    (d / "common.yaml").write_text("accounts: [{id: x}]")
    (d / "flow_x.yaml").write_text("table: t")
    with pytest.raises(FlowError, match="destination.yaml"):
        load_flow(d / "flow_x.yaml", {})


def test_expand_vars_nested():
    assert expand_vars({"a": ["${X}-1"]}, {"X": "v"}) == {"a": ["v-1"]}


@pytest.mark.parametrize("flow", sorted(ROOT.glob("*/*/*/flow_*.yaml")))
def test_every_shipped_flow_is_valid(flow):
    load_flow(flow, ENV)
