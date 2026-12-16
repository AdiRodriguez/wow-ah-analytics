import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

# Load API credentials from local .env file
load_dotenv()
CLIENT_ID = os.getenv("BLIZZARD_CLIENT_ID")
CLIENT_SECRET = os.getenv("BLIZZARD_CLIENT_SECRET")

# Paths
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "wow_ah.db"
TOKEN_CACHE_PATH = BASE_DIR / ".token_cache.json"

# Blizzard WoW: Forever EU PvP configuration
REGION = "eu"
RULESET_ID = 1  # 1 = PvP
DYNAMIC_NAMESPACE = "dynamic-forever-eu"
STATIC_NAMESPACE = "static-forever-eu"

HOUSES = [
    {"house_id": 110, "ruleset": "EU-PvP", "faction": "Alliance", "ah_cut_rate": 0.05},
    {"house_id": 113, "ruleset": "EU-PvP", "faction": "Horde", "ah_cut_rate": 0.05},
    {"house_id": 116, "ruleset": "EU-PvP", "faction": "Neutral", "ah_cut_rate": 0.15},
]

# 39 Mining & Blacksmithing supply-chain commodities (Classic + WoW: Forever)
TRACKED_ITEMS = [
    # Ores (10)
    {"item_id": 2770, "item_name": "Copper Ore", "category": "Ore", "profession": "Mining", "fallback_sell": 5},
    {"item_id": 2771, "item_name": "Tin Ore", "category": "Ore", "profession": "Mining", "fallback_sell": 25},
    {"item_id": 2775, "item_name": "Silver Ore", "category": "Ore", "profession": "Mining", "fallback_sell": 75},
    {"item_id": 2772, "item_name": "Iron Ore", "category": "Ore", "profession": "Mining", "fallback_sell": 150},
    {"item_id": 2776, "item_name": "Gold Ore", "category": "Ore", "profession": "Mining", "fallback_sell": 300},
    {"item_id": 3858, "item_name": "Mithril Ore", "category": "Ore", "profession": "Mining", "fallback_sell": 250},
    {"item_id": 7911, "item_name": "Truesilver Ore", "category": "Ore", "profession": "Mining", "fallback_sell": 500},
    {"item_id": 11370, "item_name": "Dark Iron Ore", "category": "Ore", "profession": "Mining", "fallback_sell": 500},
    {"item_id": 10620, "item_name": "Thorium Ore", "category": "Ore", "profession": "Mining", "fallback_sell": 250},
    {"item_id": 248815, "item_name": "Heavy Thorium Ore", "category": "Ore", "profession": "Mining", "fallback_sell": 375},
    # Bars (16)
    {"item_id": 2840, "item_name": "Copper Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 10},
    {"item_id": 3576, "item_name": "Tin Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 35},
    {"item_id": 2841, "item_name": "Bronze Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 50},
    {"item_id": 2842, "item_name": "Silver Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 100},
    {"item_id": 3575, "item_name": "Iron Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 300},
    {"item_id": 3577, "item_name": "Gold Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 600},
    {"item_id": 3859, "item_name": "Steel Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 500},
    {"item_id": 3860, "item_name": "Mithril Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 750},
    {"item_id": 6037, "item_name": "Truesilver Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 1250},
    {"item_id": 11371, "item_name": "Dark Iron Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 600},
    {"item_id": 12359, "item_name": "Thorium Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 600},
    {"item_id": 12655, "item_name": "Enchanted Thorium Bar", "category": "Bar", "profession": "Enchanting", "fallback_sell": 500},
    {"item_id": 12360, "item_name": "Arcanite Bar", "category": "Bar", "profession": "Alchemy", "fallback_sell": 5000},
    {"item_id": 251291, "item_name": "Heavy Thorium Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 1500},
    {"item_id": 249726, "item_name": "Azerothium Bar", "category": "Bar", "profession": "Mining", "fallback_sell": 3000},
    {"item_id": 251290, "item_name": "Legionite Bar", "category": "Bar", "profession": "Alchemy", "fallback_sell": 5000},
    # Raw Mining Stones (5)
    {"item_id": 2835, "item_name": "Rough Stone", "category": "Stone", "profession": "Mining", "fallback_sell": 2},
    {"item_id": 2836, "item_name": "Coarse Stone", "category": "Stone", "profession": "Mining", "fallback_sell": 15},
    {"item_id": 2838, "item_name": "Heavy Stone", "category": "Stone", "profession": "Mining", "fallback_sell": 60},
    {"item_id": 7912, "item_name": "Solid Stone", "category": "Stone", "profession": "Mining", "fallback_sell": 50},
    {"item_id": 12365, "item_name": "Dense Stone", "category": "Stone", "profession": "Mining", "fallback_sell": 250},
    # Sharpening Stones (6)
    {"item_id": 2862, "item_name": "Rough Sharpening Stone", "category": "Consumable", "profession": "Blacksmithing", "fallback_sell": 3},
    {"item_id": 2863, "item_name": "Coarse Sharpening Stone", "category": "Consumable", "profession": "Blacksmithing", "fallback_sell": 10},
    {"item_id": 2871, "item_name": "Heavy Sharpening Stone", "category": "Consumable", "profession": "Blacksmithing", "fallback_sell": 25},
    {"item_id": 7964, "item_name": "Solid Sharpening Stone", "category": "Consumable", "profession": "Blacksmithing", "fallback_sell": 40},
    {"item_id": 12404, "item_name": "Dense Sharpening Stone", "category": "Consumable", "profession": "Blacksmithing", "fallback_sell": 75},
    {"item_id": 18262, "item_name": "Elemental Sharpening Stone", "category": "Consumable", "profession": "Blacksmithing", "fallback_sell": 1250},
    # Grinding Stones (2 - kept from initial schema)
    {"item_id": 7966, "item_name": "Solid Grinding Stone", "category": "Reagent", "profession": "Blacksmithing", "fallback_sell": 75},
    {"item_id": 12644, "item_name": "Dense Grinding Stone", "category": "Reagent", "profession": "Blacksmithing", "fallback_sell": 150},
]

# Bill of Materials (BOM) linking inputs to crafted outputs
RECIPES = [
    # (recipe_id, output_item_id, output_qty, reagent_item_id, reagent_qty, vendor_cost_copper)
    (1, 2840, 1, 2770, 1, 0),        # 1 Copper Ore -> 1 Copper Bar
    (2, 2841, 2, 2840, 1, 0),        # 1 Copper Bar (+ 1 Tin Bar) -> 2 Bronze Bars
    (3, 3575, 1, 2772, 1, 0),        # 1 Iron Ore -> 1 Iron Bar
    (4, 3859, 1, 3575, 1, 500),      # 1 Iron Bar + 1 Coal (5s vendor) -> 1 Steel Bar
    (5, 3860, 1, 3858, 1, 0),        # 1 Mithril Ore -> 1 Mithril Bar
    (6, 7966, 1, 7912, 4, 0),        # 4 Solid Stone -> 1 Solid Grinding Stone
    (7, 12644, 1, 12365, 4, 0),      # 4 Dense Stone -> 1 Dense Grinding Stone
    (8, 12404, 1, 12365, 1, 0),      # 1 Dense Stone -> 1 Dense Sharpening Stone
    (9, 3576, 1, 2771, 1, 0),        # 1 Tin Ore -> 1 Tin Bar
    (10, 2842, 1, 2775, 1, 0),       # 1 Silver Ore -> 1 Silver Bar
    (11, 3577, 1, 2776, 1, 0),       # 1 Gold Ore -> 1 Gold Bar
    (12, 6037, 1, 7911, 1, 0),       # 1 Truesilver Ore -> 1 Truesilver Bar
    (13, 11371, 1, 11370, 8, 0),     # 8 Dark Iron Ore -> 1 Dark Iron Bar
    (14, 12359, 1, 10620, 1, 0),     # 1 Thorium Ore -> 1 Thorium Bar
    (15, 251291, 1, 248815, 1, 0),   # 1 Heavy Thorium Ore -> 1 Heavy Thorium Bar
    (16, 2862, 1, 2835, 1, 0),       # 1 Rough Stone -> 1 Rough Sharpening Stone
    (17, 2863, 1, 2836, 1, 0),       # 1 Coarse Stone -> 1 Coarse Sharpening Stone
    (18, 2871, 1, 2838, 1, 0),       # 1 Heavy Stone -> 1 Heavy Sharpening Stone
    (19, 7964, 1, 7912, 1, 0),       # 1 Solid Stone -> 1 Solid Sharpening Stone
]


def get_access_token() -> str:
    """Return a cached OAuth2 token if valid, otherwise request a fresh 24h token."""
    if not CLIENT_ID or not CLIENT_SECRET or "PASTE_YOUR" in CLIENT_SECRET:
        raise RuntimeError("Missing BLIZZARD_CLIENT_ID or BLIZZARD_CLIENT_SECRET in .env")

    if TOKEN_CACHE_PATH.exists():
        cached = json.loads(TOKEN_CACHE_PATH.read_text(encoding="utf-8"))
        # Refresh 5 minutes early to avoid edge-of-expiration failures
        if time.time() < cached.get("expires_at", 0) - 300:
            return cached["access_token"]

    resp = requests.post(
        "https://oauth.battle.net/token",
        auth=(CLIENT_ID, CLIENT_SECRET),
        data={"grant_type": "client_credentials"},
        timeout=15,
    )
    resp.raise_for_status()
    payload = resp.json()

    token_data = {
        "access_token": payload["access_token"],
        "expires_at": time.time() + int(payload.get("expires_in", 86400)),
    }
    TOKEN_CACHE_PATH.write_text(json.dumps(token_data, indent=2), encoding="utf-8")
    return token_data["access_token"]


def fetch_vendor_sell_price(item_id: int, headers: dict, fallback: int) -> int:
    """Fetch exact NPC vendor sell_price in copper from Blizzard's static item API."""
    url = f"https://{REGION}.api.blizzard.com/data/wow/item/{item_id}"
    try:
        resp = requests.get(
            url,
            headers=headers,
            params={"namespace": STATIC_NAMESPACE, "locale": "en_US"},
            timeout=10,
        )
        if resp.ok:
            return int(resp.json().get("sell_price", fallback))
    except requests.RequestException:
        pass
    return fallback


def init_database(conn: sqlite3.Connection, headers: dict) -> None:
    """Create the 4-table star schema and seed lookup tables if not already present."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS dim_houses (
            house_id        INTEGER PRIMARY KEY,
            ruleset         TEXT NOT NULL,
            faction         TEXT NOT NULL,
            ah_cut_rate     REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS dim_items (
            item_id             INTEGER PRIMARY KEY,
            item_name           TEXT NOT NULL,
            category            TEXT NOT NULL,
            profession          TEXT NOT NULL,
            vendor_sell_copper  INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS dim_recipes (
            recipe_id           INTEGER PRIMARY KEY,
            output_item_id      INTEGER NOT NULL REFERENCES dim_items(item_id),
            output_qty          INTEGER NOT NULL DEFAULT 1,
            reagent_item_id     INTEGER NOT NULL REFERENCES dim_items(item_id),
            reagent_qty         INTEGER NOT NULL,
            vendor_cost_copper  INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS fact_auction_snapshots (
            snapshot_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            captured_at     TEXT NOT NULL,
            house_id        INTEGER NOT NULL REFERENCES dim_houses(house_id),
            auction_id      INTEGER NOT NULL,
            item_id         INTEGER NOT NULL REFERENCES dim_items(item_id),
            quantity        INTEGER NOT NULL,
            unit_price      INTEGER NOT NULL,
            time_left       TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_snapshots_item_house_time
            ON fact_auction_snapshots (house_id, item_id, captured_at);

        CREATE INDEX IF NOT EXISTS idx_snapshots_auction_time
            ON fact_auction_snapshots (house_id, auction_id, captured_at);
        """
    )

    # Seed dim_houses
    conn.executemany(
        "INSERT OR IGNORE INTO dim_houses (house_id, ruleset, faction, ah_cut_rate) VALUES (?, ?, ?, ?)",
        [(h["house_id"], h["ruleset"], h["faction"], h["ah_cut_rate"]) for h in HOUSES],
    )

    # Seed dim_items (only calls static item API for items not yet in DB)
    existing_ids = {row[0] for row in conn.execute("SELECT item_id FROM dim_items").fetchall()}
    for item in TRACKED_ITEMS:
        if item["item_id"] not in existing_ids:
            sell_price = fetch_vendor_sell_price(item["item_id"], headers, item["fallback_sell"])
            conn.execute(
                """
                INSERT INTO dim_items (item_id, item_name, category, profession, vendor_sell_copper)
                VALUES (?, ?, ?, ?, ?)
                """,
                (item["item_id"], item["item_name"], item["category"], item["profession"], sell_price),
            )

    # Seed dim_recipes
    conn.executemany(
        """
        INSERT OR IGNORE INTO dim_recipes
            (recipe_id, output_item_id, output_qty, reagent_item_id, reagent_qty, vendor_cost_copper)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        RECIPES,
    )
    conn.commit()


def format_wow_money(copper: int) -> str:
    """Format raw copper into readable WoW gold/silver/copper text."""
    gold, rem = divmod(copper, 10000)
    silver, cop = divmod(rem, 100)
    if gold > 0:
        return f"{gold}g {silver:02d}s {cop:02d}c"
    return f"{silver}s {cop:02d}c"


def collect_snapshot() -> None:
    token = get_access_token()
    headers = {"Authorization": f"Bearer {token}"}
    tracked_ids = {item["item_id"] for item in TRACKED_ITEMS}

    # Single shared UTC timestamp across all 3 houses in this run for clean SQL joins
    captured_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with sqlite3.connect(DB_PATH) as conn:
        init_database(conn, headers)

        print(f"\n=== Collecting EU PvP AH Snapshot ({captured_at}) ===")
        total_saved = 0

        for house in HOUSES:
            house_id = house["house_id"]
            faction = house["faction"]
            url = (
                f"https://{REGION}.api.blizzard.com/data/wow/ruleset/"
                f"{RULESET_ID}/auctions/{house_id}/commodities"
            )
            resp = requests.get(
                url,
                headers=headers,
                params={"namespace": DYNAMIC_NAMESPACE},
                timeout=30,
            )
            resp.raise_for_status()
            all_auctions = resp.json().get("auctions", [])

            rows_to_insert = [
                (
                    captured_at,
                    house_id,
                    a["id"],
                    a["item"]["id"],
                    a["quantity"],
                    a["unit_price"],
                    a.get("time_left", "UNKNOWN"),
                )
                for a in all_auctions
                if a.get("item", {}).get("id") in tracked_ids
            ]

            conn.executemany(
                """
                INSERT INTO fact_auction_snapshots
                    (captured_at, house_id, auction_id, item_id, quantity, unit_price, time_left)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows_to_insert,
            )
            total_saved += len(rows_to_insert)
            print(
                f"  {faction:<9} (House {house_id}): "
                f"{len(rows_to_insert):>4} tracked rows saved (from {len(all_auctions):,} total listings)"
            )

        conn.commit()
        print(f"\nDone! Saved {total_saved} total rows into {DB_PATH.name}.\n")

        # Quick preview of current lowest prices across all 3 houses
        preview_rows = conn.execute(
            """
            SELECT
                i.item_name,
                h.faction,
                MIN(f.unit_price) AS min_price,
                SUM(f.quantity)   AS total_qty
            FROM fact_auction_snapshots f
            JOIN dim_items  i ON f.item_id  = i.item_id
            JOIN dim_houses h ON f.house_id = h.house_id
            WHERE f.captured_at = ?
            GROUP BY i.item_name, h.faction
            ORDER BY i.item_id, h.house_id
            """,
            (captured_at,),
        ).fetchall()

        print(f"{'Item':<25} {'Faction':<10} {'Lowest Price':<14} {'Total Supply':>12}")
        print("-" * 65)
        for item_name, faction, min_price, total_qty in preview_rows:
            print(f"{item_name:<25} {faction:<10} {format_wow_money(min_price):<14} {total_qty:>12,}")


if __name__ == "__main__":
    collect_snapshot()