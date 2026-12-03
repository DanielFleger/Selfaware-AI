"""Stage A of 'all buildings' (Daniel 01.12.2026 23:16: "ja mache direkt alle gebaeude nacheinander danke"): fills
data/research/shc_wiki/buildings_spec.json for every economy building from the game data, so every building gets its page at once.
Hand-researched entries (like the woodcutter's) are never overwritten - only missing buildings are added, and a later stage B
replaces the generated fields by researched ones.

Where each field comes from:
- order, mapper, page name, Liga key: data/research/shc_wiki/economy_buildings.json (build-menu order from the exe; names paired by hand)
- building type (BT): data/research/shc_wiki/building_types.json (exe switch 0x00409930), BT name and AIV number from
  ../VillageStudio/lib/gebaeude.json (entry with this mapper; cross-checked 56/56 with the exe switch)
- workers: DAT_WorkerTypeForBuildingType (data_dump.txt) -> the worker of that unit type in worker_states_from_code.json; the
  'also' list in economy_buildings.json adds building-side sections (quarry, iron mine)
- map picture: ../VillageStudio/lib/gebaeude_bilder.json, only 'sicher' and Daniel-confirmed entries (never 'vermutet')
- help picture: gfx/ST<BT>_*.tgx (the number in the file name is the building type - ST03 woodcutter, ST07 hunter, ST12 fletcher)
- building video: binks/st<BT>_*.bik when it exists

Call: python tools/research/building_spec_auto.py <game dir>
"""

import io
import json
import os
import re
import sys

D = os.path.join("data", "research")
# the code export's types (engine-knowledge, Daniel's Work folder)
TYPES = os.path.join(os.path.expanduser("~"), "Desktop", "Work", "engine-knowledge", "exports", "reference", "types.json")
GM_NAME_TABLE = 7749696 - 17 * 1000  # source: exe_data.json graphics_by_worker (1000-byte records, body_peasant = id 17 at file offset 7749696)
GM_NAME_SIZE = 1000  # source: exe_data.json graphics_by_worker (1000-byte records)
VS = os.path.join("..", "VillageStudio", "lib")


def dump_table(name):
    for line in io.open(os.path.join(D, "worker_states", "data_dump.txt"), encoding="utf-8"):
        m = re.match(r"DAT_\w+\.(?:\w+\.)*?(\w+) @\S+ \S+ len=\d+ : (.*)$", line.strip())
        if m and m.group(1) == name:
            return [int(v) for v in m.group(2).split()]
    raise SystemExit("table %s not in data_dump.txt" % name)


def map_picture(aiv, pics):
    for section in ("sicher", "von_daniel", "von_daniel_4x4"):
        e = pics.get(section, {}).get(str(aiv))
        if isinstance(e, dict) and e.get("bild") and "#" in e["bild"]:
            f, n = e["bild"].split("#")
            return {
                "gm1": "gm/%s.gm1" % f,
                "start": int(n),
                "source": "VillageStudio/lib/gebaeude_bilder.json '%s' %s: %s"
                % (section, aiv, e["bild"]),
            }
    return None


def code_picture(bt, sprite, sheet, game):
    """The building's picture as setupBuildingData sets it: DAT_Building_Sprite_ID_Array_1[type] (+ variation 0) on sheet
    DAT_Building_SpriteSheet_ID_Array_1[type] (export 00420d20 lines 111-117; gfx numbers count from 1). Used only where VillageStudio has
    no confirmed picture (checker 03.12.2026: the code formula matches 44 of 62 confirmed ones exactly; the 7 workshops are +128 off, the other 11 by
    their own amounts - what those pictures are was not checked)."""
    exe = open(os.path.join(game, "Stronghold Crusader.exe"), "rb").read()
    name_at = GM_NAME_TABLE + sheet[bt] * GM_NAME_SIZE
    gm = exe[name_at : exe.index(b"\x00", name_at)].decode("latin1")
    return {
        "gm1": "gm/%s.gm1" % gm,
        "start": sprite[bt] - 1,
        "source": "code: DAT_Building_Sprite_ID_Array_1[%d] = %d on sheet %d (%s), setupBuildingData export 00420d20 lines 111-117"
        % (bt, sprite[bt], sheet[bt], gm),
    }


def by_bt(game, folder, ext, bt):
    """Files named <st|ST><bt>_*.<ext> - the help pictures and videos carry the building type in their name."""
    out = []
    for f in sorted(os.listdir(os.path.join(game, folder))):
        m = re.match(r"(?i)st0*(\d+)[_-].*\.%s$" % ext, f)
        if m and int(m.group(1)) == bt:
            out.append("%s/%s" % (folder, f))
    return out


