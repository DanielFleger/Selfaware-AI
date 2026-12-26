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
        "unreachable": {},
    }
    return dict(s, **more)


def squad_at_work(men, enemy=HIS):
    """Her strikes with these assassins in his castle, and nothing given out yet."""
    strikes = strike.Strikes()
    strikes.begun = True
    strikes.squads = [strike.Squad(sorted(men), enemy, (200, 100), LATE - 100, at_work=True)]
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
    # they gather on the way to the nearest house, where nobody of his is within 24 tiles - his lord is an eye, too
    assert tile[0] == 204 and strike.apart(tile, (243, 102)) > strike.SEEN + strike.SPARE_TILES
    assert strikes.decide(picture(range(101, 107), tick=LATE + 30)) and strikes.sent == []


def test_they_gather_before_the_first_of_his_soldiers_who_would_see_them():
    strikes = strike.Strikes()
    guard = {500: (ARCHER, (200, 100))}
    ((_units, _verb, tile, _why, _enemy),) = strikes.decide(picture(range(101, 110), foes=guard))
    assert tile == (200 - strike.SEEN - strike.SPARE_TILES - 1, 100)
    # he has walked towards them: nobody waits where he would see them
    nearer = picture(range(101, 110), foes={500: (ARCHER, (190, 100))}, tick=LATE + 30)
    ((_units, _verb, tile, _why, _enemy),) = strikes.decide(nearer)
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


def on_the_way(men, gather=(200, 100), tick=LATE - 100):
    strikes = strike.Strikes()
    strikes.begun = True
    strikes.squads = [strike.Squad(sorted(men), HIS, gather, tick, far=100)]
    return strikes


def test_they_wait_for_each_other_before_his_castle():
    far, near = (150, 100), (200 - strike.THERE, 100)
    strikes = on_the_way(range(101, 111))
    men = ring(7, near) | ring(3, far, first=108)
    ((units, verb, _tile, why, _enemy),) = strikes.decide(picture(men))
    assert (len(units), verb, why) == (10, "move", "strike_gathers")
    men = ring(8, near) | ring(2, far, first=109)
    assert "raze" in {verb for _u, verb, *_rest in strikes.decide(picture(men, tick=LATE + 30))}
    # the ones who are late are waited for a month, and then no more
    slow = on_the_way(range(101, 111))
    men = ring(1, near) | ring(9, far, first=102)
    assert told(slow.decide(picture(men))) == {("move", (200, 100)): 10}
    assert told(slow.decide(picture(men, tick=LATE + strike.WAIT - 1))) == {
        ("move", (200, 100)): 10
    }
    assert slow.squads[0].at_work is False
    slow.decide(picture(men, tick=LATE + strike.WAIT))
    assert slow.squads[0].at_work is True


def test_a_squad_that_never_comes_to_its_tile_begins_all_the_same():
    lost = on_the_way(range(101, 107), tick=LATE)
    twice = 2 * 100 * strike.WALK + strike.WAIT
    men = ring(6, (150, 100))
    lost.decide(picture(men, tick=LATE + int(twice) - 1))
    assert lost.squads[0].at_work is False
    lost.decide(picture(men, tick=LATE + int(twice) + 1))
    assert lost.squads[0].at_work is True


def test_on_the_way_they_fight_only_who_comes_close():
    strikes = on_the_way(range(101, 107))
    men = ring(6, (150, 100))
    near = (150 + strike.CLOSE, 100)
    passing = {500: (SPEARMAN, (near[0] + 1, 100)), 501: (ARCHER, (152, 100))}
    assert told(strikes.decide(picture(men, foes=passing))) == {("move", (200, 100)): 6}
    orders = told(strikes.decide(picture(men, foes={500: (SPEARMAN, near)}, tick=LATE + 30)))
    assert orders == {("attack", 500): strike.AT_ONE, ("move", (200, 100)): 3}


# --- who comes at them ---


def comes(gap, kind=SPEARMAN, nr=500, at=(215, 100)):
    """An enemy who fights hand to hand, so many tiles east of a tile."""
    return {nr: (kind, (at[0] + gap, at[1]))}


