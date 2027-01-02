"""Cross-language equivalence, route-validity, fallback, and concurrency tests for `crates/samurai-core`.

Verifies 0 / 163,216 cell diffs (`max_cost_diff < 1e-11`), valid loop-free routes, goal-termination
equivalence (`HURRY` / `spare` / `most` / `far`), engine path-numbering invariants, graceful pure-Python
fallback (`SAMURAI_DISABLE_NATIVE=1` / missing DLL), and multi-threaded safety across all 6 compiled
Rust kernels (`cover._see`, `Lines._sweep`, `cover.flood`+`grow`, `Ways.reachable`,
`ring.flood`/`path`/`loose`, and `Breach._cheapest`).
"""

from __future__ import annotations

import concurrent.futures
import copy
import ctypes
import gc
import importlib.util
import math
import os
import random
import statistics
import sys
import time
from array import array
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from ai import _native  # noqa: E402


def _load_file(key: str, path: str):
    existing = sys.modules.get(key)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(key, os.path.abspath(path))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get(key) is module:
            del sys.modules[key]
        raise
    return module


BRAIN = REPO / "ai" / "brain"
ways = _load_file("samurai_ways", str(BRAIN / "ways.py"))
cover = _load_file("samurai_cover", str(BRAIN / "cover.py"))
ring = _load_file("samurai_ring", str(BRAIN / "ring.py"))
breach = _load_file("samurai_breach", str(BRAIN / "breach.py"))
raid = _load_file("samurai_raid", str(BRAIN / "raid.py"))
aims = _load_file("samurai_aims", str(BRAIN / "aims.py"))
wave_mod = _load_file("samurai_wave", str(BRAIN / "wave.py"))
emplacement = _load_file("samurai_emplacement", str(BRAIN / "emplacement.py"))
strike = _load_file("samurai_strike", str(BRAIN / "strike.py"))
army = _load_file("samurai_army", str(BRAIN / "army.py"))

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


def _require_native() -> None:
    """Skip native-only tests when native is disabled/unavailable, unless SAMURAI_REQUIRE_NATIVE=1."""
    if not _native.enabled():
        if os.environ.get("SAMURAI_REQUIRE_NATIVE", "").strip().lower() in ("1", "true", "yes"):
            pytest.fail("SAMURAI_REQUIRE_NATIVE=1 but samurai_core native library is not enabled")
        pytest.skip("samurai_core native library unavailable or disabled")


def _disable_native(mp: pytest.MonkeyPatch) -> None:
    """Temporarily disable native kernels for pure-Python reference/fallback checks."""
    mp.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
    mp.setenv("SAMURAI_DISABLE_NATIVE", "1")


def _assert_trees_equal(fast, ref, road, start, sample_targets, *, climbs=False, over_link=None):
    """Assert 0 / 163,216 diffs on done, exact costs/before/order/_topo equality, and valid routes."""
    assert fast.done == ref.done, "done mask mismatch"
    reached_count = 0
    for c in range(cover.CELLS):
        if fast.done[c] == 1:
            reached_count += 1
            assert fast.costs[c] == ref.costs[c], (
                f"exact cost mismatch at cell {c}: fast={fast.costs[c]!r} vs ref={ref.costs[c]!r}"
            )
            assert fast.before[c] == ref.before[c], (
                f"exact before mismatch at cell {c}: fast={fast.before[c]} vs ref={ref.before[c]}"
            )

    # Verify exact order equality (when populated), zero duplicates, non-decreasing costs.
    assert (fast.order is None) == (ref.order is None)
    if fast.order is not None:
        fast_order = list(fast.order)
        ref_order = list(ref.order)
        assert fast_order == ref_order, (
            f"exact order mismatch: len(fast)={len(fast_order)} vs len(ref)={len(ref_order)}"
        )
        assert len(fast_order) == len(set(fast_order)), "duplicate cell in tree.order"
        prev_c = -math.inf
        for cell in fast_order:
            assert fast.done[cell] == 1
            cur = fast.costs[cell]
            assert cur >= prev_c, f"tree.order not non-decreasing: {cur} < {prev_c}"
            prev_c = cur

    # Verify exact _topo equality, zero duplicates, and parent-before-child ordering.
    assert fast._topo is not None and ref._topo is not None
    fast_topo = list(fast._topo)
    ref_topo = list(ref._topo)
    assert fast_topo == ref_topo, (
        f"exact _topo mismatch: len(fast)={len(fast_topo)} vs len(ref)={len(ref_topo)}"
    )
    seen_topo = set(fast_topo)
    assert len(fast_topo) == len(seen_topo) == reached_count, (
        f"topo len={len(fast_topo)} unique={len(seen_topo)} != reached {reached_count}"
    )
    last_pos = {cell: idx for idx, cell in enumerate(fast_topo)}
    for cell in seen_topo:
        parent = fast.before[cell]
        if parent is not None:
            assert parent in last_pos and last_pos[parent] < last_pos[cell], (
                f"parent {parent} not before child {cell} in _topo"
            )

    # Verify valid routes on sample targets.
    for target in sample_targets:
        if fast.cost(target) is not None:
            way_fast = _verify_valid_route(
                fast, road, start, target, climbs=climbs, over_link=over_link
            )
            way_ref = ref.way(target)
            assert way_fast == way_ref, f"route mismatch to {target}"
            assert fast.cost(target) == ref.cost(target)


# --- 1. Native library sanity & ABI pre-signature validation ---


def test_native_library_loaded_and_version_matches():
    _require_native()
    assert _native.enabled() is True, "compiled samurai_core.dll must be built and loadable"
    assert _native.library_path() is not None
    assert _native.raw_library().samurai_core_version() == _native.ABI_VERSION == 4


def test_wrong_abi_and_missing_symbol_dll_fallback_cleanly(monkeypatch, tmp_path):
    """Stale ABI or missing-symbol DLLs must fall back cleanly without raising AttributeError."""
    fake_dll = tmp_path / "fake_samurai_core.dll"
    fake_dll.write_bytes(b"")

    class _WrongAbiLib:
        """Has ONLY samurai_core_version returning stale ABI; touching other attrs raises AttributeError."""

        def samurai_core_version(self):
            return _native.ABI_VERSION - 1

    class _MissingVersionLib:
        """Has no samurai_core_version export at all."""

    class _MissingSymbolLib:
        """Matches ABI_VERSION but misses a later symbol configured in _configure_signatures."""

        def samurai_core_version(self):
            return _native.ABI_VERSION

    for fake_cls in (_WrongAbiLib, _MissingVersionLib, _MissingSymbolLib):
        with monkeypatch.context() as mp:
            mp.setattr(_native, "_LIB", None)
            mp.setattr(_native, "_LIB_PATH", None)
            mp.setattr(_native, "_LOAD_TRIED", False)
            mp.setattr(_native, "_candidate_paths", lambda: [str(fake_dll)])
            mp.setattr(_native.ctypes, "CDLL", lambda _path, cls=fake_cls: cls())
            mp.delenv("SAMURAI_DISABLE_NATIVE", raising=False)
            mp.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
            assert _native._ensure_loaded() is None
            assert _native.enabled() is False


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

    _disable_native(monkeypatch)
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
            _disable_native(mp)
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
        _disable_native(mp)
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
            _disable_native(mp)
            ref = sc.tree((180, 200), 2.0, goals=[[(225, 200)]], drawn=drawn, share=share)
        _assert_trees_equal(fast, ref, road, (180, 200), [(210, 200), (225, 200)])

    # Start outside `within` box (shut[start] == 2) -> reaches nothing
    fast_shut = sc.tree((110, 200), 5.0, within=((220, 200), 20))
    with monkeypatch.context() as mp:
        _disable_native(mp)
        ref_shut = sc.tree((110, 200), 5.0, within=((220, 200), 20))
    assert fast_shut.done == ref_shut.done
    assert fast_shut.reached() == []

    # Shortcut through light fire: flood reaches far side via long detour, grow improves it through light fire!
    sc_sc = cover.Scene(lines, {1: (200, 195)}, {1: ARCHER}, [], [(200, 200)], team={2})
    # Force high price so walking through light sight/fire is strictly cheaper than detouring around 28-tile sight ring
    fast_sc = sc_sc.tree((165, 200), 100.0, within=((200, 200), 45))
    with monkeypatch.context() as mp:
        _disable_native(mp)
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
        _disable_native(mp)
        ref_go = sc.to_go(goal, climbs=False)
    _assert_trees_equal(fast_go, ref_go, road, goal, samples)

    # Climbs to_go with far=60
    fast_climb = sc.to_go((240, 200), climbs=True, far=60)
    with monkeypatch.context() as mp:
        _disable_native(mp)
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
        _disable_native(mp)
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
            _disable_native(mp)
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
        _disable_native(mp)
        ref = plain.tree(start, raid.PRICE, raid.SLAVE_PACE, goals=goals, within=within)
    _assert_trees_equal(fast, ref, road, start, samples)

    # Check Plain.branches()
    tiles = [(145 + i, 200) for i in range(25)]
    b_fast = plain.branches(tiles, raid.PRICE, raid.SLAVE_PACE, goals, within=50)
    with monkeypatch.context() as mp:
        _disable_native(mp)
        b_ref = plain.branches(tiles, raid.PRICE, raid.SLAVE_PACE, goals, within=50)
    assert b_fast.done == b_ref.done
    assert list(b_fast.order) == list(b_ref.order)
    assert list(b_fast._topo) == list(b_ref._topo)
    for c in range(cover.CELLS):
        if b_fast.done[c] == 1:
            assert b_fast.costs[c] == b_ref.costs[c]
            assert b_fast.before[c] == b_ref.before[c]
    for target in [(185, 185), (195, 190)]:
        if b_fast.cost(target) is not None:
            w = b_fast.way(target)
            assert w[0] in tiles and w[-1] == target and len(w) == len(set(w))


