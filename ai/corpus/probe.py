"""Tick-0 batched RAM balance probe (with x86 trampoline decoding) & UCP3 rebalancer overlay.

Reads every Stronghold Crusader 1.41 table in ONE batched `peek` request at Tick 0 (<5 ms
once per match, 0.00 ms/tick after), and decodes `rebalancer-1.1.9` `0xE8`/`0xE9` trampolines
for taxation, food, beer, religion, fear factor, and double iron pickup.

All addresses are grounded directly in `OpenSHC/src/OpenSHC/` (target SHC 1.41 HD 3BB0A8C1):
  - `DAT_BuildingsState::buildingCosts[110]`              `0x01124CF4` (550 words)
  - `BuildingDefinedData::BuildingNumberOfPopulation[110]` `0x005BA438` (110 words)
  - `BuildingDefinedData::EmployeeCountPerBuildingType[110]` `0x005B8B58` (110 words)
  - `BuildingDefinedData::StorageLimitResourceTypeArray[26]` `0x005B8D10` (26 words)
  - `DAT_GameState::mapAndTime.buyAndSalesPriceArray[25]` `0x0117CFD4` (50 words)
  - `DAT_GameState::playerDataArray[slot].startResources[25]` `0x0115BDF8 + slot*0x39F4 + 0x46C`
  - `DAT_GameState::mapAndTime.skirmishNoRushTicks`       `0x0117EF7C` (1 word)
  - `DAT_TroopDefinedData::PeasantSpawnClockSkirmish[21]` `0x00AB8EC8` (21 words)
  - `DAT_TroopDefinedData::BarracksUnitCost[7]`           `0x00AB9114` (7 words)
  - `DAT_TroopDefinedData::NonEuroUnitCost[11]`           `0x00AB913C` (11 words)
  - `DAT_UnitPropertiesDefinedData::UNIT_MOVEMENT_SPEED_ARRAY[80]` `0x00B4E5A0` (80 words)
  - `DAT_UnitPropertiesDefinedData::BASE_HP[80]`          `0x00B4E960` (80 words)
  - `DAT_UnitPropertiesDefinedData::ARROW_DAMAGE[80]`     `0x00B4EAA0` (80 words)
  - `DAT_UnitPropertiesDefinedData::STONE_DAMAGE[80]`     `0x00B4EBE0` (80 words)
  - `DAT_UnitPropertiesDefinedData::BOLT_DAMAGE[80]`      `0x00B4ED20` (80 words)
  - `DAT_UnitPropertiesDefinedData::MELEE_DAMAGE[80][80]` `0x00B4EE60` (80 words / attacker row)

100% Python stdlib-only.
"""

from __future__ import annotations

import collections
import functools
import json
import struct
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Mapping

from ai.corpus.schema import (
    BT_APOTHECARY,
    BT_APPLEFARM,
    BT_ARMORY,
    BT_ARMOURER,
    BT_BAKERY,
    BT_BALLISTA,
    BT_BARRACKS,
    BT_BATTERINGRAM,
    BT_BLACKSMITH,
    BT_BREWERY,
    BT_BURNINGSTAKE,
    BT_CATAPULT,
    BT_CATHEDRAL,
    BT_CESSPIT,
    BT_CHAPEL,
    BT_CHOPPINGBLOCK,
    BT_CHURCH,
    BT_DAIRYFARM,
    BT_DANCINGBEAR,
    BT_DOGCAGE,
    BT_DRAWBRIDGE,
    BT_DUNGEON,
    BT_DUNKINGSTOOL,
    BT_ENGINEERSGUILD,
    BT_FIREBALLISTA,
    BT_FLETCHER,
    BT_GALLOWS,
    BT_GARDEN,
    BT_GATEHOUSELARGE,
    BT_GATEHOUSESMALL,
    BT_GIBBET,
    BT_GRANARY,
    BT_HOPFARM,
    BT_HOUSE,
    BT_HOVEL,
    BT_HUNTERSHUT,
    BT_INN,
    BT_IRONMINE,
    BT_KEEPFIVE,
    BT_KEEPFOUR,
    BT_KILLINGPIT,
    BT_MANGONEL,
    BT_MANORHOUSE,
    BT_MARKETPLACE,
    BT_MAYPOLE,
    BT_MERCENARYPOST,
    BT_MILL,
    BT_OILSMELTER,
    BT_OXTETHER,
    BT_PITCHRIG,
    BT_POLETURNER,
    BT_QUARRY,
    BT_QUARRYSTOCKPILE,
    BT_RACKFLOGGING,
    BT_SHIELD,
    BT_SHRINE,
    BT_SIEGETOWER,
    BT_STABLES,
    BT_STATUE,
    BT_STOCKPILE,
    BT_STOCKS,
    BT_STONEKEEP,
    BT_STRETCHINGRACK,
    BT_STRONGHOLD,
    BT_TANNER,
    BT_TOWER1,
    BT_TOWER2,
    BT_TOWER3,
    BT_TOWER4,
    BT_TOWER5,
    BT_TREBUCHET,
    BT_TUNNELERSGUILD,
    BT_WATERPOT,
    BT_WELL,
    BT_WHEATFARM,
    BT_WITCHHOIST,
    BT_WOODCUTTERSHUT,
    MELEE_MATRIX_DIM,
    REBALANCER_MELEE_DEFENDER_INDICES,
    RT_ALE,
    RT_APPLE,
    RT_BOW,
    RT_BREAD,
    RT_CHEESE,
    RT_CROSSBOW,
    RT_FLOUR,
    RT_HOPS,
    RT_IRON,
    RT_IRONARMOR,
    RT_LEATHERARMOR,
    RT_MACE,
    RT_MEAT,
    RT_PIKE,
    RT_PITCH,
    RT_SPEAR,
    RT_STONE,
    RT_SWORD,
    RT_WHEAT,
    RT_WOOD,
    SIEGE_BALLISTA_MANGONEL_SPECIAL_UNITS,
    SIEGE_ROCK_SPECIAL_UNITS,
    UT_A_ARCHER,
    UT_A_ASSASSIN,
    UT_A_FIRETHROWER,
    UT_A_HARCHER,
    UT_A_SLAVE,
    UT_A_SLINGER,
    UT_A_SWORDSMAN,
    UT_ANTELOPESHDEER,
    UT_APPLEFARMER,
    UT_ARMORER,
    UT_BAKER,
    UT_BREWER,
    UT_BURNING_ANIMAL_BIG,
    UT_BURNING_ANIMAL_SMALL,
    UT_BURNINGMAN,
    UT_CAGEDOG,
    UT_CAMELSHBEAR,
    UT_CHICKEN,
    UT_CHILD,
    UT_COW,
    UT_CROW,
    UT_DAIRYFARMER,
    UT_DRUNK,
    UT_E_ARCHER,
    UT_E_ARCHER_DEBUG,
    UT_E_ENGINEER,
    UT_E_KNIGHT,
    UT_E_LADDER,
    UT_E_MACE,
    UT_E_MONK,
    UT_E_PIKE,
    UT_E_SPEAR,
    UT_E_SWORD,
    UT_E_XBOW,
    UT_FIREEATER,
    UT_FIREFIGHTER,
    UT_FLETCHER,
    UT_GHOST,
    UT_HEALER,
    UT_HOPSFARMER,
    UT_HUNTER,
    UT_HUNTERDOG,
    UT_INNKEEPER,
    UT_JESTER,
    UT_JUGGLER,
    UT_LADY,
    UT_LIONSHWOLF,
    UT_LORD,
    UT_MILLER,
    UT_MINER,
    UT_MOTHER,
    UT_PEASANT,
    UT_PITCHMAN,
    UT_POLETURNER,
    UT_PRIEST,
    UT_QUARRYMASON,
    UT_QUARRYOX,
    UT_QUARRYWORKER,
    UT_RABBIT,
    UT_S_BALLISTA,
    UT_S_BATTERINGRAM,
    UT_S_CATAPULT,
    UT_S_FBALLISTA,
    UT_S_MANGONEL,
    UT_S_SHIELD,
    UT_S_SIEGETENT,
    UT_S_TOWER,
    UT_S_TREBUCHET,
    UT_SEAGULL,
    UT_SMITH,
    UT_TANNER,
    UT_TRADER,
    UT_TRADERHORSE,
    UT_TRANSPORTMINER,
    UT_TUNNELER,
    UT_WHEATFARMER,
    UT_WOODCUTTER,
    VANILLA,
    VANILLA_MELEE_MATRIX,
    AleRule,
    FearRule,
    FoodRule,
    LiveRuleset,
    ProbeCapabilities,
    ReligionRule,
    TaxRule,
    _modal_melee_value,
    effective_melee_matrix,
)

# --- OpenSHC Verified Static Data Table Virtual Addresses (SHC 1.41 HD 3BB0A8C1) ---
LAYOUT_SHC_141_HD = "shc_141_hd_3bb0a8c1"
KNOWN_LAYOUTS: frozenset[str] = frozenset({LAYOUT_SHC_141_HD})

ADDR_BUILDING_COSTS = 0x01124CF4  # DAT_BuildingsState::buildingCosts[110] (5 * int32 each)
WORDS_BUILDING_COSTS = 110 * 5

ADDR_POPULATION_PROVIDED = (
    0x005BA438  # BuildingDefinedData::BuildingNumberOfPopulationProvided[110]
)
WORDS_POPULATION_PROVIDED = 110

ADDR_EMPLOYEE_COUNT = 0x005B8B58  # BuildingDefinedData::EmployeeCountPerBuildingType[110]
WORDS_EMPLOYEE_COUNT = 110

ADDR_STORAGE_LIMIT = 0x005B8D10  # BuildingDefinedData::StorageLimitResourceTypeArray[26]
WORDS_STORAGE_LIMIT = 26

# RenderingDefinedData.hpp:170-176 (base 0x005C2A6C) — exact OpenSHC array lengths:
#   StartGoldPerFairnessLevel[3][5][2] = 30 int32 (0x00616680)
#   BuyPricePerResource[26]            = 26 int32 (0x006171C0)
#   SalesPricePerResource[25]          = 25 int32 (0x00617228)
#   NoRushTicks[5]                     =  5 int32 (0x0061728C)
ADDR_RENDERING_START_GOLD = 0x00616680
START_GOLD_DIMS = (3, 5, 2)
WORDS_RENDERING_START_GOLD = 3 * 5 * 2  # 30 int32

ADDR_RENDERING_BUY_PRICES = 0x006171C0
WORDS_RENDERING_BUY_PRICES = 26  # BuyPricePerResource[26]

ADDR_RENDERING_SALE_PRICES = 0x00617228
WORDS_RENDERING_SALE_PRICES = 25  # SalesPricePerResource[25]

ADDR_RENDERING_NO_RUSH = 0x0061728C
WORDS_RENDERING_NO_RUSH = 5  # NoRushTicks[5]

ADDR_BUY_SELL_PRICES = 0x0117CFD4  # mapAndTime.buyAndSalesPriceArray[25] ({buy, sell} int32 pairs)
WORDS_BUY_SELL_PRICES = 25 * 2

ADDR_PLAYERS = 0x0115BDF8
PLAYER_SIZE = 0x39F4
OFF_START_RESOURCES = 0x046C  # PlayerData::startResources[25]
WORDS_START_RESOURCES = 25

ADDR_SKIRMISH_NO_RUSH_TICKS = 0x0117EF7C  # mapAndTime.skirmishNoRushTicks
WORDS_SKIRMISH_NO_RUSH_TICKS = 1

ADDR_PEASANT_CLOCK_SKIRMISH = 0x00AB8EC8  # TroopDefinedData::PeasantSpawnClockIncrementSkirmish[21]
WORDS_PEASANT_CLOCK_SKIRMISH = 21

ADDR_BARRACKS_UNIT_COST = 0x00AB9114  # TroopDefinedData::BarracksUnitCost[7] (UT 22..28)
WORDS_BARRACKS_UNIT_COST = 7

ADDR_NON_EURO_UNIT_COST = 0x00AB913C  # TroopDefinedData::NonEuroUnitCost[11]
WORDS_NON_EURO_UNIT_COST = 11

# OpenSHC UnitsState::nonEuroRecruit (0x0052EC10): rebalancer-1.1.9 patches Engineer,
# Ladderman, Tunneler, and Monk recruitment gold costs directly as `mov ebp, imm32` (0xBD)
# immediates inside this function rather than into NonEuroUnitCost[11].
ADDR_NON_EURO_RECRUIT_CODE = 0x0052EC10
WORDS_NON_EURO_RECRUIT_CODE = 21  # 84 bytes (+0..+83)

# OpenSHC DAT_UnitPropertiesDefinedData (0x00B4DF4C, UnitPropertiesDefinedData.hpp:31-40)
ADDR_UNIT_PROPERTIES = 0x00B4DF4C
ADDR_UNIT_SPEED = 0x00B4E5A0  # UNIT_MOVEMENT_SPEED_ARRAY[80] (+0x0654)
WORDS_UNIT_SPEED = 80
ADDR_UNIT_HEALTH = 0x00B4E960  # BASE_HP[80] (+0x0A14)
WORDS_UNIT_HEALTH = 80
ADDR_UNIT_ARROW_DAMAGE = 0x00B4EAA0  # ARROW_DAMAGE[80] (+0x0B54)
WORDS_UNIT_ARROW_DAMAGE = 80
ADDR_UNIT_STONE_DAMAGE = 0x00B4EBE0  # STONE_DAMAGE[80] (+0x0C94)
WORDS_UNIT_STONE_DAMAGE = 80
ADDR_UNIT_XBOW_DAMAGE = 0x00B4ED20  # BOLT_DAMAGE[80] (+0x0DD4)
WORDS_UNIT_XBOW_DAMAGE = 80
ADDR_UNIT_MELEE_DAMAGE = 0x00B4EE60  # MELEE_DAMAGE[80][80] (+0x0F14)
MELEE_MATRIX_ROWS = MELEE_MATRIX_DIM
WORDS_UNIT_MELEE_ROW = MELEE_MATRIX_DIM
WORDS_UNIT_MELEE_MATRIX = MELEE_MATRIX_DIM * MELEE_MATRIX_DIM
ALL_MELEE_ATTACKER_IDS: tuple[int, ...] = tuple(range(MELEE_MATRIX_DIM))

# OpenSHC DAT_EntityDefinedData::EntityTypeArrayForProjectileRange[38] (0x005B6358).
# Rebalancer-1.1.9 writes xbow/catapult/treb/mangonel/towerbal/slinger/firethrower/fbal
# directly into this table, and splits bow units (22/70/74) via the trampoline at
# `range_split_addr1` (`0x0054B201` in `UnitsState::acquireShootTarget`).
ADDR_PROJECTILE_RANGES = 0x005B6358
WORDS_PROJECTILE_RANGES = 38

ENTITY_RANGE_INDEX_TO_UNIT_IDS: Mapping[int, tuple[int, ...]] = MappingProxyType(
    {
        1: (UT_E_ARCHER, UT_A_ARCHER, UT_A_HARCHER),  # ET_ARROW_AND_DEFAULT (54 Vanilla)
        2: (UT_S_CATAPULT,),  # ET_CATAPULT (75 Vanilla, 57 Ascension)
        3: (UT_S_TREBUCHET,),  # ET_TREBUCHET (85 Vanilla, 68 Ascension)
        4: (UT_S_MANGONEL,),  # ET_MANGONEL (70 Vanilla, 54 Ascension)
        7: (UT_E_XBOW,),  # ET_CROSSBOWARROW (54 Vanilla, 40 Ascension)
        20: (UT_S_BALLISTA,),  # ET_BALLISTA (85 Vanilla, 68 Ascension)
        33: (UT_A_SLINGER,),  # ET_SLINGER (22 Vanilla, 18 Ascension)
        34: (UT_A_FIRETHROWER,),  # ET_FIRETHROWER (11 Vanilla, 11 Ascension)
        37: (UT_S_FBALLISTA,),  # ET_FIREBALLISTA (54 Vanilla, 39 Ascension)
    }
)