def main(game):
    eco = json.load(
        io.open(os.path.join(D, "shc_wiki", "economy_buildings.json"), encoding="utf-8")
    )["buildings"]
    bts = json.load(io.open(os.path.join(D, "shc_wiki", "building_types.json"), encoding="utf-8"))[
        "by_building_type"
    ]
    gb = json.load(io.open(os.path.join(VS, "gebaeude.json"), encoding="utf-8"))["gebaeude"]
    pics = json.load(io.open(os.path.join(VS, "gebaeude_bilder.json"), encoding="utf-8"))
    workers = json.load(
        io.open(os.path.join(D, "worker_states", "worker_states_from_code.json"), encoding="utf-8")
    )["workers"]
    spec_path = os.path.join(D, "shc_wiki", "buildings_spec.json")
    spec = json.load(io.open(spec_path, encoding="utf-8"))
    worker_type = dump_table("DAT_WorkerTypeForBuildingType")
    sprite = dump_table("DAT_Building_Sprite_ID_Array_1")
    sheet = dump_table("DAT_Building_SpriteSheet_ID_Array_1")
    by_type = {}
    for k, w in workers.items():
        if w.get("type") is not None:
            by_type.setdefault(int(w["type"]), []).append(k)
    mapper_bt = {v["mapper_name"]: int(k) for k, v in bts.items() if v.get("mapper_name")}
    by_mapper = json.load(io.open(os.path.join(D, "shc_wiki", "mapper_types.json"), encoding="utf-8"))["by_mapper"]
    # building type names of the code (types.json BuildingType) for buildings VillageStudio does not list (keeps 1 and 3, outposts)
    bt_names = {}
    for x in json.load(io.open(TYPES, encoding="utf-8")) if os.path.exists(TYPES) else []:
        if isinstance(x, dict) and x.get("path", "").endswith("/BuildingType"):
            bt_names = {int(v): n for n, v in re.findall(r"(BT_\w+): (\d+)", x["definition"])}
    added, kept = [], []
    order = []
    for e in eco:
        order.append(e["name"])
        if e["name"] in spec["buildings"]:
            kept.append(e["name"])
            continue
        aiv, v = next(
            ((a, x) for a, x in gb.items() if x.get("mapperName") == e["mapper"]), (None, None)
        )
        # button -> building type as the game converts it (convertCommandBuildingTypeToBuildingType @ 00409370, mapper_bt_read.py);
        # it also knows the variant buttons (gatehouse 1A/1B, garden 7) that the other direction names only once (03.12.2026)
        bt = mapper_bt.get(e["mapper"])
        if bt is None:
            bt = (by_mapper.get(e["mapper"]) or {}).get("bt")
        if bt is None:
            raise SystemExit("%s: mapper %s not in building_types.json" % (e["name"], e["mapper"]))
        if v and v.get("laufzeit") != bt:
            raise SystemExit(
                "%s: VillageStudio says BT %s, the exe switch says %s"
                % (e["name"], v.get("laufzeit"), bt)
            )
        wt = worker_type[bt]
        names = list(by_type.get(wt, [])) if wt else []
        names += [x for x in e.get("also", []) if x not in names]
        gfx = by_bt(game, "gfx", "tgx", bt)
        rec = {
            "bt": bt,
            "bt_name": (v.get("laufzeitName") if v else None) or bt_names.get(bt),
            "aiv": int(aiv) if aiv else None,
            "menu_mapper": e["mapper"],
            "menu_mappers_also": e.get("menu_mappers_also", []),
            "liga_key": e["liga_key"],
            "workers": names,
            "worker_unit_type": wt,
            "map_picture": (map_picture(aiv, pics) if aiv else None) or code_picture(bt, sprite, sheet, game),
            "gfx": gfx,
            "videos": by_bt(game, "binks", "bik", bt),
            "goods": [],
            "stage": "A - generated by tools/research/building_spec_auto.py from the game data; goods, production, states not researched yet",
            "note": "Generated page (stage A): pictures, cost, health, workers and menu button come from the game data; goods, "
            "production and the worker's states with animations are not researched for this building yet.",
        }
        spec["buildings"][e["name"]] = rec
        added.append(e["name"])
    spec["order"] = order
    io.open(spec_path, "w", encoding="utf-8").write(
        json.dumps(spec, ensure_ascii=False, indent=1) + "\n"
    )
    print("added", len(added), "kept", len(kept), kept)
    for n in added:
        r = spec["buildings"][n]
        print(
            "  %-15s BT %-3s AIV %-4s workers %-30s map %-5s gfx %d video %d"
            % (
                n,
                r["bt"],
                r["aiv"],
                ",".join(r["workers"]) or "-",
                "yes" if r["map_picture"] else "no",
                len(r["gfx"]),
                len(r["videos"]),
            )
        )


if __name__ == "__main__":
    main(*sys.argv[1:])
