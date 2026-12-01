"""Run the pre-registered steelman tests (analysis/sichtformel_gegenproben.py -> gegenproben_vorhersage.json) in the sandbox
(Daniel 22.11.2026 18:43 "Ja, laufen lassen").

Every case gets its own place (anchor shifted, places more than 80 tiles apart - no shooter sees another place's target), its own
building and one archer (player 2) against one spearman (player 1). setzeEinheit lays a unit one tile further on the corner, so both are
set at -1/-1; the real tile is read back and a case whose units do not stand where the prediction assumed is marked UNGUELTIG instead
of being counted. Recorded per case: hits, death, every state the archer showed (5 aims, 6 shoots).

Only in the sandbox (shc editor). Run: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.sichtformel_lauf
  <gegenproben_vorhersage.json> <grundrisse.json> <ergebnis.jsonl> [ticks=700]
"""

import io
import json
import os
import sys
import time

from selfaware.game.ucp.bauen import NACH_TYP
from selfaware.tools.experiments import editor_messen as E


def plaetze(abstand=85, rand=24):
    E.sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
    G = [
        tuple(map(int, r.split()[3:5]))
        for r in io.open(os.path.join(E.K.ABZUG, "gebaeude.txt"), encoding="utf-8")
        .read()
        .splitlines()[1:]
        if r.strip()
    ]
    aus = []
    for y in range(70, 340, abstand):
        r = abs(y - 200) + rand
        for x in range(r, 400 - r, abstand):
            if not any(abs(gx - x) < 40 and abs(gy - y) < 40 for gx, gy in G):
                aus.append((x, y))
    return aus


