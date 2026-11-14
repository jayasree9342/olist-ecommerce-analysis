-- =====================================================================
-- Olist E-Commerce: business questions answered in SQL (SQLite dialect)
-- Each block starts with "-- @name:" so src/02_run_sql.py can run them
-- one by one and save each result to outputs/sql/<name>.csv
--
-- Definitions used throughout
--   revenue  = SUM(order_items.price)  (product value, excludes freight)
--   delivered order = orders.is_delivered = 1
--   late     = delivered after the estimated delivery date
-- =====================================================================


-- @name: q01_kpi_overview
-- Q1. Headline KPIs for the business (delivered orders only).
WITH order_value AS (
    SELECT order_id, SUM(price) AS order_revenue, SUM(freight_value) AS order_freight
    FROM order_items
    GROUP BY order_id
)
SELECT
    COUNT(*)                                        AS delivered_orders,
    ROUND(SUM(ov.order_revenue), 0)                 AS revenue_brl,
    ROUND(AVG(ov.order_revenue), 2)                 AS avg_order_value_brl,
    COUNT(DISTINCT c.customer_unique_id)            AS unique_customers,
    ROUND(AVG(o.delivery_days), 1)                  AS avg_delivery_days,
    ROUND(100.0 * AVG(o.is_late), 1)                AS late_pct,
    ROUND(AVG(r.review_score), 2)                   AS avg_review_score
FROM orders o
JOIN order_value ov ON ov.order_id = o.order_id
JOIN customers c    ON c.customer_id = o.customer_id
LEFT JOIN reviews r ON r.order_id = o.order_id
WHERE o.is_delivered = 1;


-- @name: q02_monthly_trend
-- Q2. Monthly orders and revenue with month-over-month growth (LAG).
--     Partial months at the start/end of the dataset are excluded.
WITH monthly AS (
    SELECT o.purchase_month                 AS month,
           COUNT(DISTINCT o.order_id)       AS orders,
           ROUND(SUM(oi.price), 0)          AS revenue
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
      AND o.purchase_month BETWEEN '2017-01' AND '2018-08'
    GROUP BY o.purchase_month
)
SELECT month, orders, revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
                   / LAG(revenue) OVER (ORDER BY month), 1)        AS revenue_mom_pct,
       SUM(revenue) OVER (ORDER BY month)                           AS cumulative_revenue
FROM monthly
ORDER BY month;


-- @name: q03_top_categories
-- Q3. Top 10 categories by revenue and their share of total revenue.
WITH cat AS (
    SELECT p.category, SUM(oi.price) AS revenue, COUNT(DISTINCT oi.order_id) AS orders
    FROM order_items oi
    JOIN orders o   ON o.order_id = oi.order_id AND o.is_delivered = 1
    JOIN products p ON p.product_id = oi.product_id
    GROUP BY p.category
)
SELECT category, orders, ROUND(revenue, 0) AS revenue,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 1)                      AS revenue_share_pct,
       ROUND(100.0 * SUM(revenue) OVER (ORDER BY revenue DESC)
                   / SUM(revenue) OVER (), 1)                                AS cumulative_share_pct
FROM cat
ORDER BY revenue DESC
LIMIT 10;


-- @name: q04_category_health
-- Q4. Which big categories have the unhappiest customers?
--     (categories with at least 1,000 delivered orders, worst review first)
--     First collapse to one row per (order, category) so an order with 3 items
--     is not counted 3 times in the review / late averages (join fan-out).
WITH order_cat AS (
    SELECT oi.order_id, p.category,
           SUM(oi.price) AS revenue, AVG(oi.freight_value) AS avg_freight
    FROM order_items oi
    JOIN products p ON p.product_id = oi.product_id
    GROUP BY oi.order_id, p.category
)
SELECT oc.category,
       COUNT(*)                                AS orders,
       ROUND(SUM(oc.revenue), 0)               AS revenue,
       ROUND(AVG(r.review_score), 2)           AS avg_review,
       ROUND(100.0 * AVG(o.is_late), 1)        AS late_pct,
       ROUND(AVG(oc.avg_freight), 2)           AS avg_freight
FROM order_cat oc
JOIN orders o       ON o.order_id = oc.order_id AND o.is_delivered = 1
LEFT JOIN reviews r ON r.order_id = oc.order_id
GROUP BY oc.category
HAVING COUNT(*) >= 1000
ORDER BY avg_review ASC;


-- @name: q05_delay_vs_review
-- Q5. Does late delivery hurt review scores? Bucket orders by days early/late.
SELECT
    CASE
        WHEN o.delay_days <= -10 THEN '1. 10+ days early'
        WHEN o.delay_days <=   0 THEN '2. 0-10 days early'
        WHEN o.delay_days <=   3 THEN '3. 1-3 days late'
        WHEN o.delay_days <=   7 THEN '4. 4-7 days late'
        ELSE                          '5. 7+ days late'
    END                                                        AS delivery_bucket,
    COUNT(*)                                                   AS orders,
    ROUND(AVG(r.review_score), 2)                              AS avg_review,
    ROUND(100.0 * AVG(CASE WHEN r.review_score <= 2 THEN 1.0 ELSE 0 END), 1) AS pct_1_or_2_star
FROM orders o
JOIN reviews r ON r.order_id = o.order_id
WHERE o.is_delivered = 1
GROUP BY delivery_bucket
ORDER BY delivery_bucket;


-- @name: q06_state_logistics
-- Q6. Delivery performance by customer state (states with 500+ delivered orders).
SELECT c.customer_state                       AS state,
       COUNT(*)                               AS orders,
       ROUND(AVG(o.delivery_days), 1)         AS avg_delivery_days,
       ROUND(100.0 * AVG(o.is_late), 1)       AS late_pct,
       ROUND(AVG(r.review_score), 2)          AS avg_review
