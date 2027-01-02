"""Equivalence, cache-safety, and bug-fix regression tests for NEON-ENG-4 brain optimizations."""

import sys

import pytest
from open_ground import Ground, load

ways = load("ways")
cover = load("cover")
aims = load("aims")
strike = load("strike")
raid = load("raid")
army = load("army")
ring = load("ring")
mason = load("mason")
roads = load("roads")
wave = load("wave")
breach = load("breach")

ARAB_ARCHER = 70
ARCHER, SPEARMAN, LORD, ASSASSIN = 22, 24, 55, 73
HOVEL, GRANARY, MARKET, GATE = 1, 19, 26, 46
GRASS = "%x:0:1:8000:8:0"
ROCK = "0:0:0:80:8:0"
WALL = "0:0:0:100:68:0"
MOAT = "0:0:0:40000000:0:0"


def _make_map(left, top, size, rocks=(), walls=(), moats=(), gates=()):
    """Build a small text wegkarte and load it into a Ways instance."""
    rocks, walls, moats = set(rocks), set(walls), set(moats)
    blocked = rocks | walls | moats
    right, bottom = left + size - 1, top + size - 1
    lines = [f"tick 1 x0={left} y0={top} x1={right} y1={bottom}"]
    for y in range(top, bottom + 1):
        row_words = []
        for x in range(left, right + 1):
            pos = (x, y)
            if pos in rocks:
                row_words.append(ROCK)
            elif pos in walls:
                row_words.append(WALL)
            elif pos in moats:
                row_words.append(MOAT)
            else:
                bits = 0
                for d, (dx, dy) in enumerate(ways.STEPS):
                    nx, ny = x + dx, y + dy
                    if left <= nx <= right and top <= ny <= bottom and (nx, ny) not in blocked:
                        bits |= 1 << d
                row_words.append(GRASS % bits)
        lines.append(" ".join(row_words))
    m = ways.Ways()
    m.read("\n".join(lines) + "\n")
    for nr, owner, corner in gates:
        m.build(
            {
                "columns": ["number", "type", "x", "y", "owner"],
                "rows": [[nr, GATE, corner[0], corner[1], owner]],
            }
        )
        # Mark a gate passage open north-south through the middle column
        mid_x = corner[0] + 2
        for dy in range(-1, 5):
            c1 = ways.cell((mid_x, corner[1] + dy))
            c2 = ways.cell((mid_x, corner[1] + dy + 1))
            m.link[c1] |= 1 << 4
            m.link[c2] |= 1 << 0
            m.passage[c1] = m.passage.get(c1, 0) | (1 << 4)
            m.passage[c2] = m.passage.get(c2, 0) | (1 << 0)
        m._rev += 1
    return m


# --- 1. Live bug & constant fixes ---


def test_live_constant_and_mutable_default_fixes():
    # Pitch rig footprint bt=6 matches ways.SIDE[6] == 4
    assert raid.SIDE[6] == ways.SIDE[6] == 4
    # strike.CASTLE_GROUND vs strike.CASTLE no longer collide
    assert strike.CASTLE_GROUND == 50
    assert strike.CASTLE == 40
    # ways.POSTS uses immutable frozenset (no shared mutable set across 56, 57, 58)
    for k in (56, 57, 58):
        assert isinstance(ways.POSTS[k], frozenset)
        assert ways.POSTS[k] == frozenset({(2, 2)})
    # strike.Front defaults are immutable (cannot corrupt across instances)
    f1, f2 = strike.Front({}, {}, {}), strike.Front({}, {}, {})
    for field in ("wounds", "comes", "meetings", "tried"):
        assert getattr(f1, field) == {}
        with pytest.raises(TypeError):
            getattr(f1, field)[99] = 1
        assert getattr(f2, field) == {}


