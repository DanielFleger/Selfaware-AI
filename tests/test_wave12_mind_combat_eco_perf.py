"""Wave 12C verification suite: Assault commitment hysteresis, Lord-finish lock,
proportional raider defense, plain closed-wall breach detection, target-aware live-rules
siege & emplacement, secondary-front & cover performance hotspots, balance-agnostic
distance valuation (`value_by_way`), unified prior keying, 0k/2k/3k/10k opening scaling,
fairness occupancy helper, and Mind Hand-vs-telemetry field contracts.
"""

from __future__ import annotations

import array
import json
import math
import random
import statistics
import time
from pathlib import Path

import pytest

from ai import facts
from ai.brain import cover, economy, emplacement, growth, siege, situation, ways
from ai.brain.army import _WORKER_KINDS, Council, distance
from ai.corpus import VANILLA, from_rebalancer_file, schema
from ai.mind.decision import (
    FEAR_TARGET_RANGE,
    HAND_CONSUMED_FIELDS,
    LAUNCH_LCB_FLOOR,
    SUSTAIN_LCB_FLOOR,
    TAX_MODE_CONTRACTS,
    TELEMETRY_ONLY_FIELDS,
    DecisionContext,
    MindEngine,
)
from ai.mind.profile import load_pack
from ai.observe.seat_view import build_seat_view

ROOT = Path(__file__).resolve().parent.parent
PERSONALITIES = ROOT / "ai" / "personalities"
WORTHS_PATH = ROOT / "ai" / "catalog" / "worths.json"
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


def _make_seat_view(
    own_units: list[tuple[int, int, int, int, int]],
    enemy_units: list[tuple[int, int, int, int, int]],
    *,
    home_pos: tuple[int, int] = (100, 200),
    enemy_pos: tuple[int, int] = (280, 200),
    gold: int = 2000,
    wood: int = 150,
    stone: int = 80,
    pop: int = 60,
    housing: int = 72,
    popularity: int = 65,
    enemy_lord_hp_frac: float = 1.0,
    own_lord_hp_frac: float = 1.0,
    tick: int = 5000,
):
    lord_max = facts.HEALTH[facts.LORD]
    raw_units = [
        {
            "nr": 1,
            "owner": 1,
            "type": facts.LORD,
            "x": home_pos[0],
            "y": home_pos[1],
            "health": max(1, int(round(lord_max * own_lord_hp_frac))),
            "state": 0,
        },
        {
            "nr": 2,
            "owner": 2,
            "type": facts.LORD,
            "x": enemy_pos[0],
            "y": enemy_pos[1],
            "health": max(1, int(round(lord_max * enemy_lord_hp_frac))),
            "state": 0,
        },
    ]
    uid = 100
    for kind, x, y, hp, state in own_units:
        uid += 1
        raw_units.append(
            {"nr": uid, "owner": 1, "type": kind, "x": x, "y": y, "health": hp, "state": state}
        )
    for kind, x, y, hp, state in enemy_units:
        uid += 1
        raw_units.append(
            {"nr": uid, "owner": 2, "type": kind, "x": x, "y": y, "health": hp, "state": state}
        )
    raw_view = {
        "tick": tick,
        "players": [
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
                "team": 1,
                "alive": 1,
            },
            {
                "slot": 2,
                "gold": 2000,
                "wood": 100,
                "stone": 50,
                "iron": 0,
                "pitch": 0,
                "popularity": 60,
                "tax": 0,
                "population": 50,
                "housing": 60,
                "food": 50,
                "ale": 0,
                "team": 2,
                "alive": 1,
            },
        ],
        "buildings": [
            {
                "number": 1,
                "owner": 1,
                "type": 70,
                "x": home_pos[0],
                "y": home_pos[1],
                "hp": 1000,
                "max_hp": 1000,
            },
            {
                "number": 2,
                "owner": 2,
                "type": 70,
                "x": enemy_pos[0],
                "y": enemy_pos[1],
                "hp": 1000,
                "max_hp": 1000,
            },
        ],
    }
    return build_seat_view(raw_view, raw_units, {1: home_pos, 2: enemy_pos}, me=1)


def _make_council_state(
    *,
    home: tuple[int, int] = (100, 200),
    enemy_keep: tuple[int, int] = (280, 200),
    own_assault: list[tuple[int, int, tuple[int, int]]] = (),
    own_home: list[tuple[int, int, tuple[int, int]]] = (),
    hostiles: list[tuple[int, int, tuple[int, int]]] = (),
    threats_me: list[tuple[int, int, tuple[int, int]]] = (),
    enemy_lord_hp: int = 150000,
    own_lord_hp: int = 150000,
    rules=None,
    extra: dict | None = None,
) -> dict:
    positions: dict[int, tuple[int, int]] = {}
    kinds: dict[int, int] = {}
    melee: list[int] = []
    ranged: list[int] = []
    for nr, kind, pos in (*own_assault, *own_home):
        positions[nr] = pos
        kinds[nr] = kind
        if kind in facts.RANGED_UNITS:
            ranged.append(nr)
        else:
            melee.append(nr)
    hostile: dict[int, tuple[int, int]] = {}
    hostile_kinds: dict[int, int] = {}
    for nr, kind, pos in hostiles:
        hostile[nr] = pos
        hostile_kinds[nr] = kind
    threat_rows = []
    for nr, kind, pos in threats_me:
        hostile[nr] = pos
        hostile_kinds[nr] = kind
        threat_rows.append({"nr": nr, "owner": 2, "type": kind, "x": pos[0], "y": pos[1]})
    s = {
        "me": 1,
        "tick": 6000,
        "home": home,
        "keeps": {1: home, 2: enemy_keep},
        "enemies": [2],
        "positions": positions,
        "kinds": kinds,
        "army": {"melee": melee, "ranged": ranged, "raiders": []},
        "hostile": hostile,
        "hostile_kinds": hostile_kinds,
        "defence": {2: len(hostile)},
        "threats": {1: threat_rows},
        "lord_tiles": {1: home, 2: enemy_keep},
        "enemy_lords": {2: 9902},
        "enemy_lord_hp": {2: enemy_lord_hp},
        "enemy_lord_max_hp": {2: facts.HEALTH[facts.LORD]},
        "my_lord_hp": own_lord_hp / float(facts.HEALTH[facts.LORD]),
        "own_lord_hp_ratio": own_lord_hp / float(facts.HEALTH[facts.LORD]),
        "campaign_enabled": True,
        "commit_attack": True,
        "rules": rules or VANILLA,
    }
    if extra:
        s.update(extra)
    return s


# =============================================================================
# 1. Opus P0 #1 — Assault Commitment Hysteresis, Lord-Finish Lock & Raider Immunity
# =============================================================================


def test_p0_separate_launch_vs_sustain_lcb_hysteresis():
    """Launching requires lcb >= 0.52 while an active assault sustains down to 0.36."""
    pack = load_pack(PERSONALITIES / "siege_fortress" / "ai.json")
    engine = MindEngine(pack)

    # Fresh launch: 24 own swordsmen staged at HOME vs 17 enemy swordsmen (no lord finish):
    # p = 24 / 41 = 0.585, risk_q = 0.90 -> lcb ≈ 0.508 sits squarely in [0.36, 0.52)!
    sv_staged = _make_seat_view(
        own_units=[(facts.SWORDSMAN, 105, 200, 25000, 0)] * 24,
        enemy_units=[(facts.SWORDSMAN, 282, 200, 25000, 0)] * 17,
        enemy_lord_hp_frac=0.90,
    )
    b_launch = engine.evaluate(sv_staged, context=DecisionContext(campaign_active=False))
    mp_l = b_launch.military_intent.params
    assert SUSTAIN_LCB_FLOOR <= mp_l["lcb_win_prob"] < LAUNCH_LCB_FLOOR
    assert mp_l["effective_lcb_floor"] == pytest.approx(LAUNCH_LCB_FLOOR)
    assert mp_l["commit_attack"] is False

    # Active assault (campaign_active=True, troops engaged at enemy keep): sustains down to 0.36!
    sv_engaged = _make_seat_view(
        own_units=[(facts.SWORDSMAN, 276, 200, 25000, 106)] * 24,
        enemy_units=[(facts.SWORDSMAN, 282, 200, 25000, 106)] * 17,
        enemy_lord_hp_frac=0.90,
    )
    b_sustain = engine.evaluate(
        sv_engaged,
        context=DecisionContext(campaign_active=True, assault_units_count=24),
    )
    mp_s = b_sustain.military_intent.params
    assert mp_s["effective_lcb_floor"] == pytest.approx(SUSTAIN_LCB_FLOOR)
    assert mp_s["commit_attack"] is True
    assert b_sustain.military_intent.action.startswith(("focused_strike:", "multi_front_strike:"))

    # Overwhelmingly lost assault (6 vs 40, no lord finish): lcb < 0.36 -> aborts cleanly
    sv_lost = _make_seat_view(
        own_units=[(facts.SWORDSMAN, 276, 200, 25000, 106)] * 6,
        enemy_units=[(facts.SWORDSMAN, 282, 200, 25000, 106)] * 40,
        enemy_lord_hp_frac=0.95,
    )
    b_abort = engine.evaluate(
        sv_lost,
        context=DecisionContext(campaign_active=True, assault_units_count=6),
    )
    assert b_abort.military_intent.params["lcb_win_prob"] < SUSTAIN_LCB_FLOOR
    assert b_abort.military_intent.params["commit_attack"] is False


