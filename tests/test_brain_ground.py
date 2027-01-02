"""Where her stockpile, her granary, her farms and her houses go (ai/brain/ground.py), on small maps drawn for the test.

Daniel 25.12.2026: the stockpile at once, as near as can be to iron, stone and wood, with enough room for proper workshops
beside it."""

import importlib.util
import math
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "ground", os.path.join(HERE, "..", "ai", "brain", "ground.py")
)
ground = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ground)

HOME, TODAY = (100, 100), (107, 102)
WIDE = 121  # signs a row: the ground 60 tiles around her keep
LOW = (HOME[0] - 60, HOME[1] - 60)
PRICES = {"wood": 4, "stone": 7, "iron": 23, "fruit": 4}
FAR_KEEP = [(300, 300)]


def patch(corner, wide, high):
    return [(corner[0] + i, corner[1] + j) for i in range(wide) for j in range(high)]


def drawn(size, shut=(), only=None):
    """The bridge's map of places for a building of this size: nothing stands on a `shut` tile; with `only`, a list of
    (corner, side) squares, it has to lie inside one of them."""
    shut, rows = set(shut), []
    for y in range(LOW[1], LOW[1] + WIDE):
        row = ""
        for x in range(LOW[0], LOW[0] + WIDE):
            free = only is None or any(
                a <= x and x + size <= a + side and b <= y and y + size <= b + side
                for (a, b), side in only
            )
            free = free and not any(
                (x + i, y + j) in shut for i in (0, size - 1) for j in (0, size - 1)
            )
            row += "+" if free else "0"
        rows.append(row)
    return rows


KEEP_GROUND = patch(
    (HOME[0] - 1, HOME[1] - 1), 15, 15
)  # her keep, its fire and the stockpile beside it
FIELDS = [((130, 100), 40)]  # fertile ground east of her keep: 40 x 40 tiles from (130,100) on


def land(ore=(), shut=(), fields=FIELDS, areas=None, joined=None):
    return ground.Land(
        LOW,
        drawn(5, list(shut) + KEEP_GROUND),
        drawn(10, list(shut) + KEEP_GROUND, fields),
        ore,
        areas,
        joined,
    )


