"""TikTok Ads (Business API /report/integrated/get). Exemplo com dimensões + métricas."""
from __future__ import annotations

import json

from adflow.core.base import Connector, DateWindow
from adflow.core.http import request_json

API = "https://business-api.tiktok.com/open_api/v1.3/report/integrated/get/"


class TikTokAds(Connector):
    name = "tiktok_ads"

    def authenticate(self) -> None:
        self.token = self.secrets.get("TIKTOK_ACCESS_TOKEN")

    def extract(self, account: dict, window: DateWindow) -> list[dict]:
        rep = self.flow.report
        params = {
            "advertiser_id": account["id"],
            "report_type": rep.get("report_type", "BASIC"),
            "data_level": rep.get("data_level", "AUCTION_CAMPAIGN"),
            "dimensions": json.dumps(rep.get("dimensions", ["campaign_id", "stat_time_day"])),
            "metrics": json.dumps(rep.get("metrics", ["spend", "impressions", "clicks"])),
            "start_date": str(window.start), "end_date": str(window.end), "page_size": 1000,
        }
        rows, page = [], 1
        while True:
            body = request_json("GET", API, headers={"Access-Token": self.token}, params={**params, "page": page})
            if body.get("code") != 0:
                raise RuntimeError(f"TikTok API: {body.get('message')}")
            rows.extend(body["data"]["list"])
            if page >= body["data"]["page_info"]["total_page"]:
                return rows
            page += 1

    def parse(self, raw: list[dict], account: dict):
        for item in raw:
            row = {**item.get("dimensions", {}), **item.get("metrics", {})}
            row["date"] = str(row.pop("stat_time_day", ""))[:10] or None
            row["advertiser_id"] = account["id"]
            yield row
