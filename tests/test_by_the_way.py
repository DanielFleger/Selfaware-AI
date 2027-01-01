"""What the next workplace of a chain brings, by the way from its own place (ai/run.py: look_ahead, by_its_way, expected,
wood_due), and the huts she gives up (empty_huts). The last part plays the stand-in castle of test_opening.py through."""

import types

import pytest
import test_opening as opening
import test_run as stand_in

run, hands, W = stand_in.run, stand_in.hands, stand_in.W
ground, forest, layout, economy, works = run.ground, run.forest, run.layout, run.economy, run.works
HOME, TABLE, KNOWN = stand_in.HOME, stand_in.TABLE, stand_in.KNOWN
MONTH, YEAR = economy.MONTH_TICKS, economy.PAYBACK_MONTHS * economy.MONTH_TICKS
HUT = TABLE["BT_WOODCUTTERSHUT"]
PRICES = {
    W.WOOD: 1,
    W.STONE: 7,
    W.IRON: 23,
    W.FRUIT: 4,
}  # source: the stand-in's own market, any prices would do
FULL = 9  # source: tests/test_brain_forest.py - logs in a grown tree


def east(tiles):
    """A tile so many tiles east of her keep."""
    return (HOME[0] + tiles, HOME[1])


@pytest.fixture
def her():
    """She holds her place, her opening has stood, her stockpile and her granary lie at her keep."""
    p, _said, notes, bridge, world, _locked = stand_in.seated()
    p.settled, p.opening, p.prices, p.buying = True, False, dict(PRICES), {W.WOOD: 4}
    p.piles, p.stores, p.corners = [HOME], [HOME], {}
    return p, notes, bridge, world


def standing(p, **at):
    """Her buildings stand there: code name without BT_ -> their corners."""
    p.corners = {p.types["BT_" + code]: list(tiles) for code, tiles in at.items()}


def test_the_farther_its_place_the_less_the_next_workplace_brings(her):
    p, *_ = her
    for ware in (W.FRUIT, W.IRON, W.STONE):
        worth = []
        for way in (10, 40, 80):
            p.next_way[ware] = (None, way)
            worth.append(p.value(ware))
        assert worth == sorted(worth, reverse=True) and worth[0] > worth[-1] > 0, ware


def a_month(running, begins, load):
    """Pieces a month on the mean of her first year: from the first load on, half a load still on its way at the end."""
    months = economy.PAYBACK_MONTHS
    return (running * (months - begins / MONTH) + load / 2) / months


def test_what_a_workplace_brings_is_its_pieces_at_their_price_shared_by_its_people(her):
    p, *_ = her
    p.next_way = dict.fromkeys((W.FRUIT, W.IRON, W.STONE), (None, 20))
    fruit = a_month(ground.apples(20), ground.apples_begin(20), ground.APPLE_LOAD)
    assert p.value(W.FRUIT) == pytest.approx(fruit * PRICES[W.FRUIT])
    iron = a_month(ground.iron(20), ground.iron_begins(20), ground.IRON_LOAD)
    crew = works.WORKS[works.IRON_MINE]["crew"]
    assert p.value(W.IRON) == pytest.approx(iron * PRICES[W.IRON] / crew)
    # a quarry takes its masons and the men with the oxen: as many as its way asks for
    stone = a_month(ground.STONE_A_MONTH, ground.stone_begins(20), ground.OX_LOAD)
    crew = works.WORKS[works.QUARRY]["crew"] + ground.oxen_for(20)
    assert p.value(W.STONE) == pytest.approx(stone * PRICES[W.STONE] / crew)


def test_nothing_comes_of_a_workplace_whose_first_load_comes_after_the_year():
    year = economy.PAYBACK_MONTHS
    assert ground.from_the_start(3.0, YEAR + 1, year, 12) == 0
    assert ground.from_the_start(3.0, 0, year, 0) == 3.0
    way = (1, 1)
    half_a_round = works.round_ticks(W.SPEARS, way) / 2
    assert works.from_the_start(W.SPEARS, way, YEAR) == pytest.approx(1 - half_a_round / YEAR)


