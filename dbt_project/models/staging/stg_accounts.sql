WITH source AS (
    SELECT * FROM {{ source('raw', 'accounts') }}
),

cleaned AS (
    SELECT
        TRIM(account_id) AS account_id,
        TRIM(company_name) AS company_name,
        CASE LOWER(TRIM(segment))
            WHEN 'smb' THEN 'SMB'
            WHEN 'mid-market' THEN 'Mid-Market'
            WHEN 'enterprise' THEN 'Enterprise'
            ELSE 'Other'
        END AS segment,
        CASE LOWER(TRIM(industry))
            WHEN 'fintech' THEN 'FinTech'
            WHEN 'e-commerce' THEN 'E-Commerce'
            WHEN 'healthcare' THEN 'Healthcare'
            WHEN 'logistics' THEN 'Logistics'
            WHEN 'edtech' THEN 'EdTech'
            WHEN 'media' THEN 'Media'
            ELSE 'Other'
        END AS industry,
        CASE LOWER(TRIM(acquisition_channel))
            WHEN 'organic' THEN 'Organic'
            WHEN 'paid search' THEN 'Paid Search'
            WHEN 'referral' THEN 'Referral'
            WHEN 'outbound' THEN 'Outbound'
            WHEN 'partner' THEN 'Partner'
            ELSE 'Other'
        END AS acquisition_channel,
        TRIM(region) AS region,
        CAST(created_at AS DATE) AS created_at,
        CAST(updated_at AS DATE) AS updated_at,
        ROW_NUMBER() OVER (
            PARTITION BY TRIM(account_id)
            ORDER BY CAST(updated_at AS DATE) DESC, _ingested_at DESC
        ) AS _rn
    FROM source
    WHERE account_id IS NOT NULL
)

SELECT
    account_id,
    company_name,
    segment,
    industry,
    acquisition_channel,
    region,
    created_at,
    DATE_TRUNC('month', created_at)::DATE AS signup_month,
    updated_at
FROM cleaned
WHERE _rn = 1
