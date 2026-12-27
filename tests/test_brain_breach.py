"""SamurAI's break-through (ai/brain/breach.py): where slaves fill in a moat, how long that takes, how many of them fall, and
when there is nothing to fill. Small castles drawn by hand."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "breach.py"
spec = importlib.util.spec_from_file_location("samurai_breach", PATH)
breach = importlib.util.module_from_spec(spec)
spec.loader.exec_module(breach)
ways = breach.ways

LEFT, TOP = 190, 190  # where the drawings lie: in the middle of the map
TILE = breach.STROKES * breach.STROKE  # what one man needs for a tile of moat
STEP = breach.PACE
EAST = 2
LAND = {  # a letter of a drawing -> what lies there in the bits of the game, its height, whether one can walk on it
    ".": (0x8000, 8, True),  # grass
    "h": (0x8000, 20, True),  # a hill: one steps up to it, but reaches no water from there
    "#": (0x80, 8, False),  # a rock
    "m": (0x40000000, 0, False),  # a moat
    "w": (0x100, 98, True),  # a high wall
    "g": (0x100, 8, True),  # a gate that stands open
    "b": (0x40000000, 0, False),  # a drawbridge over the moat
    ">": (0x8000, 8, True),  # from here one gets on only to the east
}
BUILT = {"g": (9, 46), "b": (5, 49)}  # the number of the building and its type
HER, HIS = 1, 2


def rows(drawing):
    return [line.strip() for line in drawing.split()]


def land(drawing):
    """The map of ways of a drawing; S, L and other capital letters are marks on the grass."""
    lines = rows(drawing)

    def lies(x, y):
        inside = 0 <= y < len(lines) and 0 <= x < len(lines[0])
        return LAND.get(lines[y][x], LAND["."]) if inside else LAND["#"]

    def word(x, y):
        what, high, open_ = lies(x, y)
        letter = lines[y][x]
        number, kind = BUILT.get(letter, (0, 0))
        steps = 0
        for d, (dx, dy) in enumerate(ways.STEPS):
            _, there, walks = lies(x + dx, y + dy)
            goes = open_ and walks and abs(there - high) <= ways.CLIFF
            steps |= (goes and (letter != ">" or d == EAST)) << d
        return f"{steps:x}:{number}:1:{what:x}:{high}:{kind}"

    right, bottom = LEFT + len(lines[0]) - 1, TOP + len(lines) - 1
    page = [f"tick 1 x0={LEFT} y0={TOP} x1={right} y1={bottom}"]
    page += [" ".join(word(x, y) for x in range(len(lines[0]))) for y in range(len(lines))]
    road = ways.Ways()
    road.read("\n".join(page) + "\n")
    road.owner = {number: HIS for number, _ in BUILT.values()}
    return road


def spot(drawing, mark):
    return next(
        (LEFT + line.index(mark), TOP + y) for y, line in enumerate(rows(drawing)) if mark in line
    )


def opened(drawing, falls=None, keeps=None, start="S"):
    """The Breach from the mark S to the mark L, where his lord stands."""
    lord = spot(drawing, "L")
    keeps = keeps or {HER: (LEFT - 60, TOP), HIS: lord}
    return breach.Breach(land(drawing), spot(drawing, start), [lord], keeps, {HER}, falls)


def fire(drawing, letters, rate):
    """For each cell how many of a squad fall there in 1,000 ticks: so many on these letters, nobody elsewhere."""
    falls = [0.0] * ways.CELLS
    for y, line in enumerate(rows(drawing)):
        for x, letter in enumerate(line):
            if letter in letters:
                falls[ways.cell((LEFT + x, TOP + y))] = rate
    return falls


NARROW = """
    #########
    #...m...#
    #S..m..L#
    #...m...#
    #########
"""
SLIT = """
    #######
    #S.m.L#
    #######
"""
ROW = """
    #########
    #S.mmm.L#
    #########
