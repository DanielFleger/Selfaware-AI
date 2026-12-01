"""How densely do units stand? (Daniel 22.11.2026 20:05 "was wenn ... sich einheiten auf einen punkt stacken?", 20:15 "Ja, beides").

Sandbox only (shc.editor). Two series per group size, spearmen (type 24) of player 1, nothing hostile on the map:
- punkt: all get ONE move order to the same tile; when every unit kept its tile for RUHE ticks, each unit's tile is read.
- angriff: all attack a woodcutter hut (mapper 51, 3x3) of player 2; tiles are read every poll while the hut loses life, the snapshot
  with the most units next to the hut counts.
Per case: units, occupied tiles, max units on one tile, units per occupied tile, largest Chebyshev distance to the target tile / hut,
units not adjacent to the hut. One JSON line per case.

Run: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.stapel_messen <ergebnis.jsonl> [groessen=1,3,7,12]
"""

import collections
import io
import json
import os
import sys
import time

from selfaware.tools.experiments import editor_messen as E

SPEER = 24
RUHE = 60
HUETTE = 51


def _setze_reihe(n, x0, y0):
    nr = []
    for i in range(n):
        k = E.setze(1, SPEER, x0 + i % 4, y0 + i // 4)
        if k is not None:
            nr.append(k)
    return nr


def _felder(L, nr):
    return {k: (L[k]["x"], L[k]["y"]) for k in nr if k in L and L[k]["besitzer"] == 1}


def _kennzahlen(f, ziel=None, rechteck=None):
    je = collections.Counter(f.values())
    aus = {
        "einheiten": len(f),
        "felder": len(je),
        "max_je_feld": max(je.values()) if je else 0,
        "je_feld": round(len(f) / len(je), 2) if je else None,
        "felder_liste": sorted(je.items()),
    }
    if ziel:
        aus["abstand_max"] = max(max(abs(x - ziel[0]), abs(y - ziel[1])) for x, y in f.values())
    if rechteck:
        x0, y0, x1, y1 = rechteck

        def d(p):
            dx = max(x0 - p[0], 0, p[0] - x1)
            dy = max(y0 - p[1], 0, p[1] - y1)
            return max(dx, dy)

        aus["abstand_huette"] = sorted(collections.Counter(d(p) for p in f.values()).items())
        aus["nicht_daneben"] = sum(1 for p in f.values() if d(p) > 1)
    return aus


def punkt(n, ziel=(200, 200), ticks=1500):
    E.leeren()
    nr = _setze_reihe(n, ziel[0] - 25, ziel[1] - 2)
    E.sende(
        [{"player": 1, "angriff": {"einheiten": nr, "lauf": [ziel[0], ziel[1]]}}], bis="ANGRIFF"
    )
    t0, L = E.lage()
    alt, seit, t = _felder(L, nr), t0, t0
    while t - t0 < ticks:
        time.sleep(0.2)
        t, L = E.lage()
        f = _felder(L, nr)
        if f != alt:
            alt, seit = f, t
        elif t - seit >= RUHE and all(
            max(abs(p[0] - ziel[0]), abs(p[1] - ziel[1])) < 20 for p in f.values()
        ):
            break
    return dict(
        reihe="punkt",
        n=n,
        gesetzt=len(nr),
        ziel=ziel,
        takte=t - t0,
        ruhig=t - seit >= RUHE,
        **_kennzahlen(alt, ziel=ziel),
    )


def angriff(n, ort=(200, 200), ticks=1500):
    E.leeren()
    gx, gy = ort
    antwort = [
        z
        for z in E.sende(
            [{"setzeGebaeude": {"spieler": 2, "x": gx, "y": gy, "mapper": HUETTE, "groesse": 3}}],
            bis="SETZE GEBAEUDE",
        )
        if "SETZE GEBAEUDE" in z
    ]
    E.sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
    G = [
        r.split()
        for r in io.open(os.path.join(E.K.ABZUG, "gebaeude.txt"), encoding="utf-8")
        .read()
        .splitlines()[1:]
        if r.strip()
    ]
    zeile = next(
        (r for r in G if int(r[1]) == 2 and abs(int(r[3]) - gx) <= 1 and abs(int(r[4]) - gy) <= 1),
        None,
    )
    if zeile is None:
        return dict(reihe="angriff", n=n, fehler="Huette nicht gefunden", antwort=antwort)
    gn, hx, hy = int(zeile[0]), int(zeile[3]), int(zeile[4])
    rechteck = (hx, hy, hx + 2, hy + 2)
    nr = _setze_reihe(n, hx - 25, hy)
    E.sende([{"player": 1, "angriff": {"einheiten": nr, "gebaeude": gn}}], bis="ANGRIFF")
    t0, L = E.lage()
    t, best, best_t = t0, None, None
    while t - t0 < ticks:
        time.sleep(0.2)
        t, L = E.lage()
        f = _felder(L, nr)
        k = _kennzahlen(f, rechteck=rechteck)
        dabei = len(f) - k["nicht_daneben"]
        if best is None or dabei > best[0]:
            best, best_t = (dabei, k), t - t0
        Gn = [
            r.split()
            for r in io.open(os.path.join(E.K.ABZUG, "gebaeude.txt"), encoding="utf-8")
            .read()
            .splitlines()[1:]
            if r.strip()
        ]
        if not any(int(r[0]) == gn for r in Gn):
            break
    return dict(
        reihe="angriff",
        n=n,
        gesetzt=len(nr),
        huette=rechteck,
        takt_bild=best_t,
        takte=t - t0,
        **(best[1] if best else {}),
    )


def _warte_ruhig(nr, ziel, ticks):
    t0, L = E.lage()
    alt, seit, t = _felder(L, nr), t0, t0
    while t - t0 < ticks:
        time.sleep(0.2)
        t, L = E.lage()
        f = _felder(L, nr)
        if f != alt:
            alt, seit = f, t
        elif t - seit >= RUHE and all(
            max(abs(p[0] - ziel[0]), abs(p[1] - ziel[1])) < 20 for p in f.values()
        ):
            break
    return alt, t - t0, t - seit >= RUHE


NACHEINANDER = False


def _einzeln(nr, auftrag):
    # Daniel 20:25 "wenn du die gruppengroesse auf 1 laesst dann sind sie alle auf dem selben ziel": je Einheit ein eigener Befehl.
    # NACHEINANDER: jeder Befehl in einer eigenen Sendung (Gegenprobe 20:30: verteilt erst die Menge oder das Paket?)
    if NACHEINANDER:
        for k in nr:
            E.sende([{"player": 1, "angriff": dict(einheiten=[k], **auftrag)}], bis="ANGRIFF")
    else:
        E.sende(
            [{"player": 1, "angriff": dict(einheiten=[k], **auftrag)} for k in nr], bis="ANGRIFF"
        )


def punkt_einzeln(n, ziel=(200, 200), ticks=1500):
    E.leeren()
    nr = _setze_reihe(n, ziel[0] - 25, ziel[1] - 2)
    _einzeln(nr, {"lauf": [ziel[0], ziel[1]]})
    f, takte, ruhig = _warte_ruhig(nr, ziel, ticks)
    return dict(
        reihe="punkt_einzeln",
        n=n,
        gesetzt=len(nr),
        ziel=ziel,
        takte=takte,
        ruhig=ruhig,
        **_kennzahlen(f, ziel=ziel),
    )


def angriff_einzeln(n, ort=(200, 200), ticks=3000, mapper=HUETTE, groesse=3):
    """Wie der Kern: je Einheit ein Laufbefehl auf dasselbe Feld neben der Huette, dann je Einheit ein Angriffsbefehl. Verlauf der
    belegten Felder waehrend des Angriffs (Daniel 20:25: "verteilen sie sich danach eben neu drumherum und stacken sich")."""
    E.leeren()
    gx, gy = ort
    antwort = [
        z
        for z in E.sende(
            [
                {
                    "setzeGebaeude": {
                        "spieler": 2,
                        "x": gx,
                        "y": gy,
                        "mapper": mapper,
                        "groesse": groesse,
                    }
                }
            ],
            bis="SETZE GEBAEUDE",
        )
        if "SETZE GEBAEUDE" in z
    ]
    E.sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
    G = [
        r.split()
        for r in io.open(os.path.join(E.K.ABZUG, "gebaeude.txt"), encoding="utf-8")
        .read()
        .splitlines()[1:]
        if r.strip()
    ]
    zeile = next(
        (r for r in G if int(r[1]) == 2 and abs(int(r[3]) - gx) <= 1 and abs(int(r[4]) - gy) <= 1),
        None,
    )
    if zeile is None:
        return dict(reihe="angriff_einzeln", n=n, fehler="Huette nicht gefunden", antwort=antwort)
    gn, hx, hy = int(zeile[0]), int(zeile[3]), int(zeile[4])
    rechteck = (hx, hy, hx + groesse - 1, hy + groesse - 1)
    stand = (hx - 1, hy + groesse // 2)
    nr = _setze_reihe(n, hx - 25, hy)
    _einzeln(nr, {"lauf": [stand[0], stand[1]]})
    f, takte_lauf, ruhig = _warte_ruhig(nr, stand, ticks)
    vorher = _kennzahlen(f, ziel=stand, rechteck=rechteck)
    _einzeln(nr, {"gebaeude": gn})
    t0, L = E.lage()
    t, verlauf, enger, wechsel = t0, [], None, []
    while t - t0 < ticks:
        time.sleep(0.2)
        t, L = E.lage()
        k = _kennzahlen(_felder(L, nr), rechteck=rechteck)
        verlauf.append((t - t0, k["felder"], k["max_je_feld"], k["nicht_daneben"]))
        if not wechsel or wechsel[-1][1] != k["felder_liste"]:
            wechsel.append((t - t0, k["felder_liste"]))  # jede Aenderung der Aufstellung mit Takt
        if k["einheiten"] and (enger is None or k["felder"] < enger[1]["felder"]):
            enger = (t - t0, k)
        Gn = [
            r.split()
            for r in io.open(os.path.join(E.K.ABZUG, "gebaeude.txt"), encoding="utf-8")
            .read()
            .splitlines()[1:]
            if r.strip()
        ]
        if not any(int(r[0]) == gn for r in Gn):
            break
    letzt = verlauf[-2] if len(verlauf) > 1 else (verlauf[-1] if verlauf else None)
    return dict(
        reihe="angriff_einzeln",
        n=n,
        gesetzt=len(nr),
        huette=rechteck,
        stand=stand,
        takte_lauf=takte_lauf,
        ruhig=ruhig,
        vor_angriff=vorher,
        engster=enger,
        kurz_vor_fall=letzt,
        takte=t - t0,
        verlauf=verlauf[::5],
        wechsel=wechsel,
        mapper=mapper,
        ende_leben=_leben(gn),
    )


def _leben(gn):
    G = [
        r.split()
        for r in io.open(os.path.join(E.K.ABZUG, "gebaeude.txt"), encoding="utf-8")
        .read()
        .splitlines()[1:]
        if r.strip()
    ]
    return next((int(r[5]) for r in G if int(r[0]) == gn), 0)


def speicher_einzeln(n, ort=(200, 200)):
    # Kornspeicher (Mapper 80, 4x4) haelt laenger als die Huette (Daniel 20:27 "wann sie wie aussplitten")
    return dict(angriff_einzeln(n, ort, mapper=80, groesse=4), reihe="speicher_einzeln")


def punkt_nacheinander(n, ort=(200, 200)):
    global NACHEINANDER
    NACHEINANDER = True
    try:
        return dict(punkt_einzeln(n, ort), reihe="punkt_nacheinander")
    finally:
        NACHEINANDER = False


def main(
    ziel, groessen="1,3,7,12", reihen="punkt,angriff", spalte="0", y_punkt="170", y_angriff="330"
):
    # jeder Fall auf eigenem Platz: am Ziel eines Falls liegen danach Tote, dort laesst sich kein Gebaeude setzen (Rauchprobe 20:27)
    alle = {
        "punkt": punkt,
        "angriff": angriff,
        "punkt_einzeln": punkt_einzeln,
        "angriff_einzeln": angriff_einzeln,
        "speicher_einzeln": speicher_einzeln,
        "punkt_nacheinander": punkt_nacheinander,
    }
    for i, n in enumerate([int(x) for x in groessen.split(",")], int(spalte)):
        for name in reihen.split(","):
            f = alle[name]
            ort = (120 + 45 * i, int(y_punkt) if name.startswith("punkt") else int(y_angriff))
            erg = f(n, ort)
            print(json.dumps(erg, ensure_ascii=False), flush=True)
            with io.open(ziel, "a", encoding="utf-8") as d:
                d.write(json.dumps(erg, ensure_ascii=False) + "\n")


def wiederholen(ziel, faelle, abstand="45"):
    """Grenzfaelle wiederholen (20:31): faelle = "speicher_einzeln:9,punkt_einzeln:12,..." - jeder Fall auf einem eigenen freien Platz
    (sichtformel_lauf.plaetze: kein Gebaeude im Umkreis 40, innerhalb der Karte)."""
    from selfaware.tools.experiments.sichtformel_lauf import plaetze

    alle = {"punkt_einzeln": punkt_einzeln, "speicher_einzeln": speicher_einzeln}
    # die Einheiten starten 25 Felder links vom Platz - der Start muss auch in der Karte liegen
    orte = [o for o in plaetze(abstand=int(abstand), rand=30) if o[0] - 25 >= abs(o[1] - 200) + 30]
    liste = [(f.split(":")[0], int(f.split(":")[1])) for f in faelle.split(",")]
    if len(orte) < len(liste):
        raise SystemExit("nur %d freie Plaetze fuer %d Faelle" % (len(orte), len(liste)))
    for (name, n), ort in zip(liste, orte[: len(liste)], strict=True):
        erg = dict(alle[name](n, ort), platz=ort)
        print(json.dumps(erg, ensure_ascii=False), flush=True)
        with io.open(ziel, "a", encoding="utf-8") as d:
            d.write(json.dumps(erg, ensure_ascii=False) + "\n")


def arbeiter(ziel, abstaende="1,2,3,4,5,6,8", ticks="500", art="3", mit_huette="1", anlauf="0"):
    """Kern 139 (Daniel 21:09 "Ja, bauen und messen"; Lauf 132 Takt 4847: Arbeiter 277 traf Speertraeger 218 aus 2 Feldern): ab welchem
    Abstand greift ein Arbeiter (Art 3, Holzfaeller, Gegner) einen still stehenden Speertraeger an - und wer beginnt? Je Abstand ein eigener
    Platz: auf Wunsch eine Holzfaellerhuette des Gegners, der Arbeiter daneben, der Speertraeger d Felder weiter (waagerecht). Aufgezeichnet:
    erster Takt, an dem einer den anderen als Ziel hat (zieleinheit) oder Leben verliert, kleinster Abstand, Zustaende."""
    from selfaware.tools.experiments.sichtformel_lauf import plaetze

    orte = [o for o in plaetze(abstand=45, rand=30) if o[0] - 25 >= abs(o[1] - 200) + 30]
    liste = [int(x) for x in abstaende.split(",")]
    if len(orte) < len(liste):
        raise SystemExit("nur %d freie Plaetze fuer %d Abstaende" % (len(orte), len(liste)))
    for d, (x, y) in zip(liste, orte[: len(liste)], strict=True):
        E.leeren()
        if mit_huette == "1":
            E.sende(
                [
                    {
                        "setzeGebaeude": {
                            "spieler": 2,
                            "x": x - 4,
                            "y": y - 1,
                            "mapper": HUETTE,
                            "groesse": 3,
                        }
                    }
                ],
                bis="SETZE GEBAEUDE",
            )
        a = E.setze(2, int(art), x - 1, y - 1)
        # anlauf: der Speertraeger startet 6 Felder weg und laeuft auf d heran - so sieht man, wer zuerst zielt (21:14)
        s = E.setze(1, SPEER, x - 1 + (6 if anlauf == "1" else d), y - 1)
        if anlauf == "1" and s is not None:
            E.sende(
                [{"player": 1, "angriff": {"einheiten": [s], "lauf": [x - 1 + d, y - 1]}}],
                bis="ANGRIFF",
            )
        t0, L = E.lage()
        aus = {
            "reihe": "arbeiter_anlauf" if anlauf == "1" else "arbeiter",
            "abstand_soll": d,
            "platz": (x, y),
            "arbeiter": a,
            "speer": s,
            "art": int(art),
            "huette": mit_huette == "1",
        }
        if a is None or s is None or a not in L or s not in L:
            aus["fehler"] = "nicht gesetzt"
        else:
            la, ls = L[a]["leben"], L[s]["leben"]
            aus["start"] = {
                "arbeiter": (L[a]["x"], L[a]["y"], L[a]["zustand"]),
                "speer": (L[s]["x"], L[s]["y"], L[s]["zustand"]),
            }
            ereig, dmin, t = [], 99, t0
            while t - t0 < int(ticks):
                time.sleep(0.2)
                t, L = E.lage()
                if a not in L or s not in L:
                    ereig.append((t - t0, "einer weg"))
                    break
                ea, es = L[a], L[s]
                dmin = min(dmin, max(abs(ea["x"] - es["x"]), abs(ea["y"] - es["y"])))
                for wer, e, ander in (("arbeiter", ea, s), ("speer", es, a)):
                    if e["zieleinheit"] == ander and not any(x[1] == wer + " zielt" for x in ereig):
                        ereig.append((t - t0, wer + " zielt", (e["x"], e["y"]), e["zustand"]))
                if ea["leben"] < la:
                    ereig.append((t - t0, "arbeiter verliert %d" % (la - ea["leben"])))
                    la = ea["leben"]
                if es["leben"] < ls:
                    ereig.append((t - t0, "speer verliert %d" % (ls - es["leben"])))
                    ls = es["leben"]
                if len(ereig) > 12:
                    break
            aus.update(
                ereignisse=ereig,
                abstand_min=dmin,
                ende_zustand={"arbeiter": ea["zustand"], "speer": es["zustand"]},
            )
        print(json.dumps(aus, ensure_ascii=False), flush=True)
        with io.open(ziel, "a", encoding="utf-8") as f:
            f.write(json.dumps(aus, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    if sys.argv[1] == "wiederholen":
        wiederholen(*sys.argv[2:])
    elif sys.argv[1] == "arbeiter":
        arbeiter(*sys.argv[2:])
    else:
        main(*sys.argv[1:])
