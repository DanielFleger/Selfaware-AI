"""SamurAI's strikes (ai/brain/strike.py): how many assassins go, where they gather, whom they fight and what they tear
down - on pictures made by hand, without the game."""

import importlib.util
import pathlib

import pytest

BRAIN = pathlib.Path(__file__).resolve().parents[1] / "ai" / "brain"


def load(name):
    spec = importlib.util.spec_from_file_location("brain_" + name, BRAIN / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


strike = load("strike")
raid, battle = strike.raid, strike.battle

ME, HIS, OTHER = 2, 4, 5
HOME, KEEP, FAR = (100, 100), (240, 100), (100, 330)
ARCHER, SPEARMAN, SLINGER, LORD, ASSASSIN = 22, 24, 72, 55, 73
HOVEL, HUT, GRANARY, MARKET, FARM, POST, BARRACKS = 1, 3, 19, 26, 32, 8, 9
LATE = 20000  # his garrison has grown by then (raid.GARRISON): who stands there now is who will stand there


def straight(start, houses):
    """The roads of a map without obstacles: a step to each side at a time."""
    found = {}
    for number, house in houses.items():
        goal = (house.corner[0] - 1, house.corner[1])
        steps = max(1, strike.apart(start, goal))
        tiles = [
            tuple(round(a + (b - a) * n / steps) for a, b in zip(start, goal, strict=True))
            for n in range(steps + 1)
        ]
        found[number] = (tiles, [10 * n for n in range(steps + 1)])
    return found


def house(number, kind, at, owner=HIS, burns=False, health=0):
    return raid.House(number, owner, kind, at, burns, health)


def line(start, goal):
    """The tiles from one to the other as the crow flies, both of them with it."""
    steps = strike.apart(start, goal)
    return [tuple(start)] + [
        tuple(round(a + (b - a) * n / steps) for a, b in zip(start, goal, strict=True))
        for n in range(1, steps + 1)
    ]


def around(start, goals, shut, team=()):
    """The ways of a map without obstacles: the straight line, where it touches none of the tiles that are shut."""
    found = {goal: line(start, goal) for goal in goals}
    return {goal: tiles for goal, tiles in found.items() if not {*tiles} & {*shut}}


CASTLE = [
    house(1, GRANARY, (232, 112)),
    house(2, MARKET, (250, 90)),
    house(3, POST, (250, 112)),
    house(4, HOVEL, (228, 88)),
    house(5, FARM, (205, 100)),
    house(6, GRANARY, (262, 100)),
    house(7, raid.CAMP, (240, 108)),
]


def picture(men=(), foes=(), houses=CASTLE, tick=LATE, lord=(243, 102), **more):
    """What strike.py takes of her picture. `men`: {unit: tile} of her assassins, or their numbers when all of them stand
    at her keep; `foes`: {unit: (type, tile)} of the enemy's fighters."""
    at = men if isinstance(men, dict) else dict.fromkeys(men, HOME)
    foes = dict(foes)
    kinds = {}
    for kind, tile in foes.values():
        if strike.apart(tile, KEEP) <= strike.CASTLE:
            kinds[kind] = kinds.get(kind, 0) + 1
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
        "defence_kinds": {HIS: kinds},
        "lord_tiles": {HIS: lord} if lord else {},
        "houses": {h.number: h for h in houses},
        "roads": straight,
        "around": around,
        "unreachable": {},
    }
    return dict(s, **more)


def squad_at_work(men, inside=True, done=False):
    """Her strikes with these assassins in his castle, or out of it again, and nothing given out yet."""
    strikes = strike.Strikes()
    strikes.begun = True
    strikes.squads = [strike.Squad(sorted(men), HIS, [(200, 100)], LATE - 100, inside=inside)]
    strikes.squads[0].done = done
    return strikes


def told(orders):
    """{(verb, what): how many} of the orders."""
    return {(verb, what): len(units) for units, verb, what, _why, _enemy in orders}


def ring(number, tile, first=101):
    """So many men on one tile: {unit: tile}."""
    return {first + n: tile for n in range(number)}


# --- how many ---


def garrison(archers=0, spearmen=0, slingers=0):
    """His fighters in his castle, 15 tiles and more from his lord."""
    foes, nr = {}, 500
    for kind, number in ((ARCHER, archers), (SPEARMAN, spearmen), (SLINGER, slingers)):
        for n in range(number):
            foes[nr] = (kind, (225 + n % 5, 118 + nr % 7))
            nr += 1
    return foes


def test_a_strike_takes_as_many_as_win_there_and_some_for_the_arrows():
    strikes = strike.Strikes()
    s = picture(foes=garrison(archers=16, spearmen=14))
    fight = battle.needed({ARCHER: 16, SPEARMAN: 14}, ASSASSIN, strike.FIGHT)
    # 16 archers for 800 ticks at 2.5 health a tick: 32,000 health, two men and a bit
    assert strikes.offer(s) == (HIS, fight + 3)
    assert fight >= 8


def test_with_nobody_there_the_smallest_strike_goes():
    assert strike.Strikes().offer(picture()) == (HIS, strike.SMALLEST)


def test_early_in_a_match_she_reckons_with_who_will_stand_there_when_they_arrive():
    early = picture(foes=garrison(archers=6, slingers=6), tick=1000)
    late = picture(foes=garrison(archers=6, slingers=6))
    size = strike.Strikes().offer(early)[1]
    # 141 tiles are 2,700 ticks: 12 shooters become 23, and 14 spearmen are new
    assert size > strike.Strikes().offer(late)[1]
    his = strike.grown({ARCHER: 6, SLINGER: 6}, 1000, 3700)
    assert (his[ARCHER], his[SLINGER], his[SPEARMAN]) == (12, 12, 14)
    assert size == battle.needed(his, ASSASSIN, strike.FIGHT) + 2


