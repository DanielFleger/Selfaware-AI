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


# --- what no test had noticed when it was broken on purpose (reihenweise_kaputt.py, 26.12.2026) ---


def test_how_far_a_tile_is_from_a_house_and_where_one_stands_beside_it():
    at = house(1, HOVEL, (10, 20))  # its tiles: 10 to 13 and 20 to 23
    tiles = ((9, 20), (14, 20), (10, 19), (10, 24), (13, 23), (5, 30))
    assert [strike.off(tile, at) for tile in tiles] == [1, 1, 1, 1, 0, 7]
    assert strike.middle(at) == (12, 22)
    assert strike.beside((0, 0), at) == (9, 19) and strike.beside((30, 22), at) == (14, 22)


def test_the_part_of_his_castle_is_where_they_stand_who_come_from_outside():
    # a house of four tiles, so many tiles east of the lord: they stand behind it
    zones = {
        away: strike.zone((100, 100), house(1, HOVEL, (100 + away, 100)))
        for away in (13, 14, 19, 20)
    }
    assert zones == {13: "inside", 14: "ring", 19: "ring", 20: "outside"}


def test_his_shooters_and_spearmen_become_more_and_nobody_else():
    his = strike.grown({ARCHER: 6, SPEARMAN: 3, 27: 2}, 1000, 3700)
    assert his == {ARCHER: 12, SPEARMAN: 17, 27: 2}
    s = picture(foes=garrison(archers=6, spearmen=3), tick=1000)
    now, then = strike.Strikes._hurt(s, HIS), strike.Strikes._hurt(s, HIS, 3700)
    assert then["ring"] == 2 * now["ring"] > 0
    assert (strike.Strikes._blades(s, HIS), strike.Strikes._blades(s, HIS, 3700)) == (3, 17)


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
    men = ring(6, (150, 100)) | ring(6, HOME, first=201)
    strikes.decide(picture(men, tick=LATE + 30))
    assert strikes.sent == [] and strikes.waits(picture(men)) == list(range(201, 207))
    # two enemies: the one nobody is out against comes first, though he is farther off
    theirs = [house(20 + n, GRANARY, (100 + 10 * n, 320), owner=OTHER) for n in range(3)]
    both = picture(houses=[*CASTLE, *theirs], enemies=[OTHER, HIS], struck={HIS: 2})
    both["defence_kinds"] = {HIS: {}, OTHER: {}}
    assert strike.Strikes().offer(both)[0] == OTHER
    # and one without a keep is none
    assert strike.Strikes().offer(picture(enemies=[9, HIS]))[0] == HIS


def test_one_enemy_of_two_who_comes_at_her_keep_is_enough_to_stay():
    s = picture(range(101, 107), approaching={HIS: 0, OTHER: 3})
    assert strike.Strikes().decide(s) == []


def test_after_a_restart_each_of_them_is_on_a_strike_against_the_nearest_enemy():
    men = ring(3, (150, 100)) | ring(3, (100, 280), first=111) | ring(2, HOME, first=200)
    theirs = [house(20 + n, GRANARY, (100 + 10 * n, 320), owner=OTHER) for n in range(3)]
    near = {101: (171, 100), 102: (171, 100), 103: (171, 100)}  # nearer to his keep than to hers
    strikes = strike.Strikes()
    strikes.decide(picture(men | near, houses=[*CASTLE, *theirs], enemies=[HIS, OTHER, 9]))
    assert {squad.enemy: squad.units for squad in strikes.squads} == {
        HIS: [101, 102, 103],
        OTHER: [111, 112, 113],
    }
    assert not any(squad.inside for squad in strikes.squads), "they are still on their way"


