# -*- coding: utf-8 -*-
"""Stairs probe: cost arithmetic and tile lists. No game."""

from selfaware.tools.experiments import stairs_probe as S


def test_charged_quarters_counts_the_remainder():
    # radierbeweis 16:26: remainder 2, three wall tiles -> stone 4/0/4 quarters paid, remainder 0 -> 6 quarters charged
    assert (
        S.charged_quarters({"stone": 110, "partial_stone": 2}, {"stone": 108, "partial_stone": 0})
        == 6
    )
    assert (
        S.charged_quarters({"stone": 50, "partial_stone": 0}, {"stone": 48, "partial_stone": 2})
        == 10
    )  # run 16:13 stairs


def test_tiles_follow_the_line_both_ways():
    assert S.tiles(1, 5, 3, 5) == [(1, 5), (2, 5), (3, 5)]
    assert S.tiles(4, 9, 4, 6) == [(4, 9), (4, 8), (4, 7), (4, 6)]
    assert len(S.tiles(*S.BUILDS[2][2])) == S.BUILDS[2][3]
