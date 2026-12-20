# -*- coding: utf-8 -*-
"""Market probe (#367). Daniel 29.11.2026 16:53 "du weißt hoffentlich für jede ressourcen wie viel verkauft wird wenn man im
markt einmal auf verkaufen klickt bzw. kaufen"; 16:54 "Ja, so eintragen und mitmessen".

Original (shc-lexicon/data/research/funktionswissen/eingang): getSellResourceAmount 0x00458940 (spiel_160.txt) - one sell click takes, by the
player's own stock of that ware: 0-4 all, 5-49 -> 5, 50-99 -> 10, 100-199 -> 20, from 200 -> 50; ProcessBuyOrSell 0x00465E60
(spiel_159.txt) - one buy click brings 5 when gold and room suffice. Expectations below come from that code, fixed before the run.

On the castle builder test map: two more stockpiles for room, wares brought in as start goods (the game's own way, stores stay
consistent), then sell click by click down to 0 from 249, 250 and 210 stone (covers 4/5, 49/50, 99/100, 199/200) and from 249
wood (other ware), then one buy click each for stone and wood. Every click: stock before, sold, gold change.

Call: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.market_probe <folder> [player]
"""

import io
import json
import os
import shutil
import sys

from selfaware.game.ucp import shc
from selfaware.tools.experiments import wall_rows_castle_builder as W

WOOD = 2
# 16:58-17:02: the keep (mapper 61) brings its own stockpile, 4 parts of 48 = 192 (nr 6-9). More stockpiles could not be added:
# setzeGebaeude (placeBuilding) and the player's build command both reported done, no stockpile appeared (3 tries). So the
# probe stays within 192: the threshold 199/200 is NOT measurable on this map. None = sell what is there first.
SERIES = [(W.STONE, None), (W.STONE, 120), (W.STONE, 119), (WOOD, 120), (WOOD, 119)]


def sell_amount(stock):
    """getSellResourceAmount 0x00458940, ware-independent."""
    if stock <= 4:
        return stock
    if stock < 50:
        return 5
    if stock < 100:
        return 10
    if stock < 200:
        return 20
    return 50


def stock_of(sp, ware):
    pd = 0x0115BDF8 + sp * 0x39F4
    adr = [pd + 0x4D0 + ware * 4, pd + 0x4D0 + 15 * 4, pd + 0x46C + ware * 4]
    r = shc.lesen([(a, 1) for a in adr])
    return W.s32(r[adr[0]][0]), W.s32(r[adr[1]][0]), W.s32(r[adr[2]][0])


def fill(sp, ware, target, note):
    """Bring the stock of `ware` to `target` as start goods (UpdateStockpile, one piece per 4 ticks)."""
    have, _, left = stock_of(sp, ware)
    pd = 0x0115BDF8 + sp * 0x39F4
    if have > target:
        note(step="filled", ware=ware, target=target, stock=have, problem="stock above target")
        return False
    shc.senden([{"poke": pd + 0x46C + ware * 4, "wert": target - have}], 1.0)
    for _ in range(40):
        W.run_ticks(60)
        have, _, left = stock_of(sp, ware)
        if have >= target or left == 0:
            break
    # 16:58: whatever did not fit must not trickle in later - it would change the stock between two sell clicks
    shc.senden([{"poke": pd + 0x46C + ware * 4, "wert": 0}], 1.0)
    note(step="filled", ware=ware, target=target, stock=have, start_left_dropped=left)
    return have == target


def main(folder, sp="1"):
    sp = int(sp)
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "market.jsonl")
    ok = True

    def note(**k):
        io.open(journal, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
        print(json.dumps(k, ensure_ascii=False)[:300], flush=True)

    shc.senden([{"pause": True}], 2.0)
    piles = [
        g["nr"] for g in W.buildings(sp) if g.get("besitzer") == sp and g["typ"] == W.STOCKPILE
    ]
    note(step="piles", piles=piles)
    for ware, start in SERIES:
        # every series ends at 0, so the next one fills from 0
        if start is not None and not fill(sp, ware, start, note):
            note(step="fill_failed", ware=ware, target=start)
            ok = False
            continue
        for _ in range(80):
            before, gold0, _ = stock_of(sp, ware)
            if before <= 0:
                break
            W.command(sp, 38, [1, ware])
            W.run_ticks(3)
            after, gold1, _ = stock_of(sp, ware)
            sold, expected = before - after, sell_amount(before)
            note(
                step="sell",
                ware=ware,
                stock=before,
                sold=sold,
                expected=expected,
                match=sold == expected,
                gold=gold1 - gold0,
            )
            ok &= sold == expected
    for ware in (W.STONE, WOOD):
        before, gold0, _ = stock_of(sp, ware)
        W.command(sp, 38, [0, ware])
        W.run_ticks(3)
        after, gold1, _ = stock_of(sp, ware)
        note(
            step="buy",
            ware=ware,
            stock=before,
            got=after - before,
            expected=5 if gold0 > 0 else 0,
            match=(after - before) == (5 if gold0 > 0 else 0),
            gold=gold1 - gold0,
        )
        ok &= (after - before) == (5 if gold0 > 0 else 0)
    W.run_ticks(110)
    shutil.copy2(
        os.path.join(W.B.SPIEL, "ucp", "villagestudio", "kern_goods.txt"),
        os.path.join(folder, "kern_goods.txt"),
    )
    note(step="end", all_match=ok)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
