"""Exact OpenSHC C++ economic & popularity physics equations.

Every formula is grounded directly in `OpenSHC/src/OpenSHC/`:
  - `Map/Units/ComputeGoodsProduced.cpp` (`0x00530D70`)
  - `Game/GameStateStructures/calculateTaxIncomeForPlayer.cpp` (`0x00459080`)
  - `Game/GameStateStructures/calculateTaxBribeExpenseForPlayer.cpp` (`0x00459140`)
  - `Game/GameStateStructures/updatePopularity.cpp` (`0x0045B830`)
  - `Game/GameStateStructures/computeAleCoverage.cpp` (`0x00458E20`)
  - `Game/GameStateStructures/updateFearFactorProductivity.cpp` (`0x00458EC0`)
  - `Map/Buildings/BuildingsState/recomputeAllFearFactors.cpp` (`0x0040B260`)
  - `Map/Units/UnitsState/computeDamageFearFactorBonus.cpp` (`0x005311F0`)
  - `Map/Buildings/UpdateMill.cpp` (`0x00416F80`) & `Map/Units/UpdateMiller.cpp` (`0x00554CC0`)
  - `Map/Units/UpdatePriest.cpp` (`0x00566750`)
  - `Map/Units/UpdateQuarryWorker.cpp` & `Map/Buildings/UpdateQuarry.cpp`
  - UCP3 `rebalancer-1.1.9` (`templates.lua` discrete scaling, double iron pickup)

100% Python stdlib-only.
"""

from __future__ import annotations

import math
from typing import Iterable, Mapping

from ai.corpus.schema import (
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
    SIEGE_UNIT_TYPES,
    UT_A_ARCHER,
    UT_A_HARCHER,
    UT_A_SLINGER,
    UT_E_ARCHER,
    UT_E_XBOW,
    UT_LORD,
    VANILLA,
    VANILLA_COMBAT,
    CombatRules,
    LiveRuleset,
    combat_rules_from_ruleset,
)

# Calendar constants matching OpenSHC processSingleTimeTick (0x0045CA20)
DAY_TICKS = 50
WEEK_TICKS = 200
MONTH_TICKS = 800

# Worker cycle timing constants grounded in OpenSHC & SHC 1.41 measurements
WOOD_WORK_TICKS = 3700.0
WOOD_TILE_TICKS = 48.0  # 24 ticks/tile each way
APPLE_WORK_TICKS = 960.0
APPLE_TILE_TICKS = 28.0
DAIRY_WORK_TICKS = 1150.0
DAIRY_TILE_TICKS = 28.0
HUNTER_WORK_TICKS = 2600.0
HUNTER_TILE_TICKS = 36.0
WHEAT_WORK_TICKS = 1500.0
WHEAT_TILE_TICKS = 28.0
HOPS_WORK_TICKS = 1400.0
HOPS_TILE_TICKS = 28.0
PITCH_WORK_TICKS = 1350.0
PITCH_TILE_TICKS = 32.0
IRON_DIG_TICKS = 1695.0
IRON_CARRIER_BASE_TICKS = 160.0
IRON_TILE_TICKS = 32.0

# Quarry & Ox Tether physics (OpenSHC UpdateQuarry.cpp + UpdateQuarryWorker.cpp):
# UpdateQuarry animation cycle (~250 ticks/block in skirmish) -> 800 / 250 = 3.2 blocks/month
# (matches ground.STONE_A_MONTH = 3.2 measured in steinbruch_grenze_heute.txt).
QUARRY_STONE_PER_MONTH = 3.2
OX_LOAD_BASE_TICKS = 8 * (40 + 64) + 600  # 1432 ticks: 8 loads + tether rest
OX_TILE_TICKS = 32.0  # 16 ticks/tile each way

# Mill single-grinder mutex (UpdateMill.cpp 0x00416F80 & UpdateMiller.cpp 0x00554CC0):
# unitID != 0 || killingPitField != 0 locks the mill; outpostRelatedUnk4 = 300 with
# UpdateMill advancing every 2nd tick -> ~300 active grind ticks + handoff/animation (~60 ticks).
MILL_MUTEX_GRIND_TICKS = 300.0
MILL_HANDOFF_TICKS = 60.0
MILLER_TILE_TICKS = 28.0

# Bakery & Brewery & Weapon Workshops
BAKER_WORK_TICKS = 950.0
BAKER_TILE_TICKS = 28.0
BREWER_WORK_TICKS = 1100.0
BREWER_TILE_TICKS = 28.0
WORKSHOP_TILE_TICKS = 25.0
WORKSHOP_LOAD_TICKS = 50.0
WORKSHOP_DEPOSIT_TICKS = 100.0
WORKSHOP_CRAFT_TICKS: Mapping[int, float] = {
    RT_SPEAR: 366.0,
    RT_PIKE: 480.0,
    RT_BOW: 600.0,
    RT_CROSSBOW: 550.0,
    RT_MACE: 580.0,
    RT_SWORD: 660.0,
    RT_LEATHERARMOR: 620.0,
    RT_IRONARMOR: 720.0,
}
WORKSHOP_WOOD_INPUT: Mapping[int, int] = {
    RT_SPEAR: 1,
    RT_PIKE: 2,
    RT_BOW: 2,
    RT_CROSSBOW: 3,
}
WORKSHOP_IRON_INPUT: Mapping[int, int] = {
    RT_MACE: 1,
    RT_SWORD: 1,
    RT_IRONARMOR: 1,
}


def effective_delivery(
    rules: LiveRuleset,
    ware: int,
    fear_level: int = 0,
    skirmish: bool = True,
) -> float:
    """Exact OpenSHC `Units::ComputeGoodsProduced` (0x00530D70) effective delivery per trip.

    Negative fear boosts productivity above 100% (extra fractional goods carried in
    `productivityMod100`). Positive fear lowers work frequency (more breaks) but never
    reduces `ComputeGoodsProduced` below 100% per completed trip.
    Exception: `UpdateMiller.cpp:336` deposits a hardcoded `1` `RT_FLOUR` per cycle
    without scaling by negative fear or skirmish bonus.
    """
    base_d = rules.resource_delivery.get(ware, 1)
    if ware == RT_FLOUR:
        return float(base_d)
    idx = max(0, min(len(rules.fear.productivity) - 1, fear_level + 5))
    prod = max(100, rules.fear.productivity[idx])
    if skirmish and rules.global_skirmish_bonus and rules.resource_skirmish_bonus.get(ware, False):
        prod += 50
    return base_d * (prod / 100.0)