# Exact 20 tradeable market resources (aligned with OpenSHC-Tools-AI/python/openshc_facts/balance.py,
# excluding internal non-tradeable slots RT_LOGS=1, RT_PARTIALSTONE=5, RT_PARTIALPITCH=8, RT_GOLD=15).
TRADEABLE_MARKET_RESOURCE_IDS: frozenset[int] = frozenset(VANILLA.resource_buy.keys())

# Combat, siege, and utility unit types tracked by live combat probing (all 28 REBALANCER_UNIT_IDS)
COMBAT_UNIT_IDS: tuple[int, ...] = (
    UT_TUNNELER,
    UT_E_ARCHER,
    UT_E_XBOW,
    UT_E_SPEAR,
    UT_E_PIKE,
    UT_E_MACE,
    UT_E_SWORD,
    UT_E_KNIGHT,
    UT_E_LADDER,
    UT_E_ENGINEER,
    UT_PRIEST,
    UT_E_MONK,
    UT_S_CATAPULT,
    UT_S_TREBUCHET,
    UT_S_MANGONEL,
    UT_LORD,
    UT_S_TOWER,
    UT_S_BATTERINGRAM,
    UT_S_SHIELD,
    UT_S_BALLISTA,
    UT_A_ARCHER,
    UT_A_SLAVE,
    UT_A_SLINGER,
    UT_A_ASSASSIN,
    UT_A_HARCHER,
    UT_A_SWORDSMAN,
    UT_A_FIRETHROWER,
    UT_S_FBALLISTA,
)
COMBAT_MELEE_ATTACKER_IDS: tuple[int, ...] = (
    UT_TUNNELER,
    UT_E_ARCHER,
    UT_E_XBOW,
    UT_E_SPEAR,
    UT_E_PIKE,
    UT_E_MACE,
    UT_E_SWORD,
    UT_E_KNIGHT,
    UT_E_LADDER,
    UT_E_ENGINEER,
    UT_E_MONK,
    UT_LORD,
    UT_A_ARCHER,
    UT_A_SLAVE,
    UT_A_SLINGER,
    UT_A_ASSASSIN,
    UT_A_HARCHER,
    UT_A_SWORDSMAN,
    UT_A_FIRETHROWER,
)
_MELEE_MODE_DEFENDERS: tuple[int, ...] = (
    UT_E_ARCHER,
    UT_E_XBOW,
    UT_E_SPEAR,
    UT_E_PIKE,
    UT_E_MACE,
    UT_E_SWORD,
    UT_E_KNIGHT,
    UT_E_MONK,
    UT_LORD,
    UT_A_ARCHER,
    UT_A_SLAVE,
    UT_A_SLINGER,
    UT_A_ASSASSIN,
    UT_A_HARCHER,
    UT_A_SWORDSMAN,
    UT_A_FIRETHROWER,
)

# Exact Vanilla SHC 1.41 HD (3BB0A8C1) unit combat baselines read from DAT_UnitPropertiesDefinedData.
# Only RAM entries diverging from these exact Vanilla values are recorded as overrides on LiveRuleset,
# preserving bit-for-bit Vanilla fingerprint parity while surfacing every modded combat change live.
_VANILLA_UNIT_SPEED: Mapping[int, int] = MappingProxyType(
    {
        5: 1,
        22: 1,
        23: 2,
        24: 1,
        25: 2,
        26: 1,
        27: 4,
        28: 1,
        29: 1,
        30: 1,
        33: 2,
        37: 2,
        39: 6,
        40: 1,
        41: 1,
        55: 2,
        58: 3,
        59: 3,
        60: 1,
        61: 1,
        70: 1,
        71: 1,
        72: 1,
        73: 1,
        74: 1,
        75: 3,
        76: 2,
        77: 5,
    }
)
_VANILLA_UNIT_HEALTH: Mapping[int, int] = MappingProxyType(
    {
        5: 10000,
        22: 10000,
        23: 15000,
        24: 10000,
        25: 50000,
        26: 15000,
        27: 25000,
        28: 20000,
        29: 5000,
        30: 5000,
        33: 2500,
        37: 15000,
        39: 10000,
        40: 12000,
        41: 10000,
        55: 150000,
        58: 240000,
        59: 150000,
        60: 10000,
        61: 10000,
        70: 12000,
        71: 6000,
        72: 9000,
        73: 15000,
        74: 10000,
        75: 20000,
        76: 7000,
        77: 10000,
    }
)
_VANILLA_UNIT_ARROW_DAMAGE: Mapping[int, int] = MappingProxyType(
    {
        5: 5000,
        22: 2000,
        23: 1500,
        24: 3500,
        25: 1000,
        26: 1000,
        27: 150,
        28: 150,
        29: 1000,
        30: 2000,
        33: 15000,
        37: 4000,
        39: 300,
        40: 200,
        41: 1200,
        55: 100,
        58: 3000,
        59: 3000,
        60: 50,
        61: 2000,
        70: 2000,
        71: 7000,
        72: 4000,
        73: 1500,
        74: 1250,
        75: 300,
        76: 1250,
        77: 500,
    }
)
_VANILLA_UNIT_STONE_DAMAGE: Mapping[int, int] = MappingProxyType(
    {
        5: 5000,
        22: 1000,
        23: 750,
        24: 1800,
        25: 500,
        26: 500,
        27: 150,
        28: 150,
        29: 2500,
        30: 2000,
        33: 5000,
        37: 500,
        39: 200,
        40: 150,
        41: 1000,
        55: 100,
        58: 2000,
        59: 2000,
        60: 10,
        61: 1000,
        70: 500,
        71: 4000,
        72: 3000,
        73: 500,
        74: 500,
        75: 200,
        76: 400,
        77: 100,
    }
)
_VANILLA_UNIT_XBOW_DAMAGE: Mapping[int, int] = MappingProxyType(
    {
        5: 15000,
        22: 15000,
        23: 5000,
        24: 15000,
        25: 3000,
        26: 5000,
        27: 2200,
        28: 2500,
        29: 2500,
        30: 10000,
        33: 15000,
        37: 7000,
        39: 1500,
        40: 1000,
        41: 1500,
        55: 150,
        58: 8000,
        59: 8000,
        60: 150,
        61: 3000,
        70: 10000,
        71: 6000,
        72: 8000,
        73: 8000,
        74: 8000,
        75: 8000,
        76: 8000,
        77: 500,
    }
)
# Exact Vanilla 1.41 MELEE_DAMAGE[att][def] derived from canonical 80x80 VANILLA_MELEE_MATRIX
# stored as (modal_damage, {def: exception_damage}) across ALL 80 attackers and ALL 80 defenders.
_VANILLA_UNIT_MELEE: Mapping[int, tuple[int, Mapping[int, int]]] = MappingProxyType(
    {
        att: (
            _modal_melee_value(VANILLA_MELEE_MATRIX[att]),
            MappingProxyType(
                {
                    vic: VANILLA_MELEE_MATRIX[att][vic]
                    for vic in range(MELEE_MATRIX_DIM)
                    if VANILLA_MELEE_MATRIX[att][vic]
                    != _modal_melee_value(VANILLA_MELEE_MATRIX[att])
                }
            ),
        )
        for att in range(MELEE_MATRIX_DIM)
    }
)

# --- Verified OpenSHC / Rebalancer-1.1.9 Hook Sites (SHC 1.41 HD 3BB0A8C1) ---
# Every VA is AOB-verified directly against Stronghold Crusader.exe (3BB0A8C1) and
# rebalancer-1.1.9/init.lua SITES + resource_production_offset_map.
DEFAULT_HOOK_SITES: Mapping[str, int] = MappingProxyType(
    {
        "tax_gold": 0x00459080,  # tax_addr: calculateTaxIncomeForPlayer
        "tax_neutral": 0x0045BF7D,  # neutral_level_addr_1: 83 F8 <neutral>
        "tax_pop": 0x0045BA2B,  # actual_effect_addr: 83 F8 <neutral> ... 8B 80 <pop_table_addr>
        "food_pop": 0x0045B935,  # food_addr_3: B9 <r0> ... r1-1@+32, r4@+50, r3@+60, v2..v4@+84/+94/+104
        "food_clock": 0x00458BBE,  # food_point_addr: int32 15000 (98 3A 00 00)
        "beer_pop": 0x0045BBC6,  # beer_addr_3: 83 F8 19 ... or E9 <scaling_code>
        "beer_coverage": 0x00458E34,  # beer_coverage_addr: +17 -> 69 C0 <coverage_per_inn * 100>
        "beer_flagons": 0x0054134A,  # flagon_mul_addr: +6 -> 66 81 ... +13 -> uint16 flagons
        "religion_pop": 0x0045BB30,  # religion_addr_1: 83 F8 18 ... or 50 E9 <scaling>, church@+64, cath@+76
        "fear_pop": 0x0045BC1D,  # ff_addr_3: 8B 84 3E 74 2E 03 00 (+7: vanilla 83 F8 01 or E9 -> table)
        "fear_prod": 0x00458ECD,  # productivity_addr: C7 01 <150> ... 11 productivity immediates
        "fear_combat": 0x00531200,  # combat_bonus_memory_addr: vanilla 83 C0 14 or 31 C9 E9 -> table
        "fear_coverage": 0x0040B41E,  # ff_coverage_addr: vanilla C1 F9 04 83 C1 01 or E9 -> shift
        "fear_resting": 0x00549B47,  # resting_factor_addr: uint8 resting_factor + 0F B7 86
        "iron_double_pickup": 0x00566136,  # iron_wait_addr: vanilla 33 C9 vs rebalancer 83 B8
        "leather_per_cow": 0x00559FC5,  # leather_per_cow_address: 53 6A <n> 6A <n> 6A 05 52 50
        "siege_half_ammo": 0x0053E5DC,  # siege_initial_ammo_addr-9: 74 0E 66 C7 86 76 09 00 00 <u16 ammo>
        "range_split": 0x0054B201,  # range_split_addr1: vanilla 8B 04 85 58 63 5B 00 or E9 -> range_split_asm1
        # Resource production hooks (rebalancer-1.1.9 resource_production_offset_map)
        "res_wood": 0x0054D1E4,  # woodcutter_func: sb@+1, bd@+10
        "res_stone": 0x00550FC1,  # quarry_grunt_func: sb@+1, bd@+3
        "res_iron": 0x00566305,  # ironminer_func: sb@+1, bd@+9
        "res_pitch": 0x00551D74,  # pitchman_func: sb@+1, bd@+10
        "res_meat": 0x0055027E,  # hunter_func: sb@+1, bd@+10
        "res_fruit": 0x0055416E,  # apple_farmer_func: sb@+1, bd@+3
        "res_cheese": 0x0055491A,  # dairy_farmer_func: sb@+1, bd@+10
        "res_hops": 0x005536C1,  # hops_farmer_func: sb@+1, bd@+5
        "res_bread": 0x00555F5A,  # baker_func: vanilla 53..6A 08 or E9..6A <sb> 6A <bd>
        "res_wheat": 0x00552B45,  # wheatfarmer_func: vanilla 53..6A 02 or E9..6A <sb> 6A <bd>
        "res_ale": 0x00556CC9,  # brewer_func: vanilla 55..55 or E9..6A <sb> 6A <bd>
        "res_leather": 0x0055A10E,  # tanner_func: vanilla 53 53 50 or E9..6A <sb> 6A <bd> 50
        "res_armor": 0x0055924F,  # armourer_func: vanilla 55..55 or E9..6A <sb> 6A <bd>
        "res_fletcher": 0x0054DE74,  # fletcher_func: vanilla 55 55 or E9 -> custom_fletcher_code
        "res_poleturner": 0x005577D5,  # poleturner_func: vanilla 55..55 or E9 -> custom_poleturner_code
        "res_blacksmith": 0x00558424,  # blacksmith_func: vanilla 55 55 or E9 -> custom_blacksmith_code
    }
)

# Exact original Vanilla SHC 1.41 HD (3BB0A8C1) x86 byte prefixes at each verified hook site.
EXPECTED_VANILLA_HOOK_PREFIXES: Mapping[str, bytes] = MappingProxyType(
    {
        "tax_gold": bytes.fromhex("8B 44 24 08 83 C0 FF 0F AF 44 24 0C"),
        "tax_neutral": bytes.fromhex("83 F8 03 7D 12"),
        "tax_pop": bytes.fromhex("83 F8 03 7D 0E 85 ED 7F 0A B8 19 00 00 00 E9 86"),
        "food_pop": bytes.fromhex("B9 38 FF FF FF EB 3F"),
        "food_clock": bytes.fromhex("98 3A 00 00 99 F7 F9"),
        "beer_pop": bytes.fromhex("83 F8 19 89 84 3E E4 2F 03 00 7D 04"),
        "beer_coverage": bytes.fromhex("7F 05 33 C0 C2 04 00 8B 89 C0 2E 03 00"),
        "beer_flagons": bytes.fromhex("69 C0 2C 03 00 00 66 81 80 E4 87 F9 00 A0 00"),
        "religion_pop": bytes.fromhex("83 F8 18 7F 04 33 C9 EB 2C"),
        "fear_pop": bytes.fromhex("8B 84 3E 74 2E 03 00 83 F8 01 7C 09 6B C0 19"),
        "fear_prod": bytes.fromhex("C7 01 96 00 00 00 EB 7A 83 F8 FC 7F 08 C7 01 8C"),
        "fear_combat": bytes.fromhex("83 C0 14 0F AF 44 24 04 8D 0C 80"),
        "fear_coverage": bytes.fromhex("C1 F9 04 83 C1 01 2B 46 F8"),
        "fear_resting": bytes.fromhex("01 0F B7 86 56 88 38 01"),
        "iron_double_pickup": bytes.fromhex("33 C9 39 88 6C 86 F9 00 0F 94 C1"),
        "leather_per_cow": bytes.fromhex("53 6A 03 6A 03 6A 05 52 50"),
        "siege_half_ammo": bytes.fromhex("74 0E 66 C7 86 76 09 00 00 14 00"),
        "range_split": bytes.fromhex("8B 04 85 58 63 5B 00 0F AF C0"),
        "res_wood": bytes.fromhex("6A 01 66 89 BE 82 88 38 01 6A 0C"),
        "res_stone": bytes.fromhex("6A 01 6A 08 55"),
        "res_iron": bytes.fromhex("6A 01 8D 80 6C 86 F9 00 6A 01"),
        "res_pitch": bytes.fromhex("6A 01 66 89 AE 82 88 38 01 6A 01"),
        "res_meat": bytes.fromhex("6A 01 66 89 BE 82 88 38 01 6A 06"),
        "res_fruit": bytes.fromhex("6A 01 6A 03 50"),
        "res_cheese": bytes.fromhex("6A 01 66 89 BE 82 88 38 01 6A 03"),
        "res_hops": bytes.fromhex("6A 01 74 04 6A 02 EB 02 6A 01"),
        "res_bread": bytes.fromhex("53 C6 86 7B 88 38 01 FE 6A 08"),
        "res_wheat": bytes.fromhex("53 66 89 BE 82 88 38 01 6A 02"),
        "res_ale": bytes.fromhex("55 C6 86 7B 88 38 01 FE 55"),
        "res_leather": bytes.fromhex("53 53 50 66 89 AE 14 88 38 01"),
        "res_armor": bytes.fromhex("55 C6 86 7B 88 38 01 FE 55 66 C7 86 0E 88 38 01"),
        "res_fletcher": bytes.fromhex("55 55 66 89 9E 14 88 38 01 50"),
        "res_poleturner": bytes.fromhex("55 C6 86 7B 88 38 01 FE 55"),
        "res_blacksmith": bytes.fromhex("55 55 66 89 9E 14 88 38 01 50"),
    }
)

