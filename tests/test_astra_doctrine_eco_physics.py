"""Acceptance suite for Astra Doctrine OpenSHC eco, household, fear, quarry & combat physics.

Covers every numerical fixture and invariant in ASTRA_MASTER_STRATEGIC_DOCTRINE.md
Sections 1.3, 2.1-2.3, 3.1-3.3, 4.3, 5.1-5.2, 6.2-6.3, and 12.1.
"""

from __future__ import annotations

import json
import os
from dataclasses import replace
from types import MappingProxyType

import pytest

from ai.brain import economy, fear, ground, growth, works
from ai.corpus import balance_fingerprint, probe
from ai.corpus import openshc_physics as phys
from ai.corpus.schema import (
    BT_BATTERINGRAM,
    BT_CATAPULT,
    BT_FIREBALLISTA,
    BT_SHIELD,
    BT_SIEGETOWER,
    BT_TREBUCHET,
    RT_STONE,
    UT_A_ARCHER,
    UT_A_ASSASSIN,
    UT_A_FIRETHROWER,
    UT_A_HARCHER,
    UT_A_SLINGER,
    UT_E_ARCHER,
    UT_E_PIKE,
    UT_E_SWORD,
    UT_E_XBOW,
    UT_LORD,
    UT_S_BALLISTA,
    UT_S_CATAPULT,
    UT_S_FBALLISTA,
    UT_S_MANGONEL,
    UT_S_SHIELD,
    UT_S_TREBUCHET,
    VANILLA,
    VANILLA_COMBAT,
    CombatRules,
    combat_rules_from_ruleset,
)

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


def _load_ascension_pair():
    if not os.path.exists(ASCENSION_JSON):
        pytest.skip(f"Sibling Ascension config not found at {ASCENSION_JSON}")
    with open(ASCENSION_JSON, encoding="utf-8") as handle:
        cfg = json.load(handle)
    rules = probe.from_rebalancer_json(cfg, base=VANILLA, name="ascension_ai")
    combat = combat_rules_from_ruleset(rules, rebalancer_cfg=cfg, provenance="rebalancer_overlay")
    return rules, combat, cfg


# ---------------------------------------------------------------------------
# 1. Exact OpenSHC Market Law & Opening Liquidation (Sections 2.1, 3.3, 12.1)
# ---------------------------------------------------------------------------


def test_market_sell_batch_amount_exact_openshc_thresholds():
    """Section 12.1 fixture: stocks 0/4/5/49/50/99/100/199/200 -> 0/4/5/5/10/10/20/20/50."""
    cases = [
        (-5, 0),
        (0, 0),
        (1, 1),
        (4, 4),
        (5, 5),
        (49, 5),
        (50, 10),
        (99, 10),
        (100, 20),
        (199, 20),
        (200, 50),
        (500, 50),
    ]
    for stock, expected in cases:
        assert phys.sell_batch_amount(stock) == expected


def test_market_sell_batch_revenue_ascension_stone_and_integer_floor():
    """Two Ascension sales from 50 stone: 10 for 70g leaving 40, then 5 for 35g leaving 35 = 105g."""
    asc, _, _ = _load_ascension_pair()

    q1, g1 = phys.sell_batch_revenue(asc, RT_STONE, 50)
    assert (q1, g1) == (10, 70)
    rem1 = 50 - q1
    assert rem1 == 40

    q2, g2 = phys.sell_batch_revenue(asc, RT_STONE, rem1)
    assert (q2, g2) == (5, 35)
    rem2 = rem1 - q2
    assert rem2 == 35
    assert q1 + q2 == 15
    assert g1 + g2 == 105

    # Integer floor per getSalesPrice.cpp: (sell_table_5 // 5) * qty
    synth = replace(
        VANILLA, resource_sell=MappingProxyType({**VANILLA.resource_sell, RT_STONE: 18})
    )
    assert phys.sell_batch_revenue(synth, RT_STONE, 50) == (10, 30)  # (18 // 5) * 10 = 30
    assert phys.sell_batch_revenue(VANILLA, RT_STONE, 0) == (0, 0)

    # No closed buy/sell cycle generates profit on Vanilla or Ascension
    for rules in (VANILLA, asc):
        for ware, buy_5 in rules.resource_buy.items():
            if buy_5 > 0:
                _, rev_5 = phys.sell_batch_revenue(rules, ware, 5)
                assert rev_5 <= buy_5


def test_opening_plan_uses_exact_batch_liquidation_and_name_invariance():
    """0k Ascension sells 10 stone for 70g leaving 40 stone and 25g after 3 dairies; name mutation is invariant."""
    asc, _, _ = _load_ascension_pair()

    # Exact Section 2.1 arithmetic: granary+market+4 hovels+10 huts+7 apples = 99w V, 96w + 105g A
    legacy_order = [(19, 1), (26, 1), (1, 4), (3, 10), (32, 7)]
    v_costs = [sum(VANILLA.building_cost(b)[k] * n for b, n in legacy_order) for k in range(5)]
    a_costs = [sum(asc.building_cost(b)[k] * n for b, n in legacy_order) for k in range(5)]
    assert v_costs == [99, 0, 0, 0, 0]
    assert a_costs == [96, 0, 0, 0, 105]

    # 0k Ascension opening: 3 Dairy Farms (45g) funded by ONE 10-stone sale (70g) -> 40 stone & 25g left!
    plan0 = growth.opening_plan(asc, start_gold=0)
    assert plan0["wood_deadlock"] is False
    assert plan0["counts"].get(growth.DAIRY_FARM, 0) == 3
    assert plan0["final_stone"] == 40
    assert plan0["final_gold"] == pytest.approx(25.0)

    # Name-only mutation produces identical opening actions and final resources
    renamed = replace(asc, name="completely_different_mod_name")
    for sg in (0, 2000, 3000, 10000):
        assert growth.opening_plan(asc, start_gold=sg) == growth.opening_plan(
            renamed, start_gold=sg
        )

    # Synthetic single-price change flips selected best food without any mod-name branch
    dear_cheese = probe.from_rebalancer_json(
        {"resources": {"Cheese": {"sell": 10}, "Fruit": {"sell": 40}}},
        base=asc,
        name="synthetic_fruit_win",
    )
    assert growth.opening_plan(dear_cheese, start_gold=2000)["best_food"] == growth.APPLE_FARM


# ---------------------------------------------------------------------------
# 2. Exact Integer Tax Settlement & 4-Week Household Solver (Sections 3.1, 3.2, 12.1)
# ---------------------------------------------------------------------------


