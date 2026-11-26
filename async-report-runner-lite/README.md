# async-report-runner-lite

Motor para APIs de **relatório assíncrono** (o padrão de DV360, Google Ad Manager, Amazon Ads e vários ad servers): criar o relatório, aguardar com **polling e backoff**, baixar o CSV, parsear e carregar no BigQuery com upsert por dia.

## O problema

APIs assíncronas não devolvem dado na hora: você pede, espera minutos e baixa um arquivo. Sem um motor comum, cada integração reimplementa o loop de espera, e nele aparecem os mesmos bugs: polling agressivo que estoura a cota, job travado esperando para sempre, rodapé de "Total" carregado como linha, CSV com BOM quebrando o nome da primeira coluna.

## A ideia

```mermaid
sequenceDiagram
  participant J as job.py
  participant E as run_report
  participant B as ReportBackend (API)
  J->>E: ReportSpec (dimensões, métricas, janela)
  E->>B: create()
  loop backoff 5s → 8s → 13s … até 60s
    E->>B: status(run_id)
  end
  B-->>E: DONE + downloadUrl
  E->>B: download()
  E-->>J: linhas (sem rodapé, sem linhas vazias)
  J->>J: upsert por dia no BigQuery
```

- **`ReportBackend`** é a única parte específica da API (`create`, `status`, `download`). O exemplo `RestReportBackend` cobre o formato `POST /reports → GET /reports/{id} → downloadUrl`.
- **`PollPolicy`**: espera inicial, fator de crescimento, teto e timeout total. Timeout vira erro explícito, não job pendurado.
- **Relatórios no YAML** (`configs/example.yaml`): nome, tabela, dimensões, métricas e marcador de rodapé. Um relatório que falha não impede os outros, mas o job termina com erro listando quais falharam.

## Rodando

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
ADSERVER_TOKEN=... python -m reports.job configs/example.yaml --days 7 --dry-run
```

## Stack

Python 3.12 · requests · BigQuery · Cloud Run Jobs · Cloud Scheduler · pytest
