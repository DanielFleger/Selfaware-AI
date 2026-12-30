"""Acceptance Tests for Astra Strategic Doctrine Orders #1, #14, and #15.

Covers every Section 12.1 requirement across:
- Order #1 (`ai/mind/decision.py`): 24-campfire idle-peasant launch-lock removal,
  capped future recruitment reserve, immediate home-crisis survival preemption
  independent of dwell, and unmasked payback vs forecast horizon observability.
- Order #14 (`ai/mind/author.py`): 10-axis `strategy-author.v1` compiler to strict
  v2 `AIPackV2` + separate `operation_policy`, fail-closed validation, 3 deterministic
  scenario traces, and 10x10 single-axis orthogonality Jacobian across all 5 templates.
- Order #15 (`tools/league/{schedule,ratings,hillclimb}.py`): 2v2 4-game mirrored
  parent blocks, FFA4 12-game 3-order Latin squares (`ABCD`/`ACBD`/`ABDC`),
  equal-weighted 24-slice fitness with missing-cell detection, paired-difference
  parent-block bootstrap CIs, and live-provenance competitive promotion gating.
"""

from __future__ import annotations

import copy
import math
from typing import Any

import pytest

from ai import facts
from ai.mind.author import (
    AUTHOR_AXES,
    AUTHOR_SCHEMA_VERSION,
    VALID_TEMPLATES,
    AuthorSpec,
    AuthorValidationError,
    compile_author_spec,
    compute_orthogonality_jacobian,
)
from ai.mind.decision import (
    CAMPFIRE_CAPACITY,
    LORD_CRITICAL_HP_FRAC,
    DecisionContext,
    MindEngine,
)
from ai.mind.profile import load_all_personalities, validate_pack
from ai.observe.seat_view import build_seat_view
from tools.league.diversity import StrategyFingerprint
from tools.league.hillclimb import evaluate_competitive_promotion
from tools.league.ratings import (
    DEFAULT_24_SLICE_CELLS,
    MatchOutcome,
    compute_balanced_slice_fitness,
    paired_difference_bootstrap_ci,
)
from tools.league.schedule import (
    MatchSpec,
    generate_2v2_mirrored_blocks,
    generate_ffa4_three_order_latin_squares,
    validate_parent_block_fairness,
    validate_schedule_fairness,
)

# ---------------------------------------------------------------------------
# Helpers for Order #1 L0 SeatView Construction
# ---------------------------------------------------------------------------


def _build_l0_view(
    *,
    tick: int = 1600,
    gold: int = 1200,
    wood: int = 90,
    food: int = 100,
    popularity: int = 8200,
    idle_peasants: int = 0,
    own_lord_hp: int = 150000,
    own_combat_count: int = 8,
    own_unit_hp: int = 500,
    enemy_units: list[dict[str, Any]] | None = None,
) -> Any:
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = gold
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = wood
    goods[facts.EYE_GOODS_INDEX["STONE"]] = 40
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = food

    raw_view = {
        "tick": tick,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "seat_kind": "samurai",
                "popularity": popularity,
                "population": 40,
                "housing": 48,
                "tax_level": 4,
                "rations": 2,
                "goods": goods,
            },
            {"slot": 2, "team": 2, "seat_kind": "human", "goods": [0] * 24},
        ],
        "units": {
            f"1:{facts.PEASANT}": idle_peasants,
            f"1:{facts.LORD}": 1,
            f"2:{facts.LORD}": 1,
        },
        "buildings": {"1:8": 1, "1:12": 2, "1:19": 1, "1:26": 1, "2:8": 1},
    }
    raw_units: list[dict[str, Any]] = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": own_lord_hp},
        {"nr": 2, "owner": 2, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
    ]
    for i in range(own_combat_count):
        raw_units.append(
            {
                "nr": 10 + i,
                "owner": 1,
                "type": facts.SWORDSMAN,
                "x": 108 + i,
                "y": 102,
                "health": own_unit_hp,
            }
        )
    if enemy_units:
        raw_units.extend(enemy_units)
    else:
        raw_units.append(
            {"nr": 50, "owner": 2, "type": facts.ARAB_ARCHER, "x": 260, "y": 260, "health": 120}
        )

    return build_seat_view(
        raw_view,
        raw_units,
        {1: (100, 100), 2: (280, 280)},
        1,
        fairness="fair_human_strict",
    )


# ---------------------------------------------------------------------------
# Order #1: Campfire Launch Lock Removal, Home-Crisis Preemption & Unmasked Payback
# ---------------------------------------------------------------------------


def test_order1_ready_wave_launches_at_zero_idle_peasants_for_all_personalities():
    """Section 12.1: At 0/24 idle peasants, an already-ready wave MUST launch (never deadlocked)."""
    packs = load_all_personalities()
    assert packs["eco_boomer"].military.spare_peasant_raid_floor == 28
    assert packs["siege_fortress"].military.spare_peasant_raid_floor == 36

    sv_zero_idle = _build_l0_view(
        tick=2000,
        gold=2000,
        idle_peasants=0,
        own_combat_count=10,
        own_unit_hp=600,
    )
    for pid, pack in packs.items():
        engine = MindEngine(pack)
        bundle = engine.evaluate(sv_zero_idle, context=DecisionContext(open_front_targets=3))
        mil = bundle.military_intent
        assert mil.params["deployment_ready"] is True, pid
        assert mil.params["commit_attack"] is True, pid
        assert mil.params["recruit_reserve_met"] is False, pid
        assert mil.action.startswith(("focused_strike:", "multi_front_strike:")), (
            f"{pid} deadlocked ready army at 0/24 idle peasants: action={mil.action}"
        )

    # Counter-check: 0 ready combat troops at 0 idle peasants cannot launch an empty strike!
    sv_no_troops = _build_l0_view(tick=2000, gold=2000, idle_peasants=0, own_combat_count=0)
    bundle_empty = MindEngine(packs["assassin_raider"]).evaluate(sv_no_troops)
    assert bundle_empty.military_intent.params["deployment_ready"] is False
    assert bundle_empty.military_intent.action.startswith("hold_and_prepare:")


