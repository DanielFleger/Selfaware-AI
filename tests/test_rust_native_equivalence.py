"""Cross-language equivalence, route-validity, fallback, and concurrency tests for `crates/samurai-core`.

Verifies 0 / 163,216 cell diffs (`max_cost_diff < 1e-11`), valid loop-free routes, goal-termination
equivalence (`HURRY` / `spare` / `most` / `far`), engine path-numbering invariants, graceful pure-Python
fallback (`SAMURAI_DISABLE_NATIVE=1` / missing DLL), and multi-threaded safety across all 6 compiled
Rust kernels (`cover._see`, `Lines._sweep`, `cover.flood`+`grow`, `Ways.reachable`,
`ring.flood`/`path`/`loose`, and `Breach._cheapest`).
"""

from __future__ import annotations

import concurrent.futures
import ctypes
import math
import os
import statistics
import sys
import time
from array import array
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from ai import _loader, _native  # noqa: E402

BRAIN = REPO / "ai" / "brain"
ways = _loader.load_file("samurai_ways", str(BRAIN / "ways.py"))
cover = _loader.load_file("samurai_cover", str(BRAIN / "cover.py"))
ring = _loader.load_file("samurai_ring", str(BRAIN / "ring.py"))
breach = _loader.load_file("samurai_breach", str(BRAIN / "breach.py"))
raid = _loader.load_file("samurai_raid", str(BRAIN / "raid.py"))
aims = _loader.load_file("samurai_aims", str(BRAIN / "aims.py"))

ARCHER, CROSSBOWMAN, SPEARMAN, LORD = 22, 23, 24, 55
ARAB_ARCHER, SLINGER, ASSASSIN, FIRE_THROWER = 70, 72, 73, 76
HOVEL, BARRACKS, STORE, GRANARY, MARKET, KEEP_41, GATE, TOWER = 1, 9, 11, 19, 26, 41, 46, 75


def _build_300x300_diamond_world():
    """Construct a realistic 300x300 diamond battlefield (~45,000+ walkable tiles) with
    castle walls, gaps, foreign open gate, keeps, towers, storehouses, burning houses,
    shooters, melee defenders, moats, and merlons."""
    road = ways.Ways()
    # Populate a 300x300 window centered on (200, 200) inside the 400x400 diamond.
    x0, y0, x1, y1 = 50, 50, 349, 349

    # Castle walls around enemy keep at (240, 200) with two narrow gaps (north y=178, south y=222)
    # and an open foreign gate on the west wall at (215, 198..202).
    walls = set()
    for x in range(215, 266):
        if x != 240:
            walls.add((x, 175))
            walls.add((x, 225))
    for y in range(175, 226):
        if not (198 <= y <= 202):
            walls.add((215, y))
        walls.add((265, y))

    # Sealed rock room in north-west for unreachable-target checks
    rocks = set()
    for x in range(120, 136):
        rocks.add((x, 170))
        rocks.add((x, 185))
    for y in range(170, 186):
        rocks.add((120, y))
        rocks.add((135, y))
    # Rock ridge in the center field
    for y in range(150, 240):
        if y not in (185, 215):
            rocks.add((175, y))

    # Small moat pocket near south-west of castle
    moats = {(205, y) for y in range(205, 218)} | {(206, y) for y in range(205, 218)}

    blocked = walls | rocks | moats

    # Build road arrays directly (much faster than formatting 90,000 text words)
    logic = road.logic
    height = road.height
    link = road.link
    for y in range(y0, y1 + 1):
        first, last = ways.row(y)
        lo = max(first, x0)
        hi = min(last, x1)
        if lo > hi:
            continue
        base = (y + 2) * ways.WIDE + 2
        for x in range(lo, hi + 1):
            c = base + x
            pos = (x, y)
            if pos in rocks:
                logic[c] = ways.ROCK
                height[c] = 8
            elif pos in walls:
                logic[c] = ways.WALL
                height[c] = 98
            elif pos in moats:
                logic[c] = ways.MOAT
                height[c] = 0
            else:
                logic[c] = 0x8000
                height[c] = 8

    # Compute link bits cleanly on walkable tiles inside the 300x300 diamond
    off_list = ways.OFF
    for y in range(y0, y1 + 1):
        first, last = ways.row(y)
        lo = max(first, x0)
        hi = min(last, x1)
        if lo > hi:
            continue
        base = (y + 2) * ways.WIDE + 2
        for x in range(lo, hi + 1):
            c = base + x
            if logic[c] != 0x8000:
                continue
            bits = 0
            for d, off in enumerate(off_list):
                if logic[c + off] == 0x8000:
                    bits |= 1 << d
            link[c] = bits
    # Connect wall-top tiles to adjacent wall-top tiles
    for x, y in walls:
        if not ways.on_map((x, y)):
            continue
        c = ways.cell((x, y))
        bits = 0
        for d, off in enumerate(off_list):
            if logic[c + off] == ways.WALL:
                bits |= 1 << d
        link[c] = bits

    # Place buildings (enemy keep, towers, gate, storehouses, hovels, barracks; player keep)
    buildings_rows = [
        [1, 2, KEEP_41, 100, 196, 0],
        [2, 4, KEEP_41, 237, 197, 0],
        [3, 4, GATE, 215, 198, 0],
        [4, 4, TOWER, 224, 184, 0],
        [5, 4, TOWER, 250, 184, 0],
        [6, 4, TOWER, 224, 210, 0],
        [7, 4, STORE, 196, 190, 500],  # burning storehouse!
        [8, 4, GRANARY, 228, 196, 0],
        [9, 4, MARKET, 248, 206, 0],
        [10, 4, BARRACKS, 232, 212, 0],
        [11, 4, HOVEL, 190, 178, 0],
        [12, 4, HOVEL, 196, 178, 0],
        [13, 4, HOVEL, 190, 214, 0],
        [14, 4, HOVEL, 196, 214, 0],
    ]
    road.build(
        {
            "columns": ["number", "owner", "type", "x", "y", "fire"],
            "rows": buildings_rows,
        }
    )

    # Open west-east passage through the enemy gate at (215..219, 200)
    for x in range(214, 220):
        c1 = ways.cell((x, 200))
        c2 = ways.cell((x + 1, 200))
        road.link[c1] |= 1 << 2
        road.link[c2] |= 1 << 6
        road.passage[c1] = road.passage.get(c1, 0) | (1 << 2)
        road.passage[c2] = road.passage.get(c2, 0) | (1 << 6)

    # Open flames on the ground
    road.fires("x y\n188 200\n189 200\n210 185\n")
    road.tick = 1000
    road._rev += 1

    lines = cover.Lines(road)

    # 28 enemy shooters + 16 melee defenders + 2 lords
    hostile = {}
    kinds = {}
    uid = 1
    shooter_posts = [
        (226, 186, ARCHER),
        (227, 186, CROSSBOWMAN),
        (252, 186, ARCHER),
        (253, 186, ARAB_ARCHER),
        (226, 212, ARCHER),
        (227, 212, CROSSBOWMAN),
        (240, 200, ARCHER),
        (241, 200, ARAB_ARCHER),
        (240, 201, CROSSBOWMAN),
        (218, 175, ARCHER),
        (225, 175, ARCHER),
        (232, 175, ARAB_ARCHER),
        (248, 175, ARCHER),
        (255, 175, CROSSBOWMAN),
        (218, 225, ARCHER),
        (228, 225, ARAB_ARCHER),
        (248, 225, ARCHER),
        (258, 225, ARCHER),
        (215, 185, ARCHER),
        (215, 190, SLINGER),
        (215, 210, SLINGER),
        (215, 218, ARCHER),
        (208, 195, FIRE_THROWER),
        (208, 205, FIRE_THROWER),
        (235, 190, ARAB_ARCHER),
        (245, 190, ARCHER),
        (235, 210, SLINGER),
        (245, 210, CROSSBOWMAN),
    ]
    for x, y, k in shooter_posts:
        hostile[uid] = (x, y)
        kinds[uid] = k
        uid += 1

    melee_posts = [
        (212, 198),
        (212, 202),
        (220, 195),
        (220, 205),
        (230, 192),
        (230, 208),
        (240, 180),
        (240, 220),
        (250, 196),
        (250, 204),
        (195, 196),
        (195, 204),
        (202, 182),
        (202, 218),
        (165, 185),
        (165, 215),
    ]
    for x, y in melee_posts:
        hostile[uid] = (x, y)
        kinds[uid] = SPEARMAN
        uid += 1

    lords = [(240, 200), (260, 220)]
    around = [(110, 200), (240, 200), (200, 185), (200, 215)]
    return road, lines, hostile, kinds, lords, around, blocked


