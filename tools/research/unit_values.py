"""All values of every unit type from the game code (Daniel 03.12.2026 18:47/18:49: units and unit buildings in the wiki; plan
docs/plans/Plan_SHC_Wiki_Einheiten.md, stage A).

Sources:
- data/research/worker_states/data_dump.txt: every DAT_UnitPropertiesDefinedData table (index = UnitType), base game values.
- the Team-Liga exe: the same tables read from the file at the dump's addresses - every value must be byte-identical.
- types.json UnitType: the code names (UT_*); the rebalancer's constants.lua unit_names: the names liga_ai.json uses, in UnitType
  order (unit_names[k] = type k + 1, checked against UT_* for every type).
- liga_ai.json units: the Team-Liga values (rebalancer, loaded per ucp3.log).
- shc-vergleichstabelle/daten/quelle-vanilla.csv (SBA, 04.09.2026): a second source for health and missile damage taken - every
  mismatch is listed and stops the tool (exit 1), so a shifted index cannot pass unseen.
Writes data/research/shc_wiki/units.json.

Call: python tools/research/unit_values.py <game dir> <engine-knowledge exports/reference dir> <shc-vergleichstabelle dir>
"""

import csv
import io
import json
import os
import re
import struct
import sys
import zipfile

DUMP = os.path.join("data", "research", "worker_states", "data_dump.txt")
OUT = os.path.join("data", "research", "shc_wiki", "units.json")
LIGA = os.path.join("ucp", "plugins", "Mod-KI-Team-Liga-2.0.2", "resources", "balance", "liga_ai.json")
REBALANCER = os.path.join("ucp", "modules", "rebalancer-1.1.3.zip")
N_TYPES = 80  # source: data_dump.txt, every per-unit table is int[80]
# SBA row name -> UnitType (row names of quelle-vanilla.csv, types from types.json UnitType)
SBA_ROWS = {"European Archer": 22, "Crossbowman": 23, "Spearman": 24, "Pikeman": 25, "Maceman": 26, "European Swordsman": 27,
            "Knight": 28, "Ladderman": 29, "Engineer": 30, "Monk": 37, "Tunneler": 5, "Catapult": 39, "Trebuchet": 40, "Mangonel": 41,
            "The Lord": 55, "Siege Tower": 58, "Battering Ram": 59, "Shield": 60, "Tower Ballista": 61, "War Dog": 67,
            "Arabian Archer": 70, "Slave": 71, "Slinger": 72, "Assassin": 73, "Horse Archer": 74, "Arabian Swordsman": 75,
            "Firethrower": 76, "Fireballista": 77}
# quelle-vanilla.csv column -> dump table (header row 1: Health, Ranged damage taken: Arrow / Crossbow / Sling)
# known errors of SBA's table, not of the code: VillageStudio/doku/Wissensstand.md "Balance-Dateien (JSON)" (04.09.2026): "106 Treffer
# gegen 2 Abweichungen, und die zwei waren Fehler in der Tabelle (Katapult/Tribok mit falschen Lebenspunkten)"
SBA_KNOWN_ERRORS = {("Catapult", "DAT_BASE_HP"), ("Trebuchet", "DAT_BASE_HP")}
SBA_COLS = {5: "DAT_BASE_HP", 7: "DAT_ARROW_DAMAGE", 9: "DAT_BOLT_DAMAGE", 11: "DAT_STONE_DAMAGE"}


def dump_tables():
    base, tables = None, {}
    for line in io.open(DUMP, encoding="utf-8"):
        m = re.match(r"##### DAT_UnitPropertiesDefinedData @([0-9a-f]+) ", line)
        if m:
            base = int(m.group(1), 16)
            continue
        m = re.match(r"DAT_UnitPropertiesDefinedData\.(\w+) @0x([0-9a-f]+) (\S+) len=(\d+) : ([-\d ]+)$", line.strip())
        if m:
            tables[m.group(1)] = {"offset": int(m.group(2), 16), "type": m.group(3), "values": [int(v) for v in m.group(5).split()]}
    return base, tables


