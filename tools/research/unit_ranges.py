"""Shooting range per ranged unit (units stage D, Daniel 06.12.2026 18:16 "Ja, weiter").

Where the ranges are: the rebalancer module (ucp/modules/rebalancer-1.1.3.zip, init.lua lines 196-228 and edit_ranges 1457-1540)
finds a table of 4-byte ranges by the byte pattern 36 00 00 00 4B 00 00 00 55 00 00 00 46 00 ... and writes into it per unit:
+0 archer (its default), +4 catapult, +8 trebuchet, +12 mangonel, +24 crossbow, +128 slinger, +132 fire thrower, +144 fire
ballista; the code compares against the SQUARE of a range (e.g. 0xB64 = 54 x 54, 0x1C39 = 85 x 85 in the unit order code).
This script reads that table from the BASE GAME exe (no rebalancer there), so the base values are measured, not the rebalancer's
comments. Liga values: liga_ai.json 'ranges'. The offsets per unit are the rebalancer's labels (its comments), not read in the
game code here.

Call: python tools/research/unit_ranges.py <base game exe> <liga_ai.json>
Writes data/research/shc_wiki/unit_ranges.json.
"""

import io
import json
import os
import sys

PATTERN = bytes.fromhex("36000000" "4B000000" "55000000" "46000000" "00000000" "00000000" "36")  # source: rebalancer init.lua line 197
# unit type -> (liga key, table offset in bytes or None when the rebalancer patches code instead of the table)
UNITS = {22: ("archer_range", 0), 23: ("xbow_range", 24), 70: ("arabbow_range", None), 72: ("slinger_range", 128),
         74: ("horse_archer_range", None), 76: ("firethrower_range", 132), 39: ("catapult_range", 4), 40: ("treb_range", 8),
         77: ("fbal_range", 144), 61: ("towerbal_range", None), 41: ("mangonel_range", 12)}  # source: rebalancer init.lua edit_ranges


def main(exe_path, liga_path):
    exe = open(exe_path, "rb").read()
    at = exe.find(PATTERN)
    if at < 0 or exe.find(PATTERN, at + 1) >= 0:
        raise SystemExit("range table pattern not found exactly once")
    liga = json.load(io.open(liga_path, encoding="utf-8")).get("ranges", {})
    out = {}
    for t, (key, off) in UNITS.items():
        base = int.from_bytes(exe[at + off: at + off + 4], "little") if off is not None else None
        out[str(t)] = {"key": key, "base": base, "liga": liga.get(key),
                       "source": ("base game exe range table (file offset 0x%X) + %d, label by rebalancer init.lua edit_ranges" % (at, off))
                       if off is not None else "the rebalancer patches code for this unit (init.lua edit_ranges), base value not read here"}
    res = {"_about": __doc__.split("\n\n")[0], "table_file_offset": at, "units": out,
           "reduce_height_advantage_liga": json.load(io.open(liga_path, encoding="utf-8")).get("reduce_height_advantage")}
    p = os.path.join("data", "research", "shc_wiki", "unit_ranges.json")
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)
    print({k: (v["base"], v["liga"]) for k, v in out.items()})


if __name__ == "__main__":
    main(*sys.argv[1:])