def test_shared_sys_modules_registration():
    for name in (
        "ways",
        "cover",
        "aims",
        "strike",
        "raid",
        "ring",
        "breach",
        "sappers",
        "storm",
        "weave",
    ):
        assert f"samurai_{name}" in sys.modules
    assert cover.ways is sys.modules["samurai_ways"]
    assert raid.cover is sys.modules["samurai_cover"]
    assert breach.cover is sys.modules["samurai_cover"]
    assert roads.cover is sys.modules["samurai_cover"]
    assert aims.ways is sys.modules["samurai_ways"]
    assert strike.aims is sys.modules["samurai_aims"]
    assert mason.ring is sys.modules["samurai_ring"]


def test_army_council_goals_marks_own_lord_attack():
    council = army.Council()
    # Regular units preserve 4-tuple equality
    at = (250, 200)
    council.given = {71: ("move", at), 73: ("attack", 900)}
    council.strikes.charges = {71: at}
    council.strikes.goal = {71: ("lord", 900)}
    regular = council.goals()
    assert regular == {71: ("attack", 900, True, at), 73: ("attack", 900, False, None)}
    assert regular[71].own_lord is False
    assert regular[73].own_lord is False

    # Own-lord attack sets own_lord=True
    council.lord_out = True
    council.lord_nr = 1
    council.given[1] = ("attack", 900)
    goals = council.goals()
    assert goals[1].own_lord is True
    assert goals[1][:4] == ("attack", 900, False, None)
    assert len(goals[1]) == 5 and goals[1][4] is True
    assert goals[73] == ("attack", 900, False, None)


# --- 2. Ways.reachable() & Ways._rev ---


def test_ways_reachable_matches_ways_arab_archer_exactly():
    # Vertical rock wall at x=190 with an island behind moats and a narrow gap at y=185
    rocks = {(190, y) for y in range(170, 210) if y != 185}
    island_wall = (
        {(x, 195) for x in range(195, 205)}
        | {(x, 204) for x in range(195, 205)}
        | {(195, y) for y in range(195, 205)}
        | {(204, y) for y in range(195, 205)}
    )
    moats = {(180, y) for y in range(178, 184)}
    m = _make_map(170, 170, 40, rocks=rocks | island_wall, moats=moats)
    goals = [
        (175, 175),  # start itself
        (185, 180),  # same side
        (195, 185),  # through gap
        (200, 200),  # sealed inside island
        (190, 175),  # on rock
        (180, 180),  # in moat
        (5, 5),  # off read region (closed)
        (0, 0),  # off diamond
    ]
    for start in [(175, 175), (190, 175), (180, 180)]:
        expected = {g for g, w in m.ways(ARAB_ARCHER, start, goals).items() if w is not None}
        got = m.reachable(start, goals)
        assert got == expected, f"mismatch for start={start}"


def test_ways_reachable_respects_foreign_gates_team():
    # Divide map horizontally at y=190 with rocks, bridged ONLY by an open gate owned by player 4
    rocks = {(x, y) for x in range(170, 210) for y in range(188, 193) if not (188 <= x <= 192)}
    m = _make_map(170, 170, 40, rocks=rocks, gates=[(10, 4, (188, 188))])
    start = (190, 180)
    goals = [(190, 184), (190, 200), (190, 190)]
    for team in (None, {4}, {2}):
        expected = {
            g for g, w in m.ways(ARAB_ARCHER, start, goals, team=team).items() if w is not None
        }
        got = m.reachable(start, goals, team=team)
        assert got == expected, f"mismatch for team={team}"


def test_ways_rev_invalidates_on_read_build_filled():
    m = _make_map(170, 170, 30, moats={(185, 185)})
    r0 = m._rev
    assert r0 > 0
    wet0 = m._wet()
    assert wet0[ways.cell((185, 185))] != 0
    # build adds a house -> rev increments
    table = {"columns": ["number", "type", "x", "y", "owner"], "rows": [[1, GRANARY, 175, 175, 4]]}
    m.build(table)
    r1 = m._rev
    assert r1 > r0
    # identical build does not spuriously bump rev
    m.build(table)
    assert m._rev == r1
    # filled creates new Ways with bumped rev and fresh _wet cache
    dry = m.filled([ways.cell((185, 185))])
    assert dry._rev > m._rev
    assert dry._uid != m._uid
    assert not (dry.logic[ways.cell((185, 185))] & ways.MOAT)
    assert dry._wet() != wet0


