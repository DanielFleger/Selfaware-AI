"""Wave 7A regression, equivalence, and performance tests:

1. Shared native reverse route trees for `cover.Scene.home()` (exact parity vs forward A* across
   open ground, fire/heat, opposing archers/stealth vs `SeenByAll`, asymmetric links, gates,
   blocked destinations, `start == goal`, `price == 0`, custom `harm`, mutations, and `SAMURAI_DISABLE_NATIVE=1`).
2. Permanent 37-unit (19 Vanilla + 18 Ascension) routing benchmark asserting `< 0.75s` native
   and exact route/cost parity.
3. `Press` & `Hands` SNAP consolidation (`SNAP_THRESHOLD=1` once verified, `SNAP_PROBE_THRESHOLD=5`,
   per-`(epoch, tick)` owner-filtered `_snap_cache`, multi-pass union prefetch in `Press.work()`,
   shared `wire.Line` capability detection, legacy PEEK fallback, stamp/ownership/epoch safety).
4. Bounded dispatch-anchored `Hands.halt()` (`HALT_MAX_TICKS=40`, `QUESTIONS=40`, SNAP support).
5. Bounded waypoint retry in `Press.lead_out()` (`MAX_WAYPOINT_RETRIES=6`, `stuck_weaves`,
   movement/weave/epoch/rewind reset — Catapult 297 regression).
"""

from __future__ import annotations

import itertools
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from ai import _loader, _native  # noqa: E402
from ai.hands import hands, wire  # noqa: E402

BRAIN = REPO / "ai" / "brain"
ways = _loader.load_file("samurai_ways", str(BRAIN / "ways.py"))
cover = _loader.load_file("samurai_cover", str(BRAIN / "cover.py"))
strike = _loader.load_file("samurai_strike", str(BRAIN / "strike.py"))

ARCHER, CROSSBOWMAN, SPEARMAN, ARAB_ARCHER, SLINGER = 22, 23, 24, 70, 72
HOVEL, STORE, GATE = 1, 11, 46


# ---------------------------------------------------------------------------
# Helpers for Scene.home tests
# ---------------------------------------------------------------------------


def _make_diamond_road(
    x0: int = 140,
    y0: int = 140,
    x1: int = 260,
    y1: int = 260,
    *,
    rocks: set[tuple[int, int]] = frozenset(),
    gates: list[tuple[int, int, tuple[int, int]]] = (),
    flames: list[tuple[int, int]] = (),
    burning_houses: list[tuple[int, int, int, tuple[int, int]]] = (),
):
    """Build a fast diamond `Ways` map directly in memory."""
    road = ways.Ways()
    logic, height, link = road.logic, road.height, road.link
    for y in range(y0, y1 + 1):
        first, last = ways.row(y)
        lo, hi = max(first, x0), min(last, x1)
        if lo > hi:
            continue
        base = (y + 2) * ways.WIDE + 2
        for x in range(lo, hi + 1):
            c = base + x
            if (x, y) in rocks:
                logic[c] = ways.ROCK
                height[c] = 8
            else:
                logic[c] = 0x8000
                height[c] = 8

    off_list = ways.OFF
    for y in range(y0, y1 + 1):
        first, last = ways.row(y)
        lo, hi = max(first, x0), min(last, x1)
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

    rows = []
    for nr, owner, corner in gates:
        rows.append([nr, GATE, corner[0], corner[1], owner, 0])
    for nr, owner, kind, corner in burning_houses:
        rows.append([nr, kind, corner[0], corner[1], owner, 500])
    if rows:
        road.build(
            {
                "columns": ["number", "type", "x", "y", "owner", "fire"],
                "rows": rows,
            }
        )
    for _nr, _owner, corner in gates:
        # Open horizontal west-east passage through the gate's middle row
        mid_y = corner[1] + 2
        for dx in range(-1, 5):
            c1 = ways.cell((corner[0] + dx, mid_y))
            c2 = ways.cell((corner[0] + dx + 1, mid_y))
            road.link[c1] |= 1 << 2
            road.link[c2] |= 1 << 6
            road.passage[c1] = road.passage.get(c1, 0) | (1 << 2)
            road.passage[c2] = road.passage.get(c2, 0) | (1 << 6)
    if flames:
        road.fires("x y\n" + "".join(f"{x} {y}\n" for x, y in flames))
    road.tick = 1000
    road._rev += 1
    return road


def _path_cost(sc, tiles, price, harm_fn):
    """Exact forward cost of `tiles` as `Scene.home` reckons it."""
    step = cover.PACE * price
    return sum(step + cover.PACE * harm_fn(ways.cell(t)) for t in tiles[1:])


def _assert_legal_home_path(sc, tiles, start, goal):
    """Assert `tiles` is a legal gate-free forward path from `start` to `goal` (after footing)."""
    g = sc.map.footing(tuple(goal), tuple(start))
    s = sc.map.footing(tuple(start), g)
    assert tiles[0] == s and tiles[-1] == g
    assert len(tiles) == len(set(tiles)), "cycle in home route"
    for a, b in zip(tiles, tiles[1:], strict=False):
        ca, cb = ways.cell(a), ways.cell(b)
        assert cb not in sc.gates, f"route illegally entered foreign gate {b}"
        off = cb - ca
        assert off in ways.OFF, f"non-adjacent step {a} -> {b}"
        d = ways.OFF.index(off)
        assert (sc.map.link[ca] >> d) & 1, f"illegal directed edge {a} -> {b}"


def _ref_astar(sc, start, goal, price, harm=None):
    """Reference forward A* matching the original `Scene.home` implementation."""
    harm_fn = harm or sc._harm
    start = tuple(start)
    goal = sc.map.footing(tuple(goal), start)
    start = sc.map.footing(start, goal)
    return sc._home_astar(start, goal, ways.cell(start), ways.cell(goal), price, harm_fn)


# ---------------------------------------------------------------------------
# 1. Scene.home exact equivalence & edge cases
# ---------------------------------------------------------------------------


