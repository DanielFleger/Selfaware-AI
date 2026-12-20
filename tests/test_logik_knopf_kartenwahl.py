# -*- coding: utf-8 -*-
"""#367: the bridge knows the castle builder map choice buttons (Daniel 29.11.2026 19:40 "lade die karte im Burgenbaumodus",
19:42 "Ja einbauen"). Addresses from shc-lexicon/data/research/funktionswissen/eingang, function starts checked in the running game."""

import io
import os
import re

SNAPSHOT = os.path.join(
    os.path.dirname(__file__), "..", "bridge", "snapshots", "logik_stand_20261129.lua"
)


def handler_table():
    s = io.open(SNAPSHOT, encoding="utf-8").read()
    a = s.index("local HANDLER = {")
    return s[a : s.index("\n    }", a)]


def test_map_choice_buttons_are_in_the_handler_table():
    entries = dict(re.findall(r"^\s+(\w+) = (0x[0-9A-F]+),", handler_table(), re.M))
    assert entries["SingleplayerMapChoice_MapTable"] == "0x00442C30"
    assert entries["SingleplayerMapChoice_Scrollbar"] == "0x00442F40"
    assert entries["SingleplayerMapChoice_ButtonsAndHands"] == "0x0042D640"
