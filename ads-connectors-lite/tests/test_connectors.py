from adflow.connectors import get_connector
from adflow.core.flow import Flow
from adflow.core.loaders import MemoryLoader
from adflow.core.secrets import SecretSource


def flow(connector):
    return Flow(connector=connector, client="c", brand="b", slug="s", table="t",
                project="p", dataset="d", accounts=[{"id": "x"}])


def test_meta_parse_flattens_actions():
    c = get_connector("meta_ads")(flow("meta_ads"), MemoryLoader(), SecretSource({}))
    raw = [{"campaign_id": "1", "spend": "10.5", "date_start": "2026-01-01", "date_stop": "2026-01-01",
            "actions": [{"action_type": "link_click", "value": "3"}]}]
    assert list(c.parse(raw, {"id": "act_1"})) == [
        {"campaign_id": "1", "spend": "10.5", "date": "2026-01-01", "action_link_click": "3", "account_id": "act_1"}]


def test_tiktok_parse_merges_dimensions_and_metrics():
    c = get_connector("tiktok_ads")(flow("tiktok_ads"), MemoryLoader(), SecretSource({}))
    raw = [{"dimensions": {"campaign_id": "9", "stat_time_day": "2026-01-01 00:00:00"}, "metrics": {"spend": "2"}}]
    assert list(c.parse(raw, {"id": "adv"})) == [
        {"campaign_id": "9", "spend": "2", "date": "2026-01-01", "advertiser_id": "adv"}]
