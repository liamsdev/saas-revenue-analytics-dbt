-- Singular Data Quality Test:
-- Ensures no active monthly MRR or customer MRR is ever negative.

SELECT
    revenue_month,
    ending_mrr_usd
FROM {{ ref('fct_mrr_monthly') }}
WHERE ending_mrr_usd < 0
   OR beginning_mrr_usd < 0
   OR new_mrr_usd < 0
   OR expansion_mrr_usd < 0
   OR contraction_mrr_usd < 0
   OR churned_mrr_usd < 0
