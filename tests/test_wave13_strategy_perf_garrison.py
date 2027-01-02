"""Wave 13C verification suite:
1. Opus #1 — Per-target FFA attack decision, slow parity escalation, away-army target discounting,
   and smaller-army partial recall (Vanilla 1.41 & Ascension 1.2.0).
2. Opus #2 — OpenSHC `ABLE_TO_CLIMB_TOWERS` climbability & wall-connectivity garrison filters.
3. Opus #3 — Balance-aware matchup counter-picking & unified Mercenary/Barracks unit choosers.
4. Astra P0.4 — Multi-second stall elimination (`_lead_home`, `at_hers`/`raiding`, `select_emplacement`,
   `aims.offers`/`choose` & `strike.plan` per-observation memoization + read-only mode).
5. Astra P1.1b — Native cover shooter-mask override invalidation (`0.0 == 0.0` harm) & nit cleanup.
6. Astra P1.2 + Opus #6 — Hand-ported upstream cover-aware waiting (`_lets_him_come` & `_nearer`).
7. Astra P2 — Pure extracted `ai/observe/snapshot_rows.py` preserving all siege unit types (`58`, `60`, etc.).
"""

from __future__ import annotations

import math
import os
import random
import time
import types
from pathlib import Path

import pytest

from ai import facts
from ai.brain import aims, army, cover, emplacement, fortress, strike, ways
from ai.corpus import VANILLA, from_rebalancer_file
from ai.mind.decision import (
    FFA_HOME_RISK_RADIUS,
    PARITY_ESCALATION_START_TICK,
    ROLE_COUNTER_MATRIX,
    DecisionContext,
    MindEngine,
    role_counter_matrix_for_rules,
)
from ai.mind.profile import load_pack
from ai.observe import snapshot_rows
from ai.observe.seat_view import build_seat_view

ROOT = Path(__file__).resolve().parent.parent
PERSONALITIES = ROOT / "ai" / "personalities"
ALL_PACK_NAMES = ("assassin_raider", "eco_boomer", "quartermaster", "siege_fortress", "sovereign")
ASCENSION_BALANCE_PATH = Path(
    r"S:\Projects\UCP\Hillclimb-Ascension\ucp\plugins\Ascension-AI-Balance-1.2.0\resources\balance\ascension_ai.json"
)


@pytest.fixture(scope="module")
def vanilla_rules():
    return VANILLA


@pytest.fixture(scope="module")
def ascension_rules():
    if not ASCENSION_BALANCE_PATH.is_file():
        pytest.skip(f"Ascension 1.2.0 balance file not present: {ASCENSION_BALANCE_PATH}")
    return from_rebalancer_file(ASCENSION_BALANCE_PATH)


def _rules_pair(vanilla_rules, ascension_rules):
    return [("vanilla_141", vanilla_rules), ("ascension_120", ascension_rules)]


def _unit_hp(rules, unit_type: int) -> int:
    hp_map = getattr(rules, "unit_health", None) or {}
    val = hp_map.get(unit_type)
    if val is not None and int(val) > 0:
        return int(val)
    return int(facts.HEALTH.get(unit_type, 10000))


def _make_multi_seat_view(
    *,
    own_units: list[tuple[int, int, int, int]],
    enemies_spec: dict[int, tuple[tuple[int, int], int, list[tuple[int, int, int, int]]]],
    home_pos: tuple[int, int] = (80, 200),
    gold: int = 2500,
    wood: int = 150,
    stone: int = 80,
    pop: int = 60,
    housing: int = 72,
    popularity: int = 6500,
    tick: int = 5000,
    own_team: int = 0,
):
    """Build a strict L0 `SeatView` for 1v1, coalition, or 4-corner FFA tests.

    `enemies_spec`: `{slot: (keep_pos, team_id, [(unit_type, x, y, hp), ...])}`
    """
    lord_max = facts.HEALTH[facts.LORD]
    raw_units = [
        {
            "nr": 1,
            "owner": 1,
            "type": facts.LORD,
            "x": home_pos[0],
            "y": home_pos[1],
            "health": lord_max,
            "state": 0,
        }
    ]
    players = [
        {
            "slot": 1,
            "gold": gold,
            "wood": wood,
            "stone": stone,
            "iron": 40,
            "pitch": 0,
            "popularity": popularity,
            "tax": 2,
            "population": pop,
            "housing": housing,
            "food": 80,
            "ale": 20,
            "team": own_team,
            "alive": 1,
        }
    ]
    buildings = [
        {
            "number": 1,
            "owner": 1,
            "type": 41,
            "x": home_pos[0],
            "y": home_pos[1],
            "hp": 1000,
            "max_hp": 1000,
        }
    ]
    keeps: dict[int, tuple[int, int]] = {1: home_pos}
    uid = 100
    for ut, ux, uy, uhp in own_units:
        uid += 1
        raw_units.append(
            {"nr": uid, "owner": 1, "type": ut, "x": ux, "y": uy, "health": uhp, "state": 0}
        )
    bid = 10
    for eslot, (ekeep, eteam, eunits) in sorted(enemies_spec.items()):
        keeps[eslot] = ekeep
        players.append(
            {
                "slot": eslot,
                "gold": 2000,
                "wood": 100,
                "stone": 50,
                "iron": 0,
                "pitch": 0,
                "popularity": 6000,
                "tax": 0,
                "population": 50,
                "housing": 60,
                "food": 50,
                "ale": 0,
                "team": eteam,
                "alive": 1,
            }
        )
        bid += 1
        buildings.append(
            {
                "number": bid,
                "owner": eslot,
                "type": 41,
                "x": ekeep[0],
                "y": ekeep[1],
                "hp": 1000,
                "max_hp": 1000,
            }
        )
        uid += 1
        raw_units.append(
            {
                "nr": uid,
                "owner": eslot,
                "type": facts.LORD,
                "x": ekeep[0],
                "y": ekeep[1],
                "health": lord_max,
                "state": 0,
            }
        )
        for ut, ux, uy, uhp in eunits:
            uid += 1
            raw_units.append(
                {
                    "nr": uid,
                    "owner": eslot,
                    "type": ut,
                    "x": ux,
                    "y": uy,
                    "health": uhp,
                    "state": 0,
                }
            )
    raw_view = {"tick": tick, "players": players, "buildings": buildings}
    return build_seat_view(raw_view, raw_units, keeps, me=1)


# =============================================================================
# 1. Opus #1 — Per-Target FFA Attack, Parity Escalation, Away-Army & Partial Recall
# =============================================================================


