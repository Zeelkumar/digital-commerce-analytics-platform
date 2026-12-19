WITH events AS (
    SELECT
        user_pseudo_id,
        event_name,
        (
            SELECT ANY_VALUE(value.int_value)
            FROM UNNEST(event_params)
            WHERE key = 'ga_session_id'
        ) AS session_id
    FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
    WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
session_summary AS (
    SELECT
        user_pseudo_id,
        session_id,
        COUNTIF(event_name = 'view_item') > 0 AS viewed_product,
        COUNTIF(event_name = 'add_to_cart') > 0 AS added_to_cart,
        COUNTIF(event_name = 'begin_checkout') > 0 AS began_checkout,
        COUNTIF(event_name = 'purchase') > 0 AS purchased
    FROM events
    WHERE user_pseudo_id IS NOT NULL
        AND session_id IS NOT NULL
    GROUP BY user_pseudo_id, session_id
)
SELECT
    COUNT(*) AS total_sessions,
    COUNTIF(viewed_product) AS product_view_sessions,
    COUNTIF(added_to_cart) AS cart_sessions,
    COUNTIF(began_checkout) AS checkout_sessions,
    COUNTIF(purchased) AS purchase_sessions,
    ROUND(100 * SAFE_DIVIDE(
        COUNTIF(purchased), COUNT(*)
    ), 2) AS session_conversion_rate_pct
FROM session_summary;
