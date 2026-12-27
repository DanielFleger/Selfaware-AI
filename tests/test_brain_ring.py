"""SamurAI's ring (ai/brain/ring.py): where wall, moat and gate stand, in which order they are built,
and whether anybody still gets in. Small maps drawn by hand or thrown at random; steps by the game's own
rule (ways.Ways)."""

import copy
import importlib.util
import random
from functools import cache
from itertools import chain, combinations, product
from pathlib import Path
from types import SimpleNamespace

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "ring.py"
spec = importlib.util.spec_from_file_location("samurai_ring", PATH)
ring = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ring)
ways, cell, tile_of, WIDE = ring.ways, ring.cell, ring.tile_of, ring.WIDE

# source: ai/brain/ways.py - the numbers of the game's unit types and building types
SPEARMAN, WOODCUTTER = 24, 3
HOUSE, HUT, KEEP, GATE, BRIDGE, KEEP_DOOR, TOWER = 1, 3, 41, 46, 49, 73, 74
STRONGHOLD = 42  # the largest keep
HER, MATE, FOE = 1, 2, 3
LEFT, TOP = 170, 170  # where the drawings lie: in the middle of the map
GROUND = {  # a letter of a drawing -> what lies there in the bits of the game, and how high
    ".": (0x8000, 8),  # grass
    "#": (0x80, 8),  # a rock
    "~": (0x1, 0),  # the sea
    "e": (0x10, 0),  # beyond the edge of the map
    "f": (0x200000, 4),  # a ford
    "s": (0x20000000, 8),  # a marsh
    "a": (0x8004, 8),  # land cleared for a farm
    "t": (0x3000, 8),  # a tree
    "b": (0x1000, 8),  # a shrub
    "q": (0x20000, 8),  # stone
    "i": (0x80000, 8),  # iron
    "W": (0x100, 98),  # a high wall
    "m": (0x40000000, 0),  # a moat
    "h": (0x8000, 20),  # high ground: no moat, no bridge
    "c": (0x8000, 68),  # a cliff, as high as the top of a low wall on the grass
    **{
        str(n): (0x900, 98 - 16 * n) for n in range(1, 6)
    },  # stairs, the first one right below a high wall
}


TAKES = {  # what lies on a tile in the game's own bits -> what she may build: w a wall, m a moat, h a house
    # source: validateWallBuildPath 0x005029D0, setTerrain 0x00512940, 0x004F9A60
    **dict.fromkeys([0x1, 0x100000, 0x200000], ""),  # sea, river, ford
    **dict.fromkeys([0x2, 0x4, 0x80, 0x400], ""),  # stockpile, land for a farm, rock, building
    **dict.fromkeys([0x10000000, 0x20000000, 0x40000000], ""),  # keep, marsh, moat
    0x900: "",  # stairs: the game takes a wall over them and lays none (placeWalls 0x00502F30)
    **dict.fromkeys([0x1000000, 0x4000000], "w"),  # wheat, apples
    **dict.fromkeys([0x20000, 0x80000, 0x1000], "wh"),  # stone, iron, a shrub
    0x8000: "wmh",  # grass
}


def spot(x, y):
    return LEFT + x, TOP + y


def lay(m, places):
    """Put (bits, height) on tiles, and work out the steps around them by the game's rule."""
    for tile, (bits, height) in places.items():
        m.logic[cell(tile)], m.height[cell(tile)] = bits, height
    for c in {cell(tile) + off for tile in places for off in ring.AROUND}:
        m._relink(c)


def board(drawing):
    """The map with a drawing on it, around which it ends; a letter not in GROUND is a mark on grass. Returns it and
    {mark: its tile}."""
    m, places, marks = ways.Ways(), {}, {}
    for y, line in enumerate(drawing):
        for x, letter in enumerate(line):
            places[spot(x, y)] = GROUND.get(letter, GROUND["."])
            if letter not in GROUND:
                marks[letter] = spot(x, y)
    lay(m, places)
    return m, marks


def houses(m, *rows):
    """Buildings on the map, each (number, owner, type, place in the drawing), and the bridge's list of them."""
    names = ["number", "owner", "type", "x", "y", "entry_x", "entry_y"]
    lines = [
        [number, owner, kind, *spot(x, y), *spot(x - 1, y - 1)]
        for number, owner, kind, (x, y) in rows
    ]
    table = {"columns": names, "rows": lines}
    m.build(table)
    return table


def land(side=61, letter=".", **areas):
    """A square drawing full of one letter, with rectangles of other letters on it, the later over the earlier ones:
    q=(x0, y0, x1, y1), or a single place: D=(30, 30)."""
    drawing = [[letter] * side for _ in range(side)]
    for name, (x0, y0, *more) in areas.items():
        x1, y1 = more or (x0, y0)
        for y in range(y0, y1 + 1):
            drawing[y][x0 : x1 + 1] = [name[0] if len(name) > 1 else name] * (x1 + 1 - x0)
    return ["".join(line) for line in drawing]


def meadow(**areas):
    """61 tiles of grass each way with her door in the middle."""
    return land(D=(30, 30), **areas)


def turned(drawing, out):
    """The drawing turned so that its north lies where `out` points: 0 north, 2 east, 4 south, 6 west."""
    for _ in range(out // 2):
        drawing = ["".join(line) for line in zip(*drawing[::-1], strict=True)]
    return drawing


def tongue(width, edge="~", out=0, **areas):
    """Land around her door, 25 tiles each way, and a tongue so wide that leads out of it to the edge of the drawing;
    `edge` lies around it. Rectangles over it as in `land`, before it is turned."""
    left = 30 - width // 2
    grass = {".1": (18, 18, 42, 42), ".2": (left, 0, left + width - 1, 17)}
    return turned(land(61, edge, **{**grass, **areas, "D": (30, 30)}), out)


def plan(drawing, far=20, foe=(30, 58), house=((28, 25, 4),), before=(), same=False, **more):
    """The ring on a drawing with her door at D: one house is planned right north of it, the enemy's keep stands where
    `foe` says, and the game lets her build `far` tiles from her door. `same`: a tile of the line costs the same
    everywhere. Returns the map and the ring."""
    m, marks = board(drawing)
    houses(m, *before)
    rects = [(*spot(x, y), side) for x, y, side in house]
    with pytest.MonkeyPatch.context() as rules:
        rules.setattr(ring, "REACH", {ring.SIZE: far})
        for price in ("DRY", "BARE") if same else ():
            rules.setattr(ring, price, 0)
        hers = HER, more.pop("team", {HER})
        others = [spot(*foe)] if foe else [], more.pop("trees", ())
        return m, ring.plan(m, marks["D"], rects, *hers, *others, **more)


@cache
def usual():
    """Her ring on an open meadow with the enemy in the south."""
    return plan(meadow())


def standing(found):
    """The map on which all of a ring stands, to be changed at will."""
    return ring.laid(found.built)


def places(cells):
    """Cells as places in the drawing."""
    return {(x - LEFT, y - TOP) for x, y in map(tile_of, cells)}


def tiles(part):
    """The cells one order of walls lays."""
    return [cell(tile) for tile in ring.course(part.start, part.end)]


def new(found, m, kind="wall"):
    """The places of the tiles of wall that are to be built."""
    return places(c for part in found.parts(m) if part.kind == kind for c in tiles(part))


def reached(m, start):
    """The cells one gets to on foot from a tile."""
    return ring.flood(ring.walk(m), [cell(start)]).keys()


def moated(m, found):
    """The map with all of her moat dug."""
    return ring.laid(m, moat=[c for c in found.strip if ring.digs(m, c)])


def dug(found):
    """The map on which all of a ring stands and all of its moat is dug."""
    return moated(
        ring.laid(found.built, {c: which for c, (which, _) in found.second.items()}), found
    )


def merlons(found):
    """The cells of its walls on which the plan wants one."""
    return {c for c, (which, _) in {**found.second, **found.line}.items() if which == ring.CRENEL}


def without_merlons(found):
    """The same map with plain walls instead of crenels."""
    m, rows = dug(found), {}
    for c in merlons(found):
        bits, tall = (0x100, 90) if c in found.second else (0x10100, 60)
        rows[tile_of(c)] = bits, m.height[c] - (68 if m.logic[c] & 0x10000 else 98) + tall
    lay(m, rows)
    return m


def ordered(m, found, due=None):
    """The map after one look of hers, a tick later: all that her plan asks for, or `due`, laid as the game does it. A crenel it
    refuses where neither a wall nor a gatehouse stands straight beside - the stockpile bears the same bit and is none -,
    and no plan may ask for that. The merlon comes at once where x + y is odd, else in the next tick, when nobody reckons
    the steps around it anew, and to one that is the middle of three in a row by then it never comes. source:
    validateWallBuildPath 0x005029D0 with 0x004F8640, placeWalls 0x00502F30 with 0x004F8900, updateGfxLayer 0x00509180
    with 0x004F86D0"""

    def beside(c, bit, along=(1, WIDE)):
        there = [m.logic[c + off] for a in along for off in (-a, a)]
        return [lies for lies in there if lies & bit and not lies & 0x2]

    m = ring.laid(m)
    for part in due or found.parts(m):
        if part.kind == "gate":  # laid with its bridge, which is the next part
            m = ring.laid(m, gate=found.gate)
        elif part.kind == "moat":
            m = ring.laid(m, moat=found.gate.beside())
        elif part.mapper != 26:
            m = (
                ring.laid(m, dict.fromkeys(tiles(part), part.mapper))
                if part.kind != "bridge"
                else m
            )
        else:
            walls = beside(cell(part.start), 0x100)
            assert walls, "the game refuses this crenel"
            (x, y), low = part.start, all(lies & 0x10000 for lies in walls)
            bits = 0x8300 | 0x10000 * low | 0x400000 * ((x + y) % 2)
            lay(m, {part.start: (bits, m.height[cell(part.start)] + (68 if low else 98))})
    crenels = [c for c in ring.square((LEFT, TOP), 61) if m.logic[c] & 0x200]
    shut_in = {
        c for c in crenels if sorted(len(beside(c, 0x200, (a,))) for a in (1, WIDE)) == [0, 2]
    }
    for c in {*crenels} - shut_in:
        m.logic[c] |= 0x400000
    return m


def finished(m, found, kinds=("wall", "gate", "bridge", "moat", "second")):
    """The map when all of these parts stand, laid look by look."""
    for _ in range(20):
        due = [part for part in found.parts(m) if part.kind in kinds]
        if not due:
            return m
        m = ordered(m, found, due)
    raise AssertionError("it never ends")


def open_gate(m, gate):
    """The map with this gate open: people walk through its middle."""
    return led(m, [gate.at(row, 0) for row in range(-1, gate.depth + 1)])


def led(m, lane):
    """The map on which people walk along these cells, as through a door or a gate that stands there."""
    m = ring.laid(m)
    for a, b in zip(lane, lane[1:], strict=False):
        d = ways.OFF.index(b - a)
        m.passage[a] = m.passage.get(a, 0) | 1 << d
        m.passage[b] = m.passage.get(b, 0) | 1 << (d + 4) % 8
    for c in lane:
        m._relink(c)
    return m


def coast(seed, lumps="##~~qqbb####~~", most=5, thick=1.0):
    """Her door on wild land, 31 tiles each way: rock, shrubs, stone and water in lumps, or what else is wanted, each
    at most so many tiles wide; `thick`: how much of a lump is there. The enemy's corner in the south-east is free."""
    rng = random.Random(seed)
    drawing = [["."] * 31 for _ in range(31)]
    for letter in lumps:
        x, y = rng.randrange(31), rng.randrange(31)
        right, bottom = x + rng.randint(1, most), y + rng.randint(1, most)
        for b in range(y, min(31, bottom)):
            for a in range(x, min(31, right)):
                if thick == 1 or rng.random() < thick:
                    drawing[b][a] = letter
    for y in range(12, 19):
        drawing[y][12:19] = "......."
    drawing[15][15] = "D"
    for y in range(28, 31):
        drawing[y][28:31] = "..."
    return ["".join(line) for line in drawing]


# ---- sets of tiles


def test_which_tiles_lie_around_one():
    c, away = cell((200, 200)), list(product(range(-3, 4), repeat=2))
    square = {cell((200 + x, 200 + y)) for x, y in away}
    assert ring.square((197, 197), 7) == ring.square((200, 200), 1, 3) == square
    assert ring.around([c], 3) == square
    assert ring.grown([c], 3) == {cell((200 + x, 200 + y)) for x, y in away if abs(x) + abs(y) < 4}


def test_a_square_of_tiles_ends_where_the_map_ends():
    assert set(map(tile_of, ring.square((198, 0), 2))) == {(199, 0), (198, 1), (199, 1)}


def test_who_stands_where_it_is_shut_gets_nowhere():
    assert ring.flood(lambda c: [c + 1], [1, 5], {1, 7}) == {5: 0, 6: 1}


# ---- where the game takes what


@pytest.mark.parametrize(("bit", "takes"), TAKES.items(), ids=map(hex, TAKES))
def test_on_what_ground_the_game_takes_a_wall_a_moat_and_a_house(bit, takes):
    m, marks = board(meadow())
    gate = ring.Gate(spot(30, 10), 0, False)
    lay(m, {tile_of(gate.at(2, 0)): (bit, 8), spot(20, 20): (bit, 8)})
    net, place = ring.Net(m, marks["D"], HER, {HER}), cell(spot(20, 20))
    assert (net.what[place] == ring.FREE) == ("w" in takes)
    assert ring.digs(m, place) == ("m" in takes)
    assert ring.fits(net, gate, set()) == ("h" in takes)


@pytest.mark.parametrize(("height", "digs"), [(12, True), (13, False)])
def test_how_high_the_ground_of_a_moat_may_be(height, digs):
    m, _ = board(meadow())
    lay(m, {spot(20, 20): (0x8000, height)})
    assert ring.digs(m, cell(spot(20, 20))) == digs


def gate_fits(places, bridge=True, keep=()):
    """Whether a gate fits into the middle of the northern meadow, `places` being {(row, column): (bits, height)} on it
    and around it, as Gate.at counts them."""
    m, marks = board(meadow())
    gate = ring.Gate(spot(30, 10), 0, bridge)
    lay(m, {tile_of(gate.at(*place)): ground for place, ground in places.items()})
    net = ring.Net(m, marks["D"], HER, {HER})
    return ring.fits(net, gate, {gate.at(*place) for place in keep})


@pytest.mark.parametrize(("height", "fits"), [(20, True), (21, False)])
def test_how_uneven_the_ground_of_a_gate_may_be(height, fits):
    """One tile of its site lies that high, all the others eight."""
    assert gate_fits({(2, 1): (0x8000, height)}, bridge=False) == fits


@pytest.mark.parametrize(("height", "fits"), [(12, True), (13, False)])
def test_how_high_the_ground_under_a_bridge_may_be(height, fits):
    """source: 0x004F9A60"""
    assert gate_fits({(2, 1): (0x8000, height)}) == fits


SIDES = [(-1, 0), (10, 0), (7, -3), (7, 3)]  # before gate and bridge, behind them and on both sides


@pytest.mark.parametrize(("row", "column"), SIDES)
def test_around_a_gate_there_is_one_free_tile(row, column):
    """No rock lies there, and nothing she wants to keep away from it; a tile farther both may."""
    far = row + (row == 10) - (row == -1), column + (column == 3) - (column == -3)
    for place, fits in (((row, column), False), (far, True)):
        assert gate_fits({place: GROUND["#"]}) == gate_fits({}, keep=[place]) == fits


def test_beside_a_bridge_a_moat_can_be_dug_and_beside_the_gate_it_need_not():
    """Stone lies there."""
    assert not gate_fits({(2, 3): GROUND["q"]}) and gate_fits({(7, 3): GROUND["q"]})


def test_no_gate_reaches_over_the_edge_of_the_map():
    m = ways.Ways()
    lay(m, {(x, y): GROUND["."] for x in range(170, 231) for y in range(25) if ways.on_map((x, y))})
    net = ring.Net(m, (200, 20), HER, {HER})
    gates = [ring.Gate((200, y), 0, False) for y in (0, 3)]
    assert [ring._takes(net, gate) for gate in gates] == [False, True]


# ---- the line


def wild(seed, cliffs=False):
    """A piece of wild land, seven tiles each way, her door in the middle: rocks, trees, and cliffs if wanted."""
    rng = random.Random(seed)
    letters, weights = (".#tc", (45, 25, 5, 25)) if cliffs else (".#t", (50, 40, 10))
    drawing = [rng.choices(letters, weights, k=7) for _ in range(7)]
    drawing[3][3] = "D"
    return ["".join(line) for line in drawing]


def found_in(drawing, monkeypatch):
    """(The line on a piece of wild land on which she can build two tiles far, the cells that may carry a wall, a
    function that tells where one gets from her door when some of them do, one that tells whether that shuts the land).
    A tile costs the same everywhere here."""
    monkeypatch.setattr(ring, "REACH", {ring.SIZE: 2})
    monkeypatch.setattr(ring, "DRY", 0)
    monkeypatch.setattr(ring, "BARE", 0)
    m, marks = board(drawing)
    door = marks["D"]
    net = ring.Net(m, door, HER, {HER})
    now, _ = board([line.replace("t", ".") for line in drawing])

    def held(cells):
        """The trees among the cells stand, all others are felled."""
        before = {tile_of(c): (now.logic[c], now.height[c]) for c in cells}
        line = {}
        for c in cells:
            tall = ring.TALL[ring.HIGH_WALL if c in net.high else ring.WALL]
            tree = m.logic[c] & ways.TREE
            line[tile_of(c)] = GROUND["t"] if tree else (ways.WALL, now.height[c] + tall)
        lay(now, line)
        there = reached(now, door)
        lay(now, before)
        return there

    def shuts(cells):
        return all(ways.apart(tile_of(c), door) <= 2 for c in held(cells))

    may = [c for c in net.steps if net.what[c] in (ring.FREE, ring.WOODS)]
    may = [c for c in may if c not in net.outside and c != cell(door)]
    return ring.line(net, [cell(door)], net.outside), may, held, shuts


# Pieces of land whose line takes three to five tiles, chosen so that all smaller sets of tiles are soon tried. In the
# last two one of the ways side by side has to be laid anew before there is room for another.
WILD = 2, 6, 11, 13, 15, 18, 22, 26, 33, 41, 1092, 2096


@pytest.mark.parametrize("seed", WILD)
def test_the_line_takes_the_fewest_tiles_that_shut_the_land(monkeypatch, seed):
    found, may, _, shuts = found_in(wild(seed), monkeypatch)
    fewer = chain.from_iterable(combinations(may, n) for n in range(len(found)))
    assert shuts(found) and not any(map(shuts, fewer))


@pytest.mark.parametrize("seed", range(20))
def test_the_line_shuts_land_with_cliffs_in_it(monkeypatch, seed):
    """Where one could step from a cliff onto a low wall stands a high one, by the net's word (Net.high)."""
    found, _, _, shuts = found_in(wild(seed, cliffs=True), monkeypatch)
    assert shuts(found)


@pytest.mark.parametrize("seed", WILD)
def test_of_lines_equally_long_it_takes_the_one_nearest_to_her(monkeypatch, seed):
    found, may, held, shuts = found_in(wild(seed), monkeypatch)
    others = [held(cells) for cells in combinations(may, len(found)) if shuts(cells)]
    assert others and all(held(found) <= other for other in others)


def test_a_line_in_a_window_shuts_only_the_ways_that_lead_through_it():
    """Two straits a tile wide lead out of her land, and one of them lies in the window."""
    m, _ = board(land(61, "~", **{".1": (25, 25, 35, 35), ".2": (30, 10, 30, 50)}))
    net, door, out = net_on(m), [cell(spot(30, 30))], [cell(spot(30, y)) for y in (10, 50)]
    window = {cell(spot(x, y)) for x, y in product(range(61), range(36))}
    assert places(ring.line(net, door, out)) == {(30, 24), (30, 36)}
    assert places(ring.line(net, door, out, window)) == {(30, 24)}


@pytest.mark.parametrize("edge", ["~", "#", "m", "e", "W"])
def test_water_rock_and_the_edge_of_the_map_and_her_own_walls_cost_nothing(edge):
    m, found = plan(tongue(5, edge), 26, foe=(30, 0), gate=None)
    assert len(new(found, m)) == 5 and not found.leaks(found.built)


def test_a_slanted_line_of_walls_is_tight():
    """Across a tongue of land that leads slanted out of her land, seven tiles wide."""
    slant = {f".{n}": (max(0, n - 3), n, n + 3, n) for n in range(25)}
    drawing = land(61, "~", **slant, x=(18, 18, 42, 42), D=(30, 30))
    m, found = plan(drawing, 26, foe=(0, 0), gate=None)
    line = sorted(new(found, m))
    steps = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(line, line[1:], strict=False)]
    assert steps == [(1, -1)] * 3 and not found.leaks(found.built)


