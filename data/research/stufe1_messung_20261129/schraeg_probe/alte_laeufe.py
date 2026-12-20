# -*- coding: utf-8 -*-
"""Daniel 30.11.2026 20:41 "Ja, prüfen": the 10-farm runs of 29.11. as input for the diagonal-step test (crates/samurai-kern/src/bin/
schraeg.rs). For every run folder with a speed_run.jsonl and a result: granary, every farm with the tick it really stood (ordered at
the start = 0, build_later / placed_after_retry = their tick), and the game's food. A farm that was refused and never placed is left
out and the run is marked. Writes alte_laeufe.txt: "lauf <name> food <n> granary <x> <y> farms x,y,t;x,y,t;...".
"""

import glob
import io
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = []
for path in sorted(glob.glob(os.path.join(BASE, "*", "speed_run.jsonl"))):
    name = os.path.basename(os.path.dirname(path))
    rows = []
    for z in io.open(path, encoding="utf-8"):
        try:
            rows.append(json.loads(z))
        except ValueError:
            pass
    res = [r for r in rows if r.get("step") == "result" and "food_produced" in r]
    ordered = [r for r in rows if r.get("step") == "ordered"]
    if not res or not ordered or any(r.get("step") == "kern" for r in rows):
        continue                                   # Kern runs (40x) are compared with their own journal, not here
    granary = next((at for kind, at in ordered[0]["buildings"] if kind == "granary"), None)
    farms = [(at[0], at[1], 0) for kind, at in ordered[0]["buildings"] if kind == "apple_farm"]
    stood = {}
    for r in rows:
        if r.get("step") in ("build_later", "placed_after_retry") and "at" in r and "tick" in r:
            stood[tuple(r["at"])] = r["tick"]
    later = [tuple(at) for _, at in ordered[0].get("later", [])]
    missing = [at for at in later if at not in stood]
    farms += [(at[0], at[1], stood[at]) for at in later if at in stood]
    out.append("lauf %s food %d granary %d %d fehlend %d farms %s" % (
        name, res[-1]["food_produced"], granary[0], granary[1], len(missing), ";".join("%d,%d,%d" % f for f in farms)))
target = os.path.join(os.path.dirname(os.path.abspath(__file__)), "alte_laeufe.txt")
io.open(target, "w", encoding="utf-8").write("\n".join(out) + "\n")
print("\n".join(z[:150] for z in out))
sys.exit(0)
