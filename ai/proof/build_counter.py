"""Bau-Zähler (#368): Build-refusal diagnostic counter with per-tile branch & Gegenprobe.

Decomposes every build attempt across players, building kinds, and tiles from:
  - `ucp3.log` / bridge text logs (`BAUE ... abgesetzt=true/false`, `PLATZSUCHE`, `PLATZ`,
    `PLATZKARTE`, `ABSENDER ... nicht gestempelt`, `SPIELBEFEHL` wall/moat/engine, SamurAI status)
  - Match records (`ai/record/record.py` `.jsonl[.gz]` with `decision`, `outcome`, `order`, `event`
    such as `tower_given_up` / `not_built`)
  - Unified `MatchTrace` recordings (`ai/proof/recording.py`) for live snapshot Gegenprobe
  - Experiment / sandbox retry journals (e.g. 40-farm `speed_run.jsonl` records)

Every attempt is classified into exactly one of the 10 canonical branches (`REFUSAL_REASONS`)
and verified by the Gegenprobe accounting invariant (`total_attempts == sum(reason_counts)`).
"""

from __future__ import annotations

import collections
import io
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from ai.brain import works
from ai.proof.recording import GOLD_WARE, MAP_SIZE, MatchTrace, iter_jsonl, load_recording

# Exact 10 canonical build-attempt branches (#368)
REFUSAL_REASONS: tuple[str, ...] = (
    "accepted",
    "terrain_blocked",
    "occupied_by_unit",
    "occupied_by_building",
    "enemy_too_close",
    "missing_resources",
    "no_free_place",
    "not_stamped",
    "unconfirmed_timeout",
    "other",
)

RESOURCE_KINDS: tuple[str, ...] = ("wood", "stone", "gold", "iron", "pitch")

# Ware numbers for resource shortfall checks against PlayerSnapshot.goods (works.py / recording.py)
_RESOURCE_WARE: dict[str, int] = {
    "wood": works.WOOD,  # 2
    "stone": works.STONE,  # 4
    "gold": GOLD_WARE,  # 15
    "iron": works.IRON,  # 6
    "pitch": works.PITCH,  # 7
}

# OpenSHC TileMapState::isBuildingPlacementAllowedAtTile (0x004F9A60) chicken exemption
CHICKEN_UNIT_KIND = 62  # source: ai/catalog/names_de.json ("62": "Huhn") & OpenSHC UT_CHICKEN

# OpenSHC TileMapState::checkBuildingCanBePlacedHere (0x005037B0) enemy exclusion radii
STORAGE_AND_SIEGE_BUILDINGS = frozenset(
    {
        "BT_STOCKPILE",
        "BT_GRANARY",
        "BT_ARMORY",
        "BT_CATAPULT",
        "BT_TREBUCHET",
        "BT_SIEGETOWER",
        "BT_BATTERINGRAM",
        "BT_PORTABLESHIELD",
        "BT_ARABBALLISTA",
    }
)
ENEMY_CLOSE_DEFAULT_TILES = 15  # source: OpenSHC checkBuildingCanBePlacedHere.cpp:193,275
ENEMY_CLOSE_STORAGE_TILES = 3  # source: OpenSHC checkBuildingCanBePlacedHere.cpp:144,259

# OpenSHC BuildingFailReasonEnum (BuildingFailReasonEnum.hpp & checkBuildingCanBePlacedHere.cpp)
OPENSHC_FAIL_REASONS: dict[int, tuple[str, str, str]] = {
    -3: ("terrain_blocked", "BFRE_MUST_BE_PLACED_ON_OASES", "must be placed on oasis/fertile land"),
    0: ("terrain_blocked", "BFRE_DEFAULT_CANT_PLACE_THAT_THERE", "tile blocked"),
    1: ("other", "BFRE_NOT_ENOUGH_WORKERS", "not enough workers"),
    3: ("terrain_blocked", "BFRE_NOT_ADJ_STOCKPILE", "must be adjacent to stockpile"),
    4: ("terrain_blocked", "BFRE_NOT_ADJ_ARMORY", "must be adjacent to armory"),
    5: ("terrain_blocked", "BFRE_NOT_IRON_ORE", "requires at least 4 iron ore tiles"),
    6: ("terrain_blocked", "BFRE_NOT_OIL_MARSH", "requires pitch/oil marsh tile"),
    7: ("terrain_blocked", "BFRE_NOT_ADJ_GRANARY", "must be adjacent to granary"),
    15: ("terrain_blocked", "BFRE_TOO_FAR", "too far from castle"),
    17: ("enemy_too_close", "BRE_UNKNOWN_17", "enemy unit or opponent building too close"),
    18: ("terrain_blocked", "BRE_UNKNOWN_18", "outside castle build range"),
    21: ("terrain_blocked", "BRE_UNKNOWN_21", "too close to map signpost"),
    22: ("terrain_blocked", "BRE_UNKNOWN_22", "farm footprint not completely fertile"),
    23: ("terrain_blocked", "BRE_UNKNOWN_23", "farm footprint has fewer than 50 grass tiles"),
    1000: ("other", "BRE_UNKNOWN_1000", "building count limit reached (e.g. 10 dog cages)"),
}

# Canonical building info from plugin/distribution/catalog/gebaeude.json & OpenSHC shc_kb.py
# mapper_id -> (BT_NAME, runtime_type, default_size)
MAPPER_TO_BUILDING: dict[int, tuple[str, int, int]] = {
    25: ("BT_WALL", 90, 1),
    26: ("BT_CRENEL", 90, 1),
    35: ("BT_CRENEL2", 90, 1),
    46: ("BT_LOWWALL", 90, 1),
    50: ("BT_FLETCHER", 12, 4),
    51: ("BT_WOODCUTTERSHUT", 3, 3),
    52: ("BT_STOCKPILE", 10, 5),
    54: ("BT_HOVEL", 1, 4),
    55: ("BT_OXTETHER", 4, 2),
    56: ("BT_QUARRY", 20, 6),
    61: ("BT_STONEKEEP", 41, 7),
    65: ("BT_STABLES", 35, 6),
    70: ("BT_WHEATFARM", 30, 9),
    71: ("BT_HOPFARM", 31, 9),
    72: ("BT_APPLEFARM", 32, 10),
    73: ("BT_DAIRYFARM", 33, 10),
    74: ("BT_MILL", 34, 3),
    75: ("BT_BAKERY", 17, 4),
    76: ("BT_BREWERY", 18, 4),
    77: ("BT_MARKETPLACE", 26, 5),
    78: ("BT_HUNTERSHUT", 7, 3),
    80: ("BT_GRANARY", 19, 4),
    81: ("BT_ARMORY", 11, 4),
    82: ("BT_POLETURNER", 14, 4),
    83: ("BT_BLACKSMITH", 13, 4),
    84: ("BT_ARMOURER", 15, 4),
    85: ("BT_TANNER", 16, 4),
    86: ("BT_MERCENARYPOST", 8, 5),
    87: ("BT_BARRACKS", 9, 5),
    88: ("BT_ENGINEERSGUILD", 24, 5),
    89: ("BT_TUNNELERSGUILD", 25, 5),
    90: ("BT_IRONMINE", 5, 4),
    91: ("BT_PITCHRIG", 6, 4),
    92: ("BT_INN", 22, 5),
    93: ("BT_APOTHECARY", 23, 6),
    95: ("BT_CHAPEL", 36, 6),
    96: ("BT_CHURCH", 37, 9),
    97: ("BT_CATHEDRAL", 38, 13),
    98: ("BT_KILLINGPIT", 67, 1),
    99: ("BT_PITCHDITCH", 68, 1),
    105: ("BT_DRAWBRIDGE", 49, 5),
    106: ("BT_MOAT", 0, 1),
    110: ("BT_TOWER1", 74, 3),
    111: ("BT_TOWER2", 75, 4),
    112: ("BT_TOWER3", 76, 5),
    113: ("BT_TOWER4", 77, 6),
    114: ("BT_TOWER5", 78, 6),
    144: ("BT_GATEHOUSESMALL", 46, 5),
    145: ("BT_GATEHOUSESMALL", 46, 5),
    146: ("BT_GATEHOUSELARGE", 45, 7),
    147: ("BT_GATEHOUSELARGE", 45, 7),
    180: ("BT_OILSMELTER", 28, 4),
    181: ("BT_STAIRS", 0, 1),
    182: ("BT_STAIRS", 0, 1),
    183: ("BT_STAIRS", 0, 1),
    184: ("BT_STAIRS", 0, 1),
    185: ("BT_STAIRS", 0, 1),
    186: ("BT_STAIRS", 0, 1),
    312: ("BT_DOGCAGE", 99, 3),
    330: ("BT_WELL", 27, 3),
    342: ("BT_WATERPOT", 70, 4),
}

RUNTIME_TO_BT: dict[int, str] = {rt: bt for _, (bt, rt, _) in MAPPER_TO_BUILDING.items() if rt > 0}
BT_TO_RUNTIME: dict[str, int] = {bt: rt for _, (bt, rt, _) in MAPPER_TO_BUILDING.items() if rt > 0}
BT_TO_SIZE: dict[str, int] = {bt: sz for _, (bt, _, sz) in MAPPER_TO_BUILDING.items()}

