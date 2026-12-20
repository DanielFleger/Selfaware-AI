# -*- coding: utf-8 -*-
"""Proof: what command 41 (eraser) gives back, and whether it looks at the tile at all (#367).
Daniel 29.11.2026 16:22: "mache lieber ein beweis der eindeutig ist wie gesagt steelman".

Original (shc-lexicon/data/research/funktionswissen/eingang):
- ClickDestroy 0x004826C0 (spiel_055.txt:989): percent is a signed byte; -1 = moat branch (no refund); otherwise halved when
  HeightLayer - DefaultHeightLayer < 61, then giveBackResourceForDestroyedBuilding(-1, player, percent). No look at the tile.
- giveBackResourceForDestroyedBuilding 0x00421D70 (spiel_054.txt:907): stoneGainedFraction += (2 * percent) // 100 quarters,
  whole stones go through processResourceGain, the rest (0..3) stays.
- The human eraser (BuildMenu_DeleteAction 0x004387D0, rest_021.txt:920-955) sends 41 only after
  evaluateBuildingPlacementAtCursor found something erasable, and always with percent 50 (-1 for a moat).

Every expectation is fixed below BEFORE the run (EXPECT); the run only compares. Each step changes exactly one thing and reads
"quarters" = 4 * stone + stoneGainedFraction before and after, so carry-over and rounding cannot hide anything. Idle steps
(no command) between the blocks show that nothing else brings stone (start goods are used up, no workers on the test map).
Tiles: their own layers are read at the exact tile number the command gets (height above ground, building layer).

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.eraser_proof <folder> [player]
"""

import io
import json
import os
import shutil
import sys

from selfaware.game.ucp import shc
from selfaware.tools.experiments import wall_rows_castle_builder as W

TMS = 0x01A93208  # DAT_TileMapState (OpenSHC Globals)
HEIGHT, GROUND = TMS + 0x0029FA30, TMS + 0x002B3440
BUILDING_LAYER = TMS + 0x002029B0  # short per tile
EMPTY_ROW, WALL_ROW, STAIR_ROW, X0 = (
    176,
    180,
    184,
    120,
)  # never built before (rows 170-172 were the wall study)


def refund_quarters(percent, height_above_ground):
    """The original arithmetic of ClickDestroy + giveBackResourceForDestroyedBuilding, in quarters of a stone."""
    if percent == -1:
        return 0  # moat branch
    if height_above_ground < 61:
        percent = int(percent / 2)  # C division truncates toward zero
    return int(2 * percent / 100)


# (step name, what, percent, tile kind) -> expected quarters; fixed before the run
EXPECT = [
    ("idle_1", "idle", None, None, 0),
    ("empty_p100_a", "erase", 100, "empty", 1),
    ("empty_p100_b", "erase", 100, "empty", 1),
    ("empty_p100_c", "erase", 100, "empty", 1),
    ("empty_p99", "erase", 99, "empty", 0),
    ("empty_p127", "erase", 127, "empty", 1),
    ("empty_p50", "erase", 50, "empty", 0),
    ("empty_moat", "erase", -1, "empty", 0),
    ("idle_2", "idle", None, None, 0),
    ("wall_p50_human", "erase", 50, "wall", 1),
    ("wall_p100", "erase", 100, "wall", 2),
    ("wall_p49", "erase", 49, "wall", 0),
    (
        "wall_again_p100",
        "erase",
        100,
        "erased_wall",
        None,
    ),  # depends on the height left behind - read, not predicted
    ("idle_3", "idle", None, None, 0),
]


def s32(w):
    return W.s32(w)


def byte_at(base, nr):
    adr = base + nr
    w = shc.lesen([(adr & ~3, 1)])[adr & ~3][0]
    return (w >> (8 * (adr & 3))) & 0xFF


