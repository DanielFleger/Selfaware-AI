# -*- coding: utf-8 -*-
"""Map package for the plan search on any map (#367). Daniel 30.11.2026 22:26 "ich sage dir danach eine karte und du sollst dann den
perfekten platz für den kornspeicher und die farmen nehmen", 22:27 "ja beides".

Run on a castle-builder game that is loaded and held at tick 0 (nothing built yet). Everything comes from the game itself:
- where each building may stand: the game's own placement check for every tile (module command "platzkarte", bauen.platzkarte) for the
  apple farm (type 32), granary (19), market (26) and hut (1);
- where farmers appear: the campfire (building type 55) - farmers appear at its entry (x+1, y+3), measured on SAI Gruen 10 Farmen
  (campfire (175,353), farmers at (176,356));
- tiles nobody may cross: LogicLayer bit 0x400 (building squares, karte_40q.json 30.11.).
Writes one text file read by crates/samurai-kern (bauer_sim::umgebung_lesen and suche::karte_lesen):
  lager x y / block x y / erlaubt <typ> x y   (x y = top-left corner the game allows)
Call: PYTHONPATH=src python -m selfaware.tools.analysis.kartenpaket <out.txt>
"""

import io
import os
import sys
import tempfile

from selfaware.game.ucp import bauen, shc

GEBAEUDE = 0x00F98520  # source: welt.rs:39 DAT_BuildingsState
SCHRITT = 0x32C  # source: welt.rs record size
TYPEN = {
    32: "farm",
    19: "granary",
    26: "market",
    1: "huette",
}  # source: gebaeude.json laufzeit -> bauen.NACH_TYP, takt.rs Art names
LAGERFEUER = 55  # source: building type 55 at (175,353) on SAI Gruen 10 Farmen (gebaeude_lauf40m.json 30.11.)
KARTE = (
    0,
    0,
    399,
    399,
)  # source: welt.rs KARTE_ZEILEN 400 - the whole map; platzkarte skips tiles outside the rows


def gebaeude_lesen(n=200):
    stellen = [(GEBAEUDE + i * SCHRITT + 0xE4, 16) for i in range(1, n)]
    out = []
    for k in range(0, len(stellen), 20):
        for _adr, w in sorted(shc.lesen(stellen[k : k + 20]).items()):
            halb = []
            for x in w:
                halb += [x & 0xFFFF, x >> 16]
            if halb[0]:
                out.append(
                    (halb[1], halb[15], halb[16])
                )  # type, x, y (bau.rs G_TYP 0xE6, G_X 0x102, G_Y 0x104)
    return out


def main(ziel):
    zeilen = []
    feuer = [(x, y) for t, x, y in gebaeude_lesen() if t == LAGERFEUER]
    if not feuer:
        raise SystemExit("kein Lagerfeuer (Typ 55) gefunden - ist eine Burgenbau-Partie geladen?")
    zeilen.append("lager %d %d" % (feuer[0][0] + 1, feuer[0][1] + 3))
    from selfaware.tools.analysis import karte_sperren

    for x, y in karte_sperren.gesperrt():
        zeilen.append("block %d %d" % (x, y))
    tmp = tempfile.mkdtemp()
    for typ, name in TYPEN.items():
        datei = os.path.join(tmp, "platz_%d.txt" % typ)
        gut, alle, sek = bauen.platzkarte(typ, *KARTE, datei)
        rows = io.open(datei, encoding="utf-8").read().splitlines()
        kopf = dict(kv.split("=") for kv in rows[0].split())
        x0, y0 = int(kopf["x0"]), int(kopf["y0"])
        n = 0
        for dy, row in enumerate(rows[1:]):
            for dx, c in enumerate(row):
                if c == "+":
                    zeilen.append("erlaubt %s %d %d" % (name, x0 + dx, y0 + dy))
                    n += 1
        print("platzkarte", name, "erlaubt", n, "von", alle, "in", sek, "s", flush=True)
    io.open(ziel, "w", encoding="utf-8").write("\n".join(zeilen) + "\n")
    print(ziel, "zeilen", len(zeilen))


if __name__ == "__main__":
    main(*sys.argv[1:])
