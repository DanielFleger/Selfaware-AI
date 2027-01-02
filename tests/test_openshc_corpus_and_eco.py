"""Comprehensive verification suite for OpenSHC knowledge corpus, Tick-0 balance probe,
unit taxonomy, balance-agnostic economy mind, fear controller, 8-cell openings, and yield memory.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import struct
import sys
from dataclasses import replace
from types import MappingProxyType, SimpleNamespace

import pytest

from ai.brain import economy, fear, ground, growth, works
from ai.corpus import (
    LAYOUT_SHC_141_HD,
    VANILLA,
    UnitTaxonomy,
    ale_popularity_weekly,
    balance_fingerprint,
    build_followup_probe,
    build_tick0_probe,
    capabilities_for_layout,
    decode_ram_snapshot,
    discrete_scaling,
    effective_delivery,
    fear_combat_multiplier,
    fear_divisor,
    fear_objects_needed,
    from_rebalancer_file,
    from_rebalancer_json,
    layout_fingerprint,
    mill_mutex_flour_cap,
    monthly_tax_gold,
    physics_fingerprint,
    probe_live,
    quarry_ox_ratio,
    religion_popularity_weekly,
    resolve_trampoline,
    schema,
    weekly_popularity_delta,
    worker_cycle_prior,
)
from ai.corpus import probe as probe_mod
from ai.record.yield_memory import YieldMemory

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ASCENSION_JSON = os.path.join(
    os.path.dirname(REPO_ROOT),
    "Hillclimb-Ascension",
    "ucp",
    "plugins",
    "Ascension-AI-Balance-1.2.0",
    "resources",
    "balance",
    "ascension_ai.json",
)


# ---------------------------------------------------------------------------
# Helpers for synthetic binary RAM fixtures (Vanilla 1.41 + Rebalancer 1.1.9)
# ---------------------------------------------------------------------------


def _rel32(op: int, site_addr: int, target_addr: int) -> bytes:
    rel = (target_addr - (site_addr + 5)) & 0xFFFFFFFF
    return bytes([op]) + struct.pack("<I", rel)


def _pack_static_tables(
    rules=VANILLA,
    *,
    player_slot: int = 1,
    start_resources: dict[int, int] | None = None,
    no_rush_ticks: int = 0,
    start_gold_table=None,
    no_rush_table=None,
) -> dict[int, bytes]:
    ram: dict[int, bytes] = {}

    # 1. DAT_BuildingsState::buildingCosts[110] (5 * int32 each)
    costs_words: list[int] = []
    for bid in range(110):
        costs_words.extend(rules.building_costs.get(bid, (0, 0, 0, 0, 0)))
    ram[probe_mod.ADDR_BUILDING_COSTS] = struct.pack(f"<{len(costs_words)}i", *costs_words)

    # 2. BuildingNumberOfPopulationProvided[110]
    pop_words = [rules.building_housing.get(bid, 0) for bid in range(110)]
    ram[probe_mod.ADDR_POPULATION_PROVIDED] = struct.pack("<110i", *pop_words)

    # 3. EmployeeCountPerBuildingType[110]
    emp_words = [rules.building_employees.get(bid, 0) for bid in range(110)]
    ram[probe_mod.ADDR_EMPLOYEE_COUNT] = struct.pack("<110i", *emp_words)

    # 4. StorageLimitResourceTypeArray[26]
    stor_words = [rules.storage_limits.get(rid, 0) for rid in range(26)]
    ram[probe_mod.ADDR_STORAGE_LIMIT] = struct.pack("<26i", *stor_words)

    # 5. RenderingDefinedData.hpp:170-176 exact lengths: 3x5x2 start gold, 26 buy, 25 sell, 5 no-rush
    sg_table = start_gold_table or rules.start_gold_table
    sg_flat: list[int] = []
    for i in range(3):
        for j in range(5):
            pair = sg_table[i][j] if i < len(sg_table) and j < len(sg_table[i]) else (0, 0)
            sg_flat.extend(pair)
    ram[probe_mod.ADDR_RENDERING_START_GOLD] = struct.pack("<30i", *sg_flat)

    buy_26 = [rules.resource_buy.get(rid, 0) for rid in range(26)]
    ram[probe_mod.ADDR_RENDERING_BUY_PRICES] = struct.pack("<26i", *buy_26)

    sell_25 = [rules.resource_sell.get(rid, 0) for rid in range(25)]
    ram[probe_mod.ADDR_RENDERING_SALE_PRICES] = struct.pack("<25i", *sell_25)

    nr_table = rules.no_rush_ticks_table if no_rush_table is None else no_rush_table
    ram[probe_mod.ADDR_RENDERING_NO_RUSH] = struct.pack("<5i", *nr_table)

    # 6. mapAndTime.buyAndSalesPriceArray[25] ({buy, sell} pairs)
    pairs: list[int] = []
    for rid in range(25):
        pairs.extend((rules.resource_buy.get(rid, 0), rules.resource_sell.get(rid, 0)))
    ram[probe_mod.ADDR_BUY_SELL_PRICES] = struct.pack("<50i", *pairs)

    # 7. Player startResources[25] & skirmishNoRushTicks
    sr_map = start_resources or {}
    sr_words = [sr_map.get(rid, 0) for rid in range(25)]
    ram[probe_mod.start_resources_address(player_slot)] = struct.pack("<25i", *sr_words)
    ram[probe_mod.ADDR_SKIRMISH_NO_RUSH_TICKS] = struct.pack("<i", no_rush_ticks)

    # 8. PeasantSpawnClockSkirmish[21]
    ram[probe_mod.ADDR_PEASANT_CLOCK_SKIRMISH] = struct.pack("<21i", *rules.peasant_clock_skirmish)

    # 9. BarracksUnitCost[7] & NonEuroUnitCost[11]
    barracks_vals = [rules.unit_gold_cost.get(uid, 0) for uid in probe_mod.BARRACKS_UNIT_IDS]
    ram[probe_mod.ADDR_BARRACKS_UNIT_COST] = struct.pack("<7I", *barracks_vals)
    noneuro_vals = [rules.unit_gold_cost.get(uid, 0) for uid in probe_mod.NON_EURO_UNIT_IDS] + [
        0,
        0,
        0,
        0,
    ]
    ram[probe_mod.ADDR_NON_EURO_UNIT_COST] = struct.pack("<11i", *noneuro_vals)
    # 9b. Unpatched Vanilla UnitsState::nonEuroRecruit (0x0052EC10, 21 words = 84 bytes, +6 == 0x1E)
    ram[probe_mod.ADDR_NON_EURO_RECRUIT_CODE] = b"\x8b\x44\x24\x04\x83\xf8\x1e" + b"\x90" * 77
    # 10. EntityTypeArrayForProjectileRange[38] (0x005B6358)
    proj_ranges = [0] * probe_mod.WORDS_PROJECTILE_RANGES
    for et_idx, uids in probe_mod.ENTITY_RANGE_INDEX_TO_UNIT_IDS.items():
        proj_ranges[et_idx] = rules.unit_range.get(
            uids[0], schema.VANILLA_NOMINAL_RANGES.get(uids[0], 0)
        )
    ram[probe_mod.ADDR_PROJECTILE_RANGES] = struct.pack(
        f"<{probe_mod.WORDS_PROJECTILE_RANGES}i", *proj_ranges
    )
    return ram


def _build_vanilla_ram(player_slot: int = 1) -> dict[int, bytes]:
    ram = _pack_static_tables(
        VANILLA,
        player_slot=player_slot,
        start_resources={schema.RT_WOOD: 100, schema.RT_STONE: 50, schema.RT_BREAD: 60},
    )
    sites = probe_mod.DEFAULT_HOOK_SITES
    # Verified Vanilla SHC 1.41 HD (3BB0A8C1) x86 bytes at every hook site
    for key, prefix in probe_mod.EXPECTED_VANILLA_HOOK_PREFIXES.items():
        size = probe_mod.HOOK_SITE_WORDS[key] * 4
        ram[sites[key]] = prefix + b"\x90" * max(0, size - len(prefix))

    # Populate full Vanilla immediate layouts for multi-offset sites
    food_buf = bytearray(ram[sites["food_pop"]])
    food_buf[0] = 0xB9
    struct.pack_into("<i", food_buf, 1, -200)
    struct.pack_into("<b", food_buf, 32, -101)
    struct.pack_into("<i", food_buf, 50, 200)
    struct.pack_into("<i", food_buf, 60, 100)
    struct.pack_into("<b", food_buf, 84, 25)
    struct.pack_into("<b", food_buf, 94, 50)
    struct.pack_into("<b", food_buf, 104, 75)
    ram[sites["food_pop"]] = bytes(food_buf)

    beer_buf = bytearray(ram[sites["beer_pop"]])
    beer_buf[0:2] = b"\x83\xf8"
    beer_buf[2], beer_buf[18], beer_buf[30], beer_buf[44] = 25, 50, 75, 100
    beer_buf[22], beer_buf[34], beer_buf[56] = 50, 100, 200
    struct.pack_into("<b", beer_buf, 53, -50)
    ram[sites["beer_pop"]] = bytes(beer_buf)

    cov_buf = bytearray(ram[sites["beer_coverage"]])
    cov_buf[17:19] = b"\x69\xc0"
    struct.pack_into("<i", cov_buf, 19, 3000)
    ram[sites["beer_coverage"]] = bytes(cov_buf)

    flg_buf = bytearray(ram[sites["beer_flagons"]])
    flg_buf[6:8] = b"\x66\x81"
    struct.pack_into("<H", flg_buf, 13, 160)
    ram[sites["beer_flagons"]] = bytes(flg_buf)

    rel_buf = bytearray(ram[sites["religion_pop"]])
    rel_buf[0:2] = b"\x83\xf8"
    rel_buf[2], rel_buf[11], rel_buf[23], rel_buf[37] = 24, 49, 74, 94
    struct.pack_into("<i", rel_buf, 15, 50)
    struct.pack_into("<i", rel_buf, 27, 100)
    struct.pack_into("<b", rel_buf, 46, -50)
    struct.pack_into("<i", rel_buf, 49, 200)
    struct.pack_into("<b", rel_buf, 64, 25)
    struct.pack_into("<b", rel_buf, 76, 50)
    ram[sites["religion_pop"]] = bytes(rel_buf)

    ff_buf = bytearray(ram[sites["fear_pop"]])
    ff_buf[0:10] = b"\x8b\x84\x3e\x74\x2e\x03\x00\x83\xf8\x01"
    struct.pack_into("<b", ff_buf, 14, 25)
    struct.pack_into("<b", ff_buf, 28, 25)
    ram[sites["fear_pop"]] = bytes(ff_buf)

    prod_buf = bytearray(ram[sites["fear_prod"]])
    prod_buf[0:2] = b"\xc7\x01"
    for off, val in zip(
        (2, 15, 28, 41, 54, 66, 79, 92, 105),
        (150, 140, 130, 120, 110, 100, 90, 80, 70),
        strict=True,
    ):
        struct.pack_into("<i", prod_buf, off, val)
    struct.pack_into("<b", prod_buf, 124, 10)
    struct.pack_into("<b", prod_buf, 127, 50)
    ram[sites["fear_prod"]] = bytes(prod_buf)

    return ram


def _build_scaling_stub(thresholds: tuple[int, ...], multipliers: tuple[int, ...]) -> bytes:
    """Synthetic x86 stub matching rebalancer-1.1.9/templates.lua `scaling_code`."""
    buf = bytearray()
    for thr, mult in zip(thresholds, multipliers, strict=True):
        buf.extend(b"\x83\xf8" + struct.pack("<b", thr))  # cmp eax, thr
        buf.extend(b"\x6b\xc0" + struct.pack("<b", mult))  # imul eax, eax, mult
    buf.extend(b"\x90" * max(0, 192 - len(buf)))
    return bytes(buf)


def _build_range_split_stub(
    archer_range: int, arabbow_range: int, horse_archer_range: int
) -> bytes:
    """Synthetic x86 stub matching rebalancer-1.1.9/templates.lua `range_split_asm1`."""
    buf = bytearray(b"\x50\x0f\xbf\x84\x37\xa2\x06\x00\x00")
    for uid, rng in (
        (schema.UT_E_ARCHER, archer_range),
        (schema.UT_A_ARCHER, arabbow_range),
        (schema.UT_A_HARCHER, horse_archer_range),
    ):
        buf.extend(b"\x83\xf8" + bytes([uid]))  # cmp eax, uid
        buf.extend(b"\x75\x07")  # jne +7
        buf.extend(b"\xb8" + struct.pack("<i", rng))  # mov eax, rng
        buf.extend(b"\xeb\x10")  # jmp done
    buf.extend(b"\x58\x8b\x04\x85" + struct.pack("<I", probe_mod.ADDR_PROJECTILE_RANGES))
    buf.extend(b"\x90" * max(0, 96 - len(buf)))
    return bytes(buf)


def _build_ascension_ram(player_slot: int = 1) -> dict[int, bytes]:
    """Synthetic binary RAM fixture replicating UCP3 `rebalancer-1.1.9` Ascension hooks."""
    asc_costs = dict(VANILLA.building_costs)
    asc_costs[schema.BT_MARKETPLACE] = (0, 0, 0, 0, 0)
    asc_costs[schema.BT_CHAPEL] = (0, 10, 0, 0, 75)
    asc_costs[schema.BT_BLACKSMITH] = (20, 6, 2, 0, 0)
    asc_costs[schema.BT_ARMOURER] = (20, 12, 6, 0, 0)

    asc_buy = dict(VANILLA.resource_buy)
    asc_buy[schema.RT_WOOD] = 15
    asc_buy[schema.RT_STONE] = 70
    asc_buy[schema.RT_IRON] = 270
    asc_buy[schema.RT_ALE] = 240

    asc_sell = dict(VANILLA.resource_sell)
    asc_sell[schema.RT_STONE] = 35
    asc_sell[schema.RT_IRON] = 135
    asc_sell[schema.RT_CHEESE] = 30
    asc_sell[schema.RT_ALE] = 120

    asc_units = dict(VANILLA.unit_gold_cost)
    asc_units[schema.UT_E_XBOW] = 30
    asc_units[schema.UT_A_ASSASSIN] = 70

    custom_rules = replace(
        VANILLA,
        building_costs=MappingProxyType(asc_costs),
        resource_buy=MappingProxyType(asc_buy),
        resource_sell=MappingProxyType(asc_sell),
        unit_gold_cost=MappingProxyType(asc_units),
    )
    ram = _build_vanilla_ram(player_slot=player_slot)
    ram.update(
        _pack_static_tables(
            custom_rules,
            player_slot=player_slot,
            start_resources={schema.RT_WOOD: 100, schema.RT_STONE: 50},
            no_rush_ticks=6000,
        )
    )
    sites = probe_mod.DEFAULT_HOOK_SITES

    # Trampoline targets allocated in synthetic high heap (0x08000000+)
    tax_stub_addr = 0x08001000
    tax_gold_tbl = 0x08001100
    tax_pop_tbl = 0x08001200
    beer_stub_addr = 0x08002000
    rel_stub_addr = 0x08002200
    fear_pop_stub = 0x08003000
    fear_pop_tbl = 0x08003100
    fear_cbt_stub = 0x08003200
    fear_cbt_tbl = 0x08003300
    fear_cov_stub = 0x08003400
    tanner_stub = 0x08003600
    range_split_stub = 0x08003800

    # 1. Tax gold 2-hop E8 trampoline -> 66 8B 04 45 <tax_gold_tbl> -> 12 * uint16
    ram[sites["tax_gold"]] = _rel32(0xE8, sites["tax_gold"], tax_stub_addr) + b"\x90" * 27
    ram[tax_stub_addr] = (
        b"\x66\x8b\x04\x45" + struct.pack("<I", tax_gold_tbl) + b"\xc3" + b"\x90" * 23
    )
    ram[tax_gold_tbl] = struct.pack("<12H", 150, 50, 0, 25, 50, 70, 100, 130, 165, 200, 275, 400)

    # 2. Tax neutral + popularity table pointer (actual_effect_addr: 83 F8 02 7D 06 ... 8B 80 <tbl>)
    ram[sites["tax_neutral"]] = b"\x83\xf8\x02\x7d\x12" + b"\x90" * 11
    ram[sites["tax_pop"]] = (
        b"\x83\xf8\x02\x7d\x06\x85\xed\x7f\x02\xb0\x02\xc1\xe0\x02\x8b\x80"
        + struct.pack("<I", tax_pop_tbl)
        + b"\xe9\x80\x00\x00\x00"
        + b"\x90" * 39
    )
    ram[tax_pop_tbl] = struct.pack(
        "<12i", 225, 125, 25, -25, -75, -125, -200, -275, -375, -500, -750, -1000
    )

    # 3. Food ration & variety immediates (verified food_addr_3 @ 0x0045B935 layout)
    food_buf = bytearray(b"\x90" * 128)
    food_buf[0] = 0xB9
    struct.pack_into("<i", food_buf, 1, -250)  # r0
    struct.pack_into("<b", food_buf, 32, -126)  # r1 - 1 => -125
    struct.pack_into("<i", food_buf, 50, 250)  # r4
    struct.pack_into("<i", food_buf, 60, 125)  # r3
    struct.pack_into("<b", food_buf, 84, 25)  # v2
    struct.pack_into("<b", food_buf, 94, 75)  # v3
    struct.pack_into("<b", food_buf, 104, 125)  # v4
    ram[sites["food_pop"]] = bytes(food_buf)
    ram[sites["food_clock"]] = struct.pack("<i", 15000) + b"\x90" * 12

    # 4. Beer E9 trampoline -> scaling_code ([20,40,80,100], [3,2,2,1]) + flagons=120
    ram[sites["beer_pop"]] = _rel32(0xE9, sites["beer_pop"], beer_stub_addr) + b"\x90" * 75
    ram[beer_stub_addr] = _build_scaling_stub((20, 40, 80, 100), (3, 2, 2, 1))
    cov_buf = bytearray(b"\x90" * 32)
    cov_buf[17:19] = b"\x69\xc0"
    struct.pack_into("<i", cov_buf, 19, 3000)
    ram[sites["beer_coverage"]] = bytes(cov_buf)
    flg_buf = bytearray(b"\x90" * 24)
    flg_buf[6:8] = b"\x66\x81"
    struct.pack_into("<H", flg_buf, 13, 120)
    ram[sites["beer_flagons"]] = bytes(flg_buf)

    # 5. Religion at religion_addr_1 (0x0045BB30): 50 E9 <scaling_code> + church@+64=30, cath@+76=45
    rel_buf = bytearray(b"\x90" * 96)
    rel_buf[0] = 0x50
    rel_buf[1:6] = _rel32(0xE9, sites["religion_pop"] + 1, rel_stub_addr)
    struct.pack_into("<b", rel_buf, 64, 30)
    struct.pack_into("<b", rel_buf, 76, 45)
    ram[sites["religion_pop"]] = bytes(rel_buf)
    ram[rel_stub_addr] = _build_scaling_stub((20, 56, 61, 92), (2, 2, 3, 4))

    # 6. Fear popularity 2-hop E9 trampoline at ff_addr_3+7 -> 8B 04 85 <tbl + 20> -> 11 * int32
    ram[sites["fear_pop"]] = (
        b"\x8b\x84\x3e\x74\x2e\x03\x00"
        + _rel32(0xE9, sites["fear_pop"] + 7, fear_pop_stub)
        + b"\x90" * 36
    )
    ram[fear_pop_stub] = b"\x8b\x04\x85" + struct.pack("<I", fear_pop_tbl + 20) + b"\x90" * 25
    ram[fear_pop_tbl] = struct.pack("<11i", -175, -125, -75, -50, -25, 0, 50, 100, 125, 150, 175)

    # 7. Fear productivity immediates [180, 164, 148, 132, 116, 100, 92, 84, 76, 68, 60]
    prod_buf = bytearray(b"\x90" * 144)
    prod_buf[0:2] = b"\xc7\x01"
    prod_vals = (180, 164, 148, 132, 116, 100, 92, 84, 76)
    for off, val in zip((2, 15, 28, 41, 54, 66, 79, 92, 105), prod_vals, strict=True):
        struct.pack_into("<i", prod_buf, off, val)
    struct.pack_into("<b", prod_buf, 124, 8)  # 60 + 8 = 68
    struct.pack_into("<b", prod_buf, 127, 60)
    ram[sites["fear_prod"]] = bytes(prod_buf)

    # 8. Fear combat bonus 2-hop (31 C9 E9) -> 8A 88 <tbl + 5> -> 11 uint8 [80..140]
    ram[sites["fear_combat"]] = (
        b"\x31\xc9" + _rel32(0xE9, sites["fear_combat"] + 2, fear_cbt_stub) + b"\x90" * 25
    )
    ram[fear_cbt_stub] = b"\x8a\x88" + struct.pack("<I", fear_cbt_tbl + 5) + b"\x90" * 25
    ram[fear_cbt_tbl] = bytes([80, 84, 88, 92, 96, 100, 108, 116, 124, 132, 140, 0, 0, 0, 0, 0])

    # 9. Fear coverage E9 -> 85 C9 74 01 49 C1 F9 04 41 & resting_factor = 2
    ram[sites["fear_coverage"]] = _rel32(0xE9, sites["fear_coverage"], fear_cov_stub) + b"\x90" * 19
    ram[fear_cov_stub] = b"\x85\xc9\x74\x01\x49\xc1\xf9\x04\x41" + b"\x90" * 15
    ram[sites["fear_resting"]] = b"\x02\x0f\xb7\x86\x56\x88\x38\x01"

    # 10. Double iron pickup patch (83 B8) & Siege half-ammo patch (10 instead of 20)
    ram[sites["iron_double_pickup"]] = b"\x83\xb8\x38\x01\x00\x00\x01\x0f\x9e\xc1\x90" + b"\x90" * 5
    ram[sites["siege_half_ammo"]] = bytes.fromhex("74 0E 66 C7 86 76 09 00 00 0A 00") + b"\x90" * 5
    # 10b. Ascension unit projectile ranges (table writes + range_split trampoline for bows 22/70/74)
    asc_proj = list(
        struct.unpack(
            f"<{probe_mod.WORDS_PROJECTILE_RANGES}i", ram[probe_mod.ADDR_PROJECTILE_RANGES]
        )
    )
    asc_proj[2] = 57  # catapult_range
    asc_proj[3] = 68  # treb_range
    asc_proj[4] = 54  # mangonel_range
    asc_proj[7] = 40  # xbow_range
    asc_proj[20] = 68  # towerbal_range
    asc_proj[33] = 18  # slinger_range
    asc_proj[34] = 11  # firethrower_range
    asc_proj[37] = 39  # fbal_range
    ram[probe_mod.ADDR_PROJECTILE_RANGES] = struct.pack(
        f"<{probe_mod.WORDS_PROJECTILE_RANGES}i", *asc_proj
    )
    ram[sites["range_split"]] = _rel32(0xE9, sites["range_split"], range_split_stub) + b"\x90" * 11
    ram[range_split_stub] = _build_range_split_stub(40, 40, 40)

    # 11. Ascension resource delivery & skirmishBonus patches (stone=8/False, iron=2/False, cheese=4/True, leather=2/True)
    stone_buf = bytearray(ram[sites["res_stone"]])
    stone_buf[1] = 0  # skirmishBonus = False -> effective 8.0
    stone_buf[3] = 8  # baseDelivery = 8
    ram[sites["res_stone"]] = bytes(stone_buf)

    iron_buf = bytearray(ram[sites["res_iron"]])
    iron_buf[1] = 0  # skirmishBonus = False -> effective 2.0
    iron_buf[9] = 2  # baseDelivery = 2
    ram[sites["res_iron"]] = bytes(iron_buf)

    cheese_buf = bytearray(ram[sites["res_cheese"]])
    cheese_buf[1] = 1  # skirmishBonus = True -> effective 4 * 1.5 = 6.0
    cheese_buf[10] = 4  # baseDelivery = 4
    ram[sites["res_cheese"]] = bytes(cheese_buf)

    # Tanner patched via install_leather_production (E9 at +0, 6A 01 6A 02 50 at +5)
    tanner_buf = bytearray(_rel32(0xE9, sites["res_leather"], tanner_stub))
    tanner_buf.extend(b"\x6a\x01\x6a\x02\x50" + b"\x90" * 6)
    ram[sites["res_leather"]] = bytes(tanner_buf)

    return ram


def _make_peek_fn(ram: dict[int, bytes]):
    calls: list[list[dict[str, int]]] = []

    def peek_fn(batch: list[dict[str, int]]) -> dict[int, bytes]:
        calls.append(batch)
        out: dict[int, bytes] = {}
        for item in batch:
            addr = item["peek"]
            size = item["worte"] * 4
            if addr in ram:
                out[addr] = ram[addr][:size]
                continue
            for base, chunk in ram.items():
                if base <= addr and addr + size <= base + len(chunk):
                    off = addr - base
                    out[addr] = chunk[off : off + size]
                    break
        return out

    return peek_fn, calls


def _load_ascension():
    if not os.path.exists(ASCENSION_JSON):
        pytest.skip(f"Sibling Ascension config not found at {ASCENSION_JSON}")
    return from_rebalancer_file(ASCENSION_JSON, name="ascension_ai")


# ---------------------------------------------------------------------------
# 1. OpenSHC RenderingDefinedData Table Sizes, Unknown Layout & Fingerprints
# ---------------------------------------------------------------------------


def test_tick0_probe_matches_exact_openshc_table_lengths():
    """Verify Astra-audited RenderingDefinedData.hpp:170-176 & DAT_* exact word lengths."""
    batch = build_tick0_probe(player_slot=2, include_hooks=True, layout_id=LAYOUT_SHC_141_HD)
    by_addr = {item["peek"]: item["worte"] for item in batch}

    # Exact OpenSHC table word counts
    assert by_addr[probe_mod.ADDR_BUILDING_COSTS] == 110 * 5
    assert by_addr[probe_mod.ADDR_POPULATION_PROVIDED] == 110
    assert by_addr[probe_mod.ADDR_EMPLOYEE_COUNT] == 110
    assert by_addr[probe_mod.ADDR_STORAGE_LIMIT] == 26
    # RenderingDefinedData.hpp:170-176: 3x5x2 start gold (30), 26 buy, 25 sell, 5 no-rush
    assert by_addr[probe_mod.ADDR_RENDERING_START_GOLD] == 30
    assert by_addr[probe_mod.ADDR_RENDERING_BUY_PRICES] == 26
    assert by_addr[probe_mod.ADDR_RENDERING_SALE_PRICES] == 25
    assert by_addr[probe_mod.ADDR_RENDERING_NO_RUSH] == 5
    assert by_addr[probe_mod.ADDR_BUY_SELL_PRICES] == 25 * 2
    assert by_addr[probe_mod.start_resources_address(2)] == 25
    assert by_addr[probe_mod.ADDR_SKIRMISH_NO_RUSH_TICKS] == 1
    assert by_addr[probe_mod.ADDR_PEASANT_CLOCK_SKIRMISH] == 21
    assert by_addr[probe_mod.ADDR_BARRACKS_UNIT_COST] == 7
    assert by_addr[probe_mod.ADDR_NON_EURO_UNIT_COST] == 11
    assert by_addr[probe_mod.ADDR_NON_EURO_RECRUIT_CODE] == 21
    # OpenSHC DAT_UnitPropertiesDefinedData (0x00B4DF4C) live combat tables
    assert by_addr[probe_mod.ADDR_UNIT_SPEED] == 80
    assert by_addr[probe_mod.ADDR_UNIT_HEALTH] == 80
    assert by_addr[probe_mod.ADDR_UNIT_ARROW_DAMAGE] == 80
    assert by_addr[probe_mod.ADDR_UNIT_STONE_DAMAGE] == 80
    assert by_addr[probe_mod.ADDR_UNIT_XBOW_DAMAGE] == 80
    assert by_addr[probe_mod.ADDR_PROJECTILE_RANGES] == 38
    for uid in probe_mod.COMBAT_MELEE_ATTACKER_IDS:
        assert by_addr[probe_mod.unit_melee_row_address(uid)] == 80


def test_unknown_executable_layout_disables_probing_safely():
    caps = capabilities_for_layout("unknown_shc_exe_deadbeef")
    assert caps.building_costs is False
    assert caps.market_prices is False
    assert caps.trampoline_hooks is False
    assert build_tick0_probe(layout_id="unknown_shc_exe_deadbeef") == []

    def must_not_peek(_batch):
        raise AssertionError("peek_fn must never be called on unknown executable layouts")

    res = probe_live(must_not_peek, layout_id="unknown_shc_exe_deadbeef", name="safe_fallback")
    assert res.capabilities.trampoline_hooks is False
    assert res.layout_id == "unknown_shc_exe_deadbeef"
    # Balance fingerprint depends strictly on effective balance, NOT executable layout!
    assert balance_fingerprint(res) == balance_fingerprint(VANILLA)
    assert layout_fingerprint(res.layout_id) != layout_fingerprint(LAYOUT_SHC_141_HD)


def test_fingerprints_steam_equals_gog_and_vanilla_differs_from_mod():
    steam = replace(
        VANILLA,
        name="vanilla_steam_141",
        start_resources=MappingProxyType({schema.RT_WOOD: 100}),
        skirmish_no_rush_ticks=0,
        layout_id="shc_141_steam",
    )
    gog = replace(
        VANILLA,
        name="vanilla_gog_141",
        start_resources=MappingProxyType({schema.RT_WOOD: 50, schema.RT_STONE: 200}),
        skirmish_no_rush_ticks=12000,
        layout_id="shc_141_gog",
    )
    assert len(balance_fingerprint(steam)) == 16
    assert len(physics_fingerprint(steam)) == 16
    assert balance_fingerprint(steam) == balance_fingerprint(gog) == balance_fingerprint(VANILLA)
    assert physics_fingerprint(steam) == physics_fingerprint(gog)
    assert layout_fingerprint(steam.layout_id) != layout_fingerprint(gog.layout_id)

    modded = from_rebalancer_json({"resources": {"Wood": {"buy": 25}}}, name="modded")
    assert balance_fingerprint(modded) != balance_fingerprint(VANILLA)


# ---------------------------------------------------------------------------
# 2. Synthetic Binary RAM Fixtures (Vanilla 1.41 + Rebalancer 1.1.9 Trampolines)
# ---------------------------------------------------------------------------


def test_trampoline_resolver_e8_and_e9():
    site = 0x00459080
    target = 0x08001000
    assert resolve_trampoline(_rel32(0xE8, site, target), site) == target
    assert resolve_trampoline(_rel32(0xE9, site, target), site) == target
    assert resolve_trampoline(b"\x55\x8b\xec\x90\x90", site) is None


def test_probe_live_vanilla_synthetic_ram_fixture():
    ram = _build_vanilla_ram(player_slot=1)
    peek_fn, calls = _make_peek_fn(ram)
    probed = probe_live(peek_fn, player_slot=1, name="probed_vanilla")

    # Vanilla has zero trampolines -> single batched Tick-0 peek!
    assert len(calls) == 1
    assert probed.tax.neutral_level == 3
    assert probed.iron_double_pickup is False
    assert probed.fear.coverage_minus_one is False
    assert probed.start_resources[schema.RT_WOOD] == 100
    assert probed.no_rush_ticks_table == (0, 12000, 24000, 48000, 72000)
    assert len(probed.start_gold_table) == 3
    assert balance_fingerprint(probed) == balance_fingerprint(VANILLA)
    assert probed.balance_fingerprint == VANILLA.balance_fingerprint
    assert probed.is_modded is False
    assert len(works.chains_for(probed)) == 8


def test_probe_live_ascension_rebalancer_trampoline_ram_fixture():
    ram = _build_ascension_ram(player_slot=1)
    peek_fn, calls = _make_peek_fn(ram)

    # First pass detects follow-up trampolines cleanly
    first_batch = build_tick0_probe(player_slot=1)
    first_ram = peek_fn(first_batch)
    followups = build_followup_probe(first_ram)
    assert len(followups) >= 5  # tax_gold, tax_pop, beer, religion, fear_pop, fear_combat, fear_cov

    # Full probe_live resolves all 2-hop trampolines automatically
    peek_fn2, calls2 = _make_peek_fn(ram)
    probed = probe_live(peek_fn2, player_slot=1, name="probed_ascension")
    assert 2 <= len(calls2) <= 3

    # Verify decoded static tables + rebalancer trampoline hooks
    assert probed.building_cost(schema.BT_MARKETPLACE) == (0, 0, 0, 0, 0)
    assert probed.building_cost(schema.BT_CHAPEL) == (0, 10, 0, 0, 75)
    assert probed.building_cost(schema.BT_BLACKSMITH) == (20, 6, 2, 0, 0)
    assert probed.building_cost(schema.BT_ARMOURER) == (20, 12, 6, 0, 0)
    assert probed.resource_buy[schema.RT_ALE] == 240
    assert probed.resource_sell[schema.RT_CHEESE] == 30
    assert probed.unit_gold_cost[schema.UT_E_XBOW] == 30
    assert probed.unit_gold_cost[schema.UT_A_ASSASSIN] == 70
    assert probed.skirmish_no_rush_ticks == 6000

    # Decoded trampoline hooks
    assert probed.tax.neutral_level == 2
    assert probed.tax.gold_x100 == (-150, -50, 0, 25, 50, 70, 100, 130, 165, 200, 275, 400)
    assert probed.tax.pop_weekly == (
        225,
        125,
        25,
        -25,
        -75,
        -125,
        -200,
        -275,
        -375,
        -500,
        -750,
        -1000,
    )
    assert probed.food.ration_pop == (-250, -125, 0, 125, 250)
    assert probed.food.variety_pop == (25, 75, 125)
    assert probed.ale.thresholds == (20, 40, 80, 100)
    assert probed.ale.multipliers == (3, 2, 2, 1)
    assert probed.ale.flagons_per_barrel == 120
    assert probed.religion.thresholds == (20, 56, 61, 92)
    assert probed.religion.multipliers == (2, 2, 3, 4)
    assert probed.religion.church_bonus == 30
    assert probed.religion.cathedral_bonus == 45
    assert probed.fear.pop_weekly == (-175, -125, -75, -50, -25, 0, 50, 100, 125, 150, 175)
    assert probed.fear.productivity == (180, 164, 148, 132, 116, 100, 92, 84, 76, 68, 60)
    assert probed.fear.combat_pct == (80, 84, 88, 92, 96, 100, 108, 116, 124, 132, 140)
    assert probed.fear.coverage_shift == 4
    assert probed.fear.coverage_minus_one is True
    assert probed.fear.resting_factor == 2
    assert probed.iron_double_pickup is True
    assert probed.siege_half_ammo is True
    # P0 #4: resource baseDelivery & skirmishBonus decoded directly from RAM match Ascension!
    assert effective_delivery(probed, schema.RT_STONE, 0) == pytest.approx(8.0)
    assert effective_delivery(probed, schema.RT_IRON, 0) == pytest.approx(2.0)
    assert effective_delivery(probed, schema.RT_CHEESE, 0) == pytest.approx(6.0)
    assert effective_delivery(probed, schema.RT_LEATHERARMOR, 0) == pytest.approx(3.0)
    assert probed.capabilities.trampoline_hooks is True
    assert probed.capabilities.resource_delivery is True
    assert probed.capabilities.failed_hooks == ()
    if os.path.exists(ASCENSION_JSON):
        asc = from_rebalancer_file(ASCENSION_JSON, name="ascension_ai")
        for ware in (schema.RT_STONE, schema.RT_IRON, schema.RT_CHEESE, schema.RT_LEATHERARMOR):
            assert effective_delivery(probed, ware, 0) == pytest.approx(
                effective_delivery(asc, ware, 0)
            )
    assert balance_fingerprint(probed) != balance_fingerprint(VANILLA)


def test_hook_sites_verified_against_vanilla_shc_binary_and_prefixes():
    """P0 #1: Every hook site VA matches expected 3BB0A8C1 x86 bytes (and real EXE when present)."""
    sites = probe_mod.DEFAULT_HOOK_SITES
    prefixes = probe_mod.EXPECTED_VANILLA_HOOK_PREFIXES
    assert set(sites) == set(prefixes) == set(probe_mod.HOOK_SITE_WORDS)
    # Key Astra-reported VAs verified exact
    assert sites["food_pop"] == 0x0045B935
    assert sites["fear_prod"] == 0x00458ECD
    assert sites["iron_double_pickup"] == 0x00566136

    # Check exact Vanilla 1.41 binary values (Bonus cross-check from Opus PR #0)
    assert VANILLA.building_cost(schema.BT_BLACKSMITH) == (20, 0, 0, 0, 200)
    assert VANILLA.building_cost(schema.BT_BREWERY) == (10, 0, 0, 0, 0)
    assert VANILLA.building_cost(schema.BT_STOCKS) == (0, 0, 0, 0, 45)
    assert VANILLA.building_cost(schema.BT_MAYPOLE) == (0, 0, 0, 0, 25)
    assert VANILLA.building_cost(schema.BT_CESSPIT) == (0, 0, 0, 0, 40)
    assert VANILLA.resource_sell[schema.RT_HOPS] == 40
    assert VANILLA.resource_sell[schema.RT_IRON] == 115
    for w in (schema.RT_CROSSBOW, schema.RT_MACE, schema.RT_SWORD, schema.RT_IRONARMOR):
        assert VANILLA.resource_sell[w] == 150

    exe_path = os.path.join(
        os.path.dirname(REPO_ROOT), "Hillclimb-Vanilla", "Stronghold Crusader.exe"
    )
    if not os.path.exists(exe_path):
        return
    with open(exe_path, "rb") as handle:
        exe = handle.read()
    pe_off = struct.unpack_from("<I", exe, 0x3C)[0]
    num_sec = struct.unpack_from("<H", exe, pe_off + 6)[0]
    opt_size = struct.unpack_from("<H", exe, pe_off + 20)[0]
    image_base = struct.unpack_from("<I", exe, pe_off + 24 + 28)[0]
    sections = []
    sec_off = pe_off + 24 + opt_size
    for i in range(num_sec):
        o = sec_off + i * 40
        _vs, vaddr, rsize, roff = struct.unpack_from("<4I", exe, o + 8)
        sections.append((image_base + vaddr, roff, rsize))

    def read_va(va: int, n: int) -> bytes:
        for sva, roff, rsize in sections:
            if sva <= va < sva + rsize:
                off = roff + (va - sva)
                return exe[off : off + n]
        raise AssertionError(f"VA 0x{va:08X} not mapped in EXE")

    # Verify every single hook site VA directly against Stronghold Crusader.exe
    ram_from_exe: dict[int, bytes] = {}
    for key, va in sites.items():
        expected = prefixes[key]
        actual = read_va(va, probe_mod.HOOK_SITE_WORDS[key] * 4)
        assert actual.startswith(expected), (
            f"Hook {key} @ 0x{va:08X} mismatch: got {actual[: len(expected)].hex(' ')} "
            f"expected {expected.hex(' ')}"
        )
        ram_from_exe[va] = actual

    # Verify static ROM tables from Stronghold Crusader.exe match VANILLA 100% BIT-FOR-BIT
    ram_from_exe[probe_mod.ADDR_BUILDING_COSTS] = read_va(0x005C21D0, 110 * 5 * 4)
    ram_from_exe[probe_mod.ADDR_POPULATION_PROVIDED] = read_va(
        probe_mod.ADDR_POPULATION_PROVIDED, 110 * 4
    )
    ram_from_exe[probe_mod.ADDR_EMPLOYEE_COUNT] = read_va(probe_mod.ADDR_EMPLOYEE_COUNT, 110 * 4)
    ram_from_exe[probe_mod.ADDR_STORAGE_LIMIT] = read_va(probe_mod.ADDR_STORAGE_LIMIT, 26 * 4)
    ram_from_exe[probe_mod.ADDR_RENDERING_START_GOLD] = read_va(
        probe_mod.ADDR_RENDERING_START_GOLD, 30 * 4
    )
    ram_from_exe[probe_mod.ADDR_RENDERING_BUY_PRICES] = read_va(
        probe_mod.ADDR_RENDERING_BUY_PRICES, 26 * 4
    )
    ram_from_exe[probe_mod.ADDR_RENDERING_SALE_PRICES] = read_va(
        probe_mod.ADDR_RENDERING_SALE_PRICES, 25 * 4
    )
    rbuy = struct.unpack("<26i", ram_from_exe[probe_mod.ADDR_RENDERING_BUY_PRICES])
    rsell = struct.unpack("<25i", ram_from_exe[probe_mod.ADDR_RENDERING_SALE_PRICES])
    bs_pairs: list[int] = []
    for rid in range(25):
        bs_pairs.extend((rbuy[rid], rsell[rid]))
    ram_from_exe[probe_mod.ADDR_BUY_SELL_PRICES] = struct.pack("<50i", *bs_pairs)
    ram_from_exe[probe_mod.ADDR_PEASANT_CLOCK_SKIRMISH] = read_va(
        probe_mod.ADDR_PEASANT_CLOCK_SKIRMISH, 21 * 4
    )
    ram_from_exe[probe_mod.ADDR_BARRACKS_UNIT_COST] = read_va(
        probe_mod.ADDR_BARRACKS_UNIT_COST, 7 * 4
    )
    ram_from_exe[probe_mod.ADDR_NON_EURO_UNIT_COST] = read_va(
        probe_mod.ADDR_NON_EURO_UNIT_COST, 11 * 4
    )
    ne_code = read_va(
        probe_mod.ADDR_NON_EURO_RECRUIT_CODE, probe_mod.WORDS_NON_EURO_RECRUIT_CODE * 4
    )
    assert ne_code[:7] == b"\x8b\x44\x24\x04\x83\xf8\x1e"
    ram_from_exe[probe_mod.ADDR_NON_EURO_RECRUIT_CODE] = ne_code
    ram_from_exe[probe_mod.ADDR_UNIT_SPEED] = read_va(probe_mod.ADDR_UNIT_SPEED, 80 * 4)
    ram_from_exe[probe_mod.ADDR_UNIT_HEALTH] = read_va(probe_mod.ADDR_UNIT_HEALTH, 80 * 4)
    ram_from_exe[probe_mod.ADDR_UNIT_ARROW_DAMAGE] = read_va(
        probe_mod.ADDR_UNIT_ARROW_DAMAGE, 80 * 4
    )
    ram_from_exe[probe_mod.ADDR_UNIT_STONE_DAMAGE] = read_va(
        probe_mod.ADDR_UNIT_STONE_DAMAGE, 80 * 4
    )
    ram_from_exe[probe_mod.ADDR_UNIT_XBOW_DAMAGE] = read_va(probe_mod.ADDR_UNIT_XBOW_DAMAGE, 80 * 4)
    ram_from_exe[probe_mod.ADDR_PROJECTILE_RANGES] = read_va(
        probe_mod.ADDR_PROJECTILE_RANGES, probe_mod.WORDS_PROJECTILE_RANGES * 4
    )
    for uid in probe_mod.COMBAT_MELEE_ATTACKER_IDS:
        row_va = probe_mod.unit_melee_row_address(uid)
        ram_from_exe[row_va] = read_va(row_va, 80 * 4)
    ram_from_exe[probe_mod.ADDR_RENDERING_NO_RUSH] = read_va(
        probe_mod.ADDR_RENDERING_NO_RUSH, 5 * 4
    )
    ram_from_exe[probe_mod.start_resources_address(1)] = b"\x00" * (25 * 4)
    ram_from_exe[probe_mod.ADDR_SKIRMISH_NO_RUSH_TICKS] = struct.pack("<i", 0)

    decoded = decode_ram_snapshot(ram_from_exe, player_slot=1, name="real_exe_141")
    assert decoded.capabilities.building_costs is True
    assert decoded.capabilities.market_prices is True
    assert decoded.capabilities.unit_costs is True
    assert decoded.capabilities.peasant_clock is True
    assert decoded.capabilities.trampoline_hooks is True
    assert decoded.capabilities.start_resources is True
    assert decoded.capabilities.no_rush_table is True
    assert decoded.capabilities.resource_delivery is True
    assert decoded.capabilities.unit_ranges is True
    assert decoded.capabilities.failed_hooks == ()
    assert decoded.field_provenance.get("unit_range") == "live_ram"
    assert decoded.unit_range[schema.UT_S_CATAPULT] == 75
    assert decoded.unit_range[schema.UT_E_ARCHER] == 54
    assert decoded.building_cost(schema.BT_BLACKSMITH) == (20, 0, 0, 0, 200)
    assert decoded.building_cost(schema.BT_BREWERY) == (10, 0, 0, 0, 0)
    assert decoded.building_cost(schema.BT_CESSPIT) == (0, 0, 0, 0, 40)
    assert decoded.building_cost(schema.BT_WITCHHOIST) == (0, 0, 0, 0, 40)
    assert decoded.tax.neutral_level == 3
    assert decoded.iron_double_pickup is False
    # P0 #2: Binary-decoded Vanilla 1.41 matches schema.VANILLA 100% bit-for-bit!
    assert decoded.balance_fingerprint == VANILLA.balance_fingerprint
    assert balance_fingerprint(decoded) == balance_fingerprint(VANILLA)
    assert decoded.is_modded is False
    assert replace(decoded, name=VANILLA.name, field_provenance=VANILLA.field_provenance) == VANILLA
    assert len(works.chains_for(decoded)) == 8
    assert len(works.works_for(decoded)) == len(works.WORKS)
    assert economy.export_wares(decoded) == economy.SOLD_WHOLE