# Byte window (in 32-bit words) read per hook site in the single Tick-0 batched peek
HOOK_SITE_WORDS: Mapping[str, int] = MappingProxyType(
    {
        "tax_gold": 8,
        "tax_neutral": 4,
        "tax_pop": 16,
        "food_pop": 32,
        "food_clock": 4,
        "beer_pop": 20,
        "beer_coverage": 8,
        "beer_flagons": 6,
        "religion_pop": 24,
        "fear_pop": 12,
        "fear_prod": 36,
        "fear_combat": 8,
        "fear_coverage": 6,
        "fear_resting": 2,
        "iron_double_pickup": 4,
        "leather_per_cow": 4,
        "siege_half_ammo": 4,
        "range_split": 4,
        "res_wood": 4,
        "res_stone": 4,
        "res_iron": 4,
        "res_pitch": 4,
        "res_meat": 4,
        "res_fruit": 4,
        "res_cheese": 4,
        "res_hops": 4,
        "res_bread": 4,
        "res_wheat": 4,
        "res_ale": 4,
        "res_leather": 4,
        "res_armor": 4,
        "res_fletcher": 4,
        "res_poleturner": 4,
        "res_blacksmith": 4,
    }
)

# Direct resource production hook layouts: (site_key, resource_id, skirmish_off, delivery_off)
DIRECT_RESOURCE_HOOKS: tuple[tuple[str, int, int, int], ...] = (
    ("res_wood", RT_WOOD, 1, 10),
    ("res_stone", RT_STONE, 1, 3),
    ("res_iron", RT_IRON, 1, 9),
    ("res_pitch", RT_PITCH, 1, 10),
    ("res_meat", RT_MEAT, 1, 10),
    ("res_fruit", RT_APPLE, 1, 3),
    ("res_cheese", RT_CHEESE, 1, 10),
    ("res_hops", RT_HOPS, 1, 5),
)

# Dual-weapon workshop trampoline sites: (site_key, ware_primary, ware_secondary)
DUAL_WEAPON_HOOKS: tuple[tuple[str, int, int], ...] = (
    ("res_fletcher", RT_BOW, RT_CROSSBOW),
    ("res_poleturner", RT_SPEAR, RT_PIKE),
    ("res_blacksmith", RT_MACE, RT_SWORD),
)

# Barracks unit order in TroopDefinedData::BarracksUnitCost[7]
BARRACKS_UNIT_IDS: tuple[int, ...] = (
    UT_E_ARCHER,
    UT_E_XBOW,
    UT_E_SPEAR,
    UT_E_PIKE,
    UT_E_MACE,
    UT_E_SWORD,
    UT_E_KNIGHT,
)
# Arabian mercenary unit order in NonEuroUnitCost (first 7 entries = UT 70..76)
NON_EURO_UNIT_IDS: tuple[int, ...] = (
    UT_A_ARCHER,
    UT_A_SLAVE,
    UT_A_SLINGER,
    UT_A_ASSASSIN,
    UT_A_HARCHER,
    UT_A_SWORDSMAN,
    UT_A_FIRETHROWER,
)

# --- Rebalancer-1.1.9 JSON Name Tables (canonical constants.lua + openshc_facts aliases) ---
REBALANCER_BUILDING_IDS: Mapping[str, int] = MappingProxyType(
    {
        "Hovel": BT_HOVEL,
        "House": BT_HOUSE,
        "Woodcutter hut": BT_WOODCUTTERSHUT,
        "Ox tether": BT_OXTETHER,
        "Iron mine": BT_IRONMINE,
        "Pitch rig": BT_PITCHRIG,
        "Hunters hut": BT_HUNTERSHUT,
        "Hunters post": BT_HUNTERSHUT,
        "Mercenary post": BT_MERCENARYPOST,
        "Barracks": BT_BARRACKS,
        "Stockpile": BT_STOCKPILE,
        "Armory": BT_ARMORY,
        "Armoury": BT_ARMORY,
        "Fletcher": BT_FLETCHER,
        "Blacksmith": BT_BLACKSMITH,
        "Poleturner": BT_POLETURNER,
        "Armourer": BT_ARMOURER,
        "Tanner": BT_TANNER,
        "Bakery": BT_BAKERY,
        "Brewery": BT_BREWERY,
        "Granary": BT_GRANARY,
        "Quarry": BT_QUARRY,
        "Quarrypile": BT_QUARRYSTOCKPILE,
        "Inn": BT_INN,
        "Apothecary": BT_APOTHECARY,
        "Engineers guild": BT_ENGINEERSGUILD,
        "Tunnelers guild": BT_TUNNELERSGUILD,
        "Marketplace": BT_MARKETPLACE,
        "Well": BT_WELL,
        "Oil smelter": BT_OILSMELTER,
        "Wheat farm": BT_WHEATFARM,
        "Hop farm": BT_HOPFARM,
        "Apple farm": BT_APPLEFARM,
        "Dairy farm": BT_DAIRYFARM,
        "Mill": BT_MILL,
        "Stables": BT_STABLES,
        "Chapel": BT_CHAPEL,
        "Church": BT_CHURCH,
        "Cathedral": BT_CATHEDRAL,
        "Keep one": BT_MANORHOUSE,
        "Keep two": BT_STONEKEEP,
        "Keep three": BT_STRONGHOLD,
        "Keep four": BT_KEEPFOUR,
        "Keep five": BT_KEEPFIVE,
        "Large gatehouse": BT_GATEHOUSELARGE,
        "Small gatehouse": BT_GATEHOUSESMALL,
        "Drawbridge": BT_DRAWBRIDGE,
        "Fire ballista": BT_FIREBALLISTA,
        "Gallows": BT_GALLOWS,
        "Stocks": BT_STOCKS,
        "Witch hoist": BT_WITCHHOIST,
        "Maypole": BT_MAYPOLE,
        "Garden": BT_GARDEN,
        "Killing pit": BT_KILLINGPIT,
        "Water pot": BT_WATERPOT,
        "Tower one": BT_TOWER1,
        "Tower two": BT_TOWER2,
        "Tower three": BT_TOWER3,
        "Tower four": BT_TOWER4,
        "Tower five": BT_TOWER5,
        "Lookout tower": BT_TOWER1,
        "Perimeter tower": BT_TOWER2,
        "Defence tower": BT_TOWER3,
        "Square tower": BT_TOWER4,
        "Round tower": BT_TOWER5,
        "Catapult": BT_CATAPULT,
        "Trebuchet": BT_TREBUCHET,
        "Siege tower": BT_SIEGETOWER,
        "Battering ram": BT_BATTERINGRAM,
        "Portable shield": BT_SHIELD,
        "Mangonel": BT_MANGONEL,
        "Tower Ballista": BT_BALLISTA,
        "Cesspit": BT_CESSPIT,
        "Burning stake": BT_BURNINGSTAKE,
        "Gibbet": BT_GIBBET,
        "Dungeon": BT_DUNGEON,
        "Stretching rack": BT_STRETCHINGRACK,
        "Flogging rack": BT_RACKFLOGGING,
        "Chopping block": BT_CHOPPINGBLOCK,
        "Dunking stool": BT_DUNKINGSTOOL,
        "Dog cage": BT_DOGCAGE,
        "Statue": BT_STATUE,
        "Shrine": BT_SHRINE,
        "Dancing bear": BT_DANCINGBEAR,
    }
)

REBALANCER_RESOURCE_IDS: Mapping[str, int] = MappingProxyType(
    {
        "Wood": RT_WOOD,
        "Hop": RT_HOPS,
        "Hops": RT_HOPS,
        "Stone": RT_STONE,
        "Iron": RT_IRON,
        "Pitch": RT_PITCH,
        "Wheat": RT_WHEAT,
        "Bread": RT_BREAD,
        "Cheese": RT_CHEESE,
        "Meat": RT_MEAT,
        "Fruit": RT_APPLE,
        "Apple": RT_APPLE,
        "Beer": RT_ALE,
        "Ale": RT_ALE,
        "Flour": RT_FLOUR,
        "Bow": RT_BOW,
        "Xbow": RT_CROSSBOW,
        "Crossbow": RT_CROSSBOW,
        "Spear": RT_SPEAR,
        "Pike": RT_PIKE,
        "Mace": RT_MACE,
        "Sword": RT_SWORD,
        "Leather": RT_LEATHERARMOR,
        "Leather armor": RT_LEATHERARMOR,
        "Armor": RT_IRONARMOR,
        "Metal armor": RT_IRONARMOR,
    }
)

# Complete rebalancer-1.1.9 constants.lua `unit_names` (all 77 named unit indices 1..77)
REBALANCER_UNIT_IDS: Mapping[str, int] = MappingProxyType(
    {
        "Peasant": UT_PEASANT,
        "Burning man": UT_BURNINGMAN,
        "Woodcutter": UT_WOODCUTTER,
        "Fletcher": UT_FLETCHER,
        "Tunneler": UT_TUNNELER,
        "Hunter": UT_HUNTER,
        "Quarry mason": UT_QUARRYMASON,
        "Quarry grunt": UT_QUARRYWORKER,
        "Quarry ox": UT_QUARRYOX,
        "Pitch worker": UT_PITCHMAN,
        "Wheat farmer": UT_WHEATFARMER,
        "Hops farmer": UT_HOPSFARMER,
        "Apple farmer": UT_APPLEFARMER,
        "Dairy farmer": UT_DAIRYFARMER,
        "Miller": UT_MILLER,
        "Baker": UT_BAKER,
        "Brewer": UT_BREWER,
        "Poleturner": UT_POLETURNER,
        "Blacksmith": UT_SMITH,
        "Armourer": UT_ARMORER,
        "Tanner": UT_TANNER,
        "European archer": UT_E_ARCHER,
        "European crossbowman": UT_E_XBOW,
        "European spearman": UT_E_SPEAR,
        "European pikeman": UT_E_PIKE,
        "European maceman": UT_E_MACE,
        "European swordsman": UT_E_SWORD,
        "European knight": UT_E_KNIGHT,
        "Ladderman": UT_E_LADDER,
        "Engineer": UT_E_ENGINEER,
        "Iron miner1": UT_MINER,
        "Iron miner2": UT_TRANSPORTMINER,
        "Priest": UT_PRIEST,
        "Healer": UT_HEALER,
        "Drunkard": UT_DRUNK,
        "Innkeeper": UT_INNKEEPER,
        "Monk": UT_E_MONK,
        "unknown1": UT_E_ARCHER_DEBUG,
        "Catapult": UT_S_CATAPULT,
        "Trebuchet": UT_S_TREBUCHET,
        "Mangonel": UT_S_MANGONEL,
        "Trader": UT_TRADER,
        "Trader horse": UT_TRADERHORSE,
        "Deer": UT_ANTELOPESHDEER,
        "Lion": UT_LIONSHWOLF,
        "Rabbit": UT_RABBIT,
        "Camel": UT_CAMELSHBEAR,
        "Crow": UT_CROW,
        "Seagull": UT_SEAGULL,
        "Siege tent": UT_S_SIEGETENT,
        "Cow": UT_COW,
        "Hunter dog": UT_HUNTERDOG,
        "Fireman": UT_FIREFIGHTER,
        "Ghost": UT_GHOST,
        "Lord": UT_LORD,
        "Lady": UT_LADY,
        "Jester": UT_JESTER,
        "Siege tower": UT_S_TOWER,
        "Battering ram": UT_S_BATTERINGRAM,
        "Portable shield": UT_S_SHIELD,
        "Tower ballista": UT_S_BALLISTA,
        "Chicken": UT_CHICKEN,
        "Mother": UT_MOTHER,
        "Child": UT_CHILD,
        "Juggler": UT_JUGGLER,
        "Fireeater": UT_FIREEATER,
        "Dog": UT_CAGEDOG,
        "unknown2": UT_BURNING_ANIMAL_BIG,
        "unknown3": UT_BURNING_ANIMAL_SMALL,
        "Arabian archer": UT_A_ARCHER,
        "Arabian slave": UT_A_SLAVE,
        "Arabian slinger": UT_A_SLINGER,
        "Arabian assassin": UT_A_ASSASSIN,
        "Arabian horse archer": UT_A_HARCHER,
        "Arabian swordsman": UT_A_SWORDSMAN,
        "Arabian firethrower": UT_A_FIRETHROWER,
        "Fire ballista": UT_S_FBALLISTA,
    }
)

RANGE_KEY_TO_UNIT_ID: Mapping[str, int] = MappingProxyType(
    {
        "archer_range": UT_E_ARCHER,
        "xbow_range": UT_E_XBOW,
        "arabbow_range": UT_A_ARCHER,
        "horse_archer_range": UT_A_HARCHER,
        "slinger_range": UT_A_SLINGER,
        "firethrower_range": UT_A_FIRETHROWER,
        "catapult_range": UT_S_CATAPULT,
        "treb_range": UT_S_TREBUCHET,
        "fbal_range": UT_S_FBALLISTA,
        "towerbal_range": UT_S_BALLISTA,
        "mangonel_range": UT_S_MANGONEL,
    }
)


def start_resources_address(player_slot: int) -> int:
    """Virtual address of `playerDataArray[player_slot].startResources[25]`."""
    return ADDR_PLAYERS + player_slot * PLAYER_SIZE + OFF_START_RESOURCES


def unit_melee_row_address(attacker_unit_type: int) -> int:
    """Virtual address of `DAT_UnitPropertiesDefinedData::MELEE_DAMAGE[attacker_unit_type][80]`."""
    return ADDR_UNIT_MELEE_DAMAGE + attacker_unit_type * WORDS_UNIT_MELEE_ROW * 4


def capabilities_for_layout(layout_id: str) -> ProbeCapabilities:
    """Return verified RAM probe capabilities for `layout_id`; unknown layouts disable probing."""
    if layout_id in KNOWN_LAYOUTS:
        return ProbeCapabilities()
    return ProbeCapabilities.disabled()


