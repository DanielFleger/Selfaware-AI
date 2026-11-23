# -*- coding: utf-8 -*-
"""Das Hang-Modell (hang_modell.py) an allen Einheiten zweier Spuren pruefen.

Aufruf:  python hang_modell_pruefen.py <wegkarte.txt> <spur.txt> [<spur.txt> ...]

Je Einheit die Folge ihrer Felder beim Durchlaufen (gleicher Laufzustand; zwei Ortswechsel innerhalb von 3 Takten sind EIN schraeger
Schritt). Die Zeit vom Betreten eines Feldes bis zum Betreten des naechsten wird gegen das Modell gehalten:
Takte = Takte auf ebenem Boden der Art + 8 x Zuschlag(Hoehe des Feldes - Hoehe der Einheit). Takte auf ebenem Boden je Art = Median
ihrer Schritte ohne Hoehenunterschied. Die Hoehe der Einheit beginnt je Lauf auf der Hoehe ihres Startfeldes (Annahme).
Gezaehlt werden nur Felder, an denen das Modell einen Zuschlag rechnet oder die Messung mehr als das 1,5-Fache des ebenen Wertes zeigt.
"""
import collections
import statistics
import sys

from hang_modell import zuschlag, SCHRITTE_JE_FELD
from hangtempo_aus_spur import karte_lesen


def laeufe(pfad):
    """nr -> Liste von Laeufen; ein Lauf = [(takt, x, y)] aufeinanderfolgender Felder im selben Laufzustand, Art, Besitzer."""
    roh = collections.defaultdict(list)
    for z in open(pfad, encoding="utf-8", errors="replace"):
        t = z.split()
        if len(t) < 15 or not t[0].isdigit():
            continue
        try:
            takt, nr, bes, art, x, y, zustand = (int(v) for v in t[:7])
        except ValueError:
            continue
        roh[nr].append((takt, x, y, zustand, art, bes))
    aus = collections.defaultdict(list)
    for nr, zl in roh.items():
        lauf = []
        for e in zl:
            if lauf and e[3] == lauf[-1][3] and max(abs(e[1] - lauf[-1][1]), abs(e[2] - lauf[-1][2])) == 1:
                if e[0] - lauf[-1][0] <= 3 and len(lauf) >= 2:
                    lauf[-1] = (lauf[-1][0], e[1], e[2], e[3], e[4], e[5])   # zweiter Teil eines schraegen Schritts
                else:
                    lauf.append(e)
            elif lauf and (e[1], e[2]) == (lauf[-1][1], lauf[-1][2]) and e[3] == lauf[-1][3]:
                continue
            else:
                if len(lauf) >= 4:
                    aus[(nr, lauf[0][4], lauf[0][5])].append(lauf)
                lauf = [e]
        if len(lauf) >= 4:
            aus[(nr, lauf[0][4], lauf[0][5])].append(lauf)
    return aus


if __name__ == "__main__":
    hoehe = karte_lesen(sys.argv[1])
    alle = collections.defaultdict(list)   # art -> [(gemessen, hoehe_feld, lauf, index)]
    eben = collections.defaultdict(list)
    for spur in sys.argv[2:]:
        for (nr, art, bes), ll in laeufe(spur).items():
            for lauf in ll:
                hs = [hoehe.get((x, y)) for _, x, y, *_ in lauf]
                if None in hs:
                    continue
                for i in range(1, len(lauf) - 1):
                    dt = lauf[i + 1][0] - lauf[i][0]
                    if hs[i] == hs[i - 1] == hs[i + 1] and i >= 2 and hs[i - 2] == hs[i]:
                        eben[art].append(dt)
                alle[art].append((nr, spur, lauf, hs))
    print("Karte %s, Spuren %s" % (sys.argv[1], sys.argv[2:]))
    for art in sorted(alle):
        if len(eben[art]) < 20:
            continue
        t0 = statistics.median(eben[art])
        faelle = []
        for nr, spur, lauf, hs in alle[art]:
            u = hs[0]
            for i in range(1, len(lauf) - 1):
                z, dh = zuschlag(hs[i] - u)
                modell = t0 + SCHRITTE_JE_FELD * z
                u += dh
                dt = lauf[i + 1][0] - lauf[i][0]
                if z > 0 or dt > 1.5 * t0:
                    faelle.append((dt, modell, nr, lauf[i][0], hs[i] - (u - dh)))
        if not faelle:
            continue
        mit = [f for f in faelle if f[1] > t0]
        fehler = sorted(abs(f[0] - f[1]) for f in mit)
        genau = sum(1 for f in mit if abs(f[0] - f[1]) <= 2)
        ohne = [f for f in faelle if f[1] <= t0]
        print("Art %d: eben %.0f Takte je Feld (%d Schritte) | Felder mit Zuschlag im Modell: %d, davon auf 2 Takte genau: %d, mittlerer "
              "Fehler %s | langsam gemessen ohne Zuschlag im Modell: %d" % (
                  art, t0, len(eben[art]), len(mit), genau, ("%.0f" % statistics.median(fehler)) if fehler else "-", len(ohne)))
        for f in sorted(mit, key=lambda f: -abs(f[0] - f[1]))[:4]:
            print("     groesste Abweichung: Einheit %d Takt %d Rueckstand %d: gemessen %d, Modell %.0f" % (f[2], f[3], f[4], f[0], f[1]))
