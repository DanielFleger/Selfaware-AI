"""Building panel videos for the SHC wiki (Daniel 02.12.2026 21:06: "ich sehe auch noch im wiki einige dinge als open bitte diese
auch alle herausfinden" - the woodcutter note said its video was "not shown on this page yet").

When a building panel opens, the game plays DAT_RenderingDefinedData.DAT_BuildingBikArray[building type] if that file exists
(MenuView_BuildingAndStatusMenu_Prepare @ 00446c00, engine-knowledge export lines 64-76). This script reads that pointer table
from the exe, converts every existing .bik with ffmpeg (it decodes Bink) to a small .mp4 next to the page and writes
data/research/shc_wiki/building_videos.json: building type -> bik name, mp4 path, source.

Call: python tools/research/building_videos.py <game dir> <ffmpeg exe>
"""

import io
import json
import os
import struct
import subprocess
import sys

TABLE_VA = 0x00617B70  # source: symbols.json DAT_BuildingBikArray (= DAT_RenderingDefinedData 0x005c2a6c + 348420, types.json)
COUNT = 108  # source: types.json DAT_BuildingBikArray char *[108]
OUT_DIR = os.path.join("docs", "research", "building_videos")
OUT_JSON = os.path.join("data", "research", "shc_wiki", "building_videos.json")


def pe_reader(data):
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    optsz = struct.unpack_from("<H", data, pe + 20)[0]
    base = struct.unpack_from("<I", data, pe + 24 + 28)[0]
    secs = []
    for i in range(nsec):
        o = pe + 24 + optsz + 40 * i
        vsize, va, rsize, raw = struct.unpack_from("<IIII", data, o + 8)
        secs.append((va, max(vsize, rsize), raw, rsize))

    def off(addr):
        rva = addr - base
        for va, size, raw, rsize in secs:
            if va <= rva < va + size and rva - va < rsize:
                return raw + rva - va
        return None

    return off


def main(game, ffmpeg):
    exe = open(os.path.join(game, "Stronghold Crusader.exe"), "rb").read()
    off = pe_reader(exe)
    t = off(TABLE_VA)
    if t is None:
        raise SystemExit("table address not in the exe's file data")
    os.makedirs(OUT_DIR, exist_ok=True)
    out = {
        "_about": "Building panel videos: the game plays DAT_BuildingBikArray[building type] when the panel of that building opens "
        "and the file exists (MenuView_BuildingAndStatusMenu_Prepare @ 00446c00, export lines 64-76). Table read from the exe at "
        "0x00617B70 by tools/research/building_videos.py; videos converted from binks/*.bik with ffmpeg (Bink decoder).",
        "by_building_type": {},
    }
    for bt in range(COUNT):
        ptr = struct.unpack_from("<I", exe, t + 4 * bt)[0]
        if ptr == 0:
            continue
        o = off(ptr)
        if o is None:
            continue
        name = exe[o : exe.index(b"\0", o)].decode("latin1")
        bik = os.path.join(game, "binks", name)
        rec = {"bik": name, "exists": os.path.exists(bik)}
        if rec["exists"]:
            mp4 = os.path.join(OUT_DIR, name.rsplit(".", 1)[0] + ".mp4")
            if not os.path.exists(mp4):
                res = subprocess.run(
                    [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", bik, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                     "-movflags", "+faststart", mp4],
                    capture_output=True, text=True,
                )
                if res.returncode != 0:
                    raise SystemExit("ffmpeg failed for %s: %s" % (name, res.stderr.strip()))
            rec["mp4"] = os.path.relpath(mp4, os.path.join("docs", "research")).replace("\\", "/")
        out["by_building_type"][str(bt)] = rec
    tmp = OUT_JSON + ".tmp"
    io.open(tmp, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    os.replace(tmp, OUT_JSON)
    print(OUT_JSON, sum(1 for r in out["by_building_type"].values() if r.get("mp4")), "videos")


if __name__ == "__main__":
    main(*sys.argv[1:])