def test_shooter_float_order_counterexample_and_takes_mutation(monkeypatch):
    """Shooter sum order independence (22, 23, 70) vs (22, 70, 23) and live TAKES mutation safety."""
    road = ways.Ways()
    rows = [" ".join(["ff:0:1:8000:8:0"] * 25) for _ in range(25)]
    road.read("\n".join(["tick 1 x0=190 y0=190 x1=214 y1=214", *rows]) + "\n")
    lines = cover.Lines(road)

    # Order A: (22, 23, 70) -> 2.1 + 2.8 + 3.0 = 7.9
    # Order B: (22, 70, 23) -> 2.1 + 3.0 + 2.8 = 7.8999999999999995 under naive float sum
    hostile = {1: (202, 200), 2: (202, 201), 3: (202, 202)}
    kinds_a = {1: ARCHER, 2: CROSSBOWMAN, 3: ARAB_ARCHER}
    kinds_b = {1: ARCHER, 2: ARAB_ARCHER, 3: CROSSBOWMAN}
    sc_a = cover.Scene(lines, hostile, kinds_a, [], [(202, 200)])
    sc_b = cover.Scene(lines, hostile, kinds_b, [], [(202, 200)])
    probe_cell = ways.cell((202, 205))
    assert sc_a.hits(sc_a.who[probe_cell]) == sc_b.hits(sc_b.who[probe_cell]) == 7.9

    for sc in (sc_a, sc_b):
        fast = sc.tree((192, 200), 1.0, within=((202, 202), 12))
        with monkeypatch.context() as mp:
            _disable_native(mp)
            ref = sc.tree((192, 200), 1.0, within=((202, 202), 12))
        _assert_trees_equal(fast, ref, road, (192, 200), [(202, 205), (212, 200)])

    # Mutating TAKES between Aim.set() calls must never corrupt _takes_tenths or _takes_exact
    aim = cover.Aim()
    c0 = ways.cell((200, 200))
    view_arr = array("i", (c0,))
    orig_archer = cover.TAKES[ARCHER]
    try:
        aim.set({1: (view_arr, ARCHER)})
        assert aim._takes_exact is True and aim._takes_tenths[c0] == 21
        assert aim.hits(aim.who[c0]) == 2.1

        # Mutate TAKES to a non-tenth value -> exact becomes False, old 21 cleanly removed!
        cover.TAKES[ARCHER] = 2.15
        aim.set({1: (view_arr, ARCHER)})
        assert aim._takes_exact is False and aim._takes_tenths[c0] == 0
        assert aim.hits(aim.who[c0]) == 2.15

        # Mutate TAKES between two non-tenth values (2.15 -> 2.25) so cached sums must refresh.
        cover.TAKES[ARCHER] = 2.25
        assert aim.hits(aim.who[c0]) == 2.25
        aim.set({1: (view_arr, ARCHER)})
        assert aim._takes_exact is False and aim._takes_tenths[c0] == 0
        assert aim.hits(aim.who[c0]) == 2.25

        # Scene.tree() with price=10.8 across 1 step onto fully-seen archer-covered tile:
        # 16 * (10.8 + 2.15) = 207.2 -> mutate TAKES[ARCHER] = 2.25 -> 16 * (10.8 + 2.25) = 208.8!
        cover.TAKES[ARCHER] = 2.15
        sc_nt = cover.Scene(lines, {1: (202, 200)}, {1: ARCHER}, [], [(202, 200)])
        t_215_nat = sc_nt.tree((202, 201), 10.8, within=((202, 202), 5))
        with monkeypatch.context() as mp:
            _disable_native(mp)
            t_215_py = sc_nt.tree((202, 201), 10.8, within=((202, 202), 5))
        assert abs(t_215_nat.cost((202, 202)) - 207.2) < 1e-12
        assert t_215_nat.cost((202, 202)) == t_215_py.cost((202, 202))

        cover.TAKES[ARCHER] = 2.25
        t_225_nat = sc_nt.tree((202, 201), 10.8, within=((202, 202), 5))
        with monkeypatch.context() as mp:
            _disable_native(mp)
            t_225_py = sc_nt.tree((202, 201), 10.8, within=((202, 202), 5))
        assert abs(t_225_nat.cost((202, 202)) - 208.8) < 1e-12
        assert t_225_nat.cost((202, 202)) == t_225_py.cost((202, 202))

        # Recover back to exact tenth (2.5) -> both native & Python reflect exact updated tenth!
        cover.TAKES[ARCHER] = 2.5
        t_25_nat = sc_nt.tree((202, 201), 10.8, within=((202, 202), 5))
        with monkeypatch.context() as mp:
            _disable_native(mp)
            t_25_py = sc_nt.tree((202, 201), 10.8, within=((202, 202), 5))
        assert abs(t_25_nat.cost((202, 202)) - 16.0 * (10.8 + 2.5)) < 1e-12
        assert t_25_nat.cost((202, 202)) == t_25_py.cost((202, 202))

        # Remove inexact shooter -> _takes_exact recovers to True and _takes_tenths stays 0!
        cover.TAKES[ARCHER] = 2.15
        aim.set({1: (view_arr, ARCHER)})
        aim.set({})
        assert aim._takes_exact is True and aim._takes_tenths[c0] == 0
    finally:
        cover.TAKES[ARCHER] = orig_archer


def test_50_seeded_random_multi_shooter_trees_exact_parity(world_300, monkeypatch):
    """50 seeded random multi-shooter trees verifying 0/50 route/order/before/cost diffs."""
    road, lines, _h, _k, _l, _a, blocked = world_300
    rng = random.Random(409)
    shooter_kinds = (ARCHER, CROSSBOWMAN, ARAB_ARCHER, SLINGER, 74, FIRE_THROWER)
    walkable = [
        (x, y)
        for x in range(180, 230)
        for y in range(180, 220)
        if (x, y) not in blocked and road.link[ways.cell((x, y))]
    ]
    for seed_idx in range(50):
        n_shooters = rng.randint(2, 10)
        n_melee = rng.randint(0, 4)
        hostile = {}
        kinds = {}
        uid = 1
        for _ in range(n_shooters):
            hostile[uid] = rng.choice(walkable)
            kinds[uid] = rng.choice(shooter_kinds)
            uid += 1
        for _ in range(n_melee):
            hostile[uid] = rng.choice(walkable)
            kinds[uid] = SPEARMAN
            uid += 1
        start = rng.choice(walkable)
        goal = rng.choice(walkable)
        sc = cover.Scene(lines, hostile, kinds, [], [start, goal], team={2})
        price = rng.choice((0.0, 0.5, 2.0, 5.0))
        drawn = sc.shoot(sc.marks(goal)) if seed_idx % 3 == 0 else 0
        share = rng.choice((0.0, 0.25, 0.5)) if drawn else 0.0
        most = rng.choice((math.inf, 250)) if seed_idx % 5 == 0 else math.inf
        within = (start, rng.choice((20, 45)))
        kwargs = {
            "goals": [[goal]] if seed_idx % 2 == 0 else (),
            "most": most,
            "within": within,
            "drawn": drawn,
            "share": share,
        }
        fast = sc.tree(start, price, **kwargs)
        with monkeypatch.context() as mp:
            _disable_native(mp)
            ref = sc.tree(start, price, **kwargs)
        _assert_trees_equal(fast, ref, road, start, [goal])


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
            _disable_native(mp)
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
            _disable_native(mp)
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
            _disable_native(mp)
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
        _disable_native(mp)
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
        _disable_native(mp)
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
            _disable_native(mp)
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