# German & English aliases -> canonical BT_* names
_BUILDING_ALIASES: dict[str, str] = {
    "apple_farm": "BT_APPLEFARM",
    "apfelplantage": "BT_APPLEFARM",
    "obstgarten": "BT_APPLEFARM",
    "apfelfarm": "BT_APPLEFARM",
    "wheat_farm": "BT_WHEATFARM",
    "getreidefarm": "BT_WHEATFARM",
    "hop_farm": "BT_HOPFARM",
    "hopfenfarm": "BT_HOPFARM",
    "dairy_farm": "BT_DAIRYFARM",
    "kaeserei": "BT_DAIRYFARM",
    "milchviehhof": "BT_DAIRYFARM",
    "granary": "BT_GRANARY",
    "kornspeicher": "BT_GRANARY",
    "stockpile": "BT_STOCKPILE",
    "vorratslager": "BT_STOCKPILE",
    "lagerplatz": "BT_STOCKPILE",
    "woodcutter": "BT_WOODCUTTERSHUT",
    "woodcutters_hut": "BT_WOODCUTTERSHUT",
    "holzfaeller": "BT_WOODCUTTERSHUT",
    "holzfaellerhuette": "BT_WOODCUTTERSHUT",
    "holzfällerhütte": "BT_WOODCUTTERSHUT",
    "hovel": "BT_HOVEL",
    "huette": "BT_HOVEL",
    "hütte": "BT_HOVEL",
    "market": "BT_MARKETPLACE",
    "marketplace": "BT_MARKETPLACE",
    "marktplatz": "BT_MARKETPLACE",
    "barracks": "BT_BARRACKS",
    "kaserne": "BT_BARRACKS",
    "unterkuenfte": "BT_BARRACKS",
    "unterkünfte": "BT_BARRACKS",
    "mercenary_post": "BT_MERCENARYPOST",
    "soeldnerposten": "BT_MERCENARYPOST",
    "söldnerposten": "BT_MERCENARYPOST",
    "armory": "BT_ARMORY",
    "armoury": "BT_ARMORY",
    "waffenkammer": "BT_ARMORY",
    "waffenlager": "BT_ARMORY",
    "fletcher": "BT_FLETCHER",
    "pfeilmacher": "BT_FLETCHER",
    "bogenmacher": "BT_FLETCHER",
    "blacksmith": "BT_BLACKSMITH",
    "schmied": "BT_BLACKSMITH",
    "schmiede": "BT_BLACKSMITH",
    "poleturner": "BT_POLETURNER",
    "pikenmacherei": "BT_POLETURNER",
    "lanzenmacher": "BT_POLETURNER",
    "armourer": "BT_ARMOURER",
    "ruestungsschmiede": "BT_ARMOURER",
    "rüstungsschmiede": "BT_ARMOURER",
    "tanner": "BT_TANNER",
    "gerber": "BT_TANNER",
    "gerberei": "BT_TANNER",
    "quarry": "BT_QUARRY",
    "steinbruch": "BT_QUARRY",
    "ox_tether": "BT_OXTETHER",
    "ochsenjoch": "BT_OXTETHER",
    "iron_mine": "BT_IRONMINE",
    "eisenmine": "BT_IRONMINE",
    "pitch_rig": "BT_PITCHRIG",
    "pechgrube": "BT_PITCHRIG",
    "well": "BT_WELL",
    "brunnen": "BT_WELL",
    "inn": "BT_INN",
    "schenke": "BT_INN",
    "wirtshaus": "BT_INN",
    "chapel": "BT_CHAPEL",
    "kapelle": "BT_CHAPEL",
    "engineers_guild": "BT_ENGINEERSGUILD",
    "baumeistergilde": "BT_ENGINEERSGUILD",
    "ingenieursgilde": "BT_ENGINEERSGUILD",
    "tower": "BT_TOWER3",
    "turm": "BT_TOWER3",
    "der turm": "BT_TOWER3",
    "square_tower": "BT_TOWER4",
    "round_tower": "BT_TOWER5",
    "wall": "BT_WALL",
    "mauer": "BT_WALL",
    "moat": "BT_MOAT",
    "graben": "BT_MOAT",
    "gatehouse": "BT_GATEHOUSESMALL",
    "torhaus": "BT_GATEHOUSESMALL",
    "killing_pit": "BT_KILLINGPIT",
    "fallgrube": "BT_KILLINGPIT",
    "pitch_ditch": "BT_PITCHDITCH",
    "pechgraben": "BT_PITCHDITCH",
    "oil_smelter": "BT_OILSMELTER",
    "pechkessel": "BT_OILSMELTER",
    "ballista": "BT_TOWER_ENGINE",
    "mangonel": "BT_TOWER_ENGINE",
}

# Verified Vanilla 1.41 HD default costs (source: shc_kb.py / OpenSHC BuildingCosts)
DEFAULT_COSTS: dict[str, dict[str, int]] = {
    "BT_WOODCUTTERSHUT": {"wood": 3},
    "BT_APPLEFARM": {"wood": 5},
    "BT_GRANARY": {"wood": 5},
    "BT_HOVEL": {"wood": 6},
    "BT_MARKETPLACE": {"wood": 5},
    "BT_STOCKPILE": {},
    "BT_OXTETHER": {"wood": 5},
    "BT_QUARRY": {"wood": 20},
    "BT_IRONMINE": {"wood": 20},
    "BT_PITCHRIG": {"wood": 20},
    "BT_WHEATFARM": {"wood": 15},
    "BT_HOPFARM": {"wood": 15},
    "BT_DAIRYFARM": {"wood": 10},
    "BT_MILL": {"wood": 20},
    "BT_BAKERY": {"wood": 10},
    "BT_BREWERY": {"wood": 10},
    "BT_ARMORY": {"wood": 5},
    "BT_MERCENARYPOST": {"wood": 10},
    "BT_BARRACKS": {"stone": 15},
    "BT_FLETCHER": {"wood": 20, "gold": 100},
    "BT_POLETURNER": {"wood": 10, "gold": 100},
    "BT_BLACKSMITH": {"wood": 20, "gold": 200},
    "BT_ARMOURER": {"wood": 20, "gold": 100},
    "BT_TANNER": {"wood": 10, "gold": 100},
    "BT_ENGINEERSGUILD": {"wood": 10, "gold": 100},
    "BT_WELL": {"gold": 30},
    "BT_INN": {"wood": 20, "gold": 100},
    "BT_CHAPEL": {"gold": 250},
    "BT_OILSMELTER": {"iron": 10, "gold": 100},
    "BT_PITCHDITCH": {"pitch": 1},
    "BT_KILLINGPIT": {"wood": 6},
    "BT_TOWER1": {"stone": 10},
    "BT_TOWER2": {"stone": 10},
    "BT_TOWER3": {"stone": 15},
    "BT_TOWER4": {"stone": 35},
    "BT_TOWER5": {"stone": 40},
    "BT_GATEHOUSESMALL": {"stone": 10},
    "BT_GATEHOUSELARGE": {"stone": 20},
}

# Log parsing regexes (exact logik.lua & ai/run.py formats)
_RE_BAUE = re.compile(
    r"\bBAUE\s+Tick\s+(\d+)\s*:\s*Mapper\s+(\d+)\s+bei\s+\((-?\d+)\s*,\s*(-?\d+)\)"
    r"(?:,\s*Groesse\s+(\d+))?(?:,\s*Drehung\s+(-?\d+))?\s*-\s*abgesetzt=(true|false)(.*)",
    re.IGNORECASE,
)
_RE_PLATZSUCHE = re.compile(
    r"\bPLATZSUCHE\s+Mapper\s+(\d+)\s+Groesse\s+(\d+)\s+um\s+\((-?\d+)\s*,\s*(-?\d+)\)"
    r"\s*:\s*(\d+)\s+frei\s+von\s+(\d+)\s+geprueft",
    re.IGNORECASE,
)
_RE_PLATZ = re.compile(
    r"\bPLATZ\s+\((-?\d+)\s*,\s*(-?\d+)\)\s+Mapper\s+(\d+)\s+Groesse\s+(\d+)\s*:\s*"
    r"(GEHT|geht\s+nicht)\s*\(Fehler\s+(-?\d+)\s*,\s*Grund\s+(-?\d+)\)",
    re.IGNORECASE,
)
_RE_PLATZKARTE = re.compile(
    r"\bPLATZKARTE\s+Mapper\s+(\d+)\s+Groesse\s+(\d+)\s+\((-?\d+)\s*,\s*(-?\d+)\)"
    r"-\((-?\d+)\s*,\s*(-?\d+)\)\s*:\s*(\d+)\s+von\s+(\d+)\s+gehen",
    re.IGNORECASE,
)
_RE_ABSENDER = re.compile(
    r"ABSENDER:.*?Befehl\s+(\d+)\s+nicht\s+gestempelt",
    re.IGNORECASE,
)
_RE_SPIELBEFEHL_BUILD = re.compile(
    r"\bSPIELBEFEHL\s+Tick\s+(\d+)\s*:\s*Nr\s+(21|25|42)\s+Werte\s+\[([^\]]*)\]"
    r"\s*-\s*abgesetzt=(true|false)(.*)",
    re.IGNORECASE,
)
_RE_NOT_BUILT_CONSOLE = re.compile(
    r"\bTakt\s+(\d+)\s*:\s*(.+?)\s+bei\s+\((-?\d+)\s*,\s*(-?\d+)\)\s+ist\s+nicht\s+entstanden",
    re.IGNORECASE,
)
_RE_TOWER_GIVEN_UP_CONSOLE = re.compile(
    r"\bTakt\s+(\d+)\s*:\s*Bei\s+\((-?\d+)\s*,\s*(-?\d+)\)\s+kommt\s+(.+?)\s+seit\s+\d+\s+Takten"
    r"\s+nicht\s+zustande",
    re.IGNORECASE,
)
_RE_CONFIRMED_CONSOLE = re.compile(
    r"\bTakt\s+(\d+)\s*:\s*(.+?)\s+steht\s+\(best[aä]tigt,\s*Befehl\s+war\s+bei\s+Takt\s+(\d+)\)",
    re.IGNORECASE,
)
_RE_SEAT_HINT = re.compile(
    r"(?:\bspieler\b|\bseat\b|\bplayer\b|\bplace\b|\[sp)\s*[:=#]?\s*(\d+)",
    re.IGNORECASE,
)
_RE_TICK_HINT = re.compile(r"(?:\btick\b|\btakt\b|\[t=)\s*[:=]?\s*(\d+)", re.IGNORECASE)
_RE_GRUND_HINT = re.compile(r"(?:\bgrund\b|\bfail_reason\b|\bcode\b)\s*[:=]?\s*(-?\d+)", re.I)

_RESOURCE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("wood", re.compile(r"\b(wood|holz)\b", re.IGNORECASE)),
    ("stone", re.compile(r"\b(stone|stein)\b", re.IGNORECASE)),
    ("gold", re.compile(r"\b(gold)\b", re.IGNORECASE)),
    ("iron", re.compile(r"\b(iron|eisen)\b", re.IGNORECASE)),
    ("pitch", re.compile(r"\b(pitch|pech)\b", re.IGNORECASE)),
)
_SHORTAGE_HINT = re.compile(
    r"(missing|lack|fehlt|zu\s+wenig|nicht\s+genug|insufficient|resource|ressource|kosten|cost|"
    r"shortage|no\s+wood|no\s+stone|no\s+gold|no\s+iron|no\s+pitch)",
    re.IGNORECASE,
)


def _empty_reason_counts() -> dict[str, int]:
    return {reason: 0 for reason in REFUSAL_REASONS}


def _empty_resource_counts() -> dict[str, int]:
    return {res: 0 for res in RESOURCE_KINDS}


