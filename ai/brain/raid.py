"""SamurAI's raids: which houses of an enemy her slaves light, how many go together, on which ways, and when it is worth their
lives.

What Daniel asked for on 25. and 26.12.2026: slaves as raiders from the start on; no waiting for a goal that nobody guards, men
may be sacrificed for what brings more; a reckoning that is right, about the ways there, too, and about who shoots at them on
it; the way on which they are under fire least; and that they do not trickle in.

What was wrong until 26.12.2026. In 14 records of seven matches 1,076 slaves set off in 109 raids, about 950 of them fell, and
104 houses burnt (nachspiel_sklaven.txt). 748 fell before any of them had come to a house, 642 by arrows
(sklaven_wo_sie_fallen.txt): each went the shortest way, wherever his shooters stood, and they were 15 tiles apart when they
set off and 28 under fire (sklaven_auseinander.txt). Danger was a number for the whole squad, as if the others drew the fire
wherever they were.

What she reckons with now (belege/2026-12-26_raubzug):

  danger   (Fear) who shoots at a slave, by the free line from every shooter to every tile, and how often he hits at that
           distance; who fights hand to hand; and fires. A shooter shoots at one slave at a time and one arrow kills him. So
           what a squad loses goes by how many shooters see one of them, and for how long, not by how many they are
  way      the one on which a squad loses least, the time it takes in the reckoning. All of them go one way: with the best one
           for each house 18 slaves went around a castle on both sides, 180 tiles apart
  groups   (Wave) near the end of the way they part, each group to its own house. From there on a group is alone: only while a
           shooter sees the others, too, and they are nearer to him, they draw his fire
  worth    (WORTH) what a house costs him, and what burns with it: fire jumps over up to nine free tiles (JUMPS)
  plan     (_together) slaves are added to the house where they bring most for each of them, until all have one. A second one
           goes to a house when the first may well not get there

What a raid does:

  set off  (Raids) the six slaves of the start as soon as the game has brought them (tick 400): until tick 2,000 a computer
           player has twelve shooters and nobody else, from tick 3,500 on twice as many and swordsmen, too (garrison.py). Those
           she recruits wait at her keep until they are as many as bring the most for each of them (offer)
  gather   at the last tile of the way that nobody hits they wait for each other. There the plan is made anew, and then all of
           them go in at once
  light    each goes from station to station to the side of his house where he is hit least, and lights it from there. He keeps
           his house until it burns. Then he leaves the fire for the next one, until nobody is left

She goes when that brings more than the slaves are worth who fall. A slave costs five gold.

The first raid of the six she begins with brought 64 gold in the 24 matches of 26. and 27.12.2026 and cost five slaves of six
(startraub.py). It is planned when his twelve shooters still stand as they were set down: on the way 3.6 slaves are hit instead
of the 1.2 she reckons with (startraub_warum.txt). Tried in the replay and left out, because it brought nothing: to look again
on the march and turn round when it no longer pays; to reckon with the shooters he will have when they are at the farthest of
the houses (35 to 37 gold a slave in all 109 raids, 34 as it is).

In a replay of all 109 raids 65 of 100 slaves fall instead of 84, 349 houses burn instead of 273, and each who falls has cost
the enemy 62 gold instead of 37 - the mean of three runs each; at tempo 90 it is 52 (nachspiel_sklaven.txt). The code before
played the raids of probes 12 to 15: there as many fall in the replay as in the matches, 329 and 328 of 413, but it burns 56
houses where the matches had 44, and dearer ones, 8,000 gold instead of 4,600 (nachspiel_sklaven_je_probe.txt). So it says how the
two ways compare, not how much a match will bring: that is not measured yet.

Nothing here talks to the game: army.py turns the goals into orders (Council), run.py reads the map of ways and hands in the
picture of who shoots where (cover.Scene).

What is NOT here: horse archers and fire throwers as raiders; what an enemy does against the raid; soldiers of his who are out
in the field when a raid is planned - she sees them only when the slaves come near them (cover.Scene)."""

import functools
import importlib.util
import itertools
import math
import os


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


book = _beside("book")
cover = _beside("cover")
garrison = _beside("garrison")
march = _beside("march")
ways = cover.ways

SQUAD = 6  # source: the six slaves every castle starts with (the default Arabian start troops, Daniel 24.12.2026)
# The sizes of a wave she reckons with. One peasant comes to her fire in 50 ticks at most: 48 slaves are three game months.
# source: own choice SAI 26.12.2026
SIZES = (6, 9, 12, 18, 24, 36, 48)
ENOUGH = 0.8  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: a smaller wave will do when each of its
# slaves brings so much of what one of the best size brings
LIGHTS = 150  # source: belege/2026-12-26_raubzug/feuer_zahlen.txt - ticks from a slave's first look at a house until it
# burns: half of 642 houses within 144, three of four within 199
WIDE = 30  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: the houses of one plan lie within so many
# free tiles of its first one. A computer player's castle is about 60 tiles across
SLAVE_PACE = 12  # source: belege/2026-12-26_raubzug/tempo_je_feld.txt - ticks a slave on the march needs for a tile: 12.2 in
# 35,979 stretches of 30 records, straight and diagonal alike
SLAVE_COSTS = (
    5  # source: shc-lexicon recruit_tables.json, gold at the mercenary post in the base game
)
LIFE = 40  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: gold - what a slave who comes through is worth
# to her beside that: he goes on to the next house. A wave brings 50 to 90 gold for each slave by her own reckoning, the
# long way there included (plan_v2_platz2.txt). With his price alone the first six of a match went into the middle of
# the castle, where 8 in 100 get to a house, and not at the farms outside (probe 5, 26.12.2026)

# How many slaves ONE enemy kills in 1,000 ticks, by the tiles to the nearest of them he has a free line to, however many
# they are. source: belege/2026-12-26_raubzug/sklaven_treffer_nach_entfernung.txt, 14 records of seven matches. With these
# numbers a replay of the raids of probes 12 to 15 comes to 326 fallen of 413, in the matches there were 328
BOW = ((20, 1.8), (35, 1.12), (40, 0.63), (55, 0.28))
SHOTS = {
    **dict.fromkeys(
        (22, 23, 70, 74), BOW
    ),  # crossbowmen and horse archers: not measured, as archers
    72: ((6, 2.44), (12, 1.34), (23, 0.6)),  # slingers
    76: (
        (12, 5.0),
    ),  # source: own choice SAI 26.12.2026 - a fire thrower: his fire takes all who stand near
}
# source: belege/2026-12-26_raubzug/verlust_im_fenster.txt - for one who fights hand to hand, how many slaves within so many
# tiles of him fall in 1,000 ticks (78 matches)
BLADES = ((4, 2.4), (8, 0.8), (12, 0.4), (16, 0.2), (34, 0.03))
ALONE = 0.02  # source: feuerkraft.txt - deaths in 1,000 ticks for each slave where nobody she knows of is near
FIRE = 1.9  # source: feuerkraft.txt - near a burning house, for each slave, however many there are
HEAT = 2  # source: gefahr_messen.py - up to so many tiles off a house he counted as standing near its fire
HEATED = 40  # source: own choice SAI 26.12.2026 - so many tiles of a way are looked at for fires, the last ones
SLAVE = 71  # source: ai/brain/situation.py, the unit table
PRICE = 0.3  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: slaves 1,000 ticks are worth: for more of
# them she sends them a longer way
SPARED = 0.1  # source: own choice SAI 26.12.2026 - so much of what the way costs them may fall before they gather
CHECKED = 3  # source: own choice SAI 26.12.2026 - so many tiles beside a house are looked at exactly, the best ones first
STRIDE = 5  # source: own choice SAI 26.12.2026 - tiles: a wave is reckoned in steps of so many
PARTING = 50  # source: own choice SAI 26.12.2026 - tiles before the end of its road from which on a squad may part, and so far
# around that end the ways of its parts are looked for