def fear_throughput_multiplier(
    rules: LiveRuleset,
    ware: int,
    fear_level: int = 0,
    skirmish: bool = True,
) -> float:
    """Net throughput ratio at `fear_level` relative to neutral fear 0.

    Combines `ComputeGoodsProduced` delivery boost for negative fear with the
    resting-break frequency penalty (`resting_factor`) for positive fear.
    """
    idx = max(0, min(len(rules.fear.productivity) - 1, fear_level + 5))
    prod = rules.fear.productivity[idx]
    if fear_level <= 0:
        base_f0 = effective_delivery(rules, ware, 0, skirmish)
        if base_f0 <= 0:
            return 1.0
        return effective_delivery(rules, ware, fear_level, skirmish) / base_f0
    # Positive fear keeps trip delivery at F0 baseline but adds worker breaks
    # (OpenSHC ComputeGoodsProduced.cpp: "Lowered productivity means more breaks")
    deficit = max(0.0, (100.0 - prod) / 100.0)
    rest_scale = 1.0 + 0.15 * max(0, rules.fear.resting_factor - 1)
    return max(0.25, 1.0 - deficit * rest_scale)


def monthly_tax_gold(rules: LiveRuleset, tax_level: int, population: int) -> float:
    """Exact OpenSHC `calculateTaxIncomeForPlayer` (0x00459080) & bribe expense (0x00459140).

    Returns signed monthly gold: negative for bribes (below `neutral_level`), 0 at
    `neutral_level`, positive for tax levels above `neutral_level`.
    """
    if population <= 0 or not rules.tax.gold_x100:
        return 0.0
    lvl = max(0, min(len(rules.tax.gold_x100) - 1, tax_level))
    return population * (rules.tax.gold_x100[lvl] / 100.0)


def tax_gold_income(rules: LiveRuleset, tax_level: int, population: int) -> float:
    """Positive monthly gold collected from tax (`0.0` at or below `neutral_level`)."""
    if tax_level <= rules.tax.neutral_level:
        return 0.0
    return max(0.0, monthly_tax_gold(rules, tax_level, population))


