"""The track of a match, put together again: where everybody was at every tick, what he was sent at, which way the game had planned
for him, and whose arrow, blow or flame took his health.

The eye in the game writes it (ai/eye/eye.lua, which lists its lines): only what changes, tick by tick. Her starter lays it beside the
record as lines of the kind "track" (Tail). It holds what no player sees and is for looking back on a match, never for her play.

    track = Track(record.tracks(path, record.read(path)))
    track.at(tick)                    everybody and everything as it was then
    track.lives                       {(place in the game's list, mark): Life} of everybody who ever was there
"""

import bisect
import os
import typing

STEPS = (
    (0, -1),
    (1, -1),
    (1, 0),
    (1, 1),
    (0, 1),
    (-1, 1),
    (-1, 0),
    (-1, -1),
)  # source: ai/brain/ways.py STEPS
SIZE = 400  # source: ai/brain/ways.py SIZE - the game's map is a diamond in so many rows
BURNING = {
    49,
    65,
    66,
}  # source: UnitType.hpp UT_BURNINGMAN and the two burning animals - whom a flame has killed becomes one


class Hit(typing.NamedTuple):
    """A loss of health: the tick, how much, what is left, who struck him last - his Life, None for nobody -, whose man that is, how many
    struck at him then, and what the flames have to do with it: 1 his tile burned, 2 one killed him."""

    tick: int
    loss: int
    left: int
    striker: object
    place: int
    by: int
    fire: int


class Shot(typing.NamedTuple):
    """Something that flew: from when to when (None: still in the air), whose it was, its kind, who shot, from where and to where."""

    tick: int
    down: int
    owner: int
    kind: int
    shooter: object
    start: tuple
    target: tuple


class Life:
    """Somebody on the map: `kinds` [(tick, kind, owner)], `walk` [(tick, tile)] with every tile he came to, `health` [(tick, health)],
    `hits` [Hit], `goals` [(tick, tile)], `plans` the ways the game had planned for him as it keeps them (ways() gives their tiles), `sent` [(tick, why,
    tile)] where the eye sent him by itself, `states` [(tick, state)], `orders` [(tick, order, unit, mark, house, victim)]; `born` and `gone` are
    ticks."""

    LISTS = "kinds walk health hits goals plans sent states orders".split()

    def __init__(self, number, uid, tick):
        self.number, self.uid, self.born, self.gone = number, uid, tick, None
        for name in self.LISTS:
            setattr(self, name, [])

    @property
    def kind(self):
        """What he was: the last kind he had alive."""
        return next(
            (kind for _, kind, _ in reversed(self.kinds) if kind not in BURNING), self.kinds[-1][1]
        )

    @property
    def owner(self):
        return self.kinds[-1][2]

    @property
    def fell(self):
        """The tick at which he had no health left; None for whoever did not fall."""
        return next((tick for tick, left in self.health if left <= 0), None)

    def _at(self, name, tick):
        rows = getattr(self, name)
        n = bisect.bisect_right(rows, tick, key=lambda row: row[0])
        return rows[n - 1] if n else None

    def tile(self, tick):
        """Where he was at the end of this tick."""
        return (self._at("walk", tick) or (0, None))[1]

    def left(self, tick):
        return (self._at("health", tick) or (0, None))[1]

    def goal(self, tick):
        """The tile he walked to then, or stood on when he had come there."""
        return (self._at("goals", tick) or (0, self.tile(tick)))[1]

    def order(self, tick):
        """(order, unit, mark, house, victim) he had then; None before his first."""
        return (self._at("orders", tick) or (0,))[1:] or None

    def there(self, tick):
        return self.born <= tick and (self.gone is None or tick < self.gone)

    def ways(self):
        """[(tick, tiles)]: the ways the game planned for him, tile by tile, from where he stood to where he was sent."""
        return [
            (tick, planned(self.tile(tick), self.goal(tick), steps, plan))
            for tick, steps, plan in self.plans
        ]