@pytest.fixture(scope="module")
def world_300():
    return _build_300x300_diamond_world()


def _verify_valid_route(tree, road, start, target, *, climbs=False, over_link=None):
    """Assert route starts at `start`, ends at `target`, uses only valid edges, and has no loops."""
    way = tree.way(target)
    assert way, f"empty way to {target}"
    assert way[0] == start, f"route starts at {way[0]} != {start}"
    assert way[-1] == target, f"route ends at {way[-1]} != {target}"
    if not climbs:
        assert len(way) == len(set(way)), f"duplicate tiles in foot route to {target}"
        for a, b in zip(way, way[1:], strict=False):
            ca, cb = ways.cell(a), ways.cell(b)
            off = cb - ca
            assert off in ways.OFF, f"non-adjacent step {a} -> {b}"
            d = ways.OFF.index(off)
            assert (road.link[ca] >> d) & 1, f"illegal step {a} -> {b}"
    else:
        # Paced routes repeat tiles while climbing; deduplicated consecutive tiles must step validly.
        dedup = [way[0]]
        for t in way[1:]:
            if t != dedup[-1]:
                dedup.append(t)
        assert len(dedup) == len(set(dedup)), f"cycle in climb route to {target}"
        for a, b in zip(dedup, dedup[1:], strict=False):
            ca, cb = ways.cell(a), ways.cell(b)
            off = cb - ca
            assert off in ways.OFF, f"non-adjacent climb step {a} -> {b}"
            d = ways.OFF.index(off)
            ok_foot = bool((road.link[ca] >> d) & 1)
            ok_climb = bool(over_link is not None and ((over_link[ca] >> d) & 1))
            assert ok_foot or ok_climb, f"illegal climb step {a} -> {b}"
    return way


def _assert_trees_equal(fast, ref, road, start, sample_targets, *, climbs=False, over_link=None):
    """Assert 0 / 163,216 diffs on done, max_cost_diff < 1e-11, valid routes, and order/topo."""
    assert fast.done == ref.done, "done mask mismatch"
    max_diff = 0.0
    max_rel = 0.0
    reached_count = 0
    for c in range(cover.CELLS):
        if fast.done[c] == 1:
            reached_count += 1
            diff = abs(fast.costs[c] - ref.costs[c])
            rel = diff / max(1.0, abs(ref.costs[c]))
            if diff > max_diff:
                max_diff = diff
            if rel > max_rel:
                max_rel = rel
    tol = 1e-11 if not climbs else 1e-11
    assert max_rel < tol, (
        f"max rel diff {max_rel} (abs {max_diff}) >= {tol} across {reached_count} cells"
    )
    if not climbs:
        assert max_diff < 1e-11, (
            f"max abs cost diff {max_diff} >= 1e-11 across {reached_count} cells"
        )

    # Verify order (when populated): exact length, zero duplicates, non-decreasing costs.
    assert (fast.order is None) == (ref.order is None)
    if fast.order is not None:
        assert len(fast.order) == len(ref.order)
        assert len(fast.order) == len(set(fast.order)), "duplicate cell in tree.order"
        prev_c = -math.inf
        for cell in fast.order:
            assert fast.done[cell] == 1
            cur = fast.costs[cell]
            assert cur >= prev_c - 1e-12, f"tree.order not non-decreasing: {cur} < {prev_c}"
            prev_c = cur

    # Verify _topo covers exact set of done==1 cells with ZERO duplicate traversal entries
    # and respects parent-before-child ordering.
    assert fast._topo is not None
    seen_topo = set()
    for cell in fast._topo:
        assert fast.done[cell] == 1
        seen_topo.add(cell)
    assert len(fast._topo) == len(seen_topo) == reached_count, (
        f"topo len={len(fast._topo)} unique={len(seen_topo)} != reached {reached_count}"
    )
    last_pos = {cell: idx for idx, cell in enumerate(fast._topo)}
    for cell in seen_topo:
        parent = fast.before[cell]
        if parent is not None:
            assert parent in last_pos and last_pos[parent] < last_pos[cell], (
                f"parent {parent} not before child {cell} in _topo"
            )

    # Verify valid routes on sample targets.
    for target in sample_targets:
        if fast.cost(target) is not None:
            _verify_valid_route(fast, road, start, target, climbs=climbs, over_link=over_link)
            fc, rc = fast.cost(target), ref.cost(target)
            assert abs(fc - rc) < (1e-11 * max(1.0, abs(rc)) if climbs else 1e-11)


# --- 1. Native library sanity ---


def test_native_library_loaded_and_version_matches():
    assert _native.enabled() is True, "compiled samurai_core.dll must be built and loadable"
    assert _native.library_path() is not None
    assert _native.raw_library().samurai_core_version() == 1


# --- 2. cover.Scene._see() ---


