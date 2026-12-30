"""Single Source of Truth for Stronghold Crusader game facts and memory contracts.

Modeled on Age-of-Trashcan `facts.ts` + Marjapussi `engine`: every game tick
calendar constant, map/view constant, unit ID, building ID, explicit ware index
(separating 0-based `eye.json` goods indices from 1-based game `RT_*` ware IDs),
building footprint, Lua<->Python memory layout address/offset, and cached
`ai/catalog/fight.json` unit combat table lives here once as immutable stdlib
structures (`MappingProxyType`, `frozenset`, `tuple`).
"""

import json
import os
import sys
from types import MappingProxyType

# --- Calendar / Ticks ---
# source: shc-lexicon popularity_rules.json (calendar) & processSingleTimeTick 0x0045CA20
DAY_TICKS = 50
WEEK_TICKS = 200
MONTH_TICKS = 800

# --- Map / View / General ---
# source: logik.lua rohstoffkarte (400x400 diamond), eye.lua MATCH (14), altbestand 4
MAP_TILES = 400
MATCH_VIEW = 14
HUNDREDTHS = 100
THREAT_RADIUS = 40
LORD_AT_HOME = 10
ASSASSIN_SEEN = 20

# --- Unit IDs ---
# source: ai/catalog/fight.json ("names", "engines") & shc-lexicon units.json
PEASANT = 1
TUNNELER = 5
ARCHER = 22
CROSSBOWMAN = 23
SPEARMAN = 24
PIKEMAN = 25
MACEMAN = 26
SWORDSMAN = 27
KNIGHT = 28
MONK = 37
CATAPULT = 39
TREBUCHET = 40
MANGONEL = 41
SIEGE_TENT = 50
LORD = 55
SIEGE_TOWER = 58
BATTERING_RAM = 59
PORTABLE_SHIELD = 60
BALLISTA = 61
ARAB_ARCHER = 70
SLAVE = 71
SLINGER = 72
ASSASSIN = 73
HORSE_ARCHER = 74
ARAB_SWORDSMAN = 75
FIRE_THROWER = 76
FIRE_BALLISTA = 77

RANGED_UNITS = (ARCHER, CROSSBOWMAN, ARAB_ARCHER, SLINGER, HORSE_ARCHER, FIRE_THROWER)
MELEE_UNITS = (SPEARMAN, PIKEMAN, MACEMAN, SWORDSMAN, KNIGHT, MONK, SLAVE, ASSASSIN, ARAB_SWORDSMAN)
RANGED = RANGED_UNITS
RAIDERS = (SLAVE,)

# Siege engines that threaten castles and how far they damage buildings (ballista bolts do no building damage).
# source: ai/catalog/fight.json ("engines") & shc-lexicon siege_rules.json ("missiles")
ENGINE_BUILDING_REACH = MappingProxyType(
    {
        TUNNELER: 0,
        CATAPULT: 75,
        TREBUCHET: 85,
        MANGONEL: 70,
        SIEGE_TOWER: 0,
        BATTERING_RAM: 0,
        PORTABLE_SHIELD: 0,
        BALLISTA: 0,
        FIRE_BALLISTA: 54,
    }
)

# --- Building Runtime IDs ---
# source: OpenSHC BuildingType.hpp & plugin/distribution/catalog/gebaeude.json ("laufzeit")
HOVEL_TYPE = 1
HUT_TYPE = 3
OX_TETHER_TYPE = 4
IRON_MINE_TYPE = 5
PITCH_RIG_TYPE = 6
POST_TYPE = 8
BARRACKS_TYPE = 9
STOCKPILE_TYPE = 10
ARMOURY_TYPE = 11
GRANARY_TYPE = 19
QUARRY_TYPE = 20
INN_TYPE = 22
MARKET_TYPE = 26
WELL_TYPE = 27
APPLE_FARM_TYPE = 32
KEEPS = (40, 41, 42)
GATES = (45, 46)
BRIDGE_TYPE = 49
KILLING_PIT = 67
PITCH_DITCH = 68
TOWERS = (74, 75, 76, 77, 78)

