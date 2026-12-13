# Olist 电商平台经营分析

> 项目阶段：数据导入、数据库构建与数据质量检查

本项目基于 Brazilian E-Commerce Public Dataset by Olist，使用 Python 与 MySQL 完成数据导入、关系检查和分析视图构建，为后续经营分析做准备。

## 当前已完成

- 创建 MySQL 数据库 `olist_analysis`
- 导入 9 张核心业务表
- 使用 Python `csv.reader` 读取 CSV，结合 `mysql.connector` 和 `executemany` 分批写入 MySQL
- 检查核心业务表之间的关联完整性
- 建立订单商品汇总、订单支付汇总和订单分析视图
- 核验订单数、商品金额、运费和支付金额

## 技术栈

- Python 3.13
- mysql-connector-python
- MySQL Server 8.0.44
- MySQL Workbench 8.0.44 / MySQL Shell 8.0.44

## 项目目录

```text
olist-ecommerce-analysis/
├── README.md
├── python/
│   └── README.md
├── sql/
│   └── 03_create_analysis_views.sql
└── docs/
    ├── 01_import_process.md
    └── 02_validation_results.md
```

## 数据说明

原始 CSV 数据不随本仓库上传。请使用数据集提供方发布的原始数据，并根据本地环境配置文件路径和数据库连接信息。

## 安全说明

- 不要上传数据库密码、个人账号、密钥或本机绝对路径。
- 不要将原始数据集 CSV 直接提交到公开仓库。
- 数据库连接密码应通过环境变量或本地未跟踪配置文件提供。

## 后续计划

1. 整理并补充完整、可复现的 Python 数据导入脚本。
2. 从 MySQL Workbench 导出建表、数据检查和视图 SQL。
3. 开展经营总览、商品、用户、商家及履约分析。
4. 补充可视化看板与商业分析报告。
