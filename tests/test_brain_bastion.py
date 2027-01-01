"""SamurAI's towers (ai/brain/bastion.py): where one goes inside her ring, in which order it is built, and when one gets up. The
meadow of tests/test_brain_ring.py stands for the ground of the game."""

import importlib.util
from pathlib import Path

import pytest
import test_brain_ring as land

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "bastion.py"
spec = importlib.util.spec_from_file_location("samurai_bastion", PATH)
bastion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bastion)
ring, cell, tile_of, spot = bastion.ring, bastion.cell, bastion.tile_of, land.spot

ME, FOE = 2, 1
DOOR = spot(30, 30)
REACH = 10  # tiles: short, so that one tower does not reach all over the meadow
TOP = 180 + 8  # so high lies the top of her tower on this grass
SIDES = {0: "north", 2: "east", 4: "south", 6: "west"}


def meadow(**areas):
    return land.board(land.meadow(**areas))[0]


def raised(m, one, parts=("tower", "wall", "steps"), owner=ME, number=40):
    """The same map, with these parts of the tower standing."""
    if "wall" in parts:
        land.lay(m, {one.wall: (0x100, 98)})
    if "steps" in parts:
        land.lay(m, {tile: (0x900, 98 - 16 * n) for n, tile in enumerate(one.steps, 1)})
    if "tower" in parts:
        land.lay(m, {tile_of(c): (0x8000, TOP) for c in one.tower()})
        land.houses(
            m, (number, owner, bastion.KIND, (one.corner[0] - land.LEFT, one.corner[1] - land.TOP))
        )
    return m


def towers(reach=REACH):
    return bastion.Bastions(ME, reach)


def site(m, hers, spots, kept=(), inside=None):
    everywhere = {cell(spot(x, y)) for x in range(61) for y in range(61)}
    return hers.site(m, everywhere if inside is None else inside, kept, spots, [cell(DOOR)])


@pytest.mark.parametrize("side", SIDES, ids=SIDES.values())
def test_the_stairs_lead_away_from_the_wall_and_the_wall_touches_the_middle_of_a_side(side):
    one = bastion.Bastion(spot(20, 20), side)
    row = [one.wall, *one.steps, one.foot]
    assert all(bastion.ways.apart(a, b) == 1 for a, b in zip(row, row[1:], strict=False))
    beside = {tile_of(c) for c in one.tower()} & {
        tile_of(c) for c in ring.around([cell(one.wall)], 1)
    }
    corners = {(one.corner[0] + x, one.corner[1] + y) for x in (0, 4) for y in (0, 4)}
    assert len(beside) == 3 and not beside & corners
    assert len(one.cells()) == 25 + 1 + bastion.FLIGHT + 1
    assert len(one.posts()) == bastion.CREW == 9 and one.posts()[0] == one.middle


@pytest.mark.parametrize("side", SIDES, ids=SIDES.values())
def test_one_gets_up_to_it_only_when_all_of_it_stands(side):
    one = bastion.Bastion(spot(20, 20), side)
    assert one.open(raised(meadow(), one))
    for missing in ("wall", "steps", "tower"):
        m = raised(meadow(), one, {"tower", "wall", "steps"} - {missing})
        assert not (one.open(m) and not one.parts(m))


def test_the_moat_to_cover_is_that_around_her_ring_and_not_the_one_of_her_granary():
    around = {"m": (20, 20, 40, 40), ".": (21, 21, 39, 39)}
    m = meadow(**around, m_=(24, 24, 28, 28), **{"._": (25, 25, 27, 27)})
    inside = {cell(spot(x, y)) for x in range(21, 40) for y in range(21, 40)}
    inside -= {c for c in inside if m.logic[c] & bastion.ways.MOAT}
    hers = bastion.front(m, inside, ())
    assert {tile_of(c) for c in hers} == {
        spot(x, y) for x in range(20, 41) for y in range(20, 41) if x in (20, 40) or y in (20, 40)
    }
    planned = {cell(spot(50, 50))}
    assert bastion.front(m, inside, planned) == hers | planned, "and what she has yet to dig"


def test_the_tower_and_the_wall_come_first_and_the_stairs_when_that_wall_stands():
    one, m = bastion.Bastion(spot(20, 20), 2), meadow()
    first = one.parts(m)
    assert [(p.kind, p.mapper, p.start) for p in first] == [
        ("tower", 112, one.corner),
        ("wall", 25, one.wall),
    ]
    later = one.parts(raised(m, one, ["wall"]))
    assert [(p.kind, p.mapper) for p in later] == [("tower", 112), ("wall", 27)]
    stairs = later[1]
    assert (stairs.start, stairs.end, stairs.tiles) == (one.steps[0], one.steps[-1], 5)
    assert one.parts(raised(m, one)) == []
    assert one.stone() == sum(p.stone for p in first) + stairs.stone


def test_it_goes_where_it_covers_the_most_that_no_tower_reaches_yet():
    m, hers = meadow(), towers()
    west = [spot(10, y) for y in range(20, 40)]
    east = [spot(50, y) for y in range(26, 34)]
    first = site(m, hers, west + east)
    assert first.corner[0] < DOOR[0]
    hers.all.append(first)
    assert set(hers.bare(west + east)) >= set(east)
    while (one := site(m, hers, west + east)) is not None:
        hers.all.append(one)
    assert hers.bare(west + east) == []
    assert any(one.corner[0] > DOOR[0] for one in hers.all)


