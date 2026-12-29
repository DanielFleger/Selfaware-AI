"""Her shooters who go along when her assassins go at the houses of an enemy: they shoot those of his shooters down who would hit the
assassins at their work, before these go in.

On 29.12.2026 her assassins tore houses down while his archers stood beside them and shot. An assassin has to walk up to an archer
under his fire, an archer of hers does not. Nothing here has a number of men of its own: how many go, at whom, and whether anybody
goes at all is one reckoning, in gold (Escort._worth):

  brings  what those who fall have cost him, and what they would have taken from her assassins at the houses near them
  costs   those of hers who fall (battle.py), what everybody else of his who reaches them takes from them on their way and while
          they stand there (_under_fire), and the time of all of them, as for her assassins (aims.rent). What it saves her
          assassins counts only as far as it is more than the time these wait for it: so more go than it takes when that is
          sooner over

  where   on the tile around him, of those somebody can walk to, where all that comes to most. His shooters on walls, towers and
          his keep are fire they stand in, not somebody they go at: hers do not get the better of them there
  when    they set off with the assassins, wait for each other on that tile and begin together. The assassins wait for them out of
          sight as long as that brings more than to go in at once (strike.py, _covered)
  home    when nobody is left who is worth it, when the assassins storm his lord or are gone, when somebody comes at her keep, or
          when her keep would not hold without them: then they get their guard order again (army.py, decide)

What this does not know: whether his fighters come out at them before they stand near; how much less a shooter on a height is hit.
Not seen in the game."""

import collections
import importlib.util
import math
import os


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


strike = _beside("strike")
watch = _beside("watch")
aims, battle, march = strike.aims, strike.battle, strike.march
assassin, raid, volley = aims.assassin, strike.raid, battle.volley
FIGHT, ASSASSIN = assassin.FIGHT, assassin.ASSASSIN

MARGIN = 10  # source: ai/brain/army.py SALLY_MARGIN - so many tiles inside their reach they stand
ARRIVED = 8  # source: ai/brain/army.py ARRIVED - so near to a tile counts as there
CLASH = 24  # source: ai/brain/army.py CLASH - his fighters go for whoever is so near by themselves
SIDES = 16  # source: own choice SAI 29.12.2026 - around him she looks at so many tiles to stand on


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


class Plan:
    """At whom they go: `foe`, where he stood then (`at`), the tile they shoot from, who goes, what it saves her assassins."""

    def __init__(self, enemy, foe, at, tile, units, saves, ticks, until, hit=0, his=()):
        self.enemy, self.foe, self.at, self.tile, self.units = enemy, foe, at, tile, units
        self.his = set(his)  # everybody of his who takes part
        self.hit = hit  # how many others of his reached that tile when they set off
        self.saves, self.ticks, self.until = saves, ticks, until
        self.begun = False  # whether they shoot already