@pytest.mark.parametrize("personality", ["siege_fortress", "eco_boomer"])
def test_p0_opus_counterfactual1_lord_finish_stays_committed_both_balances(
    personality, vanilla_rules, ascension_rules
):
    """Opus CF1 (Vanilla & Ascension): 24 men fighting enemy Lord at 18% HP vs 17 defenders
    at lcb ≈ 0.508 stays committed in BOTH Mind and Council with zero release."""
    pack = load_pack(PERSONALITIES / personality / "ai.json")
    sv = _make_seat_view(
        own_units=[(facts.SWORDSMAN, 278, 200, 25000, 106)] * 24,
        enemy_units=[(facts.SWORDSMAN, 282, 200, 25000, 106)] * 17,
        enemy_lord_hp_frac=0.18,
    )
    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        eng = MindEngine(pack)
        ctx = DecisionContext(
            campaign_active=True,
            lord_finish_active=True,
            enemy_lord_hp_ratio=0.18,
            assault_units_count=24,
        )
        bundle = eng.evaluate(sv, context=ctx)
        mp = bundle.military_intent.params
        assert mp["commit_attack"] is True, f"{personality}/{label}"
        assert mp["lord_finish_active"] is True, f"{personality}/{label}"
        assert mp["home_crisis_active"] is False, f"{personality}/{label}"
        assert bundle.military_intent.action.startswith(("focused_strike:", "multi_front_strike:"))

        # Council with active 24-man assault in lord_finish MUST stay locked even under
        # routine defensive_hold / commit_attack=False / campaign_enabled=False!
        council = Council()
        assault_ids = list(range(101, 125))
        council._campaign_state.target = 2
        council._campaign_state.mode = "assault"
        council._campaign_state.phase = "finish"
        council._campaign_state.unit_ids = set(assault_ids)
        council._campaign_state.started_count = 24
        council._campaign_state.peak_count = 24
        council._campaign_state.lord_finish_locked = True
        council.campaign_out = set(assault_ids)
        council._campaign_target = 2
        council.pictures = 10

        for routine_override in (
            {"military_action": "hold_and_prepare:siege_breach", "commit_attack": False},
            {"military_action": "build_defence_chest", "commit_attack": False},
            {"military_action": "defend_home", "commit_attack": False},
            {"campaign_enabled": False},
        ):
            s = _make_council_state(
                own_assault=[(nr, facts.SWORDSMAN, (278, 200)) for nr in assault_ids],
                hostiles=[(500 + i, facts.SWORDSMAN, (282, 200)) for i in range(17)],
                enemy_lord_hp=int(facts.HEALTH[facts.LORD] * 0.18),
                rules=rules,
                extra=routine_override,
            )
            council.pictures += 1
            orders = council._campaign(s, assault_ids, [])
            assert council._campaign_state.target == 2, (label, routine_override)
            assert len(council._campaign_state.unit_ids) == 24, (label, routine_override)
            assert orders, f"Lord-finish assault dropped orders under {routine_override}"


def test_p0_opus_counterfactual2_small_raids_zero_recall_both_balances(
    vanilla_rules, ascension_rules
):
    """Opus CF2 (Vanilla & Ascension): sovereign with (a) 3 swordsmen vs 12 defenders and
    (b) 1 raider vs 4 defenders while 48 men fight enemy Lord -> zero crisis, zero recall!"""
    pack = load_pack(PERSONALITIES / "sovereign" / "ai.json")
    cases = [
        ("3_swordsmen_vs_12_defenders", 3, 12),
        ("1_raider_vs_4_defenders", 1, 4),
    ]
    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        for case_name, n_raiders, n_def in cases:
            sv = _make_seat_view(
                own_units=(
                    [(facts.SWORDSMAN, 278, 200, 25000, 106)] * 48
                    + [(facts.SWORDSMAN, 102, 200, 25000, 0)] * n_def
                ),
                enemy_units=(
                    [(facts.SWORDSMAN, 105, 200, 25000, 106)] * n_raiders
                    + [(facts.ARCHER, 282, 200, 10000, 0)] * 14
                ),
                enemy_lord_hp_frac=0.55,
            )
            eng = MindEngine(pack)
            bundle = eng.evaluate(
                sv,
                context=DecisionContext(campaign_active=True, assault_units_count=48),
            )
            mp = bundle.military_intent.params
            assert mp["home_crisis_active"] is False, (label, case_name)
            assert mp["recall_mode"] == "none", (label, case_name)
            assert mp["recall_units_needed"] == 0, (label, case_name)
            assert bundle.portfolio_intent.params["home_crisis_preempted"] is False
            assert mp["commit_attack"] is True, (label, case_name)
            assert bundle.military_intent.action.startswith(
                ("focused_strike:", "multi_front_strike:")
            )

            # Council also keeps all 48 assault units committed with zero recall
            council = Council()
            assault_ids = list(range(101, 149))
            home_ids = list(range(201, 201 + n_def))
            council._campaign_state.target = 2
            council._campaign_state.mode = "assault"
            council._campaign_state.phase = "storm"
            council._campaign_state.unit_ids = set(assault_ids)
            council._campaign_state.started_count = 48
            council._campaign_state.peak_count = 48
            council.campaign_out = set(assault_ids)
            council._campaign_target = 2
            council.pictures = 15

            s = _make_council_state(
                own_assault=[(nr, facts.SWORDSMAN, (278, 200)) for nr in assault_ids],
                own_home=[(nr, facts.SWORDSMAN, (102, 200)) for nr in home_ids],
                hostiles=[(600 + i, facts.ARCHER, (282, 200)) for i in range(14)],
                threats_me=[(700 + i, facts.SWORDSMAN, (105, 200)) for i in range(n_raiders)],
                rules=rules,
                extra={"mind_decision": bundle},
            )
            council._reconcile_campaign(s, assault_ids + home_ids, [])
            assert council._campaign_state.target == 2, (label, case_name)
            assert len(council._campaign_state.unit_ids) == 48, (label, case_name)
            assert len(council._campaign_state.last_partial_recall_units) == 0


def test_p0_real_home_collapse_recalls_and_moderate_threat_partial_recall(
    vanilla_rules, ascension_rules
):
    """Opus CF3 (Vanilla & Ascension):
    1. Genuine home collapse (25 swordsmen overwhelming 4 archers & damaged Lord) -> full recall!
    2. Moderate home threat against a 48-man strike force -> proportional partial recall only!"""
    pack = load_pack(PERSONALITIES / "sovereign" / "ai.json")

    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        # 1. Genuine home collapse -> full recall (even if lord_finish was active!)
        sv_collapse = _make_seat_view(
            own_units=(
                [(facts.SWORDSMAN, 278, 200, 25000, 106)] * 40
                + [(facts.ARCHER, 102, 200, 10000, 0)] * 4
            ),
            enemy_units=[(facts.SWORDSMAN, 103, 200, 25000, 106)] * 25,
            own_lord_hp_frac=0.45,
            enemy_lord_hp_frac=0.20,
        )
        eng = MindEngine(pack)
        b_col = eng.evaluate(
            sv_collapse,
            context=DecisionContext(
                campaign_active=True,
                lord_finish_active=True,
                enemy_lord_hp_ratio=0.20,
                assault_units_count=40,
            ),
        )
        mp_c = b_col.military_intent.params
        assert mp_c["home_crisis_active"] is True, label
        assert mp_c["home_collapse"] is True, label
        assert mp_c["recall_mode"] == "full", label
        assert b_col.military_intent.action == "emergency_home_defense", label
        assert b_col.portfolio_intent.params["home_crisis_preempted"] is True, label

        council = Council()
        assault_ids = list(range(101, 141))
        home_ids = list(range(201, 205))
        council._campaign_state.target = 2
        council._campaign_state.mode = "assault"
        council._campaign_state.phase = "finish"
        council._campaign_state.unit_ids = set(assault_ids)
        council._campaign_state.started_count = 40
        council._campaign_state.peak_count = 40
        council._campaign_state.lord_finish_locked = True
        council.campaign_out = set(assault_ids)
        council._campaign_target = 2
        council.pictures = 20

        s_col = _make_council_state(
            own_assault=[(nr, facts.SWORDSMAN, (278, 200)) for nr in assault_ids],
            own_home=[(nr, facts.ARCHER, (102, 200)) for nr in home_ids],
            threats_me=[(800 + i, facts.SWORDSMAN, (103, 200)) for i in range(25)],
            own_lord_hp=int(facts.HEALTH[facts.LORD] * 0.45),
            enemy_lord_hp=int(facts.HEALTH[facts.LORD] * 0.20),
            rules=rules,
            extra={"mind_decision": b_col},
        )
        council._reconcile_campaign(s_col, assault_ids, home_ids)
        assert council._campaign_state.target is None, label
        assert not council._campaign_state.unit_ids, label

        # 2. Moderate home threat (10 enemy swordsmen vs 8 home swordsmen -> threat exceeds
        # home defenders without collapsing keep) against 48-man strike force -> PARTIAL recall!
        sv_mod = _make_seat_view(
            own_units=(
                [(facts.SWORDSMAN, 278, 200, 25000, 106)] * 48
                + [(facts.SWORDSMAN, 102, 200, 25000, 0)] * 8
            ),
            enemy_units=(
                [(facts.SWORDSMAN, 106, 200, 25000, 106)] * 10
                + [(facts.ARCHER, 282, 200, 10000, 0)] * 12
            ),
            own_lord_hp_frac=0.95,
            enemy_lord_hp_frac=0.60,
        )
        b_mod = MindEngine(pack).evaluate(
            sv_mod,
            context=DecisionContext(campaign_active=True, assault_units_count=48),
        )
        mp_m = b_mod.military_intent.params
        assert mp_m["recall_mode"] == "partial", label
        assert 1 <= mp_m["recall_units_needed"] < 24, label
        assert mp_m["home_collapse"] is False, label

        # Council detaches only a proportional slice, keeping the main strike force intact!
        council_p = Council()
        assault_48 = list(range(101, 149))
        home_8 = list(range(201, 209))
        council_p._campaign_state.target = 2
        council_p._campaign_state.mode = "assault"
        council_p._campaign_state.phase = "storm"
        council_p._campaign_state.unit_ids = set(assault_48)
        council_p._campaign_state.started_count = 48
        council_p._campaign_state.peak_count = 48
        council_p.campaign_out = set(assault_48)
        council_p._campaign_target = 2
        council_p.pictures = 25

        s_mod = _make_council_state(
            own_assault=[(nr, facts.SWORDSMAN, (278, 200)) for nr in assault_48],
            own_home=[(nr, facts.SWORDSMAN, (102, 200)) for nr in home_8],
            hostiles=[(600 + i, facts.ARCHER, (282, 200)) for i in range(12)],
            threats_me=[(750 + i, facts.SWORDSMAN, (106, 200)) for i in range(10)],
            own_lord_hp=int(facts.HEALTH[facts.LORD] * 0.95),
            rules=rules,
            extra={
                "mind_decision": b_mod,
                "recall_mode": "partial",
                "recall_units_needed": mp_m["recall_units_needed"],
            },
        )
        council_p._reconcile_campaign(s_mod, assault_48 + home_8, [])
        assert council_p._campaign_state.target == 2, label
        assert 24 <= len(council_p._campaign_state.unit_ids) < 48, label
        assert len(council_p._campaign_state.last_partial_recall_units) > 0, label


