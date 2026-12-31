"""Regression checks for the offline command-to-movement comparison."""

from types import SimpleNamespace

import pytest
from test_brain_cover import land, scene
from test_fates import load

replay = load("replay_walk")
ASSASSIN, THROWER = 73, 76  # source: shc-lexicon units.json
START, BEND, GOAL = (188, 206), (192, 210), (212, 206)  # source: synthetic meadow
NUMBER, LORD, ENEMY = 1, 2, 3  # source: synthetic order IDs
ARCHER, SWORDSMAN = 70, 75  # source: shc-lexicon units.json
POST, IN_REACH = (200, 202), (200, 206)  # source: synthetic meadow, stationary defenders
ONE_HIT = 1500  # source: shc-lexicon units.json, arrow damage against an assassin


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


def test_arrow_damage_requires_sight_and_names_the_shooter(monkeypatch):
    now = scene(land())
    combat = replay.combat_model
    defenders = {NUMBER: combat.Defender(ARCHER, POST, replay.FULL)}
    route = [START, GOAL]

    def run():
        model = combat.ApproachCombat(now, defenders, "arrows", arrow_phase=0.95)
        return replay.replay(now, route, men=1, health=ONE_HIT, combat=model, limit=2000)

    open_field = run()
    assert open_field["dead"] == 1
    assert open_field["units"][0]["fatal_source"] == NUMBER
    assert open_field["units"][0]["damage_by"] == {"projectile": {NUMBER: ONE_HIT}}
    monkeypatch.setattr(now.lines, "open", lambda *_: False)
    covered = run()
    assert covered["arrived"] == 1 and covered["dead"] == 0


def test_melee_reaches_one_unit_and_defenders_take_damage():
    now = scene(land())
    combat = replay.combat_model
    defenders = {NUMBER: combat.Defender(SWORDSMAN, IN_REACH, replay.FULL)}
    model = combat.ApproachCombat(now, defenders, "melee", arrow_phase=0)
    direct = replay.replay(now, [START, GOAL], men=1, health=ONE_HIT, combat=model, limit=2000)
    assert direct["dead"] == 1
    assert direct["units"][0]["cause"] == "melee"
    assert direct["units"][0]["fatal_source"] == NUMBER
    assert direct["defender_damage"][NUMBER] > 0

    model = combat.ApproachCombat(now, defenders, "melee", arrow_phase=0)
    assert model.damage({NUMBER: SimpleNamespace(tile=START)}) == {}
    assert model.guards[NUMBER].health == replay.FULL


def test_fallen_defender_stops_striking():
    now = scene(land())
    combat = replay.combat_model
    defenders = {NUMBER: combat.Defender(SWORDSMAN, IN_REACH, 1)}
    model = combat.ApproachCombat(now, defenders, "melee", arrow_phase=0)
    passing = {NUMBER: SimpleNamespace(tile=IN_REACH)}
    assert model.damage(passing)[NUMBER][0][:2] == ("melee", NUMBER)
    assert model.guards[NUMBER].health == 0
    assert model.damage(passing) == {}


def test_spotting_range_uses_the_games_diagonal_distance():
    spots = replay.combat_model.ApproachCombat._spots
    near, diagonal = (220, 202), (220, 222)  # source: 20 tiles straight or diagonally from POST
    assert spots(POST, near)
    assert not spots(POST, diagonal)