def test_a_castle_that_is_worth_less_than_the_strike_is_left_alone():
    poor = [house(1, GRANARY, (232, 112))]  # 250 gold against six men who cost 360
    assert strike.Strikes().offer(picture(houses=poor)) is None
    assert strike.Strikes().offer(picture(houses=[*poor, house(2, POST, (250, 112))])) is not None
    # what burns already and the campground do not count
    burning = [*poor, house(2, POST, (250, 112), burns=True), house(3, raid.CAMP, (240, 108))]
    assert strike.Strikes().offer(picture(houses=burning)) is None


def test_a_castle_that_takes_more_than_forty_is_left_alone():
    strong = picture(foes=garrison(archers=40, spearmen=60))
    assert strike.Strikes().offer(strong) is None


def test_the_nearest_enemy_first_and_the_next_one_when_enough_are_out_against_him():
    theirs = [house(20 + n, GRANARY, (100 + 10 * n, 320), owner=OTHER) for n in range(3)]
    s = picture(houses=[*CASTLE, *theirs], enemies=[OTHER, HIS])
    s["defence_kinds"] = {HIS: {ARCHER: 4}, OTHER: {}}
    size = strike.Strikes().offer(s)[1]
    assert strike.Strikes().offer(s)[0] == HIS
    # another place of hers has as many out against him: now the other one
    assert strike.Strikes().offer(dict(s, struck={HIS: size})) == (OTHER, strike.SMALLEST)
    # two of them fell since: she sends no fewer than the smallest strike after them
    few = dict(s, struck={HIS: size - 2}, enemies=[HIS])
    assert strike.Strikes().offer(few) == (HIS, strike.SMALLEST)
    assert strike.Strikes().offer(dict(s, struck={HIS: 40, OTHER: 40})) is None


def test_the_reckoning_of_a_strike_holds_for_a_while():
    strikes = strike.Strikes()
    s = picture(foes=garrison(archers=4))
    first = strikes.offer(s)
    more = picture(foes=garrison(archers=16, spearmen=14), tick=LATE + strike.SURVEY - 1)
    assert strikes.offer(more) == first
    assert strikes.offer(dict(more, tick=LATE + strike.SURVEY)) != first


def test_without_the_lists_there_is_no_strike():
    assert strike.Strikes().offer(picture(houses=()) | {"houses": None}) is None
    assert strike.Strikes().offer(picture(defence_kinds={})) is None


# --- setting off, and the way ---


def test_they_set_off_together_when_they_are_enough():
    strikes = strike.Strikes()
    assert strikes.decide(picture(range(101, 106))) == []  # five of six
    assert strikes.out == set() and strikes.waits(picture(range(101, 106))) == list(range(101, 106))
    ((units, verb, tile, why, enemy),) = strikes.decide(picture(range(101, 107)))
    assert (units, verb, why, enemy) == (list(range(101, 107)), "move", "strike_gathers", HIS)
    assert strikes.out == set(range(101, 107)) and strikes.struck() == {HIS: 6}
    assert [squad.units for squad in strikes.sent] == [units] and strikes.tally["sent"] == 6
    # to the first station of a way that ends out of reach of his shooters
    squad = strikes.squads[0]
    assert tile == squad.route[0] and strike.apart(HOME, tile) == strike.STAGE
    assert strike.apart(squad.gather, (243, 102)) == strike.RING + strike.AWAY
    assert strikes.decide(picture(range(101, 107), tick=LATE + 30)) and strikes.sent == []


def test_without_a_way_around_him_they_gather_before_the_first_who_would_see_them():
    strikes, nowhere = strike.Strikes(), dict(around=lambda *_a, **_k: {})
    guard = {500: (ARCHER, (200, 100))}
    s = picture(range(101, 110), foes=guard, **nowhere)
    ((_units, _verb, tile, _why, _enemy),) = strikes.decide(s)
    assert tile == (200 - strike.SEEN - strike.SPARE_TILES - 1, 100)
    # he has walked towards them: a month later nobody waits where he would see them
    ahead = {500: (ARCHER, (190, 100))}
    before = picture(range(101, 110), foes=ahead, tick=LATE + strike.PLANS - 1, **nowhere)
    assert strikes.decide(before)[0][2] == tile
    then = picture(range(101, 110), foes=ahead, tick=LATE + strike.PLANS, **nowhere)
    ((_units, _verb, tile, _why, _enemy),) = strikes.decide(then)
    assert tile == (190 - strike.SEEN - strike.SPARE_TILES - 1, 100)


@pytest.mark.parametrize("more", [{"threats": {ME: [{"nr": 9}]}}, {"approaching": {HIS: 3}}])
def test_nobody_sets_off_while_an_enemy_is_at_her_keep_or_comes_at_it(more):
    strikes = strike.Strikes()
    assert strikes.decide(picture(range(101, 107), **more)) == []
    assert strikes.decide(picture(range(101, 107), tick=LATE + 30))


def test_when_nobody_joins_them_for_a_month_they_go_with_what_they_are():
    strikes, foes = strike.Strikes(), garrison(archers=16, spearmen=14)
    assert strikes.decide(picture(range(101, 108), foes=foes)) == []
    just_before = LATE + strike.WAIT - 1
    assert strikes.decide(picture(range(101, 108), foes=foes, tick=just_before)) == []
    # one more man came: the month begins anew
    assert strikes.decide(picture(range(101, 109), foes=foes, tick=just_before + 1)) == []
    then = just_before + 1 + strike.WAIT
    assert strikes.decide(picture(range(101, 109), foes=foes, tick=then))
    # fewer than fell a house stay
    few = strike.Strikes()
    few.decide(picture(range(101, 106), foes=foes))
    assert few.decide(picture(range(101, 106), foes=foes, tick=LATE + 5 * strike.WAIT)) == []


