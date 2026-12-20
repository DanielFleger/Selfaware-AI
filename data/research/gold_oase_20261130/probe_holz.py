"""PROBE (GG 157) - woodcutter chain in the measuring game (Daniel 23:58 "Ja, messen").
Builds N woodcutter huts at allowed spots (platz_3) near the stockpile with the most non-buildable tiles (trees, rocks) within
radius R, then holds every STEP ticks up to END and logs wood, people and every woodcutter (state, place, load).
Journal: probe_journal.jsonl, one line per hold, written at once (ADR-073)."""
import io
import json
import os
import sys

from selfaware.game.ucp import bauen, shc
from selfaware.game.ucp.drehwert import drehwert
from selfaware.tools.experiments import wall_rows_castle_builder as W

ORT = os.path.join("data", "research", "gold_oase_20261130")
SP = 1  # source: STATUS mensch=1
LAGER = (214, 183)  # source: probe_journal 'nachher', first stockpile tile (type 10)
R = 8  # source: own choice for this probe (count of tree tiles around a hut), not a game value
NAH = 30  # source: own choice for this probe, huts within 30 tiles of the stockpile
UT_HOLZ = 3  # source: enums_einheit_gebaeude.txt UT_WOODCUTTER


def note(**k):
    k["probe"] = True
    io.open(os.path.join(ORT, "probe_journal.jsonl"), "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
    print(json.dumps(k, ensure_ascii=False), flush=True)


def platz(typ):
    rows = io.open(os.path.join(ORT, "platz", "platz_%d.txt" % typ), encoding="utf-8").read().splitlines()
    kopf = dict(kv.split("=") for kv in rows[0].split())
    x0, y0 = int(kopf["x0"]), int(kopf["y0"])
    return {(x0 + dx, y0 + dy) for dy, row in enumerate(rows[1:]) for dx, c in enumerate(row) if c == "+"}


def status():
    z = [x for x in shc.senden([{"player": SP, "status": SP}], 3.0, bis="STATUS") if "STATUS" in x][-1]  # time: cap only
    return dict(kv.split("=", 1) for kv in z.split("STATUS ", 1)[1].split() if "=" in kv)


def einheiten():
    W.buildings(SP)  # writes lagebild.txt (units) as well
    z = io.open(os.path.join(W.B.ABZUG, "lagebild.txt"), encoding="utf-8").read().splitlines()
    head = z[1].split()
    return [dict(zip(head, map(int, r.split()), strict=False)) for r in z[2:] if r.strip()]


def halt_bis(n):
    from warte_halt import warte
    ab = os.path.getsize(W.B.LOG)
    shc.senden([{"tickpause": {"bei": n}}, {"pause": False}], 5.0)  # time: cap only, returns on the receipt
    if not warte(ab):
        raise SystemExit("kein Halt bei Takt %d" % n)


def main(n="2", step="200", end="4000"):
    frei = platz(3)
    keep_ok = platz(1)  # hovel-size spots: a tile no 4x4 may cover is a tree/rock/building
    def baeume(p):
        return sum(1 for dx in range(-R, R + 1) for dy in range(-R, R + 1) if (p[0] + dx, p[1] + dy) not in keep_ok)
    nah = [p for p in frei if abs(p[0] - LAGER[0]) + abs(p[1] - LAGER[1]) <= NAH]
    wahl = []
    # n=0 builds nothing (30.11. 00:00: n=0 built every spot - 8 extra huts in the probe, my bug)
    for p in (sorted(nah, key=lambda p: -baeume(p)) if int(n) > 0 else []):
        if all(abs(p[0] - q[0]) > 4 or abs(p[1] - q[1]) > 4 for q in wahl):
            wahl.append(p)
        if len(wahl) == int(n):
            break
    g = bauen.NACH_TYP[3]
    B = shc._kanal()
    B.PARTNER = True
    B.belege()
    try:
        st = status()
        t0 = int(st["t"])
        note(step="holz_start", tick=t0, huetten=wahl, baeume=[baeume(p) for p in wahl], status=st)
        for x, y in wahl:
            shc.senden([{"player": SP, "baue": {"mapper": g["mapper"], "x": x, "y": y, "groesse": g["b"],
                                                 "richtung": drehwert(g["mapper"])}}], 2.0)  # time: cap only
        t = t0
        while t < int(end):
            t += int(step)
            halt_bis(t)
            st = status()
            u = [e for e in einheiten() if e["typ"] == UT_HOLZ and e["besitzer"] == SP]
            note(step="holz", tick=int(st["t"]), holz=int(st["holz"]), leute=int(st["leute"]), beliebt=int(st["beliebt"]),
                 G3=st.get("G3"), faeller=[(e["x"], e["y"], e["zustand"], e["ladung"]) for e in u])
    finally:
        B.freigeben()


if __name__ == "__main__":
    sys.path.insert(0, ORT)
    main(*sys.argv[1:])
