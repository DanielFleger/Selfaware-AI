# -*- coding: utf-8 -*-
"""Baut data/research/arbeiter_modell_20261117.json aus der gemessenen Tabelle arbeiter_alle_probe33.txt (Blatt "Arbeiter-Modell: Laufen,
Menge, Abladen", 17.11.2026; Daniel 23.11.2026 22:57 "Arbeiter modell"). Nichts wird hier eingetippt ausser der Zuordnung Arbeitsplatz -> Ware,
die im Blatt steht (Holzfaellerhuette 3 Holz, Steinbruch 4 Stein, Eisenmine 5 Eisen, Jaegerhuette 7 Fleisch, Apfelfarm 32 Aepfel).

Aufruf: python data/research/arbeiter_modell_bauen.py <arbeiter_alle_probe33.txt>"""
import json
import os
import re
import sys

QUELLE = sys.argv[1]
ZIEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arbeiter_modell_20261117.json")
WARE_JE_ARBEITSPLATZ = {3: "holz", 4: "stein", 5: "eisen", 7: "fleisch", 32: "apfel"}

arten = {}
for z in open(QUELLE, encoding="utf-8"):
    f = [x.strip() for x in z.split("|")]
    if len(f) != 7 or not f[0].isdigit():
        continue
    typ, platz, n = int(f[0]), int(f[1]), int(f[2])
    ladung = {int(k): int(v) for k, v in re.findall(r"(\d+): (\d+)", f[4])}
    m_zyk = re.match(r"([\d.]+) \(", f[5])
    m_tempo = re.match(r"([\d.]+) \(", f[3])
    if not ladung or not m_zyk or platz not in WARE_JE_ARBEITSPLATZ:
        continue
    gaenge = sum(ladung.values())
    menge = sum(k * v for k, v in ladung.items()) / gaenge   # mittlere Menge je Gang
    arten[str(typ)] = {"arbeitsplatz": platz, "ware": WARE_JE_ARBEITSPLATZ[platz], "menge_je_gang": round(menge, 2), "gaenge": gaenge,
                       "zyklus_takte": float(m_zyk.group(1)), "takte_je_feld": float(m_tempo.group(1)) if m_tempo else None, "arbeiter": n}
json.dump({"quelle": "arbeiter_alle_probe33.txt (Probe 33, Spieler 2; Blatt SAI_2026-11-17_arbeiter-modell.html)",
           "gebaut_von": "data/research/arbeiter_modell_bauen.py", "arten": arten}, open(ZIEL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(ZIEL, len(arten), "Arten:", {k: (v["ware"], v["menge_je_gang"], v["zyklus_takte"]) for k, v in arten.items()})