def test_men_who_are_not_at_her_keep_yet_are_waited_for():
    men = ring(5, HOME) | ring(1, (HOME[0] + strike.JOIN + 1, HOME[1]), first=200)
    assert strike.Strikes().decide(picture(men)) == []
    assert strike.Strikes().decide(
        picture(ring(5, HOME) | ring(1, (HOME[0] + strike.JOIN, HOME[1]), 200))
    )


def on_the_way(men, route=((200, 100),), tick=LATE - 100):
    strikes = strike.Strikes()
    strikes.begun = True
    strikes.squads = [strike.Squad(sorted(men), HIS, route, tick, far=100)]
    return strikes


NO_FARM = [h for h in CASTLE if h.kind != FARM]


def test_they_wait_for_each_other_before_his_castle():
    far, near = (150, 100), (200 - strike.THERE, 100)
    strikes = on_the_way(range(101, 111))
    men = ring(7, near) | ring(3, far, first=108)
    ((units, verb, _tile, why, _enemy),) = strikes.decide(picture(men, houses=NO_FARM))
    assert (len(units), verb, why) == (10, "move", "strike_gathers")
    men = ring(8, near) | ring(2, far, first=109)
    s = picture(men, houses=NO_FARM, tick=LATE + 30)
    assert "raze" in {verb for _u, verb, *_rest in strikes.decide(s)}
    # the ones who are late are waited for a month, and then no more
    slow = on_the_way(range(101, 111))
    men = ring(1, near) | ring(9, far, first=102)
    waiting = {("move", (200, 100)): 10}
    assert told(slow.decide(picture(men, houses=NO_FARM))) == waiting
    assert slow.squads[0].inside is False
    late = picture(men, houses=NO_FARM, tick=LATE + strike.WAIT - 1)
    assert {verb for _u, verb, *_rest in slow.decide(late)} == {"move"}
    assert slow.squads[0].inside is False
    slow.decide(picture(men, houses=NO_FARM, tick=LATE + strike.WAIT))
    assert slow.squads[0].inside is True


def test_a_squad_that_never_comes_nearer_begins_all_the_same():
    men, twice = ring(6, (150, 100)), 2 * 100 * strike.WALK + strike.WAIT
    lost = on_the_way(range(101, 107), tick=LATE)
    # every month they look for another way, but the first clock runs on
    for later in range(0, int(twice), strike.PLANS):
        lost.decide(picture(men, houses=NO_FARM, tick=LATE + later))
        assert lost.squads[0].inside is False
        far = lost.squads[0].far
    twice = lost.squads[0].sent - LATE + 2 * far * strike.WALK + strike.WAIT
    lost.decide(picture(men, houses=NO_FARM, tick=LATE + int(twice) + 1))
    assert lost.squads[0].inside is True


def test_on_the_way_they_fight_only_who_comes_close():
    strikes = on_the_way(range(101, 107))
    men = ring(6, (150, 100))
    near = (150 + strike.CLOSE, 100)
    passing = {500: (SPEARMAN, (near[0] + 1, 100)), 501: (ARCHER, (near[0] + 1, 100))}
    assert told(strikes.decide(picture(men, foes=passing))) == {("move", (200, 100)): 6}
    orders = told(strikes.decide(picture(men, foes={500: (SPEARMAN, near)}, tick=LATE + 30)))
    assert orders == {("attack", 500): strike.AT_ONE, ("move", (200, 100)): 3}
    # an archer who comes along takes one man
    alone = on_the_way(range(101, 107)).decide(picture(men, foes={501: (ARCHER, near)}))
    assert told(alone) == {("attack", 501): 1, ("move", (200, 100)): 5}


# --- on the way: the stations, the side they go in from ---


def test_they_go_in_from_the_side_where_most_falls_on_a_way_out_of_reach():
    # everything he has stands east of his lord; they come from the west
    east = [house(n, GRANARY, (256, 88 + 6 * n)) for n in range(1, 5)]
    s = picture(range(101, 113), foes=garrison(archers=12, slingers=8), houses=east, around=around)
    strikes = strike.Strikes()
    route, far = strikes._route(s, list(range(101, 113)), HIS)
    lord = s["lord_tiles"][HIS]
    assert route[-1][0] <= lord[0], "no way of this map leads behind him"
    assert all(strike.apart(tile, lord) > strike.RING for tile in route)

    def by_the_north(start, goals, shut, team=()):
        # a map on which every place around him is reached
        return {goal: [*line(start, (243, 60)), *line((243, 60), goal)[1:]] for goal in goals}

    route, far = strikes._route(dict(s, around=by_the_north), list(range(101, 113)), HIS)
    assert route[-1][0] > lord[0], "behind him, where his houses stand"
    assert far == len(by_the_north(HOME, [route[-1]], ())[route[-1]])
    steps = [strike.apart(a, b) for a, b in zip(route, route[1:], strict=False)]
    assert max(steps) <= 2 * strike.STAGE


def test_a_side_far_off_has_to_bring_more_than_a_near_one():
    s = picture(range(101, 113), foes=garrison(archers=12), houses=CASTLE)
    strikes, seen = strike.Strikes(), {}

    def ways(far):
        def go(start, goals, shut, team=()):
            seen.update(dict.fromkeys(goals))
            west = min(goals)
            return {goal: [goal] * (50 if goal == west else far) for goal in goals}

        return go

    west = strikes._route(dict(s, around=ways(5000)), list(range(101, 113)), HIS)[0][-1]
    assert west == min(seen)
    near = strikes._route(dict(s, around=ways(50)), list(range(101, 113)), HIS)[0][-1]
    assert near != west, "with the same way the better side"


