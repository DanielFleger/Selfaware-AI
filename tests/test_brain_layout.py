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


def test_the_door_of_each_building_of_a_place():
    columns, rows = BUILDINGS["columns"], BUILDINGS["rows"]
    number, owner = columns.index("number"), columns.index("owner")
    hers = layout.doors_of(BUILDINGS, 2)
    assert hers.keys() <= {row[number] for row in rows if row[owner] == 2}
    assert set(hers.values()) <= layout.doors(BUILDINGS) and hers
    assert not set(layout.doors_of(BUILDINGS, 1).items()) & set(hers.items())
    # a table that names no doors
    bare = {"columns": ["number", "owner", "type", "x", "y"], "rows": [[1, 2, 41, 1, 1]]}
    assert layout.doors_of(bare, 2) == {}


def test_the_doors_of_a_type_can_be_left_out():
    assert layout.doors(BUILDINGS, {19, 41}) == {(120, 277), (157, 253)}


STORES = {  # two stockpile parts with wood, an empty one, one with stone, and the ally's wood
    "columns": ["number", "owner", "type", "x", "y", "good", "stock", "entry_x", "entry_y"],
    "rows": [
        [5, 2, 10, 100, 100, 2, 40, 100, 102],
        [6, 2, 10, 103, 100, 2, 7, 103, 102],
        [7, 2, 10, 100, 103, 2, 0, 100, 105],
        [8, 2, 10, 103, 103, 4, 12, 103, 105],
        [9, 1, 10, 60, 60, 2, 48, 60, 62],
        [10, 2, 3, 90, 90, 0, 0, 91, 93],
    ],
}


def test_a_ware_is_fetched_at_the_parts_it_lies_in_and_at_all_of_them_while_it_lies_in_none():
    assert layout.fetched_at(STORES, 2, 10, 2) == [(100, 102), (103, 102)]
    assert len(layout.fetched_at(STORES, 2, 10, 6)) == 4
    assert layout.fetched_at(BUILDINGS, 2, 10, 2) == []  # a table without wares says nothing


def test_her_buildings_of_a_type_come_with_their_numbers():
    assert layout.numbered(BUILDINGS, 2, 3) == {(117, 277): 3}
    assert layout.numbered(BUILDINGS, 1, 3) == {}


def test_what_stands_of_a_place_comes_with_its_type_and_whether_it_burns():
    columns = ["owner", "type", "x", "y", "fire"]
    rows = [[2, 19, 5, 6, 0], [2, 3, 8, 9, 40], [3, 3, 1, 1, 7]]
    table = {"columns": columns, "rows": rows}
    assert layout.standing(table, 2) == {(5, 6): (19, False), (8, 9): (3, True)}
    # a table from before the eye read the flames: nothing is known to burn
    old = {"columns": columns[:-1], "rows": [row[:-1] for row in rows]}
    assert layout.standing(old, 2) == {(5, 6): (19, False), (8, 9): (3, False)}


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


def test_her_huts_spread_over_the_near_trees_and_then_come_back_to_the_first():
    # Daniel 25.12.2026: a good ten woodcutters, well spread, at the near wood around the stockpile -
    # and 06.10.2026: three huts at a tree
    depot = (HOME[0] - 24, HOME[1])
    first = (depot[0] - 5, depot[1])
    second = (
        depot[0] - 5 - layout.CROWD // 2,
        depot[1],
    )  # farther, but by less than one hut at the first tree counts
    far = (
        second[0] - layout.HUTS_PER_TREE * layout.CROWD,
        depot[1],
    )  # farther than a third hut there counts
    trees, ordered, taken = [far, second, first], {}, []
    for number in range(8):
        tree = layout.grove(trees, HOME, huts=list(ordered), ordered=ordered, depot=depot)
        ordered[(HOME[0], HOME[1] + number)] = tree
        taken.append(tree)
    assert taken[:5] == [first, second, first, second, first]
    assert taken.count(first) == taken.count(second) == layout.HUTS_PER_TREE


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


# --- several orders in one go (25.12.2026) ---


def test_the_corner_tiles_of_her_buildings_come_by_type_and_without_anybody_elses():
    assert layout.corners(BUILDINGS, 2) == {
        41: {(131, 268)},
        19: {(127, 264)},
        3: {(117, 277)},
        32: {(156, 250)},
        99: {(10, 10)},
    }
    assert layout.corners(BUILDINGS, 1) == {19: {(69, 203)}} and layout.corners(BUILDINGS, 5) == {}


