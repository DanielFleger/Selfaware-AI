"""SamurAI's strikes (ai/brain/strike.py): how many assassins go, where they gather, the waves in which they go in, and whom
they fight - on a meadow made by hand, with the lines of sight and the ways of ai/brain/cover.py, without the game."""

import pytest
from open_ground import Ground, cover, load

strike = load("strike")
raid, battle, march, apart = strike.raid, strike.battle, strike.march, strike.apart

MEADOW = Ground((150, 140), (279, 269))
ME, HIS, OTHER = 2, 4, 5
HOME, KEEP, FAR = (160, 200), (250, 200), (160, 262)
LORD_AT = (252, 202)
ARCHER, SPEARMAN, SLINGER, LORD, ASSASSIN = 22, 24, 72, 55, 73
HOVEL, HUT, GRANARY, MARKET, FARM, POST, BARRACKS = 1, 3, 19, 26, 32, 8, 9
LATE = 20000
ONE_ARCHER = {500: (ARCHER, (250, 204))}
OUT = (215, 200)  # out of sight of his lord and of everybody around him, 35 tiles from the keep


def house(number, kind, at, owner=HIS, burns=False, health=0):
    return raid.House(number, owner, kind, at, burns, health)


CASTLE = [
    house(1, GRANARY, (242, 214)),
    house(2, MARKET, (260, 188)),
    house(3, POST, (262, 212)),
    house(4, HOVEL, (238, 186)),
    house(6, GRANARY, (268, 198)),
    house(7, raid.CAMP, (250, 208)),
]


def picture(men=(), foes=(), houses=CASTLE, tick=LATE, lord=LORD_AT, **more):
    """What strike.py takes of her picture. `men`: {unit: tile} of her assassins, or their numbers when all of them stand
    at her keep; `foes`: {unit: (type, tile)} of the enemy's fighters."""
    at, foes = men if isinstance(men, dict) else dict.fromkeys(men, HOME), dict(foes)
    s = {
        "me": ME,
        "tick": tick,
        "home": HOME,
        "keeps": {ME: HOME, HIS: KEEP, OTHER: FAR},
        "enemies": [HIS],
        "positions": dict(at),
        "kinds": dict.fromkeys(at, ASSASSIN),
        "army": {"melee": sorted(at), "ranged": [], "raiders": []},
        "idle": [],
        "threats": {},
        "approaching": {HIS: 0},
        "hostile": {nr: tile for nr, (_kind, tile) in foes.items()},
        "hostile_kinds": {nr: kind for nr, (kind, _tile) in foes.items()},
        "lord_tiles": {HIS: lord} if lord else {},
        "houses": {h.number: h for h in houses},
        "unreachable": {},
    }
    s = dict(s, **more)
    s.setdefault("scene", MEADOW.looks(s))
    return s


def ring(number, tile, first=101):
    """So many men on one tile: {unit: tile}."""
    return {first + n: tile for n in range(number)}


def squad_at_work(men, enemy=HIS):
    """Her strikes with these assassins gathered at his castle, and nothing given out yet."""
    strikes = strike.Strikes()
    strikes.begun = True
    strikes.squads = [strike.Squad(sorted(men), enemy, [OUT], LATE - 100, inside=True)]
    return strikes


def on_the_way(men, route=(OUT,), tick=LATE - 100):
    strikes = strike.Strikes()
    strikes.begun = True
    strikes.squads = [strike.Squad(sorted(men), HIS, route, tick, far=60)]
    return strikes


def told(orders):
    """{(verb, what): how many} of the orders."""
    return {(verb, what): len(units) for units, verb, what, _why, _enemy in orders}


def why(orders):
    """{reason: how many} of the orders."""
    found = {}
    for units, _verb, _what, reason, _enemy in orders:
        found[reason] = found.get(reason, 0) + len(units)
    return found


def at_houses(strikes):
    """{house: how many} of the goals."""
    found = {}
    for what, number in strikes.goal.values():
        if what == "house":
            found[number] = found.get(number, 0) + 1
    return found


