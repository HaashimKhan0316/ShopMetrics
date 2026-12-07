
WITH product_view AS (
    SELECT session_key,
           MIN(event_timestamp) AS t1
    FROM events
    WHERE event_name = 'view_item'
    GROUP BY session_key
),
cart AS (
    SELECT e.session_key,
           MIN(e.event_timestamp) AS t2
    FROM events e
    JOIN product_view v
        ON e.session_key = v.session_key
    WHERE e.event_name = 'add_to_cart'
      AND e.event_timestamp > v.t1
    GROUP BY e.session_key
),
checkout AS (
    SELECT e.session_key,
           MIN(e.event_timestamp) AS t3
    FROM events e
    JOIN cart c
        ON e.session_key = c.session_key
    WHERE e.event_name = 'begin_checkout'
      AND e.event_timestamp > c.t2
    GROUP BY e.session_key
),
payment AS (
    SELECT e.session_key,
           MIN(e.event_timestamp) AS t4
    FROM events e
    JOIN checkout c
        ON e.session_key = c.session_key
    WHERE e.event_name = 'add_payment_info'
      AND e.event_timestamp > c.t3
    GROUP BY e.session_key
),
purchase AS (
    SELECT e.session_key
    FROM events e
    JOIN payment p
        ON e.session_key = p.session_key
    WHERE e.event_name = 'purchase'
      AND e.event_timestamp > p.t4
    GROUP BY e.session_key
)
SELECT 'All Sessions' AS stage,
       COUNT(*) AS sessions
FROM sessions
UNION ALL
SELECT 'Product View', COUNT(*) FROM product_view
UNION ALL
SELECT 'Add to Cart', COUNT(*) FROM cart
UNION ALL
SELECT 'Checkout', COUNT(*) FROM checkout
UNION ALL
SELECT 'Payment', COUNT(*) FROM payment
UNION ALL
SELECT 'Purchase', COUNT(*) FROM purchase;
