"""What each of her fighters is at, kept for every one of them at every look: what for and against whom, his goal, what comes after it, the
way he is to take there and what he is reckoned to lose on it - and the ways she looked at and did not take.

army.Council.decide makes the whole plan of a look and tells the game only what is new in it. Here all of it is kept (Book.look). What
has changed for somebody goes into the file beside the record of the match (ai/record/record.py, "intent" and "ways"). Together with the
track of the eye (ai/record/track.py) it tells of everybody what he was to do, by which way, which way he went and what came of it
(ai/record/fates.py).

Nobody stands about without a reason, not even to wait: whoever is in no part of the plan is in `idle`, and her starter says so.

Nothing here decides anything."""

import math
import typing

# what a goal can be: a tile, somebody, a house, or whatever there is of an enemy
TO, TARGET, BUILDING, AGAINST = "to", "target", "building", "against"
# the fields of an order that say where it leads (army.AIM)
PLACE = {"at": TO, "to": TO, "target": TARGET, "building": BUILDING}
BEST = 3  # source: own choice SAI 31.12.2026 - so many of the houses she looked at for one man go into the book, the best ones


class Intent(typing.NamedTuple):
    """`goal` and each of `then`, what he goes at after that: (TO, tile), (TARGET, unit), (BUILDING, number) or (AGAINST, place)."""

    mode: str
    reason: str
    place: int
    goal: tuple
    then: tuple = ()


class Change(typing.NamedTuple):
    """These have something else to do now, all of them the same. `way`: the turns of the way that was chosen for them, or its stations;
    () when the game leads them by itself. `costs`: the health it is reckoned to take off one of them, `ticks`: how long he walks; None
    where nobody has reckoned it tile by tile."""

    units: list
    intent: Intent
    way: tuple
    costs: float | None
    ticks: float | None


class Way(typing.NamedTuple):
    """A way she looked at: where it leads (as Intent.goal), its tiles, how many of hers fall on it by her reckoning, in how many ticks it is
    done, how likely it does what it is for, and `counts`: the number by which she held it against the others, the highest is the best.
    None: she has not reckoned that."""

    goal: tuple
    tiles: typing.Sequence
    falls: float | None = None
    ticks: float | None = None
    chance: float | None = None
    counts: float | None = None


class Weighed(typing.NamedTuple):
    """The ways she looked at for these men of hers against a place. `best`: the number of the best of them, None when none was good
    enough. Whether they went it is in their next Intent."""

    units: list
    place: int
    ways: list
    best: int | None


def turns(tiles):
    """Of a way tile by tile only those on which it begins, turns and ends: every tile between two of them follows. Tiles that do not touch
    each other are kept, too, so stations come out as they are."""
    tiles = [tuple(tile) for tile in tiles]
    kept, last = [], None
    for one, other in zip(tiles, tiles[1:], strict=False):
        step = other[0] - one[0], other[1] - one[1]
        if step == (0, 0):
            continue  # there he stands as long as he climbs (cover.Scene.paced)
        if step != last or max(map(abs, step)) > 1:
            kept.append(one)
        last = step
    return tuple(kept + tiles[-1:])


