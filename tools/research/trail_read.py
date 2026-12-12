"""Read the Crusader Trails of Stronghold Crusader Extreme from the base exe (area 5 'Spielablauf', Daniel 12.12.2026 "Erst Bereich 5
fertig"): the 50 games of the Crusader Trail, the 30 of the war-chest trail and the 20 of the Extreme trail, each a CampaignTrailMission
record (types.json, 144 bytes: map name pointer, fairness, startLevels, numberOfPlayers, player1-8 AI, position1-8, team1-8, aiv1-8)
in SkirmishDefinedData (symbols: DAT_SkirmishDefinedData @ 0x00B3EB34; offsets 276 / 7476 / 11796 for skirmish / warchest / extreme
trail, types.json). SetupSkirmishMode @ 004c68d0 lines 19-25 picks the record, lines 59-106 copy it into the lobby.

Also the start troop table of a skirmish (LaunchSkirmishGame assembly 004420d4-0044211c): troops at 0x615308 + (startLevels + lord x 3)
x 80, 20 ints; per-cent by advantage: human 0x615324 + advantage x 4, computer 0x61533C + advantage x 4. Unit order of the 20 counts:
spawnQueuedReinforcementWaves @ 00527440 lines 72-144 (the game's own index -> unit switch), the same in UCP startResources troops.lua.

Call: python tools/research/trail_read.py  -> data/research/shc_wiki/trails.json (base exe; Liga exe file compared; Extreme trail from
extremeTrail.csv). Liga start troops are not taken from daten_abgleich.txt: its lines group changed words with gaps (checker 12.12.2026),
and in the Liga aiSwapper writes each AI character's own start troops into this table (ucp scripts/troops.lua).
"""

import csv
import io
import json
import os
import re
import struct
import sys

BASE = r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Extreme\Stronghold Crusader.exe"
LIGA = r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Extreme Team-Liga\Stronghold Crusader.exe"
OUT = os.path.join("data", "research", "shc_wiki", "trails.json")
SKIRMISH_DATA = 0x00B3EB34  # source: symbols.json DAT_SkirmishDefinedData
TRAILS = [("crusader", 276, 50), ("warchest", 7476, 30)]  # source: types.json SkirmishDefinedData offsets
# the third record list (offset 11796, 20 games) is a placeholder: field by field equal to war-chest games 1-20, map pointer to an empty
# string (checker 12.12.2026); the real Extreme trail is extremeTrail.csv, read only by Stronghold_Crusader_Extreme.exe (checker)
EXTREME_CSV = r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Extreme\extremeTrail.csv"
LORDS = ["RAT", "SNAKE", "PIG", "WOLF", "SALADIN", "CALIPH", "SULTAN", "RICHARD", "FREDERICK", "PHILLIP", "WAZIR", "EMIR", "NIZAR",
         "SHERIFF", "MARSHAL", "ABBOT"]  # source: AIType enum order AIT_RAT = 2 ... AIT_ABBOT = 17 (lord number = aiType - 1)
REC = 144  # source: types.json CampaignTrailMission length 144
TROOPS = 0x615308  # source: LaunchSkirmishGame assembly 0044211c LEA EDI,[EDI + 0x615308]
PCT_HUMAN, PCT_AI = 0x615324, 0x61533C  # source: assembly 004420d4 / 004420fd
UNITS = ["UT_E_ARCHER", "UT_E_XBOW", "UT_E_SPEAR", "UT_E_PIKE", "UT_E_MACE", "UT_E_SWORD", "UT_E_KNIGHT", "UT_E_LADDER",
         "UT_E_ENGINEER", "UT_E_MONK", "UT_A_ARCHER", "UT_A_SLAVE", "UT_A_SLINGER", "UT_A_ASSASSIN", "UT_A_HARCHER",
         "UT_A_SWORDSMAN", "UT_A_FIRETHROWER", "UT_S_FBALLISTA"]  # source: spawnQueuedReinforcementWaves lines 72-144 (index 0-17)


