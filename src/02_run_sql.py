"""
Step 2 - Run every query in sql/analysis.sql against data/olist.db,
print the result and save it to outputs/sql/<name>.csv.

Run from the project root:  python src/02_run_sql.py
"""
import re
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "sql"
OUT.mkdir(parents=True, exist_ok=True)

sql_text = (ROOT / "sql" / "analysis.sql").read_text(encoding="utf-8")
blocks = re.split(r"^-- @name:\s*", sql_text, flags=re.M)[1:]

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)

with sqlite3.connect(ROOT / "data" / "olist.db") as con:
    for block in blocks:
        name, query = block.split("\n", 1)
        name = name.strip()
        df = pd.read_sql_query(query, con)
        df.to_csv(OUT / f"{name}.csv", index=False)
        question = next((l[3:] for l in query.splitlines() if l.startswith("-- Q")), "")
        print(f"\n=== {name}: {question}")
        print(df.to_string(index=False))