def test_order1_future_recruitment_reserve_capped_at_24_campfire_capacity():
    """Section 12.1: At 24 idle peasants, NO policy (even floor=28/36/40) demands > 24 recruits."""
    packs = load_all_personalities()
    # Enemy stronger than current troops so commit_attack is False -> tests future recruitment gate
    strong_enemy = [
        {"nr": 80 + i, "owner": 2, "type": facts.SWORDSMAN, "x": 260 + i, "y": 260, "health": 900}
        for i in range(6)
    ]
    sv_full_camp = _build_l0_view(
        tick=2000,
        gold=2000,
        idle_peasants=CAMPFIRE_CAPACITY,
        own_combat_count=1,
        own_unit_hp=100,
        enemy_units=strong_enemy,
    )
    for pid, pack in packs.items():
        bundle = MindEngine(pack).evaluate(sv_full_camp)
        mil = bundle.military_intent
        assert mil.params["campfire_capacity"] == 24
        assert mil.params["effective_recruit_floor"] <= 24, pid
        assert mil.params["recruit_reserve_met"] is True, (
            f"{pid} demanded > 24 campfire peasants at 24/24 idle!"
        )
        assert mil.action.startswith("recruit_and_mass:"), (
            f"{pid} failed to recruit at 24/24 idle: {mil.action}"
        )

    # Critical job vacancies + promised recruits reduce free recruitment pool without blocking ready wave
    sv_partial = _build_l0_view(
        tick=2000,
        gold=2000,
        idle_peasants=18,
        own_combat_count=1,
        own_unit_hp=100,
        enemy_units=strong_enemy,
    )
    b_adjusted = MindEngine(packs["sovereign"]).evaluate(
        sv_partial,
        context=DecisionContext(critical_job_vacancies=4, promised_recruits=2),
    )
    # sovereign floor=14, free_people = 18 - 4 - 2 = 12 < 14 -> hold_and_prepare
    assert b_adjusted.military_intent.params["free_people_for_recruit"] == 12
    assert b_adjusted.military_intent.params["recruit_reserve_met"] is False
    assert b_adjusted.military_intent.action.startswith("hold_and_prepare:")


def test_order1_home_crisis_preempts_portfolio_dwell_immediately():
    """Order #1: Critical lord HP (<0.35) or imminent keep threat preempts dwell immediately."""
    eco_pack = load_all_personalities()["eco_boomer"]
    assert eco_pack.portfolio.min_phase_dwell_ticks == 2600
    assert eco_pack.portfolio.primary_strategy == "eco.growth_first"

    # Case A: Lord HP critical (0.28 < 0.35), only 50 ticks elapsed since last switch!
    sv_crit_lord = _build_l0_view(
        tick=1050,
        gold=1500,
        idle_peasants=0,
        own_lord_hp=int(150000 * (LORD_CRITICAL_HP_FRAC - 0.07)),
        own_combat_count=8,
    )
    engine = MindEngine(eco_pack)
    st_a = engine.new_state(1)
    st_a.last_switch_tick = 1000  # elapsed = 50 << 2600 dwell!
    b_a = engine.evaluate(sv_crit_lord, st_a)
    assert b_a.portfolio_intent.params["home_crisis_preempted"] is True
    assert "lord_hp_critical" in b_a.portfolio_intent.params["home_crisis_reasons"]
    assert b_a.portfolio_intent.action.startswith("preempt_home_crisis:")
    assert b_a.active_strategy == "mil.turtle_then_strike"
    assert b_a.switched_ace is True
    assert b_a.military_intent.action == "emergency_home_defense"
    gate_a = next(g for g in b_a.audit_trace if g.gate_name == "portfolio.home_crisis_preemption")
    assert gate_a.passed is True
    assert gate_a.inputs["dwell_bypassed"] is True

    # Case B: Imminent keep threat (enemy within LORD_AT_HOME=10 tiles), ready wave, 0/24 idle!
    keep_attackers = [
        {
            "nr": 90 + i,
            "owner": 2,
            "type": facts.ASSASSIN,
            "x": 104 + i,
            "y": 102,
            "health": 300,
            "state": 106,
        }
        for i in range(3)
    ]
    sv_keep_attack = _build_l0_view(
        tick=1050,
        gold=1500,
        idle_peasants=0,
        own_lord_hp=150000,
        own_combat_count=8,
        enemy_units=keep_attackers,
    )
    st_b = engine.new_state(1)
    st_b.last_switch_tick = 1000  # elapsed = 50 << 2600 dwell!
    b_b = engine.evaluate(sv_keep_attack, st_b)
    assert b_b.portfolio_intent.params["home_crisis_preempted"] is True
    assert "imminent_keep_threat" in b_b.portfolio_intent.params["home_crisis_reasons"]
    assert b_b.active_strategy == "mil.turtle_then_strike"
    assert b_b.military_intent.action == "emergency_home_defense"

    # Case C: Non-crisis scenario STILL respects dwell!
    sv_calm = _build_l0_view(tick=1050, gold=1500, idle_peasants=10, own_lord_hp=150000)
    st_c = engine.new_state(1)
    st_c.last_switch_tick = 1000
    b_c = engine.evaluate(sv_calm, st_c)
    assert b_c.portfolio_intent.params["home_crisis_preempted"] is False
    assert b_c.active_strategy == "eco.growth_first"