def test_without_a_way_around_him_they_gather_before_his_eyes():
    s = picture(range(101, 107), around=lambda *_a, **_k: {})
    (route, _far) = strike.Strikes()._route(s, list(range(101, 107)), HIS)
    assert route == [(204, 100)]


def test_they_go_from_station_to_station():
    strikes = on_the_way(range(101, 104), route=[(150, 100), (150, 120), (200, 120)])
    men = {101: (120, 100), 102: (150 - strike.THERE, 100), 103: (150, 110)}
    assert strikes._stations(picture(men), strikes.squads[0], [101, 102, 103]) == {
        (150, 100): [101],
        (150, 120): [102],
        (200, 120): [103],
    }
    # nobody turns round to a station he has passed
    back = {**men, 103: (150, 100)}
    assert strikes._stations(picture(back), strikes.squads[0], [103]) == {(200, 120): [103]}


def test_who_walks_away_from_his_station_or_stands_at_it_hears_his_order_again():
    strikes = on_the_way(range(101, 104), route=[(200, 100)])
    squad = strikes.squads[0]
    strikes._stations(picture({101: (190, 100), 102: (197, 100)}), squad, [101, 102])
    assert strikes.again == set()
    gone = {101: (190 - strike.BACK, 100), 102: (197 - strike.BACK - 1, 100)}
    strikes._stations(picture(gone), squad, [101, 102])
    assert strikes.again == {102}
    strikes.again = set()
    strikes._stations(picture(gone, idle=[101]), squad, [101, 102])
    assert strikes.again == {101}, "102 has heard it"


def test_most_of_them_keep_on_while_some_tear_down_what_lies_beside_the_way():
    farms = [house(30 + n, FARM, (150 + 11 * n, 105)) for n in range(6)]
    men = {101 + n: (150 + 6 * n, 103) for n in range(10)}
    orders = told(on_the_way(men).decide(picture(men, houses=farms)))
    at_farms = sum(n for (verb, _what), n in orders.items() if verb == "raze")
    assert at_farms == 2, "a fifth of them at most"
    assert orders[("move", (200, 100))] == 8


# --- what it costs, and when they leave ---


def test_what_his_shooters_take_off_them_depends_on_how_far_they_are_from_the_lord():
    s = picture(foes=garrison(archers=10, spearmen=5, slingers=10))
    hurt = strike.Strikes._hurt(s, HIS)
    assert hurt == {"inside": 120.0, "ring": 54.0, "outside": 0.0}
    assert [strike.part(n) for n in (0, 17, 18, 23, 24)] == [
        "inside",
        "inside",
        "ring",
        "ring",
        "outside",
    ]
    assert strike.Strikes._blades(s, HIS) == 5


def test_they_go_at_the_houses_that_stand_together():
    group, first, costs = strike.Strikes()._group(
        {
            h.number: h
            for h in [
                house(1, MARKET, (225, 90)),
                house(2, GRANARY, (225, 96)),
                house(3, HOVEL, (260, 100)),
            ]
        },
        (243, 102),
        (215, 95),
        12,
        180000,
        {"inside": 120.0, "ring": 54.0, "outside": 0.0},
    )
    assert group == {1, 2} and first in group and costs > 0


def test_with_little_health_left_they_leave_while_they_can():
    strikes, houses = strike.Strikes(), {1: house(1, HOVEL, (250, 100))}
    hurt = {"inside": 120.0, "ring": 54.0, "outside": 0.0}
    here, lord = (228, 102), (243, 102)
    fresh = strikes._group(houses, lord, here, 12, 180000, hurt)
    assert fresh[0] == {1}
    spent = strikes._group(houses, lord, here, 12, 50000, hurt)
    assert spent[0] == set(), "110 gold against twelve men who would come out"
    # men who would not come out all the same go on
    lost = strikes._group(houses, lord, here, 12, 12000, hurt)
    assert lost[0] == {1}


def test_the_health_of_her_men_is_what_her_own_list_shows():
    s = picture({101: HOME, 102: HOME}, health={101: 4000})
    assert strike.Strikes._health(s, [101, 102]) == 4000 + strike.FIGHT["health"][ASSASSIN]


def test_when_the_group_is_down_and_they_are_too_few_for_the_next_they_leave():
    men = ring(12, (229, 104))
    strikes, foes = squad_at_work(men), garrison(archers=12, slingers=10)
    first = {what for _verb, what in told(strikes.decide(picture(men, foes=foes)))}
    squad = strikes.squads[0]
    assert squad.inside and squad.group == first
    left, worn = [h for h in CASTLE if h.number not in first], dict.fromkeys(men, 4600)
    # what they are at they finish, however few they are
    s = picture(men, foes=foes, health=worn, tick=LATE + 30)
    assert {what for _verb, what in told(strikes.decide(s))} == first
    s = picture(men, foes=foes, houses=left, health=worn, tick=LATE + 60)
    ((units, verb, tile, why, _enemy),) = strikes.decide(s)
    assert (len(units), verb, why) == (12, "move", "strike_leaves")
    assert not squad.inside and squad.done and squad.group == set()
    assert strike.apart(tile, (243, 102)) == strike.RING + strike.AWAY
    # with all of their health they go on to the next group
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=foes))
    fresh = strikes.decide(picture(men, foes=foes, houses=left, tick=LATE + 60))
    assert {verb for _u, verb, *_rest in fresh} == {"raze"}


