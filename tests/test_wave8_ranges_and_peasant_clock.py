"""Wave 8A regression tests:
1. Live shooter range propagation across situation.py, army.py (_sally / _ring / _cover),
   escort.py (live standoff + rules-partitioned outcome cache), cover.py (Aim/Scene/Plain
   danger radii + 1.82x Ascension danger-area reduction + shared-Lines cache hygiene),
   tactics.py (focus-fire / horse-archer kiting / anti-projectile weave), and volley.py.
2. OpenSHC exact peasant spawn clock (`2000 -> 4000` reset cycle, housing & 24-peasant
   campfire caps, `<= 4` leave floor, live `rules.peasant_clock_skirmish`) across
   `army.ticks_per_peasant`, `economy.forecast_peasant_arrivals`, and
   `economy.solve_household_4week`.
"""

from __future__ import annotations

import math
from dataclasses import replace

import pytest
import test_brain_cover
import test_brain_escort
import test_brain_situation
from open_ground import load as load_brain
from test_brain_cover import land as cover_land
from test_brain_escort import FARM_SIDE, OWN_ARCHER
from test_brain_escort import decide as escort_decide
from test_brain_escort import seen as escort_seen
from test_brain_situation import HER_LORD, HERS, KEEPS, beside, unit, view

from ai.brain import army, economy, tactics
from ai.corpus.probe import from_rebalancer_json
from ai.corpus.schema import (
    UT_A_ARCHER,
    UT_A_FIRETHROWER,
    UT_A_HARCHER,
    UT_A_SLINGER,
    UT_A_SWORDSMAN,
    UT_E_ARCHER,
    UT_E_SPEAR,
    UT_E_XBOW,
    UT_S_BALLISTA,
    UT_S_CATAPULT,
    UT_S_FBALLISTA,
    VANILLA,
)

situation = test_brain_situation.situation
watch = situation.watch
escort = test_brain_escort.escort
cover = test_brain_cover.cover
ways = cover.ways
volley = load_brain("volley")


def _ascension_rules():
    """Synthetic Ascension-like 40-tile shooter ruleset with Ascension peasant clock."""
    base = from_rebalancer_json(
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
            "siege": {"enable_half_siege_ammo": True},
        },
        name="ascension_w8a",
    )
    asc_clock = (
        -40,
        -20,
        -10,
        -8,
        -6,
        -5,
        -4,
        -3,
        -2,
        -1,
        5,
        8,
        12,
        16,
        20,
        24,
        28,
        32,
        36,
        40,
        40,
    )
    return replace(base, peasant_clock_skirmish=asc_clock)


# ---------------------------------------------------------------------------
# 1. situation.read(): Vanilla (54) vs Ascension (40)
# ---------------------------------------------------------------------------


def test_situation_read_propagates_live_ascension_ranges_and_keep_threat():
    asc = _ascension_rules()
    asc_fight = army.fight_for_rules(asc)
    home = KEEPS[HERS]

    own_archer = unit(10, HERS, UT_A_ARCHER, *home)
    own_catapult = unit(11, HERS, UT_S_CATAPULT, *home)
    enemy_48 = unit(20, 4, UT_A_ARCHER, *beside(HERS, 48))
    enemy_36 = unit(21, 4, UT_A_ARCHER, *beside(HERS, 36))
    enemy_cat = unit(22, 4, UT_S_CATAPULT, *beside(HERS, 55))
    enemy_bal = unit(23, 4, UT_S_BALLISTA, *beside(HERS, 60))

    # A. Enemy at 48 tiles: threatens keep under Vanilla (54), NOT under Ascension (40)!
    units_48 = [HER_LORD, own_archer, own_catapult, enemy_48]
    pic_van = situation.read(view(), units_48, KEEPS, HERS)
    pic_asc_ranges = situation.read(view(), units_48, KEEPS, HERS, ranges=asc.unit_range)
    pic_asc_fight = situation.read(view(), units_48, KEEPS, HERS, fight=asc_fight)

    assert pic_van["reach"] == 54
    assert pic_asc_ranges["reach"] == 40
    assert pic_asc_fight["reach"] == 40
    assert pic_asc_ranges["reach_table"][UT_A_ARCHER] == 40
    assert pic_asc_ranges["reach_table"][UT_A_SLINGER] == 18
    assert pic_asc_ranges["reach_table"][UT_A_FIRETHROWER] == 11
    assert (
        UT_S_CATAPULT not in pic_asc_ranges["reach_table"]
    )  # engines never pollute shooter reach!
    assert pic_van["reach_table"] == situation.RANGE  # Vanilla default untouched

    # Enemy archer at 48 tiles: hits keep under Vanilla, does NOT hit keep under Ascension
    assert pic_van["shooters"] == [((home[0] + 48, home[1]), 54)]
    assert pic_asc_ranges["shooters"] == [((home[0] + 48, home[1]), 40)]
    assert pic_asc_fight["shooters"] == [((home[0] + 48, home[1]), 40)]
    assert watch.under_fire(home, pic_van["shooters"]) == 1
    assert watch.under_fire(home, pic_asc_ranges["shooters"]) == 0
    assert pic_van["bands"][0]["reaches_her"] is True
    assert pic_asc_ranges["bands"][0]["reaches_her"] is False
    assert pic_asc_fight["bands"][0]["reaches_her"] is False
    assert pic_van["foes"] == [((home[0] + 48, home[1]), 54)]
    assert pic_asc_ranges["foes"] == [((home[0] + 48, home[1]), 40)]

    # B. Enemy archer at 36 tiles: threatens keep under BOTH Vanilla and Ascension!
    units_36 = [HER_LORD, own_archer, enemy_36]
    pic_van_36 = situation.read(view(), units_36, KEEPS, HERS)
    pic_asc_36 = situation.read(view(), units_36, KEEPS, HERS, ranges=asc.unit_range)
    assert pic_van_36["bands"][0]["reaches_her"] is True
    assert pic_asc_36["bands"][0]["reaches_her"] is True
    assert watch.under_fire(home, pic_asc_36["shooters"]) == 1

    # C. Engine building reach in band["far"]: Catapult updates 75 -> 57, Ballista stays 0!
    pic_eng_van = situation.read(view(), [HER_LORD, enemy_cat, enemy_bal], KEEPS, HERS)
    pic_eng_asc = situation.read(
        view(), [HER_LORD, enemy_cat, enemy_bal], KEEPS, HERS, ranges=asc.unit_range
    )
    far_van = {nr: d for b in pic_eng_van["bands"] for nr, d in b["far"].items()}
    far_asc = {nr: d for b in pic_eng_asc["bands"] for nr, d in b["far"].items()}
    assert far_van[22] == 75 and far_asc[22] == 57
    assert far_van[23] == 0 and far_asc[23] == 0


