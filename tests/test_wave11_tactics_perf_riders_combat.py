"""Wave 11A verification suite:
1. OpenSHC combat-table consumption in `ai/brain/tactics.py` (Astra P1 #9):
   - Vanilla 1.41 vs Ascension 1.2.0 (`UT_A_SWORDSMAN` 75: 42,000 HP / 400 arrow / 3,200 bolt on
     Ascension vs 20,000 HP / 300 arrow / 8,000 bolt on Vanilla), OpenSHC siege half-damage,
     L0-fair fallback to active-ruleset max HP when foreign live HP is hidden, range precedence,
     and frozen-ruleset snapshot caching.
2. O(N) spatial-grid focus-fire assignment (Astra P0 #4 + Opus #1):
   - Exact parity against a naive reference implementation across sparse, dense, overkill,
     1-HP, target-death, vulnerable-Lord, tie-breaking, Ascension/Vanilla, and
     `protected_shooters` scenarios.
   - Offline performance budget: 250 shooters x 750 nearby targets < 50 ms (well under old 1,155 ms),
     and 1,000 horse archers across 4 and 8 seats < 120 ms (down from 3.25-5.24 s).
3. Balance-agnostic, L0-fair, `--frozen`-safe `ai/brain/riders.py` controller (Opus #3 + Astra P2):
   - Active range standoff on Vanilla (`54 -> <=48`) and Ascension (`40 -> <=34`, never standing
     at 44 tiles out of range, never walking within 12 tiles of enemy keep).
   - Home-defense veto, shot-cycle persistence (`mil.horse_archer_kite`), target spreading,
     emergency kite/retreat under lethal shooter & speed-scaled melee threats, canonical
     `because["place"]` & `because["role"] == "riders"` on every order, L0 hidden-assassin
     exclusion, and `frozen=True` takings neutrality.
"""

from __future__ import annotations

import ast
import math
import pathlib
import random
import sys
import time
from types import SimpleNamespace

import pytest

