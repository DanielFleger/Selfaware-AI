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
          27: "UpdateSwordsman", 28: "UpdateKnight",
          # batch 3 (06.12.2026): the Arabian fighters; the fire ballista (77, UpdateFireBallista) has no state switch - batch 4
          70: "UpdateArabianArcher", 71: "UpdateSlave", 72: "UpdateSlinger", 73: "UpdateAssassin", 74: "UpdateHorseArcher",
          75: "UpdateArabianSwordsman", 76: "UpdateFireThrower",
          # batch 4 (06.12.2026): the remaining people, then the siege engines
          5: "UpdateTunneler", 29: "UpdateLadderman", 30: "UpdateEngineer", 37: "UpdateMonk", 55: "UpdateLord", 60: "UpdateShield",
          39: "UpdateCatapult", 40: "UpdateTrebuchet", 41: "UpdateMangonel", 58: "UpdateSiegeTower", 59: "UpdateBatteringRam",
          61: "UpdateBallista", 77: "UpdateFireBallista"}  # source: function names in the engine-knowledge export


def gm_file(exe, sprite_id):
    at = GM_NAME_FILE_OFFSET_18 + (sprite_id - GM_FIRST) * GM_NAME_STRIDE
    name = exe[at: exe.index(b"\0", at)].decode("ascii")
    return "gm/%s.gm1" % name


def states(code, with_shared=False):
    """(case label, first line, block text) per 'case' of the main state switch. Case labels that fall through to the next one
    (no code of their own, e.g. 'case US_DEATH_02: case US_STONE_DEATH_01: ... case US_STONE_DEATH_03:') share its block: with
    with_shared the tuple gets a fourth item, the earlier labels (checker 06.12.2026: they stood only under the last label)."""
    lines = code.splitlines()
    out, cur, start, buf, shared = [], None, 0, [], []
    for i, l in enumerate(lines):
        m = re.match(r"\s*case (US_[A-Za-z0-9_|]+|0x[0-9a-f]+|\d+):", l)
        if m:
            if cur:
                if not any(x.strip() and not x.strip().startswith("/*") for x in buf):
                    shared.append(cur)  # no code of its own: falls through
                else:
                    out.append((cur, start, "\n".join(buf), shared))
                    shared = []
            cur, start, buf = m.group(1), i + 1, []
        elif cur:
            buf.append(l)
    if cur:
        out.append((cur, start, "\n".join(buf), shared))
    return out if with_shared else [o[:3] for o in out]


def state_enum(fdir):
    """value -> name of the unit states: the enum in types.json that holds 'US_MOVE_TO_DESTINATION: 101'."""
    t = io.open(os.path.join(fdir, os.pardir, "types.json"), encoding="utf-8").read()
    at = t.index("US_MOVE_TO_DESTINATION: 101")
    seg = t[t.rfind('"definition"', 0, at): t.find('"}', at)]
    return {int(v): k for k, v in re.findall(r"(US_[A-Za-z0-9_]+): (\d+) comment", seg)}


def states_by_if(code, enum=None, hand=()):
    """For Update functions without a state switch (tunneler, lord; batch 4, 06.12.2026): the code is a chain of tests on a
    variable that holds the unit's own state. Each test 'if (UVarN == US_...)' starts a block that runs to the next one - so a
    table read gets the state of the nearest test above it. Checker 06.12.2026 (ROT 3, 4): only tests on the unit's OWN state
    count (UpdateLord line 724 tests the state of the attacked unit); 'if (V != X) { ... }' starts a block for X right after its
    closing brace (UpdateLord 612 -> 941 the wall attack, UpdateTunneler 328 -> 635 US_AIM_WEAPONUnk); the state also comes back
    from checkIfCitizenUnitIsAliveBasedOnState @ 00530fd0 in the upper half of its result (the function loads state.generic,
    line 9; UpdateLord lines 625-628: 0x6a = US_MELEE_ATTACK); hand: (1-based line, state, shared labels, why) for branches
    without any test (an 'else' after the death tests). Same tuple form as states(code, with_shared=True)."""
    lines = code.splitlines()
    svars = set(re.findall(r"(UVar\d+) = [^;=]*state\.generic;", code))
    for v in re.findall(r"(uVar\d+) = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState", code):
        svars |= set(re.findall(r"(sVar\d+) = \(short\)\(\(uint6\)%s >> 0x20\);" % v, code))
    names = "|".join(sorted(svars)) or "UVar_none"
    eq = re.compile(r"\b(%s) == (US_[A-Za-z0-9_|]+|0x[0-9a-f]+)\b" % names)
    ne = re.compile(r"^\s*if \((%s) != (US_[A-Za-z0-9_|]+|0x[0-9a-f]+)\) \{\s*$" % names)
    enum = enum or {}

    def named(x):
        return enum.get(int(x, 16), x) if x.startswith("0x") else x

    events = {}  # 0-based line -> (state, shared labels, the line belongs to the block)
    for i, l in enumerate(lines):
        m = eq.search(l)
        if m:
            events[i] = (named(m.group(2)), [], False)
        m = ne.match(l)
        if m:
            depth, j = 0, i
            while j < len(lines):
                depth += lines[j].count("{") - lines[j].count("}")
                if depth <= 0 and j > i:
                    break
                j += 1
            if j + 1 < len(lines) and j + 1 not in events:
                events[j + 1] = (named(m.group(2)), [], True)
    for ln, state, also, _why in hand:
        events[ln - 1] = (state, list(also), True)
    out, cur, start, buf, also = [], None, 0, [], []
    for i, l in enumerate(lines):
        if i in events:
            if cur:
                out.append((cur, start, "\n".join(buf), also))
            cur, also, incl = events[i]
            # the block text starts after the line 'start' (1-based): a test line stays out, an else part keeps its first line
            start, buf = (i, [l]) if incl else (i + 1, [])
        elif cur:
            buf.append(l)
    if cur:
        out.append((cur, start, "\n".join(buf), also))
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
# also the pointer form "*(int *)((int)&DAT_UnitsState.units[0].gfxNumber + iVar16) = iVar15 + 0x188;" (UpdateEngineer line 280)
GFX = re.compile(r"(gfxNumber|imageIDUnk)(?: \+ iVar\d+\))? = (.*?);")
VIA = re.compile(r"(iVar\d+) = ([^;=]*facingDirectionMapOrientationCorrected[^;]*\* 8|iVar\d+ \+ (?:0x[0-9a-f]+|\d+));")


def anims_of(block, first_line, layered=False, whole=None):
    """Per table read: the picture formula of the next gfxNumber assignment within 40 statements - with the facing and * 8
    ('facing + 0xB + v * 8', facing True, step 8) or without ('v + 0xB', facing False, step 1). whole: the whole function, where
    a 'goto LAB_x' may land in another state's code (the shared end of the deaths, 06.12.2026)."""
    res = []
    stmts = joined(block)
    for k, (i, st) in enumerate(stmts):
        m = TABLE_READ.search(st)
        if not m:
            continue
        var, table = m.group(1), m.group(2)
        # a branch on the aim height right before the read: "if (sVarN == X)" with sVarN = jugglerCount (set by acquireShootTarget
        # @ 0054b0d0 lines 151-166) - the archer's and crossbowman's aim / fire variants (06.12.2026)
        variant = None
        jvars = set(re.findall(r"(sVar\d+) = [^;=]*\.jugglerCount;", block))
        for _, prev in reversed(stmts[max(0, k - 3): k]):
            c = re.search(r"if \((sVar\d+) == (-?\d+)\)", prev)
            if c and c.group(1) in jvars:
                variant = c.group(2)
                break
        found, end, pending, consts, shifts = {}, None, {}, {}, {}
        # variables that carry the facing (checker 06.12.2026: "iVar13 = facing; gfx = iVar13 + 0x281 + v * 8", and in the end branch
        # "gfx = iVar13 + 0x289" - the end picture, never the base)
        facing_vars = set(re.findall(r"(iVar\d+) = [^;=*]*facingDirectionMapOrientationCorrected[^;*]*;", block))
        # the opposite direction: "iVarS = iVarF + 4; if (7 < iVarS) iVarS = iVarF - 4; gfx = iVarS + base + frame * 8" (DEATH_02 of
        # archer, spearman, maceman, checker 06.12.2026) - the sheet row is (facing + 4) mod 8
        shift_vars = set(re.findall(r"(iVar\d+) = (?:%s) \+ 4;" % "|".join(sorted(facing_vars)), block)) if facing_vars else set()
        # one-layer units look further: a chain of ten alternative reads ends in one shared formula 80 statements on (the
        # engineer's standing tables, UpdateEngineer lines 200-281)
        for k2 in range(k + 1, min(len(stmts), k + (40 if layered else 80))):
            st2, stop_after = stmts[k2][1], False
            if layered and TABLE_READ.search(st2):
                # two-layer units: the next table read starts the next animation (else variants share a formula). But the two
                # branches of a rider pick ("even unit number: rider table A, else rider table B") end in one shared
                # "imageIDUnk = iVar;" after both (UpdateKnight lines 79-101, 263-285; 06.12.2026): look ahead for it
                # The same holds for a chain of alternative reads into the same variable with one formula after it (the
                # assassin's four standing tables, UpdateAssassin lines 84-106); a read into another variable ends the search.
                ahead = None
                if not found and TABLE_READ.search(st2).group(1) == var:
                    for _, st3 in stmts[k2 + 1: k2 + 40]:
                        tr = TABLE_READ.search(st3)
                        if tr and tr.group(1) != var:
                            break
                        gp = GFX.search(st3)
                        if gp:
                            e3 = gp.group(2).strip()
                            if e3 in pending or re.search(r"\b%s\b" % re.escape(var), e3):
                                ahead = "%s = %s;" % (gp.group(1), e3)
                                break
                if not ahead:
                    break
                st2, stop_after = ahead, True
            v = VIA.search(st2)
            if v:
                pending[v.group(1)] = v.group(2)
                continue
            # the base put into a variable first ("iVar14 = 0x269; goto LAB_x;" ... "gfx = facing + iVar14 + -8 + frame * 8", the
            # maceman's melee by substate, 06.12.2026)
            cv = re.fullmatch(r"(?:LAB_[0-9a-f]+: )?(iVar\d+) = (0x[0-9a-f]+|\d+);", st2.strip())
            if cv:
                consts[cv.group(1)] = cv.group(2)
                continue
            # a jump to a shared label: follow it to the first picture assignment there, when that uses the waiting variable
            # ("iVar = iVar + base; goto LAB_x;" ... "LAB_x: gfxNumber = iVar;", checker 06.12.2026) or a frame value times the
            # step ("iVar = table[..]; goto LAB_x;" ... "LAB_x: ... gfxNumber = facing + base + iVar * 8;", the crossbowman's aim /
            # fire); the label may stand above the jump or in another state's code
            j = re.search(r"goto (LAB_[0-9a-f]+);", st2)
            if j:
                src_code = whole or block
                at = src_code.find(j.group(1) + ":")
                if at >= 0:
                    for _, s3 in joined(src_code[at: at + 900]):
                        if TABLE_READ.search(s3):
                            break  # the label starts another table's animation (the knight's horse after the rider)
                        gj = GFX.search(s3)
                        if gj:
                            ej = gj.group(2).strip()
                            if ej in pending or re.search(r"\* [48]\b", ej):
                                st2 = "%s = %s;" % (gj.group(1), ej)
                            break
            g0 = GFX.search(st2)
            # an end picture is "facingVar + const"; the table's own variable + const is the frame formula, even when the same
            # variable carries the facing elsewhere in the block (UpdateEngineer line 708 vs. 729, batch 4)
            if g0 and "* 8" not in g0.group(2) and re.fullmatch(r"\s*(iVar\d+) \+ (0x[0-9a-f]+|\d+)\s*", g0.group(2)) and \
                    re.match(r"\s*(iVar\d+)", g0.group(2)).group(1) in facing_vars and \
                    re.match(r"\s*(iVar\d+)", g0.group(2)).group(1) != var:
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
            for cvar, cval in consts.items():
                expr = re.sub(r"\b%s\b" % cvar, cval, expr)
            const = re.findall(r"0x[0-9a-f]+|\b\d{3,}\b", expr)
            const = [c if c.startswith("0x") else hex(int(c)) for c in const]
            if const and re.search(r"\+ -8\b", expr):
                const[0] = hex(int(const[0], 16) - 8)  # "base + -8 + frame * 8": the picture of frame 1 is base
            neg = re.search(r"\+ -(\d+) \+", expr)
            if not const and neg and "* 8" in expr and len(set(re.findall(r"iVar\d+", expr)) - facing_vars) <= 1:
                # a small negative base with no other variable: "facing + -7 + frame * 8" (UpdateLord line 411)
                const = [hex(-int(neg.group(1)))]
            if "* 8" in expr and const:
                found[layer] = (const[0], "facingDirection" in expr or any(fv in expr for fv in facing_vars), 8)
                if any(re.search(r"\b%s\b" % sv, expr) for sv in shift_vars):
                    shifts[layer] = 4
            elif "* 4" in expr and "/ 2" in expr and const:
                # four directions: "facing / 2 + base + frame * 4" (the spearman's and maceman's waiting, 06.12.2026)
                found[layer] = (const[0], True, 4)
            elif const and re.search(r"iVar\d+ \+ (0x|\d)|animationFrame \+ (0x|\d)", expr):
                found[layer] = (const[0], False, 1)
            elif const and end is None and "facingDirection" in expr:
                end = const[0]
            if len(found) == 2 or stop_after:
                break
        if not found and pending and whole:
            # a chain of state tests ends each branch with "iVar = iVar + base;" and assigns the picture once after the whole chain
            # (UpdateTunneler lines 541-560, batch 4): look after the block in the whole function
            after = "\n".join(whole.splitlines()[first_line + block.count("\n"):])
            for _, st3 in joined(after)[:150]:  # the tunneler's shared assignment stands 74 lines on (line 628)
                gp = GFX.search(st3)
                if gp and gp.group(2).strip() in pending:
                    e3 = pending[gp.group(2).strip()]
                    c3 = re.findall(r"0x[0-9a-f]+|\b\d{3,}\b", e3)
                    if c3:
                        found["body" if gp.group(1) == "gfxNumber" else "top"] = (
                            c3[0] if c3[0].startswith("0x") else hex(int(c3[0])), "* 8" in e3, 8 if "* 8" in e3 else 1)
                    break
        if not found:
            found["body"] = (None, None, None)
        for layer, (base, facing, step) in found.items():
            res.append({"table": table, "gfx_base": base, "facing": facing, "step": step, "end_gfx": end, "layer": layer,
                        "facing_shift": shifts.get(layer, 0),
                        "line": first_line + i + 1, "aim_height": variant})
    return res


