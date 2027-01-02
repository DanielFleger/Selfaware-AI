"""Where SamurAI builds.

Daniel 24.12.2026, watching her probe matches: "deine strat ist momentan auch nur bsiepiel nicht wirklich logisch-
keine geseasonten farmen, nahe am kornspeicher maximale apfelerzeugnisse, holzfäller an bäumen, gebäude sollten sich
niemals unnötig den eingang versperren etc."
Until then every building but the first woodcutter's hut went to the free place nearest to her keep. What that gave
(measured 24.12.2026, team probe 4, place 2 at tick 2992): nine huts in one block where the trees were long cut, and
eight apple farms 20 to 40 tiles from her granary.

The rules, and where each building is looked for. In a match she comes into before anything of hers works from her
stockpile, ground.py has divided the ground around her keep first: it names the place of her stockpile and of her
granary, the fields of her first farms and the middle of her living quarter, and nothing else is built on the ground it
keeps. In every other match the places are the ones named here.
  the granary       next to where apple farms can stand - the fertile ground is where it is, so the granary goes to it
  an apple farm     around her granary: the shorter the farmer's way, the more apples
  a woodcutter      at a tree he can fell, the nearest to the stockpile he carries his wood to that still has room:
                    his next hut goes to another tree near it before a second one goes to the same (Daniel 25.12.2026:
                    well spread, but at the near wood around the stockpile), and no more than three huts for every tree (Daniel
                    06.10.2026: "Drei Holzfaeller je Baum") - within her reach, and not at her granary: the palms of the
                    fertile ground are trees too, and a hut there takes ground a farm could use (measured 24.12.2026,
                    team probe 5: six of nine huts stood between her farms); where the fields of her first farms are
                    kept free (ground.py) it may stand near her granary
  an ox tether      at a stone pile that wants one (untethered): his man carries the stones from the pile to his ox one
                    by one. Until 25.12.2026 it stood at the quarry's corner, 3 to 10 tiles from the pile (belege/
                    2026-12-25_eroeffnung/joch_am_haufen.txt)
  a hovel, an inn,  in her living quarter: around one tile on the side of her keep away from her stockpile (quarter);
  the market        with the ground divided an inn stands between her stockpile and her keep
  everything else   around her keep
  and no building may cover the tile in front of a door or a tile next to that one - of another building, or its own

And when an apple farm may be planted at all (the catalog's eco.seasoning, Daniel 04.10.2026: "nebeneinanderliegende
Plantagen genau dann setzen, wenn eine von Frühling in Sommer wechselt"): her farms are planted in groups. A group is
open while the trees of its first farm are young (stage 0); the next group begins when they are ripe (stage 3) - its
trees then ripen as the trees before them stop bearing, and the groups take turns. While the trees of the group's
first farm are ripening (stages 1 and 2) or have borne (4 and 5) no farm is planted. Her first group takes only half of
the farms of her opening, the half nearest to her granary; the other half is her second group (ai/run.py, orchard and
room_in_first; the plan of the apple runs on the green map of 29. and 30.11.2026, data/research/stufe1_messung_20261129).

This file names the spot a place search starts from and says whether a place the game offers is allowed. The search
itself and the building are the hands' (ai/hands/hands.py). What to build is the business of growth.py and economy.py.

In the catalog (ai/catalog/tactics.json) these are eco.short_paths and odd.keep_paths_open.
"""