def test_exact_integer_tax_accumulator_and_settlement():
    """Vanilla P=11, t=4 settles to exact 6 gold (not 6.6); zero-gold bribe yields 0; month clamps >= 0."""
    # Vanilla P=11, t=4: (4 - 1) * 11 // 2 = 16 per week -> 64 over 4 weeks -> 64 // 10 = 6 gold!
    assert phys.weekly_tax_accumulator_delta(4, 11, 0, VANILLA) == (16, 0)
    assert phys.settle_monthly_tax(0, 64, 0) == (6, 6)
    assert phys.exact_monthly_tax_gold(4, 11, 0, VANILLA) == 6
    assert phys.monthly_tax_gold(VANILLA, 4, 11) == pytest.approx(6.6)

    # Neutral level adds neither income nor bribe
    assert phys.weekly_tax_accumulator_delta(3, 11, 100, VANILLA) == (0, 0)

    # Bribe with positive gold vs zero gold clamp
    assert phys.weekly_tax_accumulator_delta(2, 11, 50, VANILLA) == (0, 16)
    assert phys.weekly_tax_accumulator_delta(2, 11, 0, VANILLA) == (0, 0)
    assert phys.exact_monthly_tax_gold(2, 11, 50, VANILLA) == -6
    assert phys.exact_monthly_tax_gold(2, 11, 0, VANILLA) == 0

    # Month-end cash clamp at >= 0
    assert phys.settle_monthly_tax(5, 0, 160) == (0, -5)

    # Ascension hooked tax table (neutral=2, t=3 -> 25*60//40=37/wk -> 148//10 = 14g integer!)
    asc, _, _ = _load_ascension_pair()
    assert phys.weekly_tax_accumulator_delta(2, 60, 100, asc) == (0, 0)
    assert phys.weekly_tax_accumulator_delta(3, 60, 100, asc) == (37, 0)
    assert phys.exact_monthly_tax_gold(3, 60, 100, asc) == 14
    assert phys.exact_monthly_tax_gold(8, 60, 100, asc) == 98
    assert phys.weekly_tax_accumulator_delta(0, 11, 100, asc) == (0, 41)
    assert phys.weekly_tax_accumulator_delta(0, 11, 0, asc) == (0, 0)


def test_household_4week_reproduces_section_32_p60_table_vanilla_and_ascension():
    """Verify P=60, 2 working inns (+200), normal rations across all 11 fear levels in V & A."""
    asc, _, _ = _load_ascension_pair()

    expected_v = [
        (-5, 4, 36),
        (-4, 5, 48),
        (-3, 5, 48),
        (-2, 6, 60),
        (-1, 6, 60),
        (0, 7, 72),
        (1, 7, 72),
        (2, 7, 72),
        (3, 7, 72),
        (4, 8, 84),
        (5, 8, 84),
    ]
    for f, exp_t, exp_gold in expected_v:
        sol = economy.solve_household_4week(
            population=60,
            current_pop=10000,
            gold=100,
            food_available=100.0,
            working_inns=2,
            blessed_pct=0,
            fear_level=f,
            rules=VANILLA,
            allowed_rations=(2,),
            require_steady=True,
        )
        assert sol["feasible"] is True
        assert sol["tax_level"] == exp_t, f"Vanilla f={f}: got t={sol['tax_level']}"
        assert sol["cash_delta"] == exp_gold, f"Vanilla f={f}: got cash={sol['cash_delta']}"
        assert sol["next_arrival_step"] == 40

    expected_a = [
        (-5, 3, 14, 15.0),
        (-4, 4, 30, 30.0),
        (-3, 5, 42, 42.0),
        (-2, 5, 42, 42.0),
        (-1, 5, 42, 42.0),
        (0, 6, 60, 60.0),
        (1, 6, 60, 60.0),
        (2, 7, 78, 78.0),
        (3, 7, 78, 78.0),
        (4, 7, 78, 78.0),
        (5, 8, 98, 99.0),
    ]
    for f, exp_t, exp_int_gold, exp_steady_gold in expected_a:
        sol = economy.solve_household_4week(
            population=60,
            current_pop=10000,
            gold=100,
            food_available=100.0,
            working_inns=2,
            blessed_pct=0,
            fear_level=f,
            rules=asc,
            allowed_rations=(2,),
            require_steady=True,
        )
        assert sol["feasible"] is True
        assert sol["tax_level"] == exp_t, f"Ascension f={f}: got t={sol['tax_level']}"
        assert sol["cash_delta"] == exp_int_gold
        assert phys.monthly_tax_gold(asc, sol["tax_level"], 60) == pytest.approx(exp_steady_gold)