def build_tick0_probe(
    player_slot: int = 1,
    include_hooks: bool = True,
    hook_sites: Mapping[str, int] | None = None,
    layout_id: str = LAYOUT_SHC_141_HD,
) -> list[dict[str, int]]:
    """Build the single batched Tick-0 `peek` command list (<5 ms once per match).

    Returns an empty list on unknown executable layouts so unsupported memory addresses
    are never dereferenced.
    """
    caps = capabilities_for_layout(layout_id)
    if not any(
        (
            caps.building_costs,
            caps.market_prices,
            caps.unit_costs,
            caps.peasant_clock,
            caps.trampoline_hooks,
            caps.start_resources,
            caps.no_rush_table,
        )
    ):
        return []
    commands: list[dict[str, int]] = [
        {"peek": ADDR_BUILDING_COSTS, "worte": WORDS_BUILDING_COSTS},
        {"peek": ADDR_POPULATION_PROVIDED, "worte": WORDS_POPULATION_PROVIDED},
        {"peek": ADDR_EMPLOYEE_COUNT, "worte": WORDS_EMPLOYEE_COUNT},
        {"peek": ADDR_STORAGE_LIMIT, "worte": WORDS_STORAGE_LIMIT},
        {"peek": ADDR_RENDERING_START_GOLD, "worte": WORDS_RENDERING_START_GOLD},
        {"peek": ADDR_RENDERING_BUY_PRICES, "worte": WORDS_RENDERING_BUY_PRICES},
        {"peek": ADDR_RENDERING_SALE_PRICES, "worte": WORDS_RENDERING_SALE_PRICES},
        {"peek": ADDR_RENDERING_NO_RUSH, "worte": WORDS_RENDERING_NO_RUSH},
        {"peek": ADDR_BUY_SELL_PRICES, "worte": WORDS_BUY_SELL_PRICES},
        {"peek": start_resources_address(player_slot), "worte": WORDS_START_RESOURCES},
        {"peek": ADDR_SKIRMISH_NO_RUSH_TICKS, "worte": WORDS_SKIRMISH_NO_RUSH_TICKS},
        {"peek": ADDR_PEASANT_CLOCK_SKIRMISH, "worte": WORDS_PEASANT_CLOCK_SKIRMISH},
        {"peek": ADDR_BARRACKS_UNIT_COST, "worte": WORDS_BARRACKS_UNIT_COST},
        {"peek": ADDR_NON_EURO_UNIT_COST, "worte": WORDS_NON_EURO_UNIT_COST},
        {"peek": ADDR_NON_EURO_RECRUIT_CODE, "worte": WORDS_NON_EURO_RECRUIT_CODE},
        {"peek": ADDR_UNIT_SPEED, "worte": WORDS_UNIT_SPEED},
        {"peek": ADDR_UNIT_HEALTH, "worte": WORDS_UNIT_HEALTH},
        {"peek": ADDR_UNIT_ARROW_DAMAGE, "worte": WORDS_UNIT_ARROW_DAMAGE},
        {"peek": ADDR_UNIT_STONE_DAMAGE, "worte": WORDS_UNIT_STONE_DAMAGE},
        {"peek": ADDR_UNIT_XBOW_DAMAGE, "worte": WORDS_UNIT_XBOW_DAMAGE},
        {"peek": ADDR_PROJECTILE_RANGES, "worte": WORDS_PROJECTILE_RANGES},
        *(
            {"peek": unit_melee_row_address(uid), "worte": WORDS_UNIT_MELEE_ROW}
            for uid in ALL_MELEE_ATTACKER_IDS
        ),
    ]
    if include_hooks and caps.trampoline_hooks:
        sites = DEFAULT_HOOK_SITES if hook_sites is None else hook_sites
        for key, words in HOOK_SITE_WORDS.items():
            if key in sites:
                commands.append({"peek": sites[key], "worte": words})
    return commands


def resolve_trampoline(code: bytes, site_addr: int, offset: int = 0) -> int | None:
    """Decode x86 near relative `0xE8` (call rel32) or `0xE9` (jmp rel32) trampoline target."""
    if offset < 0 or offset + 5 > len(code):
        return None
    op = code[offset]
    if op not in (0xE8, 0xE9):
        return None
    (rel32,) = struct.unpack_from("<i", code, offset + 1)
    return (site_addr + offset + 5 + rel32) & 0xFFFFFFFF


def _read_bytes(ram: Mapping[int, bytes], addr: int, size: int) -> bytes | None:
    """Read `size` bytes starting at `addr` from an address->chunk mapping (exact or spanning)."""
    direct = ram.get(addr)
    if direct is not None and len(direct) >= size:
        return direct[:size]
    for base, chunk in ram.items():
        if base <= addr and addr + size <= base + len(chunk):
            off = addr - base
            return chunk[off : off + size]
    return None


def _find_trampoline_in(code: bytes, site_addr: int, offsets: tuple[int, ...]) -> int | None:
    for off in offsets:
        target = resolve_trampoline(code, site_addr, off)
        if target is not None:
            return target
    return None


def _parse_scaling_code(stub: bytes) -> tuple[tuple[int, ...], tuple[int, ...]] | None:
    """Extract `(thresholds, multipliers)` from rebalancer-1.1.9 `scaling_code` x86 stub.

    Matches `cmp eax, imm8` (`83 F8 xx`) / `cmp eax, imm32` (`3D xx xx xx xx`) paired with
    `imul eax, eax, imm8` (`6B C0 xx`) / `imul eax, eax, imm32` (`69 C0 xx xx xx xx`).
    """
    thresholds: list[int] = []
    multipliers: list[int] = []
    i = 0
    n = len(stub)
    while i < n and (len(thresholds) < 4 or len(multipliers) < 4):
        if i + 3 <= n and stub[i] == 0x83 and stub[i + 1] == 0xF8 and len(thresholds) < 4:
            thresholds.append(struct.unpack_from("<b", stub, i + 2)[0] & 0xFF)
            i += 3
            continue
        if i + 5 <= n and stub[i] == 0x3D and len(thresholds) < 4:
            thresholds.append(struct.unpack_from("<i", stub, i + 1)[0])
            i += 5
            continue
        if i + 3 <= n and stub[i] == 0x6B and stub[i + 1] == 0xC0 and len(multipliers) < 4:
            multipliers.append(struct.unpack_from("<b", stub, i + 2)[0])
            i += 3
            continue
        if i + 6 <= n and stub[i] == 0x69 and stub[i + 1] == 0xC0 and len(multipliers) < 4:
            multipliers.append(struct.unpack_from("<i", stub, i + 2)[0])
            i += 6
            continue
        i += 1
    if len(thresholds) == 4 and len(multipliers) == 4:
        return tuple(thresholds), tuple(multipliers)
    return None


def _find_imm32_after(code: bytes, prefix: bytes) -> int | None:
    idx = code.find(prefix)
    if idx < 0 or idx + len(prefix) + 4 > len(code):
        return None
    return struct.unpack_from("<I", code, idx + len(prefix))[0]


def build_followup_probe(
    ram: Mapping[int, bytes],
    hook_sites: Mapping[str, int] | None = None,
) -> list[dict[str, int]]:
    """Inspect pass-1 peek bytes for `0xE8`/`0xE9` trampolines & data pointers needing follow-up."""
    sites = DEFAULT_HOOK_SITES if hook_sites is None else hook_sites
    needed: dict[int, int] = {}

    def want(addr: int | None, words: int) -> None:
        if addr is None or addr <= 0:
            return
        if _read_bytes(ram, addr, words * 4) is None:
            needed[addr] = max(needed.get(addr, 0), words)

    # 1. Tax gold trampoline: E8 -> custom_tax_addr -> 66 8B 04 45 <u32 tax_table_addr>
    tax_addr = sites.get("tax_gold")
    if tax_addr is not None:
        code = _read_bytes(ram, tax_addr, 16)
        if code is not None:
            target = resolve_trampoline(code, tax_addr, 0)
            if target is not None:
                want(target, 8)
                stub = _read_bytes(ram, target, 18)
                if stub is not None:
                    tbl = _find_imm32_after(stub, b"\x66\x8b\x04\x45")
                    want(tbl, 6)  # 12 * uint16 = 24 bytes = 6 words

    # 2. Tax popularity table pointer: 8B 80 <u32 pop_table_addr>
    tax_pop_addr = sites.get("tax_pop")
    if tax_pop_addr is not None:
        code = _read_bytes(ram, tax_pop_addr, 32)
        if code is not None:
            tbl = _find_imm32_after(code, b"\x8b\x80")
            want(tbl, 12)  # 12 * int32

    # 3. Beer & Religion scaling_code trampolines (0xE9 at offset 0, 1, or 3)
    for key in ("beer_pop", "religion_pop"):
        s_addr = sites.get(key)
        if s_addr is not None:
            code = _read_bytes(ram, s_addr, 16)
            if code is not None:
                target = _find_trampoline_in(code, s_addr, (0, 1, 3))
                want(target, 48)

    # 4. Fear popularity trampoline (ff_addr_1 + 6 has 0xE9 -> 8B 04 85 <u32 table + 20>)
    ff_addr = sites.get("fear_pop")
    if ff_addr is not None:
        code = _read_bytes(ram, ff_addr, 16)
        if code is not None:
            target = _find_trampoline_in(code, ff_addr, (0, 6, 7))
            if target is not None:
                want(target, 8)
                stub = _read_bytes(ram, target, 16)
                if stub is not None:
                    mid = _find_imm32_after(stub, b"\x8b\x04\x85")
                    if mid is not None and mid >= 20:
                        want(mid - 20, 11)  # 11 * int32

    # 5. Fear combat bonus trampoline (31 C9 E9 -> 8A 88 <u32 table + 5>)
    fc_addr = sites.get("fear_combat")
    if fc_addr is not None:
        code = _read_bytes(ram, fc_addr, 16)
        if code is not None:
            target = _find_trampoline_in(code, fc_addr, (0, 2))
            if target is not None:
                want(target, 8)
                stub = _read_bytes(ram, target, 16)
                if stub is not None:
                    mid = _find_imm32_after(stub, b"\x8a\x88")
                    if mid is not None and mid >= 5:
                        want(mid - 5, 4)  # 11 bytes (4 words)

    # 6. Fear coverage trampoline (0xE9 -> 85 C9 74 01 49 C1 F9 <shift> 41)
    cov_addr = sites.get("fear_coverage")
    if cov_addr is not None:
        code = _read_bytes(ram, cov_addr, 12)
        if code is not None:
            target = resolve_trampoline(code, cov_addr, 0)
            want(target, 6)

    # 7. Dual-weapon workshop delivery trampolines (0xE9 -> custom_*_code)
    for key, _w1, _w2 in DUAL_WEAPON_HOOKS:
        w_addr = sites.get(key)
        if w_addr is not None:
            code = _read_bytes(ram, w_addr, 12)
            if code is not None:
                target = resolve_trampoline(code, w_addr, 0)
                want(target, 24)

    # 8. Bow-unit range split trampoline (range_split_addr1 @ 0x0054B201: E9 -> range_split_asm1)
    rs_addr = sites.get("range_split")
    if rs_addr is not None:
        code = _read_bytes(ram, rs_addr, 12)
        if code is not None:
            target = resolve_trampoline(code, rs_addr, 0)
            want(target, 24)

    return [{"peek": addr, "worte": words} for addr, words in sorted(needed.items())]


