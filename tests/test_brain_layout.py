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


def test_a_hut_goes_to_the_tree_nearest_to_her_keep():
    near, far = (HOME[0] + 30, HOME[1]), (HOME[0] + 50, HOME[1])
    assert layout.grove([far, near], HOME) == near
    assert layout.grove([], HOME) is None


def test_a_tree_has_room_for_three_huts_and_the_next_hut_goes_to_the_next_tree():
    # Daniel 06.10.2026: a tree gives three loads - three huts close to a tree are better than scattered ones
    near, far = (HOME[0] + 30, HOME[1]), (HOME[0] + 50, HOME[1])
    huts = [(near[0] + i, near[1] + 2) for i in range(layout.HUTS_PER_TREE)]
    assert layout.grove([far, near], HOME, huts=huts[:-1]) == near
    assert layout.grove([far, near], HOME, huts=huts) == far


def test_two_trees_at_one_spot_have_room_for_six_huts():
    pair = [(HOME[0] + 30, HOME[1]), (HOME[0] + 31, HOME[1])]
    far = (HOME[0] + 50, HOME[1])
    huts = [(pair[0][0], pair[0][1] + 1 + i % 3) for i in range(2 * layout.HUTS_PER_TREE - 1)]
    assert layout.grove(pair + [far], HOME, huts=huts) in pair
    assert layout.grove(pair + [far], HOME, huts=huts + [(pair[0][0] + 2, pair[0][1])]) == far


def test_where_every_tree_has_its_huts_no_hut_is_built():
    # the second checker's P3: "the nearest tree" then got hut after hut, up to 64
    tree = (HOME[0] + 30, HOME[1])
    huts = [(tree[0], tree[1] + 1)] * layout.HUTS_PER_TREE
    assert layout.grove([tree], HOME, huts=huts) is None


def test_a_hut_counts_at_the_tree_it_was_ordered_for_wherever_it_came_to_stand():
    # the game finds the place for a hut, and it can lie far from the tree: in team probe 12 the huts ordered for one
    # tree stood 19 tiles from it at the median. Counted by where they stood, the tree had room for ever
    near, far = (HOME[0] + 30, HOME[1]), (HOME[0] + 50, HOME[1])
    huts = [(near[0], near[1] + 15 + i) for i in range(layout.HUTS_PER_TREE)]
    assert (
        layout.grove([far, near], HOME, huts=huts) == near
    )  # where they stand they count at no tree
    ordered = dict.fromkeys(huts, near)
    assert layout.grove([far, near], HOME, huts=huts, ordered=ordered) == far
    # a tree no place is left at is passed over, whatever huts it has
    assert layout.grove([far, near], HOME, full=[near]) == far
    assert layout.grove([near], HOME, full=[near]) is None


def test_a_tree_beyond_her_reach_is_taken_only_when_none_stands_within():
    within, beyond = (HOME[0] + 55, HOME[1]), (HOME[0] + 70, HOME[1])
    full = [(within[0], within[1] + 1)] * layout.HUTS_PER_TREE
    assert layout.grove([beyond, within], HOME, reach=60) == within
    assert (
        layout.grove([beyond, within], HOME, huts=full, reach=60) is None
    )  # no room left in reach: no hut
    assert layout.grove([beyond], HOME, reach=60) == beyond


def test_a_hut_does_not_go_to_the_trees_at_her_granary_where_farms_can_stand():
    # measured 24.12.2026 (team probe 5): six of nine huts stood between her farms - the palms there are trees too
    granary = (HOME[0] + 25, HOME[1] - 18)
    palms = trees_at((granary[0] + 3, granary[1] + 3), 40)
    wood = trees_at((HOME[0] - 40, HOME[1]), 12)
    assert layout.grove(palms + wood, HOME) in palms  # without a granary the nearer trees win
    assert layout.grove(palms + wood, HOME, [granary]) in wood
    edge = (granary[0] + layout.FARMLAND, granary[1])
    assert (
        layout.grove([edge], HOME, [granary]) is None
    )  # the last tile of the farmland is still farmland
    assert layout.grove([(edge[0] + 1, edge[1])], HOME, [granary]) == (edge[0] + 1, edge[1])


SIZES = {
    41: 7,
    19: 4,
    3: 3,
    32: 10,
}  # source: VillageStudio/lib/gebaeude.json, "b" of keep, granary, hut, apple farm


def test_the_footprints_are_corner_and_side_of_every_building_and_an_unknown_type_is_one_tile():
    built = layout.footprints(BUILDINGS, SIZES)
    assert (131, 268, 7) in built and (127, 264, 4) in built and (10, 10, 1) in built
    assert len(built) == len(BUILDINGS["rows"])


def test_a_buildings_own_door_lies_below_the_middle_of_its_lower_side():
    # read in the lists of team probes 4 and 7: hut +1,+3; hovel and granary +2,+4; mercenary post +2,+5; keep +3,+7
    assert layout.own_door((117, 277), 3) == (118, 280)
    assert layout.own_door((127, 268), 4) == (129, 272)
    assert layout.own_door((138, 260), 5) == (140, 265)
    assert layout.own_door((131, 268), 7) == (134, 275)