def test_household_4week_calendar_order_outage_bribe_clamp_and_arrivals():
    """Verify outage before sample, zero-gold bribe clamp, calendar order, crowding, variety, arrivals."""
    asc, _, _ = _load_ascension_pair()

    # 1. Exact calendar order: week_in_month=3 settles bribe to 0 BEFORE updatePopularity on week 0!
    sol_order = economy.solve_household_4week(
        population=60,
        current_pop=9000,
        gold=1,  # 1 gold gets wiped to 0 at month-end settlement on week 0!
        food_available=100.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=VANILLA,
        week_in_month=3,
        allowed_rations=(2,),
        growing=True,
    )
    # Find the t=0 candidate: on week 0, settlement zeros gold BEFORE popularity -> clamped (+25, not +175)!
    t0_cand = next(c for c in sol_order["candidates"] if c["tax_level"] == 0)
    assert t0_cand["final_gold"] == 0
    assert t0_cand["bribe_clamped_weeks"] == 4
    assert t0_cand["weekly_deltas"] == (25, 25, 25, 25)

    # 2. Food outage right before weekly sample (60 people eat 2.4/wk at normal, only 2.0 in granary!)
    # Starting at pop=5000 with growing=False & gold=0: no tuple holds >=5000 -> recovery fallback picks
    # neutral tax (not a zero-gold clamped bribe) and outage kills the +75 variety bonus (-200 + 25 = -175/wk)!
    sol_outage = economy.solve_household_4week(
        population=60,
        current_pop=5000,
        gold=0,
        food_available=2.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=VANILLA,
        food_types_eaten=4,
        allowed_rations=(2,),
        growing=False,
    )
    assert sol_outage["feasible"] is False
    assert sol_outage["tax_level"] == 3
    assert sol_outage["bribe_clamped_weeks"] == 0
    assert sol_outage["food_outage_weeks"] == 4
    assert sol_outage["weekly_deltas"] == (-175, -175, -175, -175)

    # 2b. Non-monotone synthetic tax table: solver enumerates all levels without monotonicity assumptions
    non_mono_tax = replace(
        VANILLA.tax,
        pop_weekly=(175, 125, 75, 25, -50, -100, -150, -50, -300, -400, -500, -600),
        gold_x100=(-100, -80, -60, 0, 60, 80, 100, 160, 140, 160, 180, 200),
    )
    non_mono_rules = replace(VANILLA, name="non_mono_tax", tax=non_mono_tax)
    sol_non_mono = economy.solve_household_4week(
        population=60,
        current_pop=9500,
        gold=100,
        food_available=100.0,
        working_inns=1,  # +100 ale
        blessed_pct=0,
        fear_level=0,
        rules=non_mono_rules,
        allowed_rations=(2,),
        require_steady=True,
    )
    # Level 7 costs only -50 pop (sustainable with +100 ale) and pays 160/100g, beating level 5 (80/100g)!
    assert sol_non_mono["feasible"] is True
    assert sol_non_mono["tax_level"] == 7

    # 2c. Low-population rescue reset (P<=3, pop<5000 -> 7500) is detected and never planned as a collapse
    sol_lowpop = economy.solve_household_4week(
        population=3,
        current_pop=5000,
        gold=0,
        food_available=0.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=VANILLA,
        allowed_rations=(2,),
        growing=False,
    )
    assert sol_lowpop["feasible"] is False
    assert sol_lowpop["low_pop_reset_hit"] is True

    # 3. Unstaffed inn gives 0 ale; religion + church/cathedral + crowding + arrival steps
    sol_services = economy.solve_household_4week(
        population=60,
        current_pop=5000,
        gold=100,
        food_available=100.0,
        working_inns=0,
        blessed_pct=92,
        fear_level=0,
        rules=asc,
        has_church=True,
        has_cathedral=True,
        crowding=141,  # -150 crowding penalty
        food_types_eaten=4,  # +125 variety in Ascension
        allowed_rations=(2,),
        peasant_clock=2000,
        growing=True,
    )
    # Religion 250 + 30 + 45 = +325, variety +125, crowding -150 = +300 non-tax -> climbs fast!
    assert sol_services["end_pop"] > 5000
    assert sol_services["next_arrival_step"] > 5
    assert sol_services["ticks_to_next_arrival"] == (
        (4000 - 2000 + sol_services["next_arrival_step"] - 1) // sol_services["next_arrival_step"]
    )

    # 4. Arrival step boundary checks at pop 5000 vs 4900 vs 9500
    sol_5000_v = economy.solve_household_4week(
        population=20,
        current_pop=5000,
        gold=0,
        food_available=100.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=VANILLA,
        allowed_rations=(2,),
        growing=False,
    )
    assert sol_5000_v["next_arrival_step"] == 10
    sol_4900_v = economy.solve_household_4week(
        population=20,
        current_pop=4800,
        gold=0,
        food_available=0.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=VANILLA,
        allowed_rations=(0,),
        growing=False,
    )
    assert sol_4900_v["next_arrival_step"] < 0
    assert sol_4900_v["ticks_to_next_arrival"] is None


# ---------------------------------------------------------------------------
# 3. Exact 11-Level Fear Upper-Envelope Solver (Sections 3.2, 12.1)
# ---------------------------------------------------------------------------


def test_fear_net_objects_population_boundaries_and_signed_transitions():
    """P=63->64->65 boundary (Vanilla 20->25->25 vs minus-one hook 20->20->25) & b=-20->+20 = 40."""
    # P = 63, 64, 65 at +5 and -5
    assert [
        fear.fear_net_objects_for_level(5, p, shift=4, minus_one_hook=False) for p in (63, 64, 65)
    ] == [
        20,
        25,
        25,
    ]
    assert [
        fear.fear_net_objects_for_level(5, p, shift=4, minus_one_hook=True) for p in (63, 64, 65)
    ] == [
        20,
        20,
        25,
    ]
    assert fear.fear_net_objects_for_level(-5, 64, shift=4, minus_one_hook=False) == -25
    assert fear.fear_net_objects_for_level(-5, 64, shift=4, minus_one_hook=True) == -20

    # b = -20 -> +20 at P=60 requires 40 net transitions (20 removals + 20 additions)
    b_neg = fear.fear_net_objects_for_level(-5, 60, shift=4, minus_one_hook=False)
    b_pos = fear.fear_net_objects_for_level(5, 60, shift=4, minus_one_hook=False)
    assert (b_neg, b_pos) == (-20, 20)
    assert abs(b_pos - b_neg) == 40

    sol = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=-20,
        affected_neutral_flow_gold_per_month=50.0,
        eligible_combat_opportunity_gold=5000.0,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
    )
    assert sol["current_level"] == -5
    assert sol["levels"][5]["net_transitions"] == 40
    assert sol["levels"][5]["removals"] == 20
    assert sol["levels"][5]["additions"] == 20

    # Surplus at cap: b = -25 -> +20 at P=60 requires 45 net transitions!
    sol_surplus = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=-25,
        affected_neutral_flow_gold_per_month=50.0,
        eligible_combat_opportunity_gold=5000.0,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
    )
    assert sol_surplus["levels"][5]["net_transitions"] == 45
    assert sol_surplus["levels"][-5]["net_transitions"] == 0


