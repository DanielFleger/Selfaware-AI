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


def look(his=12, **more):
    """A lord with so many spearmen beside him, whose fall is worth more to her than all of his houses."""
    more = {"stake": 2000, "means": NOBODY_COMES, "homes": {SECOND: home()}} | more
    return field.picture(foes=field.guard(his), **more)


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


# --- what it brings ---


def test_a_lord_whom_neither_of_them_brings_down_falls_to_both():
    s = look(his=60, homes={SECOND: home(13)})
    for have in (12, 13):
        alone = aims.Aims().choose(s, have)
        assert not [aim for aim in (alone.now, alone.more) if aim and aim.what == "lord"]
    ((rate, aim),) = storms(s, have=12)
    assert (aim.enemy, aim.what, aim.men, aim.every) == (HIS, "lord", 12, 25)
    assert aim.chance > 0.5 and rate > 0
    # twelve of them are hers: so much of what it brings, and of those who fall
    assert aim.rate == pytest.approx(rate * 12 / 25) and 0 < aim.lost < 12


def test_it_takes_as_long_as_the_one_who_comes_from_farthest():
    near, far = (storms(look(homes={SECOND: home(at=at)}))[0][1].work for at in (THERE, WAY_OFF))
    pace = aims.Aims().pace(look(), field.HOME) * aims.assassin.WINDING
    assert far - near == pytest.approx(
        aims.apart(WAY_OFF, KEEP) * pace - max(aims.apart(THERE, KEEP) * pace, near_walk())
    )


def near_walk():
    """The ticks from her own keep to his lord's castle."""
    s, reckons = look(), aims.Aims()
    return aims.reaches(reckons.way(s, HIS, field.HOME), reckons.pace(s, field.HOME))


def test_who_can_still_be_raised_until_then_goes_with_them():
    rich = MEANS | {"gold": 9000}
    s = look(means=rich, homes={SECOND: home(means=rich)})
    found = storms(s, have=2)
    assert len({aim.every for _, aim in found}) == len(found) > 1, "each number of them once"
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
    # first of all as if they set off at once, to know how many it takes
    assert [then - asked[0] for then in asked[1:]] == waits and max(waits) > 0


def test_men_cost_every_place_what_they_would_bring_otherwise():
    def gold(**means):
        s = look(homes={SECOND: home(0, means=MEANS | {"gold": 600, "fire": 10} | means)})
        return storms(s)[0][1].gold

    free = gold()
    assert gold(back=1000) < free, "her second place has a better use for that gold"
    assert gold(idle=-10, jobs=0.5) < free, "ten workplaces wait there for these ten"


def test_who_is_on_the_way_to_him_already_counts_but_brings_her_nothing():
    alone, helped = storms(look(his=60))[-1][1], storms(look(his=60), helpers=30)[-1][1]
    assert (alone.every, helped.every) == (20, 50) and helped.chance > alone.chance
    enough = storms(look(his=4), helpers=60)
    assert all(rate < 0 for rate, _ in enough), "he falls without them"


def test_whoever_is_on_the_way_already_need_not_be_raised():
    rich = MEANS | {"gold": 9000}
    s = look(his=60, means=rich, homes={SECOND: home(5, means=rich)})
    alone, helped = (storms(s, have=5, helpers=number)[0][1].waits for number in (0, 4))
    assert alone - helped == 100, "two in 50 ticks"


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


def test_a_place_without_anybody_does_not_ask_the_others_to_go():
    assert storms(look(), have=0) == [] and storms(look(), have=1)


# --- whether they do it ---


def test_they_go_together_when_that_brings_more_than_each_of_them_does():
    s = look()
    ((rate, aim),) = storms(s)
    less, more = (dict(s, homes={SECOND: home(rate=rate * part)}) for part in (0.5, 0.7))
    alone = aims.Plan(rate=rate * 0.4)
    together = plan(less, alone=alone)
    assert (together.now, together.more, together.men) == (None, aim, 10)
    assert together.gain == pytest.approx(rate * 0.1) and together.rate == aim.rate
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
