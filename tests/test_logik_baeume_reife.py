# -*- coding: utf-8 -*-
"""#367 (Daniel 29.11.2026 20:42 "Ja, einbauen"): the tree list of logik.lua carries the ripeness counter (stageTracker +0x84 = 132)
and the apple farm (appleFarmID +0x8C = 140), appended after the old columns so positional readers keep working."""

import io
import os

SNAPSHOT = os.path.join(
    os.path.dirname(__file__), "..", "bridge", "snapshots", "logik_stand_20261129.lua"
)


def block():
    s = io.open(SNAPSHOT, encoding="utf-8").read()
    a = s.index('abzugPfad("baeume.txt")')
    return s[a : s.index("fb:close()", a)]


def test_header_keeps_old_columns_and_appends_two():
    assert '"nr art zustand x y stufe rest voll groesse reife plantage"' in block()


def test_ripeness_and_farm_are_read_at_the_tree_offsets():
    b = block()
    assert "core.readInteger(t + 132)" in b
    assert "core.readSmallInteger(t + 140)" in b
    assert b.count("%d") == 11