def decode_ram_snapshot(
    ram: Mapping[int, bytes],
    player_slot: int = 1,
    base: LiveRuleset = VANILLA,
    hook_sites: Mapping[str, int] | None = None,
    name: str = "probed",
    layout_id: str = LAYOUT_SHC_141_HD,
) -> LiveRuleset:
    """Decode a probed RAM snapshot (static tables + rebalancer trampolines) into a `LiveRuleset`.

    Unknown executable layouts return `base` safely with all probe capabilities disabled.
    Every table and hook decode reports exact success/failure in `capabilities` so empty or
    failed reads never claim verified capabilities.
    """
    if layout_id not in KNOWN_LAYOUTS:
        return replace(
            base, name=name, layout_id=layout_id, capabilities=ProbeCapabilities.disabled()
        )
    sites = DEFAULT_HOOK_SITES if hook_sites is None else hook_sites

    # --- 1. Building costs [110 x 5 int32] ---
    b_costs = dict(base.building_costs)
    raw = _read_bytes(ram, ADDR_BUILDING_COSTS, WORDS_BUILDING_COSTS * 4)
    got_building_costs = raw is not None
    if raw is not None:
        vals = struct.unpack_from(f"<{WORDS_BUILDING_COSTS}i", raw)
        for bid in range(1, 110):
            o = bid * 5
            cost = (vals[o], vals[o + 1], vals[o + 2], vals[o + 3], vals[o + 4])
            if bid in b_costs or any(cost):
                b_costs[bid] = cost

    # --- 2. Building housing [110 int32] ---
    b_housing = dict(base.building_housing)
    raw = _read_bytes(ram, ADDR_POPULATION_PROVIDED, WORDS_POPULATION_PROVIDED * 4)
    if raw is not None:
        vals = struct.unpack_from(f"<{WORDS_POPULATION_PROVIDED}i", raw)
        for bid in range(1, 110):
            if vals[bid] > 0:
                b_housing[bid] = vals[bid]
            elif bid in b_housing and vals[bid] == 0:
                b_housing[bid] = 0

    # --- 3. Building employees [110 int32] ---
    b_emp = dict(base.building_employees)
    raw = _read_bytes(ram, ADDR_EMPLOYEE_COUNT, WORDS_EMPLOYEE_COUNT * 4)
    if raw is not None:
        vals = struct.unpack_from(f"<{WORDS_EMPLOYEE_COUNT}i", raw)
        for bid in range(1, 110):
            if vals[bid] > 0 or bid in b_emp:
                b_emp[bid] = vals[bid]

    # --- 4. Storage limits [26 int32] ---
    storage = dict(base.storage_limits)
    raw = _read_bytes(ram, ADDR_STORAGE_LIMIT, WORDS_STORAGE_LIMIT * 4)
    if raw is not None:
        vals = struct.unpack_from(f"<{WORDS_STORAGE_LIMIT}i", raw)
        for rid in range(1, 25):
            if vals[rid] > 0:
                storage[rid] = vals[rid]

    # --- 5. Market buy/sell prices: RenderingDefinedData (26 buy, 25 sell) + mapAndTime (25 pairs) ---
    r_buy = dict(base.resource_buy)
    r_sell = dict(base.resource_sell)
    raw_rbuy = _read_bytes(ram, ADDR_RENDERING_BUY_PRICES, WORDS_RENDERING_BUY_PRICES * 4)
    if raw_rbuy is not None:
        vals = struct.unpack_from(f"<{WORDS_RENDERING_BUY_PRICES}i", raw_rbuy)
        for rid in range(1, min(25, len(vals))):
            if rid in TRADEABLE_MARKET_RESOURCE_IDS and vals[rid] > 0:
                r_buy[rid] = vals[rid]
    raw_rsell = _read_bytes(ram, ADDR_RENDERING_SALE_PRICES, WORDS_RENDERING_SALE_PRICES * 4)
    if raw_rsell is not None:
        vals = struct.unpack_from(f"<{WORDS_RENDERING_SALE_PRICES}i", raw_rsell)
        for rid in range(1, min(25, len(vals))):
            if rid in TRADEABLE_MARKET_RESOURCE_IDS and vals[rid] > 0:
                r_sell[rid] = vals[rid]
    raw_bs = _read_bytes(ram, ADDR_BUY_SELL_PRICES, WORDS_BUY_SELL_PRICES * 4)
    if raw_bs is not None:
        vals = struct.unpack_from(f"<{WORDS_BUY_SELL_PRICES}i", raw_bs)
        for rid in range(1, 25):
            if rid not in TRADEABLE_MARKET_RESOURCE_IDS:
                continue
            bp, sp = vals[rid * 2], vals[rid * 2 + 1]
            if bp > 0:
                r_buy[rid] = bp
            if sp > 0:
                r_sell[rid] = sp
    got_market_prices = raw_bs is not None or (raw_rbuy is not None and raw_rsell is not None)

    # --- 5b. RenderingDefinedData StartGoldPerFairnessLevel[3][5][2] & NoRushTicks[5] ---
    start_gold_table = base.start_gold_table
    raw = _read_bytes(ram, ADDR_RENDERING_START_GOLD, WORDS_RENDERING_START_GOLD * 4)
    if raw is not None:
        vals = struct.unpack_from(f"<{WORDS_RENDERING_START_GOLD}i", raw)
        start_gold_table = tuple(
            tuple((vals[(i * 5 + j) * 2], vals[(i * 5 + j) * 2 + 1]) for j in range(5))
            for i in range(3)
        )
    no_rush_table = base.no_rush_ticks_table
    raw_nrt = _read_bytes(ram, ADDR_RENDERING_NO_RUSH, WORDS_RENDERING_NO_RUSH * 4)
    got_no_rush_table = raw_nrt is not None
    if raw_nrt is not None:
        no_rush_table = struct.unpack_from(f"<{WORDS_RENDERING_NO_RUSH}i", raw_nrt)

    # --- 6. Start resources & skirmish no-rush ticks ---
    start_res = dict(base.start_resources)
    raw_sr = _read_bytes(ram, start_resources_address(player_slot), WORDS_START_RESOURCES * 4)
    got_start_resources = raw_sr is not None
    if raw_sr is not None:
        vals = struct.unpack_from(f"<{WORDS_START_RESOURCES}i", raw_sr)
        start_res = {rid: vals[rid] for rid in range(1, 25) if vals[rid] != 0}

    no_rush = base.skirmish_no_rush_ticks
    raw = _read_bytes(ram, ADDR_SKIRMISH_NO_RUSH_TICKS, 4)
    if raw is not None:
        (no_rush,) = struct.unpack_from("<i", raw)

    # --- 7. Peasant spawn clock skirmish [21 int32] ---
    pgr = base.peasant_clock_skirmish
    raw_pgr = _read_bytes(ram, ADDR_PEASANT_CLOCK_SKIRMISH, WORDS_PEASANT_CLOCK_SKIRMISH * 4)
    got_peasant_clock = raw_pgr is not None
    if raw_pgr is not None:
        pgr = struct.unpack_from(f"<{WORDS_PEASANT_CLOCK_SKIRMISH}i", raw_pgr)

    # --- 8. Unit recruitment gold costs (Barracks[7] + NonEuro[11]) ---
    u_gold = dict(base.unit_gold_cost)
    raw_eu = _read_bytes(ram, ADDR_BARRACKS_UNIT_COST, WORDS_BARRACKS_UNIT_COST * 4)
    if raw_eu is not None:
        vals = struct.unpack_from(f"<{WORDS_BARRACKS_UNIT_COST}I", raw_eu)
        for uid, cost in zip(BARRACKS_UNIT_IDS, vals, strict=True):
            if cost > 0:
                u_gold[uid] = int(cost)
    raw_ar = _read_bytes(ram, ADDR_NON_EURO_UNIT_COST, WORDS_NON_EURO_UNIT_COST * 4)
    if raw_ar is not None:
        vals = struct.unpack_from(f"<{WORDS_NON_EURO_UNIT_COST}i", raw_ar)
        for uid, cost in zip(NON_EURO_UNIT_IDS, vals[: len(NON_EURO_UNIT_IDS)], strict=True):
            if cost > 0:
                u_gold[uid] = int(cost)
    # Rebalancer-1.1.9 patches Engineer, Ladderman, Tunneler, and Monk gold costs directly into
    # UnitsState::nonEuroRecruit (0x0052EC10) instead of NonEuroUnitCost[11].
    raw_ne_code = _read_bytes(ram, ADDR_NON_EURO_RECRUIT_CODE, WORDS_NON_EURO_RECRUIT_CODE * 4)
    if raw_ne_code is not None and raw_ne_code[:6] == b"\x8b\x44\x24\x04\x83\xf8":
        if (
            raw_ne_code[6] == 0x46
            and raw_ne_code[41] == 0xBD
            and raw_ne_code[53] == 0xBD
            and raw_ne_code[65] == 0xBD
            and raw_ne_code[77] == 0xBD
        ):
            for uid, off in (
                (UT_E_ENGINEER, 42),
                (UT_E_LADDER, 54),
                (UT_TUNNELER, 66),
                (UT_E_MONK, 78),
            ):
                (cost,) = struct.unpack_from("<I", raw_ne_code, off)
                if 1 <= cost <= 10000:
                    u_gold[uid] = int(cost)
        elif raw_ne_code[6] == 0x1E:
            pass  # Unpatched Vanilla 1.41: preserve exact Vanilla defaults
    got_unit_costs = raw_eu is not None and raw_ar is not None

    # --- 8b. Unit combat tables from DAT_UnitPropertiesDefinedData (0x00B4DF4C) ---
    u_hp = dict(base.unit_health)
    raw_hp = _read_bytes(ram, ADDR_UNIT_HEALTH, WORDS_UNIT_HEALTH * 4)
    if raw_hp is not None:
        vals = struct.unpack_from(f"<{WORDS_UNIT_HEALTH}i", raw_hp)
        for uid in COMBAT_UNIT_IDS:
            val = vals[uid]
            if val > 0:
                if val != _VANILLA_UNIT_HEALTH[uid]:
                    u_hp[uid] = val
                else:
                    u_hp.pop(uid, None)

    u_arr = dict(base.unit_arrow_damage)
    raw_arr = _read_bytes(ram, ADDR_UNIT_ARROW_DAMAGE, WORDS_UNIT_ARROW_DAMAGE * 4)
    if raw_arr is not None:
        vals = struct.unpack_from(f"<{WORDS_UNIT_ARROW_DAMAGE}i", raw_arr)
        for uid in COMBAT_UNIT_IDS:
            val = vals[uid]
            if 0 <= val <= 1_000_000:
                if val != _VANILLA_UNIT_ARROW_DAMAGE[uid]:
                    u_arr[uid] = val
                else:
                    u_arr.pop(uid, None)

    u_stone = dict(base.unit_stone_damage)
    raw_stn = _read_bytes(ram, ADDR_UNIT_STONE_DAMAGE, WORDS_UNIT_STONE_DAMAGE * 4)
    if raw_stn is not None:
        vals = struct.unpack_from(f"<{WORDS_UNIT_STONE_DAMAGE}i", raw_stn)
        for uid in COMBAT_UNIT_IDS:
            val = vals[uid]
            if 0 <= val <= 1_000_000:
                if val != _VANILLA_UNIT_STONE_DAMAGE[uid]:
                    u_stone[uid] = val
                else:
                    u_stone.pop(uid, None)

    u_xbow = dict(base.unit_xbow_damage)
    raw_xbow = _read_bytes(ram, ADDR_UNIT_XBOW_DAMAGE, WORDS_UNIT_XBOW_DAMAGE * 4)
    if raw_xbow is not None:
        vals = struct.unpack_from(f"<{WORDS_UNIT_XBOW_DAMAGE}i", raw_xbow)
        for uid in COMBAT_UNIT_IDS:
            val = vals[uid]
            if 0 <= val <= 1_000_000:
                if val != _VANILLA_UNIT_XBOW_DAMAGE[uid]:
                    u_xbow[uid] = val
                else:
                    u_xbow.pop(uid, None)

    u_speed = dict(base.unit_speed_level)
    raw_spd = _read_bytes(ram, ADDR_UNIT_SPEED, WORDS_UNIT_SPEED * 4)
    if raw_spd is not None:
        vals = struct.unpack_from(f"<{WORDS_UNIT_SPEED}i", raw_spd)
        for uid in COMBAT_UNIT_IDS:
            val = vals[uid]
            if 0 <= val <= 100:
                if val != _VANILLA_UNIT_SPEED[uid]:
                    u_speed[uid] = val
                else:
                    u_speed.pop(uid, None)

    u_melee = dict(base.unit_base_melee)
    u_melee_vs: dict[int, dict[int, int]] = {k: dict(v) for k, v in base.unit_melee_vs.items()}
    m_rows = [list(row) for row in effective_melee_matrix(base)]
    melee_rows_probed = 0
    for att in ALL_MELEE_ATTACKER_IDS:
        raw_row = _read_bytes(ram, unit_melee_row_address(att), WORDS_UNIT_MELEE_ROW * 4)
        if raw_row is None:
            continue
        melee_rows_probed += 1
        row_vals = struct.unpack_from(f"<{WORDS_UNIT_MELEE_ROW}i", raw_row)
        m_rows[att] = list(row_vals)
        van_row = VANILLA_MELEE_MATRIX[att]
        if row_vals == van_row:
            u_melee.pop(att, None)
            u_melee_vs.pop(att, None)
            continue
        van_base = _modal_melee_value(van_row)
        counts = collections.Counter(row_vals[vic] for vic in REBALANCER_MELEE_DEFENDER_INDICES)
        mode_val = max(
            counts.keys(),
            key=lambda v: (counts[v], v == row_vals[UT_E_ARCHER], -v),
        )
        if mode_val != van_base:
            u_melee[att] = mode_val
            vs_row = {
                vic: row_vals[vic] for vic in range(MELEE_MATRIX_DIM) if row_vals[vic] != mode_val
            }
        else:
            u_melee.pop(att, None)
            vs_row = {
                vic: row_vals[vic]
                for vic in range(MELEE_MATRIX_DIM)
                if row_vals[vic] != van_row[vic]
            }
        if vs_row:
            u_melee_vs[att] = vs_row
        else:
            u_melee_vs.pop(att, None)
    frozen_melee_matrix = tuple(tuple(r) for r in m_rows)
    unit_melee_matrix = None if frozen_melee_matrix == VANILLA_MELEE_MATRIX else frozen_melee_matrix

    # --- 9. Trampoline-aware Rebalancer Hooks & Resource Delivery Sites ---
    failed_core: list[str] = []
    tax, tax_failed = _decode_tax_hooks(ram, sites, base.tax)
    failed_core.extend(tax_failed)
    food, food_failed = _decode_food_hooks(ram, sites, base.food)
    failed_core.extend(food_failed)
    ale, beer_failed = _decode_beer_hooks(ram, sites, base.ale)
    failed_core.extend(beer_failed)
    religion, rel_failed = _decode_religion_hooks(ram, sites, base.religion)
    failed_core.extend(rel_failed)
    fear, fear_failed = _decode_fear_hooks(ram, sites, base.fear)
    failed_core.extend(fear_failed)
    iron_double, iron_ok = _decode_iron_double_pickup(ram, sites, base.iron_double_pickup)
    if not iron_ok:
        failed_core.append("iron_double_pickup")
    siege_half, siege_half_ok = _decode_siege_half_ammo(ram, sites, base.siege_half_ammo)
    if not siege_half_ok:
        failed_core.append("siege_half_ammo")
    u_range, got_unit_ranges, range_failed = _decode_unit_ranges(ram, sites, base.unit_range)
    failed_core.extend(range_failed)

    r_deliv, r_bonus, leather_per_cow, failed_res = _decode_resource_delivery_hooks(
        ram, sites, base.resource_delivery, base.resource_skirmish_bonus, base.leather_per_cow
    )

    caps = ProbeCapabilities(
        building_costs=got_building_costs,
        market_prices=got_market_prices,
        unit_costs=got_unit_costs,
        peasant_clock=got_peasant_clock,
        trampoline_hooks=len(failed_core) == 0,
        start_resources=got_start_resources,
        no_rush_table=got_no_rush_table,
        resource_delivery=len(failed_res) == 0,
        unit_ranges=got_unit_ranges,
        failed_hooks=tuple(failed_core + failed_res),
    )

    field_prov = dict(base.field_provenance)
    if got_unit_ranges:
        field_prov["unit_range"] = "live_ram"
    elif "unit_range" not in field_prov:
        field_prov["unit_range"] = "openshc_141_base"

    field_prov["melee_rows_probed"] = f"{melee_rows_probed}/{MELEE_MATRIX_DIM}"
    if melee_rows_probed == MELEE_MATRIX_DIM:
        field_prov["melee_matrix"] = "live_ram_full_80x80"
        field_prov["melee_matrix_complete"] = "true"
    elif melee_rows_probed > 0:
        field_prov["melee_matrix"] = "live_ram_partial"
        field_prov["melee_matrix_complete"] = "false"
    else:
        field_prov["melee_matrix"] = "missing_ram_fallback"
        field_prov["melee_matrix_complete"] = "false"

    return replace(
        base,
        name=name,
        tax=tax,
        food=food,
        fear=fear,
        ale=ale,
        religion=religion,
        peasant_clock_skirmish=pgr,
        building_costs=MappingProxyType(b_costs),
        building_housing=MappingProxyType(b_housing),
        building_employees=MappingProxyType(b_emp),
        storage_limits=MappingProxyType(storage),
        resource_buy=MappingProxyType(r_buy),
        resource_sell=MappingProxyType(r_sell),
        resource_delivery=MappingProxyType(r_deliv),
        resource_skirmish_bonus=MappingProxyType(r_bonus),
        unit_gold_cost=MappingProxyType(u_gold),
        unit_health=MappingProxyType(u_hp),
        unit_arrow_damage=MappingProxyType(u_arr),
        unit_xbow_damage=MappingProxyType(u_xbow),
        unit_stone_damage=MappingProxyType(u_stone),
        unit_speed_level=MappingProxyType(u_speed),
        unit_range=MappingProxyType(u_range),
        unit_base_melee=MappingProxyType(u_melee),
        unit_melee_vs=MappingProxyType({k: MappingProxyType(v) for k, v in u_melee_vs.items()}),
        unit_melee_matrix=unit_melee_matrix,
        iron_double_pickup=iron_double,
        leather_per_cow=leather_per_cow,
        siege_half_ammo=siege_half,
        start_gold_table=start_gold_table,
        no_rush_ticks_table=no_rush_table,
        start_resources=MappingProxyType(start_res),
        skirmish_no_rush_ticks=no_rush,
        layout_id=layout_id,
        capabilities=caps,
        field_provenance=MappingProxyType(field_prov),
    )


