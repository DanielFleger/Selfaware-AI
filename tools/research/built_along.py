"""Parts the game places together with a building (Daniel 03.12.2026 17:45: "warum hast du nirgends die vorplätze ... dabei wird das
mitgebaut? Gleiches bei keep da fehlt der eingang und der pennerhof"; 17:52 "mache literally alles davon").

Read from the place functions (data/research/worker_states/decompiled_place.c = P:, dumped from the engine-knowledge export): each
part is a building of its own (setupBuildingData with its own type and size). Its picture comes from the code like every building's:
DAT_Building_Sprite_ID_Array_1[type] - 1 on sheet DAT_Building_SpriteSheet_ID_Array_1[type] (setupBuildingData export 00420d20 lines
111-117). Writes 'parts' into data/research/shc_wiki/buildings_spec.json for building_pictures.js and the page.

Call: python tools/research/built_along.py <game dir>
"""

import io
import json
import os
import re
import sys

R = os.path.join("data", "research")
GM_NAME_TABLE = 7749696 - 17 * 1000  # source: exe_data.json graphics_by_worker (1000-byte records, body_peasant = id 17 at file offset 7749696)
GM_NAME_SIZE = 1000  # source: exe_data.json graphics_by_worker (1000-byte records)
# parent page -> parts: (type name, type number from types.json BuildingType, size, English, German, code lines)
PARTS = {
    "Barracks": [("BT_PARADEGROUND3", 57, 5, "parade ground 1", "Exerzierplatz 1", "placeBarracks P:224-230"),
                 ("BT_PARADEGROUND4", 58, 5, "parade ground 2", "Exerzierplatz 2", "placeBarracks P:251-257"),
                 ("BT_PARADEGROUND2", 56, 5, "parade ground 3", "Exerzierplatz 3", "placeBarracks P:278-284")],
    "Mercenary post": [("BT_PARADEGROUND3", 57, 5, "parade ground 1", "Exerzierplatz 1", "placeBarracks P:224-230"),
                       ("BT_PARADEGROUND4", 58, 5, "parade ground 2", "Exerzierplatz 2", "placeBarracks P:251-257"),
                       ("BT_PARADEGROUND2", 56, 5, "parade ground 3", "Exerzierplatz 3", "placeBarracks P:278-284")],
    "Engineer's guild": [("BT_PARADEGROUND", 53, 5, "parade ground", "Exerzierplatz", "placeEngineersguild P:379-383")],
    "Tunneler's guild": [("BT_PARADEGROUND5", 59, 5, "parade ground", "Exerzierplatz", "placeTunnelersguild P:461-465")],
    "Oil smelter": [("BT_CAMPFIRE", 51, 4, "fire place", "Feuerstelle", "placeOilsmelter P:542")],
}
KEEP_PARTS = [("BT_KEEPDOOR_LEFT", 71, 1, "keep door, left", "Burgtor, links", "placeKeep P:663-664"),
              ("BT_KEEPDOOR", 73, 1, "keep door, middle", "Burgtor, Mitte", "placeKeep P:679-680"),
              ("BT_KEEPDOOR_RIGHT", 72, 1, "keep door, right", "Burgtor, rechts", "placeKeep P:696-697"),
              ("BT_CAMPGROUND", 55, 7, "camp ground (where the peasants wait)", "Lagerfeuer (wo die Bauern warten)", "placeKeep P:711-712")]
for k in ("Manor house", "Stone keep", "Stronghold"):
    PARTS[k] = KEEP_PARTS

# Keep variants (Daniel 03.12.2026 17:45: "die varnaitenten des stongholds"): types 43 BT_KEEPFOUR and 44 BT_KEEPFIVE have help pictures
# but cannot be placed - their buttons M_MAPPER_KEEP4 (63) and M_MAPPER_KEEP5 (64) read case byte 91 in the table at 0x004097C4 of the
# Team-Liga exe, the default of convertCommandBuildingTypeToBuildingType @ 00409370, which returns 0 (no building); their map picture
# DAT_Building_Sprite_ID_Array_1[43] and [44] is 1 (placeholder, data_dump.txt). Checked 03.12.2026.
_WHY_EN = ("cannot be placed in this game: its button %s (%d) converts to no building (convertCommandBuildingTypeToBuildingType @ 00409370, "
           "case byte 91 at 0x004097C4 + %d -> return 0); map picture DAT_Building_Sprite_ID_Array_1[%d] = 1 (placeholder). Left over: the type, "
           "this help picture and the keep branches in setupBuildingData, placeBuilding and the gold popups")
