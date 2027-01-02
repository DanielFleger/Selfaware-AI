"""Her mounted archers: they ride to where an enemy's workers stand without cover, shoot them, and are gone before anybody is at them.

An enemy who is to stay small must not be let work in peace, and nobody took more for his price in her records than riders: 64 of them
took 68 gold each, her own 1,929 assassins 17 each (DD-Berichte/SAI/belege/2026-12-30_sieben-wege/genommen_neu.txt). Three quarters of
that came from 17 riders in one match, and what they shot at home is in it, too: a hint, no proof. A rider is the fastest of all who can
be raised at the post, and he shoots while he rides (tested in the game, Wissensregister S31). An order to ride that comes before his
arrow has left takes that shot from him (ai/catalog/tactics.json, mil.horse_archer_kite): so they hear one only when they have to go.

  where    a tile from which many of his workers are in reach, and few of his shooters reach her. A soldier who has to walk up to her is
           prey as well
  shoot    each at somebody of his own, the nearest first
  stand    when his fighters come near and fall under their arrows for less than they are worth: at these first
  ride off when they do not, when more shooters than reckoned reach the tile, or when nobody is left there: to the next tile where those
           who are after them leave them the time to shoot, home when none is worth it
  home     when somebody comes at her keep, or when it would not hold without them (army.py)

  more     how many she wants is a reckoning in gold for a tick, as for every other man of hers (wants): what one takes and how many of
           them fall (TAKES, FALL), as far as there is somebody to shoot at (_brings), against what the peasant would bring at work and his
           price in her castle. And what they really bring at an enemy pays the next one (takings.py)

What this does not know: whether a wall stands between them and whom they shoot at, and what a worker sees who runs away. Not seen in
the game."""

import collections
import dataclasses
import importlib.util
import math
import os
import sys
import typing


def _beside(name):
    """A module that lies beside this file, loaded once and shared via sys.modules."""
    key = "samurai_" + name
    module = sys.modules.get(key)
    if module is not None:
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get(key) is module:
            del sys.modules[key]
        raise
    return module


def _load_corpus_schema():
    mod = sys.modules.get("ai.corpus.schema")
    if mod is not None:
        return mod
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if root not in sys.path:
        sys.path.insert(0, root)
    from ai.corpus import schema as schema_mod

    return schema_mod


escort = _beside("escort")
takings = _beside("takings")
_SCHEMA = _load_corpus_schema()
watch, battle, FIGHT, units = escort.watch, escort.battle, escort.FIGHT, takings.units
RIDER = 74  # source: ai/catalog/units.json, UT_A_HARCHER
LORD = 55  # source: shc-lexicon units.json, UT_LORD
MARGIN = escort.MARGIN
_MIN_REACH = 12.0
PRICE = units.price(RIDER)
REACH = FIGHT["reach"][RIDER] - MARGIN
PACE = FIGHT["pace"][RIDER]
# The gold a rider took in a tick away from his keep, and what he cost in it: 17 of a human player killed 126 workers and 36 soldiers of
# 1,270 gold in 110,272 ticks and lost 10. It is the best of three matches in which somebody harried with them, so it is what they can
# bring, not what they do as a rule: the book (takings.py) puts that right
TAKES = (
    126 * takings.FALLS + 1270
) / 110272  # source: belege/2026-12-30_sieben-wege/reiter.txt, match of 29.12.2026 23:41
FALL = 10 * PRICE / 110272  # source: the same line
PLACES = 4  # source: own choice SAI 30.12.2026 - crowds of his people she looks at: each tile costs a way over the map
SIDES = 8  # source: own choice SAI 30.12.2026 - and tiles around each of them
CROWD = 16  # source: own choice SAI 30.12.2026, tiles - who stands in one square of that size counts as one crowd
LOOKS = escort.strike.WAVES


@dataclasses.dataclass(frozen=True)
class RiderBalance:
    """Resolved live-rules profile for Horse Archers and hostile threats."""

    raw_range: float
    reach: float
    rider_hp: int
    rider_price: float
    rider_pace: float
    shot_cycle: int
    fight: typing.Mapping
    fall_rate: float