def between(corners):
    """Every tile of a way of which turns() has kept these: straight on from one to the next. Two that lie on no straight line are stations
    and stay as they are."""
    tiles = [tuple(tile) for tile in corners[:1]]
    for other in corners[1:]:
        one = tiles[-1]
        by = [there - here for here, there in zip(one, other, strict=True)]
        far = max(map(abs, by))
        if all(abs(step) in (0, far) for step in by):
            tiles += [
                tuple(at + step * n // far for at, step in zip(one, by, strict=True))
                for n in range(1, far)
            ]
        tiles.append(tuple(other))
    return tiles


class Book:
    """`now` {unit: Intent}; `changes` [Change] and `weighed` [Weighed] of the last look; `idle`: who of hers had nothing to do then.
    `pace` {kind: the ticks it takes for a tile}; `unseen`: the kind whom only those see who are near to him."""

    def __init__(self, pace, unseen):
        self.pace, self.unseen = pace, unseen
        self.now, self.ways = {}, {}
        self.told()

    def told(self):
        """What the last look brought has been written down."""
        self.changes, self.weighed, self.idle = [], [], []

    def look(self, council, s, plan, men):
        """`plan` [(units, order)]: all of it, whoever is told anything or not; `men`: every fighter of hers. Without the list of the
        buildings, or when a part of her army went wrong at this look, whoever is not named goes on with what he was told last."""
        orders = {nr: order for units, order in plan for nr in units}
        means, now, ways, found = Means(council, s), {}, {}, {}
        goes_on = s.get("houses") is None or council.trouble
        for nr in dict.fromkeys([*men, *orders]):
            told = means.of(nr, orders.get(nr))
            if told is None:
                if goes_on and nr in self.now:
                    now[nr], ways[nr] = self.now[nr], self.ways[nr]
                continue
            now[nr], way = told
            known = self.ways.get(nr) if self.now.get(nr) == now[nr] else None
            if known is not None and (known is way or list(known) == list(way)):
                ways[nr] = known
                continue
            ways[nr] = way
            same = now[nr], tuple(map(tuple, way)), s["kinds"].get(nr)
            found.setdefault(same, []).append(nr)
        self.now, self.ways = now, ways
        self.idle = [nr for nr in men if nr not in now]
        self.changes = [
            Change(units, intent, turns(way), *self._reckoned(s, way, kind))
            for (intent, way, kind), units in found.items()
        ]
        self.weighed = [*council.strikes.weighed, *council.raids.weighed, *council.weighed]
        return []

    def _reckoned(self, s, way, kind):
        """(The health this way takes off one man of this kind, the ticks he walks it), None for both when it is not known tile by tile."""
        seen, pace = s.get("scene"), self.pace.get(kind)
        pairs = zip(way, way[1:], strict=False)
        steps = [max(abs(a - b) for a, b in zip(*two, strict=True)) for two in pairs]
        if seen is None or not pace or not steps or max(steps) > 1:
            return None, None
        scene = seen()
        danger = scene if kind == self.unseen else scene.seen_by_all()
        return pace * math.fsum(map(danger.harm, way[1:])), pace * len(steps)


class Means:
    """What the parts of her council keep of everybody who is out, at one look."""

    def __init__(self, council, s):
        self.council, self.s = council, s
        strikes, raids = council.strikes, council.raids
        self.squads = {nr: squad for squad in strikes.squads for nr in squad.units}
        self.camps = {nr: camp for camp in strikes.camps for nr in camp.units}
        self.marches = {nr: squad for squad in raids.marches for nr in squad.units}

    def of(self, nr, order):
        """(Intent, the tiles or stations of his way) of this fighter; None when nobody has anything for him to do."""
        council, s = self.council, self.s
        if order is None:
            if (
                nr in council.diggers
            ):  # he is at it: only who has nothing to dig is named in the plan
                tile = tuple(s.get("goes", {}).get(nr, s["positions"][nr]))
                return Intent("dig", "digs_moat", s["me"], (TO, tile)), ()
            return None
        field = next(name for name in PLACE if name in order)
        aim, because = order[field], order["because"]
        goal, then, way = (PLACE[field], tuple(aim) if PLACE[field] == TO else aim), (), ()
        if nr in self.squads:
            goal, then, way = self._strike(nr, self.squads[nr], goal)
        elif nr in self.camps:
            then = self._aim(self.camps[nr].aim)
        elif nr in self.marches:
            squad = self.marches[nr]
            goal, then, way = (TO, squad.gather), ((AGAINST, squad.enemy),), squad.route
        elif nr in council.raids.goals:
            goal, then = (BUILDING, council.raids.goals[nr]), ((TO, tuple(s["home"])),)
            way = council.raids.path.get(nr, ())
        elif nr in council.host.out and goal[0] == TO:
            then = ((AGAINST, council.host.band.enemy),)
        elif nr in council.led:
            way = council.led[nr][1]
        return Intent(order["mode"], because["reason"], because["place"], goal, then), way

    def _strike(self, nr, squad, goal):
        """The same for an assassin on a strike: the goal her council has for him, not the next station on the way to it."""
        strikes = self.council.strikes
        what, aim = strikes.goal.get(nr, (None, None))
        if what is None:  # on the way to his castle
            return (
                (TO, tuple(squad.gather)),
                self._aim(squad.aim) or ((AGAINST, squad.enemy),),
                squad.walk,
            )
        tiles = strikes.tiles[nr]
        if what == "out":
            storm = squad.storm and ((TARGET, squad.storm.lord),)
            return (TO, tuple(aim)), storm or ((AGAINST, squad.enemy),), tiles
        at = {"lord": TARGET, "foe": TARGET, "house": BUILDING}[what], aim
        then = () if what == "lord" else ((TO, tuple(squad.meeting or squad.gather)),)
        if goal[0] == BUILDING and goal != at:  # a house that lies on his way, or until it is time
            return goal, (at, *then), tiles
        if nr in strikes.entry:  # first to where he waits for the others
            return (
                (TO, tuple(strikes.path[nr][-1])),
                (at, *then),
                strikes.there[nr] or strikes.path[nr],
            )
        return at, then, tiles

    def _aim(self, aim):
        if aim is None:
            return ()
        lord = (self.s.get("enemy_lords") or {}).get(aim.enemy) if aim.what == "lord" else None
        return ((TARGET, lord),) if lord else ((AGAINST, aim.enemy),)