_WHY_DE = ("kann in diesem Spiel nicht gesetzt werden: sein Knopf %s (%d) wird zu keinem Gebäude (convertCommandBuildingTypeToBuildingType @ "
           "00409370, Fallbyte 91 bei 0x004097C4 + %d -> Rückgabe 0); Kartenbild DAT_Building_Sprite_ID_Array_1[%d] = 1 (Platzhalter). Übrig "
           "sind der Typ, dieses Hilfebild und die Bergfried-Zweige in setupBuildingData, placeBuilding und den Gold-Anzeigen")
KEEP_VARIANTS = [
    {"gfx": "gfx/ST43_Keep_Four.tgx", "type": "BT_KEEPFOUR", "bt": 43,
     "what": "variant keep 4 (BT_KEEPFOUR, 43): " + _WHY_EN % ("M_MAPPER_KEEP4", 63, 63, 43),
     "what_de": "Fassung Burg 4 (BT_KEEPFOUR, 43): " + _WHY_DE % ("M_MAPPER_KEEP4", 63, 63, 43)},
    {"gfx": "gfx/ST44_Keep_Five.tgx", "type": "BT_KEEPFIVE", "bt": 44,
     "what": "variant keep 5 (BT_KEEPFIVE, 44): " + _WHY_EN % ("M_MAPPER_KEEP5", 64, 64, 44),
     "what_de": "Fassung Burg 5 (BT_KEEPFIVE, 44): " + _WHY_DE % ("M_MAPPER_KEEP5", 64, 64, 44)},
]


def dump():
    out = {}
    for line in io.open(os.path.join(R, "worker_states", "data_dump.txt"), encoding="utf-8"):
        m = re.match(r"DAT_\w+\.(?:\w+\.)*?(\w+) @\S+ \S+ len=\d+ : (.*)$", line.strip())
        if m and re.fullmatch(r"[-\d ]+", m.group(2)):
            out[m.group(1)] = [int(v) for v in m.group(2).split()]
    return out


def main(game):
    d = dump()
    exe = open(os.path.join(game, "Stronghold Crusader.exe"), "rb").read()

    def gm(i):
        at = GM_NAME_TABLE + i * GM_NAME_SIZE
        return exe[at : exe.index(bytes([0]), at)].decode("latin1")

    p = os.path.join(R, "shc_wiki", "buildings_spec.json")
    spec = json.load(io.open(p, encoding="utf-8"))
    for page, parts in PARTS.items():
        out = []
        for k, (name, bt, size, en, de, lines) in enumerate(parts):
            sid, sheet = d["DAT_Building_Sprite_ID_Array_1"][bt], d["DAT_Building_SpriteSheet_ID_Array_1"][bt]
            out.append({"n": k + 1, "type": name, "bt": bt, "size": size, "name_en": en, "name_de": de, "gm1": "gm/%s.gm1" % gm(sheet),
                        "start": sid - 1, "source": "%s; picture DAT_Building_Sprite_ID_Array_1[%d] = %d on sheet %d (%s)"
                        % (lines, bt, sid, sheet, gm(sheet))})
        spec["buildings"][page]["parts"] = out
        print(page, [(x["type"], x["gm1"], x["start"]) for x in out])
    spec["buildings"]["Stronghold"].pop("variants", None)  # an earlier run of this tool used the fear-variant key
    spec["buildings"]["Stronghold"]["keep_variants"] = KEEP_VARIANTS
    print("Stronghold variants", [v["gfx"] for v in KEEP_VARIANTS])
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(spec, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)


if __name__ == "__main__":
    main(*sys.argv[1:])
