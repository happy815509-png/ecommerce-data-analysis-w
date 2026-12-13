# Python 数据处理与导入

本目录用于存放 Olist 电商数据分析项目中的 Python 程序，主要负责原始 CSV 数据读取、MySQL 数据库连接及批量数据导入。

## 一、项目文件

| 文件名称 | 功能说明 |
|---|---|
| `import_data.py` | Python 数据导入主程序 |
| `requirements.txt` | 项目运行所需的 Python 依赖库 |
| `README.md` | Python 模块使用说明 |

## 二、开发环境

- Python 3.13
- MySQL 8.0
- mysql-connector-python

## 三、数据导入程序

### 1. 功能说明

`import_data.py` 实现以下功能：

1. 导入所需 Python 库。
2. 配置原始 CSV 文件路径及 MySQL 数据库连接信息。
3. 建立 CSV 文件与 MySQL 数据表的映射关系。
4. 检查原始数据文件是否存在。
5. 连接 MySQL 数据库。
6. 检查数据库表字段结构及现有记录数。
7. 使用 `csv.reader()` 读取 CSV 文件。
8. 使用 `executemany()` 分批写入 MySQL。
9. 输出各数据表最终记录数。
10. 完成异常处理并关闭数据库连接。

### 2. 数据表映射

程序支持导入以下 9 张核心业务数据表：

| CSV 文件 | MySQL 数据表 |
|---|---|
| `olist_orders_dataset.csv` | `olist_orders` |
| `olist_order_items_dataset.csv` | `olist_order_items` |
| `olist_order_payments_dataset.csv` | `olist_order_payments` |
| `olist_customers_dataset.csv` | `olist_customers` |
| `olist_products_dataset.csv` | `olist_products` |
| `olist_sellers_dataset.csv` | `olist_sellers` |
| `olist_order_reviews_dataset.csv` | `olist_order_reviews` |
| `product_category_name_translation.csv` | `olist_category_translation` |
| `olist_geolocation_dataset.csv` | `olist_geolocation` |

### 3. 运行前准备

确保已经完成：

- 安装 Python。
- 启动 MySQL 服务。
- 创建数据库 `olist_analysis`。
- 创建与 CSV 文件字段结构对应的 9 张数据表。
- 将原始 CSV 文件放入指定的 `Raw` 文件夹。
- 配置环境变量 `MYSQL_PASSWORD`。

安装项目依赖：

```bash
python -m pip install -r requirements.txt
```

### 4. 配置数据库连接

程序通过环境变量读取 MySQL 密码，避免在公开代码中直接保存数据库密码。

Windows CMD 中配置：

```cmd
set MYSQL_PASSWORD=你的MySQL密码
```

注意：该设置仅对当前 CMD 窗口有效。

同时，需要根据本机实际情况修改 `import_data.py` 中的 `DATA_DIR` 路径。

### 5. 运行程序

在项目根目录下执行：

```bash
python Python/import_data.py
```

程序会依次检查 CSV 文件、连接数据库、检查数据表并输出最终记录数。

### 6. 重复运行保护

程序设置了 `SKIP_NON_EMPTY_TABLES = True`。

当目标数据表已有记录时，默认跳过该表，避免重复导入。

**注意：** 该机制只判断数据表是否为空，不能识别部分导入的数据是否完整。对于空表和部分导入表，需要先检查数据完整性，再决定是否重新导入。

### 7. 导入结果

本项目已完成 9 张核心数据表的导入及记录数核验：

| 数据表 | 记录数 |
|---|---:|
| `olist_orders` | 99,441 |
| `olist_order_items` | 112,650 |
| `olist_order_payments` | 103,886 |
| `olist_customers` | 99,441 |
| `olist_products` | 32,951 |
| `olist_sellers` | 3,095 |
| `olist_order_reviews` | 99,224 |
| `olist_category_translation` | 71 |
| `olist_geolocation` | 1,000,163 |

本次本地程序测试成功识别已有数据，并完成 9 张表的记录数核验，没有重复写入已有数据。

## 四、技术要点

本模块主要涉及以下 Python 数据处理技术：

- CSV 文件读取：`csv.reader()`
- 路径管理：`pathlib.Path`
- 数据库连接：`mysql.connector`
- 批量写入：`cursor.executemany()`
- 函数封装与循环处理
- 异常处理与数据库事务提交
- 环境变量管理

## 五、后续优化方向

- 增加部分导入数据的识别与恢复机制。
- 完善数据字段和数据类型校验。
- 增加导入日志及错误记录。
- 提升大规模 CSV 文件的导入效率。
