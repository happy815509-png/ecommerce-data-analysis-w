-- Olist 第二阶段：经营分析 SQL
-- 数据库：olist_analysis
-- MySQL：8.0+
-- 说明：本脚本只创建分析视图，不修改原始业务表。
-- 建议在 MySQL Workbench 中选中 olist_analysis 后整体执行。

USE olist_analysis;

-- 1. 订单粒度基础宽表：一行一个订单
CREATE OR REPLACE VIEW v2_order_base AS
SELECT
    o.order_id,
    o.customer_id,
    o.order_status,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m') AS purchase_month,
    COALESCE(i.item_count, 0) AS item_count,
    COALESCE(i.goods_amount, 0) AS goods_amount,
    COALESCE(i.freight_amount, 0) AS freight_amount,
    COALESCE(p.payment_amount, 0) AS payment_amount,
    DATEDIFF(o.order_delivered_customer_date, o.order_purchase_timestamp) AS delivery_days,
    CASE
        WHEN o.order_delivered_customer_date IS NULL THEN NULL
        WHEN o.order_delivered_customer_date <= o.order_estimated_delivery_date THEN 1
        ELSE 0
    END AS delivered_on_time,
    CASE
        WHEN o.order_status = 'delivered' THEN 1
        ELSE 0
    END AS is_delivered
FROM olist_orders o
LEFT JOIN (
    SELECT
        order_id,
        COUNT(*) AS item_count,
        SUM(price) AS goods_amount,
        SUM(freight_value) AS freight_amount
    FROM olist_order_items
    GROUP BY order_id
) i
    ON o.order_id = i.order_id
LEFT JOIN (
    SELECT
        order_id,
        SUM(payment_value) AS payment_amount
    FROM olist_order_payments
    GROUP BY order_id
) p
    ON o.order_id = p.order_id;

-- 2. 月度整体经营概况
CREATE OR REPLACE VIEW v2_monthly_overview AS
SELECT
    purchase_month,
    COUNT(*) AS order_count,
    COUNT(DISTINCT customer_id) AS customer_count,
    SUM(goods_amount) AS goods_sales,
    SUM(freight_amount) AS freight_revenue,
    SUM(payment_amount) AS payment_total,
    AVG(payment_amount) AS avg_payment_per_order,
    SUM(item_count) AS item_quantity,
    SUM(CASE WHEN is_delivered = 1 THEN 1 ELSE 0 END) AS delivered_orders,
    ROUND(
        SUM(CASE WHEN is_delivered = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0),
        4
    ) AS delivered_order_share
FROM v2_order_base
GROUP BY purchase_month;

-- 3. 商品品类经营表现
CREATE OR REPLACE VIEW v2_category_performance AS
SELECT
    COALESCE(ct.product_category_name_english, p.product_category_name, 'unknown') AS category_name,
    COUNT(DISTINCT oi.order_id) AS order_count,
    COUNT(*) AS item_count,
    SUM(oi.price) AS goods_sales,
    SUM(oi.freight_value) AS freight_amount,
    AVG(oi.price) AS avg_item_price,
    COUNT(DISTINCT oi.product_id) AS product_count
FROM olist_order_items oi
LEFT JOIN olist_products p
    ON oi.product_id = p.product_id
LEFT JOIN olist_category_translation ct
    ON p.product_category_name = ct.product_category_name
GROUP BY COALESCE(ct.product_category_name_english, p.product_category_name, 'unknown');

-- 4. 用户 RFM：最近购买时间、购买频次、购买金额
-- 观察截止日使用数据中最后购买日期之后一天，避免将未来日期写死。
CREATE OR REPLACE VIEW v2_customer_rfm AS
WITH customer_orders AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.order_purchase_timestamp,
        SUM(oi.price) AS order_goods_amount
    FROM olist_orders o
    LEFT JOIN olist_order_items oi
        ON o.order_id = oi.order_id
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
    GROUP BY o.customer_id, o.order_id, o.order_purchase_timestamp
),
rfm AS (
    SELECT
        customer_id,
        DATEDIFF(
            (SELECT DATE_ADD(MAX(order_purchase_timestamp), INTERVAL 1 DAY)
             FROM customer_orders),
            MAX(order_purchase_timestamp)
        ) AS recency_days,
        COUNT(DISTINCT order_id) AS frequency,
        SUM(order_goods_amount) AS monetary
    FROM customer_orders
    GROUP BY customer_id
)
SELECT
    customer_id,
    recency_days,
    frequency,
    monetary,
    CASE
        WHEN frequency >= 2 AND monetary >=
            (SELECT AVG(monetary) FROM rfm) THEN '高价值复购用户'
        WHEN frequency >= 2 THEN '一般复购用户'
        WHEN monetary >= (SELECT AVG(monetary) FROM rfm) THEN '高消费单次用户'
        ELSE '普通单次用户'
    END AS customer_segment
