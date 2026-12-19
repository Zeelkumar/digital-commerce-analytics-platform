WITH events AS (
    SELECT
        user_pseudo_id,
        event_name,
        event_timestamp,
        (
            SELECT ANY_VALUE(value.int_value)
            FROM UNNEST(event_params)
            WHERE key = 'ga_session_id'
        ) AS session_id
    FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
    WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
sessions AS (
    SELECT
        user_pseudo_id,
        session_id,
        ARRAY_AGG(
            STRUCT(event_name, event_timestamp)
        ) AS session_events,
        MIN(
            IF(event_name = 'view_item', event_timestamp, NULL)
        ) AS view_time
    FROM events
    WHERE user_pseudo_id IS NOT NULL
        AND session_id IS NOT NULL
    GROUP BY user_pseudo_id, session_id
),
cart_stage AS (
    SELECT *,
        (
            SELECT MIN(e.event_timestamp)
            FROM UNNEST(session_events) AS e
            WHERE e.event_name = 'add_to_cart'
                AND e.event_timestamp > view_time
        ) AS cart_time
    FROM sessions
),
checkout_stage AS (
    SELECT *,
        (
            SELECT MIN(e.event_timestamp)
            FROM UNNEST(session_events) AS e
            WHERE e.event_name = 'begin_checkout'
                AND e.event_timestamp > cart_time
        ) AS checkout_time
    FROM cart_stage
),
purchase_stage AS (
    SELECT *,
        (
            SELECT MIN(e.event_timestamp)
            FROM UNNEST(session_events) AS e
            WHERE e.event_name = 'purchase'
                AND e.event_timestamp > checkout_time
        ) AS purchase_time
    FROM checkout_stage
)
SELECT
    COUNT(*) AS total_sessions,
    COUNTIF(view_time IS NOT NULL) AS viewed_product,
    COUNTIF(cart_time IS NOT NULL) AS added_to_cart,
    COUNTIF(checkout_time IS NOT NULL) AS began_checkout,
    COUNTIF(purchase_time IS NOT NULL) AS completed_purchase,
    ROUND(100 * SAFE_DIVIDE(
        COUNTIF(purchase_time IS NOT NULL),
        COUNTIF(view_time IS NOT NULL)
    ), 2) AS product_to_purchase_pct
FROM purchase_stage;
