"""Build the cleaned SQLite database and analysis tables for the Online Retail II project."""

import os
import sqlite3

import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data/raw/online_retail_ii_combined.csv")
DB = os.path.join(BASE, "data/retail.db")
PROCESSED = os.path.join(BASE, "data/processed")
os.makedirs(PROCESSED, exist_ok=True)

if not os.path.exists(RAW):
    raise SystemExit(
        f"未找到原始数据：{RAW}\n"
        "请先准备 online_retail_ii_combined.csv 并放入 data/raw/ 后再运行本脚本。"
    )

print("reading raw csv ...")
df = pd.read_csv(RAW, encoding="utf-8-sig")
df.columns = [
    "invoice",
    "stock_code",
    "description",
    "quantity",
    "invoice_date",
    "price",
    "customer_id",
    "country",
    "source_sheet",
]

df["invoice_date"] = pd.to_datetime(df["invoice_date"])
df["stock_code"] = df["stock_code"].astype(str).str.strip().str.upper()
df["invoice"] = df["invoice"].astype(str).str.strip()
df["country"] = df["country"].astype(str).str.strip()
df["description"] = df["description"].fillna("UNKNOWN").astype(str).str.strip()
df["customer_id"] = pd.to_numeric(df["customer_id"], errors="coerce").astype("Int64")

raw_rows = len(df)
df = df.drop_duplicates()
dup_rows = raw_rows - len(df)

df["is_cancel"] = df["invoice"].str.startswith("C")
df["is_return"] = (df["quantity"] < 0) | df["is_cancel"]
df["revenue"] = df["quantity"] * df["price"]

NON_PRODUCT_CODES = {
    "M", "DOT", "POST", "AMAZONFEE", "B", "BANK CHARGES",
    "D", "S", "PADS", "C2", "CRUK",
}
df["is_product"] = ~(
    df["stock_code"].isin(NON_PRODUCT_CODES)
    | df["stock_code"].str.startswith(("ADJUST", "GIFT_", "TEST"))
)

print("non-product revenue:",
      round(df.loc[(~df["is_product"]) & (~df["is_cancel"]) & (df["quantity"] > 0) & (df["price"] > 0), "revenue"].sum(), 2))

print("rows:", len(df), "duplicates removed:", dup_rows)
print("date range:", df["invoice_date"].min(), "->", df["invoice_date"].max())
print("cancel invoices:", int(df["is_cancel"].sum()))
print("missing customer_id:", int(df["customer_id"].isna().sum()))
print("price<=0:", int((df["price"] <= 0).sum()))
print("quantity<=0:", int((df["quantity"] <= 0).sum()))

# Sales fact: valid merchandise sales lines only.
sales = df[
    (~df["is_cancel"])
    & (df["quantity"] > 0)
    & (df["price"] > 0)
    & (df["is_product"])
].copy()

# Returns fact: cancellation invoices / negative quantity lines (merchandise only).
returns = df[df["is_return"] & df["is_product"]].copy()

print("sales rows:", len(sales), "returns rows:", len(returns))
print("gross sales:", round(sales["revenue"].sum(), 2))
print("return amount:", round(returns["revenue"].sum(), 2))

# ---------------- SQLite ----------------
if os.path.exists(DB):
    os.remove(DB)

conn = sqlite3.connect(DB)

retail = df.copy()
retail["invoice_date"] = retail["invoice_date"].dt.strftime("%Y-%m-%d %H:%M:%S")
retail.to_sql("retail", conn, if_exists="replace", index=False, chunksize=20000)
print("retail table written:", len(retail))

conn.executescript(
    """
    CREATE INDEX idx_retail_date ON retail(invoice_date);
    CREATE INDEX idx_retail_customer ON retail(customer_id);
    CREATE INDEX idx_retail_stock ON retail(stock_code);
    CREATE INDEX idx_retail_invoice ON retail(invoice);
    """
)

# ---------------- Monthly revenue ----------------
sales["month"] = sales["invoice_date"].dt.to_period("M").astype(str)
monthly = (
    sales.groupby("month")
    .agg(
        revenue=("revenue", "sum"),
        orders=("invoice", "nunique"),
        customers=("customer_id", "nunique"),
    )
    .reset_index()
)
monthly["aov"] = monthly["revenue"] / monthly["orders"]
monthly["revenue"] = monthly["revenue"].round(2)
monthly["aov"] = monthly["aov"].round(2)
monthly.to_sql("monthly_revenue", conn, if_exists="replace", index=False)
monthly.to_csv(os.path.join(PROCESSED, "monthly_revenue.csv"), index=False, encoding="utf-8-sig")
print(monthly.tail(3).to_string())

# ---------------- RFM ----------------
rfm_base = sales[sales["customer_id"].notna()].copy()
snapshot = rfm_base["invoice_date"].max() + pd.Timedelta(days=1)

rfm = (
    rfm_base.groupby("customer_id")
    .agg(
        last_purchase=("invoice_date", "max"),
        frequency=("invoice", "nunique"),
        monetary=("revenue", "sum"),
    )
    .reset_index()
)
rfm["recency"] = (snapshot - rfm["last_purchase"]).dt.days
rfm["monetary"] = rfm["monetary"].round(2)

