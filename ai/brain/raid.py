"""SamurAI's raids: which houses of an enemy her slaves light, how many go together, and when it is worth their lives.

Daniel 25.12.2026: "[his words, kept local]" - and of the way there: "[his words, kept local]".

Until 26.12.2026 a slave set off only when no enemy fighter stood within 24 tiles of the house and no shooter reached any
tile of the straight way there. In the first probe of that night nothing was open to her by that rule at 9 of 10 looks:
of the Snakes' 20 to 31 houses 0 or 1, and none with a clear way (belege/2026-12-26_raubzug, warum_nicht.py). So her
slaves stood at her keep. Now she reckons what a raid costs and what it brings:

  danger   (Fear) what a squad loses on its real way and while it lights the houses, by the enemy fighters who reach it.
           A shooter shoots at one slave at a time and a swordsman strikes one, however many come: so what a squad
           loses depends on them and on the time, not on its size. Six against twenty shooters all fall; of thirty
           half get there
  worth    (WORTH) what the house costs him, and what burns with it: fire jumps over up to six free tiles (JUMPS)
  plan     (plan) for a squad the best houses that lie close together, each slave the house where he adds most. A second
           slave goes to a house when the first may well not get there
  waves    (Raids) the six slaves of the start set off as soon as the game has brought them (tick 400): until tick 2,000
           a computer player has twelve shooters and nobody else, from tick 3,500 on twice as many and swordsmen, too
           (GARRISON). Those she recruits gather at her keep until they are as many as bring the most for each of them
           (offer). On the way all of them go at one house: sent at different ones the game leads them different ways,
           and each is alone. Close to it (STRIKE) each gets a house of his own and keeps it until it burns. On the way
           the plan is made anew every AGAIN ticks. When a house burns its slaves leave the fire for the next one,
           until nobody is left

The first probe of these raids (26.12.2026, 03:30) sent six at a time, whatever stood there: 70 squads, 423 slaves, 20
houses lit (belege/2026-12-26_raubzug, trupps_auswerten.py). Danger was reckoned for each slave alone then, by a number
that falls with the size of the squad. And of 76 slaves who had come to their house the plan, made anew, sent 54 to
another one before it burnt (ankunft_probe4.txt).

She goes when that brings more than the slaves are worth who fall on the way. A slave costs five gold.

Nothing here talks to the game: army.py turns the goals into orders (Council), run.py reads the map of ways and hands in
the roads (roads.py).

What is NOT here: assassins, horse archers and fire throwers as raiders; ways around a danger (a road is the one the game
takes); what an enemy does against the raid."""

import functools
import heapq
import math

SQUAD = 6  # source: the six slaves every castle starts with (the default Arabian start troops, Daniel 24.12.2026)
SIZES = (
    6,
    9,
    12,
    18,
    24,
    36,
    48,
)  # source: own choice SAI 26.12.2026 - the sizes of a wave she reckons with. One peasant
# comes to her fire in 50 ticks at most: 48 slaves are three game months
ENOUGH = 0.8  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: a smaller wave will do when each of its
# slaves brings so much of what one of the best size brings
LIGHTS = 150  # source: belege/2026-12-26_raubzug/feuer_zahlen.txt - ticks from a slave's first look at a house until it
# burns: half of 642 houses within 144, three of four within 199
GATHER = 10  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: the houses a squad goes at together
# lie within so many free tiles of the first of them: whoever shoots at one of its slaves does not shoot at another
WIDE = 30  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: the same for a wave of more than twelve.
# A computer player's castle is about 60 tiles across
PAUSE = 400  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks a squad needs between two houses
# besides the way and the lighting. It makes a near house worth more than an equal one far off, and not without limit
CELL = 4  # source: own choice SAI 26.12.2026 - tiles: the danger is reckoned once for a square of so many a side
SLAVE_COSTS = (
    5  # source: shc-lexicon recruit_tables.json, gold at the mercenary post in the base game
)
LIFE = 40  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: gold - what a slave who comes through is worth
# to her beside that: he goes on to the next house. A wave brings 50 to 90 gold for each slave by her own reckoning, the
# long way there included (plan_v2_platz2.txt). With his price alone the first six of a match went into the middle of
# the castle, where 8 in 100 get to a house, and not at the farms outside (probe 5, 26.12.2026)