# readable names per state (EN, DE) for the page; the code name stays in the text
STATE_NAMES = {"US_IDLEUnk": ("Stand", "Stehen"), "US_MELEE_ATTACK": ("Melee attack", "Nahkampf"),
               "US_MELEE_ATTACK_WALL": ("Hit a wall or building", "Mauer oder Gebäude angreifen"),
               "US_RELOAD_WEAPONUnk": ("Reload", "Nachladen"), "US_AIM_WEAPONUnk": ("Aim", "Zielen"),
               "US_FIRE_WEAPONUnk": ("Shoot", "Schießen"), "US_DEATH_01": ("Die", "Sterben"), "US_DEATH_02": ("Die", "Sterben"),
               "US_DEATH_03": ("Die", "Sterben"), "US_STONE_DEATH_03": ("Die", "Sterben"), "US_SIT_DOWNUnk": ("Sit (down, sitting, up)", "Sitzen (Hinsetzen, Sitzen, Aufstehen)"),
               "US_STAND_UPUnk": ("Stand up", "Aufstehen"), "US_LOOK_AROUNDUnk": ("Look around", "Umsehen"), "US_DIG": ("Dig", "Graben"),
               "US_MOVE_TO_DESTINATION": ("Walk", "Laufen"),
               "US_ASSASSIN_THROWING_HOOK": ("Throw the hook", "Haken werfen"),
               "US_ASSASSIN_CLIMBING_UP": ("Climb up the wall", "Mauer hochklettern"),
               "US_ASSASSIN_START_CLIMBING_DOWN": ("Start climbing down", "Abstieg beginnen")}
# a state code name means something else in some Update functions (checker 06.12.2026, ROT 5: neither the tunneler nor the lord
# shoots) - (unit type, state) -> (EN, DE), read in the code
STATE_NAMES_UNIT = {
    (24, "US_FIRE_WEAPONUnk"): ("Wait", "Warten"),  # UpdateSpearman lines 462-487: the wait tables, no shot
    (5, "US_FIRE_WEAPONUnk"): ("Wait (table by unit number)", "Warten (Tabelle nach Einheitennummer)"),  # UpdateTunneler 329-363
    (5, "US_AIM_WEAPONUnk"): ("Wait (table by substate)", "Warten (Tabelle nach substate)"),  # UpdateTunneler 635-681
    (5, "US_STAND_UPUnk"): ("Dig in (sound FX_DIG1)", "Eingraben (Ton FX_DIG1)"),  # UpdateTunneler 171-199
    (55, "US_FIRE_WEAPONUnk"): ("Gestures (table by substate 0-4)", "Gesten (Tabelle nach substate 0-4)"),  # UpdateLord 280-358
}
# branches without any state test, read by hand (unit type) -> [(1-based first line, state, shared labels, why)]
STATE_LINES = {5: [(571, "US_STONE_DEATH_03", ["US_DEATH_02", "US_STONE_DEATH_01", "US_STONE_DEATH_02"],
                    "UpdateTunneler lines 571-626: the else part after US_DEATH_01 / US_DEATH_03 runs for the states that "
                    "checkIfCitizenUnitIsAliveBasedOnState @ 00530fd0 counts as dying, 0x6f-0x74 (lines 10-12)")]}
# texts for single animations, read by hand (unit type, table) -> (EN, DE); batch 3, 06.12.2026
_HOOK = ("Throwing the hook at a wall %s (assassinHeightDifference, UpdateAssassin lines 585-598); picture = facing + 0x1b9 + "
         "frame * 8 (line 606).", "Hakenwurf an eine Mauer %s (assassinHeightDifference, UpdateAssassin Zeilen 585-598); Bild = "
         "Richtung + 0x1b9 + Einzelbild * 8 (Zeile 606).")
_WAIT4 = ("%s Four directions: picture = facing / 2 + %s + frame * 4 (%s); sheet row r is shown for directions 2r and 2r + 1. "
          "Outside GM_SKIRMISH_AND_MULTIPLAYER the unit first turns toward signpostIDs[0] (%s).",
          "%s Vier Richtungen: Bild = Richtung / 2 + %s + Einzelbild * 4 (%s); Blattzeile r gilt für die Richtungen 2r und 2r + 1. "
          "Außerhalb von GM_SKIRMISH_AND_MULTIPLAYER dreht sich die Einheit zuerst zu signpostIDs[0] (%s).")
EXTRA_WHAT = {
    (24, "field103_0x1e48"): (_WAIT4[0] % ("The unit's fixedRng & 1 = 0 picks this table (UpdateSpearman lines 467-471), 1 the "
                                           "other one.", "0x1dd", "lines 485-487", "lines 462-466"),
                              _WAIT4[1] % ("fixedRng & 1 = 0 der Einheit wählt diese Tabelle (UpdateSpearman Zeilen 467-471), 1 "
                                           "die andere.", "0x1dd", "Zeilen 485-487", "Zeilen 462-466")),
    (24, "field102_0x1e20"): (_WAIT4[0] % ("The unit's fixedRng & 1 = 1 picks this table (UpdateSpearman lines 472-476), 0 the "
                                           "other one.", "0x1dd", "lines 485-487", "lines 462-466"),
                              _WAIT4[1] % ("fixedRng & 1 = 1 der Einheit wählt diese Tabelle (UpdateSpearman Zeilen 472-476), 0 "
                                           "die andere.", "0x1dd", "Zeilen 485-487", "Zeilen 462-466")),
    (26, "field49_0x132c"): (_WAIT4[0] % ("Both values of fixedRng & 1 read this table (UpdateMaceman lines 221-228).", "0x15d",
                                          "lines 236-238", "lines 216-220"),
                             _WAIT4[1] % ("Beide Werte von fixedRng & 1 lesen diese Tabelle (UpdateMaceman Zeilen 221-228).",
                                          "0x15d", "Zeilen 236-238", "Zeilen 216-220")),
    (73, "field156_0x2dac"): (_HOOK[0] % "lower than 0x46", _HOOK[1] % "niedriger als 0x46"),
    (73, "field157_0x2df4"): (_HOOK[0] % "from 0x46 to 0x9f high", _HOOK[1] % "von 0x46 bis 0x9f Höhe"),
    (73, "field158_0x2e4c"): (_HOOK[0] % "0xa0 or higher", _HOOK[1] % "ab 0xa0 Höhe"),
    (73, "field160_0x2ed8"): (
        "Climbing up the rope. The game draws the rope from gm/assasin_rope.gm1 (7 pictures, counted in the file 06.12.2026) "
        "before the assassin, so he stands in front of it (renderUnits @ 004e7810 lines 202-214), at a point of its own "
        "(field325_0x41c, field326_0x420 minus the height) and only in five of the eight directions (renderAssassinClimbingOverlay "
        "@ 004e2630 lines 22-33): picture 7 for a wall lower than 0x46, 6 under 100, 5 under 0x82, 4 under "
        "0xa0, 3 under 0xbe, 2 under 0xd2, else 1 (imageIDUnk, UpdateAssassin lines 647-664) - not laid into the strip. The climb "
        "ends when its count of climbing steps (field323_0x418, animation steps outside 10-16, lines 682-687) reaches the wall "
        "height - 0x23 (lines 689-699).",
        "Klettern am Seil. Das Seil aus gm/assasin_rope.gm1 (7 Bilder, in der Datei gezählt 06.12.2026) zeichnet das Spiel vor dem "
        "Meuchelmörder, er steht also davor (renderUnits @ 004e7810 Zeilen 202-214), an einem eigenen Punkt (field325_0x41c, "
        "field326_0x420 minus der Höhe) und nur in fünf der acht Richtungen (renderAssassinClimbingOverlay @ 004e2630 Zeilen "
        "22-33): Bild 7 bei einer Mauer niedriger als 0x46, 6 unter 100, 5 unter 0x82, 4 unter 0xa0, 3 unter "
        "0xbe, 2 unter 0xd2, sonst 1 (imageIDUnk, UpdateAssassin Zeilen 647-664) - nicht in den Streifen gelegt. Das Klettern "
        "endet, wenn die Zahl der Kletterschritte (field323_0x418, Animationsschritte außerhalb 10-16, Zeilen 682-687) die "
        "Mauerhöhe - 0x23 erreicht (Zeilen 689-699)."),
    (73, "field159_0x2eb0"): (
        "Starting to climb down; then the assassin slides down the rope (US_ASSASSIN_CLIMBING_DOWN, UpdateAssassin lines 729-782) "
        "with one still picture, (facing + 4) mod 8 + 0x291, and the rope picture by height, 4 height units per update until under "
        "0x1f.",
        "Beginn des Abstiegs; danach rutscht der Meuchelmörder am Seil hinab (US_ASSASSIN_CLIMBING_DOWN, UpdateAssassin Zeilen "
        "729-782) mit einem festen Bild, (Richtung + 4) mod 8 + 0x291, und dem Seilbild je Höhe, 4 Höheneinheiten je "
        "Aktualisierung, bis unter 0x1f."),
}


# walking and running pictures: all seven units set walk mode field_0x30_animRelated 0x10, and updateUnits draws that mode
WALK_SRC = ("updateUnits @ 00579300 lines 652-658: gfxNumber = facing + animationSheetFrameOffset + field234 * 8 (walk mode "
            "field_0x30_animRelated 0x10, set by %s); field234 + 1 per move, 0..15 (lines 573-577)")
WALK_SRC_8 = ("updateUnits @ 00579300 lines 613-626: gfxNumber = facing + animationSheetFrameOffset + field231 * 8 (walk mode "
              "field_0x30_animRelated 8, set by %s); field231 + 2 per move, 0..14 - every second picture of the 16 (lines 583-587)")
# a walk that sets a stateBasedSpeed of its own (a move every calculatedMovementSpeed + stateBasedSpeed + moveDelay + 1 ticks)
WALK_STATE_SPEED = {74: (2, "UpdateHorseArcher @ 0057ab50 lines 133-154: 2 while moveInstructionSpeedDelayTracker is 0 and "
                            "isMatchingSpeed is off; -1 (the unit stands, walk mode 0) while the tracker is over 0x46; else 0"),
                    # checker 06.12.2026 (ROT 6): these walks set stateBasedSpeed 1, read again by me
                    71: (1, "UpdateSlave @ 00571c00 lines 380-399: 1 from line 380, kept while moveInstructionSpeedDelayTracker is 0 "
                            "and isMatchingSpeed is off; 0 with isMatchingSpeed or a tracker under 0x47; -1 (stands) from 0x47"),
                    5: (1, "UpdateTunneler @ 0054e6c0 lines 684-697: 1 when moveInstructionSpeedDelayTracker and "
                           "movementRunUpTime are 0 and isMatchingSpeed is off; else 0")}
# the horse archer (batch 3, 06.12.2026): rider while riding, and the shooting that HorseArcher_DoShooting draws (EN, DE)
HARCHER_RIDE = ("Rider: the horse's picture number from the rider file while he does not shoot (updateUnits @ "
                "00579300 lines 620-625); he rides with stateBasedSpeed 2 when moveInstructionSpeedDelayTracker is 0 and no group "
                "speed holds him (UpdateHorseArcher lines 133-155).",
                "Reiter: die Bildnummer des Pferdes aus der Reiter-Datei, solange er nicht schießt "
                "(updateUnits @ 00579300 Zeilen 620-625); er reitet mit stateBasedSpeed 2, wenn moveInstructionSpeedDelayTracker 0 "
                "ist und kein Gruppentempo ihn hält (UpdateHorseArcher Zeilen 133-155).")
HARCHER_SHOOT = [("shoot_1", "ANIM_Frames_HorseArcher_Shooting_1", "Shoot 1/3", "Schießen 1/3"),
                 ("shoot_2", "ANIM_Frames_HorseArcher_Shooting_2", "Shoot 2/3", "Schießen 2/3"),
                 ("shoot_3", "ANIM_Frames_HorseArcher_Shooting_3", "Shoot 3/3", "Schießen 3/3")]
