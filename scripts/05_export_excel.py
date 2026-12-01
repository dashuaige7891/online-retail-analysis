"""Export the key analysis tables to a formatted Excel workbook."""

from pathlib import Path
import sqlite3

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "data" / "retail.db"
OUT = BASE / "report" / "analysis_summary.xlsx"

if not DB.exists():
    raise SystemExit(
        f"未找到数据库：{DB}\n"
        "请先运行 scripts/01_build_db.py 生成数据库。"
    )

FONT = "微软雅黑"
NAVY = "1F3864"
BLUE = "2E86AB"
LIGHT = "EAF1F8"
GREY = "666666"

TITLE_FONT = Font(name=FONT, size=15, bold=True, color=NAVY)
SUB_FONT = Font(name=FONT, size=9, color=GREY)
HEADER_FONT = Font(name=FONT, size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name=FONT, size=10, color="222222")
BOLD_FONT = Font(name=FONT, size=10, bold=True, color=NAVY)
HEADER_FILL = PatternFill("solid", fgColor=NAVY)
ALT_FILL = PatternFill("solid", fgColor=LIGHT)
THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def query(sql: str) -> pd.DataFrame:
    with sqlite3.connect(DB) as conn:
        return pd.read_sql_query(sql, conn)


def style_sheet(ws, ncols: int, title: str, subtitle: str, nrows: int):
    ws.sheet_view.showGridLines = False
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    cell = ws.cell(1, 1, title)
    cell.font = TITLE_FONT
    cell.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 26
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    cell = ws.cell(2, 1, subtitle)
    cell.font = SUB_FONT
    cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[2].height = 28
    ws.freeze_panes = "A4"


def write_table(ws, df: pd.DataFrame, formats=None, widths=None, start_row=3):
    formats = formats or {}
    for j, col in enumerate(df.columns, 1):
        c = ws.cell(start_row, j, str(col))
        c.font = HEADER_FONT
        c.fill = HEADER_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
    ws.row_dimensions[start_row].height = 24
    for i, row in enumerate(df.itertuples(index=False), start_row + 1):
        for j, value in enumerate(row, 1):
            if pd.isna(value):
                value = None
            c = ws.cell(i, j, value)
            c.font = BODY_FONT
            c.border = BORDER
            c.alignment = Alignment(vertical="center", wrap_text=(j == 1 and isinstance(value, str) and len(value) > 24))
            if (i - start_row) % 2 == 0:
                c.fill = ALT_FILL
            if j - 1 in formats:
                c.number_format = formats[j - 1]
    last_row = start_row + len(df)
    ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(df.columns))}{last_row}"
    for j, col in enumerate(df.columns, 1):
        if widths and j - 1 < len(widths):
            width = widths[j - 1]
        else:
            sample = [len(str(col))] + [len(str(v)) for v in df.iloc[:, j - 1].head(50) if not pd.isna(v)]
            width = min(max(sample) * 1.6 + 3, 42)
        ws.column_dimensions[get_column_letter(j)].width = width


def add_table_sheet(wb, name, title, subtitle, df, formats=None, widths=None):
    ws = wb.create_sheet(name)
    style_sheet(ws, len(df.columns), title, subtitle, len(df))
    write_table(ws, df, formats, widths)
    return ws


def add_kpi_sheet(wb, rows):
    ws = wb.create_sheet("核心指标")
    style_sheet(ws, 3, "核心经营指标", "口径：仅商品销售，排除取消单、负数量、零价格、邮费/手工调整等非商品行。", len(rows))
    headers = ["指标", "数值", "说明"]
    for j, h in enumerate(headers, 1):
        c = ws.cell(3, j, h)
        c.font = HEADER_FONT
        c.fill = HEADER_FILL
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = BORDER
    ws.row_dimensions[3].height = 24
    for i, (label, value, fmt, note) in enumerate(rows, 4):
        ws.cell(i, 1, label).font = BOLD_FONT
        c = ws.cell(i, 2, value)
        c.font = BODY_FONT
        c.alignment = Alignment(horizontal="right", vertical="center")
        if fmt:
            c.number_format = fmt
        ws.cell(i, 3, note).font = BODY_FONT
        for j in range(1, 4):
            ws.cell(i, j).border = BORDER
            if (i - 4) % 2 == 0:
                ws.cell(i, j).fill = ALT_FILL
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["C"].width = 62
    for i in range(4, 4 + len(rows)):
        ws.cell(i, 3).alignment = Alignment(vertical="center", wrap_text=True)


