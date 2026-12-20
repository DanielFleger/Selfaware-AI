"""PROBE (GG 157) - not a gold run. Daniel 30.11.2026 23:58 "Ja, messen": place a probe keep in the measuring game, then read
the start goods. Keep spot: the allowed keep corner (platz_41) nearest the centroid of the wheat-farm corners (platz_30).
Journal: probe_journal.jsonl (one line per step, written at once, ADR-073)."""
import io
import json
import os
import sys

from selfaware.game.ucp import bauen, shc
from selfaware.game.ucp.drehwert import drehwert
from selfaware.tools.experiments import wall_rows_castle_builder as W

ORT = os.path.join("data", "research", "gold_oase_20261130")
SP = 1  # source: STATUS line mensch=1
JOURNAL = os.path.join(ORT, "probe_journal.jsonl")


def note(**k):
    k["probe"] = True
    io.open(JOURNAL, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
    print(json.dumps(k, ensure_ascii=False), flush=True)


def platz(typ):
    rows = io.open(os.path.join(ORT, "platz", "platz_%d.txt" % typ), encoding="utf-8").read().splitlines()
    kopf = dict(kv.split("=") for kv in rows[0].split())
    x0, y0 = int(kopf["x0"]), int(kopf["y0"])
    return [(x0 + dx, y0 + dy) for dy, row in enumerate(rows[1:]) for dx, c in enumerate(row) if c == "+"]


def status():
    z = [x for x in shc.senden([{"player": SP, "status": SP}], 3.0, bis="STATUS") if "STATUS" in x][-1]  # time: cap only, returns on the STATUS line
    return dict(kv.split("=", 1) for kv in z.split("STATUS ", 1)[1].split() if "=" in kv)


def vor(n):
    a = shc.senden([{"tickpause": {"bei": n}}, {"pause": False}], 60.0, bis="TICKPAUSE: angehalten")  # time: cap only, returns on the hold line
    return [x for x in a if "TICKPAUSE" in x][-1:]


def main(bis="20"):
    farm = platz(30)
    cx, cy = sum(x for x, _ in farm) / len(farm), sum(y for _, y in farm) / len(farm)
    keep = min(platz(41), key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)
    g = bauen.NACH_TYP[41]
    B = shc._kanal()
    B.PARTNER = True
    B.belege()
    try:
        note(step="vorher", status=status(), farm_mitte=[round(cx), round(cy)], keep=keep)
        shc.senden([{"player": SP, "baue": {"mapper": g["mapper"], "x": keep[0], "y": keep[1], "groesse": g["b"],
                                             "richtung": drehwert(g["mapper"])}}], 2.0)  # time: cap only, returns on the receipt
        st = status()
        note(step="gebaut_gesendet", tick=int(st["t"]), hold=vor(int(st["t"]) + int(bis)))
        geb = W.buildings(SP)
        note(step="nachher", status=status(), gebaeude=[(b["typ"], b["x"], b["y"]) for b in geb])
    finally:
        B.freigeben()


if __name__ == "__main__":
    main(*sys.argv[1:])
