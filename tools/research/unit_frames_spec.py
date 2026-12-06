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


# walking and running pictures: all seven units set walk mode field_0x30_animRelated 0x10, and updateUnits draws that mode
WALK_SRC = ("updateUnits @ 00579300 lines 652-658: gfxNumber = facing + animationSheetFrameOffset + field234 * 8 (walk mode "
            "field_0x30_animRelated 0x10, set by %s); field234 + 1 per move, 0..15 (lines 573-577)")
# when a unit takes the running sheet (animationSheetFrameOffset 0x81) - read by hand in its Update function, 06.12.2026 (EN, DE)
RUN_WHEN = {
    22: ("Runs while moving (states 2, US_MOVE_TO_DESTINATION, US_APPEAR|US_IDLEUnk) when moveInstructionSpeedDelayTracker and "
         "movementRunUpTime are 0, isRallyingUnk of its tribe is 0 and isMatchingSpeed is off; otherwise it walks "
         "(UpdateCrusaderArcher lines 199-232).",
         "Rennt beim Bewegen (Zustände 2, US_MOVE_TO_DESTINATION, US_APPEAR|US_IDLEUnk), wenn moveInstructionSpeedDelayTracker und "
         "movementRunUpTime 0 sind, isRallyingUnk seines tribe 0 ist und isMatchingSpeed aus ist; sonst läuft er "
         "(UpdateCrusaderArcher Zeilen 199-232)."),
    24: ("Runs in US_MOVE_TO_DESTINATION only with a target unit (movementType_OR_targetUnitID not 0) and when "
         "moveInstructionSpeedDelayTracker and movementRunUpTime are 0 (UpdateSpearman lines 494-515); state 3 always runs "
         "(lines 238-241).",
         "Rennt in US_MOVE_TO_DESTINATION nur mit einer Zieleinheit (movementType_OR_targetUnitID nicht 0) und wenn "
         "moveInstructionSpeedDelayTracker und movementRunUpTime 0 sind (UpdateSpearman Zeilen 494-515); Zustand 3 rennt immer "
         "(Zeilen 238-241)."),
    26: ("Runs in US_MOVE_TO_DESTINATION when moveInstructionSpeedDelayTracker and movementRunUpTime are 0 - with a target unit "
         "always, without one only when isMatchingSpeed is off and, in game mode GM_SOLITARY, an enemy is at most 0xc0 micro steps "
         "away (closestEnemyMicroDistance) (UpdateMaceman lines 400-425).",
         "Rennt in US_MOVE_TO_DESTINATION, wenn moveInstructionSpeedDelayTracker und movementRunUpTime 0 sind - mit Zieleinheit "
         "immer, ohne nur bei ausgeschaltetem isMatchingSpeed und, im Spielmodus GM_SOLITARY, mit einem Gegner höchstens 0xc0 "
         "Mikroschritte entfernt (closestEnemyMicroDistance) (UpdateMaceman Zeilen 400-425)."),
    28: ("Runs (stateBasedSpeed 2) in US_MOVE_TO_DESTINATION when moveInstructionSpeedDelayTracker and movementRunUpTime are 0 "
         "and isMatchingSpeed is off (UpdateKnight lines 160-185); in US_APPEAR it shows the running pictures whenever "
         "moveInstructionSpeedDelayTracker is 0, but with stateBasedSpeed 0 (lines 562-568).",
         "Rennt (stateBasedSpeed 2) in US_MOVE_TO_DESTINATION, wenn moveInstructionSpeedDelayTracker und movementRunUpTime 0 "
         "sind und isMatchingSpeed aus ist (UpdateKnight Zeilen 160-185); in US_APPEAR zeigt er die Rennbilder, sobald "
         "moveInstructionSpeedDelayTracker 0 ist, aber mit stateBasedSpeed 0 (Zeilen 562-568)."),
}
# the knight's rider while walking or running: updateUnits @ 00579300 lines 663-681 - imageIDUnk = gfxNumber (the same number in
# the rider file), + 0x80 for an even unit number that runs at a target unit in the last 16 steps of its path, + 0x270 for an odd
# unit number (key, offset, rider add, EN head, EN title, DE title, EN what, DE what)
KNIGHT_RIDER = [
    ("walk", "0x1", 0, "Walk", "walking pictures + rider", "Laufbilder + Reiter",
     "Rider of a knight with an even unit number (DAT_CurrentUnitSlotID & 1 = 0).",
     "Reiter eines Ritters mit gerader Einheitennummer (DAT_CurrentUnitSlotID & 1 = 0)."),
    ("run", "0x81", 0, "Run", "running pictures + rider", "Rennbilder + Reiter",
     "Rider of a knight with an even unit number (DAT_CurrentUnitSlotID & 1 = 0).",
     "Reiter eines Ritters mit gerader Einheitennummer (DAT_CurrentUnitSlotID & 1 = 0)."),
    ("run_charge", "0x81", 0x80, "Run", "running pictures + rider at the end of an attack run",
     "Rennbilder + Reiter am Ende eines Angriffsritts",
     "Rider + 0x80: even unit number, stateBasedSpeed not 0, a target unit (movementType_OR_targetUnitID not 0 or targetingType "
     "UIT_UNIT_ATTACK_UNIT) and at most 16 steps left on its path (currentIndexInPathPlan >= totalSizeOfPathPlan - 16); the rider "
     "swings his sword (looked at by eye 06.12.2026).",
     "Reiter + 0x80: gerade Einheitennummer, stateBasedSpeed nicht 0, eine Zieleinheit (movementType_OR_targetUnitID nicht 0 oder "
     "targetingType UIT_UNIT_ATTACK_UNIT) und höchstens 16 Schritte Weg übrig (currentIndexInPathPlan >= totalSizeOfPathPlan - 16); "
     "der Reiter holt mit dem Schwert aus (per Auge angesehen 06.12.2026)."),
    ("walk_odd", "0x1", 0x270, "Walk", "walking pictures + rider (odd unit number)", "Laufbilder + Reiter (ungerade Einheitennummer)",
     "Rider + 0x270: every knight with an odd unit number (DAT_CurrentUnitSlotID & 1 = 1) - the second rider look, with a banner "
     "(looked at by eye 06.12.2026).",
     "Reiter + 0x270: jeder Ritter mit ungerader Einheitennummer (DAT_CurrentUnitSlotID & 1 = 1) - das zweite Aussehen des Reiters, "
     "mit Fahne (per Auge angesehen 06.12.2026)."),
    ("run_odd", "0x81", 0x270, "Run", "running pictures + rider (odd unit number)", "Rennbilder + Reiter (ungerade Einheitennummer)",
     "Rider + 0x270: every knight with an odd unit number (DAT_CurrentUnitSlotID & 1 = 1) - the second rider look, with a banner "
     "(looked at by eye 06.12.2026).",
     "Reiter + 0x270: jeder Ritter mit ungerader Einheitennummer (DAT_CurrentUnitSlotID & 1 = 1) - das zweite Aussehen des Reiters, "
     "mit Fahne (per Auge angesehen 06.12.2026)."),
]
# climbing a ladderman's ladder: updateClimbing @ 0054bfc0 line 61 sets state 0x68, whose case sets the sheet offset; unitClimbing
# @ 0054c1c0 lines 130-145: gfxNumber = offset + table[field219 / 8] * 8 - 8 + facing, field219 + 1 per update and back to 0 after
# 0x5f (lines 60-66) - 12 table values (index 0..11), 8 updates each; one round per climbingState, the climb ends at climbingState 5
CLIMB = [("climb_up", "ANIM_Frames_Shared_UnitClimbingUp", "Climb up a ladder", "Leiter hinauf"),
         ("climb_down", "ANIM_Frames_Shared_UnitClimbingDown", "Climb down a ladder", "Leiter hinab")]
