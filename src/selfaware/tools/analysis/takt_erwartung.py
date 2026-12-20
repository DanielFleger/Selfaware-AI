# -*- coding: utf-8 -*-
"""Expectation for runs with the Takt-Bauer in the Kern (#367, docs/plans/Plan_Takt_Bauer.md).

Daniel 30.11.2026 18:04 "bitte so bauen", 18:11 "Ja, in den Kern"; huts as their own plan entries (~17:5x); Daniel 29.11. 21:5x on
choosing: "nimm einfach die die am meisten erwartbaren äpfel geben". For a plan with farms (plan20/plan40 of 29.11.) this builds the
Kern's order: granary, market, farms in plan order with their earliest tick, and places every hut where food_economy.simulate_takt
gives the most food - either at tick 0 (sent while held, like the first farms) or at a place in the order (built in the first tick
its wood is there). Greedy, one hut after the other. Writes <plan>_takt.json (laufart farmzahl_frei, takt_bauer) and the table.

Call: PYTHONPATH=src python -m selfaware.tools.analysis.takt_erwartung <plan.json> [...]
"""

import io
import json
import os
import sys

from selfaware.tools.analysis import food_economy as E

PICK, WALK = (
    110,
    16,
)  # source: best fit of 13 runs on 29.11.2026 (walk 16 measured 22:06, pick 110 fitted, error sum 141)


def base_order(plan):
    return [["granary", *plan["granary"], 0], ["market", *plan["market"], 0]] + [
        ["farm", x, y, t] for x, y, t in plan["farms"]
    ]


def food_of(plan, reihe):
    return E.simulate_takt({"granary": plan["granary"], "reihe": reihe}, PICK, WALK)[0]


# "neben" (Daniel 19:36 "Ja, so" on "Steht eine Farm neben einer Huette, wird die Farm vor der Huette gebaut"): a farm whose area is at
# most this many tiles from the hut - the mothers and children near huts stood 1, 1, 1, 1, 2, 2 tiles away (the next ones at 9+)
NEBEN = 2  # source: fakt: data/research/stufe1_messung_20261129/takt_bauer/lauf40c/muetter_kinder_abstand.json


def luecke(a, b):
    """Free tiles between two squares (x, y, size); 0 = touching or overlapping."""
    ax, ay, asz = a
    bx, by, bsz = b
    return max(bx - (ax + asz), ax - (bx + bsz), by - (ay + asz), ay - (by + bsz), -1) + 1


def place_huts(plan):
    """Greedy: each hut at tick 0 or at every place of the order (earliest tick 1); keep the best. Returns order and the tried table.
    vorgabe markt_huetten_weg: a hut never comes before a farm next to it (luecke <= NEBEN) - mothers and children would block it."""
    reihe = base_order(plan)
    tried = []
    for hx, hy in plan.get("hovels", []):
        best = None
        nachbarn = [
            i
            for i, e in enumerate(reihe)
            if e[0] == "farm" and luecke((e[1], e[2], 10), (hx, hy, 4)) <= NEBEN
        ]  # vorgabe: markt_huetten_weg
        frueh = max(nachbarn, default=1) + 1
        nur_takt0 = all(reihe[i][3] == 0 for i in nachbarn)  # vorgabe: markt_huetten_weg
        for pos in range(max(2, frueh), len(reihe) + 1):
            for ab in (0, 1):
                if ab == 0 and (
                    pos != max(2, frueh) or not nur_takt0
                ):  # vorgabe: markt_huetten_weg
                    continue  # ab 0 is sent at tick 0 in plan order; only if every neighbour farm goes then too
                cand = reihe[:pos] + [["huette", hx, hy, ab]] + reihe[pos:]
                f = food_of(plan, cand)
                tried.append({"hut": [hx, hy], "pos": pos, "ab": ab, "food": f})
                if best is None or f > best[0]:
                    best = (f, cand)
        reihe = best[1]
    return reihe, tried


def main(*paths):
    rows = []
    for path in paths:
        plan = json.load(io.open(path, encoding="utf-8"))
        old = E.simulate(plan, PICK, WALK)[0]
        no_huts = food_of(plan, base_order(plan))
        reihe, tried = place_huts(plan)
        food, ready, huts, log = E.simulate_takt(
            {"granary": plan["granary"], "reihe": reihe}, PICK, WALK
        )
        out = dict(plan)
        out.update(
            {
                "laufart": "farmzahl_frei",
                "takt_bauer": True,
                "economy": True,
                "reihe": reihe,
                "daniel": "30.11.2026 18:04 bitte so bauen / 18:11 Ja, in den Kern - Takt-Bauer, Huetten als eigene Eintraege",
                "erwartung": {
                    "modell_takt": food,
                    "modell_monat_alt": old,
                    "ohne_huetten": no_huts,
                    "huetten_takte": huts,
                    "farm_takte": [r for r, e in zip(ready, reihe, strict=False) if e[0] == "farm"],
                    "pick": PICK,
                    "walk": WALK,
                },
            }
        )
        target = path[:-5] + "_takt.json"
        io.open(target, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
        io.open(path[:-5] + "_takt_versuche.json", "w", encoding="utf-8").write(
            json.dumps(tried, indent=1)
        )
        rows.append(
            {
                "plan": os.path.basename(path),
                "farms": len(plan["farms"]),
                "huts": len(plan.get("hovels", [])),
                "model_month_old": old,
                "model_tick": food,
                "without_huts": no_huts,
                "hut_ticks": huts,
                "file": target,
            }
        )
        print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
    return rows


if __name__ == "__main__":
    main(*sys.argv[1:])