def test_what_a_woodcutter_brings_is_reckoned_at_the_best_tree_for_the_next_hut(her):
    p, *_ = her
    p.hands.logs, p.reach = {east(30): 1000}, 40
    near = p.woods().brings(east(30))
    kept = near - forest.WOOD_A_ROUND / 2
    assert p.value(W.WOOD) == pytest.approx(kept / economy.PAYBACK_MONTHS * PRICES[W.WOOD])
    p.hands.logs = {}
    assert p.value(W.WOOD) == KNOWN[W.WOOD]


def test_without_a_place_or_before_her_opening_has_stood_her_books_say_it(her):
    p, *_ = her
    assert p.value(W.IRON) == KNOWN[W.IRON]
    p.next_way[W.IRON] = (None, 20)
    assert p.value(W.IRON) != KNOWN[W.IRON]
    p.settled = False
    assert p.value(W.IRON) == KNOWN[W.IRON]


def test_what_did_not_come_in_counts_against_the_next_one(her):
    p, *_ = her
    p.next_way[W.FRUIT] = (None, 20)
    full = p.value(W.FRUIT)
    p.shop_months[W.FRUIT] = [(5, 20.0), (15, 20.0)]
    assert p.value(W.FRUIT) == pytest.approx(full / 2)
    p.shop_months[W.FRUIT] = [(50, 20.0)]  # more than reckoned makes her no bolder
    assert p.value(W.FRUIT) == full
    # wares come in loads: three months without one say little beside nine in which all of it came
    p.shop_months[W.FRUIT] = [(20, 20.0)] * 9 + [(0, 20.0)] * 3
    assert p.value(W.FRUIT) == pytest.approx(full * 9 / 12)


def test_the_way_is_asked_for_once_a_month_and_when_one_more_stands(her, monkeypatch):
    p, *_ = her
    asked = []
    place = {"BT_APPLEFARM": east(15)}
    monkeypatch.setattr(p, "has_site", lambda code: code == "BT_APPLEFARM")
    monkeypatch.setattr(
        p, "nearest_place", lambda tick, code: asked.append(code) or (place[code], HOME)
    )
    for tick in (10, 11, MONTH - 1):
        p.look_ahead(tick)
    assert asked == ["BT_APPLEFARM"] and p.way_of_next(W.FRUIT) == 15
    standing(p, APPLEFARM=[east(15)])
    place["BT_APPLEFARM"] = east(30)
    p.look_ahead(MONTH - 1)
    assert len(asked) == 2 and p.way_of_next(W.FRUIT) == 30
    # no place any more: nobody asks for one again until the month is over
    place["BT_APPLEFARM"] = None
    for tick in (MONTH, MONTH + 1, MONTH + 2):
        p.look_ahead(tick)
    assert len(asked) == 3 and p.way_of_next(W.FRUIT) is None
    assert "BT_APPLEFARM" in p.no_place and "BT_APPLEFARM" in p.full


def test_looking_at_her_far_ground_takes_no_place_away(her, monkeypatch):
    p, *_ = her
    far = [east(-50), east(-62)]
    p.castles, p.reach = {2: HOME, 1: east(200)}, 30
    p.outlying, p.outlying_at = list(far), 0
    taken = set()
    monkeypatch.setattr(p.hands, "place", lambda _farm, spot, *_a: None if spot in taken else spot)
    for _look in range(3):
        assert p.far_field(1, HOME, None) == far[0]
    taken.add(far[0])  # a farm stands there now
    assert p.far_field(1, HOME, None) == far[1]
    assert p.far_field(1, HOME, lambda _place: False) is None