def test_a_house_that_falls_frees_its_own_men_only():
    houses = [house(1, GRANARY, (232, 112)), house(8, GRANARY, (232, 118))]
    men = {101: (231, 112), 102: (222, 112), 103: (236, 118)}
    strikes = squad_at_work(men)
    strikes.goal = {101: ("house", 1), 102: ("house", 1), 103: ("house", 8)}
    strikes.house = {h.number: h for h in houses}
    strikes._look(picture(men, houses=houses[1:]))
    # one of its men stood at it, the other one was still on his way
    assert strikes.goal == {103: ("house", 8)} and strikes.tally["razed"] == {GRANARY: 1}
    # somebody else's man who stands beside it did not fell it
    strikes = squad_at_work(men)
    strikes.goal, strikes.house = {102: ("house", 1), 103: ("house", 8)}, dict(strikes.house)
    strikes.house = {h.number: h for h in houses}
    strikes._look(picture(men | {103: (231, 112)}, houses=houses[1:]))
    assert strikes.goal == {103: ("house", 8)} and strikes.tally["razed"] == {}


def test_a_house_the_lord_comes_to_is_left_at_once():
    men = ring(4, (236, 121))
    pair = [house(1, GRANARY, (232, 116)), house(8, HOVEL, (238, 117))]
    strikes = squad_at_work(men)
    strikes.goal = {101: ("house", 1), 102: ("house", 1), 103: ("house", 8), 104: ("house", 8)}
    strikes.house, strikes.squads[0].group = {h.number: h for h in pair}, {1, 8}
    lord = (246, 119)  # five tiles from the hovel's side, eleven from the granary
    orders = told(strikes.decide(picture(men, houses=pair, lord=lord)))
    assert orders == {("raze", 1): 4}


def test_a_man_who_went_on_in_between_has_his_time_anew():
    men, one = ring(5, (231, 112)), [house(1, GRANARY, (232, 112))]
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=one))
    for later in (10, 10 + strike.AGAIN):
        strikes.decide(picture(men, houses=one, idle=[101], tick=LATE + later))
    assert strikes.again == {101}
    strikes.decide(picture(men, houses=one, tick=LATE + 100))
    strikes.decide(picture(men, houses=one, idle=[101], tick=LATE + 110))
    strikes.decide(picture(men, houses=one, idle=[101], tick=LATE + 109 + strike.AGAIN))
    assert strikes.again == set()


def test_a_house_nobody_gets_at_outside_is_left_for_the_next_one():
    men = ring(4, (210, 104))
    farms = [house(5, FARM, (205, 105)), house(6, FARM, (205, 116))]
    strikes = squad_at_work(men, inside=False, done=True)
    strikes.decide(picture(men, houses=farms))
    strikes.goal = {nr: ("house", 5) for nr in men}
    for later in (10, 10 + strike.STUCK):
        orders = told(strikes.decide(picture(men, houses=farms, idle=[*men], tick=LATE + later)))
    assert orders == {("raze", 6): 4}
    # men at work elsewhere do not make it one they get at
    strikes = squad_at_work(men, inside=False, done=True)
    strikes.goal = {101: ("house", 5), 102: ("house", 5), 103: ("house", 6), 104: ("house", 6)}
    strikes.house = {h.number: h for h in farms}
    for later in (10, 10 + strike.STUCK):
        strikes._look(picture(men, houses=farms, idle=[101, 102], tick=LATE + later))
    assert set(strikes.avoided) == {("house", 5)} and set(strikes.goal) == {103, 104}


def test_one_who_stood_idle_too_long_hears_his_order_again_later():
    men, one = ring(5, (231, 112)), [house(1, GRANARY, (232, 112))]
    strikes = squad_at_work(men)
    strikes.decide(picture(men, houses=one))
    for later in (10, 10 + strike.STUCK, 20 + strike.STUCK, 20 + strike.STUCK + strike.AGAIN):
        strikes.decide(picture(men, houses=one, idle=[101], tick=LATE + later))
    assert strikes.again == {101}


def test_who_stands_beside_one_of_two_lords_is_nobodys_goal():
    s = picture(foes={500: (SPEARMAN, (243, 104)), 501: (SPEARMAN, (200, 100))})
    s["lord_tiles"][OTHER] = FAR
    assert set(strike.Strikes()._foes(s)) == {501}


