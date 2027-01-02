"""What a fight comes to, reckoned from the game's own numbers.

Daniel wants her to reckon what a fight costs and to use her units as well as she can (24.12.2026), and nothing on a guess
(25.12.2026). Until then her council counted heads: an archer of the enemy stood in her way like a swordsman,
his lord like nobody, and a host of 24 that had lost one man turned back from 11 defenders because 23 is fewer than
the 24 she sets off with (team probe 20, 25.12.2026).

The game's rule (shc-lexicon melee_rules.json, read from the game's code): while a unit has an enemy in melee reach,
the game takes the value of its table off that enemy's health in every game tick. The table and each kind's health
stand in ai/catalog/fight.json (from the game's exe). So a fight is reckoned as it would run if everybody could
reach somebody: every tick every unit strikes, a side's strikes fall on the other side's kinds as their numbers
stand, and the units of a kind fall one after the other.

Shooters shoot (since 29.12.2026): from as far as they reach while the others walk at them, and on over the heads of those who
stand before them. What a shot takes off each kind stands in the same file, how often it hits was measured (volley.py). Only
when nobody of theirs stands before them any more does somebody get at them, and then they fight hand to hand.

Horse archers ride off (since 30.12.2026): they shoot while they ride and are faster than whoever walks at them, so nobody they see
coming gets at them (gets_at). Of 14 a human lost in the matches of 29.12.2026 none had a fighter of hers beside him; the five he lost
on 28.12.2026 had assassins beside them (DD-Berichte/SAI/belege/2026-12-30_richtig-rechnen). Until then the reckoning had 5
Arabian swordsmen beat 12 of them; in the game 13 swordsmen never came nearer to 17 than 19 tiles in 8000 ticks. The ones of
computer players do let themselves be caught (14 of 23): for them it says too much, never too little. Her own do not ride off yet,
nothing in her hands does that: so this holds for his side only.

What this leaves out, and what therefore is not known from it: walls, who reaches whom, and the keep a lord stands on. Held against fights in the game on 25.12.2026: in team
probe 23, on open ground, 15 swordsmen against 10 left 12 (reckoned 11), 20 against 10 left 18 (17), 10 against 20
Arabian archers left 7 (8); in team probe 24, 24 swordsmen at a castle with 24 swordsmen, 9 archers and its lord
all fell and left the defender 14 swordsmen (reckoned 15) - and all 9 archers on the keep, of whom the reckoning
had 5 fall. Not measured: a lord alone, walls, other kinds.
"""

import collections
import collections.abc
import importlib.util
import math
import os
import sys
import weakref
from types import MappingProxyType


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


