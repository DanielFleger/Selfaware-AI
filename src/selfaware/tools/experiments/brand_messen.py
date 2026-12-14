# -*- coding: utf-8 -*-
"""Sandkasten-Messung 3 (Plan B1, Blatt SAI_2026-11-24_plan-lord-brandschutz.html; Daniel 24.11.2026 19:56 "zerstöre unsere eigenen gebäude
wenn diese zu lange brennen bzw. wenn es gerade möglich ist zerstöre sie sofort damit das feuer sich nicht ausbreitet", 20:30 "Ja,
Sandkasten starten").

Je Lauf an einem eigenen Platz: Holzfaellerhuette A (Spieler 1, Bau 51, 3x3) und zwei Nachbarhuetten N2 (2 Felder Luecke) und N6 (6 Felder
Luecke) rechts daneben. Ein feindlicher Sklave (71, Spieler 2) greift A an (L177: zuendet nach ~165-234 Takten). Sobald A brennt
(Spalte feuer > 0), wird der Sklave entfernt - danach wirkt nur noch das Feuer.
  Variante "lassen": nichts tun.
  Variante "abreissen": A im ersten Brandtakt abreissen (Spielbefehl abreissen, Rueckgabe-Anteil wie der Knopf).
Gemessen MESS Takte ab dem ersten Brandtakt: Brandbeginn je Nachbar, welche Huetten am Ende stehen, groesste Zahl Bodenfeuer-Felder,
Antwort des Spiels auf den Abriss. Vorher festgelegt: "abreissen hilft", wenn in der Variante abreissen weniger Nachbarn Feuer fangen
als bei lassen (Summe ueber die Wiederholungen).

Nur im Sandkasten (shc editor). Aufruf: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.brand_messen <ergebnis.jsonl> [wdh=2]
"""

import io
import json
import os
import sys
import time

from selfaware.tools.experiments import editor_messen as E

E.K.PARTNER = True
MAPPER, B = 51, 3
MESS = 1500
ZUENDEN_BIS = 900  # so lange darf der Sklave brauchen (L177: 165-234 Takte)
LUECKEN = {"N2": 2, "N6": 6}
# Reihe "soeldner" (Daniel 19:56: Soeldnerlager brennt durch und steckt die nachgebauten Haeuser an): Soeldnerposten (Bau 86, 5x5) mit
# Wohnhuetten (Bau 54, 4x4) direkt daneben (rechts 0 Felder Luecke), darueber 1 Feld, links 3 Felder (darunter liegt der Vorplatz)
REIHEN = {
    "huette": {
        "a": (MAPPER, B),
        "n": (MAPPER, B),
        "nachbarn": lambda x, y: {k: (x + B + luecke, y) for k, luecke in LUECKEN.items()},
        "sklave": lambda x, y: (x - 3, y + 1),
    },
    "soeldner": {
        "a": (86, 5),
        "n": (54, 4),
        "nachbarn": lambda x, y: {"N0": (x + 5, y), "N1": (x, y - 5), "N3": (x - 7, y)},
        "sklave": lambda x, y: (x + 11, y + 2),
    },
}


def gebaeude():
    """{nr: Zeile} aus dem Lagebild (nr besitzer typ x y leben uid erreichbar vorrat grenze verbund ware feuer ex ey)."""
    t, L = E.lage()
    z = io.open(os.path.join(E.K.ABZUG, "gebaeude.txt"), encoding="utf-8").read().splitlines()
    kopf = z[0].split()
    return (
        t,
        L,
        {
            int(r.split()[0]): dict(zip(kopf, map(int, r.split()), strict=False))
            for r in z[1:]
            if r.strip()
        },
    )


def bodenfeuer():
    try:
        return sum(
            1
            for r in io.open(os.path.join(E.K.ABZUG, "feuer.txt"), encoding="utf-8")
            .read()
            .splitlines()[1:]
            if r.strip()
        )
    except OSError:
        return None


def huette_an(x, y, mapper=MAPPER, b=B):
    E.sende(
        [{"setzeGebaeude": {"spieler": 1, "x": x, "y": y, "mapper": mapper, "groesse": b}}],
        bis="SETZE GEBAEUDE",
    )


