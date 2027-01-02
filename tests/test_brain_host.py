"""Her host (ai/brain/host.py): whom she raises for it, when it sets out, what it goes at and when it comes home - on the meadow of the
strike tests, without the game."""

import collections

import pytest
from open_ground import Ground, load
from test_brain_strike import ARCHER, HIS, HIS_LORD, HOME, KEEP, LATE, LORD, picture

host, raid = load("host"), load("raid")
SWORD, RIDER, SLINGER = 75, 74, 72  # source: ai/catalog/units.json
RICH = {"gold": 30000, "income": 1.0, "fire": 10, "arrivals": 50}  # source: made up for these tests
POOR = dict(RICH, gold=1000)  # source: made up for these tests
FARM = raid.House(700, HIS, 30, (KEEP[0] - 30, KEEP[1]))  # source: made up for these tests
MINE = raid.House(701, HIS, 6, (KEEP[0] - 30, KEEP[1] + 12))  # source: made up for these tests
NOBODY = {HIS: (0, 1)}  # source: made up for these tests
STATION = 60  # source: made up for these tests - tiles before his keep, out of everybody's reach


def his_men(kind=ARCHER, number=8, at=(KEEP[0] + 2, KEEP[1])):
    return {500 + n: (kind, at) for n in range(number)}


def seen(men=(), foes=(), at=HOME, kind=SWORD, tick=LATE, means=RICH, houses=(FARM, MINE), **more):
    s = picture(dict.fromkeys(men, at), dict(foes), houses=houses, tick=tick, means=means, **more)
    s["kinds"] = dict.fromkeys(men, kind)
    s["enemy_lords"] = {HIS: HIS_LORD}
    return s


def wants(one, s, have=(), prize=5000):
    return one.wants(s, collections.Counter(have), lambda *_: (0, 1), lambda _: prize)


def decide(one, s, holds=True, needed=False):
    return one.decide(s, sorted(s["positions"]), lambda _units: holds, needed)


def marching(foes=None, **more):
    """A host that has just set out, and its men."""
    one, foes = host.Host(), his_men() if foes is None else foes
    plan = wants(one, seen(foes=foes, **more))
    men = list(range(201, 201 + sum(plan.men.values())))
    ((units, verb, station, why, enemy),) = decide(one, seen(men, foes, **more))
    assert (units, verb, why, enemy) == (men, "move", "host_gathers", HIS)
    return one, men, station


# --- how many ---


def test_the_mix_wins_and_with_one_man_less_it_does_not():
    his = {ARCHER: 30, SWORD: 10, LORD: 1.0}
    men = host.mix(his, {}, RICH)
    assert host.battle.wins(men, his, host.FIGHT)
    for kind in men:
        fewer = {**men, kind: men[kind] - 1}
        assert len(men) > 1 or not host.battle.wins(fewer, his, host.FIGHT)


def test_whom_she_has_already_nobody_waits_for():
    his = {SWORD: 20, LORD: 1.0}
    short = dict(
        POOR, gold=0, income=0.0, fire=0
    )  # source: made up for these tests - nobody new comes
    archers = {70: 150}  # source: made up for these tests
    assert set(host.mix(his, {**archers, SWORD: 40}, short)) <= {70, SWORD}
    assert host.until({SWORD: 5}, short) == float("inf") and host.until({}, short) == 0


def test_an_army_nobody_beats_gets_no_host():
    assert host.mix({SWORD: 5000}, {}, RICH) is None  # source: made up for these tests
    one = host.Host()
    assert wants(one, seen(foes=his_men(SWORD, 5), defence_kinds={HIS: {SWORD: 5000}})) is None


def test_the_host_grows_with_his_army():
    few, many = (wants(host.Host(), seen(foes=his_men(number=n))) for n in (4, 40))
    assert sum(few.men.values()) < sum(many.men.values())


def test_what_comes_to_him_until_then_is_reckoned_with():
    s = seen(foes=his_men())
    now = host.Host().wants(s, {}, lambda *_: (0, 1), lambda _: 5000)
    later = host.Host().wants(s, {}, lambda *_: (30, 2), lambda _: 5000)
    assert sum(later.men.values()) > sum(now.men.values())


def test_a_host_that_brings_less_than_falls_for_it_is_not_raised():
    alone = seen(foes=his_men(SWORD, 0), houses=())
    assert wants(host.Host(), alone, prize=5000)
    assert wants(host.Host(), alone, prize=0) is None


def test_a_man_brings_more_when_fewer_are_missing_and_a_lord_who_stands_long_counts_less():
    plan = host.Plan(HIS, {SWORD: 10}, gain=1000, lord=800, work=500)
    assert plan.each({SWORD: 8}, RICH) > plan.each({}, RICH) > plan.each({}, RICH, stands=9000)