def play(strikes, men, until, tick=LATE, step=32, **more):
    """The strike goes on: every man walks the game's own way to where he is sent, a tile in 16 ticks, and strikes when he is
    told to. Returns the last orders. `men` is changed: {unit: tile}; `more` is for picture(). `until(orders)` ends it."""
    houses = {h.number: h for h in more.pop("houses", CASTLE)}
    left, busy = {nr: strike.HITPOINTS.get(h.kind, 9999) for nr, h in houses.items()}, set(men)
    for now in range(tick, tick + 6000, step):
        idle = [nr for nr in men if nr not in busy]
        s = picture(men, houses=houses.values(), tick=now, idle=idle, **more)
        orders = strikes.decide(s)
        play.tick, play.houses, play.scene = now, houses, s["scene"]()
        if until(orders):
            return orders
        busy = set()
        for units, verb, what, *_ in orders:
            for nr in units:
                here, goal = men[nr], what
                if verb == "raze":
                    if strike.off(here, houses[what]) <= 1:
                        left[what] -= strike.BLOW * step / strike.ROUND
                        busy.add(nr)
                        continue
                    goal = march.beside(here, houses[what])
                if here != goal:
                    tiles = MEADOW.lines.map.way(ASSASSIN, here, goal).tiles
                    men[nr] = tiles[min(step // strike.PACE, len(tiles) - 1)]
                    busy.add(nr)
        for number in [number for number, health in left.items() if health <= 0]:
            del left[number], houses[number]
    raise AssertionError("it never came to that")


# --- how many ---


@pytest.mark.parametrize("houses, men", [(9, 6), (13, 7), (24, 12), (79, 40), (120, 40)])
def test_a_strike_takes_a_man_for_every_second_house(houses, men):
    his = [house(n, MARKET, (240, 200)) for n in range(1, houses + 1)]

    assert strike.Strikes().offer(picture(houses=his)) == (HIS, men)


def test_a_castle_that_is_worth_less_than_the_strike_is_left_alone():
    poor = [house(1, GRANARY, (242, 214))]  # 250 gold against six men who cost 360
    assert strike.Strikes().offer(picture(houses=poor)) is None
    assert strike.Strikes().offer(picture(houses=[*poor, house(2, POST, (262, 212))])) is not None
    # what burns already and the campground do not count
    burning = [*poor, house(2, POST, (262, 212), burns=True), house(3, raid.CAMP, (250, 208))]
    assert strike.Strikes().offer(picture(houses=burning)) is None


def test_the_nearest_enemy_first_and_the_next_one_when_enough_are_out_against_him():
    theirs = [house(20 + n, GRANARY, (160 + 10 * n, 255), owner=OTHER) for n in range(3)]
    s = picture(houses=[*CASTLE, *theirs], enemies=[HIS, OTHER])
    size = strike.Strikes().offer(s)[1]
    assert strike.Strikes().offer(s)[0] == OTHER, "62 tiles from her keep, the other one 90"
    # another place of hers has as many out against him: now the farther one
    assert strike.Strikes().offer(dict(s, struck={OTHER: size})) == (HIS, strike.SMALLEST)
    # two of them fell since: she sends no fewer than the smallest strike after them
    few = dict(s, struck={HIS: size - 2}, enemies=[HIS])
    assert strike.Strikes().offer(few) == (HIS, strike.SMALLEST)
    assert strike.Strikes().offer(dict(s, struck={HIS: 40, OTHER: 40})) is None
    # the one nobody is out against comes first, and one without a keep is none
    assert strike.Strikes().offer(dict(s, struck={OTHER: 2}))[0] == HIS
    assert strike.Strikes().offer(picture(enemies=[9, HIS]))[0] == HIS


def test_her_own_squads_and_those_of_her_allies_at_an_enemy_count_together():
    many = [house(n, MARKET, (240, 200)) for n in range(1, 41)]
    strikes = strike.Strikes()
    assert strikes.size(picture(houses=many), HIS) == 20
    strikes.squads = [strike.Squad(range(6), HIS, [OUT], LATE)]
    for theirs, offer in ((0, (HIS, 14)), (13, (HIS, strike.SMALLEST)), (14, None)):
        strikes.offered = None
        assert strikes.offer(picture(houses=many, struck={HIS: theirs})) == offer


def test_the_reckoning_of_a_strike_holds_for_a_while():
    strikes = strike.Strikes()
    first = strikes.offer(picture())
    many = [house(n, MARKET, (240, 200)) for n in range(1, 41)]
    assert strikes.offer(picture(houses=many, tick=LATE + strike.SURVEY - 1)) == first
    assert strikes.offer(picture(houses=many, tick=LATE + strike.SURVEY)) == (HIS, 20)


def test_without_the_list_of_buildings_there_is_no_strike():
    assert strike.Strikes().offer(dict(picture(), houses=None)) is None


# --- setting off ---


def test_they_set_off_together_when_they_are_enough():
    strikes = strike.Strikes()
    assert strikes.decide(picture(range(101, 106))) == []  # five of six
    assert strikes.out == set() and strikes.waits(picture(range(101, 106))) == list(range(101, 106))
    ((units, verb, tile, reason, enemy),) = strikes.decide(picture(range(101, 107)))
    assert (units, verb, reason, enemy) == (list(range(101, 107)), "move", "strike_gathers", HIS)
    assert strikes.out == set(range(101, 107)) and strikes.struck() == {HIS: 6}
    assert [squad.units for squad in strikes.sent] == [units] and strikes.tally["sent"] == 6
    assert tile == strikes.squads[0].route[0]
    assert strikes.decide(picture(range(101, 107), tick=LATE + 30)) and strikes.sent == []


@pytest.mark.parametrize(
    "more",
    [
        {"threats": {ME: [{"nr": 9}]}},
        {"approaching": {HIS: 3}},
        {"approaching": {HIS: 0, OTHER: 3}},
    ],
)
def test_nobody_sets_off_while_an_enemy_is_at_her_keep_or_comes_at_it(more):
    strikes = strike.Strikes()
    assert strikes.decide(picture(range(101, 107), **more)) == []
    assert strikes.decide(picture(range(101, 107), tick=LATE + 30))


def test_when_nobody_joins_them_for_a_month_they_go_with_what_they_are():
    strikes, many = strike.Strikes(), [house(n, MARKET, (240, 200)) for n in range(1, 41)]
    just_before = LATE + strike.WAIT - 1
    for men, tick in ((8, LATE), (8, just_before), (9, just_before + 1)):  # one more: anew
        assert strikes.decide(picture(range(101, 101 + men), houses=many, tick=tick)) == []
    then = just_before + 1 + strike.WAIT
    assert strikes.decide(picture(range(101, 110), houses=many, tick=then))
    # fewer than the smallest strike stay
    few = strike.Strikes()
    few.decide(picture(range(101, 106)))
    assert few.decide(picture(range(101, 106), tick=LATE + 5 * strike.WAIT)) == []


def test_men_who_are_not_at_her_keep_yet_are_waited_for():
    far, near = (HOME[0] + strike.JOIN + 1, HOME[1]), (HOME[0] + strike.JOIN, HOME[1])
    assert strike.Strikes().decide(picture(ring(5, HOME) | ring(1, far, first=200))) == []
    assert strike.Strikes().decide(picture(ring(5, HOME) | ring(1, near, first=200)))


def test_only_her_assassins_go_on_a_strike():
    s = picture(range(101, 113))
    s["kinds"].update(dict.fromkeys(range(107, 113), 75))  # her swordsmen stay
    strikes = strike.Strikes()
    assert strikes.waits(s) == list(range(101, 107))
    ((units, *_rest),) = strikes.decide(s)
    assert units == list(range(101, 107))


def test_who_is_out_against_him_already_counts():
    strikes = strike.Strikes()
    strikes.decide(picture(range(101, 107)))
    # six are on their way and six are enough: the next six wait, and she reckons anew right after a strike set off
    men = ring(6, (180, 200)) | ring(6, HOME, first=201)
    strikes.decide(picture(men, tick=LATE + 30))
    assert strikes.sent == [] and strikes.waits(picture(men)) == list(range(201, 207))


# --- the way there ---


def test_they_gather_at_the_last_tile_out_of_sight():
    s = picture(range(101, 107), foes={500: (ARCHER, (240, 200))})
    route, far = strike.Strikes()._route(s, list(range(101, 107)), HIS)
    scene, gather = s["scene"](), route[-1]
    assert all(scene.hidden(tile) for tile in route)
    # the archer sees them from 26 tiles on, before his lord does
    assert cover.distance(abs(gather[0] - 240), abs(gather[1] - 200)) < 28
    assert apart(HOME, gather) <= far <= 1.2 * apart(HOME, gather)
    steps = [apart(a, b) for a, b in zip([HOME, *route], route, strict=False)]
    assert max(steps) <= cover.STAGE


def test_with_nothing_to_tear_down_they_stay_where_they_are():
    s = picture(range(101, 107), houses=())
    assert strike.Strikes()._route(s, list(range(101, 107)), HIS) == ([HOME], 0)


def test_when_no_way_leads_to_his_houses_they_come_as_near_as_they_can():
    s = picture(range(101, 107), foes={500: (ARCHER, (240, 200))})
    s["scene"]().march = lambda *_a: None
    gather = strike.Strikes()._route(s, list(range(101, 107)), HIS)[0][-1]
    assert s["scene"]().hidden(gather) and apart(gather, KEEP) <= 38


def test_a_house_nobody_gets_at_is_none_they_go_to(monkeypatch):
    sides, walled = cover.sides, []
    monkeypatch.setattr(
        cover, "sides", lambda h, *ground: [] if h.number in walled else sides(h, *ground)
    )
    for shut, reach in (([4], 28), ([h.number for h in CASTLE], 0)):  # his hovel; all of them
        walled[:] = shut
        s = picture(range(101, 107), foes={500: (ARCHER, (240, 200))})
        gather = strike.Strikes()._route(s, list(range(101, 107)), HIS)[0][-1]
        assert s["scene"]().hidden(gather) and apart(gather, KEEP) > reach
        # and before his castle nobody gets it for a goal
        men = ring(6, OUT)
        strikes = squad_at_work(men)
        strikes.decide(picture(men))
        assert not set(at_houses(strikes)) & set(shut)
        strikes = one_is_done({101: (241, 189), 102: (241, 215)}, CASTLE)
        strikes.decide(picture({101: (241, 189), 102: (241, 215)}))
        assert strikes.goal[101][1] not in shut


def test_they_go_around_the_eyes_of_who_stands_far_from_his_castle():
    """An archer of another castle beside their way: they keep out of his sight, though the straight way is shorter."""
    archer = {500: (ARCHER, (183, 215))}
    s = picture(range(101, 107), foes=archer)
    scene, goal = s["scene"](), [(241, 200)]
    assert apart(archer[500][1], KEEP) > cover.HIS_EYES and scene.hidden(HOME)
    straight = picture(range(101, 107))["scene"]().march(HOME, goal, KEEP)
    around = scene.march(HOME, goal, KEEP)
    near = [tile for tile in around if tile[0] < 210]
    assert any(not scene.hidden(tile) for tile in straight if tile[0] < 210)
    assert all(scene.hidden(tile) for tile in near) and len(around) >= len(straight)
    route, _far = strike.Strikes()._route(s, list(range(101, 107)), HIS)
    assert all(scene.hidden(tile) for tile in route) and route[-1][0] > 210


def test_who_starts_before_somebodys_eyes_stops_before_the_next_ones():
    class Scene:
        def __init__(self, eyes):
            self.eyes = eyes

        def hidden(self, tile):
            return tile[0] not in self.eyes

    way = [(x, 0) for x in range(10)]
    for eyes, at in (({0, 1, 7, 8}, 6), ({7, 8, 9}, 6), ({0, 1}, 9), ((), 9), (range(10), 0)):
        assert strike.Strikes._unseen(Scene(eyes), way) == at


def test_they_go_from_station_to_station():
    strikes = on_the_way(range(101, 104), route=[(200, 200), (200, 220), (240, 220)])
    men = {101: (170, 200), 102: (200 - strike.THERE, 200), 103: (200, 210)}
    orders = strikes.decide(picture(men))
    assert {tile: units for units, _verb, tile, _why, _enemy in orders} == {
        (200, 200): [101],
        (200, 220): [102],
        (240, 220): [103],
    }


def test_when_the_looks_lie_farther_apart_they_hear_earlier_where_to_go_on_to():
    """Daniel plays at more than twice the speed of the trials: until the next look a man walks so much farther."""
    his, men = house(1, GRANARY, (242, 214)), {101: (230, 216)}
    for gap, on in ((30, 4), (90, 7), (150, 11), (900, strike.AHEAD_AT_MOST)):
        strikes = squad_at_work(men)
        strikes.decide(picture(men, houses=(), tick=LATE - gap))
        strikes.decide(picture(men, houses=(), tick=LATE))
        strikes.goal, strikes.house = {101: ("house", 1)}, {1: his}
        for off, stations in ((on, 1), (on + 1, 2)):
            strikes.path = {101: [(230 + off, 216), (241, 216)]}
            strikes._step(picture(men, houses=[his]), 101)
            assert len(strikes.path[101]) == stations, (gap, off)


def test_they_wait_for_each_other_before_his_castle():
    near, far = (OUT[0] - strike.THERE, 200), (180, 200)
    strikes = on_the_way(range(101, 111))
    men = ring(7, near) | ring(3, far, first=108)
    assert why(strikes.decide(picture(men))) == {"strike_gathers": 10}
    assert not strikes.squads[0].inside
    men = ring(8, near) | ring(2, far, first=109)
    strikes.decide(picture(men, tick=LATE + 30))
    assert strikes.squads[0].inside
    # the ones who are late are waited for a month, and then no more
    slow, men = on_the_way(range(101, 111)), ring(1, near) | ring(9, far, first=102)
    for later, inside in ((0, False), (strike.WAIT - 1, False), (strike.WAIT, True)):
        slow.decide(picture(men, tick=LATE + later))
        assert slow.squads[0].inside is inside, later


def test_a_squad_that_never_comes_nearer_begins_all_the_same():
    lost, men = on_the_way(range(101, 107), tick=LATE), ring(6, (180, 200))
    # every month they look for another way, but the first clock runs on
    for begun in range(LATE, LATE + 6 * strike.PLANS, 40):
        lost.decide(picture(men, tick=begun))
        if lost.squads[0].inside:
            break
    squad = lost.squads[0]
    late = squad.sent + 2 * squad.far * strike.WALK + strike.WAIT
    assert squad.sent == LATE and begun > LATE + strike.PLANS and late <= begun < late + 40


def test_they_choose_their_way_anew_only_while_all_of_them_are_far_from_him():
    for gap, anew in ((strike.NEARLY, False), (strike.NEARLY + 1, True)):
        men = ring(5, HOME) | {200: (OUT[0] - gap, 200)}
        strikes = on_the_way(men, tick=LATE - strike.PLANS)
        strikes.decide(picture(men))
        assert (strikes.squads[0].planned == LATE) is anew, gap
    # and once in a while only
    strikes = on_the_way(men, tick=LATE - strike.PLANS + 1)
    strikes.decide(picture(men))
    assert strikes.squads[0].planned < LATE
    # when the way left is shorter than the one they had, the time they may take begins anew
    for far, sent in ((5000, LATE), (10, LATE - strike.PLANS)):
        strikes = on_the_way(men, tick=LATE - strike.PLANS)
        strikes.squads[0].far = far
        strikes.decide(picture(men))
        assert strikes.squads[0].sent == sent and strikes.squads[0].far <= far


def test_most_of_them_keep_on_while_some_tear_down_what_lies_beside_the_way():
    farms = [house(30 + n, FARM, (175 + 11 * n, 204)) for n in range(3)]
    men = {101 + n: (170 + 3 * n, 202) for n in range(10)}
    strikes = on_the_way(men)
    orders = strikes.decide(picture(men, houses=farms))
    assert sum(at_houses(strikes).values()) == 2, "a fifth of them at most"
    assert why(orders)["strike_gathers"] == 8


def test_on_their_way_they_leave_alone_what_somebody_sees():
    men, hut = ring(10, (195, 200)), house(30, HUT, (206, 200))
    alone = on_the_way(men)
    alone.decide(picture(men, houses=[hut]))
    assert at_houses(alone) == {30: 1}
    watched = on_the_way(men)
    watched.decide(picture(men, houses=[hut], foes={500: (SPEARMAN, (226, 200))}))
    assert at_houses(watched) == {}
    # one side of it out of sight is enough
    half = on_the_way(men)
    s = picture(men, houses=[hut])
    scene, west = s["scene"](), [(205, 200), (205, 201), (205, 202)]
    scene.level[:] = bytes(len(scene.level))
    for _, tile in scene.sides(hut):
        scene.level[cover.ways.cell(tile)] = tile not in west
    half.decide(s)
    ((man, goal),) = half.goal.items()
    assert goal == ("house", 30) and half.tiles[man][-1] in west


def test_who_is_far_from_a_house_beside_the_way_does_not_go_back_to_it():
    hut = house(30, HUT, (206, 200))
    # the one who is near has an enemy to meet, the others are 25 tiles on
    men = {101: (200, 200)} | ring(9, (231, 200), first=110)
    strikes = on_the_way(men, route=[(262, 200)])
    s = picture(men, houses=[hut], foes=comes(3, at=(200, 200)), lord=None, enemies=[HIS])
    strikes.decide(s)
    assert strikes.goal == {101: ("foe", 500)}


def test_a_house_somebody_is_at_already_is_none_of_a_wave():
    men, hut = ring(10, (205, 200)), house(30, HUT, (216, 200))
    strikes = on_the_way(men)
    strikes.decide(picture(men, houses=[hut]))
    assert strikes.squads[0].inside and at_houses(strikes) == {30: 1}


def test_who_is_at_work_beside_the_way_has_not_gathered():
    men = ring(7, OUT) | {110: (215, 204)} | ring(2, (180, 200), first=120)
    strikes, farm = on_the_way(men), house(5, FARM, (216, 205))
    strikes.goal, strikes.path = {110: ("house", 5)}, {110: [(215, 206)]}
    strikes.house, strikes.tiles, strikes.back = {5: farm}, {110: [(215, 206)]}, {110: []}
    strikes.decide(picture(men, houses=[*CASTLE, farm]))
    assert not strikes.squads[0].inside, "seven of ten stand there"


# --- a wave ---


def test_each_of_them_gets_a_house_of_his_own_and_sneaks_to_his_last_tile_out_of_sight():
    men = ring(5, OUT)
    strikes = squad_at_work(men)
    s = picture(men, foes=ONE_ARCHER)
    orders = strikes.decide(s)
    assert at_houses(strikes) == {1: 1, 2: 1, 3: 1, 4: 1, 6: 1}
    assert {verb for _u, verb, *_rest in orders} == {"move"}
    assert set(why(orders)) <= {"strike_covers", "strike_waits"}
    scene = s["scene"]()
    assert all(scene.hidden(tile) for nr in men for tile in strikes.path[nr])
    assert all(not scene.hidden(strikes.entry[nr][0][0]) for nr in men)
    assert strikes.squads[0].wave == "gathers"
    # in from there, and out again the way he came
    for nr in men:
        assert strikes.tiles[nr][0] == strikes.path[nr][-1] == strikes.back[nr][-1]
        assert strike.off(strikes.tiles[nr][-1], strikes.house[strikes.goal[nr][1]]) == 1
        assert strikes.back[nr] == strikes.tiles[nr][::-1]
    ((enemy, going, count, gain),) = strikes.waves
    assert (enemy, going, count) == (HIS, sorted(men), {1: 1, 2: 1, 3: 1, 4: 1, 6: 1})
    assert 0 < gain <= sum(h.worth for h in CASTLE if h.kind != raid.CAMP)


def test_of_a_wave_everybody_goes_to_the_tile_nearest_to_him():
    north, south = house(4, HOVEL, (238, 176)), house(5, HOVEL, (238, 222))
    # the higher number stands in the north
    men = {101: (214, 212), 102: (214, 188)}
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=[north, south]))
    assert strikes.goal == {101: ("house", 5), 102: ("house", 4)}