import importlib.util
import os
import sys
from collections import Counter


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
DOOR_ROOM = 1  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide; tiles around the tile in front of a door that stay free
HUTS_PER_TREE = 3  # source: Daniel 06.10.2026 (docs/research/Spielwissen.md, "Drei Holzfaeller je Baum"): a grown tree holds nine units of wood, a woodcutter takes three a trip
AT_A_TREE = 6  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide; tiles around a tree in which huts and trees count as standing at it
HUT_DOOR = (
    1,
    3,
)  # source: measured 30.12.2026 in 57 recorded lists of buildings (DD-Berichte/SAI/belege/2026-12-30_wirtschaft/tuer_der_huetten.txt):
# 1840 of 1999 huts open below the middle of their three tiles
CROWD = 4  # source: reckoned 26.12.2026 for ten and twenty huts on places 2 and 3 of Green Haven (belege/
# 2026-12-25_eroeffnung/huetten_verteilt.txt): a hut she has already ordered for a tree counts like so many tiles of way.
# By tick 12000 it makes no difference (0, 4, 8, 12, 20 tiles and one hut a tree lie within 5 in a hundred); by tick
# 4000 her huts bring a quarter less with 20 tiles than with 0 or 4, because they stand farther from her stockpile
PART_OFF = 3  # source: seen in every list of buildings of 25.12.2026 - the parts of a stockpile block with its corner at
# (138,270) have theirs at (138,270), (141,270), (138,273) and (141,273)
YOUNG, RIPE = (
    0,
    3,
)  # source: shc-lexicon tactics_rules.json seasoning - an apple tree runs through the stages 0 to 5 in a circle (500,
# 300, 200, 1000, 40 and 40 tree updates); apples are picked in stage 3 only
FARMLAND = 25  # source: measured 24.12.2026 (team probe 5, place 2 at tick 3000): her nine farms stood 4 to 20 tiles from her granary; tiles around a granary that are kept for farms
KILLING_PIT = _FACTS.KILLING_PIT  # 67, source: docs/FAIRNESS.md F12 / OpenSHC BT_KILLING_PIT: enemy pits are hidden until triggered
PITCH_DITCH = (
    _FACTS.PITCH_DITCH
)  # 68, source: docs/FAIRNESS.md F12 / OpenSHC BT_PITCHDITCH: enemy pitch is hidden until triggered


def distance(a, b):
    """Chessboard distance, as ai/hands/hands.py counts it."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def doors(table, without=(), me=None, allies=()):
    """The tile in front of the door of every building, from the bridge's table of every building (ai/record/tables.py:
    English column names, rows of numbers) - but of the types in `without`. When `me` is given, hidden enemy traps
    (KILLING_PIT, FAIRNESS.md F12) are excluded. A building without a door names none (0,0).
    None for a table that names no doors at all (a bridge older than these columns): then nothing is known about doors."""
    columns = table["columns"]
    if "entry_x" not in columns or "entry_y" not in columns:
        return None
    at = [columns.index(name) for name in ("entry_x", "entry_y")]
    kind = columns.index("type")
    owner = columns.index("owner") if me is not None and "owner" in columns else None
    friendly = {me, *allies} if me is not None else None
    found = {
        tuple(row[i] for i in at)
        for row in table["rows"]
        if row[kind] not in without
        and not (owner is not None and row[kind] == KILLING_PIT and row[owner] not in friendly)
    }
    return found - {(0, 0)}


def doors_of(table, place):
    """{number of a building of this place: the tile before its door}, from the same table; empty when it names no doors."""
    columns = table["columns"]
    if "entry_x" not in columns or "entry_y" not in columns:
        return {}
    number, owner, x, y = (columns.index(n) for n in ("number", "owner", "entry_x", "entry_y"))
    return {
        row[number]: (row[x], row[y])
        for row in table["rows"]
        if row[owner] == place and (row[x], row[y]) != (0, 0)
    }


def fetched_at(table, place, pile_type, ware):
    """The tiles a place's people fetch this ware at: in front of the parts of its stockpile it lies in, or of all the
    parts while it lies in none. From the same table."""
    columns = table["columns"]
    names = ("owner", "type", "good", "stock", "entry_x", "entry_y")
    if any(name not in columns for name in names):
        return []
    at = [columns.index(name) for name in names]
    rows = [[row[i] for i in at] for row in table["rows"]]
    parts = [row for row in rows if row[0] == place and row[1] == pile_type]
    lying = [row for row in parts if row[2] == ware and row[3] > 0]
    return [(row[4], row[5]) for row in lying or parts]


def numbered(table, place, building_type):
    """{corner tile: the building's slot in the game's list} of a place's buildings of one type, from the same table."""
    columns = table["columns"]
    at = [columns.index(name) for name in ("number", "owner", "type", "x", "y")]
    rows = [[row[i] for i in at] for row in table["rows"]]
    return {(x, y): n for n, owner, kind, x, y in rows if owner == place and kind == building_type}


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


def tiles_of(table, place):
    """The corner tile of every building a place owns, from the same table."""
    columns = table["columns"]
    owner, x, y = (columns.index(name) for name in ("owner", "x", "y"))
    return [(row[x], row[y]) for row in table["rows"] if row[owner] == place]


def corners(table, place):
    """{building type: the corner tiles of this place's buildings of it}, from the same table. The game sets a building
    with this corner on exactly the tile it was ordered for (820 of 829 orders of 25.12.2026; the other nine never
    came - DD-Berichte/SAI/belege/2026-12-25_eroeffnung/auftrag_gegen_liste.txt)."""
    columns = table["columns"]
    owner, kind, x, y = (columns.index(name) for name in ("owner", "type", "x", "y"))
    found = {}
    for row in table["rows"]:
        if row[owner] == place:
            found.setdefault(row[kind], set()).add((row[x], row[y]))
    return found


