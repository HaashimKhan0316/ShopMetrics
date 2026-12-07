
SELECT
    month,
    COUNT(DISTINCT order_id) AS orders,
    SUM(total_amount_usd) AS recorded_order_value
FROM dataset_1_orders
WHERE CAST(year AS INTEGER) = 2026
GROUP BY month
ORDER BY month;

SELECT
    category,
    COUNT(DISTINCT order_id) AS orders,
    SUM(total_amount_usd) AS recorded_order_value
FROM dataset_1_orders
WHERE CAST(year AS INTEGER) = 2026
GROUP BY category
ORDER BY recorded_order_value DESC;
