"""How much fits into each store, read from the game code (Daniel 06.12.2026 16:15: "schau da nach wie viel kapazität pro
ressource/essen/waffen in jeweils deren lager passen").

Which store takes which good: DAT_StorageBuildingTypeArray (data_dump.txt) - 10 stockpile, 19 granary, 11 armory, 40 keep.
- Stockpile: every place holds ONE good at a time, up to DAT_StorageLimitResourceTypeArray[good] (buildingHasSpaceForResource
  @ 0040be70; computeResourceSumForBuilding @ 0040c130 sets the place's limit from its first good).
- Granary: all foods together up to the number in getResourceCountThatCanBeDeposited(..., N) called by addResourceToGranary
  @ 0041bc10 (sum of all goods of the granary, computeResourceSumForBuilding).
- Armory: all weapons and armour together up to the start value in computeArmoryRemainingCapacity @ 0040c0d0.
- Keep (gold): getResourceSpace @ 0040c1f0 answers a fixed number for storage type 40 without looking at any building.
The numbers 250 / 50 / 1000000 are read out of the exported pseudocode, not typed in; the Team-Liga check uses code_abgleich.json (whole functions in the running game) and the files
between the base game exe and the Team-Liga exe. The Liga balance file has no storage key (config_schema.json, read 06.12.2026).

Call: python tools/research/storage_capacity.py <export functions dir> <base game exe> <Team-Liga exe> <code_abgleich.json> <types.json>
Writes data/research/shc_wiki/storage.json.
"""

import io
import json
import os
import re
import struct
import sys

R = os.path.join("data", "research")
STORE_TYPES = {10: "Stockpile", 19: "Granary", 11: "Armory", 40: "keep"}  # source: DAT_StorageBuildingTypeArray values, BuildingType enum (types.json)


def dump():
    out = {}
    for line in io.open(os.path.join(R, "worker_states", "data_dump.txt"), encoding="utf-8"):
        m = re.match(r"DAT_\w+\.(?:\w+\.)*?(\w+) @\S+ \S+ len=\d+ : (.*)$", line.strip())
        if m and re.fullmatch(r"[-\d ]+", m.group(2)):
            out[m.group(1)] = [int(v) for v in m.group(2).split()]
    return out


def code(funcs, addr):
    return json.load(io.open(os.path.join(funcs, "%s.json" % addr), encoding="utf-8"))["pseudocode"]


def number(text, pattern):
    m = re.search(pattern, text)
    if not m:
        raise SystemExit("pattern not found: %s" % pattern)
    v = m.group(1)
    return int(v, 16) if v.startswith("0x") else int(v)


def file_offset(exe, va):
    pe = struct.unpack_from("<I", exe, 0x3C)[0]
    nsec = struct.unpack_from("<H", exe, pe + 6)[0]
    optsz = struct.unpack_from("<H", exe, pe + 20)[0]
    base = struct.unpack_from("<I", exe, pe + 24 + 28)[0]
    for i in range(nsec):
        vsize, sva, _rsz, raw = struct.unpack_from("<IIII", exe, pe + 24 + optsz + 40 * i + 8)
        if sva <= va - base < sva + vsize:
            return raw + va - base - sva
    raise ValueError(hex(va))


STORAGE_FUNCS = ("0040be70", "0040c0d0", "0040c060", "0041bc10", "0040c1f0", "00422230", "0040c130", "0040bfa0")


