"""Where an enemy's shooters hit her men (ai/brain/cover.py): the line of sight against the port of the game's own formula
(selfaware/services/sichtlinie_spiel.py), who sees an assassin, and the ways of least harm. The land is made by hand."""

import importlib.util
import random
import types
from pathlib import Path

import pytest

from selfaware.services import sichtlinie_spiel as game

ROOT = Path(__file__).resolve().parent.parent
HEIGHTS = ROOT / "data" / "research" / "sichtformel_20261122" / "hoehentabelle_speicher.txt"


def load(name):
    path = ROOT / "ai" / "brain" / (name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cover = load("cover")
ways = cover.ways
ARCHER, SLINGER, SPEARMAN = 22, 72, 24
HOVEL, STORE, BARRACKS, TOWER, WALL, GATE = 1, 11, 9, 75, 73, 46
LEFT, TOP, SIDE = 150, 150, 100  # the land lies in the middle of the map
MIDDLE = 200, 200
MEADOW, GRASS, STONE = 0x8000, 8, "0:0:1:80:8:0"


def meadow(high=None, rocks=(), what=None, left=LEFT, top=TOP, gates=None):
    """The map of ways of a meadow as the bridge writes it. `high`: {tile: height}; `rocks`: tiles nobody can stand on; `what`:
    {tile: (what the game says it is, number and type of the building there)}; `gates`: {number: corner} of open gates."""
    through = {
        (x + across, y + down): number
        for number, (x, y) in (gates or {}).items()
        for across in range(5)
        for down in range(5)
    }
    high, what, edge = high or {}, what or {}, (left + SIDE - 1, top + SIDE - 1)

    def word(x, y):
        if (x, y) in rocks:
            return STONE
        if (x, y) in what:
            bits, number, kind = what[x, y]
            return f"0:{number}:1:{bits:x}:{high.get((x, y), GRASS)}:{kind}"
        here, steps = high.get((x, y), GRASS), 0
        for d, (dx, dy) in enumerate(ways.STEPS):
            there = x + dx, y + dy
            inside = left <= there[0] <= edge[0] and top <= there[1] <= edge[1]
            if inside and there not in rocks and abs(high.get(there, GRASS) - here) <= 16:
                steps |= 1 << d
        if (x, y) in through:
            return f"{steps:x}:{through[x, y]}:1:100:{here}:{GATE}"
        return f"{steps:x}:0:1:{MEADOW:x}:{here}:0"

    lines = ["tick 1 x0=%d y0=%d x1=%d y1=%d" % (left, top, *edge)]
    lines += [
        " ".join(word(x, y) for x in range(left, edge[0] + 1)) for y in range(top, edge[1] + 1)
    ]
    return "\n".join(lines) + "\n"


def table(houses):
    """The bridge's list of buildings, from {number: (type, corner)}."""
    rows = [[number, 4, kind, *corner] for number, (kind, corner) in houses.items()]
    return {"columns": ["number", "owner", "type", "x", "y"], "rows": rows}


def land(houses=None, **more):
    """The lines of sight over a meadow with these houses on it."""
    road = ways.Ways()
    road.read(meadow(**more))
    road.build(table(houses or {}))
    return cover.Lines(road)


def changed(lines, houses):
    """These houses are on the map now, and no others: as roads.py does it."""
    before = {number: cells for number, (_, cells) in lines.map.stands.items()}
    new, gone = lines.map.build(table(houses))
    cells = [cell for number in gone for cell in before[number]]
    lines.laid(cells + [cell for number in new for cell in lines.map.stands[number][1]])


def scene(lines, shooters=(), blades=(), lords=(), around=(MIDDLE,), kind=ARCHER, team=None):
    hostile = dict(enumerate([*shooters, *blades], 1))
    kinds = {nr: kind if nr <= len(shooters) else SPEARMAN for nr in hostile}
    return cover.Scene(lines, hostile, kinds, list(lords), list(around), team=team)


def house(number, kind, corner):
    return cover_house(number, 4, kind, corner)


cover_house = load("raid").House


class Told:
    """What the port of the game's formula asks of a map, from the map of ways."""

    def __init__(self, road):
        self.road = road

    def _of(self, what, tile):
        return what[ways.cell(tile)] if ways.on_map(tile) else 0

    def logik(self, tile):
        return self._of(self.road.logic, tile)

    def geb(self, tile):
        return self._of(self.road.number, tile)

    def hoehe(self, tile):
        return self._of(self.road.height, tile)

    def typ(self, number):
        return self.road.stands[number][0] if number in self.road.stands else 0

    def baum(self, tile):
        return None


def hilly():
    """A land with a hill, a keep, a tower, houses and a piece of wall."""
    high = {
        (x, y): 8 + 2 * min(x - 160, 190 - x, y - 160, 190 - y)
        for x in range(161, 190)
        for y in range(161, 190)
    }
    walls = {30 + at: (WALL, (185 + at, 215)) for at in range(12)}
    houses = {
        1: (41, (200, 200)),
        2: (TOWER, (212, 190)),
        3: (BARRACKS, (190, 205)),
        4: (STORE, (215, 208)),
        5: (HOVEL, (205, 212)),
        **walls,
    }
    return land(houses, high=high)


def heights():
    """{type of a building: how high it stands in a line}, as read from the running game."""
    rows = [text.split() for text in HEIGHTS.read_text(encoding="utf-8").splitlines()]
    return {int(row[0]): int(row[1]) for row in rows if len(row) > 1 and "".join(row[:2]).isdigit()}


def free_in_the_game(lines):
    told, table = Told(lines.map), heights()
    middle = lambda tile: (tile[0] * 8 + 4, tile[1] * 8 + 4, tile)  # noqa: E731
    return lambda shooter, man: game.schuss_frei(told, table, middle(shooter), middle(man))


def test_everything_is_as_high_as_the_game_says():
    dice, table, what, high = random.Random(4), heights(), {}, {}
    kinds = [*table, *cover.TOWERS]
    bits = [0, cover.KEEP, cover.BUILT, cover.WALL, cover.STAIRS]
    for x in range(LEFT, LEFT + 60):
        for y in range(TOP, TOP + 60):
            number = dice.choice([0, len(what) + 1])
            kind = dice.choice(kinds) if number else 0
            what[x, y] = MEADOW | dice.choice(bits) | dice.choice(bits), number, kind
            high[x, y] = dice.randint(0, 40)
    road = ways.Ways()
    road.read(meadow(high, what=what))
    assert len(road.stands) > 1000
    lines, told = cover.Lines(road), Told(road)
    tiles = [(x, y) for x in range(LEFT, 230) for y in range(TOP, 230)]
    for name, mine, game_s in (
        ("in a line", lines.top, lambda tile: game.feld_hoehe(told, tile, table)),
        ("under his feet", lines.feet, lambda tile: sum(game.stand_hoehe(told, tile))),
    ):
        wrong = [tile for tile in tiles if mine[ways.cell(tile)] != game_s(tile)]
        assert not wrong, (name, wrong[:3], [what.get(tile) for tile in wrong[:3]])


def test_a_line_is_free_exactly_where_the_game_says_so():
    lines, dice = hilly(), random.Random(1)
    is_free = free_in_the_game(lines)
    spot = lambda: (dice.randint(165, 235), dice.randint(165, 235))  # noqa: E731
    pairs = [(spot(), spot()) for _ in range(1500)]
    # and who stands on something high or right behind something: there the formula has its odd cases
    pairs += [((200 + dice.randint(0, 6), 200 + dice.randint(0, 6)), spot()) for _ in range(500)]
    pairs += [(spot(), (185 + dice.randint(0, 12), 214 + dice.randint(0, 2))) for _ in range(500)]
    told = [is_free(*pair) for pair in pairs]
    assert [lines.open(*map(ways.cell, pair)) for pair in pairs] == told
    assert 0.2 < sum(told) / len(told) < 0.8  # there are enough of both


def test_a_line_is_free_where_the_game_says_so_on_any_ground():
    """Walls with merlons, stairs, keeps, houses and rock thrown together, and lines from one tile to its neighbour on."""
    dice, what, high = random.Random(5), {}, {}
    lies = [
        cover.BUILT,
        cover.KEEP,
        cover.WALL,
        cover.WALL | cover.MERLON,
        cover.WALL | cover.CRENEL,
    ]
    lies += [cover.STAIRS, cover.ROCK]
    for x in range(180, 220, 2):
        for y in range(180, 220, 2):
            if dice.random() < 0.5:
                bits = dice.choice(lies)
                number = 0 if bits == cover.ROCK else dice.randint(1, 60)
                kind = (STORE, TOWER, HOVEL, BARRACKS, WALL)[number % 5] if number else 0
                for tile in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)):
                    what[tile] = MEADOW | bits, number, kind
                    high[tile] = 8 + dice.choice([0, 0, 8, 24, 60])
    road = ways.Ways()
    road.read(meadow(high, what=what))
    lines = cover.Lines(road)
    is_free = free_in_the_game(lines)
    pairs = []
    for _ in range(4000):
        x, y, far = (
            dice.randint(180, 219),
            dice.randint(180, 219),
            dice.choice([1, 2, 3, 4, 6, 9, 16]),
        )
        pairs.append(((x, y), (x + dice.randint(-far, far), y + dice.randint(-far, far))))
    told = [is_free(*pair) for pair in pairs]
    wrong = [
        p for p, free in zip(pairs, told, strict=True) if lines.open(*map(ways.cell, p)) != free
    ]
    assert not wrong, (len(wrong), wrong[:5])
    assert 0.2 < sum(told) / len(told) < 0.8
    assert not lines.open(ways.cell(MIDDLE), ways.cell(MIDDLE)), "nobody shoots at his own tile"


