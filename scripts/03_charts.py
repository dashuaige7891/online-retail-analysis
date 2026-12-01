"""Generate charts for the Online Retail II analysis report."""

import os
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data/retail.db")
OUT = os.path.join(BASE, "docs/images")
os.makedirs(OUT, exist_ok=True)

if not os.path.exists(DB):
    raise SystemExit(
        f"未找到数据库：{DB}\n"
        "请先运行 scripts/01_build_db.py 生成数据库。"
    )

FONT_PATHS = [
    "/mnt/c/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simhei.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]
for font_path in FONT_PATHS:
    if os.path.exists(font_path):
        font_manager.fontManager.addfont(font_path)
        break
else:
    print("warning: no Chinese font found, chart labels may show boxes")

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "Noto Sans CJK SC", "DejaVu Sans"]
plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.facecolor"] = "white"
plt.rcParams["axes.edgecolor"] = "#D9D9D9"
plt.rcParams["axes.linewidth"] = 0.8

BLUE = "#2F5597"
ORANGE = "#ED7D31"
GRAY = "#A5A5A5"
LIGHT = "#D9E2F3"

conn = sqlite3.connect(DB)


def q(sql):
    return pd.read_sql_query(sql, conn)


money = FuncFormatter(lambda x, _: f"{x/10000:.0f}万")


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("saved", path)


# 1. Monthly trend + YoY comparison
monthly = q("SELECT * FROM monthly_revenue ORDER BY month")
m = monthly[monthly["month"] < "2011-12"].copy()
m["dt"] = pd.to_datetime(m["month"])

fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1.45, 1]})
ax = axes[0]
ax.plot(m["dt"], m["revenue"], color=BLUE, linewidth=2.2, marker="o", markersize=3)
ax.fill_between(m["dt"], m["revenue"], color=LIGHT, alpha=0.6)
ax.set_title("月度销售额趋势（万英镑，2009-12 至 2011-11）", fontsize=13, fontweight="bold", color="#1F3864")
ax.yaxis.set_major_formatter(money)
ax.grid(axis="y", alpha=0.3, linestyle="--")
ax.tick_params(axis="x", rotation=45, labelsize=8)
for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)
peak = m.loc[m["revenue"].idxmax()]
ax.annotate(f"峰值 {peak['month']}\n{peak['revenue']/10000:.0f}万",
            xy=(peak["dt"], peak["revenue"]), xytext=(-120, -45), textcoords="offset points",
            fontsize=9, color=ORANGE, arrowprops=dict(arrowstyle="->", color=ORANGE, lw=0.8))

ax2 = axes[1]
m["year"] = m["dt"].dt.year
m["mon"] = m["dt"].dt.month
pivot = m.pivot_table(index="mon", columns="year", values="revenue", aggfunc="sum")
for year, color in [(2010, GRAY), (2011, BLUE)]:
    if year in pivot.columns:
        ax2.plot(pivot.index, pivot[year], marker="o", markersize=4, linewidth=2, color=color, label=str(year))
ax2.set_title("2010 vs 2011 月度对比（1–11 月）", fontsize=13, fontweight="bold", color="#1F3864")
ax2.set_xticks(range(1, 12))
ax2.yaxis.set_major_formatter(money)
ax2.grid(axis="y", alpha=0.3, linestyle="--")
ax2.legend(frameon=False, fontsize=9)
for spine in ["top", "right"]:
    ax2.spines[spine].set_visible(False)
save(fig, "01_monthly_revenue.png")

# 2. Top products
prod = q("""
SELECT stock_code, description, revenue
FROM product_revenue
ORDER BY revenue DESC LIMIT 10
""")
prod["label"] = prod["stock_code"] + " " + prod["description"].str[:26]
fig, ax = plt.subplots(figsize=(9.5, 5))
bars = ax.barh(prod["label"][::-1], prod["revenue"][::-1], color=BLUE)
ax.set_title("销售额 Top10 商品（万英镑）", fontsize=13, fontweight="bold", color="#1F3864")
ax.xaxis.set_major_formatter(money)
ax.grid(axis="x", alpha=0.3, linestyle="--")
for bar, val in zip(bars, prod["revenue"][::-1]):
    ax.text(val + 3000, bar.get_y() + bar.get_height() / 2, f"{val/10000:.1f}万",
            va="center", fontsize=8, color="#444444")
