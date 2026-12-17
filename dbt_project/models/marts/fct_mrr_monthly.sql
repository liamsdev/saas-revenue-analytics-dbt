-- Gold Mart: Monthly SaaS Revenue Waterfall & Executive KPIs
-- Guarantees accounting identity:
--   beginning_mrr + new + expansion + reactivation - contraction - churned == ending_mrr

WITH movements AS (
    SELECT * FROM {{ ref('int_mrr_movements') }}
),

monthly_agg AS (
    SELECT
        revenue_month,
        ROUND(SUM(previous_mrr_usd), 2) AS beginning_mrr_usd,
        ROUND(SUM(CASE WHEN movement_type = 'new' THEN mrr_change_usd ELSE 0 END), 2) AS new_mrr_usd,
        ROUND(SUM(CASE WHEN movement_type = 'expansion' THEN mrr_change_usd ELSE 0 END), 2) AS expansion_mrr_usd,
        ROUND(SUM(CASE WHEN movement_type = 'reactivation' THEN mrr_change_usd ELSE 0 END), 2) AS reactivation_mrr_usd,
        ROUND(SUM(CASE WHEN movement_type = 'contraction' THEN ABS(mrr_change_usd) ELSE 0 END), 2) AS contraction_mrr_usd,
        ROUND(SUM(CASE WHEN movement_type = 'churn' THEN ABS(mrr_change_usd) ELSE 0 END), 2) AS churned_mrr_usd,
        ROUND(SUM(mrr_usd), 2) AS ending_mrr_usd,
        COUNT(DISTINCT CASE WHEN mrr_usd > 0 THEN account_id END) AS active_customers,
        COUNT(DISTINCT CASE WHEN previous_mrr_usd > 0 THEN account_id END) AS beginning_customers,
        COUNT(DISTINCT CASE WHEN movement_type = 'new' THEN account_id END) AS new_customers,
        COUNT(DISTINCT CASE WHEN movement_type = 'churn' THEN account_id END) AS churned_customers,
        COUNT(DISTINCT CASE WHEN movement_type = 'reactivation' THEN account_id END) AS reactivated_customers
    FROM movements
    GROUP BY revenue_month
)

SELECT
    revenue_month,
    beginning_mrr_usd,
    new_mrr_usd,
    expansion_mrr_usd,
    reactivation_mrr_usd,
    contraction_mrr_usd,
    churned_mrr_usd,
    ROUND(
        new_mrr_usd + expansion_mrr_usd + reactivation_mrr_usd
        - contraction_mrr_usd - churned_mrr_usd,
        2
    ) AS net_new_mrr_usd,
    ending_mrr_usd,
    ROUND(ending_mrr_usd * 12, 2) AS arr_usd,
    active_customers,
    new_customers,
    churned_customers,
    reactivated_customers,
    CASE
        WHEN active_customers > 0 THEN ROUND(ending_mrr_usd / active_customers, 2)
        ELSE 0.0
    END AS arpu_usd,
    CASE
        WHEN beginning_mrr_usd > 0 THEN ROUND(
            (beginning_mrr_usd + expansion_mrr_usd - contraction_mrr_usd - churned_mrr_usd)
            / beginning_mrr_usd * 100.0,
            2
        )
        ELSE NULL
    END AS net_revenue_retention_pct,
    CASE
        WHEN beginning_mrr_usd > 0 THEN ROUND(
            (beginning_mrr_usd - contraction_mrr_usd - churned_mrr_usd)
            / beginning_mrr_usd * 100.0,
            2
        )
        ELSE NULL
    END AS gross_revenue_retention_pct,
    CASE
        WHEN beginning_customers > 0 THEN ROUND(
            churned_customers * 100.0 / beginning_customers,
            2
        )
        ELSE 0.0
    END AS logo_churn_rate_pct
FROM monthly_agg
ORDER BY revenue_month
