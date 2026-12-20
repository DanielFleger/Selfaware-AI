# -*- coding: utf-8 -*-
"""Lauf 4 (#367): the hidden "Siege That" mode. Daniel 29.11.2026 17:10 "Ja, Lauf 4", 17:13 "Ja, einbauen".

Original (shc-lexicon/data/research/funktionswissen/eingang): MenuItemActionHandler_UnusedCreateSiege_SiegeThat 0x004437E0 (rest_068.txt),
Nr 6 = gameMode_2 = GM_SIEGE_THAT (6), player 1, then the editor's "to main" button. In this mode:
- CommandSpawnEntity (command 69) with ET_BRAZIER (14) takes the brazier's gold cost via processResourceLoss (spiel_001.txt)
  -> the ledger should book out_spawn_entity on gold;
- giveBackResourceForDestroyedBuilding(-1, ...) does NOT pay into the store but adds 1 to startResources[4] (spiel_054.txt)
  -> stone in the store stays, startResources[4] rises by 1 per eraser click (expectation; the ledger's start goods only
  count drops, so this is invisible to it - a finding if confirmed);
- wall cost: the high tiles count in stone (0x0041C190 wallPlacementCost = highCount) - where it is taken from is read here.
PlaceUnit (Siege That unit placing) is a mouse action on the clicked tile and is NOT driven here.

Call (game in the main menu): SHC_INSTANZ=team-liga SAI_KERN=samurai_kern_179.dll PYTHONPATH=src
      python -m selfaware.tools.experiments.siege_that_probe <folder>
"""

import io
import json
import os
import shutil
import sys

from selfaware.game.ucp import shc
from selfaware.tools.experiments import wall_rows_castle_builder as W

SP = 1
PD = 0x0115BDF8 + SP * 0x39F4
GOLD_NOW, STONE_NOW, STONE_LEFT, GOLD_LEFT = (
    PD + 0x4D0 + 15 * 4,
    PD + 0x4D0 + 4 * 4,
    PD + 0x46C + 4 * 4,
    PD + 0x46C + 15 * 4,
)
BRAZIER_AT, WALL_AT = (200, 200), (210, 200)


def read():
    addrs = {
        "gold": GOLD_NOW,
        "stone": STONE_NOW,
        "start_stone": STONE_LEFT,
        "start_gold": GOLD_LEFT,
        "partial_stone": PD + 0x2150,
        "game_mode_2": W.GAME_MODE,
    }
    r = shc.lesen([(a, 1) for a in addrs.values()])
    return {k: W.s32(r[a][0]) for k, a in addrs.items()}


def main(folder):
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "siege_that.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    note(step="editor", result=shc.editor("4", "1"))
    shc.senden([{"pause": True}], 2.0)
    shc.senden(
        [
            {
                "setzeGebaeude": {
                    "spieler": SP,
                    "x": W.KEEP_AT[0],
                    "y": W.KEEP_AT[1],
                    "mapper": W.KEEP_MAPPER,
                    "groesse": W.KEEP_SIZE,
                }
            }
        ],
        2.0,
        bis="SETZE GEBAEUDE",
    )
    before = shc.zustand().get("ansicht")
    note(step="before_button", view=before, **read())
    shc.senden([{"knopf": "UnusedCreateSiege_SiegeThat", "nr": 6}], 3.0)
    try:
        view = shc.warte_ansicht(lambda v: v != before, frist=30.0)["ansicht"]
    except Exception as e:  # the view may stay - the mode value decides
        view = "unchanged: %s" % e
    state = read()
    note(step="after_button", view=view, expected_game_mode_2=W.SIEGE_THAT, **state)
    if state["game_mode_2"] != W.SIEGE_THAT:
        return 1
    core_dll = os.environ.get("SAI_KERN")
    if core_dll:
        answer = shc.senden([{"kern": {"laden": core_dll}}], 3.0, bis="KERN")
        note(step="kern_loaded", answer=[z for z in answer if "KERN" in z][-3:])
    W.run_ticks(5)
    if read()["gold"] < 500:
        shc.senden(
            [{"poke": GOLD_NOW, "wert": 1000}], 1.0
        )  # test setup, marked: the ledger will see it as unknown gold
        W.run_ticks(3)
        note(step="gold_set_for_test", **read())
    b = read()
    W.command(SP, 69, [SP, BRAZIER_AT[0] * 8, BRAZIER_AT[1] * 8, 8, 14, 1])
    W.run_ticks(5)
    a = read()
    note(step="brazier", gold_paid=b["gold"] - a["gold"], before=b, after=a)
    b = read()
    W.command(SP, 25, [WALL_AT[0], WALL_AT[1], WALL_AT[0] + 3, WALL_AT[1], 25, 4])
    W.run_ticks(10)
    a = read()
    note(step="wall_4_tiles", before=b, after=a)
    b = read()
    W.command(SP, 41, [W.tile(WALL_AT[0], WALL_AT[1]), 100])
    W.run_ticks(5)
    a = read()
    note(step="erase_1_tile", expected_start_stone_plus=1, before=b, after=a)
    W.run_ticks(110)
    goods = os.path.join(W.B.SPIEL, "ucp", "villagestudio", "kern_goods.txt")
    if os.path.exists(goods):
        shutil.copy2(goods, os.path.join(folder, "kern_goods.txt"))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
