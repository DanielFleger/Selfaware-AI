"""Wave 7B permanent regression & replay tests:
1. OpenSHC shooter range-move before attack (zero out-of-range human shooter attacks).
2. Fast `_lead_home` guard + defensive reassignment hysteresis.
3. Catapult 297 stationary `(217, 196) -> (219, 194)` livelock & UID reuse watchdog.
4. Catapult 629 ammo sync (`11->1->1->16`, `2->12->0->0`), expiry, Ascension `+10` reload & procurement.
5. Per-engine `verify-siege` (592 healthy + 629 ammo-starved + 297 stalled + Trebuchet immobility).
6. Live RAM `unit_range` decode (Vanilla vs Ascension), resource 8 alignment, custom pack scheduling,
   non-Elo `cap_margin` diagnostics, and custom UCP3 package deep verification.
"""

from __future__ import annotations

import gzip
import json
import math
import struct
from pathlib import Path
from types import SimpleNamespace

import pytest

from ai import _loader
from ai.brain import army, siege
from ai.corpus import probe as probe_mod
from ai.corpus.fingerprint import balance_fingerprint
from ai.corpus.probe import (
    ADDR_PROJECTILE_RANGES,
    DEFAULT_HOOK_SITES,
    EXPECTED_VANILLA_HOOK_PREFIXES,
    HOOK_SITE_WORDS,
    WORDS_PROJECTILE_RANGES,
    from_rebalancer_json,
    probe_live,
)
from ai.corpus.schema import (
    RT_PARTIALPITCH,
    UT_A_ARCHER,
    UT_A_FIRETHROWER,
    UT_A_HARCHER,
    UT_A_SLINGER,
    UT_E_ARCHER,
    UT_E_SPEAR,
    UT_E_XBOW,
    UT_S_BALLISTA,
    UT_S_CATAPULT,
    UT_S_FBALLISTA,
    UT_S_MANGONEL,
    UT_S_TREBUCHET,
    VANILLA,
    VANILLA_NOMINAL_RANGES,
)
from tools.league import live_batch
from tools.league.ratings import MatchOutcome
from tools.ucp_series import build_series as build_series_fn
from tools.ucp_series import validate_series as validate_series_fn

_BRAIN_DIR = Path(__file__).resolve().parent.parent / "ai" / "brain"
_ways_mod = _loader.load_file("samurai_ways", str(_BRAIN_DIR / "ways.py"))
_cover_mod = _loader.load_file("samurai_cover", str(_BRAIN_DIR / "cover.py"))


def _ascension_rules():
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
            "siege": {"enable_half_siege_ammo": True},
        },
        name="ascension_w7b",
    )


def _base_picture(
    *,
    tick: int = 12000,
    home: tuple[int, int] = (63, 192),
    enemy_keep: tuple[int, int] = (200, 340),
    melee_pos: dict[int, tuple[int, int]] | None = None,
    ranged_pos: dict[int, tuple[int, int]] | None = None,
    ranged_kinds: dict[int, int] | None = None,
    siege_pos: dict[int, tuple[int, int]] | None = None,
    siege_kinds: dict[int, int] | None = None,
    hostile: dict[int, tuple[int, int]] | None = None,
    hostile_kinds: dict[int, int] | None = None,
    enemy_forts: list[dict] | None = None,
    rules=None,
    defence: int = 8,
    lord_hp: int = 150000,
    unit_uids: dict[int, int] | None = None,
    **extra,
) -> dict:
    melee_pos = melee_pos or {nr: (60, 190) for nr in range(101, 117)}
    ranged_pos = ranged_pos or {nr: (62, 192) for nr in range(201, 219)}
    siege_pos = siege_pos or {}
    siege_kinds = siege_kinds or {nr: 39 for nr in siege_pos}
    melee_ids = sorted(melee_pos)
    ranged_ids = sorted(ranged_pos)
    siege_ids = sorted(siege_pos)
    kinds = {
        **{nr: army.ARAB_SWORDSMAN for nr in melee_ids},
        **{nr: (ranged_kinds or {}).get(nr, 23) for nr in ranged_ids},
        **siege_kinds,
    }
    positions = {**melee_pos, **ranged_pos, **siege_pos}
    hostile = dict(hostile or {999: enemy_keep})
    hostile_kinds = dict(hostile_kinds or {999: army.LORD})
    if 999 not in hostile:
        hostile[999] = enemy_keep
        hostile_kinds[999] = army.LORD
    s = {
        "tick": tick,
        "me": 1,
        "blind": False,
        "campaign_enabled": True,
        "home": home,
        "enemies": [3],
        "allies": [],
        "keeps": {1: home, 3: enemy_keep},
        "defence": {3: defence},
        "army": {"melee": melee_ids, "ranged": ranged_ids, "raiders": []},
        "positions": positions,
        "kinds": kinds,
        "own_mobile_siege": siege_ids,
        "mobile_siege_kinds": dict(siege_kinds),
        "hostile": hostile,
        "hostile_kinds": hostile_kinds,
        "enemy_lords": {3: 999},
        "lords_health": {3: lord_hp},
        "enemy_fortifications": {3: enemy_forts or []},
        "threats": {},
        "approaching": {},
        "approaching_kinds": {},
        "bands": [],
        "idle": melee_ids + ranged_ids + siege_ids,
        "goes": {},
        "at_ease": set(),
        "strolls": set(),
        "fights": {},
        "unsent": [],
        "recruits": [],
        "health": {nr: 15000 for nr in melee_ids},
        "lord_unit": None,
        "lord_guard": None,
        "home_kinds": {23: len(ranged_ids)},
        "houses": None,
        "estate": (),
        "shooters": [],
        "foes": [],
        "claimed": {},
        "guards": {},
        "guard_kinds": {},
        "allies_at_kinds": {},
        "defence_kinds": {3: {}},
        "field_kinds": {3: {}},
        "rules": rules,
    }
    if unit_uids is not None:
        s["unit_uids"] = dict(unit_uids)
    s.update(extra)
    return s


def _assert_zero_out_of_range_shooter_attacks(orders: list[dict], s: dict, council: army.Council):
    """Strict OpenSHC invariant: NO human shooter receives `attack` when hypot(unit, target) > eff_reach."""
    ranged_set = set(s["army"]["ranged"])
    positions = s["positions"]
    kinds = s["kinds"]
    hostile = s["hostile"]
    table = council._fight(s)
    for order in orders:
        if order["verb"] != "attack":
            continue
        tgt = order["target"]
        tpos = hostile.get(tgt)
        assert tpos is not None, f"Attack target {tgt} missing from hostile"
        for nr in order["units"]:
            if nr in ranged_set:
                eff = council._unit_effective_reach(s, kinds.get(nr), table)
                dist = math.hypot(positions[nr][0] - tpos[0], positions[nr][1] - tpos[1])
                assert dist <= eff + 1e-6, (
                    f"Out-of-range shooter attack! unit={nr} kind={kinds.get(nr)} "
                    f"dist={dist:.2f} > eff_reach={eff:.2f} target={tgt} reason={order['because']['reason']}"
                )


# ---------------------------------------------------------------------------
# 1. OpenSHC Shooter Range-Move Before Attack (ALL modes + Ascension diagonal)
# ---------------------------------------------------------------------------


