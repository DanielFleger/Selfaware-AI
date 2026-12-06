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
          75: "UpdateArabianSwordsman", 76: "UpdateFireThrower"}  # source: function names in the engine-knowledge export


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
        for k2 in range(k + 1, min(len(stmts), k + 40)):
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
            for cvar, cval in consts.items():
                expr = re.sub(r"\b%s\b" % cvar, cval, expr)
            const = re.findall(r"0x[0-9a-f]+|\b\d{3,}\b", expr)
            const = [c if c.startswith("0x") else hex(int(c)) for c in const]
            if const and re.search(r"\+ -8\b", expr):
                const[0] = hex(int(const[0], 16) - 8)  # "base + -8 + frame * 8": the picture of frame 1 is base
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
               "US_FIRE_WEAPONUnk": ("Shoot (spearmen: wait)", "Schießen (Lanzenträger: Warten)"), "US_DEATH_01": ("Die", "Sterben"), "US_DEATH_02": ("Die", "Sterben"),
               "US_DEATH_03": ("Die", "Sterben"), "US_STONE_DEATH_03": ("Die", "Sterben"), "US_SIT_DOWNUnk": ("Sit (down, sitting, up)", "Sitzen (Hinsetzen, Sitzen, Aufstehen)"),
               "US_STAND_UPUnk": ("Stand up", "Aufstehen"), "US_LOOK_AROUNDUnk": ("Look around", "Umsehen"), "US_DIG": ("Dig", "Graben"),
               "US_MOVE_TO_DESTINATION": ("Walk", "Laufen"),
               "US_ASSASSIN_THROWING_HOOK": ("Throw the hook", "Haken werfen"),
               "US_ASSASSIN_CLIMBING_UP": ("Climb up the wall", "Mauer hochklettern"),
               "US_ASSASSIN_START_CLIMBING_DOWN": ("Start climbing down", "Abstieg beginnen")}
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
        "Climbing up the rope. Over the assassin the game draws the rope from gm/assasin_rope.gm1 (7 pictures, counted in the file "
        "06.12.2026): picture 7 for a wall lower than 0x46, 6 under 100, 5 under 0x82, 4 under 0xa0, 3 under 0xbe, 2 under 0xd2, "
        "else 1 (imageIDUnk, UpdateAssassin lines 647-664) - not laid into the strip. The climb ends when its count of climbing "
        "steps (field323_0x418, animation steps outside 10-16, lines 682-687) reaches the wall height - 0x23 (lines 689-699).",
        "Klettern am Seil. Über den Meuchelmörder zeichnet das Spiel das Seil aus gm/assasin_rope.gm1 (7 Bilder, in der Datei gezählt "
        "06.12.2026): Bild 7 bei einer Mauer niedriger als 0x46, 6 unter 100, 5 unter 0x82, 4 unter 0xa0, 3 unter 0xbe, 2 unter "
        "0xd2, sonst 1 (imageIDUnk, UpdateAssassin Zeilen 647-664) - nicht in den Streifen gelegt. Das Klettern endet, wenn die "
        "Zahl der Kletterschritte (field323_0x418, Animationsschritte außerhalb 10-16, Zeilen 682-687) die Mauerhöhe - 0x23 "
        "erreicht (Zeilen 689-699)."),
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
WALK_STATE_SPEED = {74: (2, "UpdateHorseArcher @ 0057ab50 lines 133-155: 2 while moveInstructionSpeedDelayTracker is 0 and "
                            "isMatchingSpeed is off, else 0")}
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
# a state that sets only the rider (imageIDUnk) and no horse picture
RIDER_ONLY = ("Only the rider moves: this state sets no horse picture (gfxNumber), so the horse keeps the picture it had before "
              "(%s line %d).",
              "Nur der Reiter bewegt sich: dieser Zustand setzt kein Pferdebild (gfxNumber), das Pferd behält sein Bild von vorher "
              "(%s Zeile %d).")
# the aim height that picks the archer's and crossbowman's aim / fire variant
AIM_WHAT = ("Aim height (jugglerCount, set by acquireShootTarget @ 0054b0d0 lines 151-166 for an ordered unit target and lines "
            "529-545 for one it finds itself): 0 = the distance value is over 100 or the target stands at about the shooter's "
            "height, 1 = the target stands more than 0x46 lower, -1 = more than 0x46 higher; a shot at the ground always -1 (line "
            "551); for buildings, walls and pitch the function does not write it, the old value stays (checker 06.12.2026: no other "
            "writer in the export).",
            "Zielhöhe (jugglerCount, gesetzt von acquireShootTarget @ 0054b0d0 Zeilen 151-166 für ein befohlenes Einheitenziel und "
            "Zeilen 529-545 für eines, das er selbst findet): 0 = der Abstandswert ist über 100 oder das Ziel steht etwa so hoch "
            "wie der Schütze, 1 = das Ziel steht mehr als 0x46 tiefer, -1 = mehr als 0x46 höher; ein Schuss auf den Boden immer -1 "
            "(Zeile 551); bei Gebäuden, Mauern und Pech schreibt die Funktion den Wert nicht, der alte bleibt (Prüfer 06.12.2026: "
            "kein anderer Schreiber im Export).")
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
        for label, line, block, shared in states(code, with_shared=True):
            a = anims_of(block, line, layered, code)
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
                    en_n, de_n = names_for(s["state"])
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
                en_n, de_n = names_for(s["state"])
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
        mv = next((b for lab, _, b, sh in states(code, with_shared=True) if "US_MOVE_TO_DESTINATION" in [lab] + sh), "")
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
        run_lines = [code[:m.start()].count("\n") + 1 for m in re.finditer(r"animationSheetFrameOffset = 0x81;", code)]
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
            moves.append({"key": "run", "states": ["US_MOVE_TO_DESTINATION"], "head": "Run", "title": "running pictures",
                          "what": en_w, "kind": "walk", "offset": "0x81", "state_speed": rs,
                          "state_speed_source": "%s line %d" % (entry["function"], run_lines[0] + 1),
                          "source": (src % entry["function"]) + "; animationSheetFrameOffset 0x81 while running (lines %s)"
                          % ", ".join(map(str, run_lines))})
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
            de_lines[CLIMB_TICKS_NOTE[0]] = CLIMB_TICKS_NOTE[1]
            line = next(ln for lab, ln, _ in states(code) if lab == "0x68")
            for key, table, en_h, de_h in CLIMB:
                de_lines[en_h] = de_h
                de_lines[CLIMB_WHAT[key][0]] = CLIMB_WHAT[key][1]
                anims.append({"key": key, "states": ["0x68"], "head": en_h, "title": "table %s" % table, "what": CLIMB_WHAT[key][0],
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