def test_breach_price_zero_diamond_and_wet_vs_dry_detour_parity(monkeypatch):
    """Breach path parity on a price=0.0 four-node diamond and a price=0.3 wet shortcut vs dry detour."""

    def _make_breach_obj(link, start, wet, doors):
        obj = breach.Breach.__new__(breach.Breach)
        obj.link = link
        obj.falls = None
        obj.hot = {}
        obj.start = start
        obj.wet = set(wet)
        obj.gates = set()
        obj.doors = set(doors)
        return obj

    # Case 1: price = 0.0 four-node diamond (start -> north_wet | south_dry -> door)
    link1 = bytearray(ways.CELLS)
    s1 = ways.cell((200, 200))
    n_wet = ways.cell((200, 199))
    s_dry = ways.cell((200, 201))
    door1 = ways.cell((201, 200))
    link1[s1] = (1 << 0) | (1 << 4)
    link1[n_wet] = 1 << 3
    link1[s_dry] = 1 << 1
    b1 = _make_breach_obj(link1, s1, [n_wet, door1], [door1])
    nat1 = b1._cheapest(0.0)
    with monkeypatch.context() as mp:
        _disable_native(mp)
        py1 = b1._cheapest(0.0)
    assert nat1 == py1 == [([n_wet, door1], None)]

    # Case 2: price = 0.3 — 2-step wet route vs 18-step dry detour (and 26-step dry detour)
    for detour_half in (8, 12):
        link2 = bytearray(ways.CELLS)
        s2 = ways.cell((190, 200))
        w_mid = ways.cell((191, 200))
        land_mid = ways.cell((192, 200))
        door2 = ways.cell((193, 200))
        link2[s2] |= 1 << 2
        link2[w_mid] |= 1 << 2
        link2[land_mid] |= 1 << 2
        prev = s2
        pts = (
            [(190, 200 - k) for k in range(1, detour_half + 1)]
            + [(191, 200 - detour_half), (192, 200 - detour_half)]
            + [(192, 200 - detour_half + k) for k in range(1, detour_half + 1)]
        )
        for pt in pts:
            nxt = ways.cell(pt)
            d = ways.OFF.index(nxt - prev)
            link2[prev] |= 1 << d
            prev = nxt
        assert prev == land_mid
        b2 = _make_breach_obj(link2, s2, [w_mid, door2], [door2])
        nat2 = b2._cheapest(0.3)
        with monkeypatch.context() as mp:
            _disable_native(mp)
            py2 = b2._cheapest(0.3)
        assert nat2 == py2, f"breach mismatch for detour_half={detour_half}: {nat2} vs {py2}"


# --- 10. Pool GC safety, single-owner copy/deepcopy, iterator lifetime, buffer validation ---


def test_pool_gc_stress_no_deadlock_and_copy_no_double_recycle(world_300):
    """Aggressive GC stress (zero deadlock), shallow/deep copy buffer ownership, and view ergonomics."""
    road, lines, hostile, kinds, lords, around, _ = world_300
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    goal = (239, 174)

    # 10a. Tight GC threshold=1 stress loop creating & dropping views/trees/flood maps
    old_thresh = gc.get_threshold()
    try:
        gc.set_threshold(1, 1, 1)
        for _ in range(12):
            v_c = _native.CostsView(bytearray(8 * _native.CELLS))
            v_b = _native.BeforeView(bytearray(4 * _native.CELLS))
            v_f = _native._FloodMap(array("i", (1, 2)), bytearray(4 * _native.CELLS))
            del v_c, v_b, v_f
        for _ in range(3):
            t = sc.to_go(goal, climbs=False)
            assert t.cost((145, 200)) is not None
            del t
    finally:
        gc.set_threshold(*old_thresh)
        gc.collect()

    # 10b. copy.copy() & copy.deepcopy() on CostsView, BeforeView, _FloodMap: zero double-free / aliasing
    _native._POOL_8CELLS.clear()
    _native._POOL_4CELLS.clear()
    gc.collect()

    raw_c = bytearray(8 * _native.CELLS)
    memoryview(raw_c).cast("d")[0] = 42.5
    cv = _native.CostsView(raw_c)
    cv_copy = copy.copy(cv)
    cv_deep = copy.deepcopy(cv)
    del cv
    gc.collect()
    # Original buffer MUST NOT be in pool while cv_copy is alive!
    assert all(buf is not raw_c for buf in _native._POOL_8CELLS)
    assert cv_copy[0] == 42.5 and cv_deep[0] == 42.5
    assert cv_copy == cv_deep
    del cv_copy, cv_deep
    gc.collect()
    # Recycled ONCE and only once!
    assert sum(1 for buf in _native._POOL_8CELLS if buf is raw_c) == 1
    assert len({id(b) for b in _native._POOL_8CELLS}) == len(_native._POOL_8CELLS)

    raw_b = bytearray(4 * _native.CELLS)
    bmv = memoryview(raw_b).cast("i")
    bmv[0], bmv[1], bmv[2] = -1, 7, 9
    bmv.release()
    bv = _native.BeforeView(raw_b)
    bv_copy = copy.copy(bv)
    bv_deep = copy.deepcopy(bv)
    del bv
    gc.collect()
    assert all(buf is not raw_b for buf in _native._POOL_4CELLS)
    assert bv_copy[0:3] == [None, 7, 9] and bv_deep[0:3] == [None, 7, 9]
    del bv_copy, bv_deep
    gc.collect()
    assert sum(1 for buf in _native._POOL_4CELLS if buf is raw_b) == 1

    raw_f = bytearray(4 * _native.CELLS)
    fmv = memoryview(raw_f).cast("i")
    fmv[10], fmv[20] = 1, 2
    fmv.release()
    fm = _native._FloodMap(array("i", (10, 20)), raw_f)
    fm_copy = copy.copy(fm)
    fm_deep = copy.deepcopy(fm)
    fm_dict = fm.copy()
    assert type(fm_dict) is dict and fm_dict == {10: 0, 20: 1}
    assert ({99: 5} | fm) == {99: 5, 10: 0, 20: 1}
    assert (fm | {10: 7, 99: 5}) == {10: 7, 20: 1, 99: 5}
    assert list(reversed(fm)) == [20, 10]
    del fm
    gc.collect()
    assert all(buf is not raw_f for buf in _native._POOL_4CELLS)
    assert fm_copy[10] == 0 and fm_copy[20] == 1 and fm_deep == {10: 0, 20: 1}
    del fm_copy, fm_deep
    gc.collect()
    assert sum(1 for buf in _native._POOL_4CELLS if buf is raw_f) == 1
    assert len({id(b) for b in _native._POOL_4CELLS}) == len(_native._POOL_4CELLS)

    # 10c. Iterator lifetime on ephemeral views + slice indexing + CostsView == list
    first_cost = next(iter(sc.to_go(goal).costs))
    assert math.isinf(first_cost) or first_cost >= 0.0
    first_before = next(iter(sc.to_go(goal).before))
    assert first_before is None or isinstance(first_before, int)
    t_go = sc.to_go(goal)
    assert isinstance(t_go.before[0:10], list) and len(t_go.before[0:10]) == 10
    assert t_go.costs == list(t_go.costs)
    assert t_go.before == list(t_go.before)


