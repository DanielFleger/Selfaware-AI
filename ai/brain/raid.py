"""SamurAI's raids: which houses of an enemy her slaves light, how many go together, and when it is worth their lives.

Daniel 25.12.2026: "[his words, kept local]" - and of the way there: "[his words, kept local]".

Until 26.12.2026 a slave set off only when no enemy fighter stood within 24 tiles of the house and no shooter reached any
tile of the straight way there. In the first probe of that night nothing was open to her by that rule at 9 of 10 looks:
of the Snakes' 20 to 31 houses 0 or 1, and none with a clear way (belege/2026-12-26_raubzug, warum_nicht.py). So her
slaves stood at her keep. Now she reckons what a raid costs and what it brings:

  danger   (Fear) how likely a slave falls on each tile of his real way, and while he lights the house: from where the
           enemy fighters stand when he sets off, by what became of 12,283 such orders in 51 matches. A slave among
           others is hit less often: with six together each of them falls 0.4 times as often to an archer near by as
           one alone
  worth    (WORTH) what the house costs him, and what burns with it: fire jumps over up to six free tiles (JUMPS)
  plan     (plan) for a squad the best houses that lie close together, each slave the house where he adds most. A second
           slave goes to a house when the first may well not get there
  squads   (Raids) six slaves go together. The six of the start at once; those she recruits gather at her keep until they
           are six. On the way all of them go at one house: sent at six different ones the game leads them six different
           ways, and each is alone. Close to it (STRIKE) each gets a house of his own. The plan is made anew when a goal
           is gone or burns, else every AGAIN ticks. When a house burns its slaves leave the fire for the next one,
           until nobody is left

She goes when that brings more than the slaves are worth who fall on the way. A slave costs five gold.

Nothing here talks to the game: army.py turns the goals into orders (Council), run.py reads the map of ways and hands in
the roads (roads.py).

What is NOT here: assassins, horse archers and fire throwers as raiders; ways around a danger (a road is the one the game
takes); what an enemy does against the raid."""

import math

SQUAD = 6  # source: the six slaves every castle starts with (the default Arabian start troops, Daniel 24.12.2026); so
# many go together. The danger below falls with the root of their number. Not measured in play which size is best
LIGHTS = 150  # source: belege/2026-12-26_raubzug/feuer_zahlen.txt - ticks from a slave's first look at a house until it
# burns: half of 642 houses within 144, three of four within 199
GATHER = 10  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: the houses a squad goes at together
# lie within so many free tiles of the first of them - about as far as slaves still stand "together" for the danger
PAUSE = 400  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks a squad needs between two houses
# besides the way and the lighting. It makes a near house worth more than an equal one far off, and not without limit
SOON = 200  # source: vorhersage_messen.py - for so many ticks a fighter is still about where she saw him; later he may be
# anywhere near by: he runs at the slaves, or has gone on
CELL = 4  # source: own choice SAI 26.12.2026 - tiles: the danger is reckoned once for a square of so many a side
SLAVE_COSTS = (
    5  # source: shc-lexicon recruit_tables.json, gold at the mercenary post in the base game
)

BOW, SLING, BLADE = "bow", "sling", "blade"
FAR = 40  # source: ai/brain/situation.py RANGE - bows shoot 54 tiles, slings 22, fire throwers 11
RISKS = {
    True: {
        BOW: ((20, 0.48, 0.5), (54, 0.11, 0.25)),
        SLING: ((22, 0.40, 1.0),),
        BLADE: ((5, 1.70, 0.5), (10, 0.24, 0.25), (16, 0.09, 0.25)),
    },
    False: {
        BOW: ((20, 0.74, 0.5), (54, 0.033, 0.25)),
        SLING: ((22, 0.40, 1.0),),
        BLADE: ((5, 0.62, 0.5), (10, 0.19, 0.25), (24, 0.03, 0.25), (50, 0.02, 0.25)),
    },
}
# source: belege/2026-12-26_raubzug/vorhersage.txt - 12,283 orders to slaves in 51 matches of 24./25.12.2026, 1,182 fell by
# an enemy. In the first SOON ticks after she looked (True) and later (False), for each kind of fighter: up to how many
# tiles from the slave's way he stood when she looked, how many of 1,000 ticks a lone slave dies in for ONE such fighter,
# and the power of the number of slaves around him by which that is divided (gefahr_nach_gruppe_formel.txt). The slings:
# from that second file, too few of them stood near those ways
OTHERWISE = (
    0.01,
    0.75,
)  # source: vorhersage.txt - what kills slaves where nobody she knows of stands near
FIRE = 1.9  # source: gefahr_nach_gruppe_formel.txt - near a burning house, for each slave, however many there are
HEAT = 2  # source: gefahr_messen.py - up to so many tiles off a house he counted as standing near its fire