FROM orders o
JOIN customers c    ON c.customer_id = o.customer_id
LEFT JOIN reviews r ON r.order_id = o.order_id
WHERE o.is_delivered = 1
GROUP BY c.customer_state
HAVING COUNT(*) >= 500
ORDER BY late_pct DESC;


-- @name: q07_repeat_customers
-- Q7. How many customers come back? (customer_unique_id = the real person)
WITH per_person AS (
    SELECT c.customer_unique_id, COUNT(DISTINCT o.order_id) AS n_orders
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY c.customer_unique_id
)
SELECT COUNT(*)                                                      AS customers,
       SUM(CASE WHEN n_orders > 1 THEN 1 ELSE 0 END)                 AS repeat_customers,
       ROUND(100.0 * AVG(CASE WHEN n_orders > 1 THEN 1.0 ELSE 0 END), 2) AS repeat_rate_pct,
       MAX(n_orders)                                                 AS max_orders_by_one_customer
FROM per_person;


-- @name: q08_payment_mix
-- Q8. Payment methods: share of orders, average value and instalments.
--     Each order is counted under its main (sequential = 1) payment method.
WITH order_pay AS (
    SELECT order_id,
           MAX(CASE WHEN payment_sequential = 1 THEN payment_type END) AS main_type,
           SUM(payment_value)                                          AS paid,
           MAX(payment_installments)                                   AS installments
    FROM payments
    GROUP BY order_id
)
SELECT main_type                                                   AS payment_type,
       COUNT(*)                                                    AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)          AS share_pct,
       ROUND(AVG(paid), 2)                                         AS avg_paid_brl,
       ROUND(AVG(installments), 1)                                 AS avg_installments
FROM order_pay
WHERE main_type IS NOT NULL
GROUP BY main_type
ORDER BY orders DESC;


-- @name: q09_top_sellers
-- Q9. Top 10 sellers by revenue (DENSE_RANK) with their service quality.
WITH seller_order AS (            -- one row per (seller, order): avoids fan-out
    SELECT seller_id, order_id, SUM(price) AS revenue
    FROM order_items
    GROUP BY seller_id, order_id
),
s AS (
    SELECT so.seller_id,
           SUM(so.revenue)                     AS revenue,
           COUNT(*)                            AS orders,
           AVG(r.review_score)                 AS avg_review,
           AVG(o.is_late)                      AS late_rate
    FROM seller_order so
    JOIN orders o       ON o.order_id = so.order_id AND o.is_delivered = 1
    LEFT JOIN reviews r ON r.order_id = so.order_id
    GROUP BY so.seller_id
)
SELECT DENSE_RANK() OVER (ORDER BY s.revenue DESC)   AS rank,
       substr(s.seller_id, 1, 8)                     AS seller,
       se.seller_state                               AS state,
       s.orders, ROUND(s.revenue, 0)                 AS revenue,
       ROUND(s.avg_review, 2)                        AS avg_review,
       ROUND(100.0 * s.late_rate, 1)                 AS late_pct
FROM s
JOIN sellers se ON se.seller_id = s.seller_id
ORDER BY rank
LIMIT 10;


-- @name: q10_best_category_per_state
-- Q10. The #1 category in each of the 8 biggest states (ROW_NUMBER per partition).
WITH big_states AS (
    SELECT c.customer_state FROM orders o JOIN customers c ON c.customer_id = o.customer_id
    GROUP BY c.customer_state ORDER BY COUNT(*) DESC LIMIT 8
),
state_cat AS (
    SELECT c.customer_state AS state, p.category, SUM(oi.price) AS revenue
    FROM order_items oi
    JOIN orders o    ON o.order_id = oi.order_id AND o.is_delivered = 1
    JOIN customers c ON c.customer_id = o.customer_id
    JOIN products p  ON p.product_id = oi.product_id
    WHERE c.customer_state IN (SELECT customer_state FROM big_states)
    GROUP BY c.customer_state, p.category
),
ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY state ORDER BY revenue DESC) AS rn
    FROM state_cat
)
SELECT state, category AS top_category, ROUND(revenue, 0) AS revenue
FROM ranked WHERE rn = 1
ORDER BY revenue DESC;


-- @name: q11_purchase_timing
-- Q11. When do customers shop? Orders by weekday (0 = Sunday).
SELECT CAST(strftime('%w', order_purchase_timestamp) AS INTEGER) AS weekday_num,
       CASE strftime('%w', order_purchase_timestamp)
            WHEN '0' THEN 'Sun' WHEN '1' THEN 'Mon' WHEN '2' THEN 'Tue' WHEN '3' THEN 'Wed'
            WHEN '4' THEN 'Thu' WHEN '5' THEN 'Fri' ELSE 'Sat' END    AS weekday,
       COUNT(*)                                                      AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)            AS share_pct
FROM orders
GROUP BY weekday_num
ORDER BY weekday_num;


-- @name: q12_freight_burden
-- Q12. Freight as a % of product price, by customer state (500+ orders).
--      High values = shipping is a big part of what the customer pays.
SELECT c.customer_state                                         AS state,
       COUNT(DISTINCT o.order_id)                               AS orders,
       ROUND(AVG(oi.freight_value), 2)                          AS avg_freight,
       ROUND(100.0 * SUM(oi.freight_value) / SUM(oi.price), 1)  AS freight_pct_of_price
FROM order_items oi
JOIN orders o    ON o.order_id = oi.order_id AND o.is_delivered = 1
JOIN customers c ON c.customer_id = o.customer_id
GROUP BY c.customer_state
HAVING COUNT(DISTINCT o.order_id) >= 500
ORDER BY freight_pct_of_price DESC;