def clear_of_sites(place, size, sites):
    """True when a building of `size` tiles a side at `place` covers no tile of these building sites - [(corner tile,
    side)] of buildings she has ordered and the game has not set yet: until then it still offers her their ground."""
    x, y = place
    return all(
        x >= left + side or left >= x + size or y >= top + side or top >= y + size
        for (left, top), side in sites
    )


def marked(table, place, building_type):
    """[(number, uid)] of a place's buildings of one type, from the same table: the building's slot in the game's
    list and the game's running mark of it - a command about one building names both. 0 for a table without marks."""
    columns = table["columns"]
    at = [columns.index(name) for name in ("number", "owner", "type")]
    mark = columns.index("uid") if "uid" in columns else None
    return [
        (row[at[0]], 0 if mark is None else row[mark])
        for row in table["rows"]
        if row[at[1]] == place and row[at[2]] == building_type
    ]


def standing(table, place):
    """{corner tile: (building type, whether it burns)} of all buildings of a place, from the same table."""
    columns = table["columns"]
    owner, kind, x, y = (columns.index(name) for name in ("owner", "type", "x", "y"))
    fire = columns.index("fire") if "fire" in columns else None
    return {
        (row[x], row[y]): (row[kind], fire is not None and row[fire] > 0)
        for row in table["rows"]
        if row[owner] == place
    }


def burning(table, place):
    """How many buildings of a place burn, from the same table; 0 for a table without that column."""
    columns = table["columns"]
    if "fire" not in columns:
        return 0
    owner, fire = columns.index("owner"), columns.index("fire")
    return sum(1 for row in table["rows"] if row[owner] == place and row[fire] > 0)


def parts(table, place, pile_type):
    """The parts of a place's stockpile, from the same table: [(ware, pieces, limit, corner tile)]. A stockpile block
    has four parts, and each holds one kind of ware (shc-lexicon buildings/stockpile.json, read from the game's
    code: 48 pieces of wood, stone or iron, 16 of hops, ale or pitch, 32 of wheat or flour). The table lists every
    part as a building of its own. None for a table without those columns."""
    columns = table["columns"]
    names = ("owner", "type", "good", "stock", "stock_limit", "x", "y")
    if any(name not in columns for name in names):
        return None
    at = [columns.index(name) for name in names]
    rows = [[row[i] for i in at] for row in table["rows"]]
    return [
        (good, stock, limit, (x, y))
        for owner, kind, good, stock, limit, x, y in rows
        if owner == place and kind == pile_type
    ]


def blocks(parts):
    """The corners of the whole stockpile blocks among the corners of a stockpile's parts."""
    have = set(parts)
    return [
        (x, y)
        for x, y in parts
        if {(x + PART_OFF, y), (x, y + PART_OFF), (x + PART_OFF, y + PART_OFF)} <= have
    ]


def heaps(table, place, pile_type):
    """The stone piles of a place's quarries, from the same table: [(corner tile, pieces that lie on it)]. A pile reads
    no stock while nobody has laid a stone on it yet."""
    columns = table["columns"]
    names = ("owner", "type", "x", "y", "stock")
    if any(name not in columns for name in names):
        return [(tile, 0) for tile in owned(table, place, pile_type)]
    at = [columns.index(name) for name in names]
    rows = [[row[i] for i in at] for row in table["rows"]]
    return [
        ((x, y), stock) for owner, kind, x, y, stock in rows if owner == place and kind == pile_type
    ]


def untethered(piles, tethers, load, most):
    """The stone piles that want an ox tether, the ones with fewest first: [corner tile]. The first tether goes to
    every pile, a further one - up to `most` - only where a whole load of stones waits for an ox, and one beyond that
    where two loads do. A tether counts for the pile nearest to it; its man goes by the way and by what lies there
    (shc-lexicon worker_states/helper_4_quarry_ox_iron.md, findQuarryPileThatIsCloseAndHasMostStone), so where her
    quarries stand close together he may serve the neighbour: in the first probe match of her new opening
    (26.12.2026, place 2) 40 stones were left on a pile with two tethers at 6 and 8 tiles."""
    served = {tile: 0 for tile, _stock in piles}
    for tether in tethers if served else ():
        served[min(served, key=lambda tile: (distance(tile, tether), tile))] += 1
    wanting = [
        (served[tile], tile)
        for tile, stock in piles
        if served[tile] == 0
        or (served[tile] < most and stock >= load)
        or (served[tile] == most and stock >= 2 * load)
    ]
    return [tile for _number, tile in sorted(wanting)]


