# -*- coding: utf-8 -*-
"""#367 Lauf 4: the bridge knows the hidden "Siege That" button (MenuItemActionHandler_UnusedCreateSiege_SiegeThat 0x004437E0)."""

import io
import os
import re

pytest = __import__("pytest")
lupa = pytest.importorskip("lupa")

SNAPSHOT = os.path.join(
    os.path.dirname(__file__), "..", "bridge", "snapshots", "logik_stand_20261129.lua"
)


def handler_table():
    s = io.open(SNAPSHOT, encoding="utf-8").read()
    a = s.index("local HANDLER = {")
    return s[a : s.index("\n    }", a)]


def test_siege_that_button_is_in_the_handler_table_with_the_checked_address():
    entries = dict(re.findall(r"^\s+(\w+) = (0x[0-9A-F]+),", handler_table(), re.M))
    assert entries["UnusedCreateSiege_SiegeThat"] == "0x004437E0"
    assert len(entries) == 21
    assert len(set(entries.values())) == len(entries)  # no address twice


def test_snapshot_still_compiles():
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(
        "function check(s) local f, e = load(s, 'logik.lua', 't'); return f ~= nil, tostring(e) end"
    )
    ok, err = lua.globals().check(io.open(SNAPSHOT, encoding="utf-8").read())
    assert ok, err
