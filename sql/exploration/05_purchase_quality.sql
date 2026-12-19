WITH purchases AS (
    SELECT
        user_pseudo_id,
        CASE
            WHEN LOWER(TRIM(COALESCE(
                ecommerce.transaction_id, ''
            ))) IN ('', '(not set)', '<other>', 'null')
            THEN NULL
            ELSE TRIM(ecommerce.transaction_id)
        END AS transaction_id,
        ecommerce.purchase_revenue_in_usd AS revenue_usd
    FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
    WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
        AND event_name = 'purchase'
),
transaction_checks AS (
    SELECT
        transaction_id,
        COUNT(*) AS event_count,
        COUNT(DISTINCT revenue_usd) AS revenue_values,
        COUNT(DISTINCT user_pseudo_id) AS user_count
    FROM purchases
    WHERE transaction_id IS NOT NULL
    GROUP BY transaction_id
)
SELECT
    COUNT(*) AS purchase_events,
    COUNT(DISTINCT transaction_id) AS unique_transaction_ids,
    COUNTIF(transaction_id IS NULL) AS missing_transaction_ids,
    COUNTIF(transaction_id IS NOT NULL)
        - COUNT(DISTINCT transaction_id) AS duplicate_transaction_rows,
    COUNTIF(revenue_usd IS NULL) AS missing_revenue,
    COUNTIF(revenue_usd = 0) AS zero_revenue,
    COUNTIF(revenue_usd < 0) AS negative_revenue,
    ROUND(SUM(revenue_usd), 2) AS raw_event_revenue_usd,
    (
        SELECT COUNTIF(revenue_values > 1)
        FROM transaction_checks
    ) AS conflicting_revenue_transactions,
    (
        SELECT COUNTIF(user_count > 1)
        FROM transaction_checks
    ) AS multi_user_transactions
FROM purchases;