def _facts():
    """Load ai/facts.py once as singleton 'samurai_facts'."""
    module = sys.modules.get("samurai_facts") or sys.modules.get("ai.facts")
    if module is not None:
        sys.modules.setdefault("samurai_facts", module)
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "facts.py")
    spec = importlib.util.spec_from_file_location("samurai_facts", os.path.abspath(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["samurai_facts"] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get("samurai_facts") is module:
            del sys.modules["samurai_facts"]
        raise
    return module


_FACTS = _facts()
volley = _beside("volley")

LORD_PACE = 24  # source: the game's code, UpdateLord US_MOVE_TO_DESTINATION: movementSpeed 2, so 3 ticks for each of 8 parts of a tile

STEP = 10  # source: own choice SAI 25.12.2026 - so many game ticks are reckoned in one go; it changes how fine the
# reckoning is, not what the game does
MOST = 500  # source: own choice SAI 25.12.2026 - the most units of one kind the reckoning asks about; no castle of
# the probe matches held a tenth of that
HIDDEN = {
    _FACTS.ASSASSIN: _FACTS.ASSASSIN_SEEN
}  # source: ai/facts.py - from farther away nobody shoots at an assassin: he does not show
LONGEST = 20000  # source: own choice SAI 25.12.2026 - game ticks after which a fight that nobody wins is left as it is
LORD = _FACTS.LORD  # source: ai/facts.py, type 55
RIDES = frozenset(
    {74}
)  # source: Wissensregister S31, tested in the game: the horse archer shoots while it rides, others do not
AT_HOME = (
    _FACTS.THREAT_RADIUS
)  # source: ai/facts.py - what stands that near a keep stands at that keep


_ARROW_SHOOTERS = (_FACTS.ARCHER, _FACTS.ARAB_ARCHER, _FACTS.HORSE_ARCHER)
_BOLT_SHOOTERS = (_FACTS.CROSSBOWMAN,)
_STONE_SHOOTERS = (_FACTS.SLINGER,)
_VANILLA_ARROW_BASELINE = 1500.0
_VANILLA_BOLT_BASELINE = 8000.0
_VANILLA_STONE_BASELINE = 500.0
_VANILLA_UNIT_SPEED = MappingProxyType(
    {
        5: 1,
        22: 1,
        23: 2,
        24: 1,
        25: 2,
        26: 1,
        27: 4,
        28: 1,
        29: 1,
        30: 1,
        33: 2,
        37: 2,
        39: 6,
        40: 1,
        41: 1,
        55: 2,
        58: 3,
        59: 3,
        60: 1,
        61: 1,
        70: 1,
        71: 1,
        72: 1,
        73: 1,
        74: 1,
        75: 3,
        76: 2,
        77: 5,
    }
)

_FROZEN_RULES_CACHE = collections.OrderedDict()
_FROZEN_RULES_CACHE_MAX = 64
_FROZEN_RULES_OBJ_CACHE: dict[int, tuple[weakref.ref, MappingProxyType]] = {}


_NUMBERS_CACHE: dict[str | None, dict] = {}


def numbers(path=None):
    """The game's table: {"health": {kind: points}, "melee": {kind: {kind: points a tick}}, "lords": {computer player: how many
    hundredths of the health of a human's lord his has}}."""
    key = None if path is None else os.path.normcase(os.path.abspath(str(path)))
    cached = _NUMBERS_CACHE.get(key)
    if cached is None:
        table = _FACTS.battle_table(path)
        cached = {k: v for k, v in table.items() if k != "assassins"}
        _NUMBERS_CACHE[key] = cached
    return cached


def gets_at(kind, foe, table):
    """Whether a fighter of hers of this kind gets at this kind of his hand to hand: not at one who shoots while he rides off, unless she
    is faster or he does not see her coming."""
    pace = table.get("pace", {})
    return foe not in RIDES or kind in HIDDEN or pace.get(kind, math.inf) < pace[foe]


def caught(his, kind, table):
    """Those of his whom this kind of hers gets at (gets_at)."""
    return {foe: number for foe, number in his.items() if gets_at(kind, foe, table)}


def freeze_table(table):
    """Return a deeply immutable `MappingProxyType` battle table safe for `FOUGHT` caching."""
    if is_immutable_table(table):
        return table
    frozen = {
        "health": MappingProxyType({int(k): int(v) for k, v in table["health"].items()}),
        "melee": MappingProxyType(
            {
                int(att): MappingProxyType({int(vic): int(v) for vic, v in row.items()})
                for att, row in table["melee"].items()
            }
        ),
    }
    if "shots" in table:
        frozen["shots"] = MappingProxyType(
            {
                int(by): MappingProxyType({int(k): float(v) for k, v in row.items()})
                for by, row in table["shots"].items()
            }
        )
    if "reach" in table:
        frozen["reach"] = MappingProxyType({int(k): int(v) for k, v in table["reach"].items()})
    if "pace" in table:
        frozen["pace"] = MappingProxyType({int(k): float(v) for k, v in table["pace"].items()})
    if "lords" in table:
        frozen["lords"] = MappingProxyType({int(k): int(v) for k, v in table["lords"].items()})
    return MappingProxyType(frozen)


def is_immutable_table(table):
    """True when `table` and every combat sub-mapping it references are immutable `MappingProxyType`."""
    if not isinstance(table, MappingProxyType):
        return False
    if not isinstance(table.get("health"), MappingProxyType):
        return False
    melee = table.get("melee")
    if not isinstance(melee, MappingProxyType) or not all(
        isinstance(row, MappingProxyType) for row in melee.values()
    ):
        return False
    shots = table.get("shots")
    if shots is not None and (
        not isinstance(shots, MappingProxyType)
        or not all(isinstance(row, MappingProxyType) for row in shots.values())
    ):
        return False
    for key in ("reach", "pace"):
        if key in table and not isinstance(table[key], MappingProxyType):
            return False
    return True


_FROZEN_VANILLA_TABLE = freeze_table(numbers())


def table_for_rules(rules):
    """Return a cached, deeply immutable `MappingProxyType` battle table for `LiveRuleset` or `CombatRules`.

    Guarantees exact bit-for-bit consistency whether called with a `LiveRuleset` or its derived
    `CombatRules`, using the canonical 80x80 melee matrix (`effective_melee_matrix`) and preserving
    immutable `FOUGHT` table identity.
    """
    if rules is None:
        return _FROZEN_VANILLA_TABLE
    if getattr(rules, "is_modded", None) is False:
        return _FROZEN_VANILLA_TABLE
    if getattr(rules, "provenance", None) == "openshc_141_base":
        return _FROZEN_VANILLA_TABLE

    is_frozen = bool(getattr(getattr(rules, "__dataclass_params__", None), "frozen", False))
    if is_frozen:
        entry = _FROZEN_RULES_OBJ_CACHE.get(id(rules))
        if entry is not None and entry[0]() is rules:
            return entry[1]

    def _remember(tbl):
        if is_frozen:
            rid = id(rules)
            try:
                ref = weakref.ref(rules, lambda _r, _id=rid: _FROZEN_RULES_OBJ_CACHE.pop(_id, None))
                _FROZEN_RULES_OBJ_CACHE[rid] = (ref, tbl)
            except TypeError:
                pass
        return tbl

    base = _FROZEN_VANILLA_TABLE
    tactical_ids = tuple(sorted(base["health"].keys()))
    tactical_set = frozenset(tactical_ids)

    raw_hp = getattr(rules, "unit_health", None) or {}
    health = dict(base["health"])
    for uid, val in raw_hp.items():
        iu = int(uid)
        if iu in tactical_set and val is not None:
            health[iu] = int(val)

    # Derive tactical melee damage directly from the exact 80x80 effective melee matrix
    eff_matrix = _FACTS._CORPUS_SCHEMA.effective_melee_matrix(rules)
    melee = _FACTS.tactical_melee_table(tactical_ids, eff_matrix)

    raw_arr = getattr(rules, "unit_arrow_damage", None) or {}
    raw_bolt = (
        getattr(rules, "unit_xbow_damage", None) or getattr(rules, "unit_bolt_damage", None) or {}
    )
    raw_stone = (
        getattr(rules, "unit_stone_damage", None) or getattr(rules, "unit_sling_damage", None) or {}
    )
    shots = {shooter: dict(row) for shooter, row in base["shots"].items()}
    for vic, dmg in raw_arr.items():
        iv = int(vic)
        if iv in tactical_set and dmg is not None:
            scaled = round(int(dmg) / _VANILLA_ARROW_BASELINE, 4)
            for shooter in _ARROW_SHOOTERS:
                if shooter in shots:
                    shots[shooter][iv] = scaled
    for vic, dmg in raw_bolt.items():
        iv = int(vic)
        if iv in tactical_set and dmg is not None:
            scaled = round(int(dmg) / _VANILLA_BOLT_BASELINE, 4)
            for shooter in _BOLT_SHOOTERS:
                if shooter in shots:
                    shots[shooter][iv] = scaled
    for vic, dmg in raw_stone.items():
        iv = int(vic)
        if iv in tactical_set and dmg is not None:
            scaled = round(int(dmg) / _VANILLA_STONE_BASELINE, 4)
            for shooter in _STONE_SHOOTERS:
                if shooter in shots:
                    shots[shooter][iv] = scaled

    raw_range = (
        getattr(rules, "unit_range", None) or getattr(rules, "unit_nominal_range", None) or {}
    )
    reach = dict(base["reach"])
    for shooter, rng in raw_range.items():
        ish = int(shooter)
        if ish in reach and rng is not None:
            reach[ish] = int(rng)

    raw_speed = getattr(rules, "unit_speed_level", None) or {}
    pace = dict(base["pace"])
    for uid, spd in raw_speed.items():
        iu = int(uid)
        if iu in pace and spd is not None:
            new_spd = max(0, int(spd))
            van_spd = max(0, int(_VANILLA_UNIT_SPEED.get(iu, 1)))
            pace[iu] = round(base["pace"][iu] * (new_spd + 1) / (van_spd + 1), 2)

    content_key = (
        tuple((k, health[k]) for k in tactical_ids),
        tuple((att, tuple(melee[att][vic] for vic in tactical_ids)) for att in tactical_ids),
        tuple((sh, tuple((k, shots[sh][k]) for k in sorted(shots[sh]))) for sh in sorted(shots)),
        tuple((k, reach[k]) for k in sorted(reach)),
        tuple((k, pace[k]) for k in sorted(pace)),
    )
    cached = _FROZEN_RULES_CACHE.get(content_key)
    if cached is not None:
        _FROZEN_RULES_CACHE.move_to_end(content_key)
        return _remember(cached)

    frozen_tbl = freeze_table(
        {
            "health": health,
            "melee": melee,
            "shots": shots,
            "reach": reach,
            "pace": pace,
            "lords": base["lords"],
        }
    )
    while len(_FROZEN_RULES_CACHE) >= _FROZEN_RULES_CACHE_MAX:
        _FROZEN_RULES_CACHE.popitem(last=False)
    _FROZEN_RULES_CACHE[content_key] = frozen_tbl
    return _remember(frozen_tbl)


def _resolve_table(table):
    """Accept a battle table mapping OR a `LiveRuleset`/`CombatRules` (resolved to an immutable table)."""
    if not isinstance(table, collections.abc.Mapping) and hasattr(table, "unit_health"):
        return table_for_rules(table)
    return table


def fight(mine, his, table, far=None):
    """Who is left when the two fight it out: ({kind: number} of mine, {kind: number} of his). Kinds the table does
    not hold take no part. `far`: how many tiles they stand apart now; None: farther than anybody shoots.
    The same few fights are asked about at every look, some hundred times: they are remembered. In probe 37 of
    27.12.2026 they took 4 of 59 seconds (DD-Berichte/SAI/belege/2026-12-25_eroeffnung/probe/probe37_stichprobe.json)."""
    table = _resolve_table(table)
    s0 = tuple(sorted((k, n) for k, n in mine.items() if n > 0))
    s1 = tuple(sorted((k, n) for k, n in his.items() if n > 0))
    far = None if far is None else math.ceil(far / APART) * APART
    key = (id(table), far, s0, s1)
    entry = FOUGHT.get(key)
    if entry is not None and entry[0] is table:
        FOUGHT.move_to_end(key)
        left, theirs = entry[1]
        return dict(left), dict(theirs)
    result = _fight(mine, his, table, far)
    while len(FOUGHT) >= REMEMBERS:
        FOUGHT.popitem(last=False)
    FOUGHT[key] = table, result
    left, theirs = result
    return dict(left), dict(theirs)


APART = 10  # source: own choice SAI 29.12.2026 - distances go in steps of so many tiles, so that a fight is found again
FOUGHT = collections.OrderedDict()  # (which table, how far apart, mine, his) -> (that table, so that no other gets its id; who is left)
REMEMBERS = (
    20000  # source: own choice SAI 27.12.2026 - it changes how long a look takes, not what it finds
)


def _fire(shooters, struck, far, table):
    """{kind: health} that these shooters {kind: how many} take off the other side in a tick, from so many tiles away. They spread over
    all they see, and the more of them aim at one man the less each of them takes (volley.py)."""
    shots, reach = table["shots"], table["reach"]
    seen = {kind: n for kind, n in struck.items() if far <= HIDDEN.get(kind, far)}
    heads, bows = sum(seen.values()), sum(n for kind, n in shooters.items() if far <= reach[kind])
    if not heads or not bows:
        return {}
    each = max(1.0, bows / heads) ** -volley.FEWER / heads
    return {
        kind: number
        * each
        * sum(
            n * volley.rate(by, far) * shots[by].get(kind, 0)
            for by, n in shooters.items()
            if far <= reach[by]
        )
        for kind, number in seen.items()
    }


def _closer(far, sides, fronts, table):
    """How far apart they are a step later. Whoever fights hand to hand walks at the others, the faster of the two sides; shooters
    among themselves come as near as the side takes that shoots less far. A lord stays where he is."""
    pace, reach = table["pace"], table["reach"]

    def speed(kinds):
        walk = {kind: n for kind, n in kinds.items() if kind in pace}
        return sum(n / pace[kind] for kind, n in walk.items()) / max(1, sum(walk.values()))

    if any(speed(front) for front in fronts):
        return max(0.0, far - STEP * max(speed(front) for front in fronts))
    longest = [max((reach.get(kind, 0) for kind in side), default=0) for side in sides]
    if not all(longest) or far <= min(longest):
        return far
    return max(min(longest), far - STEP * speed(sides[longest.index(min(longest))]))


def lord_left(health, his, table, far=None, lords=()):
    """The health a lord who has so much of it has left when he goes at these ({kind: number}) alone and all of them have fallen; 0 when he
    falls first, or when they do not all fall. `lords`: what each of the lords among them has left."""
    table = _resolve_table(table)
    most = max(
        (table["health"][LORD], health, *lords)
    )  # one lord counts as one, however much health he was given
    walks = dict(
        table,
        health={**table["health"], LORD: most},
        pace={**table["pace"], LORD: LORD_PACE},
    )
    wounded = {LORD: health}, ({LORD: sum(lords)} if lords else {})
    mine, theirs = _played({LORD: 1}, his, walks, far, wounded)
    return 0.0 if any(points > 0 for points in theirs.values()) else max(0.0, mine[LORD])


def _fight(mine, his, table, apart=None):
    health = table["health"]
    return tuple(
        {kind: math.ceil(points / health[kind]) for kind, points in pool.items() if points > 0}
        for pool in _played(mine, his, table, apart)
    )


def _played(mine, his, table, apart=None, wounded=({}, {})):
    """The health each kind of the two sides has left at the end: ({kind: health}, {kind: health}). `wounded`: what the kinds of a side
    have at the beginning, where that is not all of it."""
    health, melee, shots = table["health"], table["melee"], table.get("shots", {})
    pools = [
        {
            kind: number * health[kind]
            for kind, number in side.items()
            if number > 0 and kind in health
        }
        | {kind: points for kind, points in hurt.items() if side.get(kind)}
        for side, hurt in zip((mine, his), wounded, strict=True)
    ]

    def standing(pool):
        return {
            kind: math.ceil(points / health[kind]) for kind, points in pool.items() if points > 0
        }

    # they begin as far apart as the one who shoots farthest reaches; without shooters they stand hand to hand
    far = float(
        max((table["reach"][kind] for pool in pools for kind in pool if kind in shots), default=0)
    )
    far = far if apart is None else min(far, float(apart))
    for _round in range(LONGEST // STEP):
        sides = [standing(pool) for pool in pools]
        if not sides[0] or not sides[1]:
            break
        # those of his who ride off from everybody of hers: they keep as far away as they shoot
        away = {kind for kind in sides[1] if not any(gets_at(one, kind, table) for one in sides[0])}
        if away and away == set(sides[1]):
            far = float(min(table["reach"][kind] for kind in away))
        fronts = [{kind: n for kind, n in side.items() if kind not in shots} for side in sides]
        # a lord fights hand to hand, but he is no shield for his shooters: they are his
        shields = [{kind: n for kind, n in front.items() if kind != LORD} for front in fronts]
        blows = []
        for by, to in ((0, 1), (1, 0)):
            bows = {kind: n for kind, n in sides[by].items() if kind in shots}
            taken = {}
            if far > 0:
                taken = _fire(bows, sides[to], far, table)
                strikers = {}
            elif shields[by] or (by and away):
                # they shoot over those who stand before them, or from where they have ridden to
                for kind, n in bows.items():
                    back = table["reach"][kind] / (1 if by and kind in away else 2)
                    for hit, points in _fire({kind: n}, sides[to], back, table).items():
                        taken[hit] = taken.get(hit, 0) + points
                strikers = fronts[by]
            else:
                strikers = sides[by]
            # nobody gets at the shooters while somebody stands before them
            struck = fronts[to] if shields[to] else sides[to]
            if to and away:
                struck = {kind: n for kind, n in struck.items() if kind not in away}
            everybody = sum(struck.values())
            for kind, number in struck.items():
                points = (
                    number / everybody * sum(n * melee[one][kind] for one, n in strikers.items())
                )
                taken[kind] = taken.get(kind, 0) + points
            blows.append(taken)
        for pool, taken in ((pools[1], blows[0]), (pools[0], blows[1])):
            for kind, points in taken.items():
                pool[kind] -= STEP * points
        if far > 0 and away != set(sides[1]):
            far = _closer(far, sides, fronts, table)
    return pools


def wins(mine, his, table, far=None):
    """Whether somebody of mine is left and nobody of his."""
    left, theirs = fight(mine, his, table, far)
    return bool(left) and not theirs


def falls(mine, his, table, far=None):
    """Whether my lord, who is among `mine`, falls. Neither side need win: shooters who stand off and do him next to nothing are
    no danger to him, though he gets at none of them."""
    return LORD not in fight(mine, his, table, far)[0]


def needed(his, kind, table, beside=None, most=MOST, far=None):
    """The fewest units of one kind that win against `his`, fighting beside the units `beside`; `most` when not even
    so many do."""
    beside = dict(beside or {})

    def enough(number):
        with_them = dict(beside)
        with_them[kind] = with_them.get(kind, 0) + number
        return wins(with_them, his, table, far)

    low, high = 0, 1
    if not fight({}, his, table)[1] or enough(0):
        return 0  # nobody to fight, or what she has is enough
    while not enough(high):
        if high >= most:
            return most
        low, high = high, min(high * 2, most)
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (low, middle) if enough(middle) else (middle, high)
    return high


def outmatched_at_home(s, leaving, table):
    """Whether an army that comes at her takes her keep once `leaving` have gone, by the picture of situation.read: it wins
    against her lord, her shooters there and her melee units at home who are not among `leaving`. False while the picture does
    not tell whose men come at her, and for men who take no part in a fight.
    Team probe 34 (25.12.2026, the long one): at tick 55461 her 44 swordsmen set off against place 3, whose castle
    stood nearly empty - because his 51 swordsmen stood before hers. They met outside her walls, away from her archers; she
    lost all 44 and, within 5000 ticks, most of her town."""
    coming = s.get("approaching_kinds")
    kinds, positions, home = s.get("kinds"), s.get("positions"), s.get("home")
    if not coming or not kinds or not positions or home is None:
        return False
    staying = dict(s.get("home_kinds") or {})
    staying[LORD] = staying.get(LORD, 0) + 1
    gone = set(leaving)
    for nr in s["army"]["melee"]:
        if nr in gone or nr not in positions:
            continue
        (x, y), (mine_x, mine_y) = positions[nr], home
        if max(abs(x - mine_x), abs(y - mine_y)) <= AT_HOME:
            staying[kinds[nr]] = staying.get(kinds[nr], 0) + 1
    return any(falls(staying, his, table) for his in coming.values() if his)