rfm["r_score"] = pd.qcut(rfm["recency"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)


def segment(row):
    r, f, m = row["r_score"], row["f_score"], row["m_score"]
    if r >= 4 and f >= 4 and m >= 4:
        return "重要价值客户"
    if r <= 2 and f >= 4 and m >= 4:
        return "重要保持客户"
    if r >= 4 and f <= 2 and m >= 4:
        return "重要发展客户"
    if r <= 2 and f <= 2 and m >= 4:
        return "重要挽留客户"
    if r >= 4 and f >= 4 and m <= 2:
        return "一般价值客户"
    if r <= 2 and f >= 4 and m <= 2:
        return "一般保持客户"
    if r >= 4 and f <= 2 and m <= 2:
        return "一般发展客户"
    return "一般挽留客户"


rfm["segment"] = rfm.apply(segment, axis=1)
rfm["last_purchase"] = rfm["last_purchase"].dt.strftime("%Y-%m-%d %H:%M:%S")
rfm.to_sql("rfm", conn, if_exists="replace", index=False)
rfm.to_csv(os.path.join(PROCESSED, "rfm.csv"), index=False, encoding="utf-8-sig")

segment_summary = (
    rfm.groupby("segment")
    .agg(customers=("customer_id", "count"), revenue=("monetary", "sum"))
    .reset_index()
)
segment_summary["revenue_share"] = (segment_summary["revenue"] / segment_summary["revenue"].sum() * 100).round(2)
segment_summary.to_sql("rfm_segments", conn, if_exists="replace", index=False)
segment_summary.to_csv(os.path.join(PROCESSED, "rfm_segments.csv"), index=False, encoding="utf-8-sig")
print(segment_summary.to_string(index=False))

# ---------------- Cohort retention ----------------
cohort_base = sales[sales["customer_id"].notna()].copy()
cohort_base["order_month"] = cohort_base["invoice_date"].dt.to_period("M")
cohort_base["cohort_month"] = cohort_base.groupby("customer_id")["order_month"].transform("min")

cohort = (
    cohort_base.groupby(["cohort_month", "order_month"])["customer_id"]
    .nunique()
    .reset_index()
)
cohort["month_index"] = (
    (cohort["order_month"].dt.year - cohort["cohort_month"].dt.year) * 12
    + (cohort["order_month"].dt.month - cohort["cohort_month"].dt.month)
)
sizes = cohort[cohort["month_index"] == 0][["cohort_month", "customer_id"]].rename(
    columns={"customer_id": "cohort_size"}
)
cohort = cohort.merge(sizes, on="cohort_month", how="left")
cohort["retention"] = (cohort["customer_id"] / cohort["cohort_size"] * 100).round(2)
cohort["cohort_month"] = cohort["cohort_month"].astype(str)
cohort["order_month"] = cohort["order_month"].astype(str)

cohort_out = cohort[cohort["month_index"] <= 12].copy()
cohort_out.to_sql("cohort_retention", conn, if_exists="replace", index=False)
cohort_out.to_csv(os.path.join(PROCESSED, "cohort_retention.csv"), index=False, encoding="utf-8-sig")
print("cohort rows:", len(cohort_out))

# ---------------- Country summary ----------------
country = (
    sales.groupby("country")
    .agg(revenue=("revenue", "sum"), orders=("invoice", "nunique"), customers=("customer_id", "nunique"))
    .reset_index()
    .sort_values("revenue", ascending=False)
)
country["revenue_share"] = (country["revenue"] / country["revenue"].sum() * 100).round(2)
country["revenue"] = country["revenue"].round(2)
country.to_sql("country_revenue", conn, if_exists="replace", index=False)
country.to_csv(os.path.join(PROCESSED, "country_revenue.csv"), index=False, encoding="utf-8-sig")

# ---------------- Product summary ----------------
product = (
    sales.groupby("stock_code")
    .agg(
        description=("description", "first"),
        revenue=("revenue", "sum"),
        quantity=("quantity", "sum"),
        orders=("invoice", "nunique"),
    )
    .reset_index()
    .sort_values("revenue", ascending=False)
)
product["revenue"] = product["revenue"].round(2)
product["revenue_share"] = (product["revenue"] / product["revenue"].sum() * 100).round(4)
product.to_sql("product_revenue", conn, if_exists="replace", index=False)
product.head(2000).to_csv(os.path.join(PROCESSED, "product_top2000.csv"), index=False, encoding="utf-8-sig")

conn.commit()
conn.close()

print("=" * 40)
print("DB written:", DB, round(os.path.getsize(DB) / 1024 / 1024, 1), "MB")
print("RFM customers:", len(rfm))
print("Sales revenue:", round(sales["revenue"].sum(), 2))
print("Orders:", sales["invoice"].nunique())
print("Customers:", sales["customer_id"].nunique())
print("Repurchase rate:", round((rfm["frequency"] >= 2).mean() * 100, 2), "%")