def normalize_building_kind(
    raw: Any = None,
    *,
    mapper: int | None = None,
    runtime_type: int | None = None,
) -> str:
    """Normalize any mapper ID, runtime type ID, BT_* code, or German/English label."""
    if mapper is not None and int(mapper) in MAPPER_TO_BUILDING:
        return MAPPER_TO_BUILDING[int(mapper)][0]
    if runtime_type is not None and int(runtime_type) in RUNTIME_TO_BT:
        return RUNTIME_TO_BT[int(runtime_type)]
    if isinstance(raw, int):
        if raw in RUNTIME_TO_BT:
            return RUNTIME_TO_BT[raw]
        if raw in MAPPER_TO_BUILDING:
            return MAPPER_TO_BUILDING[raw][0]
        return f"BT_{raw}"
    if isinstance(raw, str):
        cleaned = raw.strip()
        if not cleaned:
            return "BT_UNKNOWN"
        if cleaned.upper().startswith("BT_"):
            return cleaned.upper()
        if cleaned.isdigit():
            val = int(cleaned)
            return normalize_building_kind(val)
        lowered = cleaned.lower().replace("-", "_").replace("  ", " ")
        if lowered in _BUILDING_ALIASES:
            return _BUILDING_ALIASES[lowered]
        underscored = lowered.replace(" ", "_")
        if underscored in _BUILDING_ALIASES:
            return _BUILDING_ALIASES[underscored]
        for alias, bt in _BUILDING_ALIASES.items():
            if alias in lowered:
                return bt
        return cleaned
    if mapper is not None:
        return f"MAPPER_{int(mapper)}"
    return "BT_UNKNOWN"


def _building_size(building_kind: str, explicit_size: int | None = None) -> int:
    if explicit_size is not None and explicit_size > 0:
        return int(explicit_size)
    return BT_TO_SIZE.get(building_kind, 4)


def _extract_resources_from_text(text: str) -> tuple[str, ...]:
    found: list[str] = []
    for res, pat in _RESOURCE_PATTERNS:
        if pat.search(text):
            found.append(res)
    return tuple(found)


def _normalize_reason_text(
    text: str,
    *,
    fail_code: int | None = None,
) -> tuple[str, str, tuple[str, ...]]:
    """Classify a textual or numeric refusal clue into `(reason, detail, missing_resources)`."""
    low = text.lower().strip()
    if low in REFUSAL_REASONS:
        return low, low, _extract_resources_from_text(text) if low == "missing_resources" else ()

    if "nicht gestempelt" in low or "not_stamped" in low or "unstamped" in low:
        return "not_stamped", "unstamped_sender", ()
    if (
        "occupied_by_unit" in low
        or "unit_on" in low
        or "units_on" in low
        or "einheit" in low
        or "farmer" in low
        or "worker_on" in low
        or "unit blocking" in low
        or "unit_blocking" in low
        or "unit on" in low
    ):
        return "occupied_by_unit", text.strip() or "unit_on_footprint", ()
    if (
        "occupied_by_building" in low
        or "btpr_occupied_by_building" in low
        or "already_occupied" in low
        or "gebaeude" in low
        or "gebäude" in low
        or "overlap" in low
        or "building on" in low
    ):
        return "occupied_by_building", text.strip() or "building_on_footprint", ()
    if (
        "enemy_too_close" in low
        or "gegner" in low
        or "feind" in low
        or "enemy" in low
        or "too close" in low
    ):
        return "enemy_too_close", text.strip() or "enemy_too_close", ()
    if (
        "no_free_place" in low
        or "no_place" in low
        or "tree_full" in low
        or "kein platz" in low
        or "no_way" in low
        or "0 frei" in low
    ):
        return "no_free_place", text.strip() or "no_free_place", ()
    if (
        "unconfirmed_timeout" in low
        or "not_built" in low
        or "timeout" in low
        or "nicht entstanden" in low
        or "tower_given_up" in low
        or "nicht zustande" in low
    ):
        return "unconfirmed_timeout", text.strip() or "unconfirmed_timeout", ()

    res = _extract_resources_from_text(text)
    if res and (_SHORTAGE_HINT.search(text) or low in RESOURCE_KINDS or "missing" in low):
        return "missing_resources", f"missing:{','.join(res)}", res
    if "missing_resources" in low or "insufficient" in low or "zu wenig" in low or "fehlt" in low:
        return "missing_resources", text.strip() or "missing_resources", res

    if (
        "terrain" in low
        or "water" in low
        or "river" in low
        or "rock" in low
        or "moat" in low
        or "wall" in low
        or "height" in low
        or "slope" in low
        or "fertile" in low
        or "grass" in low
        or "border" in low
        or "off_map" in low
        or "marsh" in low
        or "tree" in low
        or "blocked" in low
    ):
        return "terrain_blocked", text.strip() or "terrain_blocked", ()

    if fail_code is not None and fail_code in OPENSHC_FAIL_REASONS:
        branch, enum_name, _ = OPENSHC_FAIL_REASONS[fail_code]
        return branch, f"{enum_name}({fail_code})", ()

    grund_m = _RE_GRUND_HINT.search(text)
    if grund_m:
        code = int(grund_m.group(1))
        if code in OPENSHC_FAIL_REASONS:
            branch, enum_name, _ = OPENSHC_FAIL_REASONS[code]
            return branch, f"{enum_name}({code})", ()

    return "other", text.strip() or "unspecified_refusal", ()


def _parse_platzkarte_char(ch: str) -> tuple[str, str, int | None]:
    """Decode one character from `abzug/platzkarte.txt` (logik.lua line 2274)."""
    if ch == "+":
        return "accepted", "platzkarte:+", 0
    if ch == "?":
        return "other", "platzkarte:?", None
    if "0" <= ch <= "9":
        code = ord(ch) - ord("0")
    elif "a" <= ch.lower() <= "z":
        code = 10 + ord(ch.lower()) - ord("a")
    else:
        return "other", f"platzkarte:{ch}", None
    if code in OPENSHC_FAIL_REASONS:
        branch, enum_name, _ = OPENSHC_FAIL_REASONS[code]
        return branch, f"platzkarte:{ch}({enum_name})", code
    return "terrain_blocked", f"platzkarte:{ch}(code={code})", code


@dataclass(frozen=True, slots=True)
class BuildAttempt:
    """Single build attempt decomposed into exact branch and optional Gegenprobe detail."""

    tick: int
    seat: int
    building_kind: str
    tile: tuple[int, int] | None
    reason: str
    source: str
    detail: str = ""
    missing_resources: tuple[str, ...] = ()
    game_fail_code: int | None = None
    cross_checked: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "tick": self.tick,
            "seat": self.seat,
            "building_kind": self.building_kind,
            "tile": [self.tile[0], self.tile[1]] if self.tile is not None else None,
            "reason": self.reason,
            "source": self.source,
            "detail": self.detail,
            "missing_resources": list(self.missing_resources),
            "game_fail_code": self.game_fail_code,
            "cross_checked": self.cross_checked,
        }


@dataclass(frozen=True, slots=True)
class TileBuildSummary:
    """Aggregated per-(seat, building_kind, tile) attempt and refusal branch counts."""

    seat: int
    building_kind: str
    tile: tuple[int, int] | None
    total_attempts: int
    accepted: int
    rejected: int
    first_tick: int
    last_tick: int
    tick_span: int
    reason_counts: dict[str, int] = field(default_factory=_empty_reason_counts)
    missing_resource_counts: dict[str, int] = field(default_factory=_empty_resource_counts)
    dominant_refusal: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "seat": self.seat,
            "building_kind": self.building_kind,
            "tile": [self.tile[0], self.tile[1]] if self.tile is not None else None,
            "total_attempts": self.total_attempts,
            "accepted": self.accepted,
            "rejected": self.rejected,
            "first_tick": self.first_tick,
            "last_tick": self.last_tick,
            "tick_span": self.tick_span,
            "dominant_refusal": self.dominant_refusal,
            "reason_counts": dict(self.reason_counts),
            "missing_resource_counts": dict(self.missing_resource_counts),
        }


@dataclass(frozen=True, slots=True)
class BuildCounterReport:
    """Structured #368 Bau-Zähler diagnostic report with Gegenprobe cross-check."""

    source_path: str | None
    seat_filter: int | None
    seats: tuple[int, ...]
    first_tick: int
    last_tick: int
    total_attempts: int
    accepted_count: int
    rejected_count: int
    acceptance_rate: float
    reason_counts: dict[str, int]
    missing_resource_counts: dict[str, int]
    by_seat_building_tile: tuple[TileBuildSummary, ...]
    by_building_kind: dict[str, dict[str, int]]
    by_seat: dict[int, dict[str, int]]
    cross_check: dict[str, Any]
    attempts: tuple[BuildAttempt, ...] = ()

    def to_dict(self, *, include_attempts: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "meta": {
                "source": self.source_path,
                "seat_filter": self.seat_filter,
                "seats": list(self.seats),
                "first_tick": self.first_tick,
                "last_tick": self.last_tick,
                "total_attempts": self.total_attempts,
                "accepted_count": self.accepted_count,
                "rejected_count": self.rejected_count,
                "acceptance_rate": self.acceptance_rate,
            },
            "reason_counts": dict(self.reason_counts),
            "missing_resource_counts": dict(self.missing_resource_counts),
            "cross_check": dict(self.cross_check),
            "by_seat": {str(k): dict(v) for k, v in sorted(self.by_seat.items())},
            "by_building_kind": {k: dict(v) for k, v in sorted(self.by_building_kind.items())},
            "by_seat_building_tile": [row.to_dict() for row in self.by_seat_building_tile],
        }
        if include_attempts:
            payload["attempts"] = [a.to_dict() for a in self.attempts]
        return payload

    def to_markdown(self, *, top: int = 20) -> str:
        return format_builds_markdown(self, top=top)

    def to_json(self, *, include_attempts: bool = False) -> str:
        return format_builds_json(self, include_attempts=include_attempts)


@dataclass
class _MutableAttempt:
    tick: int
    seat: int
    building_kind: str
    tile: tuple[int, int] | None
    size: int
    reason: str
    source: str
    detail: str = ""
    missing_resources: tuple[str, ...] = ()
    game_fail_code: int | None = None
    cross_checked: bool = False
    queued: bool = False
    confirmed: bool = False
    explicit_outcome: bool = False