def test_the_way_out_leads_straight_away_from_the_lord():
    strikes, foes = strike.Strikes(), garrison(archers=12)
    wide = strike.RING + strike.AWAY
    assert strikes._out(picture(foes=foes), (233, 102)) == (243 - wide, 102)
    assert strikes._out(picture(foes=foes), (243, 112)) == (243, 102 + wide)
    # who stands out of reach stays where he is, and where nobody shoots everybody does
    out = (243 - strike.RING - 3, 102)
    assert strikes._out(picture(foes=foes), out) == out
    assert strikes._out(picture(), (233, 102)) == (233, 102)
    assert strikes._shut(picture(), (100, 100)) == []


def test_out_again_they_tear_down_what_stands_outside():
    men, foes = ring(8, (205, 100)), garrison(archers=12)
    strikes = squad_at_work(men, inside=False, done=True)
    farms = [house(5, FARM, (205, 105)), house(6, FARM, (205, 140))]
    # two of them fell it, and nobody walks off alone
    assert told(strikes.decide(picture(men, foes=foes, houses=farms))) == {("raze", 5): 8}
    # the next one: they go there together
    s = picture(men, foes=foes, houses=farms[1:], tick=LATE + 200)
    ((units, verb, tile, why, _enemy),) = strikes.decide(s)
    assert (len(units), verb, why) == (8, "move", "strike_leaves")
    assert strikes.squads[0].gather == strike.beside((205, 100), farms[1])
    there = ring(8, (205, 135))
    s = picture(there, foes=foes, houses=farms[1:], tick=LATE + 900)
    assert ("raze", 6) in told(strikes.decide(s))


def test_they_go_in_again_when_it_pays():
    men = ring(8, (205, 100))
    strikes = squad_at_work(men, inside=False, done=True)
    strong = garrison(archers=40, slingers=40)
    s = picture(men, foes=strong, houses=NO_FARM)
    assert {verb for _u, verb, *_rest in strikes.decide(s)} == {"move"}
    assert strikes.squads[0].done
    # his shooters are gone: now it does
    s = picture(men, houses=NO_FARM, tick=LATE + 30)
    assert {verb for _u, verb, *_rest in strikes.decide(s)} == {"raze"}
    assert strikes.squads[0].inside and not strikes.squads[0].done


# --- who comes at them ---


def comes(gap, kind=SPEARMAN, nr=500, at=(215, 100)):
    """An enemy who fights hand to hand, so many tiles east of a tile."""
    return {nr: (kind, (at[0] + gap, at[1]))}


def test_whoever_comes_close_is_met_by_the_nearest_and_the_others_go_on():
    men = ring(8, (215, 100))
    strikes = squad_at_work(men)
    before = strikes.decide(picture(men))
    assert {verb for _u, verb, *_rest in before} == {"raze"}
    after = strikes.decide(picture(men, foes=comes(strike.CLOSE), tick=LATE + 30))
    assert told(after).pop(("attack", 500)) == strike.AT_ONE
    assert [why for _u, verb, _w, why, _e in after if verb == "attack"] == ["strike_guards"]
    fight = {nr for units, verb, *_rest in after if verb == "attack" for nr in units}
    # the others stay at what they are at
    was = {nr: what for units, _v, what, *_rest in before for nr in units}
    now = {nr: what for units, verb, what, *_rest in after if verb == "raze" for nr in units}
    assert now == {nr: what for nr, what in was.items() if nr not in fight}


def test_who_is_not_close_yet_is_nobodys_business():
    men = ring(8, (215, 100))
    s = picture(men, foes=comes(strike.CLOSE + 1))
    assert {verb for verb, _what in told(squad_at_work(men).decide(s))} == {"raze"}


def test_nobody_goes_in_to_one_who_stands_near_the_keep():
    # there all of his shooters hit them: only who strikes at them already is fought
    edge = 243 - strike.INSIDE
    men = ring(8, (edge - strike.CLOSE + 1, 102))
    near = {500: (SPEARMAN, (edge, 102))}
    assert ("attack", 500) not in told(squad_at_work(men).decide(picture(men, foes=near)))
    out = {500: (SPEARMAN, (edge - 1, 102))}
    assert ("attack", 500) in told(squad_at_work(men).decide(picture(men, foes=out)))
    men = ring(8, (edge - strike.STRIKES, 102))
    assert ("attack", 500) in told(squad_at_work(men).decide(picture(men, foes=near)))


def test_only_who_is_near_lends_help():
    far = strike.HELP + 1
    men = ring(1, (215, 100)) | ring(4, (215 + strike.CLOSE - strike.HELP, 100), first=110)
    away = ring(4, (215 + strike.CLOSE - far, 100), first=120)
    orders = squad_at_work(men | away).decide(picture(men | away, foes=comes(strike.CLOSE)))
    fight = {nr for units, verb, *_rest in orders if verb == "attack" for nr in units}
    assert len(fight) == strike.AT_ONE and 101 in fight and not fight & set(away)
    alone = ring(1, (215, 100)) | away
    orders = told(squad_at_work(alone).decide(picture(alone, foes=comes(strike.CLOSE))))
    assert orders[("attack", 500)] == 1


def test_against_several_every_one_of_them_gets_his_men_the_nearest_first():
    men = ring(8, (215, 100))
    three = comes(3) | comes(4, nr=501) | comes(5, nr=502) | comes(6, nr=503)
    orders = told(squad_at_work(men).decide(picture(men, foes=three)))
    assert orders == {("attack", 500): 3, ("attack", 501): 3, ("attack", 502): 2}