# ---- what the land is to the line


def net_on(m, *trees):
    return ring.Net(m, spot(30, 30), HER, {HER}, trees)


@pytest.mark.parametrize(
    ("letters", "what"),
    [("eW", "CORNER"), ("#~", "CLOSED"), (".bqi", "FREE"), ("t", "WOODS"), ("fsa", "OPEN")],
)
def test_what_a_tile_is_to_the_line(letters, what):
    """Nobody squeezes slanted past the edge of the map or a wall, but past a rock; no wall may stand in a ford."""
    for letter in letters:
        net = net_on(board(meadow(**{letter: (20, 20, 21, 21)}))[0])
        assert net.what[cell(spot(20, 20))] == getattr(ring, what), letter


@pytest.mark.parametrize(
    ("bits", "height"),
    [(0x900, 82), (0x900, 18), (0x102, 8)],
    ids=["stairs", "low ones", "a stockpile"],
)
def test_what_carries_the_bit_of_a_wall_and_is_none_shuts_nothing(monkeypatch, bits, height):
    monkeypatch.setitem(GROUND, "L", (bits, height))
    net = net_on(board(meadow(L=(20, 20, 21, 21)))[0])
    assert net.what[cell(spot(20, 20))] == ring.OPEN


@pytest.mark.parametrize(
    ("kind", "hers", "his"),
    [
        (GATE, "CORNER", "OPEN"),
        (TOWER, "CORNER", "OPEN"),
        (KEEP, "CORNER", "OPEN"),
        (BRIDGE, "CLOSED", "OPEN"),
        (HOUSE, "OPEN", "OPEN"),
    ],
)
def test_what_a_building_is_to_the_line(kind, hers, his):
    """What an opponent owns she can neither use nor build over; a house may fall and leave a gap."""
    for owner, what in ((HER, hers), (FOE, his)):
        m, _ = board(meadow())
        houses(m, (1, owner, kind, (20, 20)))
        assert net_on(m).what[cell(spot(21, 21))] == getattr(ring, what), owner


@pytest.mark.parametrize(("owner", "what"), [(HER, "CORNER"), (FOE, "OPEN")])
def test_a_wall_near_a_house_is_his_whose_house_it_is(owner, what):
    m, _ = board(meadow(W=(20, 20, 24, 20)))
    houses(m, (1, owner, HOUSE, (20, 23)))
    assert net_on(m).what[cell(spot(24, 20))] == getattr(ring, what)


@pytest.mark.parametrize(
    ("above", "what", "high"),
    [
        (43, "FREE", False),
        (44, "FREE", True),
        (73, "FREE", True),
        (74, "OPEN", True),
        (76, "OPEN", True),
        (77, "FREE", False),
    ],
)
def test_which_wall_can_stand_at_the_foot_of_a_cliff(above, what, high):
    """One steps from a tile onto another up to 16 higher or lower. A low wall stands 60 above its ground, a high one
    90: where one gets from the cliff onto either, no wall helps."""
    m, _ = board(meadow())
    lay(m, dict.fromkeys((spot(20, 20), spot(21, 20)), (0x8000, 8 + above)))
    net = net_on(m)
    for x, y in [(19, 19), (20, 19), (22, 19), (19, 20), (22, 20), (19, 21), (21, 21), (22, 21)]:
        c = cell(spot(x, y))
        assert net.what[c] == getattr(ring, what) and (c in net.high) == high, (x, y)


@pytest.mark.parametrize(
    ("above", "cliff", "level"),
    [
        (13, False, False),
        (14, False, True),
        (46, False, True),
        (47, False, False),
        (0, True, True),
        (-17, True, False),
    ],
)
def test_where_a_second_wall_is_no_help_because_both_tops_lie_level(above, cliff, level):
    """The first one stands so far above the stony ground behind it, and is a high one itself at the foot of a cliff.
    One gets along from a top to another up to 16 higher or lower."""
    m, _ = board(meadow())
    lay(m, dict.fromkeys((spot(21, 20), spot(22, 20)), (0x20000, 60)))
    lay(m, {spot(20, 20): (0x8000, 60 + above)})
    if cliff:
        lay(m, dict.fromkeys((spot(18, 20), spot(19, 20)), (0x8000, 60 + above + 60)))
    net = net_on(m)
    assert (cell(spot(20, 20)) in net.bare) == level


@pytest.mark.parametrize("letter", "#W")
def test_only_a_cliff_people_can_stand_on_needs_a_higher_wall(letter):
    """Not a rock, nor a low wall that stands there already."""
    m, _ = board(meadow())
    lay(m, dict.fromkeys((spot(20, 20), spot(21, 20)), (GROUND[letter][0], 68)))
    net = net_on(m)
    assert not net.high and net.what[cell(spot(20, 21))] == ring.FREE


def test_a_step_that_leads_one_way_only_has_to_be_shut_too():
    """Some maps of the game have such steps, and tiles between which it has none."""
    m, _ = board(meadow())
    here, east = cell(spot(20, 20)), cell(spot(21, 20))
    for first, bit in ((here, 2), (east, 6)):
        net = net_on(m)
        assert east in net.steps[here] and here in net.steps[east]
        m.link[first] &= ~(1 << bit)
    net = net_on(m)
    assert east not in net.steps[here] and here not in net.steps[east]


@pytest.mark.parametrize(("above", "open_"), [(16, True), (17, False), (-16, True), (-17, False)])
def test_where_a_house_falls_one_gets_no_farther_up_or_down_than_elsewhere(above, open_):
    m, _ = board(meadow())
    lay(m, {spot(x, y): (0x8000, 30 + above) for x in (18, 19) for y in range(18, 26)})
    lay(m, {spot(x, y): (0x8000, 30) for x in range(20, 25) for y in range(18, 26)})
    houses(m, (1, HER, HOUSE, (20, 20)))
    net, west, house = net_on(m), cell(spot(19, 21)), cell(spot(20, 21))
    assert (house in net.steps[west]) == (west in net.steps[house]) == open_


@pytest.mark.parametrize(
    ("side", "open_"), [("W", False), (".", False), ("#", True), ("f", True), ("c", True)]
)
def test_a_slanted_step_past_a_wall_is_shut_with_the_tile_on_its_other_side(side, open_):
    """If a wall can stand there and one gets onto that tile at all; or else it needs one of its own."""
    net = net_on(board(meadow(W=(20, 20), **{side + "1": (21, 21)}))[0])
    a, b = cell(spot(20, 21)), cell(spot(21, 20))
    assert (b in net.steps[a]) == (a in net.steps[b]) == open_


@pytest.mark.parametrize("low", [(20, 21), (21, 20)])
def test_a_slanted_step_past_a_wall_needs_one_of_its_own_beside_a_slope(low):
    """One gets onto the tile on its other side from one end only: so no line has to lead over that tile."""
    m, _ = board(meadow(W=(20, 20)))
    lay(m, {spot(21, 21): (0x8000, 20), spot(*low): (0x8000, 0)})
    net, a, b = net_on(m), cell(spot(20, 21)), cell(spot(21, 20))
    assert b in net.steps[a] and a in net.steps[b]


def test_what_is_put_on_the_land_can_be_taken_off_again():
    net = net_on(board(meadow())[0])
    before, c = dict(net.steps), cell(spot(20, 20))
    was = net.put({c: ring.CLOSED, c + 1: ring.CORNER})
    assert not {c, c + 1} & net.steps.keys() and not any(c in steps for steps in net.steps.values())
    net.put(was)
    assert net.steps == before


def test_which_tiles_around_one_lie_level_with_it():
    """Up to 16 higher or lower, and no rock."""
    m, _ = board(meadow(**{"#": (20, 19)}))
    heights = {(19, 19): 46, (21, 19): 47, (19, 20): 14, (19, 21): 13, (20, 20): 30, (21, 21): 30}
    lay(m, {spot(*place): (0x8000, height) for place, height in heights.items()})
    assert places(net_on(m).level(cell(spot(20, 20)))) == {(19, 19), (19, 20), (21, 21)}


@pytest.mark.parametrize(("x", "y"), [(21, 19), (21, 21), (19, 21), (19, 19)])
def test_level_ground_leads_nowhere_slanted_between_two_walls(x, y):
    m, _ = board(meadow(W1=(x, 20), W2=(20, y)))
    near = {(a, b) for a, b in product((19, 20, 21), repeat=2) if (a, b) not in ((x, 20), (20, y))}
    assert places(net_on(m).level(cell(spot(20, 20)))) == near - {(20, 20), (x, y)}


def test_the_line_moves_on_to_where_a_moat_can_be_dug_behind_it():
    m, found = plan(tongue(5, q=(28, 10, 32, 17)), 26, foe=(30, 0), gate=None)
    assert {y for _, y in new(found, m)} == {10 - ring.WIDTH - 1}


@pytest.mark.parametrize(("wide", "row"), [(14, 6), (16, 14)])
def test_for_a_moat_behind_it_the_line_may_be_three_times_as_long(wide, row):
    """For there it needs no second wall. The tongue is five tiles wide where stone lies, and `wide` beyond."""
    areas = {".3": (24, 0, 23 + wide, 9), "q": (28, 10, 32, 17)}
    m, found = plan(tongue(5, **areas), 26, foe=(30, 0), gate=None)
    assert min(y for _, y in new(found, m)) == row


@pytest.mark.parametrize(("drop", "moves"), [(13, False), (14, True), (16, True)])
def test_the_line_keeps_off_a_slope_on_which_an_assassin_would_get_from_wall_to_wall(drop, moves):
    """The stony ground falls inwards right behind the row that would be the best one."""
    ways_in = {"foe": (30, 0), "gate": None}
    m, flat = plan(tongue(5, **STONY), 26, **ways_in)
    (row,) = {y for _, y in new(flat, m)}
    m, marks = board(tongue(5, **STONY))
    lay(m, {spot(x, y): (0x20000, 8 + drop) for x in range(28, 33) for y in range(row + 1)})
    found = once_more(flat, m, 26, (30, 0), gate=None)
    assert (new(found, m) != new(flat, m)) == moves
    assert found.second and not found.climbs(dug(found))


@pytest.mark.parametrize("letter", "asf")
def test_the_line_leaves_a_tile_beside_ground_that_takes_nothing(letter):
    """Only three rows of the tongue can carry a wall. The moat goes into the third."""
    drawing = tongue(5, **{f"{letter}1": (28, 0, 32, 7), f"{letter}2": (28, 11, 32, 20)})
    m, found = plan(drawing, 26, foe=(30, 0), gate=None)
    assert new(found, m) == {(x, 9) for x in range(28, 33)} and not found.holes
    assert {(x, 10) for x in range(28, 33)} <= places(found.strip)


@pytest.mark.parametrize("letter", "asf5")
def test_no_wall_on_ground_where_the_game_takes_none(letter):
    m, found = plan(tongue(5), 26, foe=(30, 0), gate=None, same=True)
    here = {f"{letter}{n}": place for n, place in enumerate(new(found, m))}
    _, other = plan(tongue(5, **here), 26, foe=(30, 0), gate=None, same=True)
    assert {x for x, _ in places(other.line)} == {28, 29, 30, 31, 32}
    assert places(other.line).isdisjoint(here.values())
    assert not other.leaks(other.built)


@pytest.mark.parametrize(("box", "stands"), [((29, 29, 31, 31), False), ((28, 28, 32, 32), True)])
def test_no_ring_where_no_wall_can_stand_between_her_and_the_land_outside(box, stands):
    """Around her door is a ford, right behind the tiles beside it or one tile on."""
    drawing = land(letter="f", **{".1": box}, D=(30, 30))
    assert (plan(drawing, house=())[1] is not None) == stands


@pytest.mark.parametrize("width", [3, 5])
def test_the_moat_has_room_before_her_houses_however_little_is_asked_for(width):
    """And two tiles more: one along the house, one along the water."""
    m, found = plan(meadow(), room=1, width=width, gate=None)
    house = [(x, y) for x in range(28, 32) for y in range(25, 29)]
    near = min(ways.apart(wall, tile) for wall in new(found, m) for tile in house)
    assert near == width + 3


@pytest.mark.parametrize("letter", ["W", "L"])
def test_an_old_wall_of_hers_is_mended_as_it_was(monkeypatch, letter):
    """The ring runs along it: where a tile of it falls, one just like it is due."""
    monkeypatch.setitem(GROUND, "L", (ways.WALL | ring.LOW_WALL, 68))
    m, found = plan(meadow(**{letter: (0, 14, 60, 14)}), foe=(30, 2), gate=None)
    assert cell(spot(30, 14)) in found.line and not {y for _, y in new(found, m)} & {14}
    lay(m, {spot(30, 14): GROUND["."]})
    mended = [part.mapper for part in found.parts(m) if cell(spot(30, 14)) in tiles(part)]
    assert mended == [ring.HIGH_WALL if letter == "W" else ring.WALL]


def test_a_wall_at_the_foot_of_a_cliff_is_a_high_one():
    """From the cliff one would step onto the top of a low wall."""
    m, found = plan(tongue(5, c=(26, 3, 27, 17)), 26, foe=(30, 0), gate=None)
    kinds = {x: found.line[cell(spot(x, y))][0] for x, y in new(found, m)}
    assert kinds == {28: ring.HIGH_WALL, **dict.fromkeys(range(29, 33), ring.WALL)}


