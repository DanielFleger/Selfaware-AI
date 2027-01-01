"""Her workshops, played through (ai/run.py, Player.lay_out): a town in which the ticks pass, whose list of buildings names
every door, whose map of ways knows what stands, and whose huts can be torn down.

Daniel 25.12.2026, watching her castle: her workshops stood wherever there was room."""

import itertools

import pytest
import test_opening as opening
import test_run as stand_in

run, hands, W = opening.run, opening.hands, opening.W
shops, works, economy = run.shops, run.works, run.economy
HOME, TABLE, SIDE = opening.HOME, opening.TABLE, opening.SIDE
HOVEL, HUT, FLETCHER, POLETURNER, ARMOURY = 1, 3, 12, 14, 11
SHOPS = (FLETCHER, POLETURNER)
MONTH = economy.MONTH_TICKS
RICH = 6000  # more gold than all her workshops cost, and less than lies idle (Player.idle_gold)
IDLE = 40000
# every other chain brings next to nothing, and her fletchers are set to crossbows
CROSSBOWS = {"known": dict.fromkeys(stand_in.KNOWN, 0.1), "retool": True}


@pytest.fixture(autouse=True, scope="module")
def told():
    """What her other chains bring is what CROSSBOWS tells her, not what her reckoning by the way says
    (Player.by_its_way, tests/test_by_the_way.py): these tests are about where her workshops go."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(run.Player, "by_its_way", lambda self, ware: None)
        yield


# the ticks at which her workshops come in the tests that use it are those of a castle that raises eight archers first
archers_due = opening.stand_in.archers_due


class Town(opening.Castle):
    """Trees, stone and iron lie 25 to 50 tiles from her keep, so that her stockpile goes there; her farms' fields lie on
    the other side, and nobody goes hungry. `rich`: the gold that comes in at tick 1000. `mute`: the months in which
    the map of free places stays out. `swallows`: so many orders for a workshop the game takes and never carries out, the
    first ones from the tick `after` on."""

    def __init__(self, rich=RICH, mute=(), swallows=0, after=0, **more):
        more = {"stone": opening.STONE, "iron": opening.IRON, "bare": True, **more}
        more.setdefault("fields", [((HOME[0] + 10, HOME[1] - 30), (HOME[0] + 60, HOME[1] + 30))])
        super().__init__(**more)
        self.rich, self.mute, self.wood_land = rich, set(mute), set()
        self.gone = []  # (tick, type, corner) of the buildings torn down
        self.swallows, self.after, self.swallowed = swallows, after, []  # (tick, corner)
        # when she asked for the ground of her workshops, and whether her opening stood then
        self.asked_for_shops = []

    def tick(self):
        super().tick()
        self.food = 400
        if self.now == 1000:
            self.gold += self.rich

    def set_building(self, number, mapper, corner):
        if self.swallows and self.now >= self.after and opening.KIND[mapper] in SHOPS:
            self.swallows -= 1
            self.swallowed.append((self.now, corner))
            return
        super().set_building(number, mapper, corner)

    def put(self, kind, corner):
        """A building of hers that stands there from now on."""
        self.standing.append([next(self.numbers), kind, corner[0], corner[1], self.now])
        self.taken |= shops.tiles(corner, SIDE[kind])

    def grow(self, corner, side):
        """A wood on the ground that is free in this square: people walk through it, and nothing can be built there."""
        self.wood_land = shops.tiles(corner, side) - self.taken
        self.taken |= self.wood_land

    def fell(self):
        self.taken -= self.wood_land
        self.wood_land = set()

    def corners_of(self, *kinds):
        return [(b[2], b[3]) for b in self.standing if b[1] in kinds]

    def tear_down(self, number):
        for b in [b for b in self.standing if b[0] == number]:
            self.standing.remove(b)
            self.taken -= shops.tiles((b[2], b[3]), SIDE[b[1]])
            self.gone.append((self.now, b[1], (b[2], b[3])))
            self.wood += stand_in.COSTS[b[1]] // 2
            for man in self.people:
                if man[4] == number:
                    man[1:] = [opening.PEASANT, stand_in.AT_THE_FIRE, None, None]
            return
        super().tear_down(number)

    def walkable(self, tile):
        if self.pile is not None:
            x, y = tile[0] - self.pile[0], tile[1] - self.pile[1]
            if 0 <= x < 5 and 0 <= y < 5 and 2 in (x, y):
                return True  # the open tiles between the four parts of a stockpile
        return tile not in self.beyond and (tile not in self.taken or tile in self.wood_land)

    def map_of_ways(self):
        (x0, y0), (x1, y1) = self.asked_ways
        rows = [
            " ".join(
                "ff:0:%d:0:8:0" % (7 if self.walkable((x, y)) else 0) for x in range(x0, x1 + 1)
            )
            for y in range(y0, y1 + 1)
        ]
        return "\n".join(["tick 1 x0=%d y0=%d x1=%d y1=%d" % (x0, y0, x1, y1)] + rows)

    def reply(self, c):
        if "platzkarte" in c and c["platzkarte"]["groesse"] == 1:
            self.asked_for_shops.append((self.now, opening.opened(self)))
            if self.now // MONTH in self.mute:
                return ["[villagestudio]: QUITTUNG 1"]
        return super().reply(c)

    def files(self, name):
        text = super().files(name)
        if name != "gebaeude.txt":
            return text
        head, *rows = text.splitlines()
        named = []
        for row in rows:
            cells = [int(n) for n in row.split()]
            kind, at = cells[2], (cells[3], cells[4])
            if kind == opening.PILE:
                cells[6:8] = at[0], at[1] + 2
            elif kind in (*SHOPS, ARMOURY):
                cells[6:8] = self.door(at) or (0, 0)
            elif kind != opening.KEEP:
                cells[6:8] = at[0] + SIDE[kind] // 2, at[1] + SIDE[kind]
            named.append(" ".join(str(n) for n in cells))
        return "\n".join([head, *named]) + "\n"

    def door(self, corner):
        ring = ((corner[0] + dx, corner[1] + dy) for dx, dy in shops.RING)
        return next(filter(self.walkable, ring), None)


def gap(one, its, other, side):
    return max(max(other[k] - one[k] - its, one[k] - other[k] - side) for k in (0, 1))


def laid(p):
    return [line for line in p.journal.of("event") if line["name"] == "workshops_laid"]


def play_until(castle, p, done, latest=3000):
    """The ticks pass until `done()` says so - and that has to be before the tick `latest`."""
    while not done():
        assert castle.now < latest
        opening.play(castle, p, castle.now + 10)


def in_use(castle, blocks):
    stand = set(castle.corners_of(*SHOPS, ARMOURY))
    return {block for block in blocks if stand & set(shops.cells(block))}


@pytest.fixture(scope="module")
def town():
    """A town of tick 5000 with gold in plenty, its Player, what she said, and every build order with the places that were
    laid out when she gave it."""
    castle, given = Town(), []
    p, said = opening.playing(castle, **CROSSBOWS)

    def watch(castle, p):
        places = list(p.shop_plan.places) if p.shop_plan else []
        given.extend(order + (places,) for order in castle.ordered[len(given) :])

    opening.play(castle, p, 5000, watch=watch)
    return castle, p, said, given


def test_within_a_game_month_the_ground_is_asked_for_only_once():
    # the first test of this file: asked at every view, the town of the others takes longer than a test may
    castle = Town()
    p, _said = opening.playing(castle, **CROSSBOWS)
    play_until(castle, p, lambda: castle.asked_for_shops)
    first = castle.now // MONTH
    opening.play(castle, p, castle.now + 4 * opening.VIEW_EVERY)
    assert castle.now // MONTH == first and len(castle.asked_for_shops) == 1


def test_her_workshops_stand_in_blocks_a_lane_apart_around_her_stockpile(town):
    castle, p, _said, _given = town
    stand, blocks = castle.corners_of(*SHOPS), p.shop_plan.blocks
    cells = {cell for block in blocks for cell in shops.cells(block)}
    assert len(stand) >= 10 and set(stand) <= cells
    assert castle.corners_of(ARMOURY) == [p.shop_plan.store] and p.shop_plan.store in cells
    for one, other in itertools.combinations(blocks, 2):
        assert gap(one, shops.BLOCK, other, shops.BLOCK) >= shops.LANE
    assert all(gap(block, shops.BLOCK, castle.pile, 5) >= shops.LANE for block in blocks)
    assert not castle.trouble and not p.stopped


def test_the_ground_is_asked_for_once_a_month_and_not_before_her_opening_stands(town):
    castle, _p, _said, _given = town
    months = [tick // MONTH for tick, _opened in castle.asked_for_shops]
    assert months == sorted(set(months)) and len(months) >= 5
    assert all(stood for _tick, stood in castle.asked_for_shops)


@pytest.mark.usefixtures("archers_due")
def test_where_market_and_post_stand_already_her_opening_comes_first_all_the_same():
    # a castle she takes over: somebody has built a granary, a market and a post there, and no more
    castle = Town()
    x, y = HOME
    for kind, corner in ((19, (x - 12, y)), (26, (x - 12, y + 8)), (8, (x - 14, y + 16))):
        castle.put(kind, corner)
    p, _said = opening.playing(castle, **CROSSBOWS)
    opening.play(castle, p, 1000)
    assert castle.asked_for_shops and castle.asked_for_shops[0][0] > 200
    assert all(stood for _tick, stood in castle.asked_for_shops)


def test_the_month_ends_hold_what_came_in_against_what_was_reckoned(town):
    # the workshops of this town make nothing: each month end says so, and the next workshop is worth less for it
    _castle, p, _said, _given = town
    months = p.shop_months[W.BOWS]
    assert months and all(came == 0 and pieces > 0 for came, pieces in months)


def test_every_workshops_man_finds_his_way_to_the_wood_and_to_the_armoury(town):
    castle, _p, _said, _given = town
    x, y = castle.pile
    square = ((i, j) for i in range(x - 45, x + 45) for j in range(y - 45, y + 45))
    steps = shops.walks([(x, y + 2)], set(filter(castle.walkable, square)))
    for at in castle.corners_of(*SHOPS, ARMOURY):
        assert steps[castle.door(at)] <= shops.FAR


def test_nothing_else_is_built_on_the_ground_laid_out_nor_on_its_lanes(town):
    _castle, _p, _said, given = town
    others = [
        order for order in given if order[1] not in (*SHOPS, ARMOURY, opening.FARM) and order[3]
    ]
    assert others
    for _tick, kind, corner, places in others:
        assert all(gap(corner, SIDE[kind], at, shops.SIDE) >= shops.LANE for at in places)


def test_there_is_room_for_another_block_of_her_stockpile_beside_her_workshops(town):
    # the probe match of 26.12.2026: her workshops stood on every place a second block could have had, the one she had
    # was full of wood, and the iron of five mines found no room in it
    castle, p, _said, _given = town
    side = run.ground.STOCKPILE_SIDE
    offered = [
        at
        for at in castle.corners(opening.PILE, castle.pile, 2 * side)
        if castle.allows(opening.PILE, at, side)
    ]
    fits = p.allowed(run.STOCKPILE)
    assert any(fits(at) for at in offered) and p.pile_next in offered
    # it covers no door: the door of a house opens onto the tiles below it
    houses = [(x, y + SIDE[HOVEL]) for x, y in castle.corners_of(HOVEL)]
    assert houses and not any(map(fits, houses))
    # and nothing else goes there: not an ox tether, which may stand on the ground around her stockpile
    fits = p.allowed(works.OX_TETHER)
    x, y = p.pile_next
    assert not any(fits((x + i, y + j)) for i in range(side) for j in range(side))


def test_the_armoury_is_ordered_before_the_first_workshop(town):
    _castle, _p, _said, given = town
    kinds = [kind for _tick, kind, _corner, _places in given if kind in (*SHOPS, ARMOURY)]
    assert kinds[0] == ARMOURY and kinds.count(ARMOURY) == 1


def test_she_says_once_that_she_lays_the_ground_out_and_what_for(town):
    _castle, p, said, _given = town
    told, first = [line for line in said if "Viererblöcke" in line], laid(p)[0]
    assert len(told) == 1 and "Zweck: kurze Wege" in told[0]
    assert "steckt um ihr Vorratslager %d Viererblöcke" % len(first["blocks"]) in told[0]
    numbers = (first["places"], *first["armoury"])
    assert "%d Plätze, die Waffenkammer bei (%d,%d)" % numbers in told[0]


def test_what_a_workshop_brings_is_said_with_its_place_and_what_it_makes(town):
    _castle, _p, said, _given = town
    built = [line for line in said if "baut Bogenmacher" in line]
    assert built and all("Armbrüste zum Verkauf - an diesem Platz bringt" in line for line in built)
    armoury = [line for line in said if "baut Waffenkammer" in line]
    assert len(armoury) == 1 and "die Werkstätten dafür kommen gleich danach" in armoury[0]


def test_every_fletcher_she_builds_is_set_to_crossbows_once_and_only_beyond_her_cushion_of_gold():
    castle, before, asked_at = Town(rich=0), [], []
    p, _said = opening.playing(castle, **CROSSBOWS)
    cushion = p.growth_gold

    def noted(picture):
        asked_at.append((picture["gold"], cushion(picture)))
        return cushion(picture)

    p.growth_gold = noted

    def income(castle, p):
        castle.gold += 60  # 1,600 a month: past her cushion some time in the third one
        ordered = [line for line in p.journal.of("decision") if line["wanted"] == "BT_FLETCHER"]
        before.extend(asked_at[-1:] * (len(ordered) - len(before)))

    opening.play(castle, p, 3000, watch=income)
    fletchers = [b[0] for b in castle.standing if b[1] == FLETCHER]
    asked = [line for line in p.journal.of("order") if line["verb"] == "retool"]
    assert len(fletchers) >= 2 and sorted(line["building"] for line in asked) == sorted(fletchers)
    assert {line["ware"] for line in asked} == {works.CROSSBOWS}
    price = p.price[works.FLETCHER]["gold"]
    assert before and all(gold >= kept + price for gold, kept in before)


# trees around the place where the game puts her stockpile, and nothing that draws it away from there
NEAR = {
    "trees": [(HOME[0] + 5 + 3 * i, HOME[1] + 8 + 3 * j) for i in range(7) for j in range(5)],
    "stone": (),
    "iron": (),
}


def test_huts_of_hers_on_a_place_go_when_a_workshop_wants_it_and_nothing_else_does():
    castle = Town(**NEAR)
    p, said = opening.playing(castle, **CROSSBOWS)
    opening.play(castle, p, 4000)
    torn = [corner for _tick, kind, corner in castle.gone if kind == HUT]
    assert torn and all(kind == HUT for _tick, kind, _corner in castle.gone)
    stand = castle.corners_of(*SHOPS, ARMOURY)
    for corner in torn:  # where a hut went a workshop came
        assert any(gap(corner, SIDE[HUT], at, shops.SIDE) < 0 for at in stand)
    noted = [line for line in p.journal.of("event") if line["name"] == "huts_torn_down"]
    assert sorted(tuple(at) for line in noted for at in line["huts"]) == sorted(torn)
    assert any("Holzfällerhütten am Vorratslager ab. Zweck" in line for line in said)
    assert castle.corners_of(HUT)  # the others stay


def test_with_an_enemys_fighter_near_no_hut_is_torn_down():
    castle = Town(**NEAR)
    p, _said = opening.playing(castle, **CROSSBOWS)

    def comes(castle, _p):
        if castle.now > 300:
            castle.foes = [(castle.pile[0] + 6, castle.pile[1] + 6)]

    opening.play(castle, p, 3000, watch=comes)
    assert castle.gone == [] and p.shop_plan is not None


def test_a_nearer_place_that_comes_free_is_taken_and_a_block_in_use_stays():
    castle = Town(
        rich=0, poor=True, iron=()
    )  # no ore under the wood: beside it no workshop is laid out
    p, _said = opening.playing(castle, **CROSSBOWS)

    def poor(castle, p):
        """A wood on one side of her stockpile, and gold for no more than two workshops."""
        if castle.now == 210:
            castle.grow((castle.pile[0] - 2, castle.pile[1] + 6), 22)
        stand = len(castle.corners_of(*SHOPS))
        castle.gold = RICH if stand < 2 else 99

    opening.play(castle, p, 2300, watch=poor)
    before, used, wood = p.shop_plan, in_use(castle, p.shop_plan.blocks), castle.wood_land
    assert used and not wood & {t for at in before.places for t in shops.tiles(at, shops.SIDE)}
    castle.fell()
    castle.gold = RICH
    opening.play(castle, p, 4500)
    assert used <= set(p.shop_plan.blocks)
    assert any(shops.tiles(at, shops.SIDE) & wood for at in castle.corners_of(*SHOPS))


def test_without_an_answer_about_the_ground_she_asks_again_next_month():
    castle = Town(mute=(0, 1, 2))
    p, _said = opening.playing(castle, **CROSSBOWS)
    opening.play(castle, p, 3 * MONTH - 1)
    assert laid(p) == [] and castle.corners_of(*SHOPS) == []
    silent = [
        line["tick"] // MONTH
        for line in p.journal.of("event")
        if line["name"] == "workshops_unknown"
    ]
    assert silent == [0, 1, 2]
    opening.play(castle, p, 4 * MONTH)
    assert laid(p) and castle.corners_of(*SHOPS)


def test_without_the_gold_for_a_workshop_neither_it_nor_its_armoury_comes_and_no_hut_goes():
    castle = Town(rich=0, poor=True, **NEAR)
    p, _said = opening.playing(castle, **CROSSBOWS)

    def poor(castle, _p):
        castle.gold = run.army.GOLD_RESERVE + 99

    opening.play(castle, p, 2500, watch=poor)
    assert laid(p) and castle.corners_of(*SHOPS, ARMOURY) == [] and castle.gone == []


@pytest.mark.usefixtures("archers_due")
def test_after_a_restart_she_goes_on_with_the_blocks_she_has_begun(tmp_path):
    castle = Town(rich=1500)  # for her first workshops
    # so early that places that pay are left when she is started again
    p = opening.restarted(castle, tmp_path, 1000, **CROSSBOWS)
    used = in_use(castle, p.shop_plan.blocks)
    stand = castle.corners_of(*SHOPS)
    assert used and stand
    castle.gold += RICH
    p = opening.restarted(castle, tmp_path, 2700, **CROSSBOWS)
    assert used <= set(p.shop_plan.blocks) and len(castle.corners_of(*SHOPS)) > len(stand)
    cells = {cell for block in p.shop_plan.blocks for cell in shops.cells(block)}
    assert set(castle.corners_of(*SHOPS, ARMOURY)) <= cells


def test_what_did_not_come_in_counts_against_the_next_workshop():
    castle = Town(rich=1500)
    p, _said = opening.playing(castle, **CROSSBOWS)
    opening.play(castle, p, 2300)
    full = p.value(W.BOWS)
    assert full and p.delivered(W.BOWS) == 1
    # nine pieces were due and none came: too few to say anything
    p.shop_months[W.BOWS] = [(0, 5.0), (0, 4.0)]
    assert p.value(W.BOWS) == full
    # eighteen, and six came: an enemy at their ways, or a way her map does not know
    p.shop_months[W.BOWS] = [(2, 6.0), (2, 6.0), (2, 6.0)]
    assert p.value(W.BOWS) == pytest.approx(full / 3)
    # months longer ago than her reckoning looks ahead no longer count, and more than was reckoned does not make her bolder
    p.shop_months[W.BOWS] = [(0, 9.0)] * 3 + [(9, 6.0)] * run.economy.PAYBACK_MONTHS
    assert p.value(W.BOWS) == full


@pytest.mark.usefixtures("archers_due")
def test_a_place_the_game_refuses_is_left_out_until_the_next_month():
    castle = Town()
    p, _said = opening.playing(castle, **CROSSBOWS)
    refused = []

    def watch(castle, p):
        if (
            castle.now == 1650
        ):  # something stands there for a while that her map of the ground did not show
            refused.append(p.next_shop(W.BOWS))
            castle.taken |= shops.tiles(refused[0], shops.SIDE)
        if castle.now == 2100:
            castle.taken -= shops.tiles(refused[0], shops.SIDE)

    opening.play(castle, p, 3 * MONTH - 1, watch=watch)
    assert p.shop_refused == {refused[0]} and refused[0] not in castle.corners_of(*SHOPS)
    assert not opening.orders_for(castle, refused[0])  # the game was asked for this very place
    assert len(castle.corners_of(*SHOPS)) >= 4  # the others go on
    opening.play(castle, p, 3500)
    assert refused[0] in castle.corners_of(*SHOPS)


@pytest.mark.usefixtures("archers_due")
def test_the_place_of_a_workshop_that_never_came_is_tried_again_the_next_month():
    # an order of the first ticks of a month: one she finds missing only at her first view of the next month is tried again at
    # once, for that IS the next month
    castle = Town(
        swallows=1, after=2 * MONTH
    )  # her first workshops come shortly before the second month ends
    p, _said = opening.playing(castle, **CROSSBOWS)
    play_until(castle, p, lambda: castle.swallowed and castle.swallowed[0][1] in p.shop_refused)
    (tick, lost), month = castle.swallowed[0], castle.now // MONTH
    assert lost in p.shop_refused and lost not in p.bad and tick // MONTH == month
    opening.play(castle, p, (month + 1) * MONTH - 10)
    assert lost not in castle.corners_of(*SHOPS)
    opening.play(castle, p, (month + 2) * MONTH)
    assert lost in castle.corners_of(*SHOPS)


@pytest.mark.parametrize("what", ["a door", "ground of an order"])
def test_a_place_that_must_stay_free_for_another_building_is_no_place_for_a_workshop(what):
    castle = Town(rich=0)
    p, _said = opening.playing(castle, **CROSSBOWS)
    play_until(castle, p, lambda: p.shop_plan)
    side = SIDE[1]
    # a square right above one of the places, where a building fits
    at, corner = next(
        (at, (at[0], at[1] - side))
        for at in list(p.shop_plan.ways)
        if castle.ground_is_free((at[0], at[1] - side), side)
    )
    if what == "a door":  # the house's own door lies on the first row of the place below it
        castle.put(1, corner)
    else:
        order = {"code": "BT_HOVEL", "place": at, "tick": castle.now, "count": 99}
        p.orders.append(order)
    p.shop_month = None  # as at the turn of the month
    p.step(castle.view())
    assert p.shop_plan.ways and at not in p.shop_plan.places


def test_the_tiles_of_the_wall_around_her_granary_are_no_place_for_a_workshop():
    castle = Town(rich=0)
    p, _said = opening.playing(castle, **CROSSBOWS)
    play_until(castle, p, lambda: p.shop_plan)
    granary = next(b for b in castle.standing if b[1] == 19)

    def laid_anew():
        p.shop_month = None  # as at the turn of the month
        p.step(castle.view())
        return p.shop_plan.places

    def one_that_a_house_leaves_free():
        """(a place of her plan, the square below it): with a house on that square the place stays in her plan."""
        for at in list(p.shop_plan.ways):
            below = (at[0], at[1] + shops.SIDE)
            if castle.ground_is_free(below, SIDE[1]):
                castle.put(1, below)
                stays = at in laid_anew()
                castle.standing.pop()
                castle.taken -= shops.tiles(below, SIDE[1])
                if stays:
                    return at, below
        raise AssertionError("no place to try it at")

    at, below = one_that_a_house_leaves_free()
    castle.taken -= shops.tiles(tuple(granary[2:4]), SIDE[19])
    granary[2:4] = below
    castle.taken |= shops.tiles(below, SIDE[19])
    assert p.shop_plan.ways and at not in laid_anew()


def test_a_workshop_is_due_only_after_its_first_round():
    p, _said = opening.playing(Town(), **CROSSBOWS)
    assert p.made_of(works.BOWS) == works.BOWS  # no price is read yet
    p.prices, p.buying = {works.BOWS: 15, works.CROSSBOWS: 30, works.WOOD: 1}, {works.WOOD: 4}
    old, young, unknown = (10, 10), (20, 20), (30, 30)
    p.corners = {FLETCHER: [old, young, unknown]}
    p.shop_ways = {old: (5, 5), young: (5, 5)}
    round_ticks = works.round_ticks(works.CROSSBOWS, (5, 5))
    p.shop_since = {old: 4000 - round_ticks, young: 4001 - round_ticks}
    a_month = works.A_ROUND * MONTH / round_ticks
    assert p.shop_pieces("BT_FLETCHER", 4000) == pytest.approx(a_month)
    assert p.shop_pieces("BT_FLETCHER", 4001) == pytest.approx(2 * a_month)


def test_when_all_her_workshops_stand_no_other_is_ordered_and_the_ground_not_asked_for():
    castle = Town()
    p, _said = opening.playing(castle, **CROSSBOWS)
    wanted, shops.WANTED = shops.WANTED, 3
    try:
        opening.play(castle, p, 4000)
    finally:
        shops.WANTED = wanted
    assert len(castle.corners_of(*SHOPS)) == 3
    built = max(tick for tick, kind, _corner in castle.ordered if kind in SHOPS)
    assert built < 3 * MONTH and castle.asked_for_shops[-1][0] < built + MONTH


def test_with_gold_lying_idle_she_builds_more_workshops_and_farther_off():
    """Probe 1 of 31.12.2026: 40000 gold lay there from the first month on, and 200 of her people cut wood for next to nothing."""
    castle = Town(rich=IDLE)
    p, said = opening.playing(castle, **CROSSBOWS)
    opening.play(castle, p, 4 * MONTH)
    ways = [p.shop_ways[at][0] for at in castle.corners_of(*SHOPS)]
    assert p.idle and len(ways) > shops.WANTED and shops.FAR < max(ways) <= shops.FAR_IDLE


def test_a_workshop_keeps_off_the_ore_the_doors_of_others_the_granarys_wall_and_ordered_ground(
    town,
):
    castle, p, _said, _given = town
    ore = {tile for at in p.deposits.values() for tile in at}
    for corner in p.shop_plan.places:
        square = shops.tiles(
            (corner[0] - run.ORE_FREE, corner[1] - run.ORE_FREE), 4 + 2 * run.ORE_FREE
        )
        assert not square & ore
        assert run.layout.clear_of_doors(corner, shops.SIDE, p.far_doors)
        assert not run.castle.reserved(corner, shops.SIDE, p.stores[0], run.ground.GRANARY_SIDE)


def test_the_ways_from_her_other_buildings_to_her_stockpile_are_handed_to_the_plan(monkeypatch):
    # the eleventh checker's R7 (26.12.2026): on narrow ground her blocks closed the way between castle and stockpile
    asked, real = [], opening.run.shops.laid

    def watched(*given):
        asked.append(given)
        return real(*given)

    monkeypatch.setattr(opening.run.shops, "laid", watched)
    castle = Town()
    p, _said = opening.playing(castle, **CROSSBOWS)
    play_until(castle, p, lambda: castle.asked_for_shops)
    area = {(x, y) for x in range(10, 31) for y in range(50, 66)}
    p.other_doors = {(3, 4)}
    edge = p.passes(area) - {(3, 4)}
    assert (3, 4) in p.passes(area) and (10, 52) in edge and (30, 60) in edge and (12, 50) in edge
    assert all(x in (10, 30) or y in (50, 65) for x, y in edge) and len(edge) == 18
    others = asked[-1][6]
    assert len(others) > 20 and others & set(asked[-1][1])