"""
TWO = """
    ###########
    #S.m...m.L#
    ###########
"""


def x_of(tiles):
    return [x - LEFT for x, _ in tiles]


def test_one_slave_opens_a_moat_one_tile_broad_with_four_strokes():
    bank, water = (LEFT + 2, TOP + 1), (LEFT + 3, TOP + 1)
    assert opened(SLIT).lane(1) == ([(water, bank, TILE)], TILE, 0, [water])


def test_a_broad_moat_he_fills_tile_after_tile_and_steps_onto_what_he_has_filled():
    lane = opened(ROW).lane(1)
    assert x_of(lane.tiles) == [3, 4, 5]
    assert lane.ticks == 3 * TILE + 2 * STEP


@pytest.mark.parametrize(
    ("men", "strokes", "steps"),
    [
        (1, 4, 0),
        (2, 2, 1),  # there is room for one in front, the second comes from a step behind
        (4, 1, 1),
        (9, 1, 1),  # five in front could do it without a step - but no more than five go to a tile
    ],
)
def test_where_there_is_but_one_tile_they_share_the_work(men, strokes, steps):
    assert opened(SLIT).lane(men).ticks == strokes * breach.STROKE + steps * STEP


def test_he_fills_the_tile_from_the_first_land_beside_it_clockwise_from_north():
    (stage,) = opened(NARROW).lane(1).stages
    assert stage == (
        (LEFT + 4, TOP + 1),
        (LEFT + 3, TOP + 2),
        TILE,
    )  # no step from where he comes to


@pytest.mark.parametrize("beside", [".", "w"])
def test_there_is_nothing_to_fill_where_assassins_have_a_way(beside):
    way = """
        #######
        #S.m.L#
        #..?..#
        #######
    """
    assert opened(way.replace("?", "m")).lane(9)
    assert opened(way.replace("?", beside)).lane(9) is None


def test_the_way_counts_that_leads_to_him_not_the_one_that_leads_out():
    assert opened("""
        ########
        #S.m.>L#
        ########
    """).lane(1)


def test_his_open_gate_shuts_before_them_and_they_fill_the_moat_from_outside():
    lane = opened("""
        #########
        #..g...L#
        #S.#...##
        #..m...##
        #########
    """).lane(1)
    assert lane.stages == [((LEFT + 3, TOP + 3), (LEFT + 2, TOP + 3), lane.ticks)]


def test_they_do_not_get_through_his_open_gate_themselves_either():
    lane = opened("""
        ###########
        #..g..m...#
        #S.#..m..L#
        #..m..m...#
        ###########
    """).lane(1)
    assert x_of(stage.order for stage in lane.stages) == [3, 6]
    assert x_of(stage.bank for stage in lane.stages) == [2, 5]


def test_under_a_drawbridge_nobody_fills():
    assert opened(SLIT.replace("m", "b")).lane(9) is None


def test_no_lane_leads_through_rock():
    assert opened(NARROW.replace("m", "#")).lane(9) is None


BEHIND_THE_WATER = """
    #########
    #..mw...#
    #S.mw..L#
    #..mw...#
    #########