def main(funcs, exe_game, exe_liga, abgleich, types_json):
    d = dump()
    # the code's own names of the resource types (checker 06.12.2026: RT 5 and 8 are RT_PARTIALSTONE / RT_PARTIALPITCH, not goods)
    tj = io.open(types_json, encoding="utf-8").read()
    block = tj[tj.index("/_HoldStrong/Game/Resources/ResourceType\\n"):]
    rt_name = {int(v): k for k, v in re.findall(r"\\t(RT_[A-Z_]+): (\d+)", block[: block.index('"}')])}
    # the running Team-Liga game against the base-game export, whole functions (lauf_s_20261103/code_abgleich.json)
    changed = {f["adresse"]: f["funktion"] for f in json.load(io.open(abgleich, encoding="utf-8"))}
    in_game = {a: (a not in changed) for a in STORAGE_FUNCS}
    granary_menu = changed.get("0043b3b0")
    limit, where = d["DAT_StorageLimitResourceTypeArray"], d["DAT_StorageBuildingTypeArray"]
    granary = number(code(funcs, "0041bc10"), r"getResourceCountThatCanBeDeposited\(buildingID,resourceType,(0x[0-9a-f]+|\d+)\)")
    armory = number(code(funcs, "0040c0d0"), r"iVar1 = (0x[0-9a-f]+|\d+);")
    gold = number(code(funcs, "0040c1f0"), r"return (\d+);")
    a, b = open(exe_game, "rb").read(), open(exe_liga, "rb").read()
    same = {}
    for addr in ("0040be70", "0040c0d0", "0041bc10", "0040c1f0", "00422230"):
        va = int(addr, 16)
        same[addr] = a[file_offset(a, va) : file_offset(a, va) + 160] == b[file_offset(b, va) : file_offset(b, va) + 160]
    table_bytes = struct.pack("<%di" % len(limit), *limit)
    goods = {g["rt"]: g for g in json.load(io.open(os.path.join(R, "shc_wiki", "goods.json"), encoding="utf-8"))["goods"]}
    stores = {}
    for rt, bt in enumerate(where):
        if bt in STORE_TYPES and rt in goods:
            stores.setdefault(STORE_TYPES[bt], []).append(rt)
    out = {
        "_about": __doc__.split("\n\n")[0],
        "liga": {
            "unchanged_in_running_liga_game": in_game,
            "abgleich": "data/research/auge_plan/lauf_s_20261103/code_abgleich.json (running Team-Liga game vs base-game export, whole "
            "functions); the granary MENU drawing differs there (%s, 200 -> 250 at 0x0043b6e9) - only what the menu shows" % granary_menu,
            "first_160_bytes_equal_in_files": same,
            "limit_table_found_in_liga_exe": b.count(table_bytes),
            "balance_file": "no storage key in liga_ai.json / config_schema.json (read 06.12.2026)",
        },
        "stores": {
            "Stockpile": {
                "mode": "per_place",
                "goods": [{"rt": rt, "code": rt_name.get(rt, "?"), "limit": limit[rt]} for rt in stores["Stockpile"]],
                "rule_en": "Every stockpile place holds ONE good at a time; a place that already holds a good takes no other good. "
                "A new piece goes to a place that already holds this good and is not full, else to an empty place. RT 5 and RT 8 are "
                "named RT_PARTIALSTONE and RT_PARTIALPITCH in the code; the game text still calls them 'Animal skins' and 'Pitch' - "
                "whether a piece of them is ever stored: not read.",
                "rule_de": "Jeder Lagerplatz hält immer nur EINE Ware; ein Platz, der schon eine Ware hat, nimmt keine andere. Ein "
                "neues Stück kommt auf einen Platz mit derselben Ware, der noch nicht voll ist, sonst auf einen leeren Platz. RT 5 und RT 8 "
                "heißen im Code RT_PARTIALSTONE und RT_PARTIALPITCH; der Spieltext nennt sie noch 'Tierhäute' und 'Pech' - ob davon je "
                "ein Stück gelagert wird: nicht gelesen.",
                "source": "DAT_StorageLimitResourceTypeArray (data_dump.txt); buildingHasSpaceForResource @ 0040be70; "
                "computeResourceSumForBuilding @ 0040c130; getBuildingThatCanStoreThisResource @ 00422230",
            },
            "Granary": {
                "mode": "total",
                "total": granary,
                "goods": [{"rt": rt} for rt in stores["Granary"]],
                "rule_en": "One granary holds %d food in total, any mix of the foods." % granary,
                "rule_de": "Ein Kornspeicher hält zusammen %d Nahrung, in beliebiger Mischung." % granary,
                "source": "addResourceToGranary @ 0041bc10 (getResourceCountThatCanBeDeposited(..., 0x%x)); the sum of all goods "
                "of the granary: computeResourceSumForBuilding @ 0040c130" % granary,
            },
            "Armory": {
                "mode": "total",
                "total": armory,
                "goods": [{"rt": rt} for rt in stores["Armory"]],
                "rule_en": "One armory holds %d weapons and armour in total, any mix." % armory,
                "rule_de": "Eine Waffenkammer hält zusammen %d Waffen und Rüstungen, in beliebiger Mischung." % armory,
                "source": "computeArmoryRemainingCapacity @ 0040c0d0 (starts at 0x%x and subtracts every good of the armory); "
                "getArmoryIDIfSpaceLeft @ 0040c060" % armory,
            },
            "keep": {
                "mode": "unlimited",
                "total": gold,
                "goods": [{"rt": rt} for rt in stores["keep"]],
                "rule_en": "Gold goes to the keep; when the game asks how much space is left it answers %d without looking at any "
                "building - in practice no limit." % gold,
                "rule_de": "Gold geht in die Burg; fragt das Spiel nach freiem Platz, antwortet es %d, ohne ein Gebäude anzusehen - "
                "praktisch keine Grenze." % gold,
                "source": "getResourceSpace @ 0040c1f0 (storage type 0x28 = %d)" % 40,
            },
        },
    }
    p = os.path.join(R, "shc_wiki", "storage.json")
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)
    print("granary", granary, "armory", armory, "gold", gold, "unchanged in liga game", in_game, "table in liga exe", out["liga"]["limit_table_found_in_liga_exe"])
    print({k: v["goods"] for k, v in out["stores"].items()})


if __name__ == "__main__":
    main(*sys.argv[1:])