def test_wave7b_shooter_range_move_all_campaign_modes_and_ascension_diagonals():
    """Replays real out-of-range geometry (>45-60 tiles) across harass, assault, breach,
    lord_finish_lock, escort, r_dist<=35, and Ascension 40-tile diagonal geometry."""
    asc = _ascension_rules()

    # A. Ascension diagonal geometry: shooter at (165, 305), target at (200, 340) ->
    #    chessboard distance = 35 <= 40, BUT Euclidean hypot = 49.50 > eff_reach(37.0)!
    #    OpenSHC acquireShootTarget.cpp:104-110 uses dx^2 + dy^2 > _rangeSquared -> MUST `move`!
    c_diag = army.Council(rules=asc)
    s_diag = _base_picture(
        rules=asc,
        melee_pos={nr: (195, 335) for nr in range(101, 117)},
        ranged_pos={nr: (165, 305) for nr in range(201, 219)},
        ranged_kinds={nr: UT_E_XBOW for nr in range(201, 219)},
        hostile={999: (200, 340), 950: (200, 340)},
        hostile_kinds={999: army.LORD, 950: UT_E_ARCHER},
        lord_hp=90000,  # triggers lord_finish_lock!
    )
    orders_diag = c_diag.decide(s_diag)
    _assert_zero_out_of_range_shooter_attacks(orders_diag, s_diag, c_diag)
    ranged_camp_orders = [
        o
        for o in orders_diag
        if o["because"]["reason"] == "campaign_assault"
        and any(nr in range(201, 219) for nr in o["units"])
    ]
    assert ranged_camp_orders
    assert all(o["verb"] == "move" for o in ranged_camp_orders)
    for o in ranged_camp_orders:
        wx, wy = o["to"]
        assert math.hypot(wx - 200, wy - 340) <= 37.0

    # B. Mixed in-range + out-of-range group under needs_breach: in-range shooters attack,
    #    out-of-range shooters move strictly within eff_reach!
    c_breach = army.Council(rules=asc)
    ranged_mixed = {
        **{nr: (180, 325) for nr in range(201, 210)},  # dist ~25 <= 37 (in range)
        **{nr: (140, 290) for nr in range(210, 219)},  # dist ~78 > 37 (out of range)
    }
    s_breach = _base_picture(
        rules=asc,
        melee_pos={nr: (175, 315) for nr in range(101, 117)},
        ranged_pos=ranged_mixed,
        ranged_kinds={nr: UT_E_XBOW for nr in ranged_mixed},
        hostile={999: (200, 340), 951: (195, 336)},
        hostile_kinds={999: army.LORD, 951: UT_E_XBOW},
        enemy_forts=[{"nr": 500, "type": 45, "x": 190, "y": 330, "hp": 2500}],
    )
    orders_breach = c_breach.decide(s_breach)
    _assert_zero_out_of_range_shooter_attacks(orders_breach, s_breach, c_breach)
    # Verify both move (for trailing shooters) and attack (for in-range shooters) were issued!
    ranged_verbs = {
        o["verb"]
        for o in orders_breach
        if o["because"]["reason"] == "campaign_assault"
        and any(nr in ranged_mixed for nr in o["units"])
    }
    assert "move" in ranged_verbs
    assert "attack" in ranged_verbs

    # C. Rolling artillery escort_ids mixed melee + ranged attacking an out-of-range threat:
    #    melee attack directly, out-of-range ranged move into weapon range!
    c_esc = army.Council(rules=asc)
    # Place artillery at (120, 240) out of range of fort at (200, 340), threat at (145, 265),
    # escort melee at (105, 225) and escort slinger (Ascension range 18 -> eff_reach 15) at (105, 225)
    # -> dist to (145, 265) is 56.6 > 15!
    s_esc = _base_picture(
        rules=asc,
        melee_pos={nr: (105, 225) for nr in range(101, 117)},
        ranged_pos={nr: (105, 225) for nr in range(201, 219)},
        ranged_kinds={nr: UT_A_SLINGER for nr in range(201, 219)},
        siege_pos={592: (120, 240)},
        siege_kinds={592: UT_S_CATAPULT},
        hostile={999: (200, 340), 960: (145, 265)},
        hostile_kinds={999: army.LORD, 960: UT_E_SPEAR},
        enemy_forts=[{"nr": 500, "type": 77, "x": 195, "y": 335, "hp": 2000}],
    )
    orders_esc = c_esc.decide(s_esc)
    _assert_zero_out_of_range_shooter_attacks(orders_esc, s_esc, c_esc)

    # D. Horse-archer harass mode at 60+ tiles: moves first, attacks only once inside eff_reach!
    c_har = army.Council(rules=asc)
    s_har_far = _base_picture(
        rules=asc,
        melee_pos={nr: (60, 190) for nr in range(101, 105)},
        ranged_pos={nr: (120, 250) for nr in range(201, 217)},
        ranged_kinds={
            **{nr: UT_E_XBOW for nr in range(201, 209)},
            **{nr: UT_A_HARCHER for nr in range(209, 217)},
        },
        hostile={999: (200, 340), 970: (180, 310)},  # dist from (120,250) = 84.8 > 37
        hostile_kinds={999: army.LORD, 970: UT_S_CATAPULT},
    )
    orders_har_far = c_har.decide(s_har_far)
    _assert_zero_out_of_range_shooter_attacks(orders_har_far, s_har_far, c_har)
    har_o = [o for o in orders_har_far if o["because"]["reason"] == "campaign_harass"]
    assert har_o and all(o["verb"] == "move" for o in har_o)

    # Advance horse archers inside Ascension 37-tile effective reach -> now attack 970!
    close_r_pos = dict(s_har_far["positions"])
    for nr in range(209, 217):
        close_r_pos[nr] = (160, 290)  # hypot(20, 20) = 28.3 <= 37
    s_har_in = dict(s_har_far, positions=close_r_pos, tick=12200)
    orders_har_in = c_har.decide(s_har_in)
    _assert_zero_out_of_range_shooter_attacks(orders_har_in, s_har_in, c_har)
    har_in_o = [o for o in orders_har_in if o["because"]["reason"] == "campaign_harass"]
    assert har_in_o and har_in_o[0]["verb"] == "attack" and har_in_o[0]["target"] == 970

    # E. _lost() catches idle out-of-range and absent-target shooters, while keeping in-range shooters!
    c_lost = army.Council(rules=asc)
    c_lost.pictures = 10
    c_lost.told[209] = [0, None, 0]
    assert c_lost._lost(s_har_far, 209, "attack", 970) is True  # out of range (84.8 > 37)
    assert c_lost._lost(s_har_far, 209, "attack", 9999) is True  # target absent from hostile
    assert c_lost._lost(s_har_in, 209, "attack", 970) is False  # in range (28.3 <= 37)


# ---------------------------------------------------------------------------
# 2. Fast `_lead_home` Guard & Defensive Reassignment Hysteresis
# ---------------------------------------------------------------------------


