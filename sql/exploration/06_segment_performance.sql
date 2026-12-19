WITH events AS (
    SELECT
        user_pseudo_id,
        event_timestamp,
        event_name,
        (
            SELECT ANY_VALUE(value.int_value)
            FROM UNNEST(event_params)
            WHERE key = 'ga_session_id'
        ) AS session_id,
        COALESCE(
            NULLIF(TRIM(device.category), ''),
            'Unknown'
        ) AS device_category,
        COALESCE(
            NULLIF(TRIM(traffic_source.medium), ''),
            'Unknown'
        ) AS acquisition_medium
    FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
    WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
sessions AS (
    SELECT
        user_pseudo_id,
        session_id,
        ARRAY_AGG(
            STRUCT(device_category, acquisition_medium)
            ORDER BY event_timestamp, device_category,
                acquisition_medium
            LIMIT 1
        )[OFFSET(0)] AS dimensions,
        COUNTIF(event_name = 'purchase') > 0 AS purchased
    FROM events
    WHERE user_pseudo_id IS NOT NULL
        AND session_id IS NOT NULL
    GROUP BY user_pseudo_id, session_id
)

SELECT
    'Device' AS segment_type,
    dimensions.device_category AS segment,
    COUNT(*) AS total_sessions,
    COUNTIF(purchased) AS purchase_sessions,
    ROUND(100 * SAFE_DIVIDE(
        COUNTIF(purchased), COUNT(*)
    ), 2) AS conversion_rate_pct
FROM sessions
GROUP BY segment

UNION ALL

SELECT
    'First-user acquisition medium' AS segment_type,
    dimensions.acquisition_medium AS segment,
    COUNT(*) AS total_sessions,
    COUNTIF(purchased) AS purchase_sessions,
    ROUND(100 * SAFE_DIVIDE(
        COUNTIF(purchased), COUNT(*)
    ), 2) AS conversion_rate_pct
FROM sessions
GROUP BY segment

ORDER BY segment_type, total_sessions DESC;
