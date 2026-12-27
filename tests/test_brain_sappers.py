"""SamurAI's sappers (ai/brain/sappers.py): what it takes to open a castle that only a moat shuts, and how her slaves go about it.
On a meadow with a moat across it, made by hand, without the game."""

import pytest
from open_ground import Ground, load

sappers = load("sappers")
raid, breach, ways, apart = sappers.raid, sappers.breach, sappers.ways, sappers.march.apart

LOW, HIGH = (150, 182), (279, 217)
ME, ALLY, HIS = 2, 3, 4
HOME, KEEP, LORD_AT = (160, 200), (250, 200), (252, 202)
ARCHER = 22
LATE = 20000
CREW = list(range(301, 313))


def across(*columns):
    """These columns of the meadow, from its one end to the other."""
    return {(x, y) for x in columns for y in range(LOW[1], HIGH[1] + 1)}


SHUT = Ground(LOW, HIGH, moats=across(230, 231))  # between her keep and his castle
TWICE = Ground(LOW, HIGH, moats=across(222, 230))
OPEN = Ground(LOW, HIGH, moats=across(230, 231) - {(230, 200), (231, 200)})
WALLED = Ground(LOW, HIGH, walls=across(229), moats=across(230, 231))
BEHIND = [(240, y) for y in range(LOW[1], HIGH[1], 4)]  # archers behind the water, all along it


def picture(ground=SHUT, archers=(), at=None, tick=LATE, **more):
    """`archers`: the tiles of his; `at`: {slave: tile} of hers."""
    at, his = at or {}, {500 + n: tile for n, tile in enumerate(archers)}
    s = {
        "me": ME,
        "tick": tick,
        "home": HOME,
        "keeps": {ME: HOME, HIS: KEEP},
        "enemies": [HIS],
        "positions": at,
        "hostile": his,
        "hostile_kinds": dict.fromkeys(his, ARCHER),
        "lord_tiles": {HIS: LORD_AT},
        "houses": {},
        "army": {"raiders": sorted(at)},
    }
    s = dict(s, **more)
    s.setdefault("scene", ground.looks(s))
    return s


def opening(ground=SHUT, start=HOME, **more):
    s = picture(ground, **more)
    return sappers.opening(s, s["scene"](), HIS, start)


# --- what it takes ---


def test_twice_the_fewest_who_open_a_lane_come_to_the_water():
    found, twice = opening(), sappers.TIMES * raid.SIZES[0]
    # from her keep to the bank, and there until the lane leads through both rows of the moat
    assert found.road[0] == HOME and found.road[-1] == found.lane.stages[0].bank
    assert {x for x, _ in found.lane.tiles} == {230, 231}
    walk = (len(found.road) - 1) * raid.SLAVE_PACE
    assert found.ticks == walk + found.lane.ticks
    # nobody shoots at them, but some always fall whom nobody saw coming
    comes = 1 - raid.ALONE * walk / 1000
    assert (found.slaves - 1) * comes < twice <= found.slaves * comes
    assert found.lost == pytest.approx(found.slaves * (1 - comes))


def test_where_his_archers_shoot_more_of_them_are_sent_and_whoever_falls_on_the_way_comes_on_top():
    s = picture(archers=BEHIND)
    found, danger = opening(archers=BEHIND), sappers.fear(s, s["scene"](), HIS, HOME)
    his = sappers.castle(s, s["scene"](), HIS, HOME, danger.falls)
    least = next(men for men in raid.SIZES if his.lane(men))
    assert least > raid.SIZES[0] and found.lane == his.lane(2 * least) and found.lane.lost > 0
    hit = danger.plain.lost(found.road, raid.SLAVE_PACE)[-1]
    assert hit > 1 and found.slaves >= 2 * least + hit
    assert found.slaves - (found.lost - found.lane.lost) == pytest.approx(2 * least, abs=1)


