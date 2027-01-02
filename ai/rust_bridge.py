"""Razor-thin FFI serializer bridging SamurAI's live runtime to Rust `samurai_core.dll` (ABI v5).

ZERO strategy or decision logic lives in this module. It solely:
  1. Loads declarative `ai.json` v2 personality profiles verbatim (Rust validates & clamps).
  2. Assembles live ruleset overlays (active UCP3 rebalancer JSON + live probed `KOSTEN` + prices).
  3. Projects L0-fair state from `(player, view, picture)` into Rust `MindInput` JSON (NO `tick`).
  4. Calls `samurai_core_decide_json` via `ai._native.decide_json` and returns Rust's JSON plan.
"""

from __future__ import annotations

import copy
import glob
import importlib.util
import json
import math
import os
import re
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PROFILE_PATH = os.path.join(HERE, "personalities", "champion", "ai.json")

# OpenSHC exact engine IDs (pure enum constants, zero gameplay tuning values)
BT_BARRACKS, BT_ENGINEERSGUILD, BT_TOWER3, BT_TOWER4, BT_TOWER5 = 9, 24, 76, 77, 78
BT_OXTETHER, BT_QUARRY, BT_WELL, BT_WATERPOT, BT_APOTHECARY = 4, 20, 27, 70, 23
RANGED_TYPES = frozenset((22, 23, 70, 72, 74, 76))
MELEE_TYPES = frozenset((24, 25, 26, 27, 28, 37, 71, 73, 75))
CAVALRY_TYPES = frozenset((28, 74))
SIEGE_TYPES = frozenset((39, 40, 41, 58, 59, 60, 61, 77))
GATE_TYPES = frozenset((45, 46))
TOWER_TYPES = frozenset((74, 75, 76, 77, 78))
FORT_TYPES = GATE_TYPES | TOWER_TYPES | frozenset((40, 41, 42))
FLAMMABLE_TYPES = frozenset(
    (1, 3, 8, 12, 13, 14, 15, 16, 17, 18, 19, 22, 26, 30, 31, 32, 33, 34, 35)
)

_REBAL_BUILDING_IDS = {
    "Hovel": 1,
    "Woodcutter hut": 3,
    "Ox tether": 4,
    "Iron mine": 5,
    "Pitch rig": 6,
    "Hunters hut": 7,
    "Mercenary post": 8,
    "Barracks": 9,
    "Stockpile": 10,
    "Armory": 11,
    "Fletcher": 12,
    "Blacksmith": 13,
    "Poleturner": 14,
    "Armourer": 15,
    "Tanner": 16,
    "Bakery": 17,
    "Brewery": 18,
    "Granary": 19,
    "Quarry": 20,
    "Inn": 22,
    "Apothecary": 23,
    "Engineers guild": 24,
    "Tunnelers guild": 25,
    "Marketplace": 26,
    "Well": 27,
    "Oil smelter": 28,
    "Wheat farm": 30,
    "Hop farm": 31,
    "Apple farm": 32,
    "Dairy farm": 33,
    "Mill": 34,
    "Stables": 35,
    "Chapel": 36,
    "Church": 37,
    "Cathedral": 38,
    "Large gatehouse": 45,
    "Small gatehouse": 46,
    "Drawbridge": 49,
    "Fire ballista": 54,
    "Gallows": 62,
    "Stocks": 63,
    "Maypole": 65,
    "Garden": 66,
    "Killing pit": 67,
    "Pitch ditch": 68,
    "Water pot": 70,
    "Tower one": 74,
    "Tower two": 75,
    "Tower three": 76,
    "Tower four": 77,
    "Tower five": 78,
    "Catapult": 80,
    "Trebuchet": 81,
    "Battering ram": 82,
    "Siege tower": 83,
    "Portable shield": 84,
    "Mangonel": 86,
    "Tower Ballista": 87,
    "Tower ballista": 87,
    "Cesspit": 91,
}
_REBAL_RESOURCE_IDS = {
    "Wood": 2,
    "Hop": 3,
    "Hops": 3,
    "Stone": 4,
    "Iron": 6,
    "Pitch": 7,
    "Wheat": 9,
    "Bread": 10,
    "Cheese": 11,
    "Meat": 12,
    "Fruit": 13,
    "Apple": 13,
    "Apples": 13,
    "Beer": 14,
    "Ale": 14,
    "Flour": 16,
    "Bow": 17,
    "Xbow": 18,
    "Crossbow": 18,
    "Spear": 19,
    "Pike": 20,
    "Mace": 21,
    "Sword": 22,
    "Leather": 23,
    "Armor": 24,
    "IronArmor": 24,
}
_SELECTOR_RE = re.compile(
    r"balance_config_file_selector:\s*\r?\n\s*contents:\s*\r?\n\s*value:\s*[\"']?([^\"'\r\n]+)[\"']?",
    re.MULTILINE,
)
_LOCAL_MODS: dict[str, Any] = {}