def test_who_has_nothing_to_do_goes_to_the_nearest_of_those_at_work():
    houses = [house(1, HOVEL, (226, 100)), house(8, HOVEL, (226, 112))]
    men = {101: (225, 100), 102: (205, 100), 103: (225, 112), 104: (225, 112), 105: (225, 101)}
    strikes = squad_at_work(men)
    strikes.house, strikes.squads[0].group = {h.number: h for h in houses}, {1, 8}
    strikes.goal = {101: ("house", 1), 102: ("house", 1), 103: ("house", 8), 104: ("house", 8)}
    # both hovels have as many men as they take blows: he helps where somebody is one tile away
    assert told(strikes.decide(picture(men, houses=houses))) == {("raze", 1): 3, ("raze", 8): 2}


def test_they_choose_their_way_anew_only_while_all_of_them_are_far_from_him():
    edge = 243 - strike.RING - strike.AWAY - strike.STAGE
    for first, anew in ((edge, False), (edge - 1, True)):
        men = ring(5, (120, 102)) | {200: (first, 102)}
        strikes = on_the_way(men, tick=LATE - strike.PLANS)
        strikes.decide(picture(men, houses=NO_FARM))
        assert (strikes.squads[0].planned == LATE) is anew, first
    # when the way left is shorter than the one they had, the time they may take begins anew
    for far, sent in ((5000, LATE), (10, LATE - strike.PLANS)):
        strikes = on_the_way(men, tick=LATE - strike.PLANS)
        strikes.squads[0].far = far
        strikes.decide(picture(men, houses=NO_FARM))
        assert strikes.squads[0].sent == sent and strikes.squads[0].far <= far


def test_who_is_at_work_beside_the_way_has_not_gathered():
    farm = [house(5, FARM, (201, 104))]
    men = ring(7, (199, 100)) | {110: (200, 103)} | ring(2, (120, 100), first=120)
    strikes = on_the_way(men)
    strikes.goal, strikes.house = {110: ("house", 5)}, {5: farm[0]}
    strikes.decide(picture(men, houses=[*NO_FARM, *farm]))
    assert not strikes.squads[0].inside, "seven of ten stand there"


def test_with_houses_outside_only_there_is_no_place_to_go_in_from():
    s = picture(range(101, 107), houses=[house(5, FARM, (205, 100))])
    assert strike.Strikes()._route(s, list(range(101, 107)), HIS)[0] == [(204, 100)]


def test_the_way_is_reckoned_with_who_stands_there_when_they_come():
    strikes, asked = strike.Strikes(), []

    def hurt(s, enemy, then=None):
        asked.append(then)
        return strike.Strikes._hurt(s, enemy, then)

    strikes._hurt = hurt
    strikes._route(picture(range(101, 107), foes=garrison(archers=6)), list(range(101, 107)), HIS)
    assert LATE + strike.apart(HOME, (243, 102)) * strike.WALK in asked


def test_their_ways_keep_out_of_reach_of_his_shooters():
    strikes, s = strike.Strikes(), picture(foes=garrison(archers=12), enemies=[HIS, 9])
    reach = strike.RING + 2
    square = {
        (243 + x, 102 + y) for x in range(-reach, reach + 1) for y in range(-reach, reach + 1)
    }
    assert set(strikes._shut(s, HOME)) == square
    # who stands in reach already comes no nearer
    near = strikes._shut(s, (243 - 10, 102))
    assert {max(abs(x - 243), abs(y - 102)) for x, y in near} == set(range(10))
    # and out of there it goes first of all
    assert strikes._out(s, (243 - reach, 102)) == (243 - strike.RING - strike.AWAY, 102)
    men = ring(8, (233, 102))
    route, _far = strikes._route(dict(s, positions=men), sorted(men), HIS)
    assert route[0] == (243 - strike.RING - strike.AWAY, 102)


HURT = {"inside": 120.0, "ring": 54.0, "outside": 0.0}


