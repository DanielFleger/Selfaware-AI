"""SamurAI's strikes: assassins who tear the houses of an enemy's castle down and silence the guards who shoot at them.

What Daniel asked for on 25.12.2026: assassins and slaves as raiders from the start on, because a house is worth most then;
a unit that watches for enemies all the time and is at work on what matters most to the enemy; men who may be given up when
that brings more; an attack that is split up, and never several men at a house one of them fells.

Why assassins. In two probes of 26.12.2026 her slaves alone did not get through the shooters of a Snake: of 843 who went 703
fell, for 28 houses. One arrow kills a slave, an assassin stands ten. And shooters pass over an assassin who has none of
their soldiers within SEEN tiles (sight_terrain_rules.json, from the game's code). Twelve of them, sent by hand at tick
20,000 between 16 archers and 28 spearmen, bear that out (pfeile_auf_meuchelmoerder.txt): in 5,956 ticks in reach of an
archer, but with no soldier so near, they lost nothing. They tore down a farm, a quarry and an ox tether and struck three of
five blows at the market in the middle of the castle.

What a strike does:

  how many  (offer) as many as win against everybody who will stand at his castle when they get there, by the reckoning
            of a fight (battle.py) and by how a computer player's garrison grows (raid.GARRISON), and a few more for the
            arrows on the way
  the way   (_route) around his castle, out of reach of his shooters, to the place from which they will tear most down;
            a place farther off has to bring more. A few of them tear down what stands beside the way. At that place they
            wait for each other and go in together: what a castle takes off them in a tick hardly grows with their
            number, 113 health for two of them and 135 for ten and more (verlust_je_takt.txt)
  inside    (_inside) all of them go from one group of houses that stand together to the next, to the one that brings most
            in a tick. It is reckoned with the health they have left and with what each of his shooters takes off them, by
            how far they are from the lord: his shooters all run to the keep when they come (SHOTS). Among these houses
            every man takes the one that brings most for his time, and stays at it until it is down
  out       (_around) when no group is worth what those would lose who can still get out alive, they leave straight away
            from the lord and tear down what stands outside, one house after the other. They go in again when it pays
  help      whoever comes close to one of them is met by the nearest, AT_ONE at each: 14 of them who stood together felled
            eight spearmen for less than one man, and where they came upon three or four at a time they were beaten one
            after the other (im_nahkampf.txt). Nobody goes in to one who stands near the keep
  then      two of them stay: with a soldier of hers within 15 tiles he can build nothing but farms and huts anew, and what
            he builds they fell. The others go on to the next enemy

What came of it: from one saved game at tick 2,850 against two Snakes, 18 to 20 assassins at each, until tick 6,700
(versuche_vergleich.txt): with this tactic they felled houses worth 1,100 and 1,330 gold at one castle, 1,520 and 1,375 at
the other; when every man went for himself, straight at the castle, it was 265 at the one in each of three trials and 1,240
at the other.

Nobody goes at a lord: while she only defends and raids, the enemy is to stay alive (Daniel 25.12.2026).

Nothing here talks to the game: army.py turns what decide() returns into orders (Council), run.py says it.

What is NOT here: a way around his spearmen, who see them outside, too, and then his archers shoot at them as far as they
reach (wo_sind_seine_leute.txt); walls the assassins climb - they do, by themselves."""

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


battle = _beside("battle")
raid = _beside("raid")
FIGHT = battle.numbers()

ASSASSIN, LORD, SPEARMAN = 73, 55, 24  # source: ai/brain/situation.py, the unit table
BOWS = (22, 23, 70, 74)  # source: ai/brain/situation.py RANGE - they shoot BOW_REACH tiles
SHOOTERS = BOWS + (72, 76)  # source: the same table - slingers and fire throwers, too
BOW_REACH = 54  # source: shc-lexicon unit_ranges.json, base game

COSTS = 60  # source: shc-lexicon recruit_tables.json, gold at the mercenary post in the base game
BLOW = 70  # source: shc-lexicon siege_values.json - what a blow of an assassin takes off a house
ROUND = 93  # source: the hand test of 26.12.2026 (probe5_meuchelmoerder_handversuch.txt) - ticks between two blows: a quarry
# of 300 stood at 230, 160, 90 and 20
PACE = 16  # source: the same test - ticks for a tile on the march: 43 tiles in 700
WINDING = 1.2  # source: the same test - 140 tiles off as the crow flies, they were on their way for 2,700 ticks
HITPOINTS = {
    **dict.fromkeys((1, 3, 4, 5, 6, 7, 30, 31, 32, 33), 100),
    **dict.fromkeys((8, 12, 13, 14, 15, 16, 17, 18, 19, 20, 22, 23, 26, 28, 34, 35), 300),
    **{9: 500, 11: 500, 24: 500, 25: 500, 36: 400, 37: 800, 38: 1200},
}  # source: shc-lexicon data/research/shc_wiki/buildings/*.json, "health" in the base game (DAT_BUILDING_HP)
ARROW = 2.5  # source: belege/2026-12-26_raubzug/pfeile_auf_meuchelmoerder.txt - health an archer takes off them in a tick,
# however many of them he sees
STANDS = 800  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks an archer of the castle still
# stands once they are seen, in the middle; for so long she reckons with his arrows before she sends them

