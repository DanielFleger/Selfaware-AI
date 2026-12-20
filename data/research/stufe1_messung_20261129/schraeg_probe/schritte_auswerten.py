# -*- coding: utf-8 -*-
"""Daniel 30.11.2026 20:55 "so nah wie möglich an 100% vorhersage ... in jedem": the step lines of Kern 188 ("s tick farmer x y carrying").

Per farmer the tiles in order. A step is one tile to the next: straight (one axis) or diagonal, its ticks = tick difference. Short
gaps are walking, long ones standing (picking, waiting). Prints: ticks per straight / diagonal step while walking, how often a step
jumps more than one tile, and for every carry walk (from the first carrying tile to the last) the steps taken against the straight-line
(Chebyshev) distance - steps > distance means a detour. Writes nothing.
Call: python schritte_auswerten.py <kern_bauen.txt>
"""

import collections
import re
import sys

GEHEN_MAX = 40  # source: my bound to tell walking from standing - walk steps measured 16 (29.11.) and 16.3-17.0 (lauf40n); picking 110


def main(path):
    wege = collections.defaultdict(list)
    for z in open(path, encoding="utf-8"):
        m = re.match(r"s (\d+) (-?\d+) (\d+) (\d+) ([01])$", z.strip())
        if m:
            t, u, x, y, c = map(int, m.groups())
            wege[u].append((t, x, y, c))
    print("bauern", len(wege), "zeilen", sum(len(v) for v in wege.values()))
    dauer = collections.defaultdict(list)
    spruenge = 0
    stehen = []
    for u, v in wege.items():
        for (t0, x0, y0, c0), (t1, x1, y1, c1) in zip(v, v[1:]):
            dx, dy = abs(x1 - x0), abs(y1 - y0)
            if max(dx, dy) > 1:
                spruenge += 1
                continue
            d = t1 - t0
            if d > GEHEN_MAX:
                stehen.append(d)
                continue
            art = "schraeg" if dx and dy else "gerade"
            dauer[(art, c0)].append(d)
    for k in sorted(dauer):
        w = sorted(dauer[k])
        print("schritt", k[0], "traegt" if k[1] else "leer", "n", len(w), "mittel %.2f" % (sum(w) / len(w)), "median", w[len(w) // 2],
              "haeufig", collections.Counter(w).most_common(4))
    print("spruenge ueber 1 feld", spruenge, "stehen (>%d takte) n" % GEHEN_MAX, len(stehen))
    # carry walks: steps against the straight-line distance
    umweg = []
    for u, v in wege.items():
        i = 0
        while i < len(v):
            if v[i][3] == 1:
                j = i
                while j + 1 < len(v) and v[j + 1][3] == 1:
                    j += 1
                a, b = v[i], v[j]
                schritte = j - i
                dist = max(abs(b[1] - a[1]), abs(b[2] - a[2]))
                if dist:
                    umweg.append((schritte, dist, b[0] - a[0]))
                i = j + 1
            else:
                i += 1
    if umweg:
        s = sum(x[0] for x in umweg)
        d = sum(x[1] for x in umweg)
        t = sum(x[2] for x in umweg)
        print("traege-wege n", len(umweg), "schritte", s, "luftlinie", d, "umweg %.1f %%" % ((s / d - 1) * 100),
              "takte je schritt %.2f" % (t / s), "takte je luftlinien-feld %.2f" % (t / d))


if __name__ == "__main__":
    main(*sys.argv[1:])