def _decode_tax_hooks(
    ram: Mapping[int, bytes], sites: Mapping[str, int], base: TaxRule
) -> tuple[TaxRule, list[str]]:
    neutral = base.neutral_level
    gold_x100 = base.gold_x100
    pop_weekly = base.pop_weekly
    failed: list[str] = []

    # Neutral level immediate at neutral_level_addr_1 (0x0045BF7D): 83 F8 <neutral>
    n_addr = sites.get("tax_neutral")
    n_ok = False
    if n_addr is not None:
        code = _read_bytes(ram, n_addr, 8)
        if code is not None and len(code) >= 3 and code[0] == 0x83 and code[1] == 0xF8:
            cand = code[2]
            if 0 <= cand <= 11:
                neutral = cand
                n_ok = True
    if not n_ok:
        failed.append("tax_neutral")

    # Gold tax trampoline at tax_addr (0x00459080):
    # Vanilla: 8B 44 24 08 (mov eax, [esp+8])
    # Rebalancer: E8 <rel32> -> custom_tax_addr -> 66 8B 04 45 <u32 tax_table_addr>
    t_addr = sites.get("tax_gold")
    t_ok = False
    if t_addr is not None:
        code = _read_bytes(ram, t_addr, 16)
        if code is not None:
            target = resolve_trampoline(code, t_addr, 0)
            if target is not None:
                stub = _read_bytes(ram, target, 18)
                if stub is not None:
                    tbl_addr = _find_imm32_after(stub, b"\x66\x8b\x04\x45")
                    if tbl_addr is not None:
                        tbl_raw = _read_bytes(ram, tbl_addr, 24)
                        if tbl_raw is not None:
                            raw_vals = struct.unpack_from("<12H", tbl_raw)
                            if 0 in raw_vals:
                                neutral = raw_vals.index(0)
                            gold_x100 = tuple(
                                -abs(v) if idx < neutral else abs(v)
                                for idx, v in enumerate(raw_vals)
                            )
                            t_ok = True
            elif code[:4] == b"\x8b\x44\x24\x08":
                t_ok = True
    if not t_ok:
        failed.append("tax_gold")

    # Tax popularity table at actual_effect_addr (0x0045BA2B):
    # Vanilla: 83 F8 03 7D 0E ...
    # Rebalancer: 83 F8 <neutral> 7D 06 ... 8B 80 <u32 pop_table_addr>
    p_addr = sites.get("tax_pop")
    p_ok = False
    if p_addr is not None:
        code = _read_bytes(ram, p_addr, 32)
        if code is not None and len(code) >= 5 and code[0] == 0x83 and code[1] == 0xF8:
            if code[2] <= 11:
                neutral = code[2]
            tbl_addr = _find_imm32_after(code, b"\x8b\x80")
            if tbl_addr is not None:
                tbl_raw = _read_bytes(ram, tbl_addr, 48)
                if tbl_raw is not None:
                    pop_weekly = struct.unpack_from("<12i", tbl_raw)
                    p_ok = True
            elif code[3] == 0x7D and code[4] == 0x0E:
                p_ok = True
    if not p_ok:
        failed.append("tax_pop")

    return TaxRule(neutral_level=neutral, pop_weekly=pop_weekly, gold_x100=gold_x100), failed


def _decode_food_hooks(
    ram: Mapping[int, bytes], sites: Mapping[str, int], base: FoodRule
) -> tuple[FoodRule, list[str]]:
    ration_pop = base.ration_pop
    variety_pop = base.variety_pop
    food_clock = base.food_clock
    failed: list[str] = []

    f_addr = sites.get("food_pop")
    f_ok = False
    if f_addr is not None:
        code = _read_bytes(ram, f_addr, 112)
        if code is not None and code[0] == 0xB9:
            # Matches verified rebalancer-1.1.9 food_addr_3 (0x0045B935) layout:
            # +1: r0 (int32), +32: r1-1 (int8), +50: r4 (int32), +60: r3 (int32)
            # +84: v2 (int8), +94: v3 (int8), +104: v4 (int8)
            (r0,) = struct.unpack_from("<i", code, 1)
            (r1_m1,) = struct.unpack_from("<b", code, 32)
            (r4,) = struct.unpack_from("<i", code, 50)
            (r3,) = struct.unpack_from("<i", code, 60)
            v2, v3, v4 = (
                struct.unpack_from("<b", code, 84)[0],
                struct.unpack_from("<b", code, 94)[0],
                struct.unpack_from("<b", code, 104)[0],
            )
            r_ok = -500 <= r0 <= 0 and -500 <= r1_m1 + 1 <= 0 and 0 <= r3 <= 500 and 0 <= r4 <= 500
            v_ok = 0 <= v2 <= v3 <= v4 <= 250 and v4 > 0
            if r_ok and v_ok:
                ration_pop = (r0, r1_m1 + 1, 0, r3, r4)
                variety_pop = (v2, v3, v4)
                f_ok = True
    if not f_ok:
        failed.append("food_pop")

    c_addr = sites.get("food_clock")
    c_ok = False
    if c_addr is not None:
        raw = _read_bytes(ram, c_addr, 4)
        if raw is not None:
            (val,) = struct.unpack_from("<i", raw)
            if 1000 <= val <= 100000:
                food_clock = val
                c_ok = True
    if not c_ok:
        failed.append("food_clock")

    return (
        replace(base, ration_pop=ration_pop, variety_pop=variety_pop, food_clock=food_clock),
        failed,
    )


def _decode_beer_hooks(
    ram: Mapping[int, bytes], sites: Mapping[str, int], base: AleRule
) -> tuple[AleRule, list[str]]:
    thresholds = base.thresholds
    bonuses = base.bonuses
    multipliers = base.multipliers
    coverage = base.coverage_per_inn
    flagons = base.flagons_per_barrel
    failed: list[str] = []

    b_addr = sites.get("beer_pop")
    b_ok = False
    if b_addr is not None:
        code = _read_bytes(ram, b_addr, 64)
        if code is not None:
            target = _find_trampoline_in(code, b_addr, (0, 1, 3))
            if target is not None:
                stub = _read_bytes(ram, target, 192)
                if stub is not None:
                    parsed = _parse_scaling_code(stub)
                    if parsed is not None:
                        thresholds, multipliers = parsed
                        b_ok = True
            elif code[0] == 0x83 and code[1] == 0xF8:
                # Direct vanilla / patched thresholds at beer_addr_3 (0x0045BBC6):
                # thresholds @ +2, +18, +30, +44; bonuses @ +22 (u8), +34 (u8), +53 (i8 diff), +56 (u8)
                t1, t2, t3, t4 = code[2], code[18], code[30], code[44]
                if 0 < t1 <= t2 <= t3 <= t4 <= 100:
                    thresholds = (t1, t2, t3, t4)
                    multipliers = None
                    b1, b2, b4 = code[22], code[34], code[56]
                    b3 = b4 + struct.unpack_from("<b", code, 53)[0]
                    if 0 <= b1 <= b2 <= b3 <= b4 <= 255 and b4 > 0:
                        bonuses = (b1, b2, b3, b4)
                    b_ok = True
    if not b_ok:
        failed.append("beer_pop")

    cov_addr = sites.get("beer_coverage")
    cov_ok = False
    if cov_addr is not None:
        code = _read_bytes(ram, cov_addr, 24)
        if code is not None and code[17] == 0x69 and code[18] == 0xC0:
            (val,) = struct.unpack_from("<i", code, 19)
            if 500 <= val <= 20000:
                coverage = val
                cov_ok = True
    if not cov_ok:
        failed.append("beer_coverage")

    flg_addr = sites.get("beer_flagons")
    flg_ok = False
    if flg_addr is not None:
        code = _read_bytes(ram, flg_addr, 16)
        if code is not None and code[6] == 0x66 and code[7] == 0x81:
            (val,) = struct.unpack_from("<H", code, 13)
            if 10 <= val <= 2000:
                flagons = val
                flg_ok = True
    if not flg_ok:
        failed.append("beer_flagons")

    return (
        replace(
            base,
            thresholds=thresholds,
            bonuses=bonuses,
            multipliers=multipliers,
            coverage_per_inn=coverage,
            flagons_per_barrel=flagons,
        ),
        failed,
    )


def _decode_religion_hooks(
    ram: Mapping[int, bytes], sites: Mapping[str, int], base: ReligionRule
) -> tuple[ReligionRule, list[str]]:
    thresholds = base.thresholds
    bonuses = base.bonuses
    multipliers = base.multipliers
    church_b = base.church_bonus
    cath_b = base.cathedral_bonus
    failed: list[str] = []

    r_addr = sites.get("religion_pop")
    r_ok = False
    if r_addr is not None:
        code = _read_bytes(ram, r_addr, 84)
        if code is not None:
            target = _find_trampoline_in(code, r_addr, (0, 1))
            if target is not None:
                stub = _read_bytes(ram, target, 192)
                if stub is not None:
                    parsed = _parse_scaling_code(stub)
                    if parsed is not None:
                        thresholds, multipliers = parsed
                        r_ok = True
            elif code[0] == 0x83 and code[1] == 0xF8:
                # Direct religion_addr_1 (0x0045BB30) thresholds (vanilla 24,49,74,94 -> +1)
                t1, t2, t3, t4 = code[2] + 1, code[11] + 1, code[23] + 1, code[37] + 1
                if 0 < t1 <= t2 <= t3 <= t4 <= 101:
                    thresholds = (t1, t2, t3, t4)
                    multipliers = None
                    b1 = struct.unpack_from("<i", code, 15)[0]
                    b2 = struct.unpack_from("<i", code, 27)[0]
                    b4 = struct.unpack_from("<i", code, 49)[0]
                    b3 = b4 + struct.unpack_from("<b", code, 46)[0]
                    if 0 <= b1 <= b2 <= b3 <= b4 <= 500 and b4 > 0:
                        bonuses = (b1, b2, b3, b4)
                    r_ok = True
            if r_ok and len(code) >= 77:
                # Church & cathedral bonus bytes at +64 and +76 in religion_addr_1 (0x0045BB30)
                cb = struct.unpack_from("<b", code, 64)[0]
                cab = struct.unpack_from("<b", code, 76)[0]
                if 0 < cb <= 125:
                    church_b = cb
                if 0 < cab <= 125:
                    cath_b = cab
    if not r_ok:
        failed.append("religion_pop")

    return (
        replace(
            base,
            thresholds=thresholds,
            bonuses=bonuses,
            multipliers=multipliers,
            church_bonus=church_b,
            cathedral_bonus=cath_b,
        ),
        failed,
    )


def _decode_fear_hooks(
    ram: Mapping[int, bytes], sites: Mapping[str, int], base: FearRule
) -> tuple[FearRule, list[str]]:
    pop_weekly = base.pop_weekly
    productivity = base.productivity
    combat_pct = base.combat_pct
    cov_shift = base.coverage_shift
    cov_minus_one = base.coverage_minus_one
    resting = base.resting_factor
    failed: list[str] = []

    # 1. Fear popularity table at ff_addr_3 (0x0045BC1D)
    ff_addr = sites.get("fear_pop")
    ff_ok = False
    if ff_addr is not None:
        code = _read_bytes(ram, ff_addr, 32)
        if code is not None:
            target = _find_trampoline_in(code, ff_addr, (0, 6, 7))
            if target is not None:
                stub = _read_bytes(ram, target, 16)
                if stub is not None:
                    mid = _find_imm32_after(stub, b"\x8b\x04\x85")
                    if mid is not None and mid >= 20:
                        tbl = _read_bytes(ram, mid - 20, 44)
                        if tbl is not None:
                            pop_weekly = struct.unpack_from("<11i", tbl)
                            ff_ok = True
            elif (
                len(code) >= 29
                and code[:7] == b"\x8b\x84\x3e\x74\x2e\x03\x00"
                and code[7:10] == b"\x83\xf8\x01"
            ):
                good = struct.unpack_from("<b", code, 14)[0]
                bad = struct.unpack_from("<b", code, 28)[0]
                if 0 <= good <= 125 and 0 <= bad <= 125:
                    pop_weekly = (
                        tuple(-k * bad for k in range(5, 0, -1))
                        + (0,)
                        + tuple(k * good for k in range(1, 6))
                    )
                    ff_ok = True
    if not ff_ok:
        failed.append("fear_pop")

    # 2. Fear productivity immediates at productivity_addr (0x00458ECD)
    prod_addr = sites.get("fear_prod")
    prod_ok = False
    if prod_addr is not None:
        code = _read_bytes(ram, prod_addr, 132)
        if code is not None and code[0] == 0xC7 and code[1] == 0x01:
            offsets = (2, 15, 28, 41, 54, 66, 79, 92, 105)
            vals = [struct.unpack_from("<i", code, off)[0] for off in offsets]
            p10_diff = struct.unpack_from("<b", code, 124)[0]
            p11 = struct.unpack_from("<b", code, 127)[0]
            vals.extend([p11 + p10_diff, p11])
            if all(10 <= v <= 300 for v in vals):
                productivity = tuple(vals)
                prod_ok = True
    if not prod_ok:
        failed.append("fear_prod")

    # 3. Fear combat bonus at combat_bonus_memory_addr (0x00531200)
    fc_addr = sites.get("fear_combat")
    fc_ok = False
    if fc_addr is not None:
        code = _read_bytes(ram, fc_addr, 16)
        if code is not None:
            target = _find_trampoline_in(code, fc_addr, (0, 2))
            if target is not None:
                stub = _read_bytes(ram, target, 16)
                if stub is not None:
                    mid = _find_imm32_after(stub, b"\x8a\x88")
                    if mid is not None and mid >= 5:
                        tbl = _read_bytes(ram, mid - 5, 11)
                        if tbl is not None:
                            vals = tuple(tbl)
                            if all(20 <= v <= 250 for v in vals):
                                combat_pct = vals
                                fc_ok = True
            elif code[:3] == b"\x83\xc0\x14":
                fc_ok = True
    if not fc_ok:
        failed.append("fear_combat")

    # 4. Fear coverage shift at ff_coverage_addr (0x0040B41E)
    cov_addr = sites.get("fear_coverage")
    cov_ok = False
    if cov_addr is not None:
        code = _read_bytes(ram, cov_addr, 12)
        if code is not None:
            target = resolve_trampoline(code, cov_addr, 0)
            if target is not None:
                stub = _read_bytes(ram, target, 16)
                if stub is not None:
                    idx = stub.find(b"\xc1\xf9")
                    if idx >= 0 and idx + 2 < len(stub):
                        cov_shift = stub[idx + 2]
                        cov_minus_one = True
                        cov_ok = True
            elif code[:6] == b"\xc1\xf9\x04\x83\xc1\x01":
                cov_shift = 4
                cov_minus_one = False
                cov_ok = True
    if not cov_ok:
        failed.append("fear_coverage")

    # 5. Fear resting factor at resting_factor_addr (0x00549B47)
    rest_addr = sites.get("fear_resting")
    rest_ok = False
    if rest_addr is not None:
        code = _read_bytes(ram, rest_addr, 8)
        if code is not None and len(code) >= 4 and code[1:4] == b"\x0f\xb7\x86":
            if 1 <= code[0] <= 20:
                resting = code[0]
                rest_ok = True
    if not rest_ok:
        failed.append("fear_resting")

    return (
        replace(
            base,
            pop_weekly=pop_weekly,
            productivity=productivity,
            combat_pct=combat_pct,
            coverage_shift=cov_shift,
            coverage_minus_one=cov_minus_one,
            resting_factor=resting,
        ),
        failed,
    )


def _decode_iron_double_pickup(
    ram: Mapping[int, bytes], sites: Mapping[str, int], default: bool
) -> tuple[bool, bool]:
    addr = sites.get("iron_double_pickup")
    if addr is None:
        return default, False
    code = _read_bytes(ram, addr, 8)
    if code is None:
        return default, False
    if code[:2] == b"\x83\xb8":  # rebalancer-1.1.9: cmp dword ptr [eax + base + 0x138], 1
        return True, True
    if code[:2] == b"\x33\xc9":  # vanilla: xor ecx, ecx
        return False, True
    return default, False