def test_men_who_do_not_live_to_finish_count_for_a_part():
    houses, lord, at = {1: house(1, GRANARY, (252, 100))}, (243, 102), (262, 102)
    played = strike.Strikes()._played
    whole = played(houses, lord, at, 12, 180000, HURT)
    few = played(houses, lord, at, 2, 3000, HURT)
    assert whole > houses[1].worth > few > 0


def test_what_a_group_costs_them():
    """From outside to a hovel in the ring: one tile of the way and the blows in the ring - and for each of his spearmen who
    comes out the time it takes to fell him, where they come nearest to the lord."""
    lord, here = (100, 100), (130, 100)
    hovel = {1: house(1, HOVEL, (119, 98))}
    assert strike.beside(here, hovel[1]) == (123, 100)
    group = strike.Strikes()._group
    work = strike.ROUND * strike.WORK
    quiet = group(hovel, lord, here, 2, 20000, HURT)
    assert quiet[0] == {1} and quiet[2] == pytest.approx((strike.WALK + work) * HURT["ring"])
    fought = group(hovel, lord, here, 2, 200000, HURT, 4)
    assert fought[0] == {1}
    assert fought[2] - quiet[2] == pytest.approx(4 * strike.SORTIE / 2 * HURT["ring"])
    # five hovels for two men: three rounds, and twice from one to the next
    five = {n: house(n, HOVEL, (119, 90 + 4 * n)) for n in range(5)}
    lone = {n: h for n, h in five.items() if n < 2}
    more = group(five, lord, here, 2, 400000, HURT)[2] - group(lone, lord, here, 2, 400000, HURT)[2]
    assert more >= 2 * strike.AROUND * strike.WALK * HURT["ring"]


def test_on_the_way_to_the_next_house_outside_they_keep_to_their_choice():
    men, farms = ring(8, (205, 100)), [house(6, FARM, (205, 140)), house(7, FARM, (205, 180))]
    strikes = squad_at_work(men, inside=False, done=True)
    s = picture(men, houses=farms)
    first = strikes.decide(s)[0][2]
    squad = strikes.squads[0]
    assert squad.gather == strike.beside((205, 100), farms[0]), "the nearer one"
    # another one comes up on their other side: they go on to the one they chose
    more = [*farms, house(8, FARM, (205, 70))]
    walked = ring(8, (205, 104))
    strikes.decide(picture(walked, houses=more, tick=LATE + 30))
    assert squad.gather == strike.beside((205, 100), farms[0]) and first == squad.route[0]
    late = LATE + int(2 * squad.far * strike.WALK) + strike.WAIT + 1
    strikes.decide(picture(ring(8, (205, 96)), houses=more, tick=late))
    assert squad.gather == strike.beside((205, 96), more[2]), "they came nowhere: another choice"


def test_who_walks_away_step_by_step_hears_his_order_again():
    strikes = on_the_way([101], route=[(200, 100)])
    for x in (185, 184, 183, 182):
        strikes._stations(picture({101: (x, 100)}), strikes.squads[0], [101])
        assert strikes.again == set()
    strikes._stations(picture({101: (181, 100)}), strikes.squads[0], [101])
    assert strikes.again == {101}


def test_they_go_on_to_the_nearest_of_the_other_enemies():
    men = ring(8, (230, 112))
    strikes = squad_at_work(men)
    s = picture(men, **two_castles())
    s["enemies"], s["keeps"][6] = [HIS, 6, OTHER], (400, 400)
    s["houses"][40] = house(40, GRANARY, (400, 390), owner=6)
    strikes.decide(s)
    assert [squad.enemy for squad in strikes.squads] == [HIS, OTHER]


def test_the_nearest_of_them_turn_on_who_comes_close_and_no_more_than_it_takes():
    men = {101: (209, 100), 102: (213, 100), 103: (214, 100), 104: (215, 100), 105: (213, 101)}
    strikes = squad_at_work(men)
    for later in (0, 30, 60):
        orders = strikes.decide(picture(men, foes=comes(strike.CLOSE), tick=LATE + later))
        fight = [units for units, verb, *_rest in orders if verb == "attack"]
        assert fight == [[102, 103, 104]]


