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

  more    how many shooters she has is a reckoning, too (Missed, wants). At every look she reckons what so many more of them would
          have brought. When what she has missed for want of them has come to their price, she raises them: before that nobody
          knows whether there is work for them, and later it only costs more. The guard at her keep (army.py) is not touched

What this does not know: whether his fighters come out at them before they stand near; how much less a shooter on a height is hit.
Not seen in the game."""

import collections
import functools
import importlib.util
import math
import os
import sys
import typing


def _beside(name):
    """A module that lies beside this file, loaded once and shared via sys.modules."""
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
        if sys.modules.get(key) is module:
            del sys.modules[key]
        raise
    return module


def _facts():
    """Load ai/facts.py once as singleton 'samurai_facts'."""
    module = sys.modules.get("samurai_facts") or sys.modules.get("ai.facts")
    if module is not None:
        sys.modules.setdefault("samurai_facts", module)
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "facts.py")
    spec = importlib.util.spec_from_file_location("samurai_facts", os.path.abspath(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["samurai_facts"] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get("samurai_facts") is module:
            del sys.modules["samurai_facts"]
        raise
    return module


_FACTS = _facts()
strike = _beside("strike")
watch = _beside("watch")
aims, battle, march = strike.aims, strike.battle, strike.march
assassin, raid, volley = aims.assassin, strike.raid, battle.volley
FIGHT, ASSASSIN = assassin.FIGHT, assassin.ASSASSIN
ARCHER = _FACTS.ARAB_ARCHER  # source: ai/facts.py - whom she raises for this

MARGIN = 10  # source: ai/brain/army.py SALLY_MARGIN - so many tiles inside their reach they stand
ARRIVED = 8  # source: ai/brain/army.py ARRIVED - so near to a tile counts as there
CLASH = 24  # source: ai/brain/army.py CLASH - his fighters go for whoever is so near by themselves
SIDES = 16  # source: own choice SAI 29.12.2026 - around him she looks at so many tiles to stand on
GROWS = 8  # source: own choice SAI 29.12.2026 - from one number of more shooters to the next it goes by this part of it: how fine she looks, not whom she wants


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


class There(typing.NamedTuple):
    """What there is at a tile: the gold those who `falls` have cost him, what it `saves` her assassins, the `health` of his who take
    part, how many tiles of the `way` there and back are under fire, times how many shoot; how many `hit` that tile, and
    the kinds of his other `shooters`."""

    falls: float
    saves: float
    health: float
    way: float
    hit: int
    shooters: frozenset


@functools.lru_cache(maxsize=4096)
def _outcome(mine, theirs, far):
    """What Escort._fight says, for {(kind, how many)} on both sides: around him and from one look to the next the same fights come
    up again and again, and there are not many of them in a match."""
    mine, theirs = dict(mine), dict(theirs)
    if not battle.wins(
        mine, {kind: math.ceil(strike.SURE * n) for kind, n in theirs.items()}, FIGHT, far
    ):
        return None
    left, _ = battle.fight(mine, theirs, FIGHT, far)
    return sum((n - left.get(kind, 0)) * aims.SOLDIER[kind] for kind, n in mine.items())


class Plan:
    """At whom they go: `foe`, where he stood then (`at`), the tile they shoot from, who goes, what it saves her assassins."""

    def __init__(self, enemy, foe, at, tile, units, saves, ticks, until, hit=0, his=()):
        self.enemy, self.foe, self.at, self.tile, self.units = enemy, foe, at, tile, units
        self.his = set(his)  # everybody of his who takes part
        self.hit = hit  # how many others of his reached that tile when they set off
        self.saves, self.ticks, self.until = saves, ticks, until
        self.begun = False  # whether they shoot already


class Missed:
    """What she has missed since tick `since` for want of more shooters: one entry for each time somebody was worth it, however often
    she looked at him: (his soldiers, {how many more of hers: the gold they would have brought beyond those she has})."""

    def __init__(self):
        self.since, self.times = None, []

    def note(self, tick, his, brings):
        """One look: these soldiers of his were there, and so many more of hers would have brought that."""
        self.since = tick if self.since is None else self.since
        if not brings:
            return
        his, brings = set(his), dict(brings)
        for other in [one for one in self.times if one[0] & his]:
            self.times.remove(other)
            his |= other[0]
            brings = {
                n: max(brings.get(n, 0.0), other[1].get(n, 0.0)) for n in {*brings, *other[1]}
            }
        self.times.append((his, brings))

    def worth(self):
        """(how many more, the gold that was missed for want of them), those for whom most is left beyond their price; None while
        nobody has come to it."""
        sizes = {n for _, brings in self.times for n in brings}
        # who has more of them than it takes has missed what fewer would have brought, too
        gold = {
            n: sum(
                max((g for k, g in brings.items() if k <= n), default=0.0)
                for _, brings in self.times
            )
            for n in sizes
        }
        paid = [n for n in sizes if gold[n] >= n * aims.SOLDIER[ARCHER]]
        best = max(paid, key=lambda n: (gold[n] - n * aims.SOLDIER[ARCHER], -n), default=None)
        return None if best is None else (best, gold[best])


class Escort:
    def __init__(self):
        self.missed = Missed()
        self.size = None  # (enemy, how many shooters she wants to have, the gold a tick each piece of gold for them brings)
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
        if self.avoided:
            self.avoided = {foe: until for foe, until in self.avoided.items() if until > tick}
        men = [nr for nr in men if nr in s["positions"] and s["kinds"].get(nr) in FIGHT["shots"]]
        # those who are at his castle, or on their way there for his houses: {enemy: how many}
        enemies = collections.Counter()
        for q in squads:
            if q.storm is None and (q.inside or (q.aim and q.aim.what == "houses")):
                enemies[q.enemy] += len(q.units)
        if self.plan and not self._goes_on(s, enemies, prey, men, holds):
            self.plan, self.next = None, tick
        has = sum(kind == ARCHER for kind in s["kinds"].values())
        if self.size and (has >= self.size[1] or self.size[0] not in s["enemies"]):
            # they are there, or whom they were for is gone: from now on it is counted anew
            self.size, self.missed = None, Missed()
        if self.plan is None and enemies and tick >= self.next:
            self.next = tick + strike.WAVES
            found, more = [], []
            for enemy in sorted(enemies):
                plans, brings = self._plans(s, enemy, prey(enemy), men, holds, enemies[enemy])
                found += plans
                more += [(his, gold, enemy) for his, gold in brings]
            gold, self.plan = max(found, key=lambda one: (one[0], one[1].tile), default=(0, None))
            self._miss(tick, has, gold, more)
        plan = self.plan
        if plan is None:
            return []
        there = [nr for nr in plan.units if apart(s["positions"][nr], plan.tile) <= ARRIVED]
        plan.begun = plan.begun or len(there) >= march.TOGETHER * len(plan.units)
        way = max(apart(s["positions"][nr], plan.tile) for nr in plan.units)
        self.covers[plan.enemy] = (
            (0 if plan.begun else way * self._pace(s, plan.units)) + plan.ticks,
            plan.saves,
        )
        if plan.begun:
            return [(plan.units, "attack", plan.foe, "covers_strike", plan.enemy)]
        return [(plan.units, "move", plan.tile, "covers_strike", plan.enemy)]

    def _miss(self, tick, has, gold, more):
        """Counts what so many more shooters would have brought at this look beyond the `gold` of those she has, and says how many
        she wants to have when that has come to their price. She can be at one place at a time: for each number the best counts."""
        best, whom, against = {}, set(), None
        for his, brings, enemy in more:
            for number, one in brings.items():
                if one - gold > best.get(number, 0.0):
                    if one - gold > max(best.values(), default=0.0):
                        whom, against = his, enemy
                    best[number] = one - gold
        if self.size:
            return  # they are on their way: what is missed until then they are the answer to already
        self.missed.note(tick, whom, best)
        worth = self.missed.worth()
        if worth and against is not None:
            number, brought = worth
            rate = (
                brought
                / (number * aims.SOLDIER[ARCHER])
                / max(strike.WAVES, tick - self.missed.since)
            )
            self.size = against, has + number, rate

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
        return _outcome(frozenset(mine.items()), Escort._kinds(s, his), round(far))

    @staticmethod
    def _under_fire(mine, shooters):
        """What one shooter of these kinds takes from hers in a tick, in gold: the worst of them, from half as far as he reaches."""
        worst = 0.0
        for own in mine:
            worth = aims.SOLDIER[own] / FIGHT["health"][own]
            for kind in shooters:
                hits = volley.rate(kind, FIGHT["reach"][kind] / 2) * FIGHT["shots"][kind].get(
                    own, 0
                )
                worst = max(worst, hits * worth)
        return worst

    @staticmethod
    def _kinds(s, his):
        return frozenset(collections.Counter(s["hostile_kinds"][nr] for nr in his).items())

    @staticmethod
    def _harm(s, his, prey, houses):
        """What these shooters of his take from her assassins, in gold, while they tear down the houses near them."""
        kinds, sees, harm = s["hostile_kinds"], battle.HIDDEN[ASSASSIN], 0.0
        for nr in his:
            kind = kinds[nr]
            if kind not in FIGHT["shots"]:
                continue
            limit = min(sees, FIGHT["reach"][kind])
            taken = [
                volley.rate(kind, apart(prey[nr], house.corner))
                * assassin.blows_for(house)
                * assassin.ROUND
                for house in houses
                if apart(prey[nr], house.corner) <= limit
            ]
            harm += max(taken, default=0.0) * assassin.GOLD
        return harm

    def _plans(self, s, enemy, prey, men, holds, waiting):
        """At this enemy, for each of his shooters who stands near a house of his: [(the gold it brings, its Plan)] for the men she has,
        and [(his soldiers there, {how many more of hers: the gold that would bring})]."""
        if self.avoided:
            self.avoided = {foe: until for foe, until in self.avoided.items() if until > s["tick"]}
        houses = [
            house
            for house in (s.get("houses") or {}).values()
            if house.owner == enemy and house.kind != raid.CAMP and not house.burns
        ]
        kinds, ground = s["hostile_kinds"], s.get("ground")
        reach = (
            min(FIGHT["reach"][kind] for kind in [ARCHER, *(s["kinds"][nr] for nr in men)]) - MARGIN
        )
        if ground is None or reach <= 0:
            return [], []
        around, stood = {}, []
        for foe, at in sorted(prey.items()):
            if kinds.get(foe) not in FIGHT["shots"] or self.avoided.get(foe, 0) > s["tick"]:
                continue
            if any(apart(at, other) <= ARRIVED for other in stood) or not self._harm(
                s, [foe], prey, houses
            ):
                continue  # who stands beside one she has looked at falls with him
            stood.append(at)
            turns = [2 * math.pi * n / SIDES for n in range(SIDES)]
            around[foe] = [
                (round(at[0] + reach * math.cos(turn)), round(at[1] + reach * math.sin(turn)))
                for turn in turns
            ]
        # one question for all of them: each looks for ways over the whole map
        stand = iter(
            ground([tile for tiles in around.values() for tile in tiles]) if around else ()
        )
        found, more = [], []
        for foe in around:
            spots = []
            for tile in {next(stand) for _ in range(SIDES)} - {None}:
                if math.dist(tile, prey[foe]) > reach + MARGIN:
                    continue
                his = self._his(s, prey, foe, tile)
                spots.append(
                    (len(his), watch.exposed(tile, tile, self._others(s, his))[2], tile, his)
                )
                best = self._worth(s, enemy, foe, prey, houses, tile, his, men, holds, waiting)
                if best:
                    found.append(best)
            # what more of them would bring she reckons from one tile only, where they have to do with the fewest: from every tile
            # a look at a big castle took far too long (belege/2026-12-29_mehr-schuetzen)
            if spots and (not men or holds(men)):
                *_, tile, his = min(spots, key=lambda one: one[:3])
                brings = self._lacks(s, foe, prey, houses, tile, his, men, waiting)
                if brings:
                    more.append((his, brings))
        return found, more

    def _worth(self, s, enemy, foe, prey, houses, tile, his, men, holds, waiting):
        """(gold, Plan) for as many of these men as bring most there, None when nobody brings anything."""
        positions, tick, best = s["positions"], s["tick"], None
        near = sorted(men, key=lambda nr: (math.dist(positions[nr], tile), nr))
        far = math.dist(tile, prey[foe])
        start = positions[raid.middle_of(men, positions)] if men else s["home"]
        there = self._there(s, his, prey, houses, start, tile)
        # without a fight: the fire on their way alone takes all there is to win, or not even all of them win
        kinds = {s["kinds"][nr] for nr in near}
        fire = min(
            (FIGHT["pace"][kind] * self._under_fire({kind: 1}, there.shooters) for kind in kinds),
            default=0,
        )
        if (
            not near
            or there.falls + there.saves <= there.way * fire
            or self._fight(s, near, his, far) is None
        ):
            return None
        # whoever wins wins with one more, too: the fewest who do
        low, high = 0, len(near)
        while high - low > 1:
            middle = (low + high) // 2
            low, high = (
                (middle, high) if self._fight(s, near[:middle], his, far) is None else (low, middle)
            )
        for number in range(high, len(near) + 1):
            units = sorted(near[:number])
            lost = self._fight(s, units, his, far)
            if lost is None or not holds(units):
                continue
            walk = max(apart(positions[nr], tile) for nr in units) * self._pace(s, units)
            mine = collections.Counter(s["kinds"][nr] for nr in units)
            gold, ticks = self._gold(s, there, mine, lost, walk, far, waiting)
            if gold > (best[0] if best else 0):
                until = tick + int(1.5 * (walk + ticks)) + strike.RESTS
                best = (
                    gold,
                    Plan(
                        enemy,
                        foe,
                        prey[foe],
                        tile,
                        units,
                        there.saves,
                        ticks,
                        until,
                        there.hit,
                        his,
                    ),
                )
        return best

    def _there(self, s, his, prey, houses, start, tile):
        """What there is to win at these soldiers of his from this tile, and what is shot at who goes there."""
        kinds, others = s["hostile_kinds"], self._others(s, his)
        tiles, _, most = watch.exposed(start, tile, others)
        return There(
            falls=sum(aims.SOLDIER.get(kinds[nr], 0) for nr in his),
            saves=self._harm(s, his, prey, houses),
            health=sum(FIGHT["health"][kinds[nr]] for nr in his if kinds[nr] in FIGHT["health"]),
            way=2 * tiles * most,
            hit=watch.exposed(tile, tile, others)[2],
            shooters=frozenset(
                kinds[nr]
                for nr in s["hostile"]
                if nr not in his and kinds.get(nr) in FIGHT["shots"]
            ),
        )

    def _gold(self, s, there, mine, lost, walk, far, waiting):
        """(the gold it brings, in how many ticks his are down) when these {kind: how many} go there."""
        hits = sum(n * volley.rate(kind, far) for kind, n in mine.items())
        ticks = there.health / hits if hits else math.inf
        price = sum(n * aims.SOLDIER[kind] for kind, n in mine.items())
        # there and back again, and while they stand there
        fire = there.way * max(FIGHT["pace"][kind] for kind in mine) + there.hit * ticks
        gold = there.falls - lost - price * (2 * walk + ticks) / aims.back(s)
        gold -= fire * self._under_fire(mine, there.shooters)
        gold += max(0.0, there.saves - aims.rent(waiting, walk + ticks, within=aims.back(s)))
        return gold, ticks

    def _lacks(self, s, foe, prey, houses, tile, his, men, waiting):
        """{how many more archers from her keep beside all of these men: the gold that would bring}, as far as it is any."""
        mine = collections.Counter(s["kinds"][nr] for nr in men)
        there = self._there(s, his, prey, houses, s["home"], tile)
        far, pace = math.dist(tile, prey[foe]), FIGHT["pace"][ARCHER]
        walk = max(apart(at, tile) for at in [s["home"], *(s["positions"][nr] for nr in men)])
        walk *= max(FIGHT["pace"][kind] for kind in [ARCHER, *mine])
        # what is left at most when so many go, without a fight: their way alone costs that
        each = aims.SOLDIER[ARCHER] * 2 * walk / aims.back(s)
        most = there.falls + there.saves
        most -= there.way * pace * self._under_fire({ARCHER: 1}, there.shooters)
        most -= sum(n * aims.SOLDIER[kind] for kind, n in mine.items()) * 2 * walk / aims.back(s)
        last = min(battle.MOST, int(most / each)) if each else battle.MOST
        if most <= 0 or last <= 0:
            return {}
        sure = collections.Counter(s["hostile_kinds"][nr] for nr in his)
        sure = {kind: math.ceil(strike.SURE * n) for kind, n in sure.items()}
        number, brings = max(1, battle.needed(sure, ARCHER, FIGHT, mine, last, far)), {}
        while number <= last and most - number * each > max(brings.values(), default=0.0):
            with_them = mine + collections.Counter({ARCHER: number})
            lost = _outcome(frozenset(with_them.items()), self._kinds(s, his), round(far))
            if lost is not None:
                gold, _ = self._gold(s, there, with_them, lost, walk, far, waiting)
                if gold > 0:
                    brings[number] = gold
            number += max(1, number // GROWS)
        return brings
