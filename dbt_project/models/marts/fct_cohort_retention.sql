-- Gold Mart: Monthly Signup Cohort Logo & Revenue Retention Matrix

WITH account_cohorts AS (
    SELECT
        account_id,
        MIN(revenue_month) AS cohort_month
    FROM {{ ref('int_subscription_months') }}
    GROUP BY account_id
),

cohort_base AS (
    SELECT
        ac.cohort_month,
        COUNT(DISTINCT ac.account_id) AS cohort_size,
        ROUND(SUM(sm.mrr_usd), 2) AS cohort_initial_mrr_usd
    FROM account_cohorts AS ac
    INNER JOIN {{ ref('int_subscription_months') }} AS sm
        ON ac.account_id = sm.account_id
       AND ac.cohort_month = sm.revenue_month
    GROUP BY ac.cohort_month
),

cohort_activity AS (
    SELECT
        ac.cohort_month,
        sm.revenue_month,
        CAST(
            (EXTRACT(YEAR FROM sm.revenue_month) - EXTRACT(YEAR FROM ac.cohort_month)) * 12
            + (EXTRACT(MONTH FROM sm.revenue_month) - EXTRACT(MONTH FROM ac.cohort_month))
            AS INTEGER
        ) AS months_since_signup,
        COUNT(DISTINCT sm.account_id) AS retained_customers,
        ROUND(SUM(sm.mrr_usd), 2) AS retained_mrr_usd
    FROM account_cohorts AS ac
    INNER JOIN {{ ref('int_subscription_months') }} AS sm
        ON ac.account_id = sm.account_id
       AND sm.revenue_month >= ac.cohort_month
    GROUP BY ac.cohort_month, sm.revenue_month
)

SELECT
    ca.cohort_month,
    ca.revenue_month,
    ca.months_since_signup,
    cb.cohort_size,
    ca.retained_customers,
    ROUND(ca.retained_customers * 100.0 / cb.cohort_size, 2) AS logo_retention_pct,
    cb.cohort_initial_mrr_usd,
    ca.retained_mrr_usd,
    ROUND(ca.retained_mrr_usd * 100.0 / cb.cohort_initial_mrr_usd, 2) AS revenue_retention_pct
FROM cohort_activity AS ca
INNER JOIN cohort_base AS cb
    ON ca.cohort_month = cb.cohort_month
ORDER BY ca.cohort_month, ca.months_since_signup