@pytest.mark.parametrize(
    "left, top, shooter",
    [
        (0, 150, (4, 200)),
        (300, 150, (394, 200)),
        (150, 0, (200, 4)),
        (150, 300, (200, 394)),
        (150, 150, MIDDLE),
    ],
)
def test_on_a_meadow_a_shooter_sees_all_the_tiles_within_his_reach(left, top, shooter):
    road = ways.Ways()
    road.read(meadow(left=left, top=top))
    seen = [ways.tile_of(cell) for cell in cover.Lines(road).view(ways.cell(shooter), 20)]
    land = [ways.tile_of(cell) for cell, steps in enumerate(road.link) if steps]
    off = {(x, y): (x - shooter[0]) ** 2 + (y - shooter[1]) ** 2 for x, y in land}
    assert len(seen) > 300 and sorted(seen) == [at for at in sorted(off) if 0 < off[at] <= 400]


def test_the_quick_view_errs_at_few_tiles():
    """The keep, the tower, behind the wall, before the barracks, on the hill: at so many of some 700 tiles it takes a covered
    man for a target or the other way round. More may not become of it: on a played map it is right at 91 of 100."""
    lines, wrong = hilly(), []
    for shooter in [(203, 203), (213, 191), (195, 220), (188, 214), (180, 180)]:
        cell, count = ways.cell(shooter), 0
        seen = set(lines.view(cell, 30))
        for x, y in [(x, y) for x in range(-30, 31, 2) for y in range(-30, 31, 2)]:
            there = ways.cell((shooter[0] + x, shooter[1] + y))
            if 0 < x * x + y * y <= 900 and lines.map.link[there]:
                count += (there in seen) != lines.open(cell, there)
        wrong.append(count)
    assert all(now <= most for now, most in zip(wrong, [36, 12, 37, 26, 0], strict=True)), wrong


