WITH source AS (
    SELECT * FROM {{ source('raw', 'subscriptions') }}
),

cleaned AS (
    SELECT
        TRIM(subscription_id) AS subscription_id,
        TRIM(account_id) AS account_id,
        CASE LOWER(TRIM(plan_name))
            WHEN 'starter' THEN 'Starter'
            WHEN 'growth' THEN 'Growth'
            WHEN 'business' THEN 'Business'
            WHEN 'enterprise' THEN 'Enterprise'
            ELSE 'Other'
        END AS plan_name,
        {{ cents_to_dollars('mrr_cents') }} AS mrr_usd,
        CAST(start_date AS DATE) AS start_date,
        CASE
            WHEN end_date IS NULL OR TRIM(end_date) = '' THEN NULL
            ELSE CAST(end_date AS DATE)
        END AS end_date,
        LOWER(TRIM(status)) AS status,
        ROW_NUMBER() OVER (
            PARTITION BY TRIM(subscription_id)
            ORDER BY _ingested_at DESC
        ) AS _rn
    FROM source
    WHERE subscription_id IS NOT NULL
)

SELECT
    subscription_id,
    account_id,
    plan_name,
    mrr_usd,
    start_date,
    end_date,
    status
FROM cleaned
WHERE _rn = 1
