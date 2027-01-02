"""SamurAI's raids (ai/brain/raid.py): what a raid costs and brings, which houses a squad goes at and on which ways, and how
her slaves gather, go in together, part, and go on to the next house when one burns. On a meadow made by hand, with the lines
of sight and the ways of ai/brain/cover.py, without the game."""

import math

import pytest
from open_ground import Ground, cover, load

raid = load("raid")
SNAKE = 2  # source: ai/catalog/fight.json, "lords"
ways, apart = cover.ways, raid.apart

MEADOW = Ground((110, 130), (289, 249))
KEEP, GATHERS = (130, 190), (135, 195)  # her keep, and where her slaves wait beside it
SLAVES = [61, 62, 63, 64, 65, 66]
GRANARY, ARMOURY, MARKET, HOVEL, FLETCHER, APPLES, HUT = 19, 11, 26, 1, 12, 32, 3
HIS, OTHER = 4, 5  # two enemies
THERE = (230, 188)  # where a house of his stands, 100 tiles from her keep
ARCHER, SLINGER, SPEARMAN = 22, 72, 24
LATE = 20000  # his fighters do not get more any more
PACE = raid.SLAVE_PACE


def house(number, kind=GRANARY, corner=THERE, owner=HIS, burns=False):
    return raid.House(number, owner, kind, corner, burns)