def test_her_month_is_reckoned_from_what_stands_and_is_manned(her):
    p, *_ = her
    standing(p, APPLEFARM=[east(10), east(30)], IRONMINE=[east(10)], QUARRY=[east(20)])
    farmer = works.WORKS["BT_APPLEFARM"]["worker"]
    have = {"BT_APPLEFARM": 2, "BT_IRONMINE": 1, "BT_QUARRY": 1}
    p.since_when(0)
    # they stand since this very tick: nothing can have come yet, and nothing that is missing speaks against them
    first = p.expected(0, have, {farmer: 2})
    assert first[W.FRUIT] == first[W.IRON] == first[W.STONE] == 0
    bearing = ground.apples(10) + ground.apples(30)
    p.since_when(MONTH)  # the tick each was first seen at stays
    ripe = ground.apples_begin(10)
    assert p.expected(ripe - 1, have, {farmer: 2})[W.FRUIT] == 0
    assert p.expected(ripe, have, {farmer: 2})[W.FRUIT] == pytest.approx(bearing)
    assert p.expected(ripe, have, {farmer: 1})[W.FRUIT] == pytest.approx(bearing / 2)
    for code, ware, whole in (
        ("BT_IRONMINE", W.IRON, ground.iron(10)),
        ("BT_QUARRY", W.STONE, ground.STONE_A_MONTH),
    ):
        work = works.WORKS[code]
        staff = {work[key]: work["crew"] for key in ("worker", "helper") if key in work}
        assert p.expected(YEAR, have, staff)[ware] == pytest.approx(whole), code


def test_her_wood_is_due_load_by_load_from_the_tick_each_hut_stood(her):
    p, *_ = her
    cutter = works.WORKS["BT_WOODCUTTERSHUT"]["worker"]
    have, staff = {"BT_WOODCUTTERSHUT": 2}, {cutter: 2}
    p.hands.logs = {}
    assert p.wood_due(MONTH, have, staff) is None  # she knows no tree
    near, late = east(20), (HOME[0] + 20, HOME[1] + 30)
    p.cutting = forest.Season()  # nothing of the list her place came with
    p.hands.logs = {(x + 1, y + 4): 1000 for x, y in (near, late)}
    standing(p, WOODCUTTERSHUT=[near])
    p.since_when(0)
    standing(p, WOODCUTTERSHUT=[near, late])
    p.since_when(6 * MONTH)
    due = [p.wood_due(month * MONTH, have, staff) for month in range(1, 25)]
    doors = dict(zip(layout.hut_doors([near, late]), (0, 6 * MONTH), strict=True))
    whole = forest.Season().until(24 * MONTH, p.hands.logs, [HOME], doors)
    assert sum(due) == whole > 0 and due[0] == 0 and set(due) <= {0, 18, 36}
    # with half of the men gone half of it is due
    p.cutting = forest.Season()
    halved = sum(p.wood_due(month * MONTH, have, {cutter: 1}) for month in range(1, 25))
    assert halved == pytest.approx(whole / 2)


@pytest.mark.parametrize("way, oxen", [(20, 1), (120, 2)])
def test_a_quarry_gets_as_many_oxen_as_its_way_asks_for(her, way, oxen):
    p, *_ = her
    assert min(works.OXEN_PER_QUARRY, ground.oxen_for(way)) == oxen
    p.next_way[W.STONE] = (None, way)
    p.stone_piles, p.tethers = [(east(30), ground.OX_LOAD)], []  # a load waits there
    while p.piles_without_ox():
        p.tethers = [*p.tethers, east(31)]
    assert len(p.tethers) == oxen


WOODED, BARE = east(20), east(60)  # where a hut has trees at its door, and where it has none left


@pytest.fixture
def cutting(her, monkeypatch):
    """Two huts: trees without end at the one, none in reach of the other but those. A farmer brings a thousand gold."""
    p, notes, bridge, _world = her
    p.hands.logs = {(WOODED[0] + 1, WOODED[1] + 4): 1000}  # logs without end
    p.huts, p.hut_numbers = [WOODED, BARE], {WOODED: 51, BARE: 52}
    p.elsewhere = (1000.0, 5)
    monkeypatch.setattr(p, "foe_near", lambda *_a: False)
    counts = {"peasants": 0, "open_jobs": 0, "population": 100}
    monkeypatch.setattr(run.economy, "counted", lambda *_a: counts)
    monkeypatch.setattr(p, "wood_budget", lambda picture, *_a: picture["wood"])

    def look(tick=MONTH, store=50, **now):
        counts.update(now)
        p.empty_huts({"tick": tick}, {"wood": store}, None)
        return [c["abreissen"]["nr"] for c in bridge.sent if "abreissen" in c]

    return p, notes, look


