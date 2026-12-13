-- Olist 分析视图
-- 数据库：olist_analysis
-- 说明：先按订单汇总商品明细和支付记录，再关联订单表，避免多对多关联导致金额重复。

CREATE OR REPLACE VIEW v_order_item_summary AS
SELECT
    order_id,
    COUNT(*) AS item_count,
    COUNT(DISTINCT product_id) AS product_count,
    COUNT(DISTINCT seller_id) AS seller_count,
    SUM(price) AS goods_amount,
    SUM(freight_value) AS freight_amount,
    SUM(price + freight_value) AS item_total_amount
FROM olist_order_items
GROUP BY order_id;

CREATE OR REPLACE VIEW v_order_payment_summary AS
SELECT
    order_id,
    COUNT(*) AS payment_count,
    SUM(payment_value) AS payment_amount,
    SUM(payment_installments) AS total_installments
FROM olist_order_payments
GROUP BY order_id;

CREATE OR REPLACE VIEW v_order_analysis AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_unique_id,
    c.customer_city,
    c.customer_state,
    c.customer_zip_code_prefix,
    o.order_status,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    i.item_count,
    i.product_count,
    i.seller_count,
    i.goods_amount,
    i.freight_amount,
    i.item_total_amount,
    p.payment_count,
    p.payment_amount,
    p.total_installments
FROM olist_orders o
LEFT JOIN olist_customers c
    ON o.customer_id = c.customer_id
LEFT JOIN v_order_item_summary i
    ON o.order_id = i.order_id
LEFT JOIN v_order_payment_summary p
    ON o.order_id = p.order_id;
