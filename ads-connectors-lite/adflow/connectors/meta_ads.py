"""Meta Ads (Graph API /insights). Exemplo de conector com paginação por cursor."""
from __future__ import annotations

from adflow.core.base import Connector, DateWindow
from adflow.core.http import request_json

GRAPH = "https://graph.facebook.com/v21.0"
DEFAULT_FIELDS = ["campaign_id", "campaign_name", "impressions", "clicks", "spend", "reach"]


class MetaAds(Connector):
    name = "meta_ads"

    def authenticate(self) -> None:
        self.token = self.secrets.get(self.flow.report.get("token_secret", "META_ACCESS_TOKEN"))

    def extract(self, account: dict, window: DateWindow) -> list[dict]:
        params = {
            "access_token": self.token,
            "level": self.flow.report.get("level", "campaign"),
            "fields": ",".join(self.flow.report.get("fields", DEFAULT_FIELDS)),
            "time_range": f'{{"since":"{window.start}","until":"{window.end}"}}',
            "time_increment": 1,
            "limit": 500,
        }
        if self.flow.report.get("breakdowns"):
            params["breakdowns"] = ",".join(self.flow.report["breakdowns"])

        url, data = f"{GRAPH}/{account['id']}/insights", []
        while url:
            page = request_json("GET", url, params=params)
            data.extend(page.get("data", []))
            url, params = page.get("paging", {}).get("next"), None  # 'next' já traz os params
        return data

    def parse(self, raw: list[dict], account: dict):
        for item in raw:
            row = {k: v for k, v in item.items() if not isinstance(v, (list, dict))}
            row["date"] = row.pop("date_start", None)
            row.pop("date_stop", None)
            for action in item.get("actions", []):  # actions vira colunas
                row[f"action_{action['action_type']}"] = action.get("value")
            row["account_id"] = account["id"]
            yield row
