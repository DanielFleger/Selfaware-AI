"""Offline Saladin reconstruction using the strike test's map and picture conventions."""

from array import array
from collections import Counter

import pytest
from open_ground import Ground, cover, ways
from test_brain_strike import ASSASSIN, HIS, HOME, KEEP, LORD_AT, ME, picture, strike

SALADIN, ARAB_ARCHER = 5, 70
COVERED, EXPOSED = (245, 200), (245, 190)
MEN = list(range(1, 11))


def castle(count):
    # The lord and the approach from home lie south of this wall. All archers are north.
    walls = [(x, 196) for x in range(216, 274)]
    ground = Ground((150, 160), (279, 240), walls=walls)
    ground._read()
    foes = {500 + i: (ARAB_ARCHER, (242 + i % 10 * 2, 193 - i // 10 * 2)) for i in range(count)}
    return ground.lines, picture(MEN, foes, houses=(), rulers={HIS: SALADIN})


def observe(lines, state):
    return cover.Scene(
        lines, state["hostile"], state["hostile_kinds"], [LORD_AT], [HOME, KEEP], place=ME
    )


def decide(scene, state):
    """Force a fresh plan, even when the observer's terrain and views are warm."""
    s = dict(state, scene=lambda: scene)
    tree = scene.tree(HOME, 1, [[LORD_AT]])
    route = tree.way(LORD_AT)
    reachable = scene.map.reachable(HOME, [KEEP, LORD_AT, EXPOSED])
    walk = scene.map.way(ASSASSIN, HOME, LORD_AT)
    strikes = strike.Strikes()
    plan = strikes.plan(s)
    offers = tuple(strikes.aims.offered)
    orders = strikes.decide(s)
    return tree, route, reachable, walk, offers, plan, orders


def snapshot(lines, state):
    # Freeze all data before the next observation updates the same Aim and its lazy masks.
    scene = observe(lines, state)
    tree, route, reachable, walk, offers, plan, orders = decide(scene, state)
    # First-pass results of the Python brain at e11f917a.
    assert len(lines.views) == len(state["hostile"])
    assert scene.harm(COVERED) == 0
    assert scene.harm(EXPOSED) == 3.0 * len(scene.shooters)
    assert tree.cost(LORD_AT) == 15872.0
    assert scene.costs(route, 0) == 14400.0
    assert reachable == {KEEP, LORD_AT, EXPOSED}
    assert plan.now and (plan.now.enemy, plan.now.what, plan.now.men) == (HIS, "lord", 10)
    assert plan.now.lost == 3.235968
    assert orders == [(MEN, "move", (229, 219), "strike_gathers", HIS)]
    rays = []
    for _, shooter, _ in scene.shooters:
        for tile in (COVERED, EXPOSED, LORD_AT):
            goal = ways.cell(tile)
            direct = lines._line(
                shooter, lines.feet[shooter] + cover.EYE, goal, lines.feet[goal] + cover.BREAST
            )
            rays.append((direct, lines.open(shooter, goal), lines.free[shooter, goal]))
    masks = array("Q", scene.who)
    cells = [c for c, done in enumerate(tree.done) if done == 1]
    return {
        "views": {view: cells.tobytes() for view, cells in lines.views.items()},
        "rays": rays,
        "level": bytes(scene.level),
        "masks": masks.tobytes(),
        "hits": array("d", map(scene.hits, masks)).tobytes(),
        "harm": array("d", map(scene._harm, range(cover.CELLS))).tobytes(),
        "done": bytes(tree.done),
        "costs": array("d", (tree.costs[c] for c in cells)).tobytes(),
        "parents": [tree.before[c] for c in cells],
        "order": None if tree.order is None else list(tree.order),
        "topology": list(tree._topo),
        "route": (route, scene.costs(route, 0), reachable, walk.tiles, walk.when),
        "decision": (offers, plan, orders),
    }


@pytest.mark.parametrize("count", [9, 12, 20, 24, 30, 40])
def test_saladin_first_and_repeated_observations(count, monkeypatch):
    native = cover._native
    available = native.enabled()
    with monkeypatch.context() as mp:
        mp.delenv("SAMURAI_REQUIRE_NATIVE", raising=False)
        mp.setenv("SAMURAI_DISABLE_NATIVE", "1")
        lines, state = castle(count)
        assert not native.enabled()
        expected = snapshot(lines, state)
        for _ in range(2):
            assert snapshot(lines, state) == expected
    if available:
        # A loaded DLL alone does not prove that the bridge accepted the actual inputs.
        calls = Counter()

        def checked(fn):
            def run(*args, **kwargs):
                result = fn(*args, **kwargs)
                assert result is not None and result is not False, fn.__name__
                calls[fn.__name__] += 1
                return result

            return run

        kernels = (
            "cover_see",
            "lines_sweep",
            "aim_add_tenths",
            "cover_scene_tree",
            "ways_reachable",
        )
        for name in kernels:
            monkeypatch.setattr(native, name, checked(getattr(native, name)))
        lines, state = castle(count)
        for _ in range(3):
            assert snapshot(lines, state) == expected
            assert calls["lines_sweep"] == count
        assert all(calls[name] for name in kernels)
