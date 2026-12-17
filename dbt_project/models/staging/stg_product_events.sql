WITH source AS (
    SELECT * FROM {{ source('raw', 'product_events') }}
),

cleaned AS (
    SELECT
        TRIM(event_id) AS event_id,
        TRIM(account_id) AS account_id,
        LOWER(TRIM(event_type)) AS event_type,
        CAST(event_timestamp AS TIMESTAMP) AS event_timestamp,
        DATE_TRUNC('month', CAST(event_timestamp AS TIMESTAMP))::DATE AS event_month,
        ROW_NUMBER() OVER (
            PARTITION BY TRIM(event_id)
            ORDER BY _ingested_at DESC
        ) AS _rn
    FROM source
    WHERE event_id IS NOT NULL
)

SELECT
    event_id,
    account_id,
    event_type,
    event_timestamp,
    event_month
FROM cleaned
WHERE _rn = 1
