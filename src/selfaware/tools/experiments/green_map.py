# -*- coding: utf-8 -*-
"""Step 1 of the food test (#367): a map that is only green land. Daniel 29.11.2026 18:59 "du machst einfach eine karte die nur
grünes land hat"; plan sheet SAI_2026-11-29_plan-nahrung.html accepted 19:08 ("Alles passt").

Read in the original (shc-lexicon/data/research/funktionswissen/eingang):
- the editor's grass button (M_MAPPER_GRASS) sends GCT_SET_TERRAIN = command 21 (ClickSetTerrain 0x004813C0, Nr 21 in
  data/research/befehlstabelle.txt) with x, y, brush, Logic1 = 0, Logic2 = 0x10 (rest_048.txt, handler 0x00443A30);
- setTerrain 0x00512940 paints DAT_TerrainDefinedData.BrushSizeArray[brush] tiles; read in the running game 29.11.2026:
  [0, 1, 5, 13, 25, 41, 85, 145] at 0x00B48FF4 -> brush 7 = 145 tiles (diamond radius 8 if the shape is a diamond: 2*8*8+2*8+1);
- ClickSetTerrain only paints when the centre tile is valid (byte 0x021AEC98 + y*400 + x != 0);
- farms need every tile fertile and enough grass (checkBuildingCanBePlacedHere 0x005037B0): Logic2 bit 0x10 or 0x80 counts as
  grass, 0x01 as scrub;
- the castle builder play test switches food consumption off only on MT_SIEGE maps (processFoodConsumption 0x00458AD0,
  spiel_115.txt:688-691); this map is MT_JUST_BUILD (type button 1), so people eat as in a normal game.

Run: new 400x400 editor map (type "just build"), count green tiles (expect ~0 on sand: the negative run of the counter), paint a
grid of brush-7 strokes every 8 tiles, count again, fill each tile still not green with a brush-1 stroke, count a last time.
Pass only if every valid, unblocked tile is green. Nothing is built, the map is not played; it stays open in the editor.

Call (game in any state): SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.green_map <folder>
"""

import io
import json
import os
import shutil
import sys
import time

from selfaware.game.ucp import shc
from selfaware.tools.experiments import wall_rows_castle_builder as W

SP = 1
SET_TERRAIN = 21
GRASS = 0x10
BRUSH_BIG, BRUSH_ONE = 7, 1
STEP = 8
SIZE = 400


def rows():
    """Per row y the valid x range: ROW_TABLE + y*12 = (first x, number of the first tile); the row length is the difference to the
    next row's first tile (read 29.11.2026: 400x400 map = 80,400 tiles, row 0 x 199..200, row 199 x 0..399)."""
    r = shc.lesen([(W.ROW_TABLE, 3 * SIZE)])[W.ROW_TABLE]
    return valid_ranges([(W.s32(r[3 * y]), W.s32(r[3 * y + 1])) for y in range(SIZE)])


def valid_ranges(first):
    """first[y] = (first x, first tile number). The last row has no successor; the map is symmetric (row 0 and row 399 both
    hold 2 tiles, measured 29.11.2026), so it takes the length of row 0."""
    n = len(first)
    out = {}
    for y in range(n):
        length = first[y + 1][1] - first[y][1] if y + 1 < n else first[1][1] - first[0][1]
        out[y] = range(first[y][0], first[y][0] + length)
    return out


def survey(valid_rows, folder, tag):
    """The logik command gruenland (reads LogicLayer and Logic2Layer in the game) over the whole map, parsed only on valid tiles:
    G green (Logic2 0x10/0x80), s scrub, # blocked, x infertile, . other."""
    size0 = os.path.getsize(W.B.LOG)
    shc.senden(
        [{"player": SP, "gruenland": {"x0": 0, "y0": 0, "x1": SIZE - 1, "y1": SIZE - 1}}], 0.5
    )
    for _ in range(120):
        with io.open(W.B.LOG, encoding="utf-8", errors="replace") as f:
            f.seek(size0)
            if "GRUENLAND" in f.read():
                break
        time.sleep(0.5)
    target = os.path.join(folder, "gruenland_%s.txt" % tag)
    shutil.copy(os.path.join(W.B.ABZUG, "gruenland.txt"), target)
    lines = io.open(target, encoding="utf-8").read().splitlines()[1:]
    counts = {"valid": 0, "G": 0, "s": 0, "#": 0, "x": 0, ".": 0}
    missing = []
    for y, xs in valid_rows.items():
        for x in xs:
            c = lines[y][x]
            counts["valid"] += 1
            counts[c] = counts.get(c, 0) + 1
            if c != "G" and c != "#":
                missing.append((x, y))
    counts["not_green"] = len(missing)
    return counts, missing


def paint(points, brush, note, batch=50):
    sent = 0
    for i in range(0, len(points), batch):
        part = points[i : i + batch]
        shc.senden(
            [
                {"player": SP, "spielbefehl": {"nr": SET_TERRAIN, "werte": [x, y, brush, 0, GRASS]}}
                for x, y in part
            ],
            0.5,
        )
        sent += len(part)
    note(step="painted", brush=brush, strokes=sent)


def main(folder):
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "green_map.jsonl")

    def note(**k):
        k["time"] = time.strftime("%H:%M:%S")
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    note(step="editor", result=shc.editor("4", "1"))
    r = shc.lesen([(W.GAME_MODE, 1), (W.MAP_TYPE, 1)])
    note(
        step="mode",
        game_mode_2=W.s32(r[W.GAME_MODE][0]),
        map_type=W.s32(r[W.MAP_TYPE][0]),
        expected_map_type=W.JUST_BUILD,
    )
    valid_rows = rows()
    counts, missing = survey(valid_rows, folder, "before")
    note(
        step="before",
        expected="G = 0 on a new sand map (measured 22.11.2026 on the sandbox map)",
        **counts,
    )
    centres = [
        (x, y)
        for y in range(STEP // 2, SIZE, STEP)
        for x in range(STEP // 2, SIZE, STEP)
        if x in valid_rows[y]
    ]
    paint(centres, BRUSH_BIG, note)
    time.sleep(2.0)
    counts, missing = survey(valid_rows, folder, "after_grid")
    note(step="after_grid", **counts, first_missing=missing[:20])
    if missing:
        paint(missing, BRUSH_ONE, note)
        time.sleep(2.0)
        counts, missing = survey(valid_rows, folder, "after_fill")
        note(step="after_fill", **counts, first_missing=missing[:20])
    ok = counts["not_green"] == 0 and counts["G"] > 0
    note(step="result", ok=ok, **counts)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