def test_fear_upper_envelope_exact_section_32_breakpoints_and_category_filter():
    """Verify 108/180 (V) & 84.375/140.625 (A), intermediate -4 winner, 240/200 B breakpoints, & lord/siege reject."""
    asc, _, _ = _load_ascension_pair()

    # 1. Pure-economy boosted flow thresholds at P=60, 2 inns (+200), B=0, K=0
    v_eco = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=0,
        affected_neutral_flow_gold_per_month=0.0,
        eligible_combat_opportunity_gold=0.0,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
        include_transition_cost=False,
    )
    assert v_eco["pure_eco_m5_vs_0_flow"] == pytest.approx(108.0)
    assert v_eco["pure_eco_m5_vs_all_flow"] == pytest.approx(180.0)

    a_eco = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=0,
        affected_neutral_flow_gold_per_month=0.0,
        eligible_combat_opportunity_gold=0.0,
        baseline_non_fear_pop_weekly=200,
        rules=asc,
        include_transition_cost=False,
    )
    assert a_eco["pure_eco_m5_vs_0_flow"] == pytest.approx(84.375)
    assert a_eco["pure_eco_m5_vs_all_flow"] == pytest.approx(140.625)

    # 2. Intermediate level -4 beats BOTH -5 and 0 at flow = 150 in Vanilla (108 < 150 < 180)!
    v_mid = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=0,
        affected_neutral_flow_gold_per_month=150.0,
        eligible_combat_opportunity_gold=0.0,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
        include_transition_cost=False,
    )
    assert v_mid["optimal_level"] == -4
    assert v_mid["levels"][-4]["E_f"] > v_mid["levels"][-5]["E_f"]
    assert v_mid["levels"][-4]["E_f"] > v_mid["levels"][0]["E_f"]

    # 3. Two-endpoint breakpoint: if E_-5 - E_+5 == 120 -> 240.0 (V, gap 0.50) vs 200.0 (A, gap 0.60)
    # Construct transition_cost overrides so E_-5 - E_+5 == 120 cleanly
    v_base = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=0,
        affected_neutral_flow_gold_per_month=300.0,
        eligible_combat_opportunity_gold=0.0,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
        include_transition_cost=False,
    )
    diff_v = v_base["levels"][-5]["C_f"] - v_base["levels"][5]["C_f"]
    v_120 = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=0,
        affected_neutral_flow_gold_per_month=300.0,
        eligible_combat_opportunity_gold=0.0,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
        transition_cost_by_level={-5: diff_v - 120.0, 5: 0.0},
        include_transition_cost=False,
    )
    assert v_120["two_endpoint_breakpoint_B"] == pytest.approx(240.0)

    a_base = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=0,
        affected_neutral_flow_gold_per_month=300.0,
        eligible_combat_opportunity_gold=0.0,
        baseline_non_fear_pop_weekly=200,
        rules=asc,
        include_transition_cost=False,
    )
    diff_a = a_base["levels"][-5]["C_f"] - a_base["levels"][5]["C_f"]
    a_120 = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=0,
        affected_neutral_flow_gold_per_month=300.0,
        eligible_combat_opportunity_gold=0.0,
        baseline_non_fear_pop_weekly=200,
        rules=asc,
        transition_cost_by_level={-5: diff_a - 120.0, 5: 0.0},
        include_transition_cost=False,
    )
    assert a_120["two_endpoint_breakpoint_B"] == pytest.approx(200.0)

    # 4. Strict eligibility filter: lord_melee & siege_projectile are REJECTED!
    assert fear.is_fear_damage_eligible("non_lord_melee") is True
    assert fear.is_fear_damage_eligible("arrow") is True
    assert fear.is_fear_damage_eligible("bolt") is True
    assert fear.is_fear_damage_eligible("sling") is True
    assert fear.is_fear_damage_eligible("lord_melee") is False
    assert fear.is_fear_damage_eligible("melee", attacker_type=UT_LORD) is False
    assert fear.is_fear_damage_eligible("siege_projectile") is False
    assert fear.is_fear_damage_eligible("catapult") is False

    # Passing huge lord_melee / siege_projectile opportunity MUST NOT trigger +5 combat pivot!
    siege_only = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=-20,
        affected_neutral_flow_gold_per_month=250.0,
        eligible_combat_opportunity_gold=10000.0,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
        damage_category="siege_projectile",
        include_transition_cost=False,
    )
    assert siege_only["effective_combat_opportunity_gold"] == 0.0
    assert siege_only["rejected_combat_opportunity_gold"] == 10000.0
    assert siege_only["optimal_level"] == -5

    mixed_cats = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=-20,
        affected_neutral_flow_gold_per_month=250.0,
        eligible_combat_opportunity_gold=0.0,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
        combat_opportunities={"lord_melee": 5000.0, "siege_projectile": 8000.0, "bolt": 100.0},
        include_transition_cost=False,
    )
    assert mixed_cats["effective_combat_opportunity_gold"] == pytest.approx(100.0)
    assert mixed_cats["rejected_combat_opportunity_gold"] == pytest.approx(13000.0)

    # 5. Upper envelope covers [0, +inf) contiguously & handles non-monotone modded fear combat curves
    env = v_120["upper_envelope"]
    assert len(env) >= 2
    assert env[0]["b_low"] == pytest.approx(0.0)
    assert env[-1]["b_high"] == float("inf")
    for prev_seg, next_seg in zip(env, env[1:], strict=False):
        assert prev_seg["b_high"] == pytest.approx(next_seg["b_low"])

    non_mono_fear = replace(
        VANILLA.fear,
        combat_pct=(75, 80, 85, 90, 95, 100, 105, 150, 115, 120, 125),  # +2 spikes to 150%!
    )
    nm_rules = replace(VANILLA, name="non_mono_fear", fear=non_mono_fear)
    nm_sol = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=0,
        affected_neutral_flow_gold_per_month=50.0,
        eligible_combat_opportunity_gold=500.0,
        baseline_non_fear_pop_weekly=200,
        rules=nm_rules,
        include_transition_cost=False,
    )
    assert nm_sol["optimal_level"] == 2

    # 6. Tie-break prefers current_level at exact indifference
    tie_b = v_120["two_endpoint_breakpoint_B"]
    tie_sol_neg = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=-20,
        affected_neutral_flow_gold_per_month=300.0,
        eligible_combat_opportunity_gold=tie_b,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
        reachable_levels=(-5, 5),
        transition_cost_by_level={-5: diff_v - 120.0, 5: 0.0},
        include_transition_cost=False,
    )
    tie_sol_pos = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=20,
        affected_neutral_flow_gold_per_month=300.0,
        eligible_combat_opportunity_gold=tie_b,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
        reachable_levels=(-5, 5),
        transition_cost_by_level={-5: diff_v - 120.0, 5: 0.0},
        include_transition_cost=False,
    )
    assert tie_sol_neg["optimal_level"] == -5
    assert tie_sol_pos["optimal_level"] == 5


# ---------------------------------------------------------------------------
# 4. Raw-vs-Delivered Quarry Ox Unit Fix (Sections 3.3, 12.1)
# ---------------------------------------------------------------------------


