// Gera 1 tabela silver incremental por marca × plataforma, todas no mesmo schema.
const { brands } = require("includes/brands");
const { platforms, dateColumn } = require("includes/platforms");

const lookback = dataform.projectConfig.vars.lookback_days;

brands.forEach((b) =>
  Object.entries(b.platforms).forEach(([platform, rawTable]) => {
    if (!platforms[platform]) throw new Error(`plataforma sem mapeamento: ${platform}`);

    publish(`${b.id}_${platform}_silver`, {
      type: "incremental",
      schema: "silver",
      uniqueKey: ["date", "campaign_id"],
      bigquery: { partitionBy: "date", clusterBy: ["campaign_id"], updatePartitionFilter: `date >= DATE_SUB(CURRENT_DATE(), INTERVAL ${Number(lookback) + 1} DAY)` },
      assertions: { nonNull: ["date", "campaign_id"], uniqueKey: ["date", "campaign_id"] },
      tags: ["silver", b.id, platform],
      description: `Mídia ${platform} da marca ${b.id}, padronizada e agregada por dia × campanha.`,
    }).query((ctx) => `
      SELECT
        date,
        '${b.id}'       AS brand,
        '${platform}'   AS platform,
        campaign_id,
        ANY_VALUE(campaign_name) AS campaign_name,
        SUM(impressions) AS impressions,
        SUM(clicks)      AS clicks,
        SUM(spend)       AS spend,
        SUM(conversions) AS conversions
      FROM (
        SELECT ${platforms[platform]("r")}
        FROM ${ctx.ref({ schema: b.raw_dataset, name: rawTable })} AS r
        ${ctx.when(ctx.incremental(),
          `WHERE DATE(r.${dateColumn[platform]}) >= DATE_SUB(CURRENT_DATE(), INTERVAL ${lookback} DAY)`)}
      )
      WHERE date IS NOT NULL
      GROUP BY date, campaign_id
    `);
  })
);
