"""Map picture of 'Eine praechtige Oase' from the game's own placement check (platz/platz_<typ>.txt), pure python PNG.
Colours: dark = nothing may stand; sand = keep/most buildings may stand; green = wheat/hop farm corner allowed;
grey = quarry corner allowed; red = iron mine corner allowed; white crosses = the 6 signposts (start places).
Also prints the counts and the bounding boxes of stone and iron, and writes karte.json for the planner."""
import io
import json
import os
import struct
import zlib

ORT = os.path.join("data", "research", "gold_oase_20261130")
N = 400  # source: kartenpaket.KARTE 0..399
SCHILDER = [(209, 373), (56, 246), (27, 182), (102, 119), (162, 61), (351, 158)]  # source: gebaeude.py, 6 x type 52 at tick 5


def lesen(typ):
    rows = io.open(os.path.join(ORT, "platz", "platz_%d.txt" % typ), encoding="utf-8").read().splitlines()
    kopf = dict(kv.split("=") for kv in rows[0].split())
    x0, y0 = int(kopf["x0"]), int(kopf["y0"])
    return {(x0 + dx, y0 + dy) for dy, row in enumerate(rows[1:]) for dx, c in enumerate(row) if c == "+"}


def png(pfad, w, h, pix):
    roh = b"".join(b"\0" + bytes(c for p in pix[y * w:(y + 1) * w] for c in p) for y in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    io.open(pfad, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                              + chunk(b"IDAT", zlib.compress(roh, 9)) + chunk(b"IEND", b""))


def main():
    keep, farm, stein, eisen, holz = lesen(41), lesen(30), lesen(20), lesen(5), lesen(3)
    pix = []
    for y in range(N):
        for x in range(N):
            p = (40, 34, 30)
            if (x, y) in holz:
                p = (196, 176, 130)
            if (x, y) in farm:
                p = (90, 160, 70)
            if (x, y) in stein:
                p = (150, 150, 160)
            if (x, y) in eisen:
                p = (200, 40, 40)
            pix.append(p)
    for sx, sy in SCHILDER:
        for d in range(-4, 5):
            for x, y in ((sx + d, sy), (sx, sy + d)):
                if 0 <= x < N and 0 <= y < N:
                    pix[y * N + x] = (255, 255, 255)
    s = 2
    groß = [pix[(y // s) * N + (x // s)] for y in range(N * s) for x in range(N * s)]
    png(os.path.join(ORT, "03_oase_karte.png"), N * s, N * s, groß)
    box = lambda m: (min(x for x, _ in m), min(y for _, y in m), max(x for x, _ in m), max(y for _, y in m)) if m else None
    out = {"keep": len(keep), "farm": len(farm), "stein": len(stein), "eisen": len(eisen), "holz": len(holz),
           "stein_box": box(stein), "eisen_box": box(eisen), "farm_box": box(farm), "schilder": SCHILDER}
    json.dump(out, io.open(os.path.join(ORT, "karte.json"), "w", encoding="utf-8"), indent=1)
    print(out)


if __name__ == "__main__":
    main()
