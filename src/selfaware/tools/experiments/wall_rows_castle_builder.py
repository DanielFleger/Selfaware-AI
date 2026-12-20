# -*- coding: utf-8 -*-
"""Wall rows of 50 in castle builder mode (#367). Daniel 29.11.2026 15:28: "wenn du die kosten spielen willst warum dann nicht
einfach eine burgenbau karte da hast du auch dein kosten?"; 15:31 "Ja, so vorbereiten". Repeats wall_rows_50 cleanly: no economy
save (no workers), no wood wall (not a player wall, Daniel 15:27), only big wall, crenel beside it and stair beside it.

Read in the original (shc-lexicon/data/research/funktionswissen/eingang):
- main menu button 3 "castle builder" sets gameMode_2 = GM_BUILDERUnk (0x004251A0, rest_048.txt:153-158);
- wall costs are skipped only for solitaryAllBuildingsAreFree (cheat key K) or GM_EDITOR, GM_SIEGE_THAT counts differently
  (0x0041C190 spiel_053.txt:1013-1020, 0x00457E80 spiel_115.txt:8-10) -> castle builder pays like a normal game;
- cost = (low + 2*high + partialStoneCounter) / 4 stone, rest & 3 stays in partialStoneCounter (spiel_053.txt:1026-1031);
- eraser: stoneGainedFraction += 2*percent/100 quarters per tile, halved below height 61 (giveBackResourceForDestroyedBuilding).
Expectation per row of 50 high tiles: 25 stone to build, 25 stone back on erase (100 quarters), unless the store is full.

Own map instead of a shipped one (Daniel 15:38 "warum kannst du nicht einfach eine burgenbaukarte erstellen", 15:39 "Ja, so
einbauen"). Read in the original:
- map editor button 0x1F "play test" (0x00443070, rest_049.txt:831-1018) needs only field115_0x1d98 != 0 ("a map is open",
  set by the map size button 0x0042F940), saves auto_backup_map.map, sets currentPlayerSlotID = 1, gameMode_2 = GM_BUILDERUnk,
  copies SEC_StartingResources into mapAndTime.startGoods and switches to the build menu (= the game runs);
- new map type button 1 = MT_JUST_BUILD (0x0042F2B0); our shc.editor used 3 (multiplayer map); MT_SIEGE = 0 is the default and
  changes castle builder rules (no food use, popularity 10000), so the type is set explicitly;
- start goods reach the stockpile through UpdateStockpile (0x00412360, spiel_041.txt): one piece every 4 ticks from
  PlayerData.startResources into currentResources and the building, only while the stockpile has room. It writes the counters
  directly, NOT through processResourceGain - the goods ledger does not see it (finding for #367).
Addresses (OpenSHC reference, checked: GameCore+0x68 = 0x01FE7D78 is the gameMode_2 the logik already writes):
MapPropertiesState 0x01653858: SEC_StartingResources +0x88, SEC_U3_MapType2_1 +0x13538; GameCore 0x01FE7D10:
solitaryAllBuildingsAreFree +0xFC; PlayerData: startResources +0x46C, currentResources +0x4D0.

Three modes:
  prepare - new empty map (400x400, type "just build"), keep (mapper 61, 7x7) and stockpile (mapper 51, 3x3) for player 1,
            start stone in the map properties, then "play test". An existing auto_backup_map.map is moved aside first.
  check   - reads only (mode, map type, cheat flag, player, keep, stockpile, market, stone, start stone left, remainder fields).
  run     - buys stone only if still needed (command 38, 5 pieces each), builds the three rows, erases them tile by tile and
            reads after every tile. Nothing is saved.

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.wall_rows_castle_builder prepare|check|run <folder> [player]
"""

import io
import json
import os
import shutil
import struct
import sys
import time

from selfaware.game.ucp import befehl as B
from selfaware.game.ucp import shc