def test_against_who_is_stronger_than_two_of_them_go_more():
    swordsman, takes = 27, strike.Strikes._takes
    alone = battle.needed({swordsman: 1}, ASSASSIN, strike.FIGHT)
    assert alone == 2 and takes(swordsman) == 3 and takes(SPEARMAN) == strike.AT_ONE
    strong = dict(strike.FIGHT, health={**strike.FIGHT["health"], swordsman: 100000})
    much = battle.needed({swordsman: 1}, ASSASSIN, strong)
    assert much > 3
    old, strike.FIGHT = strike.FIGHT, strong
    try:
        assert takes(swordsman) == strike.math.ceil(strike.SURE * much)
    finally:
        strike.FIGHT = old


def test_they_stay_at_him_until_he_is_gone_or_far_off_again():
    men = ring(3, (215, 100))
    strikes = squad_at_work(men)
    assert told(strikes.decide(picture(men, foes=comes(5)))) == {("attack", 500): 3}
    # another one comes nearer: nobody changes sides
    both = comes(strike.HELP) | comes(3, nr=501)
    assert told(strikes.decide(picture(men, foes=both, tick=LATE + 30))) == {("attack", 500): 3}
    back = picture(men, foes=comes(strike.HELP), tick=LATE + 60)
    assert told(strikes.decide(back)) == {("attack", 500): 3}
    off = picture(men, foes=comes(strike.HELP + 1), tick=LATE + 90)
    assert ("attack", 500) not in told(strikes.decide(off))


def test_when_he_has_fallen_they_go_back_to_work():
    men = ring(3, (215, 100))
    strikes = squad_at_work(men)
    assert told(strikes.decide(picture(men, foes=comes(4)))) == {("attack", 500): 3}
    assert {verb for verb, _w in told(strikes.decide(picture(men, tick=LATE + 30)))} == {"raze"}


def test_nobody_goes_at_a_lord_or_at_who_stands_beside_him():
    men = ring(12, (235, 102))
    beside = (243 - strike.LORDS_REACH, 102)
    foes = {500: (SPEARMAN, beside), 501: (ARCHER, (243, 104)), 502: (LORD, (243, 102))}
    orders = squad_at_work(men).decide(picture(men, foes=foes))
    assert not [o for o in orders if o[1] == "attack"]
    farther = {500: (SPEARMAN, (beside[0] - 1, 102))}
    assert [o for o in squad_at_work(men).decide(picture(men, foes=farther)) if o[1] == "attack"]


def test_an_enemy_they_cannot_get_at_is_left_alone():
    men, guards = ring(8, (215, 100)), {500: (SLINGER, (219, 100)), 501: (SPEARMAN, (220, 100))}
    s = picture(men, foes=guards, unreachable={500: (219, 100), 501: (220, 100)})
    assert not [o for o in squad_at_work(men).decide(s) if o[1] == "attack"]
    strikes = squad_at_work(men)
    first = {
        what for _u, verb, what, *_ in strikes.decide(picture(men, foes=guards)) if verb == "attack"
    }
    assert first == {500, 501}
    assert not [o for o in strikes.decide(dict(s, tick=LATE + 30)) if o[1] == "attack"]


# --- his shooters ---


def test_a_shooter_out_of_the_castle_is_silenced_by_one_man():
    men = ring(4, (227, 112))
    slinger = {500: (SLINGER, (222, 112))}
    orders = told(squad_at_work(men).decide(picture(men, foes=slinger)))
    assert orders == {("attack", 500): 1, ("raze", 1): 3}


def test_his_shooters_around_the_keep_are_nobodys_goal():
    # in seven trials nobody ever got at one of them there
    men = ring(8, (243 - strike.INSIDE - 1, 102))
    at_the_keep = {500: (SLINGER, (243 - strike.INSIDE, 102)), 501: (ARCHER, (240, 104))}
    orders = squad_at_work(men).decide(picture(men, foes=at_the_keep))
    assert not [o for o in orders if o[1] == "attack"]


# --- the houses ---


def test_how_many_blows_a_house_takes():
    kinds = (FARM, HOVEL, GRANARY, BARRACKS)
    assert [strike.blows_for(house(1, kind, (0, 0))) for kind in kinds] == [2, 2, 5, 8]
    # one that is known to have less left takes fewer
    assert strike.blows_for(house(1, GRANARY, (0, 0), health=90)) == 2


def test_when_a_house_falls():
    assert strike.falls([0], 5) == 5 * strike.ROUND
    assert strike.falls([0] * 5, 5) == strike.ROUND
    assert strike.falls([0, 0], 5) == 2.5 * strike.ROUND
    # the second one comes after two blows of the first: three are left for two men
    assert strike.falls([2 * strike.ROUND, 0], 5) == 3.5 * strike.ROUND
    # one who comes too late for the last blow helps nothing
    assert strike.falls([0, 10 * strike.ROUND], 5) == 5 * strike.ROUND


def test_all_of_them_are_at_houses_that_stand_together():
    men = ring(12, (236, 121))
    pair = [house(1, GRANARY, (232, 116)), house(8, HOVEL, (238, 117))]
    orders = told(squad_at_work(men).decide(picture(men, houses=[*pair, *CASTLE[1:]])))
    assert set(orders) == {("raze", 1), ("raze", 8)} and sum(orders.values()) == 12
    # five blows fell the granary, two the hovel; who is too many for them lends a hand
    fewer = ring(7, (236, 121))
    orders = told(squad_at_work(fewer).decide(picture(fewer, houses=[*pair, *CASTLE[1:]])))
    assert orders == {("raze", 1): 5, ("raze", 8): 2}