def test_a_tree_in_the_line_needs_no_wall_while_it_stands():
    m, found = plan(tongue(5, t=(30, 0, 30, 17)), 26, foe=(30, 0), gate=None)
    assert {x for x, _ in new(found, m)} == {28, 29, 31, 32} and not found.leaks(found.built)
    assert sum(bool(found.built.logic[c] & ways.TREE) for c in found.line) == 1


def test_one_squeezes_slanted_between_a_tree_and_a_wall():
    """The tree alone does not shut the gap: a wall is due right behind it."""
    ground = {".1": (18, 15, 42, 42), "t": (30, 14), ".2": (31, 14), ".3": (30, 13), "W": (31, 13)}
    ground = {**ground, ".4": (18, 0, 42, 12), "D": (30, 30)}
    m, found = plan(land(61, "#", **ground), foe=(30, 0), gate=None)
    assert new(found, m) == {(30, 13)} and not found.leaks(found.built)


def test_behind_a_tree_of_the_line_the_moat_goes_on():
    """In a clearing of hers, too, into which one gets only slanted between the tree and an old wall: a tree shuts no
    such step."""
    neck = {"f": (26, 0, 29, 13), "f2": (26, 15, 30, 17), ".2": (26, 14, 29, 14), "t": (30, 14)}
    clearing = {".3": (31, 14, 34, 14), "W": (31, 15, 34, 15)}
    drawing = land(61, "#", **{".1": (18, 18, 42, 42), **neck, **clearing, "D": (30, 30)})
    _, found = plan(drawing, foe=(27, 0), gate=None, same=True)
    assert {(x, 14) for x in range(26, 31)} <= places(found.line)
    assert {(x, 14) for x in range(31, 34)} <= places(found.strip)


def test_where_a_tree_of_the_line_was_felled_a_wall_is_due():
    m, found = plan(tongue(5, t=(30, 0, 30, 17)), 26, foe=(30, 0), gate=None)
    y = max(y for _, y in new(found, m))
    lay(m, {spot(30, y): GROUND["."]})
    assert (30, y) in new(found, m)


def test_a_wall_may_stand_on_a_shrub():
    m, found = plan(tongue(5, b=(30, 0, 30, 17)), 26, foe=(30, 0), gate=None)
    assert {x for x, _ in new(found, m)} == {28, 29, 30, 31, 32}


def test_shrubs_and_empty_rows_of_the_list_are_no_trees():
    """A row: x, y, the state - 0 where the row is free -, the kind; 5 to 14 and 16 to 19 are the shrubs."""
    rows = [(x, 7, 1 + x % 4, x) for x in range(1, 21)]
    assert ring.real_trees([*rows, (50, 7, 0, 1)]) == [(x, 7) for x in (1, 2, 3, 4, 15, 20)]


def test_a_tree_of_the_list_that_is_gone_from_the_map_keeps_no_wall_away():
    """The game asks for the tree only where the map shows one. source: 0x005029D0"""
    m, _ = board(meadow(b=(30, 41)))
    net = net_on(m, spot(30, 41), spot(32, 41))
    assert net.what[cell(spot(30, 41))] == ring.WOODS and net.what[cell(spot(32, 41))] == ring.FREE


@pytest.mark.parametrize("grows", [True, False])
def test_a_tree_of_the_list_stands_where_the_map_shows_something_growing(grows):
    """A shrub on the map is a tree when the list has one there; on bare grass none stands any more."""
    trees = [spot(30, y) for y in range(18)]
    drawing = tongue(5, **{"b": (30, 0, 30, 17)} if grows else {})
    m, found = plan(drawing, 26, foe=(30, 0), gate=None, trees=trees)
    assert {28, 29, 30, 31, 32} - {x for x, _ in new(found, m)} == ({30} if grows else set())


def test_how_near_to_an_opponents_house_the_game_lets_her_build():
    m, _ = board(meadow())
    houses(m, (1, FOE, HOUSE, (29, 41)), (2, MATE, HOUSE, (10, 41)))
    foreign = places(ring.Net(m, spot(30, 30), HER, {HER, MATE}).foreign)
    away = [max(29 - x, x - 32, 0) + max(41 - y, y - 44, 0) for x, y in foreign]
    around_a_house = 16 + sum(16 + 4 * (n - 1) for n in range(1, 7))  # up to six straight steps
    assert max(away) == 6 and len(away) == around_a_house


def test_a_wall_that_begins_near_an_opponents_house_is_his_all_along():
    """Six straight steps around the whole of it are his, and nothing around one that stands by itself."""
    m, _ = board(meadow(W1=(31, 48, 50, 48), W2=(5, 5, 9, 5)))
    houses(m, (1, FOE, HOUSE, (29, 41)))
    foreign = set(places(ring.Net(m, spot(30, 30), HER, {HER}).foreign))
    assert {(56, 48), (50, 42)} <= foreign
    assert foreign.isdisjoint({(57, 48), (50, 41), (7, 5)})


@pytest.mark.parametrize(("owner", "same"), [(FOE, False), (MATE, True), (HER, True)])
def test_the_line_keeps_away_from_an_opponents_house_only(owner, same):
    """Whether or not her own number is among those of the team."""
    before = [(1, owner, HOUSE, (29, 44))]
    _, alone = usual()
    m, found = plan(meadow(), before=before, team={MATE})
    assert (found.line == alone.line) == same and not found.leaks(found.built)
    assert same or ring.Net(m, spot(30, 30), HER, {HER}).foreign.isdisjoint(found.line)


def test_no_wall_farther_from_her_door_than_the_game_lets_her_build():
    m, found = plan(meadow(), 12, room=30)
    assert max(ways.apart(spot(*place), spot(30, 30)) for place in new(found, m)) <= 12
    assert not found.leaks(found.built)


@pytest.mark.parametrize("width", [3, 5])
def test_behind_the_farthest_wall_there_is_room_for_the_moat(width):
    """She may build 20 tiles far, and beyond the wall there has to be land she can build on, too."""
    _, found = plan(meadow(), 20, room=30, gate=None, width=width)
    far = 20 - width
    assert {*chain(*places(found.line))} == {*range(30 - far, 30 + far + 1)}


DOORS = {  # where the door of a keep lies: the keep, the middle part of its door and the tile the game measures from
    "south": (KEEP, (3, 7), (3, 7)),
    "north": (KEEP, (3, -1), (3, -1)),
    "east": (KEEP, (7, 3), (-1, 3)),
    "west": (KEEP, (-1, 3), (7, 3)),
    "a stronghold": (STRONGHOLD, (5, 11), (3, 7)),
}


@pytest.mark.parametrize(("kind", "part", "entry"), DOORS.values(), ids=DOORS)
def test_from_which_tile_of_her_keep_the_game_measures(kind, part, entry):
    """Both counted from its north-west corner. source: 0x00456FD0 and the 542 keeps of 135 maps and saved games (r12)"""
    m, _ = board(meadow())
    doors = [(1, HER, KEEP_DOOR, (25 + part[0], 22 + part[1])), (2, FOE, KEEP_DOOR, (8, 12))]
    houses(m, *doors, (3, HER, kind, (25, 22)), (4, FOE, KEEP, (5, 5)))
    door, measured = ring.doorway(m, HER)
    assert places(map(cell, (door, measured))) == {(25 + x, 22 + y) for x, y in (part, entry)}
    assert door == spot(25 + part[0], 22 + part[1]) and ring.doorway(m, MATE) is None


def test_the_ring_lies_around_the_tile_the_game_measures_from():
    """Her door lies in the east of her keep, the tile that is given in the south of it, and the game measures from the
    west: 17 tiles from there runs the wall when it runs as far out as it can."""
    keep = [(1, HER, KEEP, (27, 22)), (2, HER, KEEP_DOOR, (34, 25))]
    _, found = plan(meadow(), 20, house=(), before=keep, room=30, gate=None)
    xs, ys = zip(*places(found.line), strict=True)
    assert (min(xs), max(xs), min(ys), max(ys)) == (26 - 17, 26 + 17, 25 - 17, 25 + 17)
    assert cell(spot(34, 25)) in found.within and not found.left_out


def test_her_people_come_out_by_the_door_the_map_shows():
    """That is in the north. In the south, where the list of buildings has its entry, lies a pond."""
    keep = [(1, HER, KEEP, (27, 22)), (2, HER, KEEP_DOOR, (30, 21))]
    drawing = land(**{"~": (24, 29, 36, 36)}, D=(30, 29))
    _, found = plan(drawing, before=keep, house=())
    assert cell(spot(30, 21)) in found.within and not found.leaks(found.built)


@pytest.mark.parametrize(("half", "far"), [(80, 45), (100, 50), (150, 60), (200, 70)])
def test_how_far_she_may_build_hangs_on_the_size_of_the_map(half, far):
    m = ways.Ways()
    for y in range(200, 200 + half):
        m.logic[cell((200, y))] = GROUND["."][0]
    assert ring.reach(m) == far


# ---- the gate


BESIDE = [(0, 4, (0, -5)), (2, 6, (5, 0)), (4, 0, (0, 5)), (6, 2, (-5, 0))]


@pytest.mark.parametrize(("out", "turn", "step"), BESIDE)
def test_the_bridge_lies_before_its_gate_as_the_game_wants_it(out, turn, step):
    """source: 24 bridges in saved games and maps (r1), and the game's own list of a bridge's directions"""
    m, found = plan(tongue(11, out=out), 26, foe=(1, 1))
    parts = {part.kind: part for part in found.parts(m)}
    gate, bridge = parts["gate"], parts["bridge"]
    assert found.gate.out == out and bridge.turn == turn
    assert (bridge.start[0] - gate.start[0], bridge.start[1] - gate.start[1]) == step
    assert (gate.mapper, gate.turn) == ((144, 0x51) if out in (0, 4) else (145, 0x50))


@pytest.mark.parametrize("out", [0, 2, 4, 6])
@pytest.mark.parametrize("ground", [".", "h"])
def test_her_people_get_out_by_the_gate_and_no_other_way(out, ground):
    """On high ground, where no bridge can be, by a gate alone."""
    m, found = plan([line.replace(".", ground) for line in tongue(11, out=out)], 26, foe=(1, 1))
    far = {0: spot(30, 0), 2: spot(60, 30), 4: spot(30, 60), 6: spot(0, 30)}[out]
    assert cell(far) not in reached(found.built, spot(30, 30))
    assert cell(far) in reached(open_gate(found.built, found.gate), spot(30, 30))
    assert found.gate.bridge == (ground == ".")


NECKS = [(1, "~", 3), (2, "#", 10), (3, "~", 10), (4, "#", 3), (5, "~", 3), (7, "#", 3)]


@pytest.mark.parametrize(("width", "edge", "room"), NECKS)
def test_there_is_a_gate_with_a_bridge_however_narrow_the_land_before_it_is(width, edge, room):
    m, found = plan(tongue(width, edge), 29, room=room)
    assert found.gate.bridge and not found.leaks(dug(found))
    assert cell(spot(30, 0)) in reached(open_gate(dug(found), found.gate), spot(30, 30))


@pytest.mark.parametrize("letter", "bt")
def test_nothing_stands_in_the_way_right_before_or_behind_the_gate(letter):
    m, found = plan(tongue(11, **{letter: (30, 0, 30, 17)}), 26, foe=(30, 0))
    outer, inner = found.gate.at(-1, 0), found.gate.at(found.gate.depth, 0)
    assert found.built.link[outer] and found.built.link[inner]


@pytest.mark.parametrize(("foe", "out"), [((30, 58), 0), ((2, 30), 2), ((30, 2), 4), ((58, 30), 6)])
def test_the_gate_stands_where_the_way_of_the_enemy_is_longest(foe, out):
    _, found = plan(meadow(), foe=foe)
    assert found.gate.out == out and found.places


# What `plan` takes for the lands of `coast`.
COAST = {"foe": (29, 29), "house": ((14, 12, 3),), "room": 3}


@pytest.mark.parametrize(("seed", "front", "out"), [(0, (9, 7), 0), (9, (2, 21), 6)])
def test_among_the_first_places_for_the_gate_the_shortest_line_decides(seed, front, out):
    """And not the one on which the way of the enemy is longest: that stands here."""
    _, found = plan(coast(seed), 13, **COAST)
    _, first = plan(coast(seed), 13, **COAST, gate=ring.Gate(spot(*front), out, True))
    assert len(found.line) < len(first.line)


def test_of_places_with_lines_equally_long_the_first_one_is_taken():
    """The lane out of her land is too narrow for the gate. At the mouth of it there is room."""
    lane = {".1": (18, 18, 42, 42), ".2": (29, 0, 31, 17), "D": (30, 30)}
    drawing, foe = land(61, "#", **lane), {"foe": (30, 0), "room": 3}
    _, found = plan(drawing, 26, **foe)
    _, next_ = plan(drawing, 26, **foe, gate=ring.Gate(spot(22, 19), 0, True))
    assert found.gate == ring.Gate(spot(21, 19), 0, True) and len(found.line) == len(next_.line)


@pytest.mark.parametrize("seed", [5, 7, 18])
def test_places_for_a_gate_with_a_bridge_are_tried_until_one_will_do(seed):
    """At the first dozen of them no line leads to the gate or no way out of it."""
    assert plan(coast(seed), 13, **COAST)[1].gate.bridge


@pytest.mark.parametrize("seed", range(12))
def test_the_line_laid_anew_around_the_gate_meets_the_old_one(monkeypatch, seed):
    """Among trees and rocks, with so little of it laid anew that both ends lie close to the gate."""
    monkeypatch.setattr(ring, "WINDOW", 8)
    drawing = coast(seed, "tttttttttttt####", 3, 0.7)
    _, found = plan(drawing, 13, foe=(29, 29), house=((14, 12, 3),), room=3)
    assert found.gate and not found.leaks(found.built)


@pytest.mark.parametrize("letter", ".t")
@pytest.mark.parametrize("row", [12, 20])
def test_where_the_line_laid_anew_meets_the_old_one_nobody_gets_through(monkeypatch, row, letter):
    """The old line runs from west to east; the gate stands in it or some tiles before it, and one tile of the old line,
    22 tiles beside the gate, is grass or a tree."""
    monkeypatch.setattr(ring, "REACH", {ring.SIZE: 45})
    m, marks = board(land(D=(30, 50), **{letter + "1": (8, 20)}))
    net, gate = ring.Net(m, marks["D"], HER, {HER}), ring.Gate(spot(30, row), 0, False)
    old = {cell(spot(x, 20)) for x in range(61)}
    within = {cell(spot(x, y)) for x in range(61) for y in range(21, 61)}
    line = ring._led(net, gate, set(), set(), (old, within))
    walls = {c: ring.WALL for c in line if net.what[c] == ring.FREE}
    assert reached(ring.laid(m, walls, gate=gate), marks["D"]).isdisjoint(net.outside)


def test_moat_and_second_wall_stay_behind_the_line_where_it_was_laid_anew(monkeypatch):
    """Around a gate only a piece of the line is laid anew. At its end, on a slope of three tiles, it goes on slanted
    from the old line, where that had one more tile before the slanted step: nobody squeezes through between two walls.
    On a real map (The Dunes, place 2, with a mate) the moat then lay on both sides of the wall, across the way out."""
    monkeypatch.setattr(ring, "WINDOW", 9)
    for letter, height in (("A", 25), ("N", 20), ("K", 14)):
        monkeypatch.setitem(GROUND, letter, (0x8000, height))
    slope = {"A": (31, 24), "N": (31, 25), "K": (31, 23)}
    rest = {"foe": (30, 0), "house": ((28, 33, 4),), "room": 5, "gate": spot(30, 17), "same": True}
    _, found = plan(tongue(25, "#", **slope), **rest)
    behind = found.strip - found.gate.beside() | found.second.keys()
    assert behind and behind.isdisjoint(found.beyond)


def test_the_gate_can_stand_where_the_enemy_comes_first():
    assert plan(meadow(), gate="near")[1].gate.out == 4


def test_the_gate_can_stand_near_a_tile():
    assert plan(meadow(), gate=spot(58, 28))[1].gate.out == 2


def test_a_gate_that_is_given_stays_where_it_is():
    _, first = usual()
    _, found = plan(meadow(), foe=(30, 2), gate=ring.Gate(*first.gate))
    assert found.gate == first.gate and not found.leaks(found.built)


def test_a_gate_that_is_given_and_leads_nowhere_makes_no_ring():
    """Water all along before it."""
    _, first = usual()
    y = first.gate.front[1] - TOP
    assert plan(meadow(**{"~": (0, 0, 60, y - 1)}), gate=first.gate)[1] is None


@pytest.mark.parametrize("row", [-1, 10])
def test_a_rock_right_before_or_behind_its_middle_shuts_a_gate_that_is_given(row):
    """source: on foot one gets into a gatehouse over the middle tile of a side only (ways.py)"""
    _, first = usual()
    for column, open_ in ((0, False), (1, True)):
        x, y = tile_of(first.gate.at(row, column))
        _, found = plan(meadow(**{"#": (x - LEFT, y - TOP)}), gate=first.gate)
        assert (found is not None) == open_, column