def test_whoever_comes_close_is_met_by_the_nearest_and_the_others_go_on():
    men = ring(8, (227, 112))
    strikes = squad_at_work(men)
    before = strikes.decide(picture(men))
    assert {verb for _u, verb, *_rest in before} == {"raze"}
    near = comes(strike.CLOSE, at=(227, 112))
    after = strikes.decide(picture(men, foes=near, tick=LATE + 30))
    assert told(after).pop(("attack", 500)) == strike.AT_ONE
    assert [why for _u, verb, _w, why, _e in after if verb == "attack"] == ["strike_guards"]
    fight = {nr for units, verb, *_rest in after if verb == "attack" for nr in units}
    # the others stay at what they are at
    was = {nr: what for units, _v, what, *_rest in before for nr in units}
    now = {nr: what for units, verb, what, *_rest in after if verb == "raze" for nr in units}
    assert now == {nr: what for nr, what in was.items() if nr not in fight}


def test_who_is_not_close_yet_is_nobodys_business():
    men = ring(8, (227, 112))
    s = picture(men, foes=comes(strike.CLOSE + 1, at=(227, 112)))
    assert {verb for verb, _what in told(squad_at_work(men).decide(s))} == {"raze"}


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
    three = comes(4) | comes(6, nr=501) | comes(8, nr=502)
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
    both = comes(9) | comes(3, nr=501)
    assert told(strikes.decide(picture(men, foes=both, tick=LATE + 30))) == {("attack", 500): 3}
    back = picture(men, foes=comes(strike.HELP), tick=LATE + 60)
    assert told(strikes.decide(back)) == {("attack", 500): 3}
    off = picture(men, foes=comes(strike.HELP + 1), tick=LATE + 90)
    assert ("attack", 500) not in told(strikes.decide(off))


def test_when_he_has_fallen_they_go_back_to_work():
    men = ring(3, (227, 112))
    strikes = squad_at_work(men)
    strikes.decide(picture(men, foes=comes(4, at=(227, 112))))
    assert told(strikes.decide(picture(men, tick=LATE + 30))) == {("raze", 1): 3}


def test_nobody_goes_at_a_lord_or_at_who_stands_beside_him():
    men = ring(12, (235, 102))
    beside = (243 - strike.LORDS_REACH, 102)
    foes = {500: (SPEARMAN, beside), 501: (ARCHER, (243, 104)), 502: (LORD, (243, 102))}
    orders = squad_at_work(men).decide(picture(men, foes=foes))
    assert not [o for o in orders if o[1] == "attack"]
    farther = {500: (SPEARMAN, (beside[0] - 1, 102))}
    assert [o for o in squad_at_work(men).decide(picture(men, foes=farther)) if o[1] == "attack"]


def test_an_enemy_they_cannot_get_at_is_left_alone():
    men, guards = ring(8, (215, 100)), {500: (SLINGER, (225, 100)), 501: (SPEARMAN, (222, 100))}
    s = picture(men, foes=guards, unreachable={500: (225, 100), 501: (222, 100)})
    assert not [o for o in squad_at_work(men).decide(s) if o[1] == "attack"]
    strikes = squad_at_work(men)
    first = {
        what for _u, verb, what, *_ in strikes.decide(picture(men, foes=guards)) if verb == "attack"
    }
    assert first == {500, 501}
    assert not [o for o in strikes.decide(dict(s, tick=LATE + 30)) if o[1] == "attack"]


# --- his shooters ---


def test_a_shooter_beside_them_is_silenced_by_one_man():
    men = ring(4, (227, 112))
    slinger = {500: (SLINGER, (222, 112))}
    orders = told(squad_at_work(men).decide(picture(men, foes=slinger)))
    assert orders == {("attack", 500): 1, ("raze", 1): 3}


def test_a_slinger_before_an_archer_and_neither_before_what_brings_more():
    man = ring(1, (215, 100))
    both = {500: (ARCHER, (223, 100)), 501: (SLINGER, (207, 100))}
    assert told(squad_at_work(man).decide(picture(man, foes=both, houses=()))) == {
        ("attack", 501): 1
    }
    # a granary two tiles off, with one blow left in it, before the slinger
    cracked = [house(1, GRANARY, (217, 100), health=60)]
    s = picture(man, foes=both, houses=cracked)
    assert told(squad_at_work(man).decide(s)) == {("raze", 1): 1}


