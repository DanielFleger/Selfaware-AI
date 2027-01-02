"""Her mounted archers at an enemy's workers (ai/brain/riders.py): where they go, at whom they shoot, when they ride off, and how many of
them she wants - on the meadow of the strike tests, without the game."""

import math

import pytest
from open_ground import load
from test_brain_strike import ARCHER, HIS, HOME, KEEP, LATE, LORD, OTHER, picture

riders, army = load("riders"), load("army")
FARMER = 13  # source: shc-lexicon units.json, UT_FARMER
SWORDSMAN = 27  # source: shc-lexicon units.json, UT_E_SWORD
KNIGHT = 28  # source: shc-lexicon units.json, UT_E_KNIGHT
MINE = list(range(201, 205))
FIELD = (KEEP[0] + 70, KEEP[1])  # out of reach of whoever stands on his keep
FARMERS = {600 + n: (HIS, FARMER, (FIELD[0] + n, FIELD[1])) for n in range(6)}


def seen(people=FARMERS, foes=(), at=HOME, tick=LATE, men=MINE, **more):
    s = picture(dict.fromkeys(men, at), dict(foes), tick=tick, lord=None, **more)
    s["kinds"] = dict.fromkeys(men, riders.RIDER)
    s["army"] = {"melee": [], "ranged": list(men), "raiders": []}
    s["people"] = {**people, **{nr: (HIS, *foe) for nr, foe in dict(foes).items()}}
    s.setdefault("ground", lambda tiles: list(tiles))
    return s


def decide(one, s, holds=True, busy=False):
    return one.decide(s, s["army"]["ranged"], lambda _units: holds, busy)


def out_there(**more):
    """Four of them have ridden to the farmers and shoot."""
    one = riders.Riders()
    ((_, _, tile, *_),) = decide(one, seen(**more))
    return one, tile, decide(one, seen(at=tile, tick=LATE + 30, **more))


def test_they_ride_to_where_all_the_farmers_are_in_reach_and_each_shoots_at_one_of_his_own():
    one = riders.Riders()
    ((units, verb, tile, reason, enemy),) = decide(one, seen())
    assert (units, verb, reason, enemy) == (MINE, "move", "harries", HIS) and one.out == set(MINE)
    assert all(math.dist(tile, at) <= riders.REACH for _, _, at in FARMERS.values())
    told = decide(one, seen(at=tile, tick=LATE + 30))
    assert {verb for _, verb, *_ in told} == {"attack"} and len(told) == 4
    assert {foe for _, _, foe, *_ in told} <= set(FARMERS)
    # whom somebody shoots at he goes on shooting at
    assert decide(one, seen(at=tile, tick=LATE + 60)) == told


def test_who_shoots_at_somebody_goes_on_when_another_one_comes_nearer():
    one, tile, told = out_there()
    nearer = {**FARMERS, **{640 + n: (HIS, FARMER, (tile[0], tile[1] + 1)) for n in range(4)}}
    assert decide(one, seen(nearer, at=tile, tick=LATE + 60)) == told


def test_she_looks_over_the_map_once_a_wave_and_not_at_every_look():
    asked = []

    def ground(tiles):
        asked.append(len(tiles))
        return list(tiles)

    one = riders.Riders()
    for tick in (LATE, LATE + 30, LATE + riders.LOOKS - 1):
        decide(one, seen(men=(), tick=tick, ground=ground))
    assert len(asked) == 1 and asked[0] <= riders.PLACES * riders.SIDES
    decide(one, seen(men=(), tick=LATE + riders.LOOKS, ground=ground))
    assert len(asked) == 2


def test_whose_farmer_has_fallen_gets_another_one_and_it_is_in_the_book():
    one, tile, told = out_there()
    gone = told[0][2]
    left = {nr: man for nr, man in FARMERS.items() if nr != gone}
    after = decide(one, seen(left, at=tile, tick=LATE + 60))
    assert gone not in {foe for _, _, foe, *_ in after} and sum(len(who) for who, *_ in after) == 4
    assert one.takings.killed == {"workers": 1, "soldiers": 0}
    # one at whom nobody of hers shot went by himself
    free = next(nr for nr in left if nr not in {foe for _, _, foe, *_ in after})
    fewer = {nr: man for nr, man in left.items() if nr != free}
    decide(one, seen(fewer, at=tile, tick=LATE + 90))
    assert one.takings.killed["workers"] == 1


def test_a_fighter_who_comes_near_makes_them_ride_to_another_tile():
    _one, tile, _ = out_there()
    one, tile, _ = out_there()
    near = {500: (SWORDSMAN, (tile[0] + riders.escort.CLASH - 1, tile[1]))}

    def ground(_tiles):
        raise AssertionError("the tiles she knows are enough")

    s = seen(foes=near, at=tile, tick=LATE + 60, ground=ground)
    ((units, verb, other, *_),) = decide(one, s)
    assert (units, verb) == (MINE, "move")
    assert max(abs(a - b) for a, b in zip(other, near[500][1], strict=True)) > riders.escort.CLASH


