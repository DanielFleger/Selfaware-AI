"""SamurAI's sappers: slaves who fill in a lane of an enemy's moat, so that her assassins go in right behind them.

Where no way leads to a lord, not over his walls either, it is mostly water that shuts him in (breach.py), and against water her
assassins can do nothing, but slaves can. So there is one storm more to choose from (aims.py): the slaves first, the men behind
them. What that takes is reckoned before anybody sets off (opening), on the map as it lies there, whoever's castle it is. It
counts as everything else she could do counts: what the slaves cost and the time it takes, and the storm on the map as it will be
when the lane is there (through).

  set off   with the assassins, but on their own way: to the last tile before the water that nobody hits (Sappers)
  wait      there, until the assassins stand out of sight before his castle (strike.py)
  go in     all of them at once, to the bank. Before that the lane is looked for once more, with those who are there and at his castle
            as it stands by then
  fill      with the game's own order, one for each moat where two lie one behind the other
  done      as soon as assassins get in over what is land by then. Meanwhile the ground there is read anew at every look
            (Sappers.ground, run.py). The storm goes in at once: he digs such a lane again, slowly, but not while an enemy is
            near his lord (READ, belege/2026-12-26_burgring/notizen_bauregeln_des_spiels.md, section 3). Those of the slaves
            who are left go at his houses: they stand in his castle, and his shooters have others to shoot at (raid.py)

Nothing here talks to the game. READ in the game's code and reckoned: no lane has been filled in a match yet."""

import copy
import importlib.util
import math
import os
import sys
import typing


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    key = "samurai_" + name
    module = sys.modules.get(key)
    if module is not None:
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(key, None)
        raise
    return module


breach = _beside("breach")
march = _beside("march")
raid = _beside("raid")
cover, ways = breach.cover, breach.ways
PACE = raid.SLAVE_PACE

# So many times the fewest who come through when his arrows hit as expected have to come to the water: with arrows that hit by
# chance those fewest came through in 72 to 94 of 100 runs, twice as many in 98 to 100. source: belege/2026-12-27_klettern/
# ergebnisse/k28_verluste.txt - five ways to the two shut castles of the saved games. Whoever falls on the way there comes on top
TIMES = 2
WAIT = 800  # source: ai/brain/strike.py WAIT - so long do those who are there wait for the others
SPACE = 8  # source: own choice WEG 27.12.2026 - so many tiles around the lane are read anew while they fill it


class Opening(typing.NamedTuple):
    """What it takes to open a castle."""

    slaves: int  # so many she sends
    lane: breach.Lane  # what they do at the water
    road: list  # the tiles from where they set off to the bank of the first moat
    lost: float  # how many of them fall, on the way and at the water
    ticks: float  # from when they set off until the lane is through


def fear(s, scene, enemy, start):
    """What slaves have to fear on the way from this tile to his castle, by the time they are there (raid.Fear)."""
    there = s["tick"] + PACE * march.apart(start, s["keeps"][enemy])
    return raid.Fear(scene, s.get("foes", ()), (), s["tick"], there, raid.camps_of(s))


def castle(s, scene, enemy, start, falls):
    """His castle as slaves find it who come from this tile (breach.Breach)."""
    goals = scene.strikes_at(s["lord_tiles"][enemy])
    team = {s["me"], *s.get("allies", ())}
    return breach.Breach(scene.map, start, goals, s["keeps"], team, falls)


def road(danger, start, bank):
    """The tiles from here to the bank on which a squad loses least, None when no way leads there."""
    tree = danger.plain.tree(start, raid.PRICE, PACE, [[bank]])
    return None if tree.cost(bank) is None else tree.way(bank)


def opening(s, scene, enemy, start):
    """What it takes to open his castle from this tile (Opening); None when slaves cannot do it."""
    danger = fear(s, scene, enemy, start)
    his = castle(s, scene, enemy, start, danger.falls)
    least = next((men for men in raid.SIZES if his.lane(men)), None)
    lane = least and his.lane(TIMES * least)
    tiles = lane and road(danger, start, lane.stages[0].bank)
    if not tiles:
        return None
    # on the way his shooters hit so many, however many they are, and of each hundred some fall whom nobody saw coming
    walk = (len(tiles) - 1) * PACE
    hit, each = danger.plain.lost(tiles, PACE)[-1], raid.ALONE * walk / 1000
    slaves = math.ceil((TIMES * least + hit) / (1 - each))
    return Opening(slaves, lane, tiles, hit + slaves * each + lane.lost, walk + lane.ticks)


