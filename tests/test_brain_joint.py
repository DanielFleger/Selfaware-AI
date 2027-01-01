"""All her places at one lord at the same time (ai/brain/joint.py). On the meadow of test_brain_aims.py, without the game."""

import math

import pytest
import test_brain_aims as field
from open_ground import load

joint, aims = load("joint"), field.aims
ME, HIS, OTHER, KEEP = field.ME, field.HIS, field.OTHER, field.KEEP
SECOND, THIRD = 3, 6  # her other places
THERE = (160, 215)  # the keep of her second place
WAY_OFF = (160, 300)  # and one much farther from him than her own
MEANS = {"gold": 0, "income": 1.0, "fire": 0, "arrivals": 50.0}
NOBODY_COMES = {"gold": 0, "income": 0.0, "fire": 0, "arrivals": None}


def home(men=10, **more):
    """Her second place, with so many at its keep and nobody to come."""
    return joint.Home(**({"men": men, "at": THERE, "reaches": (HIS, OTHER)} | more))


def look(his=12, archers=0, **more):
    """A lord with so many spearmen and archers beside him, whose fall is worth more to her than all of his houses."""
    more = {"stake": 2000, "means": NOBODY_COMES, "homes": {SECOND: home()}} | more
    foes = field.guard(his) | field.guard(archers, field.ARCHER, first=900)
    return field.picture(foes=foes, **more)


def storms(s, have=10, helpers=0, enemy=HIS):
    return joint.storms(aims, aims.Aims(), s, enemy, have, helpers)


def plan(s, have=10, out=None, alone=None):
    alone = alone or aims.Plan()
    return joint.plan(aims, aims.Aims(), s, have, out or {}, alone)


# --- who can be there, and when ---


@pytest.mark.parametrize(
    ("means", "ticks", "men"),
    [
        ({"gold": 300, "fire": 9}, 0, 5),  # a man costs 60
        ({"gold": 299, "fire": 9}, 0, 4),
        ({"gold": 299, "fire": 9}, 1, 5),  # one gold a tick
        ({"gold": 900, "fire": 2}, 149, 4),  # one peasant in 50 ticks
        ({"gold": 900, "fire": 2}, 150, 5),
        ({"gold": 900, "fire": -3}, 250, 2),  # three workplaces take the first three who come
        ({"gold": 900, "fire": 4, "arrivals": None}, 9000, 4),
        ({"gold": 120, "fire": 9, "income": -1.0}, 9000, 2),  # what she has does not get less
        ({"gold": -60, "fire": 9, "income": 0.0}, 9000, 0),
        (None, 9000, 0),  # she knows nothing of it
    ],
)
def test_so_many_men_a_place_can_raise_in_so_many_ticks(means, ticks, men):
    assert joint.raised(means and MEANS | means, ticks, aims.assassin.COSTS) == men


def test_they_are_ready_when_all_of_them_together_are_enough():
    rich = MEANS | {"gold": 9000}
    slow = rich | {"arrivals": 120.0}
    homes = [home(4, means=rich), home(6, means=slow), home(3)]

    def ready(number, latest=9600):
        return joint.ready(number, homes, aims.assassin.COSTS, latest)

    assert ready(12) == ready(13) == 0
    assert ready(14) == 50 and ready(16) == 120, "two in 50 ticks each, one in 120"
    assert ready(17) == 150
    assert ready(17, latest=150) == 150 and ready(17, latest=149) == math.inf


def test_when_some_fall_in_the_meantime_they_are_ready_later_or_never():
    homes = [home(10, means=MEANS | {"gold": 9000})]  # one in 50 ticks

    def ready(number, falls):
        return joint.ready(number, homes, aims.assassin.COSTS, 9600, falls)

    assert ready(20, 0.0) == 500 and ready(10, 0.01) == 0
    assert ready(20, 0.01) == 1000, "every second one makes up for one who falls"
    assert ready(20, 0.03) == math.inf
    # with the gold for four more and nothing to come they are most after 200 ticks, and fewer from then on
    homes = [home(10, means=MEANS | {"gold": 240, "income": 0.0})]
    assert ready(12, 0.005) == 150 and ready(13, 0.005) == 200 and ready(14, 0.005) == math.inf


