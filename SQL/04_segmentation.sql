
SELECT
    device_type,
    COUNT(*) AS sessions,
    SUM(has_purchase) AS purchasing_sessions,
    ROUND(
        100.0 * SUM(has_purchase)
        / NULLIF(COUNT(*), 0), 2
    ) AS conversion_rate
FROM sessions
GROUP BY device_type;

SELECT
    country,
    COUNT(*) AS sessions,
    SUM(has_purchase) AS purchasing_sessions
FROM sessions
GROUP BY country
ORDER BY sessions DESC;

SELECT
    traffic_source,
    COUNT(*) AS sessions,
    SUM(has_purchase) AS purchasing_sessions
FROM sessions
GROUP BY traffic_source;