class House:
    """A building: `health` [(tick, health)], `burns` [(tick, 0 or 1)], from `born` to `gone`."""

    LISTS = ("health", "burns")

    def __init__(self, number, uid, owner, kind, tile, tick):
        self.number, self.uid, self.owner, self.kind, self.tile = number, uid, owner, kind, tile
        self.born, self.gone, self.health, self.burns = tick, None, [], []

    there, _at, left = Life.there, Life._at, Life.left

    def on_fire(self, tick):
        return bool((self._at("burns", tick) or (0, 0))[1])


class World(typing.NamedTuple):
    """The match at one tick: `units` {place in the list: (mark, owner, kind, tile, health, goal)}, `houses` {place: (mark, owner, kind,
    tile, health, burns)}, `fires` {tile}, `flying` how many projectiles, `coffers` {place: {name: number}}."""

    units: dict
    houses: dict
    fires: set
    flying: int
    coffers: dict


def rows():
    """For each row of the map its first x and the number of its first tile."""
    found, number = [], 0
    for y in range(SIZE):
        first = SIZE // 2 - 1 - y if y < SIZE // 2 else y - SIZE // 2
        found.append((first, number))
        number += SIZE - 2 * first
    return found


ROWS = rows()


def tile_of(number):
    """(x, y) of a tile by its number in the game's map."""
    y = bisect.bisect_right(ROWS, number, key=lambda row: row[1]) - 1
    first, begins = ROWS[y]
    return first + number - begins, y


