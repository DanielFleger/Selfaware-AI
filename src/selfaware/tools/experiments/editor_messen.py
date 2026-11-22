# -*- coding: utf-8 -*-
"""Kontrollierte Messungen im Karteneditor (Daniel 17.10.2026: "im Kreativmodus checken - jeden Abstand selbst und live
nachmessen, beliebig viele Gebaeude dazwischen"). Voraussetzung: Editor offen (Handbuch, Abschnitt Testing:
editor_test.py oeffnen), Modulbefehle setzeEinheit / setzeGebaeude / toeteAlle (logik.lua, 17.10.).

Reihe "abstand" (Entdeckung + Schaden in einem): ein feindlicher Schuetze (Spieler 2) bei (240,200), eine eigene Assassine
(Spieler 1) steht STILL im Abstand D links davon. Gemessen ueber BEOBACHTEN Ticks (mehr als 3 Pruefrunden der Assassine,
L75: alle 128 Takte): erster Lebensverlust (Tick und Abstand), Verlust je Takt danach, ob sie stirbt. Warum stillstehen statt
anlaufen: beim Gehen legt sie zwischen zwei Pruefrunden ~8 Felder zurueck - die Grenze waere nur auf 8 Felder genau.
Jede Zeile kommt nach data/research/editor_messung_<stempel>.jsonl (eine Zeile je Versuch, mit Zeitreihe).

Aufruf:
  uv run python -m selfaware.tools.experiments.editor_messen abstand [typen=22,23,70,72,74,76] [abstaende=30,25,22,20,18,15,12,10,8,6,4] [ticks=500] [wdh=1]
  uv run python -m selfaware.tools.experiments.editor_messen auswerten <datei.jsonl>
  uv run python -m selfaware.tools.experiments.editor_messen duell [eigene=24,26,75,22,70,73] [feinde=22,23,70,71,72,73,75,76,24,26] [abstand=3] [ticks=1500] [wdh=1]
"""

from selfaware import workspace as _workspace
import io
import json
import os
import sys
import time

HIER = os.path.dirname(os.path.abspath(__file__))

import selfaware.game.ucp.befehl as K

D = os.path.join(_workspace.DATA)
SCHUETZE = (240, 200)
NAMEN = {22: "Bogen", 23: "Armbrust", 70: "arab. Bogen", 72: "Schleuder", 74: "Pferdebogen", 76: "Feuerwerfer"}


def sende(liste, bis=None, warte=4.0):
    return K.sende({"befehle": liste}, warte, bis=bis)


def lage():
    """(Tick, {nr: Einheit}) - ein Lagebild direkt aus dem Spiel."""
    sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
    z = io.open(os.path.join(K.ABZUG, "lagebild.txt"), encoding="utf-8").read().splitlines()
    kopf = z[1].split()
    return int(z[0].split()[1]), {int(r.split()[0]): dict(zip(kopf, map(int, r.split()))) for r in z[2:] if r.strip()}


def leeren():
    sende([{"toeteAlle": 1}, {"toeteAlle": 2}], bis="TOETE ALLE: Spieler 2")
    for _ in range(40):                       # bis die Toten weg sind (Sterbeanimation)
        t, L = lage()
        if not [e for e in L.values() if e["besitzer"] in (1, 2)]:
            return True
        time.sleep(0.25)
    return False


def setze(sp, typ, x, y):
    z = sende([{"setzeEinheit": {"spieler": sp, "typ": typ, "x": x, "y": y}}], bis="SETZE EINHEIT")
    for s in z:
        if "SETZE EINHEIT" in s and "Nummern" in s:
            try:
                return int(s.rsplit("Nummern", 1)[1].strip().split(",")[0])
            except ValueError:
                return None
    return None


def _peek(adr, worte=1):
    z = sende([{"peek": adr, "worte": worte}], bis="PEEK 0x%08X" % adr)
    for r in z:
        if "PEEK 0x%08X:" % adr in r:
            return [int(w, 16) for w in r.split(":", 2)[-1].split()]
    raise RuntimeError("PEEK ohne Antwort: 0x%08X" % adr)


def gruen_machen(x0, y0, x1, y1):
    """Nur im Sandkasten (22.11.2026, Daniel 18:04 "natuerlich musst du auch alle plantagen probieren"): die Sandkasten-Karte hat kein
    Gruenland (gruenland-Befehl: G=0 auf 400x400), placeBuilding setzt Farmen nur auf >= 50 Gruenland-Feldern
    (checkBuildingCanBePlacedHere). Setzt Bit 0x10 im Logic2Layer (0x01C471E8 + Feld) - dasselbe Bit, das der gruenland-Befehl liest.
    Die Sichtlinie liest es nicht (computeLineOfSightDistance: BuildingLayer, LogicLayer, Hoehe). Nie in einer Partie."""
    n = 0
    for y in range(y0, y1 + 1):
        basis = _peek(0x023372F8 + y * 12 + 8)[0]
        start = 0x01C471E8 + basis + x0
        worte = (x1 - x0 + 1 + 3) // 4
        alt = _peek(start, worte)
        neu = []
        for i, w in enumerate(alt):
            b = list(w.to_bytes(4, "little"))
            for j in range(4):
                if i * 4 + j <= x1 - x0:
                    b[j] |= 0x10
            neu.append(int.from_bytes(bytes(b), "little"))
        sende([{"poke": start + 4 * i, "wert": v - (1 << 32 if v >= 1 << 31 else 0)} for i, v in enumerate(neu) if v != alt[i]], bis="POKE")
        n += 1
    return n