class Exe:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        pe = struct.unpack_from("<I", self.data, 0x3C)[0]
        n = struct.unpack_from("<H", self.data, pe + 6)[0]
        opt = struct.unpack_from("<H", self.data, pe + 20)[0]
        self.base = struct.unpack_from("<I", self.data, pe + 24 + 28)[0]
        self.secs = [struct.unpack_from("<IIII", self.data, pe + 24 + opt + 40 * i + 8) for i in range(n)]

    def off(self, addr):
        rva = addr - self.base
        for _vs, va, rs, raw in self.secs:
            if va <= rva < va + rs:
                return raw + rva - va
        return None

    def ints(self, addr, n):
        o = self.off(addr)
        if o is None:
            raise SystemExit("0x%x is not in the file (zero-filled at load)" % addr)
        return list(struct.unpack_from("<%di" % n, self.data, o))

    def cstr(self, addr):
        o = self.off(addr)
        if o is None:
            return None
        return self.data[o:self.data.index(b"\0", o)].decode("latin-1")


def main():
    base, liga = Exe(BASE), Exe(LIGA)
    res = {"_about": __doc__.split("\n\n")[0], "trails": {}}
    for name, offset, count in TRAILS:
        start = SKIRMISH_DATA + offset
        games = []
        for k in range(count):
            v = base.ints(start + k * REC, REC // 4)
            if v != liga.ints(start + k * REC, REC // 4):
                raise SystemExit("trail %s game %d differs between base and Liga exe file" % (name, k + 1))
            n = v[3]
            games.append({"nr": k + 1, "map": base.cstr(v[0] & 0xFFFFFFFF), "fairness": v[1], "startLevels": v[2], "players": n,
                          "ai": v[4:4 + n], "position": v[12:12 + n], "team": v[20:20 + n], "aiv": v[28:28 + n]})
        res["trails"][name] = games
    ext = []
    # the file ends with a header line "map name, fairness, start_levels, num_players, player1..8, start_position1..8, team1..8,
    # aiv_type1..8" - it confirms the column order; it is skipped
    rows = [r for r in csv.reader(io.open(EXTREME_CSV, encoding="latin-1")) if r and r[0].strip() != "map name"]
    for k, row in enumerate(rows):
        if len(row) != 36:
            raise SystemExit("extremeTrail.csv line %d has %d fields, expected 36" % (k + 1, len(row)))
        n = int(row[3])
        ai = [LORDS.index(x[3:]) + 1 if x.startswith("SK_") else 0 for x in row[4:12]]
        num = [int(x or 0) for x in row[12:36]]
        ext.append({"nr": k + 1, "map": row[0], "fairness": int(row[1]), "startLevels": int(row[2]), "players": n, "ai": ai[:n],
                    "position": num[0:8][:n], "team": num[8:16][:n], "aiv": num[16:24][:n]})
    if len(ext) != 20:
        raise SystemExit("extremeTrail.csv has %d games, expected 20" % len(ext))
    res["trails"]["extreme"] = ext
    troops = []
    for lord in range(20):
        for s in (1, 2, 3):
            a = TROOPS + (s + lord * 3) * 80
            v = base.ints(a, 20)
            if any(v):
                troops.append({"lord": lord, "startLevels": s, "base": v})
    res["troops"] = troops
    types = json.load(io.open(os.path.join(os.environ["SELFAWARE_GHIDRA_EXPORT"], "types.json"), encoding="utf-8"))
    enum = next(t for t in types if t["path"].endswith("/UnitType"))["definition"]
    num = {m.group(1): int(m.group(2)) for m in re.finditer(r"\n\t(\w+): (-?\d+)", enum)}
    res["troop_units"] = [{"code": u, "type": num[u]} for u in UNITS]
    res["pct_human"] = base.ints(PCT_HUMAN + 4, 5)
    res["pct_ai"] = base.ints(PCT_AI + 4, 5)
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print("trails:", {k: len(v) for k, v in res["trails"].items()}, "troop rows:", len(troops), "->", OUT)


if __name__ == "__main__":
    sys.exit(main())