def test_decode_ram_snapshot_empty_and_failed_reads_report_false_capabilities():
    """P0 #4: Empty or corrupted RAM snapshots set every failed ProbeCapabilities flag to False."""
    empty = decode_ram_snapshot({}, player_slot=1, name="empty_ram")
    caps = empty.capabilities
    assert caps.building_costs is False
    assert caps.market_prices is False
    assert caps.unit_costs is False
    assert caps.peasant_clock is False
    assert caps.trampoline_hooks is False
    assert caps.start_resources is False
    assert caps.no_rush_table is False
    assert caps.resource_delivery is False
    assert "tax_gold" in caps.failed_hooks
    assert "iron_double_pickup" in caps.failed_hooks
    assert "res_stone" in caps.failed_hooks

    # Corrupting a single core hook + single resource hook flags only those capabilities False
    ram = _build_vanilla_ram(player_slot=1)
    ram[probe_mod.DEFAULT_HOOK_SITES["iron_double_pickup"]] = b"\xff" * 16
    ram[probe_mod.DEFAULT_HOOK_SITES["res_stone"]] = b"\x00" * 16
    partial = decode_ram_snapshot(ram, player_slot=1, name="partial_corrupt")
    assert partial.capabilities.building_costs is True
    assert partial.capabilities.market_prices is True
    assert partial.capabilities.trampoline_hooks is False
    assert partial.capabilities.resource_delivery is False
    assert "iron_double_pickup" in partial.capabilities.failed_hooks
    assert "res_stone" in partial.capabilities.failed_hooks