def test_opus1_ffa_per_target_all_5_packs_attack_weak_neighbor_and_hold_vs_strong(
    vanilla_rules, ascension_rules
):
    """Opus #1 (Vanilla & Ascension):
    - 14 swordsmen + 12 archers vs 1 weak 5-archer neighbor + two 60-man far neighbors
      -> ALL 5 packs commit attack against the weak neighbor (`target_slot == 2`)!
    - Nearby 3rd-party 60-man threat within `FFA_HOME_RISK_RADIUS` -> home-risk check holds!
    - Lone strong 60-man opponent -> STILL holds cleanly across ALL 5 packs!"""
    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        sw_hp = _unit_hp(rules, facts.SWORDSMAN)
        ar_hp = _unit_hp(rules, facts.ARCHER)
        own = [(facts.SWORDSMAN, 84, 200, sw_hp)] * 14 + [(facts.ARCHER, 82, 200, ar_hp)] * 12

        sv_ffa = _make_multi_seat_view(
            own_units=own,
            enemies_spec={
                2: ((200, 120), 0, [(facts.ARCHER, 202, 120, ar_hp)] * 5),
                3: ((310, 120), 0, [(facts.SWORDSMAN, 312, 120, sw_hp)] * 60),
                4: ((310, 300), 0, [(facts.SWORDSMAN, 312, 300, sw_hp)] * 60),
            },
            home_pos=(80, 200),
            tick=5000,
        )

        sv_home_risk = _make_multi_seat_view(
            own_units=own,
            enemies_spec={
                2: ((200, 120), 0, [(facts.ARCHER, 202, 120, ar_hp)] * 5),
                # Far seat 3 sends 60 swordsmen right outside our keep (dist=60 <= FFA_HOME_RISK_RADIUS!)
                3: ((310, 120), 0, [(facts.SWORDSMAN, 140, 200, sw_hp)] * 60),
                4: ((310, 300), 0, [(facts.SWORDSMAN, 312, 300, sw_hp)] * 60),
            },
            home_pos=(80, 200),
            tick=5000,
        )

        sv_lone_strong = _make_multi_seat_view(
            own_units=own,
            enemies_spec={
                2: ((280, 200), 0, [(facts.SWORDSMAN, 282, 200, sw_hp)] * 60),
            },
            home_pos=(80, 200),
            tick=5000,
        )

        for pack_name in ALL_PACK_NAMES:
            pack = load_pack(PERSONALITIES / pack_name / "ai.json")
            ctx = DecisionContext(rules=rules)

            b_ffa = MindEngine(pack).evaluate(sv_ffa, context=ctx)
            mp_ffa = b_ffa.military_intent.params
            assert mp_ffa["commit_attack"] is True, f"{label}/{pack_name} refused weak FFA target!"
            assert mp_ffa["target_slot"] == 2, f"{label}/{pack_name} picked wrong FFA target"
            assert mp_ffa["home_risk_hp"] == 0.0

            b_risk = MindEngine(pack).evaluate(sv_home_risk, context=ctx)
            mp_risk = b_risk.military_intent.params
            assert mp_risk["home_risk_hp"] > 0.0
            assert FFA_HOME_RISK_RADIUS >= 60
            assert mp_risk["commit_attack"] is False, (
                f"{label}/{pack_name} ignored nearby 60-man 3rd-party home risk!"
            )

            b_strong = MindEngine(pack).evaluate(sv_lone_strong, context=ctx)
            mp_strong = b_strong.military_intent.params
            assert mp_strong["commit_attack"] is False, (
                f"{label}/{pack_name} suicided into lone 60-man opponent!"
            )


def test_opus1_slow_parity_escalation_breaks_late_stalemate_without_early_regression():
    """Exact parity holds early (`tick <= 8000`, bonus == 0.0), gradually escalates in late game
    so cautious AIs break stalemates, while genuinely outmatched armies NEVER suicide."""
    sw_hp = facts.HEALTH[facts.SWORDSMAN]
    for pack_name in ("sovereign", "quartermaster", "eco_boomer", "siege_fortress"):
        pack = load_pack(PERSONALITIES / pack_name / "ai.json")

        # Early exact parity (20 vs 20 at tick=5000): zero escalation, holds cleanly!
        sv_early = _make_multi_seat_view(
            own_units=[(facts.SWORDSMAN, 84, 200, sw_hp)] * 20,
            enemies_spec={2: ((280, 200), 0, [(facts.SWORDSMAN, 282, 200, sw_hp)] * 20)},
            tick=5000,
        )
        b_early = MindEngine(pack).evaluate(sv_early)
        assert b_early.military_intent.params["parity_escalation_bonus"] == 0.0
        assert b_early.military_intent.params["commit_attack"] is False, pack_name

        # Late prolonged stalemate (20 vs 20 at tick=28000): bounded escalation breaks deadlock!
        sv_late = _make_multi_seat_view(
            own_units=[(facts.SWORDSMAN, 84, 200, sw_hp)] * 20,
            enemies_spec={2: ((280, 200), 0, [(facts.SWORDSMAN, 282, 200, sw_hp)] * 20)},
            tick=28000,
        )
        b_late = MindEngine(pack).evaluate(sv_late)
        assert PARITY_ESCALATION_START_TICK == 8000
        assert b_late.military_intent.params["parity_escalation_bonus"] > 0.0
        assert b_late.military_intent.params["commit_attack"] is True, pack_name

        # Outmatched army (10 vs 30 even at tick=35000): escalation stays 0.0, STILL holds!
        sv_losing = _make_multi_seat_view(
            own_units=[(facts.SWORDSMAN, 84, 200, sw_hp)] * 10,
            enemies_spec={2: ((280, 200), 0, [(facts.SWORDSMAN, 282, 200, sw_hp)] * 30)},
            tick=35000,
        )
        b_losing = MindEngine(pack).evaluate(sv_losing)
        assert b_losing.military_intent.params["parity_escalation_bonus"] == 0.0
        assert b_losing.military_intent.params["commit_attack"] is False, pack_name


def test_opus1_away_army_target_discounting_and_small_army_partial_recall():
    """1. Enemy whose 30 units are far away fighting a neighbor ranks higher than enemy with 30 at keep.
    2. Early 0k/2k armies (6..12 committed units) support proportional partial recall while keeping >= 4."""
    # 1. Away-army target discounting in `evaluate_ffa`
    council = army.Council()
    s_ffa = {
        "me": 1,
        "tick": 6000,
        "home": (80, 200),
        "keeps": {1: (80, 200), 2: (220, 100), 3: (220, 300), 4: (340, 200)},
        "enemies": [2, 3, 4],
        "teams": {1: 0, 2: 0, 3: 0, 4: 0},
        "army": {"melee": list(range(1, 16)), "ranged": list(range(16, 26))},
        # Seat 2 has 0 at keep & 30 far away attacking seat 4; Seat 3 has 30 sitting at its own keep!
        "defence": {2: 0, 3: 30, 4: 25},
        "field": {2: 30, 3: 0, 4: 0},
        "approaching": {2: 0, 3: 0, 4: 0},
        "enemy_economy": {2: 12, 3: 12, 4: 12},
        "bands": [
            {
                "owner": 2,
                "units": list(range(500, 530)),
                "centre": (335, 200),  # 115+ tiles away from seat 2's keep (220, 100)!
                "at_her_keep": False,
                "heads_for": 4,
                "comes": False,
            }
        ],
    }
    ranking, _sandwich = council.evaluate_ffa(s_ffa)
    by_slot = {r.slot: r for r in ranking}
    assert ranking[0].slot == 2
    assert by_slot[2].priority > by_slot[3].priority
    assert by_slot[2].bunker_penalty < by_slot[3].bunker_penalty

    # 2. Smaller-army partial recall down to 6..12 committed units
    for total_units, deficit, expect_ok in (
        (10, 3, True),  # detaches 3, leaves 7 >= 4
        (8, 2, True),  # detaches 2, leaves 6 >= 4
        (6, 2, True),  # detaches 2, leaves 4 >= 4
        (6, 3, False),  # would leave only 3 < 4 -> refused
        (5, 1, False),  # below minimum 6-unit floor -> refused
    ):
        c = army.Council()
        uids = set(range(101, 101 + total_units))
        c._campaign_state.target = 2
        c._campaign_state.unit_ids = set(uids)
        c.campaign_out = set(uids)
        s_small = {
            "home": (80, 200),
            "positions": {nr: (150 + idx * 2, 200) for idx, nr in enumerate(sorted(uids))},
            "fights": {},
            "enemy_lords": {2: 9902},
        }
        recalled = c._detach_partial_home_recall(s_small, deficit, attrition_floor=4)
        if expect_ok:
            assert len(recalled) == deficit
            assert len(c._campaign_state.unit_ids) == total_units - deficit
            assert len(c._campaign_state.unit_ids) >= 4
        else:
            assert recalled == []
            assert len(c._campaign_state.unit_ids) == total_units


