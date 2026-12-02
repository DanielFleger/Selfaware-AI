"""Read DAT_BuildingDefinedData.BuildingUpdateFunctions (base 0x005b7974 + 0x34, data_dump.txt:1-3) from the exe for some building types."""
import struct
import sys

EXE, FUNCS = sys.argv[1], sys.argv[2]
BASE = 0x005B7974 + 0x34  # source: data_dump.txt:1 (DAT_BuildingDefinedData @005b7974) and :3 (PTR_BuildingUpdateFunctions @0x34)
data = open(EXE, "rb").read()
pe = struct.unpack_from("<I", data, 0x3C)[0]
nsec = struct.unpack_from("<H", data, pe + 6)[0]
optsz = struct.unpack_from("<H", data, pe + 20)[0]
imagebase = struct.unpack_from("<I", data, pe + 24 + 28)[0]
secs = []
for i in range(nsec):
    o = pe + 24 + optsz + 40 * i
    vsize, va, rsize, raw = struct.unpack_from("<IIII", data, o + 8)
    secs.append((va, max(vsize, rsize), raw))


def read32(addr):
    rva = addr - imagebase
    for va, size, raw in secs:
        if va <= rva < va + size:
            return struct.unpack_from("<I", data, raw + rva - va)[0]
    raise SystemExit("address not in a section: %x" % addr)


names = {}
for line in open(FUNCS, encoding="utf-8"):
    parts = line.split()
    if len(parts) >= 2:
        names[int(parts[0], 16)] = parts[1]
for bt in map(int, sys.argv[3:]):
    f = read32(BASE + 4 * bt)
    print(bt, "%08x" % f, names.get(f, "?"))
