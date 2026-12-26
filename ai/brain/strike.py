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
  the way   all of them to the last tile of the way that no soldier of his sees; there they wait for each other
  work      then every man takes what brings most for his time: a house for what it costs him (raid.WORTH), a shooter for
            the health he would still have taken off them (SAVES). He stays at it until it is done. In probe 6
            (26.12.2026) they were sent to and fro between guards 30 tiles apart, and at one castle they spent 145 of
            28,734 ticks tearing down (schlag_genau.txt). Played out without the game at seven castles of a Snake as the
            probes recorded them, 102 men led like this tore down 10,350 of 12,900 gold in 3,000 ticks, led as before
            5,567; 35 of them fell, not 48 (nachspiel_taktik.txt)
  help      seen, they have most of his spearmen upon them within 300 ticks. Whoever comes close to one of them is met by
            the nearest, AT_ONE at each: 14 of them who stood together felled eight spearmen for less than one man, and
            where they came upon three or four at a time they were beaten one after the other (im_nahkampf.txt)
  then      the fighters who are left in the castle, except beside the lord. Two of them stay: with a soldier of hers
            within 15 tiles he can build nothing but farms and huts anew, and what he builds they fell. The others go on
            to the next enemy

Nobody goes at a lord: while she only defends and raids, the enemy is to stay alive (Daniel 25.12.2026).

Nothing here talks to the game: army.py turns what decide() returns into orders (Council), run.py says it.

