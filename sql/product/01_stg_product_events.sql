WITH events AS (
    SELECT
        user_pseudo_id,
        event_date,
        event_name,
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
        items
    FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
    WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
        AND event_name IN (
            'view_item',
            'add_to_cart',
            'purchase'
        )
)

SELECT
    PARSE_DATE('%Y%m%d', event_date) AS event_date,
    event_name,
    event_timestamp,
    transaction_id,
    TO_HEX(SHA256(user_pseudo_id)) AS user_key,
    CASE
        WHEN user_pseudo_id IS NOT NULL
            AND session_id IS NOT NULL
        THEN TO_HEX(SHA256(TO_JSON_STRING(
            STRUCT(
                user_pseudo_id AS user_pseudo_id,
                session_id AS session_id
            )
        )))
    END AS session_key,
    CASE
        WHEN event_name = 'purchase'
        THEN TO_HEX(SHA256(TO_JSON_STRING(items)))
    END AS item_payload_key,
    item_offset,
    item.item_id AS product_id,
    item.item_name AS product_name,
    item.item_category AS product_category,
    item.item_brand AS product_brand,
    item.quantity AS quantity,
    item.price_in_usd AS price_usd,
    item.item_revenue_in_usd AS item_revenue_usd
FROM events
CROSS JOIN UNNEST(items) AS item
WITH OFFSET AS item_offset;
