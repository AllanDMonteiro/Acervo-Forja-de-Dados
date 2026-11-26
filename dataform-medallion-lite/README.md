# dataform-medallion-lite

Modelagem em camadas (**raw → silver → gold**) no BigQuery com **Dataform**, para mídia paga de várias marcas e plataformas. Gerada por configuração: marca ou plataforma nova não exige `.sqlx` novo.

## O problema

Com várias marcas e várias plataformas, cada combinação vira um SQL copiado e colado. As cópias divergem, uma converte custo de micros e outra esquece, e o dashboard soma coisas em escalas diferentes.

## A ideia

```mermaid
flowchart LR
  subgraph raw[raw: conectores]
    R1[brand_a.meta_ads]
    R2[brand_a.google_ads]
    R3[brand_b.meta_ads]
  end
  subgraph silver[silver: 1 tabela por marca × plataforma, schema padrão]
    S1[brand_a_meta_ads_silver]
    S2[brand_a_google_ads_silver]
    S3[brand_b_meta_ads_silver]
  end
  R1 --> S1
  R2 --> S2
  R3 --> S3
  S1 & S2 & S3 --> G[gold.ads_all_platforms_gold<br/>+ CTR, CPC, CPM, CPA]
  G --> W[gold.brand_weekly_gold<br/>variação semana a semana]
```

- **`includes/brands.js`** diz quais marcas existem e de onde vêm os dados brutos.
- **`includes/platforms.js`** mapeia cada plataforma para o schema padrão (data, campanha, impressões, cliques, custo, conversões). As regras de cada API ficam num lugar só, como custo em micros no Google Ads.
- **`definitions/silver/ads_silver.js`** gera uma tabela **incremental** por marca × plataforma, particionada por data, reprocessando uma janela móvel (`lookback_days`), porque as plataformas revisam métricas dos últimos dias.
- **Gold** une tudo com `UNION ALL` gerado em JS e calcula as métricas derivadas com `SAFE_DIVIDE`.

## Qualidade

- `uniqueKey` e `nonNull` em todas as silvers e na gold.
- `rowConditions` na gold: custo não negativo, cliques ≤ impressões.
- **Freshness:** uma assertion por silver falha se não houver dado de ontem. Conector parado vira erro visível no workflow, não dashboard desatualizado.

## Rodando

```bash
npm i -g @dataform/cli
dataform compile          # valida o grafo e gera o SQL
dataform run --dry-run    # com credenciais do GCP
```

Para adicionar uma marca, crie uma entrada em `includes/brands.js`. Para adicionar uma plataforma, crie uma função em `includes/platforms.js` e a coluna de data correspondente.

## Stack

Dataform (core 3) · BigQuery (incremental, partição, cluster) · JavaScript · SQL
