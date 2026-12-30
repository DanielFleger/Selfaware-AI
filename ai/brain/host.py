"""Her host: men who fight in the open and grow in number at her keep until they beat everybody an enemy has. Then they go together,
kill who comes out, tear down what stands outside his walls, and go at his lord where a way on foot leads to him.

Why there is one beside her assassins (strike.py): in 61 storms of recorded matches she had reckoned with 39.9 falls of a lord, and 25 fell
(belege/2026-12-30_partie-saladin1/storm_treffer.txt). With 40,000 gold at the start she turned everybody who came into an assassin, 61 of
them stood about until tick 4,653, and her castle had no use of them meanwhile. Men of the host guard her keep as long as they wait:
they are at home for army.at_home and for her sorties.

  whom     the mix of those her mercenary post raises that is there soonest and wins against all his men, those who come until it gets
           there and his lord (mix, battle.fight), with a quarter to spare
  when     as soon as all of them are there and her keep holds without them; home again when they would lose, or when her lord is in danger
           and he beats them, or nothing of his is left: then she does not go at him again for as long as that march would have taken
  at what  his fighters they get at on foot, then his lord, then his houses, the one that brings most for its time first

It climbs no wall and breaks none: behind closed walls it takes what stands outside. Nothing here talks to the game."""

import bisect
import collections
import importlib.util
import itertools
import math
import os
import typing


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


battle, units, raid = _beside("battle"), _beside("units"), _beside("raid")
FIGHT = battle.numbers()  # source: ai/catalog/fight.json
LORD, SWORDSMAN = battle.LORD, 75  # source: ai/brain/army.py ARAB_SWORDSMAN
ASSASSIN, SLAVE = 73, 71  # source: ai/brain/army.py
ARCHER = 22  # source: ai/brain/volley.py ARCHER
# Not of the host: assassins and slaves have a work of their own (strike.py, raid.py), and what a fire thrower burns of her own men beside
# him battle.fight does not reckon.
APART = ASSASSIN, SLAVE, 76  # source: ai/catalog/units.json - 76 the fire thrower
POST = "mercenary_post"  # source: ai/catalog/units.json, recruitment building
RAISED = tuple(  # source: ai/catalog/units.json, eligible mercenaries
    sorted(
        kind
        for kind, unit in units.UNITS.items()
        if unit.raised == POST and kind in FIGHT["health"] and kind not in APART
    )
)
FRONT = tuple(
    kind for kind in RAISED if kind not in FIGHT["shots"]
)  # source: FIGHT["shots"], front ranks
BACK = tuple(
    kind for kind in RAISED if kind in FIGHT["shots"]
)  # source: FIGHT["shots"], back ranks
SHARES = (0.25, 0.5, 1.0)  # source: SAI 30.12.2026, candidate shooters per front-line fighter
STRONGER = 1.25  # source: ai/brain/strike.py STRONGER - against so many times his men she reckons
MOST = 200  # source: own choice SAI 30.12.2026 - more than the 136 men of three castles together (match 20261230T205545Z)
SURVEY = 400  # source: ai/brain/strike.py SURVEY - ticks for which she goes by one reckoning
THINKS = 100  # source: ai/brain/strike.py RESTS - ticks until those who are out are given new goals, when none has fallen
THERE = 10  # source: ai/brain/strike.py THERE, tiles from the gathering place
TOGETHER = 0.8  # source: ai/brain/march.py TOGETHER, fraction needed to go on
FIELD = 40  # source: ai/brain/situation.py THREAT_RADIUS - his men so near to them are the ones they fight
AT_ONE = 3  # source: shc-lexicon, findNearestEnemyAndHeadTowardsIt 0x0054A7B0 - so many go at one enemy, more are no use
AT_A_HOUSE = 5  # source: own choice SAI 30.12.2026 - so many tear at one house, one at each side of it and one over
BLOW = 70  # source: shc-lexicon siege_values.json, health taken off a house per blow
BLOW_TICKS = 176  # source: shc-lexicon army_rules.json, Arabian swordsman
HOUSE = 300  # source: ai/brain/assassin.py blows_for - the health of a house whose own is not known
HEALTH_PRICE = (  # source: ai/catalog/units.json price and fight.json health
    units.price(SWORDSMAN) / FIGHT["health"][SWORDSMAN]
)  # the gold a point of a swordsman's health is worth
# cover.py reckons what an assassin loses on a tile; so much of it an arrow takes off a swordsman
ARMOUR = (
    FIGHT["shots"][ARCHER][SWORDSMAN] / FIGHT["shots"][ARCHER][ASSASSIN]
)  # source: ai/catalog/fight.json
REASONS = (  # source: Host._gather and Host._goals
    "host_gathers",  # on the way to the last tile before his castle that none of his shooters hits
    "host_fights",  # at his men
    "host_storms",  # at his lord, on foot
    "host_razes",  # at his houses
)


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def cost(men):
    """The gold these men cost, {kind: how many}."""
    return sum(units.price(kind) * number for kind, number in men.items())