def test_the_hut_she_loses_least_by_is_given_up_and_the_one_at_the_trees_stays(cutting):
    p, notes, look = cutting
    lost = p.hut_losses()
    assert lost[0] > lost[1]
    # between what the two bring her
    gold = [p.wood_gold(wood, 0) / economy.PAYBACK_MONTHS for wood in lost]
    p.elsewhere = (sum(gold) / 2 + 1, 0)
    assert look() == [52]
    given_up = [e["huts"] for e in notes.of("event") if e["name"] == "huts_given_up"]
    assert given_up == [[list(BARE)]] and p.huts == [WOODED] and p.hut_numbers == {WOODED: 51}


@pytest.mark.parametrize("bare, gone", [(5, [52, 51]), (1, [52]), (0, [52])])
def test_while_gold_lies_idle_as_many_huts_go_at_once_as_there_are_bare_places_for_workshops(
    cutting, monkeypatch, bare, gone
):
    p, notes, look = cutting
    p.idle = True
    monkeypatch.setattr(p, "bare_shops", lambda: bare)
    assert look() == gone
    given_up = [e["huts"] for e in notes.of("event") if e["name"] == "huts_given_up"]
    assert len(given_up) == 1 and len(given_up[0]) == len(gone)


def test_while_gold_lies_idle_the_price_of_the_new_workplace_keeps_no_man_at_his_hut(cutting):
    p, _notes, look = cutting
    least = min(p.wood_gold(wood, 0) for wood in p.hut_losses()) / economy.PAYBACK_MONTHS
    # so much more a month pays for another hut, and not for a workplace of a hundred pieces of wood beside it
    hut = p.cost[run.growth.HUT] * p.wood_price() / economy.PAYBACK_MONTHS
    p.elsewhere = (least + 2 * hut, 100)
    assert look(store=200) == []
    p.idle = True
    assert look(store=200) == [52]


def test_of_two_huts_at_the_same_trees_one_goes_before_the_only_one_at_poorer_trees(cutting):
    p, _notes, look = cutting
    # what two share feeds one of them nearly as well; the other tree stands far from her stockpile and is its hut's alone
    twins = [east(20), east(23)]
    p.hands.logs = {(twins[0][0] + 3, twins[0][1] + 3): FULL + 3, (BARE[0] + 1, BARE[1] + 4): 1000}
    p.huts, p.hut_numbers = [*twins, BARE], {twins[0]: 51, twins[1]: 53, BARE: 52}
    alone, lost = p.woods().brought, p.hut_losses()
    assert min(alone[:2]) > alone[2] and max(lost[:2]) < lost[2]
    assert look()[0] in (51, 53)


@pytest.mark.parametrize("more, builds", [(1000.0, None), (0.01, run.growth.HUT)])
def test_her_man_waits_for_the_farm_that_is_held_back_instead_of_a_hut_she_would_tear_down(
    her, monkeypatch, more, builds
):
    p, *_ = her
    hut = (run.growth.HUT, {"why": "worth"})

    def second_choice(*_a, **_more):
        p.elsewhere = None  # the next best one without her apples
        return hut

    monkeypatch.setattr(p, "choice", second_choice)
    monkeypatch.setattr(p, "orchard", lambda _tick: (False, False))
    monkeypatch.setattr(p, "passed_over", set)
    monkeypatch.setattr(p, "next_of_opening", lambda *_a: None)
    monkeypatch.setattr(p, "owing", lambda s: s)
    monkeypatch.setattr(p, "next_hut", lambda _picture: 3.0)
    monkeypatch.setattr(
        run.economy,
        "next_build",
        lambda _p, _s, _c, held, wanted: None if wanted in held else wanted,
    )
    p.elsewhere = (3.0 + more, 5)
    code, _named, _begins = p.grows({}, {}, 0, (run.growth.APPLE_FARM, {}))
    assert code == builds


def test_the_next_one_is_weighed_when_the_man_of_the_last_has_come_to_her_fire(cutting):
    _p, _notes, look = cutting
    assert look() == [52] == look() == look(tick=MONTH + 50)
    assert look(peasants=1) == [52]  # there he is: he gets his workplace first
    assert look(peasants=0) == [52, 51]


