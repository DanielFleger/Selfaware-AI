"""Her opening, played through (ai/run.py, Player): several buildings in one go, the wood for them bought with the gold she
starts with. The castle is a stand-in in which the ticks pass: her start goods trickle in, a peasant comes every 50 ticks
while there is room, a building takes its wood and stands on the tile it was ordered for.

Daniel 25.12.2026: granary, market, houses, woodcutters (not sparing, a good ten), apple farms. In his three matches
of that noon she had 1 to 3 huts and 8 to 16 orders by tick 1000, and up to 2000 gold unused."""

import itertools
import math

import pytest
import test_run as stand_in

run, hands, TABLE = stand_in.run, stand_in.hands, stand_in.TABLE
HOME, W = stand_in.HOME, stand_in.W
KIND = {building["mapper"]: building["laufzeit"] for building in TABLE.values()}
SIDE = {building["laufzeit"]: building["b"] for building in TABLE.values()}
CODE = {building["laufzeit"]: code for code, building in TABLE.items()}
PEASANT, KEEP, PILE, FARM = 1, 41, 10, 32
PILE_SIDE, PILE_CODE = SIDE[PILE], CODE[PILE]
CREW = {
    TABLE[code]["laufzeit"]: (work["worker"], work["crew"])
    for code, work in run.works.WORKS.items()
    if code in TABLE
}
# Farms and workshops get their people before the huts: the game's list of workplaces by priority.
FIRST_JOBS = (32, 30, 17, 34, 31, 18, 12, 14)  # source: 0x0045CA20, read 25.12.2026

# What the castle takes from Daniel's three matches of 25.12.2026 (DD-Berichte/SAI/belege/2026-12-25_eroeffnung):
# the wood of the start comes piece by piece (18 at tick 71, 34 at 135, 75 at 371), the bread from the tick her granary
# stands; a peasant comes at tick 50, 100, 150 ... while there is room.
WOOD_EVERY, FOOD_EVERY = 4, 4  # source: anfang_messen.txt, essen_am_anfang.txt
START_WOOD, START_FOOD, BREAD = 100, 60, 10  # source: the same; ware 10 is bread
START_GOLD = ((20, 500), (100, 650), (800, 850))  # source: BEFEHLE.md section 16 - 2000 in all
PEASANT_EVERY = 50  # source: anfang_messen.txt
FIRE_HOLDS = 24  # source: 0x0045CA20 - nobody comes while so many sit at the fire
ROUND, WORK_AT = (
    200,
    96,
)  # source: arbeitsvergabe_takt.txt and the game's code (processSingleTimeTick 0x0045CA20) - once
# in 200 ticks every open workplace is given a peasant from the fire, and at no other tick
TO_WORK = 37  # source: weg_zur_arbeit.txt - a quarter took 28 ticks from the fire to being the worker, three quarters 50
AT_THE_KEEP_FOR = (
    202  # source: weg_zur_arbeit.txt - from his first sight to the fire 189 to 214 ticks
)
RECRUIT_TAKES = 40  # source: ai/brain/army.py, watch_chest - 32 to 64 ticks
PART_HOLDS = 48  # source: lagerfelder_am_anfang.txt - wood in one part of a stockpile
VIEW_EVERY = 30  # source: anfang_messen.txt - 9, 28 and 48 ticks between two views, by match


def square(corner, side):
    return {(corner[0] + i, corner[1] + j) for i in range(side) for j in range(side)}