def test_a_gate_that_was_written_down_comes_back_as_plain_values():
    _, first = usual()
    front, *rest = first.gate
    assert once_more(first, gate=[list(front), *rest]).gate == first.gate


@pytest.mark.parametrize(
    ("row", "takes", "refuses"),
    [(1, ".qm", "h#sat~"), (6, ".qh", "c#samt~")],
    ids=["bridge", "gate"],
)
def test_a_gate_that_is_given_has_to_fit_the_ground(row, takes, refuses):
    """A bridge may stand over a moat but on low ground only, a gatehouse where the ground differs by no more than 12
    in height; both on stone, and none on a rock, a marsh, land for a farm or the sea."""
    _, first = usual()
    x, y = tile_of(first.gate.at(row, 1))
    for letter in takes + refuses:
        _, found = plan(meadow(**{letter: (x - LEFT, y - TOP)}), gate=first.gate)
        assert (found is not None) == (letter in takes), letter


@pytest.mark.parametrize("row", [0, 5])
def test_no_ring_with_a_gate_where_a_house_stands(row):
    _, first = usual()
    x, y = first.gate.corner(row)
    before = [(1, HER, HOUSE, (x - LEFT, y - TOP))]
    assert plan(meadow(), before=before, gate=first.gate)[1] is None


def test_a_gate_a_tile_beside_the_given_one_is_another():
    _, first = usual()
    (x, y), *rest = first.gate
    assert once_more(first, gate=ring.Gate((x + 1, y), *rest)) is None


def test_over_the_water_of_the_old_one_a_bridge_is_built_again():
    m = standing(found := usual()[1])
    bridge = next(n for n, (kind, _) in m.stands.items() if kind == BRIDGE)
    lay(
        m,
        {tile_of(c): GROUND["m" if c in found.gate.water() else "."] for c in m._take_off(bridge)},
    )
    again = once_more(found, m)
    assert [part.kind for part in again.parts(m)] == ["bridge"]


def test_no_new_gate_when_one_of_hers_leads_out():
    m, found = plan(tongue(5), 26, foe=(30, 0), before=[(1, HER, GATE, (28, 8))])
    assert found.gate is None and not found.parts(m) and not found.leaks(m)


def test_the_land_outside_ends_at_an_older_gate_of_hers_though_that_stands_open():
    """Else no house of hers would stand inside any more, and an assassin would be in already."""
    _, found = plan(tongue(5), 26, foe=(30, 0), before=[(1, HER, GATE, (28, 8))])
    assert cell(spot(30, 2)) in reached(found.built, spot(30, 30))
    assert found.clear(spot(24, 30), 3) and not found.clear(spot(29, 2), 1)


@pytest.mark.parametrize(("owner", "own"), [(HER, False), (MATE, True)])
def test_the_gate_of_a_mate_is_none_of_hers(owner, own):
    """It lies in an old wall on three sides of her, and that wall is part of the line."""
    walls = {"W1": (14, 14, 46, 14), "W2": (14, 14, 14, 46), "W3": (46, 14, 46, 46)}
    before = [(1, owner, GATE, (28, 12))]
    _, found = plan(meadow(**walls), 26, foe=(30, 2), before=before, team={HER, MATE})
    assert bool(found.gate) == own and not found.leaks(found.built)


def frame(letter, near, far):
    """The areas of a square frame, one tile wide, for `land`."""
    rows, columns = (
        ((near, y, far, y) for y in (near, far)),
        ((x, near, x, far) for x in (near, far)),
    )
    return {f"{letter}{n}": side for n, side in enumerate([*rows, *columns])}


def around_an_old_wall():
    """Her ring around an old wall of hers with a gate in it, and around a house before that gate. Returns the map, the
    ring and the old gate."""
    house, before = ((28, 25, 4), (28, 46, 4)), [(1, HER, GATE, (28, 36))]
    m, found = plan(meadow(**frame("W", 22, 38)), 27, foe=(30, 2), house=house, before=before)
    return m, found, ring.Gate(spot(30, 40), 4, False)


def test_a_gate_is_found_although_another_of_hers_on_the_way_out_is_shut_just_now():
    m, found, old = around_an_old_wall()
    assert not m.passage and not found.leaks(found.built)
    outside = cell(spot(30, 2))
    m = open_gate(found.built, old)
    assert outside not in reached(m, spot(30, 30))
    assert outside in reached(open_gate(m, found.gate), spot(30, 30))


def test_the_moat_leaves_the_way_to_an_old_gate_of_hers_free():
    """It stands in the corner of an old wall and is shut on the map; her second house lies before it."""
    house, before = ((28, 25, 4), (33, 46, 4)), [(1, HER, GATE, (33, 36))]
    drawing = meadow(**frame("W", 22, 38))
    _, found = plan(drawing, 27, foe=(30, 2), house=house, before=before)
    m = open_gate(dug(found), ring.Gate(spot(35, 40), 4, False))
    assert cell(spot(34, 45)) in reached(m, spot(30, 30))
    assert cell(spot(35, 58)) in reached(open_gate(m, found.gate), spot(30, 30))


@pytest.mark.parametrize(
    ("old", "new"),
    [(None, True), ((12, 28), True), ((50, 28), False)],
    ids=["a new gate", "a new one, an old one elsewhere", "an old one"],
)
@pytest.mark.parametrize("ground", ".q")
def test_moat_and_second_wall_leave_the_way_to_her_gate_free(ground, old, new):
    """It leads through a lane three tiles wide, and there a wall has to close a gap in the rocks beside it. The way
    around outside, from the old gate to the new one, is none: an enemy may stand there."""
    areas = {".1": (18, 18, 34, 42), ".2": (45, 20, 60, 40) if new else (45, 28, 60, 32)}
    lane = {f"{ground}3": (35, 28, 44, 30), f"{ground}4": (40, 0, 41, 27)}
    west = {".5": (0, 28, 17, 32), ".6": (0, 0, 60, 3), ".7": (0, 0, 3, 28), ".8": (57, 0, 60, 20)}
    gate = ring.Gate(spot(55, 30), 2, True) if new else ring.Gate(spot(54, 30), 2, False)
    drawing = land(61, "#", **areas, **lane, **(west if old == (12, 28) else {}), D=(30, 30))
    before = [(1, HER, GATE, old)] if old else []
    given = gate if new else "far"
    _, found = plan(drawing, 26, foe=(58, 30), before=before, gate=given, room=4)
    assert found.gate == (gate if new else None)
    m = dug(found)
    assert gate.at(gate.depth, 0) in reached(ring.laid(m, shut=found.shut(m)), spot(30, 30))


def test_a_gate_whose_way_out_has_to_carry_the_wall_is_taken_all_the_same():
    """The land before it leads on over one lane only, and that is nine tiles wide where an opponent's house keeps her
    wall away from its end: the line crosses the lane."""
    areas = {
        ".1": (18, 26, 42, 42),
        ".2": (27, 9, 37, 25),
        ".3": (30, 0, 30, 9),
        ".4": (38, 17, 60, 17),
    }
    gate, before = ring.Gate(spot(30, 14), 0, True), [(1, FOE, HOUSE, (44, 16))]
    drawing = land(61, "#", **areas, D=(30, 30))
    _, found = plan(drawing, 28, foe=(30, 0), before=before, gate=gate)
    assert found.gate == gate and not found.leaks(found.built)


def test_a_gate_that_shuts_a_lane_by_itself_is_worth_what_a_wall_would_be():
    gate = ring.Gate(spot(30, 10), 0, False)
    m, found = plan(tongue(5), 26, foe=(30, 0), gate=gate)
    assert not found.line and [part.kind for part in found.parts(m)] == ["gate"]
    assert found.worth[cell(gate.front)] < ring.MANY and not found.leaks(found.built)


def test_the_wall_may_end_at_the_corner_of_a_gatehouse():
    """In the marsh beside it none can stand. So near to its roof each end bears a merlon; it comes late there, and until
    then one steps onto it from the tile before: that bears one, too."""
    marsh = {"s1": (27, 10, 27, 14), "s2": (33, 10, 33, 14)}
    gate = ring.Gate(spot(30, 10), 0, False)
    _, found = plan(tongue(7, "#", **marsh), 26, gate=gate)
    assert places(merlons(found)) == {(x, y) for x in (27, 33) for y in (8, 9)}
    assert not found.leaks(found.built) and not found.climbs(dug(found))


def test_beside_a_gate_the_way_to_the_other_part_of_her_land_stays_inside():
    """Her second house stands so far in the north that two rings would take fewer walls than one, and the gate leads
    out that way."""
    house, gate = ((38, 65, 4), (39, 6, 3)), ring.Gate(spot(24, 58), 0, True)
    _, found = plan(land(81, D=(40, 70)), 69, room=3, foe=(78, 40), house=house, gate=gate)
    assert cell(spot(40, 9)) in reached(found.built, spot(40, 70))


def test_no_gate_while_nobody_gets_out_at_all():
    """Trees stand all around her."""
    _, found = plan(meadow(**frame("t", 14, 46)))
    assert found.gate is None and found.places == 0


def test_when_no_gate_fits_that_is_told():
    drawing = land(61, "~", x1=(26, 22, 34, 34), x2=(28, 0, 32, 21), D=(30, 30))
    _, found = plan(drawing, 26, foe=(30, 0))
    assert found.gate is None and found.places == 0 and not found.leaks(found.built)


def test_a_ring_right_at_the_southern_tip_of_the_map(monkeypatch):
    """Where no gate fits, places up to 16 tiles aside are looked at, and there the map ends."""
    monkeypatch.setitem(globals(), "TOP", ring.SIZE - 61)
    _, found = plan(tongue(5, out=4), 26, foe=(30, 60), house=((28, 36, 4),))
    assert found.gate is None and not found.leaks(found.built)


# ---- the parts and their order


def test_first_comes_the_side_on_which_the_enemy_arrives():
    m, found = usual()
    assert all(y >= 30 for x, y in places(tiles(found.parts(m)[0])))


def test_the_gate_comes_before_its_bridge_and_the_moat_beside_it_last():
    """One gate, one bridge, and four tiles of moat on both sides of it."""
    m, found = usual()
    others = [(part.kind, part.tiles) for part in found.parts(m) if part.kind != "wall"]
    assert others == [("gate", 1), ("bridge", 1), ("moat", 8)]


@pytest.mark.parametrize(("foe", "place"), [((30, 0), 0), ((30, 60), -1)])
def test_the_second_walls_are_built_where_the_enemy_comes_first(foe, place):
    """Stone lies in the two ways that lead to her, one in the north, one in the south."""
    areas = {".1": (18, 18, 42, 42), "q1": (28, 0, 32, 20), "q2": (28, 40, 32, 60)}
    m, found = plan(land(61, "#", **areas, D=(30, 30)), 26, foe=foe, gate=None)
    rows = [{y for _, y in places(tiles(part))} for part in found.parts(m) if part.kind == "second"]
    assert len(rows) > 1 and [row for row in rows if max(row) < 30] == [rows[place]]
    behind = dict.fromkeys(found.second, ring.HIGH_WALL)
    assert not found.parts(ring.laid(found.built, behind))


def test_a_piece_of_the_second_wall_is_as_urgent_as_the_low_one_right_in_front_of_it():
    """A tile two off is in front of its neighbour. All the land is too high for a moat here."""
    _, found = plan(land(letter="h", D=(30, 30)), gate=None)
    rows = [tiles(part) for part in found.parts(found.built)]
    near = [(ring.around(row, 1), ring.around(row, 2)) for row in rows]
    first = min(c for one, two in near for c in (two - one) & found.line.keys())
    last = max(found.line, key=lambda c: ring.apart(tile_of(first), tile_of(c)))
    found.worth = {**dict.fromkeys(found.line, 3), first: 1, last: 2}
    order = [ring.around(tiles(part), 1) for part in found.parts(found.built)]
    told = [1 if first in one else 2 if last in one else 3 for one in order]
    assert told == sorted(told) and {*told} == {1, 2, 3}


def built_one_by_one(m, found, foe, house):
    """[(what the plan says, what is true)] after each part of the ring: how far the enemy then has to walk to her
    house, None when he does not get there."""
    hers, foes = ring.square(spot(*house[:2]), house[2], 1), ring.square(spot(*foe), 1, 1)
    result = []
    for part in found.parts(m):
        if part.kind == "wall":
            m = ring.laid(m, dict.fromkeys(tiles(part), part.mapper))
        elif part.kind == "gate":  # laid with its bridge, which is the next part
            m = ring.laid(m, gate=found.gate)
        elif part.kind == "moat":
            m = ring.laid(m, moat=found.gate.beside())
        far = ring.distances(m, [c for c in foes if m.link[c]])
        result.append((part.later, min((far[c] for c in hers if c in far), default=None)))
    return result


def test_each_part_tells_how_far_the_enemy_walks_once_it_stands():
    _, told, true = zip(
        *[(0, *one) for one in built_one_by_one(*usual(), (30, 58), (28, 25, 4))], strict=True
    )
    assert told[-1] is true[-1] is None and None not in told[:-1]
    assert all(0 <= b - a <= 4 for a, b in zip(told[:-1], true[:-1], strict=True))


def test_while_no_way_leads_from_his_keep_to_her_his_way_begins_at_the_edge_of_her_land():
    """Rocks lie all around it."""
    m, found = plan(meadow(**frame("#", 52, 60)), foe=(56, 56))
    later = [part.later for part in found.parts(m)]
    assert None not in later[:-1] and later[-1] is None and later[0] <= 20


def test_the_gate_of_an_enemy_lets_him_out_though_it_is_shut_just_now():
    before = [(1, FOE, GATE, (28, 50))]
    drawing = meadow(W=(0, 52, 60, 52))
    m, found = plan(drawing, before=before)
    _, never = plan(drawing, before=[(1, FOE, HOUSE, (28, 50))])
    assert found.worth != never.worth and max(found.worth.values()) < ring.MANY
    open_ = open_gate(m, ring.Gate(spot(30, 54), 4, False))
    assert once_more(found, open_).worth == found.worth


@pytest.mark.parametrize("seed", [*range(8), 169])  # 169: past a clearing to which only gaps lead
def test_no_part_promises_more_than_is_true(seed):
    """Among trees, shrubs and cliffs, where a way leads through several gaps one after the other."""
    drawing = coast(seed, "tttttttttttttttbbbbbbbb##cch~", 6, 0.8)
    m, found = plan(drawing, 11, foe=(29, 29), house=((14, 12, 3),), room=3)
    for told, true in built_one_by_one(m, found, (29, 29), (14, 12, 3)):
        assert true is None or told is not None and told <= true


@pytest.mark.parametrize("beside, over", [("W", None), (".", 6)])
def test_no_way_over_a_gap_leads_slanted_between_two_walls(beside, over):
    """From S to E over the gap G - as the game counts: a slanted step is two."""
    m, at = board(["S.W..", "..%s.." % beside, "WWG.E", ".W..."])
    gap = {cell(at["G"])}
    out, come = (ring.distances(m, [cell(at[end])]) for end in "SE")
    out.pop(cell(at["G"]), None)
    assert ring.through(m, gap, out, come).get(*gap) == over


def test_the_orders_carry_the_numbers_of_the_game():
    """source: the build commands as read; walls and gate measured in team probe 20"""
    m, found = plan(tongue(11, q=(33, 0, 35, 17)), 26, foe=(30, 0))
    orders = {(part.kind, part.mapper, part.turn) for part in found.parts(m)}
    walls = {("wall", 46, 0), ("second", 25, 0)}
    assert orders == walls | {("gate", 144, 0x51), ("bridge", 105, 4), ("moat", 21, 0)}


def test_how_high_a_wall_stands():
    """source: team probe 20 - on ground of 8 the top of a low wall lies at 68, that of a high one at 98; the map has one
    byte for it"""
    m = board(meadow())[0]
    lay(m, {spot(9, 11): (0x8000, 200)})
    walls = {cell(spot(9, y)): which for y, which in enumerate((46, 25, 25), 9)}
    m = ring.laid(m, walls)
    assert [m.height[c] for c in walls] == [68, 98, 255]


@pytest.mark.parametrize(
    ("row", "height"),
    [("wC", 76), ("wCCw", 76), ("hC", 106), ("wCh", 106), ("wCCh", 106), ("HC", 106), ("wCS", 106)],
)
def test_a_crenel_is_eight_higher_than_what_stands_beside_it(row, height):
    """Than a high wall (h), a gatehouse (H) or the stockpile (S) if one is there, or a crenel that is as high, else than
    a low wall (w). source: placeWalls 0x00502F30 with 0x004F8900"""
    m = board(meadow())[0]
    lay(m, {spot(10 + x, 10): (0x102, 8) for x, what in enumerate(row) if what == "S"})
    gate = ring.Gate(spot(8, 10), 0, False) if row[0] == "H" else None
    kinds = {"w": 46, "h": 25, "C": 26}
    walls = {cell(spot(10 + x, 10)): kinds[what] for x, what in enumerate(row) if what in kinds}
    m = ring.laid(m, walls, gate=gate)
    assert {m.height[c] for c, which in walls.items() if which == 26} == {height}


