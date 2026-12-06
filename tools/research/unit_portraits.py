"""A picture for every unit that has none from a recruit menu (Daniel 06.12.2026 22:59-23:00: "bei mangonel, ballista, siege tent
fehlt einfach das bild", "gleiches gilt bei den keep einheiten / lord lady etc", "auch bei den town folks").

- Units with a build-menu button (the tower engines mangonel and ballista): that button's picture from nav_assets.json (the game's
  own button, already cut to docs/research/shc_wiki/ui by tools/research/wiki_nav.py).
- All others: picture 0 of the unit's own body file (DAT_SPRITE_ID -> GM file name, unit_frames_spec.gm_file), palette 2 like the
  animation strips - the first picture of the file, direction 0.

Call: python tools/research/unit_portraits.py <game folder> <AI-Toolkit folder> <exe>
Writes docs/research/unit_frames/_portraits/<code>.png and data/research/shc_wiki/unit_portraits.json.
"""

import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from unit_frames_spec import gm_file  # noqa: E402
from worker_frames import strip  # noqa: E402

D = os.path.join("data", "research", "shc_wiki")
OUT_DIR = os.path.join("docs", "research", "unit_frames", "_portraits")
BUTTONS = {41: "m_mapper_mangonel", 61: "m_mapper_ballista"}  # source: nav_assets.json groups 14[5], 14[6] (build menu, towers)
PALETTE = 2  # source: the animation strips use palette 2 (unit_frames_spec.json "palette")


def main(game, toolkit, exe_path):
    exe = open(exe_path, "rb").read()
    units = json.load(io.open(os.path.join(D, "units.json"), encoding="utf-8"))["units"]
    units = units if isinstance(units, list) else list(units.values())
    rec = json.load(io.open(os.path.join(D, "recruit_tables.json"), encoding="utf-8"))
    has_pic = {r["type"] for rows in rec["pages"].values() for r in rows if r.get("picture")}
    nav = json.load(io.open(os.path.join("docs", "research", "shc_wiki", "ui", "nav_assets.json"), encoding="utf-8"))
    groups = nav["groups"].values() if isinstance(nav["groups"], dict) else nav["groups"]
    buttons = {(b.get("mapper_name") or "").lower(): b for g in groups for b in g if isinstance(b, dict)}
    os.makedirs(OUT_DIR, exist_ok=True)
    out = {"_about": __doc__.split("\n\n")[0], "units": {}}
    for u in units:
        t = u["type"]
        if t in has_pic:
            continue
        if t in BUTTONS and BUTTONS[t] in buttons:
            b = buttons[BUTTONS[t]]
            p = b["picture"]
            png = "%s_%d.png" % (os.path.basename(p["gm1"])[:-4], p["index"])
            if os.path.exists(os.path.join("docs", "research", "shc_wiki", "ui", png)):
                out["units"][str(t)] = {"picture": "shc_wiki/ui/" + png, "source": "build-menu button %s (%s picture %d)"
                                        % (BUTTONS[t], p["gm1"], p["picture_1based"])}
                continue
        sid = (u.get("values") or {}).get("DAT_SPRITE_ID")
        if sid is None:
            continue
        try:
            gm1 = gm_file(exe, sid)
        except ValueError:
            continue
        path = os.path.join(game, *gm1.split("/"))
        if not os.path.exists(path):
            continue
        if gm1 == "gm/body_peasant.gm1" and u["code_name"] != "UT_PEASANT":
            # crow and seagull carry the peasant's file number (units.json DAT_SPRITE_ID 18 + n) - a peasant there would mislead
            print("skipped", t, u["code_name"], gm1)
            continue
        png = os.path.join(OUT_DIR, "%s.png" % u["code_name"].lower())
        try:
            strip(toolkit, path, png, [[0]], PALETTE)
        except Exception as e:  # a file the toolkit cannot read: no picture, and said so
            print("no picture", t, gm1, e)
            continue
        out["units"][str(t)] = {"picture": os.path.relpath(png, os.path.join("docs", "research")).replace("\\", "/"),
                                "source": "%s picture 1 (index 0, direction 0), palette %d" % (gm1, PALETTE)}
        print(t, u["code_name"], gm1)
    io.open(os.path.join(D, "unit_portraits.json"), "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print(len(out["units"]), "pictures")


if __name__ == "__main__":
    main(*sys.argv[1:])
