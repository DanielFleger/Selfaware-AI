"""One knowledge record per building for the SHC wiki - everything about the building itself, read from the game data, each value with
its source (Daniel 01.12.2026 21:03: "oben Gebaeude - Aussehen - kosten - leben und eben alles programmtechnische wie type goods aussehen
der goods"; 19:57/20:18: the record must also serve an AI).

Inputs: data/research/shc_wiki/buildings_spec.json (where to look), data/research/worker_states/data_dump.txt (exe tables),
../VillageStudio/lib/gebaeude.json (size, AIV number), data/research/shc_wiki/build_menu.json (menu button),
docs/research/shc_wiki/buildings/building_pictures.json (tools/research/building_pictures.js), the Liga balance file liga_ai.json.
Output: data/research/shc_wiki/buildings/<slug>.json

Call: python tools/research/building_record.py <liga_ai.json>
"""

import io
import json
import os
import re
import sys

ORT = os.path.join("data", "research")


def dump_table(name):
    """A table from data_dump.txt (DAT_BuildingDefinedData / DAT_UnitPropertiesDefinedData) as a list of ints."""
    for line in io.open(os.path.join(ORT, "worker_states", "data_dump.txt"), encoding="utf-8"):
        m = re.match(r"DAT_\w+\.(?:\w+\.)*?(\w+) @\S+ \S+ len=\d+ : (.*)$", line.strip())
        if m and m.group(1) == name:
            return [int(v) for v in m.group(2).split()]
    raise SystemExit("table %s not in data_dump.txt" % name)


def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def production_row(r, exe_data):
    """One line of the production summary; a value with 'from' is read from exe_data.json (dotted path), so no number is typed twice."""
    if "from" not in r:
        return r
    v = exe_data
    for k in r["from"].split("."):
        v = v[k]
    return dict(r, value=", ".join(map(str, v)) if isinstance(v, list) else str(v))


def auto_rows(name, b, gpt, eco):
    """'goods per trip' from the worker code for every building that has a worker function and no researched 'gives' row yet."""
    if any(r.get("what") == "gives" for r in b.get("production", [])):
        return []
    fn = next((e.get("update_fn") for e in eco if e["name"] == name), None)
    calls = (gpt.get(fn) or {}).get("calls") if fn else None
    if not calls:
        return []
    parts = []
    for c in calls:
        base = str(c["base"]) if c["base"] is not None else "from the variable %s" % c["base_text"]
        parts.append(
            "base %s, %s"
            % (base, "+50 productivity outside game mode GM_SOLITARY" if c["boost"] else "no boost")
        )
    return [
        {
            "what": "goods per trip (from the code)",
            "value": "; ".join(parts)
            + (" - %d calls in this worker, read the lines" % len(calls) if len(calls) > 1 else ""),
            "source": "ComputeGoodsProduced in %s at decompiled_workers.c:%s (formula: decompiled_helpers.c:4688-4715)"
            % (fn, ", ".join(str(c["line"]) for c in calls)),
        }
    ]


def liga_delivery(name, eco, liga, dmap):
    """The Liga's own goods per trip for this building's worker (checker 02.12.2026: the page showed only the base game). The rebalancer
    writes liga_ai.json resources[...].baseDelivery / skirmishBonus into the worker function named in liga_delivery_map.json."""
    fn = next((e.get("update_fn") for e in eco if e["name"] == name), None)
    out = []
    for res, f in dmap["by_resource"].items():
        attrs = liga["resources"].get(res, {})
        if f == fn and ("baseDelivery" in attrs or "skirmishBonus" in attrs):
            out.append(
                {"resource": res, "function": fn, "baseDelivery": attrs.get("baseDelivery"), "skirmishBonus": attrs.get("skirmishBonus")}
            )
    return out


