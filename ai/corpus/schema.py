"""Immutable OpenSHC-grounded balance schema for Stronghold Crusader 1.41 & UCP3 mods.

100% Python stdlib-only. Every ID, cost, delivery, threshold, and table matches
OpenSHC (`src/OpenSHC/`) and UCP3 `rebalancer-1.1.9` (`constants.lua` / `init.lua`).
"""

from __future__ import annotations

import collections
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping, Sequence

_EMPTY_MAP: Mapping = MappingProxyType({})


def _empty_map() -> Mapping:
    return _EMPTY_MAP


# --- OpenSHC BuildingType IDs (OpenSHC/Map/Buildings/BuildingType.hpp) ---
BT_NONE = 0
BT_HOVEL = 1
BT_HOUSE = 2
BT_WOODCUTTERSHUT = 3
BT_OXTETHER = 4
BT_IRONMINE = 5
BT_PITCHRIG = 6
BT_HUNTERSHUT = 7
BT_MERCENARYPOST = 8
BT_BARRACKS = 9
BT_STOCKPILE = 10
BT_ARMORY = 11
BT_FLETCHER = 12
BT_BLACKSMITH = 13
BT_POLETURNER = 14
BT_ARMOURER = 15
BT_TANNER = 16
BT_BAKERY = 17
BT_BREWERY = 18
BT_GRANARY = 19
BT_QUARRY = 20
BT_QUARRYSTOCKPILE = 21
BT_INN = 22
BT_APOTHECARY = 23
BT_ENGINEERSGUILD = 24
BT_TUNNELERSGUILD = 25
BT_MARKETPLACE = 26
BT_WELL = 27
BT_OILSMELTER = 28
BT_SIEGETENT = 29
BT_WHEATFARM = 30
BT_HOPFARM = 31
BT_APPLEFARM = 32
BT_DAIRYFARM = 33
BT_MILL = 34
BT_STABLES = 35
BT_CHAPEL = 36
BT_CHURCH = 37
BT_CATHEDRAL = 38
BT_MANORHOUSE = 40
BT_STONEKEEP = 41
BT_STRONGHOLD = 42
BT_KEEPFOUR = 43
BT_KEEPFIVE = 44
BT_GATEHOUSELARGE = 45
BT_GATEHOUSESMALL = 46
BT_WOODGATE1 = 47
BT_DRAWBRIDGE = 49
BT_FIREBALLISTA = 54
BT_GALLOWS = 62
BT_STOCKS = 63
BT_WITCHHOIST = 64
BT_MAYPOLE = 65
BT_GARDEN = 66
BT_KILLINGPIT = 67
BT_PITCHDITCH = 68
BT_WATERPOT = 70
BT_TOWER1 = 74
BT_TOWER2 = 75
BT_TOWER3 = 76
BT_TOWER4 = 77
BT_TOWER5 = 78
BT_CATAPULT = 80
BT_TREBUCHET = 81
BT_BATTERINGRAM = 82
BT_SIEGETOWER = 83
BT_SHIELD = 84
BT_MANGONEL = 86
BT_BALLISTA = 87
BT_CESSPIT = 91
BT_BURNINGSTAKE = 92
BT_GIBBET = 93
BT_DUNGEON = 94
BT_STRETCHINGRACK = 95
BT_RACKFLOGGING = 96
BT_CHOPPINGBLOCK = 97
BT_DUNKINGSTOOL = 98
BT_DOGCAGE = 99
BT_STATUE = 100
BT_SHRINE = 101
BT_BEEHIVE = 102
BT_DANCINGBEAR = 103
BT_POND = 104
BT_BEARCAVE = 105

# --- OpenSHC ResourceType IDs (OpenSHC/Game/Resources/ResourceType.hpp) ---
RT_LOGS = 1
RT_WOOD = 2
RT_HOPS = 3
RT_STONE = 4
RT_PARTIALSTONE = 5
RT_IRON = 6
RT_PITCH = 7
RT_PARTIALPITCH = 8
RT_WHEAT = 9
RT_BREAD = 10
RT_CHEESE = 11
RT_MEAT = 12
RT_APPLE = 13
RT_ALE = 14
RT_GOLD = 15
RT_FLOUR = 16
RT_BOW = 17
RT_CROSSBOW = 18
RT_SPEAR = 19
RT_PIKE = 20
RT_MACE = 21
RT_SWORD = 22
RT_LEATHERARMOR = 23
RT_IRONARMOR = 24

RESOURCE_NAME_TO_ID: Mapping[str, int] = MappingProxyType(
    {
        "logs": RT_LOGS,
        "wood": RT_WOOD,
        "hops": RT_HOPS,
        "stone": RT_STONE,
        "partial_stone": RT_PARTIALSTONE,
        "partialstone": RT_PARTIALSTONE,
        "iron": RT_IRON,
        "pitch": RT_PITCH,
        "partial_pitch": RT_PARTIALPITCH,
        "partialpitch": RT_PARTIALPITCH,
        "wheat": RT_WHEAT,
        "bread": RT_BREAD,
        "cheese": RT_CHEESE,
        "meat": RT_MEAT,
        "apple": RT_APPLE,
        "apples": RT_APPLE,
        "fruit": RT_APPLE,
        "ale": RT_ALE,
        "beer": RT_ALE,
        "gold": RT_GOLD,
        "flour": RT_FLOUR,
        "bow": RT_BOW,
        "bows": RT_BOW,
        "crossbow": RT_CROSSBOW,
        "crossbows": RT_CROSSBOW,
        "spear": RT_SPEAR,
        "spears": RT_SPEAR,
        "pike": RT_PIKE,
        "pikes": RT_PIKE,
        "mace": RT_MACE,
        "maces": RT_MACE,
        "sword": RT_SWORD,
        "swords": RT_SWORD,
        "leather": RT_LEATHERARMOR,
        "leather_armor": RT_LEATHERARMOR,
        "leatherarmor": RT_LEATHERARMOR,
        "armor": RT_IRONARMOR,
        "armour": RT_IRONARMOR,
        "iron_armor": RT_IRONARMOR,
        "ironarmor": RT_IRONARMOR,
    }
)

_ID_TO_RESOURCE_NAMES: Mapping[int, tuple[str, ...]] = MappingProxyType(
    {
        rid: tuple(name for name, mapped in RESOURCE_NAME_TO_ID.items() if mapped == rid)
        for rid in frozenset(RESOURCE_NAME_TO_ID.values())
    }
)


def normalize_goods(raw_goods: Mapping | None) -> dict[int, int]:
    """Normalize a goods mapping with int, numeric-string, or named string keys into `{ResourceType: int}`."""
    if not raw_goods:
        return {}
    normalized: dict[int, int] = {}
    for key, val in raw_goods.items():
        rid: int | None = None
        if isinstance(key, int) and not isinstance(key, bool):
            rid = key
        elif isinstance(key, str):
            low = key.strip().lower()
            if low in RESOURCE_NAME_TO_ID:
                rid = RESOURCE_NAME_TO_ID[low]
            elif low.isdigit():
                rid = int(low)
        if rid is not None:
            normalized[rid] = int(val)
    return normalized


def goods_get(goods: Mapping | None, ware: int, default: int = 0) -> int:
    """Read stock of `ware` from a goods mapping keyed by int ID, numeric string, or canonical name."""
    if not goods:
        return default
    if ware in goods:
        return int(goods[ware])
    s_ware = str(ware)
    if s_ware in goods:
        return int(goods[s_ware])
    for alias in _ID_TO_RESOURCE_NAMES.get(ware, ()):
        if alias in goods:
            return int(goods[alias])
    return default


# --- OpenSHC UnitType IDs (OpenSHC/Map/Units/UnitType.hpp) ---
UT_NONE = 0
UT_PEASANT = 1
UT_BURNINGMAN = 2
UT_WOODCUTTER = 3
UT_FLETCHER = 4
UT_TUNNELER = 5
UT_HUNTER = 6
UT_QUARRYMASON = 7
UT_QUARRYWORKER = 8
UT_QUARRYOX = 9
UT_PITCHMAN = 10
UT_WHEATFARMER = 11
UT_HOPSFARMER = 12
UT_APPLEFARMER = 13
UT_DAIRYFARMER = 14
UT_MILLER = 15
UT_BAKER = 16
UT_BREWER = 17
UT_POLETURNER = 18
UT_SMITH = 19
UT_ARMORER = 20
UT_TANNER = 21
UT_E_ARCHER = 22
UT_E_XBOW = 23
UT_E_SPEAR = 24
UT_E_PIKE = 25
UT_E_MACE = 26
UT_E_SWORD = 27
UT_E_KNIGHT = 28
UT_E_LADDER = 29
UT_E_ENGINEER = 30
UT_MINER = 31
UT_TRANSPORTMINER = 32
UT_PRIEST = 33
UT_HEALER = 34
UT_DRUNK = 35
UT_INNKEEPER = 36
UT_E_MONK = 37
UT_E_ARCHER_DEBUG = 38
UT_S_CATAPULT = 39
UT_S_TREBUCHET = 40
UT_S_MANGONEL = 41
UT_TRADER = 42
UT_TRADERHORSE = 43
UT_ANTELOPESHDEER = 44
UT_LIONSHWOLF = 45
UT_RABBIT = 46
UT_CAMELSHBEAR = 47
UT_CROW = 48
UT_SEAGULL = 49
UT_S_SIEGETENT = 50
UT_COW = 51
UT_HUNTERDOG = 52
UT_FIREFIGHTER = 53
UT_GHOST = 54
UT_LORD = 55
UT_LADY = 56
UT_JESTER = 57
UT_S_TOWER = 58
UT_S_BATTERINGRAM = 59
UT_S_SHIELD = 60
UT_S_BALLISTA = 61
UT_CHICKEN = 62
UT_MOTHER = 63
UT_CHILD = 64
UT_JUGGLER = 65
UT_FIREEATER = 66
UT_CAGEDOG = 67
UT_BURNING_ANIMAL_BIG = 68
UT_BURNING_ANIMAL_SMALL = 69
UT_A_ARCHER = 70
UT_A_SLAVE = 71
UT_A_SLINGER = 72
UT_A_ASSASSIN = 73
UT_A_HARCHER = 74
UT_A_SWORDSMAN = 75
UT_A_FIRETHROWER = 76
UT_S_FBALLISTA = 77
UT_UNKNOWN2 = 78
UT_UNKNOWN3 = 79

# --- Canonical SHC 1.41 HD (3BB0A8C1) 80x80 Melee Matrix & UNIT_CAN_MELEE ---
# Extracted directly from DAT_UnitPropertiesDefinedData (base 0x00B4DF4C):
#   MELEE_DAMAGE[80][80] @ +0x0F14 (VA 0x00B4EE60, 25,600 bytes LE int32, row-major attacker x defender)
#   UNIT_CAN_MELEE[80]   @ +0x7B34 (VA 0x00B55A80, 320 bytes LE int32)
MELEE_MATRIX_DIM = 80
REBALANCER_MELEE_DEFENDER_INDICES: tuple[int, ...] = tuple(range(1, 78))
VANILLA_MELEE_MATRIX_SHA256 = "2b87aec0d5d5783d4dcf59cfa73106e9bc8a34e9e797f4bfc704694fd6eb3510"

