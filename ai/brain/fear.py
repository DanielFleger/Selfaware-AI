"""Dynamic OpenSHC Fear Factor controller (-5 eco boom <-> +5 combat pivot).

Grounded directly in OpenSHC:
  - `Map/Buildings/BuildingsState/recomputeAllFearFactors.cpp` (0x0040B260)
  - `Map/Units/ComputeGoodsProduced.cpp` (0x00530D70)
  - `Game/GameStateStructures/updateFearFactorProductivity.cpp` (0x00458EC0)
  - `Map/Units/UnitsState/computeDamageFearFactorBonus.cpp` (0x005311F0)
  - `Game/GameStateStructures/updatePopularity.cpp` (0x0045B830)

Balances marginal industrial output gain (up to +50% Vanilla / +80% Ascension at -5)
against tax/arrival opportunity cost and combat damage swing (up to +25% Vanilla / +40%
Ascension at +5). Never drags popularity below `top_arrivals_popularity()` during
population ramp.

100% Python stdlib-only.
"""

from __future__ import annotations

import os
import sys
from typing import Collection, Mapping


def _corpus():
    module = sys.modules.get("ai.corpus")
    if module is not None:
        return module
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if root not in sys.path:
        sys.path.insert(0, root)
    import ai.corpus as corpus

    return corpus


_CORPUS = _corpus()
_SCHEMA = _CORPUS.schema
_PHYS = _CORPUS.openshc_physics
VANILLA = _SCHEMA.VANILLA
BAD_FEAR_BUILDINGS = _SCHEMA.BAD_FEAR_BUILDINGS
BUILDABLE_BAD_FEAR_BUILDINGS = _SCHEMA.BUILDABLE_BAD_FEAR_BUILDINGS
GOOD_FEAR_BUILDINGS = _SCHEMA.GOOD_FEAR_BUILDINGS
BUILDABLE_GOOD_FEAR_BUILDINGS = _SCHEMA.BUILDABLE_GOOD_FEAR_BUILDINGS

HUNDREDTHS = 100
DEFAULT_PAYBACK_MONTHS = 12.0


def objects_needed(population: int, level: int, rules=None) -> int:
    """Exact good or bad buildings needed for `level` in [-5..+5] at `population`."""
    active = VANILLA if rules is None else rules
    return _PHYS.fear_objects_needed(population, level, active)


def building_gold_cost(
    building_id: int,
    rules=None,
    resource_prices: Mapping[int, float] | None = None,
) -> float:
    """Effective gold cost of placing one building (gold + market cost of wood/stone/iron/pitch)."""
    active = VANILLA if rules is None else rules
    wood, stone, iron, pitch, gold = active.building_cost(building_id)
    prices = resource_prices or {}

    def unit_price(ware: int) -> float:
        if ware in prices:
            return float(prices[ware])
        return active.buy_unit_price(ware)

    return (
        float(gold)
        + wood * unit_price(_SCHEMA.RT_WOOD)
        + stone * unit_price(_SCHEMA.RT_STONE)
        + iron * unit_price(_SCHEMA.RT_IRON)
        + pitch * unit_price(_SCHEMA.RT_PITCH)
    )


def cheapest_object(
    sign: int,
    rules=None,
    resource_prices: Mapping[int, float] | None = None,
    available: Collection[int] | None = None,
) -> tuple[int, float]:
    """(building_id, effective_gold_cost) of the cheapest buildable fear object for `sign` (<0 bad, >0 good)."""
    active = VANILLA if rules is None else rules
    buildable = (
        _SCHEMA.BUILDABLE_BAD_FEAR_BUILDINGS if sign < 0 else _SCHEMA.BUILDABLE_GOOD_FEAR_BUILDINGS
    )
    candidates = (
        tuple(bid for bid in buildable if bid in available)
        if available is not None
        else buildable
    )
    priced = [
        (bid, building_gold_cost(bid, active, resource_prices))
        for bid in (candidates or buildable)
        if bid in active.building_costs
    ]
    return min(priced, key=lambda item: (item[1], item[0]))


def _best_tax_gold_for_spare(
    spare_points: float,
    population: int,
    popularity: float,
    growing: bool,
    rules,
) -> float:
    """Monthly tax gold carried by `spare_points` weekly popularity surplus under `rules`."""
    neutral = rules.tax.neutral_level
    top_arrivals = rules.top_arrivals_popularity()
    if growing and popularity < top_arrivals:
        return 0.0
    held = [
        lvl
        for lvl, change in enumerate(rules.tax.pop_weekly)
        if lvl >= neutral and spare_points + change / HUNDREDTHS >= 0.0
    ]
    lvl = max(held, default=neutral)
    if not growing:
        low = rules.tax.low_tax_level
        after_week = popularity + spare_points + rules.tax.pop_weekly[low] / HUNDREDTHS
        if lvl < low and after_week >= 50.0:
            lvl = low
    return _PHYS.tax_gold_income(rules, lvl, population)


