"""The map of ways her places share (ai/brain/roads.py): when it is read from the game, that houses come and go on it, and
that there is something to fear on it. How the game walks is tested in tests/test_brain_ways.py, and what there is to fear
in tests/test_brain_cover.py. A small piece of land drawn by hand stands for the map."""

import importlib.util
from pathlib import Path

import pytest

BRAIN = Path(__file__).resolve().parent.parent / "ai" / "brain"


def load(name):
    spec = importlib.util.spec_from_file_location("samurai_" + name, BRAIN / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


roads = load("roads")
LEFT, TOP, SIDE = 170, 170, 60  # the land lies in the middle of the map
GRASS, ROCK = (
    "%x:0:1:8000:8:0",
    "0:0:0:80:8:0",
)  # the words of the bridge: the steps that are open; nobody stands there
HIS_KEEP, HERS = (215, 215), 2
MARKET, SLAVE = 26, 71
EMPTY = {"columns": ["number", "owner", "type", "x", "y"], "rows": []}


def land(rocks=()):
    """The map of ways as the bridge writes it: a meadow with rocks on these tiles, no step leads onto one."""
    edge = LEFT + SIDE - 1, TOP + SIDE - 1

    def word(x, y):
        if (x, y) in rocks:
            return ROCK
        steps = [(x + dx, y + dy) not in rocks for dx, dy in roads.ways.STEPS]
        return GRASS % sum(is_open << d for d, is_open in enumerate(steps))

    lines = ["tick 1 x0=%d y0=%d x1=%d y1=%d" % (LEFT, TOP, *edge)]
    for y in range(TOP, TOP + SIDE):
        lines.append(" ".join(word(x, y) for x in range(LEFT, LEFT + SIDE)))
    return "\n".join(lines) + "\n"


def buildings(*rows):
    return dict(EMPTY, rows=[list(row) for row in rows])


def test_what_burns_comes_with_every_look():
    game, r = Game(), roads.Roads()
    r.look(0, EMPTY, [], game, "x y\n200 200\n")
    assert r.scene({}, {}, [], [HIS_KEEP]).burns((200, 200)) == roads.cover.FLAME
    r.look(50, EMPTY, [], game, "x y\n201 200\n")
    now = r.scene({}, {}, [], [HIS_KEEP])
    assert now.burns((201, 200)) == roads.cover.FLAME and now.burns((200, 200)) == 0
    # who has no such list goes by the houses that burn
    r.look(100, EMPTY, [], game)
    assert r.scene({}, {}, [], [HIS_KEEP]).burns((201, 200)) == 0


class Game:
    """Answers the question for the map, and keeps who asked for what. `silent`: it gives no answer."""

    def __init__(self, text=None):
        self.text, self.asked, self.silent = text or land(), [], False

    def __call__(self, low, high):
        self.asked.append((low, high))
        if self.silent:
            raise ValueError("no answer")
        return self.text


def read(rocks=(), table=EMPTY, tick=100):
    found = roads.Roads()
    found.look(tick, table, [], Game(land(rocks)))
    return found


def looks(found):
    """Her places look at the map: the ways as they are now."""
    return found.scene({}, {}, [], [HIS_KEEP]).map


def test_the_whole_map_is_read_once_and_then_the_ground_around_each_enemy_keep_once_a_month():
    game, found, other = Game(), roads.Roads(), (150, 200)
    month = roads.MONTH
    keeps = [HIS_KEEP, other]
    for tick in (100, 101, 99 + month):
        found.look(tick, EMPTY, keeps, game)
    assert game.asked == [((0, 0), (399, 399))]
    # one keep at a view
    for tick in (100 + month, 101 + month, 102 + month):
        found.look(tick, EMPTY, keeps, game)

    def around(keep):
        low, high = (tuple(at + off for at in keep) for off in (-roads.AROUND, roads.AROUND))
        return low, high

    assert game.asked[1:] == [around(other), around(HIS_KEEP)]
    found.look(100 + 2 * month, EMPTY, keeps, game)
    assert game.asked[3:] == [around(other)]


def a_castle_goes(game, found, ticks, wall=(214, 215), other=(150, 200)):
    """She has read the map with this wall of his; he falls, and at the first of these ticks his castle is gone, wall and all."""
    game.text = land([wall])
    found.look(100, EMPTY, [HIS_KEEP, other], game)
    found.look(140, EMPTY, [other], game)  # his lord has fallen, what he built still stands
    assert len(game.asked) == 1 and stones(found) == {wall}
    game.text = land()
    for tick in ticks:
        found.look(tick, EMPTY, [other], game, gone=[HIS_KEEP])


def stones(found):
    """The tiles that are in the way on her map."""
    m = looks(found)
    tiles = [(x, y) for x in range(LEFT, LEFT + SIDE) for y in range(TOP, TOP + SIDE)]
    return {tile for tile in tiles if m.logic[roads.ways.cell(tile)] & roads.ways.ROCK}


def test_when_a_castle_is_gone_its_ground_is_read_once_more_for_no_list_tells_of_its_walls():
    game, found = Game(), roads.Roads()
    a_castle_goes(game, found, [180, 181, 180 + 5 * roads.MONTH])
    low, high = (tuple(at + off for at in HIS_KEEP) for off in (-roads.AROUND, roads.AROUND))
    assert game.asked[1] == (low, high) and stones(found) == set()
    assert game.asked.count((low, high)) == 1, "once is enough"


def test_when_the_game_gives_no_answer_then_she_asks_for_that_ground_again_a_month_later():
    game, found = Game(), roads.Roads()
    a_castle_goes(game, found, [])
    game.silent = True
    with pytest.raises(ValueError):
        found.look(180, EMPTY, [], game, gone=[HIS_KEEP])
    game.silent = False
    found.look(179 + roads.MONTH, EMPTY, [], game, gone=[HIS_KEEP])
    assert len(game.asked) == 2 and stones(found) == {(214, 215)}
    found.look(180 + roads.MONTH, EMPTY, [], game, gone=[HIS_KEEP])
    assert len(game.asked) == 3 and stones(found) == set()


def test_of_two_castles_that_go_at_once_one_is_read_at_a_look():
    game, found, both = Game(), roads.Roads(), [HIS_KEEP, (150, 200)]
    found.look(100, EMPTY, both, game)
    for tick, times in ((140, 2), (141, 3), (142, 3)):
        found.look(tick, EMPTY, [], game, gone=both)
        assert len(game.asked) == times
    corners = [tuple(at - roads.AROUND for at in keep) for keep in both]
    assert sorted(low for low, _ in game.asked[1:]) == sorted(corners)


def test_a_castle_that_was_gone_before_she_read_the_map_needs_no_second_look():
    game, found = Game(), roads.Roads()
    for tick in (100, 140, 100 + roads.MONTH):
        found.look(tick, EMPTY, [], game, gone=[HIS_KEEP])
    assert game.asked == [((0, 0), (399, 399))]


def test_the_ground_that_is_read_again_ends_at_the_edge_of_the_map():
    game, found = Game(), roads.Roads()
    found.look(100, EMPTY, [(20, 380)], game)
    found.look(100 + roads.MONTH, EMPTY, [(20, 380)], game)
    assert game.asked[1] == ((0, 330), (70, 399))


def test_a_map_the_game_does_not_give_is_asked_for_again_only_a_month_later():
    game, found = Game(), roads.Roads()
    game.silent = True
    with pytest.raises(ValueError):
        found.look(100, EMPTY, [], game)
    found.look(101, EMPTY, [], game)
    found.look(99 + roads.MONTH, EMPTY, [], game)
    assert len(game.asked) == 1 and found.map is None
    game.silent = False
    found.look(100 + roads.MONTH, EMPTY, [], game)
    assert len(game.asked) == 2 and found.map is not None


def test_after_a_load_the_map_is_read_anew():
    game, found = Game(), roads.Roads()
    found.look(5000, EMPTY, [], game)
    found.look(4000, EMPTY, [], game)
    assert game.asked == [((0, 0), (399, 399))] * 2


def test_houses_of_the_list_stand_in_the_way_until_they_are_gone():
    found = read(table=buildings((3, 4, MARKET, 203, 197)))
    tiles = {(x, y) for x in range(203, 208) for y in range(197, 202)}

    def way():
        return looks(found).way(SLAVE, (200, 199), (211, 200)).tiles

    before = way()
    assert not tiles & set(before)
    found.look(200, EMPTY, [], Game())
    after = way()
    assert tiles & set(after) and len(after) <= len(before)


def noted(found, monkeypatch):
    """The lists of buildings that are laid on this map from now on."""
    laid, build = [], found.map.build

    def keeps(table):
        laid.append(table)
        return build(table)

    monkeypatch.setattr(found.map, "build", keeps)
    return laid


def test_the_list_of_buildings_is_laid_on_the_map_once_a_view(monkeypatch):
    found = read()
    laid = noted(found, monkeypatch)
    for _twice in range(2):
        looks(found)
    assert laid == [EMPTY]
    later = buildings((3, 4, MARKET, 190, 190))
    found.look(140, later, [], Game())
    looks(found)
    assert laid == [EMPTY, later]


def test_the_ground_that_was_read_again_gets_the_houses_of_the_list_again(monkeypatch):
    # two of her places at the same tick: for each of them the ground of another keep is due
    found = read()
    laid = noted(found, monkeypatch)
    for keep in (HIS_KEEP, (150, 200)):
        found.look(100 + roads.MONTH, EMPTY, [keep], Game())
        looks(found)
    assert len(laid) == 2


# --- what her men have to fear ---

ARCHER, SPEARMAN, STORE = 22, 24, 11


def feared(found, tile, archer=(190, 202), place=HERS):
    """What a man loses in a tick on a tile: an archer, and a spearman near the tile who sees him."""
    hostile = {1: archer, 2: (tile[0] + 6, tile[1])}
    around = [tile]
    return found.scene(hostile, {1: ARCHER, 2: SPEARMAN}, [], around, place).harm(tile)


def test_before_the_map_is_there_nobody_knows_what_there_is_to_fear():
    assert roads.Roads().scene({}, {}, [], [HIS_KEEP]) is None


def test_a_house_covers_them_from_the_view_on_at_which_it_stands():
    store, behind = (1, 4, STORE, 200, 200), (205, 202)
    found = read()
    assert feared(found, behind) > 0
    for tick, table, free in ((140, buildings(store), False), (180, EMPTY, True)):
        found.look(tick, table, [], Game())
        assert (feared(found, behind) > 0) is free, tick


def test_rocks_that_were_read_again_are_in_the_line_from_then_on():
    keep, month = (200, 200), roads.MONTH
    rocks = {(196, y) for y in range(190, 215)}
    high = land(rocks).replace(ROCK, "0:0:0:80:200:0")
    found = read()
    assert feared(found, keep) > 0
    found.look(100 + month, EMPTY, [keep], Game(high))
    assert feared(found, keep) == 0


def test_only_the_lines_through_ground_that_has_changed_are_looked_at_anew(monkeypatch):
    found, told = read(), []
    looks(found)
    monkeypatch.setattr(found.lines, "laid", lambda places: told.append(sorted(places)))
    rocks = [(199, 200), (214, 220), (215, 220)]
    game = Game(land(rocks))
    found.look(100 + roads.MONTH, EMPTY, [HIS_KEEP], game)
    assert told == [sorted(roads.ways.cell(rock) for rock in rocks)]
    # the same ground once more: nothing to look at, and nothing on the map is laid anew
    laid = found.laid
    found.look(100 + 2 * roads.MONTH, EMPTY, [HIS_KEEP], game)
    assert told[1:] == [] and found.laid == laid and len(game.asked) == 2
    # another ground in between: then it is read into the map again
    found.again([(180, 190), (180, 190)], game)
    found.again([(at - roads.AROUND, at + roads.AROUND) for at in HIS_KEEP], game)
    assert told[1:] == [[], []]


def test_the_ground_between_two_corners_is_asked_for_and_never_beyond_the_edge_of_the_map():
    found = read()
    game = Game()
    found.again([(180, 190), (-3, 500)], game)
    assert game.asked == [((180, 0), (190, roads.LAST))]


def test_the_shared_map_carries_the_houses_of_the_last_list_and_is_none_before_its_first_reading():
    assert roads.Roads().lay() is None
    found = read(table=buildings((3, 4, MARKET, 203, 197)))
    assert found.lay() is found.map and set(found.map.stands) == {3}
    found.look(200, EMPTY, [], Game())
    assert not found.lay().stands


def test_all_of_her_places_share_one_map_of_lines():
    found = read()
    feared(found, (200, 200), place=2)
    lines = found.lines
    feared(found, (200, 200), place=3)
    assert found.lines is lines and set(lines.aims) == {2, 3}
