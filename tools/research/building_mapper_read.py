"""Reads which build-menu button (mapper) belongs to which building type, straight from the game exe (Daniel 01.12.2026 23:16:
"ja mache direkt alle gebaeude nacheinander").

convertBuildingTypeToCommandBuildingType @ 0x00409930 is a switch over the building type: it subtracts 1, compares with the case
count and jumps through a table of addresses; every target is "MOV EAX, <mapper>; RET 4". This tool reads the case count and the
table address from the function's own bytes (no number typed in), follows every entry and writes
data/research/shc_wiki/building_types.json: building type number -> mapper number and name (data/research/enum_mapper.txt), plus
the building type names from the exe's enum where known.

Call: python tools/research/building_mapper_read.py <game.exe> <out.json>
"""

import io
import json
import os
import re
import struct
import sys

FUNC_VA = 0x00409930  # source: engine-knowledge functions/00409930.json name convertBuildingTypeToCommandBuildingType


def sections(b):
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    count = struct.unpack_from("<H", b, pe + 6)[0]
    opt = struct.unpack_from("<H", b, pe + 20)[0]
    base = struct.unpack_from("<I", b, pe + 24 + 28)[0]
    out = []
    for i in range(count):
        at = pe + 24 + opt + 40 * i
        vsize, va, rsize, rptr = struct.unpack_from("<IIII", b, at + 8)
        out.append((base + va, base + va + max(vsize, rsize), rptr))
    return out


def file_off(secs, va):
    for lo, hi, rptr in secs:
        if lo <= va < hi:
            return va - lo + rptr
    raise SystemExit("VA 0x%08X outside all sections" % va)


def main(exe_path, out_path):
    b = open(exe_path, "rb").read()
    secs = sections(b)
    f = file_off(secs, FUNC_VA)
    # expected shape (checked 01.12.2026 in the Ghidra listing): 8B 44 24 04 | 83 C0 FF | 83 F8 nn | 0F 87 rel32 | FF 24 85 table32
    code = b[f : f + 23]
    if (
        code[:4] != bytes([0x8B, 0x44, 0x24, 0x04])
        or code[4:7] != bytes([0x83, 0xC0, 0xFF])
        or code[7:9] != bytes([0x83, 0xF8])
    ):
        raise SystemExit("unexpected bytes at the start of the function: %s" % code.hex())
    last = code[9]
    if code[16:19] != bytes([0xFF, 0x24, 0x85]):
        raise SystemExit("no jump table where expected: %s" % code.hex())
    table = struct.unpack_from("<I", code, 19)[0]
    mapper_names = {}
    for line in io.open(os.path.join("data", "research", "enum_mapper.txt"), encoding="utf-8"):
        m = re.match(r"ENUM MappersEnum (\w+) = (\d+)", line)
        if m:
            mapper_names[int(m.group(2))] = m.group(1)
    rows = {}
    t = file_off(secs, table)
    for case in range(last + 1):
        target = struct.unpack_from("<I", b, t + 4 * case)[0]
        g = file_off(secs, target)
        if b[g] == 0xB8 and b[g + 5 : g + 8] == bytes([0xC2, 0x04, 0x00]):
            mapper = struct.unpack_from("<I", b, g + 1)[0]
            rows[str(case + 1)] = {"mapper": mapper, "mapper_name": mapper_names.get(mapper, "")}
        else:
            rows[str(case + 1)] = {
                "mapper": None,
                "mapper_name": "",
                "note": "case target is not MOV EAX,imm; RET 4 (default branch)",
            }
    out = {
        "_source": "read from %s by tools/research/building_mapper_read.py: convertBuildingTypeToCommandBuildingType 0x%08X, "
        "jump table 0x%08X, %d cases (building type = case + 1)"
        % (os.path.basename(exe_path), FUNC_VA, table, last + 1),
        "by_building_type": rows,
    }
    io.open(out_path, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    found = sum(1 for r in rows.values() if r["mapper"] is not None)
    print(out_path, "cases", last + 1, "with mapper", found)


if __name__ == "__main__":
    main(*sys.argv[1:])