def test_a_man_alone_goes_at_the_house_he_can_finish_soon():
    man = ring(1, (240, 124))
    near, far = (238, 118), (252, 118)
    whole = [house(1, GRANARY, near), house(2, GRANARY, far)]
    assert told(squad_at_work(man).decide(picture(man, houses=whole, lord=None))) == {
        ("raze", 1): 1
    }
    cracked = [whole[0], house(2, GRANARY, far, health=100)]
    assert told(squad_at_work(man).decide(picture(man, houses=cracked, lord=None))) == {
        ("raze", 2): 1
    }


def test_a_man_stays_at_his_house_though_a_better_one_comes_up():
    man, farm = ring(1, (228, 100)), [house(5, FARM, (230, 100))]
    strikes = squad_at_work(man)
    assert told(strikes.decide(picture(man, houses=farm))) == {("raze", 5): 1}
    more = [*farm, house(1, GRANARY, (222, 100), health=60)]
    assert told(strikes.decide(picture(man, houses=more, tick=LATE + 30))) == {("raze", 5): 1}


def test_so_many_new_goals_at_one_look():
    number = strike.GOALS + 3
    many = {n: house(n, HOVEL, (222, 100 + 6 * n)) for n in range(number)}
    men = {101 + n: (221, 100 + 6 * n) for n in range(number)}
    strikes = squad_at_work(men)
    strikes._work(picture(men), strikes.squads[0], many)
    assert len(set(strikes.goal.values())) == strike.GOALS
    # as many as may have a goal at a time
    strikes = squad_at_work(men)
    strikes._work(picture(men), strikes.squads[0], many, most=2)
    assert len(strikes.goal) == 2


def test_a_house_beside_the_lord_is_left_alone():
    men = ring(6, (236, 118))
    beside = [house(1, GRANARY, (249, 100)), house(2, HOVEL, (228, 88))]
    assert ("raze", 1) in told(squad_at_work(men).decide(picture(men, houses=beside)))
    nearer = [house(1, GRANARY, (248, 100)), house(2, HOVEL, (228, 88))]
    assert set(told(squad_at_work(men).decide(picture(men, houses=nearer)))) == {("raze", 2)}


def test_who_has_nothing_to_do_lends_a_hand():
    men = ring(8, (225, 100))
    one = [house(1, GRANARY, (232, 112))]
    orders = told(squad_at_work(men).decide(picture(men, houses=one)))
    assert orders == {("raze", 1): 8}


def test_a_felled_house_is_counted_and_its_men_go_on():
    men = ring(5, (231, 112))
    strikes = squad_at_work(men)
    assert ("raze", 1) in told(strikes.decide(picture(men)))
    left = [h for h in CASTLE if h.number != 1]
    orders = told(strikes.decide(picture(men, houses=left, tick=LATE + 90)))
    assert strikes.tally["razed"] == {GRANARY: 1} and ("raze", 1) not in orders and orders
    # one that vanishes while nobody stands at it was not felled by them
    away = ring(5, (200, 100))
    strikes = squad_at_work(away)
    goal = next(what for _verb, what in told(strikes.decide(picture(away))))
    strikes.decide(picture(away, houses=[h for h in CASTLE if h.number != goal], tick=LATE + 30))
    assert strikes.tally["razed"] == {}


def test_a_number_the_game_gave_to_another_house_is_no_goal_any_more():
    men = ring(5, (231, 112))
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    anew = [house(1, HOVEL, (280, 100)) if h.number == 1 else h for h in CASTLE]
    strikes.decide(picture(men, houses=anew, tick=LATE + 90))
    assert strikes.tally["razed"] == {GRANARY: 1}


def test_a_house_that_burns_needs_nobody():
    men = ring(5, (231, 112))
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    fire = [house(1, GRANARY, (232, 112), burns=True) if h.number == 1 else h for h in CASTLE]
    assert ("raze", 1) not in told(strikes.decide(picture(men, houses=fire, tick=LATE + 30)))
    assert strikes.tally["razed"] == {}


def test_a_house_nobody_gets_at_is_left_alone_for_a_while():
    men, one = ring(5, (231, 112)), [house(1, GRANARY, (232, 112))]
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=one, idle=sorted(men)))
    s = picture(men, houses=one, idle=sorted(men))
    strikes.decide(dict(s, tick=LATE + 30))
    assert ("raze", 1) in told(strikes.decide(dict(s, tick=LATE + 30 + strike.STUCK - 1)))
    late = LATE + 30 + strike.STUCK
    assert ("raze", 1) not in told(strikes.decide(dict(s, tick=late)))
    assert ("raze", 1) not in told(strikes.decide(dict(s, tick=late + strike.AVOIDED - 1, idle=[])))
    assert ("raze", 1) in told(strikes.decide(dict(s, tick=late + strike.AVOIDED, idle=[])))


def test_who_stands_idle_hears_his_order_again():
    men, one = ring(5, (231, 112)), [house(1, GRANARY, (232, 112))]
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=one, idle=[101]))
    assert strikes.again == set()
    heard = {}
    for later in range(10, strike.STUCK, 10):
        strikes.decide(picture(men, houses=one, idle=[101], tick=LATE + later))
        heard[later] = sorted(strikes.again)
    first = 10 + strike.AGAIN
    assert [later for later, who in heard.items() if who == [101]] == [
        first,
        first + strike.AGAIN,
        first + 2 * strike.AGAIN,
    ]
    # he went on in between: his time begins anew
    strikes.decide(picture(men, houses=one, idle=[], tick=LATE + 200))
    strikes.decide(picture(men, houses=one, idle=[101], tick=LATE + 210))
    strikes.decide(picture(men, houses=one, idle=[101], tick=LATE + 209 + strike.AGAIN))
    assert strikes.again == set()