def versuch(typ, abstand, ticks):
    leeren()
    s = setze(2, typ, SCHUETZE[0] - 1, SCHUETZE[1] - 1)     # +4 Mikro -> landet 1 Feld weiter (gemessen 17.10.)
    a = setze(1, 73, SCHUETZE[0] - 1 - abstand, SCHUETZE[1] - 1)
    t0, L = lage()
    reihe, erster = [], None
    while True:
        t, L = lage()
        ea, es = L.get(a), L.get(s)
        if ea is None or ea["besitzer"] != 1:
            reihe.append((t, None, None, es and es["zustand"]))
            break
        d = max(abs(ea["x"] - es["x"]), abs(ea["y"] - es["y"])) if es else None
        reihe.append((t, ea["leben"], d, es and es["zustand"], ea["zustand"], (ea["x"], ea["y"])))
        if erster is None and ea["leben"] < 12500:
            erster = (t - t0, d)
        if t - t0 >= ticks:
            break
        time.sleep(0.05)
    leben_ende = reihe[-1][1] if reihe[-1][1] is not None else 0
    tot = reihe[-1][1] is None
    rate = None
    if erster:
        dauer = (reihe[-1][0] - t0) - erster[0]
        rate = (12500 - leben_ende) / max(1, dauer)
    # jeder einzelne Treffer: (Tick seit Start, Schaden) - daraus Schaden je Treffer und Abstand der Treffer
    treffer, vor = [], 12500
    for z in reihe:
        if z[1] is not None and z[1] < vor:
            treffer.append((z[0] - t0, vor - z[1]))
            vor = z[1]
    takte = [b[0] - a_[0] for a_, b in zip(treffer, treffer[1:])]
    return {"typ": typ, "art": NAMEN.get(typ, typ), "abstand": abstand, "ticks": reihe[-1][0] - t0, "erster_treffer": erster,
            "leben_ende": leben_ende, "tot": tot, "rate_je_tick": rate, "treffer": treffer,
            "schaden_je_treffer": (sum(s for _, s in treffer) / len(treffer)) if treffer else None,
            "takt_median": sorted(takte)[len(takte) // 2] if takte else None, "reihe": reihe}


def reihe_abstand(arg):
    typen = [int(x) for x in arg.get("typen", "22,23,70,72,74,76").split(",")]
    abst = [int(x) for x in arg.get("abstaende", "30,25,22,20,18,15,12,10,8,6,4").split(",")]
    ticks, wdh = int(arg.get("ticks", 900)), int(arg.get("wdh", 1))
    datei = os.path.join(D, "editor_messung_%s.jsonl" % time.strftime("%Y%m%d_%H%M%S"))
    print("Ergebnis ->", os.path.abspath(datei), flush=True)
    for typ in typen:
        for d in abst:
            for w in range(wdh):
                r = versuch(typ, d, ticks)
                r["wdh"] = w + 1
                io.open(datei, "a", encoding="utf-8").write(json.dumps(r) + "\n")
                print("%-12s D=%2d: erster Treffer %s, %d Treffer je %s Schaden, Takt %s, Rate %s je Tick, Leben Ende %s%s" % (
                    r["art"], d, r["erster_treffer"], len(r["treffer"]), "%.0f" % r["schaden_je_treffer"] if r["schaden_je_treffer"] else "-",
                    r["takt_median"], "%.1f" % r["rate_je_tick"] if r["rate_je_tick"] is not None else "-",
                    r["leben_ende"], " TOT" if r["tot"] else ""), flush=True)
    leeren()
    return datei


def kette(typ, abstand, ticks=900):
    """Tick-genau (Modulbefehl tickProtokoll): wann traegt der Schuetze die Assassine als Ziel ein (Erkennen), wann wechselt
    sein Zustand / laeuft seine Animation (Angriffsanimation), wann verliert sie Leben (Treffer)."""
    leeren()
    s = setze(2, typ, SCHUETZE[0] - 1, SCHUETZE[1] - 1)
    a = setze(1, 73, SCHUETZE[0] - 1 - abstand, SCHUETZE[1] - 1)
    rel = "ucp/villagestudio/tick_kette.txt"
    quelle = os.path.join(K.SPIEL, rel.replace("/", os.sep))
    if os.path.exists(quelle):
        os.remove(quelle)
    sende([{"tickProtokoll": {"nr": [s, a], "ticks": ticks, "datei": rel}}], bis="TICKPROTOKOLL")
    ende = time.time() + ticks / 20.0 + 30
    while time.time() < ende and not os.path.exists(quelle):
        time.sleep(0.5)
    time.sleep(0.5)
    z = io.open(quelle, encoding="utf-8").read().splitlines()
    kopf = z[0].split()
    zeilen = [dict(zip(kopf, map(int, r.split()))) for r in z[1:] if r.strip()]
    S = [r for r in zeilen if r["nr"] == s]
    A = [r for r in zeilen if r["nr"] == a]
    t0 = zeilen[0]["tick"]
    ereig = []
    for vor, nach in zip(S, S[1:]):
        for f in ("state", "angegriffen", "ziel", "zielart", "suche"):
            if vor[f] != nach[f]:
                ereig.append((nach["tick"] - t0, "Schuetze %s %d->%d" % (f, vor[f], nach[f])))
        if nach["animzyklus"] != vor["animzyklus"] and nach["state"] != 0:
            pass
    for vor, nach in zip(A, A[1:]):
        if nach["leben"] < vor["leben"]:
            ereig.append((nach["tick"] - t0, "TREFFER -%d (Leben %d)" % (vor["leben"] - nach["leben"], nach["leben"])))
        if nach["logisch"] != vor["logisch"]:
            ereig.append((nach["tick"] - t0, "Assassine logisch %d->%d" % (vor["logisch"], nach["logisch"])))
    ereig.sort()
    erkannt = next((r["tick"] - t0 for r in S if a in (r["angegriffen"], r["ziel"])), None)
    treffer = [e[0] for e in ereig if e[1].startswith("TREFFER")]
    return {"typ": typ, "art": NAMEN.get(typ, typ), "abstand": abstand, "erkannt": erkannt, "erster_treffer": treffer[0] if treffer else None,
            "treffer": treffer, "ereignisse": ereig, "schuetze_nr": s, "assassine_nr": a}


def reihe_kette(arg):
    typen = [int(x) for x in arg.get("typen", "22,23,70,72,74,76").split(",")]
    abst = [int(x) for x in arg.get("abstaende", "10,5").split(",")]
    datei = os.path.join(D, "editor_kette_%s.jsonl" % time.strftime("%Y%m%d_%H%M%S"))
    print("Ergebnis ->", os.path.abspath(datei), flush=True)
    for typ in typen:
        for d in abst:
            r = kette(typ, d, int(arg.get("ticks", 900)))
            io.open(datei, "a", encoding="utf-8").write(json.dumps(r) + chr(10))
            tr = r["treffer"]
            print("%-12s D=%2d: erkannt %s, erster Treffer %s, Treffer-Takte %s" % (
                r["art"], d, r["erkannt"], r["erster_treffer"], [b - a_ for a_, b in zip(tr, tr[1:])][:6]), flush=True)
            for e in r["ereignisse"][:14]:
                print("     %5d  %s" % e, flush=True)
    leeren()
    return datei


def spaeher(abstand, mit_spaeher, typ=22, ticks=900):
    """Reihe E: macht ein anderer waehlbarer Feind nahe der Assassine sie fuer einen weit entfernten Schuetzen sichtbar (L75)?
    Schuetze bei SCHUETZE, Assassine im Abstand D links, Speertraeger (24) 8 Felder WEITER links (nicht auf der Linie zum
    Schuetzen, ausserhalb seiner Verfolgung 5 Felder, innerhalb 20 Felder Sicht)."""
    leeren()
    s = setze(2, typ, SCHUETZE[0] - 1, SCHUETZE[1] - 1)
    ax = SCHUETZE[0] - 1 - abstand
    a = setze(1, 73, ax, SCHUETZE[1] - 1)
    sp = setze(2, 24, ax - 8, SCHUETZE[1] - 1) if mit_spaeher else None
    t0, L = lage()
    treffer, vor, t = [], 12500, t0
    while t - t0 < ticks:
        time.sleep(0.05)
        t, L = lage()
        e = L.get(a)
        if e is None or e["besitzer"] != 1:
            treffer.append((t - t0, "tot"))
            break
        if e["leben"] < vor:
            treffer.append((t - t0, vor - e["leben"]))
            vor = e["leben"]
    sp_ort = (L[sp]["x"], L[sp]["y"]) if sp and sp in L else None
    return {"typ": typ, "abstand": abstand, "spaeher": bool(mit_spaeher), "treffer": treffer, "leben_ende": vor,
            "spaeher_ort_ende": sp_ort, "assassine_ort_ende": (L[a]["x"], L[a]["y"]) if a in L else None}


def reihe_spaeher(arg):
    abst = [int(x) for x in arg.get("abstaende", "25,30,35,40,45,50").split(",")]
    typ = int(arg.get("typ", 22))
    datei = os.path.join(D, "editor_spaeher_%s.jsonl" % time.strftime("%Y%m%d_%H%M%S"))
    print("Ergebnis ->", os.path.abspath(datei), flush=True)
    for d in abst:
        for mit in (True, False):
            r = spaeher(d, mit, typ, int(arg.get("ticks", 900)))
            io.open(datei, "a", encoding="utf-8").write(json.dumps(r) + chr(10))
            print("%s D=%2d %s Spaeher: Treffer %s, Leben Ende %d, Spaeher Ende %s" % (
                NAMEN.get(typ, typ), d, "mit " if mit else "ohne", r["treffer"][:8], r["leben_ende"], r["spaeher_ort_ende"]), flush=True)
    leeren()
    return datei


def gebaeude_angriff(abstand, zeile, typ=22, ticks=1200):
    """Reihe D: wird eine Assassine beim Zerstoeren eines Gebaeudes beschossen? Schuetze bei (240, y), Holzfaellerhuette
    (Mapper 51, 3x3) so, dass ihr naechstes Feld `abstand` Felder vom Schuetzen liegt; Assassine kommt von links."""
    y = 60 + 14 * zeile
    leeren()
    s = setze(2, typ, 239, y - 1)
    gx = 240 - abstand - 2
    z = sende([{"setzeGebaeude": {"spieler": 2, "x": gx, "y": y - 1, "mapper": 51, "groesse": 3}}], bis="SETZE GEBAEUDE")
    sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
    G = [r.split() for r in io.open(os.path.join(K.ABZUG, "gebaeude.txt"), encoding="utf-8").read().splitlines()[1:] if r.strip()]
    gn = next((int(r[0]) for r in G if int(r[1]) == 2 and int(r[3]) == gx and int(r[4]) == y - 1), None)
    a = setze(1, 73, gx - 10, y - 1)
    sende([{"player": 1, "angriff": {"einheiten": [a], "gebaeude": gn}}], bis="ANGRIFF")
    t0, L = lage()
    treffer, vor, t, nah = [], 12500, t0, []
    while t - t0 < ticks:
        time.sleep(0.05)
        t, L = lage()
        e = L.get(a)
        if e is None or e["besitzer"] != 1:
            treffer.append((t - t0, "tot"))
            break
        es = L.get(s)
        if es and e["zustand"] in (106, 107):
            nah.append(max(abs(e["x"] - es["x"]), abs(e["y"] - es["y"])))
        if e["leben"] < vor:
            treffer.append((t - t0, vor - e["leben"], e["zustand"], (e["x"], e["y"])))
            vor = e["leben"]
    Gn = [r.split() for r in io.open(os.path.join(K.ABZUG, "gebaeude.txt"), encoding="utf-8").read().splitlines()[1:] if r.strip()]
    steht = any(int(r[0]) == gn for r in Gn)
    return {"typ": typ, "abstand_gebaeude": abstand, "gebaeude": gn, "zerstoert": not steht, "treffer": treffer,
            "angriffsabstand_min": min(nah) if nah else None, "angriffsabstand_max": max(nah) if nah else None, "leben_ende": vor}


def reihe_gebaeude(arg):
    abst = [int(x) for x in arg.get("abstaende", "10,14,17,19,21,23,26").split(",")]
    typ = int(arg.get("typ", 22))
    datei = os.path.join(D, "editor_gebaeude_%s.jsonl" % time.strftime("%Y%m%d_%H%M%S"))
    print("Ergebnis ->", os.path.abspath(datei), flush=True)
    for i, d in enumerate(abst):
        r = gebaeude_angriff(d, i, typ, int(arg.get("ticks", 1200)))
        io.open(datei, "a", encoding="utf-8").write(json.dumps(r) + chr(10))
        print("%s Gebaeude %2d Felder vom Schuetzen: Angriff aus %s-%s Feldern, zerstoert %s, Treffer %s, Leben Ende %d" % (
            NAMEN.get(typ, typ), d, r["angriffsabstand_min"], r["angriffsabstand_max"], r["zerstoert"], r["treffer"][:6], r["leben_ende"]), flush=True)
    leeren()
    return datei


DECKUNG = {"keins": None, "Holzfaellerhuette": (51, 3), "Kornspeicher": (80, 4), "Lagerplatz": (52, 5), "Apfelplantage": (72, 10),
           "Kaserne": (87, 5), "Wachturm": (110, 3), "Bergfried": (61, 7)}


def deckung(name, zeile, typ=22, abstand=14, ticks=900, ziel=73, schuetzen=1):
    """Reihe C: sperrt ein Gebaeude auf der Linie Schuetze -> Ziel den Beschuss? ziel: Art des Ziels (Assassine 73; 22.11.2026
    Daniel 17:59: "zwei bogenschuetzen auf eine seite stellen dazwischen alle gebaeudearten nacheinander und dann einen speertraeger").
    Jede Aufstellung bekommt eine eigene Zeile (20 je Spalte, Spalten 50 Felder versetzt) - leeren() raeumt nur Einheiten, Gebaeude
    bleiben stehen und duerfen keine spaetere Aufstellung decken. Grosse Gebaeude: Abstand mindestens Breite + 10, damit weder
    Schuetze noch Ziel im Gebaeude steht. Gemessen: Treffer (Takt, Schaden, Ort des Ziels), ob ein Schuetze das Ziel als
    zieleinheit hat (sieht/zielt), Ort des Ziels am Ende (laeuft ein Nahkaempfer um das Gebaeude herum?)."""
    sx, y = PLAETZE[zeile]
    leeren()
    g = DECKUNG[name]
    b = g[1] if g else 0
    abstand = max(abstand, b + 10)
    ss = [setze(2, typ, sx, y - 1 + k) for k in range(schuetzen)]
    ax = sx + 1 - abstand
    if g:
        mapper = g[0]
        gx = (sx + 1 + ax) // 2 - b // 2           # Gebaeude mittig auf der Linie
        if mapper in FARM_MAPPER:
            gruen_machen(gx - 2, y - b // 2 - 2, gx + b + 1, y - b // 2 + b + 1)
        sende([{"setzeGebaeude": {"spieler": 2, "x": gx, "y": y - b // 2, "mapper": mapper, "groesse": b}}], bis="SETZE GEBAEUDE")
    a = setze(1, ziel, ax - 1, y - 1)
    t0, L = lage()
    treffer, vor, t, zielt, bei_treffer = [], (L.get(a) or {}).get("leben", 0), t0, None, None
    schuetzen_start = [L.get(n) for n in ss]
    voll = vor
    while t - t0 < ticks:
        time.sleep(0.05)
        t, L = lage()
        e = L.get(a)
        if e is None or e["besitzer"] != 1:
            treffer.append((t - t0, "tot", None))
            break
        if zielt is None and any(a in (L.get(n, {}).get("zieleinheit"), L.get(n, {}).get("ziel")) for n in ss):
            zielt = t - t0
        if e["leben"] < vor and not bei_treffer:
            bei_treffer = [L.get(n) for n in ss]
        if e["leben"] < vor:
            treffer.append((t - t0, vor - e["leben"], (e["x"], e["y"])))
            vor = e["leben"]
    ende = (L[a]["x"], L[a]["y"]) if a in L else None
    sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
    G = [r.split() for r in io.open(os.path.join(K.ABZUG, "gebaeude.txt"), encoding="utf-8").read().splitlines()[1:] if r.strip()]
    steht = [r for r in G if abs(int(r[4]) - (y - 1)) <= 8 and ax - 2 <= int(r[3]) <= sx + 2]
    return {"typ": typ, "ziel": ziel, "deckung": name, "abstand": abstand, "schuetzen": ss, "ziel_nr": a, "ort_ziel": (ax - 1, y - 1),
            "ort_schuetze": (sx, y - 1), "gebaeude_steht": [r[2:5] for r in steht], "zielt_ab": zielt, "treffer": treffer,
            "leben_voll": voll, "leben_ende": vor, "ziel_ende": ende, "schuetzen_start": schuetzen_start, "schuetzen_bei_treffer": bei_treffer}


FARM_MAPPER = (70, 71, 72, 73)  # Getreide-, Hopfen-, Apfel-, Milchfarm (gebaeude.json)
PLAETZE = []


def plaetze_suchen(n, breite=36):
    """Freie Aufstellplaetze innerhalb der Karten-Raute: Zeile y gilt fuer x in |y-200| .. 399-|y-200| (Zeilentabelle 0x023372F8,
    gemessen 22.11.2026: Zeile 0 beginnt bei x 199, Zeile 200 bei 0). Je Platz ein Streifen breite x 17 Felder, 6 Felder Rand zur
    Raute und 16 Felder Abstand zu jedem schon stehenden Gebaeude (Gebaeude bleiben im Sandkasten stehen)."""
    sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
    G = [tuple(map(int, r.split()[3:5])) for r in io.open(os.path.join(K.ABZUG, "gebaeude.txt"), encoding="utf-8").read().splitlines()[1:] if r.strip()]
    aus = []
    for y in range(80, 321, 17):
        rand = abs(y - 200) + 9
        sx = 399 - rand
        while sx - breite >= rand:
            if not any(sx - breite - 16 <= gx <= sx + 16 and abs(gy - y) <= 24 for gx, gy in G):
                aus.append((sx, y))
            sx -= breite + 8
    if len(aus) < n:
        raise RuntimeError("nur %d freie Plaetze, gebraucht %d" % (len(aus), n))
    return aus


def _alle_gebaeude():
    """22.11.2026 (Daniel 17:59 "dazwischen alle gebäudearten nacheinander"): jede Gebaeudeart mit Bau-Nummer und Groesse aus
    VillageStudio lib/gebaeude.json - Name = Laufzeit-Typ, damit das Ergebnis direkt mit sicht.FLACH vergleichbar ist."""
    from selfaware.game.ucp.bauen import NACH_TYP
    return {"typ%d" % t: (g["mapper"], g["b"]) for t, g in sorted(NACH_TYP.items()) if g.get("b")}


def reihe_deckung(arg):
    alle = _alle_gebaeude()
    DECKUNG.update(alle)
    if arg.get("gebaeude") == "alle":
        arg = dict(arg, gebaeude=",".join(["keins"] + list(alle)))
    namen = arg.get("gebaeude", ",".join(DECKUNG)).split(",")
    ab = 0
    PLAETZE[:] = plaetze_suchen(len(namen))
    typ = int(arg.get("typ", 22))
    datei = os.path.join(D, "editor_deckung_%s.jsonl" % time.strftime("%Y%m%d_%H%M%S"))
    print("Ergebnis ->", os.path.abspath(datei), flush=True)
    for i, name in enumerate(namen):
        r = deckung(name, ab + i, typ, int(arg.get("abstand", 14)), int(arg.get("ticks", 900)), int(arg.get("ziel", 73)),
                    int(arg.get("schuetzen", 1)))
        io.open(datei, "a", encoding="utf-8").write(json.dumps(r) + chr(10))
        print("%s %-8s b=%s: Gebaeude %s, zielt ab %s, Treffer %d %s, Leben %d/%d, Ziel Ende %s" % (
              NAMEN.get(typ, typ), name, (DECKUNG[name] or (0, 0))[1], r["gebaeude_steht"], r["zielt_ab"],
              len([x for x in r["treffer"] if x[1] != "tot"]), r["treffer"][:2], r["leben_ende"], r["leben_voll"], r["ziel_ende"]), flush=True)
    leeren()
    return datei


def raster_plaetze(breite, abstand_x=50, abstand_y=55):
    """Plaetze fuer gleichzeitige Aufstellungen: jeder Streifen breite x 17 Felder in der Raute, zwischen zwei Streifen mehr als
    die Erfassung der Bogenschuetzen (sicht.REICHWEITE 22: 40) - kein Schuetze sieht das Ziel eines anderen Platzes. 16 Felder
    Abstand zu jedem schon stehenden Gebaeude."""
    sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
    G = [tuple(map(int, r.split()[3:5])) for r in io.open(os.path.join(K.ABZUG, "gebaeude.txt"), encoding="utf-8").read().splitlines()[1:] if r.strip()]
    aus = []
    for y in range(60, 341, abstand_y):
        rand = abs(y - 200) + 9
        sx = 399 - rand
        while sx - breite >= rand:
            if not any(sx - breite - 16 <= gx <= sx + 16 and abs(gy - y) <= 24 for gx, gy in G):
                aus.append((sx, y))
            sx -= breite + abstand_x
    return aus


def reihe_raster(arg):
    """Reihe G (22.11.2026, Daniel 18:12: "geh ein Gebaeude komplett durch, alle Entfernungen - vom naechsten Abstand der Einheit zum
    Gebaeude bis zur maximalen, wo ein Bogenschuetze es noch sehen kann, dann der Abstand der Bogenschuetzen zum Gebaeude, maximal und
    minimal ... fange mit nur der Holzfaellerhuette an"). Ein Gebaeude je Platz (alle gleich), zwei Bogenschuetzen (Spieler 2) im
    Abstand d vor der Vorderkante, ein Speertraeger (Spieler 1) im Abstand g hinter der Hinterkante, Linie durch die Gebaeudemitte.
    Jede Kombination mit d + Breite + g <= Reichweite laeuft einmal; mehrere Plaetze gleichzeitig."""
    typ_g = int(arg.get("gebaeude", "3"))
    from selfaware.game.ucp.bauen import NACH_TYP
    mapper, b = NACH_TYP[typ_g]["mapper"], NACH_TYP[typ_g]["b"]
    reich = int(arg.get("reich", 40))
    D_ = [int(x) for x in arg.get("d", "1,2,3,4,5,6,7,8,10,12,14,17,20,24,28,32,36").split(",")]
    G_ = [int(x) for x in arg.get("g", "1,2,3,4,5,6,7,8,10,12,14,17,20,24,28,32,36").split(",")]
    ticks, schuetze, ziel = int(arg.get("ticks", 700)), int(arg.get("typ", 22)), int(arg.get("ziel", 24))
    kombi = [(d, g, False) for d in D_ for g in G_ if d + b + g <= reich]
    # Gegenprobe ohne Gebaeude: dieselben Abstaende Schuetze -> Ziel 8 Zeilen tiefer (freier Boden) - trifft er dort nicht, ist der
    # Abstand ausser Reichweite und das Gebaeude nicht die Ursache
    if int(arg.get("kontrolle", 1)):
        spannen = sorted({d + b - 1 + g for d, g, _ in kombi})
        kombi += [(sp_, 0, True) for sp_ in spannen]
    breite = max(D_) + b + max(G_) + 3  # Gebaeude steht fest; Schuetzen reichen bis sx-1, das Ziel bis gx - max(g)
    if arg.get("plaetze_aus"):  # Plaetze eines frueheren Rasters mit denselben Gebaeuden wieder nutzen (Gebaeude bleiben stehen)
        orte = sorted({tuple(json.loads(z)["ort_gebaeude"]) for z in io.open(arg["plaetze_aus"], encoding="utf-8") if z.strip()})
        plaetze = [(gx + max(D_) + b, gy + b // 2 + 1) for gx, gy in orte]
    else:
        plaetze = raster_plaetze(breite)[: int(arg.get("plaetze", 12))]
    datei = os.path.join(D, "editor_raster_%s.jsonl" % time.strftime("%Y%m%d_%H%M%S"))
    print("Ergebnis ->", os.path.abspath(datei), "| Gebaeude", typ_g, NACH_TYP[typ_g]["name"], "b", b, "|", len(kombi), "Kombinationen auf",
          len(plaetze), "Plaetzen", flush=True)
    # je Platz ein Gebaeude: Vorderkante (Seite der Schuetzen) bei vx, Hinterkante bei vx - b + 1
    stehen = []
    for sx, y in plaetze:
        gx = sx - 1 - max(D_) - b + 1
        gy = (y - 1) - b // 2
        if mapper in FARM_MAPPER:
            gruen_machen(gx - 2, gy - 2, gx + b + 1, gy + b + 1)
        sende([{"setzeGebaeude": {"spieler": 2, "x": gx, "y": gy, "mapper": mapper, "groesse": b}}], bis="SETZE GEBAEUDE")
        stehen.append((sx, y, gx, gy))
    sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
    GB = [r.split() for r in io.open(os.path.join(K.ABZUG, "gebaeude.txt"), encoding="utf-8").read().splitlines()[1:] if r.strip()]
    ok = [p for p in stehen if any(int(r[2]) == typ_g and int(r[3]) == p[2] and int(r[4]) == p[3] for r in GB)]
    print("Gebaeude stehen auf %d von %d Plaetzen" % (len(ok), len(stehen)), flush=True)
    if not ok:
        return datei
    for i in range(0, len(kombi), len(ok)):
        teil = list(zip(ok, kombi[i:i + len(ok)], strict=False))  # letzter Schub kann kuerzer sein
        leeren()
        lauf = []
        for (sx, _y, gx, gy), (d, g, ohne) in teil:
            vx, hx = gx + b - 1, gx            # Vorder- und Hinterkante (x)
            ly = gy + b // 2                     # Mittelzeile des Gebaeudes
            if ohne:                             # d = Spanne Schuetze -> Ziel, auf freiem Boden 8 Zeilen tiefer
                ly += 8
                xs, xz = sx - 1, sx - 1 - d
            else:
                xs, xz = vx + d, hx - g
            # setzeEinheit stellt 1 Feld weiter in x und y (gemessen 17.10., wieder 22.11.: gesetzt (197,224) -> steht (198,225)) -
            # darum je -1, und die echte Stelle steht unten in steht_*
            ss = [setze(2, schuetze, xs - 1, ly - 1), setze(2, schuetze, xs - 1, ly)]
            a = setze(1, ziel, xz - 1, ly - 1)
            lauf.append(dict(d=d, g=g, b=b, ohne_gebaeude=ohne, spanne=xs - xz, gebaeude=typ_g, ort_gebaeude=(gx, gy), ort_schuetzen=(xs, ly),
                             ort_ziel=(xz, ly), schuetzen=ss, ziel_nr=a, treffer=[], tot=None))
        t0, L = lage()
        for r in lauf:
            r["steht_ziel"] = [(L[n]["x"], L[n]["y"]) for n in [r["ziel_nr"]] if n in L]
            r["steht_schuetzen"] = [(L[n]["x"], L[n]["y"]) for n in r["schuetzen"] if n in L]
        vor = {r["ziel_nr"]: (L.get(r["ziel_nr"]) or {}).get("leben", 0) for r in lauf}
        voll = dict(vor)
        t = t0
        while t - t0 < ticks and any(r["tot"] is None for r in lauf):
            time.sleep(0.05)
            t, L = lage()
            for r in lauf:
                if r["tot"] is not None:
                    continue
                e = L.get(r["ziel_nr"])
                if e is None or e["besitzer"] != 1:
                    r["tot"] = t - t0
                elif e["leben"] < vor[r["ziel_nr"]]:
                    r["treffer"].append((t - t0, vor[r["ziel_nr"]] - e["leben"], (e["x"], e["y"])))
                    vor[r["ziel_nr"]] = e["leben"]
        for r in lauf:
            e = L.get(r["ziel_nr"])
            r.update(leben_voll=voll[r["ziel_nr"]], leben_ende=vor[r["ziel_nr"]], ziel_ende=(e["x"], e["y"]) if e else None, ticks=t - t0)
            io.open(datei, "a", encoding="utf-8").write(json.dumps(r) + chr(10))
            print("%s d=%2d g=%2d (Spanne %2d) Ziel steht %s Schuetzen %s: Treffer %d, erster %s, tot %s, Ziel Ende %s" % (
                "OHNE" if r["ohne_gebaeude"] else "MIT ", r["d"], r["g"], r["spanne"], r["steht_ziel"], r["steht_schuetzen"], len(r["treffer"]), r["treffer"][0][0] if r["treffer"] else None, r["tot"], r["ziel_ende"]),
                flush=True)
    leeren()
    return datei


TYPNAME = {22: "Bogen", 23: "Armbrust", 24: "Speer", 25: "Pike", 26: "Streitkolben", 27: "Schwert", 28: "Ritter",
           70: "arab. Bogen", 71: "Sklave", 72: "Schleuder", 73: "Assassine", 74: "Pferdebogen", 75: "arab. Schwert",
           76: "Feuerwerfer"}


def duell(a_typ, d_typ, abstand=3, ticks=1500, gegen=True):
    """Reihe F (19.10.2026, Daniel: "die lassen sich einfach angreifen und koennen nicht evaluieren, wann ein Counter sich
    lohnt - die Staerkewerte je Einheit vorher im Editor messen"): eine eigene Einheit a_typ (Spieler 1) und eine feindliche
    d_typ (Spieler 2) im Abstand `abstand`, beide bekommen den Angriffsbefehl auf die andere (gegen=False: nur unsere).
    Gemessen je Seite: volles Leben, erster eigener Treffer, Schaden je Takt solange beide leben, Sieger, Dauer, Restleben."""
    leeren()
    y = SCHUETZE[1] - 1
    a = setze(1, a_typ, 200, y)
    d = setze(2, d_typ, 200 + abstand, y)
    sende([{"player": 1, "angriff": {"einheiten": [a], "ziel": d}}], bis="ANGRIFF")
    befohlen_d = None
    if gegen:
        z = sende([{"player": 2, "angriff": {"einheiten": [d], "ziel": a}}], bis="ANGRIFF")
        befohlen_d = any("ANGRIFF" in s for s in z)
    t0, L = lage()
    la0 = L[a]["leben"] if a in L else None
    ld0 = L[d]["leben"] if d in L else None
    reihe = []
    t = t0
    while t - t0 < ticks:
        time.sleep(0.05)
        t, L = lage()
        ea, ed = L.get(a), L.get(d)
        la = ea["leben"] if ea and ea["besitzer"] == 1 else 0
        ld = ed["leben"] if ed and ed["besitzer"] == 2 else 0
        abst = max(abs(ea["x"] - ed["x"]), abs(ea["y"] - ed["y"])) if la and ld else None
        reihe.append((t - t0, la, ld, abst, ea and ea["zustand"], ed and ed["zustand"]))
        if not la or not ld:
            break

    def seite(i, voll):
        """Schaden an Seite i (1 = unsere, 2 = feindliche): erster Treffer und Rate bis zum Ende (oder Tod einer Seite)."""
        erst = next((z[0] for z in reihe if z[i] < voll), None)
        if erst is None:
            return None, 0.0
        ende = reihe[-1]
        verlust = voll - ende[i]
        return erst, verlust / float(max(1, ende[0] - erst))
    erst_a, rate_an_a = seite(1, la0)
    erst_d, rate_an_d = seite(2, ld0)
    ende = reihe[-1]
    sieger = "a" if ende[1] and not ende[2] else "d" if ende[2] and not ende[1] else "keiner"
    return {"a_typ": a_typ, "d_typ": d_typ, "abstand": abstand, "gegenbefehl": befohlen_d, "leben_a": la0, "leben_d": ld0,
            "a_trifft_ab": erst_d, "d_trifft_ab": erst_a, "schaden_a_an_d_je_takt": rate_an_d, "schaden_d_an_a_je_takt": rate_an_a,
            "sieger": sieger, "dauer": ende[0], "rest_a": ende[1], "rest_d": ende[2], "reihe": reihe}


def reihe_duell(arg):
    eigene = [int(x) for x in arg.get("eigene", "24,26,75,22,70,73").split(",")]
    feinde = [int(x) for x in arg.get("feinde", "22,23,70,71,72,73,75,76,24,26").split(",")]
    datei = os.path.join(D, "editor_duell_%s.jsonl" % time.strftime("%Y%m%d_%H%M%S"))
    print("Ergebnis ->", os.path.abspath(datei), flush=True)
    for at in eigene:
        for dt in feinde:
            for w in range(int(arg.get("wdh", 1))):
                r = duell(at, dt, int(arg.get("abstand", 3)), int(arg.get("ticks", 1500)), arg.get("gegen", "ja") == "ja")
                r["wdh"] = w + 1
                io.open(datei, "a", encoding="utf-8").write(json.dumps(r) + chr(10))
                print("%-13s gegen %-13s: Leben %s/%s, trifft ab %s/%s, Schaden je Takt %.1f / %.1f, Sieger %s nach %d, Rest %s/%s%s" % (
                    TYPNAME.get(at, at), TYPNAME.get(dt, dt), r["leben_a"], r["leben_d"], r["a_trifft_ab"], r["d_trifft_ab"],
                    r["schaden_a_an_d_je_takt"], r["schaden_d_an_a_je_takt"], r["sieger"], r["dauer"], r["rest_a"], r["rest_d"],
                    "" if r["gegenbefehl"] else " (Gegenbefehl ohne Quittung)"), flush=True)
    leeren()
    return datei


def auswerten(datei):
    zeilen = [json.loads(z) for z in io.open(datei, encoding="utf-8")]
    for typ in sorted({z["typ"] for z in zeilen}):
        rz = sorted((z for z in zeilen if z["typ"] == typ), key=lambda z: -z["abstand"])
        grenze = max((z["abstand"] for z in rz if z["erster_treffer"]), default=None)
        print("%s: groesster Abstand mit Schaden %s | %s" % (NAMEN.get(typ, typ), grenze, ", ".join(
            "D%d:%s" % (z["abstand"], "%.1f" % z["rate_je_tick"] if z["rate_je_tick"] is not None else "0") for z in rz)))


def main():
    was = sys.argv[1] if len(sys.argv) > 1 else "abstand"
    if was == "auswerten":
        auswerten(sys.argv[2])
        return
    arg = dict(a.split("=", 1) for a in sys.argv[2:] if "=" in a)
    if was == "abstand":
        auswerten(reihe_abstand(arg))
    elif was == "kette":
        reihe_kette(arg)
    elif was == "spaeher":
        reihe_spaeher(arg)
    elif was == "gebaeude":
        reihe_gebaeude(arg)
    elif was == "deckung":
        reihe_deckung(arg)
    elif was == "raster":
        reihe_raster(arg)
    elif was == "duell":
        reihe_duell(arg)


if __name__ == "__main__":
    main()