def test_wave7b_fast_lead_home_guard_and_defensive_hysteresis():
    """Verify `_way_home` checks `scene.way()` before `scene.home()`, skips `weave.corners()` on
    harm-free routes, bounds safe new searches per look, and damps non-urgent ring oscillation."""

    class CountingScene:
        def __init__(self, *, harm_straight: bool, harm_home: bool):
            self.harm_straight = harm_straight
            self.harm_home = harm_home
            self.home_calls = 0
            self.way_calls = 0
            self.at = None

        def seen_by_all(self):
            return self

        def burns(self, _tile):
            return False

        def fire_near(self, _tile, _dist):
            return False

        def harm(self, tile):
            return 10.0 if (self.harm_home and tile == (15, 10)) else 0.0

        def way(self, _kind, here, goal):
            self.way_calls += 1
            tiles = [here, (15, 10) if self.harm_straight else (12, 10), goal]
            return SimpleNamespace(tiles=tiles)

        def home(self, here, goal, _price, _at):
            self.home_calls += 1
            return [here, (15, 10) if self.harm_home else (12, 10), goal]

        def stations(self, tiles, _price, _stage):
            return [tiles[-1]]

    # 1. Safe straight way: scene.way() checked FIRST, scene.home() NEVER called!
    safe_scene = CountingScene(harm_straight=False, harm_home=False)
    res_safe = army.Council._way_home(safe_scene, 70, (10, 10), (30, 10), 201, None, True)
    assert res_safe is None
    assert safe_scene.way_calls == 1
    assert safe_scene.home_calls == 0

    # 2. Straight way under fire, detour route safe: home() called, safe detour RETURNED (NEVER discarded!),
    #    and weave.corners() skipped (no harm on detour)!
    detour_scene = CountingScene(harm_straight=True, harm_home=False)
    orig_corners = army.weave.corners
    weave_calls = []

    def _spy_corners(*args, **kwargs):
        weave_calls.append(args)
        return orig_corners(*args, **kwargs)

    army.weave.corners = _spy_corners
    try:
        # Force danger on straight way only by making harm() return >0 on (15,10) while home() returns (12,10)
        detour_scene.harm = lambda t: 10.0 if t == (15, 10) else 0.0
        res_detour = army.Council._way_home(detour_scene, 70, (10, 10), (30, 10), 201, None, True)
        assert detour_scene.way_calls == 1
        assert detour_scene.home_calls == 1
        assert res_detour is not None  # Astra P0 #1: safe detour around hazard MUST be returned!
        assert res_detour[0] == (30, 10)
        assert res_detour[1] == [(10, 10), (12, 10), (30, 10)]
        assert res_detour[2] == ((30, 10),)
        assert weave_calls == []
    finally:
        army.weave.corners = orig_corners

    # 3. _lead_home bounds new DISTINCT destinations per look (`_LEAD_HOME_MAX_NEW_GOALS=6`),
    #    processes 20+ units sharing destinations on look 1, and defers overflow distinct goals
    #    to `_pending_lead_home` so ZERO units are permanently dropped!
    c_shared = army.Council()
    shared_units = list(range(301, 325))  # 24 units sharing 2 destinations!
    c_shared.given = {nr: ("move", (100, 100) if nr < 313 else (120, 120)) for nr in shared_units}
    shared_pos = {nr: (50, 50) for nr in shared_units}

    class DangerousWayScene(CountingScene):
        def harm(self, tile):
            return 25.0 if tile == (15, 10) else 0.0

        def way(self, _kind, here, goal):
            self.way_calls += 1
            return SimpleNamespace(tiles=[here, (15, 10), goal])

        def home(self, here, goal, _price, _at):
            self.home_calls += 1
            return [here, (12, 10), goal]

    s_shared_scene = DangerousWayScene(harm_straight=True, harm_home=False)
    s_shared = {
        "positions": shared_pos,
        "kinds": dict.fromkeys(shared_units, 70),
        "scene": lambda: s_shared_scene,
    }
    c_shared._lead_home(s_shared, set(shared_units))
    # All 24 units share 2 destinations (<= 6 distinct-goal cap) -> ALL 24 routed on look 1!
    assert set(c_shared.led) == set(shared_units)
    assert not c_shared._pending_lead_home

    # Now test 10 units with 10 DISTINCT destinations (> _LEAD_HOME_MAX_NEW_GOALS=6) + 1 in active harm!
    c_distinct = army.Council()
    dist_units = list(range(401, 411))  # 10 safe units with 10 distinct goals
    harm_unit = 499
    c_distinct.given = {
        **{nr: ("move", (100 + (nr - 401) * 10, 100)) for nr in dist_units},
        harm_unit: ("move", (250, 100)),
    }
    dist_pos = {nr: (50, 50) for nr in dist_units}
    dist_pos[harm_unit] = (15, 10)  # in active harm!
    d_scene = DangerousWayScene(harm_straight=True, harm_home=False)
    s_dist = {
        "positions": dist_pos,
        "kinds": {**dict.fromkeys(dist_units, 70), harm_unit: 70},
        "scene": lambda: d_scene,
    }
    # Look 1: harm_unit + 5 distinct safe goals (total 6 distinct goals) routed; 5 overflow queued in _pending_lead_home
    c_distinct._lead_home(s_dist, set(dist_units) | {harm_unit})
    assert harm_unit in c_distinct.led
    assert len(c_distinct.led) == army._LEAD_HOME_MAX_NEW_GOALS
    assert len(c_distinct._pending_lead_home) == len(dist_units) + 1 - army._LEAD_HOME_MAX_NEW_GOALS

    # Look 2 with empty `news=set()`: ALL remaining deferred units are processed -> ZERO permanently dropped!
    c_distinct._lead_home(s_dist, set())
    assert set(c_distinct.led) == set(dist_units) | {harm_unit}
    assert not c_distinct._pending_lead_home

    # 4. Defensive reassignment hysteresis: rapid _comes flicker damps rings_home re-entry,
    #    while safety pull-back & urgent threat_at_home respond with ZERO delay!
    c_hyst = army.Council()
    archers = list(range(201, 209))
    base_s = _base_picture(
        tick=1000,
        campaign_enabled=False,
        melee_pos={101: (63, 192)},
        ranged_pos={nr: (63, 192) for nr in archers},
        ranged_kinds=dict.fromkeys(archers, UT_A_ARCHER),
        ground=list,
        reach=54,
    )
    # Tick 1000: quiet -> enters rings_home
    o1 = c_hyst.decide(base_s)
    assert any(o["because"]["reason"] == "rings_home" for o in o1)

    # Tick 1030: distant approaching band triggers _comes -> IMMEDIATE safety pull-back to guard_home!
    band_comes = [
        {
            "owner": 3,
            "units": [901, 902, 903],
            "tiles": {901: (120, 220), 902: (121, 220), 903: (122, 220)},
            "centre": (121, 220),
            "kinds": {75: 3},
            "at_her_keep": False,
            "heads_for": 1,
            "comes": True,
            "reaches_her": False,
        }
    ]
    o2 = c_hyst.decide(dict(base_s, tick=1030, bands=band_comes))
    assert any(
        o["because"]["reason"] == "guard_home" and set(archers).issubset(o["units"]) for o in o2
    )
    assert c_hyst.ring == {}

    # Tick 1060 (+30 < 120 dwell): band briefly flickers away -> damped! stays in guard_home (0 ring churn!)
    o3 = c_hyst.decide(dict(base_s, tick=1060, bands=[]))
    assert not any(o["because"]["reason"] == "rings_home" for o in o3)

    # Tick 1160 (+130 >= 120 dwell): quiet sustained -> cleanly re-expands to rings_home!
    o4 = c_hyst.decide(dict(base_s, tick=1160, bands=[]))
    assert any(o["because"]["reason"] == "rings_home" for o in o4)

    # Tick 1170: urgent threat directly at keep -> ZERO delay, melee immediately attacks!
    threat_s = dict(
        base_s,
        tick=1170,
        threats={1: [{"nr": 980, "owner": 3, "type": 75, "x": 70, "y": 195}]},
        hostile={999: (200, 340), 980: (70, 195)},
        hostile_kinds={999: army.LORD, 980: 75},
    )
    o5 = c_hyst.decide(threat_s)
    assert any(o["because"]["reason"] == "threat_at_home" for o in o5)


# ---------------------------------------------------------------------------
# 3. Catapult 297 Stationary `(217, 196) -> (219, 194)` Livelock & UID Reuse
# ---------------------------------------------------------------------------


def test_wave7b_catapult_297_livelock_uid_reuse_waypoint_rotation_and_escalation():
    """Reproduces Catapult 297 (previously Slave 71!) stuck at (217, 196) ordered to (219, 194):
    - Evicts stale Slave state on kind/UID reuse.
    - Clears `self.led` and `st.siege_waypoint` after 3 stationary looks / >=250 ticks.
    - Rotates standoff waypoint (`> 4` tiles from failed_wps, `<= fire_range - 2`).
    - Escalates & retargets next enemy fortification after 4 failed waypoints!"""
    asc = _ascension_rules()
    c = army.Council(rules=asc)

    # Step 1: Slot 297 starts as an Arabian Slave (71) with stale given/led state!
    s_slave = _base_picture(
        tick=5000,
        rules=asc,
        melee_pos={nr: (100, 180) for nr in range(101, 117)},
        ranged_pos={nr: (100, 180) for nr in range(201, 219)},
        army={
            "melee": list(range(101, 117)),
            "ranged": list(range(201, 219)),
            "raiders": [297],
        },
        unit_uids={297: 1001},
    )
    s_slave["positions"][297] = (217, 196)
    s_slave["kinds"][297] = army.SLAVE
    c.given[297] = ("burn", 888)
    c.led[297] = ((219, 194), [(217, 196), (219, 194)], ((219, 194),))
    c.decide(s_slave)
    assert c._unit_kinds[297] == army.SLAVE

    # Step 2: Slot 297 is reused as Catapult (39, uid=2002) at (217, 196) targeting forts 701 & 702!
    forts = [
        {
            "nr": 701,
            "type": 77,
            "x": 265,
            "y": 235,
            "hp": 2000,
        },  # dist ~62 > Ascension fire_range 49
        {"nr": 702, "type": 45, "x": 295, "y": 210, "hp": 3000},
    ]

    def _cat_pic(tick: int, pos: tuple[int, int] = (217, 196)):
        return _base_picture(
            tick=tick,
            rules=asc,
            home=(63, 192),
            enemy_keep=(280, 230),
            melee_pos={nr: (180, 200) for nr in range(101, 117)},
            ranged_pos={nr: (180, 200) for nr in range(201, 219)},
            siege_pos={297: pos},
            siege_kinds={297: UT_S_CATAPULT},
            enemy_forts=forts,
            unit_uids={297: 2002},
        )

    # First look as Catapult 297: stale Slave state evicted, initial standoff WP assigned
    o0 = c.decide(_cat_pic(6000))
    cat_o0 = [o for o in o0 if 297 in o["units"]]
    assert cat_o0 and cat_o0[0]["verb"] == "move"
    wp0 = cat_o0[0]["to"]
    assert 297 in c._siege_watchdog
    assert c._siege_watchdog[297]["kind"] == UT_S_CATAPULT
    assert c._siege_watchdog[297]["target_nr"] == 701
    # Pin a fake self.led route on wp0 to prove watchdog breaks the self.led exemption in _stalled!
    c.led[297] = (wp0, [(217, 196), wp0], (wp0,))

    # Simulate Catapult 297 remaining stationary at (217, 196) across 3 looks (attempts 1, 2, 3)
    wp_history = [wp0]
    t = 6050
    for _ in range(3):
        out = c.decide(_cat_pic(t))
        t += 50
        for o in out:
            if 297 in o["units"] and o["verb"] == "move":
                wp_history.append(o["to"])

    # Watchdog MUST have invalidated wp0, cleared self.led, and rotated to a NEW waypoint >4 tiles away!
    assert len(wp_history) >= 2
    wp1 = wp_history[-1]
    assert math.hypot(wp1[0] - wp0[0], wp1[1] - wp0[1]) > 4.0
    assert math.hypot(wp1[0] - 265, wp1[1] - 235) <= 47.0  # <= fire_range(49) - 2
    assert wp0 in c._siege_watchdog[297]["failed_wps"]

    # Continue failing waypoints until 4 waypoints fail on fort 701 -> escalates & retargets fort 702!
    for _ in range(15):
        c.decide(_cat_pic(t))
        t += 50
        if c._siege_watchdog[297]["target_nr"] == 702:
            break

    assert 701 in c._siege_watchdog[297]["escalated_targets"]
    assert c._siege_watchdog[297]["target_nr"] == 702
    assert c._campaign_state.last_siege_escalation is not None
    assert c._campaign_state.last_siege_escalation["unit"] == 297
    assert c._campaign_state.last_siege_escalation["target_nr"] == 701

    # Astra P1 #3a: Even though fort 701 is in `escalated_targets`, if Catapult 297 is ALREADY
    # within `fire_range` (49) of fort 701 (e.g. at (235, 215), dist=36.1 <= 49), it MUST
    # immediately `raze` 701 and clear 701 from `escalated_targets`!
    o_in_range = c.decide(_cat_pic(t + 50, pos=(235, 215)))
    raze_orders = [o for o in o_in_range if 297 in o["units"] and o["verb"] == "raze"]
    assert raze_orders and raze_orders[0]["building"] == 701
    assert 701 not in c._siege_watchdog[297]["escalated_targets"]

    # Astra P1 #3b: Escalate 701 again at (217, 196), then move >= 8 tiles away to (207, 196)
    # (still out of fire_range=49 from both 701 & 702) -> MUST clear escalated_targets & failed_wps!
    wd = c._siege_watchdog[297]
    wd["escalated_targets"].add(701)
    wd["escalated_pos"] = (217, 196)
    wd["failed_wps"] = [(220, 200)]
    c.decide(_cat_pic(t + 100, pos=(207, 196)))
    assert wd["escalated_targets"] == set()
    assert wd["failed_wps"] == []
    assert wd["escalated_pos"] is None

    # Astra P1 #3c: UID reuse via `siege_engines` `uid` (even without `unit_uids`) resets watchdog!
    wd["escalated_targets"].add(701)
    pic_se_uid = _cat_pic(t + 150, pos=(207, 196))
    pic_se_uid.pop("unit_uids", None)
    pic_se_uid["siege_engines"] = [
        {"nr": 297, "type": UT_S_CATAPULT, "stone_ammo": 10, "uid": 7777}
    ]
    c.decide(pic_se_uid)
    assert c._siege_watchdog[297]["uid"] == 7777
    assert c._siege_watchdog[297]["escalated_targets"] == set()


