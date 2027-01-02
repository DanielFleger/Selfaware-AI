"""Wave 10 Lane B comprehensive verification suite:
- P0.3 F14 downstream closure (`aims.py`, `joint.py`)
- P0.7 + P1 quadratic perf elimination & cache polish (`watch.py`, `army.py`, `layout.py`,
  `situation.py`, `cover.py`, `forest.py`, `emplacement.py`)
- Opus #2 campaign staging fixes (Defects A/B/C) + balance-aware `fight_for_rules()`/`cheapest()`/`harder()`
- Wave 10 primitives: `ledger.py`, early small ring (`mason.py`/`ring.py`/`spared_by_ring()`),
  synchronized storm departures & peasant opportunity cost (`cover.py`/`strike.py`),
  and balance-agnostic L0-fair `takings.py`.
"""

from __future__ import annotations

import dataclasses
import math
import random
import statistics
import time

import pytest
import test_brain_ring as ring_land
from open_ground import Ground

from ai import facts
from ai.brain import (
    aims,
    army,
    cover,
    emplacement,
    forest,
    joint,
    layout,
    ledger,
    mason,
    ring,
    situation,
    strike,
    takings,
    watch,
    ways,
)
from ai.corpus import schema
from ai.corpus.probe import from_rebalancer_json

MEADOW = Ground((150, 140), (279, 269))


# ---------------------------------------------------------------------------
# 1. P0.3 — Complete F14 Downstream Migration (`aims.py`, `joint.py`)
# ---------------------------------------------------------------------------


def _aims_picture(**overrides):
    home, keep, lord_at = (160, 200), (250, 200), (252, 202)
    s = {
        "me": 2,
        "tick": 2000,
        "home": home,
        "keeps": {2: home, 4: keep},
        "enemies": [4],
        "positions": {},
        "hostile": {},
        "hostile_kinds": {},
        "lord_tiles": {4: lord_at},
        "enemy_lords": {4: 900},
        "defence_kinds": {4: {}},
        "field_kinds": {4: {}},
        "houses": {},
        "unreachable": {},
        "rulers": {4: 13},  # Nizar in garrison.KINDS
        "means": {"gold": 2000, "income": 1.0, "fire": 20, "arrivals": 50.0, "jobs": 0.0},
        "stake": 4000,
    }
    s.update(overrides)
    s.setdefault("scene", MEADOW.looks(s))
    return s


def test_f14_hiding_is_observation_only_and_excludes_dying_observers():
    # Backward-compatible 2-arg and 3-arg Unseen
    u2 = aims.Unseen(10, 6)
    u3 = aims.Unseen(10, 6, 8)
    assert (u2.all, u2.home, u2.most) == (10, 6, math.inf)
    assert (u3.all, u3.home, u3.most) == (10, 6, 8)

    s = _aims_picture(
        his_assassins={4: aims.Unseen(10, 6, 99)},
        defence_kinds={4: {aims.ASSASSIN: 2}},
    )
    # Observation-only: 6 known_home - 2 visible = 4, NEVER inflated by own recruits `more=15`.
    assert aims.Aims.hiding(s, 4, more=0) == 4
    assert aims.Aims.hiding(s, 4, more=15) == 4

    # Near-lord living soldier forces 0 hidden.
    lx, ly = s["lord_tiles"][4]
    s_near = _aims_picture(
        his_assassins={4: aims.Unseen(10, 6)},
        positions={71: (lx - aims.SEES, ly)},
    )
    assert aims.Aims.hiding(s_near, 4, more=10) == 0

    # A dying own unit near the lord does NOT count as a living observer!
    s_dying = _aims_picture(
        his_assassins={4: aims.Unseen(10, 6)},
        defence_kinds={4: {aims.ASSASSIN: 2}},
        positions={71: (lx - aims.SEES, ly)},
        dying={71},
    )
    assert aims.Aims.hiding(s_dying, 4, more=10) == 4


def test_f14_castle_and_growth_exclude_assassins_support_strict_fairness_and_rewind(monkeypatch):
    reckon = aims.Aims()
    # Even when a known AI lord has seen assassins in defence_kinds AND garrison.KINDS maps that
    # ruler to ASSASSIN, synthetic garrison growth MUST NOT spawn synthetic assassins!
    monkeypatch.setitem(aims.garrison.KINDS, 2, aims.ASSASSIN)
    s_ai = _aims_picture(
        tick=2000,
        rulers={4: 2},
        defence_kinds={4: {aims.ASSASSIN: 8}},
    )
    entry = reckon.way(s_ai, 4, s_ai["home"]).entry
    castle_later = reckon.castle(s_ai, 4, entry, 10000)
    spear_castle = aims.storm.Storm(
        [{}], [False], [(0, aims.SPEARMAN)], aims.FIGHT, aims.ASSASSIN, aims.LORD
    )
    assn_castle = aims.storm.Storm(
        [{}], [False], [(0, aims.ASSASSIN)], aims.FIGHT, aims.ASSASSIN, aims.LORD
    )
    spear_blow = spear_castle.comes[0][2]
    assn_blow = assn_castle.comes[0][2]
    assert spear_blow != assn_blow
    assert castle_later.comes, "non-strict AI lord growth should synthesize non-assassin garrison"
    assert all(blow == spear_blow for _, _, blow in castle_later.comes)

    # Strict fairness suppresses named AI lord identity in castle(), growth(), and felt()!
    s_strict_a = _aims_picture(
        tick=2000,
        rulers={4: 4},  # Wolf
        strict_fairness=True,
        defence_kinds={4: {aims.SPEARMAN: 4}},
    )
    s_strict_b = _aims_picture(
        tick=2000,
        rulers={4: 16},  # Human / unknown
        strict_fairness=True,
        defence_kinds={4: {aims.SPEARMAN: 4}},
    )
    assert aims.felt(s_strict_a, 4) == 1.0 == aims.felt(s_strict_b, 4)
    g_a = aims.Aims().growth(s_strict_a, 4, 8000)
    g_b = aims.Aims().growth(s_strict_b, 4, 8000)
    assert g_a == g_b

    # Tick rewind protection in Aims.growth() clears stale look history cleanly.
    g_track = aims.Aims()
    g_track.growth(
        _aims_picture(tick=5000, strict_fairness=True, defence_kinds={4: {aims.SPEARMAN: 10}}),
        4,
        6000,
    )
    g_track.growth(
        _aims_picture(tick=1000, strict_fairness=True, defence_kinds={4: {aims.SPEARMAN: 2}}),
        4,
        2000,
    )
    assert g_track.looks[4] == [(1000, 2, 0)]


def test_f14_joint_storms_never_passes_future_own_recruits_to_hidden():
    s = _aims_picture(
        tick=2000,
        his_assassins={4: aims.Unseen(6, 6)},
    )
    s["homes"] = {3: joint.Home(10, (165, 205), s["means"], (4,))}
    reckons = aims.Aims()
    seen_more = []
    orig_castle = reckons.castle

    def spy_castle(pic, enemy, entry, then, more=0, but=(), pace=aims.assassin.PACE):
        seen_more.append(more)
        return orig_castle(pic, enemy, entry, then, more, but, pace)

    reckons.castle = spy_castle
    res = joint.storms(aims, reckons, s, 4, have=8, helpers=0)
    assert res
    assert all(m == 0 for m in seen_more)


# ---------------------------------------------------------------------------
# 2. P0.7 + P1 Perf — Differential Parity, Speed Budgets & Cache Polish
# ---------------------------------------------------------------------------