@pytest.mark.parametrize("near, far", [(4, 5), (5, 4)])
def test_the_nearer_man_takes_the_longer_way(near, far):
    # the last of them is at his house as early as can be
    men, huts = {101: (215, 200), 102: (190, 200)}, {near: (225, 199), far: (245, 199)}
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=[house(n, HUT, at) for n, at in huts.items()], lord=None))
    assert strikes.goal == {101: ("house", far), 102: ("house", near)}


def test_who_fights_when_a_wave_is_thought_of_is_none_of_it():
    men = ring(1, (OUT[0], OUT[1] - 30)) | ring(5, OUT, first=110)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=comes(3, at=men[101], kind=ARCHER)))
    assert strikes.goal[101] == ("foe", 500) and sum(at_houses(strikes).values()) == 5
    # and when all of them do there is none
    alone = squad_at_work([101])
    alone.decide(picture({101: men[101]}, foes=comes(3, at=men[101], kind=ARCHER)))
    assert alone.goal == {101: ("foe", 500)} and alone.squads[0].wave is None


def test_who_waits_far_from_his_keep_goes_in_all_the_same():
    far = (KEEP[0] - strike.FIELD_ROUND - 12, 200)
    men = ring(3, far)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    assert sum(at_houses(strikes).values()) == 3


def test_who_stands_at_his_tile_already_stays_there_and_a_house_out_of_sight_needs_no_dash():
    men = ring(1, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    at = strikes.path[101][-1]
    there = squad_at_work([101])
    orders = there.decide(picture({101: at}))
    assert there.path[101] == [at] and why(orders) == {"strike_waits": 1}
    # nobody sees this hut: he waits beside it and strikes
    men, hut = ring(1, OUT), house(9, HUT, (224, 160))
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=[hut]))
    beside = strikes.path[101][-1]
    assert strikes.entry[101][:2] == [[beside], 1] and strike.off(beside, hut) == 1


def test_a_wave_whose_men_all_have_to_fight_is_over():
    men = ring(2, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    assert strikes.squads[0].wave == "gathers"
    strikes.decide(picture(men, foes=comes(3), tick=LATE + 30))
    assert set(strikes.goal.values()) == {("foe", 500)} and strikes.squads[0].wave is None


def test_a_wave_for_which_nobody_waits_any_more_has_begun():
    # who should have waited is dead
    strikes = squad_at_work([101])
    strikes.squads[0].wave = "gathers"
    strikes._begin(picture([101]), strikes.squads[0])
    assert strikes.squads[0].wave == "works"


def test_when_a_wave_is_done_they_think_of_the_next_one_before_they_leave():
    """Houses are left here, and there are others at the next castle."""
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.squads[0].wave, strikes.rests = "works", dict.fromkeys(men, LATE)  # all are done
    for later, wave in ((0, None), (strike.RESTS - 1, None), (strike.RESTS, "gathers")):
        s = picture(men, houses=[*CASTLE, *THEIRS], enemies=[HIS, OTHER], tick=LATE + later)
        orders = strikes.decide(s)
        assert strikes.squads[0].wave == wave and len(strikes.squads) == 1, later
        assert "strike_holds" not in why(orders)


def test_who_has_gathered_before_somebodys_eyes_goes_out_of_sight_first():
    seen = (240, 206)
    men = ring(5, seen)
    strikes = on_the_way(men, route=[seen], tick=LATE - 2 * strike.WAIT)
    orders = strikes.decide(picture(men))
    assert strikes.squads[0].inside and strikes.squads[0].wave is None
    assert why(orders) == {"strike_leaves": 5}


def test_nobody_goes_in_before_the_others_are_there():
    men = ring(5, OUT)
    strikes = squad_at_work(men)
    play(strikes, men, lambda _o: strikes.squads[0].wave == "works", foes=ONE_ARCHER)
    # who is no entry any more has gone on from there
    ready = [
        nr
        for nr in men
        if nr not in strikes.entry or apart(men[nr], strikes.path[nr][-1]) <= strike.AHEAD
    ]
    assert len(ready) >= march.TOGETHER * len(men) and strikes.razes == set()


def test_all_of_them_come_to_their_houses_at_the_same_time():
    men = ring(5, OUT)
    strikes, came = squad_at_work(men), {}

    def seen(_orders):
        came.update({nr: play.tick for nr in strikes.razes if nr not in came})
        return len(came) == 5

    play(strikes, men, seen, foes=ONE_ARCHER)
    assert max(came.values()) - min(came.values()) <= strike.ROUND, came


def test_the_whole_castle_falls_and_then_they_are_out_of_sight_again():
    men = ring(5, OUT)
    strikes = squad_at_work(men)

    def out(_orders):
        return len(play.houses) == 1 and all(map(play.scene.hidden, men.values()))

    orders = play(strikes, men, out, foes=ONE_ARCHER)
    assert strikes.tally["razed"] == {GRANARY: 2, MARKET: 1, POST: 1, HOVEL: 1}
    assert set(why(orders)) == {"strike_holds"} and strikes.tally["lost"] == 0


def test_when_somebody_shoots_at_one_who_waits_they_go_in_at_once():
    men = ring(5, OUT)
    strikes, foes = squad_at_work(men), ONE_ARCHER
    strikes.decide(picture(men, foes=foes))
    first = min(men, key=lambda nr: apart(men[nr], strikes.path[nr][-1]))
    men[first] = strikes.path[first][-1]
    strikes.decide(picture(men, foes=foes, tick=LATE + 30))
    assert strikes.squads[0].wave == "gathers", "one of five is there"
    near = {**foes, 501: (ARCHER, (men[first][0] + 15, men[first][1]))}
    strikes.decide(picture(men, foes=near, tick=LATE + 60))
    assert strikes.squads[0].wave == "works"


def test_who_is_told_to_go_in_while_he_is_on_his_way_to_his_tile_goes_there_first():
    men = ring(1, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=ONE_ARCHER))
    at, dash = strikes.path[101][-1], strikes.entry[101][0]
    strikes.entry[101][2], strikes.path[101] = LATE, [at]
    here = (at[0] - strike.AHEAD - 1, at[1])
    assert strikes._step(picture({101: here}), 101) == ("move", at, "strike_covers")
    # before it is his turn he waits there
    near = (at[0] - strike.AHEAD, at[1])
    waits = strikes._step(picture({101: near}, tick=LATE - 1), 101)
    assert waits == ("move", at, "strike_waits")
    assert strikes._step(picture({101: near}), 101) == ("move", dash[0], "strike_covers")
    assert strikes.entry == {}


