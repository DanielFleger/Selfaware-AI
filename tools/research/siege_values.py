"""Close-combat damage of each unit to buildings, fortifications and walls in Stronghold Crusader (area 6 'Belagerung im Ganzen',
Daniel 12.12.2026 "Ja, Bereich 6"). The base values are immediates in each unit's update code: 'NEG ECX; SBB ECX,ECX; AND ECX,X;
ADD ECX,Y' gives Y against a building and Y + X against a fortification; the wall value is one byte before it. Where those bytes are:
the byte patterns of the UCP module rebalancer 1.1.3 (init.lua lines 59-79, read 12.12.2026) - each pattern is searched here in the base
exe, and the function it lies in is named from the export, so the code can be read there. Team-Liga: liga_ai.json units.*.buildingDamage /
fortificationDamage / wallDamage (written over these bytes by the rebalancer).

Call: python tools/research/siege_values.py -> data/research/shc_wiki/siege_values.json
"""

import io
import json
import os
import re
import struct
import sys

BASE = r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Extreme\Stronghold Crusader.exe"
LIGA = (r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Extreme Team-Liga\ucp\plugins\Mod-KI-Team-Liga-2.0.2"
        r"\resources\balance\liga_ai.json")
OUT = os.path.join("data", "research", "shc_wiki", "siege_values.json")
# (Liga name, unit type, pattern, start after which earlier hit, building +, fortification +, wall offset) - rebalancer init.lua 59-79
NEG = "F7 D9 1B C9 83 E1 %s 83 C1 %s 0F BF %s"
UNITS = [
    ("Tunneler", 5, NEG % ("F0", "14", "A8"), None, 9, 6, -53),
    ("European archer", 22, NEG % ("FD", "04", "98"), None, 9, 6, -53),
    ("European spearman", 24, NEG % ("FB", "08", "90"), None, 9, 6, -36),
    ("European maceman", 26, NEG % ("E1", "23", "98"), None, 9, 6, -46),
    ("European pikeman", 25, NEG % ("F0", "14", "A8"), "Tunneler", 9, 6, -55),
    ("European swordsman", 27, NEG % ("C0", "46", "98"), None, 9, 6, -55),
    ("European knight", 28, NEG % ("C0", "46", "98"), "European swordsman", 9, 6, -55),
    ("Lord", 55, NEG % ("C0", "46", "A8"), None, 9, 6, -66),
    ("Arabian archer", 70, NEG % ("FD", "04", "98"), "European archer", 9, 6, -44),
    ("Arabian slinger", 72, NEG % ("FD", "04", "98"), "Arabian archer", 9, 6, -53),
    ("Arabian assassin", 73, NEG % ("C0", "46", "A8"), "Lord", 9, 6, -52),
    ("Arabian firethrower", 76, NEG % ("FD", "04", "98"), "Arabian slinger", 9, 6, -53),
    ("Arabian horse archer", 74, NEG % ("FD", "04", "98"), "Arabian firethrower", 9, 6, -55),
    ("Arabian swordsman", 75, NEG % ("C0", "46", "A8"), "Arabian assassin", 9, 6, -55),
    ("Monk", 37, NEG % ("EF", "14", "A8") + " ? ? ? ? 6A 01", None, 9, 6, -52),
]  # source: rebalancer_1.1.3 init.lua lines 59-79; unit type numbers: types.json UnitType enum (UT_TUNNELER 5 ... UT_E_MONK 37)


class Exe:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        n = struct.unpack_from("<H", self.data, pe + 6)[0]
        opt = struct.unpack_from("<H", self.data, pe + 20)[0]
        self.base = struct.unpack_from("<I", self.data, pe + 24 + 28)[0]
        self.secs = [struct.unpack_from("<IIII", self.data, pe + 24 + opt + 40 * i + 8) for i in range(n)]

    def va(self, off):
        for _vs, va, rs, raw in self.secs:
            if raw <= off < raw + rs:
                return self.base + va + off - raw
        return None

    def find(self, pattern, start=0):
        rx = b"".join(b"." if t == "?" else re.escape(bytes([int(t, 16)])) for t in pattern.split())
        m = re.compile(rx, re.S).search(self.data, start)
        if not m:
            raise SystemExit("pattern not found: " + pattern)
        return m.start()


def function_of(va, funcs):
    for start, end, name in funcs:
        if start <= va < end:
            return name, "%08x" % start
    return None, None


def main():
    exe = Exe(BASE)
    exp = os.environ.get("SELFAWARE_GHIDRA_EXPORT", "")
    funcs = []
    if exp:
        for f in os.listdir(os.path.join(exp, "functions")):
            d = json.load(io.open(os.path.join(exp, "functions", f), encoding="utf-8"))
            rs = d.get("ranges") or []
            for r in rs if isinstance(rs, list) else [rs]:
                if r.get("start") and r.get("end"):
                    funcs.append((int(r["start"], 16), int(r["end"], 16) + 1, d["name"].split("::")[-1]))
    liga = json.load(io.open(LIGA, encoding="utf-8"))["units"]
    hits, rows = {}, []
    for name, ty, pat, after, b_off, f_off, w_off in UNITS:
        start = hits[after] + 10 if after else 0
        off = exe.find(pat, start)
        hits[name] = off
        building = exe.data[off + b_off]
        fort = building + struct.unpack_from("<b", exe.data, off + f_off)[0]
        wall = exe.data[off + w_off]
        va = exe.va(off)
        fn, fstart = function_of(va, funcs)
        lg = liga.get(name) or {}
        rows.append({"unit": name, "type": ty, "address": "%08x" % va, "function": fn, "function_start": fstart,
                     "building": building, "fortification": fort, "wall": wall,
                     "liga": {k: lg.get(k) for k in ("buildingDamage", "fortificationDamage", "wallDamage") if lg.get(k) is not None}})
    res = {"_about": __doc__.split("\n\n")[0], "units": rows}
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    for r in rows:
        print(r["unit"], r["address"], r["function"], r["building"], r["fortification"], r["wall"], r["liga"])


if __name__ == "__main__":
    sys.exit(main())