def through(scene, lane):
    """The scene with the lane there, for the ways (cover.Scene march, led, as_led): who shoots where stays as it is."""
    after = copy.copy(scene)
    after.map = scene.map.filled([ways.cell(tile) for tile in lane.tiles])
    return after


class Sappers(march.March):
    """Her slaves who open a castle, from when they set off until the lane is through (`done`: "open") or it is not to be had
    ("shut")."""

    def __init__(self, s, enemy, units, plan):
        """They set off for this Opening."""
        danger = fear(s, s["scene"](), enemy, plan.road[0])
        # where nobody shoots at them they wait at the water
        fired_at = danger.plain.lost(plan.road, PACE)[-1]
        place = danger.meet((plan.road, None)) if fired_at else len(plan.road) - 1
        tiles = plan.road[: place + 1]
        stations = danger.stations(tiles, len(tiles)) or tiles[-1:]
        super().__init__(units, stations, s["tick"], place)
        self.enemy, self.plan = enemy, plan
        self.looked, self.ahead = s["tick"], raid.AHEAD  # as for raid.Raids
        self.meets = None  # the tick since when assassins stand ready to go in behind them
        self.castle, self.lane = (
            None,
            plan.lane,
        )  # the breach.Breach and what they do there, once they go in
        self.begun, self.until = None, math.inf  # when they went in, and when it has been in vain
        self.stage = 0  # which of the orders of the lane they have
        self.done = None

    @property
    def waits(self):
        """Whether they stand before his castle and wait for the assassins."""
        return self.there is not None and self.begun is None

    @property
    def ground(self):
        """((the least, the most x), the same for y) of what is read anew at every look while they fill, None while they do not."""
        if self.begun is None or self.done:
            return None
        tiles = [*self.lane.tiles, *(stage.bank for stage in self.lane.stages)]
        return tuple((min(at) - SPACE, max(at) + SPACE) for at in zip(*tiles, strict=True))

    def lead(self, s, ready):
        """[(units, verb, where, reason)]: what each of them does now. `ready`: the assassins who go in behind them are there."""
        tick, positions = s["tick"], s["positions"]
        self.units = [nr for nr in self.units if nr in s["army"]["raiders"]]
        gap = max(0, tick - self.looked)
        self.looked, self.ahead = (
            tick,
            min(raid.AHEAD_AT_MOST, max(raid.AHEAD, math.ceil(gap / PACE) + 1)),
        )
        if not self.units:
            self.done = "shut"
            return []
        if self.begun is None:
            here = self.gathered(positions, tick, self.units, raid.THERE, WAIT, PACE)
            if here and ready:
                self._go_in(s)
        elif not self.done:
            self._look(s)
        if self.done:
            return []
        if self.begun is None:
            stations = self.stations(positions, self.units, self.ahead)
            return [(sorted(men), "move", tile, "strike_sappers") for tile, men in stations.items()]
        told, order = {}, self.lane.stages[self.stage].order
        for nr in self.units:
            at = self.at.get(nr, 0)
            while at < len(self.route) and march.apart(positions[nr], self.route[at]) <= self.ahead:
                at += 1
            self.at[nr] = at
            fills = at == len(self.route)
            what = (
                ("fill", order, "strike_fills")
                if fills
                else ("move", self.route[at], "strike_sappers")
            )
            told.setdefault(what, []).append(nr)
        return [(sorted(men), *what) for what, men in told.items()]

    def _go_in(self, s):
        """To the bank, all of them. Since they set off he has built on, and some of them may have fallen: so the lane is looked
        for once more."""
        scene, positions, tick = s["scene"](), s["positions"], s["tick"]
        start = tuple(positions[raid.middle_of(self.units, positions)])
        danger = fear(s, scene, self.enemy, start)
        self.castle = castle(s, scene, self.enemy, start, danger.falls)
        if self.castle.open:
            self.done = "open"
            return
        lane = self.castle.lane(len(self.units))
        tiles = lane and road(danger, start, lane.stages[0].bank)
        if not tiles:
            self.done = "shut"
            return
        self.lane, self.begun, self.at = lane, tick, {}
        self.until = tick + 2 * ((len(tiles) - 1) * PACE + lane.ticks) + WAIT
        self.route = danger.stations(tiles, cover.STAGE) or tiles[-1:]

    def _look(self, s):
        """How far they are, on the map as it lies there now."""
        ground, stages = self.castle.reached(s["scene"]().map), self.lane.stages
        if self.castle.through(ground):
            self.done = "open"
        elif s["tick"] > self.until:
            self.done = "shut"
        while self.stage + 1 < len(stages) and ground[ways.cell(stages[self.stage + 1].bank)] == 2:
            self.stage += 1