# ---------------------------------------------------------------------------
# 2. army._sally & _ring under Ascension (40) vs Vanilla (54)
# ---------------------------------------------------------------------------


def _sally_picture(home, raider_pos, *, reach=54, rules=None, hostile_extra=None, shooters=()):
    ranged = [201, 202, 203, 204]
    band = {
        "owner": 3,
        "units": [901, 902],
        "kinds": {71: 2},
        "centre": raider_pos,
        "tiles": {901: raider_pos, 902: (raider_pos[0] + 1, raider_pos[1])},
        "far": {901: 0, 902: 0},
        "walks": False,
        "heads_for": None,
        "ticks": None,
        "at_her_keep": False,
        "reaches_her": False,
        "comes": False,
    }
    hostile = {901: raider_pos, 902: (raider_pos[0] + 1, raider_pos[1]), **(hostile_extra or {})}
    hostile_kinds = {
        901: 71,
        902: 71,
        **{nr: UT_A_ARCHER for nr in (hostile_extra or {})},
    }
    return {
        "me": 1,
        "tick": 5000,
        "home": home,
        "army": {"melee": [], "ranged": ranged, "raiders": []},
        "positions": dict.fromkeys(ranged, home),
        "kinds": dict.fromkeys(ranged, UT_A_ARCHER),
        "reach": reach,
        "shooters": list(shooters),
        "hostile": hostile,
        "hostile_kinds": hostile_kinds,
        "threats": {},
        "allies_at": {},
        "defence": {},
        "rules": rules,
    }, band


def test_army_sally_reacts_at_45_tiles_and_parks_inside_ascension_40_range():
    asc = _ascension_rules()
    home = (100, 100)
    raider_45 = (145, 100)

    # Vanilla (54): raider at 45 tiles is already inside 54-tile reach -> no sally
    c_van = army.Council()
    s_van, band_45 = _sally_picture(home, raider_45, reach=54)
    assert c_van._sally(s_van, band_45) == []

    # Ascension (40) via picture["reach"] == 40: reacts to raider at 45 tiles and parks at 30 tiles (<= 40)!
    c_asc = army.Council(rules=asc)
    s_asc, band_45 = _sally_picture(home, raider_45, reach=40, rules=asc)
    out_asc = c_asc._sally(s_asc, band_45)
    assert len(out_asc) == 1
    tile_45 = out_asc[0][1]["to"]
    assert math.dist(tile_45, raider_45) == pytest.approx(30.0, abs=1.0)
    assert math.dist(tile_45, raider_45) <= 40.0

    # Even if caller passes stale Vanilla s["reach"]=54 to Council(rules=asc), live rules override it!
    c_asc_stale = army.Council(rules=asc)
    s_stale, band_45 = _sally_picture(home, raider_45, reach=54, rules=None)
    out_stale = c_asc_stale._sally(s_stale, band_45)
    assert len(out_stale) == 1
    assert math.dist(out_stale[0][1]["to"], raider_45) <= 40.0

    # Raider at 60 tiles: Vanilla parks at 44 tiles (OUT OF RANGE on Ascension!),
    # Ascension parks at 30 tiles (strictly inside 40-tile range!).
    raider_60 = (160, 100)
    c_van_60, c_asc_60 = army.Council(), army.Council(rules=asc)
    s_van_60, b_van_60 = _sally_picture(home, raider_60, reach=54)
    s_asc_60, b_asc_60 = _sally_picture(home, raider_60, reach=40, rules=asc)
    tile_van_60 = c_van_60._sally(s_van_60, b_van_60)[0][1]["to"]
    tile_asc_60 = c_asc_60._sally(s_asc_60, b_asc_60)[0][1]["to"]
    assert math.dist(tile_van_60, raider_60) == pytest.approx(44.0, abs=1.0)
    assert math.dist(tile_asc_60, raider_60) == pytest.approx(30.0, abs=1.0)
    assert math.dist(tile_asc_60, raider_60) < 40.0

    # Flank enemy archer 48 tiles north of sally corridor: blocks Vanilla (54+6=60), NOT Ascension (40+6=46)!
    flank = {950: (115, 148)}
    s_van_flank, b_flank = _sally_picture(
        home, raider_60, reach=54, hostile_extra=flank, shooters=[((115, 148), 54)]
    )
    s_asc_flank, _ = _sally_picture(
        home, raider_60, reach=40, rules=asc, hostile_extra=flank, shooters=[((115, 148), 54)]
    )
    assert army.Council()._sally(s_van_flank, b_flank) == []
    assert len(army.Council(rules=asc)._sally(s_asc_flank, b_flank)) == 1