# How likely the fire of a house reaches another one of the same owner before it is out, by the free tiles between them. A
# house begins to throw embers when it has burnt for 400 ticks: a hut, a farm or a hovel is ashes after 500 (True), the
# others burn on until somebody puts them out, 1,000 ticks in the mean for three of four of them, 6,000 for the rest
# (False). source: belege/2026-12-26_raubzug/feuersprung_je_takt.txt - 53 matches; until 26.12.2026 she reckoned with 0.77
# up to four and 0.58 up to six free tiles for all of them
JUMPS = {
    True: ((1, 0.59), (4, 0.42), (6, 0.17)),
    False: ((1, 0.74), (4, 0.66), (6, 0.52), (9, 0.31)),
}
CAMP = 55  # source: shc-lexicon buildings_spec.json - the campground before the keep, where his peasants wait. Nobody can
# tear it down or light it, but the fire of a house beside it takes it again and again, as long as the house burns
# (fire_rules.json: it goes out by itself and may burn again at once). While it burns he is all but beaten, as Daniel said on
# 25.12.2026: every peasant who comes to him burns. Measured in the two castles it happened to (lager_brennt.txt): a peasant
# dies there 240 times as often, and fewer than two waited there instead of 19
# The same for the campground. source: the same file
CAMP_JUMPS = {
    True: ((1, 0.85), (4, 0.25), (6, 0.19)),
    False: ((1, 0.83), (4, 0.63), (6, 0.59), (9, 0.26)),
}
# What burns down in about 500 ticks (hovel, huts, farms). All other houses burn for 2,000 to 10,000 ticks, and so does the
# campground beside them. source: fire_rules.json
QUICK = (1, 3, 7, 30, 31, 32, 33)
QUICK_SHARE = 0.4  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: how much of the campground's
# worth the short fire of such a house brings