def test_one_enemy_is_reckoned_anew_at_a_look_and_not_before_its_time():
    one, asked = host.Host(), []

    def growth(enemy, _then):
        asked.append(enemy)
        return 0, 1

    for tick in (LATE, LATE + 40, LATE + host.SURVEY):
        one.wants(seen(foes=his_men(), tick=tick), {}, growth, lambda _: 5000)
    assert asked == [HIS, HIS]


def test_who_is_missing_most_comes_first():
    one = host.Host()
    one.plan = host.Plan(HIS, {SWORD: 10, 70: 4})
    assert one.missing({SWORD: 5, 70: 1}) == [(70, 3, 4), (SWORD, 5, 10)]
    assert one.missing({SWORD: 10, 70: 4}) == []


# --- what they do ---


def test_they_wait_at_home_until_all_of_them_are_there():
    one = host.Host()
    plan = wants(one, seen(foes=his_men()))
    men = list(range(201, 200 + sum(plan.men.values())))
    assert decide(one, seen(men, his_men())) == [] and not one.out
    assert decide(one, seen([*men, 299], his_men())) and len(one.out) == len(men) + 1


@pytest.mark.parametrize("why", [{"holds": False}, {"needed": True}])
def test_nobody_goes_while_her_keep_needs_them(why):
    one = host.Host()
    plan = wants(one, seen(foes=his_men()))
    men = list(range(201, 201 + sum(plan.men.values())))
    assert decide(one, seen(men, his_men()), **why) == [] and not one.out


def test_the_force_checks_again_before_leaving_against_reinforcements():
    one = host.Host()
    one.plan = host.Plan(HIS, {SWORD: 1})  # source: made up for this test
    men = [201]  # source: made up for this test
    foes = his_men(SWORD, 12)  # source: made up for this test
    assert decide(one, seen(men, foes)) == [] and not one.out


def test_defenders_in_the_summary_also_count_when_their_positions_are_missing():
    s = seen(foes=his_men(SWORD, 2))  # source: made up for this test
    s["defence_kinds"] = {HIS: {SWORD: 5}}  # source: made up for this test
    assert host.Host._met(s, HIS) == {SWORD: 5}


def test_riders_with_room_to_escape_are_not_priced_as_targets_on_foot():
    at = (KEEP[0] - 15, KEEP[1])  # source: made up for this test, open ground
    for kind, expected in ((RIDER, 0), (SWORD, host.units.price(SWORD))):
        s = seen(foes=his_men(kind, 1, at), houses=(FARM,), lord=None)
        assert host.Host._prey(s, s["scene"](), HOME, HIS).men == expected


def test_the_host_moves_its_gathering_place_when_a_shooter_reaches_it(monkeypatch):
    one, men, station = marching()
    safer = (station[0] - host.THERE, station[1])
    monkeypatch.setattr(one, "_station", lambda *_: safer)
    s = seen(men, his_men(), tick=LATE + host.THINKS)
    scene = s["scene"]()
    monkeypatch.setattr(scene, "shot", lambda tile: tile == station)
    (order,) = decide(one, s)
    assert order[1:4] == ("move", safer, "host_gathers")


