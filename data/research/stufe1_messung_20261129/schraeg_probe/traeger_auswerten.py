# -*- coding: utf-8 -*-
"""Daniel 30.11.2026 20:44 "Ja, messen": the carry walks of the apple farmers in a Kern-187 journal against the model.

Every "abgelegt tick T bauer U bei x,y von x0,y0 dauer D" is one walk with apples from the last tree (x0,y0) to the place he was empty
again (x,y). The model (modell.rs) takes Chebyshev distance to the granary entry x WALK, then 3 apples x DROP. Prints the sums, the
ticks per tile (D minus drop time / distance) by distance band, where the farmers were when empty, and the full cycle per farmer
(ticks between two "voll"). Call: python traeger_auswerten.py <kern_bauen.txt> [entry_x entry_y]
"""

import collections
import re
import sys

WALK, DROP = 16, 5  # source: modell.rs WALK (takt.rs PICK/WALK) and DROP


def cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def main(path, ex=195, ey=324):
    entry = (int(ex), int(ey))
    ab, voll = [], collections.defaultdict(list)
    for z in open(path, encoding="utf-8"):
        m = re.match(r"abgelegt tick (\d+) bauer (-?\d+) bei (\d+),(\d+) von (\d+),(\d+) dauer (\d+)", z)
        if m:
            t, u, x, y, x0, y0, d = map(int, m.groups())
            ab.append((t, u, (x, y), (x0, y0), d))
        m = re.match(r"voll tick (\d+) bauer (-?\d+) bei (\d+),(\d+)", z)
        if m:
            voll[int(m.group(2))].append(int(m.group(1)))
    print("abgelegt-zeilen", len(ab), "bauern mit voll", len(voll))
    orte = collections.Counter(a[2] for a in ab)
    print("wo leer (haeufigste):", orte.most_common(6))
    sum_d = sum(a[4] for a in ab)
    sum_model = sum(cheb(a[3], entry) * WALK + 3 * DROP for a in ab)
    sum_model_ohne = sum(cheb(a[3], entry) * WALK for a in ab)
    print("summe dauer", sum_d, "modell mit ablegen", sum_model, "modell ohne ablegen", sum_model_ohne)
    band = collections.defaultdict(list)
    for t, u, e, s, d in ab:
        dist = cheb(s, entry)
        if dist > 0:
            band[min(dist // 5 * 5, 40)].append((d, dist, abs(s[0] - entry[0]), abs(s[1] - entry[1])))
    print("abstand_ab n mittel_dauer mittel_abstand takte_je_feld(ohne_ablegen) anteil_schraeg")
    for b in sorted(band):
        v = band[b]
        md = sum(x[0] for x in v) / len(v)
        ma = sum(x[1] for x in v) / len(v)
        schraeg = sum(min(x[2], x[3]) for x in v) / max(1, sum(x[1] for x in v))
        print(b, len(v), round(md, 1), round(ma, 1), round((md - 3 * DROP) / ma, 2), round(schraeg, 2))
    zyklen = [b - a for ts in voll.values() for a, b in zip(ts, ts[1:])]
    if zyklen:
        zyklen.sort()
        print("voller zyklus je bauer: n", len(zyklen), "median", zyklen[len(zyklen) // 2], "min", zyklen[0], "max", zyklen[-1])


if __name__ == "__main__":
    main(*sys.argv[1:])
