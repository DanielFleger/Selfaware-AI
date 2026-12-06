"""Properties every building has in the code tables but the wiki did not show yet (plan step 2, Daniel 06.12.2026 16:52 "Ja, weiter";
list in Documents/DD-Berichte/SAI/SAI_2026-12-06_wiki-plan-gebaeude.html point 3): where it may be placed, its height, what is left
after destruction, whether it counts as an enemy building for placing near it, what demolishing gives back.

Sources (all read 06.12.2026):
- placement: isBuildingPlacementAllowedAtTile @ 004f9a60 reads DAT_BuildingPlacement_HeightLimit (>= 0: highest tile allowed,
  < 0: lowest), _MaxHeightDifference (+ the lowest tile of the footprint), _Property_4 (rock, bit 0x80), _Property_6 (marsh,
  0x20000000), _Property_7 (dug moat, 0x40000000); checkBuildingCanBePlacedHere @ 005037b0 sets Property_4 to 0 for human players
  (lines 71-75), so rock is for AI players only; Property_3 and _5 are copied there but no reader was found in the export.
- height: DAT_BuildingHeights; keeps, gatehouses, towers and the placed siege tower take a fixed number from
  getBuildingHeightForBuildingID @ 00409db0 instead (getTotalHeightAt @ 004ffba0, returnSomeHeight @ 004ff990).
- rubble: DAT_BuildingShowRubbleWhenDestroyed (destroyBuilding @ 0041a7a0, clearBuildingFootprintAndResetUnits @ 004fab70,
  updateGfxLayer @ 00509180 draws gm/tile_ruins.gm1).
- enemy building: DAT_BuildingTypeOwnable - its only reader is isOpponentBuildingInRange @ 004a9200 (placing near opponents).
- demolish: MenuItemActionHandler_BuildMenu_DeleteAction @ 004387d0 sends 50 (0x32) -> giveBackResourceForDestroyedBuilding @
  00421d70: every cost part x 50 / 100, rounded down (computed on the page from the cost row).
Team-Liga: which of these functions differ in the running Liga game is read from code_abgleich.json (lauf_s_20261103).

Call: python tools/research/building_properties.py <export functions dir> <code_abgleich.json>
Writes data/research/shc_wiki/building_properties.json.
"""

import io
import json
import os
import re
import sys

R = os.path.join("data", "research")
FUNCS = {"004f9a60": "isBuildingPlacementAllowedAtTile", "005037b0": "checkBuildingCanBePlacedHere",
         "00409db0": "getBuildingHeightForBuildingID", "004ffba0": "getTotalHeightAt", "004ff990": "returnSomeHeight",
         "0041a7a0": "destroyBuilding", "004fab70": "clearBuildingFootprintAndResetUnits", "004a9200": "isOpponentBuildingInRange",
         "004387d0": "MenuItemActionHandler_BuildMenu_DeleteAction", "00421d70": "giveBackResourceForDestroyedBuilding",
         "00536780": "isTowerTileOvercrowdedByCurrentPlayer", "004348d0": "MenuItemActionHandler_InGameMenu_UnitSelectionAndControlsUnk",
         "00481f40": "ClickDestroyBuilding", "00504a30": "evaluateBuildingPlacementAtCursor", "004cb810": "destroyHouse"}


def dump():
    out = {}
    for line in io.open(os.path.join(R, "worker_states", "data_dump.txt"), encoding="utf-8"):
        m = re.match(r"DAT_\w+\.(?:\w+\.)*?(\w+) @\S+ \S+ len=\d+ : (.*)$", line.strip())
        if m and re.fullmatch(r"[-\d ]+", m.group(2)):
            out[m.group(1)] = [int(v) for v in m.group(2).split()]
    return out


def rec_file(name):
    """File of a building record by its page name (data/research/shc_wiki/buildings/*.json)."""
    bdir = os.path.join(R, "shc_wiki", "buildings")
    for f in os.listdir(bdir):
        if json.load(io.open(os.path.join(bdir, f), encoding="utf-8"))["name"] == name:
            return f
    raise SystemExit("no record for " + name)


