"""Shooting range per ranged unit (units stage D, Daniel 06.12.2026 18:16 "Ja, weiter").

Where the ranges are: the rebalancer module (ucp/modules/rebalancer-1.1.3.zip, init.lua lines 196-228 and edit_ranges 1457-1540)
finds a table of 4-byte ranges by the byte pattern 36 00 00 00 4B 00 00 00 55 00 00 00 46 00 ... and writes into it; which
entry a unit uses is chosen in acquireShootTarget @ 0054b0d0 (read 06.12.2026); the code compares against the SQUARE of a range (e.g. 0xB64 = 54 x 54, 0x1C39 = 85 x 85 in the unit order code).
This script reads that table from the BASE GAME exe (no rebalancer there), so the base values are measured, not the rebalancer's
comments. Liga values: liga_ai.json 'ranges'. The range check there is horizontal only: (dx^2 + dy^2) in tiles <= range^2 (lines 127, 305) - no height bonus.

Call: python tools/research/unit_ranges.py <base game exe> <liga_ai.json>
Writes data/research/shc_wiki/unit_ranges.json.
"""

import io
import json
import os
import sys

PATTERN = bytes.fromhex("36000000" "4B000000" "55000000" "46000000" "00000000" "00000000" "36")  # source: rebalancer init.lua line 197
# unit type -> (liga key, entity index into DAT_EntityTypeArrayForProjectileRange as acquireShootTarget @ 0054b0d0 picks it, lines 55-101:
# crossbow 7, catapult 2, trebuchet 3, mangonel 4, tower ballista 0x14, slinger 0x21, fire thrower 0x22, fire ballista 0x25, every
# other unit 1 = the archer's entry). The pattern starts at entry 1 (0x005B635C), so entry e is at +(e-1)*4.
UNITS = {22: ("archer_range", 1), 23: ("xbow_range", 7), 70: ("arabbow_range", 1), 72: ("slinger_range", 0x21),
         74: ("horse_archer_range", 1), 76: ("firethrower_range", 0x22), 39: ("catapult_range", 2), 40: ("treb_range", 3),
         77: ("fbal_range", 0x25), 61: ("towerbal_range", 0x14), 41: ("mangonel_range", 4)}  # source: acquireShootTarget @ 0054b0d0 lines 55-101


def main(exe_path, liga_path):
    exe = open(exe_path, "rb").read()
    at = exe.find(PATTERN)
    if at < 0 or exe.find(PATTERN, at + 1) >= 0:
        raise SystemExit("range table pattern not found exactly once")
    liga = json.load(io.open(liga_path, encoding="utf-8")).get("ranges", {})
    out = {}
    for t, (key, ent) in UNITS.items():
        off = (ent - 1) * 4
        base = int.from_bytes(exe[at + off: at + off + 4], "little")
        out[str(t)] = {"key": key, "base": base, "liga": liga.get(key), "entry": ent,
                       "source": "base game exe, DAT_EntityTypeArrayForProjectileRange[%d] (file offset 0x%X), entry chosen by "
                                 "acquireShootTarget @ 0054b0d0 lines 55-101%s" % (ent, at + off, "" if ent != 1 or t == 22 else
                                 " (no case of its own: takes the archer's entry; the Liga gives it its own value, rebalancer "
                                 "templates.lua range_split_asm1)")}
    res = {"_about": __doc__.split("\n\n")[0], "table_file_offset": at, "units": out,
           "reduce_height_advantage_liga": json.load(io.open(liga_path, encoding="utf-8")).get("reduce_height_advantage")}
    p = os.path.join("data", "research", "shc_wiki", "unit_ranges.json")
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)
    print({k: (v["base"], v["liga"]) for k, v in out.items()})


if __name__ == "__main__":
    main(*sys.argv[1:])