SEEN = 20  # source: shc-lexicon sight_terrain_rules.json - so near to one of his soldiers his shooters see an assassin
SPARE_TILES = 4  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: they gather so many tiles farther
# off, for a soldier who walks about
JOIN = 24  # source: own choice SAI 26.12.2026 - who is so near to her keep waits there for the next strike
CLOSE = 5  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: who fights hand to hand is their business
# when he is so near to one of them
HELP = 8  # source: own choice SAI 26.12.2026 - and who of them is so near to him turns on him. With 10 and 16 tiles they
# spent a third of their time on the way to spearmen (womit_verbracht.txt)
STRIKES = 2  # source: own choice SAI 26.12.2026 - so near he strikes at one of them already
AT_ONE = 3  # source: own choice SAI 26.12.2026 - so many go at one who comes: they fell a spearman in 42 ticks, about what
# she needs from one look to the next
SURE = 1.5  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: so many times the men who just win against
# a swordsman go at him
WALK = (
    PACE * WINDING
)  # ticks for a tile as the crow flies, in his castle, too (laufzeit_in_der_burg.txt: 17 to 21)
SHOTS = {
    "inside": 6.0,
    "ring": 2.7,
    "outside": 0.0,
}  # source: belege/2026-12-26_raubzug/verlust_nach_ring.txt - health each shooter of a castle takes off them in a tick, by how
# far they are from the lord: when they come, all of his shooters run to the keep (besatzung_im_schlag_probe7.txt)
INSIDE = 17  # source: the same file - up to so many tiles from him 4.9 to 8.5 for a shooter
RING = 23  # source: the same file - and up to so many 1.5 to 2.9. Farther off they lose nothing (womit_verbracht.txt)
AROUND = 8  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: houses whose middles are so near to each
# other are torn down in one go
ENTRIES = 16  # source: own choice SAI 26.12.2026 - so many places around a castle are looked at to go in from
AWAY = 6  # source: own choice SAI 26.12.2026 - so many tiles beyond RING these places are: his shooters on the keep stand up
# to 6 tiles from him, and from 20 tiles off they see nobody
STAGE = 16  # source: own choice SAI 26.12.2026 - tiles from one station to the next on the way around a castle: between two
# of them the game takes its own way
WORK = 1.3  # source: schlag_bilanz.txt - so many times ROUND it takes until a round of blows has felled its houses: they come
# one after the other
SORTIE = 450  # source: the same file - ticks of one man for each spearman who comes out at them: 8 of them at place 5 held
# up 14 men for 260 ticks, 12 at place 4 ten men for 550. In a tick it costs what it costs without them
# (verlust_nach_seite.txt)
PLANS = 800  # source: own choice SAI 26.12.2026 - a game month: so often they choose their way anew until they are near
FALLS = 4600  # source: own choice SAI 26.12.2026, read off one strike (schlag_bilanz.txt, trial v8a: 12 men with 67,460 health all
# together) and tried in the game from then on. It counts too many of them: of 64 troops 83 of 100 men were left when half of
# their health was gone, 66 when two thirds were, and the reckoning says all of them (wie_viele_leben_noch.txt)
GROWS = 12000  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: what falls 15 game months later is
# worth a third
SOON = 600  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: what is done so many ticks from now counts
# a third: men fall, and he builds anew
GOALS = 12  # source: own choice SAI 26.12.2026 - new goals at one look: the bridge hands an order on every two to three ticks
# (probe7_ucp3.log)
AGAIN = 60  # source: own choice SAI 26.12.2026 - ticks an assassin with a goal stands with nothing to do before he hears his
# order again: about half of the orders of probe 6 were never seen to be carried out (wie_schnell_kommt_ein_befehl.txt)
STAY = 2  # source: own choice SAI 26.12.2026 - so many stay at a castle that is torn down
SMALLEST = 6  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: with fewer no strike sets off - five
# fell a house of 300 in one round
LARGEST = 40  # source: Daniel 25.12.2026, of a match at its height: 40 assassins in one group and 40 in the next
TOGETHER = 0.8  # source: own choice SAI 26.12.2026 - this share of them stands at the tile where they gather
BACK = 3  # source: own choice SAI 26.12.2026 - who is so many tiles farther from his station than he was is on the way home
THERE = 10  # source: own choice SAI 26.12.2026 - so near to it counts as there
WAIT = 800  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: a game month without a new man at her
# keep, or after the first of them is at the tile where they gather - then they go on without the others
STUCK = 200  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks an assassin stands with nothing to
# do before his goal is taken for one he does not get at
AVOIDED = 2000  # source: own choice SAI 26.12.2026 - ticks for which nobody goes at such a goal
LORDS_REACH = 5  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: houses and fighters so near to an
# enemy lord are left alone. He takes 150 health a tick (ai/catalog/fight.json), no other unit so much
CASTLE = 40  # source: ai/brain/situation.py THREAT_RADIUS - who stands so near to a keep stands at that castle
LOOKED_AT = 40  # source: ai/brain/raid.py CANDIDATES - houses of his whose ways are looked at, the nearest first
NEAR_BY = 15  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: who comes by a house outside so near
# tears it down on the way
PAYS = 1  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: his houses have to be worth so many times
# what the assassins cost
SURVEY = 100  # source: own choice SAI 26.12.2026 - ticks for which she goes by one reckoning of the next strike