def test_army_ring_uses_live_ascension_reach():
    asc = _ascension_rules()
    home = (150, 150)
    archers = list(range(201, 209))
    base = {
        "tick": 1000,
        "me": 1,
        "home": home,
        "positions": dict.fromkeys(archers, home),
        "kinds": dict.fromkeys(archers, UT_A_ARCHER),
        "ground": list,
        "bands": [],
        "shooters": [],
        "hostile": {},
        "hostile_kinds": {},
        "reach": 54,
    }
    ring_van = army.Council()._ring(base, archers)
    ring_asc = army.Council(rules=asc)._ring(dict(base, rules=asc), archers)
    max_r_van = max(math.dist(t, home) for t in ring_van.values())
    max_r_asc = max(math.dist(t, home) for t in ring_asc.values())
    assert max_r_van == pytest.approx(27.0, abs=1.0)
    assert max_r_asc == pytest.approx(20.0, abs=1.0)
    assert max_r_asc < max_r_van


# ---------------------------------------------------------------------------
# 3. escort.py: Ascension standoff (30) vs Vanilla (44) & cache isolation
# ---------------------------------------------------------------------------


def test_escort_uses_live_ascension_standoff_and_never_pollutes_outcome_cache():
    asc = _ascension_rules()
    asc_fight = army.fight_for_rules(asc)

    # Vanilla (54): standoff tile is ~44 tiles from target archer
    e_van = escort.Escort()
    ((_u_van, _v_van, tile_van, *_),) = escort_decide(e_van, escort_seen())
    dist_van = math.dist(tile_van, FARM_SIDE)
    assert 40.0 < dist_van <= 54.0

    # Ascension (40) via s["fight"] AND via s["rules"]: standoff is ~30 tiles (<= 40, NOT 44!)
    for extra in ({"fight": asc_fight}, {"rules": asc}, {"reach_table": dict(asc_fight["reach"])}):
        e_asc = escort.Escort()
        ((_u_asc, _v_asc, tile_asc, *_),) = escort_decide(e_asc, escort_seen(**extra))
        dist_asc = math.dist(tile_asc, FARM_SIDE)
        assert dist_asc == pytest.approx(30.0, abs=2.0)
        assert dist_asc <= 40.0

    # Outcome cache isolation: alternating Vanilla vs modded reach queries for the exact same
    # (mine, theirs, far) MUST NEVER return stale cached results from the other ruleset!
    asym_table = {
        **escort.FIGHT,
        "reach": {**escort.FIGHT["reach"], OWN_ARCHER: 15, UT_E_ARCHER: 54},
    }
    mine_key = frozenset({(OWN_ARCHER, 10)})
    theirs_key = frozenset({(UT_E_ARCHER, 6)})
    escort._OUTCOME_CACHE.clear()
    out_van_1 = escort._outcome(mine_key, theirs_key, 50, escort.FIGHT)
    out_asym_1 = escort._outcome(mine_key, theirs_key, 50, asym_table)
    out_van_2 = escort._outcome(mine_key, theirs_key, 50, escort.FIGHT)
    out_asym_2 = escort._outcome(mine_key, theirs_key, 50, asym_table)
    assert out_van_1 == out_van_2
    assert out_asym_1 == out_asym_2
    assert out_van_1 is not None
    assert out_asym_1 is not None and out_asym_1 > out_van_1

    # Also verify Vanilla (54) vs Ascension (40) cache separation against approaching melee at far=50:
    # 6 Arab archers beat 9 Spearmen with 0 losses at 50 tiles on Vanilla (54), but LOSE (None) on Ascension (40)!
    melee_key = frozenset({(UT_E_SPEAR, 9)})
    arch_key = frozenset({(OWN_ARCHER, 6)})
    m_van_1 = escort._outcome(arch_key, melee_key, 50, escort.FIGHT)
    m_asc_1 = escort._outcome(arch_key, melee_key, 50, asc_fight)
    m_van_2 = escort._outcome(arch_key, melee_key, 50, escort.FIGHT)
    m_asc_2 = escort._outcome(arch_key, melee_key, 50, asc_fight)
    assert m_van_1 == m_van_2 == 0
    assert m_asc_1 == m_asc_2 is None

    # Council(rules=asc)._cover propagates live fight table into self.escort automatically!
    c_asc = army.Council(rules=asc)
    s_cov = escort_seen()
    s_cov["home"] = (200, 250)
    s_cov["me"] = 2
    s_cov["enemies"] = [test_brain_escort.HIS]
    s_cov["allies"] = []
    s_cov["threats"] = {}
    s_cov["bands"] = []
    s_cov["approaching_kinds"] = {}
    s_cov["home_kinds"] = {OWN_ARCHER: len(s_cov["army"]["ranged"])}
    s_cov["scene"] = lambda: object()
    prey_map = {
        nr: tile
        for nr, tile in s_cov["hostile"].items()
        if s_cov["hostile_kinds"][nr] != test_brain_escort.LORD
    }
    c_asc.strikes.squads = [test_brain_escort.squad()]
    c_asc.strikes._prey = lambda _s, _scene, _enemy: prey_map
    cov_orders = c_asc._cover(s_cov, s_cov["army"]["ranged"])
    assert cov_orders
    assert math.dist(cov_orders[0][1]["to"], FARM_SIDE) <= 40.0