# --- Explicit Ware Indexing ---
# Eliminates the off-by-one trap between 1-based game RT_* ware IDs (trade commands, works.py)
# and 0-based `eye.json` player["goods"] list indices (eye.lua loops rt = 1..24 into 0-based JSON array).
WARE_RT = MappingProxyType(
    {
        "WOOD": 2,
        "HOPS": 3,
        "STONE": 4,
        "IRON": 6,
        "PITCH": 7,
        "WHEAT": 9,
        "BREAD": 10,
        "CHEESE": 11,
        "MEAT": 12,
        "FRUIT": 13,
        "ALE": 14,
        "GOLD": 15,
        "FLOUR": 16,
        "BOWS": 17,
        "CROSSBOWS": 18,
        "SPEARS": 19,
        "PIKES": 20,
        "MACES": 21,
        "SWORDS": 22,
        "LEATHER": 23,
        "IRON_ARMOR": 24,
        "FOOD": (10, 11, 12, 13),
    }
)

EYE_GOODS_INDEX = MappingProxyType(
    {
        "WOOD": 1,
        "HOPS": 2,
        "STONE": 3,
        "IRON": 5,
        "PITCH": 6,
        "WHEAT": 8,
        "BREAD": 9,
        "CHEESE": 10,
        "MEAT": 11,
        "FRUIT": 12,
        "ALE": 13,
        "GOLD": 14,
        "FLOUR": 15,
        "BOWS": 16,
        "CROSSBOWS": 17,
        "SPEARS": 18,
        "PIKES": 19,
        "MACES": 20,
        "SWORDS": 21,
        "LEATHER": 22,
        "IRON_ARMOR": 23,
        "FOOD": (9, 10, 11, 12),
    }
)

# --- Memory Layout Constants (Lua <-> Python single contract) ---
# Checked against ai/eye/eye.lua and ai/hands/hands.py by tests/test_framework_contracts.py.
PLAYERS = 0x0115BDF8
PLAYER_SIZE = 0x39F4
UNITS_STATE = 0x01387F38
UNITS = 0x0138854C
UNIT_SIZE = 0x490
BUILDINGS = 0x00F98534
BUILDING_SIZE = 0x32C
BUILDING_COUNT = 0x00F98528
TICK = 0x0117CADC
VIEW = 0x01FE7D1C
FULL_ID = 0x0191DE10
CURRENT_AI = 0x0191DE7C
SEED = 0x01A279C4
TEAMS = 0x0117D548
GAME_OVER = 0x0117D500
PLAYER_ALIVE = 0x0117EF40
MAP_NAME = 0x01A22F9C
SALE_PRICES = 0x00617228
BUY_PRICES = 0x006171C0
START_GOLD_BASE = 0x00616680
START_GOLD_NORMAL_HUMAN = 0x00616690
START_GOLD_NORMAL_AI = 0x00616694
AI_TYPE_OFFSET = 8960
AT_FIRE_OFFSET = 136
GOODS_OFFSET = 1232
LAST_MONTH_TAX_OFFSET = 0x2154
LORD_KILLED_BY_OFFSET = 0x2210
TROOPS_LOST_OFFSET = 0x2230
TROOPS_KILLED_OFFSET = 0x2234

# --- Building Footprints (tiles per side) ---
# Matches ai/brain/ways.py SIDE and plugin/distribution/catalog/gebaeude.json (including 6: 4 for BT_PITCHRIG).
BUILDING_SIDE = MappingProxyType(
    {
        **dict.fromkeys((4, 10, 21, 48, 52, 62, 93, 100, 101), 2),
        **dict.fromkeys(
            (
                3,
                7,
                27,
                *range(30, 35),
                47,
                50,
                54,
                63,
                65,
                66,
                69,
                74,
                *range(80, 87),
                92,
                95,
                97,
                99,
            ),
            3,
        ),
        **dict.fromkeys((1, 5, 6, *range(11, 20), 28, 51, 70, 75, 87), 4),
        **dict.fromkeys(
            (
                8,
                9,
                22,
                *range(24, 27),
                46,
                49,
                53,
                *range(56, 60),
                76,
                88,
                91,
                94,
                98,
                103,
                104,
                106,
                107,
            ),
            5,
        ),
        **{
            20: 6,
            23: 6,
            35: 6,
            36: 6,
            77: 6,
            78: 6,
            79: 6,
            89: 6,
            40: 7,
            41: 7,
            45: 7,
            55: 7,
            37: 9,
            42: 11,
            38: 13,
        },
    }
)