# --- what it brings ---


def test_a_lord_whom_neither_of_them_brings_down_falls_to_both():
    s = look(his=60, archers=8, homes={SECOND: home(13)})
    for have in (12, 13):
        alone = aims.Aims().choose(s, have)
        assert not [aim for aim in (alone.now, alone.more) if aim and aim.what == "lord"]
    rate, aim = storms(s, have=12)[-1]
    assert (aim.enemy, aim.what, aim.men, aim.every) == (HIS, "lord", 12, 25)
    assert aim.chance > 0.5 and rate > 0
    # twelve of them are hers: so much of what it brings, and of those who fall
    assert aim.rate == pytest.approx(rate * 12 / 25) and 0 < aim.lost < 12


def test_it_takes_as_long_as_the_one_who_comes_from_farthest():
    near, far = (storms(look(homes={SECOND: home(at=at)}))[-1][1].work for at in (THERE, WAY_OFF))
    pace = aims.Aims().pace(look(), field.HOME) * aims.assassin.WINDING
    assert far - near == pytest.approx(
        aims.apart(WAY_OFF, KEEP) * pace - max(aims.apart(THERE, KEEP) * pace, near_walk())
    )


def test_when_they_set_off_now_it_may_begin_before_the_last_ones_are_there():
    """In nine team probes the two castles stood 59 to 63 tiles apart and 160 to 220 from her keeps. Whoever had felled the first lord
    waited for the others until 28.12.2026."""
    near, few = {ME: [home(43, at=(KEEP[0] - 60, KEEP[1]))]}, home(4, at=WAY_OFF)
    s = look(his=40, homes={SECOND: few}, camps=near)
    found = storms(s, have=5)
    works = [aim.work for _, aim in found]
    assert {(aim.waits, aim.every) for _, aim in found} == {(0, 52)} and works == sorted(works)
    best = max(found, key=lambda one: one[0])[1]
    assert best is found[0][1] and best.chance > 0.9
    assert works[-1] - works[0] > 500, "from her keep and from the other one it is much farther"


def test_who_comes_later_is_so_many_steps_behind_when_it_begins():
    walks, men = [2000.0, 900.0, 2100.0, 950.0], [5.4, 43.0, 0.6, 2.0]
    assert joint.begins(walks, men) == [900.0, 950.0, 2000.0], "nobody comes from the third place"
    assert joint.late(walks, men, 900.0, 16) == {math.ceil(1100 / 16): 5, 4: 2}
    assert joint.late(walks, men, 2000.0, 16) == {}


def test_who_comes_later_strikes_later_and_that_costs_her_men():
    s = look(his=30, archers=8, homes={SECOND: home(20)})
    (_, soon), (_, together) = storms(s, have=20)
    assert (soon.every, together.every) == (40, 40) and soon.work < together.work
    assert soon.lost > together.lost + 1, "though his castle grows until all of them are there"


def test_whoever_falls_with_the_last_lord_costs_nothing():
    one = look(his=30, archers=8, homes={SECOND: home(20)})
    two = dict(one, enemies=[HIS, OTHER], keeps={**one["keeps"], OTHER: field.FAR})
    (alone, _), (another, _) = (storms(s, have=20)[0] for s in (one, two))
    assert alone > another


