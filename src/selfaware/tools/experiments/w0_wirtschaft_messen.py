# -*- coding: utf-8 -*-
"""Sandkasten W0 (Blatt SAI_2026-11-24_plan-wirtschaft.html; Daniel 24.11.2026 23:05 "Wir schlaefern einfach z.B. Eisenminen oder andere
gebaeude ein rekrutieren und lassen dann die bauern diese gebaeude wieder besetzen", 23:20 "Ja, so starten").

Sandkasten = der Spielstand "SAI V5 T51635" (echte Wirtschaft von Spieler 3), ohne Lenker, eingebaute KI von Spieler 3 aus. Nichts wird
gespeichert. Je Schritt laeuft das Spiel MESS Takte, gelesen wird alle ~50 Takte:
  A  Gegenprobe: nichts tun - Bauern am Feuer (availablePeasantsAtFire), Leute, Heer, Gold.
  B  Eisenmine (Laufzeit 5) und Steinbruch (20) schlafen legen (Spielbefehl 43 je Art), Schlaf-Byte lesen - dieselben Zahlen.
  C  je einen berittenen Bogenschuetzen (74) am Soeldnerposten anwerben, soweit Bauern da sind - Gold und Heer vorher/nachher.
  D  ein Fuenferpack jeder Waffe/Ruestung (Waren 17-24) am Markt kaufen (Spielbefehl 38 [0, ware]) - Gold und Bestand vorher/nachher.
  E  wecken (Spielbefehl 43 noch einmal) - Schlaf-Byte 0, Bauern am Feuer gehen zurueck an die Arbeit.
Vorher festgelegt: "Schlafen macht Bauern frei", wenn in B das Feuer um mindestens die halbe Arbeiterzahl der geschlafenen Gebaeude ueber
dem Wert von A liegt; "Wecken nimmt sie zurueck", wenn das Feuer in E wieder auf den Wert von A faellt.

Aufruf: SHC_INSTANZ=team-liga SHC_SPIELER=3 SHC_PARTNER=ja PYTHONPATH=src python -m selfaware.tools.experiments.w0_wirtschaft_messen <ziel.jsonl>
"""

import io
import json
import struct
import sys
import time

from selfaware.game.ucp import befehl as B
from selfaware.game.ucp import shc

B.PARTNER = True
SP = 3
SPIEL = "SAI V5 T51635"
PD = 0x0115BDF8 + SP * 0x39F4
FEUER, LEUTE, HEER, BESTAND = PD + 0x88, PD + 8576, PD + 0x53C, PD + 0x4D0
SCHLAF = 0x0115DF8C + SP * 0x39F4
ARTEN = {5: "Eisenmine", 20: "Steinbruch"}
ARBEITER_TABELLE = 0x005B8B58  # DAT_EmployeeCountPerBuildingType, 4 Bytes je Laufzeit-Art
WAFFEN = {
    17: "Bogen",
    18: "Armbrust",
    19: "Speer",
    20: "Pike",
    21: "Keule",
    22: "Schwert",
    23: "Lederruestung",
    24: "Metallruestung",
}
MESS = 600
SOELDNERPOSTEN = 8


def s32(w):
    return struct.unpack("<i", struct.pack("<I", w))[0]


def stand():
    r = shc.lesen([(FEUER, 1), (LEUTE, 1), (HEER, 1), (BESTAND, 25), (SCHLAF, 24)])
    waren = [s32(w) for w in r[BESTAND]]
    schlaf_roh = struct.pack("<24I", *r[SCHLAF])
    return {
        "tick": shc.zustand().get("tick"),
        "feuer": s32(r[FEUER][0]),
        "leute": s32(r[LEUTE][0]),
        "heer": s32(r[HEER][0]),
        "gold": waren[15],
        "waffen": {n: waren[w] for w, n in WAFFEN.items()},
        "schlaf": {n: schlaf_roh[a] for a, n in ARTEN.items()},
    }


def laufen(takte):
    t0 = shc.zustand()["tick"]
    shc.senden([{"pause": False}], 2.0)
    reihe = []
    while True:
        time.sleep(0.4)
        s = stand()
        reihe.append(s)
        if s["tick"] - t0 >= takte:
            break
    shc.senden([{"pause": True}], 2.0)
    return reihe