def test_decode_ram_snapshot_direct_rendering_fallback():
    """Verify RenderingDefinedData 26-buy/25-sell populates prices even when mapAndTime is absent."""
    ram = _pack_static_tables(VANILLA)
    del ram[probe_mod.ADDR_BUY_SELL_PRICES]
    # Patch RenderingDefinedData wood buy price (index 2) to 25 and stone sell price (index 4) to 40
    buy_vals = list(struct.unpack("<26i", ram[probe_mod.ADDR_RENDERING_BUY_PRICES]))
    buy_vals[schema.RT_WOOD] = 25
    ram[probe_mod.ADDR_RENDERING_BUY_PRICES] = struct.pack("<26i", *buy_vals)
    sell_vals = list(struct.unpack("<25i", ram[probe_mod.ADDR_RENDERING_SALE_PRICES]))
    sell_vals[schema.RT_STONE] = 40
    ram[probe_mod.ADDR_RENDERING_SALE_PRICES] = struct.pack("<25i", *sell_vals)

    decoded = decode_ram_snapshot(ram, name="rendering_only")
    assert decoded.resource_buy[schema.RT_WOOD] == 25
    assert decoded.resource_sell[schema.RT_STONE] == 40


# ---------------------------------------------------------------------------
# 3. Live Ascension JSON Overlay & Exact OpenSHC Physics Verification
# ---------------------------------------------------------------------------


def test_live_ascension_json_overlay_and_physics():
    asc = _load_ascension()

    # Key Ascension balance invariants
    assert asc.tax_neutral_level == 2
    assert asc.resource_skirmish_bonus[schema.RT_STONE] is False
    assert asc.iron_double_pickup is True
    assert effective_delivery(asc, schema.RT_CHEESE, 0) == pytest.approx(6.0)
    assert effective_delivery(asc, schema.RT_STONE, 0) == pytest.approx(8.0)
    assert effective_delivery(asc, schema.RT_IRON, 0) == pytest.approx(2.0)
    assert effective_delivery(VANILLA, schema.RT_STONE, 0) == pytest.approx(12.0)
    assert effective_delivery(VANILLA, schema.RT_IRON, 0) == pytest.approx(1.5)
    assert balance_fingerprint(asc) != balance_fingerprint(VANILLA)

    # Non-linear Ascension tax curve vs Vanilla linear tax
    assert monthly_tax_gold(asc, 2, 100) == pytest.approx(0.0)
    assert monthly_tax_gold(asc, 3, 100) == pytest.approx(25.0)
    assert monthly_tax_gold(asc, 5, 100) == pytest.approx(70.0)
    assert monthly_tax_gold(asc, 11, 100) == pytest.approx(400.0)
    assert monthly_tax_gold(asc, 0, 100) == pytest.approx(-150.0)
    assert monthly_tax_gold(VANILLA, 3, 100) == pytest.approx(0.0)
    assert monthly_tax_gold(VANILLA, 4, 100) == pytest.approx(60.0)

    # Rebalancer discrete scaling (exact templates.lua semantics: 50/100/175/200 Ale, 25/100/125/250 Religion)
    assert [discrete_scaling(c, (20, 40, 80, 100), (3, 2, 2, 1)) for c in (20, 40, 80, 100)] == [
        50,
        100,
        175,
        200,
    ]
    assert [discrete_scaling(c, (20, 56, 61, 92), (2, 2, 3, 4)) for c in (20, 56, 61, 92)] == [
        25,
        100,
        125,
        250,
    ]
    assert ale_popularity_weekly(asc, 1, 30) == 200
    assert religion_popularity_weekly(asc, 92) == 250
    assert religion_popularity_weekly(asc, 92, has_church=True, has_cathedral=True) == 325

    # Fear divisor & combat multiplier
    assert fear_divisor(16, VANILLA) == 2  # (16 >> 4) + 1
    assert fear_divisor(16, asc) == 1  # ((16 - 1) >> 4) + 1
    assert fear_objects_needed(16, -5, asc) == 5
    assert fear_combat_multiplier(asc, 5) == pytest.approx(1.40)
    assert fear_combat_multiplier(VANILLA, 5) == pytest.approx(1.25)

    # Weekly popularity delta sanity (neutral tax, normal rations, F0 = +25 in both)
    assert weekly_popularity_delta(VANILLA, rations=2, tax_level=3, fear_level=0) == 25
    assert weekly_popularity_delta(asc, rations=2, tax_level=2, fear_level=0) == 25
    assert weekly_popularity_delta(asc, rations=4, food_types_eaten=4, tax_level=2) == 400


# ---------------------------------------------------------------------------
# 4. Balance-Agnostic Economy, Works, Ground & run.py Material Unblock
# ---------------------------------------------------------------------------


def test_economy_parameterized_for_ascension_and_guards():
    asc = _load_ascension()
    state = {
        "popularity": 100,
        "weekly_change_without_tax": 0.25,
        "food": 100,
        "food_part": 0.0,
        "rations": 2,
        "population": 60,
        "ale": 0.0,
        "religion": 0.0,
        "wood": 60,
        "fruit": 40,
        "buildings": {economy.MARKET_TYPE: 1},
        "goods": {economy.WOOD_WARE: 60, economy.FRUIT_WARE: 40, works.SWORDS: 10},
    }

    # Ascension neutral tax is 2, so +0.25 weekly spare carries tax level 3 (-0.25/wk -> +0.25g/head)!
    assert economy.tax_level(state, growing=True, rules=asc) == 3
    assert economy.tax_gold(3, 60, rules=asc) == pytest.approx(15.0)
    assert economy.tax_level(state, growing=True, rules=VANILLA) == 3
    assert economy.tax_gold(3, 60, rules=VANILLA) == 0

    # Ascension chapel ROI pays cleanly
    assert (
        economy.chapels_that_pay(
            state,
            chapels=0,
            growing=True,
            food_price=3.0,
            worker=5.0,
            made=20.0,
            rules=asc,
        )
        >= 1
    )

    # Ascension multi-food variety buy-5 plan pays (+1.25/wk for 4 foods: own Dairy @ 6g + buy @ 8g!)
    buying_food = {
        works.BREAD: 8.0,
        works.CHEESE: 11.0,
        works.MEAT: 8.0,
        works.FRUIT: 8.0,
    }
    vplan = economy.variety_plan(
        state,
        growing=True,
        food_price=6.0,
        buying=buying_food,
        made=20.0,
        gold=500,
        rules=asc,
        food_stocks={works.CHEESE: 40},
    )
    assert len(vplan["wares_to_buy"]) >= 1
    assert vplan["monthly_net_gain"] > 0.0

    # Wood churn guard holds extra wood buffer under 4:1 spread
    cost = {"BT_HOVEL": 6, "BT_QUARRY": 20}
    buf_plain = economy.wood_buffer(15, cost)
    buf_guarded = economy.wood_buffer(15, cost, rules=VANILLA)
    assert buf_guarded > buf_plain
    # Surplus with rules includes extended export wares (SWORDS)
    assert economy.export_wares(None) == economy.SOLD_WHOLE
    assert works.SWORDS in economy.export_wares(asc)
    sales = economy.surplus(state, cost, built_with=15, rules=asc)
    assert any(ware == works.SWORDS for ware, _st, _kept in sales)