def planned(here, goal, steps, plan):
    """The tiles of a way as the game keeps it: two directions to a byte, the low half first. It begins on the tile he stood on when he was
    sent; he may have come to the next one in the same tick. So the way is laid to its goal - when it leads there at all: one over a ladder ends
    at its foot."""
    data = bytes.fromhex(plan)
    turns = [
        STEPS[(byte >> 4 if n % 2 else byte) & 7] for n in range(steps) for byte in (data[n // 2],)
    ]
    ends = here[0] + sum(dx for dx, _ in turns), here[1] + sum(dy for _, dy in turns)
    off = goal[0] - ends[0], goal[1] - ends[1]
    x, y = (here[0] + off[0], here[1] + off[1]) if max(map(abs, off)) <= 1 else here
    tiles = [(x, y)]
    for dx, dy in turns:
        x, y = x + dx, y + dy
        tiles.append((x, y))
    return tiles


class Track:
    """Reads the lines one after the other. `texts`: pieces of the track in their order."""

    def __init__(self, texts=()):
        self.tick = self.began = self.match = None
        self.lives, self.here = {}, {}  # everybody ever; place in the list -> who is there now
        self.houses, self.stand = [], {}
        self.shots, self.flying = [], {}
        self.fires = {}  # tile -> [[tick it began, tick it ended or None]]
        self.coffers, self.names = [], []  # [(tick, place, {name: number})]
        self.land = {}  # number of a tile -> [(tick, steps, what, high)]
        self.fresh = None  # who and what has been named since the last beginning, until its first tick is over
        for text in texts:
            self.read(text)

    def read(self, text):
        for line in text.splitlines():
            word, _, rest = line.partition(" ")
            getattr(self, "_" + word)(rest)

    # ---- the lines

    def _begin(self, rest):
        match, tick, *self.names = rest.split()
        match, tick = int(match), int(tick)
        if self.match not in (None, match):
            raise ValueError("a track holds one match: %d after %d" % (match, self.match))
        if self.tick is not None and tick <= self.tick:
            self._back(tick)  # the match was loaded, or the same piece of it comes once more
        self.match, self.tick = match, tick
        self.began = tick if self.began is None else min(self.began, tick)
        self.fresh = tick, set(), set()
        for number in list(self.flying):
            self._q(number)
        for spans in self.fires.values():
            if spans[-1][1] is None:
                spans[-1][1] = tick

    def _back(self, tick):
        """The match goes on from this tick: what was after it has not happened."""
        for key, life in list(self.lives.items()):
            if life.born >= tick:
                del self.lives[key]
                continue
            for name in Life.LISTS:
                setattr(life, name, [row for row in getattr(life, name) if row[0] < tick])
            if life.gone is not None and life.gone >= tick:
                life.gone = None
        self.here = {life.number: life for life in self.lives.values() if life.gone is None}
        self.houses = [house for house in self.houses if house.born < tick]
        for house in self.houses:
            house.health = [row for row in house.health if row[0] < tick]
            house.burns = [row for row in house.burns if row[0] < tick]
            if house.gone is not None and house.gone >= tick:
                house.gone = None
        self.stand = {house.number: house for house in self.houses if house.gone is None}
        self.shots = [shot for shot in self.shots if shot.tick < tick]
        self.flying = {}
        self.fires = {
            tile: [[a, b if b is None or b < tick else None] for a, b in spans if a < tick]
            for tile, spans in self.fires.items()
        }
        self.fires = {tile: spans for tile, spans in self.fires.items() if spans}
        self.coffers = [row for row in self.coffers if row[0] < tick]
        self.land = {n: [row for row in rows_ if row[0] < tick] for n, rows_ in self.land.items()}

    def _t(self, rest):
        tick = int(rest)
        if self.fresh and tick > self.fresh[0]:
            self._settle()
        self.tick = tick

    def _settle(self):
        """Whoever was there before the beginning and is not named at it has gone in between. The buildings are named in turns, so
        what has gone of them is seen only when another one stands there or the match ends."""
        tick, people, _ = self.fresh
        for number, life in list(self.here.items()):
            if number not in people:
                life.gone = tick
                del self.here[number]
        self.fresh = None

    def _n(self, rest):
        number, uid, owner, kind, x, y, health = map(int, rest.split())
        life = self.here.get(number)
        if life is not None and life.uid != uid:
            life.gone, life = self.tick, None
        if life is None:
            life = self.lives.get((number, uid))
            if life is None:
                life = self.lives[number, uid] = Life(number, uid, self.tick)
            life.gone, self.here[number] = None, life
        if not life.kinds or life.kinds[-1][1:] != (kind, owner):
            life.kinds.append((self.tick, kind, owner))
        self._comes(life, (x, y))
        if not life.health or life.health[-1][1] != health:
            life.health.append((self.tick, health))
        if self.fresh:
            self.fresh[1].add(number)

    def _comes(self, life, tile):
        if not life.walk or life.walk[-1][1] != tile:
            life.walk.append((self.tick, tile))

    def _x(self, rest):
        self.here.pop(int(rest)).gone = self.tick

    def _s(self, rest):
        for word in rest.split():
            number, way = divmod(int(word), 8)
            life = self.here[number]
            x, y = life.walk[-1][1]
            self._comes(life, (x + STEPS[way][0], y + STEPS[way][1]))

    def _j(self, rest):
        number, x, y = map(int, rest.split())
        self._comes(self.here[number], (x, y))

    def _g(self, rest):
        number, x, y = map(int, rest.split())
        self.here[number].goals.append((self.tick, (x, y)))

    def _r(self, rest):
        number, _at, steps, plan = rest.split()
        self.here[int(number)].plans.append((self.tick, int(steps), plan))

    def _w(self, rest):
        number, why, x, y = rest.split()
        life = self.here.get(int(number))
        if life is not None:
            life.sent.append((self.tick, why, (int(x), int(y))))

    def _a(self, rest):
        number, state = map(int, rest.split())
        self.here[number].states.append((self.tick, state))

    def _o(self, rest):
        number, *order = map(int, rest.split())
        self.here[number].orders.append((self.tick, *order))

    def _h(self, rest):
        number, left, striker, place, by, fire = map(int, rest.split())
        life = self.here[number]
        before = life.health[-1][1] if life.health else left
        life.health.append((self.tick, left))
        if left < before:
            life.hits.append(
                Hit(self.tick, before - left, left, self.here.get(striker), place, by, fire)
            )

    def _p(self, rest):
        number, _uid, owner, kind, shooter, x, y, to_x, to_y = map(int, rest.split())
        self.flying[number] = len(self.shots)
        self.shots.append(
            Shot(self.tick, None, owner, kind, self.here.get(shooter), (x, y), (to_x, to_y))
        )

    def _q(self, rest):
        at = self.flying.pop(int(rest), None)
        if at is not None:
            self.shots[at] = self.shots[at]._replace(down=self.tick)

    def _f(self, rest):
        self.fires.setdefault(tuple(map(int, rest.split())), []).append([self.tick, None])

    def _e(self, rest):
        spans = self.fires.get(tuple(map(int, rest.split())))
        if spans:
            spans[-1][1] = self.tick

    def _b(self, rest):
        number, uid, owner, kind, x, y, health = map(int, rest.split())
        house = self.stand.get(number)
        if house is not None and (house.uid, house.kind, house.owner) != (uid, kind, owner):
            house.gone, house = self.tick, None
        if house is None:
            house = self.stand[number] = House(number, uid, owner, kind, (x, y), self.tick)
            self.houses.append(house)
        if house.left(self.tick) != health:
            house.health.append((self.tick, health))

    def _d(self, rest):
        number, health = map(int, rest.split())
        self.stand[number].health.append((self.tick, health))

    def _u(self, rest):
        number, burns = map(int, rest.split())
        self.stand[number].burns.append((self.tick, burns))

    def _v(self, rest):
        self.stand.pop(int(rest)).gone = self.tick

    def _c(self, rest):
        place, *numbers = rest.split()
        pairs = (word.split(":") for word in numbers)
        self.coffers.append(
            (self.tick, int(place), {self.names[int(n) - 1]: int(value) for n, value in pairs})
        )

    def _k(self, rest):
        begins, steps, what, high = rest.split()
        words = what.rstrip(",").split(",")
        for n, one in enumerate(
            zip(bytes.fromhex(steps), words, bytes.fromhex(high), strict=True), int(begins)
        ):
            self.land.setdefault(n, []).append((self.tick, one[0], int(one[1], 16), one[2]))

    def _m(self, rest):
        number, *one = rest.split()
        self.land.setdefault(int(number), []).append((self.tick, *(int(word, 16) for word in one)))

    # ---- what was at a tick

    def at(self, tick):
        """Everybody and everything at the end of this tick."""
        units = {
            life.number: (
                life.uid,
                *self._was(life, tick),
                life.tile(tick),
                life.left(tick),
                life.goal(tick),
            )
            for life in self.lives.values()
            if life.there(tick)
        }
        houses = {
            one.number: (one.uid, one.owner, one.kind, one.tile, one.left(tick), one.on_fire(tick))
            for one in self.houses
            if one.there(tick)
        }
        fires = {
            tile
            for tile, spans in self.fires.items()
            if any(a <= tick and (b is None or tick < b) for a, b in spans)
        }
        flying = sum(
            shot.tick <= tick and (shot.down is None or tick < shot.down) for shot in self.shots
        )
        coffers = {}
        for when, place, numbers in self.coffers:
            if when <= tick:
                coffers.setdefault(place, {}).update(numbers)
        return World(units, houses, fires, flying, coffers)

    @staticmethod
    def _was(life, tick):
        _, kind, owner = life._at("kinds", tick)
        return owner, kind

    def ground(self, tick):
        """{(x, y): (steps, what, high)} of the map as it was then, as far as it has been looked over."""
        found = {}
        for number, seen in self.land.items():
            n = bisect.bisect_right(seen, tick, key=lambda row: row[0])
            if seen:
                found[tile_of(number)] = seen[max(0, n - 1)][1:]
        return found


class Tail:
    """The end of the file the eye writes into while the game runs: each time only what has come to it since."""

    def __init__(self, path):
        self.path, self.read, self.match = path, 0, None

    def since(self, match):
        """What the eye has written of this match since the last time, in whole lines; the match by the mark the game gives it. The
        rest of an earlier match in the same file is passed over."""
        try:
            with open(self.path, "rb") as file:
                if file.seek(0, os.SEEK_END) < self.read:
                    self.read, self.match = (
                        0,
                        None,
                    )  # the game was started anew, and the file with it
                file.seek(self.read)
                data = file.read()
        except OSError:
            return ""  # there is none yet
        whole = data.rfind(b"\n") + 1
        self.read += whole
        found = []
        for piece in data[:whole].decode("ascii").replace("\nbegin ", "\n\0begin ").split("\0"):
            if piece.startswith("begin "):
                self.match = int(piece.split(None, 2)[1])
            if self.match == match:
                found.append(piece)
        return "".join(found)