def room_for(parts, ware, pieces):
    """Whether so many pieces of a ware find room in a stockpile: a part that is empty, or one that holds this ware
    and has that much room left. True while nothing is known about the parts (`parts` None)."""
    if parts is None:
        return True
    return any(
        stock == 0 or (good == ware and stock + pieces <= limit) for good, stock, limit, _ in parts
    )


def room(parts, ware, holds):
    """How many pieces of a ware her stockpile still takes: what is missing in the parts that hold it, and `holds` for
    every empty part (the table names no limit for those). None while nothing is known about the parts."""
    if parts is None:
        return None
    return sum(
        holds if stock == 0 else max(0, limit - stock)
        for good, stock, limit, _ in parts
        if stock == 0 or good == ware
    )


def free_parts(parts):
    """How many parts of a stockpile are empty; None while nothing is known about them."""
    return None if parts is None else sum(1 for _, stock, _, _ in parts if stock == 0)


def by_age(table, place, building_type):
    """The corner tiles of a place's buildings of one type, the oldest first - by the game's running mark of its
    buildings where the table has it, else by the building's slot in the game's list."""
    columns = table["columns"]
    age = columns.index("uid" if "uid" in columns else "number")
    at = [columns.index(name) for name in ("owner", "type", "x", "y")]
    rows = sorted((row[age], [row[i] for i in at]) for row in table["rows"])
    return [(x, y) for _, (owner, kind, x, y) in rows if owner == place and kind == building_type]


def stage(farm, size, apple_trees):
    """The stage most apple trees of the farm at `farm` are in; None when no apple tree stands inside it.
    `apple_trees` maps a tile to the stage of the apple tree there."""
    inside = [
        grown
        for (x, y), grown in apple_trees.items()
        if farm[0] <= x < farm[0] + size and farm[1] <= y < farm[1] + size
    ]
    return max(sorted(set(inside)), key=inside.count) if inside else None


def orchard_open(first_stage):
    """(may an apple farm be planted now, does it begin a new group) from the stage of the trees of the first farm of
    her newest group; a stage nobody could read holds nothing up."""
    return first_stage in (None, YOUNG, RIPE), first_stage == RIPE


def footprints(table, sizes, me=None, allies=()):
    """(x, y, side) of every visible building of the bridge's table: its corner with the lowest x and y, and how many
    tiles a side it covers. `sizes` maps a building type to its side; a type it does not know counts as one tile.
    When `me` is given (or when an `"owner"` column is present), enemy hidden killing pits (`KILLING_PIT = 67`,
    FAIRNESS.md F12) are excluded so unseen traps never alter placement or door checks."""
    columns = table["columns"]
    k_idx, x_idx, y_idx = (columns.index(name) for name in ("type", "x", "y"))
    o_idx = columns.index("owner") if "owner" in columns else None
    friendly = {me, *allies} if me is not None else None
    out = []
    for row in table["rows"]:
        kind = row[k_idx]
        if kind == KILLING_PIT and o_idx is not None:
            if friendly is None or row[o_idx] not in friendly:
                continue
        out.append((row[x_idx], row[y_idx], sizes.get(kind, 1)))
    return out


def own_door(place, size):
    """The tile in front of the door a building gets when nothing is in its way: below the middle of its lower side
    (read 24.12.2026 in the lists of team probes 4 and 7: hut +1,+3; hovel and granary +2,+4; mercenary post +2,+5;
    keep +3,+7). Where that tile is taken the game gives the building a door on another side."""
    return place[0] + size // 2, place[1] + size


def door_is_free(place, size, built):
    """True when the tile in front of the new building's own door, and the tiles next to that one, lie in no building
    that stands (`built`: footprints())."""
    door_x, door_y = own_door(place, size)
    for x, y, side in built:
        if (
            x - DOOR_ROOM <= door_x < x + side + DOOR_ROOM
            and y - DOOR_ROOM <= door_y < y + side + DOOR_ROOM
        ):
            return False
    return True


def hers_to_fell(trees, home, reach=None):
    """The trees her woodcutters are sent to: those within `reach` of her keep, and all of them only when none stands
    there. What counts trees for her - where a hut goes, where her stockpile pays - asks here."""
    return [tree for tree in trees if reach is None or distance(tree, home) <= reach] or list(trees)