def nummer_bei(G, x, y):
    return next(
        (n for n, g in G.items() if g["besitzer"] == 1 and (g["x"], g["y"]) == (x, y)), None
    )


def lauf(variante, ort, reihe="huette"):
    x, y = ort
    R = REIHEN[reihe]
    plaetze = {"A": (x, y), **R["nachbarn"](x, y)}
    for k, p in plaetze.items():
        huette_an(*p, *(R["a"] if k == "A" else R["n"]))
    t, L, G = gebaeude()
    nr = {k: nummer_bei(G, *p) for k, p in plaetze.items()}
    if None in nr.values():
        return {"variante": variante, "ort": ort, "ungueltig": "Huetten fehlen %s" % nr}
    sklave = E.setze(2, 71, *R["sklave"](x, y))
    E.sende([{"player": 2, "angriff": {"einheiten": [sklave], "gebaeude": nr["A"]}}], bis="ANGRIFF")
    t0 = t
    while True:
        time.sleep(0.05)
        t, L, G = gebaeude()
        if (G.get(nr["A"]) or {}).get("feuer", 0) > 0 or t - t0 > ZUENDEN_BIS:
            break
    if (G.get(nr["A"]) or {}).get("feuer", 0) <= 0:
        return {
            "variante": variante,
            "ort": ort,
            "ungueltig": "A brennt nach %d Takten nicht" % (t - t0),
        }
    tb = t
    E.sende([{"toeteAlle": 2}], bis="TOETE ALLE")
    antwort = None
    if variante == "abreissen":
        antwort = [
            z
            for z in E.sende(
                [{"player": 1, "abreissen": {"nr": nr["A"]}}], bis="QUITTUNG", warte=2.0
            )
            if "ABREISS" in z.upper() or "abgerissen" in z
        ][:3]
    brand_ab = {"A": 0}
    max_boden, reihe = 0, []
    while t - tb < MESS:
        time.sleep(0.1)
        t, L, G = gebaeude()
        for k, n in nr.items():
            g = G.get(n)
            if g and g["besitzer"] == 1 and g.get("feuer", 0) > 0 and k not in brand_ab:
                brand_ab[k] = t - tb
        b = bodenfeuer()
        if b is not None:
            max_boden = max(max_boden, b)
        reihe.append((t - tb, {k: (G.get(n) or {}).get("feuer", -1) for k, n in nr.items()}, b))
    steht = {
        k: bool(G.get(n) and G[n]["besitzer"] == 1 and (G[n]["x"], G[n]["y"]) == plaetze[k])
        for k, n in nr.items()
    }
    return {
        "variante": variante,
        "reihe": reihe,
        "ort": ort,
        "zuenden_takte": tb - t0,
        "abriss_antwort": antwort,
        "brand_ab": brand_ab,
        "nachbarn_mit_feuer": sorted(k for k in brand_ab if k != "A"),
        "steht_am_ende": steht,
        "bodenfeuer_max": max_boden,
        "verlauf": reihe[::10],
    }


def main(ziel, wdh="2", reihe="huette"):
    from selfaware.game.ucp import shc

    shc.ansicht_als(1)
    E.leeren()
    orte = [(150 + 140 * (reihe != "huette"), 130 + 45 * i) for i in range(2 * int(wdh))]
    for i, ort in enumerate(orte):
        variante = ("lassen", "abreissen")[i % 2]
        r = lauf(variante, ort, reihe)
        r["wdh"] = i // 2 + 1
        io.open(ziel, "a", encoding="utf-8").write(json.dumps(r, ensure_ascii=False) + "\n")
        print(
            "%-9s %s: %s"
            % (
                variante,
                ort,
                r.get("ungueltig")
                or "zuenden %d Takte, Nachbarn mit Feuer %s (ab %s), steht %s, Bodenfeuer max %s, Abriss %s"
                % (
                    r["zuenden_takte"],
                    r["nachbarn_mit_feuer"],
                    r["brand_ab"],
                    r["steht_am_ende"],
                    r["bodenfeuer_max"],
                    r["abriss_antwort"],
                ),
            ),
            flush=True,
        )
    E.leeren()


if __name__ == "__main__":
    main(*sys.argv[1:])