def test_quarry_ox_dispatch_demand_raw_vs_delivered_and_cluster_ceil():
    """UpdateQuarryWorker checks 8 raw blocks BEFORE skirmish boost -> 1.196 ox/quarry in BOTH V & A."""
    asc, _, _ = _load_ascension_pair()

    dem_v = phys.quarry_ox_dispatch_demand(3.2, 30.0, rules=VANILLA)
    dem_a = phys.quarry_ox_dispatch_demand(3.2, 30.0, rules=asc)
    assert dem_v == pytest.approx(3.2 * 2392 / 6400)
    assert dem_v == pytest.approx(1.196)
    assert dem_a == pytest.approx(1.196)
    assert dem_v == pytest.approx(dem_a)

    # Delivery multiplier belongs on stockpile output side (12/dispatch V vs 8/dispatch A at f=0)
    assert phys.quarry_delivered_stone_per_month(3.2, VANILLA, fear_level=0) == pytest.approx(4.8)
    assert phys.quarry_delivered_stone_per_month(3.2, asc, fear_level=0) == pytest.approx(3.2)

    # Cluster integer oxen: ceil(sum(demand_i))
    assert phys.quarry_cluster_oxen_required([(3.2, 30.0)]) == 2
    assert phys.quarry_cluster_oxen_required([(3.2, 30.0), (3.2, 30.0)]) == 3
    assert phys.quarry_cluster_oxen_required([(3.2, 30.0), (3.2, 30.0), (3.2, 30.0)]) == 4
    assert phys.quarry_cluster_oxen_required([]) == 0

    # UpdateQuarryWorker raw-8-block fix: quarry_ox_ratio returns 1.196 for BOTH V & A!
    assert phys.quarry_ox_ratio(30.0, VANILLA) == pytest.approx(1.196)
    assert phys.quarry_ox_ratio(30.0, asc) == pytest.approx(1.196)

    # Cluster rounding in works.py & ground.py: 5 identical Ascension quarries at d=30 need
    # ceil(5 * 1.196) = 6 tethers, NOT 5 * 2 = 10!
    assert works.quarry_oxen_needed(30.0, asc, quarries=5) == 6
    assert works.quarry_oxen_needed(30.0, VANILLA, quarries=5) == 6
    assert ground.quarry_oxen_needed(30.0, asc, quarries=5) == 6
    assert works.quarry_oxen_needed([30.0] * 5, asc) == 6
    assert (
        works.stage(works.STONE, {works.QUARRY: 5, works.OX_TETHER: 5}, {}, rules=asc, dist=30.0)
        == works.OX_TETHER
    )
    assert (
        works.stage(works.STONE, {works.QUARRY: 5, works.OX_TETHER: 6}, {}, rules=asc, dist=30.0)
        == works.QUARRY
    )


# ---------------------------------------------------------------------------
# 5. Provenance-Tagged CombatRules & Exact Combat/Hit/Scatter/Lethal Helpers
# ---------------------------------------------------------------------------


def test_combat_rules_provenance_unknown_vs_zero_and_extreme_height_gate():
    """Verify CombatRules immutability, None vs 0, crew counts, ammo 20 vs 10, & Extreme height gate."""
    asc, asc_combat, cfg = _load_ascension_pair()

    # Unknown (None) vs explicit 0 distinction
    partial = CombatRules(
        name="partial_test",
        provenance="synthetic",
        field_provenance=MappingProxyType({"unit_health": "synthetic"}),
        unit_health=MappingProxyType({UT_E_SWORD: 25000, UT_E_ARCHER: None}),
        unit_arrow_damage=MappingProxyType({UT_E_SWORD: 0, UT_E_ARCHER: None}),
        unit_bolt_damage=MappingProxyType({}),
        unit_sling_damage=MappingProxyType({}),
        unit_base_melee=MappingProxyType({UT_A_ASSASSIN: 250}),
        unit_melee_vs=MappingProxyType({UT_A_ASSASSIN: MappingProxyType({UT_LORD: 0})}),
        unit_shot_cycle_ticks=MappingProxyType({}),
        unit_nominal_range=MappingProxyType({}),
    )
    assert partial.health_of(UT_E_ARCHER) is None
    assert partial.health_of(999) is None
    assert partial.arrow_damage_to(UT_E_SWORD) == 0
    assert partial.arrow_damage_to(UT_E_ARCHER) is None
    assert partial.melee_damage(UT_A_ASSASSIN, UT_LORD) == 0
    assert partial.melee_damage(UT_A_ASSASSIN, UT_E_SWORD) == 250
    assert phys.effective_hit_damage(partial, "arrow", UT_E_SWORD) == 0
    assert phys.effective_hit_damage(partial, "arrow", UT_E_ARCHER) is None
    assert phys.combat_shots_to_kill(partial, "arrow", UT_E_SWORD) is None
    assert phys.combat_shots_to_kill(partial, "arrow", UT_E_ARCHER) is None

    # Frozen immutability
    with pytest.raises(AttributeError):
        VANILLA_COMBAT.siege_ammo_initial = 99  # type: ignore[misc]

    # Melee overrides: assassin vs lord 80 Vanilla / 100 Ascension (despite Ascension baseMelee 250!)
    assert VANILLA_COMBAT.melee_damage(UT_A_ASSASSIN, UT_LORD) == 80
    assert asc_combat.unit_base_melee[UT_A_ASSASSIN] == 250
    assert asc_combat.melee_damage(UT_A_ASSASSIN, UT_LORD) == 100

    # Shot cycles: 129 / 228 / 90 / 78 (and 57 slinger)
    assert VANILLA_COMBAT.shot_cycle_of(UT_E_ARCHER) == 129
    assert VANILLA_COMBAT.shot_cycle_of(UT_E_XBOW) == 228
    assert VANILLA_COMBAT.shot_cycle_of(UT_A_ARCHER) == 90
    assert VANILLA_COMBAT.shot_cycle_of(UT_A_HARCHER) == 78
    assert VANILLA_COMBAT.shot_cycle_of(UT_A_SLINGER) == 57

    # Nominal ranges: 54 V / 40 A for bows/xbows/horse archer; 85/68 treb & ballista; 75/57 cat
    for uid in (UT_E_ARCHER, UT_E_XBOW, UT_A_ARCHER, UT_A_HARCHER):
        assert VANILLA_COMBAT.range_of(uid) == 54
        assert asc_combat.range_of(uid) == 40
    assert (VANILLA_COMBAT.range_of(UT_A_SLINGER), asc_combat.range_of(UT_A_SLINGER)) == (22, 18)
    assert (VANILLA_COMBAT.range_of(UT_A_FIRETHROWER), asc_combat.range_of(UT_A_FIRETHROWER)) == (
        11,
        11,
    )
    assert (VANILLA_COMBAT.range_of(UT_S_CATAPULT), asc_combat.range_of(UT_S_CATAPULT)) == (75, 57)
    assert (VANILLA_COMBAT.range_of(UT_S_TREBUCHET), asc_combat.range_of(UT_S_TREBUCHET)) == (
        85,
        68,
    )
    assert (VANILLA_COMBAT.range_of(UT_S_BALLISTA), asc_combat.range_of(UT_S_BALLISTA)) == (85, 68)
    assert (VANILLA_COMBAT.range_of(UT_S_MANGONEL), asc_combat.range_of(UT_S_MANGONEL)) == (70, 54)
    assert (VANILLA_COMBAT.range_of(UT_S_FBALLISTA), asc_combat.range_of(UT_S_FBALLISTA)) == (
        54,
        39,
    )

    # Siege engineer crew counts (getRequiredEngineerCountForSiegeBuilding.cpp)
    assert VANILLA_COMBAT.required_siege_crew(BT_SHIELD) == 1
    assert VANILLA_COMBAT.required_siege_crew(BT_CATAPULT) == 2
    assert VANILLA_COMBAT.required_siege_crew(BT_FIREBALLISTA) == 2
    assert VANILLA_COMBAT.required_siege_crew(BT_TREBUCHET) == 3
    assert VANILLA_COMBAT.required_siege_crew(BT_BATTERINGRAM) == 4
    assert VANILLA_COMBAT.required_siege_crew(BT_SIEGETOWER) == 4

    # Siege ammo: 20/20 Vanilla vs 10/10 Ascension half-ammo hook
    assert (VANILLA_COMBAT.siege_ammo_initial, VANILLA_COMBAT.siege_ammo_refill) == (20, 20)
    assert (asc_combat.siege_ammo_initial, asc_combat.siege_ammo_refill) == (10, 10)
    assert VANILLA_COMBAT.siege_refill_stone_cost == 10

    # Extreme-only height-advantage gate (rebalancer-1.1.9/init.lua:2049)
    assert cfg["reduce_height_advantage"] is True
    assert asc_combat.reduce_height_advantage_requested is True
    assert asc_combat.reduce_height_advantage_extreme_only is True
    assert asc_combat.is_extreme_edition is False
    assert asc_combat.height_advantage_reduced is False
    asc_extreme = combat_rules_from_ruleset(asc, rebalancer_cfg=cfg, is_extreme_edition=True)
    assert asc_extreme.height_advantage_reduced is True