class _TraceCrossChecker:
    """Fast O(log N) Gegenprobe against `MatchTrace` units, buildings, terrain, and resources."""

    def __init__(self, trace: MatchTrace):
        self.trace = trace
        self.has_lives = bool(trace.lives.units or trace.lives.buildings or trace.lives.players)
        self.costs: dict[str, dict[str, int]] = {k: dict(v) for k, v in DEFAULT_COSTS.items()}
        for ev in trace.events:
            if ev.get("name") == "costs_read" and isinstance(ev.get("costs"), dict):
                for bt, cost_map in ev["costs"].items():
                    if isinstance(cost_map, dict):
                        self.costs[normalize_building_kind(bt)] = {
                            k: int(v) for k, v in cost_map.items() if k in RESOURCE_KINDS
                        }
        # Pre-index buildings by (owner, runtime_type) with unique index for 1-to-1 confirmation
        self.buildings_list: list[tuple[int, int | None, int, int, int, int, int, int]] = []
        self.by_owner_kind: dict[tuple[int, int], list[tuple[int, int, int, int]]] = (
            collections.defaultdict(list)
        )
        for b_idx, b in enumerate(trace.lives.buildings.values()):
            owner, kind, tile_int, wide, deep = b["is"][:5]
            x, y = tile_int % MAP_SIZE, tile_int // MAP_SIZE
            born, gone = int(b["born"]), b["gone"]
            self.buildings_list.append((born, gone, owner, kind, x, y, wide, deep))
            self.by_owner_kind[(owner, kind)].append((b_idx, born, x, y))

        # Pre-index units with spatial bounding boxes for fast footprint & enemy-range checks
        self.unit_entries: list[tuple[Any, int, int, int, int]] = []
        for life in trace.lives.units.values():
            if not life.tiles:
                continue
            xs = [t % MAP_SIZE for t in life.tiles]
            ys = [t // MAP_SIZE for t in life.tiles]
            self.unit_entries.append((life, min(xs), max(xs), min(ys), max(ys)))

    def _is_ai_seat(self, seat: int) -> bool:
        meta = self.trace.players_meta.get(seat)
        if meta is None:
            return False
        # Human or SamurAI-held seat (current_ai == 16 or ai_type == 0) follows human build rules
        if meta.ai_type == 0 or meta.current_ai == 16:
            return False
        return bool(meta.ai_type and meta.ai_type > 0)

    def match_confirmed_attempts(
        self, attempts: Sequence[_MutableAttempt], window: int = 160
    ) -> set[int]:
        """Match each placed building in `lives` to AT MOST ONE latest queued attempt (1-to-1)."""
        if not self.buildings_list:
            return set()
        candidates_by_key: dict[tuple[int, int], list[tuple[int, int, int, int]]] = (
            collections.defaultdict(list)
        )
        for idx, att in enumerate(attempts):
            if not (att.queued and not att.confirmed and not att.explicit_outcome):
                continue
            if att.tile is None:
                continue
            rt = BT_TO_RUNTIME.get(att.building_kind)
            if rt is None:
                continue
            candidates_by_key[(att.seat, rt)].append((att.tick, idx, att.tile[0], att.tile[1]))

        confirmed_indices: set[int] = set()
        for key, buildings in self.by_owner_kind.items():
            cands = candidates_by_key.get(key)
            if not cands:
                continue
            cands.sort(key=lambda row: row[0])
            for _, born, bx, by in sorted(buildings, key=lambda b: b[1]):
                best_idx: int | None = None
                for tick, idx, tx, ty in cands:
                    if tick > born + 2:
                        break
                    if idx in confirmed_indices:
                        continue
                    if (
                        born - window <= tick <= born + 2
                        and abs(bx - tx) <= 1
                        and abs(by - ty) <= 1
                    ):
                        best_idx = idx
                if best_idx is not None:
                    confirmed_indices.add(best_idx)
        return confirmed_indices

    def missing_resources_at(self, seat: int, building_kind: str, tick: int) -> tuple[str, ...]:
        if seat not in self.trace.lives.players:
            return ()
        cost = self.costs.get(building_kind)
        if not cost:
            return ()
        snap = self.trace.player_state_at(seat, tick)
        missing: list[str] = []
        for res in RESOURCE_KINDS:
            need = cost.get(res, 0)
            if need <= 0:
                continue
            ware_id = _RESOURCE_WARE[res]
            if res == "gold":
                have = snap.gold
            elif ware_id in snap.goods:
                have = snap.goods[ware_id]
            else:
                continue
            if have < need:
                missing.append(res)
        return tuple(missing)

    def diagnose_tile_blocker(
        self,
        seat: int,
        building_kind: str,
        tile: tuple[int, int] | None,
        size: int,
        tick: int,
    ) -> tuple[str, str, tuple[str, ...]] | None:
        """Run OpenSHC-faithful Gegenprobe checks (resources, enemy, building, unit, terrain)."""
        missing = self.missing_resources_at(seat, building_kind, tick)
        if missing:
            return "missing_resources", f"crosscheck:missing_{','.join(missing)}", missing

        if tile is None:
            return None
        x0, y0 = tile
        x1, y1 = x0 + size - 1, y0 + size - 1

        # 1. Building overlap (isBuildingPlacementAllowedAtTile -> BTPR_OCCUPIED_BY_BUILDING = 2)
        for born, gone, owner, kind, bx, by, bw, bd in self.buildings_list:
            if tick < born or (gone is not None and tick >= gone):
                continue
            if bx <= x1 and bx + bw - 1 >= x0 and by <= y1 and by + bd - 1 >= y0:
                other_bt = normalize_building_kind(runtime_type=kind)
                return (
                    "occupied_by_building",
                    f"crosscheck:building_overlap({other_bt},owner={owner}@({bx},{by}))",
                    (),
                )

        # 2. Unit standing on footprint (isBuildingPlacementAllowedAtTile: human blocked by any
        #    non-chicken unit; AI blocked by enemy/lord)
        ai_seat = self._is_ai_seat(seat)
        enemies = self.trace.enemies_of(seat)
        enemy_radius = (
            ENEMY_CLOSE_STORAGE_TILES
            if building_kind in STORAGE_AND_SIEGE_BUILDINGS
            else ENEMY_CLOSE_DEFAULT_TILES
        )
        enemy_nearby: tuple[int, int, int] | None = None

        for life, min_x, max_x, min_y, max_y in self.unit_entries:
            if tick < life.born or (life.gone is not None and tick >= life.gone):
                continue
            if (
                max_x < x0 - enemy_radius
                or min_x > x1 + enemy_radius
                or max_y < y0 - enemy_radius
                or min_y > y1 + enemy_radius
            ):
                continue
            u_owner, u_kind, _ = life.was(tick)
            ux, uy = life.tile(tick)
            if x0 <= ux <= x1 and y0 <= uy <= y1:
                if ai_seat:
                    if u_kind == 55 or u_owner != seat:
                        return (
                            "occupied_by_unit",
                            f"crosscheck:unit_on_footprint(kind={u_kind},owner={u_owner}@({ux},{uy}))",
                            (),
                        )
                elif u_kind != CHICKEN_UNIT_KIND:
                    return (
                        "occupied_by_unit",
                        f"crosscheck:unit_on_footprint(kind={u_kind},owner={u_owner}@({ux},{uy}))",
                        (),
                    )
            if enemy_nearby is None and u_owner in enemies:
                dx = max(0, x0 - ux, ux - x1)
                dy = max(0, y0 - uy, uy - y1)
                if max(dx, dy) <= enemy_radius:
                    enemy_nearby = (u_owner, u_kind, max(dx, dy))

        # 3. Enemy too close (checkBuildingCanBePlacedHere -> BRE_UNKNOWN_17)
        if enemy_nearby is not None:
            e_owner, e_kind, dist = enemy_nearby
            return (
                "enemy_too_close",
                f"crosscheck:enemy_within_{dist}t(kind={e_kind},owner={e_owner})",
                (),
            )

        # 4. Terrain blockers (moat / wall tiles in sparse ground layer)
        if self.trace.moat_tiles or self.trace.wall_tiles:
            for ty in range(y0, y1 + 1):
                for tx in range(x0, x1 + 1):
                    if (tx, ty) in self.trace.moat_tiles:
                        return "terrain_blocked", f"crosscheck:moat@({tx},{ty})", ()
                    if (tx, ty) in self.trace.wall_tiles and building_kind not in (
                        "BT_TOWER1",
                        "BT_TOWER2",
                        "BT_TOWER3",
                        "BT_TOWER4",
                        "BT_TOWER5",
                        "BT_GATEHOUSESMALL",
                        "BT_GATEHOUSELARGE",
                    ):
                        return "terrain_blocked", f"crosscheck:wall@({tx},{ty})", ()

        return None


def _seat_from_line(line: str, default_seat: int) -> int:
    m = _RE_SEAT_HINT.search(line)
    return int(m.group(1)) if m else default_seat


def _tick_from_line(line: str, fallback: int) -> int:
    m = _RE_TICK_HINT.search(line)
    return int(m.group(1)) if m else fallback


def _ingest_text_lines(
    lines: Iterable[str],
    attempts: list[_MutableAttempt],
    stats: dict[str, int],
    *,
    default_seat: int = 1,
) -> None:
    """Parse `ucp3.log` and SamurAI console lines into structured `_MutableAttempt` entries."""
    last_tick = 0
    # Track recent PLATZ checks by (seat, tile) -> (tick, reason, detail, code)
    recent_platz: dict[tuple[int, tuple[int, int]], tuple[int, str, str, int | None]] = {}
    # Track pending queued builds by (seat, tile) -> index in `attempts`
    pending_by_tile: dict[tuple[int, tuple[int, int]], list[int]] = collections.defaultdict(list)
    pending_unstamped_tick: int | None = None

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        seat = _seat_from_line(line, default_seat)

        # 1. ABSENDER ... Befehl 28 nicht gestempelt (may precede or follow BAUE)
        m_abs = _RE_ABSENDER.search(line)
        if m_abs:
            cmd_nr = int(m_abs.group(1))
            if cmd_nr in (21, 25, 28, 42):
                tick = _tick_from_line(line, last_tick)
                last_tick = max(last_tick, tick)
                # Retroactively tag the immediately preceding build attempt if same tick/seat
                if (
                    attempts
                    and attempts[-1].source in ("baue_log", "spielbefehl_log")
                    and abs(attempts[-1].tick - tick) <= 2
                    and attempts[-1].reason in ("accepted", "other")
                ):
                    attempts[-1].reason = "not_stamped"
                    attempts[-1].detail = f"ABSENDER:Befehl_{cmd_nr}_nicht_gestempelt"
                    attempts[-1].queued = False
                else:
                    pending_unstamped_tick = tick
                    attempts.append(
                        _MutableAttempt(
                            tick=tick,
                            seat=seat,
                            building_kind="BT_WALL"
                            if cmd_nr == 25
                            else "BT_MOAT"
                            if cmd_nr == 21
                            else "BT_UNKNOWN",
                            tile=None,
                            size=1,
                            reason="not_stamped",
                            source="absender_log",
                            detail=f"ABSENDER:Befehl_{cmd_nr}_nicht_gestempelt",
                        )
                    )
            continue

        # 2. BAUE Tick T: Mapper M bei (x,y), Groesse G, Drehung D - abgesetzt=true/false
        m_baue = _RE_BAUE.search(line)
        if m_baue:
            tick = int(m_baue.group(1))
            last_tick = max(last_tick, tick)
            mapper = int(m_baue.group(2))
            tile = (int(m_baue.group(3)), int(m_baue.group(4)))
            size = int(m_baue.group(5)) if m_baue.group(5) else None
            abgesetzt = m_baue.group(7).lower() == "true"
            tail = (m_baue.group(8) or "").strip(" -:")
            bt = normalize_building_kind(mapper=mapper)
            bsize = _building_size(bt, size)

            # Collapse duplicate standalone ABSENDER line from immediately preceding line
            if (
                pending_unstamped_tick is not None
                and abs(pending_unstamped_tick - tick) <= 2
                and attempts
                and attempts[-1].source == "absender_log"
                and attempts[-1].tile is None
            ):
                attempts.pop()
                pending_unstamped_tick = None
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=bsize,
                        reason="not_stamped",
                        source="baue_log",
                        detail="ABSENDER:nicht_gestempelt",
                    )
                )
                continue

            if abgesetzt:
                stats["queued_commands"] += 1
                att = _MutableAttempt(
                    tick=tick,
                    seat=seat,
                    building_kind=bt,
                    tile=tile,
                    size=bsize,
                    reason="accepted",
                    source="baue_log",
                    detail="abgesetzt=true",
                    queued=True,
                )
                # If a recent PLATZ check right before this BAUE already reported a refusal,
                # record that clue only when later unconfirmed or explicitly failed.
                if tail and "nicht gestempelt" in tail.lower():
                    att.reason = "not_stamped"
                    att.detail = tail
                    att.queued = False
                attempts.append(att)
                if att.queued:
                    pending_by_tile[(seat, tile)].append(len(attempts) - 1)
            else:
                reason, detail, missing = _normalize_reason_text(tail)
                fail_code = None
                if reason == "other" and (seat, tile) in recent_platz:
                    pt, pr, pd, pc = recent_platz[(seat, tile)]
                    if abs(tick - pt) <= 5 and pr != "accepted":
                        reason, detail, fail_code = pr, pd, pc
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=bsize,
                        reason=reason,
                        source="baue_log",
                        detail=detail or "abgesetzt=false",
                        missing_resources=missing,
                        game_fail_code=fail_code,
                    )
                )
            continue

        # 3. SPIELBEFEHL wall / moat / tower-engine build commands (Nr 25, 21, 42)
        m_sb = _RE_SPIELBEFEHL_BUILD.search(line)
        if m_sb:
            tick = int(m_sb.group(1))
            last_tick = max(last_tick, tick)
            cmd_nr = int(m_sb.group(2))
            vals = [
                int(v.strip()) for v in m_sb.group(3).split(",") if v.strip().lstrip("-").isdigit()
            ]
            abgesetzt = m_sb.group(4).lower() == "true"
            tail = (m_sb.group(5) or "").strip(" -:")
            if cmd_nr == 25:
                bt = normalize_building_kind(mapper=vals[4]) if len(vals) >= 5 else "BT_WALL"
                tile = (vals[0], vals[1]) if len(vals) >= 2 else None
            elif cmd_nr == 21:
                bt = "BT_MOAT"
                tile = (vals[0], vals[1]) if len(vals) >= 2 else None
            else:
                bt = "BT_TOWER_ENGINE"
                tile = (vals[0] // 8, vals[1] // 8) if len(vals) >= 2 else None
            if abgesetzt:
                stats["queued_commands"] += 1
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=1,
                        reason="accepted",
                        source="spielbefehl_log",
                        detail=f"Nr_{cmd_nr}:abgesetzt=true",
                        queued=True,
                    )
                )
            else:
                reason, detail, missing = _normalize_reason_text(tail)
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=1,
                        reason=reason,
                        source="spielbefehl_log",
                        detail=detail or f"Nr_{cmd_nr}:abgesetzt=false",
                        missing_resources=missing,
                    )
                )
            continue

        # 4. PLATZSUCHE Mapper M Groesse G um (x,y): F frei von N geprueft
        m_ps = _RE_PLATZSUCHE.search(line)
        if m_ps:
            stats["place_searches"] += 1
            mapper = int(m_ps.group(1))
            size = int(m_ps.group(2))
            center = (int(m_ps.group(3)), int(m_ps.group(4)))
            free_count = int(m_ps.group(5))
            checked = int(m_ps.group(6))
            tick = _tick_from_line(line, last_tick)
            last_tick = max(last_tick, tick)
            if free_count == 0:
                stats["empty_place_searches"] += 1
                bt = normalize_building_kind(mapper=mapper)
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=center,
                        size=_building_size(bt, size),
                        reason="no_free_place",
                        source="platzsuche_log",
                        detail=f"0_frei_von_{checked}_geprueft",
                    )
                )
            continue

        # 5. PLATZKARTE Mapper M Groesse G (x0,y0)-(x1,y1): F von N gehen
        m_pk = _RE_PLATZKARTE.search(line)
        if m_pk:
            stats["place_searches"] += 1
            mapper = int(m_pk.group(1))
            size = int(m_pk.group(2))
            x0, y0 = int(m_pk.group(3)), int(m_pk.group(4))
            free_count = int(m_pk.group(7))
            checked = int(m_pk.group(8))
            tick = _tick_from_line(line, last_tick)
            last_tick = max(last_tick, tick)
            if free_count == 0:
                stats["empty_place_searches"] += 1
                bt = normalize_building_kind(mapper=mapper)
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=(x0, y0),
                        size=_building_size(bt, size),
                        reason="no_free_place",
                        source="platzkarte_log",
                        detail=f"0_von_{checked}_gehen",
                    )
                )
            continue

        # 6. PLATZ (x,y) Mapper M Groesse G: GEHT / geht nicht (Fehler F, Grund R)
        m_pl = _RE_PLATZ.search(line)
        if m_pl:
            tile = (int(m_pl.group(1)), int(m_pl.group(2)))
            mapper = int(m_pl.group(3))
            size = int(m_pl.group(4))
            ok = m_pl.group(5).upper() == "GEHT"
            fail_state = int(m_pl.group(6))
            fail_code = int(m_pl.group(7))
            tick = _tick_from_line(line, last_tick)
            last_tick = max(last_tick, tick)
            if ok and fail_state == 0:
                recent_platz[(seat, tile)] = (tick, "accepted", "PLATZ:GEHT", 0)
            else:
                if fail_state == 2:
                    reason, detail = "terrain_blocked", f"BPFS_OFF_MAP(grund={fail_code})"
                elif fail_code in OPENSHC_FAIL_REASONS:
                    reason, enum_name, _ = OPENSHC_FAIL_REASONS[fail_code]
                    detail = f"{enum_name}({fail_code})"
                else:
                    reason, detail = "terrain_blocked", f"BPFS_{fail_state}(grund={fail_code})"
                recent_platz[(seat, tile)] = (tick, reason, detail, fail_code)
                # Enrich immediately preceding BAUE on same tile or record standalone check refusal
                open_idxs = pending_by_tile.get((seat, tile))
                if open_idxs and abs(tick - attempts[open_idxs[-1]].tick) <= 5:
                    att = attempts[open_idxs[-1]]
                    if not att.confirmed:
                        att.game_fail_code = fail_code
                        att.detail = f"{att.detail};{detail}"
                else:
                    bt = normalize_building_kind(mapper=mapper)
                    attempts.append(
                        _MutableAttempt(
                            tick=tick,
                            seat=seat,
                            building_kind=bt,
                            tile=tile,
                            size=_building_size(bt, size),
                            reason=reason,
                            source="platz_log",
                            detail=detail,
                            game_fail_code=fail_code,
                        )
                    )
            continue

        # 7. SamurAI console confirmation / timeout lines (ai/run.py)
        m_nb = _RE_NOT_BUILT_CONSOLE.search(line)
        if m_nb:
            tick = int(m_nb.group(1))
            last_tick = max(last_tick, tick)
            bt = normalize_building_kind(m_nb.group(2))
            tile = (int(m_nb.group(3)), int(m_nb.group(4)))
            open_idxs = pending_by_tile.get((seat, tile))
            if open_idxs:
                idx = open_idxs.pop(0)
                attempts[idx].reason = "unconfirmed_timeout"
                attempts[idx].detail = f"not_built@tick_{tick}"
                attempts[idx].explicit_outcome = True
            else:
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=_building_size(bt),
                        reason="unconfirmed_timeout",
                        source="console_not_built",
                        detail="ist_nicht_entstanden",
                        explicit_outcome=True,
                    )
                )
            continue

        m_tg = _RE_TOWER_GIVEN_UP_CONSOLE.search(line)
        if m_tg:
            tick = int(m_tg.group(1))
            last_tick = max(last_tick, tick)
            tile = (int(m_tg.group(2)), int(m_tg.group(3)))
            bt = normalize_building_kind(m_tg.group(4))
            open_idxs = pending_by_tile.get((seat, tile))
            if open_idxs:
                idx = open_idxs.pop(0)
                attempts[idx].reason = "unconfirmed_timeout"
                attempts[idx].detail = f"tower_given_up@tick_{tick}"
                attempts[idx].explicit_outcome = True
            else:
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=_building_size(bt),
                        reason="unconfirmed_timeout",
                        source="console_tower_given_up",
                        detail="tower_given_up",
                        explicit_outcome=True,
                    )
                )
            continue

        m_cf = _RE_CONFIRMED_CONSOLE.search(line)
        if m_cf:
            order_tick = int(m_cf.group(3))
            for att in reversed(attempts):
                if att.queued and att.tick == order_tick and att.seat == seat:
                    att.confirmed = True
                    att.explicit_outcome = True
                    stats["confirmed_builds"] += 1
                    break