JUMPS = (
    (4, 0.77),
    (6, 0.58),
)  # source: feuer_zahlen.txt - with up to so many free tiles between two houses of one owner
# the second burns within 600 ticks: 1,256 of 1,634 and 467 of 798. From seven free tiles on no more often than by chance

CAMP = 55  # source: shc-lexicon buildings_spec.json - the campground before the keep, where his peasants wait. Nobody can
# tear it down or light it, but the fire of a house beside it takes it again and again, as long as the house burns
# (fire_rules.json: it goes out by itself and may burn again at once). Daniel 25.12.2026: "[his words, kept local]". Measured in the two castles
# it happened to (belege/2026-12-26_raubzug/lager_brennt.txt): a peasant dies there 240 times as often, and fewer than
# two waited there instead of 19
CAMP_JUMP = 0.9  # source: belege/2026-12-26_raubzug/lager_sprung.txt - up to six free tiles off: 21 of 22 times
QUICK = (
    1,
    3,
    7,
    30,
    31,
    32,
    33,
)  # source: fire_rules.json - what burns down in about 500 ticks (hovel, huts, farms). All
# other houses burn for 2,000 to 10,000 ticks, and so does the campground beside them
QUICK_SHARE = 0.4  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: how much of the campground's
# worth the short fire of such a house brings

# What a burnt house costs its owner, in gold. No measurement: the price of a new one at the market of the base game (wood
# 4 gold, stone 14) and what it held or would have brought until the new one works, in the order Daniel gave on 25.12.2026
# - "[his words, kept local]". A hovel holds eight of his people. source: own choice SAI 26.12.2026 - Daniel's to decide
WORTH = {
    19: 250,  # granary: 5 wood and all his food
    11: 200,  # armoury: 5 wood and his weapons; without it no European soldiers
    9: 200,  # barracks: 15 stone; the same
    26: 150,  # market: 5 wood; until it stands again he neither buys nor sells
    8: 150,  # mercenary post: 10 wood; no Arabian soldiers
    1: 110,  # hovel: 6 wood, room for eight people
    22: 120,  # inn: 20 wood, 100 gold
    24: 120,  # engineers' guild: 10 wood, 100 gold
    25: 100,  # tunnelers' guild
    12: 120,  # fletcher: 20 wood, 100 gold
    13: 150,  # blacksmith: 20 wood, 200 gold
    14: 100,  # poleturner: 10 wood, 100 gold
    15: 120,  # armourer: 20 wood, 100 gold
    16: 100,  # tanner: 10 wood, 100 gold
    20: 90,  # quarry: 20 wood, three men
    5: 90,  # iron mine: 20 wood
    6: 90,  # pitch rig: 20 wood
    34: 90,  # mill: 20 wood, three men
    17: 60,  # bakery: 10 wood
    18: 60,  # brewery: 10 wood
    30: 75,  # wheat farm: 15 wood, and the grain on the field
    31: 75,  # hop farm: 15 wood, and the hops
    32: 60,  # apple farm: 5 wood, and years until new trees bear
    33: 60,  # dairy farm: 10 wood, and the cows
    28: 100,  # oil smelter: 10 iron, 100 gold
    35: 150,  # stables: 20 wood, 400 gold
    36: 80,  # chapel: 250 gold - his people's faith, not his economy
    37: 100,  # church
    38: 120,  # cathedral
    23: 60,  # apothecary
    7: 25,  # hunter's hut: 5 wood
    3: 25,  # woodcutter's hut: 3 wood
    4: 25,  # ox tether: 5 wood
    CAMP: 300,  # while it burns nobody new comes to him, and whoever waits for work there dies
}
SIDE = {
    **dict.fromkeys((4,), 2),
    **dict.fromkeys((3, 6, 7, 30, 31, 32, 33, 34), 3),
    **dict.fromkeys((1, 5, 11, 12, 13, 14, 15, 16, 17, 18, 19, 28), 4),
    **dict.fromkeys((8, 9, 22, 24, 25, 26), 5),
    **dict.fromkeys((20, 23, 35, 36), 6),
    **{CAMP: 7, 37: 9, 38: 13},
}  # source: ai/brain/ways.py SIDE - tiles a side of the house itself (of a farm: the hut, that is what burns)