def test_order1_unmasked_effective_payback_and_separate_horizon_observability():
    """Order #1: Expose `effective_payback_months` and keep payback cap & forecast horizon observable."""
    packs = load_all_personalities()
    sv = _build_l0_view(tick=1600, gold=1000, wood=100, food=120)

    # SamurAI: growth_horizon_ticks=2800 (3.5m) < payback_max_months=5m
    b_sam = MindEngine(packs["assassin_raider"]).evaluate(
        sv, context=DecisionContext(candidate_eco_payback_months=4.0)
    )
    ep = b_sam.economy_intent.params
    assert ep["effective_payback_months"] == pytest.approx(3.5)
    assert ep["payback_max_months"] == 5
    assert ep["horizon_months"] == pytest.approx(3.5)
    assert ep["payback_binding_axis"] == "growth_horizon_ticks"
    assert ep["payback_masked"] is True
    assert ep["payback_cap_ok"] is True
    assert ep["horizon_covers_payback"] is False
    assert ep["payback_approved"] is False

    # Eco Boomer: growth_horizon_ticks=38400 (48m) > payback_max_months=36m
    b_eco_48 = MindEngine(packs["eco_boomer"]).evaluate(
        sv, context=DecisionContext(candidate_eco_payback_months=12.0)
    )
    ep_eco = b_eco_48.economy_intent.params
    assert ep_eco["effective_payback_months"] == pytest.approx(36.0)
    assert ep_eco["payback_binding_axis"] == "payback_max_months"
    assert ep_eco["payback_masked"] is True
    assert ep_eco["post_payback_yield_months"] == pytest.approx(36.0)

    # Compare against identical Eco Boomer with 36m horizon (28800 ticks): longer forecast depth
    # still yields a strictly higher investment score even though payback_max_months=36 binds both!
    raw_36 = copy.deepcopy(packs["eco_boomer"].to_dict())
    raw_36["economy"]["growth_horizon_ticks"] = 28800
    b_eco_36 = MindEngine(validate_pack(raw_36)).evaluate(
        sv, context=DecisionContext(candidate_eco_payback_months=12.0)
    )
    assert b_eco_36.economy_intent.params["payback_binding_axis"] == "equal"
    assert b_eco_36.economy_intent.params["payback_masked"] is False
    assert b_eco_48.economy_intent.score > b_eco_36.economy_intent.score


# ---------------------------------------------------------------------------
# Order #14: 10-Axis Human Strategy Authoring Compiler & Orthogonality Jacobian
# ---------------------------------------------------------------------------