def test_a_man_who_was_never_seen_at_the_fire_holds_her_back_no_longer_than_the_month(cutting):
    _p, _notes, look = cutting
    assert look() == [52] and look(tick=2 * MONTH) == [52, 51]


@pytest.mark.parametrize(
    "now",
    [
        {"peasants": 3},  # somebody sits idle: nobody is missing anywhere
        {"population": run.growth.OPENING_PEOPLE},  # her opening would order the same hut again
        {"store": 4},  # not the wood for the workplace he is to go to
    ],
)
def test_no_hut_is_given_up_where_that_gains_nothing(cutting, now):
    _p, _notes, look = cutting
    assert look(**now) == []


def test_no_hut_is_given_up_with_an_enemy_near_or_without_a_better_workplace(cutting, monkeypatch):
    p, _notes, look = cutting
    p.elsewhere = None
    assert look() == []
    p.elsewhere = (1000.0, 5)
    monkeypatch.setattr(p, "foe_near", lambda *_a: True)
    assert look() == []


def test_a_little_more_elsewhere_is_not_worth_two_buildings(cutting):
    p, _notes, look = cutting
    p.huts, p.hut_numbers = [WOODED], {WOODED: 51}
    gold = p.wood_gold(p.hut_losses()[0], 0) / economy.PAYBACK_MONTHS
    both = (5 + p.cost[run.growth.HUT]) * p.wood_price() / economy.PAYBACK_MONTHS
    p.elsewhere = (gold + both - 0.01, 5)
    assert look() == []
    p.elsewhere = (gold + both + 0.01, 5)
    assert look() == [51]


def test_wood_she_uses_is_worth_what_she_pays_and_the_rest_what_the_market_gives(her):
    p, *_ = her
    months, buy = economy.PAYBACK_MONTHS, p.wood_price()
    assert p.wood_gold(100, 0) == 100 * buy  # no month behind her: she needs all of it
    p.wood_used = [10, 30]  # twenty a month
    assert p.wood_gold(100, 0) == 100 * buy
    assert p.wood_gold(100, 20 * months - 40) == 40 * buy + 60 * PRICES[W.WOOD]
    assert p.wood_gold(100, 20 * months) == 100 * PRICES[W.WOOD]


def test_with_more_wood_coming_than_she_uses_no_further_hut_is_wanted_for_it(her, monkeypatch):
    p, *_ = her
    market = {"buildings": {economy.MARKET_TYPE: 1}}
    p.wood_used = [100]
    monkeypatch.setattr(p, "wood_coming", lambda: 0.0)
    short = p.dear(market, {W.WOOD: 3.0})[W.WOOD]
    monkeypatch.setattr(p, "wood_coming", lambda: 100.0 * economy.PAYBACK_MONTHS)
    assert short == pytest.approx(3.0 * p.wood_price() / PRICES[W.WOOD])
    assert p.dear(market, {W.WOOD: 3.0})[W.WOOD] == pytest.approx(3.0)


def test_huts_torn_down_for_a_workshop_are_not_torn_down_a_second_time(cutting):
    p, _notes, look = cutting
    p.to_clear = BARE
    p.clear_ground({"tick": MONTH}, {"wood": 50}, None)
    assert p.hut_numbers == {WOODED: 51} and p.huts == [WOODED]
    assert look() == [52, 51]


def test_the_hut_stands_as_near_to_its_tree_as_the_ground_lets_it(her, monkeypatch):
    p, *_ = her
    tree, door = east(30), layout.HUT_DOOR
    p.hands.logs, p.reach = {tree: 1000}, 40
    beside = (tree[0] - door[0] - 1, tree[1] - door[1])
    farther = [(beside[0] - tiles, beside[1]) for tiles in (1, 2, 3)]
    monkeypatch.setattr(p, "allowed", lambda _code: None)
    monkeypatch.setattr(p.hands, "every_place", lambda *_a: [*farther, beside])
    assert p.hut_place() == (beside, tree)
    monkeypatch.setattr(p.hands, "every_place", lambda *_a: farther)
    assert p.hut_place() == (farther[0], tree)