@pytest.mark.parametrize(
    "place, size, free",
    [
        ((100, 100), 3, False),  # the very tile
        ((103, 100), 3, False),  # its last column
        ((104, 100), 3, True),  # right beside it: buildings may touch
        ((97, 100), 3, True),
        ((98, 100), 3, False),
        ((100, 104), 3, True),
        ((100, 103), 3, False),
        ((100, 97), 3, True),
        ((99, 99), 10, False),  # a big one around it
        ((104, 104), 3, True),
        ((110, 90), 3, False),  # the second of the two sites
        ((110, 100), 3, True),
    ],
)
def test_a_place_that_covers_ground_she_has_ordered_for_another_building_is_passed_over(
    place, size, free
):
    sites = [
        ((100, 100), 4),
        ((105, 85), 10),
    ]  # a granary and an apple farm, ordered and not set yet
    assert layout.clear_of_sites(place, size, sites) is free
    assert layout.clear_of_sites(place, size, []) is True


def test_the_room_for_a_ware_is_what_its_parts_lack_and_every_empty_part():
    wood, stone = 2, 4
    parts = [
        (wood, 48, 48, (1, 1)),
        (wood, 12, 48, (3, 1)),
        (stone, 40, 48, (1, 3)),
        (0, 0, 0, (3, 3)),
    ]
    assert layout.room(parts, wood, 48) == 36 + 48
    assert layout.room(parts, stone, 48) == 8 + 48
    assert layout.room(parts[:3], 16, 16) == 0  # ale: every part holds something else
    assert layout.room([(16, 20, 16, (1, 1))], 16, 16) == 0  # a part above its limit takes nothing
    assert layout.room(None, wood, 48) is None


def test_the_nearest_tree_to_her_stockpile_is_taken_where_she_has_moved_it():
    near_keep, near_stockpile = (
        trees_at((HOME[0] + 12, HOME[1]), 4),
        trees_at((HOME[0] - 30, HOME[1]), 4),
    )
    trees = near_keep + near_stockpile
    assert layout.grove(trees, HOME) in near_keep
    assert layout.grove(trees, HOME, depot=(HOME[0] - 24, HOME[1])) in near_stockpile


PILES = {
    "columns": ["number", "owner", "type", "x", "y", "stock"],
    "rows": [
        [1, 2, 21, 50, 60, 5],
        [2, 2, 20, 43, 58, 0],
        [3, 3, 21, 90, 60, 7],
        [4, 2, 21, 80, 60, 30],
    ],
}


def test_her_stone_piles_are_read_with_the_stones_that_lie_on_them():
    assert layout.heaps(PILES, 2, 21) == [((50, 60), 5), ((80, 60), 30)]
    # a table that names no stock: the piles are known, and nothing waits on them
    bare = {"columns": PILES["columns"][:5], "rows": [row[:5] for row in PILES["rows"]]}
    assert layout.heaps(bare, 2, 21) == [((50, 60), 0), ((80, 60), 0)]


@pytest.mark.parametrize(
    "piles, tethers, wanting",
    [
        ([((50, 60), 0)], [], [(50, 60)]),  # the first tether goes to every pile
        (
            [((50, 60), 0), ((58, 60), 0)],
            [(48, 60)],
            [(58, 60)],
        ),  # two piles side by side: each has its own
        ([((50, 60), 11)], [(48, 60)], []),  # no whole load waits
        ([((50, 60), 12)], [(48, 60)], [(50, 60)]),  # one waits for an ox
        ([((50, 60), 23)], [(48, 60), (53, 60)], []),  # two are enough ...
        ([((50, 60), 24)], [(48, 60), (53, 60)], [(50, 60)]),  # ... while no two loads wait
        ([((50, 60), 90)], [(48, 60), (53, 60), (55, 60)], []),  # no more than three
        (
            [((50, 60), 40), ((80, 60), 0)],
            [(48, 60)],
            [(80, 60), (50, 60)],
        ),  # the one without comes first
        ([((50, 60), 0)], [(70, 60)], []),  # wherever it stands, its man goes to the nearest pile
        ([], [(48, 60)], []),
    ],
)
def test_an_ox_tether_goes_to_a_pile_without_one_and_a_second_where_a_load_waits(
    piles, tethers, wanting
):
    assert layout.untethered(piles, tethers, 12, 2) == wanting


def test_a_stockpiles_blocks_are_told_from_their_parts():
    block = [(10, 20), (13, 20), (10, 23), (13, 23)]
    beside = [(x + 5, y) for x, y in block]
    assert layout.blocks(block) == [(10, 20)]
    assert layout.blocks(beside + block) == [(15, 20), (10, 20)]
    assert layout.blocks(block[:3]) == []
