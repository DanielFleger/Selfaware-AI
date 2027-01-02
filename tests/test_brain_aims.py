"""What her assassins go at next (ai/brain/aims.py): his lord, his houses, this enemy or the other one, now or with more men - one
reckoning in gold for a tick. On a meadow made by hand, without the game."""

import itertools
import math
import types

import pytest
from open_ground import Ground, load

aims = load("aims")
garrison = aims.garrison
SNAKE = 2  # source: ai/catalog/fight.json, "lords"
storm, raid, assassin, Others = aims.storm, aims.raid, aims.assassin, aims.Others

MEADOW = Ground((150, 140), (279, 269))
ME, HIS, OTHER = 2, 4, 5
HOME = (160, 200)
KEEP, LORD_AT = (250, 200), (252, 202)
FAR, FAR_LORD = (245, 150), (247, 152)
ARCHER, SPEARMAN, SWORDSMAN, LORD, ASSASSIN = 22, 24, 27, 55, 73
HOVEL, GRANARY, MARKET, QUARRY = 1, 19, 26, 20  # source: the building numbers of raid.WORTH
LATE = 20000
PLENTY = {"gold": 0, "income": 1.0, "fire": 0, "arrivals": 50.0}


def house(number, kind, at, owner=HIS, burns=False):
    return raid.House(number, owner, kind, at, burns, 0)