def _recorded_doors_map(recorded):
    """Normalize optional `recorded` (`{corner: (ex, ey)}` or bridge building table) into `{corner: (ex, ey)}`."""
    if not recorded:
        return {}
    if isinstance(recorded, dict) and "columns" in recorded and "rows" in recorded:
        columns = recorded["columns"]
        if "x" not in columns or "y" not in columns:
            return {}
        ex_name = "entry_x" if "entry_x" in columns else ("ex" if "ex" in columns else None)
        ey_name = "entry_y" if "entry_y" in columns else ("ey" if "ey" in columns else None)
        if ex_name is None or ey_name is None:
            return {}
        ix, iy = columns.index("x"), columns.index("y")
        iex, iey = columns.index(ex_name), columns.index(ey_name)
        mapped = {}
        for row in recorded["rows"]:
            door = (row[iex], row[iey])
            if door != (0, 0):
                mapped[(row[ix], row[iy])] = door
        return mapped
    if isinstance(recorded, dict):
        return {
            tuple(corner): tuple(door)
            for corner, door in recorded.items()
            if door is not None and tuple(door) != (0, 0)
        }
    return {}


def hut_doors(corners, recorded=None):
    """Where the huts with these corners open: the tile their woodcutters start from.

    Prefers recorded `ex`/`ey` (or `entry_x`/`entry_y`) whenever present and non-`(0, 0)`—either
    via the optional `recorded` mapping/building table or directly on each entry (dict with
    `ex`/`ey` or `entry_x`/`entry_y`, or 4-tuple `(x, y, ex, ey)`)—falling back to
    `(x + HUT_DOOR[0], y + HUT_DOOR[1])` when absent or `(0, 0)`."""
    by_corner = _recorded_doors_map(recorded)
    doors_out = []
    for item in corners:
        if isinstance(item, dict):
            x, y = item["x"], item["y"]
            ex = item.get("entry_x", item.get("ex"))
            ey = item.get("entry_y", item.get("ey"))
            if ex is not None and ey is not None and (ex, ey) != (0, 0):
                doors_out.append((ex, ey))
            else:
                doors_out.append(by_corner.get((x, y), (x + HUT_DOOR[0], y + HUT_DOOR[1])))
        elif len(item) >= 4:
            x, y, ex, ey = item[0], item[1], item[2], item[3]
            if ex is not None and ey is not None and (ex, ey) != (0, 0):
                doors_out.append((ex, ey))
            else:
                doors_out.append(by_corner.get((x, y), (x + HUT_DOOR[0], y + HUT_DOOR[1])))
        else:
            x, y = item[0], item[1]
            doors_out.append(by_corner.get((x, y), (x + HUT_DOOR[0], y + HUT_DOOR[1])))
    return doors_out


def for_huts(trees, home, granaries=(), reach=None):
    """The trees a woodcutter's hut may go to: those `hers_to_fell` names, excluding trees within
    `FARMLAND` tiles of any of her granaries so fertile farmland stays reserved for farms."""
    trees = [tree for tree in trees if all(distance(tree, store) > FARMLAND for store in granaries)]
    return hers_to_fell(trees, home, reach)