def test_more_shooters_than_reckoned_make_them_ride_off():
    one, tile, _ = out_there()
    archers = {500 + n: (ARCHER, tile) for n in range(30)}
    told = decide(one, seen(foes=archers, at=tile, tick=LATE + 60))
    assert not told or told[0][1:3] != ("move", tile) and told[0][1] == "move"


def test_nobody_goes_where_his_shooters_take_more_than_there_is_to_win():
    guard = {500 + n: (ARCHER, (FIELD[0] + n, FIELD[1] + 1)) for n in range(40)}
    assert decide(riders.Riders(), seen(foes=guard)) == []


@pytest.mark.parametrize("why", ["busy", "keep", "no map", "nobody left", "his lord fell"])
def test_they_come_home(why):
    one, tile, _ = out_there()
    more = {"people": {}} if why == "nobody left" else {}
    if why == "his lord fell":
        more = {"keeps": {1: HOME}, "enemies": []}
    s = seen(at=tile, tick=LATE + 60, **more)
    if why == "no map":
        s["ground"] = None
    assert decide(one, s, holds=why != "keep", busy=why == "busy") == [] and one.out == set()


def test_who_fell_out_there_is_in_the_book():
    one, tile, _ = out_there()
    decide(one, seen(at=tile, tick=LATE + 60, men=MINE[:3]))
    assert one.fallen == 1 and one.takings.books[HIS].lost == riders.PRICE
    assert one.out == set(MINE[:3])


def test_an_assassin_whom_nobody_sees_is_no_prey_and_no_warning():
    hidden = {700: (HIS, riders.escort.ASSASSIN, (FIELD[0], FIELD[1] + 2))}
    one = looked({**FARMERS, **hidden})
    assert one.spots and all(700 not in spot.prey for spot in one.spots)


def test_a_new_crowd_is_seen_while_they_are_out():
    one, tile, _ = out_there()
    many = {**FARMERS, **{650 + n: (HIS, FARMER, (FIELD[0], FIELD[1] - n)) for n in range(9)}}
    decide(one, seen(many, at=tile, tick=LATE + riders.LOOKS))
    assert max(len(spot.prey) for spot in one.spots) == len(many) and one.plan.spot.tile == tile


def test_a_lord_is_no_prey():
    one = riders.Riders()
    assert decide(one, seen({600: (HIS, LORD, FIELD)})) == [] and one.spots == []


def looked(people=FARMERS, **more):
    one = riders.Riders()
    decide(one, seen(people, men=(), **more))
    return one


