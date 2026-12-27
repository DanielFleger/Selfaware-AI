"""SamurAI's castle (ai/brain/castle.py): the tiles of the wall around her granary and what they cost, without the game."""

import importlib.util
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "castle.py"
spec = importlib.util.spec_from_file_location("samurai_castle", PATH)
castle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(castle)

GRANARY, SIZE = (100, 200), 4  # a granary of four by four tiles (VillageStudio/lib/gebaeude.json)


def test_the_ring_has_a_side_of_the_granarys_length_on_each_of_its_four_sides():
    # Daniel 18.10.2026: "machs doch einfach wie Nomade und bau den Kornspeicher ein bis auf die Ecken"
    sides = castle.sides(GRANARY, SIZE)
    assert sides == [
        ((100, 199), (103, 199)),
        ((100, 204), (103, 204)),
        ((99, 200), (99, 203)),
        ((104, 200), (104, 203)),
    ]
    assert [len(castle.tiles(side)) for side in sides] == [SIZE] * 4
    ring = {tile for side in sides for tile in castle.tiles(side)}
    inside = {(x, y) for x in range(100, 104) for y in range(200, 204)}
    assert len(ring) == 16 and not ring & inside  # no tile twice, none under the granary


def test_the_four_corners_stay_open_and_every_tile_of_the_ring_touches_the_granary():
    corners = castle.corners(GRANARY, SIZE)
    assert corners == [(99, 199), (104, 199), (99, 204), (104, 204)]
    ring = {tile for side in castle.sides(GRANARY, SIZE) for tile in castle.tiles(side)}
    assert not ring & set(corners)
    inside = {(x, y) for x in range(100, 104) for y in range(200, 204)}
    for x, y in ring:
        assert {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)} & inside


def test_a_tile_of_high_wall_takes_half_a_stone_and_a_drag_whole_stones():
    # measured 25.12.2026 in vanilla (team probe 20): 8 tiles took 4 stone
    assert castle.stone(8) == 4 and castle.stone(4) == 2
    assert castle.stone(1) == 1 and castle.stone(3) == 2  # the game takes no half stone


def test_a_side_is_open_until_every_tile_of_it_carries_a_wall():
    sides = castle.sides(GRANARY, SIZE)
    assert castle.open_sides(GRANARY, SIZE, set()) == sides
    top = set(castle.tiles(sides[0]))
    assert castle.open_sides(GRANARY, SIZE, top) == sides[1:]
    assert (
        castle.open_sides(GRANARY, SIZE, top - {(101, 199)}) == sides
    )  # one tile missing: still open
    whole = {tile for side in sides for tile in castle.tiles(side)}
    assert castle.open_sides(GRANARY, SIZE, whole) == []


def test_the_tiles_of_the_wall_the_pits_and_the_moat_around_her_granary_are_kept_free():
    # team probe 32 (25.12.2026): granary at (156,250), an apple farm at (160,250) - on the fourth side of her wall
    granary, size = (156, 250), 4
    assert castle.reserved((160, 250), 10, granary, size)  # the farm of that probe
    assert castle.reserved((161, 250), 10, granary, size)  # one tile farther east: on the moat
    assert not castle.reserved((162, 250), 10, granary, size)  # beside the moat
    # its last tile is the one outside of the pit at the north-west corner, over which her farmers come
    assert castle.reserved((145, 239), 10, granary, size)
    assert not castle.reserved((144, 239), 10, granary, size)
    assert not castle.reserved((145, 238), 10, granary, size)
    assert castle.reserved((154, 255), 1, granary, size)
    assert not castle.reserved((154, 256), 1, granary, size)
    assert castle.reserved((157, 251), 1, granary, size)  # on the granary itself