HARCHER_SHOOT_WHAT = (
    "The rider shoots in three parts (horseArcherShootingVariation 4, 5, 6; HorseArcher_DoShooting @ 00575820 lines 57-103), "
    "animationSpeed 1 (line 20); he turns to the target on his own (lines 22-53) - the strips show him in the horse's direction. "
    "Standing (US_RELOAD_WEAPONUnk) the horse shows one still picture, 0x151 + facing (lines 81-84); while riding it keeps its "
    "walking pictures, since updateUnits lines 620-625 leave the rider alone during the shot.",
    "Der Reiter schießt in drei Teilen (horseArcherShootingVariation 4, 5, 6; HorseArcher_DoShooting @ 00575820 Zeilen 57-103), "
    "animationSpeed 1 (Zeile 20); er dreht sich selbst zum Ziel (Zeilen 22-53) - die Streifen zeigen ihn in Richtung des Pferdes. "
    "Im Stehen (US_RELOAD_WEAPONUnk) zeigt das Pferd ein festes Bild, 0x151 + Richtung (Zeilen 81-84); im Ritt behält es seine "
    "Laufbilder, weil updateUnits Zeilen 620-625 den Reiter während des Schusses in Ruhe lassen.")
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
         "always; without one when isMatchingSpeed is off, and in game mode GM_SOLITARY only with an enemy at most 0xc0 micro "
         "steps away (closestEnemyMicroDistance), in other game modes regardless of the distance (UpdateMaceman lines 400-425).",
         "Rennt in US_MOVE_TO_DESTINATION, wenn moveInstructionSpeedDelayTracker und movementRunUpTime 0 sind - mit Zieleinheit "
         "immer; ohne, wenn isMatchingSpeed aus ist, und im Spielmodus GM_SOLITARY nur mit einem Gegner höchstens 0xc0 "
         "Mikroschritte entfernt (closestEnemyMicroDistance), in anderen Spielmodi unabhängig vom Abstand (UpdateMaceman Zeilen "
         "400-425)."),
    28: ("Runs (stateBasedSpeed 2) in US_MOVE_TO_DESTINATION when moveInstructionSpeedDelayTracker and movementRunUpTime are 0 "
         "and isMatchingSpeed is off (UpdateKnight lines 160-185); in US_APPEAR it shows the running pictures whenever "
         "moveInstructionSpeedDelayTracker is 0, but with stateBasedSpeed 0 (lines 562-568).",
         "Rennt (stateBasedSpeed 2) in US_MOVE_TO_DESTINATION, wenn moveInstructionSpeedDelayTracker und movementRunUpTime 0 "
         "sind und isMatchingSpeed aus ist (UpdateKnight Zeilen 160-185); in US_APPEAR zeigt er die Rennbilder, sobald "
         "moveInstructionSpeedDelayTracker 0 ist, aber mit stateBasedSpeed 0 (Zeilen 562-568)."),
    70: ("Runs while moving (states 2, US_MOVE_TO_DESTINATION, US_APPEAR|US_IDLEUnk) when moveInstructionSpeedDelayTracker and "
         "movementRunUpTime are 0, isRallyingUnk of its tribe is 0 and isMatchingSpeed is off; otherwise it walks "
         "(UpdateArabianArcher lines 114-138).",
         "Rennt beim Bewegen (Zustände 2, US_MOVE_TO_DESTINATION, US_APPEAR|US_IDLEUnk), wenn moveInstructionSpeedDelayTracker und "
         "movementRunUpTime 0 sind, isRallyingUnk seines tribe 0 ist und isMatchingSpeed aus ist; sonst läuft er "
         "(UpdateArabianArcher Zeilen 114-138)."),
    72: ("Runs while moving (states 2, US_MOVE_TO_DESTINATION, US_APPEAR|US_IDLEUnk) when moveInstructionSpeedDelayTracker and "
         "movementRunUpTime are 0, isRallyingUnk of its tribe is 0 and isMatchingSpeed is off; otherwise it walks "
         "(UpdateSlinger lines 97-121).",
         "Rennt beim Bewegen (Zustände 2, US_MOVE_TO_DESTINATION, US_APPEAR|US_IDLEUnk), wenn moveInstructionSpeedDelayTracker und "
         "movementRunUpTime 0 sind, isRallyingUnk seines tribe 0 ist und isMatchingSpeed aus ist; sonst läuft er "
         "(UpdateSlinger Zeilen 97-121)."),
    5: ("Runs in state US_LOOK_AROUNDUnk (on the way to its dig site; afterwards US_STAND_UPUnk) when movementRunUpTime is 0, "
        "with stateBasedSpeed 1; otherwise it walks (UpdateTunneler lines 141-159).",
        "Rennt im Zustand US_LOOK_AROUNDUnk (auf dem Weg zur Grabstelle; danach US_STAND_UPUnk), wenn movementRunUpTime 0 ist, "
        "mit stateBasedSpeed 1; sonst läuft er (UpdateTunneler Zeilen 141-159)."),
    30: ("Runs in state US_STAND_UPUnk|US_IDLEUnk when it carries nothing (resourceToDeposit 0, UpdateEngineer lines 622-628), and "
         "always in US_STAND_UPUnk|US_RELOAD_WEAPONUnk on the way to a building (lines 805-830); both with stateBasedSpeed 1 (line "
         "830 writes the field at manningEngineerRef - 0x56, which is stateBasedSpeed by the Unit offsets in types.json).",
         "Rennt im Zustand US_STAND_UPUnk|US_IDLEUnk, wenn er nichts trägt (resourceToDeposit 0, UpdateEngineer Zeilen 622-628), und "
         "immer in US_STAND_UPUnk|US_RELOAD_WEAPONUnk auf dem Weg zu einem Gebäude (Zeilen 805-830); beides mit stateBasedSpeed 1 "
         "(Zeile 830 schreibt das Feld bei manningEngineerRef - 0x56, laut den Unit-Versätzen in types.json stateBasedSpeed)."),
    37: ("Runs in US_MOVE_TO_DESTINATION only with a target unit (movementType_OR_targetUnitID not 0) and when "
         "moveInstructionSpeedDelayTracker and movementRunUpTime are 0, with stateBasedSpeed 1 (UpdateMonk lines 148-163).",
         "Rennt in US_MOVE_TO_DESTINATION nur mit einer Zieleinheit (movementType_OR_targetUnitID nicht 0) und wenn "
         "moveInstructionSpeedDelayTracker und movementRunUpTime 0 sind, mit stateBasedSpeed 1 (UpdateMonk Zeilen 148-163)."),
    55: ("Shows the running pictures on the way in US_IDLEUnk: offset 0x81 - local_10 (UpdateLord line 108) with movementSpeed 2 "
         "(line 110 writes the field at manningEngineerRef + 0x38, movementSpeed by the Unit offsets in types.json) and "
         "stateBasedSpeed 0 (line 51). A lord with unknownLordTypeBasedMissionSpecificValue_01 = 1 gets picture file 0xcd and "
         "local_10 = 0x80 - he walks (lines 60-63).",
         "Zeigt auf dem Weg in US_IDLEUnk die Rennbilder: Versatz 0x81 - local_10 (UpdateLord Zeile 108) mit movementSpeed 2 "
         "(Zeile 110 schreibt das Feld bei manningEngineerRef + 0x38, laut den Unit-Versätzen in types.json movementSpeed) und "
         "stateBasedSpeed 0 (Zeile 51). Ein Burgherr mit unknownLordTypeBasedMissionSpecificValue_01 = 1 bekommt die Bilddatei "
         "0xcd und local_10 = 0x80 - er läuft (Zeilen 60-63)."),
    73: ("Shows the running pictures in US_MOVE_TO_DESTINATION when moveInstructionSpeedDelayTracker is 0 and an enemy is closer "
         "than 0xc1 micro steps (closestEnemyMicroDistance) - but with stateBasedSpeed 0, so not faster (UpdateAssassin lines "
         "120-140).",
         "Zeigt in US_MOVE_TO_DESTINATION die Rennbilder, wenn moveInstructionSpeedDelayTracker 0 ist und ein Gegner näher als 0xc1 "
         "Mikroschritte ist (closestEnemyMicroDistance) - aber mit stateBasedSpeed 0, also nicht schneller (UpdateAssassin Zeilen "
         "120-140)."),
}
# the unit stands instead of walking while the move delay is long
STAND_HOLD = ("Walking: animationSheetFrameOffset 1. While moveInstructionSpeedDelayTracker is 0x47 or more the unit does not move: "
              "stateBasedSpeed -1 and walk mode 0, so neither walking nor running pictures (%s line %d).",
              "Laufen: animationSheetFrameOffset 1. Solange moveInstructionSpeedDelayTracker 0x47 oder mehr ist, bewegt sich die "
              "Einheit nicht: stateBasedSpeed -1 und Gangart 0, also weder Lauf- noch Rennbilder (%s Zeile %d).")
# the Team-Liga changes the running check of two units: code_abgleich.json (data/research/auge_plan/lauf_s_20261103) shows a jump
# ("e9 ...") in place of the first compare of the check (checker 06.12.2026, read again by me) - (address, EN, DE)
RUN_LIGA = {
    24: ("0055e044", "Team-Liga: there the game jumps into the Liga's own code at the first compare of this check (UpdateSpearman "
                     "0055e044, line 500; code_abgleich.json, run lauf_s_20261103); the running-units module lets spearmen run "
                     "(see the speed above) - what the Liga code decides exactly: not read.",
         "Team-Liga: dort springt das Spiel beim ersten Vergleich dieser Abfrage in eigenen Liga-Code (UpdateSpearman 0055e044, "
         "Zeile 500; code_abgleich.json, Lauf lauf_s_20261103); das Modul running-units lässt Lanzenträger rennen (siehe Tempo "
         "oben) - was der Liga-Code genau entscheidet: nicht gelesen."),
    26: ("00560b4f", "Team-Liga: there the game jumps into the Liga's own code at the first compare of this check (UpdateMaceman "
                     "00560b4f, lines 407-411; code_abgleich.json, run lauf_s_20261103); the running-units module lets macemen run "
                     "(see the speed above) - what the Liga code decides exactly: not read.",
         "Team-Liga: dort springt das Spiel beim ersten Vergleich dieser Abfrage in eigenen Liga-Code (UpdateMaceman 00560b4f, "
         "Zeilen 407-411; code_abgleich.json, Lauf lauf_s_20261103); das Modul running-units lässt Streitkolbenkämpfer rennen "
         "(siehe Tempo oben) - was der Liga-Code genau entscheidet: nicht gelesen."),
    # checker 06.12.2026 (ROT 8): 00573182 "CMP word ptr [ESI + 0x1388808],CX" - 0x1388808 - DAT_UnitsState 0x138854c = 0x2bc =
    # movementRunUpTime (types.json); the slinger's only movementRunUpTime check is line 102
    72: ("00573182", "Team-Liga: there the game jumps into the Liga's own code at the movementRunUpTime compare of this check "
                     "(UpdateSlinger 00573182, line 102; code_abgleich.json, run lauf_s_20261103) - what the Liga code decides "
                     "there: not read.",
         "Team-Liga: dort springt das Spiel beim Vergleich mit movementRunUpTime in eigenen Liga-Code (UpdateSlinger 00573182, "
         "Zeile 102; code_abgleich.json, Lauf lauf_s_20261103) - was der Liga-Code dort entscheidet: nicht gelesen."),
}
# the states in which the unit takes the running sheet (RUN_WHEN, read in the code; checker 06.12.2026, GELB 5: the run strip
# stood under US_MOVE_TO_DESTINATION for every unit)
RUN_STATES = {22: ["2", "US_MOVE_TO_DESTINATION", "US_APPEAR|US_IDLEUnk"], 70: ["2", "US_MOVE_TO_DESTINATION", "US_APPEAR|US_IDLEUnk"],
              72: ["2", "US_MOVE_TO_DESTINATION", "US_APPEAR|US_IDLEUnk"], 24: ["US_MOVE_TO_DESTINATION", "3"],
              28: ["US_MOVE_TO_DESTINATION", "US_APPEAR"], 5: ["US_LOOK_AROUNDUnk"], 30: ["US_STAND_UPUnk|US_IDLEUnk",
              "US_STAND_UPUnk|US_RELOAD_WEAPONUnk"], 55: ["US_IDLEUnk"]}
LIGA_FILE = os.path.join("data", "research", "auge_plan", "lauf_s_20261103", "code_abgleich.json")


def liga_note(fn, path=LIGA_FILE):
    """(EN, DE) note on the Team-Liga changes inside the unit's Update function, from code_abgleich.json (each instruction whose
    bytes differ in the running Liga game; e9 = a jump into the Liga's own code, 90 = removed) - checker 06.12.2026, GELB 9."""
    rows = next((f for f in json.load(io.open(path, encoding="utf-8")) if f["funktion"] == fn), None)
    if not rows:
        return None
    parts = []
    for z in rows["zeilen"]:
        new = z["speicher"]
        how = ("jump into Liga code", "Sprung in Liga-Code") if new.startswith("e9") else (
            ("removed", "entfernt") if set(new) == {"9", "0"} else ("bytes %s" % new, "Bytes %s" % new))
        parts.append(("%s %s (%s)" % (z["adresse"], z["befehl"], how[0]), "%s %s (%s)" % (z["adresse"], z["befehl"], how[1])))
    return ("Team-Liga: %d of %d instructions of %s differ in the Liga game (code_abgleich.json, run lauf_s_20261103): %s - what "
            "they change in the animations: not read." % (rows["abweichend"], rows["befehle_gesamt"], fn,
                                                          "; ".join(p[0] for p in parts)),
            "Team-Liga: %d von %d Befehlen von %s weichen im Liga-Spiel ab (code_abgleich.json, Lauf lauf_s_20261103): %s - was "
            "sie an den Animationen ändern: nicht gelesen." % (rows["abweichend"], rows["befehle_gesamt"], fn,
                                                                "; ".join(p[1] for p in parts)))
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
# the table names come from the decompiler and stand the wrong way round (checker 06.12.2026, read again by me): the code takes
# "...ClimbingUp" (12..1) for climbingDirection 1, where the height falls (updateClimbing @ 0054bfc0 lines 44-58: - 0x28, and the
# target is the bottom position, lines 85-91; unitClimbing lines 67-70: - 0xf per round) - so that one is climbing down
CLIMB = [("climb_up", "ANIM_Frames_Shared_UnitClimbingDown", "Climb up a ladder", "Leiter hinauf"),
         ("climb_down", "ANIM_Frames_Shared_UnitClimbingUp", "Climb down a ladder", "Leiter hinab")]