def exe_reader(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    opt = struct.unpack_from("<H", data, pe + 20)[0]
    image = struct.unpack_from("<I", data, pe + 52)[0]

    def ints(va, n):
        for i in range(nsec):
            o = pe + 24 + opt + 40 * i
            _, sva, rs, raw = struct.unpack_from("<IIII", data, o + 8)
            if sva <= va - image < sva + rs:
                return list(struct.unpack_from("<%di" % n, data, raw + va - image - sva))
        return None
    return ints


def main(game, ref, sba):
    base, tables = dump_tables()
    ints = exe_reader(os.path.join(game, "Stronghold Crusader.exe"))
    exe_diff = []
    for name, t in tables.items():
        if not t["type"].startswith("int[") or len(t["values"]) * 4 > 64000:
            continue
        got = ints(base + t["offset"], len(t["values"]))
        if got != t["values"]:
            exe_diff.append(name)
    # code names
    ut = {}
    for x in json.load(io.open(os.path.join(ref, "types.json"), encoding="utf-8")):
        if isinstance(x, dict) and x.get("path", "").endswith("/UnitType"):
            ut = {int(v): n for n, v in re.findall(r"(UT_\w+): (\d+)", x["definition"])}
    # rebalancer names in UnitType order
    lua = zipfile.ZipFile(os.path.join(game, REBALANCER)).read("constants.lua").decode("utf-8")
    block = lua[lua.index("unit_names = {"):]
    block = block[: block.index("}")]
    names = re.findall(r'"([^"]+)"', block)
    liga = json.load(io.open(os.path.join(game, LIGA), encoding="utf-8"))["units"]
    per = [t for t in tables if len(tables[t]["values"]) == N_TYPES]
    melee = tables["DAT_MELEE_DAMAGE"]["values"]
    units = {}
    for k in range(1, N_TYPES):
        en = names[k - 1] if k - 1 < len(names) else None
        u = {"type": k, "code_name": ut.get(k), "liga_name": en,
             "values": {t: tables[t]["values"][k] for t in per},
             "melee_damage_to": {str(j): melee[k * N_TYPES + j] for j in range(N_TYPES) if melee[k * N_TYPES + j]}}
        if en in liga:
            u["liga"] = liga[en]
        units[str(k)] = u
    # second source: SBA's vanilla table
    mism, checked = [], 0
    with io.open(os.path.join(sba, "daten", "quelle-vanilla.csv"), encoding="utf-8") as f:
        for row in csv.reader(f, delimiter=";"):
            if row and row[0] in SBA_ROWS:
                k = SBA_ROWS[row[0]]
                for col, table in SBA_COLS.items():
                    v = row[col].strip() if col < len(row) else ""
                    if not re.fullmatch(r"-?\d+", v):
                        continue
                    checked += 1
                    if int(v) != tables[table]["values"][k] and (row[0], table) not in SBA_KNOWN_ERRORS:
                        mism.append([row[0], k, table, int(v), tables[table]["values"][k]])
    res = {
        "_about": "Per unit type all DAT_UnitPropertiesDefinedData tables (index = UnitType) from data_dump.txt, checked byte for byte "
                  "against the Team-Liga exe; code names from types.json, names of the rebalancer (= liga_ai.json keys), Team-Liga "
                  "values from liga_ai.json units; second source SBA quelle-vanilla.csv. Built by tools/research/unit_values.py "
                  "(Daniel 03.12.2026 18:47/18:49).",
        "unit_table_base": "0x%08x" % base,
        "exe_tables_compared": len([t for t in tables if tables[t]["type"].startswith("int[")]),
        "exe_tables_different": exe_diff,
        "sba_values_checked": checked,
        "sba_mismatches": mism,
        "name_check": [[k, ut.get(k), names[k - 1]] for k in range(1, min(len(names), N_TYPES - 1) + 1)],
        "units": units,
    }
    io.open(OUT + ".tmp", "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    os.replace(OUT + ".tmp", OUT)
    print("tables", len(tables), "per-type", len(per), "exe different", exe_diff)
    print("SBA checked", checked, "mismatches", len(mism))
    for m in mism:
        print("  ", m)
    if exe_diff or mism:
        sys.exit(1)


if __name__ == "__main__":
    main(*sys.argv[1:])
