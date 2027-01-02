"""Wave 11B Comprehensive Acceptance Tests:
1. Astra P0 #1 — Council-owned multi-front allocation (`ai/brain/army.py`):
   canonical `because["place"]`, disjoint persistent `secondary_front_units`,
   `explicit_target_units`, strict offensive authorization gating.
2. Opus #2 & #3 — Balance-aware combat-power launch gate + ranged assault standoff
   (`ai/brain/army.py`): Knights on towers vs Slaves, monotonic `risk_quantile` scaling,
   active balance standoff `max(16, active_range - 6)` (never 12 tiles!).
3. Astra P1 #10 — Stationary Trebuchet vs mobile Catapult separation & OpenSHC crew/ammo
   (`ai/brain/army.py`, `ai/brain/siege.py`): Ascension Trebuchet at 60 tiles fires (`range=68`),
   zero move orders to Trebuchets, `ENGINE_CREW_REQUIRED` exact match, `siege_half_ammo` = 10.
4. Astra P2 + P0 #5 Foundation — `ResourceLedger` transactions, bounded history (`<= 512`),
   `record_tribute`, and pure pack-field-driven priority ordering (`ai/brain/ledger.py`).
5. Opus E, Opus Team & Castle Phase — Turtle belief calibration (`ai/mind/beliefs.py`),
   2v2 closest-enemy `joint_target` + `joint_strike_bias` gating + `"HARASS_AND_BREACH"`
   castle progress (`ai/mind/decision.py`).
6. Opus Authoring #4 & #5 — Honest dead-knob detection (`relocate_stockpile`, `lookahead_depth`)
   and all 5 untouched built-in scaffolds passing `--strict` validation (`ai/mind/author.py`).
"""

from __future__ import annotations

import copy
import dataclasses
import json
import math
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest

from ai import corpus, facts
from ai.brain import army, ledger, siege
from ai.mind import author, beliefs, decision, profile
from ai.observe.seat_view import build_seat_view
from tools import creator


def _ascension_rules():
    base = corpus.VANILLA
    unit_range = {
        **dict(base.unit_range),
        facts.ARCHER: 40,
        facts.CROSSBOWMAN: 40,
        facts.ARAB_ARCHER: 40,
        facts.HORSE_ARCHER: 40,
        facts.CATAPULT: 57,
        facts.TREBUCHET: 68,
    }
    unit_gold_cost = {
        **dict(base.unit_gold_cost),
        facts.ARCHER: 10,
        facts.CROSSBOWMAN: 30,
        facts.ARAB_ARCHER: 60,
        facts.HORSE_ARCHER: 75,
        facts.KNIGHT: 160,
        facts.SLAVE: 12,
    }
    unit_health = {
        **dict(base.unit_health),
        facts.KNIGHT: 35000,
        facts.SLAVE: 6000,
        facts.CATAPULT: 20000,
        facts.TREBUCHET: 60000,
    }
    return dataclasses.replace(
        base,
        name="synthetic_ascension_w11",
        unit_range=MappingProxyType(unit_range),
        unit_gold_cost=MappingProxyType(unit_gold_cost),
        unit_health=MappingProxyType(unit_health),
        siege_half_ammo=True,
    )


def _make_council_picture(
    *,
    tick: int = 4000,
    me: int = 1,
    home: tuple[int, int] = (60, 190),
    enemies: tuple[int, ...] = (3, 4),
    keeps: dict[int, tuple[int, int]] | None = None,
    melee_ids: list[int] | None = None,
    ranged_ids: list[int] | None = None,
    melee_kind: int = facts.ARAB_SWORDSMAN,
    ranged_kind: int = facts.HORSE_ARCHER,
    melee_pos: tuple[int, int] = (68, 190),
    ranged_pos: tuple[int, int] = (68, 195),
    garrisoned: tuple[int, ...] = (),
    defence: dict[int, int] | None = None,
    defence_kinds: dict[int, dict[int, int]] | None = None,
    enemy_fortifications: dict[int, list[dict[str, Any]]] | None = None,
    enemy_workers: dict[int, dict[str, Any]] | None = None,
    hostile: dict[int, tuple[int, int]] | None = None,
    hostile_kinds: dict[int, int] | None = None,
    own_mobile_siege: list[int] | None = None,
    mobile_siege_kinds: dict[int, int] | None = None,
    siege_positions: dict[int, tuple[int, int]] | None = None,
    rules=None,
    **extra,
) -> dict[str, Any]:
    if keeps is None:
        keeps = {me: home, 3: (220, 190), 4: (60, 340)}
        for e in enemies:
            keeps.setdefault(e, (220, 340))
    m_ids = list(melee_ids) if melee_ids is not None else list(range(100, 120))
    r_ids = list(ranged_ids) if ranged_ids is not None else list(range(200, 224))
    positions: dict[int, tuple[int, int]] = {
        **{nr: melee_pos for nr in m_ids},
        **{nr: ranged_pos for nr in r_ids},
        **(siege_positions or {}),
    }
    kinds: dict[int, int] = {
        **dict.fromkeys(m_ids, melee_kind),
        **dict.fromkeys(r_ids, ranged_kind),
        **(mobile_siege_kinds or {}),
    }
    all_ids = m_ids + r_ids + list(own_mobile_siege or ())
    pic: dict[str, Any] = {
        "me": me,
        "tick": tick,
        "blind": False,
        "home": home,
        "keeps": dict(keeps),
        "enemies": list(enemies),
        "allies": [],
        "teams": {me: 1, **{e: 0 for e in enemies}},
        "army": {"melee": m_ids, "ranged": r_ids, "raiders": []},
        "positions": positions,
        "kinds": kinds,
        "home_kinds": {melee_kind: 4, ranged_kind: 8},
        "defence": dict(defence) if defence is not None else {e: 6 for e in enemies},
        "defence_kinds": dict(defence_kinds or {}),
        "field": {},
        "field_kinds": {},
        "threats": {},
        "approaching": {},
        "approaching_kinds": {},
        "bands": [],
        "hostile": dict(hostile or {}),
        "hostile_kinds": dict(hostile_kinds or {}),
        "enemy_lords": {e: 900 + e for e in enemies},
        "lord_tiles": {e: keeps[e] for e in enemies},
        "lords_health": {e: army.FIGHT["health"][army.LORD] for e in enemies},
        "enemy_fortifications": dict(enemy_fortifications or {}),
        "enemy_workers": dict(enemy_workers or {}),
        "own_mobile_siege": list(own_mobile_siege or ()),
        "mobile_siege_kinds": dict(mobile_siege_kinds or {}),
        "garrisoned_units": list(garrisoned),
        "fights": {},
        "idle": all_ids,
        "at_ease": all_ids,
        "goes": {},
        "out_of_reach": {},
        "houses": {},
        "his_assassins": {},
        "lord_guard": None,
        "campaign_enabled": True,
        "rules": rules,
    }
    pic.update(extra)
    return pic