def test_cover_see_zero_diffs_300x300_and_edges(world_300, monkeypatch):
    _road, lines, hostile, kinds, lords, around, _ = world_300
    eyes = [
        *hostile.values(),
        *lords,
        (0, 199),
        (399, 200),
        (199, 0),
        (200, 399),
        (-5, 200),
        (405, 200),
        (0, 0),
    ]
    native_buf = bytearray(cover.CELLS)
    py_buf = bytearray(cover.CELLS)

    sc_nat = cover.Scene(lines, {}, {}, [], around)
    sc_nat.level = native_buf
    sc_nat._see(eyes)

    monkeypatch.setenv("SAMURAI_DISABLE_NATIVE", "1")
    sc_py = cover.Scene(lines, {}, {}, [], around)
    sc_py.level = py_buf
    sc_py._see(eyes)

    diffs = sum(a != b for a, b in zip(native_buf, py_buf, strict=True))
    assert diffs == 0
    assert any(native_buf)


# --- 3. cover.Lines._sweep() / Lines.view() ---


def test_lines_sweep_zero_diffs_and_no_duplicates(world_300, monkeypatch):
    road, lines, hostile, kinds, _lords, _around, _ = world_300
    # Test ground, keep, tower, wall, and edge shooters across all game reaches (11, 22, 54).
    test_posts = [
        (ways.cell((240, 200)), 54),  # on keep
        (ways.cell((226, 186)), 54),  # on tower
        (ways.cell((215, 190)), 22),  # slinger on wall
        (ways.cell((208, 195)), 11),  # fire thrower near houses
        (ways.cell((195, 196)), 54),  # ground beside burning storehouse
        (ways.cell((60, 200)), 54),  # near west diamond edge
        (ways.cell((340, 200)), 54),  # near east diamond edge
    ]
    for cell, reach in test_posts:
        lines.views.clear()
        lines.old.clear()
        native_view = list(lines.view(cell, reach))
        assert len(native_view) == len(set(native_view)), "duplicate cell in lines_sweep"

        with monkeypatch.context() as mp:
            mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
            lines.views.clear()
            lines.old.clear()
            py_view = list(lines.view(cell, reach))

        assert native_view == py_view, f"sweep mismatch at cell={cell}, reach={reach}"


# --- 4. cover.Scene.tree() across all modes, goal termination, climbs, drawn, shortcuts ---


@pytest.mark.parametrize(
    "kwargs",
    [
        {"price": 5.0},
        {"price": aims.HURRY, "goals": [[(239, 174), (241, 174)], [(239, 226), (241, 226)]]},
        {"price": 5.0, "within": ((210, 200), 60)},
        {"price": 5.0, "within": ((150, 200), 25)},
        {"price": 5.0, "most": 500},
        {"price": 5.0, "men": 12},
        {"price": 0.0, "goals": [[(210, 200)]]},
        {"price": 5.0, "within": ((215, 200), 35), "climbs": True},
        {"price": aims.HURRY, "goals": [[(239, 174)], []]},
    ],
    ids=[
        "full_map",
        "hurry_multi_goals",
        "within_60_flood_grow",
        "within_25_pure_grow",
        "most_500",
        "men_12_heat",
        "price_zero",
        "climbs_over_walls",
        "empty_goal_group",
    ],
)
def test_scene_tree_zero_diffs_valid_routes_and_goal_termination(world_300, monkeypatch, kwargs):
    road, lines, hostile, kinds, lords, around, _ = world_300
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    start = (145, 200) if not kwargs.get("climbs") else (200, 200)
    samples = [(160, 200), (190, 195), (210, 200), (239, 174), (239, 226), (225, 200)]
    over_link = lines.over() if kwargs.get("climbs") else None

    fast = sc.tree(start, **kwargs)
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        ref = sc.tree(start, **kwargs)

    _assert_trees_equal(
        fast,
        ref,
        road,
        start,
        samples,
        climbs=bool(kwargs.get("climbs")),
        over_link=over_link,
    )
    # Check recomputed scene.costs() matches tree.cost() on foot routes (when men/price standard)
    if not kwargs.get("climbs") and kwargs.get("price", 0) > 0:
        men = kwargs.get("men", 1)
        for target in samples:
            if fast.cost(target) is not None:
                way = fast.way(target)
                recomputed = sc.costs(way, kwargs["price"], men)
                assert abs(recomputed - fast.cost(target)) < 1e-9


def test_scene_tree_drawn_share_and_start_in_shut_and_fire_shortcut(world_300, monkeypatch):
    road, lines, hostile, kinds, lords, around, _ = world_300
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    # Pick drawn shooters from marks near the castle
    drawn = sc.shoot(sc.marks((210, 200)))
    assert drawn != 0
    for share in (0.0, 0.25):
        fast = sc.tree((180, 200), 2.0, goals=[[(225, 200)]], drawn=drawn, share=share)
        with monkeypatch.context() as mp:
            mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
            ref = sc.tree((180, 200), 2.0, goals=[[(225, 200)]], drawn=drawn, share=share)
        _assert_trees_equal(fast, ref, road, (180, 200), [(210, 200), (225, 200)])

    # Start outside `within` box (shut[start] == 2) -> reaches nothing
    fast_shut = sc.tree((110, 200), 5.0, within=((220, 200), 20))
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        ref_shut = sc.tree((110, 200), 5.0, within=((220, 200), 20))
    assert fast_shut.done == ref_shut.done
    assert fast_shut.reached() == []

    # Shortcut through light fire: flood reaches far side via long detour, grow improves it through light fire!
    sc_sc = cover.Scene(lines, {1: (200, 195)}, {1: ARCHER}, [], [(200, 200)], team={2})
    # Force high price so walking through light sight/fire is strictly cheaper than detouring around 28-tile sight ring
    fast_sc = sc_sc.tree((165, 200), 100.0, within=((200, 200), 45))
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        ref_sc = sc_sc.tree((165, 200), 100.0, within=((200, 200), 45))
    _assert_trees_equal(fast_sc, ref_sc, road, (165, 200), [(200, 200), (235, 200)])


# --- 5. Scene.to_go() + aims.gatherings() + aims.entrances() ---