def until(men, means):
    """In how many ticks these are there out of her gold and the peasants who come (aims.wait says it for assassins)."""
    short, need = cost(men) - means.get("gold", 0), sum(men.values()) - means.get("fire", 0)
    by_gold = (
        0.0 if short <= 0 else short / means["income"] if means.get("income", 0) > 0 else math.inf
    )
    by_men = 0.0 if need <= 0 else need * means["arrivals"] if means.get("arrivals") else math.inf
    return max(by_gold, by_men)


def mix(his, have, means):
    """{kind: how many} of the host that is there soonest and wins against `his`, of two at the same time the one that costs less; None
    when no host of MOST men wins. `have`: her men who are there already, they count for nothing to wait for."""
    best = None

    def key(men):
        missing = {kind: max(0, n - have.get(kind, 0)) for kind, n in men.items()}
        return until(missing, means), cost(missing), sum(men.values())

    for front in FRONT:
        for back, share in [(None, 0.0), *((back, share) for back in BACK for share in SHARES)]:

            def men(number, front=front, back=back, share=share):
                behind = round(number * share / (1 + share))
                return {kind: n for kind, n in ((front, number - behind), (back, behind)) if n > 0}

            # no more men than would be there sooner than the best so far: when so many do not win, none of these mixes is better
            most = (
                MOST
                if best is None
                else bisect.bisect_left(range(1, MOST + 1), best[0], key=lambda n: key(men(n)))
            )
            if not most or not battle.wins(men(most), his, FIGHT):
                continue
            wins = (
                bisect.bisect_left(
                    range(1, most + 1), True, key=lambda n: battle.wins(men(n), his, FIGHT)
                )
                + 1
            )
            best = key(men(wins)), men(wins)
    return best and best[1]


class Prey(typing.NamedTuple):
    """What a host finds at an enemy's castle on foot."""

    houses: (
        tuple  # ((gold it brings, ticks five men tear at it, number, tile), ...), the nearest first
    )
    men: float  # the gold those of his fighters have cost him whom they get at
    lord: bool
    way: int  # tiles from her keep to the first of it


class Plan(typing.NamedTuple):
    """The host she wants to have against an enemy: {kind: how many}, and the gold it brings beyond the men who fall for it - `lord` of it
    for his lord - in how many ticks after it has set out (`work`)."""

    enemy: int
    men: dict
    gain: float = 0.0
    lord: float = 0.0
    work: float = 0.0

    def each(self, have, means, stands=0.0):
        """The gold for a tick each man brings who is still missing. His lord counts by the time the lords of her recorded matches still
        stood, when that is longer (strike.Strikes._fights)."""
        missing = {kind: max(0, n - have.get(kind, 0)) for kind, n in self.men.items()}
        takes = max(1.0, until(missing, means) + self.work)
        gold = (self.gain - self.lord) / takes + self.lord / max(takes, stands)
        return gold / max(1, sum(missing.values()))