"""


def test_assassins_climb_the_wall_behind_from_the_tile_that_was_filled():
    assert x_of(opened(BEHIND_THE_WATER).lane(1).tiles) == [3]


def test_a_wall_before_the_water_keeps_slaves_away():
    assert opened(BEHIND_THE_WATER.replace("mw", "wm")).lane(9) is None


def test_two_moats_take_two_orders_one_after_the_other():
    lane = opened(TWO).lane(1)
    first, second = lane.stages
    assert (x_of([first.order, second.order]), x_of([first.bank, second.bank])) == ([3, 7], [2, 6])
    assert (first.ticks, second.ticks) == (TILE, lane.ticks)


def test_from_one_moat_to_the_next_they_walk():
    walk = 4 * STEP  # from the bank of the first, at 2, to that of the second, at 6
    assert opened(TWO).lane(1).ticks == 2 * TILE + walk


def test_the_second_moat_starts_as_the_first_one_left_it():
    """By hand: three tiles, and four steps from the first bank to the second and one onto the tile that was filled."""
    lane = opened("""
        ############
        #S.m...mm.L#
        ############
    """).lane(1)
    assert x_of(lane.tiles) == [3, 7, 8]
    assert lane.ticks == 3 * TILE + 5 * STEP


def test_who_fell_at_the_first_moat_is_missing_at_the_second():
    at_first, at_both = (fire(TWO, "S", 0.0) for _ in range(2))
    for falls, banks in ((at_first, [2]), (at_both, [2, 6])):
        for x in banks:
            falls[ways.cell((LEFT + x, TOP + 1))] = 10.0
    one, both = (opened(TWO, falls).lane(6) for falls in (at_first, at_both))
    assert 0 < one.lost < both.lost
    strong = [100 * rate for rate in at_both]
    strong[ways.cell((LEFT + 2, TOP + 1))] = 0.0
    assert opened(TWO, strong).lane(6) is None


def test_her_own_moat_nobody_fills():
    lord = spot(NARROW, "L")
    hers = {HER: (LEFT + 3, TOP + 2), HIS: (lord[0] + 30, lord[1])}
    assert opened(NARROW, keeps=hers).lane(9) is None


def test_from_a_high_bank_nobody_reaches_the_water():
    low = """
        #######
        #S.m.L#
        #.hm..#
        #######
    """
    (stage,) = opened(low).lane(1).stages
    assert stage.order == (LEFT + 3, TOP + 1)
    high = low.replace("S.m", "Shm")
    assert opened(high).lane(9) is None


def test_the_way_leads_over_a_low_bank_even_if_it_is_farther():
    b = opened("""
        #########
        #..hm..L#
        #S#####.#
        #.#####.#
        #...m...#
        #########
    """)
    assert [[ways.tile_of(cell) for cell in water] for water, _ in b.moats] == [
        [(LEFT + 4, TOP + 4)]
    ]


def test_water_beside_a_high_bank_only_is_no_work_for_anybody():
    """The second helps the first instead: two strokes each, and he comes from a step behind."""
    lane = opened("""
        ########
        #S.m..L#
        #.##...#
        #.hm...#
        ########
    """).lane(2)
    assert lane.ticks == 2 * breach.STROKE + STEP


def test_at_the_water_counts_the_fire_on_the_land_beside_it():
    near = opened(SLIT, fire(SLIT, ".", 7.0))
    water, start = (ways.cell((LEFT + x, TOP + 1)) for x in (3, 1))
    assert (near.fire(water), near.fire(start)) == (7.0, 0.0)


def test_who_stands_in_front_falls_first_and_the_others_finish_his_tile():
    """By hand: the first has done one stroke when he falls, the second comes from a step behind and does three."""
    crew = breach.Crew(opened(SLIT, fire(SLIT, ".", 3.5)), 2, ways.cell((LEFT + 2, TOP + 1)))
    assert crew.fill(ways.cell((LEFT + 3, TOP + 1)), None, breach.math.inf)
    assert (list(crew.at), crew.lost, crew.tick) == ([1], 1, 3 * breach.STROKE + STEP)


def test_they_fall_as_fast_as_where_the_fire_is_heaviest():
    """The sixth finds no work and stays behind, where nobody shoots."""
    assert opened(SLIT, fire(SLIT, ".", 20.0)).lane(6).lost > 0


def test_who_is_too_few_falls_before_the_moat_is_filled():
    four_a_tile = 20.0  # in the time that one man takes for it
    under_fire = opened(NARROW, fire(NARROW, "S.", four_a_tile))
    assert under_fire.lane(2) is None
    assert 0 < under_fire.lane(20).lost < 20


def test_nobody_falls_where_nobody_shoots():
    assert opened(NARROW, fire(NARROW, "S.", 0.0)).lane(3).lost == 0


def test_the_heavier_the_fire_the_more_of_them_fall():
    lost = [opened(NARROW, fire(NARROW, "S.", rate)).lane(20).lost for rate in (3.0, 10.0, 20.0)]
    assert lost == sorted(set(lost))


def test_they_fill_where_it_is_quickest_and_not_where_it_is_nearest():
    lane = opened("""
        #############
        #S.mmm.....L#
        #.#########.#
        #.....m.....#
        #############
    """).lane(1)
    assert lane.tiles == [(LEFT + 6, TOP + 3)]


@pytest.mark.parametrize(
    "men", [1, 3, 4]
)  # for one it is the last of the orders, for three and four the first
def test_of_all_the_orders_that_lead_over_a_moat_the_quickest_counts(men):
    b = opened("""
        ##############
        #.#..mmm....##
        #Sm..mmm...L##
        #.#..mmm....##
        #.#..mmm....##
        ##############
    """)
    (first, _), (second, _) = b.moats
    ticks = []
    for order in second:
        crew = breach.Crew(b, men, b._bank(b.ground, first[0]))
        assert crew.fill(first[0], b.moats[0][1], breach.math.inf)
        after = crew.sent(b._bank(crew.ground, order))
        assert after.fill(order, None, breach.math.inf)
        ticks.append(after.tick)
    assert b.lane(men).ticks == min(ticks) < max(ticks)


def test_whose_tile_another_has_filled_goes_on_with_the_next_at_once():
    """By hand: two strokes each at the first tile, the last by the one who came a step later, and at the others two each after
    a step."""
    first, others = 2 * breach.STROKE + STEP, 2 * (STEP + 2 * breach.STROKE)
    assert opened(ROW).lane(2).ticks == first + others


def test_they_fill_where_fewest_fall():
    two_ways = """
        #############
        #.....m.....#
        #.#########.#
        #S#########L#
        #.#########.#
        #.....m.....#
        #############
    """
    there = {y: [0.0] * ways.CELLS for y in (1, 5)}
    for y, falls in there.items():
        for x in range(3, 10):
            falls[ways.cell((LEFT + x, TOP + y))] = 5.0
    assert opened(two_ways, there[1]).lane(9).tiles == [(LEFT + 6, TOP + 5)]
    assert opened(two_ways, there[5]).lane(9).tiles == [(LEFT + 6, TOP + 1)]


WIDE = """
    ########
    #..mm..#
    #..mm..#
    #..mm..#
    #S.mm.L#
    #..mm..#
    #..mm..#
    #..mm..#
    ########
