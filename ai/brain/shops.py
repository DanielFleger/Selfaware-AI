"""Where SamurAI's workshops stand: in blocks of four around her stockpile.

Daniel 25.12.2026, watching her castle: her workshops stood wherever there was room. How he builds his own,
told the same evening: three or four armouries, then four workshops in a square and the next square a tile apart, as
near to the stockpile as can be, until two dozen stand - and no entrance may be built over, else the man who works there
is gone. She does it with one armoury, and begins when her castle has grown (run.py, growth_gold), not while the first
slaves dig as he does: both are Daniel's to decide.

What a workshop brings hangs on the ways around it: its man fetches the wood from the stockpile a piece at a time -
one for a spear, two for a bow or a pike, three for a crossbow -, works, carries his ware to the armoury and comes
back. Of 4,026 rounds of poleturners in the matches of the night to 25.12.2026 (belege/2026-12-26_werkstaetten/
kreislauf.txt, weg_gegen_abstand.txt) the middle one took 1,100 ticks where stockpile, workshop and armoury stood 8
steps apart in all, and 2,500 where they stood 50 apart: most of his time he walked.

  a block      four places in a square, a lane from the next block and from the stockpile: every workshop has two sides
               on a lane, and one of them is enough. The game looks for an entrance on the ring of tiles around a building,
               from the middle of the side towards +y on, takes the first free one its people can walk to, and looks
               again when that one is built over (shc-lexicon entrances.json) - so a workshop may cover the tile where
               its neighbour's man went in
  its ways     are counted from that entrance (door), not from the building: the two workshops of a block that turn
               their back to the stockpile are twice as far from it as the two that face it
  laid out     once her opening stands, and anew every game month until all her workshops stand (ai/run.py, lay_out):
               a block she has begun stays, the others go where the ways are shortest now. Nothing else is built on
               their ground; the huts of hers that stand on it go when the place is needed
  the armoury  on the place of the blocks that makes the rounds of all the others shortest

What a round takes and what it brings is works.py's business (by_place). "belege" is DD-Berichte/SAI/belege. In the
catalog (ai/catalog/tactics.json) this is part of eco.short_paths.
"""

import importlib.util
import os
import sys
from collections import deque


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
SIDE = _FACTS.BUILDING_SIDE[
    _FACTS.ARMOURY_TYPE
]  # source: ai/facts.py BUILDING_SIDE (fletcher, poleturner, armoury)
BLOCK = 2 * SIDE
LANE = 1  # source: Daniel 25.12.2026, of his blocks: a tile apart
WANTED = 24  # source: Daniel 25.12.2026: about so many weapon buildings he builds
FAR = 16  # source: reckoned 26.12.2026 with works.by_place - a workshop whose man walks farther to the stockpile than so many
# tiles does not bring its price back within run.py's DURABLE_MONTHS
STORES = 8  # so many places nearest to the stockpile are tried for the armoury: the eighth is already farther than a block
RING = (
    ((2, 4), (1, 4), (0, 4))
    + tuple((-1, y) for y in (3, 2, 1, 0))
    + tuple((x, -1) for x in (0, 1, 2, 3))
    + tuple((4, y) for y in (0, 1, 2, 3))
    + ((3, 4),)
)  # source: shc-lexicon entrances.json, "rule" - a building's entrance is the first of these tiles that is free and can
# be walked to; the order seen on 556 workshops of the matches of 25.12.2026 (belege/2026-12-26_werkstaetten/
# beine_der_runde.txt): (2, 4) 532 times, (-1, 3) 18, (-1, 1) 5 and (4, 0) once


def cells(block):
    """The four places of a block."""
    return [(block[0] + dx, block[1] + dy) for dx in (0, SIDE) for dy in (0, SIDE)]


def tiles(corner, side):
    return {(corner[0] + dx, corner[1] + dy) for dx in range(side) for dy in range(side)}


def around(corner, side):
    """The ring of tiles around a square, without its corners, each one a step from the next (around a corner it is a
    step across)."""
    x, y = corner
    return (
        [(x + i, y - 1) for i in range(side)]
        + [(x + side, y + i) for i in range(side)]
        + [(x + side - 1 - i, y + side) for i in range(side)]
        + [(x - 1, y + side - 1 - i) for i in range(side)]
    )


def walks(sources, ground):
    """tile -> how many tiles one walks to it from the nearest of `sources`, over the tiles of `ground`."""
    steps, line = {tile: 0 for tile in sources}, deque(sources)
    while line:
        x, y = line.popleft()
        far = steps[x, y] + 1
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                tile = (x + dx, y + dy)
                if tile in ground and tile not in steps:
                    steps[tile] = far
                    line.append(tile)
    return steps


def door(place, ground):
    """The tile the game takes for the entrance of a building of SIDE at this corner: the first of its ring that is
    `ground` its people walk on. None when there is none: its man would be gone."""
    for dx, dy in RING:
        if (place[0] + dx, place[1] + dy) in ground:
            return place[0] + dx, place[1] + dy
    return None


