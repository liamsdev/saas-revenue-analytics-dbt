-- Singular Data Quality Test:
-- Verifies the SaaS MRR waterfall accounting identity holds for every month:
--   beginning_mrr + net_new_mrr == ending_mrr

SELECT
    revenue_month,
    beginning_mrr_usd,
    net_new_mrr_usd,
    ending_mrr_usd,
    ROUND((beginning_mrr_usd + net_new_mrr_usd) - ending_mrr_usd, 2) AS discrepancy_usd
FROM {{ ref('fct_mrr_monthly') }}
WHERE ABS((beginning_mrr_usd + net_new_mrr_usd) - ending_mrr_usd) > 0.01