def _parse_range_split_stub(stub: bytes) -> dict[int, int] | None:
    """Decode `rebalancer-1.1.9` `range_split_asm1` trampoline stub for bow unit ranges.

    Matches `cmp eax, <uid>` (`83 F8 <u8>` or `3D <u32>`) for `UT_E_ARCHER (0x16)`,
    `UT_A_ARCHER (0x46)`, and `UT_A_HARCHER (0x4A)` followed by `jne` (`75 xx` or
    `0F 85 xxxx`) and `mov eax, <range>` (`B8 <u32>`).
    """
    want_uids = (UT_E_ARCHER, UT_A_ARCHER, UT_A_HARCHER)
    found: dict[int, int] = {}
    i = 0
    n = len(stub)
    while i < n and len(found) < len(want_uids):
        uid: int | None = None
        after_cmp = i
        if i + 3 <= n and stub[i] == 0x83 and stub[i + 1] == 0xF8:
            uid = stub[i + 2]
            after_cmp = i + 3
        elif i + 5 <= n and stub[i] == 0x3D:
            (cand_uid,) = struct.unpack_from("<I", stub, i + 1)
            uid = int(cand_uid)
            after_cmp = i + 5
        if uid in want_uids and uid not in found:
            j = after_cmp
            if j + 2 <= n and stub[j] == 0x75:
                j += 2
            elif j + 6 <= n and stub[j] == 0x0F and stub[j + 1] == 0x85:
                j += 6
            else:
                i += 1
                continue
            if j + 5 <= n and stub[j] == 0xB8:
                (rng,) = struct.unpack_from("<i", stub, j + 1)
                if 1 <= rng <= 250:
                    found[uid] = int(rng)
                    i = j + 5
                    continue
        i += 1
    if len(found) == len(want_uids):
        return found
    return None


def _decode_unit_ranges(
    ram: Mapping[int, bytes],
    sites: Mapping[str, int],
    base_range: Mapping[int, int],
) -> tuple[dict[int, int], bool, list[str]]:
    """Decode live unit projectile ranges from `EntityTypeArrayForProjectileRange[38]` + `range_split`.

    Validates that core projectile entries (bows >= 10, catapult >= 10, xbow >= 10,
    slinger > 0, firethrower > 0) are strictly positive before accepting the table as live RAM,
    rejecting all-zero or corrupt reads and falling back cleanly to `base_range`.
    """
    u_range = dict(base_range)
    failed: list[str] = []

    raw_tbl = _read_bytes(ram, ADDR_PROJECTILE_RANGES, WORDS_PROJECTILE_RANGES * 4)
    got_table = False
    if raw_tbl is not None:
        vals = struct.unpack_from(f"<{WORDS_PROJECTILE_RANGES}i", raw_tbl)
        core_min = {
            1: 10,  # ET_ARROW_AND_DEFAULT (bows: archer/arabbow/harcher)
            2: 10,  # ET_CATAPULT
            7: 10,  # ET_CROSSBOWARROW
            33: 1,  # ET_SLINGER
            34: 1,  # ET_FIRETHROWER
        }
        if all(min_v <= vals[et_idx] <= 250 for et_idx, min_v in core_min.items()):
            got_table = True
            for et_idx, uids in ENTITY_RANGE_INDEX_TO_UNIT_IDS.items():
                val = vals[et_idx]
                if 1 <= val <= 250:
                    for uid in uids:
                        u_range[uid] = int(val)

    rs_addr = sites.get("range_split")
    rs_ok = False
    if rs_addr is not None:
        code = _read_bytes(ram, rs_addr, 12)
        if code is not None:
            target = resolve_trampoline(code, rs_addr, 0)
            if target is not None:
                stub = _read_bytes(ram, target, 96)
                if stub is not None:
                    parsed = _parse_range_split_stub(stub)
                    if parsed is not None and all(10 <= rng <= 250 for rng in parsed.values()):
                        u_range.update(parsed)
                        rs_ok = True
            elif code[:7] == b"\x8b\x04\x85\x58\x63\x5b\x00":
                rs_ok = True
    if not rs_ok:
        failed.append("range_split")

    if not (got_table and rs_ok):
        return dict(base_range), False, failed
    return u_range, True, failed


def _decode_siege_half_ammo(
    ram: Mapping[int, bytes], sites: Mapping[str, int], default: bool
) -> tuple[bool, bool]:
    """Decode `rebalancer-1.1.9` `siege_initial_ammo_addr` (20 vanilla vs 10 half-ammo)."""
    addr = sites.get("siege_half_ammo")
    if addr is None:
        return default, False
    code = _read_bytes(ram, addr, 12)
    if code is None:
        return default, False
    if code[:9] == b"\x74\x0e\x66\xc7\x86\x76\x09\x00\x00":
        (ammo,) = struct.unpack_from("<H", code, 9)
        if ammo == 10:
            return True, True
        if ammo == 20:
            return False, True
    return default, False


def _decode_resource_delivery_hooks(
    ram: Mapping[int, bytes],
    sites: Mapping[str, int],
    base_deliv: Mapping[int, int],
    base_bonus: Mapping[int, bool],
    base_leather_per_cow: int,
) -> tuple[dict[int, int], dict[int, bool], int, list[str]]:
    """Decode resource `baseDelivery`, `skirmishBonus`, and `leather_per_cow` from verified hook sites."""
    deliv = dict(base_deliv)
    bonus = dict(base_bonus)
    leather_per_cow = base_leather_per_cow
    failed: list[str] = []

    # 1. Direct in-place sites (push <sb>; ...; push <bd>)
    for site_key, rid, sb_off, bd_off in DIRECT_RESOURCE_HOOKS:
        addr = sites.get(site_key)
        ok = False
        if addr is not None:
            code = _read_bytes(ram, addr, max(sb_off, bd_off) + 2)
            if (
                code is not None
                and code[sb_off - 1] == 0x6A
                and code[bd_off - 1] == 0x6A
                and code[sb_off] in (0, 1)
                and 1 <= code[bd_off] <= 127
            ):
                bonus[rid] = bool(code[sb_off])
                deliv[rid] = int(code[bd_off])
                ok = True
        if not ok:
            failed.append(site_key)

    # 2. In-place insertCode sites: Bread (baker_func) & Wheat (wheatfarmer_func)
    for site_key, rid in (("res_bread", RT_BREAD), ("res_wheat", RT_WHEAT)):
        addr = sites.get(site_key)
        ok = False
        if addr is not None:
            code = _read_bytes(ram, addr, 12)
            if code is not None:
                if code[0] == 0xE9 and code[6] == 0x6A and code[8] == 0x6A:
                    if code[7] in (0, 1) and 1 <= code[9] <= 127:
                        bonus[rid] = bool(code[7])
                        deliv[rid] = int(code[9])
                        ok = True
                elif code[0] == 0x53 and code[8] == 0x6A and 1 <= code[9] <= 127:
                    bonus[rid] = False
                    deliv[rid] = int(code[9])
                    ok = True
        if not ok:
            failed.append(site_key)

    # 3. In-place insertCode sites: Beer (brewer), Leather (tanner), Armor (armourer)
    for site_key, rid, vanilla_first in (
        ("res_ale", RT_ALE, 0x55),
        ("res_leather", RT_LEATHERARMOR, 0x53),
        ("res_armor", RT_IRONARMOR, 0x55),
    ):
        addr = sites.get(site_key)
        ok = False
        if addr is not None:
            code = _read_bytes(ram, addr, 12)
            if code is not None:
                if code[0] == 0xE9 and code[5] == 0x6A and code[7] == 0x6A:
                    if code[6] in (0, 1) and 1 <= code[8] <= 127:
                        bonus[rid] = bool(code[6])
                        deliv[rid] = int(code[8])
                        ok = True
                elif code[0] == vanilla_first:
                    bonus[rid] = True
                    deliv[rid] = 1
                    ok = True
        if not ok:
            failed.append(site_key)

    # 4. Dual-weapon trampoline sites (Fletcher: Bow/Xbow, Poleturner: Spear/Pike, Blacksmith: Mace/Sword)
    for site_key, ware1, ware2 in DUAL_WEAPON_HOOKS:
        addr = sites.get(site_key)
        ok = False
        if addr is not None:
            code = _read_bytes(ram, addr, 12)
            if code is not None:
                target = resolve_trampoline(code, addr, 0)
                if target is not None:
                    stub = _read_bytes(ram, target, 96)
                    if stub is not None:
                        # Pattern: pop eax; jne +6; push <sb1>; push <bd1>; jmp +4; push <sb2>; push <bd2>
                        idx = stub.find(b"\x58\x75\x06\x6a")
                        if (
                            idx >= 0
                            and idx + 13 <= len(stub)
                            and stub[idx + 5] == 0x6A
                            and stub[idx + 7 : idx + 10] == b"\xeb\x04\x6a"
                            and stub[idx + 11] == 0x6A
                        ):
                            sb1, bd1 = stub[idx + 4], stub[idx + 6]
                            sb2, bd2 = stub[idx + 10], stub[idx + 12]
                            if (
                                sb1 in (0, 1)
                                and sb2 in (0, 1)
                                and 1 <= bd1 <= 127
                                and 1 <= bd2 <= 127
                            ):
                                bonus[ware1], deliv[ware1] = bool(sb1), int(bd1)
                                bonus[ware2], deliv[ware2] = bool(sb2), int(bd2)
                                ok = True
                elif code[0] == 0x55:
                    bonus[ware1], deliv[ware1] = True, 1
                    bonus[ware2], deliv[ware2] = True, 1
                    ok = True
        if not ok:
            failed.append(site_key)

    # 5. leather_per_cow_address (0x00559FC5): 53 6A <n> 6A <n> 6A 05 52 50
    lpc_addr = sites.get("leather_per_cow")
    lpc_ok = False
    if lpc_addr is not None:
        code = _read_bytes(ram, lpc_addr, 12)
        if code is not None and code[0] == 0x53 and code[1] == 0x6A and code[3] == 0x6A:
            if 0 <= code[2] <= 127:
                leather_per_cow = int(code[2])
                lpc_ok = True
    if not lpc_ok:
        failed.append("leather_per_cow")

    return deliv, bonus, leather_per_cow, failed


def probe_live(
    peek_fn: Callable[[list[dict[str, int]]], Mapping[int, bytes]],
    player_slot: int = 1,
    base: LiveRuleset = VANILLA,
    hook_sites: Mapping[str, int] | None = None,
    name: str = "live_probed",
    layout_id: str = LAYOUT_SHC_141_HD,
) -> LiveRuleset:
    """Execute Tick-0 batched probe (+ automatic 1-2 hop trampoline resolution) via `peek_fn`.

    On unknown layouts (`layout_id not in KNOWN_LAYOUTS`), performs zero memory reads and
    returns `base` with all probe capabilities safely disabled.
    """
    if layout_id not in KNOWN_LAYOUTS:
        return replace(
            base, name=name, layout_id=layout_id, capabilities=ProbeCapabilities.disabled()
        )
    ram: dict[int, bytes] = {}
    batch = build_tick0_probe(
        player_slot=player_slot, include_hooks=True, hook_sites=hook_sites, layout_id=layout_id
    )
    ram.update(peek_fn(batch))
    # Up to 2 follow-up passes resolve 2-hop hooks (e.g., tax_addr -> custom_tax -> tax_table)
    for _ in range(2):
        followup = build_followup_probe(ram, hook_sites=hook_sites)
        if not followup:
            break
        ram.update(peek_fn(followup))
    return decode_ram_snapshot(
        ram,
        player_slot=player_slot,
        base=base,
        hook_sites=hook_sites,
        name=name,
        layout_id=layout_id,
    )


