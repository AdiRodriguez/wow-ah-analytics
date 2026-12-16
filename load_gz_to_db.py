import csv
import gzip
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from collect_ah import get_access_token, init_database

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "wow_ah.db"
DATA_DIR = BASE_DIR / "data"


def load_new_snapshots() -> None:
    if not DATA_DIR.exists():
        print("No 'data/' folder found yet. Run 'git pull' first to download cloud snapshots.")
        return

    gz_files = sorted(DATA_DIR.rglob("*.csv.gz"))
    if not gz_files:
        print("No .csv.gz files found inside 'data/'.")
        return

    with sqlite3.connect(DB_PATH) as conn:
        # Build tables and seed dim_houses, dim_items (39), and dim_recipes (19) if DB is brand new
        token = get_access_token()
        headers = {"Authorization": f"Bearer {token}"}
        init_database(conn, headers)

        # Keep a receipt table so the same .csv.gz file is not loaded twice
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS loaded_files (
                file_path       TEXT PRIMARY KEY,
                loaded_at       TEXT NOT NULL,
                rows_inserted   INTEGER NOT NULL
            )
            """
        )

        already_loaded = {
            row[0] for row in conn.execute("SELECT file_path FROM loaded_files").fetchall()
        }

        new_files_count = 0
        total_rows_added = 0

        for file_path in gz_files:
            rel_path = file_path.relative_to(BASE_DIR).as_posix()
            if rel_path in already_loaded:
                continue

            with gzip.open(file_path, mode="rt", encoding="utf-8", newline="") as f:
                reader = csv.reader(f)
                next(reader, None)  # Skip the header row
                rows = [
                    (
                        row[0],          # captured_at
                        int(row[1]),     # house_id
                        int(row[2]),     # auction_id
                        int(row[3]),     # item_id
                        int(row[4]),     # quantity
                        int(row[5]),     # unit_price
                        row[6],          # time_left
                    )
                    for row in reader
                ]

            conn.executemany(
                """
                INSERT INTO fact_auction_snapshots
                    (captured_at, house_id, auction_id, item_id, quantity, unit_price, time_left)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

            loaded_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            conn.execute(
                "INSERT INTO loaded_files (file_path, loaded_at, rows_inserted) VALUES (?, ?, ?)",
                (rel_path, loaded_at, len(rows)),
            )

            new_files_count += 1
            total_rows_added += len(rows)
            print(f"Loaded {rel_path} ({len(rows):,} rows)")

        conn.commit()
        total_db_rows = conn.execute("SELECT COUNT(*) FROM fact_auction_snapshots").fetchone()[0]

    if new_files_count == 0:
        print(f"Everything is already up to date! ({total_db_rows:,} total rows in wow_ah.db)")
    else:
        print(
            f"\nDone! Loaded {new_files_count} new file(s) (+{total_rows_added:,} rows). "
            f"wow_ah.db now holds {total_db_rows:,} total rows."
        )


if __name__ == "__main__":
    load_new_snapshots()