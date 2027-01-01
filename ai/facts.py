"""Single Source of Truth for Stronghold Crusader game facts and memory contracts.

Modeled on Age-of-Trashcan `facts.ts` + Marjapussi `engine`: every game tick
calendar constant, map/view constant, unit ID, building ID, explicit ware index
(separating 0-based `eye.json` goods indices from 1-based game `RT_*` ware IDs),
building footprint, Lua<->Python memory layout address/offset, and cached
`ai/catalog/fight.json` unit combat table lives here once as immutable stdlib
structures (`MappingProxyType`, `frozenset`, `tuple`).
"""

import importlib.util
import json
import os
import sys
from types import MappingProxyType


def _load_corpus_schema():
    """Load `ai/corpus/schema.py` cleanly whether imported via package or standalone file path."""
    mod = sys.modules.get("ai.corpus.schema")
    if mod is not None:
        return mod
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    try:
        from ai.corpus import schema as corpus_schema

        return corpus_schema
    except Exception:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus", "schema.py")
        spec = importlib.util.spec_from_file_location("samurai_corpus_schema", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["samurai_corpus_schema"] = mod
        spec.loader.exec_module(mod)
        return mod


_CORPUS_SCHEMA = _load_corpus_schema()

# Canonical SHC 1.41 HD (3BB0A8C1) 80x80 MELEE_DAMAGE[80][80] and UNIT_CAN_MELEE[80].
# Keeping UNIT_CAN_MELEE (attack eligibility) explicitly separate from raw MELEE_DAMAGE
# avoids confounding siege engine/worker raw table rows with melee combat eligibility.
MELEE_MATRIX_80X80 = _CORPUS_SCHEMA.VANILLA_MELEE_MATRIX
UNIT_CAN_MELEE = MappingProxyType(
    {uid: bool(flag) for uid, flag in enumerate(_CORPUS_SCHEMA.VANILLA_UNIT_CAN_MELEE)}
)
MELEE_ELIGIBLE_UNITS = frozenset(uid for uid, can in UNIT_CAN_MELEE.items() if can)


def can_unit_melee(unit_type: int) -> bool:
    """Return OpenSHC `DAT_UnitPropertiesDefinedData::UNIT_CAN_MELEE[unit_type]` eligibility."""
    return bool(UNIT_CAN_MELEE.get(int(unit_type), False))


def tactical_melee_table(unit_ids, melee_matrix=MELEE_MATRIX_80X80):
    """Derive a tactical `{attacker: {defender: dmg}}` melee table from an 80x80 canonical matrix."""
    ids = tuple(int(u) for u in unit_ids)
    dim = len(melee_matrix)
    return {
        att: {
            vic: (int(melee_matrix[att][vic]) if 0 <= att < dim and 0 <= vic < dim else 0)
            for vic in ids
        }
        for att in ids
    }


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
LADDERMAN = 29
ENGINEER = 30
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
EURO_UNITS = (ARCHER, CROSSBOWMAN, SPEARMAN, PIKEMAN, MACEMAN, SWORDSMAN, KNIGHT)
SIEGE_RELOADABLE = (CATAPULT, TREBUCHET)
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
FLETCHER_TYPE = 12
BLACKSMITH_TYPE = 13
POLETURNER_TYPE = 14
ARMOURER_TYPE = 15
TANNER_TYPE = 16
GRANARY_TYPE = 19
QUARRY_TYPE = 20
INN_TYPE = 22
ENGINEERS_GUILD_TYPE = 24
TUNNELERS_GUILD_TYPE = 25
MARKET_TYPE = 26
WELL_TYPE = 27
SIEGE_TENT_TYPE = 29
APPLE_FARM_TYPE = 32
STABLES_TYPE = 35
KEEPS = (40, 41, 42)
GATEHOUSE_LARGE_TYPE = 45
GATEHOUSE_SMALL_TYPE = 46
GATES = (45, 46)
BRIDGE_TYPE = 49
KILLING_PIT = 67
PITCH_DITCH = 68
TOWER_LOOKOUT_TYPE = 74
TOWER_PERIMETER_TYPE = 75
TOWER_DEFENSE_TYPE = 76
TOWER_SQUARE_TYPE = 77
TOWER_ROUND_TYPE = 78
TOWERS = (74, 75, 76, 77, 78)
MANGONEL_BUILDING_TYPE = 86
BALLISTA_BUILDING_TYPE = 87

# --- OpenSHC GameCommandType, Mappers & Combat Constants ---
# Verified against OpenSHC/Commands/GameCommandType.hpp, MappersEnum.hpp, WallConstants.hpp,
# BuildingsState/getBuildingHeightForBuildingID.cpp, and UnitsState/processEntityDamageToUnit.cpp.
GCT_PLACE_WALL = 25
GCT_PLACE_BUILDING = 28
GCT_RECRUIT_UNIT = 31
GCT_WORKSHOP_SWITCH = 33
GCT_DRAWBRIDGE = 37
GCT_SIEGE_TENT = 42
GCT_OPEN_OR_CLOSE_GATE = 45
GCT_UNIT_STANCE = 70
GCT_UNIT_EXTEND_RALLY_POINT = 71
GCT_RELOAD_SIEGE = 86
GCT_SEND_GOODS = 113
P2P_SEND_GOODS = 2

USE_STAND_GROUND = 0
USE_DEFENSIVE = 1
USE_AGGRESSIVE = 2

M_MAPPER_WALL = 25
M_MAPPER_CRENAL = 26
M_MAPPER_STAIR = 27
M_MAPPER_WOODWALL = 46
M_MAPPER_TOWER1 = 110
M_MAPPER_TOWER2 = 111
M_MAPPER_TOWER3 = 112
M_MAPPER_TOWER4 = 113
M_MAPPER_TOWER5 = 114
M_MAPPER_CATAPULT = 190
M_MAPPER_TREBUCHET = 191
M_MAPPER_SIEGE_TOWER = 192
M_MAPPER_BATTERING_RAM = 193
M_MAPPER_PORTABLE_SHIELD = 194
M_MAPPER_MANGONEL = 210
M_MAPPER_BALLISTA = 211
M_MAPPER_ARAB_BALLISTA = 358

WALL_LOW_HEIGHT = 60
WALL_LOW_CRENAL_HEIGHT = 68
WALL_HIGH_HEIGHT = 90
WALL_HIGH_CRENAL_HEIGHT = 98
SIEGE_RELOAD_STONE = 10
SIEGE_RELOAD_BOULDERS = 20
MAX_RALLY_POINTS = 10

# OpenSHC BuildingsState::getBuildingHeightForBuildingID (0x00409DB0)
STRUCTURE_HEIGHT = MappingProxyType(
    {
        40: 64,
        41: 92,
        42: 190,
        45: 128,
        46: 128,
        69: 118,
        74: 296,
        75: 148,
        76: 180,
        77: 192,
        78: 192,
    }
)

# OpenSHC UnitsState::processEntityDamageToUnit (0x00531920) ET_BALLISTA damage by UnitType
BALLISTA_DAMAGE = MappingProxyType(
    {
        LORD: 50,
        PORTABLE_SHIELD: 500,
        BALLISTA: 2000,
        MANGONEL: 2000,
        FIRE_BALLISTA: 2000,
        CATAPULT: 2500,
        TREBUCHET: 4000,
        BATTERING_RAM: 20000,
        SIEGE_TOWER: 20000,
    }
)
BALLISTA_DEFAULT_DAMAGE = 10000

# OpenSHC UnitsState::euroRecruit (0x0052E960) & IsEuroUnitRecruitableUnk (0x00464DA0)
# Equipment & default Vanilla gold cost per European barracks unit (overrideable per balance).
EURO_UNIT_REQUIREMENTS = MappingProxyType(
    {
        ARCHER: MappingProxyType({"weapon": 17, "armor": None, "horse": False, "gold": 12}),
        CROSSBOWMAN: MappingProxyType({"weapon": 18, "armor": 23, "horse": False, "gold": 20}),
        SPEARMAN: MappingProxyType({"weapon": 19, "armor": None, "horse": False, "gold": 8}),
        PIKEMAN: MappingProxyType({"weapon": 20, "armor": 24, "horse": False, "gold": 20}),
        MACEMAN: MappingProxyType({"weapon": 21, "armor": 23, "horse": False, "gold": 20}),
        SWORDSMAN: MappingProxyType({"weapon": 22, "armor": 24, "horse": False, "gold": 40}),
        KNIGHT: MappingProxyType({"weapon": 22, "armor": 24, "horse": True, "gold": 40}),
    }
)

# OpenSHC Building.hpp / Unit.hpp tactical offsets
UNIT_STONE_AMMO_OFFSET = 0x362
BUILDING_PRODUCED_ITEM_OFFSET = 0x290
BUILDING_TOWER_ENGINE_OFFSET = 0x295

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
        "LEATHER_ARMOR": 23,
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
        "LEATHER_ARMOR": 22,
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
TICK = 0x0117CADC  # MapAndTimeState::totalGameTicksUnk (legacy GameState_mapTimeInTicks alias)
GAMECORE_MAP_TIME_IN_TICKS = 0x01FE7DA8  # GameCore::mapTimeInTicks (OpenSHC GameCore.hpp)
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
    engines = {}
    for kind_str, engine in raw.get("engines", {}).items():
        kind = int(kind_str)
        engines[kind] = _freeze_engine(engine)
        names.setdefault(kind, engine["name"])
        health[kind] = engine["health"]
    if resolved == os.path.abspath(FIGHT_CATALOG):
        # Derive tactical fighter & engine melee table directly from canonical 80x80 EXE matrix
        # (fixes zeroed engine/tunneler pairs such as (5, 5) == 25 while keeping UNIT_CAN_MELEE separate).
        melee = tactical_melee_table(health.keys(), MELEE_MATRIX_80X80)
    else:
        melee = {
            int(k): {int(other): points for other, points in row.items()}
            for k, row in raw["melee"].items()
        }
        for kind_str, engine in raw.get("engines", {}).items():
            kind = int(kind_str)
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
    sys.modules.setdefault("ai.facts", sys.modules[__name__])