def test_of_several_good_trees_the_one_where_a_hut_fits_beside_it_wins(her, monkeypatch):
    p, *_ = her
    near, far, door = east(28), east(32), layout.HUT_DOOR
    p.hands.logs, p.reach = {near: 1000, far: 1000}, 40
    corner = (near[0] - door[0], near[1] - door[1])
    off, beside = (corner[0] - 6, corner[1]), (far[0] - door[0] + 1, far[1] - door[1])
    monkeypatch.setattr(p, "allowed", lambda _code: None)
    monkeypatch.setattr(
        p.hands, "every_place", lambda _hut, spot, *_a: [off] if spot == corner else [beside]
    )
    assert p.hut_trees()[0][1] == near
    assert p.hut_place() == (beside, far)


# --- the stand-in castle, played through ---

CODE = opening.CODE


class Cutters(opening.Castle):
    """Her woodcutters bring what forest.py says of their huts, load by load."""

    def __init__(self, **more):
        super().__init__(**more)
        self.season, self.stood = forest.Season(), {}

    def tick(self):
        super().tick()
        if self.now % 100:
            return
        huts = [tuple(b[2:4]) for b in self.standing if CODE.get(b[1]) == run.growth.HUT]
        for corner in huts:
            self.stood.setdefault(corner, self.now)
        doors = {layout.hut_doors([at])[0]: self.stood[at] for at in huts}
        logs = {tuple(tree): FULL for tree in self.forest}
        self.wood += int(self.season.until(self.now, logs, [self.pile or HOME], doors))


@pytest.fixture(scope="module")
def played():
    """The castle after its opening and some months more, and what she asked of the game on the way."""
    castle = Cutters(guards=6)
    p, said = opening.playing(castle)
    opening.play(castle, p, 60)  # she has taken her place
    asked = types.SimpleNamespace(trees=[], full=[], elsewhere=[], weighed=[])
    tree_list, books, choice, empty = p.hands.tree_list, p.books, p.choice, p.empty_huts

    def reading(read_file):
        asked.trees.append(castle.now // MONTH)
        return tree_list(read_file)

    def closing(view, picture):
        p.full_trees.add("felled")  # a tree she passed over last month
        before = p.month and p.month["index"]
        books(view, picture)
        if before is not None and p.month["index"] != before:
            asked.full.append(set(p.full_trees))

    def choosing(*args, **more):
        chosen = choice(*args, **more)
        if p.settled:
            asked.elsewhere.append((p.elsewhere, p.value(W.WOOD)))
        return chosen

    def weighing(*args):
        asked.weighed.append(castle.now)
        empty(*args)

    p.hands.tree_list, p.books, p.choice = reading, closing, choosing
    p.empty_huts = weighing
    opening.play(castle, p, 6 * MONTH + 100)
    return castle, p, said, asked


def test_every_month_she_reads_the_trees_and_asks_again_for_the_ones_passed_over(played):
    _castle, _p, _said, asked = played
    assert set(range(1, 7)) <= set(asked.trees)
    assert asked.full and not any(asked.full)


def test_what_came_and_what_was_due_go_into_her_books_side_by_side(played):
    _castle, p, _said, _asked = played
    books = p.shop_months[W.WOOD]
    assert len(books) >= 5 and sum(due for _came, due in books) > run.TOLD_BY
    # her woodcutters worked as reckoned: she believes all of it, though the first months brought nothing
    assert p.delivered(W.WOOD) > 0.8, books
    # and nobody carries her apples here (what her people eat never leaves this granary, and that reads as brought)
    assert p.shop_months[W.FRUIT][-1][1] > 0 and p.delivered(W.FRUIT) < 0.6


def test_she_knows_the_way_of_her_next_farm(played):
    _castle, p, _said, _asked = played
    assert p.settled and p.way_of_next(W.FRUIT) is not None


def test_the_best_other_workplace_is_never_one_more_hut(played):
    _castle, _p, _said, asked = played
    others = [(other[0], wood) for other, wood in asked.elsewhere if other]
    assert others and all(gold != pytest.approx(wood) for gold, wood in others)


def test_she_weighs_her_huts_month_by_month(played):
    _castle, _p, _said, asked = played
    assert set(range(1, 6)) <= {now // MONTH for now in asked.weighed}