# ===========================================================================
# 1. Astra P0 #1 — Council-Owned Multi-Front Allocation
# ===========================================================================


def test_council_multifront_canonical_place_disjoint_persistence_and_gating():
    """Council owns secondary front before dedup: canonical `because['place']`, disjoint units,
    persistent `secondary_front_units` & `explicit_target_units`, zero attacks when unauthorized."""
    c = army.Council()
    garrisoned = (200, 201, 202, 203)
    s1 = _make_council_picture(
        tick=4000,
        enemies=(3, 4),
        keeps={1: (60, 190), 3: (180, 190), 4: (60, 360)},
        melee_ids=list(range(100, 118)),
        ranged_ids=list(range(200, 224)),
        garrisoned=garrisoned,
        defence={3: 4, 4: 8},
        enemy_workers={
            801: {"owner": 4, "type": facts.PEASANT, "pos": (80, 330)},
        },
        squad_fronts=2,
        commit_attack=True,
    )
    orders1 = c.decide(s1)

    # Every offensive order emitted by Council ALWAYS includes canonical because["place"]!
    offensive = [o for o in orders1 if o["mode"] == "strike"]
    assert offensive
    for o in offensive:
        assert "place" in o["because"], f"Order missing canonical because['place']: {o}"
        assert o["because"]["place"] in (3, 4)

    # Primary and secondary fronts are both active and strictly disjoint from each other & garrison!
    assert c._campaign_target == 3
    assert c.secondary_front_target == 4
    sec_units = c.secondary_front_units
    prim_units = set(c.campaign_out)
    assert len(sec_units) >= 4
    assert sec_units.isdisjoint(prim_units)
    assert sec_units.isdisjoint(set(garrisoned))
    assert prim_units.isdisjoint(set(garrisoned))
    assert c.multi_front_assignments == {3: sorted(prim_units), 4: sorted(sec_units)}

    sec_orders = [o for o in offensive if o["because"].get("front") == "secondary"]
    prim_orders = [o for o in offensive if o["because"].get("front") == "primary"]
    assert sec_orders and prim_orders
    assert all(o["because"]["place"] == 4 for o in sec_orders)
    assert all(o["because"]["role"] == "worker_hunt" for o in sec_orders)
    assert all(o["because"]["place"] == 3 for o in prim_orders)

    # Ownership & explicit_target_units persist across deduplicated second observation!
    assert sec_units.issubset(c.explicit_target_units)
    s2 = dict(s1, tick=4040)
    orders2 = c.decide(s2)
    assert c.secondary_front_units == sec_units
    assert c.secondary_front_target == 4
    assert sec_units.issubset(c.explicit_target_units)
    # No unit on secondary front was silently reclaimed by guard_home or primary campaign!
    assert c.secondary_front_units.isdisjoint(c.campaign_out)
    guard_ids = {nr for o in orders2 if o["mode"] == "guard" for nr in o["units"]}
    assert sec_units.isdisjoint(guard_ids)

    # Emergency recall / home_crisis aborts secondary front immediately and emits ZERO secondary orders!
    s_crisis = dict(s1, tick=4080, mind_emergency_defense=True)
    orders_crisis = c.decide(s_crisis)
    assert c.secondary_front_units == frozenset()
    assert c.secondary_front_target is None
    assert not [o for o in orders_crisis if o["because"].get("front") == "secondary"]


@pytest.mark.parametrize(
    "gate_overrides",
    [
        {"commit_attack": False},
        {"commit_attack": False, "military_action": "hold_and_prepare:ranged_dps"},
        {"commit_attack": False, "military_action": "build_defence_chest"},
        {"commit_attack": True, "military_action": "defend_home"},
        {"commit_attack": True, "home_crisis": True},
        {"commit_attack": True, "campaign_enabled": False},
        {
            "commit_attack": True,
            "campaign_assault_enabled": False,
            "campaign_harass_enabled": False,
        },
        {"commit_attack": True, "squad_fronts": 1},
    ],
)
def test_council_multifront_emits_zero_secondary_attacks_when_unauthorized(gate_overrides):
    """`squad_fronts >= 2` is strictly capacity: unauthorized states emit ZERO secondary attacks."""
    c = army.Council()
    params = {"squad_fronts": 2, **gate_overrides}
    s = _make_council_picture(
        tick=4000,
        enemies=(3, 4),
        defence={3: 4, 4: 8},
        enemy_workers={801: {"owner": 4, "type": facts.PEASANT, "pos": (80, 310)}},
        **params,
    )
    orders = c.decide(s)
    assert c.secondary_front_units == frozenset()
    assert c.secondary_front_target is None
    assert not [o for o in orders if o["because"].get("front") == "secondary"]


# ===========================================================================
# 2. Opus #2 & #3 — Combat-Power Launch Gate & Active Ranged Standoff
# ===========================================================================


