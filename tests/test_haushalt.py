# -*- coding: utf-8 -*-
"""Household rule (macro/haushalt.py): tax and rations so that popularity never falls below a floor.

Logic tests without the game for a module no test ran before (trial piece 2, CWK 22.12.2026). The numbers are
popularity in hundredths, as the module reckons; the two measured weeks come from the module's own head (run 69).
"""

from selfaware.macro import haushalt as H
from selfaware.macro.haushalt import Haushalt


def state(popularity, t=0, **food):
    return {"t": t, "beliebt": popularity, **food}


def test_food_kinds_and_food_sum_count_only_the_four_foods():
    st = {"apfel": 3, "brot": 0, "kaese": 2, "holz": 50}
    assert H.sorten(st) == 2
    assert H.essen(st) == 5


def test_forecast_matches_the_two_measured_weeks_of_run_69():
    budget = Haushalt()
    assert budget.vorhersage(state(5000, apfel=20), 2, 2) == 5025  # level 2, normal rations: +25
    assert budget.vorhersage(state(5000), 11, 2) == 3750  # level 11, no food at all: -1000 and -250


def test_forecast_adds_tax_ration_variety_and_the_measured_rest():
    budget = Haushalt()
    budget.rest = -40
    st = state(6000, apfel=10, brot=10)
    assert (
        budget.vorhersage(st, 3, 4) == 6210
    )  # -25 tax, +250 double rations, +25 two kinds, -40 rest


def test_every_tax_level_moves_popularity_by_its_league_value():
    budget = Haushalt()
    st = state(5000, apfel=10)  # one kind of food, normal rations: only the tax counts
    steps = [budget.vorhersage(st, level, 2) - 5000 for level in range(12)]
    assert steps == [225, 125, 25, -25, -75, -125, -200, -275, -375, -500, -750, -1000]


def test_every_ration_and_every_number_of_food_kinds_counts_with_its_league_value():
    budget = Haushalt()
    one_kind = state(5000, apfel=10)
    assert [budget.vorhersage(one_kind, 2, ration) - 5025 for ration in range(5)] == [
        -250,
        -125,
        0,
        125,
        250,
    ]
    foods = (
        {"apfel": 1},
        {"apfel": 1, "brot": 1},
        {"apfel": 1, "brot": 1, "kaese": 1},
        {"apfel": 1, "brot": 1, "kaese": 1, "fleisch": 1},
    )
    assert [budget.vorhersage(state(5000, **food), 2, 2) - 5025 for food in foods] == [
        0,
        25,
        75,
        125,
    ]


def test_without_food_the_ration_setting_does_not_count():
    budget = Haushalt()
    assert budget.vorhersage(state(5000), 2, 4) == 4775
    assert budget.vorhersage(state(5000), 2, 2) == 4775


def test_highest_tax_level_that_keeps_the_floor_is_chosen():
    budget = Haushalt()
    st = state(6000, apfel=10)  # one kind of food: no variety bonus
    assert budget.waehle_stufe(st, 5650, 2) == 7  # level 7 forecasts 5725, level 8 forecasts 5625
    assert budget.waehle_stufe(st, 5725, 2) == 7  # a forecast exactly on the floor still keeps it


def test_top_tax_level_is_taken_when_even_that_keeps_the_floor():
    budget = Haushalt()
    assert budget.waehle_stufe(state(9000, apfel=10), 5650, 2) == 11


def test_chosen_level_is_the_highest_one_whose_forecast_keeps_the_floor():
    budget = Haushalt()
    foods = ({}, {"apfel": 5}, {"apfel": 5, "brot": 5, "kaese": 5, "fleisch": 5})
    for popularity in range(0, 10001, 250):
        for food in foods:
            for ration in (2, 4):
                st = state(popularity, **food)
                if budget.vorhersage(st, 2, ration) < 5650:
                    continue  # not even "no tax" holds the floor - the next two tests
                level = budget.waehle_stufe(st, 5650, ration)
                assert budget.vorhersage(st, level, ration) >= 5650, (popularity, food, ration)
                assert level == 11 or budget.vorhersage(st, level + 1, ration) < 5650, (
                    popularity,
                    food,
                    ration,
                )