"""


def crew_at(men, y, order, drawing=WIDE, falls=None):
    """What so many slaves fill who stand in this row at the water, with the order for a tile in another row."""
    crew = breach.Crew(opened(drawing, falls), 1, ways.cell((LEFT + 2, TOP + y)))
    crew.at = dict.fromkeys(range(men), ways.cell((LEFT + 2, TOP + y)))
    assert crew.fill(ways.cell((LEFT + 3, TOP + order)), None, breach.math.inf)
    return [(x - LEFT, y - TOP) for x, y in crew.land]


@pytest.mark.parametrize(
    ("y", "order"),
    [
        (5, 1),  # the rows cost him, from the first on: 4 3 3 2 3 3 5
        (3, 7),  # 5 4 3 2 3 3 4
    ],
)
def test_a_man_takes_the_tile_near_to_him_and_half_as_much_near_to_that_of_the_order(y, order):
    assert crew_at(1, y, order)[0] == (3, 4)


def test_nobody_helps_another_where_there_is_a_tile_for_each():
    first = crew_at(3, 4, 4)[:3]
    assert (x_of((LEFT + x, y) for x, y in first), len(set(first))) == ([3, 3, 3], 3)


def test_who_is_done_takes_over_the_tile_of_one_who_has_fallen():
    """By hand: one works in each row, and he in the upper one falls just before his last stroke. The other has filled his
    own tile then and does that stroke, before he goes on to the second tile of his row."""
    two_rows = """
        ########
        #..mm..#
        #S.mm.L#
        ########
    """
    assert crew_at(2, 2, 2, two_rows, fire(two_rows, "S.", 1.7)) == [(3, 2), (3, 1), (4, 2)]


@pytest.mark.parametrize(
    ("rate", "fallen", "rounds"),
    [
        (10.0, 1, 1),  # four are left at the tile, one stroke each
        (
            20.0,
            3,
            2,
        ),  # after two of them three are left: the sixth has no work and does not come after
    ],
)
def test_no_more_than_five_work_at_a_tile(rate, fallen, rounds):
    bank, tile = (ways.cell((LEFT + x, TOP + 1)) for x in (2, 3))
    crew = breach.Crew(opened(SLIT, fire(SLIT, ".", rate)), 6, bank)
    crew.at = dict.fromkeys(range(6), bank)
    assert crew.fill(tile, None, breach.math.inf)
    assert (crew.lost, crew.tick) == (fallen, rounds * breach.STROKE)


def test_they_fall_all_over_the_squad_and_not_only_in_front():
    bank, tile = (ways.cell((LEFT + x, TOP + 1)) for x in (2, 3))
    crew = breach.Crew(opened(SLIT, fire(SLIT, "S.", 52.0)), 8, bank)
    crew.fill(tile, None, breach.STROKE + 1)
    assert {man < 4 for man in crew.at} == {True, False}


def test_without_a_way_to_the_bank_the_game_drops_the_order():
    broad = opened(TWO)
    second = ways.cell((LEFT + 7, TOP + 1))
    assert broad._bank(broad.ground, second) is None


def test_a_tile_that_was_begun_keeps_its_strokes_for_the_next_order():
    bank, tile = (ways.cell((LEFT + x, TOP + 1)) for x in (2, 3))
    crew = breach.Crew(opened(SLIT), 1, bank)
    assert not crew.fill(tile, None, 3 * breach.STROKE)
    again = crew.sent(bank)
    assert again.fill(tile, None, breach.math.inf)
    assert again.tick == 2 * breach.STROKE + 2 * breach.STROKE


# --- how far they have come ---


@pytest.mark.parametrize(
    ("now", "through"),
    [
        ("#S.mmm.L#", False),
        ("#S..mm.L#", False),
        ("#S...m.L#", False),
        ("#S.....L#", True),
        ("#S.m...L#", False),  # what is gone behind the water is no way for them
    ],
)
def test_a_lane_is_through_when_the_last_of_the_water_in_it_is_land(now, through):
    castle = opened(ROW)
    ground = castle.reached(land(f"#########\n{now}\n#########"))
    assert castle.through(ground) == through and not castle.open
    # it is asked again and again while they work: what it was told before does not count
    assert not castle.through(castle.reached(land(ROW)))


def test_a_lane_may_wind_and_somebody_else_may_have_dug_beside_it():
    before = """
        ########
        #..mmm.#
        #S.mmm.#
        #..mmmL#
        ########
    """
    castle = opened(before)
    winds = before.replace("#..mmm.#", "#...mm.#").replace("#S.mmm.#", "#S.m..m#")
    assert castle.through(castle.reached(land(winds.replace("#..mmmL#", "#..mm.L#"))))
    broken = winds.replace("#S.m..m#", "#S.mmm.#")
    assert not castle.through(castle.reached(land(broken)))


@pytest.mark.parametrize(("moat", "opens"), [("m", False), (".", True)])
def test_a_castle_assassins_get_into_is_open(moat, opens):
    castle = opened(NARROW.replace("#...m...#", f"#...{moat}...#"))
    assert castle.open == opens and (castle.lane(6) is None) == opens