class Band:
    """Those who are out by this Plan. `station`: where they wait for each other, None once they have been there."""

    def __init__(self, enemy, men, station, plan, kinds):
        self.enemy, self.men, self.station, self.plan = enemy, list(men), station, plan
        self.sent = len(self.men)
        self.living = {nr: kinds[nr] for nr in self.men}
        self.nearest = None  # (the tick, tiles) since when they are so near to the station, all their ways together, and no nearer
        self.looked = None  # the tick at which she last looked for another station


class Host:
    def __init__(self):
        self.plan = None
        self.plans = {}  # enemy -> (the tick of the reckoning, his men then, her Plan or None)
        self.band = None
        self.goals = {}  # man who is out -> ("attack", "raze" or "move", whom, which house or where to, why)
        self.shunned = {}  # enemy -> until which tick she does not go at him again: they have come home from him for nothing
        self.stay = 0  # so many swordsmen more she wants: her keep would not hold without those who would go
        self.stayed = None  # the tick at which it became more of them
        self.thought = None  # (the tick, how many were there) when they were given their goals

    @property
    def out(self):
        return set(self.band.men) if self.band else set()

    # --- how many ---

    @staticmethod
    def _met(s, enemy, *beside):
        """{kind: how many} they have to do with at this enemy: whoever stands near his keep or near one of the tiles `beside`, his or
        somebody else's. She sets out and comes home by the same count: with another enemy's 60 men beside his castle, counted only
        there, a host went to and fro 61 times in 200 looks."""
        places = [s["keeps"][enemy], *beside]
        near = collections.Counter(
            s["hostile_kinds"].get(nr)
            for nr, at in s["hostile"].items()
            if any(apart(at, place) <= FIELD for place in places)
        )
        near |= collections.Counter((s.get("defence_kinds") or {}).get(enemy) or {})
        return collections.Counter(
            {kind: n for kind, n in near.items() if kind in FIGHT["health"] and kind != LORD}
        )

    @staticmethod
    def his(s, enemy, growth=None):
        """{kind: how many} of his she reckons with: all she sees of his fighters and who else stands at his castle, those who come until
        she is there, and his lord with the health he has."""
        found = collections.Counter()
        for where in ("defence_kinds", "field_kinds"):
            for kind, number in ((s.get(where) or {}).get(enemy) or {}).items():
                if kind in FIGHT["health"] and kind != LORD:
                    found[kind] += number
        found |= Host._met(s, enemy)
        if growth:
            hand, times = growth
            shots = {kind: n for kind, n in found.items() if kind in FIGHT["shots"]}
            found.update({kind: n * (times - 1) for kind, n in shots.items()})
            fists = [kind for kind in found if kind not in shots]
            found[max(fists, key=found.get, default=SWORDSMAN)] += hand
        his = {kind: math.ceil(n * STRONGER) for kind, n in found.items() if n > 0}
        his[LORD] = (s.get("lords_health") or {}).get(enemy, FIGHT["health"][LORD]) / FIGHT[
            "health"
        ][LORD]
        return his

    def wants(self, s, have, growth, prize, use=1.0, held=1.0):
        """The Plan she raises men for: of all enemies the one that brings most for a tick, None when no host wins or none brings more than
        it costs. `have`: {kind: her men, who are on their way counted in}; `growth(enemy, tick)`: how his castle grows until then
        (aims.Aims.growth); `prize(enemy)`: the gold his lord is worth; `use`: what part of her own gold is of use to
        her; `held`: how often a lord falls whom she reckons with (aims.HELD). One enemy at a look is reckoned anew: it takes time, and
        the match goes on meanwhile."""
        tick, means = s["tick"], s.get("means") or {}
        self.shunned = {enemy: until for enemy, until in self.shunned.items() if until > tick}
        stand = [e for e in s["enemies"] if e in s["keeps"] and e not in self.shunned]
        self.plans = {enemy: told for enemy, told in self.plans.items() if enemy in stand}
        if self.band:
            return None
        due = [
            enemy
            for enemy in stand
            if enemy not in self.plans or tick - self.plans[enemy][0] >= SURVEY
        ]
        if due and s.get("scene") is not None:
            enemy = min(due, key=lambda one: (self.plans.get(one, (-1,))[0], one))
            self.plans[enemy] = tick, self._reckon(s, enemy, have, growth, prize, use, held)
        plans = [plan for _, plan in self.plans.values() if plan]
        stands = means.get("stands") or 0.0
        self.plan = max(
            plans, key=lambda plan: (plan.each(have, means, stands), -plan.enemy), default=None
        )
        return self.plan

    def _reckon(self, s, enemy, have, growth, prize, use, held):
        """The Plan against this enemy, or None."""
        # nobody walks from the tile of her keep itself: from there no way led anywhere in a castle played through (burg_spielen.py)
        starts = [s.get("gathers"), s["home"], *itertools.islice(s["positions"].values(), 1)]
        found = (self._prey(s, s["scene"](), tuple(at), enemy) for at in starts if at)
        prey = next(filter(None, found), None)
        if prey is None:
            return None
        walk = prey.way * FIGHT["pace"][SWORDSMAN]
        his = self.his(s, enemy, growth(enemy, s["tick"] + SURVEY + walk))
        if not prey.lord:
            his.pop(LORD)
        men = mix(his, have, s.get("means") or {}) if his else {SWORDSMAN: AT_A_HOUSE}
        if not men:
            return None
        left, _ = battle.fight(collections.Counter(men), his, FIGHT) if his else (men, {})
        fallen = cost({kind: max(0, n - left.get(kind, 0)) for kind, n in men.items()})
        # who is left tears down his houses, and none of her shooters: their blows take 4 off a house (siege_values.json)
        hands = sum(n for kind, n in left.items() if kind in FRONT)
        bands = max(1, int(hands) // AT_A_HOUSE)
        torn = sum(ticks for _, ticks, _, _ in prey.houses)
        torn += (
            sum(apart(one[3], two[3]) for one, two in itertools.pairwise(prey.houses))
            * FIGHT["pace"][SWORDSMAN]
        )
        # with his lord all of it falls (aims.fortune): beside him his houses and his men count only for when he does not
        lord = held * prize(enemy) if prey.lord else 0.0
        rest = prey.men + (sum(gold for gold, *_ in prey.houses) if hands >= 1 else 0.0)
        # her own gold counts by what she has a use for (aims.of_use), what he loses in full
        # houses are torn down one by one only when he does not fall
        alone = 1.0 - held if prey.lord else 1.0
        gain = lord + rest * alone - fallen * use
        return Plan(enemy, men, gain, lord, walk + alone * torn / bands) if gain > 0 else None

    @staticmethod
    def _prey(s, scene, start, enemy):
        """What men on foot get at from `start` (Prey); None when that is nothing. A house under fire counts by what is left of its worth
        when the men who tear at it have paid with their health."""
        tree, keep = scene.to_go(start), s["keeps"][enemy]
        houses = []
        for house in (s.get("houses") or {}).values():
            if house.owner != enemy or house.worth <= 0:
                continue
            open_ = [
                (harm, tree.cost(tile), tile)
                for harm, tile in scene.sides(house)
                if tree.cost(tile) is not None
            ]
            if not open_:
                continue
            harm, far, tile = min(open_)
            ticks = math.ceil((house.health or HOUSE) / BLOW / AT_A_HOUSE) * BLOW_TICKS
            gold = house.worth - harm * ARMOUR * ticks * AT_A_HOUSE * HEALTH_PRICE
            if gold > 0:
                houses.append((far, house.number, gold, ticks, tile))
        men, ways = 0.0, [far for far, *_ in houses]
        for nr, at in s["hostile"].items():
            kind = s["hostile_kinds"].get(nr)
            if (
                kind in FIGHT["health"]
                and kind != LORD
                and battle.gets_at(SWORDSMAN, kind, FIGHT)
                and apart(at, keep) <= FIELD
                and tree.cost(at) is not None
            ):
                men += units.price(kind)
                ways.append(tree.cost(at))
        tile = (s.get("lord_tiles") or {}).get(enemy)
        lord = tile is not None and tree.cost(tile) is not None
        if lord:
            ways.append(tree.cost(tile))
        if not ways:
            return None
        return Prey(
            tuple((gold, ticks, nr, at) for _, nr, gold, ticks, at in sorted(houses)),
            men,
            lord,
            min(ways),
        )

    def missing(self, have):
        """[(kind, how many are missing, how many she wants)], whom she has the smallest part of first."""
        men = dict(self.plan.men) if self.plan else {}
        if men and self.stay:
            men[SWORDSMAN] = men.get(SWORDSMAN, 0) + self.stay
        lacks = [
            (have.get(kind, 0) / n, kind, n) for kind, n in men.items() if have.get(kind, 0) < n
        ]
        return [(kind, n - have.get(kind, 0), n) for _, kind, n in sorted(lacks)]

    # --- what they do ---

    def decide(self, s, men, holds, needed):
        """[(units, verb, aim, reason, enemy)]. `men`: her fighters who can go; `holds(units)`: whether her keep holds without these;
        `needed`: whether her lord needs everybody."""
        kinds, positions, band, tick = s["kinds"], s["positions"], self.band, s["tick"]
        if band:
            # A soldier released from the march can still be alive.
            band.living = {
                nr: kind
                for nr, kind in band.living.items()
                if nr in positions and kinds.get(nr) == kind
            }
            band.men = [nr for nr in band.men if nr in band.living]
            stands = band.enemy in s["enemies"] and band.enemy in s["keeps"]
            if not band.men or not stands or needed or not self._wins(s):
                return self._home(tick, shuns=stands and not needed)
        elif self.plan is None or needed or s.get("scene") is None:
            return []
        else:
            chosen = []
            for kind, number in self.plan.men.items():
                chosen += sorted(nr for nr in men if kinds.get(nr) == kind and nr in positions)[
                    :number
                ]
            if len(chosen) < sum(self.plan.men.values()) or self.plan.enemy not in s["keeps"]:
                return []
            if not holds(chosen):
                # all of them are there and cannot go: more have to come, who stay
                if self.stayed is None or tick - self.stayed >= SURVEY:
                    self.stayed = tick
                    self.stay = min(self.stay + AT_A_HOUSE, len(chosen))
                return []
            if not self._wins(s, chosen, self.plan.enemy):
                self.plans.pop(self.plan.enemy, None)  # he has more than she reckoned with
                return []
            station = self._station(s, chosen, self.plan.enemy)
            if station is None:
                return []
            band = self.band = Band(self.plan.enemy, chosen, station, self.plan, kinds)
            self.goals, self.thought, self.stay, self.stayed = {}, None, 0, None
        if band.station:
            told = self._gather(s)
            if told is not None:
                return told
        return self._told(s)

    def _home(self, tick, shuns):
        """They are free again. `shuns`: she does not go at him again for as long as that march would have taken."""
        if shuns and self.band.plan:
            self.shunned[self.band.enemy] = tick + max(SURVEY, self.band.plan.work)
        self.band, self.plan, self.goals, self.plans = None, None, {}, {}
        return []

    def _wins(self, s, men=None, enemy=None):
        """Whether these, or those who are out, win against whom they have to do with now, near them and at his castle (_met)."""
        positions = s["positions"]
        men, enemy = men or self.band.men, enemy or self.band.enemy
        mine = collections.Counter(s["kinds"][nr] for nr in men)
        his = self._met(s, enemy, positions[raid.middle_of(men, positions)])
        return battle.wins(mine, his, FIGHT)

    def _gather(self, s):
        """What they do until enough of them are at the station, None when they go on from there: whoever has somebody close to him fights
        him, the others walk. When for SURVEY ticks nobody has come any nearer, those who are there go on without the others."""
        band, positions, tick, scene = self.band, s["positions"], s["tick"], s.get("scene")
        if band.looked is None:
            band.looked = tick
        if scene is not None and tick - band.looked >= THINKS and scene().shot(band.station):
            band.looked = tick
            other = self._station(s, band.men, band.enemy)
            if other is not None and other != band.station:
                band.station, band.nearest = other, None
        far = {nr: apart(positions[nr], band.station) for nr in band.men}
        near = [nr for nr in band.men if far[nr] <= THERE]
        if len(near) >= TOGETHER * len(band.men):
            band.station = None
            return None
        ways = sum(far.values())
        if band.nearest is None or ways < band.nearest[1]:
            band.nearest = tick, ways
        elif tick - band.nearest[0] >= SURVEY:
            if not near or not self._wins(s, near, band.enemy):
                return self._home(tick, shuns=True)
            band.men, band.station = near, None
            return None
        beset = {} if scene is None else self._beset(s, scene())
        walks = [nr for nr in band.men if nr not in beset]
        told = [([nr], "attack", foe, "host_fights", band.enemy) for nr, foe in beset.items()]
        return [
            *([(walks, "move", band.station, "host_gathers", band.enemy)] if walks else []),
            *told,
        ]

    def _beset(self, s, scene):
        """{man on the way: the nearest of his fighters so close to him that he gets at him}."""
        positions, kinds, found = s["positions"], s["kinds"], {}
        for nr in self.band.men:
            close = [
                (apart(positions[nr], at), foe)
                for foe, at in s["hostile"].items()
                if apart(positions[nr], at) <= THERE
                and s["hostile_kinds"].get(foe) in FIGHT["health"]
                and s["hostile_kinds"][foe] != LORD
                and battle.gets_at(kinds[nr], s["hostile_kinds"][foe], FIGHT)
            ]
            if close:
                foe = min(close)[1]
                if (
                    kinds[nr] in FIGHT["shots"]
                    or scene.to_go(positions[nr]).cost(s["hostile"][foe]) is not None
                ):
                    found[nr] = foe
        return found

    def _station(self, s, men, enemy):
        """The last tile on the way to his castle that none of his shooters hits and where nobody at his keep is near, he himself neither;
        None when nothing there is theirs on foot."""
        scene, positions = s["scene"](), s["positions"]
        start = positions[raid.middle_of(men, positions)]
        prey, tree = self._prey(s, scene, start, enemy), scene.to_go(start)
        if prey is None:
            return None
        lord = s["lord_tiles"][enemy] if prey.lord else None
        goals = [tile for *_, tile in prey.houses] + ([lord] if lord else [])
        if not goals:  # only his men: they come out to them
            goals = [
                at
                for at in s["hostile"].values()
                if apart(at, s["keeps"][enemy]) <= FIELD and tree.cost(at) is not None
            ]
        way = scene.way(SWORDSMAN, start, min(goals, key=lambda tile: (tree.cost(tile), tile)))
        if way is None:
            return None
        keep, last = s["keeps"][enemy], start
        his = [
            at
            for nr, at in s["hostile"].items()
            if apart(at, keep) <= FIELD and s["hostile_kinds"].get(nr) in FIGHT["health"]
        ] + ([lord] if lord else [])
        for tile in way.tiles:
            if scene.shot(tile) or any(apart(at, tile) <= FIELD for at in his):
                break
            last = tile
        return tuple(last)

    def _told(self, s):
        """Everybody's goal, given anew when one of them or of theirs has fallen, or after a while."""
        band, tick = self.band, s["tick"]
        stands = {
            "attack": {**s["hostile"], **{(s.get("enemy_lords") or {}).get(band.enemy): 1}},
            "raze": s.get("houses") or {},
        }
        self.goals = {
            nr: goal
            for nr, goal in self.goals.items()
            if nr in band.men and (goal[0] == "move" or goal[1] in stands[goal[0]])
        }
        waits = [nr for nr in band.men if nr not in self.goals]
        seen = s.get("scene") is not None
        if seen and (waits or self.thought is None or tick - self.thought >= THINKS):
            self.thought = tick
            self.goals = self._goals(s)
        groups = collections.defaultdict(list)
        for nr, goal in sorted(self.goals.items()):
            groups[goal].append(nr)
        told = [
            (who, verb, aim, why, band.enemy)
            for (verb, aim, why), who in sorted(groups.items(), key=str)
        ]
        if not told and seen:  # nothing left they get at on foot
            return self._home(tick, shuns=True)
        return told

    def _goals(self, s):
        """{man: (verb, aim, why)}."""
        band, positions, kinds = self.band, s["positions"], s["kinds"]
        scene = s["scene"]()
        middle = positions[raid.middle_of(band.men, positions)]
        tree = scene.to_go(middle)
        shooters = [nr for nr in band.men if kinds[nr] in FIGHT["shots"]]
        fists = [nr for nr in band.men if nr not in shooters]
        his = {
            nr: at
            for nr, at in s["hostile"].items()
            if min(apart(at, middle), apart(at, s["keeps"][band.enemy])) <= FIELD
            and s["hostile_kinds"].get(nr) in FIGHT["health"]
            and s["hostile_kinds"][nr] != LORD
        }
        # nobody runs after a rider he never catches
        open_ = {
            nr: at
            for nr, at in his.items()
            if tree.cost(at) is not None
            and any(
                battle.gets_at(kind, s["hostile_kinds"][nr], FIGHT)
                for kind in {kinds[one] for one in fists}
            )
        }
        goals = {}
        for men, foes, most in ((fists, open_, AT_ONE), (shooters, his, len(band.men))):
            at = collections.Counter()
            for nr in men:
                free = [foe for foe in foes if at[foe] < most]
                if free:
                    foe = min(free, key=lambda foe: (apart(positions[nr], foes[foe]), foe))
                    at[foe] += 1
                    goals[nr] = "attack", foe, "host_fights"
        rest = [nr for nr in band.men if nr not in goals]
        lord, tile = (
            (s.get(where) or {}).get(band.enemy) for where in ("enemy_lords", "lord_tiles")
        )
        if lord and tile and not open_ and tree.cost(tile) is not None:
            return {**goals, **dict.fromkeys(rest, ("attack", lord, "host_storms"))}
        prey = self._prey(s, scene, middle, band.enemy)
        pace = FIGHT["pace"][SWORDSMAN]
        houses = sorted(
            (-gold / (tree.cost(tile) * pace + ticks), number)
            for gold, ticks, number, tile in (prey.houses if prey else ())
        )
        breakers = [nr for nr in rest if nr in fists]
        for turn, first in enumerate(range(0, len(breakers), AT_A_HOUSE)):
            if houses:  # more men than houses: the best ones get a second band
                number = houses[turn % len(houses)][1]
                goals.update(
                    dict.fromkeys(
                        breakers[first : first + AT_A_HOUSE], ("raze", number, "host_razes")
                    )
                )
        if breakers and houses:  # her shooters stand by them: whoever comes out is shot
            at = {number: tuple(tile) for _, _, number, tile in prey.houses}[houses[0][1]]
            goals.update((nr, ("move", at, "host_razes")) for nr in rest if nr not in goals)
        return goals
