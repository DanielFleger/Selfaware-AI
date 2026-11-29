# -*- coding: utf-8 -*-
"""Pure parts of the castle builder wall study (#367): strip search, stone need, start guard. No game needed."""

from selfaware.tools.experiments import wall_rows_castle_builder as W


def test_stone_need_follows_original_formula():
    # three rows of 50 high tiles, 2 quarters each -> 3 * 25 stone
    assert W.stone_needed() == 75
    assert W.stone_needed(rows=W.ROWS[:1], length=4) == 2


def test_strip_needs_all_three_rows_free():
    rows = {y: range(10, 60) for y in (4, 5, 6)}
    spots = [(x, y) for y, xs in rows.items() for x in xs]
    assert W.find_strip(spots) == (10, 5)
    spots.remove((30, 6))                      # one blocked tile in the crenel row
    assert W.find_strip(spots) is None
    assert W.find_strip(spots, length=20) == (10, 5)


def test_strip_none_when_too_short():
    spots = [(x, y) for y in (0, 1, 2) for x in range(49)]
    assert W.find_strip(spots) is None


def test_guard_stops_editor_siege_and_missing_keep():
    assert "Editor" in W.mode_problem(1, True)
    assert "Siege" in W.mode_problem(6, True)
    assert "Burg" in W.mode_problem(2, False)
    assert "K" in W.mode_problem(2, True, all_free=1)
    assert W.mode_problem(2, True) is None


def test_addresses_match_openshc_offsets():
    # GameCore 0x01FE7D10 + 0x68 is the gameMode_2 the logik writes; MapPropertiesState 0x01653858 (OpenSHC Map/*.hpp)
    assert W.GAME_MODE == 0x01FE7D10 + 0x68
    assert W.START_GOODS == 0x016538E0 and W.MAP_TYPE == 0x01666D90
    assert W.START_STONE >= W.stone_needed()