def test_no_level_holds_the_floor_then_no_tax_while_the_rule_limit_is_safe():
    budget = Haushalt()
    st = state(
        5400, apfel=5
    )  # "no tax" forecasts 5425: under the floor 5650, over the emergency floor 5100
    assert budget.waehle_stufe(st, 5650, 2) == 2


def test_bribes_only_as_far_as_the_rule_limit_needs():
    budget = Haushalt()
    st = state(5400, apfel=5)
    budget.rest = -425  # level 2 forecasts 5000, the small bribe exactly the emergency floor 5100
    assert budget.waehle_stufe(st, 5650, 2) == 1
    budget.rest = -500  # the small bribe forecasts 5025, the big one 5125
    assert budget.waehle_stufe(st, 5650, 2) == 0
    budget.rest = -5000  # nothing holds: still the strongest bribe
    assert budget.waehle_stufe(st, 5650, 2) == 0


def test_double_rations_only_with_enough_food_and_only_if_allowed():
    st = state(5000, apfel=30, brot=30)
    assert Haushalt().waehle_ration(st, 60) == 4
    assert Haushalt().waehle_ration(st, 61) == 2
    assert Haushalt(doppelt=False).waehle_ration(st, 60) == 2


def test_effective_ration_is_zero_without_food_and_normal_before_the_first_setting():
    budget = Haushalt()
    assert budget.ration_wirksam(state(5000)) == 0
    assert budget.ration_wirksam(state(5000, apfel=1)) == 2
    budget.ration = 4
    assert budget.ration_wirksam(state(5000, apfel=1)) == 4


def test_weekly_step_is_seen_and_the_rest_is_measured():
    budget = Haushalt()
    budget.stufe, budget.ration = 3, 2
    assert (
        budget.beobachte(state(6000, t=100, apfel=10, brot=10)) is None
    )  # first round: nothing to compare
    text = budget.beobachte(state(6040, t=300, apfel=10, brot=10))
    # table for that week: -25 tax, 0 normal rations, +25 two kinds = 0; the step was +40, so the rest is +40
    assert budget.rest == 40
    assert budget.rest_gemessen == 1
    assert budget.schritt_jetzt is True
    assert budget.schritte == [(300, 40, 0, 40, 3, 2, 2)]
    assert text and "+40" in text


def test_the_week_is_reckoned_with_the_food_of_the_round_before():
    budget = Haushalt()
    budget.stufe, budget.ration = 2, 2
    budget.beobachte(state(6000, t=100, apfel=10, brot=10))  # two kinds while the week ran
    budget.beobachte(
        state(6050, t=300, apfel=10, brot=10, kaese=10, fleisch=10)
    )  # four kinds only now
    assert budget.rest == 0  # +25 tax level 2 and +25 for two kinds explain the +50


def test_a_week_with_double_rations_is_reckoned_with_double_rations():
    budget = Haushalt()
    budget.stufe, budget.ration = 2, 4
    budget.beobachte(state(6000, t=100, apfel=10))
    budget.beobachte(state(6275, t=300, apfel=10))  # +25 tax level 2, +250 double rations
    assert budget.rest == 0
    assert budget.schritte[-1][5] == 4


def test_a_week_before_any_ration_was_set_is_reckoned_with_normal_rations():
    budget = Haushalt()
    budget.stufe = 3
    budget.beobachte(state(6000, t=100, apfel=10))
    budget.beobachte(state(5975, t=300, apfel=10))  # -25 tax level 3, normal rations
    assert budget.rest == 0
    assert budget.schritte[-1][5] == 2


def test_a_step_that_ends_just_above_the_bottom_is_still_measured():
    budget = Haushalt()
    budget.stufe, budget.ration = 2, 2
    budget.beobachte(state(30, t=100, apfel=10))
    budget.beobachte(state(1, t=300, apfel=10))  # the table says +25, the step was -29
    assert budget.rest_gemessen == 1
    assert budget.rest == -54


def test_a_week_without_food_is_reckoned_with_no_rations():
    budget = Haushalt()
    budget.stufe, budget.ration = 2, 4
    budget.beobachte(state(6000, t=100))
    budget.beobachte(state(5775, t=300))  # +25 tax level 2, -250 no rations
    assert budget.rest == 0
    assert budget.schritte[-1][5] == 0


