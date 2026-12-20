"""Game's own placement check on the whole Oase map for every building of the gold plan (read-only, game held).
Resumes: a type whose file already exists is skipped (ADR-073). Writes platz/platz_<typ>.txt and a line per type to platz/stand.txt."""
import io
import os

from selfaware.game.ucp import bauen, shc

TYPEN = [41, 10, 19, 3, 20, 5, 30, 31, 34, 17, 18, 22, 26, 1, 12, 13, 14, 15, 4, 32, 6, 11, 62, 63]  # source: bauen.NACH_TYP, gold plan chains
KARTE = (0, 0, 399, 399)  # source: kartenpaket.KARTE (welt.rs KARTE_ZEILEN 400)
ORT = os.path.join("data", "research", "gold_oase_20261130", "platz")
os.makedirs(ORT, exist_ok=True)
B = shc._kanal()
B.PARTNER = True
B.belege()
try:
    for t in TYPEN:
        ziel = os.path.join(ORT, "platz_%d.txt" % t)
        if os.path.exists(ziel):
            continue
        gut, alle, sek = bauen.platzkarte(t, *KARTE, ziel)
        zeile = "%d %s erlaubt %d von %d, %.1f s" % (t, bauen.NACH_TYP[t]["name"], gut, alle, sek)
        io.open(os.path.join(ORT, "stand.txt"), "a", encoding="utf-8").write(zeile + "\n")
        print(zeile, flush=True)
finally:
    B.freigeben()