B.PARTNER = True
GAME_MODE = 0x01FE7D78  # DAT_GameCore.gameMode_2 (logik writes 3 there for a skirmish)
ALL_FREE = 0x01FE7D10 + 0xFC  # DAT_GameCore.solitaryAllBuildingsAreFree (cheat key K)
MAP_PROPS = 0x01653858  # DAT_MapPropertiesState
START_GOODS = MAP_PROPS + 0x88  # SEC_StartingResources[25]
MAP_TYPE = MAP_PROPS + 0x13538  # SEC_U3_MapType2_1: 0 siege, 1 invasion, 2 economic, 3 just build
EDITOR, BUILDER, SIEGE_THAT = (
    1,
    2,
    6,
)  # GameMode2 (OpenSHC GameMode2.hpp); 0x0041C190: editor books no cost, siege that differs
JUST_BUILD = 3
KEEP_AT, KEEP_MAPPER, KEEP_SIZE = (180, 180), 61, 7  # as in bergfried_messen (sandbox 24.11.)
PILE_AT, PILE_MAPPER, PILE_SIZE = (
    (180, 190),
    52,
    3,
)  # M_MAPPER_STORES (OpenSHC MappersEnum); 51 was WOODSMAN - corrected 17:00, the keep brings its own 4-part stockpile anyway
START_STONE = 100  # need 75 (stone_needed) plus margin; the stockpile takes what fits
ROW_TABLE = 0x023372F8  # per row y: first x, number of the first tile (12 bytes, welt.rs ZEILEN)
STONE, GOLD = 4, 15
KEEPS = (40, 41, 42, 43, 44, 45)
STOCKPILE, MARKET = (
    10,
    26,
)  # building types from the lagebild (gebaeude.txt; arbeitsgang_auswerten.NAMEN)
LENGTH = 50
ROWS = [
    (25, "big wall", 0),
    (26, "crenel beside big wall", +1),
    (27, "stair beside big wall", -1),
]  # mapper, name, y offset
HIGH_QUARTERS_PER_TILE = 2


def s32(w):
    return struct.unpack("<i", struct.pack("<I", w))[0]


def player_fields(sp):
    pd = 0x0115BDF8 + sp * 0x39F4
    stock = pd + 0x4D0
    return {
        "stone": stock + STONE * 4,
        "gold": stock + GOLD * 4,
        "start_stone_left": pd + 0x46C + STONE * 4,
        "partial_stone": pd + 0x2150,
        "refund_frac": pd + 0x2218,
    }


def values(sp):
    f = player_fields(sp)
    r = shc.lesen([(a, 1) for a in f.values()])
    out = {k: s32(r[a][0]) for k, a in f.items()}
    out["refund_frac_stone"] = (
        out.pop("refund_frac") & 0xFFFF
    )  # stoneGainedFraction is a short, wood follows at +2
    return out


def stone_needed(rows=ROWS, length=LENGTH):
    """Stone for all rows by the original formula (all three mappers are high tiles in placeWalls)."""
    return len(rows) * length * HIGH_QUARTERS_PER_TILE // 4


def find_strip(spots, length=LENGTH, offsets=(-1, 0, 1)):
    """First (x0, y) where `length` free tiles lie in a row on y and on every y + offset (stair row, wall row, crenel row)."""
    free = set(spots)
    for y in sorted({y for _, y in free}):
        for x0 in sorted(x for x, yy in free if yy == y):
            if all((x0 + i, y + o) in free for o in offsets for i in range(length)):
                return x0, y
    return None


def mode_problem(game_mode, keep_found, all_free=0):
    """Why the run must not start, or None. Editor books no cost, siege that counts differently; without a keep the player is wrong."""
    if game_mode == EDITOR:
        return "gameMode_2 = 1 (Editor): Bauen kostet dort nichts"
    if game_mode == SIEGE_THAT:
        return "gameMode_2 = 6 (Siege That): Mauerkosten werden dort anders gezaehlt"
    if all_free:
        return "Cheat 'alle Gebaeude kostenlos' (Taste K) ist an"
    if not keep_found:
        return "keine Burg fuer diesen Spieler gefunden - falscher Spieler?"
    return None


def tick():
    return shc.zustand().get("tick")


def run_ticks(n):
    t0 = tick()
    shc.senden([{"pause": False}], 2.0)
    while tick() - t0 < n:
        time.sleep(0.3)
    shc.senden([{"pause": True}], 2.0)
    return tick()