# =============================================================================
# 2. Opus P1 #4 — Closed-Wall Breach Detection & Target-Aware Multi-Engine Siege
# =============================================================================


def test_p1_plain_closed_wall_breach_detection_no_gate_no_tower():
    """Plain closed walls with ZERO gatehouses or towers MUST set needs_breach / breach phase
    and NEVER spam useless `move` orders straight onto the walled-off enemy keep."""
    road = ways.Ways()
    road.height[:] = bytearray([8]) * ways.CELLS
    road.logic[:] = array.array("I", [0x8000]) * ways.CELLS
    # Build a walkable exterior and a closed WALL ring around enemy keep (280, 200)
    # with NO gatehouse and NO tower anywhere!
    keep_x, keep_y = 280, 200
    wall_tiles: list[tuple[int, int]] = []
    for dx in range(-8, 9):
        for dy in range(-8, 9):
            if max(abs(dx), abs(dy)) == 8:
                wx, wy = keep_x + dx, keep_y + dy
                wall_tiles.append((wx, wy))
                road.logic[ways.cell((wx, wy))] = ways.WALL
    # Mark outside walkable (link=1) and inside keep isolated (link=2) so road.way() returns None
    for y in range(170, 230):
        for x in range(250, 310):
            c = ways.cell((x, y))
            if max(abs(x - keep_x), abs(y - keep_y)) < 8:
                road.link[c] = 2
            elif max(abs(x - keep_x), abs(y - keep_y)) > 8:
                road.link[c] = 1
            else:
                road.link[c] = 0
    # Also mark our own staging position (255, 200) as link=1
    road.link[ways.cell((255, 200))] = 1

    assault_ids = list(range(101, 121))
    council = Council()
    council._campaign_state.target = 2
    council._campaign_state.mode = "assault"
    council._campaign_state.phase = "march"
    council._campaign_state.unit_ids = set(assault_ids)
    council._campaign_state.started_count = 20
    council._campaign_state.peak_count = 20
    council.campaign_out = set(assault_ids)
    council._campaign_target = 2
    council.pictures = 30

    # Zero enemy_fortifications (no gatehouse, no tower!), only plain closed wall ring + outer house
    s = _make_council_state(
        own_assault=[(nr, facts.SWORDSMAN, (255, 200)) for nr in assault_ids],
        enemy_keep=(keep_x, keep_y),
        extra={
            "road": road,
            "enemy_fortifications": {2: []},
            "enemy_walls": {2: [{"number": 9001, "type": 73, "x": 272, "y": 200}]},
            "enemy_wall_tiles": {2: wall_tiles},
            "enemy_houses": {2: [{"number": 8001, "type": 1, "x": 265, "y": 200}]},
        },
    )
    orders = council._campaign(s, assault_ids, [])
    assert council._campaign_state.phase == "breach"
    assert council._campaign_state.needs_siege_breach is True

    req = council.siege_breach_request(s)
    assert req is not None
    assert req["target"] == 2
    assert req["wall_only"] is True
    assert req["needed"] is True

    # Heavy melee MUST NOT spam `move` onto the walled-off keep `(280, 200)`!
    for _uids, ord_d in orders:
        assert not (
            ord_d.get("verb") == "move" and tuple(ord_d.get("target") or ()) == (keep_x, keep_y)
        ), f"Stalled melee spammed move onto walled-off keep: {ord_d}"


def test_p1_target_aware_emplacement_distinct_enemies_and_live_rules(
    vanilla_rules, ascension_rules
):
    """Enemy 3 and Enemy 4 MUST select distinct valid in-range firing tiles under BOTH
    Vanilla (Catapult 75 / Treb 85) and Ascension (Catapult 57 / Treb 68) live rules."""
    home = (100, 200)
    enemy_keeps = {3: (240, 290), 4: (260, 110)}
    enemy_forts = {
        3: [{"number": 301, "type": facts.TOWER_SQUARE_TYPE, "x": 234, "y": 286}],
        4: [{"number": 401, "type": facts.TOWER_ROUND_TYPE, "x": 254, "y": 116}],
    }
    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        for eng_type in (facts.CATAPULT, facts.TREBUCHET):
            eff_reach, raw_reach = emplacement.engine_reach_for_rules(eng_type, rules=rules)
            c3 = emplacement.select_emplacement(
                eng_type,
                home,
                target_slot=3,
                enemy_keeps=enemy_keeps,
                enemy_fortifications=enemy_forts,
                rules=rules,
            )
            c4 = emplacement.select_emplacement(
                eng_type,
                home,
                target_slot=4,
                enemy_keeps=enemy_keeps,
                enemy_fortifications=enemy_forts,
                rules=rules,
            )
            assert c3 is not None and c4 is not None, (label, eng_type)
            assert c3.target_slot == 3 and c4.target_slot == 4
            assert c3.place != c4.place, "Enemy 3 and Enemy 4 collided on same emplacement!"
            assert c3.raw_reach == pytest.approx(raw_reach)
            assert math.hypot(c3.place[0] - 234, c3.place[1] - 286) <= raw_reach
            assert math.hypot(c4.place[0] - 254, c4.place[1] - 116) <= raw_reach
            assert c3.in_range_targets and c4.in_range_targets

    # Verify live Ascension range enforcement: tile at dist=65 from tower (234, 286)
    # is IN-RANGE for Vanilla Catapult (75) but OUT-OF-RANGE for Ascension Catapult (57)!
    cand_65 = [(234 - 65, 286)]
    van_65 = emplacement.select_emplacement(
        facts.CATAPULT,
        home,
        target_slot=3,
        enemy_keeps=enemy_keeps,
        enemy_fortifications=enemy_forts,
        places=cand_65,
        rules=vanilla_rules,
    )
    asc_65 = emplacement.select_emplacement(
        facts.CATAPULT,
        home,
        target_slot=3,
        enemy_keeps=enemy_keeps,
        enemy_fortifications=enemy_forts,
        places=cand_65,
        rules=ascension_rules,
    )
    assert van_65 is not None and van_65.used_fallback is False
    assert asc_65 is not None and asc_65.used_fallback is True
    assert asc_65.raw_reach == pytest.approx(57.0)
    assert van_65.raw_reach == pytest.approx(75.0)


def test_p1_live_rules_siege_force_shield_screen_and_stage2_entrypoints(
    vanilla_rules, ascension_rules
):
    """Verify 100% live-rules siege force planning, shield screen, and Stage 2 live entrypoints
    across Vanilla 1.41 and Ascension 1.2.0 costs, stone/wood/iron gates, ranges & half-ammo."""
    # Exact cost divergence check
    van_costs = siege.siege_costs_for_rules(vanilla_rules)
    asc_costs = siege.siege_costs_for_rules(ascension_rules)
    assert van_costs[facts.TREBUCHET] == (0, 0, 0, 0, 150)
    assert asc_costs[facts.TREBUCHET] == (0, 15, 0, 0, 250)
    assert van_costs[facts.CATAPULT] == (0, 0, 0, 0, 150)
    assert asc_costs[facts.CATAPULT] == (0, 10, 0, 0, 150)
    assert van_costs[facts.PORTABLE_SHIELD] == (0, 0, 0, 0, 5)
    assert asc_costs[facts.PORTABLE_SHIELD] == (3, 0, 0, 0, 0)
    assert van_costs[facts.BATTERING_RAM] == (0, 0, 0, 0, 150)
    assert asc_costs[facts.BATTERING_RAM] == (20, 0, 1, 0, 0)

    # Plan siege force on Vanilla vs Ascension with identical resources
    plan_van = siege.plan_siege_force(
        target_towers=3,
        target_walls=12,
        target_ranged=16,
        gold=800,
        stone=60,
        engineers_available=12,
        has_gatehouse=True,
        rules=vanilla_rules,
        wood=40,
        iron=5,
        target_slot=3,
    )
    plan_asc = siege.plan_siege_force(
        target_towers=3,
        target_walls=12,
        target_ranged=16,
        gold=800,
        stone=60,
        engineers_available=12,
        has_gatehouse=True,
        rules=ascension_rules,
        wood=40,
        iron=5,
        target_slot=3,
    )
    assert plan_van.catapult_range == pytest.approx(75.0)
    assert plan_van.trebuchet_range == pytest.approx(85.0)
    assert plan_van.boulders_per_reload == 20
    assert plan_van.stone_build_cost == 0

    assert plan_asc.catapult_range == pytest.approx(57.0)
    assert plan_asc.trebuchet_range == pytest.approx(68.0)
    assert plan_asc.boulders_per_reload == 10
    assert plan_asc.stone_build_cost > 0
    assert plan_asc.wood_cost > 0
    assert plan_asc.target_slot == 3

    # Ascension stone gate: with 0 stone, Ascension CANNOT build stone-costed catapult/treb!
    plan_asc_no_stone = siege.plan_siege_force(
        target_towers=2,
        target_walls=8,
        target_ranged=8,
        gold=1000,
        stone=0,
        engineers_available=10,
        has_gatehouse=True,
        rules=ascension_rules,
        wood=30,
        iron=2,
        target_slot=3,
    )
    assert plan_asc_no_stone.catapults == 0
    assert plan_asc_no_stone.trebuchets == 0
    assert plan_asc_no_stone.battering_rams >= 1 or plan_asc_no_stone.portable_shields >= 1

    # Stage 2 runtime entrypoints: plan_live_siege_production & plan_live_shield_orders
    picture = {
        "home": (100, 200),
        "keeps": {1: (100, 200), 3: (240, 290), 4: (260, 110)},
        "enemies": [3, 4],
        "campaign_target": 3,
        "gold": 900,
        "stone": 80,
        "wood": 50,
        "iron": 10,
        "engineers": 10,
        "enemy_fortifications": {
            3: [{"number": 301, "type": facts.TOWER_SQUARE_TYPE, "x": 234, "y": 286}],
            4: [{"number": 401, "type": facts.TOWER_ROUND_TYPE, "x": 254, "y": 116}],
        },
        "enemy_walls": {3: 10, 4: 10},
        "defence_kinds": {3: {facts.ARCHER: 12}, 4: {facts.ARCHER: 10}},
        "positions": {501: (185, 250), 601: (183, 250)},
        "kinds": {501: facts.PORTABLE_SHIELD, 601: facts.CATAPULT},
        "own_mobile_siege": [601],
        "hostile": {901: (234, 286)},
        "hostile_kinds": {901: facts.ARCHER},
    }
    for rules in (vanilla_rules, ascension_rules):
        live_3 = siege.plan_live_siege_production(picture, rules=rules, target_slot=3)
        live_4 = siege.plan_live_siege_production(picture, rules=rules, target_slot=4)
        assert live_3.target_slot == 3 and live_4.target_slot == 4
        assert live_3.emplacement_choice is not None and live_4.emplacement_choice is not None
        assert live_3.emplacement_choice.place != live_4.emplacement_choice.place
        shield_orders = siege.plan_live_shield_orders(picture, rules=rules)
        assert len(shield_orders) == 1
        assert shield_orders[0].shield_id == 501
        assert shield_orders[0].threat_tile == (234, 286)