def test_combat_power_required_strength_knights_on_towers_vs_slaves_and_risk_monotonic():
    """10 Knights on towers require strictly MORE assault strength than 10 Slaves;
    `risk_quantile` shifts required strength monotonically; fallback works without fight/rules."""
    asc = _ascension_rules()
    c_asc = army.Council(rules=asc)
    c_van = army.Council()

    towers = [
        {"nr": 701, "type": facts.TOWER_SQUARE_TYPE, "x": 215, "y": 190, "hp": 2000},
        {"nr": 702, "type": facts.TOWER_ROUND_TYPE, "x": 225, "y": 190, "hp": 2000},
    ]

    for council, rules_obj in ((c_van, None), (c_asc, asc)):
        s_knights_towers = _make_council_picture(
            enemies=(3,),
            defence={3: 10},
            defence_kinds={3: {facts.KNIGHT: 10}},
            enemy_fortifications={3: towers},
            rules=rules_obj,
        )
        s_knights_open = _make_council_picture(
            enemies=(3,),
            defence={3: 10},
            defence_kinds={3: {facts.KNIGHT: 10}},
            enemy_fortifications={3: []},
            rules=rules_obj,
        )
        s_slaves_open = _make_council_picture(
            enemies=(3,),
            defence={3: 10},
            defence_kinds={3: {facts.SLAVE: 10}},
            enemy_fortifications={3: []},
            rules=rules_obj,
        )

        req_kt = council.required_assault_strength(s_knights_towers, 3)
        req_ko = council.required_assault_strength(s_knights_open, 3)
        req_so = council.required_assault_strength(s_slaves_open, 3)

        assert req_kt > req_ko > req_so * 1.8, (req_kt, req_ko, req_so)

        # Risk quantile monotonicity: conservative (0.2) > balanced (0.5) > aggressive (0.8)
        req_cons = council.required_assault_strength(dict(s_knights_towers, risk_quantile=0.2), 3)
        req_bal = council.required_assault_strength(dict(s_knights_towers, risk_quantile=0.5), 3)
        req_aggr = council.required_assault_strength(dict(s_knights_towers, risk_quantile=0.8), 3)
        assert req_cons > req_bal > req_aggr

        # Also works when reading risk_quantile directly from a MindEngine DecisionBundle!
        md_cons = SimpleNamespace(
            audit_trace=(
                SimpleNamespace(gate_name="military.risk_quantile", inputs={"risk_quantile": 0.90}),
            )
        )
        md_aggr = SimpleNamespace(
            audit_trace=(
                SimpleNamespace(gate_name="military.risk_quantile", inputs={"risk_quantile": 0.25}),
            )
        )
        req_md_cons = council.required_assault_strength(
            dict(s_knights_towers, mind_decision=md_cons), 3
        )
        req_md_aggr = council.required_assault_strength(
            dict(s_knights_towers, mind_decision=md_aggr), 3
        )
        assert req_md_cons > req_md_aggr

    # End-to-end launch gate: 20 Spearmen (weak melee) refuse 10 Knights on Towers, launch vs 10 Slaves!
    s_weak_vs_kt = _make_council_picture(
        enemies=(3,),
        melee_ids=list(range(100, 126)),
        ranged_ids=[],
        melee_kind=facts.SPEARMAN,
        defence={3: 10},
        defence_kinds={3: {facts.KNIGHT: 10}},
        enemy_fortifications={3: towers},
        campaign_harass_enabled=False,
    )
    c_gate1 = army.Council()
    c_gate1.decide(s_weak_vs_kt)
    assert c_gate1._campaign_target is None

    s_weak_vs_slaves = dict(
        s_weak_vs_kt,
        defence_kinds={3: {facts.SLAVE: 10}},
        enemy_fortifications={3: []},
    )
    c_gate2 = army.Council()
    c_gate2.decide(s_weak_vs_slaves)
    assert c_gate2._campaign_target == 3


def test_ranged_assault_holds_active_balance_standoff_never_12_tiles():
    """Ranged assault approaching an enemy keep with no priority target in range uses
    `max(16, active_range - 6)` (~48 Vanilla / ~34 Ascension), NEVER hardcoded 12 tiles."""
    asc = _ascension_rules()

    for rules_obj, expected_standoff in ((None, 48), (asc, 34)):
        c = army.Council(rules=rules_obj)
        s = _make_council_picture(
            enemies=(3,),
            keeps={1: (50, 200), 3: (260, 200)},
            melee_ids=[],
            ranged_ids=list(range(200, 228)),
            ranged_kind=facts.ARAB_ARCHER,
            ranged_pos=(60, 200),
            defence={3: 4},
            defence_kinds={3: {facts.SLAVE: 4}},
            hostile={},
            hostile_kinds={},
            rules=rules_obj,
        )
        # Mark enemy lord unreachable so ranged must move to approach standoff!
        c.out_of_reach[903] = (260, 200)
        orders = c.decide(s)
        moves = [
            o
            for o in orders
            if o["because"]["reason"] == "campaign_assault" and o["verb"] == "move"
        ]
        assert moves, f"Expected ranged standoff move under rules={rules_obj}"
        dest = moves[0]["to"]
        dist_keep = math.hypot(dest[0] - 260, dest[1] - 200)
        assert dist_keep >= 16.0
        assert abs(dist_keep - expected_standoff) <= 1.5, (
            f"Expected standoff ~{expected_standoff}, got {dist_keep:.1f} (dest={dest})"
        )


# ===========================================================================
# 3. Astra P1 #10 — Stationary Trebuchet vs Mobile Catapult & Crew/Ammo
# ===========================================================================


