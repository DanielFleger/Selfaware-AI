"""Her own lord (ai/brain/guard.py): how many assassins bring him down, how many can come, and how many swordsmen it takes then."""

import pytest
from open_ground import load

guard = load("guard")
KEEPS = {2: (100, 100), 3: (300, 100), 4: (300, 300), 5: (100, 300)}
HERS, ARCHER, FULL = 2, 70, 150000


def picture(his, archers=8, health=FULL, teams=None, **more):
    teams = teams or {3: 2, 4: 2, 5: 3}
    his = {enemy: guard.aims.Unseen(men, 0, 200) for enemy, men in his.items()}
    s = {"keeps": KEEPS, "teams": teams, "his_assassins": his, "own_lord": ((104, 103), health)}
    return dict(s, home_kinds={ARCHER: archers} if archers else {}, **more)


def test_her_lord_falls_to_seven_and_every_swordsman_beside_him_takes_more_than_one_more():
    archers = (ARCHER,) * 8
    assert [guard.takes(men, archers, FULL) for men in (0, 1, 4, 8)] == [7, 9, 12, 16]
    assert guard.takes(0, 2 * archers, FULL) == 8, "eight archers more take one more"
    assert guard.takes(0, archers, FULL // 4) < 7, "a lord who has been struck falls to fewer"
    assert guard.takes(0, (), FULL) < 7, "her archers do something, too"


@pytest.mark.parametrize(
    ("his", "teams", "comes"),
    [
        ({}, None, (None, 0)),
        ({3: 0, 4: 0}, None, (None, 0)),
        ({3: 5, 4: 9}, {3: 2, 4: 3}, (4, 9)),
        ({3: 5, 4: 9}, {3: 2, 4: 2}, (4, 14)),  # one team: they can come together
        ({3: 5, 4: 9, 5: 13}, {3: 2, 4: 2, 5: 3}, (4, 14)),
        ({3: 5, 7: 90}, None, (3, 5)),  # who has no keep any more sends nobody
    ],
)
def test_how_many_can_come_at_once(his, teams, comes):
    assert guard.can_come(picture(his, teams=teams)) == comes


@pytest.mark.parametrize(("number", "men"), [(6, 0), (7, 1), (8, 1), (9, 2), (16, 9), (23, 15)])
def test_as_many_swordsmen_as_make_those_who_can_come_too_few(number, men):
    told = guard.wanted(picture({3: number}))
    assert told == ((3, number, men) if men else None)
    archers = (ARCHER,) * 8
    assert guard.takes(men, archers, FULL) > number
    assert not men or guard.takes(men - 1, archers, FULL) <= number


def test_a_guard_must_not_cost_more_than_he_keeps_for_her():
    # twelve can come: each guard makes one of these cases harmless, a twelfth of all she has
    assert guard.wanted(picture({3: 12}, stake=12 * guard.COSTS)) == (3, 12, 5)
    assert guard.wanted(picture({3: 12}, stake=12 * guard.COSTS - 1)) is None


def test_without_anybody_who_sends_assassins_or_without_her_lord_nobody_is_wanted():
    assert guard.wanted(picture({4: 0})) is None
    assert guard.wanted(picture({4: 30}) | {"own_lord": None}) is None


def test_who_can_come_with_him():
    s = picture({3: 5, 4: 9, 5: 0}, teams={3: 2, 4: 2, 5: 2})
    assert guard.who_can_come(s, 4) == [3, 4], "the third has none"
    assert guard.who_can_come(picture({3: 5, 4: 9}, teams={3: 2, 4: 3}), 4) == [4]
    assert guard.who_can_come({"teams": {4: 2}}, 4) == []


def test_only_her_shooters_shoot_for_him():
    s = picture({3: 9})
    s["home_kinds"] = {**s["home_kinds"], 75: 20, 73: 4}
    assert guard.wanted(s) == guard.wanted(picture({3: 9}))
