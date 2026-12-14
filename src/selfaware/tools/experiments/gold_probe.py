# -*- coding: utf-8 -*-
"""Gold probe for Kern 179 (#367). Daniel 29.11.2026 16:50 "Ja, Gold-Probe": do the gold hooks report after the second restart?

On the castle builder test map (no wood, no gold): a market (M_MAPPER_TRADEPOST 77, building type 26) is set directly like keep
and stockpile, then 5 stone are sold with command 38 [1, stone]. Expected: gold rises, the ledger books it as in_market_human on
ware 15 (gold hook ProcessBuyOrSell, id 4), the stone as out_market_human 5; nothing unknown.

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.gold_probe <folder> [player]
"""

import io
import json
import os
import shutil
import sys

from selfaware.game.ucp import shc
from selfaware.tools.experiments import wall_rows_castle_builder as W

MARKET_MAPPER, MARKET_SIZE, MARKET_AT = 77, 5, (200, 180)


def main(folder, sp="1"):
    sp = int(sp)
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "gold.jsonl")

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    shc.senden([{"pause": True}], 2.0)
    note(step="before", **W.values(sp))
    shc.senden(
        [
            {
                "setzeGebaeude": {
                    "spieler": sp,
                    "x": MARKET_AT[0],
                    "y": MARKET_AT[1],
                    "mapper": MARKET_MAPPER,
                    "groesse": MARKET_SIZE,
                }
            }
        ],
        2.0,
        bis="SETZE GEBAEUDE",
    )
    markets = [g for g in W.buildings(sp) if g.get("besitzer") == sp and g["typ"] == W.MARKET]
    note(step="market", markets=markets)
    if not markets:
        return 1
    before = W.values(sp)
    W.command(sp, 38, [1, W.STONE])
    W.run_ticks(5)
    note(step="sold", before=before, after=W.values(sp))
    W.run_ticks(110)  # the core writes its ledger every 100 ticks
    goods = os.path.join(W.B.SPIEL, "ucp", "villagestudio", "kern_goods.txt")
    shutil.copy2(goods, os.path.join(folder, "kern_goods.txt"))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
