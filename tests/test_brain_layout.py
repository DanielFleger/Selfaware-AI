"""Where SamurAI builds (ai/brain/layout.py): doors that stay free, and the spot a woodcutter's hut is looked for at."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "layout.py"
spec = importlib.util.spec_from_file_location("samurai_layout", PATH)
layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(layout)

COLUMNS = ["number", "owner", "type", "x", "y", "entry_x", "entry_y"]
BUILDINGS = {  # source: place 2 at tick 2992 of team probe 4, 24.12.2026 (the record's list of every building)
    "columns": COLUMNS,
    "rows": [
        [1, 2, 41, 131, 268, 134, 275],  # her keep, 7 tiles a side: the door below its middle
        [2, 2, 19, 127, 264, 126, 267],  # her granary: the door at its left side
        [3, 2, 3, 117, 277, 120, 277],  # a woodcutter's hut: the door at its right side
        [4, 2, 32, 156, 250, 157, 253],  # an apple farm: its door lies inside its own field
        [5, 1, 19, 69, 203, 68, 206],  # the ally's granary
        [6, 2, 99, 10, 10, 0, 0],  # something without a door
    ],
}
HOME = (131, 268)


def test_the_doors_are_the_tiles_the_table_names_without_the_buildings_that_have_none():
    assert layout.doors(BUILDINGS) == {(134, 275), (126, 267), (120, 277), (157, 253), (68, 206)}


def test_a_table_that_names_no_doors_gives_no_knowledge_about_them():
    assert (
        layout.doors({"columns": ["number", "owner", "type", "x", "y"], "rows": [[1, 2, 41, 1, 1]]})
        is None
    )


@pytest.mark.parametrize(
    "place, size, free",
    [
        ((121, 277), 3, False),  # right beside the hut's door: the door could not be used
        ((122, 277), 3, True),  # one tile of room is enough
        ((120, 274), 3, False),  # it would cover the tile next to the door
        ((120, 273), 3, True),
        ((118, 278), 3, False),  # it would cover the tile below the door
        ((118, 279), 3, True),
        ((122, 263), 4, False),  # in front of the granary's door
        ((121, 263), 4, True),
        ((132, 276), 4, False),  # in front of the keep
        ((200, 200), 10, True),
    ],
)
def test_a_place_must_leave_every_door_its_tile_and_the_tiles_next_to_it(place, size, free):
    assert layout.clear_of_doors(place, size, {(120, 277), (126, 267), (134, 275)}) is free


def test_her_buildings_of_one_type_are_found_by_owner_and_type():
    assert layout.owned(BUILDINGS, 2, 19) == [(127, 264)]
    assert layout.owned(BUILDINGS, 1, 19) == [(69, 203)]
    assert layout.owned(BUILDINGS, 2, 8) == []


def trees_at(corner, count):
    """`count` trees in a block of five a row."""
    return [(corner[0] + i % 5, corner[1] + i // 5) for i in range(count)]


def test_a_hut_goes_to_the_nearest_tree_that_stands_among_many():
    lone = (HOME[0] + 4, HOME[1])
    wood = trees_at((HOME[0] + 50, HOME[1]), layout.GROVE)
    far = trees_at((HOME[0] + 150, HOME[1]), 40)
    spot = layout.grove([lone] + far + wood, HOME)
    assert spot in wood and spot == min(wood, key=lambda tree: layout.distance(tree, HOME))


def test_where_no_tree_stands_among_many_the_nearest_tree_is_taken_and_without_trees_none():
    few = trees_at((HOME[0] + 50, HOME[1]), layout.GROVE - 1)
    lone = (HOME[0] + 4, HOME[1])
    assert layout.grove(few + [lone], HOME) == lone
    assert layout.grove([], HOME) is None


def test_trees_in_the_squares_around_count_for_a_tree_at_the_edge_of_its_square():
    # two halves of one wood on both sides of a line between two squares are one wood
    cell = layout.GROVE_CELL
    left = [(10 * cell - 1, 5 * cell + i % cell) for i in range(layout.GROVE // 2)]
    right = [(10 * cell, 5 * cell + i % cell) for i in range(layout.GROVE - layout.GROVE // 2)]
    assert layout.grove(left + right + [(1, 1)], (0, 0)) in left + right


def test_a_hut_does_not_go_into_the_wood_at_her_granary_where_farms_can_stand():
    # measured 24.12.2026 (team probe 5): six of nine huts stood between her farms - the palms there are a wood too
    granary = (HOME[0] + 25, HOME[1] - 18)
    palms = trees_at((granary[0] + 3, granary[1] + 3), 40)
    wood = trees_at((HOME[0] - 40, HOME[1]), layout.GROVE)
    assert layout.grove(palms + wood, HOME) in palms  # without a granary the nearer wood wins
    assert layout.grove(palms + wood, HOME, [granary]) in wood
    edge = (granary[0] + layout.FARMLAND, granary[1])
    assert (
        layout.grove([edge], HOME, [granary]) is None
    )  # the last tile of the farmland is still farmland
    assert layout.grove([(edge[0] + 1, edge[1])], HOME, [granary]) == (edge[0] + 1, edge[1])