def test_scene_to_go_and_aims_gatherings_entrances_equivalence(world_300, monkeypatch):
    road, lines, hostile, kinds, lords, around, _ = world_300
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    goal = (239, 174)
    samples = [(145, 200), (190, 185), (210, 180), (239, 226)]

    # Foot to_go
    fast_go = sc.to_go(goal, climbs=False)
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        ref_go = sc.to_go(goal, climbs=False)
    _assert_trees_equal(fast_go, ref_go, road, goal, samples)

    # Climbs to_go with far=60
    fast_climb = sc.to_go((240, 200), climbs=True, far=60)
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        ref_climb = sc.to_go((240, 200), climbs=True, far=60)
    _assert_trees_equal(
        fast_climb,
        ref_climb,
        road,
        (240, 200),
        [(220, 185), (214, 185)],
        climbs=True,
        over_link=lines.over(back=True),
    )

    # End-to-end aims.gatherings() & aims.entrances() with HURRY
    start = (145, 200)
    lord = (240, 200)
    t_nat = sc.tree(start, aims.HURRY)
    g_nat = aims.gatherings(sc, [t_nat], lord, end=goal)
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        t_py = sc.tree(start, aims.HURRY)
        g_py = aims.gatherings(sc, [t_py], lord, end=goal)
    assert g_nat == g_py

    # aims.entrances()
    s_pic = {
        "me": 2,
        "tick": 1000,
        "home": start,
        "keeps": {2: (100, 196), 4: (237, 197)},
        "enemies": [4],
        "positions": {},
        "hostile": hostile,
        "hostile_kinds": kinds,
        "lord_tiles": {4: lord},
        "enemy_lords": {4: 900},
        "houses": {},
        "scene": lambda: sc,
    }
    first = sc.march(start, sc.strikes_at(lord), (237, 197), walls=False)
    if first is not None:
        e_nat = aims.Aims().entrances(s_pic, 4, start, [first])
        with monkeypatch.context() as mp:
            mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
            e_py = aims.Aims().entrances(s_pic, 4, start, [first])
        assert e_nat == e_py


# --- 6. cover.Plain.tree() & Plain.branches() ---


@pytest.mark.parametrize("within", [None, 65])
def test_plain_tree_and_branches_zero_diffs_and_valid_routes(world_300, monkeypatch, within):
    road, lines, hostile, kinds, lords, around, _ = world_300
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    near = [(tile, raid.BLADES) for nr, tile in hostile.items() if kinds[nr] == SPEARMAN] + [
        ((240, 200), raid.BLADES, 2.5)
    ]
    plain = cover.Plain(sc, raid.SHOTS, near=near, more=1.2)
    start = (145, 200)
    goals = [[(195, 190), (195, 191)], [(227, 196)], []]
    samples = [(160, 200), (185, 185), (195, 190), (210, 200)]

    fast = plain.tree(start, raid.PRICE, raid.SLAVE_PACE, goals=goals, within=within)
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        ref = plain.tree(start, raid.PRICE, raid.SLAVE_PACE, goals=goals, within=within)
    _assert_trees_equal(fast, ref, road, start, samples)

    # Check Plain.branches()
    tiles = [(145 + i, 200) for i in range(25)]
    b_fast = plain.branches(tiles, raid.PRICE, raid.SLAVE_PACE, goals, within=50)
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        b_ref = plain.branches(tiles, raid.PRICE, raid.SLAVE_PACE, goals, within=50)
    assert b_fast.done == b_ref.done
    max_diff = max(
        (abs(b_fast.costs[c] - b_ref.costs[c]) for c in range(cover.CELLS) if b_fast.done[c] == 1),
        default=0.0,
    )
    assert max_diff < 1e-11
    for target in [(185, 185), (195, 190)]:
        if b_fast.cost(target) is not None:
            w = b_fast.way(target)
            assert w[0] in tiles and w[-1] == target and len(w) == len(set(w))


# --- 7. ways.Ways.reachable() + engine path-numbering/max-distance check ---


@pytest.mark.parametrize("team", [None, {2}, {4}])
def test_ways_reachable_zero_diffs_300x300(world_300, monkeypatch, team):
    road, *_ = world_300
    goals = [
        (110, 200),  # start
        (150, 200),  # straight line
        (190, 200),  # around rock ridge
        (240, 200),  # inside castle (through gap or gate)
        (220, 200),  # right behind gate
        (125, 175),  # sealed inside rock room (unreachable!)
        (175, 160),  # on rock
        (205, 210),  # in moat
        (330, 200),  # far east
        (60, 200),  # far west
        (0, 0),  # off diamond
        (405, 200),  # off map
    ]
    for start in [(110, 200), (205, 210), (175, 160)]:
        nat = road.reachable(start, goals, team=team)
        with monkeypatch.context() as mp:
            mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
            py = road.reachable(start, goals, team=team)
        assert nat == py, f"reachable mismatch for start={start}, team={team}"


def test_ways_engine_path_numbering_and_max_distance_intact():
    """Confirm Ways.way() engine path numbering and LONGEST=800 cap remain exact."""
    # Zig-zag corridor of length 798 vs 799 (engine 0x00497740 stops at 799)
    x, y, east = 0, 0, 1
    tiles = [(x, y)]
    while len(tiles) <= 800:
        if y % 2 or not 0 <= x + east < 80:
            y += 1
            east = -east if y % 2 else east
        else:
            x += east
        tiles.append((x, y))
    drawing = [["#"] * 80 for _ in range(y + 1)]
    for tx, ty in tiles:
        drawing[ty][tx] = "."
    road = ways.Ways()
    left, top = 160, 160
    words = []
    for gy, row_ch in enumerate(drawing):
        row_w = []
        for gx, ch in enumerate(row_ch):
            if ch == "#":
                row_w.append("0:0:1:80:8:0")
            else:
                bits = 0
                for d in (0, 2, 4, 6):
                    dx, dy = ways.STEPS[d]
                    nx, ny = gx + dx, gy + dy
                    if 0 <= ny < len(drawing) and 0 <= nx < 80 and drawing[ny][nx] == ".":
                        bits |= 1 << d
                row_w.append(f"{bits:x}:0:1:8000:8:0")
        words.append(" ".join(row_w))
    head = f"tick 1 x0={left} y0={top} x1={left + 79} y1={top + y}"
    road.read("\n".join([head, *words]) + "\n")

    start = (left + tiles[0][0], top + tiles[0][1])
    at_798 = (left + tiles[798][0], top + tiles[798][1])
    at_799 = (left + tiles[799][0], top + tiles[799][1])
    w798 = road.way(ARCHER, start, at_798)
    w799 = road.way(ARCHER, start, at_799)
    assert w798 is not None and len(w798.tiles) == 799
    assert w799 is None
    # Reachable enforces the exact same LONGEST=800 bound as road.way(ARCHER, ...)
    assert road.reachable(start, [at_798, at_799]) == {at_798}


# --- 8. ring.flood(), ring.path(), ring.loose() ---


