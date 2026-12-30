# -*- coding: utf-8 -*-
"""How many soldiers a computer lord has at his castle by the tick: what the matches against him have shown.

While her men are on their way his castle grows, and a storm or a raid is reckoned with the castle that will stand there when they
arrive (aims.py, raid.py). Each of these lords buys his soldiers in his own way: some with the gold they start with and hardly
any later, some a few every month for the whole match. A player who has met one of them knows that, and so does she: the numbers
lie in ai/catalog/garrisons.json, one table for each lord, taken from castles that were seen in matches and that nobody had
attacked yet. None of them is read out of the game's own plans for its lords.

Nothing here talks to the game."""

import json
import os

_CACHE = {}


def read(path=None):
    """({lord: {True: [(tick, shooters)], False: [(tick, who fight hand to hand)]}}, {lord: the kind most of the latter are of}) - `lord`: the
    number the game gives him."""
    resolved = os.path.abspath(
        path
        or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", "catalog", "garrisons.json"
        )
    )
    if resolved in _CACHE:
        return _CACHE[resolved]
    with open(resolved, encoding="utf-8") as handle:
        lords = {int(lord): row for lord, row in json.load(handle)["lords"].items()}
    tables = {lord: {True: row["shooters"], False: row["fighters"]} for lord, row in lords.items()}
    result = tables, {lord: row["most_fight_as"] for lord, row in lords.items()}
    _CACHE[resolved] = result
    return result


TABLES, KINDS = read()


def at(lord, shooters, tick):
    """How many shooters, or how many who fight hand to hand, this lord has at a tick: between two lines of his table in proportion,
    before the first and after the last as there. Of whom she knows nothing (a human player, too): the mean of all she knows."""
    if lord not in TABLES:
        return sum(at(known, shooters, tick) for known in TABLES) / len(TABLES)
    before = TABLES[lord][shooters][0]
    for after in TABLES[lord][shooters]:
        if tick <= after[0]:
            share = (tick - before[0]) / (after[0] - before[0]) if after[0] > before[0] else 0
            return before[1] + (after[1] - before[1]) * max(0.0, share)
        before = after
    return before[1]


def comes(lord, shooters, now, then):
    """How many more of them he has at the tick `then` than `now`; none when it lies behind her."""
    return max(0.0, at(lord, shooters, then) - at(lord, shooters, now)) if then > now else 0.0