def test_python_bridge_buffer_validation_and_negative_most(world_300, monkeypatch):
    """Undersized/wrong-type buffers fall back cleanly and non-positive `most` settles 0 cells."""
    road, lines, hostile, kinds, lords, around, _ = world_300
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})

    # Negative / zero `most` must settle exactly 0 cells matching pure Python!
    for bad_most in (-5, 0, -math.inf):
        fast = sc.tree((145, 200), 5.0, most=bad_most)
        with monkeypatch.context() as mp:
            _disable_native(mp)
            ref = sc.tree((145, 200), 5.0, most=bad_most)
        assert fast.done == ref.done
        assert fast.reached() == []
        assert list(fast.order) == []

    # Direct bridge invalid buffer tests (when native is active)
    if _native.enabled():
        short_link = bytearray(10)
        short_falls = array("d", [0.0] * 10)
        wrong_falls = array("f", [0.0] * _native.CELLS)
        wrong_top = array("I", [0] * _native.CELLS)
        readonly_lvl = bytes(_native.CELLS)

        assert _native.cover_see(bytearray(10), [(200, 200)]) is False
        assert _native.cover_see(readonly_lvl, [(200, 200)]) is False
        assert (
            _native.lines_sweep(
                wrong_top, lines.feet, road.link, road.number, road.logic, ways.cell((200, 200)), 10
            )
            is None
        )
        assert _native.aim_add_tenths(array("i", [0] * 10), array("i", [0]), 21) is False
        assert (
            _native.cover_plain_tree(
                short_link,
                short_falls,
                bytearray(_native.CELLS),
                ways.cell((200, 200)),
                1.0,
                12.0,
                (),
                None,
                (),
                0.0,
            )
            is None
        )
        assert (
            _native.cover_plain_tree(
                road.link,
                wrong_falls,
                bytearray(_native.CELLS),
                ways.cell((200, 200)),
                1.0,
                12.0,
                (),
                None,
                (),
                0.0,
            )
            is None
        )
        assert _native.ways_reachable(short_link, None, ways.cell((200, 200)), [1]) is None
        assert _native.ring_flood(short_link, [ways.cell((200, 200))]) is None
        assert _native.ring_path(short_link, [1], [2]) == (False, None)
        assert _native.ring_loose(short_link, road.logic, road.height, road.kind, {}) is None
        assert _native.breach_cheapest(road.link, short_falls, 1, [], [], [2], 0.3) == (False, [])
        assert _native.breach_cheapest(road.link, wrong_falls, 1, [], [], [2], 0.3) == (False, [])
        assert _native.breach_cheapest(short_link, None, 1, [], [], [2], 0.3) == (False, [])

        # Read-only memoryview inputs succeed without TypeError or extra copies.
        ro_link_mv = memoryview(bytes(road.link))
        ro_res = _native.ways_reachable(
            ro_link_mv, None, ways.cell((110, 200)), [ways.cell((150, 200))]
        )
        assert ro_res == bytearray(b"\x01")
        ro_falls = memoryview(array("d", [0.0] * _native.CELLS)).toreadonly()
        ro_safe = memoryview(bytearray(b"\x01") * _native.CELLS).toreadonly()
        ro_pt = _native.cover_plain_tree(
            ro_link_mv, ro_falls, ro_safe, ways.cell((110, 200)), 0.3, 12.0, (), None, (), 0.0
        )
        assert ro_pt is not None
        assert ro_link_mv.readonly and ro_falls.readonly

        # Read-only memoryview as mutable output is cleanly rejected without raising!
        ro_out_lvl = memoryview(bytearray(_native.CELLS)).toreadonly()
        assert _native.cover_see(ro_out_lvl, [(200, 200)]) is False
        tt_buf = array("i", bytes(4 * _native.CELLS))
        ro_tt = memoryview(tt_buf).toreadonly()
        cells_in = array("i", (ways.cell((200, 200)),))
        assert _native.aim_add_tenths(ro_tt, cells_in, 21) is False
        # Read-only memoryview input to aim_add_tenths succeeds cleanly!
        ro_cells_mv = memoryview(array("i", (0, ways.cell((200, 200)), 0)))[1:2].toreadonly()
        assert _native.aim_add_tenths(tt_buf, ro_cells_mv, 21) is True
        assert tt_buf[ways.cell((200, 200))] == 21

        # Aliasing rejection: identical buffer or overlapping slice MUST return False without calling Rust!
        before_val = tt_buf[0]
        assert _native.aim_add_tenths(tt_buf, tt_buf, 1) is False
        assert tt_buf[0] == before_val
        overlap_mv = memoryview(tt_buf)[10:20]
        assert _native.aim_add_tenths(tt_buf, overlap_mv, 1) is False
        overlap_mv.release()

        # Pin-before-length check: buffer export locks resize AND non-buffers never have __len__ called!
        class _LenTrap:
            def __len__(self):
                raise AssertionError("__len__ must not be called before memoryview pinning")

        pins = _native._PinSet()
        try:
            assert pins.pin(_LenTrap(), "B", 1, _native.CELLS) is None
            live_arr = array("i", [1, 2, 3])
            assert pins.pin(live_arr, "i", 4, 3, writable=True) is not None
            with pytest.raises(BufferError):
                live_arr.append(4)
        finally:
            pins.release()

        # Non-finite price/pace and negative/non-finite falls are rejected cleanly.
        neg_falls = array("d", [0.0] * _native.CELLS)
        neg_falls[ways.cell((111, 200))] = -1.5
        assert (
            _native.cover_plain_tree(
                road.link,
                neg_falls,
                bytearray(b"\x01") * _native.CELLS,
                ways.cell((110, 200)),
                1.0,
                1.0,
                (),
                None,
                (),
                0.0,
            )
            is None
        )
        assert (
            _native.cover_plain_tree(
                road.link,
                ro_falls,
                ro_safe,
                ways.cell((110, 200)),
                math.inf,
                1.0,
                (),
                None,
                (),
                0.0,
            )
            is None
        )
        assert _native.breach_cheapest(
            road.link, neg_falls, ways.cell((110, 200)), [], [], [ways.cell((111, 200))], 1.0
        ) == (False, [])
        assert _native.breach_cheapest(
            road.link, None, ways.cell((110, 200)), [], [], [ways.cell((111, 200))], math.inf
        ) == (False, [])


# --- 11. Graceful fallback & multi-threaded concurrency safety ---


def test_graceful_fallback_when_disabled_or_missing_dll(world_300, monkeypatch):
    road, lines, hostile, kinds, lords, around, _ = world_300
    # 10a. SAMURAI_DISABLE_NATIVE=1
    with monkeypatch.context() as mp:
        _disable_native(mp)
        assert _native.enabled() is False
        sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
        t = sc.tree((145, 200), 5.0, within=((160, 200), 20))
        assert t.cost((150, 200)) is not None
        assert (150, 200) in road.reachable((145, 200), [(150, 200)], team={2})
        assert ring.path(ring.walk(road), [ways.cell((145, 200))], {ways.cell((150, 200))})

    # 10b. Missing DLL simulation
    with monkeypatch.context() as mp:
        mp.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
        mp.delenv("SAMURAI_DISABLE_NATIVE", raising=False)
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
    _require_native()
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


# --- 11. Interleaved A/B timing benchmark (Baseline Python, Optimized Python, Rust Round-Trip, Raw Kernel) ---


def _bench_interleaved(fn_w1, fn_py, fn_nat, fn_raw, reps: int = 5, *, warmup: bool = True):
    """Run interleaved A/B timings to cancel thermal/OS drift; returns medians in ms."""
    if warmup:
        for fn in (fn_w1, fn_py, fn_nat, fn_raw):
            if fn is not None:
                fn()
    t_w1: list[float] = []
    t_py: list[float] = []
    t_nat: list[float] = []
    t_raw: list[float] = []
    saved = os.environ.get("SAMURAI_DISABLE_NATIVE")
    saved_req = os.environ.get("SAMURAI_REQUIRE_NATIVE")
    try:
        for _ in range(reps):
            if fn_w1 is not None:
                os.environ.pop("SAMURAI_REQUIRE_NATIVE", None)
                os.environ["SAMURAI_DISABLE_NATIVE"] = "1"
                t0 = time.perf_counter()
                fn_w1()
                t_w1.append((time.perf_counter() - t0) * 1000.0)
            os.environ.pop("SAMURAI_REQUIRE_NATIVE", None)
            os.environ["SAMURAI_DISABLE_NATIVE"] = "1"
            t0 = time.perf_counter()
            fn_py()
            t_py.append((time.perf_counter() - t0) * 1000.0)
            os.environ["SAMURAI_DISABLE_NATIVE"] = "0"
            if saved_req is not None:
                os.environ["SAMURAI_REQUIRE_NATIVE"] = saved_req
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
        if saved_req is None:
            os.environ.pop("SAMURAI_REQUIRE_NATIVE", None)
        else:
            os.environ["SAMURAI_REQUIRE_NATIVE"] = saved_req
    return (
        statistics.median(t_w1) if t_w1 else None,
        statistics.median(t_py),
        statistics.median(t_nat),
        statistics.median(t_raw) if t_raw else None,
    )


