
SELECT
    COUNT(*) AS sessions,
    COUNT(DISTINCT user_id) AS users,
    ROUND(
        100.0 * SUM(has_purchase)
        / NULLIF(COUNT(*), 0), 2
    ) AS conversion_rate,
    ROUND(
        100.0 * SUM(
            CASE
                WHEN has_add_to_cart = 1
                AND has_purchase = 0
                THEN 1 ELSE 0
            END
        ) / NULLIF(SUM(has_add_to_cart), 0),
        2
    ) AS cart_abandonment_rate
FROM sessions;

SELECT
    COUNT(*) AS identified_orders,
    SUM(revenue_usd) AS recorded_revenue,
    AVG(revenue_usd) AS average_order_value
FROM orders;
