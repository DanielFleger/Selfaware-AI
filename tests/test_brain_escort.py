"""Her shooters who go along with a strike at houses (ai/brain/escort.py): at whom they go, from where, how many of them, and when they
leave it - on the meadow of the strike tests, without the game."""

import math
import types

import pytest
from open_ground import load
from test_brain_strike import ARCHER, HIS, KEEP, LATE, LORD, picture

escort = load("escort")
OWN_ARCHER = 70  # source: ai/brain/army.py ARAB_ARCHER, the game's unit table
MINE = list(range(201, 209))
# source: own choice, a tile of the made-up castle of test_brain_strike.py: beside its post at (262, 212), away from its keep
FARM_SIDE = (262, 224)  # source: see the line above
FOE = {500: (ARCHER, FARM_SIDE)}


def seen(foes=FOE, men=MINE, at=(200, 250), tick=LATE, **more):
    s = picture(dict.fromkeys(men, at), foes, tick=tick, **more)
    s["kinds"] = dict.fromkeys(men, OWN_ARCHER)
    s["army"] = {"melee": [], "ranged": list(men), "raiders": []}
    s.setdefault("ground", lambda tiles: list(tiles))
    return s


def squad(storm=None, what="houses", inside=False, men=4):
    aim = types.SimpleNamespace(what=what)
    units = list(range(101, 101 + men))
    return types.SimpleNamespace(enemy=HIS, storm=storm, inside=inside, aim=aim, units=units)


def decide(one, s, squads=None, holds=lambda units: True):
    prey = {nr: tile for nr, tile in s["hostile"].items() if s["hostile_kinds"][nr] != LORD}
    squads = [squad()] if squads is None else squads
    return one.decide(s, squads, lambda _enemy: prey, s["army"]["ranged"], holds)


def test_they_go_to_a_tile_from_which_they_reach_the_archer_beside_the_house():
    one = escort.Escort()
    ((units, verb, tile, reason, enemy),) = decide(one, seen())
    assert (verb, reason, enemy) == ("move", "covers_strike", HIS)
    assert set(units) <= set(MINE) and one.plan.foe == 500 and one.out == set(units)
    far = math.dist(tile, FARM_SIDE)
    assert far <= escort.FIGHT["reach"][OWN_ARCHER]
    assert escort.battle.wins({OWN_ARCHER: len(units)}, {ARCHER: 1}, escort.FIGHT, far)


def test_the_more_assassins_wait_for_them_the_more_of_them_go():
    three = {500 + n: (ARCHER, (262 + n, 224)) for n in range(3)}

    def go(waiting):
        one = escort.Escort()
        decide(one, seen(three, men=range(201, 217)), [squad(men=waiting)])
        return len(one.out)

    assert 0 < go(1) < go(4) <= 16


def test_they_wait_for_each_other_there_and_shoot_together():
    one = escort.Escort()
    ((units, _, tile, *_),) = decide(one, seen())
    assert len(units) > 1
    s = seen(men=units, at=tile, tick=LATE + 30)
    s["positions"].update(dict.fromkeys(units[1:], (200, 250)))
    assert [told[1] for told in decide(one, s)] == ["move"]
    ((_, verb, foe, *_),) = decide(one, seen(men=units, at=tile, tick=LATE + 60))
    assert (verb, foe) == ("attack", 500)


def test_nobody_goes_without_a_strike_or_when_it_is_his_lord_they_storm():
    for squads in ([], [squad(storm=object())], [squad(what="lord")]):
        assert decide(escort.Escort(), seen(), squads) == []
    # at his castle they may go at his houses as well, whatever they came for
    assert decide(escort.Escort(), seen(), [squad(what="lord", inside=True)])


def test_nobody_goes_at_an_archer_who_hits_nobody_at_a_house():
    assert decide(escort.Escort(), seen({500: (ARCHER, (250, 262))})) == []


def test_nobody_goes_where_a_shooter_reaches_them_whom_they_cannot_get_at():
    prey = {500: FARM_SIDE}

    def told(others):
        s = seen({**FOE, **others})
        return escort.Escort().decide(s, [squad()], lambda _enemy: prey, MINE, lambda units: True)

    # who stands on his keep reaches only a part of the ground around the archer: they take a tile he does not reach
    ((_, _, tile, *_),) = told({600: (ARCHER, KEEP)})
    assert not escort.watch.exposed(tile, tile, [(KEEP, escort.FIGHT["reach"][ARCHER])])[0]
    # and nobody goes when there is none
    row = {600 + i: (ARCHER, (200 + 12 * i, 230)) for i in range(12)}
    assert told(row) == []


def test_fire_on_their_way_is_a_price_and_no_ban():
    # the same archer, and more and more of his on a height who reach the ground around him: at some number it does not pay any more
    prey = {500: FARM_SIDE}
    went = []
    for number in range(0, 25, 4):
        high = {600 + i: (ARCHER, (262, 214)) for i in range(number)}
        one, s = escort.Escort(), seen({**FOE, **high})
        went.append(bool(one.decide(s, [squad()], lambda _: prey, MINE, lambda units: True)))
    assert went[0] and not went[-1] and went == sorted(went, reverse=True)
    one = escort.Escort()
    assert one._under_fire({OWN_ARCHER: 1}, {ARCHER}) > 0 == one._under_fire({OWN_ARCHER: 1}, ())


