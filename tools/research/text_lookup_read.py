"""The game's hover-text table for menu buttons (Daniel 03.12.2026 08:07: "wenn man über pitch geht kommt player 2s keept bitte fixen").

A menu button's text id is not a cr.tex entry itself: renderConstructionMenu @ 004f64a0 takes its low 16 bits as index into
DAT_RenderingDefinedData.DAT_TextMessageLookupTable (TextMessageBLLookupStruct[422], 16 bytes: messageType, textGroupIndex,
textIndexInGroup, associatedType; types.json) and shows cr.tex group textGroupIndex, entry textIndexInGroup (engine-knowledge export
004f64a0, pseudocode lines 18-66). The wiki used 'low 16 bits = entry of group 8', which holds only where the table says so.
This tool reads the table from the exe and writes data/research/shc_wiki/text_message_lookup.json.

Call: python tools/research/text_lookup_read.py <Stronghold Crusader.exe>
"""

import io
import json
import os
import struct
import sys

TABLE_VA = 0x006135B0  # source: symbols.json DAT_TextMessageLookupTable
COUNT = 422  # source: types.json DAT_TextMessageLookupTable TextMessageBLLookupStruct[422]
SIZE = 16  # source: types.json TextMessageBLLookupStruct Length 16
OUT = os.path.join("data", "research", "shc_wiki", "text_message_lookup.json")


def main(exe_path):
    data = open(exe_path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    base = struct.unpack_from("<I", data, pe + 24 + 28)[0]
    off = None
    for i in range(nsec):
        o = pe + 24 + optsz + 40 * i
        vsize, va, rsize, raw = struct.unpack_from("<IIII", data, o + 8)
        rva = TABLE_VA - base
        if va <= rva < va + rsize:
            off = raw + rva - va
    if off is None:
        raise SystemExit("table not in the exe's file data")
    rows = []
    for k in range(COUNT):
        mtype, group, index, assoc = struct.unpack_from("<iiii", data, off + SIZE * k)
        rows.append({"id": k, "type": mtype, "group": group, "index": index})
    out = {
        "_source": "DAT_TextMessageLookupTable @ 0x006135B0 read from %s by tools/research/text_lookup_read.py; a menu button shows "
        "cr.tex group 'group', entry 'index' for text id low 16 bits = 'id' (renderConstructionMenu @ 004f64a0)"
        % exe_path.replace("\\", "/").split("common/")[-1],
        "rows": rows,
    }
    io.open(OUT + ".tmp", "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=0))
    os.replace(OUT + ".tmp", OUT)
    print(OUT, len(rows), "rows")


if __name__ == "__main__":
    main(*sys.argv[1:])