def _extract_tile(row: Mapping[str, Any]) -> tuple[int, int] | None:
    for key in ("tile", "place", "xy", "around", "to"):
        val = row.get(key)
        if isinstance(val, (list, tuple)) and len(val) == 2:
            if isinstance(val[0], (int, float)) and isinstance(val[1], (int, float)):
                return (int(val[0]), int(val[1]))
    if "x" in row and "y" in row and row["x"] is not None and row["y"] is not None:
        return (int(row["x"]), int(row["y"]))
    return None


def _extract_missing_from_mapping(row: Mapping[str, Any]) -> tuple[str, ...]:
    missing: list[str] = []
    for key in ("missing_resources", "missing_resource", "missing"):
        val = row.get(key)
        if isinstance(val, str):
            missing.extend(_extract_resources_from_text(val))
        elif isinstance(val, Mapping):
            for rk, rv in val.items():
                if rk in RESOURCE_KINDS and rv:
                    missing.append(rk)
        elif isinstance(val, (list, tuple, set)):
            for item in val:
                if isinstance(item, str):
                    missing.extend(_extract_resources_from_text(item))

    because = row.get("because")
    if isinstance(because, Mapping):
        if "missing" in because:
            missing.extend(_extract_missing_from_mapping({"missing": because["missing"]}))
        # Check explicit cost vs available keys in `because` / `cost`
        cost = row.get("cost")
        if isinstance(cost, Mapping):
            for res in RESOURCE_KINDS:
                need = cost.get(res, 0)
                if need and res in because and int(because[res]) < int(need):
                    missing.append(res)

    cost_map = row.get("cost")
    have_map = row.get("resources") or row.get("have")
    if isinstance(cost_map, Mapping) and isinstance(have_map, Mapping):
        for res in RESOURCE_KINDS:
            need = int(cost_map.get(res, 0) or 0)
            if need > 0 and res in have_map and int(have_map[res]) < need:
                missing.append(res)

    # Deduplicate preserving canonical RESOURCE_KINDS order
    return tuple(r for r in RESOURCE_KINDS if r in set(missing))


