CREATE DATABASE olist_analysis-- 创建 Olist 项目数据库
DEFAULT CHARACTER SET utf8mb4;-- 设置默认字符集支持完整 UTF8 字符包括中文和特殊字符
USE olist_analysis;-- 切换到项目数据库
SELECT DATABASE();-- 查看当前正在使用的数据库

-- 创建订单表
CREATE TABLE IF NOT EXISTS olist_orders (
    -- 订单编号：主键，每笔订单唯一
    order_id VARCHAR(50) NOT NULL,
    -- 客户编号：用于关联客户表
    customer_id VARCHAR(50) NOT NULL,
    -- 订单状态：如 delivered、canceled
    order_status VARCHAR(30),
    -- 下单时间
    order_purchase_timestamp DATETIME,
    -- 付款确认时间
    order_approved_at DATETIME,
    -- 交给物流的时间
    order_delivered_carrier_date DATETIME,
    -- 客户签收时间
    order_delivered_customer_date DATETIME,
    -- 预计送达时间
    order_estimated_delivery_date DATETIME,
    -- 设置订单编号为主键
    PRIMARY KEY (order_id)
);
SHOW TABLES;-- 查看当前数据库中的所有数据表
DESCRIBE olist_orders;-- 查看订单表的字段、数据类型和主键信息
-- ==========================================
-- 检查订单表当前的数据导入情况
-- 统计订单表当前的数据行数
SELECT COUNT(*) AS total_orders
FROM olist_orders;
-- ==========================================
-- 模块：订单原始数据暂存表
-- 作用：接收 CSV 原始数据，避免日期空值导致导入失败
-- 指定项目数据库
USE olist_analysis;
-- 创建订单暂存表
CREATE TABLE IF NOT EXISTS stg_orders (
    order_id VARCHAR(50),  -- 订单编号
    customer_id VARCHAR(50), -- 客户编号
    order_status VARCHAR(30),    -- 订单状态
    order_purchase_timestamp VARCHAR(50),    -- 下单时间（暂时按文本存储）
    order_approved_at VARCHAR(50),  -- 付款确认时间
    order_delivered_carrier_date VARCHAR(50),   -- 交给物流的时间
    order_delivered_customer_date VARCHAR(50),  -- 客户签收时间
    order_estimated_delivery_date VARCHAR(50) -- 预计送达时间
);
DESCRIBE stg_orders;-- 查看暂存表结构
TRUNCATE TABLE olist_orders;    -- 清空订单表中的全部数据，保留表结构
SELECT COUNT(*) AS total_orders FROM olist_orders; -- 检查清空后的数据行数

SELECT * FROM olist_analysis.stg_orders;
SELECT COUNT(*) AS imported_rows FROM stg_orders;
USE olist_analysis; -- 切换到项目数据库
TRUNCATE TABLE stg_orders; -- 清空暂存表，保留表结构
SHOW VARIABLES LIKE 'local_infile'; -- 检查本地文件批量导入开关
SET GLOBAL local_infile = 1; -- 开启本地文件批量导入功能
SHOW VARIABLES LIKE 'local_infile'; -- 检查当前连接看到的本地文件导入开关
-- 批量导入数据
USE olist_analysis; -- 切换到项目数据库
LOAD DATA LOCAL INFILE 'C:\Users\宇宙碎片\Desktop\GitHub\Olist_Ecommerce_Analytics\Raw\olist_orders_dataset.csv'
INTO TABLE stg_orders
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 ROWS
(
    order_id,
    customer_id,
    order_status,
    order_purchase_timestamp,
    order_approved_at,
    order_delivered_carrier_date,
    order_delivered_customer_date,
    order_estimated_delivery_date
); -- 批量导入订单CSV到暂存表
SELECT COUNT(*) AS total_rows FROM stg_orders; -- 确认暂存表当前行数
USE olist_analysis; -- 切换到项目数据库
CREATE TABLE IF NOT EXISTS stg_order_items (
    order_id VARCHAR(50),
    order_item_id INT,
    product_id VARCHAR(50),
    seller_id VARCHAR(50),
    shipping_limit_date VARCHAR(50),
    price DECIMAL(12,2),
    freight_value DECIMAL(12,2)
);

-- 创建订单商品汇总视图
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

-- 创建订单支付汇总视图
CREATE OR REPLACE VIEW v_order_payment_summary AS
SELECT
    order_id,
    COUNT(*) AS payment_count,
    SUM(payment_value) AS payment_amount,
    SUM(payment_installments) AS total_installments
FROM olist_order_payments
GROUP BY order_id;

-- 创建订单综合分析视图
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
    
-- 检查视图是否正确
SELECT
    COUNT(*) AS total_orders,
    COUNT(DISTINCT order_id) AS unique_orders,
    SUM(goods_amount) AS total_goods_amount,
    SUM(freight_amount) AS total_freight_amount,
    SUM(payment_amount) AS total_payment_amount
FROM v_order_analysis;
