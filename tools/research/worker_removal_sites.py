"""Where a worker leaves the map: every line in a worker function that sets logicalState = ULS_REMOVE (removed at once) or
state = US_DISAPPEAR (110: fades out, then removed), with the state handler it stands in and the call just before it
(e.g. setWorkplaceBuildingEntryAsTarget returned 0 = the workplace entrance cannot be reached).

The state of a line is the last "UVarN == <state>" / "UVarN != <state>" test above it inside the same function - a heuristic
for the decompiler's if-chains; every row carries its line, so it can be checked by eye.

Call: python tools/research/worker_removal_sites.py > data/research/worker_states/removal_sites.json
"""

import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ORT = os.path.join(HERE, "..", "..", "data", "research", "worker_states")
DUMPS = ("decompiled_workers.c", "decompiled_town.c")
# enum values, types.json (engine-knowledge export) - the names the decompiler prints for states
ENUM = {
    "US_DETERMINE_NEXT_STATEUnk": 0, "US_IDLEUnk": 1, "US_RELOAD_WEAPONUnk": 4, "US_AIM_WEAPONUnk": 5,
    "US_FIRE_WEAPONUnk": 6, "US_LOOK_AROUNDUnk": 7, "US_STAND_UPUnk": 8, "US_STAND_UPUnk|US_IDLEUnk": 9,
    "US_SIT_DOWNUnk": 11, "US_MELEE_ATTACK": 106, "US_JESTER_ROAM_TO": 109, "US_DISAPPEAR": 110, "US_DEATH_01": 111,
    "US_DEATH_03": 113, "US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk": 121,
}
CAUSES = ("setWorkplaceBuildingEntryAsTarget", "setDestinationForUnit", "buildingIsAccessible", "checkIfCitizenUnitIsAliveBasedOnState")


def state_value(txt):
    txt = txt.strip("() ")
    if txt in ENUM:
        return ENUM[txt]
    try:
        return int(txt, 0)
    except ValueError:
        return txt


def main():
    out = {}
    for dump in DUMPS:
        lines = io.open(os.path.join(ORT, dump), encoding="utf-8").read().split("\n")
        func, state = None, None
        for n, line in enumerate(lines, 1):
            m = re.match(r"// =+ .*::(Update\w+) @ ([0-9a-f]+) =+", line)
            if m:
                func, state = m.group(1), None
                continue
            if not func:
                continue
            m = re.search(r"UVar\d+ [!=]= (\(?[A-Za-z_|0-9]+\)?)\)", line)
            if m:
                state = state_value(m.group(1))
            what = "removed at once (ULS_REMOVE)" if "logicalState = ULS_REMOVE" in line else (
                "-> 110 disappear" if re.search(r"state\.generic = US_DISAPPEAR;", line) else None)
            if not what:
                continue
            back = " ".join(lines[max(0, n - 12) : n - 1])
            cause = [c for c in CAUSES if c in back]
            out.setdefault(func, []).append(
                {"line": "%s:%d" % (dump, n), "state_test_above": state, "what": what, "calls_just_before": cause}
            )
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