def main(funcs, abgleich):
    d = dump()
    code = json.load(io.open(os.path.join(funcs, "00409db0.json"), encoding="utf-8"))["pseudocode"]
    # the fixed heights: 'case BT_X: [case BT_Y:] return N;'
    fixed = {}
    for block in re.finditer(r"((?:case BT_[A-Z0-9_]+:\s*)+)return (0x[0-9a-f]+|\d+);", code):
        v = int(block.group(2), 0)
        for name in re.findall(r"case (BT_[A-Z0-9_]+):", block.group(1)):
            fixed[name] = v
    refund = re.search(r"DAT_GameCommandParam1 = (0x[0-9a-f]+);", json.load(io.open(os.path.join(funcs, "004387d0.json"),
                                                                                       encoding="utf-8"))["pseudocode"])
    # units on towers and keeps (Daniel 03.12.2026 17:48: "wie viele einheiten default auf ein gebäude kommen können"):
    # isTowerTileOvercrowdedByCurrentPlayer @ 00536780 - which types it checks and the special lookout-tower number
    crowd = json.load(io.open(os.path.join(funcs, "00536780.json"), encoding="utf-8"))["pseudocode"]
    head = crowd[: crowd.index("uVar5 = DAT_BuildingsState")]
    crowd_types = set(re.findall(r"BVar1 == (BT_[A-Z0-9_]+)", head))
    special = {m.group(1): int(m.group(2), 0) for m in re.finditer(r"if \(BVar1 == (BT_[A-Z0-9_]+)\) \{\s*local_8 = (\d+);", crowd)}
    changed = {f["adresse"] for f in json.load(io.open(abgleich, encoding="utf-8"))}
    spec = json.load(io.open(os.path.join(R, "shc_wiki", "buildings_spec.json"), encoding="utf-8"))["buildings"]
    out = {}
    for name, b in spec.items():
        bt, btn = b["bt"], b["bt_name"]
        out[name] = {
            "bt": bt,
            "height_limit": d["DAT_BuildingPlacement_HeightLimit"][bt],
            "max_height_difference": d["DAT_BuildingPlacement_MaxHeightDifference"][bt],
            "on_rock_ai_only": bool(d["DAT_BuildingPlacement_Property_4"][bt]),
            "on_marsh": bool(d["DAT_BuildingPlacement_Property_6"][bt]),
            "on_dug_moat": bool(d["DAT_BuildingPlacement_Property_7"][bt]),
            "height": fixed.get(btn, d["DAT_BuildingHeights"][bt]),
            "height_from": "getBuildingHeightForBuildingID @ 00409db0" if btn in fixed else "DAT_BuildingHeights[%d]" % bt,
            "rubble": bool(d["DAT_BuildingShowRubbleWhenDestroyed"][bt]),
            "enemy_building": bool(d["DAT_BuildingTypeOwnable"][bt]),
        }
        if btn in crowd_types:
            size = json.load(io.open(os.path.join(R, "shc_wiki", "buildings", rec_file(name)), encoding="utf-8"))["code"]["size_code"]
            out[name]["order_places"] = special.get(btn, size * size)
            out[name]["order_places_from"] = "fixed %d for %s" % (special[btn], btn) if btn in special else "%d x %d tiles" % (size, size)
        elif btn in ("BT_GATEHOUSESMALL", "BT_GATEHOUSELARGE", "BT_MANORHOUSE"):
            out[name]["order_places"] = None
    res = {
        "_about": __doc__.split("\n\n")[0],
        "refund_percent": int(refund.group(1), 0),
        "liga_changed_functions": sorted("%s %s" % (a, FUNCS[a]) for a in FUNCS if a in changed),
        "liga_unchanged_functions": sorted("%s %s" % (a, FUNCS[a]) for a in FUNCS if a not in changed),
        "buildings": out,
    }
    p = os.path.join(R, "shc_wiki", "building_properties.json")
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)
    print("fixed heights", fixed, "refund", res["refund_percent"], "liga changed", res["liga_changed_functions"])
    for k in ("Woodcutter hut", "Granary", "Stronghold", "Look out Tower", "Small stone gatehouse", "Wheat farm", "Pitch ditch"):
        print(k, out[k])


if __name__ == "__main__":
    main(*sys.argv[1:])