class House:
    """A house of an enemy: its number in the game's list, its owner, its type, its corner in the north-west, and whether
    it burns."""

    __slots__ = ("number", "owner", "kind", "corner", "burns", "side")

    def __init__(self, number, owner, kind, corner, burns=False):
        self.number, self.owner, self.kind = number, owner, kind
        self.corner, self.burns, self.side = tuple(corner), burns, SIDE.get(kind, 4)

    @property
    def worth(self):
        return WORTH.get(self.kind, 0)


def houses(table, enemies):
    """{number: House} of everything of these places that burns and is worth a raid, from the game's list of buildings.
    His campground is among them: no goal for a slave, but the fire of a house beside it takes it."""
    at = [table["columns"].index(name) for name in ("number", "owner", "type", "x", "y")]
    fire = table["columns"].index("fire") if "fire" in table["columns"] else None
    found = {}
    for row in table["rows"]:
        number, owner, kind, x, y = (row[i] for i in at)
        if owner in enemies and kind in WORTH:
            found[number] = House(number, owner, kind, (x, y), bool(fire is not None and row[fire]))
    return found


def gap(one, other):
    """The free tiles between two houses; 0 when they touch."""
    between = []
    for axis in (0, 1):
        a, b = one.corner[axis], other.corner[axis]
        between.append(max(b - (a + one.side), a - (b + other.side), 0))
    return max(between)


def jumps(one, other):
    """The chance that the fire of one house takes the other. For the campground: how much of its worth that brings."""
    apart = gap(one, other)
    if one.owner != other.owner or one.kind == CAMP:
        return 0.0
    if other.kind == CAMP:
        near = apart <= JUMPS[-1][0]
        return CAMP_JUMP * (QUICK_SHARE if one.kind in QUICK else 1) if near else 0.0
    return next((chance for free, chance in JUMPS if apart <= free), 0.0)


def ring(house):
    """The tiles around a house, where a slave stands who lights it."""
    x, y, side = *house.corner, house.side
    return [
        (at_x, at_y)
        for at_x in range(x - 1, x + side + 1)
        for at_y in range(y - 1, y + side + 1)
        if not (x <= at_x < x + side and y <= at_y < y + side)
    ]


