"""CI Gate: 100% Knob Sensitivity (AoT Lesson #8), 5-Personality Divergence,
L0 Fairness & Multi-Tick Privacy (Marjapussi-style), L2 ConceptStore DAG,
Seat-Isolated Bayesian Beliefs, WitsProfile Ordering & Domain/ActionLedger Reuse.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from ai import facts
from ai.mind.beliefs import POSTURES, ROLE_NAMES, SeatBeliefTracker
from ai.mind.decision import DecisionContext, MindEngine
from ai.mind.profile import (
    SCHEMA_LEAF_SPECS,
    PackValidationError,
    check_pack_fairness_conflicts,
    load_all_personalities,
    set_pack_leaf,
    validate_pack,
)
from ai.mind.store import ConceptStore, Provenance
from ai.mind.wits import WITS_PROFILES, WITS_TIER_ORDER, get_wits_profile
from ai.observe.fairness import FAIRNESS_PROFILES, get_fairness_profile
from ai.observe.seat_view import build_seat_view
from selfaware.execution.ledger import ActionLedger

SCHEMA_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "OpenSHC-Tools-AI"
    / "schemas"
    / "ai-pack.v2.schema.json"
)


# ---------------------------------------------------------------------------
# Deterministic L0 SeatView & DecisionContext Fixtures
# ---------------------------------------------------------------------------


def _make_raw_match(
    *,
    tick: int = 1600,
    gold: int = 700,
    wood: int = 45,
    stone: int = 30,
    food: int = 55,
    popularity: int = 7400,
    idle_peasants: int = 18,
    own_lord_hp: int = 90000,
    enemy_gold: int = 500,
    enemy_goods_val: int = 20,
    enemy_pop: int = 7500,
    enemy_tax: int = 4,
    enemy_rations: int = 2,
    enemy_walk_target: tuple[int, int] = (100, 100),
    enemy_melee_target: int = 1,
    hidden_assassins: int = 0,
    visible_assassins: int = 0,
    fighting_far_assassins: int = 0,
    enemy_seat_kind: str = "shc_ai",
    enemy_soldier_hp: int = 500,
    enemy_units_extra: list[dict[str, Any]] | None = None,
    own_units_extra: list[dict[str, Any]] | None = None,
    ally_units_extra: list[dict[str, Any]] | None = None,
    enemy_buildings_extra: dict[int, int] | None = None,
    own_buildings_extra: dict[int, int] | None = None,
    ally_buildings_extra: dict[int, int] | None = None,
    raw_hazards: list[dict[str, Any]] | None = None,
    include_ally: bool = True,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[int, tuple[int, int]]]:
    keeps: dict[int, tuple[int, int]] = {1: (100, 100), 3: (280, 280)}
    own_goods = [0] * 24
    own_goods[facts.EYE_GOODS_INDEX["GOLD"]] = gold
    own_goods[facts.EYE_GOODS_INDEX["WOOD"]] = wood
    own_goods[facts.EYE_GOODS_INDEX["STONE"]] = stone
    own_goods[facts.EYE_GOODS_INDEX["FRUIT"]] = food

    e_goods = [enemy_goods_val] * 24
    e_goods[facts.EYE_GOODS_INDEX["GOLD"]] = enemy_gold

    players: list[dict[str, Any]] = [
        {
            "slot": 1,
            "team": 1,
            "seat_kind": "samurai",
            "popularity": popularity,
            "population": 36,
            "housing": 40,
            "tax_level": 4,
            "rations": 2,
            "pop_food": 100,
            "pop_crowding": 0,
            "pop_fear": 0,
            "pop_ale": 200,
            "pop_religion": 100,
            "pop_fair": 0,
            "goods": own_goods,
        },
        {
            "slot": 3,
            "team": 2,
            "seat_kind": enemy_seat_kind,
            "popularity": enemy_pop,
            "population": 60,
            "housing": 80,
            "tax_level": enemy_tax,
            "rations": enemy_rations,
            "goods": e_goods,
        },
    ]
    if include_ally:
        keeps[2] = (140, 120)
        players.append(
            {
                "slot": 2,
                "team": 1,
                "seat_kind": "human",
                "popularity": 7000,
                "population": 24,
                "housing": 32,
                "tax_level": 3,
                "rations": 2,
                "goods": [10] * 24,
            }
        )

    # Include literal OpenSHC BT_KILLINGPIT = 67 and BT_PITCHDITCH = 68 hidden traps!
    buildings: dict[str, int] = {
        "1:8": 1,
        "1:12": 2,
        "1:26": 1,
        "3:8": 1,
        "3:67": 12 if enemy_gold > 1000 else 0,
        "3:68": 12 if enemy_gold > 1000 else 0,
    }
    if own_buildings_extra:
        for bt, cnt in own_buildings_extra.items():
            buildings[f"1:{bt}"] = cnt
    if ally_buildings_extra:
        for bt, cnt in ally_buildings_extra.items():
            buildings[f"2:{bt}"] = cnt
    if enemy_buildings_extra:
        for bt, cnt in enemy_buildings_extra.items():
            buildings[f"3:{bt}"] = cnt

    units_table: dict[str, int] = {
        f"1:{facts.PEASANT}": idle_peasants,
        f"1:{facts.LORD}": 1,
        f"3:{facts.LORD}": 1,
    }
    raw_units: list[dict[str, Any]] = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": own_lord_hp},
        {"nr": 2, "owner": 1, "type": facts.ARAB_ARCHER, "x": 105, "y": 100, "health": 100},
        {"nr": 3, "owner": 1, "type": facts.PEASANT, "x": 101, "y": 101, "state": 7},
        {
            "nr": 10,
            "owner": 3,
            "type": facts.LORD,
            "x": 280,
            "y": 280,
            "health": 140000,
            "walk_x": enemy_walk_target[0],
            "walk_y": enemy_walk_target[1],
            "melee_target": enemy_melee_target,
        },
        {
            "nr": 20,
            "owner": 3,
            "type": facts.ARAB_SWORDSMAN,
            "x": 122,
            "y": 105,
            "health": enemy_soldier_hp,
            "walk_x": enemy_walk_target[0],
            "walk_y": enemy_walk_target[1],
            "melee_target": enemy_melee_target,
            "state": 2,
        },
        {
            "nr": 21,
            "owner": 3,
            "type": facts.ARAB_SWORDSMAN,
            "x": 126,
            "y": 108,
            "health": enemy_soldier_hp,
            "walk_x": enemy_walk_target[0],
            "walk_y": enemy_walk_target[1],
            "melee_target": enemy_melee_target,
        },
    ]
    if include_ally:
        raw_units.append(
            {"nr": 5, "owner": 2, "type": facts.LORD, "x": 140, "y": 120, "health": 150000}
        )
    if own_units_extra:
        raw_units.extend(own_units_extra)
    if ally_units_extra:
        raw_units.extend(ally_units_extra)

    for i in range(hidden_assassins):
        raw_units.append(
            {
                "nr": 500 + i,
                "owner": 3,
                "type": facts.ASSASSIN,
                "x": 105 + facts.ASSASSIN_SEEN + 15 + (i % 8),
                "y": 100 + facts.ASSASSIN_SEEN + 15 + (i // 8),
                "state": 2,
            }
        )
    for i in range(visible_assassins):
        raw_units.append(
            {
                "nr": 600 + i,
                "owner": 3,
                "type": facts.ASSASSIN,
                "x": 105 + facts.ASSASSIN_SEEN - 2,
                "y": 100,
                "state": 2,
            }
        )
    for i in range(fighting_far_assassins):
        raw_units.append(
            {
                "nr": 700 + i,
                "owner": 3,
                "type": facts.ASSASSIN,
                "x": 250,
                "y": 250,
                "state": 106,  # actively fighting -> visible under F9 even > 20 tiles away
            }
        )
    if enemy_units_extra:
        raw_units.extend(enemy_units_extra)

    raw_view = {
        "tick": tick,
        "players": players,
        "units": units_table,
        "buildings": buildings,
    }
    return raw_view, raw_units, keeps


def _sensitivity_fixtures() -> list[tuple[str, dict[str, Any], DecisionContext, int]]:
    """Deterministic multi-regime raw match + DecisionContext fixtures exercising every gate.

    Raw match specs are compiled through `build_seat_view(..., fairness=pack.fairness_profile)`
    so `fairness_profile` genuinely alters L0 visibility (F8/F10) and real downstream decisions.
    """
    fixtures: list[tuple[str, dict[str, Any], DecisionContext, int]] = []

    # 1. Opening tick (stockpile relocation, fletcher retool, payback/horizon, reserves, risk_quantile, target_phase)
    own_army_1 = [
        {"nr": 40 + i, "owner": 1, "type": facts.SWORDSMAN, "x": 106 + i, "y": 100, "health": 360}
        for i in range(4)
    ]
    rv1, ru1, kp1 = _make_raw_match(
        tick=200,
        gold=520,
        wood=40,
        food=50,
        popularity=7200,
        idle_peasants=18,
        own_units_extra=own_army_1,
    )
    fixtures.append(
        (
            "opening_eco",
            {
                "raw_view": rv1,
                "raw_units": ru1,
                "keeps": kp1,
                "raw_computer_intel": {3: {"next_wave": 16}},
                "raw_rng_pointer": 44444,
            },
            DecisionContext(
                stockpile_move_gain_gold=35.0,
                candidate_eco_payback_months=12.0,
                monthly_wood_burn=30.0,
                castle_perimeter_tiles=180,
                current_castle_phase="PROTECT_VITALS",
                granary_exposed=True,
                moat_base_roi=0.20,
                tower_base_value=0.20,
                wall_base_value=0.62,
                open_front_targets=4,
            ),
            0,
        )
    )

    # 2. Mid-game combat & counter-adaptation + lord sortie + F8/F10 risk boundary
    heavy_enemies = [
        {
            "nr": 800 + i,
            "owner": 3,
            "type": facts.CATAPULT if i < 3 else facts.SWORDSMAN,
            "x": 115 + i,
            "y": 102,
            "health": 260,
            "state": 106,  # actively fighting -> triggers L0 combat state!
        }
        for i in range(6)
    ]
    own_army_2 = [
        {"nr": 50 + i, "owner": 1, "type": facts.SWORDSMAN, "x": 110 + i, "y": 102, "health": 460}
        for i in range(6)
    ]
    rv2, ru2, kp2 = _make_raw_match(
        tick=2800,
        gold=650,
        wood=60,
        food=80,
        popularity=8000,
        idle_peasants=20,
        own_lord_hp=85000,
        own_units_extra=own_army_2,
        enemy_units_extra=heavy_enemies,
        own_buildings_extra={12: 0},
    )
    fixtures.append(
        (
            "midgame_combat",
            {
                "raw_view": rv2,
                "raw_units": ru2,
                "keeps": kp2,
                "raw_computer_intel": {3: {"rebuild_freeze": 12}},
                "raw_rng_pointer": 12345,
            },
            DecisionContext(
                candidate_eco_payback_months=8.0,
                monthly_wood_burn=30.0,
                castle_perimeter_tiles=220,
                current_castle_phase="SECURE_FRONT",
                granary_exposed=False,
                moat_base_roi=0.60,
                tower_base_value=0.60,
                open_front_targets=6,
            ),
            2000,  # last_switch_tick=2000 -> elapsed=800 tests min_phase_dwell_ticks (200 vs 4800)
        )
    )

    # 3. 2v2 team pressure & ally defense (enemy units directly threatening ally keep at (140, 120)!)
    ally_threats = [
        {
            "nr": 850 + i,
            "owner": 3,
            "type": facts.ARAB_SWORDSMAN,
            "x": 145 + i,
            "y": 122,
            "health": 300,
        }
        for i in range(3)
    ]
    ally_attackers = [
        {
            "nr": 860,
            "owner": 2,
            "type": facts.KNIGHT,
            "x": 265,
            "y": 270,
            "health": 400,
            "state": 106,
        }
    ]
    own_army_3 = [
        {"nr": 60 + i, "owner": 1, "type": facts.SWORDSMAN, "x": 108 + i, "y": 100, "health": 500}
        for i in range(5)
    ]
    rv3, ru3, kp3 = _make_raw_match(
        tick=4200,
        gold=1200,
        wood=90,
        food=100,
        popularity=8600,
        idle_peasants=24,
        include_ally=True,
        own_units_extra=own_army_3,
        enemy_units_extra=ally_threats,
        ally_units_extra=ally_attackers,
    )
    fixtures.append(
        (
            "team_ally_defense",
            {"raw_view": rv3, "raw_units": ru3, "keeps": kp3},
            DecisionContext(
                ally_tribute_requested=True,
                castle_perimeter_tiles=260,
                current_castle_phase="ENCLOSE",
                open_front_targets=3,
            ),
            0,
        )
    )

    # 4. 2v2 peaceful tribute vs joint strike (ally attacking enemy keep, requesting gold, zero threats near ally)
    ally_strike = [
        {
            "nr": 870,
            "owner": 2,
            "type": facts.KNIGHT,
            "x": 268,
            "y": 275,
            "health": 400,
            "state": 106,
        }
    ]
    rv4, ru4, kp4 = _make_raw_match(
        tick=5000,
        gold=1400,
        wood=95,
        food=110,
        popularity=8500,
        idle_peasants=30,
        include_ally=True,
        own_units_extra=own_army_3,
        ally_units_extra=ally_strike,
    )
    fixtures.append(
        (
            "team_tribute_joint",
            {"raw_view": rv4, "raw_units": ru4, "keeps": kp4},
            DecisionContext(
                ally_tribute_requested=True,
                castle_perimeter_tiles=190,
                current_castle_phase="PROTECT_VITALS",
                granary_exposed=True,
                open_front_targets=3,
            ),
            0,
        )
    )

    # 5. Late-game horizon & enemy posture swing (tests portfolio aces, primary_strategy, target_phase, payback)
    eco_buildings = {facts.APPLE_FARM_TYPE: 8, facts.HUT_TYPE: 6, 12: 4}
    rv5, ru5, kp5 = _make_raw_match(
        tick=3600,
        gold=420,
        wood=45,
        food=45,
        popularity=6400,
        idle_peasants=15,
        own_units_extra=own_army_1,
        enemy_buildings_extra=eco_buildings,
    )
    fixtures.append(
        (
            "eco_vs_payback",
            {
                "raw_view": rv5,
                "raw_units": ru5,
                "keeps": kp5,
                "raw_computer_intel": {3: {"next_wave": 24}},
                "raw_rng_pointer": 98765,
            },
            DecisionContext(
                candidate_eco_payback_months=18.0,
                monthly_wood_burn=30.0,
                castle_perimeter_tiles=160,
                current_castle_phase="PROTECT_VITALS",
                granary_exposed=False,
                moat_base_roi=0.25,
                tower_base_value=0.25,
                wall_base_value=0.62,
                open_front_targets=3,
            ),
            1200,
        )
    )

    return fixtures


def _run_pack_on_fixtures(
    pack_dict: dict[str, Any],
    fixtures: list[tuple[str, dict[str, Any], DecisionContext, int]],
    *,
    actions_only: bool = False,
) -> list[dict[str, Any]]:
    pack = validate_pack(pack_dict)
    engine = MindEngine(pack)
    outputs: list[dict[str, Any]] = []
    for _name, spec, ctx, last_switch in fixtures:
        sv = build_seat_view(
            spec["raw_view"],
            spec["raw_units"],
            spec["keeps"],
            1,
            fairness=pack.fairness_profile,
            raw_computer_intel=spec.get("raw_computer_intel"),
            raw_rng_pointer=spec.get("raw_rng_pointer"),
        )
        st = engine.new_state(sv.me, load_epoch=sv.load_epoch)
        st.last_switch_tick = last_switch
        bundle = engine.evaluate(sv, st, context=ctx)
        outputs.append(bundle.decision_actions_signature() if actions_only else bundle.signature())
    return outputs


# ---------------------------------------------------------------------------
# 1. Schema Completeness & 100% Knob Sensitivity (AoT Lesson #8)
# ---------------------------------------------------------------------------


def _collect_schema_leaf_paths(schema_node: dict[str, Any], prefix: str = "") -> set[str]:
    props = schema_node.get("properties")
    if not isinstance(props, dict):
        return {prefix} if prefix else set()
    out: set[str] = set()
    for key, sub in props.items():
        path = f"{prefix}.{key}" if prefix else key
        if sub.get("type") == "object" and "properties" in sub:
            out.update(_collect_schema_leaf_paths(sub, path))
        elif (
            sub.get("type") == "array"
            and isinstance(sub.get("items"), dict)
            and "properties" in sub["items"]
        ):
            out.update(_collect_schema_leaf_paths(sub["items"], f"{path}.0"))
        else:
            out.add(path)
    return out


def test_schema_leaf_specs_cover_every_behavioral_leaf_in_v2_schema():
    """Verify `SCHEMA_LEAF_SPECS` covers 100% of behavioral leaf parameters in `ai-pack.v2.schema.json`."""
    if not SCHEMA_PATH.is_file():
        pytest.skip("OpenSHC-Tools-AI schema file not present on this machine")
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    all_leaves = _collect_schema_leaf_paths(schema)
    # Identity/metadata-only fields are excluded from behavioral knob perturbation
    metadata_only = {"schema_version", "id", "name", "lobby_slot", "portfolio.aces.0.id"}
    expected_behavioral = all_leaves - metadata_only
    actual_specs = {spec.path for spec in SCHEMA_LEAF_SPECS}
    assert expected_behavioral == actual_specs, (
        f"Schema drift! Missing={sorted(expected_behavioral - actual_specs)}, "
        f"Extra={sorted(actual_specs - expected_behavioral)}"
    )


def test_100_percent_knob_sensitivity_zero_dead_knobs():
    """AoT Lesson #8: Perturbing EVERY SINGLE LEAF PARAMETER (`low` vs `high`) alters >= 1 ACTUAL decision.

    Compares `decision_actions_signature()` (which strips echoed static config metadata such as
    `fairness_profile`, `wits_tier`, `primary_strategy`, and `target_phase`) so every knob is
    proven to drive real behavioral differences.
    """
    personalities = load_all_personalities()
    # Use a balanced baseline pack (`sovereign`) so every gate sits near its decision boundary
    base_raw = copy.deepcopy(personalities["sovereign"].to_dict())
    fixtures = _sensitivity_fixtures()

    dead_knobs: list[str] = []
    for spec in SCHEMA_LEAF_SPECS:
        raw_lo = copy.deepcopy(base_raw)
        raw_hi = copy.deepcopy(base_raw)

        if spec.path.startswith("military.role_affinity."):
            for r in ROLE_NAMES:
                raw_lo["military"]["role_affinity"][r] = 1.0
                raw_hi["military"]["role_affinity"][r] = 1.0
        elif spec.path in ("portfolio.switch_hysteresis", "portfolio.min_phase_dwell_ticks"):
            # Ensure challenger ace beats active ace by ~0.30 so both dwell & hysteresis flip cleanly
            raw_lo["portfolio"]["aces"][0]["weight"] = 0.85
            raw_hi["portfolio"]["aces"][0]["weight"] = 0.85
            raw_lo["portfolio"]["aces"][1]["weight"] = 1.35
            raw_hi["portfolio"]["aces"][1]["weight"] = 1.35
            if spec.path == "portfolio.switch_hysteresis":
                raw_lo["portfolio"]["min_phase_dwell_ticks"] = 200
                raw_hi["portfolio"]["min_phase_dwell_ticks"] = 200
            else:
                raw_lo["portfolio"]["switch_hysteresis"] = 0.05
                raw_hi["portfolio"]["switch_hysteresis"] = 0.05
        elif spec.path == "portfolio.primary_strategy":
            # Balanced ace weights & low hysteresis so primary_strategy prior flips the winning ace!
            raw_lo["portfolio"]["aces"][0] = {
                "id": "a_eco",
                "strategy": "eco.growth_first",
                "weight": 1.0,
            }
            raw_hi["portfolio"]["aces"][0] = {
                "id": "a_eco",
                "strategy": "eco.growth_first",
                "weight": 1.0,
            }
            raw_lo["portfolio"]["aces"][1] = {
                "id": "a_raid",
                "strategy": "mil.raid_race",
                "weight": 1.0,
            }
            raw_hi["portfolio"]["aces"][1] = {
                "id": "a_raid",
                "strategy": "mil.raid_race",
                "weight": 1.0,
            }
            raw_lo["portfolio"]["switch_hysteresis"] = 0.05
            raw_hi["portfolio"]["switch_hysteresis"] = 0.05
            raw_lo["portfolio"]["min_phase_dwell_ticks"] = 200
            raw_hi["portfolio"]["min_phase_dwell_ticks"] = 200
        elif spec.path == "fairness_profile":
            # Sit near risk_quantile commit boundary so F8 + F10 uncertainty tightening flips commit_attack!
            raw_lo["military"]["risk_quantile"] = 0.72
            raw_hi["military"]["risk_quantile"] = 0.72
        elif spec.path == "economy.growth_horizon_ticks":
            raw_lo["economy"]["payback_max_months"] = 36
            raw_hi["economy"]["payback_max_months"] = 36
        elif spec.path == "economy.payback_max_months":
            raw_lo["economy"]["growth_horizon_ticks"] = 38400
            raw_hi["economy"]["growth_horizon_ticks"] = 38400
        elif spec.path == "castle.target_phase":
            raw_lo["castle"]["enclose_perimeter_max_tiles"] = 260
            raw_hi["castle"]["enclose_perimeter_max_tiles"] = 260
        elif spec.path == "military.counter_adaptation_weight":
            # Give two competing roles near-equal base affinity so enemy heavy/siege shifts winner
            for r in ROLE_NAMES:
                raw_lo["military"]["role_affinity"][r] = 0.8
                raw_hi["military"]["role_affinity"][r] = 0.8
            raw_lo["military"]["role_affinity"]["mobile_skirmish"] = 1.05
            raw_hi["military"]["role_affinity"]["mobile_skirmish"] = 1.05
            raw_lo["military"]["role_affinity"]["stealth_strike"] = 1.00
            raw_hi["military"]["role_affinity"]["stealth_strike"] = 1.00

        raw_lo = set_pack_leaf(raw_lo, spec.path, spec.low)
        raw_hi = set_pack_leaf(raw_hi, spec.path, spec.high)

        out_lo = _run_pack_on_fixtures(raw_lo, fixtures, actions_only=True)
        out_hi = _run_pack_on_fixtures(raw_hi, fixtures, actions_only=True)
        if out_lo == out_hi:
            dead_knobs.append(spec.path)

    assert not dead_knobs, f"DEAD KNOBS DETECTED (AoT Lesson #8 violation): {dead_knobs}"


# ---------------------------------------------------------------------------
# 2. Five Declarative Personalities & >= 35% Pairwise Divergence
# ---------------------------------------------------------------------------


def _decision_distance(sig_a: dict[str, Any], sig_b: dict[str, Any]) -> float:
    """Fraction of structured decision outputs that differ between two DecisionBundle signatures."""
    checks = [
        sig_a["active_strategy"] != sig_b["active_strategy"],
        sig_a["economy"]["action"] != sig_b["economy"]["action"],
        sig_a["economy"]["params"]["tax_mode"] != sig_b["economy"]["params"]["tax_mode"],
        sig_a["economy"]["params"]["fear_target"] != sig_b["economy"]["params"]["fear_target"],
        sig_a["economy"]["params"]["supply_mode"] != sig_b["economy"]["params"]["supply_mode"],
        sig_a["military"]["action"] != sig_b["military"]["action"],
        sig_a["military"]["params"]["primary_role"] != sig_b["military"]["params"]["primary_role"],
        sig_a["military"]["params"]["squad_fronts"] != sig_b["military"]["params"]["squad_fronts"],
        sig_a["military"]["params"]["lord_order"] != sig_b["military"]["params"]["lord_order"],
        sig_a["castle"]["action"] != sig_b["castle"]["action"],
        sig_a["castle"]["params"]["target_phase"] != sig_b["castle"]["params"]["target_phase"],
        sig_a["team"]["action"] != sig_b["team"]["action"],
    ]
    return sum(checks) / len(checks)


def test_five_personalities_validate_and_diverge_at_least_35_percent_pairwise():
    """All 5 declarative personalities pass v2 validation and diverge >= 35% on EVERY pair."""
    personalities = load_all_personalities()
    expected_ids = {"eco_boomer", "assassin_raider", "siege_fortress", "sovereign", "quartermaster"}
    assert set(personalities.keys()) == expected_ids

    # All 5 must have zero fairness conflicts and unique lobby slots
    slots = set()
    for pid, pack in personalities.items():
        assert check_pack_fairness_conflicts(pack) == (), f"Conflicts in {pid}"
        slots.add(pack.lobby_slot)
    assert len(slots) == 5

    fixtures = _sensitivity_fixtures()
    outputs_by_pid = {
        pid: _run_pack_on_fixtures(pack.to_dict(), fixtures) for pid, pack in personalities.items()
    }

    pids = sorted(personalities.keys())
    for i in range(len(pids)):
        for j in range(i + 1, len(pids)):
            a, b = pids[i], pids[j]
            diffs = [
                _decision_distance(sa, sb)
                for sa, sb in zip(outputs_by_pid[a], outputs_by_pid[b], strict=True)
            ]
            mean_div = sum(diffs) / len(diffs)
            assert mean_div >= 0.35, (
                f"Personalities '{a}' vs '{b}' diverged only {mean_div:.1%} (< 35% required)"
            )


# ---------------------------------------------------------------------------
# 3. L0 Fairness Leak Tests (Single-Tick + Marjapussi Multi-Tick Privacy)
# ---------------------------------------------------------------------------


def test_seat_view_structurally_strips_hidden_enemy_state_and_enforces_f8_f9_f10():
    """L0 SeatView strips foreign stocks/destinations/hidden assassins/untriggered traps & enforces F8/F10."""
    raw_hazards_hidden = [
        {"x": 200, "y": 200, "kind": "killing_pit", "owner": 3, "triggered": False},
        {"x": 202, "y": 200, "kind": "pitch_ditch", "owner": 3, "triggered": False},
    ]
    rv_low, ru_low, keeps = _make_raw_match(
        enemy_gold=0,
        enemy_goods_val=0,
        enemy_pop=1000,
        enemy_tax=0,
        enemy_rations=0,
        enemy_walk_target=(10, 10),
        enemy_melee_target=0,
        hidden_assassins=0,
        enemy_seat_kind="human",
    )
    rv_high, ru_high, _ = _make_raw_match(
        enemy_gold=999999,
        enemy_goods_val=5000,
        enemy_pop=10000,
        enemy_tax=11,
        enemy_rations=4,
        enemy_walk_target=(101, 101),
        enemy_melee_target=1,
        hidden_assassins=20,
        enemy_seat_kind="human",
    )

    sv_low = build_seat_view(
        rv_low,
        ru_low,
        keeps,
        1,
        fairness="fair_vs_shc_ai",
        raw_hazards=[],
        raw_computer_intel={3: {"secret_raid_target": (100, 100)}},
        raw_rng_pointer=77777,
    )
    sv_high = build_seat_view(
        rv_high,
        ru_high,
        keeps,
        1,
        fairness="fair_vs_shc_ai",
        raw_hazards=raw_hazards_hidden,
        raw_computer_intel={3: {"secret_raid_target": (100, 100)}},
        raw_rng_pointer=99999,
    )

    # Identical L0 SeatView despite completely different hidden enemy state!
    assert sv_low == sv_high
    # F8 disabled against human seat EVEN under fair_vs_shc_ai
    assert sv_high.enemies[3].computer_rules_allowed is False
    assert sv_high.computer_ai_intel == {}
    # F10 stripped under fair_vs_shc_ai
    assert sv_high.rng_pointer is None
    # Un-triggered killing pits (literal 67) & pitch ditches (literal 68) stripped from enemy visible buildings & hazards
    assert 67 not in sv_high.enemies[3].visible_buildings
    assert 68 not in sv_high.enemies[3].visible_buildings
    assert sv_high.visible_hazards == ()
    # Visible foreign soldier health IS preserved in SeatView & Snapshot (allowed by docs/FAIRNESS.md!)
    snap_high = sv_high.to_domain_snapshot()
    enemy_soldier_ent = next(e for e in snap_high.entities if e.ref.slot == 20)
    assert enemy_soldier_ent.health == 500
    # Immutability enforced
    with pytest.raises(AttributeError):
        sv_high.tick = 9999  # type: ignore[misc]
    with pytest.raises(TypeError):
        sv_high.enemies[3].visible_buildings[99] = 1  # type: ignore[index]

    # F8 also disabled against SamurAI seats!
    sv_samurai_foe = build_seat_view(
        rv_high,
        ru_high,
        keeps,
        1,
        fairness="samurai_daniel_legacy",
        seat_kinds={3: "samurai"},
        raw_computer_intel={3: {"wave": 42}},
        raw_rng_pointer=54321,
    )
    assert sv_samurai_foe.enemies[3].computer_rules_allowed is False
    assert sv_samurai_foe.computer_ai_intel == {}
    # F10 IS enabled under samurai_daniel_legacy
    assert sv_samurai_foe.rng_pointer == 54321

    # F8 IS enabled against shc_ai seats under fair_vs_shc_ai
    sv_shc_foe = build_seat_view(
        rv_high,
        ru_high,
        keeps,
        1,
        fairness="fair_vs_shc_ai",
        seat_kinds={3: "shc_ai"},
        raw_computer_intel={3: {"wave": 42}},
    )
    assert sv_shc_foe.enemies[3].computer_rules_allowed is True
    assert sv_shc_foe.computer_ai_intel[3]["wave"] == 42

    # F9 counter-checks: assassin within 20 tiles OR actively fighting IS visible
    rv_vis, ru_vis, kp_vis = _make_raw_match(visible_assassins=1, fighting_far_assassins=1)
    sv_vis = build_seat_view(rv_vis, ru_vis, kp_vis, 1, fairness="fair_human_strict")
    vis_assassins = [u for u in sv_vis.visible_enemy_units() if u.unit_type == facts.ASSASSIN]
    assert len(vis_assassins) == 2

    # Triggered hazard enters SeatView
    sv_trig = build_seat_view(
        rv_high,
        ru_high,
        keeps,
        1,
        fairness="fair_human_strict",
        raw_hazards=[{"x": 200, "y": 200, "kind": "killing_pit", "owner": 3, "triggered": True}],
    )
    assert len(sv_trig.visible_hazards) == 1
    assert sv_trig.visible_hazards[0].triggered is True

    # P1 #4 fail-closed hazard allowlist: unknown/aliased enemy trap strings are stripped
    # unless triggered=True, while allowlisted visible hazards (fire/flame/burning_oil/...) pass!
    from ai.observe.seat_view import VISIBLE_HAZARD_KINDS

    assert VISIBLE_HAZARD_KINDS == frozenset(
        {"fire", "flame", "burning_oil", "oil_fire", "burning_building"}
    )
    sv_haz = build_seat_view(
        rv_high,
        ru_high,
        keeps,
        1,
        fairness="fair_human_strict",
        raw_hazards=[
            {"x": 201, "y": 200, "kind": "killingpit", "owner": 3, "triggered": False},
            {"x": 202, "y": 200, "kind": "pitch_ditch", "owner": 3, "triggered": False},
            {"x": 203, "y": 200, "kind": "pit_trap", "owner": 3, "triggered": False},
            {"x": 204, "y": 200, "kind": "spike_snare", "owner": 0, "triggered": False},
            {"x": 205, "y": 200, "kind": "killingpit", "owner": 1, "triggered": False},
            {"x": 206, "y": 200, "kind": "pit_trap", "owner": 3, "triggered": True},
            {"x": 207, "y": 200, "kind": "fire", "owner": 3, "triggered": False},
            {"x": 208, "y": 200, "kind": "Burning_Oil", "owner": 3, "triggered": False},
            {"x": 209, "y": 200, "kind": "burning_building", "owner": 0, "triggered": False},
        ],
    )
    kept_coords = {(h.x, h.kind, h.triggered) for h in sv_haz.visible_hazards}
    assert kept_coords == {
        (205, "killingpit", False),  # own trap always visible
        (206, "pit_trap", True),  # triggered enemy trap visible
        (207, "fire", True),  # allowlisted visible hazard
        (208, "Burning_Oil", True),  # allowlisted visible hazard (case-insensitive)
        (209, "burning_building", True),  # allowlisted visible hazard
    }


def test_marjapussi_multi_tick_privacy_and_action_ledger_reuse():
    """Marjapussi-style multi-tick privacy test: varying hidden state across 5 ticks produces
    100% identical SeatViews, Beliefs, Domain Snapshots, DecisionBundles & ActionLedger records."""
    pack = load_all_personalities()["sovereign"]
    engine = MindEngine(pack)
    state_a = engine.new_state(1, load_epoch=1)
    state_b = engine.new_state(1, load_epoch=1)
    ledger_a: ActionLedger | None = None
    ledger_b: ActionLedger | None = None

    for step in range(5):
        tick = 400 * (step + 1)
        rv_a, ru_a, kp = _make_raw_match(
            tick=tick,
            enemy_gold=100 * step,
            enemy_goods_val=5 * step,
            enemy_pop=2000,
            enemy_tax=1,
            enemy_walk_target=(10 + step, 10 + step),
            enemy_melee_target=0,
            hidden_assassins=0,
            enemy_seat_kind="human",
        )
        rv_b, ru_b, _ = _make_raw_match(
            tick=tick,
            enemy_gold=888_888 - 1000 * step,
            enemy_goods_val=4000,
            enemy_pop=9900,
            enemy_tax=11,
            enemy_walk_target=(100, 100),
            enemy_melee_target=1,
            hidden_assassins=15 + step,
            enemy_seat_kind="human",
        )
        sv_a = build_seat_view(
            rv_a,
            ru_a,
            kp,
            1,
            fairness=pack.fairness_profile,
            load_epoch=1,
            raw_hazards=[],
            raw_rng_pointer=111 * step,
        )
        sv_b = build_seat_view(
            rv_b,
            ru_b,
            kp,
            1,
            fairness=pack.fairness_profile,
            load_epoch=1,
            raw_hazards=[
                {"x": 180 + step, "y": 180, "kind": "pitch_ditch", "owner": 3, "triggered": False}
            ],
            raw_rng_pointer=999 * step,
        )

        assert sv_a == sv_b
        snap_a = sv_a.to_domain_snapshot()
        snap_b = sv_b.to_domain_snapshot()
        assert snap_a == snap_b

        if ledger_a is None:
            ledger_a = ActionLedger(snap_a.session)
            ledger_b = ActionLedger(snap_b.session)

        bundle_a = engine.evaluate(sv_a, state_a)
        bundle_b = engine.evaluate(sv_b, state_b)
        assert bundle_a.signature() == bundle_b.signature()
        assert state_a.beliefs.all_snapshots() == state_b.beliefs.all_snapshots()

        intents_a = engine.commit_to_ledger(bundle_a, snap_a, ledger_a)
        intents_b = engine.commit_to_ledger(bundle_b, snap_b, ledger_b)
        assert intents_a == intents_b
        assert len(intents_a) >= 4

    assert ledger_a is not None and ledger_b is not None
    assert ledger_a.records == ledger_b.records


# ---------------------------------------------------------------------------
# 4. L2 ConceptStore Narrow Invalidation, Provenance & Epoch Reset
# ---------------------------------------------------------------------------


def test_concept_store_narrow_invalidation_provenance_and_epoch_reset():
    store = ConceptStore(seat=1, load_epoch=1)
    store.register_input("a", kind="PROVEN")
    store.register_input("b", kind="ESTIMATE")
    store.register_concept("da", ("a",), lambda deps, _t: deps["a"].value * 2, kind="PROVEN")
    store.register_concept("db", ("b",), lambda deps, _t: deps["b"].value + 10, kind="PROVEN")
    store.register_concept(
        "both", ("da", "db"), lambda deps, _t: deps["da"].value + deps["db"].value, kind="PROVEN"
    )

    store.set_input("a", 5, tick=100)
    store.set_input("b", 7, tick=100, coverage=0.75)

    cv_both = store.get("both", current_tick=120)
    assert cv_both.value == 27
    assert cv_both.provenance.kind == "ESTIMATE"  # inherited from `b`
    assert cv_both.provenance.age_ticks == 20
    assert cv_both.provenance.coverage == 0.75
    assert store.compute_count("da") == 1
    assert store.compute_count("db") == 1

    # Equal-value update causes ZERO invalidation
    assert store.set_input("a", 5, tick=150) is False
    assert store.get("both", current_tick=150).value == 27
    assert store.compute_count("da") == 1

    # Changing ONLY `a` recomputes `da` and `both`, NEVER `db`!
    assert store.set_input("a", 9, tick=200) is True
    assert store.is_dirty("da") is True
    assert store.is_dirty("db") is False
    assert store.get("both", current_tick=200).value == 35
    assert store.compute_count("da") == 2
    assert store.compute_count("db") == 1  # untouched!

    # `begin_epoch` hard-resets all cached concepts across reload boundaries
    assert store.begin_epoch(2, tick=0) is True
    assert store.epoch_resets == 1
    cv_missing = store.get("a", current_tick=10)
    assert cv_missing.provenance == Provenance(
        kind="UNKNOWN", tick=10, age_ticks=0, coverage=0.0, deps=()
    )


# ---------------------------------------------------------------------------
# 5. Seat-Isolated Bayesian OpponentBeliefs
# ---------------------------------------------------------------------------


def test_bayesian_opponent_beliefs_postures_hazards_and_isolation():
    tracker = SeatBeliefTracker(observer=1, load_epoch=1)

    # Siege mass cues push posterior strongly toward `siege_mass`
    siege_units = [
        {
            "nr": 900 + i,
            "owner": 3,
            "type": facts.CATAPULT if i < 3 else facts.SWORDSMAN,
            "x": 160 + i,
            "y": 160,
        }
        for i in range(9)
    ]
    rv, ru, kp = _make_raw_match(tick=4000, enemy_units_extra=siege_units)
    sv = build_seat_view(
        rv,
        ru,
        kp,
        1,
        fairness="fair_human_strict",
        load_epoch=1,
        raw_hazards=[
            {"x": 170, "y": 170, "kind": "killing_pit", "owner": 3, "triggered": True},
            {"x": 171, "y": 170, "kind": "pitch_ditch", "owner": 3, "triggered": False},
        ],
    )
    snaps = tracker.observe(sv, breaches_by_enemy={3: ((240, 240),)})
    b3 = snaps[3]
    assert abs(sum(b3.posture_probs.values()) - 1.0) < 1e-9
    assert set(b3.posture_probs.keys()) == set(POSTURES)
    assert b3.dominant_posture == "siege_mass"
    assert b3.role_comp["siege_breach"] > 0.15
    assert (
        b3.eco_estimate.low_gold_per_month
        < b3.eco_estimate.mid_gold_per_month
        < b3.eco_estimate.high_gold_per_month
    )
    # Only triggered hazard remembered (un-triggered pitch ditch was stripped by L0!)
    assert b3.remembered_hazards == {(170, 170): "killing_pit"}
    assert b3.remembered_breaches == ((240, 240),)

    # Seat isolation: passing SeatView for seat 2 raises ValueError
    sv_other = build_seat_view(rv, ru, kp, 2, fairness="fair_human_strict", load_epoch=1)
    with pytest.raises(ValueError, match="Seat isolation"):
        tracker.observe(sv_other)

    # Epoch reset clears remembered hazards & breaches
    sv_new_epoch = build_seat_view(rv, ru, kp, 1, fairness="fair_human_strict", load_epoch=2)
    b3_ep2 = tracker.observe(sv_new_epoch)[3]
    assert b3_ep2.remembered_hazards == {}
    assert b3_ep2.remembered_breaches == ()


def test_hidden_traps_67_68_stripped_across_all_4_profiles_with_zero_eco_belief_shift():
    """P0 #1 regression guard: literal OpenSHC BT_KILLINGPIT=67 and BT_PITCHDITCH=68 are stripped
    across ALL 4 fairness profiles and cause ZERO shift in SeatBeliefTracker eco estimates."""
    rv_clean, ru, kp = _make_raw_match(tick=2400, enemy_gold=100)
    rv_clean["buildings"].pop("3:67", None)
    rv_clean["buildings"].pop("3:68", None)

    rv_traps = copy.deepcopy(rv_clean)
    rv_traps["buildings"]["3:67"] = 12  # literal OpenSHC BT_KILLINGPIT = 67
    rv_traps["buildings"]["3:68"] = 12  # literal OpenSHC BT_PITCHDITCH = 68

    assert len(FAIRNESS_PROFILES) == 4
    for profile_name in FAIRNESS_PROFILES:
        sv_clean = build_seat_view(rv_clean, ru, kp, 1, fairness=profile_name)
        sv_traps = build_seat_view(rv_traps, ru, kp, 1, fairness=profile_name)

        assert 67 not in sv_traps.enemies[3].visible_buildings, profile_name
        assert 68 not in sv_traps.enemies[3].visible_buildings, profile_name
        assert sv_clean == sv_traps, f"Hidden traps 67/68 leaked under {profile_name}"

        t_clean = SeatBeliefTracker(observer=1)
        t_traps = SeatBeliefTracker(observer=1)
        b_clean = t_clean.observe(sv_clean)[3]
        b_traps = t_traps.observe(sv_traps)[3]
        assert b_clean.eco_estimate == b_traps.eco_estimate, (
            f"Hidden traps shifted eco belief under {profile_name}: "
            f"{b_clean.eco_estimate} vs {b_traps.eco_estimate}"
        )


def test_seat_belief_tracker_cadence_invariance_4_vs_80_and_context_provenance():
    """P1: Tick-based decay makes SeatBeliefTracker invariant to polling cadence (4 vs 80),
    and DecisionContext cannot bypass SeatView and tags estimated defaults as ESTIMATE."""
    siege_units = [
        {
            "nr": 910 + i,
            "owner": 3,
            "type": facts.CATAPULT if i < 3 else facts.SWORDSMAN,
            "x": 160 + i,
            "y": 160,
        }
        for i in range(9)
    ]

    tracker_fast = SeatBeliefTracker(observer=1, load_epoch=1)
    tracker_slow = SeatBeliefTracker(observer=1, load_epoch=1)

    for tick in range(4, 801, 4):
        rv, ru, kp = _make_raw_match(tick=tick, enemy_units_extra=siege_units)
        sv = build_seat_view(rv, ru, kp, 1, fairness="fair_human_strict", load_epoch=1)
        tracker_fast.observe(sv)

    for tick in range(80, 801, 80):
        rv, ru, kp = _make_raw_match(tick=tick, enemy_units_extra=siege_units)
        sv = build_seat_view(rv, ru, kp, 1, fairness="fair_human_strict", load_epoch=1)
        tracker_slow.observe(sv)

    bf = tracker_fast.get(3)
    bs = tracker_slow.get(3)
    assert bf is not None and bs is not None
    assert bf.dominant_posture == bs.dominant_posture
    assert bf.eco_estimate == bs.eco_estimate
    for p in POSTURES:
        assert bf.posture_probs[p] == pytest.approx(bs.posture_probs[p], abs=1e-6)
    for r in ROLE_NAMES:
        assert bf.role_comp[r] == pytest.approx(bs.role_comp[r], abs=1e-6)

    # DecisionContext fairness boundary & ESTIMATE provenance checks
    ctx = DecisionContext()
    assert not hasattr(ctx, "estimated_battle_win_prob")
    assert not hasattr(ctx, "ally_gold_deficit")
    assert not hasattr(ctx, "ally_threat_strength")
    assert ctx.context_provenance == "ESTIMATE"
    with pytest.raises(ValueError, match="ESTIMATE"):
        DecisionContext(context_provenance="PROVEN")

    pack = load_all_personalities()["sovereign"]
    engine = MindEngine(pack)
    rv, ru, kp = _make_raw_match(tick=200)
    sv = build_seat_view(rv, ru, kp, 1, fairness=pack.fairness_profile)
    bundle = engine.evaluate(sv, context=ctx)
    trace_by_gate = {g.gate_name: g for g in bundle.audit_trace}
    for est_gate in (
        "economy.relocate_stockpile",
        "economy.wood_reserve",
        "economy.payback_horizon",
        "military.risk_quantile",
        "castle.target_phase",
        "castle.enclose_perimeter",
        "team.tribute_surplus",
    ):
        assert trace_by_gate[est_gate].provenance_kind == "ESTIMATE", est_gate
    for proven_gate in ("economy.food_reserve", "economy.pop_buffer", "military.lord_sortie"):
        assert trace_by_gate[proven_gate].provenance_kind == "PROVEN", proven_gate


# ---------------------------------------------------------------------------
# 6. WitsProfile Ordering & Fairness-vs-Tactic Conflict Checker
# ---------------------------------------------------------------------------


def test_wits_profile_strict_monotonic_ordering_and_zero_cheats():
    tiers = [get_wits_profile(t) for t in WITS_TIER_ORDER]
    assert len(WITS_PROFILES) == 4
    for w in tiers:
        assert w.allow_cheats is False
    for lo, hi in zip(tiers, tiers[1:], strict=False):
        assert lo.tier_rank < hi.tier_rank
        assert lo.decision_cadence_ticks > hi.decision_cadence_ticks
        assert lo.lookahead_depth < hi.lookahead_depth
        assert lo.multitask_squad_cap < hi.multitask_squad_cap
        assert lo.counter_adaptation_scale < hi.counter_adaptation_scale
        assert lo.eco_chain_depth < hi.eco_chain_depth
        assert lo.castle_planning_depth < hi.castle_planning_depth
        assert lo.micro_precision < hi.micro_precision


def test_fairness_conflict_checker_and_pack_validation_rejects_bad_inputs():
    strict = get_fairness_profile("fair_human_strict")
    assert strict.allow_computer_ai_rules is False
    assert strict.allow_rng_pointer_read is False
    assert get_fairness_profile("handicap_human_apm").max_actions_per_second is not None

    conflicts = strict.check_conflicts(
        abilities=["odd.chance", "mil.freeze_ai"],
        tactics=["mil.freeze_computer"],
    )
    assert len(conflicts) == 3

    # Pack validation catches extra keys and out-of-range values
    bad = copy.deepcopy(load_all_personalities()["sovereign"].to_dict())
    bad["unknown_extra_key"] = 123
    with pytest.raises(PackValidationError):
        validate_pack(bad)

    bad_range = copy.deepcopy(load_all_personalities()["sovereign"].to_dict())
    bad_range["economy"]["pop_buffer"] = 10  # min is 50
    with pytest.raises(PackValidationError):
        validate_pack(bad_range)

    assert set(FAIRNESS_PROFILES.keys()) == {
        "fair_human_strict",
        "fair_vs_shc_ai",
        "samurai_daniel_legacy",
        "handicap_human_apm",
    }