_VANILLA_CAN_MELEE_IDS: frozenset[int] = frozenset(
    {
        3,
        5,
        6,
        7,
        19,
        21,
        22,
        23,
        24,
        25,
        26,
        27,
        28,
        35,
        37,
        45,
        52,
        55,
        57,
        67,
        70,
        71,
        72,
        73,
        74,
        75,
        76,
    }
)
VANILLA_UNIT_CAN_MELEE: tuple[bool, ...] = tuple(
    uid in _VANILLA_CAN_MELEE_IDS for uid in range(MELEE_MATRIX_DIM)
)


def _build_vanilla_melee_matrix() -> tuple[tuple[int, ...], ...]:
    """Reconstruct the exact bit-for-bit SHC 1.41 HD (3BB0A8C1) 80x80 MELEE_DAMAGE table."""
    specs: tuple[tuple[tuple[int, ...], int, dict[int, int]], ...] = (
        (
            (
                0,
                1,
                2,
                4,
                9,
                10,
                11,
                12,
                13,
                14,
                15,
                16,
                17,
                18,
                20,
                21,
                29,
                30,
                31,
                32,
                33,
                34,
                35,
                36,
                38,
                39,
                40,
                41,
                42,
                43,
                44,
                46,
                48,
                49,
                50,
                51,
                53,
                54,
                56,
                57,
                58,
                59,
                60,
                61,
                62,
                63,
                64,
                65,
                66,
                68,
                69,
                78,
                79,
            ),
            2,
            {50: 0},
        ),
        ((3, 7, 8), 20, {50: 0, 54: 2, 68: 2, 69: 2, 71: 40, 72: 30, 78: 2, 79: 2}),
        ((5,), 25, {50: 0, 54: 2, 68: 2, 69: 2, 71: 40, 72: 30, 78: 2, 79: 2}),
        ((6,), 10, {45: 20, 50: 0, 54: 1, 67: 20, 68: 2, 69: 2, 71: 20, 72: 15, 78: 2, 79: 2}),
        ((19,), 20, {50: 0, 54: 2, 68: 2, 69: 2, 71: 30, 72: 25, 78: 2, 79: 2}),
        ((22, 23, 71), 10, {40: 2, 50: 0, 54: 1, 68: 2, 69: 2, 71: 20, 72: 20, 78: 2, 79: 2}),
        ((24,), 20, {29: 100, 40: 6, 50: 0, 54: 2, 68: 2, 69: 2, 71: 40, 72: 30, 78: 2, 79: 2}),
        ((25,), 20, {29: 100, 40: 12, 50: 0, 54: 2, 68: 2, 69: 2, 71: 40, 72: 40, 78: 2, 79: 2}),
        (
            (26,),
            75,
            {
                0: 20,
                27: 25,
                28: 25,
                40: 20,
                50: 0,
                54: 7,
                68: 2,
                69: 2,
                71: 150,
                72: 120,
                78: 2,
                79: 2,
            },
        ),
        (
            (27, 75),
            100,
            {
                0: 20,
                27: 50,
                28: 50,
                40: 40,
                50: 0,
                54: 10,
                68: 2,
                69: 2,
                71: 200,
                72: 150,
                78: 2,
                79: 2,
            },
        ),
        (
            (28,),
            80,
            {
                0: 20,
                27: 50,
                28: 50,
                40: 30,
                50: 0,
                54: 8,
                68: 2,
                69: 2,
                71: 160,
                72: 120,
                78: 2,
                79: 2,
            },
        ),
        ((37,), 50, {50: 0, 54: 5, 68: 2, 69: 2, 71: 80, 72: 80, 78: 2, 79: 2}),
        ((45, 47), 100, {50: 0, 54: 10, 68: 2, 69: 2, 78: 2, 79: 2}),
        ((52,), 10, {46: 50, 50: 0, 54: 1, 68: 2, 69: 2, 71: 20, 72: 15, 78: 2, 79: 2}),
        ((55,), 150, {50: 0, 54: 10, 68: 2, 69: 2, 71: 200, 72: 200, 78: 2, 79: 2}),
        ((67,), 50, {50: 0, 54: 5, 68: 2, 69: 2, 78: 2, 79: 2}),
        (
            (70,),
            10,
            {
                22: 15,
                23: 15,
                24: 15,
                25: 15,
                26: 15,
                27: 15,
                28: 15,
                40: 2,
                50: 0,
                54: 1,
                68: 2,
                69: 2,
                70: 20,
                71: 30,
                72: 30,
                73: 20,
                74: 20,
                75: 20,
                76: 20,
                77: 20,
                78: 2,
                79: 2,
            },
        ),
        ((72, 74), 20, {40: 2, 50: 0, 54: 1, 68: 2, 69: 2, 71: 25, 72: 25, 78: 2, 79: 2}),
        ((73,), 80, {40: 2, 50: 0, 54: 1, 68: 2, 69: 2, 71: 250, 72: 250, 78: 2, 79: 2}),
        ((76,), 15, {40: 2, 50: 0, 54: 1, 68: 2, 69: 2, 71: 25, 78: 2, 79: 2}),
        ((77,), 10, {40: 2, 50: 0, 54: 1, 68: 2, 69: 2, 71: 20, 78: 2, 79: 2}),
    )
    rows: list[tuple[int, ...] | None] = [None] * MELEE_MATRIX_DIM
    for att_ids, default_val, overrides in specs:
        row = [default_val] * MELEE_MATRIX_DIM
        for def_id, val in overrides.items():
            row[def_id] = val
        frozen_row = tuple(row)
        for att in att_ids:
            rows[att] = frozen_row
    assert all(r is not None for r in rows), "Incomplete VANILLA_MELEE_MATRIX specification"
    return tuple(r for r in rows if r is not None)


VANILLA_MELEE_MATRIX: tuple[tuple[int, ...], ...] = _build_vanilla_melee_matrix()


def _modal_melee_value(row: Sequence[int]) -> int:
    """Modal melee damage across rebalancer defender indices 1..77 (tie-broken by UT_E_ARCHER)."""
    counts = collections.Counter(row[d] for d in REBALANCER_MELEE_DEFENDER_INDICES)
    return max(counts.keys(), key=lambda v: (counts[v], v == row[UT_E_ARCHER], -v))


def build_melee_matrix(
    base_matrix: Sequence[Sequence[int]] = VANILLA_MELEE_MATRIX,
    unit_base_melee: Mapping[int, int | None] | None = None,
    unit_melee_vs: Mapping[int, Mapping[int, int | None]] | None = None,
) -> tuple[tuple[int, ...], ...]:
    """Overlay `baseMeleeDamage` (over indices 1..77, preserving 0, 78, 79) then `meleeDamageVs`."""
    rows = [list(row) for row in base_matrix]
    if unit_base_melee:
        for att, base_dmg in unit_base_melee.items():
            ia = int(att)
            if base_dmg is not None and 0 <= ia < MELEE_MATRIX_DIM:
                bm = int(base_dmg)
                for def_id in REBALANCER_MELEE_DEFENDER_INDICES:
                    rows[ia][def_id] = bm
    if unit_melee_vs:
        for att, vs_row in unit_melee_vs.items():
            ia = int(att)
            if 0 <= ia < MELEE_MATRIX_DIM and vs_row:
                for vic, dmg in vs_row.items():
                    iv = int(vic)
                    if dmg is not None and 0 <= iv < MELEE_MATRIX_DIM:
                        rows[ia][iv] = int(dmg)
    return tuple(tuple(r) for r in rows)


def effective_melee_matrix(rules: LiveRuleset | CombatRules) -> tuple[tuple[int, ...], ...]:
    """Return the exact canonical 80x80 melee damage matrix for `LiveRuleset` or `CombatRules`."""
    explicit = getattr(rules, "unit_melee_matrix", None)
    if explicit is not None:
        return explicit
    u_base = getattr(rules, "unit_base_melee", None)
    u_vs = getattr(rules, "unit_melee_vs", None)
    if not u_base and not u_vs:
        return VANILLA_MELEE_MATRIX
    return build_melee_matrix(VANILLA_MELEE_MATRIX, u_base, u_vs)


# Fear factor building groups from OpenSHC recomputeAllFearFactors.cpp (0x0040B260)
BAD_FEAR_BUILDINGS: tuple[int, ...] = (
    BT_GALLOWS,
    BT_STOCKS,
    BT_WITCHHOIST,
    BT_CESSPIT,
    BT_BURNINGSTAKE,
    BT_GIBBET,
    BT_DUNGEON,
    BT_STRETCHINGRACK,
    BT_RACKFLOGGING,
    BT_CHOPPINGBLOCK,
    BT_DUNKINGSTOOL,
)
# Placeable bad fear buildings in SHC 1.41 (OpenSHC convertBuildingTypeToCommandBuildingType.cpp
# & getBuildingSizeForCommandBuildingType.cpp: excludes unplaceable BT_WITCHHOIST & BT_RACKFLOGGING)
BUILDABLE_BAD_FEAR_BUILDINGS: tuple[int, ...] = (
    BT_GALLOWS,
    BT_STOCKS,
    BT_CESSPIT,
    BT_BURNINGSTAKE,
    BT_GIBBET,
    BT_DUNGEON,
    BT_STRETCHINGRACK,
    BT_CHOPPINGBLOCK,
    BT_DUNKINGSTOOL,
)
GOOD_FEAR_BUILDINGS: tuple[int, ...] = (
    BT_MAYPOLE,
    BT_GARDEN,
    BT_STATUE,
    BT_SHRINE,
    BT_DANCINGBEAR,
)
BUILDABLE_GOOD_FEAR_BUILDINGS: tuple[int, ...] = GOOD_FEAR_BUILDINGS