def test_a_shooter_is_their_business_in_his_castle_and_wherever_he_sees_them():
    man, outside = ring(1, (170, 100)), KEEP[0] - strike.CASTLE - 1
    foes = {500: (SLINGER, (outside, 100))}
    assert strike.apart((170, 100), (outside, 100)) > strike.SEEN
    assert ("attack", 500) not in told(squad_at_work(man).decide(picture(man, foes=foes)))
    castle = {500: (SLINGER, (outside + 1, 100))}
    s = picture(man, foes=castle, houses=())
    assert ("attack", 500) in told(squad_at_work(man).decide(s))
    close = {500: (SLINGER, (170 - strike.SEEN, 100))}
    s = picture(man, foes=close, houses=())
    assert ("attack", 500) in told(squad_at_work(man).decide(s))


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


def test_every_man_takes_what_brings_most_for_his_time():
    men = ring(12, (236, 118))
    orders = told(squad_at_work(men).decide(picture(men, lord=None)))
    # five blows fell the granary beside them: five men and nobody more; the others the next houses
    assert orders[("raze", 1)] == 5
    assert sum(orders.values()) == 12 and {verb for verb, _what in orders} == {"raze"}
    assert orders.get(("raze", 5), 0) <= 1, "hardly anybody at the farm outside"
    assert not [n for (_verb, what), n in orders.items() if n > strike.blows_for(CASTLE[what - 1])]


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
    many = [house(n, HOVEL, (222 + 6 * (n % 5), 112 + 6 * (n // 5))) for n in range(10)]
    men = {101 + n: (221 + 6 * (n % 5), 112 + 6 * (n // 5)) for n in range(10)}
    strikes = squad_at_work(men)
    first = {what for _u, verb, what, *_ in strikes.decide(picture(men, houses=many, lord=None))}
    assert len(first) == strike.GOALS == 6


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
    s = picture(men, houses=one, idle=sorted(men), lord=None)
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
    men = ring(5, (231, 112))
    strikes = squad_at_work(men)
    orders = told(strikes.decide(picture(men, foes={500: (SLINGER, (231, 119))})))
    houses = {what for verb, what in orders if verb == "raze"}
    assert ("attack", 500) in orders and 1 in houses
    assert strikes.claims() == dict.fromkeys(houses, 1.0)


# --- when nothing is left ---


def test_when_no_house_is_left_they_go_at_the_fighters_who_are_still_there():
    men = ring(8, (215, 100))
    far = {500: (SPEARMAN, (260, 100)), 501: (SPEARMAN, (250, 118))}
    orders = squad_at_work(men).decide(picture(men, foes=far, houses=()))
    ((units, verb, what, why, _enemy),) = orders
    assert (len(units), verb, what, why) == (8, "attack", 501, "strike_hunt")
    # his shooters before them
    far[502] = (ARCHER, (262, 104))
    ((units, verb, what, why, _enemy),) = squad_at_work(men).decide(
        picture(men, foes=far, houses=())
    )
    assert (len(units), verb, what, why) == (8, "attack", 502, "strike_hunt")
    outside = {500: (ARCHER, (KEEP[0] + strike.CASTLE + 1, 100))}
    ((_units, verb, _tile, why, _enemy),) = squad_at_work(men).decide(
        picture(men, foes=outside, houses=())
    )
    assert (verb, why) == ("move", "strike_holds")


def test_with_nothing_left_they_stay_where_no_archer_who_sees_them_reaches():
    men = ring(8, (230, 112))
    strikes = squad_at_work(men)
    ((units, verb, tile, why, _enemy),) = strikes.decide(picture(men, houses=()))
    assert (len(units), verb, tile, why) == (8, "move", (230, 112), "strike_holds")
    # they shift by a tile: the order stays the same
    moved = ring(8, (232, 114))
    assert strikes.decide(picture(moved, houses=(), tick=LATE + 30))[0][2] == (230, 112)
    # an archer beside his lord sees them and is not to be had: off to where nobody sees them
    archer = {500: (ARCHER, (243, 104))}
    farm = [house(5, HUT, (244, 104))]
    away = strikes.decide(picture(moved, foes=archer, houses=farm, tick=LATE + 60))
    assert [o[3] for o in away] == ["strike_holds"]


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
    middle = raid.middle_of(onward.units, s["positions"])
    assert onward.far == strike.apart(s["positions"][middle], onward.gather) > 0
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
