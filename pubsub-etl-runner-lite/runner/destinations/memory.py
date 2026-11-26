from __future__ import annotations

from ..contracts import Destination
from ..registry import destination

STORE: dict[str, list[dict]] = {}


@destination("MEMORY")
class Memory(Destination):
    """Destino de teste/dry-run com a mesma semântica de modos do BigQuery."""

    def load(self, rows):
        table, mode = self.cfg.get("table", "t"), self.cfg.get("mode", "truncate_insert")
        current = [] if mode == "truncate_insert" else STORE.get(table, [])
        if mode == "upsert":
            keys = self.cfg["keys"]
            incoming = {tuple(r.get(k) for k in keys) for r in rows}
            current = [r for r in current if tuple(r.get(k) for k in keys) not in incoming]
        STORE[table] = current + rows
        return len(rows)
