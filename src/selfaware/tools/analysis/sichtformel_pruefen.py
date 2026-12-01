"""Hold the line-of-sight port (services/sichtlinie_spiel.py) against the sandbox measurements of 22.11.2026: does it predict every hit and
every miss? One wrong prediction = the port is wrong or incomplete.

Inputs: footprints read from the game (grundrisse_lesen), height table read from the game (0x005BB910), measured runs (editor_messen
deckung / raster). Unit tiles are the ones the lagebild reported (micro // 8); inside the tile the unit stands on the corner (STELLE, measured) and,
as a robustness check, at every micro offset 0..7 - a prediction that flips with the offset is marked "knapp".

Run: PYTHONPATH=src python -m selfaware.tools.analysis.sichtformel_pruefen <grundrisse.json> <hoehentabelle.txt> <messung.jsonl> [...]
"""

import json
import sys

from selfaware.services import sichtlinie_spiel as S

BODEN_LOGIK = 0x8000  # sandbox ground (wegkarte 22.11.)
BODEN_HOEHE = 8
# Stelle im Feld: setzeEinheit legt die Einheit auf die Feldecke (gemessen 22.11. 18:5x: micro 968/2008 = Feld 121/251, Rest 0/0;
# Gelaendehoehe 8, Gebaeudehoehe 0)
STELLE = 0


class Karte:
    def __init__(self):
        self.f = {}
        self.typen = {}

    def setze(self, grundriss, anker, gid):
        ax, ay = anker
        for dx, dy, lg, g, h, ty in grundriss["felder"]:
            nr = (
                gid * 1000 + ty if g else 0
            )  # one id per building inside the footprint (Kaserne: Hof, Trainingsplaetze)
            self.f[(ax + dx, ay + dy)] = (lg, nr, BODEN_HOEHE + h)
            if g:
                self.typen[nr] = ty

    def logik(self, t):
        return self.f.get(t, (BODEN_LOGIK, 0, BODEN_HOEHE))[0]

    def geb(self, t):
        return self.f.get(t, (BODEN_LOGIK, 0, BODEN_HOEHE))[1]

    def hoehe(self, t):
        return self.f.get(t, (BODEN_LOGIK, 0, BODEN_HOEHE))[2]

    def typ(self, gid):
        return self.typen.get(gid, 0)

    def baum(self, t):
        return None


def tabelle_lesen(pfad):
    tab = {}
    for z in open(pfad, encoding="utf-8"):
        t = z.split()
        if len(t) >= 2 and t[0].isdigit():
            tab[int(t[0])] = int(t[1])
    return tab


def vorhersage(k, tab, schuetzen, ziel):
    """Over all micro offsets inside the tiles: (frei in der Mitte, frei bei allen, frei bei keinem)."""

    def frei(ox, oy):
        z = (ziel[0] * 8 + ox, ziel[1] * 8 + oy, ziel)
        return any(S.schuss_frei(k, tab, (s[0] * 8 + ox, s[1] * 8 + oy, s), z) for s in schuetzen)

    mitte = frei(STELLE, STELLE)
    alle = [frei(ox, oy) for ox in range(8) for oy in range(8)]
    return mitte, all(alle), not any(alle)


def pruefen(grundrisse, tab, messung):
    zeilen = []
    for z in open(messung, encoding="utf-8"):
        r = json.loads(z)
        k = Karte()
        if "deckung" in r:  # Runde 1
            name = r["deckung"]
            if name != "keins":
                if not r["gebaeude_steht"]:
                    continue
                t = int(name[3:])
                g = grundrisse.get(str(t))
                if not g or not g["steht"]:
                    continue
                gt, gx, gy = next(tuple(map(int, e)) for e in r["gebaeude_steht"] if int(e[0]) == t)
                k.setze(g, (gx, gy), 1)
            sx, sy = r["ort_schuetze"]
            schuetzen = [
                (sx + 1, sy + 1 + i) for i in range(len(r["schuetzen"]))
            ]  # setzeEinheit: 1 Feld weiter
            zx, zy = r["ort_ziel"]
            ziel = (zx + 1, zy + 1)
            getroffen = any(x[1] != "tot" for x in r["treffer"]) or any(
                x[1] == "tot" for x in r["treffer"]
            )
            fall = name
        else:  # Raster
            if r["ohne_gebaeude"]:
                continue
            g = grundrisse[str(r["gebaeude"])]
            k.setze(g, tuple(r["ort_gebaeude"]), 1)
            if "steht_ziel" in r:
                schuetzen = [tuple(p) for p in r["steht_schuetzen"]]
                ziel = tuple(r["steht_ziel"][0])
            else:  # Lauf 18:15 ohne Ausgleich: setzeEinheit stellt 1 Feld weiter (zweiter Schuetze eine Zeile tiefer)
                sx, sy = r["ort_schuetzen"]
                schuetzen = [(sx + 1, sy + 1), (sx + 1, sy + 2)]
                zx, zy = r["ort_ziel"]
                ziel = (zx + 1, zy + 1)
            getroffen = bool(r["treffer"])
            fall = "d=%d g=%d" % (r["d"], r["g"])
        mitte, immer, nie = vorhersage(k, tab, schuetzen, ziel)
        zeilen.append((fall, getroffen, mitte, immer, nie))
    return zeilen


def main(gpfad, tpfad, *messungen):
    grundrisse = json.load(open(gpfad, encoding="utf-8"))
    tab = tabelle_lesen(tpfad)
    for m in messungen:
        z = pruefen(grundrisse, tab, m)
        falsch = [x for x in z if x[1] != x[2]]
        knapp = [x for x in z if not x[3] and not x[4]]
        print(
            "%s: %d Faelle, Vorhersage (gemessene Stelle im Feld) falsch: %d, knapp (haengt von der Stelle im Feld ab): %d"
            % (m, len(z), len(falsch), len(knapp))
        )
        for fall, getroffen, mitte, immer, nie in z:
            mark = "FALSCH" if getroffen != mitte else ("knapp" if not immer and not nie else "")
            if mark or "deckung" in m:
                print(
                    "  %-10s gemessen %-9s vorhergesagt %-9s %s"
                    % (
                        fall,
                        "getroffen" if getroffen else "gedeckt",
                        "frei" if mitte else "gedeckt",
                        mark,
                    )
                )


if __name__ == "__main__":
    main(*sys.argv[1:])
