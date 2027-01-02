"""Where her assassins and slaves wait for their next strike or raid: out at her farms and workplaces, not beside her keep.

Nobody sees an enemy's assassin before he is within 20 tiles of a soldier, and two of his blows fell a farm. In four matches against
another SamurAI (27.12.2026) single ones of them tore 232 houses down, not one of these within 20 tiles of a keep - and beside the keep
stood 3 to 6 assassins the whole time and waited for the others of their next strike (DD-Berichte/SAI/belege/2026-12-26_raubzug/
wache_auf_dem_feld.txt). Out there they cost nothing more. They see who comes, and what her council does about an enemy at her houses
(army.py, _tasks) begins 20 tiles from him instead of never. In pairs, because two of them fell one without losing a man, and one
against one is a draw (battle.py). The slaves who wait for a raid stand one by one where no pair is: they fell nobody, but any soldier
shows an assassin who comes near, and whom somebody sees her archers shoot and her men go at.

Each pair waits before the door of a house, wherever that stands: her own people walk there, so there is a way to it. In probe 35 none
was to wait farther from her keep than 36 tiles, and 46 of her houses fell as before: they stood 40 to 70 tiles out. They come back to
her keep while an army is on its way to it.
"""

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
PAIR = 2
SEEN = (
    _FACTS.ASSASSIN_SEEN
)  # source: ai/facts.py ASSASSIN_SEEN - so near to a soldier an assassin of the enemy is seen
# A pair covers the houses within so many tiles: whoever is at one of them they see from every side of it, and they are with him before he
# has felled the next one (two blows, 186 ticks, and the way there; ai/brain/assassin.py). source: own choice SAI 27.12.2026, not
# measured - Daniel's to decide
COVERS = 15
ANEW = 400  # source: ai/brain/strike.py SURVEY - as often she reckons the next strike anew, too
STAYS = 1.25  # source: own choice SAI 27.12.2026 - so much more another place has to cover before a pair walks there
FLAMES = 6  # source: ai/brain/raid.py - a house has up to 4 tiles a side, and its fire burns whoever stands 2 tiles from it


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def places(houses, doors, home, number, lately=(), old=(), others=()):
    """The tiles where `number` pairs wait, the one that covers most first. `houses`: {number: raid.House} of hers; `doors`: {number: the
    tile before its door}; `home`: her keep - what is near it her archers up there see -; `lately`: where houses of hers fell to somebody's
    hands of late, for whoever came there comes again; `old`: where they wait already; `others`: where somebody else of hers waits: what
    these see needs nobody more."""
    left = {
        nr: house.worth * (1 + sum(apart(house.corner, at) <= COVERS for at in lately))
        for nr, house in houses.items()
        if house.worth
        and apart(house.corner, home) > SEEN
        and not any(apart(house.corner, at) <= COVERS for at in others)
    }
    burning = [house.corner for house in houses.values() if house.burns]
    stand = {
        doors[nr]
        for nr in houses
        if nr in doors and not any(apart(doors[nr], at) <= FLAMES for at in burning)
    }
    around = {
        tile: [nr for nr in left if apart(houses[nr].corner, tile) <= COVERS] for tile in stand
    }
    found = []

    def covers(tile):
        return sum(left.get(nr, 0) for nr in around[tile]) * (STAYS if tile in old else 1)

    while around and len(found) < number:
        best = max(around, key=lambda tile: (covers(tile), -apart(tile, home), tile))
        if not covers(best):
            break
        found.append(best)
        for nr in around[best]:
            left.pop(nr, None)
    return found


def share(tiles, men, positions, before):
    """{man: where he waits}: as many men at each tile as at the others, one more at those that cover most. Who waits at one of them
    already stays there, the others go to the nearest."""
    if not tiles:
        return {}
    room = {
        tile: len(men) // len(tiles) + (n < len(men) % len(tiles)) for n, tile in enumerate(tiles)
    }
    found = {}
    for nr in men:
        tile = before.get(nr)
        if room.get(tile):
            found[nr] = tile
            room[tile] -= 1
    rest = [nr for nr in men if nr not in found]
    for tile in tiles:
        rest.sort(key=lambda nr, tile=tile: (apart(positions[nr], tile), nr))
        found.update(dict.fromkeys(rest[: room[tile]], tile))
        del rest[: room[tile]]
    return found


class Lookouts:
    def __init__(self, size=PAIR):
        self.size = size  # so many of them to a place
        self.at = {}  # man -> the tile where he waits
        self.tiles, self.asked, self.looked = [], None, None

    def told(self, s, men, needless=False, others=()):
        """{man: the tile where he waits} for these, who have nothing else to do. {}: they stay at her keep - nobody unseen can come, or
        an army does (`needless`), or nothing of hers stands farther out where nobody of `others` waits."""
        houses, doors, tick = s.get("mine") or {}, s.get("doors") or {}, s["tick"]
        if not men or not houses or needless:
            self.at = {}
            return self.at
        asked = max(1, len(men) // self.size), frozenset(others)
        burns = any(
            house.burns and apart(house.corner, tile) <= FLAMES
            for house in houses.values()
            for tile in self.tiles
        )
        if (
            self.looked is None
            or asked != self.asked
            or burns
            or not 0 <= tick - self.looked < ANEW
        ):
            self.looked, self.asked = tick, asked
            lately = s.get("struck_lately") or ()
            self.tiles = places(houses, doors, s["home"], asked[0], lately, self.tiles, others)
        self.at = share(self.tiles, men, s["positions"], self.at)
        return self.at