def test_who_is_at_a_house_already_counts():
    houses = {1: house(1, GRANARY, (226, 100)), 8: house(8, HOVEL, (226, 105))}
    men = ring(5, (225, 102)) | {110: (225, 104)}
    strikes = squad_at_work(men)
    strikes.goal = {nr: ("house", 1) for nr in range(101, 106)}
    strikes._work(picture(men), strikes.squads[0], houses)
    assert strikes.goal[110] == ("house", 8)


def test_what_they_bring_counts_by_the_time_it_takes_them():
    # a hovel of 110 gold falls to one man in two rounds, a granary of 250 in five
    houses = {1: house(1, GRANARY, (226, 100)), 8: house(8, HOVEL, (220, 100))}
    man = {101: (225, 102)}
    strikes = squad_at_work(man)
    strikes._work(picture(man), strikes.squads[0], houses)
    assert strikes.goal[101] == ("house", 8)


def test_two_men_between_two_hovels_take_one_each():
    houses = {1: house(1, HOVEL, (226, 100)), 8: house(8, HOVEL, (220, 100))}
    men = {101: (225, 102), 102: (225, 102)}
    strikes = squad_at_work(men)
    strikes._work(picture(men), strikes.squads[0], houses)
    assert {what for _house, what in strikes.goal.values()} == {1, 8}


@pytest.mark.parametrize(
    "foes, stay",
    [
        ({}, True),
        ({500: (ARCHER, (250, 100))}, False),  # he sees them and reaches them
        ({500: (SPEARMAN, (250, 100))}, True),
        # the archer reaches them, and nobody is near enough to see them
        ({500: (ARCHER, (230 + strike.SEEN + 1, 100))}, True),
        ({500: (ARCHER, (230 + strike.SEEN + 1, 100)), 501: (SPEARMAN, (240, 100))}, False),
        # somebody sees them, and the archer does not reach so far
        ({500: (ARCHER, (230 + strike.BOW_REACH + 1, 100)), 501: (SPEARMAN, (240, 100))}, True),
    ],
)
def test_with_nothing_to_do_they_stand_where_no_archer_shoots_at_them(foes, stay):
    men = ring(4, (230, 100))
    strikes = squad_at_work(men)
    s = picture(men, foes=foes, lord=None)
    assert strikes._stay(s, strikes.squads[0]) == ((230, 100) if stay else (200, 100))


# --- an enemy who is beaten while they are out against him (the eleventh checker's R1, 26.12.2026) ---

BEATEN = {
    "keeps": {ME: HOME, OTHER: FAR},
    "enemies": [OTHER],
    "lord_tiles": {},
    "defence_kinds": {},
}
THEIRS = [house(21, GRANARY, (112, 322), owner=OTHER), house(22, MARKET, (90, 338), owner=OTHER)]


@pytest.mark.parametrize("where", ["on the way", "inside", "done"])
def test_when_their_enemy_is_beaten_they_go_on_to_the_next_one(where):
    men = ring(8, (232, 110))
    strikes = squad_at_work(men, inside=where == "inside", done=where == "done")
    strikes.decide(picture(men, tick=LATE))
    after = strikes.decide(picture(men, houses=THEIRS, tick=LATE + 40, **BEATEN))
    assert {enemy for *_rest, enemy in after} == {OTHER}
    assert [(squad.enemy, squad.units) for squad in strikes.squads] == [(OTHER, sorted(men))]
    assert strikes.sent == strikes.squads and strikes.tally["lost"] == 0
    assert not any(goal[0] == "house" and goal[1] < 20 for goal in strikes.goal.values())


@pytest.mark.parametrize("still", [{"keeps": {ME: HOME, HIS: KEEP}}, {"enemies": [HIS]}, {}])
def test_with_nobody_left_to_go_at_they_are_her_fighters_at_home_again(still):
    men = ring(8, (232, 110))
    strikes = squad_at_work(men)
    strikes.decide(picture(men, tick=LATE))
    gone = {"keeps": {ME: HOME}, "enemies": [], "lord_tiles": {}, "defence_kinds": {}, **still}
    seen = picture(men, tick=LATE + 40, **gone)  # his houses still stand there
    assert strikes.decide(seen) == [] and strikes.squads == []
    assert strikes.out == set() and sorted(strikes.waits(seen)) == sorted(men)
    assert strikes.goal == {}


