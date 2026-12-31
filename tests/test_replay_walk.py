"""Regression checks for the offline command-to-movement comparison."""

from types import SimpleNamespace

import pytest
from test_brain_cover import land, scene
from test_fates import load

replay = load("replay_walk")
ASSASSIN, THROWER = 73, 76  # source: shc-lexicon units.json
START, BEND, GOAL = (188, 206), (192, 210), (212, 206)  # source: synthetic meadow
NUMBER, LORD, ENEMY = 1, 2, 3  # source: synthetic order IDs


def test_replay_follows_orders_and_fire_can_kill_everyone_on_a_tile():
    now = scene(land(), [(200, 200)], kind=THROWER)  # source: synthetic meadow
    timing = replay.FireTiming(flight=0, lifetime=64)  # source: controlled regression fixture
    options = dict(men=3, health=500, look=8, timing=timing, limit=2000)
    direct = replay.replay(now, [START, GOAL], **options)
    detour = replay.replay(now, replay.plan(now, START, GOAL, (200, 200), 3), **options)
    assert direct["dead"] == 3 and direct["unfinished"] == 0
    assert len({unit["died"] for unit in direct["units"].values()}) == 1
    assert all(unit["cause"] == "ground_fire" for unit in direct["units"].values())
    assert len(direct["units"][0]["walk"]) > 2
    assert detour["arrived"] == 3 and detour["dead"] == 0 and not detour["throws"]
    assert detour["units"][0]["walk"][-1][1] == GOAL
    assert all(now.area_fire(tile) == 0 for _, tile in detour["units"][0]["walk"])


@pytest.mark.parametrize("fire", [False, True])
def test_nearby_waypoint_is_skipped_only_if_the_shortcut_keeps_the_same_fire_exposure(fire):
    now = scene(land())
    direct = now.way(ASSASSIN, START, GOAL).tiles
    via = [*now.way(ASSASSIN, START, BEND).tiles, *now.way(ASSASSIN, BEND, GOAL).tiles]
    hot = next(tile for tile in direct[1:-1] if tile not in via)
    if fire:
        now.area_heat[replay.ways.cell(hot)] = replay.THROW_DAMAGE
    policy = replay.strike.Strikes()
    policy._send(NUMBER, ("lord", LORD), [BEND, GOAL], via)
    view = {"positions": {NUMBER: START}, "scene": lambda: now, "lord_tiles": {ENEMY: GOAL}}
    order = policy._step(view, NUMBER, SimpleNamespace(enemy=ENEMY, storm=None))
    assert order[:2] == (("move", BEND) if fire else ("attack", LORD))


def test_attack_waits_for_a_walk_to_a_safer_approach_tile():
    now = scene(land())
    attack = now.led(START, GOAL)
    step = now.way(ASSASSIN, START, BEND)
    hot = next(tile for tile in attack.tiles[1:-1] if tile not in step.tiles)
    now.area_heat[replay.ways.cell(hot)] = replay.THROW_DAMAGE
    policy = replay.strike.Strikes()
    policy._send(NUMBER, ("lord", LORD), [BEND], step.tiles)
    view = {"positions": {NUMBER: START}, "scene": lambda: now, "lord_tiles": {ENEMY: GOAL}}
    squad = SimpleNamespace(enemy=ENEMY, storm=None)
    assert policy._step(view, NUMBER, squad)[:2] == ("move", BEND)
    view["positions"][NUMBER] = BEND
    assert policy._step(view, NUMBER, squad)[:2] == ("attack", LORD)