def _build_open_ways(x0: int, y0: int, x1: int, y1: int, *, rocks=frozenset(), burning_houses=()):
    road = _ways_mod.Ways()
    logic, height, link = road.logic, road.height, road.link
    for y in range(y0, y1 + 1):
        first, last = _ways_mod.row(y)
        lo, hi = max(first, x0), min(last, x1)
        if lo > hi:
            continue
        base = (y + 2) * _ways_mod.WIDE + 2
        for x in range(lo, hi + 1):
            c = base + x
            if (x, y) in rocks:
                logic[c] = _ways_mod.ROCK
                height[c] = 8
            else:
                logic[c] = 0x8000
                height[c] = 8
    for y in range(y0, y1 + 1):
        first, last = _ways_mod.row(y)
        lo, hi = max(first, x0), min(last, x1)
        if lo > hi:
            continue
        base = (y + 2) * _ways_mod.WIDE + 2
        for x in range(lo, hi + 1):
            c = base + x
            if logic[c] != 0x8000:
                continue
            bits = 0
            for d, off in enumerate(_ways_mod.OFF):
                if logic[c + off] == 0x8000:
                    bits |= 1 << d
            link[c] = bits
    if burning_houses:
        road.build(
            {
                "columns": ["number", "type", "x", "y", "owner", "fire"],
                "rows": [
                    [nr, kind, corner[0], corner[1], owner, 500]
                    for nr, owner, kind, corner in burning_houses
                ],
            }
        )
    road.tick = 1000
    road._rev += 1
    return road


def test_wave71_astra_p0_1_way_home_preserves_safe_detours_around_fire_and_archer():
    """Astra P0 #1 exact reproductions on real `Ways` + `cover.Scene`:
    1. `(150, 200) -> (250, 200)` with burning house at `(200, 201)` (game harm > 0, detour harm == 0)
       -> `_way_home` MUST return the safe detour (NOT `None`) without calling `weave.corners`!
    2. `(150, 200) -> (250, 200)` with enemy archer at `(200, 245)` (game harm > 0, detour harm == 0)
       -> `_way_home` MUST return the safe detour (NOT `None`) without calling `weave.corners`!"""
    orig_corners = army.weave.corners
    weave_calls = []

    def _spy_corners(*args, **kwargs):
        weave_calls.append(args)
        return orig_corners(*args, **kwargs)

    # Reproduction 1: Burning house at (200, 201)
    road_fire = _build_open_ways(130, 130, 270, 270, burning_houses=[(10, 4, 1, (200, 201))])
    sc_fire = _cover_mod.Scene(_cover_mod.Lines(road_fire), {}, {}, [], [(150, 200)], team={2})
    danger_fire = sc_fire.seen_by_all()
    game_fire = sc_fire.way(70, (150, 200), (250, 200))
    assert game_fire is not None
    assert sum(danger_fire.harm(t) for t in game_fire.tiles) > 0.0

    army.weave.corners = _spy_corners
    try:
        res_fire = army.Council._way_home(sc_fire, 70, (150, 200), (250, 200), 201, None, True)
    finally:
        army.weave.corners = orig_corners
    assert res_fire is not None, "Safe detour around burning house MUST NOT be discarded!"
    goal_f, tiles_f, turns_f = res_fire
    assert goal_f == (250, 200)
    assert sum(danger_fire.harm(t) for t in tiles_f) == 0.0
    assert len(turns_f) >= 1
    assert weave_calls == []

    # Reproduction 2: Enemy archer at (200, 245)
    road_arc = _build_open_ways(130, 130, 270, 270)
    sc_arc = _cover_mod.Scene(
        _cover_mod.Lines(road_arc),
        {901: (200, 245)},
        {901: UT_E_ARCHER},
        [(200, 245)],
        [(150, 200)],
        team={2},
    )
    danger_arc = sc_arc.seen_by_all()
    game_arc = sc_arc.way(70, (150, 200), (250, 200))
    assert game_arc is not None
    assert sum(danger_arc.harm(t) for t in game_arc.tiles) > 0.0

    weave_calls.clear()
    army.weave.corners = _spy_corners
    try:
        res_arc = army.Council._way_home(sc_arc, 70, (150, 200), (250, 200), 201, None, True)
    finally:
        army.weave.corners = orig_corners
    assert res_arc is not None, "Safe detour around enemy archer MUST NOT be discarded!"
    goal_a, tiles_a, turns_a = res_arc
    assert goal_a == (250, 200)
    assert sum(danger_arc.harm(t) for t in tiles_a) == 0.0
    assert len(turns_a) >= 1
    assert weave_calls == []


def test_wave71_astra_p2_3_snap_walkable_rejects_closed_5x5_rock_block():
    """Astra P2 #3: `_snap_walkable_tile` validates `road.way(kind, origin, cand)` so a waypoint
    inside a closed 5x5 rock block is rejected (`None`) and catapults/shooters rotate to a
    genuinely reachable tile!"""
    # Target fort at (260, 200); catapult at (160, 200); Ascension fire_range=49, siege_standoff=39
    # -> deg=0 raw standoff is (221, 200). Put a solid 5x5 rock block centered at (221, 200)!
    rocks = {(x, y) for x in range(219, 224) for y in range(198, 203)}
    road = _build_open_ways(140, 140, 280, 260, rocks=rocks)
    asc = _ascension_rules()

    s_snap = {"road": road}
    assert (
        army.Council._snap_walkable_tile(
            s_snap, (221, 200), (160, 200), (260, 200), 47.0, origin=(160, 200), kind=UT_S_CATAPULT
        )
        is None
    )

    c = army.Council(rules=asc)
    s = _base_picture(
        tick=8000,
        rules=asc,
        home=(150, 200),
        enemy_keep=(270, 200),
        melee_pos={nr: (160, 200) for nr in range(101, 117)},
        ranged_pos={nr: (160, 200) for nr in range(201, 219)},
        siege_pos={592: (160, 200)},
        siege_kinds={592: UT_S_CATAPULT},
        enemy_forts=[{"nr": 701, "type": 77, "x": 260, "y": 200, "hp": 2000}],
        road=road,
    )
    orders = c.decide(s)
    cat_moves = [o["to"] for o in orders if 592 in o["units"] and o["verb"] == "move"]
    assert cat_moves
    wp = cat_moves[0]
    assert wp not in rocks
    assert road.way(UT_S_CATAPULT, (160, 200), wp) is not None
    assert math.hypot(wp[0] - 260, wp[1] - 200) <= 47.0