def test_who_waits_in_the_field_walks_and_who_is_raised_runs(monkeypatch):
    """Right after a storm nobody of hers at home has been sent anywhere yet: all of them would run (strike.py, plan)."""
    run, walk = 12.4, aims.assassin.PACE
    at = (KEEP[0] - 60, KEEP[1])
    s = dict(look(homes={}, camps={ME: [home(30, at=at)]}), march=run)
    reckons, asked = aims.Aims(), []
    castle = reckons.castle

    def told(s, enemy, entry, then, more=0, but=(), pace=0):
        asked.append((then - s["tick"], pace))
        return castle(s, enemy, entry, then, more, but, pace)

    monkeypatch.setattr(reckons, "castle", told)
    joint.storms(aims, reckons, s, HIS, 4, 0)
    comes = aims.apart(at, KEEP) * walk * aims.assassin.WINDING
    assert (pytest.approx(comes), walk) in asked, "thirty of 34 come from there"
    assert {pace for _, pace in asked} == {walk}
    # with nearly all of them at home it is the pace of these
    assert joint.together([run, walk], [30, 4]) == run
    assert joint.together([run, walk], [4, 30]) == walk == joint.together([run, walk], [5, 5])


def near_walk():
    """The ticks from her own keep to his lord's castle."""
    s, reckons = look(), aims.Aims()
    return aims.reaches(reckons.way(s, HIS, field.HOME), reckons.pace(s, field.HOME))


def test_who_can_still_be_raised_until_then_goes_with_them():
    rich = MEANS | {"gold": 9000}
    s = look(means=rich, homes={SECOND: home(means=rich)})
    found = storms(s, have=2)
    later = [aim.every for _, aim in found if aim.waits]
    assert len(set(later)) == len(later) > 1, "each number of them once"
    for rate, aim in found:
        # both places get one in 50 ticks: at 2 + 10 men the same number comes to each of them
        assert aim.men == 2 + aim.waits // 50 and aim.every == 12 + 2 * (aim.waits // 50)
        whole = aim.gold * aim.every / aim.men
        assert rate == pytest.approx(whole / (aim.waits + aim.work)), "waiting takes time, too"


def test_his_castle_is_reckoned_as_it_will_be_when_they_get_there():
    rich, asked = MEANS | {"gold": 9000}, []
    s, reckons = look(means=rich, homes={SECOND: home(means=rich)}), aims.Aims()
    castle = reckons.castle

    def told(s, enemy, entry, then, *rest, **more):
        asked.append(then)
        return castle(s, enemy, entry, then, *rest, **more)

    reckons.castle = told
    waits = [aim.waits for _, aim in joint.storms(aims, reckons, s, HIS, 2, 0)]
    # first of all as if they set off at once, to know how many it takes; then when those with the shorter way are there
    assert asked[1] < asked[0] and waits[:2] == [0, 0] and max(waits) > 0
    assert [then - asked[0] for then in asked[2:]] == waits[1:]


def test_men_cost_every_place_what_they_would_bring_otherwise():
    def gold(**means):
        s = look(homes={SECOND: home(0, means=MEANS | {"gold": 600, "fire": 10} | means)})
        now, later = ({aim.every: aim for _, aim in storms(s)}[every] for every in (10, 20))
        assert (now.waits, later.waits) == (0, 1)
        return later.gold

    waits = {"jobs": 0.5}  # ten workplaces, for whom there are peasants or not
    assert gold(idle=-10, **waits) < gold(idle=10, **waits), "ten workplaces wait for these ten"


def test_who_is_on_the_way_to_him_already_counts_but_brings_her_nothing():
    alone, helped = (storms(look(60, 8), helpers=number)[-1][1] for number in (0, 30))
    assert (alone.every, helped.every) == (20, 50) and helped.chance > alone.chance
    # he falls without them, a step later at most
    enough, first = storms(look(his=4), helpers=60), storms(look(his=4))[-1][0]
    assert all(rate < 0.05 * first for rate, _ in enough)


def test_whoever_is_on_the_way_already_need_not_be_raised():
    rich = MEANS | {"gold": 9000}
    s = look(his=60, means=rich, homes={SECOND: home(5, means=rich)})
    alone, helped = (
        {aim.every: aim.waits for _, aim in storms(s, have=5, helpers=number)} for number in (0, 4)
    )
    as_many = alone.keys() & helped.keys()
    assert as_many and {alone[men] - helped[men] for men in as_many} == {100}, "two in 50 ticks"


