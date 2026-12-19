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
),

sessions AS (
    SELECT
        user_pseudo_id,
        session_id,
        PARSE_DATE('%Y%m%d', MIN(event_date)) AS session_date,
        ARRAY_AGG(
            STRUCT(
                device_category,
                acquisition_source,
                acquisition_medium,
                country
            )
            ORDER BY event_timestamp, device_category,
                acquisition_medium, acquisition_source, country
            LIMIT 1
        )[OFFSET(0)] AS dimensions,
        COUNT(*) AS event_count,
        COUNTIF(event_name = 'page_view') AS page_views,
        COUNTIF(event_name = 'purchase') AS purchase_events,
        COUNTIF(event_name = 'first_visit') > 0 AS new_user_session,
        COUNTIF(event_name = 'add_to_cart') > 0 AS added_to_cart,
        COUNTIF(event_name = 'begin_checkout') > 0 AS began_checkout,
        COUNTIF(event_name = 'purchase') > 0 AS purchased,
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
    TO_HEX(SHA256(TO_JSON_STRING(
        STRUCT(user_pseudo_id AS user_pseudo_id, session_id AS session_id)
    ))) AS session_key,
    TO_HEX(SHA256(user_pseudo_id)) AS user_key,
    session_date,
    dimensions.device_category,
    dimensions.acquisition_source,
    dimensions.acquisition_medium,
    dimensions.country,
    event_count,
    page_views,
    purchase_events,
    CAST(new_user_session AS INT64) AS new_user_session,
    CAST(added_to_cart AS INT64) AS added_to_cart,
    CAST(began_checkout AS INT64) AS began_checkout,
    CAST(purchased AS INT64) AS purchased,
    CAST(view_time IS NOT NULL AS INT64) AS funnel_view,
    CAST(cart_time IS NOT NULL AS INT64) AS funnel_cart,
    CAST(checkout_time IS NOT NULL AS INT64) AS funnel_checkout,
    CAST(purchase_time IS NOT NULL AS INT64) AS funnel_purchase
FROM purchase_stage;
