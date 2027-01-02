#!/usr/bin/env python3
"""Fast, offline-capable Stronghold Crusader Knowledge Base CLI (OpenSHC + Wiki + UCP3).

Queries the OpenSHC-verified corpus (`docs/shc_corpus/`), `openshc-facts.v1.json`,
`shc-lexicon`, UCP3 Calendar modules, scraped community wiki articles, and live
`OpenSHC/src/OpenSHC` C++ source files in <200ms using Python stdlib only.

Usage:
    uv run python tools/shc_kb.py search <query>
    uv run python tools/shc_kb.py unit <name_or_id>
    uv run python tools/shc_kb.py building <name_or_id>
    uv run python tools/shc_kb.py mechanic <topic>
    uv run python tools/shc_kb.py openshc <symbol_or_regex>
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS_DIR = REPO_ROOT / "docs" / "shc_corpus"
DEFAULT_UCP_ROOT = REPO_ROOT.parent
DEFAULT_OPENSHC_DIR = DEFAULT_UCP_ROOT / "OpenSHC" / "src" / "OpenSHC"

UNIT_ALIASES: dict[str, int] = {
    "tunneler": 5,
    "tunneller": 5,
    "archer": 22,
    "euro archer": 22,
    "european archer": 22,
    "bowman": 22,
    "xbow": 23,
    "crossbow": 23,
    "crossbowman": 23,
    "crossbowmen": 23,
    "spear": 24,
    "spearman": 24,
    "spearmen": 24,
    "pike": 25,
    "pikeman": 25,
    "pikemen": 25,
    "mace": 26,
    "maceman": 26,
    "macemen": 26,
    "sword": 27,
    "swordsman": 27,
    "swordsmen": 27,
    "euro swordsman": 27,
    "european swordsman": 27,
    "knight": 28,
    "knights": 28,
    "ladder": 29,
    "ladderman": 29,
    "laddermen": 29,
    "engineer": 30,
    "engineers": 30,
    "eng": 30,
    "monk": 37,
    "fighting monk": 37,
    "catapult": 39,
    "cat": 39,
    "trebuchet": 40,
    "treb": 40,
    "mangonel": 41,
    "lord": 55,
    "king": 55,
    "siege tower": 58,
    "ram": 59,
    "battering ram": 59,
    "shield": 60,
    "portable shield": 60,
    "ballista": 61,
    "tower ballista": 61,
    "dog": 67,
    "war dog": 67,
    "arab archer": 70,
    "arabian archer": 70,
    "arabian bowman": 70,
    "arab bow": 70,
    "slave": 71,
    "slaves": 71,
    "slinger": 72,
    "slingers": 72,
    "assassin": 73,
    "assassins": 73,
    "horse archer": 74,
    "ha": 74,
    "arab horse archer": 74,
    "arabian horse archer": 74,
    "arab swordsman": 75,
    "arabian swordsman": 75,
    "arab sword": 75,
    "fire thrower": 76,
    "firethrower": 76,
    "grenadier": 76,
    "fire ballista": 77,
    "fireballista": 77,
    "fbal": 77,
}

BUILDING_ALIASES: dict[str, int] = {
    "hovel": 1,
    "house": 1,
    "woodcutter": 3,
    "woodcutter hut": 3,
    "ox": 4,
    "ox tether": 4,
    "iron": 5,
    "iron mine": 5,
    "mine": 5,
    "pitch": 6,
    "pitch rig": 6,
    "hunter": 7,
    "hunters hut": 7,
    "hunters post": 7,
    "merc": 8,
    "mercenary post": 8,
    "barracks": 9,
    "stockpile": 10,
    "armory": 11,
    "armoury": 11,
    "fletcher": 12,
    "blacksmith": 13,
    "poleturner": 14,
    "armourer": 15,
    "armorer": 15,
    "tanner": 16,
    "bakery": 17,
    "brewery": 18,
    "granary": 19,
    "quarry": 20,
    "inn": 22,
    "apothecary": 23,
    "healer": 23,
    "engineers guild": 24,
    "engineer guild": 24,
    "tunnelers guild": 25,
    "tunneler guild": 25,
    "market": 26,
    "marketplace": 26,
    "well": 27,
    "oil": 28,
    "oil smelter": 28,
    "wheat": 30,
    "wheat farm": 30,
    "hop": 31,
    "hops": 31,
    "hop farm": 31,
    "hops farm": 31,
    "apple": 32,
    "apple farm": 32,
    "apple orchard": 32,
    "orchard": 32,
    "dairy": 33,
    "dairy farm": 33,
    "mill": 34,
    "stables": 35,
    "stable": 35,
    "chapel": 36,
    "church": 37,
    "cathedral": 38,
    "keep": 41,
    "stone keep": 41,
    "large gatehouse": 45,
    "small gatehouse": 46,
    "gatehouse": 45,
    "drawbridge": 49,
    "gallows": 62,
    "stocks": 63,
    "maypole": 65,
    "garden": 66,
    "killing pit": 67,
    "pit": 67,
    "pitch ditch": 68,
    "water pot": 70,
    "lookout tower": 74,
    "tower 1": 74,
    "perimeter turret": 75,
    "perimeter tower": 75,
    "tower 2": 75,
    "defense turret": 76,
    "defense tower": 76,
    "tower 3": 76,
    "square tower": 77,
    "tower 4": 77,
    "round tower": 78,
    "tower 5": 78,
    "dog cage": 99,
    "dogs": 99,
    "caged war dogs": 99,
}

MECHANIC_ALIASES: dict[str, str] = {
    "fear": "fear",
    "fear factor": "fear",
    "good": "fear",
    "bad": "fear",
    "good things": "fear",
    "bad things": "fear",
    "productivity": "fear",
    "tax": "tax",
    "taxes": "tax",
    "taxation": "tax",
    "bribe": "tax",
    "food": "food",
    "rations": "food",
    "ration": "food",
    "variety": "food",
    "granary": "food",
    "ale": "ale",
    "beer": "ale",
    "inn": "ale",
    "inns": "ale",
    "religion": "religion",
    "church": "religion",
    "cathedral": "religion",
    "priest": "religion",
    "blessing": "religion",
    "popularity": "popularity",
    "crowding": "popularity",
    "peasant": "popularity",
    "spawn": "popularity",
    "mill": "mill",
    "miller": "mill",
    "flour": "mill",
    "bread": "mill",
    "bakery": "mill",
    "quarry": "quarry",
    "ox": "quarry",
    "stone": "quarry",
    "market": "market",
    "trade": "market",
    "buy": "market",
    "sell": "market",
    "siege": "siege",
    "ammo": "siege",
    "catapult": "siege",
    "trebuchet": "siege",
    "ballista": "siege",
    "mangonel": "siege",
    "height": "height",
    "elevation": "height",
    "scatter": "height",
    "range": "height",
    "projectile": "height",
    "arrow": "height",
    "brazier": "height",
    "moat": "moat",
    "moats": "moat",
    "dig": "moat",
    "tunneler": "tunneler",
    "tunneller": "tunneler",
    "tunnel": "tunneler",
    "assassin": "assassin",
    "assassins": "assassin",
    "stealth": "assassin",
    "climb": "assassin",
    "ladderman": "ladderman",
    "ladder": "ladderman",
    "ladders": "ladderman",
    "fire": "fire",
    "pitch": "fire",
    "well": "fire",
    "firefighter": "fire",
    "burn": "fire",
    "keep": "keep",
    "drip": "keep",
    "start": "keep",
    "lord": "keep",
    "scoring": "scoring",
    "score": "scoring",
    "kill": "scoring",
    "killmatrix": "scoring",
    "power": "scoring",
    "forest": "forest",
    "woodcutter": "forest",
    "woodcutters": "forest",
    "trees": "forest",
    "tree": "forest",
    "logging": "forest",
    "lumber": "forest",
    "saturation": "forest",
    "ring": "ring",
    "castle ring": "ring",
    "small ring": "ring",
    "enclose": "ring",
    "enclosure": "ring",
    "crenel": "ring",
    "merlon": "ring",
    "drawbridge": "ring",
    "gatehouse": "ring",
    "staging": "staging",
    "pace": "staging",
    "speed": "staging",
    "movement speed": "staging",
    "ticks per tile": "staging",
    "rally": "staging",
    "campaign staging": "staging",
    "arrival sync": "staging",
}

# Authoritative, OpenSHC-verified supplemental mechanic topics merged alongside
# `docs/shc_corpus/openshc_index.json` so `mechanic` and `search` expose them in <200ms.
BUILTIN_EXTRA_MECHANICS: dict[str, dict[str, Any]] = {
    "forest": {
        "title": "Woodcutter Tree-by-Tree Harvesting, Delivery & Forest Saturation",
        "openshc_files": [
            "Map/Units/UpdateWoodcutter.cpp",
            "Map/LandscapeState/findTree.cpp",
            "Map/Buildings/UpdateWoodcuttersHut.cpp",
            "Map/Units/ComputeGoodsProduced.cpp",
        ],
        "formulas": [
            "Tree selection (`LandscapeState::findTree` @ `0x004F3B90`): scans `1 <= treeID < maxTreeCount` for reachable adult trees (`stage < 4`, `state == 2`, adjacent tile within `|deltaH| <= 16` in same navigable area) and picks strictly smallest Chebyshev distance (`distanceHigh`), breaking ties by lowest `treeID`.",
            "Tree-by-tree log cycle (`UpdateWoodcutter.cpp` @ `0x0054C710`): fells and carries 1 log per trip until `hut.resources[RT_LOGS] >= 3` (`LOGS_A_ROUND = 3`), then saws all 3 logs into planks (`USWC_WORKING_6` -> `USWC_WORKING_5`) and hauls one plank batch to the stockpile (`24` ticks/tile each way = `48` ticks/tile round-trip; ~`233.7` ticks/log felling + ~`1396` ticks sawing/break).",
            "Delivered wood per round (`ComputeGoodsProduced` @ `0x00530D70`): `12 * (max(100, fear_prod) + 50_skirmish) / 100` -> Vanilla F0 = `18`, Vanilla F-5 = `24` (`200%`), Ascension F-5 = `27.6` (`230%`); positive fear adds worker breaks instead of reducing trip size below base.",
            "Forest saturation & marginal loss (`ai/brain/forest.py`): each extra woodcutter hut beyond local grove supply forces cutters onto farther trees (`+48 * walk_dist` ticks per log) and depletes finite trees earlier; evaluate per-hut marginal wood contribution (`Forest.marginal_estimates()` / `marginal_losses()`) before adding or demolishing huts.",
        ],
        "wiki_corrections": [
            "Woodcutters do NOT choose random trees or reserve a tree exclusively while walking: `findTree` deterministically targets the nearest reachable adult tree by Chebyshev distance, and tile collision (`unitOrderWhenOnSameTile != 0`) forces arriving cutters to re-step or abort back to the hut.",
            "Never hardcode `18` wood/round for all settings: `ComputeGoodsProduced` scales wood output with both skirmish `+50%` and negative fear (`-5` delivers `24` Vanilla / `27.6` Ascension).",
        ],
        "summary": "Woodcutters harvest tree-by-tree in deterministic Chebyshev order (3 logs per sawn plank batch, 48 ticks/tile round-trip). Avoid over-building huts on finite groves by tracking marginal delivery and saturation.",
    },
    "ring": {
        "title": "Early Small Castle Ring, Wall/Moat/Gate Rules & Assassin Moat-Filling",
        "openshc_files": [
            "Map/Units/UpdateAssassin.cpp",
            "Map/Units/UnitsState/isTribeAllAssassins.cpp",
            "Map/TileMapState/advanceMoatDigProgress.cpp",
            "Map/TileMapState/validateWallBuildPath.cpp",
            "Map/TileMapState/placeWalls.cpp",
        ],
        "formulas": [
            "Wall build reach from keep anchor (`ClickPlaceWall` `0x004819D0` / `0x00456FD0`): `45` (160), `50` (200), `60` (300), `70` (400-tile maps); walls cannot be placed within `7` orthogonal tiles of enemy buildings (`0x004A9200`), nor while any enemy is within `15` tiles or any unit stands on the drag.",
            "Wall costs & heights (`placeWalls` `0x00502F30`, `0x0041C190`): low wall `0.25` stone/tile (`+60` height), high wall `0.5` stone/tile (`+90`), crenel `0.5` stone/tile (`+68`, merlon blocks climbing onto that tile); small/large gatehouse = `10`/`20` stone (`5x5`), drawbridge = `10` wood (`5x5`); moats & drawbridges require ground height `<= 12` (`setTerrain` `0x00512940`).",
            "Early small ring doctrine (`ai/brain/ring.py`): wrap keep + granary (and nearby stone/iron when compact) with a low wall (`0.25` stone/tile) + `3-4` tile moat behind it (or double-wall with merloned crenels where elevation prevents digging) + one gatehouse with drawbridge.",
            "Assassin moat-filling (`UpdateAssassin.cpp:166-190` & `UpdateAssassin.cpp:743-747`): assassins given `UIT_DIG_MOAT` / `UIT_FILL_MOAT` (`unknownDigMoatOrWallAttackFlag1015 == 1015`) enter `US_DIG` and fill enemy moats (`4 -> 0`); line `743` explicitly checks `UIT_DIG_MOAT || UIT_FILL_MOAT` to break wall-climb idle and switch into moat-filling state. Climbing still requires a pure-assassin tribe (`isTribeAllAssassins`).",
            "Gatehouse auto-close vs stealthed assassins (`0x004224F0` / `0x00532BA0`): open gates close even before hidden assassins; without a drawbridge, an assassin climbs the shut gate on one tile before center (~`370` ticks exposed to keep/tower shooters).",
        ],
        "wiki_corrections": [
            "Wiki guides often omit that Assassins CAN fill enemy moats (`UpdateAssassin.cpp:166` and `UpdateAssassin.cpp:743` `UIT_FILL_MOAT`), though paying 60-70g per Assassin instead of 5-12g per Slave is only justified when no cheaper sappers can reach an undefended moat.",
            "A single low wall without a moat behind it or merloned double-wall behind it does NOT stop pure-assassin tribes; mixing even one non-assassin into the tribe disables wall climbing (`isTribeAllAssassins`).",
        ],
        "summary": "Build a compact early ring (low wall + 3-4 tile moat or crenelated double-wall + drawbridge gatehouse) to deny raids and assassin climbs; remember `UpdateAssassin.cpp:743` lets assassins fill moats on `UIT_FILL_MOAT` orders.",
    },
    "staging": {
        "title": "Per-Speed-Class Campaign Staging, Pace Ticks-per-Tile & Arrival Synchronization",
        "openshc_files": [
            "Map/Units/UnitsState/updateUnits.cpp",
            "Map/Units/UnitsState/calculateUnitMovementSpeed.cpp",
            "Globals/DAT_UnitPropertiesDefinedData.hpp",
        ],
        "formulas": [
            "Exact movement tick step (`updateUnits.cpp:558`): a unit advances `1/8` tile when `(moveTicks - lastMoveTick) > calculatedMovementSpeed + stateBasedSpeed + moveDelay`; flat-ground pace scales linearly with `(speed_level + 1)` (`~8 * (speed_level + 1)` ticks/tile).",
            "Canonical Vanilla speed classes (`UNIT_MOVEMENT_SPEED_ARRAY[80]`): speed `1` (~`10.7-16` ticks/tile: Knight, Horse Archer, Archer, Assassin, Slave, Slinger, Spearman, Maceman); speed `2` (~`24` ticks/tile: Crossbowman, Pikeman, Lord, Monk, Fire Thrower); speed `3` (~`32` ticks/tile: Arab Swordsman, Ram, Siege Tower); speed `4` (~`40` ticks/tile: European Swordsman); speed `5` (~`48` ticks/tile: Fire Ballista); speed `6` (~`56` ticks/tile: Catapult).",
            "Terrain & tribe penalties (`calculateUnitMovementSpeed.cpp` @ `0x0052F7E0`): uphill slope adds `+1` (`deltaH>=2`), `+3` (`>=4`), `+4` (`>=8`), `+5` (`>=12`); ford adds `+2`; marsh/moat adds `+3..+6`; mixed-type tribes without `freeUnitSpeeds` clamp faster members to the slowest tribe member (`isMatchingSpeed = true`).",
            "Combined-arms campaign staging gate (`ai/brain/army.py`): freeze the staging cohort (`staging_units`) when staging begins so late reinforcements do not shift release; stage at a `32`-tile standoff rally point (`_CAMPAIGN_STAGE_RADIUS = 16`) requiring readiness per distinct speed class (every speed tier reaches rally readiness, eliminating fast-majority early release) with no fixed `4500`-tick hard cap — relying on the `240`-tick per-moving-class no-progress watchdog (plus incoming fire / exposed lord overrides) for deadlock release across `240-300+` tile marches.",
        ],
        "wiki_corrections": [
            "In `UNIT_MOVEMENT_SPEED_ARRAY`, a LOWER `speed_level` means FASTER movement (`1` = fastest infantry/cavalry; `4` = slow Euro Swordsman; `6` = Catapult) because it is the tick delay threshold in `updateUnits.cpp:558`.",
            "Attacking without per-speed-class staging sends fast Horse Archers/Knights (~`10.7-16` ticks/tile) hundreds of ticks ahead of Arab/Euro Swordsmen (`32-40` ticks/tile); because SHC shooters fire at one target at a time, staggered waves eat full enemy volley DPS piecemeal.",
        ],
        "summary": "Unit march pace in SHC scales with `(speed_level + 1)` ticks per 1/8-tile step plus slope/ford/moat penalties. Synchronize mixed-speed armies at a standoff staging point sized by per-class pace ticks-per-tile so fast units never die piecemeal before slow melee/siege arrive.",
    },
}


def _load_mechanics(idx: dict[str, Any]) -> dict[str, dict[str, Any]]:
    merged = dict(idx.get("mechanics") or {})
    for key, entry in BUILTIN_EXTRA_MECHANICS.items():
        merged.setdefault(key, entry)
    return merged


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _format_wsipg(vec: list[int] | None) -> str:
    if not vec:
        return "none"
    labels = ("wood", "stone", "iron", "pitch", "gold")
    parts = [f"{v} {lbl}" for v, lbl in zip(vec, labels, strict=False) if v]
    return ", ".join(parts) if parts else "free (0)"


def _match_wiki_articles(
    wiki_data: dict[str, Any], needles: list[str], limit: int = 2
) -> list[dict]:
    articles = wiki_data.get("articles", [])
    scored: list[tuple[int, dict[str, Any]]] = []
    norm_needles = [_norm(n) for n in needles if n]
    for art in articles:
        tn = _norm(art.get("title", ""))
        score = 0
        for nd in norm_needles:
            if not nd:
                continue
            if tn == nd or tn.startswith(nd + " "):
                score = max(score, 100)
            elif nd in tn:
                score = max(score, 70)
        if score > 0:
            if art.get("source") == "stronghold_fandom":
                score += 5
            scored.append((score, art))
    scored.sort(key=lambda item: (-item[0], len(item[1].get("title", ""))))
    return [a for _, a in scored[:limit]]


def _token_score(tokens: list[str], phrase: str, title: str, body: str, boost: int = 0) -> int:
    tl = title.lower()
    bl = body.lower()
    score = 0
    if phrase == tl:
        score += 120
    elif phrase in tl:
        score += 75
    elif phrase in bl:
        score += 35

    title_hits = sum(1 for t in tokens if t in tl)
    body_hits = sum(1 for t in tokens if t in bl)
    all_hits = sum(1 for t in tokens if t in tl or t in bl)
    if all_hits == 0:
        return 0
    score += title_hits * 22 + body_hits * 6
    if len(tokens) > 1 and all_hits == len(tokens):
        score += 30
    return score + boost


def _extract_snippet(text: str, tokens: list[str], max_len: int = 200) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if len(clean) <= max_len:
        return clean
    low = clean.lower()
    pos = -1
    for t in tokens:
        idx = low.find(t)
        if idx != -1:
            pos = idx
            break
    if pos == -1 or pos < 40:
        return clean[:max_len].rstrip() + "..."
    start = max(0, pos - 40)
    snippet = clean[start : start + max_len].strip()
    return ("..." if start > 0 else "") + snippet + "..."


def cmd_search(
    query: str,
    corpus_dir: Path,
    limit: int = 12,
    as_json: bool = False,
) -> int:
    idx = _load_json(corpus_dir / "openshc_index.json")
    wiki = _load_json(corpus_dir / "wiki_articles.json")
    phrase = query.strip().lower()
    tokens = [t for t in re.split(r"[^a-z0-9_]+", phrase) if len(t) >= 2]
    if not tokens:
        tokens = [phrase] if phrase else []
    if not tokens:
        print("Error: empty search query.", file=sys.stderr)
        return 1

    results: list[dict[str, Any]] = []

    # 1. Curated C++-verified mechanics (highest authority over community wikis)
    for key, m in _load_mechanics(idx).items():
        body = " ".join(
            [m.get("summary", "")]
            + m.get("formulas", [])
            + m.get("wiki_corrections", [])
            + m.get("openshc_files", [])
        )
        mtitle = m.get("title", "")
        sc = _token_score(tokens, phrase, f"{key} {mtitle}", body, boost=55)
        if MECHANIC_ALIASES.get(_norm(phrase)) == key:
            sc += 50
        if sc > 0:
            prov = m["openshc_files"][0] if m.get("openshc_files") else "docs/shc_corpus"
            results.append(
                {
                    "score": sc,
                    "source": "mechanic",
                    "title": f"{key}: {m.get('title', '')}",
                    "provenance": f"OpenSHC/src/OpenSHC/{prov}",
                    "snippet": _extract_snippet(body, tokens),
                }
            )

    # 2. Units & Buildings
    for u in (idx.get("units") or {}).values():
        title = f"{u['name']} ({u['code_name']}={u['id']})"
        body = f"{u.get('role', '')} {' '.join(u.get('strong_vs', []))} {' '.join(u.get('weak_vs', []))} {u.get('update_file', '')}"
        sc = _token_score(tokens, phrase, title, body, boost=20)
        if sc > 0:
            v = u.get("vanilla", {})
            a = u.get("ascension", {})
            results.append(
                {
                    "score": sc,
                    "source": "unit",
                    "title": title,
                    "provenance": f"OpenSHC/src/OpenSHC/{u['update_file']}"
                    if u.get("update_file")
                    else "openshc_index.json#units",
                    "snippet": (
                        f"V: {v.get('gold_cost')}g HP={v.get('hp')} rng={v.get('range')} | "
                        f"A: {a.get('gold_cost')}g HP={a.get('hp')} rng={a.get('range')} | "
                        f"{u.get('role', '')[:110]}"
                    ),
                }
            )

    for b in (idx.get("buildings") or {}).values():
        title = f"{b['name']} ({b['code_name']}={b['id']})"
        body = f"{b.get('note', '')} {b.get('menu_mapper', '')} {' '.join(b.get('workers', []))} {b.get('update_file', '')}"
        sc = _token_score(tokens, phrase, title, body, boost=18)
        if sc > 0:
            results.append(
                {
                    "score": sc,
                    "source": "building",
                    "title": title,
                    "provenance": f"OpenSHC/src/OpenSHC/{b['update_file']}"
                    if b.get("update_file")
                    else "openshc_index.json#buildings",
                    "snippet": (
                        f"size={b.get('size_tiles')} h={b.get('height')} emp={b.get('employees')} | "
                        f"V: {_format_wsipg(b.get('vanilla', {}).get('cost_wsipg'))} | "
                        f"A: {_format_wsipg(b.get('ascension', {}).get('cost_wsipg'))}"
                    ),
                }
            )

    # 3. OpenSHC C++ symbols
    for sym in idx.get("openshc_symbols") or []:
        title = f"{sym['symbol']} ({sym.get('address', '')})"
        body = f"{sym['file']} {' '.join(sym.get('topics', []))}"
        sc = _token_score(tokens, phrase, title, body, boost=16)
        if sc > 0:
            results.append(
                {
                    "score": sc,
                    "source": "openshc_cpp",
                    "title": sym["symbol"],
                    "provenance": f"OpenSHC/src/OpenSHC/{sym['file']}:{sym['line']}"
                    + (f" ({sym['address']})" if sym.get("address") else ""),
                    "snippet": f"kind={sym['kind']} topics={','.join(sym.get('topics', []))}",
                }
            )

    # 4. Addresses & PlayerData offsets from openshc-facts.v1.json
    for group_name, mapping in (
        ("address", idx.get("addresses_shc_3bb0a8c1") or {}),
        ("player_offset", idx.get("player_data_offsets") or {}),
    ):
        for k, val in mapping.items():
            sc = _token_score(tokens, phrase, k, f"{group_name} {k} {hex(val)}", boost=14)
            if sc > 0:
                results.append(
                    {
                        "score": sc,
                        "source": "openshc_facts",
                        "title": f"{k} = {val} ({hex(val)})",
                        "provenance": "OpenSHC-Tools-AI/canonical/openshc-facts.v1.json",
                        "snippet": f"{group_name} in pinned SHC 1.41 HD binary (3BB0A8C1)",
                    }
                )

    # 5. UCP3 Calendar modules
    for mod in idx.get("ucp3_modules") or []:
        title = f"{mod['name']} v{mod['version']} ({mod['display_name']})"
        body = f"{mod.get('author', '')} {mod.get('description', '')}"
        sc = _token_score(tokens, phrase, title, body, boost=15)
        if sc > 0:
            results.append(
                {
                    "score": sc,
                    "source": "ucp3_module",
                    "title": title,
                    "provenance": mod.get("archive", ""),
                    "snippet": _extract_snippet(mod.get("description", ""), tokens),
                }
            )

    # 6. Corpus markdown cheat sheets
    for md in sorted(corpus_dir.glob("*.md")):
        txt = md.read_text(encoding="utf-8", errors="ignore")
        lines = txt.splitlines()
        heading = lines[0].lstrip("# ").strip() if lines else md.name
        sc = _token_score(tokens, phrase, f"{md.name} {heading}", txt, boost=18)
        if sc > 0:
            # Find best matching line number
            best_ln = 1
            for i, ln in enumerate(lines, 1):
                if any(t in ln.lower() for t in tokens):
                    best_ln = i
                    break
            results.append(
                {
                    "score": sc,
                    "source": "corpus_doc",
                    "title": heading,
                    "provenance": f"docs/shc_corpus/{md.name}:{best_ln}",
                    "snippet": _extract_snippet(lines[best_ln - 1] if lines else txt, tokens),
                }
            )

    # 7. Local docs (UCP-Wiki, UCP2-wiki, sourcehold-wiki, shc-lexicon)
    for doc in idx.get("local_docs") or []:
        body = f"{' '.join(doc.get('headings', []))} {doc.get('summary', '')} {doc.get('path', '')}"
        sc = _token_score(tokens, phrase, doc.get("title", ""), body, boost=8)
        if sc > 0:
            results.append(
                {
                    "score": sc,
                    "source": doc.get("source", "local_doc"),
                    "title": doc.get("title", ""),
                    "provenance": doc.get("path", ""),
                    "snippet": _extract_snippet(body, tokens),
                }
            )

    # 8. Scraped community Wiki articles
    for art in wiki.get("articles") or []:
        body = f"{art.get('summary', '')} {art.get('text', '')}"
        sc = _token_score(tokens, phrase, art.get("title", ""), body, boost=4)
        if sc > 0:
            results.append(
                {
                    "score": sc,
                    "source": art.get("source", "wiki"),
                    "title": art.get("title", ""),
                    "provenance": art.get("url", ""),
                    "snippet": _extract_snippet(art.get("text", ""), tokens),
                }
            )

    results.sort(key=lambda r: (-r["score"], r["source"], r["title"]))
    top = results[:limit]

    if as_json:
        print(json.dumps({"query": query, "total_matches": len(results), "results": top}, indent=2))
        return 0

    if not top:
        print(f"No matches found for {query!r}.")
        return 0

    print(f"Search {query!r}: showing {len(top)} of {len(results)} ranked hits")
    print("-" * 80)
    for i, r in enumerate(top, 1):
        print(f"{i:>2}. [{r['source']}] {r['title']}  (score={r['score']})")
        print(f"    ref: {r['provenance']}")
        if r["snippet"]:
            print(f"    {r['snippet']}")
    return 0


def _resolve_unit(units: dict[str, dict[str, Any]], query: str) -> dict[str, Any] | None:
    q = query.strip()
    if q.isdigit() and q in units:
        return units[q]
    qn = _norm(q)
    if qn in UNIT_ALIASES and str(UNIT_ALIASES[qn]) in units:
        return units[str(UNIT_ALIASES[qn])]
    for u in units.values():
        if _norm(u["code_name"]) == qn or _norm(u["name"]) == qn:
            return u
    # Substring fallback
    candidates = [
        u for u in units.values() if qn in _norm(u["name"]) or qn in _norm(u["code_name"])
    ]
    if candidates:
        candidates.sort(key=lambda x: len(x["name"]))
        return candidates[0]
    return None


def cmd_unit(query: str, corpus_dir: Path, as_json: bool = False) -> int:
    idx = _load_json(corpus_dir / "openshc_index.json")
    wiki = _load_json(corpus_dir / "wiki_articles.json")
    units = idx.get("units") or {}
    if query.strip().lower() == "list":
        rows = sorted(units.values(), key=lambda x: x["id"])
        if as_json:
            print(
                json.dumps(
                    [{"id": u["id"], "code_name": u["code_name"], "name": u["name"]} for u in rows],
                    indent=2,
                )
            )
            return 0
        for u in rows:
            print(f"  {u['id']:>2}  {u['code_name']:<20}  {u['name']}")
        return 0

    u = _resolve_unit(units, query)
    if not u:
        print(
            f"Unit not found: {query!r}. Try `unit list` to see all indexed units.", file=sys.stderr
        )
        return 1

    needles = [u["name"], u["name"].replace("European ", "").replace("Arabian ", "")]
    if u["id"] == 70:
        needles.append("Arabian bowman")
    wiki_hits = _match_wiki_articles(wiki, needles, limit=2)

    if as_json:
        print(
            json.dumps(
                {
                    "unit": u,
                    "wiki_refs": [
                        {"title": a["title"], "url": a["url"], "summary": a["summary"]}
                        for a in wiki_hits
                    ],
                },
                indent=2,
            )
        )
        return 0

    v = u["vanilla"]
    a = u["ascension"]
    print(f"=== UNIT: {u['name']} ({u['code_name']} = {u['id']}) ===")
    print(f"Recruit at : {u.get('recruit_at') or 'N/A'}")
    if u.get("weapons_required"):
        print(f"Weapons    : {', '.join(u['weapons_required'])}")
    if u.get("crew_engineers"):
        print(f"Crew       : {u['crew_engineers']} Engineers")
    if u.get("update_file"):
        print(f"OpenSHC C++: OpenSHC/src/OpenSHC/{u['update_file']}")
    print()
    print(f"{'Stat':<22} | {'Vanilla 1.41':<24} | {'Ascension 1.2.0':<24}")
    print("-" * 76)
    v_cost = (
        _format_wsipg(v.get("siege_cost_wsipg"))
        if v.get("siege_cost_wsipg")
        else f"{v.get('gold_cost')} gold"
    )
    a_cost = (
        _format_wsipg(a.get("siege_cost_wsipg"))
        if a.get("siege_cost_wsipg")
        else f"{a.get('gold_cost')} gold"
    )
    rows = [
        ("Cost", v_cost, a_cost),
        ("Base HP", str(v.get("hp")), str(a.get("hp"))),
        ("Arrow Dmg Taken", str(v.get("arrow_dmg_taken")), str(a.get("arrow_dmg_taken"))),
        ("Bolt Dmg Taken", str(v.get("bolt_dmg_taken")), str(a.get("bolt_dmg_taken"))),
        ("Stone Dmg Taken", str(v.get("stone_dmg_taken")), str(a.get("stone_dmg_taken"))),
        ("Range (tiles)", str(v.get("range")), str(a.get("range"))),
        ("Speed Level (low=fast)", str(v.get("speed_level")), str(a.get("speed_level"))),
        ("Shot Cycle (ticks)", str(v.get("shot_cycle_ticks")), str(v.get("shot_cycle_ticks"))),
        (
            "Bldg/Fort/Wall Dmg",
            f"{v.get('building_dmg')}/{v.get('fortification_dmg')}/{v.get('wall_dmg')}",
            f"{a.get('building_dmg')}/{a.get('fortification_dmg')}/{a.get('wall_dmg')}",
        ),
        ("Military Power", str(v.get("power_value")), str(a.get("power_value"))),
    ]
    for label, vv, av in rows:
        print(f"{label:<22} | {vv:<24} | {av:<24}")

    if v.get("melee_damage"):
        m_str = ", ".join(f"{k}={val}" for k, val in v["melee_damage"].items())
        print(f"\nVanilla Melee Dmg : {m_str}")
    if a.get("base_melee_override") is not None or a.get("melee_vs_lord") is not None:
        print(
            f"Ascension Melee   : base={a.get('base_melee_override')}, vs_lord={a.get('melee_vs_lord')}"
        )
    if u.get("role"):
        print(f"\nRole      : {u['role']}")
    if u.get("strong_vs"):
        print(f"Strong vs : {', '.join(u['strong_vs'])}")
    if u.get("weak_vs"):
        print(f"Weak vs   : {', '.join(u['weak_vs'])}")
    if wiki_hits:
        print("\nWiki Notes (cross-check against OpenSHC stats above!):")
        for art in wiki_hits:
            print(f"  - [{art['title']}] {art['url']}")
            print(f"    {art['summary'][:260]}")
    return 0


_RANGED_PROJECTILE_CLASS: dict[int, str] = {
    22: "arrow",  # UT_E_ARCHER
    70: "arrow",  # UT_A_ARCHER
    74: "arrow",  # UT_A_HARCHER
    23: "bolt",  # UT_E_XBOW
    72: "stone",  # UT_A_SLINGER
}

_MELEE_KEY_BY_DEFENDER_ID: dict[int, str] = {
    22: "vs_archer",
    70: "vs_archer",
    23: "vs_xbow",
    25: "vs_pike",
    27: "vs_sword",
    75: "vs_sword",
    55: "vs_lord",
    71: "vs_slave",
}


def _load_canonical_melee_matrix() -> tuple[tuple[int, ...], ...] | None:
    """Load exact 80x80 OpenSHC Vanilla melee matrix when available."""
    openshc_py = DEFAULT_UCP_ROOT / "OpenSHC-Tools-AI" / "python"
    if openshc_py.is_dir() and str(openshc_py) not in sys.path:
        sys.path.insert(0, str(openshc_py))
    try:
        from openshc_facts._melee_data import VANILLA_MELEE_MATRIX  # type: ignore[import-not-found]

        return VANILLA_MELEE_MATRIX
    except Exception:
        pass
    melee_json = DEFAULT_UCP_ROOT / "OpenSHC-Tools-AI" / "canonical" / "openshc-melee.v1.json"
    if melee_json.is_file():
        try:
            data = json.loads(melee_json.read_text(encoding="utf-8"))
            mat = data.get("melee_matrix")
            if isinstance(mat, list) and len(mat) == 80:
                return tuple(tuple(int(x) for x in row) for row in mat)
        except Exception:
            pass
    return None


def _melee_damage_between(
    attacker: dict[str, Any],
    defender: dict[str, Any],
    *,
    balance: str,
    vanilla_matrix: tuple[tuple[int, ...], ...] | None,
) -> int:
    aid = int(attacker["id"])
    did = int(defender["id"])
    if balance == "ascension":
        asc_a = attacker.get("ascension") or {}
        if did == 55 and asc_a.get("melee_vs_lord") is not None:
            return int(asc_a["melee_vs_lord"])
        if asc_a.get("base_melee_override") is not None:
            return int(asc_a["base_melee_override"])
    if (
        vanilla_matrix is not None
        and 0 <= aid < len(vanilla_matrix)
        and 0 <= did < len(vanilla_matrix[aid])
    ):
        return int(vanilla_matrix[aid][did])
    v_melee = (attacker.get("vanilla") or {}).get("melee_damage") or {}
    key = _MELEE_KEY_BY_DEFENDER_ID.get(did, "vs_archer")
    return int(v_melee.get(key, v_melee.get("vs_archer", 0) or 0))


def _ranged_damage_between(
    attacker: dict[str, Any],
    defender: dict[str, Any],
    *,
    balance: str,
) -> tuple[str | None, int | None]:
    proj = _RANGED_PROJECTILE_CLASS.get(int(attacker["id"]))
    if proj is None:
        return None, None
    def_stats = defender.get(balance) or {}
    field = {
        "arrow": "arrow_dmg_taken",
        "bolt": "bolt_dmg_taken",
        "stone": "stone_dmg_taken",
    }[proj]
    raw = def_stats.get(field)
    return proj, (int(raw) if isinstance(raw, int) else None)


def _compute_unit_comparison(
    ua: dict[str, Any],
    ub: dict[str, Any],
    *,
    vanilla_matrix: tuple[tuple[int, ...], ...] | None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "unit_a": {
            "id": ua["id"],
            "code_name": ua["code_name"],
            "name": ua["name"],
            "recruit_at": ua.get("recruit_at"),
            "weapons_required": list(ua.get("weapons_required") or []),
        },
        "unit_b": {
            "id": ub["id"],
            "code_name": ub["code_name"],
            "name": ub["name"],
            "recruit_at": ub.get("recruit_at"),
            "weapons_required": list(ub.get("weapons_required") or []),
        },
    }

    for bal in ("vanilla", "ascension"):
        sa = ua.get(bal) or {}
        sb = ub.get(bal) or {}
        cost_a = sa.get("gold_cost")
        cost_b = sb.get("gold_cost")
        hp_a = int(sa.get("hp") or 0)
        hp_b = int(sb.get("hp") or 0)
        # Shot cycle is identical across balances unless overridden in ascension stats
        cycle_a = sa.get("shot_cycle_ticks") or (ua.get("vanilla") or {}).get("shot_cycle_ticks")
        cycle_b = sb.get("shot_cycle_ticks") or (ub.get("vanilla") or {}).get("shot_cycle_ticks")
        range_a = sa.get("range")
        range_b = sb.get("range")

        melee_ab = _melee_damage_between(ua, ub, balance=bal, vanilla_matrix=vanilla_matrix)
        melee_ba = _melee_damage_between(ub, ua, balance=bal, vanilla_matrix=vanilla_matrix)
        hits_ab = math.ceil(hp_b / melee_ab) if melee_ab > 0 and hp_b > 0 else None
        hits_ba = math.ceil(hp_a / melee_ba) if melee_ba > 0 and hp_a > 0 else None
        if hits_ab is not None and hits_ba is not None:
            melee_winner = (
                ua["name"] if hits_ab < hits_ba else (ub["name"] if hits_ba < hits_ab else "tie")
            )
        else:
            melee_winner = None

        proj_a, rdmg_ab = _ranged_damage_between(ua, ub, balance=bal)
        proj_b, rdmg_ba = _ranged_damage_between(ub, ua, balance=bal)
        shots_ab = math.ceil(hp_b / rdmg_ab) if (rdmg_ab and rdmg_ab > 0 and hp_b > 0) else None
        shots_ba = math.ceil(hp_a / rdmg_ba) if (rdmg_ba and rdmg_ba > 0 and hp_a > 0) else None
        ttk_ab = (shots_ab * int(cycle_a)) if (shots_ab is not None and cycle_a) else None
        ttk_ba = (shots_ba * int(cycle_b)) if (shots_ba is not None and cycle_b) else None
        # DPS in damage per game-second (40 ticks = 1s at speed 40)
        dps_ab = (
            round(rdmg_ab * (40.0 / float(cycle_a)), 2)
            if (rdmg_ab is not None and cycle_a and int(cycle_a) > 0)
            else None
        )
        dps_ba = (
            round(rdmg_ba * (40.0 / float(cycle_b)), 2)
            if (rdmg_ba is not None and cycle_b and int(cycle_b) > 0)
            else None
        )

        eff_a = {
            "gold_cost": cost_a,
            "hp_per_gold": round(hp_a / float(cost_a), 2) if (cost_a and cost_a > 0) else None,
            "melee_dmg_vs_b_per_gold": (
                round(melee_ab / float(cost_a), 3) if (cost_a and cost_a > 0) else None
            ),
            "ranged_dps_vs_b": dps_ab,
            "ranged_dps_vs_b_per_gold": (
                round(dps_ab / float(cost_a), 3)
                if (dps_ab is not None and cost_a and cost_a > 0)
                else None
            ),
        }
        eff_b = {
            "gold_cost": cost_b,
            "hp_per_gold": round(hp_b / float(cost_b), 2) if (cost_b and cost_b > 0) else None,
            "melee_dmg_vs_a_per_gold": (
                round(melee_ba / float(cost_b), 3) if (cost_b and cost_b > 0) else None
            ),
            "ranged_dps_vs_a": dps_ba,
            "ranged_dps_vs_a_per_gold": (
                round(dps_ba / float(cost_b), 3)
                if (dps_ba is not None and cost_b and cost_b > 0)
                else None
            ),
        }

        out[bal] = {
            "stats": {
                "unit_a": {
                    "gold_cost": cost_a,
                    "hp": hp_a,
                    "speed_level": sa.get("speed_level"),
                    "range": range_a,
                    "shot_cycle_ticks": cycle_a,
                    "arrow_dmg_taken": sa.get("arrow_dmg_taken"),
                    "bolt_dmg_taken": sa.get("bolt_dmg_taken"),
                    "stone_dmg_taken": sa.get("stone_dmg_taken"),
                    "power_value": sa.get("power_value"),
                },
                "unit_b": {
                    "gold_cost": cost_b,
                    "hp": hp_b,
                    "speed_level": sb.get("speed_level"),
                    "range": range_b,
                    "shot_cycle_ticks": cycle_b,
                    "arrow_dmg_taken": sb.get("arrow_dmg_taken"),
                    "bolt_dmg_taken": sb.get("bolt_dmg_taken"),
                    "stone_dmg_taken": sb.get("stone_dmg_taken"),
                    "power_value": sb.get("power_value"),
                },
            },
            "efficiency": {"unit_a": eff_a, "unit_b": eff_b},
            "matchup": {
                "melee": {
                    "a_to_b_dmg": melee_ab,
                    "a_hits_to_kill_b": hits_ab,
                    "b_to_a_dmg": melee_ba,
                    "b_hits_to_kill_a": hits_ba,
                    "winner": melee_winner,
                },
                "ranged": {
                    "a_projectile": proj_a,
                    "a_to_b_dmg": rdmg_ab,
                    "a_shots_to_kill_b": shots_ab,
                    "a_ttk_ticks": ttk_ab,
                    "b_projectile": proj_b,
                    "b_to_a_dmg": rdmg_ba,
                    "b_shots_to_kill_a": shots_ba,
                    "b_ttk_ticks": ttk_ba,
                    "range_delta_a_minus_b": (
                        int(range_a) - int(range_b)
                        if (range_a is not None and range_b is not None)
                        else None
                    ),
                },
            },
        }
    return out


def cmd_compare(
    unit_a_query: str,
    unit_b_query: str,
    corpus_dir: Path,
    as_json: bool = False,
) -> int:
    idx = _load_json(corpus_dir / "openshc_index.json")
    units = idx.get("units") or {}
    ua = _resolve_unit(units, unit_a_query)
    if not ua:
        print(f"Unit not found: {unit_a_query!r}. Try `unit list`.", file=sys.stderr)
        return 1
    ub = _resolve_unit(units, unit_b_query)
    if not ub:
        print(f"Unit not found: {unit_b_query!r}. Try `unit list`.", file=sys.stderr)
        return 1

    vanilla_matrix = _load_canonical_melee_matrix()
    comp = _compute_unit_comparison(ua, ub, vanilla_matrix=vanilla_matrix)
    if as_json:
        print(json.dumps(comp, indent=2))
        return 0

    na = f"{ua['name']} ({ua['code_name']}={ua['id']})"
    nb = f"{ub['name']} ({ub['code_name']}={ub['id']})"
    print(f"=== UNIT COMPARISON: {na}  vs  {nb} ===")
    for bal_key, bal_title in (("vanilla", "Vanilla 1.41"), ("ascension", "Ascension 1.2.0")):
        sec = comp[bal_key]
        sa = sec["stats"]["unit_a"]
        sb = sec["stats"]["unit_b"]
        ea = sec["efficiency"]["unit_a"]
        eb = sec["efficiency"]["unit_b"]
        mm = sec["matchup"]["melee"]
        rm = sec["matchup"]["ranged"]
        print(f"\n[{bal_title}]")
        print(f"{'Metric':<26} | {ua['name']:<24} | {ub['name']:<24}")
        print("-" * 80)
        rows = [
            ("Gold Cost", f"{sa['gold_cost']}g", f"{sb['gold_cost']}g"),
            ("Base HP", str(sa["hp"]), str(sb["hp"])),
            ("HP / Gold", str(ea["hp_per_gold"]), str(eb["hp_per_gold"])),
            ("Speed Level (low=fast)", str(sa["speed_level"]), str(sb["speed_level"])),
            ("Range (tiles)", str(sa["range"]), str(sb["range"])),
            ("Shot Cycle (ticks)", str(sa["shot_cycle_ticks"]), str(sb["shot_cycle_ticks"])),
            (
                "Arrow/Bolt/Stone Taken",
                f"{sa['arrow_dmg_taken']}/{sa['bolt_dmg_taken']}/{sa['stone_dmg_taken']}",
                f"{sb['arrow_dmg_taken']}/{sb['bolt_dmg_taken']}/{sb['stone_dmg_taken']}",
            ),
            ("Melee Dmg vs Opp", str(mm["a_to_b_dmg"]), str(mm["b_to_a_dmg"])),
            ("Melee Hits to Kill", str(mm["a_hits_to_kill_b"]), str(mm["b_hits_to_kill_a"])),
            (
                "Melee Dmg/Gold vs Opp",
                str(ea["melee_dmg_vs_b_per_gold"]),
                str(eb["melee_dmg_vs_a_per_gold"]),
            ),
            (
                "Ranged Dmg vs Opp",
                f"{rm['a_to_b_dmg']} ({rm['a_projectile']})" if rm["a_projectile"] else "N/A",
                f"{rm['b_to_a_dmg']} ({rm['b_projectile']})" if rm["b_projectile"] else "N/A",
            ),
            (
                "Ranged Shots / TTK",
                f"{rm['a_shots_to_kill_b']} ({rm['a_ttk_ticks']}t)"
                if rm["a_shots_to_kill_b"] is not None
                else "N/A",
                f"{rm['b_shots_to_kill_a']} ({rm['b_ttk_ticks']}t)"
                if rm["b_shots_to_kill_a"] is not None
                else "N/A",
            ),
            (
                "Ranged DPS / Gold",
                f"{ea['ranged_dps_vs_b_per_gold']} ({ea['ranged_dps_vs_b']} dps)"
                if ea["ranged_dps_vs_b"] is not None
                else "N/A",
                f"{eb['ranged_dps_vs_a_per_gold']} ({eb['ranged_dps_vs_a']} dps)"
                if eb["ranged_dps_vs_a"] is not None
                else "N/A",
            ),
        ]
        for lbl, va, vb in rows:
            print(f"{lbl:<26} | {va:<24} | {vb:<24}")
        print(f"Melee Matchup Edge ({bal_title}): {mm['winner']}")
    return 0


def _resolve_building(buildings: dict[str, dict[str, Any]], query: str) -> dict[str, Any] | None:
    q = query.strip()
    if q.isdigit() and q in buildings:
        return buildings[q]
    qn = _norm(q)
    if qn in BUILDING_ALIASES and str(BUILDING_ALIASES[qn]) in buildings:
        return buildings[str(BUILDING_ALIASES[qn])]
    for b in buildings.values():
        if _norm(b["code_name"]) == qn or _norm(b["name"]) == qn:
            return b
    candidates = [
        b for b in buildings.values() if qn in _norm(b["name"]) or qn in _norm(b["code_name"])
    ]
    if candidates:
        candidates.sort(key=lambda x: len(x["name"]))
        return candidates[0]
    return None


def cmd_building(query: str, corpus_dir: Path, as_json: bool = False) -> int:
    idx = _load_json(corpus_dir / "openshc_index.json")
    wiki = _load_json(corpus_dir / "wiki_articles.json")
    buildings = idx.get("buildings") or {}
    if query.strip().lower() == "list":
        rows = sorted(buildings.values(), key=lambda x: x["id"])
        if as_json:
            print(
                json.dumps(
                    [{"id": b["id"], "code_name": b["code_name"], "name": b["name"]} for b in rows],
                    indent=2,
                )
            )
            return 0
        for b in rows:
            print(f"  {b['id']:>3}  {b['code_name']:<24}  {b['name']}")
        return 0

    b = _resolve_building(buildings, query)
    if not b:
        print(
            f"Building not found: {query!r}. Try `building list` to see all indexed buildings.",
            file=sys.stderr,
        )
        return 1

    wiki_hits = _match_wiki_articles(wiki, [b["name"], b["name"].replace(" hut", "")], limit=2)

    if as_json:
        print(
            json.dumps(
                {
                    "building": b,
                    "wiki_refs": [
                        {"title": a["title"], "url": a["url"], "summary": a["summary"]}
                        for a in wiki_hits
                    ],
                },
                indent=2,
            )
        )
        return 0

    v = b["vanilla"]
    a = b["ascension"]
    print(f"=== BUILDING: {b['name']} ({b['code_name']} = {b['id']}) ===")
    print(
        f"Footprint  : {b.get('size_tiles')} | Height: {b.get('height')} | AIV ID: {b.get('aiv_id')} | Mapper: {b.get('menu_mapper')}"
    )
    print(f"Employees  : {b.get('employees')} ({', '.join(b.get('workers') or []) or 'none'})")
    if b.get("update_file"):
        print(f"OpenSHC C++: OpenSHC/src/OpenSHC/{b['update_file']}")
    print()
    print(f"{'Stat':<18} | {'Vanilla 1.41':<28} | {'Ascension 1.2.0':<28}")
    print("-" * 80)
    print(
        f"{'Cost':<18} | {_format_wsipg(v.get('cost_wsipg')):<28} | {_format_wsipg(a.get('cost_wsipg')):<28}"
    )
    print(f"{'HP':<18} | {str(v.get('hp')):<28} | {str(a.get('hp')):<28}")
    print(f"{'Housing Provided':<18} | {str(v.get('housing')):<28} | {str(a.get('housing')):<28}")
    if b.get("note"):
        print(f"\nEngine Note: {b['note']}")
    if wiki_hits:
        print("\nWiki Notes (verify against OpenSHC values above!):")
        for art in wiki_hits:
            print(f"  - [{art['title']}] {art['url']}")
            print(f"    {art['summary'][:260]}")
    return 0


def cmd_mechanic(topic: str, corpus_dir: Path, as_json: bool = False) -> int:
    idx = _load_json(corpus_dir / "openshc_index.json")
    wiki = _load_json(corpus_dir / "wiki_articles.json")
    mechanics = _load_mechanics(idx)

    qn = _norm(topic)
    if qn == "list":
        if as_json:
            print(json.dumps({k: v["title"] for k, v in sorted(mechanics.items())}, indent=2))
            return 0
        print("Available verified mechanic topics:")
        for k, v in sorted(mechanics.items()):
            print(f"  {k:<12} — {v['title']}")
        return 0

    key = MECHANIC_ALIASES.get(qn, qn)
    if key not in mechanics:
        # Substring fallback across keys and titles
        for mk, mv in mechanics.items():
            if qn in mk or qn in _norm(mv["title"]):
                key = mk
                break
    if key not in mechanics:
        print(
            f"Mechanic not found: {topic!r}. Available: {', '.join(sorted(mechanics))}",
            file=sys.stderr,
        )
        return 1

    m = mechanics[key]
    wiki_hits = _match_wiki_articles(wiki, [key, m["title"]], limit=2)

    if as_json:
        print(
            json.dumps(
                {
                    "topic": key,
                    "mechanic": m,
                    "wiki_refs": [
                        {"title": a["title"], "url": a["url"], "summary": a["summary"]}
                        for a in wiki_hits
                    ],
                },
                indent=2,
            )
        )
        return 0

    print(f"=== MECHANIC: {m['title']} ({key}) ===")
    print("\nOpenSHC C++ Ground-Truth Sources:")
    for src in m.get("openshc_files", []):
        print(f"  - OpenSHC/src/OpenSHC/{src}")
    print("\nExact Engine Formulas:")
    for f in m.get("formulas", []):
        print(f"  * {f}")
    print("\nWiki Myths & Corrections:")
    for c in m.get("wiki_corrections", []):
        print(f"  ! {c}")
    print(f"\nSummary: {m.get('summary', '')}")
    if wiki_hits:
        print("\nRelated Community Wiki Pages:")
        for art in wiki_hits:
            print(f"  - [{art['title']}] {art['url']}")
    return 0


def cmd_openshc(
    pattern: str,
    openshc_dir: Path,
    corpus_dir: Path,
    limit: int = 25,
    as_json: bool = False,
) -> int:
    try:
        rx = re.compile(pattern, re.I)
    except re.error as exc:
        print(f"Invalid regex {pattern!r}: {exc}", file=sys.stderr)
        return 1

    hits: list[dict[str, Any]] = []
    mode = "index_fallback"

    if openshc_dir.is_dir():
        rg_bin = shutil.which("rg")
        git_bin = shutil.which("git")
        git_root = openshc_dir.parent.parent
        use_git_grep = (
            not rg_bin
            and git_bin is not None
            and (git_root / ".git").exists()
            and openshc_dir.is_relative_to(git_root)
        )
        if rg_bin:
            mode = "ripgrep"
            proc = subprocess.run(
                [
                    rg_bin,
                    "--no-heading",
                    "--line-number",
                    "--ignore-case",
                    "--max-count",
                    "5",
                    "-g",
                    "*.cpp",
                    "-g",
                    "*.hpp",
                    pattern,
                    str(openshc_dir),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            for raw_line in proc.stdout.splitlines():
                # Windows paths contain drive letter colon (S:\...), split after openshc_dir prefix
                rel_raw = raw_line
                prefix = str(openshc_dir)
                if rel_raw.lower().startswith(prefix.lower()):
                    rel_raw = rel_raw[len(prefix) :].lstrip("\\/")
                parts = rel_raw.split(":", 2)
                if len(parts) < 3:
                    continue
                rel_file = parts[0].replace("\\", "/")
                try:
                    ln_no = int(parts[1])
                except ValueError:
                    continue
                hits.append(
                    {
                        "file": f"OpenSHC/src/OpenSHC/{rel_file}",
                        "abs_path": str((openshc_dir / rel_file).resolve()),
                        "line": ln_no,
                        "text": parts[2].strip()[:140],
                    }
                )
                if len(hits) >= limit:
                    break
        elif use_git_grep and git_bin is not None:
            mode = "git_grep"
            rel_sub = str(openshc_dir.relative_to(git_root)).replace("\\", "/")
            proc = subprocess.run(
                [
                    git_bin,
                    "-C",
                    str(git_root),
                    "grep",
                    "-n",
                    "-i",
                    "-E",
                    pattern,
                    "--",
                    f"{rel_sub}/*.cpp",
                    f"{rel_sub}/*.hpp",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            sub_prefix = rel_sub.rstrip("/") + "/"
            for raw_line in proc.stdout.splitlines():
                parts = raw_line.split(":", 2)
                if len(parts) < 3:
                    continue
                rel_file = parts[0].replace("\\", "/")
                if rel_file.startswith(sub_prefix):
                    rel_file = rel_file[len(sub_prefix) :]
                try:
                    ln_no = int(parts[1])
                except ValueError:
                    continue
                hits.append(
                    {
                        "file": f"OpenSHC/src/OpenSHC/{rel_file}",
                        "abs_path": str((openshc_dir / rel_file).resolve()),
                        "line": ln_no,
                        "text": parts[2].strip()[:140],
                    }
                )
                if len(hits) >= limit:
                    break
        else:
            mode = "python_scan"
            # Search core gameplay dirs first for sub-200ms responsiveness
            priority_dirs = [
                "Game",
                "Map/Units",
                "Map/Buildings",
                "Map/Entities",
                "Map/TileMapState",
                "Map/Navigation",
                "AI",
                "Synchrony",
            ]
            scanned: set[Path] = set()
            roots = [openshc_dir / d for d in priority_dirs if (openshc_dir / d).is_dir()]
            roots.append(openshc_dir)
            for rdir in roots:
                for fp in sorted(rdir.rglob("*")):
                    if len(hits) >= limit:
                        break
                    if not fp.is_file() or fp.suffix not in {".cpp", ".hpp"} or fp in scanned:
                        continue
                    scanned.add(fp)
                    txt = fp.read_text(encoding="utf-8", errors="ignore")
                    if not rx.search(txt):
                        continue
                    rel = str(fp.relative_to(openshc_dir)).replace("\\", "/")
                    for i, line in enumerate(txt.splitlines(), 1):
                        if rx.search(line):
                            hits.append(
                                {
                                    "file": f"OpenSHC/src/OpenSHC/{rel}",
                                    "abs_path": str(fp.resolve()),
                                    "line": i,
                                    "text": line.strip()[:140],
                                }
                            )
                            if len(hits) >= limit:
                                break
                if len(hits) >= limit:
                    break
    else:
        # Offline fallback to openshc_index.json symbols
        idx = _load_json(corpus_dir / "openshc_index.json")
        for sym in idx.get("openshc_symbols") or []:
            hay = f"{sym['symbol']} {sym['file']} {sym.get('address', '')}"
            if rx.search(hay):
                hits.append(
                    {
                        "file": f"OpenSHC/src/OpenSHC/{sym['file']}",
                        "abs_path": f"OpenSHC/src/OpenSHC/{sym['file']}",
                        "line": sym["line"],
                        "text": f"{sym['symbol']} ({sym.get('address', '')})",
                    }
                )
                if len(hits) >= limit:
                    break

    if as_json:
        print(json.dumps({"pattern": pattern, "mode": mode, "matches": hits}, indent=2))
        return 0

    if not hits:
        print(f"No OpenSHC matches for {pattern!r} (mode={mode}).")
        return 0

    print(f"OpenSHC search {pattern!r}: {len(hits)} hits (mode={mode})")
    print("-" * 80)
    for h in hits:
        print(f"{h['file']}:{h['line']}: {h['text']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="shc_kb.py",
        description="Fast OpenSHC-verified Stronghold Crusader Knowledge Base CLI",
    )
    p.add_argument("--json", action="store_true", help="Emit JSON output")
    p.add_argument("--limit", type=int, default=12, help="Max search results (default: 12)")
    p.add_argument(
        "--corpus-dir",
        type=Path,
        default=Path(os.environ.get("SHC_KB_CORPUS_DIR", str(DEFAULT_CORPUS_DIR))),
        help="Path to docs/shc_corpus directory",
    )
    p.add_argument(
        "--openshc-dir",
        type=Path,
        default=Path(os.environ.get("SHC_KB_OPENSHC_DIR", str(DEFAULT_OPENSHC_DIR))),
        help="Path to OpenSHC/src/OpenSHC directory",
    )

    sub = p.add_subparsers(dest="command", required=True)

    s_search = sub.add_parser("search", help="Ranked search across OpenSHC, Lexicon, Wiki & UCP3")
    s_search.add_argument("query", nargs="+", help="Search keywords")

    s_unit = sub.add_parser("unit", help="Unified Vanilla + Ascension unit card")
    s_unit.add_argument(
        "name_or_id", nargs="+", help="Unit name, alias, enum, numeric ID, or 'list'"
    )

    s_cmp = sub.add_parser(
        "compare",
        help="Side-by-side Vanilla 1.41 vs Ascension 1.2.0 unit stats, cost-efficiency & matchup",
    )
    s_cmp.add_argument("unit_a", help="First unit name, alias, enum, or numeric ID")
    s_cmp.add_argument("unit_b", help="Second unit name, alias, enum, or numeric ID")
    s_cmp.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Emit machine-readable JSON output",
    )

    s_bldg = sub.add_parser("building", help="Unified Vanilla + Ascension building card")
    s_bldg.add_argument(
        "name_or_id", nargs="+", help="Building name, alias, enum, numeric ID, or 'list'"
    )

    s_mech = sub.add_parser(
        "mechanic", help="Exact OpenSHC formulas & myth corrections for a topic"
    )
    s_mech.add_argument(
        "topic", nargs="+", help="Mechanic topic (e.g. fear, tax, ale, mill, siege, moat) or 'list'"
    )

    s_oshc = sub.add_parser(
        "openshc", help="Fast regex search across OpenSHC/src/OpenSHC C++ files"
    )
    s_oshc.add_argument("pattern", nargs="+", help="Symbol or regex pattern")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "search":
        return cmd_search(
            " ".join(args.query), args.corpus_dir, limit=args.limit, as_json=args.json
        )
    if args.command == "unit":
        return cmd_unit(" ".join(args.name_or_id), args.corpus_dir, as_json=args.json)
    if args.command == "compare":
        return cmd_compare(args.unit_a, args.unit_b, args.corpus_dir, as_json=args.json)
    if args.command == "building":
        return cmd_building(" ".join(args.name_or_id), args.corpus_dir, as_json=args.json)
    if args.command == "mechanic":
        return cmd_mechanic(" ".join(args.topic), args.corpus_dir, as_json=args.json)
    if args.command == "openshc":
        return cmd_openshc(
            " ".join(args.pattern),
            args.openshc_dir,
            args.corpus_dir,
            limit=args.limit if args.limit != 12 else 25,
            as_json=args.json,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