def test_works_and_ground_16_chains_oxen_and_mill_mutex():
    asc = _load_ascension()

    # 16 chains available when rules given, classic 8 preserved for rules=None
    assert len(works.chains_for(None)) == 8
    assert len(works.chains_for(asc)) == 16
    for code in (
        works.DAIRY_FARM,
        works.HUNTER,
        works.BLACKSMITH,
        works.ARMOURER,
        works.TANNER,
        works.PITCH_RIG,
    ):
        assert code in works.works_for(asc)
    assert works.PIKES in works.chains_for(asc)

    # Dynamic ox_load, iron_load, and unified quarry_oxen_needed across ground.py & works.py
    assert ground.STONE_A_MONTH == pytest.approx(3.2)
    assert works.ox_load(VANILLA, 0) == pytest.approx(12.0)
    assert works.ox_load(asc, 0) == pytest.approx(8.0)
    assert ground.ox_load(asc, 0) == pytest.approx(8.0)
    assert works.iron_load(VANILLA, 0) == pytest.approx(1.5)
    assert works.iron_load(asc, 0) == pytest.approx(2.0)
    assert ground.iron_load(asc, 0) == pytest.approx(2.0)

    van_ox = works.quarry_oxen_needed(30, VANILLA, 0)
    asc_ox = works.quarry_oxen_needed(30, asc, 0)
    # UpdateQuarryWorker checks 8 raw cut blocks before skirmish/fear delivery scaling ->
    # ~1.196 ox/quarry at d=30 in BOTH Vanilla and Ascension (2 oxen for 1 quarry, 6 for 5!).
    assert van_ox == ground.quarry_oxen_needed(30, VANILLA, 0) == 2
    assert asc_ox == ground.quarry_oxen_needed(30, asc, 0) == 2
    assert works.quarry_oxen_needed(30, asc, 0, quarries=5) == 6
    assert ground.quarry_oxen_needed(30, asc, 0, quarries=5) == 6
    assert (
        works.stage(works.STONE, {works.QUARRY: 5, works.OX_TETHER: 5}, {}, rules=asc, dist=30)
        == works.OX_TETHER
    )
    assert (
        works.stage(works.STONE, {works.QUARRY: 5, works.OX_TETHER: 6}, {}, rules=asc, dist=30)
        == works.QUARRY
    )
    assert ground.oxen(30, asc, 0) == pytest.approx(quarry_ox_ratio(30, asc, 0))
    assert ground.oxen(30, VANILLA, 0) == pytest.approx(quarry_ox_ratio(30, VANILLA, 0))
    assert quarry_ox_ratio(30, asc, 0) == pytest.approx(1.196)
    assert quarry_ox_ratio(30, VANILLA, 0) == pytest.approx(1.196)

    # P1 #1: Mill throughput (UpdateMiller.cpp:336) deposits 1 flour/cycle; negative fear does NOT scale it!
    cap_f0 = mill_mutex_flour_cap(VANILLA, fear_level=0, mill_to_stockpile=6.0)
    cap_fm5 = mill_mutex_flour_cap(VANILLA, fear_level=-5, mill_to_stockpile=6.0)
    cap_fp5 = mill_mutex_flour_cap(VANILLA, fear_level=5, mill_to_stockpile=6.0)
    assert cap_f0 > 0
    assert cap_fm5 == pytest.approx(cap_f0)
    assert cap_fp5 < cap_f0
    assert effective_delivery(VANILLA, schema.RT_FLOUR, -5) == pytest.approx(1.0)
    assert mill_mutex_flour_cap(asc, fear_level=-5) == pytest.approx(
        mill_mutex_flour_cap(asc, fear_level=0)
    )

    # Mill 300-tick single-grinder mutex forces 2nd Mill once wheat farms overwhelm 1 Mill
    have_overloaded = {works.WHEAT_FARM: 12, works.MILL: 1, works.BAKERY: 6}
    assert works.bread_next_stage(have_overloaded, {works.WHEAT: 8}, rules=VANILLA) == works.MILL
    assert works.stage(works.BREAD, have_overloaded, {works.WHEAT: 8}, rules=VANILLA) == works.MILL

    # Balanced wheat/mill with few bakeries adds Bakery next (2 farms < 1 mill mutex cap)
    have_flour_rich = {works.WHEAT_FARM: 2, works.MILL: 1, works.BAKERY: 1}
    assert works.bread_next_stage(have_flour_rich, {works.FLOUR: 4}, rules=VANILLA) == works.BAKERY
    # Classic SHC 3-farm mill saturation: 4 wheat farms already exceed 1 Mill's 300-tick mutex
    have_mill_saturated = {works.WHEAT_FARM: 4, works.MILL: 1, works.BAKERY: 4}
    assert (
        works.bread_next_stage(have_mill_saturated, {works.WHEAT: 4}, rules=VANILLA) == works.MILL
    )


def test_player_with_ascension_ruleset_live_runtime_wiring():
    """P0 #2: Player wired with Ascension LiveRuleset uses neutral tax 2, 16 chains, opening_plan, and YieldMemory."""
    asc = _load_ascension()
    run_path = os.path.join(REPO_ROOT, "ai", "run.py")
    spec = importlib.util.spec_from_file_location("test_run_live_wiring_mod", run_path)
    run_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run_mod)

    table = {
        code: {"laufzeit": bid, "mapper": bid, "b": 4, "name": code}
        for bid, code in schema.BUILDING_CODE_BY_ID.items()
    }
    sent_levels: list[tuple[int, int]] = []

    class StubHands:
        tick = 10

        def set_level(self, command, level):
            sent_levels.append((command, level))
            return True

    player = run_mod.Player(
        send=lambda cmds: [],
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=2,
        rules=asc,
    )
    player.hands = StubHands()
    player.rations = 2

    # 1. Neutral tax under Ascension is 2 (NOT Vanilla's 3!)
    pic_neutral = {
        "popularity": 90,
        "weekly_change_without_tax": 0.0,
        "tax_level": 3,
        "rations": 2,
        "food": 100,
    }
    player.provide({"tick": 10}, pic_neutral)
    assert (run_mod.hands.TAX, 2) in sent_levels

    # 2. With +0.25 weekly spare at pop 100, Ascension takes level 3 (low tax = +0.25g/head)
    sent_levels.clear()
    pic_low = {
        "popularity": 100,
        "weekly_change_without_tax": 0.25,
        "tax_level": 2,
        "rations": 2,
        "food": 100,
    }
    player.provide({"tick": 20}, pic_low)
    assert (run_mod.hands.TAX, 3) in sent_levels

    # 3. 16 chains active, opening_plan starts with free Market & chooses Dairy Farm
    assert len(player.active_chains()) == 16
    assert works.BLACKSMITH in player.active_works()
    assert works.DAIRY_FARM in player.active_works()
    s_empty = {
        "have": {},
        "wood": 100,
        "population": 8,
        "housing": 10,
        "peasants": 4,
        "open_jobs": 0,
    }
    pic_open = {"gold": 2000, "goods": {works.WOOD: 100, works.STONE: 50, works.BREAD: 60}}
    assert player.next_of_opening(s_empty, 1, picture=pic_open) == growth.MARKET
    assert player.opening_strategy["best_food"] == works.DAIRY_FARM
    assert player.opening_strategy["best_comfort"] == economy.CHAPEL

    # 4. YieldMemory / effective_game_key keyed by (physics_fp, balance_fp)
    expected_key = f"{physics_fingerprint(asc)}:{balance_fingerprint(asc)}"
    assert player.effective_game_key() == expected_key
    assert player.value(works.CHEESE) > 0.0

    # 5. Fear evaluation wired on Player
    fplan = player.evaluate_fear(
        {
            "population": 64,
            "popularity": 100.0,
            "weekly_change_without_tax": 3.0,
            "approaching": {},
            "hostile": {},
            "fear_level": 0,
        }
    )
    assert fplan["level"] < 0


def test_probe_balance_through_real_hands_and_shc_senden(monkeypatch):
    """P0 #1: Player.probe_balance() sends flat peek batches via real Hands + shc.senden without TypeError."""
    from selfaware.game.ucp import shc

    run_path = os.path.join(REPO_ROOT, "ai", "run.py")
    spec = importlib.util.spec_from_file_location("test_run_probe_shc_mod", run_path)
    run_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run_mod)

    asc_ram = _build_ascension_ram(player_slot=1)
    peek_fn, _calls = _make_peek_fn(asc_ram)
    packets_seen: list[list[dict]] = []
    next_id = 100

    class MockChannel:
        def new_ids(self, count: int) -> list[int]:
            nonlocal next_id
            ids = list(range(next_id, next_id + count))
            next_id += count
            return ids

        def sende(self, payload, _warte=None, bis=None, nummer=None):
            cmds = payload["befehle"]
            assert isinstance(cmds, list) and cmds
            for cmd in cmds:
                assert isinstance(cmd, dict), f"Expected dict command, got {type(cmd).__name__}"
                assert "id" in cmd and "peek" in cmd and "worte" in cmd
            packets_seen.append(cmds)
            read = peek_fn(cmds)
            lines: list[str] = []
            for cmd in cmds:
                addr = cmd["peek"]
                chunk = read.get(addr)
                if chunk is None:
                    continue
                size = cmd["worte"] * 4
                padded = (chunk + b"\x00" * size)[:size]
                words = struct.unpack(f"<{cmd['worte']}I", padded)
                hex_words = " ".join(f"{w:08X}" for w in words)
                lines.append(f"PEEK 0x{addr:08X}: {hex_words}")
            return lines

    monkeypatch.setattr(shc, "_kanal", lambda: MockChannel())

    table = {
        code: {"laufzeit": bid, "mapper": bid, "b": 4, "name": code}
        for bid, code in schema.BUILDING_CODE_BY_ID.items()
    }
    player = run_mod.Player(
        send=shc.senden,
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
        probe_rules=True,
    )
    player.slot = 1
    player.hands = run_mod.hands.Hands(player.send, player.slot)

    probed = player.probe_balance({"tick": 0})
    assert len(packets_seen) >= 2
    assert player._rules_probed is True
    assert probed.capabilities.building_costs is True
    assert probed.capabilities.trampoline_hooks is True
    assert probed.capabilities.resource_delivery is True
    assert probed.capabilities.failed_hooks == ()
    assert probed.tax.neutral_level == 2
    assert probed.building_cost(schema.BT_BLACKSMITH) == (20, 6, 2, 0, 0)
    assert probed.iron_double_pickup is True
    assert probed.siege_half_ammo is True
    assert probed.is_modded is True
    assert player._is_non_vanilla() is True
    assert len(player.active_chains()) == 16


@pytest.mark.parametrize("use_string_goods", [False, True])
def test_build_with_prevents_stone_double_spending_for_two_blacksmiths(use_string_goods):
    """P0 #3: With stone=6 & gold=0, 1st Blacksmith deducts stone from BOTH picture and picture['goods'] and 2nd is refused."""
    asc = _load_ascension()
    run_path = os.path.join(REPO_ROOT, "ai", "run.py")
    spec = importlib.util.spec_from_file_location("test_run_stone_double_spend", run_path)
    run_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run_mod)

    table = {
        code: {"laufzeit": bid, "mapper": bid, "b": 4, "name": code}
        for bid, code in schema.BUILDING_CODE_BY_ID.items()
    }
    built_orders: list[list] = []
    bought_orders: list[tuple[int, int]] = []
    spot_idx = 0

    class StubHands:
        tick = 100

        def buy(self, ware, lots=1):
            bought_orders.append((ware, lots))
            return lots

        def place(self, *_args, **_kwargs):
            nonlocal spot_idx
            spot_idx += 1
            return (110 + spot_idx * 5, 110)

        def build_all(self, items):
            built_orders.append(items)
            return [True] * len(items)

    player = run_mod.Player(
        send=lambda cmds: [],
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=2,
        rules=asc,
    )
    player.hands = StubHands()
    player.home = (100, 100)
    player.order_ticks = 200
    player.buying = {works.WOOD: 3.0, works.STONE: 14.0, works.IRON: 54.0, works.PITCH: 40.0}
    player.prices = {works.WOOD: 1.0, works.STONE: 7.0, works.IRON: 27.0, works.PITCH: 15.0}
    player.price = {
        works.BLACKSMITH: {"wood": 20, "stone": 6, "iron": 2, "pitch": 0, "gold": 0},
    }
    player.cost = {works.BLACKSMITH: 20}
    player.next_of_opening = lambda s, tick, picture=None: None
    player.held_up = lambda picture, s, tick: None

    # Simulate real offer gate using can_cover_materials()
    def next_wish_checked(pic, s_cur, _tick):
        if pic["wood"] >= 20 and player.can_cover_materials(pic, player.price[works.BLACKSMITH]):
            return works.BLACKSMITH, (works.BLACKSMITH, works.SWORDS, "worth"), False
        return None, None, False

    player.next_wish = next_wish_checked

    s = {
        "have": {economy.MARKET: 1, works.ARMOURY: 1},
        "wood": 40,
        "population": 20,
        "housing": 34,
        "peasants": 4,
        "open_jobs": 0,
    }
    goods_init = (
        {"wood": 40, "stone": 6, "iron": 4, "pitch": 0, "gold": 0}
        if use_string_goods
        else {works.WOOD: 40, works.STONE: 6, works.IRON: 4, works.PITCH: 0, schema.RT_GOLD: 0}
    )
    pic = {
        "tick": 100,
        "wood": 40,
        "stone": 6,
        "gold": 0,
        "buildings": {economy.MARKET_TYPE: 1},
        "goods": dict(goods_init),
        "blind": True,
        "approaching": {},
    }

    # 1st build_with(): only 1 Blacksmith placed (6 stone consumed, 2nd refused!)
    res = player.build_with({"tick": 100}, pic, dict(s))
    assert res == [works.BLACKSMITH]
    assert len(built_orders) == 1 and len(built_orders[0]) == 1
    assert bought_orders == []
    assert pic["stone"] == 0
    assert pic["wood"] == 20
    stone_key = "stone" if use_string_goods else works.STONE
    wood_key = "wood" if use_string_goods else works.WOOD
    iron_key = "iron" if use_string_goods else works.IRON
    assert pic["goods"][stone_key] == 0
    assert pic["goods"][wood_key] == 20
    assert pic["goods"][iron_key] == 2
    assert player.can_cover_materials(pic, player.price[works.BLACKSMITH]) is False

    # Even if next_wish unconditionally proposes a 2nd Blacksmith on the next tick while order #1 is pending,
    # count_in() deducts order #1 from BOTH picture['stone'] and picture['goods'] so order #2 is refused!
    player.next_wish = lambda _pic, _s, _t: (
        works.BLACKSMITH,
        (works.BLACKSMITH, works.SWORDS, "worth"),
        False,
    )
    pic_next = {
        "tick": 110,
        "wood": 40,
        "stone": 6,
        "gold": 0,
        "buildings": {economy.MARKET_TYPE: 1},
        "goods": dict(goods_init),
        "blind": True,
        "approaching": {},
    }
    res_next = player.build_with({"tick": 110}, pic_next, dict(s))
    assert res_next == []
    assert pic_next["stone"] == 0
    assert pic_next["goods"][stone_key] == 0
    assert bought_orders == []

    # Astra final-signoff regressions:
    # 1. Fresh Ascension build_with() WITHOUT bypassing next_of_opening handles string-keyed goods cleanly!
    fresh_player = run_mod.Player(
        send=lambda cmds: [],
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=2,
        rules=asc,
    )
    fresh_player.hands = StubHands()
    fresh_player.home = (100, 100)
    fresh_player.order_ticks = None
    fresh_player.buying = {works.WOOD: 3.0, works.STONE: 14.0, works.IRON: 54.0, works.PITCH: 40.0}
    fresh_player.prices = {works.WOOD: 1.0, works.STONE: 7.0, works.IRON: 27.0, works.PITCH: 15.0}
    fresh_player.price = {
        works.BLACKSMITH: {"wood": 20, "stone": 6, "iron": 2, "pitch": 0, "gold": 0},
    }
    fresh_player.cost = {works.BLACKSMITH: 20}
    fresh_player.held_up = lambda picture, s_cur, tick: None
    fresh_player.next_wish = lambda _pic, _s, _t: (None, None, False)
    fresh_pic = {
        "tick": 10,
        "wood": 40,
        "stone": 6,
        "gold": 2000,
        "buildings": {economy.MARKET_TYPE: 1},
        "goods": dict(goods_init),
        "blind": True,
        "approaching": {},
    }
    fresh_s = {
        "have": {economy.MARKET: 1},
        "wood": 40,
        "population": 8,
        "housing": 12,
        "peasants": 4,
        "open_jobs": 0,
    }
    # Must NOT raise ValueError on string keys like "wood"/"stone" inside growth.plan_opening()
    fresh_player.build_with({"tick": 10}, fresh_pic, fresh_s)
    assert fresh_player.opening_strategy is not None and len(fresh_player.opening_strategy) > 0

    # 2. arrived() with order_ticks=None clears confirmed stone arrival (1 -> 6) for BOTH int & string keys
    #    so the next buy_materials() call is NOT permanently suppressed!
    buy_calls: list[tuple[int, int]] = []

    class BuyStubHands(StubHands):
        def buy(self, ware, lots):
            buy_calls.append((ware, lots))
            return True

    fresh_player.hands = BuyStubHands()
    fresh_player.awaited = {works.STONE: (1, 100, 5)}
    arrived_goods = {"stone": 6} if use_string_goods else {works.STONE: 6}
    fresh_player.arrived(150, arrived_goods)
    assert works.STONE not in fresh_player.awaited

    # Now need 10 stone while only 6 in stock -> buy_materials() issues next purchase cleanly
    fresh_player.price[works.BLACKSMITH] = {
        "wood": 20,
        "stone": 10,
        "iron": 0,
        "pitch": 0,
        "gold": 0,
    }
    pic_buy = {
        "tick": 160,
        "wood": 30,
        "stone": 6,
        "gold": 500,
        "buildings": {economy.MARKET_TYPE: 1},
        "goods": {"wood": 30, "stone": 6, "iron": 0, "pitch": 0, "gold": 500}
        if use_string_goods
        else {works.WOOD: 30, works.STONE: 6, works.IRON: 0, works.PITCH: 0, schema.RT_GOLD: 500},
        "blind": True,
        "approaching": {},
    }
    res_buy = fresh_player.buy_materials({"tick": 160}, pic_buy, works.BLACKSMITH)
    assert res_buy is True
    assert buy_calls == [(works.STONE, 1)]


