# singer-dag-factory-lite

Gerador de DAGs do Airflow a partir de **YAML**: cada pipeline declarado vira uma DAG, e cada conta de anúncio vira uma task (`KubernetesPodOperator` rodando uma imagem Singer: tap da plataforma → BigQuery).

## O problema

O cenário típico: ~20 arquivos de DAG quase idênticos, um por cliente × plataforma × conta, com tokens copiados no código. Adicionar uma conta = duplicar arquivo; corrigir um bug = editar 20 lugares.

## A solução

```mermaid
flowchart LR
  Y[pipelines.yaml] --> S[spec.build_specs<br/>valida, sem Airflow]
  S --> B[airflow_builder.to_airflow]
  V[(Airflow Variables /<br/>Secret Manager)] -. em runtime .-> B
  B -->|1 DAG por pipeline| D[client_a__facebook__ads_insights]
  D -->|1 pod por conta| P[KubernetesPodOperator<br/>imagem Singer]
  P --> BQ[(BigQuery)]
```

Adicionar conta ou cliente é editar YAML:

```yaml
- client: client_b
  source: facebook
  image: REGION-docker.pkg.dev/PROJECT/singer/tap-facebook:1.0.0
  stream: ads_insights
  project_id: your-gcp-project
  dataset: raw_ads
  table_template: "facebook_ads_insights_{account_id}"
  accounts: ["000000000000003"]
  secrets:
    ACCESS_TOKEN: client_b_facebook_access_token   # nome da Variable, nunca o valor
```

## Decisões de projeto

- **Spec pura separada do Airflow.** `dag_factory/spec.py` não importa Airflow: o YAML é validado no CI (campos obrigatórios, `dag_id` duplicado, segredo colocado por engano em `config`) sem precisar de um Composer.
- **Segredos só por referência.** O YAML guarda o *nome* da Variable; o valor entra no pod via template Jinja em tempo de execução.
- **Nomes determinísticos:** `cliente__fonte__stream`, task `sync_<conta>`.
- **Isolamento por conta:** uma conta com problema falha só a sua task, com retry próprio; `max_active_runs=1` evita execuções sobrepostas.
- **Recursos por pipeline** com defaults globais (uma fonte pesada ganha mais memória sem afetar as outras).

## Rodando

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
# no Composer: copiar dags/ e dag_factory/ para o bucket de DAGs
```

## Stack

Apache Airflow 2.x · KubernetesPodOperator (GKE / Cloud Composer) · Singer taps · BigQuery · PyYAML · pytest
