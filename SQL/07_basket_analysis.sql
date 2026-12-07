
WITH items AS (
    SELECT DISTINCT order_id, product_id
    FROM dataset_2_order_items
    WHERE order_id IS NOT NULL
      AND product_id IS NOT NULL
),
pairs AS (
    SELECT
        a.product_id AS product_a,
        b.product_id AS product_b,
        COUNT(*) AS pair_count
    FROM items a
    JOIN items b
      ON a.order_id = b.order_id
     AND a.product_id < b.product_id
    GROUP BY a.product_id, b.product_id
),
singles AS (
    SELECT product_id, COUNT(*) AS frequency
    FROM items
    GROUP BY product_id
),
totals AS (
    SELECT COUNT(DISTINCT order_id) AS baskets
    FROM items
)
SELECT
    p.product_a,
    p.product_b,
    p.pair_count,
    1.0 * p.pair_count / t.baskets AS support,
    1.0 * p.pair_count / a.frequency AS confidence,
    1.0 * p.pair_count * t.baskets
        / a.frequency / b.frequency AS lift
FROM pairs p
JOIN singles a ON p.product_a = a.product_id
JOIN singles b ON p.product_b = b.product_id
CROSS JOIN totals t
WHERE p.pair_count >= 5
ORDER BY lift DESC;
