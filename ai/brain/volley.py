"""Whom an enemy's shooters pick among the assassins they see, and what they take off them.

The game's own choice (acquireShootTarget, 0x0054B0D0): the lowest score wins, 8 for each tile of distance and 50 for each shooter who
aims at that one already. Somebody nobody aims at yet wins as long as his score is not half as much again as the lowest. After every
shot a shooter picks anew. So their fire spreads over all they see, and whoever is nearer gets it first.

What it costs was measured in 17 matches with exactly that choice (DD-Berichte/SAI/belege/2026-12-26_raubzug, feuer_je_ziel_fit.txt):
a man nobody aims at loses next to nothing, and a shooter hits three times as often from 8 tiles as from 50. Two who aim at the same
man do not take twice as much: n of them take n^-0.4 of n times as much."""

import importlib.util
import os
import sys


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
ASSASSIN, ARCHER, SLINGER = _FACTS.ASSASSIN, _FACTS.ARCHER, _FACTS.SLINGER  # source: ai/facts.py
FIRE_THROWER = _FACTS.FIRE_THROWER  # source: ai/facts.py (reach 11 in ai/catalog/fight.json)
FIRE_THROWER_REACH = _FACTS.RANGE[FIRE_THROWER]
# What one shooter who aims at an assassin takes off him in a tick, by how many tiles he is away: ((up to so many, health)). source:
# feuer_je_ziel_fit.txt
RATES = {
    ARCHER: ((8, 8.98), (14, 8.21), (20, 6.50), (28, 4.79), (36, 4.47), (44, 3.44), (54, 2.55)),
    SLINGER: ((8, 6.78), (14, 6.19), (22, 5.6)),
}
# The others hit so many times as hard as an archer. source: for the Arab archer (70) and the crossbowman (23) read in the game and counted
# hit by hit in 42 matches of 27.12.2026, session WEG (belege/2026-12-27_klettern/skripte, k178, k179, k182): 70 shoots every 90 ticks
# instead of every 129, a bolt takes 8,000 instead of 1,500 health but comes every 228 ticks and hits less than half as often.
# With them her reckoning tells the storms he fell in from the others in 94 of 100 pairs instead of 77 (k177). The horse
# archer (74) and the fire thrower (76): ai/brain/cover.py TAKES, reckoned and not measured
HARDER = {70: 1.43, 23: 1.33, 74: 1.67, 76: 17.6}
FEWER = 0.4  # source: feuer_je_ziel_fit.txt - n who aim at one man take n to the minus this each
EACH, MATE = (
    8,
    50,
)  # source: 0x0054B0D0 - the score of a tile of distance, and of a shooter who aims at him already
HAND, MORE = (
    5,
    200,
)  # source: the same - for whoever fights hand to hand: so many times that, and so much more
FREE = 1.5  # source: the same - whom nobody aims at wins up to so many times the lowest score


def rate(kind, far):
    """The health this shooter takes off a man in a tick when he aims at him from so many tiles."""
    if kind == 72:
        if far <= 8:
            return 6.78
        if far <= 14:
            return 6.19
        if far <= 22:
            return 5.6
        return 0.0
    if kind == 76:
        if far > FIRE_THROWER_REACH:
            return 0.0
        return 17.6 * 8.98 if far <= 8 else 17.6 * 8.21
    if far <= 20:
        base = 8.98 if far <= 8 else (8.21 if far <= 14 else 6.50)
    elif far <= 36:
        base = 4.79 if far <= 28 else 4.47
    elif far <= 44:
        base = 3.44
    elif far <= 54:
        base = 2.55
    else:
        return 0.0
    if kind == 22:
        return base
    if kind == 70:
        return 1.43 * base
    if kind == 23:
        return 1.33 * base
    if kind == 74:
        return 1.67 * base
    return HARDER.get(kind, 1.0) * base


def alone(sees, men):
    """The health so many men who stand together lose in a tick, all of them, when there is nobody else to shoot at. `sees`: {shooter:
    (his kind, how many tiles he is away)} of those with a free line to them."""
    if not sees or not men:
        return 0.0
    return sum(rate(*one) for one in sees.values()) * max(1.0, len(sees) / men) ** -FEWER


def shared(groups):
    """The health each of these groups loses in a tick, when his shooters pick among all of them: [(sees, how many men)], as for
    alone()."""
    if len(groups) == 1:
        return [alone(*groups[0])]
    aimed, took = [0] * len(groups), [0.0] * len(groups)
    whom = {}  # shooter -> [(which group he sees, how many they are, his kind, how many tiles)]
    for at, (sees, men) in enumerate(groups):
        if men:
            for shooter, (kind, far) in sees.items():
                whom.setdefault(shooter, []).append((at, men, kind, far))
    for shooter in sorted(whom):
        best = lone = None
        for one in whom[shooter]:
            mates = aimed[one[0]] // one[1]
            score = HAND * (EACH * one[3] + MATE * mates) + MORE
            if best is None or score < best[0]:
                best = score, one
            if not mates and (lone is None or score < lone[0]):
                lone = score, one
        at, _, kind, far = lone[1] if lone and lone[0] < FREE * best[0] else best[1]
        aimed[at] += 1
        took[at] += rate(kind, far)
    return [
        health * max(1.0, number / men) ** -FEWER if men else 0.0
        for health, number, (_, men) in zip(took, aimed, groups, strict=True)
    ]
