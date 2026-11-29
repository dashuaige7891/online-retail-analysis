# SQL 分析结果

数据源：`data/retail.db`，口径见 `README.md`。

## 01 核心经营指标

```sql
SELECT
    ROUND(SUM(revenue), 2)                              AS gmv,
    COUNT(DISTINCT invoice)                             AS orders,
    COUNT(DISTINCT customer_id)                         AS customers,
    ROUND(SUM(revenue) / COUNT(DISTINCT invoice), 2)    AS aov
FROM retail
WHERE is_cancel = 0
  AND quantity > 0
  AND price > 0
  AND is_product = 1
```

| gmv | orders | customers | aov |
|---|---|---|---|
| 20,051,866.55 | 39,516 | 5,852 | 507.44 |

## 02 月度销售额与环比

```sql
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
ORDER BY month
```

| month | revenue | mom_pct |
|---|---|---|
| 2009-12 | 797,901.16 | — |
| 2010-01 | 612,297.42 | -23.26 |
| 2010-02 | 537,909.67 | -12.15 |
| 2010-03 | 761,705.98 | 41.60 |
| 2010-04 | 646,340.93 | -15.15 |
| 2010-05 | 643,492.03 | -0.44 |
| 2010-06 | 696,583.19 | 8.25 |
| 2010-07 | 632,994.32 | -9.13 |
| 2010-08 | 674,037.72 | 6.48 |
| 2010-09 | 869,243.12 | 28.96 |
| 2010-10 | 1,094,435.98 | 25.91 |
| 2010-11 | 1,429,700.78 | 30.63 |
| 2010-12 | 1,183,643.29 | -17.21 |
| 2011-01 | 670,380.24 | -43.36 |
| 2011-02 | 507,799.87 | -24.25 |
| 2011-03 | 689,833.51 | 35.85 |
| 2011-04 | 515,377.99 | -25.29 |
| 2011-05 | 739,953 | 43.57 |
| 2011-06 | 737,558.98 | -0.32 |
| 2011-07 | 688,219.34 | -6.69 |
| 2011-08 | 724,216.50 | 5.23 |
| 2011-09 | 1,028,320.38 | 41.99 |
| 2011-10 | 1,103,314.25 | 7.29 |
| 2011-11 | 1,452,115.98 | 31.61 |
| 2011-12 | 614,490.92 | -57.68 |

## 03 年度对比（1-11 月，排除不完整的 12 月）

```sql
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
ORDER BY year
```

| year | revenue | orders | customers |
|---|---|---|---|
| 2010 | 8,598,741.14 | 18,077 | 4,127 |
| 2011 | 8,857,090.04 | 17,407 | 4,168 |

## 04 销售额 Top10 商品

```sql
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
LIMIT 10
```

| stock_code | description | revenue | revenue_share_pct |
|---|---|---|---|
| 22423 | REGENCY CAKESTAND 3 TIER | 344,069.30 | 1.72 |
| 85123A | WHITE HANGING HEART T-LIGHT HOLDER | 266,760.86 | 1.33 |
| 85099B | JUMBO BAG RED WHITE SPOTTY | 185,247.78 | 0.92 |
| 23843 | PAPER CRAFT , LITTLE BIRDIE | 168,469.60 | 0.84 |
| 47566 | PARTY BUNTING | 149,109.35 | 0.74 |
| 84879 | ASSORTED COLOUR BIRD ORNAMENT | 131,817.81 | 0.66 |
| 22086 | PAPER CHAIN KIT 50'S CHRISTMAS | 123,002.89 | 0.61 |
| 79321 | CHILLI LIGHTS | 85,157.56 | 0.42 |
| 23166 | MEDIUM CERAMIC TOP STORAGE JAR | 81,700.92 | 0.41 |
| 22197 | POPCORN HOLDER , SMALL | 80,888.34 | 0.40 |

## 05 商品帕累托：多少 SKU 贡献 80% 销售额

```sql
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
FROM ranked
```

| sku_count | skus_for_80pct | pct_skus_for_80pct |
|---|---|---|
| 4,724 | 1,024 | 21.68 |

## 06 国家/地区销售额分布

```sql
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
LIMIT 10
```

| country | revenue | orders | revenue_share_pct |
|---|---|---|---|
| United Kingdom | 17,177,368.09 | 36,184 | 85.66 |
| EIRE | 628,546.94 | 581 | 3.13 |
| Netherlands | 549,951.01 | 216 | 2.74 |
| Germany | 388,271.08 | 753 | 1.94 |
| France | 316,750.71 | 598 | 1.58 |
| Australia | 168,417.16 | 89 | 0.84 |
| Spain | 98,561.47 | 144 | 0.49 |
| Switzerland | 94,247.99 | 85 | 0.47 |
| Sweden | 86,319.14 | 99 | 0.43 |
| Denmark | 68,560.19 | 42 | 0.34 |

## 07 星期 × 小时销售额 Top10

```sql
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
LIMIT 10
```

| weekday | hour | revenue | orders |
|---|---|---|---|
| 周三 | 12 | 568,973.59 | 1,212 |
| 周二 | 10 | 540,745.40 | 807 |
| 周四 | 12 | 538,830.20 | 1,138 |
| 周二 | 11 | 521,789.16 | 824 |
| 周二 | 15 | 509,366.69 | 811 |
| 周四 | 10 | 503,662.60 | 848 |
| 周二 | 12 | 501,144.23 | 1,109 |
| 周二 | 13 | 484,511.35 | 1,038 |
| 周三 | 10 | 484,058.69 | 836 |
| 周四 | 15 | 478,058.20 | 840 |

