# -*- coding: utf-8 -*-
"""Laufbefehle und Sammelpunkt-Wechsel eines Messlaufs zaehlen (Unruhe am Sammelpunkt).
Aufruf: python messlauf_befehle.py <kernlog-Ausschnitt.txt> [bis_takt]
Zaehlt bis bis_takt: Zeilen "Einheit N -> Auftrag" je Gruppe (ein neuer Befehl an eine Einheit), Wechsel des Sammelpunkts je Gruppe mit
dem Abstand in Takten zum vorigen Wechsel derselben Gruppe, und die Rechenzeit der Takte mit Wechsel oder "kein sicherer Punkt"."""
import collections
import re
import sys

pfad = sys.argv[1]
bis = int(sys.argv[2]) if len(sys.argv) > 2 else None
bef = collections.Counter()
wechsel = collections.defaultdict(list)
kein = []
rz = {}
for z in open(pfad, encoding="utf-8", errors="replace"):
    z = z.rstrip("\r\n")
    m = re.match(r"(\w+) tick (\d+): (.*)", z)
    if not m:
        continue
    t, rest = int(m[2]), m[3]
    if t > 5_000_000 or (bis is not None and t > bis):
        continue
    if m[1] == "rechenzeit":
        w = re.search(r"RECHENZEIT ([\d.]+) ms", rest)
        if w:
            rz[t] = float(w[1])
        continue
    g = re.search(r"(\[Art.*\])$", rest)
    g = g[1] if g else "[ohne]"
    if re.match(r"Einheit \d+ -> Auftrag", rest):
        bef[g] += 1
    w = re.match(r"Sammelpunkt \((\d+), (\d+)\) liegt jetzt in Gefahr - neu \((\d+), (\d+)\)", rest)
    if w:
        wechsel[g].append(t)
    if "kein sicherer Punkt" in rest:
        kein.append(t)
print("Datei:", pfad, "| gezaehlt bis", bis)
print("Laufbefehle an Einheiten (Zeilen 'Einheit N -> Auftrag'): %d" % sum(bef.values()))
for g, n in bef.most_common(12):
    print("  %4d  %s" % (n, g))
luecken = [b - a for f in wechsel.values() for a, b in zip(f, f[1:])]
print("Sammelpunkt-Wechsel: %d | Abstand zum vorigen Wechsel derselben Gruppe in Takten: %s" % (sum(len(f) for f in wechsel.values()), sorted(luecken)))
takte = sorted({t for f in wechsel.values() for t in f})
lang = [(t, rz[t]) for t in takte if t in rz]
print("Takte mit Wechsel: %d, davon mit langem Aufruf: %d %s" % (len(takte), len(lang), lang[:12]))
print("'kein sicherer Punkt' in Takt %s, Rechenzeit dort: %s" % (kein, [rz.get(t, "unter einem Takt") for t in kein]))