def test_order14_strategy_author_v1_compiler_formulas_traces_and_fail_closed():
    """Compile Section 9.2 'The Ferryman', verify exact formulas, strict v2, traces & rejection."""
    ferryman_raw = {
        "schema": AUTHOR_SCHEMA_VERSION,
        "template": "assassin_raider",
        "name": "The Ferryman",
        "axes": {
            "tempo": 85,
            "investment": 35,
            "supply": 20,
            "recovery": 45,
            "mobility": 75,
            "breach": 15,
            "fortification": 25,
            "commitment": 60,
            "fronts": 80,
            "support": 40,
        },
        "fallback": "deny_replacements",
    }
    res = compile_author_spec(ferryman_raw)

    # Strict v2 validation passes with ZERO unknown keys inserted!
    v2_dict = res.pack_v2.to_dict()
    revalidated = validate_pack(v2_dict)
    assert revalidated == res.pack_v2
    assert "fallback" not in v2_dict
    assert "axes" not in v2_dict

    # Verify exact Section 9.2 formulas in operation_policy & pack_v2
    pol = res.operation_policy
    assert pol["fallback"] == "deny_replacements"
    assert pol["tempo"]["harassment_delay_penalty_per_cycle"] == pytest.approx(
        0.25 * 0.85, abs=1e-6
    )
    assert pol["investment"]["effective_horizon_months"] == pytest.approx(
        4.0 * (9.0**0.35), abs=1e-5
    )
    assert pol["supply"]["local_procurement_preference"] == pytest.approx(
        -0.15 + 0.30 * 0.20, abs=1e-6
    )
    assert pol["recovery"]["reserve_demand_quantile"] == pytest.approx(0.50 + 0.45 * 0.45, abs=1e-6)
    assert res.pack_v2.military.spare_peasant_raid_floor <= CAMPFIRE_CAPACITY
    assert pol["mobility"]["maneuver_reassignment_bid_share"] == pytest.approx(
        0.25 * 0.75, abs=1e-6
    )
    assert pol["breach"]["demolition_access_bias"] == pytest.approx(-0.20 + 0.40 * 0.15, abs=1e-6)
    assert pol["fortification"]["fixed_defense_bias"] == pytest.approx(
        -0.20 + 0.40 * 0.25, abs=1e-6
    )
    assert pol["commitment"]["discretionary_downside_quantile"] == pytest.approx(
        0.90 - 0.35 * 0.60, abs=1e-6
    )
    assert res.pack_v2.military.risk_quantile == pytest.approx(0.90 - 0.35 * 0.60, abs=1e-4)
    assert pol["fronts"]["extra_front_value_threshold"] == pytest.approx(
        0.25 * (1.0 - 0.80), abs=1e-6
    )
    assert pol["support"]["ally_relief_extra_weight"] == pytest.approx(0.5 + 1.5 * 0.40, abs=1e-6)
    assert pol["support"]["discretionary_surplus_donation_cap"] == pytest.approx(
        0.6 * 0.40, abs=1e-6
    )
    assert res.pack_v2.team.ally_defense_priority == pytest.approx(1.10, abs=1e-4)
    assert res.pack_v2.team.tribute_surplus_share == pytest.approx(0.24, abs=1e-4)

    # Fingerprints deterministic and sensitive to slider changes
    res_again = compile_author_spec(ferryman_raw)
    assert res.pack_fingerprint == res_again.pack_fingerprint
    assert res.policy_fingerprint == res_again.policy_fingerprint

    tweaked = copy.deepcopy(ferryman_raw)
    tweaked["axes"]["investment"] = 85
    res_tweaked = compile_author_spec(tweaked)
    assert res_tweaked.pack_fingerprint != res.pack_fingerprint
    assert res_tweaked.policy_fingerprint != res.policy_fingerprint

    # 3 deterministic human-readable scenario traces
    assert len(res.scenario_traces) == 3
    assert [t.scenario_id for t in res.scenario_traces] == [
        "0k_low_cash_opening",
        "3k_contested_midgame",
        "2v2_ally_in_distress",
    ]
    for tr in res.scenario_traces:
        assert len(tr.summary) >= 40
        assert len(tr.decisions) >= 5

    # Valid v2 override applies cleanly
    with_override = copy.deepcopy(ferryman_raw)
    with_override["overrides"] = {"economy.relocate_stockpile": False}
    res_ov = compile_author_spec(with_override)
    assert res_ov.pack_v2.economy.relocate_stockpile is False

    # Fail-closed rejections
    bad_cases: list[dict[str, Any]] = [
        {**ferryman_raw, "unknown_key": 123},
        {**ferryman_raw, "schema": "strategy-author.v99"},
        {**ferryman_raw, "template": "nonexistent_lord"},
        {**ferryman_raw, "fallback": "unimplemented_fallback"},
        {**ferryman_raw, "axes": {**ferryman_raw["axes"], "mystery_axis": 50}},
        {**ferryman_raw, "axes": {k: v for k, v in ferryman_raw["axes"].items() if k != "tempo"}},
        {**ferryman_raw, "axes": {**ferryman_raw["axes"], "tempo": 101}},
        {**ferryman_raw, "axes": {**ferryman_raw["axes"], "supply": -5}},
        {**ferryman_raw, "axes": {**ferryman_raw["axes"], "fronts": True}},
        {**ferryman_raw, "axes": {**ferryman_raw["axes"], "support": float("nan")}},
        {**ferryman_raw, "overrides": {"economy.nonexistent_knob": 42}},
    ]
    for bad in bad_cases:
        with pytest.raises(AuthorValidationError):
            compile_author_spec(bad)

    # AuthorSpec direct construction validates too
    with pytest.raises(AuthorValidationError):
        AuthorSpec(
            schema=AUTHOR_SCHEMA_VERSION,
            template="sovereign",
            name="Bad",
            axes={k: 50 for k in AUTHOR_AXES if k != "support"},
            fallback="deny_replacements",
        )


def test_order14_orthogonality_jacobian_all_10_axes_distinct_across_all_5_templates():
    """Single-axis ±10 perturbations move all 10 axes cleanly with ZERO collinear pairs (|r|>0.70)."""
    for template_id in VALID_TEMPLATES:
        report = compute_orthogonality_jacobian(template_id, delta=10.0)
        assert report.all_axes_active is True, (
            f"{template_id} had inactive axes: {dict(report.diagonal_deltas)}"
        )
        for axis in AUTHOR_AXES:
            assert report.diagonal_deltas[axis] > 0.0, (
                f"{template_id} axis '{axis}' non-positive delta={report.diagonal_deltas[axis]}"
            )
        assert report.collinear_pairs == (), (
            f"{template_id} collinear axis pairs detected: {report.collinear_pairs}"
        )
        assert report.max_abs_offdiag_corr <= 0.70, (
            f"{template_id} max_abs_offdiag_corr={report.max_abs_offdiag_corr}"
        )
        assert report.passed is True


# ---------------------------------------------------------------------------
# Order #15: Matched Parent Blocks, 24-Slice Fitness, Paired CI & Competitive Gate
# ---------------------------------------------------------------------------


