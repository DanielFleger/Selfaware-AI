# -*- coding: utf-8 -*-
"""Sheet of goods ways (#367): every function of the list has a row, every row names only listed functions."""

from selfaware.tools.analysis import goods_ways_sheet as G


def test_every_listed_function_has_a_row():
    adr = G.addresses()
    named = {n for r in G.ROWS for n in r[2].split()}
    assert len(adr) == 71
    assert sorted(set(adr) - named) == []          # nothing forgotten (Daniel 13:42)
    assert sorted(named - set(adr)) == []          # nothing invented


def test_rows_have_a_known_status():
    assert {r[5] for r in G.ROWS} <= {"abgelesen", "offen"}