# melee strikes that change their table per strike (substate 0-3, + 1 after each strike) - read by hand, 06.12.2026 (EN, DE)
MELEE_ORDER = {
    25: ("Each strike takes the next substate 0-3: field42_0x11f8, field41_0x11d4, field42_0x11f8, field43_0x1214 (UpdatePikeman "
         "lines 595-634). The picture base follows the height of the target's tile (lines 581-594: own height minus target height): "
         "0x123 when the target stands more than 0xf higher, 0x163 at about the same height (-0xf to 0xf), 0x1a3 when it stands 0x10 "
         "or more lower; picture = facing + base - 8 + frame * 8 (lines 623-625).",
         "Jeder Hieb nimmt den nächsten substate 0-3: field42_0x11f8, field41_0x11d4, field42_0x11f8, field43_0x1214 (UpdatePikeman "
         "Zeilen 595-634). Die Bildbasis folgt der Höhe des Ziel-Feldes (Zeilen 581-594: eigene Höhe minus Zielhöhe): 0x123, wenn "
         "das Ziel mehr als 0xf höher steht, 0x163 bei etwa gleicher Höhe (-0xf bis 0xf), 0x1a3, wenn es 0x10 oder mehr tiefer "
         "steht; Bildnummer = Richtung + Basis - 8 + Einzelbild * 8 (Zeilen 623-625)."),
    26: ("Each strike takes the next substate 0-3: field50_0x1388, field51_0x13ac, field50_0x1388, field52_0x13d0 (UpdateMaceman "
         "lines 510-550).",
         "Jeder Hieb nimmt den nächsten substate 0-3: field50_0x1388, field51_0x13ac, field50_0x1388, field52_0x13d0 (UpdateMaceman "
         "Zeilen 510-550)."),
}
# the pikeman's melee base is a variable set by the height difference (UpdatePikeman @ 0055f110 lines 581-594) - the reader finds
# no constant there, so the three values stand here; picture = facing + base - 8 + frame * 8 (lines 623-625)
PIKE_MELEE_BASES = (25, "US_MELEE_ATTACK", ["0x123", "0x163", "0x1a3"])  # source: UpdatePikeman @ 0055f110 lines 589-594
# a death that takes the picture of the opposite direction
OPPOSITE = ("Takes the picture of the opposite direction, (facing + 4) mod 8 (%s, formula from line %d); the strip rows are turned "
            "accordingly - direction d shows what a unit facing d shows.",
            "Nimmt das Bild der Gegenrichtung, (Richtung + 4) mod 8 (%s, Formel ab Zeile %d); die Zeilen des Streifens sind "
            "entsprechend gedreht - Richtung d zeigt, was eine Einheit mit Richtung d zeigt.")
# batch 4 (06.12.2026): animations the reader cannot place by itself, read by hand
LORD_DEATH_WHAT = (
    "The lord's death: picture = frame + 0x2e0, one direction (facingDirection 0; UpdateLord @ 0056c560 lines 892-906, label "
    "LAB_0056dccf, which the death branches jump to), at the end the still picture 0x2fc (line 900); a lord with "
    "unknownLordTypeBasedMissionSpecificValue_01 = 1 takes frame + 0x260 (local_10 = 0x80, lines 60-63). At step 0x10 the game "
    "plays general_warning1.wav for the lord's own player, and for the player who killed him (lastEncounteredEnemyPlayerID) one "
    "of general_victory3.wav, general_victory4.wav, general_victory5.wav at random (lines 907-931).",
    "Das Sterben des Burgherrn: Bild = Einzelbild + 0x2e0, eine Richtung (facingDirection 0; UpdateLord @ 0056c560 Zeilen 892-906, "
    "Sprungmarke LAB_0056dccf, zu der die Todeszweige springen), am Ende das feste Bild 0x2fc (Zeile 900); ein Burgherr mit "
    "unknownLordTypeBasedMissionSpecificValue_01 = 1 nimmt Einzelbild + 0x260 (local_10 = 0x80, Zeilen 60-63). Bei Schritt 0x10 "
    "spielt das Spiel general_warning1.wav für den eigenen Spieler des Burgherrn und für den Spieler, der ihn getötet hat "
    "(lastEncounteredEnemyPlayerID), zufällig eines von general_victory3.wav, general_victory4.wav, general_victory5.wav (Zeilen "
    "907-931).")
# the engineer's walks with a load and his seat at the oil (checker 06.12.2026, GELB 3; read again by me)
_ENG = "UpdateEngineer @ 00564250"
# the horse archer shooting while riding (Daniel 06.12.2026 22:55: "wo ist die berittene bogenschützen animation mit schießen
# während sie reiten?"): the horse walks on, the rider plays the three shooting parts one after the other
_HA = "UpdateHorseArcher @ 0057ab50"
_HA_WHAT = (
    "Shooting while riding (US_MOVE_TO_DESTINATION, %s lines 157-167: once horseArcherShootCheckInterval is over 100, no shot "
    "runs, an enemy is closer than 0x1b0 (Team-Liga 0x140, code_abgleich.json 0x57acae) and acquireShootTarget finds a target, "
    "horseArcherShootingVariation = 4; UpdateHorseArcher @ 0057ab50 lines 156-168): HorseArcher_DoShooting @ 00575820 plays the parts 4, 5, 6 one after the other "
    "(tables ANIM_Frames_HorseArcher_Shooting_1-3, lines 57-104), animationSpeed 1 (line 20); the horse keeps its walking "
    "pictures, since updateUnits @ 00579300 lines 620-625 leave the rider alone while a shot runs - one walk picture per move, "
    "a move every calculatedMovementSpeed + stateBasedSpeed 2 + 1 ticks (%s lines 133-154). The rider turns to the target on his "
    "own (HorseArcher_DoShooting lines 22-53) - the strip shows him in the horse's direction, at the usual stateBasedSpeed 2 "
    "(0 with isMatchingSpeed or a move delay of 1-0x46, lines 138-154)." % (_HA, _HA),
    "Schießen im Ritt (US_MOVE_TO_DESTINATION, %s Zeilen 157-167: sobald horseArcherShootCheckInterval über 100 ist, kein Schuss "
    "läuft, ein Gegner näher als 0x1b0 ist (Team-Liga 0x140, code_abgleich.json 0x57acae) und acquireShootTarget ein Ziel findet, "
    "horseArcherShootingVariation = 4; UpdateHorseArcher @ 0057ab50 Zeilen 156-168): HorseArcher_DoShooting @ 00575820 spielt die Teile 4, 5, 6 nacheinander "
    "(Tabellen ANIM_Frames_HorseArcher_Shooting_1-3, Zeilen 57-104), animationSpeed 1 (Zeile 20); das Pferd behält seine "
    "Laufbilder, weil updateUnits @ 00579300 Zeilen 620-625 den Reiter während eines Schusses in Ruhe lassen - ein Laufbild je "
    "Bewegung, eine Bewegung alle calculatedMovementSpeed + stateBasedSpeed 2 + 1 Takte (%s Zeilen 133-154). Der Reiter dreht "
    "sich selbst zum Ziel (HorseArcher_DoShooting Zeilen 22-53) - der Streifen zeigt ihn in Richtung des Pferdes, beim üblichen "
    "stateBasedSpeed 2 (0 bei isMatchingSpeed oder einer Verzögerung von 1-0x46, Zeilen 138-154)." % (_HA, _HA))
_LAD = "UpdateLadderman @ 00563910"
_LAD_WHAT = (
    "The ladder at the wall (Daniel 06.12.2026 22:57): in state 0x67 the ladderman walks to the wall with the walking pictures "
    "(%s lines 187-209); when he is there, the game turns him to the wall (getOrientationThatIsWallTowerOrGatehouse; a place "
    "without wall, orientation 0xf, sends him back to US_IDLEUnk), sets the climbing data (updateLogicAndClimbData), plays "
    "FX_LADDER_PLACE and goes to state 3 (lines 210-230). State 3 shows one still picture per direction, facing + 0xa1 (lines "
    "140-148) - the ladder stands from then on; no table, so no animation of the raising." % _LAD,
    "Die Leiter an der Mauer (Daniel 06.12.2026 22:57): im Zustand 0x67 geht der Leiterträger mit den Laufbildern zur Mauer (%s "
    "Zeilen 187-209); ist er da, dreht ihn das Spiel zur Mauer (getOrientationThatIsWallTowerOrGatehouse; ein Platz ohne Mauer, "
    "Richtung 0xf, schickt ihn zurück nach US_IDLEUnk), setzt die Kletterdaten (updateLogicAndClimbData), spielt FX_LADDER_PLACE "
    "und wechselt in Zustand 3 (Zeilen 210-230). Zustand 3 zeigt ein festes Bild je Richtung, Richtung + 0xa1 (Zeilen 140-148) - "
    "die Leiter steht ab da; keine Tabelle, also keine Animation des Aufrichtens." % _LAD)
HAND_ANIMS = {
    29: [{"key": "ladder_wall", "states": ["3"], "head": "Ladder at the wall", "title": "1 layer", "kind": "layers",
          "layers": [{"role": "gfxNumber", "kind": "still", "base": "0xa1", "opposite": False, "facing": True,
                      "formula": "gfxNumber = facing + 0xa1"}], "anim_speed": None, "what": _LAD_WHAT[0],
          "source": "%s lines 140-148, 187-230" % _LAD,
          "_de": {"head": "Leiter an der Mauer", "title": "1 Schicht", "what": _LAD_WHAT[1]}}],
    74: [{"key": "shoot_ride", "states": ["US_MOVE_TO_DESTINATION"], "head": "Shoot while riding", "title": "2 layers",
          "kind": "layers", "anim_speed": 1, "what": _HA_WHAT[0],
          "layers": [{"role": "gfxNumber (horse)", "kind": "walk_timed", "base": "0x1",
                      "counter": list(range(0, 16, 2)),  # source: updateUnits lines 583-587 (WALK_SRC_8) - field231 0, 2 .. 14
                      "state_speed": 2, "opposite": False, "facing": True,
                      "formula": "gfxNumber = facing + 1 + field231 * 8 (walk mode 8, field231 0, 2 .. 14)"},
                     {"role": "imageIDUnk (rider)", "kind": "table_chain", "base": "0x149", "gm1": "top", "opposite": False,
                      "facing": True, "tables": ["ANIM_Frames_HorseArcher_Shooting_1", "ANIM_Frames_HorseArcher_Shooting_2",
                                                 "ANIM_Frames_HorseArcher_Shooting_3"],
                      "formula": "imageIDUnk = direction to the target + 0x149 + frame * 8 (HorseArcher_DoShooting line 85)"}],
          "source": "%s lines 133-167; HorseArcher_DoShooting @ 00575820 lines 20, 57-104; updateUnits @ 00579300 lines 620-625" % _HA,
          "_de": {"head": "Schießen im Ritt", "title": "2 Schichten", "what": _HA_WHAT[1]}}],
    55: [{"key": "death_lord_field18_0xb84", "states": ["death"], "head": "Die", "title": "table field18_0xb84",
          "what": LORD_DEATH_WHAT[0], "kind": "table", "gfx_base": "0x2e0", "table": "field18_0xb84", "anim_speed": 2,
          "facing": False, "step": 1, "source": "UpdateLord @ 0056c560 lines 892-906 (animationSpeed 2, line 894)",
          "_de": {"what": LORD_DEATH_WHAT[1]}}],
    30: [{"key": "walk_load", "states": ["US_MOVE_TO_DESTINATION", "US_STAND_UPUnk|US_IDLEUnk"], "head": "Walk with the pot",
          "title": "walking pictures, offset 0x1f5", "kind": "walk", "offset": "0x1f5", "move_speed": 2,
          "speed_source": "%s lines 929-932: offset 0x1f5 and movementSpeed 2 while resourceToDeposit is not 0" % _ENG,
          "what": "Walking with a load (resourceToDeposit not 0): animationSheetFrameOffset 0x1f5 and movementSpeed 2 in "
                  "US_MOVE_TO_DESTINATION (%s lines 929-932); in US_STAND_UPUnk|US_IDLEUnk the same sheet with stateBasedSpeed "
                  "0 (lines 624-631); standing still with a load: facing + 0x1f5 (lines 730-735). The pictures show him with a "
                  "grey pot (looked at by eye 06.12.2026)." % _ENG,
          "source": "%s lines 624-631, 929-932" % _ENG,
          "_de": {"head": "Laufen mit dem Topf", "title": "Laufbilder, Versatz 0x1f5",
                  "what": "Laufen mit Last (resourceToDeposit nicht 0): animationSheetFrameOffset 0x1f5 und movementSpeed 2 in "
                          "US_MOVE_TO_DESTINATION (%s Zeilen 929-932); in US_STAND_UPUnk|US_IDLEUnk dasselbe Blatt mit "
                          "stateBasedSpeed 0 (Zeilen 624-631); im Stehen mit Last: Richtung + 0x1f5 (Zeilen 730-735). Die "
                          "Bilder zeigen ihn mit einem grauen Topf (per Auge angesehen 06.12.2026)." % _ENG}},
         {"key": "walk_pitch", "states": ["US_STAND_UPUnk|US_AIM_WEAPONUnk"], "head": "Walk with pitch",
          "title": "walking pictures, offset 0x2bd", "kind": "walk", "offset": "0x2bd",
          "what": "Walking with pitch to his work tile (US_STAND_UPUnk|US_AIM_WEAPONUnk, %s lines 852-867): "
                  "animationSheetFrameOffset 0x2bd, stateBasedSpeed 0; the pitch comes from the state before "
                  "(US_STAND_UPUnk|US_RELOAD_WEAPONUnk, lines 805-846: RT_PITCH from the stockpile, resourceToDeposit 1). This "
                  "state sets no movementSpeed - the strip plays with the table value." % _ENG,
          "source": "%s lines 852-867" % _ENG,
          "_de": {"head": "Laufen mit Pech", "title": "Laufbilder, Versatz 0x2bd",
                  "what": "Laufen mit Pech zu seinem Arbeitsfeld (US_STAND_UPUnk|US_AIM_WEAPONUnk, %s Zeilen 852-867): "
                          "animationSheetFrameOffset 0x2bd, stateBasedSpeed 0; das Pech kommt aus dem Zustand davor "
                          "(US_STAND_UPUnk|US_RELOAD_WEAPONUnk, Zeilen 805-846: RT_PITCH aus dem Lager, resourceToDeposit 1). "
                          "Dieser Zustand setzt kein movementSpeed - der Streifen läuft mit dem Tabellenwert." % _ENG}},
         {"key": "stand_pot", "states": ["US_SIT_DOWNUnk"], "head": "Stand with the pot", "title": "1 layer", "kind": "layers",
          "layers": [{"role": "gfxNumber", "kind": "still", "base": "0x275", "opposite": False, "facing": True,
                      "formula": "gfxNumber = facing + 0x275"}], "anim_speed": None,
          "what": "Waiting with the pot, ready to pour (state US_SIT_DOWNUnk - the code name says sit, the pictures show him "
                  "standing with the grey pot, looked at by eye 06.12.2026; %s lines 784-804): one still picture per direction, "
                  "facing + 0x275; table field196_0x3940 only sets how long (animationSpeed 3); whether he pours: "
                  "ifNecessaryThrowOilAutomatically (line 785), with targetingType UIT_THROW_OIL state 10 (lines 787-790)." % _ENG,
          "source": "%s lines 784-804" % _ENG,
          "_de": {"head": "Stehen mit dem Topf", "title": "1 Schicht",
                  "what": "Warten mit dem Topf, bereit zum Gießen (Zustand US_SIT_DOWNUnk - der Code-Name sagt sitzen, die "
                          "Bilder zeigen ihn stehend mit dem grauen Topf, per Auge angesehen 06.12.2026; %s Zeilen 784-804): ein "
                          "festes Bild je Richtung, Richtung + 0x275; die Tabelle field196_0x3940 bestimmt nur die Dauer "
                          "(animationSpeed 3); ob er gießt: ifNecessaryThrowOilAutomatically (Zeile 785), mit targetingType "
                          "UIT_THROW_OIL Zustand 10 (Zeilen 787-790)." % _ENG}}],
}
# table reads the hand texts cover - out of the reader's "formula not found" list (unit type, table)
COVERED = {(55, "field18_0xb84"), (30, "field196_0x3940"), (55, "field309_0x5fa0")}
HAND_NOTES = {55: (
    "Looking around (state US_STAND_UPUnk|US_AIM_WEAPONUnk, table field309_0x5fa0, UpdateLord lines 513-558): the lord turns to "
    "his keep's entry (lines 514-525); the table value 1 to 5 shifts the standing picture by 0 / +1 / +2 / -1 / -2 - picture = "
    "facing - local_10 + 0xa9 + shift (lines 536-554). The sum is not turned back into 0-7: facing 0 with -1 or -2, facing 1 "
    "with -2, facing 6 with +2 and facing 7 with +1 or +2 land in the neighbouring sheet row; no strip. A lord with "
    "unknownLordTypeBasedMissionSpecificValue_01 = 1 (local_10 = 0x80, lines 60-63) takes every picture 0x80 lower (lines 108, "
    "321, 328, 532, 553, 710, 904, 1004).",
    "Umsehen (Zustand US_STAND_UPUnk|US_AIM_WEAPONUnk, Tabelle field309_0x5fa0, UpdateLord Zeilen 513-558): der Burgherr dreht "
    "sich zum Eingang seines Bergfrieds (Zeilen 514-525); der Tabellenwert 1 bis 5 verschiebt das Stehbild um 0 / +1 / +2 / -1 / "
    "-2 - Bild = Richtung - local_10 + 0xa9 + Verschiebung (Zeilen 536-554). Die Summe wird nicht auf 0-7 zurückgerechnet: Richtung "
    "0 mit -1 oder -2, Richtung 1 mit -2, Richtung 6 mit +2 und Richtung 7 mit +1 oder +2 landen in der Nachbarzeile "
    "des Blatts; kein Streifen. Ein Burgherr mit unknownLordTypeBasedMissionSpecificValue_01 = 1 (local_10 = "
    "0x80, Zeilen 60-63) nimmt jedes Bild 0x80 tiefer (Zeilen 108, 321, 328, 532, 553, 710, 904, 1004)."),
              30: (
    "Waiting at a building (table field196_0x3940, UpdateEngineer lines 712-736): the table sets only the duration, the picture "
    "stays one per direction - facing + 0x2a5, carrying something facing + 0x1f5; no strip.",
    "Warten an einem Gebäude (Tabelle field196_0x3940, UpdateEngineer Zeilen 712-736): die Tabelle bestimmt nur die Dauer, das "
    "Bild bleibt eines je Richtung - Richtung + 0x2a5, mit Last Richtung + 0x1f5; kein Streifen."),
              # the assassin's after-image in melee (checker 06.12.2026, GELB 6; read again by me)
              73: (
    "In melee the game keeps his two previous pictures (UpdateAssassin lines 223, 262-265: imageID2 = the last picture, "
    "drawYOffset = the one before) and blends them in with his picture (renderUnitAnimationWithBlendingUnk, renderUnits @ "
    "004e7810 lines 179-198) - an after-image; not in the strips.",
    "Im Nahkampf behält das Spiel seine zwei vorigen Bilder (UpdateAssassin Zeilen 223, 262-265: imageID2 = das letzte Bild, "
    "drawYOffset = das davor) und blendet sie mit seinem Bild ein (renderUnitAnimationWithBlendingUnk, renderUnits @ 004e7810 "
    "Zeilen 179-198) - ein Nachbild; nicht in den Streifen.")}