@pytest.mark.parametrize(("guards", "around"), [(1, False), (8, True)])
def test_they_go_around_his_men_when_that_pays_but_not_across_the_map_for_one_of_them(
    guards, around
):
    """Three walls, each with a hole on the straight way and one far off, at the one end or at the other."""
    far = [(216, 217), (182, 183), (216, 217)]
    walls = {
        (x, y)
        for x, holes in zip((165, 170, 175), far, strict=True)
        for y in range(LOW[1], HIGH[1] + 1)
        if y not in (200, *holes)
    }
    ground, bank = Ground(LOW, HIGH, walls=walls, moats=across(230, 231)), (229, 200)
    stand = [((172, 200 + n), 0) for n in range(-(guards // 2), guards - guards // 2)]
    quiet, s = picture(ground), picture(ground, foes=stand)
    straight = sappers.road(sappers.fear(quiet, quiet["scene"](), HIS, HOME), HOME, bank)
    danger = sappers.fear(s, s["scene"](), HIS, HOME)
    tiles = sappers.road(danger, HOME, bank)
    fall, there = (danger.plain.lost(way, raid.SLAVE_PACE)[-1] for way in (tiles, straight))
    assert (len(tiles) > len(straight) and 0 < fall < there) == around
    assert len(tiles) == len(straight) or around


def test_what_he_recruits_until_they_are_there_counts():
    near, later = (opening(archers=BEHIND, tick=tick) for tick in (LATE, 2000))
    assert raid.garrison(True, 2000 + near.ticks) / raid.garrison(True, 2000) > 1.01
    assert later.lost > near.lost


def test_who_fights_hand_to_hand_beside_the_water_counts_too():
    guards = [((229, y), 0) for y in range(LOW[1], HIGH[1], 2)]
    assert opening(foes=guards).lost > 0


@pytest.mark.parametrize("ground", [WALLED, OPEN], ids=["a wall before it", "a way over it"])
def test_where_slaves_have_nothing_to_do_or_get_to_no_water_there_is_nothing_to_send(ground):
    assert opening(ground) is None


def test_where_all_of_them_would_fall_nobody_is_sent():
    thick = [(x, y) for x in (233, 235) for y in range(LOW[1], HIGH[1])]
    assert opening(archers=thick) is None


def test_the_moat_of_an_ally_is_nobodys_business():
    beside = {ME: HOME, HIS: KEEP, ALLY: (232, 200)}  # all of the water is nearer to his keep
    assert opening(keeps=beside, allies=[ALLY]) is None
    assert opening(keeps=beside, allies=[]) is not None


def test_behind_the_lane_her_assassins_have_a_way_and_the_map_stays_as_it_is():
    s, found = picture(), opening()
    scene = s["scene"]()
    before, goals = scene.map.logic[:], scene.strikes_at(LORD_AT)
    after = sappers.through(scene, found.lane)
    assert scene.march(HOME, goals, KEEP) is None and scene.map.logic == before
    assert set(found.lane.tiles) & set(after.march(HOME, goals, KEEP))


# --- how they go about it ---


def crew(ground=SHUT, archers=(), at=HOME, **more):
    """Twelve slaves who set off, and the picture they set off at."""
    s = picture(ground, archers, dict.fromkeys(CREW, at), **more)
    return sappers.Sappers(s, HIS, CREW, sappers.opening(s, s["scene"](), HIS, HOME)), s


def then(s, at, later=32, **more):
    """A later picture: all of them on this tile, or where a dictionary says."""
    at = at if isinstance(at, dict) else dict.fromkeys(CREW, at)
    more = {"army": {"raiders": sorted(at)}} | more
    return dict(s, positions=at, tick=s["tick"] + later, **more)


def told(orders):
    return {(verb, where, why): len(units) for units, verb, where, why in orders}


def test_they_go_from_station_to_station_and_wait_at_the_water():
    those, s = crew()
    assert those.gather == those.plan.road[-1] and not those.waits
    ((units, verb, tile, why),) = those.lead(s, ready=True)
    assert (units, verb, why) == (CREW, "move", "strike_sappers") and tile in those.route
    s = then(s, those.gather, 1000)
    for later in (32, 3000):
        assert told(those.lead(then(s, those.gather, later), ready=False)) == {
            ("move", those.gather, "strike_sappers"): 12
        }
        assert those.waits and those.begun is None and those.ground is None


def test_where_he_shoots_at_the_water_they_wait_before_his_archers_reach_them():
    those, s = crew(archers=BEHIND)
    falls = sappers.fear(s, s["scene"](), HIS, HOME).falls
    assert falls[ways.cell(those.plan.road[-1])] > 0 == falls[ways.cell(those.gather)]
    assert those.gather in those.plan.road


def begun(**more):
    """They stand at the water and are told to go in."""
    those, s = crew(**more)
    s = then(s, those.gather, 1000)
    those.lead(s, ready=False)
    s = then(s, those.gather)
    return those, s, those.lead(s, ready=True)


def test_when_her_assassins_are_there_they_go_in_and_fill():
    those, s, orders = begun()
    order = those.lane.stages[0].order
    assert told(orders) == {("fill", order, "strike_fills"): 12}
    assert those.begun == s["tick"] and not those.waits and those.done is None


def test_they_do_not_go_in_before_most_of_them_are_there_however_ready_the_others_are():
    those, s = crew()
    far = dict.fromkeys(CREW, HOME) | dict.fromkeys(CREW[:4], those.gather)
    s = then(s, far, 100)
    assert told(those.lead(s, ready=True)).keys() <= {
        ("move", tile, "strike_sappers") for tile in those.route
    }
    assert those.begun is None
    # those who are there have waited long enough for the others
    those.lead(then(s, far, sappers.WAIT), ready=True)
    assert those.begun is not None


def test_who_is_not_at_the_bank_yet_walks_there_first():
    those, s = crew(archers=BEHIND)
    s = then(s, those.gather, 1000)
    those.lead(s, ready=False)
    waited, s = those.gather, then(s, those.gather)
    orders = those.lead(s, ready=True)
    assert {verb for _, verb, _, _ in orders} == {"move"} and those.begun is not None
    assert those.route[-1] == those.lane.stages[0].bank
    for tile in those.route:  # five of them get there
        s = then(s, dict.fromkeys(CREW, waited) | dict.fromkeys(CREW[:5], tile))
        found = told(those.lead(s, ready=True))
    assert found[("fill", those.lane.stages[0].order, "strike_fills")] == 5
    assert found[("move", those.route[0], "strike_sappers")] == 7


def test_the_lane_is_looked_for_once_more_with_those_who_are_left():
    those, s = crew()
    s = then(s, dict.fromkeys(CREW[:3], those.gather), 1000)
    those.lead(s, ready=False)
    those.lead(then(s, dict.fromkeys(CREW[:3], those.gather)), ready=True)
    # three fill fewer tiles until a way leads through than twelve who stand side by side
    assert those.units == CREW[:3] and len(those.lane.tiles) < len(those.plan.lane.tiles)


def filled(s, those, tiles):
    """The picture with these tiles of the moat filled in."""
    lane = breach.Lane([], 0, 0, tiles)
    scene = sappers.through(s["scene"](), lane)
    return dict(s, scene=lambda: scene)


def test_as_soon_as_a_way_leads_in_they_are_done():
    those, s, _ = begun()
    tiles = sorted(those.lane.tiles)
    outer = [tile for tile in tiles if tile[0] == 230]
    s = then(filled(s, those, outer), those.gather)
    assert told(those.lead(s, True)) == {("fill", those.lane.stages[0].order, "strike_fills"): 12}
    assert those.done is None and those.ground is not None
    s = then(filled(s, those, tiles), those.gather)
    assert those.lead(s, True) == [] and those.done == "open" and those.ground is None


def test_a_tile_nobody_gets_to_opens_nothing():
    those, s, _ = begun()
    inner = [tile for tile in those.lane.tiles if tile[0] == 231]
    those.lead(then(filled(s, those, inner), those.gather), True)
    assert those.done is None


def test_the_second_moat_gets_its_order_when_the_first_is_crossed():
    those, s, orders = begun(ground=TWICE)
    first, second = those.lane.stages
    assert (first.order[0], second.order[0]) == (222, 230)
    assert told(orders) == {("fill", first.order, "strike_fills"): 12}
    assert told(those.lead(then(s, those.gather), True)) == told(orders)
    near = [tile for tile in those.lane.tiles if tile[0] == 222]
    s = then(filled(s, those, near), those.gather)
    assert told(those.lead(s, True)) == {("fill", second.order, "strike_fills"): 12}


def test_the_ground_around_the_lane_is_read_anew_while_they_fill():
    those, _, _ = begun()
    (left, right), (top, bottom) = those.ground
    tiles = [*those.lane.tiles, those.lane.stages[0].bank]
    assert (left, right) == (min(x for x, _ in tiles) - 8, max(x for x, _ in tiles) + 8)
    assert (top, bottom) == (min(y for _, y in tiles) - 8, max(y for _, y in tiles) + 8)


def test_when_nobody_of_them_is_left_the_castle_stays_shut():
    those, s = crew()
    assert those.lead(then(s, {}), ready=False) == [] and those.done == "shut"


def test_they_give_up_when_it_takes_much_longer_than_reckoned():
    those, s, _ = begun()
    danger, bank = sappers.fear(s, s["scene"](), HIS, those.gather), those.lane.stages[0].bank
    walk = (len(sappers.road(danger, those.gather, bank)) - 1) * raid.SLAVE_PACE
    longest = 2 * (walk + those.lane.ticks) + sappers.WAIT
    assert those.lead(then(s, those.gather, longest), True) and those.done is None
    assert those.lead(then(s, those.gather, longest + 1), True) == [] and those.done == "shut"


@pytest.mark.parametrize(("ground", "done"), [(OPEN, "open"), (WALLED, "shut")])
def test_what_he_has_built_or_lost_since_they_set_off_counts_when_they_go_in(ground, done):
    those, s = crew()
    s = then(s, those.gather, 1000)
    those.lead(s, ready=False)
    now = dict(s, scene=ground.looks(s), tick=s["tick"] + 32)
    assert those.lead(now, ready=True) == [] and those.done == done and those.begun is None


def test_a_slave_far_behind_after_a_long_gap_is_told_a_station_farther_on():
    """Her starter may look seldom: a tile he will have passed until the next look is no station any more (as for raid.Raids)."""
    those, s = crew()
    those.lead(s, ready=False)
    assert those.ahead == raid.AHEAD
    those.lead(then(s, HOME, 9000), ready=False)
    assert those.ahead == raid.AHEAD_AT_MOST