def test_the_books_of_a_storm_hold_everybody_once(monkeypatch):
    """Who is on the way to him already, who waits at a keep, who is raised until then and who comes after the others. What those on the
    way would lose without the rest is not what this storm costs."""
    rich, helpers, have = MEANS | {"gold": 9000}, 5, 12
    s, reckons = look(60, 8, means=rich, homes={SECOND: home(13, at=WAY_OFF)}), aims.Aims()
    troops, men, takes, raised = [], [], [], []
    needs, expect, castle, missed, over = (
        reckons.needs,
        reckons.expect,
        reckons.castle,
        aims.missed,
        aims.over,
    )

    def from_here(*args, **more):
        found = needs(*args, **more)
        for book in (troops, men, takes, raised):
            book.clear()
        return found

    def expects(there, troop, *rest, **more):
        troops.append((len(troop), *expect(there, troop, *rest, **more)[2:]))
        return expect(there, troop, *rest, **more)

    def castles(s, enemy, entry, then, more=0.0, **rest):
        raised.append(more)
        return castle(s, enemy, entry, then, more, **rest)

    reckons.needs, reckons.expect, reckons.castle = from_here, expects, castles
    monkeypatch.setattr(aims, "missed", lambda *args: men.append(args[2]) or missed(*args))
    monkeypatch.setattr(aims, "over", lambda *args: takes.append(args[1:3]) or over(*args))
    found = [aim for _, aim in joint.storms(aims, reckons, s, HIS, have, helpers)]
    assert len(found) > 3 and any(aim.waits for aim in found)
    for n, aim in enumerate(found):
        (all_, lost, ticks), (few, falls, alone) = troops[2 * n : 2 * n + 2]
        assert (all_, few) == (aim.every, helpers) == tuple(men[2 * n : 2 * n + 2])
        assert takes[2 * n] == (aim.waits, aim.work)
        assert takes[2 * n + 1] == (0, pytest.approx(aim.work - ticks + alone))
        part = aim.men / (aim.every - helpers)
        assert aim.lost == pytest.approx(max(0.0, lost - falls) * part)
        # F14 observation-only contract (8fc542e+): joint.storms NEVER passes future own
        # recruits (`more`) into enemy hidden-assassin estimation.
        assert raised[n] == 0.0


def test_with_so_many_as_it_takes_and_a_few_more_whoever_of_them_is_on_the_way():
    rich = MEANS | {"gold": 9000}
    s, reckons = look(his=60, means=rich, homes={SECOND: home(5, means=rich)}), aims.Aims()
    needs, asked = reckons.needs, []
    reckons.needs = lambda *args: asked.append(needs(*args)) or asked[-1]
    alone, helped = (
        {aim.every for _, aim in joint.storms(aims, reckons, s, HIS, 5, number)}
        for number in (0, 4)
    )
    for number in asked[0]:
        for those, there in ((alone, 10), (helped, 14)):  # two in 50 ticks: it may be one more
            assert number <= there or {number, number + 1} & those, number
    assert max(alone) > asked[0][-1] and max(helped) == max(alone)
    # nobody knows how many it takes: then there is none
    reckons.needs = lambda *args: ()
    assert joint.storms(aims, reckons, s, HIS, 5, 0) == []


def test_who_is_there_already_holds_up_no_work():
    def gold(**means):
        poor = MEANS | {"gold": 0, "income": 0.0, "jobs": 0.5} | means
        found = storms(look(homes={SECOND: home(10, means=poor)}))
        return next(aim.gold for _, aim in found if not aim.waits)

    assert gold(idle=-10) == gold(idle=10)


def test_what_her_places_earn_says_how_soon_the_fallen_are_replaced():
    """There is another lord to go at after this one."""

    def rate(income):
        means = NOBODY_COMES | {"income": income, "arrivals": 50.0}
        s = field.both(foes=field.guard(12), stake=2000, means=means, homes={SECOND: home()})
        return storms(s)[0][0]

    assert rate(0.05) < rate(0.5)


