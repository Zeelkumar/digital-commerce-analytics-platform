WITH purchases AS (
    SELECT
        user_pseudo_id,
        event_date,
        event_timestamp,
        (
            SELECT ANY_VALUE(value.int_value)
            FROM UNNEST(event_params)
            WHERE key = 'ga_session_id'
        ) AS session_id,
        CASE
            WHEN LOWER(TRIM(COALESCE(
                ecommerce.transaction_id, ''
            ))) IN ('', '(not set)', '<other>', 'null')
            THEN NULL
            ELSE TRIM(ecommerce.transaction_id)
        END AS transaction_id,
        ecommerce.purchase_revenue_in_usd AS revenue_usd,
        ecommerce.total_item_quantity AS total_item_quantity,
        COALESCE(NULLIF(TRIM(device.category), ''), 'Unknown')
            AS device_category,
        COALESCE(NULLIF(TRIM(traffic_source.source), ''), 'Unknown')
            AS acquisition_source,
        COALESCE(NULLIF(TRIM(traffic_source.medium), ''), 'Unknown')
            AS acquisition_medium,
        COALESCE(NULLIF(TRIM(geo.country), ''), 'Unknown')
            AS country
    FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
    WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
        AND event_name = 'purchase'
)

SELECT
    transaction_id,
    TO_HEX(SHA256(user_pseudo_id)) AS user_key,
    CASE
        WHEN user_pseudo_id IS NOT NULL AND session_id IS NOT NULL
        THEN TO_HEX(SHA256(TO_JSON_STRING(
            STRUCT(user_pseudo_id AS user_pseudo_id, session_id AS session_id)
        )))
    END AS session_key,
    PARSE_DATE('%Y%m%d', event_date) AS purchase_date,
    event_timestamp AS purchase_timestamp_micros,
    revenue_usd,
    total_item_quantity,
    device_category,
    acquisition_source,
    acquisition_medium,
    country
FROM purchases;