def grove(trees, home, granaries=(), huts=(), reach=None, ordered=None, full=(), depot=None):
    """The tree to build a woodcutter's hut at: the one nearest to `depot`, where the wood is carried to - her keep
    without it -, that still has room for a hut - fewer than HUTS_PER_TREE huts of hers for every tree that stands at
    it. Every hut she has ordered for a tree makes it count as CROWD tiles farther: her huts spread over the trees near
    her stockpile (Daniel 25.12.2026: a good ten of them, well spread, at the near wood). `trees` are the trees a woodcutter fells (hands.trees),
    `huts` where her huts stand. Trees within FARMLAND tiles of one of her granaries are left to the farms, and of the
    rest she takes hers_to_fell. `ordered` maps a hut of hers to the tree she ordered it
    for: the hut counts at that tree, wherever the game found the place for it - else a hut that came to stand
    farther away was never counted, and the tree had room for ever (the second checker's P3: up to 64 huts for one
    tree). `full` are trees no place is left at. None when no tree has room: then no hut is built."""
    ordered = ordered or {}
    if granaries:
        trees = [
            tree for tree in trees if all(distance(tree, store) > FARMLAND for store in granaries)
        ]
    else:
        trees = list(trees)
    within = hers_to_fell(trees, home, reach)
    if not within:
        return None
    # Reject full trees FIRST before any density indexing or sorting.
    full_set = set(full) if full else None
    candidates = [tree for tree in within if tree not in full_set] if full_set else within
    if not candidates:
        return None

    # Precompute ordered-tree assignment counts in O(H) instead of list.count() inside sort key.
    assigned_counts = Counter(ordered.get(hut) for hut in huts)
    origin = depot or home

    def near(tree):
        return (distance(tree, origin) + CROWD * assigned_counts.get(tree, 0), tree)

    # Spatial grid index (cell size = AT_A_TREE) for O(1) local tree/cutter density queries.
    cell = max(1, AT_A_TREE)
    tree_grid = {}
    for tx, ty in trees:
        key = (tx // cell, ty // cell)
        bucket = tree_grid.get(key)
        if bucket is None:
            tree_grid[key] = [(tx, ty)]
        else:
            bucket.append((tx, ty))

    hut_grid = {}
    for hut in huts:
        hx, hy = ordered.get(hut, hut)
        key = (hx // cell, hy // cell)
        bucket = hut_grid.get(key)
        if bucket is None:
            hut_grid[key] = [(hx, hy)]
        else:
            bucket.append((hx, hy))

    def _count_near(grid, x, y):
        cx, cy = x // cell, y // cell
        total = 0
        for nx in (cx - 1, cx, cx + 1):
            for ny in (cy - 1, cy, cy + 1):
                pts = grid.get((nx, ny))
                if not pts:
                    continue
                if nx == cx and ny == cy:
                    total += len(pts)
                else:
                    for px, py in pts:
                        if abs(px - x) <= AT_A_TREE and abs(py - y) <= AT_A_TREE:
                            total += 1
        return total

    for tree in sorted(candidates, key=near):
        tx, ty = tree
        wood = _count_near(tree_grid, tx, ty)
        cutters = _count_near(hut_grid, tx, ty)
        if cutters < HUTS_PER_TREE * wood:
            return tree
    return None


QUARTER_OFF = 16  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: how far from her keep, on
# the side away from her stockpile, the middle of her living quarter lies. A keep covers 7 tiles and its camp fire
# lies below it; her stockpile stood 4 to 10 tiles from her keep in the probe matches


def quarter(home, pile):
    """The tile her houses are looked for around: QUARTER_OFF tiles from her keep on the side away from her
    stockpile. What brings and carries nothing - hovels, inns, the market - stands there together, and the ground
    at her stockpile stays for what works from it (Daniel 04.10.2026: buildings without weight for the economy
    farther away, that saves room at the stockpile; 06.10.2026: workshops at the stockpile, "nothing else there";
    25.12.2026: hovels and inns must not stand at random around the keep, for room is scarce). Her keep itself when she does not know where her stockpile lies."""
    if pile is None:
        return home
    away = (home[0] - pile[0], home[1] - pile[1])
    far = max(abs(away[0]), abs(away[1]))
    if not far:
        return home
    return tuple(round(home[axis] + QUARTER_OFF * away[axis] / far) for axis in (0, 1))


WELL_REACH = (
    _FACTS.THREAT_RADIUS
)  # source: ai/facts.py THREAT_RADIUS - a part of her castle that lies
# farther than this from each of her wells gets a well of its own. The same 40 tiles by which a fighter "stands at a
# keep" (situation.py THREAT_RADIUS). How far a fire watch gets before a fire has gone on to the next building is
# not measured


def uncovered(buildings, wells, reach, home, skip=()):
    """Where her next well goes, or None when every building of hers has a well within `reach`: at her keep while she
    has none - the middle of her castle -, else at the building of hers that lies farthest from every well.
    `skip`: buildings she found no place for a well at - they are passed over.
    A fire watch walks to the nearest burning building of her team that he can walk to (shc-lexicon
    fire_rules.json, read from the game's code); what a well near a building gains is his way there. The distance
    here is counted over the tiles, not along his way: a quarry behind water is not covered by a well on this
    side, and she does not know it. In team probe 41 (25.12.2026) a fire that began at one quarry had six buildings
    alight 370 ticks later and 62, all her hovels among them, after 2800."""
    if not wells:
        return home

    def off(tile):
        return min(distance(tile, well) for well in wells)

    buildings = [tile for tile in buildings if tile not in skip]
    far = max(buildings, key=lambda tile: (off(tile), tile), default=None)
    if far is None or off(far) <= reach:
        return None
    return far