BUILDING_CODE_BY_ID: Mapping[int, str] = MappingProxyType(
    {
        BT_HOVEL: "BT_HOVEL",
        BT_HOUSE: "BT_HOUSE",
        BT_WOODCUTTERSHUT: "BT_WOODCUTTERSHUT",
        BT_OXTETHER: "BT_OXTETHER",
        BT_IRONMINE: "BT_IRONMINE",
        BT_PITCHRIG: "BT_PITCHRIG",
        BT_HUNTERSHUT: "BT_HUNTERSHUT",
        BT_MERCENARYPOST: "BT_MERCENARYPOST",
        BT_BARRACKS: "BT_BARRACKS",
        BT_STOCKPILE: "BT_STOCKPILE",
        BT_ARMORY: "BT_ARMORY",
        BT_FLETCHER: "BT_FLETCHER",
        BT_BLACKSMITH: "BT_BLACKSMITH",
        BT_POLETURNER: "BT_POLETURNER",
        BT_ARMOURER: "BT_ARMOURER",
        BT_TANNER: "BT_TANNER",
        BT_BAKERY: "BT_BAKERY",
        BT_BREWERY: "BT_BREWERY",
        BT_GRANARY: "BT_GRANARY",
        BT_QUARRY: "BT_QUARRY",
        BT_INN: "BT_INN",
        BT_APOTHECARY: "BT_APOTHECARY",
        BT_ENGINEERSGUILD: "BT_ENGINEERSGUILD",
        BT_TUNNELERSGUILD: "BT_TUNNELERSGUILD",
        BT_MARKETPLACE: "BT_MARKETPLACE",
        BT_WELL: "BT_WELL",
        BT_OILSMELTER: "BT_OILSMELTER",
        BT_WHEATFARM: "BT_WHEATFARM",
        BT_HOPFARM: "BT_HOPFARM",
        BT_APPLEFARM: "BT_APPLEFARM",
        BT_DAIRYFARM: "BT_DAIRYFARM",
        BT_MILL: "BT_MILL",
        BT_STABLES: "BT_STABLES",
        BT_CHAPEL: "BT_CHAPEL",
        BT_CHURCH: "BT_CHURCH",
        BT_CATHEDRAL: "BT_CATHEDRAL",
        BT_MANORHOUSE: "BT_MANORHOUSE",
        BT_STONEKEEP: "BT_STONEKEEP",
        BT_STRONGHOLD: "BT_STRONGHOLD",
        BT_GATEHOUSELARGE: "BT_GATEHOUSELARGE",
        BT_GATEHOUSESMALL: "BT_GATEHOUSESMALL",
        BT_DRAWBRIDGE: "BT_DRAWBRIDGE",
        BT_GALLOWS: "BT_GALLOWS",
        BT_STOCKS: "BT_STOCKS",
        BT_WITCHHOIST: "BT_WITCHHOIST",
        BT_MAYPOLE: "BT_MAYPOLE",
        BT_GARDEN: "BT_GARDEN",
        BT_KILLINGPIT: "BT_KILLINGPIT",
        BT_WATERPOT: "BT_WATERPOT",
        BT_TOWER1: "BT_TOWER1",
        BT_TOWER2: "BT_TOWER2",
        BT_TOWER3: "BT_TOWER3",
        BT_TOWER4: "BT_TOWER4",
        BT_TOWER5: "BT_TOWER5",
        BT_CESSPIT: "BT_CESSPIT",
        BT_BURNINGSTAKE: "BT_BURNINGSTAKE",
        BT_GIBBET: "BT_GIBBET",
        BT_DUNGEON: "BT_DUNGEON",
        BT_STRETCHINGRACK: "BT_STRETCHINGRACK",
        BT_RACKFLOGGING: "BT_RACKFLOGGING",
        BT_CHOPPINGBLOCK: "BT_CHOPPINGBLOCK",
        BT_DUNKINGSTOOL: "BT_DUNKINGSTOOL",
        BT_DOGCAGE: "BT_DOGCAGE",
        BT_STATUE: "BT_STATUE",
        BT_SHRINE: "BT_SHRINE",
        BT_DANCINGBEAR: "BT_DANCINGBEAR",
    }
)
BUILDING_ID_BY_CODE: Mapping[str, int] = MappingProxyType(
    {code: bid for bid, code in BUILDING_CODE_BY_ID.items()}
)


@dataclass(frozen=True)
class TaxRule:
    """Taxation curve across all 12 slider positions (0..11)."""

    neutral_level: int
    pop_weekly: tuple[int, ...]  # hundredths of popularity per week (e.g. +25 = +0.25)
    gold_x100: tuple[int, ...]  # signed gold*100 per peasant/month (negative = bribe)

    @property
    def low_tax_level(self) -> int:
        """First positive tax step directly above neutral_level."""
        return min(len(self.pop_weekly) - 1, self.neutral_level + 1)


@dataclass(frozen=True)
class FoodRule:
    """Ration popularity steps, variety bonuses, and food clock mechanics."""

    ration_pop: tuple[int, ...]  # 5 levels: none, half, normal, extra, double
    variety_pop: tuple[int, ...]  # 3 levels: 2, 3, 4 food types eaten
    food_clock: int = 15000
    per_person: int = 3
    ai_percent: int = 60
    held_percent: int = 100
    ration_share: tuple[tuple[int, int], ...] = ((0, 1), (1, 2), (1, 1), (3, 2), (2, 1))


@dataclass(frozen=True)
class FearRule:
    """Fear factor popularity, industrial productivity, combat bonus, and object coverage."""

    pop_weekly: tuple[int, ...]  # 11 levels: -5..+5 indexed 0..10
    productivity: tuple[int, ...]  # % productivity (e.g. 150..-50 Vanilla, 180..60 Ascension)
    combat_pct: tuple[int, ...]  # % melee/damage multiplier (75..125 Vanilla, 80..140 Ascension)
    coverage_shift: int = 4  # shift by 4 -> 16 peasants per object step
    coverage_minus_one: bool = False  # Vanilla: (pop>>4)+1; rebalancer: ((pop-1)>>shift)+1
    resting_factor: int = 1  # worker break scaling at positive fear


@dataclass(frozen=True)
class AleRule:
    """Inn ale coverage, popularity tiers / piecewise multipliers, and barrel consumption."""

    thresholds: tuple[int, ...]  # 4 coverage % thresholds
    bonuses: tuple[int, ...]  # step bonuses in hundredths/week (used when multipliers is None)
    multipliers: tuple[int, ...] | None = None  # rebalancer discrete_scaling_code slopes
    coverage_per_inn: int = 3000  # Vanilla 3000 = 30 peasants per inn at 100%
    flagons_per_barrel: int = 160  # Vanilla 160, Ascension 120
    flagon_cap: int = 400
    ale_rate: int = 36  # ticks per flagon poured


@dataclass(frozen=True)
class ReligionRule:
    """Priest blessing coverage, church/cathedral flat bonuses, and bless duration."""

    thresholds: tuple[int, ...]  # 4 coverage % thresholds
    bonuses: tuple[int, ...]  # step bonuses in hundredths/week (used when multipliers is None)
    multipliers: tuple[int, ...] | None = None  # rebalancer discrete_scaling_code slopes
    church_bonus: int = 25
    cathedral_bonus: int = 50
    bless_duration_ticks: int = 8000  # OpenSHC UpdatePriest.cpp: blessedAmount = 8000
    priest_speed_level: int = 0


@dataclass(frozen=True)
class UnitRoleVector:
    """Balance-agnostic normalized [0..1] combat & logistics capability vector for one unit."""

    unit_type: int
    name: str
    gold_cost: int
    effective_cost: float
    anti_armor: float
    anti_swarm: float
    ranged_dps: float
    tank_bulk: float
    stealth_strike: float
    fire_raider: float
    siege_breach: float
    mobility: float
    logistic_latency: float


@dataclass(frozen=True)
class ProbeCapabilities:
    """Capabilities verified safe for the active executable memory layout."""

    building_costs: bool = True
    market_prices: bool = True
    unit_costs: bool = True
    peasant_clock: bool = True
    trampoline_hooks: bool = True
    start_resources: bool = True
    no_rush_table: bool = True
    resource_delivery: bool = True
    unit_ranges: bool = True
    failed_hooks: tuple[str, ...] = ()

    @classmethod
    def disabled(cls) -> "ProbeCapabilities":
        return cls(
            building_costs=False,
            market_prices=False,
            unit_costs=False,
            peasant_clock=False,
            trampoline_hooks=False,
            start_resources=False,
            no_rush_table=False,
            resource_delivery=False,
            unit_ranges=False,
            failed_hooks=(),
        )