def eigene_gebaeude():
    """{laufzeit-art: [nr]} aus dem Abzug der Gebaeude (abzug_sp3/gebaeude.txt)."""
    import os

    # der Abzug wird nur auf Anfrage geschrieben (erster Lauf 23:22: Datei vom Partieende 23:09, kein Gebaeude von Spieler 3)
    shc.senden([{"player": SP, "lagebild": True}], 2.0, bis="LAGEBILD")
    p = os.path.join(B.ABZUG, "gebaeude.txt")
    z = io.open(p, encoding="utf-8").read().splitlines()
    kopf = z[0].split()
    aus = {}
    for r in z[1:]:
        if r.strip():
            g = dict(zip(kopf, map(int, r.split()), strict=False))
            if g.get("besitzer") == SP:
                aus.setdefault(g["typ"], []).append(g["nr"])
    return aus


def main(ziel):
    def schreib(schritt, **k):
        io.open(ziel, "a", encoding="utf-8").write(
            json.dumps(dict(schritt=schritt, **k), ensure_ascii=False) + "\n"
        )
        print(schritt, json.dumps(k, ensure_ascii=False)[:600], flush=True)

    print(shc.laden(SPIEL), flush=True)
    shc.ansicht_als(SP)
    # eingebaute KI von Spieler 3 aus - dieselben drei Stellen wie der Lenker (uebernehmen_start), Mensch-Eintrag zuerst
    for adr, wert in (
        (0x0191DE10 + SP * 4, 1),
        (0x0115BDF8 + SP * 0x39F4 + 0x2300, 0),
        (0x0191DE7C + SP * 4, 0),
    ):
        shc.senden([{"poke": adr, "wert": wert}], 1.0)
    arbeiter = {
        n: shc.lesen([(ARBEITER_TABELLE + a * 4, 1)])[ARBEITER_TABELLE + a * 4][0] & 0xFFFF
        for a, n in ARTEN.items()
    }
    geb = eigene_gebaeude()
    schreib(
        "start",
        stand=stand(),
        gebaeude={n: len(geb.get(a, [])) for a, n in ARTEN.items()},
        arbeiter_je_gebaeude=arbeiter,
        soeldnerposten=geb.get(SOELDNERPOSTEN, []),
        markt=geb.get(26, []),
        waffenlager=geb.get(11, []),
        kaserne=geb.get(9, []),
    )

    a = laufen(MESS)
    schreib("A_nichts", feuer=[s["feuer"] for s in a], ende=a[-1])

    for art in ARTEN:
        shc.senden([{"player": SP, "spielbefehl": {"nr": 43, "werte": [art]}}], 1.0)
    s = stand()
    schreib("B_schlafen_befohlen", schlaf=s["schlaf"])
    b = laufen(MESS)
    schreib("B_schlafen", feuer=[x["feuer"] for x in b], ende=b[-1])

    posten = geb.get(SOELDNERPOSTEN, [])
    vor = stand()
    if posten and vor["feuer"] > 0:
        n = min(vor["feuer"], 5)
        shc.senden(
            [{"player": SP, "werbe": {"typ": 74, "gebaeude": posten[0]}} for _ in range(n)], 2.0
        )
        c = laufen(100)
        schreib(
            "C_anwerben",
            versucht=n,
            vorher=vor,
            nachher=c[-1],
            gold_je_kopf=(vor["gold"] - c[-1]["gold"]) / max(1, c[-1]["heer"] - vor["heer"]),
        )
    else:
        schreib(
            "C_anwerben",
            uebersprungen="kein Soeldnerposten" if not posten else "kein Bauer am Feuer",
            vorher=vor,
        )

    vor = stand()
    for w in WAFFEN:
        shc.senden([{"player": SP, "spielbefehl": {"nr": 38, "werte": [0, w]}}], 1.0)
    d = laufen(20)
    schreib(
        "D_waffen_kaufen",
        vorher=vor,
        nachher=d[-1],
        gold_differenz=vor["gold"] - d[-1]["gold"],
        gekauft={k: d[-1]["waffen"][k] - vor["waffen"][k] for k in vor["waffen"]},
    )

    for art in ARTEN:
        shc.senden([{"player": SP, "spielbefehl": {"nr": 43, "werte": [art]}}], 1.0)
    s = stand()
    schreib("E_wecken_befohlen", schlaf=s["schlaf"])
    e = laufen(MESS)
    schreib("E_wecken", feuer=[x["feuer"] for x in e], ende=e[-1])


if __name__ == "__main__":
    main(*sys.argv[1:])
