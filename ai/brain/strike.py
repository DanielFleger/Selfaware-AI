"""SamurAI's strikes: assassins who tear the houses of an enemy's castle down, wave after wave, each at a house of his own and
out of the line of his shooters.

What Daniel asked for on 25. and 26.12.2026: assassins as raiders from the start on, because a house is worst missed then; a unit
that watches for enemies all the time and is at work on what matters most to the enemy; never several men at a house one of them
fells; the way on which they are under fire least, as the earlier SamurAI reckoned it; and that they do not trickle in.

Why assassins. One arrow kills a slave, an assassin stands ten. And shooters pass over an assassin who has none of their
soldiers within 20 tiles (sight_terrain_rules.json, from the game's code).

What was wrong until 26.12.2026. In the 14 records of the night 497 of them fell for 308 houses: 57 gold of damage for each, and
he costs 60 (belege/2026-12-26_raubzug/ausgangswert.txt). Near a castle they struck a house in 9 of 100 ticks. Four to fourteen
went to one group of houses together, and 579 of their 2072 goals were down before the man was there (anderes_haus_warum.txt).
When the first houses were down, one to four men at a time went for the next ones, and every shooter of the castle shot at them.
The danger was reckoned by how far they were from the lord: beyond 23 tiles none, but 31 of 100 of their losses fell there
(was_taten_sie.txt).

What a troop loses follows from one rule: a shooter shoots at one man at a time. So a troop loses as much in a tick as there are
shooters who see any of its men, few or many (sicht_auswerten.txt), and three things save their lives:

  together  whoever is at work while the others are costs next to nothing more, whoever is there alone costs as much as all of
            them. So they come in waves (wave.py): all of them are at their houses at the same time, each at one of his own
  cover     nobody is hit where no shooter has a line to him: on the side of a house that the house itself covers, and on ways
            behind houses and out of everybody's sight (cover.py)
  surprise  they gather where nobody sees them, no soldier of his within 26 tiles, and wait there for each other

What a strike does:

  how many  (size) a man for every second house of his. In the replay of all 73 strikes twice as many men felled 8 of 100 houses
            more, half as many 22 of 100 fewer (nachspiel_groesse.txt); who is at home can go to the next castle
  the way   (_route) out of sight of everybody, to the last tile where nobody sees them. Some tear down what stands beside the
            way. There they wait for each other
  a wave    (_wave) one reckoning for all of them: which houses, from which side, on which way - and none at all when it costs
            more than it brings. Each goes to his last tile out of sight (gathers), and those with the longest way go in first
  at work   (_next) whoever is done takes what is worth it while the others are still there, else he leaves. When nobody is at
            work any more they think of the next wave
  guards    (_meet) whoever comes close to one of them is met by as many as win against him and those with him
  then      (_go_on) when no wave is worth it any more two of them stay - with a soldier of hers within 15 tiles he can build
            nothing but farms and huts anew - and the others go on to the next enemy

In the replay 24 of 100 of them fall instead of 70, and each who falls has brought 192 gold of damage instead of 58
(nachspiel_endstand.txt, the mean of three runs each). With the leading before, the replay comes to what happened: 444 of 636 fell
and 268 houses, in the matches 476 and 279. What the new one brings in a match has not been measured yet.

Nobody goes at a lord: while she only defends and raids, the enemy is to stay alive (Daniel 25.12.2026).

Nothing here talks to the game: army.py turns what decide() returns into orders (Council), run.py says it.

What is NOT here: walking away from spearmen, who are slower - in the replay it saved nobody (nachspiel_varianten.txt); walls the
assassins climb - they do, by themselves, and to a house no way leads to they do not go."""

import importlib.util
import math
import os
from heapq import heapify, heapreplace


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


battle = _beside("battle")
march = _beside("march")
raid = _beside("raid")
wave = _beside("wave")
FIGHT = battle.numbers()

ASSASSIN, LORD = 73, 55  # source: ai/brain/situation.py, the unit table
# archers, crossbowmen, slingers and fire throwers, of both peoples and on horses. source: ai/brain/situation.py RANGE
SHOOTERS = (22, 23, 70, 74, 72, 76)

COSTS = 60  # source: shc-lexicon recruit_tables.json, gold at the mercenary post in the base game
BLOW = 70  # source: shc-lexicon siege_values.json - what a blow of an assassin takes off a house
# Ticks between two blows. source: the hand test of 26.12.2026 (probe5_meuchelmoerder_handversuch.txt): a quarry of 300 stood at
# 230, 160, 90 and 20
ROUND = 93
PACE = 16  # source: the same test - ticks for a tile on the march: 43 tiles in 700
WINDING = 1.2  # source: the same test - 140 tiles off as the crow flies, they were on their way for 2,700 ticks
# Ticks for a tile as the crow flies, in his castle, too (laufzeit_in_der_burg.txt: 17 to 21)
WALK = PACE * WINDING
HITPOINTS = {
    **dict.fromkeys((1, 3, 4, 5, 6, 7, 30, 31, 32, 33), 100),
    **dict.fromkeys((8, 12, 13, 14, 15, 16, 17, 18, 19, 20, 22, 23, 26, 28, 34, 35), 300),
    **{9: 500, 11: 500, 24: 500, 25: 500, 36: 400, 37: 800, 38: 1200},
}  # source: shc-lexicon data/research/shc_wiki/buildings/*.json, "health" in the base game (DAT_BUILDING_HP)
FULL = FIGHT["health"][ASSASSIN]
GOLD = COSTS / FULL  # what a unit of their health is worth, in gold: what a new man costs