class Fear:
    """How dangerous a tile is for one slave, by the enemy fighters she sees: `foes` [(tile, reach)] - reach: how far he
    shoots, 0 for one who fights hand to hand. `fires`: houses that burn."""

    def __init__(self, foes, fires=()):
        self.foes = [
            (tile[0], tile[1], BOW if reach >= FAR else SLING if reach else BLADE)
            for tile, reach in foes
        ]
        self.fires = [(house.corner, house.side) for house in fires]
        self.known = {}

    def _parts(self, square, soon):
        """The danger of a square of tiles for a slave alone, by the power of their number it falls with."""
        x, y = (axis * CELL + CELL / 2 for axis in square)
        parts = {}
        for at_x, at_y, kind in self.foes:
            off = math.hypot(at_x - x, at_y - y)
            for within, deaths, power in RISKS[soon][kind]:
                if off <= within:
                    parts[power] = parts.get(power, 0) + deaths
                    break
        return tuple(parts.items())

    def at(self, tile, number, soon=True):
        """The deaths in 1,000 ticks one slave of so many meets on this tile."""
        key = (int(tile[0] // CELL), int(tile[1] // CELL)), soon
        if key not in self.known:
            self.known[key] = self._parts(*key)
        number = max(1, number)
        deaths = OTHERWISE[0] / number ** OTHERWISE[1]
        deaths += sum(each / number**power for power, each in self.known[key])
        return deaths + (FIRE if self.fires and self.beside_fire(tile) else 0)

    def beside_fire(self, tile):
        """Whether a burning house stands so near that its fire reaches a man on this tile (HEAT tiles off)."""
        return any(
            all(at - HEAT <= here < at + side + HEAT for here, at in zip(tile, corner, strict=True))
            for corner, side in self.fires
        )

    def chance(self, road, number, stay=LIGHTS):
        """How likely one slave of `number` comes to the end of the road alive and lives there for `stay` ticks. `road`:
        (tiles, the tick at which he is on each)."""
        deaths, last = 0.0, 0
        for tile, tick in zip(*road, strict=True):
            if tick > last:
                deaths += (tick - last) * self.at(tile, number, tick <= SOON)
                last = tick
        deaths += stay * self.at(road[0][-1], number, last <= SOON)
        return math.exp(-deaths / 1000)


class Plan:
    """What a squad does: `goals` {house number: how many slaves}, `chances` {house number: how likely one of them lights
    it}, `gold` what it is expected to cost the enemy `owner`, `lost` how many of the slaves are expected to fall, `ticks`
    until they are at the house `first`, the one they go at together, `score` gold for each tick."""

    __slots__ = ("goals", "chances", "gold", "lost", "ticks", "score", "owner", "first")

    def __init__(self, goals, chances, gold, lost, ticks, first, owner):
        self.goals, self.chances, self.gold = goals, {nr: chances[nr] for nr in goals}, gold
        self.lost, self.ticks, self.first, self.owner = lost, ticks, first, owner
        self.score = (gold - lost * SLAVE_COSTS) / (ticks + LIGHTS + PAUSE)


class Fires:
    """What burns, reckoned: for every house the chance that it stands - after the fires that burn already, and after each
    slave who is sent."""

    def __init__(self, targets, burning=(), sent=None):
        """`targets`: the houses that can be lit, {number: House}; `burning`: the ones that burn already - their fire
        jumps, too; `sent`: {house number: chance} of those that slaves go at already."""
        self.houses = targets
        self.near = {
            number: [
                (other, chance)
                for other, neighbour in targets.items()
                if other != number and (chance := jumps(house, neighbour))
            ]
            for number, house in targets.items()
        }
        self.unlit = dict.fromkeys(targets, 1.0)  # nobody has lit it
        self.stands = dict.fromkeys(targets, 1.0)  # neither that nor a neighbour's fire
        for house in burning:
            for number, target in targets.items():
                self.stands[number] *= 1 - jumps(house, target)
        for number, chance in (sent or {}).items():
            if number in targets:
                self.send(number, chance)

    def copy(self):
        """The same fires again, to send other slaves."""
        other = Fires.__new__(Fires)
        other.houses, other.near = self.houses, self.near
        other.unlit, other.stands = dict(self.unlit), dict(self.stands)
        return other

    def adds(self, number, chance):
        """What one more slave at this house, who gets there with this chance, is expected to cost the enemy more."""
        gold = self.houses[number].worth * self.stands[number] * chance
        lit, then = 1 - self.unlit[number], 1 - self.unlit[number] * (1 - chance)
        for other, jump in self.near[number]:
            falls = 1 - (1 - then * jump) / (1 - lit * jump)
            gold += self.houses[other].worth * self.stands[other] * falls
        return gold

    def send(self, number, chance):
        lit, then = 1 - self.unlit[number], 1 - self.unlit[number] * (1 - chance)
        self.stands[number] *= 1 - chance
        for other, jump in self.near[number]:
            self.stands[other] *= (1 - then * jump) / (1 - lit * jump)
        self.unlit[number] *= 1 - chance


FIRST = 12  # source: own choice SAI 26.12.2026 - how many houses she tries as the first of a raid, the most promising first


def plan(number, roads, targets, fear, burning=(), sent=None):
    """The best a squad of `number` slaves can do now, or None when nothing is worth it. `roads`: {house number: (tiles,
    when)} from where it stands, of the houses it can get to; `targets`: {number: House} of the ones that do not burn;
    `burning`: the ones that do; `sent`: {house number: chance} of those other slaves go at."""
    there = {nr: house for nr, house in targets.items() if nr in roads and house.kind != CAMP}
    if number < 1 or not there:
        return None
    chances = {nr: fear.chance(roads[nr], number) for nr in there}
    fires = Fires(targets, burning, sent)
    first = sorted(there, key=lambda nr: (-_rate(fires, nr, chances[nr], roads[nr]), nr))[:FIRST]
    best = None
    for start in first:
        found = _together(number, start, there, roads, chances, fires)
        if best is None or found.score > best.score:
            best = found
    return best if best.score > 0 else None


def _rate(fires, number, chance, road):
    return fires.adds(number, chance) / (road[1][-1] + LIGHTS + PAUSE)


def _together(number, start, there, roads, chances, before):
    """The plan of a squad whose first house is `start`: slave by slave to the house where he adds most, out of those that
    lie within GATHER free tiles of the first. `before`: the fires as they are without this squad."""
    fires, middle = before.copy(), there[start]
    near = [nr for nr, house in there.items() if gap(middle, house) <= GATHER]
    goals, gold, lost = {}, 0.0, 0.0
    for turn in range(number):
        goal = start if turn == 0 else max(near, key=lambda nr: (fires.adds(nr, chances[nr]), -nr))
        gold += fires.adds(goal, chances[goal])
        fires.send(goal, chances[goal])
        goals[goal] = goals.get(goal, 0) + 1
        lost += 1 - chances[goal]
    return Plan(goals, chances, gold, lost, roads[start][1][-1], start, middle.owner)


TOGETHER = 20  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: slaves with so few tiles between one
# and the next are one squad. The game leads each of them his own way, past an obstacle one may go left and one right
WAITING = 20  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: so near to her keep slaves without a
# goal wait for the others. The game itself calls the men of a computer's place to within 8 tiles of the keep
PATIENCE = 800  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: a game month. After that they go,
# however few they are
STRIKE = 300  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks before they are at the house they
# go at together, about 30 tiles, the slaves of a squad part
AGAIN = 200  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks after which a squad on its way is
# planned anew, though its goals still stand
CANDIDATES = 40  # source: own choice SAI 26.12.2026 - so many houses, the nearest to the squad, are looked at for a plan. One
# search of the map with the roads to 60 houses takes 80 ms (plan_an_der_partie.py)
FIREPROOF = 2000  # source: shc-lexicon fire_rules.json - ticks for which a house that was put out does not burn again
VAIN = 450  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks a slave stands at a house that does
# not burn before she takes it for one he cannot light. Nine of ten burn within 278 (feuer_zahlen.txt)
PAYS = 20  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: gold a raid has to cost the enemy for each
# slave before she recruits new ones for it
SURVEY = 400  # source: own choice SAI 26.12.2026 - ticks for which she goes by one reckoning of what a new squad would bring


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def middle_of(units, positions):
    """The unit nearest to the middle of a group: it stands on a tile, the middle itself may lie in a wall."""
    middle = [sum(positions[nr][axis] for nr in units) / len(units) for axis in (0, 1)]
    return min(units, key=lambda nr: (math.dist(positions[nr], middle), nr))


class Raids:
    """Her slaves. decide() gives every slave who is to light a house its number; the others wait at her keep.
    It takes these things of the picture: "tick", "positions", "army" ("raiders"), "home" (her keep), "gathers" (the tile
    beside it where they wait),
    "houses" {number: House} of her enemies, "foes" [(tile, reach)] of their fighters, "claimed" {house number: chance}
    that slaves of her other places go at, and "roads", a function: (tile, {number: House}) -> {number: (tiles, when)}."""

    def __init__(self):
        self.goals = {}  # slave -> the house he goes at now: on the way the one all of his squad go at
        self.aims = {}  # slave -> the house he is to light
        self.chances = {}  # slave -> how likely he lights it, as it was reckoned
        self.parts = {}  # slave whose squad still goes together -> the tick at which it is to part
        self.planned = {}  # slave -> the tick his squad was last planned at
        self.there = {}  # slave -> the tick since when he stands at his house
        self.out = set()  # the slaves who have set off from her keep
        self.since = None  # the tick since when slaves wait at her keep
        self.burnt = {}  # house -> the last tick she saw it burn
        self.vain = {}  # house -> until when nobody goes there: a slave stood at it, and it did not burn
        self.known = set()  # the slaves of the picture before
        self.sent = []  # the squads that set off from her keep at this picture: [(units, Plan, {house: kind})]
        self.offered = (
            None  # (the tick, what a new squad would bring: (enemy, gold for each slave), or None)
        )
        # since the start of the match: slaves who set off, slaves lost, houses that burnt while one of hers stood at
        # them and houses their fire took, by kind, and what the plans said they would cost and lose
        self.tally = {"sent": 0, "lost": 0, "lit": {}, "spread": {}, "gold": 0.0, "fall": 0.0}

    def claims(self):
        """{house number: how likely it is lit} by the slaves who go at one: for her other places."""
        left = {}
        for nr, aim in self.aims.items():
            left[aim] = left.get(aim, 1.0) * (1 - self.chances[nr])
        return {goal: 1 - none for goal, none in left.items()}

    def decide(self, s):
        """{slave: house number} of those who go at a house now."""
        slaves, positions, tick = s["army"]["raiders"], s["positions"], s["tick"]
        self.sent = []
        self.tally["lost"] += len(self.known - set(slaves))
        self.known = set(slaves)
        self._look(s)
        waiting = [nr for nr in slaves if self._waits(nr) and self._home(s, nr)]
        if not waiting:
            self.since = None
        elif self.since is None:
            self.since = tick
        due = self._squads([nr for nr in slaves if nr in self.out], positions)
        if len(waiting) >= SQUAD or (waiting and tick - self.since >= PATIENCE):
            due.append(waiting)
        due = [squad for squad in due if self._due(squad, tick)]
        if due:
            # one squad at a view: a plan takes a tenth of a second. The one whose plan is the oldest; those with nothing
            # to do have none
            squad = min(
                due, key=lambda squad: (min(self.planned.get(nr, 0) for nr in squad), squad)
            )
            self._send(s, squad, squad is waiting)
        return dict(self.goals)

    def offer(self, s):
        """What a new squad would bring now: (enemy, gold for each slave), or None when it is not worth its slaves. Reckoned
        anew every SURVEY ticks, from the tile where they gather."""
        if self.offered is None or not 0 <= s["tick"] - self.offered[0] < SURVEY:
            found = self._plan(s, SQUAD, s["gathers"], self.claims())
            worth = found and found.gold / SQUAD
            self.offered = (s["tick"], (found.owner, worth) if found and worth >= PAYS else None)
        return self.offered[1]

    def waits(self, s):
        """How many of her slaves wait for a squad, at her keep or on the way from the post to it."""
        return sum(1 for nr in s["army"]["raiders"] if self._waits(nr))

    def _waits(self, nr):
        return nr not in self.out and nr not in self.goals

    @staticmethod
    def _home(s, nr):
        return apart(s["positions"][nr], s["home"]) <= WAITING

    def _look(self, s):
        """What has become of the houses and of the slaves at them since the picture before."""
        houses, tick = s["houses"], s["tick"]
        new = [nr for nr, house in houses.items() if house.burns and nr not in self.burnt]
        for number in new:
            kind = houses[number].kind
            by_hers = any(
                goal == number
                and nr in s["positions"]
                and self._at(s["positions"][nr], houses[number])
                for nr, goal in self.goals.items()
            )
            near = any(
                jumps(houses[other], houses[number])
                for other in self.burnt
                if other in houses and self.burnt[other][1]
            )
            if by_hers or near:
                part = self.tally["lit" if by_hers else "spread"]
                part[kind] = part.get(kind, 0) + 1
            self.burnt[number] = (tick, by_hers or near)
        self.burnt = {
            nr: (tick if houses[nr].burns else last, hers)
            for nr, (last, hers) in self.burnt.items()
            if nr in houses and (houses[nr].burns or tick - last < FIREPROOF)
        }
        self.vain = {nr: until for nr, until in self.vain.items() if tick < until}
        # who has come home without a goal waits again
        self.out = {
            nr
            for nr in self.out
            if nr in s["army"]["raiders"] and (nr in self.goals or not self._home(s, nr))
        }
        for nr, goal in list(self.goals.items()):
            if nr not in s["positions"] or nr not in s["army"]["raiders"]:
                self._free(nr)
                continue
            house = houses.get(goal)
            if house is None or house.burns or goal in self.vain:
                self._free(nr)
                continue
            if not self._at(s["positions"][nr], house):
                self.there.pop(nr, None)
            elif tick - self.there.setdefault(nr, tick) >= VAIN:
                self.vain[goal] = tick + FIREPROOF
                self._free(nr)

    def _free(self, nr):
        for kept in (self.goals, self.aims, self.chances, self.parts, self.planned, self.there):
            kept.pop(nr, None)

    @staticmethod
    def _at(tile, house):
        """Whether a slave on this tile stands at the house."""
        return all(
            at - 2 <= here <= at + house.side + 1
            for here, at in zip(tile, house.corner, strict=True)
        )

    @staticmethod
    def _squads(units, positions):
        """The units in groups: whoever stands within TOGETHER tiles of another one belongs to him."""
        left, squads = set(units), []
        while left:
            edge = [min(left)]
            left.discard(edge[0])
            squad = []
            while edge:
                here = edge.pop()
                squad.append(here)
                near = [nr for nr in left if apart(positions[nr], positions[here]) <= TOGETHER]
                left.difference_update(near)
                edge += near
            squads.append(sorted(squad))
        return squads

    def _due(self, squad, tick):
        """Whether a squad needs a plan: one of its slaves has nothing to do, it is time to part, or the plan is old. When
        a plan has found nothing for them they are not asked about again before AGAIN ticks."""
        return any(
            nr not in self.planned
            or tick - self.planned[nr] >= AGAIN
            or tick >= self.parts.get(nr, math.inf)
            for nr in squad
            if nr not in self.there or nr in self.parts
        )

    def _plan(self, s, number, start, sent, against=None):
        """The best plan for so many slaves from this tile, beside what is sent already (claims). `against`: the enemy they
        go at already; they turn to another one only when no house of his can be reached any more. Else two squads of
        her places changed enemies on the way as the houses of both went up, and crossed each other's ways."""
        houses = s["houses"]
        burning = [house for house in houses.values() if house.burns]
        targets = {
            nr: house
            for nr, house in houses.items()
            if not house.burns and nr not in self.vain and nr not in self.burnt
        }
        near = sorted(
            (nr for nr, house in targets.items() if house.kind != CAMP),
            key=lambda nr: (apart(targets[nr].corner, start), nr),
        )[:CANDIDATES]
        roads = s["roads"](start, {nr: targets[nr] for nr in near})
        if any(targets[nr].owner == against for nr in roads):
            roads = {nr: road for nr, road in roads.items() if targets[nr].owner == against}
        everybody = dict(s.get("claimed") or {})
        for goal, chance in sent.items():
            everybody[goal] = 1 - (1 - everybody.get(goal, 0.0)) * (1 - chance)
        return plan(number, roads, targets, Fear(s["foes"], burning), burning, everybody)

    def _send(self, s, squad, sets_off):
        """A plan for this squad, and every slave of it his house: the ones who have it already first, then the nearest.
        Who lights a house right now goes on with it."""
        positions, tick, houses = s["positions"], s["tick"], s["houses"]
        busy = [nr for nr in squad if nr in self.there and nr not in self.parts]
        movers = [nr for nr in squad if nr not in busy]
        against = [houses[self.goals[nr]].owner for nr in movers if nr in self.goals]
        had = {nr: self.aims.get(nr) for nr in movers}
        for nr in movers:
            self._free(nr)
            self.planned[nr] = tick
        start = positions[middle_of(movers, positions)]
        found = self._plan(s, len(movers), start, self.claims(), against[0] if against else None)
        if found is None:
            return
        left, together = list(movers), len(movers) > 1 and found.ticks > STRIKE
        for goal, number in sorted(found.goals.items(), key=lambda item: (-item[1], item[0])):
            corner = houses[goal].corner
            left.sort(key=lambda nr: (had[nr] != goal, apart(positions[nr], corner), nr))
            for nr in left[:number]:
                self.aims[nr], self.chances[nr] = goal, found.chances[goal]
                self.goals[nr] = found.first if together else goal
                if together:
                    self.parts[nr] = tick + found.ticks - STRIKE
            left = left[number:]
        if sets_off:
            self.since = None
            self.out.update(movers)
            self.sent.append(
                (sorted(movers), found, {goal: houses[goal].kind for goal in found.goals})
            )
            self.tally["sent"] += len(movers)
            self.tally["gold"] += found.gold
            self.tally["fall"] += found.lost
