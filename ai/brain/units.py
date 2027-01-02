"""Every unit of the game in one table: what it costs, where it is raised, what it can do.

Until 30.12.2026 prices stood in aims.py and army.py and who fills a moat in army.py. The table is ai/catalog/units.json, for health,
reach and pace fight.json beside it. Who rides off from whoever walks at him was tried in the game and stands in battle.py (RIDES)."""

import json
import os
from typing import NamedTuple

FIVE = 5  # source: shc-lexicon goods.json - a price of the market is that of five pieces


class Unit(NamedTuple):
    """`raised`: the building or guild it comes from. `goods`: the wares it takes from her armoury, `horse`: one from her stables.
    `health`, `reach` in tiles (0: hand to hand) and `pace` in ticks a tile, None where nobody has read it."""

    kind: int
    name: str
    raised: str
    gold: int
    goods: tuple
    horse: bool
    fills_moats: bool
    on_towers: bool
    health: int | None
    reach: int
    pace: float | None


def _load(name):
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "catalog", name)
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def table():
    """({kind: Unit}, {ware: the gold for one piece at the market})."""
    read, fight = _load("units.json"), _load("fight.json")
    engines = fight["engines"]
    found = {}
    for kind, row in read["units"].items():
        health = fight["health"].get(kind, engines.get(kind, row).get("health"))
        found[int(kind)] = Unit(
            int(kind),
            row["name"],
            row["from"],
            row["gold"],
            tuple(row["goods"]),
            row["horse"],
            row["fills_moats"],
            row["on_towers"],
            health,
            fight["reach"].get(kind, 0) or engines.get(kind, {}).get("reach") or 0,
            fight["pace"].get(kind),
        )
    return found, {int(ware): gold // FIVE for ware, gold in read["five_pieces"].items()}


UNITS, PIECE = table()


def price(kind, piece=None):
    """The gold a unit costs with its weapons at what the market takes for them (`piece`: {ware: gold}, else the base game's). Not in it:
    the peasant, the horse, and the engineers of an engine."""
    unit, piece = UNITS[kind], piece or PIECE
    return unit.gold + sum(piece[ware] for ware in unit.goods)