@dataclass(frozen=True)
class LiveRuleset:
    """Immutable Stronghold Crusader economic, popularity, and combat ruleset snapshot."""

    name: str
    tax: TaxRule
    food: FoodRule
    fear: FearRule
    ale: AleRule
    religion: ReligionRule
    peasant_clock_skirmish: tuple[int, ...]
    crowding_thresholds: tuple[int, ...]
    crowding_penalties: tuple[int, ...]
    building_costs: Mapping[int, tuple[int, int, int, int, int]]
    building_housing: Mapping[int, int]
    building_employees: Mapping[int, int]
    storage_limits: Mapping[int, int]
    resource_buy: Mapping[int, int]
    resource_sell: Mapping[int, int]
    resource_delivery: Mapping[int, int]
    resource_skirmish_bonus: Mapping[int, bool]
    unit_gold_cost: Mapping[int, int]
    unit_health: Mapping[int, int] = field(default_factory=_empty_map)
    unit_arrow_damage: Mapping[int, int] = field(default_factory=_empty_map)
    unit_xbow_damage: Mapping[int, int] = field(default_factory=_empty_map)
    unit_stone_damage: Mapping[int, int] = field(default_factory=_empty_map)
    unit_speed_level: Mapping[int, int] = field(default_factory=_empty_map)
    unit_range: Mapping[int, int] = field(default_factory=_empty_map)
    unit_building_damage: Mapping[int, int] = field(default_factory=_empty_map)
    unit_base_melee: Mapping[int, int] = field(default_factory=_empty_map)
    unit_melee_vs: Mapping[int, Mapping[int, int]] = field(default_factory=_empty_map)
    unit_melee_matrix: tuple[tuple[int, ...], ...] | None = None
    global_skirmish_bonus: bool = True
    iron_double_pickup: bool = False
    leather_per_cow: int = 3
    siege_half_ammo: bool = False
    siege_one_shot_threshold: int = 20000
    siege_ballista_default_damage: int = 10000
    siege_mangonel_default_damage: int = 30000
    siege_catapult_default_damage: int = 30000
    siege_trebuchet_default_damage: int = 30000
    unit_ballista_damage: Mapping[int, int] = field(
        default_factory=lambda: VANILLA_SIEGE_BALLISTA_DAMAGE
    )
    unit_mangonel_damage: Mapping[int, int] = field(
        default_factory=lambda: VANILLA_SIEGE_MANGONEL_DAMAGE
    )
    unit_catapult_damage: Mapping[int, int] = field(
        default_factory=lambda: VANILLA_SIEGE_CATAPULT_DAMAGE
    )
    unit_trebuchet_damage: Mapping[int, int] = field(
        default_factory=lambda: VANILLA_SIEGE_TREBUCHET_DAMAGE
    )
    # RenderingDefinedData tables (OpenSHC RenderingDefinedData.hpp:170-176)
    # StartGoldPerFairnessLevel[3][5][2] and NoRushTicks[5]
    start_gold_table: tuple[tuple[tuple[int, int], ...], ...] = ()
    no_rush_ticks_table: tuple[int, ...] = (0, 12000, 24000, 48000, 72000)
    # Match-session & executable-layout metadata (EXCLUDED from balance_fingerprint!)
    start_resources: Mapping[int, int] = field(default_factory=_empty_map)
    skirmish_no_rush_ticks: int = 0
    layout_id: str = "shc_141_hd_3bb0a8c1"
    capabilities: ProbeCapabilities = field(default_factory=ProbeCapabilities)
    field_provenance: Mapping[str, str] = field(default_factory=_empty_map)

    # --- Convenience flat properties matching openshc_facts.balance.Ruleset ---
    @property
    def tax_neutral_level(self) -> int:
        return self.tax.neutral_level

    @property
    def tax_pop_weekly(self) -> tuple[int, ...]:
        return self.tax.pop_weekly

    @property
    def tax_gold_x100(self) -> tuple[int, ...]:
        return self.tax.gold_x100

    @property
    def food_ration_pop(self) -> tuple[int, ...]:
        return self.food.ration_pop

    @property
    def food_variety_pop(self) -> tuple[int, ...]:
        return self.food.variety_pop

    @property
    def food_clock(self) -> int:
        return self.food.food_clock

    @property
    def fear_pop_weekly(self) -> tuple[int, ...]:
        return self.fear.pop_weekly

    @property
    def fear_productivity(self) -> tuple[int, ...]:
        return self.fear.productivity

    @property
    def fear_combat_pct(self) -> tuple[int, ...]:
        return self.fear.combat_pct

    @property
    def fear_coverage_shift(self) -> int:
        return self.fear.coverage_shift

    @property
    def beer_thresholds(self) -> tuple[int, ...]:
        return self.ale.thresholds

    @property
    def beer_bonuses(self) -> tuple[int, ...]:
        return self.ale.bonuses

    @property
    def beer_coverage_per_inn(self) -> int:
        return self.ale.coverage_per_inn

    @property
    def beer_flagons_per_barrel(self) -> int:
        return self.ale.flagons_per_barrel

    @property
    def religion_thresholds(self) -> tuple[int, ...]:
        return self.religion.thresholds

    @property
    def religion_bonuses(self) -> tuple[int, ...]:
        return self.religion.bonuses

    @property
    def church_bonus(self) -> int:
        return self.religion.church_bonus

    @property
    def cathedral_bonus(self) -> int:
        return self.religion.cathedral_bonus

    @property
    def balance_fingerprint(self) -> str:
        """Canonical 16-hex SHA-256 balance fingerprint of this ruleset."""
        from ai.corpus.fingerprint import balance_fingerprint

        return balance_fingerprint(self)

    @property
    def combat_fingerprint(self) -> str:
        """Canonical 16-hex SHA-256 combat fingerprint (`openshc-tools-ai.combat.v2`)."""
        from ai.corpus.fingerprint import toolkit_combat_fingerprint

        return toolkit_combat_fingerprint(self)

    def ballista_damage(self, victim_type: int, *, fire_ballista: bool = False) -> int:
        """Exact OpenSHC `ET_BALLISTA` victim damage (`(dmg * 2) // 3` for Fire Ballista)."""
        dmg = int(
            self.unit_ballista_damage.get(int(victim_type), self.siege_ballista_default_damage)
        )
        if fire_ballista:
            return (dmg * 2) // 3
        return dmg

    def mangonel_damage(self, victim_type: int) -> int:
        """Exact OpenSHC `ET_MANGONEL` pebble damage against `victim_type`."""
        return int(
            self.unit_mangonel_damage.get(int(victim_type), self.siege_mangonel_default_damage)
        )

    def siege_rock_damage(self, attacker_type: int, victim_type: int) -> int:
        """Exact OpenSHC catapult (`UT_S_CATAPULT`) or trebuchet (`UT_S_TREBUCHET`) rock damage."""
        att = int(attacker_type)
        vic = int(victim_type)
        if att == UT_S_CATAPULT:
            return int(self.unit_catapult_damage.get(vic, self.siege_catapult_default_damage))
        if att == UT_S_TREBUCHET:
            return int(self.unit_trebuchet_damage.get(vic, self.siege_trebuchet_default_damage))
        raise ValueError(
            f"Expected UT_S_CATAPULT ({UT_S_CATAPULT}) or UT_S_TREBUCHET ({UT_S_TREBUCHET}), "
            f"got {att}"
        )

    def is_siege_one_shot(self, damage: int) -> bool:
        """True iff siege projectile damage strictly exceeds `siege_one_shot_threshold`."""
        return int(damage) > int(self.siege_one_shot_threshold)

    @property
    def melee_matrix(self) -> tuple[tuple[int, ...], ...]:
        """Full 80x80 immutable melee damage matrix (`MELEE_DAMAGE[attacker][defender]`)."""
        return effective_melee_matrix(self)

    def melee_damage_for(self, attacker: int, defender: int) -> int:
        """Exact melee damage per contact tick for `(attacker, defender)` in `0..79`."""
        return self.melee_matrix[int(attacker)][int(defender)]

    @property
    def melee_fingerprint(self) -> str:
        """Canonical 16-hex SHA-256 80x80 melee fingerprint (`openshc-tools-ai.melee.v1`)."""
        from ai.corpus.fingerprint import toolkit_melee_fingerprint

        return toolkit_melee_fingerprint(self)

    @property
    def melee_matrix_complete(self) -> bool:
        """True when all 80 melee rows are backed by complete Vanilla/JSON/RAM data."""
        return self.field_provenance.get("melee_matrix_complete", "true") == "true"

    @property
    def melee_rows_probed(self) -> int:
        """Count of melee attacker rows (`0..80`) represented in this ruleset's provenance."""
        raw = self.field_provenance.get("melee_rows_probed", "80/80")
        head = str(raw).split("/", 1)[0]
        return int(head) if head.isdigit() else MELEE_MATRIX_DIM

    @property
    def is_modded(self) -> bool:
        """True when this ruleset's balance fingerprint diverges from Vanilla 1.41."""
        if self is VANILLA:
            return False
        return self.balance_fingerprint != VANILLA.balance_fingerprint

    def buy_unit_price(self, ware: int) -> float:
        """Market buy price per single unit of `ware` (table stores price per 5 pieces)."""
        return self.resource_buy.get(ware, 0) / 5.0

    def sell_unit_price(self, ware: int) -> float:
        """Market sell price per single unit of `ware` (table stores price per 5 pieces)."""
        return self.resource_sell.get(ware, 0) / 5.0

    def building_cost(self, building: int | str) -> tuple[int, int, int, int, int]:
        """(wood, stone, iron, pitch, gold) for a building ID or BT_* code."""
        bid = BUILDING_ID_BY_CODE[building] if isinstance(building, str) else building
        return self.building_costs.get(bid, (0, 0, 0, 0, 0))

    def top_arrivals_popularity(self) -> int:
        """Lowest popularity (0..100) at which skirmish peasant arrival speed hits its maximum."""
        if not self.peasant_clock_skirmish:
            return 95
        peak = max(self.peasant_clock_skirmish)
        for idx, val in enumerate(self.peasant_clock_skirmish):
            if val == peak:
                return idx * 5
        return 95


# Base nominal ranges in tiles verified directly against pinned SHC 1.41 HD EXE (3BB0A8C1)
# DAT_EntityDefinedData::EntityTypeArrayForProjectileRange[38] @ 0x005B6358 & acquireShootTarget.cpp.
VANILLA_NOMINAL_RANGES: Mapping[int, int] = MappingProxyType(
    {
        UT_E_ARCHER: 54,
        UT_E_XBOW: 54,
        UT_A_ARCHER: 54,
        UT_A_HARCHER: 54,
        UT_A_SLINGER: 22,
        UT_A_FIRETHROWER: 11,
        UT_S_CATAPULT: 75,
        UT_S_TREBUCHET: 85,
        UT_S_MANGONEL: 70,
        UT_S_BALLISTA: 85,
        UT_S_FBALLISTA: 54,
    }
)

# Pinned SHC 1.41 HD (3BB0A8C1) OpenSHC siege projectile unit damage & one-shot splat threshold
# (`OpenSHC/src/OpenSHC/Map/Units/UnitsState/processEntityDamageToUnit.cpp:263-318`).
VANILLA_SIEGE_ONE_SHOT_THRESHOLD: int = 20000
VANILLA_SIEGE_BALLISTA_DEFAULT_DAMAGE: int = 10000
VANILLA_SIEGE_MANGONEL_DEFAULT_DAMAGE: int = 30000
VANILLA_SIEGE_CATAPULT_DEFAULT_DAMAGE: int = 30000
VANILLA_SIEGE_TREBUCHET_DEFAULT_DAMAGE: int = 30000

VANILLA_SIEGE_BALLISTA_DAMAGE: Mapping[int, int] = MappingProxyType(
    {
        UT_S_CATAPULT: 2500,
        UT_S_TREBUCHET: 4000,
        UT_S_MANGONEL: 2000,
        UT_LORD: 50,
        UT_S_TOWER: 20000,
        UT_S_BATTERINGRAM: 20000,
        UT_S_SHIELD: 500,
        UT_S_BALLISTA: 2000,
        UT_S_FBALLISTA: 2000,
    }
)

VANILLA_SIEGE_MANGONEL_DAMAGE: Mapping[int, int] = MappingProxyType(
    {
        UT_S_CATAPULT: 5000,
        UT_S_TREBUCHET: 5000,
        UT_S_MANGONEL: 500,
        UT_LORD: 50,
        UT_S_TOWER: 10000,
        UT_S_BATTERINGRAM: 10000,
        UT_S_SHIELD: 1500,
        UT_S_BALLISTA: 1000,
        UT_S_FBALLISTA: 1000,
    }
)

VANILLA_SIEGE_CATAPULT_DAMAGE: Mapping[int, int] = MappingProxyType({UT_LORD: 50})
VANILLA_SIEGE_TREBUCHET_DAMAGE: Mapping[int, int] = MappingProxyType({UT_LORD: 50})

# Units excluded from `edit_siege` default broadcasts in `rebalancer-1.1.9/init.lua:788-809`
SIEGE_BALLISTA_MANGONEL_SPECIAL_UNITS: frozenset[int] = frozenset(
    VANILLA_SIEGE_BALLISTA_DAMAGE.keys()
)
SIEGE_ROCK_SPECIAL_UNITS: frozenset[int] = frozenset({UT_LORD})