def run_ab_benchmarks(reps: int = 5, world=None, *, warmup: bool = False):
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
    r_has_fire = 1 if (road.burns or road.flames) else 0
    r_shut = array("i", road.taken | road.flames) if r_has_fire else array("i")

    rf_starts = array("i", (ways.cell((110, 200)),))
    rf_cells = array("i", bytes(4 * cells_n))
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
                r_has_fire,
                r_shut.buffer_info()[0] if len(r_shut) else 0,
                len(r_shut),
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
                0,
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

    # Pre-timing verification: assert Python, Rust RT, and Raw Kernel match on EVERY single row!
    saved_env = os.environ.get("SAMURAI_DISABLE_NATIVE")
    saved_req = os.environ.get("SAMURAI_REQUIRE_NATIVE")
    try:
        for name, _fn_w1, fn_py, fn_nat, fn_raw in cases:
            if name.startswith("cover.Scene._see"):
                sc.level[:] = bytes(cells_n)
                os.environ.pop("SAMURAI_REQUIRE_NATIVE", None)
                os.environ["SAMURAI_DISABLE_NATIVE"] = "1"
                fn_py()
                py_lvl = bytes(sc.level)
                sc.level[:] = bytes(cells_n)
                os.environ["SAMURAI_DISABLE_NATIVE"] = "0"
                if saved_req is not None:
                    os.environ["SAMURAI_REQUIRE_NATIVE"] = saved_req
                fn_nat()
                nat_lvl = bytes(sc.level)
                lvl_buf[:] = bytes(cells_n)
                assert fn_raw() == 0
                assert py_lvl == nat_lvl == bytes(lvl_buf), f"bench mismatch in {name}"
            else:
                os.environ.pop("SAMURAI_REQUIRE_NATIVE", None)
                os.environ["SAMURAI_DISABLE_NATIVE"] = "1"
                py_res = fn_py()
                os.environ["SAMURAI_DISABLE_NATIVE"] = "0"
                if saved_req is not None:
                    os.environ["SAMURAI_REQUIRE_NATIVE"] = saved_req
                nat_res = fn_nat()
                raw_rc = fn_raw()
                if name.startswith("cover.Lines._sweep"):
                    assert list(py_res) == list(nat_res) == list(sweep_out[:raw_rc]), name
                elif name.startswith(("cover.Scene.tree", "cover.Scene.to_go", "cover.Plain.tree")):
                    assert raw_rc == 0
                    assert py_res.done == nat_res.done == out_done, name
                    py_ord = list(py_res.order)
                    assert py_ord == list(nat_res.order) == list(out_order[: o_len.value]), name
                    assert (
                        list(py_res._topo) == list(nat_res._topo) == list(out_topo[: t_len.value])
                    ), name
                    # Compare EVERY cell (reachable AND unreachable!) for both costs and parents
                    assert list(py_res.costs) == list(nat_res.costs) == list(out_costs), name
                    raw_before_full = [None if v < 0 else v for v in out_before]
                    assert list(py_res.before) == list(nat_res.before) == raw_before_full, name
                elif name.startswith("ways.Ways.reachable"):
                    assert raw_rc == 0
                    raw_set = {g for g, f in zip(reach_goals, r_out, strict=True) if f}
                    assert py_res == nat_res == raw_set, name
                elif name.startswith("ring.flood"):
                    assert py_res == nat_res and raw_rc == len(py_res), name
                    raw_cells = list(rf_cells[:raw_rc])
                    assert raw_cells == list(py_res) == list(nat_res), name
                    # Compare ALL cells in rf_dp1 (verifying every unreachable cell is 0!)
                    raw_full = {c: d - 1 for c, d in enumerate(rf_dp1) if d != 0}
                    assert raw_full == dict(py_res) == dict(nat_res), name
                elif name.startswith("ring.path"):
                    assert py_res == nat_res == list(rp_out[:raw_rc]), name
                elif name.startswith("ring.loose"):
                    expected_late = sum(
                        1
                        for c, lies in enumerate(m_merl.logic)
                        if (lies & ways.MERLON) and not ring.odd(c)
                    )
                    assert raw_rc == expected_late and py_res._link == nat_res._link == ml_out, name
                elif name.startswith("breach.Breach._cheapest"):
                    assert py_res == nat_res and raw_rc > 0, name
                    raw_path = list(rp_out[:raw_rc])
                    # Verify FULL raw path (start cell, every land/water step, goal cell) against
                    # Python Breach._cheapest reference path AND moats!
                    os.environ.pop("SAMURAI_REQUIRE_NATIVE", None)
                    os.environ["SAMURAI_DISABLE_NATIVE"] = "1"
                    doors_b = [ways.tile_of(c) for c in b_obj.doors]

                    def _b_step(cell):
                        ticks = breach.PACE + (
                            breach.STROKES * breach.STROKE if cell in b_obj.wet else 0
                        )
                        return ticks * (breach.PRICE + b_obj.fire(cell))

                    import operator

                    shut_b = cover.barred(bytearray(ways.CELLS), b_obj.gates)
                    free_b = bytearray(map(operator.not_, b_obj.falls))
                    for c in b_obj.wet:
                        free_b[c] = 0
                    for c in b_obj.gates:
                        free_b[c] = 0
                    begun_b = cover.flood(
                        b_obj.link,
                        b_obj.start,
                        free_b,
                        breach.PACE * breach.PRICE,
                        _b_step,
                        goals=[doors_b],
                        shut=shut_b,
                    )
                    tree_b = cover.grow(
                        b_obj.link, {}, _b_step, [doors_b], shut=shut_b, begun=begun_b
                    )
                    met_b = [(tree_b.cost(d), d) for d in doors_b if tree_b.cost(d) is not None]
                    py_path = list(map(ways.cell, tree_b.way(min(met_b)[1]))) if met_b else []
                    os.environ["SAMURAI_DISABLE_NATIVE"] = "0"
                    if saved_req is not None:
                        os.environ["SAMURAI_REQUIRE_NATIVE"] = saved_req
                    assert raw_path == py_path, name
                    raw_moats, water = [], []
                    for c in [*raw_path, None]:
                        if c in b_obj.wet:
                            water.append(c)
                        elif water:
                            raw_moats.append((water, c))
                            water = []
                    assert raw_moats == py_res == nat_res, name
                else:
                    raise AssertionError(f"unverified benchmark row: {name}")
    finally:
        if saved_env is None:
            os.environ.pop("SAMURAI_DISABLE_NATIVE", None)
        else:
            os.environ["SAMURAI_DISABLE_NATIVE"] = saved_env
        if saved_req is None:
            os.environ.pop("SAMURAI_REQUIRE_NATIVE", None)
        else:
            os.environ["SAMURAI_REQUIRE_NATIVE"] = saved_req

    rows = []
    for name, fn_w1, fn_py, fn_nat, fn_raw in cases:
        w1, py, nat, raw = _bench_interleaved(
            fn_w1, fn_py, fn_nat, fn_raw, reps=reps, warmup=warmup
        )
        rows.append((name, w1, py, nat, raw))

    # Informational end-to-end composite benchmark: aims.gatherings (includes Scene.tree + Scene.to_go + Python pass)
    e2e_goal = (239, 174)
    e2e_lord = (240, 200)

    def _run_gatherings():
        t = sc.tree((145, 200), aims.HURRY)
        return aims.gatherings(sc, [t], e2e_lord, end=e2e_goal)

    saved_env = os.environ.get("SAMURAI_DISABLE_NATIVE")
    saved_req = os.environ.get("SAMURAI_REQUIRE_NATIVE")
    try:
        os.environ.pop("SAMURAI_REQUIRE_NATIVE", None)
        os.environ["SAMURAI_DISABLE_NATIVE"] = "1"
        g_py = _run_gatherings()
        os.environ["SAMURAI_DISABLE_NATIVE"] = "0"
        if saved_req is not None:
            os.environ["SAMURAI_REQUIRE_NATIVE"] = saved_req
        g_nat = _run_gatherings()
        assert g_py == g_nat, "end-to-end aims.gatherings mismatch"
    finally:
        if saved_env is None:
            os.environ.pop("SAMURAI_DISABLE_NATIVE", None)
        else:
            os.environ["SAMURAI_DISABLE_NATIVE"] = saved_env
        if saved_req is None:
            os.environ.pop("SAMURAI_REQUIRE_NATIVE", None)
        else:
            os.environ["SAMURAI_REQUIRE_NATIVE"] = saved_req

    g_w1, g_py_ms, g_nat_ms, g_raw_ms = _bench_interleaved(
        None, _run_gatherings, _run_gatherings, None, reps=reps, warmup=warmup
    )
    info_rows = [("aims.gatherings (end-to-end)", g_w1, g_py_ms, g_nat_ms, g_raw_ms)]
    return rows, info_rows