def test_ascension_stationary_trebuchet_fires_at_60_tiles_and_never_moves():
    """Under Ascension (Catapult=57, Trebuchet=68):
    - Stationary Trebuchet at 60 tiles FIRES (`raze`), ZERO move orders!
    - Mobile Catapult at 60 tiles rolls closer (`move`)!
    - Stationary Trebuchet out of range (80 tiles) emits ZERO move orders (holds cleanly)!"""
    asc = _ascension_rules()
    enemy_tower = {"nr": 601, "type": facts.TOWER_ROUND_TYPE, "x": 220, "y": 190, "hp": 2000}

    s_60 = _make_council_picture(
        enemies=(3,),
        keeps={1: (60, 190), 3: (220, 190)},
        defence={3: 6},
        enemy_fortifications={3: [enemy_tower]},
        own_mobile_siege=[501, 502],
        mobile_siege_kinds={501: facts.CATAPULT, 502: facts.TREBUCHET},
        siege_positions={
            501: (160, 190),  # Catapult: 60 tiles > Ascension Catapult cap (57) -> MUST move!
            502: (160, 190),  # Trebuchet: 60 tiles <= Ascension Trebuchet cap (68) -> MUST fire!
        },
        rules=asc,
    )
    c = army.Council(rules=asc)
    orders = c.decide(s_60)

    treb_orders = [o for o in orders if 502 in o["units"]]
    cat_orders = [o for o in orders if 501 in o["units"]]
    assert treb_orders and treb_orders[0]["verb"] == "raze"
    assert treb_orders[0]["building"] == 601
    assert treb_orders[0]["because"]["place"] == 3
    assert not any(o["verb"] == "move" for o in treb_orders)
    assert cat_orders and cat_orders[0]["verb"] == "move"

    # Out-of-range Trebuchet at 80 tiles under Ascension (range=68) MUST receive ZERO move orders!
    s_80 = _make_council_picture(
        enemies=(3,),
        keeps={1: (60, 190), 3: (220, 190)},
        defence={3: 6},
        enemy_fortifications={3: [enemy_tower]},
        own_mobile_siege=[502],
        mobile_siege_kinds={502: facts.TREBUCHET},
        siege_positions={502: (140, 190)},  # 80 tiles > 68!
        rules=asc,
    )
    c_far = army.Council(rules=asc)
    for tk in (4000, 4040, 4080, 4120):
        o_far = c_far.decide(dict(s_80, tick=tk))
        treb_far = [o for o in o_far if 502 in o["units"]]
        assert not any(o["verb"] == "move" for o in treb_far), treb_far
        assert 502 not in c_far._siege_watchdog


def test_siege_openshc_crew_requirements_and_half_ammo_default():
    """`ENGINE_CREW_REQUIRED` matches OpenSHC `getRemainingRequiredEngineers.cpp:15-50`,
    and `siege_half_ammo=True` defaults unobserved ammo & reloads to 10 stones."""
    assert siege.ENGINE_CREW_REQUIRED[facts.CATAPULT] == 2
    assert siege.ENGINE_CREW_REQUIRED[facts.TREBUCHET] == 3
    assert siege.ENGINE_CREW_REQUIRED[facts.SIEGE_TOWER] == 4
    assert siege.ENGINE_CREW_REQUIRED[facts.BATTERING_RAM] == 4
    assert siege.ENGINE_CREW_REQUIRED[facts.PORTABLE_SHIELD] == 1
    assert siege.ENGINE_CREW_REQUIRED[facts.FIRE_BALLISTA] == 2
    assert siege.ENGINE_CREW_REQUIRED[facts.BALLISTA] == 2
    assert siege.ENGINE_CREW_REQUIRED[facts.MANGONEL] == 2

    asc = _ascension_rules()
    assert asc.siege_half_ammo is True
    assert corpus.VANILLA.siege_half_ammo is False

    # Unobserved stone_ammo defaults to 10 under Ascension (`siege_half_ammo=True`) vs 20 Vanilla!
    tr_asc = siege.SiegeAmmoTracker(rules=asc)
    tr_asc.sync([{"nr": 501, "type": facts.CATAPULT}], tick=1000)
    assert tr_asc.ammo[501] == 10

    tr_van = siege.SiegeAmmoTracker(rules=corpus.VANILLA)
    tr_van.sync([{"nr": 501, "type": facts.CATAPULT}], tick=1000)
    assert tr_van.ammo[501] == 20

    # Low ammo reload plans +10 boulders under Ascension and +20 under Vanilla
    tr_asc.record_shot(501, shots=8)
    assert tr_asc.ammo[501] == 2
    reloads_asc = tr_asc.plan_reloads(stone_stock=10)
    assert len(reloads_asc) == 1 and reloads_asc[0].boulders_added == 10
    assert tr_asc.confirm_reload(501) == 12

    orders_van = siege.plan_siege_reloads(
        [{"nr": 501, "type": facts.CATAPULT, "stone_ammo": 0}],
        stone_stock=10,
        rules=corpus.VANILLA,
    )
    orders_asc = siege.plan_siege_reloads(
        [{"nr": 501, "type": facts.CATAPULT, "stone_ammo": 0}],
        stone_stock=10,
        rules=asc,
    )
    assert orders_van[0].boulders_added == 20
    assert orders_asc[0].boulders_added == 10


# ===========================================================================
# 4. Astra P2 + P0 #5 — `ResourceLedger` Transactions, Bounded History & Pack Fields
# ===========================================================================


