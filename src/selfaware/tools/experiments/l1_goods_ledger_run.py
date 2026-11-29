# -*- coding: utf-8 -*-
"""Run 1 of the goods ledger (#367, Kern 176). Daniel 29.11.2026 14:25: "Ja, Lauf 1 starten" to the plan of 14:24.

Save "SAI V5 T51635" (our economy, player 3), built-in AI of player 3 off like sandbox W0 (24.11.), enemy AIs on. Nothing is saved.
After every trigger the game runs a few ticks and the core's file kern_goods.txt is copied into the run folder, so each step can
be compared with its expectation. Steps: baseline, buy, sell, mercenary, weapons + spearman, demolish a hovel, gift to another
player, barracks, wall, pitch ditch, eraser on wall and pitch, then a long stretch for taxes and rations.

Call: SHC_INSTANZ=team-liga SHC_SPIELER=3 PYTHONPATH=src python -m selfaware.tools.experiments.l1_goods_ledger_run <run folder>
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
from selfaware.game.ucp.drehwert import drehwert

B.PARTNER = True
SP = 3
SAVE = "SAI V5 T51635"
PD = 0x0115BDF8 + SP * 0x39F4
STOCK = PD + 0x4D0
GOODS_FILE = os.path.join(os.path.dirname(B.LOG), "ucp", "villagestudio", "kern_goods.txt")
WOOD, STONE, PITCH, GOLD, SPEAR = 2, 4, 7, 15, 19
MERC_POST, BARRACKS, HOVEL, ARMORY = 8, 9, 1, 11
ROWS = 0x023372F8   # the game's row table: per row y (first x, number of the first tile), 12 bytes (welt.rs ZEILEN)
TAXES = PD + 0x2188  # taxesSetting (OpenSHC PlayerData.hpp)


def s32(w):
    return struct.unpack("<i", struct.pack("<I", w))[0]


def stock():
    r = shc.lesen([(STOCK, 25)])
    return [s32(w) for w in r[STOCK]]


def tick():
    return shc.zustand().get("tick")


def run_ticks(n):
    t0 = tick()
    shc.senden([{"pause": False}], 2.0)
    while tick() - t0 < n:
        time.sleep(0.3)
    shc.senden([{"pause": True}], 2.0)
    return tick()


def buildings():
    shc.senden([{"player": SP, "lagebild": True}], 2.0, bis="LAGEBILD")
    z = io.open(os.path.join(B.ABZUG, "gebaeude.txt"), encoding="utf-8").read().splitlines()
    head = z[0].split()
    return [dict(zip(head, map(int, r.split()), strict=False)) for r in z[1:] if r.strip()]


def tile(x, y):
    """Tile number the way the game counts (diamond rows, welt.rs feld_aus_xy) - Lauf 1 used y*400+x and missed the wall."""
    r = shc.lesen([(ROWS + y * 12, 2)])[ROWS + y * 12]
    return s32(r[1]) + x - s32(r[0])


def free_spots(typ, cx, cy, folder, radius=25):
    """The game itself checks every spot (logik command platzkarte); returns the buildable top-left corners, nearest first."""
    from selfaware.game.ucp import bauen
    target = os.path.join(folder, "platzkarte_%d.txt" % typ)
    bauen.platzkarte(typ, cx - radius, cy - radius, cx + radius, cy + radius, target, sp=SP)
    z = io.open(target, encoding="utf-8").read().splitlines()
    head = dict(t.split("=") for t in z[0].split())
    x0, y0 = int(head["x0"]), int(head["y0"])
    spots = [(x0 + i, y0 + j) for j, row in enumerate(z[1:]) for i, c in enumerate(row) if c == "+"]
    return sorted(spots, key=lambda q: (q[0] - cx) ** 2 + (q[1] - cy) ** 2)


def build(typ, mapper, size, spots):
    soll = drehwert(mapper)  # B-144
    before = {g["nr"] for g in buildings() if g.get("besitzer") == SP and g["typ"] == typ}
    for x, y in spots[:6]:
        shc.senden([{"player": SP, "baue": {"mapper": mapper, "x": x, "y": y, "groesse": size, "richtung": soll}}], 1.0)
        run_ticks(10)
        new = [g["nr"] for g in buildings() if g.get("besitzer") == SP and g["typ"] == typ and g["nr"] not in before]
        if new:
            return new[0], (x, y)
    return None, None


def command(nr, values):
    shc.senden([{"player": SP, "spielbefehl": {"nr": nr, "werte": values}}], 1.0)


def main(folder):
    os.makedirs(folder, exist_ok=True)
    journal = os.path.join(folder, "steps.jsonl")

    def note(step, **k):
        rec = dict(step=step, tick=tick(), **k)
        io.open(journal, "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
        if os.path.exists(GOODS_FILE):
            shutil.copyfile(GOODS_FILE, os.path.join(folder, "%02d_%s.txt" % (sum(1 for _ in io.open(journal, encoding="utf-8")), step)))
        print(step, json.dumps(k, ensure_ascii=False)[:400], flush=True)

    def step(name, ticks, action):
        before = stock()
        info = action() or {}
        after_tick = run_ticks(ticks)
        after = stock()
        changed = {w: after[w] - before[w] for w in range(25) if after[w] != before[w]}
        note(name, until=after_tick, stock_change=changed, **info)

    print(shc.laden(SAVE), flush=True)
    shc.ansicht_als(SP)
    for adr, val in ((0x0191DE10 + SP * 4, 1), (0x0115BDF8 + SP * 0x39F4 + 0x2300, 0), (0x0191DE7C + SP * 4, 0)):
        shc.senden([{"poke": adr, "wert": val}], 1.0)
    print(B.sende({"kern": {"laden": "samurai_kern_177.dll"}}, 3.0, "KERN"), flush=True)
    time.sleep(1.0)
    log = io.open(B.LOG, encoding="utf-8", errors="replace").read()
    hooks = [z for z in log.splitlines() if "KERN goods:" in z]
    # P2.20: without both hooks the run measures nothing it should - stop loudly instead of running (29.11. 14:27: events total=0)
    if not any("detours installed (gain" in z for z in hooks) or not any("gold hooks installed (9)" in z for z in hooks):
        raise SystemExit("STOP: hooks not installed - log lines: %r" % hooks[-4:])
    geb = buildings()
    own = [g for g in geb if g.get("besitzer") == SP]
    keep = next((g for g in own if g["typ"] in (40, 41, 42, 43, 44, 45)), None)
    others = sorted({g["besitzer"] for g in geb if g.get("besitzer") not in (0, SP)})
    note("start", hooks=hooks[-3:], keep=keep and (keep.get("x"), keep.get("y")), other_players=others,
         merc_post=[g["nr"] for g in own if g["typ"] == MERC_POST], barracks=[g["nr"] for g in own if g["typ"] == BARRACKS])

    step("baseline_nothing", 300, lambda: None)
    step("buy_wood_human", 60, lambda: command(38, [0, WOOD]))
    step("sell_stone_human", 60, lambda: command(38, [1, STONE]))
    posts = [g["nr"] for g in own if g["typ"] == MERC_POST]
    def mercenary():
        if posts:
            shc.senden([{"player": SP, "werbe": {"typ": 74, "gebaeude": posts[0]}}], 1.0)
        return {"post": posts[:1]}

    step("recruit_mercenary", 100, mercenary)

    def barracks_and_spear():
        bar_nr, bar_at = build(BARRACKS, 87, 5, free_spots(BARRACKS, keep["x"], keep["y"], folder))
        arm_nr, arm_at = build(ARMORY, 81, 4, free_spots(ARMORY, keep["x"], keep["y"], folder))
        command(38, [0, SPEAR])
        run_ticks(10)
        if bar_nr:
            shc.senden([{"player": SP, "werbe": {"typ": 24, "gebaeude": bar_nr}}], 1.0)
        return {"barracks": [bar_nr, bar_at], "armory": [arm_nr, arm_at]}

    step("barracks_weapons_spearman", 150, barracks_and_spear)
    hovels = [g for g in own if g["typ"] == HOVEL]
    def demolish():
        if hovels:
            shc.senden([{"player": SP, "abreissen": {"nr": hovels[0]["nr"]}}], 1.0)
        return {"hovel": hovels[0]["nr"] if hovels else None}

    step("demolish_hovel", 60, demolish)
    target = others[0] if others else None
    def gift():
        if target:
            command(113, [2, target, WOOD, 5, SP])
        return {"to": target}

    step("gift_wood_to_player", 60, gift)

    def wall_and_pitch():
        if not keep:
            return {"skipped": "no keep found"}
        command(38, [0, PITCH])  # Lauf 1: no pitch in stock, the ditch was never built
        run_ticks(10)
        x, y = keep["x"] + 20, keep["y"] + 20
        command(25, [x, y, x + 2, y, 25, 3])
        run_ticks(20)
        command(25, [x, y + 3, x + 2, y + 3, 99, 3])
        return {"wall_from": (x, y), "pitch_from": (x, y + 3), "pitch_stock": stock()[PITCH]}

    step("build_wall_and_pitch", 60, wall_and_pitch)

    def eraser():
        if not keep:
            return {"skipped": "no keep found"}
        x, y = keep["x"] + 20, keep["y"] + 20
        a, b = tile(x, y), tile(x, y + 3)
        command(41, [a, 100])
        run_ticks(10)
        command(41, [b, 100])
        return {"tiles": [(x, y, a), (x, y + 3, b)]}

    step("eraser_wall_and_pitch", 60, eraser)
    def taxes():
        before = s32(shc.lesen([(TAXES, 1)])[TAXES][0])
        command(34, [min(11, max(before, 3) + 2)])
        run_ticks(5)
        return {"tax_setting_before": before, "tax_setting_after": s32(shc.lesen([(TAXES, 1)])[TAXES][0])}

    step("raise_taxes_long_stretch", 2000, taxes)


if __name__ == "__main__":
    main(*sys.argv[1:])
