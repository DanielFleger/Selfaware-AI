# -*- coding: utf-8 -*-
"""Which buildings the Siege That build menu offers (#367). Daniel 29.11.2026 "Gut dann kläre das ungeklärte", "Ja, weiter".

Original: MenuItemRenderFunction_BuildMenu_BuildingIcons 0x004668F0 draws a building button only if
MapPropertiesState::isMapperAvailable(mapper) 0x004BB010 is TRUE. Outside the editor that returns
buildingAvailabilityRelatedFlags[mapper] (plus the dog cage and hunter checks). The flags are filled by
commitBuildingAvailability 0x004BAEC0 from the map's building list (editor "Verfügbare Gebäude").
Addresses from the exe bytes read in the running game (29.11.2026): 0x004668F0 'mov ecx, 0x01653858', 0x004BB010 ends with
'movsx eax, word [ecx + edx*2 + 0x228]' -> flags at 0x01653858 + 0x228, one short per mapper.
Only reads memory, changes nothing.

Call (game running): SHC_INSTANZ=team-liga PYTHONPATH=src python -m selfaware.tools.experiments.siege_that_menu_offer <out.json>
"""

import io
import json
import os
import sys

from selfaware.game.ucp import shc

MAP_PROPERTIES = 0x01653858
FLAGS = MAP_PROPERTIES + 0x228
GAME_MODE_2 = 0x01FE7D78  # 'a1 78 7d fe 01' in isMapperAvailable: DAT_GameCore.gameMode_2
CATALOG = os.path.join(
    os.path.dirname(__file__),
    "..",
    "..",
    "..",
    "..",
    "plugin",
    "distribution",
    "catalog",
    "gebaeude.json",
)


def main(out):
    catalog = json.load(io.open(CATALOG, encoding="utf-8"))["gebaeude"]
    by_mapper = {g["mapper"]: g for g in catalog.values() if isinstance(g, dict) and "mapper" in g}
    count = 190  # mappers 0..379 = 190 ints
    raw = shc.lesen([(FLAGS, count), (GAME_MODE_2, 1)])
    words = []
    for v in raw[FLAGS]:
        v = int(v) & 0xFFFFFFFF
        words += [v & 0xFFFF, v >> 16]
    rows = [
        {
            "mapper": m,
            "flag": words[m],
            "name": by_mapper.get(m, {}).get("name", ""),
            "mapperName": by_mapper.get(m, {}).get("mapperName", ""),
        }
        for m in sorted(by_mapper)
        if m < len(words)
    ]
    result = {
        "game_mode_2": int(raw[GAME_MODE_2][0]),
        "offered": [r for r in rows if r["flag"]],
        "not_offered": [r for r in rows if not r["flag"]],
    }
    io.open(out, "w", encoding="utf-8").write(json.dumps(result, ensure_ascii=False, indent=1))
    print(
        "game_mode_2",
        result["game_mode_2"],
        "offered",
        len(result["offered"]),
        "not",
        len(result["not_offered"]),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
