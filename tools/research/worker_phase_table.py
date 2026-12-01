"""Phase table per worker (Daniel 01.12.2026 18:34: "es gibt bestimmt ganz grob immer - Bauer -> Wird zu arbeiter -> Zu Gebäude ->
Hol ressourcen -> Arbeitet -> Läd ressourcen ab").

Reads worker_states.json (tools/research/worker_state_table.py) and gives every state of every worker one of Daniel's rough phases,
decided only from what the state's code calls (the evidence column says which call decided it). This is an automatic reading of the
code, not a measurement: Kern 191 (worker_watch.log) checks it in the game.

Call: python tools/research/worker_phase_table.py <worker_states.json> <out.json>
"""

import json
import re
import sys

# generic UnitState values shared by every unit (enum_einheitenzustaende.txt)
GENERIC = {
    "108": ("other", "0x6c - common handler (not read)"),
    "109": ("work", "US_JESTER_ROAM_TO reused as 'at the workplace, working'"),
    "110": ("gone", "US_DISAPPEAR - leaves the map"),
    "111": ("gone", "US_DEATH_01"),
    "113": ("gone", "US_DEATH_03"),
    "121": ("break", "SetRestingForUnit - break"),
}
STORE_TYPES = ("Stockpile", "Granary", "Armory")


def resource_moves(res):
    """'..., RT_HOPS,-1,0x10,1' -> [('RT_HOPS', -1)]"""
    out = []
    for r in res:
        m = re.search(r"(RT_\w+)\s*,\s*(-?\w+)\s*,", r)
        if m:
            try:
                n = int(m.group(2), 0)
            except ValueError:
                n = None
            out.append((m.group(1), n, "targetID_OR_targetBuildingID" in r))
    return out


def phase_of(state, info):
    if state in GENERIC:
        return GENERIC[state]
    calls = info["calls"]
    moves = resource_moves(info["resources"])
    c = " ".join(calls)
    if "SetRestingForUnit" in c:
        return "break", "SetRestingForUnit"
    if (
        any(n is not None and n > 0 and at_store for _, n, at_store in moves)
        or "canBuildingStoreTheAmount" in c
    ):
        return (
            "deliver",
            "puts goods into the store it walked to (addResourceToStockpile > 0 at the target / canBuildingStoreTheAmount)",
        )
    if "getBuildingThatCanStoreThisResource" in c and (
        "ComputeGoodsProduced" in c or "PlayStockpileIsFullWarning" in c
    ):
        return (
            "find_store",
            "goods ready: looks for a store with room (getBuildingThatCanStoreThisResource)",
        )
    if (
        any(n is not None and n < 0 for _, n, _ in moves)
        and "setWorkplaceBuildingEntryAsTarget" in c
    ):
        return "fetch", "takes the raw material out of the store and turns to the workplace"
    if (
        "ComputeGoodsProduced" in c
        or "updateBuildingSignpostCounter" in c
        or any(n is not None and n > 0 for _, n, _ in moves)
    ):
        return (
            "work",
            "produces at the workplace (ComputeGoodsProduced / addResourceToStockpile at the workplace)",
        )
    if "ConsiderTakingABreakUnk" in c or "ConsiderHavingABreakNowUnk" in c:
        return (
            "to_building",
            "walks to the workplace; may take a break first (ConsiderTakingABreak)",
        )
    if "getBuildingThatCanStoreThisResource" in c or "getBuildingResourceAmountByUid" in c:
        return "fetch", "looks for / at the raw material"
    if any(k in c for k in ("findTree", "isFarmTile", "selectClosestTree", "find")):
        return "fetch", "looks for the raw material on the map (tree, field, rock)"
    if "setDestinationForUnit" in c or "hasUnitReachedDestination" in c:
        return (
            "walk",
            "walks (setDestinationForUnit / hasUnitReachedDestination) - purpose from the neighbours",
        )
    if state == "0":
        return "decide", "US_DETERMINE_NEXT_STATE - decides the next step"
    return "other", "not decided by a call"


def main(src, out):
    d = json.load(open(src, encoding="utf-8"))
    table = {}
    for worker, w in d.items():
        rows = []
        for s, info in sorted(w["states"].items(), key=lambda kv: (len(kv[0]), kv[0])):
            ph, why = phase_of(s, info)
            rows.append(
                {
                    "state": s,
                    "phase": ph,
                    "evidence": why,
                    "next": info["next"],
                    "moves": [list(m[:2]) for m in resource_moves(info["resources"])],
                }
            )
        table[worker] = {"address": w["address"], "rows": rows}
    json.dump(table, open(out, "w", encoding="utf-8"), indent=1)
    for worker, t in table.items():
        print(worker, " ".join("%s:%s" % (r["state"], r["phase"]) for r in t["rows"]))


if __name__ == "__main__":
    main(*sys.argv[1:])