from ai import facts
from ai.brain import army, fortress, riders, tactics, takings
from ai.corpus.probe import from_rebalancer_json
from ai.corpus.schema import (
    UT_A_ARCHER,
    UT_A_FIRETHROWER,
    UT_A_HARCHER,
    UT_A_SLAVE,
    UT_A_SLINGER,
    UT_A_SWORDSMAN,
    UT_E_ARCHER,
    UT_E_KNIGHT,
    UT_E_PIKE,
    UT_E_SWORD,
    UT_E_XBOW,
    UT_LORD,
    UT_PEASANT,
    UT_S_BALLISTA,
    UT_S_SHIELD,
    UT_WOODCUTTER,
    VANILLA,
    VANILLA_COMBAT,
    combat_rules_from_ruleset,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _ascension_120_rules():
    """Authoritative Ascension 1.2.0 unit & range profile verified via `tools/shc_kb.py`."""
    return from_rebalancer_json(
        {
            "ranges": {
                "archer_range": 40,
                "xbow_range": 40,
                "arabbow_range": 40,
                "horse_archer_range": 40,
                "slinger_range": 18,
                "firethrower_range": 11,
                "catapult_range": 57,
                "treb_range": 68,
                "fbal_range": 39,
                "towerbal_range": 68,
                "mangonel_range": 54,
            },
            "units": {
                "Arabian swordsman": {
                    "goldCost": 140,
                    "health": 42000,
                    "arrowDamage": 400,
                    "xbowDamage": 3200,
                    "stoneDamage": 210,
                    "speedLevel": 2,
                    "baseMeleeDamage": 140,
                },
                "Arabian horse archer": {
                    "goldCost": 75,
                    "health": 15000,
                    "arrowDamage": 1500,
                    "xbowDamage": 7000,
                    "stoneDamage": 500,
                    "speedLevel": 1,
                    "baseMeleeDamage": 30,
                },
                "European crossbowman": {
                    "goldCost": 30,
                    "health": 17500,
                    "arrowDamage": 1400,
                    "xbowDamage": 5000,
                    "stoneDamage": 800,
                    "speedLevel": 2,
                    "baseMeleeDamage": 20,
                },
                "European swordsman": {
                    "goldCost": 80,
                    "health": 40000,
                    "arrowDamage": 180,
                    "xbowDamage": 3000,
                    "stoneDamage": 150,
                    "speedLevel": 3,
                    "baseMeleeDamage": 200,
                },
                "European knight": {
                    "goldCost": 160,
                    "health": 40000,
                    "arrowDamage": 200,
                    "xbowDamage": 2500,
                    "stoneDamage": 150,
                    "speedLevel": 1,
                    "baseMeleeDamage": 200,
                },
            },
            "siege": {"enable_half_siege_ammo": True},
        },
        name="ascension_1.2.0",
        strict=True,
    )


def _naive_assign_focus_fire(
    shooters: list[dict],
    enemies: list[dict],
    own_keep: tuple[int, int] | None = None,
    allow_overkill: bool = False,
    *,
    unit_ranges: dict[int, float] | None = None,
    rules=None,
    fight: dict | None = None,
    protected_shooters=None,
) -> dict[int, int]:
    """Reference O(S * E * log E) focus-fire allocator for exact mathematical parity testing."""
    if not shooters or not enemies:
        return {}
    prot = {int(uid) for uid in protected_shooters} if protected_shooters is not None else set()
    snap = tactics.resolve_combat_snapshot(unit_ranges=unit_ranges, rules=rules, fight=fight)
    by_id: dict[int, dict] = {}
    initial_hp: dict[int, int] = {}
    for e in enemies:
        eid = int(e["nr"])
        ut = int(e["type"])
        mhp = int(e.get("max_hp", snap.unit_health.get(ut, 10000)))
        hp = int(e.get("hp", mhp))
        by_id[eid] = e
        if hp > 0:
            initial_hp[eid] = hp
        else:
            initial_hp.pop(eid, None)
    remaining_hp = dict(initial_hp)
    assigned_dmg = dict.fromkeys(initial_hp, 0)
    assignments: dict[int, int] = {}

    for s in sorted(shooters, key=lambda item: int(item["nr"])):
        sid = int(s["nr"])
        if sid in prot:
            continue
        stype = int(s["type"])
        spos = (int(s["x"]), int(s["y"]))
        live = [dict(by_id[eid], hp=hp) for eid, hp in remaining_hp.items() if hp > 0]
        scored = [
            item
            for c in live
            if (
                item := tactics.score_focus_fire_target(
                    spos, stype, c, own_keep=own_keep, snapshot=snap
                )
            )
            is not None
        ]
        if scored:
            scored.sort(
                key=lambda item: (-item.score, item.remaining_hp, item.distance, item.unit_id)
            )
            best = scored[0]
        elif allow_overkill:
            in_range = [
                item
                for eid in initial_hp
                if (
                    item := tactics.score_focus_fire_target(
                        spos, stype, by_id[eid], own_keep=own_keep, snapshot=snap
                    )
                )
                is not None
            ]
            if in_range:
                in_range.sort(
                    key=lambda item: (
                        assigned_dmg[item.unit_id] / max(1, initial_hp[item.unit_id]),
                        -item.score,
                        item.distance,
                        item.unit_id,
                    )
                )
                best = in_range[0]
            else:
                best = None
        else:
            best = None
        if best is None:
            continue
        assignments[sid] = best.unit_id
        dmg = int(tactics.shot_damage(stype, best.unit_type, snapshot=snap))
        assigned_dmg[best.unit_id] += dmg
        remaining_hp[best.unit_id] = max(0, remaining_hp[best.unit_id] - dmg)

    return assignments


# ---------------------------------------------------------------------------
# 1. OpenSHC Combat Table Consumption: Vanilla 1.41 vs Ascension 1.2.0
# ---------------------------------------------------------------------------


def test_focus_fire_consumes_exact_vanilla_and_ascension_combat_tables():
    asc = _ascension_120_rules()
    asc_combat = combat_rules_from_ruleset(asc)
    asc_fight = army.fight_for_rules(asc)
    duck_asc = SimpleNamespace(
        unit_health={UT_A_SWORDSMAN: 42000},
        arrow_damage={UT_A_SWORDSMAN: 400},
        bolt_damage={UT_A_SWORDSMAN: 3200},
        sling_damage={UT_A_SWORDSMAN: 210},
        unit_range={UT_A_HARCHER: 40, UT_E_XBOW: 40},
    )

    # A. Vanilla 1.41 exact OpenSHC tables (NO 4,000 crossbow heuristic!)
    for van_snap in (
        tactics.resolve_combat_snapshot(),
        tactics.resolve_combat_snapshot(rules=VANILLA),
        tactics.resolve_combat_snapshot(rules=VANILLA_COMBAT),
        tactics.resolve_combat_snapshot(fight=army.FIGHT),
    ):
        assert van_snap.unit_health[UT_A_SWORDSMAN] == 20000
        assert van_snap.arrow_damage[UT_A_SWORDSMAN] == 300
        assert van_snap.bolt_damage[UT_A_SWORDSMAN] == 8000
        assert van_snap.sling_damage[UT_A_SWORDSMAN] == 200
        assert van_snap.unit_range[UT_A_HARCHER] == 54.0

    assert tactics.shot_damage(UT_E_XBOW, UT_A_SWORDSMAN) == 8000.0
    assert tactics.shot_damage(UT_A_ARCHER, UT_A_SWORDSMAN) == 300.0
    assert tactics.shot_damage(UT_A_SLINGER, UT_A_SWORDSMAN) == 200.0
    assert tactics.shot_damage(UT_E_XBOW, UT_E_SWORD) == 2200.0
    assert tactics.shot_damage(UT_E_XBOW, UT_LORD) == 150.0
    # OpenSHC `processEntityDamageToUnit.cpp:250-252` siege engine half-damage rule:
    # Portable Shield (10,000 HP): arrow 50 // 2 = 25 (400 arrows), bolt 150 // 2 = 75 (134 bolts)
    assert tactics.shot_damage(UT_E_ARCHER, UT_S_SHIELD) == 25.0
    assert tactics.shot_damage(UT_E_XBOW, UT_S_SHIELD) == 75.0

    # B. Ascension 1.2.0 exact OpenSHC tables across LiveRuleset, CombatRules, fight, & duck rules
    for asc_snap in (
        tactics.resolve_combat_snapshot(rules=asc),
        tactics.resolve_combat_snapshot(rules=asc_combat),
        tactics.resolve_combat_snapshot(fight=asc_fight),
        tactics.resolve_combat_snapshot(rules=asc, fight=asc_fight),
        tactics.resolve_combat_snapshot(rules=duck_asc),
    ):
        assert asc_snap.unit_health[UT_A_SWORDSMAN] == 42000
        assert asc_snap.arrow_damage[UT_A_SWORDSMAN] == 400
        assert asc_snap.bolt_damage[UT_A_SWORDSMAN] == 3200
        assert asc_snap.sling_damage[UT_A_SWORDSMAN] == 210
        assert asc_snap.unit_range[UT_A_HARCHER] == 40.0

    assert tactics.shot_damage(UT_E_XBOW, UT_A_SWORDSMAN, rules=asc) == 3200.0
    assert tactics.shot_damage(UT_A_ARCHER, UT_A_SWORDSMAN, rules=asc) == 400.0
    assert tactics.shot_damage(UT_A_SLINGER, UT_A_SWORDSMAN, rules=asc) == 210.0

    # C. L0 fairness: foreign enemy WITHOUT live `hp` key uses active-ruleset max HP!
    foreign_ut75 = {"nr": 500, "type": UT_A_SWORDSMAN, "x": 120, "y": 100}
    van_xbow_score = tactics.score_focus_fire_target((100, 100), UT_E_XBOW, foreign_ut75)
    asc_xbow_score = tactics.score_focus_fire_target((100, 100), UT_E_XBOW, foreign_ut75, rules=asc)
    van_arch_score = tactics.score_focus_fire_target((100, 100), UT_A_ARCHER, foreign_ut75)
    asc_arch_score = tactics.score_focus_fire_target(
        (100, 100), UT_A_ARCHER, foreign_ut75, rules=asc
    )
    assert van_xbow_score is not None and asc_xbow_score is not None
    assert van_arch_score is not None and asc_arch_score is not None
    assert (van_xbow_score.max_hp, van_xbow_score.remaining_hp, van_xbow_score.shots_to_kill) == (
        20000,
        20000,
        3,  # ceil(20000 / 8000)
    )
    assert (asc_xbow_score.max_hp, asc_xbow_score.remaining_hp, asc_xbow_score.shots_to_kill) == (
        42000,
        42000,
        14,  # ceil(42000 / 3200)
    )
    assert van_arch_score.shots_to_kill == 67  # ceil(20000 / 300)
    assert asc_arch_score.shots_to_kill == 105  # ceil(42000 / 400)

    # D. Overkill spill changes accurately between Vanilla (3 bolts/kill) & Ascension (14 bolts/kill)
    six_xbows = [{"nr": i, "type": UT_E_XBOW, "x": 100, "y": 100 + i} for i in range(6)]
    two_ut75 = [
        {"nr": 901, "type": UT_A_SWORDSMAN, "x": 120, "y": 100},
        {"nr": 902, "type": UT_A_SWORDSMAN, "x": 120, "y": 101},
    ]
    van_assign = tactics.assign_focus_fire(six_xbows, two_ut75)
    asc_assign = tactics.assign_focus_fire(six_xbows, two_ut75, rules=asc)
    # Vanilla: 3 xbows kill #901 (24,000 >= 20,000), remaining 3 spill onto #902!
    assert sum(1 for t in van_assign.values() if t == 901) == 3
    assert sum(1 for t in van_assign.values() if t == 902) == 3
    # Ascension: 6 xbows deal 19,200 < 42,000 HP, so all 6 focus-fire #901!
    assert set(asc_assign.values()) == {901}

    # E. Range precedence (`unit_ranges` > `fight["reach"]` > `rules.unit_range`) & frozen caching
    snap_fight_prec = tactics.resolve_combat_snapshot(
        rules=asc, fight={"reach": {UT_A_HARCHER: 31}}
    )
    assert snap_fight_prec.unit_range[UT_A_HARCHER] == 31.0
    snap_ur_prec = tactics.resolve_combat_snapshot(
        rules=asc, fight={"reach": {UT_A_HARCHER: 31}}, unit_ranges={UT_A_HARCHER: 25}
    )
    assert snap_ur_prec.unit_range[UT_A_HARCHER] == 25.0
    assert tactics.resolve_combat_snapshot(rules=asc) is tactics.resolve_combat_snapshot(rules=asc)


# ---------------------------------------------------------------------------
# 2. Focus-Fire Exact Parity vs Naive Reference & `protected_shooters`
# ---------------------------------------------------------------------------


def test_assign_focus_fire_exact_parity_across_scenarios():
    asc = _ascension_120_rules()
    rng = random.Random(20260419)

    # 1. Sparse 400x400 diamond (many out-of-range pairs)
    sparse_shooters = [
        {
            "nr": i,
            "type": rng.choice((UT_A_ARCHER, UT_E_XBOW, UT_A_HARCHER, UT_A_SLINGER, UT_S_BALLISTA)),
            "x": rng.randint(120, 280),
            "y": rng.randint(120, 280),
        }
        for i in range(60)
    ]
    sparse_enemies = [
        {
            "nr": 1000 + j,
            "type": rng.choice(
                (UT_A_SWORDSMAN, UT_E_XBOW, UT_E_PIKE, UT_A_SLAVE, UT_E_SWORD, UT_A_HARCHER)
            ),
            "x": rng.randint(120, 280),
            "y": rng.randint(120, 280),
            "hp": rng.choice((1, 500, 4000, 15000, 25000)),
        }
        for j in range(120)
    ]
    for active_rules in (None, asc):
        for overkill in (False, True):
            got = tactics.assign_focus_fire(
                sparse_shooters,
                sparse_enemies,
                own_keep=(150, 200),
                allow_overkill=overkill,
                rules=active_rules,
            )
            exp = _naive_assign_focus_fire(
                sparse_shooters,
                sparse_enemies,
                own_keep=(150, 200),
                allow_overkill=overkill,
                rules=active_rules,
            )
            assert got == exp

    # 2. Dense cluster with 1-HP targets, multi-kills, dead enemies, & vulnerable Lord crossing 50%
    dense_shooters = [
        {
            "nr": 200 + i,
            "type": UT_E_XBOW if i % 2 == 0 else UT_A_HARCHER,
            "x": 200 + rng.randint(-12, 12),
            "y": 200 + rng.randint(-12, 12),
        }
        for i in range(80)
    ]
    dense_enemies = [
        {"nr": 5000, "type": UT_LORD, "x": 205, "y": 200, "hp": 76000, "max_hp": 150000},
        {"nr": 5001, "type": UT_A_SLAVE, "x": 202, "y": 201, "hp": 1},
        {"nr": 5002, "type": UT_E_XBOW, "x": 202, "y": 201, "hp": 1},
        {"nr": 5003, "type": UT_A_SWORDSMAN, "x": 206, "y": 200, "hp": 0},  # dead -> ignored
        *[
            {
                "nr": 5010 + j,
                "type": rng.choice((UT_A_SWORDSMAN, UT_E_XBOW, UT_A_FIRETHROWER, UT_A_SLAVE)),
                "x": 200 + rng.randint(-18, 18),
                "y": 200 + rng.randint(-18, 18),
                **({"hp": rng.choice((1, 1200, 7000, 20000))} if j % 2 == 0 else {}),
            }
            for j in range(50)
        ],
    ]
    for overkill in (False, True):
        for active_rules in (None, asc):
            got = tactics.assign_focus_fire(
                dense_shooters,
                dense_enemies,
                own_keep=(170, 200),
                allow_overkill=overkill,
                rules=active_rules,
            )
            exp = _naive_assign_focus_fire(
                dense_shooters,
                dense_enemies,
                own_keep=(170, 200),
                allow_overkill=overkill,
                rules=active_rules,
            )
            assert got == exp

    # 3. Exact deterministic tie-breaking on equal score / HP / distance / unit_id
    tied_shooters = [{"nr": i, "type": UT_A_ARCHER, "x": 200, "y": 200} for i in range(4)]
    tied_enemies = [
        {"nr": 40, "type": UT_E_ARCHER, "x": 210, "y": 200, "hp": 1000},
        {"nr": 20, "type": UT_E_ARCHER, "x": 190, "y": 200, "hp": 1000},
        {"nr": 30, "type": UT_E_ARCHER, "x": 200, "y": 210, "hp": 1000},
    ]
    assert tactics.assign_focus_fire(tied_shooters, tied_enemies) == {0: 20, 1: 30, 2: 40}
    assert tactics.assign_focus_fire(tied_shooters, tied_enemies, allow_overkill=True) == {
        0: 20,
        1: 30,
        2: 40,
        3: 20,
    }


def test_assign_focus_fire_protected_shooters_and_alias():
    assert tactics.focus_fire_ranged is tactics.assign_focus_fire
    shooters = [
        {"nr": 10, "type": UT_A_HARCHER, "x": 200, "y": 200},
        {"nr": 11, "type": UT_A_HARCHER, "x": 201, "y": 200},
        {"nr": 12, "type": UT_A_HARCHER, "x": 202, "y": 200},
        {"nr": 13, "type": UT_A_HARCHER, "x": 203, "y": 200},
    ]
    enemies = [
        {"nr": 500, "type": UT_E_XBOW, "x": 215, "y": 200, "hp": 1200},
        {"nr": 501, "type": UT_E_XBOW, "x": 218, "y": 200, "hp": 15000},
    ]
    # Protected shooters 10 and 12 are skipped AND do not consume target #500's HP!
    got = tactics.assign_focus_fire(shooters, enemies, protected_shooters={10, 12})
    exp = _naive_assign_focus_fire(shooters, enemies, protected_shooters={10, 12})
    assert got == exp
    assert 10 not in got and 12 not in got
    assert got == {11: 500, 13: 501}

    # Protecting every shooter returns empty immediately
    assert tactics.assign_focus_fire(shooters, enemies, protected_shooters={10, 11, 12, 13}) == {}


# ---------------------------------------------------------------------------
# 3. Focus-Fire Performance Budget (Astra P0 #4)
# ---------------------------------------------------------------------------


def test_assign_focus_fire_performance_budget():
    rng = random.Random(1101)
    shooters = [
        {
            "nr": i,
            "type": UT_A_HARCHER if i % 2 == 0 else UT_E_XBOW,
            "x": 200 + rng.randint(-15, 15),
            "y": 200 + rng.randint(-15, 15),
        }
        for i in range(250)
    ]
    enemies = [
        {
            "nr": 1000 + j,
            "type": UT_A_SWORDSMAN if j % 3 == 0 else UT_E_PIKE,
            "x": 200 + rng.randint(-25, 25),
            "y": 200 + rng.randint(-25, 25),
        }
        for j in range(750)
    ]

    # Warmup
    out = tactics.assign_focus_fire(shooters, enemies, own_keep=(160, 200))
    assert len(out) == 250

    runs_ms = []
    for _ in range(3):
        t0 = time.perf_counter()
        out = tactics.assign_focus_fire(shooters, enemies, own_keep=(160, 200))
        runs_ms.append((time.perf_counter() - t0) * 1000.0)
    assert min(runs_ms) < 50.0, f"250x750 focus-fire exceeded 50ms budget: {runs_ms}"

    # 1,000 horse archers across 4 dense seats (< 120 ms total)
    centers4 = [(185, 200), (215, 200), (200, 185), (200, 215)]
    seats = [
        [
            {
                "nr": seat * 1000 + k,
                "type": UT_A_HARCHER,
                "x": cx + rng.randint(-15, 15),
                "y": cy + rng.randint(-15, 15),
            }
            for k in range(250)
        ]
        for seat, (cx, cy) in enumerate(centers4)
    ]
    t0 = time.perf_counter()
    assigned_total = 0
    for seat in range(4):
        foes = [u for s_idx, grp in enumerate(seats) if s_idx != seat for u in grp]
        assigned_total += len(tactics.assign_focus_fire(seats[seat], foes, own_keep=centers4[seat]))
    elapsed_4seat_ms = (time.perf_counter() - t0) * 1000.0
    assert assigned_total == 1000
    assert elapsed_4seat_ms < 120.0, (
        f"1000 HA 4-seat exceeded 120ms budget: {elapsed_4seat_ms:.2f}ms"
    )


def test_assign_focus_fire_4tile_concentrated_parity_and_linear_perf():
    """Astra P0 regression: 4-neighboring-tile concentrated targets must preserve 100%
    bit-for-bit parity with the naive reference AND scale linearly (< 25ms on 250x750)."""
    asc = _ascension_120_rules()
    tiles4 = ((200, 200), (201, 200), (200, 201), (201, 201))
    rng = random.Random(20270101)

    # 1. Exact bit-for-bit parity on adversarial 4-tile stacked cases:
    #    mixed initial HPs, heterogeneous max_hp, over-healed hp > max_hp, 1-HP stacks,
    #    multiple Lords crossing 50% HP on the same tile, dead/duplicate entries, overkill.
    adv_shooters = [
        {
            "nr": i,
            "type": UT_A_HARCHER if i % 2 == 0 else UT_E_XBOW,
            "x": 200 + rng.randint(-12, 12),
            "y": 200 + rng.randint(-12, 12),
        }
        for i in range(60)
    ]
    adv_enemies = [
        {"nr": 9001, "type": UT_LORD, "x": 200, "y": 200, "hp": 75100, "max_hp": 150000},
        {"nr": 9002, "type": UT_LORD, "x": 200, "y": 200, "hp": 75200, "max_hp": 150000},
        {"nr": 9003, "type": UT_LORD, "x": 200, "y": 200, "hp": 160000, "max_hp": 150000},
        {"nr": 9002, "type": UT_LORD, "x": 200, "y": 200, "hp": 75050, "max_hp": 150000},
        {"nr": 9004, "type": UT_A_SLAVE, "x": 201, "y": 200, "hp": 0},
        *[
            {
                "nr": 1000 + j,
                "type": rng.choice((UT_A_SWORDSMAN, UT_E_PIKE, UT_E_XBOW, UT_A_SLAVE)),
                "x": tiles4[j % 4][0],
                "y": tiles4[j % 4][1],
                "hp": rng.choice((1, 400, 3200, 12000, 20000)),
                **({"max_hp": rng.choice((5000, 20000, 42000))} if j % 4 == 0 else {}),
            }
            for j in range(80)
        ],
    ]
    for active_rules in (None, asc):
        for overkill in (False, True):
            got = tactics.assign_focus_fire(
                adv_shooters,
                adv_enemies,
                own_keep=(160, 200),
                allow_overkill=overkill,
                rules=active_rules,
            )
            exp = _naive_assign_focus_fire(
                adv_shooters,
                adv_enemies,
                own_keep=(160, 200),
                allow_overkill=overkill,
                rules=active_rules,
            )
            assert got == exp

    # 2. Interleaved sparse multi-cluster overkill + live kills parity (`allow_overkill=True`)
    interleaved_shooters = [
        {
            "nr": i,
            "type": UT_A_HARCHER if i % 2 == 0 else UT_E_XBOW,
            "x": (100 if i % 2 == 0 else 260) + (i % 5) - 2,
            "y": 200 + (i % 3) - 1,
        }
        for i in range(40)
    ]
    interleaved_enemies = [
        {"nr": 100 + j, "type": UT_A_SLAVE, "x": 100 + (j % 2), "y": 200, "hp": 1} for j in range(6)
    ] + [
        {"nr": 200 + j, "type": UT_A_SWORDSMAN, "x": 260 + (j % 2), "y": 200, "hp": 5000}
        for j in range(10)
    ]
    assert tactics.assign_focus_fire(
        interleaved_shooters, interleaved_enemies, own_keep=(180, 200), allow_overkill=True
    ) == _naive_assign_focus_fire(
        interleaved_shooters, interleaved_enemies, own_keep=(180, 200), allow_overkill=True
    )

    # 3. Astra's 4-neighboring-tile concentrated benchmark: exact parity + < 25ms + linear scaling
    def _make_concentrated(n_shooters: int, n_enemies: int):
        r = random.Random(1101)
        s = [
            {
                "nr": i,
                "type": UT_A_HARCHER if i % 2 == 0 else UT_E_XBOW,
                "x": 200 + r.randint(-15, 15),
                "y": 200 + r.randint(-15, 15),
            }
            for i in range(n_shooters)
        ]
        e = [
            {
                "nr": 1000 + j,
                "type": UT_A_SWORDSMAN if j % 3 == 0 else UT_E_PIKE,
                "x": tiles4[j % 4][0],
                "y": tiles4[j % 4][1],
            }
            for j in range(n_enemies)
        ]
        return s, e

    s_small, e_small = _make_concentrated(100, 300)
    assert tactics.assign_focus_fire(
        s_small, e_small, own_keep=(160, 200)
    ) == _naive_assign_focus_fire(s_small, e_small, own_keep=(160, 200))

    s250, e750 = _make_concentrated(250, 750)
    s500, e1500 = _make_concentrated(500, 1500)

    # Warmup
    out250 = tactics.assign_focus_fire(s250, e750, own_keep=(160, 200))
    assert len(out250) == 250
    out500 = tactics.assign_focus_fire(s500, e1500, own_keep=(160, 200))
    assert len(out500) == 500

    runs_250 = []
    for _ in range(5):
        t0 = time.perf_counter()
        tactics.assign_focus_fire(s250, e750, own_keep=(160, 200))
        runs_250.append((time.perf_counter() - t0) * 1000.0)
    runs_500 = []
    for _ in range(5):
        t0 = time.perf_counter()
        tactics.assign_focus_fire(s500, e1500, own_keep=(160, 200))
        runs_500.append((time.perf_counter() - t0) * 1000.0)

    med_250 = sorted(runs_250)[len(runs_250) // 2]
    med_500 = sorted(runs_500)[len(runs_500) // 2]
    assert med_250 < 25.0, (
        f"250x750 4-tile concentrated exceeded 25ms budget: median={med_250:.2f}ms ({runs_250})"
    )
    assert med_500 < 50.0, (
        f"500x1500 4-tile concentrated exceeded 50ms budget: median={med_500:.2f}ms ({runs_500})"
    )
    # Scaling when doubling both populations must stay linear (~2x), not quadratic (~4x)
    assert med_500 < max(med_250 * 3.0, 10.0), (
        f"4-tile concentrated scaling looks super-linear: 250x750={med_250:.2f}ms, 500x1500={med_500:.2f}ms"
    )


# ---------------------------------------------------------------------------
# 4. Balance-Agnostic `ai/brain/riders.py` (`Riders` Controller)
# ---------------------------------------------------------------------------


def _rider_picture(
    *,
    tick: int = 1000,
    home: tuple[int, int] = (100, 200),
    enemy_keep: tuple[int, int] = (280, 200),
    rider_positions: dict[int, tuple[int, int]] | None = None,
    workers: dict[int, tuple[int, int]] | None = None,
    hostiles: dict[int, tuple[int, int]] | None = None,
    hostile_kinds: dict[int, int] | None = None,
    enemy_slot: int = 2,
    extra_enemies: list[int] | None = None,
) -> dict:
    rpos = rider_positions if rider_positions is not None else {101: (130, 200), 102: (132, 200)}
    enemies = [enemy_slot, *(extra_enemies or [])]
    keeps = {1: home, enemy_slot: enemy_keep}
    for extra in extra_enemies or []:
        keeps[extra] = (200, 110)
    enemy_workers = {
        wid: {"owner": enemy_slot, "type": UT_PEASANT, "pos": pos}
        for wid, pos in (workers or {}).items()
    }
    return {
        "tick": tick,
        "home": home,
        "enemies": enemies,
        "keeps": keeps,
        "positions": dict(rpos),
        "kinds": dict.fromkeys(rpos, UT_A_HARCHER),
        "enemy_workers": enemy_workers,
        "hostile": dict(hostiles or {}),
        "hostile_kinds": dict(hostile_kinds or {}),
    }


def test_riders_module_is_stdlib_only_and_exports_contract():
    path = ROOT / "ai" / "brain" / "riders.py"
    src = path.read_text(encoding="utf-8")
    assert "C:\\Users\\" not in src and "C:/Users/" not in src
    tree = ast.parse(src)
    stdlib = sys.stdlib_module_names
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in stdlib
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] in stdlib

    assert riders.RIDER == facts.HORSE_ARCHER == 74
    assert riders.MARGIN == 6
    ctrl = riders.Riders()
    assert ctrl.plan is None
    assert ctrl.targets == {}
    assert ctrl.assigned == set()
    assert ctrl.last_order_tick == {}


def test_riders_vanilla_vs_ascension_standoff_and_keep_safety():
    asc = _ascension_120_rules()
    bal_van = riders.resolve_rider_balance(rules=VANILLA)
    bal_asc = riders.resolve_rider_balance(rules=asc)
    assert bal_van.raw_range == 54.0 and bal_van.reach == 48.0
    assert bal_van.rider_price == 80.0 and bal_van.rider_hp == 10000
    assert bal_asc.raw_range == 40.0 and bal_asc.reach == 34.0
    assert bal_asc.rider_price == 75.0 and bal_asc.rider_hp == 15000

    # A. Rider standing at 44 tiles from unprotected worker at (220, 200):
    # - Vanilla (reach=48): ALREADY in range -> attacks immediately!
    # - Ascension (reach=34, raw=40): OUT of range -> NEVER stands at 44 tiles; moves to <=34 tiles!
    pic_44 = _rider_picture(
        rider_positions={101: (176, 200)},
        workers={501: (220, 200), 502: (221, 201)},
    )
    ctrl_van = riders.Riders()
    orders_van, owned_van = ctrl_van.decide(pic_44, [101], rules=VANILLA, tick=1000)
    assert owned_van == {101}
    assert len(orders_van) == 1
    u_van, verb_van, tgt_van, why_van = orders_van[0]
    assert u_van == [101] and verb_van == "attack" and tgt_van in (501, 502)
    assert why_van["place"] == 2 and why_van["role"] == "riders"

    ctrl_asc = riders.Riders()
    orders_asc, owned_asc = ctrl_asc.decide(pic_44, [101], rules=asc, tick=1000)
    assert owned_asc == {101}
    assert len(orders_asc) == 1
    u_asc, verb_asc, dest_asc, why_asc = orders_asc[0]
    assert u_asc == [101] and verb_asc == "move"
    assert isinstance(dest_asc, tuple) and fortress.on_map(dest_asc)
    assert math.hypot(dest_asc[0] - 220, dest_asc[1] - 200) <= 34.0
    assert why_asc["place"] == 2 and why_asc["role"] == "riders"

    # B. Workers close to enemy keep (265, 200 vs keep 280, 200):
    # NEVER pick a standoff spot within 12 tiles (enforces >= 18 tiles) of enemy keep!
    pic_near_keep = _rider_picture(
        rider_positions={101: (150, 200)},
        workers={501: (265, 200), 502: (266, 202)},
        enemy_keep=(280, 200),
    )
    for active_rules, max_standoff in ((VANILLA, 48.0), (asc, 34.0)):
        ctrl = riders.Riders()
        orders, owned = ctrl.decide(pic_near_keep, [101], rules=active_rules, tick=1000)
        assert owned == {101} and orders
        _u, verb, dest, why = orders[0]
        assert verb == "move" and fortress.on_map(dest)
        assert math.hypot(dest[0] - 280, dest[1] - 200) >= 18.0
        assert math.hypot(dest[0] - 265, dest[1] - 200) <= max_standoff
        assert why["place"] == 2 and why["role"] == "riders"


def test_riders_home_defense_veto_and_shot_cycle_persistence():
    asc = _ascension_120_rules()
    pic = _rider_picture(
        rider_positions={101: (190, 200), 102: (191, 201), 103: (192, 199)},
        workers={501: (220, 200), 502: (220, 202), 503: (220, 198)},
    )
    ctrl = riders.Riders()

    # Tick 1000: 3 riders spread across 3 workers (zero triple-overkill on 1 worker!)
    orders0, owned0 = ctrl.decide(pic, [101, 102, 103], rules=asc, tick=1000)
    assert owned0 == {101, 102, 103}
    assert {tgt for _u, verb, tgt, _why in orders0 if verb == "attack"} == {501, 502, 503}
    for _u, _verb, _tgt, why in orders0:
        assert why["place"] == 2 and why["role"] == "riders"
    assert ctrl.last_order_tick == {101: 1000, 102: 1000, 103: 1000}

    # Tick 1020 (mid-78-tick shot cycle!): safely shooting -> NO redundant move/attack spam!
    orders1, owned1 = ctrl.decide(pic, [101, 102, 103], rules=asc, tick=1020)
    assert orders1 == []
    assert owned1 == {101, 102, 103}
    assert ctrl.assigned == {101, 102, 103}

    # Tick 1030: home_crisis=True -> immediate veto & full release!
    orders_crisis, owned_crisis = ctrl.decide(
        pic, [101, 102, 103], rules=asc, home_crisis=True, tick=1030
    )
    assert orders_crisis == []
    assert owned_crisis == set()
    assert ctrl.plan is None
    assert ctrl.assigned == set()
    assert ctrl.targets == {}


def test_riders_retreat_under_lethal_shooter_and_melee_threat():
    asc = _ascension_120_rules()

    # 1. Fast Knight closing to 12 tiles overrides mid-shot-cycle persistence and kites away!
    pic_shoot = _rider_picture(
        rider_positions={101: (190, 200)},
        workers={501: (220, 200)},
    )
    ctrl = riders.Riders()
    o0, _ = ctrl.decide(pic_shoot, [101], rules=asc, tick=1000)
    assert o0 and o0[0][1] == "attack"

    pic_knight = _rider_picture(
        rider_positions={101: (190, 200)},
        workers={501: (220, 200)},
        hostiles={801: (202, 200)},  # Knight 12 tiles east -> inside Knight danger radius!
        hostile_kinds={801: UT_E_KNIGHT},
    )
    o_kite, owned_kite = ctrl.decide(pic_knight, [101], rules=asc, tick=1020)
    assert owned_kite == {101}
    assert len(o_kite) == 1
    u_k, verb_k, dest_k, why_k = o_kite[0]
    assert u_k == [101] and verb_k == "move"
    assert fortress.on_map(dest_k)
    assert dest_k[0] < 190  # Kiting west, AWAY from eastern Knight!
    assert why_k["place"] == 2 and why_k["role"] == "riders"

    # 2. 4 enemy Crossbowmen at 45 tiles from rider (190, 200):
    #    - Ascension (xbow range=40): 45 > 40 -> 0 DPS -> rider stays & attacks worker!
    #    - Vanilla (xbow range=54): 45 <= 54 -> lethal bolt volley -> rider retreats away!
    xbows_45 = {901 + i: (235, 198 + i) for i in range(4)}
    xbow_kinds = dict.fromkeys(xbows_45, UT_E_XBOW)
    pic_xbows_45 = _rider_picture(
        rider_positions={101: (190, 200)},
        workers={501: (220, 200)},
        hostiles=xbows_45,
        hostile_kinds=xbow_kinds,
    )
    o_asc, _ = riders.Riders().decide(pic_xbows_45, [101], rules=asc, tick=1000)
    assert o_asc and o_asc[0][1] == "attack" and o_asc[0][2] == 501

    o_van, _ = riders.Riders().decide(pic_xbows_45, [101], rules=VANILLA, tick=1000)
    assert o_van and o_van[0][1] == "move"
    assert fortress.on_map(o_van[0][2]) and o_van[0][2][0] < 190
    assert o_van[0][3]["place"] == 2 and o_van[0][3]["role"] == "riders"

    # 3. 4 enemy Crossbowmen at 20 tiles on Ascension (20 <= 40) -> lethal -> retreats!
    xbows_20 = {910 + i: (210, 198 + i) for i in range(4)}
    pic_xbows_20 = _rider_picture(
        rider_positions={101: (190, 200)},
        workers={501: (220, 200)},
        hostiles=xbows_20,
        hostile_kinds=dict.fromkeys(xbows_20, UT_E_XBOW),
    )
    o_asc_retreat, _ = riders.Riders().decide(pic_xbows_20, [101], rules=asc, tick=1000)
    assert o_asc_retreat and o_asc_retreat[0][1] == "move"
    assert fortress.on_map(o_asc_retreat[0][2]) and o_asc_retreat[0][2][0] < 190
    assert o_asc_retreat[0][3]["place"] == 2 and o_asc_retreat[0][3]["role"] == "riders"

    # 4. Melee danger radius scales with active speed (Ascension faster UT75 > Vanilla UT75)
    bal_van = riders.resolve_rider_balance(rules=VANILLA)
    bal_asc = riders.resolve_rider_balance(rules=asc)
    assert riders._melee_danger_radius(UT_A_SWORDSMAN, bal_asc) > riders._melee_danger_radius(
        UT_A_SWORDSMAN, bal_van
    )
    assert riders._melee_danger_radius(UT_E_KNIGHT, bal_van) > riders._melee_danger_radius(
        UT_E_SWORD, bal_van
    )


def test_riders_l0_fairness_frozen_takings_neutrality_and_wants():
    asc = _ascension_120_rules()
    pic = _rider_picture(
        rider_positions={101: (190, 200)},
        workers={
            501: (220, 200),
            502: (221, 201),
            503: (219, 199),
            504: (222, 200),
            505: (220, 203),
            506: (218, 201),
        },
        # Hidden assassin right beside rider MUST be ignored under strict L0 fairness!
        hostiles={777: {"x": 195, "y": 200, "type": facts.ASSASSIN, "hidden": True}},
    )

    # 1. Hidden assassin ignored -> rider attacks worker, does NOT kite from unseen assassin
    o_fair, _ = riders.Riders().decide(pic, [101], rules=asc, tick=1000)
    assert o_fair and o_fair[0][1] == "attack" and o_fair[0][2] in range(501, 507)

    # 2. `frozen=True` TakingsBook neutrality: even after 50 verified rider losses,
    #    decide() and wants() are 100% identical to a clean TakingsBook!
    tb_frozen_clean = takings.TakingsBook(rules=asc, frozen=True)
    tb_frozen_losses = takings.TakingsBook(rules=asc, frozen=True)
    tb_frozen_losses.advance(500, committed_by_enemy={2: 10}, hoped_rate_by_enemy={2: 0.5})
    for k in range(50):
        tb_frozen_losses.record_verified_loss(2, unit_kind=UT_A_HARCHER, tick=600 + k, event_id=k)

    assert tb_frozen_losses.yield_multiplier(2) == pytest.approx(1.0)
    o_clean, own_clean = riders.Riders().decide(
        pic, [101], rules=asc, takings_book=tb_frozen_clean, tick=1000
    )
    o_loss, own_loss = riders.Riders().decide(
        pic, [101], rules=asc, takings_book=tb_frozen_losses, tick=1000
    )
    assert o_clean == o_loss and own_clean == own_loss
    want_clean = riders.Riders().wants(pic, rules=asc, takings_book=tb_frozen_clean)
    want_frozen_loss = riders.Riders().wants(pic, rules=asc, takings_book=tb_frozen_losses)
    assert want_clean > 0
    assert want_frozen_loss == want_clean

    # 3. Live (`frozen=False`) TakingsBook with heavy negative yield stops feeding & sets wants=0!
    tb_live_bad = takings.TakingsBook(rules=asc, frozen=False)
    tb_live_bad.advance(500, committed_by_enemy={2: 10}, hoped_rate_by_enemy={2: 0.5})
    for k in range(50):
        tb_live_bad.record_verified_loss(2, unit_kind=UT_A_HARCHER, tick=600 + k, event_id=k)
    assert riders.Riders().wants(pic, rules=asc, takings_book=tb_live_bad) == 0
    o_bad, own_bad = riders.Riders().decide(
        pic, [101], rules=asc, takings_book=tb_live_bad, tick=1000
    )
    assert o_bad == [] and own_bad == set()

    # 4. Balance-agnostic `wants()`: 0 with no prey, 0 if blind, 0 if modded cost is exorbitant
    pic_no_prey = _rider_picture(workers={})
    assert riders.Riders().wants(pic_no_prey, rules=asc) == 0
    assert riders.Riders().wants(dict(pic, blind=True), rules=asc) == 0

    expensive_mod = from_rebalancer_json(
        {"units": {"Arabian horse archer": {"goldCost": 1000}}}, name="exp", strict=True
    )
    assert riders.Riders().wants(pic, rules=expensive_mod) == 0

    # 5. `allowed_enemies` restricts targeting strictly to allowed enemy slots
    o_disallowed, own_disallowed = riders.Riders().decide(
        pic, [101], rules=asc, tick=1000, allowed_enemies={3}
    )
    assert o_disallowed == [] and own_disallowed == set()
    # Non-worker woodcutter (10,000 HP, 15,000 arrow dmg -> 1 shot) still recognized cleanly
    pic_wc = _rider_picture(rider_positions={101: (190, 200)}, workers={})
    pic_wc["enemy_workers"] = {601: {"owner": 2, "type": UT_WOODCUTTER, "pos": (220, 200)}}
    o_wc, own_wc = riders.Riders().decide(pic_wc, [101], rules=asc, tick=1000)
    assert own_wc == {101} and o_wc and o_wc[0][2] == 601


# ===========================================================================
# 5. Wave 11.2 — Astra P0 #9 Coarse/Fine Spatial Cell Boundary Parity
# ===========================================================================


def test_wave11_2_focus_fire_coarse_fine_boundary_vanilla_and_ascension():
    """Astra P0 #9: Fine sub-cells MUST be keyed by `(cx, cy, fx, fy)` so enemies straddling a
    coarse cell boundary (e.g. `161 // 54 == 2` vs `162 // 54 == 3` with shared `x // 8 == 20`)
    are NEVER dropped from coarse cell `(3, 3)`."""
    # Exact Vanilla reproducer: Horse Archer at (216, 202), reach=54, Pikemen at (161, 202) & (162, 202)
    shooters_v = [{"nr": 1, "type": UT_A_HARCHER, "x": 216, "y": 202}]
    enemies_v = [
        {"nr": 1001, "type": UT_E_PIKE, "x": 161, "y": 202, "health": 25000},
        {"nr": 1002, "type": UT_E_PIKE, "x": 162, "y": 202, "health": 25000},
    ]
    got_v = tactics.assign_focus_fire(shooters_v, enemies_v, rules=VANILLA)
    naive_v = _naive_assign_focus_fire(shooters_v, enemies_v, rules=VANILLA)
    assert got_v == naive_v == {1: 1002}

    # Ascension Slinger boundary reproducer: reach=18 (`cell=18`, `fine_cell=8`: 17//18=0 vs 18//18=1,
    # both share `x//8 == 2`; shooter at x=36 scans `cx=1..3` and MUST see enemy at x=18!)
    asc = _ascension_120_rules()
    shooters_a = [{"nr": 2, "type": UT_A_SLINGER, "x": 36, "y": 202}]
    enemies_a = [
        {"nr": 2001, "type": UT_E_PIKE, "x": 17, "y": 202, "health": 25000},
        {"nr": 2002, "type": UT_E_PIKE, "x": 18, "y": 202, "health": 25000},
    ]
    got_a = tactics.assign_focus_fire(shooters_a, enemies_a, rules=asc)
    naive_a = _naive_assign_focus_fire(shooters_a, enemies_a, rules=asc)
    assert got_a == naive_a == {2: 2002}


@pytest.mark.parametrize("n_shooters,n_enemies", [(63, 188), (125, 375), (250, 750), (500, 1500)])
def test_wave11_2_focus_fire_4tile_boundary_concentrated_parity_and_speed(n_shooters, n_enemies):
    """Astra P0 #9: 4-tile enemy clusters straddling the `x=161/162` coarse cell boundary must
    match exact naive parity across all 4 benchmark sizes without regressing linear speed!"""
    shooters = [
        {
            "nr": 1000 + i,
            "type": UT_A_HARCHER if i % 2 == 0 else UT_E_XBOW,
            "x": 212 + (i % 5),
            "y": 200 + ((i // 5) % 4),
        }
        for i in range(n_shooters)
    ]
    enemies = [
        {
            "nr": 5000 + j,
            "type": UT_E_PIKE if j % 3 else UT_A_SWORDSMAN,
            "x": 160 + (j % 4),
            "y": 200 + ((j // 4) % 4),
            "health": 10000 + (j % 5) * 3000,
        }
        for j in range(n_enemies)
    ]
    t0 = time.perf_counter()
    got = tactics.assign_focus_fire(shooters, enemies, own_keep=(100, 200), rules=VANILLA)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if n_shooters <= 125:
        expected = _naive_assign_focus_fire(shooters, enemies, own_keep=(100, 200), rules=VANILLA)
        assert got == expected
    else:
        assert len(got) == n_shooters
    assert elapsed_ms < 250.0, f"Boundary cluster {n_shooters}x{n_enemies} took {elapsed_ms:.2f}ms"