def test_order15_2v2_mirrored_4game_and_ffa4_12game_3order_parent_blocks():
    """Verify exact corner coverage, mirrored within-team seating & equal FFA4 opposite rivals."""
    # 1. 2v2 4-game mirrored parent block
    specs_2v2 = generate_2v2_mirrored_blocks(
        [(("A1", "A2"), ("B1", "B2"))],
        maps=("Drawn and Quartered.map",),
        gold_tiers=(3000,),
        balances=("vanilla",),
        split="holdout",
    )
    assert len(specs_2v2) == 4
    assert len({m.parent_block_id for m in specs_2v2}) == 1
    assert len({m.seed for m in specs_2v2}) == 1
    assert len({m.block_id for m in specs_2v2}) == 2  # 2 paired swap subblocks

    ok_sub, errs_sub = validate_schedule_fairness(specs_2v2)
    assert ok_sub, errs_sub
    ok_par, errs_par = validate_parent_block_fairness(specs_2v2)
    assert ok_par, errs_par

    # Every player occupies all 4 corners {0, 1, 2, 3} exactly once
    corners_2v2: dict[str, list[int]] = {p: [] for p in ("A1", "A2", "B1", "B2")}
    for m in specs_2v2:
        for s in m.seats:
            corners_2v2[s.agent_id].append(s.corner)
    for p, cs in corners_2v2.items():
        assert sorted(cs) == [0, 1, 2, 3], f"2v2 mirrored corner imbalance for {p}: {cs}"

    # 2. FFA4 12-game 3-order Latin square parent block (ABCD, ACBD, ABDC x 4 rotations)
    specs_ffa = generate_ffa4_three_order_latin_squares(
        [("P0", "P1", "P2", "P3")],
        maps=("Drawn and Quartered.map",),
        gold_tiers=(3000,),
        balances=("ascension",),
        split="holdout",
    )
    assert len(specs_ffa) == 12
    assert len({m.parent_block_id for m in specs_ffa}) == 1
    assert len({m.seed for m in specs_ffa}) == 1
    assert len({m.block_id for m in specs_ffa}) == 3  # 3 cyclic 4-game Latin squares

    ok_ffa_sub, errs_ffa_sub = validate_schedule_fairness(specs_ffa)
    assert ok_ffa_sub, errs_ffa_sub
    ok_ffa_par, errs_ffa_par = validate_parent_block_fairness(specs_ffa)
    assert ok_ffa_par, errs_ffa_par

    # Every player starts in every corner exactly 3 times, and ALL 6 unordered pairs
    # face each other across opposite corners (0,2)/(1,3) in EXACTLY 4 of the 12 games!
    ffa_corners: dict[str, dict[int, int]] = {
        p: {0: 0, 1: 0, 2: 0, 3: 0} for p in ("P0", "P1", "P2", "P3")
    }
    opp_pairs: dict[tuple[str, str], int] = {}
    for m in specs_ffa:
        by_c = {s.corner: s.agent_id for s in m.seats}
        for c, p in by_c.items():
            ffa_corners[p][c] += 1
        for c0, c2 in ((0, 2), (1, 3)):
            pair = tuple(sorted((by_c[c0], by_c[c2])))
            opp_pairs[pair] = opp_pairs.get(pair, 0) + 1
    for p, cmap in ffa_corners.items():
        assert cmap == {0: 3, 1: 3, 2: 3, 3: 3}, f"{p}: {cmap}"
    assert len(opp_pairs) == 6
    assert all(cnt == 4 for cnt in opp_pairs.values()), opp_pairs

    # Dropping one subblock / duplicating one order is caught by validate_parent_block_fairness
    corrupted: list[MatchSpec] = specs_ffa[:4] + specs_ffa[:4] + specs_ffa[:4]
    ok_bad, errs_bad = validate_parent_block_fairness(corrupted)
    assert not ok_bad and errs_bad


def test_order15_equal_weighted_24_slice_fitness_prevents_ffa_domination_and_flags_missing_cells():
    """4/12 FFA games NEVER outweigh 2 1v1 games; missing cells set coverage_ok=False."""
    live_meta = {"provenance": "live", "simulated": False}
    # 2 1v1 games where Cand wins (score 1.0) vs 12 FFA4 games where Cand finishes last (score 0.0)
    outcomes_1v1 = [
        MatchOutcome(
            f"d{i}",
            "blk_1v1",
            "1v1",
            "vanilla",
            3000,
            "Green Haven.map",
            "holdout",
            (("Cand",), ("Inc",)),
            (1, 2),
            20000,
            metadata=live_meta,
            parent_block_id="p_1v1",
        )
        for i in range(2)
    ]
    outcomes_ffa = [
        MatchOutcome(
            f"f{i}",
            f"blk_ffa_o{i // 4}",
            "ffa4",
            "vanilla",
            3000,
            "Drawn and Quartered.map",
            "holdout",
            (("Cand",), ("Inc",), ("Wolf-Vanilla",), ("Saladin-Vanilla",)),
            (4, 1, 2, 3),
            25000,
            metadata=live_meta,
            parent_block_id="p_ffa",
        )
        for i in range(12)
    ]
    two_cells = (("vanilla", 3000, "1v1"), ("vanilla", 3000, "ffa4"))
    sf_two = compute_balanced_slice_fitness(
        [*outcomes_1v1, *outcomes_ffa], "Cand", required_cells=two_cells
    )
    assert sf_two.coverage_ok is True
    assert sf_two.missing_cells == ()
    # Equal-weighted mean of 1.0 (1v1) and 0.0 (ffa4) == 0.50 (NOT 2/14 = 0.143!)
    assert sf_two.vanilla_mean == pytest.approx(0.50, abs=1e-6)
    assert sf_two.cell_scores[("vanilla", 3000, "1v1")] == pytest.approx(1.0)
    assert sf_two.cell_scores[("vanilla", 3000, "ffa4")] == pytest.approx(0.0)

    # Against full 24-cell default grid: 22 missing cells -> coverage_ok=False, min_slice_score=0.0!
    sf_24 = compute_balanced_slice_fitness(outcomes_1v1, "Cand")
    assert sf_24.coverage_ok is False
    assert len(sf_24.missing_cells) == 23
    assert sf_24.min_slice_score == 0.0