# =============================================================================
# 3. Astra P1 #6 — Combat Hotspots (Secondary-Front O(N^2) & Cover Budget/Cache)
# =============================================================================


def test_p1_secondary_front_800x800_exact_parity_and_under_15ms():
    """Secondary-front 800x800 worker x guard scan MUST match O(N^2) brute-force 100%
    identically AND run in < 15 ms (down from ~218-287 ms)."""

    def make_800(seed: int) -> dict:
        rng = random.Random(seed)
        keeps = {1: (100, 200), 2: (280, 200), 3: (200, 280), 4: (200, 120)}
        enemy_workers = {
            10000 + i: {
                "owner": 3 if (i % 2 == 0) else 4,
                "pos": (60 + rng.randint(0, 280), 60 + rng.randint(0, 280)),
            }
            for i in range(800)
        }
        hostile = {
            20000 + i: (120 + rng.randint(0, 200), 120 + rng.randint(0, 200)) for i in range(800)
        }
        hostile_kinds = {20000 + i: facts.ARCHER for i in range(800)}
        return {
            "me": 1,
            "tick": 1000,
            "home": keeps[1],
            "keeps": keeps,
            "enemies": [2, 3, 4],
            "enemy_workers": enemy_workers,
            "hostile": hostile,
            "hostile_kinds": hostile_kinds,
            "defence": {2: 40, 3: 10, 4: 10},
            "positions": {i: (110 + (i % 5), 200 + (i // 5)) for i in range(1, 21)},
            "kinds": {i: facts.HORSE_ARCHER for i in range(1, 21)},
            "army": {"melee": [], "ranged": list(range(1, 21))},
            "threats": {},
            "lord_tiles": {2: keeps[2], 3: keeps[3], 4: keeps[4]},
            "enemy_lords": {2: 992, 3: 993, 4: 994},
            "commit_attack": True,
            "campaign_enabled": True,
            "squad_fronts": 2,
            "my_lord_hp": 1.0,
            "own_lord_hp_ratio": 1.0,
        }

    def brute_unprotected(s: dict, slot: int):
        home = s["home"]
        e_lord = s["lord_tiles"].get(slot) or s["keeps"][slot]
        guards = [
            pt
            for hnr, pt in s["hostile"].items()
            if s["hostile_kinds"].get(hnr) not in _WORKER_KINDS
        ]
        cands = []
        for w_nr, info in s["enemy_workers"].items():
            if info["owner"] != slot:
                continue
            wp = info["pos"]
            if distance(wp, e_lord) <= 10:
                continue
            if any(distance(wp, gp) <= 10 for gp in guards):
                continue
            cands.append((distance(wp, home), int(w_nr), wp))
        cands.sort()
        return cands

    timings_ms: list[float] = []
    for seed in (101, 202, 303):
        s = make_800(seed)
        bf = {e: brute_unprotected(s, e) for e in (3, 4)}
        bf_target = min(
            (3, 4),
            key=lambda e: (
                0 if bf[e] else 1,
                s["defence"][e],
                distance(s["home"], s["keeps"][e]),
                e,
            ),
        )
        assert bf[bf_target], "test fixture expects unprotected workers"
        bf_worker = bf[bf_target][0][1]

        council = Council()
        council._campaign_target = 2
        council.pictures = 10
        t0 = time.perf_counter()
        orders = council._secondary_front(s, [], list(range(1, 21)), [], set())
        timings_ms.append((time.perf_counter() - t0) * 1000.0)
        assert council._secondary_front_target == bf_target
        assert orders and orders[0][1]["target"] == bf_worker

    assert statistics.median(timings_ms) < 15.0, f"800x800 too slow: {timings_ms}"


def test_p1_cover_refresh_budget_convergence_and_per_seat_cache_isolation():
    """Cover scene MUST (Opus B1 + Astra observer-isolation note):
    1. Respect `NEW_VIEWS` exact-sweep budget on cold 192-archer refresh while NEVER dropping
       deferred shooters: all 192 stay in `sc1.shooters` with conservative open-range danger,
       only 8 exact raycasts run on look 1, and all 192 converge smoothly across 24 looks.
    2. Enforce strict per-seat observer isolation: seat A warming shared `lines.views` MUST NOT
       change seat B's per-look promotion count, exact/deferred split, or danger digest!
    3. Keep per-seat views pinned across alternating 220+220 (> KEPT=400) seats with ZERO
       eviction thrashing and ZERO cross-seat shooter visibility leakage.
    4. Match dense bitmask ground truth on `_AimWho` / `_WhoSnapshot` (`Plain` isolation)."""
    road = ways.Ways()
    road.height[:] = bytearray([8]) * ways.CELLS
    road.logic[:] = array.array("I", [0x8000]) * ways.CELLS
    road.link[:] = bytearray([1]) * ways.CELLS

    # 1. Cold 192 fresh archers: look 1 sweeps at most NEW_VIEWS (8), keeps ALL 192 shooters!
    hostile = {i + 1: (160 + (i % 16) * 3, 160 + (i // 16) * 3) for i in range(192)}
    kinds = {i + 1: facts.ARCHER for i in range(192)}
    around = [(200, 200)]

    lines = cover.Lines(road)
    sc1 = cover.Scene(lines, hostile, kinds, (), around, place=1)
    assert len(sc1.shooters) == 192
    assert len(lines.views) == cover.NEW_VIEWS
    assert len(sc1.aim._deferred) == 192 - cover.NEW_VIEWS

    # Verify deterministic closest-first prioritization for the 8 exact views
    expected_top8 = sorted(
        hostile, key=lambda nr: (ways.apart(hostile[nr], around[0]), -cover.TAKES[facts.ARCHER], nr)
    )[: cover.NEW_VIEWS]
    assert list(sc1.aim.last.keys()) == expected_top8
    assert [nr for nr, _, _ in sc1.shooters[: cover.NEW_VIEWS]] == expected_top8

    # Deferred shooters MUST contribute conservative danger to harm/shot/covered/safe/Plain!
    # Pick a tile strictly inside the farthest deferred archer's range (archer 1 at (160, 160)):
    # (125, 160) is 35 tiles from (160, 160) but > 54 tiles from the closest 8 archers near (205, 193)!
    far_deferred_tile = (125, 160)
    assert sc1.shot(far_deferred_tile) is True
    assert sc1.covered(far_deferred_tile) is False
    assert sc1.safe(far_deferred_tile) is False
    assert sc1.aim._takes_tenths[ways.cell(far_deferred_tile)] > 0
    plain1 = cover.Plain(sc1, cover.volley.RATES)
    assert plain1.falls[ways.cell(far_deferred_tile)] > 0.0
    assert plain1.safe[ways.cell(far_deferred_tile)] == 0

    # Converge smoothly to all 192 exact views across 23 more looks (8 * 24 = 192)
    for _ in range(23):
        sc_k = cover.Scene(lines, hostile, kinds, (), around, place=1)
    assert len(sc_k.shooters) == 192
    assert len(lines.views) == 192
    assert len(sc_k.aim._deferred) == 0

    # 2. Alternating 220 + 220 distinct shooters (> KEPT=400) with per-seat isolation
    lines_alt = cover.Lines(road)
    h_a = {i + 1: (130 + (i % 22) * 2, 180 + (i // 22) * 2) for i in range(220)}
    k_a = {i + 1: facts.ARCHER for i in range(220)}
    h_b = {i + 1001: (220 + (i % 22) * 2, 180 + (i // 22) * 2) for i in range(220)}
    k_b = {i + 1001: facts.ARCHER for i in range(220)}
    for _ in range(14):
        sa = cover.Scene(lines_alt, h_a, k_a, (), [(152, 190)], place=1, new_views=16)
        sb = cover.Scene(lines_alt, h_b, k_b, (), [(242, 190)], place=2, new_views=16)
    assert len(sa.shooters) == 220 and len(sa.aim._deferred) == 0
    assert len(sb.shooters) == 220 and len(sb.aim._deferred) == 0
    assert len(lines_alt.views) == 440

    # Strict observer isolation: seat 1 never sees seat 2's shooters & vice versa!
    t_a, t_b = (151, 190), (241, 190)
    assert sa.shot(t_a) is True and sa.shot(t_b) is False
    assert sb.shot(t_b) is True and sb.shot(t_a) is False

    # 3. Lazy _AimWho / _WhoSnapshot parity & Plain mutation isolation
    c_a = ways.cell(t_a)
    plain_a = cover.Plain(sa, cover.volley.RATES)
    mask_before = sa.who[c_a]
    assert mask_before != 0
    assert plain_a.who[c_a] == mask_before
    assert sa.hits(mask_before) == pytest.approx(sa.aim._takes_tenths[c_a] / 10.0)
    # Mutating Scene.who[cell] must NOT leak into already-created Plain snapshot
    sa.who[c_a] = 0
    assert plain_a.who[c_a] == mask_before
    assert sa.shot(t_a) is False


def test_astra_cover_observer_isolation_on_overlapping_geometry():
    """Astra observer-isolation note (`cover.py:982`):
    Seat A warming shared `lines.views` on overlapping geometry MUST NOT change Seat B's
    per-look promotion count, exact/deferred shooter split, or conservative danger arrays."""
    road_obs = ways.Ways()
    road_obs.height[:] = bytearray([8]) * ways.CELLS
    road_obs.logic[:] = array.array("I", [0x8000]) * ways.CELLS
    road_obs.link[:] = bytearray([1]) * ways.CELLS
    # Tall obstacle at x=145..150, y=150..170 blocking archer (160,160) -> (125,160)
    for oy in range(150, 171):
        for ox in range(145, 151):
            c_obs = ways.cell((ox, oy))
            road_obs.logic[c_obs] = ways.BUILT
            road_obs.height[c_obs] = 80
            road_obs.link[c_obs] = 0

    hostile = {i + 1: (160 + (i % 16) * 3, 160 + (i // 16) * 3) for i in range(192)}
    kinds = {i + 1: facts.ARCHER for i in range(192)}
    around = [(200, 200)]
    far_deferred_tile = (125, 160)

    # Reference cold Seat B alone
    lines_ref = cover.Lines(road_obs)
    sb_cold = cover.Scene(lines_ref, hostile, kinds, (), around, place="seat_b")

    # Shared Lines where Seat A warms ALL 192 views first, then Seat B runs Look 1!
    lines_shared = cover.Lines(road_obs)
    for _ in range(24):
        cover.Scene(lines_shared, hostile, kinds, (), around, place="seat_a")
    assert len(lines_shared.views) == 192
    sb_after_a = cover.Scene(lines_shared, hostile, kinds, (), around, place="seat_b")

    # Seat B's exact/deferred split and danger arrays MUST be 100% IDENTICAL to cold Seat B!
    assert len(sb_after_a.aim.last) == len(sb_cold.aim.last) == cover.NEW_VIEWS
    assert len(sb_after_a.aim._deferred) == len(sb_cold.aim._deferred) == 192 - cover.NEW_VIEWS
    assert sb_after_a.aim._takes_tenths == sb_cold.aim._takes_tenths
    assert sb_after_a.shooters == sb_cold.shooters
    assert sb_after_a.shot(far_deferred_tile) == sb_cold.shot(far_deferred_tile) is True


def test_astra_7_cover_terrain_change_two_observer_isolation_zero_diffs(monkeypatch):
    """Astra #7 regression (`cover.py:1459` terrain-change observer contamination):
    16 archers at `(160+i, 160)` for `i in range(16)`; Observer A centered at `(160, 160)` and
    Observer B centered at `(175, 160)` sharing `Lines`. Warm both for 2 looks, add height-80
    obstacle at `x=150, y=150..170` + `laid()`. Refreshing A before B vs refreshing B alone
    MUST produce 0 differing tiles across the entire 400x400 map in BOTH native and Python modes!"""
    hostile = {i + 1: (160 + i, 160) for i in range(16)}
    kinds = dict.fromkeys(hostile, facts.ARCHER)
    around_a = [(160, 160)]
    around_b = [(175, 160)]
    probe_cell = ways.cell((130, 160))

    def _new_open_road():
        r = ways.Ways()
        r.height[:] = bytearray([8]) * ways.CELLS
        r.logic[:] = array.array("I", [0x8000]) * ways.CELLS
        r.link[:] = bytearray([1]) * ways.CELLS
        return r

    def _add_obstacle(road, lines):
        changed = []
        for oy in range(150, 171):
            c = ways.cell((150, oy))
            road.logic[c] = ways.BUILT
            road.height[c] = 80
            road.link[c] = 0
            changed.append(c)
        lines.laid(changed)

    def _run_repro():
        # Path 1: Observer B alone
        road_alone = _new_open_road()
        lines_alone = cover.Lines(road_alone)
        for _ in range(2):
            sb_warm = cover.Scene(lines_alone, hostile, kinds, (), around_b, place="obs_b")
        assert len(sb_warm.aim._deferred) == 0 and len(sb_warm.aim.last) == 16
        _add_obstacle(road_alone, lines_alone)
        sb_alone_1 = cover.Scene(lines_alone, hostile, kinds, (), around_b, place="obs_b")
        plain_alone_1 = cover.Plain(sb_alone_1, cover.volley.RATES)
        alone_tenths_1 = array.array("i", sb_alone_1.aim._takes_tenths)
        alone_shots_1 = array.array("i", sb_alone_1.aim._shot_count)
        alone_falls_1 = array.array("d", plain_alone_1.falls)
        alone_safe_1 = bytearray(plain_alone_1.safe)
        sb_alone_2 = cover.Scene(lines_alone, hostile, kinds, (), around_b, place="obs_b")
        alone_tenths_2 = array.array("i", sb_alone_2.aim._takes_tenths)

        # Path 2: Observer A & Observer B sharing `Lines`; A refreshes before B after `laid()`
        road_shared = _new_open_road()
        lines_shared = cover.Lines(road_shared)
        for _ in range(2):
            sa_warm = cover.Scene(lines_shared, hostile, kinds, (), around_a, place="obs_a")
            sb_warm_s = cover.Scene(lines_shared, hostile, kinds, (), around_b, place="obs_b")
        assert len(sa_warm.aim._deferred) == 0 and len(sb_warm_s.aim._deferred) == 0
        _add_obstacle(road_shared, lines_shared)
        # Refresh A BEFORE B (1 look each)
        cover.Scene(lines_shared, hostile, kinds, (), around_a, place="obs_a")
        sb_after_a_1 = cover.Scene(lines_shared, hostile, kinds, (), around_b, place="obs_b")
        plain_after_a_1 = cover.Plain(sb_after_a_1, cover.volley.RATES)
        after_tenths_1 = array.array("i", sb_after_a_1.aim._takes_tenths)
        after_shots_1 = array.array("i", sb_after_a_1.aim._shot_count)
        after_falls_1 = array.array("d", plain_after_a_1.falls)
        after_safe_1 = bytearray(plain_after_a_1.safe)
        sb_after_a_2 = cover.Scene(lines_shared, hostile, kinds, (), around_b, place="obs_b")
        after_tenths_2 = array.array("i", sb_after_a_2.aim._takes_tenths)

        # Exact probe check at (130, 160): 8 unrefreshed archers * 21 tenths = 168 on Look 1, 0 on Look 2
        assert alone_tenths_1[probe_cell] == 168
        assert after_tenths_1[probe_cell] == 168
        assert alone_tenths_2[probe_cell] == 0
        assert after_tenths_2[probe_cell] == 0

        # Zero differing tiles across the ENTIRE 400x400 map (all 163,216 cells!)
        assert sum(a != b for a, b in zip(alone_tenths_1, after_tenths_1, strict=True)) == 0
        assert sum(a != b for a, b in zip(alone_shots_1, after_shots_1, strict=True)) == 0
        assert sum(a != b for a, b in zip(alone_falls_1, after_falls_1, strict=True)) == 0
        assert sum(a != b for a, b in zip(alone_safe_1, after_safe_1, strict=True)) == 0
        assert sum(a != b for a, b in zip(alone_tenths_2, after_tenths_2, strict=True)) == 0
        return after_tenths_1, after_falls_1, after_tenths_2

    # Active mode (native when SAMURAI_REQUIRE_NATIVE=1 / available, else Python)
    active_res = _run_repro()

    # Always also verify pure-Python mode & cross-mode equivalence
    with monkeypatch.context() as mp:
        mp.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        py_res = _run_repro()

    assert active_res == py_res


# =============================================================================
# 4. Opus #2, #3, #5 — Balance-Agnostic value_by_way, Prior Keying & 0k/2k/3k/10k
# =============================================================================


def test_eco_value_by_way_monotonic_and_balance_aware(vanilla_rules, ascension_rules):
    """`value_by_way` & `marginal_chain_value` MUST decrease monotonically with distance across
    Vanilla & Ascension chains and reflect real live-rules shifts (e.g. Dairy vs Apple)."""
    direct_chains = [
        schema.RT_WOOD,
        schema.RT_PITCH,
        schema.RT_APPLE,
        schema.RT_CHEESE,
        schema.RT_BREAD,
        schema.RT_ALE,
        schema.RT_BOW,
        schema.RT_MACE,
    ]
    pipelined_chains = [schema.RT_STONE, schema.RT_IRON]
    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        for ware in direct_chains:
            v_near = economy.value_by_way(ware, 8, rules=rules)
            v_mid = economy.value_by_way(ware, 22, rules=rules)
            v_far = economy.value_by_way(ware, 40, rules=rules)
            assert v_near > v_mid > v_far > 0.0, (label, ware, v_near, v_mid, v_far)
            v_very_far = economy.value_by_way(ware, 65, rules=rules)
            assert 0.0 <= v_very_far < v_far, (label, ware, v_far, v_very_far)

            mc_net = economy.marginal_chain_value(ware, 20, rules=rules, include_build_cost=True)
            assert mc_net["gross_gold_per_worker_month"] >= mc_net["net_gold_per_worker_month"]
            assert mc_net["build_cost_gold"] > 0.0

        # 2-worker pipelined chains (quarry+ox, iron miner+carrier) stay flat while the
        # extraction worker is the bottleneck, then decrease strictly once haul walk dominates!
        for ware in pipelined_chains:
            v_8 = economy.value_by_way(ware, 8, rules=rules)
            v_28 = economy.value_by_way(ware, 28, rules=rules)
            v_65 = economy.value_by_way(ware, 65, rules=rules)
            v_110 = economy.value_by_way(ware, 110, rules=rules)
            v_160 = economy.value_by_way(ware, 160, rules=rules)
            assert v_8 >= v_28 >= v_65 > v_110 > v_160 > 0.0, (
                label,
                ware,
                v_8,
                v_28,
                v_65,
                v_110,
                v_160,
            )

    # Vanilla vs Ascension balance sensitivity:
    # Vanilla: Apple > Dairy (cheese); Ascension: Dairy beats Apple (cheaper/stronger dairy!).
    assert economy.value_by_way(schema.RT_APPLE, 20, rules=vanilla_rules) > economy.value_by_way(
        schema.RT_CHEESE, 20, rules=vanilla_rules
    )
    assert economy.value_by_way(schema.RT_CHEESE, 20, rules=ascension_rules) > economy.value_by_way(
        schema.RT_APPLE, 20, rules=ascension_rules
    )

    # Fear modifier sensitivity: negative fear (-5) boosts production over neutral (0) & +5!
    v_good_fear = economy.value_by_way(schema.RT_WOOD, 20, rules=vanilla_rules, fear_level=-5)
    v_zero_fear = economy.value_by_way(schema.RT_WOOD, 20, rules=vanilla_rules, fear_level=0)
    v_bad_fear = economy.value_by_way(schema.RT_WOOD, 20, rules=vanilla_rules, fear_level=5)
    assert v_good_fear > v_zero_fear > v_bad_fear > 0.0


def test_eco_canonical_prior_key_unifies_vanilla_and_isolates_ascension(
    vanilla_rules, ascension_rules
):
    """`hillclimb-vanilla:8376320`, `steam:8376320`, and `vanilla:8383664` MUST ALL resolve
    the canonical Vanilla prior, while Ascension stays strictly isolated from Vanilla!"""
    k_hc = economy.canonical_prior_key(vanilla_rules, instance_name="hillclimb-vanilla:8376320")
    k_st = economy.canonical_prior_key(vanilla_rules, instance_name="steam", exe_bytes=8376320)
    k_va = economy.canonical_prior_key(vanilla_rules, instance_name="vanilla:8383664")
    assert k_hc == k_st == k_va
    assert k_hc.startswith("vanilla:")

    # Ascension on the EXACT same 8,376,320-byte Steam exe MUST NOT share Vanilla key!
    k_asc_steam = economy.canonical_prior_key(
        ascension_rules, instance_name="steam", exe_bytes=8376320
    )
    k_asc_hc = economy.canonical_prior_key(
        ascension_rules, instance_name="hillclimb-ascension:8376320"
    )
    assert k_asc_steam == k_asc_hc
    assert k_asc_steam.startswith("ascension:")
    assert k_asc_steam != k_hc

    # Resolve real `ai/catalog/worths.json` entries
    worths_data = json.loads(WORTHS_PATH.read_text(encoding="utf-8"))
    w_hc = economy.resolve_prior_entry(
        worths_data, vanilla_rules, instance_name="hillclimb-vanilla:8376320"
    )
    w_st = economy.resolve_prior_entry(
        worths_data, vanilla_rules, instance_name="steam", exe_bytes=8376320
    )
    w_va = economy.resolve_prior_entry(worths_data, vanilla_rules, instance_name="vanilla:8383664")
    assert w_hc == w_st == w_va
    assert len(w_hc) >= 2
    assert w_hc[schema.RT_WOOD] > 0.0
    assert w_hc[schema.RT_APPLE] > 0.0

    # Ascension must NOT inherit Vanilla's `worths.json` entry!
    w_asc = economy.resolve_prior_entry(
        worths_data, ascension_rules, instance_name="steam", exe_bytes=8376320
    )
    assert w_asc == {}


def test_growth_opening_plan_0k_2k_3k_10k_scaling_both_balances(vanilla_rules, ascension_rules):
    """`opening_plan` & `plan_opening` scale cleanly across 0k/2k/3k/10k on BOTH Vanilla 1.41
    and Ascension 1.2.0; 10k deploys substantially more capital than 3k (never ~8,800g idle!)."""
    assert growth.plan_opening is growth.opening_plan

    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        p0 = growth.opening_plan(rules, start_gold=0, start_goods={"wood": 60, "stone": 50})
        p2 = growth.opening_plan(rules, start_gold=2000, start_goods={"wood": 100, "stone": 50})
        p3 = growth.opening_plan(rules, start_gold=3000, start_goods={"wood": 100, "stone": 50})
        p10 = growth.opening_plan(rules, start_gold=10000, start_goods={"wood": 150, "stone": 100})

        # Monotonic capital deployment: 0k < 2k < 3k << 10k
        assert p0["gold_deployed"] <= 100, label
        assert p2["gold_deployed"] < p3["gold_deployed"] < p10["gold_deployed"], label
        # 10k deploys substantial infrastructure (>= 2.5x 3k and >= 2,500g deployed,
        # while preserving a >= 40% liquid recruitment/defense war chest)
        assert p10["gold_deployed"] >= 2500, (label, p10["gold_deployed"])
        assert p10["gold_deployed"] >= 2.5 * p3["gold_deployed"], (
            label,
            p10["gold_deployed"],
            p3["gold_deployed"],
        )
        assert p10["gold_deployed"] <= 6000, (label, p10["gold_deployed"])
        assert p10["housing"] > p3["housing"] >= p2["housing"], label
        assert p10["workshops_planned"] > p3["workshops_planned"] >= p2["workshops_planned"], label
        assert p10["barracks_planned"] >= 1, label
        assert p10["counts"].get(growth.POST, 0) >= 1, label
        assert p10["counts"].get(growth.ENGINEERS_GUILD, 0) >= 1, label


# =============================================================================
# 5. Fairness Cleanup (`situation.py`) & Mind Telemetry Clarity (`decision.py`)
# =============================================================================


def test_fairness_seat_has_fair_presence_ignores_foreign_pop_housing_and_hidden_traps():
    """Under `fair_human_strict`, foreign `population`/`housing` and invisible traps (67/68)
    MUST NEVER count as seat presence; only fair observables do."""
    # Foreign population & housing alone -> MUST return False!
    assert (
        situation.seat_has_fair_presence(
            2,
            {"population": 45, "housing": 64},
            keeps={1: (100, 200)},
            visible_unit_slots=(),
            buildings_by_owner={},
            is_ally=False,
            fairness_profile="fair_human_strict",
        )
        is False
    )

    # Hidden enemy traps ONLY (Killing Pit 67 & Pitch Ditch 68) -> MUST return False!
    assert (
        situation.seat_has_fair_presence(
            2,
            {"population": 20, "housing": 32},
            keeps={1: (100, 200)},
            visible_unit_slots=(),
            buildings_by_owner={2: {facts.KILLING_PIT: 5, facts.PITCH_DITCH: 8}},
            is_ally=False,
            fairness_profile="fair_human_strict",
        )
        is False
    )

    # Fair observable signals -> MUST return True!
    assert (
        situation.seat_has_fair_presence(
            2, {}, keeps={1: (100, 200), 2: (280, 200)}, fairness_profile="fair_human_strict"
        )
        is True
    )
    assert (
        situation.seat_has_fair_presence(
            2,
            {},
            keeps={1: (100, 200)},
            visible_unit_slots=(2,),
            fairness_profile="fair_human_strict",
        )
        is True
    )
    assert (
        situation.seat_has_fair_presence(
            2,
            {},
            keeps={1: (100, 200)},
            buildings_by_owner={2: {facts.HOVEL_TYPE: 2}},
            fairness_profile="fair_human_strict",
        )
        is True
    )


def test_mind_hand_consumed_vs_telemetry_partition_and_fear_tax_contracts():
    """`HAND_CONSUMED_FIELDS` and `TELEMETRY_ONLY_FIELDS` MUST be strictly disjoint and cover
    100% of emitted `ScoredIntent.params` keys; `hand_directives()` exposes crisp `fear_target`
    and `tax_mode` (`raise_tax_harvest`) contracts."""
    for dom in set(HAND_CONSUMED_FIELDS) | set(TELEMETRY_ONLY_FIELDS):
        hc = frozenset(HAND_CONSUMED_FIELDS.get(dom, ()))
        to = frozenset(TELEMETRY_ONLY_FIELDS.get(dom, ()))
        assert not (hc & to), f"Overlap in domain {dom}: {hc & to}"

    assert "raise_tax_harvest" in TAX_MODE_CONTRACTS
    assert "cut_tax_boost_pop" in TAX_MODE_CONTRACTS
    assert "hold_tax_steady" in TAX_MODE_CONTRACTS
    assert FEAR_TARGET_RANGE == (-5, 5)

    pack = load_pack(PERSONALITIES / "sovereign" / "ai.json")
    engine = MindEngine(pack)

    # High popularity (85.0 = 8500 hundredths vs pop_buffer=54 -> raise_tax_harvest) + active assault!
    sv_high_pop = _make_seat_view(
        own_units=[(facts.SWORDSMAN, 278, 200, 25000, 106)] * 30,
        enemy_units=[(facts.ARCHER, 282, 200, 10000, 0)] * 10,
        popularity=8500,
    )
    bundle = engine.evaluate(
        sv_high_pop,
        context=DecisionContext(campaign_active=True, assault_units_count=30),
    )

    for dom, intent in (
        ("portfolio", bundle.portfolio_intent),
        ("economy", bundle.economy_intent),
        ("military", bundle.military_intent),
        ("castle", bundle.castle_intent),
        ("team", bundle.team_intent),
    ):
        hc = frozenset(HAND_CONSUMED_FIELDS.get(dom, ()))
        to = frozenset(TELEMETRY_ONLY_FIELDS.get(dom, ()))
        unclassified = set(intent.params.keys()) - hc - to
        assert not unclassified, f"Unclassified params in {dom}: {sorted(unclassified)}"

    directives = bundle.hand_directives()
    assert directives["tax_mode"] == "raise_tax_harvest"
    assert directives["tax_harvest_allowed"] is True
    assert directives["tax_contract"] == TAX_MODE_CONTRACTS["raise_tax_harvest"]
    assert FEAR_TARGET_RANGE[0] <= directives["fear_target"] <= FEAR_TARGET_RANGE[1]
    assert directives["fear_target"] == pack.economy.fear_factor_combat_target
    assert directives["assault_active"] is True


# =============================================================================
# 6. Opus B2, B3, B4 Multi-Look Regression Suites (Vanilla 1.41 & Ascension 1.2.0)
# =============================================================================


@pytest.mark.parametrize(
    ("scenario", "n_threats", "n_defenders", "enemy_lord_frac", "expected_detach"),
    [
        ("13_vs_8_lord18", 13, 8, 0.18, 7),
        ("1_raider_vs_0_lord18", 1, 0, 0.18, 2),
        ("10_vs_8_assault", 10, 8, 0.60, 5),
    ],
)
def test_opus_b2_partial_recall_once_with_moving_units_both_balances(
    scenario,
    n_threats,
    n_defenders,
    enemy_lord_frac,
    expected_detach,
    vanilla_rules,
    ascension_rules,
):
    """Opus B2 multi-look regression (12 looks with moving units, Vanilla & Ascension):
    1. 13 vs 8 defenders, enemy Lord at 18% -> detaches 7 ONCE, remaining 41 stay committed!
    2. 1 raider vs 0 defenders, enemy Lord at 18% -> detaches 2 ONCE, remaining 46 stay committed!
    3. 10 vs 8 defenders -> detaches 5 ONCE, recalled 5 walk home without rejoining the front!
    And once the home threat ends, `recalled_home_units` clears cleanly."""
    pack = load_pack(PERSONALITIES / "sovereign" / "ai.json")
    home = (100, 200)
    enemy_keep = (280, 200)

    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        eng = MindEngine(pack)
        st_mind = eng.new_state(1)
        council = Council(rules=rules)
        assault_ids = list(range(101, 149))  # 48 assault swordsmen
        home_ids = list(range(201, 201 + n_defenders))
        all_melee = assault_ids + home_ids

        # Seed active 48-man assault at enemy keep
        council._campaign_state.target = 2
        council._campaign_state.mode = "assault"
        council._campaign_state.phase = "finish" if enemy_lord_frac <= 0.35 else "storm"
        council._campaign_state.unit_ids = set(assault_ids)
        council._campaign_state.launch_tick = 5000
        council._campaign_state.last_progress_tick = 5900
        council._campaign_state.best_dist = 4.0
        council.campaign_out = set(assault_ids)
        council._campaign_target = 2
        council.pictures = 10

        unit_pos: dict[int, tuple[int, int]] = {nr: (276, 200) for nr in assault_ids}
        for nr in home_ids:
            unit_pos[nr] = (102, 200)

        recalled_first: set[int] = set()
        expected_remaining = 48 - expected_detach

        for look_idx in range(12):
            tick = 6000 + look_idx * 40
            # Simulate recalled units steadily walking west toward home `(100, 200)` at 10 tiles/look
            # (keeps them outside HOME_RADIUS=40 across early/mid looks so transit tracking is tested!)
            for r_nr in recalled_first:
                rx, ry = unit_pos[r_nr]
                if rx > 104:
                    unit_pos[r_nr] = (max(104, rx - 10), ry)

            own_sv = [
                (facts.SWORDSMAN, unit_pos[nr][0], unit_pos[nr][1], 25000, 106) for nr in all_melee
            ]
            enemy_sv = [(facts.SWORDSMAN, 106, 200, 25000, 106)] * n_threats + [
                (facts.ARCHER, 282, 200, 10000, 0)
            ] * 10
            sv = _make_seat_view(
                own_units=own_sv,
                enemy_units=enemy_sv,
                home_pos=home,
                enemy_pos=enemy_keep,
                enemy_lord_hp_frac=enemy_lord_frac,
                own_lord_hp_frac=0.95,
                tick=tick,
            )
            ctx = DecisionContext(
                campaign_active=True,
                lord_finish_active=(enemy_lord_frac <= 0.35),
                enemy_lord_hp_ratio=enemy_lord_frac,
                assault_units_count=len(council._campaign_state.unit_ids),
            )
            bundle = eng.evaluate(sv, st_mind, context=ctx)
            mp = bundle.military_intent.params
            assert mp["home_collapse"] is False, (label, scenario, look_idx, mp)
            assert mp["recall_mode"] != "full", (label, scenario, look_idx, mp)
            if look_idx == 0:
                assert mp["recall_mode"] == "partial", (label, scenario, mp)
                assert mp["recall_units_needed"] == expected_detach, (label, scenario, mp)

            s = _make_council_state(
                home=home,
                enemy_keep=enemy_keep,
                own_assault=[(nr, facts.SWORDSMAN, unit_pos[nr]) for nr in assault_ids],
                own_home=[(nr, facts.SWORDSMAN, unit_pos[nr]) for nr in home_ids],
                hostiles=[(600 + i, facts.ARCHER, (282, 200)) for i in range(10)],
                threats_me=[(750 + i, facts.SWORDSMAN, (106, 200)) for i in range(n_threats)],
                enemy_lord_hp=int(facts.HEALTH[facts.LORD] * enemy_lord_frac),
                own_lord_hp=int(facts.HEALTH[facts.LORD] * 0.95),
                rules=rules,
                extra={
                    "tick": tick,
                    "blind": False,
                    "idle": [],
                    "mind_decision": bundle,
                    "commit_attack": bool(mp["commit_attack"]),
                    "recall_mode": str(mp["recall_mode"]),
                    "recall_units_needed": int(mp["recall_units_needed"]),
                    "lord_finish_active": bool(mp["lord_finish_active"]),
                    "home_collapse": bool(mp["home_collapse"]),
                },
            )
            orders = council.decide(s)
            if look_idx == 0:
                recalled_first = set(council._campaign_state.recalled_home_units)
                assert len(recalled_first) == expected_detach, (label, scenario, recalled_first)
                assert len(council._campaign_state.last_partial_recall_units) == expected_detach
            else:
                # NEVER detach additional units or pull recalled units back to the front!
                assert council._campaign_state.last_partial_recall_units == (), (
                    label,
                    scenario,
                    look_idx,
                    council._campaign_state.last_partial_recall_units,
                )
            assert council._campaign_state.target == 2, (label, scenario, look_idx)
            assert len(council._campaign_state.unit_ids) == expected_remaining, (
                label,
                scenario,
                look_idx,
                len(council._campaign_state.unit_ids),
            )
            assert recalled_first.isdisjoint(council._campaign_state.unit_ids), (
                f"Recalled units rejoined campaign front on look {look_idx} ({label}/{scenario})!"
            )
            # Recalled units must never be ordered to campaign_assault
            for ord_d in orders:
                if (ord_d.get("because") or {}).get("reason") == "campaign_assault":
                    assert recalled_first.isdisjoint(ord_d.get("units") or ()), (
                        label,
                        scenario,
                        look_idx,
                        ord_d,
                    )

        # Home threat clears -> `recalled_home_units` prunes cleanly!
        s_clear = _make_council_state(
            home=home,
            enemy_keep=enemy_keep,
            own_assault=[(nr, facts.SWORDSMAN, unit_pos[nr]) for nr in assault_ids],
            own_home=[(nr, facts.SWORDSMAN, unit_pos[nr]) for nr in home_ids],
            hostiles=[(600 + i, facts.ARCHER, (282, 200)) for i in range(10)],
            threats_me=[],
            enemy_lord_hp=int(facts.HEALTH[facts.LORD] * enemy_lord_frac),
            own_lord_hp=int(facts.HEALTH[facts.LORD] * 0.95),
            rules=rules,
            extra={
                "tick": 6520,
                "blind": False,
                "idle": [],
                "recall_mode": "none",
                "recall_units_needed": 0,
            },
        )
        council.decide(s_clear)
        assert not council._campaign_state.recalled_home_units, (label, scenario)


def test_opus_b3_lord_finish_lock_strictly_requires_wounded_enemy_lord_both_balances(
    vanilla_rules, ascension_rules
):
    """Opus B3 regression (Vanilla 1.41 & Ascension 1.2.0):
    - 24 men attack a FULL-HP (100%) enemy Lord with 8 defenders; on look 3, 80 defenders arrive
      (`lcb < 0.36`). Because enemy Lord HP is 100% (> 0.35), `effective_lcb_floor` MUST remain
      `SUSTAIN_LCB_FLOOR (0.36)` (NEVER 0.0!) and BOTH Mind & Council MUST release cleanly!
    - Contrast: identical 24 vs 80 when enemy Lord HP is 18% (<= 0.35) MUST stay locked!"""
    pack = load_pack(PERSONALITIES / "sovereign" / "ai.json")

    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        eng = MindEngine(pack)
        st_mind = eng.new_state(1)
        council = Council(rules=rules)
        assault_ids = list(range(101, 125))  # 24 swordsmen

        council._campaign_state.target = 2
        council._campaign_state.mode = "assault"
        council._campaign_state.phase = "finish"
        council._campaign_state.unit_ids = set(assault_ids)
        council._campaign_state.lord_finish_lock = 9902
        council._campaign_state.launch_tick = 5000
        council._campaign_state.last_progress_tick = 5900
        council.campaign_out = set(assault_ids)
        council._campaign_target = 2
        council.pictures = 5

        # Looks 1 & 2: 24 vs 8 defenders at 100% enemy Lord HP -> active sustain, NOT lord_finish!
        for lk in (1, 2):
            tick = 6000 + lk * 40
            sv_ok = _make_seat_view(
                own_units=[(facts.SWORDSMAN, 278, 200, 25000, 106)] * 24,
                enemy_units=[(facts.SWORDSMAN, 282, 200, 25000, 106)] * 8,
                enemy_lord_hp_frac=1.0,
                tick=tick,
            )
            b_ok = eng.evaluate(
                sv_ok,
                st_mind,
                context=DecisionContext(
                    campaign_active=True,
                    lord_finish_active=True,  # stale lock passed in -> MUST be rejected at 100% HP!
                    enemy_lord_hp_ratio=1.0,
                    assault_units_count=24,
                ),
            )
            mp_ok = b_ok.military_intent.params
            assert mp_ok["lord_finish_active"] is False, (label, lk, mp_ok)
            assert mp_ok["effective_lcb_floor"] == pytest.approx(SUSTAIN_LCB_FLOOR), label
            assert mp_ok["commit_attack"] is True, label

            s_ok = _make_council_state(
                own_assault=[(nr, facts.SWORDSMAN, (278, 200)) for nr in assault_ids],
                hostiles=[(500 + i, facts.SWORDSMAN, (282, 200)) for i in range(8)],
                enemy_lord_hp=facts.HEALTH[facts.LORD],
                rules=rules,
                extra={
                    "tick": tick,
                    "blind": False,
                    "idle": [],
                    "commit_attack": True,
                    "enemy_lord_hp_ratio": 1.0,
                },
            )
            assert council._is_lord_finish_locked(s_ok) is False, (label, lk)
            council.decide(s_ok)
            assert council._campaign_state.target == 2, (label, lk)

        # Look 3: 80 defenders arrive against our 24 men while enemy Lord is STILL at 100% HP!
        sv_80 = _make_seat_view(
            own_units=[(facts.SWORDSMAN, 278, 200, 25000, 106)] * 24,
            enemy_units=[(facts.SWORDSMAN, 282, 200, 25000, 106)] * 80,
            enemy_lord_hp_frac=1.0,
            tick=6120,
        )
        b_80 = eng.evaluate(
            sv_80,
            st_mind,
            context=DecisionContext(
                campaign_active=True,
                lord_finish_active=True,  # stale lock MUST NOT hold at 100% enemy Lord HP!
                enemy_lord_hp_ratio=1.0,
                assault_units_count=24,
            ),
        )
        mp_80 = b_80.military_intent.params
        assert mp_80["lcb_win_prob"] < SUSTAIN_LCB_FLOOR, (label, mp_80)
        assert mp_80["effective_lcb_floor"] == pytest.approx(SUSTAIN_LCB_FLOOR), label
        assert mp_80["lord_finish_active"] is False, label
        assert mp_80["commit_attack"] is False, label

        s_80 = _make_council_state(
            own_assault=[(nr, facts.SWORDSMAN, (278, 200)) for nr in assault_ids],
            hostiles=[(500 + i, facts.SWORDSMAN, (282, 200)) for i in range(80)],
            enemy_lord_hp=facts.HEALTH[facts.LORD],
            rules=rules,
            extra={
                "tick": 6120,
                "blind": False,
                "idle": [],
                "commit_attack": False,
                "military_action": b_80.military_intent.action,
                "enemy_lord_hp_ratio": 1.0,
            },
        )
        assert council._is_lord_finish_locked(s_80) is False, label
        council.decide(s_80)
        assert council._campaign_state.target is None, (
            f"Failed to abort doomed 24v80 at 100% HP ({label})"
        )
        assert not council._campaign_state.unit_ids, label
        assert council._campaign_state.lord_finish_lock is None, label

        # Contrast: identical 24 vs 80 when enemy Lord is critically wounded at 18% (<= 0.35) -> LOCKED!
        sv_18 = _make_seat_view(
            own_units=[(facts.SWORDSMAN, 278, 200, 25000, 106)] * 24,
            enemy_units=[(facts.SWORDSMAN, 282, 200, 25000, 106)] * 80,
            enemy_lord_hp_frac=0.18,
            tick=6160,
        )
        b_18 = MindEngine(pack).evaluate(
            sv_18,
            context=DecisionContext(
                campaign_active=True,
                lord_finish_active=True,
                enemy_lord_hp_ratio=0.18,
                assault_units_count=24,
            ),
        )
        mp_18 = b_18.military_intent.params
        assert mp_18["lord_finish_active"] is True, label
        assert mp_18["effective_lcb_floor"] == pytest.approx(0.0), label
        assert mp_18["commit_attack"] is True, label

        council_18 = Council(rules=rules)
        council_18._campaign_state.target = 2
        council_18._campaign_state.mode = "assault"
        council_18._campaign_state.phase = "finish"
        council_18._campaign_state.unit_ids = set(assault_ids)
        council_18._campaign_state.lord_finish_lock = 9902
        council_18.campaign_out = set(assault_ids)
        council_18._campaign_target = 2
        s_18 = _make_council_state(
            own_assault=[(nr, facts.SWORDSMAN, (278, 200)) for nr in assault_ids],
            hostiles=[(500 + i, facts.SWORDSMAN, (282, 200)) for i in range(80)],
            enemy_lord_hp=int(facts.HEALTH[facts.LORD] * 0.18),
            rules=rules,
            extra={
                "tick": 6160,
                "blind": False,
                "idle": [],
                "commit_attack": False,
                "campaign_enabled": False,
                "enemy_lord_hp_ratio": 0.18,
            },
        )
        assert council_18._is_lord_finish_locked(s_18) is True, label
        council_18.decide(s_18)
        assert council_18._campaign_state.target == 2, label
        assert len(council_18._campaign_state.unit_ids) == 24, label


@pytest.mark.parametrize("ring_radius", [8, 15])
@pytest.mark.parametrize("with_siege", [True, False])
def test_opus_b4_wall_only_castle_closed_loop_3000_ticks_no_stall_both_balances(
    ring_radius, with_siege, vanilla_rules, ascension_rules
):
    """Opus B4 closed-loop 3,200-tick simulation on BOTH Vanilla 1.41 and Ascension 1.2.0,
    for BOTH ring radius 8 and ring radius 15, WITH and WITHOUT pre-stationed catapult/trebuchet/ram:
    - Live terrain walls (`nr: None`) generate explicit wall-breach `attack_ground` orders for
      catapults, trebuchets, and rams every look (NEVER idle or wasting shots on houses!).
    - ZERO `campaign_stalled` aborts across 3,200+ ticks!
    - With ring radius 15, melee NEVER targets interior houses inside the wall ring (dist 10..13),
      targeting only truly exterior houses outside the ring (or holding safely for siege)!"""
    from ai.brain import raid as raid_mod

    keep_x, keep_y = 280, 200
    wall_tiles: list[tuple[int, int]] = []
    road = ways.Ways()
    road.height[:] = bytearray([8]) * ways.CELLS
    road.logic[:] = array.array("I", [0x8000]) * ways.CELLS
    for dx in range(-ring_radius, ring_radius + 1):
        for dy in range(-ring_radius, ring_radius + 1):
            if max(abs(dx), abs(dy)) == ring_radius:
                wx, wy = keep_x + dx, keep_y + dy
                wall_tiles.append((wx, wy))
                road.logic[ways.cell((wx, wy))] = ways.WALL
    for y in range(160, 241):
        for x in range(210, 320):
            c = ways.cell((x, y))
            cheb = max(abs(x - keep_x), abs(y - keep_y))
            if cheb < ring_radius:
                road.link[c] = 2
            elif cheb > ring_radius:
                road.link[c] = 1
            else:
                road.link[c] = 0

    wall_set = set(wall_tiles)
    terrain_wall_rows = [
        {"nr": None, "type": 73, "x": wx, "y": wy, "hp": 1} for wx, wy in wall_tiles
    ]

    # Place an INTERIOR house (inside radius-15 wall at dist=10 > old hardcoded 8!)
    # AND test that melee NEVER razes it!
    inside_house = raid_mod.House(8101, 2, 1, (keep_x - 10, keep_y), False, 1000)
    houses_map = {8101: inside_house} if ring_radius == 15 else {}

    for label, rules in _rules_pair(vanilla_rules, ascension_rules):
        council = Council(rules=rules)
        assault_ids = list(range(101, 121))
        council._campaign_state.target = 2
        council._campaign_state.mode = "assault"
        council._campaign_state.phase = "march"
        council._campaign_state.unit_ids = set(assault_ids)
        council._campaign_state.launch_tick = 1000
        council._campaign_state.last_progress_tick = 1000
        council.campaign_out = set(assault_ids)
        council._campaign_target = 2

        melee_x = keep_x - ring_radius - 12  # safely outside the closed wall
        siege_pos = {
            301: (keep_x - ring_radius - 40, keep_y),  # Catapult in live range (<= 51 Asc / 67 Van)
            302: (
                keep_x - ring_radius - 50,
                keep_y + 4,
            ),  # Trebuchet in live range (<= 67 Asc / 84 Van)
            303: (keep_x - ring_radius - 18, keep_y - 4),  # Battering Ram outside wall
        }
        siege_kinds = {301: facts.CATAPULT, 302: facts.TREBUCHET, 303: facts.BATTERING_RAM}

        wall_breach_looks = 0
        for step in range(82):  # 82 * 40 = 3,280 ticks (> 3,000 ticks, past old 2,520 stall!)
            tick = 1000 + step * 40
            extra = {
                "tick": tick,
                "blind": False,
                "idle": [],
                "gold": 800,
                "road": road,
                "houses": houses_map,
                "enemy_fortifications": {2: []},
                "enemy_walls": {2: terrain_wall_rows},
                "enemy_wall_tiles": {2: wall_tiles},
            }
            if with_siege:
                extra["own_mobile_siege"] = [301, 302, 303]
                extra["mobile_siege_kinds"] = dict(siege_kinds)
            s = _make_council_state(
                own_assault=[(nr, facts.SWORDSMAN, (melee_x, keep_y)) for nr in assault_ids],
                enemy_keep=(keep_x, keep_y),
                rules=rules,
                extra=extra,
            )
            if with_siege:
                s["positions"].update(siege_pos)
                s["kinds"].update(siege_kinds)

            camp_orders = council._campaign(s, assault_ids, [])
            assert council._campaign_state.target == 2, (
                f"Campaign aborted at tick {tick} ({label}/r={ring_radius}/siege={with_siege}): "
                f"reason={council._campaign_state.last_recall_reason}"
            )
            assert council._campaign_state.last_recall_reason != "campaign_stalled"
            assert council._campaign_state.needs_siege_breach is True
            assert council._campaign_state.phase == "breach"

            # Check melee NEVER targets the interior house inside radius-15 wall!
            for u_list, ord_d in camp_orders:
                if any(u in assault_ids for u in u_list):
                    assert not (ord_d.get("verb") == "raze" and ord_d.get("building") == 8101), (
                        f"Melee targeted interior house inside radius-15 wall! {ord_d}"
                    )
                    assert not (
                        ord_d.get("verb") == "move"
                        and tuple(ord_d.get("to") or ()) == (keep_x, keep_y)
                    ), f"Melee spammed move onto walled keep: {ord_d}"

            if with_siege:
                # Every siege engine (Catapult 301, Trebuchet 302, Ram 303) MUST get wall-breach
                # `attack_ground` orders pointing to a real wall tile every look (NEVER idle or razing houses)!
                breaching_units: set[int] = set()
                for u_list, ord_d in camp_orders:
                    if ord_d.get("verb") == "attack_ground":
                        assert tuple(ord_d.get("to") or ()) in wall_set, ord_d
                        breaching_units.update(u_list)
                    elif any(u in (301, 302, 303) for u in u_list):
                        assert ord_d.get("building") != 8101, (
                            f"Siege wasted shot on house instead of blocking wall: {ord_d}"
                        )
                assert breaching_units == {301, 302, 303}, (
                    f"Missing wall-breach orders at tick {tick} ({label}/r={ring_radius}): "
                    f"got {breaching_units}, orders={camp_orders}"
                )
                wall_breach_looks += 1

        if with_siege:
            assert wall_breach_looks == 82