def test_resource_ledger_transactions_defense_chest_stone_release_partial_commit_tribute_and_bounds():
    """Verify every transactional guarantee on `ResourceLedger`:
    - 80g + 2 lord guards + empty catapult refuses non-emergency overspend
    - Simultaneous barracks / wall / reload claims on 10 stone cannot double-spend
    - `release()` restores budget cleanly on refusal
    - Partial `commit()` refunds unused delta immediately
    - `record_tribute()` updates spent gold & ledger projections
    - Finalized history stays bounded <= 512 across multi-hour load
    - Priority order is driven purely from pack fields (zero pack.id hardcoding)."""
    # 1. 80g + 2 lord guards (160g floor / claim) + empty catapult refuses non-emergency overspend!
    book = ledger.ResourceLedger(
        gold=80,
        stone=0,
        wood=50,
        peasants=4,
        tick=100,
        defense_chest_floor=160,
    )
    book.reserve(purpose="lord_guard", gold=160, shared_claim_id="defense_coverage")
    # Non-emergency catapult stone purchase / economy / offense spend MUST be refused!
    assert book.reserve("siege_reload", gold=70, label="buy_stone_for_empty_catapult") is None
    assert book.reserve("economy", gold=40, label="fletcher") is None
    assert book.reserve("offense", gold=60, label="assassins") is None
    # Documented survival emergency exception CAN dip below defense_chest_floor (up to 80g physical)
    em_tok = book.reserve(
        "defense",
        gold=80,
        allow_below_defense_chest=True,
        label="emergency_lord_guard_recruit",
    )
    assert isinstance(em_tok, ledger.ReservationToken)
    # Physical gold is now 0 -> even a second emergency claim cannot double-spend!
    assert book.reserve("defense", gold=1, allow_below_defense_chest=True) is None
    assert book.release(em_tok) is True
    assert book.release(em_tok) is False  # idempotent!

    # 2. Simultaneous barracks / wall / reload claims on 10 stone cannot double-spend!
    book.begin_look(140, gold=500, stone=10, wood=100, peasants=10, defense_chest_floor=0)
    t_reload = book.reserve("siege_reload", stone=10, label="catapult_reload")
    assert t_reload is not None
    assert book.available("stone") == 0.0
    assert book.reserve("barracks", stone=10, label="build_barracks") is None
    assert book.reserve("fortification", stone=5, label="wall_segment") is None

    # 3. `release()` restores full stone budget immediately on refusal!
    assert book.release(t_reload) is True
    assert book.available("stone") == 10.0
    t_barracks = book.reserve("barracks", stone=10, label="build_barracks")
    assert t_barracks is not None
    assert book.available("stone") == 0.0

    # 4. Partial `commit()` refunds unused delta immediately!
    t_batch = book.reserve("offense", gold=400, wood=40, label="recruit_5_swords")
    assert t_batch is not None
    assert book.available("gold") == 100.0
    assert book.available("wood") == 60.0
    # Only 3 of 5 accepted -> 240g, 15 wood spent; 160g and 25 wood refunded immediately!
    assert book.commit(t_batch, actual_gold=240, actual_wood=15) is True
    assert book.commit(t_batch, actual_gold=240, actual_wood=15) is False  # idempotent!
    assert book.release(t_batch) is False  # cannot release committed token!
    assert book.available("gold") == pytest.approx(260.0)
    assert book.available("wood") == pytest.approx(85.0)
    assert book.unsettled("gold") == pytest.approx(240.0)

    # 5. `record_tribute(gold)` tracks sent tribute as spent gold!
    book.record_tribute(120)
    assert book.tribute_spent_gold == pytest.approx(120.0)
    assert book.look_tribute_gold == pytest.approx(120.0)
    assert book.unsettled("gold") == pytest.approx(360.0)
    assert book.available("gold") == pytest.approx(140.0)
    snap = book.snapshot()
    assert snap.tribute_spent_gold == pytest.approx(120.0)

    # 6. Bounded finalized history (`<= MAX_FINALIZED_HISTORY == 512`) under multi-hour load!
    assert ledger.MAX_FINALIZED_HISTORY == 512
    book.begin_look(200, gold=1_000_000, stone=10_000, wood=10_000, peasants=100)
    for i in range(1200):
        tok = book.reserve("economy", gold=1, label=f"op_{i}")
        assert tok is not None
        if i % 2 == 0:
            book.commit(tok, actual_gold=1, balance_already_deducted=True)
        else:
            book.release(tok)
    assert book.finalized_history_size <= ledger.MAX_FINALIZED_HISTORY
    assert len(book._finalized_commands) <= ledger.MAX_FINALIZED_HISTORY
    assert len(book._reservations) <= ledger.MAX_FINALIZED_HISTORY + 16

    # 7. Priority ordering driven purely from pack field profiles (NOT hardcoded pack IDs)!
    packs = profile.load_all_personalities()
    for pid, p in packs.items():
        renamed_dict = copy.deepcopy(p.to_dict())
        renamed_dict["id"] = f"custom_renamed_{pid}"
        renamed_pack = profile.validate_pack(renamed_dict)
        assert ledger.priority_order_for_pack(p) == ledger.priority_order_for_pack(renamed_pack)
    sf_order = ledger.priority_order_for_pack(packs["siege_fortress"])
    eco_order = ledger.priority_order_for_pack(packs["eco_boomer"])
    ass_order = ledger.priority_order_for_pack(packs["assassin_raider"])
    assert sf_order.index("fortification") < sf_order.index("economy")
    assert eco_order.index("economy") < eco_order.index("offense")
    assert ass_order.index("offense") < ass_order.index("fortification")


# ===========================================================================
# 5. Opus E — Turtle Belief Calibration Across Ticks 0..5,000
# ===========================================================================


def _build_garrison_seat_view(
    tick: int,
    *,
    enemy_defenders: int = 15,
    enemy_buildings: dict[int, int] | None = None,
    own_gold: int = 900,
    own_combat: int = 12,
):
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = own_gold
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = 80
    goods[facts.EYE_GOODS_INDEX["STONE"]] = 50
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 90
    bmap = {"1:8": 1, "1:19": 1, "1:26": 1, "2:8": 1}
    for bt, cnt in (enemy_buildings or {}).items():
        bmap[f"2:{bt}"] = cnt
    raw_units = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 100, "y": 100, "health": 150000},
        {"nr": 2, "owner": 2, "type": facts.LORD, "x": 280, "y": 280, "health": 150000},
        *[
            {
                "nr": 10 + i,
                "owner": 1,
                "type": facts.SWORDSMAN if i < own_combat // 2 else facts.ARCHER,
                "x": 108 + (i % 5),
                "y": 102 + (i // 5),
                "health": 15000,
            }
            for i in range(own_combat)
        ],
        *[
            {
                "nr": 50 + i,
                "owner": 2,
                "type": facts.CROSSBOWMAN if i % 2 == 0 else facts.ARCHER,
                "x": 274 + (i % 5),
                "y": 274 + (i // 5),
                "health": 12000,
            }
            for i in range(enemy_defenders)
        ],
    ]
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
                "goods": goods,
            },
            {"slot": 2, "team": 2, "seat_kind": "human", "goods": [0] * 24},
        ],
        "units": {f"1:{facts.PEASANT}": 14, f"1:{facts.LORD}": 1, f"2:{facts.LORD}": 1},
        "buildings": bmap,
    }
    return build_seat_view(
        raw_view, raw_units, {1: (100, 100), 2: (280, 280)}, 1, fairness="fair_human_strict"
    )


