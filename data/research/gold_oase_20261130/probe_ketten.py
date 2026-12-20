"""PROBE (GG 157) - one building per gold chain in the measuring game on 'Eine praechtige Oase' (castle builder).

Daniel 30.11.2026 23:58 "Ja, messen"; 01.12.2026 18:23 "du kannst ihm theoreitsch auch 100k gold unalle ressourcen geben die du
willst. Aber wir können auch erstmal mit 50 holz und 0 gold anfangen" -> the GOLD RUN starts with 50 wood / 0 gold; this PROBE gets
gold set by the module command {"gold": N} only to build every chain once and measure it.

Run on a castle-builder game on the Oase that is held (castle_builder_start(0)). Steps, each one journal line (probe_ketten.jsonl):
1. probe keep at KEEP if none stands (same spot as probe_bergfried: nearest keep corner to the wheat-land centroid);
2. gold := GOLD; market; then per building: buy exactly the missing wood/stone/iron (game command 38 [0, ware], 5 per click) and
   build it at the allowed corner (platz/platz_<typ>.txt) nearest its anchor that overlaps nothing placed so far (+1 tile gap);
   a refused build tries the next corner (at most TRIES);
3. hold every STEP ticks up to END: all goods, gold, people, popularity, and every unit of the player (type, x, y, state, load).
Resumes nothing on purpose: a second call on the same game would build a second set - call it once per game (journal says so)."""
import io
import json
import os
import sys

from selfaware.game.ucp import bauen, shc
from selfaware.game.ucp.drehwert import drehwert
from selfaware.tools.experiments import wall_rows_castle_builder as W

ORT = os.path.join("data", "research", "gold_oase_20261130")
sys.path.insert(0, ORT)
from warte_halt import warte  # noqa: E402

SP = 1  # source: STATUS mensch=1 (30.11.)
KEEP = (207, 181)  # source: probe_journal 30.11. 23:59 - keep stood there, stockpile tiles (214..217, 183..186)
LAGER = (214, 183)  # source: probe_journal 'nachher' first stockpile tile
GOLD = 20000  # source: own choice for the probe, enough for every chain twice (costs werte_takt0.json); Daniel 01.12. 18:23 allows any
TRIES = 8  # source: own choice, corners tried per building before the probe reports it as refused
WARE = {"holz": 2, "stein": 4, "eisen": 6, "brot": 10}  # source: buyAndSalesPriceArray index (werte_takt0.json prices)
PACK = 5  # source: food_speed_run WOOD_BATCH - one market click moves 5
KOSTEN = 0x00F98520 + 0x18C7D4  # source: bauen.rs KOSTEN, Wissensstand 13ae (berichtigt 30.11.)
# (type, anchor) in build order; anchor "lager" = stockpile, "keep", or a type already placed (ox tether next to the quarry)
PLAN = [(26, "lager"), (19, "lager"), (1, "keep"), (1, "keep"), (30, "keep"), (34, "lager"), (17, "lager"), (31, "keep"),
        (18, "lager"), (20, "lager"), (4, 20), (5, "lager"), (12, "lager"), (13, "lager"), (14, "lager"), (15, "lager")]
BROT_KLICKS = 10  # source: own choice, 50 bread so people stay while the probe runs (granary holds 250, dekomp_holzfaeller_lager.c 0xf9)
JOURNAL = os.path.join(ORT, "probe_ketten.jsonl")
KERN_DLL = "samurai_kern_191.dll"  # source: VERSION 191 in crates/samurai-kern/src/lib.rs, built 01.12.2026 18:39 (worker state watch)
WATCH_FILE = os.path.join("ucp", "villagestudio", "worker_watch.txt")  # source: worker_watch.rs WATCH_FILE (relative to the game folder)


def note(**k):
    k["probe"] = True
    io.open(JOURNAL, "a", encoding="utf-8").write(json.dumps(k, ensure_ascii=False) + "\n")
    print(json.dumps(k, ensure_ascii=False)[:300], flush=True)


def platz(typ):
    rows = io.open(os.path.join(ORT, "platz", "platz_%d.txt" % typ), encoding="utf-8").read().splitlines()
    kopf = dict(kv.split("=") for kv in rows[0].split())
    x0, y0 = int(kopf["x0"]), int(kopf["y0"])
    return [(x0 + dx, y0 + dy) for dy, row in enumerate(rows[1:]) for dx, c in enumerate(row) if c == "+"]


def status():
    z = [x for x in shc.senden([{"player": SP, "status": SP}], 3.0, bis="STATUS") if "STATUS" in x][-1]  # time: cap only
    return dict(kv.split("=", 1) for kv in z.split("STATUS ", 1)[1].split() if "=" in kv)


def kosten(typ):
    w = shc.lesen([(KOSTEN + 20 * typ, 5)])[KOSTEN + 20 * typ]
    return dict(zip(("holz", "stein", "eisen", "pech", "gold"), w))


def halt_bis(n):
    ab = os.path.getsize(W.B.LOG)
    shc.senden([{"tickpause": {"bei": n}}, {"pause": False}], 5.0)  # time: cap only, returns on the receipt
    if not warte(ab):
        raise SystemExit("kein Halt bei Takt %d" % n)