def test_who_is_out_of_sight_holds_when_nothing_is_worth_it_any_more_and_waits_otherwise():
    strikes = squad_at_work([101])
    strikes.goal, strikes.path = {101: ("out", OUT)}, {101: [OUT]}
    for over, reason in ((False, "strike_waits"), (True, "strike_holds")):
        assert strikes._step(picture({101: OUT}), 101, over) == ("move", OUT, reason)
    far = (OUT[0] - strike.THERE - 1, OUT[1])
    assert strikes._step(picture({101: far}), 101) == ("move", OUT, "strike_leaves")


def test_who_strikes_at_a_house_stays_at_it():
    # the others push him a tile or two aside: he is not told to walk again
    strikes = at_work({101: BESIDE}, 1)
    aside = picture({101: (BESIDE[0] - 5, BESIDE[1])})
    assert strikes._step(aside, 101) == ("raze", 1, "strike_house")
    strikes.razes = set()
    assert strikes._step(aside, 101) == ("move", BESIDE, "strike_covers")
    # and who stands idle two tiles from the tile that was chosen for him strikes from there
    strikes.path[101], stopped = [(BESIDE[0], BESIDE[1] - 2)], {101: (BESIDE[0] - 2, BESIDE[1])}
    assert strikes._step(picture(stopped), 101)[0] == "move"
    assert strikes._step(picture(stopped, idle=[101]), 101)[0] == "raze"


def test_whoever_does_not_come_to_his_tile_is_not_waited_for_for_ever():
    men = ring(5, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    squad = strikes.squads[0]
    walks = strike.PACE * max(apart(OUT, strikes.path[nr][-1]) for nr in men)
    assert squad.limit >= LATE + 1.5 * walks + strike.RESTS
    strikes.decide(picture(men, tick=squad.limit - 1))
    assert squad.wave == "gathers"
    strikes.decide(picture(men, tick=squad.limit))
    assert squad.wave == "works"


def all_around(archers, at=(249, 214)):
    """So many archers in a ring around a tile: no side of a house there is out of their line."""
    x, y = at
    ring_of = [
        (x - 9, y - 9),
        (x + 9, y + 9),
        (x - 9, y + 9),
        (x + 9, y - 9),
        (x, y - 9),
        (x, y + 9),
    ]
    return {500 + n: (ARCHER, ring_of[n % 6]) for n in range(archers)}


ASIDE = (208, 200)  # out of the sight of all of these, too


def test_when_a_wave_costs_more_than_it_brings_nobody_goes():
    men, hut = ring(2, ASIDE), [house(9, HUT, (247, 212))]
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men, foes=all_around(30), houses=hut))
    assert at_houses(strikes) == {} and set(why(orders)) == {"strike_holds"}
    squad = strikes.squads[0]
    assert squad.poor and squad.wave is None
    # his archers are gone: the next time they think of it, it is worth it
    strikes.decide(picture(men, houses=hut, tick=LATE + strike.WAVES - 1))
    assert at_houses(strikes) == {}
    strikes.decide(picture(men, houses=hut, tick=LATE + strike.WAVES))
    assert at_houses(strikes) == {9: 1} and not squad.poor


def test_what_is_too_dear_for_one_of_them_they_do_all_together():
    huts = [house(20 + n, HOVEL, (238 + 5 * n, 212)) for n in range(5)]
    foes, one, five = all_around(6), ring(1, ASIDE), ring(5, ASIDE)
    alone, together = squad_at_work(one), squad_at_work(five)
    alone.decide(picture(one, foes=foes, houses=huts))
    together.decide(picture(five, foes=foes, houses=huts))
    assert at_houses(alone) == {}
    assert len(at_houses(together)) >= 4


def test_they_wait_until_most_of_them_are_out_of_sight():
    men = ring(3, OUT) | ring(3, (240, 206), first=111)
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men))
    assert strikes.squads[0].wave is None and at_houses(strikes) == {}
    assert why(orders)["strike_leaves"] == 3
    # some do not get out of sight: a month later the others do not wait any longer
    strikes.decide(picture(men, tick=LATE + strike.WAIT))
    assert strikes.squads[0].wave == "gathers"


def one_is_done(men, houses):
    """In the middle of a wave: 102 strikes at the granary, 101 has nothing to do any more."""
    strikes = squad_at_work(men)
    strikes.squads[0].wave = "works"
    strikes.goal, strikes.house = {102: ("house", 1)}, {1: houses[0]}
    strikes.path, strikes.tiles, strikes.back = {102: [(241, 215)]}, {102: [(241, 215)]}, {102: []}
    strikes.razes = {102}
    return strikes


def test_who_is_done_goes_on_to_the_next_house_while_the_others_are_at_work():
    men = {101: (241, 189), 102: (241, 215)}
    houses = [house(1, GRANARY, (242, 214)), house(8, HOVEL, (242, 180))]
    strikes = one_is_done(men, houses)
    strikes.decide(picture(men, houses=houses, foes=ONE_ARCHER))
    assert strikes.goal[101] == ("house", 8)


def test_who_is_done_goes_from_station_to_station():
    men, houses = {101: (230, 200)}, {8: house(8, HOVEL, (242, 180))}
    for some in (lambda way, *_: [way[4], way[-1]], lambda way, *_: []):
        strikes, s = squad_at_work(men), picture(men, houses=houses.values(), lord=None)
        scene = s["scene"]()
        scene.stations = some
        strikes._next(dict(s, scene=lambda scene=scene: scene), strikes.squads[0], houses)
        tiles = strikes.tiles[101]
        assert strikes.path[101] == (some(tiles) or [tiles[-1]])


def test_who_goes_on_reckons_with_the_shooters_the_others_have_on_them():
    men = {101: (241, 189), 102: (241, 215)}
    houses = [house(1, GRANARY, (242, 214)), house(8, HOVEL, (242, 180))]
    strikes, s, seen = one_is_done(men, houses), picture(men, houses=houses, foes=all_around(6)), []
    scene = s["scene"]()
    tree = scene.tree
    scene.tree = lambda *a, **more: seen.append(more) or tree(*a, **more)
    strikes._next(dict(s, scene=lambda: scene), strikes.squads[0], s["houses"])
    assert seen[-1]["drawn"] == scene.marks(men[102]) != 0 and seen[-1]["share"] == 1 / 2


def test_who_fights_an_enemy_with_the_number_of_a_house_does_not_count_there():
    men, hut = {101: (230, 216), 102: (232, 216)}, {9: house(9, HUT, (240, 214))}
    strikes = squad_at_work(men)
    strikes.goal, strikes.path = {102: ("foe", 9)}, {102: [men[102]]}
    strikes.tiles, strikes.back = {102: [men[102]]}, {102: []}
    strikes._next(picture(men, houses=hut.values(), lord=None), strikes.squads[0], hut)
    assert strikes.goal[101] == ("house", 9)


def test_who_is_done_leaves_when_nothing_is_worth_it_any_more():
    men = {101: (243, 205), 102: (241, 215)}
    houses = [house(1, GRANARY, (242, 214)), house(8, HUT, (257, 212))]
    strikes = one_is_done(men, houses)
    s = picture(men, houses=houses, foes=all_around(30))
    orders = strikes.decide(s)
    assert strikes.goal[101][0] == "out" and s["scene"]().hidden(strikes.goal[101][1])
    assert why(orders) == {"strike_house": 1, "strike_leaves": 1}


