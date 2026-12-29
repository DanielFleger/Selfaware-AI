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

What this leaves out, and what therefore is not known from it: arrows (a shooter counts as the melee fighter he is),
walls, who reaches whom, and the keep a lord stands on. Held against fights in the game on 25.12.2026: in team
probe 23, on open ground, 15 swordsmen against 10 left 12 (reckoned 11), 20 against 10 left 18 (17), 10 against 20
Arabian archers left 7 (8); in team probe 24, 24 swordsmen at a castle with 24 swordsmen, 9 archers and its lord
all fell and left the defender 14 swordsmen (reckoned 15) - and all 9 archers on the keep, of whom the reckoning
had 5 fall. Not measured: a lord alone, walls, other kinds.
"""

import json
import math
import os

STEP = 10  # source: own choice SAI 25.12.2026 - so many game ticks are reckoned in one go; it changes how fine the
# reckoning is, not what the game does
MOST = 500  # source: own choice SAI 25.12.2026 - the most units of one kind the reckoning asks about; no castle of
# the probe matches held a tenth of that
LONGEST = 20000  # source: own choice SAI 25.12.2026 - game ticks after which a fight that nobody wins is left as it is
LORD = 55  # source: src/selfaware/execution/lordschutz.py, type 55
AT_HOME = 40  # source: ai/brain/situation.py THREAT_RADIUS - what stands that near a keep stands at that keep


def numbers(path=None):
    """The game's table: {"health": {kind: points}, "melee": {kind: {kind: points a tick}}, "lords": {computer player: how many
    hundredths of the health of a human's lord his has}, "assassins": {computer player: how many he takes along at most}}."""
    path = path or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "catalog", "fight.json"
    )
    with open(path, encoding="utf-8") as handle:
        read = json.load(handle)
    health = {int(kind): points for kind, points in read["health"].items()}
    melee = {
        int(kind): {int(other): points for other, points in row.items()}
        for kind, row in read["melee"].items()
    }
    # siege engines: a man takes health off them hand to hand as off anybody, and they hardly any off him
    for kind, engine in read.get("engines", {}).items():
        health[int(kind)] = engine["health"]
        melee[int(kind)] = {int(man): points for man, points in engine["takes"].items()}
        for man, points in engine["loses"].items():
            melee[int(man)][int(kind)] = points
    for row in melee.values():
        for kind in health:
            row.setdefault(kind, 0)  # an engine does nothing to an engine
    by_player = {
        name: {int(player): number for player, number in read[name].items()}
        for name in ("lords", "assassins")
    }
    return {"health": health, "melee": melee, **by_player}


def fight(mine, his, table):
    """Who is left when the two fight it out: ({kind: number} of mine, {kind: number} of his). Kinds the table does
    not hold take no part. The same few fights are asked about at every look, some hundred times: they are remembered. In probe 37 of
    27.12.2026 they took 4 of 59 seconds (DD-Berichte/SAI/belege/2026-12-25_eroeffnung/probe/probe37_stichprobe.json)."""
    sides = (tuple(sorted((k, n) for k, n in side.items() if n > 0)) for side in (mine, his))
    key = (id(table), *sides)
    if key not in FOUGHT:
        if len(FOUGHT) >= REMEMBERS:
            FOUGHT.clear()
        FOUGHT[key] = table, _fight(mine, his, table)
    left, theirs = FOUGHT[key][1]
    return dict(left), dict(theirs)


FOUGHT = {}  # (which table, mine, his) -> (that table, so that no other gets its id; who is left)
REMEMBERS = (
    20000  # source: own choice SAI 27.12.2026 - it changes how long a look takes, not what it finds
)


def _fight(mine, his, table):
    health, melee = table["health"], table["melee"]
    pools = [
        {
            kind: number * health[kind]
            for kind, number in side.items()
            if number > 0 and kind in health
        }
        for side in (mine, his)
    ]

    def standing(pool):
        return {
            kind: math.ceil(points / health[kind]) for kind, points in pool.items() if points > 0
        }

    for _round in range(LONGEST // STEP):
        sides = [standing(pool) for pool in pools]
        if not sides[0] or not sides[1]:
            break
        blows = []
        for strikers, struck in ((sides[0], sides[1]), (sides[1], sides[0])):
            everybody = sum(struck.values())
            blows.append(
                {
                    kind: STEP
                    * number
                    / everybody
                    * sum(n * melee[by][kind] for by, n in strikers.items())
                    for kind, number in struck.items()
                }
            )
        for pool, taken in ((pools[1], blows[0]), (pools[0], blows[1])):
            for kind, points in taken.items():
                pool[kind] -= points
    return standing(pools[0]), standing(pools[1])


def wins(mine, his, table):
    """Whether somebody of mine is left and nobody of his."""
    left, theirs = fight(mine, his, table)
    return bool(left) and not theirs


def needed(his, kind, table, beside=None, most=MOST):
    """The fewest units of one kind that win against `his`, fighting beside the units `beside`; `most` when not even
    so many do."""
    beside = dict(beside or {})

    def enough(number):
        with_them = dict(beside)
        with_them[kind] = with_them.get(kind, 0) + number
        return wins(with_them, his, table)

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
    return any(
        bool(fight({}, his, table)[1]) and not wins(staying, his, table)
        for his in coming.values()
        if his
    )