## 08 RFM 分层汇总

```sql
SELECT
    segment,
    customers,
    ROUND(revenue, 2) AS revenue,
    revenue_share,
    ROUND(customers * 100.0 / (SELECT SUM(customers) FROM rfm_segments), 2) AS customer_share_pct
FROM rfm_segments
ORDER BY revenue DESC
```

| segment | customers | revenue | revenue_share | customer_share_pct |
|---|---|---|---|---|
| 重要价值客户 | 1,279 | 11,827,740.46 | 68.07 | 21.86 |
| 一般挽留客户 | 3,888 | 4,082,977.74 | 23.50 | 66.44 |
| 重要保持客户 | 233 | 963,048.14 | 5.54 | 3.98 |
| 重要发展客户 | 29 | 239,032.90 | 1.38 | 0.50 |
| 重要挽留客户 | 58 | 150,934.88 | 0.87 | 0.99 |
| 一般发展客户 | 317 | 91,449.66 | 0.53 | 5.42 |
| 一般保持客户 | 27 | 11,418.41 | 0.07 | 0.46 |
| 一般价值客户 | 21 | 10,282.65 | 0.06 | 0.36 |

## 09 复购率

```sql
SELECT
    COUNT(*) AS customers,
    SUM(CASE WHEN frequency >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(
        SUM(CASE WHEN frequency >= 2 THEN 1 ELSE 0 END) * 100.0 / COUNT(*),
        2
    ) AS repurchase_rate_pct
FROM rfm
```

| customers | repeat_customers | repurchase_rate_pct |
|---|---|---|
| 5,852 | 4,234 | 72.35 |

## 10 月度留存（M+1 到 M+3 平均）

```sql
SELECT
    month_index,
    ROUND(AVG(retention), 2) AS avg_retention_pct,
    COUNT(*) AS cohort_count
FROM cohort_retention
WHERE month_index BETWEEN 1 AND 3
GROUP BY month_index
ORDER BY month_index
```

| month_index | avg_retention_pct | cohort_count |
|---|---|---|
| 1 | 20.99 | 24 |
| 2 | 21.94 | 23 |
| 3 | 21.72 | 22 |

## 11 月度退货率

```sql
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
ORDER BY month
```

| month | return_amount | sales_amount | return_rate_pct |
|---|---|---|---|
| 2009-12 | 19,558.08 | 797,901.16 | 2.45 |
| 2010-01 | 7,465.63 | 612,297.42 | 1.22 |
| 2010-02 | 12,575.44 | 537,909.67 | 2.34 |
| 2010-03 | 9,603.85 | 761,705.98 | 1.26 |
| 2010-04 | 10,025.26 | 646,340.93 | 1.55 |
| 2010-05 | 37,192.89 | 643,492.03 | 5.78 |
| 2010-06 | 26,336.86 | 696,583.19 | 3.78 |
| 2010-07 | 17,132.73 | 632,994.32 | 2.71 |
| 2010-08 | 12,397.60 | 674,037.72 | 1.84 |
| 2010-09 | 27,686.42 | 869,243.12 | 3.19 |
| 2010-10 | 25,451.07 | 1,094,435.98 | 2.33 |
| 2010-11 | 35,098.98 | 1,429,700.78 | 2.45 |
| 2010-12 | 24,410.91 | 1,183,643.29 | 2.06 |
| 2011-01 | 91,525.05 | 670,380.24 | 13.65 |
| 2011-02 | 8,335.52 | 507,799.87 | 1.64 |
| 2011-03 | 10,504.30 | 689,833.51 | 1.52 |
| 2011-04 | 33,316.06 | 515,377.99 | 6.46 |
| 2011-05 | 8,948.23 | 739,953 | 1.21 |
| 2011-06 | 13,713.84 | 737,558.98 | 1.86 |
| 2011-07 | 11,407.26 | 688,219.34 | 1.66 |
| 2011-08 | 22,926.57 | 724,216.50 | 3.17 |
| 2011-09 | 16,980.64 | 1,028,320.38 | 1.65 |
| 2011-10 | 41,613.03 | 1,103,314.25 | 3.77 |
| 2011-11 | 24,991.44 | 1,452,115.98 | 1.72 |
| 2011-12 | 174,091.36 | 614,490.92 | 28.33 |

## 12 退货金额 Top10 商品

```sql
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
LIMIT 10
```

| stock_code | description | return_amount | return_lines |
|---|---|---|---|
| 23843 | PAPER CRAFT , LITTLE BIRDIE | 168,469.60 | 1 |
| 23166 | MEDIUM CERAMIC TOP STORAGE JAR | 77,479.64 | 10 |
| 22423 | REGENCY CAKESTAND 3 TIER | 16,724.10 | 358 |
| 85123A | 21733 mixed | 9,389.65 | 137 |
| 71477 | short | 7,173.87 | 74 |
| 21108 | FAIRY CAKE FLANNEL ASSORTED COLOUR | 6,614.37 | 4 |
| 79323W | WHITE CHERRY LIGHTS | 6,421.10 | 128 |
| 21843 | RETRO SPOT CAKE STAND | 5,401.60 | 163 |
| 84078A | SET/4 WHITE RETRO STORAGE CUBES | 5,187.65 | 22 |
| 23113 | Damaged | 4,803.06 | 7 |