@pytest.mark.parametrize(
    "place, free",
    [
        ((100, 100), True),  # open ground
        (
            (127, 260),
            False,
        ),  # a hovel right above the granary: its door would face the granary's wall
        ((127, 259), False),  # the tile in front of its door would touch the granary
        ((127, 258), True),  # one tile of room between
        ((122, 261), True),  # beside it, the door looks past the granary
        ((129, 263), False),  # the tile next to its door lies in the keep
    ],
)
def test_the_tile_in_front_of_the_new_buildings_own_door_must_lie_in_no_building(place, free):
    built = layout.footprints(BUILDINGS, SIZES)
    assert layout.door_is_free(place, 4, built) is free


# --- when an apple farm may be planted (ai/catalog/tactics.json eco.seasoning) ---


def orchard(corner, grown):
    """The eight apple trees of a farm, all in one stage: at the offsets 1, 5 and 9 without the corner (measured
    24.12.2026 in the tree list of team probe 8)."""
    spots = [(dx, dy) for dx in (1, 5, 9) for dy in (1, 5, 9) if (dx, dy) != (1, 1)]
    return {(corner[0] + dx, corner[1] + dy): grown for dx, dy in spots}


def test_a_farms_stage_is_the_stage_most_of_its_own_trees_are_in():
    trees = {**orchard((144, 232), 3), **orchard((154, 232), 0)}
    assert layout.stage((144, 232), 10, trees) == 3
    assert layout.stage((154, 232), 10, trees) == 0
    trees[(145, 237)] = 4  # one tree is a step ahead of the others
    assert layout.stage((144, 232), 10, trees) == 3
    assert layout.stage((200, 200), 10, trees) is None  # no apple tree stands inside


@pytest.mark.parametrize(
    "first_stage, planting, begins",
    [
        (None, True, False),  # a stage nobody could read holds nothing up
        (0, True, False),  # the group she is planting is young: more farms join it
        (1, False, False),  # its trees are ripening: wait for them
        (2, False, False),
        (3, True, True),  # ripe: the next group begins, its trees will bear when these stop
        (4, False, False),
        (5, False, False),
    ],
)
def test_farms_are_planted_while_the_group_is_young_and_again_when_its_trees_are_ripe(
    first_stage, planting, begins
):
    assert layout.orchard_open(first_stage) == (planting, begins)


def test_her_buildings_of_one_type_come_oldest_first():
    columns = ["number", "owner", "type", "x", "y", "uid"]
    rows = [
        [7, 2, 32, 164, 240, 91],
        [3, 2, 32, 144, 232, 40],
        [5, 1, 32, 10, 10, 50],
        [4, 2, 3, 1, 1, 60],
    ]
    assert layout.by_age({"columns": columns, "rows": rows}, 2, 32) == [(144, 232), (164, 240)]
    # a slot of the game's list is used again: the running mark says which building is newer
    rows = [[3, 2, 32, 164, 240, 91], [7, 2, 32, 144, 232, 40]]
    assert layout.by_age({"columns": columns, "rows": rows}, 2, 32) == [(144, 232), (164, 240)]
    # without that mark the slot has to do
    rows = [row[:5] for row in rows]
    assert layout.by_age({"columns": columns[:5], "rows": rows}, 2, 32) == [(164, 240), (144, 232)]


def test_her_next_well_goes_to_her_keep_first_and_then_to_the_building_farthest_from_every_well():
    home, reach = (100, 100), layout.WELL_REACH
    near, far, farther = (100 + reach, 100), (100, 100 + reach + 1), (100 - reach - 9, 100)
    assert (
        layout.uncovered([home, near], [], reach, home) == home
    )  # no well yet: the middle of her castle
    assert (
        layout.uncovered([home, near], [home], reach, home) is None
    )  # all of it within reach of her well
    assert layout.uncovered([home, near, far], [home], reach, home) == far
    assert layout.uncovered([home, near, far, farther], [home], reach, home) == farther
    # a well at the farthest one covers that part: now the other one is the farthest from every well
    assert layout.uncovered([home, near, far, farther], [home, farther], reach, home) == far
    assert layout.uncovered([], [home], reach, home) is None


# --- her living quarter (25.12.2026: Daniel, watching her castle) ---


def test_her_living_quarter_lies_on_the_side_of_her_keep_away_from_her_stockpile():
    home = (130, 268)
    # her stockpile east of her keep: the quarter lies as far west as QUARTER_OFF says
    assert layout.quarter(home, (138, 268)) == (130 - layout.QUARTER_OFF, 268)
    # south-east of it: north-west, the longer side of the way decides how far
    assert layout.quarter(home, (138, 272)) == (
        130 - layout.QUARTER_OFF,
        268 - layout.QUARTER_OFF // 2,
    )
    # without a stockpile she knows of, or with one on her keep's own tile: her keep
    assert layout.quarter(home, None) == home and layout.quarter(home, home) == home


def test_only_her_own_stockpile_and_her_own_fires_are_read_from_the_table():
    # the seventh checker's U19: an enemy's stockpile and his fires counted as hers, and no test saw it
    names = ("number", "owner", "type", "x", "y", "fire", "good", "stock", "stock_limit")
    rows = [
        (1, 2, 10, 50, 50, 0, 2, 20, 48),
        (2, 3, 10, 90, 90, 0, 0, 0, 0),
        (3, 3, 30, 95, 95, 1, 0, 0, 0),
    ]
    table = {"columns": names, "rows": rows}
    assert layout.parts(table, 2, 10) == [(2, 20, 48, (50, 50))]
    assert layout.free_parts(layout.parts(table, 2, 10)) == 0
    assert layout.burning(table, 2) == 0 and layout.burning(table, 3) == 1