BOW, SLING, BLADE = "bow", "sling", "blade"
FAR = 40  # source: ai/brain/situation.py RANGE - bows shoot 54 tiles, slings 22, fire throwers 11
KILLS = {
    BOW: ((42, 0.9), (48, 0.4)),
    SLING: ((22, 1.3),),
    BLADE: ((4, 2.4), (8, 0.8), (12, 0.4), (16, 0.2), (34, 0.03)),
}
# source: belege/2026-12-26_raubzug - for ONE enemy who has slaves of hers within so many tiles, how many of them fall in
# 1,000 ticks. From one look to the next an archer within 42 tiles kills 1.3 to 1.6, one within 48 0.3, a slinger 1.2 to
# 1.9 (feuerkraft.txt); over 150 ticks an archer 0.4 to 0.5, a slinger 1.1 to 1.3 (verlust_im_fenster.txt, probe 4), a
# swordsman as here (78 matches). The first four squads of six in probes 4 and 5 lost all their men within 600 ticks to
# six archers and six slingers (ankunft_probe5.txt). No archer shoots at more than 48 tiles (schuetzen_zustand.txt)
ALONE = 0.02  # source: feuerkraft.txt - deaths in 1,000 ticks for each slave where nobody she knows of is near
FIRE = 1.9  # source: feuerkraft.txt - near a burning house, for each slave, however many there are
GARRISON = {
    True: ((2000, 12), (2500, 18), (3000, 22), (3500, 23)),
    False: (
        (2000, 0),
        (2500, 8),
        (3000, 12),
        (3500, 14),
        (6000, 17),
        (10000, 25),
        (15000, 33),
        (20000, 39),
    ),
}  # source: belege/2026-12-26_raubzug/besatzung_waechst.txt - the shooters (True) and the swordsmen and spearmen (False) of a
# computer player within 60 tiles of his keep, by the tick: the middle one of 54 to 78 castles, all of them Snakes. They
# hardly differ until tick 5,000. What she sees now grows by this until her slaves are there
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
    """A house of an enemy: its number in the game's list, its owner, its type, its corner in the north-west, whether it
    burns, and its health, 0 when that is not known."""

    __slots__ = ("number", "owner", "kind", "corner", "burns", "side", "health")

    def __init__(self, number, owner, kind, corner, burns=False, health=0):
        self.number, self.owner, self.kind = number, owner, kind
        self.corner, self.burns, self.side = tuple(corner), burns, SIDE.get(kind, 4)
        self.health = health

    @property
    def worth(self):
        return WORTH.get(self.kind, 0)


def houses(table, enemies):
    """{number: House} of everything of these places that burns and is worth a raid, from the game's list of buildings.
    His campground is among them: no goal for a slave, but the fire of a house beside it takes it."""
    at = [table["columns"].index(name) for name in ("number", "owner", "type", "x", "y")]
    fire, health = (
        table["columns"].index(name) if name in table["columns"] else None
        for name in ("fire", "health")
    )
    found = {}
    for row in table["rows"]:
        number, owner, kind, x, y = (row[i] for i in at)
        if owner in enemies and kind in WORTH:
            burns = bool(fire is not None and row[fire])
            left = row[health] if health is not None else 0
            if health is not None and left is not None and left <= 0:
                # its last blow has fallen, and it is still in the list for this tick. In probe 14 of 26.12.2026 the strike
                # divided by the blows it still took: none
                continue
            found[number] = House(number, owner, kind, (x, y), burns, left)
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


def garrison(shooters, tick):
    """How many shooters, or how many who fight hand to hand, a computer player has at a tick (GARRISON)."""
    table = GARRISON[shooters]
    before = table[0]
    for after in table:
        if tick <= after[0]:
            share = (tick - before[0]) / (after[0] - before[0]) if after[0] > before[0] else 0
            return before[1] + (after[1] - before[1]) * max(0.0, share)
        before = after
    return before[1]


@functools.lru_cache(maxsize=4096)
def left(tenths, number):
    """The share of `number` slaves who are left when tenths / 10 of them are expected to fall. Some fewer or some more
    fall each time (Poisson), and never more than there are."""
    mean = tenths / 10
    chance, alive = math.exp(-mean), 0.0
    for fallen in range(number):
        alive += (number - fallen) * chance
        chance *= mean / (fallen + 1)
    return min(1.0, alive / number)


