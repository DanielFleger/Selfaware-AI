"""Pure snapshot-row normalizers extracted from `ai/run.py`.

Stateless, side-effect-free helpers converting bridge `{columns, rows}` tables
or list-of-dicts tables into normalized living-unit and active-building records.
Preserves every living unit type (including Portable Shields `60`, Siege Towers
`58`, Catapults `39`, Trebuchets `40`, Battering Rams `59`, Ballistas `61`,
Mangonels `41`, and Fire Ballistas `77`) with coordinates, health, state, UID,
and target columns intact for downstream siege and tactical consumers.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

# OpenSHC death states (`checkIfCitizenUnitIsAliveBasedOnState`: 111..116 / 0x6f..0x74)
UNIT_DEATH_STATES: tuple[int, ...] = (111, 112, 113, 114, 115, 116)
_DEATH_STATE_SET: frozenset[int] = frozenset(UNIT_DEATH_STATES)

# OpenSHC mobile & mounted siege unit runtime IDs (preserved verbatim in unit rows)
MOBILE_SIEGE_TYPES: frozenset[int] = frozenset({39, 40, 58, 59, 60, 77})
TOWER_ENGINE_TYPES: frozenset[int] = frozenset({41, 61})
ALL_SIEGE_UNIT_TYPES: frozenset[int] = MOBILE_SIEGE_TYPES | TOWER_ENGINE_TYPES


def iter_unit_rows(units_table: Any) -> Iterator[dict[str, Any]]:
    """Yield normalized living unit dicts from bridge `{columns, rows}` or list-of-dicts tables.

    Filters out dying/dead units (`dying`/`tot` truthy, `state` in 111..116, or `health <= 0`)
    while preserving every living unit type (including siege towers `58`, battering rams `59`,
    portable shields `60`, catapults `39`, trebuchets `40`, mangonels `41`, ballistas `61`,
    fire ballistas `77`, and all combat/civilian units).
    """
    death_states = _DEATH_STATE_SET
    if isinstance(units_table, Mapping) and "columns" in units_table and "rows" in units_table:
        cols = units_table.get("columns") or ()
        col_index = {name: i for i, name in enumerate(cols)}

        def _col(*names: str) -> int | None:
            for name in names:
                idx = col_index.get(name)
                if idx is not None:
                    return idx
            return None

        i_nr = _col("number", "nr")
        i_own = _col("owner", "besitzer", "herr")
        i_typ = _col("type", "typ", "art")
        i_x = _col("x")
        i_y = _col("y")
        if None in (i_own, i_typ, i_x, i_y):
            return
        i_hp = _col("health", "leben", "hp")
        i_st = _col("state", "zustand")
        i_dead = _col("dying", "tot")
        i_uid = _col("uid", "kennung")
        i_tk = _col("target_kind", "zielart")
        i_tu = _col("target_unit", "zieleinheit")
        i_tb = _col("target_building", "zielgebaeude")
        for idx, row in enumerate(units_table.get("rows") or ()):
            if i_dead is not None and row[i_dead]:
                continue
            st = row[i_st] if i_st is not None else None
            if st in death_states:
                continue
            hp = row[i_hp] if i_hp is not None else None
            if hp is not None and hp <= 0:
                continue
            if None in (row[i_own], row[i_typ], row[i_x], row[i_y]):
                continue
            raw_uid = row[i_uid] if i_uid is not None else None
            uid_val = int(raw_uid) if (raw_uid is not None and int(raw_uid) > 0) else None
            yield {
                "nr": int(row[i_nr]) if i_nr is not None else idx,
                "owner": int(row[i_own]),
                "type": int(row[i_typ]),
                "x": int(row[i_x]),
                "y": int(row[i_y]),
                "hp": int(hp) if hp is not None else None,
                "state": int(st) if st is not None else None,
                "uid": uid_val,
                "target_kind": int(row[i_tk])
                if i_tk is not None and row[i_tk] is not None
                else None,
                "target_unit": int(row[i_tu])
                if i_tu is not None and row[i_tu] is not None
                else None,
                "target_building": (
                    int(row[i_tb]) if i_tb is not None and row[i_tb] is not None else None
                ),
            }
        return

    if isinstance(units_table, list):
        for idx, row in enumerate(units_table):
            if not isinstance(row, Mapping):
                continue
            if row.get("dying") or row.get("tot"):
                continue
            st = row.get("state", row.get("zustand"))
            if st in death_states:
                continue
            hp = row.get("health", row.get("leben", row.get("hp")))
            if hp is not None and hp <= 0:
                continue
            owner = row.get("owner", row.get("besitzer"))
            utype = row.get("type", row.get("typ"))
            ux = row.get("x")
            uy = row.get("y")
            if None in (owner, utype, ux, uy):
                continue
            raw_uid = row.get("uid", row.get("kennung"))
            uid_val = int(raw_uid) if (raw_uid is not None and int(raw_uid) > 0) else None
            raw_tk = row.get("target_kind")
            if raw_tk is None:
                raw_tk = row.get("zielart")
            raw_tu = row.get("target_unit")
            if raw_tu is None:
                raw_tu = row.get("zieleinheit")
            raw_tb = row.get("target_building")
            if raw_tb is None:
                raw_tb = row.get("zielgebaeude")
            yield {
                "nr": int(row.get("nr", row.get("number", idx))),
                "owner": int(owner),
                "type": int(utype),
                "x": int(ux),
                "y": int(uy),
                "hp": int(hp) if hp is not None else None,
                "state": int(st) if st is not None else None,
                "uid": uid_val,
                "target_kind": int(raw_tk) if raw_tk is not None else None,
                "target_unit": int(raw_tu) if raw_tu is not None else None,
                "target_building": int(raw_tb) if raw_tb is not None else None,
            }


def iter_building_rows(buildings_table: Any) -> Iterator[dict[str, Any]]:
    """Yield normalized active building dicts from bridge `{columns, rows}` or list-of-dicts tables.

    Excludes destroyed buildings (`state == 3` or `hp < 0`) while preserving `nr`, `owner`,
    `type`, `x`, `y`, `hp`, `uid`, and `state`.
    """
    if (
        isinstance(buildings_table, Mapping)
        and "columns" in buildings_table
        and "rows" in buildings_table
    ):
        cols = buildings_table.get("columns") or ()
        col_index = {name: i for i, name in enumerate(cols)}

        def _col(*names: str) -> int | None:
            for name in names:
                idx = col_index.get(name)
                if idx is not None:
                    return idx
            return None

        i_nr = _col("number", "nr")
        i_own = _col("owner", "besitzer")
        i_typ = _col("type", "typ")
        i_x = _col("x")
        i_y = _col("y")
        if None in (i_nr, i_own, i_typ, i_x, i_y):
            return
        i_hp = _col("health", "leben", "hp")
        i_st = _col("state", "zustand")
        i_uid = _col("uid")
        for row in buildings_table.get("rows") or ():
            if i_st is not None and row[i_st] == 3:
                continue
            hp = row[i_hp] if i_hp is not None else None
            if hp is not None and hp < 0:
                continue
            if None in (row[i_nr], row[i_own], row[i_typ], row[i_x], row[i_y]):
                continue
            raw_uid = row[i_uid] if i_uid is not None else None
            yield {
                "nr": int(row[i_nr]),
                "owner": int(row[i_own]),
                "type": int(row[i_typ]),
                "x": int(row[i_x]),
                "y": int(row[i_y]),
                "hp": int(hp) if hp is not None else 0,
                "uid": int(raw_uid) if raw_uid is not None else 0,
                "state": int(row[i_st]) if i_st is not None and row[i_st] is not None else None,
            }
        return

    if isinstance(buildings_table, list):
        for row in buildings_table:
            if not isinstance(row, Mapping):
                continue
            st = row.get("state", row.get("zustand"))
            if st == 3:
                continue
            hp = row.get("health", row.get("leben", row.get("hp")))
            if hp is not None and hp < 0:
                continue
            nr = row.get("nr", row.get("number"))
            owner = row.get("owner", row.get("besitzer"))
            btype = row.get("type", row.get("typ"))
            bx = row.get("x")
            by = row.get("y")
            if None in (nr, owner, btype, bx, by):
                continue
            raw_uid = row.get("uid", 0)
            yield {
                "nr": int(nr),
                "owner": int(owner),
                "type": int(btype),
                "x": int(bx),
                "y": int(by),
                "hp": int(hp) if hp is not None else 0,
                "uid": int(raw_uid) if raw_uid is not None else 0,
                "state": int(st) if st is not None else None,
            }


def extract_siege_unit_rows(
    units_table: Any,
    owner: int | None = None,
    *,
    siege_types: frozenset[int] = ALL_SIEGE_UNIT_TYPES,
) -> list[dict[str, Any]]:
    """Return normalized living siege unit rows (including type `58` & `60`), optionally scoped to `owner`."""
    rows: list[dict[str, Any]] = []
    for unit in iter_unit_rows(units_table):
        if owner is not None and unit["owner"] != owner:
            continue
        if unit["type"] in siege_types:
            rows.append(unit)
    return rows
