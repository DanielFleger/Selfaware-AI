"""Read n int32 values at a virtual address of an exe: python read_exe_ints.py <exe> <hex address> <n>"""
import struct
import sys

exe, addr, n = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3])
data = open(exe, "rb").read()
pe = struct.unpack_from("<I", data, 0x3C)[0]
nsec = struct.unpack_from("<H", data, pe + 6)[0]
optsz = struct.unpack_from("<H", data, pe + 20)[0]
base = struct.unpack_from("<I", data, pe + 24 + 28)[0]
for i in range(nsec):
    o = pe + 24 + optsz + 40 * i
    vsize, va, rsize, raw = struct.unpack_from("<IIII", data, o + 8)
    rva = addr - base
    if va <= rva < va + max(vsize, rsize):
        if rva - va + 4 * n > rsize:
            print("beyond the raw data of this section (zero-filled at load)")
        print([struct.unpack_from("<i", data, raw + rva - va + 4 * k)[0] for k in range(n)])
        break
