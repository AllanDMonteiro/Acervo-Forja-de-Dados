"""Transform TAXONOMY: quebra a nomenclatura da campanha em colunas.

'BR_AWARENESS_VIDEO_Q1' com columns [pais, objetivo, formato, periodo]
-> {'pais': 'BR', 'objetivo': 'AWARENESS', 'formato': 'VIDEO', 'periodo': 'Q1'}
"""
from __future__ import annotations

from ..contracts import Transform
from ..registry import transform


@transform("TAXONOMY")
class Taxonomy(Transform):
    def apply(self, rows: list[dict]) -> list[dict]:
        field, sep, cols = self.cfg["field"], self.cfg.get("separator", "_"), self.cfg["columns"]
        out = []
        for row in rows:
            parts = str(row.get(field, "")).split(sep)
            extra = {c: (parts[i] if i < len(parts) else None) for i, c in enumerate(cols)}
            extra["taxonomy_ok"] = len(parts) == len(cols)  # nomenclatura fora do padrão fica visível
            out.append({**row, **extra})
        return out
