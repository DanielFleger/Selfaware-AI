"""Where SamurAI builds.

Daniel 24.12.2026, watching her probe matches: "deine strat ist momentan auch nur bsiepiel nicht wirklich logisch-
keine geseasonten farmen, nahe am kornspeicher maximale apfelerzeugnisse, holzfäller an bäumen, gebäude sollten sich
niemals unnötig den eingang versperren etc."
Until then every building but the first woodcutter's hut went to the free place nearest to her keep. What that gave
(measured 24.12.2026, team probe 4, place 2 at tick 2992): nine huts in one block where the trees were long cut, and
eight apple farms 20 to 40 tiles from her granary.

Three rules, and where each building is looked for:
  the granary       next to where apple farms can stand - the fertile ground is where it is, so the granary goes to it
  an apple farm     around her granary: the shorter the farmer's way, the more apples
  a woodcutter      at trees that stand now, where there are many of them, the nearest such place to her keep -
                    but not at her granary: the palms of the fertile ground are a wood too, and a hut there takes
                    ground a farm could use (measured 24.12.2026, team probe 5: six of nine huts stood between her farms)
  everything else   around her keep
  and no building may cover the tile in front of a door, or a tile next to that one

This file names the spot a place search starts from and says whether a place the game offers is allowed. The search
itself and the building are the hands' (ai/hands/hands.py). What to build is the business of growth.py and economy.py.
"""

DOOR_ROOM = 1  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide; tiles around the tile in front of a door that stay free
GROVE_CELL = 6  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide; the side of the squares trees are counted in
GROVE = 12  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide; trees in a square and the eight around it that make a place worth a woodcutter
FARMLAND = 25  # source: measured 24.12.2026 (team probe 5, place 2 at tick 3000): her nine farms stood 4 to 20 tiles from her granary; tiles around a granary that are kept for farms


def distance(a, b):
    """Chessboard distance, as ai/hands/hands.py counts it."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def doors(table):
    """The tile in front of the door of every building, from the bridge's table of every building (ai/record/tables.py:
    English column names, rows of numbers). A building without a door names none (0,0). None for a table that names
    no doors at all (a bridge older than these columns): then nothing is known about doors."""
    columns = table["columns"]
    if "entry_x" not in columns or "entry_y" not in columns:
        return None
    at = [columns.index(name) for name in ("entry_x", "entry_y")]
    found = {tuple(row[i] for i in at) for row in table["rows"]}
    return found - {(0, 0)}


def clear_of_doors(place, size, door_tiles):
    """True when a building of `size` tiles a side at `place` (its corner with the lowest x and y) leaves every door
    its tile and the tiles next to that one."""
    x, y = place
    for door_x, door_y in door_tiles:
        if (
            x - DOOR_ROOM <= door_x < x + size + DOOR_ROOM
            and y - DOOR_ROOM <= door_y < y + size + DOOR_ROOM
        ):
            return False
    return True


def owned(table, place, building_type):
    """The corner tile of every building of one type that a place owns, from the same table."""
    columns = table["columns"]
    at = [columns.index(name) for name in ("owner", "type", "x", "y")]
    rows = [[row[i] for i in at] for row in table["rows"]]
    return [(x, y) for owner, kind, x, y in rows if owner == place and kind == building_type]


def grove(trees, home, granaries=()):
    """The tree to build a woodcutter's hut at: the one nearest to her keep that stands among many - at least GROVE
    trees in its square of the map and the eight around it - and not within FARMLAND tiles of one of her granaries.
    Where no tree stands among so many, the nearest tree; None without trees (or with trees on her farmland only)."""
    trees = [tree for tree in trees if all(distance(tree, store) > FARMLAND for store in granaries)]
    if not trees:
        return None
    squares = {}
    for x, y in trees:
        key = (x // GROVE_CELL, y // GROVE_CELL)
        squares[key] = squares.get(key, 0) + 1

    def around(tree):
        cx, cy = tree[0] // GROVE_CELL, tree[1] // GROVE_CELL
        return sum(squares.get((cx + dx, cy + dy), 0) for dx in (-1, 0, 1) for dy in (-1, 0, 1))

    def near(tree):
        return (distance(tree, home), tree)

    dense = [tree for tree in trees if around(tree) >= GROVE]
    return min(dense or trees, key=near)