CASTLE = [
    house(1, GRANARY, (242, 214)),
    house(2, MARKET, (260, 188)),
    house(3, QUARRY, (262, 212)),
    house(4, HOVEL, (238, 186)),
]
THEIRS = [house(21, GRANARY, (235, 160), owner=OTHER), house(22, MARKET, (255, 158), owner=OTHER)]
# more of his than a few men have done with before others can join them
VILLAGE = [house(40 + n, QUARRY, (222 + 9 * (n % 6), 214 + 9 * (n // 6))) for n in range(12)]


def picture(foes=(), houses=CASTLE, tick=LATE, means=PLENTY, **more):
    """`foes`: {unit: (type, tile)} of the fighters around his keep."""
    foes, his = dict(foes), {}
    for kind, _ in foes.values():
        his[kind] = his.get(kind, 0) + 1
    s = {
        "me": ME,
        "tick": tick,
        "home": HOME,
        "keeps": {ME: HOME, HIS: KEEP},
        "enemies": [HIS],
        "positions": {},
        "hostile": {nr: tile for nr, (_, tile) in foes.items()},
        "hostile_kinds": {nr: kind for nr, (kind, _) in foes.items()},
        "defence_kinds": {HIS: his},
        "field_kinds": {},
        "lord_tiles": {HIS: LORD_AT},
        "enemy_lords": {HIS: 900},
        "rulers": {HIS: SNAKE, OTHER: SNAKE},
        "houses": {h.number: h for h in houses},
        "means": means,
    }
    s = dict(s, **more)
    s["scene"] = MEADOW.looks(s)
    return s


def both(**more):
    """Two enemies."""
    return picture(
        houses=[*CASTLE, *THEIRS],
        keeps={ME: HOME, HIS: KEEP, OTHER: FAR},
        enemies=[HIS, OTHER],
        lord_tiles={HIS: LORD_AT, OTHER: FAR_LORD},
        enemy_lords={HIS: 900, OTHER: 901},
        **more,
    )


def guard(number, kind=SPEARMAN, first=500, around=LORD_AT):
    """So many of his soldiers beside his lord."""
    x, y = around
    return {first + n: (kind, (x - 3 + n % 6, y + 2 + n // 6)) for n in range(number)}


def under_fire(archers=5):
    """Twelve tiles in to his lord, and five archers six tiles from each of them."""
    archers = {nr: (ARCHER, 6) for nr in range(archers)}
    return storm.Storm([archers] * 12, [True] * 12, [], aims.FIGHT, ASSASSIN, LORD)


# --- what there is to have, and what it costs ---


def test_who_leaves_an_open_workplace_for_good_costs_what_he_would_have_brought_there():
    s = {"means": {"idle": -4, "open": 4, "jobs": 0.4}}
    assert aims.work_lost(s, 2, 1000) == pytest.approx(200)
    assert aims.work_lost(s, 9, 1000) == pytest.approx(400)  # more than four nobody waits for
    s["means"] = {"idle": 5, "open": 4, "jobs": 0.4}
    assert aims.work_lost(s, 5, 1000) == 0 and aims.work_lost(s, 6, 1000) == pytest.approx(100)
    assert aims.work_lost({}, 5, 1000) == 0


def test_with_his_lord_falls_all_he_has():
    s = picture(foes=guard(3) | guard(2, SWORDSMAN, first=600))
    s["field_kinds"] = {HIS: {ARCHER: 4}, OTHER: {ARCHER: 50}}
    his = sum(h.worth for h in CASTLE)
    soldiers = 3 * aims.SOLDIER[SPEARMAN] + 2 * aims.SOLDIER[SWORDSMAN] + 4 * aims.SOLDIER[ARCHER]
    assert aims.fortune(s, HIS) == pytest.approx(his + soldiers)
    # neither his campfire nor what belongs to somebody else
    s["houses"][7], s["houses"][8] = (
        house(7, raid.CAMP, (250, 208)),
        house(8, MARKET, (1, 1), OTHER),
    )
    assert aims.fortune(s, HIS) == pytest.approx(his + soldiers)


BARRACKS, ARMOURY = 9, 11
TRAINS = [
    house(31, BARRACKS, (240, 196)),
    house(32, ARMOURY, (244, 190)),
    house(33, MARKET, (260, 188)),
]


def test_the_soldiers_who_do_not_come_any_more_are_lost_once():
    """Barracks, armoury and market stop the same archers and spearmen."""
    worth, same = (sum(getattr(h, name) for h in TRAINS) for name in ("worth", "same"))
    s, reckoning = picture(houses=TRAINS), aims.Aims()
    assert aims.fortune(s, HIS) == worth - same + raid.RECRUITS[BARRACKS] < worth
    assert reckoning.stopped(s, HIS) == 0
    # his barracks are gone: nobody comes any more, and the other two are worth that much less
    left = picture(houses=TRAINS[1:])
    assert reckoning.stopped(left, HIS) == raid.RECRUITS[BARRACKS]
    assert aims.prize(left, HIS, reckoning.stopped(left, HIS)) == sum(
        h.worth - h.same for h in TRAINS[1:]
    )
    # without his market, too, it is no more than that
    assert reckoning.stopped(picture(houses=TRAINS[1:2]), HIS) == raid.RECRUITS[BARRACKS]
    # a castle without barracks from the start has lost nothing, nor does he have what stands at another one
    theirs = [house(41, BARRACKS, (170, 250), owner=OTHER)]
    assert aims.Aims().stopped(left, HIS) == 0 and reckoning.stopped(left, OTHER) == 0
    assert reckoning.stopped(picture(houses=TRAINS[1:] + theirs), HIS) == raid.RECRUITS[BARRACKS]
    # and when only the market is gone he still loses the rest with the barracks
    assert reckoning.stopped(picture(houses=TRAINS), HIS) == 0, "he has built them anew"
    fewer = reckoning.stopped(picture(houses=TRAINS[:2]), HIS)
    assert fewer == raid.RECRUITS[MARKET]
    rest = sum(h.worth - h.same for h in TRAINS[:2]) + raid.RECRUITS[BARRACKS] - fewer
    assert aims.fortune(picture(houses=TRAINS[:2]), HIS, fewer) == rest


def test_at_his_houses_the_same_soldiers_count_once_too():
    s, reckoning = picture(houses=TRAINS), aims.Aims()
    (all_of_them,) = reckoning.raids(s, HIS, HOME, [12], 12)
    # his barracks at what the soldiers cost who do not come (raid.TRAINS), the others for what they have beside that
    others = aims.FELT * sum(h.worth - h.same for h in TRAINS[1:])
    assert all_of_them.gold == pytest.approx(raid.TRAINS[BARRACKS] + others), "in one wave"
    one_by_one = {
        n: aims.wave.Offer(h.worth, 2, [([0], 0)], same=h.same) for n, h in enumerate(TRAINS)
    }
    for men in (1, 2):
        gold, _ticks, _lost = aims.waves(one_by_one, men, lambda who, men: 0.0, before=9000)
        assert gold == pytest.approx(aims.fortune(s, HIS)), "and one after the other"
    left = picture(houses=TRAINS[1:])
    (others,) = reckoning.raids(left, HIS, HOME, [12], 12)
    assert others.gold == pytest.approx(aims.FELT * sum(h.worth - h.same for h in TRAINS[1:]))


def test_the_fewer_lords_are_left_and_the_richer_she_is_the_more_one_of_them_is_worth():
    s = both(stake=4000)
    assert aims.prize(s, HIS) == pytest.approx(aims.fortune(s, HIS) + 2000)
    del s["keeps"][OTHER]  # his lord has fallen
    assert aims.prize(s, HIS) == pytest.approx(aims.fortune(s, HIS) + 4000)
    assert aims.prize(picture(), HIS) == aims.fortune(picture(), HIS)


def test_a_lord_who_has_nothing_left_is_still_the_one_who_has_to_fall():
    s = picture(houses=[], stake=1000)
    now = aims.Aims().choose(s, 16).now
    assert (now.what, now.chance) == ("lord", 1) and now.gold > 500
    assert aims.Aims().choose(picture(houses=[]), 16) == aims.Plan()


@pytest.mark.parametrize(
    ("more", "means", "ticks"),
    [
        (0, {}, 0),
        (2, {"gold": 300, "fire": -3}, 250),  # three workplaces take the first three who come
        (5, {"gold": 300, "fire": 5}, 0),
        (5, {"gold": 0, "fire": 5}, 300),  # five men cost 300, and she gets one a tick
        (5, {"gold": 100, "fire": 5, "income": 0.5}, 400),
        (5, {"gold": 300, "fire": 2}, 150),  # three peasants, one in 50 ticks
        (5, {"gold": 0, "fire": 0, "arrivals": 100.0}, 500),  # the one she has to wait longer for
        (5, {"gold": 0, "fire": 5, "income": 0.0}, math.inf),
        (5, {"gold": 300, "fire": 0, "arrivals": None}, math.inf),
        (5, {"gold": 300, "fire": 5, "income": 0.0, "arrivals": None}, 0),  # all of it is there
    ],
)
def test_how_long_she_waits_for_more_men(more, means, ticks):
    assert aims.wait(picture(means=PLENTY | means), more) == pytest.approx(ticks)


@pytest.mark.parametrize(
    ("more", "slaves", "means", "ticks"),
    [
        (0, 12, {"gold": 60, "fire": 12}, 0),
        (0, 12, {"gold": 10, "fire": 12}, 50),  # a slave costs 5
        (5, 12, {"gold": 360, "fire": 13}, 200),  # five men and twelve slaves are 17 peasants
        (-3, 12, {"gold": 10, "fire": 12}, 50),  # men to spare are no slaves
        (5, -4, {"gold": 0, "fire": 5}, 300),
        (-1, -1, {"gold": 0, "fire": 0}, 0),
    ],
)
def test_slaves_who_go_with_them_have_to_be_raised_too(more, slaves, means, ticks):
    assert aims.wait(picture(means=PLENTY | means), more, slaves) == pytest.approx(ticks)


def test_without_knowing_her_means_she_reckons_with_whom_she_has():
    assert aims.wait(picture(means=None), 1) == math.inf and aims.wait(picture(means=None), 0) == 0


# --- his lord ---


def test_the_way_to_his_lord_out_of_sight_and_in_to_him():
    s = picture(foes=guard(4, ARCHER))
    walk, entry, opening = aims.Aims().way(s, HIS, HOME)
    scene = s["scene"]()
    assert opening is None, "nobody has to open anything for them"
    assert walk[0] == HOME and walk[-1] == entry[0] and all(map(scene.hidden, walk))
    assert not any(map(scene.hidden, entry[1:]))
    assert aims.apart(entry[-1], LORD_AT) == 2, "from there they reach him"


def test_the_way_from_her_keep_is_kept_until_he_moves_or_a_month_is_over(monkeypatch):
    asked, reckoning = [], aims.Aims()

    def look(tick, lord=LORD_AT, start=HOME):
        s = picture(tick=tick, lord_tiles={HIS: lord})
        march = s["scene"]().march
        monkeypatch.setattr(
            s["scene"](), "march", lambda *a, **more: asked.append(tick) or march(*a, **more)
        )
        return reckoning.way(s, HIS, start)

    first = look(LATE)
    assert look(LATE + aims.PLANS - 1) == first and asked == [LATE]
    look(LATE + 10, start=(200, 200))  # those in the field ask for themselves
    assert look(LATE + 20) == first and asked == [LATE, LATE + 10]
    look(LATE + 30, lord=(LORD_AT[0] + aims.MOVED + 1, LORD_AT[1]))
    look(LATE + 30 + aims.PLANS, lord=(LORD_AT[0] + aims.MOVED + 1, LORD_AT[1]))
    assert asked == [LATE, LATE + 10, LATE + 30, LATE + 30 + aims.PLANS]


def test_who_asks_for_the_same_way_again_in_one_look_gets_the_one_that_was_found(monkeypatch):
    s, asked, reckoning = picture(), [], aims.Aims()
    march = s["scene"]().march
    monkeypatch.setattr(
        s["scene"](), "march", lambda *a, **more: asked.append(a[0]) or march(*a, **more)
    )
    there, here = (200, 200), (201, 201)
    first = reckoning.way(s, HIS, there)
    assert reckoning.way(s, HIS, here) != first == reckoning.way(s, HIS, there)
    assert asked == [there, here]
    # the next picture may show another land
    assert reckoning.way(picture(tick=LATE + 8), HIS, there) == first and asked == [there, here]
    reckoning.way(s, HIS, there)
    assert asked == [there, here, there]


def test_the_way_to_another_lord_and_the_one_that_slaves_open_are_looked_for_by_themselves(
    monkeypatch,
):
    s, reckoning, asked = picture(), aims.Aims(), []
    s = dict(s, lord_tiles={HIS: LORD_AT, OTHER: (100, 100)}, keeps={HIS: KEEP, OTHER: (100, 100)})
    monkeypatch.setattr(
        reckoning,
        "marched",
        lambda _s, enemy, _from, opening, *_rest: asked.append((enemy, opening)),
    )
    for enemy, opening in (HIS, None), (OTHER, None), (HIS, "lane"), (HIS, None), (OTHER, None):
        assert reckoning.way(s, enemy, (200, 200), opening) is None
    assert asked == [(HIS, None), (OTHER, None), (HIS, "lane")]


# around his lord, and nobody has slaves who fill it in
POND = {(x, y) for x in range(246, 259) for y in range(196, 209) if aims.apart((x, y), LORD_AT) > 4}
ON_AN_ISLAND = Ground((150, 140), (279, 269), moats=POND)


def test_where_no_way_leads_to_his_lord_his_houses_are_left():
    s = picture()
    s["scene"] = ON_AN_ISLAND.looks(s)
    assert aims.Aims().way(s, HIS, HOME) is None
    found = aims.Aims().offers(s, HIS, HOME, 20)
    assert found and {aim.what for aim in found} == {"houses"}
    # and the same when her men have found out that they do not get at him
    shut = aims.Aims().offers(picture(unreachable={900: LORD_AT}), HIS, HOME, 20)
    assert shut and {aim.what for aim in shut} == {"houses"}


def test_with_nobody_there_yet_and_no_way_to_his_lord_she_wants_men_for_his_houses():
    plan = aims.Aims().choose(picture(unreachable=[900]), 0)
    assert plan.now is None and (plan.more.what, plan.more.enemy) == ("houses", HIS)
    # not more than find work there
    assert 0 < plan.men <= aims.MEN * len(CASTLE)


def test_a_castle_that_grows_until_they_are_there_takes_more_of_them():
    s, reckoning = picture(foes=guard(6) | guard(12, ARCHER, first=700), tick=2000), aims.Aims()
    entry = reckoning.way(s, HIS, HOME).entry
    now, later = (reckoning.castle(s, HIS, entry, then) for then in (2000, 10000))
    assert later.times > now.times == 1.0 and len(later.comes) > len(now.comes)
    assert later.needed(1.5) > now.needed(1.5)


def test_she_looks_for_how_many_men_his_lord_takes_where_it_was_the_last_time():
    s, reckoning = picture(foes=guard(6) | guard(12, ARCHER, first=700), tick=2000), aims.Aims()
    entry = reckoning.way(s, HIS, HOME).entry

    def look(then=2000, reckoning=reckoning):
        castle = reckoning.castle(s, HIS, entry, then)
        return reckoning.needs(castle, HIS), len(castle.known)

    (needs, played), again = look(), look()
    assert needs == sorted(needs) and len(needs) == len(reckoning.luck) and needs[0] > 1
    assert again[0] == needs and again[1] <= 2 * len(needs) < played
    # what she remembers does not hold her back when his castle is another one
    later = look(10000)[0]
    assert later == look(10000, aims.Aims())[0] > needs
    assert look()[0] == needs


def test_of_a_lord_no_number_of_men_brings_down_she_asks_once_from_then_on():
    s, reckoning = picture(foes=guard(6)), aims.Aims()
    entry = reckoning.way(s, HIS, HOME).entry
    found = []
    for _ in range(2):
        castle = reckoning.castle(s, HIS, entry, LATE)
        castle.goal = 1e12
        found.append((reckoning.needs(castle, HIS), len(castle.known)))
    assert found[0][0] == found[1][0] == [] and found[0][1] > found[1][1] == 1


def test_who_has_assassins_himself_may_have_them_beside_his_lord():
    def reckoned(**more):
        s = picture(stake=4000, **more)
        s["scene"] = MEADOW.looks(s)
        reckoning = aims.Aims()
        entry = reckoning.way(s, HIS, HOME).entry
        castle = reckoning.castle(s, HIS, entry, LATE)
        # they come where one who stands beside his lord would meet them
        there = (
            aims.storm.comes_at(entry, LORD_AT, {1: (LORD_AT, ASSASSIN)}) if castle.hiding else []
        )
        assert castle.hidden[0] == (there[0][0] if there else 0)
        return castle.hiding, reckoning.expect(castle, castle.fresh(12), 1000)[1]

    his = {"his_assassins": {HIS: aims.Unseen(12, 8)}}  # four of the twelve are not at his castle
    hides, likely = reckoned(**his)
    assert hides == 8 and 0 < likely < 1 == reckoned()[1]
    # those she sees are no secret any more
    assert (
        reckoned(**his, defence_kinds={HIS: {ASSASSIN: 3}}, field_kinds={HIS: {ASSASSIN: 1}})[0]
        == 4
    )
    few = {HIS: aims.Unseen(2, 2)}
    assert reckoned(his_assassins=few, defence_kinds={HIS: {ASSASSIN: 3}})[0] == 0
    # and a man of hers who is near enough sees for her
    x, y = LORD_AT
    assert reckoned(**his, positions={71: (x - aims.SEES - 1, y)})[0] == 8
    assert reckoned(**his, positions={71: (x - aims.SEES, y)}) == (0, 1)


@pytest.mark.parametrize(
    ("more", "idle", "gold"),
    [
        (4, -10, 12.0),  # a workplace waits for each of them
        (4, 3, 3.0),  # three peasants no work waits for: the fourth is one of the workers
        (4, 4, 0.0),
        (0, -10, 0.0),
    ],
)
def test_men_who_come_before_open_workplaces_cost_her_what_these_would_have_brought(
    more, idle, gold
):
    means = {"arrivals": 50.0, "idle": idle, "jobs": 0.06}
    assert aims.holds_up({"means": means}, more) == pytest.approx(gold)
    # when nobody comes to her any more no workplace gets anybody the later for it, and without her books it is not reckoned
    assert aims.holds_up({"means": means | {"arrivals": None}}, more) == 0
    assert aims.holds_up({"means": None}, more) == 0


def test_a_storm_for_which_men_are_missing_brings_less_by_what_her_workplaces_lose():
    s = picture(foes=guard(12), stake=6000)

    def storms(idle):
        """With workplaces that would bring half a gold a tick, and so many peasants more than these take."""
        s["means"] = PLENTY | {"idle": idle, "jobs": 0.5}
        return {a.men: a for a in aims.Aims().offers(s, HIS, HOME, 6) if a.what == "lord"}

    free, tied = storms(99), storms(-40)
    assert max(tied) > 6
    for men, aim in tied.items():
        assert free[men].gold - aim.gold == pytest.approx(max(0, men - 6) * 50.0 * 0.5)


def test_men_who_run_from_her_keep_are_there_sooner():
    s, runs = picture(stake=2000), aims.assassin.RUN
    walked, ran = (
        {aim.men: aim.work for aim in aims.Aims().storms(one, HIS, HOME, 20)}
        for one in (s, dict(s, march=runs))
    )
    way = len(aims.Aims().way(s, HIS, HOME).walk) - 1
    both = walked.keys() & ran.keys()
    assert 20 in both
    assert all(walked[men] - ran[men] >= way * (aims.assassin.PACE - runs) for men in both)
    # from anywhere else they walk: who has been sent at somebody runs no more
    there = (HOME[0] + 10, HOME[1])
    assert aims.Aims.pace(dict(s, march=runs), there) == aims.assassin.PACE
    assert aims.Aims.pace(dict(s, march=runs), HOME) == runs


def test_she_waits_for_more_men_without_making_up_more_assassins_of_his():
    s = picture(his_assassins={HIS: aims.Unseen(12, 8)}, stake=4000)
    s["scene"] = MEADOW.looks(s)
    reckoning = aims.Aims()
    entry = reckoning.way(s, HIS, HOME).entry
    assert [reckoning.castle(s, HIS, entry, then).hiding for then in (LATE, 2 * LATE)] == [8, 8]


@pytest.mark.parametrize(
    ("how", "cases"),
    [({}, aims.LUCK), ({"planned": True}, [aims.ON_THE_WAY * case for case in aims.LUCK])],
)
def test_what_a_storm_brings_is_the_mean_of_good_luck_and_bad(how, cases):
    reckoning, castle = aims.Aims(), under_fire()
    needs = [castle.needed(fear) for fear in cases]
    assert needs == sorted(needs) and needs[0] < needs[4]
    chances = []
    for men in range(needs[0] - 1, needs[4] + 1):
        gold, chance, lost, _ = reckoning.expect(castle, castle.fresh(men), 1000, **how)
        # as many cases as he falls with, and to the next one or not
        assert chance == pytest.approx(sum(men >= need for need in needs) / 5, abs=0.1)
        assert gold == pytest.approx(1000 * chance - aims.assassin.COSTS * lost)
        chances.append(chance)
    assert chances == sorted(chances) and chances[0] < 0.1 and chances[-1] >= 0.9


def test_how_likely_he_falls_does_not_jump_from_one_case_of_luck_to_the_next():
    # he falls in three cases, the third time to the last of them, the fourth time he has hardly anything left, or nearly all
    barely, clearly = [0.6, 0.4, 0.01, -0.5, -0.9], [0.6, 0.5, 0.4, -0.01, -0.5]
    assert aims.likely(barely) == pytest.approx(0.5, abs=0.01)
    assert aims.likely(clearly) == pytest.approx(0.7, abs=0.01)
    # in every case, or in none, and how clearly
    assert aims.likely([0.9, 0.8, 0.7, 0.6, 0.5]) == 1 == aims.likely([1.0] * 5)
    assert aims.likely([0.9, 0.7, 0.5, 0.3, 0.02]) == pytest.approx(0.91, abs=0.02)
    assert aims.likely([-0.5, -0.6, -0.7, -0.8, -0.9]) == 0 == aims.likely([-1.0] * 5)
    assert aims.likely([-0.02, -0.4, -0.6, -0.7, -0.8]) == pytest.approx(0.09, abs=0.02)


def test_what_she_plans_from_afar_is_less_sure_than_what_she_sees_before_her():
    reckoning, castle = aims.Aims(), under_fire()
    men = castle.fresh(castle.needed(aims.LUCK[4]))
    there, afar = (reckoning.expect(castle, men, 1000, planned=how)[1] for how in (False, True))
    assert there > 0.89 and afar < there - 0.1
    # so many she wants to have before she sends them
    assert reckoning.needs(castle, HIS) == [
        castle.needed(fear, share=share)
        for fear, share in zip(reckoning.planned, aims.HIDDEN, strict=True)
    ]


def test_men_who_are_there_already_leave_less_to_do():
    s, reckoning = picture(foes=guard(8)), aims.Aims()
    alone = reckoning.storms(s, HIS, HOME, 4)
    helped = reckoning.storms(s, HIS, HOME, 4, helpers=30)
    assert max(aim.chance for aim in alone if aim.men == 4) < 1
    assert max(aim.gold for aim in helped) < 0.1 * max(aim.gold for aim in alone), (
        "they add nothing"
    )
    # with some of them there the others are what is missing
    some = {aim.men: aim for aim in reckoning.storms(s, HIS, HOME, 4, helpers=6)}
    assert some[4].gold > {aim.men: aim for aim in alone}[4].gold


# --- how soon that is over ---


@pytest.mark.parametrize(
    ("men", "means", "ticks"),
    [
        (0, [PLENTY], 0),
        (10, [PLENTY], 600),  # ten men cost 600, one gold a tick
        (10, [PLENTY, PLENTY], 300),
        # by then the peasants work, but one man comes in 50 ticks
        (10, [PLENTY | {"jobs": 0.5}], 500),
        (10, [PLENTY | {"income": 0.0, "jobs": 0.2}], 3000),
        (99, [PLENTY | {"income": 0.1}], 59400),
        # some gold always comes in, sooner or later
        (1, [PLENTY | {"income": 0.0}], 60 / aims.POOR),
        (1, [PLENTY | {"arrivals": None}], 60),  # and peasants come again
        (1, [], 60 / aims.POOR),
        (99, [], 99 * 60 / aims.POOR),  # the more fall, the longer it takes
    ],
)
def test_how_long_it_is_until_the_fallen_are_replaced(men, means, ticks):
    assert aims.again(means, men) == pytest.approx(ticks)


def test_a_storm_is_as_good_as_he_has_fallen_soon():
    # once is enough: they wait 100 ticks, are 2,000 on the way and at him, and ten men have to be raised anew
    assert aims.over([PLENTY], 100, 2000, 1.0, 10) == 100 + 2000 + 600
    # every second time it works: twice as long, but they wait for the first men only once
    assert aims.over([PLENTY], 100, 2000, 0.5, 10) == 100 + 2 * (2000 + 600)
    assert aims.over([PLENTY], 100, 2000, 0.0, 10) == math.inf


def test_she_knows_what_a_storm_from_her_keep_comes_to_and_not_one_from_the_field():
    """strike.Strikes._anew begins anew with these."""
    hers, foes = aims.Aims(), guard(12)
    s = both(foes=foes, means=PLENTY)
    found = hers.storms(s, HIS, HOME, 8)
    told = [(aim.men, aim.work, aim.chance, aim.lost) for aim in found]
    assert hers.tried == {HIS: told} and len(told) > 2
    field = (HOME[0] + 30, HOME[1])
    assert hers.storms(s, HIS, field, 8) and hers.tried == {HIS: told}


def test_men_in_the_field_are_weighed_like_those_at_her_keep_but_wait_for_nobody():
    """They have to make up for whom it costs, and nobody new comes to them there."""
    s = both(foes=guard(12), means=None, anew=[PLENTY])
    found = {aim.men: aim for aim in aims.Aims().storms(s, HIS, HOME, 30)}
    aim = found[30]
    assert max(found) == 30 and aim.waits == 0
    worth = aims.prize(s, HIS, aims.Aims().stopped(s, HIS))
    assert aim.rate == pytest.approx(worth / aims.over([PLENTY], 0, aim.work, aim.chance, aim.lost))


def test_who_falls_with_the_last_lord_is_needed_no_more():
    """With him the match is won. As long as another lord stands every man who falls has to be raised again."""
    two, one = both(means=PLENTY), picture(means=PLENTY)
    assert not aims.last(two, HIS) and aims.last(one, HIS)
    assert aims.last(dict(two, keeps={ME: HOME, HIS: KEEP}), HIS), "the other one has fallen"
    # of 30 men 18 fall: when he falls to them in 9 of 10 cases, 3 of these fall for nothing
    assert aims.missed(two, HIS, 30, 0.9, 18.0) == 18.0
    assert aims.missed(one, HIS, 30, 0.9, 18.0) == pytest.approx(3.0)
    assert aims.missed(one, HIS, 30, 0.0, 30.0) == 30.0 and aims.missed(one, HIS, 30, 1.0, 9.0) == 0


@pytest.mark.parametrize(
    ("falls", "ticks"),
    [
        (0.0, 1000),  # ten men, one in 100 ticks: 0.6 gold a tick
        (0.005, 2000),  # and in 200 ticks one of those who wait falls
        (0.01, math.inf),  # as many as come
        (0.02, math.inf),
    ],
)
def test_it_takes_longer_to_become_more_when_some_fall_in_the_meantime(falls, ticks):
    means = [{"gold": 0, "income": 0.6, "fire": 0, "arrivals": 50}]
    assert aims.again(means, 10, falls) == pytest.approx(ticks)
    assert aims.again(means, 0, falls) == 0


def test_all_her_men_at_once_are_worth_more_than_a_few_now():
    """At a strong lord a few men fall for nothing. She goes with as many as bring him down soonest: neither with those she has
    already, nor does she wait until nothing can go wrong any more."""
    s = picture(foes=guard(12) | guard(12, ARCHER, first=700), means=PLENTY | {"income": 0.5})
    storms = {aim.men: aim for aim in aims.Aims().offers(s, HIS, HOME, 8) if aim.what == "lord"}
    best = max(storms.values(), key=lambda aim: aim.rate)
    assert min(storms) < best.men < max(storms) and best.chance > 0.3
    assert best.rate > 1.5 * storms[min(storms)].rate


# --- what trains his soldiers goes first ---


def test_a_post_counts_for_the_soldiers_who_do_not_come_and_a_granary_for_all_its_food():
    post, hovel = house(9, 8, (262, 224)), house(4, HOVEL, (238, 186))
    assert post.felt(aims.FELT).razed == raid.TRAINS[8] > 10 * hovel.felt(aims.FELT).razed
    granary = house(1, GRANARY, (242, 214))
    assert granary.felt(aims.FELT).razed == granary.worth > granary.felt(aims.FELT).worth


def test_his_lord_stays_in_the_reckoning_while_he_can_raise_soldiers():
    post = house(9, 8, (262, 224))
    found = aims.Aims().offers(picture(foes=guard(12), houses=[*CASTLE, post]), HIS, HOME, 6)
    assert {aim.what for aim in found} == {"houses", "lord"}
    best = {what: max(a.rate for a in found if a.what == what) for what in ("houses", "lord")}
    assert best["houses"] > best["lord"], "and what trains his soldiers brings more for the time"


def test_who_raises_nobody_any_more_presses_her_less():
    post = house(9, 8, (262, 224))
    strong = aims.presses(picture(foes=guard(12), houses=[post], stake=4000), HIS)
    weak = aims.presses(picture(foes=guard(3), houses=[], stake=4000), HIS)
    assert 1 >= strong > 3 * weak > 0


# --- which of all that, and when ---


def test_enough_men_go_at_once_and_at_his_lord():
    plan = aims.Aims().choose(picture(stake=1000), 20)
    assert (plan.now.enemy, plan.now.what, plan.now.waits) == (
        HIS,
        "lord",
        0,
    ) and plan.now.chance == 1


def test_who_are_too_few_wait_for_those_who_are_missing():
    s = picture(foes=guard(12), stake=3000)
    plan = aims.Aims().choose(s, 3)
    assert plan.now is None and plan.more.what == "lord" and plan.men == plan.more.men > 3
    assert plan.more.waits == pytest.approx(aims.wait(s, plan.men - 3)) and plan.gain > 0
    # and when nobody comes any more they go at what is worth it for three of them
    poor = aims.Aims().choose(picture(foes=guard(12), means=None), 3)
    assert poor.more is None and poor.now.what == "houses"


def test_the_longer_she_waits_for_them_the_fewer_she_waits_for():
    def men(income):
        s = picture(
            foes=guard(12) | guard(20, ARCHER, first=700),
            means=PLENTY | {"income": income},
            stake=3000,
        )
        plan = aims.Aims().choose(s, 6)
        return plan.men or plan.now.men

    assert men(0.02) <= men(0.2) <= men(5.0) and men(0.02) < men(5.0)


def test_enough_for_two_of_them_go_at_both():
    plan = aims.Aims().choose(both(stake=8000), 60)
    assert plan.now.what == "lord" and plan.now.men < 60
    # whom it takes for the second one is there: nobody is missing, and they go right after
    assert plan.more.enemy != plan.now.enemy and plan.men == 0
    rest = 60 - plan.now.men
    out = {plan.now.enemy: Others(plan.now.men)}
    then = aims.Aims().choose(both(stake=8000), rest, out=out).now
    assert then.enemy != plan.now.enemy and then.what == "lord" and then.chance == 1


def test_for_the_second_of_them_she_raises_more():
    plan = aims.Aims().choose(both(foes=guard(8), stake=6000), 14)
    if plan.now:
        assert plan.more and plan.more.enemy != plan.now.enemy and plan.men > 14
    else:
        assert plan.men > 14


def test_who_is_out_against_an_enemy_already_sends_the_others_to_the_next_one():
    reckoning, s = aims.Aims(), both()
    first = reckoning.choose(s, 15).now.enemy
    plan = reckoning.choose(s, 15, out={first: Others(30)})
    assert {first, (plan.now or plan.more).enemy} == {HIS, OTHER}


def test_how_much_a_lord_takes_goes_by_who_plays_him_and_by_what_he_has_had_already():
    full = aims.FIGHT["health"][LORD]
    # the game gives the Snake's lord seven tenths of a human's
    snake = picture(foes=guard(8), lords_full={HIS: full * aims.FIGHT["lords"][2] // 100})
    reckoning, man = aims.Aims(), picture(foes=guard(8))
    assert reckoning.health(snake, HIS) == 0.7 * full and reckoning.health(man, HIS) == full
    # hers and her allies' blows, and he does not get well again
    reckoning.wounds[HIS] = 20000
    hurt = dict(snake, wounds={HIS: 15000, OTHER: 90000})
    assert (
        reckoning.health(hurt, HIS) == 0.7 * full - 35000
        and reckoning.full(hurt, HIS) == 0.7 * full
    )
    castles = []
    for s in (man, snake, hurt):
        reckoning = aims.Aims()
        entry = reckoning.way(s, HIS, HOME).entry
        castles.append(reckoning.castle(s, HIS, entry, LATE))
    assert [castle.goal for castle in castles] == [full, 0.7 * full, 0.7 * full - 15000]
    assert castles[0].needed() > castles[2].needed()
    # whatever she has reckoned: as long as he stands he has something left
    reckoning.wounds[HIS] = 10 * full
    assert reckoning.health(snake, HIS) == 1


def test_what_falls_to_those_who_are_at_his_lord_now_is_not_there_for_who_comes_later():
    s, reckoning = picture(foes=guard(8)), aims.Aims()
    alone = reckoning.offers(s, HIS, HOME, 20)
    # it is over before they get there, one way or the other: half of the time nothing is left to have
    half = reckoning.offers(s, HIS, HOME, 20, Others(gone=0.5))

    def brings(aim):
        return aim.gold + (aims.rent(aim.men, aim.work) if aim.what == "houses" else 0)

    # what does not bring back what so many men cost in the meantime is no offer any more
    kept = {(aim.what, aim.men) for aim in half}
    dropped = [aim for aim in alone if (aim.what, aim.men) not in kept]
    assert dropped and all(brings(aim) / 2 <= aims.rent(aim.men, aim.work) for aim in dropped)
    alone = [aim for aim in alone if (aim.what, aim.men) in kept]
    assert [brings(aim) for aim in half] == [pytest.approx(brings(aim) / 2) for aim in alone]
    assert [aim.lost for aim in half] == [pytest.approx(aim.lost / 2) for aim in alone]
    assert [aim.chance for aim in half] == [aim.chance for aim in alone], "if it comes to that"
    assert reckoning.offers(s, HIS, HOME, 20, Others(gone=1.0)) == []


def test_the_time_of_her_men_is_worth_something_too():
    # within the time in which a house of hers pays back a man brings back what he has cost
    assert aims.rent(10, aims.PAYS_BACK) == 10 * assassin.COSTS == 2 * aims.rent(5, aims.PAYS_BACK)
    s, reckoning = picture(foes=guard(8)), aims.Aims()
    offers = {aim.men: aim for aim in reckoning.offers(s, HIS, HOME, 20) if aim.what == "houses"}
    raids = [a for a in reckoning.raids(s, HIS, HOME, sorted(offers), 20) if a.men in offers]
    assert raids and all(
        offers[aim.men].gold == pytest.approx(aim.gold - aims.rent(aim.men, aim.work))
        for aim in raids
    )
    # for one farm across the map nobody sends twenty of them
    farm = picture(houses=[house(9, 32, (245, 190))], unreachable=[900])
    assert max(aim.men for aim in reckoning.offers(farm, HIS, HOME, 20)) < 10


def test_men_have_to_bring_in_their_gold_as_fast_as_her_castle_would():
    s, reckoning = picture(foes=guard(8)), aims.Aims()
    quick = dict(s, means={**s["means"], "back": 6000})
    assert aims.back(s) == aims.PAYS_BACK and aims.back(quick) == 6000
    # never slower than a house of hers pays back, and nothing is held up as long as nobody says so
    slow, still = (dict(s, means={**s["means"], "back": n}) for n in (99999, None))
    assert aims.back(slow) == aims.back(still) == aims.PAYS_BACK
    usual = {(a.what, a.men): a for a in reckoning.offers(s, HIS, HOME, 20)}
    now = {(a.what, a.men): a for a in aims.Aims().offers(quick, HIS, HOME, 20)}
    assert now.keys() <= usual.keys() and "lord" in {what for what, _men in now}
    for one, aim in now.items():
        dearer = aims.rent(aim.men, aim.work, within=6000) - aims.rent(aim.men, aim.work)
        dearer *= aim.what == "houses"  # how soon a lord falls has nothing to do with it
        assert aim.gold == pytest.approx(usual[one].gold - dearer)


def test_the_houses_of_a_lord_who_is_about_to_fall_are_left_to_fall_with_him():
    s, reckoning = picture(foes=guard(8), houses=[*CASTLE, *VILLAGE]), aims.Aims()

    def houses(helpers):
        return [
            aim.gold + aims.rent(aim.men, aim.work)
            for aim in reckoning.offers(s, HIS, HOME, 6, Others(helpers))
            if aim.what == "houses"
        ]

    few, many = (reckoning.falls_to(s, HIS, HOME, men)[0] for men in (2, 40))
    assert (few, many) == (0, 1)
    assert max(houses(2)) > 0 and max(houses(40), default=0) <= 0
    # and where no way leads to him he does not fall
    s["scene"] = ON_AN_ISLAND.looks(s)
    assert aims.Aims().falls_to(s, HIS, HOME, 40) == (0, 0)


def test_one_man_more_is_worth_nothing_to_those_who_are_at_his_lord_already():
    s, reckoning = both(foes=guard(8)), aims.Aims()
    # two who set off now would come to a castle where it is long over: they do not add up with who storms it
    plan = reckoning.choose(s, 2, out={HIS: Others(gone=0.6), OTHER: Others(gone=0.6)})
    assert plan.now is None or plan.now.what == "houses"
    assert plan.more is None or plan.more.what == "houses" or plan.men > 2


def test_with_nothing_worth_it_nobody_goes():
    s = picture(foes=guard(30, SWORDSMAN) | guard(40, ARCHER, first=700), means=None)
    reckoning = aims.Aims()
    reckoning.bare[HIS] = LATE + 1, 99  # and at his houses nothing was worth it
    assert reckoning.choose(s, 3) == aims.Plan()
    assert aims.Aims().choose(picture(enemies=[]), 20) == aims.Plan()
    assert aims.Aims().choose(picture(enemies=[9]), 20) == aims.Plan(), "one without a keep"


# --- his houses ---


def test_from_afar_his_houses_count_as_far_as_they_are_worth_the_fire():
    calm = aims.Aims().raids(picture(), HIS, HOME, [4, 8], 8)
    assert [aim.men for aim in calm] == [4, 8] and all(aim.what == "houses" for aim in calm)
    assert calm[1].gold == pytest.approx(sum(h.felt(aims.FELT).razed for h in CASTLE)), (
        "all of them, and nobody falls"
    )
    human = aims.Aims().raids(picture(rulers={}), HIS, HOME, [8], 8)
    assert human[0].gold == pytest.approx(sum(h.razed for h in CASTLE)), "he feels all of it"
    assert calm[1].work < calm[0].work, "more men are done sooner"
    # archers all around: whichever side they stand on somebody shoots at them
    ring = {
        700 + n: (ARCHER, at)
        for n, at in enumerate([(236, 200), (264, 200), (250, 180), (250, 220)] * 4)
    }
    shot = aims.Aims().raids(picture(foes=ring, rulers={}), HIS, HOME, [8], 8)
    assert shot[0].gold < human[0].gold and shot[0].lost > 0
    small = picture(foes=ring, houses=[h for h in CASTLE if h.kind != GRANARY])
    assert not aims.Aims().raids(small, HIS, HOME, [8], 8), "for that nobody goes"
    assert aims.Aims().raids(picture(foes=ring), HIS, HOME, [8], 8), "but for his food they do"


def test_what_falls_to_those_who_are_there_falls_without_these():
    alone = aims.Aims().raids(picture(), HIS, HOME, [8], 8)[0]
    assert aims.Aims().raids(picture(), HIS, HOME, [8], 8, helpers=30) == []
    # one man alone would take them too long, so with him there is still something to do
    many = [house(30 + n, QUARRY, (232 + 5 * n, 225)) for n in range(6)]
    helped = aims.Aims().raids(picture(houses=many), HIS, HOME, [8], 8, helpers=1)
    assert (
        not helped
        or helped[0].gold <= aims.Aims().raids(picture(houses=many), HIS, HOME, [8], 8)[0].gold
    )
    assert alone.gold > 0


def test_where_nothing_was_worth_it_on_the_spot_nothing_is_from_afar():
    reckoning, s = aims.Aims(), picture()
    reckoning.bare[HIS] = LATE + 1, 8
    assert reckoning.raids(s, HIS, HOME, [8], 8) == []
    # what eight found tells nothing about twenty: in match 20270101T015335Z three who were left there kept 69 at her keep
    assert [aim.men for aim in reckoning.raids(s, HIS, HOME, [8, 20], 20)] == [20]
    # nor do these eight do it in the meantime: twenty are worth as much as with nobody there
    alone = reckoning.raids(s, HIS, HOME, [20], 20)[0].gold
    assert reckoning.raids(s, HIS, HOME, [20], 20, helpers=8)[0].gold == alone
    reckoning.bare[HIS] = LATE, 8
    assert reckoning.raids(s, HIS, HOME, [8], 8)
    helped = reckoning.raids(s, HIS, HOME, [20], 20, helpers=8)
    assert not helped or helped[0].gold < alone


def test_what_burns_and_what_nobody_gets_at_is_no_house_to_go_at():
    burning = [house(1, GRANARY, (242, 214), burns=True), house(7, raid.CAMP, (250, 208))]
    assert aims.Aims().raids(picture(houses=burning), HIS, HOME, [8], 8) == []
    # and one with other houses all around it
    s = picture(houses=[house(1, GRANARY, (242, 214))])
    assert aims.Aims().raids(s, HIS, HOME, [8], 8)
    s["scene"]().sides = lambda _house: []
    assert aims.Aims().raids(s, HIS, HOME, [8], 8) == []


def test_wave_after_wave_as_long_as_it_brings_more_for_the_time():
    # three houses beside each other, each with a side for one man: one man takes them one after the other
    near = {n: aims.wave.Offer(100, 2, [([0], 0)]) for n in (1, 2, 3)}
    gold, ticks, lost = aims.waves(near, 1, lambda who, men: 0.0, before=5000)
    assert gold == 300 and lost == 0, (
        "the way there is long: now that he is there he takes all of them"
    )
    one = aims.waves({1: near[1]}, 1, lambda who, men: 0.0, before=5000)
    assert ticks == pytest.approx(3 * one[1])
    # what is hardly worth its time is left out when the way there is short
    poor = near | {3: aims.wave.Offer(1, 40, [([0], 0)])}
    assert aims.waves(poor, 1, lambda who, men: 0.0, before=0)[0] == 200
    assert aims.waves({}, 5, lambda who, men: 0.0, before=0) == (0.0, 0.0, 0.0)
    # and nobody goes where he would only fall
    deadly = {1: aims.wave.Offer(10, 4, [([1], 1)])}
    assert aims.waves(deadly, 3, lambda who, men: 5000.0 * who, before=0) == (0.0, 0.0, 0.0)


# --- what she learns ---


def test_a_storm_that_went_as_she_reckoned_tells_her_so():
    reckoning, castle = aims.Aims(), under_fire()
    men = castle.fresh(20)
    for fear in (0.8, 1.0, 1.7):
        left, _, lost = castle.played(men, fear)
        assert left == 0 and reckoning.learn(castle, men, 0, lost) == pytest.approx(fear, abs=0.06)
    assert len(reckoning.learnt) == 3


def test_a_storm_that_failed_teaches_her_by_what_his_lord_had_left():
    reckoning, castle = aims.Aims(), under_fire()
    few = castle.fresh(5)
    for fear in (1.2, 2.5):
        left, _, lost = castle.played(few, fear)
        learnt = reckoning.learn(castle, few, left, lost)
        # several of them come to the same: with what she has learnt her reckoning comes to what happened
        assert left > 0 and castle.played(few, learnt)[0] == pytest.approx(left)
        same = [n / 100 for n in range(30, 400) if castle.played(few, n / 100)[0] == left]
        assert learnt == pytest.approx((same[0] + same[-1]) / 2, abs=0.02), "the middle of these"


def test_a_storm_she_breaks_off_counts_as_it_would_have_ended():
    reckoning, castle, full = aims.Aims(), under_fire(), assassin.FULL
    # half of the way in they have lost two thirds of what they had
    began, stand, so_far = castle.fresh(9), [(6, full / 3)] * 9, 6 * full
    left, _ticks, costs = castle.played(stand, aims.LUCK[2], 0.5)
    assert reckoning.ended(castle, stand, so_far) == (left, so_far + costs) and left > 0
    assert reckoning.learn(castle, began, left, so_far + costs) > aims.LUCK[-1]
    # one that would have been won all the same: nothing is left of him, and it is the losses that tell
    fresh = [(6, full)] * 20
    costs = castle.played(fresh, aims.LUCK[2], 0.5)[2]
    assert aims.Aims().ended(castle, fresh, 5.0) == (0, 5.0 + costs)


def test_a_storm_no_luck_explains_teaches_nothing():
    reckoning, castle = aims.Aims(), under_fire()
    many, few = castle.fresh(30), castle.fresh(5)
    # nobody was hit at all, or all of them fell before his lord had lost anything
    assert reckoning.learn(castle, many, 0, 0) is None
    everybody = 5 * assassin.FULL
    assert reckoning.learn(castle, few, castle.goal, everybody) is None
    assert reckoning.learnt == [] and reckoning.luck == list(aims.LUCK)


def test_her_own_storms_become_part_of_her_luck():
    assert aims.Aims().luck == list(aims.LUCK)
    worse = aims.Aims([3.0] * 5).luck
    assert worse == sorted(worse) and worse[0] < 3.0 == worse[-1] and sum(worse) > sum(aims.LUCK)
    # with every bad storm she sends more men
    s = picture(foes=guard(10) | guard(15, ARCHER, first=700))
    needs = [
        max(a.men for a in aims.Aims(learnt).storms(s, HIS, HOME, 1)) for learnt in ((), [3.0] * 9)
    ]
    assert needs[0] < needs[1]


def test_what_she_has_learnt_moves_the_luck_of_her_plans_too():
    assert aims.Aims().planned == [aims.ON_THE_WAY * case for case in aims.LUCK]
    # forty storms that cost twice what she had reckoned
    learnt = aims.Aims([2 * aims.LUCK[2]] * 40)
    assert learnt.luck[1:4] == [2 * aims.LUCK[2]] * 3
    assert learnt.planned == [aims.ON_THE_WAY * case for case in learnt.luck]


def test_lessons_belong_to_the_reckoning_they_were_measured_with():
    """A guard, no reckoning of its own. When this fails somebody has changed what storm.py makes of a storm: LUCK is measured anew
    then (belege/2026-12-27_klicken/kolonne), aims.RECKONING goes up by one so that the lessons in her file no longer count, and
    the new numbers go in here."""
    archers = {nr: (ARCHER, 6 + 4 * nr) for nr in range(9)}
    comes = [(4, SPEARMAN), (6, SPEARMAN), (8, SWORDSMAN)]
    castle = storm.Storm(
        [archers] * 14,
        [True] * 14,
        comes,
        aims.FIGHT,
        ASSASSIN,
        LORD,
        goal=105000,
        hiding=2,
        where=9,
    )
    told = [
        tuple(round(number) for number in castle.played(castle.fresh(men), fear, share))
        for men, fear, share in ((8, 1.0, 0.0), (12, 1.2, 0.5), (16, 1.55, 1.0), (20, 0.9, 0.5))
    ]
    assert (aims.RECKONING, told) == (6, TOLD)


TOLD = [(0, 592, 104525), (0, 496, 117371), (0, 496, 162556), (0, 416, 74498)]


# --- piece by piece ---


def test_what_a_soldier_has_cost_him_is_gold_and_what_the_market_takes_for_his_weapons():
    european = {22: 43, 23: 103, 24: 28, 25: 114, 26: 103, 27: 156, 28: 156}
    assert {kind: aims.SOLDIER[kind] for kind in european} == european


@pytest.mark.parametrize(
    ("eyes", "last"),
    [
        ({3, 4}, 2),
        ({5}, 4),
        (set(), 5),  # nobody sees them on the whole way
        ({0, 1, 2, 3, 4, 5}, 0),
        ({0, 1, 4}, 3),  # they start before somebody's eyes and come out of them
        ({0, 1}, 5),
    ],
)
def test_the_last_tile_before_somebody_sees_them(eyes, last):
    scene = types.SimpleNamespace(hidden=lambda tile: tile not in eyes)
    assert aims.unseen(scene, list(range(6))) == last


def test_to_a_lord_behind_a_wall_they_walk_as_far_as_its_foot():
    s = picture()
    s["scene"] = Ground((150, 140), (279, 269), {(230, y) for y in range(140, 270)}).looks(s)
    way = aims.Aims().way(s, HIS, HOME)
    foot = way.walk[-1]
    assert foot[0] == 229 and way.walk.count(foot) == 1
    # from there on the reckoning of the storm has the whole climb before it
    assert way.entry[0] == foot and way.entry.count(foot) == 24 and way.entry[24][0] == 230


def box(west):
    """Walls all around his lord: the one in the west so many tiles from him, the others twelve."""
    x, y = LORD_AT
    walls = {(x - west, y + n) for n in range(-12, 13)} | {(x + 12, y + n) for n in range(-12, 13)}
    walls |= {(x + n, y + side) for n in range(-west, 13) for side in (-12, 12)}
    return Ground((150, 140), (279, 269), walls)


def test_siege_competes_with_the_march_to_the_same_post():
    engines = load("../hands/engines")
    post = house(7, 8, (245, 196))  # source: raid.TRAINS, mercenary post
    kind = 40  # source: hands/engines.py, trebuchet
    work = 1800  # source: synthetic duration for the comparison, not measured
    shot = aims.Siege.from_site(engines, kind, (180, 200), post.number, work)
    s = picture(houses=[post], siege=[shot], unreachable={900})
    council = aims.Aims()
    assert council.choose(s, 6).now.what == "houses"
    s["scene"] = box(12).looks(s)
    best = council.choose(s, 6).now
    assert best.siege == shot and best.gold == post.razed - engines.price(kind)
    assert best.rate == max(a.rate for a in council.looked_at)
    for bad in (
        shot._replace(place=(150, 140)),
        shot._replace(cost=post.razed),
        shot._replace(work=work * 10),
    ):
        assert council.choose(dict(s, siege=[bad]), 6).now.what == "houses"


def test_they_gather_where_no_wall_ends_right_before_his_lord():
    s = picture()
    s["scene"] = box(3).looks(s)
    # the shortest way from her keep leads over the wall three tiles from him, where they would strike nobody
    straight = aims.Aims.marched(s, HIS, HOME, None, False)
    assert LORD_AT[0] - aims.climbs(straight.entry)[0] in (3, 4)
    assert aims.stuck(straight.entry, LORD_AT)
    way = aims.Aims().way(s, HIS, HOME)
    assert aims.apart(aims.climbs(way.entry), LORD_AT) > aims.HANGS
    assert way.walk[0] == HOME and way.walk[-1] == way.entry[0]
    assert aims.apart(way.entry[-1], LORD_AT) <= 2


def test_they_gather_where_nobody_sees_them_and_as_near_to_his_lord_as_that_goes():
    s = picture()
    s["scene"] = box(3).looks(s)
    # nobody shoots there: a tile right before the wall harms nobody at this look either
    entry, scene = aims.Aims().way(s, HIS, HOME).entry, s["scene"]()
    assert scene.hidden(entry[0]) and not scene.hidden(entry[2])
    assert not scene.harm(entry[2])


def test_the_way_to_where_they_gather_begins_where_they_stand():
    s, reckoning, there = picture(), aims.Aims(), (HOME[0] + 6, HOME[1])
    s["scene"] = box(3).looks(s)
    ways_ = {start: reckoning.way(s, HIS, start) for start in (HOME, there)}
    assert all(way.walk[0] == start for start, way in ways_.items())
    assert len(ways_[there].walk) == len(ways_[HOME].walk) - 6


# --- one tile for all of hers ---

ALLY = (160, 262)  # the keep of another place of hers


def test_all_of_hers_gather_on_one_tile_out_of_sight_that_is_on_the_way_of_who_has_the_longest():
    s, reckoning = picture(foes=guard(4)), aims.Aims()
    scene, tile = s["scene"](), reckoning.meeting(s, HIS, [HOME, ALLY], 20)
    assert scene.hidden(tile) and not scene.harm(tile)
    ways_ = {start: reckoning._from(scene, start).cost(tile) for start in (HOME, ALLY)}
    longest = max(ways_, key=ways_.get)
    entry = reckoning.way_in(scene, tile, LORD_AT)
    # of all tiles so far from him none is nearer for the one with the longest way by more than they count as alike
    far = aims.apart(tile, LORD_AT)
    middle = min(
        max(aims.apart(start, (x, y)) for start in (HOME, ALLY))
        for x in range(LORD_AT[0] - far, LORD_AT[0] + far + 1)
        for y in (*range(LORD_AT[1] - far, LORD_AT[1] + far + 1),)
        if aims.apart((x, y), LORD_AT) == far
    )
    assert aims.apart(longest, tile) + len(entry) - 1 <= middle + far + aims.SAME
    # from there on they walk out of sight for a while, and once they are seen they are seen until they are at him
    assert entry[0] == tile and len(list(itertools.groupby(map(scene.hidden, entry)))) == 2


def test_they_wait_for_each_other_so_far_from_his_campfire_that_he_does_not_get_nervous():
    """Else he hires soldiers while they gather: on 01.01.2027 what his were worth doubled in that time."""
    s = picture(foes=guard(4))
    assert aims.apart(aims.Aims().meeting(s, HIS, [HOME, ALLY], 20), LORD_AT) >= aims.NERVOUS


def test_who_has_no_tile_so_far_from_him_gathers_on_a_nearer_one():
    s, x = picture(foes=guard(4)), LORD_AT[0] - 45
    s["scene"] = Ground((x, 140), (279, 269), set()).looks(s)
    near = aims.Aims().meeting(s, HIS, [(x + 1, LORD_AT[1])], 20)
    assert near and aims.apart(near, LORD_AT) < aims.NERVOUS


def test_the_tile_moves_for_the_group_with_the_longest_way_whoever_is_named_first():
    s, reckoning = picture(foes=guard(4)), aims.Aims()
    by_her_keep, for_both = (reckoning.meeting(s, HIS, at, 20) for at in ([HOME], [HOME, ALLY]))
    assert by_her_keep != for_both == reckoning.meeting(s, HIS, [ALLY, HOME], 20)


def test_of_all_who_come_the_one_with_the_longest_way_says_which_tiles_come_first():
    s, reckoning = picture(foes=guard(4)), aims.Aims()
    scene = s["scene"]()
    trees = [reckoning._from(scene, start) for start in (HOME, ALLY)]
    both, turned, one = (
        aims.gatherings(scene, those, LORD_AT, None, 20)
        for those in (trees, trees[::-1], trees[:1])
    )
    assert both == turned and both[0] != one[0]


def test_of_two_tiles_it_is_the_one_the_last_of_them_reaches_sooner(monkeypatch):
    s, north, south = picture(foes=guard(4)), (230, 182), (227, 223)
    monkeypatch.setattr(aims, "gatherings", lambda *_told: [north, south])
    for starts, tile in (([HOME], north), ([ALLY], south), ([HOME, ALLY], south)):
        assert aims.Aims().meeting(s, HIS, starts, 20) == tile


def test_who_is_shut_in_behind_his_walls_does_not_take_the_tile_from_the_others():
    """He climbed in in a storm that was broken off. The eleven others had no tile together for 800 ticks."""
    s, reckoning, inside = picture(), aims.Aims(), (LORD_AT[0] - 6, LORD_AT[1] + 3)
    s["scene"] = box(9).looks(s)
    together = reckoning.meeting(s, HIS, [HOME, ALLY], 20)
    assert together and reckoning.meeting(s, HIS, [HOME, inside, ALLY], 21) == together


def gap(at):
    """A long wall in front of his castle, with one gap of three tiles in it."""
    x = LORD_AT[0] - 18
    wall = {(x, y) for y in range(140, 270) if abs(y - at) > 1}
    return Ground((150, 140), (279, 269), wall), x


@pytest.mark.parametrize("at", [180, 228])
def test_where_one_way_through_his_walls_is_open_they_gather_before_that_and_climb_nowhere(at):
    s, reckoning = picture(), aims.Aims()
    ground, x = gap(at)
    s["scene"] = ground.looks(s)
    tile = reckoning.meeting(s, HIS, [HOME, ALLY], 20)
    entry = reckoning.way_in(s["scene"](), tile, LORD_AT)
    assert aims.climbs(entry) is None
    assert tile[0] >= x or [step for step in entry if step[0] == x and abs(step[1] - at) <= 1]


def test_behind_walls_without_a_gap_all_of_them_climb_the_same_one():
    s, reckoning = picture(), aims.Aims()
    s["scene"] = box(9).looks(s)
    tile = reckoning.meeting(s, HIS, [HOME, ALLY], 20)
    assert s["scene"]().hidden(tile)
    assert aims.climbs(reckoning.way_in(s["scene"](), tile, LORD_AT))


def test_where_every_way_in_is_a_trap_there_is_no_tile_for_all_of_them():
    s, reckoning = picture(), aims.Aims()
    x, y = LORD_AT
    around = {(x + a, y + b) for a in range(-3, 4) for b in range(-3, 4) if 3 in (abs(a), abs(b))}
    s["scene"] = Ground((150, 140), (279, 269), around).looks(s)
    assert reckoning.meeting(s, HIS, [HOME, ALLY], 20) is None


def test_a_tile_farther_from_him_counts_only_when_the_way_in_from_it_is_much_better(monkeypatch):
    tiles = [(230, 182), (231, 183), (224, 182), (218, 182), (212, 182), (206, 182)]
    # the steps of the way in from each of them; the second one is too near to the first to be another
    steps = dict(
        zip(tiles, (30, 1, 30 - aims.SAME, 29 - aims.SAME, 28 - aims.SAME, 2), strict=True)
    )
    s, reckoning, looked = picture(), aims.Aims(), []
    monkeypatch.setattr(aims, "gatherings", lambda *_told: tiles)
    tree = types.SimpleNamespace(cost=lambda _tile: 0.0)
    reckoning._from = lambda _scene, _start: tree
    reckoning.way_in = lambda _scene, tile, _lord: (
        looked.append(tile) or [(200, 250)] * (steps[tile] + 1)
    )
    assert reckoning.meeting(s, HIS, [HOME], 20) == (218, 182)
    assert looked == [tiles[0], *tiles[2:5]] and len(looked) == aims.TRIES


def test_her_way_to_him_leads_over_the_tile_on_which_all_of_hers_gather():
    s, reckoning = picture(), aims.Aims()
    alone, scene = reckoning.way(s, HIS, HOME), s["scene"]()
    for tile in ((224, 176), (218, 222)):
        reckoning.meetings[HIS] = tile
        way = reckoning.way(s, HIS, HOME)
        assert way.walk[0] == HOME and way.walk[-1] == tile == way.entry[0]
        assert way.entry == reckoning.way_in(scene, tile, LORD_AT)
        assert reckoning.way(s, HIS, HOME) is way, "it is kept"
    del reckoning.meetings[HIS]
    assert reckoning.way(s, HIS, HOME) == alone
    # to one that nobody gets to no way leads: then it is hers alone
    reckoning.meetings[HIS] = (100, 100)
    reckoning.way_in = lambda *_told: [(100, 100), LORD_AT]
    assert reckoning.way(s, HIS, HOME) == alone


def test_where_every_way_ends_in_a_wall_right_before_him_no_number_of_men_brings_him_down():
    s, reckoning = picture(), aims.Aims()
    x, y = LORD_AT
    around = {(x + a, y + b) for a in range(-3, 4) for b in range(-3, 4) if 3 in (abs(a), abs(b))}
    s["scene"] = Ground((150, 140), (279, 269), around).looks(s)
    castle = reckoning.castle(s, HIS, reckoning.way(s, HIS, HOME).entry, LATE)
    assert castle.stuck and castle.needed() is None and not castle.falls(200)
    assert all(aim.chance == 0 for aim in reckoning.storms(s, HIS, HOME, 30))
    assert reckoning.offers(s, HIS, HOME, 30) == [
        aim for aim in reckoning.offers(s, HIS, HOME, 30) if aim.what == "houses"
    ]


def test_the_wall_a_way_leads_over_last_is_the_one_that_counts():
    lord, foot = (20, 20), (5, 20)
    far = [(4, 20), foot, foot, foot, (6, 20), (7, 20), (16, 20)]
    assert aims.climbs(far) == foot and not aims.stuck(far, lord)
    twice = [*far, (16, 20), (17, 20), (19, 20)]
    assert aims.climbs(twice) == (16, 20) and aims.stuck(twice, lord)
    on_foot = [(4, 20), foot, (6, 20), (7, 20)]
    assert aims.climbs(on_foot) is None and not aims.stuck(on_foot, lord)


def test_the_castle_of_a_lord_she_knows_grows_as_those_of_her_matches_did():
    foes = guard(4, SWORDSMAN, first=600) | guard(9, ARCHER, first=700)
    s, reckoning = picture(foes=foes, tick=2000), aims.Aims()
    fighters, shooters = (garrison.at(SNAKE, kind, 6000) for kind in (False, True))
    more, times = reckoning.growth(s, HIS, 6000)
    assert (more, times) == (fighters, 1 + (shooters - garrison.at(SNAKE, True, 2000)) / 9)
    assert reckoning.growth(dict(s, tick=6000), HIS, 6000) == (0, 1), "she is there already"


def test_recorded_castle_grows_during_the_approach_even_after_a_pause():
    s = picture(foes=guard(24, ARCHER), tick=2865, rulers={HIS: 13})
    assert aims.Aims().growth(s, HIS, 3750) == (12, 28 / 24)
    assert garrison.at(13, False, 750) == 0  # no hidden assassins in the forecast


def test_a_lord_richer_than_any_she_knows_goes_on_growing_as_he_does():
    """A Saladin with 40,000 gold had 31 men at tick 1,749 and 228 at tick 13,157, a table of his ends at 33"""
    foes = guard(40, SWORDSMAN, first=600) | guard(60, ARCHER, first=700)
    s, reckoning = picture(foes=foes, tick=9000, rulers={HIS: 5}), aims.Aims()
    assert reckoning.growth(s, HIS, 11000) == (garrison.comes(5, False, 9000, 11000), 1)
    later = dict(s, tick=10000, defence_kinds={HIS: {SWORDSMAN: 50, ARCHER: 75}})
    assert reckoning.growth(later, HIS, 12000) == (20, 1 + 30 / 75)
    assert reckoning.growth(later, HIS, 10000) == (0, 1)
    # one like those she knows is reckoned by what they did
    poor = dict(s, tick=11000, defence_kinds={HIS: {SWORDSMAN: 11, ARCHER: 20}})
    assert reckoning.growth(poor, HIS, 13000)[0] == garrison.comes(5, False, 11000, 13000)


def test_any_other_castle_gets_half_of_what_it_got_in_the_last_two_months_and_then_half_of_that():
    foes = guard(4, SWORDSMAN, first=600) | guard(9, ARCHER, first=700)
    s, reckoning = picture(foes=foes, tick=2000, rulers={}), aims.Aims()
    expected = (
        garrison.comes(None, False, 2000, 6000),
        1 + garrison.comes(None, True, 2000, 6000) / 9,
    )
    assert reckoning.growth(s, HIS, 6000) == expected
    assert expected[0] > 0 and expected[1] > 1
    # four more who fight and three more who shoot, at once or in all of that time
    grown = dict(s, defence_kinds={HIS: {SWORDSMAN: 8, ARCHER: 12}})
    for tick in (2100, 2000 + aims.WATCHED):
        now = dict(grown, tick=tick)
        assert reckoning.growth(now, HIS, tick) == reckoning.growth(now, HIS, 0) == (0, 1)
        assert reckoning.growth(now, HIS, tick + aims.WATCHED) == (2, 1 + 1.5 / 12)
        assert reckoning.growth(now, HIS, tick + 2 * aims.WATCHED) == (3, 1 + 2.25 / 12)
    assert len(reckoning.looks[HIS]) == 3, "one look a tick, however often she asks"
    # what came longer ago than that says nothing any more
    later = dict(grown, tick=2101 + 2 * aims.WATCHED)
    fallback = garrison.comes(None, False, later["tick"], 9000)
    assert reckoning.growth(later, HIS, 9000) == (fallback, 1)
    # and whom she has killed there does not count the other way
    fewer = dict(later, tick=later["tick"] + 100, defence_kinds={HIS: {ARCHER: 9}})
    assert reckoning.growth(fewer, HIS, 9000) == (
        garrison.comes(None, False, fewer["tick"], 9000),
        1,
    )


def test_what_has_come_to_a_castle_since_she_looked_there_last_counts_however_long_ago_that_was():
    s, reckoning = picture(foes=guard(4, SWORDSMAN), tick=2000, rulers={}), aims.Aims()
    reckoning.growth(s, HIS, 6000)
    now = 2000 + 3 * aims.WATCHED
    after = dict(s, tick=now, defence_kinds={HIS: {SWORDSMAN: 8}})
    assert reckoning.growth(after, HIS, now + aims.WATCHED) == (2, 1)


def test_the_way_to_a_lord_behind_a_wall_is_the_one_the_game_leads_them():
    s, asked = picture(), []
    s["scene"] = Ground((150, 140), (279, 269), {(230, y) for y in range(140, 270)}).looks(s)
    # as if the game came to him two tiles earlier
    s["scene"]().as_led = lambda *told: asked.append(told) or told[0][:-2]
    way = aims.Aims.marched(s, HIS, HOME, None, False)
    ((tiles, lord, last),) = asked
    # they walk on hers, and the reckoning of the storm goes by the other
    assert lord == LORD_AT and way == (tiles[: last + 1], tiles[last:-2], None)


def test_the_way_to_a_lord_at_the_edge_of_his_keep_does_not_end_under_him(monkeypatch):
    s = picture()
    scene, behind = s["scene"](), (LORD_AT[0] + 2, LORD_AT[1])
    s["scene"] = lambda: scene
    monkeypatch.setattr(scene, "strikes_at", lambda tile: [behind] if tile == LORD_AT else [])
    assert aims.Aims().way(s, HIS, HOME).entry[-1] == behind


def test_at_his_castle_only_who_fights_hand_to_hand_comes_at_them_and_it_grows_by_those_he_has_most_of():
    foes = guard(3) | guard(5, SWORDSMAN, first=600) | guard(9, ARCHER, first=700)
    s, reckoning = picture(foes=foes | {900: (LORD, LORD_AT)}, tick=2000), aims.Aims()
    entry = reckoning.way(s, HIS, HOME).entry
    now, later = (reckoning.castle(s, HIS, entry, then) for then in (2000, 10000))
    blows = sorted(takes for _, _, takes in now.comes)
    spear, sword = blows[0], blows[-1]
    assert blows == [spear] * 3 + [sword] * 5 and spear < sword
    grown = round(garrison.comes(SNAKE, False, 2000, 10000))
    assert sorted(takes for _, _, takes in later.comes) == [spear] * 3 + [sword] * (5 + grown)
    more = garrison.comes(SNAKE, True, 2000, 10000)
    assert later.times == pytest.approx(1 + more / 9)
    # nobody there who fights hand to hand: spearmen are what most of them have
    bare = picture(tick=2000)
    grown = aims.Aims().castle(bare, HIS, entry, 10000).comes
    assert {takes for _, _, takes in grown} == {spear}


def test_his_guards_beyond_those_she_goes_up_to_are_reckoned_as_drawn_out():
    """Match 20270101T052757Z: she gathered 172 men until tick 14,300, as if all his swordsmen had to be beaten up at him."""
    for many, left, drawn in (
        (aims.GUARDED, 12, 0),
        (aims.GUARDED + 1, 12, 1),
        (aims.GUARDED + 10, 12, 7),
    ):
        s, reckoning = picture(foes=guard(many, SWORDSMAN)), aims.Aims()
        entry = reckoning.way(s, HIS, HOME).entry
        whole, castle = (
            reckoning.castle(s, HIS, entry, LATE, draws=draws) for draws in (False, True)
        )
        assert (len(whole.comes), whole.drawn) == (many, 0)
        assert (len(castle.comes), castle.drawn) == (left, drawn)
    # those who fall down there do not go up with the others, and they are paid for
    fewer = reckoning.castle(s, HIS, entry, LATE, draws=True)
    fewer.drawn = 0
    gold, chance, lost, ticks = reckoning.expect(fewer, fewer.fresh(33), 5000.0)
    found = reckoning.expect(castle, castle.fresh(40), 5000.0)
    assert found == pytest.approx((gold - 7 * aims.GOLD * aims.FULL, chance, lost + 7, ticks))
    assert reckoning.needs(castle, HIS) == [men + 7 for men in aims.Aims().needs(fewer, HIS)]
    assert reckoning.expect(castle, castle.fresh(5), 5000.0)[1] == 0  # all of them fall before
    # spearmen they beat wherever these stand
    s = picture(foes=guard(aims.GUARDED + 10))
    assert len(reckoning.castle(s, HIS, entry, LATE, draws=True).comes) == aims.GUARDED + 10


def test_every_plan_for_his_lord_reckons_his_guards_as_drawn_out():
    s, reckoning, told = (
        picture(foes=guard(aims.GUARDED + 10, SWORDSMAN), stake=4000),
        aims.Aims(),
        [],
    )
    castle = reckoning.castle
    reckoning.castle = lambda *given, **how: told.append(how.get("draws")) or castle(*given, **how)
    assert reckoning.storms(s, HIS, HOME, 0) and len(told) > 1
    planned = len(told)
    reckoning.falls_to(s, HIS, HOME, 30)
    assert len(told) == planned + 1 and all(told)


def test_whom_they_have_brought_down_by_then_neither_fights_nor_shoots():
    s, reckoning = picture(foes=guard(3) | guard(4, ARCHER, first=700)), aims.Aims()
    entry = reckoning.way(s, HIS, HOME).entry
    everybody, fewer = (
        reckoning.castle(s, HIS, entry, LATE, but=fallen) for fallen in ((), (500, 701, 702))
    )
    assert (len(everybody.comes), len(fewer.comes)) == (3, 2)
    shoot = [{nr for seen in castle.sees for nr in seen} for castle in (everybody, fewer)]
    assert shoot == [{700, 701, 702, 703}, {700, 703}]


def test_a_storm_with_men_who_are_missing_comes_later_and_to_a_castle_that_has_grown(monkeypatch):
    s, reckoning, asked = picture(foes=guard(8)), aims.Aims(), []
    walk = (len(reckoning.way(s, HIS, HOME).walk) - 1) * assassin.PACE
    real = reckoning.castle
    monkeypatch.setattr(
        reckoning, "castle", lambda *told, **how: asked.append(told[3] - LATE) or real(*told, **how)
    )
    storms = {aim.men: aim for aim in reckoning.storms(s, HIS, HOME, 6)}
    assert storms[6].waits == 0 and storms[6].work > walk
    assert all(aim.waits == aims.wait(s, men - 6) for men, aim in storms.items())
    assert max(storms) > 6
    # those who are there all find the same castle
    assert asked == [walk, *(walk + storms[men].waits for men in sorted(storms) if men > 6)]
    # who cannot raise anybody reckons with whom she has
    poor = picture(foes=guard(8), means=None)
    assert max(aim.men for aim in aims.Aims().storms(poor, HIS, HOME, 6)) == 6


def test_the_way_of_those_who_are_on_theirs_counts_when_they_are_to_bring_him_down(monkeypatch):
    s, reckoning, asked = picture(foes=guard(8)), aims.Aims(), []
    walk = (len(reckoning.way(s, HIS, HOME).walk) - 1) * assassin.PACE
    real = reckoning.castle
    monkeypatch.setattr(
        reckoning, "castle", lambda *told, **how: asked.append(told[3] - LATE) or real(*told, **how)
    )
    _falls, ticks = reckoning.falls_to(s, HIS, HOME, 9)
    assert asked == [walk] and 0 < walk < ticks


def test_who_runs_from_her_keep_runs_in_to_his_lord_too():
    way = aims.Aims().way(picture(foes=guard(8)), HIS, HOME)
    found = {}
    for march, pace in ((None, assassin.PACE), (assassin.RUN, assassin.RUN)):
        s, reckoning, steps = picture(foes=guard(8)), aims.Aims(), []
        s = dict(s, march=march) if march else s
        real = reckoning.castle
        reckoning.castle = lambda *told, _real=real, _steps=steps, **how: (
            _steps.append(how["pace"]) or _real(*told, **how)
        )
        storms = {aim.men: aim for aim in reckoning.storms(s, HIS, HOME, 12)}
        _falls, ticks = reckoning.falls_to(s, HIS, HOME, 12)
        assert set(steps) == {pace}
        found[pace] = storms[12].work, ticks
    sooner = (len(way.walk) - 1) * (assassin.PACE - assassin.RUN)
    for walks, runs in zip(*found.values(), strict=True):
        assert walks - runs > sooner


def test_what_helpers_lose_is_not_lost_twice():
    ring = {700 + n: (ARCHER, (240 + 2 * n, 214)) for n in range(12)}
    s, reckoning = picture(foes=ring | guard(6)), aims.Aims()
    with_them = {aim.men: aim for aim in reckoning.storms(s, HIS, HOME, 8, helpers=8)}[8]
    all_of_them = {aim.men: aim for aim in reckoning.storms(s, HIS, HOME, 16)}[16]
    those = {aim.men: aim for aim in reckoning.storms(s, HIS, HOME, 8)}[8]
    assert with_them.lost == pytest.approx(max(0, all_of_them.lost - those.lost))
    for_a_tick = [aim.gold / aim.work for aim in (with_them, all_of_them, those)]
    assert for_a_tick[0] == pytest.approx(for_a_tick[1] - for_a_tick[2])


def test_men_for_his_houses_who_are_missing_come_later_too():
    # five houses far from each other: two of them do not take all of it before the others are there
    many = [house(30 + n, QUARRY, (225 + 12 * n, 220 - 11 * (n % 2))) for n in range(5)]
    s, reckoning = picture(houses=many), aims.Aims()
    few, more = reckoning.raids(s, HIS, HOME, [2, 4], 2)
    assert (few.men, few.waits) == (2, 0)
    assert (more.men, more.waits) == (4, aims.wait(s, 2)) and more.waits > 0
    assert [aim.men for aim in reckoning.raids(s, HIS, HOME, [0, 2], 2)] == [2]
    poor = picture(houses=many, means=None)
    assert [aim.men for aim in reckoning.raids(poor, HIS, HOME, [2, 4], 2)] == [2]
    # a house with no side to stand at is none to go at
    s["scene"]().sides = lambda _house: []
    assert reckoning.raids(s, HIS, HOME, [4], 4) == []


def test_the_best_of_each_kind_at_each_enemy_she_can_name_afterwards():
    reckoning, s = aims.Aims(), both(stake=3000)
    assert reckoning.looked_at == []
    reckoning.choose(s, 12)
    told = reckoning.looked_at
    assert sorted((aim.enemy, aim.what) for aim in told) == [
        (HIS, "houses"),
        (HIS, "lord"),
        (OTHER, "houses"),
        (OTHER, "lord"),
    ]
    assert [aim.rate for aim in told] == sorted((aim.rate for aim in told), reverse=True)
    for aim in told:
        aims_there = reckoning.offers(s, aim.enemy, HOME, 12)
        assert aim.rate == max(one.rate for one in aims_there if one.what == aim.what)


def offered(monkeypatch, *found):
    """A reckoning that finds these aims: (enemy, men, gold, work, waits)."""
    reckoning = aims.Aims()
    made = [
        aims.Aim(enemy, "lord", men, gold, work, waits=waits)
        for enemy, men, gold, work, waits in found
    ]
    monkeypatch.setattr(
        reckoning, "offers", lambda s, enemy, *_told: [aim for aim in made if aim.enemy == enemy]
    )
    return reckoning


def test_two_at_once_are_worth_more_than_one_of_them(monkeypatch):
    s = both()
    # ten men: six go at him now, the ten the other one takes are six short
    reckoning = offered(monkeypatch, (HIS, 6, 600, 100, 0.0), (OTHER, 10, 900, 100, 0.0))
    plan = reckoning.choose(s, 10)
    late = 900 / (100 + aims.wait(s, 6))
    assert (plan.now.enemy, plan.now.men) == (OTHER, 10)  # nine a tick, and he still waits for six
    assert (plan.more.enemy, plan.men) == (HIS, 16)
    assert plan.gain == pytest.approx(600 / (100 + aims.wait(s, 6)))
    assert late < 9
    # when both of them can go nobody is missing, and nothing more is to be had
    plan = reckoning.choose(s, 16)
    assert {plan.now.enemy, plan.more.enemy} == {HIS, OTHER} and (plan.men, plan.gain) == (0, 0)
    # and when nobody can be raised the best one is all there is
    poor = dict(s, means=None)
    plan = reckoning.choose(poor, 10)
    assert (plan.now.enemy, plan.more, plan.men, plan.gain) == (OTHER, None, 0, 0)


def test_what_those_who_are_missing_bring_is_what_she_would_not_have_without_them(monkeypatch):
    s = picture()
    reckoning = offered(monkeypatch, (HIS, 4, 200, 100, 0.0), (HIS, 12, 5000, 100, 400.0))
    plan = reckoning.choose(s, 4)
    assert plan.now is None and plan.men == 12
    assert plan.gain == pytest.approx(5000 / 500 - 200 / 100)


def aim(what, men, gold, work, chance=0.0, lost=0.0, waits=0.0):
    return aims.Aim(HIS, what, men, gold, work, chance, lost, waits)


def test_who_waits_for_a_storm_goes_at_his_houses_until_the_others_are_there(monkeypatch):
    s = picture(means=PLENTY)
    # twenty men take him, ten are there: 600 ticks; until then they tear down for 500 gold
    raids, him = aim("houses", 10, 500, 400), aim("lord", 20, 6000, 1000, 1.0, waits=600.0)
    reckoning = aims.Aims()
    monkeypatch.setattr(reckoning, "offers", lambda *_told: [raids, him])
    plan = reckoning.choose(s, 10)
    assert (plan.now, plan.more.what, plan.more.men, plan.men) == (raids, "lord", 10, 20)
    # what she says about it: with those who are missing it is that much more than what the ten could do by themselves
    early = (1600 - 400) / aims.PAYS_BACK
    torn = 500 + aims.rent(10, 400)
    assert plan.gain == pytest.approx((6000 + torn * early) / 1600 - 500 / 400)
    # with enough of them at home they go at him at once
    assert reckoning.choose(s, 20).now is him


def test_what_falls_with_his_lord_anyway_counts_for_the_time_he_is_without_it():
    s, houses = picture(means=PLENTY), aim("houses", 10, 960, 400)
    torn = 960 + aims.rent(10, 400)

    def more(chance, work):
        him = aim("lord", 20, 6000, work, chance, waits=600.0)
        now, _, gain = aims.Aims.meanwhile(s, him, [houses], 10)
        return (gain + him.rate) * (600 + work) - 6000 if now else 0.0

    # his lord falls as sure as anything 1,200 ticks after them, or a whole PAYS_BACK
    assert more(1.0, 1000) == pytest.approx(torn * 1200 / aims.PAYS_BACK)
    assert more(1.0, aims.PAYS_BACK) == pytest.approx(torn)
    # if he may stand after it, too, what they have torn down is a loss to him for good
    assert more(0.5, 1000) == pytest.approx(torn * (0.5 + 0.5 * 1200 / aims.PAYS_BACK))


def test_for_whoever_falls_at_his_houses_one_more_has_to_be_raised_for_his_lord():
    s, him = picture(means=PLENTY), aim("lord", 20, 6000, 9000, 1.0, waits=600.0)
    now, then, _ = aims.Aims.meanwhile(s, him, [aim("houses", 10, 900, 400, lost=2.0)], 10)
    assert now and (then.men, then.waits) == (12, pytest.approx(aims.wait(s, 12)))
    # two men cost their price and 120 ticks of everything: that much his houses have to bring
    delay = 2 * assassin.COSTS + 120 * him.rate
    for gold, goes in ((delay * 1.3, True), (delay * 0.7, False)):
        net = gold - 2 * assassin.COSTS - aims.rent(10, 400)
        found = aims.Aims.meanwhile(s, him, [aim("houses", 10, net, 400, lost=2.0)], 10)
        assert (found[0] is not None) == goes, gold


def test_who_stays_at_home_meanwhile_need_not_be_raised_any_more():
    s, him = picture(means=PLENTY), aim("lord", 20, 6000, 1000, 1.0, waits=600.0)
    now, then, _ = aims.Aims.meanwhile(s, him, [aim("houses", 6, 500, 400)], 10)
    # fourteen follow the six, and four of them are at home
    assert now and (then.men, then.waits) == (14, aims.wait(s, 10))


def test_when_the_others_are_there_soon_nobody_goes_at_his_houses_first():
    s = picture(means=PLENTY)
    him, houses = aim("lord", 11, 6000, 1000, 1.0, waits=60.0), aim("houses", 10, 500, 2000)
    # they would be at it for 2,000 ticks, and the one who is missing is there after 60
    assert aims.Aims.meanwhile(s, him, [houses], 10) == (None, him, 0.0)


def test_only_who_is_there_goes_at_his_houses_and_only_before_a_storm():
    s = picture(means=PLENTY)
    him, houses = aim("lord", 20, 6000, 1000, 1.0, waits=600.0), aim("houses", 11, 900, 400)
    assert aims.Aims.meanwhile(s, him, [houses, him], 10) == (None, him, 0.0)
    # more men for his houses: what a few of them tear down now does not stand any more for all of them
    many, few = aim("houses", 20, 6000, 1000, waits=600.0), aim("houses", 10, 900, 400)
    assert aims.Aims.meanwhile(s, many, [few], 10) == (None, many, 0.0)


def test_a_wave_leaves_fewer_men_for_the_next_one(monkeypatch):
    # every wave takes one house and costs them six tenths of a man
    asked, full = [], assassin.FULL

    def plan(left, men, health, *_told):
        asked.append((men, health))
        return {min(left): 1}, 500, 0.6 * full, 100

    monkeypatch.setattr(aims.wave, "plan", plan)
    nine = {number: aims.wave.Offer(500, 1, [([0], 0)]) for number in range(9)}
    gold, ticks, lost = aims.waves(nine, 2, lambda who: 0.0, before=1000)
    # two of them, then one and a bit - and what is left after that is no man any more
    assert asked == [(2, 2 * full), (1, pytest.approx(1.4 * full))]
    assert (gold, ticks, lost) == (1000, 200, pytest.approx(1.2))


def test_she_asks_about_as_many_as_he_takes_with_good_luck_and_with_bad_and_about_some_more():
    s, reckoning = picture(foes=guard(8) | guard(12, ARCHER, first=700)), aims.Aims()
    way = reckoning.way(s, HIS, HOME)
    there = reckoning.castle(s, HIS, way.entry, LATE + (len(way.walk) - 1) * assassin.PACE)
    needs = [there.needed(fear) for fear in aims.Aims().planned]
    asked = {aim.men for aim in reckoning.storms(s, HIS, HOME, 0)}
    assert asked == {*needs, *(max(needs) + more for more in aims.MORE)} and min(needs) < max(needs)


def test_how_many_go_at_his_houses_together_and_how_long_it_is_until_the_first_blow(monkeypatch):
    s, reckoning, asked = picture(), aims.Aims(), []

    def waves(offers, men, hits, before):
        asked.append((men, before))
        return 100.0 * men, 50.0, men / 4

    monkeypatch.setattr(aims, "waves", waves)
    walk = aims.apart(HOME, s["keeps"][HIS]) * assassin.WALK
    (now, later) = reckoning.raids(s, HIS, HOME, [4, 9], 4)
    assert asked == [(4, walk), (9, walk + aims.wait(s, 5))]
    assert (now.gold, later.gold) == (400, 900) and (now.lost, later.lost) == (1.0, 2.25)
    assert now.work == later.work == walk + 50, "the waiting is told by itself"


def test_who_comes_to_those_at_his_houses_goes_in_with_their_next_wave(monkeypatch):
    s, reckoning, asked = picture(), aims.Aims(), []
    walk = aims.apart(HOME, s["keeps"][HIS]) * assassin.WALK
    theirs = [
        aims.After(0.0, 0, 0.0, "all", 3.0),
        aims.After(walk - 100, 100, 0.2, "most", 2.8),
        aims.After(walk + 900, 400, 0.6, "some", 2.4),
        aims.After(walk + 2900, 800, 1.0, "none", 2.0),
    ]
    monkeypatch.setattr(aims, "course", lambda offers, men, hits: theirs)

    def waves(left, men, hits, before):
        asked.append((left, men, before))
        return 1000.0, 1000.0, 0.7

    monkeypatch.setattr(aims, "waves", waves)
    (one,) = reckoning.raids(s, HIS, HOME, [4], 4, helpers=3)
    assert asked == [("some", 4 + 2.4, walk + 900)] and one.work == walk + 900 + 1000
    # in the same time the others would have done half of their next wave without them
    assert (one.gold, one.lost) == (pytest.approx(1000 - 200), pytest.approx(0.7 - 0.2))
    # whoever is not raised yet comes later still
    late = aims.wait(s, 2)
    theirs[2] = theirs[2]._replace(ticks=walk + late / 2)
    asked.clear()
    (one,) = reckoning.raids(s, HIS, HOME, [4], 2, helpers=3)
    assert asked == [("none", 4 + 2.0, walk + 2900)] and one.waits == late < 2900
    # and to those who have done with it they come when they come
    del theirs[2:], asked[:]
    (one,) = reckoning.raids(s, HIS, HOME, [4], 4, helpers=3)
    assert asked == [("most", 4 + 2.8, walk)] and (one.gold, one.work) == (1000, walk + 1000)


def test_two_men_more_at_his_houses_bring_what_would_not_fall_without_them():
    s, reckoning = picture(houses=[*CASTLE, *VILLAGE]), aims.Aims()

    def more(helpers):
        return sum(one.gold for one in reckoning.raids(s, HIS, HOME, [2], 2, helpers))

    # the first two take what they can get; of what eight others do anyway nothing is theirs
    assert more(0) > 2 * more(2) > 2 * more(4) > 0 == more(8)


def test_of_a_wave_that_is_under_way_as_much_counts_as_is_over():
    states = [aims.After(0.0, 0, 0, {}, 5), aims.After(200.0, 100, 1, {}, 4)]
    states.append(aims.After(300.0, 200, 3, {}, 2))
    assert [aims.by(states, ticks) for ticks in (0, 100, 200)] == [(0, 0), (50, 0.5), (100, 1)]
    assert [aims.by(states, ticks) for ticks in (250, 300, 900)] == [(150, 2), (200, 3), (200, 3)]


def test_where_nobody_knows_his_lord_there_is_no_way_to_him():
    s = picture()
    s["lord_tiles"] = {}
    assert aims.Aims().way(s, HIS, HOME) is None
    assert aims.Aims().storms(s, HIS, HOME, 20) == []


def test_what_is_left_to_have_at_an_enemy_others_are_out_against(monkeypatch):
    s, reckoning = picture(), aims.Aims()
    lord, houses = (
        aims.Aim(HIS, what, 5, 1000.0, 100.0, chance=0.5, lost=2.0) for what in ("lord", "houses")
    )
    monkeypatch.setattr(reckoning, "storms", lambda *_told: [lord])
    monkeypatch.setattr(reckoning, "raids", lambda *_told: [houses])
    monkeypatch.setattr(reckoning, "falls_to", lambda *_told: (0.25, 900.0))
    pays = aims.rent(5, 100.0)
    # who is at his lord now brings him down in one of two cases, who is on the way in one of four
    storm, raids = reckoning.offers(s, HIS, HOME, 5, Others(3, 0.5))
    assert (storm.gold, storm.lost) == (500, 1.0), "the time of a storm is in it already"
    assert (raids.gold, raids.lost) == (1000 * 0.5 * 0.75 - pays, 0.75)
    # and what they do to him she keeps in mind: he falls to one of these or the other
    assert reckoning.under_way == [aims.Aim(HIS, "lord", 3, 0.0, 900.0, 1 - 0.5 * 0.75)]
    # nobody else is out against him
    reckoning.under_way = []
    alone = reckoning.offers(s, HIS, HOME, 5)
    assert [(aim.gold, aim.lost) for aim in alone] == [(1000, 2.0), (1000 - pays, 2.0)]
    assert reckoning.under_way == []
    # those who are at him already take no longer than a storm does
    reckoning.offers(s, HIS, HOME, 5, Others(0, 0.5))
    assert [(aim.work, aim.chance) for aim in reckoning.under_way] == [(aims.STORM, 0.5)]


def test_what_those_do_who_are_out_is_told_anew_with_every_choice():
    s, reckoning = picture(foes=guard(8)), aims.Aims()
    reckoning.choose(s, 0, {HIS: Others(20)})
    (one,) = reckoning.under_way
    assert (one.enemy, one.what, one.men) == (HIS, "lord", 20) and one.chance == 1
    # nobody more could add anything to that: it is not that she knows no way to him
    assert not [aim for aim in reckoning.looked_at if aim.what == "lord"]
    reckoning.choose(s, 0)
    assert reckoning.under_way == []


def test_whom_she_could_raise_at_once_is_not_there_yet(monkeypatch):
    """With gold and peasants for all of them nobody has to be waited for - but they have to be raised. She took them for men who
    were there, raised none and sent the few who stood at home (the thirteenth checker, 27.12.2026)."""
    s = picture(means={"gold": 5000, "income": 1.0, "fire": 30, "arrivals": 50.0})
    reckoning = offered(monkeypatch, (HIS, 14, 5000, 100, 0.0), (HIS, 4, 200, 100, 0.0))
    for have in (0, 1, 13):
        plan = reckoning.choose(s, have)
        assert plan.now is None and plan.more.men == plan.men == 14, have
        assert plan.gain == pytest.approx(5000 / 100 - (200 / 100 if have >= 4 else 0))
    plan = reckoning.choose(s, 14)
    assert plan.now.men == 14 and (plan.more, plan.men, plan.gain) == (None, 0, 0)
    # and those of the second aim are raised while the first ones go
    s = dict(both(), means=s["means"])
    two = offered(monkeypatch, (HIS, 6, 900, 100, 0.0), (OTHER, 5, 300, 100, 0.0))
    plan = two.choose(s, 6)
    assert (plan.now.enemy, plan.more.enemy, plan.men) == (HIS, OTHER, 11)
    assert plan.gain == pytest.approx(3)
    assert two.choose(s, 11).men == 0


def test_of_what_there_is_at_the_other_enemy_the_best_comes_second(monkeypatch):
    s, best = both(), (OTHER, 4, 900, 100, 0.0)
    for others in ([best, (OTHER, 5, 300, 100, 0.0)], [(OTHER, 5, 300, 100, 0.0), best]):
        plan = offered(monkeypatch, (HIS, 6, 2000, 100, 0.0), *others).choose(s, 20)
        assert (plan.now.enemy, plan.more.enemy, plan.more.men) == (HIS, OTHER, 4)


# --- a castle only water shuts ---

WATER = {(x, y) for x in (230, 231) for y in range(140, 270)}  # between her keep and his castle
ISLAND = Ground((150, 140), (279, 269), moats=WATER)
SENT = 13  # twice the six who open a lane there, and one for those who fall on the way


def over_water(ground=ISLAND, **more):
    s = picture(fills=True, **more)
    return dict(s, scene=ground.looks(s))


def test_where_only_water_keeps_them_from_him_slaves_open_a_way():
    s = over_water()
    way = aims.Aims().way(s, HIS, HOME)
    lane = set(way.opening.lane.tiles)
    assert way.opening.slaves == SENT
    # they wait before the water until it is open, and the reckoning of the storm goes over it
    assert way.walk[0] == HOME and not lane & set(way.walk) and lane & set(way.entry)
    assert way.walk[-1] == way.entry[0] and aims.apart(way.entry[-1], LORD_AT) == 2
    assert all(map(s["scene"]().hidden, way.walk))


def test_without_the_order_for_it_or_from_the_field_nobody_opens_anything():
    s = over_water()
    assert aims.Aims().way(dict(s, fills=False), HIS, HOME) is None
    assert aims.Aims().way(s, HIS, (200, 200)) is None
    # but those who are on their way behind slaves are told where these open it
    opening = aims.Aims().way(s, HIS, HOME).opening
    way = aims.Aims().way(s, HIS, (200, 200), opening)
    assert way.opening is opening and way.walk[0] == (200, 200)
    assert set(opening.lane.tiles) & set(way.entry)


def test_who_goes_behind_slaves_does_not_climb_his_walls_instead(monkeypatch):
    s = over_water()
    opening = aims.Aims().way(s, HIS, HOME).opening
    monkeypatch.setattr(aims.Aims, "gathered", lambda *_told: "over his wall")
    assert aims.Aims().way(s, HIS, (200, 200), opening).opening is opening


def test_where_a_way_leads_in_nobody_needs_slaves():
    gap = Ground((150, 140), (279, 269), moats=WATER - {(230, 200), (231, 200)})
    reckoning, opening = aims.Aims(), aims.Aims().way(over_water(), HIS, HOME).opening
    assert reckoning.way(over_water(gap), HIS, HOME).opening is None
    assert reckoning.way(over_water(gap), HIS, (200, 200), opening).opening is None


def slower(way, **more):
    """The same way with another opening."""
    return way._replace(opening=way.opening._replace(**more))


def test_they_get_at_him_when_they_are_there_and_the_way_is_open():
    way = aims.Aims().way(over_water(), HIS, HOME)
    walk = (len(way.walk) - 1) * assassin.PACE
    assert aims.reaches(slower(way, ticks=walk + 300)) == walk + 300
    assert aims.reaches(slower(way, ticks=walk - 300)) == walk
    assert aims.reaches(way._replace(opening=None)) == walk


def test_a_storm_behind_slaves_takes_as_long_as_they_do_and_whoever_of_them_falls_is_paid_for():
    def storms(**opening):
        s, reckoning = over_water(foes=guard(4), stake=4000, spades=range(SENT)), aims.Aims()
        way = slower(reckoning.way(s, HIS, HOME), **opening)
        reckoning.ways[HIS] = LATE, LORD_AT, way
        return reckoning.storms(s, HIS, HOME, 16)

    usual, dear, long = (
        storms(lost=0, ticks=5000),
        storms(lost=5, ticks=5000),
        storms(lost=0, ticks=7000),
    )
    assert {aim.slaves for aim in usual} == {SENT}
    price = 5 * (raid.SLAVE_COSTS + raid.LIFE)
    assert [one.gold - other.gold for one, other in zip(usual, dear, strict=True)] == [
        pytest.approx(price)
    ] * len(usual)
    assert long[-1].work - usual[-1].work == pytest.approx(2000)
    assert not {aim.slaves for aim in aims.Aims().storms(picture(), HIS, HOME, 16)} - {0}


def test_how_often_slaves_have_opened_a_castle_tells_how_likely_they_will():
    reckoning = aims.Aims()
    assert reckoning.opens(HIS) == 1
    for opened, likely in (([1, 0], 1 / 2), ([2, 0], 1 / 3), ([2, 1], 2 / 3), ([1, 1], 1)):
        reckoning.lanes[HIS] = opened
        assert reckoning.opens(HIS) == pytest.approx(likely) and reckoning.opens(OTHER) == 1
    s = over_water(foes=guard(4), stake=4000)
    sure, half = aims.Aims(), aims.Aims()
    half.lanes[HIS] = [1, 0]
    one, other = (reckoning.storms(s, HIS, HOME, 40)[-1] for reckoning in (sure, half))
    assert (one.men, one.chance, one.lost) == (other.men, 2 * other.chance, 2 * other.lost)
    # the slaves fall whether they get through or not. And where every second time nobody gets in it takes longer until he has
    # fallen, but not twice as long: whom nobody lets in does not fall
    price = sure.way(s, HIS, HOME).opening.lost * (raid.SLAVE_COSTS + raid.LIFE)
    assert price > 0 and (one.gold + price) / 2 < other.gold + price < one.gold + price


def test_while_slaves_are_at_it_already_nobody_needs_more_of_them():
    s = over_water(foes=guard(4), stake=4000, spades=[])
    alone, joins = aims.Aims(), aims.Aims()
    assert {aim.slaves for aim in alone.storms(s, HIS, HOME, 16)} == {SENT}
    assert {aim.slaves for aim in joins.storms(dict(s, opens={HIS}), HIS, HOME, 16)} == {0}


def test_those_who_stand_before_the_water_without_slaves_bring_nobody_down():
    s = over_water(foes=guard(4), stake=4000)
    assert aims.Aims().falls_to(s, HIS, HOME, 30) == (0.0, 0.0)
    falls, ticks = aims.Aims().falls_to(dict(s, opens={HIS}), HIS, HOME, 30)
    assert falls == 1 and ticks > aims.Aims().way(s, HIS, HOME).opening.ticks
    # so what others who are out bring does not count when slaves have to come first
    helped, alone = (aims.Aims().storms(s, HIS, HOME, 16, helpers)[-1] for helpers in (30, 0))
    assert helped.gold >= 0.9 * alone.gold


def test_slaves_who_are_missing_are_raised_before_anybody_goes():
    rich = {"gold": 2000, "income": 1.0, "fire": 20, "arrivals": 50.0}
    s = over_water(houses=[], stake=9000, means=rich)
    plan = aims.Aims().choose(dict(s, spades=[]), 40)
    assert plan.now is None and (plan.more.what, plan.more.slaves) == ("lord", SENT)
    assert plan.slaves == SENT and plan.men == 0 < plan.gain
    plan = aims.Aims().choose(dict(s, spades=range(SENT - 1)), 40)
    assert plan.now is None and plan.slaves == SENT
    plan = aims.Aims().choose(dict(s, spades=range(SENT)), 40)
    assert (plan.now.what, plan.now.slaves, plan.slaves, plan.more) == ("lord", SENT, 0, None)


@pytest.mark.parametrize("missing", [SENT, 3, 0])
def test_a_storm_waits_for_the_slaves_it_takes_as_it_does_for_men(missing):
    slow = {"gold": 0, "income": 1.0, "fire": 0, "arrivals": 50.0}
    s = over_water(foes=guard(4), stake=4000, means=slow, spades=range(SENT - missing))
    there = [aim for aim in aims.Aims().storms(s, HIS, HOME, 16) if aim.men <= 16]
    assert {aim.waits for aim in there} == {missing * 50}


def test_two_castles_that_take_slaves_take_them_together():
    offers = {
        enemy: [aims.Aim(enemy, "lord", 5, 1000.0, 100.0, slaves=12)] for enemy in (HIS, OTHER)
    }
    rich = {"gold": 9000, "income": 1.0, "fire": 0, "arrivals": 50.0}

    def plan(spades):
        reckoning = aims.Aims()
        reckoning.offers = lambda s, enemy, *_more: offers[enemy]
        return reckoning.choose(dict(both(means=rich), spades=range(spades)), 10)

    enough, short = plan(24), plan(23)
    assert (enough.now.slaves, enough.more.slaves, enough.slaves, enough.men) == (12, 12, 0, 0)
    assert (short.now.slaves, short.more.slaves, short.slaves) == (12, 12, 24)
    assert (enough.more.waits, short.more.waits) == (0, 50)
    assert enough.gain == 0 < short.gain


def test_the_time_of_a_storm_is_paid_for_only_once():
    s, reckoning = over_water(foes=guard(4), stake=4000, houses=()), aims.Aims()

    def pays(s):
        """{men: what she takes off for the time of a storm by so many}"""
        storms = {aim.men: aim for aim in reckoning.storms(s, HIS, HOME, 40)}
        offers = reckoning.offers(s, HIS, HOME, 40)
        assert offers
        return {aim: storms[aim.men].gold - aim.gold for aim in offers}

    assert set(pays(s).values()) == {0}, "it says how soon he has fallen"
    # those who have nobody to wait for have to bring back what they cost in that time, and so have the slaves
    nobody = pays(dict(s, means=None, spades=range(SENT)))
    assert all(gold == pytest.approx(aims.rent(a.men, a.work, SENT)) for a, gold in nobody.items())
    assert aims.rent(10, 960, SENT) - aims.rent(10, 960) == SENT * raid.SLAVE_COSTS / 10


def test_who_waits_for_slaves_goes_at_his_houses_meanwhile():
    """The slaves have to be paid and to come to her fire as men do."""
    s = picture(means={"gold": 0, "income": 1.0, "fire": 0, "arrivals": 50.0})
    later = aims.Aim(HIS, "lord", 5, 1000.0, 1000.0, waits=600.0, slaves=12)
    raids = aims.Aim(HIS, "houses", 5, 900.0, 400.0)
    now, more, gain = aims.Aims.meanwhile(dict(s, spades=[]), later, [raids], 5)
    assert now == raids and more.waits == 12 * 50 and gain > 0
    # four of them are missing: they come while the men are at his houses
    now, more, _ = aims.Aims.meanwhile(dict(s, spades=range(8)), later, [raids], 5)
    assert now == raids and more.waits == raids.work > 4 * 50


def test_whom_he_raised_last_still_stands_at_his_campground_and_the_others_beside_his_lord(
    monkeypatch,
):
    camp = raid.House(70, HIS, raid.CAMP, (LORD_AT[0] - 23, LORD_AT[1] - 3))
    way = [(x, LORD_AT[1]) for x in range(LORD_AT[0] - 30, LORD_AT[0])]
    reckoning, then = aims.Aims(), LATE + 500
    settled = then - aims.SETTLED
    monkeypatch.setattr(
        reckoning, "growth", lambda _s, _enemy, tick: (5 if tick > settled else 3, 1.0)
    )

    def met(houses):
        return [one[0] for one in reckoning.castle(picture(houses=houses), HIS, way, then).comes]

    at_camp, at_lord = met([camp]), met([])
    assert len(at_camp) == len(at_lord) == 5 and len(set(at_lord)) == 1
    assert at_camp[2:] == at_lord[2:], "three have been with his lord for long"
    assert max(at_camp[:2]) < at_lord[0], (
        "they meet the last two on their way, long before his lord"
    )


def test_at_his_castle_the_ticks_they_hang_at_a_wall_are_no_tiles_to_walk():
    way = [(x, LORD_AT[1]) for x in range(LORD_AT[0] - 12, LORD_AT[0])]
    over = way[:6] + [way[5]] * 29 + way[6:]
    on_foot, climbing = (aims.Aims().castle(picture(), HIS, entry, LATE) for entry in (way, over))
    assert on_foot.walks[0] == climbing.walks[0] == 11
    assert on_foot.in_file([0] * 40) == climbing.in_file([0] * 40)


def oil(way, pourers, men, burns=lambda _tile: True):
    """How a storm on this way ends at a castle with nobody but these with their pots: (left of his lord, ticks, lost)."""
    nobody, pots = [{}] * len(way), storm.poured(way, pourers, burns)
    castle = storm.Storm(nobody, [True] * len(way), [], aims.FIGHT, ASSASSIN, LORD, pots=pots)
    return castle.played(castle.fresh(men))


def test_a_pot_of_oil_burns_whoever_goes_through_it():
    way = [(x, 50) for x in range(20)]
    none, beside, far = (oil(way, at, 20) for at in ([], [((8, 53), False)], [((8, 55), False)]))
    assert beside[2] > none[2] + 5 * aims.FULL
    assert far == none, "he pours only at who is within four tiles of him"
    assert oil(way, [((8, 55), True)], 20)[2] > none[2] + 5 * aims.FULL, "five from up on a wall"


def test_he_pours_at_two_of_them_and_nothing_burns_on_a_wall():
    way = [(x, 50) for x in range(20)]
    pourer = [((8, 53), False)]
    assert oil(way, pourer, 1) == oil(way, [], 1), "for one man alone he keeps his pot"
    assert oil(way, pourer, 20, burns=lambda _tile: False) == oil(way, [], 20)
    steps = storm.poured(way, pourer, lambda tile: tile[0] != 6)
    assert steps == [(4, frozenset({0, 1, 2, 3, 4, 5, 7, 8}))]
    assert storm.poured(way, pourer, lambda tile: tile[0] != 4) == [], "his pot falls on a wall"


def test_her_reckoning_knows_who_stands_with_a_pot_beside_the_way():
    way = [(x, LORD_AT[1]) for x in range(LORD_AT[0] - 30, LORD_AT[0])]
    at = LORD_AT[0] - 15, LORD_AT[1] + 2
    reckoning = aims.Aims()
    assert not reckoning.castle(picture(), HIS, way, LATE).pots
    assert len(reckoning.castle(picture(pourers={HIS: [at]}), HIS, way, LATE).pots) == 1


def test_the_course_of_a_storm_is_the_one_she_reckons_with_and_names_what_takes_their_health():
    way = [(x, 50) for x in range(20)]
    archers = {nr: (ARCHER, 8) for nr in range(2)}
    castle = storm.Storm(
        [archers] * 20,
        [True] * 20,
        [(4, SPEARMAN), (6, SWORDSMAN)],
        aims.FIGHT,
        ASSASSIN,
        LORD,
        burns=[0] * 10 + [2] * 5 + [0] * 5,
        pots=storm.poured(way, [((8, 53), False)], lambda _tile: True),
    )
    men = castle.fresh(120)
    left, ticks, lost = castle.played(men, 1.2, 0.5)
    course = castle.course(men, 1.2, 0.5)
    assert course[-1][0] == ticks and course[-1][2] == left == 0
    assert all(had >= has for had, has in itertools.pairwise(row[1] for row in course))
    assert all(part > 0 for part in course[-1][3:]), "shots, flames, oil, the lord and his fighters"
    assert sum(course[-1][3:]) >= lost, "a blow takes no more than a man has left"
    assert castle.played(men, 1.2, 0.5) == (left, ticks, lost)


def test_more_gold_is_of_use_as_far_as_men_and_houses_can_take_it():
    means = {"gold": 40000, "income": 0.0, "fire": 0, "arrivals": 50.0, "wants": 0}
    men = aims.PAYS_BACK / 50 * aims.DEAREST
    assert aims.of_use(means) == pytest.approx(math.exp(1 - 40000 / men))
    assert (
        aims.of_use(means | {"gold": men / 2})
        == 1.0
        == aims.of_use(means | {"arrivals": None})
        == aims.of_use({})
    )
    # more at her fire, more to build: more of it is of use. More that comes in: less
    assert (
        aims.of_use(means | {"fire": 20})
        > aims.of_use(means)
        < aims.of_use(means | {"wants": 5000})
    )
    assert aims.of_use(means | {"income": 1.0}) < aims.of_use(means)