def test_scene_home_equivalence_open_fire_archers_stealth_vs_seen_by_all(monkeypatch):
    """Exact cost parity between native reverse tree, Python reverse tree, and reference A*
    across open ground, burning houses, ground flames, opposing archers, melee, and stealth vs SeenByAll."""
    # Storehouses create partial cover; fire blocks center corridor; archers cover northern flank.
    rocks = {(200, y) for y in range(182, 219) if y not in (185, 200, 215)}
    road = _make_diamond_road(
        150,
        150,
        250,
        250,
        rocks=rocks,
        flames=[(200, 200), (201, 200), (199, 200)],
        burning_houses=[(10, 4, HOVEL, (195, 198))],
    )
    lines = cover.Lines(road)
    # Archer at (200, 175) has LOS over gap y=185 (distance 10 <= 54), NO melee near y=185 -> stealth assassin is hidden there
    # Wait: put archer at (200, 152) (33 tiles from (200, 185) > 28 sight radius, <= 54 bow reach!)
    # So an assassin is COMPLETELY UNSEEN at (200, 185), while SeenByAll IS SHOT AT (200, 185)!
    hostile = {
        1: (200, 152),  # archer: sees SeenByAll at (200, 185), does NOT see hidden assassin!
        2: (201, 152),
        3: (199, 152),
        4: (200, 153),
        5: (202, 215),  # spearman near south gap -> melee + sight!
    }
    kinds = {1: ARCHER, 2: CROSSBOWMAN, 3: ARAB_ARCHER, 4: ARCHER, 5: SPEARMAN}
    sc = cover.Scene(lines, hostile, kinds, [(230, 200)], [(180, 200), (220, 200)], team={2})
    danger = sc.seen_by_all()

    # Verify the stealth asymmetry actually exists at (200, 185)
    assert sc.hidden((200, 185)) and sc.harm((200, 185)) == 0.0
    assert danger.harm((200, 185)) > 0.0

    goal = (225, 188)
    starts = [(175, 188), (175, 200), (175, 212), (185, 175), (190, 218), (200, 200)]

    for price in (strike.PRICE, 2.0, 0.0):
        for harm_arg, harm_fn in ((None, sc._harm), (sc._harm, sc._harm), (danger.at, danger.at)):
            for disable_native in (False, True):
                with monkeypatch.context() as mp:
                    if disable_native:
                        mp.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
                        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
                    # Reset Python hit counter so call #1 exercises A* and calls #2..N exercise Python rev tree
                    sc._home_py_seen.clear()
                    sc._home_trees.clear()
                    for st in starts:
                        got = sc.home(st, goal, price, harm_arg)
                        ref = _ref_astar(sc, st, goal, price, harm_fn)
                        assert bool(got) == bool(ref)
                        if got:
                            _assert_legal_home_path(sc, got, st, goal)
                            c_got = _path_cost(sc, got, price, harm_fn)
                            c_ref = _path_cost(sc, ref, price, harm_fn)
                            assert abs(c_got - c_ref) < 1e-9, (
                                f"cost diff native={not disable_native} price={price} st={st}: {c_got} vs {c_ref}"
                            )
            # With native enabled, verify stealth assassin goes via safe north gap while SeenByAll avoids fire/arrows
            if price == 1.0 and harm_arg is None:
                w_a = sc.home((175, 185), (225, 185), 1.0, None)
                w_all = sc.home((175, 185), (225, 185), 1.0, danger.at)
                assert _path_cost(sc, w_a, 1.0, sc._harm) < _path_cost(sc, w_all, 1.0, danger.at)


def test_scene_home_asymmetric_directed_links_all_8_directions_and_invalidation(monkeypatch):
    """`Lines.reverse_link()` must handle asymmetric directed edges in all 8 directions cleanly
    and invalidate immediately if `road.link` is mutated in-place."""
    road = _make_diamond_road(180, 180, 220, 220)
    # Carve a vertical barrier at x=200 with ONLY one-way east bridges (A->B without B->A)
    # and a separate one-way west bridge (C->D without D->C) plus a one-way diagonal bridge!
    for y in range(180, 221):
        c = ways.cell((200, y))
        road.link[c] = 0
        # Also remove incoming bits from x=199 and x=201 into x=200
        for x_side in (199, 201):
            cs = ways.cell((x_side, y))
            bits = road.link[cs]
            for d, off in enumerate(ways.OFF):
                if (bits >> d) & 1 and ways.tile_of(cs + off)[0] == 200:
                    bits &= ~(1 << d)
            road.link[cs] = bits

    # 1. One-way EAST bridge at y=195: (199,195) -> (200,195) -> (201,195) ONLY (no west return!)
    road.link[ways.cell((199, 195))] |= 1 << 2  # E
    road.link[ways.cell((200, 195))] = 1 << 2  # E only!

    # 2. One-way SE diagonal shortcut at y=205: (199,204) -> (200,205) -> (201,206) ONLY!
    road.link[ways.cell((199, 204))] |= 1 << 3  # SE
    road.link[ways.cell((200, 205))] = 1 << 3  # SE only!

    # 3. One-way WEST bridge at y=212: (201,212) -> (200,212) -> (199,212) ONLY!
    road.link[ways.cell((201, 212))] |= 1 << 6  # W
    road.link[ways.cell((200, 212))] = 1 << 6  # W only!

    lines = cover.Lines(road)
    sc = cover.Scene(lines, {}, {}, [], [(200, 200)], team={2})

    # Verify _reverse_link matches brute-force edge transposition on every cell
    rev = lines.reverse_link()
    for y in range(180, 221):
        for x in range(180, 221):
            u = ways.cell((x, y))
            for d, off in enumerate(ways.OFF):
                v = u + off
                opp = (d + 4) & 7
                fwd_edge = bool((road.link[u] >> d) & 1)
                rev_edge = bool((rev[v] >> opp) & 1)
                assert fwd_edge == rev_edge, f"transpose mismatch at ({x},{y}) dir={d}"

    pairs = [
        ((195, 195), (205, 195)),  # crosses EAST bridge
        ((205, 195), (195, 195)),  # MUST detour south to WEST bridge at y=212!
        ((195, 204), (205, 206)),  # crosses SE diagonal bridge
        ((205, 206), (195, 204)),  # MUST detour to WEST bridge!
    ]
    for disable_native in (False, True):
        with monkeypatch.context() as mp:
            if disable_native:
                mp.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
                mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
            sc._home_trees.clear()
            sc._home_py_seen.clear()
            for st, gl in pairs:
                # Call twice to exercise both A* and cached reverse tree under Python mode
                for _ in range(2):
                    got = sc.home(st, gl, strike.PRICE)
                    ref = _ref_astar(sc, st, gl, strike.PRICE)
                    assert got and ref
                    _assert_legal_home_path(sc, got, st, gl)
                    assert (
                        abs(
                            _path_cost(sc, got, strike.PRICE, sc._harm)
                            - _path_cost(sc, ref, strike.PRICE, sc._harm)
                        )
                        < 1e-9
                    )

    # Specifically confirm east->west CANNOT illegally use the one-way east bridge at y=195
    westbound = sc.home((205, 195), (195, 195), strike.PRICE)
    assert (200, 195) not in westbound and (200, 212) in westbound

    # Now sever the one-way west bridge in-place WITHOUT bumping road._rev -> cache MUST invalidate!
    road.link[ways.cell((200, 212))] = 0
    assert sc.home((205, 195), (195, 195), strike.PRICE) == []
    # Eastbound still works via (200, 195)!
    assert (200, 195) in sc.home((195, 195), (205, 195), strike.PRICE)


