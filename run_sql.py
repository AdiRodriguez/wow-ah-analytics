import sqlite3

conn = sqlite3.connect("wow_ah.db")
cursor = conn.cursor()

with open("queries.sql", "r", encoding="utf-8") as f:
    sql_script = f.read()

for raw_query in sql_script.split(";"):
    query = raw_query.strip()
    code_lines = [
        line for line in query.splitlines()
        if line.strip() and not line.strip().startswith("--")
    ]
    if not code_lines:
        continue

    cursor.execute(query)
    rows = cursor.fetchall()
    if cursor.description:
        headers = [col[0] for col in cursor.description]
        header_line = " | ".join(headers)
        print("\n" + header_line)
        print("-" * max(len(header_line), 40))
        for row in rows:
            print(" | ".join(str(val) for val in row))
        print(f"({len(rows)} row(s) returned)\n")

conn.close()