for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)
save(fig, "02_top_products.png")

# 3. Pareto
p = q("""
SELECT stock_code, revenue FROM product_revenue ORDER BY revenue DESC
""")
p["cum"] = p["revenue"].cumsum() / p["revenue"].sum() * 100
p["rank_pct"] = (p.index + 1) / len(p) * 100
skus_80 = int((p["cum"] < 80).sum() + 1)
fig, ax = plt.subplots(figsize=(8.5, 4.8))
ax.plot(p["rank_pct"], p["cum"], color=BLUE, linewidth=2.2)
ax.axhline(80, color=ORANGE, linestyle="--", linewidth=1)
ax.axvline(skus_80 / len(p) * 100, color=ORANGE, linestyle="--", linewidth=1)
ax.scatter([skus_80 / len(p) * 100], [80], color=ORANGE, zorder=5)
ax.annotate(f"{skus_80} 个 SKU（{skus_80/len(p)*100:.1f}%）\n贡献 80% 销售额",
            xy=(skus_80 / len(p) * 100, 80), xytext=(30, -35), textcoords="offset points",
            fontsize=9, color=ORANGE)
ax.set_title("商品销售额帕累托曲线", fontsize=13, fontweight="bold", color="#1F3864")
ax.set_xlabel("SKU 累计占比（按销售额降序）")
ax.set_ylabel("销售额累计占比")
ax.set_xlim(0, 100)
ax.set_ylim(0, 101)
ax.grid(alpha=0.3, linestyle="--")
for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)
save(fig, "03_pareto.png")

# 4. RFM segments
seg = q("SELECT * FROM rfm_segments ORDER BY customers DESC")
fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"wspace": 0.55})
ax = axes[0]
ax.barh(seg["segment"][::-1], seg["customers"][::-1], color=BLUE)
ax.set_title("RFM 各层级客户数", fontsize=13, fontweight="bold", color="#1F3864")
for i, v in enumerate(seg["customers"][::-1]):
    ax.text(v + 40, i, f"{v:,}", va="center", fontsize=8, color="#444444")
ax.grid(axis="x", alpha=0.3, linestyle="--")
for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)

ax = axes[1]
ax.barh(seg["segment"][::-1], seg["revenue_share"][::-1], color=ORANGE)
ax.set_title("RFM 各层级销售额贡献", fontsize=13, fontweight="bold", color="#1F3864")
ax.tick_params(axis="y", left=False, labelleft=False)
for i, v in enumerate(seg["revenue_share"][::-1]):
    ax.text(v + 0.8, i, f"{v:.1f}%", va="center", fontsize=8, color="#444444")
ax.grid(axis="x", alpha=0.3, linestyle="--")
for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)
save(fig, "04_rfm_segments.png")

# 5. Cohort retention heatmap
cohort = q("""
SELECT cohort_month, month_index, retention
FROM cohort_retention
WHERE month_index <= 12 AND cohort_month < '2011-12'
""")
pivot = cohort.pivot(index="cohort_month", columns="month_index", values="retention")
pivot = pivot.sort_index()
fig, ax = plt.subplots(figsize=(11, 6.2))
im = ax.imshow(pivot.values, aspect="auto", cmap="Blues", vmin=0, vmax=60)
ax.set_xticks(range(len(pivot.columns)))
ax.set_xticklabels([f"M+{c}" for c in pivot.columns], fontsize=8)
ax.set_yticks(range(len(pivot.index)))
ax.set_yticklabels(pivot.index, fontsize=7)
ax.set_title("月度复购留存率（首购月 cohort）", fontsize=13, fontweight="bold", color="#1F3864")
for i in range(pivot.shape[0]):
    for j in range(pivot.shape[1]):
        val = pivot.values[i, j]
        if not np.isnan(val) and j <= 3:
            ax.text(j, i, f"{val:.0f}", ha="center", va="center", fontsize=6.5,
                    color="white" if val > 35 else "#333333")