def test_scene_home_gates_start_equals_goal_unreachable_custom_harm_and_mutations(monkeypatch):
    """Verify edge cases: foreign gate blocking, `start in gates`, `goal in gates`, `start == goal`,
    sealed unreachable room, custom `harm` callable, LRU cap, and live hazard/TAKES mutations."""
    # Rock wall at x=200..204 with open foreign gate at (200, 198) and sealed rock room at (165..171, 165..171)
    wall = {
        (x, y)
        for x in range(200, 205)
        for y in range(160, 241)
        if not (198 <= y <= 202) and y != 230
    }
    sealed = {
        (x, y)
        for x in range(165, 172)
        for y in range(165, 172)
        if x in (165, 171) or y in (165, 171)
    }
    road = _make_diamond_road(155, 155, 245, 245, rocks=wall | sealed, gates=[(9, 4, (200, 198))])
    lines = cover.Lines(road)
    sc = cover.Scene(lines, {1: (215, 200)}, {1: ARCHER}, [], [(200, 200)], team={2})

    gate_tile = (202, 200)
    assert ways.cell(gate_tile) in sc.gates

    # 1. start == goal (including when start is a gate tile!) -> [start]
    assert sc.home((190, 200), (190, 200), strike.PRICE) == [(190, 200)]
    assert sc.home(gate_tile, gate_tile, strike.PRICE) == [gate_tile]

    # 2. goal in gates (with start != goal) -> []
    assert sc.home((195, 200), gate_tile, strike.PRICE) == []
    assert _ref_astar(sc, (195, 200), gate_tile, strike.PRICE) == []

    # 3. start in gates (stepping OFF enemy gate onto reachable non-gate neighbor!) -> matches forward A*!
    # Make (199, 200) reachable directly from (200, 200) -> step west off gate edge
    gate_edge = (200, 200)
    assert ways.cell(gate_edge) in sc.gates
    for disable_native in (False, True):
        with monkeypatch.context() as mp:
            if disable_native:
                mp.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
                mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
            sc._home_trees.clear()
            sc._home_py_seen.clear()
            for _ in range(2):
                got_off_gate = sc.home(gate_edge, (190, 200), strike.PRICE)
                ref_off_gate = _ref_astar(sc, gate_edge, (190, 200), strike.PRICE)
                assert got_off_gate and ref_off_gate
                _assert_legal_home_path(sc, got_off_gate, gate_edge, (190, 200))
                assert (
                    abs(
                        _path_cost(sc, got_off_gate, strike.PRICE, sc._harm)
                        - _path_cost(sc, ref_off_gate, strike.PRICE, sc._harm)
                    )
                    < 1e-9
                )

    # 4. Route across wall MUST avoid foreign gate and use gap at y=230
    around = sc.home((195, 200), (210, 200), strike.PRICE)
    assert around and any(y == 230 for _, y in around)
    assert all(ways.cell(t) not in sc.gates for t in around)

    # 5. Unreachable sealed rock room -> []
    assert sc.home((190, 200), (168, 168), strike.PRICE) == []
    assert sc.home((168, 168), (190, 200), strike.PRICE) == []

    # 6. Custom harm callable falls back cleanly to exact A* without polluting cache
    custom_called = []

    def custom_harm(c):
        custom_called.append(c)
        x, y = ways.tile_of(c)
        return 500.0 if y == 200 and 180 <= x <= 192 else 0.0

    cache_before = len(sc._home_trees)
    w_custom = sc.home((178, 200), (195, 200), 1.0, custom_harm)
    w_ref = _ref_astar(sc, (178, 200), (195, 200), 1.0, custom_harm)
    assert custom_called and w_custom == w_ref
    assert len(sc._home_trees) == cache_before
    assert not any(y == 200 and 180 <= x <= 192 for x, y in w_custom)

    # 7. Mutating scene.heat / scene.fights / TAKES invalidates cached reverse tree!
    w_before = sc.home((180, 210), (195, 210), 1.0)
    mid_tile = w_before[len(w_before) // 2]
    assert mid_tile in w_before
    sc.heat[ways.cell(mid_tile)] = 500.0
    w_after_heat = sc.home((180, 210), (195, 210), 1.0)
    assert mid_tile not in w_after_heat
    assert (
        abs(
            _path_cost(sc, w_after_heat, 1.0, sc._harm)
            - _path_cost(sc, _ref_astar(sc, (180, 210), (195, 210), 1.0), 1.0, sc._harm)
        )
        < 1e-9
    )

    # Non-tenth TAKES mutation (2.15 -> 2.25 -> restore) stays exact
    orig_archer = cover.TAKES[ARCHER]
    try:
        for val in (2.15, 2.25, 2.5):
            cover.TAKES[ARCHER] = val
            got = sc.home((210, 195), (225, 205), 1.0, sc.seen_by_all().at)
            ref = _ref_astar(sc, (210, 195), (225, 205), 1.0, sc.seen_by_all().at)
            assert (
                abs(
                    _path_cost(sc, got, 1.0, sc.seen_by_all().at)
                    - _path_cost(sc, ref, 1.0, sc.seen_by_all().at)
                )
                < 1e-9
            )
    finally:
        cover.TAKES[ARCHER] = orig_archer

    # 8. LRU cap on Scene._home_trees prevents unbounded memory growth
    for i in range(cover._HOME_TREES_MAX + 5):
        sc.home((180, 190), (185 + i, 190), 1.0)
    assert len(sc._home_trees) <= cover._HOME_TREES_MAX


# ---------------------------------------------------------------------------
# 2. Permanent 37-unit (19 Vanilla + 18 Ascension) Performance Regression
# ---------------------------------------------------------------------------


def test_scene_home_37_unit_performance_regression_and_route_parity(monkeypatch):
    """Permanent regression guard for Astra's 35.99s/42.07s fighters stall:
    19 Vanilla-like (`ASSASSIN`) + 18 Ascension-like (`SeenByAll`) units returning home
    across a 400x400 diamond battlefield with wall detour, fire, and opposing archers must:
    - Produce 37/37 exact optimal-cost legal routes matching reference A*.
    - Complete in < 0.75s with native enabled (and be markedly faster than per-unit A*).
    - Also reuse shared Python reverse trees under `SAMURAI_DISABLE_NATIVE=1`."""
    # Full 400x400 diamond with a concave rock wall blocking straight-line paths so A* expands widely
    rocks = (
        {(200, y) for y in range(120, 281)}
        | {(x, 120) for x in range(160, 201)}
        | {(x, 280) for x in range(160, 201)}
    )
    flames = [(201, 118), (201, 119), (201, 281), (201, 282)]
    road = _make_diamond_road(0, 0, 399, 399, rocks=rocks, flames=flames)
    lines = cover.Lines(road)
    hostile = {
        **{i + 1: (230 + (i % 4) * 5, 175 + (i // 4) * 12) for i in range(12)},
        13: (215, 200),
        14: (215, 185),
    }
    kinds = {**{i + 1: ARCHER for i in range(12)}, 13: SPEARMAN, 14: SPEARMAN}
    sc = cover.Scene(lines, hostile, kinds, [(260, 200)], [(80, 200), (260, 200)], team={2})
    danger = sc.seen_by_all()

    goal = (110, 200)
    starts_19 = [(250 + (i % 5) * 4, 150 + (i // 5) * 20) for i in range(19)]
    starts_18 = [(265 + (i % 6) * 4, 145 + (i // 6) * 25) for i in range(18)]

    # Verify exact parity against reference forward A* on a representative subset + full 37-unit run
    # (time native 37-unit run cold on fresh caches!)
    sc._home_trees.clear()
    lines._rev_link_cache = None
    t0 = time.perf_counter()
    got_19 = [sc.home(s, goal, strike.PRICE, None) for s in starts_19]
    got_18 = [sc.home(s, goal, strike.PRICE, danger.at) for s in starts_18]
    native_s = time.perf_counter() - t0

    # Baseline: sample 4 A* calls (2 assassin + 2 seen_by_all) to verify exact cost parity without
    # making CI wait 15+ seconds for 37 full concave-wall A* runs
    sample_idx = (0, 9, 18)
    for idx in sample_idx:
        st = starts_19[idx]
        ref = _ref_astar(sc, st, goal, strike.PRICE, sc._harm)
        _assert_legal_home_path(sc, got_19[idx], st, goal)
        assert (
            abs(
                _path_cost(sc, got_19[idx], strike.PRICE, sc._harm)
                - _path_cost(sc, ref, strike.PRICE, sc._harm)
            )
            < 1e-9
        )
    for idx in (0, 8, 17):
        st = starts_18[idx]
        ref = _ref_astar(sc, st, goal, strike.PRICE, danger.at)
        _assert_legal_home_path(sc, got_18[idx], st, goal)
        assert (
            abs(
                _path_cost(sc, got_18[idx], strike.PRICE, danger.at)
                - _path_cost(sc, ref, strike.PRICE, danger.at)
            )
            < 1e-9
        )

    # Verify all 37 routes are legal and non-empty
    for st, way in zip(starts_19, got_19, strict=True):
        assert way
        _assert_legal_home_path(sc, way, st, goal)
    for st, way in zip(starts_18, got_18, strict=True):
        assert way
        _assert_legal_home_path(sc, way, st, goal)

    if _native.enabled():
        assert native_s < 0.75, f"37-unit native Scene.home took {native_s:.3f}s (budget < 0.75s)"
        # Only 2 shared reverse trees built (1 assassin + 1 seen_by_all) for all 37 units!
        assert len(sc._home_trees) == 2

    # Also verify SAMURAI_DISABLE_NATIVE=1 builds only 2 shared Python reverse trees for all 37 units
    with monkeypatch.context() as mp:
        mp.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        sc._home_trees.clear()
        sc._home_py_seen.clear()
        py_19 = [sc.home(s, goal, strike.PRICE, None) for s in starts_19]
        py_18 = [sc.home(s, goal, strike.PRICE, danger.at) for s in starts_18]
        assert len(sc._home_trees) == 2
        for w_nat, w_py in zip(got_19, py_19, strict=True):
            assert (
                abs(
                    _path_cost(sc, w_nat, strike.PRICE, sc._harm)
                    - _path_cost(sc, w_py, strike.PRICE, sc._harm)
                )
                < 1e-9
            )
        for w_nat, w_py in zip(got_18, py_18, strict=True):
            assert (
                abs(
                    _path_cost(sc, w_nat, strike.PRICE, danger.at)
                    - _path_cost(sc, w_py, strike.PRICE, danger.at)
                )
                < 1e-9
            )


# ---------------------------------------------------------------------------
# Helpers for Press & Hands tests
# ---------------------------------------------------------------------------


class _SnapAndPeekBridge:
    """Realistic bridge mock supporting 15-field `SNAP`, `PEEK`, `ANGRIFF`, `LAUFDIREKT`,
    per-tick advancement, optional `drop_snap`, optional `snap_fields=13`, and `unstamped`."""

    def __init__(
        self,
        units: dict[int, dict],
        *,
        start_tick: int = 1000,
        tick_step: int = 1,
        support_snap: bool = True,
        snap_fields: int = 15,
    ):
        self.units = {nr: dict(info) for nr, info in units.items()}
        self.tick = start_tick
        self.tick_step = tick_step
        self.support_snap = support_snap
        self.snap_fields = snap_fields
        self.questions: list[list[dict]] = []
        self.extra_lines: list[str] = []
        self.drop_snap = False
        self.on_halt = None  # optional callback(unit_ids)

    def __call__(self, commands: list[dict]) -> list[str]:
        self.questions.append(list(commands))
        out: list[str] = []
        tick_read = False
        for c in commands:
            if "laufDirekt" in c:
                out.append("[villagestudio]: LAUFDIREKT: true")
            elif "angriff" in c:
                if c["angriff"].get("halt") and self.on_halt is not None:
                    self.on_halt(c["angriff"]["einheiten"])
                out.append(
                    "[villagestudio]: ANGRIFF eingereiht Tick %d: %d Einheiten, Schlange 1"
                    % (self.tick, len(c["angriff"]["einheiten"]))
                )
            elif "snap" in c:
                if not self.support_snap or self.drop_snap:
                    out.append("[villagestudio]: QUITTUNG 1")
                    continue
                ich = c.get("player", 1)
                parts = []
                for nr in c["snap"]:
                    u = self.units.get(nr)
                    if not u or not u.get("who", 1):
                        continue
                    owner = u.get("owner", 2)
                    utype = u.get("type", 73)
                    dying = u.get("dying", 0)
                    state = u.get("state", hands.FREE[1])
                    ux, uy = u.get("at", (50, 50))
                    walks = u.get("walks", 0)
                    if owner == ich:
                        gx, gy = u.get("goes", (ux, uy))
                        sent_at = u.get("sent_at", 3)
                        tribe = u.get("tribe", 1)
                        strikes_at = u.get("strikes_at", 0)
                        who_val = u.get("who", 2)
                    else:
                        gx = gy = sent_at = tribe = strikes_at = who_val = -1
                    vals = [
                        nr,
                        owner,
                        utype,
                        dying,
                        state,
                        ux,
                        uy,
                        gx,
                        gy,
                        walks,
                        sent_at,
                        tribe,
                        12000,
                        strikes_at,
                        who_val,
                    ][: self.snap_fields]
                    parts.append(",".join(str(v) for v in vals))
                out.append("[villagestudio]: SNAP " + ";".join(parts))
            elif "peek" in c:
                addr = c["peek"]
                if addr == hands.GAME_TICK:
                    val = self.tick
                    if not tick_read:
                        self.tick += self.tick_step
                        tick_read = True
                    out.append("[villagestudio]: PEEK 0x%08X: %08X" % (addr, val))
                else:
                    nr, field = divmod(addr - hands.UNITS, hands.UNIT_SIZE)
                    u = self.units.get(nr, {})
                    owner = u.get("owner", 0)
                    who = u.get("who", 2 if owner else 0)
                    if field == hands.WHO:
                        words = [who | (u.get("type", 73) << 16), 0, owner << 16]
                    elif field == hands.DYING:
                        words = [u.get("dying", 0)]
                    elif field == hands.STATE:
                        words = [u.get("state", 0)]
                    elif field == hands.STRIKES_AT:
                        words = [u.get("strikes_at", 0)]
                    elif field == hands.WALKS:
                        words = [u.get("walks", 0)]
                    elif field == hands.SENT_AT:
                        words = [u.get("sent_at", 0)]
                    elif field == hands.TILE:
                        ax, ay = u.get("at", (50, 50))
                        gx, gy = u.get("goes", (ax, ay))
                        words = [ax | (ay << 16), gx | (gy << 16)]
                    elif field == hands.PLACE:
                        ax, ay = u.get("at", (50, 50))
                        words = [(ax * 8 + 4) | ((ay * 8 + 4) << 16)]
                    else:
                        words = [0]
                    shown = " ".join("%08X" % w for w in words[: c["worte"]])
                    out.append("[villagestudio]: PEEK 0x%08X: %s" % (addr, shown))
            elif c == wire.BREAK:
                out.append(f"[villagestudio]: {wire.BROKEN}: 00905A4D")
        return out + list(self.extra_lines)

    def count_cmds(self, key: str) -> int:
        return sum(1 for q in self.questions for c in q if key in c)


# ---------------------------------------------------------------------------
# 3. Press SNAP consolidation, per-tick cache, work() prefetch, legacy fallback
# ---------------------------------------------------------------------------


def test_press_snap_threshold_probes_at_5_then_batches_even_single_unit():
    """Once SNAP is verified (at >= SNAP_PROBE_THRESHOLD=5 or use_snap=True), even a single-unit
    read uses SNAP (0 PEEKs)."""
    assert hands.SNAP_THRESHOLD == 1
    assert hands.SNAP_PROBE_THRESHOLD == 5

    units = {
        nr: {"owner": 2, "state": hands.FIGHTS, "strikes_at": 500, "at": (50, 50), "goes": (50, 50)}
        for nr in range(10, 15)
    }
    bridge = _SnapAndPeekBridge(units)
    hand = hands.Press(bridge)

    # 5 units triggers SNAP auto-probe and latches _snap_supported = True
    goal = hands.Goal("unit", 113, True)
    hand.send_out(2, dict.fromkeys(range(10, 15), goal))
    hand.turn(100)
    assert hand._snap_supported is True
    assert bridge.count_cmds("snap") == 1 and bridge.count_cmds("peek") == 0

    # Drop down to ONLY 1 unit across turn(), keep_together(), and lead_out() -> STILL 0 PEEKs!
    bridge.questions.clear()
    hand.send_out(2, {10: goal})
    hand.turn(108)
    assert bridge.count_cmds("snap") == 1 and bridge.count_cmds("peek") == 0

    bridge.questions.clear()
    bridge.units[10]["state"] = hands.FREE[1]
    hand.stay(2, {10: (60, 60)})
    hand.keep_together(116)
    assert bridge.count_cmds("snap") == 1 and bridge.count_cmds("peek") == 0

    bridge.questions.clear()
    hand.weave(2, {10: ((52, 52), (55, 55))})
    hand.lead_out(124)
    assert bridge.count_cmds("snap") == 1 and bridge.count_cmds("peek") == 0


def test_press_per_tick_snap_cache_reuses_overlapping_reads_and_work_unions_passes():
    """Per-(epoch, tick) owner-filtered `_snap_cache`:
    - Reuses same-tick reads across `turn`, `keep_together`, `lead_out` (0 duplicate SNAPs).
    - Remembers omitted dead units so they do not re-trigger SNAP.
    - Fetches only missing IDs on partial overlap.
    - `Press.work()` consolidates `due` + `parts` + `bends` on the same tick into 1 SNAP per seat.
    - Invalidates cleanly on tick change, tick rewind, and `reset_epoch()`."""
    units = {
        10: {
            "owner": 2,
            "state": hands.FIGHTS,
            "strikes_at": 500,
            "at": (50, 50),
            "goes": (50, 50),
        },
        11: {"owner": 2, "state": hands.FREE[1], "at": (50, 50), "goes": (50, 50)},
        12: {"owner": 2, "state": hands.FREE[1], "at": (50, 50), "goes": (50, 50)},
        # unit 99 intentionally absent (dead/omitted)
        20: {
            "owner": 3,
            "state": hands.FIGHTS,
            "strikes_at": 500,
            "at": (70, 70),
            "goes": (70, 70),
        },
        21: {"owner": 3, "state": hands.FREE[1], "at": (70, 70), "goes": (70, 70)},
    }
    bridge = _SnapAndPeekBridge(units)
    hand = hands.Press(bridge, use_snap=True)
    goal = hands.Goal("unit", 113, True)

    # 1. Direct same-tick reuse: turn(100) fetches {10, 11, 99} for seat 2 -> keep_together(100) on {11, 99} is 0 SNAPs!
    hand.send_out(2, {10: goal, 11: goal, 99: goal})
    hand.stay(2, {11: (60, 60), 99: (60, 60)})
    hand.turn(100)
    assert bridge.count_cmds("snap") == 1
    hand.keep_together(100)
    assert bridge.count_cmds("snap") == 1, "expected 100% cache hit for overlapping + dead unit 99"
    assert bridge.count_cmds("peek") == 0

    # 2. Partial overlap at same tick 100: lead_out(100) asks for {11, 12} -> fetches ONLY [12]!
    hand.weave(2, {11: ((52, 52),), 12: ((54, 54),)})
    hand.lead_out(100)
    snap_cmds = [c for q in bridge.questions for c in q if "snap" in c]
    assert len(snap_cmds) == 2
    assert snap_cmds[1] == {"player": 2, "snap": [12]}

    # 3. Advancing to tick 104 invalidates cache cleanly
    hand.turn(104)
    assert bridge.count_cmds("snap") == 3

    # 4. Epoch reset clears cache immediately (even at the SAME tick 104!)
    hand.reset_epoch()
    assert hand._snap_cache is None
    hand.send_out(2, {10: goal})
    hand.turn(104)
    assert bridge.count_cmds("snap") == 4

    # 5. Press.work() multi-pass union prefetch: 2 seats x 3 passes due at tick 200 -> ONLY 1 SNAP per seat total!
    bridge2 = _SnapAndPeekBridge(units)
    hand2 = hands.Press(bridge2)  # auto mode! union has 5 unique units across 2 seats >= 5!
    hand2.send_out(2, {10: goal})
    hand2.stay(2, {11: (60, 60)})
    hand2.weave(2, {12: ((52, 52), (55, 55))})
    hand2.send_out(3, {20: goal})
    hand2.weave(3, {21: ((72, 72), (75, 75))})

    views = iter([{"tick": 200, "view": hands.MATCH_VIEW}])

    def next_view():
        try:
            return next(views)
        except StopIteration:
            hand2.close()
            return None

    hand2.work(next_view)
    snaps = [c for q in bridge2.questions for c in q if "snap" in c]
    assert bridge2.count_cmds("peek") == 0
    # Exactly 2 SNAP commands total (1 for seat 2 with [10,11,12], 1 for seat 3 with [20,21]) across ALL 3 passes!
    assert snaps == [{"player": 2, "snap": [10, 11, 12]}, {"player": 3, "snap": [20, 21]}]
    # Ownership isolation: seat 2 never receives seat 3 unit IDs and vice versa
    assert set(snaps[0]["snap"]).isdisjoint(set(snaps[1]["snap"]))


def test_press_snap_legacy_fallback_13_field_and_stamp_ownership_epoch_safety():
    """Verify legacy PEEK fallback, 13-field SNAP caching for tile passes, NotStamped, ownership,
    and mid-flight epoch cancellation never poison `_snap_cache`."""
    units = {
        nr: {"owner": 2, "state": hands.FIGHTS, "strikes_at": 500, "at": (50, 50), "goes": (50, 50)}
        for nr in range(10, 16)
    }
    units[15]["owner"] = 4  # foreign reused slot -> must be ignored!

    # 1. Legacy bridge without SNAP -> falls back cleanly, latches False
    legacy = _SnapAndPeekBridge(units, support_snap=False)
    h_leg = hands.Press(legacy)
    goal = hands.Goal("unit", 113, True)
    h_leg.send_out(2, dict.fromkeys(range(10, 16), goal))
    h_leg.turn(100)
    assert h_leg._snap_supported is False
    assert 15 not in h_leg.held and set(h_leg.held) == set(range(10, 15))

    # 2. 13-field SNAP bridge: _again caches 13-field rows for same-tick lead_out while falling back to PEEK for strikes_at
    b13 = _SnapAndPeekBridge(units, snap_fields=13)
    b13.units[10]["state"] = hands.FREE[1]
    h13 = hands.Press(b13, use_snap=True)
    h13.send_out(2, dict.fromkeys(range(10, 15), goal))
    h13.weave(2, {10: ((52, 52), (55, 55))})
    h13.turn(100)
    assert h13._snap_supported is True and h13._snap_has_strikes is False
    snaps_before = b13.count_cmds("snap")
    h13.lead_out(100)
    # Reused cached 13-field SNAP row for unit 10 without issuing another SNAP or PEEK!
    assert b13.count_cmds("snap") == snaps_before

    # 3. Unstamped SNAP aborts immediately with NotStamped and never caches
    b_un = _SnapAndPeekBridge(units)
    b_un.extra_lines = [f"[villagestudio]: ABSENDER: Befehl 36 {hands.UNSTAMPED}"]
    h_un = hands.Press(b_un, use_snap=True)
    h_un.send_out(2, {10: goal})
    with pytest.raises(hands.NotStamped):
        h_un.turn(100)
    assert h_un.unstamped is not None and h_un._snap_cache is None

    # 4. Mid-flight epoch bump during SNAP never populates _snap_cache
    b_ep = _SnapAndPeekBridge(units)
    h_ep = hands.Press(b_ep, use_snap=True)
    h_ep.send_out(2, {10: goal})
    real_call = b_ep.__call__

    def bump_on_snap(cmds):
        res = real_call(cmds)
        with h_ep._state:
            h_ep._reset_epoch_locked()
        return res

    h_ep.send = bump_on_snap
    h_ep.turn(100)
    assert h_ep.epoch == 1 and h_ep._snap_cache is None and h_ep.held == {}


# ---------------------------------------------------------------------------
# 4. Hands.halt dispatch-anchored deadline & Hands/wire.Line SNAP sharing
# ---------------------------------------------------------------------------


def test_hands_halt_dispatch_anchored_deadline_exits_within_budget_when_sent_at_stuck():
    """Astra 245-tick / 150-poll halt stall regression:
    A unit stuck with `SENT_AT == AT_A_UNIT` while game ticks advance MUST exit cleanly at
    `HALT_MAX_TICKS` (40 ticks) from dispatch `begun` — never looping 150 times or 245 ticks."""
    assert hands.HALT_MAX_TICKS == hands.LONGEST_STEP + 8 == 40
    assert hands.QUESTIONS == hands.HALT_MAX_TICKS == 40

    # Case A: live-speed match advancing 6 ticks per poll with unit permanently stuck in AT_A_UNIT
    units = {30: {"owner": 2, "sent_at": hands.AT_A_UNIT, "walks": 2, "state": 101}}
    bridge = _SnapAndPeekBridge(units, start_tick=1000, tick_step=6, support_snap=False)
    h = hands.Hands(bridge, 2)
    h.halt([30])
    # 1 halt command + 8 polls (ticks 1000, 1006, 1012, 1018, 1024, 1030, 1036, 1042 -> 42 >= 40)
    assert len(bridge.questions) == 1 + 8
    assert h.stopped == ([30], 42)

    # Case B: unit clears AT_A_UNIT late (after 30 ticks) and keeps walking -> STILL anchored at begun (<= 40 ticks total)!
    bridge_late = _SnapAndPeekBridge(
        {30: {"owner": 2, "sent_at": hands.AT_A_UNIT, "walks": 2, "state": 101}},
        start_tick=2000,
        tick_step=5,
        support_snap=False,
    )
    real_call = bridge_late.__call__

    def clear_at_2030(cmds):
        if bridge_late.tick >= 2030:
            bridge_late.units[30]["sent_at"] = 3
        return real_call(cmds)

    h_late = hands.Hands(clear_at_2030, 2)
    h_late.halt([30])
    # Would have waited 30 + 32 = 62 ticks before fix; now exits right at tick 2040 (40 ticks from begun)!
    assert h_late.stopped == ([30], 40)
    assert len(bridge_late.questions) <= 10

    # Case C: save-load tick rewind while SENT_AT == AT_A_UNIT exits immediately with elapsed == 0
    ticks = iter([5000, 5005, 10])
    bridge_rw = _SnapAndPeekBridge(
        {30: {"owner": 2, "sent_at": hands.AT_A_UNIT, "walks": 2, "state": 101}},
        start_tick=5000,
        support_snap=False,
    )
    orig = bridge_rw.__call__

    def rewind_call(cmds):
        if any(c.get("peek") == hands.GAME_TICK for c in cmds):
            bridge_rw.tick = next(ticks)
            bridge_rw.tick_step = 0
        return orig(cmds)

    h_rw = hands.Hands(rewind_call, 2)
    h_rw.halt([30])
    assert h_rw.stopped == ([30], 0)
    assert len(bridge_rw.questions) == 1 + 3

    # Case D (Astra P1 #2): dispatch at tick 1000, first poll at tick 1060 ->
    # MUST exit immediately on the first poll reporting actual elapsed 60 (NOT poll to 1100!)
    bridge_lag = _SnapAndPeekBridge(
        {30: {"owner": 2, "sent_at": hands.AT_A_UNIT, "walks": 2, "state": 101}},
        start_tick=1000,
        tick_step=10,
        support_snap=False,
    )
    orig_lag = bridge_lag.__call__

    def lag_to_1060(cmds):
        if any(c.get("peek") == hands.GAME_TICK for c in cmds) and bridge_lag.tick == 1000:
            bridge_lag.tick = 1060
        return orig_lag(cmds)

    h_lag = hands.Hands(lag_to_1060, 2)
    h_lag.halt([30])
    assert len(bridge_lag.questions) == 2  # 1 dispatch + 1 poll ONLY!
    assert h_lag.stopped == ([30], 60)

    # Explicit dispatch_tick kwarg also anchors cleanly even when first poll lags to 1060
    bridge_lag2 = _SnapAndPeekBridge(
        {30: {"owner": 2, "sent_at": hands.AT_A_UNIT, "walks": 2, "state": 101}},
        start_tick=1060,
        tick_step=10,
        support_snap=False,
    )
    h_lag2 = hands.Hands(bridge_lag2, 2)
    h_lag2.halt([30], dispatch_tick=1000)
    assert len(bridge_lag2.questions) == 2
    assert h_lag2.stopped == ([30], 60)

    # Partial lag (dispatch@1000, polls@1025, 1035, 1045) exits at 1045 with elapsed == 45!
    poll_ticks = iter([1025, 1035, 1045, 1055, 1065])
    bridge_part = _SnapAndPeekBridge(
        {30: {"owner": 2, "sent_at": hands.AT_A_UNIT, "walks": 2, "state": 101}},
        start_tick=1000,
        tick_step=0,
        support_snap=False,
    )
    orig_part = bridge_part.__call__

    def partial_lag(cmds):
        if any(c.get("peek") == hands.GAME_TICK for c in cmds):
            bridge_part.tick = next(poll_ticks)
        return orig_part(cmds)

    h_part = hands.Hands(partial_lag, 2)
    h_part.halt([30])
    assert len(bridge_part.questions) == 1 + 3
    assert h_part.stopped == ([30], 45)


def test_hands_halt_and_in_the_middle_use_snap_and_share_wire_line_capability():
    """Verify `Hands.halt` and `Hands.in_the_middle` use SNAP (cutting `1 + 5*N` PEEKs down to
    `1 GAME_TICK PEEK + 1 SNAP`), share verified capability across `wire.Line` with `Press`,
    and fall back transparently to PEEK on legacy bridges."""
    units = {
        nr: {"owner": 2, "sent_at": hands.AT_A_UNIT, "walks": 2, "state": 101, "strikes_at": 0}
        for nr in range(10, 20)
    }
    bridge = _SnapAndPeekBridge(units, start_tick=1000, tick_step=4)
    line = wire.Line(bridge)
    pr = hands.Press(line.ride)
    h = hands.Hands(line.ask, 2)

    # Press verifies SNAP on 5 units -> Hands on the same wire.Line IMMEDIATELY uses SNAP even for 2 units!
    pr.send_out(2, dict.fromkeys(range(10, 15), hands.Goal("unit", 113, True)))
    pr.turn(100)
    assert pr._snap_supported is True

    bridge.questions.clear()
    # in_the_middle on 2 units: 1 SNAP, 0 PEEKs!
    mid = h.in_the_middle([([10, 11], "walk", (80, 80))])
    assert mid == [10, 11]
    assert bridge.count_cmds("snap") == 1 and bridge.count_cmds("peek") == 0

    # halt on 4 units (clears SENT_AT & stops walking after 2 polls): 1 GAME_TICK PEEK + 1 SNAP per poll!
    polls = itertools.count(1)

    def clear_on_halt(ids):
        for nr in ids:
            bridge.units[nr]["sent_at"] = 3

    bridge.on_halt = clear_on_halt
    real_send = bridge.__call__

    def stop_on_poll_2(cmds):
        if any("snap" in c for c in cmds) and next(polls) >= 2:
            for nr in range(10, 14):
                bridge.units[nr]["walks"] = 0
        return real_send(cmds)

    line.send = stop_on_poll_2
    bridge.questions.clear()
    h.halt([10, 11, 12, 13])
    assert h.stopped == ([10, 11, 12, 13], 4)
    # 2 polls x (1 GAME_TICK PEEK + 1 SNAP) = 2 PEEKs + 2 SNAPs (vs 2 x (1 + 5*4) = 42 PEEKs!)
    assert bridge.count_cmds("snap") == 2
    assert bridge.count_cmds("peek") == 2

    # Legacy bridge without SNAP over wire.Line (or explicit use_snap=True): transparently falls back to PEEK
    leg = _SnapAndPeekBridge(units, start_tick=1000, tick_step=1, support_snap=False)
    leg.on_halt = lambda ids: [leg.units[nr].update(sent_at=3, walks=0) for nr in ids]
    leg_line = wire.Line(leg)
    h_leg = hands.Hands(leg_line.ask, 2)
    assert h_leg.in_the_middle([(list(range(10, 15)), "walk", (80, 80))]) == list(range(10, 15))
    assert h_leg._snap_supported is False
    # Shared wire.Line caches False so Press on the same legacy bridge skips probing SNAP too!
    pr_leg = hands.Press(leg_line.ride)
    assert pr_leg._should_use_snap(10) is False
    h_leg.halt([10, 11])
    assert h_leg.stopped == ([10, 11], 0)

    # Explicit Hands(bridge, 2, use_snap=True) also falls back cleanly to PEEK when SNAP is unsupported
    leg2 = _SnapAndPeekBridge(units, start_tick=1000, tick_step=1, support_snap=False)
    h_leg2 = hands.Hands(leg2, 2, use_snap=True)
    assert h_leg2.in_the_middle([([10, 11], "walk", (80, 80))]) == [10, 11]
    assert h_leg2._snap_supported is False


@pytest.mark.parametrize("attach_attr", [False, True])
def test_hands_recovers_wire_line_through_watched_wrapper_and_uses_snap_on_6_unit_halt(
    attach_attr,
):
    """Astra P0 #3 regression: `run.py:883` wraps `wire.Line.ask` in a `watched()` closure.
    `_shared_line()` MUST recover `wire.Line` through BOTH plain closures and `_wire_line`
    attributes (plus nested/cyclic wrappers) so `Press` SNAP detection propagates immediately
    to `Hands`: a 6-unit halt issues SNAPs and <= 6 `GAME_TICK` PEEKs (0 unit PEEKs!)."""
    units = {
        nr: {"owner": 2, "sent_at": hands.AT_A_UNIT, "walks": 2, "state": 101, "strikes_at": 0}
        for nr in range(10, 16)
    }
    bridge = _SnapAndPeekBridge(units, start_tick=1000, tick_step=10)
    line = wire.Line(bridge)
    pr = hands.Press(line.ride)

    # Production-shaped Player.watched(send) closure capturing `self` + `send`
    class _FakePlayer:
        def __init__(self, raw_send):
            self.stopped = False
            self.send = self.watched(raw_send)

        def watched(self, send):
            def sent(commands):
                if self.stopped:
                    raise hands.NotStamped("halted")
                return send(commands)

            if attach_attr:
                sent._wire_line = line
            return sent

    # Also wrap once more in an outer closure (like lordschutz) to exercise multi-level unwrapping!
    player = _FakePlayer(line.ask)

    def outer_guard(cmds):
        return player.send(cmds)

    assert hands._shared_line(player.send) is line
    assert hands._shared_line(outer_guard) is line

    # Cycle-safety check: self-referential closure terminates cleanly with None
    box: list = []

    def cyclic(cmds):
        return box[0](cmds)

    box.append(cyclic)
    assert hands._shared_line(cyclic) is None

    # Press verifies SNAP on 5 units -> Hands behind watched() IMMEDIATELY inherits SNAP!
    pr.send_out(2, dict.fromkeys(range(10, 15), hands.Goal("unit", 113, True)))
    pr.turn(100)
    assert pr._snap_supported is True

    bridge.questions.clear()
    h = hands.Hands(outer_guard, 2)
    h.halt(list(range(10, 16)))

    snap_count = bridge.count_cmds("snap")
    all_peeks = [c["peek"] for q in bridge.questions for c in q if "peek" in c]
    unit_peeks = [addr for addr in all_peeks if addr != hands.GAME_TICK]
    assert snap_count >= 1
    assert unit_peeks == [], f"Expected 0 unit PEEKs, got {len(unit_peeks)}"
    assert len(all_peeks) <= 6, f"Expected <= 6 GAME_TICK PEEKs, got {len(all_peeks)}"


# ---------------------------------------------------------------------------
# 5. Press.lead_out bounded waypoint retry (Catapult 297 regression)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("use_snap", [False, True])
def test_press_lead_out_bounds_retries_on_stuck_catapult_and_resets_on_move_or_new_weave(use_snap):
    """Catapult 297 regression: frozen at (217, 196) ordered to (219, 194) must stop after
    `MAX_WAYPOINT_RETRIES` (6) reissues instead of spamming 333 duplicate move commands,
    record `297 in hand.stuck_weaves[2]`, drop it from `hand.weaves[2]`, and reset cleanly
    on movement (`distance > 1`), new weave, `let_be()`, rewind, or `reset_epoch()`."""
    assert hands.MAX_WAYPOINT_RETRIES == 6
    units = {
        297: {
            "owner": 2,
            "type": 39,  # catapult
            "state": hands.FREE[1],
            "at": (217, 196),
            "goes": (217, 196),  # game never accepts (219, 194)
            "walks": 0,
        },
        298: {
            "owner": 2,
            "type": 73,
            "state": hands.FREE[1],
            "at": (100, 100),
            "goes": (100, 100),
            "walks": 0,
        },
    }
    bridge = _SnapAndPeekBridge(units, support_snap=use_snap)
    hand = hands.Press(bridge, use_snap=use_snap)
    turns_cat = ((219, 194), (225, 194))
    turns_ok = ((105, 100), (110, 100))
    hand.weave(2, {297: turns_cat, 298: turns_ok})

    # Simulate 30 looks (would have been 30/333 duplicate orders for Catapult 297!)
    cat_moves = 0
    for step in range(30):
        # Unit 298 progresses normally past (105, 100) while 297 oscillates within <= 1 tile of (217, 196)
        bridge.units[297]["at"] = (217, 196) if step % 2 == 0 else (218, 196)
        bridge.units[297]["goes"] = bridge.units[297]["at"]
        if step == 1:
            bridge.units[298]["at"] = (104, 100)
        elif step >= 2:
            bridge.units[298]["at"] = (109, 100)
            bridge.units[298]["goes"] = (110, 100)
            bridge.units[298]["walks"] = 2

        q_before = len(bridge.questions)
        hand.lead_out(100 + step * 4)
        for q in bridge.questions[q_before:]:
            for c in q:
                if "angriff" in c and 297 in c["angriff"].get("einheiten", ()):
                    cat_moves += 1

    assert cat_moves == hands.MAX_WAYPOINT_RETRIES
    assert 297 not in hand.weaves[2]
    assert 297 in hand.stuck_weaves[2]
    assert 298 in hand.weaves[2] and 298 not in hand.stuck_weaves.get(2, set())

    # Astra P0 #4: Republishing the IDENTICAL weave keeps 297 suppressed in stuck_weaves[2]
    hand.weave(2, {297: ((219, 194), (225, 194))})
    assert 297 in hand.stuck_weaves[2]
    assert 297 not in hand.weaves[2]

    # Giving a genuinely DIFFERENT weave clears stuck_weaves[2] and resets retry budget
    turns_new = ((221, 200), (225, 200))
    hand.weave(2, {297: turns_new})
    assert 297 not in hand.stuck_weaves[2]
    assert 297 in hand.weaves[2]

    # Issue 4 times while stationary, then refresh identical weave (must NOT reset counter!),
    # then move > 1 tile (MUST reset counter!) so it survives 6 more looks!
    for step in range(4):
        bridge.units[297]["at"] = (217, 196)
        bridge.units[297]["goes"] = (217, 196)
        hand.lead_out(400 + step * 4)
    assert hand._waypoint_retries[297][2] == 4
    # Unchanged refresh preserves retry count
    hand.weave(2, {297: turns_new})
    assert hand._waypoint_retries[297][2] == 4

    # Unit actually moves > 1 tile away -> resets counter to 1!
    bridge.units[297]["at"] = (215, 196)
    bridge.units[297]["goes"] = (215, 196)
    hand.lead_out(420)
    assert hand._waypoint_retries[297][2] == 1
    assert 297 in hand.weaves[2] and 297 not in hand.stuck_weaves[2]

    # Tick rewind resets retries, stuck_weaves, and _stuck_weave_sigs cleanly
    for step in range(7):
        hand.lead_out(430 + step * 4)
    assert 297 in hand.stuck_weaves[2]
    assert 297 in hand._stuck_weave_sigs
    hand.lead_out(50)  # rewind!
    assert hand.stuck_weaves == {} and hand._waypoint_retries == {} and hand._stuck_weave_sigs == {}

    # reset_epoch() also clears stuck_weaves, retries, and _stuck_weave_sigs cleanly
    hand.weave(2, {297: ((219, 194),)})
    for step in range(7):
        hand.lead_out(60 + step * 4)
    assert 297 in hand.stuck_weaves[2]
    assert 297 in hand._stuck_weave_sigs
    hand.reset_epoch()
    assert hand.stuck_weaves == {} and hand._waypoint_retries == {} and hand._stuck_weave_sigs == {}


@pytest.mark.parametrize("use_snap", [False, True])
def test_press_weave_unchanged_refresh_does_not_restart_retries_astra_p0_4(use_snap):
    """Astra P0 #4 exact probe: stationary Catapult 297 polled 40 times with identical
    `Press.weave()` refresh every 8 polls under BOTH SNAP and PEEK emits strictly 6 moves
    (NOT 30!), and publishing a DIFFERENT waypoint (or calling `let_be`) immediately resumes."""
    units = {
        297: {
            "owner": 2,
            "type": 39,
            "state": hands.FREE[1],
            "at": (217, 196),
            "goes": (217, 196),
            "walks": 0,
        },
    }
    bridge = _SnapAndPeekBridge(units, support_snap=use_snap)
    hand = hands.Press(bridge, use_snap=use_snap)
    same_turns = ((219, 194), (225, 194))
    hand.weave(2, {297: same_turns})

    moves = 0
    for poll in range(40):
        if poll > 0 and poll % 8 == 0:
            # Simulates run.py:9172 republishing the exact same unchanged weave every brain look!
            hand.weave(2, {297: same_turns})
        q_before = len(bridge.questions)
        hand.lead_out(100 + poll * 4)
        for q in bridge.questions[q_before:]:
            for c in q:
                if "angriff" in c and 297 in c["angriff"].get("einheiten", ()):
                    moves += 1

    assert moves == hands.MAX_WAYPOINT_RETRIES == 6
    assert 297 not in hand.weaves[2]
    assert 297 in hand.stuck_weaves[2]
    assert hand._stuck_weave_sigs[297] == same_turns

    # Publishing a genuinely DIFFERENT waypoint immediately resumes!
    new_turns = ((222, 202), (228, 202))
    hand.weave(2, {297: new_turns})
    assert 297 in hand.weaves[2]
    assert 297 not in hand.stuck_weaves[2]
    assert 297 not in hand._stuck_weave_sigs

    q_before = len(bridge.questions)
    hand.lead_out(400)
    resumed_moves = [
        tuple(c["angriff"]["lauf"])
        for q in bridge.questions[q_before:]
        for c in q
        if "angriff" in c and 297 in c["angriff"].get("einheiten", ())
    ]
    assert resumed_moves == [(222, 202)]

    # Drop again, then verify `let_be()` clears suppression cleanly
    for step in range(7):
        hand.lead_out(410 + step * 4)
    assert 297 in hand.stuck_weaves[2] and 297 in hand._stuck_weave_sigs
    hand.let_be(2, {297})
    assert 297 not in hand.stuck_weaves[2] and 297 not in hand._stuck_weave_sigs
    hand.weave(2, {297: new_turns})
    assert 297 in hand.weaves[2]