def _to_stockpile(block, steps):
    """How far the men of the four places of a block walk to the stockpile, as long as nothing but the block itself is
    in their way: along its lane to the tile nearest to the stockpile, and on from there. None for a place they cannot
    walk from."""
    lane = around(block, BLOCK)
    known = [i for i, tile in enumerate(lane) if tile in steps]
    if not known:
        return [None] * 4
    out = min(known, key=lambda i: steps[lane[i]])
    ways = {}
    for turn in (1, -1):  # both ways round, each as far as one can walk
        for n in range(len(lane)):
            tile = lane[(out + turn * n) % len(lane)]
            if tile not in steps:
                break
            ways[tile] = min(ways.get(tile, len(lane)), n)
    doors = [door(cell, ways) for cell in cells(block)]
    return [None if at is None else ways[at] + steps[lane[out]] for at in doors]


def laid(free, ground, wood, piles, begun=(), wanted=WANTED + 1, others=()):
    """The corners of her blocks: the ones `begun`, and new ones until `wanted` places are free in them - the block whose
    men walk least first, a whole one before a part of one. `free`: the corners the game has a place for a workshop at.
    `ground`: the tiles one can walk on. `wood`: the tiles in her stockpile the wood is fetched at. `piles`: [(corner,
    side)] of her stockpile's blocks and of ground that is wanted for another one: a lane stays free around them.
    `others`: tiles from which people go to her stockpile, or by it. A block that would shut one of them off from it is
    none: beside a crossing of eight tiles between her fire and the wood a plan had closed it (the eleventh checker,
    26.12.2026)."""
    steps = walks([tile for tile in wood if tile in ground], ground)
    others = {tile for tile in others if tile in steps}
    blocks = list(begun)
    left = wanted - sum(cell in free for block in blocks for cell in cells(block))

    def apart(corner):
        """Whether a lane lies between a block at this corner and her stockpile, and every other block."""
        return all(_gap(corner, BLOCK, pile, side) >= LANE for pile, side in piles) and all(
            _gap(corner, BLOCK, block, BLOCK) >= LANE for block in blocks
        )

    offers = {}
    for block in {(x - dx, y - dy) for x, y in free for dx in (0, SIDE) for dy in (0, SIDE)}:
        far = [
            way
            for cell, way in zip(cells(block), _to_stockpile(block, steps), strict=True)
            if cell in free and way is not None and way <= FAR
        ]
        if far and apart(block):
            offers[block] = (sum(FAR + 1 - way for way in far), len(far))
    while left > 0 and offers:
        best = max(offers, key=lambda block: (offers[block], block))
        gain = offers.pop(best)
        if others and _shut(others, [*blocks, best], free, ground, wood):
            continue
        left -= gain[1]
        blocks.append(best)
        offers = {block: gain for block, gain in offers.items() if apart(block)}
    return blocks


def _shut(others, blocks, free, ground, wood):
    """Whether one of these tiles has no way to the wood any more once all places of these blocks are built."""
    built = {t for at in blocks for cell in cells(at) if cell in free for t in tiles(cell, SIDE)}
    steps = walks([tile for tile in wood if tile in ground], ground - built)
    return any(tile not in steps and tile not in built for tile in others)


def _gap(one, its, other, side):
    """How many tiles lie between two squares; less than 0 when they share one."""
    return max(max(other[k] - one[k] - its, one[k] - other[k] - side) for k in (0, 1))


class Plan:
    """Her blocks with the ways of every place in them, once all of them are built.
    `ways`: place -> (tiles from its entrance to the wood in her stockpile, tiles to the armoury's); `store`: the
    armoury's place; `places`: both, the ground nothing else is built on. A place whose man could not walk to the
    stockpile is none."""

    def __init__(self, blocks, free, ground, wood, store=None):
        self.blocks, self.store, self.ways = list(blocks), None, {}
        fixed = set() if store is None else tiles(store, SIDE)
        places, near = None, [cell for at in self.blocks for cell in cells(at) if cell in free]
        # a place too far to walk to stays open ground, and the ways of the others change with it
        while near != places:
            places = near
            lanes = ground - fixed - {tile for place in places for tile in tiles(place, SIDE)}
            steps = walks([tile for tile in wood if tile in lanes], lanes)
            doors = {place: door(place, steps) for place in places}
            near = [place for place in places if doors[place] and steps[doors[place]] <= FAR]
        if store is None:
            # the armoury makes a round longer for everybody, so it stands near the stockpile itself
            stores = sorted(doors, key=lambda place: (steps[doors[place]], place))[:STORES]
        else:
            stores = [store]
            doors[store] = door(store, steps)
        best = None
        for place in stores:
            far = walks([doors[place]], lanes) if doors[place] is not None else {}
            ways = {p: (steps[at], far[at]) for p, at in doors.items() if p != place and at in far}
            rounds = sum(sum(way) for way in ways.values())
            if best is None or (-len(ways), rounds, place) < best[0]:
                best = (-len(ways), rounds, place), ways
        if best is not None:
            self.store, self.ways = best[0][2], best[1]
        self.places = [*self.ways, self.store] if self.ways else []