def test_a_step_into_the_ceiling_or_the_bottom_does_not_change_the_rest():
    for before, after in ((9990, 10000), (30, 0)):
        budget = Haushalt()
        budget.stufe, budget.ration, budget.rest = 2, 2, 15
        budget.beobachte(state(before, t=100, apfel=10))
        budget.beobachte(state(after, t=300, apfel=10))
        assert budget.rest == 15
        assert budget.rest_gemessen == 0
        assert budget.schritte[-1][3] is None


def test_no_step_without_a_change_and_the_lowest_popularity_is_kept():
    budget = Haushalt()
    budget.stufe, budget.ration = 2, 2
    budget.beobachte(state(6000, t=100, apfel=1))
    assert budget.beobachte(state(6000, t=150, apfel=1)) is None
    assert budget.schritt_jetzt is False
    budget.beobachte(state(5500, t=300, apfel=1))
    budget.beobachte(state(5800, t=500, apfel=1))
    assert budget.min_bel == 5500
    assert "2 Wochenschritte" in budget.bericht()
    assert "55.00" in budget.bericht()


def test_report_counts_only_steps_whose_rest_was_measured():
    budget = Haushalt()
    assert "0 Wochenschritte" in budget.bericht()
    assert "0.00" in budget.bericht()
    budget.stufe, budget.ration = 2, 2
    budget.beobachte(state(9900, t=100, apfel=10))
    budget.beobachte(state(9925, t=300, apfel=10))  # a measured step
    budget.beobachte(state(10000, t=500, apfel=10))  # a capped one
    assert "2 Wochenschritte, 1 mit gemessenem Rest" in budget.bericht()


def test_decides_at_the_start_after_a_step_and_once_a_week():
    budget = Haushalt()
    assert budget.jetzt_entscheiden(state(8000, t=1000, apfel=10), 5000) is True  # nothing set yet
    budget.stufe, budget.ration, budget.entschieden = 2, 2, 1000
    assert budget.jetzt_entscheiden(state(8000, t=1199, apfel=10), 5000) is False
    assert (
        budget.jetzt_entscheiden(state(8000, t=1200, apfel=10), 5000) is True
    )  # one week of the game later
    budget.schritt_jetzt = True
    assert (
        budget.jetzt_entscheiden(state(8000, t=1001, apfel=10), 5000) is True
    )  # right after the weekly step


def test_a_fresh_household_decides_at_once_even_when_level_and_ration_are_set():
    budget = Haushalt()
    budget.stufe, budget.ration = 2, 2  # the time of the last decision is untouched: long ago
    assert budget.jetzt_entscheiden(state(8000, t=0, apfel=10), 5000) is True


def test_decides_when_only_one_of_level_and_ration_is_set():
    budget = Haushalt()
    budget.entschieden = 1000
    budget.stufe = 2
    assert budget.jetzt_entscheiden(state(8000, t=1001, apfel=10), 5000) is True
    budget.stufe, budget.ration = None, 2
    assert budget.jetzt_entscheiden(state(8000, t=1001, apfel=10), 5000) is True


def test_a_state_without_time_and_popularity_counts_both_as_zero():
    budget = Haushalt()
    assert budget.vorhersage({"apfel": 1}, 2, 2) == 25
    budget.beobachte({"apfel": 1})
    assert budget.vor[:2] == (0, 0)
    budget.stufe, budget.ration, budget.entschieden = 2, 2, -199
    assert (
        budget.jetzt_entscheiden({"apfel": 1, "beliebt": 9000}, 5000) is False
    )  # no time given: time zero, 199 since


def test_decides_out_of_turn_only_when_the_running_setting_would_break_the_rule():
    budget = Haushalt()
    budget.stufe, budget.ration, budget.entschieden = 11, 2, 1000
    assert (
        budget.jetzt_entscheiden(state(6000, t=1001, apfel=10), 5000) is False
    )  # forecast 5000: just holds
    assert (
        budget.jetzt_entscheiden(state(5999, t=1001, apfel=10), 5000) is True
    )  # forecast 4999: would break it
