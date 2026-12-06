"""Draft of the animation spec per fighting unit (stage H, Daniel 06.12.2026 20:19 "Ja, anfangen"): reads Update<Unit> from the
engine-knowledge export and writes, per unit type, which picture file it uses and which animation table and picture base each state
reads - the same format as data/research/worker_states/frames_spec.json, so tools/research/worker_frames.py can cut the strips.

It is a DRAFT reader: the picture base numbers stand in several code forms and walking / dying run through shared code, so every
unit is checked by hand against the code before it goes on the page (data/research/worker_states/unit_frames_spec.json "checked").

- picture file: DAT_SPRITE_ID[type] (units.json) = index into the game's GM file name table in the exe; the names stand 1000 bytes
  apart, index 18 = "body_archer" (measured 06.12.2026: 35 = body_ladder_bearer, 42 = body_swordsman match GM_BODY_* in types.json)
- per state ("case US_..."): every animation table read into a variable and the base number added to that variable * 8
  ("facing + 0xNNN + iVar * 8"); the picture shown when the table ends ("facing + 0xNNN;" in the "< 1" branch) as end_gfx

Call: python tools/research/unit_frames_spec.py <exe> <functions dir> <type,type,...>
Writes data/research/worker_states/unit_frames_draft.json.
"""

import io
import json
import os
import re
import sys

GM_NAME_FILE_OFFSET_18 = 0x764428  # source: measured in the base exe 06.12.2026, "body_archer" = GM index 18 (types.json GM_BODY_ARCHER)
GM_NAME_STRIDE = 1000  # source: measured 06.12.2026 - body_woodcutter (19) stands 0x3e8 bytes after body_archer (18)
GM_FIRST = 18  # source: the index of the measured name above
UPDATE = {22: "UpdateCrusaderArcher", 23: "UpdateCrossbowman", 24: "UpdateSpearman", 25: "UpdatePikeman", 26: "UpdateMaceman",
          27: "UpdateSwordsman", 28: "UpdateKnight"}  # source: function names in the engine-knowledge export


def gm_file(exe, sprite_id):
    at = GM_NAME_FILE_OFFSET_18 + (sprite_id - GM_FIRST) * GM_NAME_STRIDE
    name = exe[at: exe.index(b"\0", at)].decode("ascii")
    return "gm/%s.gm1" % name


def states(code):
    """(case label, first line, block text) per 'case' of the main state switch."""
    lines = code.splitlines()
    out, cur, start, buf = [], None, 0, []
    for i, l in enumerate(lines):
        m = re.match(r"\s*case (US_[A-Za-z0-9_|]+|0x[0-9a-f]+|\d+):", l)
        if m:
            if cur:
                out.append((cur, start, "\n".join(buf)))
            cur, start, buf = m.group(1), i + 1, []
        elif cur:
            buf.append(l)
    if cur:
        out.append((cur, start, "\n".join(buf)))
    return out


def joined(block):
    """The decompiler wraps long lines; join a line with the next when the statement goes on (no ';', '{' or '}' at its end)."""
    out, cur, start = [], "", None
    for i, l in enumerate(block.splitlines()):
        s = l.strip()
        if start is None:
            start = i
        cur = (cur + ("" if cur.endswith(".") else " ") + s).strip()
        if not s or s.endswith((";", "{", "}")) or s.startswith(("if", "else", "case", "switch", "/*")):
            out.append((start, cur))
            cur, start = "", None
    if cur:
        out.append((start, cur))
    return out


TABLE_READ = re.compile(r"(\w+) = (?:\(int\)\(char\))?DAT_UnitPropertiesDefinedData\.(?:\w+\.)*?(\w+)\s*\[")
# the picture can go to gfxNumber (the body) or to imageIDUnk (a second layer from another file, e.g. the knight's rider -
# renderUnits @ 004e7810 lines 215-234 draws it when graphicSize > 1); the formula may first go into a variable
GFX = re.compile(r"(gfxNumber|imageIDUnk) = (.*?);")
VIA = re.compile(r"(iVar\d+) = ([^;=]*facingDirectionMapOrientationCorrected[^;]*\* 8|iVar\d+ \+ (?:0x[0-9a-f]+|\d+));")