def vanilla_ruleset() -> LiveRuleset:
    """Authoritative Vanilla Stronghold Crusader 1.41 HD ruleset verified against OpenSHC."""
    return LiveRuleset(
        name="vanilla_1.41",
        tax=TaxRule(
            neutral_level=3,
            pop_weekly=(175, 125, 75, 25, -50, -100, -150, -200, -300, -400, -500, -600),
            gold_x100=(-100, -80, -60, 0, 60, 80, 100, 120, 140, 160, 180, 200),
        ),
        food=FoodRule(
            ration_pop=(-200, -100, 0, 100, 200),
            variety_pop=(25, 50, 75),
            food_clock=15000,
        ),
        fear=FearRule(
            pop_weekly=(-125, -100, -75, -50, -25, 0, 25, 50, 75, 100, 125),
            productivity=(150, 140, 130, 120, 110, 100, 90, 80, 70, 60, 50),
            combat_pct=(75, 80, 85, 90, 95, 100, 105, 110, 115, 120, 125),
            coverage_shift=4,
            coverage_minus_one=False,
            resting_factor=1,
        ),
        ale=AleRule(
            thresholds=(25, 50, 75, 100),
            bonuses=(50, 100, 150, 200),
            multipliers=None,
            coverage_per_inn=3000,
            flagons_per_barrel=160,
            flagon_cap=400,
            ale_rate=36,
        ),
        religion=ReligionRule(
            thresholds=(25, 50, 75, 95),
            bonuses=(50, 100, 150, 200),
            multipliers=None,
            church_bonus=25,
            cathedral_bonus=50,
            bless_duration_ticks=8000,
            priest_speed_level=0,
        ),
        peasant_clock_skirmish=(
            -8,
            -6,
            -5,
            -4,
            -3,
            -3,
            -2,
            -2,
            -1,
            -1,
            10,
            12,
            14,
            16,
            20,
            24,
            28,
            32,
            36,
            40,
            40,
        ),
        crowding_thresholds=(100, 120, 140, 160, 180),
        crowding_penalties=(0, -50, -100, -150, -200, -250),
        building_costs=MappingProxyType(
            {
                BT_HOVEL: (6, 0, 0, 0, 0),
                BT_HOUSE: (6, 0, 0, 0, 0),
                BT_WOODCUTTERSHUT: (3, 0, 0, 0, 0),
                BT_OXTETHER: (5, 0, 0, 0, 0),
                BT_IRONMINE: (20, 0, 0, 0, 0),
                BT_PITCHRIG: (20, 0, 0, 0, 0),
                BT_HUNTERSHUT: (5, 0, 0, 0, 0),
                BT_MERCENARYPOST: (10, 0, 0, 0, 0),
                BT_BARRACKS: (0, 15, 0, 0, 0),
                BT_STOCKPILE: (0, 0, 0, 0, 0),
                BT_ARMORY: (5, 0, 0, 0, 0),
                BT_FLETCHER: (20, 0, 0, 0, 100),
                BT_BLACKSMITH: (20, 0, 0, 0, 200),
                BT_POLETURNER: (10, 0, 0, 0, 100),
                BT_ARMOURER: (20, 0, 0, 0, 100),
                BT_TANNER: (10, 0, 0, 0, 100),
                BT_BAKERY: (10, 0, 0, 0, 0),
                BT_BREWERY: (10, 0, 0, 0, 0),
                BT_GRANARY: (5, 0, 0, 0, 0),
                BT_QUARRY: (20, 0, 0, 0, 0),
                BT_INN: (20, 0, 0, 0, 100),
                BT_APOTHECARY: (20, 0, 0, 0, 150),
                BT_ENGINEERSGUILD: (10, 0, 0, 0, 100),
                BT_TUNNELERSGUILD: (10, 0, 0, 0, 100),
                BT_MARKETPLACE: (5, 0, 0, 0, 0),
                BT_WELL: (0, 0, 0, 0, 30),
                BT_OILSMELTER: (0, 0, 10, 0, 100),
                BT_SIEGETENT: (10, 0, 0, 0, 0),
                BT_WHEATFARM: (15, 0, 0, 0, 0),
                BT_HOPFARM: (15, 0, 0, 0, 0),
                BT_APPLEFARM: (5, 0, 0, 0, 0),
                BT_DAIRYFARM: (10, 0, 0, 0, 0),
                BT_MILL: (20, 0, 0, 0, 0),
                BT_STABLES: (20, 0, 0, 0, 400),
                BT_CHAPEL: (0, 0, 0, 0, 250),
                BT_CHURCH: (0, 0, 0, 0, 500),
                BT_CATHEDRAL: (0, 0, 0, 0, 1000),
                BT_GATEHOUSELARGE: (0, 20, 0, 0, 0),
                BT_GATEHOUSESMALL: (0, 10, 0, 0, 0),
                BT_WOODGATE1: (10, 0, 0, 0, 0),
                BT_DRAWBRIDGE: (10, 0, 0, 0, 0),
                BT_FIREBALLISTA: (0, 0, 0, 0, 150),
                BT_GALLOWS: (0, 0, 0, 0, 50),
                BT_STOCKS: (0, 0, 0, 0, 45),
                BT_WITCHHOIST: (0, 0, 0, 0, 40),
                BT_MAYPOLE: (0, 0, 0, 0, 25),
                BT_GARDEN: (0, 0, 0, 0, 30),
                BT_KILLINGPIT: (6, 0, 0, 0, 0),
                BT_PITCHDITCH: (0, 0, 0, 1, 0),
                BT_WATERPOT: (0, 0, 0, 0, 60),
                BT_TOWER1: (0, 10, 0, 0, 0),
                BT_TOWER2: (0, 10, 0, 0, 0),
                BT_TOWER3: (0, 15, 0, 0, 0),
                BT_TOWER4: (0, 35, 0, 0, 0),
                BT_TOWER5: (0, 40, 0, 0, 0),
                BT_CATAPULT: (0, 0, 0, 0, 150),
                BT_TREBUCHET: (0, 0, 0, 0, 150),
                BT_BATTERINGRAM: (0, 0, 0, 0, 150),
                BT_SIEGETOWER: (0, 0, 0, 0, 150),
                BT_SHIELD: (0, 0, 0, 0, 5),
                BT_MANGONEL: (0, 0, 0, 0, 50),
                BT_BALLISTA: (0, 0, 0, 0, 50),
                BT_CESSPIT: (0, 0, 0, 0, 40),
                BT_BURNINGSTAKE: (0, 0, 0, 0, 45),
                BT_GIBBET: (0, 0, 0, 0, 50),
                BT_DUNGEON: (0, 0, 0, 0, 40),
                BT_STRETCHINGRACK: (0, 0, 0, 0, 45),
                BT_RACKFLOGGING: (0, 0, 0, 0, 50),
                BT_CHOPPINGBLOCK: (0, 0, 0, 0, 45),
                BT_DUNKINGSTOOL: (0, 0, 0, 0, 40),
                BT_DOGCAGE: (10, 0, 0, 0, 100),
                BT_STATUE: (0, 0, 0, 0, 30),
                BT_SHRINE: (0, 0, 0, 0, 30),
                BT_BEEHIVE: (0, 0, 0, 0, 30),
                BT_DANCINGBEAR: (0, 0, 0, 0, 20),
                BT_BEARCAVE: (0, 0, 0, 0, 30),
            }
        ),
        building_housing=MappingProxyType(
            {
                BT_HOVEL: 8,
                BT_MANORHOUSE: 8,
                BT_STONEKEEP: 10,
                BT_STRONGHOLD: 12,
                BT_KEEPFOUR: 14,
                BT_KEEPFIVE: 16,
            }
        ),
        building_employees=MappingProxyType(
            {
                BT_WOODCUTTERSHUT: 1,
                BT_OXTETHER: 1,
                BT_IRONMINE: 2,
                BT_PITCHRIG: 1,
                BT_HUNTERSHUT: 1,
                BT_MERCENARYPOST: 1,
                BT_BARRACKS: 1,
                BT_FLETCHER: 1,
                BT_BLACKSMITH: 1,
                BT_POLETURNER: 1,
                BT_ARMOURER: 1,
                BT_TANNER: 1,
                BT_BAKERY: 1,
                BT_BREWERY: 1,
                BT_QUARRY: 3,
                BT_INN: 1,
                BT_APOTHECARY: 1,
                BT_WELL: 1,
                BT_WHEATFARM: 1,
                BT_HOPFARM: 1,
                BT_APPLEFARM: 1,
                BT_DAIRYFARM: 1,
                BT_MILL: 3,
                BT_CHAPEL: 1,
                BT_CHURCH: 1,
                BT_CATHEDRAL: 1,
                BT_WATERPOT: 3,
            }
        ),
        storage_limits=MappingProxyType(
            {
                RT_LOGS: 48,
                RT_WOOD: 48,
                RT_HOPS: 16,
                RT_STONE: 48,
                RT_PARTIALSTONE: 48,
                RT_IRON: 48,
                RT_PITCH: 16,
                RT_PARTIALPITCH: 16,
                RT_WHEAT: 32,
                RT_BREAD: 250,
                RT_CHEESE: 250,
                RT_MEAT: 250,
                RT_APPLE: 250,
                RT_ALE: 16,
                RT_FLOUR: 32,
                RT_BOW: 50,
                RT_CROSSBOW: 50,
                RT_SPEAR: 50,
                RT_PIKE: 50,
                RT_MACE: 50,
                RT_SWORD: 50,
                RT_LEATHERARMOR: 50,
                RT_IRONARMOR: 50,
            }
        ),
        # Verified byte-for-byte against SHC 1.41 HD (3BB0A8C1) DAT_Buy/SalesPricePerResource
        # and OpenSHC-Tools-AI/python/openshc_facts/balance.py (excludes internal Blank2 /
        # RT_PARTIALPITCH=8, which is non-tradeable in market UI and untouched by rebalancer).
        resource_buy=MappingProxyType(
            {
                RT_WOOD: 20,
                RT_HOPS: 75,
                RT_STONE: 70,
                RT_IRON: 225,
                RT_PITCH: 100,
                RT_WHEAT: 115,
                RT_BREAD: 40,
                RT_CHEESE: 40,
                RT_MEAT: 40,
                RT_APPLE: 40,
                RT_ALE: 100,
                RT_FLOUR: 160,
                RT_BOW: 155,
                RT_CROSSBOW: 290,
                RT_SPEAR: 100,
                RT_PIKE: 180,
                RT_MACE: 290,
                RT_SWORD: 290,
                RT_LEATHERARMOR: 125,
                RT_IRONARMOR: 290,
            }
        ),
        resource_sell=MappingProxyType(
            {
                RT_WOOD: 5,
                RT_HOPS: 40,
                RT_STONE: 35,
                RT_IRON: 115,
                RT_PITCH: 50,
                RT_WHEAT: 40,
                RT_BREAD: 20,
                RT_CHEESE: 20,
                RT_MEAT: 20,
                RT_APPLE: 20,
                RT_ALE: 50,
                RT_FLOUR: 50,
                RT_BOW: 75,
                RT_CROSSBOW: 150,
                RT_SPEAR: 50,
                RT_PIKE: 90,
                RT_MACE: 150,
                RT_SWORD: 150,
                RT_LEATHERARMOR: 60,
                RT_IRONARMOR: 150,
            }
        ),
        # Verified directly against every ComputeGoodsProduced() call in OpenSHC/Map/Units/*.cpp
        resource_delivery=MappingProxyType(
            {
                RT_WOOD: 12,
                RT_HOPS: 2,
                RT_STONE: 8,
                RT_IRON: 1,
                RT_PITCH: 1,
                RT_WHEAT: 2,
                RT_BREAD: 8,
                RT_CHEESE: 3,
                RT_MEAT: 6,
                RT_APPLE: 3,
                RT_ALE: 1,
                RT_FLOUR: 1,
                RT_BOW: 1,
                RT_CROSSBOW: 1,
                RT_SPEAR: 1,
                RT_PIKE: 1,
                RT_MACE: 1,
                RT_SWORD: 1,
                RT_LEATHERARMOR: 1,
                RT_IRONARMOR: 1,
            }
        ),
        resource_skirmish_bonus=MappingProxyType(
            {
                RT_WOOD: True,
                RT_HOPS: True,
                RT_STONE: True,
                RT_IRON: True,
                RT_PITCH: True,
                RT_WHEAT: False,
                RT_BREAD: False,
                RT_CHEESE: True,
                RT_MEAT: True,
                RT_APPLE: True,
                RT_ALE: True,
                RT_FLOUR: False,
                RT_BOW: True,
                RT_CROSSBOW: True,
                RT_SPEAR: True,
                RT_PIKE: True,
                RT_MACE: True,
                RT_SWORD: True,
                RT_LEATHERARMOR: True,
                RT_IRONARMOR: True,
            }
        ),
        unit_gold_cost=MappingProxyType(
            {
                UT_E_ARCHER: 12,
                UT_E_XBOW: 20,
                UT_E_SPEAR: 8,
                UT_E_PIKE: 20,
                UT_E_MACE: 20,
                UT_E_SWORD: 40,
                UT_E_KNIGHT: 40,
                UT_E_LADDER: 4,
                UT_E_ENGINEER: 30,
                UT_TUNNELER: 30,
                UT_E_MONK: 10,
                UT_A_ARCHER: 75,
                UT_A_SLAVE: 5,
                UT_A_SLINGER: 12,
                UT_A_ASSASSIN: 60,
                UT_A_HARCHER: 80,
                UT_A_SWORDSMAN: 80,
                UT_A_FIRETHROWER: 100,
            }
        ),
        unit_range=VANILLA_NOMINAL_RANGES,
        global_skirmish_bonus=True,
        iron_double_pickup=False,
        leather_per_cow=3,
        siege_half_ammo=False,
        start_gold_table=(
            ((8000, 2000), (4000, 2000), (2000, 2000), (2000, 4000), (2000, 8000)),
            ((8000, 2000), (4000, 2000), (2000, 2000), (2000, 4000), (2000, 8000)),
            ((40000, 3000), (20000, 7000), (10000, 10000), (7000, 20000), (3000, 40000)),
        ),
        no_rush_ticks_table=(0, 12000, 24000, 48000, 72000),
        field_provenance=MappingProxyType(
            {
                "unit_range": "openshc_141_base",
                "melee_matrix": "openshc_141_base",
                "melee_matrix_complete": "true",
                "melee_rows_probed": "80/80",
            }
        ),
    )


