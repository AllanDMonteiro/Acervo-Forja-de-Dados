# mmp-pull-lite

Extração de **relatórios brutos de MMP** (instalações e eventos in-app, no padrão da AppsFlyer Pull API) para o BigQuery, com fatiamento diário, retry e carga idempotente.

## O problema

Relatórios brutos de atribuição são grandes, a API tem limite de linhas e de chamadas, e os dados dos últimos dias continuam mudando. Os problemas típicos são duplicação ao reprocessar, dias que somem sem ninguém perceber e jobs que morrem no primeiro HTTP 429.

## Como funciona

- **Fatias de 1 dia** por app × relatório: chamadas menores, retry só do pedaço que falhou.
- **Retry com backoff** em 429/5xx, respeitando o `Retry-After` da API.
- **Idempotente por (app, relatório, dia):** apaga a fatia e reinsere. Rodar a mesma janela duas vezes não duplica.
- **Checagem de buracos:** dias sem nenhuma linha na janela entram no resumo do job, para alertar em vez de passar em silêncio.
- **Falha parcial visível:** um dia com erro não para os outros, mas o job termina vermelho.

```mermaid
flowchart LR
  S[Cloud Scheduler] --> J[Cloud Run Job]
  J -->|app × relatório × dia| API[(MMP Pull API)]
  J -->|DELETE fatia + APPEND| BQ[(BigQuery<br/>particionado por report_date)]
  J --> R[resumo: linhas, falhas, buracos]
```

## Rodando

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
cp .env.example .env    # MMP_TOKEN, APP_IDS, BQ_DATASET
DATE_START=2026-01-01 DATE_END=2026-01-31 python -m mmp.main   # backfill
```

## Stack

Python 3.12 · requests · BigQuery · Cloud Run Jobs · Secret Manager · pytest