def tile_state(nr):
    adr = BUILDING_LAYER + 2 * nr
    w = shc.lesen([(adr & ~3, 1)])[adr & ~3][0]
    return {
        "height": byte_at(HEIGHT, nr) - byte_at(GROUND, nr),
        "building": (w >> (8 * (adr & 3))) & 0xFFFF,
    }


def quarters(sp):
    v = W.values(sp)
    return 4 * v["stone"] + v["refund_frac_stone"], v


def main(folder, sp="1"):
    sp = int(sp)
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "proof.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    shc.senden([{"pause": True}], 2.0)
    s = W.survey(sp)
    problem = W.mode_problem(s["game_mode_2"], s["keep"] is not None, s["all_free"])
    note(step="survey", problem=problem, expect=EXPECT, **s)
    if problem or s["start_stone_left"] != 0:
        return 1
    # three single wall tiles (one per wall test) and their height before anything is erased
    walls = []
    for i in range(3):
        x, y = X0 + 4 * i, WALL_ROW
        q0, _ = quarters(sp)
        W.command(sp, 25, [x, y, x, y, 25, 1])
        W.run_ticks(5)
        q1, _ = quarters(sp)
        walls.append((x, y))
        note(
            step="build_wall_tile", at=(x, y), cost_quarters=q0 - q1, tile=tile_state(W.tile(x, y))
        )
    empties = iter([(X0 + 2 * i, EMPTY_ROW) for i in range(10)])
    wall_for = {
        "wall_p50_human": walls[0],
        "wall_p100": walls[1],
        "wall_p49": walls[2],
        "wall_again_p100": walls[1],
    }
    ok = True
    for name, what, percent, kind, expected in EXPECT:
        q0, v0 = quarters(sp)
        if what == "idle":
            W.run_ticks(8)
            q1, v1 = quarters(sp)
            got = q1 - q0
            note(step=name, expected=expected, got=got, match=got == expected, before=v0, after=v1)
            ok &= got == expected
            continue
        x, y = wall_for[name] if kind in ("wall", "erased_wall") else next(empties)
        nr = W.tile(x, y)
        before = tile_state(nr)
        if kind == "empty" and (before["height"] != 0 or before["building"] != 0):
            note(step=name, problem="tile not empty", tile=before)
            return 1
        W.command(sp, 41, [nr, percent])
        W.run_ticks(4)
        q1, v1 = quarters(sp)
        after = tile_state(nr)
        got = q1 - q0
        predicted = refund_quarters(percent, before["height"]) if expected is None else expected
        low_wall = (
            kind == "wall" and before["height"] < 61
        )  # steelman f: a single wall tile may stand lower than a row
        if low_wall:
            predicted = refund_quarters(percent, before["height"])
        note(
            step=name,
            at=(x, y),
            tile_nr=nr,
            percent=percent,
            tile_before=before,
            tile_after=after,
            expected=predicted,
            low_wall_formula_used=low_wall,
            formula=refund_quarters(percent, before["height"]),
            got=got,
            match=got == predicted,
            before=v0,
            after=v1,
        )
        ok &= got == predicted
    # stairs: how many does a row of 10 really place, how high, what does it cost
    q0, _ = quarters(sp)
    W.command(sp, 25, [X0, STAIR_ROW, X0 + 9, STAIR_ROW, 27, 10])
    W.run_ticks(15)
    q1, _ = quarters(sp)
    note(
        step="stairs",
        cost_quarters=q0 - q1,
        tiles=[tile_state(W.tile(X0 + i, STAIR_ROW)) for i in range(10)],
    )
    note(step="end", all_match=ok, **W.values(sp))
    # Kern 179: the core writes its ledger every 100 ticks - let it write once more, then keep a copy next to the proof
    W.run_ticks(110)
    goods = os.path.join(W.B.SPIEL, "ucp", "villagestudio", "kern_goods.txt")
    if os.path.exists(goods):
        shutil.copy2(goods, os.path.join(folder, "kern_goods.txt"))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
