-- ============================================================
-- Online Retail II 数据分析 SQL
-- 数据库：SQLite（data/retail.db）
-- 口径：仅统计商品销售（is_product = 1），排除邮费、手工调整、坏账等非商品行
-- ============================================================

-- === 01 核心经营指标 ===
SELECT
    ROUND(SUM(revenue), 2)                              AS gmv,
    COUNT(DISTINCT invoice)                             AS orders,
    COUNT(DISTINCT customer_id)                         AS customers,
    ROUND(SUM(revenue) / COUNT(DISTINCT invoice), 2)    AS aov
FROM retail
WHERE is_cancel = 0
  AND quantity > 0
  AND price > 0
  AND is_product = 1;

-- === 02 月度销售额与环比 ===
WITH monthly AS (
    SELECT
        strftime('%Y-%m', invoice_date) AS month,
        SUM(revenue)                    AS revenue
    FROM retail
    WHERE is_cancel = 0
      AND quantity > 0
      AND price > 0
      AND is_product = 1
    GROUP BY month
)
SELECT
    month,
    ROUND(revenue, 2) AS revenue,
    ROUND(
        (revenue - LAG(revenue) OVER (ORDER BY month))
        / LAG(revenue) OVER (ORDER BY month) * 100,
        2
    ) AS mom_pct
FROM monthly
ORDER BY month;

-- === 03 年度对比（1-11 月，排除不完整的 12 月） ===
SELECT
    strftime('%Y', invoice_date)        AS year,
    ROUND(SUM(revenue), 2)              AS revenue,
    COUNT(DISTINCT invoice)             AS orders,
    COUNT(DISTINCT customer_id)         AS customers
FROM retail
WHERE is_cancel = 0
  AND quantity > 0
  AND price > 0
  AND is_product = 1
  AND strftime('%m', invoice_date) BETWEEN '01' AND '11'
GROUP BY year
ORDER BY year;

-- === 04 销售额 Top10 商品 ===
SELECT
    p.stock_code,
    p.description,
    ROUND(p.revenue, 2) AS revenue,
    ROUND(
        p.revenue * 100.0 / (SELECT SUM(revenue) FROM product_revenue),
        2
    ) AS revenue_share_pct
FROM product_revenue p
ORDER BY p.revenue DESC
LIMIT 10;

-- === 05 商品帕累托：多少 SKU 贡献 80% 销售额 ===
WITH sku AS (
    SELECT
        stock_code,
        SUM(revenue) AS revenue
    FROM retail
    WHERE is_cancel = 0
      AND quantity > 0
      AND price > 0
      AND is_product = 1
    GROUP BY stock_code
),
ranked AS (
    SELECT
        stock_code,
        revenue,
        SUM(revenue) OVER (
            ORDER BY revenue DESC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cum_revenue,
        SUM(revenue) OVER () AS total_revenue,
        ROW_NUMBER() OVER (ORDER BY revenue DESC) AS rn
    FROM sku
)
SELECT
    COUNT(*) AS sku_count,
    MIN(CASE WHEN cum_revenue >= total_revenue * 0.8 THEN rn END) AS skus_for_80pct,
    ROUND(
        MIN(CASE WHEN cum_revenue >= total_revenue * 0.8 THEN rn END)
        * 100.0 / COUNT(*),
        2
    ) AS pct_skus_for_80pct
FROM ranked;

-- === 06 国家/地区销售额分布 ===
SELECT
    country,
    ROUND(SUM(revenue), 2) AS revenue,
    COUNT(DISTINCT invoice) AS orders,
    ROUND(
        SUM(revenue) * 100.0
        / (SELECT SUM(revenue) FROM retail
           WHERE is_cancel = 0 AND quantity > 0 AND price > 0 AND is_product = 1),
        2
    ) AS revenue_share_pct
FROM retail
WHERE is_cancel = 0
  AND quantity > 0
  AND price > 0
  AND is_product = 1
GROUP BY country
ORDER BY revenue DESC
LIMIT 10;

-- === 07 星期 × 小时销售额 Top10 ===
SELECT
    CASE strftime('%w', invoice_date)
        WHEN '0' THEN '周日'
        WHEN '1' THEN '周一'
        WHEN '2' THEN '周二'
        WHEN '3' THEN '周三'
        WHEN '4' THEN '周四'
        WHEN '5' THEN '周五'
        ELSE '周六'
    END                             AS weekday,
    CAST(strftime('%H', invoice_date) AS INTEGER) AS hour,
    ROUND(SUM(revenue), 2)          AS revenue,
    COUNT(DISTINCT invoice)         AS orders
FROM retail
WHERE is_cancel = 0
  AND quantity > 0
  AND price > 0
  AND is_product = 1
GROUP BY weekday, hour
ORDER BY revenue DESC
LIMIT 10;

-- === 08 RFM 分层汇总 ===
SELECT
    segment,
    customers,
    ROUND(revenue, 2) AS revenue,
    revenue_share,
    ROUND(customers * 100.0 / (SELECT SUM(customers) FROM rfm_segments), 2) AS customer_share_pct
FROM rfm_segments
ORDER BY revenue DESC;

-- === 09 复购率 ===
SELECT
    COUNT(*) AS customers,
    SUM(CASE WHEN frequency >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(
        SUM(CASE WHEN frequency >= 2 THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
        2
    ) AS repurchase_rate_pct
FROM rfm;

-- === 10 月度留存（M+1 到 M+3 平均） ===
SELECT
    month_index,
    ROUND(AVG(retention), 2) AS avg_retention_pct,
    COUNT(*) AS cohort_count
FROM cohort_retention
WHERE month_index BETWEEN 1 AND 3
GROUP BY month_index
ORDER BY month_index;

-- === 11 月度退货率 ===
SELECT
    strftime('%Y-%m', invoice_date) AS month,
    ROUND(SUM(CASE WHEN is_return = 1 THEN -revenue ELSE 0 END), 2) AS return_amount,
    ROUND(SUM(CASE WHEN is_cancel = 0 AND quantity > 0 AND price > 0 THEN revenue ELSE 0 END), 2) AS sales_amount,
    ROUND(
        SUM(CASE WHEN is_return = 1 THEN -revenue ELSE 0 END) * 100.0
        / SUM(CASE WHEN is_cancel = 0 AND quantity > 0 AND price > 0 THEN revenue ELSE 0 END),
        2
    ) AS return_rate_pct
FROM retail
WHERE is_product = 1
GROUP BY month
ORDER BY month;

-- === 12 退货金额 Top10 商品 ===
SELECT
    stock_code,
    description,
    ROUND(SUM(-revenue), 2) AS return_amount,
    COUNT(*) AS return_lines
FROM retail
WHERE is_return = 1
  AND is_product = 1
GROUP BY stock_code
ORDER BY return_amount DESC
LIMIT 10;