def test_what_grows_or_is_marked_on_a_tile_is_gone_once_something_is_built_there():
    """source: 0x005029D0 for shrubs, 0x005005F0 for the mark; the water lies at height 0 in every map (r2)"""
    m, _ = board(meadow(b=(9, 9), t=(9, 10)))
    walls = [cell(spot(9, y)) for y in (9, 10, 11)]
    water, gate = cell(spot(9, 12)), ring.Gate(spot(30, 10), 0, True)
    for c in (walls[2], water):
        m.logic[c] |= ring.PLANNED
    m = ring.laid(m, dict.fromkeys(walls, ring.WALL), [water], gate)
    assert {m.logic[c] & ~0x8000 for c in walls} == {ways.WALL | ring.LOW_WALL}
    assert m.logic[water] & ~0x8000 == ways.MOAT
    assert {m.height[c] for c in [water, *gate.water()]} == {0}


def test_a_tile_on_which_something_grows_is_worth_as_much_as_those_beside_it():
    """It goes when it is built upon, and with the wall that stands there then the way is open."""
    _, found = plan(tongue(5, b=(30, 0, 30, 17)), 26, foe=(30, 0), gate=None)
    assert len(found.worth) == 5 and max(found.worth.values()) - min(found.worth.values()) <= 4


def test_what_the_parts_cost():
    """Four tiles of a low wall make one stone, two of a high one; gate and bridge ten stone and ten wood."""
    m, found = plan(tongue(11, q=(25, 0, 35, 17)), 26, foe=(30, 0), gate=None)
    assert sum(part.stone for part in found.parts(m)) == 11 / 4 + 11 / 2
    m, found = plan(tongue(11), 26, foe=(30, 0))
    walls = len(new(found, m))
    assert sum(part.stone for part in found.parts(m)) == walls / 4 + 10
    assert sum(part.wood for part in found.parts(m)) == 10


def test_nothing_is_left_to_do_when_all_of_it_stands():
    _, found = usual()
    assert found.parts(found.built) == []


def once_more(found, m=None, far=20, foe=(30, 58), same=False, **more):
    """The same ring planned again, on the map on which all of it stands or on another one."""
    rects = [(*spot(28, 25), 4)]
    with pytest.MonkeyPatch.context() as rules:
        rules.setattr(ring, "REACH", {ring.SIZE: far})
        for price in ("DRY", "BARE") if same else ():
            rules.setattr(ring, price, 0)
        m = m or found.built
        gate, team = more.get("gate", found.gate), more.get("team", {HER})
        return ring.plan(m, spot(30, 30), rects, HER, team, [spot(*foe)], (), gate=gate)


def test_planned_again_where_it_stands_it_is_the_same_ring():
    _, found = usual()
    again = once_more(found)
    assert again.parts(found.built) == [] and again.line == found.line


def test_planned_again_where_it_stands_a_breach_is_worth_the_same():
    """It is weighed on the land as it would be without the ring - but the water under a bridge stays when it falls."""
    _, found = usual()
    again = once_more(found)
    assert {c for c in found.worth if again.worth[c] != found.worth[c]} <= {cell(found.gate.front)}
    _, high = plan(land(letter="h", D=(30, 30)))  # no bridge up here
    assert once_more(high).worth == high.worth and max(high.worth.values()) < ring.MANY
    assert once_more(found, open_gate(found.built, found.gate)).worth == again.worth


def test_a_gap_is_worth_as_much_when_a_gate_of_hers_stands_open_elsewhere():
    """An old wall with a gate in the north, where the enemy comes from, with stairs beside the gate and with a hole in
    the south."""
    old, hole, stairs = (
        [(1, HER, GATE, (28, 12))],
        (29, 46, 31, 46),
        {str(n): (22, 14 + n) for n in range(1, 6)},
    )
    drawing = meadow(**frame("W", 14, 46), **{".": hole}, **stairs)
    m, found = plan(drawing, 26, foe=(30, 2), before=old)
    assert len(new(found, m)) == 3 and found.gate is None
    again = once_more(found, open_gate(m, ring.Gate(spot(30, 12), 0, False)), 26, (30, 2))
    assert again.line == found.line and again.worth == found.worth


def test_a_tile_before_a_gap_is_open_as_long_as_the_game_has_it_open():
    """Some maps come with rocks over which one can walk until something beside them changes."""
    m, found = plan(tongue(5), 26, foe=(30, 0), gate=None, same=True)
    for x, y in new(found, m):
        m.logic[cell(spot(x, y - 1))] |= ways.ROCK
    again = once_more(found, m, 26, (30, 0), same=True)
    assert again.line == found.line and again.worth == found.worth


@pytest.mark.parametrize(("bits", "height"), [GROUND["."], (ways.WALL | ring.LOW_WALL, 40)])
def test_what_was_shot_down_is_built_again(bits, height):
    m, found = usual()
    part, m = found.parts(m)[0], standing(found)
    lay(m, dict.fromkeys((part.start, part.end), (bits, height)))
    due = found.parts(m)
    assert {c for one in due for c in tiles(one)} == {cell(part.start), cell(part.end)}
    assert sum(one.stone for one in due) == 0.5


@pytest.mark.parametrize(("bits", "height"), [GROUND["."], (ways.WALL, 78)], ids=["gone", "hit"])
def test_the_second_wall_is_mended_too(bits, height):
    _, found = plan(tongue(5, **STONY), 26, foe=(30, 0), gate=None)
    m, c = dug(found), min(found.second)
    assert not found.parts(m)
    lay(m, {tile_of(c): (bits, height)})
    assert [(part.kind, tiles(part)) for part in found.parts(m)] == [("second", [c])]


def test_planned_again_where_both_walls_stand_no_third_one_is_asked_for():
    """Where the ring runs slanted the second one can be seen from outside past the first."""
    _, found = plan(land(letter="h", D=(30, 30)))
    m = dug(found)
    again = once_more(found, m)
    assert found.second and again.line == found.line and not again.parts(m)


@pytest.mark.parametrize(("kind", "due"), [(TOWER, False), (HOUSE, True)], ids=["tower", "house"])
def test_a_tower_on_the_line_is_as_good_as_a_wall_and_a_house_is_not(kind, due):
    m, found = usual()
    x, y = min(place for place in new(found, m) if place[1] == 30)
    m = standing(found)
    houses(m, (9, HER, kind, (x, y)))
    assert ((x, y) in new(found, m)) == due


@pytest.mark.parametrize(("kind", "what"), [("gate", GATE), ("bridge", BRIDGE)])
def test_a_gate_or_a_bridge_that_is_gone_is_built_again(kind, what):
    m = standing(found := usual()[1])
    m._take_off(next(n for n, (stands, _) in m.stands.items() if stands == what))
    assert [part.kind for part in found.parts(m)] == [kind]


# ---- whether it is closed


def test_a_gap_in_the_wall_is_told():
    m, found = usual()
    gap, m = found.parts(m)[0].start, standing(found)
    lay(m, {gap: GROUND["."]})
    assert found.leaks(m) == [gap]


def test_each_gap_one_gets_in_by_is_told_once():
    """One of them three tiles wide, and one with another wall right before it."""
    _, found = usual()
    m = standing(found)
    gaps = [(30, 41), (25, 14), (42, 20)]
    assert {*gaps, (31, 41), (32, 41)} <= places(found.line)
    lay(m, dict.fromkeys((spot(*gap) for gap in [*gaps, (31, 41), (32, 41)]), GROUND["."]))
    told = places(map(cell, found.leaks(m)))
    assert told - {(30, 41), (31, 41), (32, 41)} == {(25, 14), (42, 20)} and len(told) > 2
    lay(m, dict.fromkeys((spot(x, 42) for x in range(28, 35)), (ways.WALL, 68)))
    assert places(map(cell, found.leaks(m))) == {(25, 14), (42, 20)}


def test_beside_a_bridge_where_no_moat_is_dug_one_gets_in():
    m, found = bare()
    told = set(map(cell, found.leaks(m)))
    assert told and told <= found.gate.beside()


@pytest.mark.parametrize("out", [False, True])
@pytest.mark.parametrize(("left", "open_"), [(0, False), (1, False), (2, False), (3, True)])
def test_a_gap_behind_a_moat_that_is_dug_is_none(left, open_, out):
    """`left`: so many tiles of the moat, counted from the gap, are land still. On an island one gets no farther. `out`:
    whether these are out of the strip, because the game takes no moat there."""
    found = copy.copy(usual()[1])
    gap, off = next(
        (c, off)
        for c in sorted(found.line)
        for off in ways.OFF[::2]
        if all(c + k * off in found.strip for k in (1, 2, 3)) and c + 4 * off not in found.strip
    )
    m = dug(found)
    lay(m, {tile_of(gap + k * off): GROUND["."] for k in range(left + 1)})
    if out:
        found.strip = found.strip.difference(gap + k * off for k in range(1, left + 1))
    assert found.leaks(m) == ([tile_of(gap)] if open_ else [])


@pytest.mark.parametrize(
    ("owner", "open_"), [(HER, False), (MATE, False), (None, False), (FOE, True)]
)
def test_her_gate_counts_as_shut_and_that_of_an_enemy_does_not(owner, open_):
    """Her own does, too, when the team is named without her."""
    _, found = plan(meadow(), team={MATE})
    m = open_gate(found.built, found.gate)
    m.owner[next(n for n, (kind, _) in m.stands.items() if kind == GATE)] = owner
    assert bool(found.leaks(m)) == open_


def touched(found):
    """The cells straight beside the wall."""
    return {c + off for c in found.line for off in ring.STRAIGHT}


def test_an_assassin_climbs_in_wherever_no_moat_is_dug_behind_the_low_wall():
    _, found = usual()
    behind = {c for c in touched(found) & found.within if found.built.link[c]}
    assert found.climbs(found.built) == sorted(map(tile_of, behind))


def test_an_assassin_finds_the_one_tile_of_the_first_row_that_is_not_dug():
    """If it lies straight behind the wall: he does not climb slanted."""
    _, found = usual()
    done, straight = dug(found), found.first & touched(found)
    assert not found.climbs(done)
    for some, gets_in in ((straight, True), (found.first - straight, False)):
        assert some
        for c in sorted(some)[::8]:
            m = ring.laid(done)
            lay(m, {tile_of(c): GROUND["."]})
            assert found.climbs(m) == [tile_of(c)] * gets_in


def test_looking_for_his_way_stays_near_her_walls(monkeypatch):
    """She asks at every look, and the map is large: he is followed neither all over the open land outside nor to where
    she may not build."""
    _, found = usual()
    seen, flood = [], ring.flood
    monkeypatch.setattr(ring, "flood", lambda *more: seen.append(flood(*more)) or seen[-1])
    assert not found.climbs(dug(found))
    assert seen[-1].keys() - found.beyond <= found.taken
    assert 2 * len(seen[-1]) < len(found.beyond)


def test_nobody_climbs_a_wall_out_of_the_water_or_from_the_bridge():
    _, found = usual()
    m = standing(found)
    lay(m, dict.fromkeys(map(tile_of, touched(found) & found.beyond), GROUND["m"]))
    assert not found.climbs(m)


@pytest.mark.parametrize(("letter", "number"), [("t", 0), ("#", 0), ("~", 0), (".", 77)])
def test_nobody_climbs_down_onto_what_is_shut_or_onto_a_building(letter, number):
    _, found = usual()
    c, m = min(touched(found) & found.first), dug(found)
    lay(m, {tile_of(c): GROUND[letter]})
    m.number[c] = number
    assert not found.climbs(m)


def test_an_open_gate_of_hers_counts_as_shut_for_an_assassin_too():
    _, found = usual()
    assert not found.climbs(open_gate(dug(found), found.gate))


STONY = {"q": (28, 0, 32, 17)}  # a tongue on which no moat can be dug


def test_from_a_low_wall_an_assassin_does_not_get_onto_the_high_one_behind_it():
    _, found = plan(tongue(5, **STONY), 26, foe=(30, 0), gate=None)
    assert set(map(cell, found.climbs(found.built))) == found.second.keys()
    assert not found.climbs(dug(found))


def test_from_the_foot_of_a_cliff_an_assassin_gets_onto_the_second_wall(monkeypatch):
    """The land beside the tongue lies too high for a step, but not for his hook. Merlons keep him off."""
    monkeypatch.setitem(GROUND, "k", (0x8000, 40))
    _, found = plan(tongue(5, "k", **STONY), 26, foe=(30, 0), gate=None)
    ends = {c for c in found.second if tile_of(c)[0] in (LEFT + 28, LEFT + 32)}
    assert len(ends) == 2 and set(map(cell, found.climbs(without_merlons(found)))) == ends
    assert merlons(found) == ends and not found.climbs(dug(found))


@pytest.mark.parametrize(
    ("out", "foe", "inside"),
    [
        (0, (30, 0), (30, 18)),
        (2, (60, 30), (42, 30)),
        (4, (30, 60), (30, 42)),
        (6, (0, 30), (18, 30)),
    ],
)
def test_along_the_top_of_an_old_wall_an_assassin_comes_from_where_she_may_not_build(
    out, foe, inside
):
    """The sea lies on both sides of the wall as far as she can reach; he climbs onto it farther out."""
    areas = {".1": (20, 0, 40, 8), ".2": (18, 18, 42, 42), "W": (30, 5, 30, 17), "D": (30, 30)}
    m, found = plan(turned(land(61, "~", **areas), out), foe=foe, gate=None)
    assert not found.parts(m) and not found.leaks(m)
    assert found.climbs(m) == [spot(*inside)]


def test_nobody_steps_onto_a_wall_of_hers_off_the_roof_of_a_mates_keep():
    """From there one gets onto any wall beside it, however high. Merlons keep them off."""
    keep, more = (1, MATE, KEEP, (27, 8)), {"foe": (30, 0), "gate": None, "team": {HER, MATE}}
    m, found = plan(tongue(9, q=(26, 0, 34, 17)), 26, before=[keep], **more)
    assert {(26, 14), (34, 14)} <= places(merlons(found))
    assert found.climbs(without_merlons(found))
    assert not found.leaks(dug(found)) and not found.climbs(dug(found))


def test_onto_the_roof_of_a_gate_without_a_bridge_no_assassin_gets():
    """It stands right in the low wall. Only the merlon on either side of it keeps him off."""
    _, found = plan(land(letter="h", D=(30, 30)))
    gate, told = found.gate, set(map(cell, found.climbs(without_merlons(found))))
    assert not gate.bridge and told == gate.block((0, 1), (-2, 2))
    assert merlons(found) == {gate.at(0, -3), gate.at(0, 3)} and not found.climbs(dug(found))


def test_off_a_gatehouse_no_assassin_climbs_down_to_the_ground():
    """Up there he goes where everybody does, onto the walls beside it. source: 0x00498400, it asks for the number"""
    m, gate = gatehouse(**ALONG)
    on_foot, he = ring.walk(m), ring.climb(m)
    assert all(he(c) == on_foot(c) for c in gate.house())
    assert any(m.logic[n] & ways.WALL and not m.number[n] for c in gate.house() for n in he(c))


def test_along_the_top_of_an_old_wall_an_assassin_walks_past_the_moat():
    m, found = plan(tongue(5, W=(30, 0, 30, 17)), 26, foe=(30, 0), gate=None)
    (row,), told = {y for _, y in new(found, m)}, places(map(cell, found.climbs(dug(found))))
    assert told == {(x, y) for x in (29, 31) for y in range(row + 4, 18)} | {(30, 18)}


def test_the_roof_of_a_gate_outside_the_ring_is_no_way_in():
    """It is a mate's and stands right before her wall."""
    _, found = plan(meadow(), team={HER, MATE})
    north = min(y for _, y in places(found.line))
    m = ring.laid(dug(found), gate=ring.Gate(spot(22, north - 5), 0, False))
    m.owner[max(m.stands)] = MATE
    roof = cell(spot(22, north - 3))
    assert m.owner[m.number[roof]] == MATE and roof in ring.flood(ring.climb(m), found.beyond)
    assert not found.climbs(m)


# ---- merlons


HIGH = {"lumps": "##~~hhhhhhhh####cc~~ss", "most": 9}  # land on which few moats can be dug


@pytest.mark.parametrize(
    ("seed", "lumps"),
    [
        *((seed, HIGH) for seed in (0, 4, 5, 6, 13, 17, 31, 37, 54)),
        *((seed, {}) for seed in (1, 32)),
    ],
    ids=lambda value: value if isinstance(value, int) else "high" if value else "low",
)
def test_wherever_merlons_are_planned_the_game_lays_them(seed, lumps):
    """Look by look, until the plan asks for nothing more; the first wall does not wait for the second one. Each crenel
    bears one then and is as high as planned, nobody gets in, not even an assassin over the steps that stayed when a
    merlon came later, and her people get out by the gate."""
    m, found = plan(coast(seed, **lumps), 11, foe=(29, 29), house=((14, 12, 3),), room=3)
    m = finished(m, found, ("wall", "gate", "bridge", "moat"))
    assert all(m.logic[c] & ways.MERLON for c in merlons(found) & found.line.keys())
    m = moated(finished(m, found), found)
    assert merlons(found) and all(m.logic[c] & ways.MERLON for c in merlons(found))
    assert all(m.height[c] == found.done.height[c] for c in merlons(found))
    step, known = ring.walk(m), ring.loose(m)
    assert all(set(step(c)) <= set(known(c)) for c in ring.square((LEFT, TOP), 31))
    assert not found.climbs(m) and not found.leaks(m)
    if found.gate:
        out = reached(open_gate(m, found.gate), spot(15, 15))
        assert not out.isdisjoint(found.beyond)