def test_she_wants_riders_when_they_bring_more_than_a_peasant_at_work_and_not_beyond_the_prey():
    one = looked()
    enemy, number, each = one.wants(0, 0.0)
    assert enemy == HIS and 1 <= number <= len(FARMERS) and each > 0
    assert one.wants(0, riders.TAKES) is None  # at work he brings more
    assert one.wants(number, 0.0) is None  # those she has are enough
    many = {600 + n: (HIS, FARMER, (FIELD[0] + n % 10, FIELD[1] + n // 10)) for n in range(40)}
    assert looked(many).wants(0, 0.0)[1] > number
    assert looked({}).wants(0, 0.0) is None


def test_what_they_really_brought_decides_about_the_next_one():
    one = looked()
    book = one.takings.book(HIS)
    book.ticks, book.lost = 4 * riders.takings.PAYS_BACK, 10 * riders.PRICE
    book.hoped = (riders.TAKES - riders.FALL) * book.ticks
    assert one.wants(0, 0.0) is None


def test_however_long_they_do_well_she_wants_no_more_than_there_is_to_shoot_at():
    one = looked()
    _, number, each = one.wants(0, 0.0)
    book = one.takings.book(HIS)
    book.ticks = 10 * riders.takings.PAYS_BACK
    book.hoped = (riders.TAKES - riders.FALL) * book.ticks
    for took in (book.hoped, 5 * book.hoped):  # as reckoned, and far better
        book.took = took
        assert one.wants(0, 0.0)[1] == number and one.wants(0, 0.0)[2] >= each
        assert one.wants(number, 0.0) is None


def test_whom_they_shoot_on_their_way_is_in_the_book_and_what_was_reckoned_for_them():
    one = riders.Riders()
    ((_, _, tile, *_),) = decide(one, seen())
    half = ((HOME[0] + tile[0]) // 2, (HOME[1] + tile[1]) // 2)
    beside = {
        700: (HIS, FARMER, (half[0] + 5, half[1])),
        701: (HIS, FARMER, (half[0], half[1] + 90)),
    }
    decide(one, seen({**FARMERS, **beside}, at=half, tick=LATE + 30))
    decide(one, seen(at=half, tick=LATE + 60))  # both have gone, only one of them stood in reach
    assert one.takings.killed["workers"] == 1
    assert one.takings.books[HIS].hoped > 0 and one.plan.spot.tile == tile


def test_nobody_rides_where_a_fighter_stands_or_where_who_is_after_them_is_first():
    one, tile, _ = out_there()
    s = seen(at=tile, tick=LATE + 60)
    assert one._best(s, MINE).spot.enemy == HIS
    at = {510 + n: (SWORDSMAN, spot.tile) for n, spot in enumerate(one.spots)}
    assert one._best(seen(foes=at, at=tile, tick=LATE + 60), MINE) is None
    # he stands a step further away than those who are there would mind, and comes after them
    far = {500: (KNIGHT, (FIELD[0], FIELD[1] - riders.escort.CLASH - 30))}
    s, one.after = seen(foes=far, at=HOME, tick=LATE + 60), {500: KNIGHT}
    assert one._best(s, MINE) is None
    one.after = {}
    assert one._best(s, MINE)


def followed(number, looks=60):
    """Their orders while so many swordsmen walk after them wherever they are, and how often she asked for the ground."""
    one, tile, _ = out_there()
    asked, verbs, at, foe = [], [], tile, (tile[0] + 60, tile[1])
    pace = riders.FIGHT["pace"]

    def ground(tiles):
        asked.append(1)
        return list(tiles)

    def toward(here, there, far):
        whole = max(math.dist(here, there), 1)
        return tuple(
            round(a + (b - a) * min(1, far / whole)) for a, b in zip(here, there, strict=True)
        )

    for look in range(1, looks + 1):
        foe = toward(foe, at, 30 / pace[SWORDSMAN])
        foes = {500 + n: (SWORDSMAN, foe) for n in range(number)}
        told = decide(one, seen(foes=foes, at=at, tick=LATE + 30 * (look + 1), ground=ground))
        verbs += [verb for _, verb, *_ in told[:1]] or ["home"]
        goal = next((aim for _, verb, aim, *_ in told if verb == "move"), at if told else HOME)
        at = toward(at, goal, 30 / pace[riders.RIDER])
    return verbs, len(asked), looks * 30 / riders.LOOKS + 1


def test_who_is_followed_by_more_than_they_can_take_rides_on_and_still_shoots():
    verbs, asked, waves = followed(20)
    assert "move" in verbs and verbs.count("attack") > verbs.count("move") / 4
    assert asked <= waves


def test_a_fighter_who_falls_before_he_is_at_them_is_shot_first_and_nobody_rides_off():
    one, tile, _ = out_there()
    spearman = {500: (24, (tile[0] + riders.escort.CLASH - 1, tile[1]))}
    ((units, verb, foe, *_),) = decide(one, seen(foes=spearman, at=tile, tick=LATE + 60))
    assert (units, verb, foe) == (MINE, "attack", 500)


def test_her_council_says_for_whom_a_rider_comes_first(monkeypatch):
    council = army.Council()
    s = seen(means={"wants": 0}, enemies=[HIS])
    monkeypatch.setattr(council.riders, "wants", lambda _have, _works: (HIS, 3, 0.02))
    monkeypatch.setattr(council.strikes, "plan", lambda _s: None)
    assert council.wants_riders(s, 1) == (HIS, 3, True)
    more = army.strike.aims.Aim(HIS, "houses", 4, 400.0, 1000.0)
    monkeypatch.setattr(
        council.strikes, "plan", lambda _s: army.strike.aims.Plan(None, more, 4, 0.4, 0, 0.4)
    )
    monkeypatch.setattr(council.strikes, "_fights", lambda _s, _plan: 0.1)
    assert council.wants_riders(s, 1) == (HIS, 3, False)
    monkeypatch.setattr(council.riders, "wants", lambda _have, _works: (OTHER, 3, 0.02))
    assert council.wants_riders(s, 1) is None


@pytest.mark.parametrize("first", [True, False])
def test_the_need_for_riders_stands_before_or_after_the_assassins(first):
    s = seen(units={riders.RIDER: 1}, harry=(HIS, 3, first), strike=(HIS, 5, "houses"))
    s.update(coming={}, idle_peasants=0, gold=0, approaching={}, home_kinds={}, defence_kinds={})
    found = [(need["purpose"], need["missing"]) for need in army.needs(s)]
    assert found == ([("harry", 2), ("strike", 5)] if first else [("strike", 5), ("harry", 2)])
