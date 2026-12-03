"""Build-menu button (mapper) -> building type, as the game converts it when a building is placed (Daniel 03.12.2026: castle buildings;
the gatehouse buttons 1A/1B/2A/2B and the garden / statue variants are not in building_types.json, which reads the other direction).

convertCommandBuildingTypeToBuildingType @ 00409370 (called by placeBuilding @ 005162d0): for mapper - 0x1C < 0x14B it reads one byte
from the table at 0x004097C4 + mapper and returns the value of that switch case (engine-knowledge export 00409370, pseudocode). This
tool reads the case values from the export's pseudocode and the byte table from the exe, and the mapper names from types.json
(MappersEnum). Writes data/research/shc_wiki/mapper_types.json.

Call: python tools/research/mapper_bt_read.py <Stronghold Crusader.exe> <engine-knowledge exports/reference dir>
"""

import io
import json
import os
import re
import struct
import sys

TABLE = 0x004097C4  # source: export 00409370, switch(*(byte *)(&PTR_caseD_144_004097c4 + param_1))
FIRST = 0x1C  # source: export 00409370, if (param_1 - 0x1cU < 0x14b)
SPAN = 0x14B  # source: export 00409370, if (param_1 - 0x1cU < 0x14b)
SIZE_TABLE = 0x004FA5E8  # source: export 004fa550, switch(*(byte *)(&PTR_caseD_34_004fa5e8 + commandBuildingType))
SIZE_SPAN = 0x147  # source: export 004fa550, if (commandBuildingType - M_MAPPER_UNDUGMOAT < 0x147)
OUT = os.path.join("data", "research", "shc_wiki", "mapper_types.json")


def switch_cases(fn):
    """case number -> returned value of a decompiled jump-table switch."""
    cases, cur = {}, None
    for line in fn.splitlines():
        m = re.match(r"\s*case (0x[0-9a-f]+|\d+):", line)
        if m:
            cur = int(m.group(1), 0)
            continue
        m = re.match(r"\s*return (0x[0-9a-f]+|\d+);", line)
        if m and cur is not None:
            cases[cur] = int(m.group(1), 0)
            cur = None
    return cases


def main(exe_path, ref):
    fn = json.load(io.open(os.path.join(ref, "functions", "00409370.json"), encoding="utf-8"))["pseudocode"]
    cases = switch_cases(fn)
    # building size (tiles per side) per button: getBuildingSizeForCommandBuildingType @ 004fa550, the same kind of byte table
    size_cases = switch_cases(json.load(io.open(os.path.join(ref, "functions", "004fa550.json"), encoding="utf-8"))["pseudocode"])
    types = json.load(io.open(os.path.join(ref, "types.json"), encoding="utf-8"))
    items = types if isinstance(types, list) else types.get("types", types)
    enum = {}
    for x in items:
        if isinstance(x, dict) and x.get("path", "").endswith("/MappersEnum"):
            enum.update({n: int(v) for n, v in re.findall(r"(M_MAPPER_\w+): (\d+)", x["definition"])})
    data = open(exe_path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    opt = struct.unpack_from("<H", data, pe + 20)[0]
    base = struct.unpack_from("<I", data, pe + 52)[0]

    def off(va):
        for i in range(nsec):
            o = pe + 24 + opt + 40 * i
            _, sva, rsize, raw = struct.unpack_from("<IIII", data, o + 8)
            if sva <= va - base < sva + rsize:
                return raw + va - base - sva
        raise SystemExit("address not in the exe's file data: %x" % va)

    out = {}
    for name, v in sorted(enum.items(), key=lambda kv: kv[1]):
        if 0 <= v - FIRST < SPAN:
            case = data[off(TABLE + v)]
            if case in cases:
                out[name] = {"mapper": v, "bt": cases[case]}
    first = enum["M_MAPPER_UNDUGMOAT"]
    for name, v in enum.items():
        if 0 <= v - first < SIZE_SPAN and name in out:
            sc = data[off(SIZE_TABLE + v)]
            if sc in size_cases and size_cases[sc] > 0:
                out[name]["size"] = size_cases[sc]
    res = {
        "_source": "convertCommandBuildingTypeToBuildingType @ 00409370: byte table 0x004097C4 read from %s, case values from the export's "
        "pseudocode, names from types.json MappersEnum; size = tiles per side from getBuildingSizeForCommandBuildingType @ 004fa550 (byte table "
        "0x004FA5E8) (tools/research/mapper_bt_read.py)" % exe_path.replace("\\", "/").split("common/")[-1],
        "by_mapper": out,
    }
    io.open(OUT + ".tmp", "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=0))
    os.replace(OUT + ".tmp", OUT)
    print(OUT, len(out), "mappers")


if __name__ == "__main__":
    main(*sys.argv[1:])
