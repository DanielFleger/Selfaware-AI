"""All variants of the gardens, statues, shrines and cesspits for the SHC wiki (Daniel 03.12.2026 08:11: "bei garden shrub garden und bei
den builder garden 7 und 10 ... wahrscheinlich auch alle varianten, gleiches bei den schreinen").

From the code: placeBuilding @ 005162d0 passes variation = button mapper - first mapper of the family (gardens 0xA0, cesspits 0x12D,
statues 0x139, shrines 0x13E; engine-knowledge export 005162d0 lines 248-292); setupBuildingData @ 00420d20 turns it into
ffBuildingVariation = gardenVariations / cesspitVariations / statueVariations / shrineVariations[variation] and the building's picture
= DAT_Building_Sprite_ID_Array_1[type] + ffBuildingVariation on sheet DAT_Building_SpriteSheet_ID_Array_1[type] (export 00420d20 lines
66-117). The tables are in data_dump.txt; sheet 6 / 7 = tile_buildings1 / tile_buildings2 (gm file name table of the exe, ids 6 and 7).
gfx numbers count from 1, so picture index = sprite id - 1 (frames_spec rule picture_index). Writes 'variants' into buildings_spec.json.

Call: python tools/research/fear_variants.py <game dir>
"""

import io
import json
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from worker_lore import cr_tex  # noqa: E402

R = os.path.join("data", "research")
FAMILIES = {
    # page name: (building type, variation table, first mapper value, mapper prefix, variant count)
    "Garden": (66, "gardenVariations", 0xA0, "M_MAPPER_GARDEN", 12),  # source: export 005162d0 line 250 (iVar4 + -0xa0)
    "Cesspit": (91, "cesspitVariations", 0x12D, "M_MAPPER_CESS_PIT", 4),  # source: export 005162d0 line 275 (iVar4 + -0x12d)
    "Statue": (100, "statueVariations", 0x139, "M_MAPPER_STATUE", 5),  # source: export 005162d0 line 280 (iVar4 + -0x139)
    "Shrine": (101, "shrineVariations", 0x13E, "M_MAPPER_SHRINE", 5),  # source: export 005162d0 line 285 (iVar4 + -0x13e)
}
SHEETS = {6: "gm/tile_buildings1.gm1", 7: "gm/tile_buildings2.gm1"}  # source: gm file name table in the exe, ids 6 and 7
# names of the twelve gardens in cr.tex group 8: entries 104-108 and 116-122 stand in a row (Shrub Garden ... Garden 12); that entry k
# names garden variant k is read from their order only (the menu shows the buttons as Communal / Town Garden, lookup table rows 104-122)
GARDEN_TEXT = list(range(104, 109)) + list(range(116, 123))  # source: cr.tex group 8, printed 03.12.2026
# the family name of the others in cr.tex group 8 (game text in both languages, nothing translated by us)
FAMILY_TEXT = {"Cesspit": 271, "Statue": 280, "Shrine": 281}  # source: cr.tex group 8, printed 03.12.2026


def dump():
    out = {}
    for line in io.open(os.path.join(R, "worker_states", "data_dump.txt"), encoding="utf-8"):
        m = re.match(r"DAT_\w+\.(?:\w+\.)*?(\w+) @\S+ \S+ len=\d+ : (.*)$", line.strip())
        if m and re.fullmatch(r"[-\d ]+", m.group(2)):
            out[m.group(1)] = [int(v) for v in m.group(2).split()]
    return out


def main(game):
    d = dump()
    tx = json.load(io.open(os.path.join(R, "shc_wiki", "texts.json"), encoding="utf-8"))
    en = cr_tex(tx["en"], tx["text_start_byte"])(8)
    de = cr_tex(tx["de"], tx["text_start_byte"])(8)
    spec_path = os.path.join(R, "shc_wiki", "buildings_spec.json")
    spec = json.load(io.open(spec_path, encoding="utf-8"))
    for name, (bt, table, first, prefix, count) in FAMILIES.items():
        base = d["DAT_Building_Sprite_ID_Array_1"][bt]
        sheet = SHEETS[d["DAT_Building_SpriteSheet_ID_Array_1"][bt]]
        offs = d[table][:count]
        variants = []
        for k, off in enumerate(offs):
            v = {
                "n": k + 1,
                "mapper": "%s%d" % (prefix, k + 1),
                "mapper_value": first + k,
                "gm1": sheet,
                "start": base - 1 + off,
                "source": "%s[%d] = %d; DAT_Building_Sprite_ID_Array_1[%d] = %d; picture %s #%d (data_dump.txt, setupBuildingData export 00420d20 lines 66-117)"
                % (table, k, off, bt, base, sheet, base - 1 + off),
            }
            if name == "Garden":
                t = GARDEN_TEXT[k]
                v["name_en"], v["name_de"] = en[t], de[t]
                v["name_source"] = "cr.tex group 8 entry %d (order of the entries, see fear_variants.py)" % t
            else:
                t = FAMILY_TEXT[name]
                v["name_en"], v["name_de"] = "%s %d" % (en[t], k + 1), "%s %d" % (de[t], k + 1)
                v["name_source"] = "cr.tex group 8 entry %d + variant number" % t
            variants.append(v)
        spec["buildings"][name]["variants"] = variants
        # the map picture comes from the code as well (variant 1): the VillageStudio list had the shrine on #1056, which the code shows as
        # statue variant 2 (statueVariations[1] = 4 -> #1056) - Daniel 03.12.2026 08:11 review
        v1 = variants[0]
        spec["buildings"][name]["map_picture"] = {"gm1": v1["gm1"], "start": v1["start"], "source": "variant 1 from the code: " + v1["source"]}
        print(name, [(v["n"], v["start"], v["name_en"]) for v in variants])
    io.open(spec_path + ".tmp", "w", encoding="utf-8").write(json.dumps(spec, ensure_ascii=False, indent=1))
    os.replace(spec_path + ".tmp", spec_path)


if __name__ == "__main__":
    main(*sys.argv[1:])
