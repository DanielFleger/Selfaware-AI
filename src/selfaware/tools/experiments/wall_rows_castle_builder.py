# -*- coding: utf-8 -*-
"""Wall rows of 50 in castle builder mode (#367). Daniel 29.11.2026 15:28: "wenn du die kosten spielen willst warum dann nicht
einfach eine burgenbau karte da hast du auch dein kosten?"; 15:31 "Ja, so vorbereiten". Repeats wall_rows_50 cleanly: no economy
save (no workers), no wood wall (not a player wall, Daniel 15:27), only big wall, crenel beside it and stair beside it.

Read in the original (data/research/funktionswissen/eingang):
- main menu button 3 "castle builder" sets gameMode_2 = GM_BUILDERUnk (0x004251A0, rest_048.txt:153-158);
- wall costs are skipped only for solitaryAllBuildingsAreFree (cheat key K) or GM_EDITOR, GM_SIEGE_THAT counts differently
  (0x0041C190 spiel_053.txt:1013-1020, 0x00457E80 spiel_115.txt:8-10) -> castle builder pays like a normal game;
- cost = (low + 2*high + partialStoneCounter) / 4 stone, rest & 3 stays in partialStoneCounter (spiel_053.txt:1026-1031);
- eraser: stoneGainedFraction += 2*percent/100 quarters per tile, halved below height 61 (giveBackResourceForDestroyedBuilding).
Expectation per row of 50 high tiles: 25 stone to build, 25 stone back on erase (100 quarters), unless the store is full.

Two modes:
  check  - reads only (mode, player, keep, stockpile, market, stone, gold, remainder fields); changes nothing.
  run    - buys stone if needed (command 38, 5 pieces each), builds the three rows, erases them tile by tile and reads after
           every tile. Nothing is saved.

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.wall_rows_castle_builder check|run <folder> [player]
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
GAME_MODE = 0x01FE7D78            # DAT_GameCore.gameMode_2 (logik writes 3 there for a skirmish)
EDITOR, SIEGE_THAT = 1, 6         # Game::GameMode values used by 0x0041C190 (editor books no cost, siege that counts high tiles)
ROW_TABLE = 0x023372F8            # per row y: first x, number of the first tile (12 bytes, welt.rs ZEILEN)
STONE, GOLD = 4, 15
KEEPS = (40, 41, 42, 43, 44, 45)
STOCKPILE, MARKET = 10, 26        # building types from the lagebild (gebaeude.txt; arbeitsgang_auswerten.NAMEN)
LENGTH = 50
ROWS = [(25, "big wall", 0), (26, "crenel beside big wall", +1), (27, "stair beside big wall", -1)]   # mapper, name, y offset
HIGH_QUARTERS_PER_TILE = 2


def s32(w):
    return struct.unpack("<i", struct.pack("<I", w))[0]


def player_fields(sp):
    pd = 0x0115BDF8 + sp * 0x39F4
    stock = pd + 0x4D0
    return {"stone": stock + STONE * 4, "gold": stock + GOLD * 4, "partial_stone": pd + 0x2150, "refund_frac": pd + 0x2218}


def values(sp):
    f = player_fields(sp)
    r = shc.lesen([(a, 1) for a in f.values()])
    out = {k: s32(r[a][0]) for k, a in f.items()}
    out["refund_frac_stone"] = out.pop("refund_frac") & 0xFFFF   # stoneGainedFraction is a short, wood follows at +2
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


def mode_problem(game_mode, keep_found):
    """Why the run must not start, or None. Editor books no cost, siege that counts differently; without a keep the player is wrong."""
    if game_mode == EDITOR:
        return "gameMode_2 = 1 (Editor): Bauen kostet dort nichts"
    if game_mode == SIEGE_THAT:
        return "gameMode_2 = 6 (Siege That): Mauerkosten werden dort anders gezaehlt"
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
    shc.senden([{"player": sp, "platzkarte": {"spieler": sp, "mapper": 25, "groesse": 1,
                                              "x0": cx - radius, "y0": cy - radius, "x1": cx + radius, "y1": cy + radius}}], 0.5)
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
    mode = s32(shc.lesen([(GAME_MODE, 1)])[GAME_MODE][0])
    own = [g for g in buildings(sp) if g.get("besitzer") == sp]
    keep = next((g for g in own if g["typ"] in KEEPS), None)
    return {"game_mode_2": mode, "player": sp, "keep": keep, "stockpiles": [g["nr"] for g in own if g["typ"] == STOCKPILE],
            "markets": [g["nr"] for g in own if g["typ"] == MARKET], "stone_needed": stone_needed(), **values(sp)}


def main(mode, folder, sp="1"):
    sp = int(sp)
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "rows.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    shc.senden([{"pause": True}], 2.0)
    s = survey(sp)
    problem = mode_problem(s["game_mode_2"], s["keep"] is not None)
    note(step="survey", problem=problem, **s)
    if mode == "check" or problem:
        return 0 if mode == "check" and not problem else 1
    for _ in range(40):                                   # buy until the need is covered, 5 pieces per command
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
        note(step="build", type=name, mapper=mapper, at=(x0, y + dy), before=before, after=values(sp),
             expected_stone=LENGTH * HIGH_QUARTERS_PER_TILE // 4)
        built.append((mapper, name, y + dy))
    for mapper, name, yy in reversed(built):
        before = values(sp)
        per_tile = []
        for i in range(LENGTH):
            command(sp, 41, [tile(x0 + i, yy), 100])
            run_ticks(1)
            per_tile.append((i + 1, values(sp)))
        run_ticks(10)
        note(step="erase", type=name, mapper=mapper, at=(x0, yy), before=before, after=values(sp), per_tile=per_tile)
    note(step="end", **survey(sp))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