def format_benchmark_table(rows, info_rows=()) -> str:
    hdr = (
        f"{'Benchmark':36s} | {'Base Py':>8s} | {'Opt Py':>8s} | {'Rust RT':>8s} | "
        f"{'Raw Kern':>8s} | {'RT vs Opt':>14s} | {'RT vs Base':>14s} | {'Raw vs Opt':>14s}"
    )
    sep = "-" * len(hdr)
    lines = [hdr, sep]
    tot_py = tot_nat = tot_raw = 0.0
    w1_tot_w1 = w1_tot_py = w1_tot_nat = w1_tot_raw = 0.0
    w1_count = 0
    for name, w1, py, nat, raw in rows:
        sp_w2 = py / nat
        red_w2 = (1.0 - nat / py) * 100.0
        sp_raw = py / raw
        red_raw = (1.0 - raw / py) * 100.0
        tot_py += py
        tot_nat += nat
        tot_raw += raw
        if w1 is not None:
            w1_count += 1
            w1_tot_w1 += w1
            w1_tot_py += py
            w1_tot_nat += nat
            w1_tot_raw += raw
            w1_s = f"{w1:6.2f}ms"
            w1_col = f"{(1.0 - nat / w1) * 100:5.1f}% ({w1 / nat:5.1f}x)"
        else:
            w1_s = "   --   "
            w1_col = "      --      "
        lines.append(
            f"{name:36s} | {w1_s:>8s} | {py:6.2f}ms | {nat:6.3f}ms | "
            f"{raw:6.3f}ms | {red_w2:5.1f}% ({sp_w2:5.1f}x) | "
            f"{w1_col:>14s} | {red_raw:5.1f}% ({sp_raw:5.1f}x)"
        )
    lines.append(sep)
    if w1_count:
        w1_label = f"TOTAL ({w1_count}-path baseline measured)"
        lines.append(
            f"{w1_label:36s} | {w1_tot_w1:6.2f}ms | {w1_tot_py:6.2f}ms | {w1_tot_nat:6.3f}ms | "
            f"{w1_tot_raw:6.3f}ms | {(1.0 - w1_tot_nat / w1_tot_py) * 100:5.1f}% ({w1_tot_py / w1_tot_nat:5.1f}x) | "
            f"{(1.0 - w1_tot_nat / w1_tot_w1) * 100:5.1f}% ({w1_tot_w1 / w1_tot_nat:5.1f}x) | "
            f"{(1.0 - w1_tot_raw / w1_tot_py) * 100:5.1f}% ({w1_tot_py / w1_tot_raw:5.1f}x)"
        )
    w2_label = f"TOTAL ({len(rows)}-path optimized all)"
    lines.append(
        f"{w2_label:36s} | {'   --   ':>8s} | {tot_py:6.2f}ms | {tot_nat:6.3f}ms | "
        f"{tot_raw:6.3f}ms | {(1.0 - tot_nat / tot_py) * 100:5.1f}% ({tot_py / tot_nat:5.1f}x) | "
        f"{'      --      ':>14s} | "
        f"{(1.0 - tot_raw / tot_py) * 100:5.1f}% ({tot_py / tot_raw:5.1f}x)"
    )
    if info_rows:
        lines.append(sep)
        for name, w1, py, nat, raw in info_rows:
            w1_s = f"{w1:6.2f}ms" if w1 is not None else "   --   "
            w1_col = (
                f"{(1.0 - nat / w1) * 100:5.1f}% ({w1 / nat:5.1f}x)"
                if w1 is not None
                else "      --      "
            )
            raw_s = f"{raw:6.3f}ms" if raw is not None else "   --   "
            raw_col = (
                f"{(1.0 - raw / py) * 100:5.1f}% ({py / raw:5.1f}x)"
                if raw is not None
                else "      --      "
            )
            lines.append(
                f"{name:36s} | {w1_s:>8s} | {py:6.2f}ms | {nat:6.3f}ms | "
                f"{raw_s:>8s} | {(1.0 - nat / py) * 100:5.1f}% ({py / nat:5.1f}x) | "
                f"{w1_col:>14s} | {raw_col:>14s}"
            )
    return "\n".join(lines)


@pytest.mark.timeout(45)
def test_ab_benchmark_achieves_ge_97pct_aggregate_speedup(world_300):
    """Interleaved A/B benchmark confirming high speedup (and strict >= 97% under SAMURAI_BENCH_ASSERT=1)."""
    _require_native()
    strict = os.environ.get("SAMURAI_BENCH_ASSERT", "").strip().lower() in ("1", "true", "yes")
    rows, info_rows = run_ab_benchmarks(reps=3 if strict else 1, world=world_300, warmup=strict)
    table = format_benchmark_table(rows, info_rows)
    print("\n" + table)
    w1_rows = [(w1, nat) for _, w1, _, nat, _ in rows if w1 is not None]
    assert len(w1_rows) == 6
    tot_w1 = sum(w1 for w1, _ in w1_rows)
    tot_nat_w1 = sum(nat for _, nat in w1_rows)
    tot_py = sum(py for _, _, py, _, _ in rows)
    tot_nat = sum(nat for _, _, _, nat, _ in rows)
    tot_raw = sum(raw for _, _, _, _, raw in rows)
    floor = 0.97 if strict else 0.90
    assert (1.0 - tot_nat_w1 / tot_w1) >= floor, f"6-path RT vs Base < {floor:.0%}:\n{table}"
    assert (1.0 - tot_nat / tot_py) >= floor, f"10-path RT vs Opt < {floor:.0%}:\n{table}"
    assert (1.0 - tot_raw / tot_py) >= floor, f"10-path Raw vs Opt < {floor:.0%}:\n{table}"


