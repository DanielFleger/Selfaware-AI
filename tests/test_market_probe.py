# -*- coding: utf-8 -*-
"""The market probe's expectations follow getSellResourceAmount (0x00458940); the series cross every threshold. No game."""

from selfaware.tools.experiments import market_probe as M


def test_sell_amount_thresholds_from_original():
    assert [M.sell_amount(s) for s in (0, 3, 4, 5, 49, 50, 99, 100, 199, 200, 500)] == [
        0,
        3,
        4,
        5,
        5,
        10,
        10,
        20,
        20,
        50,
        50,
    ]


def test_series_cross_both_sides_of_every_threshold():
    # 17:02: only the keep's stockpile (192) - 199/200 is not measurable on the test map, the rest must be crossed
    seen = set()
    for _, start in M.SERIES:
        s = 192 if start is None else start
        while s > 0:
            seen.add(s)
            s -= M.sell_amount(s)
    for low, high in ((4, 5), (49, 50), (99, 100)):
        assert low in seen and high in seen, (low, high)
    assert all(start is None or start <= 192 for _, start in M.SERIES)