def test_the_places_of_all_of_them_are_kept_from_the_plan_on():
    m, hers = meadow(), towers()
    spots = [spot(10, y) for y in range(20, 40)] + [spot(50, y) for y in range(26, 34)]
    everywhere = {cell(spot(x, y)) for x in range(61) for y in range(61)}
    hers.plan(m, everywhere, (), spots, [cell(DOOR)])
    assert len(hers.next) >= 2 and hers.bare(spots) == [] and hers.all == []
    grounds = [one.cells() for one in hers.next]
    assert sum(map(len, grounds)) == len(set().union(*grounds)), "no two on the same ground"
    assert all(hers.takes(one.corner, 1) for one in hers.next)


def test_no_place_is_looked_for_when_everything_is_covered():
    hers = towers()
    hers.all.append(bastion.Bastion(spot(20, 20), 0))
    assert site(meadow(), hers, [spot(22, 15)]) is None


def test_it_stands_on_no_ground_that_is_for_something_else_and_inside_her_ring_only():
    m, spots = meadow(), [spot(30, 20)]
    free = site(m, towers(), spots)
    kept = {tile_of(c) for c in free.cells()}
    other = site(m, towers(), spots, kept)
    assert other is not None and not other.cells() & free.cells()
    inside = ring.square(spot(20, 20), 16)
    assert site(m, towers(), spots, inside=inside).cells() <= inside
    assert site(m, towers(), spots, inside=ring.square(spot(28, 20), 6)) is None


@pytest.mark.parametrize(
    "bits", [ring.NO_MOAT, bastion.ways.STAIRS, ring.PLANNED], ids=["no moat", "stairs", "planned"]
)
def test_it_stands_on_no_ground_the_game_keeps_for_something_else(bits):
    m, spots = meadow(), [spot(30, 20)]
    corner = site(m, towers(), spots).corner
    bit = bits & -bits  # one of them is enough
    m.logic[cell(corner)] |= bit
    assert cell(corner) not in site(m, towers(), spots).cells()


def test_it_stands_on_level_ground_and_on_no_ground_she_can_not_reach():
    m = meadow(h=(0, 0, 60, 27))  # the hill begins three tiles north of her door
    one = site(m, towers(), [spot(30, 27)])
    assert len({m.height[c] for c in one.cells()}) == 1
    island = meadow(**{"~": (10, 10, 24, 24)}, **{".": (12, 12, 22, 22)})
    corner = site(island, towers(), [spot(17, 17)])
    assert corner is None or not corner.cells() & ring.square(spot(12, 12), 11)


def test_it_closes_no_lane():
    """Two rocks with a lane five tiles wide between them: a tower fits in, and nobody gets through any more."""
    m = meadow(**{"#": (20, 10, 27, 24), "#_": (33, 10, 39, 24)})
    lane = {cell(spot(x, y)) for x in range(28, 33) for y in range(10, 25)}
    assert site(m, towers(), [spot(30, 17)], inside=lane) is None
    assert site(meadow(), towers(), [spot(30, 17)], inside=lane) is not None


def test_a_place_the_game_refuses_again_and_again_is_given_up():
    m, hers, spots = meadow(), towers(), [spot(30, 20)]
    one = site(m, hers, spots)
    hers.all.append(one)
    for _look in range(bastion.REFUSED):
        parts = hers.parts(m, one)
        assert parts
        hers.sent(parts)
    assert hers.parts(m, one) == [] and hers.all == [] and hers.bad == {one.corner: [25, 112]}
    assert site(m, hers, spots).corner != one.corner


def test_what_comes_up_in_between_counts_anew():
    m, hers = meadow(), towers()
    one = bastion.Bastion(spot(20, 20), 2)
    hers.all.append(one)
    for _look in range(bastion.REFUSED - 1):
        hers.sent(hers.parts(m, one))
    raised(m, one)
    assert hers.parts(m, one) == [] and hers.done == {one.corner} and hers.ordered == {}
    land.lay(m, {one.wall: (0x8000, 8)})
    assert [p.start for p in hers.parts(m, one)] == [one.wall] and hers.done == set()
    assert hers.all == [one]


def test_her_archers_have_a_place_only_where_one_gets_up():
    hers, one = towers(), bastion.Bastion(spot(20, 20), 2)
    hers.all.append(one)
    assert hers.posts(raised(meadow(), one, ["tower", "wall"])) == []
    assert hers.posts(raised(meadow(), one)) == one.posts()


def test_every_tower_gets_its_first_archer_before_one_gets_its_second():
    hers, both = towers(), [bastion.Bastion(spot(20, 20), 2), bastion.Bastion(spot(40, 20), 2)]
    hers.all += both
    m = raised(meadow(), both[0])
    for one in both[1:]:
        raised(m, one, ("wall", "steps"))
        land.lay(m, {tile_of(c): (0x8000, TOP) for c in one.tower()})
    land.houses(
        m,
        *(
            (40 + n, ME, bastion.KIND, (one.corner[0] - land.LEFT, one.corner[1] - land.TOP))
            for n, one in enumerate(both)
        ),
    )
    first, second = (one.posts() for one in both)
    assert hers.posts(m) == [tile for pair in zip(first, second, strict=True) for tile in pair]


@pytest.mark.parametrize("side", SIDES, ids=SIDES.values())
def test_after_a_restart_she_finds_her_towers_on_the_map(side):
    one = bastion.Bastion(spot(20, 20), side)
    hers = towers()
    hers.look(raised(meadow(), one))
    assert hers.all == [one]
    hers.look(raised(meadow(), one))
    assert hers.all == [one]
    his = towers()
    his.look(raised(meadow(), one, owner=FOE))
    assert his.all == []


def test_no_house_goes_where_her_tower_or_the_foot_of_its_stairs_is():
    hers, one = towers(), bastion.Bastion(spot(20, 20), 2)
    assert not hers.takes(one.foot, 1)
    hers.all.append(one)
    assert hers.takes(one.foot, 1) and hers.takes(spot(17, 17), 4)
    assert not hers.takes(spot(16, 16), 4)