def buildings(sp):
    shc.senden([{"player": sp, "lagebild": True}], 2.0, bis="LAGEBILD")
    z = io.open(os.path.join(B.ABZUG, "gebaeude.txt"), encoding="utf-8").read().splitlines()
    head = z[0].split()
    return [dict(zip(head, map(int, r.split()), strict=False)) for r in z[1:] if r.strip()]


def tile(x, y):
    r = shc.lesen([(ROW_TABLE + y * 12, 2)])[ROW_TABLE + y * 12]
    return s32(r[1]) + x - s32(r[0])


def free_wall_tiles(sp, cx, cy, folder, radius=40):
    """The game checks every tile itself (logik command platzkarte, mapper 25)."""
    target = os.path.join(folder, "platzkarte_mapper_25.txt")
    size0 = os.path.getsize(B.LOG)
    shc.senden(
        [
            {
                "player": sp,
                "platzkarte": {
                    "spieler": sp,
                    "mapper": 25,
                    "groesse": 1,
                    "x0": cx - radius,
                    "y0": cy - radius,
                    "x1": cx + radius,
                    "y1": cy + radius,
                },
            }
        ],
        0.5,
    )
    for _ in range(300):
        with io.open(B.LOG, encoding="utf-8", errors="replace") as f:
            f.seek(size0)
            if "PLATZKARTE" in f.read():
                break
        time.sleep(1.0)
    shutil.copy(os.path.join(B.ABZUG, "platzkarte.txt"), target)
    z = io.open(target, encoding="utf-8").read().splitlines()
    head = dict(t.split("=") for t in z[0].split())
    x0, y0 = int(head["x0"]), int(head["y0"])
    return [(x0 + i, y0 + j) for j, row in enumerate(z[1:]) for i, c in enumerate(row) if c == "+"]


def command(sp, nr, vals):
    shc.senden([{"player": sp, "spielbefehl": {"nr": nr, "werte": vals}}], 1.0)


def survey(sp):
    r = shc.lesen([(GAME_MODE, 1), (ALL_FREE, 1), (MAP_TYPE, 1)])
    own = [g for g in buildings(sp) if g.get("besitzer") == sp]
    keep = next((g for g in own if g["typ"] in KEEPS), None)
    return {
        "game_mode_2": s32(r[GAME_MODE][0]),
        "all_free": s32(r[ALL_FREE][0]),
        "map_type": s32(r[MAP_TYPE][0]),
        "player": sp,
        "keep": keep,
        "own_types": sorted({g["typ"] for g in own}),
        "stockpiles": [g["nr"] for g in own if g["typ"] == STOCKPILE],
        "markets": [g["nr"] for g in own if g["typ"] == MARKET],
        "stone_needed": stone_needed(),
        **values(sp),
    }


# Measured 29.11.2026 15:50: the play test wrote Documents\Stronghold Crusader\Maps\auto_backup_map.map (created 15:50:11), not
# the game folder's maps\ - both places are checked.
AUTO_MAPS = [
    os.path.join(
        os.path.expanduser("~"), "Documents", "Stronghold Crusader", "Maps", "auto_backup_map.map"
    ),
    os.path.join(B.SPIEL, "maps", "auto_backup_map.map"),
]


def move_aside_auto_map(folder):
    """The play test writes auto_backup_map.map; an existing one goes into the run folder first (nothing is deleted)."""
    moved = []
    for i, src in enumerate(AUTO_MAPS):
        if os.path.exists(src):
            dst = os.path.join(folder, "auto_backup_map.vorher%d.map" % i)
            shutil.move(src, dst)
            moved.append(dst)
    return moved or None


def keep_test_map(folder):
    """Copy of the map the play test just wrote - the test map itself, as evidence and for reuse."""
    for src in AUTO_MAPS:
        if os.path.exists(src):
            dst = os.path.join(folder, "testkarte_burgenbau.map")
            shutil.copy2(src, dst)
            return dst
    return None