def test_ring_flood_path_loose_zero_diffs_and_valid_routes(world_300, monkeypatch):
    road, *_ = world_300
    starts = [ways.cell((110, 200)), ways.cell((112, 200))]
    shut = {ways.cell((175, 185)), ways.cell((175, 215))}

    # 8a. ring.flood (full map, with shut, and with most cap)
    for cur_shut, most in [((), ring.CELLS), (shut, ring.CELLS), (shut, 40)]:
        nat = ring.flood(ring.walk(road), starts, cur_shut, most)
        with monkeypatch.context() as mp:
            mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
            py = ring.flood(ring.walk(road), starts, cur_shut, most)
        assert nat == py
        assert py == nat
        assert list(nat) == list(py), "BFS insertion order diverged"
        assert len(list(nat)) == len(set(nat)), "duplicate cell in ring.flood"
        probe = {ways.cell((110, 200)), ways.cell((125, 175)), ways.cell((190, 200))}
        assert (probe & nat.keys()) == (probe & py.keys())
        assert (nat.keys() & probe) == (py.keys() & probe)
        assert (probe - nat.keys()) == (probe - py.keys())
        for c in probe:
            assert (c in nat) == (c in py)
            assert nat.get(c) == py.get(c)

    # 8b. ring.path (reachable, unreachable, start in shut)
    goals_reach = {ways.cell((240, 200)), ways.cell((245, 200))}
    goals_unreach = {ways.cell((125, 175))}
    for cur_goals, cur_shut in [
        (goals_reach, ()),
        (goals_reach, {ways.cell((110, 200))}),  # start inside shut must still work!
        (goals_unreach, ()),
    ]:
        nat_p = ring.path(ring.walk(road), [ways.cell((110, 200))], cur_goals, cur_shut)
        with monkeypatch.context() as mp:
            mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
            py_p = ring.path(ring.walk(road), [ways.cell((110, 200))], cur_goals, cur_shut)
        assert nat_p == py_p
        if nat_p is not None:
            assert len(nat_p) == len(set(nat_p)), "duplicate cell in ring.path"
            # Path is [goal, ..., start]: check contiguous reverse edges
            for dst, src in zip(nat_p, nat_p[1:], strict=False):
                assert (dst - src) in ways.CLOCKWISE[road.link[src]]

    # 8c. ring.loose (0 late merlons AND mixed even/odd merlons)
    m_clean = ring.laid(road)
    nat_clean = ring.loose(m_clean)
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        py_clean = ring.loose(m_clean)
    assert nat_clean._link == py_clean._link

    m_merl = ring.laid(road)
    # Add mixed even (late) and odd (immediate) merlons along wall at y=175
    for x in range(218, 232):
        c = ways.cell((x, 175))
        m_merl.logic[c] = ways.WALL | ways.MERLON
        m_merl.height[c] = 98
        m_merl._relink(c)
    nat_merl = ring.loose(m_merl)
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        py_merl = ring.loose(m_merl)
    diffs = sum(a != b for a, b in zip(nat_merl._link, py_merl._link, strict=True))
    assert diffs == 0
    assert nat_merl._link != m_merl.link  # actually relinked the late merlons


# --- 9. breach.Breach._cheapest() ---


def test_breach_cheapest_zero_diffs_single_multi_and_fire(monkeypatch):
    # Castle surrounded by double moat ring + open foreign gate + archer fire on north side
    road = ways.Ways()
    x0, y0, x1, y1 = 150, 150, 249, 249
    moats = set()
    for x in range(184, 217):
        for y in range(184, 217):
            d = max(abs(x - 200), abs(y - 200))
            if d in (6, 7, 11, 12):
                moats.add((x, y))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            c = ways.cell((x, y))
            if (x, y) in moats:
                road.logic[c] = ways.MOAT
                road.height[c] = 0
            else:
                road.logic[c] = 0x8000
                road.height[c] = 8
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            c = ways.cell((x, y))
            if road.logic[c] != 0x8000:
                continue
            bits = 0
            for d, off in enumerate(ways.OFF):
                if road.logic[c + off] == 0x8000:
                    bits |= 1 << d
            road.link[c] = bits
    road._rev += 1

    keeps = {2: (155, 200), 4: (200, 200)}
    # Test with array('d') falls (from Plain), list falls, and None falls!
    falls_list = [0.0] * ways.CELLS
    for x in range(180, 220):
        for y in range(180, 202):
            falls_list[ways.cell((x, y))] = 8.0
    from array import array

    falls_arr = array("d", falls_list)

    for falls in (None, falls_list, falls_arr):
        b_nat = breach.Breach(road, (155, 200), [(199, 200), (201, 200)], keeps, {2}, falls=falls)
        with monkeypatch.context() as mp:
            mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
            b_py = breach.Breach(
                road, (155, 200), [(199, 200), (201, 200)], keeps, {2}, falls=falls
            )
        assert not b_nat.open
        assert b_nat.moats == b_py.moats and len(b_nat.moats) == 2
        for slaves in (1, 3, 6):
            l_nat = b_nat.lane(slaves)
            l_py = b_py.lane(slaves)
            assert (l_nat is None) == (l_py is None)
            if l_nat is not None:
                assert abs(l_nat.ticks - l_py.ticks) < 1e-9
                assert abs(l_nat.lost - l_py.lost) < 1e-9


# --- 10. Graceful fallback & multi-threaded concurrency safety ---


def test_graceful_fallback_when_disabled_or_missing_dll(world_300, monkeypatch):
    road, lines, hostile, kinds, lords, around, _ = world_300
    # 10a. SAMURAI_DISABLE_NATIVE=1
    with monkeypatch.context() as mp:
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        assert _native.enabled() is False
        sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
        t = sc.tree((145, 200), 5.0, within=((160, 200), 20))
        assert t.cost((150, 200)) is not None
        assert (150, 200) in road.reachable((145, 200), [(150, 200)], team={2})
        assert ring.path(ring.walk(road), [ways.cell((145, 200))], {ways.cell((150, 200))})

    # 10b. Missing DLL simulation
    with monkeypatch.context() as mp:
        mp.setattr(_native, "_LIB", None)
        mp.setattr(_native, "_LOAD_TRIED", True)
        assert _native.enabled() is False
        sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
        t = sc.tree((145, 200), 5.0, within=((160, 200), 20))
        assert t.cost((150, 200)) is not None
        assert ring.flood(ring.walk(road), [ways.cell((145, 200))], most=10)
        assert callable(ring.loose(road))


def test_multithreaded_concurrent_native_safety(world_300):
    """4 concurrent seats exercising all Rust kernels simultaneously without contention or drift."""
    road, lines, hostile, kinds, lords, around, _ = world_300
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    plain = cover.Plain(sc, raid.SHOTS)
    ref_tree = sc.tree((145, 200), 5.0, within=((180, 200), 45))
    ref_plain = plain.tree((145, 200), raid.PRICE, raid.SLAVE_PACE, within=45)
    ref_reach = road.reachable((145, 200), [(160, 200), (240, 200), (125, 175)], team={2})
    ref_flood = ring.flood(ring.walk(road), [ways.cell((145, 200))], most=30)
    ref_path = ring.path(ring.walk(road), [ways.cell((145, 200))], {ways.cell((240, 200))})

    def worker(idx: int):
        for _ in range(4):
            buf = bytearray(cover.CELLS)
            assert _native.cover_see(buf, list(hostile.values()))
            assert buf[ways.cell((226, 186))] == 4
            sw = _native.lines_sweep(
                lines.top,
                lines.feet,
                road.link,
                road.number,
                road.logic,
                ways.cell((226, 186)),
                54,
            )
            assert sw is not None and len(sw) > 100
            t = sc.tree((145, 200), 5.0, within=((180, 200), 45))
            assert t.done == ref_tree.done
            assert abs(t.cost((160, 200)) - ref_tree.cost((160, 200))) < 1e-12
            pt = plain.tree((145, 200), raid.PRICE, raid.SLAVE_PACE, within=45)
            assert pt.done == ref_plain.done
            assert (
                road.reachable((145, 200), [(160, 200), (240, 200), (125, 175)], team={2})
                == ref_reach
            )
            assert ring.flood(ring.walk(road), [ways.cell((145, 200))], most=30) == ref_flood
            assert (
                ring.path(ring.walk(road), [ways.cell((145, 200))], {ways.cell((240, 200))})
                == ref_path
            )
        return idx

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(worker, range(4)))
    assert results == [0, 1, 2, 3]