def _ingest_dict_records(
    records: Iterable[Mapping[str, Any]],
    attempts: list[_MutableAttempt],
    stats: dict[str, int],
    *,
    default_seat: int = 1,
) -> None:
    """Ingest match JSONL records (`decision`, `outcome`, `order`, `event`) & journal dicts."""
    seat_ctx = default_seat
    # Open queued decisions indexed by (seat, wanted, tile, tick) and (seat, wanted, tile)
    open_exact: dict[tuple[int, str, tuple[int, int] | None, int], int] = {}
    open_by_site: dict[tuple[int, str, tuple[int, int] | None], list[int]] = (
        collections.defaultdict(list)
    )
    open_by_tile: dict[tuple[int, tuple[int, int]], list[int]] = collections.defaultdict(list)

    for row in records:
        kind = row.get("kind")
        if kind == "header":
            if row.get("seat") is not None:
                seat_ctx = int(row["seat"])
            continue

        if kind == "event":
            ev_name = row.get("name")
            if ev_name == "place_taken" and row.get("place"):
                seat_ctx = int(row["place"])
                continue
            seat = int(row.get("seat", row.get("player", seat_ctx)))
            tick = int(row.get("tick", 0))
            if ev_name == "tower_given_up":
                tile = _extract_tile(row)
                if tile is not None and open_by_tile.get((seat, tile)):
                    idx = open_by_tile[(seat, tile)].pop(0)
                    attempts[idx].reason = "unconfirmed_timeout"
                    attempts[idx].detail = f"tower_given_up@tick_{tick}"
                    attempts[idx].explicit_outcome = True
                else:
                    attempts.append(
                        _MutableAttempt(
                            tick=tick,
                            seat=seat,
                            building_kind="BT_TOWER3",
                            tile=tile,
                            size=5,
                            reason="unconfirmed_timeout",
                            source="event_tower_given_up",
                            detail="tower_given_up",
                            explicit_outcome=True,
                        )
                    )
            elif ev_name == "tower_stands":
                tile = _extract_tile(row)
                if tile is not None and open_by_tile.get((seat, tile)):
                    idx = open_by_tile[(seat, tile)].pop(0)
                    attempts[idx].confirmed = True
                    attempts[idx].explicit_outcome = True
                    stats["confirmed_builds"] += 1
            elif ev_name == "ring_impossible":
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind="BT_WALL",
                        tile=_extract_tile(row),
                        size=1,
                        reason="no_free_place",
                        source="event_ring_impossible",
                        detail="ring_impossible",
                    )
                )
            continue

        if kind == "decision":
            seat = int(row.get("seat", row.get("player", seat_ctx)))
            tick = int(row.get("tick", 0))
            bt = normalize_building_kind(
                row.get("wanted"),
                mapper=row.get("mapper"),
                runtime_type=row.get("building_type"),
            )
            tile = _extract_tile(row)
            bsize = _building_size(bt, row.get("size"))
            ans = str(row.get("answer") or "").lower()
            missing = _extract_missing_from_mapping(row)

            if ans == "queued":
                stats["queued_commands"] += 1
                att = _MutableAttempt(
                    tick=tick,
                    seat=seat,
                    building_kind=bt,
                    tile=tile,
                    size=bsize,
                    reason="accepted",
                    source="decision",
                    detail="queued",
                    queued=True,
                )
                attempts.append(att)
                idx = len(attempts) - 1
                open_exact[(seat, bt, tile, tick)] = idx
                open_by_site[(seat, bt, tile)].append(idx)
                if tile is not None:
                    open_by_tile[(seat, tile)].append(idx)
            elif ans == "not_stamped":
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=bsize,
                        reason="not_stamped",
                        source="decision",
                        detail="decision:not_stamped",
                        explicit_outcome=True,
                    )
                )
            elif ans in ("no_place", "tree_full"):
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=bsize,
                        reason="no_free_place",
                        source="decision",
                        detail=f"decision:{ans}",
                        explicit_outcome=True,
                    )
                )
            elif ans == "no_answer":
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=bsize,
                        reason="other",
                        source="decision",
                        detail="decision:no_answer",
                        explicit_outcome=True,
                    )
                )
            else:
                # refused or custom answer
                if missing:
                    reason, detail = "missing_resources", f"missing:{','.join(missing)}"
                elif row.get("reason") or row.get("fail_reason") is not None:
                    fc = (
                        int(row["fail_reason"]) if isinstance(row.get("fail_reason"), int) else None
                    )
                    reason, detail, res_m = _normalize_reason_text(
                        str(row.get("reason") or ""), fail_code=fc
                    )
                    missing = missing or res_m
                else:
                    reason, detail = "other", f"decision:{ans or 'refused'}"
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=bsize,
                        reason=reason,
                        source="decision",
                        detail=detail,
                        missing_resources=missing,
                        game_fail_code=row.get("fail_reason")
                        if isinstance(row.get("fail_reason"), int)
                        else None,
                    )
                )
            continue

        if kind == "outcome":
            res_str = str(row.get("result") or "").lower()
            if res_str not in ("confirmed", "not_built"):
                continue
            seat = int(row.get("seat", row.get("player", seat_ctx)))
            tick = int(row.get("tick", 0))
            order_tick = int(row.get("order_tick", tick))
            bt = normalize_building_kind(row.get("wanted"))
            tile = _extract_tile(row)
            idx = open_exact.pop((seat, bt, tile, order_tick), None)
            if idx is None and open_by_site.get((seat, bt, tile)):
                idx = open_by_site[(seat, bt, tile)].pop(0)
            if idx is not None:
                att = attempts[idx]
                att.explicit_outcome = True
                if res_str == "confirmed":
                    att.reason = "accepted"
                    att.confirmed = True
                    att.detail = f"confirmed@tick_{tick}"
                    stats["confirmed_builds"] += 1
                else:
                    att.reason = "unconfirmed_timeout"
                    att.confirmed = False
                    att.detail = f"not_built@tick_{tick}"
            else:
                if res_str == "confirmed":
                    stats["confirmed_builds"] += 1
                attempts.append(
                    _MutableAttempt(
                        tick=order_tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=_building_size(bt),
                        reason="accepted" if res_str == "confirmed" else "unconfirmed_timeout",
                        source="outcome",
                        detail=f"outcome:{res_str}@tick_{tick}",
                        confirmed=res_str == "confirmed",
                        explicit_outcome=True,
                    )
                )
            continue

        if kind == "order":
            verb = str(row.get("verb") or "").lower()
            if verb not in ("wall", "lay", "mark", "build"):
                continue
            seat = int(row.get("seat", row.get("player", seat_ctx)))
            tick = int(row.get("tick", 0))
            bt = (
                normalize_building_kind(
                    row.get("wanted") or row.get("building_kind"),
                    mapper=row.get("mapper"),
                )
                if (row.get("wanted") or row.get("building_kind") or row.get("mapper") is not None)
                else ("BT_MOAT" if verb == "mark" else "BT_WALL")
            )
            tile = _extract_tile(row)
            ans = str(row.get("answer") or "").lower()
            missing = _extract_missing_from_mapping(row)

            if ans == "queued":
                stats["queued_commands"] += 1
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=_building_size(bt, row.get("size")),
                        reason="accepted",
                        source=f"order_{verb}",
                        detail=f"order:{verb}:queued",
                        queued=True,
                    )
                )
            elif ans == "not_stamped":
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=_building_size(bt, row.get("size")),
                        reason="not_stamped",
                        source=f"order_{verb}",
                        detail=f"order:{verb}:not_stamped",
                        explicit_outcome=True,
                    )
                )
            elif ans in ("no_way", "no_place"):
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=_building_size(bt, row.get("size")),
                        reason="no_free_place",
                        source=f"order_{verb}",
                        detail=f"order:{verb}:{ans}",
                        explicit_outcome=True,
                    )
                )
            else:
                if missing:
                    reason, detail = "missing_resources", f"missing:{','.join(missing)}"
                else:
                    reason, detail, res_m = _normalize_reason_text(
                        str(row.get("reason") or ans or "refused"),
                        fail_code=row.get("fail_reason")
                        if isinstance(row.get("fail_reason"), int)
                        else None,
                    )
                    missing = missing or res_m
                attempts.append(
                    _MutableAttempt(
                        tick=tick,
                        seat=seat,
                        building_kind=bt,
                        tile=tile,
                        size=_building_size(bt, row.get("size")),
                        reason=reason,
                        source=f"order_{verb}",
                        detail=detail,
                        missing_resources=missing,
                    )
                )
            continue

        # Generic / sandbox build-attempt dicts (e.g. speed_run.jsonl / unit test records)
        step = str(row.get("step") or "").lower()
        is_build_dict = (
            kind == "build_attempt"
            or step in ("build", "refused", "placed", "placed_after_retry", "not_built", "give_up")
            or any(
                k in row
                for k in (
                    "building_kind",
                    "mapper",
                    "abgesetzt",
                    "place_check",
                    "tile_result",
                    "units_on",
                )
            )
        )
        if not is_build_dict:
            continue

        seat = int(row.get("seat", row.get("player", seat_ctx)))
        tick = int(row.get("tick", 0))
        bt = normalize_building_kind(
            row.get("building_kind") or row.get("wanted") or row.get("building") or row.get("type"),
            mapper=row.get("mapper"),
        )
        tile = _extract_tile(row)
        bsize = _building_size(bt, row.get("size"))
        missing = _extract_missing_from_mapping(row)
        fail_code = (
            int(row["fail_reason"])
            if isinstance(row.get("fail_reason"), int)
            else int(row["grund"])
            if isinstance(row.get("grund"), int)
            else None
        )

        # Determine whether this attempt succeeded or failed
        explicit_ok = row.get("accepted")
        if explicit_ok is None and "ok" in row:
            explicit_ok = row["ok"]
        if explicit_ok is None and "built" in row:
            explicit_ok = row["built"]
        if explicit_ok is None and step in ("placed", "placed_after_retry"):
            explicit_ok = True
        if explicit_ok is None and step in ("refused", "not_built", "give_up"):
            explicit_ok = False
        if explicit_ok is None and "abgesetzt" in row:
            explicit_ok = bool(row["abgesetzt"])
        if explicit_ok is None and str(row.get("reason") or "").lower() == "accepted":
            explicit_ok = True

        if explicit_ok is True and str(row.get("result") or "").lower() != "not_built":
            stats["queued_commands"] += 1
            stats["confirmed_builds"] += 1
            attempts.append(
                _MutableAttempt(
                    tick=tick,
                    seat=seat,
                    building_kind=bt,
                    tile=tile,
                    size=bsize,
                    reason="accepted",
                    source=step or str(kind or "record"),
                    detail=str(row.get("detail") or "accepted"),
                    queued=True,
                    confirmed=True,
                    explicit_outcome=True,
                )
            )
            continue

        # Refused / unconfirmed attempt: classify with OpenSHC + per-tile branch priority
        reason = "other"
        detail = ""
        if row.get("not_stamped") is True or str(row.get("answer") or "").lower() == "not_stamped":
            reason, detail = "not_stamped", "not_stamped"
        elif missing:
            reason, detail = "missing_resources", f"missing:{','.join(missing)}"
        elif row.get("reason"):
            reason, detail, res_m = _normalize_reason_text(str(row["reason"]), fail_code=fail_code)
            missing = missing or res_m
        elif row.get("units_on"):
            units_on = row["units_on"]
            non_chickens = (
                [
                    u
                    for u in units_on
                    if not (
                        isinstance(u, Mapping)
                        and int(u.get("typ", u.get("type", u.get("kind", 0)))) == CHICKEN_UNIT_KIND
                    )
                ]
                if isinstance(units_on, (list, tuple))
                else [units_on]
            )
            if non_chickens:
                reason = "occupied_by_unit"
                detail = f"units_on:{len(non_chickens)}"
        elif row.get("tile_result") == 2:
            reason, detail = "occupied_by_building", "BTPR_OCCUPIED_BY_BUILDING"
        elif row.get("place_check") and isinstance(row["place_check"], str):
            ch = row["place_check"].strip()[:1]
            if ch:
                reason, detail, pc_code = _parse_platzkarte_char(ch)
                fail_code = fail_code if fail_code is not None else pc_code
                if reason == "accepted":
                    reason, detail = "unconfirmed_timeout", "place_check_ok_but_not_built"
        elif fail_code is not None and fail_code in OPENSHC_FAIL_REASONS:
            reason, enum_name, _ = OPENSHC_FAIL_REASONS[fail_code]
            detail = f"{enum_name}({fail_code})"
        elif (
            step in ("not_built", "give_up") or str(row.get("result") or "").lower() == "not_built"
        ):
            reason, detail = "unconfirmed_timeout", step or "not_built"

        attempts.append(
            _MutableAttempt(
                tick=tick,
                seat=seat,
                building_kind=bt,
                tile=tile,
                size=bsize,
                reason=reason,
                source=step or str(kind or "record"),
                detail=detail or "refused",
                missing_resources=missing,
                game_fail_code=fail_code,
            )
        )