# what the pictures at the climbing offset show for a unit that may not climb (looked at by eye)
CLIMB_EYE = {23: ("they show the crossbow being spanned on the ground, not climbing (looked at by eye 06.12.2026)",
                  "sie zeigen das Spannen der Armbrust am Boden, kein Klettern (per Auge angesehen 06.12.2026)")}
CLIMB_STEPS = 12  # source: unitClimbing @ 0054c1c0 lines 60-66, 130-141 - field219 0..0x5f, index field219 / 8 = 0..11
CLIMB_TICKS = 8  # source: unitClimbing @ 0054c1c0 lines 130-141 - the index moves on every 8 updates of field219
CLIMB_WHAT = ("Climbing a ladderman's ladder (state 0x68, updateClimbing @ 0054bfc0 line 61): one round of 12 pictures per "
              "climbingState, the climb ends at climbingState 5 or earlier when the height check of unitClimbing @ 0054c1c0 lines "
              "77-83 sets 5; how many rounds a wall takes: not measured.",
              "Klettern auf der Leiter eines Leiterträgers (Zustand 0x68, updateClimbing @ 0054bfc0 Zeile 61): eine Runde aus 12 "
              "Bildern je climbingState, das Klettern endet bei climbingState 5 oder früher, wenn die Höhenprüfung von unitClimbing "
              "@ 0054c1c0 Zeilen 77-83 die 5 setzt; wie viele Runden eine Mauer braucht: nicht gemessen.")
