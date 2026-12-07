
WITH session_metrics AS (
    SELECT
        campaign,
        traffic_source,
        COUNT(*) AS sessions,
        SUM(has_purchase) AS purchasing_sessions
    FROM sessions
    GROUP BY campaign, traffic_source
),
order_metrics AS (
    SELECT
        campaign,
        traffic_source,
        COUNT(*) AS orders,
        SUM(revenue_usd) AS revenue_usd
    FROM orders
    GROUP BY campaign, traffic_source
)
SELECT
    s.*,
    COALESCE(o.orders, 0) AS orders,
    o.revenue_usd,
    ROUND(
        100.0 * s.purchasing_sessions
        / NULLIF(s.sessions, 0), 2
    ) AS conversion_rate
FROM session_metrics s
LEFT JOIN order_metrics o
ON s.campaign = o.campaign
AND s.traffic_source = o.traffic_source;