@pytest.mark.parametrize(
    "more",
    [
        {"homes": {}},
        {"homes": {SECOND: home(reaches=(OTHER,))}},  # her men there do not get at him
        {"means": None},
        {"unreachable": {900: field.LORD_AT}},  # nor do her own
    ],
)
def test_without_anybody_to_go_with_or_a_way_in_there_is_none(more):
    assert storms(look()) and storms(look(**more)) == []


def test_a_castle_that_slaves_have_to_open_is_left_to_one_place():
    reckons = aims.Aims()
    way = reckons.way(look(), HIS, field.HOME)
    reckons.way = lambda *_: way._replace(opening=object())
    assert joint.storms(aims, reckons, look(), HIS, 10, 0) == []


def test_who_waits_where_a_lord_has_fallen_goes_along_and_counts_for_his_own_place():
    def of_them(place, have):
        """(What the storm brings, the Aim of her own place) with ten men of this one in the field and nobody else."""
        return storms(look(homes={}, camps={place: [home(10)]}), have)[-1]

    rate, hers = of_them(ME, 4)
    assert (hers.men, hers.every) == (4, 14) and hers.rate == pytest.approx(rate)
    as_much, part = of_them(SECOND, 4)
    assert (as_much, part.every) == (rate, 14) and part.rate == pytest.approx(rate * 4 / 14)
    assert part.lost == pytest.approx(hers.lost * 4 / 14)
    rate, hers = of_them(ME, 0)
    assert (hers.men, hers.every) == (0, 10) and hers.rate == pytest.approx(rate), "nobody at home"
    assert storms(look(homes={}, camps={SECOND: [home(10)]}), have=0) == [], "nobody of hers"
    # who cannot get at him does not go along, and is no part of it
    rate, aim = storms(look(camps={ME: [home(10, reaches=(OTHER,))]}), have=6)[-1]
    assert aim.every == 16 and aim.rate == pytest.approx(rate * 6 / 16)


def test_whom_she_raises_now_is_there_at_her_next_look_at_the_earliest():
    s = look(homes={SECOND: home(5, means=NOBODY_COMES | {"gold": 600, "fire": 10})})

    def waits(**more):
        return {aim.every: aim.waits for _, aim in storms(dict(s, **more))}

    assert waits() == {15: 0, 25: 1} and waits(soon=300) == {15: 0, 25: 300}


def test_a_place_without_anybody_does_not_ask_the_others_to_go():
    assert storms(look(), have=0) == [] and storms(look(), have=1)


# --- whether they do it ---


def test_they_go_together_when_that_brings_more_than_each_of_them_does():
    s = look()
    rate, aim = max(storms(s), key=lambda one: one[0])
    less, more = (dict(s, homes={SECOND: home(rate=rate * part)}) for part in (0.5, 0.7))
    alone = aims.Plan(rate=rate * 0.4)
    together = plan(less, alone=alone)
    assert (together.now, together.more, together.men) == (None, aim, 10)
    assert together.gain == pytest.approx(rate * 0.1) and together.rate == aim.rate
    assert plan(more, alone=alone) is alone


def test_which_lords_a_place_would_bring_down_by_itself():
    lord, other = aims.Aim(HIS, "lord", 10, 100.0, 1000.0), aims.Aim(OTHER, "lord", 9, 50.0, 1000.0)
    houses = aims.Aim(OTHER, "houses", 4, 30.0, 1000.0)
    assert joint.lords(aims.Plan(lord, other)) == {HIS: 0.1, OTHER: 0.05}
    for plan_ in (aims.Plan(lord), aims.Plan(lord, houses), aims.Plan(houses, lord)):
        assert joint.lords(plan_) == {HIS: 0.1}
    assert joint.lords(aims.Plan(houses)) == joint.lords(aims.Plan()) == {}