# ---------------------------------------------------------------------------
# 4. cover.py: Aim / Scene / Plain danger radius & 1.82x area fix
# ---------------------------------------------------------------------------


def test_cover_scene_and_plain_respect_ascension_40_reach_and_shared_lines_cache():
    asc = _ascension_rules()
    asc_fight = army.fight_for_rules(asc)
    lines = cover_land()  # flat meadow [150..249] x [150..249]
    shooter_tile = (160, 200)
    tile_48 = (208, 200)  # distance 48: inside Vanilla (54), OUTSIDE Ascension (40)
    tile_36 = (196, 200)  # distance 36: inside BOTH Vanilla and Ascension
    spotter_48 = (208, 205)  # melee spotter so assassin at tile_48 is seen!
    spotter_36 = (196, 205)

    hostile = {1: shooter_tile, 2: spotter_48, 3: spotter_36}
    kinds = {1: UT_E_ARCHER, 2: UT_A_SWORDSMAN, 3: UT_A_SWORDSMAN}
    around = [tile_48, tile_36]

    # 1. Vanilla (54) on shared Lines + place=1: tile_48 takes fire!
    sc_van = cover.Scene(lines, hostile, kinds, [], around, place=1)
    assert sc_van.reach[UT_E_ARCHER] == 54
    assert sc_van.harm(tile_48) > 0.0
    assert sc_van.seen_by_all().harm(tile_48) > 0.0
    assert sc_van.exactly(tile_48) > 0.0
    assert 1 in sc_van.sees(tile_48)

    # 2. Ascension (40) on the SAME Lines + SAME place=1: tile_48 takes 0 fire, tile_36 still hit!
    sc_asc = cover.Scene(lines, hostile, kinds, [], around, place=1, rules=asc)
    assert sc_asc.reach[UT_E_ARCHER] == 40
    assert sc_asc.aim.reach[UT_E_ARCHER] == 40
    assert sc_asc.harm(tile_48) == 0.0
    assert sc_asc.seen_by_all().harm(tile_48) == 0.0
    assert sc_asc.exactly(tile_48) == 0.0
    assert 1 not in sc_asc.sees(tile_48)
    assert sc_asc.harm(tile_36) > 0.0
    assert sc_asc.exactly(tile_36) > 0.0

    # Verify Plain inherits Ascension 40-tile reach cleanly (both falls and exactly=True shots)
    rates = {UT_E_ARCHER: ((20, 4.0), (40, 2.5), (55, 1.5))}
    plain_asc = cover.Plain(sc_asc, rates)
    assert plain_asc.falls[ways.cell(tile_48)] == 0.0
    assert plain_asc.shots(ways.cell(tile_48), exactly=True) == {}
    assert plain_asc.falls[ways.cell(tile_36)] > 0.0
    assert plain_asc.shots(ways.cell(tile_36), exactly=True)

    # 3. Verify ~1.82x danger-area ratio (54^2 / 40^2 = 1.8225) on unclipped open ground!
    road_wide = ways.Ways()
    left, top, size = 120, 120, 140
    right, bottom = left + size - 1, top + size - 1
    rows = [f"tick 1 x0={left} y0={top} x1={right} y1={bottom}"]
    for y in range(top, bottom + 1):
        row = []
        for x in range(left, right + 1):
            steps = 0
            for d, (dx, dy) in enumerate(ways.STEPS):
                if left <= x + dx <= right and top <= y + dy <= bottom:
                    steps |= 1 << d
            row.append(f"{steps:x}:0:1:8000:8:0")
        rows.append(" ".join(row))
    road_wide.read("\n".join(rows) + "\n")
    lines_ratio = cover.Lines(road_wide)
    center_cell = ways.cell((190, 190))
    view_54 = lines_ratio.view(center_cell, 54)
    view_40 = lines_ratio.view(center_cell, 40)
    ratio = len(view_54) / len(view_40)
    assert 1.80 <= ratio <= 1.85

    # 4. Also verify fight=asc_fight and reach=... kwargs, and switching BACK to Vanilla on place=1!
    sc_fight = cover.Scene(lines, hostile, kinds, [], around, place=1, fight=asc_fight)
    assert sc_fight.seen_by_all().harm(tile_48) == 0.0
    sc_van_again = cover.Scene(lines, hostile, kinds, [], around, place=1)
    assert sc_van_again.seen_by_all().harm(tile_48) > 0.0


# ---------------------------------------------------------------------------
# 5. tactics.py & volley.py under Ascension (40) vs Vanilla (54)
# ---------------------------------------------------------------------------