# siege engines (batch 4, 06.12.2026), read by hand: they read their tables inline per layer ("facing - 7 + table[c] * 8"), which
# the reader does not follow. All layers come from the unit's own file (setUnitValues @ 0053b8e0 lines 18-20: gmIDUnk =
# DAT_SPRITE_ID); renderUnits @ 004e7810 lines 212-253 draws gfxNumber, then imageIDUnk, then imageID2. "o" = the layer turns with
# (facing + 4) mod 8 (the code's "facing + 4U & 7"). Layer: (field, kind, base, table or counter, opposite)
_C16 = list(range(16))  # source: updateUnits @ 00579300 lines 573-577 - field234 0..15
_C8 = list(range(8))  # source: updateUnits lines 583-587, 709-712 - (field231 0, 2 .. 14) / 2 = 0..7
SIEGE = {
    39: [("stand", "Stand", "US_STAND_UPUnk", "lines 404-411 (also 48-54)", None,
          [("gfxNumber", "still", "0x1", None, False), ("imageIDUnk", "still", "0xe1", None, False)]),
         ("move", "Move", "US_MOVE_TO_DESTINATION", ("lines 302-320 (walk mode 0x15, offset 0x1c1, stateBasedSpeed 1 while "
           "moveInstructionSpeedDelayTracker is 0 and isMatchingSpeed is off, line 308; -1 = stands, walk mode 0, from a tracker "
           "of 0x47, lines 312-319); updateUnits @ 00579300 lines 714-724, 741-744", "Zeilen 302-320 (Gangart 0x15, Versatz "
           "0x1c1, stateBasedSpeed 1, solange moveInstructionSpeedDelayTracker 0 und isMatchingSpeed aus ist, Zeile 308; -1 = "
           "steht, Gangart 0, ab einem Tracker von 0x47, Zeilen 312-319); updateUnits @ 00579300 Zeilen 714-724, 741-744"),
          ("walk", 1, "UpdateCatapult @ 00568320 line 308"),
          [("gfxNumber", "walk", "0x1c1", _C16, False), ("imageIDUnk", "walk", "0x241", _C16, False)]),
         # checker 06.12.2026 (ROT 1): state 2 loads (FX_CA_LOAD), US_RELOAD_WEAPONUnk fires - read again by me
         ("load", "Load", "2", ("lines 443-476 (animationSpeed 5; sound FX_CA_LOAD at step 1, lines 448-454; with targetingType "
           "UIT_THROW_COW the engine turns to the target tile, lines 455-460; a table value under 1 ends it: "
           "US_RELOAD_WEAPONUnk, lines 464-467)", "Zeilen 443-476 (animationSpeed 5; Ton FX_CA_LOAD bei Schritt 1, Zeilen "
           "448-454; mit targetingType UIT_THROW_COW dreht sich das Gerät zum Zielfeld, Zeilen 455-460; ein Tabellenwert unter 1 "
           "beendet es: US_RELOAD_WEAPONUnk, Zeilen 464-467)"), 5,
          [("gfxNumber", "table", "-0x7", "field73_0x1784", False), ("imageIDUnk", "table", "-0x7", "field74_0x17ac", False)]),
         ("fire", "Fire (stone or cow)", "US_RELOAD_WEAPONUnk", ("lines 542-653 (animationSpeed 2; sound FX_CA_FIRE at step 2, "
           "lines 550-556; at table value 0x17 the shot leaves, lines 568-650: a stone (stoneAmmunition - 1, shootProjectile "
           "ET_CATAPULT, lines 586-608) or, with targetingType UIT_THROW_COW, a cow - with the player's value counter at 1 or "
           "more: counter - 1 and the nearest idle cow removed (findNearestIdleCowForPlayer), lines 610-627; with counter under 1 "
           "a stone, lines 628-650)", "Zeilen 542-653 (animationSpeed 2; Ton FX_CA_FIRE bei Schritt 2, Zeilen 550-556; beim "
           "Tabellenwert 0x17 fliegt der Schuss, Zeilen 568-650: ein Stein (stoneAmmunition - 1, shootProjectile ET_CATAPULT, "
           "Zeilen 586-608) oder mit targetingType UIT_THROW_COW ein Rind - ist der Wert counter des Spielers 1 oder mehr: counter "
           "- 1 und das nächste untätige Rind entfernt (findNearestIdleCowForPlayer), Zeilen 610-627; bei counter unter 1 ein "
           "Stein, Zeilen 628-650)"), 2,
          [("gfxNumber", "table", "-0x7", "field75_0x17d4", False), ("imageIDUnk", "table", "-0x7", "field76_0x17fc", False)]),
         ("death", "Die", "US_DEATH_01", "lines 478-483", None, [("gfxNumber", "still", "0x2c1", None, False)])],
    40: [("stand", "Stand", "US_STAND_UPUnk", ("lines 322-343 (also 47-67, and 434-454 while it moves)", "Zeilen 322-343 (auch 47-67, und 434-454 während es sich bewegt)"), None,
          [("gfxNumber", "still", "0x1", None, True), ("imageIDUnk", "still", "0x9", None, True),
           ("imageID2", "still", "0x121", None, True)]),
         ("load", "Load", "2", ("lines 375-432 (animationSpeed 5; sound FX_TR_LOAD at step 1, lines 385-391, and FX_TR_FIRE at "
           "step 0x21, lines 392-398; with targetingType UIT_THROW_COW the engine turns to the target tile, lines 379-384; a table "
           "value under 1 ends it: US_RELOAD_WEAPONUnk, lines 402-405)", "Zeilen 375-432 (animationSpeed 5; Ton FX_TR_LOAD bei "
           "Schritt 1, Zeilen 385-391, und FX_TR_FIRE bei Schritt 0x21, Zeilen 392-398; mit targetingType UIT_THROW_COW dreht "
           "sich das Gerät zum Zielfeld, Zeilen 379-384; ein Tabellenwert unter 1 beendet es: US_RELOAD_WEAPONUnk, Zeilen "
           "402-405)"), 5,
          [("gfxNumber", "table", "-0x7", "field78_0x183c", True), ("imageIDUnk", "table", "-0x7", "field79_0x18a0", True),
           ("imageID2", "table", "-0x7", "field80_0x1904", True)]),
         ("fire", "Fire (stone or cow)", "US_RELOAD_WEAPONUnk", ("lines 523-660 (animationSpeed 2; at value 0x1b of table "
           "field82_0x19a8 the shot leaves, lines 560-640: a stone (stoneAmmunition - 1, shootProjectile ET_TREBUCHET, lines "
           "578-598) or, with targetingType UIT_THROW_COW, a cow - with the player's value counter at 1 or more: counter - 1 and "
           "the nearest idle cow removed (findNearestIdleCowForPlayer), lines 600-617; else a stone, lines 619-640)",
           "Zeilen 523-660 (animationSpeed 2; beim Wert 0x1b der Tabelle field82_0x19a8 fliegt der Schuss, Zeilen 560-640: ein "
           "Stein (stoneAmmunition - 1, shootProjectile ET_TREBUCHET, Zeilen 578-598) oder mit targetingType UIT_THROW_COW ein "
           "Rind - ist der Wert counter des Spielers 1 oder mehr: counter - 1 und das nächste untätige Rind entfernt "
           "(findNearestIdleCowForPlayer), Zeilen 600-617; sonst ein Stein, Zeilen 619-640)"), 2,
          [("gfxNumber", "table", "-0x7", "field81_0x196c", True), ("imageIDUnk", "table", "-0x7", "field82_0x19a8", True),
           ("imageID2", "table", "-0x7", "field83_0x19e4", True)]),
         ("death", "Die", "US_DEATH_01", "lines 458-464", None, [("gfxNumber", "still", "0x239", None, False)])],
    41: [("stand", "Stand", "US_STAND_UPUnk", ("lines 307-313 (also 46-51, and 473-478 while it moves)", "Zeilen 307-313 (auch 46-51, und 473-478 während es sich bewegt)"), None,
          [("gfxNumber", "still", "0x1", None, False), ("imageIDUnk", "still", "0xf1", None, False)]),
         ("look", "Look around", "US_LOOK_AROUNDUnk", "lines 275-290", None,
          [("gfxNumber", "still", "0x1", None, True), ("imageIDUnk", "still", "0x9", None, True)]),
         ("load", "Load", "2", ("lines 347-372 (animationSpeed 5; sound FX_MA_LOAD, line 355; a table value under 1 ends it: "
           "US_RELOAD_WEAPONUnk, line 371)", "Zeilen 347-372 (animationSpeed 5; Ton FX_MA_LOAD, Zeile 355; ein Tabellenwert unter "
           "1 beendet es: US_RELOAD_WEAPONUnk, Zeile 371)"), 5,
          [("gfxNumber", "table", "-0x7", "field84_0x1a24", False), ("imageIDUnk", "table", "-0x7", "field85_0x1a60", False)]),
         ("fire", "Fire", "US_RELOAD_WEAPONUnk", ("lines 374-425 (animationSpeed 2; sound FX_MA_FIRE, line 381; at table value "
           "0x16 seven shots leave, a loop of shootProjectile, lines 395-408)", "Zeilen 374-425 (animationSpeed 2; Ton FX_MA_FIRE, "
           "Zeile 381; beim Tabellenwert 0x16 fliegen sieben Schüsse, eine Schleife über shootProjectile, Zeilen 395-408)"), 2,
          [("gfxNumber", "table", "-0x7", "field86_0x1a9c", False), ("imageIDUnk", "table", "-0x7", "field87_0x1ad8", False)]),
         ("death", "Die", "US_DEATH_01", "lines 427-433", None, [("gfxNumber", "still", "0x1e1", None, False)])],
    58: [("stand_body", "Stand", "US_DETERMINE_NEXT_STATEUnk", ("lines 56-91: facings 0, 6, 7 gfxNumber, else imageID2 (drawn 0x47 lower) - layer shown alone, the order and offsets "
           "of the layers change with the facing", "Zeilen 56-91: Richtungen 0, 6, 7 gfxNumber, sonst imageID2 (0x47 tiefer "
           "gezeichnet) - Schicht einzeln gezeigt, Reihenfolge und Versatz der Schichten wechseln mit der Richtung"), None,
          [("gfxNumber / imageID2", "still", "0x49", None, True)]),
         ("stand_parts", "Stand", "US_DETERMINE_NEXT_STATEUnk", ("lines 56-91: the two other layers, facing + 1 and facing + 9 - shown alone", "Zeilen 56-91: die beiden anderen "
           "Schichten, Richtung + 1 und Richtung + 9 - einzeln gezeigt"), None, [("imageIDUnk / gfxNumber", "still", "0x1", None, False)]),
         ("move", "Move", "US_MOVE_TO_DESTINATION", ("lines 325-366 (walk mode 99 for facings 0, 6, 7 -> imageID2, else 0x13 -> imageIDUnk; offset 9); updateUnits @ "
           "00579300 lines 698-713, 754-761: facing + 9 + (field231 / 2) * 8 - this layer alone", "Zeilen 325-366 (Gangart 99 "
           "für die Richtungen 0, 6, 7 -> imageID2, sonst 0x13 -> imageIDUnk; Versatz 9); updateUnits @ 00579300 Zeilen 698-713, "
           "754-761: Richtung + 9 + (field231 / 2) * 8 - nur diese Schicht"), "walk", [("imageIDUnk / imageID2", "walk", "0x9", _C8, False)]),
         ("death", "Die", "US_DEATH_01", ("lines 649-655: picture 0x55, no direction", "Zeilen 649-655: Bild 0x55, ohne Richtung"), None,
          [("gfxNumber", "still", "0x55", None, False)])],
    59: [("stand", "Stand", "US_DETERMINE_NEXT_STATEUnk", "lines 53-61 (also 68-75)", None,
          [("gfxNumber", "still", "0x1", None, False), ("imageIDUnk", "still", "0x91", None, False)]),
         ("move", "Move", "US_MOVE_TO_DESTINATION", ("lines 260-265 (walk mode 0x14, offset 0x91; gfxNumber stays facing + 1); updateUnits @ 00579300 lines 704-713: "
           "imageIDUnk = facing + 0x91 + (field231 / 2) * 8", "Zeilen 260-265 (Gangart 0x14, Versatz 0x91; gfxNumber bleibt "
           "Richtung + 1); updateUnits @ 00579300 Zeilen 704-713: imageIDUnk = Richtung + 0x91 + (field231 / 2) * 8"), "walk",
          [("gfxNumber", "still", "0x1", None, False), ("imageIDUnk", "walk", "0x91", _C8, False)]),
         ("ram", "Ram", "US_MELEE_ATTACK_WALL", ("lines 279-316 (animationSpeed 3; at step 2 the swing sound FX_RAM_SWING)", "Zeilen 279-316 (animationSpeed 3; bei "
           "Schritt 2 das Schwunggeräusch FX_RAM_SWING)"), 3,
          [("gfxNumber", "still", "0x1", None, False), ("imageIDUnk", "still", "0x9", None, False),
           ("imageID2", "table", "0x9", "field416_0x83a8", False)]),
         ("death", "Die", "US_DEATH_01", ("lines 384-389: picture 0xd1, no direction", "Zeilen 384-389: Bild 0xd1, ohne Richtung"), None,
          [("gfxNumber", "still", "0xd1", None, False)])],
    60: [("stand", "Stand", "US_DETERMINE_NEXT_STATEUnk", "lines 44-47", None, [("gfxNumber", "still", "0x9", None, False)]),
         ("move", "Move", "US_MOVE_TO_DESTINATION", ("lines 217-230 (walk mode 0x10, offset 9; stateBasedSpeed 1 while "
           "moveInstructionSpeedDelayTracker is 0, line 223, 0 under 0x47, else -1 = stands); updateUnits @ 00579300 lines "
           "652-658", "Zeilen 217-230 (Gangart 0x10, Versatz 9; stateBasedSpeed 1, solange moveInstructionSpeedDelayTracker 0 "
           "ist, Zeile 223, 0 unter 0x47, sonst -1 = steht); updateUnits @ 00579300 Zeilen 652-658"),
          ("walk", 1, "UpdateShield @ 0053c300 line 223"), [("gfxNumber", "walk", "0x9", _C16, False)]),
         ("death", "Die", "US_DEATH_01", ("lines 252-255: picture 0x89, no direction", "Zeilen 252-255: Bild 0x89, ohne Richtung"), None,
          [("gfxNumber", "still", "0x89", None, False)])],
    61: [("stand", "Stand", "US_STAND_UPUnk", ("lines 298-313 (also 46-60, 267-281); while it moves only gfxNumber = facing + 1 (lines 492-495)", "Zeilen 298-313 "
           "(auch 46-60, 267-281); während es sich bewegt nur gfxNumber = Richtung + 1 (Zeilen 492-495)"), None,
          [("gfxNumber", "still", "0x1", None, True), ("imageIDUnk", "still", "0xa9", None, True)]),
         ("load", "Load", "2", ("lines 346-380 (animationSpeed 8; sound FX_BALLISTA_LOAD, line 354; a table value under 1 ends "
           "it: US_RELOAD_WEAPONUnk, line 379)", "Zeilen 346-380 (animationSpeed 8; Ton FX_BALLISTA_LOAD, Zeile 354; ein "
           "Tabellenwert unter 1 beendet es: US_RELOAD_WEAPONUnk, Zeile 379)"), 8,
          [("gfxNumber", "table", "-0x7", "field88_0x1b14", True), ("imageIDUnk", "table", "-0x7", "field89_0x1b50", True)]),
         ("fire", "Fire", "US_RELOAD_WEAPONUnk", ("lines 382-440 (animationSpeed 2; sound FX_BALLISTA_FIRE, line 389; the shot, "
           "shootProjectile, line 420)", "Zeilen 382-440 (animationSpeed 2; Ton FX_BALLISTA_FIRE, Zeile 389; der Schuss, "
           "shootProjectile, Zeile 420)"), 2,
          [("gfxNumber", "table", "-0x7", "field90_0x1b8c", True), ("imageIDUnk", "table", "-0x7", "field91_0x1bc8", True)]),
         ("death", "Die", "US_DEATH_01", "lines 442-452", None, [("gfxNumber", "still", "0x151", None, True)])],
    77: [("stand", "Stand", "US_DETERMINE_NEXT_STATEUnk", "lines 49-63 (also 513-527)", None,
          [("gfxNumber", "still", "0x1", None, True), ("imageIDUnk", "still", "0xa9", None, True)]),
         ("move", "Move", "US_MOVE_TO_DESTINATION", ("lines 325-335 (walk mode 0x16); updateUnits @ 00579300 lines 725-745: gfxNumber = (facing + 4) mod 8 + 0x151 + "
           "(field234 & 3) * 8, imageIDUnk = (facing + 4) mod 8 + 0x1d1 + field234 * 8", "Zeilen 325-335 (Gangart 0x16); "
           "updateUnits @ 00579300 Zeilen 725-745: gfxNumber = (Richtung + 4) mod 8 + 0x151 + (field234 & 3) * 8, imageIDUnk = "
           "(Richtung + 4) mod 8 + 0x1d1 + field234 * 8"),
          "walk", [("gfxNumber", "walk", "0x151", [c & 3 for c in _C16], True), ("imageIDUnk", "walk", "0x1d1", _C16, True)]),
         ("load", "Load", "2", ("lines 352-386 (animationSpeed 5; sound FX_BALLISTA_LOAD, line 360; imageIDUnk takes the same "
           "table value, animationFrame; a table value under 1 ends it: US_RELOAD_WEAPONUnk, line 369)", "Zeilen 352-386 "
           "(animationSpeed 5; Ton FX_BALLISTA_LOAD, Zeile 360; imageIDUnk nimmt denselben Tabellenwert, animationFrame; ein "
           "Tabellenwert unter 1 beendet es: US_RELOAD_WEAPONUnk, Zeile 369)"), 5,
          [("gfxNumber", "table", "-0x7", "field182_0x35dc", True), ("imageIDUnk", "table", "0xa1", "field182_0x35dc", True)]),
         ("fire", "Fire", "US_RELOAD_WEAPONUnk", ("lines 387-446 (animationSpeed 2; sound FX_ARAB_BALLISTA_FIRE, line 412; the "
           "shot, shootProjectile, line 428)", "Zeilen 387-446 (animationSpeed 2; Ton FX_ARAB_BALLISTA_FIRE, Zeile 412; der "
           "Schuss, shootProjectile, Zeile 428)"), 2,
          [("gfxNumber", "table", "-0x7", "field183_0x3654", True), ("imageIDUnk", "table", "0xa1", "field183_0x3654", True)]),
         ("death", "Die", "US_DEATH_01", "lines 472-476", None, [("gfxNumber", "still", "0x251", None, False)])],
}
SIEGE_HEADS = {"Move": "Bewegen", "Ram": "Rammen", "Load": "Laden", "Fire": "Abschuss",
               "Fire (stone or cow)": "Abschuss (Stein oder Rind)"}
