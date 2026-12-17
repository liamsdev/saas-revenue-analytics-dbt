-- Classifies every account-month into SaaS MRR waterfall movements:
-- new, expansion, contraction, churn, reactivation, retained, or inactive.

WITH active_months AS (
    SELECT
        account_id,
        revenue_month,
        plan_name,
        mrr_usd
    FROM {{ ref('int_subscription_months') }}
),

account_bounds AS (
    SELECT
        account_id,
        MIN(revenue_month) AS first_active_month
    FROM active_months
    GROUP BY account_id
),

global_max AS (
    SELECT MAX(revenue_month) AS max_month FROM active_months
),

account_month_grid AS (
    SELECT
        ab.account_id,
        ab.first_active_month,
        m.revenue_month
    FROM account_bounds AS ab
    CROSS JOIN (
        SELECT DISTINCT revenue_month FROM active_months
    ) AS m
    CROSS JOIN global_max AS gm
    WHERE m.revenue_month >= ab.first_active_month
      AND m.revenue_month <= gm.max_month
),

joined AS (
    SELECT
        g.account_id,
        g.first_active_month,
        g.revenue_month,
        am.plan_name,
        COALESCE(am.mrr_usd, 0.0) AS mrr_usd
    FROM account_month_grid AS g
    LEFT JOIN active_months AS am
        ON g.account_id = am.account_id
       AND g.revenue_month = am.revenue_month
),

with_lag AS (
    SELECT
        account_id,
        first_active_month,
        revenue_month,
        plan_name,
        mrr_usd,
        COALESCE(
            LAG(mrr_usd, 1) OVER (PARTITION BY account_id ORDER BY revenue_month),
            0.0
        ) AS previous_mrr_usd
    FROM joined
)

SELECT
    account_id,
    revenue_month,
    first_active_month,
    plan_name,
    previous_mrr_usd,
    mrr_usd,
    ROUND(mrr_usd - previous_mrr_usd, 2) AS mrr_change_usd,
    CASE
        WHEN revenue_month = first_active_month AND mrr_usd > 0 THEN 'new'
        WHEN previous_mrr_usd = 0 AND mrr_usd > 0 THEN 'reactivation'
        WHEN previous_mrr_usd > 0 AND mrr_usd > previous_mrr_usd THEN 'expansion'
        WHEN previous_mrr_usd > 0 AND mrr_usd > 0 AND mrr_usd < previous_mrr_usd THEN 'contraction'
        WHEN previous_mrr_usd > 0 AND mrr_usd = 0 THEN 'churn'
        WHEN previous_mrr_usd > 0 AND mrr_usd = previous_mrr_usd THEN 'retained'
        ELSE 'inactive'
    END AS movement_type
FROM with_lag