def test_tactics_focus_fire_kiting_and_weave_respect_live_ascension_ranges():
    asc = _ascension_rules()
    asc_fight = army.fight_for_rules(asc)
    shooter_pos = (100, 100)
    enemy_45 = {"nr": 500, "type": UT_A_SWORDSMAN, "x": 145, "y": 100, "hp": 15000}
    enemy_36 = {"nr": 501, "type": UT_A_SWORDSMAN, "x": 136, "y": 100, "hp": 15000}
    enemy_20 = {"nr": 502, "type": UT_A_SWORDSMAN, "x": 120, "y": 100, "hp": 15000}
    enemy_12 = {"nr": 503, "type": UT_A_SWORDSMAN, "x": 112, "y": 100, "hp": 15000}
    enemy_11 = {"nr": 504, "type": UT_A_SWORDSMAN, "x": 111, "y": 100, "hp": 15000}

    # Focus-fire: 45-tile target accepted under Vanilla (54), rejected under Ascension (40)!
    assert tactics.score_focus_fire_target(shooter_pos, UT_E_XBOW, enemy_45) is not None
    assert tactics.score_focus_fire_target(shooter_pos, UT_E_XBOW, enemy_45, rules=asc) is None
    assert (
        tactics.score_focus_fire_target(shooter_pos, UT_E_XBOW, enemy_45, fight=asc_fight) is None
    )
    assert (
        tactics.score_focus_fire_target(shooter_pos, UT_E_XBOW, enemy_45, unit_ranges={23: 40})
        is None
    )
    assert tactics.score_focus_fire_target(shooter_pos, UT_E_XBOW, enemy_36, rules=asc) is not None

    # Slinger (22 Vanilla -> 18 Ascension) and Fire Thrower (11)
    assert tactics.score_focus_fire_target(shooter_pos, UT_A_SLINGER, enemy_20) is not None
    assert tactics.score_focus_fire_target(shooter_pos, UT_A_SLINGER, enemy_20, rules=asc) is None
    assert (
        tactics.score_focus_fire_target(shooter_pos, UT_A_FIRETHROWER, enemy_12, rules=asc) is None
    )
    assert (
        tactics.score_focus_fire_target(shooter_pos, UT_A_FIRETHROWER, enemy_11, rules=asc)
        is not None
    )

    # assign_focus_fire: shooter at (100,100) rejects 45-tile target under Ascension, assigns under Vanilla
    shooters = [{"nr": 10, "type": UT_A_ARCHER, "x": 100, "y": 100}]
    assert tactics.assign_focus_fire(shooters, [enemy_45]) == {10: 500}
    assert tactics.assign_focus_fire(shooters, [enemy_45], rules=asc) == {}
    assert tactics.assign_focus_fire(shooters, [enemy_45, enemy_36], rules=asc) == {10: 501}

    # Horse-archer kiting at 45 tiles: Vanilla circle-strafes, Ascension advances into 40-tile range!
    kite_van = tactics.horse_archer_kite_step(70, shooter_pos, [enemy_45])
    kite_asc = tactics.horse_archer_kite_step(70, shooter_pos, [enemy_45], rules=asc)
    assert kite_van.action == "circle_strafe"
    assert kite_asc.action == "advance_to_range"

    # Anti-projectile weave: enemy xbow 45 tiles abeam does NOT trigger weave under Ascension (40)!
    xbow_45 = [{"type": UT_E_XBOW, "x": 120, "y": 145}]
    weave_van = tactics.plan_anti_projectile_weave((100, 100), (140, 100), xbow_45)
    weave_asc = tactics.plan_anti_projectile_weave((100, 100), (140, 100), xbow_45, rules=asc)
    assert UT_E_XBOW in weave_van.active_threats
    assert weave_asc.active_threats == ()


def test_volley_respects_live_ascension_ranges():
    asc = _ascension_rules()
    asc_fight = army.fight_for_rules(asc)

    # Archer / Xbow / HA at 45 tiles: Vanilla > 0, Ascension == 0.0; at 40 tiles: both > 0!
    for kind in (UT_E_ARCHER, UT_E_XBOW, UT_A_ARCHER, UT_A_HARCHER):
        assert volley.rate(kind, 45) > 0.0
        assert volley.rate(kind, 45, rules=asc) == 0.0
        assert volley.rate(kind, 45, fight=asc_fight) == 0.0
        assert volley.rate(kind, 40, rules=asc) > 0.0

    # Slinger at 20 tiles: Vanilla > 0 (22), Ascension == 0.0 (18)
    assert volley.rate(UT_A_SLINGER, 20) > 0.0
    assert volley.rate(UT_A_SLINGER, 20, rules=asc) == 0.0
    assert volley.rate(UT_A_SLINGER, 18, rules=asc) > 0.0

    # Fire thrower at 12 tiles: 0.0 under both (11)
    assert volley.rate(UT_A_FIRETHROWER, 12) == 0.0
    assert volley.rate(UT_A_FIRETHROWER, 12, rules=asc) == 0.0
    assert volley.rate(UT_A_FIRETHROWER, 11, rules=asc) > 0.0

    # alone() & shared() ignore out-of-range Ascension shooters so they don't dilute in-range fire!
    sees_mixed = {1: (UT_E_ARCHER, 30), 2: (UT_E_ARCHER, 45)}
    solo_in_range = volley.alone({1: (UT_E_ARCHER, 30)}, 1, rules=asc)
    assert volley.alone(sees_mixed, 1, rules=asc) == pytest.approx(solo_in_range)
    assert volley.alone({2: (UT_E_ARCHER, 45)}, 1, rules=asc) == 0.0
    assert volley.shared([(sees_mixed, 1), ({2: (UT_E_ARCHER, 45)}, 1)], rules=asc) == [
        pytest.approx(solo_in_range),
        0.0,
    ]


# ---------------------------------------------------------------------------
# 6. OpenSHC Peasant Spawn Clock (`2000 -> 4000` reset, housing & campfire cap)
# ---------------------------------------------------------------------------