def from_rebalancer_json(
    cfg_dict: Mapping[str, Any],
    base: LiveRuleset = VANILLA,
    name: str = "rebalancer",
    *,
    strict: bool = False,
) -> LiveRuleset:
    """Apply a UCP3 `rebalancer-1.1.9` config dictionary cleanly onto `base`.

    Supports all 77 named unit types (`1..77`) from `rebalancer-1.1.9/constants.lua`,
    applies `baseMeleeDamage` across named defender indices `1..77` (preserving `0, 78, 79`)
    BEFORE applying individual `meleeDamageVs` overrides, and records explicit completeness
    metadata in `field_provenance`.
    """
    b_costs = dict(base.building_costs)
    b_housing = dict(base.building_housing)
    for bname, bspec in (cfg_dict.get("buildings") or {}).items():
        bid = REBALANCER_BUILDING_IDS.get(bname)
        if bid is None or not isinstance(bspec, Mapping):
            continue
        if "cost" in bspec:
            c = bspec["cost"]
            b_costs[bid] = (int(c[0]), int(c[1]), int(c[2]), int(c[3]), int(c[4]))
        if "housing" in bspec:
            b_housing[bid] = int(bspec["housing"])

    r_buy = dict(base.resource_buy)
    r_sell = dict(base.resource_sell)
    r_deliv = dict(base.resource_delivery)
    r_bonus = dict(base.resource_skirmish_bonus)
    for rname, rspec in (cfg_dict.get("resources") or {}).items():
        rid = REBALANCER_RESOURCE_IDS.get(rname)
        if rid is None or not isinstance(rspec, Mapping):
            continue
        if "buy" in rspec:
            r_buy[rid] = int(rspec["buy"])
        if "sell" in rspec:
            r_sell[rid] = int(rspec["sell"])
        if "baseDelivery" in rspec:
            r_deliv[rid] = int(rspec["baseDelivery"])
        if "skirmishBonus" in rspec:
            r_bonus[rid] = bool(rspec["skirmishBonus"])

    # Exact `rebalancer-1.1.9/init.lua` section order: `edit_siege` runs BEFORE `edit_units`
    # so default broadcasts populate non-special units first, then per-unit overrides apply.
    siege_half_ammo = bool(base.siege_half_ammo)
    siege_one_shot = int(base.siege_one_shot_threshold)
    s_bal_def = int(base.siege_ballista_default_damage)
    s_man_def = int(base.siege_mangonel_default_damage)
    s_cat_def = int(base.siege_catapult_default_damage)
    s_treb_def = int(base.siege_trebuchet_default_damage)
    u_ballista = dict(base.unit_ballista_damage)
    u_mangonel = dict(base.unit_mangonel_damage)
    u_catapult = dict(base.unit_catapult_damage)
    u_trebuchet = dict(base.unit_trebuchet_damage)
    siege_unit_damage_touched = False

    if isinstance(cfg_dict.get("siege"), Mapping):
        scfg = cfg_dict["siege"]
        if "enable_half_siege_ammo" in scfg:
            siege_half_ammo = bool(scfg["enable_half_siege_ammo"])
        elif "enable_half_ammo" in scfg:
            siege_half_ammo = bool(scfg["enable_half_ammo"])
        if "siegeProjectileOneShotThreshold" in scfg:
            siege_one_shot = int(scfg["siegeProjectileOneShotThreshold"])
            siege_unit_damage_touched = True
        if "defaultBallistaBoltUnitDamage" in scfg:
            s_bal_def = int(scfg["defaultBallistaBoltUnitDamage"])
            u_ballista = {
                k: v for k, v in u_ballista.items() if k in SIEGE_BALLISTA_MANGONEL_SPECIAL_UNITS
            }
            siege_unit_damage_touched = True
        if "defaultMangonelPebbleUnitDamage" in scfg:
            s_man_def = int(scfg["defaultMangonelPebbleUnitDamage"])
            u_mangonel = {
                k: v for k, v in u_mangonel.items() if k in SIEGE_BALLISTA_MANGONEL_SPECIAL_UNITS
            }
            siege_unit_damage_touched = True
        if "defaultCatapultRockUnitDamage" in scfg:
            s_cat_def = int(scfg["defaultCatapultRockUnitDamage"])
            u_catapult = {k: v for k, v in u_catapult.items() if k in SIEGE_ROCK_SPECIAL_UNITS}
            siege_unit_damage_touched = True
        if "defaultTrebuchetRockUnitDamage" in scfg:
            s_treb_def = int(scfg["defaultTrebuchetRockUnitDamage"])
            u_trebuchet = {k: v for k, v in u_trebuchet.items() if k in SIEGE_ROCK_SPECIAL_UNITS}
            siege_unit_damage_touched = True
    if "enable_half_siege_ammo" in cfg_dict:
        siege_half_ammo = bool(cfg_dict["enable_half_siege_ammo"])
    elif "enable_half_ammo" in cfg_dict:
        siege_half_ammo = bool(cfg_dict["enable_half_ammo"])

    u_gold = dict(base.unit_gold_cost)
    u_hp = dict(base.unit_health)
    u_arr = dict(base.unit_arrow_damage)
    u_xbow = dict(base.unit_xbow_damage)
    u_stone = dict(base.unit_stone_damage)
    u_speed = dict(base.unit_speed_level)
    u_bldg = dict(base.unit_building_damage)
    u_melee = dict(base.unit_base_melee)
    u_melee_vs = {k: dict(v) for k, v in base.unit_melee_vs.items()}
    m_rows = [list(row) for row in effective_melee_matrix(base)]
    melee_touched = False
    unmapped_melee: list[str] = []
    priest_speed = base.religion.priest_speed_level

    for uname, uspec in (cfg_dict.get("units") or {}).items():
        uid = REBALANCER_UNIT_IDS.get(uname)
        if uid is None:
            if isinstance(uspec, Mapping) and (
                "baseMeleeDamage" in uspec or "meleeDamageVs" in uspec
            ):
                unmapped_melee.append(f"unit:{uname}")
            continue
        if not isinstance(uspec, Mapping):
            continue
        if "goldCost" in uspec:
            u_gold[uid] = int(uspec["goldCost"])
        if "health" in uspec:
            u_hp[uid] = int(uspec["health"])
        if "arrowDamage" in uspec:
            u_arr[uid] = int(uspec["arrowDamage"])
        if "xbowDamage" in uspec:
            u_xbow[uid] = int(uspec["xbowDamage"])
        if "stoneDamage" in uspec:
            u_stone[uid] = int(uspec["stoneDamage"])
        if "ballistaBoltDamage" in uspec:
            u_ballista[uid] = int(uspec["ballistaBoltDamage"])
            siege_unit_damage_touched = True
        if "mangonelDamage" in uspec:
            u_mangonel[uid] = int(uspec["mangonelDamage"])
            siege_unit_damage_touched = True
        if "catapultRockDamage" in uspec:
            u_catapult[uid] = int(uspec["catapultRockDamage"])
            siege_unit_damage_touched = True
        if "trebuchetRockDamage" in uspec:
            u_trebuchet[uid] = int(uspec["trebuchetRockDamage"])
            siege_unit_damage_touched = True
        if "speedLevel" in uspec or "speed" in uspec:
            raw_speed = uspec.get("speedLevel", uspec.get("speed"))
            u_speed[uid] = int(raw_speed)
            if uid == UT_PRIEST:
                priest_speed = int(raw_speed)
        if "buildingDamage" in uspec:
            u_bldg[uid] = int(uspec["buildingDamage"])
        # Exact rebalancer-1.1.9 order: baseMeleeDamage overwrites named defenders 1..77
        # (preserving indices 0, 78, 79) BEFORE applying individual meleeDamageVs overrides.
        if "baseMeleeDamage" in uspec and uspec["baseMeleeDamage"] is not None:
            bm = int(uspec["baseMeleeDamage"])
            u_melee[uid] = bm
            prior_vs = u_melee_vs.get(uid)
            if prior_vs:
                kept = {
                    d: v for d, v in prior_vs.items() if d not in REBALANCER_MELEE_DEFENDER_INDICES
                }
                if kept:
                    u_melee_vs[uid] = kept
                else:
                    u_melee_vs.pop(uid, None)
            for def_id in REBALANCER_MELEE_DEFENDER_INDICES:
                m_rows[uid][def_id] = bm
            melee_touched = True
        if "meleeDamageVs" in uspec and isinstance(uspec["meleeDamageVs"], Mapping):
            row = u_melee_vs.setdefault(uid, {})
            for def_name, dmg in uspec["meleeDamageVs"].items():
                def_id = REBALANCER_UNIT_IDS.get(def_name)
                if def_id is None:
                    unmapped_melee.append(f"melee_defender:{uname}->{def_name}")
                    continue
                row[def_id] = int(dmg)
                m_rows[uid][def_id] = int(dmg)
                melee_touched = True
            if not row:
                u_melee_vs.pop(uid, None)

    if strict and unmapped_melee:
        raise ValueError(f"Unknown rebalancer-1.1.9 melee keys: {', '.join(unmapped_melee)}")

    frozen_melee_matrix = tuple(tuple(r) for r in m_rows)
    unit_melee_matrix = None if frozen_melee_matrix == VANILLA_MELEE_MATRIX else frozen_melee_matrix

    u_range = dict(base.unit_range)
    field_prov = dict(base.field_provenance)
    field_prov["melee_rows_probed"] = f"{MELEE_MATRIX_DIM}/{MELEE_MATRIX_DIM}"
    if unmapped_melee:
        field_prov["melee_matrix"] = "rebalancer_json_partial"
        field_prov["melee_matrix_complete"] = "false"
        field_prov["melee_unmapped_keys"] = ",".join(sorted(unmapped_melee))
    else:
        field_prov["melee_matrix"] = (
            "rebalancer_json_full_80x80"
            if melee_touched
            else field_prov.get("melee_matrix", "openshc_141_base")
        )
        field_prov["melee_matrix_complete"] = "true"
        field_prov.pop("melee_unmapped_keys", None)
    if isinstance(cfg_dict.get("ranges"), Mapping):
        range_applied = False
        for rkey, rval in cfg_dict["ranges"].items():
            uid = RANGE_KEY_TO_UNIT_ID.get(rkey)
            if uid is not None:
                u_range[uid] = int(rval)
                range_applied = True
        if range_applied:
            field_prov["unit_range"] = "rebalancer_json"

    # Taxation
    tax_neutral = base.tax.neutral_level
    tax_pop = base.tax.pop_weekly
    tax_gold = base.tax.gold_x100
    if isinstance(cfg_dict.get("taxation"), Mapping):
        tcfg = cfg_dict["taxation"]
        if "popularity" in tcfg:
            tax_pop = tuple(int(x) for x in tcfg["popularity"])
        if "gold" in tcfg:
            raw_g = [round(float(x) * 100) for x in tcfg["gold"]]
            if 0 in raw_g:
                tax_neutral = raw_g.index(0)
            tax_gold = tuple(-abs(v) if i < tax_neutral else abs(v) for i, v in enumerate(raw_g))
    tax = TaxRule(neutral_level=tax_neutral, pop_weekly=tax_pop, gold_x100=tax_gold)

    # Food
    food_rat = base.food.ration_pop
    food_var = base.food.variety_pop
    food_clk = base.food.food_clock
    if isinstance(cfg_dict.get("food"), Mapping):
        fcfg = cfg_dict["food"]
        if "ration_bonuses" in fcfg:
            rb = [int(x) for x in fcfg["ration_bonuses"]]
            food_rat = (rb[0], rb[1], 0, rb[2], rb[3]) if len(rb) == 4 else tuple(rb)
        if "variety_bonuses" in fcfg:
            food_var = tuple(int(x) for x in fcfg["variety_bonuses"])
        if "food_value" in fcfg:
            food_clk = int(fcfg["food_value"])
    food = replace(base.food, ration_pop=food_rat, variety_pop=food_var, food_clock=food_clk)

    # Fear factor
    fear_pop = base.fear.pop_weekly
    fear_prod = base.fear.productivity
    fear_comb = base.fear.combat_pct
    fear_cov = base.fear.coverage_shift
    fear_minus_one = base.fear.coverage_minus_one
    fear_rest = base.fear.resting_factor
    if isinstance(cfg_dict.get("fear_factor"), Mapping):
        ff = cfg_dict["fear_factor"]
        if "popularity_table" in ff:
            fear_pop = tuple(int(x) for x in ff["popularity_table"])
        if "productivity" in ff:
            fear_prod = tuple(int(x) for x in ff["productivity"])
        if "combat_bonus" in ff:
            fear_comb = tuple(int(x) for x in ff["combat_bonus"])
        if "coverage" in ff:
            fear_cov = int(ff["coverage"])
            fear_minus_one = True
        if "resting_factor" in ff:
            fear_rest = int(ff["resting_factor"])
    fear = FearRule(
        pop_weekly=fear_pop,
        productivity=fear_prod,
        combat_pct=fear_comb,
        coverage_shift=fear_cov,
        coverage_minus_one=fear_minus_one,
        resting_factor=fear_rest,
    )

    # Beer / Ale
    beer_thr = base.ale.thresholds
    beer_bon = base.ale.bonuses
    beer_mult = base.ale.multipliers
    beer_cov = base.ale.coverage_per_inn
    beer_flg = base.ale.flagons_per_barrel
    beer_cap = base.ale.flagon_cap
    if isinstance(cfg_dict.get("beer"), Mapping):
        bc = cfg_dict["beer"]
        if "thresholds" in bc:
            beer_thr = tuple(int(x) for x in bc["thresholds"])
        if "bonuses" in bc:
            beer_bon = tuple(int(x) for x in bc["bonuses"])
            beer_mult = None
        elif "multipliers" in bc:
            beer_mult = tuple(int(x) for x in bc["multipliers"])
            if "thresholds" not in bc:
                beer_thr = (25, 50, 75, 100)
        if "coverage_per_inn" in bc:
            beer_cov = int(bc["coverage_per_inn"]) * 100
        if "flagons_per_beer" in bc:
            beer_flg = int(bc["flagons_per_beer"])
        if "flagon_cap" in bc:
            beer_cap = int(bc["flagon_cap"])
    ale = replace(
        base.ale,
        thresholds=beer_thr,
        bonuses=beer_bon,
        multipliers=beer_mult,
        coverage_per_inn=beer_cov,
        flagons_per_barrel=beer_flg,
        flagon_cap=beer_cap,
    )

    # Religion
    rel_thr = base.religion.thresholds
    rel_bon = base.religion.bonuses
    rel_mult = base.religion.multipliers
    church_b = base.religion.church_bonus
    cath_b = base.religion.cathedral_bonus
    if isinstance(cfg_dict.get("religion"), Mapping):
        rc = cfg_dict["religion"]
        if "thresholds" in rc:
            rel_thr = tuple(int(x) for x in rc["thresholds"])
        if "bonuses" in rc:
            rel_bon = tuple(int(x) for x in rc["bonuses"])
            rel_mult = None
        elif "multipliers" in rc:
            rel_mult = tuple(int(x) for x in rc["multipliers"])
            if "thresholds" not in rc:
                rel_thr = (25, 50, 75, 100)
        if "church_bonus" in rc:
            church_b = int(rc["church_bonus"])
        if "cathedral_bonus" in rc:
            cath_b = int(rc["cathedral_bonus"])
    religion = replace(
        base.religion,
        thresholds=rel_thr,
        bonuses=rel_bon,
        multipliers=rel_mult,
        church_bonus=church_b,
        cathedral_bonus=cath_b,
        priest_speed_level=priest_speed,
    )

    # Population gathering & crowding
    pgr = base.peasant_clock_skirmish
    crowd_thr = base.crowding_thresholds
    crowd_pen = base.crowding_penalties
    if isinstance(cfg_dict.get("population"), Mapping):
        pcfg = cfg_dict["population"]
        if "gathering_rate_skirmish" in pcfg:
            pgr = tuple(int(x) for x in pcfg["gathering_rate_skirmish"])
    pop_cfg = cfg_dict.get("population") if isinstance(cfg_dict.get("population"), Mapping) else {}
    ccfg = (
        pop_cfg.get("crowding")
        if isinstance(pop_cfg.get("crowding"), Mapping)
        else cfg_dict.get("crowding")
    )
    if isinstance(ccfg, Mapping):
        if "thresholds" in ccfg:
            crowd_thr = tuple(int(x) for x in ccfg["thresholds"])
        if "penalties" in ccfg:
            crowd_pen = tuple(int(x) for x in ccfg["penalties"])

    if siege_unit_damage_touched:
        field_prov["siege_unit_damage"] = "rebalancer_json"

    return replace(
        base,
        name=name,
        tax=tax,
        food=food,
        fear=fear,
        ale=ale,
        religion=religion,
        peasant_clock_skirmish=pgr,
        crowding_thresholds=crowd_thr,
        crowding_penalties=crowd_pen,
        building_costs=MappingProxyType(b_costs),
        building_housing=MappingProxyType(b_housing),
        resource_buy=MappingProxyType(r_buy),
        resource_sell=MappingProxyType(r_sell),
        resource_delivery=MappingProxyType(r_deliv),
        resource_skirmish_bonus=MappingProxyType(r_bonus),
        unit_gold_cost=MappingProxyType(u_gold),
        unit_health=MappingProxyType(u_hp),
        unit_arrow_damage=MappingProxyType(u_arr),
        unit_xbow_damage=MappingProxyType(u_xbow),
        unit_stone_damage=MappingProxyType(u_stone),
        unit_speed_level=MappingProxyType(u_speed),
        unit_range=MappingProxyType(u_range),
        unit_building_damage=MappingProxyType(u_bldg),
        unit_base_melee=MappingProxyType(u_melee),
        unit_melee_vs=MappingProxyType({k: MappingProxyType(v) for k, v in u_melee_vs.items()}),
        unit_melee_matrix=unit_melee_matrix,
        iron_double_pickup=bool(cfg_dict.get("enable_iron_double_pickup", base.iron_double_pickup)),
        leather_per_cow=int(cfg_dict.get("leather_per_cow", base.leather_per_cow)),
        siege_half_ammo=siege_half_ammo,
        siege_one_shot_threshold=siege_one_shot,
        siege_ballista_default_damage=s_bal_def,
        siege_mangonel_default_damage=s_man_def,
        siege_catapult_default_damage=s_cat_def,
        siege_trebuchet_default_damage=s_treb_def,
        unit_ballista_damage=MappingProxyType(u_ballista),
        unit_mangonel_damage=MappingProxyType(u_mangonel),
        unit_catapult_damage=MappingProxyType(u_catapult),
        unit_trebuchet_damage=MappingProxyType(u_trebuchet),
        field_provenance=MappingProxyType(field_prov),
    )


def from_rebalancer_file(
    path: str,
    base: LiveRuleset = VANILLA,
    name: str | None = None,
) -> LiveRuleset:
    """Load a UCP3 rebalancer JSON config file into an immutable `LiveRuleset`."""
    with open(path, encoding="utf-8") as handle:
        cfg = json.load(handle)
    resolved_name = name or str(path).replace("\\", "/").rsplit("/", 1)[-1].removesuffix(".json")
    return from_rebalancer_json(cfg, base=base, name=resolved_name)


CANONICAL_ASCENSION_PRESET_PATH: Path = (
    Path(__file__).resolve().parent / "presets" / "ascension_1_2_0.json"
)


@functools.lru_cache(maxsize=4)
def load_canonical_ascension_rules(*, name: str = "ascension_1_2_0") -> LiveRuleset:
    """Load the self-contained canonical Ascension 1.2.0 `LiveRuleset` embedded in `ai/corpus/presets/`."""
    return from_rebalancer_file(
        str(CANONICAL_ASCENSION_PRESET_PATH),
        base=VANILLA,
        name=name,
    )
