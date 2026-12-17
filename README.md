# World of Warcraft Auction House Analytics Pipeline

An end-to-end automated data pipeline that collects live World of Warcraft Auction House snapshots via the Blizzard API, stores them in a normalized SQLite Star Schema, runs analytical SQL queries, and exports a multi-tab Excel dashboard.

![Excel Dashboard Preview](dashboard_preview.png)

## Architecture

1. **Automated Cloud Ingestion (`collect_snapshot_gz.py` + GitHub Actions):** Scheduled workflows authenticate with the Blizzard API and save compressed `.csv.gz` auction snapshots across Alliance, Horde, and Neutral auction houses.
2. **Database Loading (`load_gz_to_db.py`):** Syncs new snapshot files idempotently into a local SQLite database (`wow_ah.db`) tracked via a `loaded_files` ledger.
3. **Star Schema Data Model:**
   - **Fact Table:** `fact_auction_snapshots` (timestamped listings, quantities, unit prices, and time left)
   - **Dimension Tables:** `dim_items`, `dim_houses` (factions & AH cut rates), `dim_recipes` (crafting inputs/outputs & vendor reagent costs)
4. **SQL Analytics (`queries.sql` / `run_sql.py`):** Six queries using `JOIN`s, CTEs, conditional aggregation (`CASE`), and window functions (`LAG()`):
   - Market Activity Overview by Snapshot & Faction
   - Vendor Floor & Arbitrage Scanner
   - Crafting & Smelting Net Profit / ROI% (after AH cut & reagent costs)
   - Cross-Faction Price Spreads (Alliance vs. Horde after the 15% Neutral AH cut)
   - Consecutive Snapshot Floor-Price Swings (`LAG()`)
   - Market Liquidity & Volatility Summary
5. **Reporting & Visualization (`export_to_excel.py` + `wow_ah_dashboard.xlsx`):** Uses `pandas` and `openpyxl` to export all 6 query outputs into formatted Excel tabs, powering PivotTables, PivotCharts, and conditional formatting heat maps.

## Tech Stack

- **Python:** `requests`, `sqlite3`, `gzip`, `pandas`, `openpyxl`
- **SQL:** SQLite (Star Schema, CTEs, Window Functions)
- **Automation:** GitHub Actions
- **BI / Reporting:** Microsoft Excel (PivotTables, PivotCharts, Conditional Formatting)

## Running Locally

```bash
git pull
python load_gz_to_db.py
python run_sql.py
python export_to_excel.py