CLUSTER = (house(1), house(2, MARKET, (230, 196)), house(3, HOVEL, (230, 180)))
KINDS = [GRANARY, ARMOURY, MARKET, HOVEL, FLETCHER] * 4
TOWN = [house(n, kind, (220 + 12 * (n % 4), 160 + 12 * (n // 4))) for n, kind in enumerate(KINDS)]


def around(number, kind=ARCHER, at=(232, 190), off=12):
    """So many of his fighters on each of the four sides of a place: from one side alone a house covers who is behind it."""
    x, y = at
    return [
        (tile, kind) for tile in ((x, y - off), (x, y + off), (x - off, y), (x + off, y))
    ] * number


GUARDS = around(1, at=(242, 190), off=20) + around(1, at=(240, 188), off=8)  # of the town


def picture(*theirs, at=None, tick=500, guards=(), **more):
    """What she sees: these houses of her enemies, his fighters [(tile, kind)], and her slaves: `at` {slave: tile}, all six at
    her keep by default."""
    at = dict.fromkeys(SLAVES, GATHERS) if at is None else at
    his = dict(enumerate(guards, 900))
    s = {
        "tick": tick,
        "positions": dict(at),
        "army": {"raiders": sorted(at)},
        "idle": [],
        "home": KEEP,
        "gathers": GATHERS,
        "claimed": {},
        "houses": {one.number: one for one in theirs},
        "foes": [(tile, cover.REACH.get(kind, 0)) for tile, kind in guards],
        "enemies": (HIS, OTHER),
        "keeps": dict.fromkeys((HIS, OTHER), (240, 190)),
        "rulers": dict.fromkeys((HIS, OTHER), SNAKE),
        "lord_tiles": {},
        "hostile": {nr: tile for nr, (tile, _kind) in his.items()},
        "hostile_kinds": {nr: kind for nr, (_tile, kind) in his.items()},
    }
    return dict(s, **{"scene": MEADOW.looks(s), **more})


def everybody(what, units=SLAVES):
    return dict.fromkeys(units, what)


def offered(raids, s):
    """What a new wave would bring, after as many looks as she takes for it."""
    offer = raids.offer(s)
    while raids.survey is not None:
        offer = raids.offer(s)
    return offer


def decided(raids, s):
    """What she decides at a picture when she has reckoned already how big a wave has to be."""
    offered(raids, s)
    return raids.decide(s)


def out_there(units=SLAVES):
    """Raids with these slaves in the field already."""
    raids = raid.Raids()
    raids.out, raids.seen = set(units), 0
    return raids


def planned(*theirs, number=6, start=GATHERS, sent=None, against=None, **more):
    """The best plan for so many slaves from this tile."""
    s = picture(*theirs, at={1: start}, **more)
    return dict(raid.Raids()._plans(s, (number,), start, sent or {}, against)[0])[number]


def fear(guards=(), **more):
    """What slaves have to fear on the empty meadow from these fighters."""
    s = picture(guards=guards)
    return raid.Fear(s["scene"](), s["foes"], **more)


# --- the houses ---


def test_the_houses_of_her_enemies_that_are_worth_a_raid_and_whether_they_burn():
    columns = ["number", "owner", "type", "x", "y", "fire"]
    rows = [
        [1, HIS, GRANARY, 230, 188, 0],
        [2, HIS, HUT, 240, 188, 1],
        [3, 2, GRANARY, 130, 180, 0],  # her own
        [4, HIS, 41, 220, 188, 0],  # his keep does not burn
        [5, HIS, raid.CAMP, 220, 196, 0],
    ]
    found = raid.houses({"columns": columns, "rows": rows}, [HIS])
    assert sorted(found) == [1, 2, 5]
    granary = found[1]
    assert (granary.owner, granary.kind, granary.corner, granary.burns) == (HIS, 19, THERE, False)
    assert found[2].burns and granary.worth == raid.WORTH[GRANARY]
    # a list of the bridge without the column for the fire: nothing is said to burn
    older = {"columns": columns[:5], "rows": [row[:5] for row in rows]}
    assert not any(one.burns for one in raid.houses(older, [HIS]).values())


def test_a_house_carries_the_health_the_list_names():
    table = {
        "columns": ["number", "owner", "type", "x", "y", "health"],
        "rows": [[7, 4, 19, 10, 20, 140]],
    }
    assert raid.houses(table, (4,))[7].health == 140
    without = {"columns": table["columns"][:5], "rows": [table["rows"][0][:5]]}
    assert raid.houses(without, (4,))[7].health == 0


@pytest.mark.parametrize(("health", "stands"), [(100, True), (1, True), (0, False), (-30, False)])
def test_a_house_whose_last_blow_has_fallen_is_no_house_any_more(health, stands):
    columns = ["number", "owner", "type", "x", "y", "fire", "health"]
    rows = [[1, HIS, GRANARY, 230, 188, 0, health]]
    assert bool(raid.houses({"columns": columns, "rows": rows}, [HIS])) is stands


@pytest.mark.parametrize(
    ("off", "free"),
    [((4, 0), 0), ((5, 0), 1), ((0, -4), 0), ((2, 2), 0), ((10, 3), 6), ((-9, 12), 8)],
)
def test_the_free_tiles_between_two_houses(off, free):
    one, other = house(1), house(2, corner=(THERE[0] + off[0], THERE[1] + off[1]))
    assert raid.gap(one, other) == raid.gap(other, one) == free


# --- how fire jumps ---


@pytest.mark.parametrize(
    ("kind", "by_free"),
    [
        (HOVEL, [0.59] * 2 + [0.42] * 3 + [0.17] * 2 + [0] * 4),  # ashes after 500 ticks
        (GRANARY, [0.74] * 2 + [0.66] * 3 + [0.52] * 2 + [0.31] * 3 + [0]),
    ],
)
def test_the_longer_a_house_burns_the_farther_its_fire_jumps(kind, by_free):
    def beside(free, **more):
        return house(2, corner=(THERE[0] + 4 + free, THERE[1]), **more)

    assert [raid.jumps(house(1, kind), beside(free)) for free in range(11)] == by_free
    assert raid.jumps(house(1, kind), beside(1, owner=OTHER)) == 0


@pytest.mark.parametrize(
    ("kind", "by_free"),
    [
        (HOVEL, [0.85] * 2 + [0.25] * 3 + [0.19] * 2 + [0] * 4),
        (FLETCHER, [0.83] * 2 + [0.63] * 3 + [0.59] * 2 + [0.26] * 3 + [0]),
    ],
)
def test_the_fire_of_a_house_takes_the_campground_beside_it_and_a_short_fire_brings_less(
    kind, by_free
):
    share = raid.QUICK_SHARE if kind == HOVEL else 1
    camps = [house(9, raid.CAMP, (THERE[0] + 4 + free, THERE[1])) for free in range(11)]
    found = [raid.jumps(house(1, kind), camp) for camp in camps]
    assert found == pytest.approx([share * chance for chance in by_free])
    # it goes out by itself before it takes a house
    assert raid.jumps(camps[0], house(1, kind)) == 0


# --- the danger ---


@pytest.mark.parametrize(
    ("kind", "hits"),
    [
        (ARCHER, {5: 1.8, 19: 1.8, 21: 1.12, 34: 1.12, 36: 0.63, 41: 0.28, 53: 0.28, 55: 0}),
        (SLINGER, {5: 2.44, 7: 1.34, 13: 0.6, 21: 0.6, 23: 0}),
        (SPEARMAN, {3: 2.4, 7: 0.8, 11: 0.4, 15: 0.2, 30: 0.03, 35: 0}),
    ],
)
def test_each_kind_of_fighter_is_feared_as_far_as_it_was_measured(kind, hits):
    x, y = middle = (200, 190)
    one, two = fear([(middle, kind)]), fear([(middle, kind)] * 2)
    for off, rate in hits.items():
        assert one.at((x + off, y)) == (pytest.approx(rate), raid.ALONE)
        assert two.at((x + off, y))[0] == pytest.approx(2 * rate)  # each of them hits his own


def test_behind_a_house_no_arrow_hits_a_slave_but_a_sword_does():
    archer, swordsman = (232, 194), (232, 196)
    s = picture(house(1), guards=[(archer, ARCHER)])
    seen = raid.Fear(s["scene"](), s["foes"])
    assert seen.at((232, 187))[0] == 0 < seen.at((225, 187))[0]
    s = picture(house(1), guards=[(swordsman, SPEARMAN)])
    assert raid.Fear(s["scene"](), s["foes"]).at((232, 187))[0] == pytest.approx(0.4)


def test_who_lights_a_house_is_hit_by_the_arrows_and_by_the_sword_beside_him():
    tile, archer, swordsman = (232, 187), ((232, 182), ARCHER), ((232, 184), SPEARMAN)
    arrows, sword = fear([archer]).stay(tile), fear([swordsman]).stay(tile)
    assert arrows > 0 and sword > 0
    assert fear([archer, swordsman]).stay(tile) == pytest.approx(arrows + sword)


def test_the_fire_beside_a_burning_house_reaches_every_slave():
    burning = fear(fires=[house(1, burns=True)])
    x, y = THERE
    inside = [(x - raid.HEAT, y), (x + 3 + raid.HEAT, y), (x, y + 3 + raid.HEAT)]
    assert [burning.at(tile) for tile in inside] == [(0, raid.ALONE + raid.FIRE)] * 3
    outside = [(x - raid.HEAT - 1, y), (x + 4 + raid.HEAT, y), (x, y + 4 + raid.HEAT)]
    assert [burning.at(tile) for tile in outside] == [(0, raid.ALONE)] * 3


def test_beside_one_of_two_burning_houses_is_beside_a_fire():
    near, far = house(1, burns=True), house(2, corner=(280, 188), burns=True)
    assert fear(fires=[near, far]).beside_fire((229, 188))
    assert not fear(fires=[near, far]).beside_fire((250, 188))


def test_what_a_squad_loses_grows_with_every_tile_under_fire():
    road = [(200 - off, 190) for off in range(30, 9, -1)], [PACE * step for step in range(21)]
    squad, each = fear([((200, 190), ARCHER)]).losses(road)
    # ten tiles at 20 to 29 tiles from him, eleven nearer, and there he lights a house
    assert squad == pytest.approx((10 * PACE * 1.12 + 10 * PACE * 1.8 + raid.LIGHTS * 1.8) / 1000)
    assert each == pytest.approx((20 * PACE + raid.LIGHTS) * raid.ALONE / 1000)


def test_a_way_past_a_fire_counts_the_tiles_beside_it():
    road = [(x, 187) for x in range(200, 241)], [PACE * step for step in range(41)]
    near = sum(1 for tile in road[0] if fear(fires=[house(1, burns=True)]).beside_fire(tile))
    assert near == 4 + 2 * raid.HEAT
    each = fear(fires=[house(1, burns=True)]).alone(road)
    assert each == pytest.approx(PACE * (40 * raid.ALONE + near * raid.FIRE) / 1000)


def test_the_same_enemies_cost_a_big_squad_a_smaller_share_than_a_small_one():
    # the first probe of 26.12.2026: 70 squads of six came one after the other, and 349 of 423 slaves fell
    losses = (4.0, 0.0)
    chances = [raid.chance(losses, number) for number in (1, 6, 12, 48)]
    assert (
        chances == sorted(chances) and chances[0] < 0.02 and chances[1] < 0.4 and chances[3] > 0.9
    )
    # what kills each for himself, a fire, does so in a big squad, too
    assert raid.chance((4.0, 0.5), 48) == pytest.approx(chances[3] * math.exp(-0.5))


def test_the_share_that_is_left_is_that_of_a_number_that_falls_by_chance():
    assert raid.left(0, 6) == 1
    assert raid.left(10, 1) == pytest.approx(math.exp(-1))  # one slave: nobody may fall
    fall = [math.exp(-2) * 2**n / math.factorial(n) for n in range(3)]
    assert raid.left(20, 3) == pytest.approx((3 * fall[0] + 2 * fall[1] + fall[2]) / 3)
    # and one of them at least is left as long as not all of them are hit
    assert raid.comes(0, 100, 6) == 1
    assert raid.comes(20, 100, 3) == pytest.approx(sum(fall))
    # who is not hit may still fall by a fire, each for himself
    assert raid.comes(0, 90, 2) == pytest.approx(1 - 0.1**2)
    some = fall[0] * (1 - 0.1**3) + fall[1] * (1 - 0.1**2) + fall[2] * 0.9
    assert raid.comes(20, 90, 3) == pytest.approx(some)


def test_who_comes_later_meets_the_fighters_he_recruits_until_then():
    camp, archer = (240, 190), (200, 190)
    now, then = 1500, 3500
    camps, castle = [(camp, SNAKE)], raid.garrison
    later = fear([(archer, ARCHER)], now=now, then=then, camps=camps)
    more = castle.at(SNAKE, True, then) / castle.at(SNAKE, True, now)
    swords = castle.comes(SNAKE, False, now, then)
    assert more > 1.5 and swords > 0
    # at his campground stand the new swordsmen; the shooters become more where they are
    assert later.at((190, 190))[0] == pytest.approx(more * 1.8)
    assert later.at(camp)[0] == pytest.approx(more * 0.28 + swords * 2.4)
    # and with no time in between nobody comes
    assert fear([(archer, ARCHER)], now=now, then=now, camps=camps).at(camp)[0] == pytest.approx(
        0.28
    )


def test_who_has_all_his_fighters_already_gets_no_new_ones():
    assert fear(now=LATE, then=LATE + 5000, camps=[(THERE, SNAKE)]).at(THERE)[0] == 0


# --- what the fire is expected to cost him ---


def test_what_each_slave_adds_sums_up_to_what_is_expected_to_burn():
    one, two = house(1), house(2, MARKET, (THERE[0] + 6, THERE[1]))
    far = house(3, HOVEL, (THERE[0] + 40, THERE[1]))
    fires, gold = raid.Fires({1: one, 2: two, 3: far}), 0
    for number, chance in ((1, 0.5), (1, 0.4), (2, 0.3), (3, 0.9)):
        gold += fires.adds(number, chance)
        fires.send(number, chance)
    lit = {1: 1 - 0.5 * 0.6, 2: 0.3}
    burnt = {
        1: 1 - (1 - lit[1]) * (1 - lit[2] * raid.jumps(two, one)),
        2: 1 - (1 - lit[2]) * (1 - lit[1] * raid.jumps(one, two)),
        3: 0.9,
    }
    # each of them, and who stands beside it
    everything = [(one.worth + raid.PEOPLE) * burnt[one.number] for one in (one, two, far)]
    assert gold == pytest.approx(sum(everything))


def test_a_house_beside_one_that_burns_or_that_others_go_at_is_worth_less():
    one, two = house(1), house(2, MARKET, (THERE[0] + 6, THERE[1]))
    fresh = raid.Fires({1: one}).adds(1, 1.0)
    assert fresh == one.worth + raid.PEOPLE > one.worth
    beside_fire = raid.Fires({1: one}, burning=[two]).adds(1, 1.0)
    assert beside_fire == pytest.approx(fresh * (1 - raid.jumps(two, one)))
    others = raid.Fires({1: one}, sent={1: 0.6, 77: 0.9}).adds(1, 1.0)
    assert others == pytest.approx(fresh * 0.4)


def test_the_fires_of_one_plan_leave_those_of_the_next_alone():
    fires = raid.Fires({1: house(1)})
    fires.copy().send(1, 0.9)
    assert fires.adds(1, 1.0) == raid.WORTH[GRANARY] + raid.PEOPLE


# --- the ways ---


def road_to(one, guards=(), start=GATHERS, others=()):
    """The road of a squad to a house, and what it has to fear."""
    s = picture(one, *others, guards=guards)
    seen = raid.Fear(s["scene"](), s["foes"])
    return seen.roads(start, {one.number: one})[one.number], seen


def test_they_come_from_the_side_where_the_house_itself_covers_them():
    # sixty archers before the south side of the granary: the way leads around them, into the shadow of the house
    guards = [((232, 194), ARCHER)] * 60
    (tiles, when), seen = road_to(house(1), guards)
    assert tiles[-1] in cover.sides(house(1), seen.map) and seen.losses((tiles, when))[0] == 0
    straight = [(x, 195) for x in range(135, 230)]
    assert seen.losses((straight, [PACE * n for n in range(len(straight))]))[0] > 50
    assert when == [PACE * n for n in range(len(tiles))]


def test_the_more_their_time_is_worth_the_straighter_they_go(monkeypatch):
    guards = [((190, 192), ARCHER)]
    around_him, seen = road_to(house(1), guards)
    assert seen.losses(around_him)[0] < 0.1
    monkeypatch.setattr(raid, "PRICE", 1e6)
    straight, seen = road_to(house(1), guards)
    assert len(straight[0]) <= len(around_him[0]) and seen.losses(straight)[0] > 0.5


def test_a_house_no_way_leads_to_is_left_out():
    s = picture(house(1), house(2, corner=(330, 188)))
    ways_ = raid.Fear(s["scene"]()).roads(GATHERS, s["houses"])
    assert set(ways_) == {1}
    # the one that can be reached may lie where nobody shoots, and the other has no tile beside it at all
    assert cover.sides(s["houses"][2], s["scene"]().map) == []


def test_with_a_limit_no_way_leads_farther_from_the_start():
    s = picture(house(1), guards=[((190, 190), ARCHER)] * 30)
    seen = raid.Fear(s["scene"](), s["foes"])
    wide, close = (seen.roads(GATHERS, s["houses"], within)[1][0] for within in (None, 99))
    assert max(apart(tile, GATHERS) for tile in close) <= 99 < 1 + len(wide)
    assert seen.roads(GATHERS, s["houses"], 60) == {}


def test_when_no_way_leads_there_near_by_she_looks_for_one_on_the_whole_map(monkeypatch):
    monkeypatch.setattr(raid, "BEYOND", -60)  # as if every way went that far around something
    assert planned(house(1)).goals == {1: 6}


def test_they_part_from_the_others_near_the_end_of_the_way_and_not_before():
    s = picture(*CLUSTER, guards=GUARDS)
    seen = raid.Fear(s["scene"](), s["foes"])
    road = seen.roads(GATHERS, {1: CLUSTER[0]})[1]
    for number, (tiles, _when) in seen.beside(road, s["houses"]).items():
        pairs = enumerate(zip(road[0], tiles, strict=False))
        common = next((n for n, (one, other) in pairs if one != other), len(tiles))
        assert common >= len(road[0]) - raid.PARTING
        assert tiles[-1] in cover.sides(s["houses"][number], seen.map)


def test_of_the_best_tiles_beside_a_house_the_exact_line_decides(monkeypatch):
    danger, his = fear(), {1: house(1)}
    road = danger.roads(GATHERS, his)[1]
    nearest = danger.beside(road, his)[1][0][-1]
    monkeypatch.setattr(danger, "stay", lambda tile: 100.0 * (tile == nearest))
    assert danger.beside(road, his)[1][0][-1] != nearest


def test_they_gather_at_the_last_tile_of_the_way_that_nobody_hits():
    road, seen = road_to(house(1), around(2))
    tiles, place = road[0], seen.meet(road)
    assert place >= raid.APPROACH

    def free(tile):
        return not seen.at(tile)[0]

    lost = [seen.losses((tiles[: n + 1], [0]))[0] for n in range(len(tiles))]
    begins = next(n for n in range(len(tiles)) if lost[n] > raid.SPARED * lost[-1])
    assert free(tiles[place]) and not any(map(free, tiles[place + 1 : begins]))
    # where nobody shoots they need not wait for each other, and under fire they do not either
    assert raid.Fear(picture(house(1))["scene"]()).meet(road_to(house(1))[0]) == 0
    assert seen.meet((tiles[place + 5 :], [])) == 0


def test_who_comes_from_another_side_is_not_led_along_the_edge_of_the_fire():
    road, seen = road_to(house(1), around(1))
    tiles, last = road[0], seen.meet(road)
    aside = (
        140,
        200,
    )  # the man who started ahead of the others in the test of the raid that sets off far apart
    place = seen.meet(road, [tiles[0], aside])
    assert 0 < place < last and not seen.at(tiles[place])[0]

    def hit(number):
        first = seen.stations(tiles[: number + 1], len(tiles))[0]
        return seen.plain.lost(seen._way(aside, first).tiles, raid.SLAVE_PACE)[-1]

    assert hit(place) == 0 < hit(last)
    # who starts where the road does changes nothing
    assert seen.meet(road, [tiles[0]]) == last


def test_they_gather_before_the_first_stretch_under_fire_and_not_behind_it():
    danger, tiles = fear(), [(150 + step, 190) for step in range(60)]
    for tile in tiles[20:30] + tiles[50:]:
        danger.falls[ways.cell(tile)] = 5.0
    # right before it: they all stand on one tile, so what hits the ones around it does not matter
    assert danger.meet((tiles, [])) == 19


# --- whom his shooters shoot at ---


class Field:
    """What a Fear says of a way, made by hand: `shooters` {number: (his tile, the tiles he sees)}; each of them hits 20 slaves
    in 1,000 ticks."""

    def __init__(self, shooters):
        self.shooters, self.falls = shooters, {}
        for _at, seen in shooters.values():
            for tile in seen:
                self.falls[ways.cell(tile)] = self.falls.get(ways.cell(tile), 0) + 20

    def step(self, tile, stays=False):
        hit = 20 * raid.STRIDE * raid.SLAVE_PACE / 1000
        see = {nr: at for nr, (at, seen) in self.shooters.items() if tile in seen}
        return {nr: (math.dist(at, tile), hit) for nr, at in see.items()}, 0.0

    def alone(self, road):
        return 0.0

    def at(self, tile):
        return 0.0, 0.0


COMMON = [
    (x, 190) for x in range(200, 230)
]  # 30 tiles they go together, and then to two houses, 30 tiles each
NORTH = [*COMMON, *((230, 190 - n) for n in range(30))]
SOUTH = [*COMMON, *((230, 190 + n) for n in range(30))]


def groups(shooters):
    """A squad whose groups go to house 1 in the north and to house 2 in the south."""
    field = Field(shooters)
    field.falls = {**dict.fromkeys(map(ways.cell, [*NORTH, *SOUTH]), 0), **field.falls}
    return raid.Wave(field, 1, (NORTH, []), {2: (SOUTH, [])})


def fallen(one, men):
    """{house: how many of its group are hit}."""
    hits = {number: one.common * size / sum(men.values()) for number, size in men.items()}
    one.aims(men, hits)
    return hits


def test_a_shooter_hits_one_at_a_time_and_the_nearest_one():
    everywhere = {*NORTH, *SOUTH}
    alone = fallen(groups({7: ((230, 100), everywhere)}), {1: 90})[1]
    # 60 tiles and the time it takes to light a house, 20 in 1,000 ticks; it is reckoned in steps of five tiles
    assert alone == pytest.approx(20 * (60 * PACE + raid.LIGHTS) / 1000, abs=1)
    both = fallen(groups({7: ((230, 100), everywhere)}), {1: 60, 2: 30})
    assert sum(both.values()) == pytest.approx(alone)
    # on the common road each group has its share, and then he shoots at the one that is nearer to him
    assert both[2] == pytest.approx(20 * 30 * PACE / 1000 / 3, abs=1 / 3)


def test_groups_that_different_shooters_see_are_hit_each_by_its_own():
    one = groups({7: ((230, 100), {*NORTH[30:]}), 8: ((230, 280), {*SOUTH[30:]})})
    each = 20 * (30 * PACE + raid.LIGHTS) / 1000
    assert fallen(one, {1: 60, 2: 60}) == {n: pytest.approx(each, abs=1) for n in (1, 2)}


@pytest.mark.parametrize("two, others, archer", [(1, 2, (230, 100)), (2, 1, (230, 280))])
def test_a_group_of_which_nobody_is_left_draws_no_fire(two, others, archer):
    both = {7: (archer, {*NORTH[30:], *SOUTH[30:]})}
    hits = fallen(groups(both), {two: 2, others: 60})
    every = fallen(groups(both), {two: 60})[two]
    assert every == pytest.approx(20 * (30 * PACE + raid.LIGHTS) / 1000, abs=1)
    # two of the nearer group fall, and then he shoots at the other one, from the next of the steps in which it is reckoned on
    assert hits[others] == pytest.approx(every - 2, abs=20 * raid.STRIDE * PACE / 1000)
    # but it does not count as if only two arrows had flown at the two: nobody of them gets through
    assert hits[two] == pytest.approx(every)
    assert raid.comes(round(10 * hits[two]), 100, 2) < 0.01


def test_who_has_the_longer_way_is_hit_on_all_of_it():
    longer = [*SOUTH, *((230, 220 + n) for n in range(10))]
    field = Field({8: ((230, 280), {*longer[-5:]})})
    field.falls = {**dict.fromkeys(map(ways.cell, [*NORTH, *longer]), 0), **field.falls}
    one = raid.Wave(field, 1, (NORTH, []), {2: (longer, [])})
    hits = fallen(one, {1: 30, 2: 30})
    # reckoned in steps of five tiles
    assert hits == {1: 0, 2: pytest.approx(20 * (5 * PACE + raid.LIGHTS) / 1000, abs=1)}


def test_a_sword_beside_the_way_counts_on_the_common_road_and_after_it():
    class Swords(Field):
        def step(self, tile, stays=False):
            return {}, 2.0

    field = Swords({})
    field.falls = dict.fromkeys(map(ways.cell, [*NORTH, *SOUTH]), 0)
    one = raid.Wave(field, 1, (NORTH, []), {2: (SOUTH, [])})
    for house_, steps in ((1, len(one.main)), (2, one.parts[2][0] + len(one.parts[2][1]))):
        assert one.more(9, house_, 0, [], [9]) == [pytest.approx(2.0 * steps)]


def test_how_likely_a_slave_comes_through_what_nobody_sees_coming():
    danger, his = fear(), {1: house(1)}
    road = danger.roads(GATHERS, his)[1]
    one = raid.Wave(danger, 1, road, {})
    deaths = (road[1][-1] + raid.LIGHTS) * raid.ALONE / 1000  # on the way and while he lights it
    assert one.alive == {1: pytest.approx(math.exp(-deaths))} and one.alive[1] < 1


@pytest.mark.parametrize("size", [1, 5, 12])
@pytest.mark.parametrize("sent", [0, 3])
def test_what_a_group_would_lose_with_some_more_is_what_it_loses_when_they_go(size, sent):
    one = groups({7: ((230, 100), {*NORTH, *SOUTH}), 8: ((230, 280), {*SOUTH})})
    men = {1: 60, 2: sent} if sent else {1: 60}
    (would,) = one.more(60 + size, 2, sent, one.aims(men, dict.fromkeys(men, 0.0)), [size])
    assert would == pytest.approx(fallen(one, {1: 60, 2: size})[2], rel=0.02)


def test_what_they_meet_together_ends_so_many_tiles_before_the_house():
    one = groups({7: ((230, 100), {*NORTH})})
    assert one.common == pytest.approx(20 * (len(NORTH) - 1 - raid.PARTING) * PACE / 1000)


def test_far_from_the_end_of_the_way_every_group_shares_what_the_squad_meets():
    long = [(100 + n, 190) for n in range(100)] + NORTH
    field = Field({7: ((150, 200), {*long[20:40]})})
    field.falls = {**dict.fromkeys(map(ways.cell, long), 0), **field.falls}
    one = raid.Wave(field, 1, (long, []), {})
    lost = 20 * 20 * PACE / 1000  # 20 tiles, before the last PARTING tiles
    assert one.common == pytest.approx(lost)
    assert fallen(one, {1: 90}) == {1: pytest.approx(lost)}


# --- the plan of a squad ---


def test_without_a_house_or_a_way_there_is_no_plan():
    assert planned() is None
    assert planned(house(1, burns=True)) is None
    assert planned(house(9, raid.CAMP)) is None  # nobody can light the campground itself
    assert planned(house(1, corner=(330, 188))) is None


def test_of_two_houses_equally_far_she_takes_the_one_that_costs_him_more():
    farm, granary = house(1, APPLES, (180, 240)), house(2)
    found = planned(farm, granary, start=(180, 190))
    assert (found.goals, found.first, found.owner) == ({2: 6}, 2, HIS)
    # and a lesser one beside her way rather than a bigger one far off
    armoury, market = house(1, ARMOURY, (280, 188)), house(2, MARKET, (145, 188))
    assert planned(armoury, market).goals == {2: 6}


def test_the_house_she_thinks_of_first_is_the_one_that_costs_her_fewer(monkeypatch):
    monkeypatch.setattr(raid, "FIRST", 1)
    guarded, free = house(1, HUT, (230, 150)), house(2, HUT, (230, 230))
    guards = around(2, SPEARMAN, (231, 151), 3)
    assert planned(guarded, free, number=1, guards=guards).goals == {2: 1}


def test_each_slave_gets_the_house_where_he_adds_most_out_of_those_close_together():
    below = THERE[1] - 4
    for free, together in ((raid.WIDE, True), (raid.WIDE + 1, False)):
        found = planned(*CLUSTER[:2], house(4, HOVEL, (THERE[0], below - free)))
        assert sum(found.goals.values()) == 6 and found.first in (1, 2)
        assert set(found.goals) == ({1, 2, 4} if together else {1, 2})


def test_the_slaves_are_given_out_as_no_other_way_would_be_worth_more():
    # both found by reckoning every way to give them out (belege/2026-12-26_raubzug/verteilung_im_test.py, and
    # verteilung_messen.py for the raids of the matches): three at the granary nobody guards, five where the archer stands and one
    # at the hut, or three, one and two
    guarded, other = house(2, GRANARY, (230, 188)), house(1, GRANARY, (230, 164))
    archer = around(1, at=(232, 188), off=10)
    found = planned(other, guarded, house(3, HUT, (230, 212)), number=9, guards=archer)
    assert found.goals == {1: 3, 2: 5, 3: 1}
    row = house(1), house(2, HOVEL, (230, 196)), house(3, FLETCHER, (230, 204))
    found = planned(*row, number=6, guards=around(1, at=(232, 204), off=20))
    assert found.goals == {1: 3, 2: 1, 3: 2}


def test_a_house_beside_his_campground_goes_before_an_equal_one_without_it():
    camp = house(9, raid.CAMP, (240, 188))
    found = planned(house(1, FLETCHER, (230, 148)), house(2, FLETCHER, (235, 188)), camp)
    assert found.first == 2 and 9 not in found.goals


def test_what_archers_stand_around_is_left_for_a_lesser_house_nobody_guards():
    granary, farm = house(1), house(2, APPLES, (150, 140))
    assert planned(granary, farm).goals == {1: 6}
    assert planned(granary, farm, guards=around(2)).goals == {2: 6}


def test_she_risks_her_slaves_for_what_is_worth_them_and_not_for_a_hut():
    # Daniel, 25.12.2026: men may be sacrificed for what brings more, and goals nobody guards are overrated
    found = planned(house(1), guards=around(1))
    assert found.goals == {1: 6} and found.lost > 2
    assert found.gold > found.lost * raid.SLAVE_COSTS
    assert planned(house(1, HUT), guards=around(1)).score < 0
    # what costs more slaves than it brings is not worth it either
    assert planned(house(1), guards=around(5)).score < 0


def test_what_slaves_of_hers_go_at_already_counts_in_the_plan_of_the_next_squad():
    # Daniel, 25.12.2026, watching both of her places raid: they did not know which goals were taken
    granary, market = house(1), house(2, MARKET, (230, 230))
    assert planned(granary, market).goals == {1: 6}
    assert planned(granary, market, sent={1: 0.95}).goals == {2: 6}


def test_a_plan_says_what_it_is_expected_to_cost_him_and_her():
    found = planned(house(1), guards=around(1))
    s = picture(house(1), guards=around(1))
    seen = raid.Fear(s["scene"](), s["foes"])
    road = seen.beside(seen.roads(GATHERS, s["houses"])[1], s["houses"])[1]
    one = raid.Wave(seen, 1, road, {})
    tenths = round(10 * fallen(one, {1: 6})[1])
    comes = raid.comes(tenths, round(100 * one.alive[1]), 6)
    assert found.chances == {1: pytest.approx(comes)}
    assert found.gold == pytest.approx((raid.WORTH[GRANARY] + raid.PEOPLE) * comes)
    assert found.lost == pytest.approx(6 * (1 - raid.left(tenths, 6) * one.alive[1]))
    price = found.lost * (raid.SLAVE_COSTS + raid.LIFE) + 6 * raid.TIME * found.ticks / 1000
    assert found.score == pytest.approx(found.gold - price)


def test_where_arrows_fly_more_of_them_go_at_fewer_houses():
    quiet, guarded = planned(*CLUSTER), planned(*CLUSTER, guards=around(1))
    assert set(quiet.goals) == {1, 2, 3}
    assert max(guarded.goals.values()) > max(quiet.goals.values())


# --- her squads ---


def left_of(tiles, units=SLAVES):
    """All of them so many tiles before the granary of the cluster."""
    return everybody((THERE[0] - 1 - tiles, THERE[1] + 1), units)


def test_six_slaves_set_off_together_and_say_where_to():
    raids = raid.Raids()
    goals = decided(raids, picture(*CLUSTER))
    assert sorted(goals) == SLAVES and set(goals.values()) == {1, 2, 3}
    assert raids.tally["sent"] == 6
    ((units, found, kinds, gather),) = raids.sent
    assert units == SLAVES and found.owner == HIS and gather is None  # nobody shoots on their way
    assert kinds == {number: one.kind for number, one in enumerate(CLUSTER, 1)}
    assert (raids.tally["gold"], raids.tally["fall"]) == (found.gold, found.lost)
    # said once
    raids.decide(picture(*CLUSTER, tick=540))
    assert raids.sent == [] and raids.tally["sent"] == 6


def test_nobody_sets_off_before_she_has_reckoned_how_many_it_takes():
    raids, s = raid.Raids(), picture(*CLUSTER)
    looks = 0
    while not raids.decide(dict(s, tick=500 + 40 * looks)):
        looks += 1
        assert raids.offered is None and looks < 10
    assert 1 <= looks and raids.offered[1][2] == raid.SQUAD


def told(raids, s):
    """What each slave is told: {slave: (verb, what or where, reason, enemy)}."""
    offered(raids, s)
    return raids.orders(s)


def test_where_his_shooters_wait_they_march_to_a_tile_nobody_hits_and_wait_for_each_other():
    raids = raid.Raids()
    orders = told(raids, picture(house(1), guards=around(1)))
    assert {(verb, why, enemy) for verb, _to, why, enemy in orders.values()} == {
        ("move", "raid_gathers", HIS)
    }
    ((_units, found, _kinds, gather),) = raids.sent
    s = picture(house(1), guards=around(1))
    seen = raid.Fear(s["scene"](), s["foes"])
    assert seen.at(gather)[0] == 0 and apart(gather, GATHERS) >= raid.APPROACH
    assert gather in found.roads[1][0]
    # all of them have come: they go in
    s = picture(house(1), guards=around(1), at=everybody(gather), tick=1200)
    assert {why for _verb, _to, why, _enemy in raids.orders(s).values()} == {"raid_covers"}


def test_they_wait_on_one_tile_for_everybody_who_is_on_his_way():
    # seen on 29.12.2026: five of six went in from up to seven tiles off, the sixth 60 tiles behind them, and all six fell
    raids = raid.Raids()
    told(raids, picture(house(1), guards=around(1)))
    gather = raids.sent[0][3]
    near = (gather[0] - 7, gather[1])

    def why(at, tick, idle=()):
        s = {**picture(house(1), guards=around(1), at=at, tick=tick), "idle": set(idle)}
        return {reason for _verb, _to, reason, _enemy in raids.orders(s).values()}

    last_far = {**everybody(gather, SLAVES[:5]), SLAVES[5]: (150, 190)}
    last_near = {**everybody(gather, SLAVES[:5]), SLAVES[5]: near}
    # he walks: they wait, however long he takes
    assert why(last_far, 820) == why(last_near, 20000) == {"raid_gathers"}
    # he stands still elsewhere: he does not get there, and they go in without him
    assert "raid_gathers" not in why(last_far, 20040, idle=SLAVES)


def test_when_nobody_gets_to_where_they_gather_they_do_not_wait_for_ever():
    raids = raid.Raids()
    told(raids, picture(house(1), guards=around(1)))
    (squad,) = raids.marches
    late = squad.sent + 2 * squad.far * raid.SLAVE_PACE + raid.WAITS

    def gathers(tick):
        s = picture(house(1), guards=around(1), at=everybody((180, 200)), tick=tick)
        return (
            "raid_gathers" in {why for _verb, _to, why, _enemy in raids.orders(s).values()}
            and squad in raids.marches
        )

    assert gathers(late - 1) and not gathers(late)


def test_the_squad_that_has_gathered_goes_by_what_she_sees_there():
    # while they marched the granary has gone up and his shooters have left: the plan is made anew
    raids = raid.Raids()
    told(raids, picture(*CLUSTER, guards=around(1)))
    gather = raids.sent[0][3]
    now = (house(1, burns=True), *CLUSTER[1:])
    orders = raids.orders(picture(*now, at=everybody(gather), tick=820))
    assert sorted(orders) == SLAVES and set(raids.goals.values()) <= {2, 3}
    # when nothing is left there, home
    raids = raid.Raids()
    told(raids, picture(house(1), guards=around(1)))
    s = picture(house(1, burns=True), at=everybody(raids.sent[0][3]), tick=820)
    assert raids.orders(s) == {} and raids.homeward == set(SLAVES)


def test_who_falls_on_the_march_is_not_waited_for():
    raids = raid.Raids()
    told(raids, picture(house(1), guards=around(1)))
    gather = raids.sent[0][3]
    orders = raids.orders(picture(house(1), at=everybody(gather, SLAVES[:3]), tick=820))
    assert sorted(orders) == SLAVES[:3] and raids.tally["lost"] == 3
    assert {why for _verb, _to, why, _enemy in orders.values()} == {"raid_covers"}
    assert raids.marches == []


def march_on(raids, at, *theirs, until, tick=500, guards=(), look=40, burnt_by=raid.LIGHTS):
    """The raid goes on. Every slave walks the game's own way to where he is sent, a tile in PACE ticks, and lights the house he is
    told to from the tile beside it that is nearest to him. `until(orders)` ends it. What happened, as [(tick, slave,
    tile, whether somebody hits that tile, his order)]."""
    houses, work, seen = {one.number: one for one in theirs}, {}, []
    road = MEADOW.lines.map if MEADOW.lines else None
    for now in range(tick, tick + 8000, look):
        s = picture(*houses.values(), at=at, guards=guards, tick=now)
        offered(raids, s)
        orders = raids.orders(s)
        road = MEADOW.lines.map
        fears = raid.Fear(s["scene"](), s["foes"])
        for nr, order in orders.items():
            seen.append((now, nr, at[nr], fears.at(at[nr])[0], order))
        if until(orders):
            return seen
        for nr, (verb, what, _why, _enemy) in orders.items():
            house_ = houses[what] if verb == "burn" else None
            goal = raid.march.beside(at[nr], house_) if house_ else what
            if at[nr] == goal and house_:
                work[nr, what] = work.get((nr, what), 0) + look
                if work[nr, what] >= burnt_by:
                    houses[what] = house(what, house_.kind, house_.corner, house_.owner, True)
                continue
            way = road.way(raid.SLAVE, at[nr], goal)
            at[nr] = way.tiles[min((now + look) // PACE - now // PACE, len(way.tiles) - 1)]
    raise AssertionError("the raid does not end")


def test_they_come_under_fire_together_though_they_set_off_far_apart():
    raids, at = raid.Raids(), {nr: (115 + 5 * n, 190 + 2 * n) for n, nr in enumerate(SLAVES)}
    guards = around(1)

    def under_fire(orders):
        return any(verb == "burn" for verb, *_ in orders.values())

    seen = march_on(raids, at, house(1), guards=guards, until=under_fire)
    first = {}
    for tick, nr, _tile, hit, _order in seen:
        if hit:
            first.setdefault(nr, tick)
    # they were 25 tiles apart, 300 ticks. Four in five stand together when they go in, the last one may be on his way still: to
    # wait for him, too, saved nobody in the replay (belege/2026-12-26_raubzug/nachspiel_sammeln.txt)
    assert len(first) == 6 and max(first.values()) - min(first.values()) <= 200
    assert sorted(first.values())[4] - min(first.values()) <= raid.THERE * PACE


def test_each_lights_his_house_from_the_side_where_nobody_hits_him_and_goes_on_to_the_next():
    raids, at = raid.Raids(), everybody(GATHERS)
    guards = [
        ((232, 206), ARCHER)
    ] * 20  # in the south; the houses hide who stands in the north of them
    seen = march_on(raids, at, *CLUSTER, guards=guards, until=lambda orders: not orders)
    lit_at = {(tile, hit, what) for _t, _nr, tile, hit, (verb, what, *_) in seen if verb == "burn"}
    assert {what for _tile, _hit, what in lit_at} == {1, 2, 3}
    assert sum(hit > 0 for _tile, hit, _what in lit_at) <= 0.3 * len(lit_at)
    assert raids.tally["lit"] == {GRANARY: 1, MARKET: 1, HOVEL: 1}
    # and then there is nothing left: they go home
    assert raids.homeward == set(SLAVES)


def test_from_station_to_station_nobody_stops_on_the_way():
    # who is near his station is told the next one already
    raids = out_there()
    raids.decide(picture(*CLUSTER, at=left_of(60), guards=GUARDS, tick=1000))
    first = dict(raids.tiles)
    assert sorted(first) == SLAVES
    (one, station), *_rest = first.items()
    near = {**left_of(60), one: (station[0] - raid.AHEAD, station[1])}
    raids.decide(picture(*CLUSTER, at=near, guards=GUARDS, tick=1040))
    assert raids.tiles[one] != station


def test_a_look_without_the_map_leaves_the_last_offer_standing():
    # the twelfth checker's S3, 26.12.2026: her reckoning of what to raise next stopped with a TypeError at such a look
    raids, s = raid.Raids(), picture(*CLUSTER)
    assert raids.offer(dict(s, scene=None)) is None
    offered(raids, s)
    offer = raids.offered[1]
    assert offer and raids.offer(dict(s, tick=s["tick"] + raid.SURVEY, scene=None)) == offer


def test_the_farther_apart_her_looks_the_earlier_he_hears_the_next_station():
    raids = raid.Raids()
    for tick, ahead in (
        (500, raid.AHEAD),
        (540, raid.AHEAD),
        (640, 10),
        (1000, raid.AHEAD_AT_MOST),
    ):
        raids.decide(picture(at={}, tick=tick))
        assert raids.ahead == ahead


@pytest.fixture
def asked(monkeypatch):
    """[(tick, sizes)] of every plan that is made."""
    plans, real = [], raid.Raids._plans

    def counted(self, s, sizes, *more):
        plans.append((s["tick"], sizes))
        return real(self, s, sizes, *more)

    monkeypatch.setattr(raid.Raids, "_plans", counted)
    return plans


def test_a_wave_for_which_nothing_was_worth_it_is_not_planned_anew_at_every_look(asked):
    raids = raid.Raids()
    for tick in (3000, 3040, 3080, 3000 + raid.AGAIN):
        assert decided(raids, picture(house(1, HUT), tick=tick)) == {}
    waves = [tick for tick, sizes in asked if sizes == (raid.SQUAD,)]
    assert waves == [3000, 3000 + raid.AGAIN]


def test_a_new_plan_only_when_somebody_has_nothing_to_do(asked):
    raids = out_there()
    raids.decide(picture(*CLUSTER, at=left_of(50), tick=1000))
    assert asked == [(1000, (6,))]
    for tick in (1040, 1000 + raid.AGAIN, 1000 + 2 * raid.AGAIN):
        raids.decide(picture(*CLUSTER, at=left_of(40), tick=tick))
    assert len(asked) == 1


def test_who_is_at_his_house_keeps_it_though_a_better_one_stands_beside_it():
    # the first probe of 26.12.2026: of 76 slaves who had come to their house 54 were sent to another one before it
    # burnt, by a plan that was made anew every AGAIN ticks (ankunft.py) - six of them went to and fro between two farms
    raids = out_there()
    goals = raids.decide(picture(*CLUSTER, at=left_of(5), tick=2200))
    assert set(goals.values()) == {1, 2, 3}
    better = house(4, GRANARY, (225, 180))
    for later in (100, raid.AGAIN, raid.AGAIN + 40):
        assert raids.decide(picture(*CLUSTER, better, at=left_of(1), tick=2200 + later)) == goals


def test_when_a_house_burns_its_slaves_go_on_to_the_next_one_at_the_same_picture():
    raids = out_there()
    goals = raids.decide(picture(*CLUSTER, at=left_of(5)))
    his = [nr for nr, goal in goals.items() if goal == 1]
    others = {nr: goal for nr, goal in goals.items() if goal != 1}
    assert his and set(others.values()) == {2, 3}
    tiles = {**left_of(5), **everybody((229, 189), his)}
    fletcher = house(4, FLETCHER, (230, 206))  # nobody goes at it yet
    raids.decide(picture(*CLUSTER, fletcher, at=tiles, tick=540))
    burning = (house(1, burns=True), *CLUSTER[1:], fletcher)
    after = raids.decide(picture(*burning, at=tiles, tick=700))
    assert {nr: after[nr] for nr in others} == others
    assert sorted(after) == SLAVES and 4 in {after[nr] for nr in his} and 1 not in after.values()
    assert raids.tally["lit"] == {GRANARY: 1} and raids.tally["spread"] == {}
    # the fire takes the next one, nobody stands at it
    spread = (burning[0], house(2, MARKET, (230, 196), burns=True), CLUSTER[2], fletcher)
    last = raids.decide(picture(*spread, at=tiles, tick=720))
    assert set(last.values()) <= {3, 4}
    assert raids.tally["lit"] == {GRANARY: 1} and raids.tally["spread"] == {MARKET: 1}


def test_a_fire_her_slaves_have_nothing_to_do_with_is_not_counted_as_theirs():
    raids = raid.Raids()
    far = house(8, MARKET, (270, 240), burns=True)
    decided(raids, picture(*CLUSTER, far))
    assert raids.tally["lit"] == raids.tally["spread"] == {}


def test_with_nothing_left_to_light_they_go_home_and_wait_for_the_next_raid():
    raids = out_there()
    raids.decide(picture(house(1), at=left_of(1)))
    assert raids.decide(picture(house(1, burns=True), at=left_of(1), tick=700)) == {}
    assert raids.out == set(SLAVES)  # on their way home they are no recruits
    home = picture(house(1, burns=True), tick=2700)
    assert decided(raids, home) == {} and raids.out == set() and raids.waits(home) == 6
    # a new house of his: off again
    again = decided(raids, picture(house(1, burns=True), house(5, corner=(230, 230)), tick=3150))
    assert again == everybody(5) and raids.tally["sent"] == 6


def test_fewer_than_six_wait_for_the_others_but_not_for_ever():
    raids, three = raid.Raids(), everybody(GATHERS, SLAVES[:3])
    assert decided(raids, picture(*CLUSTER, at=three, tick=500)) == {}
    assert decided(raids, picture(*CLUSTER, at=three, tick=500 + raid.PATIENCE - 1)) == {}
    goals = decided(raids, picture(*CLUSTER, at=three, tick=500 + raid.PATIENCE))
    assert sorted(goals) == SLAVES[:3]
    # the wait begins anew with the next one who comes
    later = 500 + raid.PATIENCE + 10
    tiles = {**everybody((190, 190), SLAVES[:3]), 90: GATHERS}
    assert 90 not in decided(raids, picture(*CLUSTER, at=tiles, tick=later))
    assert raids.since == later


def test_when_nobody_waits_any_more_the_time_of_the_next_ones_begins_anew():
    raids, three = raid.Raids(), everybody(GATHERS, SLAVES[:3])
    decided(raids, picture(*CLUSTER, at=three, tick=500))
    decided(raids, picture(*CLUSTER, at={}, tick=600))
    decided(raids, picture(*CLUSTER, at=three, tick=700))
    assert decided(raids, picture(*CLUSTER, at=three, tick=500 + raid.PATIENCE)) == {}
    assert (
        sorted(decided(raids, picture(*CLUSTER, at=three, tick=700 + raid.PATIENCE))) == SLAVES[:3]
    )


def test_a_recruit_on_his_way_from_the_post_is_not_sent_off_alone():
    raids = raid.Raids()
    on_his_way = (KEEP[0] + raid.WAITING + 1, KEEP[1])
    for tick in (500, 500 + raid.PATIENCE, 500 + 2 * raid.PATIENCE):
        seen = picture(*CLUSTER, at={61: on_his_way}, tick=tick)
        assert decided(raids, seen) == {} and raids.waits(seen) == 1
    assert raids.since is None  # his wait begins when he has come to her keep
    decided(raids, picture(*CLUSTER, at={61: (KEEP[0] + raid.WAITING, KEEP[1])}, tick=3000))
    assert raids.since == 3000


def test_who_is_out_waits_for_nothing():
    raids = raid.Raids()
    raids.out, raids.goals = {61, 62}, {62: 1, 63: 1}
    assert raids.waits(picture(*CLUSTER)) == 3


def test_who_falls_is_counted_and_the_others_go_on():
    raids = raid.Raids()
    goals = decided(raids, picture(*CLUSTER))
    alive = SLAVES[2:]
    after = raids.decide(picture(*CLUSTER, at=everybody((180, 190), alive), tick=600))
    assert after == {nr: goals[nr] for nr in alive} and raids.tally["lost"] == 2


def test_a_house_that_does_not_burn_though_somebody_stands_at_it_is_given_up():
    raids = out_there([61])
    beside = {61: (229, 189)}
    two = (house(1), house(5, corner=(230, 230)))
    assert raids.decide(picture(*two, at=beside, tick=500)) == {61: 1}
    assert raids.decide(picture(*two, at=beside, tick=540)) == {61: 1}
    assert raids.decide(picture(*two, at=beside, tick=540 + raid.VAIN - 1)) == {61: 1}
    assert raids.decide(picture(*two, at=beside, tick=540 + raid.VAIN)) == {61: 5}
    # and nobody goes there for as long as a house that was put out does not burn
    again = 540 + raid.VAIN + raid.FIREPROOF
    assert decided(raids, picture(two[0], tick=again - 1)) == {}
    assert decided(raids, picture(two[0], tick=again + raid.SURVEY)) == everybody(1)


def test_a_house_that_was_put_out_is_no_goal_until_it_can_burn_again():
    raids = raid.Raids()
    for tick in (500, 900):
        decided(raids, picture(house(1, burns=True), tick=tick))
    put_out = 900 + raid.FIREPROOF  # counted from when she last saw it burn
    assert decided(raids, picture(house(1), tick=put_out - 1)) == {}
    assert decided(raids, picture(house(1), tick=put_out + raid.SURVEY)) == everybody(1)


def test_who_falls_right_after_he_set_off_was_at_no_house():
    raids, beside, other = out_there([61]), {61: (229, 189)}, house(5, corner=(230, 230))
    raids.decide(picture(house(1), at=beside, tick=500))
    raids.decide(picture(house(1, burns=True), at=beside, tick=540))  # done, he goes home
    assert decided(raids, picture(other, tick=3000)) == everybody(5)
    raids.decide(picture(other, at={}, tick=3040))
    assert (
        5 not in raids.stood
    )  # though he had been at the first house, 40 tiles off, 2,460 ticks before


@pytest.mark.parametrize(
    "tile, more, stands",
    [
        ((228, 188), 0, True),
        ((227, 188), 0, False),
        ((235, 193), 0, True),  # his granary is four tiles wide
        ((236, 189), 0, False),
        ((238, 189), 3, True),
        ((239, 189), 3, False),
        ((225, 189), 3, True),
    ],
)
def test_who_is_at_a_house_or_can_have_got_there_since(tile, more, stands):
    assert raid.Raids._at(tile, house(1), more) is stands


@pytest.mark.parametrize("idle, goes_to", [((), (233, 187)), ((61,), None)])
def test_who_stands_still_two_tiles_from_his_place_lights_the_house_from_there(idle, goes_to):
    raids = out_there([61])
    raids.goals, raids.chances, raids.path = {61: 1}, {61: 0.9}, {61: [(233, 187)]}
    raids.decide(picture(house(1), at={61: (231, 186)}, idle=idle))
    assert raids.goals == {61: 1} and raids.tiles.get(61) == goes_to


def test_who_has_gathered_goes_in_and_does_not_gather_a_second_time():
    far = picture(house(1), at=left_of(80), guards=around(1))
    for goes_in, marches in ((None, 1), (HIS, 0)):
        raids = out_there()
        raids._send(far, SLAVES, False, goes_in)
        assert set(raids.goals) == set(SLAVES) and len(raids.marches) == marches


def test_who_went_away_from_his_house_has_his_time_anew():
    raids = out_there([61])
    beside, away = {61: (229, 189)}, {61: (215, 189)}
    one = house(1)
    for tick, at in ((500, beside), (540, beside), (600, away), (700, beside)):
        assert raids.decide(picture(one, at=at, tick=tick)) == {61: 1}
    assert raids.decide(picture(one, at=beside, tick=540 + raid.VAIN)) == {61: 1}
    assert raids.decide(picture(one, at=beside, tick=700 + raid.VAIN)) == {}


# --- more than one squad, more than one enemy ---

# twelve houses close together
CORE = [
    house(n, kind, (222 + 8 * (n % 4), 178 + 8 * (n // 4)))
    for n, kind in enumerate([GRANARY, ARMOURY, MARKET, HOVEL] * 3)
]


def test_a_squad_turns_to_another_enemy_only_when_nothing_of_the_first_is_left():
    # an enemy beside them has what costs him more, and their own house has just gone up
    market, granary = house(1, MARKET), house(7, GRANARY, (212, 160), owner=OTHER)
    at = left_of(12)
    assert 7 in out_there().decide(picture(market, granary, at=at)).values()
    raids = out_there()
    assert raids.decide(picture(market, at=at)) == everybody(1)
    raids._free(61)
    hovel = house(3, HOVEL, (230, 196))  # of the first one, too, and worth less
    after = raids.decide(picture(market, hovel, granary, at=at, tick=540))
    assert after == {**everybody(1), 61: 3}
    gone = raids.decide(picture(granary, at=at, tick=580))
    assert gone == everybody(7)


def test_a_squad_turns_to_another_enemy_when_no_way_leads_to_the_first_one_any_more():
    raids, at = out_there(), left_of(12)
    market, granary = house(1, MARKET), house(7, GRANARY, (212, 160), owner=OTHER)
    raids.decide(picture(market, at=at))
    raids._free(61)
    far = house(1, MARKET, (330, 188))  # nobody gets there
    after = raids.decide(picture(far, granary, at=at, tick=540))
    assert after == {**everybody(1), 61: 7}


def test_a_slave_who_lights_a_house_goes_on_with_it_when_the_others_need_a_new_one():
    raids = out_there([61, 62])
    hovel, market = house(3, HOVEL, (230, 183)), house(2, MARKET, (230, 196))
    tiles = {61: (229, 184), 62: (229, 197)}
    goals = raids.decide(picture(hovel, market, at=tiles, tick=500))
    assert goals == {61: 3, 62: 2}
    raids.decide(picture(hovel, market, at=tiles, tick=540))
    # his house burns, and one that costs the enemy more than the hovel stands beside both of them
    armoury, burning = house(8, ARMOURY, (230, 188)), house(2, MARKET, (230, 196), burns=True)
    after = raids.decide(picture(hovel, armoury, burning, at=tiles, tick=580))
    assert after == {61: 3, 62: 8}
    # and how long he stands at it already is not forgotten: a hovel that does not burn is given up in time
    given_up = 540 + raid.VAIN
    assert raids.decide(picture(hovel, at=tiles, tick=given_up - 1))[61] == 3
    assert 61 not in raids.decide(picture(hovel, at=tiles, tick=given_up))


def test_two_squads_far_from_each_other_get_their_plans_one_at_a_picture():
    raids = out_there()
    west, east = everybody((190, 150), SLAVES[:3]), everybody((190, 230), SLAVES[3:])
    s = picture(*CORE, at={**west, **east})
    first = raids.decide(s)
    assert sorted(first) == SLAVES[:3]
    second = raids.decide(dict(s, tick=540))
    assert sorted(second) == SLAVES and {nr: second[nr] for nr in first} == first
    # and they do not go at the same houses
    assert not {second[nr] for nr in SLAVES[3:]} & set(first.values())


def test_what_one_squad_of_hers_goes_at_counts_in_the_plan_of_the_next():
    raids = out_there()
    granary, market = house(1), house(2, MARKET, (230, 236))
    tiles = {**everybody((190, 190), SLAVES[:3]), **everybody((190, 215), SLAVES[3:])}
    # both squads alone would go at the granary
    assert set(raids.decide(picture(granary, market, at=tiles)).values()) == {1}
    after = raids.decide(picture(granary, market, at=tiles, tick=540))
    assert after == {**everybody(1, SLAVES[:3]), **everybody(2, SLAVES[3:])}


def test_the_squad_whose_plan_is_the_oldest_comes_first():
    raids = out_there()
    west, east = everybody((190, 150), SLAVES[:3]), everybody((190, 230), SLAVES[3:])
    raids.planned = {**everybody(400, SLAVES[:2]), 63: 90, **everybody(100, SLAVES[3:])}
    raids.decide(picture(*CLUSTER, at={**west, **east}, tick=700))
    assert raids.planned[61] == 700 and raids.planned[64] == 100


def test_slaves_belong_to_one_squad_as_far_as_one_stands_near_the_next():
    step = raid.TOGETHER
    chain = {1: (100, 100), 2: (100 + step, 100), 3: (100 + 2 * step, 100)}
    chain[4] = (100 + 3 * step + 1, 100)
    assert raid.Raids._squads(list(chain), chain) == [[1, 2, 3], [4]]


def test_what_her_slaves_go_at_is_told_to_her_other_places_with_its_chance():
    raids = raid.Raids()
    assert raids.claims() == {}
    decided(raids, picture(house(1)))
    chance = raids.chances[61]
    assert 0 < chance < 1
    assert raids.claims() == {1: pytest.approx(1 - (1 - chance) ** 6)}
    assert raids.claims()[1] == pytest.approx(raids.sent[0][1].chances[1])
    # what another place goes at counts, and so another house is chosen
    two = (house(1), house(5, MARKET, (230, 236)))
    assert set(decided(raid.Raids(), picture(*two)).values()) == {1}
    assert set(decided(raid.Raids(), picture(*two, claimed={1: 0.95})).values()) == {5}


def test_two_who_go_at_a_house_light_it_more_likely_than_one():
    raids = raid.Raids()
    raids.goals, raids.chances = {61: 1, 62: 1, 63: 2}, {61: 0.5, 62: 0.5, 63: 0.25}
    assert raids.claims() == {1: 0.75, 2: 0.25}


def test_what_others_go_at_and_what_she_goes_at_count_together(monkeypatch):
    seen = []
    monkeypatch.setattr(raid, "plans", lambda *a: seen.append(a[5]) or iter(()))
    s = picture(*CLUSTER, claimed={1: 0.5, 2: 0.2})
    raid.Raids()._plans(s, (6,), GATHERS, {1: 0.5})
    assert seen == [{1: 0.75, 2: 0.2}]


# --- how big a wave has to be ---

# his shooters around the twelve houses of CORE: so many that of six slaves nobody would get there
WATCH = around(11, at=(236, 190), off=22) + around(6, kind=SLINGER, at=(236, 190), off=20)


def test_what_a_new_wave_would_bring_is_reckoned_from_her_keep_and_kept_for_a_while():
    raids = raid.Raids()
    seen = picture(*CLUSTER, at={}, tick=500)
    offer = offered(raids, seen)
    enemy, gold, size = offer
    assert enemy == HIS and gold >= raid.PAYS and size == raid.SQUAD
    assert raids.offer(picture(at={}, tick=500 + raid.SURVEY - 1)) == offer
    assert offered(raids, picture(at={}, tick=500 + raid.SURVEY)) is None
    # after a load the tick is smaller: reckoned anew
    assert offered(raids, picture(*CLUSTER, at={}, tick=500)) == offer


def test_she_reckons_a_part_of_it_at_each_look_and_goes_by_the_one_before_until_then():
    raids, looks = raid.Raids(), 1
    first = picture(*CLUSTER, at={}, tick=500)
    assert raids.offer(first) is None and raids.offered is None
    while raids.survey is not None:
        offer, looks = raids.offer(first), looks + 1
    # one look for the ways and one for each size, and none for bigger waves once each more slave brings much less
    assert offer and 3 <= looks < 2 + len(raid.SIZES)
    later = picture(at={}, tick=500 + raid.SURVEY)
    assert raids.offer(later) == offer and raids.survey is not None
    assert offered(raids, later) is None


def worth_of_sizes(*theirs, guards, tick):
    """{size: gold for each slave} of the waves she reckons with."""
    s = picture(*theirs, at={}, guards=guards, tick=tick)
    found, _fear = raid.Raids()._plans(s, raid.SIZES, GATHERS, {})
    return {
        size: (plan.gold - plan.lost * raid.SLAVE_COSTS) / size if plan and plan.score > 0 else 0
        for size, plan in found
    }


def test_against_many_guards_she_reckons_with_a_wave_and_not_with_six():
    worth = worth_of_sizes(*CORE, guards=WATCH, tick=LATE)
    _enemy, gold, size = offered(raid.Raids(), picture(*CORE, at={}, guards=WATCH, tick=LATE))
    assert worth[raid.SQUAD] == 0 and size > raid.SQUAD and gold == pytest.approx(worth[size])
    assert worth[size] >= raid.ENOUGH * max(worth.values())  # nearly as good as the best one
    # no smaller one does
    assert all(gold < raid.ENOUGH * max(worth.values()) for n, gold in worth.items() if n < size)


def test_she_waits_for_a_bigger_wave_when_each_of_its_men_brings_much_more():
    ten = around(10, at=(232, 190), off=20)
    worth = worth_of_sizes(*CORE, guards=ten, tick=LATE)
    assert raid.PAYS < worth[raid.SQUAD] < raid.ENOUGH * worth[12]  # six would pay, too
    assert offered(raid.Raids(), picture(*CORE, at={}, guards=ten, tick=LATE))[2] == 12


def test_a_wave_sets_off_when_as_many_wait_as_it_was_reckoned_for():
    raids = raid.Raids()
    size = offered(raids, picture(*CORE, at={}, guards=WATCH, tick=LATE))[2]
    few = everybody(GATHERS, range(1, size))
    assert decided(raids, picture(*CORE, at=few, guards=WATCH, tick=LATE + 40)) == {}
    enough = everybody(GATHERS, range(1, size + 1))
    goals = decided(raids, picture(*CORE, at=enough, guards=WATCH, tick=LATE + 80))
    assert len(goals) == size and len(set(goals.values())) > 1


def test_when_more_wait_than_a_wave_takes_the_others_stay_for_the_next_one():
    raids = raid.Raids()
    seen = picture(*CORE, at=everybody(GATHERS, range(1, 90)), guards=WATCH, tick=LATE)
    size = offered(raids, seen)[2]
    assert raid.SQUAD < size < 89
    assert sorted(raids.decide(seen)) == list(range(1, size + 1))


def test_slaves_wait_at_home_while_a_raid_does_not_pay():
    raids = raid.Raids()
    hut = picture(house(1, HUT), tick=3000)
    assert decided(raids, hut) == {} and raids.sent == [] and raids.waits(hut) == 6
    # out there they take what they find
    raids = out_there([61])
    found = raids.decide(picture(house(1, FLETCHER), at={61: (200, 189)}, tick=3000))
    assert found == {61: 1}


def test_of_each_enemy_the_nearest_houses_are_looked_at(monkeypatch):
    asked = []
    monkeypatch.setattr(
        raid, "plans", lambda _sizes, roads, *_: asked.append(set(roads)) or iter(())
    )
    monkeypatch.setattr(raid, "CANDIDATES", 3)
    many = [house(nr, HOVEL, (220 - 10 * nr, 188)) for nr in range(5)]
    his = house(900, GRANARY, (270, 230), owner=OTHER)
    raid.Raids()._plans(picture(*many, his, at={}), (6,), GATHERS, {})
    assert asked == [{4, 3, 2, 900}]


def test_a_raid_that_costs_him_little_for_each_slave_gets_no_new_ones():
    cheap = house(1, APPLES)
    assert offered(raid.Raids(), picture(cheap, at={})) is None
    assert planned(cheap, number=1).gold > 0


# --- she believes her plans as much as they have come true ---


def test_a_raid_that_brought_nothing_makes_her_believe_less_once_it_is_over():
    raids = raid.Raids()
    decided(raids, picture(*CLUSTER))
    promised = raids.sent[0][1].gold
    assert promised > 0 and raids.believed() == 1
    # as long as one of them is out it is not over
    raids.decide(picture(*CLUSTER, at={61: (180, 190)}, tick=1500))
    assert raids.believed() == 1
    raids.decide(picture(*CLUSTER, at={}, tick=1600))
    assert raids.believed() == pytest.approx(raid.TRUST / (promised + raid.TRUST))
    # counted once, and half of it after a while: then she tries it again
    raids.decide(picture(*CLUSTER, at={}, tick=1600 + raid.FORGETS))
    assert raids.promised == pytest.approx(promised / 2)
    raids.decide(picture(*CLUSTER, at={}, tick=1600 + 2 * raid.FORGETS))
    assert raids.believed() == pytest.approx(raid.TRUST / (promised / 4 + raid.TRUST))


def test_what_came_makes_her_believe_more_but_never_more_than_the_plan():
    raids, beside = out_there(), left_of(1)
    raids.decide(picture(*CLUSTER, at=beside, tick=1000))
    raids.promised = 2000.0
    raids.goals = everybody(1)
    burning = [house(one.number, one.kind, one.corner, burns=one.number == 1) for one in CLUSTER]
    raids.decide(picture(*burning, at=beside, tick=1000))
    worth = raid.WORTH[GRANARY]
    assert raids.came() == raids.brought == worth
    assert raids.believed() == pytest.approx((worth + raid.TRUST) / (2000 + raid.TRUST))
    # what came is forgotten like what was promised; the tally of the match is not
    raids.decide(picture(*burning, at={}, tick=1000 + raid.FORGETS))
    assert (raids.came(), raids.brought) == (worth, pytest.approx(worth / 2))
    raids.brought = 10 * raids.promised
    assert raids.believed() == 1


def test_after_a_load_the_tick_is_smaller_and_nothing_is_forgotten_or_grows():
    raids = raid.Raids()
    raids.decide(picture(*CLUSTER, at={}, tick=9000))
    raids.promised, raids.brought = 800.0, 100.0
    raids.decide(picture(*CLUSTER, at={}, tick=500))
    assert (raids.promised, raids.brought) == (800, 100)


def test_who_no_longer_believes_her_plans_sends_nobody_and_wants_no_new_slaves():
    fresh, burnt_child = raid.Raids(), raid.Raids()
    seen = picture(*CLUSTER)
    _enemy, gold, size = offered(fresh, seen)
    burnt_child.promised = 4 * raid.TRUST
    offer = offered(burnt_child, seen)
    assert offer is None or offer[1] < gold
    burnt_child = raid.Raids()
    burnt_child.promised = 100 * raid.TRUST
    assert offered(burnt_child, seen) is None
    assert decided(burnt_child, seen) == {} and burnt_child.waits(seen) == len(SLAVES)
    assert size == raid.SQUAD and sorted(fresh.decide(seen)) == SLAVES


def test_the_slaves_who_fall_count_against_a_raid():
    class Found:
        gold, lost = 6 * raid.PAYS + 3 * raid.SLAVE_COSTS, 3

    raids = raid.Raids()
    assert raids._pays(Found, 6)
    Found.lost = 4
    assert not raids._pays(Found, 6)


# --- what no test had noticed when it was broken on purpose (reihenweise_kaputt.py, 26.12.2026) ---


def test_the_middle_one_of_a_squad():
    assert raid.middle_of([1, 2, 3], {1: (0, 0), 2: (10, 0), 3: (12, 0)}) == 2


def test_who_stands_beside_a_house_and_who_only_stands_in_line_with_it():
    at, side = house(1), house(1).side
    x, y = at.corner
    for tile in ((x - 2, y - 2), (x + side + 1, y + side + 1)):
        assert raid.Raids._at(tile, at)
    for tile in ((x - 3, y), (x + side + 2, y), (x, y + 60), (x + 60, y)):
        assert not raid.Raids._at(tile, at)


def test_a_fire_that_jumped_from_a_house_that_is_not_hers_is_not_hers():
    raids = raid.Raids()
    first, second = house(1, burns=True), house(2, MARKET, (230, 196), burns=True)
    raids.decide(picture(first, house(2, MARKET, (230, 196)), at={}))
    raids.decide(picture(first, second, at={}, tick=600))
    assert raids.tally["spread"] == {}


def test_the_danger_is_reckoned_for_the_tick_they_come_at(monkeypatch):
    asked = []

    class Seen(raid.Fear):
        def __init__(self, scene, foes=(), fires=(), now=0, then=0, camps=()):
            asked.append((len(fires), now, then, list(camps)))
            super().__init__(scene, foes, fires, now, then, camps)

    monkeypatch.setattr(raid, "Fear", Seen)
    near, far = house(1), house(2, corner=(260, 188))
    camp = house(7, raid.CAMP, (240, 200))
    burning = house(3, corner=(230, 230), burns=True)
    offered(raid.Raids(), picture(near, far, camp, burning, tick=500, rulers={camp.owner: SNAKE}))
    first = 500 + raid.SLAVE_PACE * apart(near.corner, GATHERS)
    assert asked == [(1, 500, first, raid.camps_of(picture(camp, rulers={camp.owner: SNAKE})))]


def test_where_the_men_stand_whom_he_recruits_and_who_he_is():
    camp = house(7, raid.CAMP, (240, 200))
    assert (camp.owner, HIS != OTHER) == (HIS, True)
    s = picture(house(1), camp, rulers={HIS: SNAKE})
    # whose campground she does not see has them somewhere; and nobody has a table for a human player
    assert raid.camps_of(s) == [((240, 200), SNAKE), (None, None)]
    assert raid.camps_of(dict(s, houses=None, enemies=())) == []


def test_whose_campground_she_does_not_see_gets_more_shooters_but_no_fighters_at_a_tile():
    now, then, archer, camp = 1500, 3500, [((200, 190), ARCHER)], (190, 190)
    seen = fear(archer, now=now, then=then, camps=[(camp, SNAKE)]).at(camp)[0]
    unseen = fear(archer, now=now, then=then, camps=[(None, SNAKE)]).at(camp)[0]
    alone = fear(archer, now=now, then=now).at(camp)[0]
    more = raid.garrison.at(SNAKE, True, then) / raid.garrison.at(SNAKE, True, now)
    assert unseen == pytest.approx(more * alone) and 0 < alone < unseen < seen


def test_a_house_that_still_burns_at_a_late_look_is_counted_once():
    raids = raid.Raids()
    raids.goals = {61: 1}
    beside = everybody((THERE[0] - 1, THERE[1]), [61])
    for tick in (500, 500 + raid.FIREPROOF + 10, 500 + raid.FIREPROOF + 50):
        raids.decide(picture(house(1, burns=True), at=beside, tick=tick))
        raids.goals = {61: 1}
    assert raids.tally["lit"] == {GRANARY: 1}


def test_a_number_that_belongs_to_another_man_of_hers_now_goes_at_no_house():
    raids = raid.Raids()
    decided(raids, picture(house(1)))
    assert set(raids.goals) == set(SLAVES)
    later = picture(house(1), tick=540)
    later["army"] = {"raiders": SLAVES[1:]}  # 61 still stands there, but he is no slave
    raids.decide(later)
    assert 61 not in raids.goals


@pytest.mark.parametrize(
    ("last_seen", "burns_after", "counts"),
    [
        ((THERE[0] - 1, THERE[1]), 50, True),  # he stood at it
        (
            (THERE[0] - 6, THERE[1]),
            50,
            True,
        ),  # five ticks a tile short of it: he can have got there
        ((THERE[0] - 9, THERE[1]), 50, False),  # he cannot
        ((THERE[0] - 1, THERE[1]), 50 + raid.LIT_BY, True),
        ((THERE[0] - 1, THERE[1]), 60 + raid.LIT_BY, False),  # so late it is not his fire
    ],
)
def test_the_fire_of_a_slave_who_fell_at_his_house_is_hers(last_seen, burns_after, counts):
    # the eleventh checker's R3 (26.12.2026): 895 of 1,880 gold were counted, and she believed her raids too little
    raids = raid.Raids()
    beside = house(2, HOVEL, (THERE[0] + 5, THERE[1]))
    raids.decide(picture(house(1), beside, at={61: last_seen}, tick=1000))
    raids.goals, raids.out = {61: 1}, {61}
    raids.decide(picture(house(1), beside, at={61: last_seen}, tick=1000))
    raids.decide(picture(house(1), beside, at={}, tick=1050))  # he is gone
    burning = [house(1, burns=True), beside]
    raids.decide(picture(*burning, at={}, tick=1000 + burns_after))
    assert raids.tally["lit"] == ({GRANARY: 1} if counts else {})
    # and what his fire takes is hers, too
    both = [house(1, burns=True), house(2, HOVEL, (THERE[0] + 5, THERE[1]), burns=True)]
    raids.decide(picture(*both, at={}, tick=1040 + burns_after))
    assert raids.tally["spread"] == ({HOVEL: 1} if counts else {})
    assert raids.brought == pytest.approx(raids.came(), rel=0.02)


def test_after_a_load_no_earlier_visit_counts():
    raids = raid.Raids()
    raids.stood = {1: (5000, True)}
    raids.decide(picture(house(1, burns=True), at={}, tick=600))
    assert raids.tally["lit"] == {} and raids.stood == {}


def test_after_a_new_start_slaves_beside_his_house_go_on_with_their_raid():
    # the eleventh checker's R13 (26.12.2026): they were sent home
    beside, post = (THERE[0] - 8, THERE[1]), (KEEP[0] + 40, KEEP[1])
    raids = raid.Raids()
    assert raids.decide(picture(house(1), at=everybody(beside))) == everybody(1)
    assert raids.sent == []
    # who is nearer to her keep is a recruit on his way there, also when she sees him first
    raids = raid.Raids()
    assert raids.decide(picture(house(1), at=everybody(post))) == {} and raids.out == set()
    # and that holds for her first look only
    raids.decide(picture(house(1), at={**everybody(post), 70: beside}, tick=540))
    assert raids.out == set()


def test_who_gives_up_goes_home_for_good():
    # his house burns and there is nothing else: home, and what goes up meanwhile does not turn him round
    raids = out_there()
    raids.goals, raids.chances = everybody(1), everybody(0.5)
    burnt = house(1, burns=True)
    assert raids.decide(picture(burnt, at=left_of(50), tick=1000)) == {}
    assert raids.homeward == set(SLAVES)
    new = house(5, corner=(230, 230))
    for tick, tiles in ((1000 + raid.AGAIN, 60), (1000 + 3 * raid.AGAIN, 70)):
        assert raids.decide(picture(burnt, new, at=left_of(tiles), tick=tick)) == {}
    back = picture(burnt, new, tick=1000 + 5 * raid.AGAIN)
    assert decided(raids, back) == everybody(5) and raids.homeward == set()


@pytest.mark.parametrize("home_costs, stays", [(1000.0, True), (0.0, False)])
def test_out_of_his_castle_they_go_home_only_when_that_costs_less_than_what_is_left(
    monkeypatch, home_costs, stays
):
    # arrows fly on the way home, too; until 27.12.2026 whoever had no goal worth it left at once
    monkeypatch.setattr(raid.Raids, "_way_home", lambda *_args: home_costs)
    raids, guards = out_there(), around(5)
    raids.goals, raids.chances = everybody(1), everybody(0.5)
    burnt, hut = house(1, burns=True), house(2, HUT, (222, 176))
    told = raids.decide(picture(burnt, hut, at=left_of(1), guards=guards, tick=LATE))
    assert told == (everybody(2) if stays else {})
    assert raids.homeward == (set() if stays else set(SLAVES))


def test_the_way_home_costs_those_who_are_hit_on_it():
    raids, start = raid.Raids(), (229, 189)
    quiet, shot_at = (
        raids._way_home(picture(guards=his), fear(his), start, 6) for his in ((), around(2))
    )
    assert quiet == 0.0 < shot_at < 6 * (raid.SLAVE_COSTS + raid.LIFE)
    # far from every shooter it costs nothing
    assert raids._way_home(picture(guards=around(2)), fear(around(2)), (140, 195), 6) == 0.0


def test_a_fire_beside_hers_has_jumped_unless_she_saw_a_slave_at_the_house():
    beside = (230, 196)
    for last_seen, lit, spread in (
        ((229, 189), {GRANARY: 1}, {MARKET: 1}),  # he fell on his way from the one to the other
        ((229, 197), {GRANARY: 1, MARKET: 1}, {}),  # he had come to it
    ):
        raids = out_there([61, 62])
        raids.goals, raids.chances = {61: 1, 62: 2}, {61: 0.5, 62: 0.5}
        both = {61: (229, 189), 62: last_seen}
        raids.decide(picture(house(1), house(2, MARKET, beside), at=both, tick=1000))
        burns = house(1, burns=True)
        raids.decide(picture(burns, house(2, MARKET, beside), at={62: last_seen}, tick=1020))
        raids.decide(picture(burns, house(2, MARKET, beside, burns=True), at={}, tick=1080))
        assert (raids.tally["lit"], raids.tally["spread"]) == (lit, spread)


def test_without_the_map_of_ways_everybody_goes_on_with_what_he_was_told():
    raids = out_there()
    s = picture(*CLUSTER, at=left_of(60), guards=GUARDS, tick=1000)
    before = raids.orders(s)
    blind = raids.orders(dict(picture(*CLUSTER, at=left_of(60), tick=1040), scene=None))
    assert blind == before and sorted(before) == SLAVES
    # and nobody sets off
    raids = raid.Raids()
    offered(raids, picture(*CLUSTER))
    assert raids.orders(dict(picture(*CLUSTER, tick=540), scene=None)) == {}


def test_who_has_waited_long_goes_on_a_raid_that_is_not_worth_recruiting_for_but_brings_something():
    # 29.12.2026: six stood at her keep for 7,600 ticks, for no raid brought PAYS for each of them
    def sets_off(gain, ticks):
        raids = raid.Raids()
        raids._gain = lambda _found: gain
        for tick in (500, 500 + ticks):
            goals = decided(raids, picture(*CLUSTER, tick=tick))
        return bool(goals)

    little = raid.PAYS * len(SLAVES) - 1
    assert sets_off(raid.PAYS * len(SLAVES), raid.AGAIN)
    assert not sets_off(little, raid.PATIENCE - 1)
    assert sets_off(little, raid.PATIENCE)
    assert not sets_off(0, raid.PATIENCE), "for nothing nobody goes"


def test_fear_meet_returns_zero_on_empty_road_without_index_error():
    """Wave 4 Astra P1: Fear.meet() must return 0 cleanly when road or road[0] is empty."""
    danger = fear(around(2))
    assert danger.meet(([], [])) == 0
    assert danger.meet(([],)) == 0
    assert danger.meet(()) == 0
    assert danger.meet(None) == 0


def test_wave_handles_shorter_branch_route_and_empty_steps_without_index_error():
    """Wave 6.2 Astra P1 (live v8c tick 5,518 `raid.py:600` IndexError):
    When `first`'s road is longer than `PARTING` so `begin = len(tiles) - 1 - PARTING > 0`,
    a nearby `other` road that ends at or before `begin` makes `way[begin:] == []`.
    `Wave` and `Wave._steps` MUST handle empty route slices cleanly without `IndexError`."""
    # Construct a main road of length PARTING + 35 (so begin = 34)
    total = raid.PARTING + 35
    main_tiles = [(150 + n, 190) for n in range(total)]
    main_when = [PACE * n for n in range(total)]

    # 1. Shorter branch that parts at tile 25 and reaches house 2 at length 30 <= begin (34)
    short_branch = [*main_tiles[:25], *((175, 190 + k) for k in range(1, 6))]
    short_branch_when = [PACE * n for n in range(len(short_branch))]
    # 2. Exact prefix ending at length 20 <= begin (34)
    short_prefix = main_tiles[:20]
    short_prefix_when = [PACE * n for n in range(len(short_prefix))]
    # 3. Degenerate empty road
    empty_other = ([], [])

    all_tiles = {*main_tiles, *short_branch, *short_prefix}
    field = Field({7: ((175, 200), all_tiles)})
    field.falls = {**dict.fromkeys(map(ways.cell, all_tiles), 0), **field.falls}

    wave = raid.Wave(
        field,
        1,
        (main_tiles, main_when),
        {
            2: (short_branch, short_branch_when),
            3: (short_prefix, short_prefix_when),
            4: empty_other,
        },
    )
    assert wave._steps([]) == []
    assert 1 in wave.parts and 2 in wave.parts and 3 in wave.parts and 4 not in wave.parts
    # Branch 2 and prefix 3 MUST still carry non-empty lighting/branch steps (not silently 0)
    assert len(wave.parts[2][1]) > 0
    assert len(wave.parts[3][1]) > 0
    # aims() and more() complete cleanly across all houses including empty men
    assert wave.aims({}, {}) == []
    hits = fallen(wave, {1: 4, 2: 2, 3: 2})
    assert all(h >= 0 for h in hits.values())
    more_losses = wave.more(8, 2, 0, [], [1, 2, 4])
    assert len(more_losses) == 3 and all(val >= 0 for val in more_losses)
    # Empty main road also never raises IndexError
    empty_wave = raid.Wave(field, 1, ([], []), {})
    assert empty_wave.main == [] and empty_wave.alive[1] == 1.0