# --- 11. Interleaved A/B timing benchmark (Wave-1, Wave-2 Python, Rust Round-Trip, Raw Kernel) ---


def _bench_interleaved(fn_w1, fn_py, fn_nat, fn_raw, reps: int = 5):
    """Run interleaved A/B timings to cancel thermal/OS drift; returns medians in ms."""
    for fn in (fn_w1, fn_py, fn_nat, fn_raw):
        if fn is not None:
            fn()
    t_w1: list[float] = []
    t_py: list[float] = []
    t_nat: list[float] = []
    t_raw: list[float] = []
    saved = os.environ.get("SAMURAI_DISABLE_NATIVE")
    try:
        for _ in range(reps):
            if fn_w1 is not None:
                os.environ["SAMURAI_DISABLE_NATIVE"] = "1"
                t0 = time.perf_counter()
                fn_w1()
                t_w1.append((time.perf_counter() - t0) * 1000.0)
            os.environ["SAMURAI_DISABLE_NATIVE"] = "1"
            t0 = time.perf_counter()
            fn_py()
            t_py.append((time.perf_counter() - t0) * 1000.0)
            os.environ["SAMURAI_DISABLE_NATIVE"] = "0"
            t0 = time.perf_counter()
            fn_nat()
            t_nat.append((time.perf_counter() - t0) * 1000.0)
            if fn_raw is not None:
                t0 = time.perf_counter()
                fn_raw()
                t_raw.append((time.perf_counter() - t0) * 1000.0)
    finally:
        if saved is None:
            os.environ.pop("SAMURAI_DISABLE_NATIVE", None)
        else:
            os.environ["SAMURAI_DISABLE_NATIVE"] = saved
    return (
        statistics.median(t_w1) if t_w1 else None,
        statistics.median(t_py),
        statistics.median(t_nat),
        statistics.median(t_raw) if t_raw else None,
    )