class Castle(stand_in.Bridge):
    """Place 2 of a match that has just begun. `never` are the numbers (from 0) of the build orders that come to
    nothing, `unheard` how many lists of build orders the game takes while the bridge's answer to them is lost,
    `market_shut` a market that takes no purchase, `ground` how many buildings of a mapper number the map has room
    for, `poor` a match without the gold of the start, `guards` archers who stand there from the first tick on.
    Its ground: farms can stand on the `fields` - (first tile, last tile) each, everywhere without them -, `stone` and
    `iron` are tiles of ore, `beyond` tiles nobody walks to. `pace` ticks pass with every list of commands she sends.
    `stuck`: the game takes the order to tear down her stockpile, and it goes on standing; `slow`: so many ticks pass
    before it is gone; `bare`: nothing but her start wood lies in it."""

    def __init__(
        self,
        never=(),
        unheard=0,
        market_shut=False,
        ground=None,
        poor=False,
        guards=0,
        fields=None,
        stone=(),
        iron=(),
        beyond=(),
        trees=None,
        pace=0,
        stuck=False,
        slow=0,
        bare=False,
    ):
        super().__init__(keep=KEEP)
        self.fields, self.stone, self.iron, self.beyond = fields, stone, iron, set(beyond)
        self.pace, self.stuck, self.bare, self.foes = pace, stuck, bare, []
        self.slow, self.second_block = (
            slow,
            None,
        )  # the corner of a second stockpile block, if she has one
        self.forest = trees or [
            (HOME[0] - 40 + 3 * (i % 7), HOME[1] + 20 + 3 * (i // 7)) for i in range(35)
        ]
        self.pile, self.arrived, self.lost, self.torn = (HOME[0] + 9, HOME[1]), 0, 0, []
        self.piles_so_far = 0  # a new stockpile has new numbers
        self.unheard, self.poor = unheard, poor
        self.now, self.wood, self.gold, self.food = 0, 0, 0, 0
        self.never, self.market_shut, self.ground = set(never), market_shut, dict(ground or {})
        self.standing = []  # [number, type, x, y, the tick it was set]
        self.people = []  # [number, unit type, state, tick of its next change, building it goes to]
        self.queue_of_orders, self.ordered, self.bought = [], [], 0
        self.numbers = itertools.count(100)
        # [number, type, the tick from which on he is there]
        self.soldiers = [[next(self.numbers), stand_in.ARCHER, 0] for _ in range(guards)]
        self.taken = {(HOME[0] + dx, HOME[1] + dy) for dx in range(-1, 8) for dy in range(-1, 8)}
        self.taken |= square(self.pile, PILE_SIDE)
        self.walls, self.asked_ways, self.world = set(), ((0, 0), (0, 0)), self
        self.wreckers = []  # (the tick at which the game carries out an order to tear down, the building)
        self.trouble = []  # (tick, what stayed without an answer)
        self.crowded = 0  # ticks at which her houses were full
        self.turned_away = (
            0  # lots she ordered that her store had no room for, or her gold did not pay
        )
        self.in_vain = []  # (tick, type, corner) of build orders onto ground that was taken by then,
        self.unpaid = []  # ... and of those there was not the wood for

    # --- the game's side of it ---

    def housing(self):
        hovels = sum(1 for b in self.standing if b[1] == 1)
        return run.growth.KEEP_HOLDS + run.growth.HOVEL_HOLDS * hovels

    def ground_is_free(self, corner, side):
        x, y = corner
        return not any((i, j) in self.taken for i in range(x, x + side) for j in range(y, y + side))

    def set_building(self, number, mapper, corner):
        """A build order as the game carries it out: only with its wood and on free ground, else nothing."""
        kind = KIND[mapper]
        side, cost = SIDE[kind], stand_in.COSTS[kind]
        if not self.ground_is_free(corner, side):
            self.in_vain.append((self.now, kind, corner))
            return
        if self.wood < cost:
            self.unpaid.append((self.now, kind, corner))
        if number in self.never or self.wood < cost:
            return
        if kind == PILE and self.pile is None:
            self.pile, self.piles_so_far = corner, self.piles_so_far + 1
            self.taken |= square(corner, side)
            return
        self.wood -= cost
        self.gold -= stand_in.GOLD_COSTS.get(kind, 0)
        self.standing.append([next(self.numbers), kind, corner[0], corner[1], self.now])
        self.taken |= {(corner[0] + i, corner[1] + j) for i in range(side) for j in range(side)}

    def tear_down(self, number):
        """What lies in a stockpile is gone with it. Another building leaves its ground, and its people go back to the fire."""
        self.torn.append((self.now, number))
        for building in [b for b in self.standing if b[0] == number]:
            if not self.stuck:
                self.standing.remove(building)
                self.taken -= square((building[2], building[3]), SIDE[building[1]])
                for man in [man for man in self.people if man[4] == number]:
                    man[1:] = [PEASANT, stand_in.AT_THE_FIRE, None, None]
            return
        if not self.stuck and self.pile is not None:
            self.taken -= square(self.pile, PILE_SIDE)
            self.lost, self.wood, self.pile = self.lost + self.wood, 0, None

    def open_jobs(self):
        """The buildings that lack people, in the order in which the game sends them."""
        rank = {kind: i for i, kind in enumerate(FIRST_JOBS)}
        for number, kind, *_rest in sorted(self.standing, key=lambda b: rank.get(b[1], len(rank))):
            worker, crew = CREW.get(kind, (None, 0))
            for _ in range(crew - sum(1 for man in self.people if man[4] == number)):
                yield number, worker

    def tick(self):
        self.now += 1
        for order in self.queue_of_orders:
            order()
        self.queue_of_orders = []
        for _at, number in [w for w in self.wreckers if w[0] == self.now]:
            self.tear_down(number)
        if self.now % WOOD_EVERY == 0 and self.arrived < START_WOOD and self.pile is not None:
            self.wood, self.arrived = self.wood + 1, self.arrived + 1
        self.gold += sum(gold for at, gold in START_GOLD if at == self.now and not self.poor)
        if self.now % FOOD_EVERY == 0 and self.food < START_FOOD and self.stand("BT_GRANARY"):
            self.food += 1
        fire = [man for man in self.people if man[1] == PEASANT and man[2] == stand_in.AT_THE_FIRE]
        if len(self.people) >= self.housing():
            self.crowded += 1
        elif self.now % PEASANT_EVERY == 0 and len(fire) < FIRE_HOLDS:
            state = run.situation.AT_THE_KEEP[1]
            self.people.append(
                [next(self.numbers), PEASANT, state, self.now + AT_THE_KEEP_FOR, None]
            )
        for man in self.people:
            if man[3] == self.now:
                if man[4] is None:
                    man[2], man[3] = stand_in.AT_THE_FIRE, None
                    fire.append(man)
                else:  # he is at his workplace
                    man[1], man[2], man[3] = man[3 + 2], 1, None
        if self.now % ROUND == WORK_AT:
            for man, (number, worker) in zip(fire, list(self.open_jobs()), strict=False):
                man[2:] = [stand_in.ON_HIS_WAY, self.now + TO_WORK, number, worker]

    # --- the bridge's side of it ---

    def __call__(self, commands):
        lines = super().__call__(commands)
        for _ in range(self.pace):
            self.tick()
        if self.unheard and any("baue" in c for c in commands):
            self.unheard -= 1
            return ["[villagestudio]: QUITTUNG 1"]
        return lines

    def reply(self, c):
        if "platzsuche" in c:
            return [self.places_named(c["platzsuche"])]
        if "platzkarte" in c:
            self.asked_places = c["platzkarte"]
            return ["PLATZKARTE Mapper %d Groesse %d" % (c["platzkarte"]["mapper"], 0)]
        if c.get("gebaeude", {}).get("typ") == PILE:
            told = "GEBAEUDE %d: Typ %d, Spieler 2, Ort (%d,%d), Eingang (0,0)"
            parts = [80 + i + 10 * self.piles_so_far for i in range(4)] if self.pile else []
            lines = [told % ((number, PILE) + self.pile) for number in parts]
            return lines + ["GEBAEUDE: %d gefunden." % len(parts)]
        if "abreissen" in c and "abreissen" in self.unstamped_orders:
            return [
                "ABSENDER: Eintrag 5 passt nicht (Art 28, Zustand 0) - Befehl 28 nicht gestempelt",
                "ABREISSEN Tick %d: Nr 80 (Typ 10, uid 9) - abgesetzt=true" % self.now,
            ]
        if "abreissen" in c:
            number = c["abreissen"]["nr"]
            self.wreckers.append((self.now + 1 + self.slow, number))
            return [
                "ABREISSEN Tick %d: Nr %d (Typ 10, uid 9) - abgesetzt=true" % (self.now, number)
            ]
        if "baue" in c:
            b = c["baue"]
            corner, number = (b["x"], b["y"]), len(self.ordered)
            self.ordered.append((self.now, KIND[b["mapper"]], corner))
            self.queue_of_orders.append(lambda: self.set_building(number, b["mapper"], corner))
            told = (self.now, b["mapper"], b["x"], b["y"], b["groesse"])
            return [
                "BAUE Tick %d: Mapper %d bei (%d,%d), Groesse %d, Drehung 0 - abgesetzt=true" % told
            ]
        if "spielbefehl" in c and c["spielbefehl"]["nr"] == hands.TRADE:
            side, ware = c["spielbefehl"]["werte"]
            if side == hands.BUY and ware == W.WOOD:
                self.queue_of_orders.append(self.buy_a_lot)
            taken = "false" if self.market_shut else "true"
            return ["SPIELBEFEHL Tick %d: Nr 38 Werte [0] - abgesetzt=%s" % (self.now, taken)]
        if "werbe" in c:
            self.queue_of_orders.append(lambda: self.recruit(c["werbe"]["typ"]))
        return super().reply(c)

    def recruit(self, kind):
        """A peasant at the fire becomes a fighter, for gold."""
        idle = [m for m in self.people if m[1] == PEASANT and m[2] == stand_in.AT_THE_FIRE]
        if idle and self.gold >= run.army.PRICE[kind]:
            self.gold -= run.army.PRICE[kind]
            self.people.remove(idle[0])
            self.soldiers.append([idle[0][0], kind, self.now + RECRUIT_TAKES])

    def in_arms(self):
        return [soldier for soldier in self.soldiers if soldier[2] <= self.now]

    def buy_a_lot(self):
        price = stand_in.BUY_WORDS[W.WOOD]
        if self.market_shut:
            return
        if self.pile is None:
            self.turned_away += 1
        elif self.gold >= price and self.wood + 5 <= (4 if self.bare else 2) * PART_HOLDS:
            self.gold, self.wood, self.bought = self.gold - price, self.wood + 5, self.bought + 5
        else:
            self.turned_away += 1

    def places_named(self, search):
        """The free places around a spot, ring by ring, as many as asked for - the game knows nothing of orders it has
        not carried out yet. A farm needs fertile ground, and a further stockpile block has to touch one that stands."""
        (x, y), side, found = (search["x"], search["y"]), search["groesse"], []
        kind = KIND[search["mapper"]]
        stand = sum(1 for b in self.standing if b[1] == kind)
        if stand < self.ground.get(search["mapper"], 400):
            for corner in self.corners(kind, (x, y), search["r"]):
                if self.allows(kind, corner, side):
                    found.append(corner)
                    if len(found) >= search["max"]:
                        break
        head = "PLATZSUCHE Mapper %d Groesse %d um (%d,%d): %d frei von 9 geprueft: "
        told = head % (search["mapper"], side, x, y, len(found))
        return told + " ".join("(%d,%d)" % place for place in found)

    def corners(self, kind, middle, radius):
        """The corners the search looks at, ring by ring around its middle; for a further stockpile block only those
        that share an edge with the one that stands, which are the only ones the game would take
        (hasBuildingAsNeighbour asks the ring of tiles around it, without the four corners)."""
        (x, y), side = middle, PILE_SIDE
        if kind == PILE and self.pile is not None:
            touching = {(dx, dy) for dx in range(1 - side, side) for dy in (-side, side)}
            touching |= {(dy, dx) for dx, dy in touching}
            offs = [(self.pile[0] + dx - x, self.pile[1] + dy - y) for dx, dy in touching]
            rings = sorted((max(abs(dx), abs(dy)), dy, dx) for dx, dy in offs)
            yield from ((x + dx, y + dy) for ring, dy, dx in rings if ring <= radius)
            return
        for ring in range(radius + 1):
            around = range(-ring, ring + 1)
            for dy in around:
                for dx in around if abs(dy) == ring else (-ring, ring):
                    yield x + dx, y + dy

    def allows(self, kind, corner, side):
        x, y = corner
        if kind == PILE and self.pile is not None:
            off_x, off_y = abs(x - self.pile[0]), abs(y - self.pile[1])
            if (off_x if off_x > off_y else off_y) != PILE_SIDE or off_x == off_y:
                return False
        if kind == FARM and self.fields is not None:
            last_x, last_y = x + side - 1, y + side - 1
            if not any(
                a[0] <= x and a[1] <= y and last_x <= b[0] and last_y <= b[1]
                for a, b in self.fields
            ):
                return False
        return self.ground_is_free(corner, side)

    def map_of_places(self):
        """The bridge's map of free places, for the square and the building last asked for."""
        asked = self.asked_places
        (x0, y0), (x1, y1) = (asked["x0"], asked["y0"]), (asked["x1"], asked["y1"])
        side, width, height = asked["groesse"], x1 - x0 + 1, y1 - y0 + 1
        shut = [0] * (height + side)
        for x, y in self.taken:
            if 0 <= x - x0 < width + side and 0 <= y - y0 < height + side:
                shut[y - y0] |= 1 << (x - x0)
        if KIND[asked["mapper"]] == FARM and self.fields is not None:
            for j in range(height + side):
                fertile = 0
                for a, b in self.fields:
                    if a[1] <= y0 + j <= b[1]:
                        fertile |= sum(1 << i for i in range(a[0] - x0, b[0] - x0 + 1) if i >= 0)
                shut[j] |= ((1 << (width + side)) - 1) & ~fertile
        rows = []
        for j in range(height):
            blocked = 0
            for k in range(side):
                for i in range(side):
                    blocked |= shut[j + k] >> i
            rows.append("".join("0" if blocked >> i & 1 else "+" for i in range(width)))
        return "\n".join(
            ["mapper=1 groesse=%d x0=%d y0=%d x1=%d y1=%d" % (side, x0, y0, x1, y1)] + rows
        )

    def map_of_ways(self):
        """The bridge's map of ways for the square last asked for: ground 7 everywhere, 8 on the tiles nobody walks to."""
        (x0, y0), (x1, y1) = self.asked_ways
        rows = [
            " ".join(
                "ff:0:%d:%x:8:0"
                % (8 if (x, y) in self.beyond else 7, 0x100 if (x, y) in self.walls else 0)
                for x in range(x0, x1 + 1)
            )
            for y in range(y0, y1 + 1)
        ]
        return "\n".join(["tick 1 x0=%d y0=%d x1=%d y1=%d" % (x0, y0, x1, y1)] + rows)

    def files(self, name):
        if name == "platzkarte.txt":
            return self.map_of_places()
        if name == "wegkarte.txt":
            return self.map_of_ways()
        if name == "lagebild.txt":
            fire = (HOME[0] + 3, HOME[1] + 11)
            rows = [(7, 2, stand_in.LORD) + HOME + (100, 1, 0) + HOME + (0,)]
            rows += [(m[0], 2, m[1]) + fire + (100, m[2], 0) + fire + (0,) for m in self.people]
            rows += [(s[0], 2, s[1]) + fire + (100, 1, 0) + fire + (0,) for s in self.in_arms()]
            rows += [
                (900 + i, 1, stand_in.ARCHER) + at + (100, 1, 0) + at + (0,)
                for i, at in enumerate(self.foes)
            ]
            head = "tick %d\n%s\n" % (self.now, stand_in.UNIT_HEAD)
            return head + "\n".join(" ".join(str(n) for n in row) for row in rows) + "\n"
        if name == "gebaeude.txt":
            rows = [(5, 2, KEEP) + HOME + (100, 0, 0, 0, 0, 0, 0)]
            rows += [(b[0], 2, b[1], b[2], b[3], 100, 0, 0, 0, 0, 0, 0) for b in self.standing]
            full, rest = divmod(self.wood, PART_HOLDS)
            parts = [(W.WOOD, PART_HOLDS, PART_HOLDS)] * full + [(W.WOOD, rest, PART_HOLDS)] * bool(
                rest
            )
            rest = [(0, 0, 0)] * 2 if self.bare else [(W.STONE, 48, 48), (W.ALE, 8, 16)]
            for i, (good, stock, limit) in enumerate((parts + [(0, 0, 0)] * 2)[:2] + rest):
                if self.pile is not None:
                    at = (self.pile[0] + 3 * (i % 2), self.pile[1] + 3 * (i // 2))
                    number = 80 + i + 10 * self.piles_so_far
                    rows.append((number, 2, PILE) + at + (100, 0, 0, 0, good, stock, limit))
            if self.second_block is not None:
                for i in range(4):
                    at = (self.second_block[0] + 3 * (i % 2), self.second_block[1] + 3 * (i // 2))
                    rows.append((180 + i, 2, PILE) + at + (100, 0, 0, 0, 0, 0, 0))
            head = "nr besitzer typ x y leben ex ey feuer ware vorrat grenze\n"
            return head + "\n".join(" ".join(str(n) for n in row) for row in rows) + "\n"
        if name == "rohstoffe.txt":
            low = (min(HOME[0], 90) - 90, min(HOME[1], 90) - 90)
            signs = dict.fromkeys(self.stone, "b") | dict.fromkeys(self.iron, "i")
            rows = [
                "".join(signs.get((low[0] + i, low[1] + j), ".") for i in range(181))
                for j in range(181)
            ]
            return "\n".join(
                ["x0=%d y0=%d x1=%d y1=%d" % (low + (low[0] + 180, low[1] + 180))] + rows
            )
        if name == "baeume.txt":
            grown = ["%d 2 2 %d %d 3 9 9 3" % ((i,) + at) for i, at in enumerate(self.forest)]
            for farm in (b for b in self.standing if b[1] == 32):
                stage = min(run.layout.RIPE, (self.now - farm[4]) // 334)  # ripe after 1000 ticks
                grown.append("%d 15 2 %d %d %d 0 0 3" % (farm[0], farm[2] + 2, farm[3] + 2, stage))
            return stand_in.TREE_HEAD + "\n" + "\n".join(grown) + "\n"
        return ""

    def view(self):
        workers = {}
        for man in self.people:
            if man[1] != PEASANT:
                workers["2:%d" % man[1]] = workers.get("2:%d" % man[1], 0) + 1
        for soldier in self.in_arms():
            workers["2:%d" % soldier[1]] = workers.get("2:%d" % soldier[1], 0) + 1
        buildings = {}
        for b in self.standing:
            buildings["2:%d" % b[1]] = buildings.get("2:%d" % b[1], 0) + 1
        return stand_in.view(
            self.now,
            wood=self.wood,
            gold=self.gold,
            peasants=sum(1 for man in self.people if man[1] == PEASANT),
            workers=workers,
            buildings=buildings,
            population=len(self.people),
            housing=self.housing(),
            popularity=100,
            wares={BREAD: self.food},
        )

    def stand(self, code):
        return sum(1 for b in self.standing if b[1] == TABLE[code]["laufzeit"])

    def squares(self):
        """(corner, side) of every building she has ordered."""
        return [(corner, SIDE[kind]) for _tick, kind, corner in self.ordered]


def playing(castle, **more):
    """A Player who holds place 2 of this castle, with the lists of units and buildings at every view, as her starter
    has them (limits.SNAPSHOT_TICKS)."""
    said = []
    more.setdefault("known", stand_in.KNOWN)
    more.setdefault("order_ticks", 30)
    more.setdefault("journal", stand_in.Notes())
    more.setdefault("snapshot_ticks", 1)
    p = run.Player(castle, TABLE, castle.files, said.append, **more)
    return p, said


def play(castle, p, until, every=VIEW_EVERY, watch=None):
    """The ticks pass, and she gets a view every so often. An answer that stays out ends that view for her and no more,
    as in her starter (run.Seats)."""
    while castle.now < until:
        castle.tick()
        if castle.now == 1 or castle.now % every == 0:
            try:
                p.step(castle.view())
            except hands.NoAnswer as error:
                castle.trouble.append((castle.now, str(error)))
            if watch:
                watch(castle, p)


def apart(squares):
    """True when no two of these (corner, side) squares share a tile."""
    return all(
        run.layout.clear_of_sites(a[0], a[1], [b]) for a, b in itertools.combinations(squares, 2)
    )


@pytest.mark.parametrize(
    "every, bare", [(9, False), (30, False), (48, False), (9, True), (48, True)]
)
def test_her_whole_opening_stands_by_tick_1000_and_her_houses_are_never_full(every, bare):
    # with nothing but the start wood in it (`bare`) her stockpile moves first
    castle = Castle(bare=bare)
    p, said = playing(castle)
    play(castle, p, 1000, every)
    stand = {
        code: castle.stand(code) for code in ("BT_GRANARY", "BT_MARKETPLACE", "BT_MERCENARYPOST")
    }
    assert stand == {"BT_GRANARY": 1, "BT_MARKETPLACE": 1, "BT_MERCENARYPOST": 1}
    assert castle.stand("BT_HOVEL") >= 4 and castle.stand("BT_WOODCUTTERSHUT") >= 10
    # the first group of her farms: the second comes when the trees of these turn ripe (run.orchard)
    assert (
        castle.stand("BT_APPLEFARM") >= run.growth.FIRST_GROUP and len(castle.standing) >= 24 - HELD
    )
    play(castle, p, 2500, every)
    assert castle.stand("BT_APPLEFARM") >= 7
    assert castle.crowded == 0 and not castle.trouble
    assert len(castle.people) + len(castle.soldiers) == 2500 // PEASANT_EVERY
    assert apart(castle.squares())


THE_OPENING = {
    "BT_GRANARY": 1,
    "BT_MARKETPLACE": 1,
    "BT_HOVEL": 4,
    "BT_WOODCUTTERSHUT": 10,
    "BT_APPLEFARM": 7,
}


def spent(castle, p):
    """The wood of the buildings that stand and of those she still waits for."""
    return sum(stand_in.COSTS[b[1]] for b in castle.standing) + p.committed()


# so many farms of her opening wait for the trees of the first group (run.orchard)
HELD = THE_OPENING["BT_APPLEFARM"] - run.growth.FIRST_GROUP


def orders_for(castle, corner):
    return [order for order in castle.ordered if order[2] == corner]


def opened(castle, without=()):
    """Whether her opening stands as far as it can before the trees of her first farms are ripe: all of it, with the first group of
    her farms (growth.FIRST_GROUP). The second group comes when those trees turn ripe (run.orchard)."""
    first = dict(THE_OPENING, BT_APPLEFARM=run.growth.FIRST_GROUP)
    return all(castle.stand(code) >= first[code] for code in first if code not in without)


def test_until_the_opening_stands_she_orders_nothing_else():
    # in Daniel's matches of 25.12.2026 an inn, wells, pits and iron mines took the wood of her second to tenth hut
    # (a stockpile block costs nothing and takes nobody: it comes whenever no part of her stockpile is free)
    castle = Castle(guards=6)
    p, said = playing(castle)
    play(castle, p, 2500)
    wanted = [CODE[kind] for _tick, kind, _corner in castle.ordered]
    first = [code for code in wanted if code != "BT_STOCKPILE"][
        : sum(THE_OPENING.values()) + 1 - HELD
    ]
    stands = dict(THE_OPENING, **{"BT_APPLEFARM": run.growth.FIRST_GROUP, "BT_MERCENARYPOST": 1})
    assert {code: first.count(code) for code in first} == stands
    # and the other farms of her opening when the trees of the first group are ripe: on this castle after 1000 ticks
    early = [
        tick
        for tick, kind, _corner in castle.ordered
        if CODE[kind] == "BT_APPLEFARM" and tick < 1000
    ]
    assert len(early) == run.growth.FIRST_GROUP
    assert wanted.count("BT_APPLEFARM") >= THE_OPENING["BT_APPLEFARM"]
    assert first[:2] == ["BT_GRANARY", "BT_MARKETPLACE"]


def test_a_building_that_never_comes_costs_her_nothing_and_the_others_count():
    # one of a go comes to nothing: it is given up on its own, another place is taken, the rest stands
    castle = Castle(never=[6, 9])
    p, said = playing(castle)
    play(
        castle, p, 780
    )  # within the first game month: her books of wood begin anew with every month
    for lost in (castle.ordered[6], castle.ordered[9]):
        assert lost[2] in p.bad and orders_for(castle, lost[2]) == [lost]
    assert p.wood_built == spent(castle, p)
    play(castle, p, 1000)
    assert opened(castle) and len([line for line in said if "ist nicht entstanden" in line]) == 2


def test_orders_whose_answer_is_lost_are_booked_once_and_not_given_again():
    # the game took them, the bridge's answer never came: the eye settles it
    castle = Castle(unheard=2)
    p, said = playing(castle)
    while castle.unheard or p.orders:
        play(castle, p, castle.now + 1, 30)
    assert castle.now < 780 and p.wood_built == spent(castle, p) and len(castle.trouble) == 2
    corners = [corner for _tick, _kind, corner in castle.ordered]
    assert len(corners) == len(set(corners)) and not p.bad
    play(castle, p, 1000)
    assert opened(castle)


@pytest.mark.parametrize("carried_out", [True, False])
def test_a_match_loaded_in_the_middle_of_a_go_goes_on_with_it(carried_out):
    # saved right after a go of several buildings. The game keeps what stands; whether the orders still in its queue
    # come with the saved game nobody has measured: she has to live with both
    castle, notes = Castle(), stand_in.Notes()
    p, said = playing(castle, journal=notes)
    while len(p.orders) < 4:
        play(castle, p, castle.now + 1)
    if not carried_out:
        castle.queue_of_orders = []
    go = [(order["code"], order["place"]) for order in p.orders]
    lines = [dict(fields, kind=kind) for kind, fields in notes.lines if kind != "header"]
    p, said = playing(castle, journal=stand_in.Notes({stand_in.SEED: lines}))
    p.step(castle.view())
    p.step(castle.view())
    assert [(order["code"], order["place"]) for order in p.orders] == go
    play(castle, p, 1000)
    assert opened(castle) and apart([(b[2:4], SIDE[b[1]]) for b in castle.standing])
    given_up = {place for _code, place in go if place in p.bad}
    assert given_up == (set() if carried_out else {place for _code, place in go})


@pytest.mark.parametrize("without", [{"ground": {77: 0}}, {"market_shut": True}, {"poor": True}])
def test_without_a_market_or_gold_her_start_wood_builds_the_opening(without):
    # no place for a market, a market that sells nothing to her, no gold: 99 of the 100 wood pay for all of it. The
    # start wood is there by tick 400; a farm that comes too late for the group of the first one waits (orchard). With
    # a market and gold for fighters the post takes the wood of two farms
    castle = Castle(**without)
    p, said = playing(castle)
    play(castle, p, 1000)
    stand = {code: castle.stand(code) for code in THE_OPENING}
    farms = stand.pop("BT_APPLEFARM")
    wanted = dict(THE_OPENING, **({"BT_MARKETPLACE": 0} if "ground" in without else {}))
    huts = stand.pop("BT_WOODCUTTERSHUT")
    assert stand == {code: wanted[code] for code in stand}
    # the wood of the farms that wait may go into a hut for a peasant who sits at her fire meanwhile
    assert huts in (wanted["BT_WOODCUTTERSHUT"], wanted["BT_WOODCUTTERSHUT"] + 1)
    # the first group of her farms: the others come when its trees turn ripe (with a market:
    # test_her_whole_opening_stands_by_tick_1000_and_her_houses_are_never_full). On this castle no hut brings wood and none
    # is bought, so what is left of her start wood by then decides whether they come
    assert farms == run.growth.FIRST_GROUP
    assert castle.bought == 0 and not castle.trouble


def test_with_two_farms_ordered_she_says_that_the_map_has_no_further_place():
    corner = (HOME[0] + 20, HOME[1] - 20)  # fertile ground for two of them
    castle = Castle(fields=[(corner, (corner[0] + 19, corner[1] + 9))])
    p, said = playing(castle)
    play(castle, p, 400)
    assert castle.stand("BT_APPLEFARM") == 2
    assert sum("keinen weiteren freien Platz für" in line for line in said) == 1


def test_gold_her_defence_needs_buys_no_wood(monkeypatch):
    # what her defence would cost lies aside (army.watch_chest) from the first fighter of hers on: with an army on its way
    # wood is bought only with what lies above it
    def bought(chest, warned):
        monkeypatch.setattr(run.army, "watch_chest", lambda s: chest)
        monkeypatch.setattr(run.Player, "warning", lambda p, picture: warned)
        castle, low = Castle(guards=8), []
        p, said = playing(castle)
        play(castle, p, 1000, watch=lambda c, _p: low.append(c.gold) if c.bought else None)
        return castle.bought, min(low, default=None)

    pressed, least = bought(1100, 0)
    assert pressed > 0 and least >= 1100
    # as long as none is, it buys what she cannot go on without, too: that comes back before one can be here
    calm, least = bought(1100, 2400)
    assert calm > pressed and least < 1100
    assert bought(0, 0)[0] == calm


@pytest.mark.parametrize("every", [9, 30, 48])
def test_no_lot_of_wood_is_ordered_that_her_store_cannot_take(every):
    castle = Castle()
    p, said = playing(castle)
    play(castle, p, 1200, every)
    assert castle.bought > 50 and castle.turned_away == 0


def test_the_purchase_for_several_buildings_passes_the_real_record(tmp_path):
    said = []
    journal = run.record.Journal(
        str(tmp_path), stand_in.GAME, lambda: stand_in.WHEN, lambda: "0123abcd4567", said.append
    )
    castle = Castle()
    p, _said = playing(castle, journal=journal)
    play(castle, p, 1000)
    p.closing()
    (file,) = [name for name in tmp_path.iterdir() if "snapshots" not in name.name]
    lines = run.record.read(str(file))
    bought = [line for line in lines if line["kind"] == "order" and line["verb"] == "buy"]
    assert sum(line["number"] for line in bought) == castle.bought
    assert max(sum(line["because"]["buildings"].values()) for line in bought) > 1
    built = [line for line in lines if line["kind"] == "outcome" and line["result"] == "confirmed"]
    assert len(built) == len(castle.standing) - len(p.orders)


@pytest.mark.parametrize("comes_at", [500, 900])
def test_while_an_army_comes_every_man_at_her_fire_can_be_recruited(comes_at):
    # eight archers walk at her keep. 17 workplaces of her opening wait for people then, and the game hands out work
    # only once in 200 ticks
    def army_comes(castle, _p):
        if castle.now >= comes_at:
            off = max(12, 60 - (castle.now - comes_at) // 8)
            castle.foes = [(HOME[0] + off, HOME[1] + 2 * i) for i in range(8)]

    castle = Castle(bare=True)
    p, said = playing(castle)
    play(castle, p, comes_at + 200, watch=army_comes)
    assert len(castle.in_arms()) >= 3
    play(castle, p, comes_at + 400, watch=army_comes)
    assert len(castle.in_arms()) >= 6


def test_with_no_enemy_on_the_way_her_workplaces_get_their_people_first():
    castle, waiting = Castle(bare=True), []
    p, said = playing(castle)
    jobs = lambda c, _p: waiting.append((len(c.soldiers), sum(1 for _ in c.open_jobs())))  # noqa: E731
    play(castle, p, 1000, watch=jobs)
    # the second group of her farms waits for the trees of the first (run.orchard): who comes to her fire meanwhile and finds
    # no workplace open may be raised - but nobody while a workplace waits for its worker
    assert max(open_ for _, open_ in waiting) >= 10
    assert not [(soldiers, open_) for soldiers, open_ in waiting[:-1] if soldiers and open_]


# --- her stockpile moves before anything else ---


def patch(corner, wide, high):
    return [(corner[0] + i, corner[1] + j) for i in range(wide) for j in range(high)]


STONE = patch((HOME[0] - 45, HOME[1] + 8), 12, 12)
IRON = patch((HOME[0] - 22, HOME[1] + 32), 8, 8)
BY_THE_KEEP = (HOME[0] + 9, HOME[1])  # where the game puts her stockpile


def with_ore(**more):
    """A castle whose trees, stone and iron lie 25 to 50 tiles from the stockpile the game gave her, all on one side,
    with nothing but her start wood in it."""
    return Castle(**{"stone": STONE, "iron": IRON, "bare": True, **more})


def far(a, b):
    return run.layout.distance(a, b)


def noted(p, name):
    return [line for kind, line in p.journal.lines if kind == "event" and line["name"] == name]


@pytest.mark.parametrize("pace", [0, 1])
def test_her_very_first_order_moves_her_stockpile_towards_wood_stone_and_iron(pace):
    # Daniel 25.12.2026: he moves it in the very first tick. `pace` 1: the old one is gone while she still looks
    castle = with_ore(pace=pace)
    p, said = playing(castle)
    play(castle, p, 1000)
    assert [number for _tick, number in castle.torn] == [80]
    tick, kind, corner = castle.ordered[0]
    assert (kind, corner) == (PILE, castle.pile)
    # she looks a few times whether the old one is gone: then the new one is ordered at the same view, not at the next
    assert castle.torn[0][0] <= tick <= castle.torn[0][0] + (run.LOOKS if pace else 30)
    for ware in (STONE[70], IRON[30], castle.forest[0]):
        assert far(castle.pile, ware) < 0.75 * far(BY_THE_KEEP, ware)
    # what lay in the old one is lost, the rest of the start goods comes into the new one
    assert castle.lost * 4 <= run.LEFT_BEHIND and castle.arrived == START_WOOD
    assert opened(castle) and not castle.trouble
    assert len(noted(p, "ground_divided")) == len(noted(p, "stockpile_torn_down")) == 1
    assert sum("reißt ihr Vorratslager" in line for line in said) == 1


def test_what_lay_in_the_old_stockpile_builds_nothing_any_more():
    castle = with_ore(pace=1)
    p, said = playing(castle)
    p.step(castle.view())  # she takes her place
    while castle.wood < 9:
        castle.tick()
    while not castle.ordered:
        castle.tick()
        p.step(castle.view())
    assert castle.torn and castle.lost >= 9  # enough for a granary and a hut
    # at the view she tore it down she orders the new one, and nothing with the wood that is gone
    assert [CODE[kind] for _tick, kind, _corner in castle.ordered] == ["BT_STOCKPILE"]


def test_while_the_old_one_is_still_there_she_waits():
    castle = with_ore(slow=20)
    p, said = playing(castle)
    play(castle, p, 20, every=5)
    assert castle.pile == BY_THE_KEEP and castle.torn == [] and castle.wreckers
    assert castle.ordered == []  # what she built now would take wood that goes with it
    play(castle, p, 1000)
    assert castle.ordered[0][1] == PILE and castle.pile != BY_THE_KEEP and opened(castle)


def test_a_new_place_right_beside_the_old_stockpile_waits_until_that_one_is_gone(monkeypatch):
    """Rehearsal of 25.12.2026 on the map Drawn and Quartered: beside a stockpile that stands the game lets a further
    block stand at any time - a free place there does not say that the old one is gone."""
    beside = (BY_THE_KEEP[0] + PILE_SIDE, BY_THE_KEEP[1])
    whole = run.ground.divided
    monkeypatch.setattr(
        run.ground, "divided", lambda *a: dict(whole(*a), stockpile=beside, fields=[], moves=True)
    )
    castle = with_ore(pace=1, slow=20)
    p, said = playing(castle)
    play(castle, p, 15, every=5)
    assert castle.wreckers and castle.torn == [] and castle.ordered == []
    play(castle, p, 1000)
    tick, kind, corner = castle.ordered[0]
    assert kind == PILE and corner == castle.pile == beside and tick >= castle.torn[0][0]
    assert opened(castle)


def test_with_a_second_stockpile_block_nothing_is_torn_down():
    # one order takes one block away, and beside the other the game offers no place far from it
    castle = with_ore()
    castle.second_block = (BY_THE_KEEP[0], BY_THE_KEEP[1] + PILE_SIDE)
    castle.taken |= square(castle.second_block, PILE_SIDE)
    p, said = playing(castle)
    play(castle, p, 400)
    assert castle.torn == [] and castle.wreckers == [] and noted(p, "ground_divided") == []


def test_a_granary_that_stands_stays_and_her_farms_gather_around_it():
    # a match she comes into when somebody has built the granary already, not where she would have
    castle = with_ore(fields=[ORCHARD])
    stands = (ORCHARD[0][0] + 1, ORCHARD[0][1] + 1)
    castle.standing.append([95, TABLE["BT_GRANARY"]["laufzeit"], stands[0], stands[1], 0])
    castle.taken |= square(stands, SIDE[TABLE["BT_GRANARY"]["laufzeit"]])
    p, said = playing(castle)
    play(
        castle, p, 1500
    )  # the second group of her farms comes when the trees of the first are ripe
    assert p.granary_at == stands and castle.stand("BT_GRANARY") == 1
    farms = [corner for _t, kind, corner in castle.ordered if kind == FARM]
    assert len(farms) >= 7 and sum(far(farm, stands) for farm in farms[:7]) / 7 < 17


def test_where_no_place_is_better_her_stockpile_stays_and_she_opens_as_before():
    # her trees stand around the stockpile the game gave her: from every other place some of them are farther off
    middle = tuple(at + 2 for at in BY_THE_KEEP)
    around = [(middle[0] + 8, middle[1] + 4 * i) for i in range(-3, 4)]
    around += [(middle[0] + 4 * i, middle[1] + 8) for i in range(-3, 2)]
    castle = Castle(bare=True, trees=around)
    p, said = playing(castle)
    play(castle, p, 1000)
    assert castle.torn == [] and castle.pile == BY_THE_KEEP and p.depot() == BY_THE_KEEP
    # these twelve trees do not feed ten huts: she builds as many as find wood, and everything else of her opening
    huts = castle.stand(run.growth.HUT)
    assert 1 < huts < THE_OPENING[run.growth.HUT] and p.tree_with_room() is None
    assert opened(castle, without=(run.growth.HUT,))
    assert (
        sum("Ihr Vorratslager bleibt, wo es steht: Kein freier Platz" in line for line in said) == 1
    )


def test_a_map_without_iron_or_stone_moves_it_to_the_trees():
    castle = with_ore(stone=(), iron=())
    p, said = playing(castle)
    play(castle, p, 300)
    assert len(castle.torn) == 1
    assert far(castle.pile, castle.forest[0]) < 0.75 * far(BY_THE_KEEP, castle.forest[0])


def test_trees_her_woodcutters_are_not_sent_to_do_not_draw_her_stockpile():
    """Rehearsal of 25.12.2026 on Green Haven: on place 3 her stockpile went 40 tiles off, to trees that stood beyond
    her reach - and her huts went to other trees, 52 to 66 tiles from it."""
    near = [(HOME[0] - 30 + 3 * i, HOME[1] + 3) for i in range(5)]  # few, but hers
    out_of_reach = [(HOME[0] + 57 + 3 * (i % 7), HOME[1] + 3 * (i // 7)) for i in range(70)]
    castle = with_ore(stone=(), iron=(), trees=out_of_reach + near)
    castle.keeps = {
        2: HOME,
        1: (HOME[0], HOME[1] - 55),
    }  # her reach is the way to the nearest castle
    p, said = playing(castle)
    play(castle, p, 1000)
    assert opened(castle)
    # nearer to the trees her huts stand at than the old one, not farther
    assert far(castle.pile, near[0]) < far(BY_THE_KEEP, near[0])
    huts = [tuple(b[2:4]) for b in castle.standing if CODE[b[1]] == "BT_WOODCUTTERSHUT"]
    assert all(far(hut, castle.pile) < 20 for hut in huts)


def test_her_stockpile_keeps_out_of_the_reach_of_an_enemys_archers():
    """His keep lies beyond her stone: archers there reach the place between the ores (54 tiles in the base game)."""
    his = (HOME[0] - 74, HOME[1] + 20)
    castle = with_ore()
    castle.keeps = {2: HOME, 1: his}
    p, said = playing(castle)
    play(castle, p, 300)
    assert opened(castle) or castle.stand("BT_GRANARY") == 1
    assert math.dist(castle.pile, his) > max(run.situation.RANGE.values())


def test_with_an_enemy_near_she_tears_nothing_down():
    castle = with_ore()
    castle.foes = [(BY_THE_KEEP[0] + 15, BY_THE_KEEP[1])]
    p, said = playing(castle)
    play(castle, p, 61)
    assert castle.torn == [] and castle.ordered  # she builds with what comes in
    castle.foes = []
    play(castle, p, 1000)
    assert len(castle.torn) == 1 and castle.lost * 4 <= run.LEFT_BEHIND
    assert opened(castle)


def test_an_enemy_who_stays_keeps_her_stockpile_where_it_is_for_good():
    castle = with_ore()
    castle.foes = [(BY_THE_KEEP[0] + 15, BY_THE_KEEP[1])]
    p, said = playing(castle)
    play(castle, p, 1200)
    castle.foes = []
    play(castle, p, 1500)
    assert castle.torn == [] and p.move is None and p.yard is None and p.depot() == BY_THE_KEEP
    assert len(noted(p, "stockpile_stays")) == 1


def test_a_stockpile_the_game_does_not_take_away_stays_and_she_says_so():
    castle = with_ore(stuck=True)
    p, said = playing(castle)
    play(castle, p, 1000)
    assert len(castle.torn) == 1 and castle.pile == BY_THE_KEEP and p.depot() == BY_THE_KEEP
    assert opened(castle)
    assert sum("Das Spiel hat es nicht abgerissen" in line for line in said) == 1


def answering(word, lines):
    """A castle whose bridge gives these lines for this command, and nothing happens."""

    class Answering(Castle):
        asked = 0

        def reply(self, c):
            if word not in c:
                return super().reply(c)
            # the question about the ground for her workshops (test_workshops.py) is not one of the opening's
            self.asked += "platzkarte" not in c or c["platzkarte"]["groesse"] > 1
            return lines

    return Answering(stone=STONE, iron=IRON, bare=True)


def test_an_order_to_tear_down_the_game_refuses_is_given_once():
    castle = answering("abreissen", ["ABREISSEN Nr 80 abgelehnt: gehoert Spieler 1"])
    p, said = playing(castle)
    play(castle, p, 1000)
    assert castle.asked == 1 and castle.pile == BY_THE_KEEP == p.depot() and opened(castle)
    assert sum("Das Spiel hat den Abriss nicht angenommen" in line for line in said) == 1


def test_an_order_to_tear_down_without_her_stamp_stops_her():
    castle = with_ore()
    castle.unstamped_orders = {"abreissen"}
    p, said = playing(castle)
    play(castle, p, 300)
    assert p.stopped and castle.ordered == []
    assert any("HALT. Der Abriss ihres Vorratslagers" in line for line in said)


def test_with_much_in_it_she_builds_first_and_moves_it_then():
    # her first view of the match comes late: 75 pieces of wood lie in her stockpile, 300 gold at the market
    castle = with_ore()
    for _ in range(300):
        castle.tick()
    p, said = playing(castle)
    before = castle.wood
    play(castle, p, 1400)
    assert before == 75
    assert castle.torn and castle.lost * 4 <= run.LEFT_BEHIND
    assert castle.ordered[0][1] != PILE and opened(castle)


@pytest.mark.parametrize("every", [44, 74, 110])
def test_however_far_apart_her_views_are_it_moves_right_behind_the_orders_of_her_first(every):
    # a piece of wood every four ticks: from 44 ticks on more lies in it at every view than she cares to lose. She
    # builds with it, and the store is empty by the time she looks into it again
    castle = with_ore(pace=2)
    for _ in range(every):
        castle.tick()
    p, said = playing(castle)
    play(castle, p, 1000, every)
    (torn_at, _number) = castle.torn[0]
    assert torn_at - castle.ordered[0][0] < every  # in the same view
    assert castle.lost <= run.LEFT_BEHIND / 4 + 2  # what comes in while the order goes out
    before = [order for order in castle.ordered if order[0] <= torn_at]
    assert before and castle.ordered[len(before)][1] == PILE and opened(castle)


@pytest.mark.parametrize("pace, late", [(4, 44), (7, 90), (14, 44)])
def test_a_second_go_within_a_view_reckons_with_what_stands_and_lies_there_by_then(pace, late):
    # with slow answers a dozen new pieces of wood lie there after the orders of her first go, and she goes on building
    # before the move. Until 26.12.2026 her second go still held the ground of the first for free: hovels and huts
    # ordered onto the market and the huts that had just come to stand, 17 to 23 orders instead of 25
    castle = with_ore(pace=pace)
    for _ in range(late):
        castle.tick()
    p, said = playing(castle)
    play(castle, p, 1000)
    assert castle.in_vain == [] and castle.unpaid == []
    assert castle.torn and opened(castle)
    assert castle.stand("BT_HOVEL") == 4 and castle.stand("BT_WOODCUTTERSHUT") == 10


@pytest.mark.parametrize("pace, late", [(4, 90), (7, 0)])
def test_with_slow_answers_she_builds_more_than_once_in_a_view_and_her_stockpile_moves_early(
    pace, late
):
    # torn down at tick 255 and 150 (26.12.2026). At tick 369 to 482 with one round a view, with the orders of her first
    # go not settled, and with the wood left out that has come in while they went out
    castle = with_ore(pace=pace)
    for _ in range(late):
        castle.tick()
    p, said = playing(castle)
    play(castle, p, 600)
    assert castle.torn[0][0] < 300 and castle.torn[0][0] < castle.ordered[24 - HELD][0]


def test_the_granary_that_has_just_come_to_stand_is_no_empty_one():
    # her second look of a view shows it, the eye's picture of that view no food in it: she gave 40 gold for five
    # apples while what she started with was on its way into it
    castle = with_ore(pace=2)
    for _ in range(44):
        castle.tick()
    p, said = playing(castle)
    play(castle, p, 600)
    assert castle.stand("BT_GRANARY") and castle.food > 30
    assert not [line for line in said if "Kornspeicher ist leer" in line]


def test_no_wood_is_bought_into_the_stockpile_she_is_about_to_tear_down():
    # late in coming, with 53 pieces of wood in it: her market stands before the store is empty
    castle = with_ore(pace=2)
    for _ in range(215):
        castle.tick()
    p, said = playing(castle)
    bought_before = []
    play(castle, p, 1500, 90, lambda c, _p: None if c.torn else bought_before.append(c.bought))
    assert castle.torn and not any(bought_before) and castle.bought > 0


def test_with_wares_in_it_she_cannot_build_with_it_stays_at_once():
    # 48 pieces of stone and 8 of ale lie in it from the start: no building of her opening takes them out of it
    castle = with_ore(bare=False)
    p, said = playing(castle)
    play(castle, p, 60)
    assert p.move is None and len(noted(p, "stockpile_stays")) == 1
    assert sum("Im Lager liegt Ware, mit der sie nicht baut" in line for line in said) == 1
    play(castle, p, 1000)
    assert castle.torn == [] and castle.bought > 0 and opened(castle)


def test_an_enemy_near_her_stockpile_does_not_keep_her_from_buying_wood():
    castle = with_ore()
    castle.foes = [(BY_THE_KEEP[0] + 15, BY_THE_KEEP[1])]
    p, said = playing(castle)
    play(castle, p, 600)
    assert castle.torn == [] and castle.bought > 0


def restarted(castle, folder, until, **more):
    """Her program is ended and started again: another Player, that knows of the match what the record file says."""
    said = []
    for _start in range(2):
        clock, commit = lambda: stand_in.WHEN, lambda: "0123abcd4567"
        journal = run.record.Journal(str(folder), stand_in.GAME, clock, commit, said.append)
        p, _said = playing(castle, journal=journal, **more)
        play(castle, p, until)
        until += 600
    return p


def test_after_a_restart_she_knows_how_she_divided_the_ground(tmp_path):
    # without gold, and 10 huts at work: the checker found a second move here, of a stockpile in use
    castle = with_ore(poor=True)
    p = restarted(castle, tmp_path, 700)
    assert p.came == "resumed" and len(castle.torn) == 1 and castle.stand("BT_WOODCUTTERSHUT") > 5
    assert p.divided and p.depot_at == castle.pile and p.yard == run.ground.yard(castle.pile)
    lines = [
        line
        for file in tmp_path.iterdir()
        if "snap" not in file.name
        for line in run.record.read(str(file))
    ]
    (plan,) = [line for line in lines if line.get("name") == "ground_divided"]
    assert [list(field) for field in p.fields] == plan["fields"] != []
    assert (list(p.granary_at), list(p.quarter_at)) == (plan["granary"], plan["quarter"])


@pytest.mark.parametrize("wares", [False, True])
def test_a_stockpile_that_was_to_stay_stays_after_a_restart(tmp_path, wares):
    # wares in it she cannot build with - or an enemy near it for as long as her opening lasts
    castle = with_ore(poor=True, bare=not wares)
    castle.foes = [] if wares else [(BY_THE_KEEP[0] + 15, BY_THE_KEEP[1])]
    p = restarted(castle, tmp_path, 1200)
    castle.foes = []
    play(castle, p, castle.now + 300)
    assert castle.torn == [] and p.divided and p.depot() == BY_THE_KEEP and p.yard is None


def test_a_move_she_had_not_begun_is_reckoned_anew_after_a_restart(tmp_path):
    # an enemy near kept her from it. After the restart he is gone, and nothing works from her stockpile yet
    castle = with_ore()
    castle.foes = [(BY_THE_KEEP[0] + 15, BY_THE_KEEP[1])]
    said, places = [], []
    for until in (20, 1000):
        clock, commit = lambda: stand_in.WHEN, lambda: "0123abcd4567"
        journal = run.record.Journal(str(tmp_path), stand_in.GAME, clock, commit, said.append)
        p, _said = playing(castle, journal=journal)
        play(castle, p, until, every=9)
        places.append((p.divided, castle.torn[:]))
        castle.foes = []
    assert places[0] == (True, []) and len(castle.torn) == 1 and opened(castle)


def test_a_look_that_stays_without_an_answer_leaves_the_move_to_her_next_view(monkeypatch):
    castle = with_ore(pace=2)
    for _ in range(74):
        castle.tick()
    p, said = playing(castle)
    lists, asked = p.lists, []

    def silent_once(tick):
        if castle.ordered and not asked:  # the look right behind her first orders
            asked.append(castle.now)
            raise run.hands.NoAnswer("no list")
        return lists(tick)

    monkeypatch.setattr(p, "lists", silent_once)
    play(castle, p, 1000, 74)
    (torn_at, _number) = castle.torn[0]
    assert torn_at > asked[0] + 30 and opened(castle) and not castle.trouble


def test_a_castle_whose_huts_carry_their_wood_into_it_keeps_its_stockpile():
    # taken over under way, no record of it: with 12 huts and nothing else that works from the stockpile
    castle = with_ore()
    for i in range(12):
        at = (HOME[0] - 30 + 4 * (i % 6), HOME[1] + 30 + 4 * (i // 6))
        castle.standing.append([300 + i, TABLE["BT_WOODCUTTERSHUT"]["laufzeit"], *at, 0])
        castle.taken |= square(at, 3)
    p, said = playing(castle)
    play(castle, p, 400)
    assert castle.torn == [] and noted(p, "ground_divided") == [] and p.yard is None


def test_a_stockpile_she_loses_is_built_anew_at_once():
    # the game had offered no place for a further block (that one has to touch one that stands) - of a new one that
    # says nothing. And without a stockpile no wood is bought: it would have nowhere to lie
    castle = with_ore()
    p, said = playing(castle)
    play(castle, p, 600)
    p.no_place.add(PILE_CODE)
    lost, lost_at, told = castle.pile, castle.now, len(said)
    castle.taken -= square(lost, PILE_SIDE)
    castle.pile, castle.wood, castle.queue_of_orders = None, 0, []
    play(castle, p, lost_at + 2 * VIEW_EVERY)
    assert castle.pile == lost and castle.turned_away == 0
    assert any("baut" in line and "ein neues Vorratslager" in line for line in said[told:])


def test_with_no_stockpile_and_no_place_for_a_new_one_she_buys_no_wood():
    castle = with_ore()
    p, said = playing(castle)
    play(castle, p, 600)
    castle.taken -= square(castle.pile, PILE_SIDE)
    castle.pile, castle.wood, castle.queue_of_orders = None, 0, []
    castle.ground[TABLE[PILE_CODE]["mapper"]] = 0  # the map has no room for one any more
    lots = castle.bought
    play(castle, p, 1600)  # from tick 1500 on she wants wood for the next group of her farms
    assert castle.pile is None and castle.gold > 1000
    assert castle.bought == lots and castle.turned_away == 0


def test_she_never_tears_it_down_while_wood_she_has_bought_is_on_its_way():
    castle = with_ore()
    p, said = playing(castle)
    play(castle, p, 1)
    picture = {"goods": {W.WOOD: 0}, "hostile": {}}
    p.move = {"number": 80, "from": BY_THE_KEEP, "torn": None, "gold": [1, 2]}
    p.blocks, p.slots = [(80, 9)], [(0, 0, 0, BY_THE_KEEP)]
    p.bought_at = (0, 1, 75)
    assert not p.moving({"tick": 5}, picture, None)
    assert p.move["torn"] is None and castle.torn == []


def test_a_castle_that_is_under_way_keeps_its_stockpile():
    castle = with_ore()
    castle.standing.append([95, TABLE["BT_QUARRY"]["laufzeit"], STONE[0][0], STONE[0][1], 0])
    p, said = playing(castle)
    play(castle, p, 400)
    assert castle.torn == [] and noted(p, "ground_divided") == [] and p.yard is None


def test_without_an_answer_about_the_free_ground_she_opens_as_before():
    castle = answering("platzkarte", ["[villagestudio]: QUITTUNG 1"])
    p, said = playing(castle)
    play(castle, p, 1000)
    assert castle.asked == 1 and castle.torn == [] and opened(castle) and not castle.trouble
    assert len(noted(p, "ground_unknown")) == 1
    assert sum("Frage nach allen freien Plätzen blieb ohne Antwort" in line for line in said) == 1


def test_a_place_that_is_taken_meanwhile_is_replaced_by_the_nearest_free_one():
    castle = with_ore()
    p, said = playing(castle)
    play(castle, p, 30)
    planned = p.depot_at
    assert castle.pile == BY_THE_KEEP != planned  # ordered away, and not gone yet
    castle.taken.add((planned[0] + 2, planned[1] + 2))
    play(castle, p, 1000)
    assert castle.pile != planned and far(castle.pile, planned) <= 5
    # what is carried into it, and the ground kept around it, follow it
    assert p.depot() == castle.pile and p.yard == run.ground.yard(castle.pile)
    assert opened(castle)


def test_a_stockpile_that_is_gone_before_she_moves_it_is_not_torn_down():
    # with much in it she waits (75 pieces of wood at her first view) - and an enemy takes it away meanwhile
    castle = with_ore()
    for _ in range(300):
        castle.tick()
    p, said = playing(castle)
    play(castle, p, castle.now + 4, every=2)  # she takes her place, and orders with that wood
    assert p.move is not None and castle.wreckers == []
    castle.taken -= square(castle.pile, PILE_SIDE)
    castle.pile, castle.wood = None, 0
    play(castle, p, 1400)
    assert castle.wreckers == [] and castle.pile == p.depot() and castle.pile != BY_THE_KEEP


def test_without_a_stockpile_she_goes_on_asking_for_one():
    # any other building that never comes she leaves for the game month - but without this one nothing goes on
    castle = with_ore(never=range(5))
    castle.taken -= square(castle.pile, PILE_SIDE)
    castle.pile = None
    p, said = playing(castle)
    play(castle, p, 700)  # within the first game month
    assert [kind for _tick, kind, _corner in castle.ordered[:6]] == [PILE] * 6
    assert castle.pile is not None


def test_a_match_loaded_without_any_stockpile_gets_one_first():
    castle = with_ore()
    castle.taken -= square(castle.pile, PILE_SIDE)
    castle.pile = None
    p, said = playing(castle)
    play(castle, p, 1000)
    assert castle.ordered[0][1] == PILE and castle.arrived == START_WOOD
    assert opened(castle)


def test_ground_her_people_cannot_reach_is_no_place_for_it():
    castle = with_ore()
    castle.beyond = set(patch((HOME[0] - 90, HOME[1] + 12), 180, 80))  # a river north of the ore
    p, said = playing(castle)
    play(castle, p, 200)
    assert castle.pile[1] + 2 < HOME[1] + 12


def test_the_ground_around_her_stockpile_and_the_fields_of_her_farms_stay_free_for_them():
    castle = with_ore()
    p, said = playing(castle)
    play(castle, p, 2500)
    kept = [p.yard]
    farms = [(field, SIDE[FARM]) for field in p.fields]
    for _tick, kind, corner in castle.ordered:
        if CODE[kind] not in run.IN_THE_YARD:
            assert run.layout.clear_of_sites(corner, SIDE[kind], kept), CODE[kind]
        if kind != FARM:
            assert run.layout.clear_of_sites(corner, SIDE[kind], farms), CODE[kind]


def test_her_huts_stand_at_the_trees_near_her_stockpile_not_at_those_near_her_keep():
    beside_her_keep = [(HOME[0] - 3, HOME[1] - 12), (HOME[0] + 2, HOME[1] - 12)]
    castle = with_ore()
    castle.forest += beside_her_keep
    p, said = playing(castle)
    play(castle, p, 1000)
    huts = [corner for _t, kind, corner in castle.ordered if CODE[kind] == "BT_WOODCUTTERSHUT"]
    assert len(huts) >= 10 and castle.pile != BY_THE_KEEP
    assert all(min(far(hut, tree) for tree in beside_her_keep) > 8 for hut in huts)


def test_an_inn_and_a_house_keep_off_the_ground_around_her_stockpile_and_a_workshop_does_not():
    castle = with_ore()
    p, said = playing(castle)
    play(castle, p, 60)
    p.table = dict(TABLE, BT_INN={"mapper": 92, "b": 5, "laufzeit": 22, "name": "Schenke"})
    assert p.site("BT_INN") == run.ground.beside_the_yard(p.depot_at, HOME, 5) != HOME
    beside = (p.depot_at[0] + PILE_SIDE + 1, p.depot_at[1])
    for code, may in (("BT_HOVEL", False), ("BT_INN", False), ("BT_FLETCHER", True)):
        p.orders = []
        fits = p.allowed(code)
        assert (fits is None or fits(beside)) == may, code


# --- her granary goes to the fertile ground ---

ORCHARD = ((HOME[0] + 30, HOME[1] - 30), (HOME[0] + 60, HOME[1] + 10))


def test_her_granary_stands_among_her_farms():
    # Daniel 25.12.2026; in his matches of that day the farmers of place 3 walked 21 to 31 tiles
    castle = with_ore(fields=[ORCHARD])
    p, said = playing(castle)
    play(
        castle, p, 1500
    )  # the second group of her farms comes when the trees of the first are ripe
    granary = next(corner for _t, kind, corner in castle.ordered if CODE[kind] == "BT_GRANARY")
    farms = [corner for _t, kind, corner in castle.ordered if kind == FARM]
    assert len(farms) >= 7
    assert all(ORCHARD[0][0] <= x and x + 9 <= ORCHARD[1][0] for x, _y in farms)
    assert sum(far(farm, granary) for farm in farms[:7]) / 7 < 15


def test_nothing_but_an_apple_farm_may_stand_on_the_fields_she_keeps_for_those():
    castle = with_ore(fields=[ORCHARD])
    p, said = playing(castle)
    play(castle, p, 60)
    assert len(p.fields) >= 7
    for code, may in (("BT_HOVEL", False), ("BT_WOODCUTTERSHUT", False), ("BT_APPLEFARM", True)):
        p.orders = []
        fits = p.allowed(code) or (lambda corner: True)
        assert {fits(field) for field in p.fields} == {may}, code


def test_without_fertile_ground_her_granary_is_built_all_the_same():
    castle = with_ore(fields=[])
    p, said = playing(castle)
    play(castle, p, 1000)
    assert castle.stand("BT_GRANARY") == 1 and castle.stand("BT_APPLEFARM") == 0
    assert castle.stand("BT_WOODCUTTERSHUT") >= 10


def test_fertile_ground_at_her_enemys_keep_draws_no_store_of_hers():
    enemy = stand_in.OTHER
    beside_him = ((enemy[0] - 45, enemy[1] - 20), (enemy[0] - 5, enemy[1] + 20))
    castle = with_ore(fields=[beside_him])
    p, said = playing(castle)
    play(castle, p, 600)
    granary = next(corner for _t, kind, corner in castle.ordered if CODE[kind] == "BT_GRANARY")
    assert p.granary_at is None and far(granary, HOME) < far(granary, enemy) / 2
    assert castle.stand("BT_APPLEFARM") == 0
