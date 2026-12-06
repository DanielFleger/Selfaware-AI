"""Where each unit type comes from and what it costs (plan docs/plans/Plan_SHC_Wiki_Einheiten.md, stage B; Daniel 03.12.2026 18:49:
"welche einheiten aus welchen gebäude rekrutiert werden können. deren vanilla preis").

Read from the code (dumps in data/research/worker_states/: decompiled_units.c = U:, decompiled_recruit.c = R:):
- ProcessRecruitUnit @ 00464ef0 (U:487-568): engineer and ladderman from the engineers' guild, tunneler from the tunnelers' guild,
  monk from the building the order comes from, types 70-76 from the mercenary post, every other type from the barracks.
- euroRecruit @ 0052e960 (R:2-118): gold = TroopDefinedData.MarketResourceCycleArray[type - 1] - for types 22-28 that index runs past
  the 21 entries into DAT_BarracksUnitCost (0x00AB9114, read from the exe); weapon, armour and horse from DAT_EuroUnitResourceCosts
  (data_dump.txt:252, read past DAT_MELEE_DAMAGE[78]); horse when the 4th value is -1 (needs a free horse, R:55-61); it turns one
  idle peasant of the player into the unit (R:62-101). Outside GM_SOLITARY with the option "troops cost gold" off the gold is 0 (R:35-38).
- nonEuroRecruit @ 0052ec10 (R:121-245): the gold is fixed in the code per type (R:140-204), also turns a peasant into the unit.
- aiRecruitUnits @ 004d3ae0 lines 167-169: the AI recruits monks at its cathedral (BT_CATHEDRAL).
- Siege engines are placed as buildings (mapper -> building type, mapper_types.json) and cost DAT_BUILDING_COST[type * 5 ...]
  (wood, stone, iron, pitch, gold - the same table as the buildings' cost, data_dump.txt).
Writes 'origin' into data/research/shc_wiki/units.json (run after unit_values.py).

Call: python tools/research/unit_origin.py <game dir>
"""

import io
import json
import os
import re
import struct
import sys

UNITS = os.path.join("data", "research", "shc_wiki", "units.json")
DUMP = os.path.join("data", "research", "worker_states", "data_dump.txt")
BARRACKS_COST = 0x00AB9114  # source: symbols.json DAT_BarracksUnitCost (TroopDefinedData + 768), uint[7]
RT = {17: "bow", 18: "crossbow", 19: "spear", 20: "pike", 21: "mace", 22: "sword", 23: "leather armour", 24: "metal armour"}  # source: types.json ResourceType
MERC_GOLD = {30: 30, 5: 30, 29: 4, 37: 10, 70: 75, 71: 5, 72: 12, 73: 60, 74: 80, 75: 80, 76: 100}  # source: R:140-204 (nonEuroRecruit)
SIEGE_BT = {39: 80, 40: 81, 58: 82, 59: 83, 60: 84, 41: 86, 61: 87, 77: 54}  # source: mapper_types.json (catapult 190 -> 80 ...)

# group -> (English, German, types, how they come, source)
GROUPS = [
    ("barracks", "Barracks", "Unterkünfte", [22, 23, 24, 25, 26, 27, 28],
     "recruited at the barracks from an idle peasant at the campground; gold plus weapon (and armour, horse)",
     "an den Unterkünften aus einem freien Bauern am Lagerplatz rekrutiert; Gold plus Waffe (und Rüstung, Pferd)",
     "ProcessRecruitUnit U:563-565, euroRecruit R:2-118"),
    ("mercenary_post", "Mercenary post", "Söldnerposten", [70, 71, 72, 73, 74, 75, 76],
     "recruited at the mercenary post from an idle peasant; gold only", "am Söldnerposten aus einem freien Bauern rekrutiert; nur Gold",
     "ProcessRecruitUnit U:521-562, nonEuroRecruit R:121-245"),
    ("engineers_guild", "Engineer's guild", "Baumeistergilde", [30, 29],
     "recruited at the engineers' guild from an idle peasant; gold only", "an der Baumeistergilde aus einem freien Bauern; nur Gold",
     "ProcessRecruitUnit U:497-514, nonEuroRecruit R:140-153"),
    ("siege", "Siege engines (built by engineers)", "Belagerungsgeräte (bauen Baumeister)", [39, 40, 58, 59, 60, 77, 41, 61, 50],
     "placed from the build menu as a building, engineers build and man it; mangonel and tower ballista stand on towers",
     "aus dem Baumenü gesetzt wie ein Gebäude, Baumeister bauen und bedienen es; Mangonel und Turmballiste stehen auf Türmen",
     "mapper_types.json (convertCommandBuildingTypeToBuildingType @ 00409370), DAT_BUILDING_COST"),
    ("tunnelers_guild", "Tunneler's guild", "Tunnelbauergilde", [5],
     "recruited at the tunnelers' guild from an idle peasant; gold only", "an der Tunnelbauergilde aus einem freien Bauern; nur Gold",
     "ProcessRecruitUnit U:503-508, nonEuroRecruit R:146-148"),
    ("cathedral", "Cathedral", "Kathedrale", [37],
     "recruited at the cathedral from an idle peasant; gold only", "an der Kathedrale aus einem freien Bauern; nur Gold",
     "ProcessRecruitUnit U:515-520, nonEuroRecruit R:155-157, aiRecruitUnits @ 004d3ae0 lines 167-169"),
    ("dog_cage", "Caged war dogs", "Hundezwinger", [67],
     "spawned by the dog cage when it is placed, at its entrance", "beim Setzen des Hundezwingers an seinem Eingang erzeugt",
     "setupBuildingData @ 00420d20 lines 314-334"),
    ("keep", "Keep", "Bergfried", [55, 56, 57, 1, 54],
     "the lord, the lady and the jester belong to the keep; peasants wait at the campground", "Burgherr, Burgfräulein und Barde gehören zum Bergfried; Bauern warten am Lagerfeuer",
     "updateLordLadyJesterAndGhostUnits (not read line by line)"),
    ("workers", "Workers and their helpers", "Arbeiter und ihre Helfer", [3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21,
                                                                         31, 32, 33, 34, 36, 52, 53, 42, 43],
     "a peasant becomes the worker of a building; each has a page of its own in the worker part", "ein Bauer wird Arbeiter eines Gebäudes; jeder hat eine eigene Seite im Arbeiter-Teil",
     "worker pages of this wiki"),
    ("town", "Town folk", "Stadtvolk", [63, 64, 35, 65, 66, 62, 51],
     "people and animals of the town (hovel, inn, fair, farms)", "Leute und Tiere der Stadt (Hütte, Schenke, Fest, Höfe)",
     "not read line by line"),
    ("animals", "Wild animals and burning", "Wilde Tiere und Brennende", [44, 45, 46, 47, 48, 49, 2, 68, 69],
     "placed on the map or set on fire", "auf der Karte gesetzt oder angezündet", "not read line by line"),
    ("unused", "Not used in the game", "Im Spiel nicht benutzt", [38, 78, 79],
     "types without a way into the game found", "Typen ohne gefundenen Weg ins Spiel", "no recruit or spawn site found"),
]