# the siege tower's colours (read 07.12.2026, Daniel "Ja, Farben suchen"): palette 0 of its own file - the claim of 06.12.2026
# "noise with every palette" was wrong, only palettes 1-8 (the general default palette) give noise; pictures drawn by
# tools/research/tower_frames.js, the gallery in unit_sections.py (checker 07.12.2026: picture count, layer order, both owner
# fields, the singleplayer events added)
TOWER_NOTE = (
    "No strips from the unit table. Its colours: palette 0 of gm/body_siege_tower.gm1. spawnUnit @ 0053e440 (lines 48-51) and "
    "UpdateSiegeTower @ 00544750 on every tick (lines 50-51) set calculatedOwnerPlayerIndex and displayColorPlayerID to 0; "
    "renderMap @ 004e8cf0 passes the first as the colour owner of the first layer (line 910), the second for the other two "
    "layers (lines 1034, 1434); renderUnitAnimationUnk @ 0044fbf0 takes palette SEC_PlayerSlotUnitColor[owner] of the unit's own "
    "file (lines 24-34), and the default table (0x00ab7e30 in Stronghold Crusader.exe: 0, 1, 3, 4, 2, 6, 5, 7, 8) makes owner 0 "
    "palette 0. Singleplayer events set 5, 6 or 8 for a whole tribe (processSingleplayerEvents @ 004c31a0 lines 1496, 1604, "
    "1613, 1730) - the tower's next update sets 0 again. Palettes 1-8 of the file are the general default palette (75 of 199 gm "
    "files hold it, e.g. palette 0 of body_catapult.gm1) and give colour noise. The file holds 89 pictures; UpdateSiegeTower sets "
    "1-85 (0x55 the highest) - 86-89 it does not set (other code: not searched). The formulas (UpdateSiegeTower @ 00544750): standing, facings "
    "0, 6, 7 - gfxNumber = (facing + 4) mod 8 + 0x49, imageIDUnk = facing + 1, imageID2 = facing + 9 drawn 0x47 lower; other "
    "facings - gfxNumber = facing + 1, imageIDUnk = facing + 9 drawn 0x47 lower, imageID2 = (facing + 4) mod 8 + 0x49 (lines "
    "56-91); docked at a wall (US_STAND_UPUnk|US_IDLEUnk, lines 609-647, animationSpeed 5): four directions, the layer facing / 2 "
    "+ 0x51 drawn 0x33 higher; moving: the layer facing + 9 + (field231 / 2) * 8 steps through 8 pictures (walk mode 99 or 0x13, "
    "lines 325-366, stateBasedSpeed 1 while moveInstructionSpeedDelayTracker is 0, line 359; updateUnits @ 00579300 lines "
    "698-713, 754-761); dead: picture 0x55 drawn 0x10 lower (field62_0x86, lines 649-655).",
    "Keine Streifen aus der Einheitentabelle. Seine Farben: Farbtafel 0 von gm/body_siege_tower.gm1. spawnUnit @ 0053e440 "
    "(Zeilen 48-51) und UpdateSiegeTower @ 00544750 in jedem Takt (Zeilen 50-51) setzen calculatedOwnerPlayerIndex und "
    "displayColorPlayerID auf 0; renderMap @ 004e8cf0 gibt das erste als Farbbesitzer der ersten Schicht weiter (Zeile 910), das "
    "zweite für die anderen beiden Schichten (Zeilen 1034, 1434); renderUnitAnimationUnk @ 0044fbf0 nimmt die Farbtafel "
    "SEC_PlayerSlotUnitColor[Besitzer] aus der eigenen Bilddatei (Zeilen 24-34), und die Grundtabelle (0x00ab7e30 in Stronghold "
    "Crusader.exe: 0, 1, 3, 4, 2, 6, 5, 7, 8) macht aus Besitzer 0 die Tafel 0. Ereignisse im Einzelspieler setzen 5, 6 oder 8 "
    "für einen ganzen Trupp (processSingleplayerEvents @ 004c31a0 Zeilen 1496, 1604, 1613, 1730) - das nächste Update des Turms "
    "setzt wieder 0. Die Tafeln 1-8 der Datei sind die allgemeine Grundtafel (75 von 199 gm-Dateien haben sie, z. B. Tafel 0 von "
    "body_catapult.gm1) und geben Farbrauschen. Die Datei hat 89 Bilder; UpdateSiegeTower setzt 1-85 (0x55 das höchste) - 86-89 "
    "setzt es nicht (anderer Code: nicht gesucht). Die Formeln (UpdateSiegeTower @ "
    "00544750): stehend, Richtungen 0, 6, 7 - gfxNumber = (Richtung + 4) mod 8 + 0x49, imageIDUnk = Richtung + 1, imageID2 = "
    "Richtung + 9, 0x47 tiefer gezeichnet; andere Richtungen - gfxNumber = Richtung + 1, imageIDUnk = Richtung + 9, 0x47 tiefer "
    "gezeichnet, imageID2 = (Richtung + 4) mod 8 + 0x49 (Zeilen 56-91); an der Mauer angedockt (US_STAND_UPUnk|US_IDLEUnk, "
    "Zeilen 609-647, animationSpeed 5): vier Richtungen, die Schicht Richtung / 2 + 0x51, 0x33 höher gezeichnet; beim Bewegen "
    "läuft die Schicht Richtung + 9 + (field231 / 2) * 8 durch 8 Bilder (Gangart 99 oder 0x13, Zeilen 325-366, stateBasedSpeed 1, "
    "solange moveInstructionSpeedDelayTracker 0 ist, Zeile 359; updateUnits @ 00579300 Zeilen 698-713, 754-761); zerstört: Bild "
    "0x55, 0x10 tiefer gezeichnet (field62_0x86, Zeilen 649-655).")
