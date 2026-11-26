"""Carrega e valida um "flow": a descrição declarativa de UM relatório.

Layout esperado:

    configs/<conector>/<cliente>/<marca>/
        common.yaml        -> regras do anunciante (contas, janela, modo de escrita)
        destination.yaml   -> para onde os dados vão (projeto/dataset)
        flow_<slug>.yaml   -> o que extrair (tabela, campos)

Conector, cliente e marca saem do caminho, nunca do conteúdo do YAML.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

_VAR = re.compile(r"\$\{([A-Z0-9_]+)\}")
WRITE_MODES = {"WRITE_TRUNCATE", "WRITE_APPEND", "WRITE_UPSERT"}


class FlowError(ValueError):
    """Configuração inválida: o job falha antes de gastar qualquer chamada de API."""


def expand_vars(value: Any, env: dict[str, str] | None = None) -> Any:
    """Expande ${VAR} recursivamente a partir do ambiente. Variável ausente é erro."""
    env = os.environ if env is None else env
    if isinstance(value, str):
        def sub(m: re.Match) -> str:
            name = m.group(1)
            if name not in env:
                raise FlowError(f"variável de ambiente {name} não definida")
            return env[name]
        return _VAR.sub(sub, value)
    if isinstance(value, dict):
        return {k: expand_vars(v, env) for k, v in value.items()}
    if isinstance(value, list):
        return [expand_vars(v, env) for v in value]
    return value


def _read_yaml(path: Path) -> dict:
    if not path.exists():
        raise FlowError(f"arquivo obrigatório ausente: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise FlowError(f"{path} precisa ser um mapeamento YAML")
    return data


@dataclass(frozen=True)
class Flow:
    connector: str
    client: str
    brand: str
    slug: str
    table: str
    project: str
    dataset: str
    accounts: list[dict]
    write_mode: str = "WRITE_UPSERT"
    days_back: int = 7
    report: dict = field(default_factory=dict)  # campos específicos do conector

    @property
    def job_name(self) -> str:
        raw = f"{self.client}-{self.brand}-{self.connector}-{self.slug}"
        return re.sub(r"[^a-z0-9-]", "-", raw.lower())[:63].strip("-")


def load_flow(flow_path: str | Path, env: dict[str, str] | None = None) -> Flow:
    path = Path(flow_path)
    if not path.name.startswith("flow_") or path.suffix not in {".yaml", ".yml"}:
        raise FlowError("o arquivo do flow deve se chamar flow_<slug>.yaml")
    try:
        brand_dir = path.parent
        brand, client, connector = brand_dir.name, brand_dir.parent.name, brand_dir.parent.parent.name
    except IndexError as exc:  # pragma: no cover - caminho raso demais
        raise FlowError("caminho deve ser <conector>/<cliente>/<marca>/flow_x.yaml") from exc

    common = expand_vars(_read_yaml(brand_dir / "common.yaml"), env)
    dest = expand_vars(_read_yaml(brand_dir / "destination.yaml"), env)
    report = expand_vars(_read_yaml(path), env)

    for key in ("project", "dataset"):
        if not dest.get(key):
            raise FlowError(f"destination.yaml sem '{key}'")
    if not report.get("table"):
        raise FlowError(f"{path.name} sem 'table'")
    accounts = common.get("accounts") or []
    if not accounts:
        raise FlowError("common.yaml sem 'accounts'")

    write_mode = os.environ.get("WRITE_MODE_OVERRIDE") or common.get("write_mode", "WRITE_UPSERT")
    if write_mode not in WRITE_MODES:
        raise FlowError(f"write_mode inválido: {write_mode}")

    slug = report.pop("slug", path.stem.removeprefix("flow_"))
    table = report.pop("table")
    return Flow(
        connector=connector, client=client, brand=brand, slug=slug, table=table,
        project=dest["project"], dataset=dest["dataset"], accounts=accounts,
        write_mode=write_mode, days_back=int(common.get("days_back", 7)), report=report,
    )
