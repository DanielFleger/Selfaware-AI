# -*- coding: utf-8 -*-
"""Daniel 30.11.2026 20:44 "Ja, messen": where farmers put down apples at the granary (193,320). Reads (peek, nothing written) the
building records of the running game (DAT_BuildingsState 0x00F98520, record 0x32C, Wissensstand: buildingEntryX/Y at Building
+0xFE/+0x100) and prints, for every used record, type, owner, position and the words 0xE4..0x11F - to find the entry fields by their
values (the granary of lauf40m stands at (193,320), the model assumes the entry at (195,324)).
"""

import json
import sys

from selfaware.game.ucp import shc

BASE = 0x00F98520           # source: welt.rs:39 DAT_BuildingsState
STEP = 0x32C                # source: welt.rs record size
FROM, WORDS = 0xE4, 16      # source: G_ZUSTAND 0xE4 .. past G_Y 0x104 and Building +0x100 with the 0x14 shift (0x114)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 60

rows = []
stellen = [(BASE + i * STEP + FROM, WORDS) for i in range(1, N)]
for k in range(0, len(stellen), 20):            # 20 peeks per command: the channel answers a list in one go
    rows.append(shc.lesen(stellen[k:k + 20]))
out = []
for teil in rows:
    for adr, worte in sorted(teil.items()):
        i = (adr - FROM - BASE) // STEP
        halb = []
        for w in worte:
            halb += [w & 0xFFFF, w >> 16]
        state, typ = halb[0], halb[1]
        if state == 0:
            continue
        out.append({"nr": i, "zustand": state, "typ": typ, "halbworte_ab_0xE4": halb})
print(json.dumps(out, ensure_ascii=False))
