-- Query 1: Market Activity Overview by Snapshot & Faction
SELECT
    s.captured_at,
    h.faction,
    COUNT(*) AS total_listings,
    SUM(s.quantity) AS total_units,
    ROUND(SUM(s.quantity * s.unit_price) / 10000.0, 2) AS total_market_value_gold
FROM fact_auction_snapshots s
JOIN dim_houses h ON s.house_id = h.house_id
GROUP BY s.captured_at, h.faction
ORDER BY s.captured_at, h.faction;


-- Query 2: Risk-Free Vendor Arbitrage (Latest Snapshot)
WITH latest_snapshot AS (
    SELECT MAX(captured_at) AS max_time
    FROM fact_auction_snapshots
)
SELECT
    h.faction,
    i.item_name,
    s.quantity,
    ROUND(s.unit_price / 10000.0, 4) AS ah_unit_gold,
    ROUND(i.vendor_sell_copper / 10000.0, 4) AS vendor_unit_gold,
    ROUND(((i.vendor_sell_copper - s.unit_price) * s.quantity) / 10000.0, 4) AS guaranteed_profit_gold
FROM fact_auction_snapshots s
JOIN latest_snapshot ls ON s.captured_at = ls.max_time
JOIN dim_items i ON s.item_id = i.item_id
JOIN dim_houses h ON s.house_id = h.house_id
WHERE s.unit_price < i.vendor_sell_copper
ORDER BY guaranteed_profit_gold DESC
LIMIT 15;


-- Query 3: Top Profitable Crafting & Smelting Margins (Latest Snapshot)
WITH latest_prices AS (
    SELECT
        s.house_id,
        s.item_id,
        MIN(s.unit_price) AS min_price_copper,
        SUM(s.quantity) AS available_qty
    FROM fact_auction_snapshots s
    WHERE s.captured_at = (SELECT MAX(captured_at) FROM fact_auction_snapshots)
    GROUP BY s.house_id, s.item_id
)
SELECT
    h.faction,
    out_item.item_name AS crafted_item,
    reg_item.item_name AS reagent_item,
    r.reagent_qty,
    ROUND(((reg_p.min_price_copper * r.reagent_qty) + r.vendor_cost_copper) / 10000.0, 2) AS craft_cost_gold,
    ROUND((out_p.min_price_copper * r.output_qty) / 10000.0, 2) AS sell_price_gold,
    ROUND((
        (out_p.min_price_copper * r.output_qty * (1.0 - h.ah_cut_rate))
        - ((reg_p.min_price_copper * r.reagent_qty) + r.vendor_cost_copper)
    ) / 10000.0, 2) AS net_profit_gold,
    ROUND((
        (
            (out_p.min_price_copper * r.output_qty * (1.0 - h.ah_cut_rate))
            - ((reg_p.min_price_copper * r.reagent_qty) + r.vendor_cost_copper)
        ) * 100.0
    ) / ((reg_p.min_price_copper * r.reagent_qty) + r.vendor_cost_copper), 1) AS roi_pct
FROM dim_recipes r
JOIN dim_houses h ON h.faction IN ('Alliance', 'Horde')
JOIN dim_items out_item ON r.output_item_id = out_item.item_id
JOIN dim_items reg_item ON r.reagent_item_id = reg_item.item_id
JOIN latest_prices reg_p
    ON reg_p.item_id = r.reagent_item_id AND reg_p.house_id = h.house_id
JOIN latest_prices out_p
    ON out_p.item_id = r.output_item_id AND out_p.house_id = h.house_id
WHERE ((reg_p.min_price_copper * r.reagent_qty) + r.vendor_cost_copper) > 0
ORDER BY net_profit_gold DESC
LIMIT 15;


