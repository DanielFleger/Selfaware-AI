# -*- coding: utf-8 -*-
"""Sandkasten-Messung 2 (Plan L2, Blatt SAI_2026-11-24_plan-lord-brandschutz.html; Daniel 24.11.2026 20:02 "ein lord sollte auf dem keep
bleiben", 20:30 "Ja, Sandkasten starten"): kann unser Lord auf den Bergfried, und kommen feindliche Speertraeger zu ihm?

1. Bergfried (Bau 61, 7x7) fuer Spieler 1 bei KEEP, Lord daneben.
2. Je Feld der Grundflaeche: nimmt das Spiel "halten" dorthin an (setDestinationForUnit 1/0)? (Sandkasten 24.11.: Ziel auf einer
   Huette -> 0.)
3. Ist ein Feld angenommen: Lord dorthin, warten bis er steht, dann 5 feindliche Speertraeger (24) mit Angriffsbefehl auf ihn;
   Lebensverlust ueber MESS Takte. Vergleich: derselbe Angriff auf den Lord auf freiem Boden (FREI).
Vorher festgelegt: "der Bergfried schuetzt", wenn der Lord oben in MESS Takten hoechstens ein Viertel des Lebensverlusts am Boden hat.

Nur im Sandkasten (shc editor). Aufruf: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.bergfried_messen <ergebnis.jsonl>
"""

import io
import json
import sys
import time

from selfaware.micro.tasks import lord as LM
from selfaware.tools.experiments import editor_messen as E

E.K.PARTNER = True
KEEP = (180, 180)
B = 7
MAPPER = 61
FREI = (230, 230)
MESS = 1000
LANG = 400  # Takte, die der Lord hoechstens zum Hinlaufen bekommt


def warte(takte):
    t0, L = E.lage()
    t = t0
    while t - t0 < takte:
        time.sleep(0.05)
        t, L = E.lage()
    return t, L


def angriff(lord, ort):
    """5 Speertraeger 2 Felder unter `ort`, Angriff auf den Lord; Leben vorher, nachher, Tod."""
    feinde = [E.setze(2, 24, ort[0] - 2 + i, ort[1] + 4) for i in range(5)]
    E.sende(
        [{"player": 2, "angriff": {"einheiten": [f for f in feinde if f], "ziel": lord}}],
        bis="ANGRIFF",
    )
    t0, L = E.lage()
    vor = L[lord]["leben"]
    t, reihe = t0, []
    while t - t0 < MESS:
        time.sleep(0.05)
        t, L = E.lage()
        e = L.get(lord)
        reihe.append(
            (t - t0, e["leben"] if e and e["besitzer"] == 1 else 0, (e["x"], e["y"]) if e else None)
        )
        if not e or e["besitzer"] != 1:
            break
    return {
        "leben_vor": vor,
        "leben_nach": reihe[-1][1],
        "verlust": vor - reihe[-1][1],
        "tot": reihe[-1][1] == 0,
        "feinde": feinde,
        "reihe": reihe[::20],
    }


def main(ziel):
    from selfaware.game.ucp import shc

    shc.ansicht_als(1)
    E.leeren()
    aus = {"keep": KEEP}
    z = E.sende(
        [
            {
                "setzeGebaeude": {
                    "spieler": 1,
                    "x": KEEP[0],
                    "y": KEEP[1],
                    "mapper": MAPPER,
                    "groesse": B,
                }
            }
        ],
        bis="SETZE GEBAEUDE",
    )
    aus["keep_gesetzt"] = [s[-80:] for s in z if "GEBAEUDE" in s]
    lord = E.setze(1, LM.LORD, KEEP[0] + B + 2, KEEP[1] + B + 2)
    angenommen = []
    for dy in range(B):
        for dx in range(B):
            p = (KEEP[0] + dx, KEEP[1] + dy)
            r = E.sende(
                [{"player": 1, "halten": {"nr": [lord], "x": p[0], "y": p[1]}}],
                bis="HALTEN",
                warte=1.5,
            )
            if any("angenommen 1" in s for s in r):
                angenommen.append(p)
    E.sende([{"player": 1, "halten": {"los": [lord]}}], bis="HALTEN")
    aus["felder_angenommen"] = angenommen
    print(
        "Bergfried %s: %d von %d Feldern angenommen: %s"
        % (aus["keep_gesetzt"], len(angenommen), B * B, angenommen),
        flush=True,
    )
    if angenommen:
        mitte = min(
            angenommen, key=lambda p: abs(p[0] - KEEP[0] - B // 2) + abs(p[1] - KEEP[1] - B // 2)
        )
        E.sende(
            [{"player": 1, "halten": {"nr": [lord], "x": mitte[0], "y": mitte[1]}}], bis="HALTEN"
        )
        t, L = warte(LANG)
        steht = (L[lord]["x"], L[lord]["y"]) if lord in L else None
        aus.update(oben_ziel=mitte, oben_steht=steht)
        aus["oben"] = angriff(lord, mitte)
        print(
            "oben: Ziel %s, steht %s, %s"
            % (mitte, steht, {k: v for k, v in aus["oben"].items() if k != "reihe"}),
            flush=True,
        )
    E.leeren()
    lord2 = E.setze(1, LM.LORD, FREI[0] - 1, FREI[1] - 1)
    warte(30)
    aus["boden"] = angriff(lord2, FREI)
    print("Boden: %s" % {k: v for k, v in aus["boden"].items() if k != "reihe"}, flush=True)
    E.leeren()
    io.open(ziel, "a", encoding="utf-8").write(json.dumps(aus, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
