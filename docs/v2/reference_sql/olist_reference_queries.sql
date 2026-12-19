-- AURORA V2 Phase 0: Reviewed Reference SQL Queries for Olist Baseline Metrics
-- Dialect: SQLite (read-only against backend/aurora.db)

-- 1. Total Orders
-- name: total_orders
SELECT COUNT(*) AS total_orders
FROM orders;

-- 2. Total Merchandise Sales (item price only, excluding freight)
-- name: total_merchandise_sales
SELECT ROUND(SUM(price), 2) AS total_merchandise_sales
FROM order_items;

-- 3. Total Freight Value
-- name: total_freight_value
SELECT ROUND(SUM(freight_value), 2) AS total_freight_value
FROM order_items;

-- 4. Total Payment Value (Gross Payment Volume / Cashflow)
-- name: total_payment_value
SELECT ROUND(SUM(payment_value), 2) AS total_payment_value
FROM order_payments;

-- 5. Average Order Payment (pre-aggregated per order_id to handle split payments)
-- name: average_order_payment
WITH order_payment_totals AS (
    SELECT order_id, SUM(payment_value) AS order_payment
    FROM order_payments
    GROUP BY order_id
)
SELECT
    COUNT(*) AS paid_orders,
    ROUND(AVG(order_payment), 2) AS average_order_payment
FROM order_payment_totals;

-- 6. Average Customer Review Score
-- name: average_customer_review_score
SELECT
    COUNT(*) AS total_reviews,
    ROUND(AVG(review_score), 4) AS average_review_score
FROM order_reviews;

-- 7. Average Delivery Duration (days from purchase to customer delivery for delivered orders)
-- name: average_delivery_duration
SELECT
    COUNT(*) AS delivered_with_timestamps,
    ROUND(AVG(julianday(order_delivered_customer_date) - julianday(order_purchase_timestamp)), 2) AS average_delivery_days
FROM orders
WHERE order_status = 'delivered'
  AND order_delivered_customer_date IS NOT NULL
  AND order_purchase_timestamp IS NOT NULL;

-- 8. Cancellation Rate
-- name: cancellation_rate
SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN order_status = 'canceled' THEN 1 ELSE 0 END) AS canceled_orders,
    ROUND(100.0 * SUM(CASE WHEN order_status = 'canceled' THEN 1 ELSE 0 END) / COUNT(*), 4) AS cancellation_rate_pct
FROM orders;

-- 9. Revenue by Product Category (Top 10 by merchandise sales, English-translated)
-- name: revenue_by_product_category
SELECT
    COALESCE(t.product_category_name_english, p.product_category_name, 'Unknown') AS product_category,
    COUNT(DISTINCT oi.order_id) AS order_count,
    COUNT(*) AS item_count,
    ROUND(SUM(oi.price), 2) AS merchandise_sales,
    ROUND(SUM(oi.freight_value), 2) AS freight_value
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
LEFT JOIN product_category_name_translation t ON p.product_category_name = t.product_category_name
GROUP BY product_category
ORDER BY merchandise_sales DESC
LIMIT 10;

-- 10. Revenue by Customer State (Top 10 by merchandise sales)
-- name: revenue_by_customer_state
SELECT
    c.customer_state,
    COUNT(DISTINCT o.order_id) AS order_count,
    ROUND(SUM(oi.price), 2) AS merchandise_sales,
    ROUND(SUM(oi.freight_value), 2) AS freight_value
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY c.customer_state
ORDER BY merchandise_sales DESC
LIMIT 10;

-- 11. Monthly Revenue Trends (using CTE pre-aggregation to avoid 1:M inflation)
-- name: monthly_revenue_trends
WITH items_per_order AS (
    SELECT order_id, SUM(price) AS merchandise_sales, SUM(freight_value) AS freight_value
    FROM order_items
    GROUP BY order_id
),
payments_per_order AS (
    SELECT order_id, SUM(payment_value) AS payment_value
    FROM order_payments
    GROUP BY order_id
)
SELECT
    strftime('%Y-%m', o.order_purchase_timestamp) AS order_month,
    COUNT(DISTINCT o.order_id) AS total_orders,
    ROUND(COALESCE(SUM(i.merchandise_sales), 0), 2) AS merchandise_sales,
    ROUND(COALESCE(SUM(i.freight_value), 0), 2) AS freight_value,
    ROUND(COALESCE(SUM(p.payment_value), 0), 2) AS payment_value
FROM orders o
LEFT JOIN items_per_order i ON o.order_id = i.order_id
LEFT JOIN payments_per_order p ON o.order_id = p.order_id
GROUP BY order_month
ORDER BY order_month ASC;

-- 12. Payment Method Distribution
-- name: payment_method_distribution
SELECT
    payment_type,
    COUNT(*) AS payment_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    ROUND(SUM(payment_value), 2) AS total_payment_value,
    ROUND(100.0 * SUM(payment_value) / (SELECT SUM(payment_value) FROM order_payments), 2) AS payment_share_pct
FROM order_payments
GROUP BY payment_type
ORDER BY total_payment_value DESC;

-- 13. Cartesian 1:M Join Inflation Check (Naive Join vs Pre-Aggregated CTE)
-- name: cartesian_inflation_check
WITH naive_join AS (
    SELECT
        COUNT(*) AS naive_joined_rows,
        ROUND(SUM(oi.price), 2) AS naive_merchandise_sales,
        ROUND(SUM(op.payment_value), 2) AS naive_payment_value
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    JOIN order_payments op ON o.order_id = op.order_id
),
safe_cte AS (
    SELECT
        (SELECT ROUND(SUM(price), 2) FROM order_items) AS true_merchandise_sales,
        (SELECT ROUND(SUM(payment_value), 2) FROM order_payments) AS true_payment_value
)
SELECT
    n.naive_joined_rows,
    n.naive_merchandise_sales,
    s.true_merchandise_sales,
    ROUND(n.naive_merchandise_sales - s.true_merchandise_sales, 2) AS merchandise_inflation_delta,
    n.naive_payment_value,
    s.true_payment_value,
    ROUND(n.naive_payment_value - s.true_payment_value, 2) AS payment_inflation_delta
FROM naive_join n, safe_cte s;