def test_turtle_belief_calibration_preserves_5_pack_identities_and_detects_heavy_turtle():
    """Ordinary balanced garrison keeps `turtle < 0.45` so all 5 packs stay strategically distinct
    across ticks 0..5,000, while a heavy tower fortress + dense defenders strongly raises `turtle`."""
    packs = profile.load_all_personalities()

    # 1. Ordinary balanced garrison: 16 archers/guards + 1 gatehouse + 1 tower across ticks 0..5000
    normal_blds = {
        facts.GATEHOUSE_LARGE_TYPE: 1,
        facts.TOWER_SQUARE_TYPE: 1,
        facts.APPLE_FARM_TYPE: 3,
    }
    tracker_norm = beliefs.SeatBeliefTracker(observer=1, load_epoch=1)
    for tk in range(0, 5001, 200):
        sv = _build_garrison_seat_view(tk, enemy_defenders=16, enemy_buildings=normal_blds)
        snap = tracker_norm.observe(sv)[2]
    assert snap.posture_probs["turtle"] < 0.45, snap.posture_probs

    # Verify all 5 packs retain their distinct primary strategies across ticks 0..5,000!
    final_strats: dict[str, str] = {}
    for pid, pack in packs.items():
        eng = decision.MindEngine(pack)
        st = eng.new_state(1, load_epoch=1)
        bundle = None
        for tk in range(0, 5001, 200):
            sv = _build_garrison_seat_view(tk, enemy_defenders=16, enemy_buildings=normal_blds)
            bundle = eng.evaluate(sv, st)
        assert bundle is not None
        final_strats[pid] = bundle.active_strategy

    # Distinct strategic identities preserved — NOT collapsed to eco.growth_first!
    assert final_strats["sovereign"] == "mil.raid_race", final_strats
    assert final_strats["assassin_raider"] == "mil.raid_race", final_strats
    assert final_strats["siege_fortress"] == "mil.turtle_then_strike", final_strats
    assert final_strats["quartermaster"] == "mil.turtle_then_strike", final_strats
    assert final_strats["eco_boomer"] == "eco.growth_first", final_strats
    assert len(set(final_strats.values())) == 3

    # 2. Genuinely heavy fortification + dense static defender turtle STILL strongly raises `turtle`!
    heavy_blds = {
        facts.TOWER_SQUARE_TYPE: 4,
        facts.TOWER_ROUND_TYPE: 3,
        facts.GATEHOUSE_LARGE_TYPE: 2,
    }
    tracker_heavy = beliefs.SeatBeliefTracker(observer=1, load_epoch=1)
    for tk in range(0, 5001, 200):
        sv_h = _build_garrison_seat_view(tk, enemy_defenders=18, enemy_buildings=heavy_blds)
        snap_h = tracker_heavy.observe(sv_h)[2]
    assert snap_h.dominant_posture == "turtle", snap_h.posture_probs
    assert snap_h.posture_probs["turtle"] >= 0.70, snap_h.posture_probs


# ===========================================================================
# 6. Opus Team & Castle Phase (`ai/mind/decision.py`)
# ===========================================================================


def _build_2v2_joint_view(
    *,
    ally_fighting_at: tuple[int, int] = (315, 315),
    ally_fighting: bool = True,
    ally_lord_hp: int = 150000,
    attackers_on_ally: int = 0,
):
    goods = [0] * 24
    goods[facts.EYE_GOODS_INDEX["GOLD"]] = 900
    goods[facts.EYE_GOODS_INDEX["WOOD"]] = 80
    goods[facts.EYE_GOODS_INDEX["STONE"]] = 40
    goods[facts.EYE_GOODS_INDEX["FRUIT"]] = 90
    keeps = {
        1: (60, 60),
        2: (60, 140),  # Ally
        3: (320, 60),  # Enemy 3 (lower slot number!)
        4: (320, 320),  # Enemy 4 (higher slot number, where ally is actually fighting!)
    }
    raw_units = [
        {"nr": 1, "owner": 1, "type": facts.LORD, "x": 60, "y": 60, "health": 150000},
        {"nr": 2, "owner": 2, "type": facts.LORD, "x": 60, "y": 140, "health": ally_lord_hp},
        {"nr": 3, "owner": 3, "type": facts.LORD, "x": 320, "y": 60, "health": 150000},
        {"nr": 4, "owner": 4, "type": facts.LORD, "x": 320, "y": 320, "health": 150000},
        # Ally combat units fighting/advancing at slot 4's keep!
        *[
            {
                "nr": 20 + i,
                "owner": 2,
                "type": facts.KNIGHT,
                "x": ally_fighting_at[0] + i,
                "y": ally_fighting_at[1],
                "health": 20000,
                "state": 106 if ally_fighting else 2,
            }
            for i in range(4)
        ],
        # Enemy 4 defenders near slot 4's keep
        {"nr": 40, "owner": 4, "type": facts.SWORDSMAN, "x": 318, "y": 318, "health": 20000},
        # Enemy 3 defenders far away at slot 3's keep
        {"nr": 30, "owner": 3, "type": facts.SWORDSMAN, "x": 318, "y": 62, "health": 20000},
    ]
    for i in range(attackers_on_ally):
        raw_units.append(
            {
                "nr": 70 + i,
                "owner": 3,
                "type": facts.ARAB_SWORDSMAN,
                "x": 64 + i,
                "y": 142,
                "health": 20000,
                "state": 106,
            }
        )
    raw_view = {
        "tick": 3200,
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
            {"slot": 2, "team": 1, "seat_kind": "human", "goods": [0] * 24},
            {"slot": 3, "team": 2, "seat_kind": "human", "goods": [0] * 24},
            {"slot": 4, "team": 2, "seat_kind": "human", "goods": [0] * 24},
        ],
        "units": {f"1:{facts.PEASANT}": 14, "1:55": 1, "2:55": 1, "3:55": 1, "4:55": 1},
        "buildings": {"1:8": 1, "1:19": 1, "2:8": 1, "2:19": 1, "3:8": 1, "4:8": 1},
    }
    return build_seat_view(raw_view, raw_units, keeps, 1, fairness="fair_human_strict")


