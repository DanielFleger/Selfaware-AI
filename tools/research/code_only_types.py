"""Building types that exist in the code but have no section of their own on the wiki page (plan step 4 'code only', Daniel
06.12.2026 17:26 "Ja, weiter").

For every BuildingType (types.json) that is neither a page in buildings_spec.json nor shown there as a built-along part, this
collects what the code and the game files say (built-along parts are listed too, with the building they belong to), without interpretation: the game's help section title (help_texts.json,
DAT_BuildingHelpArray), health and cost (DAT_BUILDING_HP, DAT_BUILDING_COST), map picture start (DAT_Building_Sprite_ID_Array_1 / sheet),
and the functions of the export that name the type (one pass over all function files).

Call: python tools/research/code_only_types.py <export dir (with functions/ and types.json)>
Writes data/research/shc_wiki/code_only_types.json.
"""

import glob
import io
import json
import os
import re
import sys

R = os.path.join("data", "research")


def dump():
    out = {}
    for line in io.open(os.path.join(R, "worker_states", "data_dump.txt"), encoding="utf-8"):
        m = re.match(r"DAT_\w+\.(?:\w+\.)*?(\w+) @\S+ \S+ len=\d+ : (.*)$", line.strip())
        if m and re.fullmatch(r"[-\d ]+", m.group(2)):
            out[m.group(1)] = [int(v) for v in m.group(2).split()]
    return out


def main(export):
    # two type lists in types.json disagree at many numbers (checker 06.12.2026: 82/83 swapped in the first) - show both names
    tj = json.load(io.open(os.path.join(export, "types.json"), encoding="utf-8"))
    lists = {}
    for e in tj:
        p = e.get("path", "")
        for key in ("/BuildingType", "/BuildingType_jtde"):
            if p.endswith(key):
                lists[key] = {int(v): k for k, v in re.findall(r"	(BT_[A-Z0-9_]+): (\d+)", e["definition"])}
    main_l, alt_l = lists["/BuildingType"], lists["/BuildingType_jtde"]
    bts = {bt: main_l.get(bt) or alt_l.get(bt) for bt in set(main_l) | set(alt_l)}
    # what the game itself makes of a type: convertBuildingTypeToCommandBuildingType @ 00409930 (type -> build-menu command)
    conv = json.load(io.open(os.path.join(export, "functions", "00409930.json"), encoding="utf-8"))["pseudocode"]
    to_cmd = {}
    for m in re.finditer(r"((?:case BT_[A-Z0-9_]+:\s*)+)return (M_MAPPER_[A-Z0-9_]+);", conv):
        for n in re.findall(r"case (BT_[A-Z0-9_]+):", m.group(1)):
            to_cmd[n] = m.group(2)
    # siege engines that the Engineer's guild section already shows with their Liga cost (units.json origin cost_source)
    units = json.load(io.open(os.path.join(R, "shc_wiki", "units.json"), encoding="utf-8"))
    us = units["units"] if isinstance(units["units"], list) else list(units["units"].values())
    at_guild = set()
    for u in us:
        m = re.search(r"DAT_BUILDING_COST\[(\d+) \* 5", (u.get("origin") or {}).get("cost_source") or "")
        if m:
            at_guild.add(int(m.group(1)))
    spec = json.load(io.open(os.path.join(R, "shc_wiki", "buildings_spec.json"), encoding="utf-8"))["buildings"]
    pages = {b["bt"] for b in spec.values()}
    parts = {}
    for name, b in spec.items():
        for p in b.get("parts", []):
            parts.setdefault(p["bt"], []).append(name)
    # build-menu commands that convert INTO the type (byte table of convertCommandBuildingTypeToBuildingType, mapper_types.json)
    mt = json.load(io.open(os.path.join(R, "shc_wiki", "mapper_types.json"), encoding="utf-8"))["by_mapper"]
    from_cmd = {}
    for k, v in mt.items():
        from_cmd.setdefault(v.get("bt"), []).append(k)
    help_ = json.load(io.open(os.path.join(R, "shc_wiki", "help_texts.json"), encoding="utf-8"))["buildings"]
    d = dump()
    cost = d["DAT_BUILDING_COST"]
    names_of = {bt: {main_l.get(bt), alt_l.get(bt)} - {None} for bt in bts}
    users = {n: [] for bt in bts for n in names_of[bt]}
    for f in glob.glob(os.path.join(export, "functions", "*.json")):
        fd = json.load(io.open(f, encoding="utf-8"))
        names = set(re.findall(r"(?<![A-Z_])(BT_[A-Z0-9_]+)\b", fd.get("pseudocode") or ""))
        for n in names:
            if n in users:
                users[n].append("%s @ %s" % ((fd.get("name") or "?").split("::")[-1], os.path.basename(f)[:-5]))
    out = []
    for bt in sorted(bts):
        if bt in pages or bt == 0:
            continue
        n = bts[bt]
        h = help_.get(str(bt)) or {}
        used_by = sorted({u for name in names_of[bt] for u in users.get(name, [])})
        out.append({
            "bt": bt, "code": n, "code_main": main_l.get(bt), "code_other": alt_l.get(bt),
            "command": to_cmd.get(main_l.get(bt)) if main_l.get(bt) else None,
            "at_guild": bt in at_guild,
            "from_commands": sorted(from_cmd.get(bt, [])),
            "help_section": h.get("section"),
            "shown_as_part_of": parts.get(bt),
            "help_title": {"en": h["en"][0], "de": h["de"][0] if h.get("de") else h["en"][0]} if h.get("en") else None,
            "help_source": h.get("source"),
            "hp": d["DAT_BUILDING_HP"][bt] if bt < len(d["DAT_BUILDING_HP"]) else None,
            "cost": cost[bt * 5: bt * 5 + 5] if bt * 5 + 5 <= len(cost) else None,
            "sprite": [d["DAT_Building_Sprite_ID_Array_1"][bt], d["DAT_Building_SpriteSheet_ID_Array_1"][bt]]
            if bt < len(d["DAT_Building_Sprite_ID_Array_1"]) else None,
            "used_by": used_by,
        })
    res = {"_about": __doc__.split("\n\n")[0], "types": out}
    p = os.path.join(R, "shc_wiki", "code_only_types.json")
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)
    for t in out:
        print(t["bt"], t["code"], t["shown_as_part_of"], t["help_title"] and t["help_title"]["de"], t["hp"], t["cost"], len(t["used_by"]))


if __name__ == "__main__":
    main(*sys.argv[1:])