# What a burnt house costs its owner, in gold. No measurement: the price of a new one at the market of the base game (wood 4 gold,
# stone 14) and what it held or would have brought until the new one works, in the order Daniel gave on 25.12.2026: granary,
# armoury, market and what trains soldiers first, for without them there is neither an economy nor a new man; then his
# workshops and mines, and the hovels. A hovel holds eight of his people. source: own choice SAI 26.12.2026 - Daniel's to decide.
# What keeps him from raising soldiers is measured, though (belege/2026-12-26_raubzug, was_haelt_rekrutieren_auf.txt, 32 castles of
# Snakes): the soldiers who did not come until it stood again, at most for the time in which a house pays for itself
# (aims.PAYS_BACK), at what they would have cost him:
#     barracks        none of 16 came back; in 2,000 ticks no archer or spearman instead of 1.7                290 gold
#     armoury         5 of 13 after 3,790 ticks; 0.3 of them instead of 1.9                                    200
#     market          12 of 21 after 1,125 ticks; 0.05 instead of 1.4, for he buys their weapons there         115, and his trade
#     mercenary post  4 of 16 after 6,803 ticks; no slave or slinger instead of 2.2, but these cost him 8       90
WORTH = {
    19: 250,  # granary: 5 wood and all his food
    11: 200,  # armoury: 5 wood and his weapons; without it no European soldiers
    9: 290,  # barracks: 15 stone; no archers and spearmen any more
    26: 150,  # market: 5 wood; until it stands again he neither buys nor sells
    8: 90,  # mercenary post: 10 wood; no Arabian soldiers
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
# Barracks, armoury and market keep the same soldiers from coming, his archers and spearmen: so much of their worth is that, and
# when more than one of them falls it counts once, at the most of them. source: the measurement above
RECRUITS = {9: 290, 11: 200, 26: 115}
# What a post or barracks is worth to who goes at the houses themselves: the soldiers who came to a computer lord through it for each tick
# it stood, at what they cost him, for the time in which a man of hers has to bring back his price (aims.PAYS_BACK). While they were
# gone one soldier came in 308,750 ticks, and hardly any lord built them anew: whoever has none raises nobody any more, whatever gold he has.
# Measured on his soldiers, so nothing is taken off for what he feels (felt). Until 30.12.2026 a post was 90 gold: she went at
# the lord first, and Nizar had raised 35 to 38 men by the time his post fell
TRAINS = {8: 1097, 9: 2378}  # source: belege/2026-12-30_partie-probe/lager_wert.txt
# A new peasant comes to a castle only while fewer people live there than it has room for (processPeasantSpawnAndDespawnCycle,
# 0x0045B4A0), and without a free peasant a computer lord raises nobody, whatever gold he has (aiRecruitUnits, 0x004D3AE0). So his
# last hovel is his soldiers, and without a market he buys no wood for the next one. Measured on a Saladin in four matches of
# 01.01.2027: 13.3 new soldiers in 1,000 ticks with two hovels or more and a market, 2.5 without a hovel, 0.8 without either. His
# next hovel came after 1,523 ticks with a market and after 4,533 without one. At 75 gold a soldier that is the worth of all his
# hovels together while his market stands, of them when it has fallen, and of the market when they fall, too. The second and the
# third come from a single match.
# source: belege/2026-12-31_augen/huetten_und_zuwachs.txt
HOVEL, MARKET = 1, 26
ROOM, ROOM_ALONE, WOOD = 1230, 4250, 2820
# A granary counts at its whole worth, too, whatever a computer lord feels of his other houses: all his food burns with it
WHOLE = {19}  # source: the owner's word of 30.12.2026, more weight for it than until then; not measured
# What a burning house takes with it besides, in gold: whoever stands near. In 17 matches 216 houses of Snakes burnt, and within 8
# tiles of them 236 peasants and 85 soldiers fell at whom nobody struck; farther off hardly any does. source:
# belege/2026-12-26_raubzug/feuer_an_soldaten.txt and verbrannte_haeuser.txt. The soldiers at what they had cost him are 12 gold a
# house. A peasant is a soldier he does not raise, 28 gold: from tick 4,000 on a Snake has none without work at 60 to 90 of 100
# looks (freie_bauern_der_gegner.txt).
PEOPLE = 40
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
    burns, and its health, 0 when that is not known. `part`: so much of its worth its owner feels when it is gone (felt)."""

    __slots__ = ("number", "owner", "kind", "corner", "burns", "side", "health", "part", "holds")

    def __init__(self, number, owner, kind, corner, burns=False, health=0):
        self.number, self.owner, self.kind = number, owner, kind
        self.corner, self.burns, self.side = tuple(corner), burns, SIDE.get(kind, 4)
        self.health, self.part = health, 1.0
        self.holds = 0.0  # the soldiers a computer lord does not raise without it, in gold (hold_up)

    def felt(self, part):
        """The same house for whom its owner feels only this part of its worth (aims.felt)."""
        house = House(self.number, self.owner, self.kind, self.corner, self.burns, self.health)
        house.part, house.holds = part, self.holds
        return house

    @property
    def worth(self):
        return self.part * WORTH.get(self.kind, 0)

    @property
    def razed(self):
        """What it is worth to tear it down: for what trains his soldiers those who do not come any more (TRAINS), and all of a
        granary (WHOLE). What his people live in counts so only for a computer lord (`part` below 1): on others it is not measured."""
        whole = WORTH[self.kind] if self.kind in WHOLE else 0
        holds = self.holds if self.part < 1 else 0
        return max(self.worth, whole, holds, TRAINS.get(self.kind, 0))

    @property
    def same(self):
        """How much of that the other houses of RECRUITS bring as well."""
        return self.part * RECRUITS.get(self.kind, 0)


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
    hold_up(found.values())
    return found


def hold_up(houses):
    """What each hovel and market holds up of its owner's soldiers when it falls (House.holds). Only the last hovel does, and the market
    only when they fall with it: so each of them brings an equal part of what all of them bring."""
    hovels, markets = {}, {}
    for house in houses:
        if house.kind in (HOVEL, MARKET):
            his = hovels if house.kind == HOVEL else markets
            his.setdefault(house.owner, []).append(house)
    for owner, his in hovels.items():
        for house in his:
            house.holds = (ROOM if owner in markets else ROOM_ALONE) / len(his)
    for owner, his in markets.items():
        for house in his:
            house.holds = WOOD / (len(hovels.get(owner, ())) + len(his))


def gap(one, other):
    """The free tiles between two houses; 0 when they touch."""
    between = []
    for axis in (0, 1):
        a, b = one.corner[axis], other.corner[axis]
        between.append(max(b - (a + one.side), a - (b + other.side), 0))
    return max(between)


def jumps(one, other):
    """The chance that the fire of one house takes the other. For the campground: how much of its worth that brings."""
    if one.owner != other.owner or one.kind == CAMP:
        return 0.0
    apart, quick = gap(one, other), one.kind in QUICK
    table = (CAMP_JUMPS if other.kind == CAMP else JUMPS)[quick]
    share = QUICK_SHARE if other.kind == CAMP and quick else 1
    return share * next((chance for free, chance in table if apart <= free), 0.0)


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


@functools.lru_cache(maxsize=4096)
def comes(tenths, alive, number):
    """How likely one of `number` slaves at least lights the house: tenths / 10 of them are expected to be hit, and each of the
    others comes through what else there is with the chance alive / 100."""
    mean, falls = tenths / 10, 1 - alive / 100
    chance, found = math.exp(-mean), 0.0
    for hit in range(number):
        found += chance * (1 - falls ** (number - hit))
        chance *= mean / (hit + 1)
    return min(1.0, found)


def camps_of(s):
    """[(the tile of his campground, None as long as she does not see one, who he is)] of every enemy, for Fear: `s["rulers"]` names
    the computer lords by place."""
    camps = {enemy: None for enemy in s.get("enemies", ())}
    houses = (s.get("houses") or {}).values()
    camps |= {house.owner: house.corner for house in houses if house.kind == CAMP}
    return [(tile, (s.get("rulers") or {}).get(enemy)) for enemy, tile in sorted(camps.items())]


class Fear:
    """What slaves lose on their way at one picture: `scene` (cover.Scene) says which shooter sees which tile, `foes` [(tile,
    reach)] who fights hand to hand (reach 0). `fires`: houses that burn. `now` and `then`: the tick of the picture and
    the one at which the slaves are there; what a computer player recruits until then stands at `camps`: [(the tile of
    his campground, who he is - the number the game gives this lord, None for a human player)]."""

    def __init__(self, scene, foes=(), fires=(), now=0, then=0, camps=()):
        self.scene, self.map = scene, scene.map
        self.fires = [(house.corner, house.side) for house in fires]
        # so many times as many shooters: one number for the castles of all of them
        shoot = sum(garrison.at(lord, True, now) for _, lord in camps)
        more = 1 + sum(garrison.comes(lord, True, now, then) for _, lord in camps) / max(1, shoot)
        near = [(tile, BLADES) for tile, reach in foes if not reach]
        for tile, lord in camps:  # and those who fight hand to hand stand at his camp
            new = garrison.comes(lord, False, now, then) if tile else 0
            if new:
                near.append((tile, tuple((off, new * rate) for off, rate in BLADES)))
        self.plain = cover.Plain(scene, SHOTS, near, more)
        self.known, self.steps = {}, {}
        self.falls = self.plain.falls

    def at(self, tile):
        """(the slaves a squad on this tile loses in 1,000 ticks, however many they are; the deaths of each slave beside
        that)."""
        beside = self.fires and self.beside_fire(tile)
        return self.falls[ways.cell(tile)], ALONE + (FIRE if beside else 0)

    def beside_fire(self, tile):
        """Whether a burning house stands so near that its fire reaches a man on this tile (HEAT tiles off)."""
        return any(
            all(at - HEAT <= here < at + side + HEAT for here, at in zip(tile, corner, strict=True))
            for corner, side in self.fires
        )

    def losses(self, road):
        """(slaves a squad loses until it has come to the end of the road and lit a house there, the deaths of each slave beside
        that). `road`: (tiles, the tick at which he is on each)."""
        tiles, when = road
        squad = SLAVE_PACE * sum(self.falls[ways.cell(tile)] for tile in tiles[1:])
        here = self.at(tiles[-1])
        return (squad + LIGHTS * here[0]) / 1000, self.alone(road) + LIGHTS * here[1] / 1000

    def alone(self, road):
        """The deaths of each slave on this way by fires and by what nobody sees coming."""
        tiles, when = road
        # the fires stand in his castle: only the end of the way can lead by one
        near = sum(map(self.beside_fire, tiles[-HEATED:])) if self.fires else 0
        return (when[-1] * ALONE + FIRE * SLAVE_PACE * near) / 1000

    def roads(self, start, houses, within=None):
        """{number: (tiles, the tick at which a slave is on each)} to these houses {number: House}, each on the way on which a
        squad loses least until the house burns. A house no way leads to is left out. `within`: only ways that lead no more
        than so many tiles from the start."""
        start = self.map.footing(tuple(start), next(iter(houses.values())).corner, SLAVE)
        rings = {number: cover.sides(house, self.map) for number, house in houses.items()}
        tree = self.plain.tree(start, PRICE, SLAVE_PACE, list(rings.values()), within)
        return self._ends(tree, rings, 1)

    def step(self, tile, stays=False):
        """What happens to a group on this tile in STRIDE tiles' time: ({shooter: (tiles to him, how many of them he hits)},
        how many those who fight hand to hand kill). `stays`: they stand there and light a house."""
        if (tile, stays) not in self.steps:
            cell, ticks = ways.cell(tile), STRIDE * SLAVE_PACE / 1000
            shots = self.plain.shots(cell, stays)
            shots = {nr: (off, ticks * rate) for nr, (off, rate) in shots.items()}
            self.steps[tile, stays] = shots, ticks * self.plain.hands.get(cell, 0.0)
        return self.steps[tile, stays]

    def stay(self, tile):
        """How many of a squad fall in 1,000 ticks where it lights a house."""
        shots, hands = self.step(tile, True)
        return (sum(hit for _off, hit in shots.values()) + hands) * 1000 / STRIDE / SLAVE_PACE

    def beside(self, road, houses):
        """The same to houses near the end of a road, for some of a squad that goes this road: with the others until it costs
        least to part from them. Each of them on the way that is the best for him alone, and 18 slaves went around his
        castle on both sides, 180 tiles apart, all of them under fire for a thousand ticks."""
        tiles = road[0]
        rings = {number: cover.sides(house, self.map) for number, house in houses.items()}
        place = {tile: number for number, tile in enumerate(tiles)}
        goals = list(rings.values())
        tree = self.plain.branches(tiles[-PARTING:], PRICE, SLAVE_PACE, goals, PARTING)
        found = {}
        for number, (way, _when) in self._ends(tree, rings, CHECKED).items():
            way = tiles[: place[way[0]]] + way
            found[number] = way, [SLAVE_PACE * step for step in range(len(way))]
        return found

    def _ends(self, tree, rings, checked):
        """The way to each house out of a tree: to the tile beside it where the way and the lighting together cost least. So many
        of the best ones, `checked`, are looked at by the game's own line."""
        found = {}
        for number, tiles in rings.items():
            costs = {
                tile: cost + LIGHTS * self.falls[ways.cell(tile)]
                for tile in tiles
                if (cost := tree.cost(tile)) is not None
            }
            best = sorted(costs, key=lambda tile: (costs[tile], tile))[:checked]
            if checked > 1:
                best.sort(key=lambda tile: (tree.cost(tile) + LIGHTS * self.stay(tile), tile))
            if best:
                way = tree.way(best[0])
                found[number] = way, [SLAVE_PACE * step for step in range(len(way))]
        return found

    def meet(self, road, starts=()):
        """The place in this road where a squad waits until all of it is there: the last tile nobody hits before the way leads
        under fire. 0 when they are under fire already, or never. They all stand on that one tile. `starts`: where they are now. Nobody
        is to be hit more on his own way there than on the road: who comes from another side may walk along the edge of the fire.
        Until 30.12.2026 the tiles around the place had to be free of fire instead: against one castle they waited 29 tiles
        farther off than they had to, in the open and not behind his wall (belege/2026-12-30_sklaven-deckung)."""
        tiles = road[0]
        lost = self.plain.lost(tiles, SLAVE_PACE)
        if not lost[-1]:
            return 0
        spare = SPARED * lost[-1]
        before = itertools.takewhile(lambda number: lost[number] <= spare, range(len(tiles)))
        free = [number for number in before if not self.falls[ways.cell(tiles[number])]]
        others = {tuple(start) for start in starts} - {tuple(tiles[0])}

        def comes(start, number):
            way = self._way(start, self.stations(tiles[: number + 1], len(tiles))[0])
            return not way or self.plain.lost(way.tiles, SLAVE_PACE)[-1] <= lost[number]

        there = (n for n in reversed(free) if all(comes(start, n) for start in others))
        return next(there, 0)

    def stations(self, tiles, stage):
        """The tiles of a way at which they hear where to go on to (cover.stations). `stage`: the longest stretch tried."""
        falls = self.falls

        def costs(way):
            return sum(PRICE + falls[ways.cell(tile)] for tile in way[1:])

        return cover.stations(self._way, tiles, costs, stage)

    def _way(self, one, other):
        """The game's own way from one tile to another: asked once for each two, for the ways of a squad begin alike."""
        if (one, other) not in self.known:
            self.known[one, other] = self.scene.way(SLAVE, one, other)
        return self.known[one, other]