def test_so_many_new_goals_at_one_look():
    number = strike.GOALS + 3
    many = {n: house(n, HUT, (200 + 5 * (n % 5), 150 + 6 * (n // 5))) for n in range(1, number + 1)}
    men = ring(number, (210, 175))
    strikes = squad_at_work(men)
    strikes._next(picture(men, houses=many.values(), lord=None), strikes.squads[0], many)
    assert sum(at_houses(strikes).values()) == strike.GOALS
    # as many as may have a goal at a time
    strikes = squad_at_work(men)
    s = picture(men, houses=many.values(), lord=None)
    strikes._next(s, strikes.squads[0], many, most=2)
    assert len(strikes.goal) == 2


def test_a_second_man_comes_only_when_he_is_there_in_time():
    big, near, far = {1: house(1, BARRACKS, (242, 214))}, (241, 216), (200, 216)
    for tile, both in ((near, True), (far, False)):
        men = {101: near, 102: tile}
        strikes = squad_at_work(men)
        strikes.goal, strikes.razes, strikes.house = {101: ("house", 1)}, {101}, dict(big)
        strikes.path, strikes.tiles, strikes.back = {101: [near]}, {101: [near]}, {101: []}
        strikes._next(picture(men, houses=big.values(), lord=None), strikes.squads[0], {1: big[1]})
        assert (102 in strikes.goal) is both
        assert not both or strikes.tiles[102][-1] != near, "there the first one stands"


def test_who_is_done_takes_no_side_from_which_nobody_got_a_blow_in():
    men, hut = ring(1, (230, 216)), {9: house(9, HUT, (240, 214))}
    s, west = picture(men, houses=hut.values(), lord=None), [(239, 214), (239, 215), (239, 216)]
    for vain, left in (([], west), (west, None), ([t for _, t in s["scene"]().sides(hut[9])], ())):
        strikes = squad_at_work(men)
        strikes.vain = {9: vain}
        strikes._next(s, strikes.squads[0], hut)
        if left == ():
            assert strikes.goal == {}, "no side is left"
        else:
            assert (strikes.tiles[101][-1] in west) is (left == west)


def test_who_finds_nothing_beside_his_way_or_no_goal_was_left_does_not_rest():
    men, hut = ring(1, ASIDE), {9: house(9, HUT, (247, 212))}
    s = picture(men, foes=all_around(30), houses=hut.values())
    for near, rests in ((strike.NEAR_BY, {}), (None, {101: LATE})):
        strikes = squad_at_work(men)
        strikes._next(s, strikes.squads[0], hut, near=near)
        assert strikes.goal == {} and strikes.rests == rests
    # as many as may get a goal at one look have one: the others are thought of at the next one
    number = strike.GOALS + 3
    many = {n: house(n, HUT, (200 + 5 * (n % 5), 150 + 6 * (n // 5))) for n in range(1, number + 1)}
    men = ring(number, (210, 175))
    strikes = squad_at_work(men)
    strikes._next(picture(men, houses=many.values(), lord=None), strikes.squads[0], many)
    assert strikes.rests == {}


def test_of_two_men_at_one_hut_only_the_one_who_found_nothing_rests():
    men, hut = {101: (238, 214), 102: (236, 214)}, {9: house(9, HUT, (240, 214))}
    strikes = squad_at_work(men)
    strikes._next(picture(men, houses=hut.values(), lord=None), strikes.squads[0], hut)
    (at_it,) = strikes.goal
    assert strikes.rests == {(set(men) - {at_it}).pop(): LATE}


def test_who_found_nothing_worth_it_looks_again_after_a_while_only():
    men, hut = ring(1, ASIDE), {9: house(9, HUT, (247, 212))}
    strikes = squad_at_work(men)
    # thirty archers around it, then nobody any more
    for later, foes, goes in (
        (0, all_around(30), False),
        (strike.RESTS - 1, {}, False),
        (strike.RESTS, {}, True),
    ):
        s = picture(men, foes=foes, houses=hut.values(), tick=LATE + later)
        strikes._next(s, strikes.squads[0], hut)
        assert (101 in strikes.goal) is goes, later


def goes_at_it(archers, mate=False, health=None, at=ASIDE):
    """Whether a man who is done goes at a hut with so many archers around it."""
    men, near = {101: at}, (246, 213)
    houses = {9: house(9, HUT, (247, 212)), 1: house(1, GRANARY, (242, 214))}
    if mate:
        men[102] = near
    strikes = squad_at_work(men)
    if mate:
        strikes.goal, strikes.razes, strikes.house = {102: ("house", 1)}, {102}, dict(houses)
        strikes.path, strikes.tiles, strikes.back = {102: [near]}, {102: [near]}, {102: [near]}
    s = picture(men, foes=all_around(archers), houses=houses.values(), health=health or {})
    strikes._next(s, strikes.squads[0], {9: houses[9]})
    return 101 in strikes.goal


def test_who_is_done_goes_by_the_fire_it_costs_all_of_them_more():
    assert goes_at_it(1) and not goes_at_it(2)
    # when somebody is at work there at whom they shoot already it costs less
    assert goes_at_it(2, mate=True) and not goes_at_it(3, mate=True)
    # who has little left does not live to see it fall
    assert not goes_at_it(1, health={101: 100}) and goes_at_it(0, health={101: 100})
    # and who stands in the fire loses hardly more by it than by leaving
    assert goes_at_it(5, at=(246, 211)) and not goes_at_it(6, at=(246, 211))


def test_the_next_one_goes_by_the_fire_that_the_ones_before_him_draw():
    # nobody goes at the hut alone under two archers
    men, houses = ring(3, ASIDE), [house(1, GRANARY, (242, 214)), house(9, HUT, (247, 212))]
    strikes = squad_at_work(men)
    s = picture(men, foes=all_around(2), houses=houses)
    strikes._next(s, strikes.squads[0], {h.number: h for h in houses})
    assert at_houses(strikes) == {1: 2, 9: 1}


class Row:
    """Tiles in a row: what stands east of `edge` is seen, by a shooter for each tile, and a tick there costs 1 + x."""

    def __init__(self, edge=4):
        self.edge = edge

    def hidden(self, tile):
        return tile[0] <= self.edge

    def marks(self, tile):
        return 0 if self.hidden(tile) else 1 << tile[0]

    def exactly(self, tile):
        return {(6, 0): 9.0, (7, 0): 1.0, (8, 0): 1.0, (9, 0): 5.0}[tile]

    def out(self, tile, price):
        return [tile, "out"]


class Costs:
    """A tree whose ways lead along the row; tiles with a negative x are not on it."""

    def cost(self, tile):
        return None if tile[0] < 0 else 100.0 * tile[0]

    def way(self, tile):
        return [(x, tile[1]) for x in range(tile[0] + 1)]


def test_the_best_side_of_a_house_costs_least_the_way_and_the_work_together():
    sides = [(0.0, (6, 0)), (0.0, (7, 0)), (0.0, (8, 0)), (2.0, (9, 0)), (0.0, (-1, 0))]

    def best(ticks, number=1):
        return strike.Strikes._best(Row(), Costs(), sides, 1.0, ticks, number)

    # so little to do that the way counts, and then so much that the fire there does
    assert best(1) == [(6, 0)]
    assert best(100) == [(7, 0)] and best(100, 2) == [(7, 0), (8, 0)]
    # the quick look says that nobody sees them on the first three; the others are not looked at exactly
    assert best(100, 4) == [(7, 0), (8, 0), (9, 0), (6, 0)] and strike.CHECKED == 3
    assert strike.Strikes._best(Row(), Costs(), sides[-1:], 1.0, 100, 1) == []


def test_out_of_the_castle_they_go_the_way_of_the_wave_or_the_one_they_came():
    squad = strike.Squad([101], HIS, [(0, 0)], LATE)
    out, came = strike.Strikes._out_of, [(x, 1) for x in range(3, 8)]
    assert out(Row(), squad, (7, 0), came) == [(7, 1), (6, 1), (5, 1), (4, 1)]
    squad.tree = Costs()
    assert out(Row(), squad, (7, 0), came) == [(7, 0), (6, 0), (5, 0), (4, 0)]
    # no way of the tree leads here; no tile of his own way was out of sight; nobody knows a way
    assert out(Row(), squad, (-1, 0), came) == [(7, 1), (6, 1), (5, 1), (4, 1)]
    for way in (came[2:], None):
        assert out(Row(), squad, (-1, 0), way) == [(-1, 0), "out"]


def test_who_shoots_at_a_man_from_now_on():
    strikes, tiles, seen = strike.Strikes(), [(x, 0) for x in range(9)], Row(-1).marks
    s = picture({101: (5, 1)})
    each, hut = strike.EACH, house(9, HUT, (9, 0))
    strikes.path, strikes.back = {101: [tiles[-1]]}, {101: tiles[::-1]}
    strikes.tiles, strikes.house = {101: tiles}, {9: hut}
    home = [seen(tile) for tile in tiles[::-1][::each]]
    strikes.goal = {101: ("house", 9)}
    s["houses"] = {9: hut}
    rounds = strike.blows_for(hut) * strike.ROUND
    came = [seen(tile) for tile in tiles[6::each]]  # from the last of the tiles beside him on
    before = strikes._before(s, Row(-1), 101)
    assert before == came + [seen(tiles[-1])] * strike.steps_of(rounds) + home
    # two of them have done with it in half the time
    strikes.goal[102] = ("house", 9)
    work = len(strikes._before(s, Row(-1), 101)) - len(came) - len(home)
    assert work == strike.steps_of(rounds / 2) < strike.steps_of(rounds)
    # on his way out of sight nothing is to be done there
    strikes.goal = {101: ("out", tiles[-1])}
    assert strikes._before(s, Row(-1), 101) == came + home
    # who fights stands where he is, and who waits for the wave is not seen
    strikes.goal = {101: ("foe", 500)}
    assert strikes._before(s, Row(-1), 101) == [seen((5, 1))] * strike.FIGHTS
    strikes.goal, strikes.entry = {101: ("house", 9)}, {101: [[], 1, None]}
    assert strikes._before(s, Row(-1), 101) == []


def test_in_how_many_ticks_a_man_is_at_work():
    strikes = strike.Strikes()
    strikes.path = {101: [(10, 0), (10, 5)]}
    assert strikes._until(101, (0, 0)) == 15 * strike.PACE
    strikes.entry = {101: [[(10, 12)], 7, None]}
    assert strikes._until(101, (0, 0)) == 22 * strike.PACE
    strikes.razes = {101}
    assert strikes._until(101, (0, 0)) == -strike.ROUND / 2, "in the middle between two blows"


def test_two_men_never_stand_on_the_same_side_tile():
    big, men = [house(1, BARRACKS, (242, 214))], ring(4, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=big))
    stands = [strikes.tiles[nr][-1] for nr in strikes.goal if strikes.goal[nr][0] == "house"]
    assert len(stands) == len(set(stands)) >= 1


def test_who_is_seen_where_he_waits_goes_somewhere_else():
    men = ring(3, OUT)
    strikes = squad_at_work(men)
    s = picture(men, houses=(), idle=sorted(men))
    assert why(strikes.decide(s)) == {"strike_holds": 3}
    comes_near = {500: (SPEARMAN, (OUT[0] + strike.CLOSE + 3, OUT[1]))}
    s = picture(men, houses=(), foes=comes_near, idle=sorted(men), tick=LATE + 30)
    orders = strikes.decide(s)
    assert why(orders) == {"strike_leaves": 3}
    assert all(s["scene"]().hidden(strikes.goal[nr][1]) for nr in men)


def test_squads_at_the_same_castle_become_one():
    men = ring(4, OUT) | ring(3, (OUT[0], OUT[1] + 5), first=201)
    strikes = squad_at_work(range(101, 105))
    strikes.squads.append(strike.Squad([201, 202, 203], HIS, [OUT], LATE, inside=False, far=60))
    strikes.squads[1].there = LATE
    strikes.decide(picture(men, houses=()))
    assert len(strikes.squads) == 2 and strikes.squads[1].inside, "they have just come"
    strikes.decide(picture(men, houses=(), tick=LATE + 30))
    assert [sorted(squad.units) for squad in strikes.squads] == [[*range(101, 105), 201, 202, 203]]
    assert strikes.struck() == {HIS: 7}
    # they think of a wave soon, though the first ones have just found that none is worth it
    first = strikes.squads[0]
    assert first.next == LATE + 30 + strike.RESTS and not first.poor
    # not those at another castle
    strikes.squads.append(strike.Squad([301], OTHER, [OUT], LATE, inside=True))
    strikes._join(picture(men))
    assert len(strikes.squads) == 2


# --- the reckonings of a wave ---


def test_the_way_from_a_man_to_his_tile_leads_over_where_the_two_ways_part():
    class Tree:
        ways = {
            (2, 0): [(0, 0), (1, 0), (2, 0)],
            (1, 2): [(0, 0), (1, 0), (1, 1), (1, 2)],
            (0, 0): [(0, 0)],
        }

        def cost(self, tile):
            return 1.0 if tile in self.ways else None

        def way(self, tile):
            return self.ways[tile]

    to = Tree.ways[1, 2]
    assert strike.through(Tree(), (2, 0), to) == [(2, 0), (1, 0), (1, 1), (1, 2)]
    assert strike.through(Tree(), (0, 0), to) == to
    assert strike.through(Tree(), (1, 2), to) == [(1, 2)]
    assert strike.through(Tree(), (1, 2), Tree.ways[0, 0]) == [(1, 2), (1, 1), (1, 0), (0, 0)]
    assert strike.through(Tree(), (9, 9), to) == [(9, 9), *to], "no way of the tree leads to him"


def test_how_many_blows_a_house_takes():
    kinds = (FARM, HOVEL, GRANARY, BARRACKS)
    assert [strike.blows_for(house(1, kind, (0, 0))) for kind in kinds] == [2, 2, 5, 8]
    # one that is known to have less left takes fewer
    assert strike.blows_for(house(1, GRANARY, (0, 0), health=90)) == 2


def test_when_a_house_falls_and_what_each_of_them_brings():
    assert strike.felled([0], 5) == (5 * strike.ROUND, [5])
    assert strike.felled([0] * 5, 5) == (strike.ROUND, [1] * 5)
    assert strike.felled([0, 0], 5) == (3 * strike.ROUND, [3, 2])
    # the second one comes after two blows of the first
    assert strike.felled([0, 2 * strike.ROUND], 5)[1] in ([3, 2], [4, 1])
    # one who comes too late for the last blow helps nothing
    assert strike.felled([0, 10 * strike.ROUND], 5) == (5 * strike.ROUND, [5, 0])
    assert strike.felled([10 * strike.ROUND, 0], 5) == (5 * strike.ROUND, [0, 5])


def test_how_far_a_tile_is_from_a_house():
    at = house(1, HOVEL, (10, 20))  # its tiles: 10 to 13 and 20 to 23
    tiles = ((9, 20), (14, 20), (10, 19), (10, 24), (13, 23), (5, 30))
    assert [strike.off(tile, at) for tile in tiles] == [1, 1, 1, 1, 0, 7]


def test_who_stands_near_each_other_shares_a_reckoning():
    at = {1: (0, 0), 2: (strike.SAME, 0), 3: (strike.SAME + 1, 0), 4: (0, 1)}
    assert strike.together([1, 2, 3, 4], at) == [[1, 2, 4], [3]]


# --- who comes at them ---


def comes(gap, kind=SPEARMAN, nr=500, at=OUT):
    """An enemy who fights hand to hand, so many tiles east of a tile."""
    return {nr: (kind, (at[0] + gap, at[1]))}


def test_whoever_comes_close_is_met_by_as_many_as_it_takes_and_the_others_go_on():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    before = dict(strikes.goal)
    after = strikes.decide(picture(men, foes=comes(strike.CLOSE), tick=LATE + 30))
    takes = strike.math.ceil(strike.SURE * battle.needed({SPEARMAN: 1}, ASSASSIN, strike.FIGHT))
    assert told(after)["attack", 500] == takes == 2
    assert why(after)["strike_guards"] == takes
    fight = {nr for nr, (what, _aim) in strikes.goal.items() if what == "foe"}
    same = {nr: goal for nr, goal in before.items() if nr not in fight and goal[0] == "house"}
    assert {nr: strikes.goal[nr] for nr in same} == same


def test_who_is_not_close_yet_is_nobodys_business():
    men = ring(8, OUT)
    orders = squad_at_work(men).decide(picture(men, foes=comes(strike.CLOSE + 1)))
    assert not [o for o in orders if o[1] == "attack"]


def test_an_archer_who_comes_along_takes_one_man():
    men = ring(6, OUT)
    orders = squad_at_work(men).decide(picture(men, foes=comes(strike.CLOSE, kind=ARCHER)))
    assert told(orders)["attack", 500] == 1


def test_nobody_goes_in_to_one_who_stands_near_the_keep():
    # there all of his shooters hit them: only who strikes at them already is fought
    edge = LORD_AT[0] - strike.INSIDE
    near, out = ({500: (SPEARMAN, (x, LORD_AT[1]))} for x in (edge, edge - 1))
    men = ring(8, (edge - strike.CLOSE + 1, LORD_AT[1]))
    assert ("attack", 500) not in told(squad_at_work(men).decide(picture(men, foes=near)))
    assert ("attack", 500) in told(squad_at_work(men).decide(picture(men, foes=out)))
    men = ring(8, (edge - strike.STRIKES, LORD_AT[1]))
    assert ("attack", 500) in told(squad_at_work(men).decide(picture(men, foes=near)))


def test_only_who_is_near_lends_help():
    enemy = OUT[0] + strike.CLOSE
    men = ring(1, OUT) | ring(4, (enemy - strike.HELP, OUT[1]), first=110)
    away = ring(4, (enemy - strike.HELP - 1, OUT[1]), first=120)
    orders = squad_at_work(men | away).decide(picture(men | away, foes=comes(strike.CLOSE)))
    fight = {nr for units, verb, *_rest in orders if verb == "attack" for nr in units}
    assert len(fight) == 2 and 101 in fight and not fight & set(away)
    alone = ring(1, OUT) | away
    orders = told(squad_at_work(alone).decide(picture(alone, foes=comes(strike.CLOSE))))
    assert orders["attack", 500] == 1


def test_who_comes_together_is_met_by_enough_for_all_of_them():
    three = comes(3) | comes(4, nr=501) | comes(5, nr=502)
    men = ring(9, OUT)
    orders = told(squad_at_work(men).decide(picture(men, foes=three)))
    needed = battle.needed({SPEARMAN: 3}, ASSASSIN, strike.FIGHT)
    at_them = sum(n for (verb, _what), n in orders.items() if verb == "attack")
    assert at_them >= strike.math.ceil(strike.SURE * needed) and ("attack", 500) in orders


def test_the_nearest_of_them_turn_on_who_comes_close_whatever_their_numbers():
    men = {101: (209, 200), 102: (212, 201), 103: (215, 200), 105: (214, 200)}
    strikes = squad_at_work(men)
    for later in (0, 30, 60):
        orders = strikes.decide(picture(men, foes=comes(strike.CLOSE), tick=LATE + later))
        assert [units for units, verb, *_rest in orders if verb == "attack"] == [[103, 105]]


def test_two_who_come_at_them_far_from_each_other_are_two_matters():
    apart_by = strike.HELP + 1
    men = ring(1, OUT) | ring(1, (OUT[0], OUT[1] + apart_by + 1), first=201)
    foes = comes(3) | comes(3, nr=501, at=men[201])
    orders = told(squad_at_work(men).decide(picture(men, foes=foes)))
    assert orders == {("attack", 500): 1, ("attack", 501): 1}


def test_against_two_who_are_far_from_each_other_go_as_many_as_against_one_each():
    there = (OUT[0], OUT[1] + strike.HELP + 2)
    men, foes = ring(4, OUT) | ring(4, there, first=201), comes(3) | comes(3, nr=501, at=there)
    orders = told(squad_at_work(men).decide(picture(men, foes=foes)))
    alone = told(squad_at_work(ring(4, OUT)).decide(picture(ring(4, OUT), foes=comes(3))))
    assert orders["attack", 500] == orders["attack", 501] == alone["attack", 500]


def test_they_stay_at_him_until_he_is_gone_or_far_off_again():
    men = ring(2, OUT)
    strikes = squad_at_work(men)
    assert told(strikes.decide(picture(men, foes=comes(5)))) == {("attack", 500): 2}
    # another one comes nearer: nobody changes sides
    both = comes(strike.HELP) | comes(3, nr=501)
    assert told(strikes.decide(picture(men, foes=both, tick=LATE + 30))) == {("attack", 500): 2}
    back = picture(men, foes=comes(strike.HELP), tick=LATE + 60)
    assert told(strikes.decide(back)) == {("attack", 500): 2}
    off = picture(men, foes=comes(strike.HELP + 1), tick=LATE + 90)
    assert ("attack", 500) not in told(strikes.decide(off))


def test_nobody_goes_at_a_lord_or_at_who_stands_beside_him():
    x, y = LORD_AT
    men, beside = ring(12, (x - 8, y)), (x - strike.LORDS_REACH, y)
    foes = {500: (SPEARMAN, beside), 501: (ARCHER, (x, y + 2)), 502: (LORD, LORD_AT)}
    orders = squad_at_work(men).decide(picture(men, foes=foes))
    assert not [o for o in orders if o[1] == "attack"]
    farther = {500: (SPEARMAN, (beside[0] - 1, y))}
    assert [o for o in squad_at_work(men).decide(picture(men, foes=farther)) if o[1] == "attack"]
    # one of two lords is enough
    s = picture(foes={500: (SPEARMAN, (x, y + 2)), 501: (SPEARMAN, (200, 200))})
    s["lord_tiles"][OTHER] = FAR
    assert set(strike.Strikes()._foes(s)) == {501}


def test_his_shooters_around_the_keep_are_nobodys_goal():
    # in seven trials nobody ever got at one of them there
    x, y = LORD_AT
    men = ring(8, (x - strike.INSIDE - 1, y))
    at_the_keep = {500: (SLINGER, (x - strike.INSIDE, y)), 501: (ARCHER, (x - 3, y + 2))}
    orders = squad_at_work(men).decide(picture(men, foes=at_the_keep))
    assert not [o for o in orders if o[1] == "attack"]


def test_an_enemy_they_cannot_get_at_is_left_alone():
    men, guards = ring(8, OUT), comes(4, kind=SLINGER) | comes(5, nr=501)
    out_of_reach = {nr: tile for nr, (_kind, tile) in guards.items()}
    s = picture(men, foes=guards, unreachable=out_of_reach)
    assert not [o for o in squad_at_work(men).decide(s) if o[1] == "attack"]
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men, foes=guards))
    assert {what for _u, verb, what, *_ in orders if verb == "attack"} == {500, 501}
    assert not [o for o in strikes.decide(dict(s, tick=LATE + 30)) if o[1] == "attack"]


# --- the houses ---


def test_a_house_beside_the_lord_is_left_alone():
    x, y = LORD_AT
    near, far = (house(1, GRANARY, (x + strike.LORDS_REACH + more, y - 2), HIS) for more in (0, 1))
    hovel = house(2, HOVEL, (238, 186))
    for his, left in (([near, hovel], {2}), ([far, hovel], {1, 2})):
        assert set(strike.Strikes()._houses(picture(houses=his), HIS)) == left


def test_a_house_the_lord_comes_to_is_left_at_once():
    men, pair = ring(4, (240, 216)), [house(1, GRANARY, (242, 214)), house(8, HOVEL, (250, 214))]
    strikes = squad_at_work(men)
    strikes.goal = {101: ("house", 1), 102: ("house", 1), 103: ("house", 8), 104: ("house", 8)}
    strikes.path = {nr: [(241, 216)] for nr in men}
    strikes.tiles, strikes.back = {nr: [(241, 216)] for nr in men}, {nr: [] for nr in men}
    strikes.house = {h.number: h for h in pair}
    strikes.decide(picture(men, houses=pair, lord=(258, 216)))
    assert at_houses(strikes) == {1: 2}


def at_work(men, number, houses=CASTLE):
    """Her strikes with these men striking at one house, in the middle of a wave."""
    strikes = squad_at_work(men)
    strikes.squads[0].wave = "works"
    strikes.goal = dict.fromkeys(men, ("house", number))
    strikes.path = {nr: [tile] for nr, tile in men.items()}
    strikes.tiles, strikes.back = {nr: [tile] for nr, tile in men.items()}, {nr: [] for nr in men}
    strikes.razes, strikes.house = set(men), {h.number: h for h in houses}
    return strikes


BESIDE = (241, 216)  # west of the granary, number 1


def test_a_felled_house_is_counted_and_its_men_go_on():
    men, left = ring(2, BESIDE), [h for h in CASTLE if h.number != 1]
    strikes = at_work(men, 1)
    assert told(strikes.decide(picture(men))) == {("raze", 1): 2}
    strikes.decide(picture(men, houses=left, tick=LATE + 90))
    assert strikes.tally["razed"] == {GRANARY: 1} and 1 not in at_houses(strikes)
    # one that vanishes while nobody stands at it was not felled by them
    strikes = at_work(ring(2, (230, 216)), 1)
    strikes.decide(picture(ring(2, (230, 216)), houses=left, tick=LATE + 30))
    assert strikes.tally["razed"] == {}


def test_a_house_that_falls_frees_its_own_men_only():
    men = {101: BESIDE, 102: (230, 216), 103: (237, 188)}
    strikes = at_work(men, 1)
    strikes.goal[103] = ("house", 4)
    strikes._look(picture(men, houses=[h for h in CASTLE if h.number != 1]))
    # one of its men stood at it, the other one was still on his way
    assert strikes.goal == {103: ("house", 4)} and strikes.tally["razed"] == {GRANARY: 1}
    # somebody else's man who stands beside it did not fell it
    men = {102: (230, 216), 103: BESIDE}
    strikes = at_work(men, 1)
    strikes.goal[103] = ("house", 4)
    strikes._look(picture(men, houses=[h for h in CASTLE if h.number != 1]))
    assert strikes.goal == {103: ("house", 4)} and strikes.tally["razed"] == {}


def test_a_number_the_game_gave_to_another_house_is_no_goal_any_more():
    men = ring(2, BESIDE)
    strikes = at_work(men, 1)
    anew = [house(1, HOVEL, (270, 240)) if h.number == 1 else h for h in CASTLE]
    strikes._look(picture(men, houses=anew, tick=LATE + 90))
    assert strikes.tally["razed"] == {GRANARY: 1} and strikes.goal == {}


def test_a_house_that_burns_needs_nobody():
    men = ring(2, BESIDE)
    strikes = at_work(men, 1)
    fire = [house(1, GRANARY, (242, 214), burns=True) if h.number == 1 else h for h in CASTLE]
    strikes.decide(picture(men, houses=fire, tick=LATE + 30))
    assert 1 not in at_houses(strikes) and strikes.tally["razed"] == {}


def test_who_gets_no_blow_in_tries_another_side_and_then_another_house():
    men, one = {101: BESIDE}, [h for h in CASTLE if h.number == 1]
    strikes = at_work(men, 1, one)
    tick, tried = LATE, []
    for _ in range(strike.CHECKED):
        strikes.decide(picture(men, houses=one, idle=[101], tick=tick))
        strikes.decide(picture(men, houses=one, idle=[101], tick=tick + strike.VAIN))
        tried = strikes.vain.get(1, tried)
        strikes.goal, strikes.path = {101: ("house", 1)}, {101: [(242 + len(tried), 213)]}
        strikes.razes, strikes.still = {101}, {}
        tick += strike.VAIN + 30
    assert strikes.avoided[("house", 1)] > tick and 1 not in strikes.vain
    s = picture(men, houses=one, tick=tick)
    assert strikes._houses(s, HIS) == {}
    strikes._look(dict(s, tick=strikes.avoided[("house", 1)] - 1))
    assert strikes._houses(s, HIS) == {}
    strikes._look(dict(s, tick=strikes.avoided[("house", 1)]))
    assert set(strikes._houses(s, HIS)) == {1}


def test_his_time_before_a_house_begins_anew_when_he_has_struck_in_between():
    men, one = {101: BESIDE}, [h for h in CASTLE if h.number == 1]
    strikes = at_work(men, 1, one)
    for later, idle in ((0, [101]), (100, []), (strike.VAIN, [101]), (2 * strike.VAIN - 1, [101])):
        strikes.decide(picture(men, houses=one, idle=idle, tick=LATE + later))
        assert strikes.vain == {}, later
    # then he leaves this side of it, and has to come to the next one before he strikes
    strikes._look(picture(men, houses=one, idle=[101], tick=LATE + 2 * strike.VAIN))
    assert strikes.vain == {1: [BESIDE]} and strikes.goal == {} and strikes.razes == set()


def test_what_was_in_vain_at_a_house_does_not_count_for_the_next_one_with_its_number():
    strikes = at_work({101: BESIDE}, 1)
    strikes.vain = {1: [BESIDE], 2: [(259, 189)]}
    strikes._look(picture({101: BESIDE}, houses=[h for h in CASTLE if h.number != 1]))
    assert strikes.vain == {2: [(259, 189)]}


def test_a_side_from_which_nobody_got_a_blow_in_is_not_taken_again():
    men, one = {101: OUT}, [h for h in CASTLE if h.number == 1]
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=one))
    first = strikes.tiles[101][-1]
    again = squad_at_work(men)
    again.vain = {1: [first]}
    again.decide(picture(men, houses=one))
    assert again.tiles[101][-1] != first


def test_who_waits_for_the_others_has_not_stood_there_in_vain():
    men = ring(5, OUT)
    strikes, foes = squad_at_work(men), ONE_ARCHER
    strikes.decide(picture(men, foes=foes))
    first = min(men, key=lambda nr: apart(men[nr], strikes.path[nr][-1]))
    men[first] = strikes.path[first][-1]
    for later in range(30, 3 * strike.VAIN, 30):
        strikes.decide(picture(men, foes=foes, idle=[first], tick=LATE + later))
        assert first in strikes.entry, later


def test_who_waited_long_for_the_wave_has_not_stood_there_in_vain_when_it_begins():
    men = ring(1, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=ONE_ARCHER))
    at, goal = {101: strikes.path[101][-1]}, strikes.goal[101]
    strikes.path[101] = [at[101]]
    strikes.squads[0].wave, strikes.entry[101][2] = "works", LATE + 3 * strike.VAIN
    # the picture after he was told to go in still shows him standing there
    for later in (30, 3 * strike.VAIN - 1, 3 * strike.VAIN, 3 * strike.VAIN + 30):
        strikes.decide(picture(at, foes=ONE_ARCHER, tick=LATE + later, idle=[101]))
    assert strikes.goal[101] == goal and 101 not in strikes.entry and strikes.vain == {}


def test_the_time_he_stood_without_a_goal_does_not_count_before_his_house():
    men, one = {101: BESIDE}, [h for h in CASTLE if h.number == 1]
    strikes = squad_at_work(men)
    for later in (0, strike.VAIN):
        strikes._look(picture(men, houses=one, idle=[101], tick=LATE + later))
    strikes._send(101, ("house", 1), [BESIDE])
    strikes.house[1] = one[0]
    for later in (strike.VAIN + 30, 2 * strike.VAIN + 29):
        strikes._look(picture(men, houses=one, idle=[101], tick=LATE + later))
        assert strikes.vain == {}, later
    strikes._look(picture(men, houses=one, idle=[101], tick=LATE + 2 * strike.VAIN + 30))
    assert strikes.vain == {1: [BESIDE]}


def test_an_enemy_nobody_gets_at_is_left_alone_for_a_while():
    men = ring(2, OUT)
    strikes, foes = squad_at_work(men), comes(4)
    strikes.decide(picture(men, foes=foes, houses=()))
    until = 10 + strike.STUCK + strike.AVOIDED
    looks = {10: True, 9 + strike.STUCK: True, 10 + strike.STUCK: False, until - 1: False}
    for later, at_him in {**looks, until: True}.items():
        orders = strikes.decide(picture(men, foes=foes, houses=(), idle=[*men], tick=LATE + later))
        assert (("attack", 500) in told(orders)) is at_him, later


def test_the_slaves_of_her_places_leave_the_houses_to_them():
    men = ring(5, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    orders = strikes.decide(picture(men, foes=comes(4), tick=LATE + 30))
    houses = set(at_houses(strikes))
    assert ("attack", 500) in told(orders) and houses
    assert strikes.claims() == dict.fromkeys(houses, 1.0)


# --- when nothing is left ---


THEIRS = [house(21, GRANARY, (170, 250), owner=OTHER), house(22, MARKET, (180, 258), owner=OTHER)]


def test_when_his_castle_is_down_all_but_two_go_on_to_the_next_enemy():
    men = ring(4, OUT) | ring(4, (OUT[0] + 4, OUT[1]), first=110)
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men, houses=THEIRS, enemies=[HIS, OTHER]))
    strikes.decide(picture(men, houses=THEIRS, enemies=[HIS, OTHER], tick=LATE + 30))
    assert {squad.enemy: squad.units for squad in strikes.squads} == {
        HIS: [110, 111],  # the two nearest to his keep stay
        OTHER: [112, 113, 101, 102, 103, 104],
    }
    assert "strike_holds" in why(orders) and strikes.tally["sent"] == 0, "nobody new set off"
    # and those who go on hear where to: they had stood where they were (the twelfth checker's S1, 26.12.2026)
    s = picture(men, houses=THEIRS, enemies=[HIS, OTHER], tick=LATE + 60)
    orders = strikes.decide(s)
    (station,) = {tile for _, _, tile, _, enemy in orders if enemy == OTHER}
    assert why(orders)["strike_gathers"] == 6 and station in strikes.squads[1].route
    assert apart(station, s["keeps"][OTHER]) < apart(OUT, s["keeps"][OTHER])
    assert strikes.struck() == {HIS: 2, OTHER: 6}
    # what he builds anew is still felled by the two
    new = [house(9, HOVEL, (238, 186)), *THEIRS]
    s = picture(men, houses=new, enemies=[HIS, OTHER], tick=LATE + strike.WAVES)
    strikes.decide(s)
    assert at_houses(strikes).get(9) == 1


def test_from_a_castle_that_was_not_worth_it_nobody_comes_back_at_once():
    men, hut = ring(8, ASIDE), house(9, HUT, (247, 212))
    s = picture(men, foes=all_around(30), houses=[hut, *THEIRS], enemies=[HIS, OTHER])
    strikes = squad_at_work(men)
    strikes.decide(s)
    onward = next(squad for squad in strikes.squads if squad.enemy == OTHER)
    for later, back_to in ((0, None), (strike.AVOIDED - 1, None), (strike.AVOIDED, HIS)):
        strikes._look(dict(s, tick=LATE + later))
        assert strikes._nearest(s, onward) == back_to, "they have just come from there"


@pytest.mark.parametrize("number, goes", [(7, False), (8, True)])
def test_fewer_than_a_strike_and_two_stay_together(number, goes):
    men = ring(number, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=THEIRS, enemies=[HIS, OTHER]))
    assert (len(strikes.squads) == 2) is goes


