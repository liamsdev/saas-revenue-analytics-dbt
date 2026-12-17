WITH source AS (
    SELECT * FROM {{ source('raw', 'invoices') }}
),

cleaned AS (
    SELECT
        TRIM(invoice_id) AS invoice_id,
        TRIM(account_id) AS account_id,
        TRIM(subscription_id) AS subscription_id,
        CAST(invoice_date AS DATE) AS invoice_date,
        DATE_TRUNC('month', CAST(invoice_date AS DATE))::DATE AS invoice_month,
        {{ cents_to_dollars('amount_cents') }} AS amount_usd,
        UPPER(TRIM(currency)) AS currency,
        LOWER(TRIM(status)) AS status,
        ROW_NUMBER() OVER (
            PARTITION BY TRIM(invoice_id)
            ORDER BY _ingested_at DESC
        ) AS _rn
    FROM source
    WHERE invoice_id IS NOT NULL
)

SELECT
    invoice_id,
    account_id,
    subscription_id,
    invoice_date,
    invoice_month,
    amount_usd,
    currency,
    status
FROM cleaned
WHERE _rn = 1