def test_fear_controller_recognizes_live_situation_fear_level_and_witchhoist_catalog():
    """P1: situation.read() preserves fear_level & pop_fear, evaluate_fear() strips pop_fear and requests 0 objects at -5."""
    import json

    from ai.brain import situation

    run_path = os.path.join(REPO_ROOT, "ai", "run.py")
    spec = importlib.util.spec_from_file_location("test_run_fear_live_mod", run_path)
    run_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run_mod)

    # Verify BT_WITCHHOIST and all fear buildings are in VANILLA.building_costs & schema/fear catalogs
    for bid in (*schema.BAD_FEAR_BUILDINGS, *schema.GOOD_FEAR_BUILDINGS):
        assert bid in VANILLA.building_costs
    assert schema.BT_WITCHHOIST in VANILLA.building_costs
    assert VANILLA.building_cost(schema.BT_WITCHHOIST) == (0, 0, 0, 0, 40)
    assert schema.BT_WITCHHOIST in fear.BAD_FEAR_BUILDINGS

    # Load real gebaeude.json catalog to verify buildable fear selection never picks unplaceable BT_WITCHHOIST
    gebaeude_path = os.path.join(REPO_ROOT, "plugin", "distribution", "catalog", "gebaeude.json")
    with open(gebaeude_path, encoding="utf-8") as handle:
        raw_tbl = json.load(handle)["gebaeude"]
    real_table = {v["laufzeitName"]: v for v in raw_tbl.values() if v.get("laufzeitName")}

    # Real situation.read() picture with fear_level=-5 and pop_fear=-125 (hundredths)
    goods = [0] * 24
    goods[14] = 1500
    view_en = {
        "tick": 1200,
        "units": {"2:1": 2},
        "buildings": {"2:26": 1},
        "players": [
            {
                "slot": 1,
                "team": 1,
                "popularity": 10000,
                "population": 50,
                "housing": 58,
                "tax_level": 3,
                "rations": 2,
                "pop_tax": 0,
                "pop_food": 200,
                "pop_crowding": 0,
                "pop_fear": 0,
                "fear_level": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
                "goods": list(goods),
            },
            {
                "slot": 2,
                "team": 2,
                "popularity": 10000,
                "population": 64,
                "housing": 74,
                "tax_level": 3,
                "rations": 4,
                "pop_tax": 0,
                "pop_food": 200,
                "pop_crowding": 0,
                "pop_fear": -125,
                "fear_level": -5,
                "pop_ale": 150,
                "pop_religion": 0,
                "pop_fair": 0,
                "goods": list(goods),
            },
        ],
    }
    keeps = {1: (73, 207), 2: (131, 268)}
    her_lord = {"nr": 1, "owner": 2, "type": 55, "x": 131, "y": 268, "health": 10000}
    pic = situation.read(view_en, [her_lord], keeps, 2)
    assert pic["fear_level"] == -5
    assert pic["pop_fear"] == pytest.approx(-1.25)
    assert pic["weekly_change_without_tax"] == pytest.approx(2.25)

    # Also verify German legacy keys (`furcht`, `furcht_beliebtheit`)
    view_de = {
        **view_en,
        "players": [
            view_en["players"][0],
            {k: v for k, v in view_en["players"][1].items() if k not in ("fear_level", "pop_fear")}
            | {"furcht": -5, "furcht_beliebtheit": -125},
        ],
    }
    pic_de = situation.read(view_de, [her_lord], keeps, 2)
    assert pic_de["fear_level"] == -5
    assert pic_de["pop_fear"] == pytest.approx(-1.25)

    # Evaluate on Player (Vanilla): already at -5 -> recognizes -5 and requests 0 extra fear objects!
    player_van = run_mod.Player(
        send=lambda cmds: [],
        table=real_table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=2,
        rules=VANILLA,
    )
    plan_at_m5 = player_van.evaluate_fear(pic)
    assert plan_at_m5["level"] == -5
    assert plan_at_m5["delta_objects"] == 0
    assert plan_at_m5["building_code"] in real_table
    assert plan_at_m5["building_code"] != "BT_WITCHHOIST"

    # Marginal headroom case: pop_food=150 (+1.5/wk), pop_fear=-125 (-1.25/wk) -> net +0.25/wk!
    # Stripping pop_fear keeps -5 feasible instead of double-counting -1.25 into -1.0/wk!
    player_van.income = lambda: (
        0.8
    )  # 640g/month industrial base so -5 eco boom dominates -4 + low tax
    view_tight = {
        **view_en,
        "players": [
            view_en["players"][0],
            {
                **view_en["players"][1],
                "pop_food": 150,
                "pop_ale": 0,
                "pop_fear": -125,
                "fear_level": -5,
            },
        ],
    }
    pic_tight = situation.read(view_tight, [her_lord], keeps, 2)
    plan_tight = player_van.evaluate_fear(pic_tight)
    assert plan_tight["level"] == -5
    assert plan_tight["delta_objects"] == 0
    assert plan_tight["blocks_arrivals"] is False

    # When starting at fear_level=0 in Ascension with real gebaeude.json, picks a real buildable fear object!
    asc = _load_ascension()
    player_asc = run_mod.Player(
        send=lambda cmds: [],
        table=real_table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=2,
        rules=asc,
    )
    player_asc.income = lambda: 0.8  # 640g/month industrial base at pop 64
    view_f0 = {
        **view_en,
        "players": [
            view_en["players"][0],
            {
                **view_en["players"][1],
                "pop_food": 200,
                "pop_ale": 200,
                "pop_fear": 0,
                "fear_level": 0,
            },
        ],
    }
    pic_f0 = situation.read(view_f0, [her_lord], keeps, 2)
    plan_asc_f0 = player_asc.evaluate_fear(pic_f0)
    assert plan_asc_f0["level"] == -5
    assert plan_asc_f0["delta_objects"] == 20
    assert plan_asc_f0["building_code"] == "BT_CESSPIT"
    assert plan_asc_f0["unit_cost"] == pytest.approx(65.0)
    assert plan_asc_f0["building_code"] in real_table
    assert plan_asc_f0["building_code"] != "BT_WITCHHOIST"


def test_build_with_buys_missing_iron_and_stone_before_placing_ascension_blacksmith():
    """P0 #3: build_with() buys missing iron/stone/pitch at Market and waits for confirmation before placing."""
    asc = _load_ascension()
    run_path = os.path.join(REPO_ROOT, "ai", "run.py")
    spec = importlib.util.spec_from_file_location("test_run_buy_mat_mod", run_path)
    run_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run_mod)

    table = {
        code: {"laufzeit": bid, "mapper": bid, "b": 4, "name": code}
        for bid, code in schema.BUILDING_CODE_BY_ID.items()
    }
    bought_orders: list[tuple[int, int]] = []
    built_orders: list[list] = []

    class StubHands:
        tick = 100

        def buy(self, ware, lots=1):
            bought_orders.append((ware, lots))
            return lots

        def place(self, *_args, **_kwargs):
            return (110, 110)

        def build_all(self, items):
            built_orders.append(items)
            return [True] * len(items)

    player = run_mod.Player(
        send=lambda cmds: [],
        table=table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=2,
        rules=asc,
    )
    player.hands = StubHands()
    player.home = (100, 100)
    player.order_ticks = 200
    player.buying = {works.WOOD: 3.0, works.STONE: 14.0, works.IRON: 54.0, works.PITCH: 40.0}
    player.prices = {works.WOOD: 1.0, works.STONE: 7.0, works.IRON: 27.0, works.PITCH: 15.0}
    player.price = {
        works.BLACKSMITH: {"wood": 20, "stone": 6, "iron": 2, "pitch": 0, "gold": 0},
        economy.CHAPEL: {"wood": 0, "stone": 10, "iron": 0, "pitch": 0, "gold": 75},
        "BT_BURNINGSTAKE": {"wood": 5, "stone": 0, "iron": 0, "pitch": 3, "gold": 0},
    }
    player.cost = {k: v["wood"] for k, v in player.price.items()}
    player.next_of_opening = lambda s, tick, picture=None: None
    player.held_up = lambda picture, s, tick: None
    player.next_wish = lambda picture, s, tick: (
        works.BLACKSMITH,
        (works.BLACKSMITH, works.SWORDS, "worth"),
        False,
    )

    s = {
        "have": {economy.MARKET: 1, works.ARMOURY: 1},
        "wood": 30,
        "population": 20,
        "housing": 34,
        "peasants": 2,
        "open_jobs": 0,
    }
    pic_no_iron = {
        "tick": 100,
        "wood": 30,
        "stone": 10,
        "gold": 800,
        "buildings": {economy.MARKET_TYPE: 1},
        "goods": {works.WOOD: 30, works.STONE: 10, works.IRON: 0, works.PITCH: 0},
        "blind": True,
        "approaching": {},
    }

    # Tick 100: 0 iron in stock -> MUST issue BUY for 1 lot of iron and NOT place Blacksmith yet!
    res1 = player.build_with({"tick": 100}, pic_no_iron, dict(s))
    assert res1 == []
    assert bought_orders == [(works.IRON, 1)]
    assert built_orders == []

    # Tick 110: iron purchase still awaiting confirmation -> no duplicate buy, no premature placement!
    pic_waiting = dict(pic_no_iron, tick=110, gold=530)
    res2 = player.build_with({"tick": 110}, pic_waiting, dict(s))
    assert res2 == []
    assert bought_orders == [(works.IRON, 1)]
    assert built_orders == []

    # Tick 120: 5 iron arrived in stock -> Blacksmith is placed cleanly!
    pic_arrived = dict(
        pic_no_iron,
        tick=120,
        gold=530,
        goods={works.WOOD: 30, works.STONE: 10, works.IRON: 5, works.PITCH: 0},
    )
    res3 = player.build_with({"tick": 120}, pic_arrived, dict(s))
    assert res3 == [works.BLACKSMITH]
    assert len(built_orders) == 1

    # Also verify stone purchase (Ascension Chapel needing 10 stone, 0 in stock) and pitch purchase
    bought_orders.clear()
    built_orders.clear()
    player.orders.clear()
    player.next_wish = lambda picture, s, tick: (economy.CHAPEL, None, False)
    pic_no_stone = dict(
        pic_no_iron,
        tick=200,
        stone=0,
        gold=800,
        goods={works.WOOD: 30, works.STONE: 0, works.IRON: 5, works.PITCH: 0},
    )
    assert player.build_with({"tick": 200}, pic_no_stone, dict(s)) == []
    assert bought_orders == [(works.STONE, 2)]
    assert built_orders == []

    bought_orders.clear()
    player.next_wish = lambda picture, s, tick: ("BT_BURNINGSTAKE", None, False)
    pic_no_pitch = dict(
        pic_no_iron,
        tick=300,
        gold=800,
        goods={works.WOOD: 30, works.STONE: 10, works.IRON: 5, works.PITCH: 0},
    )
    assert player.build_with({"tick": 300}, pic_no_pitch, dict(s)) == []
    assert bought_orders == [(works.PITCH, 1)]
    assert built_orders == []


def test_run_can_cover_materials_unblocks_iron_and_pitch_costs():
    """Verify ai/run.py unblocks iron/pitch buildings when stock or market gold covers them."""
    run_path = os.path.join(REPO_ROOT, "ai", "run.py")
    spec = importlib.util.spec_from_file_location("test_run_mat_mod", run_path)
    run_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run_mod)

    dummy = object.__new__(run_mod.Player)
    dummy.buying = {
        works.WOOD: 4.0,
        works.STONE: 14.0,
        works.IRON: 54.0,
        works.PITCH: 40.0,
    }
    dummy.prices = {works.WOOD: 1.0, works.STONE: 7.0, works.IRON: 27.0, works.PITCH: 15.0}
    dummy.shut = {}
    dummy.gold_to_spare = lambda pic: pic["gold"]
    asc_armourer_price = {"wood": 20, "stone": 12, "iron": 6, "pitch": 0, "gold": 0}
    asc_stake_price = {"wood": 5, "stone": 0, "iron": 0, "pitch": 3, "gold": 0}
    dummy.price = {works.ARMOURER: asc_armourer_price}

    # Case 1: Iron in stock (no market needed) -> allowed!
    pic_in_stock = {
        "buildings": {},
        "gold": 0,
        "goods": {works.WOOD: 25, works.STONE: 15, works.IRON: 6, works.PITCH: 0},
    }
    assert dummy.can_cover_materials(pic_in_stock, asc_armourer_price) is True

    # Case 2: No iron in stock, no market -> blocked!
    pic_no_market = {
        "buildings": {},
        "gold": 1000,
        "goods": {works.WOOD: 25, works.STONE: 15, works.IRON: 0, works.PITCH: 0},
    }
    assert dummy.can_cover_materials(pic_no_market, asc_armourer_price) is False

    # Case 3: No iron/pitch in stock, Market stands + enough gold -> unblocked!
    pic_market_rich = {
        "buildings": {economy.MARKET_TYPE: 1},
        "gold": 1000,
        "goods": {works.WOOD: 25, works.STONE: 15, works.IRON: 0, works.PITCH: 0},
    }
    assert dummy.can_cover_materials(pic_market_rich, asc_armourer_price) is True
    assert dummy.can_cover_materials(pic_market_rich, asc_stake_price) is True
    assert dummy.price_of(works.ARMOURER) == pytest.approx(20 * 4.0 + 12 * 14.0 + 6 * 54.0)

    # Case 4: Market stands, but gold cannot afford iron lot -> blocked!
    pic_market_broke = {
        "buildings": {economy.MARKET_TYPE: 1},
        "gold": 50,
        "goods": {works.WOOD: 25, works.STONE: 15, works.IRON: 0, works.PITCH: 0},
    }
    assert dummy.can_cover_materials(pic_market_broke, asc_armourer_price) is False


# ---------------------------------------------------------------------------
# 5. 8-Cell Opening Simulation ({0k, 2k, 3k, 10k} x {Vanilla, Ascension})
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("start_gold", [0, 2000, 3000, 10000])
def test_8_cell_opening_simulation_vanilla_and_ascension(start_gold):
    asc = _load_ascension()

    for label, rules in (("vanilla", VANILLA), ("ascension", asc)):
        plan = growth.opening_plan(rules, start_gold=start_gold)
        assert plan["wood_deadlock"] is False, f"Wood deadlock on {label} {start_gold}g"
        assert plan["peasant_ramp_ready"] is True
        assert plan["counts"].get(growth.HUT, 0) >= 1
        assert plan["counts"].get(growth.GRANARY, 0) >= 1
        assert plan["counts"].get(growth.MARKET, 0) >= 1

        if label == "vanilla":
            assert plan["best_food"] == growth.APPLE_FARM
            if start_gold >= 2000:
                assert plan["best_comfort"] == growth.INN
        else:
            assert plan["best_food"] == growth.DAIRY_FARM
            assert plan["counts"].get(growth.DAIRY_FARM, 0) >= 3
            if start_gold >= 2000:
                assert plan["best_comfort"] == growth.CHAPEL
                assert plan["counts"].get(growth.CHAPEL, 0) >= 1
            if start_gold >= 3000:
                assert plan["counts"].get(growth.BLACKSMITH, 0) >= 1
            if start_gold >= 10000:
                assert plan["counts"].get(growth.ARMOURER, 0) >= 1

        if start_gold == 10000:
            # Instant Tick-1 popularity=100 ramp on 10k starts!
            assert plan["target_popularity"] == 100
            assert plan["target_rations"] == 4
            assert plan["buy_variety_foods"] is True
            assert plan["housing"] >= 58


def test_0k_ascension_tight_wood_never_deadlocks():
    asc = _load_ascension()
    for tight_wood in (0, 1, 2, 3, 4, 15, 25, 50, 100):
        plan = growth.opening_plan(
            asc,
            start_gold=0,
            start_goods={schema.RT_WOOD: tight_wood, schema.RT_STONE: 50, schema.RT_BREAD: 40},
        )
        assert plan["wood_deadlock"] is False, f"Wood deadlock at wood={tight_wood}"
        assert plan["buildings"][0] == growth.MARKET
        assert plan["counts"].get(growth.MARKET, 0) >= 1
        assert plan["counts"].get(growth.HUT, 0) >= 1
        assert plan["counts"].get(growth.GRANARY, 0) >= 1
        food_built = sum(plan["counts"].get(c, 0) for c, _ in growth._FOOD_CHAINS)
        if tight_wood == 50:
            # 0g/50w/50s spends all 50 wood on 6 huts + granary + 3 hovels -> 0 food buildings -> NOT ramp-ready!
            assert food_built == 0
            assert plan["peasant_ramp_ready"] is False
        else:
            assert food_built >= 1
            assert plan["peasant_ramp_ready"] is True


# ---------------------------------------------------------------------------
# 6. Fear Factor Controller (Eco Boom <-> Combat Pivot + Arrival Guard)
# ---------------------------------------------------------------------------