def test_between_a_gate_and_a_rock_the_gatehouse_holds_the_crenel():
    """One tile is left on either side of the gate, and beside it no wall."""
    gate = ring.Gate(spot(30, 10), 0, False)
    m, found = plan(tongue(7, "#"), 26, foe=(30, 0), gate=gate)
    kinds = [(part.kind, part.mapper) for part in found.parts(m)]
    assert kinds == [("gate", 144), ("wall", 26), ("wall", 26)]
    assert places(merlons(found)) == {(27, 10), (33, 10)} == places(found.line)
    assert not found.climbs(dug(found)) and found.climbs(without_merlons(found))


def test_no_wall_that_holds_a_crenel_shuts_her_people_in():
    """Right behind the gate a rock leaves a lane one tile wide to the rest of her land."""
    gate = ring.Gate(spot(30, 10), 0, False)
    lane = {"#1": (27, 16, 32, 16), "#2": (27, 11, 27, 15)}
    _, found = plan(tongue(7, "#", **lane), 26, foe=(30, 0), gate=gate)
    assert not reached(open_gate(dug(found), gate), spot(30, 30)).isdisjoint(found.beyond)


def test_no_wall_that_holds_a_crenel_shuts_the_way_to_an_older_gate_of_hers():
    """It is her only way out, and the ground right behind the crenel the only way to it."""
    lane = {"#1": (27, 16, 32, 17), "#2": (27, 11, 27, 15), "W": (32, 16)}
    drawing, older = tongue(7, "#", **lane), (1, HER, GATE, (28, 10))
    _, found = plan(drawing, 26, foe=(30, 0), gate=None, before=[older])
    assert not reached(ring.opened(dug(found)), spot(30, 30)).isdisjoint(found.beyond)


PASSES = {  # land shut in by rocks, two passes one tile wide, and between these a chamber: one gets into it past either
    ".m": (18, 11, 42, 42),
    ".n": (24, 0, 24, 10),
    ".o": (36, 0, 36, 10),
    "#1": (24, 12, 24, 20),
    "#2": (36, 12, 36, 20),
    "#3": (25, 20, 35, 20),
    "D": (30, 30),
}


def test_a_wall_that_holds_a_crenel_shuts_nothing_off_from_her_people():
    """In each pass there is to be a crenel, with nothing beside it to hold it. Behind the first comes a wall that does;
    behind the second one, too, it would shut off the chamber and the house in it. So that stays plain."""
    m, found = plan(
        land(61, "#", **PASSES), foe=(30, 0), gate=None, house=((28, 25, 4), (28, 13, 4))
    )
    walls = {(*places(tiles(part)), part.mapper) for part in found.parts(m) if part.kind == "wall"}
    assert walls == {((24, 10), 26), ((24, 11), 25), ((36, 10), 46)}
    assert cell(spot(30, 12)) in reached(dug(found), spot(30, 30))
    assert places(map(cell, found.climbs(dug(found)))) == {(36, 11)}


SLANTED = {
    ".3": (34, 10, 34, 17)
}  # the wall of a tongue of 7 begins with such a step east of a gate at (30, 10)
STANDS = (1, HER, GATE, (28, 10))  # one that stands there already


def test_no_wall_that_holds_a_crenel_stands_before_the_door_of_a_house():
    """It may lie on any side of it. So where a house stands right behind the pass, that stays plain."""
    houses = ((28, 25, 4), (25, 12, 4))
    _, found = plan(land(61, "#", **PASSES), foe=(30, 0), gate=None, house=houses)
    assert (24, 11) not in places(found.line)
    assert found.line[cell(spot(24, 10))][0] == ring.WALL
    assert places(map(cell, found.climbs(dug(found)))) == {(24, 11)}


@pytest.mark.parametrize("out", [0, 2, 4, 6])
def test_no_wall_that_holds_a_crenel_stands_in_the_water_beside_a_bridge(out):
    """A marsh begins there right behind the wall, and between rocks nothing holds the crenels that keep him out of it."""
    fronts = {0: (30, 10), 2: (50, 30), 4: (30, 50), 6: (10, 30)}
    foes = {0: (30, 0), 2: (60, 30), 4: (30, 60), 6: (0, 30)}
    gate = ring.Gate(spot(*fronts[out]), out, True)
    drawing = tongue(7, "#", out, **{".3": (34, 9), "s": (34, 10, 34, 17)})
    m, found = plan(drawing, 26, foe=foes[out], gate=gate)
    assert merlons(found) and gate.beside().isdisjoint(found.line)
    assert not found.climbs(moated(finished(m, found), found))


@pytest.mark.parametrize(
    ("ground", "holds"),
    [(SLANTED, (33, 10)), ({"#3": (33, 0, 33, 8), "s": (33, 10, 33, 17)}, (32, 9))],
    ids=["beside it", "before it"],
)
def test_right_at_a_gate_without_a_bridge_a_wall_may_hold_the_crenel(ground, holds):
    """The wall begins with a slanted step there. Before the gate that takes one of five tiles; the way leads over the
    middle one."""
    gate = ring.Gate(spot(30, 10), 0, False)
    m, found = plan(tongue(7, "#", **ground), 26, foe=(30, 0), gate=gate)
    assert {(27, 10), (33, 9), holds} == places(found.line)
    assert {(27, 10), (33, 9)} <= places(merlons(found))
    m = finished(m, found)
    assert not found.climbs(moated(m, found))
    assert not reached(open_gate(m, gate), spot(30, 30)).isdisjoint(found.beyond)


def test_no_wall_that_holds_a_crenel_stands_right_at_an_older_gate_of_hers():
    """Its way may lead out on any side of it. So a tile that nothing else holds stays plain there."""
    drawing = tongue(7, "#", **{"#3": (33, 0, 33, 8), **SLANTED})
    _, found = plan(drawing, 26, foe=(30, 0), gate=None, before=[STANDS])
    assert places(found.line) == {(27, 14), (33, 9)}
    assert found.line[cell(spot(33, 9))][0] == ring.WALL


def test_planned_anew_when_its_gate_stands_the_wall_beside_it_is_the_same():
    gate, drawing = ring.Gate(spot(30, 10), 0, False), tongue(7, "#", **SLANTED)
    _, first = plan(drawing, 26, foe=(30, 0), gate=gate)
    _, again = plan(drawing, 26, foe=(30, 0), gate=gate, before=[STANDS])
    assert again.line == first.line


def test_the_wall_that_holds_a_crenel_comes_as_early_as_that():
    """The enemy comes from the north; to the pass in the south he walks all around."""
    south = {".s": (30, 43, 30, 60), **frame(".", 0, 60)}
    drawing = land(61, "#", **PASSES, **south)
    m, found = plan(drawing, foe=(30, 0), gate=None, house=((28, 25, 4), (28, 13, 4)))
    rows = [y for part in found.parts(m) if part.kind == "wall" for _, y in places(tiles(part))]
    assert sorted(rows[:3]) == [10, 10, 11] and rows[3:] and min(rows[3:]) > 40


@pytest.mark.parametrize("never", ["a tree has grown there", "the game refuses it for good"])
def test_a_crenel_waits_for_no_wall_that_never_comes(never):
    """In the pass one tile wide nothing else could hold it: so a plain wall comes in its place."""
    m, found = plan(
        land(61, "#", **PASSES), foe=(30, 0), gate=None, house=((28, 25, 4), (28, 13, 4))
    )
    behind, there = spot(24, 11), cell(spot(24, 10))
    assert found.line[there][0] == ring.CRENEL and found.line[cell(behind)][0] == ring.HIGH_WALL
    if never.startswith("a tree"):
        lay(m, {behind: GROUND["t"]})
    else:
        found.line.pop(cell(behind))
    m = finished(m, found)
    assert not found.parts(m) and m.logic[there] & ways.WALL and not m.logic[there] & ways.MERLON


def test_of_two_that_wait_for_ever_the_crenel_that_has_a_hold_comes_first():
    """Both were to be as high as a wall beside them, and that never comes. The other one, laid first, would have to be a
    plain wall."""
    m, found = plan(meadow(), gate=None)
    low, one, other, never = (cell(spot(x, 50)) for x in range(20, 24))
    walls = {low: ring.WALL, one: ring.CRENEL, other: ring.CRENEL}
    found.done = ring.laid(m, {**walls, never: ring.HIGH_WALL})
    found.line = {c: (which, m.height[c] + ring.TALL[which]) for c, which in walls.items()}
    found.second, found.worth = {}, dict.fromkeys(walls, 1)
    m = ring.laid(m, {low: ring.WALL})
    assert [(part.mapper, part.start) for part in found.parts(m)] == [(26, tile_of(one))]
    m = finished(m, found)
    assert m.logic[one] & m.logic[other] & ways.MERLON


def test_where_a_tree_of_the_line_is_felled_a_crenel_comes():
    """It is as good as a wall while it stands. Whoever gets over the gap it leaves gets over no merlon."""
    m, found = plan(tongue(5, t=(30, 14)), 26, foe=(30, 0), gate=None)
    tree = cell(spot(30, 14))
    m = finished(m, found)
    assert {(x, 14) for x in range(28, 33)} == places(found.line) and not m.logic[tree] & ways.WALL
    lay(m, {spot(30, 14): GROUND["."]})
    assert [(part.mapper, part.start) for part in found.parts(m)] == [(26, spot(30, 14))]
    m = finished(m, found)
    assert m.logic[tree] & ways.MERLON and not found.climbs(moated(m, found))


@pytest.mark.parametrize("seed", [11, 122])
def test_where_a_tree_is_felled_that_no_wall_stands_straight_beside_a_plain_wall_comes_at_once(
    seed,
):
    """A crenel would wait there until all the rest stands. Another tree of the line beside it holds none either."""
    drawing = coast(seed, lumps="##~~tttt####tttt##")
    m, found = plan(drawing, 12, foe=(29, 29), house=(), gate=None)
    wood = {c for c in found.line if m.logic[c] & ways.TREE}
    walls = found.line.keys() - wood
    alone = [c for c in wood if walls.isdisjoint(c + off for off in ring.STRAIGHT)]
    assert alone
    for tree in alone:
        felled = ring.laid(m)
        lay(felled, {tile_of(tree): GROUND["."]})
        plain = [tiles(part) for part in found.parts(felled) if part.mapper == 46]
        assert tree in chain.from_iterable(plain)


@pytest.mark.parametrize(
    ("house", "gate"),
    [(((28, 25, 4), (28, 12, 4)), None), (None, "far")],
    ids=["with crenels", "with a gate"],
)
def test_the_price_names_all_that_is_still_to_be_paid(house, gate):
    """What `parts` asks for is less as long as crenels wait for others."""
    m, found = plan(meadow(), gate=gate, **({"house": house} if house else {}))
    told, paid = found.price(m), [0, 0]
    assert (gate is None) == (told != tuple(sum(p[k] for p in found.parts(m)) for k in (6, 7)))
    while due := found.parts(m):
        paid = [
            so_far + sum(part[k] for part in due) for so_far, k in zip(paid, (6, 7), strict=True)
        ]
        m = ordered(m, found)
    assert tuple(paid) == told and found.price(m) == (0, 0)


@pytest.mark.parametrize(("stands", "price"), [("gate", (0, 10)), ("bridge", (10, 0))])
def test_of_a_gate_and_its_bridge_only_the_one_that_is_missing_is_paid(stands, price):
    m, found = plan(meadow())
    there = [one for one in found.gate.buildings() if one[1] == stands]
    m = finished(m, found, ("wall", "second"))
    m = ring.laid(m, gate=SimpleNamespace(buildings=lambda: there, water=set))
    assert found.price(m) == price


NEAR = (
    (28, 25, 4),
    (28, 12, 4),
)  # her house, and one so near to the edge of her reach that no moat fits before it


def test_two_crenels_never_wait_for_each_other(monkeypatch):
    """The line is two tiles between rocks and water. Behind the one he gets down at once, so it is to be a crenel, held
    by the other; and off that one he steps onto a second wall on which no crenel can be. Then both are to be crenels,
    and a third tile of wall has to hold them."""
    slope = {
        letter: (0x20000000, high) for letter, high in zip("lnop", (40, 32, 24, 16), strict=True)
    }
    for letter, ground in {"k": (0x20000, 40), **slope}.items():
        monkeypatch.setitem(GROUND, letter, ground)
    west = {"k": (29, 0, 30, 10), "l": (29, 11), "n": (29, 12), "o": (29, 13), "p": (29, 14)}
    east = {"s1": (29, 15, 29, 17), "q": (31, 11), "s2": (31, 12, 31, 17)}
    m, found = plan(
        land(61, "~", **{".": (18, 18, 42, 42)}, **west, **east, D=(30, 30)),
        26,
        foe=(30, 0),
        gate=None,
        same=True,
    )
    assert {(29, 10), (30, 10)} <= places(merlons(found)) and places(found.second) == {(31, 11)}
    m = finished(m, found)
    assert {c for c in found.line if m.logic[c] & ring.ways.MERLON} == merlons(found)
    assert not found.climbs(m)


def test_a_long_row_of_merlons_comes_up_look_by_look():
    """The middle one of three gets none, so some wait until those beside them bear theirs. Until then no part says that
    nobody gets in."""
    m, found = plan(meadow(), house=NEAR, gate=None)
    told = []
    while due := found.parts(m):
        told.append(due[-1].later)
        m = ordered(m, found)
    assert len(told) > 1 and told[-1] is None and None not in told[:-1]
    assert all(m.logic[c] & ways.MERLON for c in merlons(found))


def test_after_a_siege_the_merlons_come_up_again():
    """Two that stood side by side in the row fell: the one that would shut in the other waits until that bears its own."""
    m, found = plan(meadow(), house=NEAR, gate=None)
    row = sorted(places(merlons(found)))
    pairs = [
        (a, b) for a, b in zip(row, row[1:], strict=False) if a[1] == b[1] and b[0] - a[0] == 1
    ]
    assert len(pairs) > 3
    for pair in pairs:
        there = ring.laid(standing(found))
        lay(there, {spot(*fallen): GROUND["."] for fallen in pair})
        there = ordered(ordered(there, found), found)
        assert not found.parts(there) and not found.climbs(moated(there, found)), pair


def test_beside_a_gate_that_stands_the_crenel_comes_after_the_wall_that_holds_it():
    """The enemy is sooner at the crenel than at that wall."""
    gate = ring.Gate(spot(30, 10), 0, False)
    _, found = plan(land(61, "h", D=(30, 30)), foe=(58, 0), gate=gate)
    m = ring.laid(standing(found))
    beside = [spot(x, 10) for x in (*range(20, 28), *range(33, 41))]
    lay(m, dict.fromkeys(beside, GROUND["h"]))
    assert {(27, 10), (33, 10)} <= places(merlons(found))
    assert not found.parts(ordered(m, found))


def test_a_crenel_of_the_second_wall_comes_in_the_same_look_as_the_wall_that_holds_it():
    m, found = plan(coast(26, **HIGH), 11, foe=(29, 29), house=((14, 12, 3),), room=3)
    row = {
        (part.mapper, *places(tiles(part)))
        for part in found.parts(m)
        if part.kind == "second" and part.mapper == 26
    }
    assert row == {(26, *places([c])) for c in merlons(found) - found.line.keys()} != set()


def test_the_second_wall_promises_nothing_while_a_crenel_of_the_first_one_waits():
    """`later` of a part: how far the nearest enemy walks then; None that nobody gets in any more."""
    m, found = plan(meadow(h=(0, 40, 60, 60)), house=NEAR, gate=None)
    told = {part.later for part in found.parts(m) if part.kind == "second"}
    assert len(told) == 1 and None not in told and max(told) < ring.MANY
    m, found = plan(tongue(5, q=(28, 0, 32, 17)), 26, foe=(30, 0), gate=None)
    assert {part.later for part in found.parts(m) if part.kind == "second"} == {None}


def test_a_crenel_is_an_order_of_its_own():
    """source: validateWallBuildPath 0x005029D0 - a drag of them is refused unless each stands beside a wall before; the
    price 0x0041C190"""
    m, found = plan(meadow(), house=NEAR, gate=None)
    orders = [part for part in found.parts(m) if part.mapper == 26]
    assert orders and {(part.kind, part.turn, part.tiles, part.stone) for part in orders} == {
        ("wall", 0, 1, 0.5)
    }
    assert all(part.start == part.end for part in orders)


def test_where_the_game_lays_no_crenel_an_assassin_gets_in_over_that_one_tile():
    """It stands between two trees, and behind it is her house."""
    _, found = plan(meadow(t1=(29, 10), t2=(31, 10)), house=NEAR, gate=None)
    assert found.climbs(dug(found)) == [spot(30, 11)] and not found.leaks(dug(found))


