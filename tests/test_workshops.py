"""Her workshops, played through (ai/run.py, Player.lay_out): a town in which the ticks pass, whose list of buildings names
every door, whose map of ways knows what stands, and whose huts can be torn down.

Daniel 25.12.2026, watching her castle: "[his words, kept local]"."""

import itertools

import pytest
import test_opening as opening
import test_run as stand_in

run, hands, W = opening.run, opening.hands, opening.W
shops, works, economy = run.shops, run.works, run.economy
HOME, TABLE, SIDE = opening.HOME, opening.TABLE, opening.SIDE
HUT, FLETCHER, POLETURNER, ARMOURY = 3, 12, 14, 11
SHOPS = (FLETCHER, POLETURNER)
MONTH = economy.MONTH_TICKS
RICH = 9000  # more gold than all her workshops cost
# every other chain brings next to nothing, and her fletchers are set to crossbows
CROSSBOWS = {"known": dict.fromkeys(stand_in.KNOWN, 0.1), "retool": True}


class Town(opening.Castle):
    """Trees, stone and iron lie 25 to 50 tiles from her keep, so that her stockpile goes there; her farms' fields lie on
    the other side, and nobody goes hungry. `rich`: the gold that comes in at tick 1000. `mute`: the months in which
    the map of free places stays out."""

    def __init__(self, rich=RICH, mute=(), **more):
        more = {"stone": opening.STONE, "iron": opening.IRON, "bare": True, **more}
        more.setdefault("fields", [((HOME[0] + 10, HOME[1] - 30), (HOME[0] + 60, HOME[1] + 30))])
        super().__init__(**more)
        self.rich, self.mute, self.wood_land = rich, set(mute), set()
        self.gone = []  # (tick, type, corner) of the buildings torn down

    def tick(self):
        super().tick()
        self.food = 400
        if self.now == 1000:
            self.gold += self.rich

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
        for_shops = "platzkarte" in c and c["platzkarte"]["groesse"] == 1
        if for_shops and self.now // MONTH in self.mute:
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
        castle.gold = 1500 if stand < 2 else 99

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


def test_after_a_restart_she_goes_on_with_the_blocks_she_has_begun(tmp_path):
    castle = Town(rich=300)
    p = opening.restarted(castle, tmp_path, 1500, **CROSSBOWS)
    used = in_use(castle, p.shop_plan.blocks)
    stand = castle.corners_of(*SHOPS)
    assert used and stand
    castle.gold += 1500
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
    # older months than run.RECENT no longer count, and more than was reckoned does not make her bolder
    p.shop_months[W.BOWS] = [(0, 9.0)] * 3 + [(9, 6.0)] * run.RECENT
    assert p.value(W.BOWS) == full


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
    assert len(castle.corners_of(*SHOPS)) >= 4  # the others go on
    opening.play(castle, p, 3500)
    assert refused[0] in castle.corners_of(*SHOPS)