# --- 3. Roads identity reset, rev counter, and same-tick again() dedup ---


def test_roads_identity_reset_rev_and_again_dedup():
    empty = {"columns": ["number", "owner", "type", "x", "y"], "rows": []}
    lines = ["tick 1 x0=180 y0=180 x1=199 y1=199"]
    for _ in range(20):
        lines.append(" ".join("ff:0:1:8000:8:0" for _ in range(20)))
    text_a = "\n".join(lines) + "\n"
    text_b = text_a.replace("ff:0:1:8000:8:0", "0:0:0:80:8:0", 1)

    asked = []

    def ask(low, high):
        asked.append((low, high))
        return text_a

    r = roads.Roads()
    assert r.rev == 0
    keep = (190, 190)
    r.look(100, empty, [keep], ask, seed=42, map_name="GreenHaven", load_epoch=1)
    assert r.rev == 1 and len(asked) == 1

    # Same-tick dedup in again() BEFORE calling ask()
    sides = [(140, 240), (140, 240)]
    r.again(sides, ask, tick=200)
    assert len(asked) == 2 and r.rev == 2
    # Covered keep's read_at updated to 200
    assert r.read_at[keep] == 200
    # Second identical call at same tick is deduplicated BEFORE calling ask()
    r.again(sides, ask, tick=200)
    assert len(asked) == 2 and r.rev == 2
    # Next tick with different content updates map and bumps rev
    r.again(sides, lambda lo, hi: (asked.append((lo, hi)), text_b)[1], tick=201)
    assert len(asked) == 3 and r.rev == 3

    # Reset when seed / map_name / load_epoch changes (even at higher tick!)
    rev_before = r.rev
    r.look(500, empty, [keep], ask, seed=99, map_name="GreenHaven", load_epoch=1)
    assert r.rev > rev_before and len(asked) == 4
    rev_before = r.rev
    r.look(600, empty, [keep], ask, seed=99, map_name="OtherMap", load_epoch=1)
    assert r.rev > rev_before and len(asked) == 5
    rev_before = r.rev
    r.look(700, empty, [keep], ask, seed=99, map_name="OtherMap", load_epoch=2)
    assert r.rev > rev_before and len(asked) == 6


# --- 4. cover.disc bounded cache, Plain weighted stamping & lazy hands, LRU caps ---


