# Read-only: height above default ground for the three wall rows and a control row (TileMapState 0x01A93208, OpenSHC offsets).
import json
import sys

from selfaware.game.ucp import shc
from selfaware.tools.experiments import wall_rows_castle_builder as W

TMS = 0x01A93208
HEIGHT, DEFAULT = TMS + 0x0029FA30, TMS + 0x002B3440


def byte_at(base, nr):
    adr = base + nr
    w = shc.lesen([(adr & ~3, 1)])[adr & ~3][0]
    return (w >> (8 * (adr & 3))) & 0xFF


out = {}
for y in (170, 171, 172, 175):
    row = []
    for x in range(140, 190):
        nr = W.tile(x, y)
        row.append(byte_at(HEIGHT, nr) - byte_at(DEFAULT, nr))
    out[y] = row
    print(y, row, flush=True)
json.dump(out, open(sys.argv[1], "w"), indent=0)
