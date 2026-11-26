SELECT date, campaign_name, SUM(impressions) AS impressions, SUM(clicks) AS clicks,
       ROUND(SAFE_DIVIDE(SUM(clicks), SUM(impressions)) * 100, 2) AS ctr_pct
FROM `your-gcp-project.gold.partner_delivery`
WHERE date BETWEEN @start_date AND @end_date
GROUP BY date, campaign_name
ORDER BY date, campaign_name