def test_2v2_joint_target_picks_closest_enemy_to_fighting_ally_and_respects_bias():
    """Ally fighting near slot 4 MUST return `joint_target == 4` (NOT lowest-numbered slot 3);
    low `joint_strike_bias` suppresses `joint_target` / `join_ally_strike` unless ally is critical."""
    base_pack = profile.load_all_personalities()["sovereign"]

    # High joint_strike_bias -> exports slot 4 and chooses join_ally_strike!
    raw_hi = copy.deepcopy(base_pack.to_dict())
    raw_hi["team"]["joint_strike_bias"] = 1.50
    raw_hi["team"]["tribute_surplus_share"] = 0.0
    eng_hi = decision.MindEngine(profile.validate_pack(raw_hi))

    sv_fight4 = _build_2v2_joint_view(ally_fighting_at=(314, 316), ally_fighting=True)
    b_hi = eng_hi.evaluate(sv_fight4)
    assert b_hi.team_intent.params["joint_target"] == 4
    assert b_hi.team_intent.action == "join_ally_strike"

    # Advancing near slot 4 (not yet fighting) ALSO picks slot 4!
    sv_adv4 = _build_2v2_joint_view(ally_fighting_at=(290, 290), ally_fighting=False)
    b_adv = eng_hi.evaluate(sv_adv4)
    assert b_adv.team_intent.params["joint_target"] == 4
    assert b_adv.team_intent.action == "join_ally_strike"

    # Low joint_strike_bias (0.50 < 0.65 threshold) does NOT export joint_target or choose join_ally_strike!
    raw_lo = copy.deepcopy(base_pack.to_dict())
    raw_lo["team"]["joint_strike_bias"] = 0.50
    raw_lo["team"]["tribute_surplus_share"] = 0.0
    eng_lo = decision.MindEngine(profile.validate_pack(raw_lo))
    b_lo = eng_lo.evaluate(sv_fight4)
    assert b_lo.team_intent.params["joint_target"] is None
    assert b_lo.team_intent.action == "coordinate_passive"

    # Critical ally distress STILL allows low-bias seat to export joint_target!
    sv_crit = _build_2v2_joint_view(
        ally_fighting_at=(314, 316),
        ally_fighting=True,
        ally_lord_hp=60000,  # 40% < 50% critical
        attackers_on_ally=4,
    )
    b_lo_crit = eng_lo.evaluate(sv_crit)
    assert b_lo_crit.team_intent.params["joint_target"] == 4


def test_castle_phase_normalizes_harass_and_breach_nonzero_progress():
    """`"HARASS_AND_BREACH"` normalizes cleanly to `"ENCLOSE"` (`castle_progress == 0.5`),
    never reporting 0% progress due to phase-name mismatch."""
    assert decision.normalize_castle_phase("HARASS_AND_BREACH") == "ENCLOSE"
    assert decision.normalize_castle_phase("harass-and-breach") == "ENCLOSE"
    assert decision.normalize_castle_phase("GARRISON") == "GARRISON"

    packs = profile.load_all_personalities()
    sv = _build_garrison_seat_view(2400)
    ctx_hb = decision.DecisionContext(current_castle_phase="HARASS_AND_BREACH")

    # Sovereign (target SECURE_FRONT=1) already passed target at HARASS_AND_BREACH (ENCLOSE=2)!
    b_sov = decision.MindEngine(packs["sovereign"]).evaluate(sv, context=ctx_hb)
    assert b_sov.castle_intent.params["normalized_castle_phase"] == "ENCLOSE"
    assert b_sov.castle_intent.params["castle_progress"] == pytest.approx(0.5)
    assert b_sov.castle_intent.params["phase_advance_wanted"] is False

    # Siege Fortress (target GARRISON=3) STILL wants to advance from ENCLOSE=2 -> GARRISON=3!
    b_sf = decision.MindEngine(packs["siege_fortress"]).evaluate(sv, context=ctx_hb)
    assert b_sf.castle_intent.params["normalized_castle_phase"] == "ENCLOSE"
    assert b_sf.castle_intent.params["castle_progress"] == pytest.approx(0.5)
    assert b_sf.castle_intent.params["phase_advance_wanted"] is True


# ===========================================================================
# 7. Opus Authoring #4 & #5 — Dead-Knob Detection & Clean Scaffolds (`--strict`)
# ===========================================================================