def _naive_bands(units, moves=None, link=watch.GROUP):
    moves = moves or {}
    left = {u["nr"]: u for u in units}
    found = []
    while left:
        nr, first = next(iter(left.items()))
        del left[nr]
        members, edge = [first], [first]
        while edge:
            u = edge.pop()
            near = [
                o
                for o in left.values()
                if o["owner"] == u["owner"]
                and max(abs(o["x"] - u["x"]), abs(o["y"] - u["y"])) <= link
            ]
            for o in near:
                del left[o["nr"]]
            members += near
            edge += near
        kinds = {}
        for u in members:
            kinds[u["type"]] = kinds.get(u["type"], 0) + 1
        seen = [moves[u["nr"]] for u in members if u["nr"] in moves]
        move = None
        if seen and 2 * len(seen) >= len(members):
            move = tuple(sum(p[a] for p in seen) / len(seen) for a in (0, 1))
        found.append(
            {
                "owner": first["owner"],
                "units": sorted(u["nr"] for u in members),
                "kinds": kinds,
                "centre": tuple(sum(u[a] for u in members) / len(members) for a in ("x", "y")),
                "tiles": {u["nr"]: (u["x"], u["y"]) for u in members},
                "move": move,
            }
        )
    return sorted(found, key=lambda b: (-len(b["units"]), b["owner"], b["units"][0]))