def test_wave71_opus_p2_5_split_ranged_attack_hysteresis_prevents_chase_churn():
    """Opus P2 #5: Out-of-range shooters chasing a target oscillating 1-2 tiles per look over
    60 looks reuse their valid `self.given` move waypoint instead of churning 58-59 orders!"""
    asc = _ascension_rules()
    c = army.Council(rules=asc)
    ranged_ids = list(range(201, 219))
    move_orders_issued = 0
    for look in range(60):
        # Target oscillates 1-2 tiles around (200, 340) while shooters approach from (130, 270)
        tx = 200 + (look % 3) - 1
        ty = 340 + ((look // 2) % 2)
        s = _base_picture(
            tick=12000 + look * 40,
            rules=asc,
            melee_pos={nr: (195, 335) for nr in range(101, 117)},
            ranged_pos={nr: (130, 270) for nr in ranged_ids},
            ranged_kinds=dict.fromkeys(ranged_ids, UT_E_XBOW),
            hostile={999: (tx, ty), 950: (tx, ty)},
            hostile_kinds={999: army.LORD, 950: UT_E_ARCHER},
            lord_hp=90000,
            idle=[],  # actively walking toward standoff waypoint!
            goes={
                nr: c.given[nr][1]
                for nr in ranged_ids
                if nr in c.given and c.given[nr][0] == "move"
            },
        )
        orders = c.decide(s)
        _assert_zero_out_of_range_shooter_attacks(orders, s, c)
        for o in orders:
            if o["verb"] == "move" and any(nr in ranged_ids for nr in o["units"]):
                move_orders_issued += 1
    assert move_orders_issued <= 3, (
        f"Expected <= 3 move orders across 60 looks, got {move_orders_issued}"
    )


# ---------------------------------------------------------------------------
# 4. Catapult 629 Ammo Sync Reproduction (`11->1->1->16`, `2->12->0->0`)
# ---------------------------------------------------------------------------


def test_wave7b_catapult_629_ammo_sync_expiry_ascension_reload_and_uid_reuse():
    """Reproduces Catapult 629 starving at 0 ammo in Ascension (`+10` boulders/reload),
    verifies unconditional sync, pending expiry after 400 ticks, stone procurement helper,
    and UID reuse reset."""
    tracker = siege.SiegeAmmoTracker(reload_threshold=4, reload_timeout_ticks=400)

    # 1. Catapult 629 at 2 boulders, stock=11 -> queues reload, reserves 10 stone
    tracker.sync([{"nr": 629, "type": UT_S_CATAPULT, "stone_ammo": 2, "uid": 5001}], tick=1000)
    orders = tracker.plan_reloads(stone_stock=11, reserve=True, tick=1000, boulders_per_reload=10)
    assert len(orders) == 1 and orders[0].target_id == 629 and orders[0].boulders_added == 10
    assert 629 in tracker.pending_reloads
    assert tracker.pending_since[629] == 1000
    assert tracker.needs_stone_procurement(1) is False  # already pending!

    # 2. Ascension +10 reload observed: ammo jumps 2 -> 12 -> pending clears immediately!
    tracker.sync([{"nr": 629, "type": UT_S_CATAPULT, "stone_ammo": 12, "uid": 5001}], tick=1080)
    assert 629 not in tracker.pending_reloads
    assert 629 not in tracker.pending_since
    assert tracker.ammo[629] == 12

    # 3. Catapult fires down to 0 ammo while stone_stock=1 -> needs_stone_procurement() is True!
    tracker.sync([{"nr": 629, "type": UT_S_CATAPULT, "stone_ammo": 0, "uid": 5001}], tick=1500)
    assert tracker.needs_stone_procurement(1) is True
    assert tracker.plan_reloads(stone_stock=1) == []

    # 4. Stone arrives (stock=16), reload queued at tick 1600, but command is dropped/unacked!
    orders2 = tracker.plan_reloads(stone_stock=16, reserve=True, tick=1600, boulders_per_reload=10)
    assert len(orders2) == 1
    assert 629 in tracker.pending_reloads
    # At tick 1900 (+300 < 400): still pending, does NOT spam duplicate reload
    tracker.sync([{"nr": 629, "type": UT_S_CATAPULT, "stone_ammo": 0, "uid": 5001}], tick=1900)
    assert 629 in tracker.pending_reloads
    assert tracker.plan_reloads(stone_stock=16) == []
    # At tick 2000 (+400 >= 400): stale reservation EXPIRES so engine is NEVER deadlocked at 0!
    tracker.sync([{"nr": 629, "type": UT_S_CATAPULT, "stone_ammo": 0, "uid": 5001}], tick=2000)
    assert 629 not in tracker.pending_reloads
    orders3 = tracker.plan_reloads(stone_stock=16, reserve=True, tick=2000, boulders_per_reload=10)
    assert len(orders3) == 1 and orders3[0].target_id == 629

    # 5. confirm_reload supports Ascension +10 boulders
    assert tracker.confirm_reload(629, boulders=10) == 10
    assert 629 not in tracker.pending_reloads

    # 6. UID reuse on slot 629 (new uid=9999) resets stale pending reload cleanly!
    tracker.reserve_reload(629, tick=2100)
    assert 629 in tracker.pending_reloads
    tracker.sync([{"nr": 629, "type": UT_S_CATAPULT, "stone_ammo": 10, "uid": 9999}], tick=2150)
    assert 629 not in tracker.pending_reloads
    assert tracker.engine_uids[629] == 9999
    assert tracker.ammo[629] == 10


# ---------------------------------------------------------------------------
# 5. Per-Engine `verify-siege` (592 Healthy + 629 Starved + 297 Stalled)
# ---------------------------------------------------------------------------


def test_wave7b_per_engine_verify_siege_catches_629_starved_and_297_stalled(tmp_path):
    """Reproduces the live_verify_w62_ascension_siege 3-catapult signature:
    - 592: healthy (displaced 25 tiles, fired & reloaded)
    - 629: ammo-starved (fired to 0, sat at 0 for >= 10 consecutive snapshots without reload)
    - 297: reused from Slave (71) -> Catapult (39), stationary at (217, 196) for >= 10 snapshots, 0 shots
    Asserts aggregate `any_engine_checks` pass while strict per-engine checks catch BOTH 629 and 297."""
    u_cols = ["number", "owner", "type", "x", "y", "health", "state", "stone_ammo", "uid"]
    b_cols = ["number", "owner", "type", "x", "y", "health", "uid"]

    def _write_gz(path: Path, rows: list[dict]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            for r in rows:
                handle.write(json.dumps(r) + "\n")

    root = tmp_path / "w62_replay"
    mdir = root / "match_records"
    _write_gz(mdir / "asc_siege.jsonl.gz", [{"kind": "header", "match": "w62-replay", "seat": 1}])

    snaps = []
    # Snapshot 0 (tick 800): slot 297 is still a Slave (type 71, uid 100)!
    snaps.append(
        {
            "kind": "snapshot",
            "tick": 800,
            "units": {
                "columns": u_cols,
                "rows": [
                    [297, 1, 71, 60, 190, 6000, 1, 0, 100],  # Slave before UID reuse!
                    [11, 1, UT_S_BALLISTA, 70, 195, 10000, 2, 0, 200],
                ],
            },
            "buildings": {
                "columns": b_cols,
                "rows": [[50, 2, 77, 250, 220, 2000, 5001]],
            },
        }
    )

    # 15 snapshots from tick 1000..2400:
    # - 592 moves 25 tiles, spends ammo 10->2->12->8 (reloads once!)
    # - 629 moves 20 tiles, spends ammo 10->2->12->0 and sits at 0 for 12 consecutive snapshots!
    # - 297 spawns as Catapult (uid 300) at (217, 196), never moves (>0 tiles) and fires 0 shots!
    # - 599 is a Trebuchet (40) stationary at (150, 180) firing 10->4 (immobile by OpenSHC rules -> NOT stalled!)
    for i in range(15):
        tick = 1000 + i * 100
        # 592 healthy trajectory
        x592 = 100 + min(25, i * 4)
        ammo592 = [10, 8, 6, 4, 2, 12, 10, 8, 6, 4, 14, 12, 10, 8, 6][i]
        # 629 ammo-starved trajectory: fires down to 0 by i=3 and stays at 0 for 12 snapshots!
        x629 = 100 + min(20, i * 5)
        ammo629 = [10, 2, 12, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0][i]
        # 599 immobile Trebuchet firing cleanly
        ammo599 = max(2, 10 - (i // 2))
        fort_hp = max(400, 2000 - i * 100)
        snaps.append(
            {
                "kind": "snapshot",
                "tick": tick,
                "units": {
                    "columns": u_cols,
                    "rows": [
                        [592, 1, UT_S_CATAPULT, x592, 180, 20000, 2, ammo592, 301],
                        [629, 1, UT_S_CATAPULT, x629, 185, 20000, 2, ammo629, 302],
                        [297, 1, UT_S_CATAPULT, 217, 196, 20000, 1, 10, 300],
                        [599, 1, UT_S_TREBUCHET, 150, 180, 60000, 2, ammo599, 303],
                        [11, 1, UT_S_BALLISTA, 70, 195, 10000, 2, 0, 200],
                    ],
                },
                "buildings": {
                    "columns": b_cols,
                    "rows": [[50, 2, 77, 250, 220, fort_hp, 5001]],
                },
            }
        )

    _write_gz(mdir / "asc_siege.snapshots-1.jsonl.gz", snaps)
    (root / "ai_run_SiegeFortress.log").write_text("Takt 100: Alles ruhig.\n", encoding="utf-8")

    rep = live_batch.verify_siege_acceptance(mdir)
    m = rep["matches"]["w62-replay"]
    pe = m["metrics"]["per_engine"]

    # Aggregate any-engine checks saw 592 succeed, BUT strict per-engine checks FAIL!
    assert rep["any_engine_checks"]["catapult_displaced"] is True
    assert rep["any_engine_checks"]["catapult_spent_ammo"] is True
    assert rep["any_engine_checks"]["enemy_fortification_damaged"] is True
    assert rep["any_engine_checks"]["tower_ballista_manned_and_persisted"] is True
    assert rep["per_engine_all_passed"] is False
    assert rep["checks"]["no_stalled_engines"] is False
    assert rep["checks"]["no_ammo_starved_engines"] is False
    assert rep["passed"] is False
    assert m["all_siege_checks_passed"] is False

    # Individual per-engine diagnostics accurately isolate each engine!
    assert pe["592:uid301"]["movement_failed"] is False
    assert pe["592:uid301"]["ammo_starved"] is False
    assert pe["592:uid301"]["reloads_observed"] == 2

    assert pe["629:uid302"]["ammo_starved"] is True
    assert pe["629:uid302"]["reloads_observed"] == 1
    assert pe["629:uid302"]["zero_ammo_snapshots"] == 12
    assert pe["629:uid302"]["movement_failed"] is False

    assert pe["297:uid300"]["movement_failed"] is True
    assert pe["297:uid300"]["max_displacement"] == 0
    assert pe["297:uid300"]["stationary_snapshots"] == 15
    assert pe["297:uid300"]["ammo_spent"] == 0

    # Trebuchet (40) is immobile by OpenSHC rules -> NEVER falsely marked movement_failed!
    assert pe["599:uid303"]["movement_failed"] is False
    assert pe["599:uid303"]["ammo_starved"] is False

    assert m["metrics"]["stalled_engines"] == ["297:uid300"]
    assert m["metrics"]["ammo_starved_engines"] == ["629:uid302"]


def test_wave71_verify_siege_catches_post_travel_stationary_stall_297g2(tmp_path):
    """Astra P1 #1 exact fixture: Catapult 297#g2 moves 30 tiles from spawn to (217, 196),
    then sits stationary at (217, 196) for 109 consecutive snapshots with 10 ammo and 0 spent,
    alongside healthy 592 and ammo-fixed 629 -> MUST flag 297#g2 as `movement_failed=True`
    with `max_stationary_streak == 109`, include it in `stalled_engines`, and FAIL acceptance!"""
    u_cols = ["number", "owner", "type", "x", "y", "health", "state", "stone_ammo"]
    b_cols = ["number", "owner", "type", "x", "y", "health", "uid"]

    def _write_gz(path: Path, rows: list[dict]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as handle:
            for r in rows:
                handle.write(json.dumps(r) + "\n")

    root = tmp_path / "w71_297g2"
    mdir = root / "match_records"
    _write_gz(mdir / "asc_297g2.jsonl.gz", [{"kind": "header", "match": "w71-297g2", "seat": 1}])

    snaps = [
        # Snapshot 0: slot 297 starts as Slave (gen 0) then Swordsman (gen 1) -> Catapult is 297#g2!
        {
            "kind": "snapshot",
            "tick": 500,
            "units": {
                "columns": u_cols,
                "rows": [
                    [297, 1, 71, 60, 190, 6000, 1, 0],
                    [11, 1, UT_S_BALLISTA, 70, 195, 10000, 2, 0],
                ],
            },
            "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 250, 220, 2000, 5001]]},
        },
        {
            "kind": "snapshot",
            "tick": 700,
            "units": {
                "columns": u_cols,
                "rows": [
                    [297, 1, 75, 65, 190, 20000, 1, 0],
                    [11, 1, UT_S_BALLISTA, 70, 195, 10000, 2, 0],
                ],
            },
            "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 250, 220, 2000, 5001]]},
        },
    ]

    # 10 snapshots of travel (30 tiles: x=187 -> x=217) followed by 109 stationary snapshots at (217, 196)!
    total_cat_snaps = 10 + 109
    for i in range(total_cat_snaps):
        tick = 1000 + i * 50
        # 297#g2 travels 3 tiles/snap for i=0..9 (187->214), then freezes at (217, 196) for 109 snaps (i=10..118)!
        x297 = 187 + i * 3 if i < 10 else 217
        # 592 healthy: travels 30 tiles and fires + reloads cleanly (never sits at 0 ammo >= 10 snaps)
        x592 = 100 + min(30, i * 5)
        ammo592 = 10 - (i % 9)  # 10..2 cyclically (reloads back to 10)
        # 629 ammo-fixed: travels 25 tiles, fires & reloads cleanly!
        x629 = 100 + min(25, i * 5)
        ammo629 = 10 - ((i + 3) % 9)
        fort_hp = max(100, 2000 - i * 15)
        snaps.append(
            {
                "kind": "snapshot",
                "tick": tick,
                "units": {
                    "columns": u_cols,
                    "rows": [
                        [592, 1, UT_S_CATAPULT, x592, 180, 20000, 2, ammo592],
                        [629, 1, UT_S_CATAPULT, x629, 185, 20000, 2, ammo629],
                        [297, 1, UT_S_CATAPULT, x297, 196, 20000, 1, 10],
                        [11, 1, UT_S_BALLISTA, 70, 195, 10000, 2, 0],
                    ],
                },
                "buildings": {"columns": b_cols, "rows": [[50, 2, 77, 250, 220, fort_hp, 5001]]},
            }
        )

    _write_gz(mdir / "asc_297g2.snapshots-1.jsonl.gz", snaps)
    (root / "ai_run_SiegeFortress.log").write_text("Takt 100: Alles ruhig.\n", encoding="utf-8")

    rep = live_batch.verify_siege_acceptance(mdir)
    m = rep["matches"]["w71-297g2"]
    pe = m["metrics"]["per_engine"]

    assert pe["592"]["movement_failed"] is False and pe["592"]["ammo_starved"] is False
    assert pe["629"]["movement_failed"] is False and pe["629"]["ammo_starved"] is False
    assert pe["297#g2"]["max_displacement"] == 30
    assert pe["297#g2"]["ammo_spent"] == 0
    assert pe["297#g2"]["max_stationary_streak"] == 109
    assert pe["297#g2"]["movement_failed"] is True
    assert m["metrics"]["stalled_engines"] == ["297#g2"]
    assert m["metrics"]["ammo_starved_engines"] == []
    assert m["all_siege_checks_passed"] is False
    assert rep["passed"] is False


# ---------------------------------------------------------------------------
# 6. Live RAM `unit_range` Decode, Resource 8 Alignment, Custom Pack, Cap-Margin & UCP3 Deep Verify
# ---------------------------------------------------------------------------


def _rel32(op: int, src: int, dst: int) -> bytes:
    rel = (dst - (src + 5)) & 0xFFFFFFFF
    return bytes([op]) + struct.pack("<I", rel)


def _range_split_stub(archer: int, arabbow: int, harcher: int) -> bytes:
    buf = bytearray(b"\x50\x0f\xbf\x84\x37\xa2\x06\x00\x00")
    for uid, rng in ((UT_E_ARCHER, archer), (UT_A_ARCHER, arabbow), (UT_A_HARCHER, harcher)):
        buf.extend(
            b"\x83\xf8" + bytes([uid]) + b"\x75\x07\xb8" + struct.pack("<i", rng) + b"\xeb\x10"
        )
    buf.extend(b"\x58\x8b\x04\x85" + struct.pack("<I", ADDR_PROJECTILE_RANGES))
    buf.extend(b"\x90" * max(0, 96 - len(buf)))
    return bytes(buf)


def test_wave7b_live_ram_unit_range_decode_and_resource8_alignment():
    """Verifies Vanilla (75 catapult / 54 archers) vs Ascension (57 catapult / 40 archers /
    18 slingers / 11 firethrowers) RAM unit_range decoding, provenance tracking, and
    alignment of tradeable market resources (excluding internal Blank2 RT_PARTIALPITCH=8)."""
    # Resource 8 (RT_PARTIALPITCH) is excluded from market price tables (aligned with openshc_facts/balance.py)
    assert RT_PARTIALPITCH not in VANILLA.resource_buy
    assert RT_PARTIALPITCH not in VANILLA.resource_sell
    assert len(VANILLA.resource_buy) == 20
    assert len(VANILLA.resource_sell) == 20

    # Vanilla RAM snapshot (exact 1.41 table + unpatched range_split)
    van_tbl = [0] * WORDS_PROJECTILE_RANGES
    for et_idx, uids in probe_mod.ENTITY_RANGE_INDEX_TO_UNIT_IDS.items():
        van_tbl[et_idx] = VANILLA_NOMINAL_RANGES[uids[0]]
    ram_van = {
        ADDR_PROJECTILE_RANGES: struct.pack(f"<{WORDS_PROJECTILE_RANGES}i", *van_tbl),
        DEFAULT_HOOK_SITES["range_split"]: EXPECTED_VANILLA_HOOK_PREFIXES["range_split"]
        + b"\x90"
        * (HOOK_SITE_WORDS["range_split"] * 4 - len(EXPECTED_VANILLA_HOOK_PREFIXES["range_split"])),
    }
    probed_van = probe_live(
        lambda batch: {c["peek"]: ram_van[c["peek"]] for c in batch if c["peek"] in ram_van}
    )
    assert probed_van.capabilities.unit_ranges is True
    assert probed_van.field_provenance["unit_range"] == "live_ram"
    assert probed_van.unit_range[UT_S_CATAPULT] == 75
    assert probed_van.unit_range[UT_E_ARCHER] == 54
    assert probed_van.unit_range[UT_A_SLINGER] == 22
    assert probed_van.unit_range[UT_A_FIRETHROWER] == 11
    assert balance_fingerprint(probed_van) == VANILLA.balance_fingerprint
    assert probed_van.is_modded is False

    # Ascension RAM snapshot (table patched + range_split trampoline splitting bows to 40)
    asc_tbl = list(van_tbl)
    asc_tbl[2] = 57  # catapult
    asc_tbl[3] = 68  # trebuchet
    asc_tbl[4] = 54  # mangonel
    asc_tbl[7] = 40  # xbow
    asc_tbl[20] = 68  # tower ballista
    asc_tbl[33] = 18  # slinger
    asc_tbl[34] = 11  # firethrower
    asc_tbl[37] = 39  # fire ballista
    stub_addr = 0x08005000
    ram_asc = {
        ADDR_PROJECTILE_RANGES: struct.pack(f"<{WORDS_PROJECTILE_RANGES}i", *asc_tbl),
        DEFAULT_HOOK_SITES["range_split"]: _rel32(
            0xE9, DEFAULT_HOOK_SITES["range_split"], stub_addr
        )
        + b"\x90" * 11,
        stub_addr: _range_split_stub(40, 40, 40),
    }
    probed_asc = probe_live(
        lambda batch: {c["peek"]: ram_asc[c["peek"]] for c in batch if c["peek"] in ram_asc}
    )
    assert probed_asc.capabilities.unit_ranges is True
    assert probed_asc.field_provenance["unit_range"] == "live_ram"
    assert probed_asc.unit_range == {
        UT_E_ARCHER: 40,
        UT_E_XBOW: 40,
        UT_A_ARCHER: 40,
        UT_A_HARCHER: 40,
        UT_A_SLINGER: 18,
        UT_A_FIRETHROWER: 11,
        UT_S_CATAPULT: 57,
        UT_S_TREBUCHET: 68,
        UT_S_MANGONEL: 54,
        UT_S_BALLISTA: 68,
        UT_S_FBALLISTA: 39,
    }
    assert probed_asc.is_modded is True
    assert balance_fingerprint(probed_asc) != VANILLA.balance_fingerprint

    # Astra P2 #2: All-zero projectile range table MUST be rejected (even if range_split looks valid!),
    # leaving `capabilities.unit_ranges=False`, provenance `"openshc_141_base"`, and Vanilla defaults!
    zero_tbl = [0] * WORDS_PROJECTILE_RANGES
    ram_zero = {
        ADDR_PROJECTILE_RANGES: struct.pack(f"<{WORDS_PROJECTILE_RANGES}i", *zero_tbl),
        DEFAULT_HOOK_SITES["range_split"]: EXPECTED_VANILLA_HOOK_PREFIXES["range_split"]
        + b"\x90"
        * (HOOK_SITE_WORDS["range_split"] * 4 - len(EXPECTED_VANILLA_HOOK_PREFIXES["range_split"])),
    }
    probed_zero = probe_live(
        lambda batch: {c["peek"]: ram_zero[c["peek"]] for c in batch if c["peek"] in ram_zero}
    )
    assert probed_zero.capabilities.unit_ranges is False
    assert probed_zero.field_provenance["unit_range"] == "openshc_141_base"
    assert probed_zero.unit_range == VANILLA.unit_range

    # Also reject all-zero table paired with Ascension range_split trampoline (no mixed half-corrupt RAM!)
    ram_zero_tramp = {
        ADDR_PROJECTILE_RANGES: struct.pack(f"<{WORDS_PROJECTILE_RANGES}i", *zero_tbl),
        DEFAULT_HOOK_SITES["range_split"]: _rel32(
            0xE9, DEFAULT_HOOK_SITES["range_split"], stub_addr
        )
        + b"\x90" * 11,
        stub_addr: _range_split_stub(40, 40, 40),
    }
    probed_zero_tramp = probe_live(
        lambda batch: {
            c["peek"]: ram_zero_tramp[c["peek"]] for c in batch if c["peek"] in ram_zero_tramp
        }
    )
    assert probed_zero_tramp.capabilities.unit_ranges is False
    assert probed_zero_tramp.field_provenance["unit_range"] == "openshc_141_base"
    assert probed_zero_tramp.unit_range == VANILLA.unit_range


def test_wave7b_custom_pack_scheduling_non_elo_cap_margin_and_custom_plugin_deep_verify(tmp_path):
    """Verifies:
    1. Custom `ai-pack.v2` path scheduling in `live_batch.resolve_pack_path` & `build_gauntlet_schedule`.
    2. Non-Elo `cap_margin` diagnostics leave official Plackett-Luce Elo & ranks untouched.
    3. Custom personality plugins undergo full deep verification in `build_series.validate_series`."""
    # 1. Custom ai-pack.v2 path scheduling
    src_pack = json.loads(live_batch.PACK_PATHS["Sovereign"].read_text(encoding="utf-8"))
    custom_pack = dict(src_pack, id="custom_khan", name="Custom Khan", lobby_slot="rat")
    custom_pack_path = tmp_path / "custom_khan_pack.json"
    custom_pack_path.write_text(json.dumps(custom_pack, indent=2), encoding="utf-8")

    label, resolved = live_batch.resolve_pack_path(custom_pack_path)
    assert label == "Custom Khan"
    assert resolved == custom_pack_path.resolve()

    sched = live_batch.build_gauntlet_schedule(
        "ascension", stages=("S1_1v3_Diverse_2k",), pack=custom_pack_path
    )
    assert len(sched) == 1
    assert sched[0]["personality"] == "Custom Khan"
    assert Path(sched[0]["pack_path"]) == custom_pack_path.resolve()

    with pytest.raises(ValueError):
        live_batch.resolve_pack_path(tmp_path / "nonexistent_pack.json")

    # 2. Non-Elo cap_margin diagnostics vs official Plackett-Luce Elo
    snap_cap = {
        "tick": 24000,
        "game_over": 0,
        "players": [
            {
                "slot": 2,
                "alive": 1,
                "lord_killed_by": 0,
                "lord_hp": 145000,
                "population": 120,
                "housing": 140,
                "popularity": 95,
                "army": 60,
                "goods": [0] * 14 + [4500] + [0] * 9,
            },
            {
                "slot": 3,
                "alive": 1,
                "lord_killed_by": 0,
                "lord_hp": 70000,
                "population": 55,
                "housing": 64,
                "popularity": 60,
                "army": 18,
                "goods": [0] * 14 + [400] + [0] * 9,
            },
        ],
        "units": {"2:75": 35, "2:23": 25, "3:75": 10, "3:23": 8},
        "buildings": {"2:3": 12, "3:3": 4},
    }
    seat_asgn = [
        {"slot": 2, "corner": 0, "team": 1, "agent_id": "SamurAI"},
        {"slot": 3, "corner": 1, "team": 2, "agent_id": "Sovereign"},
    ]
    cap_diag = live_batch.compute_cap_margin_diagnostics(snap_cap, seat_asgn)
    assert cap_diag["non_elo_diagnostic"] is True
    assert cap_diag["lord_hp_by_seat"] == {"2": 145000, "3": 70000}
    assert cap_diag["army_value_by_seat"]["2"] > cap_diag["army_value_by_seat"]["3"]
    assert cap_diag["economy_score_by_seat"]["2"] > cap_diag["economy_score_by_seat"]["3"]
    assert cap_diag["diagnostic_leader"] == "SamurAI"
    assert cap_diag["diagnostic_margin"] > 0.0

    # Verify official Elo ratings with cap_margin attached to a tick_cap draw are IDENTICAL
    # to ratings without cap_margin (ranks remain draw (1, 1)!)
    specs_1v1 = live_batch.build_league_schedule("vanilla", modes=("1v1",))[:2]

    def _make_outcomes(with_cap_margin: bool):
        outs = []
        for idx, sp in enumerate(specs_1v1):
            meta = {
                "provenance": "live",
                "seed": sp.seed,
                "artifact_digest": f"art-{idx}",
                "observation_digest": f"obs-{idx}",
                "tick1_observation_digest": f"t1-{idx}",
            }
            if with_cap_margin:
                meta["cap_margin"] = cap_diag
            outs.append(
                MatchOutcome(
                    match_id=sp.match_id,
                    block_id=sp.block_id,
                    parent_block_id=sp.effective_parent_block_id,
                    mode="1v1",
                    balance="vanilla",
                    start_gold=sp.start_gold,
                    map_name=sp.map_name,
                    split=sp.split,
                    teams=((sp.seats[0].agent_id,), (sp.seats[1].agent_id,)),
                    ranks=(1, 1),
                    duration_ticks=24000,
                    status="tick_cap",
                    metadata=meta,
                )
            )
        return outs

    r_without = live_batch.compute_governed_ratings(
        _make_outcomes(False), expected_schedule=specs_1v1, n_resamples=50
    )
    r_with = live_batch.compute_governed_ratings(
        _make_outcomes(True), expected_schedule=specs_1v1, n_resamples=50
    )
    assert r_with["ratings"] == r_without["ratings"]

    # 3. Custom UCP3 personality plugin deep verification in build_series.validate_series
    series_out = tmp_path / "ucp_series_custom"
    res = build_series_fn(series_out, extra_packs=(custom_pack_path,))
    assert res.total_extensions == 12  # 11 built-ins + 1 custom plugin
    rep_ok = validate_series_fn(series_out)
    assert rep_ok.ok is True, rep_ok.errors

    # Corrupt custom plugin's meta.json (switched.aiv=False) -> deep verification MUST catch it!
    custom_meta = (
        series_out
        / "plugins"
        / "Selfaware-AI-CustomKhan-1.0.0"
        / "resources"
        / "ai"
        / "CustomKhan"
        / "meta.json"
    )
    meta_obj = json.loads(custom_meta.read_text(encoding="utf-8"))
    meta_obj["switched"]["aiv"] = False
    custom_meta.write_text(json.dumps(meta_obj, indent=2), encoding="utf-8")
    rep_bad_meta = validate_series_fn(series_out)
    assert rep_bad_meta.ok is False
    assert any("Selfaware-AI-CustomKhan/meta.json" in err for err in rep_bad_meta.errors)

    # Restore meta.json and corrupt custom plugin's ai.json lobby_slot to collide with SamurAI ('abbot')!
    meta_obj["switched"]["aiv"] = True
    custom_meta.write_text(json.dumps(meta_obj, indent=2), encoding="utf-8")
    custom_ai_json = custom_meta.parent / "ai.json"
    ai_obj = json.loads(custom_ai_json.read_text(encoding="utf-8"))
    ai_obj["lobby_slot"] = "abbot"
    custom_ai_json.write_text(json.dumps(ai_obj, indent=2), encoding="utf-8")
    rep_collision = validate_series_fn(series_out)
    assert rep_collision.ok is False
    assert any("lobby_slot collision" in err for err in rep_collision.errors)


def test_wave72_lead_home_aging_prevents_burning_bottleneck_starvation(monkeypatch):
    """Astra P0 (2e720be): 7 distinct destinations where units 1-6 cross a burning bottleneck
    (unavoidable harm 67 on every look) and unit 7 has direct harm 234 with an available zero-harm
    detour. Across consecutive looks with empty `news`, unit 7 MUST be routed on look 2 instead of
    starving for 40 looks."""
    monkeypatch.setattr(army.weave, "corners", lambda _d, tiles, _side: [tiles[-1]])

    class _FakeGameWay:
        def __init__(self, tiles):
            self.tiles = tiles

    class _BottleneckScene:
        at = None

        def __init__(self):
            self.routed_units = []

        def seen_by_all(self):
            return self

        def fire_near(self, _pt, _r):
            return False

        def burns(self, tile):
            # Bottleneck tiles (200, 100..105) stay burning across every look
            return tile[0] == 200 and 100 <= tile[1] <= 105

        def harm(self, tile):
            if self.burns(tile):
                return 67.0
            if tile == (200, 200):
                return 234.0
            return 0.0

        def way(self, _kind, start, goal):
            if start[1] == 200:
                return _FakeGameWay([start, (200, 200), goal])
            return _FakeGameWay([start, (200, start[1]), goal])

        def home(self, start, goal, _price, _harm=None):
            if start[1] == 200:
                # Unit 7 gets a clean zero-harm detour
                return [start, (200, 210), goal]
            # Units 1-6 cross the unavoidable burning bottleneck
            return [start, (200, start[1]), goal]

        def stations(self, tiles, _price, _stage):
            return [tiles[-1]]

    c = army.Council()
    scene_obj = _BottleneckScene()
    positions = {}
    kinds = {}
    for idx in range(1, 7):
        y = 99 + idx  # 100..105
        positions[idx] = (150, y)
        kinds[idx] = 24
        c.given[idx] = ("move", (250, y))
    positions[7] = (150, 200)
    kinds[7] = 24
    c.given[7] = ("move", (250, 200))

    s = {
        "positions": positions,
        "kinds": kinds,
        "scene": lambda: scene_obj,
    }

    # Look 1: news has all 7 units; units 1-6 take the 6 distinct-goal slots, unit 7 defers (age=1).
    c._lead_home(s, set(range(1, 8)))
    assert 7 not in c.led
    assert c._pending_lead_home.get(7) == 1

    # Look 2 (empty news!): aging puts unit 7 FIRST -> unit 7 MUST get its zero-harm detour!
    c._lead_home(s, set())
    assert 7 in c.led
    assert c.led[7][1] == [(150, 200), (200, 210), (250, 200)]
    assert 7 not in c._pending_lead_home

    # Subsequent looks keep unit 7 on its clean detour and rotate units 1-6 fairly without starvation.
    for _ in range(5):
        c._lead_home(s, set())
        assert 7 in c.led
        assert set(c.led).issuperset(set(range(1, 8)))

    # Astra P0 variation (3eb7fb3): 6 sustained `fire_near=True` burning-bottleneck destinations
    # MUST NOT starve 1..5 non-harm deferred destinations across priority classes!
    class _FireNearBottleneckScene(_BottleneckScene):
        def fire_near(self, pt, _r):
            # Units 1-6 start near fire; units 7..11 do NOT!
            return pt[0] == 170

    c2 = army.Council()
    s2_scene = _FireNearBottleneckScene()
    pos2 = {}
    kinds2 = {}
    for idx in range(1, 7):
        y = 193 + idx
        pos2[idx] = (170, y)
        kinds2[idx] = 24
        c2.given[idx] = ("move", (250, y))
    # 5 distinct non-harm destinations (units 7..11) competing against 6 sustained fire_near goals
    for idx in range(7, 12):
        y = 200 + (idx - 7) * 5
        pos2[idx] = (150, y)
        kinds2[idx] = 24
        c2.given[idx] = ("move", (250, y))

    # Override burns/harm/way/home for y in 194..199 (bottleneck) and y in 200..220 (detourable)
    s2_scene.burns = lambda tile: tile[0] == 200 and 194 <= tile[1] <= 199
    s2_scene.harm = lambda tile: (
        67.0
        if (tile[0] == 200 and 194 <= tile[1] <= 199)
        else (234.0 if (tile[0] == 200 and 200 <= tile[1] <= 220) else 0.0)
    )
    s2_scene.way = lambda _k, st, g: _FakeGameWay([st, (200, st[1]), g])
    s2_scene.home = lambda st, g, _p, _h=None: (
        [st, (200, st[1] + 25), g] if st[1] >= 200 else [st, (200, st[1]), g]
    )

    s2 = {"positions": pos2, "kinds": kinds2, "scene": lambda: s2_scene}
    # Look 1: all 6 fire_near units + 2 guaranteed non-harm units (7, 8) routed immediately!
    c2._lead_home(s2, set(range(1, 12)))
    assert {1, 2, 3, 4, 5, 6, 7, 8}.issubset(c2.led)
    assert set(c2._pending_lead_home) == {9, 10, 11}
    # Look 2 (empty news): units 9, 10 routed; Look 3: unit 11 routed -> ZERO starvation!
    c2._lead_home(s2, set())
    assert {9, 10}.issubset(c2.led)
    assert set(c2._pending_lead_home) == {11}
    c2._lead_home(s2, set())
    assert set(range(1, 12)).issubset(c2.led)
    assert not c2._pending_lead_home