FROM rfm;

-- 5. 商家经营表现
CREATE OR REPLACE VIEW v2_seller_performance AS
SELECT
    oi.seller_id,
    COUNT(DISTINCT oi.order_id) AS order_count,
    COUNT(*) AS item_count,
    COUNT(DISTINCT oi.product_id) AS product_count,
    SUM(oi.price) AS goods_sales,
    SUM(oi.freight_value) AS freight_amount,
    AVG(oi.price) AS avg_item_price
FROM olist_order_items oi
GROUP BY oi.seller_id;

-- 6. 物流履约表现（只对已送达订单计算实际配送时长）
CREATE OR REPLACE VIEW v2_delivery_performance AS
SELECT
    DATE_FORMAT(order_purchase_timestamp, '%Y-%m') AS purchase_month,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN order_status = 'delivered' THEN 1 ELSE 0 END) AS delivered_orders,
    ROUND(AVG(CASE WHEN order_status = 'delivered' THEN delivery_days END), 2) AS avg_delivery_days,
    ROUND(
        AVG(CASE WHEN order_status = 'delivered' THEN delivered_on_time END),
        4
    ) AS on_time_delivery_rate,
    SUM(CASE WHEN order_status = 'delivered' AND delivered_on_time = 0 THEN 1 ELSE 0 END)
        AS late_delivered_orders
FROM v2_order_base
GROUP BY DATE_FORMAT(order_purchase_timestamp, '%Y-%m');

-- 7. 评价表现：订单评分与配送时长关联（订单级汇总，避免评论重复放大订单）
CREATE OR REPLACE VIEW v2_review_delivery AS
SELECT
    r.order_id,
    AVG(r.review_score) AS review_score,
    ob.delivery_days,
    ob.delivered_on_time,
    ob.goods_amount,
    ob.payment_amount,
    ob.order_status
FROM olist_order_reviews r
JOIN v2_order_base ob
    ON r.order_id = ob.order_id
GROUP BY
    r.order_id, ob.delivery_days, ob.delivered_on_time,
    ob.goods_amount, ob.payment_amount, ob.order_status;

-- 8. 常用核验：执行后检查各分析视图行数
SELECT 'v2_order_base' AS view_name, COUNT(*) AS row_count FROM v2_order_base
UNION ALL
SELECT 'v2_monthly_overview', COUNT(*) FROM v2_monthly_overview
UNION ALL
SELECT 'v2_category_performance', COUNT(*) FROM v2_category_performance
UNION ALL
SELECT 'v2_customer_rfm', COUNT(*) FROM v2_customer_rfm
UNION ALL
SELECT 'v2_seller_performance', COUNT(*) FROM v2_seller_performance
UNION ALL
SELECT 'v2_delivery_performance', COUNT(*) FROM v2_delivery_performance
UNION ALL
SELECT 'v2_review_delivery', COUNT(*) FROM v2_review_delivery;

-- 9. 示例查询：查看月度经营概况
SELECT * FROM v2_monthly_overview ORDER BY purchase_month;

-- 10. 示例查询：销售额排名前 20 的品类
SELECT * FROM v2_category_performance ORDER BY goods_sales DESC LIMIT 20;

-- 11. 示例查询：查看 RFM 用户分层规模
SELECT customer_segment, COUNT(*) AS customer_count,
       ROUND(AVG(monetary), 2) AS avg_goods_amount
FROM v2_customer_rfm
GROUP BY customer_segment
ORDER BY customer_count DESC;

-- 12. 示例查询：商家销售额前 20 名
SELECT * FROM v2_seller_performance ORDER BY goods_sales DESC LIMIT 20;

-- 13. 示例查询：物流月度表现
SELECT * FROM v2_delivery_performance ORDER BY purchase_month;

-- 14. 示例查询：不同评分订单的平均配送时长
SELECT
    review_score,
    COUNT(*) AS order_count,
    ROUND(AVG(delivery_days), 2) AS avg_delivery_days,
    ROUND(AVG(delivered_on_time), 4) AS on_time_rate
FROM v2_review_delivery
GROUP BY review_score
ORDER BY review_score;