VANILLA: LiveRuleset = vanilla_ruleset()


# --- Provenance-Tagged CombatRules (Astra Doctrine Sections 1.3, 4.3, 5.2, 6.2, 6.3) ---

# Siege unit types halved by ordinary projectiles (OpenSHC processEntityDamageToUnit.cpp:144-164)
SIEGE_UNIT_TYPES: frozenset[int] = frozenset(
    {
        UT_S_CATAPULT,
        UT_S_TREBUCHET,
        UT_S_MANGONEL,
        UT_S_TOWER,
        UT_S_BATTERINGRAM,
        UT_S_SHIELD,
        UT_S_BALLISTA,
        UT_S_FBALLISTA,
    }
)

# Exact OpenSHC getRequiredEngineerCountForSiegeBuilding.cpp (0x00410200)
SIEGE_ENGINEER_CREW: Mapping[int, int] = MappingProxyType(
    {
        BT_FIREBALLISTA: 2,
        BT_CATAPULT: 2,
        BT_TREBUCHET: 3,
        BT_BATTERINGRAM: 4,
        BT_SIEGETOWER: 4,
        BT_SHIELD: 1,
    }
)

SIEGE_UNIT_TO_BUILDING: Mapping[int, int] = MappingProxyType(
    {
        UT_S_CATAPULT: BT_CATAPULT,
        UT_S_TREBUCHET: BT_TREBUCHET,
        UT_S_MANGONEL: BT_MANGONEL,
        UT_S_TOWER: BT_SIEGETOWER,
        UT_S_BATTERINGRAM: BT_BATTERINGRAM,
        UT_S_SHIELD: BT_SHIELD,
        UT_S_BALLISTA: BT_BALLISTA,
        UT_S_FBALLISTA: BT_FIREBALLISTA,
    }
)

# Base shot cycles in game ticks (shc-lexicon army_rules.json)
BASE_UNIT_SHOT_CYCLES: Mapping[int, int] = MappingProxyType(
    {
        UT_E_ARCHER: 129,
        UT_E_XBOW: 228,
        UT_A_ARCHER: 90,
        UT_A_HARCHER: 78,
        UT_A_SLINGER: 57,
    }
)

# Base Vanilla 1.41 siege stone primary/collateral building damage priors (Section 6.2)
VANILLA_SIEGE_BUILDING_DAMAGE: Mapping[int, tuple[int, int]] = MappingProxyType(
    {
        BT_CATAPULT: (20, 10),
        BT_TREBUCHET: (60, 30),
    }
)


@dataclass(frozen=True)
class CombatRules:
    """Immutable, provenance-tagged Stronghold Crusader combat & siege ruleset.

    Explicitly distinguishes unknown values (`None` or absent mapping key) from
    explicit `0` so missing probe/config entries never masquerade as harmless units
    or free lethality.
    """

    name: str
    provenance: str
    field_provenance: Mapping[str, str]
    unit_health: Mapping[int, int | None]
    unit_arrow_damage: Mapping[int, int | None]
    unit_bolt_damage: Mapping[int, int | None]
    unit_sling_damage: Mapping[int, int | None]
    unit_base_melee: Mapping[int, int | None]
    unit_melee_vs: Mapping[int, Mapping[int, int | None]]
    unit_shot_cycle_ticks: Mapping[int, int | None]
    unit_nominal_range: Mapping[int, int | None]
    siege_engineer_crew: Mapping[int, int] = field(default_factory=lambda: SIEGE_ENGINEER_CREW)
    siege_ammo_initial: int = 20
    siege_ammo_refill: int = 20
    siege_refill_stone_cost: int = 10
    siege_building_damage: Mapping[int, tuple[int, int]] = field(
        default_factory=lambda: VANILLA_SIEGE_BUILDING_DAMAGE
    )
    siege_one_shot_threshold: int = VANILLA_SIEGE_ONE_SHOT_THRESHOLD
    siege_ballista_default_damage: int = VANILLA_SIEGE_BALLISTA_DEFAULT_DAMAGE
    siege_mangonel_default_damage: int = VANILLA_SIEGE_MANGONEL_DEFAULT_DAMAGE
    siege_catapult_default_damage: int = VANILLA_SIEGE_CATAPULT_DEFAULT_DAMAGE
    siege_trebuchet_default_damage: int = VANILLA_SIEGE_TREBUCHET_DEFAULT_DAMAGE
    unit_ballista_damage: Mapping[int, int] = field(
        default_factory=lambda: VANILLA_SIEGE_BALLISTA_DAMAGE
    )
    unit_mangonel_damage: Mapping[int, int] = field(
        default_factory=lambda: VANILLA_SIEGE_MANGONEL_DAMAGE
    )
    unit_catapult_damage: Mapping[int, int] = field(
        default_factory=lambda: VANILLA_SIEGE_CATAPULT_DAMAGE
    )
    unit_trebuchet_damage: Mapping[int, int] = field(
        default_factory=lambda: VANILLA_SIEGE_TREBUCHET_DAMAGE
    )
    fear_combat_pct: tuple[int, ...] = (75, 80, 85, 90, 95, 100, 105, 110, 115, 120, 125)
    # Verified in rebalancer-1.1.9/init.lua:2049: reduce_height_advantage is gated to SHC Extreme!
    reduce_height_advantage_requested: bool = False
    reduce_height_advantage_extreme_only: bool = True
    is_extreme_edition: bool = False
    unit_speed_level: Mapping[int, int | None] = field(default_factory=_empty_map)
    unit_melee_matrix: tuple[tuple[int, ...], ...] | None = None

    @property
    def height_advantage_reduced(self) -> bool:
        """True only when height-advantage reduction is actually active on this binary."""
        if not self.reduce_height_advantage_requested:
            return False
        if self.reduce_height_advantage_extreme_only and not self.is_extreme_edition:
            return False
        return True

    def health_of(self, unit_type: int) -> int | None:
        """Base HP for `unit_type`, or `None` when unknown (`0` preserved if explicit)."""
        return self.unit_health.get(unit_type)

    def arrow_damage_to(self, victim_type: int) -> int | None:
        """Base arrow damage taken by `victim_type`, or `None` when unknown."""
        return self.unit_arrow_damage.get(victim_type)

    def bolt_damage_to(self, victim_type: int) -> int | None:
        """Base crossbow bolt damage taken by `victim_type`, or `None` when unknown."""
        return self.unit_bolt_damage.get(victim_type)

    def sling_damage_to(self, victim_type: int) -> int | None:
        """Base sling stone damage taken by `victim_type`, or `None` when unknown."""
        return self.unit_sling_damage.get(victim_type)

    def melee_damage(self, attacker_type: int, victim_type: int) -> int | None:
        """Melee damage per contact tick for `(attacker_type, victim_type)`, preserving explicit overrides & `0`."""
        if self.unit_melee_matrix is not None:
            if 0 <= attacker_type < len(self.unit_melee_matrix):
                row_m = self.unit_melee_matrix[attacker_type]
                if 0 <= victim_type < len(row_m):
                    return row_m[victim_type]
            return None
        row = self.unit_melee_vs.get(attacker_type)
        if row is not None and victim_type in row:
            return row[victim_type]
        return self.unit_base_melee.get(attacker_type)

    def speed_level_of(self, unit_type: int) -> int | None:
        """Movement speed level for `unit_type`, or `None` when unknown."""
        return self.unit_speed_level.get(unit_type)

    def range_of(self, unit_type: int) -> int | None:
        """Nominal projectile range in tiles for `unit_type`, or `None` when unknown."""
        return self.unit_nominal_range.get(unit_type)

    def shot_cycle_of(self, unit_type: int) -> int | None:
        """Shot cycle duration in game ticks for `unit_type`, or `None` when unknown."""
        return self.unit_shot_cycle_ticks.get(unit_type)

    def required_siege_crew(self, building_or_unit_type: int) -> int | None:
        """Field engineer crew count from `getRequiredEngineerCountForSiegeBuilding.cpp`."""
        if building_or_unit_type in self.siege_engineer_crew:
            return self.siege_engineer_crew[building_or_unit_type]
        mapped_bt = SIEGE_UNIT_TO_BUILDING.get(building_or_unit_type)
        if mapped_bt is not None and mapped_bt in self.siege_engineer_crew:
            return self.siege_engineer_crew[mapped_bt]
        return None

    def ballista_damage(self, victim_type: int, *, fire_ballista: bool = False) -> int:
        """Exact OpenSHC `ET_BALLISTA` victim damage (`(dmg * 2) // 3` for Fire Ballista)."""
        dmg = int(
            self.unit_ballista_damage.get(int(victim_type), self.siege_ballista_default_damage)
        )
        if fire_ballista:
            return (dmg * 2) // 3
        return dmg

    def mangonel_damage(self, victim_type: int) -> int:
        """Exact OpenSHC `ET_MANGONEL` pebble damage against `victim_type`."""
        return int(
            self.unit_mangonel_damage.get(int(victim_type), self.siege_mangonel_default_damage)
        )

    def siege_rock_damage(self, attacker_type: int, victim_type: int) -> int:
        """Exact OpenSHC catapult (`UT_S_CATAPULT`) or trebuchet (`UT_S_TREBUCHET`) rock damage."""
        att = int(attacker_type)
        vic = int(victim_type)
        if att == UT_S_CATAPULT:
            return int(self.unit_catapult_damage.get(vic, self.siege_catapult_default_damage))
        if att == UT_S_TREBUCHET:
            return int(self.unit_trebuchet_damage.get(vic, self.siege_trebuchet_default_damage))
        raise ValueError(
            f"Expected UT_S_CATAPULT ({UT_S_CATAPULT}) or UT_S_TREBUCHET ({UT_S_TREBUCHET}), "
            f"got {att}"
        )

    def is_siege_one_shot(self, damage: int) -> bool:
        """True iff siege projectile damage strictly exceeds `siege_one_shot_threshold`."""
        return int(damage) > int(self.siege_one_shot_threshold)