# tower and ram carry a flag outside the campaign (checker 06.12.2026, GELB 2; read again by me)
FLAG_NOTE = ("Outside game mode GM_SOLITARY the game draws a small flag over the siege tower and the battering ram while they "
             "are not dying (GM_ANIM_FLAG_SMALL, picture file 0xbd, a place per facing; renderUnits @ 004e7810 lines 255-333) - "
             "not in the strips.",
             "Außerhalb des Spielmodus GM_SOLITARY zeichnet das Spiel über Belagerungsturm und Rammbock eine kleine Fahne, "
             "solange sie nicht sterben (GM_ANIM_FLAG_SMALL, Bilddatei 0xbd, ein Platz je Richtung; renderUnits @ 004e7810 "
             "Zeilen 255-333) - nicht in den Streifen.")
SIEGE_NOTE = ("Read by hand from %s: the siege engines read their tables inline per layer (\"facing - 7 + table[c] * 8\"), which "
              "the reader does not follow. Up to three layers from the unit's own file (setUnitValues @ 0053b8e0 lines 18-20), drawn "
              "in the order gfxNumber, imageIDUnk, imageID2 (renderUnits @ 004e7810 lines 212-253); the strips lay them over each "
              "other. Which layer shows what (engine, crew): see the strips. Destroyed: one still wreck picture per direction (e.g. "
              "the catapult: animationSpeed 10000, picture facing + 0x2c1 = the last 8 pictures of its file, removed after 0xc9 "
              "updates, UpdateCatapult lines 478-517); no extra destruction effect found - ET_DUST_CLOUD and ET_EXPLOSION are "
              "spawned only by spawnProjectileEntity, updateEntities and generateDustClouds (searched 06.12.2026).",
              "Von Hand gelesen aus %s: die Belagerungsgeräte lesen ihre Tabellen je Schicht direkt in der Formel (\"Richtung - 7 + "
              "Tabelle[c] * 8\"), dem folgt der Leser nicht. Bis zu drei Schichten aus der eigenen Datei der Einheit (setUnitValues "
              "@ 0053b8e0 Zeilen 18-20), gezeichnet in der Reihenfolge gfxNumber, imageIDUnk, imageID2 (renderUnits @ 004e7810 "
              "Zeilen 212-253); die Streifen legen sie übereinander. Welche Schicht was zeigt (Gerät, Mannschaft): siehe die Streifen. "
              "Zerstört: ein festes Wrackbild je Richtung (z. B. das Katapult: animationSpeed 10000, Bild Richtung + 0x2c1 = die "
              "letzten 8 Bilder seiner Datei, entfernt nach 0xc9 Aktualisierungen, UpdateCatapult Zeilen 478-517); kein eigener "
              "Zerstörungseffekt gefunden - ET_DUST_CLOUD und ET_EXPLOSION erzeugen nur spawnProjectileEntity, updateEntities und "
              "generateDustClouds (gesucht 06.12.2026).")


def siege_anims(t, fn, de_lines):
    """The hand-read animations of one siege engine as worker_frames "layers" (batch 4, 06.12.2026)."""
    out = []
    for key, head, state, lines, speed, lays in SIEGE[t]:
        de_lines[head] = SIEGE_HEADS.get(head, dict(Stand="Stehen", Shoot="Schießen", Reload="Nachladen", Die="Sterben")
                                         .get(head, head))
        walk_ss = None
        if isinstance(speed, tuple):
            # a move that sets stateBasedSpeed: ("walk", value, source) - checker 06.12.2026, ROT 6
            speed, walk_ss = speed[0], speed[1:]
        layers, en_f, de_f = [], [], []
        for field, kind, base, tc, opp in lays:
            fac_en = "(facing + 4) mod 8" if opp else "facing"
            fac_de = "(Richtung + 4) mod 8" if opp else "Richtung"
            nofac = base in ("0x55", "0xd1", "0x89")  # the dead tower, ram and shield: one picture, no direction (code: no facing)
            if kind == "still":
                expr = base if nofac else "%s + %s" % (fac_en, base)
                expr_de = base if nofac else "%s + %s" % (fac_de, base)
            elif kind == "table":
                expr, expr_de = "%s + %s + %s * 8" % (fac_en, base, tc), "%s + %s + %s * 8" % (fac_de, base, tc)
            else:
                expr, expr_de = "%s + %s + step * 8" % (fac_en, base), "%s + %s + Schritt * 8" % (fac_de, base)
            en_f.append("%s = %s" % (field, expr))
            de_f.append("%s = %s" % (field, expr_de))
            L = {"role": field, "kind": kind, "base": base, "opposite": opp, "facing": not nofac, "formula": "%s = %s" % (field, expr)}
            if kind == "table":
                L["table"] = tc
            elif kind == "walk":
                L["counter"] = tc
            layers.append(L)
        # the line note: plain code references (translated word by word) or an (EN, DE) pair where it explains
        l_en, l_de = lines if isinstance(lines, tuple) else (
            lines, lines.replace("lines", "Zeilen").replace("line", "Zeile").replace("also", "auch"))
        lines = l_en
        what = ("%s: %s (%s %s)." % ("Layers" if len(lays) > 1 else "Layer", ", ".join(en_f), fn.split(" @")[0], l_en),
                "%s: %s (%s %s)." % ("Schichten" if len(lays) > 1 else "Schicht", ", ".join(de_f), fn.split(" @")[0], l_de))
        de_lines[what[0]] = what[1]
        title = ("%d layers" % len(lays)) if len(lays) > 1 else "1 layer"
        de_lines[title] = ("%d Schichten" % len(lays)) if len(lays) > 1 else "1 Schicht"
        an = {"key": key, "states": [state], "head": head, "title": title, "what": what[0], "kind": "layers", "layers": layers,
              "anim_speed": speed if isinstance(speed, int) else None, "source": "%s %s" % (fn, lines)}
        if speed == "walk":
            an["walk"] = True
            if walk_ss:
                an["state_speed"], an["state_speed_source"] = walk_ss
        out.append(an)
    return out


# a state that sets only the rider (imageIDUnk) and no horse picture
RIDER_ONLY = ("Only the rider moves: this state sets no horse picture (gfxNumber), so the horse keeps the picture it had before "
              "(%s line %d).",
              "Nur der Reiter bewegt sich: dieser Zustand setzt kein Pferdebild (gfxNumber), das Pferd behält sein Bild von vorher "
              "(%s Zeile %d).")
# the aim height that picks the archer's and crossbowman's aim / fire variant
AIM_WHAT = ("Aim height (jugglerCount, set by acquireShootTarget @ 0054b0d0 lines 151-166 for an ordered unit target and lines "
            "529-545 for one it finds itself): 0 = the distance value is over 100 or the target stands at about the shooter's "
            "height, 1 = the target stands more than 0x46 lower, -1 = more than 0x46 higher; a shot at the ground always -1 (line "
            "551); for buildings, walls and pitch the function does not write it, the old value stays (besides acquireShootTarget it is written only by "
            "UpdateSpearman lines 157, 261 and counted up by UpdateJuggler and UpdateFireEater - other units; searched 17.12.2026).",
            "Zielhöhe (jugglerCount, gesetzt von acquireShootTarget @ 0054b0d0 Zeilen 151-166 für ein befohlenes Einheitenziel und "
            "Zeilen 529-545 für eines, das er selbst findet): 0 = der Abstandswert ist über 100 oder das Ziel steht etwa so hoch "
            "wie der Schütze, 1 = das Ziel steht mehr als 0x46 tiefer, -1 = mehr als 0x46 höher; ein Schuss auf den Boden immer -1 "
            "(Zeile 551); bei Gebäuden, Mauern und Pech schreibt die Funktion den Wert nicht, der alte bleibt (außer acquireShootTarget schreibt es nur "
            "UpdateSpearman Zeilen 157, 261, UpdateJuggler und UpdateFireEater zählen es hoch - andere Einheiten; gesucht 17.12.2026).")
# what the pictures at the climbing offset show for a unit that may not climb (looked at by eye)
CLIMB_EYE = {23: ("they show the crossbow being spanned on the ground, not climbing (looked at by eye 06.12.2026)",
                  "sie zeigen das Spannen der Armbrust am Boden, kein Klettern (per Auge angesehen 06.12.2026)")}
CLIMB_STEPS = 12  # source: unitClimbing @ 0054c1c0 lines 60-66, 130-141 - field219 0..0x5f, index field219 / 8 = 0..11
CLIMB_TICKS = 8  # source: unitClimbing @ 0054c1c0 lines 130-141 - the index moves on every 8 updates of field219
CLIMB_WHAT = {
    "climb_up": (
        "Climbing up a ladderman's ladder (state 0x68, updateClimbing @ 0054bfc0 line 61): climbingDirection 0, the height rises "
        "by 0xf per round (unitClimbing @ 0054c1c0 lines 65-76) toward the top position (updateClimbing lines 93-97); the code "
        "takes the table the decompiler calls ...ClimbingDown (1 to 12, lines 137-141). One round of 12 pictures per climbingState, "
        "at most 5 rounds = 480 ticks (line 154), fewer when the height passes the top position (lines 77-83) - read in the code, not "
        "measured in the game.",
        "Hinaufklettern auf der Leiter eines Leiterträgers (Zustand 0x68, updateClimbing @ 0054bfc0 Zeile 61): climbingDirection 0, "
        "die Höhe steigt je Runde um 0xf (unitClimbing @ 0054c1c0 Zeilen 65-76) zur oberen Position (updateClimbing Zeilen "
        "93-97); der Code nimmt die Tabelle, die der Decompiler ...ClimbingDown nennt (1 bis 12, Zeilen 137-141). Eine Runde aus 12 "
        "Bildern je climbingState, höchstens 5 Runden = 480 Takte (Zeile 154), weniger, wenn die Höhe die der oberen Position übersteigt "
        "(Zeilen 77-83) - im Code gelesen, nicht im Spiel gemessen."),
    "climb_down": (
        "Climbing down a ladderman's ladder (state 0x68): climbingDirection 1, the height falls by 0x28 at the start and 0xf per "
        "round (updateClimbing @ 0054bfc0 lines 55-58, unitClimbing @ 0054c1c0 lines 67-70) toward the bottom position "
        "(updateClimbing lines 85-91); the code takes the table the decompiler calls ...ClimbingUp (12 to 1, lines 131-135). By the "
        "height check of lines 77-83 the climb down ends after the first round of 12 pictures - read in the code, not measured in "
        "the game.",
        "Hinabklettern auf der Leiter eines Leiterträgers (Zustand 0x68): climbingDirection 1, die Höhe sinkt zu Beginn um 0x28 und "
        "je Runde um 0xf (updateClimbing @ 0054bfc0 Zeilen 55-58, unitClimbing @ 0054c1c0 Zeilen 67-70) zur unteren Position "
        "(updateClimbing Zeilen 85-91); der Code nimmt die Tabelle, die der Decompiler ...ClimbingUp nennt (12 bis 1, Zeilen "
        "131-135). Nach der Höhenprüfung der Zeilen 77-83 endet das Hinabklettern nach der ersten Runde aus 12 Bildern - im Code "
        "gelesen, nicht im Spiel gemessen."),
}
CLIMB_TICKS_NOTE = ("one picture every 8 updates: picture = table[field219 / 8], field219 + 1 per update (unitClimbing @ 0054c1c0 "
                    "lines 60-62, 130-145)",
                    "ein Bild alle 8 Aktualisierungen: Bild = Tabelle[field219 / 8], field219 + 1 je Aktualisierung (unitClimbing "
                    "@ 0054c1c0 Zeilen 60-62, 130-145)")


