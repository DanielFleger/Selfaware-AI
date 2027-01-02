"""The bridge's tables in English (ai/record/tables.py): every column of the unit and building tables gets its English
name from a fixed list, and a column the list does not know is an error (the plan's counter-check, 24.12.2026: "Ein
deutscher Spaltenname, den die Tabelle nicht kennt, muss einen lauten Fehler geben").

The lines are the bridge's own: the head lines as logik.lua writes them, the rows from the probe match of 24.12.2026
(DD-Berichte/SAI/belege/2026-12-24_probe-laden-mitschreiben, tick 2340)."""

import importlib.util
import re
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "record" / "tables.py"
spec = importlib.util.spec_from_file_location("samurai_tables", PATH)
tables = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tables)

UNIT_HEAD = (
    "nr besitzer typ x y leben zustand zielart zieleinheit zieluid zielgebaeude ziel zielx ziely laufx laufy "
    "auswahlvon auswahlmarke gruppe gruppenuid ladung arbeitsplatz erreichbar nahziel nahangreifer munition uid"
)
UNIT_ROW = "1 0 47 85 135 20000 205 3 0 0 0 0 0 0 85 135 0 0 1 2130 0 0 -1 0 0 -1 77"
BRIDGE = PATH.parents[2] / "bridge" / "villagestudio" / "logik.lua"
BUILDING_HEAD = "nr besitzer typ x y leben uid erreichbar vorrat grenze verbund ware feuer ex ey"
BUILDING_ROWS = (
    "1 1 41 336 186 0 3826 1 0 0 0 0 0 339 193",
    "2 1 71 338 193 0 3827 1 0 0 1 0 0 338 194",
)


def test_the_unit_table_comes_back_with_english_columns_its_rows_and_its_tick():
    tick, units = tables.table("tick 2340\n%s\n%s\n" % (UNIT_HEAD, UNIT_ROW), tables.UNIT_COLUMNS)
    assert tick == 2340
    assert units["columns"][:6] == ["number", "owner", "type", "x", "y", "health"]
    assert units["rows"] == [[int(number) for number in UNIT_ROW.split()]]
    assert len(units["columns"]) == len(UNIT_HEAD.split()) == len(units["rows"][0])


def test_the_building_table_has_no_tick_line_and_comes_back_the_same_way():
    text = "\n".join((BUILDING_HEAD,) + BUILDING_ROWS) + "\n"
    tick, buildings = tables.table(text, tables.BUILDING_COLUMNS)
    assert tick is None
    assert buildings["columns"][-2:] == ["entry_x", "entry_y"]
    assert [row[:3] for row in buildings["rows"]] == [[1, 1, 41], [2, 1, 71]]


@pytest.mark.parametrize(
    "head, columns",
    [(UNIT_HEAD, tables.UNIT_COLUMNS), (BUILDING_HEAD, tables.BUILDING_COLUMNS)],
)
def test_every_column_the_bridge_writes_today_has_an_english_name(head, columns):
    assert set(head.split()) == set(columns)


@pytest.mark.parametrize("head", [UNIT_HEAD, BUILDING_HEAD])
def test_these_are_the_columns_of_the_bridge_in_this_repository(head):
    """A column the bridge has and the list has not costs her every list, and with it every order to her fighters."""
    assert '"%s"' % head in BRIDGE.read_text(encoding="utf-8", errors="replace")


def test_the_table_of_an_older_bridge_without_the_last_two_columns_is_read_as_well():
    head, row = (" ".join(text.split()[:-2]) for text in (UNIT_HEAD, UNIT_ROW))
    _, units = tables.table("tick 1\n%s\n%s\n" % (head, row), tables.UNIT_COLUMNS)
    assert units["columns"][-1] == "melee_attackers" and len(units["rows"][0]) == 25


@pytest.mark.parametrize("columns", [tables.UNIT_COLUMNS, tables.BUILDING_COLUMNS])
def test_no_two_columns_share_an_english_name_and_every_name_is_plain_english_lower_case(columns):
    names = list(columns.values())
    assert len(set(names)) == len(names)
    assert all(re.fullmatch(r"[a-z]+(_[a-z]+)*", name) for name in names)
    german = (
        "besitzer",
        "leben",
        "zustand",
        "ziel",
        "lauf",
        "auswahl",
        "gruppe",
        "ladung",
        "arbeits",
    )
    assert not [name for name in names if name.startswith(german)]


def test_a_column_without_an_english_name_is_an_error_that_names_it():
    with pytest.raises(ValueError, match="wegindex, tempo"):
        tables.table("tick 1\nnr besitzer wegindex tempo\n1 2 3 4\n", tables.UNIT_COLUMNS)


def test_a_row_that_does_not_fill_every_column_is_an_error():
    with pytest.raises(ValueError, match="2 numbers for 3 columns"):
        tables.table("nr besitzer typ\n1 2 3\n4 5\n", tables.BUILDING_COLUMNS)


def test_text_in_a_row_is_an_error():
    with pytest.raises(ValueError):
        tables.table("nr besitzer typ\n1 Ratte 3\n", tables.BUILDING_COLUMNS)


@pytest.mark.parametrize("text", ["", "\n\n", "tick 5\n"])
def test_a_file_without_a_line_of_column_names_is_an_error(text):
    with pytest.raises(ValueError, match="no line of column names"):
        tables.table(text, tables.UNIT_COLUMNS)


def test_a_table_without_rows_is_an_empty_table():
    tick, units = tables.table("tick 9\n%s\n" % UNIT_HEAD, tables.UNIT_COLUMNS)
    assert (tick, units["rows"]) == (9, [])