def test_combat_shots_to_kill_exact_section_43_numbers():
    """Exact Astra Section 4.3 shots-to-kill fixtures across Vanilla, Ascension, fear, & siege halving."""
    asc, asc_combat, _ = _load_ascension_pair()

    # Horse archer: V = 8 arrows / 2 bolts; A = 10 arrows / 3 bolts (2 at +5, 3 at -5)
    assert phys.combat_shots_to_kill(VANILLA_COMBAT, UT_E_ARCHER, UT_A_HARCHER) == 8
    assert phys.combat_shots_to_kill(VANILLA_COMBAT, UT_E_XBOW, UT_A_HARCHER) == 2
    assert phys.combat_shots_to_kill(asc_combat, UT_E_ARCHER, UT_A_HARCHER) == 10
    assert phys.combat_shots_to_kill(asc_combat, UT_E_XBOW, UT_A_HARCHER) == 3
    assert phys.combat_shots_to_kill(asc_combat, UT_E_XBOW, UT_A_HARCHER, fear_level=5) == 2
    assert phys.combat_shots_to_kill(asc_combat, UT_E_XBOW, UT_A_HARCHER, fear_level=-5) == 3
    # LiveRuleset auto-conversion matches CombatRules
    assert phys.combat_shots_to_kill(asc, "bolt", UT_A_HARCHER, fear_level=5) == 2

    # Euro swordsman: V = 167 arrows / 12 bolts; A = 223 arrows / 14 bolts
    assert phys.combat_shots_to_kill(VANILLA_COMBAT, "arrow", UT_E_SWORD) == 167
    assert phys.combat_shots_to_kill(VANILLA_COMBAT, "bolt", UT_E_SWORD) == 12
    assert phys.combat_shots_to_kill(asc_combat, "arrow", UT_E_SWORD) == 223
    assert phys.combat_shots_to_kill(asc_combat, "bolt", UT_E_SWORD) == 14

    # Pikeman vs swordsman exposure reversal (Section 4.3)
    assert phys.combat_shots_to_kill(VANILLA_COMBAT, "arrow", UT_E_PIKE) == 50
    assert phys.combat_shots_to_kill(VANILLA_COMBAT, "bolt", UT_E_PIKE) == 17
    assert phys.combat_shots_to_kill(asc_combat, "bolt", UT_E_PIKE) == 25

    # Siege-engine victim halving for ordinary projectiles (Portable Shield: 400 arrows / 134 bolts)
    assert phys.combat_shots_to_kill(VANILLA_COMBAT, "arrow", UT_S_SHIELD) == 400
    assert phys.combat_shots_to_kill(VANILLA_COMBAT, "bolt", UT_S_SHIELD) == 134

    # Lord melee NEVER receives fear multiplier (processUnitAttackOtherUnit.cpp:34)
    assert phys.effective_hit_damage(VANILLA_COMBAT, UT_LORD, UT_E_SWORD, fear_level=5) == 150
    assert phys.effective_hit_damage(VANILLA_COMBAT, UT_LORD, UT_E_SWORD, fear_level=-5) == 150


def test_binomial_kill_probability_exact_section_51_fixture():
    """2 hits needed @ p=0.8 -> 3 shots = 0.896, 4 shots = 0.9728; 0.90 threshold needs 4."""
    assert phys.binomial_kill_probability(3, 0.8, 2) == pytest.approx(0.896)
    assert phys.binomial_kill_probability(4, 0.8, 2) == pytest.approx(0.9728)
    assert phys.shots_needed_for_kill_confidence(0.8, 2, 0.90) == 4
    assert phys.binomial_kill_probability(1, 0.8, 2) == 0.0
    assert phys.binomial_kill_probability(0, 0.8, 0) == 1.0