def _make_full_24_cell_live_panel(
    *,
    blocks_per_cell: int = 2,
    cand_win_pattern: Any = None,
    provenance: str = "live",
    simulated: bool = False,
    omit_cells: set[tuple[str, int, str]] | None = None,
    mode_overrides: dict[str, str] | None = None,
) -> list[MatchOutcome]:
    """Construct complete matched parent blocks across all 24 `(balance, start_gold, mode)` cells."""
    outcomes: list[MatchOutcome] = []
    meta: dict[str, Any] = {}
    if provenance:
        meta["provenance"] = provenance
    if simulated:
        meta["simulated"] = True
    else:
        meta["simulated"] = False

    omit = omit_cells or set()
    m_over = mode_overrides or {}
    block_seq = 0
    for bal, gold, mode in DEFAULT_24_SLICE_CELLS:
        if (bal, gold, mode) in omit:
            continue
        for b_rep in range(blocks_per_cell):
            pid = f"pb:{bal}:{gold}:{mode}:{b_rep}:{block_seq:04d}"
            # Determine outcome flavor: "cand_win" | "inc_win" | "split"
            if mode in m_over:
                flavor = m_over[mode]
            elif callable(cand_win_pattern):
                flavor = cand_win_pattern(bal, gold, mode, b_rep, block_seq)
            else:
                flavor = "cand_win"

            if mode == "1v1":
                ranks_pair = (
                    ((1, 2), (2, 1))
                    if flavor == "cand_win"
                    else (((2, 1), (1, 2)) if flavor == "inc_win" else ((1, 2), (1, 2)))
                )
                # Swap seating across the 2 matches in the parent block
                outcomes.append(
                    MatchOutcome(
                        f"{pid}:m0",
                        pid,
                        "1v1",
                        bal,
                        gold,
                        "Great Euphrates.map",
                        "holdout",
                        (("Cand",), ("Inc",)),
                        ranks_pair[0],
                        20000,
                        metadata=meta,
                        parent_block_id=pid,
                    )
                )
                outcomes.append(
                    MatchOutcome(
                        f"{pid}:m1",
                        pid,
                        "1v1",
                        bal,
                        gold,
                        "Great Euphrates.map",
                        "holdout",
                        (("Inc",), ("Cand",)),
                        ranks_pair[1],
                        20000,
                        metadata=meta,
                        parent_block_id=pid,
                    )
                )
            elif mode == "2v2":
                # 4-game mirrored parent block (2 subblocks x 2 side-swaps)
                ranks_sub = (
                    ((1, 2), (2, 1))
                    if flavor == "cand_win"
                    else (((2, 1), (1, 2)) if flavor == "inc_win" else ((1, 2), (1, 2)))
                )
                for sub_i, (ta, tb) in enumerate(
                    (
                        (("Cand", "AllyA"), ("Inc", "AllyB")),
                        (("AllyA", "Cand"), ("AllyB", "Inc")),
                    )
                ):
                    sbid = f"{pid}:sub{sub_i}"
                    outcomes.append(
                        MatchOutcome(
                            f"{pid}:s{sub_i}m0",
                            sbid,
                            "2v2",
                            bal,
                            gold,
                            "Flood plains of Jordan.map",
                            "holdout",
                            (ta, tb),
                            ranks_sub[0],
                            22000,
                            metadata=meta,
                            parent_block_id=pid,
                        )
                    )
                    outcomes.append(
                        MatchOutcome(
                            f"{pid}:s{sub_i}m1",
                            sbid,
                            "2v2",
                            bal,
                            gold,
                            "Flood plains of Jordan.map",
                            "holdout",
                            (tb, ta),
                            ranks_sub[1],
                            22000,
                            metadata=meta,
                            parent_block_id=pid,
                        )
                    )
            else:  # ffa4
                # 4-game Latin square (or 12-game 3-order) under shared parent_block_id
                for rot in range(4):
                    if flavor == "cand_win":
                        ranks = (1, 3, 2, 4)
                    elif flavor == "inc_win":
                        ranks = (3, 1, 2, 4)
                    else:
                        ranks = (1, 3, 2, 4) if rot % 2 == 0 else (3, 1, 2, 4)
                    outcomes.append(
                        MatchOutcome(
                            f"{pid}:r{rot}",
                            f"{pid}:ord0",
                            "ffa4",
                            bal,
                            gold,
                            "Flood plains of Jordan.map",
                            "holdout",
                            (("Cand",), ("Inc",), ("Wolf-Vanilla",), ("Saladin-Vanilla",)),
                            ranks,
                            26000,
                            metadata=meta,
                            parent_block_id=pid,
                        )
                    )
            block_seq += 1
    return outcomes


