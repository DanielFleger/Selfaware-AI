"""Counts the shadow comparison (Kern 133 vs Kern 134 file): per lage R4 vs R1 on Feuer am Stand, Platz (square) and Gruppe."""
import re, sys
R = re.compile(r"R(\d) Stand \((\d+), (\d+)\) Feuer ([-\d.]+) Platz ([-\d.]+)(?: Gruppe ([-\d.]+))?(?: Rest ([-\d.]+))? \((\d+) ms\)")
def lesen(p):
    aus = {}
    for z in open(p, encoding="utf-8"):
        kopf = z.split(":")[0]
        aus[kopf] = {int(m[0]): m for m in R.findall(z)}
    return aus
for p in sys.argv[1:]:
    d = lesen(p)
    print(p, len(d), "Lagen")
    for i, name in [(3, "Feuer am Stand"), (4, "Platz (Quadrat)"), (5, "Gruppe (n naechste)"), (6, "Rest-Leben (hoeher=besser)")]:
        bes = sch = gl = 0; s4 = s1 = 0.0
        for k, v in d.items():
            if 4 not in v or 1 not in v or not v[4][i]:
                continue
            a, b = float(v[4][i]), float(v[1][i]); s4 += a; s1 += b
            if b < a - 1e-6: bes += 1
            elif b > a + 1e-6: sch += 1
            else: gl += 1
        if bes + sch + gl:
            print("  %-20s R1 besser %2d schlechter %2d gleich %2d | Summe R4 %.0f R1 %.0f" % (name, bes, sch, gl, s4, s1))
    ms4 = [int(v[4][7]) for v in d.values() if 4 in v]; ms1 = [int(v[1][7]) for v in d.values() if 1 in v]
    print("  Plaene R4 %d R1 %d | ms Mittel R4 %.1f R1 %.1f" % (len(ms4), len(ms1), sum(ms4)/len(ms4), sum(ms1)/len(ms1)))