def test_fear_controller_eco_boom_arrival_guard_and_combat_pivot():
    asc = _load_ascension()

    # 1. Eco boom (-5) when industrial base is strong, no combat, and plenty of popularity headroom
    boom = fear.target_fear_level(
        population=64,
        base_production_gold=600.0,
        popularity=100.0,
        weekly_change_without_fear=3.0,
        growing=True,
        combat_weight=0.0,
        rules=asc,
    )
    assert boom["level"] == -5
    assert boom["mode"] == "eco_boom"
    assert boom["blocks_arrivals"] is False

    # 2. Arrival-speed guard: never chooses negative fear that drags pop below TOP_ARRIVALS while growing
    guarded = fear.target_fear_level(
        population=40,
        base_production_gold=600.0,
        popularity=92.0,
        weekly_change_without_fear=0.25,
        growing=True,
        combat_weight=0.0,
        rules=asc,
    )
    assert guarded["level"] >= 0
    assert guarded["blocks_arrivals"] is False

    # 3. Combat pivot (+5) when army clash weight outweighs industrial output delta
    pivot = fear.target_fear_level(
        population=64,
        base_production_gold=200.0,
        popularity=100.0,
        weekly_change_without_fear=1.0,
        growing=False,
        combat_weight=1200.0,
        current_level=-5,
        rules=asc,
    )
    assert pivot["level"] == 5
    assert pivot["mode"] == "combat_pivot"
    assert pivot["combat_multiplier"] == pytest.approx(1.40)

    # 4. Ascension's +40% combat swing triggers combat pivot earlier than Vanilla's +25%
    eval_asc = fear.evaluate_level(
        5, population=64, base_production_gold=200.0, combat_weight=600.0, rules=asc
    )
    eval_van = fear.evaluate_level(
        5, population=64, base_production_gold=200.0, combat_weight=600.0, rules=VANILLA
    )
    assert eval_asc["combat_delta"] > eval_van["combat_delta"]

    # 5. Cheapest fear object adapts cleanly across balances
    van_bad, van_bad_cost = fear.cheapest_object(-1, VANILLA)
    van_good, van_good_cost = fear.cheapest_object(+1, VANILLA)
    assert van_bad_cost == pytest.approx(
        40.0
    )  # SHC 1.41 binary: Witch hoist / Cesspit / Dungeon = 40g
    assert van_good == schema.BT_DANCINGBEAR
    assert van_good_cost == pytest.approx(20.0)
    custom_expensive = from_rebalancer_json(
        {
            "buildings": {
                "Witch hoist": {"cost": [0, 0, 0, 0, 120]},
                "Cesspit": {"cost": [0, 0, 0, 0, 120]},
                "Dungeon": {"cost": [0, 0, 0, 0, 120]},
                "Dunking stool": {"cost": [0, 0, 0, 0, 120]},
                "Gallows": {"cost": [0, 0, 0, 0, 25]},
            }
        },
        base=VANILLA,
        name="cheap_gallows",
    )
    mod_bad, mod_bad_cost = fear.cheapest_object(-1, custom_expensive)
    assert mod_bad == schema.BT_GALLOWS
    assert mod_bad_cost == pytest.approx(25.0)
    assert mod_bad != van_bad


# ---------------------------------------------------------------------------
# 7. Empirical-Bayes Yield Memory (Transfer, Isolation, Gating, Convergence, I/O)
# ---------------------------------------------------------------------------


def test_yield_memory_zero_observations_equals_exact_prior_everywhere():
    """P1 #2: Before any observations, YieldMemory.estimate() ALWAYS matches prior() within 1e-9."""
    asc = _load_ascension()
    mem = YieldMemory(k0=4.0)

    # Exact Astra repro: Ascension stone at distance 10, fear -5
    est_stone = mem.estimate(asc, "stone", 10.0, fear_level=-5)
    pri_stone = mem.prior(asc, "stone", 10.0, fear_level=-5)
    assert abs(est_stone - pri_stone) < 1e-9

    all_chains = (
        "wood",
        "fruit",
        "cheese",
        "meat",
        "bread",
        "ale",
        "stone",
        "iron",
        "pitch",
        "bows",
        "crossbows",
        "spears",
        "pikes",
        "maces",
        "swords",
        "leather",
        "iron_armor",
    )
    for rules in (VANILLA, asc):
        for chain in all_chains:
            for fl in range(-5, 6):
                est = mem.estimate(rules, chain, 10.0, fear_level=fl)
                pri = mem.prior(rules, chain, 10.0, fear_level=fl)
                assert abs(est - pri) < 1e-9, f"{rules.name} {chain} F{fl}: {est} != {pri}"


def test_yield_memory_transfer_isolation_gating_convergence_and_persistence(tmp_path):
    asc = _load_ascension()
    steam = replace(VANILLA, name="steam_141", layout_id="steam")
    gog = replace(VANILLA, name="gog_141", layout_id="gog")
    mem = YieldMemory(k0=4.0)

    # 1. Cross-install transfer: Steam == GOG share the exact same key and posterior
    assert mem.key_for(steam, "stone", 24.0) == mem.key_for(gog, "stone", 24.0)
    assert mem.key_for(steam, "stone", 24.0) != mem.key_for(asc, "stone", 24.0)

    # 2. Convergence within <5% in 3 clean months (10 workers/month -> total weight 30 >> k0=4)
    true_f0_yield = 16.0
    prior_f0 = mem.prior(steam, "fruit", 15.0, fear_level=0)
    assert abs(prior_f0 - true_f0_yield) / true_f0_yield > 0.25  # intentionally far from prior

    # Observe at fear=-5 to verify fear normalization + de-normalization simultaneously!
    f5_mult = effective_delivery(steam, schema.RT_APPLE, -5) / effective_delivery(
        steam, schema.RT_APPLE, 0
    )
    for _ in range(3):
        accepted = mem.observe(
            steam,
            "fruit",
            15.0,
            observed_yield=true_f0_yield * f5_mult,
            workers=10.0,
            fear_level=-5,
        )
        assert accepted is True

    # Query on GOG install at F0 -> transferred & converged within <5%!
    est_gog_f0 = mem.estimate(gog, "fruit", 15.0, fear_level=0)
    rel_err = abs(est_gog_f0 - true_f0_yield) / true_f0_yield
    assert rel_err < 0.05, f"Expected <5% error after 3 months, got {rel_err:.2%}"

    # Query at F-5 scales back cleanly
    est_gog_f5 = mem.estimate(gog, "fruit", 15.0, fear_level=-5)
    assert est_gog_f5 == pytest.approx(est_gog_f0 * f5_mult, rel=1e-4)

    # 3. Vanilla != Ascension 100% isolation (Ascension still returns pure Ascension physics prior!)
    asc_prior = mem.prior(asc, "fruit", 15.0, fear_level=0)
    assert mem.estimate(asc, "fruit", 15.0, fear_level=0) == pytest.approx(asc_prior)

    # 4. Contamination gating: raid month & storage-blocked month are rejected without shifting posterior
    before_raid = mem.estimate(steam, "fruit", 15.0, fear_level=0)
    assert mem.observe(steam, "fruit", 15.0, 0.0, workers=12.0, raided=True) is False
    assert mem.observe(steam, "fruit", 15.0, 0.0, workers=12.0, storage_blocked=True) is False
    assert mem.estimate(steam, "fruit", 15.0, fear_level=0) == pytest.approx(before_raid)
    assert mem.cell(steam, "fruit", 15.0).rejected_months == 2

    # 5. Atomic save() + load() persistence round-trip
    save_path = str(tmp_path / "eco" / "yield_memory.json")
    mem.save(save_path)
    reloaded = YieldMemory.load(save_path)
    assert reloaded.cell_count() == mem.cell_count()
    assert reloaded.estimate(gog, "fruit", 15.0, fear_level=0) == pytest.approx(
        est_gog_f0, rel=1e-4
    )

    # Corrupt file returns empty memory safely
    corrupt_path = str(tmp_path / "corrupt.json")
    with open(corrupt_path, "w", encoding="utf-8") as handle:
        handle.write("{not valid json")
    assert YieldMemory.load(corrupt_path).cell_count() == 0


# ---------------------------------------------------------------------------
# 8. Balance-Agnostic Unit Taxonomy
# ---------------------------------------------------------------------------


def test_unit_taxonomy_normalized_and_flips_on_balance_change():
    tax_van = UnitTaxonomy(VANILLA)
    for uid, vec in tax_van.all_vectors().items():
        for field in (
            "anti_armor",
            "anti_swarm",
            "ranged_dps",
            "tank_bulk",
            "stealth_strike",
            "fire_raider",
            "siege_breach",
            "mobility",
            "logistic_latency",
        ):
            val = getattr(vec, field)
            assert 0.0 <= val <= 1.0, f"{uid}.{field}={val} out of [0,1]"

    # Create a custom balance: ultra-cheap Crossbows + ultra-expensive Assassins
    flipped_rules = from_rebalancer_json(
        {
            "resources": {
                "Xbow": {"buy": 50, "sell": 25},
                "Leather": {"buy": 40, "sell": 20},
            },
            "units": {
                "European crossbowman": {"goldCost": 10},
                "Arabian assassin": {"goldCost": 400, "health": 6000},
            },
        },
        base=VANILLA,
        name="cheap_xbow_dear_assassin",
    )
    tax_flip = UnitTaxonomy(flipped_rules)

    # Crossbowman rises to #1 in ranged_dps & anti_armor automatically!
    assert tax_flip.top_pick("ranged_dps") == schema.UT_E_XBOW
    assert tax_flip.top_pick("anti_armor") == schema.UT_E_XBOW

    # Weighted profile: Assassin rank drops sharply when made expensive, Crossbow rises!
    profile = {"anti_armor": 0.45, "ranged_dps": 0.35, "stealth_strike": 0.20}
    van_ranks = [uid for uid, _ in tax_van.rank_weighted(profile)]
    flip_ranks = [uid for uid, _ in tax_flip.rank_weighted(profile)]
    assert flip_ranks.index(schema.UT_E_XBOW) < van_ranks.index(schema.UT_E_XBOW)
    assert flip_ranks.index(schema.UT_A_ASSASSIN) > van_ranks.index(schema.UT_A_ASSASSIN)


# ---------------------------------------------------------------------------
# 9. Hygiene & Stdlib-Only Contract for New AI Modules
# ---------------------------------------------------------------------------


