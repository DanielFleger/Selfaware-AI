# -*- coding: utf-8 -*-
"""Sandkasten-Messung 1 (Plan L1/L3, Blatt SAI_2026-11-24_plan-lord-brandschutz.html; Daniel 24.11.2026 20:30 "Ja, Sandkasten starten"):
welcher Befehl bewegt unseren Lord, waehrend er angegriffen wird?

Anlass Versuch 4 (24.11.): der Fluchtbefehl "halten" an den Lord (Takt 32.957) kam im Spiel nicht an - die Kettenpruefung sah nach 241
Takten kein neues Laufziel; der Lord stand beschossen und mit eigenem Ziel (Zustand 101, Zielart 3) weiter auf seinem Feld.

Je Versuch: Sandkasten leeren, Lord (Art 55, Spieler 1) bei LORD_ORT, Angreifer (Spieler 2) mit Angriffsbefehl auf ihn - Fall
"nahkampf": 3 Speertraeger (24) direkt daneben, Fall "beschuss": 3 Bogenschuetzen (22) 15 Felder weg. Nach KAMPF Takten der Fluchtbefehl
zum Punkt FLUCHT (40 Felder weg, vom Angreifer weg), Weg "halten" oder "laufen" (angriff.lauf, wie micro/tasks/lord.befehl_fuer).
Gemessen bis MESS Takte nach dem Befehl: Takt der ersten Bewegung auf das Ziel zu, Laufziel des Spiels, Abstand zum Ziel am Ende, Leben.
Vorher festgelegt (Totschlagtest): ein Weg "wirkt", wenn der Lord in allen 3 Wiederholungen nach MESS Takten mindestens 10 Felder naeher
am Ziel steht; "wirkt nicht", wenn in keiner.

Nur im Sandkasten (shc editor). Aufruf: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.lord_befehl_messen
  <ergebnis.jsonl> [wdh=3]
"""

import io
import json
import sys
import time

from selfaware.micro.tasks import lord as LM
from selfaware.tools.experiments import editor_messen as E

E.K.PARTNER = True  # wie die anderen Werkzeuge: der Kanal wird je Befehl geteilt (sonst sperrt die Meldung eines eben beendeten Aufrufs)

LORD_ORT = (200, 200)
FLUCHT = (160, 200)
KAMPF = 150
MESS = 400
FAELLE = {
    "nahkampf": (24, [(1, 0), (1, 1), (1, -1)]),
    "beschuss": (22, [(15, 0), (15, 2), (15, -2)]),
}


def schach(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def versuch(fall, weg, ich=1, sp=1):
    """ich: "ich" waehrend des Befehls - 1 wie im Sandkasten (der Mensch besitzt den Lord), 0 wie in der Lobby-Partie (Mensch kein Spieler;
    Versuch 4: HALTEN ... "Befehl angenommen 0")."""
    from selfaware.game.ucp import shc

    shc.ansicht_als(1)
    E.leeren()
    typ, rel = FAELLE[fall]
    if sp not in (1, 2):  # leeren() raeumt nur Spieler 1 und 2
        E.sende([{"toeteAlle": sp}], bis="TOETE ALLE")
    lord = E.setze(sp, LM.LORD, LORD_ORT[0] - 1, LORD_ORT[1] - 1)
    feinde = [E.setze(2, typ, LORD_ORT[0] + dx - 1, LORD_ORT[1] + dy - 1) for dx, dy in rel]
    if lord is None or None in feinde:
        return {
            "fall": fall,
            "weg": weg,
            "ungueltig": "setzen fehlgeschlagen",
            "lord": lord,
            "feinde": feinde,
        }
    E.sende([{"player": 2, "angriff": {"einheiten": feinde, "ziel": lord}}], bis="ANGRIFF")
    t0, L = E.lage()
    t = t0
    while t - t0 < KAMPF:
        time.sleep(0.05)
        t, L = E.lage()
    le = L.get(lord)
    if not le or le["besitzer"] != sp:
        return {"fall": fall, "weg": weg, "ungueltig": "Lord tot vor dem Befehl"}
    vor = {
        "x": le["x"],
        "y": le["y"],
        "leben": le["leben"],
        "zustand": le.get("zustand"),
        "laufx": le.get("laufx"),
        "laufy": le.get("laufy"),
    }
    d0 = schach((le["x"], le["y"]), FLUCHT)
    shc.ansicht_als(ich)
    antwort = E.sende(
        [dict(LM.befehl_fuer(weg, lord, FLUCHT), player=sp)], bis="QUITTUNG", warte=2.0
    )
    tb, L = E.lage()
    erste, reihe = None, []
    t = tb
    while t - tb < MESS:
        time.sleep(0.05)
        t, L = E.lage()
        le = L.get(lord)
        if not le or le["besitzer"] != sp:
            reihe.append((t - tb, None))
            break
        d = schach((le["x"], le["y"]), FLUCHT)
        reihe.append((t - tb, d, le["leben"], le.get("zustand"), le.get("laufx"), le.get("laufy")))
        if erste is None and d < d0:
            erste = t - tb
    letzte = next((r for r in reversed(reihe) if r[1] is not None), None)
    shc.ansicht_als(1)
    return {
        "fall": fall,
        "weg": weg,
        "ich": ich,
        "sp": sp,
        "vor_befehl": vor,
        "abstand_vorher": d0,
        "abstand_nachher": letzte[1] if letzte else None,
        "naeher": (d0 - letzte[1]) if letzte else None,
        "erste_bewegung_takt": erste,
        "lord_tot": reihe[-1][1] is None,
        "laufziel_ende": (letzte[4], letzte[5]) if letzte else None,
        "antwort": [
            z
            for z in antwort
            if "lord" in z.lower() or "ANGRIFF" in z or "HALT" in z or "angenommen" in z
        ][:4],
        "reihe": reihe[::10],
    }


def main(ziel, wdh="3"):
    for ich in (1, 0):
        for fall in FAELLE:
            for weg in LM.BEFEHLSWEGE:
                for i in range(int(wdh)):
                    r = versuch(fall, weg, ich)
                    r["wdh"] = i + 1
                    io.open(ziel, "a", encoding="utf-8").write(
                        json.dumps(r, ensure_ascii=False) + "\n"
                    )
                    text = r.get(
                        "ungueltig"
                    ) or "naeher %s Felder, erste Bewegung Takt %s, Laufziel %s, tot %s, %s" % (
                        r["naeher"],
                        r["erste_bewegung_takt"],
                        r["laufziel_ende"],
                        r["lord_tot"],
                        " ".join(r["antwort"])[-90:],
                    )
                    print("ich %d %-9s %-7s #%d: %s" % (ich, fall, weg, i + 1, text), flush=True)
    E.leeren()


if __name__ == "__main__":
    main(*sys.argv[1:])
