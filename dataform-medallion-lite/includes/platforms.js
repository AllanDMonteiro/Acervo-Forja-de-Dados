// Mapeamento de cada plataforma para o schema padrão da silver.
// Cada função recebe o alias da tabela bruta e devolve as colunas já padronizadas.
const STANDARD = ["date", "campaign_id", "campaign_name", "impressions", "clicks", "spend", "conversions"];

const num = (expr) => `SAFE_CAST(${expr} AS FLOAT64)`;

const platforms = {
  meta_ads: (t) => `
    DATE(${t}.date_start)                     AS date,
    CAST(${t}.campaign_id AS STRING)          AS campaign_id,
    ${t}.campaign_name                        AS campaign_name,
    ${num(`${t}.impressions`)}                AS impressions,
    ${num(`${t}.clicks`)}                     AS clicks,
    ${num(`${t}.spend`)}                      AS spend,
    ${num(`${t}.action_offsite_conversion`)}  AS conversions`,

  google_ads: (t) => `
    DATE(${t}.segments_date)                  AS date,
    CAST(${t}.campaign_id AS STRING)          AS campaign_id,
    ${t}.campaign_name                        AS campaign_name,
    ${num(`${t}.metrics_impressions`)}        AS impressions,
    ${num(`${t}.metrics_clicks`)}             AS clicks,
    ${num(`${t}.metrics_cost_micros`)} / 1e6  AS spend,       -- Google Ads reporta custo em micros
    ${num(`${t}.metrics_conversions`)}        AS conversions`,

  tiktok_ads: (t) => `
    DATE(${t}.stat_time_day)                  AS date,
    CAST(${t}.campaign_id AS STRING)          AS campaign_id,
    ${t}.campaign_name                        AS campaign_name,
    ${num(`${t}.impressions`)}                AS impressions,
    ${num(`${t}.clicks`)}                     AS clicks,
    ${num(`${t}.spend`)}                      AS spend,
    ${num(`${t}.conversion`)}                 AS conversions`,
};

const dateColumn = { meta_ads: "date_start", google_ads: "segments_date", tiktok_ads: "stat_time_day" };

module.exports = { STANDARD, platforms, dateColumn };