# =============================================================================
# 2. Opus #2 — OpenSHC Climbability & Wall-Connectivity Garrison Filter
# =============================================================================


def test_opus2_climbability_constants_and_garrison_filters_cavalry_and_isolated_walls():
    """Horse Archers (74), Knights (28), and siege engines NEVER get tower/wall/gatehouse slots;
    foot shooters take tower slots cleanly and NEVER get posted to isolated unreachable walls."""
    for non_climber in (
        facts.HORSE_ARCHER,
        facts.KNIGHT,
        facts.LADDERMAN,
        facts.CATAPULT,
        facts.TREBUCHET,
        facts.MANGONEL,
        facts.SIEGE_TOWER,
        facts.BATTERING_RAM,
        facts.BALLISTA,
        facts.FIRE_BALLISTA,
    ):
        assert fortress.can_climb_fortifications(non_climber) is False
        assert non_climber in fortress.NON_CLIMBABLE_TYPES

    for climber in (
        facts.ARCHER,
        facts.CROSSBOWMAN,
        facts.ARAB_ARCHER,
        facts.SLINGER,
        facts.FIRE_THROWER,
        facts.SPEARMAN,
        facts.PIKEMAN,
        facts.MACEMAN,
        facts.SWORDSMAN,
        facts.ARAB_SWORDSMAN,
        facts.ASSASSIN,
        facts.SLAVE,
    ):
        assert fortress.can_climb_fortifications(climber) is True

    assert facts.HORSE_ARCHER not in fortress.CLIMBABLE_RANGED_TYPES
    assert facts.ARCHER in fortress.CLIMBABLE_RANGED_TYPES
    assert facts.CROSSBOWMAN in fortress.CLIMBABLE_RANGED_TYPES
    assert facts.ARAB_ARCHER in fortress.CLIMBABLE_RANGED_TYPES
    assert facts.SLINGER in fortress.CLIMBABLE_RANGED_TYPES
    assert facts.KNIGHT not in fortress.CLIMBABLE_MELEE_TYPES

    # Mixed garrison pool: 4 Horse Archers + 6 Arab Archers + 2 Knights + 2 Swordsmen
    ranged_ids = [101, 102, 103, 104, 105, 106, 107, 108, 109, 110]
    melee_ids = [201, 202, 203, 204]
    unit_kinds = {
        101: facts.HORSE_ARCHER,
        102: facts.HORSE_ARCHER,
        103: facts.HORSE_ARCHER,
        104: facts.HORSE_ARCHER,
        105: facts.ARAB_ARCHER,
        106: facts.ARAB_ARCHER,
        107: facts.CROSSBOWMAN,
        108: facts.CROSSBOWMAN,
        109: facts.SLINGER,
        110: facts.ARCHER,
        201: facts.KNIGHT,
        202: facts.KNIGHT,
        203: facts.SWORDSMAN,
        204: facts.ARAB_SWORDSMAN,
    }
    gatehouses = [{"id": 10, "tile": (200, 195), "type": facts.GATEHOUSE_SMALL_TYPE}]
    towers = [
        {
            "id": 20,
            "tile": (194, 195),
            "type": facts.TOWER_SQUARE_TYPE,
            "attached": True,
            "capacity": 4,
        }
    ]
    # Wall tiles: connected strip (205..207, 195) touching 5x5 gatehouse (200..204, 195..199)
    # vs isolated disconnected wall island at (230, 195) and (231, 195)!
    all_walls = {(205, 195), (206, 195), (207, 195), (230, 195), (231, 195)}
    wall_posts = [(206, 195), (230, 195), (231, 195)]

    orders = fortress.plan_garrison_assignments(
        ranged_units=ranged_ids,
        melee_units=melee_ids,
        gatehouses=gatehouses,
        towers=towers,
        keep_tile=(200, 215),
        threat_origin=(240, 195),  # closer to isolated wall (231, 195) to verify filter blocks it!
        wall_positions=wall_posts,
        assassin_threat=True,
        unit_kinds=unit_kinds,
        wall_tiles=all_walls,
    )
    assigned_units = [uid for o in orders for uid in o.unit_ids]
    # ZERO Horse Archers and ZERO Knights assigned anywhere!
    assert not ({101, 102, 103, 104, 201, 202} & set(assigned_units))
    # Foot swordsmen guard gatehouse; foot ranged fill tower (4) + connected wall (2)
    gate_o = next(o for o in orders if o.role == "gatehouse_guard")
    tower_o = next(o for o in orders if o.role == "tower_garrison")
    wall_orders = [o for o in orders if o.role == "wall_garrison"]
    assert gate_o.unit_ids == (203, 204)
    assert tower_o.unit_ids == (105, 106, 107, 108)
    assert len(wall_orders) == 1
    assert wall_orders[0].destination == (206, 195)
    assert wall_orders[0].unit_ids == (109, 110)


# =============================================================================
# 3. Opus #3 — Balance-Aware Matchup Counter-Picking & Unified Unit Choosers
# =============================================================================


