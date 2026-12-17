-- Expands subscription start/end segments onto a monthly calendar spine
-- at the (account_id, revenue_month) grain.

WITH date_bounds AS (
    SELECT
        MIN(DATE_TRUNC('month', start_date))::DATE AS min_month,
        MAX(
            COALESCE(
                DATE_TRUNC('month', end_date)::DATE - INTERVAL 1 MONTH,
                DATE '2026-06-01'
            )
        )::DATE AS max_month
    FROM {{ ref('stg_subscriptions') }}
),

month_spine AS (
    SELECT
        UNNEST(
            generate_series(
                (SELECT min_month FROM date_bounds),
                (SELECT max_month FROM date_bounds),
                INTERVAL 1 MONTH
            )
        )::DATE AS revenue_month
),

expanded AS (
    SELECT
        s.account_id,
        m.revenue_month,
        s.plan_name,
        s.mrr_usd
    FROM {{ ref('stg_subscriptions') }} AS s
    INNER JOIN month_spine AS m
        ON m.revenue_month >= DATE_TRUNC('month', s.start_date)::DATE
       AND (
           s.end_date IS NULL
           OR m.revenue_month < DATE_TRUNC('month', s.end_date)::DATE
       )
)

SELECT
    account_id,
    revenue_month,
    -- If an account ever had multiple active segments in a month, take the highest-value plan
    ARG_MAX(plan_name, mrr_usd) AS plan_name,
    ROUND(SUM(mrr_usd), 2) AS mrr_usd
FROM expanded
GROUP BY account_id, revenue_month