def resolve_rider_balance(rules=None, *, fight=None, picture=None) -> RiderBalance:
    """Resolve Horse Archer standoff reach, HP, price, pace, and combat table from live `rules`.

    Adapts automatically to balance mods (e.g., Ascension where horse archer range drops
    from 54 to 40 -> standoff `reach = 34` instead of `48`, and unit prices/HP differ),
    while matching `origin/main` Vanilla constants identically when `rules is None`.
    """
    active_rules = rules if rules is not None else (picture.get("rules") if picture else None)
    if active_rules is None and fight is None:
        return RiderBalance(
            raw_range=float(FIGHT["reach"][RIDER]),
            reach=float(REACH),
            rider_hp=int(FIGHT["health"][RIDER]),
            rider_price=float(PRICE),
            rider_pace=float(PACE),
            shot_cycle=int(_SCHEMA.BASE_UNIT_SHOT_CYCLES.get(RIDER, 78)),
            fight=FIGHT,
            fall_rate=float(FALL),
        )
    tbl = fight if fight is not None else battle.table_for_rules(active_rules)
    raw_range = float(tbl["reach"].get(RIDER, FIGHT["reach"][RIDER]))
    reach = max(_MIN_REACH, raw_range - MARGIN)
    rider_hp = int(tbl["health"].get(RIDER, FIGHT["health"][RIDER]))
    rider_pace = float(tbl["pace"].get(RIDER, PACE))
    rider_price = float(PRICE)
    if active_rules is not None:
        live_cost = takings.unit_replacement_cost(RIDER, rules=active_rules)
        if live_cost > 0.0:
            rider_price = live_cost
    shot_cycle = int(_SCHEMA.BASE_UNIT_SHOT_CYCLES.get(RIDER, 78))
    if active_rules is not None:
        cycles = getattr(active_rules, "unit_shot_cycles", None) or {}
        if RIDER in cycles and cycles[RIDER]:
            shot_cycle = int(cycles[RIDER])
    fall_rate = float(FALL) * (rider_price / float(PRICE)) if PRICE > 0 else float(FALL)
    return RiderBalance(
        raw_range=raw_range,
        reach=reach,
        rider_hp=rider_hp,
        rider_price=rider_price,
        rider_pace=rider_pace,
        shot_cycle=shot_cycle,
        fight=tbl,
        fall_rate=fall_rate,
    )


class Spot(typing.NamedTuple):
    """What there is to shoot at from a tile: `prey` {unit: the gold his owner loses with him}, how many of his shooters `hit` the tile, what
    they take from her there in a tick, in gold (`fire`), and his fighters who are `near` it."""

    enemy: int
    tile: tuple
    prey: dict
    workers: int
    hit: int
    fire: float
    near: tuple = ()


class Plan:
    def __init__(self, spot, riders):
        self.spot, self.riders = spot, riders


