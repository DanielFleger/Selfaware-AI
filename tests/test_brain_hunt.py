"""His soldiers as something to go at (ai/brain/hunt.py): whom all of her assassins together go for, what that brings and what it
costs. The numbers are the game's own and those measured for his shooters; the ground and the ways are a straight line."""

import pytest
from open_ground import load

hunt = load("hunt")
volley, aims = hunt.volley, hunt.aims
FULL, PACE, SOLDIER = hunt.FULL, hunt.PACE, aims.SOLDIER
HEALTH, MELEE = hunt.FIGHT["health"], hunt.FIGHT["melee"]
ASSASSIN, ARCHER, SPEARMAN, SWORDSMAN = 73, 22, 24, 27
LORD_AT = (200, 0)


class Line:
    """Tiles in a row from (0, 0) on, as cover.Scene and cover.Tree tell of them. Up to `hides` nobody sees anybody; from there on
    `shooters` {unit: tile} have a free line. Nobody gets farther than to `ends`."""

    def __init__(self, hides=10, shooters=(), ends=150):
        self.hides, self.shooters, self.ends = hides, dict(shooters), ends

    def strikes_at(self, tile):
        return [(tile[0] + n, 0) for n in range(-2, 3)]

    def hidden(self, tile):
        return tile[0] <= self.hides

    def shows(self, tile):
        return tile[0] > self.hides

    def sees(self, tile):
        far = {nr: abs(at[0] - tile[0]) for nr, at in self.shooters.items()}
        return {nr: (ARCHER, away) for nr, away in far.items() if away <= 54}

    def cost(self, tile):
        return tile[0] if 0 <= tile[0] <= self.ends else None

    def way(self, tile):
        return [(x, 0) for x in range(tile[0] + 1)]


def hunts(foes, men=6, line=None, **more):
    """What there is to hunt: `foes` {unit: (kind, how far along the line)}, for so many men in full health."""
    line = line or Line()
    at = {nr: (x, 0) for nr, (_, x) in foes.items()}
    kinds = {nr: kind for nr, (kind, _) in foes.items()}
    return hunt.hunts(line, line, LORD_AT, at, kinds, [FULL] * men, **more)


def test_a_fight_goes_as_the_table_has_it():
    """A spearman has 10,000 and takes 20 a tick; an assassin takes 80 off him."""
    assert hunt.clash(FULL, {}, {}) == (True, 0, 0)
    won, ticks, lost = hunt.clash(FULL, {SPEARMAN: 1}, {})
    alone = HEALTH[SPEARMAN] / MELEE[ASSASSIN][SPEARMAN]
    assert won and alone <= ticks < alone + PACE
    assert lost == pytest.approx(ticks * MELEE[SPEARMAN][ASSASSIN])
    # four at four of them take as long, and every one of his strikes until he has fallen
    assert hunt.clash(4 * FULL, {SPEARMAN: 4}, {})[:2] == (True, ticks)
    # one at a dozen falls, and that costs all he has
    assert hunt.clash(FULL, {SPEARMAN: 12}, {}) == (False, pytest.approx(ticks / 2, abs=40), FULL)


def test_the_shooters_around_them_and_bad_luck_make_a_fight_dearer():
    sees = {nr: (ARCHER, 10) for nr in range(5)}
    plain, fire = (hunt.clash(6 * FULL, {SWORDSMAN: 2}, those) for those in ({}, sees))
    assert plain[0] and fire[0] and fire[2] - plain[2] >= plain[1] * volley.alone(sees, 6)
    assert hunt.clash(6 * FULL, {SWORDSMAN: 2}, sees, 1.5)[2] == pytest.approx(
        1.5 * fire[2], rel=0.1
    )


def test_who_stands_away_from_the_others_is_worth_what_he_has_cost_less_what_it_costs_her():
    (one,) = hunts({1: (SPEARMAN, 40)})
    assert one.at == (1,) and one.falls == {1}
    assert one.gain == pytest.approx(SOLDIER[SPEARMAN] - hunt.GOLD * one.lost)
    # to the tile from which they strike him, the last hidden one of it, and the ticks there and until they think again
    assert one.way[-1] == (38, 0) and one.last == 10
    fight = hunt.clash(6 * FULL, {SPEARMAN: 1}, {})[1]
    assert one.ticks == pytest.approx(38 * PACE + fight + hunt.wave.AFTER)


def test_those_who_stand_near_each_other_are_one_goal_and_who_sees_them_comes_too():
    near, far = hunt.NEAR, hunt.storm.POST + 3
    foes = {1: (ARCHER, 60), 2: (ARCHER, 60 + near), 3: (SPEARMAN, 60 + far)}
    first, *others = hunts(foes, men=12)
    everything = {one.falls for one in [first, *others]}
    assert frozenset({1, 2}) in everything, "the spearman is too far off to see them"
    # they pass him on the way: he comes at them, and falls with the one they go at
    foes[3] = (SPEARMAN, 40)
    assert all(3 in one.falls for one in hunts(foes, men=12))
    assert {one.at for one in hunts(foes, men=12)} >= {(1, 2), (3,)}


def test_nobody_goes_at_whom_no_way_leads_to_and_nobody_where_they_would_lose():
    assert hunts({1: (ARCHER, 160)}) == []
    many = {nr: (SWORDSMAN, 60) for nr in range(8)}
    assert hunts(many, men=6) == [] and len(hunts(many, men=30)) == 1
    # what is lost with bad luck only is still there, and worth less
    few = {nr: (SWORDSMAN, 60) for nr in range(4)}
    (plain,), (luck,) = hunts(few, men=7), hunts(few, men=7, luck=(0.8, 1.0, 1.9))
    assert luck.gain < plain.gain


def test_what_brings_most_for_its_time_comes_first():
    found = hunts({1: (SPEARMAN, 30), 2: (SWORDSMAN, 90), 3: (SWORDSMAN, 91)}, men=12)
    rates = [one.gain / one.ticks for one in found]
    assert len(found) == 2 and rates == sorted(rates, reverse=True)


def test_shooters_with_a_free_line_cost_them_on_the_way_in_and_out():
    quiet, shot = (
        hunts({1: (SPEARMAN, 60)}, line=Line(shooters=who))[0]
        for who in ({}, {80 + n: (90, 0) for n in range(4)})
    )
    assert shot.lost > quiet.lost + 2 * PACE * 20 * volley.rate(ARCHER, 54)
    # one of them whom they go at does not shoot at them on the way back
    line = Line(shooters={1: (60, 0), 80: (90, 0)})
    his, other = hunts({1: (ARCHER, 60)}, line=line)[0], hunts({2: (SPEARMAN, 60)}, line=line)[0]
    assert his.lost < other.lost


def test_more_of_his_than_of_hers_take_the_way_from_one_to_the_next_too():
    foes = {nr: (ARCHER, 60 + 2 * nr) for nr in range(5)}
    few, enough = hunts(foes, men=2)[0], hunts(foes, men=5)[0]
    assert few.falls == enough.falls and few.ticks > enough.ticks + PACE