def test_too_few_for_a_strike_go_home_when_their_enemy_is_beaten():
    for number, on in ((strike.SMALLEST - 1, False), (strike.SMALLEST, True)):
        men = ring(number, (232, 110))
        strikes = squad_at_work(men)
        strikes.decide(picture(men, tick=LATE))
        strikes.decide(picture(men, houses=THEIRS, tick=LATE + 40, **BEATEN))
        assert bool(strikes.squads) == on


def test_an_enemy_whose_lord_is_not_seen_is_not_beaten():
    men = ring(8, (232, 110))
    strikes = squad_at_work(men)
    strikes.decide(picture(men, lord=None, tick=LATE))
    assert [squad.enemy for squad in strikes.squads] == [HIS]


def test_their_way_begins_on_a_tile_somebody_can_stand_on():
    # the eleventh checker (26.12.2026): 29 tiles straight away from his lord may lie a rock, a river or the edge of the map
    strikes, wide = strike.Strikes(), strike.RING + strike.AWAY
    foes, here, out = {500: (ARCHER, (240, 104))}, (233, 102), (243 - wide, 102)
    shut = {(out[0], y) for y in range(95, 108)}
    seen = picture(foes=foes, stands=lambda tile: tile not in shut)
    assert strikes._out(seen, here) == (out[0], 108)
    assert strikes._out(picture(foes=foes, stands=lambda tile: False), here) == here
    assert strikes._out(picture(foes=foes, stands=lambda tile: True), here) == out


def test_her_own_squads_and_those_of_her_allies_at_an_enemy_count_together():
    # six of hers are on their way to him, and so many of an ally's
    foes = garrison(archers=16, spearmen=8)
    strikes = strike.Strikes()
    size = strikes.size(picture(foes=foes), HIS)
    assert size > strike.SMALLEST + 1
    strikes.squads = [strike.Squad(range(6), HIS, [(200, 100)], LATE)]
    assert strikes.offer(picture(foes=foes)) == (HIS, max(strike.SMALLEST, size - 6))
    for theirs, offer in ((size - 7, (HIS, strike.SMALLEST)), (size - 6, None)):
        strikes.offered = None
        assert strikes.offer(picture(foes=foes, struck={HIS: theirs})) == offer


# --- what the automatic run of 26.12.2026 found nobody watching (reihenweise_kaputt_strike_lauf2.txt) ---


def test_the_nearest_ones_meet_him_whatever_their_numbers():
    east = 215 + strike.CLOSE
    men = {101: (east - strike.HELP, 100), **ring(3, (215, 100), first=102)}
    strikes = squad_at_work(men)
    orders = strikes.decide(picture(men, foes=comes(strike.CLOSE)))
    assert [units for units, verb, *_rest in orders if verb == "attack"] == [[102, 103, 104]]


def test_on_their_way_they_leave_alone_what_stands_in_reach_of_his_shooters():
    lord = (243, 102)
    at = (lord[0] - strike.RING - 4, lord[1])
    hovel = house(30, HOVEL, (lord[0] - strike.RING + 3, lord[1]))
    farm = house(31, FARM, (at[0] - 6, lord[1] + 8))
    assert (strike.zone(lord, hovel), strike.zone(lord, farm)) == ("ring", "outside")
    men = ring(10, at)
    route = [(at[0], lord[1] - 60)]
    assert "raze" not in {
        verb for verb, _what in told(on_the_way(men, route).decide(picture(men, houses=[hovel])))
    }
    orders = told(on_the_way(men, route).decide(picture(men, houses=[hovel, farm])))
    assert {what for verb, what in orders if verb == "raze"} == {31}