cbar = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
cbar.set_label("留存率 %")
save(fig, "05_cohort_retention.png")

# 6. Weekday x hour heatmap
wh = q("""
SELECT CAST(strftime('%w', invoice_date) AS INTEGER) dow,
       CAST(strftime('%H', invoice_date) AS INTEGER) hour,
       ROUND(SUM(revenue),2) revenue
FROM retail
WHERE is_cancel=0 AND quantity>0 AND price>0 AND is_product=1
GROUP BY dow, hour
""")
matrix = wh.pivot(index="dow", columns="hour", values="revenue").reindex([1, 2, 3, 4, 5, 6, 0]).fillna(0)
matrix = matrix.loc[:, 6:20]
fig, ax = plt.subplots(figsize=(10.5, 3.8))
im = ax.imshow(matrix.values, aspect="auto", cmap="Oranges")
ax.set_yticks(range(7))
ax.set_yticklabels(["周一", "周二", "周三", "周四", "周五", "周六", "周日"], fontsize=9)
ax.set_xticks(range(15))
ax.set_xticklabels([f"{h}" for h in range(6, 21)], fontsize=8)
ax.set_xlabel("小时")
ax.set_title("星期 × 小时销售额热力图（6–20 时）", fontsize=13, fontweight="bold", color="#1F3864")
fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02).set_label("销售额（万英镑）")
save(fig, "06_weekday_hour.png")

# 7. Country revenue
country = q("""
SELECT country, revenue, revenue_share FROM country_revenue ORDER BY revenue DESC LIMIT 8
""")
other = 100 - country["revenue_share"].sum()
labels = list(country["country"]) + (["其他"] if other > 0.1 else [])
vals = list(country["revenue"]) + ([0] if other > 0.1 else [])
shares = list(country["revenue_share"]) + ([other] if other > 0.1 else [])
fig, ax = plt.subplots(figsize=(9, 4.6))
bars = ax.barh(labels[::-1], shares[::-1], color=[GRAY] * len(labels))
bars[-1].set_color(BLUE)
ax.set_title("销售额国家/地区分布（Top8）", fontsize=13, fontweight="bold", color="#1F3864")
for i, v in enumerate(shares[::-1]):
    ax.text(v + 0.8, i, f"{v:.1f}%", va="center", fontsize=8, color="#444444")
ax.set_xlabel("销售额占比 %")
ax.grid(axis="x", alpha=0.3, linestyle="--")
for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)
save(fig, "07_country.png")

# 8. Monthly return rate
ret = q("""
SELECT strftime('%Y-%m', invoice_date) month,
       ROUND(SUM(CASE WHEN is_return=1 THEN -revenue ELSE 0 END),2) return_amount,
       ROUND(SUM(CASE WHEN is_cancel=0 AND quantity>0 AND price>0 THEN revenue ELSE 0 END),2) sales_amount
FROM retail
WHERE is_product=1
GROUP BY month ORDER BY month
""")
ret = ret[(ret["month"] >= "2010-01") & (ret["month"] < "2011-12")].copy()
ret["rate"] = ret["return_amount"] / ret["sales_amount"] * 100
ret["dt"] = pd.to_datetime(ret["month"])
fig, ax = plt.subplots(figsize=(9.5, 3.8))
ax.plot(ret["dt"], ret["rate"], color=ORANGE, linewidth=2, marker="o", markersize=3)
ax.axhline(ret["rate"].mean(), color=GRAY, linestyle="--", linewidth=1)
ax.text(ret["dt"].iloc[1], ret["rate"].mean() + 0.3, f"月度均值 {ret['rate'].mean():.2f}%", fontsize=8, color="#666666")
ax.set_title("月度退货率（退货金额 / 销售额）", fontsize=13, fontweight="bold", color="#1F3864")
ax.set_ylabel("%")
ax.grid(axis="y", alpha=0.3, linestyle="--")
ax.tick_params(axis="x", rotation=45, labelsize=8)
for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)
save(fig, "08_return_rate.png")

conn.close()
print("done")