def test_cover_new_views_budget_and_conservative_deferred_danger(world_300):
    """Fresh shooters beyond NEW_VIEWS=8 stay active with conservative open-range danger and promote smoothly."""
    road, _, _h, _k, _l, _a, _ = world_300
    lines = cover.Lines(road)
    hostile = {i + 1: (185 + (i % 6) * 2, 188 + (i // 6) * 4) for i in range(24)}
    kinds = dict.fromkeys(hostile, ARCHER)
    around = [(190, 195)]

    sc1 = cover.Scene(lines, hostile, kinds, [], around, place="seat_a")
    assert len(sc1.shooters) == 24
    assert len(lines.views) == cover.NEW_VIEWS
    assert len(sc1.aim._deferred) == 24 - cover.NEW_VIEWS
    # All 24 shooters (including deferred ones) contribute harm on open ground
    probe = (190, 195)
    assert sc1.harm(probe) == pytest.approx(24 * cover.TAKES[ARCHER])
    assert bin(sc1.who[ways.cell(probe)]).count("1") == 24

    # Subsequent looks promote NEW_VIEWS more shooters per look until all 24 have exact views
    sc2 = cover.Scene(lines, hostile, kinds, [], around, place="seat_a")
    assert len(sc2.aim._deferred) == 24 - 2 * cover.NEW_VIEWS
    sc3 = cover.Scene(lines, hostile, kinds, [], around, place="seat_a")
    assert len(sc3.aim._deferred) == 0
    assert len(sc3.shooters) == 24


def test_cover_two_observers_post_laid_isolation(monkeypatch):
    """Two observers sharing one Lines must stay 0-diff isolated after laid() when one refreshes and the other hits budget."""
    monkeypatch.setattr(cover, "VIEWS", 1)

    def _make_road(with_house: bool):
        r = ways.Ways()
        rows = [" ".join(["ff:0:1:8000:8:0"] * 50) for _ in range(50)]
        r.read("\n".join(["tick 1 x0=175 y0=175 x1=224 y1=224", *rows]) + "\n")
        if with_house:
            r.build(
                {
                    "columns": ["number", "owner", "type", "x", "y"],
                    "rows": [[1, 4, STORE, 198, 198]],
                }
            )
        return r

    shared_road = _make_road(with_house=True)
    shared_lines = cover.Lines(shared_road)
    iso_road = _make_road(with_house=True)
    iso_lines = cover.Lines(iso_road)

    hostile = {1: (190, 200), 2: (192, 200)}
    kinds = {1: ARCHER, 2: ARCHER}
    around = [(200, 200)]

    # Initial look: both observers learn both views with the storehouse present
    cover.Scene(shared_lines, hostile, kinds, [], around, place="obs_a")
    cover.Scene(shared_lines, hostile, kinds, [], around, place="obs_b")
    cover.Scene(iso_lines, hostile, kinds, [], around, place="obs_b")

    # Tear down the storehouse on both maps
    for road_obj, lines_obj in ((shared_road, shared_lines), (iso_road, iso_lines)):
        before = {n: cells for n, (_, cells) in road_obj.stands.items()}
        _, gone = road_obj.build({"columns": ["number", "owner", "type", "x", "y"], "rows": []})
        lines_obj.laid([c for n in gone for c in before[n]])

    # Observer A refreshes with VIEWS=1 (refreshes shooter 1, clearing lines.old for shooter 1)
    cover.Scene(shared_lines, hostile, kinds, [], around, place="obs_a")
    # Now Observer B looks on shared_lines vs isolated iso_lines (with VIEWS=1 budget each):
    # Observer B's budget refreshes ONLY shooter 1; shooter 2 stays stale in BOTH!
    sc_shared_b = cover.Scene(shared_lines, hostile, kinds, [], around, place="obs_b")
    sc_iso_b = cover.Scene(iso_lines, hostile, kinds, [], around, place="obs_b")

    diffs = 0
    for x in range(180, 220):
        for y in range(180, 220):
            if sc_shared_b.harm((x, y)) != sc_iso_b.harm((x, y)):
                diffs += 1
    assert diffs == 0


def test_cover_who_override_invalidates_native_and_tenths(world_300, monkeypatch):
    """Manual overrides on `scene.who[cell]` must bypass native/_takes_tenths with 0/160 mismatches."""
    road, lines, _h, _k, _l, _a, _ = world_300
    hostile = {1: (190, 200), 2: (192, 200)}
    kinds = {1: ARCHER, 2: CROSSBOWMAN}
    sc = cover.Scene(lines, hostile, kinds, [], [(195, 200)], team={2})
    probe_tiles = [(195 + dx, 196 + dy) for dx in range(16) for dy in range(10)]
    assert len(probe_tiles) == 160

    # Zero out every second tile's shooter bitmask manually
    for idx, tile in enumerate(probe_tiles):
        if idx % 2 == 0:
            sc.who[ways.cell(tile)] = 0
    assert sc._who_overridden() is True

    seen_all = sc.seen_by_all()
    mismatches = 0
    for idx, tile in enumerate(probe_tiles):
        c = ways.cell(tile)
        expected_hits = 0.0 if idx % 2 == 0 else sc.hits(sc.who[c])
        expected_harm = (
            cover.SURELY[sc.level[c]] * expected_hits + sc.fights.get(c, 0.0) + sc.heat.get(c, 0.0)
        )
        if abs(sc.harm(tile) - expected_harm) > 1e-12:
            mismatches += 1
        if sc.shot(tile) != bool(sc.who[c]):
            mismatches += 1
        if (
            abs(seen_all.at(c) - (expected_hits + sc.fights.get(c, 0.0) + sc.heat.get(c, 0.0)))
            > 1e-12
        ):
            mismatches += 1
    assert mismatches == 0

    # Tree and home must match pure-Python reference even with overrides active
    t_nat = sc.tree((194, 200), 1.0, within=((200, 200), 15))
    h_nat = sc.home((194, 200), (208, 200), 1.0)
    with monkeypatch.context() as mp:
        _disable_native(mp)
        t_py = sc.tree((194, 200), 1.0, within=((200, 200), 15))
        h_py = sc.home((194, 200), (208, 200), 1.0)
    assert t_nat.done == t_py.done
    assert abs(t_nat.cost((208, 200)) - t_py.cost((208, 200))) < 1e-12
    assert h_nat == h_py


def test_wave_fire_more_runs_exact_parity():
    """RLE-accelerated `Fire.more_runs` must match naive per-step `Fire.more` exactly."""
    rng = random.Random(303)

    def _hits(mask, men=1):
        n = mask.bit_count()
        return 3.5 * n * max(1.0, n / men) ** -0.4

    base_lines = [
        [rng.choice([0, 0, 1, 3, 7, 15]) for _ in range(rng.randint(8, 35))] for _ in range(6)
    ]
    fire = wave_mod.Fire(_hits, base_lines)
    for _ in range(30):
        cand = [rng.choice([0, 0, 1, 2, 4, 8, 12, 15]) for _ in range(rng.randint(5, 45))]
        expected = (
            sum(
                _hits(
                    (fire.marks[i] if i < len(fire.marks) else 0) | who,
                    (fire.men[i] if i < len(fire.men) else 0) + 1,
                )
                - (
                    _hits(fire.marks[i], fire.men[i])
                    if i < len(fire.marks) and fire.marks[i]
                    else 0.0
                )
                for i, who in enumerate(cand)
                if who
            )
            * wave_mod.STEP
        )
        got = fire.more_runs(wave_mod._rle_nonzero(cand))
        assert got == pytest.approx(expected, abs=1e-11)
        assert fire.more(cand) == pytest.approx(expected, abs=1e-11)


def test_emplacement_spatial_grid_parity_and_non_blocked_fallback():
    """Spatial shooter bucket grid matches brute-force scoring exactly, and fallback never picks a blocked tile."""
    rng = random.Random(404)
    places = [(rng.randint(100, 300), rng.randint(100, 300)) for _ in range(80)]
    targets = [
        (rng.randint(140, 260), rng.randint(140, 260), rng.uniform(1.0, 20.0)) for _ in range(15)
    ]
    shooters = [
        (rng.randint(100, 300), rng.randint(100, 300), rng.choice([22, 45, 54])) for _ in range(250)
    ]
    reach = 75
    home = (100, 200)

    got = emplacement.stands(places, targets, shooters, reach, home=home)

    # Brute-force reference
    best = {}
    for p in places:
        val, cnt = emplacement._direct_score(p, targets, shooters, reach)
        if val <= 0:
            continue
        way_sq = (p[0] - home[0]) ** 2 + (p[1] - home[1]) ** 2
        key = (val, -way_sq, -p[0], -p[1])
        if cnt not in best or key > best[cnt][0]:
            best[cnt] = (key, val, p)
    expected = []
    for cnt in sorted(best):
        _, val, p = best[cnt]
        if not expected or val > expected[-1].value:
            expected.append(emplacement.Stand(p, val, cnt))
    assert [(s.place, s.shooters) for s in got] == [(s.place, s.shooters) for s in expected]
    for a, b in zip(got, expected, strict=True):
        assert a.value == pytest.approx(b.value, rel=1e-12)

    # Non-blocked fallback: block the exact seed tile and a 5x5 neighborhood around it
    anchor_keep = (250, 200)
    seed_x = round(250 + (-1.0) * (72.0 * 0.85))
    blocked = {(seed_x + dx, 200 + dy) for dx in range(-3, 4) for dy in range(-3, 4)}
    choice = emplacement.select_emplacement(
        39,
        (100, 200),
        target_slot=4,
        target_keep=anchor_keep,
        enemy_keeps={4: anchor_keep},
        blocked=blocked,
        places=[],
    )
    assert choice is not None
    assert choice.used_fallback is True
    assert choice.place not in blocked
    assert len(choice.in_range_targets) > 0

    # Target isolation: explicit missing target_slot must NEVER borrow another enemy's keep
    isolated = emplacement.select_emplacement(
        39,
        (100, 200),
        target_slot=3,
        enemy_keeps={4: (250, 200)},
    )
    assert isolated is None

    # Blocked-seed fallback must NEVER return a tile with zero in-range targets:
    # when every tile within raw_reach of the target is blocked, select_emplacement returns None.
    ram_keep = (250, 200)
    ram_blocked = {
        (250 + dx, 200 + dy)
        for dx in range(-5, 6)
        for dy in range(-5, 6)
        if dx * dx + dy * dy <= 25
    }
    no_hit = emplacement.select_emplacement(
        59,  # UT_S_BATTERINGRAM (raw_reach=4.0)
        (100, 200),
        target_slot=4,
        target_keep=ram_keep,
        enemy_keeps={4: ram_keep},
        blocked=ram_blocked,
        places=[(100, 200)],  # explicit unblocked place out of reach must not be chosen either
    )
    assert no_hit is None

    # Blocked-seed fallback with some reachable tiles still open must only return an in-range tile
    partial_blocked = {
        (250 + dx, 200 + dy) for dx in range(-4, 5) for dy in range(-4, 5) if dx <= 0
    }
    hit = emplacement.select_emplacement(
        59,
        (100, 200),
        target_slot=4,
        target_keep=ram_keep,
        enemy_keeps={4: ram_keep},
        blocked=partial_blocked,
        places=[],
    )
    assert hit is None or (hit.place not in partial_blocked and len(hit.in_range_targets) > 0)


def test_aims_and_strikes_read_only_memoization(world_300):
    """`Aims.choose(..., read_only=True)` and `Strikes.plan(..., read_only=True)` leave state untouched and never alter a subsequent committed call."""
    _road, lines, hostile, kinds, lords, around, _ = world_300
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    s = {
        "me": 2,
        "tick": 2000,
        "home": (110, 200),
        "keeps": {2: (100, 196), 4: (237, 197)},
        "enemies": [4],
        "positions": {101: (110, 200), 102: (111, 200)},
        "kinds": {101: ASSASSIN, 102: ASSASSIN},
        "health": {101: 15000, 102: 15000},
        "army": {"melee": [101, 102], "ranged": [], "raiders": []},
        "hostile": hostile,
        "hostile_kinds": kinds,
        "lord_tiles": {4: (240, 200)},
        "enemy_lords": {4: 900},
        "defence_kinds": {4: {ARCHER: 10, SPEARMAN: 6}},
        "field_kinds": {},
        "houses": {
            11: raid.House(11, 4, HOVEL, (190, 178)),
            12: raid.House(12, 4, HOVEL, (196, 178)),
        },
        "means": {
            "gold": 500,
            "income": 0.5,
            "fire": 10,
            "arrivals": 50,
            "idle": 5,
            "jobs": 0.1,
            "open": 2,
        },
        "stake": 1000,
        "scene": lambda: sc,
    }

    st = strike.Strikes()
    ro_plan = st.plan(s, read_only=True)
    assert st.planned is None
    assert st.stood is None
    assert st.aims.offered == []
    assert st.aims.looked_at == []
    assert st.aims.under_way == []
    assert st.aims.tried == {}
    assert st.aims.took == {}
    assert st.aims.looks == {}
    assert st.aims.trains == {}
    assert st._plan_memo is not None
    assert st._plan_memo[4] is False

    # Second read_only call reuses the uncommitted preview without mutating state
    ro_plan2 = st.plan(s, read_only=True)
    assert ro_plan2 == ro_plan
    assert st.planned is None
    assert st.aims.looked_at == []
    assert st.aims.tried == {}

    # Subsequent committed call MUST match a fresh direct committed call on plan and all Aims state
    full_plan = st.plan(s, read_only=False)
    st_direct = strike.Strikes()
    direct_plan = st_direct.plan(s, read_only=False)
    assert full_plan == ro_plan == direct_plan
    assert st.planned == st_direct.planned
    assert st._plan_memo[4] is True
    assert st.aims.offered == st_direct.aims.offered
    assert st.aims.looked_at == st_direct.aims.looked_at
    assert st.aims.under_way == st_direct.aims.under_way
    assert st.aims.tried == st_direct.aims.tried
    assert st.aims.took == st_direct.aims.took
    assert st.aims.looks == st_direct.aims.looks
    assert st.aims.trains == st_direct.aims.trains


def test_army_estate_spatial_index_and_budgeted_lead_home(world_300):
    """`_EstateSpatialIndex` matches brute-force scan 100%, and `_lead_home` budgets overflow units without stalling."""
    rng = random.Random(505)
    estate = [(rng.randint(80, 260), rng.randint(80, 260)) for _ in range(180)]
    idx = army._EstateSpatialIndex(estate)
    for _ in range(60):
        n_units = rng.randint(1, 15)
        tiles = {i: (rng.randint(60, 280), rng.randint(60, 280)) for i in range(n_units)}
        far = {i: rng.choice([0, 0, 12, 30, 54]) for i in range(n_units)}
        band = {"tiles": tiles, "far": far}
        expected = any(
            army.distance(at, mine) <= army.CLASH or math.dist(at, mine) <= far.get(nr, 0)
            for nr, at in tiles.items()
            for mine in estate
        )
        assert army.at_hers(band, estate, _estate_index=idx) is expected
        assert army.at_hers(band, estate) is expected

    # Budgeted _lead_home with 20 endangered units heading to 20 distinct goals:
    # all overflow units get fast safe-step retreat waypoints immediately, zero freeze.
    _road, lines, hostile, kinds, lords, around, _ = world_300
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    council = army.Council()
    positions = {}
    unit_kinds = {}
    news = set()
    for i in range(20):
        uid = 500 + i
        positions[uid] = (205 + (i % 5), 192 + (i // 5))
        unit_kinds[uid] = ASSASSIN
        council.given[uid] = ("move", (110 + i, 200))
        news.add(uid)
    s_pic = {"positions": positions, "kinds": unit_kinds, "scene": lambda: sc}
    council._lead_home(s_pic, news)
    assert len(council.led) == 20
    assert len(council._pending_lead_home) == 20 - army._LEAD_HOME_MAX_HARM_NEW_GOALS


def test_native_python_equivalence_cover_bands_wave_raids_and_ways_spread(world_300, monkeypatch):
    """Bit-exact Native vs Pure Python parity for `cover_tile_bands`,
    `wave_run_const_sides` (`wave.plan` / `wave.plan_prefix`), `aims.Aims.raids`,
    and `ways_spread_paths` (including `_shut_cells` and `most` cap)."""
    _require_native()
    assassin = _load_file("samurai_assassin", str(BRAIN / "assassin.py"))

    road, lines, hostile, kinds, lords, around, _ = world_300
    sc = cover.Scene(lines, hostile, kinds, lords, around, team={2})

    # 1. `cover_tile_bands` vs `Scene.marks` + `Scene.fire(..., 1)`
    houses = {}
    for idx in range(12):
        hx = 212 + (idx % 4) * 6
        hy = 186 + (idx // 4) * 6
        houses[50 + idx] = raid.House(50 + idx, 1, 19 if idx % 3 == 0 else 1, (hx, hy))
    unique_tiles = list(
        dict.fromkeys(tile for h in houses.values() for _, tile in sorted(sc.sides(h))[: aims.MEN])
    )
    band_ctx = sc._compute_tile_bands_native(unique_tiles)
    assert band_ctx is not None
    k_active, w, _flat_rates, _fewer, tile_to_idx, _tile_bands, tile_has_fire, tile_fire_1 = (
        band_ctx
    )
    assert k_active > 0 and w == len(cover.FAR)
    for tile in unique_tiles:
        ti = tile_to_idx[tile]
        m_bits = sc.marks(tile)
        assert bool(tile_has_fire[ti]) == bool(m_bits)
        ref_f1 = sc.fire(m_bits, 1) if m_bits else 0.0
        assert abs(tile_fire_1[ti] - ref_f1) < 1e-12

    # 2. `wave.plan` & `wave.plan_prefix` Native vs Pure Python bit/decision equivalence
    offers = {}
    for nr, h in houses.items():
        tiles = sorted(sc.sides(h))[: aims.MEN]
        marks = [sc.marks(t) for _, t in tiles]
        sides = [([at] * aims.SEEN_FOR, at) for at in marks]
        offers[nr] = wave_mod.Offer(h.razed, assassin.blows_for(h), sides, same=h.same)
    nat_plan = wave_mod.plan(
        offers, 18, 18 * assassin.FULL, sc.fire, assassin.steps, assassin.GOLD, 2
    )
    nat_pref = wave_mod.plan_prefix(
        offers, 18, float(assassin.FULL), sc.fire, assassin.steps, assassin.GOLD, 2
    )
    with monkeypatch.context() as mp:
        _disable_native(mp)
        py_plan = wave_mod.plan(
            offers, 18, 18 * assassin.FULL, sc.fire, assassin.steps, assassin.GOLD, 2
        )
        py_pref = wave_mod.plan_prefix(
            offers, 18, float(assassin.FULL), sc.fire, assassin.steps, assassin.GOLD, 2
        )
        py_pref_vals = [py_pref(m) for m in range(1, 19)]
    assert nat_plan[0] == py_plan[0]
    assert abs(nat_plan[1] - py_plan[1]) < 1e-9
    assert abs(nat_plan[2] - py_plan[2]) < 1e-9
    assert nat_plan[3] == py_plan[3]
    for m in range(1, 19):
        np_m = nat_pref(m)
        pp_m = py_pref_vals[m - 1]
        assert np_m[0] == pp_m[0], f"plan_prefix mismatch at m={m}"
        assert abs(np_m[1] - pp_m[1]) < 1e-9
        assert abs(np_m[2] - pp_m[2]) < 1e-9
        assert np_m[3] == pp_m[3]

    # 3. `aims.Aims.raids()` fast `_band_ctx` native path vs Pure Python exact equivalence
    sc_nat = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    sc_py = cover.Scene(lines, hostile, kinds, lords, around, team={2})
    base_s = {
        "tick": 12400,
        "home": (110, 200),
        "keeps": {1: (230, 196), 2: (110, 200)},
        "houses": houses,
        "enemies": [1],
        "hostile": hostile,
        "hostile_kinds": kinds,
        "lord_tiles": {1: (230, 196)},
        "means": {"gold": 2000, "income": 1.0, "fire": 0, "arrivals": 50.0},
    }
    nat_raids = aims.Aims().raids(
        dict(base_s, scene=lambda: sc_nat), 1, (110, 200), [4, 8, 12, 18], 10
    )
    with monkeypatch.context() as mp:
        _disable_native(mp)
        py_raids = aims.Aims().raids(
            dict(base_s, scene=lambda: sc_py), 1, (110, 200), [4, 8, 12, 18], 10
        )
    assert len(nat_raids) == len(py_raids)
    for nr_a, pr_a in zip(nat_raids, py_raids, strict=True):
        assert (nr_a.enemy, nr_a.what, nr_a.men, nr_a.waits) == (
            pr_a.enemy,
            pr_a.what,
            pr_a.men,
            pr_a.waits,
        )
        assert abs(nr_a.gold - pr_a.gold) < 1e-8
        assert abs(nr_a.work - pr_a.work) < 1e-8
        assert abs(nr_a.lost - pr_a.lost) < 1e-8

    # 4. `ways_spread_paths` + `Scene.march()` `_shut_cells` Native vs Pure Python exact parity
    goals = [(195, 200), (225, 190), (240, 205), (170, 185)]
    nat_ways = road.ways(ASSASSIN, (145, 200), goals, alone=True)
    nat_march = sc_nat.march((145, 200), goals, (230, 196))
    with monkeypatch.context() as mp:
        _disable_native(mp)
        py_ways = road.ways(ASSASSIN, (145, 200), goals, alone=True)
        py_march = sc_py.march((145, 200), goals, (230, 196))
    for g in goals:
        nw, pw = nat_ways[g], py_ways[g]
        assert (nw is None) == (pw is None)
        if nw is not None:
            assert nw.tiles == pw.tiles and nw.ticks == pw.ticks
    assert nat_march == py_march


if __name__ == "__main__":
    rows, info_rows = run_ab_benchmarks(reps=7)
    print(format_benchmark_table(rows, info_rows))
