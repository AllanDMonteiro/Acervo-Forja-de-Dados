"""Registry: nome da pasta do conector -> classe."""
from importlib import import_module

REGISTRY = {
    "meta_ads": "adflow.connectors.meta_ads:MetaAds",
    "tiktok_ads": "adflow.connectors.tiktok_ads:TikTokAds",
}


def get_connector(name: str):
    if name not in REGISTRY:
        raise KeyError(f"conector desconhecido: {name}. Disponíveis: {sorted(REGISTRY)}")
    module, cls = REGISTRY[name].split(":")
    return getattr(import_module(module), cls)