def names_for(state, t=None):
    en, de = STATE_NAMES_UNIT.get((t, state)) or STATE_NAMES.get(state, ("State %s" % state, "Zustand %s" % state))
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
    enum = state_enum(fdir)
    for t in [int(x) for x in types.split(",")]:
        fn = UPDATE[t]
        addr, code = index[fn]
        sid = by_type[t]["values"]["DAT_SPRITE_ID"]
        entry = {"unit_type": t, "code_name": by_type[t]["code_name"], "sprite_id": sid, "gm1": gm_file(exe, sid),
                 "function": "%s @ %s" % (fn, addr), "states": []}
        ln = liga_note(fn)
        if ln:
            entry["liga_note"] = list(ln)
        if t in SIEGE:
            # siege engines: read by hand (SIEGE), the reader's guesses would be wrong (it took table offsets for picture bases)
            entry["top_gm1"] = None
            entry["state_form"] = "if chain"
            entry["read_by_hand"] = True
            entry["hand_note"] = [SIEGE_NOTE[0] % entry["function"], SIEGE_NOTE[1] % entry["function"]]
            sa = siege_anims(t, entry["function"], de_lines)
            if t == 58:
                entry["hand_note"] = [entry["hand_note"][0] + " " + TOWER_NOTE[0], entry["hand_note"][1] + " " + TOWER_NOTE[1]]
                sa = []
            if t in (58, 59):
                entry["hand_note"] = [entry["hand_note"][0] + " " + FLAG_NOTE[0], entry["hand_note"][1] + " " + FLAG_NOTE[1]]
            out["units"][str(t)] = entry
            spec[entry["code_name"]] = {"gm1": entry["gm1"], "palette": 2, "sprite_id": sid, "unit_type": t, "anims": sa}
            print(t, entry["gm1"], "siege engine, read by hand:", len(spec[entry["code_name"]]["anims"]), "animations")
            continue
        layered = bool(re.search("gmIDUnk = ", code))
        # the state blocks: a switch (most units) or a chain of state tests (batch 4: tunneler, lord, siege engines)
        sts = states(code, with_shared=True)
        if len(sts) < 3:
            sts = states_by_if(code, enum, STATE_LINES.get(t, ()))
        entry["state_form"] = "switch" if len(states(code)) >= 3 else "if chain"
        for label, line, block, shared in sts:
            a = [x for x in anims_of(block, line, layered, code) if (t, x["table"]) not in COVERED]
            if (t, label) == PIKE_MELEE_BASES[:2]:
                # one animation per table and height base (the base variable has three values)
                a = [x for x in a if x["gfx_base"]] + [dict(x, gfx_base=hex(int(b, 16) - 8), facing=True, step=8, base_var=b)
                                                       for x in a if not x["gfx_base"] for b in PIKE_MELEE_BASES[2]]
            sp = re.search(r"animationSpeed = (\d+);", block)
            off = re.search(r"animationSheetFrameOffset = (0x[0-9a-f]+|\d+);", block)
            if a or (off and label == "US_MOVE_TO_DESTINATION"):
                entry["states"].append({"state": label, "also": shared, "line": line, "anims": a,
                                        "anim_speed": int(sp.group(1)) if sp else None, "walk_offset": off.group(1) if off else None})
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
            if not bodies and entry["top_gm1"]:
                # only the rider moves: the state sets no horse picture (the knight's wall attack, UpdateKnight lines 305-322) -
                # shown alone from the rider file
                for tp in tops:
                    key = re.sub(r"[^a-z0-9]+", "_", ("%s_%s_rider_only" % (s["state"], tp["table"])).lower()).strip("_")
                    en_n, de_n = names_for(s["state"], t)
                    de_lines[en_n] = de_n
                    w_en, w_de = (RIDER_ONLY[0] % (entry["function"], tp["line"]), RIDER_ONLY[1] % (entry["function"], tp["line"]))
                    de_lines[w_en] = w_de
                    anims.append({"key": key, "states": s["also"] + [s["state"]], "head": en_n, "title": "table %s (rider only)"
                                  % tp["table"], "what": w_en, "kind": "table", "gm1": entry["top_gm1"], "gfx_base": tp["gfx_base"],
                                  "table": tp["table"], "anim_speed": s["anim_speed"], "facing": bool(tp["facing"]),
                                  "step": tp["step"], "source": "%s line %d (imageIDUnk, state %s from line %d)"
                                  % (entry["function"], tp["line"], s["state"], s["line"])})
            for a, tp in expanded:
                sk = (s["state"], a["table"], tp["table"] if tp else None, a.get("aim_height"), a.get("base_var"))
                if sk in seen:
                    continue
                seen.add(sk)
                key = re.sub(r"[^a-z0-9]+", "_", ("%s_%s%s" % (s["state"], a["table"], ("_" + tp["table"]) if tp else "")).lower()).strip("_")
                if a.get("aim_height") is not None:
                    key += "_aim%s" % a["aim_height"].replace("-", "m")
                if a.get("base_var"):
                    key += "_base%s" % a["base_var"]
                en_n, de_n = names_for(s["state"], t)
                de_lines[en_n] = de_n
                an = {"key": key, "states": s["also"] + [s["state"]], "head": en_n, "title": "table %s" % a["table"],
                      "what": "table %s" % a["table"], "kind": "table",
                      "gfx_base": a["gfx_base"], "table": a["table"], "anim_speed": s["anim_speed"],
                      "facing": bool(a["facing"]), "step": a["step"],
                      "source": "%s line %d (state %s from line %d)" % (entry["function"], a["line"], " / ".join(s["also"] + [s["state"]]),
                                                                        s["line"])}
                if a.get("aim_height") is not None:
                    an["title"] = "table %s, aim height %s (jugglerCount)" % (a["table"], a["aim_height"])
                    an["what"] = AIM_WHAT[0]
                    de_lines[AIM_WHAT[0]] = AIM_WHAT[1]
                if s["state"] == "US_MELEE_ATTACK" and t in MELEE_ORDER:
                    an["what"] = MELEE_ORDER[t][0]
                    de_lines[MELEE_ORDER[t][0]] = MELEE_ORDER[t][1]
                ew = EXTRA_WHAT.get((t, a["table"]))
                if ew:
                    an["what"] = ew[0]
                    de_lines[ew[0]] = ew[1]
                if a.get("base_var"):
                    an["title"] = "table %s, base %s" % (a["table"], a["base_var"])
                if a["step"] == 4:
                    an["facings"] = 4  # "facing / 2 + base + frame * 4": four directions
                if a.get("facing_shift"):
                    an["facing_shift"] = a["facing_shift"]
                    an["what"] = OPPOSITE[0] % (entry["function"], a["line"])
                    de_lines[an["what"]] = OPPOSITE[1] % (entry["function"], a["line"])
                if tp:
                    an["top"] = {"gm1": entry["top_gm1"], "gfx_base": tp["gfx_base"], "table": tp["table"], "facing": bool(tp["facing"]),
                                 "step": tp["step"], "source": "%s line %d (imageIDUnk, drawn over the body by renderUnits @ 004e7810 "
                                 "lines 215-234)" % (entry["function"], tp["line"])}
                    an["title"] = an["what"] = "table %s + rider %s" % (a["table"], tp["table"])
                anims.append(an)
        de_lines["Walk"] = "Laufen"
        de_lines["walking pictures"] = "Laufbilder"
        walk_lines = [code[:m.start()].count("\n") + 1 for m in re.finditer(r"animationSheetFrameOffset = 1;", code)]
        # the walk mode the move state sets: 0x10 (field234 0..15) for most, 8 (field231 0, 2 .. 14: every second picture) for the
        # slave and the horse archer (batch 3, 06.12.2026)
        mv = next((b for lab, _, b, sh in sts if "US_MOVE_TO_DESTINATION" in [lab] + sh), "")
        wm = re.search(r"field_0x30_animRelated = (0x[0-9a-f]+|\d+);", mv)
        mode = int(wm.group(1), 0) if wm else 0x10
        src = WALK_SRC_8 if mode == 8 else WALK_SRC
        moves = [{"key": "walk", "states": ["US_MOVE_TO_DESTINATION"], "head": "Walk", "title": "walking pictures",
                  "what": "walking pictures", "kind": "walk", "offset": "0x1",
                  "source": (src % entry["function"]) + "; animationSheetFrameOffset 1 while walking (lines %s)"
                  % ", ".join(map(str, walk_lines))}]
        if t in WALK_STATE_SPEED:
            moves[0]["state_speed"], moves[0]["state_speed_source"] = WALK_STATE_SPEED[t]
        # the third case (checker 06.12.2026): a long move delay makes the unit stand - stateBasedSpeed -1 and walk mode 0, so
        # neither walking nor running pictures
        hold = re.search(r"stateBasedSpeed = -1;", code)
        hold_de = {}
        if hold:
            ln = code[:hold.start()].count("\n") + 1
            moves[0]["what"] = STAND_HOLD[0] % (entry["function"], ln)
            hold_de[moves[0]["what"]] = STAND_HOLD[1] % (entry["function"], ln)  # into de.json only if no rider text replaces it
        # running: the function sets animationSheetFrameOffset 0x81 (second walking sheet, pictures 128-255; checker 06.12.2026)
        # also the pointer form "*(undefined4 *)((int)&...animationSheetFrameOffset + iVar15) = 0x81;" (UpdateEngineer line 828)
        run_lines = [code[:m.start()].count("\n") + 1
                     for m in re.finditer(r"animationSheetFrameOffset(?: \+ iVar\d+\))? = 0x81(?: - local_\d+)?;", code)]
        if run_lines:
            de_lines["Run"] = "Rennen"
            de_lines["running pictures"] = "Rennbilder"
            en_w, de_w = RUN_WHEN[t]
            if t in RUN_LIGA:
                en_w, de_w = en_w + " " + RUN_LIGA[t][1], de_w + " " + RUN_LIGA[t][2]
            de_lines[en_w] = de_w
            # the stateBasedSpeed set right after the first 0x81 (none there: the jump target sets 0, e.g. the assassin)
            after = code.splitlines()[run_lines[0]: run_lines[0] + 2]
            rs = next((int(m.group(1)) for m in (re.search(r"stateBasedSpeed = (\d+);", x) for x in after) if m), 0)
            moves.append({"key": "run", "states": RUN_STATES.get(t, ["US_MOVE_TO_DESTINATION"]), "head": "Run",
                          "title": "running pictures",
                          "what": en_w, "kind": "walk", "offset": "0x81", "state_speed": rs,
                          "state_speed_source": "%s line %d" % (entry["function"], run_lines[0] + 1),
                          "source": (src % entry["function"]) + "; animationSheetFrameOffset 0x81 while running (lines %s)"
                          % ", ".join(map(str, run_lines))})
            if t == 55:
                # the lord sets movementSpeed 2 for the way (UpdateLord line 110), not stateBasedSpeed - worker_frames "move_speed"
                moves[-1].update(move_speed=2, speed_source="UpdateLord @ 0056c560 line 110: movementSpeed 2 (the field at "
                                                             "manningEngineerRef + 0x38), stateBasedSpeed 0 from line 51")
        if mode == 8:
            for m in moves:
                m["walk_counter"] = list(range(0, 16, 2))
        if entry["code_name"] == "UT_A_HARCHER" and entry["top_gm1"]:
            # the rider shows the horse's picture number while riding, unless he shoots (updateUnits lines 620-625)
            moves[0]["title"] = "walking pictures + rider"
            de_lines["walking pictures + rider"] = "Laufbilder + Reiter"
            moves[0]["what"] = HARCHER_RIDE[0]
            de_lines[HARCHER_RIDE[0]] = HARCHER_RIDE[1]
            moves[0]["top"] = {"gm1": entry["top_gm1"], "add": "0x0",
                               "source": "updateUnits @ 00579300 lines 620-625: imageIDUnk = gfxNumber unless "
                                         "horseArcherShootingVariation is 4, 5 or 6, drawn over the horse by renderUnits @ 004e7810 "
                                         "lines 215-234"}
            for key, table, en_h, de_h in HARCHER_SHOOT:
                de_lines[en_h] = de_h
                de_lines[HARCHER_SHOOT_WHAT[0]] = HARCHER_SHOOT_WHAT[1]
                anims.append({"key": key, "states": ["US_RELOAD_WEAPONUnk", "US_MOVE_TO_DESTINATION"], "head": en_h,
                              "title": "table %s + rider %s" % (table, table),
                              "what": HARCHER_SHOOT_WHAT[0], "kind": "table", "gfx_base": "0x151", "body_still": True,
                              "table": table, "anim_speed": 1, "facing": True, "step": 8,
                              "source": "HorseArcher_DoShooting @ 00575820 lines 20, 57-85 (called from UpdateHorseArcher lines 128-131, "
                                        "160-167)",
                              "top": {"gm1": entry["top_gm1"], "gfx_base": "0x149", "table": table, "facing": True, "step": 8,
                                      "source": "HorseArcher_DoShooting @ 00575820 line 85: imageIDUnk = direction to the target "
                                                "+ 0x149 + frame * 8 (direction from lines 22-53)"}})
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
        for m in moves:
            if m["what"] in hold_de:
                de_lines[m["what"]] = hold_de[m["what"]]
        anims[0:0] = moves
        # climbing a ladder (state 0x68): only units whose Update function has that case and whose DAT_UNIT_CLIMB is 1 - the value
        # goes to unitCanClimb (setUnitValues @ 0053b8e0 lines 52-53), which the path finder gets (setDestinationForUnit @ 0053d3d0
        # lines 77, 98); the crossbowman has the case but 0 there, and its pictures at that offset show another animation
        climb = next((re.search(r"animationSheetFrameOffset = (0x[0-9a-f]+);", b) for lab, _, b, _sh in sts if lab == "0x68"), None)
        if climb and by_type[t]["values"].get("DAT_UNIT_CLIMB") != 1:
            seen_en, seen_de = CLIMB_EYE.get(t, ("what they show: not looked at", "was sie zeigen: nicht angesehen"))
            line = next(ln for lab, ln, _b, _sh in sts if lab == "0x68")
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
            de_lines[CLIMB_TICKS_NOTE[0]] = CLIMB_TICKS_NOTE[1]
            line = next(ln for lab, ln, _b, _sh in sts if lab == "0x68")
            for key, table, en_h, de_h in CLIMB:
                de_lines[en_h] = de_h
                de_lines[CLIMB_WHAT[key][0]] = CLIMB_WHAT[key][1]
                anims.append({"key": key, "states": ["0x68"], "head": en_h, "title": "table %s" % table, "what": CLIMB_WHAT[key][0],
                              "kind": "table", "gfx_base": hex(o - 8), "table": table, "facing": True, "step": 8,
                              "play_steps": CLIMB_STEPS, "ticks": CLIMB_TICKS, "ticks_note": CLIMB_TICKS_NOTE[0],
                              "source": "%s line %d: state 0x68 sets animationSheetFrameOffset %s; unitClimbing @ 0054c1c0 lines "
                                        "143-145: gfxNumber = %s + table * 8 - 8 + facing" % (entry["function"], line, climb.group(1),
                                                                                              climb.group(1))})
        for h_ in HAND_ANIMS.get(t, []):
            h_ = dict(h_)
            for k_, v_ in h_.pop("_de", {}).items():
                de_lines[h_[k_]] = v_  # the German text of the hand-read animation (head, title, what)
            if "layers" in h_:
                # a layer from the unit's second file (the rider): "gm1": "top" -> the file the function puts into gmIDUnk
                h_["layers"] = [dict(L, gm1=entry["top_gm1"]) if L.get("gm1") == "top" else dict(L) for L in h_["layers"]]
            anims.append(h_)
        if t in HAND_NOTES:
            entry["hand_note"] = list(HAND_NOTES[t])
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