def vanilla_combat_rules() -> CombatRules:
    """Authoritative Vanilla 1.41 combat & siege tables verified against OpenSHC & `units.json`."""
    return CombatRules(
        name="vanilla_1.41_combat",
        provenance="openshc_141_base",
        field_provenance=MappingProxyType(
            {
                "unit_health": "openshc_141_base",
                "unit_arrow_damage": "openshc_141_base",
                "unit_bolt_damage": "openshc_141_base",
                "unit_sling_damage": "openshc_141_base",
                "unit_base_melee": "openshc_141_base",
                "unit_melee_vs": "openshc_141_base",
                "unit_shot_cycle_ticks": "shc_lexicon_army_rules",
                "unit_nominal_range": "openshc_141_base",
                "siege_engineer_crew": "openshc_141_base",
                "siege_ammo": "openshc_141_base",
                "fear_combat_pct": "openshc_141_base",
            }
        ),
        unit_health=MappingProxyType(
            {
                UT_PEASANT: 2500,
                UT_WOODCUTTER: 10000,
                UT_TUNNELER: 10000,
                UT_E_ARCHER: 10000,
                UT_E_XBOW: 15000,
                UT_E_SPEAR: 10000,
                UT_E_PIKE: 50000,
                UT_E_MACE: 15000,
                UT_E_SWORD: 25000,
                UT_E_KNIGHT: 20000,
                UT_E_LADDER: 5000,
                UT_E_ENGINEER: 5000,
                UT_E_MONK: 15000,
                UT_S_CATAPULT: 10000,
                UT_S_TREBUCHET: 12000,
                UT_S_MANGONEL: 10000,
                UT_LORD: 150000,
                UT_S_TOWER: 240000,
                UT_S_BATTERINGRAM: 150000,
                UT_S_SHIELD: 10000,
                UT_S_BALLISTA: 10000,
                UT_A_ARCHER: 12000,
                UT_A_SLAVE: 6000,
                UT_A_SLINGER: 9000,
                UT_A_ASSASSIN: 15000,
                UT_A_HARCHER: 10000,
                UT_A_SWORDSMAN: 20000,
                UT_A_FIRETHROWER: 7000,
                UT_S_FBALLISTA: 10000,
            }
        ),
        unit_arrow_damage=MappingProxyType(
            {
                UT_PEASANT: 15000,
                UT_WOODCUTTER: 15000,
                UT_TUNNELER: 5000,
                UT_E_ARCHER: 2000,
                UT_E_XBOW: 1500,
                UT_E_SPEAR: 3500,
                UT_E_PIKE: 1000,
                UT_E_MACE: 1000,
                UT_E_SWORD: 150,
                UT_E_KNIGHT: 150,
                UT_E_LADDER: 1000,
                UT_E_ENGINEER: 2000,
                UT_E_MONK: 4000,
                UT_S_CATAPULT: 300,
                UT_S_TREBUCHET: 200,
                UT_S_MANGONEL: 1200,
                UT_LORD: 100,
                UT_S_TOWER: 3000,
                UT_S_BATTERINGRAM: 3000,
                UT_S_SHIELD: 50,
                UT_S_BALLISTA: 2000,
                UT_A_ARCHER: 2000,
                UT_A_SLAVE: 7000,
                UT_A_SLINGER: 4000,
                UT_A_ASSASSIN: 1500,
                UT_A_HARCHER: 1250,
                UT_A_SWORDSMAN: 300,
                UT_A_FIRETHROWER: 1250,
                UT_S_FBALLISTA: 500,
            }
        ),
        unit_bolt_damage=MappingProxyType(
            {
                UT_PEASANT: 15000,
                UT_WOODCUTTER: 15000,
                UT_TUNNELER: 15000,
                UT_E_ARCHER: 15000,
                UT_E_XBOW: 5000,
                UT_E_SPEAR: 15000,
                UT_E_PIKE: 3000,
                UT_E_MACE: 5000,
                UT_E_SWORD: 2200,
                UT_E_KNIGHT: 2500,
                UT_E_LADDER: 2500,
                UT_E_ENGINEER: 10000,
                UT_E_MONK: 7000,
                UT_S_CATAPULT: 1500,
                UT_S_TREBUCHET: 1000,
                UT_S_MANGONEL: 1500,
                UT_LORD: 150,
                UT_S_TOWER: 8000,
                UT_S_BATTERINGRAM: 8000,
                UT_S_SHIELD: 150,
                UT_S_BALLISTA: 3000,
                UT_A_ARCHER: 10000,
                UT_A_SLAVE: 6000,
                UT_A_SLINGER: 8000,
                UT_A_ASSASSIN: 8000,
                UT_A_HARCHER: 8000,
                UT_A_SWORDSMAN: 8000,
                UT_A_FIRETHROWER: 8000,
                UT_S_FBALLISTA: 500,
            }
        ),
        unit_sling_damage=MappingProxyType(
            {
                UT_PEASANT: 5000,
                UT_WOODCUTTER: 5000,
                UT_TUNNELER: 5000,
                UT_E_ARCHER: 1000,
                UT_E_XBOW: 750,
                UT_E_SPEAR: 1800,
                UT_E_PIKE: 500,
                UT_E_MACE: 500,
                UT_E_SWORD: 150,
                UT_E_KNIGHT: 150,
                UT_E_LADDER: 2500,
                UT_E_ENGINEER: 2000,
                UT_E_MONK: 500,
                UT_S_CATAPULT: 200,
                UT_S_TREBUCHET: 150,
                UT_S_MANGONEL: 1000,
                UT_LORD: 100,
                UT_S_TOWER: 2000,
                UT_S_BATTERINGRAM: 2000,
                UT_S_SHIELD: 10,
                UT_S_BALLISTA: 1000,
                UT_A_ARCHER: 500,
                UT_A_SLAVE: 4000,
                UT_A_SLINGER: 3000,
                UT_A_ASSASSIN: 500,
                UT_A_HARCHER: 500,
                UT_A_SWORDSMAN: 200,
                UT_A_FIRETHROWER: 400,
                UT_S_FBALLISTA: 100,
            }
        ),
        unit_base_melee=MappingProxyType(
            {att: _modal_melee_value(VANILLA_MELEE_MATRIX[att]) for att in range(MELEE_MATRIX_DIM)}
        ),
        unit_melee_vs=MappingProxyType(
            {
                att: MappingProxyType(
                    {
                        vic: VANILLA_MELEE_MATRIX[att][vic]
                        for vic in range(MELEE_MATRIX_DIM)
                        if VANILLA_MELEE_MATRIX[att][vic]
                        != _modal_melee_value(VANILLA_MELEE_MATRIX[att])
                    }
                )
                for att in range(MELEE_MATRIX_DIM)
                if any(
                    VANILLA_MELEE_MATRIX[att][vic] != _modal_melee_value(VANILLA_MELEE_MATRIX[att])
                    for vic in range(MELEE_MATRIX_DIM)
                )
            }
        ),
        unit_shot_cycle_ticks=BASE_UNIT_SHOT_CYCLES,
        unit_nominal_range=VANILLA_NOMINAL_RANGES,
        siege_engineer_crew=SIEGE_ENGINEER_CREW,
        siege_ammo_initial=20,
        siege_ammo_refill=20,
        siege_refill_stone_cost=10,
        siege_building_damage=VANILLA_SIEGE_BUILDING_DAMAGE,
        fear_combat_pct=VANILLA.fear.combat_pct,
        reduce_height_advantage_requested=False,
        reduce_height_advantage_extreme_only=True,
        is_extreme_edition=False,
        unit_speed_level=MappingProxyType(
            {
                UT_TUNNELER: 1,
                UT_E_ARCHER: 1,
                UT_E_XBOW: 2,
                UT_E_SPEAR: 1,
                UT_E_PIKE: 2,
                UT_E_MACE: 1,
                UT_E_SWORD: 4,
                UT_E_KNIGHT: 1,
                UT_E_LADDER: 1,
                UT_E_ENGINEER: 1,
                UT_PRIEST: 2,
                UT_E_MONK: 2,
                UT_S_CATAPULT: 6,
                UT_S_TREBUCHET: 1,
                UT_S_MANGONEL: 1,
                UT_LORD: 2,
                UT_S_TOWER: 3,
                UT_S_BATTERINGRAM: 3,
                UT_S_SHIELD: 1,
                UT_S_BALLISTA: 1,
                UT_A_ARCHER: 1,
                UT_A_SLAVE: 1,
                UT_A_SLINGER: 1,
                UT_A_ASSASSIN: 1,
                UT_A_HARCHER: 1,
                UT_A_SWORDSMAN: 3,
                UT_A_FIRETHROWER: 2,
                UT_S_FBALLISTA: 5,
            }
        ),
        unit_melee_matrix=VANILLA_MELEE_MATRIX,
    )


VANILLA_COMBAT: CombatRules = vanilla_combat_rules()