-- Query 4: Cross-Faction Price Spreads (Alliance vs. Horde, Latest Snapshot)
WITH latest_faction_prices AS (
    SELECT
        s.item_id,
        MIN(CASE WHEN h.faction = 'Alliance' THEN s.unit_price END) AS alliance_min,
        MIN(CASE WHEN h.faction = 'Horde' THEN s.unit_price END) AS horde_min,
        SUM(CASE WHEN h.faction = 'Alliance' THEN s.quantity ELSE 0 END) AS alliance_qty,
        SUM(CASE WHEN h.faction = 'Horde' THEN s.quantity ELSE 0 END) AS horde_qty
    FROM fact_auction_snapshots s
    JOIN dim_houses h ON s.house_id = h.house_id
    WHERE s.captured_at = (SELECT MAX(captured_at) FROM fact_auction_snapshots)
      AND h.faction IN ('Alliance', 'Horde')
    GROUP BY s.item_id
),
spreads AS (
    SELECT
        item_id,
        alliance_min,
        horde_min,
        CASE WHEN alliance_min < horde_min THEN alliance_min ELSE horde_min END AS low_price,
        CASE WHEN alliance_min > horde_min THEN alliance_min ELSE horde_min END AS high_price,
        CASE
            WHEN alliance_min < horde_min THEN 'Buy Alliance -> Sell Horde'
            ELSE 'Buy Horde -> Sell Alliance'
        END AS trade_direction
    FROM latest_faction_prices
    WHERE alliance_min IS NOT NULL
      AND horde_min IS NOT NULL
      AND alliance_qty >= 5
      AND horde_qty >= 5
)
SELECT
    i.item_name,
    i.category,
    ROUND(sp.alliance_min / 10000.0, 2) AS alliance_gold,
    ROUND(sp.horde_min / 10000.0, 2) AS horde_gold,
    sp.trade_direction,
    ROUND((sp.high_price - sp.low_price) / 10000.0, 2) AS gross_spread_gold,
    ROUND(((sp.high_price * 0.85) - sp.low_price) / 10000.0, 2) AS net_after_15pct_cut_gold
FROM spreads sp
JOIN dim_items i ON sp.item_id = i.item_id
ORDER BY net_after_15pct_cut_gold DESC
LIMIT 15;


-- Query 5: Biggest Floor-Price Swings Between Consecutive Snapshots (Window Function)
WITH snapshot_floors AS (
    SELECT
        s.captured_at,
        h.faction,
        i.item_name,
        MIN(s.unit_price) AS min_price_copper,
        SUM(s.quantity) AS total_qty
    FROM fact_auction_snapshots s
    JOIN dim_houses h ON s.house_id = h.house_id
    JOIN dim_items i ON s.item_id = i.item_id
    WHERE h.faction IN ('Alliance', 'Horde')
    GROUP BY s.captured_at, h.faction, i.item_name
    HAVING SUM(s.quantity) >= 10
),
price_changes AS (
    SELECT
        captured_at,
        faction,
        item_name,
        min_price_copper,
        LAG(min_price_copper) OVER (
            PARTITION BY faction, item_name
            ORDER BY captured_at
        ) AS prev_price_copper
    FROM snapshot_floors
)
SELECT
    captured_at,
    faction,
    item_name,
    ROUND(prev_price_copper / 10000.0, 2) AS prev_gold,
    ROUND(min_price_copper / 10000.0, 2) AS curr_gold,
    ROUND((min_price_copper - prev_price_copper) / 10000.0, 2) AS change_gold,
    ROUND(((min_price_copper - prev_price_copper) * 100.0) / prev_price_copper, 1) AS pct_change
FROM price_changes
WHERE prev_price_copper IS NOT NULL
  AND prev_price_copper > 0
ORDER BY ABS(pct_change) DESC
LIMIT 15;


-- Query 6: Most Liquid Markets & Price Volatility Across All Snapshots
WITH per_snapshot AS (
    SELECT
        s.captured_at,
        h.faction,
        i.item_name,
        i.category,
        MIN(s.unit_price) AS floor_price,
        SUM(s.quantity) AS snap_qty
    FROM fact_auction_snapshots s
    JOIN dim_houses h ON s.house_id = h.house_id
    JOIN dim_items i ON s.item_id = i.item_id
    WHERE h.faction IN ('Alliance', 'Horde')
    GROUP BY s.captured_at, h.faction, i.item_name, i.category
)
SELECT
    faction,
    item_name,
    category,
    COUNT(*) AS snapshots_seen,
    ROUND(AVG(snap_qty), 0) AS avg_units_available,
    ROUND(MIN(floor_price) / 10000.0, 2) AS min_floor_gold,
    ROUND(AVG(floor_price) / 10000.0, 2) AS avg_floor_gold,
    ROUND(MAX(floor_price) / 10000.0, 2) AS max_floor_gold,
    ROUND((MAX(floor_price) - MIN(floor_price)) / 10000.0, 2) AS price_range_gold
FROM per_snapshot
GROUP BY faction, item_name, category
ORDER BY avg_units_available DESC
LIMIT 15;