import os

import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = os.path.join(BASE, "data/raw/online_retail_II.xlsx")
out = os.path.join(BASE, "data/raw/online_retail_ii_combined.csv")

xls = pd.ExcelFile(path)
print("sheets:", xls.sheet_names)

frames = []
for sheet in xls.sheet_names:
    df = pd.read_excel(path, sheet_name=sheet)
    print("=" * 30, sheet)
    print("shape:", df.shape)
    print("columns:", list(df.columns))
    print(df.head(3).to_string())
    print("dtypes:\n", df.dtypes)
    print("nulls:\n", df.isna().sum())
    df["source_sheet"] = sheet
    frames.append(df)

all_df = pd.concat(frames, ignore_index=True)
print("=" * 30, "combined")
print("shape:", all_df.shape)
print(all_df.head(3).to_string())
all_df.to_csv(out, index=False, encoding="utf-8-sig")
print("saved:", out, os.path.getsize(out) / 1024 / 1024, "MB")