class Escort:
    def __init__(self):
        self.plan = None
        self.next = 0  # the tick from which she looks for somebody again
        self.avoided = {}  # his unit -> until when nobody goes at him: they did not get at him in time
        self.covers = {}  # enemy -> (in how many ticks his shooters are gone, the gold that saves): strike.py, _covered

    @property
    def shoots_at(self):
        """His soldiers whom they see to."""
        return self.plan.his if self.plan else set()

    @property
    def out(self):
        return set(self.plan.units) if self.plan else set()

    def decide(self, s, squads, prey, men, holds):
        """[(units, verb, aim, reason, enemy)]. `squads`: those of her strikes who are out; `prey`: enemy -> {unit: tile} of his
        soldiers on the ground (Strikes._prey); `men`: her shooters who are at nothing else; `holds`: whether her keep holds
        without these men."""
        tick, self.covers = s["tick"], {}
        men = [nr for nr in men if nr in s["positions"] and s["kinds"].get(nr) in FIGHT["shots"]]
        # those who are at his castle, or on their way there for his houses: {enemy: how many}
        enemies = collections.Counter()
        for q in squads:
            if q.storm is None and (q.inside or (q.aim and q.aim.what == "houses")):
                enemies[q.enemy] += len(q.units)
        if self.plan and not self._goes_on(s, enemies, prey, men, holds):
            self.plan, self.next = None, tick
        if self.plan is None and enemies and men and tick >= self.next:
            self.next = tick + strike.WAVES
            found = [
                plan
                for enemy in sorted(enemies)
                for plan in self._plans(s, enemy, prey(enemy), men, holds, enemies[enemy])
            ]
            self.plan = max(found, key=lambda one: (one[0], one[1].tile), default=(0, None))[1]
        plan = self.plan
        if plan is None:
            return []
        there = [nr for nr in plan.units if apart(s["positions"][nr], plan.tile) <= ARRIVED]
        plan.begun = plan.begun or len(there) >= march.TOGETHER * len(plan.units)
        way = max(apart(s["positions"][nr], plan.tile) for nr in plan.units)
        self.covers[plan.enemy] = (0 if plan.begun else way * self._pace(s, plan.units)) + plan.ticks, plan.saves
        if plan.begun:
            return [(plan.units, "attack", plan.foe, "covers_strike", plan.enemy)]
        return [(plan.units, "move", plan.tile, "covers_strike", plan.enemy)]

    @staticmethod
    def _pace(s, units):
        return max(FIGHT["pace"][s["kinds"][nr]] for nr in units)

    def _goes_on(self, s, enemies, prey, men, holds):
        """Whether they stay at whom they are at."""
        plan = self.plan
        plan.units = [nr for nr in plan.units if nr in men]
        if not plan.units or plan.enemy not in enemies or not holds(plan.units):
            return False
        at = prey(plan.enemy).get(plan.foe)
        if s["tick"] >= plan.until:
            self.avoided[plan.foe] = s["tick"] + strike.AVOIDED
        if at is None or apart(at, plan.at) > MARGIN or s["tick"] >= plan.until:
            return False
        his = self._his(s, prey(plan.enemy), plan.foe, plan.tile)
        others = self._others(s, his)
        return (
            watch.exposed(plan.tile, plan.tile, others)[2] <= plan.hit
            and self._fight(s, plan.units, his, math.dist(plan.tile, at)) is not None
        )

    @staticmethod
    def _his(s, prey, foe, tile):
        """His soldiers on the ground who take part: the one they go at, whoever shoots as far as to their tile, and his fighters who
        stand near to him or to it."""
        kinds, at, found = s["hostile_kinds"], prey[foe], {foe}
        for nr, spot in prey.items():
            reach = FIGHT["reach"].get(kinds[nr])
            if reach is None:
                reach = CLASH if kinds[nr] in FIGHT["health"] else -1
                near = min(apart(spot, tile), apart(spot, at))
            else:
                near = apart(spot, tile)
            if near <= reach:
                found.add(nr)
        return found

    @staticmethod
    def _others(s, his):
        """[(tile, reach)] of all the shooters hostile to her but these."""
        kinds, reach = s["hostile_kinds"], FIGHT["reach"]
        return [
            (spot, reach[kinds[nr]])
            for nr, spot in s["hostile"].items()
            if nr not in his and kinds.get(nr) in reach
        ]

    @staticmethod
    def _fight(s, units, his, far):
        """The gold of those of hers who fall while all of these soldiers of his do, None when they would not win against so many
        times as many, too (strike.SURE): what the reckoning takes for sure is luck when there are only a few."""
        mine = collections.Counter(s["kinds"][nr] for nr in units)
        theirs = collections.Counter(s["hostile_kinds"][nr] for nr in his)
        more = {kind: math.ceil(strike.SURE * n) for kind, n in theirs.items()}
        if not battle.wins(mine, more, FIGHT, far):
            return None
        left, _ = battle.fight(mine, theirs, FIGHT, far)
        return sum((n - left.get(kind, 0)) * aims.SOLDIER[kind] for kind, n in mine.items())

    @staticmethod
    def _under_fire(s, units, his):
        """What one shooter of his who is not among these takes from them in a tick, in gold: the worst of those he has, from half as
        far as he reaches."""
        kinds, worst = s["hostile_kinds"], 0.0
        shooters = {kinds[nr] for nr in s["hostile"] if nr not in his and kinds.get(nr) in FIGHT["shots"]}
        for own in {s["kinds"][nr] for nr in units}:
            worth = aims.SOLDIER[own] / FIGHT["health"][own]
            for kind in shooters:
                hits = volley.rate(kind, FIGHT["reach"][kind] / 2) * FIGHT["shots"][kind].get(own, 0)
                worst = max(worst, hits * worth)
        return worst

    @staticmethod
    def _harm(s, his, prey, houses):
        """What these shooters of his take from her assassins, in gold, while they tear down the houses near them."""
        kinds, sees, harm = s["hostile_kinds"], battle.HIDDEN[ASSASSIN], 0.0
        for nr in his:
            if kinds[nr] not in FIGHT["shots"]:
                continue
            taken = [
                volley.rate(kinds[nr], apart(prey[nr], house.corner))
                * assassin.blows_for(house)
                * assassin.ROUND
                for house in houses
                if apart(prey[nr], house.corner) <= sees
            ]
            harm += max(taken, default=0.0) * assassin.GOLD
        return harm

    def _plans(self, s, enemy, prey, men, holds, waiting):
        """[(the gold it brings, its Plan)] at this enemy: for each of his shooters who stands near a house of his."""
        houses = [
            house
            for house in (s.get("houses") or {}).values()
            if house.owner == enemy and house.kind != raid.CAMP and not house.burns
        ]
        kinds, ground = s["hostile_kinds"], s.get("ground")
        reach = min(FIGHT["reach"][s["kinds"][nr]] for nr in men) - MARGIN
        if ground is None or reach <= 0:
            return []
        around, stood = {}, []
        for foe, at in sorted(prey.items()):
            if kinds.get(foe) not in FIGHT["shots"] or self.avoided.get(foe, 0) > s["tick"]:
                continue
            if any(apart(at, other) <= ARRIVED for other in stood) or not self._harm(s, [foe], prey, houses):
                continue  # who stands beside one she has looked at falls with him
            stood.append(at)
            turns = [2 * math.pi * n / SIDES for n in range(SIDES)]
            around[foe] = [
                (round(at[0] + reach * math.cos(turn)), round(at[1] + reach * math.sin(turn)))
                for turn in turns
            ]
        # one question for all of them: each looks for ways over the whole map
        stand = iter(ground([tile for tiles in around.values() for tile in tiles]) if around else ())
        found = []
        for foe in around:
            for tile in {next(stand) for _ in range(SIDES)} - {None}:
                if math.dist(tile, prey[foe]) > reach + MARGIN:
                    continue
                his = self._his(s, prey, foe, tile)
                best = self._worth(s, enemy, foe, prey, houses, tile, his, men, holds, waiting)
                if best:
                    found.append(best)
        return found

    def _worth(self, s, enemy, foe, prey, houses, tile, his, men, holds, waiting):
        """(gold, Plan) for as many of these men as bring most there, None when nobody brings anything."""
        positions, tick, best = s["positions"], s["tick"], None
        near = sorted(men, key=lambda nr: (math.dist(positions[nr], tile), nr))
        far, kinds = math.dist(tile, prey[foe]), s["hostile_kinds"]
        saves = self._harm(s, his, prey, houses)
        falls = sum(aims.SOLDIER.get(kinds[nr], 0) for nr in his)
        start = positions[raid.middle_of(men, positions)]
        others = self._others(s, his)
        tiles, _, most = watch.exposed(start, tile, others)
        hit = watch.exposed(tile, tile, others)[2]
        health = sum(FIGHT["health"][kinds[nr]] for nr in his if kinds[nr] in FIGHT["health"])
        for number in range(1, len(near) + 1):
            units = sorted(near[:number])
            lost = self._fight(s, units, his, far)
            if lost is None or not holds(units):
                continue
            hits = sum(volley.rate(s["kinds"][nr], far) for nr in units)
            walk = max(apart(positions[nr], tile) for nr in units) * self._pace(s, units)
            ticks = health / hits if hits else math.inf
            time = 2 * walk + ticks
            price = sum(aims.SOLDIER[s["kinds"][nr]] for nr in units)
            # there and back again, and while they stand there
            fire = 2 * tiles * most * self._pace(s, units) + hit * ticks
            gold = falls - lost - price * time / aims.back(s) - fire * self._under_fire(s, units, his)
            gold += max(0.0, saves - aims.rent(waiting, walk + ticks, within=aims.back(s)))
            if gold > (best[0] if best else 0):
                until = tick + int(1.5 * (walk + ticks)) + strike.RESTS
                best = gold, Plan(enemy, foe, prey[foe], tile, units, saves, ticks, until, hit, his)
        return best