def test_order15_paired_difference_bootstrap_ci_catches_marginal_noise_and_excludes_tainted():
    """Paired-difference bootstrap rejects marginal noise, detects true edge & excludes crashed blocks."""
    live_meta = {"provenance": "live", "simulated": False}

    # 1. Marginal noise: Cand wins 11 blocks, Inc wins 9 blocks (55% vs 45%, tiny edge over 20 blocks)
    noisy: list[MatchOutcome] = []
    for b in range(20):
        pid = f"noisy_{b:02d}"
        cand_wins = b < 11
        r0 = (1, 2) if cand_wins else (2, 1)
        r1 = (2, 1) if cand_wins else (1, 2)
        noisy.append(
            MatchOutcome(
                f"{pid}:0",
                pid,
                "1v1",
                "vanilla",
                3000,
                "m",
                "holdout",
                (("Cand",), ("Inc",)),
                r0,
                20000,
                metadata=live_meta,
                parent_block_id=pid,
            )
        )
        noisy.append(
            MatchOutcome(
                f"{pid}:1",
                pid,
                "1v1",
                "vanilla",
                3000,
                "m",
                "holdout",
                (("Inc",), ("Cand",)),
                r1,
                20000,
                metadata=live_meta,
                parent_block_id=pid,
            )
        )
    ci_noisy = paired_difference_bootstrap_ci(noisy, "Cand", "Inc", n_resamples=400, seed=0)
    assert ci_noisy.n_parent_blocks == 20
    assert ci_noisy.delta_score_point > 0.0
    # One-sided 95% lower bound on Δscore and Δrating MUST catch marginal noise (<= 0)!
    assert ci_noisy.delta_score_low_95 <= 0.0
    assert ci_noisy.delta_rating_low_95 <= 0.0

    # 2. Clear reproducible edge (18 wins vs 2 losses across 20 parent blocks) -> positive lower bounds!
    strong: list[MatchOutcome] = []
    for b in range(20):
        pid = f"strong_{b:02d}"
        cand_wins = b < 18
        r0 = (1, 2) if cand_wins else (2, 1)
        r1 = (2, 1) if cand_wins else (1, 2)
        strong.append(
            MatchOutcome(
                f"{pid}:0",
                pid,
                "1v1",
                "vanilla",
                3000,
                "m",
                "holdout",
                (("Cand",), ("Inc",)),
                r0,
                20000,
                metadata=live_meta,
                parent_block_id=pid,
            )
        )
        strong.append(
            MatchOutcome(
                f"{pid}:1",
                pid,
                "1v1",
                "vanilla",
                3000,
                "m",
                "holdout",
                (("Inc",), ("Cand",)),
                r1,
                20000,
                metadata=live_meta,
                parent_block_id=pid,
            )
        )
    # Add 1 tainted parent block (partner crashed) -> entire parent block excluded!
    strong.extend(
        [
            MatchOutcome(
                "taint:0",
                "taint_blk",
                "1v1",
                "vanilla",
                3000,
                "m",
                "holdout",
                (("Cand",), ("Inc",)),
                (2, 1),
                20000,
                metadata=live_meta,
                parent_block_id="taint_blk",
            ),
            MatchOutcome(
                "taint:1",
                "taint_blk",
                "1v1",
                "vanilla",
                3000,
                "m",
                "holdout",
                (("Inc",), ("Cand",)),
                (1, 2),
                400,
                status="crash",
                metadata=live_meta,
                parent_block_id="taint_blk",
            ),
        ]
    )
    ci_strong = paired_difference_bootstrap_ci(strong, "Cand", "Inc", n_resamples=400, seed=0)
    assert ci_strong.n_parent_blocks == 20
    assert ci_strong.excluded_blocks == 1
    assert ci_strong.delta_score_low_95 > 0.0
    assert ci_strong.delta_rating_low_95 > 0.0
    assert ci_strong.delta_fitness_low_95 > 0.0
    assert math.isfinite(ci_strong.delta_rating_point)

    # 3. Matched-panel shared-seed correlation: Cand and Inc each face Wolf-Vanilla under the SAME
    # parent_block_id; half the seeds are hard (Cand 0.5 vs Inc 0.0) and half easy (Cand 1.0 vs Inc 0.5).
    # Unpaired distributions overlap massively, yet paired parent-block bootstrap captures the exact +0.50 edge!
    matched_panel: list[MatchOutcome] = []
    for b in range(16):
        pid = f"panel_{b:02d}"
        hard_seed = b % 2 == 0
        # Cand vs Wolf swap
        cand_ranks = ((1, 2), (1, 2)) if hard_seed else ((1, 2), (2, 1))
        # Inc vs Wolf swap
        inc_ranks = ((2, 1), (1, 2)) if hard_seed else ((1, 2), (1, 2))
        matched_panel.extend(
            [
                MatchOutcome(
                    f"{pid}:c0",
                    f"{pid}:c",
                    "1v1",
                    "vanilla",
                    3000,
                    "m",
                    "holdout",
                    (("Cand",), ("Wolf-Vanilla",)),
                    cand_ranks[0],
                    20000,
                    metadata=live_meta,
                    parent_block_id=pid,
                ),
                MatchOutcome(
                    f"{pid}:c1",
                    f"{pid}:c",
                    "1v1",
                    "vanilla",
                    3000,
                    "m",
                    "holdout",
                    (("Wolf-Vanilla",), ("Cand",)),
                    cand_ranks[1],
                    20000,
                    metadata=live_meta,
                    parent_block_id=pid,
                ),
                MatchOutcome(
                    f"{pid}:i0",
                    f"{pid}:i",
                    "1v1",
                    "vanilla",
                    3000,
                    "m",
                    "holdout",
                    (("Inc",), ("Wolf-Vanilla",)),
                    inc_ranks[0],
                    20000,
                    metadata=live_meta,
                    parent_block_id=pid,
                ),
                MatchOutcome(
                    f"{pid}:i1",
                    f"{pid}:i",
                    "1v1",
                    "vanilla",
                    3000,
                    "m",
                    "holdout",
                    (("Wolf-Vanilla",), ("Inc",)),
                    inc_ranks[1],
                    20000,
                    metadata=live_meta,
                    parent_block_id=pid,
                ),
            ]
        )
    ci_panel = paired_difference_bootstrap_ci(matched_panel, "Cand", "Inc", n_resamples=300, seed=7)
    assert ci_panel.n_parent_blocks == 16
    assert ci_panel.delta_score_point == pytest.approx(0.50, abs=1e-6)
    assert ci_panel.delta_score_low_95 > 0.25
    assert ci_panel.delta_rating_low_95 > 0.0


