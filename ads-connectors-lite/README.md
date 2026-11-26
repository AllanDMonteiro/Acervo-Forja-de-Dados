# ads-connectors-lite

Motor enxuto de conectores de mídia paga → BigQuery, **guiado por configuração**. Um único código Python roda qualquer conector; cada relatório de cada anunciante é um arquivo YAML que vira um **Cloud Run Job** próprio.

## O problema

Agências precisam do dado de várias plataformas (Meta, TikTok, Google…) para várias marcas, cada uma com contas, métricas e destino próprios. Um script por marca × plataforma vira dezenas de cópias divergentes, falhas silenciosas e segredos espalhados.

## A ideia

| Camada | Onde | Responsabilidade |
|---|---|---|
| Motor | `adflow/core/` | Ciclo autenticar → extrair → parsear → normalizar → carregar; janela de datas; contagem de falhas |
| Conector | `adflow/connectors/<plataforma>.py` | Só o específico da API: 3 métodos |
| Configuração | `configs/<conector>/<cliente>/<marca>/*.yaml` | Quem (contas), o quê (campos), para onde (projeto/dataset) |

Marca nova = pasta de YAMLs. Plataforma nova = uma classe com `authenticate`, `extract` e `parse`.

```mermaid
flowchart LR
  SCH[Cloud Scheduler] --> JOB[Cloud Run Job<br/>FLOW_CONFIG_PATH=...]
  SM[(Secret Manager)] -. env .-> JOB
  JOB --> FL[load_flow<br/>valida + expande ${VAR}]
  FL --> C[Connector.run<br/>Template Method]
  C -->|HTTP + retry 429/5xx| API[(API da plataforma)]
  C --> L[BigQueryLoader<br/>UPSERT por dia]
  L --> BQ[(BigQuery)]
```

## Decisões de projeto

- **Uma imagem, N jobs.** Isolamento de falha, retry e logs por relatório.
- **Falha rápida na config.** Destino ausente ou `${VAR}` indefinida derrubam o job antes de qualquer chamada de API.
- **"Vazio" ≠ "falhou".** Zero linhas com chamadas OK é "sem entrega"; nenhuma conta extraída é erro. Uma conta quebrada não impede as outras, mas o job termina vermelho para o retry.
- **UPSERT idempotente por dia.** Apaga só os dias presentes no lote e faz append: reprocessar a janela móvel (as plataformas revisam métricas) não duplica nem apaga dias que não vieram.
- **Backfill sem editar YAML:** `DATE_START` / `DATE_END`.
- **Identidade pelo caminho.** Conector, cliente e marca saem da pasta; nome do job é determinístico.

## Rodando

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q                       # sem credenciais, sem GCP

cp .env.example .env && set -a && . ./.env && set +a
python -m adflow.cli configs/meta_ads/agency_a/brand_a/flow_campaign_age_gender.yaml --sink csv
DATE_START=2026-01-01 DATE_END=2026-01-31 python -m adflow.cli <flow> --sink bq
```

## Deploy (1 flow = 1 job)

```bash
gcloud builds submit --tag REGION-docker.pkg.dev/PROJECT/adflow/engine:v1
gcloud run jobs deploy agency-a-brand-a-meta-ads-campaign-age-gender \
  --image REGION-docker.pkg.dev/PROJECT/adflow/engine:v1 \
  --set-env-vars FLOW_CONFIG_PATH=configs/meta_ads/agency_a/brand_a/flow_campaign_age_gender.yaml,BQ_DEST_PROJECT=PROJECT \
  --set-secrets META_ACCESS_TOKEN=META_ACCESS_TOKEN:latest
```

## Adicionando um conector

```python
class NovaFonte(Connector):
    def authenticate(self):
        self.token = self.secrets.get("NOVA_FONTE_TOKEN")

    def extract(self, account, window):
        return request_json("GET", f"{API}/accounts/{account['id']}/stats",
                            params={"start": window.start, "end": window.end})

    def parse(self, raw, account):
        for r in raw["data"]:
            yield {**r, "account_id": account["id"]}
```

Registre em `adflow/connectors/__init__.py`, crie os três YAMLs e um teste de `parse` com payload fixo.

## Stack

Python 3.12 · PyYAML · requests · BigQuery · Secret Manager · Cloud Run Jobs · Cloud Scheduler · pytest · GitHub Actions