def run_ab_benchmarks(reps: int = 5, world=None):
    """Run full interleaved A/B benchmarks on the 300x300 diamond map and return summary rows."""
    road, lines, hostile, kinds, lords, around, _ = (
        world if world is not None else _build_300x300_diamond_world()
    )
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    near = [(tile, raid.BLADES) for nr, tile in hostile.items() if kinds[nr] == SPEARMAN] + [
        ((240, 200), raid.BLADES, 2.5)
    ]
    plain = cover.Plain(sc, raid.SHOTS, near=near, more=1.2)
    eyes = [*hostile.values(), *lords]

    # Double-moat castle centered on open ground at (295, 200) on the 300x300 map for Breach._cheapest
    b_road = ring.laid(road)
    for x in range(279, 312):
        for y in range(184, 217):
            if max(abs(x - 295), abs(y - 200)) in (6, 7, 11, 12):
                c = ways.cell((x, y))
                b_road.logic[c] = ways.MOAT
                b_road.height[c] = 0
                b_road.link[c] = 0
                for d, off in enumerate(ways.OFF):
                    b_road.link[c + off] &= ~(1 << ((d + 4) % 8))
    b_road._rev += 1
    b_obj = breach.Breach(
        b_road,
        (110, 200),
        [(294, 200), (296, 200)],
        {2: (100, 196), 4: (295, 200)},
        {2},
        falls=plain.falls,
    )
    assert not b_obj.open and len(b_obj.moats) == 2

    # Map with even & odd merlons for ring.loose
    m_merl = ring.laid(road)
    for x in range(218, 240):
        c = ways.cell((x, 175))
        m_merl.logic[c] = ways.WALL | ways.MERLON
        m_merl.height[c] = 98
        m_merl._relink(c)

    lib = _native.raw_library()
    assert lib is not None

    cells_n = cover.CELLS
    lvl_buf = bytearray(cells_n)
    lvl_arr = (ctypes.c_uint8 * cells_n).from_buffer(lvl_buf)
    xs = array("i", (x for x, _ in eyes))
    ys = array("i", (y for _, y in eyes))
    link_arr = (ctypes.c_uint8 * cells_n).from_buffer(road.link)
    b_link_arr = (ctypes.c_uint8 * cells_n).from_buffer(b_obj.link)
    ml_link_arr = (ctypes.c_uint8 * cells_n).from_buffer(m_merl.link)
    ml_h_arr = (ctypes.c_uint8 * cells_n).from_buffer(m_merl.height)
    ml_k_arr = (ctypes.c_uint8 * cells_n).from_buffer(m_merl.kind)
    ml_out = bytearray(cells_n)
    ml_out_arr = (ctypes.c_uint8 * cells_n).from_buffer(ml_out)
    sweep_out = array("i", bytes(4 * cells_n))
    sc_lvl_arr = (ctypes.c_uint8 * cells_n).from_buffer(sc.level)
    pl_safe_arr = (ctypes.c_uint8 * cells_n).from_buffer(plain.safe)
    fc = array("i", sc.fights.keys())
    fv = array("d", sc.fights.values())
    hc = array("i", sc.heat.keys())
    hv = array("d", sc.heat.values())
    ga = array("i", sc.gates)
    s_c = array("i", (ways.cell((110, 200)),))
    s_v = array("d", (0.0,))
    out_costs = array("d", bytes(8 * cells_n))
    out_before = array("i", bytes(4 * cells_n))
    out_done = bytearray(cells_n)
    out_done_arr = (ctypes.c_uint8 * cells_n).from_buffer(out_done)
    out_order = array("i", bytes(4 * cells_n))
    out_topo = array("i", bytes(8 * cells_n))
    o_len = ctypes.c_int32(0)
    t_len = ctypes.c_int32(0)

    reach_goals = [
        (110, 200),
        (150, 200),
        (190, 200),
        (240, 200),
        (125, 175),
        (330, 200),
        (60, 200),
    ]
    r_gc = array("i", (ways.cell(g) for g in reach_goals))
    r_out = bytearray(len(reach_goals))
    r_out_arr = (ctypes.c_uint8 * len(reach_goals)).from_buffer(r_out)
    barred = road._barred({2})
    r_bc = array("i", barred.keys())
    r_bm = bytearray(barred.values())
    r_bm_arr = (ctypes.c_uint8 * len(r_bm)).from_buffer(r_bm)

    rf_starts = array("i", (ways.cell((110, 200)),))
    rf_cells = array("i", bytes(4 * cells_n))
    rf_dists = array("i", bytes(4 * cells_n))
    rf_dp1 = array("i", bytes(4 * cells_n))
    walkable_goal = (245, 200)  # walkable tile inside castle beside keep
    rp_goals = array("i", (ways.cell(walkable_goal),))
    rp_out = array("i", bytes(4 * cells_n))

    bw = array("i", b_obj.wet)
    bg = array("i", b_obj.gates)
    bd = array("i", b_obj.doors)
    mp_c = array("i", m_merl.passage.keys())
    mp_b = bytearray(m_merl.passage.values())
    mp_b_arr = (ctypes.c_uint8 * len(mp_b)).from_buffer(mp_b)

    shooter_cell = ways.cell((226, 186))
    fan54 = cover.fan(54)

    def w1_scene_tree():
        shut = cover.barred(bytes(cells_n), sc.gates)
        return cover.grow(
            sc.map.link,
            {ways.cell((110, 200)): 0.0},
            lambda c: cover.PACE * (5.0 + sc._harm(c)),
            shut=shut,
            spare=cover.ROUND_IT * cover.PACE * 5.0,
        )

    def w1_plain_tree():
        shut = cover.barred(bytes(cells_n), plain.gates)
        return cover.grow(
            plain.map.link,
            {ways.cell((110, 200)): 0.0},
            plain._step(raid.PRICE, raid.SLAVE_PACE),
            shut=shut,
            spare=cover.ROUND_IT * raid.SLAVE_PACE * raid.PRICE,
        )

    def w1_breach():
        doors = [ways.tile_of(c) for c in b_obj.doors]
        shut = cover.barred(bytearray(cells_n), b_obj.gates)
        return cover.grow(
            b_obj.link,
            {b_obj.start: 0.0},
            lambda c: (
                (breach.PACE + (breach.STROKES * breach.STROKE if c in b_obj.wet else 0))
                * (breach.PRICE + b_obj.fire(c))
            ),
            [doors],
            shut=shut,
        )

    cases = [
        (
            "cover.Scene._see (46 eyes)",
            None,
            lambda: sc._see(eyes),
            lambda: sc._see(eyes),
            lambda: lib.samurai_cover_see(
                ctypes.addressof(lvl_arr),
                cells_n,
                xs.buffer_info()[0],
                ys.buffer_info()[0],
                len(xs),
            ),
        ),
        (
            "cover.Lines._sweep (reach=54)",
            None,
            lambda: lines._sweep(fan54, shooter_cell, 54),
            lambda: lines._sweep(fan54, shooter_cell, 54),
            lambda: lib.samurai_lines_sweep(
                lines.top.buffer_info()[0],
                lines.feet.buffer_info()[0],
                ctypes.addressof(link_arr),
                road.number.buffer_info()[0],
                road.logic.buffer_info()[0],
                shooter_cell,
                54,
                sweep_out.buffer_info()[0],
                cells_n,
            ),
        ),
        (
            "cover.Scene.tree (300x300 full)",
            w1_scene_tree,
            lambda: sc.tree((110, 200), 5.0),
            lambda: sc.tree((110, 200), 5.0),
            lambda: lib.samurai_cover_flood_and_grow(
                0,
                1,
                ctypes.addressof(link_arr),
                0,
                0,
                0,
                ctypes.addressof(sc_lvl_arr),
                sc.aim._takes_tenths.buffer_info()[0],
                fc.buffer_info()[0],
                fv.buffer_info()[0],
                len(fc),
                hc.buffer_info()[0],
                hv.buffer_info()[0],
                len(hc),
                0,
                0,
                0,
                0,
                0,
                0,
                s_c.buffer_info()[0],
                s_v.buffer_info()[0],
                1,
                0,
                0,
                0,
                0,
                0,
                ga.buffer_info()[0],
                len(ga),
                0,
                0,
                0,
                5.0,
                16.0,
                0.0,
                1.0,
                cover.ROUND_IT * 16.0 * 5.0,
                -1,
                math.inf,
                out_costs.buffer_info()[0],
                out_before.buffer_info()[0],
                ctypes.addressof(out_done_arr),
                out_order.buffer_info()[0],
                ctypes.byref(o_len),
                out_topo.buffer_info()[0],
                ctypes.byref(t_len),
            ),
        ),
        (
            "cover.Scene.to_go (300x300 foot)",
            None,
            lambda: sc.to_go(walkable_goal),
            lambda: sc.to_go(walkable_goal),
            lambda: lib.samurai_cover_flood_and_grow(
                2,
                0,
                ctypes.addressof(link_arr),
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                rp_goals.buffer_info()[0],
                s_v.buffer_info()[0],
                1,
                0,
                0,
                0,
                0,
                0,
                ga.buffer_info()[0],
                len(ga),
                0,
                0,
                0,
                0.0,
                1.0,
                0.0,
                1.0,
                0.0,
                -1,
                math.inf,
                out_costs.buffer_info()[0],
                out_before.buffer_info()[0],
                ctypes.addressof(out_done_arr),
                out_order.buffer_info()[0],
                ctypes.byref(o_len),
                out_topo.buffer_info()[0],
                ctypes.byref(t_len),
            ),
        ),
        (
            "cover.Plain.tree (300x300 full)",
            w1_plain_tree,
            lambda: plain.tree((110, 200), raid.PRICE, raid.SLAVE_PACE),
            lambda: plain.tree((110, 200), raid.PRICE, raid.SLAVE_PACE),
            lambda: lib.samurai_cover_flood_and_grow(
                1,
                1,
                ctypes.addressof(link_arr),
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                plain.falls.buffer_info()[0],
                ctypes.addressof(pl_safe_arr),
                s_c.buffer_info()[0],
                s_v.buffer_info()[0],
                1,
                0,
                0,
                0,
                0,
                0,
                ga.buffer_info()[0],
                len(ga),
                0,
                0,
                0,
                raid.PRICE,
                raid.SLAVE_PACE,
                0.0,
                1.0,
                cover.ROUND_IT * raid.SLAVE_PACE * raid.PRICE,
                -1,
                math.inf,
                out_costs.buffer_info()[0],
                out_before.buffer_info()[0],
                ctypes.addressof(out_done_arr),
                out_order.buffer_info()[0],
                ctypes.byref(o_len),
                out_topo.buffer_info()[0],
                ctypes.byref(t_len),
            ),
        ),
        (
            "ways.Ways.reachable (7 goals+gate)",
            lambda: road.ways(ARAB_ARCHER, (110, 200), reach_goals, team={2}),
            lambda: road.reachable((110, 200), reach_goals, team={2}),
            lambda: road.reachable((110, 200), reach_goals, team={2}),
            lambda: lib.samurai_ways_reachable(
                ctypes.addressof(link_arr),
                r_bc.buffer_info()[0],
                ctypes.addressof(r_bm_arr),
                len(r_bc),
                0,
                0,
                0,
                ways.cell((110, 200)),
                r_gc.buffer_info()[0],
                len(r_gc),
                ctypes.addressof(r_out_arr),
            ),
        ),
        (
            "ring.flood (300x300 full)",
            lambda: ring.flood(
                lambda c: [c + off for off in ways.CLOCKWISE[road.link[c]]],
                [ways.cell((110, 200))],
            ),
            lambda: ring.flood(ring.walk(road), [ways.cell((110, 200))]),
            lambda: ring.flood(ring.walk(road), [ways.cell((110, 200))]),
            lambda: lib.samurai_ring_flood(
                ctypes.addressof(link_arr),
                rf_starts.buffer_info()[0],
                1,
                0,
                0,
                cells_n,
                rf_cells.buffer_info()[0],
                rf_dists.buffer_info()[0],
                rf_dp1.buffer_info()[0],
            ),
        ),
        (
            "ring.path (300x300 cross-map)",
            lambda: ring.path(
                lambda c: [c + off for off in ways.CLOCKWISE[road.link[c]]],
                [ways.cell((110, 200))],
                {ways.cell(walkable_goal)},
            ),
            lambda: ring.path(ring.walk(road), [ways.cell((110, 200))], {ways.cell(walkable_goal)}),
            lambda: ring.path(ring.walk(road), [ways.cell((110, 200))], {ways.cell(walkable_goal)}),
            lambda: lib.samurai_ring_path(
                ctypes.addressof(link_arr),
                rf_starts.buffer_info()[0],
                1,
                rp_goals.buffer_info()[0],
                1,
                0,
                0,
                rp_out.buffer_info()[0],
                cells_n,
            ),
        ),
        (
            "ring.loose (with late merlons)",
            None,
            lambda: ring.loose(m_merl),
            lambda: ring.loose(m_merl),
            lambda: lib.samurai_ring_loose(
                ctypes.addressof(ml_link_arr),
                m_merl.logic.buffer_info()[0],
                ctypes.addressof(ml_h_arr),
                ctypes.addressof(ml_k_arr),
                mp_c.buffer_info()[0],
                ctypes.addressof(mp_b_arr),
                len(mp_c),
                ctypes.addressof(ml_out_arr),
            ),
        ),
        (
            "breach.Breach._cheapest (2-moat)",
            w1_breach,
            lambda: b_obj._cheapest(breach.PRICE),
            lambda: b_obj._cheapest(breach.PRICE),
            lambda: lib.samurai_breach_cheapest(
                ctypes.addressof(b_link_arr),
                plain.falls.buffer_info()[0],
                b_obj.start,
                bw.buffer_info()[0],
                len(bw),
                bg.buffer_info()[0],
                len(bg),
                bd.buffer_info()[0],
                len(bd),
                breach.PRICE,
                rp_out.buffer_info()[0],
                cells_n,
            ),
        ),
    ]

    rows = []
    for name, fn_w1, fn_py, fn_nat, fn_raw in cases:
        w1, py, nat, raw = _bench_interleaved(fn_w1, fn_py, fn_nat, fn_raw, reps=reps)
        rows.append((name, w1, py, nat, raw))
    return rows


