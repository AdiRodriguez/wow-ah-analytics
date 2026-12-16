import csv
import gzip
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()
CLIENT_ID = os.getenv("BLIZZARD_CLIENT_ID")
CLIENT_SECRET = os.getenv("BLIZZARD_CLIENT_SECRET")

BASE_DIR = Path(__file__).resolve().parent
TOKEN_CACHE_PATH = BASE_DIR / ".token_cache.json"

REGION = "eu"
RULESET_ID = 1
DYNAMIC_NAMESPACE = "dynamic-forever-eu"

HOUSES = [
    {"house_id": 110, "faction": "Alliance"},
    {"house_id": 113, "faction": "Horde"},
    {"house_id": 116, "faction": "Neutral"},
]

TRACKED_IDS = {
    # Ores (10)
    2770, 2771, 2775, 2772, 2776, 3858, 7911, 11370, 10620, 248815,
    # Bars (16)
    2840, 3576, 2841, 2842, 3575, 3577, 3859, 3860, 6037, 11371,
    12359, 12655, 12360, 251291, 249726, 251290,
    # Raw Stones (5)
    2835, 2836, 2838, 7912, 12365,
    # Sharpening & Grinding Stones (8)
    2862, 2863, 2871, 7964, 12404, 18262, 7966, 12644,
}


def get_access_token() -> str:
    if not CLIENT_ID or not CLIENT_SECRET:
        raise RuntimeError("Missing BLIZZARD_CLIENT_ID or BLIZZARD_CLIENT_SECRET")

    if TOKEN_CACHE_PATH.exists():
        cached = json.loads(TOKEN_CACHE_PATH.read_text(encoding="utf-8"))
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


def collect_to_gz() -> None:
    token = get_access_token()
    headers = {"Authorization": f"Bearer {token}"}

    now_utc = datetime.now(timezone.utc)
    captured_at = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    all_rows = []
    for house in HOUSES:
        house_id = house["house_id"]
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

        for a in resp.json().get("auctions", []):
            item_id = a.get("item", {}).get("id")
            if item_id in TRACKED_IDS:
                all_rows.append([
                    captured_at,
                    house_id,
                    a["id"],
                    item_id,
                    a["quantity"],
                    a["unit_price"],
                    a.get("time_left", "UNKNOWN"),
                ])

    date_folder = BASE_DIR / "data" / now_utc.strftime("%Y-%m-%d")
    date_folder.mkdir(parents=True, exist_ok=True)
    out_file = date_folder / f"{now_utc.strftime('%H-%M')}.csv.gz"

    with gzip.open(out_file, mode="wt", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["captured_at", "house_id", "auction_id", "item_id", "quantity", "unit_price", "time_left"])
        writer.writerows(all_rows)

    print(f"Saved {len(all_rows):,} rows to {out_file.relative_to(BASE_DIR)}")


if __name__ == "__main__":
    collect_to_gz()