def chance(losses, number):
    """How likely one slave of `number` comes through these losses (Fear.losses)."""
    return left(round(losses[0] * 10), number) * math.exp(-losses[1])


class Plan:
    """What a squad does: `goals` {house number: how many slaves}, `chances` {house number: how likely one of them lights
    it}, `gold` what it is expected to cost the enemy `owner`, `lost` how many of the slaves are expected to fall, `ticks`
    until they are at the house `first`, the one they go at together, `score` gold for each tick: what each slave brings
    by the time it takes him, less what he costs."""

    __slots__ = ("goals", "chances", "gold", "lost", "ticks", "score", "owner", "first", "roads")

    def __init__(self, goals, chances, gold, lost, ticks, score, first, owner, roads):
        self.goals, self.chances, self.gold = goals, {nr: chances[nr] for nr in goals}, gold
        self.lost, self.ticks, self.score, self.first, self.owner = lost, ticks, score, first, owner
        self.roads = {nr: roads[nr] for nr in {first, *goals}}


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
        gold = (self.houses[number].worth + PEOPLE) * self.stands[number] * chance
        lit, then = 1 - self.unlit[number], 1 - self.unlit[number] * (1 - chance)
        for other, jump in self.near[number]:
            falls = 1 - (1 - then * jump) / (1 - lit * jump)
            gold += (self.houses[other].worth + PEOPLE) * self.stands[other] * falls
        return gold

    def send(self, number, chance):
        lit, then = 1 - self.unlit[number], 1 - self.unlit[number] * (1 - chance)
        self.stands[number] *= 1 - chance
        for other, jump in self.near[number]:
            self.stands[other] *= (1 - then * jump) / (1 - lit * jump)
        self.unlit[number] *= 1 - chance


