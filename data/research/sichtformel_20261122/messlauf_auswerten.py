# -*- coding: utf-8 -*-
"""Einen Messlauf aus dem Kern-Protokoll auswerten - immer mit demselben Befehl, damit zwei Laeufe vergleichbar sind.

Aufruf:  python messlauf_auswerten.py <kernlog-Ausschnitt.txt> [bis_takt]
Der Ausschnitt ist samurai_kern.log ab der Zeile kernlog_ab aus lauf<N>_rotkaeppchen_start.txt (tail -n +<zeile>).
bis_takt: nur Zeilen bis zu diesem Takt zaehlen (zum Vergleich mit einem kuerzeren Lauf).

Was gezaehlt wird:
- Plaene: Zeilen "Plan neu" (ein gerechneter Plan mit Ergebnis) und ihre Gruende (Zeile "neu planen - Grund: ...").
- Sammelpunkt: Zeilen "liegt jetzt in Gefahr" - erzwungener Plan ("plane neu", bis Kern 145), Wechsel ("neu (x, y)"), "kein sicherer Punkt";
  Wechselweite in Feldern (groessere der beiden Richtungen); Wechsel zurueck auf den vorigen Punkt derselben Gruppe (A -> B -> A).
- Rechenzeit: Zeilen "rechenzeit tick" (ein Kern-Aufruf laenger als ein Takt, nur im Messlauf), getrennt nach Takten mit und ohne Plan
  (Plan = "Plan neu" oder eine Verteiler-Zeile mit mindestens einer Planung im selben Takt).
"""
import collections
import re
import sys


def auswerten(pfad, bis=None):
    plaene, gruende = collections.Counter(), collections.Counter()
    verteiler = collections.Counter()
    rz = {}
    erzwungen, wechsel, kein_punkt = [], collections.defaultdict(list), 0
    letzter = 0
    epoche = 0
    for x in open(pfad, encoding="utf-8", errors="replace"):
        x = x.rstrip("\r\n")
        m = re.match(r"(\w+) tick (\d+): (.*)", x)
        if not m:
            continue
        art, t, rest = m[1], int(m[2]), m[3]
        if t > 5_000_000:  # Zeilen vor dem Partiestart tragen den Zaehler des Menues
            continue
        if bis is not None and t > bis:
            continue
        letzter = max(letzter, t)
        if art == "rechenzeit":
            w = re.search(r"RECHENZEIT ([\d.]+) ms", rest)
            if w:
                rz[t] = float(w[1])
            continue
        if rest.startswith("Plan neu"):
            plaene[t] += 1
        w = re.match(r"neu planen - Grund: (.*?)(?: \[Art.*\])?$", rest)
        if w:
            gruende[w[1]] += 1
        w = re.match(r"Verteilung - .* (\d+) Planungen", rest)
        if w:
            verteiler[t] += int(w[1])
        w = re.match(r"Sammelpunkt \((\d+), (\d+)\) liegt jetzt in Gefahr - (.*?)(?: (\[Art.*\]))?$", rest)
        if w:
            sf, was, gruppe = (int(w[1]), int(w[2])), w[3], w[4] or ""
            n = re.match(r"neu \((\d+), (\d+)\)", was)
            if was.startswith("plane neu"):
                erzwungen.append((t, sf, gruppe))
            elif n:
                wechsel[gruppe].append((t, sf, (int(n[1]), int(n[2]))))
            elif was.startswith("kein sicherer Punkt"):
                kein_punkt += 1
    aus = []
    aus.append("Datei: %s | letzter Takt: %d%s" % (pfad, letzter, "" if bis is None else " (gezaehlt bis %d)" % bis))
    aus.append("Plaene (Zeilen 'Plan neu'): %d | Planungen des Verteilers: %d" % (sum(plaene.values()), sum(verteiler.values())))
    aus.append("Gruende der Plaene:")
    for g, n in gruende.most_common():
        aus.append("  %4d  %s" % (n, g))
    alle = [w for f in wechsel.values() for w in f]
    weiten = collections.Counter(max(abs(n[0] - sf[0]), abs(n[1] - sf[1])) for _, sf, n in alle)
    zurueck = sum(1 for f in wechsel.values() for i in range(1, len(f)) if f[i][2] == f[i - 1][1])
    idx_w = {(t, sf, g) for g, f in wechsel.items() for t, sf, _ in f}
    idx_e = {(t, sf, g) for t, sf, g in erzwungen}
    danach = collections.Counter(
        "Wechsel" if (t + 1, sf, g) in idx_w else "derselbe Punkt, wieder erzwungen" if (t + 1, sf, g) in idx_e else "nichts" for t, sf, g in erzwungen
    )
    aus.append("Sammelpunkt in Gefahr: erzwungene Plaene %d (im Takt danach: %s) | Wechsel %d in %d Gruppen | kein sicherer Punkt %d" % (
        len(erzwungen), ", ".join("%s %d" % kv for kv in sorted(danach.items())) or "-", len(alle), len(wechsel), kein_punkt))
    aus.append("  Wechselweite in Feldern (Weite: Anzahl): %s" % (", ".join("%d: %d" % kv for kv in sorted(weiten.items())) or "-"))
    aus.append("  Wechsel zurueck auf den vorigen Punkt (A -> B -> A): %d" % zurueck)
    aus.append("  Wechsel je Gruppe: %s" % (", ".join("%s %d" % (g or "[ohne]", len(f)) for g, f in sorted(wechsel.items(), key=lambda kv: -len(kv[1]))) or "-"))
    mit = [t for t in rz if plaene[t] or verteiler[t]]
    ohne = [t for t in rz if not plaene[t] and not verteiler[t]]
    werte = sorted(rz.values())
    aus.append("Rechenzeit: %d Aufrufe ueber einem Takt, zusammen %.1f ms%s" % (
        len(rz), sum(werte), "" if not werte else ", mittlerer %.1f ms, groesster %.1f ms" % (werte[len(werte) // 2], werte[-1])))
    aus.append("  mit Plan im selben Takt: %d Aufrufe, %.1f ms | ohne Plan: %d Aufrufe, %.1f ms" % (
        len(mit), sum(rz[t] for t in mit), len(ohne), sum(rz[t] for t in ohne)))
    if letzter:
        aus.append("  Anteil der Spielzeit bei Tempo 100 (10 ms je Takt): %.1f s von %.1f s" % (sum(werte) / 1000.0, letzter / 100.0))
    return "\n".join(aus)


if __name__ == "__main__":
    print(auswerten(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None))
