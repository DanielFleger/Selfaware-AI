"""SamurAI's reckoning of a fight (ai/brain/battle.py) from the game's own table (ai/catalog/fight.json)."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "battle.py"
spec = importlib.util.spec_from_file_location("samurai_battle", PATH)
battle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(battle)

T = battle.numbers()
SWORD, ARCHER, SLAVE, LORD, MONK = 75, 70, 71, 55, 37  # source: ai/catalog/fight.json, "names"
RIDER, ASSASSIN, KNIGHT = 74, 73, 28  # source: the same


def test_the_table_is_the_games_own():
    # shc-lexicon units.json (DAT_BASE_HP, DAT_MELEE_DAMAGE): an Arabian swordsman has 20000 points and strikes for 100
    # a tick, a lord has 150000 and strikes for 150
    assert T["health"][SWORD] == 20000 and T["melee"][SWORD][SWORD] == 100
    assert T["health"][LORD] == 150000 and T["melee"][LORD][SWORD] == 150
    assert set(T["melee"]) == set(T["health"]) and all(
        set(row) == set(T["health"]) for row in T["melee"].values()
    )


def test_no_table_tells_her_how_many_assassins_an_enemy_has():
    # no player sees that (docs/FAIRNESS.md, R3 and F5): she goes by those her soldiers have seen
    assert not [name for name in T if "assassins" in name]


def test_the_game_gives_the_lords_of_its_computer_players_more_or_less_than_a_humans():
    # in percent of a human's lord, by the number of the computer player (ai/catalog/fight.json, lords_source)
    lords = T["lords"]
    assert sorted(lords) == list(range(1, 17))
    assert (lords[1], lords[2], lords[4], lords[16]) == (50, 70, 200, 140)


def test_equal_groups_wear_each_other_out_and_the_bigger_one_wins_with_more_than_the_difference():
    mine, his = battle.fight({SWORD: 10}, {SWORD: 10}, T)
    assert mine == his
    mine, his = battle.fight({SWORD: 12}, {SWORD: 10}, T)
    assert his == {} and mine[SWORD] > 2  # everybody strikes at once: numbers count more than once


def test_a_lord_is_worth_several_swordsmen_and_an_archer_far_less_than_one():
    # her council counted an archer like a swordsman and the lord like nobody (team probe 20, 25.12.2026)
    lord = battle.needed({LORD: 1}, SWORD, T)
    assert 2 <= lord <= 5
    assert not battle.wins(
        {MONK: 1}, {LORD: 1}, T
    )  # one man who is left of a host does not go on against a lord
    # nine of them: 108000 points of health, and each strikes a swordsman for 20 a tick; on the way they shoot
    archers = battle.needed({ARCHER: 9}, SWORD, T)
    assert battle.needed({ARCHER: 9}, SWORD, T, far=0) <= 3 < archers < 9
    assert battle.wins(
        {SWORD: 23}, {SWORD: 3, ARCHER: 8, LORD: 1}, T
    )  # the host that turned back in team probe 20


def test_the_fewest_that_win_fight_beside_what_she_has():
    his = {SWORD: 20}
    alone = battle.needed(his, SWORD, T)
    assert (
        alone == 21
        and battle.wins({SWORD: alone}, his, T)
        and not battle.wins({SWORD: alone - 1}, his, T)
    )
    with_help = battle.needed(his, SWORD, T, beside={LORD: 1, ARCHER: 8})
    assert with_help < alone
    assert battle.needed({}, SWORD, T) == 0  # nobody to fight
    assert battle.needed({SWORD: 9999}, SWORD, T, most=64) == 64  # not even so many


def test_kinds_the_table_does_not_hold_take_no_part():
    mine, his = battle.fight(
        {SWORD: 2, 1: 50}, {SLAVE: 1}, T
    )  # 50 peasants (unit type 1) beside her two men
    assert mine == {SWORD: 2} and his == {}


def test_a_fight_that_nobody_ends_is_no_win():
    # a table made up for this test - no kind of the game is like this: two kinds that cannot hurt each other
    harmless = {"health": {1: 100, 2: 100}, "melee": {1: {1: 0, 2: 0}, 2: {1: 0, 2: 0}}}
    assert battle.fight({1: 3}, {2: 2}, harmless) == ({1: 3}, {2: 2})
    assert not battle.wins({1: 3}, {2: 2}, harmless) and not battle.wins({2: 2}, {1: 3}, harmless)
    assert battle.needed({2: 2}, 1, harmless, most=16) == 16


def test_the_search_for_the_fewest_goes_on_between_the_powers_of_two_up_to_the_most_she_asks_about():
    # the third checker's P20 (25.12.2026): everything above 256 came back as `most` (500) - 260 swordsmen and a
    # lord gave 500, though 280 win
    his = {SWORD: 260, LORD: 1}
    fewest = battle.needed(his, SWORD, T)
    assert 260 < fewest < battle.MOST
    assert battle.wins({SWORD: fewest}, his, T) and not battle.wins({SWORD: fewest - 1}, his, T)


def test_arrows_count_on_the_way_and_over_the_heads_of_those_who_stand_before_the_shooters():
    # beside swordsmen shooters are worth more than their blows, and the farther the way the more men it costs
    even = {SWORD: 10}
    assert not battle.fight(even, even, T)[1]
    assert battle.fight(even, {SWORD: 10, ARCHER: 5}, T, 0)[1].get(SWORD, 0) > 0
    left = [battle.fight({SWORD: 10}, {ARCHER: 20}, T, far)[0].get(SWORD, 0) for far in (0, 20, 60)]
    assert left == sorted(left, reverse=True) and left[0] > left[-1] > 0
    # measured in the game on 25.12.2026: 7 of 10 were left when they were set down 6 tiles apart
    assert battle.fight({SWORD: 10}, {ARCHER: 20}, T, 6)[0] == {SWORD: 7}


def test_the_archers_of_a_castle_stay_while_its_swordsmen_stand_before_them():
    # measured in the game on 25.12.2026: all 24 fell, 14 swordsmen and all 9 archers were left
    mine, his = battle.fight({SWORD: 24}, {SWORD: 24, ARCHER: 9, LORD: 1}, T)
    assert not mine and his[ARCHER] == 9 and 9 <= his[SWORD] <= 14


def test_assassins_are_shot_at_only_from_where_they_are_seen():
    assassins = {73: 5}
    assert battle.fight(assassins, {ARCHER: 6}, T) == battle.fight(assassins, {ARCHER: 6}, T, 20)


def test_nobody_they_see_coming_gets_at_horse_archers():
    # the match against a human of 29.12.2026: 13 Arabian swordsmen never came nearer to his 17 than 19 tiles in 8000 ticks
    left, his = battle.fight({SWORD: 13}, {RIDER: 17}, T)
    assert his == {RIDER: 17} and left.get(SWORD, 0) < 13
    assert not battle.wins({SWORD: 100}, {RIDER: 1}, T)
    assert not any(battle.gets_at(kind, RIDER, T) for kind in (SWORD, SLAVE, MONK, KNIGHT, LORD))
    # he sees assassins too late, and arrows ride as fast as he does
    assert battle.gets_at(ASSASSIN, RIDER, T) and battle.gets_at(SWORD, ARCHER, T)
    assert battle.wins({ASSASSIN: 11}, {RIDER: 12}, T)
    assert battle.needed({RIDER: 12}, ARCHER, T) < 20
    # of a mixed army she gets at the others
    assert battle.caught({RIDER: 4, SWORD: 2}, SWORD, T) == {SWORD: 2}
    left, his = battle.fight({SWORD: 13}, {RIDER: 4, SWORD: 2}, T)
    assert left and his == {RIDER: 4}
    # her own do not ride off: nothing in her hands does that yet
    assert battle.wins({SWORD: 5}, {SWORD: 1}, T) and not battle.fight({RIDER: 5}, {SWORD: 5}, T)[0]


def test_a_lord_falls_or_not_whoever_else_is_left():
    # archers who shoot at him from afar do him next to nothing, though he gets at none of them
    assert not battle.wins({LORD: 1}, {ARCHER: 3}, T) and not battle.falls(
        {LORD: 1}, {ARCHER: 3}, T
    )
    assert battle.falls({LORD: 1}, {SWORD: 30}, T)
    # and he is no shield for his archers
    assert not battle.falls({LORD: 1, ARCHER: 60}, {SWORD: 12}, T)


def test_what_a_lord_has_left_after_a_fight_alone():
    whole = T["health"][LORD]
    # two lords wear each other out at the same pace: he loses what the other one had
    assert battle.lord_left(whole, {LORD: 1}, T, lords=[whole / 4]) == pytest.approx(
        whole * 3 / 4, rel=0.01
    )
    # hurt himself, he has so much less at the end
    assert battle.lord_left(whole / 2, {LORD: 1}, T, lords=[whole / 4]) == pytest.approx(
        whole / 4, rel=0.02
    )
    # who falls first has nothing left, and one of whom nothing is known has all of it
    assert battle.lord_left(whole / 4, {LORD: 1}, T, lords=[whole / 2]) == 0
    assert battle.lord_left(whole / 2, {LORD: 1}, T) == 0
    # more health than the table knows is no second lord
    assert battle.lord_left(whole * 2, {SLAVE: 3}, T) < whole * 2


def test_shooters_hit_a_lord_on_his_way_to_them():
    whole = T["health"][LORD]
    near, far = (battle.lord_left(whole, {ARCHER: 5}, T, tiles) for tiles in (1, 12))
    assert 0 < far < near < whole