def groesse(typ):
    return {41: 7, 10: 3, 55: 3}.get(typ, bauen.NACH_TYP.get(typ, {"b": 3})["b"])  # source: NACH_TYP b; keep 7 (NACH_TYP 41)


def belegt_von(gebaeude):
    feld = set()
    for g in gebaeude:
        s = groesse(g["typ"])
        feld |= {(g["x"] + dx, g["y"] + dy) for dx in range(-1, s + 1) for dy in range(-1, s + 1)}
    return feld


def einheiten():
    W.buildings(SP)  # writes lagebild.txt (units) as well
    z = io.open(os.path.join(W.B.ABZUG, "lagebild.txt"), encoding="utf-8").read().splitlines()
    head = z[1].split()
    return [dict(zip(head, map(int, r.split()), strict=False)) for r in z[2:] if r.strip()]


def kaufe(ware, menge):
    klicks = -(-menge // PACK)
    if klicks > 0:
        shc.senden([{"player": SP, "spielbefehl": {"nr": 38, "werte": [0, WARE[ware]]}} for _ in range(klicks)], 2.0)  # time: cap only
    return klicks


def main(step="100", end="16000"):
    B = shc._kanal()
    B.PARTNER = True
    B.belege()
    try:
        # Kern 191 records every state change of every worker of SP (worker_watch.log); the Takt-Bauer stays off (no plan file)
        plan = os.path.join(W.B.SPIEL, "ucp", "villagestudio", "kern_bauplan.txt")
        if os.path.exists(plan):
            raise SystemExit("kern_bauplan.txt exists - the Takt-Bauer would build apples; move it away first")
        io.open(os.path.join(W.B.SPIEL, WATCH_FILE), "w", encoding="utf-8").write("player %d" % SP)
        antwort = W.B.sende({"kern": {"laden": KERN_DLL}}, 3.0, "KERN")  # time: cap only, returns on the KERN line
        note(step="kern", antwort=antwort)
        if "191" not in str(antwort):
            raise SystemExit("Kern 191 not loaded: %s" % antwort)
        geb = W.buildings(SP)
        if not any(g["typ"] == 41 for g in geb):
            g = bauen.NACH_TYP[41]
            shc.senden([{"player": SP, "baue": {"mapper": g["mapper"], "x": KEEP[0], "y": KEEP[1], "groesse": g["b"],
                                                 "richtung": drehwert(g["mapper"])}}], 2.0)  # time: cap only
            t = int(status()["t"])
            halt_bis(t + 5)
            geb = W.buildings(SP)
        st = status()
        note(step="start", tick=int(st["t"]), status=st, gebaeude=[(g["typ"], g["x"], g["y"]) for g in geb])
        shc.senden([{"player": SP, "gold": GOLD}], 2.0)  # time: cap only, returns on the receipt
        note(step="gold_gesetzt", soll=GOLD, ist=int(status()["gold"]))
        orte = {}
        for typ, anker in PLAN:
            a = {"lager": LAGER, "keep": KEEP}.get(anker, orte.get(anker, LAGER))
            k = kosten(typ)
            st = status()
            gekauft = {w: kaufe(w, max(0, k[w] - int(st[w]))) for w in ("holz", "stein", "eisen")}
            if any(gekauft.values()):
                halt_bis(int(status()["t"]) + 1)  # a market click runs on the next game tick
            g = bauen.NACH_TYP[typ]
            belegt = belegt_von(W.buildings(SP))
            s = groesse(typ)
            frei = [p for p in platz(typ) if not any((p[0] + dx, p[1] + dy) in belegt for dx in range(s) for dy in range(s))]
            frei.sort(key=lambda p: (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2)
            ok = None
            for p in frei[:TRIES]:
                vorher = sum(1 for e in W.buildings(SP) if e["typ"] == typ)
                shc.senden([{"player": SP, "baue": {"mapper": g["mapper"], "x": p[0], "y": p[1], "groesse": g["b"],
                                                     "richtung": drehwert(g["mapper"])}}], 2.0)  # time: cap only
                halt_bis(int(status()["t"]) + 1)  # a build command runs on the next game tick (food_speed_run check)
                if sum(1 for e in W.buildings(SP) if e["typ"] == typ) > vorher:
                    ok = p
                    break
            if ok:
                orte.setdefault(typ, ok)
            note(step="bau", typ=typ, name=g["name"], anker=a, ort=ok, kosten=k, gekauft=gekauft, tick=int(status()["t"]))
            if typ == 19 and ok:
                shc.senden([{"player": SP, "spielbefehl": {"nr": 38, "werte": [0, WARE["brot"]]}} for _ in range(BROT_KLICKS)], 2.0)  # time: cap only
                note(step="brot_gekauft", klicks=BROT_KLICKS)
        t = int(status()["t"])
        while t < int(end):
            t = (t // int(step) + 1) * int(step)
            halt_bis(t)
            st = status()
            vor = bauen.vorrat(SP)
            u = [(e["typ"], e["x"], e["y"], e["zustand"], e["ladung"]) for e in einheiten() if e["besitzer"] == SP]
            note(step="halt", tick=int(st["t"]), leute=int(st["leute"]), beliebt=int(st["beliebt"]), vorrat=vor, einheiten=u)
    finally:
        B.freigeben()


if __name__ == "__main__":
    main(*sys.argv[1:])
