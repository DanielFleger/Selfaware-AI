"""Extra picture strips for a building, drawn straight from a game .gm1 (for example the food piles of the granary).

Input: data/research/shc_wiki/buildings_spec.json, key "extra_pictures" per building:
    {"file": "granary/food_bread.png", "gm1": "gm/anim_goods.gm1", "pictures": [0, 1, ...], "what": ..., "source": ...}
Output: docs/research/shc_wiki/buildings/<file> (one row of pictures). building_record.py adds the same entries to the
building's "pictures", so the page shows them next to the map picture.

No palette is passed: gm1_frames.js uses the file's own palette numbers for animation files and ignores it for files that
store their colours (anim_goods.gm1 is such a file, header data type 1).

Call: python tools/research/building_extra_pictures.py <game folder> <AI-Toolkit folder>
"""

import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = os.path.join("data", "research", "shc_wiki", "buildings_spec.json")
OUT = os.path.join("docs", "research", "shc_wiki", "buildings")


def render(game, toolkit, entry):
    png = os.path.join(OUT, *entry["file"].split("/"))
    os.makedirs(os.path.dirname(png), exist_ok=True)
    cmd = [
        "node",
        os.path.join(HERE, "gm1_frames.js"),
        toolkit,
        os.path.join(game, *entry["gm1"].split("/")),
        png,
        ",".join(str(p) for p in entry["pictures"]),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise SystemExit("gm1_frames.js failed for %s: %s" % (png, res.stderr.strip()))
    return json.loads(res.stdout.strip().splitlines()[-1])


def main():
    game, toolkit = sys.argv[1], sys.argv[2]
    spec = json.load(io.open(SPEC, encoding="utf-8"))["buildings"]
    n = 0
    for name, b in spec.items():
        for entry in b.get("extra_pictures", []):
            meta = render(game, toolkit, entry)
            print(
                "%s: %s (%d of %d pictures in the file)"
                % (name, entry["file"], len(entry["pictures"]), meta["count_in_file"])
            )
            n += 1
    print("extra pictures:", n)


if __name__ == "__main__":
    main()