def test_projectile_scatter_and_height_damage_exact_section_52_refutation_tests():
    """Verify h=75 vs h=76 scatter jump, h=90 (135/300), and 30 vs 31 damage-height gap."""
    # Refutation test 1: h=75 vs h=76
    r75 = phys.projectile_scatter_and_height_damage(75, 60, 90, "arrow")
    r76 = phys.projectile_scatter_and_height_damage(76, 60, 90, "arrow")
    r90 = phys.projectile_scatter_and_height_damage(90, 60, 90, "arrow")
    assert r75["scatter_numerator"] == 75
    assert r75["scatter_probability"] == pytest.approx(75 / 300)
    assert r76["scatter_numerator"] == 114  # 76 + 76 // 2
    assert r76["scatter_probability"] == pytest.approx(114 / 300)
    assert r90["scatter_numerator"] == 135  # 90 + 45
    assert r90["scatter_probability"] == pytest.approx(135 / 300)

    # Cap at 280/300
    r_cap = phys.projectile_scatter_and_height_damage(250, 0, 250, "arrow")
    assert r_cap["scatter_numerator"] == 280

    # Negative h scatter numerators & fire ballista branch
    assert phys.projectile_scatter_and_height_damage(-10, 90, 80, "arrow")["scatter_numerator"] == 0
    assert (
        phys.projectile_scatter_and_height_damage(-10, 90, 80, "catapult")["scatter_numerator"]
        == 20
    )
    assert (
        phys.projectile_scatter_and_height_damage(-10, 90, 80, "trebuchet")["scatter_numerator"]
        == 50
    )
    assert (
        phys.projectile_scatter_and_height_damage(-10, 90, 80, "mangonel")["scatter_numerator"]
        == 60
    )
    assert (
        phys.projectile_scatter_and_height_damage(-10, 90, 80, "fire_ballista")["scatter_numerator"]
        == 10
    )
    assert (
        phys.projectile_scatter_and_height_damage(90, 0, 90, "fire_ballista")["scatter_numerator"]
        == 0
    )

    # Refutation test 2: height gap 30 (no penalty) vs 31 (div 3 normal, div 2 ballista, div 20 oil engineer)
    gap30 = phys.projectile_scatter_and_height_damage(30, 60, 90, "arrow", base_damage=1200)
    gap31 = phys.projectile_scatter_and_height_damage(31, 59, 90, "arrow", base_damage=1200)
    gap31_bal = phys.projectile_scatter_and_height_damage(31, 59, 90, "ballista", base_damage=1200)
    gap31_oil = phys.projectile_scatter_and_height_damage(
        31, 59, 90, "arrow", victim_is_oil_engineer=True, base_damage=1200
    )
    gap31_siege = phys.projectile_scatter_and_height_damage(
        31, 59, 90, "arrow", victim_is_siege=True, base_damage=1200
    )
    assert gap30["uphill_penalty_triggered"] is False
    assert gap30["height_damage_divisor"] == 1
    assert gap30["effective_damage"] == 1200
    assert gap31["uphill_penalty_triggered"] is True
    assert gap31["height_damage_divisor"] == 3
    assert gap31["effective_damage"] == 400
    assert gap31_bal["height_damage_divisor"] == 2
    assert gap31_bal["effective_damage"] == 600
    assert gap31_oil["height_damage_divisor"] == 20
    assert gap31_oil["effective_damage"] == 60
    assert gap31_siege["siege_victim_divisor"] == 2
    assert gap31_siege["total_damage_divisor"] == 6
    assert gap31_siege["effective_damage"] == 200


def test_lethal_lord_assault_check_exact_section_63_numbers():
    """24,000 HP, 60 ticks: V assassin 80 -> 5 (4 at +5), A assassin 100 -> 4 (3 at +5); 45 ticks -> 7 V."""
    _, asc_combat, _ = _load_ascension_pair()

    # Vanilla neutral: 60 ticks * 80 = 4800 -> min 5 (exact zero slack)
    v5 = phys.lethal_lord_assault_check(24000, 5, 60, 80, fear_level=0, rules=VANILLA_COMBAT)
    assert v5["min_attackers_needed"] == 5
    assert v5["slack_damage"] == 0
    assert v5["commit"] is True

    v4 = phys.lethal_lord_assault_check(24000, 4, 60, 80, fear_level=0, rules=VANILLA_COMBAT)
    assert v4["commit"] is False

    # Ascension neutral: 60 ticks * 100 = 6000 -> min 4
    a4 = phys.lethal_lord_assault_check(24000, 4, 60, 100, fear_level=0, rules=asc_combat)
    assert a4["min_attackers_needed"] == 4
    assert a4["commit"] is True

    # At +5 fear: Vanilla 4, Ascension 3!
    v_p5 = phys.lethal_lord_assault_check(24000, 4, 60, 80, fear_level=5, rules=VANILLA_COMBAT)
    a_p5 = phys.lethal_lord_assault_check(24000, 3, 60, 100, fear_level=5, rules=asc_combat)
    assert v_p5["min_attackers_needed"] == 4 and v_p5["commit"] is True
    assert a_p5["min_attackers_needed"] == 3 and a_p5["commit"] is True

    # Window shrinks to 45 ticks -> 7 Vanilla assassins required!
    v_45 = phys.lethal_lord_assault_check(24000, 6, 45, 80, fear_level=0, rules=VANILLA_COMBAT)
    assert v_45["min_attackers_needed"] == 7
    assert v_45["commit"] is False

    # Survivor distribution vs optimistic mean division: min 5 @ survival_prob=0.8 -> 7 fails (<0.90), 8 passes!
    dist_7 = phys.lethal_lord_assault_check(
        24000, 7, 60, 80, fear_level=0, required_confidence=0.90, survival_prob=0.8
    )
    dist_8 = phys.lethal_lord_assault_check(
        24000, 8, 60, 80, fear_level=0, required_confidence=0.90, survival_prob=0.8
    )
    assert dist_7["commit"] is False
    assert dist_7["kill_probability"] < 0.90
    assert dist_8["commit"] is True
    assert dist_8["min_attackers_for_confidence"] == 8


# ---------------------------------------------------------------------------
# 6. PR #7 Astra & Opus P1/P2 Regressions (Half-Ammo FP, Opening, Fear, 4-Week Pop)
# ---------------------------------------------------------------------------


def test_siege_half_ammo_in_live_ruleset_and_balance_fingerprint():
    """Astra P1: LiveRuleset carries siege_half_ammo and toggling it changes balance_fingerprint."""
    asc, _, _ = _load_ascension_pair()

    assert VANILLA.siege_half_ammo is False
    assert asc.siege_half_ammo is True

    # Toggling siege_half_ammo ALWAYS changes balance_fingerprint
    van_half = replace(VANILLA, siege_half_ammo=True)
    asc_full = replace(asc, siege_half_ammo=False)
    assert balance_fingerprint(van_half) != balance_fingerprint(VANILLA)
    assert balance_fingerprint(asc_full) != balance_fingerprint(asc)
    assert van_half.balance_fingerprint != VANILLA.balance_fingerprint
    assert van_half.is_modded is True

    # from_rebalancer_json populates siege_half_ammo from both siege.enable_half_siege_ammo & enable_half_ammo
    from_nested = probe.from_rebalancer_json(
        {"siege": {"enable_half_siege_ammo": True}}, base=VANILLA, name="nested_half"
    )
    from_alias = probe.from_rebalancer_json(
        {"enable_half_ammo": True}, base=VANILLA, name="alias_half"
    )
    assert from_nested.siege_half_ammo is True
    assert from_alias.siege_half_ammo is True
    assert balance_fingerprint(from_nested) == balance_fingerprint(from_alias)
    assert balance_fingerprint(from_nested) != balance_fingerprint(VANILLA)

    # combat_rules_from_ruleset inherits siege_half_ammo automatically without needing rebalancer_cfg
    comb_from_rules = combat_rules_from_ruleset(asc)
    assert (comb_from_rules.siege_ammo_initial, comb_from_rules.siege_ammo_refill) == (10, 10)
    comb_van = combat_rules_from_ruleset(VANILLA)
    assert (comb_van.siege_ammo_initial, comb_van.siege_ammo_refill) == (20, 20)


