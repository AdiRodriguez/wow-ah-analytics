import sqlite3
import pandas as pd
from openpyxl.utils import get_column_letter

DB_PATH = "wow_ah.db"
SQL_PATH = "queries.sql"
OUTPUT_PATH = "wow_ah_report.xlsx"

SHEET_NAMES = [
    "1_Market_Overview",
    "2_Vendor_Arbitrage",
    "3_Crafting_Margins",
    "4_Faction_Spreads",
    "5_Price_Swings",
    "6_Market_Liquidity",
]

conn = sqlite3.connect(DB_PATH)

with open(SQL_PATH, "r", encoding="utf-8") as f:
    sql_script = f.read()

queries = []
for raw_query in sql_script.split(";"):
    query = raw_query.strip()
    code_lines = [
        line for line in query.splitlines()
        if line.strip() and not line.strip().startswith("--")
    ]
    if code_lines:
        queries.append(query)

with pd.ExcelWriter(OUTPUT_PATH, engine="openpyxl") as writer:
    for idx, query in enumerate(queries):
        sheet_name = (
            SHEET_NAMES[idx] if idx < len(SHEET_NAMES) else f"Query_{idx + 1}"
        )
        df = pd.read_sql_query(query, conn)
        df.to_excel(writer, sheet_name=sheet_name, index=False)

        # Auto-fit column widths and freeze the top header row
        ws = writer.sheets[sheet_name]
        ws.freeze_panes = "A2"
        for col_idx, col_name in enumerate(df.columns, start=1):
            max_len = len(str(col_name))
            if not df.empty:
                max_data_len = df[col_name].astype(str).map(len).max()
                max_len = max(max_len, max_data_len)
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 40)

        print(f"Exported '{sheet_name}' ({len(df)} rows)")

conn.close()
print(f"\nDone! Saved Excel report to {OUTPUT_PATH}")