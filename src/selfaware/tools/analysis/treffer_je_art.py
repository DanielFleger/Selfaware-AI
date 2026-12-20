"""Damage of ONE hit per (shooter type, victim type), measured from the kern's tick trace (samurai_spur.log) - Kern 132 (Lauf 131 Takt 7356:
spearman 218 with 2,860 life walked into a bowman's reach; on average the path cost 2,346, but one arrow takes 3,000).

A hit counts when exactly one enemy unit is named as attacker and it is a ranged type (spielwerte.FERNKAMPF). Per pair: the most frequent
value (mode), its count and the share of hits with exactly that value. Written to data/research/treffer_je_art.json for gruppenplan.

Run: PYTHONPATH=src python -m selfaware.tools.analysis.treffer_je_art <samurai_spur.log> [<ab_zeile>]
"""

import collections
import json
import os
import re
import sys

from selfaware import workspace
from selfaware.services import spielwerte as SW

ZEILE = re.compile(r"^\d+ \d+ \d+ (\d+) .*\| treffer (\d+) von \[(\d+)\] art \[(\d+)\]")
ZIEL = os.path.join(workspace.DATA, "treffer_je_art.json")


def messen(pfad, ab=1):
    zaehl = collections.defaultdict(collections.Counter)
    for i, z in enumerate(open(pfad, encoding="utf-8", errors="replace"), 1):
        if i < ab or "| treffer" not in z:
            continue
        m = ZEILE.match(z)
        if not m:
            continue
        opfer, schaden, _wer, art = int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4))
        if art in SW.FERNKAMPF:
            zaehl[(art, opfer)][schaden] += 1
    aus = {}
    for (art, opfer), c in sorted(zaehl.items()):
        wert, n = c.most_common(1)[0]
        aus["%d %d" % (art, opfer)] = {
            "schaden": wert,
            "treffer": n,
            "anteil": round(n / sum(c.values()), 3),
            "alle": sum(c.values()),
        }
    return aus


if __name__ == "__main__":
    erg = messen(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    json.dump(
        {"quelle": os.path.abspath(sys.argv[1]), "paare": erg},
        open(ZIEL, "w", encoding="utf-8"),
        indent=1,
    )
    for k, v in erg.items():
        print(k, v)
    print("->", ZIEL)