def test_nobody_goes_on_to_an_enemy_without_houses():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men, houses=(), enemies=[HIS, OTHER]))
    assert set(why(orders)) == {"strike_holds"} and len(strikes.squads) == 1


def test_they_go_on_to_the_nearest_of_the_other_enemies():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    s = picture(men, houses=THEIRS, enemies=[HIS, 6, OTHER])
    s["keeps"][6] = (160, 145)
    s["houses"][40] = house(40, GRANARY, (165, 150), owner=6)
    strikes.decide(s)
    assert [squad.enemy for squad in strikes.squads] == [HIS, 6], "55 tiles; the other one 62"


def test_with_nothing_to_do_their_order_stays_the_same():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    ((units, verb, tile, reason, _enemy),) = strikes.decide(picture(men, houses=()))
    assert (len(units), verb, tile, reason) == (8, "move", OUT, "strike_holds")
    # they shift by a tile
    moved = ring(8, (OUT[0] + 1, OUT[1] + 1))
    s = picture(moved, houses=(), idle=sorted(moved), tick=LATE + 130)
    assert strikes.decide(s)[0][2] == OUT


# --- losses, a load, and what others see of it ---


def test_the_fallen_are_counted_and_a_squad_without_men_is_gone():
    men = ring(6, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    strikes.decide(picture(ring(3, OUT), tick=LATE + 30))
    assert strikes.tally["lost"] == 3 and strikes.struck() == {HIS: 3}
    assert strikes.decide(picture({}, tick=LATE + 60)) == []
    assert strikes.tally["lost"] == 6 and strikes.struck() == {} and strikes.claims() == {}
    assert not (strikes.goal or strikes.path or strikes.tiles or strikes.back or strikes.entry)


def test_assassins_she_finds_in_the_field_are_on_a_strike():
    men = ring(6, (225, 212)) | ring(2, HOME, first=200)
    strikes = strike.Strikes()
    strikes.decide(picture(men))
    assert strikes.out == set(range(101, 107)) and strikes.squads[0].inside
    assert strikes.tally["sent"] == 0
    # later on nobody is taken for one who set off: he is on his way to an ally, say
    strikes = strike.Strikes()
    strikes.decide(picture(ring(3, HOME)))
    strikes.decide(picture(ring(3, (225, 212)), tick=LATE + 30))
    assert strikes.out == set()


def test_after_a_restart_each_of_them_is_on_a_strike_against_the_nearest_enemy():
    men = ring(3, (207, 200)) | ring(3, (160, 240), first=111) | ring(2, HOME, first=200)
    strikes, s = strike.Strikes(), dict(houses=[*CASTLE, *THEIRS], enemies=[HIS, OTHER, 9])
    strikes.decide(picture(men, **s))
    assert {squad.enemy: squad.units for squad in strikes.squads} == {
        HIS: [101, 102, 103],
        OTHER: [111, 112, 113],
    }
    inside = {squad.enemy: squad.inside for squad in strikes.squads}
    assert inside == {HIS: False, OTHER: True}, "43 tiles from his keep, and 22"
    # who is so near to his keep does not gather first, though the last tile out of sight is farther on
    for gap, near in ((strike.CASTLE, True), (strike.CASTLE + 1, False)):
        men, strikes = ring(6, (KEEP[0] - gap, 206)), strike.Strikes()
        strikes.decide(picture(men))
        assert strikes.squads[0].inside is near, gap
        assert apart((KEEP[0] - gap, 206), strikes.squads[0].gather) > strike.THERE or near


def test_without_the_list_of_buildings_or_the_map_nobody_gets_a_new_order():
    men = ring(6, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    before = dict(strikes.goal)
    assert strikes.decide(dict(picture(men, tick=LATE + 30), houses=None)) == []
    assert strikes.decide(dict(picture(men, tick=LATE + 60), scene=None)) == []
    assert strikes.goal == before and strikes.out == set(men)


# --- an enemy who is beaten while they are out against him ---

BEATEN = {"keeps": {ME: HOME, OTHER: FAR}, "enemies": [OTHER], "lord_tiles": {}}


@pytest.mark.parametrize("inside", [True, False])
def test_when_their_enemy_is_beaten_they_go_on_to_the_next_one(inside):
    men = ring(8, OUT)
    strikes = squad_at_work(men) if inside else on_the_way(men)
    strikes.decide(picture(men))
    after = strikes.decide(picture(men, houses=THEIRS, tick=LATE + 40, **BEATEN))
    assert {enemy for *_rest, enemy in after} == {OTHER}
    assert [(squad.enemy, squad.units) for squad in strikes.squads] == [(OTHER, sorted(men))]
    assert strikes.sent == strikes.squads and strikes.tally["lost"] == 0
    assert not any(goal[0] == "house" and goal[1] < 20 for goal in strikes.goal.values())


@pytest.mark.parametrize("still", [{"keeps": {ME: HOME, HIS: KEEP}}, {"enemies": [HIS]}, {}])
def test_with_nobody_left_to_go_at_they_are_her_fighters_at_home_again(still):
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    gone = {"keeps": {ME: HOME}, "enemies": [], "lord_tiles": {}, **still}
    seen = picture(men, tick=LATE + 40, **gone)  # his houses still stand there
    assert strikes.decide(seen) == [] and strikes.squads == []
    assert strikes.out == set() and sorted(strikes.waits(seen)) == sorted(men)
    assert strikes.goal == {}


@pytest.mark.parametrize("number, on", [(strike.SMALLEST - 1, False), (strike.SMALLEST, True)])
def test_too_few_for_a_strike_go_home_when_their_enemy_is_beaten(number, on):
    men = ring(number, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    strikes.decide(picture(men, houses=THEIRS, tick=LATE + 40, **BEATEN))
    assert bool(strikes.squads) == on


def test_an_enemy_whose_lord_is_not_seen_is_not_beaten():
    men = ring(8, OUT)
    strikes = squad_at_work(men)
    strikes.decide(picture(men, lord=None))
    assert [squad.enemy for squad in strikes.squads] == [HIS]