def evaluate_level(
    level: int,
    *,
    population: int,
    base_production_gold: float,
    popularity: float = 100.0,
    weekly_change_without_fear: float = 0.0,
    growing: bool = True,
    combat_weight: float = 0.0,
    current_level: int = 0,
    rules=None,
    resource_prices: Mapping[int, float] | None = None,
    payback_months: float = DEFAULT_PAYBACK_MONTHS,
    available: Collection[int] | None = None,
) -> dict:
    """Score a candidate fear factor `level` (-5..+5) in net gold/month equivalent."""
    active = VANILLA if rules is None else rules
    lvl = max(-5, min(5, int(level)))
    idx = lvl + 5
    fear_pop = active.fear.pop_weekly[idx] / HUNDREDTHS
    net_weekly_pop = weekly_change_without_fear + fear_pop

    # 1. Industrial production delta relative to neutral F0 (ComputeGoodsProduced.cpp)
    prod_pct = active.fear.productivity[idx]
    if lvl <= 0:
        # Negative fear adds +(prod_pct - 100)% to effective delivery (averaged across boosted/unboosted)
        prod_ratio = prod_pct / 100.0
    else:
        deficit = max(0.0, (100.0 - prod_pct) / 100.0)
        rest_scale = 1.0 + 0.15 * max(0, active.fear.resting_factor - 1)
        prod_ratio = max(0.25, 1.0 - deficit * rest_scale)
    production_delta = base_production_gold * (prod_ratio - 1.0)

    # 2. Marginal tax delta from fear popularity shift
    tax_now = _best_tax_gold_for_spare(
        weekly_change_without_fear, population, popularity, growing, active
    )
    tax_at_lvl = _best_tax_gold_for_spare(net_weekly_pop, population, popularity, growing, active)
    tax_delta = tax_at_lvl - tax_now

    # 3. Combat damage swing value (e.g. +40% at +5 in Ascension vs -20% at -5!)
    combat_mult = _PHYS.fear_combat_multiplier(active, lvl)
    combat_delta = max(0.0, float(combat_weight)) * (combat_mult - 1.0)

    # 4. Amortized construction / pivot cost for additional fear objects needed
    objs = objects_needed(population, lvl, active)
    if lvl == 0:
        bid, unit_cost, delta_objs = None, 0.0, 0
    else:
        bid, unit_cost = cheapest_object(lvl, active, resource_prices, available=available)
        # If switching sign, existing opposite-side objects must be torn down/outweighed
        already = (
            objects_needed(population, current_level, active) if (current_level * lvl > 0) else 0
        )
        delta_objs = max(0, objs - already)
    amortized_cost = (delta_objs * unit_cost) / max(1.0, float(payback_months))

    # 5. Arrival-speed guard during population ramp
    top_arrivals = active.top_arrivals_popularity()
    projected_pop = popularity + net_weekly_pop
    blocks_arrivals = (
        growing
        and lvl < 0
        and (
            (popularity < top_arrivals and net_weekly_pop <= 0.0)
            or projected_pop < top_arrivals
            or net_weekly_pop < 0.0
        )
    )

    net_score = production_delta + tax_delta + combat_delta - amortized_cost
    mode = "eco_boom" if lvl < 0 else "combat_pivot" if lvl > 0 else "neutral"
    return {
        "level": lvl,
        "mode": mode,
        "objects_needed": objs,
        "delta_objects": delta_objs,
        "building_id": bid,
        "building_code": _SCHEMA.BUILDING_CODE_BY_ID.get(bid) if bid is not None else None,
        "unit_cost": round(unit_cost, 2),
        "production_delta": round(production_delta, 4),
        "tax_delta": round(tax_delta, 4),
        "combat_delta": round(combat_delta, 4),
        "amortized_cost": round(amortized_cost, 4),
        "popularity_delta": round(fear_pop, 4),
        "combat_multiplier": round(combat_mult, 4),
        "blocks_arrivals": blocks_arrivals,
        "net_score": round(net_score, 4),
    }


def target_fear_level(
    *,
    population: int,
    base_production_gold: float,
    popularity: float = 100.0,
    weekly_change_without_fear: float = 0.0,
    growing: bool = True,
    combat_weight: float = 0.0,
    current_level: int = 0,
    rules=None,
    resource_prices: Mapping[int, float] | None = None,
    payback_months: float = DEFAULT_PAYBACK_MONTHS,
    available: Collection[int] | None = None,
) -> dict:
    """Choose the optimal fear factor level in [-5..+5] (eco boom <-> combat pivot).

    Hard safety constraint during population ramp (`growing=True`): never selects a
    negative fear level that drags popularity below `top_arrivals_popularity()`.
    """
    active = VANILLA if rules is None else rules
    evaluated = [
        evaluate_level(
            lvl,
            population=population,
            base_production_gold=base_production_gold,
            popularity=popularity,
            weekly_change_without_fear=weekly_change_without_fear,
            growing=growing,
            combat_weight=combat_weight,
            current_level=current_level,
            rules=active,
            resource_prices=resource_prices,
            payback_months=payback_months,
            available=available,
        )
        for lvl in range(-5, 6)
    ]
    feasible = [entry for entry in evaluated if not entry["blocks_arrivals"]]
    pool = feasible or [entry for entry in evaluated if entry["level"] >= 0]
    return max(
        pool,
        key=lambda e: (e["net_score"], -abs(e["level"] - current_level), -abs(e["level"])),
    )
