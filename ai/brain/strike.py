"""SamurAI's strikes: assassins who beat the guards of an enemy's castle group by group and tear his houses down.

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
  guards    his shooters stand in groups of one to five, far apart (wo_steht_die_besatzung.txt). The group that sees them
            is attacked at once, the nearest first, by as many as win for sure; the others go on tearing down
  houses    as many men at a house as fell it in one round of blows, and nobody more: the next ones go at another house.
            Which one: what it costs him (raid.WORTH) less the men his archers take for it, for the time it takes. So
            they go at a granary under fire, and not at a farm
  then      the fighters who are left in the castle, except beside the lord; and they stay: with a soldier of hers within
            15 tiles he can build nothing but farms and huts anew, and what he builds they fell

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
JOIN = 24  # source: ai/brain/army.py CLASH - a fighter so near joins a fight
CLOSE = 10  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: who fights hand to hand is their business
# only when he is so near; a spearman farther off neither shoots nor keeps them from a house
GROUP = 6  # source: own choice SAI 26.12.2026 - fighters with so few tiles between them are one group of guards
SURE = 1.5  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: so many times the men who just win against
# a group go at it
LEAST = 4  # source: own choice SAI 26.12.2026 - and never fewer: four fell an archer in 31 ticks
FRONTS = 3  # source: own choice SAI 26.12.2026 - groups of guards they fight at a time. The bridge hands on an order in 20
# ticks (ai/brain/army.py QUEUE_STEP), and she looks every 30
TEAMS = 3  # source: own choice SAI 26.12.2026, for the same reason - houses that are given out at one look
SMALLEST = 6  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: with fewer no strike sets off - five
# fell a house of 300 in one round
LARGEST = 40  # source: Daniel 25.12.2026, of a match at its height: 40 assassins in one group and 40 in the next
TOGETHER = 0.8  # source: own choice SAI 26.12.2026 - this share of them stands at the tile where they gather
THERE = 10  # source: own choice SAI 26.12.2026 - so near to it counts as there
WAIT = 800  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: a game month without a new man at her
# keep, or after the first of them is at the tile where they gather - then they go on without the others
STUCK = 150  # source: own choice SAI 26.12.2026, not measured - Daniel's to decide: ticks an assassin stands with nothing to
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
    "strike_guards",  # at a group of his fighters who see them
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


def men_for(kind):
    """How many assassins fell a house of this type in one round of blows."""
    return math.ceil(HITPOINTS.get(kind, 300) / BLOW)


def by_kind(units, kinds):
    """unit type -> how many of these units."""
    found = {}
    for nr in units:
        found[kinds[nr]] = found.get(kinds[nr], 0) + 1
    return found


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

    def __init__(self, units, enemy, gather, tick, at_work=False):
        self.units, self.enemy, self.gather, self.sent = list(units), enemy, gather, tick
        self.at_work = at_work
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
        self.still = {}  # assassin -> since when he stands with nothing to do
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
        far = apart(s["home"], s["keeps"][enemy]) * WINDING * PACE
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
        self.sent = []
        if s.get("houses") is None:
            return []
        self._look(s)
        if not self.begun:
            self._adopt(s)
            self.begun = True
        self._set_off(s)
        orders = []
        for squad in self.squads:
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
        squad = Squad(near, offer[0], self._gather(s, near, offer[0]), tick)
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
            elif tick - self.still.setdefault(nr, tick) >= STUCK:
                goal = self.goal[nr]
                men = [other for other, his in self.goal.items() if his == goal]
                if all(other in s["idle"] for other in men):
                    self.avoided[goal] = tick + AVOIDED  # nobody of them gets at it
                    self._free(men)
                else:
                    self._free([nr])
        self.still = {nr: since for nr, since in self.still.items() if nr in out}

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
        before = tiles[0]
        for tile in tiles:
            if any(apart(tile, eye) <= SEEN + SPARE_TILES for eye in eyes):
                break
            before = tile
        return tuple(before)

    def _lead(self, s, squad):
        """The orders of one squad."""
        positions, foes = s["positions"], self._foes(s)
        if not squad.at_work:
            if self._gathered(s, squad):
                squad.at_work = True
            elif any(apart(squad.gather, eye) <= SEEN for eye in self._eyes(s)):
                squad.gather = self._gather(s, squad.units, squad.enemy)
        self._fight(s, squad, foes)
        if squad.at_work:
            self._tear_down(s, squad, foes)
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
                why = "strike_guards" if self._upon(s, squad, foes, goal[1]) else "strike_hunt"
                orders.append((sorted(men), "attack", goal[1], why, squad.enemy))
        if loose and squad.at_work:
            squad.gather = self._stay(s, squad)
            orders.append((loose, "move", squad.gather, "strike_holds", squad.enemy))
        elif loose:
            orders.append((loose, "move", squad.gather, "strike_gathers", squad.enemy))
        return orders

    def _gathered(self, s, squad):
        """Whether they begin: most of them stand at the tile where they gather, or they have waited long enough for the
        others - or for a way there."""
        there = [nr for nr in squad.units if apart(s["positions"][nr], squad.gather) <= THERE]
        if there and squad.there is None:
            squad.there = s["tick"]
        if len(there) >= TOGETHER * len(squad.units):
            return True
        far = apart(s["home"], squad.gather) * WINDING * PACE
        late = s["tick"] - squad.sent >= 2 * far + WAIT
        return late or (squad.there is not None and s["tick"] - squad.there >= WAIT)

    def _upon(self, s, squad, foes, foe):
        """Whether an enemy fighter is their business now: a shooter who sees one of them, or who fights hand to hand and is
        close. On the way to his castle only who is close."""
        shoots = squad.at_work and s["hostile_kinds"].get(foe) in SHOOTERS
        reach = SEEN if shoots else CLOSE
        return foe in foes and any(
            apart(foes[foe], s["positions"][nr]) <= reach for nr in squad.units
        )

    def _beats(self, s, squad, foes, tile):
        """Whether the squad wins against everybody who would join a fight on this tile."""
        near = [nr for nr, at in foes.items() if apart(at, tile) <= JOIN]
        his = by_kind(near, s["hostile_kinds"])
        return not his or battle.wins({ASSASSIN: len(squad.units)}, his, FIGHT)

    @staticmethod
    def _groups(tiles, here):
        """These fighters in groups, the nearest first: {unit: tile} -> [[unit]], each with its nearest one first."""

        def near(nr):
            return apart(tiles[nr], here), nr

        left, groups = set(tiles), []
        while left:
            first = min(left, key=near)
            group = [nr for nr in left if apart(tiles[nr], tiles[first]) <= GROUP]
            groups.append(sorted(group, key=near))
            left.difference_update(group)
        return groups

    def _fight(self, s, squad, foes):
        """The guards who see them get men: as many as win for sure, taken off the houses when nobody else is free. They
        stay at a group until nobody of it is left. At a group with too many others around it nobody goes."""
        kinds, positions = s["hostile_kinds"], s["positions"]
        keep, here = s["keeps"].get(squad.enemy), positions[raid.middle_of(squad.units, positions)]

        def his_castle(foe, nr):
            """Whether he is still somebody to go at: in his castle, or close to the man who goes at him."""
            return apart(foes[foe], positions[nr]) <= CLOSE or (
                keep is not None and apart(foes[foe], keep) <= CASTLE
            )

        fighting = {
            nr: self.goal[nr][1] for nr in squad.units if self.goal.get(nr, "?")[0] == "foe"
        }
        for nr, foe in list(fighting.items()):
            if foe not in foes or not his_castle(foe, nr):
                self._free([nr])
                del fighting[nr]
        close = {nr: tile for nr, tile in foes.items() if self._upon(s, squad, foes, nr)}
        fronts = 0
        for group in self._groups(close, here):
            if fronts == FRONTS:
                break
            at_it = [nr for nr, foe in fighting.items() if foe in group]
            if not self._beats(s, squad, foes, close[group[0]]):
                self._free(at_it)
                continue
            fronts += 1
            takes = battle.needed(by_kind(group, kinds), ASSASSIN, FIGHT)
            takes = max(LEAST, math.ceil(SURE * takes))
            foe = min((fighting[nr] for nr in at_it), default=group[0])
            others = [
                nr
                for nr in squad.units
                if nr not in fighting and self.goal.get(nr, ("house",))[0] == "house"
            ]
            others.sort(
                key=lambda nr, at=close[foe]: (nr in self.goal, apart(positions[nr], at), nr)
            )
            for nr in at_it + others[: max(0, takes - len(at_it))]:
                self._send(nr, ("foe", foe))
                fighting[nr] = foe

    def _tear_down(self, s, squad, foes):
        """Those with nothing to do get houses: the one that brings most for the time it takes, as many men as fell it in one
        round, then the next one for the others."""
        positions, kinds = s["positions"], s["hostile_kinds"]
        free = [nr for nr in squad.units if nr not in self.goal]
        if not free:
            return
        taken = {number for what, number in self.goal.values() if what == "house"}
        houses = {nr: h for nr, h in self._houses(s, squad.enemy).items() if nr not in taken}
        roads = self._roads(s, positions[raid.middle_of(free, positions)], houses)
        eyes = self._eyes(s)
        bows = [tile for nr, tile in s["hostile"].items() if kinds.get(nr) in BOWS]
        brings = {}
        for number, (tiles, _when) in roads.items():
            house, health = houses[number], HITPOINTS.get(houses[number].kind, 300)
            rounds = math.ceil(health / (BLOW * min(len(free), men_for(house.kind))))
            ticks = len(tiles) * PACE + rounds * ROUND
            lost = 0.0
            if any(off(eye, house) <= SEEN for eye in eyes):
                if not self._beats(s, squad, foes, house.corner):
                    continue
                shot = sum(off(tile, house) <= BOW_REACH for tile in bows) * ARROW * ticks
                lost = shot / FIGHT["health"][ASSASSIN] * COSTS
            if house.worth > lost:
                brings[number] = (house.worth - lost) / ticks
        for goal in sorted(brings, key=lambda number: (-brings[number], number))[:TEAMS]:
            if not free:
                break
            corner, number = houses[goal].corner, men_for(houses[goal].kind)
            free.sort(key=lambda nr, at=corner: (apart(positions[nr], at), nr))
            for nr in free[:number]:
                self._send(nr, ("house", goal))
            free = free[number:]
            self.house[goal] = houses[goal]

    def _hunt(self, s, squad, foes):
        """No house is left that is worth it: all of them at the nearest fighter who is still in his castle, if they win
        there."""
        keep, positions = s["keeps"].get(squad.enemy), s["positions"]
        here = positions[raid.middle_of(squad.units, positions)]
        left = {nr: tile for nr, tile in foes.items() if keep and apart(tile, keep) <= CASTLE}
        for group in self._groups(left, here):
            if self._beats(s, squad, foes, left[group[0]]):
                for nr in squad.units:
                    self._send(nr, ("foe", group[0]))
                return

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