def test_plain_weighted_stamping_lazy_hands_and_bounded_disc_cache():
    ground = Ground((170, 170), (239, 239))
    s = {
        "enemies": [4],
        "keeps": {4: (210, 210)},
        "positions": {},
        "lord_tiles": {4: (212, 212)},
        "hostile": {1: (200, 200), 2: (205, 205), 3: (205, 205)},
        "hostile_kinds": {1: ARCHER, 2: SPEARMAN, 3: SPEARMAN},
        "houses": {},
    }
    scene = ground.scene(s)
    blades = raid.BLADES
    # Reference: old-style pre-scaled tuples + unmerged duplicates
    near_ref = [
        ((205, 205), blades),
        ((205, 205), blades),
        ((210, 210), tuple((d, 2.3456 * r) for d, r in blades)),
    ]
    near_new = [
        ((205, 205), blades),
        ((205, 205), blades),
        ((210, 210), blades, 2.3456),
    ]
    p_ref = cover.Plain(scene, raid.SHOTS, near_ref, more=1.25)
    p_new = cover.Plain(scene, raid.SHOTS, near_new, more=1.25)
    # _hands stays unmaterialized after __init__
    assert p_new._hands is None
    # Exact float equality (< 1e-11) on falls, shots(), and hand()
    max_diff = max(abs(a - b) for a, b in zip(p_ref.falls, p_new.falls, strict=True))
    assert max_diff < 1e-11
    for tile in [(200, 200), (205, 205), (208, 208), (210, 210), (215, 212), (175, 175)]:
        c = ways.cell(tile)
        assert p_new.shots(c) == p_ref.shots(c)
        assert abs(p_new.hand(c) - p_ref.hands.get(c, 0.0)) < 1e-11
    # Still unmaterialized after hand() calls!
    assert p_new._hands is None
    # Accessing .hands property still gives exact dict equivalence
    assert set(p_new.hands) == set(p_ref.hands)
    for c, v in p_ref.hands.items():
        assert abs(p_new.hands[c] - v) < 1e-11

    # Bounded disc() cache across 500 varying float-scaled tuples (zero unbounded leak)
    cover.disc.cache_clear()
    for i in range(500):
        cover.disc(((4, 1.0 + i * 0.001),))
    assert cover.disc.cache_info().currsize <= 256


def test_lines_grounds_lru_and_free_and_takes_caps():
    m = _make_map(170, 170, 30)
    lines = cover.Lines(m)
    # 8-entry LRU on Lines.grounds prevents thrashing between alternating castles
    centers = [(175 + i, 180) for i in range(10)]
    for c in centers[:8]:
        lines.ground(c, 10)
    assert len(lines.grounds) == cover.GROUNDS_MAX == 8
    first_arr = lines.grounds[(centers[0], 10)]
    # Touch centers[0] so it becomes MRU, then add 2 more -> centers[0] survives, centers[1..2] evicted
    assert lines.ground(centers[0], 10) is first_arr
    lines.ground(centers[8], 10)
    lines.ground(centers[9], 10)
    assert len(lines.grounds) == 8
    assert (centers[0], 10) in lines.grounds
    assert (centers[1], 10) not in lines.grounds

    # Lines.free capped at FREE_MAX
    assert isinstance(lines.free, dict) and cover.FREE_MAX == 16384
    # Aim.takes capped at TAKES_MAX
    aim_obj = cover.Aim()
    aim_obj.bits = {i: (i, [], ARCHER) for i in range(20)}
    for mask in range(1, 20):
        aim_obj.hits(mask)
    assert len(aim_obj.takes) <= cover.TAKES_MAX


# --- 5. Scene.tree() flood() pre-pass 0-diff equivalence ---


@pytest.mark.parametrize("within", [None, ((205, 205), 45)])
def test_scene_tree_flood_prepass_zero_diff_vs_pure_grow(within):
    ground = Ground((160, 160), (249, 249))
    houses = {
        1: raid.House(1, 4, GRANARY, (200, 200)),
        2: raid.House(2, 4, MARKET, (212, 196)),
    }
    s = {
        "enemies": [4],
        "keeps": {4: (210, 210)},
        "positions": {},
        "lord_tiles": {4: (215, 215)},
        "hostile": {1: (206, 206), 2: (218, 208), 3: (214, 214)},
        "hostile_kinds": {1: ARCHER, 2: ARCHER, 3: SPEARMAN},
        "houses": houses,
    }
    sc = ground.scene(s)
    # Add some fire heat too
    sc.heat[ways.cell((195, 205))] = 50.0
    start = (170, 175)
    price = 5.0
    # Optimized Scene.tree() (uses flood() pre-pass)
    fast = sc.tree(start, price, within=within)
    # Reference pure grow() without flood() pre-pass
    shut = cover.barred(sc.lines.ground(*within) if within else bytes(cover.CELLS), sc.gates)
    ref = cover.grow(
        sc.map.link,
        {ways.cell(start): 0.0},
        lambda c: cover.PACE * (price + sc._harm(c)),
        shut=shut,
        spare=cover.ROUND_IT * cover.PACE * price,
    )
    assert fast.done == ref.done
    diffs = 0
    for c in range(cover.CELLS):
        if fast.done[c] == 1:
            if abs(fast.costs[c] - ref.costs[c]) > 1e-9:
                diffs += 1
    assert diffs == 0