def _load_local(key: str, *parts: str) -> Any:
    if key not in _LOCAL_MODS:
        spec = importlib.util.spec_from_file_location(key, os.path.join(HERE, *parts))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _LOCAL_MODS[key] = mod
    return _LOCAL_MODS[key]


def _native():
    return _load_local("samurai_rust_native", "_native.py")


def _units_table():
    return _load_local("samurai_rust_units", "brain", "units.py").UNITS


def load_profile_json(path: str | None = None) -> dict[str, Any]:
    """Load declarative `ai.json` v2 verbatim; Rust validates and clamps all fields."""
    target = path if path is not None else DEFAULT_PROFILE_PATH
    if not target or not os.path.isfile(target):
        if path is not None:
            raise FileNotFoundError(f"Profile JSON not found: {path}")
        return {}
    with open(target, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Profile JSON must be an object: {target}")
    return data


def _find_rebalancer_json(base_dir: str) -> str | None:
    for rel in ("ucp-config.yml", os.path.join("ucp", "ucp-config.yml")):
        cfg_path = os.path.join(base_dir, rel)
        if not os.path.isfile(cfg_path):
            continue
        try:
            text = open(cfg_path, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        match = _SELECTOR_RE.search(text)
        if not match:
            continue
        sel = match.group(1).strip()
        if not sel:
            continue
        pattern = sel if os.path.isabs(sel) else os.path.join(base_dir, sel)
        for hit in sorted(glob.glob(pattern)):
            if os.path.isfile(hit):
                return hit
    return None


def extract_live_rules_overlay(
    base_dir: str | None = None,
    kosten: dict[Any, Any] | None = None,
    sell_prices: dict[Any, Any] | None = None,
    buy_prices: dict[Any, Any] | None = None,
    preset_path: str | None = None,
    *,
    prices_are_lot5: bool = True,
) -> dict[str, Any]:
    """Build a `LiveRuleset` JSON overlay from active rebalancer JSON + live probed game tables."""
    overlay: dict[str, Any] = {}
    json_path = preset_path if preset_path and os.path.isfile(preset_path) else None
    if json_path is None and base_dir:
        json_path = _find_rebalancer_json(base_dir)
    if json_path:
        with open(json_path, encoding="utf-8") as fh:
            loaded = json.load(fh)
        if isinstance(loaded, dict):
            overlay = copy.deepcopy(loaded)

    if kosten:
        bc: dict[str, Any] = dict(overlay.get("building_costs") or {})
        probed_bts: set[int] = set()
        for raw_bt, cost in kosten.items():
            try:
                bt = int(raw_bt)
            except (TypeError, ValueError):
                continue
            if isinstance(cost, dict):
                bc[str(bt)] = {
                    k: int(cost.get(k, 0)) for k in ("wood", "stone", "iron", "pitch", "gold")
                }
            elif isinstance(cost, (list, tuple)) and len(cost) >= 5:
                bc[str(bt)] = [int(v) for v in cost[:5]]
            else:
                continue
            probed_bts.add(bt)
        if bc:
            overlay["building_costs"] = bc
        if probed_bts and isinstance(overlay.get("buildings"), dict):
            for name, entry in overlay["buildings"].items():
                if isinstance(entry, dict) and _REBAL_BUILDING_IDS.get(name) in probed_bts:
                    entry.pop("cost", None)

    buy_key = "market_buy_lot5" if prices_are_lot5 else "market_buy"
    sell_key = "market_sell_lot5" if prices_are_lot5 else "market_sell"
    probed: dict[str, set[int]] = {"buy": set(), "sell": set()}
    for tag, key, src in (("buy", buy_key, buy_prices), ("sell", sell_key, sell_prices)):
        if not src:
            continue
        tbl = dict(overlay.get(key) or {})
        for raw_rt, val in src.items():
            try:
                rt = int(raw_rt)
                tbl[str(rt)] = float(val)
                probed[tag].add(rt)
            except (TypeError, ValueError):
                continue
        if tbl:
            overlay[key] = tbl
    if (probed["buy"] or probed["sell"]) and isinstance(overlay.get("resources"), dict):
        for name, entry in overlay["resources"].items():
            rt = _REBAL_RESOURCE_IDS.get(name)
            if isinstance(entry, dict) and rt is not None:
                if rt in probed["buy"]:
                    entry.pop("buy", None)
                if rt in probed["sell"]:
                    entry.pop("sell", None)
    return overlay


def own_gates(listed: dict[str, Any] | None, slot: int) -> list[tuple[int, int, tuple[int, int]]]:
    """Deterministically ordered `[(number, uid, (x, y)), ...]` of `slot`'s standing gatehouses."""
    cols = (listed or {}).get("columns") or ()
    if not all(c in cols for c in ("number", "owner", "type", "x", "y")):
        return []
    i_nr, i_ow, i_tp, i_x, i_y = (cols.index(c) for c in ("number", "owner", "type", "x", "y"))
    i_uid = cols.index("uid") if "uid" in cols else None
    gates = [
        (int(r[i_nr]), int(r[i_uid]) if i_uid is not None else 0, (int(r[i_x]), int(r[i_y])))
        for r in (listed.get("rows") or ())
        if r[i_ow] == slot and r[i_tp] in GATE_TYPES
    ]
    return sorted(gates, key=lambda g: g[0])


def _dist(a: tuple[int, int], b: tuple[int, int]) -> float:
    return float(max(abs(a[0] - b[0]), abs(a[1] - b[1])))


def _hist_pairs(counts: dict[int, int]) -> list[list[int]]:
    return [[int(k), int(v)] for k, v in sorted(counts.items()) if int(v) > 0]


def _unit_speed(unit_type: int) -> float:
    spec = _units_table().get(unit_type)
    return (100.0 / float(spec.pace)) if spec and spec.pace and spec.pace > 0 else 4.0


def _infer_fear_level(her: dict[str, Any], rules_overlay: dict[str, Any] | None) -> int:
    pop_fear = int(her.get("pop_fear", 0))
    table = (rules_overlay or {}).get("fear_factor", {}).get("popularity_table")
    if isinstance(table, list) and len(table) == 11:
        return min(range(11), key=lambda i: abs(int(table[i]) - pop_fear)) - 5
    return max(-5, min(5, round(pop_fear / 25.0)))


def build_mind_input(
    player: Any,
    view: dict[str, Any],
    picture: dict[str, Any],
    *,
    rules_overlay: dict[str, Any] | None = None,
    profile_dict: dict[str, Any] | None = None,
    deterministic: bool = False,
) -> dict[str, Any]:
    """Project L0-fair live game state into Rust `MindInput` JSON (strictly NO `tick` key)."""
    slot = int(picture.get("me", getattr(player, "slot", 0) or 0))
    bld, goods, units = (
        picture.get("buildings") or {},
        picture.get("goods") or {},
        picture.get("units") or {},
    )
    machines, keeps = picture.get("machines") or {}, picture.get("keeps") or {}
    hostile, hostile_kinds = picture.get("hostile") or {}, picture.get("hostile_kinds") or {}
    home = picture.get("home") or getattr(player, "home", None) or (0, 0)
    listed = picture.get("listed")
    her_view = next((p for p in view.get("players") or () if p.get("slot") == slot), {})

    waiting_p = picture.get("waiting_peasants")
    raw_peasants = int(waiting_p if waiting_p is not None else picture.get("idle_peasants", 0))
    open_jobs = int(getattr(player, "open_jobs_cached", 0) or 0)
    own_turrets, own_sq, own_rd = int(bld.get(76, 0)), int(bld.get(77, 0)), int(bld.get(78, 0))
    own_towers = own_turrets + own_sq + own_rd
    enemies_alive = [e for e in (picture.get("enemies") or ()) if e in keeps]
    own_combat = {
        ut: int(c)
        for ut, c in units.items()
        if (ut in MELEE_TYPES or ut in RANGED_TYPES) and int(c) > 0
    }
    active_hostiles = max(
        sum((picture.get("approaching") or {}).values()),
        len((picture.get("threats") or {}).get(slot, ())),
    )
    threat_ratio = (
        (active_hostiles / max(1.0, float(sum(own_combat.values()))))
        if active_hostiles > 0
        else 0.0
    )

    def _own_u(ut: int) -> int:
        c = sum(1 for k, _ in machines.values() if k == ut) if machines else 0
        return c or int(units.get(ut, 0))

    shop_ways = list((getattr(player, "shop_ways", None) or {}).values())
    avg_stock = (sum(w[0] for w in shop_ways) / len(shop_ways)) if shop_ways else 8.0
    avg_armory = (sum(w[1] for w in shop_ways) / len(shop_ways)) if shop_ways else 8.0
    prev_castle = (getattr(player, "rust_plan", None) or {}).get("castle") or {}
    planned_more = len(player.towers.next) if getattr(player, "towers", None) else 0
    prev_planned = int(prev_castle.get("target_defense_turrets", 0)) + int(
        prev_castle.get("target_heavy_towers", 0)
    )
    ring_work = getattr(player, "ring_work", None)
    active_cats, active_trebs = _own_u(39), _own_u(40)
    depot_pos = getattr(player, "depot_at", None) or home

    # Project listed rows once for own quarries (#83) and enemy buildings (#395/#102/#122/#414)
    own_quarry_dists: list[float] = []
    enemy_blds: dict[int, dict[str, int]] = {}
    enemy_raw_blds: list[tuple[int, int, int, tuple[int, int]]] = []
    enemy_ox_by_owner: dict[int, list[tuple[int, int]]] = {}
    enemy_towers_pos: dict[int, list[tuple[int, int]]] = {}
    cols = (listed or {}).get("columns") or ()
    if listed and all(c in cols for c in ("number", "owner", "type", "x", "y")):
        i_nr, i_ow, i_tp, i_x, i_y = (cols.index(c) for c in ("number", "owner", "type", "x", "y"))
        for row in listed.get("rows") or ():
            nr, ow, tp, bx, by = (
                int(row[i_nr]),
                int(row[i_ow]),
                int(row[i_tp]),
                int(row[i_x]),
                int(row[i_y]),
            )
            if ow == slot and tp == BT_QUARRY:
                own_quarry_dists.append(_dist((bx, by), depot_pos))
            elif ow in enemies_alive:
                rec = enemy_blds.setdefault(ow, {"towers": 0, "gates": 0, "walls": 0, "eco": 0})
                if tp in TOWER_TYPES:
                    rec["towers"] += 1
                    enemy_towers_pos.setdefault(ow, []).append((bx, by))
                elif tp in GATE_TYPES:
                    rec["gates"] += 1
                elif tp not in FORT_TYPES:
                    rec["eco"] += 1
                if tp == BT_OXTETHER:
                    enemy_ox_by_owner.setdefault(ow, []).append((bx, by))
                if tp not in FORT_TYPES:
                    enemy_raw_blds.append((nr, ow, tp, (bx, by)))

    all_listed_enemies = list(picture.get("enemies") or ())
    elim_cnt = max(
        int(picture.get("gone", 0) or 0), sum(1 for e in all_listed_enemies if e not in keeps)
    )
    buying_ale = bool((getattr(player, "bought", None) or {}).get(14, 0) > 0) or bool(
        bld.get(22, 0) and bld.get(26, 0) and not bld.get(18, 0) and not bld.get(31, 0)
    )

    eco = {
        "gold": int(picture.get("gold", 0)),
        "wood": int(picture.get("wood", 0)),
        "stone": int(picture.get("stone", 0)),
        "iron": int(goods.get(6, 0)),
        "pitch": int(goods.get(7, 0)),
        "population": int(picture.get("population", her_view.get("population", 8))),
        "housing": int(picture.get("housing", her_view.get("housing", 8))),
        "free_peasants": max(0, raw_peasants - open_jobs),
        "open_jobs": open_jobs,
        "popularity": float(picture.get("popularity", 100.0)),
        "has_granary": bool(bld.get(19, 0)),
        "has_market": bool(bld.get(26, 0)),
        "has_barracks": bool(bld.get(9, 0)),
        "has_armoury": bool(bld.get(11, 0)),
        "has_merc_post": bool(bld.get(8, 0)),
        "has_stables": bool(bld.get(35, 0)),
        "has_engineers_guild": bool(bld.get(24, 0)),
        "standing_woodcutters": int(bld.get(3, 0)),
        "standing_quarries": int(bld.get(20, 0)),
        "standing_iron_mines": int(bld.get(5, 0)),
        "standing_fletchers": int(bld.get(12, 0)),
        "standing_blacksmiths": int(bld.get(13, 0)),
        "standing_armourers": int(bld.get(15, 0)),
        "standing_poleturners": int(bld.get(14, 0)),
        "standing_tanners": int(bld.get(16, 0)),
        "weapon_stock": [int(goods.get(rt, 0)) for rt in range(17, 25)],
        "own_towers": own_towers,
        "planned_towers": max(own_towers + planned_more, prev_planned),
        "enemy_count": len(enemies_alive),
        "active_combat_threat_ratio": round(threat_ratio, 4),
        "monthly_income": round(
            float(player.income() * 800.0) if hasattr(player, "income") else 0.0, 2
        ),
        "uncovered_threat_gold": float(getattr(player, "chest_seen", 0) or 0),
        "planned_wall_stone": int(math.ceil(ring_work.keep.get("stone", 0))) if ring_work else 0,
        "planned_tower_bt": int(prev_castle.get("preferred_heavy_tower_bt", BT_TOWER4)),
        "active_siege_engines": active_cats + active_trebs,
        "standing_dairy_farms": int(bld.get(33, 0)),
        "avg_shop_walk_stock": round(avg_stock, 2),
        "avg_shop_walk_armory": round(avg_armory, 2),
        "quarry_walk_distances": own_quarry_dists,
        "standing_ox_tethers": int(bld.get(BT_OXTETHER, 0)),
        "standing_inns": int(bld.get(22, 0)),
        "buying_ale": buying_ale,
        "eliminated_enemy_count": elim_cnt,
        "freed_rich_deposits": list(picture.get("freed_rich_deposits") or ()),
        "food_ration_level": int(picture.get("rations", 2)),
    }

    food_brought = getattr(player, "food_brought", None)
    tax_rations = {
        "food_stock": int(picture.get("food", 0)),
        "food_produced_monthly": float(
            food_brought if food_brought is not None else picture.get("food", 0)
        ),
        "other_weekly_pop_change": int(
            round(
                (picture.get("weekly_change_without_tax", 0.0) - picture.get("food_part", 0.0))
                * 100.0
            )
        ),
        "growing": bool(getattr(player, "growing", True)),
        "use_ai_food_discount": False,
    }

    obs_enemy: dict[int, int] = {}
    for ut in hostile_kinds.values():
        obs_enemy[ut] = obs_enemy.get(ut, 0) + 1
    if not obs_enemy:
        for src in (picture.get("defence_kinds") or {}, picture.get("field_kinds") or {}):
            for counts in src.values():
                for ut, cnt in counts.items():
                    obs_enemy[ut] = obs_enemy.get(ut, 0) + int(cnt)

    strip = getattr(getattr(getattr(player, "mason", None), "ring", None), "strip", ())
    total_moat = len(strip)
    uncov_moat = (
        len(player.towers.bare([(c % 404 - 2, c // 404 - 2) for c in strip]))
        if getattr(player, "towers", None) is not None and total_moat
        else total_moat
    )

    gate_threats = []
    for _nr, _uid, gtile in own_gates(listed, slot):
        if hostile:
            near_nr = min(hostile, key=lambda n: _dist(hostile[n], gtile))
            gdist = _dist(hostile[near_nr], gtile)
            max_spd = max(
                (
                    _unit_speed(hostile_kinds.get(n, 27))
                    for n, pos in hostile.items()
                    if _dist(pos, gtile) <= gdist + 15.0
                ),
                default=_unit_speed(hostile_kinds.get(near_nr, 27)),
            )
            gate_threats.append({"distance": gdist, "max_enemy_speed": round(max_spd, 3)})
        else:
            gate_threats.append({"distance": 1e6, "max_enemy_speed": 0.0})

    castle = {
        "own_defense_turrets": own_turrets,
        "own_square_towers": own_sq,
        "own_round_towers": own_rd,
        "uncovered_moat_tiles": uncov_moat,
        "total_moat_tiles": total_moat,
        "enemy_siege_engines": sum(c for ut, c in obs_enemy.items() if ut in SIEGE_TYPES),
        "enemy_ranged_count": sum(c for ut, c in obs_enemy.items() if ut in RANGED_TYPES),
        "enemy_melee_count": sum(c for ut, c in obs_enemy.items() if ut in MELEE_TYPES),
        "enemy_cavalry_count": sum(c for ut, c in obs_enemy.items() if ut in CAVALRY_TYPES),
        "mounted_ballistas": _own_u(61),
        "mounted_mangonels": _own_u(41),
        "gate_threat_distances": gate_threats,
        "damaged_fortification_count": 0,
        "nearest_enemy_distance": min((_dist(pos, home) for pos in hostile.values()), default=1e6),
    }

    lords_hp, lords_full = picture.get("lords_health") or {}, picture.get("lords_full") or {}
    def_kinds, fld_kinds = picture.get("defence_kinds") or {}, picture.get("field_kinds") or {}
    enemies_intel = []
    for e_slot in enemies_alive:
        vis: dict[int, int] = {}
        for src in (def_kinds.get(e_slot) or {}, fld_kinds.get(e_slot) or {}):
            for ut, cnt in src.items():
                vis[ut] = vis.get(ut, 0) + int(cnt)
        eb = enemy_blds.get(e_slot, {})
        hp_full = max(1.0, float(lords_full.get(e_slot, 150_000)))
        enemies_intel.append(
            {
                "player_id": int(e_slot),
                "is_ally": False,
                "is_alive": True,
                "is_active": True,
                "distance": _dist(home, keeps[e_slot]),
                "lord_hp_ratio": round(
                    max(0.0, min(1.0, float(lords_hp.get(e_slot, hp_full)) / hp_full)), 4
                ),
                "fortification_strength": round(
                    0.25 * eb.get("towers", 0) + 0.15 * eb.get("gates", 0), 3
                ),
                "visible_units": _hist_pairs(vis),
                "fear_factor": 0,
            }
        )

    # Project enemy buildings for Rust #395/#102/#122 scoring (bounded for <1ms FFI!)
    enemy_buildings_json = []
    for nr, ow, tp, pos in enemy_raw_blds[:24]:
        ox_pos = None
        if tp == BT_QUARRY and enemy_ox_by_owner.get(ow):
            near_ox = min(enemy_ox_by_owner[ow], key=lambda p: _dist(p, pos))
            if _dist(near_ox, pos) <= 18.0:
                ox_pos = [near_ox[0], near_ox[1]]
        adj_flam = sum(
            1
            for o_nr, o_ow, o_tp, o_pos in enemy_raw_blds
            if o_nr != nr and o_ow == ow and o_tp in FLAMMABLE_TYPES and _dist(o_pos, pos) <= 8.0
        )
        t_exp = sum(1.0 for tpos in enemy_towers_pos.get(ow, ()) if _dist(tpos, pos) <= 55.0)
        entry: dict[str, Any] = {
            "building_id": nr,
            "building_type": tp,
            "pos": [pos[0], pos[1]],
            "adjacent_flammable_count": adj_flam,
            "tower_fire_exposure": t_exp,
        }
        if ox_pos is not None:
            entry["ox_tether_pos"] = ox_pos
        enemy_buildings_json.append(entry)

    home_threats = [
        {
            "distance": _dist(
                (int((b.get("centre") or home)[0]), int((b.get("centre") or home)[1])), home
            ),
            "units": _hist_pairs(b.get("kinds") or {}),
        }
        for b in (picture.get("bands") or ())
        if b.get("comes") or b.get("at_her_keep")
    ]
    if not home_threats and (picture.get("threats") or {}).get(slot):
        tc: dict[int, int] = {}
        for u in picture["threats"][slot]:
            tc[u["type"]] = tc.get(u["type"], 0) + 1
        min_d = min(_dist((u["x"], u["y"]), home) for u in picture["threats"][slot])
        home_threats.append({"distance": min_d, "units": _hist_pairs(tc)})

    council = getattr(player, "council", None)
    out_nrs = set()
    for attr in ("strikes", "host", "riders"):
        out_nrs |= set(getattr(getattr(council, attr, None), "out", ()))
    own_garrison, own_assault = {}, {}
    for nr, ut in (picture.get("kinds") or {}).items():
        bucket = own_assault if nr in out_nrs else own_garrison
        bucket[ut] = bucket.get(ut, 0) + 1
    if not own_garrison and not own_assault:
        own_garrison = dict(own_combat)

    military = {
        "horses_available": max(0, int(bld.get(35, 0)) * 4 - int(units.get(28, 0))),
        "own_fear_factor": _infer_fear_level(her_view, rules_overlay),
        "own_units": _hist_pairs(own_combat),
        "own_garrison_units": _hist_pairs(own_garrison),
        "own_assault_units": _hist_pairs(own_assault),
        "observed_enemy_units": _hist_pairs(obs_enemy),
        "enemy_fortification_score": max(
            (e["fortification_strength"] for e in enemies_intel), default=0.0
        ),
        "enemies": enemies_intel,
        "current_target_id": int(getattr(player, "rust_target_slot", 0) or 0),
        "home_threats": home_threats,
        "enemy_exposed_workers": sum(
            1
            for ow, ut, pos in (picture.get("people") or {}).values()
            if ow in enemies_alive
            and ut not in MELEE_TYPES
            and ut not in RANGED_TYPES
            and ut != 55
            and _dist(pos, keeps[ow]) > 25.0
        ),
        "enemy_lord_exposed": any(
            _dist(pos, keeps[ow]) > 10.0
            for ow, pos in (picture.get("lord_tiles") or {}).items()
            if ow in keeps
        ),
        "gathered_assault_units": picture.get("gathered_assault_units") or _hist_pairs(own_assault),
        "target_has_closed_walls_and_moat": bool(
            picture.get("target_has_closed_walls_and_moat", False)
        ),
        "has_reachable_path_to_target": bool(picture.get("has_reachable_path_to_target", True)),
        "enemy_buildings": enemy_buildings_json,
        "approach_vectors": list(picture.get("approach_vectors") or ()),
    }

    primary_e = int(
        getattr(player, "rust_target_slot", 0) or (enemies_alive[0] if enemies_alive else 0)
    )
    pb = enemy_blds.get(primary_e, {})
    siege = {
        "standing_engineers": _own_u(30),
        "active_catapults": active_cats,
        "active_trebuchets": active_trebs,
        "active_shields": _own_u(60),
        "active_rams": _own_u(59),
        "own_ranged_count": sum(c for ut, c in own_combat.items() if ut in RANGED_TYPES),
        "own_assault_melee_count": sum(c for ut, c in own_combat.items() if ut in MELEE_TYPES),
        "enemy_towers": int(pb.get("towers", 0)),
        "enemy_walls": int(pb.get("walls", 0)),
        "enemy_gatehouses": int(pb.get("gates", 0)),
        "enemy_has_moat": bool(picture.get("enemy_has_moat", False)),
        "enemy_moat_tiles": int(picture.get("enemy_moat_tiles", 0)),
        "enemy_outer_eco_buildings": int(pb.get("eco", 0)),
        "enemy_tower_ballistas": int(obs_enemy.get(61, 0)),
        "enemy_ranged_on_walls": sum(
            c for ut, c in (def_kinds.get(primary_e) or {}).items() if ut in RANGED_TYPES
        ),
    }

    # Project L0-fair micro telemetry for Rust #403/#404/#415/#430 (bounded for <1ms FFI!)
    micro_friendly = list(picture.get("micro_friendly_units") or ())
    if not micro_friendly:
        pos_map = picture.get("positions") or {}
        kind_map = picture.get("kinds") or {}
        hp_map = picture.get("health") or {}
        fights_map = picture.get("fights") or {}
        u_tbl = _units_table()
        for nr, pos in list(pos_map.items())[:48]:
            ut = int(kind_map.get(nr, 0))
            if ut not in MELEE_TYPES and ut not in RANGED_TYPES and ut != 60:
                continue
            spec = u_tbl.get(ut)
            max_hp = float(spec.health) if spec and getattr(spec, "health", 0) else 10_000.0
            cur_hp = float(hp_map.get(nr, max_hp))
            micro_friendly.append(
                {
                    "unit_id": int(nr),
                    "unit_type": ut,
                    "pos": [int(pos[0]), int(pos[1])],
                    "hp": cur_hp,
                    "max_hp": max_hp,
                    "engaged_target_id": int(fights_map.get(nr, 0) or 0),
                    "ticks_since_last_shot": 0,
                    "on_fortification": False,
                    "is_shielded": False,
                }
            )

    micro_enemies = list(picture.get("micro_enemy_units") or ())
    if not micro_enemies:
        lord_tiles = picture.get("lord_tiles") or {}
        for ow, lpos in lord_tiles.items():
            if ow in enemies_alive:
                micro_enemies.append(
                    {
                        "unit_id": 9000 + int(ow),
                        "unit_type": 55,
                        "pos": [int(lpos[0]), int(lpos[1])],
                        "is_lord": True,
                        "is_worker": False,
                        "attacking_unit_id": 0,
                    }
                )
        for nr, pos in list(hostile.items())[:32]:
            ut = int(hostile_kinds.get(nr, 27))
            micro_enemies.append(
                {
                    "unit_id": int(nr),
                    "unit_type": ut,
                    "pos": [int(pos[0]), int(pos[1])],
                    "is_lord": ut == 55,
                    "is_worker": False,
                    "attacking_unit_id": 0,
                }
            )

    micro_hazards = list(picture.get("hazards") or ())
    flames = picture.get("flames") or ()
    plague_clouds = picture.get("plague_clouds") or ()
    for fx, fy in list(flames)[:24]:
        micro_hazards.append(
            {"kind": "fire", "pos": [int(fx), int(fy)], "radius": 1, "incoming_dps_100t": 0.0}
        )
    for px, py in list(plague_clouds)[:12]:
        micro_hazards.append(
            {
                "kind": "plague_cloud",
                "pos": [int(px), int(py)],
                "radius": 2,
                "incoming_dps_100t": 0.0,
            }
        )

    micro = {
        "own_buildings": sum(int(v) for v in bld.values()),
        "standing_wells": int(bld.get(BT_WELL, 0)),
        "standing_water_pots": int(bld.get(BT_WATERPOT, 0)),
        "standing_apothecaries": int(bld.get(BT_APOTHECARY, 0)),
        "active_fire_count": max(int(picture.get("active_fire_count", 0) or 0), len(flames)),
        "active_plague_clouds": max(
            int(picture.get("active_plague_clouds", 0) or 0), len(plague_clouds)
        ),
        "friendly_units": micro_friendly,
        "enemy_units": micro_enemies,
        "hazards": micro_hazards,
    }

    payload: dict[str, Any] = {
        "deterministic": bool(deterministic),
        "eco": eco,
        "tax_rations": tax_rations,
        "castle": castle,
        "military": military,
        "siege": siege,
        "micro": micro,
    }
    if rules_overlay:
        payload["rules"] = rules_overlay
    if profile_dict:
        payload["profile"] = profile_dict
    return payload


def decide(
    player: Any,
    view: dict[str, Any],
    picture: dict[str, Any],
    *,
    rules_overlay: dict[str, Any] | None = None,
    profile_dict: dict[str, Any] | None = None,
    deterministic: bool = False,
) -> dict[str, Any]:
    """Run Rust `samurai_core_decide_json` (ABI v5) on the projected live state and return its plan."""
    native = _native()
    info = native.readiness()
    if not info.get("ready"):
        raise RuntimeError(
            f"samurai_core.dll (ABI v{native.ABI_VERSION}) is required for Rust Mind but unavailable: {info.get('error')}"
        )
    payload = build_mind_input(
        player,
        view,
        picture,
        rules_overlay=rules_overlay,
        profile_dict=profile_dict,
        deterministic=deterministic,
    )
    decision = native.decide_json(payload)
    if not isinstance(decision, dict) or decision.get("abi_version") != native.ABI_VERSION:
        raise RuntimeError(f"Unexpected Rust decide_json response: {decision!r}")
    return decision