def test_a_lord_at_whom_two_places_would_go_by_themselves_is_paid_for_only_once():
    s = look()
    rate, aim = max(storms(s), key=lambda one: one[0])

    def alone(part, enemy=HIS, houses=0.0):
        """A place that would go at a lord by itself, and at houses besides: parts of what the storm of both brings."""
        lord = aims.Aim(enemy, "lord", 10, 1000 * rate * part, 1000)
        there = aims.Aim(enemy, "houses", 4, 1000 * rate * houses, 1000)
        return aims.Plan(there, lord, rate=lord.rate + there.rate)

    def together(mine, second):
        homes = {SECOND: home(rate=second.rate, lords=joint.lords(second))}
        return plan(dict(s, homes=homes), alone=mine)

    assert together(alone(0.9), alone(0.8)).more == aim
    assert together(alone(0.9), alone(0.8)).gain == pytest.approx(rate * 0.1), "the better of them"
    assert together(alone(0.8), alone(0.9)).gain == pytest.approx(rate * 0.1)
    for mine, second in (
        (alone(0.9), alone(1.1)),
        (alone(0.9), alone(0.8, enemy=OTHER)),  # two lords fall
        (alone(0.9, houses=0.2), alone(0.8)),  # and houses are houses
        (alone(0.9), alone(0.8, houses=0.2)),
    ):
        assert together(mine, second) is mine


def test_what_those_in_the_field_would_do_by_themselves_counts_too():
    s = look()
    rate, aim = max(storms(s), key=lambda one: one[0])
    alone = aims.Plan(rate=rate * 0.4)
    for place in (ME, SECOND):
        less, more = (dict(s, camps={place: [home(0, rate=rate * part)]}) for part in (0.5, 0.7))
        assert plan(less, alone=alone).gain == pytest.approx(rate * 0.1)
        assert plan(more, alone=alone) is alone


def test_the_place_with_the_lowest_number_says_at_which_lord():
    both = field.both(foes=field.guard(4), stake=2000)
    mine = {place: home(rate=9.0) for place in (SECOND, THIRD)}
    alone = aims.Plan(rate=9.0)
    assert plan(dict(both, homes=mine), alone=alone) is alone, "she leads, and it does not pay"
    follows = dict(both, me=SECOND, homes={ME: home(says=OTHER), THIRD: home()})
    assert plan(follows, alone=alone).more.enemy == OTHER, "whatever it would do by itself"
    # what the others would like does not count, nor a lord who has fallen, and without a word from her each goes by itself
    others = {ME: home(), THIRD: home(says=OTHER)}
    assert plan(dict(follows, homes=others), alone=alone) is alone
    assert plan(dict(follows, enemies=[HIS]), alone=alone) is alone


def test_a_lord_whose_keep_nobody_has_seen_is_no_goal():
    alone = aims.Plan()
    assert plan(look(keeps={ME: field.HOME}), alone=alone) is alone


def test_what_a_place_does_by_itself_says_what_it_brings():
    alone = aims.Aims().choose(look(), 10)
    assert alone.rate == pytest.approx(alone.now.rate + alone.gain) and alone.now.rate > 0


def test_a_lord_who_falls_to_others_anyway_is_worth_less():
    s = look()
    rate = plan(s).gain
    half = plan(s, out={HIS: aims.Others(0, 0.5)}).gain
    assert half == pytest.approx(rate / 2) and rate > 0


def test_they_set_off_when_as_many_as_it_takes_are_there():
    aim = aims.Aim(HIS, "lord", 10, 100.0, 1000.0, every=30)
    s = look(homes={SECOND: home(12), THIRD: home(9, reaches=(OTHER,))})
    assert not joint.all_there(s, aim, 10, 7) and joint.all_there(s, aim, 10, 8)
    field_ = {ME: [home(5)], SECOND: [home(7), home(9, reaches=(OTHER,))]}
    s = look(homes={}, camps=field_)
    assert not joint.all_there(s, aim, 10, 7) and joint.all_there(s, aim, 10, 8)