def test_of_a_row_for_which_there_is_no_hold_one_tile_stays_plain():
    """Marsh lies before the wall and behind it."""
    drawing = tongue(5, s1=(28, 0, 32, 9), s2=(18, 11, 42, 20))
    m, found = plan(drawing, 26, foe=(30, 0), gate=None, house=((28, 29, 4),), room=5)
    assert len(merlons(found)) == 4 and len(found.climbs(dug(found))) == 1


@pytest.mark.parametrize("height", [76, 106], ids=["beside a low wall", "beside a high one"])
def test_an_old_crenel_is_as_good_as_a_new_one_and_built_again_as_one(height, monkeypatch):
    """source: 0x004F8900 with placeWalls 0x00502F30 - it is eight higher than what stands beside it"""
    monkeypatch.setitem(GROUND, "C", (0x410300 if height == 76 else 0x400300, height))
    m, found = plan(tongue(5, C=(28, 14, 32, 14)), 26, foe=(30, 0), gate=None)
    row = {cell(spot(x, 14)) for x in range(28, 33)}
    assert row <= merlons(found) and not found.parts(m) and not found.climbs(found.built)
    assert max(found.worth[c] for c in row) < ring.MANY
    lay(
        m,
        {
            spot(28, 14): GROUND["."],
            spot(32, 14): (0x410300 if height == 76 else 0x400300, height - 1),
        },
    )
    assert {(*places(tiles(part)), part.mapper) for part in found.parts(m)} == {
        ((28, 14), 26),
        ((32, 14), 26),
    }


def test_where_a_plain_wall_stands_no_crenel_is_asked_for():
    """The game lays none over it, however often it is told to."""
    _, found = plan(land(letter="h", D=(30, 30)))
    assert merlons(found) and not found.parts(without_merlons(found))


# ---- the moat


@pytest.mark.parametrize(
    ("out", "step", "house"),
    [(0, (0, 1), (28, 25)), (2, (-1, 0), (32, 28)), (4, (0, -1), (29, 32)), (6, (1, 0), (25, 29))],
)
def test_the_moat_lies_right_behind_the_wall_three_tiles_wide(out, step, house):
    m, found = plan(tongue(5, out=out), 26, foe=(1, 1), gate=None, house=((*house, 4),))
    behind = {(x + n * step[0], y + n * step[1]) for x, y in new(found, m) for n in (1, 2, 3)}
    assert len(behind) == 15 and places(found.strip) == behind


def test_where_no_moat_can_be_dug_a_high_wall_stands_behind_the_low_one():
    m, found = plan(tongue(5, q=(28, 0, 32, 17)), 26, foe=(30, 0), gate=None)
    y = max(y for _, y in new(found, m))
    assert new(found, m, "second") == {(x, y + 1) for x in range(28, 33)} and not found.holes
    assert found.strip.isdisjoint(found.second)
    assert {part.mapper for part in found.parts(m) if part.kind == "second"} == {ring.HIGH_WALL}


def test_the_moat_leaves_a_way_to_all_that_is_hers():
    """Her second house stands at the end of a lane three tiles wide, and the wall can be no farther out."""
    house = (28, 25, 4), (21, 20, 1)
    m, found = plan(meadow(**{"#": (0, 22, 40, 22)}), 12, house=house, gate=None)
    assert cell(spot(21, 20)) in reached(dug(found), spot(30, 30))
    assert {(x, 19) for x in range(23, 42)} <= places(found.strip)


FAR_CORNER = (28, 25, 4), (47, 47, 2)  # her house, and one in the south-east where her reach ends


@pytest.mark.parametrize("bridge", [True, False])
def test_right_behind_the_gate_no_moat_is_dug(bridge):
    """Though the other side of the ring runs close behind it."""
    gate = ring.Gate(spot(14, 21 if bridge else 26), 0, bridge)
    _, found = plan(meadow(), 24, foe=(2, 2), house=((28, 28, 4),), room=1, gate=gate)
    behind, next_ = (gate.block((gate.depth + n,), ring.ACROSS) for n in (0, 1))
    assert found.strip.isdisjoint(behind) and next_ & found.strip


def test_the_way_the_moat_leaves_leads_behind_its_first_row():
    """A lake leaves two tiles between itself and the wall, and over them one gets to her second house."""
    drawing = meadow(**{"~": (0, 36, 47, 45)})
    _, found = plan(drawing, room=3, house=FAR_CORNER, gate=None)
    assert cell(spot(47, 46)) in reached(dug(found), spot(30, 30))
    assert not [tile for tile in found.holes if TOP + 36 <= tile[1] <= TOP + 45]


@pytest.mark.parametrize(
    "ground",
    [{"~": (0, 36, 48, 45), "q": (49, 36, 49, 45)}, {"q": (46, 37, 49, 43), "W": (0, 40, 48, 40)}],
    ids=["beside a lake", "past the end of an old wall"],
)
def test_the_second_wall_leaves_a_way_to_all_that_is_hers(ground):
    """One tile is left between it and the ring, on stone where no moat can be dug. Past the end of the old wall one
    goes slanted, and not between two walls."""
    _, found = plan(meadow(**ground), room=3, house=FAR_CORNER, gate=None)
    assert cell(spot(47, 46)) in reached(dug(found), spot(30, 30))


@pytest.mark.parametrize("east", [True, False], ids=["east", "west"])
@pytest.mark.parametrize("south", [True, False], ids=["south", "north"])
def test_the_way_past_the_end_of_an_old_wall_leads_slanted_through_the_second_one(south, east):
    """In each of the four corners of her land."""

    def there(x, y, side=1):
        return x if east else 61 - side - x, y if south else 61 - side - y

    drawing = meadow(q=(46, 37, 49, 43), W=(0, 40, 48, 40))
    drawing = [line if east else line[::-1] for line in drawing][:: 1 if south else -1]
    house = tuple((*there(*corner, side), side) for *corner, side in FAR_CORNER)
    _, found = plan(drawing, room=3, house=house, gate=None)
    assert cell(spot(*there(47, 46))) in reached(dug(found), spot(30, 30))


def test_the_second_wall_stands_beside_an_old_one_that_leads_out_of_her_land():
    """On foot nobody gets onto the old one, though an assassin does, farther out than she may build. Merlons keep him
    off the second one, but for those that come later than their crenel: from a top as high as that he may still step
    onto it."""
    _, found = plan(meadow(q=(0, 36, 60, 44), W=(0, 40, 26, 40)), gate=None)
    assert {(x, 39) for x in range(19, 27)} <= places(found.second)
    told = places(map(cell, found.climbs(dug(found))))
    assert not found.leaks(dug(found)) and all(y == 39 and x % 2 for x, y in told)
    assert told < places(map(cell, found.climbs(without_merlons(found))))


def test_nobody_steps_onto_the_second_wall_from_a_cliff_outside(monkeypatch):
    """The land beside the tongue lies as high as its top."""
    monkeypatch.setitem(GROUND, "k", (0x8000, 98))
    _, found = plan(tongue(5, k=(27, 0, 27, 17), **STONY), 26, foe=(30, 0), gate=None)
    (row,) = {y for _, y in places(found.second)}
    assert {x for x, _ in places(found.second)} == {28, 29, 30, 31, 32} and not found.holes
    assert places(merlons(found)) == {(28, row)} and not found.climbs(dug(found))
    # an assassin would get down behind a plain wall, people on foot do not
    plain = without_merlons(found)
    assert found.climbs(plain) == [spot(28, row)] and not found.leaks(plain)


def test_who_stands_on_a_crenel_whose_merlon_came_late_is_not_inside_yet(monkeypatch):
    """A column farther east the same crenel is one of those. From the cliff one may still step onto it, but on foot
    nobody gets down behind it - unless the land rises to the top of this wall two tiles farther on."""
    monkeypatch.setitem(GROUND, "k", (0x8000, 98))
    monkeypatch.setitem(globals(), "LEFT", LEFT + 1)
    _, found = plan(tongue(5, k=(27, 0, 27, 17), **STONY), 26, foe=(30, 0), gate=None)
    m, (late,) = dug(found), merlons(found)
    assert late in found.second and not found.leaks(m)
    assert found.climbs(m) == [tile_of(late)], "an assassin gets down"
    x, y = tile_of(late)
    lay(m, {(x + 2, y + n): (0x8000, 106 - 16 * n) for n in range(1, 7)})
    assert found.leaks(m) == [(x - 1, y - 1), (x - 1, y), (x - 1, y + 1)]


def test_a_tile_of_the_second_wall_onto_which_one_steps_is_left_out_where_no_merlon_can_be(
    monkeypatch,
):
    """Rock and marsh lie around it, and marsh on the cliff beside it: no wall can stand there that would hold one."""
    monkeypatch.setitem(GROUND, "k", (0x20000000, 98))
    edge = {
        "k": (30, 0, 30, 17),
        "#1": (31, 0, 32, 17),
        "#2": (29, 10),
        "s1": (28, 11),
        "s2": (29, 12),
    }
    _, found = plan(tongue(5, **STONY, **edge), 26, foe=(28, 0), gate=None, same=True)
    assert not found.second and (29, 11) in places(map(cell, found.holes))
    assert not found.leaks(dug(found)) and not found.climbs(dug(found))


def test_where_her_people_get_past_the_moat_over_stone_none_of_it_is_left_out():
    """Her second house stands at the end of a lane three tiles wide, and stone lies in the middle of that."""
    house = (28, 25, 4), (21, 20, 1)
    stone = {"q1": (0, 20, 37, 20), "q2": (37, 21)}
    _, found = plan(meadow(**{"#": (0, 22, 36, 22)}, **stone), 12, house=house, gate=None)
    assert cell(spot(21, 20)) in reached(dug(found), spot(30, 30))
    assert {(x, y) for x in range(24, 37) for y in (19, 21)} <= places(found.strip)


def test_where_neither_a_moat_nor_a_second_wall_can_be_is_told():
    drawing = tongue(5, s1=(28, 0, 32, 9), s2=(18, 11, 42, 20))
    m, found = plan(drawing, 26, foe=(30, 0), gate=None, house=((28, 29, 4),), room=5)
    assert {y for _, y in new(found, m)} == {10}
    assert found.holes == [spot(x, 11) for x in range(27, 34)]


def test_a_tile_behind_the_wall_is_no_hole_while_a_tree_stands_on_it():
    """Her second house stands so near to the edge of her reach that the wall runs right past it."""
    house = (28, 25, 4), (28, 12, 4)
    _, found = plan(meadow(t=(30, 11)), house=house, gate=None)
    assert {x for x, y in places(map(cell, found.holes)) if y == 11} == {27, 28, 29, 31, 32}


def brushed(m, strokes):
    """The strokes of the moat brush as the game takes them: three by three tiles, where a moat can be, 0 to mark and 1
    to take back. Each of them changes something, and none has its middle on the border of the map: that one it refuses.
    source: ClickSetTerrain 0x004813C0, tried in the game on 26.12.2026"""
    for tile, back in strokes:
        assert not m.logic[cell(tile)] & ways.BORDER
        under = [cell(tile) + off for off in ring.AROUND if ring.digs(m, cell(tile) + off)]
        assert back in (0, 1) and any(bool(m.logic[c] & ring.PLANNED) == back for c in under)
        for c in under:
            m.logic[c] = m.logic[c] & ~ring.PLANNED if back else m.logic[c] | ring.PLANNED


def marked(m):
    return {c for c in range(ring.CELLS) if m.logic[c] & ring.PLANNED}


def undug(found, m):
    return {c for c in found.strip if ring.digs(m, c)}


def dig_out(m, cells):
    lay(m, dict.fromkeys(map(tile_of, cells), GROUND["m"]))