class Riders:
    def __init__(self, *, rules=None):
        self.rules = rules
        self.plan = None
        self.next = 0  # the tick from which she looks for a tile again
        self.spots = []  # what she found at the last look, for all enemies
        self.targets = {}  # rider -> at whom he shoots
        self.takings = takings.Takings(rules=rules)
        self.fallen = 0  # since the start of the match
        self.after = {}  # who is after them: fighters before whom they rode off since the last look for tiles -> his kind

    def set_rules(self, rules):
        """Update active `LiveRuleset` for live firing reach, pricing, and combat tables."""
        self.rules = rules
        self.takings.rules = rules

    def _active_rules(self, s=None):
        if s is not None and s.get("rules") is not None:
            return s["rules"]
        return self.rules

    def _balance(self, s=None):
        active_rules = self._active_rules(s)
        if active_rules is not None and getattr(active_rules, "is_modded", False):
            return resolve_rider_balance(rules=active_rules)
        return resolve_rider_balance()

    @property
    def out(self):
        return set(self.plan.riders) if self.plan else set()

    def decide(self, s, men, holds, busy):
        """[(units, verb, aim, reason, enemy)]. `men`: her riders who are at nothing else; `holds`: whether her keep holds without these;
        `busy`: whether everybody is needed at home."""
        if s.get("rules") is not None and s["rules"] is not self.rules:
            self.set_rules(s["rules"])
        tick, positions, plan = s["tick"], s["positions"], self.plan
        self._count(s)
        men = [nr for nr in men if nr in positions]
        if busy or s.get("ground") is None or not holds(men):
            self.plan, self.targets = None, {}
            return []
        here = None
        if plan:
            plan.riders = [nr for nr in plan.riders if nr in men]
            stands = plan.spot.enemy in s["enemies"] and plan.spot.enemy in s["keeps"]
            if plan.riders and stands:
                here = self._spot(s, plan.spot.enemy, plan.spot.tile)
                if not self._stays(s, here):
                    self.after.update((nr, s["hostile_kinds"][nr]) for nr in here.near)
                    here = None
            self.plan = plan if here else None
        look = tick >= self.next
        if look:
            self.next, self.after = tick + LOOKS, {}
            self.spots = self._spots(s)
        if self.plan:
            plan.riders = men
        elif (
            men and (plan or look)
        ):  # to the next tile at once: of those she knows, a look at the ground takes the game's time
            self.plan = self._best(s, men)
            here = self.plan and self.plan.spot
        if self.plan is None:
            self.targets = {}
            return []
        return self._told(s, here)

    def _stays(self, s, here):
        """Whether they go on shooting from their tile: there is somebody, no more of his shooters reach it than they came for, and whoever
        of his fighters is near falls for less than he is worth."""
        plan = self.plan
        if not here.prey or here.hit > plan.spot.hit:
            return False
        if not here.near:
            return True
        bal = self._balance(s)
        there = self._there(s, plan)
        his = collections.Counter(s["hostile_kinds"][nr] for nr in here.near)
        far = min(math.dist(s["hostile"][nr], plan.spot.tile) for nr in here.near)
        left, theirs = battle.fight({RIDER: len(there)}, his, bal.fight, far)
        lost = (len(there) - left.get(RIDER, 0)) * bal.rider_price
        return bool(there) and not theirs and lost < sum(here.prey.get(nr, 0.0) for nr in here.near)

    @staticmethod
    def _there(s, plan):
        return [
            nr
            for nr in plan.riders
            if escort.apart(s["positions"][nr], plan.spot.tile) <= escort.ARRIVED
        ]

    def _count(self, s):
        """What came of it since the look before. Who rides shoots by himself, nobody knows at whom: one of that enemy's people who has gone
        while a rider on his way had him in reach counts as his."""
        bal = self._balance(s)
        plan, positions, people = self.plan, s["positions"], s.get("people") or {}
        out = {nr: plan.spot.enemy for nr in self.out if nr in positions}
        aimed, hopes = set(self.targets.values()), {}
        if out:
            each = self._brings(plan.spot, len(out), fall_rate=bal.fall_rate) / len(out)
            hopes = dict.fromkeys(out, each)
            way = [positions[nr] for nr in out if nr not in self.targets]
            for nr, (owner, _kind, at) in self.takings.people.items():
                if nr not in people and owner == plan.spot.enemy:
                    if any(math.dist(at, mine) <= bal.raw_range for mine in way):
                        aimed.add(nr)
        self.takings.look(s["tick"], out, positions, people, s["keeps"], aimed, hopes)
        fallen = len(self.out) - len(out)
        if fallen:
            self.takings.lost(plan.spot.enemy, fallen * bal.rider_price)
            self.fallen += fallen

    def _told(self, s, here):
        """Who is there shoots, everybody else rides there."""
        spot, positions = self.plan.spot, s["positions"]
        there = self._there(s, self.plan)
        way = [nr for nr in self.plan.riders if nr not in there]
        told = [(way, "move", spot.tile, "harries", spot.enemy)] if way else []
        first = [nr for nr in here.near if nr in here.prey]
        prey = first or list(here.prey)
        self.targets = {nr: foe for nr, foe in self.targets.items() if nr in there and foe in prey}
        shot = collections.Counter(self.targets.values())
        at = {foe: s["people"][foe][2] for foe in prey}
        for nr in there:
            if nr not in self.targets:
                foe = min(at, key=lambda foe: (shot[foe], math.dist(positions[nr], at[foe]), foe))
                self.targets[nr] = foe
                shot[foe] += 1
        whose = collections.defaultdict(list)
        for nr, foe in sorted(self.targets.items()):
            whose[foe].append(nr)
        return told + [
            (who, "attack", foe, "harries", spot.enemy) for foe, who in sorted(whose.items())
        ]

    # --- where ---

    def _spot(self, s, enemy, tile):
        """What there is at this tile."""
        bal = self._balance(s)
        active_rules = self._active_rules(s)
        use_rules = active_rules if getattr(active_rules, "is_modded", False) else None
        kinds, reach = s["hostile_kinds"], bal.fight["reach"]
        prey, workers, shooters, near = {}, 0, [], []
        for nr, at in s["hostile"].items():
            kind, far = kinds.get(nr), math.dist(at, tile)
            if kind in reach:
                if far <= reach[kind]:
                    shooters.append(kind)
            elif kind in bal.fight["health"] and escort.apart(at, tile) <= escort.CLASH:
                near.append(nr)
        for nr, (owner, kind, at) in (s.get("people") or {}).items():
            if owner != enemy or kind == LORD or kind in reach or math.dist(at, tile) > bal.reach:
                continue
            if kind not in takings.WORKERS and nr not in s["hostile"]:
                continue  # an assassin whom nobody of hers sees
            gold = takings.worth(kind, rules=use_rules)
            if gold:
                prey[nr] = gold
                workers += kind in takings.WORKERS
        fire = len(shooters) * escort.Escort._under_fire({RIDER: 1}, set(shooters))
        return Spot(enemy, tile, prey, workers, len(shooters), fire, tuple(sorted(near)))

    def _spots(self, s):
        """[Spot] around the biggest crowds of each enemy's workers, where she can stand and nobody is at her."""
        bal = self._balance(s)
        around = []
        for enemy in s["enemies"]:
            if enemy not in s["keeps"]:
                continue
            crowds = collections.defaultdict(list)
            for owner, kind, at in (s.get("people") or {}).values():
                if owner == enemy and kind in takings.WORKERS:
                    crowds[at[0] // CROWD, at[1] // CROWD].append(at)
            for crowd in sorted(crowds.values(), key=lambda one: (-len(one), one[0]))[:PLACES]:
                x, y = (sum(at[axis] for at in crowd) / len(crowd) for axis in (0, 1))
                for n in range(SIDES):
                    turn = 2 * math.pi * n / SIDES
                    far = max(1.0, bal.reach - CROWD / 2)  # so that all of the crowd is in reach
                    around.append(
                        (enemy, (round(x + far * math.cos(turn)), round(y + far * math.sin(turn))))
                    )
        stand = s["ground"]([tile for _enemy, tile in around]) if around else []
        tiles = {(enemy, tile) for (enemy, _), tile in zip(around, stand, strict=True) if tile}
        found = [self._spot(s, enemy, tile) for enemy, tile in sorted(tiles)]
        return [spot for spot in found if spot.prey and not spot.near]

    def _best(self, s, men):
        """The Plan for these riders that brings most for a tick with the ride there, None when nothing does. Whoever is after them comes
        after them there, too: until then they shoot."""
        bal = self._balance(s)
        middle = escort.raid.middle_of(men, s["positions"])
        start = s["positions"][middle]
        shooters = [
            (at, bal.fight["reach"][s["hostile_kinds"].get(nr)])
            for nr, at in s["hostile"].items()
            if s["hostile_kinds"].get(nr) in bal.fight["reach"]
        ]
        best, brings = None, 0.0
        after = [
            (s["hostile"][nr], bal.fight["pace"].get(kind, bal.rider_pace))
            for nr, kind in self.after.items()
            if nr in s["hostile"]
        ]
        for spot in self.spots:
            if spot.enemy not in s["enemies"] or spot.enemy not in s["keeps"]:
                continue
            spot = self._spot(s, spot.enemy, spot.tile)  # as it is now
            if spot.near or not spot.prey:
                continue
            ride = escort.apart(start, spot.tile) * bal.rider_pace
            tiles, _, most = watch.exposed(start, spot.tile, shooters)
            each = (
                spot.fire / spot.hit
                if spot.hit
                else escort.Escort._under_fire({RIDER: 1}, set(bal.fight["reach"]))
            )
            shoots = sum(spot.prey.values()) / (len(men) * TAKES)
            for at, pace in after:
                shoots = min(shoots, (escort.apart(at, spot.tile) - escort.CLASH) * pace - ride)
            if shoots <= 0:
                continue
            gold = (
                shoots * (len(men) * (TAKES - bal.fall_rate) - spot.fire)
                - tiles * bal.rider_pace * most * each
            )
            if gold / (shoots + ride) > brings:
                best, brings = spot, gold / (shoots + ride)
        return Plan(best, men) if best else None

    # --- how many ---

    @staticmethod
    def _there_is(spot):
        """The gold there is to take there for a tick, as long as a man has to pay himself back: whom they shoot does not come back, only
        another worker for him (takings.FALLS)."""
        whole = takings.PAYS_BACK
        again = 1 + whole * takings.BRINGS / takings.FALLS
        return (
            sum(gold * (again if gold == takings.FALLS else 1) for gold in spot.prey.values())
            / whole
        )

    @classmethod
    def _brings(cls, spot, number, *, fall_rate=FALL):
        """The gold so many riders bring for a tick there."""
        return (
            min(number * TAKES, cls._there_is(spot))
            - number * fall_rate
            - (spot.fire if number else 0.0)
        )

    def wants(self, have, works, *, rules=None):
        """(enemy, how many riders she wants to have, the gold for a tick each of those brings who are missing), None while one more would
        bring more at work (`works`)."""
        bal = resolve_rider_balance(rules=rules if rules is not None else self.rules)
        best = None
        for spot in self.spots:
            now = max(0.0, self._brings(spot, have, fall_rate=bal.fall_rate))
            # however well those before them did: for more than that there is nobody left to shoot at
            for number in range(have + 1, math.ceil(self._there_is(spot) / TAKES) + 1):
                missing = number - have
                each = self.takings.paid(
                    spot.enemy,
                    (self._brings(spot, number, fall_rate=bal.fall_rate) - now) / missing,
                )
                gain = missing * (each - works)
                if gain > (best[0] if best else 0.0):
                    best = gain, spot.enemy, number, each
        return best[1:] if best else None