def test_author_dead_knob_detection_catches_unimplemented_knobs_and_scaffolds_pass_strict(
    tmp_path, capsys
):
    """Dead-knob detector honestly flags `economy.relocate_stockpile=True` and `lookahead_depth`;
    ALL 5 built-in templates AND ALL 5 untouched creator archetype scaffolds pass `--strict`."""
    # 1. Honest detection of unimplemented runtime knobs (`relocate_stockpile`, `lookahead_depth`)
    sov = profile.load_all_personalities()["sovereign"]
    assert sov.economy.relocate_stockpile is True
    cfg_ld = decision.EngineBridgeConfig(enabled=True, lookahead_depth=3)
    findings = author.detect_dead_knobs(sov, engine_config=cfg_ld)
    by_knob = {(f["knob"], f["code"]) for f in findings}
    assert ("economy.relocate_stockpile", "unimplemented_runtime_knob") in by_knob
    assert ("lookahead_depth", "unimplemented_runtime_knob") in by_knob

    # Spec explicitly enabling relocate_stockpile fails strict validation!
    bad_spec = author.build_template_scaffold("sovereign")
    bad_spec["overrides"]["economy.relocate_stockpile"] = True
    with pytest.raises(author.AuthorValidationError, match="relocate_stockpile"):
        author.validate_author_spec(bad_spec, strict=True)

    # 2. All 5 built-in templates in `author.py` pass strict validation cleanly!
    for template_id in author.VALID_TEMPLATES:
        scaf = author.build_template_scaffold(template_id)
        compiled, dead_knobs = author.validate_author_spec(scaf, strict=True)
        assert dead_knobs == [], (template_id, dead_knobs)
        assert compiled.pack_v2.economy.relocate_stockpile is False
        assert creator.detect_dead_knobs(compiled.pack_v2) == [], template_id

    # 3. All 5 untouched `tools/creator.py` archetype scaffolds pass CLI `validate --strict`!
    for archetype in creator.ARCHETYPE_PRESETS:
        out_path = tmp_path / f"scaffold_{archetype}.author.json"
        capsys.readouterr()
        rc_scaf = creator.main(
            ["scaffold", str(out_path), "--name", f"Clean {archetype}", "--archetype", archetype]
        )
        assert rc_scaf == 0, archetype
        capsys.readouterr()
        rc_val = creator.main(["validate", str(out_path), "--strict", "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert rc_val == 0, (archetype, payload)
        assert payload["valid"] is True
        assert payload["dead_knobs"] == [], (archetype, payload["dead_knobs"])
        # Also passes author's own strict dead-knob detector!
        pack_v2 = creator.validate_json_data(json.loads(out_path.read_text(encoding="utf-8")))[1]
        assert author.detect_dead_knobs(pack_v2) == [], archetype


# ===========================================================================
# 8. Wave 11.1C — Council Harass Kiting & Explicit `commit_attack=False` Veto
# ===========================================================================


@pytest.mark.parametrize("use_ascension", [False, True])
def test_wave11_1c_council_harass_12_horse_archers_kite_approaching_swordsmen(use_ascension):
    """Opus Blocker #2 (Council direct): 12 Horse Archers in `Council._campaign` harass mode
    MUST emit balance-agnostic kite/retreat moves when 8 Swordsmen approach on both Vanilla &
    Ascension — NEVER standing still until melee hits 0 tiles!"""
    rules = _ascension_rules() if use_ascension else None
    c = army.Council(rules=rules)
    home_archers = list(range(100, 108))
    ha_squad = list(range(200, 212))
    swords = list(range(700, 708))
    s = _make_council_picture(
        tick=4000,
        home=(40, 200),
        enemies=(3,),
        keeps={1: (40, 200), 3: (260, 200)},
        melee_ids=[],
        ranged_ids=home_archers + ha_squad,
        defence={3: 30},
        hostile={nr: (188, 200 + (i % 3)) for i, nr in enumerate(swords)},
        hostile_kinds=dict.fromkeys(swords, facts.ARAB_SWORDSMAN),
        rules=rules,
    )
    for nr in home_archers:
        s["positions"][nr] = (44, 200)
        s["kinds"][nr] = facts.ARAB_ARCHER
    for nr in ha_squad:
        s["positions"][nr] = (176, 200)
        s["kinds"][nr] = facts.HORSE_ARCHER

    orders = c.decide(s)
    assert c._campaign_state.mode == "harass"
    kite_orders = [
        o
        for o in orders
        if o["verb"] == "move"
        and o["because"]["reason"] == "campaign_harass"
        and o["because"].get("role") == "riders_kite"
        and set(o["units"]) == set(ha_squad)
    ]
    assert kite_orders, f"Expected harass kite retreat move, got {orders}"
    dest = kite_orders[0]["to"]
    # Retreat tile moves strictly AWAY from swordsmen at (188, 200)!
    assert math.hypot(dest[0] - 188, dest[1] - 200) > math.hypot(176 - 188, 200 - 200)


@pytest.mark.parametrize(
    "strike_action",
    [
        "launch_strike",
        "focused_strike:stealth_strike",
        "focused_strike:fire_raider",
        "focused_strike:ranged_dps",
        "focused_strike:heavy_melee",
        "focused_strike:siege_breach",
        "focused_strike:mobile_skirmish",
        "multi_front_strike:mobile_skirmish",
    ],
)
def test_wave11_1c_council_explicit_commit_attack_false_vetoes_secondary_front_even_with_active_harass(
    strike_action,
):
    """Astra P0: Explicit `commit_attack=False` vetoes secondary-front attacks across ALL 8
    strike variants even when `active_harassment=True` is set in `s`!"""
    c = army.Council()
    s = _make_council_picture(
        tick=4000,
        enemies=(3, 4),
        defence={3: 4, 4: 8},
        enemy_workers={801: {"owner": 4, "type": facts.PEASANT, "pos": (80, 310)}},
        squad_fronts=2,
        military_action=strike_action,
        commit_attack=False,
        active_harassment=True,
        mind_decision=SimpleNamespace(
            military_intent=SimpleNamespace(
                action=strike_action,
                params={"squad_fronts": 2, "commit_attack": False},
            )
        ),
    )
    orders = c.decide(s)
    assert c.secondary_front_units == frozenset()
    assert not [o for o in orders if o["because"].get("front") == "secondary"]
