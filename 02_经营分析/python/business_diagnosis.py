
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

# ==================== 1. 路径配置 ====================

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
CHART_DIR = OUTPUT_DIR / "charts"

INPUT_FILE = OUTPUT_DIR / "01_monthly_overview.csv"

OUTPUT_DIR.mkdir(exist_ok=True)
CHART_DIR.mkdir(exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial"]
plt.rcParams["axes.unicode_minus"] = False


# ==================== 2. 读取数据 ====================

df = pd.read_csv(INPUT_FILE)
df["order_month"] = pd.to_datetime(df["order_month"])

for col in ["order_count", "goods_sales", "payment_amount"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# 按月份汇总，确保每个月只有一行
df = df.groupby("order_month", as_index=True).agg({
    "order_count": "sum",
    "goods_sales": "sum",
    "payment_amount": "sum"
}).sort_index()

# 补齐自然月份
full_months = pd.date_range(df.index.min(), df.index.max(), freq="MS")
df = df.reindex(full_months)
df.index.name = "order_month"


# ==================== 3. 计算增长率 ====================

df["order_mom_growth"] = df["order_count"].pct_change(fill_method=None) * 100
df["sales_mom_growth"] = df["goods_sales"].pct_change(fill_method=None) * 100

df["order_yoy_growth"] = df["order_count"].pct_change(12, fill_method=None) * 100
df["sales_yoy_growth"] = df["goods_sales"].pct_change(12, fill_method=None) * 100

# 上期为0时不计算增长率
for col, periods in [
    ("order_mom_growth", 1),
    ("sales_mom_growth", 1),
    ("order_yoy_growth", 12),
    ("sales_yoy_growth", 12)
]:
    source_col = "order_count" if "order" in col else "goods_sales"
    df.loc[df[source_col].shift(periods) == 0, col] = float("nan")


# ==================== 4. 计算客单价 ====================

df["AOV"] = df["goods_sales"] / df["order_count"]
df.loc[df["order_count"] == 0, "AOV"] = float("nan")

df["AOV_mom_growth"] = df["AOV"].pct_change(fill_method=None) * 100


# ==================== 5. 确定分析区间 ====================

analysis_df = df.loc["2017-01-01":"2018-08-01"].copy()
mom_df = analysis_df.loc["2017-02-01":"2018-08-01"]
yoy_df = df.loc["2018-01-01":"2018-08-01"]


def safe_mean(series):
    return series.replace([float("inf"), float("-inf")], float("nan")).mean()


# ==================== 6. 销售额增长来源拆解 ====================

decomp = analysis_df[["order_count", "goods_sales", "AOV"]].copy()

decomp["last_order_count"] = decomp["order_count"].shift(1)
decomp["last_AOV"] = decomp["AOV"].shift(1)

# 订单量变化贡献
decomp["order_effect"] = (
    decomp["order_count"] - decomp["last_order_count"]
) * decomp["last_AOV"]

# 客单价变化贡献
decomp["AOV_effect"] = (
    decomp["AOV"] - decomp["last_AOV"]
) * decomp["order_count"]

# 实际销售额变化
decomp["sales_change"] = decomp["goods_sales"].diff()

# 核验两项贡献之和
decomp["check_difference"] = (
    decomp["order_effect"] + decomp["AOV_effect"]
    - decomp["sales_change"]
)

valid = decomp.dropna(subset=[
    "order_effect", "AOV_effect", "sales_change"
])

total_order_effect = valid["order_effect"].sum()
total_aov_effect = valid["AOV_effect"].sum()
total_sales_change = valid["sales_change"].sum()


# ==================== 7. 保存分析结果 ====================

result = df.reset_index()
result["order_month"] = result["order_month"].dt.strftime("%Y-%m")

result.to_csv(
    OUTPUT_DIR / "06_monthly_growth_analysis.csv",
    index=False,
    encoding="utf-8-sig"
)

decomp_result = decomp.reset_index()
decomp_result["order_month"] = decomp_result["order_month"].dt.strftime("%Y-%m")

decomp_result.to_csv(
    OUTPUT_DIR / "07_sales_growth_decomposition.csv",
    index=False,
    encoding="utf-8-sig"
)


# ==================== 8. 输出关键指标 ====================

print("\n========== 月度经营诊断 ==========")

print("\n一、增长指标")
print("订单量平均环比增长率：", round(safe_mean(mom_df["order_mom_growth"]), 2), "%")
print("销售额平均环比增长率：", round(safe_mean(mom_df["sales_mom_growth"]), 2), "%")
print("订单量平均同比增长率：", round(safe_mean(yoy_df["order_yoy_growth"]), 2), "%")
print("销售额平均同比增长率：", round(safe_mean(yoy_df["sales_yoy_growth"]), 2), "%")

print("\n二、客单价指标")
print("平均月度客单价：", round(analysis_df["AOV"].mean(), 2))
print("2017年1月客单价：", round(df.loc["2017-01-01", "AOV"], 2))
print("2018年8月客单价：", round(df.loc["2018-08-01", "AOV"], 2))

aov_change = (
    df.loc["2018-08-01", "AOV"] /
    df.loc["2017-01-01", "AOV"] - 1
) * 100

print("客单价期间变化率：", round(aov_change, 2), "%")

print("\n三、销售额增长来源拆解")
print("订单量变化累计贡献：", round(total_order_effect, 2))
print("客单价变化累计贡献：", round(total_aov_effect, 2))
print("销售额实际累计变化：", round(total_sales_change, 2))

if total_sales_change != 0:
    print("订单量贡献占比：", round(total_order_effect / total_sales_change * 100, 2), "%")
    print("客单价贡献占比：", round(total_aov_effect / total_sales_change * 100, 2), "%")

print("拆解核验误差：", round(valid["check_difference"].abs().max(), 6))


# ==================== 9. 绘制图表 ====================

# 月度客单价趋势
plt.figure(figsize=(12, 6))
plt.plot(analysis_df.index, analysis_df["AOV"], marker="o")
plt.title("月度客单价变化趋势")
plt.xlabel("月份")
plt.ylabel("客单价")
plt.xticks(rotation=45)
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig(CHART_DIR / "09_monthly_aov_trend.png", dpi=300)
plt.close()

# 订单量与客单价标准化趋势
trend = analysis_df[["order_count", "AOV"]].copy()
trend_index = trend / trend.iloc[0] * 100

plt.figure(figsize=(12, 6))
plt.plot(trend_index.index, trend_index["order_count"], marker="o", label="订单量指数")
plt.plot(trend_index.index, trend_index["AOV"], marker="o", label="客单价指数")
plt.title("订单量与客单价变化趋势（2017年1月=100）")
plt.xlabel("月份")
plt.ylabel("指数")
plt.legend()
plt.xticks(rotation=45)
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig(CHART_DIR / "10_order_aov_comparison.png", dpi=300)
plt.close()

print("\n分析完成！")
print("结果文件：06_monthly_growth_analysis.csv")
print("结果文件：07_sales_growth_decomposition.csv")
print("图表已保存至：output/charts")