# --- how many go, and when ---
# Houses of his for each man of a strike. source: belege/2026-12-26_raubzug/nachspiel_groesse.txt - twice as many men felled 8 of
# 100 more of them, three times as many 12 of 100, half as many 22 of 100 fewer
HOUSES = 2
SMALLEST = 6  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: with fewer no strike sets off
LARGEST = 40  # source: Daniel 25.12.2026, of a match at its height: 40 assassins in one group and 40 in the next
# His houses have to be worth so many times what the assassins cost. source: own choice SAI 26.12.2026, not measured - Daniel's to
# decide
PAYS = 1
SURVEY = 100  # source: own choice SAI 26.12.2026 - ticks for which she goes by one reckoning of the next strike
JOIN = 24  # source: own choice SAI 26.12.2026 - who is so near to her keep waits there for the next strike
# A game month without a new man at her keep, or after the first of them is at the tile where they gather: then they go on without
# the others. source: own choice SAI 26.12.2026, not measured - Daniel's to decide
WAIT = 800

# --- the way there ---
# The health a tick is worth to a man alone: for more of it he takes a longer way. source:
# belege/2026-12-26_raubzug/weg_und_platz_gespart.txt - with cover he loses 5,400 in the 800 ticks a house takes him
PRICE = 5.0
# What a tick costs besides on a tile where somebody may see them, before a wave: as long as it can be they go around out of
# sight. source: belege/2026-12-26_raubzug/nachspiel_vorsicht.txt - 20 changed nothing beyond chance
WARY = 10.0
PLANS = 800  # source: own choice SAI 26.12.2026 - a game month: so often they choose their way anew until they are near
NEARLY = 40  # source: own choice SAI 26.12.2026 - so many tiles before the place where they gather they keep to their way
THERE = 10  # source: own choice SAI 26.12.2026 - so near to it counts as there
# He hears his next station so many tiles before the one he goes to, so that he does not stop there. source: PACE, and one look in
# 30 to 45 ticks
AHEAD = 4
# And at most so many when the game runs faster and the looks lie farther apart. source: own choice SAI 26.12.2026 - half a STAGE of
# cover.py: from farther off the game would take a short cut
AHEAD_AT_MOST = 12
# Who comes by a house out of sight so near tears it down on the way. source: own choice SAI 26.12.2026, not measured - Daniel's to
# decide
NEAR_BY = 15

# --- a wave ---
EACH = wave.STEP // PACE  # tiles of a step played forward
WAVES = 400  # source: own choice SAI 26.12.2026 - ticks until they think of a wave again that was not worth it
MEN = 4  # source: own choice SAI 26.12.2026 - so many men at most go at one house in a wave
LEAST = 2  # source: own choice SAI 26.12.2026 - a second man goes to a house for so many blows of his own at least
FIELD_ROUND = 60  # source: own choice SAI 26.12.2026 - tiles around his keep within which the ways of a wave are looked for
CHECKED = 3  # source: own choice SAI 26.12.2026 - so many tiles beside a house are looked at exactly, the best ones first

# --- who is done, while the others are at work ---
DRAWN = 4  # source: own choice SAI 26.12.2026 - whom his shooters see in so many steps from now on, they are busy with
FIGHTS = 4  # source: own choice SAI 26.12.2026 - so many steps a man stands where he fights
SAME = 3  # source: own choice SAI 26.12.2026 - who stand so near to each other share one reckoning of the ways
GROUPS = 3  # source: own choice SAI 26.12.2026 - so many such reckonings at one look
# So many tiles such a reckoning looks at, a castle and what lies around it: 0.15 seconds. source: own choice SAI 26.12.2026
FIELD = 12000
# So many houses of his more than there are men in a group are looked at for them, the nearest first. source: own choice SAI
# 26.12.2026
LOOKED_AT = 10
# New goals at one look: the bridge hands an order on every two to three ticks (probe7_ucp3.log). source: own choice SAI 26.12.2026
GOALS = 12
RESTS = 100  # source: own choice SAI 26.12.2026 - ticks until a man who found nothing worth it looks again
STAY = 2  # source: own choice SAI 26.12.2026 - so many stay at a castle that is torn down

# --- goals that come to nothing (an order the game has not carried out goes out again by itself: army.py, _lost) ---
# Ticks an assassin stands beside his house with nothing to do before he tries another side of it: some stood there for 250 ticks
# and did not strike (daneben_und_schlaegt_nicht.txt). source: own choice SAI 26.12.2026
VAIN = 130
# And before a fighter is taken for one he does not get at. source: own choice SAI 26.12.2026, not measured - Daniel's to decide
STUCK = 400
AVOIDED = 2000  # source: own choice SAI 26.12.2026 - ticks for which nobody goes at such a goal

# --- his fighters and his lord ---
# Who fights hand to hand is their business when he is so near to one of them. source: own choice SAI 26.12.2026, not measured -
# Daniel's to decide
CLOSE = 5
# And who of them is so near to him turns on him. source: own choice SAI 26.12.2026 - with 10 and 16 tiles they spent a third of
# their time on the way to spearmen (womit_verbracht.txt)
HELP = 8
STRIKES = 2  # source: own choice SAI 26.12.2026 - so near he strikes at one of them already
# So many times the men who just win against him and those with him go at them. source: own choice SAI 26.12.2026, not measured -
# Daniel's to decide
SURE = 1.5
# Nobody goes in to a fighter who stands so near to his lord: there all of his shooters stand around the keep. source:
# belege/2026-12-26_raubzug/verlust_nach_ring.txt
INSIDE = 17
# Houses and fighters so near to an enemy lord are left alone: he takes 150 health a tick (ai/catalog/fight.json), no other unit so
# much. source: own choice SAI 26.12.2026, not measured - Daniel's to decide
LORDS_REACH = 5
CASTLE = 40  # source: ai/brain/situation.py THREAT_RADIUS - who stands so near to a keep stands at that castle