FIRST = 4  # source: own choice SAI 26.12.2026 - how many houses she tries as the first of a raid, the most promising first
OTHERS = 12  # source: own choice SAI 26.12.2026 - so many houses near the first one are looked at besides, the nearest
AT_ONCE = (
    1,
    2,
    4,
    8,
)  # source: own choice SAI 26.12.2026 - so many slaves more she tries at a house: one alone may bring
# nothing where four get through
SURE = 0.999  # source: own choice SAI 26.12.2026 - no house is surer to be lit than this
TIME = 10  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: gold a thousand ticks of a slave are worth


class Wave:
    """A squad that goes into a castle: all of them along one road, near its end in groups, each to its own house. What becomes
    of each group is reckoned step by step: every shooter shoots at the nearest slave he has a free line to, and at one
    at a time. So the others draw his fire only while he sees them, too: a squad that splits up over the castle is hit
    in every part of it. Until 26.12.2026 she reckoned as if all shared what each of them met: of 14 who got into a
    castle eight were to come through, and all of them fell for two huts (belege/2026-12-26_raubzug)."""

    def __init__(self, fear, first, road, others):
        """`first`: the house at the end of this road; `others` {house: (tiles, when)}: the roads that part from it."""
        self.fear, tiles = fear, road[0]
        begin = max(0, len(tiles) - 1 - PARTING)
        falls = sum(fear.falls[ways.cell(tile)] for tile in tiles[1 : begin + 1])
        self.common = SLAVE_PACE * falls / 1000
        self.main = self._steps(tiles[begin:])
        # house -> (the step at which its group leaves the road, its own steps from there on), None for the first one
        self.parts = {first: (len(self.main), [])}
        self.alive = {first: self._alive(road)}
        for house, other in others.items():
            way = other[0]
            pairs = enumerate(zip(tiles, way, strict=False))
            parts = next((at for at, (one, other_) in pairs if one != other_), len(tiles))
            left = max(0, parts - begin) // STRIDE
            self.parts[house] = left, self._steps(way[begin:])[left:]
            self.alive[house] = self._alive(other)
        self.main_falls = [
            sum(hit for _, hit in shots.values()) + hands for shots, hands in self.main
        ]

    def _alive(self, road):
        """How likely a slave falls neither by a fire nor by something nobody saw coming until his house burns."""
        return math.exp(-self.fear.alone(road) - LIGHTS * self.fear.at(road[0][-1])[1] / 1000)

    def _steps(self, tiles):
        """What happens on a way and while they light the house at its end (Fear.step)."""
        way = [tiles[min(i + STRIDE // 2, len(tiles) - 1)] for i in range(0, len(tiles), STRIDE)]
        lights = [self.fear.step(tiles[-1], True)] * round(LIGHTS / STRIDE / SLAVE_PACE)
        return [self.fear.step(tile) for tile in way] + lights

    def aims(self, men, hits):
        """[{shooter: (tiles to him, how many he hits, house)}] step by step: whom each of them shoots at when so many go to each
        house. `house` None: at those who are still on the common road. `hits` {house: how many of its group are hit}
        gets filled. A group of which nobody is left draws no fire any more; what would have hit it still counts for
        itself, for that says how likely it is that somebody is left."""
        longest = max(left + len(steps) for left, steps in map(self.parts.get, men))
        found = []
        for step in range(longest):
            body = [house for house in men if step < self.parts[house][0]]
            here, gone = [], []
            if body:
                some = any(hits[house] < men[house] for house in body)
                (here if some else gone).append((None, self.main[step]))
            for house, number in men.items():
                left, steps = self.parts[house]
                if left <= step < left + len(steps):
                    (here if hits[house] < number else gone).append((house, steps[step - left]))
            aims, fell = {}, {}
            for house, (shots, hands) in here:
                fell[house] = hands
                for shooter, (off, hit) in shots.items():
                    if shooter not in aims or off < aims[shooter][0]:
                        aims[shooter] = off, hit, house
            for _off, hit, house in aims.values():
                fell[house] += hit
            for house, (shots, hands) in gone:
                fell[house] = hands + sum(
                    hit for nr, (off, hit) in shots.items() if nr not in aims or off < aims[nr][0]
                )
            if body:
                every = sum(men[house] for house in body)
                aims[None] = every, fell[None]
                for house in body:
                    hits[house] += fell[None] * men[house] / every
            for house in fell.keys() - {None}:
                hits[house] += fell[house]
            found.append(aims)
        return found

    def more(self, number, house, sent, aims, sizes):
        """[how many of a group are hit until the house burns] for these sizes of it, out of a squad of so many. `aims`: as it is
        with those who are given out already, `sent` of them to this house."""
        left, steps = self.parts[house]
        own = 0.0
        for step, (shots, hands) in enumerate(steps, left):
            taken = aims[step] if step < len(aims) else {}
            own += hands
            for shooter, (off, hit) in shots.items():
                other = taken.get(shooter)
                if other is None or other[2] == house or off < other[0]:
                    own += hit
        body = [
            aims[step][None]
            if step < len(aims) and None in aims[step]
            else (sent, self.main_falls[step])
            for step in range(left)
        ]
        return [
            self.common * size / number
            + own
            + sum(falls * size / (every - sent + size) for every, falls in body)
            for size in sizes
        ]


def plans(sizes, roads, targets, fear, burning=(), sent=None, looked=None):
    """(size, the best a squad of so many slaves can do now or None without a house to go to), one size after the other. Its
    score is below zero when it costs her more than it brings. `roads`:
    {house number: (tiles, when)} from where it stands, of the houses it can get to; `targets`: {number: House} of the
    ones that do not burn; `burning`: the ones that do; `sent`: {house number: chance} of those other slaves go at. `looked`: a list that
    gets every plan that was made, the ones that are not the best, too."""
    there = {nr: house for nr, house in targets.items() if nr in roads}
    if not there:
        yield from ((size, None) for size in sizes)
        return
    alone = {nr: fear.losses(roads[nr]) for nr in there}
    fires, waves = Fires(targets, burning, sent), {}
    for number in sizes:
        most = {}
        for nr in there:
            comes = chance(alone[nr], number)
            most[nr] = (
                fires.adds(nr, comes)
                - (1 - comes) * (SLAVE_COSTS + LIFE)
                - TIME * roads[nr][1][-1] / 1000
            )
        best = None
        for first in sorted(there, key=lambda nr: (-most[nr], nr))[:FIRST]:
            if first not in waves:
                near = sorted((gap(there[first], house), nr) for nr, house in there.items())
                near = {nr: there[nr] for off, nr in near[: OTHERS + 1] if off <= WIDE}
                others = fear.beside(roads[first], {first: there[first], **near})
                road = others.pop(first, roads[first])
                waves[first] = road, others, Wave(fear, first, road, others)
            one = _together(number, first, there[first].owner, *waves[first], fires)
            if looked is not None:
                looked.append(one)
            if best is None or one.score > best.score:
                best = one
        yield number, best


def _together(number, first, owner, road, others, wave, before):
    """The plan of a squad whose first house is `first`: some slaves more, again and again, to the house where they add most
    for each of them. `before`: the fires as they are without this squad."""
    price = SLAVE_COSTS + LIFE
    men, hits, aims, fires, chances = {}, {}, [], before.copy(), {}
    rest = number
    while rest:
        best = None
        for house in wave.parts:
            sent, before_ = men.get(house, 0), chances.get(house, 0.0)
            tries = [more for more in AT_ONCE if more <= rest]
            falls = sent * (1 - left(round(10 * hits[house]), sent)) if sent else 0.0
            sizes = [sent + more for more in tries]
            would = wave.more(number, house, sent, aims, sizes)
            for more, size, hit in zip(tries, sizes, would, strict=True):
                tenths = round(10 * hit)
                then = min(SURE, comes(tenths, round(100 * wave.alive[house]), size))
                more_ = 1 - (1 - then) / (1 - before_)
                adds = fires.adds(house, more_) if then > before_ else 0.0
                adds -= (size * (1 - left(tenths, size)) - falls) * price
                if best is None or (adds / more, -more) > best[:2]:
                    best = adds / more, -more, house, then
        _gain, more, house, then = best
        if then > chances.get(house, 0.0):
            fires.send(house, 1 - (1 - then) / (1 - chances.get(house, 0.0)))
            chances[house] = then
        men[house] = men.get(house, 0) - more
        rest += more
        hits = {house: wave.common * sent / number for house, sent in men.items()}
        aims = wave.aims(men, hits)
    fires, gold, lost, chances = before.copy(), 0.0, 0.0, {}
    for house, hit in hits.items():
        tenths = round(10 * hit)
        chances[house] = min(SURE, comes(tenths, round(100 * wave.alive[house]), men[house]))
        lost += men[house] * (1 - left(tenths, men[house]) * wave.alive[house])
        gold += fires.adds(house, chances[house])
        fires.send(house, chances[house])
    ticks = road[1][-1]
    score = gold - lost * price - number * TIME * ticks / 1000
    roads = {first: road, **others}
    return Plan(men, chances, gold, lost, ticks, score, first, owner, roads)


TOGETHER = 20  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: slaves with so few tiles between one
# and the next are one squad. The game leads each of them his own way, past an obstacle one may go left and one right
WAITING = 20  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: so near to her keep slaves without a
# goal wait for the others. The game itself calls the men of a computer's place to within 8 tiles of the keep
PATIENCE = 2400  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: three game months - in that time as
# many peasants come to her fire as the biggest wave has slaves. After that they go, however few they are, if it pays
APPROACH = 20  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: a way that leads out of fire for so many
# tiles or more is a march: at its last tile out of fire they wait for each other, and then all of them go in at once.
# In seven matches they were 15 tiles apart when they set off and 28 under fire (sklaven_auseinander.txt)
WAITS = 300  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks the first of them waits there for the
# others: 25 tiles behind him are 300 ticks
AGAIN = 200  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks after which slaves in his castle for
# whom nothing was worth it ask again
BEYOND = 30  # source: own choice SAI 26.12.2026 - so many tiles farther off than the farthest house a way to it may lead
CANDIDATES = 40  # source: own choice SAI 26.12.2026 - so many houses of each enemy, the nearest to the squad, are looked at for
# a plan. One search of the map with the roads to 60 houses takes 80 ms (plan_an_der_partie.py)
FIREPROOF = 2000  # source: shc-lexicon fire_rules.json - ticks for which a house that was put out does not burn again
VAIN = 450  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks a slave stands at a house that does
# not burn before she takes it for one he cannot light. Nine of ten burn within 278 (feuer_zahlen.txt)
LIT_BY = 200  # source: belege/2026-12-26_raubzug/feuer_zahlen.txt - three of four houses burn within 199 ticks of a slave's first
# look at them: one that begins to burn so long after he was there is his
# So near to the tile where they gather counts as there. source: own choice SAI 26.12.2026; with 3 tiles, or when all of them have
# to be there, no fewer fall (belege/2026-12-26_raubzug/nachspiel_sammeln.txt)
THERE = 8
AHEAD = 6  # source: own choice SAI 26.12.2026 - who is so near to his station hears the next one, so that he does not stop
# there: a look every 40 ticks and an order on its way for 18 are six tiles
AHEAD_AT_MOST = (
    12  # source: strike.py - the same when the game runs faster and the looks lie farther apart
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
    beside it where they wait), "idle",
    "houses" {number: House} of her enemies, "foes" [(tile, reach)] of their fighters, "claimed" {house number: chance}
    that slaves of her other places go at, and "scene", a function that gives a cover.Scene of this picture."""

    def __init__(self):
        self.goals = {}  # slave -> the house he is to light
        self.chances = {}  # slave -> how likely he lights it, as it was reckoned
        self.path = {}  # slave -> the stations left on his way there
        self.marches = []  # the squads (march.March) on their way to where they gather before they go in
        # slave -> the tile he goes to now; who has a goal and none goes at his house
        self.tiles = {}
        self.looked, self.ahead = (
            None,
            AHEAD,
        )  # the tick of the last picture, and so near a station counts as reached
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
        # the squads that set off at this picture: [(units, Plan, {house: kind} of its goals, the tile where they gather)]
        self.sent = []
        self.weighed = []  # the houses she looked at for a squad at this picture, each with the way there (book.Weighed)
        self.offered = None  # (the tick, what a wave would bring now: (enemy, gold for each slave, size), or None)
        self.survey = None  # the reckoning of the next one while it is under way (_survey)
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
        for nr, goal in self.goals.items():
            left[goal] = left.get(goal, 1.0) * (1 - self.chances[nr])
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

    def orders(self, s):
        """{slave: (verb, what or where, reason, enemy)} of everybody who is on a raid."""
        goals, found = self.decide(s), {}
        for squad in self.marches:
            found.update(
                (nr, ("move", self.tiles[nr], "raid_gathers", squad.enemy)) for nr in squad.units
            )
        for nr, goal in goals.items():
            if nr in found:
                continue
            owner = s["houses"][goal].owner
            if nr in self.tiles:
                found[nr] = "move", self.tiles[nr], "raid_covers", owner
            else:
                found[nr] = "burn", goal, "raid_pays", owner
        return found

    def decide(self, s):
        """{slave: house number} of those who are to light one. Whoever has a tile in `tiles` goes there first."""
        slaves, tick = s["army"]["raiders"], s["tick"]
        gap_ = tick - self.looked if self.looked is not None else 0
        self.ahead = min(AHEAD_AT_MOST, max(AHEAD, math.ceil(gap_ / SLAVE_PACE) + 1))
        self.sent, self.weighed, self.looked = [], [], tick
        self.tally["lost"] += len(self.known - set(slaves))
        self.known = set(slaves)
        if self.seen is None:
            # she has come into a match with slaves in the field already: whoever stands nearer to a house of an enemy than
            # to her keep is on a raid. They were sent home from beside his granary (the eleventh checker's R13, 26.12.2026)
            positions, home = s["positions"], s["home"]
            self.out |= {
                nr
                for nr in slaves
                if any(
                    apart(house.corner, positions[nr]) < apart(home, positions[nr])
                    for house in s["houses"].values()
                )
            }
        self._look(s)
        if (
            s.get("scene") is not None
        ):  # without the map everybody goes on with what he was told last
            self._plan_one(s)
        self._lead(s)
        return dict(self.goals)

    def _plan_one(self, s):
        """A plan for one squad, for it takes a tenth of a second or two. First for one that stands before his castle with
        everybody there, else for the one whose plan is the oldest. Those who wait at her keep are a squad when they are
        enough."""
        there = next((squad for squad in self.marches if self._gathered(s, squad)), None)
        if there:
            self.marches.remove(there)
            self._free_all(there.units)
            self._send(s, there.units, False, there.enemy)
            return
        slaves, positions, tick = s["army"]["raiders"], s["positions"], s["tick"]
        marching = {nr for squad in self.marches for nr in squad.units}
        loose = [nr for nr in slaves if nr in self.out - self.homeward - marching]
        due = [squad for squad in self._squads(loose, positions) if self._due(squad, tick)]
        waiting = [nr for nr in slaves if self._waits(nr) and self._home(s, nr)]
        if not waiting:
            self.since = None
        elif self.since is None:
            self.since = tick
        if waiting:
            size = self._size(s)
            if size and (len(waiting) >= size or tick - self.since >= PATIENCE):
                # no more than that: the more go, the less there is to do for each of them
                waiting = waiting[:size]
                if self._due(waiting, tick):
                    due.append(waiting)
        if due:
            squad = min(
                due, key=lambda squad: (min(self.planned.get(nr, 0) for nr in squad), squad)
            )
            self._send(s, squad, squad is waiting)

    @staticmethod
    def _gathered(s, squad):
        together = squad.on_one_tile(s["positions"], squad.units, set(s.get("idle") or ()))
        nobody = all(apart(s["positions"][nr], squad.gather) > 1 for nr in squad.units)
        return together or nobody and squad.late(s["tick"], WAITS, SLAVE_PACE)

    def _lead(self, s):
        """Where each of them goes now: from station to station, and then at his house."""
        positions, idle, self.tiles = s["positions"], set(s.get("idle") or ()), {}
        for squad in self.marches:
            found = squad.stations(positions, squad.units, self.ahead)
            self.tiles.update((nr, tile) for tile, men in found.items() for nr in men)
        for nr, way in self.path.items():
            while len(way) > 1 and apart(positions[nr], way[0]) <= self.ahead:
                del way[0]
            house = s["houses"].get(self.goals.get(nr))
            if way and house and march.comes_to(positions[nr], way, house, nr in idle, self.ahead):
                way.clear()
            if way:
                self.tiles[nr] = way[0]

    def offer(self, s):
        """What a new wave would bring now: (enemy, gold for each slave, how many slaves), or None when no size of it is
        worth its slaves. Out of SIZES the smallest that brings for each slave nearly what the best one brings (ENOUGH).
        Reckoned anew every SURVEY ticks, from the tile where they gather, and only a part of it at each look: all of it
        takes up to a second, and so long she would see nothing. Until it is done the one before counts."""
        if s.get("scene") is None:  # a look without the map
            return self.offered[1] if self.offered else None
        if self.survey is None:
            if self.offered is not None and 0 <= s["tick"] - self.offered[0] < SURVEY:
                return self.offered[1]
            self.survey = self._survey(s)
        if next(self.survey, False) is False:
            self.survey = None
        return self.offered[1] if self.offered else None

    def _survey(self, s):
        """The reckoning of offer(), one part of it after the other."""
        found, _fear = self._plans(s, SIZES, s["gathers"], self.claims())
        yield
        best, worth = 0.0, {}
        for size, plan in found:
            gold = self._gain(plan) / size if plan and plan.score > 0 else 0.0
            if gold:
                worth[size] = gold, plan.owner
            if gold < ENOUGH * best:
                break  # the more there are, the less each of them brings from here on
            best = max(best, gold)
            yield
        size = min((n for n, (gold, _) in worth.items() if gold >= ENOUGH * best), default=0)
        offer = (worth[size][1], worth[size][0], size) if best >= PAYS else None
        self.offered = (s["tick"], offer)

    def _size(self, s):
        """How many slaves have to wait before they set off: as many as the wave she reckoned with. When none is worth it,
        as many as she has from the start - then their own plan decides. None: she has not reckoned yet."""
        offer = self.offer(s)
        return None if self.offered is None else offer[2] if offer else SQUAD

    def waits(self, s):
        """How many of her slaves wait for a squad, at her keep or on the way from the post to it."""
        return len(self.waiting(s))

    def waiting(self, s):
        """Her slaves who have no raid, wherever they stand."""
        return sorted(nr for nr in s["army"]["raiders"] if self._waits(nr))

    def at_home(self, s):
        """Her slaves who stand at her keep and have no raid, the longest there first."""
        return sorted(nr for nr in s["army"]["raiders"] if self._waits(nr) and self._home(s, nr))

    def _waits(self, nr):
        return nr not in self.out and nr not in self.goals

    @staticmethod
    def _home(s, nr):
        return nr in s.get("posted", ()) or apart(s["positions"][nr], s["home"]) <= WAITING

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
        for squad in self.marches:
            squad.units = [nr for nr in squad.units if nr in s["army"]["raiders"]]
        self.marches = [squad for squad in self.marches if squad.units]
        marching = {nr for squad in self.marches for nr in squad.units}
        # who has come home without a goal waits again
        self.out = {
            nr
            for nr in self.out
            if nr in s["army"]["raiders"]
            and (nr in self.goals or nr in marching or not self._home(s, nr))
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
            if nr in marching or not self._at(s["positions"][nr], house):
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
            here = s["positions"].get(nr)
            if here is not None:
                self.last[nr] = here, tick
            if goal in houses and nr in self.last:
                tile, since = self.last[nr]
                if self._at(tile, houses[goal], max(0, tick - since) // SLAVE_PACE):
                    seen = self._at(tile, houses[goal]) or self.stood.get(goal, (0, False))[1]
                    self.stood[goal] = tick, seen

    def _free(self, nr):
        for kept in (self.goals, self.chances, self.path, self.planned, self.there):
            kept.pop(nr, None)

    def _free_all(self, units):
        for nr in units:
            self._free(nr)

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
        """Those of a squad who need a house. Who has one keeps it until it burns or is gone. In the first probe (26.12.2026,
        tick 11684) six slaves at work on an apple farm were sent to the one beside it, and from there back again: they
        lit neither."""
        return [nr for nr in squad if nr not in self.goals]

    def _due(self, squad, tick):
        """Whether a squad needs a plan: one of its slaves has nothing to do. When a plan has found nothing for them they are
        not asked about again before AGAIN ticks."""
        return any(
            nr not in self.planned or tick - self.planned[nr] >= AGAIN for nr in self._loose(squad)
        )

    def _plans(self, s, sizes, start, sent, against=None, looked=None):
        """((size, the best plan for so many slaves from this tile, or None) one by one, what they lose on their ways: a Fear),
        beside what is sent already (claims). `against`: the enemy they go at already; they turn to another one only when
        no house of his can be reached any more. Else two squads of her places changed enemies on the way as the houses of
        both went up, and crossed each other's ways. `looked`: as for plans()."""
        houses, tick = s["houses"], s["tick"]
        burning = [house for house in houses.values() if house.burns]
        targets = {
            nr: house
            for nr, house in houses.items()
            if not house.burns and nr not in self.vain and nr not in self.burnt
        }
        goals = {nr: house for nr, house in targets.items() if house.kind != CAMP}
        everybody = dict(s.get("claimed") or {})
        for goal, chance in sent.items():
            everybody[goal] = 1 - (1 - everybody.get(goal, 0.0)) * (1 - chance)
        camps = camps_of(s)
        near = {}
        for owner in {house.owner for house in goals.values()}:
            his = [nr for nr, house in goals.items() if house.owner == owner]
            his.sort(key=lambda nr: (apart(goals[nr].corner, start), nr))
            near[owner] = {nr: goals[nr] for nr in his[:CANDIDATES]}
        ticks = min(
            (apart(goals[nr].corner, start) for his in near.values() for nr in his), default=0
        )
        fear = Fear(s["scene"](), s["foes"], burning, tick, tick + SLAVE_PACE * ticks, camps)
        roads = {}
        for one in dict.fromkeys((against, None)):  # his houses first, then everybody's
            asked = {
                nr: h
                for owner, his in near.items()
                if one in (None, owner)
                for nr, h in his.items()
            }
            if asked and not roads:
                # who is in his castle already needs no way around the whole map
                far = max(apart(house.corner, start) for house in asked.values()) + BEYOND
                roads = fear.roads(start, asked, far) or fear.roads(start, asked)
        return plans(sizes, roads, targets, fear, burning, everybody, looked), fear

    def _send(self, s, squad, sets_off, goes_in=None):
        """A plan for the loose ones of this squad: each of them his house and his way there. When the way leads out of fire for a
        while they march to the last tile nobody hits first, and gather there; `goes_in`: they have, against him. Who gives up goes home
        for good - out of his castle only when the way home costs less than what is left to do there: arrows fly there, too. In a probe match of 26.12.2026 13 slaves were sent at five houses in turn and home in between, every
        few hundred ticks before his shooters, until all of them had fallen and nothing burnt (the eleventh checker's
        R2)."""
        positions, tick, houses = s["positions"], s["tick"], s["houses"]
        movers = self._loose(squad)
        against = [houses[self.goals[nr]].owner for nr in squad if nr in self.goals]
        for nr in movers:
            self.planned[nr] = tick
        start = positions[middle_of(movers, positions)]
        enemy = against[0] if against else goes_in
        looked = []
        found, fear = self._plans(s, (len(movers),), start, self.claims(), enemy, looked)
        _size, found = next(found)
        if looked:
            self.weighed.append(self._weighed(movers, looked, found))
        if found is not None and found.score <= 0:
            stays = not sets_off and not goes_in
            if not stays or found.score < -self._way_home(s, fear, start, len(movers)):
                found = None
        # PAYS is what a slave has to bring before she recruits him. Who has waited for PATIENCE is there already and does nothing
        # else: he goes as soon as a raid brings more than the slaves who fall. On 29.12.2026 six stood there for 7,600 ticks
        # (DD-Berichte/SAI/belege/2026-12-29_partie-1725/wer_tut_was.txt)
        waited = self.since is not None and tick - self.since >= PATIENCE
        worth = found is not None and (self._gain(found) > 0 if waited else self._pays(found, len(movers)))
        if sets_off and not worth:
            return
        if found is None:
            self.homeward.update(movers)
            return
        rest = list(movers)
        for goal, number in sorted(found.goals.items(), key=lambda item: (-item[1], item[0])):
            corner = houses[goal].corner
            rest.sort(key=lambda nr, corner=corner: (apart(positions[nr], corner), nr))
            for nr in rest[:number]:
                self.goals[nr] = goal
                self.chances[nr] = 1 - (1 - found.chances[goal]) ** (1 / number)
            rest = rest[number:]
        place = 0 if goes_in else fear.meet(
            found.roads[found.first], [positions[nr] for nr in movers]
        )
        gather = None
        if place >= APPROACH:
            tiles = found.roads[found.first][0][: place + 1]
            squad = march.March(movers, fear.stations(tiles, len(tiles)), tick, len(tiles))
            squad.enemy, gather = houses[found.first].owner, squad.gather
            self.marches.append(squad)
        else:
            ways_ = {goal: fear.stations(found.roads[goal][0], cover.STAGE) for goal in found.goals}
            for nr in movers:
                self.path[nr] = list(ways_[self.goals[nr]])
        if sets_off:
            kinds = {goal: houses[goal].kind for goal in found.goals}
            self.sent.append((sorted(movers), found, kinds, gather))
            self.tally["sent"] += len(movers)
            self.tally["gold"] += found.gold
            self.tally["fall"] += found.lost
            self.out.update(movers)
            self.running.append((set(movers), found.gold))
            self.since = None

    @staticmethod
    def _weighed(movers, looked, found):
        """These Plans for the book: at which house they begin, and the way there."""
        ways_ = [
            book.Way(
                (book.BUILDING, one.first),
                one.roads[one.first][0],
                one.lost,
                one.ticks,
                one.chances.get(one.first),
                one.score,
            )
            for one in looked
        ]
        best = next((n for n, one in enumerate(looked) if one is found), None)
        return book.Weighed(sorted(movers), looked[0].owner, ways_, best)

    def _way_home(self, s, fear, start, number):
        """What it costs her to call so many slaves home from this tile: those who are hit on the way."""
        home = tuple(s["gathers"])
        spot = fear.map.footing(tuple(start), home, SLAVE)
        tree = fear.plain.tree(spot, PRICE, SLAVE_PACE, [[home]])
        hit = 0.0 if tree.cost(home) is None else fear.plain.lost(tree.way(home), SLAVE_PACE)[-1]
        return number * (1 - left(round(10 * hit), number)) * (SLAVE_COSTS + LIFE)

    def _gain(self, found):
        """What this plan brings, as far as she believes it, less the price of the slaves who fall."""
        return found.gold * self.believed() - found.lost * SLAVE_COSTS

    def _pays(self, found, number):
        return self._gain(found) >= PAYS * number