# --- Cached fight.json Loader ---
FIGHT_CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog", "fight.json")
_FIGHT_CACHE = {}
_BATTLE_TABLE_CACHE = {}


def _freeze_engine(raw):
    return MappingProxyType(
        {
            "name": raw["name"],
            "health": raw["health"],
            "reach": raw["reach"],
            "takes": MappingProxyType({int(k): v for k, v in raw["takes"].items()}),
            "loses": MappingProxyType({int(k): v for k, v in raw["loses"].items()}),
        }
    )


def load_fight(path=None):
    """Parse `ai/catalog/fight.json` (or `path`) ONCE and return an immutable cached mapping."""
    resolved = os.path.abspath(path or FIGHT_CATALOG)
    cached = _FIGHT_CACHE.get(resolved)
    if cached is not None:
        return cached
    with open(resolved, encoding="utf-8") as handle:
        raw = json.load(handle)
    names = {int(k): v for k, v in raw.get("names", {}).items()}
    health = {int(k): v for k, v in raw["health"].items()}
    arrow = {int(k): v for k, v in raw.get("arrow", {}).items()}
    melee = {
        int(k): {int(other): points for other, points in row.items()}
        for k, row in raw["melee"].items()
    }
    engines = {}
    for kind_str, engine in raw.get("engines", {}).items():
        kind = int(kind_str)
        engines[kind] = _freeze_engine(engine)
        names.setdefault(kind, engine["name"])
        health[kind] = engine["health"]
        melee[kind] = {int(man): points for man, points in engine["takes"].items()}
        for man, points in engine["loses"].items():
            melee[int(man)][kind] = points
    for row in melee.values():
        for kind in health:
            row.setdefault(kind, 0)
    frozen = MappingProxyType(
        {
            "names": MappingProxyType(names),
            "health": MappingProxyType(health),
            "melee": MappingProxyType({k: MappingProxyType(row) for k, row in melee.items()}),
            "arrow": MappingProxyType(arrow),
            "engines": MappingProxyType(engines),
            "reach": MappingProxyType({int(k): v for k, v in raw["reach"].items()}),
            "pace": MappingProxyType({int(k): v for k, v in raw["pace"].items()}),
            "shots": MappingProxyType(
                {
                    int(by): MappingProxyType({int(k): v for k, v in row.items()})
                    for by, row in raw["shots"].items()
                }
            ),
            "lords": MappingProxyType({int(k): v for k, v in raw["lords"].items()}),
            "assassins": MappingProxyType({int(k): v for k, v in raw["assassins"].items()}),
        }
    )
    _FIGHT_CACHE[resolved] = frozen
    return frozen


def battle_table(path=None):
    """Cached plain-dict combat table matching `battle.numbers()`, derived from `load_fight()`."""
    resolved = os.path.abspath(path or FIGHT_CATALOG)
    cached = _BATTLE_TABLE_CACHE.get(resolved)
    if cached is not None:
        return cached
    data = load_fight(resolved)
    table = {
        "health": dict(data["health"]),
        "melee": {k: dict(row) for k, row in data["melee"].items()},
        "shots": {k: dict(row) for k, row in data["shots"].items()},
        "reach": dict(data["reach"]),
        "pace": dict(data["pace"]),
        "lords": dict(data["lords"]),
        "assassins": dict(data["assassins"]),
    }
    _BATTLE_TABLE_CACHE[resolved] = table
    return table


_FIGHT = load_fight()
RANGE = _FIGHT["reach"]
PACE = _FIGHT["pace"]
HEALTH = _FIGHT["health"]
MELEE = _FIGHT["melee"]
ARROW = _FIGHT["arrow"]
SHOTS = _FIGHT["shots"]
ENGINES = _FIGHT["engines"]
LORDS = _FIGHT["lords"]
ASSASSINS = _FIGHT["assassins"]

if __name__ in sys.modules:
    sys.modules.setdefault("samurai_facts", sys.modules[__name__])