def test_nobody_goes_when_they_would_lose_or_her_keep_would_not_hold():
    many = {500 + i: (ARCHER, (262 + i % 5, 224 + i // 5)) for i in range(30)}
    assert decide(escort.Escort(), seen(many)) == []
    assert decide(escort.Escort(), seen(), holds=lambda units: False) == []
    one = escort.Escort()
    decide(one, seen(), holds=lambda units: len(units) <= 3)
    assert len(one.out) <= 3


@pytest.mark.parametrize("why", ["fallen", "storm", "keep", "late"])
def test_they_leave_it(why):
    one = escort.Escort()
    decide(one, seen())
    later = LATE + 30 if why != "late" else one.plan.until
    s = seen({} if why == "fallen" else FOE, tick=later)
    squads = [squad(storm=object())] if why == "storm" else [squad()]
    assert decide(one, s, squads, lambda units: why != "keep") == [] and one.out == set()
    assert one.covers == {}


def test_her_assassins_wait_for_them_only_while_that_brings_more():
    one = escort.Escort()
    decide(one, seen())
    ticks, saves = one.covers[HIS]
    assert ticks > 0 and saves > 0
    strikes = escort.strike.Strikes()
    wave = escort.strike.Wave({1: 4}, 300.0, 20 * escort.assassin.FULL, 3000.0, {})
    strikes.covered = {HIS: (200.0, 200.0)}
    assert strikes._covered(HIS, wave)
    strikes.covered = {HIS: (9000.0, 200.0)}
    assert not strikes._covered(HIS, wave)  # that takes too long
    strikes.covered = {HIS: (200.0, 200.0)}
    assert not strikes._covered(HIS, wave._replace(lost=0.0))  # nothing to save
    assert not strikes._covered(5, wave)  # nobody of hers is there


def test_she_raises_more_when_what_she_missed_has_come_to_their_price():
    price = escort.aims.SOLDIER[OWN_ARCHER]
    missed = escort.Missed()
    missed.note(100, {500}, {4: 3 * price})
    assert missed.worth() is None  # four of them cost more than that
    missed.note(500, {500}, {4: 3 * price})
    assert missed.worth() is None  # the same soldier of his, seen again, is the same time
    missed.note(900, {501}, {4: 2 * price})
    assert missed.worth() == (4, 5 * price) and missed.since == 100
    # who has five has missed what four would have brought, too: but one more costs more than it brings
    missed.note(1300, {502}, {5: 1.5 * price})
    assert missed.worth() == (5, 6.5 * price)


def test_two_looks_at_soldiers_who_stand_together_are_one_time():
    missed = escort.Missed()
    missed.note(1, {500}, {1: 10.0})
    missed.note(2, {501}, {1: 20.0})
    missed.note(3, {500, 501}, {1: 5.0, 2: 30.0})
    assert missed.times == [({500, 501}, {1: 20.0, 2: 30.0})]


MANY = {500 + n: (ARCHER, (262 + n % 4, 224 + n // 4)) for n in range(8)}


def test_whoever_is_missing_is_counted_and_nobody_is_sent_who_is_not_there():
    one, few = escort.Escort(), range(201, 205)
    assert decide(one, seen(MANY, men=few)) == [] and one.plan is None
    ((his, brings),) = one.missed.times
    assert his <= set(MANY) and brings and min(brings.values()) > 0
    assert one.size is None  # that is not yet what they cost
    # as many as she would have needed go when they are there
    enough = max(brings, key=brings.get) + len(few)
    ((units, *_),) = decide(escort.Escort(), seen(MANY, men=range(201, 201 + enough)))
    assert len(units) > len(few)


def test_she_wants_them_until_they_are_there():
    one, few = escort.Escort(), list(range(201, 205))
    price = escort.aims.SOLDIER[OWN_ARCHER]
    one.missed.note(LATE - 1000, {900}, {n: 2 * n * price for n in range(1, 13)})
    decide(one, seen(MANY, men=few))
    enemy, size, rate = one.size
    assert enemy == HIS and size > len(few) and rate > 0
    # some of them have come: she does not want still more because of that
    some = few + list(range(301, 303))
    decide(one, seen(MANY, men=some, tick=LATE + escort.strike.WAVES))
    assert one.size == (enemy, size, rate)
    everybody = list(range(201, 201 + size))
    decide(one, seen(FOE, men=everybody, tick=LATE + 2 * escort.strike.WAVES))
    assert one.size is None and not one.missed.times


def test_without_a_shooter_of_her_own_she_counts_too():
    one = escort.Escort()
    assert decide(one, seen(MANY, men=())) == [] and one.missed.times