What is NOT here: a way around his soldiers (they walk the way the game takes and stop before it is seen); walls the
assassins climb - they do, by themselves; what their health is."""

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
CLOSE = 10  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: who fights hand to hand is their business
# when he is so near to one of them
HELP = 16  # source: own choice SAI 26.12.2026 - and who of them is so near to him turns on him: a spearman walks 25 ticks for
# a tile (wann_kommen_die_lanzen.txt), they 19
AT_ONE = 3  # source: own choice SAI 26.12.2026 - so many go at one who comes: they fell a spearman in 42 ticks, about what
# she needs from one look to the next
SURE = 1.5  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: so many times the men who just win against
# a swordsman go at him
WALK = (
    PACE * WINDING
)  # ticks for a tile as the crow flies, in his castle, too (laufzeit_in_der_burg.txt: 17 to 21)
SAVES = {
    **dict.fromkeys(BOWS, 4.8),
    72: 6.7,
    76: 6.7,
}  # source: treffer_nach_entfernung.txt - health a shooter takes off them in a tick, an archer from up to 14 tiles, a slinger
# from up to 22; a fire thrower is taken for a slinger, not measured
REST = 800  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks a shooter would have gone on shooting
HEALTH_WORTH = 0.02  # source: own choice SAI 26.12.2026 - gold for a point of their health: a man costs 60 and tears down 250
# more in his time, for 15,000 points
SOON = 600  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: what is done so many ticks from now counts
# a third: men fall, and he mends what still stands
GOALS = 6  # source: own choice SAI 26.12.2026 - new goals at one look: the bridge hands the orders on one after the other
AGAIN = 60  # source: own choice SAI 26.12.2026 - ticks an assassin with a goal stands with nothing to do before he hears his
# order again: about half of the orders of probe 6 were never seen to be carried out (wie_schnell_kommt_ein_befehl.txt)
STAY = 2  # source: own choice SAI 26.12.2026 - so many stay at a castle that is torn down
SMALLEST = 6  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: with fewer no strike sets off - five
# fell a house of 300 in one round
LARGEST = 40  # source: Daniel 25.12.2026, of a match at its height: 40 assassins in one group and 40 in the next
TOGETHER = 0.8  # source: own choice SAI 26.12.2026 - this share of them stands at the tile where they gather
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
PAYS = 1  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: his houses have to be worth so many times
# what the assassins cost
SURVEY = 100  # source: own choice SAI 26.12.2026 - ticks for which she goes by one reckoning of the next strike

REASONS = (
    "strike_gathers",  # on the way to the tile before his castle that nobody sees, or waiting there for the others
    "strike_guards",  # at one of his fighters: he comes at them, or he shoots at them
    "strike_house",  # at a house, to tear it down
    "strike_hunt",  # no house is left that is worth it: at a fighter of his who is still there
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


def grown(there, now, then):
    """Who stands at a computer player's castle at the tick `then`, when these stand there now: his shooters and his
    spearmen become more as in the middle one of the castles she has seen (raid.GARRISON)."""
    more = raid.garrison(True, then) / raid.garrison(True, now)
    new = round(raid.garrison(False, then) - raid.garrison(False, now))
    his = {kind: math.ceil(n * more) if kind in SHOOTERS else n for kind, n in there.items()}
    if new > 0:
        his[SPEARMAN] = his.get(SPEARMAN, 0) + new
    return his


class Squad:
    """Assassins who set off together: against whom, where they gather, and whether they are at work in his castle."""

    def __init__(self, units, enemy, gather, tick, at_work=False, far=0):
        self.units, self.enemy, self.gather, self.sent = list(units), enemy, gather, tick
        self.at_work = at_work
        self.far = far  # tiles from where they set off to the tile where they gather
        self.there = None  # the tick at which the first of them stood at the tile where they gather


class Strikes:
    """Her assassins. decide() says for every one of them who is out what he does now; the others stay with her other
    fighters at home (army.py). It takes these things of the picture: "me", "tick", "positions", "kinds", "army", "home",
    "keeps", "enemies", "threats", "approaching", "hostile" and "hostile_kinds", "lord_tiles", "defence_kinds", "houses",
    "idle", "roads" (ai/brain/roads.py), "unreachable" - the enemy fighters her men could not get at - and "struck": enemy
    -> the assassins of her other places who are out against him."""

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
            self.squads.append(Squad(units, enemy, here, s["tick"], at_work=True))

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
        gather = self._gather(s, near, offer[0])
        squad = Squad(near, offer[0], gather, tick, far=apart(s["home"], gather))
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
        for goal in set(self.goal.values()):
            men = [nr for nr, his in self.goal.items() if his == goal]
            if goal[0] == "house":
                was, now = self.house[goal[1]], s["houses"].get(goal[1])
                gone = now is None or (now.kind, now.corner) != (was.kind, was.corner)
                if gone and any(nr in positions and off(positions[nr], was) <= 2 for nr in men):
                    # by their blows: one of them stood at it
                    self.tally["razed"][was.kind] = self.tally["razed"].get(was.kind, 0) + 1
                if gone or now.burns:
                    self._free(men)
            elif goal[1] not in s["hostile"] or goal[1] in s.get("unreachable", ()):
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
        """The enemy fighters they may go at: {unit: tile}. Nobody who stands beside his lord."""
        lords, kinds = list(s["lord_tiles"].values()), s["hostile_kinds"]
        return {
            nr: tile
            for nr, tile in s["hostile"].items()
            if kinds.get(nr) in FIGHT["health"]
            and kinds[nr] != LORD
            and nr not in s.get("unreachable", ())
            and ("foe", nr) not in self.avoided
            and all(apart(tile, lord) > LORDS_REACH for lord in lords)
        }

    @staticmethod
    def _eyes(s):
        """The tiles of everybody whose nearness shows an assassin to his shooters."""
        return [*s["hostile"].values(), *s["lord_tiles"].values()]

    def _gather(self, s, units, enemy):
        """The last tile on the way to the first of his houses from which none of his soldiers is near enough to see
        them."""
        start = s["positions"][raid.middle_of(units, s["positions"])]
        roads = self._roads(s, start, self._houses(s, enemy))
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
        if not squad.at_work:
            if self._gathered(s, squad):
                squad.at_work = True
            elif any(apart(squad.gather, eye) <= SEEN for eye in self._eyes(s)):
                squad.gather = self._gather(s, squad.units, squad.enemy)
        self._meet(s, squad, foes)
        if squad.at_work:
            houses = self._houses(s, squad.enemy)
            self._work(s, squad, foes, houses)
            if not any(nr in self.goal for nr in squad.units):
                self._hunt(s, squad, foes)
        by_goal = {}
        for nr in squad.units:
            by_goal.setdefault(self.goal.get(nr), []).append(nr)
        loose = by_goal.pop(None, [])
        if loose and by_goal and squad.at_work:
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
                why = "strike_hunt" if squad.at_work and not houses else "strike_guards"
                orders.append((sorted(men), "attack", goal[1], why, squad.enemy))
        if loose and squad.at_work:
            loose = self._go_on(s, squad)
            squad.gather = self._stay(s, squad)
            orders.append((loose, "move", squad.gather, "strike_holds", squad.enemy))
        elif loose:
            orders.append((loose, "move", squad.gather, "strike_gathers", squad.enemy))
        return orders

    def _go_on(self, s, squad):
        """Nothing is left to do for a squad: all but STAY of them set off against the nearest enemy who still has houses to
        tear down, if they are enough for a strike. -> those who stay"""
        units, positions, keeps = squad.units, s["positions"], s["keeps"]
        here = positions[raid.middle_of(units, positions)]
        others = [
            place
            for place in s["enemies"]
            if place != squad.enemy and place in keeps and self._houses(s, place)
        ]
        if len(units) - STAY < SMALLEST or not others:
            return units
        enemy = min(others, key=lambda place: (apart(here, keeps[place]), place))
        keep = keeps.get(squad.enemy, here)
        order = sorted(units, key=lambda nr: (apart(positions[nr], keep), nr))
        squad.units, go = order[:STAY], order[STAY:]
        gather = self._gather(s, go, enemy)
        onward = Squad(go, enemy, gather, s["tick"], far=apart(here, gather))
        self.squads.append(onward)
        self.sent.append(onward)
        return squad.units

    def _gathered(self, s, squad):
        """Whether they begin: most of them stand at the tile where they gather, or they have waited long enough for the
        others - or for a way there."""
        there = [nr for nr in squad.units if apart(s["positions"][nr], squad.gather) <= THERE]
        if there and squad.there is None:
            squad.there = s["tick"]
        if len(there) >= TOGETHER * len(squad.units):
            return True
        late = s["tick"] - squad.sent >= 2 * squad.far * WALK + WAIT
        return late or (squad.there is not None and s["tick"] - squad.there >= WAIT)

    @staticmethod
    def _takes(kind):
        """How many of them go at one who fights hand to hand."""
        return max(AT_ONE, math.ceil(SURE * battle.needed({kind: 1}, ASSASSIN, FIGHT)))

    def _meet(self, s, squad, foes):
        """Whoever fights hand to hand and has come close to one of them: the nearest of them turn on him and stay at him
        until he has fallen or is far off again."""
        positions, kinds = s["positions"], s["hostile_kinds"]
        blades = {nr: tile for nr, tile in foes.items() if kinds[nr] not in SHOOTERS}
        far = {
            foe: min(apart(tile, positions[nr]) for nr in squad.units)
            for foe, tile in blades.items()
        }
        at_him = {}
        for nr in squad.units:
            what, foe = self.goal.get(nr, (None, None))
            if what == "foe" and foe in blades:
                if far[foe] <= HELP:
                    at_him.setdefault(foe, []).append(nr)
                else:
                    self._free([nr])
        for foe in sorted((nr for nr in far if far[nr] <= CLOSE), key=lambda nr: (far[nr], nr)):
            tile, short = blades[foe], self._takes(kinds[foe]) - len(at_him.get(foe, ()))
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

    def _work(self, s, squad, foes, houses):
        """Those with nothing to do: each takes what brings most for his time - a house to tear down, alone or with those who
        are at it, or a shooter nobody is at yet."""
        positions, kinds, keep = s["positions"], s["hostile_kinds"], s["keeps"].get(squad.enemy)
        free = [nr for nr in squad.units if nr not in self.goal]
        if not free:
            return
        men = {}
        for nr, goal in self.goal.items():
            men.setdefault(goal, []).append(nr)
        work = {("house", nr): (house.worth, blows_for(house)) for nr, house in houses.items()}
        for foe, tile in foes.items():
            his = keep is not None and apart(tile, keep) <= CASTLE
            near = his or any(apart(tile, positions[nr]) <= SEEN for nr in squad.units)
            if near and kinds[foe] in SAVES and ("foe", foe) not in men:
                work["foe", foe] = (SAVES[kinds[foe]] * REST * HEALTH_WORTH, 0)

        def way(nr, goal):
            """The ticks this man walks there."""
            what, number = goal
            if what == "house":
                return max(0, off(positions[nr], houses[number]) - 1) * WALK
            return max(0, apart(positions[nr], foes[number]) - 1) * WALK

        there, before = {}, {}
        for goal, (_worth, blows) in work.items():
            there[goal] = [way(nr, goal) for nr in men.get(goal, ()) if nr in positions]
            before[goal] = soon(falls(there[goal], blows)) if there[goal] else 0.0

        def brings(nr, goal):
            """Gold for a tick of this man when he goes at it, too."""
            worth, blows = work[goal]
            if blows:
                done = falls([*there[goal], way(nr, goal)], blows)
            else:
                foe = kinds[goal[1]]
                done = way(nr, goal) + FIGHT["health"][foe] / FIGHT["melee"][ASSASSIN][foe]
            return worth * (soon(done) - before[goal]) / max(done, 1)

        rates = {(nr, goal): brings(nr, goal) for goal in work for nr in free}
        given = set()
        while rates:
            nr, goal = max(rates, key=lambda pair: (rates[pair], pair))
            if rates[nr, goal] <= 0:
                break
            self._send(nr, goal)
            given.add(goal)
            free.remove(nr)
            if goal[0] == "house":
                self.house[goal[1]] = houses[goal[1]]
                there[goal].append(way(nr, goal))
                before[goal] = soon(falls(there[goal], work[goal][1]))
            full = goal[0] == "foe" or len(there[goal]) >= work[goal][1]
            for other, its in list(rates):
                if other == nr or (its == goal and full):
                    del rates[other, its]
                elif its == goal:
                    rates[other, its] = brings(other, its)
                elif len(given) >= GOALS and its not in given:
                    del rates[other, its]

    def _hunt(self, s, squad, foes):
        """Nothing is left to tear down: all of them at the nearest fighter who is still in his castle."""
        keep, positions = s["keeps"].get(squad.enemy), s["positions"]
        here = positions[raid.middle_of(squad.units, positions)]
        left = [nr for nr, tile in foes.items() if keep and apart(tile, keep) <= CASTLE]
        if left:
            foe = min(left, key=lambda nr: (apart(foes[nr], here), nr))
            for nr in squad.units:
                self._send(nr, ("foe", foe))

    def _stay(self, s, squad):
        """Where they wait when nothing is left to do: where they stand, as long as no archer who sees them there shoots so
        far; else at the tile before his castle that nobody sees."""
        here = s["positions"][raid.middle_of(squad.units, s["positions"])]
        if apart(here, squad.gather) <= THERE:
            here = squad.gather  # they stand there already: no new order at every picture
        kinds = s["hostile_kinds"]
        seen = any(apart(here, eye) <= SEEN for eye in self._eyes(s))
        shot = any(
            kinds.get(nr) in BOWS and math.dist(tile, here) <= BOW_REACH
            for nr, tile in s["hostile"].items()
        )
        return self._gather(s, squad.units, squad.enemy) if seen and shot else tuple(here)