def prepare(sp, folder, note):
    """Own castle builder map: editor (type just build), keep + stockpile, start stone, play test."""
    note(step="auto_map_moved", to=move_aside_auto_map(folder))
    note(step="editor", result=shc.editor("4", "1"))
    shc.senden([{"pause": True}], 2.0)
    shc.senden([{"poke": START_GOODS + STONE * 4, "wert": START_STONE}], 1.0)
    for at, mapper, size, name in (
        (KEEP_AT, KEEP_MAPPER, KEEP_SIZE, "keep"),
        (PILE_AT, PILE_MAPPER, PILE_SIZE, "stockpile"),
    ):
        shc.senden(
            [
                {
                    "setzeGebaeude": {
                        "spieler": sp,
                        "x": at[0],
                        "y": at[1],
                        "mapper": mapper,
                        "groesse": size,
                    }
                }
            ],
            2.0,
            bis="SETZE GEBAEUDE",
        )
        note(step="placed", what=name, at=at, mapper=mapper)
    r = shc.lesen([(START_GOODS + STONE * 4, 1), (MAP_TYPE, 1), (GAME_MODE, 1)])
    note(
        step="editor_ready",
        start_stone=s32(r[START_GOODS + STONE * 4][0]),
        map_type=s32(r[MAP_TYPE][0]),
        game_mode_2=s32(r[GAME_MODE][0]),
        own_types=sorted({g["typ"] for g in buildings(sp) if g.get("besitzer") == sp}),
    )
    before = shc.zustand().get("ansicht")
    shc.senden([{"knopf": "MapEditorProperties_MainButtons", "nr": 0x1F}], 3.0)
    view = shc.warte_ansicht(lambda v: v != before, frist=30.0)["ansicht"]
    note(step="play_test", view_before=before, view_after=view, test_map=keep_test_map(folder))
    kern = os.environ.get(
        "SAI_KERN"
    )  # Kern 179: load the core before the first start goods arrive (they count from here)
    if kern:
        shc.senden([{"pause": True}], 2.0)
        answer = shc.senden([{"kern": {"laden": kern}}], 3.0, bis="KERN")
        note(
            step="kern_loaded",
            kern=kern,
            answer=[z for z in answer if "KERN" in z][-3:],
            at=values(sp),
        )
    trickle = []
    for _ in range(8):  # start stone arrives one piece per 4 ticks
        run_ticks(50)
        trickle.append((tick(), values(sp)))
    note(step="start_goods", trickle=trickle)


def main(mode, folder, sp="1"):
    sp = int(sp)
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "rows.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    if mode == "prepare":
        prepare(sp, folder, note)
    shc.senden([{"pause": True}], 2.0)
    s = survey(sp)
    problem = mode_problem(s["game_mode_2"], s["keep"] is not None, s["all_free"])
    note(step="survey", problem=problem, **s)
    if mode != "run" or problem:
        return 1 if problem else 0
    for _ in range(40):  # buy until the need is covered, 5 pieces per command
        if values(sp)["stone"] >= s["stone_needed"]:
            break
        before = values(sp)["stone"]
        command(sp, 38, [0, STONE])
        run_ticks(2)
        if values(sp)["stone"] <= before:
            note(step="buy_failed", before=before, after=values(sp))
            return 1
    note(step="stock_ready", **values(sp))
    keep = s["keep"]
    strip = find_strip(free_wall_tiles(sp, keep["x"], keep["y"] + 30, folder))
    note(step="strip", strip=strip)
    if strip is None:
        return 1
    x0, y = strip
    built = []
    for mapper, name, dy in ROWS:
        before = values(sp)
        command(sp, 25, [x0, y + dy, x0 + LENGTH - 1, y + dy, mapper, LENGTH])
        run_ticks(15)
        note(
            step="build",
            type=name,
            mapper=mapper,
            at=(x0, y + dy),
            before=before,
            after=values(sp),
            expected_stone=LENGTH * HIGH_QUARTERS_PER_TILE // 4,
        )
        built.append((mapper, name, y + dy))
    for mapper, name, yy in reversed(built):
        before = values(sp)
        per_tile = []
        for i in range(LENGTH):
            command(sp, 41, [tile(x0 + i, yy), 100])
            run_ticks(1)
            per_tile.append((i + 1, values(sp)))
        run_ticks(10)
        note(
            step="erase",
            type=name,
            mapper=mapper,
            at=(x0, yy),
            before=before,
            after=values(sp),
            per_tile=per_tile,
        )
    note(step="end", **survey(sp))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