REASONS = (
    "strike_gathers",  # on the way to the place from which they go in, or waiting there for the others
    "strike_guards",  # at one of his fighters who has come close to them
    "strike_house",  # at a house, to tear it down
    "strike_leaves",  # out of his castle: what is left in it is worth less than they are; and on to a house outside
    "strike_holds",  # nothing is left to do: they stay near his castle, for what he builds anew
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


def falls(arrivals, blows):
    """In how many ticks a house falls after so many blows: each of these men, there after `arrivals` ticks, brings a blow in
    ROUND ticks, a part of it in a part of them."""
    at_it, since, left = 0, 0.0, float(blows)
    for at in sorted(arrivals):
        done = at_it * (at - since) / ROUND
        if done >= left:
            break
        at_it, since, left = at_it + 1, at, left - done
    return since + left * ROUND / at_it


def soon(ticks):
    """What a thing is worth that is done only so many ticks from now, against now."""
    return math.exp(-ticks / SOON)


def part(far):
    """In which part of his castle somebody is so many tiles from the lord."""
    return "inside" if far <= INSIDE else "ring" if far <= RING else "outside"


def beside(here, house):
    """The tile beside a house where somebody stands who has come to it from this tile."""
    return tuple(
        min(max(at, corner - 1), corner + house.side)
        for at, corner in zip(here, house.corner, strict=True)
    )


def middle(house):
    return tuple(at + house.side // 2 for at in house.corner)


def zone(lord, house):
    """In which part of his castle they stand who tear it down: they come from outside and strike it from there."""
    return part(off(lord, house) + house.side)


def grown(there, now, then):
    """Who stands at a computer player's castle at the tick `then`, when these stand there now: his shooters and his
    spearmen become more as in the middle one of the castles she has seen (raid.GARRISON)."""
    more = raid.garrison(True, then) / raid.garrison(True, now)
    new = round(raid.garrison(False, then) - raid.garrison(False, now))
    his = {kind: math.ceil(n * more) if kind in SHOOTERS else n for kind, n in there.items()}
    his[SPEARMAN] = his.get(SPEARMAN, 0) + new
    return his


class Squad:
    """Assassins who set off together: against whom, on which way, and whether they have gone in to him."""

    def __init__(self, units, enemy, route, tick, inside=False, far=0):
        self.units, self.enemy, self.sent = list(units), enemy, tick
        self.route = [
            tuple(tile) for tile in route
        ]  # the stations of the way; at the last one they gather and go in
        self.far = far  # the tiles of that way
        self.planned = tick  # when it was chosen
        self.at = {}  # assassin -> the station he goes to
        self.there = None  # the tick at which the first of them stood at the last station
        self.inside = inside
        self.done = (
            False  # whether they have left his castle again: nothing in it is worth it any more
        )
        self.outside = None  # the tick at which they chose their last way to a house outside
        self.group = set()  # inside: the houses they are at, all of them together

    @property
    def gather(self):
        return self.route[-1]


class Strikes:
    """Her assassins. decide() says for every one of them who is out what he does now; the others stay with her other
    fighters at home (army.py). It takes these things of the picture: "me", "tick", "positions", "kinds", "army", "home",
    "keeps", "enemies", "threats", "approaching", "hostile" and "hostile_kinds", "lord_tiles", "defence_kinds", "houses",
    "idle", "roads", "around" and "stands" (ai/brain/roads.py), "unreachable" - the enemy fighters her men could not get
    at - and "struck": enemy -> the assassins of her other places who are out against him."""

    def __init__(self):
        self.squads = []
        self.goal = {}  # assassin -> ("house", number) or ("foe", unit) he goes at
        self.house = {}  # house number -> raid.House as it was when she sent somebody: numbers are given out again
        self.still = {}  # assassin with a goal -> [since when he stands with nothing to do, when he last heard his order]
        self.again = (
            set()
        )  # assassins who are to hear their order again at this picture, though it is the same
        self.avoided = {}  # goal -> until when nobody goes there
        self.offered = None  # (tick, offer) of the last reckoning
        self.waiting = (0, 0)  # (since when, how many) assassins wait at her keep
        self.begun = False  # whether she has looked at a picture of this match
        self.sent = []  # the squads that set off at this picture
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
        """How many assassins it takes at his castle by the time they are there; 0 when that is no good."""
        there = s.get("defence_kinds", {}).get(enemy)
        if there is None or s.get("houses") is None:
            return 0
        far = apart(s["home"], s["keeps"][enemy]) * WALK
        his = grown(there, s["tick"], s["tick"] + far)
        bows = sum(number for kind, number in his.items() if kind in BOWS)
        arrows = math.ceil(bows * ARROW * STANDS / FIGHT["health"][ASSASSIN])
        size = max(SMALLEST, battle.needed(his, ASSASSIN, FIGHT) + arrows)
        worth = sum(house.worth for house in s["houses"].values() if self._stands(house, enemy))
        return size if size <= LARGEST and worth >= PAYS * size * COSTS else 0

    @staticmethod
    def _stands(house, enemy):
        return house.owner == enemy and house.kind != raid.CAMP and not house.burns

    # --- what they do ---

    def decide(self, s):
        """[(units, verb, what or where, reason, enemy)] for everybody who is on a strike."""
        self.sent, self.again = [], set()
        if s.get("houses") is None:
            return []
        self._look(s)
        self._beaten(s)
        if not self.begun:
            self._adopt(s)
            self.begun = True
        self._set_off(s)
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
            if gone and any(nr in positions and off(positions[nr], was) <= 2 for nr in men):
                # by their blows: one of them stood at it
                self.tally["razed"][was.kind] = self.tally["razed"].get(was.kind, 0) + 1
            if gone or now.burns:
                self._free(men)
        out = self.out
        self._free([nr for nr in self.goal if nr not in out])
        for nr in sorted(out):
            if nr not in s["idle"] or nr not in self.goal:
                self.still.pop(nr, None)
                continue
            since, heard = self.still.setdefault(nr, [tick, tick])
            if tick - since >= STUCK:
                goal = self.goal[nr]
                men = [other for other, his in self.goal.items() if his == goal]
                if all(other in s["idle"] for other in men):
                    self.avoided[goal] = tick + AVOIDED  # nobody of them gets at it
                    self._free(men)
                else:
                    self._free([nr])
            elif tick - heard >= AGAIN:
                self.still[nr][1] = tick
                self.again.add(nr)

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
        """The nearest other enemy who still has houses to tear down, or None."""
        here = s["positions"][raid.middle_of(squad.units, s["positions"])]
        others = [
            place
            for place in s["enemies"]
            if place != squad.enemy and place in s["keeps"] and self._houses(s, place)
        ]
        return min(others, key=lambda place: (apart(here, s["keeps"][place]), place), default=None)

    def _onward(self, s, units, enemy):
        """These go on from one castle to the next."""
        squad = self._squad(s, units, enemy)
        self.squads.append(squad)
        self.sent.append(squad)

    def _free(self, units):
        for nr in list(units):
            self.goal.pop(nr, None)
            self.still.pop(nr, None)

    def _send(self, nr, goal):
        if self.goal.get(nr) != goal:
            self.goal[nr] = goal
            self.still.pop(nr, None)

    def _roads(self, s, start, houses):
        """The ways from a tile to the nearest of these houses, {number: (tiles, when)}."""
        near = sorted(houses, key=lambda nr: (apart(houses[nr].corner, start), nr))[:LOOKED_AT]
        return s["roads"](start, {nr: houses[nr] for nr in near}) if near else {}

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

    @staticmethod
    def _eyes(s):
        """The tiles of everybody whose nearness shows an assassin to his shooters."""
        return [*s["hostile"].values(), *s["lord_tiles"].values()]

    def _gather(self, s, units, enemy, houses):
        """The last tile on the way to the first of these houses from which none of his soldiers is near enough to see
        them."""
        start = s["positions"][raid.middle_of(units, s["positions"])]
        roads = self._roads(s, start, houses)
        if not roads:
            return start
        tiles, eyes = min(roads.values(), key=lambda road: road[1][-1])[0], self._eyes(s)
        seen = [any(apart(tile, eye) <= SEEN + SPARE_TILES for eye in eyes) for tile in tiles]
        # those who go on from a castle that is torn down start before the eyes of the lord who is left there
        first = seen.index(False) if False in seen else 0
        last = seen.index(True, first) - 1 if True in seen[first:] else len(tiles) - 1
        return tuple(tiles[max(first, last)])

    def _lead(self, s, squad):
        """The orders of one squad."""
        positions, foes = s["positions"], self._foes(s)
        houses = self._houses(s, squad.enemy)
        # a house his lord has come to is nobody's goal any more, nor is one of the enemy they come from
        self._free(
            [
                nr
                for nr in squad.units
                if self.goal.get(nr, ("foe",))[0] == "house" and self.goal[nr][1] not in houses
            ]
        )
        self._meet(s, squad, foes)
        if not squad.inside and not squad.done:
            self._on_the_way(s, squad, houses)
        if squad.inside:
            self._inside(s, squad, houses)
        if squad.done:
            self._around(s, squad, houses)
        by_goal = {}
        for nr in squad.units:
            by_goal.setdefault(self.goal.get(nr), []).append(nr)
        loose = by_goal.pop(None, [])
        if loose and by_goal and (squad.inside or squad.done):
            # nothing is left for these: they lend a hand where the nearest of the others are at work
            for nr in loose:
                nearest = {
                    goal: min(apart(positions[nr], positions[other]) for other in men)
                    for goal, men in by_goal.items()
                }
                goal = min(nearest, key=lambda goal, far=nearest: (far[goal], goal))
                self._send(nr, goal)
            for nr in loose:
                by_goal[self.goal[nr]].append(nr)
            loose = []
        orders = []
        for goal, men in sorted(by_goal.items()):
            if goal[0] == "house":
                orders.append((sorted(men), "raze", goal[1], "strike_house", squad.enemy))
            else:
                orders.append((sorted(men), "attack", goal[1], "strike_guards", squad.enemy))
        if loose:
            for station, men in sorted(self._stations(s, squad, loose).items()):
                reason = "strike_holds" if squad.outside is None else "strike_leaves"
                reason = reason if squad.done else "strike_gathers"
                orders.append((men, "move", station, reason, squad.enemy))
        return orders

    def _on_the_way(self, s, squad, houses):
        """Until they are all where they go in: whoever comes by a house outside, where nobody shoots, tears it down. Then all
        of them go in at once: what his castle takes off them in a tick hardly grows with their number
        (verlust_je_takt.txt)."""
        positions, lord = s["positions"], self._lord(s, squad.enemy)
        near = min(apart(positions[nr], lord) for nr in squad.units)
        if s["tick"] - squad.planned >= PLANS and near > RING + AWAY + STAGE:
            again = self._squad(s, squad.units, squad.enemy)  # he has built on since they set off
            squad.route, squad.at, squad.planned = again.route, {}, s["tick"]
            if again.far < squad.far:  # who gets no nearer goes in as he is, sooner or later
                squad.far, squad.sent = again.far, s["tick"]
        out = {nr: house for nr, house in houses.items() if zone(lord, house) == "outside"}
        self._work(
            s, squad, out, NEAR_BY, len(squad.units) - math.ceil(TOGETHER * len(squad.units))
        )
        free = [nr for nr in squad.units if nr not in self.goal]
        squad.inside = self._gathered(s, squad, free)

    def _route(self, s, units, enemy):
        """The stations on the way to the place around his castle from which they tear most down before they have fallen, and
        how many tiles that is. The way keeps out of reach of his shooters: passing his keep cost four strikes of
        26.12.2026 most of their men before they were at the first house (versuche_schlag.txt)."""
        lord, here = self._lord(s, enemy), s["positions"][raid.middle_of(units, s["positions"])]
        houses = self._houses(s, enemy)
        inner = {nr: house for nr, house in houses.items() if zone(lord, house) != "outside"}
        wide = RING + AWAY
        # around him on a square: from the middle of one side on
        corner = [(k * 2 / (ENTRIES // 4) - 1) * wide for k in range(ENTRIES // 4)]
        square = [(wide, at) for at in corner] + [(-at, wide) for at in corner]
        square += [(-x, -y) for x, y in square]
        entries = [(round(lord[0] + x), round(lord[1] + y)) for x, y in square]
        out = self._out(s, here)
        ways = s["around"](out, entries, self._shut(s, out)) if inner and "around" in s else {}
        then = s["tick"] + apart(here, lord) * WALK
        hurt, blades = self._hurt(s, enemy, then), self._blades(s, enemy, then)
        health = self._health(s, units)
        best, most = None, 0.0
        for entry, tiles in sorted(ways.items()):
            gold = self._played(inner, lord, entry, len(units), health, hurt, blades)
            worth = gold * math.exp(-len(tiles) * WALK / GROWS)
            if worth > most:
                best, most = tiles, worth
        if not best:
            gather = self._gather(s, units, enemy, houses)
            return [gather], apart(here, gather)
        return [*([out] if out != here else []), *best[STAGE:-STAGE:STAGE], best[-1]], len(best)

    def _out(self, s, here):
        """The tile from which their way leads: where they stand, or, in reach of the shooters around an enemy lord, a tile
        out of it that somebody can stand on - straight away from him, or the nearest one to that."""
        stands = s.get("stands") or (lambda tile: True)
        for place in s["enemies"]:
            if place in s["keeps"] and self._hurt(s, place)["inside"]:
                lord, wide = self._lord(s, place), RING + AWAY
                far = apart(here, lord)
                if far <= RING + 2:
                    out = tuple(
                        round(at + (now - at) * wide / max(far, 1))
                        for now, at in zip(here, lord, strict=True)
                    )
                    if stands(out):
                        return out
                    side = range(-wide, wide + 1)
                    edge = {(x, y) for x in side for y in side if max(abs(x), abs(y)) == wide}
                    found = [tile for x, y in edge if stands(tile := (lord[0] + x, lord[1] + y))]
                    return min(found, key=lambda tile: (apart(tile, out), tile), default=here)
        return here

    def _shut(self, s, here):
        """The tiles their ways keep out of: those in reach of the shooters around each enemy lord. Who stands in reach of
        them comes no nearer."""
        found = []
        for place in s["enemies"]:
            if place in s["keeps"] and self._hurt(s, place)["inside"]:
                x, y = self._lord(s, place)
                reach = min(RING + 2, apart(here, (x, y)) - 1)
                found += [
                    (a, b)
                    for a in range(x - reach, x + reach + 1)
                    for b in range(y - reach, y + reach + 1)
                ]
        return found

    @staticmethod
    def _health(s, units):
        """The health of these assassins all together, as her own list shows it."""
        full = FIGHT["health"][ASSASSIN]
        return sum(s.get("health", {}).get(nr, full) for nr in units)

    @staticmethod
    def _blades(s, enemy, then=None):
        """How many of his fighters come out at them hand to hand, now or at a tick to come."""
        his = s.get("defence_kinds", {}).get(enemy) or {}
        if then is not None:
            his = grown(his, s["tick"], then)
        return sum(number for kind, number in his.items() if kind not in SHOOTERS)

    @staticmethod
    def _hurt(s, enemy, then=None):
        """What all of his shooters together take off them in a tick, in each part of his castle - now, or at a tick to
        come."""
        his = s.get("defence_kinds", {}).get(enemy) or {}
        if then is not None:
            his = grown(his, s["tick"], then)
        shooters = sum(number for kind, number in his.items() if kind in SHOOTERS)
        return {where: shooters * takes for where, takes in SHOTS.items()}

    def _played(self, houses, lord, at, men, health, hurt, blades=0):
        """What so many of them tear down who go in from this tile, group by group, until they have fallen - and what those are
        worth who have not. Of a group they do not live to finish a part counts."""
        gold, left = 0, dict(houses)
        while left and health > 0:
            men = math.ceil(self._alive(men, health))
            group, first, costs = self._group(left, lord, at, men, health, hurt, blades)
            if not group:
                break
            gold += sum(left[nr].worth for nr in group) * min(1, health / max(costs, 1))
            health, blades, at = health - costs, 0, beside(at, left[first])
            left = {nr: house for nr, house in left.items() if nr not in group}
        return gold + COSTS * self._alive(men, health - self._leaving(lord, at, hurt))

    def _inside(self, s, squad, houses):
        """Inside all of them go together from one group of houses to the next: they are hit little less when they are few,
        and his spearmen come upon all of them at once. When no group is worth it any more they leave: whoever comes
        out goes on tearing down what stands outside, where nobody shoots at him."""
        squad.group = {nr for nr in squad.group if nr in houses}
        if not squad.group:
            squad.group = self._next(s, squad, houses)
        if squad.group:
            self._work(s, squad, {nr: houses[nr] for nr in squad.group})
        else:
            squad.inside, squad.done, squad.outside = False, True, None

    def _next(self, s, squad, houses):
        """Which of these houses in his castle they go at next, from where they stand and with the health they have; none when
        they had better leave, or stay out."""
        lord, positions = self._lord(s, squad.enemy), s["positions"]
        here = positions[raid.middle_of(squad.units, positions)]
        inner = {nr: house for nr, house in houses.items() if zone(lord, house) != "outside"}
        men, health = len(squad.units), self._health(s, squad.units)
        hurt, blades = self._hurt(s, squad.enemy), self._blades(s, squad.enemy)
        return self._group(inner, lord, here, men, health, hurt, blades)[0]

    def _around(self, s, squad, houses):
        """Those who are done with his castle: they tear down what stands outside of it, one house after the other, and on the
        way from one to the next they keep out of reach of his shooters."""
        lord, positions = self._lord(s, squad.enemy), s["positions"]
        out = {nr: house for nr, house in houses.items() if zone(lord, house) == "outside"}
        self._work(s, squad, out, NEAR_BY)
        if any(nr in self.goal for nr in squad.units):
            return
        here = positions[raid.middle_of(squad.units, positions)]
        if (
            squad.outside is not None
            and apart(here, squad.gather) > THERE
            and s["tick"] - squad.outside < 2 * squad.far * WALK + WAIT
        ):
            return
        start = self._out(s, here)
        goals = sorted({beside(start, house) for house in out.values()})
        ways = s["around"](start, goals, self._shut(s, start)) if goals and "around" in s else {}
        if ways:
            tiles = min(ways.values(), key=len)
            first = [start] if start != here else []
            squad.route, squad.far = [*first, *tiles[STAGE:-STAGE:STAGE], tiles[-1]], len(tiles)
            squad.at, squad.outside = {}, s["tick"]
        elif start != here:
            squad.route, squad.far = [start], apart(here, start)
            squad.at, squad.outside = {}, s["tick"]
        else:  # nothing stands outside that they get to
            squad.group = self._next(s, squad, houses)
            if squad.group:  # he has built anew, or fewer of his shooters are left
                squad.inside, squad.done = True, False
                self._work(s, squad, {nr: houses[nr] for nr in squad.group})
                return
            squad.route, squad.at, squad.outside = [self._stay(s, squad)], {}, None
            self._go_on(s, squad)

    @staticmethod
    def _alive(men, health):
        """How many of so many men are left when all of them together have so much health."""
        return max(0.0, min(men, health / FALLS))

    @staticmethod
    def _leaving(lord, at, hurt):
        """The health it costs all of them to leave his castle from this tile, straight away from him."""
        far = apart(at, lord)
        return sum(hurt[part(tiles)] for tiles in range(far + 1, RING + 1)) * WALK

    def _group(self, houses, lord, here, men, health, hurt, blades=0):
        """The houses so many of them, with so much health left all together, go at next from this tile: one of them and those
        within AROUND tiles of it that stand no nearer to the lord, so that they bring most in a tick. Whoever gets out of
        his castle again is worth his price, so a group has to bring more than they lose who would come out if they left
        now; of what costs more health than they have a part counts. How near to him they come depends on the side they
        come from. `blades`: his spearmen who still come out at them, and they fight them where they come nearest to him.
        -> (the houses, the first of them, the health it costs); no houses when they had better leave."""
        best, most = (set(), None, 0.0), 0.0
        saved = COSTS * self._alive(men, health - self._leaving(lord, here, hurt))
        order = ("inside", "ring", "outside")
        stand = {nr: beside(here, house) for nr, house in houses.items()}
        where = {nr: order.index(part(apart(tile, lord))) for nr, tile in stand.items()}
        for number, house in houses.items():
            group = [
                nr
                for nr, other in houses.items()
                if apart(middle(other), middle(house)) <= AROUND and where[nr] >= where[number]
            ]
            rounds = math.ceil(sum(blows_for(houses[nr]) for nr in group) / men)
            moves = max(0, math.ceil(len(group) / men) - 1)
            work, sortie = moves * AROUND * WALK + rounds * ROUND * WORK, blades * SORTIE / men
            steps = apart(here, stand[number])
            way = [
                part(
                    max(
                        abs(a + (b - a) * n / steps - at)
                        for a, b, at in zip(here, stand[number], lord, strict=True)
                    )
                )
                for n in range(1, steps + 1)
            ]
            deepest = min([*way, order[where[number]]], key=order.index)
            costs = sum(hurt[at] for at in way) * WALK + work * hurt[order[where[number]]]
            costs += sortie * hurt[deepest]
            gold = sum(houses[nr].worth for nr in group) * min(1, health / max(costs, 1))
            then = health - costs - self._leaving(lord, stand[number], hurt)
            gold += COSTS * self._alive(men, then) - saved
            brings = gold / (steps * WALK + work + sortie)
            if brings > most:
                best, most = (set(group), number, costs), brings
        return best

    @staticmethod
    def _lord(s, enemy):
        """Where his lord stands: there his shooters gather."""
        return s["lord_tiles"].get(enemy) or s["keeps"][enemy]

    def _stations(self, s, squad, men):
        """{tile: who goes there now}: each of them goes from station to station. A man who stands at his station or walks away
        from it hears his order again: the game sends a man who has never fought back to where he was raised as soon as
        he has come to where he was sent (in a trial of 26.12.2026 eight of twelve walked home from before the castle).
        Whoever has been in a castle stays where he is told to."""
        found, holds = {}, squad.done and squad.outside is None
        for nr in men:
            here, (at, nearest) = s["positions"][nr], squad.at.get(nr, (0, None))
            while at < len(squad.route) - 1 and apart(here, squad.route[at]) <= THERE:
                at, nearest = at + 1, None
            far = apart(here, squad.route[at])
            stands = nr in s["idle"] and not holds
            if stands or (nearest is not None and far > nearest + BACK):
                self.again.add(nr)
                nearest = far
            squad.at[nr] = at, far if nearest is None else min(far, nearest)
            found.setdefault(squad.route[at], []).append(nr)
        return found

    def _go_on(self, s, squad):
        """They are done with a castle: all but STAY of them set off against the nearest enemy who still has houses to tear
        down, if they are enough for a strike."""
        units, positions = squad.units, s["positions"]
        enemy = self._nearest(s, squad)
        if len(units) - STAY < SMALLEST or enemy is None:
            return
        keep = s["keeps"][squad.enemy]
        order = sorted(units, key=lambda nr: (apart(positions[nr], keep), nr))
        squad.units, go = order[:STAY], order[STAY:]
        self._onward(s, go, enemy)

    def _gathered(self, s, squad, men):
        """Whether they begin: most of them stand at the tile where they gather, or they have waited long enough for the
        others - or for a way there. `men`: who may be counted."""
        there = [nr for nr in men if apart(s["positions"][nr], squad.gather) <= THERE]
        if there and squad.there is None:
            squad.there = s["tick"]
        if len(there) >= TOGETHER * len(squad.units):
            return True
        late = s["tick"] - squad.sent >= 2 * squad.far * WALK + WAIT
        return late or (squad.there is not None and s["tick"] - squad.there >= WAIT)

    @staticmethod
    def _takes(kind):
        """How many of them go at one of his fighters."""
        return (
            1
            if kind in SHOOTERS
            else max(AT_ONE, math.ceil(SURE * battle.needed({kind: 1}, ASSASSIN, FIGHT)))
        )

    def _meet(self, s, squad, foes):
        """Whoever of his fighters has come close to one of them: the nearest of them turn on him and stay at him until he has
        fallen or is far off again. Nobody goes in to one who stands near the keep, where all of his shooters hit them."""
        positions, kinds = s["positions"], s["hostile_kinds"]
        far = {
            foe: min(apart(tile, positions[nr]) for nr in squad.units) for foe, tile in foes.items()
        }
        lord = self._lord(s, squad.enemy)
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
        for foe in sorted((nr for nr in far if far[nr] <= CLOSE), key=lambda nr: (far[nr], nr)):
            tile, short = foes[foe], self._takes(kinds[foe]) - len(at_him.get(foe, ()))
            others = [
                nr
                for nr in squad.units
                if apart(positions[nr], tile) <= HELP
                and not (nr in self.goal and self.goal[nr][1] in at_him)
            ]
            others.sort(key=lambda nr, at=tile: (apart(positions[nr], at), nr))
            for nr in others[: max(0, short)]:
                self._send(nr, ("foe", foe))
                at_him.setdefault(foe, []).append(nr)

    def _work(self, s, squad, houses, near=None, most=None):
        """Those with nothing to do: each takes the house that brings most for his time, alone or with those who are at
        it. `near`: only houses so many tiles from him. `most`: so many of them at a time have a goal."""
        positions = s["positions"]
        free = [nr for nr in squad.units if nr not in self.goal]
        most = len(squad.units) if most is None else most
        if not free:
            return
        blows = {nr: blows_for(house) for nr, house in houses.items()}
        men = {}
        for nr, (what, number) in self.goal.items():
            if what == "house" and nr in positions:
                men.setdefault(number, []).append(nr)

        def way(nr, number):
            """The ticks this man walks to a house."""
            return max(0, off(positions[nr], houses[number]) - 1) * WALK

        there = {number: [way(nr, number) for nr in men.get(number, ())] for number in houses}
        before = {
            number: soon(falls(ways, blows[number])) if ways else 0.0
            for number, ways in there.items()
        }

        def brings(nr, number):
            """Gold for a tick of this man when he goes at this house, too."""
            done = falls([*there[number], way(nr, number)], blows[number])
            return houses[number].worth * (soon(done) - before[number]) / max(done, 1)

        rates = {
            (nr, number): brings(nr, number)
            for number in houses
            if len(there[number]) < blows[number]
            for nr in free
            if near is None or off(positions[nr], houses[number]) <= near
        }
        given = set()
        while rates:
            nr, number = max(rates, key=lambda pair: (rates[pair], pair))
            if rates[nr, number] <= 0 or sum(nr in self.goal for nr in squad.units) >= most:
                break
            self._send(nr, ("house", number))
            self.house[number] = houses[number]
            given.add(number)
            there[number].append(way(nr, number))
            before[number] = soon(falls(there[number], blows[number]))
            full = len(there[number]) >= blows[number]
            for other, its in list(rates):
                if other == nr or (its == number and full):
                    del rates[other, its]
                elif its == number:
                    rates[other, its] = brings(other, its)
                elif len(given) >= GOALS and its not in given:
                    del rates[other, its]

    def _stay(self, s, squad):
        """Where they wait when nothing is left to do: where they stand, as long as no archer who sees them there shoots so
        far; else at the tile where they gathered before they went in."""
        here = s["positions"][raid.middle_of(squad.units, s["positions"])]
        if apart(here, squad.gather) <= THERE:
            here = squad.gather  # they stand there already: no new order at every picture
        kinds = s["hostile_kinds"]
        seen = any(apart(here, eye) <= SEEN for eye in self._eyes(s))
        shot = any(
            kinds.get(nr) in BOWS and math.dist(tile, here) <= BOW_REACH
            for nr, tile in s["hostile"].items()
        )
        return squad.gather if seen and shot else tuple(here)
