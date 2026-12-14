"""Read the footprint of every building type from the running sandbox (22.11.2026, for services/sichtlinie_spiel.py): place each type once
(setzeGebaeude, farms on grass set by editor_messen.gruen_machen), then read the wegkarte box around it. Per tile relative to the anchor:
LogicLayer, building type, terrain height. Nothing is assumed - the line-of-sight port reads these tiles.

Only in the sandbox (shc editor). Run: SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.grundrisse_lesen <out.json>
"""

import io
import json
import os
import sys

from selfaware.game.ucp.bauen import NACH_TYP
from selfaware.tools.experiments import editor_messen as E


def plaetze(n, schritt=17):
    E.sende([{"lagebild": True}], bis="LAGEBILD", warte=3.0)
    G = [
        tuple(map(int, r.split()[3:5]))
        for r in io.open(os.path.join(E.K.ABZUG, "gebaeude.txt"), encoding="utf-8")
        .read()
        .splitlines()[1:]
        if r.strip()
    ]
    aus = []
    for y in range(40, 360, schritt):
        rand = abs(y - 200) + 4
        for x in range(rand, 400 - rand - schritt, schritt):
            if not any(
                x - 16 <= gx <= x + schritt + 2 and y - 16 <= gy <= y + schritt + 2 for gx, gy in G
            ):
                aus.append((x, y))
    if len(aus) < n:
        raise RuntimeError("nur %d Plaetze" % len(aus))
    return aus


def wegkarte(x0, y0, x1, y1):
    E.sende([{"wegkarte": {"x0": x0, "y0": y0, "x1": x1, "y1": y1}}], bis="WEGKARTE", warte=10.0)
    z = io.open(os.path.join(E.K.ABZUG, "wegkarte.txt"), encoding="utf-8").read().splitlines()[1:]
    aus = {}
    for j, r in enumerate(z):
        for i, c in enumerate(r.split()):
            link, geb, gebiet, logik, hoehe, typ = c.split(":")
            aus[(x0 + i, y0 + j)] = (int(logik, 16), int(geb), int(hoehe), int(typ))
    return aus


def main(ziel):
    arten = [(t, g["mapper"], g["b"]) for t, g in sorted(NACH_TYP.items()) if g.get("b")]
    orte = plaetze(len(arten))
    erg = {}
    for (t, mapper, b), (x, y) in zip(arten, orte, strict=False):
        if mapper in E.FARM_MAPPER:
            E.gruen_machen(x - 2, y - 2, x + b + 1, y + b + 1)
        E.sende(
            [{"setzeGebaeude": {"spieler": 2, "x": x, "y": y, "mapper": mapper, "groesse": b}}],
            bis="SETZE GEBAEUDE",
        )
        felder = wegkarte(x - 2, y - 2, x + b + 1, y + b + 1)
        boden = min(v[2] for v in felder.values())
        steht = any(v[3] == t for v in felder.values())
        erg[t] = {
            "name": NACH_TYP[t]["name"],
            "b": b,
            "anker": (x, y),
            "steht": steht,
            "boden": boden,
            "felder": [
                [fx - x, fy - y, lg, gid, h - boden, ty]
                for (fx, fy), (lg, gid, h, ty) in sorted(felder.items())
                if lg & 0x10000F80 or gid or h != boden
            ],
        }
        print(
            t,
            NACH_TYP[t]["name"],
            "steht" if steht else "NICHT GESETZT",
            len(erg[t]["felder"]),
            "Felder",
            flush=True,
        )
    json.dump(erg, open(ziel, "w", encoding="utf-8"), ensure_ascii=False)
    print("->", ziel)


if __name__ == "__main__":
    main(sys.argv[1])