def main(game):
    u = json.load(io.open(UNITS, encoding="utf-8"))
    data = open(os.path.join(game, "Stronghold Crusader.exe"), "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    opt = struct.unpack_from("<H", data, pe + 20)[0]
    image = struct.unpack_from("<I", data, pe + 52)[0]
    for i in range(nsec):
        o = pe + 24 + opt + 40 * i
        _, sva, rs, raw = struct.unpack_from("<IIII", data, o + 8)
        if sva <= BARRACKS_COST - image < sva + rs:
            euro_gold = list(struct.unpack_from("<7I", data, raw + BARRACKS_COST - image - sva))
    dump = {}
    for line in io.open(DUMP, encoding="utf-8"):
        m = re.match(r"DAT_\w+\.(?:\w+\.)*?(\w+) @\S+ \S+ len=\d+ : ([-\d ]+)$", line.strip())
        if m:
            dump[m.group(1)] = [int(v) for v in m.group(2).split()]
    res = dump["DAT_EuroUnitResourceCosts"]
    cost = dump["DAT_BUILDING_COST"]
    seen = set()
    for key, en, de, types, how_en, how_de, src in GROUPS:
        for t in types:
            assert t not in seen, t
            seen.add(t)
            o = {"group": key, "group_en": en, "group_de": de, "how_en": how_en, "how_de": how_de, "source": src}
            if 22 <= t <= 28:
                row = res[(t - 22) * 4:(t - 22) * 4 + 4]
                o["gold"] = euro_gold[t - 22]
                o["needs"] = [RT[r] for r in row[:3] if r > 0] + (["horse"] if row[3] == -1 else [])
                o["cost_source"] = "DAT_BarracksUnitCost[%d] (exe 0x%08X), DAT_EuroUnitResourceCosts[%d] (data_dump.txt:252)" % (
                    t - 22, BARRACKS_COST + 4 * (t - 22), t - 22)
            elif t in MERC_GOLD:
                o["gold"] = MERC_GOLD[t]
                o["cost_source"] = "nonEuroRecruit @ 0052ec10, R:140-204"
            if t in SIEGE_BT:
                bt = SIEGE_BT[t]
                o["build_cost"] = dict(zip(["wood", "stone", "iron", "pitch", "gold"], cost[bt * 5:bt * 5 + 5]))
                o["cost_source"] = "DAT_BUILDING_COST[%d * 5 ...] (building type %d, data_dump.txt)" % (bt, bt)
            u["units"][str(t)]["origin"] = o
    missing = [k for k in u["units"] if int(k) not in seen]
    u["origin_groups"] = [[g[0], g[1], g[2], g[3]] for g in GROUPS]
    io.open(UNITS + ".tmp", "w", encoding="utf-8").write(json.dumps(u, ensure_ascii=False, indent=1))
    os.replace(UNITS + ".tmp", UNITS)
    print("euro gold", euro_gold, "types without origin", missing)
    if missing:
        sys.exit(1)


if __name__ == "__main__":
    main(*sys.argv[1:])
