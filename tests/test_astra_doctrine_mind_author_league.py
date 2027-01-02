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
from ai.mind.beliefs import (
    POSTURES,
    ROLE_NAMES,
    ObservationEvent,
    SeatBeliefTracker,
    exposure_log_likelihood,
)
from ai.mind.decision import (
    CAMPFIRE_CAPACITY,
    COMBAT_UNIT_TYPES,
    FALLBACK_DIRECTIVES,
    LORD_CRITICAL_HP_FRAC,
    DecisionContext,
    MindEngine,
)
from ai.mind.profile import load_all_personalities, validate_pack
from ai.mind.store import ConceptStore, StaleIdentityError, StoreIdentity
from ai.observe.seat_view import FairnessGate, build_seat_view
from selfaware.execution.ledger import ActionLedger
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
    # 2 1v1 games (corner-swapped) where Cand wins (score 1.0) vs 12 3-order FFA4 games where Cand finishes last (score 0.0)
    outcomes_1v1 = [
        MatchOutcome(
            "d0",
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
        ),
        MatchOutcome(
            "d1",
            "blk_1v1",
            "1v1",
            "vanilla",
            3000,
            "Green Haven.map",
            "holdout",
            (("Inc",), ("Cand",)),
            (2, 1),
            20000,
            metadata=live_meta,
            parent_block_id="p_1v1",
        ),
    ]
    base_ffa = ("Cand", "Inc", "Wolf-Vanilla", "Saladin-Vanilla")
    rank_ffa = {"Cand": 4, "Inc": 1, "Wolf-Vanilla": 2, "Saladin-Vanilla": 3}
    outcomes_ffa: list[MatchOutcome] = []
    for ord_idx, perm in enumerate(((0, 1, 2, 3), (0, 2, 1, 3), (0, 1, 3, 2))):
        ordered = tuple(base_ffa[idx] for idx in perm)
        for rot in range(4):
            corners = tuple(ordered[(c + rot) % 4] for c in range(4))
            outcomes_ffa.append(
                MatchOutcome(
                    f"f{ord_idx}_{rot}",
                    f"blk_ffa_o{ord_idx}",
                    "ffa4",
                    "vanilla",
                    3000,
                    "Drawn and Quartered.map",
                    "holdout",
                    tuple((a,) for a in corners),
                    tuple(rank_ffa[a] for a in corners),
                    25000,
                    metadata=live_meta,
                    parent_block_id="p_ffa",
                )
            )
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
    meta: dict[str, Any] = {
        "freeze_learning": True,
        "ausgleich": 3,
        "tick1_ok": True,
        "provenance_audit_ok": True,
        "controller_ready": True,
        "seat_ownership_ok": True,
        "ai_entered": True,
        "look_count": 200,
        "p95_ticks_per_look": 72.0,
        "max_look_gap_ticks": 450,
        "max_blind_share": 0.05,
        "ai_errors": 0,
        "ucp_errors": 0,
        "halt_count": 0,
        "code_provenance": {
            "git_head": "b" * 40,
            "git_dirty": False,
            "code_hash": "b" * 40,
        },
    }
    if provenance:
        meta["provenance"] = provenance
    if simulated:
        meta["simulated"] = True
    else:
        meta["simulated"] = False

    def _m(mid: str) -> dict[str, Any]:
        return {**meta, "attempt_uid": f"att:{mid}"}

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
                        metadata=_m(f"{pid}:m0"),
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
                        metadata=_m(f"{pid}:m1"),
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
                            metadata=_m(f"{pid}:s{sub_i}m0"),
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
                            metadata=_m(f"{pid}:s{sub_i}m1"),
                            parent_block_id=pid,
                        )
                    )
            else:  # ffa4
                # Complete 12-game 3-order FFA4 parent block (ABCD, ACBD, ABDC x 4 rotations)
                base_players = ("Cand", "Inc", "Wolf-Vanilla", "Saladin-Vanilla")
                for ord_idx, perm in enumerate(((0, 1, 2, 3), (0, 2, 1, 3), (0, 1, 3, 2))):
                    ordered = tuple(base_players[i] for i in perm)
                    for rot in range(4):
                        seats_order = tuple(ordered[(c + rot) % 4] for c in range(4))
                        teams = tuple((agent,) for agent in seats_order)
                        if flavor == "cand_win":
                            rank_by_agent = {
                                "Cand": 1,
                                "Wolf-Vanilla": 2,
                                "Inc": 3,
                                "Saladin-Vanilla": 4,
                            }
                        elif flavor == "inc_win":
                            rank_by_agent = {
                                "Inc": 1,
                                "Wolf-Vanilla": 2,
                                "Cand": 3,
                                "Saladin-Vanilla": 4,
                            }
                        else:
                            if (ord_idx * 4 + rot) % 2 == 0:
                                rank_by_agent = {
                                    "Cand": 1,
                                    "Wolf-Vanilla": 2,
                                    "Inc": 3,
                                    "Saladin-Vanilla": 4,
                                }
                            else:
                                rank_by_agent = {
                                    "Inc": 1,
                                    "Wolf-Vanilla": 2,
                                    "Cand": 3,
                                    "Saladin-Vanilla": 4,
                                }
                        ranks = tuple(rank_by_agent[agent] for agent in seats_order)
                        outcomes.append(
                            MatchOutcome(
                                f"{pid}:o{ord_idx}:r{rot}",
                                f"{pid}:ord{ord_idx}",
                                "ffa4",
                                bal,
                                gold,
                                "Flood plains of Jordan.map",
                                "holdout",
                                teams,
                                ranks,
                                26000,
                                metadata=_m(f"{pid}:o{ord_idx}:r{rot}"),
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
    live_sched: dict[str, set[str]] = {}
    for o in live_panel:
        live_sched.setdefault(o.effective_parent_block_id, set()).add(o.match_id)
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
        expected_schedule=live_sched,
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


# ---------------------------------------------------------------------------
# Order #13 + Section 12.1: Observation Twins, Polling/Event Invariance & Identity/Reset
# ---------------------------------------------------------------------------


def _make_twin_world_raw(
    *,
    tick: int,
    enemy_gold: int,
    enemy_goods_val: int,
    enemy_tax: int,
    enemy_rations: int,
    enemy_popularity: int,
    enemy_walk_target: tuple[int, int],
    hidden_assassins: int,
    untriggered_traps: int,
    revealed_assassin: bool = False,
    triggered_pit: bool = False,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], dict[int, tuple[int, int]]]:
    own_goods = [0] * 24
    own_goods[facts.EYE_GOODS_INDEX["GOLD"]] = 900
    own_goods[facts.EYE_GOODS_INDEX["WOOD"]] = 85
    own_goods[facts.EYE_GOODS_INDEX["STONE"]] = 45
    own_goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 95

    enemy_goods = [enemy_goods_val] * 24
    enemy_goods[facts.EYE_GOODS_INDEX["GOLD"]] = enemy_gold

    raw_view = {
        "tick": tick,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "seat_kind": "samurai",
                "popularity": 8000,
                "population": 40,
                "housing": 48,
                "tax_level": 4,
                "rations": 2,
                "goods": own_goods,
            },
            {
                "slot": 2,
                "team": 2,
                "seat_kind": "human",
                "popularity": enemy_popularity,
                "population": 60 if enemy_gold > 1000 else 18,
                "housing": 80,
                "tax_level": enemy_tax,
                "rations": enemy_rations,
                "goods": enemy_goods,
            },
        ],
        "units": {f"1:{facts.PEASANT}": 14, f"1:{facts.LORD}": 1, f"2:{facts.LORD}": 1},
        "buildings": {
            "1:8": 1,
            "1:12": 2,
            "1:19": 1,
            "1:26": 1,
            "2:8": 1,
            "2:32": 4,
            f"2:{facts.KILLING_PIT}": untriggered_traps,
            f"2:{facts.PITCH_DITCH}": untriggered_traps,
        },
    }

    raw_units: list[dict[str, Any]] = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 150000},
        *[
            {
                "nr": 10 + i,
                "owner": 1,
                "type": facts.SWORDSMAN,
                "x": 106 + i,
                "y": 100,
                "health": 450,
            }
            for i in range(6)
        ],
        {
            "nr": 2,
            "owner": 2,
            "type": facts.LORD,
            "x": 280,
            "y": 280,
            "health": 150000,
            "walk_x": enemy_walk_target[0],
            "walk_y": enemy_walk_target[1],
            "melee_target": 1 if enemy_gold > 1000 else 0,
        },
        {
            "nr": 30,
            "owner": 2,
            "type": facts.ARAB_SWORDSMAN,
            "x": 132,
            "y": 108,
            "health": 420,
            "walk_x": enemy_walk_target[0],
            "walk_y": enemy_walk_target[1],
            "melee_target": 1 if enemy_gold > 1000 else 0,
            "state": 2,
        },
    ]

    # Hidden enemy assassins 35 tiles away (> ASSASSIN_SEEN=20, not fighting)
    for i in range(hidden_assassins):
        raw_units.append(
            {
                "nr": 500 + i,
                "owner": 2,
                "type": facts.ASSASSIN,
                "x": 146 + (i % 5),
                "y": 136 + (i // 5),
                "health": 300,
                "state": 2,
            }
        )

    if revealed_assassin:
        # Visible enemy assassin right inside our keep perimeter actively fighting!
        raw_units.append(
            {
                "nr": 699,
                "owner": 2,
                "type": facts.ASSASSIN,
                "x": 105,
                "y": 101,
                "health": 300,
                "state": 106,
            }
        )

    raw_hazards: list[dict[str, Any]] = [
        {
            "x": 190 + i,
            "y": 190,
            "kind": "killing_pit" if i % 2 == 0 else "pitch_ditch",
            "owner": 2,
            "triggered": False,
        }
        for i in range(untriggered_traps)
    ]
    if triggered_pit:
        raw_hazards.append(
            {"x": 118, "y": 102, "kind": "killing_pit", "owner": 2, "triggered": True}
        )

    return raw_view, raw_units, raw_hazards, {1: (100, 100), 2: (280, 280)}


def test_order13_section12_observation_twins_bit_identical_until_visible_trigger():
    """Section 12.1 Observation Twins: varying ONLY hidden enemy state yields bit-identical
    SeatView, beliefs, DecisionBundle & intents; an observed trigger changes ONLY subsequent steps."""
    gate = FairnessGate("fair_human_strict")
    pack = load_all_personalities()["sovereign"]
    engine = MindEngine(pack)
    state_a = engine.new_state(1, load_epoch=1)
    state_b = engine.new_state(1, load_epoch=1)
    belief_a = SeatBeliefTracker(observer=1, load_epoch=1)
    belief_b = SeatBeliefTracker(observer=1, load_epoch=1)

    for tick in (400, 800, 1200):
        rv_a, ru_a, hz_a, kp = _make_twin_world_raw(
            tick=tick,
            enemy_gold=100,
            enemy_goods_val=1,
            enemy_tax=1,
            enemy_rations=0,
            enemy_popularity=2500,
            enemy_walk_target=(10, 10),
            hidden_assassins=0,
            untriggered_traps=0,
        )
        rv_b, ru_b, hz_b, _ = _make_twin_world_raw(
            tick=tick,
            enemy_gold=99_999,
            enemy_goods_val=5000,
            enemy_tax=11,
            enemy_rations=4,
            enemy_popularity=9900,
            enemy_walk_target=(100, 100),
            hidden_assassins=12,
            untriggered_traps=10,
        )

        sv_a = gate.filter(
            rv_a,
            ru_a,
            kp,
            1,
            load_epoch=1,
            raw_hazards=hz_a,
            raw_rng_pointer=11111,
            raw_computer_intel={2: {"next_wave": 5}},
        )
        sv_b = gate.filter(
            rv_b,
            ru_b,
            kp,
            1,
            load_epoch=1,
            raw_hazards=hz_b,
            raw_rng_pointer=99999,
            raw_computer_intel={2: {"next_wave": 99}},
        )

        # Bit-identical L0 SeatView, beliefs, DecisionBundle, and emitted domain intents!
        assert sv_a == sv_b
        assert facts.KILLING_PIT not in sv_b.enemies[2].visible_buildings
        assert facts.PITCH_DITCH not in sv_b.enemies[2].visible_buildings
        assert sv_b.visible_hazards == ()
        assert sv_b.rng_pointer is None
        assert sv_b.computer_ai_intel == {}

        snap_ba = belief_a.observe(sv_a)
        snap_bb = belief_b.observe(sv_b)
        assert snap_ba == snap_bb

        bundle_a = engine.evaluate(sv_a, state_a)
        bundle_b = engine.evaluate(sv_b, state_b)
        assert bundle_a.signature() == bundle_b.signature()
        assert state_a.beliefs.all_snapshots() == state_b.beliefs.all_snapshots()
        assert bundle_a.to_domain_intents(sv_a.to_domain_snapshot()) == bundle_b.to_domain_intents(
            sv_b.to_domain_snapshot()
        )

    # Subsequent tick (1400): World B triggers one visible killing pit & reveals a fighting assassin!
    rv_a2, ru_a2, hz_a2, kp = _make_twin_world_raw(
        tick=1400,
        enemy_gold=100,
        enemy_goods_val=1,
        enemy_tax=1,
        enemy_rations=0,
        enemy_popularity=2500,
        enemy_walk_target=(10, 10),
        hidden_assassins=0,
        untriggered_traps=0,
        revealed_assassin=False,
        triggered_pit=False,
    )
    rv_b2, ru_b2, hz_b2, _ = _make_twin_world_raw(
        tick=1400,
        enemy_gold=99_999,
        enemy_goods_val=5000,
        enemy_tax=11,
        enemy_rations=4,
        enemy_popularity=9900,
        enemy_walk_target=(100, 100),
        hidden_assassins=12,
        untriggered_traps=10,
        revealed_assassin=True,
        triggered_pit=True,
    )
    sv_a2 = gate.filter(rv_a2, ru_a2, kp, 1, load_epoch=1, raw_hazards=hz_a2)
    sv_b2 = gate.filter(rv_b2, ru_b2, kp, 1, load_epoch=1, raw_hazards=hz_b2)
    assert sv_a2 != sv_b2
    assert len(sv_b2.visible_hazards) == 1 and sv_b2.visible_hazards[0].triggered is True

    snap_ba2 = belief_a.observe(sv_a2)[2]
    snap_bb2 = belief_b.observe(sv_b2)[2]
    assert snap_ba2.remembered_hazards == {}
    assert snap_bb2.remembered_hazards == {(118, 102): "killing_pit"}

    bundle_a2 = engine.evaluate(sv_a2, state_a)
    bundle_b2 = engine.evaluate(sv_b2, state_b)
    assert bundle_a2.signature() != bundle_b2.signature()
    assert bundle_b2.portfolio_intent.params["home_crisis_preempted"] is True
    assert bundle_b2.military_intent.action == "emergency_home_defense"


def test_order13_polling_cadence_invariance_events_dedup_censoring_and_exposure():
    """Order #13: 4-tick vs 80-tick invariance (constant, step-change, event stream),
    duplicate/out-of-order rejection, censored visibility gaps & Poisson exposure log-likelihood."""
    # 1. Poisson exposure_log_likelihood: zero exposure -> zero negative evidence!
    assert exposure_log_likelihood(0, 2.5, 0.0) == 0.0
    assert exposure_log_likelihood(5, 1.5, 0.0) == 0.0
    assert exposure_log_likelihood(0, 0.5, 10.0) == pytest.approx(-5.0, abs=1e-12)
    assert exposure_log_likelihood(3, 0.25, 12.0) == pytest.approx(
        3.0 * math.log(0.25) - 0.25 * 12.0, abs=1e-12
    )

    def _make_sv_for_regime(tick: int, regime: str, *, load_epoch: int = 1) -> Any:
        if regime == "eco_boom":
            b_extra = {f"2:{facts.APPLE_FARM_TYPE}": 8, f"2:{facts.HUT_TYPE}": 6}
            e_units = [
                {"nr": 2, "owner": 2, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
                {"nr": 20, "owner": 2, "type": facts.ARCHER, "x": 276, "y": 276, "health": 200},
            ]
        else:  # siege_mass
            b_extra = {"2:8": 1}
            e_units = [
                {"nr": 2, "owner": 2, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
                *[
                    {
                        "nr": 30 + i,
                        "owner": 2,
                        "type": facts.CATAPULT if i < 3 else facts.SWORDSMAN,
                        "x": 160 + i,
                        "y": 160,
                        "health": 400,
                    }
                    for i in range(9)
                ],
            ]
        raw_view = {
            "tick": tick,
            "players": [
                {"slot": 1, "team": 1, "goods": [0] * 24},
                {"slot": 2, "team": 2, "goods": [0] * 24},
            ],
            "units": {f"1:{facts.LORD}": 1, f"2:{facts.LORD}": 1},
            "buildings": {"1:8": 1, **b_extra},
        }
        raw_units = [
            {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 150000},
            *e_units,
        ]
        return build_seat_view(
            raw_view,
            raw_units,
            {1: (100, 100), 2: (280, 280)},
            1,
            fairness="fair_human_strict",
            load_epoch=load_epoch,
        )

    # 2. Constant state + step transition at t=400 + timestamped one-time event stream (with duplicates!)
    event_stream = (
        ObservationEvent(
            event_id="ev_raid_100",
            enemy_slot=2,
            tick=100,
            posture_likelihoods={"raid": 3.2, "eco_boom": 0.5},
            weight=1.0,
            role_delta={"fire_raider": 2.0},
            note="spotted_raiders",
        ),
        ObservationEvent(
            event_id="ev_siege_260",
            enemy_slot=2,
            tick=260,
            posture_likelihoods={"siege_mass": 2.8, "turtle": 0.6},
            weight=0.8,
            role_delta={"siege_breach": 3.0},
            hazard=(180, 180, "killing_pit"),
            note="siege_tent_spotted",
        ),
        ObservationEvent(
            event_id="ev_breach_540",
            enemy_slot=2,
            tick=540,
            posture_likelihoods={"siege_mass": 2.4, "rush": 1.3},
            weight=1.0,
            breach_tile=(125, 110),
            note="wall_breach",
        ),
    )

    def _run_cadence(step: int) -> Any:
        tracker = SeatBeliefTracker(observer=1, load_epoch=1)
        prev_t = 0
        for tick in range(step, 801, step):
            regime = "eco_boom" if tick < 400 else "siege_mass"
            # Deliver events whose timestamp fell in (prev_t, tick], plus duplicate re-delivery of earlier events!
            due = [ev for ev in event_stream if prev_t < ev.tick <= tick]
            dups = [ev for ev in event_stream if ev.tick <= prev_t][:1]
            tracker.observe(_make_sv_for_regime(tick, regime), events=[*due, *dups])
            prev_t = tick
        return tracker

    t_fast = _run_cadence(4)
    t_slow = _run_cadence(80)
    bf = t_fast.get(2)
    bs = t_slow.get(2)
    assert bf is not None and bs is not None
    assert bf.seen_event_count == 3
    assert bs.seen_event_count == 3
    assert bf.remembered_hazards == bs.remembered_hazards == {(180, 180): "killing_pit"}
    assert bf.remembered_breaches == bs.remembered_breaches == ((125, 110),)
    for p in POSTURES:
        assert bf.posture_probs[p] == pytest.approx(bs.posture_probs[p], abs=1e-9), p
    for r in ROLE_NAMES:
        assert bf.role_comp[r] == pytest.approx(bs.role_comp[r], abs=1e-9), r

    # 3. Duplicate (tick <= last_tick) and out-of-order frames are dropped cleanly without shifting state!
    snap_before = t_slow.get(2)
    assert snap_before is not None
    t_slow.observe(_make_sv_for_regime(800, "eco_boom"))  # duplicate tick=800
    t_slow.observe(_make_sv_for_regime(600, "eco_boom"))  # out-of-order tick=600 < 800
    snap_after = t_slow.get(2)
    assert snap_after is not None
    assert snap_after.tick == 800
    assert snap_after.duplicate_frames_dropped == 1
    assert snap_after.out_of_order_frames_dropped == 1
    for p in POSTURES:
        assert snap_after.posture_probs[p] == pytest.approx(snap_before.posture_probs[p], abs=1e-12)
    for r in ROLE_NAMES:
        assert snap_after.role_comp[r] == pytest.approx(snap_before.role_comp[r], abs=1e-12)

    # 4. Visibility gap (`missing_ticks`) acts as censored evidence: widens uncertainty & inflates entropy
    # without fabricating spawns, deaths, hazards, or events!
    width_before = (
        snap_after.eco_estimate.high_gold_per_month - snap_after.eco_estimate.low_gold_per_month
    )
    mid_before = snap_after.eco_estimate.mid_gold_per_month
    entropy_before = snap_after.posture_entropy_bits
    cov_before = snap_after.eco_estimate.coverage

    gapped = t_slow.record_visibility_gap(1200, enemy_slot=2)[2]
    width_after = gapped.eco_estimate.high_gold_per_month - gapped.eco_estimate.low_gold_per_month
    assert gapped.censored_ticks == 1200
    assert gapped.posture_entropy_bits > entropy_before
    assert width_after > width_before
    assert gapped.eco_estimate.mid_gold_per_month == mid_before  # no fabricated deaths or spawns!
    assert gapped.eco_estimate.coverage < cov_before
    assert gapped.seen_event_count == 3
    assert gapped.remembered_hazards == {(180, 180): "killing_pit"}

    # 5. Epoch change resets cleanly (even if tick restarts at 400!)
    reset_snap = t_slow.observe(_make_sv_for_regime(400, "eco_boom", load_epoch=2))[2]
    assert reset_snap.load_epoch == 2
    assert reset_snap.tick == 400
    assert reset_snap.seen_event_count == 0
    assert reset_snap.censored_ticks == 0
    assert reset_snap.duplicate_frames_dropped == 0
    assert reset_snap.out_of_order_frames_dropped == 0
    assert reset_snap.remembered_hazards == {}
    assert reset_snap.remembered_breaches == ()


def test_order13_concept_store_session_epoch_identity_guard_and_reset():
    """Section 12.1 Identity & Reset: identical ticks & unit IDs across sessions/epochs reset
    ConceptStore cleanly and reject stale/mismatched `(instance, session, epoch, observer)` reads."""
    id_alpha = StoreIdentity(instance_id=1, session_id="match_alpha", load_epoch=1, observer_slot=1)
    store = ConceptStore(
        seat=1,
        load_epoch=1,
        instance_id=1,
        session_id="match_alpha",
        observer_slot=1,
    )
    assert store.identity == id_alpha

    store.register_input("unit_42_hp", kind="PROVEN")
    store.register_concept(
        "unit_42_alive",
        ("unit_42_hp",),
        lambda deps, _t: (deps["unit_42_hp"].value or 0) > 0,
        kind="PROVEN",
    )

    store.set_input("unit_42_hp", 450, tick=400, expected_identity=id_alpha)
    cv_alpha = store.get("unit_42_alive", current_tick=400, expected_identity=id_alpha)
    assert cv_alpha.value is True
    assert cv_alpha.identity == id_alpha
    assert store.is_current(cv_alpha) is True
    assert store.compute_count("unit_42_alive") == 1

    # Mismatched identity reads/writes are REJECTED fail-closed!
    for bad_kwargs in (
        {"instance_id": 2},
        {"session_id": "match_beta"},
        {"load_epoch": 2},
        {"observer_slot": 3},
        {"expected_identity": StoreIdentity(1, "match_beta", 1, 1)},
    ):
        with pytest.raises(StaleIdentityError):
            store.get("unit_42_alive", current_tick=400, **bad_kwargs)
        with pytest.raises(StaleIdentityError):
            store.set_input("unit_42_hp", 999, tick=400, **bad_kwargs)

    # Same identity -> no-op (no reset, cached value preserved)
    assert (
        store.begin_epoch(1, tick=400, instance_id=1, session_id="match_alpha", observer_slot=1)
        is False
    )
    assert store.epoch_resets == 0
    assert store.is_current(cv_alpha) is True

    # New session with IDENTICAL tick=400, load_epoch=1, and unit_id=42 -> MUST hard-reset cache!
    assert (
        store.begin_epoch(1, tick=400, instance_id=1, session_id="match_beta", observer_slot=1)
        is True
    )
    assert store.epoch_resets == 1
    assert store.identity == StoreIdentity(1, "match_beta", 1, 1)
    assert store.is_current(cv_alpha) is False
    with pytest.raises(StaleIdentityError):
        store.validate_value(cv_alpha)

    # Cached unit_42_hp from match_alpha is GONE -> UNKNOWN provenance in match_beta!
    missing_hp = store.get("unit_42_hp", current_tick=400, session_id="match_beta")
    assert missing_hp.value is None
    assert missing_hp.provenance.kind == "UNKNOWN"
    assert missing_hp.identity == StoreIdentity(1, "match_beta", 1, 1)

    # Old identity from match_alpha is now rejected fail-closed
    with pytest.raises(StaleIdentityError):
        store.get("unit_42_alive", current_tick=400, expected_identity=id_alpha)

    # Changing instance_id OR observer_slot with identical tick/epoch/session ALSO resets cleanly
    assert (
        store.begin_epoch(1, tick=400, instance_id=2, session_id="match_beta", observer_slot=1)
        is True
    )
    assert (
        store.begin_epoch(1, tick=400, instance_id=2, session_id="match_beta", observer_slot=2)
        is True
    )
    assert store.epoch_resets == 3
    assert store.seat == 2
    assert store.observer_slot == 2
    assert store.stats()["identity"] == (2, "match_beta", 1, 2)


# ---------------------------------------------------------------------------
# PR #7 Hardening Regressions (Astra P0/P1/P2 & Opus P0/P1/P2)
# ---------------------------------------------------------------------------


def _build_seat_view_for(
    *,
    me: int,
    tick: int,
    load_epoch: int,
    gold: int = 1200,
    own_units: list[dict[str, Any]] | None = None,
    enemy_units: list[dict[str, Any]] | None = None,
) -> Any:
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = gold
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = 90
    goods[facts.EYE_GOODS_INDEX["STONE"]] = 40
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 100
    other = 2 if me == 1 else 1
    raw_view = {
        "tick": tick,
        "players": [
            {
                "slot": me,
                "team": 1,
                "seat_kind": "samurai",
                "popularity": 8200,
                "population": 40,
                "housing": 48,
                "tax_level": 4,
                "rations": 2,
                "goods": goods,
            },
            {"slot": other, "team": 2, "seat_kind": "human", "goods": [0] * 24},
        ],
        "units": {f"{me}:{facts.PEASANT}": 12, f"{me}:{facts.LORD}": 1, f"{other}:{facts.LORD}": 1},
        "buildings": {f"{me}:8": 1, f"{me}:19": 1, f"{me}:26": 1, f"{other}:8": 1},
    }
    keeps = {me: (100, 100), other: (280, 280)}
    raw_units: list[dict[str, Any]] = [
        {"nr": 1, "owner": me, "type": facts.LORD, "x": 100, "y": 100, "health": 150000},
        {"nr": 2, "owner": other, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
    ]
    if own_units is not None:
        raw_units.extend(own_units)
    else:
        raw_units.append(
            {"nr": 10, "owner": me, "type": facts.SWORDSMAN, "x": 108, "y": 100, "health": 25000}
        )
    if enemy_units is not None:
        raw_units.extend(enemy_units)
    else:
        raw_units.append(
            {"nr": 50, "owner": other, "type": facts.ARCHER, "x": 265, "y": 265, "health": 10000}
        )
    return build_seat_view(
        raw_view,
        raw_units,
        keeps,
        me,
        fairness="fair_human_strict",
        load_epoch=load_epoch,
    )


def test_pr7_commit_to_ledger_strict_identity_and_tick_validation():
    """Astra P0 #3: `commit_to_ledger` rejects cross-seat, cross-epoch, stale, future, and
    wrong-instance/session bundles with ZERO intents registered into the ledger."""
    pack = load_all_personalities()["sovereign"]
    engine = MindEngine(pack)

    # Evaluate authoritative bundle on (seat=1, epoch=1, tick=100, instance_id=1, session_id="s1")
    sv_origin = _build_seat_view_for(me=1, tick=100, load_epoch=1)
    bundle = engine.evaluate(
        sv_origin,
        context=DecisionContext(instance_id=1, session_id="s1"),
    )
    assert bundle.seat_slot == 1
    assert bundle.me == 1
    assert bundle.load_epoch == 1
    assert bundle.tick == 100
    assert bundle.instance_id == 1
    assert bundle.session_id == "s1"

    # 1. Astra's exact probe: (seat=1, epoch=1, tick=100) presented to (seat=2, epoch=3, tick=900)
    sv_other = _build_seat_view_for(me=2, tick=900, load_epoch=3)
    snap_other = sv_other.to_domain_snapshot(instance=1)
    ledger_other = ActionLedger(snap_other.session)
    registered = engine.commit_to_ledger(bundle, snap_other, ledger_other)
    assert registered == ()
    assert len(ledger_other.records) == 0

    with pytest.raises(ValueError, match="Rejected stale/mismatched DecisionBundle"):
        engine.commit_to_ledger(bundle, snap_other, ledger_other, strict=True)
    assert len(ledger_other.records) == 0

    # 2. Wrong seat ONLY: (seat=1, epoch=1, tick=100) -> (seat=2, epoch=1, tick=100)
    snap_wrong_seat = _build_seat_view_for(me=2, tick=100, load_epoch=1).to_domain_snapshot(
        instance=1
    )
    ledger_wrong_seat = ActionLedger(snap_wrong_seat.session)
    assert engine.commit_to_ledger(bundle, snap_wrong_seat, ledger_wrong_seat) == ()
    assert len(ledger_wrong_seat.records) == 0

    # 3. Wrong epoch ONLY: (seat=1, epoch=1, tick=100) -> (seat=1, epoch=2, tick=100)
    snap_wrong_epoch = _build_seat_view_for(me=1, tick=100, load_epoch=2).to_domain_snapshot(
        instance=1
    )
    ledger_wrong_epoch = ActionLedger(snap_wrong_epoch.session)
    assert engine.commit_to_ledger(bundle, snap_wrong_epoch, ledger_wrong_epoch) == ()
    assert len(ledger_wrong_epoch.records) == 0

    # 4. Stale tick ONLY: tick=100 presented at tick=200 (> default max_age_ticks=50)
    snap_stale = _build_seat_view_for(me=1, tick=200, load_epoch=1).to_domain_snapshot(instance=1)
    ledger_stale = ActionLedger(snap_stale.session)
    assert engine.commit_to_ledger(bundle, snap_stale, ledger_stale) == ()
    assert len(ledger_stale.records) == 0

    # 5. Future tick / rewind: bundle.tick=100 presented at snapshot.tick=80 (< 100)
    snap_rewind = _build_seat_view_for(me=1, tick=80, load_epoch=1).to_domain_snapshot(instance=1)
    ledger_rewind = ActionLedger(snap_rewind.session)
    assert engine.commit_to_ledger(bundle, snap_rewind, ledger_rewind) == ()
    assert len(ledger_rewind.records) == 0

    # 6. Wrong instance_id and wrong expected_session_id
    snap_wrong_inst = _build_seat_view_for(me=1, tick=100, load_epoch=1).to_domain_snapshot(
        instance=2
    )
    ledger_wrong_inst = ActionLedger(snap_wrong_inst.session)
    assert engine.commit_to_ledger(bundle, snap_wrong_inst, ledger_wrong_inst) == ()
    assert len(ledger_wrong_inst.records) == 0

    snap_match = _build_seat_view_for(me=1, tick=120, load_epoch=1).to_domain_snapshot(instance=1)
    ledger_match = ActionLedger(snap_match.session)
    assert (
        engine.commit_to_ledger(
            bundle, snap_match, ledger_match, expected_session_id="other_session"
        )
        == ()
    )
    assert len(ledger_match.records) == 0

    # 7. Valid matching identity within max_age_ticks (age=20 <= 50) registers all 5 intents!
    committed = engine.commit_to_ledger(
        bundle,
        snap_match,
        ledger_match,
        expected_seat=1,
        expected_load_epoch=1,
        expected_instance_id=1,
        expected_session_id="s1",
    )
    assert len(committed) == 5
    assert len(ledger_match.records) == 5


def test_pr7_combat_unit_filtering_home_crisis_power_ratio_and_solo_signature():
    """Astra P0 #4, Opus P1 & Astra P2: Civilians never strike or trigger crisis; 1 1-HP slave
    vs 40 defenders never forces emergency defense; 15 raiders preempt dwell; solo signature works."""
    ut_woodcutter = 3
    ut_baker = 7
    ut_farmer = 10
    assert ut_woodcutter not in COMBAT_UNIT_TYPES
    assert ut_baker not in COMBAT_UNIT_TYPES
    assert ut_farmer not in COMBAT_UNIT_TYPES
    assert facts.PEASANT not in COMBAT_UNIT_TYPES
    assert facts.LORD not in COMBAT_UNIT_TYPES
    assert facts.SWORDSMAN in COMBAT_UNIT_TYPES
    assert facts.SLAVE in COMBAT_UNIT_TYPES
    assert facts.CATAPULT in COMBAT_UNIT_TYPES

    eco_pack = load_all_personalities()["eco_boomer"]
    raider_pack = load_all_personalities()["assassin_raider"]

    # 1. 1 own woodcutter + 0 soldiers MUST NEVER launch a strike!
    sv_woodcutter_own = _build_seat_view_for(
        me=1,
        tick=2000,
        load_epoch=1,
        gold=2000,
        own_units=[
            {"nr": 10, "owner": 1, "type": ut_woodcutter, "x": 105, "y": 100, "health": 10000},
            {"nr": 11, "owner": 1, "type": ut_baker, "x": 106, "y": 100, "health": 10000},
        ],
        enemy_units=[],
    )
    b_own_civ = MindEngine(raider_pack).evaluate(sv_woodcutter_own)
    assert b_own_civ.military_intent.params["ready_combat_units"] == 0
    assert b_own_civ.military_intent.params["deployment_ready"] is False
    assert not b_own_civ.military_intent.action.startswith(
        ("focused_strike:", "multi_front_strike:")
    )

    # 2. 1 (or 6!) enemy woodcutters right next to our keep with 0 defenders NEVER trigger crisis!
    sv_woodcutter_enemy = _build_seat_view_for(
        me=1,
        tick=1050,
        load_epoch=1,
        gold=1500,
        own_units=[],
        enemy_units=[
            {
                "nr": 60 + i,
                "owner": 2,
                "type": ut_woodcutter,
                "x": 102 + i,
                "y": 100,
                "health": 10000,
            }
            for i in range(6)
        ],
    )
    eng_eco = MindEngine(eco_pack)
    st_civ = eng_eco.new_state(1, load_epoch=1)
    st_civ.last_switch_tick = 1000
    b_enemy_civ = eng_eco.evaluate(sv_woodcutter_enemy, st_civ)
    assert b_enemy_civ.portfolio_intent.params["home_crisis_preempted"] is False
    assert b_enemy_civ.military_intent.action != "emergency_home_defense"
    assert b_enemy_civ.military_intent.params["lord_order"] == "lord_hold_keep"

    # 3. Opus P1: 1 single 1-HP slave at keep against 40 healthy defenders MUST NOT force crisis!
    for defender_hp in (25000, 500):
        forty_defenders = [
            {
                "nr": 10 + i,
                "owner": 1,
                "type": facts.SWORDSMAN,
                "x": 104 + (i % 8),
                "y": 100 + (i // 8),
                "health": defender_hp,
            }
            for i in range(40)
        ]
        one_1hp_slave = [
            {
                "nr": 99,
                "owner": 2,
                "type": facts.SLAVE,
                "x": 102,
                "y": 100,
                "health": 1,
                "state": 106,
            }
        ]
        sv_1hp = _build_seat_view_for(
            me=1,
            tick=1050,
            load_epoch=1,
            gold=1500,
            own_units=forty_defenders,
            enemy_units=one_1hp_slave,
        )
        st_1hp = eng_eco.new_state(1, load_epoch=1)
        st_1hp.last_switch_tick = 1000
        b_1hp = eng_eco.evaluate(sv_1hp, st_1hp)
        assert b_1hp.portfolio_intent.params["home_crisis_preempted"] is False, defender_hp
        assert b_1hp.military_intent.action != "emergency_home_defense", defender_hp
        assert b_1hp.active_strategy == "eco.growth_first", defender_hp

    # 4. Opus P1 positive counter-check: 15 real raiders vs 0 or 10 defenders DOES preempt dwell!
    for n_defenders in (0, 10):
        defenders = [
            {
                "nr": 10 + i,
                "owner": 1,
                "type": facts.SWORDSMAN,
                "x": 108 + (i % 5),
                "y": 100 + (i // 5),
                "health": 25000,
            }
            for i in range(n_defenders)
        ]
        fifteen_raiders = [
            {
                "nr": 100 + i,
                "owner": 2,
                "type": facts.SLAVE,
                "x": 104 + (i % 5),
                "y": 100 + (i // 5),
                "health": 6000,
                "state": 106,
            }
            for i in range(15)
        ]
        sv_raid = _build_seat_view_for(
            me=1,
            tick=1050,
            load_epoch=1,
            gold=1500,
            own_units=defenders,
            enemy_units=fifteen_raiders,
        )
        st_raid = eng_eco.new_state(1, load_epoch=1)
        st_raid.last_switch_tick = 1000  # elapsed = 50 << 2600 dwell!
        b_raid = eng_eco.evaluate(sv_raid, st_raid)
        assert b_raid.portfolio_intent.params["home_crisis_preempted"] is True, n_defenders
        assert b_raid.active_strategy == "mil.turtle_then_strike", n_defenders
        assert b_raid.military_intent.action == "emergency_home_defense", n_defenders

    # 5. Astra P2: Solo behavioral signature MUST NOT raise KeyError: 'joint_target'
    solo_sig = b_own_civ.decision_actions_signature()
    assert solo_sig["team"]["action"] == "solo_no_ally"
    assert solo_sig["team"]["joint_target"] is None
    assert solo_sig["team"]["tribute_gold"] == 0


def test_pr7_beliefs_cadence_4800_future_events_gap_isolation_and_rewind():
    """Astra P1 & Opus P2: Exact cadence invariance across tick 4800 (4 vs 80 vs 73 ticks < 1e-9),
    future event rejection, unknown-enemy gap isolation, duplicate-tick events & tick rewind."""

    def _make_field_pressure_sv(
        tick: int,
        *,
        load_epoch: int = 1,
        extra_enemy_slot: int | None = None,
        eco_mode: bool = False,
    ) -> Any:
        players = [
            {"slot": 1, "team": 1, "goods": [0] * 24},
            {"slot": 2, "team": 2, "goods": [0] * 24},
        ]
        keeps = {1: (100, 100), 2: (280, 280)}
        buildings = {"1:8": 1, "2:8": 1}
        raw_units = [
            {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 150000},
            {"nr": 2, "owner": 2, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
        ]
        if eco_mode:
            buildings[f"2:{facts.APPLE_FARM_TYPE}"] = 8
            buildings[f"2:{facts.HUT_TYPE}"] = 6
        else:
            # 6 enemy field units (far from enemy keep AND > 2*THREAT_RADIUS from our keep) ->
            # field_count=6 >= 5, approaching_count=0 < 4 -> DIRECTLY exercises the tick-4800
            # early_match cutoff!
            for i in range(6):
                raw_units.append(
                    {
                        "nr": 30 + i,
                        "owner": 2,
                        "type": facts.SWORDSMAN,
                        "x": 200 + i,
                        "y": 200,
                        "health": 20000,
                    }
                )
        if extra_enemy_slot is not None:
            players.append({"slot": extra_enemy_slot, "team": 3, "goods": [0] * 24})
            keeps[extra_enemy_slot] = (320, 100)
            buildings[f"{extra_enemy_slot}:8"] = 1
            raw_units.append(
                {
                    "nr": 3,
                    "owner": extra_enemy_slot,
                    "type": facts.LORD,
                    "x": 320,
                    "y": 100,
                    "health": 150000,
                }
            )
            raw_units.append(
                {
                    "nr": 80,
                    "owner": extra_enemy_slot,
                    "type": facts.ARCHER,
                    "x": 310,
                    "y": 100,
                    "health": 10000,
                }
            )
        raw_view = {
            "tick": tick,
            "players": players,
            "units": {f"1:{facts.LORD}": 1, f"2:{facts.LORD}": 1},
            "buildings": buildings,
        }
        return build_seat_view(
            raw_view,
            raw_units,
            keeps,
            1,
            fairness="fair_human_strict",
            load_epoch=load_epoch,
        )

    # 1. Cadence invariance across tick 4800: 4-tick vs 80-tick at tick 4880, 5600, and 6000!
    t_4 = SeatBeliefTracker(observer=1, load_epoch=1)
    t_80 = SeatBeliefTracker(observer=1, load_epoch=1)
    t_73 = SeatBeliefTracker(observer=1, load_epoch=1)

    for tick in range(4, 6001, 4):
        sv_t = _make_field_pressure_sv(tick)
        t_4.observe(sv_t)
        if tick % 80 == 0:
            t_80.observe(sv_t)
        if tick in (4880, 5600, 6000):
            b4 = t_4.get(2)
            b80 = t_80.get(2)
            assert b4 is not None and b80 is not None
            for p in POSTURES:
                assert abs(b4.posture_probs[p] - b80.posture_probs[p]) < 1e-9, (
                    f"tick={tick}, posture={p}: {b4.posture_probs[p]} vs {b80.posture_probs[p]}"
                )
            for r in ROLE_NAMES:
                assert abs(b4.role_comp[r] - b80.role_comp[r]) < 1e-9, (tick, r)

    # Unaligned 73-tick cadence crossing tick 4800 (4745 -> 4818 -> ... -> 6000) agrees to < 1e-9!
    ticks_73 = [*range(73, 6000, 73), 6000]
    for tk in ticks_73:
        t_73.observe(_make_field_pressure_sv(tk))
    b4_end = t_4.get(2)
    b73_end = t_73.get(2)
    assert b4_end is not None and b73_end is not None
    for p in POSTURES:
        assert abs(b4_end.posture_probs[p] - b73_end.posture_probs[p]) < 1e-9, p

    # 2. Future timestamped event rejection (`ev.tick > current_tick`)
    tracker = SeatBeliefTracker(observer=1, load_epoch=1)
    tracker_ref = SeatBeliefTracker(observer=1, load_epoch=1)
    sv_400 = _make_field_pressure_sv(400, extra_enemy_slot=3)
    tracker.observe(sv_400)
    tracker_ref.observe(sv_400)
    future_ev = ObservationEvent(
        event_id="future_siege_1200",
        enemy_slot=2,
        tick=1200,
        posture_likelihoods={"siege_mass": 5.0, "rush": 0.2},
        weight=1.5,
        role_delta={"siege_breach": 6.0},
        hazard=(150, 150, "killing_pit"),
        note="from_the_future",
    )
    sv_440 = _make_field_pressure_sv(440, extra_enemy_slot=3)
    snap_440 = tracker.observe(sv_440, events=(future_ev,))[2]
    snap_440_ref = tracker_ref.observe(sv_440)[2]
    assert snap_440.future_events_dropped == 1
    assert snap_440.seen_event_count == 0
    assert snap_440.remembered_hazards == {}
    assert snap_440.posture_probs == snap_440_ref.posture_probs
    assert snap_440.role_comp == snap_440_ref.role_comp
    # Delivering the same event legitimately once current_tick >= 1200 succeeds cleanly!
    snap_1200 = tracker.observe(
        _make_field_pressure_sv(1200, extra_enemy_slot=3), events=(future_ev,)
    )[2]
    assert snap_1200.seen_event_count == 1
    assert snap_1200.remembered_hazards == {(150, 150): "killing_pit"}

    # 3. Unknown/untracked enemy_slot in record_visibility_gap MUST NOT mutate any tracked enemy!
    before_2 = tracker.get(2)
    before_3 = tracker.get(3)
    assert before_2 is not None and before_3 is not None
    unknown_gap_result = tracker.record_visibility_gap(1200, enemy_slot=99)
    assert dict(unknown_gap_result) == {}
    assert tracker.get(2) == before_2
    assert tracker.get(3) == before_3
    assert tracker.get(2).censored_ticks == 0  # type: ignore[union-attr]
    assert tracker.get(3).censored_ticks == 0  # type: ignore[union-attr]

    # 4. Duplicate-tick distinct new event_id accepted while duplicate state frame is rejected!
    dup_ev = ObservationEvent(
        event_id="same_tick_breach_1200",
        enemy_slot=2,
        tick=1200,
        posture_likelihoods={"siege_mass": 3.0},
        weight=1.0,
        breach_tile=(112, 108),
        note="breach_on_same_tick",
    )
    snap_dup = tracker.observe(
        _make_field_pressure_sv(1200, extra_enemy_slot=3, eco_mode=True),
        events=(dup_ev,),
    )[2]
    assert snap_dup.duplicate_frames_dropped == 1
    assert snap_dup.seen_event_count == 2
    assert snap_dup.remembered_breaches == ((112, 108),)
    # Re-sending the SAME event_id on the same tick does not double-count
    snap_dup2 = tracker.observe(
        _make_field_pressure_sv(1200, extra_enemy_slot=3, eco_mode=True),
        events=(dup_ev,),
    )[2]
    assert snap_dup2.duplicate_frames_dropped == 2
    assert snap_dup2.seen_event_count == 2

    # 5. New-match tick rewind with `reset_on_rewind=True` resets cleanly within the same epoch!
    rewind_tracker = SeatBeliefTracker(observer=1, load_epoch=1, reset_on_rewind=True)
    rewind_tracker.observe(
        _make_field_pressure_sv(2400, extra_enemy_slot=3),
        events=(
            ObservationEvent(
                event_id="old_match_ev",
                enemy_slot=2,
                tick=2000,
                hazard=(140, 140, "killing_pit"),
            ),
        ),
    )
    assert rewind_tracker.get(2) is not None and rewind_tracker.get(2).seen_event_count == 1  # type: ignore[union-attr]
    assert rewind_tracker.get(3) is not None
    # New match rewinds tick back to 200 (without enemy slot 3!)
    rewound_snaps = rewind_tracker.observe(_make_field_pressure_sv(200, extra_enemy_slot=None))
    assert set(rewound_snaps.keys()) == {2}
    assert rewind_tracker.get(3) is None
    assert rewound_snaps[2].tick == 200
    assert rewound_snaps[2].seen_event_count == 0
    assert rewound_snaps[2].remembered_hazards == {}


def test_pr7_author_negative_stubbed_jacobian_override_sync_fallback_and_validation(
    monkeypatch: pytest.MonkeyPatch,
):
    """Opus P0 #4, Opus P1 & Opus P2:
    1. NEGATIVE Jacobian test: stubbed MindEngine.evaluate ignoring pack -> passed=False!
    2. Override-policy sync: v2 overrides update operation_policy & fingerprint cleanly!
    3. Wired fallback: different fallbacks alter MindEngine.evaluate() decisions!
    4. Huge ints (10**400) & mixed-type dict keys raise AuthorValidationError cleanly!
    """
    # 1a. NEGATIVE JACOBIAN TEST (constant fixed bundle ignoring pack!)
    sov_pack = load_all_personalities()["sovereign"]
    real_evaluate = MindEngine.evaluate
    sv_fixed = _build_seat_view_for(me=1, tick=1600, load_epoch=1)
    fixed_bundle = real_evaluate(MindEngine(sov_pack), sv_fixed)

    monkeypatch.setattr(
        MindEngine,
        "evaluate",
        lambda self, seat_view, state=None, *, context=None: fixed_bundle,
    )
    neg_const = compute_orthogonality_jacobian("sovereign", delta=10.0)
    assert neg_const.all_axes_active is False
    assert neg_const.passed is False
    assert all(delta == 0.0 for delta in neg_const.diagonal_deltas.values())

    # 1b. NEGATIVE JACOBIAN TEST (always evaluating fixed sovereign pack, ignoring self.pack!)
    fixed_sov_engine = MindEngine(sov_pack)
    monkeypatch.setattr(
        MindEngine,
        "evaluate",
        lambda self, seat_view, state=None, *, context=None: real_evaluate(
            fixed_sov_engine, seat_view, state, context=context
        ),
    )
    neg_fixed_pack = compute_orthogonality_jacobian("assassin_raider", delta=10.0)
    assert neg_fixed_pack.all_axes_active is False
    assert neg_fixed_pack.passed is False
    assert all(delta == 0.0 for delta in neg_fixed_pack.diagonal_deltas.values())

    # Restore real MindEngine.evaluate before continuing
    monkeypatch.undo()

    # 2. Override -> operation_policy synchronization (Opus P1)
    base_spec: dict[str, Any] = {
        "schema": AUTHOR_SCHEMA_VERSION,
        "template": "assassin_raider",
        "name": "Override Sync Probe",
        "axes": {
            "tempo": 80,
            "investment": 30,
            "supply": 20,
            "recovery": 40,
            "mobility": 70,
            "breach": 20,
            "fortification": 30,
            "commitment": 100,  # would yield downside_quantile=0.55 without override
            "fronts": 80,
            "support": 20,
        },
        "fallback": "deny_replacements",
    }
    res_base = compile_author_spec(base_spec)
    assert res_base.pack_v2.military.risk_quantile == pytest.approx(0.55, abs=1e-4)
    assert res_base.operation_policy["downside_risk_quantile"] == pytest.approx(0.55, abs=1e-6)
    assert res_base.operation_policy["commitment"]["discretionary_downside_quantile"] == (
        pytest.approx(0.55, abs=1e-6)
    )

    overridden = copy.deepcopy(base_spec)
    overridden["overrides"] = {
        "military.risk_quantile": 0.90,
        "economy.weapon_prod_vs_merc_bias": 0.95,
        "team.tribute_surplus_share": 0.55,
        "portfolio.min_phase_dwell_ticks": 2600,
        "military.multi_front_split_bias": 0.10,
    }
    res_ov = compile_author_spec(overridden)
    pol_ov = res_ov.operation_policy
    assert res_ov.pack_v2.military.risk_quantile == pytest.approx(0.90, abs=1e-6)
    assert pol_ov["downside_risk_quantile"] == pytest.approx(0.90, abs=1e-6)
    assert pol_ov["commitment"]["discretionary_downside_quantile"] == pytest.approx(0.90, abs=1e-6)
    assert pol_ov["supply"]["local_procurement_preference"] == pytest.approx(
        -0.15 + 0.30 * 0.95, abs=1e-6
    )
    assert pol_ov["support"]["discretionary_surplus_donation_cap"] == pytest.approx(0.55, abs=1e-6)
    assert pol_ov["tempo"]["first_window_pressure"] == pytest.approx(0.5, abs=1e-4)
    assert pol_ov["fronts"]["extra_front_value_threshold"] == pytest.approx(0.225, abs=1e-6)
    assert res_ov.policy_fingerprint != res_base.policy_fingerprint

    # 3. Wired `fallback` actually alters MindEngine decisions (NOT a dead label!)
    compiled_by_fb = {
        fb: compile_author_spec({**base_spec, "fallback": fb}) for fb in FALLBACK_DIRECTIVES
    }
    for fb, comp in compiled_by_fb.items():
        assert comp.operation_policy["fallback"] == fb
        assert comp.operation_policy["fallback_directive"]["preferred_strategy"] in (
            "eco.growth_first",
            "mil.raid_race",
            "mil.turtle_then_strike",
        )

    # Stalled scenario: blocked payback (30m > 7m), 0 ready combat troops, 0 idle peasants
    sv_stalled = _build_seat_view_for(
        me=1,
        tick=2000,
        load_epoch=1,
        gold=1200,
        own_units=[],
        enemy_units=[
            {"nr": 50, "owner": 2, "type": facts.SWORDSMAN, "x": 260, "y": 260, "health": 25000}
        ],
    )
    ctx_stalled = DecisionContext(candidate_eco_payback_months=30.0)
    b_stab = MindEngine(
        compiled_by_fb["stabilize_economy"].pack_v2,
        operation_policy=compiled_by_fb["stabilize_economy"].operation_policy,
    ).evaluate(sv_stalled, context=ctx_stalled)
    b_fort = MindEngine(
        compiled_by_fb["fortify_keep"].pack_v2,
        operation_policy=compiled_by_fb["fortify_keep"].operation_policy,
    ).evaluate(sv_stalled, context=ctx_stalled)
    b_raid = MindEngine(
        compiled_by_fb["counter_raid"].pack_v2,
        operation_policy=compiled_by_fb["counter_raid"].operation_policy,
    ).evaluate(sv_stalled, context=ctx_stalled)

    assert b_stab.economy_intent.action == "fallback_stabilize_economy"
    assert b_fort.economy_intent.action == "consolidate_treasury"
    assert b_fort.military_intent.action.startswith("fallback_fortify_keep:")
    assert b_raid.military_intent.action.startswith("fallback_counter_raid:")
    assert (
        b_fort.castle_intent.params["option_scores"]["build_and_man_tower"]
        > b_stab.castle_intent.params["option_scores"]["build_and_man_tower"]
    )
    assert (
        b_raid.military_intent.params["role_scores"]["mobile_skirmish"]
        > b_fort.military_intent.params["role_scores"]["mobile_skirmish"]
    )
    assert b_stab.portfolio_intent.params["fallback_preference"] == "stabilize_economy"
    assert any(g.gate_name == "fallback.preference" for g in b_stab.audit_trace)

    # 4. Huge ints (`10**400` -> OverflowError) & mixed-type dict keys (-> TypeError) raise
    # `AuthorValidationError` cleanly!
    overflow_and_type_cases: list[Any] = [
        {**base_spec, "axes": {**base_spec["axes"], "tempo": 10**400}},
        {**base_spec, "axes": {**base_spec["axes"], "supply": -(10**400)}},
        {**base_spec, "overrides": {"economy.pop_buffer": 10**400}},
        {**base_spec, "overrides": {"military.risk_quantile": 10**400}},
        {1: "bad_int_key", **base_spec},
        {**base_spec, "axes": {1: 50, **base_spec["axes"]}},
        {**base_spec, "overrides": {1: True, "economy.pop_buffer": 60}},
    ]
    for malformed in overflow_and_type_cases:
        with pytest.raises(AuthorValidationError):
            compile_author_spec(malformed)


def test_opus2_quartermaster_emits_send_tribute_when_ally_under_attack_normal_buildings():
    """Opus #2: `MindEngine._score_team()` MUST emit `send_tribute` for `Quartermaster`
    when an ally with normal buildings (>1) is under active attack or wounded and we have
    surplus gold (>= 300g), without relying on unreachable `<= 1` buildings or manual request."""

    def _build_2v2_view(
        *,
        own_gold: int = 1200,
        ally_lord_hp: int = 150000,
        ally_attackers: int = 4,
        ally_buildings: dict[str, int] | None = None,
    ) -> Any:
        goods = [0] * 24
        goods[facts.EYE_GOODS_INDEX["GOLD"]] = own_gold
        goods[facts.EYE_GOODS_INDEX["WOOD"]] = 90
        goods[facts.EYE_GOODS_INDEX["STONE"]] = 40
        goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 100
        bmap: dict[str, int] = {
            "1:8": 1,
            "1:19": 1,
            "1:26": 1,
            "3:8": 1,
            **(
                ally_buildings
                if ally_buildings is not None
                else {
                    "2:8": 1,  # Mercenary Post
                    "2:9": 1,  # Barracks
                    "2:19": 1,  # Granary
                    "2:26": 1,  # Market
                    f"2:{facts.APPLE_FARM_TYPE}": 2,  # 2 Apple Farms -> 6 total visible buildings (>1!)
                }
            ),
        }
        raw_view = {
            "tick": 3200,
            "players": [
                {
                    "slot": 1,
                    "team": 1,
                    "seat_kind": "samurai",
                    "popularity": 8200,
                    "population": 45,
                    "housing": 56,
                    "tax_level": 4,
                    "rations": 2,
                    "goods": goods,
                },
                {"slot": 2, "team": 1, "seat_kind": "human", "goods": [0] * 24},
                {"slot": 3, "team": 2, "seat_kind": "human", "goods": [0] * 24},
            ],
            "units": {
                f"1:{facts.PEASANT}": 14,
                f"1:{facts.LORD}": 1,
                f"2:{facts.LORD}": 1,
                f"3:{facts.LORD}": 1,
            },
            "buildings": bmap,
        }
        raw_units: list[dict[str, Any]] = [
            {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 150000},
            {"nr": 2, "owner": 2, "type": facts.LORD, "x": 140, "y": 120, "health": ally_lord_hp},
            {"nr": 3, "owner": 3, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
            *[
                {
                    "nr": 10 + i,
                    "owner": 1,
                    "type": facts.SWORDSMAN,
                    "x": 108 + i,
                    "y": 100,
                    "health": 25000,
                }
                for i in range(6)
            ],
            *[
                {
                    "nr": 70 + i,
                    "owner": 3,
                    "type": facts.ARAB_SWORDSMAN,
                    "x": 145 + i,
                    "y": 122,
                    "health": 20000,
                    "state": 106,
                }
                for i in range(ally_attackers)
            ],
        ]
        return build_seat_view(
            raw_view,
            raw_units,
            {1: (100, 100), 2: (140, 120), 3: (280, 280)},
            1,
            fairness="fair_human_strict",
        )

    packs = load_all_personalities()
    qm_engine = MindEngine(packs["quartermaster"])

    # 1. Active attack near ally keep with normal building count (6 visible buildings > 1)
    #    and ally_tribute_requested=False -> Quartermaster MUST emit `send_tribute`!
    sv_attack = _build_2v2_view(own_gold=1200, ally_lord_hp=150000, ally_attackers=4)
    assert len(sv_attack.allies[2].visible_buildings) > 1
    b_qm = qm_engine.evaluate(sv_attack, context=DecisionContext(ally_tribute_requested=False))
    assert b_qm.team_intent.action == "send_tribute"
    assert b_qm.team_intent.params["tribute_gold"] >= 500
    trib_gate = next(g for g in b_qm.team_intent.gates if g.gate_name == "team.tribute_surplus")
    assert trib_gate.passed is True
    assert trib_gate.inputs["ally_under_attack"] is True

    # 2. Wounded ally lord (< 75% HP) with >1 buildings & 0 adjacent attackers -> still tributes!
    sv_wounded = _build_2v2_view(own_gold=1000, ally_lord_hp=100000, ally_attackers=0)
    b_wounded = qm_engine.evaluate(
        sv_wounded, context=DecisionContext(ally_tribute_requested=False)
    )
    assert b_wounded.team_intent.action == "send_tribute"
    assert b_wounded.team_intent.params["tribute_gold"] >= 400

    # 3. Explicit `ctx.ally_under_attack=True` with >1 buildings & surplus -> still tributes!
    sv_calm_base = _build_2v2_view(own_gold=1000, ally_lord_hp=150000, ally_attackers=0)
    b_ctx_atk = qm_engine.evaluate(
        sv_calm_base,
        context=DecisionContext(ally_tribute_requested=False, ally_under_attack=True),
    )
    assert b_ctx_atk.team_intent.action == "send_tribute"
    assert b_ctx_atk.team_intent.params["tribute_gold"] >= 400

    # 4. Counter-checks: low gold (< 300g) or calm unattacked ally -> NO tribute!
    sv_low_gold = _build_2v2_view(own_gold=250, ally_lord_hp=100000, ally_attackers=4)
    b_low_gold = qm_engine.evaluate(sv_low_gold, context=DecisionContext())
    assert b_low_gold.team_intent.action == "defend_ally"
    assert b_low_gold.team_intent.params["tribute_gold"] == 0

    b_calm = qm_engine.evaluate(sv_calm_base, context=DecisionContext())
    assert b_calm.team_intent.action == "coordinate_passive"
    assert b_calm.team_intent.params["tribute_gold"] == 0

    # 5. Non-support packs stay strictly below Quartermaster and do NOT spam tribute
    qm_trib_score = b_qm.team_intent.params["option_scores"]["send_tribute"]
    for non_support_id in ("sovereign", "eco_boomer", "siege_fortress", "assassin_raider"):
        b_other = MindEngine(packs[non_support_id]).evaluate(
            sv_attack, context=DecisionContext(ally_tribute_requested=False)
        )
        assert b_other.team_intent.action != "send_tribute", non_support_id
        assert b_other.team_intent.params["option_scores"]["send_tribute"] < qm_trib_score * 0.25, (
            non_support_id
        )


# ---------------------------------------------------------------------------
# Wave 4: Deficit-Based Defence Chest Non-Deadlock & Siege Package Planner
# ---------------------------------------------------------------------------


def test_wave4_deficit_defence_chest_eliminates_armed_deadlock_and_preserves_monotonicity():
    """Wave 4 P2: Standing defenders cover home threats (no armed build_defence_chest deadlock),
    already-funded armies launch when commit_attack_ok, and fragile (<6) seats stay monotonic."""
    packs = load_all_personalities()

    # 1. Ascension Sovereign 0k / SiegeFortress 10k scenario: 24 healthy standing Swordsmen at home,
    #    only 40 gold left (spent on army!), 3 nearby threats -> standing defense covers threats!
    near_enemies = [
        {
            "nr": 90 + i,
            "owner": 2,
            "type": facts.ARAB_ARCHER,
            "x": 128 + i,
            "y": 108,
            "health": 8000,
        }
        for i in range(3)
    ]
    sv_armed_broke = _build_l0_view(
        tick=4500,
        gold=40,
        idle_peasants=0,
        own_combat_count=24,
        own_unit_hp=25000,
        enemy_units=near_enemies,
    )
    for pid in ("sovereign", "siege_fortress", "eco_boomer"):
        b = MindEngine(packs[pid]).evaluate(sv_armed_broke)
        mil = b.military_intent
        assert mil.params["standing_home_defense_gold"] >= 24 * 75.0
        assert mil.params["uncovered_threat_gold"] == 0.0
        assert mil.params["required_chest"] == 0.0
        assert mil.params["defence_chest_met"] is True
        assert mil.action != "build_defence_chest", f"{pid} deadlocked in build_defence_chest!"
        assert mil.action.startswith(("focused_strike:", "multi_front_strike:")), pid

    # 2. Already-funded army (>= 8 combat units) far from home (standing_home_defense_gold=0),
    #    low gold, commit_attack=True, not home_crisis (1 minor threat) -> launches instead of chest!
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = 10
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = 60
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 60
    far_units = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 150000},
        {"nr": 2, "owner": 2, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
        *[
            {
                "nr": 10 + i,
                "owner": 1,
                "type": facts.SWORDSMAN,
                "x": 240 + i,
                "y": 240,
                "health": 25000,
            }
            for i in range(12)
        ],
        {"nr": 80, "owner": 2, "type": facts.SLAVE, "x": 130, "y": 105, "health": 6000},
    ]
    sv_far_army = build_seat_view(
        {
            "tick": 5200,
            "players": [
                {
                    "slot": 1,
                    "team": 1,
                    "seat_kind": "samurai",
                    "popularity": 8000,
                    "population": 40,
                    "housing": 48,
                    "tax_level": 4,
                    "rations": 2,
                    "goods": goods,
                },
                {"slot": 2, "team": 2, "seat_kind": "human", "goods": [0] * 24},
            ],
            "units": {f"1:{facts.PEASANT}": 0, f"1:{facts.LORD}": 1, f"2:{facts.LORD}": 1},
            "buildings": {"1:8": 1, "1:19": 1, "2:8": 1},
        },
        far_units,
        {1: (100, 100), 2: (280, 280)},
        1,
        fairness="fair_human_strict",
    )
    b_far = MindEngine(packs["sovereign"]).evaluate(sv_far_army)
    assert b_far.military_intent.params["commit_attack"] is True
    assert b_far.military_intent.params["home_crisis_active"] is False
    assert b_far.military_intent.action.startswith(("focused_strike:", "multi_front_strike:"))

    # 3. Early fragile state (< 6 combat units): keeps 150g baseline floor & clean monotonicity!
    sv_fragile = _build_l0_view(
        tick=600, gold=180, idle_peasants=8, own_combat_count=2, own_unit_hp=10000
    )
    raw_lo = copy.deepcopy(packs["sovereign"].to_dict())
    raw_hi = copy.deepcopy(packs["sovereign"].to_dict())
    raw_lo["military"]["defence_chest_coverage"] = 0.6
    raw_hi["military"]["defence_chest_coverage"] = 1.8
    b_lo = MindEngine(validate_pack(raw_lo)).evaluate(sv_fragile)
    b_hi = MindEngine(validate_pack(raw_hi)).evaluate(sv_fragile)
    assert b_lo.military_intent.params["required_chest"] == pytest.approx(90.0)
    assert b_hi.military_intent.params["required_chest"] == pytest.approx(270.0)
    assert b_lo.military_intent.params["defence_chest_met"] is True
    assert b_hi.military_intent.params["defence_chest_met"] is False


def test_wave4_siege_package_planner_allocates_breacher_before_portable_shields():
    """Wave 4 P3: Reproduces Astra's 3-engineer bug — MUST allocate breacher FIRST before shields."""
    from ai.brain import siege

    # Exact Astra reproduction: 3 engineers available against towers + walls + ranged!
    # Previously spent all 3 engineers on 3 Portable Shields leaving 0 breaching engines.
    plan_3_towers = siege.plan_siege_force(
        target_towers=2,
        target_walls=20,
        target_ranged=20,
        gold=500,
        stone=20,
        engineers_available=3,
    )
    assert plan_3_towers.trebuchets == 1
    assert plan_3_towers.portable_shields == 0
    assert plan_3_towers.engineers_needed == 3

    # 3 engineers against walls only -> 1 Catapult (2 eng) FIRST + 1 Shield (1 eng) with leftover!
    plan_3_walls = siege.plan_siege_force(
        target_towers=0,
        target_walls=20,
        target_ranged=20,
        gold=500,
        stone=20,
        engineers_available=3,
    )
    assert plan_3_walls.catapults == 1
    assert plan_3_walls.portable_shields == 1
    assert plan_3_walls.engineers_needed == 3

    # 4 engineers against gatehouse only -> 1 Battering Ram (4 eng) FIRST!
    plan_4_gate = siege.plan_siege_force(
        target_towers=0,
        target_walls=0,
        target_ranged=15,
        gold=500,
        stone=20,
        engineers_available=4,
        has_gatehouse=True,
    )
    assert plan_4_gate.battering_rams == 1
    assert plan_4_gate.portable_shields == 0

    # Abundant engineers (16) -> balanced combined-arms siege package + shield screen!
    plan_full = siege.plan_siege_force(
        target_towers=2,
        target_walls=25,
        target_ranged=20,
        gold=1500,
        stone=50,
        engineers_available=16,
    )
    assert plan_full.trebuchets >= 1
    assert plan_full.catapults >= 1
    assert plan_full.battering_rams == 1
    assert plan_full.portable_shields >= 2
    assert plan_full.engineers_needed <= 16
