# -*- coding: utf-8 -*-
"""The per-tick model must decide like the Kern's Takt-Bauer (crates/samurai-kern/src/bauen.rs) - #367, Daniel 30.11.2026 18:04."""

from selfaware.tools.analysis import food_economy as E


def test_reserve_is_the_same_rule_as_in_the_kern():
    # same cases as bauen.rs reserve_zaehlt_wer_noch_kommen_kann / verkauf tests
    assert E.reserve(0, 10) == 1
    assert E.reserve(10, 10) == 1
    assert E.reserve(9, 10) == 1
    assert E.reserve(100, 120) == 9
    assert E.reserve(200, 200) == 16


def test_start_entries_cost_gold_only_and_stand_on_tick_one():
    reihe = [
        ["granary", 193, 320, 0],
        ["market", 214, 349, 0],
        ["farm", 188, 326, 0],
        ["farm", 198, 322, 0],
    ]
    ready, huts, log = E.economy_takt(reihe, [], end=800)
    assert ready == [1, 1, 1, 1]
    assert log[0]["wood"] == E.START["wood"]  # measured 29.11.: builds at tick 0 cost no wood


def test_a_hut_in_the_order_is_built_when_its_wood_is_there():
    # wood 40 at the start; the farm at tick 1000 needs 3, the hut after it 5 -> both the tick their turn comes
    reihe = [
        ["granary", 193, 320, 0],
        ["market", 214, 349, 0],
        ["farm", 230, 300, 1000],
        ["huette", 193, 300, 1],
    ]
    ready, huts, _ = E.economy_takt(reihe, [], end=1600)
    assert ready[2] == 1001 and ready[3] == 1001
    assert huts == [1001]


def test_negative_no_wood_bought_without_a_market():
    reihe = [["granary", 193, 320, 0], ["huette", 193, 300, 1]] + [
        ["huette", 193 + 5 * k, 290, 1] for k in range(1, 10)
    ]
    ready, _, _ = E.economy_takt(reihe, [], end=1600)
    # 40 wood pay 8 huts of 5; without a market no wood can be bought, so huts 9 and 10 never stand
    assert sum(r is not None for r in ready[1:]) == 8


def test_order_holds_a_later_entry_behind_one_that_waits():
    reihe = [["granary", 193, 320, 0], ["farm", 230, 300, 500], ["huette", 193, 300, 1]]
    ready, _, _ = E.economy_takt(reihe, [], end=1600)
    assert (
        ready[1] == 501 and ready[2] == 501
    )  # the hut could be paid at tick 1, but waits behind the farm (plan order)


def test_huette_nie_vor_ihrer_nachbarfarm():
    # vorgabe markt_huetten_weg (Daniel 30.11.2026 19:36 "Ja, so"): a farm next to a hut is built before the hut
    from selfaware.tools.analysis import takt_erwartung as T

    plan = {
        "granary": [193, 320],
        "market": [175, 288],
        "farms": [[188, 326, 0], [230, 300, 1036], [240, 330, 1036]],
        "hovels": [[230, 311]],
    }
    assert T.luecke((230, 300, 10), (230, 311, 4)) <= T.NEBEN
    reihe, _ = T.place_huts(plan)
    kinds = [(e[0], e[1], e[2]) for e in reihe]
    assert kinds.index(("huette", 230, 311)) > kinds.index(("farm", 230, 300))