def main(vorhersage, grundrisse, ziel, ticks="700"):
    faelle = json.load(open(vorhersage, encoding="utf-8"))
    ticks = int(ticks)
    orte = plaetze()
    # Jeder Platz behaelt sein Gebaeude und bekommt nacheinander die Faelle derselben Art (Gebaeude bleiben im Sandkasten stehen,
    # neue Plaetze gehen aus - 18:45 brach der erste Lauf nach 10 Faellen ab)
    arten = {}
    for f in faelle:
        arten.setdefault(f["gebaeude"], []).append(f)
    if len(orte) < len(arten):
        raise RuntimeError("%d Plaetze fuer %d Gebaeudearten" % (len(orte), len(arten)))
    anteil = {t: 1 for t in arten}
    for _ in range(
        len(orte) - len(arten)
    ):  # restliche Plaetze dorthin, wo die meisten Faelle je Platz warten
        t = max(arten, key=lambda t_: len(arten[t_]) / anteil[t_])
        anteil[t] += 1
    plaetze_je_art, i = {}, 0
    for t, n in anteil.items():
        plaetze_je_art[t] = orte[i : i + n]
        i += n
    print(
        "%d Faelle, %d Plaetze: %s"
        % (len(faelle), len(orte), {t: len(p) for t, p in plaetze_je_art.items()}),
        flush=True,
    )
    for t, ps in plaetze_je_art.items():  # Gebaeude einmal je Platz
        mapper, b = NACH_TYP[t]["mapper"], NACH_TYP[t]["b"]
        for ax, ay in ps:
            if mapper in E.FARM_MAPPER:
                E.gruen_machen(ax - 2, ay - 2, ax + b + 1, ay + b + 1)
            E.sende(
                [
                    {
                        "setzeGebaeude": {
                            "spieler": 2,
                            "x": ax,
                            "y": ay,
                            "mapper": mapper,
                            "groesse": b,
                        }
                    }
                ],
                bis="SETZE GEBAEUDE",
            )
    runde = 0
    while any(arten.values()):
        schub = []
        for t, ps in plaetze_je_art.items():
            for p in ps:
                if arten[t]:
                    schub.append((arten[t].pop(0), p))
        runde += 1
        E.leeren()
        lauf = []
        for f, (ax, ay) in schub:
            s = [(ax + p[0], ay + p[1]) for p in f["schuetzen"]]
            z = (ax + f["ziel"][0], ay + f["ziel"][1])
            ss = [E.setze(2, 22, p[0] - 1, p[1] - 1) for p in s]
            a = E.setze(1, 24, z[0] - 1, z[1] - 1)
            lauf.append(
                dict(
                    fall=f,
                    runde=runde,
                    anker=(ax, ay),
                    soll_schuetzen=s,
                    soll_ziel=z,
                    schuetzen=ss,
                    ziel_nr=a,
                    treffer=[],
                    tot=None,
                    zustaende=[],
                )
            )
        t0, L = E.lage()
        E.sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
        GB = [
            r.split()
            for r in io.open(os.path.join(E.K.ABZUG, "gebaeude.txt"), encoding="utf-8")
            .read()
            .splitlines()[1:]
            if r.strip()
        ]
        for r in lauf:
            r["steht_ziel"] = (
                (L[r["ziel_nr"]]["x"], L[r["ziel_nr"]]["y"]) if r["ziel_nr"] in L else None
            )
            r["steht_schuetzen"] = [(L[n]["x"], L[n]["y"]) for n in r["schuetzen"] if n in L]
            r["gebaeude_steht"] = any(
                int(e[2]) == r["fall"]["gebaeude"] and (int(e[3]), int(e[4])) == tuple(r["anker"])
                for e in GB
            )
            r["gueltig"] = (
                r["gebaeude_steht"]
                and r["steht_ziel"] == tuple(r["soll_ziel"])
                and [tuple(p) for p in r["steht_schuetzen"]]
                == [tuple(p) for p in r["soll_schuetzen"]]
            )
        vor = {r["ziel_nr"]: (L.get(r["ziel_nr"]) or {}).get("leben", 0) for r in lauf}
        t = t0
        while t - t0 < ticks and any(r["tot"] is None for r in lauf):
            time.sleep(0.05)
            t, L = E.lage()
            for r in lauf:
                for n in r["schuetzen"]:
                    zs = (L.get(n) or {}).get("zustand")
                    if zs is not None and zs not in r["zustaende"]:
                        r["zustaende"].append(zs)
                if r["tot"] is not None:
                    continue
                e = L.get(r["ziel_nr"])
                if e is None or e["besitzer"] != 1:
                    r["tot"] = t - t0
                elif e["leben"] < vor[r["ziel_nr"]]:
                    r["treffer"].append((t - t0, vor[r["ziel_nr"]] - e["leben"]))
                    vor[r["ziel_nr"]] = e["leben"]
        for r in lauf:
            # zwei Fragen (Probe 18:4x: Jaegerhuette, Ziel 1 Feld dahinter - er schiesst, trifft aber nicht):
            # Sicht = der Bogenschuetze schiesst (Zustand 6), Treffer = das Ziel verliert Leben
            gemessen = "frei" if (r["treffer"] or r["tot"] is not None) else "gedeckt"
            sicht = (
                "frei"
                if (6 in r["zustaende"] or r["treffer"] or r["tot"] is not None)
                else "gedeckt"
            )
            r.update(
                ticks=t - t0,
                gemessen=gemessen,
                sicht=sicht,
                stimmt=gemessen == r["fall"]["vorhersage"],
                sicht_stimmt=sicht == r["fall"]["vorhersage"],
            )
            io.open(ziel, "a", encoding="utf-8").write(json.dumps(r, ensure_ascii=False) + "\n")
            print(
                "%-16s %-58s vorhergesagt %-8s Sicht %-8s %-6s Treffer %-8s %-6s Zustaende %s%s"
                % (
                    r["fall"]["gruppe"],
                    r["fall"]["name"][:58],
                    r["fall"]["vorhersage"],
                    sicht,
                    "OK" if r["sicht_stimmt"] else "FALSCH",
                    gemessen,
                    "OK" if r["stimmt"] else "FALSCH",
                    r["zustaende"],
                    "" if r["gueltig"] else "  UNGUELTIG (Stelle/Gebaeude)",
                ),
                flush=True,
            )
    E.leeren()


if __name__ == "__main__":
    main(*sys.argv[1:])
