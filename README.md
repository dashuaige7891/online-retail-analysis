# Online Retail II 销售经营分析

基于 UCI Online Retail II 真实订单数据的端到端数据分析项目：**数据清洗 → SQLite 建库 → SQL 指标分析 → Matplotlib 可视化 → Excel 汇总 → 经营分析报告**。

项目重点不是“画几张图”，而是把口径、指标、结论和建议串起来，适合作为数据分析实习/校招的项目作品。

## 核心结果

| 指标 | 结果 |
|---|---:|
| 商品销售额（GMV） | £20,051,866.55 |
| 订单数 | 39,516 |
| 有客户 ID 的客户数 | 5,852 |
| 客单价（AOV） | £507.44 |
| 退货金额 | £723,289.02 |
| 退货率 | 3.61% |
| 复购率 | 72.35% |

关键发现：

- 2011 年 1–11 月销售额较 2010 年同期增长 **3.0%**，旺季集中在 9–11 月，2011-11 达到峰值 **£1.45M**。
- 商品高度长尾：**1,024 个 SKU（21.68%）贡献 80% 销售额**，Top10 商品仅占 **8.06%**。
- 英国市场占 **85.66%**，海外市场分散。
- 下单高峰在 **周三 12 点**，周六仅 **30 单**。
- RFM 中 **21.86% 的重要价值客户贡献 68.07% 销售额**；**66.44% 的一般挽留客户仅贡献 23.50%**。
- 首购后 M+1 平均留存 **20.99%**，M+2 **21.94%**，M+3 **21.72%**。
- 2011-01 退货率 **13.65%** 为单笔异常（发票 C541433，£77,183.60），剔除后约 **2.14%**。

## 技术栈

- Python 3.10
- pandas / numpy
- SQLite（SQL 分析）
- Matplotlib（图表）
- openpyxl（Excel 汇总表）

## 目录结构

```text
online-retail-analysis/
├─ scripts/
│  ├─ download_data.sh        # 下载并解压 UCI 数据
│  ├─ inspect_data.py         # 合并两个工作表，输出 CSV
│  ├─ 01_build_db.py          # 清洗、建 SQLite、生成汇总表
│  ├─ 03_charts.py            # 生成 8 张图表
│  ├─ 04_run_sql.py           # 执行 SQL，导出结果 Markdown
│  └─ 05_export_excel.py      # 导出 9 个 sheet 的 Excel 汇总表
├─ sql/
│  └─ analysis.sql            # 12 条分析 SQL
├─ data/
│  ├─ raw/                    # 原始数据（不入库）
│  ├─ processed/              # 小体积汇总 CSV
│  └─ retail.db               # SQLite 数据库（不入库）
├─ docs/
│  └─ images/                 # 8 张报告/README 图表
├─ report/
│  ├─ analysis_report.md      # 完整分析报告
│  ├─ analysis_summary.xlsx   # 9 个 sheet 的 Excel 汇总表
│  └─ sql_results.md          # 12 条 SQL 的执行结果
├─ requirements.txt
├─ .gitignore
└─ README.md
```

## 数据口径

数据源：UCI Machine Learning Repository，Online Retail II。

- 原始 1,067,371 行，时间范围 2009-12-01 至 2011-12-09。
- 删除完全重复 12,133 行，保留 1,055,238 行。
- 销售口径：`is_cancel = 0`、`quantity > 0`、`price > 0`、`is_product = 1`。
- `is_product = 0` 包括邮费、手工调整、坏账、礼品卡、测试商品等非商品行。
- 退货口径：取消发票（Invoice 以 C 开头）或负数量行，单独统计。
- 金额单位：英镑（£）。

> 注意：数据没有成本、利润、订单号以外的履约信息，因此只能分析销售额，不能计算毛利和净利。

## 快速开始

```bash
# 1. 安装依赖
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. 下载数据（约 43 MB）
bash scripts/download_data.sh

# 3. 合并两个工作表，生成 combined CSV
python3 scripts/inspect_data.py

# 4. 清洗并建库（生成 data/retail.db）
python3 scripts/01_build_db.py

# 5. 执行 12 条 SQL，导出 report/sql_results.md
python3 scripts/04_run_sql.py

# 6. 生成 8 张图表
python3 scripts/03_charts.py

# 7. 导出 Excel 汇总表（核心指标、月度、RFM、Cohort 等 9 个 sheet）
python3 scripts/05_export_excel.py
```

Windows 下如果使用 WSL，路径为 `\\wsl$\Ubuntu-22.04\home\<user>\online-retail-analysis`。图表中文字体默认查找 Windows 的 `simhei.ttf`，Linux 可安装 Noto Sans CJK 或修改 `scripts/03_charts.py` 里的 `FONT_PATHS`。

## 图表

| 图表 | 文件 |
|---|---|
| 月度趋势与同比 | `docs/images/01_monthly_revenue.png` |
| 销售额 Top10 商品 | `docs/images/02_top_products.png` |
| 商品帕累托 | `docs/images/03_pareto.png` |
| RFM 分层 | `docs/images/04_rfm_segments.png` |
| Cohort 留存 | `docs/images/05_cohort_retention.png` |
| 星期 × 小时热力图 | `docs/images/06_weekday_hour.png` |
| 国家分布 | `docs/images/07_country.png` |
| 月度退货率 | `docs/images/08_return_rate.png` |

![月度趋势](docs/images/01_monthly_revenue.png)

![RFM 分层](docs/images/04_rfm_segments.png)

## 分析报告

完整报告见 [`report/analysis_report.md`](report/analysis_report.md)，包含数据口径、核心指标、6 条分析结论、5 条业务建议和局限说明。

SQL 结果见 [`report/sql_results.md`](report/sql_results.md)。

## 说明

- 原始数据、SQLite 数据库、原始 Excel/ZIP 不提交到 Git，避免仓库过大；`report/analysis_summary.xlsx` 是分析产物，会提交。
- 图表和 `data/processed/` 下的小体积 CSV 会提交，方便直接查看结果。
- 该项目用于数据分析实习作品展示，结论基于公开数据，不代表真实企业的经营建议。
