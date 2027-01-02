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
        tuple(bid for bid in buildable if bid in available) if available is not None else buildable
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


# --- Exact 11-Level Fear Upper-Envelope Solver (Astra Doctrine Section 3.2) ---

ELIGIBLE_FEAR_DAMAGE_CATEGORIES: frozenset[str] = frozenset(
    {"eligible", "melee", "non_lord_melee", "arrow", "bolt", "sling", "stone"}
)
INELIGIBLE_FEAR_DAMAGE_CATEGORIES: frozenset[str] = frozenset(
    {
        "lord_melee",
        "siege_projectile",
        "catapult",
        "trebuchet",
        "mangonel",
        "ballista",
        "tower_ballista",
        "fire_ballista",
        "fire",
        "building",
        "hp",
    }
)


def fear_net_objects_for_level(
    level: int,
    population: int,
    *,
    shift: int = 4,
    minus_one_hook: bool = False,
) -> int:
    """Signed net fear object balance `b = good - bad` required for `level` in [-5..+5].

    Uses OpenSHC `recomputeAllFearFactors.cpp` divisor:
      `d(P) = 1 + ((max(P - 1, 0) if minus_one_hook else P) >> shift)`.
    At `P = 64, shift = 4`: Vanilla (`minus_one_hook=False`) needs `+/-25` objects,
    while the rebalancer minus-one hook (`minus_one_hook=True`) needs `+/-20`.
    At `P = 60`: `b = -20 -> +20` requires `abs(20 - (-20)) = 40` net transitions.
    """
    lvl = max(-5, min(5, int(level)))
    if lvl == 0:
        return 0
    pop = max(0, int(population))
    s = max(0, int(shift))
    adj = max(pop - 1, 0) if minus_one_hook else pop
    divisor = 1 + (adj >> s)
    return lvl * divisor