CLIMB_TICKS_NOTE = ("one picture every 8 updates: picture = table[field219 / 8], field219 + 1 per update (unitClimbing @ 0054c1c0 "
                    "lines 60-62, 130-145)",
                    "ein Bild alle 8 Aktualisierungen: Bild = Tabelle[field219 / 8], field219 + 1 je Aktualisierung (unitClimbing "
                    "@ 0054c1c0 Zeilen 60-62, 130-145)")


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
        walk_lines = [code[:m.start()].count("\n") + 1 for m in re.finditer(r"animationSheetFrameOffset = 1;", code)]
        moves = [{"key": "walk", "states": ["US_MOVE_TO_DESTINATION"], "head": "Walk", "title": "walking pictures",
                  "what": "walking pictures", "kind": "walk", "offset": "0x1",
                  "source": (WALK_SRC % entry["function"]) + "; animationSheetFrameOffset 1 while walking (lines %s)"
                  % ", ".join(map(str, walk_lines))}]
        # running: the function sets animationSheetFrameOffset 0x81 (second walking sheet, pictures 128-255; checker 06.12.2026)
        run_lines = [code[:m.start()].count("\n") + 1 for m in re.finditer(r"animationSheetFrameOffset = 0x81;", code)]
        if run_lines:
            de_lines["Run"] = "Rennen"
            de_lines["running pictures"] = "Rennbilder"
            en_w, de_w = RUN_WHEN[t]
            de_lines[en_w] = de_w
            moves.append({"key": "run", "states": ["US_MOVE_TO_DESTINATION"], "head": "Run", "title": "running pictures",
                          "what": en_w, "kind": "walk", "offset": "0x81",
                          "source": (WALK_SRC % entry["function"]) + "; animationSheetFrameOffset 0x81 while running (lines %s)"
                          % ", ".join(map(str, run_lines))})
        if entry["code_name"] == "UT_E_KNIGHT" and entry["top_gm1"]:
            # the rider rides along in every walking and running picture (updateUnits lines 663-681); the strips without rider go
            by_key = {m["key"]: m for m in moves}
            moves = []
            for key, off, add, head, en_t, de_t, en_w, de_w in KNIGHT_RIDER:
                de_lines[en_t] = de_t
                de_lines[en_w] = de_w
                m = dict(by_key["walk" if off == "0x1" else "run"], key=key, title=en_t,
                         what=en_w if key != "run" else by_key["run"]["what"] + " " + en_w)
                if key == "run":
                    de_lines[m["what"]] = de_lines[by_key["run"]["what"]] + " " + de_w
                m["top"] = {"gm1": entry["top_gm1"], "add": hex(add),
                            "source": "updateUnits @ 00579300 lines 663-681: imageIDUnk = gfxNumber%s, drawn over the horse by "
                                      "renderUnits @ 004e7810 lines 215-234" % ((" + %s" % hex(add)) if add else "")}
                moves.append(m)
            de_lines.pop(by_key["run"]["what"], None)  # the knight's page shows the running text only with the rider sentence
        anims[0:0] = moves
        # climbing a ladder (state 0x68): only units whose Update function has that case and whose DAT_UNIT_CLIMB is 1 - the value
        # goes to unitCanClimb (setUnitValues @ 0053b8e0 lines 52-53), which the path finder gets (setDestinationForUnit @ 0053d3d0
        # lines 77, 98); the crossbowman has the case but 0 there, and its pictures at that offset show another animation
        climb = next((re.search(r"animationSheetFrameOffset = (0x[0-9a-f]+);", b) for lab, _, b in states(code) if lab == "0x68"), None)
        if climb and by_type[t]["values"].get("DAT_UNIT_CLIMB") != 1:
            seen_en, seen_de = CLIMB_EYE.get(t, ("what they show: not looked at", "was sie zeigen: nicht angesehen"))
            line = next(ln for lab, ln, _ in states(code) if lab == "0x68")
            entry["climb_note"] = [
                "%s has the ladder case 0x68 (line %d, sheet offset %s), but DAT_UNIT_CLIMB is 0: the path finder gives it no ladder "
                "(unitCanClimb, setUnitValues @ 0053b8e0 lines 52-53, setDestinationForUnit @ 0053d3d0 lines 77, 98) - so no "
                "climbing strip; the pictures at that offset: %s." % (fn, line, climb.group(1), seen_en),
                "%s hat den Leiter-Zweig 0x68 (Zeile %d, Bildversatz %s), aber DAT_UNIT_CLIMB ist 0: die Wegsuche gibt ihm keine "
                "Leiter (unitCanClimb, setUnitValues @ 0053b8e0 Zeilen 52-53, setDestinationForUnit @ 0053d3d0 Zeilen 77, 98) - darum "
                "kein Kletter-Streifen; die Bilder bei diesem Versatz: %s." % (fn, line, climb.group(1), seen_de)]
            climb = None
        if climb:
            o = int(climb.group(1), 16)
            de_lines[CLIMB_WHAT[0]] = CLIMB_WHAT[1]
            de_lines[CLIMB_TICKS_NOTE[0]] = CLIMB_TICKS_NOTE[1]
            line = next(ln for lab, ln, _ in states(code) if lab == "0x68")
            for key, table, en_h, de_h in CLIMB:
                de_lines[en_h] = de_h
                anims.append({"key": key, "states": ["0x68"], "head": en_h, "title": "table %s" % table, "what": CLIMB_WHAT[0],
                              "kind": "table", "gfx_base": hex(o - 8), "table": table, "facing": True, "step": 8,
                              "play_steps": CLIMB_STEPS, "ticks": CLIMB_TICKS, "ticks_note": CLIMB_TICKS_NOTE[0],
                              "source": "%s line %d: state 0x68 sets animationSheetFrameOffset %s; unitClimbing @ 0054c1c0 lines "
                                        "143-145: gfxNumber = %s + table * 8 - 8 + facing" % (entry["function"], line, climb.group(1),
                                                                                              climb.group(1))})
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