def test_order15_competitive_promotion_gate_enforces_live_provenance_coverage_and_paired_cis():
    """`evaluate_competitive_promotion` HARD-REJECTS synthetic data, missing cells, noise & regressions."""
    fp_cand = StrategyFingerprint.from_counts(
        units={"stealth_strike": 80},
        economy_chains={"mercenary_gold": 80},
        fortification={"minimal_keep": 80},
        tempo_posture={"early_raid": 80},
    )
    fp_other = StrategyFingerprint.from_counts(
        units={"siege_breach": 80},
        economy_chains={"weapon_workshops": 80},
        fortification={"towers": 80},
        tempo_posture={"turtle_scale": 80},
    )
    diverse_fps = {"Cand": fp_cand, "Other": fp_other}

    # 1. Clean 48-parent-block (2 per each of the 24 cells) live panel with strong Cand edge -> PROMOTED!
    live_panel = _make_full_24_cell_live_panel(
        blocks_per_cell=2,
        cand_win_pattern=lambda _b, _g, _m, rep, seq: (
            "split" if (seq % 7 == 0 and rep == 1) else "cand_win"
        ),
        provenance="live",
        simulated=False,
    )
    verdict_live = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=live_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        min_blocks_per_cell=2,
        n_resamples=200,
        seed=42,
        primary_mode="1v1",
    )
    assert verdict_live["promoted"] is True, verdict_live["rejection_reasons"]
    assert verdict_live["provenance_ok"] is True
    assert verdict_live["coverage_ok"] is True
    assert verdict_live["floor_ok"] is True
    assert verdict_live["delta_fitness_low_95"] > 0.0
    assert verdict_live["delta_rating_low_95"] > 0.0
    assert verdict_live["mode_regression_ok"] is True

    # 2. HARD-REJECT synthetic / simulated outcomes (even when candidate wins 100%!)
    sim_panel = _make_full_24_cell_live_panel(blocks_per_cell=2, provenance="live", simulated=True)
    verdict_sim = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=sim_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=100,
    )
    assert verdict_sim["promoted"] is False
    assert verdict_sim["provenance_ok"] is False
    assert verdict_sim["simulated_outcomes_rejected"] == len(sim_panel)

    # Even ONE single simulated match snuck into a live panel HARD-REJECTS!
    tainted_sim = list(live_panel)
    tainted_sim[0] = MatchOutcome(
        **{
            **tainted_sim[0].__dict__,
            "metadata": {"simulated": True, "provenance": "live"},
        }
    )
    verdict_one_sim = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=tainted_sim,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=100,
    )
    assert verdict_one_sim["promoted"] is False
    assert verdict_one_sim["provenance_ok"] is False
    assert verdict_one_sim["simulated_outcomes_rejected"] == 1

    # Untagged metadata (missing provenance='live') HARD-REJECTS fail-closed!
    untagged_panel = _make_full_24_cell_live_panel(
        blocks_per_cell=2, provenance="", simulated=False
    )
    verdict_untagged = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=untagged_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=100,
    )
    assert verdict_untagged["promoted"] is False
    assert verdict_untagged["provenance_ok"] is False

    # 3. Missing 1 of the 24 cells -> HARD-REJECTED (coverage_ok=False)
    missing_cell_panel = _make_full_24_cell_live_panel(
        blocks_per_cell=2,
        omit_cells={("ascension", 10000, "ffa4")},
        provenance="live",
        simulated=False,
    )
    verdict_missing = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=missing_cell_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=100,
    )
    assert verdict_missing["promoted"] is False
    assert verdict_missing["coverage_ok"] is False
    assert ("ascension", 10000, "ffa4") in verdict_missing["missing_cells"]

    # 4. Mode regression: Cand wins 1v1 & 2v2 cleanly but loses ffa4 -> mode_regression_ok=False!
    mode_reg_panel = _make_full_24_cell_live_panel(
        blocks_per_cell=2,
        mode_overrides={"ffa4": "inc_win"},
        provenance="live",
        simulated=False,
    )
    verdict_mode_reg = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=mode_reg_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=150,
    )
    assert verdict_mode_reg["promoted"] is False
    assert verdict_mode_reg["mode_regression_ok"] is False

    # 5. Per-balance floor failure: Vanilla wins, Ascension collapses below 0.40 -> floor_ok=False!
    bal_fail_panel = _make_full_24_cell_live_panel(
        blocks_per_cell=2,
        cand_win_pattern=lambda bal, _g, _m, _r, _s: "cand_win" if bal == "vanilla" else "inc_win",
        provenance="live",
        simulated=False,
    )
    verdict_bal_fail = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=bal_fail_panel,
        champion_fingerprints=diverse_fps,
        min_parent_blocks=40,
        n_resamples=100,
    )
    assert verdict_bal_fail["promoted"] is False
    assert verdict_bal_fail["floor_ok"] is False

    # 6. Inter-personality clone violation (JSD < 0.14) -> diversity_ok=False!
    verdict_clone = evaluate_competitive_promotion(
        candidate_id="Cand",
        incumbent_id="Inc",
        holdout_outcomes=live_panel,
        champion_fingerprints={"Cand": fp_cand, "Clone": fp_cand},
        min_parent_blocks=40,
        n_resamples=100,
    )
    assert verdict_clone["promoted"] is False
    assert verdict_clone["diversity_ok"] is False
