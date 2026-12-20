# -*- coding: utf-8 -*-
"""Daniel 30.11.2026 21:13 "Ja, nachbauen": input for crates/samurai-kern/src/bin/bauer_pruef.rs from one Kern run folder.

Writes <run>/sim_eingabe.txt with: farms (position, tick they stood, from the journal), trees (id, position, rng1, the farm's tick -
from trees_end.json, read from the game at the end of the run), farmer job ticks (journal "ohne_arbeit" drops), the granary entry,
and the game's "voll" ticks per farmer in order of first appearance (journal Kern 187+) to compare with.
Call: python sim_eingabe.py <run folder> <plan.json>
"""

import collections
import io
import json
import os
import re
import sys


def main(run, plan_path):
    plan = json.load(io.open(plan_path, encoding="utf-8"))
    text = io.open(os.path.join(run, "kern_bauen.txt"), encoding="utf-8").read()
    reihe = plan["reihe"]
    stood = {}
    for z in text.splitlines():
        m = re.match(r"(?:bau|steht) tick (\d+) nr (\d+) ", z)
        if m:
            nr, t = int(m.group(2)), int(m.group(1))
            if z.startswith("bau ") or nr not in stood:
                stood[nr] = 0 if z.startswith("steht tick 1 ") and nr not in stood else t
    farms = []
    for nr, e in enumerate(reihe):
        if e[0] == "farm" and nr in stood:
            farms.append((e[1], e[2], stood[nr], nr))
    jobs = []
    for m in re.finditer(r"ohne_arbeit tick (\d+) (-?\d+) -> (-?\d+)", text):
        t, a, b = map(int, m.groups())
        jobs += [t] * max(0, a - b)
    first = {}
    voll = collections.defaultdict(list)
    for m in re.finditer(r"^(?:s (\d+) (-?\d+) |voll tick (\d+) bauer (-?\d+) )", text, re.M):
        if m.group(1):
            first.setdefault(int(m.group(2)), int(m.group(1)))
        else:
            voll[int(m.group(4))].append(int(m.group(3)))
            first.setdefault(int(m.group(4)), int(m.group(3)))
    order = sorted(first, key=lambda u: first[u])
    trees = json.load(io.open(os.path.join(run, "trees_end.json"), encoding="utf-8"))
    out = []
    g = plan["granary"]
    out.append("granary %d %d" % (g[0] + 2, g[1] + 4))       # entry: Building +0x112/+0x114 read 30.11. 20:46 = (x+2, y+4)
    m = re.search(r"^s \d+ -?\d+ (\d+) (\d+) ", text, re.M)       # where farmers appear (the campfire), from the first step line
    # runs before Kern 188 have no step lines: the campfire tile measured in lauf10q/40o/40r on the same map (176,356)
    out.append("lager %s %s" % ((m.group(1), m.group(2)) if m else ("176", "356")))
    for x, y, t, nr in farms:
        out.append("farm %d %d %d %d" % (x, y, t, nr))
    for tr in trees:
        if tr.get("type") != 15:
            continue
        fx = [f for f in farms if 0 <= tr["x"] - f[0] - 1 <= 8 and 0 <= tr["y"] - f[1] - 1 <= 8]
        if fx:
            out.append("tree %d %d %d %d %d" % (tr["i"], tr["x"], tr["y"], tr["rng1"], fx[0][2]))
    # blocked tiles (step 3): the building squares of the plan - farm house 3x3 at the farm's corner, granary 4x4, market 5x5, hut 4x4
    # (read from the LogicLayer bit 0x400 of lauf40q, karte_40q.json, 30.11. 21:2x) - plus the fixed ones of the map (keep), taken from
    # karte_40q.json where no plan building covers them
    fuss = {"farm": 3, "granary": 4, "market": 5, "huette": 4}   # source: karte_40q.json 0x400 squares per building type
    gesperrt = set()
    for e in reihe:
        if e[0] in fuss:
            for dx in range(fuss[e[0]]):
                for dy in range(fuss[e[0]]):
                    gesperrt.add((e[1] + dx, e[2] + dy))
    karte = json.load(io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "karte_40q.json"), encoding="utf-8"))
    plan40 = json.load(io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "farmzahl", "weg40_lern",
                                            "best.txt.takt.json"), encoding="utf-8"))
    bau40 = set()
    for e in plan40["reihe"]:
        if e[0] in fuss:
            for dx in range(-1, fuss[e[0]] + 1):
                for dy in range(-1, fuss[e[0]] + 1):
                    bau40.add((e[1] + dx, e[2] + dy))
    for key, v in karte["logik"].items():
        x, y = map(int, key.split(","))
        if v & 0x400 and (x, y) not in bau40:
            gesperrt.add((x, y))
    out.append("box %d %d %d %d" % tuple(karte["box"]))
    for x, y in sorted(gesperrt):
        out.append("block %d %d" % (x, y))
    out.append("jobs " + " ".join(map(str, jobs)))
    for k, u in enumerate(order):
        out.append("voll %d %d %s" % (k, u, " ".join(map(str, voll[u]))))
    ziel = os.path.join(run, "sim_eingabe.txt")
    io.open(ziel, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print(ziel, "farmen", len(farms), "baeume", sum(1 for z in out if z.startswith("tree")), "jobs", len(jobs), "bauern", len(order))


if __name__ == "__main__":
    main(*sys.argv[1:])
