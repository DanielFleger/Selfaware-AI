# -*- coding: utf-8 -*-
"""Fehler als Messgroessen je Partie (Daniel 23.11.2026 23:18 "ja. wie gesagt die wertung ist alles", 23:19 "Ja, so bauen").

Jeder offene Fehler der Fehlerliste (Documents/DD-Berichte/SAI/SAI_2026-11-23_fehlerliste.html) bekommt eine Zahl, die jede Partie misst - aus dem
Kern-Protokoll (samurai_kern.log ab Partiestart) und der Spur (samurai_spur.log ab Partiestart). Null heisst: in dieser Partie nicht aufgetreten.

  lord_bedroht_takte   Takte, in denen mindestens LORD_FEINDE feindliche Kaempfer hoechstens LORD_WEITE Felder vom eigenen Lord standen
                       (Fehler "Lord-Verteidigung fehlt"; Partie 23.11.: Lord tot nach 26 Speer-/Bogenschuetzen)
  tod_unerwartet       Kern-Meldungen TOD und UNERWARTETER SCHADEN (Plan sagte weniger; Fehler "Assassinen-Sicht", "Tote in Kauf")
  tempo_falsch         Rechenzeit-Zeilen mit einem anderen Tempo als TEMPO_SOLL (Fehler "Tempo 200 statt 100")
  befehl_alter_max     groesstes Alter eines Faden-Ergebnisses in Takten (Waechter-Zeile faden_alter_max; Fehler "Befehle kommen spaet")
  ziel_springt         Kern-Meldungen ZIEL SPRINGT, PLAN FLATTERT, KEIN FORTSCHRITT (Fehlerfamilie "Befehl wechselt ohne Grund")
  eigene_braende      eigene Gebaeude, die brannten (Lenker-Mitschrift "BRAND: ... Nr n"; Daniel 24.11. 19:56, macro/brandschutz.py)
  lord_befehl         Lord-Befehle, die das Spiel ablehnte oder die nicht wirkten (Lenker "LORD-ZIEL ABGELEHNT", "LORD-BEFEHL WIRKT
                      NICHT"; Versuch 4: Fluchtziel auf einem Gebaeude, micro/tasks/lord.py)

LORD_WEITE, LORD_FEINDE und TEMPO_SOLL sind eigene Startwerte (Daniel 22:27 "speed 100"); sie werden Regler.
Aufruf: python -m selfaware.telemetry.fehler_wertung <kern.log-Ausschnitt> <spur-Ausschnitt> [spieler=3]
"""

import json
import re
import sys

LORD_WEITE = 60
LORD_FEINDE = 5
TEMPO_SOLL = 100
LORD_ART = 55
KAEMPFER = {22, 23, 24, 25, 26, 27, 28, 70, 72, 73, 74, 75, 76}


def aus_kernlog(zeilen):
    """Zaehlt die Kern-Zeilen je Fehler."""
    m = {"tod_unerwartet": 0, "tempo_falsch": 0, "befehl_alter_max": 0, "ziel_springt": 0}
    for z in zeilen:
        if re.match(r"(MELDUNG|HALT) tick \d+: .*(TOD|UNERWARTETER SCHADEN)", z):
            m["tod_unerwartet"] += 1
        if re.match(r"(MELDUNG|HALT) tick \d+: .*(ZIEL SPRINGT|PLAN FLATTERT|KEIN FORTSCHRITT)", z):
            m["ziel_springt"] += 1
        t = re.search(r"bei Tempo (\d+)", z)
        if z.startswith("rechenzeit tick") and t and int(t.group(1)) != TEMPO_SOLL:
            m["tempo_falsch"] += 1
        a = re.search(r"faden_alter_max (\d+)", z)
        if a:
            m["befehl_alter_max"] = max(m["befehl_alter_max"], int(a.group(1)))
    return m


def lord_bedroht_takte(spur_zeilen, spieler):
    """Takte mit mindestens LORD_FEINDE feindlichen Kaempfern hoechstens LORD_WEITE Felder vom eigenen Lord (Spur: je Takt nur geaenderte Zeilen -
    der letzte Stand je Einheit gilt weiter)."""
    stand = {}
    lord = None
    takte = 0
    letzter = None

    def pruefen():
        if lord is None:
            return 0
        n = sum(
            1
            for (b, a, x, y) in stand.values()
            if b not in (0, spieler)
            and a in KAEMPFER
            and max(abs(x - lord[0]), abs(y - lord[1])) <= LORD_WEITE
        )
        return 1 if n >= LORD_FEINDE else 0

    for z in spur_zeilen:
        f = z.split("|")[0].split()
        if len(f) < 3 or not f[0].isdigit():
            continue
        t, nr = int(f[0]), int(f[1])
        if letzter is not None and t != letzter:
            takte += pruefen() * (t - letzter)
        letzter = t
        if f[2] == "weg":
            stand.pop(nr, None)
            continue
        if len(f) < 16:
            continue
        b, a, x, y = int(f[2]), int(f[3]), int(f[4]), int(f[5])
        stand[nr] = (b, a, x, y)
        if b == spieler and a == LORD_ART:
            lord = (x, y)
    return takte


def aus_lenkerlog(zeilen):
    """Brandschutz und Lord-Modul aus der Lenker-Mitschrift: je Gebaeude-Nummer ein Brand, je Zeile ein Lord-Befehlsfehler."""
    braende, lord = set(), 0
    for z in zeilen:
        b = re.match(r"BRAND: .*?Nr (\d+)", z)
        if b:
            braende.add(int(b.group(1)))
        if "LORD-ZIEL ABGELEHNT" in z or "LORD-BEFEHL WIRKT NICHT" in z:
            lord += 1
    return {"eigene_braende": len(braende), "lord_befehl": lord}


def messen(kernlog_pfad, spur_pfad, spieler=3, lenker_pfad=None):
    with open(kernlog_pfad, encoding="utf-8", errors="replace") as f:
        m = aus_kernlog(f)
    if lenker_pfad:
        with open(lenker_pfad, encoding="utf-8", errors="replace") as f:
            m.update(aus_lenkerlog(f))
    with open(spur_pfad, encoding="utf-8", errors="replace") as f:
        m["lord_bedroht_takte"] = lord_bedroht_takte(f, spieler)
    return m


if __name__ == "__main__":
    sp = int(next((a.split("=")[1] for a in sys.argv[3:] if a.startswith("spieler=")), 3))
    print(json.dumps(messen(sys.argv[1], sys.argv[2], sp), ensure_ascii=False))
