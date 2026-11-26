# Acervo Forja de Dados

Modelos de engenharia de dados para marketing e mídia paga no Google Cloud: ingestão de APIs de anúncios, orquestração e carga idempotente no BigQuery. Cada projeto é independente, testado e pronto para servir de base a pipelines novos.

| Projeto | O que é | Stack |
|---|---|---|
| [ads-connectors-lite](ads-connectors-lite/) | Motor de conectores de mídia guiado por YAML: 1 arquivo = 1 relatório = 1 Cloud Run Job, com upsert por dia no BigQuery | Python, Cloud Run Jobs, BigQuery, Secret Manager |
| [pubsub-etl-runner-lite](pubsub-etl-runner-lite/) | Worker assíncrono que executa fluxos de ETL recebidos pelo Pub/Sub, com registry de conectores, transforms e MERGE | Python, Flask, Pub/Sub, Cloud Run, BigQuery |
| [singer-dag-factory-lite](singer-dag-factory-lite/) | Gerador de DAGs do Airflow a partir de YAML, um pod Singer por conta de anúncio | Airflow, Kubernetes, Singer, BigQuery |
| [async-report-runner-lite](async-report-runner-lite/) | Motor para APIs de relatório assíncrono (criar → aguardar com backoff → baixar CSV → carregar) | Python, Cloud Run Jobs, BigQuery |
| [mmp-pull-lite](mmp-pull-lite/) | Pull de relatórios brutos de MMP (instalações/eventos) com fatias diárias, retry e detecção de buracos | Python, Cloud Run Jobs, BigQuery |
| [campaign-pacing-lite](campaign-pacing-lite/) | Contratado (planilha) × entregue (BigQuery): pacing por linha de campanha e alertas | Python, Sheets API, BigQuery, webhook |
| [drive-report-export-lite](drive-report-export-lite/) | Export recorrente BigQuery → Google Drive por parceiro, CSV/XLSX, sem duplicar arquivos | Python, BigQuery, Drive API |
| [dataform-medallion-lite](dataform-medallion-lite/) | Camadas raw → silver → gold no Dataform geradas por configuração, com assertions de qualidade e freshness | Dataform, BigQuery, JavaScript, SQL |

## Princípios comuns

- **Configuração em vez de cópia:** cliente, conta ou relatório novo = YAML novo, não código novo.
- **Falha visível:** configuração inválida derruba antes de chamar API; "sem dados" é diferente de "falhou".
- **Carga idempotente:** reprocessar uma janela não duplica nem apaga o que não veio.
- **Segredos fora do código:** Secret Manager / variáveis de ambiente; o repositório só tem `.env.example`.
- **Testável sem nuvem:** todos os testes rodam sem credenciais nem GCP.

```bash
cd <projeto>
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
```

---
Autor: **Allan Domingos Monteiro** · Engenharia de Dados · GCP · BigQuery · Python
Uso sujeito à [LICENSE](LICENSE) (todos os direitos reservados).
