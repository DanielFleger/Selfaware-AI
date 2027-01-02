"""The bridge's tables in English, for the match record.

The bridge in the game writes what it reads of a match as text tables with German column names (logik.lua, command
"lagebild": every unit of the map into abzug/lagebild.txt, every building into abzug/gebaeude.txt). A record is English
only (Daniel 24.12.2026: "Das mitschreiben soll ausschließlich englisch sein"), so every column gets its English name
here, from a fixed list. A column this list does not know is an error and said loudly: it must neither slip into a
record under its German name nor be dropped without a word.

What the columns hold is read in the bridge's own code (logik.lua of the vanilla instance, lines 2151-2260, 24.12.2026);
the offsets named there are the game's Unit and Building records.
"""

UNIT_COLUMNS = {  # abzug/lagebild.txt
    "nr": "number",  # the unit's slot in the game's list
    "besitzer": "owner",
    "typ": "type",
    "x": "x",
    "y": "y",
    "leben": "health",
    "zustand": "state",
    "zielart": "target_kind",
    "zieleinheit": "target_unit",
    "zieluid": "target_uid",
    "zielgebaeude": "target_building",
    "ziel": "target",
    "zielx": "target_x",
    "ziely": "target_y",
    "laufx": "walk_x",
    "laufy": "walk_y",
    "auswahlvon": "selected_by",
    "auswahlmarke": "selection_mark",
    "gruppe": "group",
    "gruppenuid": "group_uid",
    "ladung": "load",
    "arbeitsplatz": "workplace",
    "erreichbar": "reachable",  # 1/0 for a foreign unit: can the asking place's units walk there; -1: not looked at
    "nahziel": "melee_target",
    "nahangreifer": "melee_attackers",  # how many attack it right now
    "munition": "stone_ammo",  # the stones an engine of the asking place has left; -1 for a foreign unit (Unit + 0x362)
    "uid": "uid",  # the number the unit was born with (Unit + 0x98): its slot goes to another one when it has fallen
}
BUILDING_COLUMNS = {  # abzug/gebaeude.txt
    "nr": "number",  # the building's slot in the game's list
    "besitzer": "owner",
    "typ": "type",
    "x": "x",
    "y": "y",
    "leben": "health",
    "uid": "uid",
    "erreichbar": "reachable",  # 1/0: can the asking place's units walk to a tile next to it
    "vorrat": "stock",  # how much of its good lies there
    "grenze": "stock_limit",
    "verbund": "linked",  # a quarry names its stockpile here
    "ware": "good",
    "feuer": "fire",  # above 0: it burns
    "ex": "entry_x",
    "ey": "entry_y",
}
UNIT_NAMES = frozenset(UNIT_COLUMNS.values())
BUILDING_NAMES = frozenset(BUILDING_COLUMNS.values())
TICK = "tick "  # the unit table's first line: "tick 2340"


def table(text, columns):
    """{"columns": [English names], "rows": [[whole numbers]]} of one of the bridge's tables, and the tick its first
    line names (None for a table without such a line). Raises ValueError for a column that has no English name here,
    for a row that does not have a number for every column, and for a file without a line of column names."""
    lines = [line for line in text.splitlines() if line.strip()]
    tick = None
    if lines and lines[0].startswith(TICK):
        tick = int(lines.pop(0)[len(TICK) :])
    if not lines:
        raise ValueError("the bridge's table has no line of column names")
    german = lines[0].split()
    unknown = [name for name in german if name not in columns]
    if unknown:
        raise ValueError(
            "the bridge's table has columns without an English name (ai/record/tables.py): %s"
            % ", ".join(unknown)
        )
    rows = []
    for line in lines[1:]:
        row = [int(number) for number in line.split()]
        if len(row) != len(german):
            raise ValueError(
                "a row of the bridge's table has %d numbers for %d columns: %r"
                % (len(row), len(german), line)
            )
        rows.append(row)
    return tick, {"columns": [columns[name] for name in german], "rows": rows}