@pytest.mark.parametrize("seed", range(8))
def test_mark_by_mark_all_of_the_moat_is_dug_that_her_people_get_to(seed):
    _, found = plan(coast(seed), 11, foe=(30, 30), house=((14, 12, 3),), room=3)
    m, rng = standing(found), random.Random(seed)
    beyond = undug(found, m) - reached(m, spot(15, 15))
    brushed(m, found.dig(m, 6))
    while marked(m):
        dig_out(m, rng.sample(sorted(marked(m)), len(marked(m)) // 2 + 1))
        brushed(m, found.dig(m, 6))
    assert undug(found, m) == beyond


def test_they_wade_through_what_is_dug_to_what_is_not():
    """Dug is all but the tiles right behind the wall: from the land inside there is water before each of them."""
    _, found = usual()
    m = standing(found)
    outer = undug(found, m) & ring.around(found.line, 1)
    dig_out(m, undug(found, m) - outer)
    assert outer.isdisjoint(reached(m, spot(15, 15)))
    brushed(m, found.dig(m))
    assert marked(m) == outer


def bare():
    """A ring on which nothing is dug yet, and the map with its walls, its gate and its bridge."""
    m, found = usual()
    return ring.laid(m, {c: w for c, (w, _) in found.line.items()}, gate=found.gate), found


def test_they_dig_beside_the_bridge_first_then_a_row_right_behind_the_wall_then_the_rest():
    m, found = bare()
    whole = undug(found, m)
    beside = whole & found.gate.beside()
    row = whole & ring.around(found.line, 1) - beside
    for due in beside, row, whole - beside - row:
        brushed(m, found.dig(m, 5))
        assert due and marked(m) == due
        dig_out(m, due)
    assert not found.dig(m, 5)


def test_a_ring_without_a_gate_is_dug_from_its_first_row_on():
    _, found = plan(meadow(), gate=None)
    m = standing(found)
    brushed(m, found.dig(m, 5))
    assert marked(m) == undug(found, m) & ring.around(found.line, 1)


def test_what_the_part_of_the_moat_names_closes_the_ring():
    m, found = bare()
    (part,) = (part for part in found.parts(m) if part.kind == "moat")
    brushed(m, found.dig(m))
    assert found.leaks(m) and len(marked(m)) == part.tiles
    dig_out(m, marked(m))
    assert not found.leaks(m)


@pytest.mark.parametrize(("men", "more"), [(9, False), (10, True)])
def test_the_next_is_marked_when_what_is_left_keeps_fewer_busy(men, more):
    """source: 0x005111D0 - five dig at one tile, a sixth finds none"""
    m, found = bare()
    *done, one, other = sorted(undug(found, m) & found.gate.beside())
    dig_out(m, done)
    brushed(m, found.dig(m, men))
    assert (marked(m) == {one, other}) is not more


def test_tiles_that_no_stroke_fits_do_not_hold_up_the_digging():
    """Every other tile of a row: but at its two ends a stroke marks those between them, too, and none takes back
    these alone. Two tiles keep ten busy."""
    _, found = plan(meadow())
    m = standing(found)
    found.first = {cell(spot(x, 40)) for x in range(22, 35, 2)}
    assert found.first <= undug(found, m)
    brushed(m, found.dig(m, 10))
    assert marked(m) == undug(found, m)


def test_they_dig_beyond_an_old_gate_of_hers_while_it_is_open():
    _, found, _ = around_an_old_wall()

    def beyond(m):
        brushed(m, found.dig(m))
        return {(x, y) for x, y in places(marked(m)) if y > 40}

    shut = ring.laid(found.built, shut=found.shut(found.built))
    assert not beyond(shut) and beyond(found.built)


@pytest.mark.parametrize("seed", range(8))
def test_the_strokes_of_the_brush_mark_what_is_wanted_and_nothing_else(seed):
    """Where some of it is marked already, and where other tiles are that must not be dug."""
    _, found = plan(coast(seed), 11, foe=(30, 30), house=((14, 12, 3),), room=3)
    m, rng = standing(found), random.Random(seed)
    due = sorted(undug(found, m))
    for c in rng.sample(due, len(due) // 3):
        m.logic[c] |= ring.PLANNED
    middle = tile_of(rng.choice(due))
    wanted = {c for c in due if ways.apart(tile_of(c), middle) <= 6}
    strokes, none = ring.brushes(m, wanted, found.strip)
    brushed(m, strokes)
    assert marked(m) == wanted and not none


@pytest.mark.parametrize("seed", range(8))
def test_the_brush_names_the_tiles_it_cannot_mark_without_others(seed):
    """Wanted is every other tile at random: a stroke three tiles wide takes back some of those, too."""
    _, found = usual()
    m, rng = standing(found), random.Random(seed)
    due = sorted(undug(found, m))
    for c in rng.sample(due, len(due) // 3):
        m.logic[c] |= ring.PLANNED
    wanted = set(rng.sample(due, len(due) // 2))
    strokes, none = ring.brushes(m, wanted, found.strip)
    brushed(m, strokes)
    assert none and marked(m) == wanted - none


def test_beside_the_border_of_the_map_the_middle_of_a_stroke_lies_off_it():
    m, _ = board(land(e=(10, 0, 50, 10)))
    row = {cell(spot(x, 11)) for x in range(20, 31)}
    strokes, none = ring.brushes(m, row)
    brushed(m, strokes)
    assert marked(m) == row and not none
    strokes, _ = ring.brushes(m, set(), row)
    brushed(m, strokes)
    assert not marked(m)


def in_a_row(*columns):
    """A ring that stands, with marks on these tiles only, all of them right behind its southern wall."""
    _, found = usual()
    m = standing(found)
    for x in columns:
        assert cell(spot(x, 40)) in undug(found, m)
        m.logic[cell(spot(x, 40))] |= ring.PLANNED
    return found, m


def sent(orders):
    """Orders to dig in the row of `in_a_row`: {who: the column of the tile he is to dig}."""
    assert all(y - TOP == 40 for _, y in orders)
    return {who: x - LEFT for (x, _), whos in orders.items() for who in whos}


def test_everybody_gets_as_many_marked_tiles_of_his_own_as_there_are_for_each():
    found, m = in_a_row(*range(22, 34))
    west, east = spot(20, 38), spot(36, 38)
    assert sent(found.orders(m, {1: west, 2: west, 3: west})) == {1: 22, 2: 26, 3: 30}
    assert sent(found.orders(m, {1: west, 2: east})) == {1: 22, 2: 33}


def test_the_tiles_of_those_who_dig_already_are_not_given_to_others():
    found, m = in_a_row(*range(22, 34))
    west = spot(20, 38)
    assert sent(found.orders(m, {1: west}, [spot(22, 40)])) == {1: 28}
    assert sent(found.orders(m, {1: west, 2: west}, [spot(30, 39)])) == {1: 22, 2: 26}


def test_when_there_are_more_people_than_tiles_each_tile_gets_as_many():
    found, m = in_a_row(24, 30)
    west = spot(20, 38)
    assert sent(found.orders(m, dict.fromkeys(range(5), west))) == {
        0: 24,
        1: 30,
        2: 24,
        3: 30,
        4: 24,
    }


def test_no_more_are_sent_than_find_something_to_dig():
    """source: 0x005111D0 - five dig at one tile, a sixth finds none; the farther ones are free for something else"""
    found, m = in_a_row(24)
    idle = {who: spot(34 - who, 38) for who in range(8)}
    for busy, named in ((0, 5), (3, 2), (4, 1), (5, 0), (6, 0)):
        orders = found.orders(m, idle, [spot(23, 40)] * busy)
        assert sorted(sent(orders)) == [*range(8 - named, 8)], busy


def test_nobody_is_sent_to_a_marked_tile_on_which_a_tree_has_grown():
    """source: setupBabyTreeLocation 0x004F2E00 - on a tile that is marked for a moat a tree may grow"""
    found, m = in_a_row(24, 30)
    lay(m, {spot(24, 40): GROUND["t"]})
    m.logic[cell(spot(24, 40))] |= ring.PLANNED
    assert sent(found.orders(m, {1: spot(20, 38)})) == {1: 30}
    assert found.orders(m, {}) == {}


def test_nobody_is_sent_to_dig_while_nothing_is_marked():
    found, m = in_a_row()
    assert found.orders(m, {1: spot(20, 38)}, [spot(22, 40)]) == {}


def test_to_an_island_they_are_sent_by_the_bank_of_its_own_water():
    """source: setDestinationForUnit 0x0053D3D0 - he must stand in that water or beside it (Ways._ashore)"""
    _, found = usual()
    m, north, south = standing(found), spot(30, 16), spot(30, 39)
    for island in north, south:
        around = ring.around([cell(island)], 1)
        assert around <= undug(found, m)
        dig_out(m, around - {cell(island)})
        m.logic[cell(island)] |= ring.PLANNED
    door = spot(30, 30)
    sent = found.orders(m, {1: spot(30, 20), 2: spot(30, 35)})
    for tile, who in sent.items():
        island = north if who == [1] else south
        assert m.way(SPEARMAN, door, tile) and not m.way(SPEARMAN, door, island, state=ways.DIG)
        assert m.way(SPEARMAN, tile, island, state=ways.DIG)
    assert len(sent) == 2


# ---- the map with all gates open


@pytest.mark.parametrize(("out", "x", "y"), [(0, 1, 2), (2, -2, 1), (4, 1, -2), (6, 2, 1)])
def test_the_tiles_of_a_gate_are_counted_inwards_and_to_the_side(out, x, y):
    gate = ring.Gate(spot(30, 30), out, True)
    assert tile_of(gate.at(2, 1)) == spot(30 + x, 30 + y)
    assert gate.block((2, 5), (0, 1)) == {gate.at(row, k) for row in (2, 5) for k in (0, 1)}


def test_the_moat_under_a_bridge_lies_in_the_three_rows_in_its_middle():
    """source: 24 bridges in 25 maps and saved games (r2)"""
    water = ring.Gate(spot(30, 30), 4, True).water()
    assert places(water) == {(x, y) for x in range(28, 33) for y in (27, 28, 29)}


@pytest.mark.parametrize("out", [0, 2, 4, 6])
def test_whoever_stands_on_a_bridge_holds_it_down_but_in_the_middle_of_its_outer_columns(out):
    """source: the game's own table, one row for each side its gate may lie on, of 5 times 5 tiles from the north-west"""
    table = {0: (5, 9, 10, 14, 15, 19), 2: (1, 2, 3, 21, 22, 23)}[(out + 4) % 4]
    gate = ring.Gate(spot(30, 30), out, True)
    corner = cell(gate.corner(0))
    assert gate.deck() == {corner + n % 5 + n // 5 * ring.WIDE for n in range(25) if n not in table}
    assert not gate._replace(bridge=False).deck()


def entered(m, gate):
    """The sides on which one gets from the ground into the gatehouse, over the middle tile."""
    middle, step = gate.at(gate.depth - 3, 0), ring.walk(m)
    ground = {d for d in (0, 2, 4, 6) if not m.logic[middle + 3 * ways.OFF[d]] & ways.WALL}
    return {d for d in ground if middle + 2 * ways.OFF[d] in step(middle + 3 * ways.OFF[d])}


def gatehouse(bridge=False, **ground):
    """A meadow with a small gatehouse of hers in its middle, shut; one leaves by it to the south."""
    gate = ring.Gate(spot(30, 40), 4, bridge)
    return ring.laid(board(meadow(**ground))[0], gate=gate), gate


ALONG = {"W1": (20, 38, 27, 38), "W2": (33, 38, 40, 38)}  # a wall on both sides of it


@pytest.mark.parametrize(
    ("ground", "bridge", "sides"),
    [
        ({}, False, {0, 2, 4, 6}),
        ({}, True, {0, 4}),
        (ALONG, False, {0, 4}),
        ({"#": (33, 38)}, False, {0, 4}),
        ({"W": (33, 38)}, False, {0, 4}),
        ({**ALONG, "#": (30, 41)}, False, set()),
    ],
    ids=["alone", "a bridge", "in a wall", "a rock beside", "a wall beside", "a rock before"],
)
def test_through_which_sides_of_a_shut_gate_one_would_get(ground, bridge, sides):
    """In a wall across it, with a bridge over that, and where neither tells it, wherever there is ground."""
    m, gate = gatehouse(bridge, **ground)
    assert not entered(m, gate) and entered(ring.opened(m), gate) == sides


@pytest.mark.parametrize("out", [2, 4])
def test_a_gate_that_stands_open_leads_where_it_does_on_the_map(out):
    m, gate = gatehouse()
    gate = ring.Gate(spot(32, 38), 2, False) if out == 2 else gate
    m = open_gate(m, gate)
    assert entered(ring.opened(m), gate) == entered(m, gate) == {out, (out + 4) % 8}
    assert ring.opened(m).link == m.link


def test_a_gate_whose_way_is_known_leads_there():
    """And nowhere else: the passages are those of the same gate when it stands open on the map."""
    m, gate = gatehouse()
    m = ring.opened(m, gate)
    assert entered(m, gate) == {0, 4}
    n, west, east, s = (gate.at(row, column) for row, column in ((5, 0), (4, 1), (4, -1), (4, 0)))
    assert m.passage[n] == 1 << 4 and m.passage[s] == 1 << 0
    assert not {west, east} & m.passage.keys()


def test_a_bridge_that_is_up_comes_down():
    m, gate = gatehouse(True)
    for c in gate.water():
        m.logic[c] |= ways.MOAT
    for c in ring.around(gate.water(), 1):
        m._relink(c)
    lane = gate.block(range(-1, 5), range(-2, 3))

    def crossed(m):
        """Whether one gets over the bridge as far as the gatehouse."""
        step = ring.walk(m)
        return gate.at(4, 0) in ring.flood(lambda c: lane.intersection(step(c)), [gate.at(-1, 0)])

    assert not crossed(m) and crossed(ring.opened(m))


# ---- what fits inside, who has to go out, what else she may wish for


def test_a_house_fits_inside_but_not_on_the_wall_the_moat_or_the_way_to_the_gate():
    """Right beside the moat it does."""
    m, found = usual()
    x, y = max(new(found, m), key=lambda place: place[1])
    lane = tile_of(found.gate.at(found.gate.depth + 1, 0))
    outside, on_the_moat, on_the_wall = (spot(30, 55), 3), (spot(x, y - 5), 3), (spot(x, y), 1)
    assert found.clear(spot(28, 32), 3) and found.clear(spot(x, y - 6), 3)
    assert not any(found.clear(*site) for site in (outside, on_the_moat, on_the_wall, (lane, 1)))


def test_how_much_room_a_gate_keeps_free():
    """A tile to both sides of it, and three behind it."""
    _, found = usual()
    gate = found.gate
    for row, column, free in [(6, 3, False), (6, 4, True), (12, 3, False), (13, 3, True)]:
        assert found.clear(tile_of(gate.at(row, column)), 1) == free, (row, column)


def test_nobody_is_a_stray_who_has_no_workplace():
    _, found = usual()
    assert found.strays(found.built, [(WOODCUTTER, 7)], houses(ways.Ways())) == {}


def test_a_woodcutter_whose_trees_stand_outside_is_a_stray():
    hut = 1, HER, HUT, (29, 32)
    m, found = plan(meadow(t1=(30, 50), t2=(35, 33)), before=[hut])
    table = houses(m, hut)
    assert list(found.strays(m, [(WOODCUTTER, 1)], table, [spot(30, 50)])) == [1]
    assert not found.strays(m, [(WOODCUTTER, 1)], table, [spot(30, 50), spot(35, 33)])


def test_the_fields_of_stone_and_iron_in_reach_the_nearest_first(monkeypatch):
    monkeypatch.setattr(ring, "REACH", {ring.SIZE: 26})
    fields = {"q1": (20, 30, 21, 31), "i": (33, 33, 34, 34), "q2": (30, 2, 31, 3), "~": (40, 30)}
    m, marks = board(meadow(**fields))
    fields = [(name, places(map(cell, field))) for name, field in ring.deposits(m, marks["D"], HER)]
    iron = {(33, 33), (34, 33), (33, 34), (34, 34)}
    assert fields == [("iron", iron), ("stone", {(20, 30), (21, 30), (20, 31), (21, 31)})]


def test_what_she_wishes_for_lies_inside_when_the_wall_grows_no_more_than_allowed():
    wish = [spot(x, y) for x in range(28, 33) for y in range(37, 41)]
    _, without = plan(meadow(), room=4)
    _, found = plan(meadow(), room=4, wishes=[wish], more=60)
    takes, longer = found.wishes[0]
    assert takes and 0 < longer <= 60 and set(map(cell, wish)) <= found.within
    _, just = plan(meadow(), room=4, wishes=[wish], more=longer)
    _, refused = plan(meadow(), room=4, wishes=[wish], more=longer - 1)
    assert just.line == found.line and just.wishes == [(True, longer)]
    assert refused.wishes == [(False, longer)] and refused.line == without.line


def test_around_a_wish_there_is_as_much_room_as_around_her_houses():
    """Ten tiles, the last one carries the wall. From her house the line would run at 39."""
    _, found = plan(meadow(), 28, room=10, wishes=[[spot(30, 44)]], more=99)
    assert max(y for _, y in places(found.line)) == 54


@pytest.mark.parametrize(
    ("first", "last", "his", "takes"),
    [(46, 46, False, True), (47, 47, False, False), (31, 60, False, True), (31, 60, True, True)],
)
def test_of_a_wish_so_much_lies_inside_as_is_in_reach(first, last, his, takes):
    """A strip that runs south from her door, to where she may build no more or where an opponent's house stands: before
    that the wall and the moat need four tiles."""
    before = [(1, FOE, HOUSE, (28, 47))] if his else []
    strip = [spot(30, y) for y in range(first, last + 1)]
    _, found = plan(meadow(), room=4, wishes=[strip], more=60, before=before)
    assert [inside for inside, _ in found.wishes] == [takes] and not found.leaks(found.built)
    reach = 41 - 4 if his else 51 - 4
    assert {cell(tile) for tile in strip if tile[1] < TOP + reach} <= found.within


def test_for_a_wish_the_wall_grows_by_nothing_when_nothing_is_said():
    _, found = plan(meadow(), room=4, wishes=[[spot(28, 31)]])
    assert found.wishes == [(False, 1)]


@pytest.mark.parametrize(
    ("y", "his", "fits"),
    [(45, False, True), (46, False, False), (35, True, True), (36, True, False)],
)
def test_what_the_ring_can_not_go_around_is_told(y, his, fits):
    """A house four tiles wide in the south: with a tile of land around it, and the wall behind that, it has to lie
    within the 20 tiles from her door, and off the six tiles before an opponent's house."""
    before = [(1, FOE, HOUSE, (28, 47))] if his else []
    _, found = plan(meadow(), room=4, house=((28, 25, 4), (28, y, 4)), before=before)
    assert found.left_out == ([] if fits else [(*spot(28, y), 4)])
    assert not found.leaks(found.built)


def test_a_house_on_an_island_is_left_out():
    drawing = meadow(**{"~": (20, 46, 40, 53), ".1": (28, 47, 31, 50)})
    _, found = plan(drawing, 26, room=4, house=((28, 25, 4), (28, 47, 4)))
    assert found.left_out == [(*spot(28, 47), 4)] and not found.leaks(found.built)


def test_her_keep_lies_inside_without_being_named():
    keep = (1, HER, KEEP, (27, 22))
    _, found = plan(meadow(), before=[keep], house=())
    row = [cell(spot(x, 21)) for x in range(26, 35)]
    assert found.within.issuperset(row)
    _, without = plan(meadow(), before=[(1, MATE, *keep[2:])], team={MATE}, house=())
    assert not without.within.issuperset(row)


@pytest.mark.parametrize("house", [(), ((28, 47, 4),)], ids=["none", "out of reach"])
def test_her_door_lies_inside_although_nothing_else_does(house):
    """Or the ring would look closed and hold nothing."""
    m, found = plan(meadow(), house=house)
    assert cell(spot(30, 30)) in found.within and found.leaks(m) and not found.leaks(found.built)


@pytest.mark.parametrize("x", range(31, 42))
def test_no_ring_when_an_opponent_stands_at_her_door(x):
    """Six straight steps around his house she builds nothing: the first tile that is free of that has to carry the
    wall, and only behind it her door can lie."""
    _, found = plan(meadow(), before=[(1, FOE, HOUSE, (x, 29))], house=())
    assert (found is None) == (x - 6 < 32)
    assert found is None or cell(spot(30, 30)) in found.within and not found.leaks(found.built)


# ---- walls as orders


@pytest.mark.parametrize(("x", "y"), [(1, 1), (1, -1), (-1, 1), (-1, -1)])
def test_a_drag_goes_slanted_first_and_then_straight(x, y):
    """source: placeWalls 0x00502F30"""
    wide, high = [(0, 0), (1, 1), (2, 2), (3, 2), (4, 2)], [(0, 0), (1, 1), (1, 2), (1, 3)]
    for tiles in wide, high:
        tiles = [(50 + a * x, 50 + b * y) for a, b in tiles]
        assert ring.course(tiles[0], tiles[-1]) == tiles


@pytest.mark.parametrize("off", ring.OFF)
def test_a_straight_and_a_slanted_line_take_as_few_drags_as_can_be(off):
    line = [cell((200, 200)) + n * off for n in range(2 * ring.DRAG)]
    assert [len(drag) for drag in ring.drags(line)] == [ring.DRAG, ring.DRAG]


@pytest.mark.parametrize(
    ("turn", "drags"), [([(209, 201), (210, 202)], [3, 8]), ([(208, 199), (208, 198)], [3, 8])]
)
def test_a_line_that_bends_takes_no_more_drags_than_it_has_to(turn, drags):
    """Nine tiles east and two more: slanted, which one drag can lay with some of the others, or straight north."""
    line = [(200 + n, 200) for n in range(9)] + turn
    assert sorted(len(drag) for drag in ring.drags(map(cell, line))) == drags


@pytest.mark.parametrize("seed", range(8))
def test_the_drags_lay_each_tile_of_a_line_once_and_none_beside_it(seed):
    rng = random.Random(seed)
    line = {cell((200, 200))}
    for _ in range(60):
        line.add(rng.choice(sorted(line)) + rng.choice(ring.OFF))
    drags = ring.drags(line)
    assert sorted(cell(tile) for drag in drags for tile in drag) == sorted(line)
    assert all(len(drag) <= ring.DRAG and drag == ring.course(drag[0], drag[-1]) for drag in drags)