def test_opus3_sovereign_unblocked_counter_picking_and_live_rules_matrix(
    vanilla_rules, ascension_rules
):
    """`sovereign` (`counter_adaptation_weight=0.98`, `mobile_skirmish=2.0`) keeps signature
    `mobile_skirmish` on calm start, then genuinely adapts `primary_role` to real enemy armies
    across BOTH Vanilla 1.41 and Ascension 1.2.0!"""
    pack = load_pack(PERSONALITIES / "sovereign" / "ai.json")

    # Live rules counter matrix differs meaningfully under Ascension 1.2.0
    mat_van = role_counter_matrix_for_rules(vanilla_rules)
    mat_asc = role_counter_matrix_for_rules(ascension_rules)
    assert mat_van is ROLE_COUNTER_MATRIX
    diffs = sum(
        abs(mat_van[r1][r2] - mat_asc[r1][r2]) > 0.01 for r1 in mat_van for r2 in mat_van[r1]
    )
    assert diffs >= 10

    picked_by_rules = {}
    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        # Calm start (no visible enemies): preserves sovereign's signature `mobile_skirmish`
        sv_calm = _make_multi_seat_view(
            own_units=[(facts.HORSE_ARCHER, 84, 200, _unit_hp(rules, facts.HORSE_ARCHER))] * 10,
            enemies_spec={2: ((280, 200), 0, [])},
        )
        b_calm = MindEngine(pack).evaluate(sv_calm, context=DecisionContext(rules=rules))
        assert b_calm.military_intent.params["primary_role"] == "mobile_skirmish", label

        # Skewed real enemy armies trigger distinct counter roles!
        picked_roles = {}
        for comp_name, enemy_ut in (
            ("slaves", facts.SLAVE),
            ("macemen", facts.MACEMAN),
            ("crossbows", facts.CROSSBOWMAN),
            ("horse_archers", facts.HORSE_ARCHER),
            ("assassins", facts.ASSASSIN),
            ("siege", facts.CATAPULT),
        ):
            e_hp = _unit_hp(rules, enemy_ut)
            own_list = [(facts.SWORDSMAN, 84, 200, _unit_hp(rules, facts.SWORDSMAN))] * 10
            if enemy_ut == facts.ASSASSIN:
                # L0 fairness: enemy assassins are only visible within ASSASSIN_SEEN (20 tiles)
                own_list.append((facts.ARCHER, 270, 200, _unit_hp(rules, facts.ARCHER)))
            sv_enemy = _make_multi_seat_view(
                own_units=own_list,
                enemies_spec={2: ((280, 200), 0, [(enemy_ut, 282, 200, e_hp)] * 30)},
            )
            bundle = MindEngine(pack).evaluate(sv_enemy, context=DecisionContext(rules=rules))
            picked_roles[comp_name] = bundle.military_intent.params["primary_role"]

        picked_by_rules[label] = picked_roles
        if label == "vanilla_141":
            assert picked_roles["slaves"] == "ranged_dps", (label, picked_roles)
        else:
            assert picked_roles["slaves"] in ("ranged_dps", "mobile_skirmish"), (
                label,
                picked_roles,
            )
        assert picked_roles["macemen"] in ("ranged_dps", "stealth_strike"), (label, picked_roles)
        assert picked_roles["horse_archers"] in ("ranged_dps", "heavy_melee"), (label, picked_roles)
        assert picked_roles["crossbows"] in ("heavy_melee", "stealth_strike"), (label, picked_roles)
        assert picked_roles["assassins"] in ("heavy_melee", "mobile_skirmish"), (
            label,
            picked_roles,
        )
        assert picked_roles["siege"] in ("stealth_strike", "mobile_skirmish"), (label, picked_roles)
        assert len(set(picked_roles.values())) >= 3, (label, picked_roles)

    # Live rules visibly shift counter-role adaptation between Vanilla 1.41 and Ascension 1.2.0
    assert picked_by_rules["vanilla_141"] != picked_by_rules["ascension_120"]


def test_opus3_matchup_unit_choosers_barracks_mercs_and_fire_safety(vanilla_rules, ascension_rules):
    """Unified matchup unit choosers:
    1. Against 30 Macemen with all weapons stocked: barracks picks Swordsmen (27) over 61-86 Crossbowmen!
    2. Fire Thrower (76) friendly-fire safety gate blocks fire throwers next to own wooden buildings
       or alongside friendly melee, while permitting them in open field solo engagements.
    3. `choose_role_unit("heavy_melee")` picks Euro Swordsmen/Pikemen/Macemen over 140g Arab Swordsmen
       under Ascension 1.2.0 when Barracks + weapons are stocked."""
    full_buildings = {
        facts.POST_TYPE: 1,
        facts.BARRACKS_TYPE: 1,
        facts.ARMOURY_TYPE: 1,
        facts.STABLES_TYPE: 1,
    }
    all_weapons_stocked = {
        facts.WARE_RT["BOWS"]: 30,
        facts.WARE_RT["CROSSBOWS"]: 30,
        facts.WARE_RT["SPEARS"]: 30,
        facts.WARE_RT["PIKES"]: 30,
        facts.WARE_RT["MACES"]: 30,
        facts.WARE_RT["SWORDS"]: 30,
        facts.WARE_RT["LEATHER_ARMOR"]: 30,
        facts.WARE_RT["IRON_ARMOR"]: 30,
    }

    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        # 1. Against 30 Macemen with all weapons stocked -> Barracks picks Swordsmen (27), NOT Crossbows (23)!
        pick_mace = army.choose_barracks_unit(
            {facts.MACEMAN: 30},
            buildings=full_buildings,
            goods=all_weapons_stocked,
            gold=2000,
            idle_peasants=20,
            available_horses=10,
            rules=rules,
        )
        assert pick_mace is not None, label
        assert pick_mace[0] == facts.SWORDSMAN, f"{label} picked {pick_mace} instead of Swordsman!"

        # Adapts visibly across distinct enemy compositions (e.g. Slaves vs Macemen vs Crossbows)
        pick_slaves = army.choose_barracks_unit(
            {facts.SLAVE: 30},
            buildings=full_buildings,
            goods=all_weapons_stocked,
            gold=300,
            idle_peasants=20,
            available_horses=10,
            rules=rules,
        )
        assert pick_slaves is not None and pick_slaves[0] in (
            facts.ARCHER,
            facts.SPEARMAN,
            facts.SWORDSMAN,
            facts.PIKEMAN,
            facts.MACEMAN,
        )

        # 2. Mercenary chooser considers all 7 types and enforces Fire Thrower safety gate
        open_pick = army.cheapest(
            {facts.ARAB_SWORDSMAN: 10},
            {},
            0,
            gold=2000,
            peasants=20,
            rules=rules,
            include_all_mercs=True,
            near_own_wooden=False,
        )
        safe_wooden = army.cheapest(
            {facts.ARAB_SWORDSMAN: 10},
            {},
            0,
            gold=2000,
            peasants=20,
            rules=rules,
            include_all_mercs=True,
            near_own_wooden=True,
        )
        safe_melee = army.cheapest(
            {facts.ARAB_SWORDSMAN: 10},
            {facts.ARAB_SWORDSMAN: 2},
            0,
            gold=2000,
            peasants=20,
            rules=rules,
            include_all_mercs=True,
            near_own_wooden=False,
        )
        assert safe_wooden[0] != facts.FIRE_THROWER, label
        assert safe_melee[0] != facts.FIRE_THROWER, label
        if label == "vanilla_141":
            # In open field with zero friendly melee/wood, Vanilla Fire Thrower (only 4 needed!) is eligible
            assert open_pick[0] == facts.FIRE_THROWER

        # Mercenary counter against 30 Slaves picks Slinger or cheap counter when gold-constrained
        merc_slaves = army.choose_counter_unit(
            {facts.SLAVE: 30},
            gold=250,
            peasants=20,
            rules=rules,
            near_own_wooden=True,
        )
        assert merc_slaves is not None and merc_slaves[0] in (
            facts.SLINGER,
            facts.ARAB_ARCHER,
            facts.ASSASSIN,
        )

    # 3. Under Ascension 1.2.0 (Arab Swordsman = 140g!), `choose_role_unit("heavy_melee")`
    # evaluates European Swordsmen/Pikemen/Knights/Macemen alongside Arab Swordsmen and prefers Euro!
    role_asc = army.choose_role_unit(
        "heavy_melee",
        enemy_kinds={facts.MACEMAN: 20},
        buildings=full_buildings,
        goods=all_weapons_stocked,
        gold=1500,
        idle_peasants=20,
        available_horses=10,
        rules=ascension_rules,
    )
    assert role_asc is not None
    assert role_asc[1] == "barracks"
    assert role_asc[0] in (facts.SWORDSMAN, facts.PIKEMAN, facts.MACEMAN, facts.KNIGHT)