def grove(corner, number=12):
    return [(corner[0] + 3 * (i % 4), corner[1] + 3 * (i // 4)) for i in range(number)]


STONE, IRON = patch((70, 125), 12, 12), patch((84, 128), 8, 8)
TREES = grove((78, 112))


def worth(trees=TREES, stone=STONE, iron=IRON, worker=8):
    return ground.Worth(trees, stone, iron, PRICES, worker)


def divided(where=None, value=None, others=FAR_KEEP, stands=None):
    where = where or land(STONE + IRON)
    return ground.divided(where, value or worth(), TODAY, HOME, others, stands)


def test_her_stockpile_goes_between_wood_stone_and_iron_with_room_around_it():
    plan = divided()
    x, y = plan["stockpile"]
    assert plan["moves"] and plan["gold"] > plan["before"] + ground.BETTER
    for ware in (TREES[0], STONE[70], IRON[30]):
        assert ground.side((x, y), ware) < 0.7 * ground.side(TODAY, ware)
    assert ground.side((x, y), HOME) <= ground.SEARCH
    covered = set(patch((x, y), 5, 5))
    assert not covered & set(STONE + IRON)
    around = patch((x - 8, y - 8), 21, 21)
    assert sum(1 for at in around if at not in set(STONE + IRON + KEEP_GROUND)) >= 0.6 * 441


@pytest.mark.parametrize("missing", ["iron", "stone", "trees"])
def test_a_map_without_one_of_the_wares_is_reckoned_by_the_others(missing):
    value = worth(**{missing: ()})
    ore = [] if missing == "trees" else (STONE if missing == "iron" else IRON)
    plan = divided(land(ore), value)
    assert plan["gold"] >= plan["before"]
    assert plan["moves"]


def test_where_no_place_is_better_her_stockpile_stays():
    beside = [(TODAY[0] + 2 * i, TODAY[1] + 5) for i in range(12)]
    plan = divided(land(), worth(trees=beside, stone=(), iron=()))
    assert not plan["moves"] and plan["stockpile"] == TODAY
    nothing = divided(land(), worth(trees=(), stone=(), iron=()))
    assert not nothing["moves"] and nothing["gold"] == nothing["before"] == 0


def test_of_places_that_bring_nearly_the_same_she_takes_the_one_nearest_to_her_keep():
    places = [((60, 100), 200), ((80, 100), 195), ((90, 100), 150)]
    assert ground.stockpile(places, 100, HOME) == (80, 100)
    # what the move itself costs has to come back
    assert ground.stockpile(places, 200 - ground.BETTER, HOME) is None
    assert ground.stockpile(places, 199 - ground.BETTER, HOME) is not None


def test_a_place_nearer_to_another_keep_is_not_hers():
    plan = divided()
    assert ground.near_her(plan["stockpile"], HOME, FAR_KEEP)
    foe = [(60, 130)]  # beside the stone
    other = divided(others=foe)
    assert all(
        ground.side(other["stockpile"], keep) >= 1.5 * ground.side(other["stockpile"], HOME)
        for keep in foe
    )


def test_every_place_she_weighs_is_near_her_keep_off_the_ore_and_has_room_around_it():
    ore = patch((78, 90), 3, 3)  # a small field, in the middle of good ground
    cliff = patch((50, 118), 100, 40)  # nothing can be built from there on
    where = land(ore, shut=cliff)
    places = [
        corner for corner, _gold in ground.places_for_a_stockpile(where, worth(), HOME, FAR_KEEP)
    ]
    closed = set(ore + cliff + KEEP_GROUND)
    beside_the_ore = [p for p in places if ground.side(p, (78, 90)) <= 6]
    assert beside_the_ore and max(ground.side(p, HOME) for p in places) > ground.SEARCH - 3
    for x, y in places:
        assert ground.side((x, y), HOME) <= ground.SEARCH
        assert not set(patch((x, y), 5, 5)) & closed
        around = patch((x - 8, y - 8), 21, 21)
        assert sum(at not in closed for at in around) >= ground.ROOM * len(around)


def test_no_store_of_hers_goes_where_archers_at_an_enemys_keep_reach_it():
    """Her ore and her fields lie towards him: without archers there both stores go to them."""
    him, reach = (40, 100), 54
    where, value = land(STONE + IRON, fields=[((62, 70), 40)]), worth()
    without = ground.divided(where, value, TODAY, HOME, [him])
    plan = ground.divided(where, value, TODAY, HOME, [him], archers=[(him, reach)])
    for store in ("stockpile", "granary"):
        assert math.dist(without[store], him) < reach < math.dist(plan[store], him)


def test_where_archers_reach_her_keep_her_stores_come_no_nearer_to_them():
    him = (60, 100)
    where = land(STONE + IRON, fields=[((62, 70), 30), ((115, 70), 40)])
    plan = ground.divided(where, worth(), TODAY, HOME, [him], archers=[(him, 54)])
    assert plan["granary"] is not None
    for store in ("stockpile", "granary"):
        assert math.dist(plan[store], him) >= math.dist(HOME, him)


def test_a_place_in_their_reach_but_as_far_from_them_as_her_keep_is_good_enough():
    """They reach her keep and all the ground she has: a granary she needs all the same."""
    him = (60, 100)
    where = ground.Land(LOW, drawn(5, only=[((106, 90), 10)]), drawn(10, only=[((90, 60), 60)]))
    orchards = ground.farm_places(where, HOME, [him])
    chosen = ground.granary(where, orchards, HOME, [him], archers=[(him, 54)])
    assert chosen is not None and math.dist(HOME, him) <= math.dist(chosen, him) < 54


def test_the_ten_nearest_trees_count_and_a_quarry_never_less_than_nothing():
    here = (78, 108)
    assert worth(trees=TREES + grove((20, 20), 40)).of(here) == worth().of(here)
    # its oxen would cost more than its stone brings: such a quarry is not built, and speaks against no place
    dear = worth(trees=(), iron=(), worker=60)
    assert dear.of((140, 60))[0] == 0 < worth(trees=(), iron=(), worker=8).of((80, 125))[0]


def test_ground_her_people_cannot_walk_to_counts_as_closed():
    areas = [[7 if LOW[1] + j < 108 else 8 for _i in range(WIDE)] for j in range(WIDE)]
    middle = (TODAY[0] + 2, TODAY[1] + 2)
    plan = divided(land(STONE + IRON, areas=areas, joined=middle))
    assert plan["stockpile"][1] + 2 < 108
    assert all(field[1] + 5 < 108 for field in plan["fields"])


def test_her_farms_lie_around_her_granary_on_fertile_ground_and_apart():
    plan = divided()
    squares = [(field, 10) for field in plan["fields"]] + [ground.ring(plan["granary"])]
    assert len(plan["fields"]) >= 9
    for i, (a, size) in enumerate(squares):
        assert all(ground.apart(a, size, *other) for other in squares[i + 1 :])
        assert ground.apart(a, size, *ground.yard(plan["stockpile"]))
    for x, y in plan["fields"]:
        assert 130 <= x and x + 10 <= 170 and 100 <= y and y + 10 <= 140
    far = [ground.side(field, plan["granary"]) for field in plan["fields"][:7]]
    assert sum(far) / 7 < 15


def granary_and_the_best(fields, kept=None):
    """(her granary, its harvest, the place with the richest one, that harvest), the last two by trying every place."""
    where = land(fields=fields)
    orchards = ground.farm_places(where, HOME, FAR_KEEP)
    chosen = ground.granary(where, orchards, HOME, FAR_KEEP, kept)
    every = [
        (ground.harvest(place, orchards), place)
        for place in where.corners(where.places, 6)
        if ground.near_her(place, HOME, FAR_KEEP)
    ]
    best, place = max(every)
    return chosen, ground.harvest(chosen, orchards), place, best


def test_her_granary_stands_where_nearly_the_most_apples_come_in_and_no_farther_than_that_takes():
    """A long strip of fertile ground that begins beside her keep: at its near end only half of the farms are close."""
    strip = [((112, 70 + 10 * i), 10) for i in range(6)] + [((122, 60), 40)]
    chosen, brings, place, best = granary_and_the_best(strip)
    assert brings >= ground.NEARLY * best
    assert ground.side(chosen, HOME) <= ground.side(place, HOME)


def test_a_place_beside_her_keep_far_from_the_fields_does_not_get_her_granary():
    """Only two places are free for it: one beside her keep, one at the edge of the fertile ground."""
    beside, at_the_fields = (112, 100), (133, 100)
    where = ground.Land(
        LOW, drawn(5, only=[(beside, 5), (at_the_fields, 5)]), drawn(10, only=[((140, 90), 40)])
    )
    orchards = ground.farm_places(where, HOME, FAR_KEEP)
    assert ground.granary(where, orchards, HOME, FAR_KEEP) == at_the_fields


def test_her_granary_keeps_off_the_ground_around_her_stockpile():
    free = granary_and_the_best(FIELDS)[0]
    yard = ground.yard((free[0] - 1, free[1] - 1))
    chosen = granary_and_the_best(FIELDS, yard)[0]
    assert ground.apart(*ground.ring(chosen), *yard)


def test_where_both_want_the_same_ground_the_granary_gives_way_if_that_brings_more():
    """Two fields alike, one of them around her trees: the granary would take the nearer one first."""
    west, east = ((60, 85), 40), ((130, 85), 40)
    trees = grove((76, 102))
    where = land(fields=[west, east])
    first = ground.granary(where, ground.farm_places(where, HOME, FAR_KEEP), HOME, FAR_KEEP)
    plan = divided(where, worth(trees=trees, stone=(), iron=()))
    assert first[0] < HOME[0] < plan["granary"][0]
    assert ground.side(plan["stockpile"], trees[5]) < 8


def test_her_stockpile_leaves_the_granary_its_ground():
    places = [((80, 100), 200), ((90, 130), 190)]
    assert ground.stockpile(places, 100, HOME) == (80, 100)
    assert ground.stockpile(places, 100, HOME, store=(86, 104)) == (90, 130)


def test_without_fertile_ground_there_is_no_place_for_a_granary():
    plan = divided(land(STONE + IRON, fields=[]))
    assert plan["granary"] is None and plan["fields"] == []
    assert plan["moves"]


def test_fertile_ground_at_the_enemys_keep_is_left_to_him():
    assert divided(others=[(150, 120)])["granary"] is None


def test_a_farm_keeps_ten_tiles_off_the_ore():
    ore = patch((150, 120), 2, 2)
    places = ground.farm_places(land(ore), HOME, FAR_KEEP)
    assert places
    assert all(x + 20 <= 150 or x - 10 > 151 or y + 20 <= 120 or y - 10 > 121 for x, y in places)


def test_the_granary_she_has_stays_where_it_is():
    plan = divided(stands=(140, 110))
    assert plan["granary"] == (140, 110)
    assert ground.apart(*ground.yard(plan["stockpile"]), *ground.ring((140, 110)))


def test_a_stockpile_on_her_best_fields_has_to_bring_more_than_they_do():
    """Wood in the middle of the only fertile ground: the farms are worth more than the shorter way."""
    here = [((112, 100), 30)]
    trees = grove((124, 112))
    plan = divided(land(fields=here), worth(trees=trees, stone=(), iron=()))
    kept = ground.yard(plan["stockpile"])
    assert all(ground.apart(field, 10, *kept) for field in plan["fields"])
    assert len(plan["fields"]) >= 6


def test_her_houses_go_where_nothing_else_needs_the_ground():
    plan = divided()
    spot = plan["quarter"]
    assert ground.side(spot, HOME) == ground.QUARTER_OFF
    taken = [ground.yard(plan["stockpile"]), ground.ring(plan["granary"])]
    taken += [(field, 10) for field in plan["fields"]]
    assert all(ground.apart(spot, 1, *square) for square in taken)


def test_an_inn_stands_between_her_stockpile_and_her_keep_outside_the_yard():
    spot = ground.beside_the_yard((60, 100), HOME, 5)
    assert ground.apart(spot, 1, *ground.yard((60, 100)))
    assert 62 < spot[0] < HOME[0] and ground.side(spot, (62, 102)) < ground.side(spot, HOME)
    assert ground.beside_the_yard((106, 102), HOME, 5) == HOME


def test_what_a_way_costs_by_ware():
    """The rounds of Daniel's matches of 25.12.2026 (belege/2026-12-25_eroeffnung)."""
    assert ground.wood(43) == pytest.approx(2.5, abs=0.05)
    assert ground.iron(20) == ground.iron(45) == pytest.approx(0.708, abs=0.001)
    assert ground.iron(60) < ground.iron(47)
    assert ground.oxen(50) > 1 > ground.oxen(15)
    assert ground.oxen(30) == pytest.approx(ground.oxen(30, ground.VANILLA))
    assert ground.apples(7) > 3 and ground.apples(45) == 1.5