def _brute_force_peasant_clock(
    clk: int,
    step: int,
    ticks: int,
    pop_n: int,
    free_room: int | None,
    camp_free: int | None,
) -> tuple[int, int, int, int | None, int | None]:
    """Literal tick-by-tick OpenSHC `processPeasantSpawnAndDespawnCycle` reference oracle."""
    gained = 0
    lost = 0
    for _ in range(ticks):
        clk = max(0, min(4000, clk + step))
        if clk <= 0:
            if pop_n > 4:
                lost += 1
                pop_n -= 1
                if free_room is not None:
                    free_room += 1
                if camp_free is not None:
                    camp_free = min(24, camp_free + 1)
                clk = 2000
        elif clk >= 4000:
            can_spawn = (free_room is None or free_room > 0) and (
                camp_free is None or camp_free > 0
            )
            if can_spawn:
                gained += 1
                pop_n += 1
                if free_room is not None:
                    free_room -= 1
                if camp_free is not None:
                    camp_free -= 1
                clk = 2000
    return gained, lost, clk, free_room, camp_free


def test_army_ticks_per_peasant_matches_openshc_2000_to_4000_cycle_and_live_rules():
    asc = _ascension_rules()
    # Vanilla steady-state (reset 2000 -> 4000): 50 ticks at pop 95..100, 200 ticks at pop 50
    assert army.ticks_per_peasant(100) == 50
    assert army.ticks_per_peasant(95) == 50
    assert army.ticks_per_peasant(50) == 200
    assert army.ticks_per_peasant(55) == 167  # ceil(2000 / 12) due to clamp-and-reset
    assert army.ticks_per_peasant(49) is None

    # Explicit cold-start from clock 0 (0 -> 4000): 100 ticks at pop 100, 400 ticks at pop 50
    assert army.ticks_per_peasant(100, first_from_zero=True) == 100
    assert army.ticks_per_peasant(50, first_from_zero=True) == 400

    # Live rules.peasant_clock_skirmish (Ascension pop 50 has step +5 -> 400 ticks vs Vanilla 200!)
    assert army.ticks_per_peasant(50, rules=asc) == 400
    assert army.ticks_per_peasant(55, rules=asc) == 250  # 2000 / 8
    assert army.ticks_per_peasant(100, rules=asc) == 50
    assert army.ticks_per_peasant(49, rules=asc) is None


@pytest.mark.parametrize(
    "clk, step, ticks, pop_n, free_room, camp_free",
    [
        (2000, 40, 200, 20, None, None),
        (0, 40, 200, 20, None, None),
        (3600, 40, 200, 20, None, None),
        (4000, 40, 200, 20, 2, None),
        (2000, 12, 200, 20, None, None),  # non-dividing step
        (1750, 14, 200, 20, 5, 2),  # campfire cap hit mid-week
        (2000, 40, 200, 20, 0, 10),  # housing full -> stalls at 4000
        (2000, 40, 200, 20, 10, 0),  # 24 at campfire -> stalls at 4000
        (2000, 5, 200, 20, 10, 10),  # slow Ascension step +5 (0 arrivals in 1 week)
        (2000, -40, 200, 20, 5, 5),  # rapid despawns
        (2000, -40, 200, 6, 5, 5),  # despawns stop at pop == 4, clock stalls at 0
        (0, -8, 200, 4, 5, 5),  # already at pop 4 -> 0 despawns, stays at 0
        (500, -12, 200, 20, None, None),  # non-dividing negative step
    ],
)
def test_economy_step_peasant_clock_matches_tick_by_tick_openshc_oracle(
    clk, step, ticks, pop_n, free_room, camp_free
):
    got = economy._step_peasant_clock(clk, step, ticks, pop_n, free_room, camp_free)
    exp = _brute_force_peasant_clock(clk, step, ticks, pop_n, free_room, camp_free)
    assert got == exp


