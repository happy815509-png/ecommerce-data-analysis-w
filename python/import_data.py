"""运行前准备：
1. 安装 mysql-connector-python
2. 确认 MySQL 服务已经启动
3. 确认数据库 olist_analysis 已创建
4. 确认 Raw 文件夹中存在 9 个 CSV 文件
5. 配置环境变量 MYSQL_PASSWORD
"""


##第一部分：导入库与基础配置
import csv
import os
from pathlib import Path
import mysql.connector
from mysql.connector import Error
# 原始 CSV 数据文件夹
DATA_DIR = Path(r"C:\Users\宇宙碎片\Desktop\GitHub\Olist_Ecommerce_Analytics\Raw")
# 数据库连接配置：密码已做保护
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": os.getenv("MYSQL_PASSWORD"),
    "database": "olist_analysis"
}
# 每批导入的数据量
BATCH_SIZE = 1000
SKIP_NON_EMPTY_TABLES = True  # 已有数据的表跳过，避免重复导入

##第二部分：数据表配置
# CSV 文件与 MySQL 数据表的对应关系
TABLE_CONFIG = {
    "olist_orders_dataset.csv": "olist_orders",
    "olist_order_items_dataset.csv": "olist_order_items",
    "olist_order_payments_dataset.csv": "olist_order_payments",
    "olist_customers_dataset.csv": "olist_customers",
    "olist_products_dataset.csv": "olist_products",
    "olist_sellers_dataset.csv": "olist_sellers",
    "olist_order_reviews_dataset.csv": "olist_order_reviews",
    "product_category_name_translation.csv": "olist_category_translation",
    "olist_geolocation_dataset.csv": "olist_geolocation"
}

# 第三步：检查 CSV 文件是否存在

def check_csv_files():
    """检查 9 个 CSV 文件是否全部存在。"""
    print("\n========== 第三步：检查 CSV 文件 ==========")
    missing_files = []
    for csv_file in TABLE_CONFIG:
        file_path = DATA_DIR / csv_file
        if file_path.exists():
            print(f"文件存在：{csv_file}")
        else:
            print(f"文件缺失：{csv_file}")
            missing_files.append(csv_file)
    if missing_files:
        raise FileNotFoundError(
            f"以下 CSV 文件不存在：{missing_files}"
        )
    print("CSV 文件检查完成！")


# 第四步：连接 MySQL 数据库

def connect_database():
    """连接 MySQL 数据库。"""
    print("\n========== 第五步：连接 MySQL ==========")
    if not DB_CONFIG["password"]:
        raise ValueError(
            "没有读取到 MYSQL_PASSWORD，请先配置数据库密码环境变量。"
        )
    connection = mysql.connector.connect(**DB_CONFIG)
    if connection.is_connected():
        print("MySQL 数据库连接成功！")
    return connection


# 第五步：检查数据库表结构和数据量

def get_table_info(cursor, table_name):
    """获取数据表字段和当前记录数。"""
    cursor.execute(f"DESCRIBE `{table_name}`")
    columns = [row[0] for row in cursor.fetchall()]
    cursor.execute(f"SELECT COUNT(*) FROM `{table_name}`")
    row_count = cursor.fetchone()[0]
    return columns, row_count


# 第六步：批量读取 CSV 并写入 MySQL

def import_single_table(connection, csv_file, table_name):
    """将一个 CSV 文件批量导入对应的 MySQL 数据表。"""
    print(f"\n开始导入：{csv_file}")
    print(f"目标数据表：{table_name}")
    cursor = connection.cursor()
    try:
        # 6.1 获取数据库表结构和当前记录数
        db_columns, existing_rows = get_table_info(
            cursor, table_name
        )
        print(f"数据库现有记录数：{existing_rows}")

        # 6.2 如果数据表已有数据，则跳过，防止重复导入
        if SKIP_NON_EMPTY_TABLES and existing_rows > 0:
            print("该表已有数据，本次跳过导入。")
            return

        # 6.3 确定 CSV 文件路径
        file_path = DATA_DIR / csv_file

        # 6.4 打开 CSV 文件并读取表头
        with open(
            file_path,
            mode="r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.reader(file)
            csv_columns = next(reader)

            # 6.5 检查 CSV 字段与数据库字段是否一致
            if csv_columns != db_columns:
                raise ValueError(
                    f"{table_name} 字段不一致！\n"
                    f"CSV 字段：{csv_columns}\n"
                    f"数据库字段：{db_columns}"
                )

            # 6.6 自动生成 INSERT SQL
            column_sql = ", ".join(
                f"`{column}`" for column in db_columns
            )

            placeholders = ", ".join(
                ["%s"] * len(db_columns)
            )

            insert_sql = (
                f"INSERT INTO `{table_name}` "
                f"({column_sql}) VALUES ({placeholders})"
            )

            # 6.7 分批读取并写入数据
            batch = []
            imported_rows = 0

            for row in reader:

                # 将空字符串转换为 None，对应数据库 NULL
                row = [
                    None if value == "" else value
                    for value in row
                ]

                batch.append(row)

                # 达到批次大小后执行批量写入
                if len(batch) >= BATCH_SIZE:
                    cursor.executemany(insert_sql, batch)
                    connection.commit()

                    imported_rows += len(batch)

                    print(
                        f"已导入 {imported_rows} 条记录"
                    )

                    batch = []

            # 6.8 写入最后一批不足 1000 条的数据
            if batch:
                cursor.executemany(insert_sql, batch)
                connection.commit()

                imported_rows += len(batch)

            print(
                f"导入完成：{table_name}，"
                f"本次写入 {imported_rows} 条记录。"
            )

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()


# 第七步：依次导入 9 张数据表

def import_all_tables(connection):
    """依次执行 9 张数据表的导入任务。"""
    print("\n========== 第七步：开始批量导入 ==========")
    for csv_file, table_name in TABLE_CONFIG.items():
        import_single_table(
            connection,
            csv_file,
            table_name
        )
    print("\n所有数据表处理完成！")


# 第八步：输出最终数据表记录数

def verify_import_results(connection):
    """检查每张数据表最终的记录数。"""
    print("\n========== 第八步：导入结果核验 ==========")
    cursor = connection.cursor()
    try:
        for table_name in TABLE_CONFIG.values():
            cursor.execute(
                f"SELECT COUNT(*) FROM `{table_name}`"
            )
            row_count = cursor.fetchone()[0]
            print(
                f"{table_name}: {row_count} 条记录"
            )
    finally:
        cursor.close()


# 第九步：主程序——按顺序执行全部任务
def main():
    connection = None
    try:
        print("Olist 电商数据导入程序启动！")
        # 第四步：检查 CSV 文件
        check_csv_files()
        # 第五步：连接数据库
        connection = connect_database()
        # 第六、七、八步：检查并导入数据
        import_all_tables(connection)
        # 第九步：核验数据
        verify_import_results(connection)
        print("\n数据导入程序执行结束！")
    except (Error, Exception) as e:
        print(f"\n程序执行失败：{e}")
    finally:
        # 关闭数据库连接
        if connection is not None and connection.is_connected():
            connection.close()
            print("MySQL 数据库连接已关闭。")
# 程序入口
if __name__ == "__main__":
    main()
