"""Controle de campanhas: contratado (planilha) x entregue (BigQuery) -> pacing e alertas.

Para cada linha de campanha (IO/line item):
  esperado_ate_hoje = meta_total * dias_decorridos / dias_totais
  pacing            = entregue / esperado_ate_hoje
e a linha é classificada como SUBENTREGA, OK ou SOBREENTREGA conforme limites configuráveis.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class Flag(str, Enum):
    NOT_STARTED = "NAO_INICIADA"
    UNDER = "SUBENTREGA"
    OK = "OK"
    OVER = "SOBREENTREGA"
    ENDED = "ENCERRADA"
    NO_DELIVERY = "SEM_ENTREGA"


@dataclass(frozen=True)
class Line:
    line_id: str
    campaign: str
    start: date
    end: date
    goal: float               # meta contratada (impressões, cliques, views...)
    kpi: str = "impressions"
    budget: float | None = None


@dataclass(frozen=True)
class Thresholds:
    under: float = 0.90       # abaixo de 90% do esperado
    over: float = 1.15        # acima de 115% do esperado
    grace_days: int = 1       # 1º dia não alerta (dado do D-1 ainda pode estar incompleto)


@dataclass
class Status:
    line: Line
    delivered: float
    expected: float
    pacing: float | None
    flag: Flag
    remaining_daily: float | None = None   # quanto precisa entregar por dia para bater a meta
    notes: list[str] = field(default_factory=list)


def evaluate(line: Line, delivered: float, today: date, th: Thresholds = Thresholds()) -> Status:
    total_days = (line.end - line.start).days + 1
    if total_days <= 0 or line.goal <= 0:
        raise ValueError(f"{line.line_id}: datas ou meta inválidas")
    if today < line.start:
        return Status(line, delivered, 0.0, None, Flag.NOT_STARTED)

    elapsed = max((min(today, line.end) - line.start).days, 0)   # dias consolidados (até ontem)
    expected = line.goal * min(elapsed / total_days, 1.0)
    remaining_days = max((line.end - today).days + 1, 0)
    remaining = max(line.goal - delivered, 0.0)
    rem_daily = remaining / remaining_days if remaining_days else None

    if today > line.end:
        pct = delivered / line.goal
        st = Status(line, delivered, line.goal, pct, Flag.ENDED, None)
        if pct < 1:
            st.notes.append(f"encerrou com {pct:.0%} da meta")
        return st
    if elapsed < th.grace_days:
        return Status(line, delivered, expected, None, Flag.OK, rem_daily, ["período de carência"])
    if delivered == 0:
        return Status(line, delivered, expected, 0.0, Flag.NO_DELIVERY, rem_daily)

    pacing = delivered / expected if expected else None
    flag = Flag.OK
    if pacing is not None and pacing < th.under:
        flag = Flag.UNDER
    elif pacing is not None and pacing > th.over:
        flag = Flag.OVER
    return Status(line, delivered, expected, pacing, flag, rem_daily)


def alerts(statuses: list[Status]) -> list[Status]:
    """Só o que exige ação, ordenado pelo desvio mais grave."""
    bad = [s for s in statuses if s.flag in {Flag.UNDER, Flag.OVER, Flag.NO_DELIVERY}]
    return sorted(bad, key=lambda s: abs(1 - (s.pacing or 0)), reverse=True)


def format_alert(s: Status) -> str:
    p = f"{s.pacing:.0%}" if s.pacing is not None else "-"
    msg = (f"[{s.flag.value}] {s.line.campaign} / {s.line.line_id}: entregue {s.delivered:,.0f} "
           f"de {s.expected:,.0f} esperados ({p})")
    if s.remaining_daily:
        msg += f" | precisa de {s.remaining_daily:,.0f}/dia até {s.line.end:%d/%m}"
    return msg.replace(",", ".")
