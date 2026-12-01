"""Execute sql/analysis.sql and export results to report/sql_results.md."""

import os
import re
import sqlite3

import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SQL_PATH = os.path.join(BASE, "sql/analysis.sql")
OUT = os.path.join(BASE, "report/sql_results.md")
DB = os.path.join(BASE, "data/retail.db")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

if not os.path.exists(DB):
    raise SystemExit(
        f"未找到数据库：{DB}\n"
        "请先运行 scripts/01_build_db.py 生成数据库。"
    )

with open(SQL_PATH, encoding="utf-8") as f:
    content = f.read()

marker = re.compile(r"^-- === (\d{2} .+?) ===\s*$", re.MULTILINE)
matches = list(marker.finditer(content))

if not matches:
    raise SystemExit("no query markers found in analysis.sql")

conn = sqlite3.connect(DB)


def to_md(df):
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, row in df.iterrows():
        vals = []
        for v in row.tolist():
            if pd.isna(v):
                vals.append("—")
            elif isinstance(v, float):
                if v.is_integer() and abs(v) < 1e9:
                    vals.append(f"{int(v):,}")
                else:
                    vals.append(f"{v:,.2f}")
            elif isinstance(v, int):
                vals.append(f"{v:,}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


parts = ["# SQL 分析结果\n", "数据源：`data/retail.db`，口径见 `README.md`。\n"]
for i, match in enumerate(matches, start=1):
    name = match.group(1)
    start = match.end()
    end = matches[i].start() if i < len(matches) else len(content)
    query = content[start:end].strip().rstrip(";").strip()
    df = pd.read_sql_query(query, conn)
    print(f"{name}: {len(df)} rows")
    parts.append(f"## {name}\n")
    parts.append("```sql\n" + query + "\n```\n")
    if len(df) > 30:
        parts.append(f"共 {len(df)} 行，展示前 30 行：\n")
        parts.append(to_md(df.head(30)) + "\n")
    else:
        parts.append(to_md(df) + "\n")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(parts))

conn.close()
print("written:", OUT, "queries:", len(matches))