def main(liga_path):
    spec = json.load(
        io.open(os.path.join(ORT, "shc_wiki", "buildings_spec.json"), encoding="utf-8")
    )["buildings"]
    liga = json.load(io.open(liga_path, encoding="utf-8"))
    gpt = json.load(
        io.open(os.path.join(ORT, "shc_wiki", "goods_per_trip.json"), encoding="utf-8")
    )["functions"]
    eco = json.load(
        io.open(os.path.join(ORT, "shc_wiki", "economy_buildings.json"), encoding="utf-8")
    )["buildings"]
    exe_data = json.load(
        io.open(os.path.join(ORT, "worker_states", "exe_data.json"), encoding="utf-8")
    )
    mtypes = json.load(io.open(os.path.join(ORT, "shc_wiki", "mapper_types.json"), encoding="utf-8"))["by_mapper"]
    vs = json.load(
        io.open(os.path.join("..", "VillageStudio", "lib", "gebaeude.json"), encoding="utf-8")
    )["gebaeude"]
    menu = json.load(io.open(os.path.join(ORT, "shc_wiki", "build_menu.json"), encoding="utf-8"))
    dmap = json.load(io.open(os.path.join(ORT, "shc_wiki", "liga_delivery_map.json"), encoding="utf-8"))
    pics = json.load(
        io.open(
            os.path.join("docs", "research", "shc_wiki", "buildings", "building_pictures.json"),
            encoding="utf-8",
        )
    )
    cost = dump_table("DAT_BUILDING_COST")
    hp = dump_table("DAT_BUILDING_HP")
    has_hp = dump_table("DAT_BuildingTypeHasHealth")
    pop = dump_table("DAT_BUILDING_NumberOfPopulationProvided")
    employees = dump_table("DAT_EmployeeCountPerBuildingType")
    worker_type = dump_table("DAT_WorkerTypeForBuildingType")
    unit_hp = dump_table("DAT_BASE_HP")
    out_dir = os.path.join(ORT, "shc_wiki", "buildings")
    os.makedirs(out_dir, exist_ok=True)
    for name, b in spec.items():
        bt = b["bt"]
        # size: VillageStudio where it has the building, else the game's own size per button (mapper_types.json, getBuildingSizeForCommand-
        # BuildingType @ 004fa550; 61 of 62 equal to VillageStudio, the apple farm differs: 10 there, 11 in the code - checker 03.12.2026) -
        # keeps 1 and 3 and the outposts are not in VillageStudio
        v = vs.get(str(b["aiv"])) or {}
        code_size = (mtypes.get(b["menu_mapper"]) or {}).get("size")
        lb = liga["buildings"].get(b["liga_key"], {})
        button = next(
            (
                dict(i, tab_group=g)
                for g, items in menu["groups"].items()
                for i in items
                if i.get("mapper_name") == b["menu_mapper"]
            ),
            None,
        )
        wt = worker_type[bt]
        rec = {
            "name": name,
            "_sources": {
                "exe": "data/research/worker_states/data_dump.txt (DAT_BuildingDefinedData, DAT_UnitPropertiesDefinedData)",
                "liga": liga_path.replace("\\", "/").split("common/")[-1],
                "villagestudio": "VillageStudio/lib/gebaeude.json",
            },
            "code": {
                "building_type": bt,
                "building_type_name": b["bt_name"],
                "aiv_number": b["aiv"],
                "menu_mapper": b["menu_mapper"],
                "menu_mappers_also": b.get("menu_mappers_also", []),
                "size_tiles": "%dx%d" % (v["b"], v["h"]) if v else ("%dx%d" % (code_size, code_size) if code_size else None),
                "size_source": "VillageStudio/lib/gebaeude.json" if v else "code: getBuildingSizeForCommandBuildingType @ 004fa550 (mapper_types.json)",
                "size_code": code_size,
            },
            "cost": {
                "order": ["wood", "stone", "iron", "pitch", "gold"],
                "game": cost[bt * 5 : bt * 5 + 5],
                "liga": lb.get("cost"),
                "source": "DAT_BUILDING_COST[%d] (exe); " % bt
                + (
                    "liga_ai.json buildings['%s'].cost" % b["liga_key"]
                    if b["liga_key"]
                    else "the Liga file has no entry"
                ),
            },
            "health": {
                "has_health": bool(has_hp[bt]),
                "game": hp[bt],
                "liga": lb.get("health"),
                "source": ("DAT_BuildingTypeHasHealth / DAT_BUILDING_HP[%d] (exe); " % bt)
                + ("liga_ai.json health" if b["liga_key"] else "the Liga file has no entry"),
            },
            "population_provided": {
                "game": pop[bt],
                "source": "DAT_BUILDING_NumberOfPopulationProvided[%d]" % bt,
            },
            # how many workers the building takes: 1 = one worker of DAT_WorkerTypeForBuildingType; more: quarry 3 masons, iron mine
            # 1 miner + 1 iron fetcher, mill / water pot 3 (processBuildingIDsNeedPeasantsQueue 0x0040F9D0,
            # funktionswissen/eingang/spiel_051.txt:1069-1160, reconstructed export)
            "employees": {
                "game": employees[bt],
                "source": "DAT_EmployeeCountPerBuildingType[%d] (exe, data_dump.txt:15); processBuildingIDsNeedPeasantsQueue 0x0040F9D0 "
                "(spiel_051.txt:1069-1160): 1 = one worker, quarry 3 masons, iron mine miner + iron fetcher, mill and water pot 3" % bt,
            },
            "workers": {
                "unit_type": wt,
                "names": b["workers"],
                "unit_hp_game": unit_hp[wt] if wt else None,
                "unit_liga": {k: liga["units"].get(k) for k in b["workers"] if k in liga["units"]},
                "source": "DAT_WorkerTypeForBuildingType[%d], DAT_BASE_HP[%d] (exe); liga_ai.json units"
                % (bt, wt),
            },
            "goods": [
                dict(g, liga=liga["resources"].get(g["liga_key"]) if g.get("liga_key") else None)
                for g in b["goods"]
            ],
            "menu_button": button,
            # map/help pictures plus strips drawn from a .gm1 by building_extra_pictures.py (buildings_spec "extra_pictures")
            "pictures": pics.get(name, [])
            + [{k: e[k] for k in ("file", "what", "source")} for e in b.get("extra_pictures", [])],
            "anim_gm1": b.get("anim_gm1"),
            "note": b.get("note"),
            "production": [production_row(r, exe_data) for r in b.get("production", [])]
            + auto_rows(name, b, gpt, eco),
            "liga_delivery": liga_delivery(name, eco, liga, dmap),
            "blocks": b.get("blocks", []),
            # Liga values of the fear factor for the balance switch (only for good / bad things, 03.12.2026)
            "fear_liga": liga.get("fear_factor") if "fear_factor" in b.get("blocks", []) else None,
            "store_rts": b.get("store_rts", []),
            "stage": b.get("stage", "B"),
        }
        path = os.path.join(out_dir, slug(name) + ".json")
        io.open(path, "w", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False, indent=1))
        print(path, rec["cost"], rec["health"], rec["workers"]["unit_hp_game"])


if __name__ == "__main__":
    main(*sys.argv[1:])