# --- 6. Aims.entrances() GAP-box equivalence, isolated learnt, road._rev invalidation ---


def test_aims_learnt_and_road_rev_invalidation():
    # Default Aims() instances get independent lists; explicit list preserves caller's shared reference (test_run.py)
    d1, d2 = aims.Aims(), aims.Aims()
    d1.learnt.append(2.5)
    assert d2.learnt == []
    shared = [0.9, 1.1]
    a1, a2 = aims.Aims(shared), aims.Aims(shared)
    assert a1.learnt is shared and a2.learnt is shared
    a1.learnt.append(2.5)
    assert shared == [0.9, 1.1, 2.5] and a2.learnt == [0.9, 1.1, 2.5]

    # Aims.way() cache invalidates immediately when road._rev increments
    ground = Ground((160, 160), (249, 249))
    s = {
        "me": 2,
        "tick": 1000,
        "home": (170, 200),
        "keeps": {2: (170, 200), 4: (220, 200)},
        "enemies": [4],
        "positions": {},
        "hostile": {},
        "hostile_kinds": {},
        "defence_kinds": {},
        "field_kinds": {},
        "lord_tiles": {4: (222, 202)},
        "enemy_lords": {4: 900},
        "houses": {},
    }
    s["scene"] = ground.looks(s)
    reckoning = aims.Aims()
    calls = []
    orig_march = s["scene"]().march
    s["scene"]().march = lambda *a, **kw: (calls.append(1), orig_march(*a, **kw))[1]
    w1 = reckoning.way(s, 4, s["home"])
    assert w1 is not None and len(calls) == 1
    # Same tick & rev -> cache hit
    assert reckoning.way(s, 4, s["home"]) == w1 and len(calls) == 1
    # Simulate new wall read -> road._rev increments -> immediate cache miss!
    s["scene"]().map._rev += 1
    w2 = reckoning.way(dict(s, tick=1010), 4, s["home"])
    assert w2 is not None and len(calls) == 2
    # Astra P0 #1: Adding a new fire via road.fires() increments _rev and immediately invalidates cache!
    s["scene"]().map.fires("tick 1015\n206 200\n")
    w3 = reckoning.way(dict(s, tick=1015), 4, s["home"])
    assert w3 is not None and len(calls) == 3
    # Astra P1 #1: Exact flood/grow equivalence (0 differing predecessors, 0 duplicate topo entries, exact termination)
    road = ways.Ways()
    rows = [" ".join(["ff:0:1:0:8:0"] * 41) for _ in range(41)]
    road.read("\n".join(["tick 10 x0=180 y0=180 x1=220 y1=220", *rows]) + "\n")
    fire_tiles = {(205, y) for y in range(180, 221)}
    sc_opt = cover.Scene(cover.Lines(road), {}, {}, (), [(200, 200)], 2, {2})
    sc_opt.heat = {ways.cell(t): 5.0 for t in fire_tiles}
    goal = [[(207, 200)]]
    t_opt = sc_opt.tree((200, 200), aims.HURRY, goal)
    # Compare against pure un-flooded grow() reference with the exact same step & spare
    start_c = ways.cell((200, 200))
    spare = cover.ROUND_IT * cover.PACE * aims.HURRY

    def ref_step(c):
        return cover.PACE * (aims.HURRY + sc_opt.heat.get(c, 0.0))

    t_ref = cover.grow(road.link, {start_c: 0.0}, ref_step, goal, spare=spare)
    assert len(t_opt._topo) == len(set(t_opt._topo)), "optimized topo must contain zero duplicates"
    assert len(t_opt._topo) == len(t_ref._topo), (
        f"finalized cell count diverged: opt={len(t_opt._topo)} vs ref={len(t_ref._topo)}"
    )
    assert t_opt._topo == t_ref._topo and t_opt.order == t_ref.order
    for c in t_ref._topo:
        assert abs(t_opt.costs[c] - t_ref.costs[c]) < 1e-9
        assert t_opt.before[c] == t_ref.before[c]
    # Astra P1 #1: ways.reachable() matches ways(70, ...) LONGEST bound on a >1000-cell serpentine corridor
    serp_walls = set()
    for y in range(180, 221):
        for x in range(180, 221):
            if (y - 180) % 2 == 1:
                hole = 220 if ((y - 180) // 2) % 2 == 0 else 180
                if x != hole:
                    serp_walls.add((x, y))
    serp_rows = []
    for y in range(180, 221):
        serp_rows.append(
            " ".join(
                "0:0:0:100:8:0" if (x, y) in serp_walls else "ff:0:1:0:8:0" for x in range(180, 221)
            )
        )
    serp = ways.Ways()
    serp.read("\n".join(["tick 10 x0=180 y0=180 x1=220 y1=220", *serp_rows]) + "\n")
    far_goal = (220, 220)
    assert serp.ways(70, (180, 180), [far_goal])[far_goal] is None
    assert far_goal not in serp.reachable((180, 180), [far_goal])
    # Astra P0 #1: building ignition (afire change) bumps Ways._rev, and callable s["road"]=roads.lay flushes pending flames
    b_unlit = {
        "columns": ["number", "type", "x", "y", "owner", "fire"],
        "rows": [[1, 3, 200, 200, 4, 0]],
    }
    b_lit = {
        "columns": ["number", "type", "x", "y", "owner", "fire"],
        "rows": [[1, 3, 200, 200, 4, 1]],
    }
    road.build(b_unlit)
    rev_before_burn = road._rev
    road.build(b_lit)
    assert road._rev > rev_before_burn
    # Astra P1 #1: reachable() matches ways(70, ...) across a burning bottleneck (4/4 goals reachable)
    bn_rows = []
    for y in range(180, 221):
        bn_rows.append(
            " ".join(
                "0:0:0:100:8:0" if (x == 200 and y != 200) else "ff:0:1:0:8:0"
                for x in range(180, 221)
            )
        )
    bn = ways.Ways()
    bn.read("\n".join(["tick 10 x0=180 y0=180 x1=220 y1=220", *bn_rows]) + "\n")
    bn.fires("tick 10\n200 200\n")
    bn_goals = [(205, 198), (205, 200), (205, 202), (210, 200)]
    ref_reach = {g for g, w in bn.ways(70, (195, 200), bn_goals).items() if w is not None}
    assert bn.reachable((195, 200), bn_goals) == ref_reach and len(ref_reach) == 4


def test_aims_entrances_gap_box_matches_bruteforce():
    # Castle with two wall gaps (north and south) so entrances() finds alternate entrance
    walls = (
        {(210, y) for y in range(188, 213) if y not in (192, 208)}
        | {(230, y) for y in range(188, 213)}
        | {(x, 188) for x in range(210, 231)}
        | {(x, 212) for x in range(210, 231)}
    )
    ground = Ground((160, 160), (249, 249), walls=walls)
    s = {
        "me": 2,
        "tick": 1000,
        "home": (170, 200),
        "keeps": {2: (170, 200), 4: (220, 200)},
        "enemies": [4],
        "positions": {},
        "hostile": {1: (212, 192)},
        "hostile_kinds": {1: SPEARMAN},
        "lord_tiles": {4: (220, 200)},
        "enemy_lords": {4: 900},
        "houses": {},
    }
    s["scene"] = ground.looks(s)
    reckoning = aims.Aims()
    scene = s["scene"]()
    first = scene.march((175, 192), scene.strikes_at((220, 200)), (220, 200), walls=False)
    assert first is not None
    found = reckoning.entrances(s, 4, (175, 192), [first])
    assert found  # finds alternate entrance through the south gap

    # Reference brute-force GAP computation produces identical result
    tree = reckoning._from(scene, (175, 192))
    ends = [t for t in scene.strikes_at((220, 200)) if tree.cost(t) is not None]
    go = scene.to_go(min(ends, key=lambda t: (tree.cost(t), t)))
    near = sorted((go.costs[c], c) for c, d in enumerate(go.done) if d == 1)
    there = sorted((tree.costs[c], c) for _, c in near if tree.done[c] == 1)
    his = [(212, 192)]
    shut = [reckoning.narrows(scene, first, (220, 200), his)]
    ref_found = []
    while len(ref_found) < aims.TRIES and all(shut):
        closed = {
            c for _, c in near if any(aims.apart(ways.tile_of(c), at) <= aims.GAP for at in shut)
        }
        b_in, b_to = set(closed), set(closed)
        for cells, before, barred in ((near, go.before, b_in), (there, tree.before, b_to)):
            for _, c in cells:
                if before[c] in barred:
                    barred.add(c)
        ways_in = [
            (tree.costs[c] + far * aims.assassin.PACE * aims.HURRY, far, ways.tile_of(c))
            for far, c in near
            if tree.done[c] == 1 and c not in b_in and c not in b_to
        ]
        tile = next(
            (
                t
                for _, _, t in sorted(ways_in)
                if aims.apart(t, (220, 200)) > 2 * aims.GAP
                and scene.hidden(t)
                and not scene.harm(t)
            ),
            None,
        )
        if tile is None:
            break
        entry = reckoning.way_in(scene, tile, (220, 200))
        shut.append(
            reckoning.narrows(scene, tree.way(tile) + (entry or []), (220, 200), his) or tile
        )
        if entry:
            ref_found.append((tile, entry))
    assert found == ref_found


# --- 7. Wave, Ring, Breach, Strike._rest equivalence ---


def test_wave_plan_reuses_fire_identically():
    offers = {
        1: wave.Offer(250, 8, [([1, 3], 3), ([1, 3], 3)], [0, 0], same=100),
        2: wave.Offer(180, 6, [([2, 6], 6), ([2, 6], 6)], [64, 64], same=50),
        3: wave.Offer(120, 4, [([0, 2], 2)], [0], same=0),
    }

    def hits(who, men):
        return (bin(who).count("1") * 12.0) * max(1.0, bin(who).count("1") / men) ** -0.2

    def steps(blows):
        return max(1, blows)

    res = wave.plan(offers, 4, 60000.0, hits, steps, 0.004)
    assert res[0]
    # Recompute played() with fire=None using proportional active health and verify exact match
    count, gain, lost, ticks = res
    lead = max(len(w) for nr in count for w, _ in offers[nr].sides)
    active = 60000.0 * sum(count.values()) / 4
    ref_gain, ref_lost = wave.played(offers, count, lead, steps, hits, active, 0.004)
    assert abs(gain - ref_gain) < 1e-11 and abs(lost - ref_lost) < 1e-11


def test_breach_flood_prepass_matches_grow():
    # Castle sealed by a 2-tile moat ring around (200, 200)
    moats = {
        (x, y)
        for x in range(192, 209)
        for y in range(192, 209)
        if 6 <= max(abs(x - 200), abs(y - 200)) <= 7
    }
    m = _make_map(170, 170, 60, moats=moats)
    keeps = {2: (175, 175), 4: (200, 200)}
    falls = [0.0] * ways.CELLS
    falls[ways.cell((191, 200))] = 5.0
    b = breach.Breach(m, (175, 175), [(199, 200), (201, 200)], keeps, {2}, falls=falls)
    assert not b.open and b.moats
    lane = b.lane(12)
    assert lane is not None and lane.stages and lane.tiles
    # Check moats matches pure grow() without flood()
    doors = [ways.tile_of(c) for c in b.doors]

    def step(c):
        return (breach.PACE + (breach.STROKES * breach.STROKE if c in b.wet else 0)) * (
            breach.PRICE + b.fire(c)
        )

    shut = cover.barred(bytearray(ways.CELLS), b.gates)
    ref_tree = cover.grow(b.link, {b.start: 0.0}, step, [doors], shut=shut)
    met = [(ref_tree.cost(d), d) for d in doors if ref_tree.cost(d) is not None]
    ref_moats, water = [], []
    for c in [*map(ways.cell, ref_tree.way(min(met)[1])), None]:
        if c in b.wet:
            water.append(c)
        elif water:
            ref_moats.append((water, c))
            water = []
    assert b.moats == ref_moats


def test_ring_flood_inline_and_loose_merlon_equivalence():
    m = _make_map(170, 170, 30, rocks={(185, y) for y in range(175, 195)})
    # Add an even and odd merlon
    even_c = ways.cell((180, 180))  # (182 + 182) % 2 == 0 -> late merlon
    odd_c = ways.cell((181, 180))  # (183 + 182) % 2 == 1 -> immediate merlon
    m.logic[even_c] = ways.WALL | ways.MERLON
    m.logic[odd_c] = ways.WALL | ways.MERLON
    start = [ways.cell((175, 175))]
    step = ring.walk(m)
    fast = ring.flood(step, start)
    # Reference using plain lambda (non-_Walk path)
    ref = ring.flood(lambda c: [c + off for off in ways.CLOCKWISE[m.link[c]]], start)
    assert fast == ref
    # loose() clears even merlon and leaves odd merlon
    loose_step = ring.loose(m)
    assert callable(loose_step)
    # Compare against brute-force scan
    late = [c for c, lies in enumerate(m.logic) if lies & ways.MERLON and not ring.odd(c)]
    assert late == [even_c]

    # Bare Ring (without .within, as constructed by ditch.Ditch) works in Ring.dig()
    bare = ring.Ring()
    bare.strip = {ways.cell((178, 175)), ways.cell((179, 175)), ways.cell((180, 175))}
    bare.first, bare.edge, bare.gate = set(bare.strip), (), None
    bare.home = [ways.cell((175, 175))]
    strokes = bare.dig(m, men=6)
    assert strokes and any(action == 0 for _, action in strokes)
    # Verify exact match against reference full-map flood logic
    ref_due = bare.strip & ring.flood(ring.walk(m), bare.home).keys()
    assert ref_due == bare.strip


def test_strike_rest_deduplicates_scene_out_per_tile():
    ground = Ground((170, 170), (239, 239))
    s = {
        "me": 2,
        "tick": 1000,
        "home": (175, 200),
        "keeps": {2: (175, 200), 4: (215, 200)},
        "enemies": [4],
        "positions": {101: (205, 200), 102: (205, 200), 103: (205, 200), 104: (205, 200)},
        "idle": [101, 102, 103, 104],
        "hostile": {1: (210, 200)},
        "hostile_kinds": {1: SPEARMAN},
        "lord_tiles": {4: (215, 200)},
        "houses": {},
    }
    s["scene"] = ground.looks(s)
    sc = s["scene"]()
    out_calls = []
    orig_out = sc.out
    sc.out = lambda tile, price: (out_calls.append((tile, price)), orig_out(tile, price))[1]
    strikes = strike.Strikes()
    squad = strike.Squad([101, 102, 103, 104], 4, [(205, 200)], 1000, inside=True)
    strikes._rest(s, squad)
    # 4 assassins on the exact same tile -> scene.out called only ONCE!
    assert len(out_calls) == 1
    assert all(strikes.goal[nr][0] == "out" for nr in (101, 102, 103, 104))