def anims_of(block, first_line, layered=False):
    """Per table read: the picture formula of the next gfxNumber assignment within 40 statements - with the facing and * 8
    ('facing + 0xB + v * 8', facing True, step 8) or without ('v + 0xB', facing False, step 1)."""
    res = []
    stmts = joined(block)
    for k, (i, st) in enumerate(stmts):
        m = TABLE_READ.search(st)
        if not m:
            continue
        table = m.group(2)
        found, end, pending = {}, None, {}
        # variables that carry the facing (checker 06.12.2026: "iVar13 = facing; gfx = iVar13 + 0x281 + v * 8", and in the end branch
        # "gfx = iVar13 + 0x289" - the end picture, never the base)
        facing_vars = set(re.findall(r"(iVar\d+) = [^;=*]*facingDirectionMapOrientationCorrected[^;*]*;", block))
        for _, st2 in stmts[k + 1: k + 40]:
            if layered and TABLE_READ.search(st2):
                break  # two-layer units: the next table read starts the next animation (else variants share a formula)
            v = VIA.search(st2)
            if v:
                pending[v.group(1)] = v.group(2)
                continue
            # a jump to a shared label ("iVar = iVar + base; goto LAB_x;" ... "LAB_x: gfxNumber = iVar;", checker 06.12.2026): follow it
            j = re.search(r"goto (LAB_[0-9a-f]+);", st2)
            if j and pending:
                at = block.find(j.group(1) + ":")
                if at >= 0:
                    tail = block[at: at + 600]
                    gj = GFX.search(tail)
                    if gj and gj.group(2).strip() in pending:
                        st2 = "%s = %s;" % (gj.group(1), gj.group(2).strip())
            g0 = GFX.search(st2)
            if g0 and "* 8" not in g0.group(2) and re.fullmatch(r"\s*(iVar\d+) \+ (0x[0-9a-f]+|\d+)\s*", g0.group(2)) and \
                    re.match(r"\s*(iVar\d+)", g0.group(2)).group(1) in facing_vars:
                end = end or re.search(r"0x[0-9a-f]+|\d+$", g0.group(2).strip()).group(0)
                continue
            g = GFX.search(st2)
            if not g:
                continue
            target, expr = g.group(1), g.group(2)
            layer = "top" if target == "imageIDUnk" else "body"
            if layer in found:
                continue
            if expr.strip() in pending:
                expr = pending[expr.strip()]
            const = re.findall(r"0x[0-9a-f]+|\b\d{3,}\b", expr)
            const = [c if c.startswith("0x") else hex(int(c)) for c in const]
            if "* 8" in expr and const:
                found[layer] = (const[0], "facingDirection" in expr or any(fv in expr for fv in facing_vars), 8)
            elif const and re.search(r"iVar\d+ \+ (0x|\d)|animationFrame \+ (0x|\d)", expr):
                found[layer] = (const[0], False, 1)
            elif const and end is None and "facingDirection" in expr:
                end = const[0]
            if len(found) == 2:
                break
        if not found:
            found["body"] = (None, None, None)
        for layer, (base, facing, step) in found.items():
            res.append({"table": table, "gfx_base": base, "facing": facing, "step": step, "end_gfx": end, "layer": layer,
                        "line": first_line + i + 1})
    return res