def fear_level_from_balance(
    balance: int,
    population: int,
    *,
    shift: int = 4,
    minus_one_hook: bool = False,
) -> int:
    """Exact OpenSHC fear level `f = clamp(sign(b) * floor(|b| / d(P)), -5, 5)`."""
    pop = max(0, int(population))
    s = max(0, int(shift))
    adj = max(pop - 1, 0) if minus_one_hook else pop
    divisor = 1 + (adj >> s)
    b = int(balance)
    if b == 0:
        return 0
    sign = 1 if b > 0 else -1
    return max(-5, min(5, sign * (abs(b) // divisor)))


def is_fear_damage_eligible(category: str, *, attacker_type: int | None = None) -> bool:
    """Return True ONLY for eligible non-lord melee and ordinary arrow/bolt/sling damage.

    Explicitly rejects lord melee (`processUnitAttackOtherUnit.cpp:34`), siege projectiles
    (`processEntityDamageToUnit.cpp:215`), fire, building damage, and HP.
    """
    if attacker_type == _SCHEMA.UT_LORD:
        return False
    cat = category.strip().lower()
    if cat in INELIGIBLE_FEAR_DAMAGE_CATEGORIES:
        return False
    return cat in ELIGIBLE_FEAR_DAMAGE_CATEGORIES


def _transition_plan_for_level(
    current_balance: int,
    target_level: int,
    population: int,
    *,
    shift: int,
    minus_one_hook: bool,
) -> tuple[int, int, int, int]:
    """Compute `(target_balance, net_transitions, removals, additions)` from `current_balance`.

    Accounts for actual object count including remainder and surplus at the cap:
    moving from `b = -20` to `f = +5` at `P = 60` yields `target_b = +20`,
    `net_transitions = 40` (`20` removals + `20` additions).
    """
    cur_b = int(current_balance)
    pop = max(0, int(population))
    adj = max(pop - 1, 0) if minus_one_hook else pop
    d = 1 + (adj >> max(0, int(shift)))
    lvl = max(-5, min(5, int(target_level)))

    if lvl == 5:
        lo, hi = 5 * d, None
    elif lvl == -5:
        lo, hi = None, -5 * d
    elif lvl > 0:
        lo, hi = lvl * d, (lvl + 1) * d - 1
    elif lvl < 0:
        lo, hi = (lvl - 1) * d + 1, lvl * d
    else:
        lo, hi = -(d - 1), d - 1

    if lo is not None and cur_b < lo:
        target_b = lo
    elif hi is not None and cur_b > hi:
        target_b = hi
    else:
        target_b = cur_b

    delta = target_b - cur_b
    net_transitions = abs(delta)
    if delta == 0:
        return target_b, 0, 0, 0
    if cur_b * target_b < 0:
        # Crosses zero: remove all existing opposite-sign objects, then build target-side objects
        removals = abs(cur_b)
        additions = abs(target_b)
        return target_b, net_transitions, removals, additions
    if abs(target_b) < abs(cur_b):
        # Moving toward neutral on the same side: pure removals
        return target_b, net_transitions, net_transitions, 0
    # Expanding further on the same side (or starting from 0): pure additions
    return target_b, net_transitions, 0, net_transitions


def solve_fear_upper_envelope(
    population: int,
    current_balance: int,
    affected_neutral_flow_gold_per_month: float,
    eligible_combat_opportunity_gold: float,
    baseline_non_fear_pop_weekly: int,
    rules=None,
    *,
    horizon_months: float = 1.0,
    skirmish_boosted: bool = True,
    damage_category: str = "eligible",
    attacker_type: int | None = None,
    combat_opportunities: Mapping[str, float] | None = None,
    include_transition_cost: bool = True,
    can_remove_existing: bool = True,
    removal_cost_per_object: float = 0.0,
    transition_cost_by_level: Mapping[int, float] | None = None,
    resource_prices: Mapping[int, float] | None = None,
    available: Collection[int] | None = None,
    required_pop_delta: int = 0,
    exact_tax_settlement: bool = False,
    reachable_levels: Collection[int] | None = None,
) -> dict:
    """Exact 11-level fear upper-envelope solver `J_f = E_f + B * (m_f - 1)` (Section 3.2).

    Evaluates all reachable levels `f in -5..+5`:
      - Exact discrete tax optimization at `baseline_non_fear_pop_weekly + fear_pop[f]`
      - Boosted-flow throughput delta (`r_f - 1`) on `affected_neutral_flow_gold_per_month`
      - Exact signed transition accounting `abs(target_b - current_b)` from `current_balance`
      - Strict combat-category filtering: `m_f` applies ONLY to eligible non-lord melee
        and ordinary arrow/bolt/sling damage (explicitly rejecting lord melee and siege
        projectiles)
      - Exact pairwise upper-envelope intervals over `B >= 0`, two-endpoint breakpoint,
        and all-10-inequality pure-economy flow threshold for `-5`.
    """
    active = VANILLA if rules is None else rules
    pop = max(0, int(population))
    cur_b = int(current_balance)
    shift = active.fear.coverage_shift
    minus_one = active.fear.coverage_minus_one
    cur_lvl = fear_level_from_balance(cur_b, pop, shift=shift, minus_one_hook=minus_one)
    horizon = max(1e-9, float(horizon_months))
    flow = max(0.0, float(affected_neutral_flow_gold_per_month))

    # Filter combat opportunity gold strictly to eligible damage categories
    rejected_combat = 0.0
    if combat_opportunities is not None:
        eff_b = 0.0
        for cat, val in combat_opportunities.items():
            v = max(0.0, float(val))
            if is_fear_damage_eligible(cat, attacker_type=attacker_type):
                eff_b += v
            else:
                rejected_combat += v
    else:
        raw_b = max(0.0, float(eligible_combat_opportunity_gold))
        if is_fear_damage_eligible(damage_category, attacker_type=attacker_type):
            eff_b = raw_b
        else:
            eff_b = 0.0
            rejected_combat = raw_b

    _, bad_unit_cost = cheapest_object(-1, active, resource_prices, available=available)
    _, good_unit_cost = cheapest_object(+1, active, resource_prices, available=available)

    base_prod_0 = 150.0 if skirmish_boosted else 100.0
    allowed_set = (
        frozenset(max(-5, min(5, int(f))) for f in reachable_levels)
        if reachable_levels is not None
        else frozenset(range(-5, 6))
    )

    levels: dict[int, dict] = {}
    for f in range(-5, 6):
        idx = f + 5
        # 1. Exact discrete tax gold at level f
        spare_f = int(baseline_non_fear_pop_weekly) + active.fear.pop_weekly[idx]
        feasible_taxes = [
            t
            for t, t_dp in enumerate(active.tax.pop_weekly)
            if t >= active.tax.neutral_level and spare_f + t_dp >= int(required_pop_delta)
        ]
        if feasible_taxes:
            if exact_tax_settlement:
                best_t = max(
                    feasible_taxes,
                    key=lambda t: (
                        _PHYS.exact_monthly_tax_gold(t, pop, 100, active),
                        active.tax.gold_x100[t],
                        -t,
                    ),
                )
            else:
                best_t = max(feasible_taxes, key=lambda t: (active.tax.gold_x100[t], -t))
            steady_tax_mo = _PHYS.monthly_tax_gold(active, best_t, pop)
            exact_tax_mo = float(_PHYS.exact_monthly_tax_gold(best_t, pop, 100, active))
            tax_mo = exact_tax_mo if exact_tax_settlement else steady_tax_mo
        else:
            best_t = None
            steady_tax_mo = 0.0
            exact_tax_mo = 0.0
            tax_mo = 0.0

        # 2. Throughput ratio r_f on affected neutral flow
        prod_pct = active.fear.productivity[idx]
        if f <= 0:
            eff_prod = max(100, prod_pct) + (50 if skirmish_boosted else 0)
            r_f = eff_prod / base_prod_0
        else:
            deficit = max(0.0, (100.0 - prod_pct) / 100.0)
            rest_scale = 1.0 + 0.15 * max(0, active.fear.resting_factor - 1)
            r_f = max(0.25, 1.0 - deficit * rest_scale)

        flow_delta_mo = flow * (r_f - 1.0)
        c_f = horizon * (tax_mo + flow * r_f)

        # 3. Signed net object transition accounting & transition cost K_f
        target_b, net_trans, removals, additions = _transition_plan_for_level(
            cur_b, f, pop, shift=shift, minus_one_hook=minus_one
        )
        if transition_cost_by_level is not None and f in transition_cost_by_level:
            k_f = float(transition_cost_by_level[f])
        elif not include_transition_cost or net_trans == 0:
            k_f = 0.0
        else:
            add_unit = good_unit_cost if target_b > 0 else bad_unit_cost
            if can_remove_existing:
                rem_unit = min(float(removal_cost_per_object), add_unit)
                k_f = removals * rem_unit + additions * add_unit
            else:
                k_f = net_trans * add_unit

        e_f = c_f - k_f
        m_f = active.fear.combat_pct[idx] / 100.0
        j_f = e_f + eff_b * (m_f - 1.0)
        is_reachable = f in allowed_set and best_t is not None

        levels[f] = {
            "level": f,
            "reachable": is_reachable,
            "tax_level": best_t,
            "tax_gold_monthly": round(steady_tax_mo, 4),
            "exact_tax_gold_monthly": exact_tax_mo,
            "throughput_ratio": r_f,
            "flow_delta_monthly": round(flow_delta_mo, 4),
            "target_balance": target_b,
            "net_transitions": net_trans,
            "actions_needed": net_trans,
            "removals": removals,
            "additions": additions,
            "C_f": c_f,
            "K_f": k_f,
            "E_f": e_f,
            "m_f": m_f,
            "J_f": j_f,
        }

    pool = [entry for entry in levels.values() if entry["reachable"]]
    if not pool:
        # Fail-closed safe fallback: NEVER return an unreachable optimum when no level is
        # reachable! Stay at `current_level` with `reachable=False` and `actions_needed=0`.
        for entry in levels.values():
            entry["on_upper_envelope"] = False
            entry["b_interval"] = None
        fallback = dict(levels[cur_lvl])
        fallback["reachable"] = False
        fallback["target_balance"] = cur_b
        fallback["net_transitions"] = 0
        fallback["actions_needed"] = 0
        fallback["removals"] = 0
        fallback["additions"] = 0
        fallback["on_upper_envelope"] = False
        fallback["b_interval"] = None
        return {
            "optimal_level": cur_lvl,
            "reachable": False,
            "actions_needed": 0,
            "current_level": cur_lvl,
            "current_balance": cur_b,
            "effective_combat_opportunity_gold": eff_b,
            "rejected_combat_opportunity_gold": rejected_combat,
            "optimal_entry": fallback,
            "levels": levels,
            "upper_envelope": (),
            "two_endpoint_breakpoint_B": None,
            "pure_eco_m5_vs_0_flow": None,
            "pure_eco_m5_vs_all_flow": None,
        }

    # 4. Exact pairwise upper-envelope intervals over B >= 0 (no monotonicity assumed)
    envelope: list[dict] = []
    for entry in levels.values():
        entry["on_upper_envelope"] = False
        entry["b_interval"] = None
    for entry in pool:
        f = entry["level"]
        m_f, e_f = entry["m_f"], entry["E_f"]
        b_low = 0.0
        b_high = float("inf")
        viable = True
        for other in pool:
            j = other["level"]
            if j == f:
                continue
            dm = m_f - other["m_f"]
            de = other["E_f"] - e_f
            if abs(dm) <= 1e-12:
                if de > 1e-12:
                    viable = False
                    break
            elif dm > 0.0:
                b_low = max(b_low, de / dm)
            else:
                b_high = min(b_high, de / dm)
        on_env = viable and b_low <= b_high + 1e-12
        entry["on_upper_envelope"] = on_env
        entry["b_interval"] = (b_low, b_high) if on_env else None
        if on_env:
            envelope.append(
                {
                    "level": f,
                    "b_low": b_low,
                    "b_high": b_high,
                    "E_f": e_f,
                    "m_f": m_f,
                }
            )
    envelope.sort(key=lambda item: (item["b_low"], item["m_f"], item["level"]))

    # 5. Two-endpoint breakpoint (+5 vs -5) & pure-economy all-10-inequality threshold for -5
    e_m5, m_m5 = levels[-5]["E_f"], levels[-5]["m_f"]
    e_p5, m_p5 = levels[5]["E_f"], levels[5]["m_f"]
    two_endpoint_b = (e_m5 - e_p5) / (m_p5 - m_m5) if (m_p5 - m_m5) > 1e-12 else None

    # Pure economy flow threshold X for -5 to beat j = 0 and all j != -5 at B = 0:
    # X * horizon * (r_-5 - r_j) >= horizon * (tax_j - tax_-5) + (K_-5 - K_j)
    r_m5 = levels[-5]["throughput_ratio"]
    tax_m5 = (
        levels[-5]["exact_tax_gold_monthly"]
        if exact_tax_settlement
        else levels[-5]["tax_gold_monthly"]
    )
    k_m5 = levels[-5]["K_f"]
    m5_vs_0_flow: float | None = None
    m5_vs_all_flow: float | None = 0.0 if levels[-5]["reachable"] else None
    for j in range(-4, 6):
        if not levels[-5]["reachable"] or not levels[j]["reachable"]:
            continue
        r_j = levels[j]["throughput_ratio"]
        tax_j = (
            levels[j]["exact_tax_gold_monthly"]
            if exact_tax_settlement
            else levels[j]["tax_gold_monthly"]
        )
        k_j = levels[j]["K_f"]
        rhs = horizon * (tax_j - tax_m5) + (k_m5 - k_j)
        denom = horizon * (r_m5 - r_j)
        if denom <= 1e-12:
            if rhs > 1e-12:
                m5_vs_all_flow = None
                if j == 0:
                    m5_vs_0_flow = None
        else:
            req_x = max(0.0, rhs / denom)
            if j == 0:
                m5_vs_0_flow = req_x
            if m5_vs_all_flow is not None:
                m5_vs_all_flow = max(m5_vs_all_flow, req_x)

    # 6. Optimal level at eff_b (prefer current_level on ties within 1e-9)
    max_j = max(e["J_f"] for e in pool)
    tied = [e for e in pool if abs(e["J_f"] - max_j) <= 1e-9]
    best = min(
        tied,
        key=lambda e: (
            e["level"] != cur_lvl,
            abs(e["level"] - cur_lvl),
            abs(e["level"]),
        ),
    )

    return {
        "optimal_level": best["level"],
        "reachable": True,
        "actions_needed": best["net_transitions"],
        "current_level": cur_lvl,
        "current_balance": cur_b,
        "effective_combat_opportunity_gold": eff_b,
        "rejected_combat_opportunity_gold": rejected_combat,
        "optimal_entry": best,
        "levels": levels,
        "upper_envelope": tuple(envelope),
        "two_endpoint_breakpoint_B": two_endpoint_b,
        "pure_eco_m5_vs_0_flow": m5_vs_0_flow,
        "pure_eco_m5_vs_all_flow": m5_vs_all_flow,
    }
