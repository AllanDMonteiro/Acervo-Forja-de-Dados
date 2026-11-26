# pubsub-etl-runner-lite

Worker de ETL assíncrono: recebe **pedidos de extração pelo Pub/Sub**, roda o conector da fonte, aplica transformações e carrega no **BigQuery** com `truncate_insert`, `append` ou `upsert` (staging + `MERGE`). Roda no **Cloud Run** e publica o andamento de cada fluxo num tópico de logs.

## O problema

Num produto de integração self-service, o usuário monta o fluxo numa interface (fonte + credencial + campos + destino + modo de escrita). Cada fluxo precisa rodar de forma assíncrona, com retry, com status visível para o usuário e sem um processo por fonte.

## Arquitetura

```mermaid
flowchart LR
  API[API de controle] -->|flow JSON| T1[[Pub/Sub: extraction]]
  T1 -->|push| CR[Cloud Run<br/>/pubsub]
  CR --> W[run_flow]
  W --> R{Registry}
  R --> S[Source<br/>HTTP_JSON ...]
  R --> X[Transform<br/>TAXONOMY ...]
  R --> D[Destination<br/>BIGQUERY]
  D -->|staging + MERGE| BQ[(BigQuery)]
  W -->|info / success / error| T2[[Pub/Sub: etl-logs]] --> API
```

## Decisões de projeto

- **Contrato único de mensagem** (`runner/contracts.py`): `source`, `transform[]`, `destination`. Validação na entrada, antes de qualquer chamada externa.
- **Registry por decorator.** Conector novo = classe com `@source("TIPO")`; o worker não muda.
- **O status HTTP é o ack.** Erro permanente (mensagem inválida, conector desconhecido) → 2xx, para não reentregar lixo para sempre. Erro transitório (API fora, timeout) → 5xx, e o Pub/Sub reentrega com backoff (com dead-letter topic configurado na assinatura).
- **Token expirado:** a fonte levanta `AuthExpired`, o worker renova a credencial e tenta **uma** vez.
- **Upsert idempotente:** carga num staging temporário + `MERGE` pelas chaves, com staging sempre apagado no `finally`.
- **Push em vez de pull:** escala por requisição (até zero) e a concorrência fica no `--concurrency` do Cloud Run.

## Rodando

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q

flask --app runner.app run
curl -X POST localhost:5000/run -H 'content-type: application/json' -d @examples/flow_http_json_upsert.json
```

## Deploy

```bash
gcloud run deploy etl-runner --source . --no-allow-unauthenticated --concurrency 8 --timeout 900 \
  --set-env-vars LOGS_TOPIC=projects/PROJECT/topics/etl-logs
gcloud pubsub subscriptions create etl-runner-push --topic extraction-requests \
  --push-endpoint=https://SERVICE_URL/pubsub --push-auth-service-account=SA_EMAIL \
  --ack-deadline=600 --dead-letter-topic=extraction-dlq --max-delivery-attempts=5
```

## Stack

Python 3.12 · Flask · gunicorn · Pub/Sub · BigQuery · Cloud Run · pytest · GitHub Actions