class Fear:
    """What slaves lose on a tile, by the enemy fighters she sees: `foes` [(tile, reach)] - reach: how far he shoots, 0 for
    one who fights hand to hand. `fires`: houses that burn. `now` and `then`: the tick of the picture and the one at which
    the slaves are there; what a computer player recruits until then stands at `camps`, the tiles of his campgrounds."""

    def __init__(self, foes, fires=(), now=0, then=0, camps=()):
        self.foes = [
            (tile[0], tile[1], BOW if reach >= FAR else SLING if reach else BLADE)
            for tile, reach in foes
        ]
        self.fires = [(house.corner, house.side) for house in fires]
        self.more = garrison(True, then) / garrison(True, now)  # so many times as many shooters
        self.new = garrison(False, then) - garrison(
            False, now
        )  # so many more swordsmen at each camp
        self.camps = camps
        self.known = {}

    def _kills(self, square):
        """How many slaves of a squad on this square of tiles fall in 1,000 ticks."""
        x, y = (axis * CELL + CELL / 2 for axis in square)
        deaths = 0.0
        for at_x, at_y, kind in self.foes:
            off = math.hypot(at_x - x, at_y - y)
            for within, each in KILLS[kind]:
                if off <= within:
                    deaths += each * (1 if kind == BLADE else self.more)
                    break
        if self.new:
            for camp in self.camps:
                off = math.hypot(camp[0] - x, camp[1] - y)
                each = next((each for within, each in KILLS[BLADE] if off <= within), 0)
                deaths += self.new * each
        return deaths

    def at(self, tile):
        """(the slaves a squad on this tile loses in 1,000 ticks, however many they are; the deaths of each slave beside
        that)."""
        square = int(tile[0] // CELL), int(tile[1] // CELL)
        if square not in self.known:
            self.known[square] = self._kills(square)
        return self.known[square], ALONE + (FIRE if self.fires and self.beside_fire(tile) else 0)

    def beside_fire(self, tile):
        """Whether a burning house stands so near that its fire reaches a man on this tile (HEAT tiles off)."""
        return any(
            all(at - HEAT <= here < at + side + HEAT for here, at in zip(tile, corner, strict=True))
            for corner, side in self.fires
        )

    def losses(self, road, stay=LIGHTS):
        """(slaves a squad loses until it has come to the end of the road and stood there for `stay` ticks, the deaths of
        each slave beside that). `road`: (tiles, the tick at which he is on each)."""
        squad, each, last = 0.0, 0.0, 0
        for tile, tick in zip(*road, strict=True):
            if tick > last:
                here = self.at(tile)
                squad += (tick - last) * here[0]
                each += (tick - last) * here[1]
                last = tick
        here = self.at(road[0][-1])
        return (squad + stay * here[0]) / 1000, (each + stay * here[1]) / 1000


def chance(losses, number):
    """How likely one slave of `number` comes through these losses (Fear.losses)."""
    return left(round(losses[0] * 10), number) * math.exp(-losses[1])


class Plan:
    """What a squad does: `goals` {house number: how many slaves}, `chances` {house number: how likely one of them lights
    it}, `gold` what it is expected to cost the enemy `owner`, `lost` how many of the slaves are expected to fall, `ticks`
    until they are at the house `first`, the one they go at together, `score` gold for each tick: what each slave brings
    by the time it takes him, less what he costs."""

    __slots__ = ("goals", "chances", "gold", "lost", "ticks", "score", "owner", "first")

    def __init__(self, goals, chances, gold, lost, ticks, score, first, owner):
        self.goals, self.chances, self.gold = goals, {nr: chances[nr] for nr in goals}, gold
        self.lost, self.ticks, self.score, self.first, self.owner = lost, ticks, score, first, owner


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
FEWER = 4  # source: own choice SAI 26.12.2026 - the same for a wave of more than twelve: its houses lie WIDE around any of them


def plan(number, roads, targets, fear, burning=(), sent=None):
    """The best a squad of `number` slaves can do now, or None when nothing is worth it. `roads`: {house number: (tiles,
    when)} from where it stands, of the houses it can get to; `targets`: {number: House} of the ones that do not burn;
    `burning`: the ones that do; `sent`: {house number: chance} of those other slaves go at."""
    return plans((number,), roads, targets, fear, burning, sent)[number]


def plans(sizes, roads, targets, fear, burning=(), sent=None, held=()):
    """{size: the best a squad of so many slaves can do now, or None} (plan). `held`: the houses they are on their way to
    already. They keep to them unless something else is STAYS times as good."""
    there = {nr: house for nr, house in targets.items() if nr in roads and house.kind != CAMP}
    if not there:
        return dict.fromkeys(sizes)
    losses = {nr: fear.losses(roads[nr]) for nr in there}
    takes = {nr: roads[nr][1][-1] + LIGHTS + PAUSE for nr in there}  # ticks for each house
    fires = Fires(targets, burning, sent)
    found = {}
    for number in sizes:
        chances = {nr: chance(lost, number) for nr, lost in losses.items()}
        wide = number > 2 * SQUAD
        first = sorted(there, key=lambda nr: (-fires.adds(nr, chances[nr]) / takes[nr], nr))
        best = max(
            (
                _together(number, start, there, takes, chances, fires, WIDE if wide else GATHER)
                for start in first[: FEWER if wide else FIRST]
            ),
            key=lambda plan: plan.score,
        )
        own = {nr: there[nr] for nr in held if nr in there}
        if own and not set(best.goals) <= set(own):
            tries = (
                _together(number, nr, own, takes, chances, fires, math.inf)
                for nr in first
                if nr in own
            )
            same = max(tries, key=lambda plan: plan.score)
            if same.score > 0 and best.score < STAYS * same.score:
                best = same
        found[number] = best if best.score > 0 else None
    return found


def _together(number, start, there, takes, chances, before, within):
    """The plan of a squad whose first house is `start`: slave by slave to the house where he adds most for the time it
    takes him, out of those that lie within so many free tiles of the first. `before`: the fires as they are without this
    squad."""
    fires, middle = before.copy(), there[start]
    # what a slave adds at a house only falls as others are sent: so the house whose number is still the highest after it
    # was reckoned anew is the best, and the others need no reckoning
    heap = [
        (-fires.adds(nr, chances[nr]) / takes[nr], nr)
        for nr, house in there.items()
        if gap(middle, house) <= within
    ]
    heapq.heapify(heap)
    goals, gold, lost, score = {}, 0.0, 0.0, 0.0
    for turn in range(number):
        goal, adds = start, fires.adds(start, chances[start])
        while turn:
            _then, goal = heapq.heappop(heap)
            adds = fires.adds(goal, chances[goal])
            heapq.heappush(heap, (-adds / takes[goal], goal))
            if heap[0][1] == goal:
                break
        fires.send(goal, chances[goal])
        goals[goal] = goals.get(goal, 0) + 1
        gold += adds
        lost += 1 - chances[goal]
        score += (adds - (1 - chances[goal]) * (SLAVE_COSTS + LIFE)) / takes[goal]
    ticks = takes[start] - LIGHTS - PAUSE
    return Plan(goals, chances, gold, lost, ticks, score, start, middle.owner)


TOGETHER = 20  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: slaves with so few tiles between one
# and the next are one squad. The game leads each of them his own way, past an obstacle one may go left and one right
WAITING = 20  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: so near to her keep slaves without a
# goal wait for the others. The game itself calls the men of a computer's place to within 8 tiles of the keep
PATIENCE = 2400  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: three game months - in that time as
# many peasants come to her fire as the biggest wave has slaves. After that they go, however few they are, if it pays
STRIKE = 300  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks before they are at the house they
# go at together, about 30 tiles, the slaves of a squad part
AGAIN = 200  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks after which a squad on its way is
# planned anew, though its goals still stand
CANDIDATES = 40  # source: own choice SAI 26.12.2026 - so many houses of each enemy, the nearest to the squad, are looked at for
# a plan. One search of the map with the roads to 60 houses takes 80 ms (plan_an_der_partie.py)
FIREPROOF = 2000  # source: shc-lexicon fire_rules.json - ticks for which a house that was put out does not burn again
VAIN = 450  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks a slave stands at a house that does
# not burn before she takes it for one he cannot light. Nine of ten burn within 278 (feuer_zahlen.txt)
STAYS = 1.5  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: a new goal has to be so many times as good
# as the one a squad is on its way to before it turns round
LIT_BY = 200  # source: belege/2026-12-26_raubzug/feuer_zahlen.txt - three of four houses burn within 199 ticks of a slave's first
# look at them: one that begins to burn so long after he was there is his
SLAVE_PACE = (
    10  # source: belege/2026-12-26_raubzug, plan_an_der_partie.py - ticks a slave needs for a tile
)
PAYS = 20  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: gold a raid has to cost the enemy for each
# slave before she recruits new ones for it
SURVEY = 400  # source: own choice SAI 26.12.2026 - ticks for which she goes by one reckoning of what a new squad would bring
TRUST = 400  # source: own choice SAI 26.12.2026 - Daniel's to decide: gold - she begins a match as if so much had been promised
# and had come: the plan of one raid (the middle one of 199: 412)
FORGETS = 4000  # source: own choice SAI 26.12.2026 - Daniel's to decide: ticks, five game months, after which half of what she has
# seen of her raids counts: his guards fall and his army leaves, so she tries it again. Replayed over that night's plans 641
# of 2047 slaves would have set off, for 6353 of the 11965 gold that came (glaube_nachgespielt.txt)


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
        self.last = {}  # slave with a goal -> (the tile, the tick) she last saw him at
        # house -> (the tick at which a slave sent to light it was last at it, or fell so near that he may have been, whether
        # she saw him there)
        self.stood = {}
        self.out = set()  # the slaves who have set off from her keep
        self.homeward = (
            set()
        )  # those of them who have given up: they get no new house before they are back
        self.since = None  # the tick since when slaves wait at her keep
        self.burnt = {}  # house -> the last tick she saw it burn
        self.vain = {}  # house -> until when nobody goes there: a slave stood at it, and it did not burn
        self.known = set()  # the slaves of the picture before
        self.sent = []  # the squads that set off at this picture: [(units, Plan, {house: kind} of its goals)]
        self.offered = None  # (the tick, what a wave would bring now: (enemy, gold for each slave, size), or None)
        self.running = []  # [(slaves, gold)] of the raids that are not over yet: who set off, and what their plan promised
        # what the plans of the raids that are over had promised, and what her raids have brought: what is FORGETS ticks ago
        # counts half (believed)
        self.promised, self.brought, self.seen = 0.0, 0.0, None  # the tick they are faded to
        # since the start of the match: slaves who set off, slaves lost, houses that burnt while one of hers stood at
        # them and houses their fire took, by kind, and what the plans said they would cost and lose
        self.tally = {"sent": 0, "lost": 0, "lit": {}, "spread": {}, "gold": 0.0, "fall": 0.0}

    def claims(self):
        """{house number: how likely it is lit} by the slaves who go at one: for her other places."""
        left = {}
        for nr, aim in self.aims.items():
            left[aim] = left.get(aim, 1.0) * (1 - self.chances[nr])
        return {goal: 1 - none for goal, none in left.items()}

    def came(self):
        """What her raids have cost her enemies so far: the worth of the houses that burnt."""
        return sum(
            WORTH.get(kind, 0) * number
            for part in ("lit", "spread")
            for kind, number in self.tally[part].items()
        )

    def believed(self):
        """How much of what a plan promises she believes: as much as has come true of the raids that are over. In six probe
        matches of 26.12.2026 her plans promised 98,204 gold, and houses worth 13,365 burnt, for 1,716 slaves who fell; until
        the last ticks she sent one squad after the other by them (verbrannt_gegen_gezaehlt.txt)."""
        return min(1.0, (self.brought + TRUST) / (self.promised + TRUST))

    def decide(self, s):
        """{slave: house number} of those who go at a house now."""
        slaves, positions, tick = s["army"]["raiders"], s["positions"], s["tick"]
        self.sent = []
        self.tally["lost"] += len(self.known - set(slaves))
        self.known = set(slaves)
        if self.seen is None:
            # she has come into a match with slaves in the field already: whoever stands nearer to a house of an enemy than
            # to her keep is on a raid. They were sent home from beside his granary (the eleventh checker's R13, 26.12.2026)
            self.out |= {
                nr
                for nr in slaves
                if any(
                    apart(house.corner, positions[nr]) < apart(s["home"], positions[nr])
                    for house in s["houses"].values()
                )
            }
        self._look(s)
        waiting = [nr for nr in slaves if self._waits(nr) and self._home(s, nr)]
        if not waiting:
            self.since = None
        elif self.since is None:
            self.since = tick
        due = self._squads(
            [nr for nr in slaves if nr in self.out and nr not in self.homeward], positions
        )
        if waiting:
            size = self._size(s)
            if len(waiting) >= size or tick - self.since >= PATIENCE:
                # no more than that: the more go, the less there is to do for each of them
                waiting = waiting[:size]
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
        """What a new wave would bring now: (enemy, gold for each slave, how many slaves), or None when no size of it is
        worth its slaves. Out of SIZES the smallest that brings for each slave nearly what the best one brings (ENOUGH).
        Reckoned anew every SURVEY ticks, from the tile where they gather."""
        if self.offered is None or not 0 <= s["tick"] - self.offered[0] < SURVEY:
            worth = {
                size: (self._gain(found) / size, found.owner)
                for size, found in self._plans(s, SIZES, s["gathers"], self.claims()).items()
                if found
            }
            best = max((gold for gold, _owner in worth.values()), default=0)
            size = min((n for n, (gold, _) in worth.items() if gold >= ENOUGH * best), default=0)
            offer = (worth[size][1], worth[size][0], size) if best >= PAYS else None
            self.offered = (s["tick"], offer)
        return self.offered[1]

    def _size(self, s):
        """How many slaves have to wait before they set off: as many as the wave she reckoned with. When none is worth it,
        as many as she has from the start - then their own plan decides."""
        offer = self.offer(s)
        return offer[2] if offer else SQUAD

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
        fades = 0.5 ** (max(0, tick - (self.seen or tick)) / FORGETS)
        self.promised, self.brought, self.seen = self.promised * fades, self.brought * fades, tick
        self._visit(s)
        new = [nr for nr, house in houses.items() if house.burns and nr not in self.burnt]
        for number in new:
            kind = houses[number].kind
            near = any(
                jumps(houses[other], houses[number])
                for other in self.burnt
                if other in houses and self.burnt[other][1]
            )
            stood = number in self.stood
            if stood or near:
                # who fell on his way to it beside a fire of hers: that one has jumped, as far as she can tell
                part = self.tally[
                    "lit" if stood and (self.stood[number][1] or not near) else "spread"
                ]
                part[kind] = part.get(kind, 0) + 1
                self.brought += WORTH.get(kind, 0)
            self.burnt[number] = (tick, stood or near)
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
        self.homeward &= self.out
        # a raid is over when nobody of it is out any more: fallen, or home again
        over = [raid for raid in self.running if not raid[0] & self.out]
        self.running = [raid for raid in self.running if raid[0] & self.out]
        self.promised += sum(gold for _units, gold in over)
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

    def _visit(self, s):
        """At which houses her slaves have been. Most of them fall at the house they light: who is gone since her last look
        may have been there when he was near enough to it. Counted only while he still stood there, the houses that burnt
        were 1,880 and 2,135 gold in two probe matches of 26.12.2026, and she knew of 895 and 1,110 (the eleventh
        checker's R3)."""
        houses, tick = s["houses"], s["tick"]
        self.stood = {nr: at for nr, at in self.stood.items() if 0 <= tick - at[0] <= LIT_BY}
        self.last = {nr: seen for nr, seen in self.last.items() if nr in self.goals}
        for nr, goal in self.goals.items():
            here = s["positions"].get(nr) if nr in s["army"]["raiders"] else None
            if here is not None:
                self.last[nr] = here, tick
            if goal in houses and nr in self.last:
                tile, since = self.last[nr]
                if self._at(tile, houses[goal], max(0, tick - since) // SLAVE_PACE):
                    seen = self._at(tile, houses[goal]) or self.stood.get(goal, (0, False))[1]
                    self.stood[goal] = tick, seen

    def _free(self, nr):
        for kept in (self.goals, self.aims, self.chances, self.parts, self.planned, self.there):
            kept.pop(nr, None)

    @staticmethod
    def _at(tile, house, more=0):
        """Whether a slave on this tile stands at the house, or can have got there with so many tiles more."""
        return all(
            at - 2 - more <= here <= at + house.side + 1 + more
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

    def _loose(self, squad):
        """Those of a squad who can be given another house: who has none, and who still goes together with the others. Who
        has parted from them keeps his until it burns or is gone. In the first probe (26.12.2026, tick 11684) six slaves
        at work on an apple farm were sent to the one beside it, and from there back again: they lit neither."""
        return [nr for nr in squad if nr not in self.goals or nr in self.parts]

    def _due(self, squad, tick):
        """Whether a squad needs a plan: one of its slaves has nothing to do, it is time to part, or the plan is old. When
        a plan has found nothing for them they are not asked about again before AGAIN ticks."""
        return any(
            nr not in self.planned
            or tick - self.planned[nr] >= AGAIN
            or tick >= self.parts.get(nr, math.inf)
            for nr in self._loose(squad)
        )

    def _plan(self, s, number, start, sent, against=None, held=()):
        return self._plans(s, (number,), start, sent, against, held)[number]

    def _plans(self, s, sizes, start, sent, against=None, held=()):
        """{size: the best plan for so many slaves from this tile, or None}, beside what is sent already (claims).
        `against`: the enemy they go at already; they turn to another one only when no house of his can be reached any
        more. Else two squads of her places changed enemies on the way as the houses of both went up, and crossed each
        other's ways. `held`: the houses they go at already (plans)."""
        houses, tick = s["houses"], s["tick"]
        burning = [house for house in houses.values() if house.burns]
        targets = {
            nr: house
            for nr, house in houses.items()
            if not house.burns and nr not in self.vain and nr not in self.burnt
        }
        owners = {house.owner for house in targets.values() if house.kind != CAMP}
        roads = {}
        for owner in sorted(owners, key=lambda owner: (owner != against, owner)):
            if roads and against in owners:
                break
            his = (nr for nr, h in targets.items() if h.owner == owner and h.kind != CAMP)
            near = sorted(
                his, key=lambda nr: (nr not in held, apart(targets[nr].corner, start), nr)
            )[:CANDIDATES]
            roads.update(s["roads"](start, {nr: targets[nr] for nr in near}))
        everybody = dict(s.get("claimed") or {})
        for goal, chance in sent.items():
            everybody[goal] = 1 - (1 - everybody.get(goal, 0.0)) * (1 - chance)
        there = tick + min((when[-1] for _tiles, when in roads.values()), default=0)
        camps = [house.corner for house in houses.values() if house.kind == CAMP]
        fear = Fear(s["foes"], burning, tick, there, camps)
        return plans(sizes, roads, targets, fear, burning, everybody, held)

    def _send(self, s, squad, sets_off):
        """A plan for the loose ones of this squad, and each of them his house: the ones who have it already first, then
        the nearest. Who is on his way goes on to the house he has as long as that stands, unless another one is much
        better, and who gives up goes home for good. In a probe match of 26.12.2026 13 slaves were sent at five houses in
        turn and home in between, every few hundred ticks before his shooters, until all of them had fallen and nothing
        burnt (the eleventh checker's R2)."""
        positions, tick, houses = s["positions"], s["tick"], s["houses"]
        movers = self._loose(squad)
        against = [houses[self.goals[nr]].owner for nr in squad if nr in self.goals]
        had = {nr: self.aims.get(nr) for nr in movers}
        kept = {nr: (self.goals.get(nr), self.chances.get(nr), self.parts.get(nr)) for nr in movers}
        for nr in movers:
            self._free(nr)
            self.planned[nr] = tick
        start = positions[middle_of(movers, positions)]
        enemy = against[0] if against else None
        held = {aim for aim in had.values() if aim in houses}
        found = self._plan(s, len(movers), start, self.claims(), enemy, held)
        if sets_off and (found is None or not self._pays(found, len(movers))):
            return
        if found is None:
            for nr in movers:
                if had[nr] in held:
                    self.aims[nr] = had[nr]
                    self.goals[nr], self.chances[nr], part = kept[nr]
                    if part is not None:
                        self.parts[nr] = part
                else:
                    self.homeward.add(nr)
            return
        rest, together = list(movers), len(movers) > 1 and found.ticks > STRIKE
        for goal, number in sorted(found.goals.items(), key=lambda item: (-item[1], item[0])):
            corner = houses[goal].corner
            rest.sort(key=lambda nr: (had[nr] != goal, apart(positions[nr], corner), nr))
            for nr in rest[:number]:
                self.aims[nr], self.chances[nr] = goal, found.chances[goal]
                self.goals[nr] = found.first if together else goal
                if together:
                    self.parts[nr] = tick + found.ticks - STRIKE
            rest = rest[number:]
        if sets_off:
            self.sent.append(
                (sorted(movers), found, {goal: houses[goal].kind for goal in found.goals})
            )
            self.tally["sent"] += len(movers)
            self.tally["gold"] += found.gold
            self.tally["fall"] += found.lost
            self.out.update(movers)
            self.running.append((set(movers), found.gold))
            self.since = None

    def _gain(self, found):
        """What this plan brings, as far as she believes it, less the price of the slaves who fall."""
        return found.gold * self.believed() - found.lost * SLAVE_COSTS

    def _pays(self, found, number):
        return self._gain(found) >= PAYS * number