# readable names per state (EN, DE) for the page; the code name stays in the text
STATE_NAMES = {"US_IDLEUnk": ("Stand", "Stehen"), "US_MELEE_ATTACK": ("Melee attack", "Nahkampf"),
               "US_MELEE_ATTACK_WALL": ("Hit a wall or building", "Mauer oder Gebäude angreifen"),
               "US_RELOAD_WEAPONUnk": ("Reload", "Nachladen"), "US_AIM_WEAPONUnk": ("Aim", "Zielen"),
               "US_FIRE_WEAPONUnk": ("Shoot (spearmen: wait)", "Schießen (Lanzenträger: Warten)"), "US_DEATH_01": ("Die", "Sterben"), "US_DEATH_02": ("Die", "Sterben"),
               "US_DEATH_03": ("Die", "Sterben"), "US_STONE_DEATH_03": ("Die", "Sterben"), "US_SIT_DOWNUnk": ("Sit (down, sitting, up)", "Sitzen (Hinsetzen, Sitzen, Aufstehen)"),
               "US_STAND_UPUnk": ("Stand up", "Aufstehen"), "US_LOOK_AROUNDUnk": ("Look around", "Umsehen"), "US_DIG": ("Dig", "Graben"),
               "US_MOVE_TO_DESTINATION": ("Walk", "Laufen")}


def names_for(state):
    en, de = STATE_NAMES.get(state, ("State %s" % state, "Zustand %s" % state))
    return en, de


