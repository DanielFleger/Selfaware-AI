"""Where her workshops stand (ai/brain/shops.py): blocks of four around her stockpile, on a field of tiles without the game."""

import importlib.util
import itertools
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location(
    "brain_shops_for_test", ROOT / "ai" / "brain" / "shops.py"
)
shops = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shops)

PILE, PILE_SIDE = (50, 50), 5
CROSS = {(50 + i, 50 + j) for i in range(5) for j in range(5) if i == 2 or j == 2}
WOOD = (50, 52)  # in front of the stockpile's first part, as the game's list of buildings names it


def field(low=20, high=85, shut=()):
    """The tiles one can walk on: a field without anything on it but the stockpile, whose middle cross is open."""
    ground = {(x, y) for x in range(low, high) for y in range(low, high)}
    return ground - shops.tiles(PILE, PILE_SIDE) - set(shut) | CROSS


def places(ground):
    """The corners a workshop has room at."""
    return {at for at in ground if shops.tiles(at, shops.SIDE) <= ground - CROSS}


def plan_on(ground, wood=(WOOD,), begun=(), wanted=shops.WANTED + 1, store=None):
    free = places(ground)
    blocks = shops.laid(free, ground, wood, [(PILE, PILE_SIDE)], begun, wanted)
    return shops.Plan(blocks, free, ground, wood, store), free


def gap(one, its, other, side):
    a, b = shops.tiles(one, its), shops.tiles(other, side)
    return min(max(abs(x - i), abs(y - j)) for x, y in a for i, j in b) - 1


def test_a_way_goes_around_what_stands_there_and_a_step_across_counts_as_one():
    ground = {(x, y) for x in range(10) for y in range(10)} - {(5, y) for y in range(9)}
    steps = shops.walks([(0, 0)], ground)
    assert steps[4, 4] == 4 and steps[4, 0] == 4
    assert steps[6, 0] == 8 + 8 + 2  # down to the gap at (5, 9), through it, and up again
    assert (5, 3) not in steps and shops.walks([], ground) == {}


def test_the_entrance_is_the_first_free_tile_from_the_middle_of_the_far_side_on():
    ground = field()
    at = (30, 30)
    assert shops.door(at, ground) == (32, 34)
    assert shops.door(at, ground - {(32, 34)}) == (31, 34)
    south = {(30 + i, 34) for i in range(3)}
    assert shops.door(at, ground - south) == (29, 33)
    ring = set(shops.around(at, shops.SIDE))
    assert len(ring) == 4 * shops.SIDE and shops.door(at, ground - ring) is None
    # the last tile the game looks at: the one of the far side beyond the middle
    assert shops.door(at, ground - ring | {(33, 34)}) == (33, 34)
    # a tile at a corner is no way in
    assert shops.door(at, ground - ring | {(34, 34)}) is None


def test_on_open_ground_the_blocks_are_whole_a_lane_apart_and_near_the_stockpile():
    plan, free = plan_on(field())
    for one, other in itertools.combinations(plan.blocks, 2):
        assert gap(one, shops.BLOCK, other, shops.BLOCK) >= shops.LANE
    assert all(gap(b, shops.BLOCK, PILE, PILE_SIDE) >= shops.LANE for b in plan.blocks)
    assert min(gap(b, shops.BLOCK, PILE, PILE_SIDE) for b in plan.blocks) == shops.LANE
    assert all(cell in free for block in plan.blocks for cell in shops.cells(block))
    # about two dozen places beside the armoury - as many as there are within a walk that pays -, and no block more
    assert shops.WANTED - 4 <= len(plan.ways) < shops.WANTED + 4
    assert sorted(plan.places) == sorted([*plan.ways, plan.store]) and plan.store not in plan.ways
    assert all(0 < wood <= shops.FAR for wood, _store in plan.ways.values())


def test_the_ways_of_a_plan_are_the_ways_between_the_buildings_once_all_of_them_stand():
    ground = field()
    plan, _free = plan_on(ground)
    lanes = ground - {tile for at in plan.places for tile in shops.tiles(at, shops.SIDE)}
    steps = shops.walks([WOOD], lanes)
    stores = shops.walks([shops.door(plan.store, lanes)], lanes)
    for at, ways in plan.ways.items():
        assert ways == (steps[shops.door(at, lanes)], stores[shops.door(at, lanes)])


def test_the_armoury_takes_the_place_that_makes_the_rounds_shortest():
    ground = field()
    plan, free = plan_on(ground)

    def rounds(ways):
        return sum(sum(way) for way in ways.values())

    for other in plan.ways:
        elsewhere = shops.Plan(plan.blocks, free, ground, [WOOD], store=other)
        assert elsewhere.store == other and other not in elsewhere.ways
        near = sorted(plan.places, key=lambda at: elsewhere.ways.get(at, (0, 0))[0])
        if other in near[: shops.STORES]:
            assert rounds(elsewhere.ways) >= rounds(plan.ways)


def test_an_armoury_that_stands_keeps_its_place_and_the_ways_go_to_it():
    ground = field()
    store = (60, 50)
    built = ground - shops.tiles(store, shops.SIDE)
    plan, _free = plan_on(built, store=store)
    assert plan.store == store and store not in plan.ways
    assert min(way for _wood, way in plan.ways.values()) <= 6


def test_it_goes_where_the_wood_lies_not_where_the_stockpile_begins():
    far_part = (53, 55)  # in front of the part on the other side
    ground = field()
    first, _free = plan_on(ground, wood=[WOOD], wanted=4)
    second, _free = plan_on(ground, wood=[far_part], wanted=4)
    assert first.blocks != second.blocks
    nearest = min(way for way, _store in second.ways.values())
    assert nearest <= min(shops.walks([far_part], ground)[at] for at in first.ways)