# =============================================================================
# 4. Astra P0.4 — Performance & Spatial Hotspots + Memoization
# =============================================================================


def test_astra_p04_emplacement_500_shooters_80_walls_fast_and_never_blocked():
    """500-shooter, 80-wall `select_emplacement` finishes well under target AND fallback never returns blocked."""
    rng = random.Random(42)
    enemy_walls = {3: [{"x": 260 + (i % 20), "y": 180 + (i // 20) * 10} for i in range(80)]}
    enemy_forts = {
        3: [
            {"nr": 1, "type": 77, "x": 265, "y": 185, "hp": 1000},
            {"nr": 2, "type": 46, "x": 270, "y": 200, "hp": 1000},
        ]
    }
    hostile = {i + 1: (250 + rng.randint(0, 50), 170 + rng.randint(0, 60)) for i in range(500)}
    hostile_kinds = {
        i + 1: (facts.CROSSBOWMAN if i % 2 == 0 else facts.ARAB_ARCHER) for i in range(500)
    }
    blocked = {(x, y) for x in range(180, 220) for y in range(185, 215)}

    elapsed_ms = []
    choice = None
    for _ in range(5):
        t0 = time.perf_counter()
        choice = emplacement.select_emplacement(
            facts.CATAPULT,
            (100, 200),
            target_slot=3,
            enemy_keeps={3: (280, 200)},
            enemy_fortifications=enemy_forts,
            enemy_walls=enemy_walls,
            hostile=hostile,
            hostile_kinds=hostile_kinds,
            blocked=blocked,
        )
        elapsed_ms.append((time.perf_counter() - t0) * 1000.0)
    assert choice is not None
    assert choice.place not in blocked
    assert sorted(elapsed_ms)[2] < 15.0, f"Median select_emplacement too slow: {elapsed_ms}"

    # Fallback path: block the exact seed tile AND surrounding box except one unblocked tile
    heavy_blocked = {
        (x, y) for x in range(160, 250) for y in range(140, 260) if (x, y) != (203, 199)
    }
    fb_choice = emplacement.select_emplacement(
        facts.CATAPULT,
        (100, 200),
        target_slot=3,
        enemy_keeps={3: (280, 200)},
        enemy_walls=enemy_walls,
        blocked=heavy_blocked,
        places=[(200, 200)],  # blocked!
    )
    assert fb_choice is not None
    assert fb_choice.place not in heavy_blocked
    assert fb_choice.used_fallback is True


def test_astra_p04_lead_home_172_units_budgeted_fast_zero_frozen():
    """Cold 172 endangered units in `_lead_home` enforce per-look weave budget, finish fast,
    and assign non-burning retreat waypoints to ALL 172 units (zero frozen!)."""
    road = ways.Ways()
    for y in range(100, 260):
        base = (y + 2) * ways.WIDE + 2
        for x in range(100, 260):
            c = base + x
            road.logic[c] = 0x8000
            road.height[c] = 8
    for y in range(101, 259):
        base = (y + 2) * ways.WIDE + 2
        for x in range(101, 259):
            road.link[base + x] = 0xFF
    lines = cover.Lines(road)
    shooters = {i + 1: (180 + (i % 8) * 3, 175 + (i // 8) * 3) for i in range(24)}
    s_kinds = dict.fromkeys(shooters, facts.ARCHER)
    scene = cover.Scene(lines, shooters, s_kinds, (), [(180, 180)], place=1, new_views=24)

    council = army.Council()
    positions = {1000 + i: (170 + (i % 20), 170 + (i // 20)) for i in range(172)}
    kinds = {1000 + i: (facts.ARAB_SWORDSMAN if i % 3 else facts.ASSASSIN) for i in range(172)}
    council.given = {1000 + i: ("move", (115 + (i % 4), 115 + ((i // 4) % 4))) for i in range(172)}

    t0 = time.perf_counter()
    council._lead_home(
        {"positions": positions, "kinds": kinds, "scene": lambda: scene},
        set(council.given.keys()),
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert len(council.led) == 172, f"Expected all 172 endangered units led, got {len(council.led)}"
    budget_ms = 1500.0 if os.environ.get("SAMURAI_DISABLE_NATIVE") == "1" else 500.0
    assert elapsed_ms < budget_ms, f"Cold 172-unit _lead_home took {elapsed_ms:.1f} ms"


def test_astra_p04_spatial_hostile_vs_estate_exact_parity():
    """Spatial `raiding()` / `at_hers()` matches naive O(H*E) bit-for-bit across random & siege cases."""
    rng = random.Random(2027)
    estate = [(100 + (i % 28) * 2, 100 + (i // 28) * 2) for i in range(400)]
    bands = []
    for b_i in range(40):
        # Mix near, boundary (exact CLASH=24 and CLASH+1=25), far siege (75/85), and distant bands
        cx = 100 + rng.randint(-60, 160)
        cy = 100 + rng.randint(-60, 160)
        tiles = {
            b_i * 20 + j: (cx + rng.randint(-6, 6), cy + rng.randint(-6, 6)) for j in range(20)
        }
        far = {nr: (85 if nr % 17 == 0 else (54 if nr % 11 == 0 else 0)) for nr in tiles}
        bands.append({"owner": 2 + (b_i % 2), "tiles": tiles, "far": far, "at_her_keep": False})

    naive = [
        b
        for b in bands
        if any(
            army.distance(at, mine) <= army.CLASH or math.dist(at, mine) <= b["far"].get(nr, 0)
            for nr, at in b["tiles"].items()
            for mine in estate
        )
    ]
    fast = army.raiding({"estate": estate, "bands": bands})
    assert [id(b) for b in fast] == [id(b) for b in naive]


def test_astra_p04_aims_and_strike_per_look_memoization_and_read_only():
    """Repeated `offers()`, `choose()`, and `plan()` calls in the same observation reuse memoized
    results (1 compute across 14 calls), invalidate on tick change, and honor `read_only=True`."""
    aims_obj = aims.Aims()
    storm_calls = 0
    raid_calls = 0

    def fake_storms(_s, enemy, _start, have, _helpers=0):
        nonlocal storm_calls
        storm_calls += 1
        return [aims.Aim(enemy, "lord", max(8, have), 2400.0, 900.0, 0.85, 2.0, 0.0)]

    def fake_raids(_s, _enemy, _start, _counts, _have, _helpers=0):
        nonlocal raid_calls
        raid_calls += 1
        return []

    aims_obj.storms = fake_storms
    aims_obj.raids = fake_raids
    stub_scene = types.SimpleNamespace(map=None, aim=types.SimpleNamespace(_rev=1))
    s_base = {
        "me": 1,
        "tick": 4000,
        "home": (100, 200),
        "keeps": {1: (100, 200), 2: (280, 200)},
        "enemies": [2],
        "lord_tiles": {2: (280, 200)},
        "enemy_lords": {2: 9902},
        "houses": {},
        "hostile": {},
        "hostile_kinds": {},
        "positions": {},
        "spades": [],
        "means": {"gold": 800, "income": 0.2, "fire": 10, "arrivals": 50, "idle": 5, "jobs": 0.0},
        "scene": lambda: stub_scene,
    }

    # 1. Read-only query does NOT mutate `looked_at` or `under_way`, and repeated read-only
    #    queries reuse the preview cache cleanly (ZERO extra recomputes).
    ro_plan = aims_obj.choose(s_base, 10, read_only=True)
    assert ro_plan.now is not None and ro_plan.now.enemy == 2
    assert aims_obj.looked_at == []
    for _ in range(5):
        assert aims_obj.choose(s_base, 10, read_only=True) == ro_plan
    assert storm_calls == 1 and raid_calls == 1
    assert aims_obj.looked_at == []

    # 2. First committed call after read-only runs the committed pass so `looked_at`/state match a
    #    direct commit, then all 13 subsequent committed calls (and further read-only previews!)
    #    reuse the committed cache entry with ZERO extra recomputes!
    for _ in range(14):
        p = aims_obj.choose(s_base, 10)
        assert p == ro_plan
    assert storm_calls == 2 and raid_calls == 2
    assert len(aims_obj.looked_at) == 1
    assert aims_obj.choose(s_base, 10, read_only=True) == ro_plan
    assert storm_calls == 2 and raid_calls == 2

    # 3. Advancing tick invalidates memo cleanly
    s_next = dict(s_base, tick=4040)
    aims_obj.choose(s_next, 10)
    assert storm_calls == 3 and raid_calls == 3

    # 4. Strikes.plan(s, read_only=True) never mutates `self.planned` / `self.alone`, and memoizes
    strikes = strike.Strikes()
    choose_calls = 0
    orig_choose = strikes.aims.choose

    def counted_choose(*args, **kwargs):
        nonlocal choose_calls
        choose_calls += 1
        return orig_choose(*args, **kwargs)

    strikes.aims.storms = fake_storms
    strikes.aims.raids = fake_raids
    strikes.aims.way = lambda *_a, **_kw: None
    strikes.aims.choose = counted_choose
    s_strike = dict(
        s_base,
        army={"melee": [101, 102, 103, 104, 105, 106, 107, 108], "ranged": [], "raiders": []},
        kinds={nr: facts.ASSASSIN for nr in range(101, 109)},
        positions={nr: (102, 200) for nr in range(101, 109)},
        health={nr: 15000 for nr in range(101, 109)},
    )
    p_ro = strikes.plan(s_strike, read_only=True)
    assert p_ro is not None and strikes.planned is None
    for _ in range(10):
        assert strikes.plan(s_strike, read_only=True) == p_ro
    assert choose_calls == 1


# =============================================================================
# 5. Astra P1.1b — Native Cover Shooter-Mask Override Invalidation & Nit Cleanup
# =============================================================================


def test_astra_p11b_overridden_shooter_mask_native_vs_python_exact_zero_harm(monkeypatch):
    """25x25 map with pre-warmed native tree + explicit shooter-mask overrides:
    native and Python return exact identical routes and `0.0 == 0.0` accumulated harm!
    Also confirms unused `Lines._view_gen` / `Lines._terrain_gen` nit removed."""
    road25 = ways.Ways()
    for y in range(100, 125):
        base = (y + 2) * ways.WIDE + 2
        for x in range(100, 125):
            c = base + x
            road25.logic[c] = 0x8000
            road25.height[c] = 8
    for y in range(100, 125):
        base = (y + 2) * ways.WIDE + 2
        for x in range(100, 125):
            c = base + x
            bits = 0
            for d, off in enumerate(ways.OFF):
                if road25.logic[c + off] == 0x8000:
                    bits |= 1 << d
            road25.link[c] = bits

    lines_chk = cover.Lines(road25)
    assert not hasattr(lines_chk, "_view_gen")
    assert not hasattr(lines_chk, "_terrain_gen")

    def _run_case(seed: int, disable_native: bool):
        with monkeypatch.context() as mp:
            if disable_native:
                mp.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
                mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
            else:
                mp.delenv("SAMURAI_DISABLE_NATIVE", raising=False)
            rng = random.Random(seed)
            sc = cover.Scene(
                cover.Lines(road25),
                {1: (112, 112), 2: (112, 114)},
                {1: facts.CROSSBOWMAN, 2: facts.CROSSBOWMAN},
                (),
                [(112, 112)],
                place=1,
            )
            # Pre-warm native tree BEFORE mutating shooter masks
            _ = sc.home((101, 112), (123, 112), 0.5, sc.seen_by_all().at)
            b1 = sc.aim.bits[1][0]
            b2 = sc.aim.bits[2][0]
            full_mask = (1 << b1) | (1 << b2)
            safe_y = rng.choice([101, 102, 122, 123])
            for x in range(100, 125):
                for y in range(100, 125):
                    c = ways.cell((x, y))
                    if y == safe_y or x in (101, 123):
                        sc.who[c] = 0
                    else:
                        sc.who[c] = full_mask if rng.random() < 0.8 else (1 << b1)
            r1 = sc.home((101, 112), (123, 112), 0.5, sc.seen_by_all().at)
            h1 = sum(sc.seen_by_all().harm(t) for t in r1[1:])
            r2 = sc.home((101, 112), (123, 112), 0.5, sc.seen_by_all().at)
            h2 = sum(sc.seen_by_all().harm(t) for t in r2[1:])
            return r1, h1, r2, h2

    for seed in range(25):
        rn1, hn1, rn2, hn2 = _run_case(seed, disable_native=False)
        rp1, hp1, rp2, hp2 = _run_case(seed, disable_native=True)
        assert hn1 == 0.0 and hp1 == 0.0 and hn2 == 0.0 and hp2 == 0.0
        assert rn1 == rp1 and rn2 == rp2

    # Also verify replacing `scene.who` with an external custom list bypasses native safely
    sc_ext = cover.Scene(
        cover.Lines(road25), {1: (112, 112)}, {1: facts.CROSSBOWMAN}, (), [(112, 112)], place=1
    )
    b1 = sc_ext.aim.bits[1][0]
    custom_who = [1 << b1] * cover.CELLS
    for x in range(100, 125):
        custom_who[ways.cell((x, 101))] = 0
    for y in range(100, 125):
        custom_who[ways.cell((101, y))] = 0
        custom_who[ways.cell((123, y))] = 0
    sc_ext.who = custom_who
    r_ext = sc_ext.home((101, 112), (123, 112), 0.5, sc_ext.seen_by_all().at)
    assert sum(sc_ext.seen_by_all().harm(t) for t in r_ext[1:]) == 0.0


# =============================================================================
# 6. Astra P1.2 + Opus #6 — Cover-Aware Waiting (`_lets_him_come` & `_nearer`)
# =============================================================================


def test_astra_p12_opus6_cover_aware_waiting_and_all_exceptions():
    """Covered waiting assassin lets exposed melee chaser walk into cover, with explicit storm,
    prey, shooter, and adjacent-contact exceptions; `_nearer` moves away from newly exposed tile."""
    shot_tiles = {(204, 200), (205, 200), (202, 200)}
    stub_scene = types.SimpleNamespace(
        shot=lambda t: tuple(t) in shot_tiles,
        covered=lambda t: tuple(t) not in shot_tiles,
        strikes_at=lambda _lord: (),
    )

    def _make_state(foe_pos, foe_kind):
        return {
            "hostile": {901: foe_pos},
            "hostile_kinds": {901: foe_kind},
            "scene": lambda: stub_scene,
            "lord_tiles": {2: (250, 200)},
            "keeps": {2: (250, 200)},
            "positions": {101: (200, 200)},
            "tick": 5000,
        }

    squad = types.SimpleNamespace(
        storm=None, prey=set(), enemy=2, units=[101], wave="works", done=0
    )

    # 1. Core behavior: assassin in cover (200, 200), melee chaser in shooter fire (204, 200) -> WAITS!
    s_core = _make_state((204, 200), facts.SPEARMAN)
    assert strike.Strikes._lets_him_come(s_core, squad, 901, (200, 200)) is True

    # 2. Storm exception: active storm -> NEVER waits!
    squad_storm = types.SimpleNamespace(storm=object(), prey=set(), enemy=2, units=[101])
    assert strike.Strikes._lets_him_come(s_core, squad_storm, 901, (200, 200)) is False

    # 3. Prey exception: hunted prey -> NEVER waits!
    squad_prey = types.SimpleNamespace(storm=None, prey={901}, enemy=2, units=[101])
    assert strike.Strikes._lets_him_come(s_core, squad_prey, 901, (200, 200)) is False

    # 4. Shooter exception: enemy shooter won't walk in -> NEVER waits!
    s_shooter = _make_state((204, 200), facts.ARCHER)
    assert strike.Strikes._lets_him_come(s_shooter, squad, 901, (200, 200)) is False

    # 5. Adjacent-contact exception (`apart <= STRIKES == 2`) -> fights back immediately!
    s_adj = _make_state((202, 200), facts.SPEARMAN)
    assert strike.Strikes._lets_him_come(s_adj, squad, 901, (200, 200)) is False

    # 6. Full `_meet` integration: covered assassin is NOT sent out into fire against exposed melee
    strikes = strike.Strikes()
    strikes._meet(s_core, squad)
    assert 101 not in strikes.goal
    # Once melee walks to adjacent contact (202, 200), assassin immediately engages!
    strikes._meet(s_adj, squad)
    assert strikes.goal.get(101) == ("foe", 901)

    # 7. `_nearer` switches away from an exposed waiting tile even if replacement isn't closer to lord
    strikes_n = strike.Strikes()
    exposed_tile = (205, 200)  # in `shot_tiles` -> `covered(exposed_tile) == False`
    safe_alt = (198, 200)  # farther from lord (250, 200), NOT nearer, but covered!
    strikes_n.chosen[2] = 1000
    strikes_n._comers = lambda *_a: (8, [(190, 200)])
    strikes_n.aims.meeting = lambda *_a: safe_alt
    s_nearer = {
        "tick": 1000 + strike.PLANS,
        "lord_tiles": {2: (250, 200)},
        "scene": lambda: stub_scene,
    }
    picked = strikes_n._nearer(s_nearer, 2, [101], 0, exposed_tile, exposed_tile)
    assert picked == safe_alt


# =============================================================================
# 7. Astra P2 — Pure Extracted `ai/observe/snapshot_rows.py`
# =============================================================================


def test_astra_p2_snapshot_rows_preserves_all_siege_types_and_filters_dead():
    """`iter_unit_rows`, `iter_building_rows`, and `extract_siege_unit_rows` handle both bridge
    `{columns, rows}` and list-of-dicts tables, preserving portable shields (60), siege towers (58),
    and all other siege unit types & positions cleanly while filtering dead/destroyed records."""
    units_col_table = {
        "columns": [
            "number",
            "owner",
            "type",
            "x",
            "y",
            "health",
            "state",
            "dying",
            "uid",
            "target_kind",
            "target_unit",
            "target_building",
        ],
        "rows": [
            [1, 1, facts.CATAPULT, 120, 200, 10000, 0, 0, 5001, None, None, None],
            [2, 1, facts.SIEGE_TOWER, 122, 200, 15000, 1, 0, 5002, None, None, None],
            [3, 1, facts.PORTABLE_SHIELD, 124, 200, 8000, 0, 0, 5003, None, None, None],
            [4, 1, facts.BATTERING_RAM, 126, 200, 20000, 6, 0, 5004, None, None, None],
            [5, 1, facts.TREBUCHET, 128, 200, 12000, 0, 0, 5005, None, None, 77],
            [6, 1, facts.ARCHER, 130, 200, 0, 0, 0, 5006, None, None, None],  # 0 HP -> filtered
            [7, 1, facts.ARCHER, 131, 200, 5000, 113, 0, 5007, None, None, None],  # dead state
            [8, 1, facts.ARCHER, 132, 200, 5000, 0, 1, 5008, None, None, None],  # dying flag
        ],
    }
    rows_col = list(snapshot_rows.iter_unit_rows(units_col_table))
    assert [r["nr"] for r in rows_col] == [1, 2, 3, 4, 5]
    types_seen = {r["type"] for r in rows_col}
    assert {
        facts.CATAPULT,
        facts.SIEGE_TOWER,
        facts.PORTABLE_SHIELD,
        facts.BATTERING_RAM,
        facts.TREBUCHET,
    } == types_seen
    assert rows_col[1]["type"] == 58 and (rows_col[1]["x"], rows_col[1]["y"]) == (122, 200)
    assert rows_col[2]["type"] == 60 and (rows_col[2]["x"], rows_col[2]["y"]) == (124, 200)
    assert rows_col[4]["target_building"] == 77

    # List-of-dicts format (with legacy aliases too) produces exact matching records
    units_list = [
        {
            "nr": 2,
            "besitzer": 1,
            "typ": 58,
            "x": 122,
            "y": 200,
            "leben": 15000,
            "zustand": 1,
            "kennung": 5002,
        },
        {
            "number": 3,
            "owner": 1,
            "type": 60,
            "x": 124,
            "y": 200,
            "hp": 8000,
            "state": 0,
            "uid": 5003,
        },
        {"nr": 9, "owner": 1, "type": 70, "x": 125, "y": 200, "hp": 5000, "tot": 1},
    ]
    rows_list = list(snapshot_rows.iter_unit_rows(units_list))
    assert len(rows_list) == 2
    assert {(r["type"], r["x"], r["y"], r["uid"]) for r in rows_list} == {
        (58, 122, 200, 5002),
        (60, 124, 200, 5003),
    }

    siege_only = snapshot_rows.extract_siege_unit_rows(units_col_table, owner=1)
    assert len(siege_only) == 5

    # Buildings normalizer (both formats, excludes state==3 and hp<0)
    bldg_col = {
        "columns": ["number", "owner", "type", "x", "y", "health", "state", "uid"],
        "rows": [
            [10, 1, facts.BARRACKS_TYPE, 95, 205, 500, 1, 9010],
            [11, 1, facts.TOWER_SQUARE_TYPE, 110, 200, 1000, 3, 9011],  # destroyed
            [12, 1, facts.HOVEL_TYPE, 90, 210, -5, 1, 9012],  # negative hp
        ],
    }
    b_rows = list(snapshot_rows.iter_building_rows(bldg_col))
    assert len(b_rows) == 1
    assert b_rows[0] == {
        "nr": 10,
        "owner": 1,
        "type": facts.BARRACKS_TYPE,
        "x": 95,
        "y": 205,
        "hp": 500,
        "uid": 9010,
        "state": 1,
    }
    b_list = [
        {
            "nr": 10,
            "besitzer": 1,
            "typ": facts.BARRACKS_TYPE,
            "x": 95,
            "y": 205,
            "hp": 500,
            "zustand": 1,
            "uid": 9010,
        },
        {"nr": 11, "owner": 1, "type": facts.HOVEL_TYPE, "x": 90, "y": 210, "hp": 100, "state": 3},
    ]
    assert list(snapshot_rows.iter_building_rows(b_list)) == b_rows


# =============================================================================
# 8. Sign-Off Regression Tests: Read-Only Memoization Parity & Emplacement Safety
# =============================================================================


def test_readonly_strike_plan_and_aims_preview_never_alters_committed_state():
    """Calling `st.plan(s, read_only=True)` before `st.plan(s)` MUST produce bit-identical
    committed state to direct `st.plan(s)` across returned plan, `aims.offered`, `aims.looked_at`,
    `aims.tried`, `aims.under_way`, and `mason.lasts(...)`."""
    from ai.brain import mason
    from tests import test_brain_strike as tbs

    s_direct = tbs.picture(
        range(101, 125),
        foes=tbs.BESIDE_HIM,
        enemy_lords={tbs.HIS: tbs.HIS_LORD},
        houses=(),
        stake=9000,
        tick=4000,
    )
    s_preview = tbs.picture(
        range(101, 125),
        foes=tbs.BESIDE_HIM,
        enemy_lords={tbs.HIS: tbs.HIS_LORD},
        houses=(),
        stake=9000,
        tick=4000,
    )

    st_direct = strike.Strikes()
    plan_direct = st_direct.plan(s_direct)

    st_preview = strike.Strikes()
    plan_ro = st_preview.plan(s_preview, read_only=True)
    # Read-only preview must not mutate committed Aims or Strikes state
    assert st_preview.planned is None
    assert st_preview.aims.looked_at == []
    assert st_preview.aims.tried == {}
    assert st_preview.aims.offered == []

    plan_after_ro = st_preview.plan(s_preview)

    assert plan_ro == plan_direct
    assert plan_after_ro == plan_direct
    assert st_preview.aims.offered == st_direct.aims.offered
    assert len(st_preview.aims.looked_at) == len(st_direct.aims.looked_at)
    assert st_preview.aims.looked_at == st_direct.aims.looked_at
    assert list(st_preview.aims.tried) == list(st_direct.aims.tried)
    assert st_preview.aims.tried == st_direct.aims.tried
    assert st_preview.aims.under_way == st_direct.aims.under_way
    lasts_direct = mason.lasts(
        [*st_direct.aims.looked_at, *st_direct.aims.under_way], [tbs.HIS], 4000
    )
    lasts_after_ro = mason.lasts(
        [*st_preview.aims.looked_at, *st_preview.aims.under_way], [tbs.HIS], 4000
    )
    assert lasts_after_ro == lasts_direct
    assert math.isfinite(lasts_direct) and lasts_direct > 0.0

    # Also verify direct Aims.offers(read_only=True) -> Aims.offers() and
    # Aims.choose(read_only=True) -> Aims.choose() parity!
    a_direct = aims.Aims()
    off_direct = a_direct.offers(s_direct, tbs.HIS, s_direct["home"], 24)
    a_prev = aims.Aims()
    off_ro = a_prev.offers(s_preview, tbs.HIS, s_preview["home"], 24, read_only=True)
    assert a_prev.tried == {}
    off_commit = a_prev.offers(s_preview, tbs.HIS, s_preview["home"], 24)
    assert off_ro == off_commit == off_direct
    assert a_prev.tried == a_direct.tried

    c_direct = aims.Aims()
    ch_direct = c_direct.choose(s_direct, 24)
    c_prev = aims.Aims()
    ch_ro = c_prev.choose(s_preview, 24, read_only=True)
    assert c_prev.looked_at == [] and c_prev.tried == {}
    ch_commit = c_prev.choose(s_preview, 24)
    assert ch_ro == ch_commit == ch_direct
    assert c_prev.looked_at == c_direct.looked_at
    assert c_prev.tried == c_direct.tried


def test_select_emplacement_target_isolation_and_zero_target_blocked_fallback():
    """`select_emplacement` must:
    1. Return `None` when `target_slot=3` is requested but `enemy_keeps` only contains seat 4
       (never target seat 4's keep while reporting `target_slot=3`).
    2. Return `None` when every in-range tile is blocked (never fall back to an unblocked tile
       with zero targets inside `raw_reach`)."""
    # 1. Target isolation: target_slot=3 missing from enemy_keeps={4: (250, 200)} -> MUST be None!
    isolated = emplacement.select_emplacement(
        facts.CATAPULT,
        home=(100, 200),
        target_slot=3,
        enemy_keeps={4: (250, 200)},
        rules=VANILLA,
    )
    assert isolated is None

    # 2. Blocked-seed fallback: every tile within raw_reach=10 of target (200, 200) is blocked,
    #    while unblocked tiles exist outside raw_reach (e.g. distance 15..25). MUST return None!
    short_fight = {"reach": {facts.CATAPULT: 10.0}}
    target_pt = (200, 200)
    blocked_all_in_range = {
        (200 + dx, 200 + dy)
        for dx in range(-10, 11)
        for dy in range(-10, 11)
        if dx * dx + dy * dy <= 100
    }
    # 2a. Explicit out-of-range unblocked candidates passed via `places` -> MUST return None!
    out_of_range_places = [(185, 200), (180, 200), (215, 200)]
    res_places = emplacement.select_emplacement(
        facts.CATAPULT,
        home=(140, 200),
        target_slot=4,
        enemy_keeps={4: target_pt},
        blocked=blocked_all_in_range,
        places=out_of_range_places,
        fight=short_fight,
        range_margin=1.0,
    )
    assert res_places is None

    # 2b. Generated candidates + expanding ring + angular sweep with all in-range tiles blocked ->
    #     unblocked tiles exist at ring distance > 10, MUST still return None!
    res_generated = emplacement.select_emplacement(
        facts.CATAPULT,
        home=(140, 200),
        target_slot=4,
        enemy_keeps={4: target_pt},
        blocked=blocked_all_in_range,
        fight=short_fight,
        range_margin=1.0,
    )
    assert res_generated is None