@pytest.mark.parametrize("aside, down", [(16, 4), (-16, 4), (4, 16), (4, -16)])
def test_who_stands_high_shoots_over_what_is_near_him_but_not_with_something_before_the_man(
    aside, down
):
    """He stands on a tower, seven tiles on there is another one, and sixteen tiles on the man. By the game's formula and by
    the quick view."""
    step = (aside // 16, 0) if abs(aside) == 16 else (0, down // 16)
    next_one = MIDDLE[0] + round(aside * 7 / 16), MIDDLE[1] + round(down * 7 / 16)
    towers = {1: (TOWER, (199, 199)), 2: (TOWER, (next_one[0] - 1, next_one[1] - 1))}
    (x, y), shooter, exact, quick = (
        (MIDDLE[0] + aside, MIDDLE[1] + down),
        ways.cell(MIDDLE),
        [],
        [],
    )
    for before in range(5):
        # a mound so many tiles before the man, higher than his breast and lower than the line
        mound = {(x - step[0] * before, y - step[1] * before): 40} if before else {}
        lines = land(towers, high=mound)
        assert lines.open(shooter, ways.cell((x, y))) == free_in_the_game(lines)(MIDDLE, (x, y))
        exact.append(lines.open(shooter, ways.cell((x, y))))
        quick.append(ways.cell((x, y)) in set(lines.view(shooter, 20)))
    assert exact == quick == [True, False, False, False, True]


def test_from_a_keep_a_shooter_sees_a_little_farther_down():
    """His eye is ten higher there than on a hill as high as it: over a bank fifteen tiles off he sees a man behind it."""
    bank, man = {(215, y): 59 for y in range(195, 215)}, ways.cell((220, 205))
    hill = land(high={**bank, MIDDLE: GRASS + cover.TOWERS[41]})
    keep = land({1: (41, (197, 197))}, high=bank)
    for lines, free in ((hill, False), (keep, True)):
        assert lines.feet[ways.cell(MIDDLE)] == 100
        assert lines.open(ways.cell(MIDDLE), man) is free
        assert (man in set(lines.view(ways.cell(MIDDLE), 30))) is free


def test_at_the_edge_of_the_map_he_does_not_see_what_lies_at_the_other_one():
    road, shooter, meadow_at = ways.Ways(), (394, 200), ways.cell((350, 200))
    road.read(meadow(left=300))
    for tile in [(x, y) for x in range(12) for y in range(180, 221)]:
        for what in (road.link, road.height, road.logic):
            what[ways.cell(tile)] = what[meadow_at]
    lines = cover.Lines(road)
    assert min(ways.tile_of(cell)[0] for cell in lines.view(ways.cell(shooter), 20)) == 374
    # nor does anybody there see her men at the other one
    here = scene(lines, shooters=[shooter])
    assert not here.hidden((399, 201)) and here.hidden((0, 201)) and here.hidden((0, 202))


def test_the_rings_of_a_view_are_counted_anew_when_it_is():
    lines, view = land({1: (STORE, (206, 198))}), (ways.cell(MIDDLE), 20)
    behind = ways.cell((214, 200))
    lines.view(*view)
    assert behind not in lines.rings(view, (10, 21))[1]
    changed(lines, {})
    lines.view(*view)
    assert behind in lines.rings(view, (10, 21))[1]


def test_an_exact_look_is_forgotten_when_the_house_is_gone():
    lines = land({1: (STORE, (200, 200))})
    line = ways.cell((190, 202)), ways.cell((205, 202))
    before = lines.open(*line)
    changed(lines, {})
    assert (before, lines.open(*line)) == (False, True) and not lines.views


def test_a_house_covers_who_stands_behind_it_and_no_longer_when_it_is_down():
    lines = land({1: (STORE, (200, 200))})
    shooter, behind, beside = ways.cell((190, 202)), ways.cell((205, 202)), ways.cell((205, 190))
    assert not lines.open(shooter, behind) and behind not in set(lines.view(shooter, 54))
    assert lines.open(shooter, beside) and beside in set(lines.view(shooter, 54))
    changed(lines, {})
    assert lines.open(shooter, behind) and behind in set(lines.view(shooter, 54))
    changed(lines, {2: (STORE, (200, 200))})
    assert not lines.open(shooter, behind) and behind not in set(lines.view(shooter, 54))


@pytest.mark.parametrize("corner", [(198, 181), (198, 216), (181, 198), (216, 198)])
def test_only_what_changes_within_his_reach_is_looked_at_anew(corner):
    # a storehouse of four by four tiles north, south, west and east of him, 16 tiles off
    lines, cell = land({1: (STORE, corner)}), ways.cell(MIDDLE)
    behind = [{181: 170, 216: 230}.get(at, 200) for at in corner]
    before = [400 - at for at in behind]
    kept, renewed = lines.view(cell, 15), lines.view(cell, 16)
    assert lines.open(cell, ways.cell(before)) and not lines.open(cell, ways.cell(behind))
    fan = lines.fans[16]
    changed(lines, {})
    assert list(lines.free) == [(cell, ways.cell(before))]
    assert lines.view(cell, 15) is kept
    anew = lines.view(cell, 16)
    assert anew is not renewed and lines.view(cell, 16) is anew and lines.fans[16] is fan
    lines.laid(range(cover.CELLS))  # the map of the game was read again: all is as it was
    assert lines.view(cell, 16) is anew and lines.free


def test_the_ground_around_a_tile_ends_at_the_edge_of_the_map():
    lines, last = land(), ways.WIDE - 5
    for middle in ((3, 2), (last - 2, 200), (200, last - 1), MIDDLE):
        around = lines.ground(middle, 6)
        assert lines.ground(middle, 6) is around and len(around) == cover.CELLS
        near = {
            (x, y)
            for x in range(max(0, middle[0] - 6), min(last, middle[0] + 6) + 1)
            for y in range(max(0, middle[1] - 6), min(last, middle[1] + 6) + 1)
        }
        assert {cell for cell, out in enumerate(around) if not out} == set(map(ways.cell, near))


def test_only_so_many_views_are_kept_those_that_were_needed_last(monkeypatch):
    monkeypatch.setattr(cover, "KEPT", 3)
    lines, reach = land(), cover.REACH[ARCHER]
    for x in (190, 191, 192, 190, 193):
        plain(lines, [(x, 200)])
    assert list(lines.views) == [(ways.cell((x, 200)), reach) for x in (192, 190, 193)]
    assert set(lines.split) == set(lines.views), "what was made of a view goes with it"
    (view, (ends, rings)), *_ = lines.split.items()
    assert lines.rings(view, ends) is rings


def test_a_picture_with_more_shooters_than_views_are_kept_counts_them_all(monkeypatch):
    monkeypatch.setattr(cover, "KEPT", 3)
    lines = land()
    plain(lines, [(190, 200), (190, 201), (190, 202)])
    here = plain(lines, [(190, 200 + at) for at in range(5)])
    assert len(here.shots(ways.cell((200, 202)))) == 5


def test_who_comes_for_another_shooter_is_reckoned_with_his_own_shots():
    lines, hits = land(), {}
    for nr, kind in ((1, ARCHER), (2, SLINGER)):
        here = cover.Scene(lines, {nr: MIDDLE}, {nr: kind}, [], [MIDDLE], place=2)
        hits[kind] = here.harm((205, 200))
    assert hits == {ARCHER: cover.TAKES[ARCHER], SLINGER: cover.TAKES[SLINGER]}
    assert cover.TAKES[ARCHER] != cover.TAKES[SLINGER]


def test_who_is_near_is_measured_as_the_game_does():
    assert [cover.distance(*off) for off in ((20, 0), (0, 20), (10, 10), (5, 20))] == [
        20,
        20,
        14,
        20.5,
    ]
    assert cover.distance(0, 0) == 0
    # rows two up to two down, and in each so many tiles to both sides
    assert cover.ground(2) == [(-2, 0), (-1, 1), (0, 2), (1, 1), (2, 0)]


def test_who_stands_at_the_edge_of_the_map_is_reckoned_with_like_any_other():
    lines, last = land(), ways.WIDE - 5
    here = scene(lines, blades=[(200, 3), (200, last - 3), (-3, 200)], lords=[(0, 200)])
    assert len(here.level) == cover.CELLS and here.hidden((390, 199)), "one is not on the map yet"
    assert here.harm((200, ways.WIDE)) == 0
    assert not here.hidden((200, 0)) and not here.hidden((200, last)) and here.hidden((200, 60))
    assert here.harm((0, 199)) == cover.LORD_STRIKES and here.harm((last, 199)) == 0


def test_shooters_too_far_from_everything_it_is_about_are_left_out():
    far, keep = cover.REACH[ARCHER] + cover.NEAR, (170, 200)
    men = [(MIDDLE[0] + far, 200), (MIDDLE[0] + far + 1, 200), (keep[0] - far, 200)]
    assert [nr for nr, _, _ in scene(land(), men, around=(MIDDLE, keep)).shooters] == [1, 3]


def test_an_assassin_nobody_stands_near_is_not_seen():
    here = scene(land(), shooters=[MIDDLE])
    assert here.hidden((229, 200)) and here.harm((229, 200)) == 0
    assert not here.hidden((228, 200))
    # the nearer, the surer they see him
    at = [here.harm((200 + tiles, 200)) for tiles in (28, 23, 20, 18, 5)]
    assert at == pytest.approx([share * cover.TAKES[ARCHER] for share in (0.2, 0.4, 0.65, 1, 1)])


def test_a_shooter_hits_whoever_somebody_else_sees():
    # the archer stands 40 tiles off, a spearman near the man: he does not strike yet, but he sees him
    here = scene(land(), shooters=[(160, 200)], blades=[(210, 200)])
    assert here.harm(MIDDLE) == pytest.approx(cover.TAKES[ARCHER])
    alone = scene(land(), shooters=[(160, 200)])
    assert alone.harm(MIDDLE) == 0


def test_each_shooter_reaches_as_far_as_the_game_says():
    lines = land()
    slings = scene(lines, shooters=[(180, 200)], blades=[(210, 200)], kind=SLINGER)
    for reckoned in (slings.harm, slings.exactly):
        assert reckoned((202, 200)) == pytest.approx(cover.TAKES[SLINGER])
        assert reckoned((203, 200)) == reckoned((200, 218)) == 0


def test_who_fights_hand_to_hand_strikes_only_beside_him():
    here = scene(land(), blades=[MIDDLE], lords=[(230, 200)])
    assert here.harm((202, 202)) == cover.STRUCK and here.harm((203, 200)) == 0
    assert here.harm((225, 200)) == cover.LORD_STRIKES and here.harm((224, 200)) == 0
    # an archer beside him shoots, and strikes nobody
    assert scene(land(), shooters=[MIDDLE]).harm((201, 200)) == pytest.approx(cover.TAKES[ARCHER])


def test_a_man_strikes_two_tiles_far_but_nobody_on_a_keep_from_the_ground_below():
    x, y = MIDDLE
    around = {(x + i, y + j) for i in range(-2, 3) for j in range(-2, 3)}
    assert set(scene(land()).strikes_at(MIDDLE)) == around
    keep = {(x + i, y + j): (ways.KEEP, 7, 40) for i in range(7) for j in range(7)}
    edge, reach = (x + 6, y + 5), scene(land({7: (40, MIDDLE)}, what=keep))
    assert set(reach.strikes_at(edge)) == {(x + i, y + j) for i in (4, 5, 6) for j in (3, 4, 5, 6)}
    assert not set(reach.strikes_at((x + 7, y + 5))) & set(keep), "nor does he strike down at them"
    # a slope is no wall
    hill = scene(land(high={(x + 1, y): GRASS + cover.ABOVE - 1, (x - 1, y): GRASS + cover.ABOVE}))
    assert set(hill.strikes_at(MIDDLE)) == around - {(x - 1, y)}


def test_at_the_edge_of_the_map_only_what_lies_on_it_is_around_somebody():
    assert set(scene(land(left=0, top=0)).strikes_at((0, 0))) <= {
        (i, j) for i in range(3) for j in range(3)
    }


def test_two_shooters_take_twice_as_much_and_behind_a_house_neither():
    lines = land({1: (STORE, (200, 200))})
    here = scene(lines, shooters=[(192, 202), (192, 203)], blades=[(210, 202)])
    assert here.harm((195, 202)) == pytest.approx(2 * cover.TAKES[ARCHER])
    assert here.harm((205, 202)) == 0


def test_how_many_tiles_somebody_has_still_to_go_goes_by_the_ways_her_men_have():
    goal = (200, 180)
    open_ground = scene(land()).to_go(goal)
    assert open_ground.cost(goal) == 0
    for here in ((201, 181), (200, 220), (170, 200), (231, 149 + 21)):
        assert open_ground.cost(here) == ways.apart(here, goal), here
    # a row of rocks between them, open only in the west: the way round it counts
    rocks = [(x, 190) for x in range(170, LEFT + SIDE)]
    around = scene(land(rocks=rocks)).to_go(goal)
    assert around.cost((200, 200)) == 31 + 31 and around.cost((200, 185)) == 5
    # nobody gets there through somebody else's gate, for that one shuts
    shut, open_to_him = (scene(gated(), team=team).to_go(BEHIND) for team in ((2,), (4,)))
    assert shut.cost(BEFORE) is None and shut.cost((220, 200)) == 10
    assert open_to_him.cost(BEFORE) == 15


@pytest.mark.parametrize("merlon", [0, ways.MERLON])
def test_over_his_walls_somebody_has_as_far_to_go_as_the_climb_takes(merlon):
    tiles = {(LINE, y) for y in range(TOP, TOP + SIDE)}
    here = scene(
        land(
            high=dict.fromkeys(tiles, GRASS + 90), what=dict.fromkeys(tiles, (0x100 | merlon, 0, 0))
        )
    )
    on_foot, over = here.to_go(BEHIND), here.to_go(BEHIND, climbs=True)
    assert over.cost((LINE + 2, 205)) == on_foot.cost((LINE + 2, 205)) == 8
    assert on_foot.cost(BEFORE) is None and on_foot.cost(MIDDLE) is None
    # 36 ticks on top and 15 until he is down: two steps and the one of the tile itself
    assert over.cost(MIDDLE) == 9 + 2 + 1
    # nobody has to look farther than who asks wants to know
    for far, there in (11, None), (12, 12):
        near = here.to_go(BEHIND, climbs=True, far=far)
        assert near.cost((LINE + 2, 205)) == 8 and near.cost(MIDDLE) == there
    way = here.march(BEFORE, [BEHIND], MIDDLE)
    # onto a merlon nobody climbs, he only gets down from there
    assert over.cost(BEFORE) == (None if merlon else len(way) - 1) and (way is None) == bool(merlon)


def test_who_climbs_has_no_way_through_his_gate_either():
    shut, open_to_him = (scene(gated(), team=team) for team in ((2,), (4,)))
    assert shut.to_go(BEHIND, climbs=True).cost(BEFORE) is None
    assert open_to_him.to_go(BEHIND, climbs=True).cost(BEFORE) == 15


def test_the_sides_of_a_house_are_the_tiles_beside_it_without_its_corners():
    lines = land({1: (HOVEL, (200, 200)), 2: (HOVEL, (204, 200))}, rocks={(201, 199)})
    here = scene(lines)
    tiles = {tile for _, tile in here.sides(house(1, HOVEL, (200, 200)))}
    north = {(200, 199), (202, 199), (203, 199)}  # on the rock nobody stands
    south, west = {(x, 204) for x in range(200, 204)}, {(199, y) for y in range(200, 204)}
    assert tiles == north | south | west  # in the east the next house begins


def test_beside_a_house_the_line_is_looked_at_exactly():
    lines = land({1: (STORE, (200, 200))})
    here = scene(lines, shooters=[(180, 190), (222, 230)], blades=[(210, 202)])
    for _, tile in here.sides(house(1, STORE, (200, 200))):
        free = sum(lines.open(ways.cell(at), ways.cell(tile)) for at in ((180, 190), (222, 230)))
        assert here.exactly(tile) == pytest.approx(free * cover.TAKES[ARCHER])
    beside = scene(lines, shooters=[(180, 190)], blades=[(196, 190)])
    assert beside.exactly((195, 190)) == pytest.approx(cover.TAKES[ARCHER] + cover.STRUCK)


def test_an_exact_look_is_taken_once_and_only_where_somebody_sees_them():
    lines, one = land({1: (HOVEL, (200, 200))}), house(1, HOVEL, (200, 200))
    here = scene(lines, shooters=[(185, 200)])
    assert here.exactly((240, 200)) == 0 and not lines.free
    sides, harm = here.sides(one), here.exactly((199, 200))
    here.shooters.clear()
    assert harm > 0 and here.exactly((199, 200)) == harm and here.sides(one) is sides


def test_only_so_many_shooters_who_have_moved_are_looked_at_anew(monkeypatch):
    monkeypatch.setattr(cover, "VIEWS", 2)
    lines = land()

    def look(y):
        hostile = {nr: (190 + nr, y) for nr in range(5)}
        cover.Scene(lines, hostile, dict.fromkeys(hostile, ARCHER), [], [MIDDLE], "hers")
        return len(lines.views)

    assert look(180) == 5  # whom she has never seen before is always looked at
    # on the way she goes by what each of them saw from where he stood; then two at each picture
    assert [look(181) for _ in range(5)] == [5, 7, 9, 10, 10]


def walled():
    """A long row of storehouses with a shooter's post in the north of it and a spearman who sees everything."""
    lines = land({1 + at: (STORE, (176 + 5 * at, 200)) for at in range(8)})
    return scene(lines, shooters=[(195, 185)] * 6, blades=[(196, 193)], around=[(196, 200)])


def test_the_way_of_least_harm_goes_around_behind_the_houses():
    here = walled()
    start, goal = (170, 190), (222, 208)
    careful, hasty = here.tree(start, 1, [[goal]]), here.tree(start, 1000, [[goal]])
    under_fire = [sum(here.harm(tile) > 0 for tile in tree.way(goal)) for tree in (careful, hasty)]
    assert under_fire[0] < under_fire[1]
    assert ways.apart(start, goal) <= len(hasty.way(goal)) - 1 <= len(careful.way(goal)) - 1
    assert careful.way(goal)[0] == start and careful.way(goal)[-1] == goal
    assert careful.cost(goal) == pytest.approx(here.costs(careful.way(goal), 1))
    assert hasty.cost(goal) == pytest.approx(here.costs(hasty.way(goal), 1000))


def test_a_tree_ends_when_its_goals_are_met_or_after_so_many_tiles():
    here = scene(land())
    near = here.tree(MIDDLE, 1, [[(203, 200)]])
    assert near.cost((203, 200)) == 3 * cover.PACE and near.cost((240, 200)) is None
    assert len(here.tree(MIDDLE, 1, most=50).reached()) == 50
    assert set(near.reached()) >= {(203, 200), MIDDLE}


def test_where_there_is_no_cover_they_wait_far_from_every_shooter():
    here = scene(land(), shooters=[MIDDLE])
    way = here.out((212, 200), 1)
    assert way[0] == (212, 200) and here.hidden(way[-1])
    off = [ways.apart(tile, MIDDLE) for tile in way]
    assert off[-1] == cover.FAR_OFF and max(off[:-1]) < cover.FAR_OFF
    assert here.out((240, 200), 1) == [(240, 200)]


def test_who_waits_goes_far_off_even_when_a_wall_is_nearer():
    # match 20261230T154958Z: two stood behind something 25 tiles from Nizar's archers, had to leave and were hit on their way
    wall = {(221, y) for y in range(180, 221)}
    here = scene(land(rocks=wall), shooters=[MIDDLE])
    waits, passes = here.out((212, 200), 1), here.out((212, 200), 1, waits=False)
    assert ways.apart(waits[-1], MIDDLE) == cover.FAR_OFF
    assert here.hidden(passes[-1]) and len(passes) < len(waits)


def test_where_there_is_no_way_so_far_off_they_wait_out_of_sight():
    rocks = {(233, y) for y in range(TOP, TOP + SIDE)}
    rocks |= {(x, y) for x in range(200, 234) for y in (190, 210)} | {
        (199, y) for y in range(190, 211)
    }
    here = scene(land(rocks=rocks), shooters=[MIDDLE])
    way = here.out((212, 200), 1)
    assert here.hidden(way[-1]) and not here.hidden(way[-2])


def lit(houses, burning, flames=(), **more):
    """land(), and these of its houses burn, and a flame is on these tiles."""
    lines = land(houses, **more)
    rows = [[*row, 500 * (row[0] in burning)] for row in table(houses)["rows"]]
    lines.map.build({"columns": [*table(houses)["columns"], "fire"], "rows": rows})
    lines.map.fires("x y\n" + "".join("%d %d\n" % tile for tile in flames))
    return lines


def test_around_a_house_that_burns_everybody_loses_health_up_to_two_steps_from_it():
    houses = {1: (HOVEL, (200, 200)), 2: (HOVEL, (220, 200))}
    now = scene(lit(houses, {1}))
    row = {steps: now.harm((199 - steps, 201)) for steps in range(4)}
    assert row == {0: cover.HEAT[1], 1: cover.HEAT[2], 2: 0, 3: 0}
    # up, down, left and right: a corner is two steps away
    assert now.harm((199, 199)) == cover.HEAT[2] and now.harm((198, 199)) == 0
    assert now.harm((219, 201)) == 0, "the other house does not burn"
    assert now.burns((199, 201)) == now.exactly((199, 201)) == cover.HEAT[1]
    # and of the sides of a house that stands beside it she takes one the flames do not reach
    beside = scene(lit({1: (HOVEL, (200, 200)), 3: (HOVEL, (205, 200))}, {1}))
    cost = {tile: harm for harm, tile in beside.sides(house(3, HOVEL, (205, 200)))}
    assert cost[204, 201] == cover.HEAT[1] and cost[209, 201] == 0


def test_where_a_flame_is_it_takes_a_hundred_a_tick_but_not_on_a_wall():
    wall = {(180, 180): (0x100, 0, 0), (182, 180): (ways.TREE, 0, 0)}
    now = scene(lit({}, (), [(180, 180), (181, 180), (182, 180)], what=wall))
    assert [now.burns((x, 180)) for x in range(180, 184)] == [0, cover.FLAME, cover.FLAME, 0]
    # nor does it pass a wall: behind it stands nobody in the fire
    behind = {(199, y): (0x100, 0, 0) for y in range(196, 208)}
    hut = {1: (HOVEL, (200, 200))}
    assert scene(lit(hut, {1})).burns((198, 201)) == cover.HEAT[2]
    assert scene(lit(hut, {1}, what=behind)).burns((198, 201)) == 0


def test_a_fire_thrower_prices_each_person_at_risk_and_the_route_can_go_around():
    thrower = 76  # source: shc-lexicon units.json, UT_A_FIRETHROWER
    heat = 50  # source: shc-lexicon spread_rules.json, fire thrower damage per tick
    post, through, out = (200, 200), (209, 200), (212, 200)  # source: synthetic meadow
    now = scene(land(), [post], kind=thrower)
    assert now.burns(through) == 0
    assert now.area_fire(through) == heat and now.area_fire(out) == 0
    assert not now.safe(through)
    assert now.costs([out, through], 0, men=4) == cover.PACE * heat * 4
    start, goal = (188, 206), (212, 206)  # source: synthetic meadow
    route = now.tree(start, 5, men=4).way(goal)
    assert route[0] == start and route[-1] == goal
    assert all(now.area_fire(tile) == 0 for tile in route)
    archer = scene(land(), [post])
    assert archer.area_fire(through) == 0 and archer.harm(through) > 0
    covered = scene(land({1: (HOVEL, (202, 199))}), [post], kind=thrower)
    assert covered.area_fire((207, 200)) == 0  # source: behind the test house


def test_a_storm_treats_the_fire_thrower_as_ground_fire():
    target = (209, 200)  # source: synthetic meadow
    now = scene(land(), [MIDDLE], kind=76)  # source: shc-lexicon units.json
    shooters, visible, fire, _ = load("aims").Aims().seen(now, [target])
    assert shooters == [{}] and visible == [True]
    assert fire == [50]  # source: shc-lexicon spread_rules.json


def test_her_men_go_around_the_flames():
    lines = lit({1: (HOVEL, (200, 200))}, {1})
    now, start, goal = scene(lines), (190, 201), (212, 201)
    around = now.tree(start, 5.0).way(goal)
    assert not any(now.burns(tile) for tile in around)
    # out of a fire they go the shortest way
    out = now.tree((204, 201), 5.0).way((212, 201))
    assert len(out) == 9
    # each of them burns: a detour many of them take costs them time, and the fire as many times
    row = [(x, 199) for x in range(196, 208)]
    one, many = now.costs(row, 0.0), now.costs(row, 0.0, 9)
    assert many == pytest.approx(9 * one) and one > 0
    assert now.costs(row, 5.0, 9) == pytest.approx(9 * one + 11 * 5.0 * cover.PACE)


def test_so_many_men_go_farther_around_a_fire_than_one_for_whom_the_same_time_is_worth_as_much():
    # a street of fire: through it two tiles are hot, around it the way is longer
    street = [(200, y) for y in range(190, 211)]
    now = scene(lit({}, (), street))
    start, goal, price = (195, 200), (205, 200), 60.0
    through = now.tree(start, price).way(goal)
    around = now.tree(start, price, men=20).way(goal)
    assert any(now.burns(tile) for tile in through) and not any(map(now.burns, around))


def test_across_the_map_they_go_around_the_flames_too_as_long_as_a_way_leads_around():
    street = [(200, y) for y in range(190, 211)]
    now = scene(lit({}, (), street))
    way = now.march((190, 200), [(210, 200)], (210, 200))
    assert way[-1] == (210, 200) and not any(map(now.burns, way))
    whole = [(200, y) for y in range(TOP, TOP + SIDE)]
    way = scene(lit({}, (), whole)).march((190, 200), [(210, 200)], (210, 200))
    assert way[-1] == (210, 200)


def test_the_way_out_is_the_one_that_costs_least():
    rocks = {
        (x, y) for x in (188, 212) for y in range(180, 221)
    }  # to the east and the west it is shut
    lines = land({1: (STORE, (198, 212)), 2: (STORE, (203, 212))}, rocks=rocks)
    here = scene(lines, shooters=[(190, 185), (194, 186)], blades=[(200, 230), (207, 178)])
    for start in ((200, 200), (190, 205), (210, 190)):
        way, tree = here.out(start, 2), here.tree(start, 2)
        assert not rocks & set(way) and all(map(ways.apart, way, way[1:]))
        least, covered = (
            min(tree.cost(tile) for tile in tree.reached() if fits(tile))
            for fits in (here.hidden, here.covered)
        )
        # behind a house, when that is hardly farther: there no shooter has a line to them either
        near = covered <= least + cover.ROUND_IT * cover.PACE * 2
        assert here.costs(way, 2) == pytest.approx(covered if near else least)
        assert here.covered(way[-1]) == near


def test_who_cannot_get_out_of_their_sight_stays():
    pit = {(x, y) for x in range(198, 203) for y in range(198, 203)} - {MIDDLE}
    assert scene(land(rocks=pit), shooters=[(190, 200)]).out(MIDDLE, 1) == [MIDDLE]


def test_between_two_stations_the_way_of_the_game_costs_hardly_more():
    here = walled()
    way = here.tree((170, 190), 1, [[(222, 208)]]).way((222, 208))
    stations = here.stations(way, 1, cover.STAGE)
    assert stations[-1] == (222, 208) and set(stations) <= set(way)
    at = [0, *(way.index(tile) for tile in stations)]
    for one, other in zip(at, at[1:], strict=False):
        assert 0 < other - one <= cover.STAGE
        walked = here.map.way(cover.ASSASSIN, way[one], way[other]).tiles
        assert here.costs(walked, 1) <= cover.MORE * here.costs(way[one : other + 1], 1) + 1e-6
    assert here.stations(way[:1], 1) == []
    # on open ground the way of the game is as good as any: there is only one, however far it is
    field = scene(land())
    way = field.tree((165, 165), 1, [[(230, 230)]]).way((230, 230))
    assert len(way) > 2 * cover.STAGE and field.stations(way, 1) == [(230, 230)]


def test_stations_lie_as_far_apart_as_the_way_of_the_game_allows():
    tiles = [(160 + x, 200) for x in range(61)]
    short = ways.Ways()
    short.read(meadow())
    game_s = lambda one, other: short.way(cover.ASSASSIN, one, other)  # noqa: E731
    count = lambda way: len(way) - 1  # noqa: E731
    assert cover.stations(game_s, tiles, count) == [(184, 200), (208, 200), (220, 200)]
    # farther than twelve tiles the game goes a way that costs too much
    dear = lambda way: count(way) * (2 if len(way) > 13 and type(way) is tuple else 1)  # noqa: E731
    way = lambda one, other: type("Way", (), {"tiles": tuple(game_s(one, other).tiles)})  # noqa: E731
    assert cover.stations(way, tiles, dear) == [(160 + 12 * at, 200) for at in range(1, 6)]
    # it may cost so much more, but no more than that
    for share, first in ((1, (184, 200)), (1.01, (161, 200))):
        more = cover.MORE * share
        dearer = lambda way, more=more: count(way) * (more if type(way) is tuple else 1)  # noqa: E731
        assert cover.stations(way, tiles, dearer)[0] == first
    # it knows none at all: tile by tile
    assert cover.stations(lambda one, other: None, tiles[:5], count) == tiles[1:5]


def test_who_is_seen_but_neither_shot_at_nor_struck_goes_no_longer_way_for_it():
    # a spearman in the middle of the straight way: he strikes nobody who keeps three tiles off
    here = scene(land(), blades=[(200, 200)])
    start, goal = (170, 203), (230, 203)
    way = here.tree(start, 1, [[goal]]).way(goal)
    assert len(way) == 61 and not all(here.hidden(tile) for tile in way)
    assert here.costs(way, 1) == cover.PACE * 60


def test_a_tree_keeps_within_so_many_tiles_of_a_place():
    here = scene(land())
    tree = here.tree(MIDDLE, 1, within=((210, 200), 15))
    inside = {(x, y) for x in range(195, 226) for y in range(185, 216)}
    assert set(tree.reached()) == inside
    assert tree.cost((194, 200)) is None and tree.cost((225, 200)) is not None


def test_whom_the_shooters_are_busy_with_draws_their_fire_from_the_others():
    here = scene(land(), shooters=[(200, 190), (200, 191)], blades=[(200, 205)])
    start, goal = (190, 195), (194, 195)
    both = here.shoot(here.marks(goal))
    first = both & -both
    assert both == here.who[ways.cell(goal)] != first and here.hits(both) == 2 * here.hits(first)

    def cost(**more):
        return here.tree(start, 0, [[goal]], **more).cost(goal)

    free = cost()
    assert cost(drawn=first) == pytest.approx(free / 2)
    assert cost(drawn=both) == 0
    assert cost(drawn=both, share=0.25) == pytest.approx(free / 4)


def test_who_is_so_surely_seen_is_shot_at():
    here = scene(land(), shooters=[MIDDLE])
    assert here.marks((220, 200)) and not here.marks((221, 200))
    assert here.harm((221, 200)) > 0, "now and then one hits him all the same"
    assert here.fire(here.marks((220, 200))) == pytest.approx(cover.volley.rate(ARCHER, 20))


def test_a_shooter_takes_the_nearest_he_sees_and_takes_more_the_nearer_he_is():
    rate, slinger = cover.volley.rate, 72
    here = scene(land(), shooters=[MIDDLE], blades=[(230, 200), (190, 200), (200, 170)])
    near, far, farther = (here.marks((x, 200)) for x in (206, 215, 230))
    assert [here.fire(marks) for marks in (near, far, farther)] == [
        pytest.approx(rate(ARCHER, tiles)) for tiles in (6, 15, 30)
    ]
    assert here.fire(near | far | farther, 3) == here.fire(near) and here.fire(0) == 0
    # two of them at two men take each his own, at one man less than twice as much
    pair = scene(land(), shooters=[MIDDLE, (200, 201)])
    at = pair.marks((206, 200))
    assert pair.fire(at, 2) == pytest.approx(2 * rate(ARCHER, 6))
    assert rate(ARCHER, 6) < pair.fire(at) < pair.fire(at, 2) == pair.fire(at, 9)
    assert pair.shoot(at) == 3 and pair.shoot(0) == 0
    # a slinger's last stretch ends where he shoots no farther
    hostile = {1: MIDDLE, 2: (222, 201)}
    sling = cover.Scene(land(), hostile, {1: slinger, 2: 24}, [], [MIDDLE])
    assert sling.fire(sling.marks((222, 200))) == pytest.approx(rate(slinger, 22)) != 0


def test_across_the_map_they_go_the_game_s_way_to_the_nearest_goal():
    here = scene(land())
    way = here.march((170, 200), [(230, 240), (190, 200)], MIDDLE)
    assert (way[0], way[-1], len(way)) == ((170, 200), (190, 200), 21)


def test_with_nobody_in_the_way_they_look_for_it_once_on_foot_and_once_over_walls(monkeypatch):
    pit = {(x, y) for x in range(218, 223) for y in range(198, 203)} - {(220, 200)}
    here, asked = scene(land(rocks=pit)), []
    look = lambda *a, **more: asked.append((more["closed"], more["climbs"]))  # noqa: E731
    monkeypatch.setattr(here.map, "nearest", look)
    assert here.march(MIDDLE, [(220, 200)], MIDDLE) is None and asked == [([], False), ([], True)]
    asked.clear()
    assert here.march(MIDDLE, [(220, 200)], MIDDLE, walls=False) is None and asked == [([], False)]


ON_FOOT, CLIMBS = [(3, False), (1, False), (2, False)], [(3, True), (2, True), (1, True)]


@pytest.mark.parametrize(
    ("leads", "taken", "asks"),
    [
        ({3, 2, 1}, 3, ON_FOOT[:1]),
        ({2, 1}, 2, ON_FOOT),
        ({1}, 1, ON_FOOT),
        # where nobody gets in on foot around the gates alone nobody does around more
        (set(), None, [*ON_FOOT[:2], *CLIMBS]),
    ],
)
def test_they_go_around_eyes_and_fire_as_far_as_a_way_leads_there(monkeypatch, leads, taken, asks):
    """1: around the gates, 2: around what burns, too, 3: around who stands far from his keep as well."""
    here, asked = scene(land(), blades=[(160, 200)], around=[MIDDLE], team=(2,)), []
    here.gates, here.heat = {ways.cell((210, 170))}, {ways.cell((210, 190)): 50.0}

    def look(*_a, closed, climbs):
        many = min(len(closed), 3)
        asked.append((many, climbs))
        return types.SimpleNamespace(tiles=[(many, 0)]) if many in leads else None

    monkeypatch.setattr(here.map, "nearest", look)
    way = here.march(MIDDLE, [(230, 200)], (270, 200))
    assert (way and way[0][0]) == taken and asked == asks


def test_across_the_map_they_keep_out_of_the_eyes_of_every_other_castle():
    keep, start, goal = (270, 200), (160, 160), (160, 240)
    other = scene(land(), blades=[(160, 200)], around=[start])
    assert ways.apart((160, 200), keep) > cover.HIS_EYES
    assert all(other.hidden(tile) for tile in other.march(start, [goal], keep))
    # his own soldiers are the wave's business: here they go the straight way
    own = scene(land(), blades=[(215, 200)], around=[start])
    straight = own.march((215, 160), [(215, 240)], keep)
    assert len(straight) == 81 and any(not own.hidden(tile) for tile in straight)
    # when there is no way around him they go all the same
    blind = scene(land(), blades=[(160, 200)], around=[start])
    assert blind.march((160, 190), [(160, 210)], keep)[-1] == (160, 210)


# a wall of rock across the whole land with an open gate of place 4 in it, and a gap far to the south
BEFORE, BEHIND, GAP = (195, 200), (210, 200), 240
WALLED = {(x, y) for x in range(200, 205) for y in range(TOP, TOP + SIDE)}
WALLED -= {(x, y) for x in range(200, 205) for y in range(198, 203)}
WITH_A_GAP = {tile for tile in WALLED if tile[1] != GAP}


def gated(rocks=WALLED):
    return land({9: (GATE, (200, 198))}, rocks=rocks, gates={9: (200, 198)})


def goes_through(tiles):
    return any(200 <= x < 205 and 198 <= y < 203 for x, y in tiles)


LINE = 200  # a wall, a tile thick and 90 high, runs along it across the whole land
FOOT = (LINE - 1, 200)


def walls(*lines, gaps=(), rise=90):
    """A land with walls along these lines, but for the gaps in them."""
    row = [y for y in range(TOP, TOP + SIDE)]
    high = {(x, y): GRASS + rise for x in lines for y in row if (x, y) not in gaps}
    return land(high=high, what={tile: (0x100, 0, 0) for tile in high})


@pytest.mark.parametrize(("gaps", "over"), [([(LINE, GAP)], False), ((), True)])
def test_over_a_wall_they_go_only_when_no_way_leads_there_on_foot(gaps, over):
    here = scene(walls(LINE, gaps=gaps))
    way = here.march(BEFORE, [BEHIND], MIDDLE)
    through = next(tile for tile in way if tile[0] == LINE)
    assert way[-1] == BEHIND and (through != (LINE, GAP)) == over
    # as far as its foot they walk
    foot = way[way.index(through) - 1]
    assert here.ahead(way) == (way[: way.index(foot) + 1] if over else way)
    trees = [here.tree(BEFORE, 1, [[BEHIND]], climbs=climbs) for climbs in (False, True)]
    assert [tree.cost(BEHIND) is not None for tree in trees] == [not over, True]


def test_from_where_they_gather_she_plans_no_way_through_a_gate_that_shuts_before_them():
    """Until 01.01.2027 she took the gate that had shut for a new wall, and 142 men turned round on their way in."""
    line = [(LINE, y) for y in range(TOP, TOP + SIDE) if not 198 <= y < 203]
    high, what = dict.fromkeys(line, GRASS + 90), {tile: (0x100, 0, 0) for tile in line}
    here = scene(
        land({9: (GATE, (LINE, 198))}, high=high, what=what, gates={9: (LINE, 198)}), team={2, 3}
    )
    start, lord = (LINE - 1, 198 - 20), (LINE + 30, 198 - 20)
    assert goes_through(here.led(start, lord).tiles)
    entry = load("aims").Aims().way_in(here, start, lord)
    assert not goes_through(entry) and len(here.ahead(entry)) < len(entry)
    # where there is no way with his gates shut it is the one through the gate: while he marches off himself they stand open
    here = scene(gated(), team={2, 3})
    assert here.led_in(BEFORE, BEHIND) is None
    far = BEFORE[0] - 20, BEFORE[1]
    assert goes_through(load("aims").Aims().way_in(here, far, BEHIND))


def test_told_to_tear_a_house_down_they_go_beside_it_and_who_finds_no_room_there_farther_out():
    corner = 196, 196
    here, hovel = scene(land({1: (HOVEL, corner)})), house(1, HOVEL, corner)

    def square(far):
        row = range(corner[0] - far, corner[0] + hovel.side + far)
        return {(x, y) for x in row for y in row}

    beside = here.spread(hovel, 1)
    assert set(beside) == square(1) - square(0) and here.spread(hovel, len(beside)) == beside
    more = here.spread(hovel, len(beside) + 1)
    assert set(more) == square(2) - square(0) and more[: len(beside)] == beside


@pytest.mark.parametrize(
    ("off", "over", "team"),
    [
        (-18, False, {2, 3}),
        (-17, True, {2, 3}),
        (17, True, {2, 3}),
        (18, False, {2, 3}),
        (9, False, {2, 4}),
    ],
)
def test_told_to_attack_they_go_around_to_a_gate_that_stands_open_farther_off(off, over, team):
    line = [(LINE, y) for y in range(TOP, TOP + SIDE) if not 198 <= y < 203]
    high, what = dict.fromkeys(line, GRASS + 90), {tile: (0x100, 0, 0) for tile in line}
    lines = land({9: (GATE, (LINE, 198))}, high=high, what=what, gates={9: (LINE, 198)})
    start, goal = (LINE - 1, 198 + off), (LINE + 40, 198 + off)
    here = scene(lines, team=team)
    led = here.led(start, goal)
    assert bool(led.climbs) == over and goes_through(led.tiles) != over and led.tiles[-1] == goal
    # a drawbridge goes up with its gate, however near to it they are
    bridge = [ways.cell((LINE - 5 + n % 5, 198 + n // 5)) for n in range(25)]
    here.map.stands[8] = ways.BRIDGE, bridge
    here.gates = here.gates | set(bridge)
    led = here.led((LINE - 18, 200), goal)
    assert goes_through(led.tiles) and not led.climbs
    assert not set(map(ways.cell, led.tiles)).isdisjoint(bridge)


FARTHER = (LINE - 1, 230)  # the foot of the wall at LINE, 30 tiles farther south than need be


def by_the_south(here, start=(180, 200)):
    """A way over the wall at LINE that climbs it from there, as paced() has it."""
    tiles = [start]
    for goal in (FARTHER, (LINE + 1, FARTHER[1]), BEHIND):
        tiles += here.map.way(cover.ASSASSIN, tiles[-1], goal, climbs=True).tiles[1:]
    return here.paced(tiles)


def led_from(here, tile):
    """The game's way from there to who stands BEHIND the wall, up to the first tile beside him."""
    tiles, beside = here.paced(here.led(tile, BEHIND).tiles), here.strikes_at(BEHIND)
    return tiles[: next(n for n, one in enumerate(tiles) if one in beside) + 1]


@pytest.mark.parametrize("early", [cover.AHEAD, 9])
def test_from_where_they_are_told_to_attack_him_the_game_leads_them_over_his_walls(early):
    here = scene(walls(LINE))
    hers = by_the_south(here)
    ahead = here.ahead(hers)
    at = len(ahead) - 1 - early
    assert ahead[-1] == FARTHER
    # hers up to there, and from there on the shortest one: over the wall as soon as they come to it
    way = here.as_led(hers, BEHIND, early=early)
    assert way == hers[:at] + led_from(here, hers[at]) != hers
    # told once more it stays the same
    assert here.as_led(way, BEHIND, early=early) == way
    # not before they have gathered
    last = len(ahead) - 2
    assert here.as_led(hers, BEHIND, last, early) == hers[:last] + led_from(here, hers[last])


def test_who_comes_by_the_foot_of_the_wall_before_climbs_it_when_he_comes_back():
    """In a replayed match (27.12.2026) three who stood beside the wall went to where the others waited, and in with them."""
    here = scene(walls(LINE))
    hers = by_the_south(here)
    foot = len(here.ahead(hers)) - 1
    there_and_back = hers[: foot + 1][::-1] + hers[1:]
    assert here.ahead(there_and_back) == there_and_back[: 2 * foot + 1]
    way = here.as_led(there_and_back, BEHIND, foot)
    assert way[: foot + 1] == there_and_back[: foot + 1]
    assert way[foot:] == here.as_led(hers, BEHIND)


def test_who_starts_nearer_to_the_wall_than_that_is_told_on_the_first_tile():
    here = scene(walls(LINE))
    hers = by_the_south(here, start=(LINE - 3, 229))
    assert here.as_led(hers, BEHIND) == led_from(here, hers[0]) != hers


def test_where_the_game_finds_no_way_from_there_she_keeps_to_hers(monkeypatch):
    here = scene(walls(LINE))
    hers = by_the_south(here)
    monkeypatch.setattr(here, "led", lambda _start, _goal: None)
    assert here.as_led(hers, BEHIND) is hers


def test_a_way_on_foot_stays_as_she_has_planned_it():
    here = walled()
    way = here.tree((170, 190), 1, [[(222, 208)]]).way((222, 208))
    assert here.as_led(way, (222, 208)) is way


def test_where_a_gate_farther_off_would_lead_them_around_she_reckons_with_the_walls_before_them():
    line = [(LINE, y) for y in range(TOP, TOP + SIDE) if not 170 <= y < 175]
    high, what = dict.fromkeys(line, GRASS + 90), {tile: (0x100, 0, 0) for tile in line}
    lines = land({9: (GATE, (LINE, 170))}, high=high, what=what, gates={9: (LINE, 170)})
    here = scene(lines, team={2, 3})
    hers = by_the_south(here)
    at = len(here.ahead(hers)) - 1 - cover.AHEAD
    around = here.led(hers[at], BEHIND)
    assert goes_by(around.tiles, 170) and not around.climbs
    way = here.as_led(hers, BEHIND)
    assert way[: at + 1] == hers[: at + 1] and here.ahead(way) != way and not goes_by(way, 170)


def goes_by(tiles, top):
    """Whether a way leads through the gate in the wall whose first row this is."""
    return any(x == LINE and top <= y < top + 5 for x, y in tiles)


@pytest.mark.parametrize(
    ("rise", "times"), [(90, [1, 1 + 23, 1 + 2, 1, 1]), (160, [1, 1 + 45, 1 + 2, 1 + 2, 1])]
)
def test_at_the_foot_of_a_wall_they_are_for_as_long_as_the_climb_takes(rise, times):
    here = scene(walls(LINE, rise=rise))
    way = here.paced([(198 + x, 200) for x in range(5)])
    # 373 or 720 ticks until he is up, 36 more on top before he slides down, for 15 or 33
    assert [way.count(tile) for tile in dict.fromkeys(way)] == times
    # on foot a tile counts once, and where tiles do not touch there is nothing to climb
    assert here.paced([(190, 200), (191, 201)]) == [(190, 200), (191, 201)]
    assert here.ahead([(190, 200), BEHIND]) == [(190, 200), BEHIND]


@pytest.mark.parametrize("shooters", [(), [(190, 206)]])
def test_a_way_over_a_wall_costs_what_they_lose_while_they_hang_there(shooters):
    here = scene(walls(LINE), shooters=shooters, blades=[(196, 206)] if shooters else ())
    tree = here.tree(BEFORE, 1, [[BEHIND]], within=(MIDDLE, 12), climbs=True)
    tick = lambda tile: 1 + here._harm(ways.cell(tile))  # noqa: E731
    way = list(dict.fromkeys(tree.way(BEHIND)))
    at = way.index(next(tile for tile in way if tile[0] == LINE))
    foot, top, beyond = way[at - 1 : at + 2]
    on_foot = sum(cover.PACE * tick(tile) for tile in [*way[1:at], *way[at + 2 :]])
    climb = 373 * tick(foot) + cover.PACE * tick(top) + 36 * tick(top) + cover.PACE * tick(beyond)
    assert tree.cost(BEHIND) == pytest.approx(on_foot + climb)
    assert (tick(foot) > 1) == bool(shooters)
    # and that is the way the tree gives, tile by tile as often as they are there
    assert tree.way(BEHIND) == here.paced(way) != way


def test_out_of_her_own_castle_they_go_by_the_gate_and_not_over_her_wall():
    door = (190, 215)
    here = scene(walls(190, LINE, gaps=[door]))
    way = here.march((185, 200), [BEHIND], MIDDLE)
    assert [tile for tile in way if tile[0] == 190] == [door] and way[-1] == BEHIND
    # shut in on all sides they climb hers, too
    shut = scene(walls(190, LINE)).march((185, 200), [BEHIND], MIDDLE)
    assert {tile[0] for tile in shut} >= {190, LINE}


def test_where_a_wall_can_be_climbed_changes_with_the_houses_beside_it():
    lines = walls(LINE)
    foot = ways.cell(FOOT)
    before = lines.over()[foot]
    changed(lines, {7: (HOVEL, (LINE - 4, 199))})
    beside_it = lines.over()[foot]
    changed(lines, {})
    assert before and not beside_it and lines.over()[foot] == before


@pytest.mark.parametrize(("team", "gets_there"), [({2, 3}, False), ({2, 4}, True), (None, True)])
def test_an_open_gate_of_an_enemy_is_shut_before_they_are_through(team, gets_there):
    here = scene(gated(), team=team)
    way = here.march(BEFORE, [BEHIND], MIDDLE)
    assert bool(way) is gets_there and (not way or goes_through(way))
    assert (here.tree(BEFORE, 1, [[BEHIND]]).cost(BEHIND) is not None) is gets_there
    assert bool(here.way(cover.ASSASSIN, BEFORE, BEHIND)) is gets_there
    slaves = cover.Plain(here, RATES)
    assert (slaves.tree(BEFORE, 1, 10, [[BEHIND]]).cost(BEHIND) is not None) is gets_there
    some = slaves.branches([BEFORE], 1, 10, [[BEHIND]], 30)
    assert (some.cost(BEHIND) is not None) is gets_there


def test_they_take_the_gap_in_the_wall_and_not_the_open_gate():
    here = scene(gated(WITH_A_GAP), team={2, 3})
    assert goes_through(scene(gated(WITH_A_GAP)).march(BEFORE, [BEHIND], MIDDLE))
    for way in (
        here.march(BEFORE, [BEHIND], MIDDLE),
        here.tree(BEFORE, 1, [[BEHIND]]).way(BEHIND),
    ):
        assert any(y == GAP for x, y in way) and not goes_through(way)
        stations = [BEFORE, *here.stations(way, 1)]
        walked = [
            here.map.way(cover.ASSASSIN, *pair).tiles
            for pair in zip(stations, stations[1:], strict=False)
        ]
        assert stations[-1] == BEHIND and not any(map(goes_through, walked))


def test_nobody_gets_out_of_sight_through_the_gate_of_an_enemy():
    # his archers and his soldier stand on their side of the wall
    seen = {"shooters": [(186, 200)], "blades": [(186, 201)]}
    assert goes_through(scene(gated(), **seen).out((199, 200), 1))
    assert not goes_through(scene(gated(), **seen, team={2, 3}).out((199, 200), 1))


def test_no_way_leads_to_a_tile_in_the_rock():
    rocks = {(x, y) for x in range(218, 223) for y in range(198, 203)} - {(220, 200)}
    here = scene(land(rocks=rocks))
    assert here.march(MIDDLE, [(220, 200)], (240, 200)) is None
    assert here.tree(MIDDLE, 1, [[(220, 200)]]).cost((220, 200)) is None


def test_a_place_goes_on_from_what_it_knew_of_the_shooters():
    lines = land()

    def look(hostile, place="hers"):
        return cover.Scene(lines, hostile, dict.fromkeys(hostile, ARCHER), [], [MIDDLE], place)

    first = look({1: (190, 200), 2: (190, 210)})
    known = lines.aims["hers"]
    assert bin(first.marks((200, 200))).count("1") == 2
    # one of them has gone, another one has come: his bit is given out again
    after = look({2: (190, 210), 3: (190, 190)})
    assert lines.aims["hers"] is known and after.who is first.who
    assert bin(after.marks((200, 200))).count("1") == 2 and after.who[ways.cell((200, 200))] == 3
    assert after.harm((200, 200)) == pytest.approx(2 * cover.TAKES[ARCHER])
    none = look({})
    assert none.harm((200, 200)) == 0 and not any(none.who)
    # another place of hers has its own
    assert look({1: (190, 200)}, "another").who is not known.who


def test_a_shooter_who_walks_keeps_his_view_until_he_stands():
    lines = land()

    def look(x):
        return cover.Scene(lines, {1: (x, 200)}, {1: ARCHER}, [], [MIDDLE], "hers")

    look(190)
    first = set(lines.views)
    look(191)
    look(192)
    assert set(lines.views) == first, "he is on his way"
    look(192)
    assert set(lines.views) == first | {(ways.cell((192, 200)), cover.REACH[ARCHER])}


def test_who_comes_back_is_looked_at_where_he_is_now():
    # a dead man's number is given out again: the new one stands somewhere else
    lines = land()

    def look(hostile):
        return cover.Scene(lines, hostile, dict.fromkeys(hostile, ARCHER), [], [MIDDLE], "hers")

    look({1: (160, 160)})
    look({})
    assert look({1: (240, 240)}).marks((241, 240))


# --- men whom everybody sees: her slaves ---

RATES = {ARCHER: ((10, 4.0), (30, 2.0), (54, 1.0))}  # (tiles, how many he hits in 1,000 ticks)
SLAVE_PACE = 10


def plain(lines, shooters=(), **more):
    return cover.Plain(scene(lines, shooters=shooters), RATES, **more)


def test_who_of_the_shooters_hits_a_slave_and_how_often():
    here = plain(land({1: (STORE, (205, 198))}), [(190, 200), (225, 200)])
    # the storehouse stands between him and the second one
    ((off, hits),) = here.shots(ways.cell((203, 200))).values()
    assert (off, hits) == (13, 2)
    # the nearer the more, and where nobody has a line nobody hits
    assert [here.falls[ways.cell((x, 200))] for x in (150, 185, 195)] == [1, 4, 4]
    # 9.9 and 10.6 tiles from the first one, and south of the house the second one sees them, too
    assert [here.falls[ways.cell(at)] for at in ((183, 207), (182, 207))] == [4 + 1, 2 + 1]
    free = plain(land(), [(190, 200), (225, 200)])
    assert sorted(free.shots(ways.cell((203, 200))).values()) == [(13, 2), (22, 2)]
    assert free.falls[ways.cell((203, 200))] == 4


def test_where_they_stay_the_line_is_looked_at_exactly():
    shooters = [(180, 190), (222, 230)]
    lines = land({1: (STORE, (200, 200))})
    here = plain(lines, shooters)
    for tile in cover.sides(house(1, STORE, (200, 200)), lines.map):
        cell = ways.cell(tile)
        free = [at for at in shooters if lines.open(ways.cell(at), cell)]
        assert len(here.shots(cell, exactly=True)) == len(free)


def test_with_so_many_times_the_shooters_so_many_times_as_many_fall():
    here, more = plain(land(), [(190, 200)]), plain(land(), [(190, 200)], more=1.5)
    cell = ways.cell((195, 200))
    assert more.falls[cell] == 1.5 * here.falls[cell] == 6
    assert more.shots(cell) == {
        bit: (off, 1.5 * hit) for bit, (off, hit) in here.shots(cell).items()
    }


def test_who_fights_hand_to_hand_kills_around_him_and_the_nearer_the_more():
    here = plain(land(), near=[((200, 200), ((1, 5.0), (3, 2.0)))])
    falls = [here.falls[ways.cell((x, 200))] for x in range(200, 205)]
    assert falls == [5, 5, 2, 2, 0]
    assert here.falls[ways.cell((200, 197))] == here.falls[ways.cell((200, 203))] == 2
    assert here.hands[ways.cell((201, 200))] == 5
    assert not {ways.cell((204, 200)), ways.cell((203, 203))} & set(here.hands)
    # what he kills there is no shot
    assert here.shots(ways.cell((201, 200))) == {}


def test_who_fights_at_the_edge_of_the_map_kills_nobody_at_the_other_end():
    last = ways.WIDE - 5
    here = plain(land(), near=[((200, at), ((3, 2.0),)) for at in (0, last)])
    assert sum(fall > 0 for fall in here.falls) == len(here.hands) < 2 * 29
    assert here.falls[ways.cell((200, 0))] == here.falls[ways.cell((200, last))] == 2


def test_how_many_have_fallen_on_each_tile_of_a_way():
    here = plain(land(), [(190, 200)])
    way = [(182 - x, 200) for x in range(4)]  # 8, 9, 10 and 11 tiles from him
    assert here.lost(way, SLAVE_PACE) == pytest.approx([0, 0.04, 0.08, 0.10])


def test_a_picture_later_the_ground_is_still_as_it_was():
    seen = scene(land(), shooters=[(190, 200)])
    here, cell = cover.Plain(seen, RATES), ways.cell((195, 200))
    before = here.shots(cell)
    seen.who[cell] = 0
    assert before and here.shots(cell) == before


@pytest.mark.parametrize("within", [None, 40])
def test_the_ways_from_a_quiet_start_are_the_same_as_when_every_tile_is_sorted(within):
    """Where nobody shoots the search goes in waves, which is quicker; what comes out may not differ."""
    houses = {n: (STORE, (185 + 6 * (n % 5), 180 + 9 * (n // 5))) for n in range(1, 16)}
    lines = land(houses, rocks={(178, y) for y in range(175, 215)})
    here = plain(lines, [(232, 185), (230, 215), (222, 172)])
    start, goals = (160, 200), [[(215, 190), (216, 190)], [(200, 215)]]
    assert here.falls[ways.cell(start)] == 0
    quick = here.tree(start, 3.0, SLAVE_PACE, goals, within)
    shut = lines.ground(start, within) if within else None
    sure = by_sorting(here, start, goals, shut)
    assert not any(quick.cost(rock) for rock in [(178, y) for y in range(175, 215)])
    if within:
        assert quick.cost((200, 215)) == pytest.approx(sure.cost((200, 215)))
        assert quick.cost((201, 195)) is None and quick.cost((200, 195)) is not None
    else:
        costs = [[tree.cost(tile) for tiles in goals for tile in tiles] for tree in (quick, sure)]
        assert costs[0] == pytest.approx(costs[1]) and None not in costs[0]
    near = [(x, y) for x in range(162, 200, 4) for y in range(182, 219, 4)]
    known = [(quick.cost(tile), sure.cost(tile)) for tile in near if sure.cost(tile) is not None]
    assert len(known) > 50 and all(one == pytest.approx(other) for one, other in known)
    way = quick.way((200, 215))
    assert way[0] == start and way[-1] == (200, 215)
    assert all(ways.apart(one, other) == 1 for one, other in zip(way, way[1:], strict=False))


def by_sorting(here, start, goals=(), shut=None):
    """The same ways as here.tree(start, 3.0, SLAVE_PACE, goals), found tile by tile."""
    step, spare = here._step(3.0, SLAVE_PACE), cover.ROUND_IT * SLAVE_PACE * 3.0
    return cover.grow(here.map.link, {ways.cell(start): 0.0}, step, goals, shut=shut, spare=spare)


@pytest.mark.parametrize("start", [(195, 200), (160, 160)])
def test_to_every_tile_he_finds_the_way_that_costs_least(start):
    """Under fire from the beginning; and from quiet ground through the edge of it."""
    lines = land({1: (STORE, (200, 200)), 2: (STORE, (206, 200)), 3: (TOWER, (190, 210))})
    here = plain(lines, [(190, 200), (230, 230), (228, 190)])
    quick, sure = here.tree(start, 3.0, SLAVE_PACE), by_sorting(here, start)
    tiles = sure.reached()
    assert len(tiles) > 9000 and sorted(quick.reached()) == sorted(tiles)
    assert [quick.cost(at) for at in tiles] == pytest.approx([sure.cost(at) for at in tiles])
    assert here.tree(start, 3.0, SLAVE_PACE, [[(249, 200)]]).way((249, 200))[0] == start


@pytest.mark.parametrize("more", [[], [[(190, 200)]]])
def test_the_search_ends_a_little_after_the_last_goal_is_met(more):
    """All of them on quiet ground, or one of them under fire. Of two sides of a house the nearer one counts."""
    here, start = plain(land(), [(230, 200)]), (160, 200)
    goals = [[(165, 200), (160, 215)], [(170, 200)], *more]
    sure, tree = by_sorting(here, start), here.tree(start, 3.0, SLAVE_PACE, goals)
    under_fire = [at for at in sure.reached() if here.falls[ways.cell(at)]]
    assert not under_fire.count((170, 200)) and under_fire.count((190, 200))
    end = max(min(map(sure.cost, tiles)) for tiles in goals) + cover.ROUND_IT * SLAVE_PACE * 3.0
    found = [at for at in under_fire if tree.cost(at) is not None]
    assert found == [at for at in under_fire if sure.cost(at) <= end] != []


def test_a_goal_nobody_can_stand_at_does_not_keep_them_from_the_others():
    here = plain(land(), [(230, 230)])
    for start in ((160, 160), (225, 225)):  # nobody shoots there; and under fire
        tree = here.tree(start, 3.0, SLAVE_PACE, [[(170, 165)], []])
        assert tree.cost((170, 165)) is not None


def test_some_of_a_squad_part_from_the_others_where_it_costs_least():
    here = plain(land())
    road = [(160 + x, 200) for x in range(41)]
    tree = here.branches(road, 1.0, SLAVE_PACE, [[(190, 210)]], within=25)
    way = tree.way((190, 210))
    # ten tiles aside: they leave the road where the way is no longer than along it
    assert way[0] in road and ways.apart(way[0], (190, 210)) == 10 == len(way) - 1
    assert tree.cost((190, 210)) == pytest.approx(SLAVE_PACE * (road.index(way[0]) + 10))
    # and nobody looks farther than so many tiles from the end of the road
    assert here.branches(road, 1.0, SLAVE_PACE, [[(170, 200)]], within=25).cost((170, 200)) is None


def test_beside_a_house_that_is_built_in_nobody_can_stand():
    around = {(x, y) for x in range(199, 206) for y in range(199, 206)}
    lines = land({1: (HOVEL, (200, 200))}, rocks=around)
    assert cover.sides(house(1, HOVEL, (200, 200)), lines.map) == []


def test_a_way_is_looked_up_once_in_a_picture(monkeypatch):
    """69 who stood on tiles of their own asked for the same last stretches again and again, and for 162 seconds she told
    nobody anything (match 20270101T070533Z, tick 7,825)."""
    here, looks = scene(land()), []
    real = here.map.way
    monkeypatch.setattr(here.map, "way", lambda *asked: looks.append(asked) or real(*asked))
    for end in ((210, 200), (210, 201)):
        ways_there = [here.way(cover.ASSASSIN, (200, 200), end) for _ in range(3)]
        assert ways_there[0] is ways_there[1] is ways_there[2] is not None
        assert tuple(ways_there[0].tiles[-1]) == end
    assert (
        here.way(SPEARMAN, (200, 200), (210, 200)) is not None
    )  # who walks differently has his own
    assert len(looks) == 3