def _apply_crosscheck(
    attempts: list[_MutableAttempt],
    checker: _TraceCrossChecker,
    stats: dict[str, int],
) -> None:
    """Gegenprobe: reconcile queued / ambiguous attempts against live `MatchTrace` state."""
    if not checker.has_lives:
        return

    confirmed_indices = checker.match_confirmed_attempts(attempts)
    for idx, att in enumerate(attempts):
        # 1. Queued command not yet confirmed by an explicit outcome: 1-to-1 building match
        if att.queued and not att.confirmed and not att.explicit_outcome:
            if idx in confirmed_indices:
                att.reason = "accepted"
                att.confirmed = True
                att.cross_checked = True
                stats["confirmed_builds"] += 1
                continue
            # If trace actually contains buildings (lives/snapshots), absence is meaningful!
            if checker.buildings_list:
                diag = checker.diagnose_tile_blocker(
                    att.seat, att.building_kind, att.tile, att.size, att.tick
                )
                att.cross_checked = True
                stats["unconfirmed_queued"] += 1
                if diag is not None:
                    att.reason, att.detail, att.missing_resources = diag
                    stats["reclassified_by_crosscheck"] += 1
                else:
                    att.reason = "unconfirmed_timeout"
                    att.detail = f"{att.detail};crosscheck:not_found_in_eye"
                    stats["reclassified_by_crosscheck"] += 1
                continue

        # 2. Explicit `not_built` or generic `other` refusal: enrich with exact per-tile blocker
        if att.reason in ("unconfirmed_timeout", "other") and att.tile is not None:
            diag = checker.diagnose_tile_blocker(
                att.seat, att.building_kind, att.tile, att.size, att.tick
            )
            if diag is not None:
                att.reason, att.detail, att.missing_resources = diag
                att.cross_checked = True
                stats["reclassified_by_crosscheck"] += 1


def _streak_candidate(
    seat: int,
    bt: str,
    tile: tuple[int, int] | None,
    cur_start: int | None,
    cur_end: int,
    cur_count: int,
    cur_reasons: collections.Counter[str],
) -> dict[str, Any] | None:
    if cur_start is None or cur_count == 0:
        return None
    return {
        "seat": seat,
        "building_kind": bt,
        "tile": [tile[0], tile[1]] if tile is not None else None,
        "rejected_attempts": cur_count,
        "first_tick": cur_start,
        "last_tick": cur_end,
        "tick_span": max(0, cur_end - cur_start),
        "dominant_reason": cur_reasons.most_common(1)[0][0],
    }


def _better_streak(
    best: dict[str, Any] | None, cand: dict[str, Any] | None
) -> dict[str, Any] | None:
    if cand is None:
        return best
    if best is None or (cand["tick_span"], cand["rejected_attempts"]) > (
        best["tick_span"],
        best["rejected_attempts"],
    ):
        return cand
    return best


def _longest_rejection_streak(attempts: Sequence[BuildAttempt]) -> dict[str, Any] | None:
    """Find the longest consecutive refusal streak for any `(seat, building_kind, tile)`."""
    by_key: dict[tuple[int, str, tuple[int, int] | None], list[BuildAttempt]] = (
        collections.defaultdict(list)
    )
    for att in attempts:
        by_key[(att.seat, att.building_kind, att.tile)].append(att)

    best: dict[str, Any] | None = None
    for (seat, bt, tile), group in by_key.items():
        group.sort(key=lambda a: a.tick)
        cur_start: int | None = None
        cur_end = 0
        cur_count = 0
        cur_reasons: collections.Counter[str] = collections.Counter()

        for att in group:
            if att.reason == "accepted":
                best = _better_streak(
                    best,
                    _streak_candidate(seat, bt, tile, cur_start, cur_end, cur_count, cur_reasons),
                )
                cur_start = None
                cur_count = 0
                cur_reasons.clear()
            else:
                if cur_start is None:
                    cur_start = att.tick
                cur_end = att.tick
                cur_count += 1
                cur_reasons[att.reason] += 1
        best = _better_streak(
            best,
            _streak_candidate(seat, bt, tile, cur_start, cur_end, cur_count, cur_reasons),
        )
    return best