def main():
    core = query("""
        SELECT ROUND(SUM(revenue), 2) AS gmv,
               COUNT(DISTINCT invoice) AS orders,
               COUNT(DISTINCT customer_id) AS customers,
               ROUND(SUM(revenue) / COUNT(DISTINCT invoice), 2) AS aov,
               COUNT(*) AS sales_rows
        FROM retail
        WHERE is_cancel = 0 AND quantity > 0 AND price > 0 AND is_product = 1
    """).iloc[0]
    returns = query("""
        SELECT ROUND(SUM(-revenue), 2) AS return_amount
        FROM retail
        WHERE is_return = 1 AND is_product = 1
    """).iloc[0]
    repeat = query("""
        SELECT COUNT(*) AS customers,
               SUM(CASE WHEN frequency >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
               ROUND(SUM(CASE WHEN frequency >= 2 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS repeat_rate
        FROM rfm
    """).iloc[0]
    pareto = query("""
        WITH sku AS (
            SELECT stock_code, SUM(revenue) AS revenue
            FROM retail
            WHERE is_cancel = 0 AND quantity > 0 AND price > 0 AND is_product = 1
            GROUP BY stock_code
        ), ranked AS (
            SELECT stock_code, revenue,
                   SUM(revenue) OVER (ORDER BY revenue DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_revenue,
                   SUM(revenue) OVER () AS total_revenue,
                   ROW_NUMBER() OVER (ORDER BY revenue DESC) AS rn
            FROM sku
        )
        SELECT COUNT(*) AS sku_count,
               MIN(CASE WHEN cum_revenue >= total_revenue * 0.8 THEN rn END) AS skus_for_80pct
        FROM ranked
    """).iloc[0]
    uk = query("""
        SELECT ROUND(SUM(revenue) * 100.0 / (SELECT SUM(revenue) FROM retail
            WHERE is_cancel = 0 AND quantity > 0 AND price > 0 AND is_product = 1), 2) AS share
        FROM retail
        WHERE is_cancel = 0 AND quantity > 0 AND price > 0 AND is_product = 1
          AND country = 'United Kingdom'
    """).iloc[0]
    date_range = query("SELECT MIN(invoice_date) AS start, MAX(invoice_date) AS end FROM retail").iloc[0]

    wb = Workbook()
    wb.remove(wb.active)
    add_kpi_sheet(wb, [
        ("GMV", float(core.gmv), '£#,##0.00', "有效商品销售额，不含运费/手工调整/坏账"),
        ("订单数", int(core.orders), '#,##0', "按 invoice 去重"),
        ("客户数", int(core.customers), '#,##0', "有 Customer ID 的购买客户"),
        ("客单价 AOV", float(core.aov), '£#,##0.00', "GMV / 订单数"),
        ("退货金额", float(returns.return_amount), '£#,##0.00', "取消单与负数量商品行"),
        ("退货率", float(returns.return_amount) / float(core.gmv) * 100, '0.00"%"', "退货金额 / GMV"),
        ("复购客户数", int(repeat.repeat_customers), '#,##0', "购买频次 >= 2 的客户"),
        ("复购率", float(repeat.repeat_rate), '0.00"%"', "复购客户 / 有 ID 客户"),
        ("有效销售行", int(core.sales_rows), '#,##0', "清洗后用于分析的明细行"),
        ("SKU 数", int(pareto.sku_count), '#,##0', "有效销售商品数"),
        ("贡献 80% 销售额的 SKU", int(pareto.skus_for_80pct), '#,##0', "帕累托分析结果"),
        ("英国销售额占比", float(uk.share), '0.00"%"', "United Kingdom / 全部国家"),
        ("数据区间", f"{str(date_range.start)[:10]} 至 {str(date_range.end)[:10]}", None, "原始订单日期范围"),
        ("原始行数", 1067371, '#,##0', "两个年度工作表合并"),
        ("去重行数", 12133, '#,##0', "全字段重复"),
        ("缺失 Customer ID", 242870, '#,##0', "保留用于销售分析，用户分析时排除"),
    ])

    monthly = query("""
        WITH m AS (
            SELECT strftime('%Y-%m', invoice_date) AS month, SUM(revenue) AS revenue
            FROM retail
            WHERE is_cancel = 0 AND quantity > 0 AND price > 0 AND is_product = 1
            GROUP BY month
        )
        SELECT month, ROUND(revenue, 2) AS revenue,
               ROUND((revenue - LAG(revenue) OVER (ORDER BY month)) / LAG(revenue) OVER (ORDER BY month) * 100, 2) AS mom_pct
        FROM m ORDER BY month
    """)
    monthly = monthly.merge(
        query("SELECT month, orders, customers, aov FROM monthly_revenue"), on="month", how="left"
    )[["month", "revenue", "mom_pct", "orders", "customers", "aov"]]
    add_table_sheet(
        wb, "月度销售", "月度销售额与环比",
        "2010-12 与 2011-12 为不完整月份；同比分析使用 1–11 月。",
        monthly, {1: '£#,##0.00', 2: '0.00"%"', 3: '#,##0', 4: '#,##0', 5: '£#,##0.00'},
        [12, 16, 12, 10, 10, 14],
    )

    annual = query("""
        SELECT strftime('%Y', invoice_date) AS year,
               ROUND(SUM(revenue), 2) AS revenue,
               COUNT(DISTINCT invoice) AS orders,
               COUNT(DISTINCT customer_id) AS customers
        FROM retail
        WHERE is_cancel = 0 AND quantity > 0 AND price > 0 AND is_product = 1
          AND strftime('%m', invoice_date) BETWEEN '01' AND '11'
        GROUP BY year ORDER BY year
    """)
    add_table_sheet(
        wb, "年度对比", "年度对比（1–11 月）",
        "排除不完整的 12 月，保证 2010 与 2011 可比。",
        annual, {1: '£#,##0.00', 2: '#,##0', 3: '#,##0'}, [10, 18, 12, 12],
    )

    country = query("SELECT country, revenue, orders, customers, revenue_share FROM country_revenue ORDER BY revenue DESC LIMIT 10")
    add_table_sheet(
        wb, "国家分布", "国家/地区销售额 Top 10",
        "按有效商品销售额排序；revenue_share 为占全部国家销售额的比例。",
        country, {1: '£#,##0.00', 2: '#,##0', 3: '#,##0', 4: '0.00"%"'}, [22, 16, 10, 10, 12],
    )

    product = query("""
        SELECT stock_code, description, revenue, quantity, orders, revenue_share
        FROM product_revenue ORDER BY revenue DESC LIMIT 20
    """)
    product["cum_share_pct"] = product["revenue_share"].cumsum().round(2)
    add_table_sheet(
        wb, "商品 Top20", "销售额 Top 20 商品",
        "revenue_share 为单商品销售额占比，cum_share_pct 为累计占比。",
        product, {2: '£#,##0.00', 3: '#,##0', 4: '#,##0', 5: '0.00"%"', 6: '0.00"%"'},
        [12, 46, 14, 10, 10, 12, 14],
    )

    rfm = query("SELECT segment, customers, revenue, revenue_share FROM rfm_segments ORDER BY revenue DESC")
    rfm["customer_share_pct"] = (rfm["customers"] / rfm["customers"].sum() * 100).round(2)
    rfm = rfm[["segment", "customers", "customer_share_pct", "revenue", "revenue_share"]]
    add_table_sheet(
        wb, "RFM 分层", "RFM 客户分层",
        "R/F/M 各按五分位打分；客户为有 Customer ID 的购买客户。",
        rfm, {1: '#,##0', 2: '0.00"%"', 3: '£#,##0.00', 4: '0.00"%"'}, [16, 10, 14, 16, 14],
    )

    cohort = query("""
        SELECT cohort_month, month_index, retention
        FROM cohort_retention WHERE month_index BETWEEN 0 AND 6
    """)
    cohort_pivot = cohort.pivot(index="cohort_month", columns="month_index", values="retention").reset_index()
    cohort_pivot.columns = ["首购月份"] + [f"M+{int(c)}" for c in cohort_pivot.columns[1:]]
    add_table_sheet(
        wb, "Cohort 留存", "Cohort 月度留存（M+0 至 M+6）",
        "按客户首购月份分组；数值为该 cohort 在对应月份的复购客户占比。",
        cohort_pivot, {i: '0.00"%"' for i in range(1, len(cohort_pivot.columns))}, [12] + [10] * (len(cohort_pivot.columns) - 1),
    )

    returns_month = query("""
        SELECT strftime('%Y-%m', invoice_date) AS month,
               ROUND(SUM(CASE WHEN is_return = 1 THEN -revenue ELSE 0 END), 2) AS return_amount,
               ROUND(SUM(CASE WHEN is_cancel = 0 AND quantity > 0 AND price > 0 THEN revenue ELSE 0 END), 2) AS sales_amount,
               ROUND(SUM(CASE WHEN is_return = 1 THEN -revenue ELSE 0 END) * 100.0
                     / SUM(CASE WHEN is_cancel = 0 AND quantity > 0 AND price > 0 THEN revenue ELSE 0 END), 2) AS return_rate_pct
        FROM retail WHERE is_product = 1 GROUP BY month ORDER BY month
    """)
    add_table_sheet(
        wb, "退货分析", "月度退货率",
        "2011-01 的异常由单笔大额退货造成；剔除后约 2.14%。",
        returns_month, {1: '£#,##0.00', 2: '£#,##0.00', 3: '0.00"%"'}, [12, 16, 16, 14],
    )

    weekday = query("""
        SELECT CASE strftime('%w', invoice_date)
                 WHEN '0' THEN '周日' WHEN '1' THEN '周一' WHEN '2' THEN '周二'
                 WHEN '3' THEN '周三' WHEN '4' THEN '周四' WHEN '5' THEN '周五' ELSE '周六' END AS weekday,
               CAST(strftime('%H', invoice_date) AS INTEGER) AS hour,
               ROUND(SUM(revenue), 2) AS revenue,
               COUNT(DISTINCT invoice) AS orders
        FROM retail
        WHERE is_cancel = 0 AND quantity > 0 AND price > 0 AND is_product = 1
        GROUP BY weekday, hour ORDER BY revenue DESC LIMIT 10
    """)
    add_table_sheet(
        wb, "时段分析", "星期 × 小时销售额 Top 10",
        "用于排班、投放和客服人力安排；时间为订单时间。",
        weekday, {2: '£#,##0.00', 3: '#,##0'}, [10, 8, 16, 10],
    )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print("written:", OUT)
    print("sheets:", wb.sheetnames)


if __name__ == "__main__":
    main()