REASONS = (
    "strike_gathers",  # on the way to the place from which they go in, or waiting there for the others
    "strike_guards",  # at one of his fighters who has come close to them
    "strike_waits",  # out of sight until all of them go in, or until the next wave
    "strike_covers",  # on the way to a house of his own, where his shooters hit him least
    "strike_house",  # at a house, to tear it down
    "strike_leaves",  # on the way out of sight: nothing that stands there is worth it for him alone
    "strike_holds",  # no wave is worth it any more: they stay near his castle, for what he builds anew
)


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def off(tile, house):
    """How many tiles somebody on this tile is away from a house; 0 inside it."""
    return max(
        max(at - here, here - (at + house.side - 1), 0)
        for here, at in zip(tile, house.corner, strict=True)
    )


def blows_for(house):
    """How many blows of an assassin a house still takes."""
    health = house.health or HITPOINTS.get(house.kind, 300)
    return math.ceil(health / BLOW)


def felled(arrivals, blows):
    """(in how many ticks a house falls that takes so many blows, how many of them each of these men brings) when they stand
    beside it after `arrivals` ticks."""
    line = [(at + ROUND, man) for man, at in enumerate(arrivals)]
    heapify(line)
    brought, tick = [0] * len(line), 0
    for _ in range(blows):
        tick, man = line[0]
        brought[man] += 1
        heapreplace(line, (tick + ROUND, man))
    return tick, brought


def steps_of(ticks):
    """How many steps played forward (wave.py) so many ticks are."""
    return math.ceil(ticks / wave.STEP)


def steps(blows):
    """How many of them so many blows of one man take."""
    return steps_of(blows * ROUND)


def through(tree, here, way):
    """The tiles from `here` to the end of `way`, by the ways of a tree from whose first tile that way leads: back to where the
    two of them part, and on from there."""
    if tree.cost(here) is None:
        return [here, *way]
    back, common = tree.way(here), 0
    while common < min(len(back), len(way)) and back[common] == way[common]:
        common += 1
    return back[: max(common - 2, -1) : -1] + way[common:] if common > 1 else back[::-1] + way[1:]


def together(units, positions):
    """These men in groups who stand so near to each other that one reckoning of the ways does for all of them."""
    groups = []
    for nr in units:
        for group in groups:
            if apart(positions[nr], positions[group[0]]) <= SAME:
                group.append(nr)
                break
        else:
            groups.append([nr])
    return groups


class Squad(march.March):
    """Assassins who set off together: against whom, on which way, and whether they have gone in to him."""

    def __init__(self, units, enemy, route, tick, inside=False, far=0):
        super().__init__(units, route, tick, far)
        self.enemy = enemy
        self.planned = tick  # when their way was chosen
        self.inside = inside  # whether they have gathered at his castle
        self.wave = None  # "gathers" while each goes to his last tile out of sight, "works" from when all of them go in
        self.next = tick  # the tick from which they think of the next wave
        self.limit = tick  # until when they wait for the last of them before they go in
        self.tree = None  # the ways of the wave (cover.Tree), from the tile where they gathered
        self.poor = False  # whether the last thought was that no wave is worth it

    @property
    def over(self):
        """Whether no wave at his castle is worth it any more, as things stand."""
        return self.wave is None and self.poor


