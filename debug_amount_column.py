# debug_amount_column.py
import json
import pandas as pd
import csv
import sys
from pprint import pprint

mapping_file = "inspect_output/mapping_suggestion.json"
csv_file = "transactions.csv"

# load mapping (if present)
try:
    with open(mapping_file, "r", encoding="utf8") as f:
        mapping = json.load(f)
except Exception as e:
    mapping = {}
    print("No mapping file loaded:", e)

print("Mapping contents:")
pprint(mapping)

# read csv leniently
df = pd.read_csv(csv_file, sep=';', header=None, dtype=str, engine='python', quoting=csv.QUOTE_NONE)
df.columns = [f"col{i}" for i in range(df.shape[1])]

# show first 8 columns to inspect
print("\nCSV head (first 10 rows, cols 0..11):")
print(df.iloc[:10, :12].to_string(index=False))

# what mapping points to (raw)
amt_map = mapping.get("amount")
print("\nMapping 'amount' points to:", amt_map)

# resolved column name
def colref(x):
    if x is None: return None
    if isinstance(x, int): return f"col{x}"
    s = str(x).strip()
    if s.isdigit(): return f"col{int(s)}"
    if s.startswith("col") and s[3:].isdigit(): return s
    return s

amt_col = colref(amt_map) or "col2"
print("Using amount_col =", amt_col)

# show raw values of that column
vals = df[amt_col].head(40).astype(str).tolist()
print("\nSample values from amount_col:")
for i,v in enumerate(vals,1):
    print(f"{i:02d}:", v)

# try numeric coercion
clean = df[amt_col].astype(str).str.replace('"','').str.replace(',','', regex=False)
num = pd.to_numeric(clean, errors='coerce')
print("\nNumeric parse stats for amount_col:")
print("  Total rows:", len(num))
print("  Parsed numeric count:", num.notna().sum())
print("  min, max (if any):", num.min(), num.max())

# which column looks best for amounts (automatic suggestion)
scores = {}
for c in df.columns:
    s = df[c].astype(str).str.replace('"','').str.replace(',','', regex=False).str.strip()
    parsed = pd.to_numeric(s, errors='coerce')
    scores[c] = parsed.notna().sum()
best = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:6]
print("\nTop columns by numeric count (col, numeric_count):")
print(best)