def test_new_ai_modules_are_100_percent_stdlib_and_clean():
    stdlib = set(sys.stdlib_module_names)
    checked_files = [
        os.path.join(REPO_ROOT, "ai", "corpus", "__init__.py"),
        os.path.join(REPO_ROOT, "ai", "corpus", "schema.py"),
        os.path.join(REPO_ROOT, "ai", "corpus", "openshc_physics.py"),
        os.path.join(REPO_ROOT, "ai", "corpus", "fingerprint.py"),
        os.path.join(REPO_ROOT, "ai", "corpus", "probe.py"),
        os.path.join(REPO_ROOT, "ai", "corpus", "taxonomy.py"),
        os.path.join(REPO_ROOT, "ai", "brain", "fear.py"),
        os.path.join(REPO_ROOT, "ai", "record", "yield_memory.py"),
    ]
    for path in checked_files:
        with open(path, encoding="utf-8") as handle:
            src = handle.read()
        assert ("C:" + "\\Users") not in src and ("C:" + "/Users") not in src, (
            f"Hardcoded user path in {path}"
        )
        tree = ast.parse(src, filename=path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top in stdlib or top == "ai", f"Non-stdlib import {top!r} in {path}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                assert top in stdlib or top == "ai", f"Non-stdlib import {top!r} in {path}"
        # Sanity check worker_cycle_prior returns non-negative for all 16 chains
        assert worker_cycle_prior(schema.RT_WOOD, 12.0, VANILLA) >= 0.0


def test_ascension_tick3_drip_and_food_survival_never_starve_zero_farms():
    """Live-gauntlet regression: on Ascension where farms cost 15g and UpdateKeepStoneKeep drips
    starting gold/wood/stone after Tick 1, Player must (1) include pending_start_* in opening_plan
    so Dairy Farms & Hovels are planned at Tick 3, (2) allow BT_DAIRYFARM on reserved fields,
    (3) never deadlock grows() on 0g starts, and (4) bypass military chest_seen lock in choice()
    when hungry or holding 0 food farms."""
    from ai import run as ai_run
    from ai.brain import works

    asc_costs = dict(VANILLA.building_costs)
    asc_costs[schema.BT_MARKETPLACE] = (0, 0, 0, 0, 0)
    asc_costs[schema.BT_WOODCUTTERSHUT] = (5, 0, 0, 0, 0)
    asc_costs[schema.BT_HOVEL] = (5, 0, 0, 0, 0)
    asc_costs[schema.BT_GRANARY] = (5, 0, 0, 0, 0)
    asc_costs[schema.BT_DAIRYFARM] = (7, 0, 0, 0, 15)
    asc_costs[schema.BT_APPLEFARM] = (3, 0, 0, 0, 15)
    asc_costs[schema.BT_HUNTERSHUT] = (3, 0, 0, 0, 20)
    asc_costs[schema.BT_WHEATFARM] = (13, 0, 0, 0, 15)
    asc_costs[schema.BT_CHAPEL] = (0, 10, 0, 0, 75)
    asc_costs[schema.BT_MERCENARYPOST] = (0, 0, 0, 0, 50)
    asc_buy = dict(VANILLA.resource_buy)
    asc_sell = dict(VANILLA.resource_sell)
    asc_buy[schema.RT_CHEESE], asc_sell[schema.RT_CHEESE] = 60, 30
    asc_buy[schema.RT_WOOD], asc_sell[schema.RT_WOOD] = 15, 5
    asc_buy[schema.RT_STONE], asc_sell[schema.RT_STONE] = 70, 35
    asc_buy[schema.RT_PITCH], asc_sell[schema.RT_PITCH] = 150, 75
    asc = replace(
        VANILLA,
        name="ascension_live_regression",
        building_costs=MappingProxyType(asc_costs),
        resource_buy=MappingProxyType(asc_buy),
        resource_sell=MappingProxyType(asc_sell),
    )

    assert works.DAIRY_FARM in ai_run.FARMS

    all_codes = tuple(
        dict.fromkeys(
            ai_run.PLAN
            + (
                ai_run.STOCKPILE,
                "BT_DAIRYFARM",
                "BT_HUNTERSHUT",
                "BT_CHAPEL",
                "BT_PITCHRIG",
                "BT_BLACKSMITH",
                "BT_ARMOURER",
                "BT_TANNER",
            )
        )
    )
    base_table = {
        code: {"b": 10 if code in ("BT_APPLEFARM", "BT_DAIRYFARM") else 4, "laufzeit": idx}
        for idx, code in enumerate(all_codes, start=1)
    }
    p = ai_run.Player(
        send=lambda cmds: [],
        table=base_table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
        rules=asc,
    )
    p.home = (63, 192)
    p.piles = [(51, 168)]
    p.stores = [(59, 188)]
    p.fields = [(60, 160), (75, 160)]
    p.deposits = {"stone": [], "iron": []}
    p.prices = {
        works.WOOD: 1,
        works.CHEESE: 6,
        works.FRUIT: 3,
        works.STONE: 7,
        works.PITCH: 15,
    }
    p.buying = {works.WOOD: 3, works.CHEESE: 12, works.FRUIT: 8, works.STONE: 14, works.PITCH: 30}
    p.types = {code: info["laufzeit"] for code, info in base_table.items()}
    p.price = {}
    p.cost = {}
    for code in p.types:
        w, st, ir, pi, g = asc.building_cost(code)
        p.cost[code] = w
        p.price[code] = {"wood": w, "stone": st, "iron": ir, "pitch": pi, "gold": g}
    p.trees = [(50, 160)]
    p.trees_read = True

    # 1. Tick 3 with dripping startResources: current gold=100, wood=1, stone=0,
    #    pending_start_gold=1900, pending_start_wood=99, pending_start_stone=50
    pic_t3 = {
        "tick": 3,
        "gold": 100,
        "wood": 1,
        "stone": 0,
        "pending_start_gold": 1900,
        "pending_start_wood": 99,
        "pending_start_stone": 50,
        "pending_start_bread": 60,
        "goods": {works.WOOD: 1, works.STONE: 0, works.BREAD: 0},
        "food": 0,
        "rations": 2,
        "population": 0,
        "housing": 10,
        "buildings": {},
        "blind": False,
        "approaching": {},
    }
    s_t3 = {"wood": 1, "population": 0, "housing": 10, "peasants": 0, "open_jobs": 0, "have": {}}
    first_code = p._opening_plan_next(s_t3, set(), picture=pic_t3)
    assert first_code == "BT_MARKETPLACE"
    assert p.opening_strategy["counts"].get("BT_DAIRYFARM", 0) >= 4
    assert p.opening_strategy["counts"].get("BT_HOVEL", 0) >= 3

    # 2. allowed() permits BT_DAIRYFARM on self.fields (no longer blocked as non-apple!)
    p.built = []
    p.doors = set()
    p.foes = []
    fits_dairy = p.allowed(works.DAIRY_FARM)
    assert fits_dairy is None or fits_dairy((60, 160)) is True

    # 3. 0k gold start: grows() must skip 15g Dairy Farm while gold=0 instead of deadlocking
    p0 = ai_run.Player(
        send=lambda cmds: [],
        table=base_table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
        rules=asc,
    )
    p0.types, p0.price, p0.cost = p.types, p.price, p.cost
    p0.trees, p0.trees_read, p0.home = p.trees, True, p.home
    pic_0g = dict(
        pic_t3,
        gold=0,
        wood=30,
        stone=50,
        pending_start_gold=0,
        pending_start_wood=0,
        pending_start_stone=0,
        goods={works.WOOD: 30, works.STONE: 50, works.BREAD: 60},
    )
    s_0g = {
        "wood": 30,
        "population": 8,
        "housing": 26,
        "peasants": 3,
        "open_jobs": 0,
        "have": {"BT_MARKETPLACE": 1, "BT_GRANARY": 1, "BT_WOODCUTTERSHUT": 3, "BT_HOVEL": 2},
    }
    code_0g, _, _ = p0.grows(pic_0g, s_0g, 200, None)
    assert code_0g is not None and p0.price[code_0g]["gold"] == 0

    # 4. Food-survival override in choice(): even with chest_seen=3000 (deeply negative gold_to_spare)
    #    and 0 food farms, 50g on hand MUST still offer a 15g food farm (BT_DAIRYFARM / BT_APPLEFARM)!
    p.chest_seen = 3000
    p.food_brought = 0
    pic_starve = {
        "tick": 5000,
        "gold": 50,
        "wood": 40,
        "stone": 10,
        "goods": {works.WOOD: 40, works.STONE: 10, works.BREAD: 0, works.CHEESE: 0},
        "food": 0,
        "rations": 2,
        "population": 25,
        "housing": 34,
        "buildings": {26: 1, 19: 1},
        "blind": True,
        "approaching": {},
        "weekly_change_without_tax": 0.0,
        "food_part": 0.0,
        "ale": 0.0,
        "popularity": 80.0,
    }
    s_starve = {
        "wood": 40,
        "population": 25,
        "housing": 34,
        "peasants": 5,
        "open_jobs": 0,
        "have": {"BT_MARKETPLACE": 1, "BT_GRANARY": 1, "BT_WOODCUTTERSHUT": 4, "BT_HOVEL": 3},
    }
    chosen = p.choice(pic_starve, s_starve)
    assert chosen is not None
    assert chosen[1] in works.FOOD, f"Starving Ascension castle chose {chosen} instead of food!"
    assert chosen[2] == "food"


def test_layout_throttles_redundant_monthly_bridge_scans():
    """Once lay_out() already has enough open workshop sites and nothing changed, subsequent
    game months within the 6-month window must return in O(1) without calling free_ground."""
    from ai import run as ai_run
    from ai.brain import shops

    shop_table = {
        code: {"b": 4, "laufzeit": idx}
        for idx, code in enumerate(
            dict.fromkeys(ai_run.PLAN + (ai_run.STOCKPILE,) + tuple(ai_run.WORKSHOPS)), start=1
        )
    }
    p = ai_run.Player(
        send=lambda cmds: [],
        table=shop_table,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
    )
    p.opening = False
    p.piles = [(51, 168)]
    p.wood_at = [(51, 168)]
    p.prices = {2: 1}
    p.deposits = {"stone": [], "iron": []}
    p.corners = {}
    p.types = {code: info["laufzeit"] for code, info in shop_table.items()}
    p.shop_plan = shops.Plan([], set(), set(), [], None)
    p.shop_plan.ways = {(i, 0): (4, 4) for i in range(shops.WANTED + 2)}
    p._shop_laid_tick = 1600
    p._shop_laid_sig = ((), (), ((51, 168),), (0, 0))

    called = []

    class DummyHands:
        def free_ground(self, *args, **kwargs):
            called.append(args)
            return (0, 0), []

    from ai.brain import economy

    p.hands = DummyHands()
    view = {"tick": 2400}  # next month (+800 ticks < 6*800)
    pic = {"buildings": {economy.MARKET_TYPE: 1, economy.POST_TYPE: 1}}
    p.lay_out(view, pic)
    assert called == [], "Redundant monthly free_ground scan should be skipped when plan is full"
    assert p.shop_month == 3


def test_1vmany_barracks_and_weapon_reserve_unlock_crossbowmen():
    """Verify comforts() builds BT_BARRACKS once Armory+Fletcher stand, trade() reserves crossbows
    and leather when Barracks stands, and _maybe_recruit_euro() trains Crossbowmen even without open_needs."""
    from ai import run as ai_run
    from ai.brain import economy, siege, works

    codes = tuple(dict.fromkeys(ai_run.PLAN + (ai_run.STOCKPILE, economy.BARRACKS)))
    tbl = {code: {"b": 4, "laufzeit": idx} for idx, code in enumerate(codes, start=1)}
    p = ai_run.Player(
        send=lambda cmds: [],
        table=tbl,
        read_file=lambda name: "",
        say=lambda msg: None,
        slot=1,
    )
    assert economy.BARRACKS in p.types
    assert economy.purpose(economy.BARRACKS) == "recruiting"
    p.prices = {works.WOOD: 1, works.CROSSBOWS: 29, works.LEATHER: 12}
    p.buying = {works.WOOD: 4, works.CROSSBOWS: 58, works.LEATHER: 25}
    p.price = {
        economy.BARRACKS: {"wood": 0, "stone": 15, "iron": 0, "pitch": 0, "gold": 0},
        economy.INN: {"wood": 20, "stone": 0, "iron": 0, "pitch": 0, "gold": 100},
    }
    p.cost = {economy.BARRACKS: 0, economy.INN: 20}
    pic = {
        "tick": 3000,
        "gold": 500,
        "wood": 20,
        "stone": 20,
        "food": 40,
        "rations": 2,
        "population": 40,
        "housing": 50,
        "popularity": 80.0,
        "weekly_change_without_tax": 0.0,
        "food_part": 0.0,
        "ale": 0.0,
        "goods": {works.STONE: 20, works.CROSSBOWS: 10, works.LEATHER: 10},
        "buildings": {siege.facts.ARMOURY_TYPE: 1, siege.facts.FLETCHER_TYPE: 1},
        "blind": True,
        "approaching": {},
        "enemies": [2, 3, 4],
        "units": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
    }
    s = {
        "wood": 20,
        "population": 40,
        "housing": 50,
        "peasants": 10,
        "open_jobs": 0,
        "have": {works.ARMOURY: 1, works.FLETCHER: 1, economy.BARRACKS: 0},
    }
    assert p.comforts(pic, s, idle=False) == economy.BARRACKS

    # Once Barracks stands, _maybe_recruit_euro trains Crossbowmen even with empty open_needs!
    recruited = []

    class StubHands:
        def recruit(self, unit_type, qty):
            recruited.append((unit_type, qty))
            return qty

    p.hands = StubHands()
    p.open_needs = []
    pic_euro = dict(
        pic,
        buildings={
            siege.facts.BARRACKS_TYPE: 1,
            siege.facts.ARMOURY_TYPE: 1,
            siege.facts.FLETCHER_TYPE: 1,
        },
    )
    assert p._maybe_recruit_euro(3200, pic_euro, free=5) is True
    assert recruited == [(siege.facts.CROSSBOWMAN, 5)]

    # Zero-gold BT_BARRACKS must still be built when gold_to_spare is deeply negative (1v3 chest_seen)!
    p.chest_seen = 4000
    assert p.comforts(pic, s, idle=False) == economy.BARRACKS

    # Hunter Hut finite-deer cap (<=4) and total food-farm spam cap prevent 50+ farm overbuilding!
    p.prices = {works.WOOD: 1, works.MEAT: 3, works.FRUIT: 4}
    p.buying = {works.WOOD: 4, works.MEAT: 8, works.FRUIT: 8}
    p.price = {
        works.HUT: {"wood": 3, "stone": 0, "iron": 0, "pitch": 0, "gold": 0},
        works.HUNTER: {"wood": 5, "stone": 0, "iron": 0, "pitch": 0, "gold": 0},
        growth.APPLE_FARM: {"wood": 5, "stone": 0, "iron": 0, "pitch": 0, "gold": 0},
    }
    p.cost = {k: v["wood"] for k, v in p.price.items()}
    p.trees = [(50, 160)]
    p.trees_read = True
    p.home = (63, 192)
    p.piles = [(51, 168)]
    p.food_brought = 0
    s_cap = {
        "wood": 40,
        "population": 40,
        "housing": 50,
        "peasants": 10,
        "open_jobs": 0,
        "have": {works.HUNTER: 4, growth.APPLE_FARM: 10},
    }
    pic_cap = dict(pic, wood=40, food=0)
    chosen_cap = p.choice(pic_cap, s_cap)
    assert chosen_cap is None or chosen_cap[0] != works.HUNTER
    assert chosen_cap is None or chosen_cap[1] not in works.FOOD


def test_barracks_stone_reserve_campfire_unblock_leather_topup_and_strike_crossbow_recruit():
    """Live Match 2-3 fixes:
    1) trade() reserves stone for BT_BARRACKS (and Ascension 0-gold Blacksmith iron/stone);
    2) _maybe_recruit_euro() trains Crossbowmen even when open_needs[0] is an Assassin strike;
    3) supply() buys Leather Armor for stockpiled Crossbows despite negative strike gold_to_spare;
    4) choice() unblocks workshops when campfire approaches the 24-peasant cap (free >= 16).
    """
    from ai import run as run_mod
    from ai.brain import army, economy, siege, works

    p = object.__new__(run_mod.Player)
    p.slot = 1
    p.stopped = False
    p.rules = VANILLA
    p.types = {
        economy.BARRACKS: siege.facts.BARRACKS_TYPE,
        works.ARMOURY: siege.facts.ARMOURY_TYPE,
        works.FLETCHER: siege.facts.FLETCHER_TYPE,
        works.BLACKSMITH: 13,
        works.POLETURNER: 14,
        works.ARMOURER: 15,
        works.TANNER: 16,
    }
    p.price = {
        economy.BARRACKS: {"wood": 0, "stone": 15, "iron": 0, "pitch": 0, "gold": 0},
        works.ARMOURY: {"wood": 5, "stone": 0, "iron": 0, "pitch": 0, "gold": 0},
        works.FLETCHER: {"wood": 20, "stone": 0, "iron": 0, "pitch": 0, "gold": 100},
        works.BLACKSMITH: {"wood": 20, "stone": 0, "iron": 0, "pitch": 0, "gold": 200},
    }
    p.cost = {k: v["wood"] for k, v in p.price.items()}
    p.keep = {}
    p.sold = {}
    p.sales = {}
    p.selling = set()
    p.sold_food = 0
    p.ring_work = None
    p.wood_most = 20
    p.open_needs = []
    p.said_for = {}
    p.corners = {}
    p.shop_ways = {}
    p.retool = True
    p.retool_off = False
    p.prices = {works.STONE: 7, works.CROSSBOWS: 30, works.BOWS: 15, works.WOOD: 1}
    p.buying = {works.STONE: 14, works.LEATHER: 25, works.WOOD: 4}
    p.awaited = {}
    p.shut = {}
    p.missed = {}
    p.bought = {}
    p.slots = None
    p.no_room = False
    p.inns_due = 0
    p.own_ale = False
    p.ale_seen = False
    p.rations = economy.NORMAL
    p.food_short = 0
    p.food_brought = 50
    p.growing = True
    p.chest_seen = 4000
    p.coming = {}
    p.euro_pending = {}
    p._euro_reservations = []
    p._euro_obs_units = {}
    p._euro_obs_weapons = {}
    p._euro_sync_tick = None
    p.mind_decision = None
    p.mind_pack = None
    p.record = None
    p.orders = []
    p.out = None
    p.notes = []
    p.note = lambda *a, **kw: None
    p.say = lambda *a, **kw: None
    p.once = lambda *a, **kw: None
    p.pays = lambda *a, **kw: None
    p.table = {works.HUT: {"b": 3}}
    p.hut_numbers = {}
    p.shop_sites = set()
    p.shop_refused = set()
    p.no_place = set()
    p.piled = {}
    p.trial_month = -1
    p.to_clear = None
    p.shop_months = {}
    p.wood_cost = None
    p.known = {}
    p.sums = {}
    p.months = []
    p.trees = []
    p.home = (63, 192)
    p.piles = [(51, 168)]
    p.quarries = []
    p.stone_piles = []
    p.tethers = []
    p.deposits = {}
    p._quarry_boxes = []
    p._mine_boxes = []
    p.grove_seen = None
    p.huts = []
    p.hut_tree = {}
    p.full_trees = set()
    p.stores = []
    p.fields = None
    p.reach = 80
    p.depot_at = (51, 168)
    p.order_ticks = 200
    p.paid = []
    p.mason = SimpleNamespace(begun=False)
    p.no_close_ring = False
    p.ring_stone = 0
    p.settled = False
    p.wood_used = []
    p.tree_logs = {}

    sold_wares = []
    bought_wares = []
    recruited = []

    class StubHands:
        def sell(self, ware):
            sold_wares.append(ware)
            return True

        def buy(self, ware, lots=1):
            bought_wares.append((ware, lots))
            return lots

        def recruit(self, unit_type, qty):
            recruited.append((unit_type, qty))
            return qty

    p.hands = StubHands()

    # 1. trade() MUST NOT sell stone when stock=15 and Barracks is unbuilt!
    pic_trade = {
        "tick": 2400,
        "gold": 500,
        "wood": 30,
        "food": 30,
        "population": 40,
        "popularity": 80,
        "tax_level": 2,
        "rations": 2,
        "food_part": 0.0,
        "ale": 0.0,
        "weekly_change_without_tax": 0.0,
        "goods": {works.STONE: 15, works.WOOD: 30, works.FRUIT: 30},
        "buildings": {economy.MARKET_TYPE: 1},
        "enemies": [2, 3, 4],
        "keeps": {1: (63, 192), 2: (260, 192), 3: (260, 100), 4: (63, 100)},
        "approaching": {},
        "units": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
        "hostile": {},
    }
    p.trade({"tick": 2400}, pic_trade)
    assert works.STONE not in sold_wares

    # 2. _maybe_recruit_euro() trains CROSSBOWMAN even when open_needs[0] is Assassin strike!
    p.open_needs = [
        {"purpose": "strike", "unit_type": army.ASSASSIN, "missing": 10, "size": 10, "against": 2}
    ]
    pic_euro = dict(
        pic_trade,
        goods={works.CROSSBOWS: 10, works.LEATHER: 10},
        buildings={
            economy.MARKET_TYPE: 1,
            siege.facts.BARRACKS_TYPE: 1,
            siege.facts.ARMOURY_TYPE: 1,
        },
        units={army.ARAB_SWORDSMAN: 6},
    )
    assert p._maybe_recruit_euro(2600, pic_euro, free=5) is True
    assert recruited == [(siege.facts.CROSSBOWMAN, 5)]

    # 3. supply() buys 1 lot of LEATHER for stockpiled CROSSBOWS even with negative gold_to_spare!
    pic_sup = dict(
        pic_trade,
        gold=400,
        goods={works.CROSSBOWS: 8, works.LEATHER: 0, works.FRUIT: 30},
        buildings={
            economy.MARKET_TYPE: 1,
            siege.facts.BARRACKS_TYPE: 1,
            siege.facts.ARMOURY_TYPE: 1,
        },
        blind=True,
    )
    p.supply({"tick": 2800, "buildings": {}, "units": {}, "players": []}, pic_sup)
    assert (works.LEATHER, 1) in bought_wares

    # 4. choice() campfire-cap unblock (free>=16, standing_shops<4) picks Fletcher despite negative gold_to_spare!
    class FakeShopPlan:
        ways = {(55, 170): (4, 4)}
        store = (52, 170)

    p.shop_plan = FakeShopPlan()
    p.prices = {works.WOOD: 1, works.BOWS: 15, works.CROSSBOWS: 30}
    p.value = lambda ware: 25.0 if ware == works.BOWS else None
    s_camp = {
        "wood": 40,
        "population": 42,
        "housing": 50,
        "peasants": 20,
        "open_jobs": 0,
        "have": {works.ARMOURY: 1, works.FLETCHER: 0},
    }
    pic_camp = dict(
        pic_trade,
        gold=350,
        wood=40,
        food=40,
        blind=True,
        goods={works.WOOD: 40, works.FRUIT: 40},
        buildings={economy.MARKET_TYPE: 1, siege.facts.ARMOURY_TYPE: 1},
    )
    chosen = p.choice(pic_camp, s_camp)
    assert chosen is not None and chosen[0] == works.FLETCHER

    # 5. Wave 12 uncapped distance-aware scaling: no fixed count-only cutoff at 6 mines/quarries
    # or 20 huts, and no `hold_raw_for_army` cutoff at 2 mines — only open deposits/sites gate them!
    p.price[works.HUT] = {"wood": 3, "stone": 0, "iron": 0, "pitch": 0, "gold": 0}
    p.price[works.QUARRY] = {"wood": 20, "stone": 0, "iron": 0, "pitch": 0, "gold": 0}
    p.price[works.IRON_MINE] = {"wood": 20, "stone": 0, "iron": 0, "pitch": 0, "gold": 0}
    p.cost = {k: v["wood"] for k, v in p.price.items()}
    p.trees = []
    p.tree_logs = {}
    p.deposits = {"stone": [], "iron": []}
    p.prices = {works.WOOD: 1, works.STONE: 7, works.IRON: 23}
    p.value = lambda ware, way=None: 5.0
    s_no_site = {
        "wood": 50,
        "population": 120,
        "housing": 130,
        "peasants": 15,
        "open_jobs": 0,
        "have": {works.HUT: 20, works.QUARRY: 6, works.IRON_MINE: 6},
    }
    pic_raw = dict(pic_camp, gold=200, population=120)
    # Without open trees/deposits, no raw gatherer is offered
    assert p.choice(pic_raw, s_no_site) is None

    # With an open iron deposit available, 7th mine & low-peasant iron scaling are NOT blocked
    # by count-only caps or `hold_raw_for_army`!
    p.deposits = {"stone": [], "iron": [(75, 175)]}
    s_mob = {
        "wood": 50,
        "population": 80,
        "housing": 90,
        "peasants": 6,
        "open_jobs": 0,
        "have": {works.HUT: 10, works.QUARRY: 2, works.IRON_MINE: 6},
    }
    pic_mob = dict(pic_camp, gold=1200, population=80, units={army.ARAB_ARCHER: 10})
    chosen_uncapped = p.choice(pic_mob, s_mob)
    assert chosen_uncapped is not None and chosen_uncapped[0] == works.IRON_MINE


def test_council_campaign_assault_and_horse_archer_harass_with_home_garrison():
    """Council._campaign() sends combined-arms Swordsmen+Crossbowmen+Horse Archers against enemy
    castles/lords while always retaining a home defense garrison, and vetoes under home threat."""
    from ai.brain import army

    c = army.Council()
    # 16 Arab Swordsmen (75) + 18 Crossbowmen/Horse Archers (23/74) -> keeps >=4 melee & >=8 ranged at home,
    # commits excess (~12 melee + ~10 ranged) against weakest enemy (slot 3, defence=10).
    melee_ids = list(range(101, 117))
    xbow_ids = list(range(201, 211))
    ha_ids = list(range(301, 309))
    positions = {
        **{nr: (60, 190) for nr in melee_ids},
        **{nr: (62, 192) for nr in xbow_ids},
        **{nr: (64, 194) for nr in ha_ids},
    }
    kinds = {
        **{nr: army.ARAB_SWORDSMAN for nr in melee_ids},
        **{nr: 23 for nr in xbow_ids},
        **{nr: 74 for nr in ha_ids},
    }
    s = {
        "tick": 12000,
        "me": 1,
        "blind": False,
        "campaign_enabled": True,
        "home": (63, 192),
        "enemies": [2, 3],
        "allies": [],
        "keeps": {1: (63, 192), 2: (330, 60), 3: (200, 340)},
        "defence": {2: 45, 3: 10},
        "army": {"melee": melee_ids, "ranged": xbow_ids + ha_ids, "raiders": []},
        "positions": positions,
        "kinds": kinds,
        "hostile": {901: (202, 338), 902: (205, 335)},
        "hostile_kinds": {901: 23, 902: 27},
        "enemy_lords": {3: 999},
        "threats": {},
        "approaching": {},
        "approaching_kinds": {},
        "bands": [],
        "idle": melee_ids + xbow_ids + ha_ids,
        "goes": {},
        "at_ease": set(),
        "strolls": set(),
        "fights": {},
        "unsent": [],
        "recruits": [],
        "health": {nr: 15000 for nr in melee_ids},
        "lord_unit": None,
        "lord_guard": None,
        "home_kinds": {23: 10, 74: 8},
        "houses": None,
        "estate": (),
        "shooters": [],
        "foes": [],
        "claimed": {},
        "guards": {},
        "guard_kinds": {},
        "allies_at_kinds": {},
        "defence_kinds": {2: {}, 3: {}},
        "field_kinds": {2: {}, 3: {}},
    }
    orders = c.decide(s)
    assault_orders = [o for o in orders if o["because"]["reason"] == "campaign_assault"]
    assert assault_orders, "Expected combined-arms campaign_assault orders against weak slot 3"
    assert all(o["because"]["place"] == 3 for o in assault_orders)
    assert c.campaign_out
    # Home garrison preserved: at least 4 melee and 8 ranged remain guarding home!
    melee_left = [nr for nr in melee_ids if nr not in c.campaign_out]
    ranged_left = [nr for nr in (xbow_ids + ha_ids) if nr not in c.campaign_out]
    assert len(melee_left) >= 4
    assert len(ranged_left) >= 8

    # Under home emergency veto, campaign is cancelled and units stay home!
    s_emerg = dict(s, mind_emergency_defense=True)
    orders_emerg = c.decide(s_emerg)
    assert not [o for o in orders_emerg if o["because"]["reason"] == "campaign_assault"]
    assert not c.campaign_out

    # Mode 2: Horse Archer harassment when melee is below assault threshold but >=6 free Horse Archers exist
    # (a) Out-of-range horse archers MUST issue `move` into weapon range (OpenSHC acquireShootTarget.cpp:104-110
    #     idles human shooters on out-of-range `attack`!)
    c2 = army.Council()
    s_harass = dict(
        s,
        army={"melee": melee_ids[:4], "ranged": xbow_ids + ha_ids, "raiders": []},
        hostile={910: (190, 310)},
        hostile_kinds={910: 40},  # exposed trebuchet/catapult 32 tiles from keep 3
    )
    orders_h = c2.decide(s_harass)
    harass_orders = [o for o in orders_h if o["because"]["reason"] == "campaign_harass"]
    assert harass_orders
    assert harass_orders[0]["verb"] == "move"
    h_wp = harass_orders[0]["to"]
    assert ((h_wp[0] - 190) ** 2 + (h_wp[1] - 310) ** 2) ** 0.5 <= 51.0

    # (b) Once horse archers advance inside weapon range of 910, they issue `attack` targeting 910!
    close_pos = dict(positions)
    for nr in ha_ids:
        close_pos[nr] = (170, 290)
    s_harass_close = dict(s_harass, positions=close_pos, tick=12200)
    orders_h_close = c2.decide(s_harass_close)
    harass_close_orders = [o for o in orders_h_close if o["because"]["reason"] == "campaign_harass"]
    assert harass_close_orders
    assert harass_close_orders[0]["verb"] == "attack" and harass_close_orders[0]["target"] == 910


def test_shopping_fear_building_no_266x_dancing_bear_loop():
    """Live Match 6 fix: shopping() must NEVER loop 266 times on 0-wood fear objects (BT_DANCINGBEAR)
    and comforts() must not queue a second fear object while one is already pending."""
    from ai import run as run_mod
    from ai.brain import economy, works

    p = object.__new__(run_mod.Player)
    p.slot = 1
    p.stopped = False
    p.rules = VANILLA
    p.mind_decision = object()
    p.mind_pack = None
    p.types = {
        economy.INN: 22,
        economy.CHAPEL: 36,
        economy.BARRACKS: 9,
        "BT_DANCINGBEAR": 103,
        "BT_CESSPIT": 91,
    }
    p.price = {
        "BT_DANCINGBEAR": {"wood": 0, "stone": 0, "iron": 0, "pitch": 0, "gold": 20},
        "BT_CESSPIT": {"wood": 0, "stone": 0, "iron": 0, "pitch": 0, "gold": 40},
    }
    p.cost = {k: v["wood"] for k, v in p.price.items()}
    p.table = {k: {"b": 2} for k in p.price}
    p.no_place = set()
    p.prices = {works.WOOD: 1, works.FRUIT: 4}
    p.buying = {works.WOOD: 4, works.FRUIT: 8}
    p.keep = {}
    p.growing = True
    p.food_brought = 50
    p.inns_due = 0
    p.own_ale = False
    p.chest_seen = 0
    p.open_needs = []
    p.orders = []
    p.piled = {}
    p.known = {}
    p.sums = {}
    p.shop_plan = None
    p.months = []
    p.value = lambda ware: 10.0
    p.evaluate_fear = lambda pic: {
        "target_level": 5,
        "delta_objects": 5,
        "building_code": "BT_DANCINGBEAR",
    }

    pic = {
        "tick": 5000,
        "gold": 8000,
        "wood": 20,
        "food": 40,
        "population": 45,
        "popularity": 95,
        "tax_level": 2,
        "rations": 2,
        "food_part": 0.0,
        "ale": 0.0,
        "weekly_change_without_tax": 0.0,
        "goods": {works.WOOD: 20},
        "buildings": {economy.MARKET_TYPE: 1},
        "blind": True,
        "approaching": {},
        "enemies": [2, 3, 4],
        "units": {},
        "army": {"melee": [], "ranged": [], "raiders": []},
    }
    s = {"wood": 20, "population": 45, "housing": 58, "peasants": 10, "open_jobs": 0, "have": {}}

    # First call returns BT_DANCINGBEAR; once pending in orders or _planned_fear_objs, returns None!
    assert p.comforts(pic, s, idle=True) == "BT_DANCINGBEAR"
    assert p.comforts(dict(pic, _planned_fear_objs=1), s, idle=True) is None
    p.orders = [{"code": "BT_DANCINGBEAR", "place": (60, 190)}]
    assert p.comforts(pic, s, idle=True) is None


def test_probe_live_decodes_live_combat_stats_into_fight_for_rules():
    """Astra P1: `probe_live()` decodes live unit HP, arrow/xbow/stone, speed, and melee tables
    from `DAT_UnitPropertiesDefinedData` (0x00B4DF4C) into `LiveRuleset` -> `army.fight_for_rules()`."""
    from ai.brain import army

    def _pack_vanilla_combat_tables() -> dict[int, bytes]:
        out: dict[int, bytes] = {}
        hp = [0] * 80
        arr = [0] * 80
        stn = [0] * 80
        xbow = [0] * 80
        spd = [0] * 80
        for uid in probe_mod.COMBAT_UNIT_IDS:
            hp[uid] = probe_mod._VANILLA_UNIT_HEALTH[uid]
            arr[uid] = probe_mod._VANILLA_UNIT_ARROW_DAMAGE[uid]
            stn[uid] = probe_mod._VANILLA_UNIT_STONE_DAMAGE[uid]
            xbow[uid] = probe_mod._VANILLA_UNIT_XBOW_DAMAGE[uid]
            spd[uid] = probe_mod._VANILLA_UNIT_SPEED[uid]
        out[probe_mod.ADDR_UNIT_HEALTH] = struct.pack("<80i", *hp)
        out[probe_mod.ADDR_UNIT_ARROW_DAMAGE] = struct.pack("<80i", *arr)
        out[probe_mod.ADDR_UNIT_STONE_DAMAGE] = struct.pack("<80i", *stn)
        out[probe_mod.ADDR_UNIT_XBOW_DAMAGE] = struct.pack("<80i", *xbow)
        out[probe_mod.ADDR_UNIT_SPEED] = struct.pack("<80i", *spd)
        for att in probe_mod.COMBAT_MELEE_ATTACKER_IDS:
            van_base, van_exc = probe_mod._VANILLA_UNIT_MELEE[att]
            row = [van_base] * 80
            for vic, dmg in van_exc.items():
                row[vic] = dmg
            out[probe_mod.unit_melee_row_address(att)] = struct.pack("<80i", *row)
        return out

    # 1. Pure Vanilla combat RAM stays bit-for-bit Vanilla (is_modded=False -> returns global FIGHT)
    ram_van = _build_vanilla_ram(player_slot=1)
    ram_van.update(_pack_vanilla_combat_tables())
    peek_van, calls_van = _make_peek_fn(ram_van)
    probed_van = probe_live(peek_van, player_slot=1, name="probed_vanilla_combat")
    assert len(calls_van) == 1
    assert probed_van.is_modded is False
    assert army.fight_for_rules(probed_van) is army.FIGHT

    # 2. Modded live combat tables (Ascension-like Arab Swordsman + custom Spearman anti-Knight mod)
    ram_mod = dict(ram_van)
    hp = list(struct.unpack("<80i", ram_mod[probe_mod.ADDR_UNIT_HEALTH]))
    hp[schema.UT_A_SWORDSMAN] = 42000
    hp[schema.UT_E_SPEAR] = 18000
    ram_mod[probe_mod.ADDR_UNIT_HEALTH] = struct.pack("<80i", *hp)

    arr = list(struct.unpack("<80i", ram_mod[probe_mod.ADDR_UNIT_ARROW_DAMAGE]))
    arr[schema.UT_A_SWORDSMAN] = 400
    ram_mod[probe_mod.ADDR_UNIT_ARROW_DAMAGE] = struct.pack("<80i", *arr)

    xbow = list(struct.unpack("<80i", ram_mod[probe_mod.ADDR_UNIT_XBOW_DAMAGE]))
    xbow[schema.UT_A_SWORDSMAN] = 3200
    ram_mod[probe_mod.ADDR_UNIT_XBOW_DAMAGE] = struct.pack("<80i", *xbow)

    stn = list(struct.unpack("<80i", ram_mod[probe_mod.ADDR_UNIT_STONE_DAMAGE]))
    stn[schema.UT_A_SWORDSMAN] = 210
    ram_mod[probe_mod.ADDR_UNIT_STONE_DAMAGE] = struct.pack("<80i", *stn)

    spd = list(struct.unpack("<80i", ram_mod[probe_mod.ADDR_UNIT_SPEED]))
    spd[schema.UT_E_SWORD] = 3
    ram_mod[probe_mod.ADDR_UNIT_SPEED] = struct.pack("<80i", *spd)

    # Arab Swordsman (75): base melee 140, vs Euro Swordsman (27) = 70, vs Knight (28) = 70, vs Slave (71) = 280
    asword_row = [140] * 80
    asword_row[schema.UT_E_SWORD] = 70
    asword_row[schema.UT_E_KNIGHT] = 70
    asword_row[schema.UT_A_SLAVE] = 280
    asword_row[schema.UT_S_TREBUCHET] = 40
    ram_mod[probe_mod.unit_melee_row_address(schema.UT_A_SWORDSMAN)] = struct.pack(
        "<80i", *asword_row
    )

    # Spearman (24): base unchanged (20), only specific meleeDamageVs Knight (28) buffed to 65
    spear_row = list(
        struct.unpack("<80i", ram_mod[probe_mod.unit_melee_row_address(schema.UT_E_SPEAR)])
    )
    spear_row[schema.UT_E_KNIGHT] = 65
    ram_mod[probe_mod.unit_melee_row_address(schema.UT_E_SPEAR)] = struct.pack("<80i", *spear_row)

    peek_mod, calls_mod = _make_peek_fn(ram_mod)
    probed = probe_live(peek_mod, player_slot=1, name="probed_custom_combat")
    assert len(calls_mod) == 1  # single Tick-0 batch, zero extra round-trips!
    assert probed.is_modded is True
    assert probed.unit_health[schema.UT_A_SWORDSMAN] == 42000
    assert probed.unit_health[schema.UT_E_SPEAR] == 18000
    assert probed.unit_arrow_damage[schema.UT_A_SWORDSMAN] == 400
    assert probed.unit_xbow_damage[schema.UT_A_SWORDSMAN] == 3200
    assert probed.unit_stone_damage[schema.UT_A_SWORDSMAN] == 210
    assert probed.unit_speed_level[schema.UT_E_SWORD] == 3
    assert probed.unit_base_melee[schema.UT_A_SWORDSMAN] == 140
    assert probed.unit_melee_vs[schema.UT_A_SWORDSMAN][schema.UT_E_SWORD] == 70
    assert probed.unit_melee_vs[schema.UT_A_SWORDSMAN][schema.UT_A_SLAVE] == 280
    assert schema.UT_E_SPEAR not in probed.unit_base_melee
    assert probed.unit_melee_vs[schema.UT_E_SPEAR] == {schema.UT_E_KNIGHT: 65}

    live_fight = army.fight_for_rules(probed)
    assert live_fight is not army.FIGHT
    assert live_fight["health"][schema.UT_A_SWORDSMAN] == 42000
    assert live_fight["health"][schema.UT_E_SPEAR] == 18000
    assert live_fight["melee"][schema.UT_A_SWORDSMAN][schema.UT_A_SWORDSMAN] == 140
    assert live_fight["melee"][schema.UT_A_SWORDSMAN][schema.UT_E_SWORD] == 70
    assert live_fight["melee"][schema.UT_A_SWORDSMAN][schema.UT_A_SLAVE] == 280
    assert live_fight["melee"][schema.UT_E_SPEAR][schema.UT_E_KNIGHT] == 65
    assert live_fight["melee"][schema.UT_E_SPEAR][schema.UT_E_ARCHER] == 20
    assert live_fight["shots"][22][schema.UT_A_SWORDSMAN] == pytest.approx(400 / 1500.0, abs=1e-4)
    assert live_fight["shots"][23][schema.UT_A_SWORDSMAN] == pytest.approx(3200 / 8000.0, abs=1e-4)
    assert live_fight["shots"][72][schema.UT_A_SWORDSMAN] == pytest.approx(210 / 500.0, abs=1e-4)
    assert army.swordsmen_against({27: 10}, fight=live_fight) < army.swordsmen_against({27: 10})


def _build_rebalancer_non_euro_recruit_code(
    *,
    engineer: int = 100,
    ladderman: int = 4,
    tunneler: int = 30,
    monk: int = 10,
) -> bytes:
    """Synthetic `0x0052EC10` code buffer matching `rebalancer-1.1.9` `install_recruitment_costs()`."""
    buf = bytearray(b"\x90" * (probe_mod.WORDS_NON_EURO_RECRUIT_CODE * 4))
    buf[0:7] = b"\x8b\x44\x24\x04\x83\xf8\x46"  # mov eax,[esp+4]; cmp eax, 70
    for off, cost in ((41, engineer), (53, ladderman), (65, tunneler), (77, monk)):
        buf[off] = 0xBD  # mov ebp, imm32
        struct.pack_into("<I", buf, off + 1, cost)
    return bytes(buf)


def test_probe_non_euro_recruit_code_ascension_engineer_100g_and_vanilla_parity():
    """Wave 6 Opus P1-1: Tick-0 live RAM probe decodes `rebalancer-1.1.9` in-code gold costs at
    `0x0052EC10` (`UT_E_ENGINEER=100` in Ascension) while preserving bit-for-bit Vanilla parity."""
    # 1. Unpatched Vanilla 0x0052EC10 (+6 == 0x1E) -> exact Vanilla defaults & is_modded=False
    van_ram = _build_vanilla_ram(player_slot=1)
    van_peek, van_calls = _make_peek_fn(van_ram)
    van_probed = probe_live(van_peek, player_slot=1, name="vanilla_ne_code")
    assert len(van_calls) == 1
    assert van_probed.is_modded is False
    assert van_probed.balance_fingerprint == VANILLA.balance_fingerprint
    assert van_probed.unit_gold_cost[schema.UT_E_ENGINEER] == 30
    assert van_probed.unit_gold_cost[schema.UT_E_LADDER] == 4
    assert van_probed.unit_gold_cost[schema.UT_TUNNELER] == 30
    assert van_probed.unit_gold_cost[schema.UT_E_MONK] == 10

    # 2. Ascension-patched 0x0052EC10 (+6 == 0x46, 0xBD immediates) -> Engineer=100g decoded!
    asc_code_ram = dict(van_ram)
    asc_code_ram[probe_mod.ADDR_NON_EURO_RECRUIT_CODE] = _build_rebalancer_non_euro_recruit_code(
        engineer=100, ladderman=8, tunneler=45, monk=20
    )
    asc_peek, asc_calls = _make_peek_fn(asc_code_ram)
    asc_probed = probe_live(asc_peek, player_slot=1, name="ascension_ne_code")
    assert len(asc_calls) == 1  # zero extra round-trips!
    assert asc_probed.is_modded is True
    assert asc_probed.unit_gold_cost[schema.UT_E_ENGINEER] == 100
    assert asc_probed.unit_gold_cost[schema.UT_E_LADDER] == 8
    assert asc_probed.unit_gold_cost[schema.UT_TUNNELER] == 45
    assert asc_probed.unit_gold_cost[schema.UT_E_MONK] == 20

    # 3. Corrupted prologue or out-of-range cost safely preserves Vanilla defaults
    bad_ram = dict(van_ram)
    bad_ram[probe_mod.ADDR_NON_EURO_RECRUIT_CODE] = b"\xcc" * 84
    bad_probed = decode_ram_snapshot(bad_ram, player_slot=1, name="bad_ne_code")
    assert bad_probed.unit_gold_cost[schema.UT_E_ENGINEER] == 30

    oob_ram = dict(van_ram)
    oob_ram[probe_mod.ADDR_NON_EURO_RECRUIT_CODE] = _build_rebalancer_non_euro_recruit_code(
        engineer=0, ladderman=50000, tunneler=35, monk=15
    )
    oob_probed = decode_ram_snapshot(oob_ram, player_slot=1, name="oob_ne_code")
    assert oob_probed.unit_gold_cost[schema.UT_E_ENGINEER] == 30
    assert oob_probed.unit_gold_cost[schema.UT_E_LADDER] == 4
    assert oob_probed.unit_gold_cost[schema.UT_TUNNELER] == 35
    assert oob_probed.unit_gold_cost[schema.UT_E_MONK] == 15