def test_opening_plan_zero_food_buildings_sets_peasant_ramp_ready_false():
    """Astra P1: Ascension 0g/50w/50s building 0 food buildings MUST set peasant_ramp_ready=False."""
    asc, _, _ = _load_ascension_pair()
    plan = growth.opening_plan(
        asc,
        start_gold=0,
        start_goods={"wood": 50, "stone": 50, "bread": 40},
    )
    food_built = sum(plan["counts"].get(c, 0) for c, _ in growth._FOOD_CHAINS)
    assert food_built == 0
    assert plan["wood_deadlock"] is False
    assert plan["peasant_ramp_ready"] is False


def test_fear_upper_envelope_empty_reachable_set_returns_safe_fallback():
    """Astra P1: Empty reachable fear set NEVER returns an unreachable optimum."""
    # Case 1: Explicit empty reachable_levels=()
    res_empty = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=-20,  # level -5
        affected_neutral_flow_gold_per_month=250.0,
        eligible_combat_opportunity_gold=5000.0,
        baseline_non_fear_pop_weekly=200,
        rules=VANILLA,
        reachable_levels=(),
    )
    assert res_empty["optimal_level"] == -5
    assert res_empty["current_level"] == -5
    assert res_empty["reachable"] is False
    assert res_empty["actions_needed"] == 0
    assert res_empty["optimal_entry"]["reachable"] is False
    assert res_empty["optimal_entry"]["actions_needed"] == 0
    assert res_empty["optimal_entry"]["net_transitions"] == 0
    assert res_empty["upper_envelope"] == ()

    # Case 2: All 11 levels fail popularity floor (baseline=-1000, required_pop_delta=0)
    res_infeasible = fear.solve_fear_upper_envelope(
        population=60,
        current_balance=8,  # level +2 (divisor=4)
        affected_neutral_flow_gold_per_month=300.0,
        eligible_combat_opportunity_gold=10000.0,
        baseline_non_fear_pop_weekly=-1000,
        rules=VANILLA,
        required_pop_delta=0,
    )
    assert res_infeasible["optimal_level"] == 2
    assert res_infeasible["current_level"] == 2
    assert res_infeasible["reachable"] is False
    assert res_infeasible["actions_needed"] == 0
    assert res_infeasible["optimal_entry"]["reachable"] is False
    assert res_infeasible["optimal_entry"]["actions_needed"] == 0
    assert res_infeasible["upper_envelope"] == ()


def test_household_4week_updates_population_across_weeks_for_arrivals_and_despawns():
    """Opus P2: solve_household_4week updates population across weeks for arrivals & despawns."""
    asc, _, _ = _load_ascension_pair()

    # 1. Arrivals across 4 weeks increase later-week food consumption and tax income
    sol_fixed = economy.solve_household_4week(
        population=20,
        current_pop=10000,
        gold=100,
        food_available=100.0,
        working_inns=1,  # covers 30 -> +200 ale across 20..28
        blessed_pct=0,
        fear_level=0,
        rules=VANILLA,
        allowed_rations=(2,),
        housing_free=0,
        require_steady=True,
        growing=True,
    )
    sol_growing = economy.solve_household_4week(
        population=20,
        current_pop=10000,
        gold=100,
        food_available=100.0,
        working_inns=1,
        blessed_pct=0,
        fear_level=0,
        rules=VANILLA,
        allowed_rations=(2,),
        housing_free=10,
        require_steady=True,
        growing=True,
    )
    assert sol_fixed["projected_arrivals"] == 0
    assert sol_fixed["end_population"] == 20
    # True OpenSHC 2000->4000 spawn clock (`processPeasantSpawnAndDespawnCycle.cpp:46-84`):
    # 4 arrivals/week at step=40 (50 ticks/peasant), capped by housing_free=10 (4+4+2+0 = 10).
    assert sol_growing["projected_arrivals"] == 10
    assert sol_growing["end_population"] == 30
    assert sol_growing["weekly_populations"] == (20, 24, 28, 30)
    # Food consumed rises from 4 * 0.8 = 3.20 to 0.80 + 0.96 + 1.12 + 1.20 = 4.08
    assert sol_fixed["food_consumed"] == pytest.approx(3.2, abs=1e-4)
    assert sol_growing["food_consumed"] == pytest.approx(4.08, abs=1e-4)
    # Tax settled at level 7 rises from (60*4)//10 = 24 to (60+72+84+90)//10 = 30!
    assert sol_fixed["tax_level"] == 7 and sol_fixed["cash_delta"] == 24
    assert sol_growing["tax_level"] == 7 and sol_growing["cash_delta"] == 30
    assert sol_growing["cash_delta"] > sol_fixed["cash_delta"]

    # Default growing=True with housing_free=None also updates population across weeks
    sol_unbounded = economy.solve_household_4week(
        population=20,
        current_pop=10000,
        gold=100,
        food_available=100.0,
        working_inns=1,
        blessed_pct=0,
        fear_level=0,
        rules=VANILLA,
        allowed_rations=(2,),
        growing=True,
    )
    assert sol_unbounded["projected_arrivals"] == 16
    assert sol_unbounded["end_population"] == 36
    assert sol_unbounded["weekly_populations"] == (20, 24, 28, 32)
    assert sol_unbounded["food_consumed"] == pytest.approx(4.16, abs=1e-4)

    # 2. Negative arrival steps (pop < 5000) cleanly simulate despawns without going below 0
    sol_despawn = economy.solve_household_4week(
        population=20,
        current_pop=1000,
        gold=0,
        food_available=0.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=asc,
        allowed_rations=(0,),
        peasant_clock=2000,
        growing=False,
    )
    assert sol_despawn["next_arrival_step"] < 0
    assert sol_despawn["projected_despawns"] >= 4
    assert 0 <= sol_despawn["end_population"] < 20
    assert sol_despawn["net_population_change"] == -sol_despawn["projected_despawns"]

    # Despawns clamp cleanly at 0 population even when starting with very few peasants
    sol_floor = economy.solve_household_4week(
        population=1,
        current_pop=400,
        gold=0,
        food_available=0.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=asc,
        allowed_rations=(0,),
        peasant_clock=0,
        growing=False,
    )
    assert sol_floor["end_population"] >= 0