def test_economy_arrival_forecasts_respect_2000_reset_housing_campfire_and_live_rules():
    asc = _ascension_rules()

    # 1. Steady-state forecast at pop 100: 50 ticks/arrival, 4 arrivals/week (16 over 4 weeks)
    fc_steady = economy.forecast_peasant_arrivals(100, ticks=200, rules=VANILLA)
    assert fc_steady["ticks_to_next_arrival"] == 50
    assert fc_steady["ticks_per_arrival"] == 50
    assert fc_steady["arrivals"] == 4
    assert fc_steady["end_clock"] == 2000

    # 2. Cold-start from clock 0: distinguishes first arrival (100) from subsequent (50) -> 3 in week 0!
    fc_zero = economy.forecast_peasant_arrivals(100, ticks=200, rules=VANILLA, peasant_clock=0)
    assert fc_zero["ticks_to_next_arrival"] == 100
    assert fc_zero["ticks_per_arrival"] == 50
    assert fc_zero["arrivals"] == 3
    assert fc_zero["end_clock"] == 2000

    # 3. Housing cap & 24-peasant campfire cap in forecast_peasant_arrivals
    fc_camp = economy.forecast_peasant_arrivals(
        100, ticks=200, rules=VANILLA, housing_free=20, campfire_peasants=22
    )
    assert fc_camp["arrivals"] == 2
    assert fc_camp["end_clock"] == 4000  # stalls at 4000 once campfire hits 24

    fc_camp_full = economy.forecast_peasant_arrivals(
        100, ticks=200, rules=VANILLA, housing_free=20, campfire_peasants=24
    )
    assert fc_camp_full["arrivals"] == 0
    assert fc_camp_full["ticks_to_next_arrival"] is None
    assert fc_camp_full["end_clock"] == 4000

    # 4. solve_household_4week: steady-state 4/wk (16 over 4 weeks), cold-start 3+4+4+4=15,
    #    housing cap & 24-campfire cap, and live Ascension peasant_clock_skirmish!
    sol_steady = economy.solve_household_4week(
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
    assert sol_steady["ticks_to_next_arrival"] == 50
    assert sol_steady["ticks_per_arrival"] == 50
    assert sol_steady["projected_arrivals"] == 16
    assert sol_steady["weekly_populations"] == (20, 24, 28, 32)
    assert sol_steady["end_population"] == 36

    sol_cold = economy.solve_household_4week(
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
        peasant_clock=0,
    )
    assert sol_cold["ticks_to_next_arrival"] == 100
    assert sol_cold["ticks_per_arrival"] == 50
    assert sol_cold["projected_arrivals"] == 15
    assert sol_cold["weekly_populations"] == (20, 23, 27, 31)
    assert sol_cold["end_population"] == 35

    # Campfire cap (22 waiting -> only 2 more can sit at campfire before cap 24)
    sol_camp = economy.solve_household_4week(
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
        housing_free=20,
        campfire_peasants=22,
    )
    assert sol_camp["projected_arrivals"] == 2
    assert sol_camp["end_population"] == 22

    # Housing cap (housing_free=5)
    sol_housing = economy.solve_household_4week(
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
        housing_free=5,
    )
    assert sol_housing["projected_arrivals"] == 5
    assert sol_housing["end_population"] == 25

    # Live Ascension peasant_clock_skirmish at pop=5000 (step +5 vs Vanilla +10)
    sol_pop50_van = economy.solve_household_4week(
        population=20,
        current_pop=5000,
        gold=100,
        food_available=100.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=VANILLA,
        allowed_rations=(2,),
        growing=True,
        housing_free=20,
    )
    sol_pop50_asc = economy.solve_household_4week(
        population=20,
        current_pop=5000,
        gold=100,
        food_available=100.0,
        working_inns=0,
        blessed_pct=0,
        fear_level=0,
        rules=asc,
        allowed_rations=(2,),
        growing=True,
        housing_free=20,
    )
    assert sol_pop50_van["next_arrival_step"] == 10
    assert sol_pop50_van["ticks_per_arrival"] == 200
    assert sol_pop50_asc["next_arrival_step"] == 5
    assert sol_pop50_asc["ticks_per_arrival"] == 400
    assert sol_pop50_asc["projected_arrivals"] < sol_pop50_van["projected_arrivals"]


# ---------------------------------------------------------------------------
# 7. Wave 8.1 Regressions (Runtime Ranges, Means, Clock Step=0, Escort Switch)
# ---------------------------------------------------------------------------


def test_step_peasant_clock_resets_to_2000_on_neutral_step_zero():
    """Astra P2 #4: OpenSHC `processPeasantSpawnAndDespawnCycle.cpp:67-68` resets the clock
    to 2000 whenever `step == 0` on an advancing tick, preventing a premature spawn later."""
    gained, lost, clk, free_r, camp_r = economy._step_peasant_clock(
        3970, step=0, ticks=1, pop_n=20, free_room=5, camp_free=10
    )
    assert (gained, lost, clk, free_r, camp_r) == (0, 0, 2000, 5, 10)
    # Next tick with step=+40 advances from 2000 -> 2040 instead of spawning from 3970+40=4010!
    g2, l2, clk2, _, _ = economy._step_peasant_clock(
        clk, step=40, ticks=1, pop_n=20, free_room=free_r, camp_free=camp_r
    )
    assert (g2, l2, clk2) == (0, 0, 2040)
    # Zero elapsed ticks preserves the input clock untouched
    assert (
        economy._step_peasant_clock(3970, step=0, ticks=0, pop_n=20, free_room=5, camp_free=10)[2]
        == 3970
    )


def test_escort_invalidates_stale_plan_when_rules_switch_vanilla_to_ascension():
    """Astra P2 #1: An existing Escort holding a 44-tile Vanilla plan MUST immediately
    invalidate and replan inside 40 tiles when the active ruleset switches to Ascension."""
    asc = _ascension_rules()
    e = escort.Escort()

    # Tick 1 under Vanilla (reach 54): parks ~44 tiles from FARM_SIDE
    ((_u_van, _v_van, tile_van, *_),) = escort_decide(e, escort_seen(tick=100))
    assert math.dist(tile_van, FARM_SIDE) > 40.0
    assert e.plan is not None

    # Tick 2 on the SAME Escort instance under Ascension (reach 40): MUST drop stale 44-tile plan!
    ((_u_asc, _v_asc, tile_asc, *_),) = escort_decide(e, escort_seen(tick=140, rules=asc))
    dist_asc = math.dist(tile_asc, FARM_SIDE)
    assert dist_asc <= 40.0
    assert dist_asc == pytest.approx(30.0, abs=2.0)


def test_runtime_player_focus_fire_weave_and_means_use_live_ascension_rules():
    """Astra P1 #1/#2 & Opus Must-Fix #2: `Player.focus_fire_ranged`, `Player._dispatch_weave_orders`,
    `Player.dispatch_weave`, and `Player.means` MUST propagate `self.rules` / `self._live_fight()`."""
    import types

    from ai import run as run_mod

    asc = _ascension_rules()
    table = {
        code: {"mapper": 50 + idx, "b": 4, "laufzeit": idx + 1}
        for idx, code in enumerate(
            dict.fromkeys((*run_mod.PLAN, *run_mod.COMFORTS, *run_mod.SAFETY, *run_mod.STORES))
        )
    }

    def _mk(rules):
        p = run_mod.Player(lambda _c: [], table, lambda _f: "", lambda _m: None, slot=2)
        p.slot = 2
        p.home = (100, 100)
        p._set_rules(rules)
        return p

    p_van = _mk(VANILLA)
    p_asc = _mk(asc)

    # 1. Player.focus_fire_ranged at 45 tiles: Vanilla assigns {2: 3}, Ascension returns {}
    pic_ff = {
        "home": (100, 100),
        "positions": {2: (100, 100)},
        "kinds": {2: UT_A_ARCHER},
        "army": {"melee": [], "ranged": [2], "raiders": []},
        "hostile": {3: (145, 100)},
        "hostile_kinds": {3: UT_A_SWORDSMAN},
    }
    assert p_van.focus_fire_ranged(200, pic_ff, dispatch=False) == {2: 3}
    assert p_asc.focus_fire_ranged(200, pic_ff, dispatch=False) == {}

    # 2. Player._dispatch_weave_orders & Player.dispatch_weave with xbow 45 tiles abeam:
    #    Vanilla triggers weave_march; Ascension does NOT trigger weave (45 > 40)!
    weave_calls_van: list[tuple] = []
    weave_calls_asc: list[tuple] = []
    p_van.hands = types.SimpleNamespace(
        weave_march=lambda units, plan, tribe=None: weave_calls_van.append((units, plan)) or True
    )
    p_asc.hands = types.SimpleNamespace(
        weave_march=lambda units, plan, tribe=None: weave_calls_asc.append((units, plan)) or True
    )
    pic_weave = {
        "home": (100, 100),
        "positions": {10: (100, 100)},
        "hostile": {99: (120, 145)},
        "hostile_kinds": {99: UT_E_XBOW},
    }
    order = {"verb": "move", "mode": "strike", "units": [10], "to": (140, 100)}
    rem_van = p_van._dispatch_weave_orders(200, pic_weave, [order])
    rem_asc = p_asc._dispatch_weave_orders(200, pic_weave, [order])
    assert rem_van == [] and len(weave_calls_van) == 1
    assert rem_asc == [order] and len(weave_calls_asc) == 0

    _, plan_van = p_van.dispatch_weave(200, pic_weave, [10], (140, 100))
    _, plan_asc = p_asc.dispatch_weave(200, pic_weave, [10], (140, 100))
    assert UT_E_XBOW in plan_van.active_threats
    assert plan_asc.active_threats == ()

    # 2b. Tower Ballista (Vanilla 85 vs Ascension 68) at 75 tiles & Fire Ballista (54 vs 39) at 45 tiles!
    #     Merging `rules.unit_range` with `fight["reach"]` MUST preserve siege ranges on both weave paths.
    for threat_kind, dy in ((UT_S_BALLISTA, 75), (UT_S_FBALLISTA, 45)):
        weave_calls_van.clear()
        weave_calls_asc.clear()
        pic_siege_weave = {
            "home": (100, 100),
            "positions": {10: (100, 100)},
            "hostile": {99: (120, 100 + dy)},
            "hostile_kinds": {99: threat_kind},
        }
        rem_v = p_van._dispatch_weave_orders(200, pic_siege_weave, [order])
        rem_a = p_asc._dispatch_weave_orders(200, pic_siege_weave, [order])
        assert rem_v == [] and len(weave_calls_van) == 1, f"Vanilla should weave for {threat_kind}"
        assert rem_a == [order] and len(weave_calls_asc) == 0, (
            f"Ascension must NOT weave at {dy} tiles for {threat_kind}"
        )
        _, pv = p_van.dispatch_weave(200, pic_siege_weave, [10], (140, 100))
        _, pa = p_asc.dispatch_weave(200, pic_siege_weave, [10], (140, 100))
        assert threat_kind in pv.active_threats
        assert pa.active_threats == ()

    # 3. Player.means() uses active rules.peasant_clock_skirmish (Ascension pop 50 -> 400 vs Vanilla 200)
    p_van.income = lambda: 0.0
    p_asc.income = lambda: 0.0
    p_van.would_bring = lambda _p, _w: 0
    p_asc.would_bring = lambda _p, _w: 0
    view_m = {
        "tick": 200,
        "buildings": {},
        "units": {},
        "players": [{"slot": 2, "population": 10, "housing": 20, "goods": [0] * 24}],
    }
    pic_m50 = {
        "gold": 100,
        "popularity": 50,
        "population": 10,
        "housing": 20,
        "peasants": 4,
        "waiting_peasants": 4,
        "open_jobs": 0,
        "goods": {},
        "buildings": {},
        "approaching": {},
        "hostile": {},
        "home": (100, 100),
        "houses": {},
    }
    pic_m60 = {**pic_m50, "popularity": 60}
    assert p_van.means(view_m, pic_m50)["arrivals"] == 200
    assert p_asc.means(view_m, pic_m50)["arrivals"] == 400
    assert p_asc.means(view_m, pic_m60)["arrivals"] == 167