def test_when_no_house_of_his_can_be_reached_they_stay_where_they_are():
    nowhere = {"around": lambda *_a, **_k: {}, "roads": lambda *_a: {}}
    s = picture(range(101, 110), **nowhere)
    assert strike.Strikes()._gather(s, range(101, 110), HIS, s["houses"]) == HOME


def test_they_leave_the_eyes_of_the_castle_they_come_from_and_stop_before_those_of_the_next():
    # his lord is left there, and an archer stands before the castle of the other one
    archer = (FAR[0] + 20, FAR[1] - 20)
    s = picture(ring(8, (230, 112)), foes={500: (ARCHER, archer)}, **two_castles())
    theirs = {nr: h for nr, h in s["houses"].items() if h.owner == OTHER}
    tile = strike.Strikes()._gather(s, range(101, 109), OTHER, theirs)
    assert strike.apart(tile, archer) == strike.SEEN + strike.SPARE_TILES + 1
    assert strike.apart(tile, s["lord_tiles"][HIS]) > strike.SEEN + strike.SPARE_TILES


def test_outside_they_go_on_to_the_next_farm_when_all_of_them_are_done():
    near, far = house(6, FARM, (205, 100)), house(7, FARM, (205, 180))
    men = {101: (204, 100), **ring(5, (205 - strike.NEAR_BY - 6, 100), first=102)}
    strikes = squad_at_work(men, inside=False, done=True)
    squad = strikes.squads[0]
    before = list(squad.route)
    strikes.decide(picture(men, houses=[near, far]))
    assert {*strikes.goal.values()} == {("house", 6)} and list(squad.route) == before
    strikes.decide(picture(men, houses=[far], tick=LATE + 30))
    assert list(squad.route) != before


def test_a_man_who_turns_from_his_house_on_somebody_has_his_time_anew():
    men, one = ring(4, (215, 100)), [house(1, GRANARY, (216, 100))]
    strikes = squad_at_work(men)
    for later in (0, 10, 10 + strike.STUCK - 5):
        strikes.decide(picture(men, houses=one, idle=[*men], tick=LATE + later))
    comes_now = dict(houses=one, foes=comes(strike.CLOSE), idle=[*men])
    for later in (strike.STUCK + 6, strike.STUCK + 30):
        strikes.decide(picture(men, tick=LATE + later, **comes_now))
    assert ("foe", 500) not in strikes.avoided and ("foe", 500) in strikes.goal.values()


def test_inside_they_finish_the_group_they_have_begun():
    men = ring(8, (227, 90))
    strikes = squad_at_work(men)
    squad, s = strikes.squads[0], picture(men)
    houses = strikes._houses(s, HIS)
    better = strikes._next(s, squad, houses)
    begun = next({nr} for nr in sorted(houses) if nr not in better and houses[nr].kind != raid.CAMP)
    squad.group = set(begun)
    strikes._inside(s, squad, houses)
    assert squad.group == begun


def test_a_house_with_enough_men_at_it_draws_nobody_away_from_the_next():
    houses = {1: house(1, HOVEL, (226, 100)), 8: house(8, HOVEL, (226, 110))}
    new, there = {110: (225, 104)}, ring(5, (225, 102))
    alone = squad_at_work(new)
    alone._work(picture(new), alone.squads[0], houses)
    assert alone.goal[110] == ("house", 1), "the nearer one"
    strikes = squad_at_work({**there, **new})
    strikes.goal = dict.fromkeys(there, ("house", 1))
    strikes._work(picture({**there, **new}), strikes.squads[0], houses)
    assert strikes.goal[110] == ("house", 8)


def test_what_it_costs_to_leave_his_castle():
    lord = (243, 102)
    ring_tiles, inner = strike.RING - strike.INSIDE, strike.INSIDE - 5
    for far, takes in (
        (5, 120 * inner + 54 * ring_tiles),
        (strike.INSIDE, 54 * ring_tiles),
        (strike.RING, 0),
    ):
        at = (lord[0] - far, lord[1])
        assert strike.Strikes._leaving(lord, at, HURT) == pytest.approx(takes * strike.WALK)
