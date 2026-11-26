-- Entregue acumulado por linha e KPI, a partir de uma tabela silver unificada de mídia.
-- O valor do KPI é escolhido por linha (impressions / clicks / video_views), sem pivot no Python.
SELECT
  line_id,
  kpi,
  SUM(CASE kpi
        WHEN 'impressions' THEN impressions
        WHEN 'clicks'      THEN clicks
        WHEN 'video_views' THEN video_views
      END) AS delivered
FROM `your-gcp-project.silver.media_daily`
CROSS JOIN UNNEST(['impressions', 'clicks', 'video_views']) AS kpi
WHERE line_id IN UNNEST(@line_ids)
  AND date < CURRENT_DATE()          -- só dias consolidados
GROUP BY line_id, kpi