def combat_rules_from_ruleset(
    rules: LiveRuleset,
    *,
    base: CombatRules = VANILLA_COMBAT,
    rebalancer_cfg: Mapping | None = None,
    half_siege_ammo: bool | None = None,
    reduce_height_advantage_requested: bool | None = None,
    is_extreme_edition: bool = False,
    provenance: str = "ruleset_overlay",
) -> CombatRules:
    """Build provenance-tagged `CombatRules` by overlaying `LiveRuleset` (+ optional rebalancer cfg) onto `base`.

    Preserves explicit `meleeDamageVs` exceptions above `baseMeleeDamage` per `rebalancer-1.1.9`,
    keeps `reduce_height_advantage_extreme_only=True`, and respects `enable_half_siege_ammo`.
    """
    u_hp: dict[int, int | None] = dict(base.unit_health)
    u_arr: dict[int, int | None] = dict(base.unit_arrow_damage)
    u_bolt: dict[int, int | None] = dict(base.unit_bolt_damage)
    u_sling: dict[int, int | None] = dict(base.unit_sling_damage)
    u_base_m: dict[int, int | None] = dict(base.unit_base_melee)
    u_melee_vs: dict[int, dict[int, int | None]] = {
        k: dict(v) for k, v in base.unit_melee_vs.items()
    }
    u_speed: dict[int, int | None] = dict(base.unit_speed_level)
    u_range: dict[int, int | None] = dict(base.unit_nominal_range)
    field_prov = dict(base.field_provenance)

    if rules.unit_health:
        u_hp.update(rules.unit_health)
        field_prov["unit_health"] = provenance
    if rules.unit_arrow_damage:
        u_arr.update(rules.unit_arrow_damage)
        field_prov["unit_arrow_damage"] = provenance
    if rules.unit_xbow_damage:
        u_bolt.update(rules.unit_xbow_damage)
        field_prov["unit_bolt_damage"] = provenance
    if rules.unit_stone_damage:
        u_sling.update(rules.unit_stone_damage)
        field_prov["unit_sling_damage"] = provenance
    if rules.unit_speed_level:
        u_speed.update(rules.unit_speed_level)
        field_prov["unit_speed_level"] = provenance

    # Exact rebalancer-1.1.9 80x80 melee semantics: baseMeleeDamage overwrites named defenders
    # 1..77 (preserving 0, 78, 79) BEFORE applying individual meleeDamageVs overrides.
    m_matrix: tuple[tuple[int, ...], ...] | None = base.unit_melee_matrix
    if m_matrix is not None:
        if rules.unit_melee_matrix is not None and m_matrix == VANILLA_MELEE_MATRIX:
            m_matrix = rules.unit_melee_matrix
        elif rules.unit_melee_matrix is not None:
            merged_rows = [list(r) for r in m_matrix]
            for att in range(MELEE_MATRIX_DIM):
                if rules.unit_melee_matrix[att] != VANILLA_MELEE_MATRIX[att]:
                    for vic in range(MELEE_MATRIX_DIM):
                        if rules.unit_melee_matrix[att][vic] != VANILLA_MELEE_MATRIX[att][vic]:
                            merged_rows[att][vic] = rules.unit_melee_matrix[att][vic]
            m_matrix = tuple(tuple(r) for r in merged_rows)
        elif rules.unit_base_melee or rules.unit_melee_vs:
            m_matrix = build_melee_matrix(m_matrix, rules.unit_base_melee, rules.unit_melee_vs)

        if m_matrix != base.unit_melee_matrix or rules.unit_base_melee or rules.unit_melee_vs:
            for att in range(MELEE_MATRIX_DIM):
                bval = (
                    int(rules.unit_base_melee[att])
                    if att in rules.unit_base_melee
                    else _modal_melee_value(m_matrix[att])
                )
                u_base_m[att] = bval
                vs_row: dict[int, int | None] = {
                    vic: m_matrix[att][vic]
                    for vic in range(MELEE_MATRIX_DIM)
                    if m_matrix[att][vic] != bval
                    or m_matrix[att][vic] != VANILLA_MELEE_MATRIX[att][vic]
                }
                if vs_row:
                    u_melee_vs[att] = vs_row
                else:
                    u_melee_vs.pop(att, None)
            if rules.unit_base_melee:
                field_prov["unit_base_melee"] = provenance
            if rules.unit_melee_vs or m_matrix != base.unit_melee_matrix:
                field_prov["unit_melee_vs"] = provenance
                field_prov["unit_melee_matrix"] = provenance
    else:
        if rules.unit_base_melee:
            for att, dmg in rules.unit_base_melee.items():
                u_base_m[att] = dmg
                # Preserve indices outside 1..77 (0, 78, 79) when replacing baseMeleeDamage!
                prior = u_melee_vs.get(att)
                u_melee_vs[att] = (
                    {d: v for d, v in prior.items() if d not in REBALANCER_MELEE_DEFENDER_INDICES}
                    if prior
                    else {}
                )
            field_prov["unit_base_melee"] = provenance
        if rules.unit_melee_vs:
            for att, row in rules.unit_melee_vs.items():
                u_melee_vs.setdefault(att, {}).update(row)
            field_prov["unit_melee_vs"] = provenance
    if rules.unit_range:
        range_changed = any(u_range.get(k) != v for k, v in rules.unit_range.items())
        u_range.update(rules.unit_range)
        src_range_prov = rules.field_provenance.get("unit_range")
        if src_range_prov == "live_ram":
            field_prov["unit_nominal_range"] = "live_ram"
        elif range_changed:
            field_prov["unit_nominal_range"] = (
                src_range_prov
                if (src_range_prov and provenance == "ruleset_overlay")
                else provenance
            )

    siege_init = base.siege_ammo_initial
    siege_refill = base.siege_ammo_refill
    siege_bldg = dict(base.siege_building_damage)
    siege_one_shot = int(rules.siege_one_shot_threshold)
    s_bal_def = int(rules.siege_ballista_default_damage)
    s_man_def = int(rules.siege_mangonel_default_damage)
    s_cat_def = int(rules.siege_catapult_default_damage)
    s_treb_def = int(rules.siege_trebuchet_default_damage)
    u_ballista = dict(rules.unit_ballista_damage)
    u_mangonel = dict(rules.unit_mangonel_damage)
    u_catapult = dict(rules.unit_catapult_damage)
    u_trebuchet = dict(rules.unit_trebuchet_damage)
    rha_req = (
        base.reduce_height_advantage_requested
        if reduce_height_advantage_requested is None
        else bool(reduce_height_advantage_requested)
    )

    if isinstance(rebalancer_cfg, Mapping):
        siege_sec = rebalancer_cfg.get("siege")
        if isinstance(siege_sec, Mapping):
            if half_siege_ammo is None and "enable_half_siege_ammo" in siege_sec:
                half_siege_ammo = bool(siege_sec["enable_half_siege_ammo"])
            if "siegeProjectileOneShotThreshold" in siege_sec:
                siege_one_shot = int(siege_sec["siegeProjectileOneShotThreshold"])
            if "defaultBallistaBoltUnitDamage" in siege_sec:
                s_bal_def = int(siege_sec["defaultBallistaBoltUnitDamage"])
            if "defaultMangonelPebbleUnitDamage" in siege_sec:
                s_man_def = int(siege_sec["defaultMangonelPebbleUnitDamage"])
            if "defaultCatapultRockUnitDamage" in siege_sec:
                s_cat_def = int(siege_sec["defaultCatapultRockUnitDamage"])
            if "defaultTrebuchetRockUnitDamage" in siege_sec:
                s_treb_def = int(siege_sec["defaultTrebuchetRockUnitDamage"])
            if "catapultRockDamage" in siege_sec or "catapultRockCollateralDamage" in siege_sec:
                c_p, c_c = siege_bldg.get(BT_CATAPULT, (20, 10))
                siege_bldg[BT_CATAPULT] = (
                    int(siege_sec.get("catapultRockDamage", c_p)),
                    int(siege_sec.get("catapultRockCollateralDamage", c_c)),
                )
            if "trebuchetRockDamage" in siege_sec or "trebuchetRockCollateralPenalty" in siege_sec:
                t_p, t_c = siege_bldg.get(BT_TREBUCHET, (60, 30))
                new_p = int(siege_sec.get("trebuchetRockDamage", t_p))
                if "trebuchetRockCollateralPenalty" in siege_sec:
                    new_c = max(0, new_p + int(siege_sec["trebuchetRockCollateralPenalty"]))
                else:
                    new_c = t_c
                siege_bldg[BT_TREBUCHET] = (new_p, new_c)
        if (
            reduce_height_advantage_requested is None
            and "reduce_height_advantage" in rebalancer_cfg
        ):
            rha_req = bool(rebalancer_cfg["reduce_height_advantage"])

    if (
        siege_one_shot != base.siege_one_shot_threshold
        or s_bal_def != base.siege_ballista_default_damage
        or s_man_def != base.siege_mangonel_default_damage
        or s_cat_def != base.siege_catapult_default_damage
        or s_treb_def != base.siege_trebuchet_default_damage
        or u_ballista != dict(base.unit_ballista_damage)
        or u_mangonel != dict(base.unit_mangonel_damage)
        or u_catapult != dict(base.unit_catapult_damage)
        or u_trebuchet != dict(base.unit_trebuchet_damage)
    ):
        field_prov["siege_unit_damage"] = provenance

    if half_siege_ammo is None:
        half_siege_ammo = bool(rules.siege_half_ammo)

    if half_siege_ammo:
        siege_init = 10
        siege_refill = 10
        field_prov["siege_ammo"] = provenance

    if rules.fear.combat_pct != base.fear_combat_pct:
        field_prov["fear_combat_pct"] = provenance

    return CombatRules(
        name=f"{rules.name}_combat",
        provenance=provenance,
        field_provenance=MappingProxyType(field_prov),
        unit_health=MappingProxyType(u_hp),
        unit_arrow_damage=MappingProxyType(u_arr),
        unit_bolt_damage=MappingProxyType(u_bolt),
        unit_sling_damage=MappingProxyType(u_sling),
        unit_base_melee=MappingProxyType(u_base_m),
        unit_melee_vs=MappingProxyType({k: MappingProxyType(v) for k, v in u_melee_vs.items()}),
        unit_shot_cycle_ticks=base.unit_shot_cycle_ticks,
        unit_nominal_range=MappingProxyType(u_range),
        siege_engineer_crew=base.siege_engineer_crew,
        siege_ammo_initial=siege_init,
        siege_ammo_refill=siege_refill,
        siege_refill_stone_cost=base.siege_refill_stone_cost,
        siege_building_damage=MappingProxyType(siege_bldg),
        siege_one_shot_threshold=siege_one_shot,
        siege_ballista_default_damage=s_bal_def,
        siege_mangonel_default_damage=s_man_def,
        siege_catapult_default_damage=s_cat_def,
        siege_trebuchet_default_damage=s_treb_def,
        unit_ballista_damage=MappingProxyType(u_ballista),
        unit_mangonel_damage=MappingProxyType(u_mangonel),
        unit_catapult_damage=MappingProxyType(u_catapult),
        unit_trebuchet_damage=MappingProxyType(u_trebuchet),
        fear_combat_pct=rules.fear.combat_pct,
        reduce_height_advantage_requested=rha_req,
        reduce_height_advantage_extreme_only=True,
        is_extreme_edition=bool(is_extreme_edition),
        unit_speed_level=MappingProxyType(u_speed),
        unit_melee_matrix=m_matrix,
    )