class Strikes:
    """Her assassins. decide() says for every one of them who is out what he does now; the others stay with her other
    fighters at home (army.py). It takes these things of the picture: "me", "tick", "positions", "kinds", "health", "army",
    "home", "keeps", "enemies", "threats", "approaching", "hostile" and "hostile_kinds", "lord_tiles", "defence_kinds",
    "houses", "idle", "scene" - a function that gives a cover.Scene of this picture (ai/brain/roads.py) - "unreachable" - the
    enemy fighters her men could not get at - and "struck": enemy -> the assassins of her other places who are out against
    him."""

    def __init__(self):
        self.squads = []
        # assassin -> ("house", number), ("foe", unit) or ("out", tile): what he goes at, or where he waits out of sight
        self.goal = {}
        self.path = {}  # assassin -> the stations left of the way there; the last one is where he will stand
        self.tiles = {}  # assassin -> the tiles of his way there
        self.back = {}  # assassin with a house -> the tiles of the way out of sight from there
        self.entry = {}  # assassin who waits for a wave -> [the stations from his last hidden tile on, tiles, when he goes]
        self.razes = set()  # assassins who have come to their house
        self.house = {}  # house number -> raid.House as it was when she sent somebody: numbers are given out again
        self.vain = {}  # house number -> the tiles beside it from which somebody got no blow in
        self.still = {}  # assassin -> since when he stands with nothing to do
        self.rests = {}  # assassin -> the tick at which he found nothing worth it
        self.avoided = {}  # goal -> until when nobody goes there
        self.offered = None  # (tick, offer) of the last reckoning
        self.waiting = (0, 0)  # (since when, how many) assassins wait at her keep
        self.begun = False  # whether she has looked at a picture of this match
        self.looked = None  # the tick of the last picture
        self.ahead = AHEAD  # by the time between two pictures
        self.sent = []  # the squads that set off at this picture
        # the waves that begin at this picture: (enemy, units, {house number: how many men}, what it brings in gold)
        self.waves = []
        # since the start of the match: assassins who set off, who fell, and the houses they felled by kind
        self.tally = {"sent": 0, "lost": 0, "razed": {}}

    @property
    def out(self):
        """The assassins who are on a strike."""
        return {nr for squad in self.squads for nr in squad.units}

    def struck(self):
        """{enemy: how many assassins are out against him}, for her other places and for the gold she keeps."""
        found = {}
        for squad in self.squads:
            found[squad.enemy] = found.get(squad.enemy, 0) + len(squad.units)
        return found

    def claims(self):
        """The houses they go at, for the slaves of all her places: {house number: 1.0}."""
        return {number: 1.0 for what, number in self.goal.values() if what == "house"}

    def waits(self, s):
        """Her assassins who are not on a strike."""
        out = self.out
        return [nr for nr in s["army"]["melee"] if s["kinds"].get(nr) == ASSASSIN and nr not in out]

    # --- whom to raise ---

    def offer(self, s):
        """(enemy, how many assassins to send at him) or None. The nearest enemy first; one whose castle is worth less than
        they cost, who takes more than LARGEST, or at whom enough of them are already is passed over."""
        if self.offered is None or not 0 <= s["tick"] - self.offered[0] < SURVEY:
            there = dict(s.get("struck") or {})
            for enemy, number in self.struck().items():
                there[enemy] = there.get(enemy, 0) + number
            order = sorted(
                (place for place in s["enemies"] if place in s["keeps"]),
                key=lambda place: (place in there, apart(s["home"], s["keeps"][place]), place),
            )
            offer = None
            for place in order:
                size = self.size(s, place)
                if size > there.get(place, 0):
                    offer = (place, max(SMALLEST, size - there.get(place, 0)))
                    break
            self.offered = (s["tick"], offer)
        return self.offered[1]

    def size(self, s, enemy):
        """How many assassins a strike at his castle takes: one for every second house of his, for whoever is done with one goes
        on to the next. 0 when his houses are worth less than the men cost."""
        his = [house for house in (s.get("houses") or {}).values() if self._stands(house, enemy)]
        size = min(LARGEST, max(SMALLEST, math.ceil(len(his) / HOUSES)))
        return size if sum(house.worth for house in his) >= PAYS * size * COSTS else 0

    @staticmethod
    def _stands(house, enemy):
        return house.owner == enemy and house.kind != raid.CAMP and not house.burns

    # --- what they do ---

    def decide(self, s):
        """[(units, verb, what or where, reason, enemy)] for everybody who is on a strike."""
        self.sent, self.waves = [], []
        if s.get("houses") is None or s.get("scene") is None:
            return []  # without the lists or the map everybody goes on with what he was told last
        gap = s["tick"] - self.looked if self.looked is not None else 0
        self.ahead = min(AHEAD_AT_MOST, max(AHEAD, math.ceil(gap / PACE) + 1))
        self.looked = s["tick"]
        self._look(s)
        self._beaten(s)
        if not self.begun:
            self._adopt(s)
            self.begun = True
        self._set_off(s)
        self._join(s)
        orders = []
        for squad in self.squads:  # those who go on to the next enemy are added at the end
            orders += self._lead(s, squad)
        return orders

    def _adopt(self, s):
        """She has come into a match with assassins in the field already: whoever stands nearer to an enemy keep than to hers
        is on a strike there."""
        keeps, positions, out = s["keeps"], s["positions"], {}
        for nr in self.waits(s):
            near = min(
                (place for place in s["enemies"] if place in keeps),
                key=lambda place: (apart(positions[nr], keeps[place]), place),
                default=None,
            )
            if near and apart(positions[nr], keeps[near]) < apart(positions[nr], s["home"]):
                out.setdefault(near, []).append(nr)
        for enemy, units in sorted(out.items()):
            here = positions[raid.middle_of(units, positions)]
            if apart(here, keeps[enemy]) <= CASTLE:
                self.squads.append(Squad(units, enemy, [here], s["tick"], inside=True))
            else:
                self.squads.append(self._squad(s, units, enemy))

    def _squad(self, s, units, enemy):
        """These assassins on the way to an enemy."""
        route, far = self._route(s, units, enemy)
        return Squad(units, enemy, route, s["tick"], far=far)

    def _set_off(self, s):
        """Those who wait at her keep set off when they are as many as it takes, or when nobody has come to them for a game
        month and they are enough to fell a house. Not while an enemy stands at her keep or comes at it: then they fight
        there."""
        tick, positions = s["tick"], s["positions"]
        near = [nr for nr in self.waits(s) if apart(positions[nr], s["home"]) <= JOIN]
        if len(near) != self.waiting[1]:
            self.waiting = (tick, len(near))
        if len(near) < SMALLEST or s["me"] in s["threats"]:
            return
        if any((s.get("approaching") or {}).values()):
            return
        offer = self.offer(s)
        if not offer or (len(near) < offer[1] and tick - self.waiting[0] < WAIT):
            return
        squad = self._squad(s, near, offer[0])
        self.squads.append(squad)
        self.sent.append(squad)
        self.tally["sent"] += len(near)
        self.offered = None

    def _join(self, s):
        """Squads that have gathered at the same castle become one: the more go in at once, the less it costs each of them."""
        first = {}
        for squad in [squad for squad in self.squads if squad.inside]:
            other = first.setdefault(squad.enemy, squad)
            if other is not squad:
                other.units += squad.units
                other.next, other.poor = min(other.next, s["tick"] + RESTS), False
                self.squads.remove(squad)

    def _look(self, s):
        """What has become of them and of their goals since the picture before."""
        alive, tick, positions = set(s["army"]["melee"]), s["tick"], s["positions"]
        for squad in self.squads:
            left = [nr for nr in squad.units if nr in alive]
            self.tally["lost"] += len(squad.units) - len(left)
            squad.units = left
        self.squads = [squad for squad in self.squads if squad.units]
        self.avoided = {goal: until for goal, until in self.avoided.items() if tick < until}
        for number in {number for what, number in self.goal.values() if what == "house"}:
            men = [nr for nr, his in self.goal.items() if his == ("house", number)]
            was, now = self.house[number], s["houses"].get(number)
            gone = now is None or (now.kind, now.corner) != (was.kind, was.corner)
            if gone:
                self.vain.pop(number, None)
                if any(nr in positions and off(positions[nr], was) <= 2 for nr in men):
                    # by their blows: one of them stood at it
                    self.tally["razed"][was.kind] = self.tally["razed"].get(was.kind, 0) + 1
            if gone or now.burns:
                self._free(men)
        out = self.out
        self._free([nr for nr in self.goal if nr not in out])
        for nr in sorted(out):
            what, aim = self.goal.get(nr, ("out", None))
            if nr not in s["idle"] or nr in self.entry:  # that is, he waits for the wave
                self.still.pop(nr, None)
                continue
            since = self.still.setdefault(nr, tick)
            if what == "house" and tick - since >= VAIN:
                self._in_vain(nr, aim, tick)
            elif what == "foe" and tick - since >= STUCK:
                self.avoided[self.goal[nr]] = tick + AVOIDED
                self._free([nr])

    def _in_vain(self, nr, number, tick):
        """He stands before a house and gets no blow in: another side of it, or another house. After three of them nobody goes
        there for a while."""
        tried = self.vain.setdefault(number, [])
        tried.append(self.path[nr][-1])
        if len(tried) >= CHECKED:
            self.avoided["house", number] = tick + AVOIDED
            del self.vain[number]
        self._free([nr])

    def _beaten(self, s):
        """An enemy whose keep has fallen while they were out against him, by another player's hand: they go on to the
        nearest one who is left when they are enough for a strike. Else they are her fighters at home again."""
        gone = [
            squad
            for squad in self.squads
            if squad.enemy not in s["keeps"] or squad.enemy not in s["enemies"]
        ]
        for squad in gone:
            self.squads.remove(squad)
            self._free(squad.units)
            enemy = self._nearest(s, squad) if len(squad.units) >= SMALLEST else None
            if enemy is not None:
                self._onward(s, squad.units, enemy)

    def _nearest(self, s, squad):
        """The nearest other enemy who still has houses to tear down, or None. Not one from whom they have just come because
        nothing there was worth it."""
        here = s["positions"][raid.middle_of(squad.units, s["positions"])]
        others = [
            place
            for place in s["enemies"]
            if place != squad.enemy
            and place in s["keeps"]
            and ("castle", place) not in self.avoided
            and self._houses(s, place)
        ]
        return min(others, key=lambda place: (apart(here, s["keeps"][place]), place), default=None)

    def _onward(self, s, units, enemy):
        """These go on from one castle to the next."""
        squad = self._squad(s, units, enemy)
        self.squads.append(squad)
        self.sent.append(squad)

    def _free(self, units):
        for nr in list(units):
            for his in (self.goal, self.path, self.tiles, self.back, self.entry, self.still):
                his.pop(nr, None)
            self.razes.discard(nr)

    def _send(self, nr, goal, path=(), tiles=(), back=()):
        """He goes at this from now on: over these stations, that is over these tiles, and out of sight over those."""
        self._free([nr])
        self.goal[nr] = goal
        self.path[nr], self.tiles[nr], self.back[nr] = list(path), list(tiles), list(back)

    def _houses(self, s, enemy):
        """The houses of his that may be torn down: they stand, no lord is near and nobody has stood before them in
        vain."""
        lords = list(s["lord_tiles"].values())
        return {
            nr: house
            for nr, house in s["houses"].items()
            if self._stands(house, enemy)
            and ("house", nr) not in self.avoided
            and all(off(lord, house) > LORDS_REACH for lord in lords)
        }

    def _foes(self, s):
        """The enemy fighters they may go at: {unit: tile}. Nobody who stands beside his lord, and no shooter near him: they
        stand on the keep, and nobody has got at one of them there."""
        lords, kinds = list(s["lord_tiles"].values()), s["hostile_kinds"]
        return {
            nr: tile
            for nr, tile in s["hostile"].items()
            if kinds.get(nr) in FIGHT["health"]
            and kinds[nr] != LORD
            and nr not in s.get("unreachable", ())
            and ("foe", nr) not in self.avoided
            and all(
                apart(tile, lord) > (INSIDE if kinds[nr] in SHOOTERS else LORDS_REACH)
                for lord in lords
            )
        }

    def _lead(self, s, squad):
        """The orders of one squad."""
        houses = self._houses(s, squad.enemy)
        # a house his lord has come to is nobody's goal any more, nor is one of the enemy they come from
        self._free(
            [
                nr
                for nr in squad.units
                if self.goal.get(nr, ("foe",))[0] == "house" and self.goal[nr][1] not in houses
            ]
        )
        self._meet(s, squad)
        if not squad.inside:
            self._on_the_way(s, squad, houses)
        if squad.inside:
            self._at_his_castle(s, squad, houses)
        orders, loose = {}, []
        for nr in squad.units:
            if nr in self.goal:
                orders.setdefault(self._step(s, nr, squad.over), []).append(nr)
            else:
                loose.append(nr)
        for station, men in squad.stations(s["positions"], loose, THERE).items():
            orders.setdefault(("move", station, "strike_gathers"), []).extend(men)
        return [
            (sorted(men), verb, aim, why, squad.enemy) for (verb, aim, why), men in orders.items()
        ]

    def _step(self, s, nr, over=False):
        """(verb, what or where, reason) for a man with a goal: from station to station, and then to work. `over`: whether no
        wave is worth it any more."""
        (what, aim), here = self.goal[nr], s["positions"][nr]
        if what == "foe":
            return "attack", aim, "strike_guards"
        way = self.path[nr]
        while len(way) > 1 and apart(here, way[0]) <= self.ahead:
            del way[0]
        if nr in self.entry:
            stations, _, start = self.entry[nr]
            near = len(way) == 1 and apart(here, way[0]) <= AHEAD
            if start is None or s["tick"] < start or not near:
                return "move", way[0], "strike_waits" if near else "strike_covers"
            way = self.path[nr] = stations
            del self.entry[nr]
        if what == "out":
            if len(way) > 1 or apart(here, way[0]) > THERE:
                return "move", way[0], "strike_leaves"
            return "move", way[0], "strike_holds" if over else "strike_waits"
        if nr not in self.razes:
            if way and not march.comes_to(here, way, self.house[aim], nr in s["idle"], self.ahead):
                return "move", way[0], "strike_covers"
            self.razes.add(nr)
        return "raze", aim, "strike_house"

    # --- the way there ---

    def _route(self, s, units, enemy):
        """The stations on the way to the tile where they gather, and how many tiles that is: the last tile out of sight on the
        way to the nearest of his houses. From there each of them goes on by himself (_wave)."""
        here = tuple(s["positions"][raid.middle_of(units, s["positions"])])
        scene, houses, keep = s["scene"](), self._houses(s, enemy), s["keeps"][enemy]
        if not houses:
            return [here], 0
        doors = [
            min(sides, key=lambda side: (apart(side[1], here), side[1]))[1]
            for sides in map(scene.sides, houses.values())
            if sides
        ]
        way = scene.march(here, doors, keep)
        if way:
            way = way[: self._unseen(scene, way) + 1]
        else:  # walls all around: as near as they come to him
            tree = scene.tree(here, PRICE)
            near = [tile for tile in tree.reached() if scene.hidden(tile)] or [here]
            way = tree.way(min(near, key=lambda tile: (apart(tile, keep), tile)))
        return scene.stations(way, PRICE, WARY) or [here], len(way) - 1

    @staticmethod
    def _unseen(scene, way):
        """Which tile of a way is the last one before somebody sees them. Those who go on from a castle that is torn down
        start before the eyes of the lord who is left there."""
        seen = [not scene.hidden(tile) for tile in way]
        if False not in seen:
            return 0
        first = seen.index(False)
        return seen.index(True, first) - 1 if True in seen[first:] else len(way) - 1

    def _on_the_way(self, s, squad, houses):
        """Until they are all where they go in: whoever comes by a house where nobody sees him tears it down. Then all of them
        go in at once."""
        positions = s["positions"]
        near = min(apart(positions[nr], squad.gather) for nr in squad.units)
        if s["tick"] - squad.planned >= PLANS and near > NEARLY:
            again = self._squad(s, squad.units, squad.enemy)  # he has built on since they set off
            squad.route, squad.at, squad.planned = again.route, {}, s["tick"]
            if again.far < squad.far:  # who gets no nearer goes in as he is, sooner or later
                squad.far, squad.sent = again.far, s["tick"]
        by = {
            nr: house
            for nr, house in houses.items()
            if any(off(positions[man], house) <= NEAR_BY for man in squad.units)
        }
        if by:
            scene = s["scene"]()
            by = {
                nr: house
                for nr, house in by.items()
                if any(scene.hidden(tile) for _, tile in scene.sides(house))
            }
            most = len(squad.units) - math.ceil(march.TOGETHER * len(squad.units))
            self._next(s, squad, by, NEAR_BY, most)
        there = [nr for nr in squad.units if nr not in self.goal]
        squad.inside = squad.gathered(positions, s["tick"], there, THERE, WAIT, WALK)
        squad.next = s["tick"]  # from now on they wait until most of them are out of sight

    # --- at his castle: wave after wave ---

    def _at_his_castle(self, s, squad, houses):
        """Out of sight they think of a wave. When it is worth it each goes to his last tile out of sight, all of them go in at
        once, and whoever is done takes what is still worth it or leaves."""
        tick, positions = s["tick"], s["positions"]

        def at_work():
            return [nr for nr in squad.units if self.goal.get(nr, ("",))[0] == "house"]

        if squad.wave == "gathers":
            self._begin(s, squad)
        if squad.wave == "works":
            self._next(s, squad, houses)
        if squad.wave and not at_work():
            squad.wave, squad.next = None, tick + RESTS
        if squad.wave is None and tick >= squad.next:
            scene = s["scene"]()
            hidden = sum(scene.hidden(positions[nr]) for nr in squad.units)
            if hidden >= march.TOGETHER * len(squad.units) or tick >= squad.next + WAIT:
                self._wave(s, squad, houses)
        self._rest(s, squad)
        if squad.over:
            self._go_on(s, squad)

    def _wave(self, s, squad, houses):
        """The next wave: who goes at which house, on which side of it, and from which tile out of sight. Nobody when it costs
        more than it brings."""
        tick, positions = s["tick"], s["positions"]
        squad.next, squad.poor = tick + WAVES, True
        men = [nr for nr in squad.units if self.goal.get(nr, ("out",))[0] == "out"]
        taken = self.claims()  # some are at work already at what stood beside the way
        houses = {number: house for number, house in houses.items() if number not in taken}
        if not men or not houses:
            return
        scene, keep = s["scene"](), s["keeps"][squad.enemy]
        root = tuple(positions[raid.middle_of(men, positions)])
        sides = {
            nr: [side for side in scene.sides(house) if side[1] not in self.vain.get(nr, ())]
            for nr, house in houses.items()
        }
        wanted = [[tile for _, tile in tiles] for tiles in sides.values() if tiles]
        wanted += [[positions[nr]] for nr in men]
        around = keep, max(FIELD_ROUND, apart(root, keep) + THERE)
        tree = scene.tree(root, PRICE, wanted, wary=WARY, within=around)
        offers, ways = {}, {}
        for number, tiles in sides.items():
            blows = blows_for(houses[number])
            best = self._best(scene, tree, tiles, PRICE, blows * ROUND, MEN)
            for at, tile in enumerate(best):
                way = tree.way(tile)
                last = max((n for n, step in enumerate(way) if scene.hidden(step)), default=0)
                ways[number, at] = way, last
            lines = [
                ([scene.marks(tile) for tile in way[:last:-EACH]][::-1], scene.marks(way[-1]))
                for way, last in (ways[number, at] for at in range(len(best)))
            ]
            offers[number] = wave.Offer(houses[number].worth, blows, lines)
        health = sum(s.get("health", {}).get(nr, FULL) for nr in men)
        count, gain = wave.plan(offers, len(men), health, scene.hits, steps, GOLD, LEAST)
        if not count:
            return
        tasks = [(number, at) for number, n in count.items() for at in range(n)]
        tasks.sort(key=lambda task: (-ways[task][1], task))
        longest, going = 0, []
        for number, at in tasks:
            way, last = ways[number, at]
            man = min(men, key=lambda nr: (apart(positions[nr], way[last]), nr))
            men.remove(man)
            going.append(man)
            there = through(tree, tuple(positions[man]), way[: last + 1])
            longest = max(longest, len(there))
            self._send(
                man,
                ("house", number),
                scene.stations(there, PRICE, WARY) or [way[last]],
                way[last:],
                way[last:][::-1],
            )
            self.house[number] = houses[number]
            self.entry[man] = [
                scene.stations(way[last:], PRICE) or [way[-1]],
                len(way) - last,
                None,
            ]
        self.waves.append((squad.enemy, sorted(going), count, gain))
        squad.wave, squad.tree, squad.poor = "gathers", tree, False
        squad.limit = tick + int(1.5 * longest * PACE) + RESTS

    def _begin(self, s, squad):
        """When all but a few of them stand at their last tile out of sight they go in, those with the longest way first: they
        are at their houses at the same time. At once when somebody shoots at one who waits there."""
        tick, positions = s["tick"], s["positions"]
        waits = [nr for nr in squad.units if nr in self.entry]
        there = [nr for nr in waits if apart(positions[nr], self.path[nr][-1]) <= AHEAD]
        if not waits:
            squad.wave = "works"
            return
        scene = s["scene"]()
        found_out = any(scene.marks(positions[nr]) for nr in there)
        if len(there) < march.TOGETHER * len(waits) and tick < squad.limit and not found_out:
            return
        far = max(self.entry[nr][1] for nr in there or waits)
        for nr in waits:
            self.entry[nr][2] = tick + max(0, far - self.entry[nr][1]) * PACE
        squad.wave = "works"

    def _next(self, s, squad, houses, near=None, most=None):
        """Those with nothing to do while the others are at work: each takes the house that brings most for his time, less the
        fire it costs all of them more than when he leaves now. `near`: only houses so many tiles from him. `most`: so many of
        them at a time have a goal."""
        tick, positions = s["tick"], s["positions"]
        free = [
            nr
            for nr in squad.units
            if self.goal.get(nr, ("out",))[0] == "out"
            and tick - self.rests.get(nr, tick - RESTS) >= RESTS
        ]
        most = len(squad.units) if most is None else most
        busy = sum(self.goal.get(nr, ("out",))[0] != "out" for nr in squad.units)
        if not free or not houses or busy >= most:
            return
        scene = s["scene"]()
        fire = wave.Fire(
            scene.hits,
            [
                self._before(s, scene, nr)
                for nr in squad.units
                if nr in self.goal and nr not in free
            ],
        )
        drawn = 0
        for who in fire.marks[:DRAWN]:
            drawn |= who
        share = 1 / (1 + busy)
        blows = {number: blows_for(house) for number, house in houses.items()}
        coming, taken = {}, set()
        for nr, (what, number) in self.goal.items():
            if what == "house":
                coming.setdefault(number, []).append(self._until(nr, positions[nr]))
                taken.update(self.tiles[nr][-1:])
        ways = {}  # (man, house) -> (ticks to it, tiles to it, tiles out from there, the shooters step by step)
        groups, home = together(free, positions)[:GROUPS], {}
        for men in groups:
            here = tuple(positions[men[0]])
            order = sorted(houses, key=lambda nr, at=here: (off(at, houses[nr]), nr))
            order = order[: LOOKED_AT + len(men)]
            order = [nr for nr in order if near is None or off(here, houses[nr]) <= near]
            sides = {
                nr: [
                    side
                    for side in scene.sides(houses[nr])
                    if side[1] not in taken and side[1] not in self.vain.get(nr, ())
                ]
                for nr in order
            }
            wanted = [[tile for _, tile in tiles] for tiles in sides.values() if tiles]
            tree = scene.tree(here, PRICE, wanted, FIELD, drawn=drawn, share=share)
            home[men[0]] = [scene.marks(tile) for tile in self._out_of(scene, squad, here)[::EACH]]
            for number in order:
                best = self._best(scene, tree, sides[number], PRICE, blows[number] * ROUND, 1)
                if not best:
                    continue
                way = tree.way(best[0])
                back = self._out_of(scene, squad, best[0], way)
                line = [scene.marks(tile) for tile in way[::EACH]], scene.marks(best[0])
                leave = [scene.marks(tile) for tile in back[::EACH]]
                for nr in men:
                    ways[nr, number] = (len(way) - 1) * PACE, way, back, line, leave, men[0]

        def brings(nr, number):
            """Gold for a tick of this man when he goes at this house, too."""
            ticks, _, _, (way, at), leave, first = ways[nr, number]
            falls, brought = felled([*coming.get(number, ()), ticks], blows[number])
            if brought[-1] < min(LEAST, blows[number]):
                return 0.0
            line = way + [at] * steps_of(falls - ticks) + leave
            hurt = sum(map(scene.hits, line[: len(line) - len(leave)])) * wave.STEP * wave.FEAR
            lives = min(1.0, s.get("health", {}).get(nr, FULL) / max(hurt * share, 1.0))
            costs = fire.more(line) - fire.more(home[first])
            gold = houses[number].worth * brought[-1] / blows[number] * lives - GOLD * costs
            return gold / (falls + 1)

        rates, given = {pair: brings(*pair) for pair in ways}, 0
        while rates and busy < most and given < GOALS:
            nr, number = max(rates, key=lambda pair: (rates[pair], pair))
            if rates[nr, number] <= 0:
                break
            ticks, way, back, (marks, at), leave, _ = ways[nr, number]
            falls, _ = felled([*coming.get(number, ()), ticks], blows[number])
            fire.add(marks + [at] * steps_of(falls - ticks) + leave)
            self._send(nr, ("house", number), scene.stations(way, PRICE) or [way[-1]], way, back)
            self.house[number] = houses[number]
            coming.setdefault(number, []).append(ticks)
            busy, given = busy + 1, given + 1
            rates = {pair: brings(*pair) for pair in rates if pair[0] != nr}
        for men in groups:
            if near is None and given < GOALS:
                self.rests.update(
                    {nr: tick for nr in men if self.goal.get(nr, ("out",))[0] == "out"}
                )

    @staticmethod
    def _best(scene, tree, sides, price, ticks, number):
        """The best of these [(harm in a tick, tile)] for so many men: from which it costs least to tear the house down in so
        many ticks, the way there counted in. The first of them are looked at exactly."""
        found = sorted(
            (tree.cost(tile) + ticks * (price + harm), tile)
            for harm, tile in sides
            if tree.cost(tile) is not None
        )[: max(CHECKED, number)]
        found = [
            (tree.cost(tile) + ticks * (price + scene.exactly(tile)), tile) for _, tile in found
        ]
        return [tile for _, tile in sorted(found)[:number]]

    @staticmethod
    def _out_of(scene, squad, tile, came=None):
        """The tiles of the way out of sight from this one: the way of the wave back, or the one he came."""
        for way in (
            squad.tree.way(tile) if squad.tree and squad.tree.cost(tile) is not None else None,
            came,
        ):
            if way:
                last = max((n for n, step in enumerate(way) if scene.hidden(step)), default=None)
                if last is not None:
                    return way[last:][::-1]
        return scene.out(tile, PRICE)

    def _before(self, s, scene, nr):
        """The shooters who see this man at each step from now on, as far as his goal goes and out of there again."""
        (what, aim), here = self.goal[nr], tuple(s["positions"][nr])
        if nr in self.entry:
            return []
        if what == "foe":
            return [scene.marks(here)] * FIGHTS
        tiles = self.tiles[nr]
        at = min(range(len(tiles)), key=lambda n: (apart(tiles[n], here), -n))
        line = [scene.marks(tile) for tile in tiles[at::EACH]]
        if what == "house":
            mates = sum(goal == (what, aim) for goal in self.goal.values())
            work = blows_for(s["houses"][aim]) * ROUND / mates
            line += [scene.marks(tiles[-1])] * steps_of(work)
        return line + [scene.marks(tile) for tile in self.back[nr][::EACH]]

    def _until(self, nr, here):
        """In how many ticks a man with a house begins to strike it."""
        if nr in self.razes:
            return -ROUND / 2
        way, ticks = [here, *self.path[nr]], 0
        if nr in self.entry:
            way += self.entry[nr][0]
        for one, other in zip(way, way[1:], strict=False):
            ticks += apart(one, other) * PACE
        return ticks

    def _rest(self, s, squad):
        """Those with nothing to do go out of sight, and somewhere else when somebody sees them there."""
        scene = None
        for nr in squad.units:
            what = self.goal.get(nr, ("",))[0]
            if what in ("house", "foe") or (what == "out" and nr not in s["idle"]):
                continue
            scene = scene or s["scene"]()
            here = tuple(s["positions"][nr])
            if what == "out" and scene.hidden(here):
                continue
            way = scene.out(here, PRICE)
            self._send(nr, ("out", way[-1]), scene.stations(way, PRICE) or [way[-1]], way)

    @staticmethod
    def _lord(s, enemy):
        """Where his lord stands: there his shooters gather."""
        return s["lord_tiles"].get(enemy) or s["keeps"][enemy]

    def _go_on(self, s, squad):
        """They are done with a castle: all but STAY of them set off against the nearest enemy who still has houses to tear
        down, if they are enough for a strike."""
        units, positions = squad.units, s["positions"]
        enemy = self._nearest(s, squad)
        if len(units) - STAY < SMALLEST or enemy is None:
            return
        self.avoided["castle", squad.enemy] = s["tick"] + AVOIDED
        keep = s["keeps"][squad.enemy]
        order = sorted(units, key=lambda nr: (apart(positions[nr], keep), nr))
        squad.units, go = order[:STAY], order[STAY:]
        self._free(go)
        self._onward(s, go, enemy)

    # --- his fighters ---

    def _meet(self, s, squad):
        """Whoever of his fighters has come close to one of them is met by the nearest of them, as many as win against him and
        those with him, until he has fallen or is far off again. Nobody goes in to one who stands near the keep, where all of
        his shooters hit them."""
        positions, kinds, foes = s["positions"], s["hostile_kinds"], self._foes(s)
        lord = self._lord(s, squad.enemy)
        far = {
            foe: min(apart(tile, positions[nr]) for nr in squad.units) for foe, tile in foes.items()
        }
        far = {
            foe: tiles
            for foe, tiles in far.items()
            if tiles <= STRIKES or apart(foes[foe], lord) > INSIDE
        }
        at_him = {}
        for nr in squad.units:
            what, foe = self.goal.get(nr, (None, None))
            if what == "foe":
                if far.get(foe, HELP + 1) <= HELP:
                    at_him.setdefault(foe, []).append(nr)
                else:
                    self._free([nr])
        met = []
        for foe in sorted((nr for nr in far if far[nr] <= CLOSE), key=lambda nr: (far[nr], nr)):
            met.append(foe)
            tile, those = foes[foe], {}
            mates = [other for other in met if apart(foes[other], foes[foe]) <= HELP]
            for other in mates:
                those[kinds[other]] = those.get(kinds[other], 0) + 1
            want = 1
            if not set(those) <= set(SHOOTERS):
                want = math.ceil(SURE * battle.needed(those, ASSASSIN, FIGHT))
            busy = [nr for other in mates for nr in at_him.get(other, ())]
            short = max(want - len(busy), foe not in at_him)
            others = [
                nr
                for nr in squad.units
                if apart(positions[nr], tile) <= HELP
                and not (self.goal.get(nr, ("",))[0] == "foe" and self.goal[nr][1] in at_him)
            ]
            others.sort(key=lambda nr, at=tile: (apart(positions[nr], at), nr))
            for nr in others[:short]:
                self._send(nr, ("foe", foe))
                at_him.setdefault(foe, []).append(nr)
