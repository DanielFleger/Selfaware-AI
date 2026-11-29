# -*- coding: utf-8 -*-
"""docs/glossary.md: every game code name and number matches the game's enum dump (#367)."""

import io
import os
import re

from selfaware.learning import task_catalogue as T

GLOSSARY = os.path.join(T.REPO, "docs", "glossary.md")
ROW = re.compile(r"^\|[^|]*\|[^|]*\|\s*((?:BT|UT)_[A-Z0-9_]+)\s*\|\s*(\d+)\s*\|\s*$")


def rows(text):
    return [(m.group(1), int(m.group(2))) for m in (ROW.match(z) for z in text.splitlines()) if m]


def test_glossary_code_names_match_the_game():
    text = io.open(GLOSSARY, encoding="utf-8").read()
    found = rows(text)
    assert len(found) >= 14
    names = T.game_names()
    flat = dict(names["BuildingType"], **names["UnitType"])
    wrong = [(n, nr, flat.get(n)) for n, nr in found if flat.get(n) != nr]
    assert wrong == []


def test_row_parser_sees_a_wrong_number():
    assert rows("| Obstgarten | Apfelplantage | BT_APPLEFARM | 31 |") == [("BT_APPLEFARM", 31)]
