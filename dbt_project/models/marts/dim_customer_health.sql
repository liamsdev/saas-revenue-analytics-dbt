-- Gold Mart: Customer 360 & Churn Risk / Health Score

WITH latest_month AS (
    SELECT MAX(revenue_month) AS as_of_month
    FROM {{ ref('int_subscription_months') }}
),

current_sub AS (
    SELECT
        sm.account_id,
        sm.plan_name AS current_plan,
        sm.mrr_usd AS current_mrr_usd
    FROM {{ ref('int_subscription_months') }} AS sm
    CROSS JOIN latest_month AS lm
    WHERE sm.revenue_month = lm.as_of_month
),

sub_tenure AS (
    SELECT
        account_id,
        MIN(revenue_month) AS first_active_month,
        MAX(revenue_month) AS last_active_month,
        COUNT(DISTINCT revenue_month) AS active_months
    FROM {{ ref('int_subscription_months') }}
    GROUP BY account_id
),

paid_ltv AS (
    SELECT
        account_id,
        ROUND(SUM(CASE WHEN status = 'paid' THEN amount_usd ELSE 0 END), 2) AS lifetime_paid_usd,
        COUNT(CASE WHEN status = 'paid' THEN 1 END) AS paid_invoices,
        COUNT(CASE WHEN status = 'refunded' THEN 1 END) AS refunded_invoices
    FROM {{ ref('stg_invoices') }}
    GROUP BY account_id
),

recent_usage AS (
    SELECT
        e.account_id,
        COUNT(*) AS events_last_60d,
        COUNT(DISTINCT e.event_type) AS distinct_features_used_60d
    FROM {{ ref('stg_product_events') }} AS e
    CROSS JOIN latest_month AS lm
    WHERE e.event_month >= (lm.as_of_month - INTERVAL 1 MONTH)::DATE
    GROUP BY e.account_id
)

SELECT
    a.account_id,
    a.company_name,
    a.segment,
    a.industry,
    a.acquisition_channel,
    a.region,
    a.signup_month,
    COALESCE(cs.current_plan, 'Churned') AS current_plan,
    COALESCE(cs.current_mrr_usd, 0.0) AS current_mrr_usd,
    COALESCE(st.active_months, 0) AS active_months,
    st.first_active_month,
    st.last_active_month,
    COALESCE(ltv.lifetime_paid_usd, 0.0) AS lifetime_paid_usd,
    COALESCE(ltv.paid_invoices, 0) AS paid_invoices,
    COALESCE(ltv.refunded_invoices, 0) AS refunded_invoices,
    COALESCE(ru.events_last_60d, 0) AS events_last_60d,
    COALESCE(ru.distinct_features_used_60d, 0) AS distinct_features_used_60d,
    CASE
        WHEN COALESCE(cs.current_mrr_usd, 0.0) = 0 THEN 'Churned'
        WHEN COALESCE(ru.events_last_60d, 0) < 6 THEN 'At Risk'
        WHEN COALESCE(ru.events_last_60d, 0) >= 14 THEN 'Champion'
        ELSE 'Healthy'
    END AS health_status
FROM {{ ref('stg_accounts') }} AS a
LEFT JOIN current_sub AS cs ON a.account_id = cs.account_id
LEFT JOIN sub_tenure AS st ON a.account_id = st.account_id
LEFT JOIN paid_ltv AS ltv ON a.account_id = ltv.account_id
LEFT JOIN recent_usage AS ru ON a.account_id = ru.account_id
ORDER BY current_mrr_usd DESC, lifetime_paid_usd DESC