def test_they_gather_where_no_shooter_hits_them_and_go_on_together():
    one, men, station = marching()
    s = seen(men, his_men())
    assert not s["scene"]().shot(station) and host.apart(station, KEEP) < host.apart(HOME, KEEP)
    half = seen(men, his_men(), at=station, tick=LATE + 40)
    half["positions"].update(dict.fromkeys(men[: len(men) // 2], HOME))
    ((_, verb, aim, why, _),) = decide(one, half)
    assert (verb, aim, why) == ("move", station, "host_gathers")
    told = decide(one, seen(men, his_men(), at=station, tick=LATE + 80))
    assert {why for *_, why, _ in told} != {"host_gathers"}


def test_his_men_come_first_and_not_more_than_three_go_at_one():
    one, men, _ = marching()
    foes = his_men(at=(KEEP[0] - 20, KEEP[1]))
    one.band.station = None
    told = decide(one, seen(men, foes, at=(KEEP[0] - 24, KEEP[1]), tick=LATE + 80))
    fights = [(units, aim) for units, verb, aim, why, _ in told if why == "host_fights"]
    assert fights and all(aim in foes and len(units) <= host.AT_ONE for units, aim in fights)


def test_with_his_men_gone_they_go_at_his_lord():
    one, men, _ = marching()
    one.band.station = None
    ((units, verb, aim, why, _),) = decide(
        one, seen(men, at=(KEEP[0] - 24, KEEP[1]), tick=LATE + 80)
    )
    assert (units, verb, aim, why) == (men, "attack", HIS_LORD, "host_storms")


def test_without_a_way_to_his_lord_they_tear_down_what_stands_outside():
    one, men, _ = marching(foes={}, lord=None)
    one.band.station = None
    told = decide(one, seen(men, at=(KEEP[0] - 40, KEEP[1]), tick=LATE + 80, lord=None))
    assert {(verb, why) for _, verb, _, why, _ in told} == {("raze", "host_razes")}
    assert {aim for _, _, aim, *_ in told} <= {FARM.number, MINE.number}
    assert sorted(nr for units, *_ in told for nr in units) == men


def test_when_nothing_is_left_they_are_free_again():
    one, men, _ = marching(foes={}, lord=None)
    one.band.station = None
    assert (
        decide(one, seen(men, houses=(), at=KEEP, tick=LATE + 80, lord=None)) == [] and not one.out
    )


@pytest.mark.parametrize("why", ["needed", "loses", "he has fallen"])
def test_they_come_home(why):
    one, men, station = marching()
    foes = his_men(SWORD, 90, (KEEP[0] - 20, KEEP[1])) if why == "loses" else his_men()
    one.band.station = None
    s = seen(men, foes, at=(KEEP[0] - 24, KEEP[1]), tick=LATE + 80)
    if why == "he has fallen":
        s["enemies"] = []
    assert decide(one, s, needed=why == "needed") == [] and not one.out


R = 10  # source: made up for these tests - so far from his keep his wall stands
RING = [  # source: made up for these tests
    (KEEP[0] + x, KEEP[1] + y)
    for x in range(-R, R + 1)
    for y in range(-R, R + 1)
    if R in (abs(x), abs(y))
]
WALLED = Ground((150, 140), (279, 269), walls=RING)  # source: made up for these tests
INSIDE = raid.House(702, HIS, 19, (KEEP[0] + 4, KEEP[1] - 7))  # source: made up for these tests


def walled(men=(), archers=8, houses=(FARM, MINE, INSIDE), **more):
    s = seen(men, his_men(number=archers), houses=houses, **more)
    return dict(s, scene=WALLED.looks(s))


def test_behind_a_closed_wall_only_what_stands_outside_counts():
    one = host.Host()
    s = walled()
    prey = one._prey(s, s["scene"](), HOME, HIS)
    assert {number for _, _, number, _ in prey.houses} == {FARM.number, MINE.number}
    assert not prey.lord and prey.men == 0
    plan = wants(one, s)
    assert plan is None or plan.lord == 0


def test_a_house_whose_fire_costs_more_than_it_brings_is_left_alone():
    near = raid.House(703, HIS, 30, (KEEP[0] - R - 8, KEEP[1]))  # source: made up for these tests
    around = [
        (near.corner[0] + x, near.corner[1] + y) for x in (-9, 11) for y in (-9, 11)
    ]  # source: made up for these tests
    for each, stays in ((1, True), (300, False)):  # source: made up for these tests
        foes = {500 + n: (ARCHER, around[n % 4]) for n in range(4 * each)}
        s = seen(foes=foes, houses=(near,), lord=None)
        prey = host.Host._prey(s, s["scene"](), HOME, HIS)
        assert bool(prey.houses) is stays
        assert prey.men == 4 * each * host.units.price(ARCHER)


def test_a_lord_behind_a_closed_wall_is_not_among_those_they_have_to_beat(monkeypatch):
    met = []
    real = host.mix
    monkeypatch.setattr(host, "mix", lambda his, *more: met.append(dict(his)) or real(his, *more))
    foes = his_men(at=(KEEP[0] - R - 20, KEEP[1]))
    for scenery in (WALLED, None):
        s = seen(foes=foes, houses=(FARM,))
        wants(host.Host(), s if scenery is None else dict(s, scene=scenery.looks(s)))
    assert [LORD in his for his in met] == [False, True]


def test_who_falls_is_taken_off_what_they_bring_by_what_her_gold_is_worth_to_her():
    gains = {
        use: host.Host()
        .wants(seen(foes=his_men()), {}, lambda *_: (0, 1), lambda _: 5000, use)
        .gain
        for use in (0.0, 0.5, 1.0)
    }
    assert gains[0.0] > gains[0.5] > gains[1.0]
    assert gains[0.0] - gains[1.0] == pytest.approx(2 * (gains[0.0] - gains[0.5]))


def test_they_gather_no_nearer_than_the_last_tile_out_of_his_fire():
    foes = his_men(
        at=(KEEP[0] - 6, KEEP[1])
    )  # and no house: they go for his lord, under their fire
    one, men, station = marching(foes, houses=())
    s = seen(men, foes, houses=())
    scene = s["scene"]()
    way = scene.way(SWORD, HOME, s["lord_tiles"][HIS]).tiles
    at = [tuple(tile) for tile in way].index(station)
    assert not any(scene.shot(tile) for tile in way[: at + 1]) and scene.shot(way[at + 1])


def test_her_own_keep_does_not_shut_the_host_in():
    # the tile of her keep is built over: whoever sets out does so from beside it
    block = [(HOME[0] + x, HOME[1] + y) for x in range(-2, 3) for y in range(-2, 3)]
    ground = Ground((150, 140), (279, 269), walls=block)
    s = seen(foes=his_men())
    s = dict(s, scene=ground.looks(s))
    assert wants(host.Host(), s) is None
    assert wants(host.Host(), dict(s, gathers=(HOME[0] + 5, HOME[1])))


def test_no_host_goes_at_a_closed_castle_with_nothing_outside():
    assert wants(host.Host(), walled(houses=(INSIDE,))) is None


def test_who_shoots_is_not_missing_in_the_mix_of_the_post():
    assert set(host.RAISED) == {70, SLINGER, RIDER, SWORD}


# --- what the checker of 30.12.2026 found ---

ELSE = (  # source: made up for these tests, where another enemy's men stand
    KEEP[0] + 12,
    KEEP[1] + 8,
)


def played(one, s_of, looks=120, pace=3):  # source: made up for these tests
    """How often a host sets out while the looks go by, 40 ticks each: her men walk `pace` tiles towards what they are told."""
    plan, at, starts, out = None, {}, 0, False
    for look in range(looks):
        tick = LATE + 40 * look
        s = s_of(at, tick)
        if one.band is None:
            plan = wants(one, s) or plan
            if plan and not at:
                at = dict.fromkeys(range(201, 201 + sum(plan.men.values())), HOME)
                s = s_of(at, tick)
        told = decide(one, s)
        starts += bool(one.out) and not out
        out = bool(one.out)
        for units, verb, aim, _, _ in told:
            to = (
                aim if verb == "move" else s["hostile"].get(aim) or s["lord_tiles"].get(HIS) or KEEP
            )
            for nr in units:
                step = [max(-pace, min(pace, b - a)) for a, b in zip(at[nr], to, strict=True)]
                at[nr] = at[nr][0] + step[0], at[nr][1] + step[1]
        if not out:
            at = dict.fromkeys(at, HOME)
    return starts


def test_men_of_another_enemy_beside_his_castle_do_not_send_the_host_to_and_fro():
    others = {800 + n: (SWORD, ELSE) for n in range(60)}  # source: made up for these tests

    def s_of(at, tick):
        s = seen((), {**his_men(), **others}, tick=tick, defence_kinds={HIS: {ARCHER: 8}})
        s["positions"], s["kinds"] = dict(at), dict.fromkeys(at, SWORD)
        return s

    plan = wants(host.Host(), s_of({}, LATE))
    assert plan is None or sum(plan.men.values()) > sum(
        wants(host.Host(), seen(foes=his_men())).men.values()
    )
    assert played(host.Host(), s_of) <= 1


def test_shooters_outside_with_nothing_else_to_get_at_do_not_send_the_host_to_and_fro():
    def s_of(at, tick):
        s = seen((), his_men(at=(KEEP[0] - 30, KEEP[1])), tick=tick, houses=(), lord=None)
        s["positions"], s["kinds"] = dict(at), dict.fromkeys(at, SWORD)
        return s

    assert played(host.Host(), s_of) <= 1


def test_after_a_march_for_nothing_she_does_not_go_at_him_again_at_once():
    one, men, _ = marching()
    one.band.station = None
    many = his_men(SWORD, 90, (KEEP[0] - 20, KEEP[1]))
    decide(one, seen(men, many, at=(KEEP[0] - 24, KEEP[1]), tick=LATE + 80))
    until = one.shunned[HIS]
    assert until >= LATE + 80 + host.SURVEY and one.plan is None
    assert wants(one, seen(foes=his_men(), tick=until - 1)) is None
    assert wants(one, seen(foes=his_men(), tick=until + 1))


@pytest.mark.parametrize("foes", [{}, his_men(SWORD, 8), his_men(ARCHER, 8)])
def test_they_gather_away_from_his_castle_whoever_guards_it(foes):
    _, _, station = marching(foes, houses=())
    assert host.apart(station, seen()["lord_tiles"][HIS]) > host.FIELD


def test_who_is_held_up_on_the_way_does_not_keep_the_others_waiting_for_ever():
    one, men, station = marching()
    there = men[: len(men) // 2 + 1]

    def look(tick, near):
        s = seen(men, his_men(number=1), tick=tick)
        s["positions"].update(dict.fromkeys(near, station))
        return decide(one, s)

    assert look(LATE + 40, there)[0][3] == "host_gathers"
    told = look(LATE + 40 + host.SURVEY, there)
    assert {why for *_, why, _ in told} != {"host_gathers"} and one.out == set(there)
    one, men, station = marching()
    look(LATE + 40, ())
    assert look(LATE + 40 + host.SURVEY, ()) == [] and not one.out and one.shunned


def test_whoever_meets_somebody_on_the_way_fights_him_and_the_others_walk_on():
    one, men, _ = marching()
    foe = {900: (ARCHER, (HOME[0] + 40, HOME[1]))}  # source: made up for these tests
    s = seen(men, {**his_men(), **foe}, tick=LATE + 40)
    s["positions"][men[0]] = HOME[0] + 36, HOME[1]
    told = {why: (units, aim) for units, _, aim, why, _ in decide(one, s)}
    assert told["host_fights"] == ([men[0]], 900) and told["host_gathers"][0] == men[1:]


def test_a_look_without_a_scene_keeps_what_they_were_told():
    one, men, _ = marching()
    one.band.station = None
    told = decide(one, seen(men, at=(KEEP[0] - 24, KEEP[1]), tick=LATE + 80))
    blind = seen(men, at=(KEEP[0] - 24, KEEP[1]), tick=LATE + 80 + host.THINKS)
    assert decide(one, dict(blind, scene=None)) == told and one.out == set(men)


def test_nobody_runs_after_a_rider_he_never_catches(monkeypatch):
    one, men, _ = marching()
    monkeypatch.setattr(one, "_wins", lambda *_: True)
    one.band.station = None
    riders = his_men(RIDER, 3, (KEEP[0] - 20, KEEP[1]))
    told = decide(one, seen(men, riders, at=(KEEP[0] - 24, KEEP[1]), tick=LATE + 80))
    assert [(units, why) for units, _, _, why, _ in told] == [(men, "host_storms")]


def test_shooters_stand_by_those_who_tear_down():
    one = host.Host()
    swords = [201, 202, 203]  # source: made up for this test
    archers = [204, 205]  # source: made up for this test
    arab_archer = 70  # source: ai/catalog/units.json
    men = swords + archers
    s = seen(men, at=(KEEP[0] - 40, KEEP[1]), tick=LATE + 80, lord=None)
    s["kinds"].update(dict.fromkeys(archers, arab_archer))
    plan = host.Plan(HIS, dict(collections.Counter(s["kinds"].values())))
    one.band = host.Band(HIS, men, None, plan, s["kinds"])
    told = {verb: units for units, verb, *_ in decide(one, s)}
    assert told == {"raze": swords, "move": archers}


def test_when_her_keep_would_not_hold_without_them_more_are_raised_who_stay():
    one = host.Host()
    plan = wants(one, seen(foes=his_men()))
    men = list(range(201, 201 + sum(plan.men.values())))
    have = collections.Counter({SWORD: len(men)})
    assert one.missing(have) == []
    for tick, more in ((LATE, 1), (LATE + 40, 1), (LATE + host.SURVEY, 2)):
        assert decide(one, seen(men, his_men(), tick=tick), holds=False) == []
        assert one.missing(have)[0][1] == min(more * host.AT_A_HOUSE, len(men))
    told = decide(one, seen(men, his_men(), tick=LATE + 2 * host.SURVEY))
    assert told and one.stay == 0


def test_what_falls_with_his_lord_is_not_counted_beside_him():
    s = seen(foes={}, houses=(FARM, MINE))
    sure, never = (
        host.Host().wants(s, {}, lambda *_: (0, 1), lambda _: 5000, 0.0, held)
        for held in (1.0, 0.0)
    )
    assert sure.gain == sure.lord == 5000 and sure.work < never.work
    assert 0 < never.gain < 5000 and never.lord == 0


def test_houses_count_only_when_somebody_is_left_to_tear_them_down(monkeypatch):
    s = seen(foes=his_men(), lord=None)
    whole = wants(host.Host(), s).gain
    monkeypatch.setattr(host.battle, "fight", lambda mine, his, table, far=None: ({70: 1}, {}))
    monkeypatch.setattr(host, "mix", lambda *_: {SWORD: 1})
    assert wants(host.Host(), s).gain < whole