def analyze_build_attempts(
    records_or_log: MatchTrace | str | os.PathLike[str] | Iterable[Any],
    *,
    seat: int | None = None,
    log_path: str | os.PathLike[str] | None = None,
    record_path: str | os.PathLike[str] | None = None,
) -> BuildCounterReport:
    """Analyze every build attempt and refusal branch across players, kinds, and tiles (#368)."""
    attempts_mut: list[_MutableAttempt] = []
    stats: dict[str, int] = {
        "queued_commands": 0,
        "confirmed_builds": 0,
        "unconfirmed_queued": 0,
        "reclassified_by_crosscheck": 0,
        "place_searches": 0,
        "empty_place_searches": 0,
    }
    source_path: str | None = None
    trace: MatchTrace | None = None
    default_seat = seat if seat is not None else 1

    if isinstance(records_or_log, MatchTrace):
        trace = records_or_log
        source_path = trace.source_path
        default_seat = trace.resolve_seat(seat) if seat is None else seat
        _ingest_dict_records(
            (*trace.decisions, *trace.outcomes, *trace.orders, *trace.events),
            attempts_mut,
            stats,
            default_seat=default_seat,
        )
        if trace.source_kind == "ucp_log" and os.path.isfile(trace.source_path):
            with io.open(trace.source_path, encoding="utf-8", errors="replace") as handle:
                _ingest_text_lines(handle, attempts_mut, stats, default_seat=default_seat)
    elif isinstance(records_or_log, (str, os.PathLike)):
        raw_str = str(records_or_log)
        if isinstance(records_or_log, str) and ("\n" in raw_str or not os.path.exists(raw_str)):
            # Direct multiline or single-line raw log string
            _ingest_text_lines(raw_str.splitlines(), attempts_mut, stats, default_seat=default_seat)
        else:
            source_path = str(Path(records_or_log))
            lower = source_path.lower()
            if lower.endswith((".log", ".txt")):
                with io.open(source_path, encoding="utf-8", errors="replace") as handle:
                    _ingest_text_lines(handle, attempts_mut, stats, default_seat=default_seat)
            elif lower.endswith(".json") and not lower.endswith(".jsonl"):
                with io.open(source_path, encoding="utf-8", errors="replace") as handle:
                    data = json.load(handle)
                if isinstance(data, list):
                    _ingest_dict_records(data, attempts_mut, stats, default_seat=default_seat)
                elif isinstance(data, dict):
                    if "attempts" in data and isinstance(data["attempts"], list):
                        _ingest_dict_records(
                            data["attempts"], attempts_mut, stats, default_seat=default_seat
                        )
                    else:
                        trace = load_recording(
                            source_path, record_path=record_path, log_path=log_path
                        )
                        default_seat = trace.resolve_seat(seat) if seat is None else seat
                        _ingest_dict_records(
                            (*trace.decisions, *trace.outcomes, *trace.orders, *trace.events),
                            attempts_mut,
                            stats,
                            default_seat=default_seat,
                        )
            else:
                # Stream JSONL(.gz): could be a match record, lives stream, or sandbox journal
                first_row: dict[str, Any] | None = None
                for row in iter_jsonl(source_path):
                    first_row = row
                    break
                if first_row is not None and (
                    "t" in first_row or "lives" in first_row or "letters" in first_row
                ):
                    trace = load_recording(source_path, record_path=record_path, log_path=log_path)
                    default_seat = trace.resolve_seat(seat) if seat is None else seat
                    _ingest_dict_records(
                        (*trace.decisions, *trace.outcomes, *trace.orders, *trace.events),
                        attempts_mut,
                        stats,
                        default_seat=default_seat,
                    )
                elif first_row is not None and first_row.get("kind") in (
                    "header",
                    "event",
                    "decision",
                    "outcome",
                    "order",
                    "snapshot",
                ):
                    trace = load_recording(source_path, record_path=record_path, log_path=log_path)
                    default_seat = trace.resolve_seat(seat) if seat is None else seat
                    _ingest_dict_records(
                        (*trace.decisions, *trace.outcomes, *trace.orders, *trace.events),
                        attempts_mut,
                        stats,
                        default_seat=default_seat,
                    )
                else:
                    _ingest_dict_records(
                        iter_jsonl(source_path), attempts_mut, stats, default_seat=default_seat
                    )
    else:
        text_buf: list[str] = []
        dict_buf: list[Mapping[str, Any]] = []
        for item in records_or_log:
            if isinstance(item, str):
                text_buf.append(item)
            elif isinstance(item, Mapping):
                dict_buf.append(item)
        if text_buf:
            _ingest_text_lines(text_buf, attempts_mut, stats, default_seat=default_seat)
        if dict_buf:
            _ingest_dict_records(dict_buf, attempts_mut, stats, default_seat=default_seat)

    # Optional companion match record or ucp3.log
    if record_path is not None and (trace is None or str(Path(record_path)) != trace.source_path):
        rec_trace = load_recording(record_path)
        if trace is None:
            trace = rec_trace
        _ingest_dict_records(
            (*rec_trace.decisions, *rec_trace.outcomes, *rec_trace.orders, *rec_trace.events),
            attempts_mut,
            stats,
            default_seat=rec_trace.resolve_seat(seat) if seat is None else seat,
        )

    companion_log: str | None = None
    if log_path is not None:
        companion_log = str(Path(log_path))
    elif source_path is not None and not source_path.lower().endswith((".log", ".txt")):
        sib = Path(source_path).with_name("ucp3.log")
        if sib.is_file() and str(sib) != source_path:
            companion_log = str(sib)
    if companion_log is not None and os.path.isfile(companion_log):
        with io.open(companion_log, encoding="utf-8", errors="replace") as handle:
            _ingest_text_lines(handle, attempts_mut, stats, default_seat=default_seat)

    # Run Gegenprobe against MatchTrace if available
    if trace is not None:
        _apply_crosscheck(attempts_mut, _TraceCrossChecker(trace), stats)

    # Optional seat filter
    if seat is not None:
        attempts_mut = [a for a in attempts_mut if a.seat == seat]

    final_attempts = tuple(
        BuildAttempt(
            tick=a.tick,
            seat=a.seat,
            building_kind=a.building_kind,
            tile=a.tile,
            reason=a.reason if a.reason in REFUSAL_REASONS else "other",
            source=a.source,
            detail=a.detail,
            missing_resources=a.missing_resources,
            game_fail_code=a.game_fail_code,
            cross_checked=a.cross_checked,
        )
        for a in sorted(attempts_mut, key=lambda x: (x.tick, x.seat, x.building_kind))
    )

    reason_counts = _empty_reason_counts()
    resource_counts = _empty_resource_counts()
    by_seat: dict[int, dict[str, int]] = {}
    by_kind: dict[str, dict[str, int]] = {}
    grouped: dict[tuple[int, str, tuple[int, int] | None], list[BuildAttempt]] = (
        collections.defaultdict(list)
    )

    for att in final_attempts:
        reason_counts[att.reason] += 1
        for res in att.missing_resources:
            if res in resource_counts:
                resource_counts[res] += 1
        by_seat.setdefault(att.seat, _empty_reason_counts())[att.reason] += 1
        by_kind.setdefault(att.building_kind, _empty_reason_counts())[att.reason] += 1
        grouped[(att.seat, att.building_kind, att.tile)].append(att)

    summaries: list[TileBuildSummary] = []
    for (g_seat, g_bt, g_tile), items in grouped.items():
        rc = _empty_reason_counts()
        mc = _empty_resource_counts()
        for it in items:
            rc[it.reason] += 1
            for res in it.missing_resources:
                if res in mc:
                    mc[res] += 1
        acc = rc["accepted"]
        rej = len(items) - acc
        refusal_only = [(r, c) for r, c in rc.items() if r != "accepted" and c > 0]
        dominant = (
            max(refusal_only, key=lambda pair: (pair[1], -REFUSAL_REASONS.index(pair[0])))[0]
            if refusal_only
            else None
        )
        t0 = min(it.tick for it in items)
        t1 = max(it.tick for it in items)
        summaries.append(
            TileBuildSummary(
                seat=g_seat,
                building_kind=g_bt,
                tile=g_tile,
                total_attempts=len(items),
                accepted=acc,
                rejected=rej,
                first_tick=t0,
                last_tick=t1,
                tick_span=t1 - t0,
                reason_counts=rc,
                missing_resource_counts=mc,
                dominant_refusal=dominant,
            )
        )

    summaries.sort(
        key=lambda s: (
            -s.rejected,
            -s.tick_span,
            -s.total_attempts,
            s.seat,
            s.building_kind,
            s.tile or (-1, -1),
        )
    )

    total = len(final_attempts)
    accepted_count = reason_counts["accepted"]
    rejected_count = total - accepted_count
    sum_branches = sum(reason_counts.values())
    seats_tuple = tuple(sorted(by_seat))
    first_tick = final_attempts[0].tick if final_attempts else 0
    last_tick = final_attempts[-1].tick if final_attempts else 0

    cross_check = {
        "total_attempts": total,
        "sum_of_branches": sum_branches,
        "accounting_balanced": total == sum_branches,
        "queued_commands": stats["queued_commands"],
        "confirmed_builds": stats["confirmed_builds"],
        "unconfirmed_queued": stats["unconfirmed_queued"],
        "reclassified_by_crosscheck": stats["reclassified_by_crosscheck"],
        "place_searches": stats["place_searches"],
        "empty_place_searches": stats["empty_place_searches"],
        "longest_rejection_streak": _longest_rejection_streak(final_attempts),
    }

    return BuildCounterReport(
        source_path=source_path,
        seat_filter=seat,
        seats=seats_tuple,
        first_tick=first_tick,
        last_tick=last_tick,
        total_attempts=total,
        accepted_count=accepted_count,
        rejected_count=rejected_count,
        acceptance_rate=round(accepted_count / total, 4) if total else 0.0,
        reason_counts=reason_counts,
        missing_resource_counts=resource_counts,
        by_seat_building_tile=tuple(summaries),
        by_building_kind=by_kind,
        by_seat=by_seat,
        cross_check=cross_check,
        attempts=final_attempts,
    )


def format_builds_markdown(report: BuildCounterReport, *, top: int = 20) -> str:
    """Export #368 Bau-Zähler diagnostic report as crisp Markdown."""
    lines = [
        "# Bau-Zähler Build-Refusal Report (#368)",
        "",
        f"- **Source:** `{report.source_path or '<in-memory>'}`"
        f" | **Seats:** {', '.join(str(s) for s in report.seats) or 'none'}"
        f" | **Ticks:** {report.first_tick}..{report.last_tick}",
        f"- **Attempts:** {report.total_attempts}"
        f" | **Accepted:** {report.accepted_count} ({report.acceptance_rate * 100:.1f}%)"
        f" | **Rejected:** {report.rejected_count}",
        f"- **Gegenprobe:** balanced=`{report.cross_check['accounting_balanced']}`"
        f" ({report.cross_check['sum_of_branches']}/{report.cross_check['total_attempts']})"
        f" | reclassified={report.cross_check['reclassified_by_crosscheck']}"
        f" | place_searches={report.cross_check['place_searches']}"
        f" (empty={report.cross_check['empty_place_searches']})",
    ]
    streak = report.cross_check.get("longest_rejection_streak")
    if streak:
        lines.append(
            f"- **Longest Rejection Streak:** seat {streak['seat']} `{streak['building_kind']}`"
            f" @ `{tuple(streak['tile']) if streak['tile'] else None}` — "
            f"{streak['rejected_attempts']} rejections across {streak['tick_span']} ticks "
            f"({streak['first_tick']}..{streak['last_tick']}, dominant: `{streak['dominant_reason']}`)"
        )

    lines.extend(
        ["", "## Refusal Branch Breakdown", "", "| Branch | Count | Share |", "|---|---:|---:|"]
    )
    denom = max(1, report.total_attempts)
    for reason in REFUSAL_REASONS:
        cnt = report.reason_counts[reason]
        if cnt > 0 or reason == "accepted":
            lines.append(f"| `{reason}` | {cnt} | {cnt / denom * 100:.1f}% |")

    if any(report.missing_resource_counts.values()):
        res_parts = [f"`{r}`={c}" for r, c in report.missing_resource_counts.items() if c > 0]
        lines.extend(["", f"- **Missing Resources:** {', '.join(res_parts)}"])

    if report.by_seat_building_tile:
        lines.extend(
            [
                "",
                "## Top Per-(Seat, Building, Tile) Hotspots",
                "",
                "| Seat | Building | Tile | Total | Accepted | Rejected | Span (ticks) | Dominant Refusal |",
                "|---:|---|---|---:|---:|---:|---:|---|",
            ]
        )
        for row in report.by_seat_building_tile[:top]:
            tile_s = f"`({row.tile[0]}, {row.tile[1]})`" if row.tile is not None else "`-`"
            dom = f"`{row.dominant_refusal}`" if row.dominant_refusal else "`-`"
            lines.append(
                f"| {row.seat} | `{row.building_kind}` | {tile_s} | {row.total_attempts} "
                f"| {row.accepted} | {row.rejected} | {row.tick_span} | {dom} |"
            )

    return "\n".join(lines) + "\n"


def format_builds_json(report: BuildCounterReport, *, include_attempts: bool = False) -> str:
    """Export #368 Bau-Zähler diagnostic report as structured JSON."""
    return (
        json.dumps(report.to_dict(include_attempts=include_attempts), indent=2, ensure_ascii=False)
        + "\n"
    )


__all__ = [
    "BuildAttempt",
    "BuildCounterReport",
    "DEFAULT_COSTS",
    "MAPPER_TO_BUILDING",
    "OPENSHC_FAIL_REASONS",
    "REFUSAL_REASONS",
    "RESOURCE_KINDS",
    "TileBuildSummary",
    "analyze_build_attempts",
    "format_builds_json",
    "format_builds_markdown",
    "normalize_building_kind",
]