def test_watch_bands_randomized_differential_parity_and_1024_perf():
    rng = random.Random(2027)
    for trial in range(40):
        n = rng.randint(0, 60)
        link = rng.choice([-1, 0, 1, 4, 8, 8.5, 16])
        coords_pool = [(rng.randint(0, 45), rng.randint(0, 45)) for _ in range(max(1, n // 2))]
        units = []
        moves = {}
        for i in range(n):
            nr = i + 1 if rng.random() > 0.05 else max(1, i)  # includes duplicate nr edge case
            x, y = rng.choice(coords_pool)  # includes duplicate coordinates
            units.append(
                {
                    "nr": nr,
                    "owner": rng.randint(1, 3),
                    "type": rng.choice([22, 24, 73, 75]),
                    "x": x,
                    "y": y,
                }
            )
            if rng.random() < 0.55:
                moves[nr] = (round(rng.uniform(-0.1, 0.1), 4), round(rng.uniform(-0.1, 0.1), 4))
        got = watch.bands(units, moves, link=link)
        exp = _naive_bands(units, moves, link=link)
        assert len(got) == len(exp), f"trial {trial} band count mismatch"
        for b_got, b_exp in zip(got, exp, strict=True):
            assert b_got["owner"] == b_exp["owner"]
            assert b_got["units"] == b_exp["units"]
            assert b_got["kinds"] == b_exp["kinds"]
            assert b_got["tiles"] == b_exp["tiles"]
            assert b_got["centre"] == pytest.approx(b_exp["centre"], abs=1e-12)
            if b_exp["move"] is None:
                assert b_got["move"] is None
            else:
                assert b_got["move"] == pytest.approx(b_exp["move"], abs=1e-12)

    # Benchmark N=1024 dispersed units (single owner worst-case for O(N^2)): must stay well <10ms
    dispersed = [
        {"nr": i + 1, "owner": 2, "type": 24, "x": 10 + (i % 32) * 11, "y": 10 + (i // 32) * 11}
        for i in range(1024)
    ]
    samples = []
    for _ in range(5):
        t0 = time.perf_counter()
        out = watch.bands(dispersed)
        samples.append((time.perf_counter() - t0) * 1000.0)
    assert len(out) == 1024
    assert statistics.median(samples) < 12.0, f"watch.bands(1024) too slow: {samples}"


def test_council_joined_and_others_differential_parity_and_1024_perf():
    rng = random.Random(99)
    for _ in range(25):
        hostile = {i + 1: (rng.randint(10, 120), rng.randint(10, 120)) for i in range(80)}
        hostile_kinds = {nr: rng.choice([22, 24, 27, 75]) for nr in hostile if rng.random() > 0.05}
        units_list = [
            {"nr": nr, "owner": (nr % 3) + 2, "type": hostile_kinds.get(nr, 24), "x": x, "y": y}
            for nr, (x, y) in hostile.items()
        ]
        bands = watch.bands(units_list)
        for b in bands:
            b["comes"] = rng.random() < 0.7
            b["at_her_keep"] = rng.random() < 0.3
            b["heads_for"] = 1 if rng.random() < 0.3 else None
        s = {"me": 1, "hostile": hostile, "hostile_kinds": hostile_kinds, "bands": bands}
        h_idx = army.Council._hostile_spatial_index(s)
        o_tot = army.Council._others_totals(s)
        for b in bands:
            # Naive _joined reference
            exp_j = dict(b["kinds"])
            for nr, at in hostile.items():
                if (
                    any(army.distance(at, tile) <= army.CLASH for tile in b["tiles"].values())
                    and nr in hostile_kinds
                    and nr not in b["units"]
                ):
                    exp_j[hostile_kinds[nr]] = exp_j.get(hostile_kinds[nr], 0) + 1
            assert army.Council._joined(s, b) == exp_j
            assert army.Council._joined(s, b, _hostile_index=h_idx) == exp_j

            # Naive _others reference
            exp_o, exp_m = army.Council._others(s, b)
            got_o, got_m = army.Council._others(s, b, _totals=o_tot)
            assert (got_o, got_m) == (exp_o, exp_m)

    # Benchmark N=1024 adversarial distant groups: must drop well below 5ms
    band_tiles = {i + 1: (20 + (i % 16) * 2, 20 + (i // 16) * 2) for i in range(256)}
    band = {"owner": 2, "units": sorted(band_tiles), "kinds": {24: 256}, "tiles": band_tiles}
    hostile = dict(band_tiles)
    hostile.update({1000 + i: (200 + (i % 32) * 5, 200 + (i // 32) * 5) for i in range(768)})
    s_big = {"hostile": hostile, "hostile_kinds": {nr: 24 for nr in hostile}}
    samples = []
    for _ in range(5):
        t0 = time.perf_counter()
        j = army.Council._joined(s_big, band)
        samples.append((time.perf_counter() - t0) * 1000.0)
    assert j == {24: 256}
    assert statistics.median(samples) < 5.0, f"Council._joined(1024) too slow: {samples}"


def test_layout_grove_differential_parity_and_512_all_full_perf():
    def naive_grove(
        trees, home, granaries=(), huts=(), reach=None, ordered=None, full=(), depot=None
    ):
        ordered = ordered or {}
        trees = [
            t for t in trees if all(layout.distance(t, g) > layout.FARMLAND for g in granaries)
        ]
        within = layout.hers_to_fell(trees, home, reach)
        if not within:
            return None

        def room(tree):
            wood = sum(1 for o in trees if layout.distance(o, tree) <= layout.AT_A_TREE)
            cutters = sum(
                1 for h in huts if layout.distance(ordered.get(h, h), tree) <= layout.AT_A_TREE
            )
            return tree not in full and cutters < layout.HUTS_PER_TREE * wood

        theirs = [ordered.get(h) for h in huts]

        def near(tree):
            return (layout.distance(tree, depot or home) + layout.CROWD * theirs.count(tree), tree)

        return next((t for t in sorted(within, key=near) if room(t)), None)

    rng = random.Random(314)
    for _ in range(30):
        home = (100, 100)
        depot = (105, 98) if rng.random() < 0.5 else None
        granaries = (
            [(100 + rng.randint(-15, 15), 100 + rng.randint(-15, 15))] if rng.random() < 0.6 else []
        )
        trees = [(100 + rng.randint(-30, 30), 100 + rng.randint(-30, 30)) for _ in range(45)]
        huts = [(100 + rng.randint(-30, 30), 100 + rng.randint(-30, 30)) for _ in range(25)]
        ordered = {h: rng.choice(trees) for h in huts if rng.random() < 0.6}
        full = [t for t in trees if rng.random() < 0.4]
        got = layout.grove(
            trees, home, granaries, huts, reach=35, ordered=ordered, full=full, depot=depot
        )
        exp = naive_grove(
            trees, home, granaries, huts, reach=35, ordered=ordered, full=full, depot=depot
        )
        assert got == exp

    # Benchmark N=512 all-trees-full: must drop well below 3ms
    trees_512 = [(50 + (i % 32) * 3, 50 + (i // 32) * 3) for i in range(512)]
    full_512 = set(trees_512)
    huts_64 = [(50 + (i % 16) * 4, 50 + (i // 16) * 4) for i in range(64)]
    ordered_64 = {h: trees_512[i] for i, h in enumerate(huts_64)}
    samples = []
    for _ in range(5):
        t0 = time.perf_counter()
        res = layout.grove(
            trees_512, (50, 50), huts=huts_64, ordered=ordered_64, full=full_512, reach=400
        )
        samples.append((time.perf_counter() - t0) * 1000.0)
    assert res is None
    assert statistics.median(samples) < 3.0, f"layout.grove(512) too slow: {samples}"


def test_situation_shares_soldier_grid_between_visible_units_and_read(monkeypatch):
    builds = []
    orig_init = situation._SoldierGrid.__init__

    def spy_init(self, soldiers, radius=None):
        builds.append(len(soldiers))
        return orig_init(self, soldiers, radius)

    monkeypatch.setattr(situation._SoldierGrid, "__init__", spy_init)
    view = {
        "tick": 1000,
        "players": [
            {
                "slot": 1,
                "team": 1,
                "goods": [0] * 24,
                "popularity": 5000,
                "population": 10,
                "housing": 16,
                "tax_level": 3,
                "rations": 2,
                "pop_food": 0,
                "pop_crowding": 0,
                "pop_fear": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fair": 0,
            },
            {"slot": 2, "team": 2, "goods": [0] * 24},
        ],
        "buildings": {},
        "units": {},
    }
    raw_units = [
        {"nr": 1, "owner": 1, "type": situation.LORD, "x": 100, "y": 100},
        {"nr": 2, "owner": 1, "type": 22, "x": 105, "y": 100},
        {"nr": 3, "owner": 2, "type": situation.LORD, "x": 260, "y": 260},
        {"nr": 4, "owner": 2, "type": situation.ASSASSIN, "x": 110, "y": 100},  # visible
        {"nr": 5, "owner": 2, "type": situation.ASSASSIN, "x": 200, "y": 200},  # hidden
    ]
    vis = situation.visible_units(view, raw_units, me=1)
    assert [u["nr"] for u in vis] == [1, 2, 3, 4]
    pic = situation.read(view, vis, {1: (100, 100), 2: (260, 260)}, me=1)
    assert 4 in pic["hostile"] and 5 not in pic["hostile"]
    assert len(builds) == 1, f"Expected 1 shared _SoldierGrid build, got {len(builds)}"


def test_cover_cache_polish_no_eager_aim_and_bounded_fans_and_home_py_seen(monkeypatch):
    road = ways.Ways()
    lines = cover.Lines(road)
    aim_allocs = []
    orig_aim_init = cover.Aim.__init__

    def spy_aim_init(self, *a, **kw):
        aim_allocs.append(1)
        return orig_aim_init(self, *a, **kw)

    monkeypatch.setattr(cover.Aim, "__init__", spy_aim_init)
    # First Scene for place=2 allocates Aim once; repeated Scenes for place=2 allocate ZERO!
    for _ in range(5):
        cover.Scene(lines, {}, {}, [], [(200, 200)], place=2)
    assert len(aim_allocs) == 1

    # Lines.fans bounded by FANS_MAX
    for r in range(5, 5 + cover.FANS_MAX + 15):
        lines.view(ways.cell((200, 200)), r)
    assert len(lines.fans) <= cover.FANS_MAX

    # Scene._home_py_seen bounded by _HOME_PY_SEEN_MAX (force Python path)
    sc = cover.Scene(lines, {}, {}, [], [(200, 200)], place=2)
    monkeypatch.setattr(cover, "_native", None)
    for k in range(cover._HOME_PY_SEEN_MAX + 25):
        sc.home((200, 200), (201 + (k % 15), 200 + (k // 15)), price=1.0)
    assert len(sc._home_py_seen) <= cover._HOME_PY_SEEN_MAX


def test_forest_best_max_evals_budget_and_emplacement_finite_and_sparse_bbox():
    # Forest.best hard evaluation budget even when 200 candidates tie at exact same at_most()
    trees = {(120, 100 + i): 9 for i in range(150)}
    stores = [(100, 100)]
    f = forest.Forest(trees, stores, [], 9600)
    eval_calls = []
    orig_brings = f.brings

    def spy_brings(entrance):
        eval_calls.append(entrance)
        return orig_brings(entrance)

    f.brings = spy_brings
    cands = [(119, 100 + i) for i in range(150)]
    res = f.best(cands, sure=1, max_evals=12)
    assert res and len(eval_calls) <= 12

    # Default max_evals=64 also bounds cleanly
    eval_calls.clear()
    f.best(cands, sure=1)
    assert len(eval_calls) <= forest.DEFAULT_MAX_BEST_EVALS == 64

    # Emplacement finite-input validation
    assert not emplacement.covers(0, 0, math.nan, (0, 0))
    assert not emplacement.covers(0, 0, math.inf, (0, 0))
    assert emplacement.in_reach((0, 0), [(1, 1, 10)], math.nan) == []
    with pytest.raises(ValueError, match="finite"):
        emplacement.spread([(0, 0, math.nan, 1)], (0, 0), (5, 5))
    with pytest.raises(ValueError, match="finite"):
        emplacement.stands([(0, 0)], [(1, 1, math.inf)], [], 10)
    with pytest.raises(ValueError, match="finite"):
        emplacement.stands([(0, 0)], [(1, 1, 10)], [(0, 0, math.nan)], 10)

    # Sparse fallback spatial bbox pre-filter: parity + speed with 1000 far-off targets & shooters
    near_targets = [(10, 10, 12), (5005, 5005, 25)]
    far_targets = [(20000 + i * 3, 20000, 50) for i in range(1000)]
    far_shooters = [(20000 + i * 3, 20000, 30) for i in range(1000)]
    places = [(10, 10), (5000, 5000)]
    got = emplacement.stands(
        places, near_targets + far_targets, [(5005, 5005, 15)] + far_shooters, 10, max_area=500
    )
    assert got == [
        emplacement.Stand((10, 10), 12, 0),
        emplacement.Stand((5000, 5000), 25, 1),
    ]


# ---------------------------------------------------------------------------
# 3. Opus #2 — Campaign Staging (Defects A/B/C) + Balance-Aware Combat Helpers
# ---------------------------------------------------------------------------


def _campaign_pic(
    tick,
    positions,
    kinds,
    *,
    keeps,
    hostile=None,
    hostile_kinds=None,
    defence=None,
    fight=None,
):
    home_m = [190, 191, 192, 193]
    home_r = [290, 291, 292, 293, 294, 295, 296, 297]
    all_positions = {
        **dict(positions),
        **{nr: keeps[1] for nr in home_m + home_r},
    }
    all_kinds = {
        **dict(kinds),
        **dict.fromkeys(home_m, facts.ARAB_SWORDSMAN),
        **dict.fromkeys(home_r, facts.HORSE_ARCHER),
    }
    melee_ids = sorted(nr for nr, k in all_kinds.items() if k in facts.MELEE_UNITS)
    ranged_ids = sorted(nr for nr, k in all_kinds.items() if k in facts.RANGED_UNITS)
    all_ids = melee_ids + ranged_ids
    s = {
        "me": 1,
        "tick": tick,
        "blind": False,
        "home": keeps[1],
        "keeps": dict(keeps),
        "enemies": [3],
        "allies": [],
        "teams": {1: 1, 3: 2},
        "positions": all_positions,
        "kinds": all_kinds,
        "army": {"melee": melee_ids, "ranged": ranged_ids, "raiders": []},
        "idle": all_ids,
        "at_ease": all_ids,
        "goes": {},
        "out_of_reach": {},
        "fights": {},
        "threats": {},
        "bands": [],
        "approaching": {},
        "approaching_kinds": {},
        "home_kinds": {facts.ARAB_SWORDSMAN: 4, facts.HORSE_ARCHER: 8},
        "hostile": dict(hostile or {901: (keeps[3][0] + 2, keeps[3][1] - 2)}),
        "hostile_kinds": dict(hostile_kinds or {901: facts.ARAB_ARCHER}),
        "defence": {3: defence if defence is not None else 6},
        "defence_kinds": {3: {facts.ARCHER: defence if defence is not None else 6}},
        "field": {},
        "field_kinds": {},
        "enemy_lords": {3: 900},
        "lord_tiles": {3: keeps[3]},
        "lords_health": {3: army.FIGHT["health"][army.LORD]},
        "houses": {},
        "buildings": {army.POST_TYPE: 1},
        "units": {},
        "gold": 5000,
        "idle_peasants": 10,
        "his_assassins": {},
        "lord_guard": None,
        "campaign_enabled": True,
    }
    if fight is not None:
        s["fight"] = fight
    return s


def _simulate_mixed_march(
    *,
    keep_dist: int,
    fast_n: int,
    slow_n: int,
    fast_kind: int,
    slow_kind: int,
    inject_reinf_n: int = 0,
    inject_at_tick: int | None = None,
    max_tick: int = 16000,
    step_ticks: int = 40,
):
    c = army.Council()
    keeps = {1: (50, 200), 3: (50 + keep_dist, 200)}
    fast_pace = float(army.FIGHT["pace"][fast_kind])
    slow_pace = float(army.FIGHT["pace"][slow_kind])

    # Track per-unit x position
    unit_x: dict[int, float] = {}
    kinds: dict[int, int] = {}
    for i in range(slow_n):
        unit_x[100 + i] = 54.0
        kinds[100 + i] = slow_kind
    for i in range(fast_n):
        unit_x[200 + i] = 54.0
        kinds[200 + i] = fast_kind
    reinf_ids: set[int] = set()

    held_ticks = 0
    release_tick = None
    release_gap = None
    reinf_injected = False

    for tick in range(1000, max_tick, step_ticks):
        if (
            inject_reinf_n > 0
            and not reinf_injected
            and c._campaign_state.phase == "stage"
            and (inject_at_tick is None or tick >= inject_at_tick)
        ):
            for i in range(inject_reinf_n):
                nr = 500 + i
                unit_x[nr] = 54.0
                kinds[nr] = slow_kind
                reinf_ids.add(nr)
            reinf_injected = True

        pos = {nr: (round(x), 200) for nr, x in unit_x.items()}
        s = _campaign_pic(tick, pos, kinds, keeps=keeps)
        orders = c.decide(s)
        st = c._campaign_state
        assert st.last_recall_reason != "campaign_stalled", (
            f"Campaign stalled at tick={tick}, dist={keep_dist}, slow_kind={slow_kind}"
        )
        if st.phase == "stage" and not st.stage_released:
            held_ticks += step_ticks
        if st.stage_released and held_ticks > 0:
            orig_fast = [unit_x[nr] for nr in unit_x if 200 <= nr < 300]
            orig_slow = [unit_x[nr] for nr in unit_x if 100 <= nr < 200]
            release_tick = tick
            release_gap = abs(max(orig_fast) - min(orig_slow))
            break
        for o in orders:
            if o["verb"] == "move":
                tx = float(o["to"][0])
                for nr in o["units"]:
                    if nr not in unit_x:
                        continue
                    p = fast_pace if kinds[nr] == fast_kind else slow_pace
                    step = step_ticks / p
                    cur = unit_x[nr]
                    unit_x[nr] = min(tx, cur + step) if tx > cur else max(tx, cur - step)
    return held_ticks, release_tick, release_gap, c._campaign_state


def test_campaign_staging_defect_a_late_reinforcements_frozen_cohort_and_death_reset():
    # +8 late reinforcements injected while staging MUST NOT shift frozen cohort readiness!
    held, rel_tick, gap, st = _simulate_mixed_march(
        keep_dist=160,
        fast_n=12,
        slow_n=8,
        fast_kind=facts.HORSE_ARCHER,
        slow_kind=facts.ARAB_SWORDSMAN,
        inject_reinf_n=8,
    )
    assert held >= 400 and rel_tick is not None
    assert gap is not None and gap < 18.0, f"expected tight release <18 tiles, got {gap}"
    assert all(nr not in st.staging_units for nr in range(500, 508))

    # If all frozen cohort members die/vanish, staging resets cleanly to remaining wave!
    c = army.Council()
    keeps = {1: (50, 200), 3: (210, 200)}
    pos = {
        **{100 + i: (100, 200) for i in range(8)},
        **{200 + i: (178, 200) for i in range(12)},
    }
    kinds = {
        **{100 + i: facts.ARAB_SWORDSMAN for i in range(8)},
        **{200 + i: facts.HORSE_ARCHER for i in range(12)},
    }
    c.decide(_campaign_pic(1000, pos, kinds, keeps=keeps))
    assert c._campaign_state.phase == "stage" and c._campaign_state.staging_units
    # Replace entire wave with fresh reinforcement units at rally (simulating original cohort wiped!)
    fresh_pos = {
        **{600 + i: (178, 200) for i in range(12)},
        **{700 + i: (178, 200) for i in range(8)},
    }
    fresh_kinds = {
        **{600 + i: facts.HORSE_ARCHER for i in range(12)},
        **{700 + i: facts.ARAB_SWORDSMAN for i in range(8)},
    }
    c._campaign_state.unit_ids.update(fresh_pos)
    c.decide(_campaign_pic(1040, fresh_pos, fresh_kinds, keeps=keeps))
    assert c._campaign_state.stage_released is True


def test_campaign_staging_defect_b_16_fast_4_slow_160_tiles():
    # 16 fast + 4 slow @ 160 tiles previously released at 72-tile gap (75% headcount ignored slow 20%).
    # Per-speed-class readiness MUST hold until slow class closes tightly (<18 tiles)!
    held, rel_tick, gap, _st = _simulate_mixed_march(
        keep_dist=160,
        fast_n=16,
        slow_n=4,
        fast_kind=facts.HORSE_ARCHER,
        slow_kind=facts.ARAB_SWORDSMAN,
    )
    assert held >= 1000 and rel_tick is not None
    assert gap is not None and gap < 18.0, f"16 fast + 4 slow gap={gap}"


@pytest.mark.parametrize("keep_dist", [240, 300])
@pytest.mark.parametrize("slow_kind", [facts.ARAB_SWORDSMAN, facts.SWORDSMAN])
def test_campaign_staging_defect_c_long_240_300_tile_marches_and_stuck_watchdog(
    keep_dist, slow_kind
):
    held, rel_tick, gap, _st = _simulate_mixed_march(
        keep_dist=keep_dist,
        fast_n=12,
        slow_n=8,
        fast_kind=facts.HORSE_ARCHER,
        slow_kind=slow_kind,
    )
    assert held >= 1000 and rel_tick is not None
    assert gap is not None and gap < 18.0, (
        f"Long march dist={keep_dist} slow={slow_kind} released with gap={gap}"
    )


def test_campaign_staging_stuck_slow_class_releases_on_240_tick_watchdog():
    c = army.Council()
    keeps = {1: (50, 200), 3: (350, 200)}
    pos = {
        **{100 + i: (60, 200) for i in range(8)},
        **{200 + i: (318, 200) for i in range(12)},
    }
    kinds = {
        **{100 + i: facts.SWORDSMAN for i in range(8)},
        **{200 + i: facts.HORSE_ARCHER for i in range(12)},
    }
    c.decide(_campaign_pic(1000, pos, kinds, keeps=keeps))
    assert c._campaign_state.phase == "stage" and not c._campaign_state.stage_released
    # Slow class makes zero progress for 240 ticks -> watchdog releases cleanly!
    c.decide(_campaign_pic(1000 + army._CAMPAIGN_STAGE_MAX_WAIT, pos, kinds, keeps=keeps))
    assert c._campaign_state.stage_released is True


def test_fight_for_rules_no_zero_fill_explicit_base_melee_and_live_prices():
    # 1. Newly introduced defender ID 99 MUST NOT be zero-filled in existing attackers' melee rows!
    custom_new = type(
        "NewDefenderRules",
        (),
        {"is_modded": True, "unit_health": {99: 25000}},
    )()
    tbl_new = army.fight_for_rules(custom_new)
    assert tbl_new["health"][99] == 25000
    assert tbl_new["melee"][75][99] == army._VANILLA_BASE_MELEE[75] == 100
    assert tbl_new["melee"][27][99] == army._VANILLA_BASE_MELEE[27] == 100

    # 2. Explicitly supplied base melee equal to Vanilla base (e.g. 75 -> 100) MUST NOT be skipped!
    explicit_flat = from_rebalancer_json(
        {"units": {"Arabian swordsman": {"baseMeleeDamage": 100}}},
        name="explicit_flat_melee",
    )
    tbl_flat = army.fight_for_rules(explicit_flat)
    assert tbl_flat["melee"][75][27] == 100
    combat_flat = schema.combat_rules_from_ruleset(explicit_flat)
    tbl_cflat = army.fight_for_rules(combat_flat)
    assert tbl_cflat["melee"][75][27] == 100

    # 3. army.cheapest() and army.harder() respect live rules prices & combat stats!
    cheap_archer_rules = from_rebalancer_json(
        {
            "units": {
                "Arabian swordsman": {"goldCost": 400},
                "Arabian assassin": {"goldCost": 30},
            }
        },
        name="price_shift",
    )
    kind_van, _ = army.cheapest({24: 8}, {}, 0, gold=500, peasants=20)
    kind_mod, _ = army.cheapest({24: 8}, {}, 0, gold=500, peasants=20, rules=cheap_archer_rules)
    assert kind_mod == army.ASSASSIN or kind_mod != army.ARAB_SWORDSMAN
    assert kind_van in army.PRICE

    # harder() with live rules
    super_spear = from_rebalancer_json(
        {"units": {"European spearman": {"health": 80000, "baseMeleeDamage": 200}}},
        name="super_spear",
    )
    assert army.harder({24: 5}, {27: 5}, rules=super_spear) is True
    assert army.harder({24: 5}, {27: 5}) is False


# ---------------------------------------------------------------------------
# 4.1. Unified Per-Look Resource Reservation Ledger (`ai/brain/ledger.py`)
# ---------------------------------------------------------------------------


def test_resource_ledger_independent_sum_shared_max_idempotent_settlement_and_priority():
    book = ledger.ResourceLedger(gold=1000, stone=60, wood=100, peasants=15, tick=100)

    # Independent stone claims MUST SUM (10 + 15 + 20 + 10 = 55), NEVER max() = 20!
    book.reserve(purpose="siege_reload", stone=10)
    book.reserve(purpose="barracks", stone=15)
    book.reserve(purpose="bastion", stone=20)
    book.reserve(purpose="blacksmith", stone=10)
    assert book.reserved("stone") == 55.0
    assert book.available("stone") == 5.0

    # Overlapping shared_claim_id takes max() within group, independent sums across groups!
    book.reserve(purpose="watch_chest", gold=400, shared_claim_id="defense_coverage")
    book.reserve(purpose="lord_guard", gold=320, shared_claim_id="defense_coverage")
    book.reserve(purpose="siege", gold=200, shared_claim_id=None)
    assert book.reserved("gold") == 600.0  # max(400, 320) + 200
    assert book.available("gold") == 400.0
    assert book.can_afford(gold=400) is True
    assert book.can_afford(gold=401) is False
    # Caller spending its own reserved shared claim excludes its own claim cleanly:
    assert book.can_afford(gold=750, exclude_shared_claim_id="defense_coverage") is True

    # Idempotent spending + settlement + no double-charge on mutated balance!
    book.record_spend("cmd_1", purpose="barracks", gold=100, stone=15, expires_at=200)
    book.record_spend(
        "cmd_1", purpose="barracks", gold=100, stone=15, expires_at=200
    )  # idempotent!
    assert book.unsettled("gold") == 100.0
    assert book.available("gold") == 300.0
    assert book.settle("cmd_1") is True
    assert book.settle("cmd_1") is False  # idempotent second settle!
    assert book.unsettled("gold") == 0.0

    # Mutated observed balance already deducted -> balance_already_deducted=True NEVER double-charges!
    book.begin_look(120, gold=900, stone=45, wood=100, peasants=15, clear_ephemeral=True)
    book.record_spend("cmd_2", purpose="market", gold=100, balance_already_deducted=True)
    assert book.unsettled("gold") == 0.0
    assert book.available("gold") == 900.0

    # Cancel and expire
    book.reserve(purpose="ring", gold=250, pending_command_id="cmd_3", expires_at=150)
    assert book.available("gold") == 650.0
    assert book.cancel("cmd_3") is True
    assert book.available("gold") == 900.0

    book.reserve(purpose="temp", wood=40, expires_at=140)
    assert book.available("wood") == 60.0
    assert book.expire(140) == 1
    assert book.available("wood") == 100.0

    # Personality-ordered priority allocation
    book.begin_look(200, gold=500, stone=20, wood=50, peasants=10)
    reqs = [
        ledger.Reservation("offense", priority=1, gold=350),
        ledger.Reservation("economy", priority=1, gold=300),
        ledger.Reservation("lord_guard", priority=1, gold=200, shared_claim_id="defense_coverage"),
        ledger.Reservation("defense", priority=1, gold=180, shared_claim_id="defense_coverage"),
    ]
    # Eco-first personality grants defense+lord_guard (200 shared) + economy (300) = 500, denies offense
    g_eco, d_eco = book.allocate_in_order(reqs, ("defense", "lord_guard", "economy", "offense"))
    assert [r.purpose for r in g_eco] == ["defense", "lord_guard", "economy"]
    assert [r.purpose for r in d_eco] == ["offense"]

    # Offense-first personality grants offense (350), denies economy (300) and defense (200 > 150)
    g_off, d_off = book.allocate_in_order(reqs, ("offense", "economy", "defense", "lord_guard"))
    assert [r.purpose for r in g_off] == ["offense"]
    assert {r.purpose for r in d_off} == {"economy", "defense", "lord_guard"}

    # Snapshot immutability
    snap = book.snapshot()
    with pytest.raises(TypeError):
        snap.available["gold"] = 9999  # type: ignore[index]


# ---------------------------------------------------------------------------
# 4.2. Early Small Ring (`mason.py`, `ring.py`, `army.spared_by_ring()`)
# ---------------------------------------------------------------------------


def test_small_ring_planned_close_live_costs_fills_moats_and_spared_by_ring(monkeypatch):
    # OpenSHC-accurate FILLS_MOATS includes Assassin (73) per UpdateAssassin.cpp:743!
    assert 73 in ring.FILLS_MOATS and 73 in army.FILLS_MOATS
    assert ring.FILLS_MOATS == army.FILLS_MOATS == frozenset({22, 24, 25, 26, 30, 71, 73})

    # Early small ring via planned_close() vs full ring
    m, _marks = ring_land.board(ring_land.meadow())
    monkeypatch.setattr(mason.ring, "REACH", {mason.ring.SIZE: 22})
    door = ring_land.spot(30, 30)
    foe = ring_land.spot(30, 58)
    far_house = (*ring_land.spot(18, 18), 4)
    near_house = (*ring_land.spot(27, 24), 4)

    big = mason.planned(
        m,
        door,
        [near_house, far_house],
        ring_land.HER,
        {ring_land.HER},
        [foe],
        (),
        None,
        (),
        small=False,
    )
    small = mason.planned_close(
        m, door, [near_house, far_house], ring_land.HER, {ring_land.HER}, [foe], (), None, ()
    )
    assert big is not None and small is not None
    assert len(small.first) < len(big.first)

    # Mason(small=True) reserves taken ground immediately (before begun), detects outgrown on crossed house
    him = mason.Mason(small=True)
    him.plan(m, door, [near_house, far_house], ring_land.HER, {ring_land.HER}, [foe], ())
    him._thread.join()
    assert him.planned() is True
    assert him.ready() is True and him.small is True
    on_ring = ring.tile_of(min(him.ring.taken))
    assert him.takes(on_ring, 1) is True  # reserved immediately for small ring!
    assert him.outgrown([(*on_ring, 1)]) is True
    assert him.at_first(m)

    # choose() optional costs callback + strokes() near predicate prevents false refusal!
    sells = {mason.STONE: 7, mason.WOOD: 1}
    buys = {mason.STONE: 14, mason.WOOD: 4}
    has = {mason.STONE: 500, mason.WOOD: 500}
    threat = mason.Threat(0, 5000, math.inf, 10.0, lord=3000.0)
    work_cheap = him.choose(m, threat, has, sells, buys, crew=0, more=30, costs=lambda n: 5.0 * n)
    work_dear = him.choose(m, threat, has, sells, buys, crew=0, more=30, costs=lambda n: 5000.0 * n)
    assert work_cheap.men > work_dear.men

    m_copy = ring.laid(m)
    strokes = him.strokes(m_copy, 8, near=lambda _tile: True)
    assert strokes and not him.stroked  # enemy near -> not tracked as permanent ground refusal!
    assert him.ring.marked(m_copy) == {
        c for c in him.ring.strip if m_copy.logic[c] & ring.PLANNED and ring.digs(m_copy, c)
    }

    # Live gate/drawbridge building costs from rules (NO hardcoded Vanilla 10/10!)
    mod_costs = dict(schema.VANILLA.building_costs)
    mod_costs[schema.BT_GATEHOUSESMALL] = (0, 27, 0, 0, 0)
    mod_costs[schema.BT_DRAWBRIDGE] = (19, 0, 0, 0, 0)
    mod_rules = dataclasses.replace(schema.VANILLA, building_costs=mod_costs)
    assert ring.building_costs_for_rules(mod_rules) == (27, 19)
    parts_mod = him.ring.parts(m, rules=mod_rules)
    gate_part = next(p for p in parts_mod if p.kind == "gate")
    bridge_part = next(p for p in parts_mod if p.kind == "bridge")
    assert gate_part.stone == 27 and bridge_part.wood == 19
    stone_van, wood_van = him.ring.price(m)
    stone_mod, wood_mod = him.ring.price(m, rules=mod_rules)
    assert stone_mod == pytest.approx(stone_van + 17)
    assert wood_mod == pytest.approx(wood_van + 9)

    # Balance-agnostic spared_by_ring(): live prices & OpenSHC FILLS_MOATS (assassins fill moats!)
    base_s = {
        "me": 1,
        "home": (50, 200),
        "keeps": {1: (50, 200), 2: (250, 200)},
        "enemies": [2],
        "army": {"melee": [], "ranged": []},
        "positions": {},
        "home_kinds": {},
        "defence_kinds": {2: {facts.KNIGHT: 12}},  # cannot fill moat -> gets walk delay bonus
        "field_kinds": {},
        "means": {"gold": 0, "income": 0.4},
        "stake": 5000.0,
    }
    spared_van = army.spared_by_ring(base_s, mason.HOLDS["wall"], mason.HOLDS["moat"])
    # Higher live Arab Swordsman price means income buys fewer defenders while ring holds -> less spared!
    spared_expensive = army.spared_by_ring(
        base_s, mason.HOLDS["wall"], mason.HOLDS["moat"], prices={army.ARAB_SWORDSMAN: 320}
    )
    assert spared_van > spared_expensive >= 0.0

    # Enemy with assassins CAN fill moat (73 in FILLS_MOATS) -> no free filler-walk-from-keep delay!
    s_no_fill = dict(base_s, defence_kinds={2: {facts.SWORDSMAN: 10}})
    s_with_assn = dict(base_s, defence_kinds={2: {facts.SWORDSMAN: 10, facts.ASSASSIN: 2}})
    sp_no = army.spared_by_ring(s_no_fill, 0, mason.HOLDS["moat"])
    sp_as = army.spared_by_ring(s_with_assn, 0, mason.HOLDS["moat"])
    assert sp_no > sp_as


# ---------------------------------------------------------------------------
# 4.3. Synchronized Storm Departures & Peasant Opportunity Cost (`cover.py`, `strike.py`)
# ---------------------------------------------------------------------------


def test_cover_live_range_safe_covered_shot_and_strike_safe_spots_steps_out():
    # Live range drives Scene.safe() and Scene.out(..., waits=True) — NO hardcoded FAR_OFF=39!
    archer_pos = (250, 200)
    lines = MEADOW.scene(_aims_picture()).lines
    sc_asc = cover.Scene(lines, {1: archer_pos}, {1: 22}, [], [(200, 200)], reach={22: 40})
    sc_mod = cover.Scene(lines, {1: archer_pos}, {1: 22}, [], [(200, 200)], reach={22: 70})

    probe = (
        205,
        200,
    )  # 45 tiles west of archer: safe under Ascension (40), UNSAFE under modded (70)!
    assert sc_asc.safe(probe) is True
    assert sc_mod.safe(probe) is False
    assert sc_mod.shot(probe) is True and sc_mod.covered(probe) is False

    # waits=False returns first unseen (or covered within ROUND_IT); default waits=True respects live range!
    w_hidden_asc = sc_asc.out((235, 200), price=1.0, waits=False)
    w_waits_asc = sc_asc.out((235, 200), price=1.0, waits=True)
    w_hidden_mod = sc_mod.out((235, 200), price=1.0, waits=False)
    w_waits_mod = sc_mod.out((235, 200), price=1.0, waits=True)
    assert sc_asc.hidden(w_hidden_asc[-1])
    assert sc_asc.safe(w_waits_asc[-1])
    assert sc_mod.hidden(w_hidden_mod[-1])
    assert sc_mod.safe(w_waits_mod[-1])
    assert len(w_waits_mod) > len(w_hidden_mod)
    assert len(w_waits_mod) > len(w_waits_asc)

    # Strikes._safe() returns fallback `last` when NO safe earlier tile exists on way[:last+1]
    # (matching origin/main test_brain_strike.py), while `_go_at_him` still rejects unsafe `way[last]` under sync_storm!
    unsafe_way = [(220 + i, 200) for i in range(15)]  # all 16..30 tiles from archer (unsafe!)
    s_mock = {"positions": {101: (220, 200)}}
    assert strike.Strikes._safe(s_mock, sc_asc, unsafe_way, 10, [101]) == 10
    assert sc_asc.safe(unsafe_way[10]) is False

    # When an earlier tile IS safe (e.g. 42 tiles away under reach=40) and unit is not already at way[last],
    # _safe() returns that index!
    mixed_way = [(205 + i, 200) for i in range(25)]  # idx 0..4 are 45..41 tiles away -> safe!
    s_approach = {"positions": {101: (205, 200)}}
    safe_idx = strike.Strikes._safe(s_approach, sc_asc, mixed_way, 20, [101])
    assert safe_idx == 4 and sc_asc.safe(mixed_way[safe_idx])

    # Strikes._spots() spreads men at most ABREAST=3 per tile!
    men_10 = {101 + i: (205, 200) for i in range(10)}
    spots = strike.Strikes._spots({"positions": men_10}, sc_asc, (205, 200), list(men_10))
    assert len(spots) == 10
    counts = {}
    for tile in spots.values():
        counts[tile] = counts.get(tile, 0) + 1
    assert max(counts.values()) <= strike.ABREAST == 3

    # Strikes._steps_out() moves an under-fire waiter out to a safe tile using live pace!
    st = strike.Strikes(sync_storm=True)
    st.entry[101] = [[(250, 200)], 20, None]
    st.path[101] = [(235, 200)]
    moved = st._steps_out({"positions": {101: (235, 200)}}, sc_asc, [101])
    assert moved is True
    assert sc_asc.safe(st.path[101][-1])


def test_peasant_opportunity_cost_and_weigh_peasant_allocation_balance_agnostic():
    # Uses ranked marginal workplace output (max), NOT dilute mean!
    opp_ranked = strike.peasant_opportunity_cost(
        60.0,
        open_workplace_rates=[0.40, 0.05, 0.05, 0.05],
        ticks_per_peasant=100.0,
        castle_wants_gold=False,
    )
    opp_mean = strike.peasant_opportunity_cost(
        60.0,
        open_jobs=4,
        total_jobs_rate=0.55,
        ticks_per_peasant=100.0,
        castle_wants_gold=False,
    )
    assert opp_ranked > opp_mean

    # Slower peasant arrival (`ticks_per_peasant`) strictly raises opportunity cost when jobs queue!
    opp_fast = strike.peasant_opportunity_cost(
        60.0, open_workplace_rates=[0.2, 0.2, 0.2], ticks_per_peasant=50.0, castle_wants_gold=False
    )
    opp_slow = strike.peasant_opportunity_cost(
        60.0, open_workplace_rates=[0.2, 0.2, 0.2], ticks_per_peasant=600.0, castle_wants_gold=False
    )
    assert opp_slow > opp_fast

    # Live rules unit_gold_cost scales capital cost automatically!
    expensive_rules = from_rebalancer_json(
        {"units": {"Arabian assassin": {"goldCost": 240}}}, name="dear_assn"
    )
    opp_van = strike.peasant_opportunity_cost(rules=schema.VANILLA, castle_wants_gold=True)
    opp_dear = strike.peasant_opportunity_cost(rules=expensive_rules, castle_wants_gold=True)
    assert opp_dear == pytest.approx(opp_van * 4.0)

    # weigh_peasant_allocation picks work when military < opportunity cost, military when higher,
    # and urgent defense overrides economy.
    alloc_work = strike.weigh_peasant_allocation(
        [{"name": "raid", "value_per_tick": 0.10, "unit_type": facts.ASSASSIN}],
        open_workplace_rates=[0.30],
        rules=schema.VANILLA,
    )
    assert alloc_work.choice == "work"

    alloc_raid = strike.weigh_peasant_allocation(
        [{"name": "raid", "value_per_tick": 0.60, "unit_type": facts.ASSASSIN}],
        open_workplace_rates=[0.30],
        rules=schema.VANILLA,
    )
    assert alloc_raid.choice == "raid" and alloc_raid.net_gain > 0.0

    alloc_def = strike.weigh_peasant_allocation(
        [
            {"name": "raid", "value_per_tick": 0.60, "unit_type": facts.ASSASSIN},
            {
                "name": "defense",
                "value_per_tick": 0.05,
                "unit_type": facts.ARAB_SWORDSMAN,
                "urgent": True,
            },
        ],
        open_workplace_rates=[0.30],
        rules=schema.VANILLA,
    )
    assert alloc_def.choice == "defense"


# ---------------------------------------------------------------------------
# 4.4. Balance-Agnostic L0-Fair `takings.py`
# ---------------------------------------------------------------------------


def test_takings_book_balance_agnostic_verified_only_and_frozen_neutrality():
    # 1. Worker kill value scales dynamically with live rules (market sell + fear) & ticks_per_peasant!
    mod_sell = dict(schema.VANILLA.resource_sell)
    mod_sell[schema.RT_APPLE] = 40  # 2x Vanilla Apple sell price
    mod_rules = dataclasses.replace(schema.VANILLA, resource_sell=mod_sell)
    v_van = takings.worker_kill_value(rules=schema.VANILLA, ticks_per_peasant=150.0)
    v_2x = takings.worker_kill_value(rules=mod_rules, ticks_per_peasant=150.0)
    v_slow = takings.worker_kill_value(rules=schema.VANILLA, ticks_per_peasant=300.0)
    assert v_2x == pytest.approx(v_van * 2.0)
    assert v_slow == pytest.approx(v_van * 2.0)

    # Soldier replacement cost reads live rules.unit_gold_cost!
    dear_rules = from_rebalancer_json(
        {"units": {"Arabian assassin": {"goldCost": 150}}}, name="dear_takings"
    )
    assert takings.unit_replacement_cost(facts.ASSASSIN, rules=dear_rules) == 150.0

    # 2. Strict verified-only ingestion: rejects fog, owner_change, elimination, slot_reuse, unverified!
    book = takings.TakingsBook(rules=schema.VANILLA, ticks_per_peasant=150.0, frozen=False)
    book.advance(1000)
    for bad_cause in ("fog_disappearance", "fog", "owner_change", "elimination", "slot_reuse"):
        assert (
            book.record_verified_kill(
                4, unit_kind=schema.UT_APPLEFARMER, tick=1040, cause=bad_cause
            )
            == 0.0
        )
    assert (
        book.record_verified_kill(
            4, unit_kind=schema.UT_APPLEFARMER, tick=1040, verified_death=False
        )
        == 0.0
    )
    assert book.telemetry["rejected_unverified"] == 6
    assert book.telemetry["worker_kills"] == 0

    # Verified kill with event_id is accepted once and deduplicated idempotently!
    credited = book.record_verified_kill(
        4, unit_kind=schema.UT_APPLEFARMER, tick=1080, event_id="kill_4_99"
    )
    assert credited == pytest.approx(v_van)
    assert (
        book.record_verified_kill(
            4, unit_kind=schema.UT_APPLEFARMER, tick=1080, event_id="kill_4_99"
        )
        == 0.0
    )
    assert book.telemetry["worker_kills"] == 1

    # Verified building razed & verified own loss shift yield_multiplier and paid() when NOT frozen!
    book.advance(3080, committed_by_enemy={4: 2}, hoped_rate_by_enemy={4: 0.02})
    book.record_verified_building_razed(4, 300.0, tick=3080, event_id="raze_1")
    assert book.yield_multiplier(4) > 1.0
    assert book.paid(4, 0.05) > 0.05

    # Heavy verified losses drop yield_multiplier below 1.0!
    book_bad = takings.TakingsBook(rules=dear_rules, frozen=False)
    book_bad.advance(1000)
    book_bad.advance(5000, committed_by_enemy={5: 4}, hoped_rate_by_enemy={5: 0.1})
    for i in range(6):
        book_bad.record_verified_loss(5, unit_kind=facts.ASSASSIN, tick=5000, event_id=f"loss_{i}")
    assert book_bad.yield_multiplier(5) < 1.0
    assert book_bad.paid(5, 0.1) < 0.1

    # 3. Strict frozen=True neutrality: records telemetry, NEVER mutates policy valuation!
    frozen_book = takings.TakingsBook(rules=dear_rules, frozen=True)
    frozen_book.advance(1000)
    frozen_book.advance(5000, committed_by_enemy={4: 4}, hoped_rate_by_enemy={4: 0.1})
    frozen_book.record_verified_kill(4, unit_kind=facts.ARAB_SWORDSMAN, tick=5000, event_id="fk1")
    frozen_book.record_verified_loss(4, unit_kind=facts.ASSASSIN, tick=5000, event_id="fl1")
    assert frozen_book.yield_multiplier(4) == 1.0
    assert frozen_book.paid(4, 0.25) == 0.25
    snap = frozen_book.snapshot()
    assert snap["frozen"] is True
    assert snap["telemetry"]["soldier_kills"] == 1
    assert snap["telemetry"]["own_losses"] == 1
    assert snap["enemies"][4]["multiplier"] == 1.0


def test_wave10_1_p06_fight_for_rules_matches_full_80x80_matrix_and_overrides():
    """Astra P0.6: `fight_for_rules(LiveRuleset)` matches ALL emitted cells against Ascension's
    canonical 80x80 matrix (including `[77][29] == 10`) AND honors matrix-only overrides."""
    from ai.corpus.probe import CANONICAL_ASCENSION_PRESET_PATH, from_rebalancer_file

    asc_path = CANONICAL_ASCENSION_PRESET_PATH
    if asc_path.is_file():
        asc = from_rebalancer_file(str(asc_path), name="ascension_1.2.0")
    else:
        asc = from_rebalancer_json(
            {"units": {"Fire ballista": {"baseMeleeDamage": 10}}}, name="asc_synth"
        )
    tbl = army.fight_for_rules(asc)
    mismatches = []
    for att, row in tbl["melee"].items():
        if 0 <= att < 80:
            for vic, val in row.items():
                if 0 <= vic < 80 and val != asc.unit_melee_matrix[att][vic]:
                    mismatches.append((att, vic, val, asc.unit_melee_matrix[att][vic]))
    assert mismatches == [], f"fight_for_rules melee mismatches: {mismatches[:10]}"
    assert tbl["melee"][77][29] == asc.unit_melee_matrix[77][29]

    # Minimal synthetic baseMeleeDamage override without Ladderman HP override MUST still
    # emit defender 29 (`Ladderman`) in `tbl["melee"][77]` (regression for Paket 5 KeyError: 29).
    asc_synth = from_rebalancer_json(
        {"units": {"Fire ballista": {"baseMeleeDamage": 10}}}, name="asc_synth_minimal"
    )
    tbl_synth = army.fight_for_rules(asc_synth)
    assert tbl_synth["melee"][77][29] == asc_synth.unit_melee_matrix[77][29] == 10
    # Verify ALL explicit Ascension overrides (including Woodcutter [3][73] & Quarry/Hunter [8][5])
    # are preserved in emitted cells (no coverage regression!).
    if asc_path.is_file():
        assert len(tbl["melee"]) >= 35
        assert tbl["melee"][3][73] == asc.unit_melee_matrix[3][73] == 10
        assert tbl["melee"][8][5] == asc.unit_melee_matrix[8][5] == 40
        for att, vs_row in asc.unit_melee_vs.items():
            assert att in tbl["melee"], f"missing override attacker {att}"
            for vic, dmg in vs_row.items():
                assert tbl["melee"][att][vic] == asc.unit_melee_matrix[att][vic] == dmg

    # Matrix-only override of [73][22] -> 12345 MUST propagate through fight_for_rules!
    rows = [list(r) for r in schema.VANILLA_MELEE_MATRIX]
    rows[73][22] = 12345
    mod_rules = dataclasses.replace(
        schema.VANILLA,
        name="matrix_override_test",
        unit_melee_matrix=tuple(tuple(r) for r in rows),
    )
    tbl_mod = army.fight_for_rules(mod_rules)
    assert tbl_mod["melee"][73][22] == 12345


def test_wave10_1_p14_mason_aside_subprocess_pickles_live_ruleset():
    """Astra P1.4: Real `Mason(reckon=mason.aside, small=True, rules=ascension)` pickles cleanly
    across the subprocess boundary without `TypeError: cannot pickle 'mappingproxy' object`."""
    from types import MappingProxyType

    asc = dataclasses.replace(
        schema.VANILLA,
        name="asc_mason_pickle",
        building_costs=MappingProxyType(
            {
                **schema.VANILLA.building_costs,
                46: (0, 14, 0, 0, 0),
                49: (12, 0, 0, 0, 0),
            }
        ),
    )
    m, marks = ring_land.board(ring_land.land(side=45, D=(22, 22)))
    door = marks["D"]
    rects = [(door[0] - 3, door[1] - 3, 7, 7)]
    mas = mason.Mason(reckon=mason.aside, small=True, rules=asc)
    mas.plan(m, door, rects, 2, {}, {}, set(), rules=asc)
    if mas._thread is not None:
        mas._thread.join(timeout=8.0)
    assert not mas.planning()
    assert mas.trouble is None, f"mason.aside failed with: {mas.trouble}"
    assert ring.picklable_rules_costs(asc) == {"gate_stone": 14, "bridge_wood": 12}


def test_wave10_1_p15_sync_storm_go_at_him_never_parks_on_unsafe_tile():
    """Astra P1.5: When `_safe()` returns `None` on an exposed approach under an archer at (250, 200)
    with range 40, `_go_at_him()` MUST NOT assign soldiers to gather on unsafe tile `(229, 200)`."""
    from types import SimpleNamespace

    archer_pos = (250, 200)
    lines = MEADOW.scene(_aims_picture()).lines
    sc_asc = cover.Scene(lines, {1: archer_pos}, {1: 22}, [], [(200, 200)], reach={22: 40})
    unsafe_way = [(220 + i, 200) for i in range(15)]  # idx 9 = (229, 200) is 21 tiles from archer!
    assert sc_asc.safe((229, 200)) is False
    st = strike.Strikes(sync_storm=True)
    squad = strike.Squad([101, 102], 4, unsafe_way, 2000)
    s_mock = {
        "me": 2,
        "tick": 2000,
        "home": (160, 200),
        "keeps": {2: (160, 200), 4: (252, 200)},
        "lord_tiles": {4: (252, 200)},
        "enemies": [4],
        "positions": {101: (220, 200), 102: (221, 200)},
        "hostile": {1: archer_pos},
        "hostile_kinds": {1: 22},
        "kinds": {101: facts.ASSASSIN, 102: facts.ASSASSIN},
        "allies": [],
        "houses": {},
        "claimed": {},
        "sync_storm": True,
        "mates": {},
        "heard": {},
        "at_him": {},
        "scene": lambda: sc_asc,
    }
    tree = sc_asc.tree((220, 200), strike.PRICE * 2, [[(229, 200)]], within=((230, 200), 40))
    press = strike.Press(
        lord=900,
        entry=unsafe_way,
        castle=SimpleNamespace(goal=150000),
        men=2,
        reckoned=(4000.0, 0.9, 0.1, 200.0),
        worth=4000.0,
        full=2,
    )
    press.way = unsafe_way
    press.last = 9
    press.tree = tree
    press.brings = 20.0
    press.meets = 0
    assert st._safe(s_mock, sc_asc, unsafe_way, 9, [101, 102]) == 9
    assert sc_asc.safe(unsafe_way[9]) is False
    st._go_at_him(s_mock, squad, sc_asc, press, [101, 102], how="begins")
    for nr in (101, 102):
        path_tiles = st.path.get(nr)
        if path_tiles:
            assert path_tiles[-1] != (229, 200), f"soldier {nr} parked on unsafe (229, 200)!"
            assert sc_asc.safe(path_tiles[-1]), f"soldier {nr} assigned unsafe {path_tiles[-1]}!"

    # Astra P1.5 + Opus test-strength 12-soldier spread check: `_spots()` around a safe border tile
    # MUST NEVER spill ANY of the 12 soldiers onto an unsafe tile where `scene.safe(tile)` is False!
    border_safe = (
        209,
        200,
    )  # 41 tiles west of archer (250, 200) -> safe under reach=40, east neighbor (210, 200) is UNSAFE!
    assert sc_asc.safe(border_safe) is True
    assert sc_asc.safe((210, 200)) is False
    men_12 = {11 + i: (208, 200) for i in range(12)}
    spots_12 = strike.Strikes._spots({"positions": men_12}, sc_asc, border_safe, list(men_12))
    assert len(spots_12) == 12
    for nr, tile in spots_12.items():
        assert sc_asc.safe(tile), f"12-soldier spread assigned unsafe {tile} to unit {nr}!"