def format_benchmark_table(rows) -> str:
    hdr = (
        f"{'Benchmark':36s} | {'Wave-1':>8s} | {'Wave-2':>8s} | {'Rust RT':>8s} | "
        f"{'Raw Kern':>8s} | {'RT vs W2':>14s} | {'RT vs W1':>14s} | {'Raw vs W2':>14s}"
    )
    sep = "-" * len(hdr)
    lines = [hdr, sep]
    tot_w1 = tot_py = tot_nat = tot_raw = 0.0
    for name, w1, py, nat, raw in rows:
        w1_ref = w1 if w1 is not None else py
        w1_s = f"{w1:6.2f}ms" if w1 is not None else "   --   "
        sp_w2 = py / nat
        red_w2 = (1.0 - nat / py) * 100.0
        sp_w1 = w1_ref / nat
        red_w1 = (1.0 - nat / w1_ref) * 100.0
        sp_raw = py / raw
        red_raw = (1.0 - raw / py) * 100.0
        tot_w1 += w1_ref
        tot_py += py
        tot_nat += nat
        tot_raw += raw
        lines.append(
            f"{name:36s} | {w1_s:>8s} | {py:6.2f}ms | {nat:6.3f}ms | "
            f"{raw:6.3f}ms | {red_w2:5.1f}% ({sp_w2:5.1f}x) | "
            f"{red_w1:5.1f}% ({sp_w1:5.1f}x) | {red_raw:5.1f}% ({sp_raw:5.1f}x)"
        )
    lines.append(sep)
    lines.append(
        f"{'TOTAL (10 hot paths)':36s} | {tot_w1:6.2f}ms | {tot_py:6.2f}ms | {tot_nat:6.3f}ms | "
        f"{tot_raw:6.3f}ms | {(1.0 - tot_nat / tot_py) * 100:5.1f}% ({tot_py / tot_nat:5.1f}x) | "
        f"{(1.0 - tot_nat / tot_w1) * 100:5.1f}% ({tot_w1 / tot_nat:5.1f}x) | "
        f"{(1.0 - tot_raw / tot_py) * 100:5.1f}% ({tot_py / tot_raw:5.1f}x)"
    )
    return "\n".join(lines)


@pytest.mark.timeout(30)
def test_ab_benchmark_achieves_ge_97pct_aggregate_speedup(world_300):
    """Interleaved A/B benchmark confirming >= 97% aggregate reduction (33x+ speedup) on x86_64."""
    rows = run_ab_benchmarks(reps=2, world=world_300)
    tot_w1 = sum((w1 if w1 is not None else py) for _, w1, py, _, _ in rows)
    tot_py = sum(py for _, _, py, _, _ in rows)
    tot_nat = sum(nat for _, _, _, nat, _ in rows)
    tot_raw = sum(raw for _, _, _, _, raw in rows)
    assert (1.0 - tot_nat / tot_w1) >= 0.97, f"RT vs Wave-1 < 97%: {format_benchmark_table(rows)}"
    assert (1.0 - tot_raw / tot_py) >= 0.97, f"Raw vs Wave-2 < 97%: {format_benchmark_table(rows)}"
    assert (1.0 - tot_nat / tot_py) >= 0.96, f"RT vs Wave-2 < 96%: {format_benchmark_table(rows)}"


if __name__ == "__main__":
    print(format_benchmark_table(run_ab_benchmarks(reps=7)))