def main(exe_path, fdir, types):
    exe = open(exe_path, "rb").read()
    units = json.load(io.open(os.path.join("data", "research", "shc_wiki", "units.json"), encoding="utf-8"))["units"]
    units = units if isinstance(units, list) else list(units.values())
    by_type = {u["type"]: u for u in units}
    index = {}
    for f in os.listdir(fdir):
        if f.endswith(".json"):
            d = json.load(io.open(os.path.join(fdir, f), encoding="utf-8"))
            index[d["name"].split("::")[-1]] = (f[:-5], d.get("pseudocode", ""))
    out = {"_about": __doc__.split("\n\n")[0], "units": {}}
    spec = {}
    de_lines = {}
    for t in [int(x) for x in types.split(",")]:
        fn = UPDATE[t]
        addr, code = index[fn]
        sid = by_type[t]["values"]["DAT_SPRITE_ID"]
        entry = {"unit_type": t, "code_name": by_type[t]["code_name"], "sprite_id": sid, "gm1": gm_file(exe, sid),
                 "function": "%s @ %s" % (fn, addr), "states": []}
        layered = bool(re.search("gmIDUnk = ", code))
        for label, line, block in states(code):
            a = anims_of(block, line, layered)
            sp = re.search(r"animationSpeed = (\d+);", block)
            off = re.search(r"animationSheetFrameOffset = (0x[0-9a-f]+|\d+);", block)
            if a or (off and label == "US_MOVE_TO_DESTINATION"):
                entry["states"].append({"state": label, "line": line, "anims": a, "anim_speed": int(sp.group(1)) if sp else None,
                                        "walk_offset": off.group(1) if off else None})
        # a second picture layer (rider): the file the function puts into gmIDUnk
        top_gm = re.search(r"gmIDUnk = (0x[0-9a-f]+|\d+);", code)
        entry["top_gm1"] = gm_file(exe, int(top_gm.group(1), 0)) if top_gm else None
        out["units"][str(t)] = entry
        # the spec for tools/research/worker_frames.py: one table animation per (state, table) with a base, plus walking;
        # a top-layer picture (rider) rides on the body animation of the same state - the same table first, else the state's first
        anims, seen = [], set()
        for s in entry["states"]:
            bodies = [a for a in s["anims"] if a["gfx_base"] and a["layer"] == "body"]
            tops = [a for a in s["anims"] if a["gfx_base"] and a["layer"] == "top"]
            pairs = {}
            for tp in tops:
                mate = next((b for b in bodies if b["table"] == tp["table"]), bodies[0] if bodies else None)
                if mate is not None and entry["top_gm1"]:
                    pairs.setdefault(id(mate), []).append(tp)
            expanded = []
            for b in bodies:
                for tp in pairs.get(id(b), [None]):
                    expanded.append((b, tp))
            for a, tp in expanded:
                if (s["state"], a["table"], tp["table"] if tp else None) in seen:
                    continue
                seen.add((s["state"], a["table"], tp["table"] if tp else None))
                key = re.sub(r"[^a-z0-9]+", "_", ("%s_%s%s" % (s["state"], a["table"], ("_" + tp["table"]) if tp else "")).lower()).strip("_")
                en_n, de_n = names_for(s["state"])
                de_lines[en_n] = de_n
                an = {"key": key, "states": [s["state"]], "head": en_n, "title": "table %s" % a["table"],
                      "what": "table %s" % a["table"], "kind": "table",
                      "gfx_base": a["gfx_base"], "table": a["table"], "anim_speed": s["anim_speed"],
                      "facing": bool(a["facing"]), "step": a["step"],
                      "source": "%s line %d (state %s from line %d)" % (entry["function"], a["line"], s["state"], s["line"])}
                if tp:
                    an["top"] = {"gm1": entry["top_gm1"], "gfx_base": tp["gfx_base"], "table": tp["table"], "facing": bool(tp["facing"]),
                                 "step": tp["step"], "source": "%s line %d (imageIDUnk, drawn over the body by renderUnits @ 004e7810 "
                                 "lines 215-234)" % (entry["function"], tp["line"])}
                    an["title"] = an["what"] = "table %s + rider %s" % (a["table"], tp["table"])
                anims.append(an)
        de_lines["Walk"] = "Laufen"
        de_lines["walking pictures"] = "Laufbilder"
        anims.insert(0, {"key": "walk", "states": ["US_MOVE_TO_DESTINATION"], "head": "Walk", "title": "walking pictures",
                         "what": "walking pictures", "kind": "walk", "offset": "0x1",
                         "source": "walking pictures: facing + animationSheetFrameOffset (1 when walking) + step * 8, frames_spec _rules walk"})
        spec[entry["code_name"]] = {"gm1": entry["gm1"], "palette": 2, "sprite_id": sid, "unit_type": t, "anims": anims}
        print(t, entry["gm1"], len(entry["states"]), "states,",
              sum(1 for s in entry["states"] for a in s["anims"] if a["gfx_base"]), "with base,",
              sum(1 for s in entry["states"] for a in s["anims"] if not a["gfx_base"]), "without")
    p = os.path.join("data", "research", "worker_states", "unit_frames_draft.json")
    io.open(p, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    base = json.load(io.open(os.path.join("data", "research", "worker_states", "frames_spec.json"), encoding="utf-8"))
    sp = os.path.join("data", "research", "worker_states", "unit_frames_spec.json")
    io.open(sp, "w", encoding="utf-8").write(json.dumps({"_about": "DRAFT from tools/research/unit_frames_spec.py - check by hand",
                                                           "_rules": base["_rules"], "workers": spec}, ensure_ascii=False, indent=1))
    # German heads for the page: added to data/research/shc_wiki/de.json "exact" where missing (text insert, the file keeps its form)
    dp = os.path.join("data", "research", "shc_wiki", "de.json")
    txt = io.open(dp, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in txt else "\n"
    have = json.loads(txt)["exact"]
    new = [(k, v) for k, v in sorted(de_lines.items()) if k not in have]
    anchor = '  "2. Ruins (map editor)": "2. Ruinen (Karteneditor)",'
    if new:
        txt = txt.replace(anchor, anchor + "".join(nl + "  %s: %s," % (json.dumps(k, ensure_ascii=False), json.dumps(v, ensure_ascii=False))
                                                      for k, v in new), 1)
        io.open(dp, "w", encoding="utf-8", newline="").write(txt)
    print(p, sp, "de added:", len(new))


if __name__ == "__main__":
    main(*sys.argv[1:])
