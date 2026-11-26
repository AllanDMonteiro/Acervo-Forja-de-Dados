# campaign-pacing-lite

Controle diário de campanhas: cruza o **contratado** (planilha de controle mantida pelo time de mídia) com o **entregue** (BigQuery), calcula o **pacing** de cada linha e envia **alertas** do que está fora da curva.

## O problema

O time de operações controla metas numa planilha e confere a entrega à mão, plataforma por plataforma. Subentrega aparece tarde demais para recuperar, e sobreentrega queima verba que não estava prevista.

## A regra

```
esperado_até_hoje = meta_total × dias_decorridos / dias_totais
pacing            = entregue / esperado_até_hoje
```

| Situação | Classificação |
|---|---|
| pacing < 90% | `SUBENTREGA`, com quanto precisa entregar por dia até o fim |
| pacing > 115% | `SOBREENTREGA` |
| zero entrega após o 1º dia | `SEM_ENTREGA` |
| antes do início / depois do fim | `NAO_INICIADA` / `ENCERRADA` (com % final da meta) |

Os limites são configuráveis por variável de ambiente. O 1º dia é período de carência, porque o dado de D-1 ainda pode estar incompleto.

## Decisões de projeto

- **Regra pura e testada** (`pacing/core.py`), separada de planilha, BigQuery e webhook (`pacing/io.py`).
- **Planilha real é suja:** a leitura aceita `1.234.567`, `1,234,567`, `1.234,5`, datas em `dd/mm/aaaa` ou ISO, colunas com caixa diferente e linhas vazias. Linha inválida vira aviso legível ("linha 7: faltando ['start']") em vez de derrubar o job.
- **KPI por linha:** cada linha escolhe impressões, cliques ou views, e a SQL resolve isso sem pivot no Python.
- **Alertas ordenados pela gravidade** do desvio, para o que importa aparecer primeiro.

## Rodando

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
cp .env.example .env    # CONTROL_SHEET_ID, ALERT_WEBHOOK...
python -m pacing.main
```

## Stack

Python 3.12 · Google Sheets API · BigQuery · Cloud Run Jobs · webhook (Google Chat / Slack) · pytest
