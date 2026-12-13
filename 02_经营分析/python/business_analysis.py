
import os
from pathlib import Path

import mysql.connector
import pandas as pd
import matplotlib.pyplot as plt


# ==================== 1. 基础配置 ====================

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": os.getenv("MYSQL_PASSWORD"),
    "database": "olist_analysis"
}

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
CHART_DIR = OUTPUT_DIR / "charts"

OUTPUT_DIR.mkdir(exist_ok=True)
CHART_DIR.mkdir(exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial"]
plt.rcParams["axes.unicode_minus"] = False


# ==================== 2. 数据库连接 ====================

def connect_database():
    if not DB_CONFIG["password"]:
        raise ValueError("未读取到 MYSQL_PASSWORD 环境变量，请先设置数据库密码。")

    connection = mysql.connector.connect(**DB_CONFIG)
    print("数据库连接成功！")
    return connection


def read_sql(connection, query):
    return pd.read_sql(query, connection)


# ==================== 3. 月度经营分析 ====================

def analyze_monthly(connection):
    query = """
    SELECT
        DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m') AS order_month,
        COUNT(DISTINCT o.order_id) AS order_count,
        COALESCE(i.goods_sales, 0) AS goods_sales,
        COALESCE(p.payment_amount, 0) AS payment_amount
    FROM olist_orders o
    LEFT JOIN (
        SELECT
            order_id,
            SUM(price) AS goods_sales
        FROM olist_order_items
        GROUP BY order_id
    ) i ON o.order_id = i.order_id
    LEFT JOIN (
        SELECT
            order_id,
            SUM(payment_value) AS payment_amount
        FROM olist_order_payments
        GROUP BY order_id
    ) p ON o.order_id = p.order_id
    GROUP BY
        DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m'),
        i.goods_sales,
        p.payment_amount
    ORDER BY order_month;
    """

    df = read_sql(connection, query)

    df.to_csv(
        OUTPUT_DIR / "01_monthly_overview.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n月度经营概况：")
    print(df.to_string(index=False))

    print("\n整体经营摘要：")
    print("分析月份数：", len(df))
    print("月度订单量合计：", f"{df['order_count'].sum():,}")
    print("商品销售额合计：", f"{df['goods_sales'].sum():,.2f}")
    print("支付金额合计：", f"{df['payment_amount'].sum():,.2f}")

    plt.figure(figsize=(12, 6))
    plt.plot(df["order_month"], df["order_count"], marker="o")
    plt.title("月度订单量变化")
    plt.xlabel("月份")
    plt.ylabel("订单数量")
    plt.xticks(rotation=60)
    plt.tight_layout()
    plt.savefig(CHART_DIR / "01_monthly_orders.png", dpi=300)
    plt.close()

    return df


# ==================== 4. 商品品类分析 ====================


def analyze_category(connection):
    query = """
    SELECT
        COALESCE(t.product_category_name_english, 'unknown') AS category_name,
        SUM(i.price) AS goods_sales,
        COUNT(DISTINCT i.order_id) AS order_count,
        COUNT(*) AS item_count
    FROM olist_order_items i
    JOIN olist_products p
        ON i.product_id = p.product_id
    LEFT JOIN olist_category_translation t
        ON p.product_category_name = t.product_category_name
    GROUP BY
        COALESCE(t.product_category_name_english, 'unknown')
    ORDER BY goods_sales DESC;
    """

    df = read_sql(connection, query)

    df.to_csv(
        OUTPUT_DIR / "02_category_analysis.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n商品销售额 TOP5 品类：")
    print(df.head(5).to_string(index=False))

    top10 = df.head(10).sort_values("goods_sales")

    plt.figure(figsize=(10, 6))
    plt.barh(top10["category_name"], top10["goods_sales"])
    plt.title("商品销售额 TOP10 品类")
    plt.xlabel("商品销售额")
    plt.tight_layout()
    plt.savefig(CHART_DIR / "02_category_top10.png", dpi=300)
    plt.close()

    return df



# ==================== 5. 用户 RFM 分析 ====================

def analyze_customer_rfm(connection):
    query = """
    SELECT
        c.customer_unique_id,
        MAX(o.order_purchase_timestamp) AS last_purchase_time,
        COUNT(DISTINCT o.order_id) AS frequency,
        SUM(COALESCE(p.payment_amount, 0)) AS monetary
    FROM olist_customers c
    JOIN olist_orders o
        ON c.customer_id = o.customer_id
    LEFT JOIN (
        SELECT
            order_id,
            SUM(payment_value) AS payment_amount
        FROM olist_order_payments
        GROUP BY order_id
    ) p ON o.order_id = p.order_id
    GROUP BY c.customer_unique_id;
    """

    df = read_sql(connection, query)

    # 计算最近购买时间间隔
    latest_date = pd.to_datetime(df["last_purchase_time"]).max()
    df["recency"] = (
        latest_date + pd.Timedelta(days=1)
        - pd.to_datetime(df["last_purchase_time"])
    ).dt.days

    # 按消费金额中位数区分高消费与普通消费
    median_monetary = df["monetary"].median()

    conditions = [
        (df["frequency"] == 1) & (df["monetary"] >= median_monetary),
        (df["frequency"] == 1) & (df["monetary"] < median_monetary),
        (df["frequency"] > 1) & (df["monetary"] >= median_monetary),
        (df["frequency"] > 1) & (df["monetary"] < median_monetary)
    ]

    segments = [
        "高消费单次用户",
        "普通单次用户",
        "高价值复购用户",
        "普通复购用户"
    ]

    df["customer_segment"] = pd.Series(
        pd.NA, index=df.index, dtype="object"
    )

    for condition, segment in zip(conditions, segments):
        df.loc[condition, "customer_segment"] = segment

    df.to_csv(
        OUTPUT_DIR / "03_customer_rfm.csv",
        index=False,
        encoding="utf-8-sig"
    )

    segment_counts = df["customer_segment"].value_counts()

    print("\n用户分层人数：")
    print(segment_counts.to_string())

    total_customers = len(df)
    repeat_customers = (df["frequency"] > 1).sum()
    single_customers = (df["frequency"] == 1).sum()
    repeat_rate = repeat_customers / total_customers

    print("\n用户复购核验：")
    print("真实用户总数：", total_customers)
    print("单次购买用户：", single_customers)
    print("复购用户：", repeat_customers)
    print("复购率：", f"{repeat_rate:.2%}")

    plt.figure(figsize=(9, 6))
    segment_counts.plot(kind="bar")
    plt.title("用户分层人数")
    plt.xlabel("用户类型")
    plt.ylabel("用户数量")
    plt.xticks(rotation=20)
    plt.tight_layout()
    plt.savefig(CHART_DIR / "03_customer_segments.png", dpi=300)
    plt.close()

    return df


# ==================== 6. 商家经营分析 ====================

def analyze_seller(connection):
    query = """
    SELECT
        seller_id,
        SUM(price) AS goods_sales,
        COUNT(DISTINCT order_id) AS order_count,
        COUNT(*) AS item_count
    FROM olist_order_items
    GROUP BY seller_id
    ORDER BY goods_sales DESC;
    """

    df = read_sql(connection, query)

    df.to_csv(
        OUTPUT_DIR / "04_seller_analysis.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n商家数量：", len(df))
    print("\n销售额 TOP5 商家：")
    print(df.head(5).to_string(index=False))

    top10 = df.head(10).sort_values("goods_sales")

    plt.figure(figsize=(10, 6))
    plt.barh(
        top10["seller_id"].astype(str),
        top10["goods_sales"]
    )
    plt.title("商家销售额 TOP10")
    plt.xlabel("商品销售额")
    plt.tight_layout()
    plt.savefig(CHART_DIR / "04_seller_top10.png", dpi=300)
    plt.close()

    return df


# ==================== 7. 物流履约分析 ====================

def analyze_delivery(connection):
    query = """
    SELECT
        DATE_FORMAT(order_purchase_timestamp, '%Y-%m') AS order_month,

        COUNT(*) AS delivered_orders,

        SUM(
            CASE
                WHEN order_delivered_customer_date IS NOT NULL
                 AND order_estimated_delivery_date IS NOT NULL
                THEN 1 ELSE 0
            END
        ) AS valid_date_orders,

        SUM(
            CASE
                WHEN order_delivered_customer_date IS NULL
                   OR order_estimated_delivery_date IS NULL
                THEN 1 ELSE 0
            END
        ) AS missing_date_orders,

        SUM(
            CASE
                WHEN order_delivered_customer_date IS NOT NULL
                 AND order_estimated_delivery_date IS NOT NULL
                 AND order_delivered_customer_date > order_estimated_delivery_date
                THEN 1 ELSE 0
            END
        ) AS late_orders,

        AVG(
            CASE
                WHEN order_delivered_customer_date IS NOT NULL
                THEN DATEDIFF(
                    order_delivered_customer_date,
                    order_purchase_timestamp
                )
            END
        ) AS avg_delivery_days

    FROM olist_orders
    WHERE order_status = 'delivered'
    GROUP BY DATE_FORMAT(order_purchase_timestamp, '%Y-%m')
    ORDER BY order_month;
    """

    df = read_sql(connection, query)

    df.to_csv(
        OUTPUT_DIR / "05_delivery_analysis.csv",
        index=False,
        encoding="utf-8-sig"
    )

    delivered_total = df["delivered_orders"].sum()
    valid_total = df["valid_date_orders"].sum()
    missing_total = df["missing_date_orders"].sum()
    late_total = df["late_orders"].sum()

    late_rate = late_total / valid_total if valid_total else 0

    print("\n物流履约汇总：")
    print("已送达订单：", f"{delivered_total:,}")
    print("有效配送日期订单：", f"{valid_total:,}")
    print("缺少日期订单：", f"{missing_total:,}")
    print("延迟订单：", f"{late_total:,}")
    print("有效日期订单延迟率：", f"{late_rate:.2%}")

    print(
        "平均配送天数：",
        round(df["avg_delivery_days"].mean(), 2)
    )

    plt.figure(figsize=(12, 6))
    plt.plot(
        df["order_month"],
        df["late_orders"],
        marker="o"
    )
    plt.title("月度延迟送达订单量")
    plt.xlabel("月份")
    plt.ylabel("延迟订单数量")
    plt.xticks(rotation=60)
    plt.tight_layout()
    plt.savefig(CHART_DIR / "05_delivery_late_orders.png", dpi=300)
    plt.close()

    return df


# ==================== 8. 主程序 ====================

def main():
    connection = None

    try:
        print("\n========== 开始经营分析 ==========")

        connection = connect_database()

        monthly_df = analyze_monthly(connection)
        category_df = analyze_category(connection)
        customer_df = analyze_customer_rfm(connection)
        seller_df = analyze_seller(connection)
        delivery_df = analyze_delivery(connection)

        print("\n========== 全部分析完成 ==========")
        print("分析结果保存位置：", OUTPUT_DIR)
        print("图表保存位置：", CHART_DIR)

    except Exception as e:
        print("\n程序运行出错：", e)

    finally:
        if connection is not None and connection.is_connected():
            connection.close()
            print("数据库连接已关闭。")


if __name__ == "__main__":
    main()
