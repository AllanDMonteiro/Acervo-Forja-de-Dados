# drive-report-export-lite

Export recorrente de relatórios do **BigQuery** para pastas do **Google Drive**, uma pasta por parceiro, em CSV ou XLSX.

## O problema

Parceiros e clientes que não acessam BI recebem relatórios por planilha. Feito à mão, o processo atrasa e erra o período. Automatizado de forma ingênua, gera arquivo duplicado a cada execução, quebra o link compartilhado ou manda planilha em branco.

## Como funciona

- **Configuração por parceiro** (`configs/partners.yaml`): pasta do Drive, query SQL parametrizada, período (diário, semanal ou mensal) e formato.
- **Período sempre fechado:** o mensal pega o mês anterior inteiro, o semanal pega segunda a domingo anteriores.
- **Nome determinístico** (`partner-a_2026-02.xlsx`): reexecutar **substitui** o arquivo mantendo o mesmo ID, então o link compartilhado com o parceiro continua valendo.
- **Resultado vazio não é enviado:** vira aviso no log.
- **CSV pronto para Excel pt-BR:** separador `;` e BOM UTF-8, para os acentos abrirem certos.
- Funciona com **Shared Drives**.

## Rodando

```bash
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
python -m exporter.main configs/partners.yaml
```

A service account do job precisa de acesso de editor às pastas de destino.

## Stack

Python 3.12 · BigQuery · Google Drive API v3 · openpyxl · Cloud Run Jobs · Cloud Scheduler · pytest