def test_begun_blocks_stay_and_new_ones_come_beside_them():
    ground = field()
    first, _free = plan_on(ground, wanted=8)
    stands = first.blocks[0]
    built = ground - {t for cell in shops.cells(stands)[:2] for t in shops.tiles(cell, shops.SIDE)}
    second, free = plan_on(built, begun=[stands], wanted=8)
    assert second.blocks[0] == stands
    # the two places left in it count for the wanted ones
    assert sum(cell in free for block in second.blocks for cell in shops.cells(block)) in (8, 9, 10)
    assert set(shops.cells(stands)[2:]) & set(second.places)


def test_the_free_places_of_a_begun_block_count_before_a_new_block_is_begun():
    ground = field()
    free, piles = places(ground), [(PILE, PILE_SIDE)]
    begun = shops.laid(free, ground, [WOOD], piles, wanted=4)
    assert len(begun) == 1
    assert shops.laid(free, ground, [WOOD], piles, begun, 4) == begun
    assert len(shops.laid(free, ground, [WOOD], piles, begun, 5)) == 2


def test_a_man_whose_back_is_to_the_stockpile_walks_around_his_block():
    ground = field()
    steps = shops.walks([WOOD], ground)
    for block in ((56, 50), (47, 57), (41, 50), (56, 60)):
        reckoned = shops._to_stockpile(block, steps)
        lanes = shops.walks([WOOD], ground - shops.tiles(block, shops.BLOCK))
        walked = [lanes[shops.door(cell, lanes)] for cell in shops.cells(block)]
        # along the lane of his block is never shorter than the way he takes, and at most the side of a workshop longer
        assert all(0 <= a - b <= shops.SIDE for a, b in zip(reckoned, walked, strict=True)), block
        assert max(reckoned) >= min(reckoned) + shops.SIDE


def test_where_no_square_of_four_has_room_part_of_a_block_will_do():
    # a strip of ground one workshop deep below the stockpile, and nothing else
    strip = {(x, y) for x in range(40, 75) for y in range(55, 61)}
    ground = strip | CROSS
    plan, free = plan_on(ground)
    assert plan.ways and all(at in free for at in plan.places)
    for one, other in itertools.combinations(plan.places, 2):
        assert not shops.tiles(one, shops.SIDE) & shops.tiles(other, shops.SIDE)


@pytest.mark.parametrize("wall", [False, True])
def test_a_place_too_far_to_walk_is_none(wall):
    # nothing is free but ground far from the stockpile; or ground close by whose only way leads around a long wall
    near = shops.tiles((57, 48), 9)
    if wall:
        barrier = {(56, y) for y in range(24, 85)}
        ground = field(shut=barrier)
        free = {at for at in places(ground) if shops.tiles(at, shops.SIDE) <= near}
    else:
        ground = field()
        free = {at for at in places(ground) if at[0] >= 50 + shops.FAR + shops.BLOCK}
    assert free
    assert shops.laid(free, ground, [WOOD], [(PILE, PILE_SIDE)]) == []


@pytest.mark.parametrize("wide", [4, 6, 8])
def test_no_block_closes_the_only_crossing_between_the_fire_and_the_wood(wide):
    # the eleventh checker (26.12.2026): a river three tiles beside the stockpile, and one crossing over it
    river = {(x, y) for x in (58, 59) for y in range(20, 85) if not 48 <= y < 48 + wide}
    ground, fire = field(shut=river), (72, 50)
    free, piles = places(ground), [(PILE, PILE_SIDE)]

    def reached(blocks):
        built = {
            tile
            for block in blocks
            for cell in shops.cells(block)
            if cell in free
            for tile in shops.tiles(cell, shops.SIDE)
        }
        return fire in shops.walks([WOOD], ground - built)

    assert not reached(shops.laid(free, ground, [WOOD], piles))
    blocks = shops.laid(free, ground, [WOOD], piles, others={fire, (5, 5)})
    assert reached(blocks) and len(blocks) >= 5
    # who could not get there before is no reason to leave a block out, nor one whose tile the block itself covers
    assert shops.laid(free, ground, [WOOD], piles, others={(5, 5)}) == shops.laid(
        free, ground, [WOOD], piles
    )
    first = shops.laid(free, ground, [WOOD], piles, wanted=4)
    assert shops.laid(free, ground, [WOOD], piles, wanted=4, others={first[0]}) == first


def test_without_wood_to_be_reached_there_is_no_plan():
    ground = field()
    plan, _free = plan_on(ground, wood=[(5, 5)])
    assert plan.blocks == [] and plan.ways == {} and plan.places == [] and plan.store is None


def test_a_place_whose_man_would_be_shut_in_is_left_out():
    # four places around a hole: once all of them stand, the hole has no way out, and nobody lives in it
    ground = field()
    block = (60, 40)
    walls = set(shops.around(block, shops.BLOCK)) | {
        (block[0] + dx, block[1] + dy) for dx in (-1, 8) for dy in (-1, 8)
    }
    plan = shops.Plan([block], places(ground), ground - walls, [WOOD])
    assert plan.ways == {} and plan.places == []


def test_a_lane_stays_free_around_every_block_of_her_stockpile():
    ground = field()
    second = (PILE[0] + PILE_SIDE, PILE[1])
    piles = [(PILE, PILE_SIDE), (second, PILE_SIDE)]
    blocks = shops.laid(places(ground), ground, [WOOD], piles)
    assert len(blocks) > 4
    for block in blocks:
        for pile, side in piles:
            assert shops._gap(block, shops.BLOCK, pile, side) >= shops.LANE
