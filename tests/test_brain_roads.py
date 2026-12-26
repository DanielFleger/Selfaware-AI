"""The map of ways her places share (ai/brain/roads.py): when it is read from the game, and the roads of her slaves on
it. How the game walks is tested in tests/test_brain_ways.py. A small piece of land drawn by hand stands for the map."""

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
raid = roads.raid
LEFT, TOP, SIDE = 170, 170, 60  # the land lies in the middle of the map
GRASS, ROCK = (
    "%x:0:1:8000:8:0",
    "0:0:0:80:8:0",
)  # the words of the bridge: the steps that are open; nobody stands there
HIS_KEEP, HERS = (215, 215), 2
MARKET, HOVEL = 26, 1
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


def house(number, corner, kind=HOVEL):
    return raid.House(number, 4, kind, corner)


def test_before_the_map_is_read_a_road_is_the_straight_line_to_the_nearest_side():
    tiles, when = roads.Roads().to((100, 100), {7: house(7, (110, 100))})[7]
    assert (tiles[0], tiles[-1], len(tiles)) == ((100, 100), (109, 100), 10)
    assert when == [roads.PACE * step for step in range(10)]


def test_who_stands_at_the_house_already_has_no_way_to_go():
    assert roads.straight((109, 100), house(7, (110, 100))) == ([(109, 100)], [0])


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
    assert found.to((200, 200), {7: house(7, (210, 200))})[7][0][-1] == (209, 200)  # straight on
    game.silent = False
    found.look(100 + roads.MONTH, EMPTY, [], game)
    assert len(game.asked) == 2 and found.map is not None


def test_after_a_load_the_map_is_read_anew():
    game, found = Game(), roads.Roads()
    found.look(5000, EMPTY, [], game)
    found.look(4000, EMPTY, [], game)
    assert game.asked == [((0, 0), (399, 399))] * 2


def test_a_road_leads_around_a_rock_and_says_when_a_slave_is_where():
    wall = {(205, y) for y in range(190, 211)}
    free = read().to((200, 200), {7: house(7, (210, 198))})[7]
    around = read(wall).to((200, 200), {7: house(7, (210, 198))})[7]
    assert free[0][-1] in raid.ring(house(7, (210, 198))) and len(free[0]) == 10
    assert not wall & set(around[0]) and around[1][-1] > 2 * free[1][-1]
    for tiles, when in (free, around):
        assert len(tiles) == len(when) and when[0] == 0 and when == sorted(when)


def test_a_house_no_way_leads_to_is_left_out():
    ring = {(x, y) for x in range(208, 218) for y in range(198, 208)}
    ring -= {(x, y) for x in range(209, 217) for y in range(199, 207)}
    shut, free = house(7, (211, 201)), house(8, (190, 200))
    assert sorted(read(ring).to((200, 200), {7: shut, 8: free})) == [8]


def test_when_the_nearest_side_of_a_house_is_shut_in_another_one_is_gone_to():
    # a rock before each tile of the near side: those tiles are open ground nobody comes to
    corner = (211, 200)
    near = {(210, y) for y in range(199, 205)}
    rocks = {(209, y) for y in range(198, 206)} | {(210, 198), (210, 205)}
    rocks |= {(211, 199), (211, 204), (211, 198), (211, 205)}
    standing = buildings((7, 4, HOVEL, *corner))
    tiles, _when = read(rocks, standing).to((200, 202), {7: house(7, corner)})[7]
    assert tiles[-1] in set(raid.ring(house(7, corner))) - near
    assert tiles[-1][0] < corner[0] + 4  # the quickest of them, not one behind the house


def test_the_nearest_tile_beside_a_house_somebody_can_stand_on_is_gone_to():
    corner = (211, 200)
    beside = sorted(raid.ring(house(7, corner)), key=lambda t: (raid.math.dist(t, (200, 201)), t))
    tiles, _when = read(set(beside[:2])).to((200, 201), {7: house(7, corner)})[7]
    assert tiles[-1] == beside[2]


def test_houses_of_the_list_stand_in_the_way_until_they_are_gone():
    corner, goal = (203, 197), {7: house(7, (212, 200))}
    standing = buildings((3, 4, MARKET, *corner))
    found = read(table=standing)
    tiles = {(x, y) for x in range(203, 208) for y in range(197, 202)}
    before = found.to((200, 199), goal)[7]
    assert not tiles & set(before[0])
    found.look(200, EMPTY, [], Game())
    after = found.to((200, 199), goal)[7]
    assert tiles & set(after[0]) and after[1][-1] < before[1][-1]


def test_the_list_of_buildings_is_laid_on_the_map_once_a_view(monkeypatch):
    found, laid = read(), []
    monkeypatch.setattr(found.map, "build", laid.append)
    for _twice in range(2):
        found.to((200, 200), {7: house(7, (210, 200))})
    assert laid == [EMPTY]
    later = buildings((3, 4, MARKET, 190, 190))
    found.look(140, later, [], Game())
    found.to((200, 200), {7: house(7, (210, 200))})
    assert laid == [EMPTY, later]


def test_the_ground_that_was_read_again_gets_the_houses_of_the_list_again(monkeypatch):
    # two of her places at the same tick: for each of them the ground of another keep is due
    found, laid = read(), []
    monkeypatch.setattr(found.map, "build", laid.append)
    later, asked = 100 + roads.MONTH, {7: house(7, (210, 200))}
    for keep in (HIS_KEEP, (150, 200)):
        found.look(later, EMPTY, [keep], Game())
        found.to((200, 200), asked)
    assert len(laid) == 2


def test_without_a_house_there_is_no_road():
    assert read().to((200, 200), {}) == {} and roads.Roads().to((200, 200), {}) == {}


def test_where_somebody_can_stand():
    # before the map is there everywhere; then on open ground, and nowhere off the map or under a house
    assert roads.Roads().stands((5, 5))
    rock = (200, 200)
    found = read(rocks={rock})
    assert found.stands((199, 200)) and not found.stands(rock)
    assert not found.stands((-1, 200)) and not found.stands((200, 400))
    built = read(table=buildings([1, 4, MARKET, 210, 210]))
    assert not built.stands((212, 212)) and built.stands((209, 212))