def discrete_scaling(
    coverage: int,
    thresholds: tuple[int, ...],
    multipliers: tuple[int, ...],
) -> int:
    """Exact port of UCP3 `rebalancer-1.1.9/templates.lua` `discrete_scaling_code`.

    Integrates piecewise linear slopes `multipliers` across `thresholds` up to `coverage`
    (clamped to [0, thresholds[-1]]) and snaps down to multiples of 25 hundredths/week.
    """
    cov = max(0, int(coverage))
    if not thresholds or not multipliers:
        return 0
    raw = 0
    prev = 0
    for thr, mult in zip(thresholds, multipliers, strict=False):
        span = max(0, min(cov, thr) - prev)
        raw += span * mult
        prev = thr
        if cov < thr:
            break
    return (raw // 25) * 25


def ale_popularity_weekly(rules: LiveRuleset, inns: int, population: int) -> int:
    """Exact OpenSHC `computeAleCoverage` (0x00458E20) + `updatePopularity` ale bonus (1/100 pts)."""
    if inns <= 0 or population <= 0:
        return 0
    coverage = min(100, (inns * rules.ale.coverage_per_inn) // population)
    if rules.ale.multipliers is not None:
        return discrete_scaling(coverage, rules.ale.thresholds, rules.ale.multipliers)
    bonus = 0
    for thr, val in zip(rules.ale.thresholds, rules.ale.bonuses, strict=False):
        if coverage >= thr:
            bonus = val
    return bonus


def religion_popularity_weekly(
    rules: LiveRuleset,
    blessed_pct: int,
    has_church: bool = False,
    has_cathedral: bool = False,
) -> int:
    """Exact OpenSHC `updatePopularity` + `recomputeReligionBonuses` bonus (1/100 pts/week)."""
    pct = max(0, min(100, int(blessed_pct)))
    if rules.religion.multipliers is not None:
        bonus = discrete_scaling(pct, rules.religion.thresholds, rules.religion.multipliers)
    else:
        bonus = 0
        for thr, val in zip(rules.religion.thresholds, rules.religion.bonuses, strict=False):
            if pct >= thr:
                bonus = val
    if has_church:
        bonus += rules.religion.church_bonus
    if has_cathedral:
        bonus += rules.religion.cathedral_bonus
    return max(0, bonus)


def priest_blessed_pct(
    priests: int,
    population: int,
    rules: LiveRuleset = VANILLA,
    avg_walk_tiles: float = 10.0,
    has_inn: bool = False,
) -> int:
    """Steady-state blessed population % grounded in OpenSHC `UpdatePriest.cpp` (0x00566750).

    Each priest blesses up to 4 people per outing (`resourceToDeposit < 4`), sets
    `blessedAmount = 8000` ticks, pauses 300 ticks inside church (`updateTickTracker <= 300`),
    and has a 1/8 chance to visit an inn for 500 ticks when an inn exists.
    """
    if priests <= 0 or population <= 0:
        return 0
    # Base walking ticks/tile (~22 in Vanilla speed 0, ~14 when speed_level >= 1 in Ascension)
    tile_ticks = 14.0 if rules.religion.priest_speed_level >= 1 else 22.0
    bless_anim_ticks = 60.0
    outing_people = 4.0
    church_pause = 300.0
    inn_overhead = (1.0 / 8.0) * (500.0 + 2.0 * avg_walk_tiles * tile_ticks) if has_inn else 0.0
    # Out to town cluster + 3 short hops (~4 tiles each) between clustered peasants + return
    walk_ticks = (2.0 * avg_walk_tiles + (outing_people - 1.0) * 4.0) * tile_ticks
    cycle_ticks = church_pause + walk_ticks + outing_people * bless_anim_ticks + inn_overhead
    blessed_per_priest = outing_people * (rules.religion.bless_duration_ticks / cycle_ticks)
    return min(100, int((priests * blessed_per_priest * 100.0) / population))


def crowding_penalty_weekly(rules: LiveRuleset, crowding: int) -> int:
    """Exact OpenSHC `updatePopularity.cpp` crowding penalty (1/100 pts/week)."""
    for thr, pen in zip(rules.crowding_thresholds, rules.crowding_penalties, strict=False):
        if crowding <= thr:
            return pen
    return rules.crowding_penalties[-1] if rules.crowding_penalties else 0


def weekly_popularity_breakdown(
    rules: LiveRuleset,
    *,
    rations: int = 2,
    food_types_eaten: int = 1,
    has_food: bool = True,
    population: int = 20,
    crowding: int = 100,
    tax_level: int | None = None,
    gold: int = 100,
    fear_level: int = 0,
    ale_inns: int = 0,
    blessed_pct: int = 0,
    has_church: bool = False,
    has_cathedral: bool = False,
    fair: bool = False,
) -> dict[str, int]:
    """Exact OpenSHC `updatePopularity.cpp` (0x0045B830) weekly components in 1/100 pts."""
    # Food + variety
    if population <= 0:
        food_delta = rules.food.ration_pop[-1]
    elif not has_food:
        food_delta = rules.food.ration_pop[0]
    else:
        r_idx = max(0, min(len(rules.food.ration_pop) - 1, rations))
        food_delta = rules.food.ration_pop[r_idx]
    if has_food and rations > 0 and food_types_eaten >= 2:
        v_idx = min(len(rules.food.variety_pop) - 1, food_types_eaten - 2)
        food_delta += rules.food.variety_pop[v_idx]

    # Crowding
    crowd_delta = crowding_penalty_weekly(rules, crowding)

    # Tax (if gold <= 0 and tax_level < neutral_level, OpenSHC clamps to neutral_level!)
    lvl = rules.tax.neutral_level if tax_level is None else tax_level
    lvl = max(0, min(len(rules.tax.pop_weekly) - 1, lvl))
    if lvl < rules.tax.neutral_level and gold <= 0:
        lvl = rules.tax.neutral_level
    tax_delta = rules.tax.pop_weekly[lvl]

    # Fair, Religion, Ale, Fear
    fair_delta = 400 if fair else 0
    rel_delta = religion_popularity_weekly(rules, blessed_pct, has_church, has_cathedral)
    ale_delta = ale_popularity_weekly(rules, ale_inns, population)
    f_idx = max(0, min(len(rules.fear.pop_weekly) - 1, fear_level + 5))
    fear_delta = rules.fear.pop_weekly[f_idx]

    return {
        "food": food_delta,
        "crowding": crowd_delta,
        "tax": tax_delta,
        "fair": fair_delta,
        "religion": rel_delta,
        "ale": ale_delta,
        "fear": fear_delta,
    }


def weekly_popularity_delta(rules: LiveRuleset, **kwargs) -> int:
    """Exact total weekly popularity change in hundredths (`updatePopularity.cpp`)."""
    return sum(weekly_popularity_breakdown(rules, **kwargs).values())


def fear_divisor(population: int, rules: LiveRuleset = VANILLA) -> int:
    """Objects required per 1 fear factor level (`recomputeAllFearFactors.cpp` 0x0040B260).

    Vanilla: `(population >> 4) + 1` (i.e. `population // 16 + 1`).
    Rebalancer `coverage` hook: `1 if population <= 0 else ((population - 1) >> shift) + 1`.
    """
    pop = max(0, int(population))
    shift = max(0, int(rules.fear.coverage_shift))
    if rules.fear.coverage_minus_one:
        return 1 if pop <= 0 else ((pop - 1) >> shift) + 1
    return (pop >> shift) + 1


def fear_objects_needed(population: int, target_level: int, rules: LiveRuleset = VANILLA) -> int:
    """Total good or bad objects required to reach `target_level` in [-5..+5]."""
    level = max(-5, min(5, int(target_level)))
    if level == 0:
        return 0
    return abs(level) * fear_divisor(population, rules)


def fear_combat_multiplier(rules: LiveRuleset, fear_level: int) -> float:
    """Exact `computeDamageFearFactorBonus` (0x005311F0) damage multiplier."""
    idx = max(0, min(len(rules.fear.combat_pct) - 1, fear_level + 5))
    return rules.fear.combat_pct[idx] / 100.0


def quarry_stone_output(
    rules: LiveRuleset = VANILLA,
    fear_level: int = 0,
    skirmish: bool = True,
) -> float:
    """Stone output per quarry per 800-tick game month shared by `ground.py` and `works.py`.

    `UpdateQuarry.cpp` cuts at a fixed animation cadence (`QUARRY_STONE_PER_MONTH = 3.2`
    blocks/month) unaffected by negative fear; positive fear adds worker resting breaks.
    """
    if fear_level <= 0:
        return QUARRY_STONE_PER_MONTH
    return QUARRY_STONE_PER_MONTH * fear_throughput_multiplier(
        rules, RT_STONE, fear_level, skirmish
    )


def quarry_ox_ratio(
    dist: float,
    rules: LiveRuleset = VANILLA,
    fear_level: int = 0,
    skirmish: bool = True,
) -> float:
    """Exact ox tethers required per quarry at distance `dist` to haul full output.

    Shared single source of truth between `ground.py` (`ground.oxen` / `Worth.of`) and
    `works.py` (`works.quarry_oxen_needed`):
      - Vanilla (`ox_load = 12`): ~0.69 at dist 20, ~0.80 at dist 30 (1 ox), ~1.01 at dist 50 (2 oxen)
      - Ascension (`skirmishBonus = False`, `ox_load = 8`): ~1.20 at dist 30 (2 oxen)
    """
    d = max(0.0, float(dist))
    load = effective_delivery(rules, RT_STONE, fear_level, skirmish)
    if load <= 0:
        return 2.0
    trip_ticks = OX_LOAD_BASE_TICKS + OX_TILE_TICKS * d
    if fear_level > 0:
        trip_ticks /= fear_throughput_multiplier(rules, RT_STONE, fear_level, skirmish)
    ox_stone_per_month = load * MONTH_TICKS / trip_ticks
    return quarry_stone_output(rules, fear_level, skirmish) / ox_stone_per_month


def mill_mutex_flour_cap(
    rules: LiveRuleset = VANILLA,
    fear_level: int = 0,
    mill_to_stockpile: float = 6.0,
    skirmish: bool = True,
) -> float:
    """Maximum flour per month one Mill can produce under OpenSHC's single-grinder mutex.

    From `UpdateMill.cpp` (0x00416F80) & `UpdateMiller.cpp:336` (0x00554CC0):
    Only one miller may occupy the mill (`unitID != 0 || killingPitField != 0`), setting
    `outpostRelatedUnk4 = 300` while `UpdateMill` ticks every 2nd tick, and the miller
    always deposits a hardcoded `1` `RT_FLOUR` per cycle (never multiplied by negative fear).
    """
    delivery = 1.0
    # Serial mutex bottleneck vs 3 pipelined millers walking to stockpile
    serial_cycle = MILL_MUTEX_GRIND_TICKS + MILL_HANDOFF_TICKS
    walker_cycle = (serial_cycle + 2.0 * max(1.0, mill_to_stockpile) * MILLER_TILE_TICKS) / 3.0
    effective_cycle = max(serial_cycle, walker_cycle)
    if fear_level > 0:
        effective_cycle /= fear_throughput_multiplier(rules, RT_FLOUR, fear_level, skirmish)
    return delivery * (MONTH_TICKS / effective_cycle)


def worker_cycle_prior(
    chain: int | str,
    dist: float,
    rules: LiveRuleset = VANILLA,
    fear_level: int = 0,
    skirmish: bool = True,
) -> float:
    """OpenSHC physics-grounded prior yield in gold / worker / game-month for any of the 16 chains.

    Used as the Empirical-Bayes prior (`k0 = 4.0`) in `ai/record/yield_memory.py` and in
    balance-agnostic ROI scoring. Returns non-negative gold per worker per month.
    """
    ware = _resolve_chain_ware(chain)
    d = max(1.0, float(dist))
    sell = rules.sell_unit_price(ware)
    if sell <= 0:
        return 0.0
    scale = (
        1.0 if fear_level <= 0 else fear_throughput_multiplier(rules, ware, fear_level, skirmish)
    )

    if ware == RT_WOOD:
        pieces = (
            effective_delivery(rules, RT_WOOD, fear_level, skirmish)
            * MONTH_TICKS
            / (WOOD_WORK_TICKS + WOOD_TILE_TICKS * d)
        )
        return max(0.0, pieces * scale * sell)

    if ware == RT_APPLE:
        pieces = (
            effective_delivery(rules, RT_APPLE, fear_level, skirmish)
            * MONTH_TICKS
            / (APPLE_WORK_TICKS + APPLE_TILE_TICKS * d)
        )
        return max(0.0, pieces * scale * sell)

    if ware == RT_CHEESE:
        pieces = (
            effective_delivery(rules, RT_CHEESE, fear_level, skirmish)
            * MONTH_TICKS
            / (DAIRY_WORK_TICKS + DAIRY_TILE_TICKS * d)
        )
        return max(0.0, pieces * scale * sell)

    if ware == RT_MEAT:
        pieces = (
            effective_delivery(rules, RT_MEAT, fear_level, skirmish)
            * MONTH_TICKS
            / (HUNTER_WORK_TICKS + HUNTER_TILE_TICKS * d)
        )
        return max(0.0, pieces * scale * sell)

    if ware == RT_PITCH:
        pieces = (
            effective_delivery(rules, RT_PITCH, fear_level, skirmish)
            * MONTH_TICKS
            / (PITCH_WORK_TICKS + PITCH_TILE_TICKS * d)
        )
        return max(0.0, pieces * scale * sell)

    if ware == RT_IRON:
        # 2 workers (miner + iron fetcher); double pickup waits for 2 raw ore so fetcher
        # handles longer walks without bottlenecking.
        deliv = effective_delivery(rules, RT_IRON, fear_level, skirmish)
        dig_ticks = 2.0 * IRON_DIG_TICKS if rules.iron_double_pickup else IRON_DIG_TICKS
        trip_ticks = max(dig_ticks, IRON_CARRIER_BASE_TICKS + IRON_TILE_TICKS * d)
        pieces_mine = deliv * MONTH_TICKS / trip_ticks
        return max(0.0, (pieces_mine * scale * sell) / 2.0)

    if ware == RT_STONE:
        # 3 quarry masons + oxen required at `dist` (unified with ground.py & works.py)
        oxen_req = quarry_ox_ratio(d, rules, fear_level, skirmish)
        ox_load = effective_delivery(rules, RT_STONE, fear_level, skirmish)
        trip_ticks = OX_LOAD_BASE_TICKS + OX_TILE_TICKS * d
        if fear_level > 0:
            trip_ticks /= fear_throughput_multiplier(rules, RT_STONE, fear_level, skirmish)
        ox_per_month = ox_load * MONTH_TICKS / trip_ticks
        cut_month = quarry_stone_output(rules, fear_level, skirmish)
        stone_month = min(cut_month, oxen_req * ox_per_month)
        workers = 3.0 + oxen_req
        return max(0.0, (stone_month * sell) / workers)

    if ware == RT_BREAD:
        # Balanced wheat -> mill (mutex) -> bakery flow
        wheat_out = (
            effective_delivery(rules, RT_WHEAT, fear_level, skirmish)
            * MONTH_TICKS
            / (WHEAT_WORK_TICKS + WHEAT_TILE_TICKS * d)
        )
        mill_out = mill_mutex_flour_cap(rules, fear_level, min(d, 10.0), skirmish)
        bread_per_flour = effective_delivery(rules, RT_BREAD, fear_level, skirmish)
        baker_cycles = MONTH_TICKS / (BAKER_WORK_TICKS + BAKER_TILE_TICKS * min(d, 10.0))
        # Workers per unit of flour processed per month:
        # 1/wheat_out wheat farmers + 3/mill_out millers + 1/baker_cycles bakers
        workers_per_flour = (
            (1.0 / max(0.1, wheat_out))
            + (3.0 / max(0.1, mill_out))
            + (1.0 / max(0.1, baker_cycles))
        )
        bread_per_worker = (bread_per_flour / workers_per_flour) * scale
        return max(0.0, bread_per_worker * sell)

    if ware == RT_ALE:
        hops_out = (
            effective_delivery(rules, RT_HOPS, fear_level, skirmish)
            * MONTH_TICKS
            / (HOPS_WORK_TICKS + HOPS_TILE_TICKS * d)
        )
        brew_cycles = MONTH_TICKS / (BREWER_WORK_TICKS + BREWER_TILE_TICKS * min(d, 10.0))
        ale_per_hop = effective_delivery(rules, RT_ALE, fear_level, skirmish)
        workers_per_hop = (1.0 / max(0.1, hops_out)) + (1.0 / max(0.1, brew_cycles))
        ale_per_worker = (ale_per_hop / workers_per_hop) * scale
        return max(0.0, ale_per_worker * sell)

    if ware in WORKSHOP_CRAFT_TICKS:
        craft = WORKSHOP_CRAFT_TICKS[ware]
        wood_in = WORKSHOP_WOOD_INPUT.get(ware, 0)
        iron_in = WORKSHOP_IRON_INPUT.get(ware, 0)
        inputs = wood_in + iron_in + (1 if ware == RT_LEATHERARMOR else 0)
        round_t = (
            craft
            + inputs * (2.0 * min(d, 15.0) * WORKSHOP_TILE_TICKS + WORKSHOP_LOAD_TICKS)
            + 2.0 * min(d, 15.0) * WORKSHOP_TILE_TICKS
            + WORKSHOP_DEPOSIT_TICKS
        )
        deliv = effective_delivery(rules, ware, fear_level, skirmish)
        cow_cost = 0.0
        if ware == RT_LEATHERARMOR:
            # Slaughtering a dairy cow forfeits ~2.5 cheese cycles while a replacement cow regrows
            cheese_deliv = effective_delivery(rules, RT_CHEESE, fear_level, skirmish)
            cow_cost = (2.5 * cheese_deliv / max(1, rules.leather_per_cow)) * rules.sell_unit_price(
                RT_CHEESE
            )
        input_cost = (
            wood_in * rules.buy_unit_price(RT_WOOD)
            + iron_in * rules.sell_unit_price(RT_IRON)
            + cow_cost
        )
        net_round = deliv * sell - input_cost
        return max(0.0, (net_round * MONTH_TICKS / round_t) * scale)

    return 0.0


_CHAIN_NAME_TO_WARE: Mapping[str, int] = {
    "wood": RT_WOOD,
    "fruit": RT_APPLE,
    "apple": RT_APPLE,
    "cheese": RT_CHEESE,
    "dairy": RT_CHEESE,
    "meat": RT_MEAT,
    "hunter": RT_MEAT,
    "bread": RT_BREAD,
    "ale": RT_ALE,
    "beer": RT_ALE,
    "stone": RT_STONE,
    "iron": RT_IRON,
    "pitch": RT_PITCH,
    "bows": RT_BOW,
    "bow": RT_BOW,
    "crossbows": RT_CROSSBOW,
    "crossbow": RT_CROSSBOW,
    "spears": RT_SPEAR,
    "spear": RT_SPEAR,
    "pikes": RT_PIKE,
    "pike": RT_PIKE,
    "maces": RT_MACE,
    "mace": RT_MACE,
    "swords": RT_SWORD,
    "sword": RT_SWORD,
    "leather": RT_LEATHERARMOR,
    "iron_armor": RT_IRONARMOR,
    "armor": RT_IRONARMOR,
}


def _resolve_chain_ware(chain: int | str) -> int:
    if isinstance(chain, int):
        return chain
    key = chain.strip().lower()
    if key in _CHAIN_NAME_TO_WARE:
        return _CHAIN_NAME_TO_WARE[key]
    raise KeyError(f"Unknown economy chain: {chain!r}")


# --- Exact OpenSHC Market Law (getSellResourceAmount.cpp & getSalesPrice.cpp) ---


def sell_batch_amount(stock: int) -> int:
    """Exact OpenSHC `getSellResourceAmount` (0x00458940) sale batch size from current stock.

    Returns `0` if `stock <= 0`, `stock` if `< 5`, `5` if `< 50`, `10` if `< 100`,
    `20` if `< 200`, `50` if `>= 200`.
    """
    s = int(stock)
    if s <= 0:
        return 0
    if s < 5:
        return s
    if s < 50:
        return 5
    if s < 100:
        return 10
    if s < 200:
        return 20
    return 50


def sell_batch_revenue(
    rules: LiveRuleset | None,
    ware: int,
    stock: int,
) -> tuple[int, int]:
    """Exact OpenSHC `getSalesPrice` (0x0045B7F0): `(qty_sold, (sell_table_5 // 5) * qty_sold)`."""
    active = VANILLA if rules is None else rules
    qty = sell_batch_amount(stock)
    if qty <= 0:
        return 0, 0
    sell_table_5 = int(active.resource_sell.get(ware, 0))
    if sell_table_5 <= 0:
        return 0, 0
    return qty, (sell_table_5 // 5) * qty


# --- Exact Integer Tax & Bribe Accumulator Settlement (updateTaxing.cpp) ---


def weekly_tax_accumulator_delta(
    tax_level: int,
    population: int,
    gold: int,
    rules: LiveRuleset | None = None,
) -> tuple[int, int]:
    """Exact OpenSHC weekly `(income_acc_delta, bribe_acc_delta)` before month-end `// 10`.

    Matches `calculateTaxIncomeForPlayer.cpp` (0x00459080),
    `calculateTaxBribeExpenseForPlayer.cpp` (0x00459140), and `rebalancer-1.1.9`
    `install_gold_tax` (`((abs(gold_x100[t]) * P) // 5) >> 3 == (abs(gold_x100[t]) * P) // 40`).
    For Vanilla (`neutral=3`, `gold_x100[t] = 20 * (t - 1)` above neutral / `20 * (5 - t)` below),
    this is identically `(t - 1) * P // 2` for `t > 3` and `(5 - t) * P // 2` for `t < 3`
    when `gold > 0` (`0` when `gold <= 0`).
    """
    active = VANILLA if rules is None else rules
    pop = max(0, int(population))
    if pop <= 0 or not active.tax.gold_x100:
        return 0, 0
    lvl = max(0, min(len(active.tax.gold_x100) - 1, int(tax_level)))
    neutral = active.tax.neutral_level
    if lvl == neutral:
        return 0, 0

    is_vanilla_tax = neutral == 3 and active.tax.gold_x100 == VANILLA.tax.gold_x100
    if lvl > neutral:
        if is_vanilla_tax:
            return ((lvl - 1) * pop) // 2, 0
        rate = abs(int(active.tax.gold_x100[lvl]))
        return (rate * pop) // 40, 0

    # Bribe branch (lvl < neutral): zero gold clamps bribe accumulator delta to 0
    if int(gold) <= 0:
        return 0, 0
    if is_vanilla_tax:
        return 0, ((5 - lvl) * pop) // 2
    rate = abs(int(active.tax.gold_x100[lvl]))
    return 0, (rate * pop) // 40


def settle_monthly_tax(gold: int, income_acc: int, bribe_acc: int) -> tuple[int, int]:
    """Exact OpenSHC `updateTaxing.cpp` month-end settlement (`income // 10 - bribe // 10`, clamped >= 0).

    Returns `(new_gold, net_cash_delta)`.
    """
    old_gold = int(gold)
    income_gold = max(0, int(income_acc)) // 10
    bribe_gold = max(0, int(bribe_acc)) // 10
    new_gold = max(0, old_gold + income_gold - bribe_gold)
    return new_gold, new_gold - old_gold


def exact_monthly_tax_gold(
    tax_level: int,
    population: int,
    gold: int = 100,
    rules: LiveRuleset | None = None,
    weeks: int = 4,
) -> int:
    """Exact integer gold settled after `weeks` (default 4) at fixed `(tax_level, population)`."""
    inc_acc = 0
    bribe_acc = 0
    for _ in range(max(0, int(weeks))):
        di, db = weekly_tax_accumulator_delta(tax_level, population, gold, rules=rules)
        inc_acc += di
        bribe_acc += db
    _, net_delta = settle_monthly_tax(gold, inc_acc, bribe_acc)
    return net_delta


# --- Raw-vs-Delivered Quarry Ox Dispatch Demand (UpdateQuarryWorker.cpp) ---


def quarry_ox_dispatch_demand(
    raw_blocks_per_month: float,
    distance_tiles: float,
    *,
    raw_per_ox: int = 8,
    month_ticks: int = MONTH_TICKS,
    fear_level: int = 0,
    rules: LiveRuleset = VANILLA,
    skirmish: bool = True,
) -> float:
    """Exact ox tether dispatch demand per quarry using raw blocks cut before delivery scaling.

    `OpenSHC/Map/Units/UpdateQuarryWorker.cpp` checks `buildings[workplace].resources[RT_STONE] < 8`
    before calling `ComputeGoodsProduced(ox, 8, TRUE)` on dispatch. Therefore at equal raw
    cutting rates (e.g. `3.2` raw blocks/month at `d = 30`), dispatch demand is
    `raw_blocks_per_month * (1432 + 32 * d) / (raw_per_ox * month_ticks) = 1.196` ox/quarry
    in BOTH Vanilla and Ascension, while the delivery multiplier belongs on stock output.
    """
    raw = max(0.0, float(raw_blocks_per_month))
    d = max(0.0, float(distance_tiles))
    per_ox = max(1, int(raw_per_ox))
    m_ticks = max(1, int(month_ticks))
    trip_ticks = OX_LOAD_BASE_TICKS + OX_TILE_TICKS * d
    if fear_level > 0:
        trip_ticks /= fear_throughput_multiplier(rules, RT_STONE, fear_level, skirmish)
    return raw * trip_ticks / (per_ox * m_ticks)


def quarry_delivered_stone_per_month(
    raw_blocks_per_month: float,
    rules: LiveRuleset = VANILLA,
    fear_level: int = 0,
    skirmish: bool = True,
    *,
    raw_per_ox: int = 8,
) -> float:
    """Delivered stone per month at the stockpile after `ComputeGoodsProduced` dispatch scaling."""
    raw = max(0.0, float(raw_blocks_per_month))
    per_ox = max(1, int(raw_per_ox))
    dispatches = raw / per_ox
    return dispatches * effective_delivery(rules, RT_STONE, fear_level, skirmish)


def quarry_cluster_oxen_required(
    quarries: Iterable[tuple[float, float]],
    *,
    raw_per_ox: int = 8,
    month_ticks: int = MONTH_TICKS,
    fear_level: int = 0,
    rules: LiveRuleset = VANILLA,
    skirmish: bool = True,
) -> int:
    """Minimum executable integer oxen for a quarry cluster: `ceil(sum(demand_i))`."""
    total = sum(
        quarry_ox_dispatch_demand(
            raw_rate,
            dist,
            raw_per_ox=raw_per_ox,
            month_ticks=month_ticks,
            fear_level=fear_level,
            rules=rules,
            skirmish=skirmish,
        )
        for raw_rate, dist in quarries
    )
    return 0 if total <= 0.0 else math.ceil(total)


# --- Exact Combat Damage, Binomial Kill Probability, Height/Scatter & Lethal Lord Check ---

_ARROW_SHOOTERS: frozenset[int] = frozenset({UT_E_ARCHER, UT_A_ARCHER, UT_A_HARCHER})
_BOLT_SHOOTERS: frozenset[int] = frozenset({UT_E_XBOW})
_SLING_SHOOTERS: frozenset[int] = frozenset({UT_A_SLINGER})


def _resolve_combat_rules(rules: CombatRules | LiveRuleset | None) -> CombatRules:
    if rules is None:
        return VANILLA_COMBAT
    if isinstance(rules, CombatRules):
        return rules
    return combat_rules_from_ruleset(rules)


def effective_hit_damage(
    rules: CombatRules | LiveRuleset | None,
    attacker: int | str,
    victim: int,
    *,
    fear_level: int = 0,
) -> int | None:
    """Exact single-hit integer damage after OpenSHC fear and siege-victim halving.

    Returns `None` if base damage is unknown (distinct from explicit `0`).
    `attacker` may be a `UnitType` ID or projectile kind (`"arrow"`, `"bolt"`, `"sling"`).
    """
    combat = _resolve_combat_rules(rules)
    is_projectile = False
    is_lord_melee = False
    base_dmg: int | None = None

    if isinstance(attacker, str):
        kind = attacker.strip().lower()
        if kind in ("arrow", "bow", "archer"):
            base_dmg = combat.arrow_damage_to(victim)
            is_projectile = True
        elif kind in ("bolt", "xbow", "crossbow"):
            base_dmg = combat.bolt_damage_to(victim)
            is_projectile = True
        elif kind in ("sling", "stone", "slinger"):
            base_dmg = combat.sling_damage_to(victim)
            is_projectile = True
        else:
            raise ValueError(f"Unknown projectile attacker kind: {attacker!r}")
    else:
        att_id = int(attacker)
        if att_id in _ARROW_SHOOTERS:
            base_dmg = combat.arrow_damage_to(victim)
            is_projectile = True
        elif att_id in _BOLT_SHOOTERS:
            base_dmg = combat.bolt_damage_to(victim)
            is_projectile = True
        elif att_id in _SLING_SHOOTERS:
            base_dmg = combat.sling_damage_to(victim)
            is_projectile = True
        else:
            base_dmg = combat.melee_damage(att_id, victim)
            is_lord_melee = att_id == UT_LORD

    if base_dmg is None:
        return None
    if base_dmg <= 0:
        return 0

    if is_lord_melee:
        dmg = int(base_dmg)
    else:
        idx = max(0, min(len(combat.fear_combat_pct) - 1, int(fear_level) + 5))
        pct = combat.fear_combat_pct[idx]
        dmg = (int(base_dmg) * pct) // 100

    if is_projectile and victim in SIEGE_UNIT_TYPES:
        dmg //= 2
    return dmg


def combat_shots_to_kill(
    rules: CombatRules | LiveRuleset | None,
    attacker: int | str,
    victim: int,
    *,
    fear_level: int = 0,
) -> int | None:
    """Exact ground, equal-height connecting hits required to kill `victim`.

    Reproduces Astra Section 4.3:
      - V horse archer: 8 arrows / 2 bolts
      - A horse archer: 10 arrows / 3 bolts (2 bolts at +5, 3 at -5)
      - V Euro sword: 167 arrows / 12 bolts
      - A Euro sword: 223 arrows / 14 bolts
    Returns `None` when HP or damage is unknown or effective damage is 0.
    """
    combat = _resolve_combat_rules(rules)
    hp = combat.health_of(victim)
    if hp is None:
        return None
    if hp <= 0:
        return 0
    dmg = effective_hit_damage(combat, attacker, victim, fear_level=fear_level)
    if dmg is None or dmg <= 0:
        return None
    return (hp + dmg - 1) // dmg


def binomial_kill_probability(n_shots: int, p_hit: float, hits_needed: int) -> float:
    """Exact upper binomial tail `Pr[Binomial(n_shots, p_hit) >= hits_needed]` (Section 5.1).

    Example: `binomial_kill_probability(3, 0.8, 2) == 0.896`,
    `binomial_kill_probability(4, 0.8, 2) == 0.9728`.
    """
    n = int(n_shots)
    k = int(hits_needed)
    p = max(0.0, min(1.0, float(p_hit)))
    if k <= 0:
        return 1.0
    if n < k or p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    q = 1.0 - p
    total = 0.0
    if n <= 500:
        for i in range(k, n + 1):
            total += math.comb(n, i) * (p**i) * (q ** (n - i))
    else:
        log_p = math.log(p)
        log_q = math.log(q)
        log_n_fact = math.lgamma(n + 1)
        for i in range(k, n + 1):
            log_term = (
                log_n_fact
                - math.lgamma(i + 1)
                - math.lgamma(n - i + 1)
                + i * log_p
                + (n - i) * log_q
            )
            total += math.exp(log_term)
    return min(1.0, max(0.0, total))


def shots_needed_for_kill_confidence(
    p_hit: float,
    hits_needed: int,
    required_confidence: float = 0.90,
    max_shots: int = 500,
) -> int | None:
    """Smallest integer shot count `n` achieving `binomial_kill_probability(n, p_hit, hits_needed) >= required_confidence`."""
    k = int(hits_needed)
    if k <= 0:
        return 0
    p = max(0.0, min(1.0, float(p_hit)))
    if p <= 0.0:
        return None
    req = max(0.0, min(1.0, float(required_confidence)))
    for n in range(k, max(k, int(max_shots)) + 1):
        if binomial_kill_probability(n, p, k) >= req - 1e-12:
            return n
    return None


def projectile_scatter_and_height_damage(
    h: int,
    starting_height: int,
    target_z: int,
    projectile_kind: str,
    victim_is_oil_engineer: bool = False,
    victim_is_siege: bool = False,
    *,
    base_damage: int | None = None,
) -> dict:
    """Exact OpenSHC `prepareProjectileTarget.cpp` scatter & `processEntityDamageToUnit.cpp` height damage.

    Reproduces Astra Section 5.2 refutation boundaries:
      - `h = 75` -> scatter 75/300 (0.25) vs `h = 76` -> scatter 114/300 (0.38); `h = 90` -> 135/300
      - `target_z - starting_height == 30` -> no uphill reduction (`div = 1`) vs `31` -> `div = 3`
        (or `2` for `ballista`, `20` for oil-carrying engineer)
      - Verified siege-engine victims halve ordinary projectile damage (`siege_victim_divisor = 2`).
    """
    hi = int(h)
    kind = projectile_kind.strip().lower()
    is_siege_proj = kind in (
        "catapult",
        "trebuchet",
        "treb",
        "mangonel",
        "ballista",
        "tower_ballista",
        "et_ballista",
        "fire_ballista",
        "fireballista",
        "fballista",
    )

    # 1. Exact prepareProjectileTarget.cpp scatter numerator over 300
    if hi < 0:
        if kind in ("catapult", "ballista", "tower_ballista", "et_ballista"):
            scatter_num = 20
        elif kind in ("trebuchet", "treb"):
            scatter_num = 50
        elif kind == "mangonel":
            scatter_num = 60
        elif kind in ("fire_ballista", "fireballista", "fballista"):
            scatter_num = 10
        else:
            scatter_num = 0
    else:
        if kind in ("fire_ballista", "fireballista", "fballista"):
            scatter_num = 0
        else:
            s = hi + (hi // 2 if hi > 75 else 0)
            if kind in ("catapult", "ballista", "tower_ballista", "et_ballista"):
                s += 40
            elif kind in ("trebuchet", "treb"):
                s += 60
            elif kind == "mangonel":
                s += 70
            scatter_num = min(280, max(0, s))

    # 2. Exact processEntityDamageToUnit.cpp siege-victim halving & separate uphill height check
    siege_div = 2 if (victim_is_siege and not is_siege_proj) else 1
    height_gap = int(target_z) - int(starting_height)
    uphill_triggered = int(starting_height) < int(target_z) - 30
    if uphill_triggered:
        if victim_is_oil_engineer:
            height_div = 20
        elif kind in ("ballista", "tower_ballista", "et_ballista"):
            height_div = 2
        else:
            height_div = 3
    else:
        height_div = 1

    total_div = siege_div * height_div
    result = {
        "h": hi,
        "projectile_kind": kind,
        "scatter_numerator": scatter_num,
        "scatter_denominator": 300,
        "scatter_probability": scatter_num / 300.0,
        "height_gap": height_gap,
        "uphill_penalty_triggered": uphill_triggered,
        "siege_victim_divisor": siege_div,
        "height_damage_divisor": height_div,
        "total_damage_divisor": total_div,
        "damage_multiplier": 1.0 / total_div,
    }
    if base_damage is not None:
        result["effective_damage"] = (int(base_damage) // siege_div) // height_div
    return result


def lethal_lord_assault_check(
    lord_hp: int,
    attacker_count: int,
    contact_ticks: int,
    damage_per_tick: int,
    *,
    fear_level: int = 0,
    required_confidence: float = 0.90,
    rules: CombatRules | LiveRuleset | None = None,
    attacker_is_lord: bool = False,
    survival_prob: float = 1.0,
    plausible_recovery_hp: int = 0,
    home_survives_prob: float = 1.0,
) -> dict:
    """Falsifiable lethal lord assault test grounded in OpenSHC & Astra Section 6.3.

    Reproduces:
      - 24,000 HP, 60 ticks, V assassin (80/tick, f=0) -> min 5 (4 at +5)
      - 24,000 HP, 60 ticks, A assassin (100/tick, f=0) -> min 4 (3 at +5 with Ascension rules)
      - 24,000 HP, 45 ticks, V assassin (80/tick, f=0) -> min 7
    Uses exact binomial survivor tail `Pr[Binomial(n, survival_prob) >= min_needed]`
    rather than optimistic mean division when `survival_prob < 1.0`.
    """
    combat = _resolve_combat_rules(rules)
    target_hp = max(0, int(lord_hp)) + max(0, int(plausible_recovery_hp))
    ticks = max(0, int(contact_ticks))
    n_att = max(0, int(attacker_count))

    if attacker_is_lord:
        eff_dpt = max(0, int(damage_per_tick))
    else:
        idx = max(0, min(len(combat.fear_combat_pct) - 1, int(fear_level) + 5))
        pct = combat.fear_combat_pct[idx]
        eff_dpt = (max(0, int(damage_per_tick)) * pct) // 100

    dmg_per_att = eff_dpt * ticks
    total_all = n_att * dmg_per_att
    if target_hp <= 0:
        min_needed: int | None = 0
    elif dmg_per_att <= 0:
        min_needed = None
    else:
        min_needed = (target_hp + dmg_per_att - 1) // dmg_per_att

    req_conf = max(0.0, min(1.0, float(required_confidence)))
    home_p = max(0.0, min(1.0, float(home_survives_prob)))
    surv_p = max(0.0, min(1.0, float(survival_prob)))

    if min_needed is None:
        kill_prob = 0.0
        min_for_conf: int | None = None
    else:
        kill_prob = binomial_kill_probability(n_att, surv_p, min_needed)
        # Required conditional kill probability given home_survives_prob
        cond_req = req_conf / home_p if home_p > 0.0 else 2.0
        min_for_conf = (
            shots_needed_for_kill_confidence(surv_p, min_needed, cond_req)
            if cond_req <= 1.0
            else None
        )

    joint_prob = kill_prob * home_p
    commit = min_needed is not None and joint_prob >= req_conf - 1e-12

    return {
        "lord_hp": target_hp,
        "attacker_count": n_att,
        "contact_ticks": ticks,
        "effective_damage_per_tick": eff_dpt,
        "damage_per_attacker": dmg_per_att,
        "total_damage_if_all_survive": total_all,
        "min_attackers_needed": min_needed,
        "min_attackers_for_confidence": min_for_conf,
        "slack_attackers": None if min_needed is None else n_att - min_needed,
        "slack_damage": total_all - target_hp,
        "kill_probability": kill_prob,
        "joint_success_probability": joint_prob,
        "required_confidence": req_conf,
        "commit": commit,
    }