def test_one_who_stands_idle_among_men_at_work_does_not_end_their_work():
    men, one = ring(5, (231, 112)), [house(1, GRANARY, (232, 112))]
    strikes = squad_at_work(men)
    for later in (0, 30, 30 + strike.STUCK, 60 + strike.STUCK):
        orders = told(strikes.decide(picture(men, houses=one, idle=[101], tick=LATE + later)))
        assert orders == {("raze", 1): 5}
    assert strikes.avoided == {}


def test_the_slaves_of_her_places_leave_the_houses_to_them():
    men = ring(5, (215, 100))
    strikes = squad_at_work(men)
    orders = told(strikes.decide(picture(men, foes=comes(4))))
    houses = {what for verb, what in orders if verb == "raze"}
    assert ("attack", 500) in orders and houses
    assert strikes.claims() == dict.fromkeys(houses, 1.0)


# --- when nothing is left ---


def test_with_nothing_left_they_stay_where_nobody_shoots_at_them():
    men = ring(8, (230, 112))
    strikes = squad_at_work(men)
    ((units, verb, tile, why, _enemy),) = strikes.decide(picture(men, houses=()))
    assert (len(units), verb, tile, why) == (8, "move", (230, 112), "strike_holds")
    # they stand there with nothing to do: that is no reason to say it again
    strikes.decide(picture(men, houses=(), idle=sorted(men), tick=LATE + 10))
    assert strikes.again == set()
    # they shift by a tile: the order stays the same
    moved = ring(8, (232, 114))
    assert strikes.decide(picture(moved, houses=(), tick=LATE + 30))[0][2] == (230, 112)
    # an archer beside his lord: off to where he does not reach them
    archer = {500: (ARCHER, (243, 104))}
    ((_units, verb, tile, why, _enemy),) = strikes.decide(
        picture(moved, foes=archer, houses=(), tick=LATE + 60)
    )
    assert (verb, why) == ("move", "strike_leaves")
    assert strike.apart(tile, (243, 102)) == strike.RING + strike.AWAY


def two_castles():
    theirs = [house(20 + n, GRANARY, (100 + 10 * n, 320), owner=OTHER) for n in range(3)]
    return dict(houses=[h for h in theirs], enemies=[HIS, OTHER])


def test_when_his_castle_is_down_all_but_two_go_on_to_the_next_enemy():
    men = ring(4, (230, 112)) | ring(4, (238, 108), first=110)
    strikes = squad_at_work(men)
    s = picture(men, **two_castles())
    orders = strikes.decide(s)
    by_why = {why: (units, enemy) for units, _v, _w, why, enemy in orders}
    assert by_why["strike_holds"] == ([110, 111], HIS), "the two nearest to his keep stay"
    units, enemy = by_why["strike_gathers"]
    assert (sorted(units), enemy) == ([101, 102, 103, 104, 112, 113], OTHER)
    onward = strikes.squads[1]
    assert strikes.sent == [onward] and strikes.tally["sent"] == 0, "nobody new set off"
    assert strikes.struck() == {HIS: 2, OTHER: 6}
    assert onward.far >= strike.apart(s["positions"][101], onward.gather) > 0
    # what he builds anew is still felled by the two
    new = [house(9, HOVEL, (225, 112)), *s["houses"].values()]
    later = told(strikes.decide(picture(men, houses=new, enemies=[HIS, OTHER], tick=LATE + 30)))
    assert later[("raze", 9)] == strike.STAY


@pytest.mark.parametrize("number, goes", [(7, False), (8, True)])
def test_fewer_than_a_strike_and_two_stay_together(number, goes):
    men = ring(number, (230, 112))
    strikes = squad_at_work(men)
    strikes.decide(picture(men, **two_castles()))
    assert (len(strikes.squads) == 2) is goes


def test_nobody_goes_on_to_an_enemy_without_houses():
    men = ring(8, (230, 112))
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men, houses=(), enemies=[HIS, OTHER]))
    assert [o[3] for o in orders] == ["strike_holds"] and len(strikes.squads) == 1


def test_what_he_builds_anew_they_fell():
    men = ring(8, (230, 112))
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=()))
    new = [house(9, HOVEL, (225, 112))]
    assert told(strikes.decide(picture(men, houses=new, tick=LATE + 500))) == {("raze", 9): 8}


# --- losses, a load, and what others see of it ---


def test_the_fallen_are_counted_and_a_squad_without_men_is_gone():
    men = ring(6, (231, 112))
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    three = ring(3, (231, 112))
    strikes.decide(picture(three, tick=LATE + 30))
    assert strikes.tally["lost"] == 3 and strikes.struck() == {HIS: 3}
    assert strikes.decide(picture({}, tick=LATE + 60)) == []
    assert strikes.tally["lost"] == 6 and strikes.struck() == {} and strikes.claims() == {}


def test_assassins_she_finds_in_the_field_are_on_a_strike():
    men = ring(6, (225, 112)) | ring(2, HOME, first=200)
    strikes = strike.Strikes()
    orders = strikes.decide(picture(men))
    assert strikes.out == set(range(101, 107)) and "raze" in {o[1] for o in orders}
    assert strikes.tally["sent"] == 0
    # later on nobody is taken for one who set off: he is on his way to an ally, say
    strikes = strike.Strikes()
    strikes.decide(picture(ring(3, HOME)))
    strikes.decide(picture(ring(3, (225, 112)), tick=LATE + 30))
    assert strikes.out == set()


def test_without_the_list_of_buildings_nobody_gets_a_new_order():
    men = ring(6, (231, 112))
    strikes = squad_at_work(men)
    strikes.decide(picture(men))
    before = dict(strikes.goal)
    assert strikes.decide(picture(men, tick=LATE + 30) | {"houses": None}) == []
    assert strikes.goal == before and strikes.out == set(men)
