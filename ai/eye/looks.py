"""Which pictures belong to whom: ai/catalog/looks.json, so that the page can draw a match of which only the lives were written down
(lives.py) - who was where and did what, but not which picture the game showed.

    py -3.11 ai/eye/looks.py <folder of the source of OpenSHC> <folder of the game> <saved game> ...

makes the catalogue anew. It holds numbers of pictures, never a picture. Three sources, each for what it tells for sure:
- the game's code: which row of pictures a unit goes through in which state (UpdateSwordsman and its like), and the tables for it in the exe
- the saved games: what a building of a kind looks like tile by tile, which state hides a unit, and which of the code's rows is really seen
- updateUnits 0x0053D3E0: how the picture of a walking unit is reckoned, the same for all: direction + first of the row + 8 * step

`test` tells of how many units in the saved games the picture that stands there is among those the catalogue gives for them.
"""

import glob
import json
import os
import re
import struct
import sys
from array import array
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from ai.eye import saved  # noqa: E402 - the folder of the repo has to be on the path first
from ai.eye import scene as scenes  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "catalog", "looks.json")
PROPERTIES = 0x00B4DF4C  # source: DAT_UnitPropertiesDefinedData; +0x14 the functions, +0x154 the file of pictures, +0x294 how many pictures one is made of, +0x8B78 the rows
ORGANISMS, BUILT = 0x00B47E14, 0x005B7974  # source: DAT_OrganismDefinedData and DAT_BuildingDefinedData; +0xC74 how a tree sways, +0x7E1C how a flag waves
# how a walking unit goes through its pictures: {loopAnimationType: (how many steps, pictures from one step to the next)}. source: updateUnits
LOOPS = {16: (16, 8), 21: (16, 8), 14: (7, 16), 18: (18, 8), 24: (24, 8), 8: (8, 16), 9: (8, 8), 12: (12, 8), 17: (16, 1)}
TURN = "u.facingDirectionMapOrientationCorrected"
PILE, INN, GROUND_TILES = 10, 22, 80400
# BuildingType.hpp: the ordinary square buildings whose graphic banks follow the view's angle.
NORMAL_HOUSES = {1, 11, 12, 13, 14, 16, 17, 18, 24}
UNIT = ("unitType", "state", "gfxNumber", "facingDirectionMapOrientationCorrected", "animationSheetFrameOffset", "loopAnimationType", "logicalState", "isHidden")  # fmt: skip
UNIT += ("resourceToDeposit", "spriteID", "overlaySpriteID", "graphicSize", "overlayImageID", "imageID2", "calculatedOwnerPlayerIndex", "owner", "fixedRng")
UNIT += ("overlayImageYOffset", "imageID2YOffset_OR_trailImageID", "gfxYOffset", "renderBatchMode", "spriteOriginX", "spriteOriginY")


# ---- what the code says
def plain(text):
    """The code of one update function with short names: u. for the unit, T. for the rows of pictures."""
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"(DAT_UnitsState\.|this->)units\[(DAT_CurrentUnitSlotID|_slot|unitID)\]\s*\.", "u.", text)
    text = re.sub(r"DAT_UnitPropertiesDefinedData\s*\.animationFrames\s*\.", "T.", text)
    return re.sub(r"\s+", " ", text.replace("OpenSHC::Map::Units::States::", "").replace("OpenSHC::Map::Units::", ""))


def closed(text, at):
    """Where the brace closes that was opened just before."""
    depth = 1
    while depth:
        depth += {"{": 1, "}": -1}.get(text[at], 0)
        at += 1
    return at


def cases(text):
    """[(names of states, what is done in them)]: of a switch over the state or of a row of ifs."""
    found, switch = [], re.search(r"switch \( ?(?:\(?\w*\)? ?)?u\.state\.\w+ ?\) ?\{", text)
    if not switch:
        at, one = 0, r"(?:\w*[sS]tate|u\.state\.\w+) == \w+"
        for its in re.finditer(r"if \((%s(?: \|\| %s)*)\) \{" % (one, one), text):
            if its.start() >= at:
                at = closed(text, its.end())
                found.append((re.findall(r"== (\w+)", its[1]), text[its.end() : at - 1]))
        return found
    at, end, names, start, depth = switch.end(), closed(text, switch.end()) - 1, [], None, 0
    label = re.compile(r"(?:case ([\w:]+)|default) ?:(?!:)")
    while at < end:
        depth += {"{": 1, "}": -1}.get(text[at], 0)
        its = label.match(text, at) if not depth else None
        if its:
            if start is not None and text[start:at].strip():
                found.append((names, text[start:at]))
                names = []
            names, start = [*names, its[1] or "default"], its.end()
        at = its.end() if its else at + 1
    return [*found, (names, text[start:end])]


def reckoned(term):
    """[what each of the eight directions adds, the first picture, how far it is to the next one] of the term for a picture, else None."""
    term = re.sub(r"\(char\)T\.\w+ ?\[u\.animationCycleNumber\]", "F", term.replace(TURN, "D").replace("u.animationFrame", "F").replace("direction", "D"))
    term = term.replace("spriteOffset", "0").replace("gfxBase", "0").replace("/", "//")  # of the other lord and of the jester's second suit
    if re.search(r"[^DF\d\s()+*/%-]", term):
        return None
    value = lambda turn, frame: eval(term, {"__builtins__": {}}, {"D": turn, "F": frame})  # noqa: E731, S307 - only numbers and signs, as tested above
    turns = [value(turn, 0) for turn in range(8)]
    return [[one - min(turns) for one in turns], min(turns), value(0, 1) - value(0, 0)]


def rows(text, tables, *, layered=False):
    """The walking loop and the frame rows for one state, with a separate overlay row when needed."""
    walk, still, overlay, names, first, every, fresh = [], [], [], [], None, 1, False
    for its in re.finditer(r"u\.(gfxNumber|overlayImageID|animationFrame|animationSheetFrameOffset|loopAnimationType|animationSpeed) ?= ?([^=;][^;]*);", text):
        what, term = its[1], its[2].strip()
        if what == "animationSpeed":
            every = int(term) + 1 if term.isdigit() else every
        elif what == "animationSheetFrameOffset":
            first = [int(one) for one in re.findall(r"\b\d+\b", term.split("?")[-1])]
            walk += [[walk[-1][0], one] for one in first] if walk else []
        elif what == "loopAnimationType" and term.isdigit() and int(term) in LOOPS:
            walk += [[int(term), one] for one in first or [None]]
        elif what == "animationFrame" and (row := re.search(r"T\.(\w+)", term)):
            names = [row[1]] if fresh else [*names, row[1]]
            fresh = False
        elif (what == "gfxNumber" or layered and what == "overlayImageID") and (its := reckoned(term)):
            frames = [[one for one in tables[name][: next((n for n, one in enumerate(tables[name]) if one <= 0), None)]] for name in dict.fromkeys(names)] if its[2] else [[0]]
            pictures = still if what == "gfxNumber" else overlay
            pictures.extend([row, every if its[2] else 1, its[1], its[0], its[2]] for row in frames if row)
            fresh = True
    return {"walk": walk, "still": still, **({"overlay": overlay} if overlay else {})}


def way(lot, every, base, step, *those, **more):
    return {"lot": lot, "every": every, "base": base, "step": step, "of": those, **more}


# What a fighter does while he stands or shoots, one movement after the other: {kind: {state: way(by what it is chosen, ticks a picture, first picture, step,
# one line for each choice: "once, one after the other > then again and again")}}. Chosen by: nr - the number of the unit; uid - the lot the game gives each
# unit at its birth, which no recording tells, so the unit's own number stands for it; aim - level, from above, from below. A name is a table of the game,
# =n a single picture; @ another first picture, : other ticks. rests: who has just begun to stand still does so for (lot & mask) * times + plus pictures;
# ahead: the first pictures the game leaves out, number & ahead; up: how he gets up again; wall: what he does where nobody sits down (None: he only stands)
# under: the second picture, horse or rider; apart: the rider turns by himself, to whom he shoots at, and his pictures begin so many turns further on
COURSES = {  # source: UpdateCrusaderArcher.cpp, UpdateCrossbowman.cpp and so on, each for its kind; the states in Units/States/UnitState_*.hpp
    22: {
        4: way("aim", 3, 249, 8, "crusaderArcherDrawArrow >"),
        5: way("aim", 3, 313, 8, "crusaderArcherAimLevel >", "crusaderArcherAimUp@441 >", "crusaderArcherAimDown@537 >"),
        6: way("aim", 3, 377, 8, "crusaderArcherShoot >", "crusaderArcherShoot@473 >", "crusaderArcherShoot@569 >"),
        7: way("nr", 3, 640, 4, "> crusaderArcherCheer"),
        8: way("nr", 6, 688, 1, "> crusaderArcherIdleStanding2", "> crusaderArcherIdleStanding1", up="archerStandUp@704"),
        11: way("nr", 3, 704, 1, "crusaderArcherSitDown > crusaderArcherSitting1 crusaderArcherSitting2", rests=(31, 4, 3), ahead=15, wall=None),
    },
    23: {
        1: way("uid", 4, 144, 1, "> crossbowmanIdle2", "> crossbowmanIdle1"),
        2: way("uid", 4, 128, 1, "> crossbowmanIdle4", "> crossbowmanIdle3"),
        4: way("aim", 3, 393, 8, "crossbowmanWindCrossbow >"),
        5: way("aim", 3, 225, 8, "crossbowmanAimLevel >", "crossbowmanAimUp >", "crossbowmanAimDown >"),
        6: way("aim", 3, 225, 8, "crossbowmanShootLevel >", "crossbowmanShootUp >", "crossbowmanShootDown >"),
    },
    24: {
        1: way("nr", 6, 560, 1, "> spearmanIdle1", "> spearmanIdle2", "> spearmanIdle3", "> spearmanIdle4"),
        2: way("nr", 4, 544, 1, "> spearmanIdle6", "> spearmanIdle5"),
        6: way("uid", 5, 477, 4, "> spearmanCheer2", "> spearmanCheer1"),
    },
    25: {
        1: way("uid", 3, 200, 1, "pikemanIdle2@192:4 pikemanSitDown > pikemanSitting1 pikemanSitting2", "pikemanIdle1@192:4 pikemanSitDown > pikemanSitting1 pikemanSitting2", ahead=7, wall=("> pikemanIdle2@192:4", "> pikemanIdle1@192:4")),
        2: way("uid", 4, 192, 1, "> pikemanIdle2", "> pikemanIdle1"),
        3: way("uid", 5, 121, 8, "> pikemanCheer2", "> pikemanCheer1"),
    },
    26: {1: way("nr", 3, 432, 1, "> macemanIdle1"), 2: way("uid", 4, 416, 1, "> macemanIdle3", "> macemanIdle2"), 3: way("nr", 5, 349, 4, "> macemanCheer")},
    27: {1: way("nr", 6, 321, 1, "> swordsmanIdle1", "> swordsmanIdle2", "> swordsmanIdle3", "> swordsmanIdle4"), 3: way("nr", 5, 344, 1, "> swordsmanCheer")},
    28: {
        1: way("nr", 6, 249, 8, "> knightRiderIdle", under=("> knightHorseIdle2@377", "> knightHorseIdle1@873")),
        3: way("nr", 9, 249, 8, "> knightRiderCheer", under=("> knightHorseCheer@473",)),
    },
    30: {
        1: way("nr", 6, 392, 1, *("engineerSitDown > " + " ".join("engineerSitting%d" % n for n in order) for order in ((1, 2, 2, 4, 6, 7), (2, 3, 4, 5, 7, 1), (3, 2, 5, 6), (2, 4, 6, 7, 1, 2)))),  # which one is next the game draws by lot
        2: way("nr", 4, 376, 1, "> engineerStandingIdle2", "> engineerStandingIdle1"),
    },
    37: {1: way("uid", 3, 400, 1, "> monkIdle2", "> monkIdle1"), 2: way("uid", 4, 384, 1, "> monkIdle4", "> monkIdle3")},
    70: {
        4: way("aim", 3, 473, 8, "arabianArcherDrawArrow >", "arabianArcherDrawArrow@665 >", "arabianArcherDrawArrow >"),
        5: way("aim", 3, 473, 8, "arabianArcherAim >", "arabianArcherAim@665 >", "arabianArcherAim >"),
        6: way("aim", 3, 473, 8, "arabianArcherShoot >", "arabianArcherShoot@665 >", "arabianArcherShoot@281 >"),
        7: way("nr", 3, 876, 1, "> arabianArcherCheer"),
        8: way("nr", 1, 0, 1, "> =867", "> =866"),
        11: way("nr", 3, 864, 1, *("arabianArcherSitDown > arabianArcherSitting%d:5" % n for n in (1, 2, 3, 4)), rests=(15, 1, 3), ahead=15, wall=None),
    },
    71: {1: way("nr", 6, 256, 1, "> slaveIdle1", "> slaveIdle2", "> slaveIdle3", "> slaveIdle4"), 2: way("nr", 4, 272, 1, "> slaveIdle6", "> slaveIdle5")},
    72: {
        4: way("aim", 3, 449, 8, "slingerLoadSling >", "slingerLoadSling@545 >", "slingerLoadSling@353 >"),
        5: way("aim", 1, 449, 8, "slingerSwingSling >", "slingerSwingSling@545 >", "slingerSwingSling@353 >"),
        6: way("aim", 2, 449, 8, "slingerThrow >", "slingerThrow@545 >", "slingerThrow@353 >"),
        8: way("nr", 6, 648, 1, "> slingerIdleStanding2", "> slingerIdleStanding1", up="slingerStandUp@664"),
        11: way("nr", 4, 664, 1, "slingerSitDown > slingerSitting1", "slingerSitDown > slingerSitting2", rests=(7, 1, 2), ahead=15, wall=None),
    },
    73: {1: way("nr", 6, 784, 1, "> assassinIdle1", "> assassinIdle2", "> assassinIdle3", "> assassinIdle4")},
    74: {4: way("aim", 2, 329, 8, "> =1", under=("horseArcherShootDraw horseArcherShootHold > horseArcherShootRelease horseArcherShootDraw horseArcherShootHold",), apart=2)},
    75: {1: way("nr", 4, 368, 1, *("> arabianSwordsmanIdle%d" % n for n in (1, 2, 3, 4))), 3: way("nr", 5, 352, 1, "> arabianSwordsmanCheer")},
    76: {
        4: way("aim", 7, 313, 8, "fireThrowerPrepareThrow >"),
        5: way("aim", 2, 313, 8, "fireThrowerAim >"),
        6: way("aim", 3, 313, 8, "fireThrowerThrow >"),
        8: way("nr", 4, 544, 1, "> fireThrowerIdle4", "> fireThrowerIdle3"),
        11: way("nr", 4, 560, 1, "> fireThrowerIdle1", "> fireThrowerIdle2"),
    },
}  # fmt: skip


def courses(tables):
    """COURSES with the pictures themselves: {kind: {state: {"lot", "of": [[rows once, rows again and again], ...], ...}}}, a row as in `rows`."""
    found = {}
    for kind, its in COURSES.items():
        for state, told in its.items():

            def row(word, told=told):
                name, base, every = re.fullmatch(r"(=?\w+)(?:@(\d+))?(?::(\d+))?", word).groups()
                frames = [int(name[1:])] if name[0] == "=" else list(tables[name])
                frames = frames[: next((n for n, one in enumerate(frames) if one <= 0), None)]
                turns = [turn * told["step"] // 8 for turn in range(8)] if told["step"] > 1 else [0] * 8
                return [frames, int(every or told["every"]), int(base or told["base"]), turns, told["step"]]

            both = lambda text, row=row: [[row(word) for word in part.split()] for part in text.split(">")]  # noqa: E731
            course = {"lot": told["lot"], "of": [both(text) for text in told["of"]]}
            if "rests" in told:
                course["rests"] = [told["every"], *told["rests"]]
            course |= {"ahead": told["ahead"]} if "ahead" in told else {}
            course |= {"up": row(told["up"])} if "up" in told else {}
            course |= {"wall": told["wall"] and [both(text) for text in told["wall"]]} if "wall" in told else {}
            course |= {"under": [both(text) for text in told["under"]]} if "under" in told else {}
            course |= {"apart": told["apart"]} if "apart" in told else {}
            found.setdefault(kind, {})[state] = course
    return found


def drawn(source, exe):
    """{name: the pictures} of the game's tables of movements, each with the zero it ends with."""
    with open(os.path.join(source, "Map", "AnimationFrameData.hpp"), encoding="utf-8") as file:
        return {name: struct.unpack("%sb" % many, exe.read(PROPERTIES + 0x8B78 + int(at, 16), int(many))) for name, many, at in re.findall(r"char (\w+)\[(\d+)\]; // (0x\w+)", file.read())}


def code(source, exe):
    """{kind: {state: rows}}, the kinds that hide nothing of their own; and the names of the states."""
    units = os.path.join(source, "Map", "Units")
    states = {}
    for path in glob.glob(os.path.join(units, "States", "*.hpp")):
        with open(path, encoding="utf-8", errors="replace") as file:
            states |= {name: int(number, 0) for name, number in re.findall(r"\b(US\w*)\s*=\s*(0x[0-9a-fA-F]+|\d+)", file.read())}
    tables = drawn(source, exe)
    does = {}
    for path in glob.glob(os.path.join(units, "Update*.cpp")):
        with open(path, encoding="utf-8", errors="replace") as file:
            text = file.read()
        its = does.setdefault(int(re.search(r"FUNCTION: STRONGHOLDCRUSADER (0x\w+)", text)[1], 16), defaultdict(lambda: {"walk": [], "still": []}))
        text = plain(text)
        blocks = cases(text)
        # UpdateLord handles all six deaths in a single branch outside its state tests.
        death = re.search(r"isUnitInDeathState\([^)]*\) != FALSE\) \{", text)
        if death:
            names = [name for name in states if name.startswith(("US_DEATH_", "US_STONE_DEATH_"))]
            blocks.append((names, text[death.end() : closed(text, death.end()) - 1]))
        layered = os.path.basename(path) == "UpdateHorseArcher.cpp"
        for names, part in blocks:
            found = rows(part, tables, layered=layered)
            for name in names:
                if name.split("::")[-1] in states:
                    for what, those in found.items():
                        its[states[name.split("::")[-1]]].setdefault(what, []).extend(those)
    functions = struct.unpack("<80I", exe.read(PROPERTIES + 0x14, 320))
    return {kind: does[at] for kind, at in enumerate(functions) if at in does}, states


def moves(source, exe):
    """{kind of building: {which of its pictures: [a picture every so many ticks, the pictures]}}, 0 for animationFrame: the rows UpdateBakery and its like take for
    animationFrame. Which of the rows is next hangs on what its worker does, which the lives tell only roughly: they are played in turn."""
    text = open(os.path.join(source, "Map", "Buildings", "BuildingDefinedData.hpp"), encoding="utf-8").read()
    where = {name: (int(at, 16), int(many)) for name, many, at in re.findall(r"(\w+Frames\w*)\[(\d+)\]; // (0x\w+)", text)}
    (path,) = glob.glob(os.path.join(source, "**", "BuildingType.hpp"), recursive=True)
    kinds = {name.replace("_", ""): int(number, 0) for name, number in re.findall(r"BT_(\w+) = (\w+)", open(path, encoding="utf-8").read())}
    found = {}
    for path in glob.glob(os.path.join(source, "Map", "Buildings", "Update*.cpp")):
        name = re.sub(r"^(Good|Bad)Building|s?Workshop$", "", os.path.basename(path)[6:-4]).replace("Armorer", "Armourer").replace("HuntersPost", "HuntersHut")
        kind = kinds.get(name.upper())
        code = re.sub(r"\s+", " ", re.sub(r"//[^\n]*", "", open(path, encoding="utf-8").read()))
        if kind is None or kind in WORK or "animationFrame =" not in code:
            continue
        rows = []
        for name, its, after in re.findall(r"frame = (?:\(char\))? ?DAT_BuildingDefinedData ?\.(\w+Frames\w*) ?\[([^;]*);(.{0,420})", code, flags=re.I):
            add = re.search(r"\] \+ (\d+)$", its) or re.search(r"animationFrame = frame \+ (\d+);", after)
            if "Shared" not in name and "Secondary" not in name and "GateHouse" not in name and "DrawBridge" not in name and name in where:
                rows.append((*where[name], int(add[1]) if add else 0))
        frames = []
        for at, many, add in dict.fromkeys(rows):
            row = struct.unpack("%db" % many, exe.read(BUILT + at, many))
            frames += [one + add for one in row[: next((n for n, one in enumerate(row) if one <= 0), many)]]
        if frames:
            found[kind] = {0: [4, frames]}  # source: animAdvanceThrottle, 4 in nearly all buildings of 35 saved games
    wings, sacks = (exe.read(BUILT + where["MillAnimationFrames%d" % n][0], 16) for n in (1, 2))  # source: UpdateMill; every second tick
    found[kinds["MILL"]] = {4: [2, [one for one in wings if one]], 1: [2, [one + 15 for one in sacks if one]]}
    return found


# What is to be seen in a house while its worker is in it: {kind of house: (kind of worker, the states he is in it: at work and making ready, the rows of
# pictures one after the other, with which row it goes on after the last)}. A row: (the table, what is added to it, how it fades a tick: below zero it comes
# into sight, above zero out of it, and then a step; the picture beside it or None, its steps from and to). What is made is not in the lives: crossbows,
# swords and pikes are what most of the houses at work in the saved games make. source: UpdateFletchersWorkshop and its like, as they go in a skirmish
WORK = {  # source: the Update*.cpp of each house and of its worker, DAT_BuildingDefinedData
    3: (3, (5, 6), [("WoodcuttersHutAnimationFrames", 0, 0, None)], 0),
    6: (10, (1,), [("PitchRigAnimationFrames2", 0, -1, None), *[("PitchRigAnimationFrames1", 0, 0, None)] * 3, ("PitchRigAnimationFrames3", 0, 0, None, 0, 40), ("PitchRigAnimationFrames3", 0, 1, None, 40, None)], 0),
    7: (6, (3,), [("HuntersPostAnimationFrames1", 0, -0.5, None, 0, 16), *[("HuntersPostAnimationFrames2", 0, 0, None)] * 6, ("HuntersPostAnimationFrames3", 0, 2, None, 0, 16)], 0),
    12: (4, (4, 5), [("FletcherCrossbowAnimationFrames", 36, -1, None)], 0),
    13: (19, (5, 6), [("BlacksmithsWorkshopAnimationFrames%d" % n, 24, 0, None) for n in (3, 6, 6, 7)], 0),
    14: (18, (5, 6), [("PoleturnersWorkshopAnimationFrames1", 0, -1, None), *[("PoleturnersWorkshopAnimationFrames2", 61, -1, None)] * 2, ("PoleturnersWorkshopAnimationFrames3", 61, 1, None)], 0),
    15: (20, (5, 6), [("ArmorersWorkshopAnimationFrames2", 0, -1, None), ("ArmorersWorkshopAnimationFrames3", 0, 2, None)], 0),
    16: (21, (5, 6), [("AnimTanner", 0, -1, None), *[("AnimTanner2", 12, 0, None), ("AnimTanner3", 0, 0, None)] * 2, ("AnimTanner2", 12, 0, None), ("AnimTanner4", 0, 1, None),
                      ("TannersWorkshopAnimationFrames2", 25, -1, None), ("AnimTanner5", 25, 1, None), ("AnimTanner6", 51, -1, None)], 0),
    17: (16, (3, 4), [("BakeryAnimationFrames1", 0, -2, 0, 0, 100), *[("BakeryAnimationFrames1", 0, 0, 65 + n, 100 + 94 * n, 194 + 94 * n) for n in range(3)], ("BakeryAnimationFrames1", 0, 0, 68, 382, None), ("BakeryAnimationFrames2", 0, 2, 68)], 0),
    18: (17, (5, 6), [("BreweryAnimationFrames%d" % n, add, 0, None) for n, add in ((1, 0), (4, 16), (2, 0), (4, 16), (2, 0), (4, 16), (5, 32), (3, 0))], 4),
}  # fmt: skip
FIRES = {13: ("BlacksmithsWorkshopAnimationFrames1", 0), 18: ("BreweryAnimationFrames6", 48)}  # beside the work, while somebody is in the house. # source: UpdateBlacksmithsWorkshop, UpdateBrewery
SMOKES = (13, 17, 18)  # whose chimney smokes as long as somebody is employed there. # source: UpdateBlacksmithsWorkshop, UpdateBakery, UpdateBrewery: SecondaryOverlayAnimationFrames + 16


# The people in a quarry and in an iron mine are pictures of the house and go round as long as it is staffed, each waiting for the others: {kind of house: (ticks
# a step, how many have to work there, whether the picture is looked up after the step, {which: (its place among the pictures of the house, {state: (the
# table or None, what is added to it, (for whom it waits, in which state, at which step), the next state)})})}, in the order of the game's code
CLOCKS = {  # source: UpdateQuarry.cpp and UpdateIronMine.cpp
    20: (1, 3, False, {
        "saw": (1, {0: (None, 1, ("stone", 7), 1), 1: ("QuarryAnimationFrames1", 0, None, 2), 2: (None, 33, ("stone", 9), 3), 3: ("QuarryAnimationFrames2", 1, None, 4), 4: (None, 18, ("block", 0), 5),
                    5: ("QuarryAnimationFrames3", 1, None, 6), 6: ("QuarryAnimationFrames4", 1, None, 0)}),
        "crane": (2, {0: (None, 122, ("stone", 7), 1), 1: ("QuarryAnimationFrames5", 61, None, 2), 2: (None, 85, ("stone", 9), 3), 3: ("QuarryAnimationFrames6", 83, None, 4), 4: (None, 102, ("block", 0), 5),
                      5: ("QuarryOxState5AnimationFrames", 102, None, 6), 6: ("QuarryAnimationFrames7", 108, None, 0)}),
        "stone": (3, {**{n: ("QuarryAnimationFrames%d" % (8 + n), 122, None, (3, 4, 5, 6)) for n in range(3)}, **{n: ("QuarryAnimationFrames%d" % (8 + n), 134, None, 7) for n in range(3, 7)}, 7: (None, 141, ("crane", 2), 8),
                      8: ("QuarryAnimationFrames15", 141, None, 9), 9: ("QuarryAnimationFrames16", 165, None, 10), 10: ("QuarryAnimationFrames17", 185, None, 11), 11: (10, 191, None, (0, 2, 1, 1))}),
        "block": (4, {0: (None, 193, ("crane", 6), 1), 1: ("QuarryAnimationFrames18", 193, None, 0)}),
    }),
    5: (2, 1, True, {
        "men": (1, {0: ("IronMineAnimationFrames1", 0, None, 1), 1: ("IronMineAnimationFrames3", 118, None, 2), 2: ("IronMineAnimationFrames2", 0, None, 3), 3: ("IronMineAnimationFrames4", 38, None, 4),
                    4: (None, 59, ("oven", 1), 5), 5: ("IronMineAnimationFrames5", 58, None, 0)}),
        "cart": (3, {0: (None, 0, ("men", 3, 80), 1), 1: ("IronMineAnimationFrames7", 50, None, 2), 2: (None, 0, ("men", 0), 3), 3: ("IronMineAnimationFrames8", 50, None, 0)}),
        "oven": (2, {0: ("IronMineAnimationFrames9", 126, ("men", 4), 1), 1: ("IronMineAnimationFrames10", 134, None, 2), 2: ("IronMineAnimationFrames11", 134, None, 0)}),
        "iron": (4, {0: (None, 0, ("oven", 2), 1), 1: ("IronMineAnimationFrames12", 94, None, 0)}),
    }),
}  # fmt: skip


def clock(row, every, need, late, hands):
    """One whole round of them: {"every", "need", "slots": {place: pictures}, "states": {place: the state it is in}}. Where the game draws lots for what comes next it is taken in turn."""
    tables = {name: row(name) for _, states in hands.values() for name, *_ in states.values() if isinstance(name, str)}
    at, step, shown, lots = dict.fromkeys(hands, 0), dict.fromkeys(hands, 0), dict.fromkeys(hands, 0), dict.fromkeys(hands, 0)
    seen, told = {}, []
    while (now := tuple((at[who], step[who], shown[who], lots[who] % 4) for who in hands)) not in seen:
        seen[now] = len(told)
        for who, (_, states) in hands.items():
            table, add, waits, then = states[at[who]]
            long = len(tables[table]) if isinstance(table, str) else table or 0
            step[who] += 1
            over = step[who] >= long
            if not over and not late:
                shown[who] = tables[table][step[who]] + add if isinstance(table, str) else add
            elif over:
                step[who] = 0
                if not isinstance(table, str):
                    shown[who] = add
                if not waits or at[waits[0]] == waits[1] and step[waits[0]] == (waits[2] if len(waits) > 2 else step[waits[0]]):
                    at[who] = then[lots[who] % 4] if isinstance(then, tuple) else then
                    lots[who] += isinstance(then, tuple)
            if late:
                table, add, *_ = states[at[who]]
                shown[who] = tables[table][step[who]] + add if table else add
        told.append([(shown[who], at[who]) for who in hands])
    told = told[seen[now] :]
    return {"every": every, "need": need} | {name: {place: [one[n][k] for one in told] for n, (place, _) in enumerate(hands.values())} for k, name in enumerate(("slots", "states"))}


def work(source, exe):
    """{kind of house: {"by": kind of worker, "in": his states there, "rows": [[pictures, how it fades, picture beside or None]], "again": row, "fire": pictures, "smoke": pictures}}"""
    text = open(os.path.join(source, "Map", "Buildings", "BuildingDefinedData.hpp"), encoding="utf-8").read()
    where = {name: (int(at, 16), int(many)) for name, many, at in re.findall(r"(\w+)\[(\d+)\];\s*// (0x\w+)", text)}

    def row(name, add=0):
        at, many = where[name]
        whole = struct.unpack("%db" % many, exe.read(BUILT + at, many))
        return [one + add for one in whole[: next((n for n, one in enumerate(whole) if one <= 0), many)]]

    found = {kind: {"clock": clock(row, *its)} for kind, its in CLOCKS.items()}
    for kind, (by, states, rows_, again) in WORK.items():
        rows_ = [[row(name, add)[slice(*part) if part else slice(None)], fades, beside] for name, add, fades, beside, *part in rows_]
        found[kind] = {"by": by, "in": states, "rows": rows_, "again": again}
        if kind in FIRES:
            found[kind]["fire"] = row(*FIRES[kind])
        if kind in SMOKES:
            found[kind]["smoke"] = row("SecondaryOverlayAnimationFrames", 16)
    return found


# ---- what the saved games show
def field(part, raw, at, name):
    where, form, *_ = scenes.MEMORY[part][name]
    return struct.unpack_from("<" + form, raw, at + where)[0]


def opened(job):
    """(units, buildings, walls and moats) of one saved game, as far as the catalogue needs them."""
    path, folder = job
    try:
        whole, land, drawn = saved.views(saved.Memory(path, folder))
    except (OSError, ValueError, IndexError, struct.error):  # of another game or broken
        return [], [], []
    head, its = scenes.HEAD.unpack_from(whole), layers(land, LAND) | layers(drawn, PICS)
    files = sorted((number, place) for place, number in enumerate(its["first"]) if number > 0)

    def picture(number):
        """file * 10000 + place in it: the same in every game, which the number is not"""
        begins, name = max((one for one in files if one[0] <= number), default=(0, 0))
        return name * 10000 + number - begins if number else 0

    sites = range(64 + head[5] * head[6], 64 + head[5] * head[6] + head[7] * head[8], head[8])

    def roof(at):
        """(the kind of building he stands on, how high above its tile)"""
        site = its["site"][field("unit", whole, at, "tile")]
        return (field("building", whole, sites[site - 1], "buildingType"), field("unit", whole, at, "buildingHeight")) if site else None

    people = [{"roof": roof(at)} | {name: field("unit", whole, at, name) for name in UNIT} for at in range(64, 64 + head[5] * head[6], head[6]) if field("unit", whole, at, "logicalState")]
    return people, houses(whole, its, head, picture), walls(its, picture)


def layers(raw, forms):
    """The layers of eye.land or eye.pics by name."""
    many = scenes.HEAD.unpack_from(raw)[3]
    sizes, at, found = struct.unpack_from("<%di" % many, raw, 64), 64 + 4 * many, {}
    for size, (name, form) in zip(sizes, forms, strict=False):
        found[name] = array(form, raw[at : at + size])
        at += size
    return found


LAND = (("rows", "i"), ("logic", "I"), ("growth", "B"), ("site", "H"), ("height", "B"), ("whose", "B"), ("damage", "B"))
PICS = (("first", "i"), ("lifts", "i"), ("looked", "i"), ("gfx", "H"), ("edge", "H"), ("side", "H"), ("wallSide", "H"), ("random", "H"), ("organism", "h"), ("sideRows", "B"), ("misc", "H"))
NUMBERS = ("gfx", "side", "wallSide")  # these layers hold numbers of pictures
TILE = ("gfx", "side", "edge", "wallSide", "sideRows", "misc", "logic", "growth")  # what is kept of a tile, and after it how high it is
# the fields of a building that pictures.js draws by (its AT.building), in bytes from the beginning of the record; the colour and the place are not among them
DRAWN = ((0x0, 8), (0xC, 4), (0x1C, 12), (0x34, 20), (0x60, 44), (0x9E, 36), (0x102, 2), (0x118, 4), (0x292, 6))
WALL, CRENEL, STAIRS, MOAT = 0x100, 0x200, 0x800, 0x40000000  # source: Logic1.hpp
AROUND = ((0, -1), (1, 0), (0, 1), (-1, 0))


def spot(its, x, y):
    """The number of a tile in the layers, or None beside the map."""
    if not 0 <= y < scenes.SIZE or not 0 <= x - its["rows"][3 * y] < (2 * y + 2 if y < 200 else 2 * (400 - y)):
        return None
    return its["rows"][3 * y + 2] + x


def houses(whole, its, head, picture):
    """One entry for each building: what it is and does, the drawn bytes of its record and its tiles."""
    at, found = 64 + head[5] * head[6], []
    reach = range(-1, 17)  # no building is wider than 16 tiles
    for nr in range(1, head[7] + 1):
        here = at + (nr - 1) * head[8]
        kind, x, y, turn, ware, stock, staff, sleeps, fire, health, most, state, active = (
            field("building", whole, here, name)
            for name in ("buildingType", "x", "y", "buildingVariation", "currentStoredResourceType", "currentNumberOfResource", "currentEmployeeCount", "sleeping", "fireDuration", "currentHealth", "maxHealth", "logicalState", "buildingIsVisuallyActive")
        )  # fmt: skip
        near = {(a, b): n for b in reach for a in reach if (n := spot(its, x + a, y + b)) is not None} if state else {}
        mine = {place: n for place, n in near.items() if its["site"][n] == nr}
        if not mine:
            continue
        beside = Counter(its["height"][n] for (a, b), n in near.items() if not its["site"][n] and any((a + p, b + q) in mine for p, q in AROUND))
        ground = beside.most_common(1)[0][0] if beside else 0
        found.append({
            "kind": kind, "turn": turn, "ware": ware, "stock": stock, "busy": bool(active if kind == INN else staff), "sleeps": bool(sleeps or fire), "hurt": health < most,
            "lowered": bool(field("building", whole, here, "useOffsetGraphics")),
            "record": b"".join(whole[here + a : here + a + many] for a, many in DRAWN).hex(),
            "tiles": [[a, b, *(picture(its[name][n]) if name in NUMBERS else its[name][n] for name in TILE), its["height"][n] - ground] for (a, b), n in mine.items()],
        })  # fmt: skip
    camera = Counter(
        corner
        for one in found
        if (corner := footprint_camera(one["tiles"])) is not None
    )
    facing = camera.most_common(1)[0][0] if camera else None
    for one in found:
        one["camera"] = facing
    return found


def footprint_camera(tiles):
    """The camera that numbered a complete square footprint in the save."""
    size = int(len(tiles) ** 0.5)
    if size < 2 or size * size != len(tiles):
        return None
    xs, ys, graphics = ({tile[n] for tile in tiles} for n in (0, 1, 2))
    if len(xs) != size or len(ys) != size or len(graphics) != len(tiles):
        return None
    if max(graphics) - min(graphics) != len(tiles) - 1:
        return None
    # getBuildingSizeIndexMappingData uses a different diagonal order per camera.
    x, y, *_ = max(tiles, key=lambda tile: tile[2])
    return {(min(xs), min(ys)): 0, (max(xs), min(ys)): 2,
            (max(xs), max(ys)): 4, (min(xs), max(ys)): 6}.get((x, y))


def walls(its, picture):
    """[(what it is, which neighbours are the same, its tile)] of the whole walls and the moats. Neighbours: 1, 2, 4, 8 for the four sides."""
    found = []
    for y in range(scenes.SIZE):
        for x in range(scenes.SIZE):
            n = spot(its, x, y)
            logic = its["logic"][n] if n is not None else 0
            if not logic & (WALL | MOAT) or logic & STAIRS or its["site"][n] or its["damage"][n]:
                continue
            what = "moat" if logic & MOAT else "crenel" if logic & CRENEL else "wall"
            sides = (spot(its, x + a, y + b) for a, b in AROUND)
            mask = sum(1 << k for k, m in enumerate(sides) if m is not None and its["logic"][m] & (MOAT if what == "moat" else WALL))
            found.append((what, mask, (*(picture(its[name][n]) if name in NUMBERS else its[name][n] for name in TILE), its["height"][n])))
    return found


def people(seen, told, states):
    """What each kind of unit looks like, from the code where it says it and from the saved games where it does not."""
    once = {number for name, number in states.items() if re.search(r"DEATH|CORPSE", name)}
    of = defaultdict(list)
    for one in seen:
        of[one["unitType"]].append(one)
    found = {}
    for kind in sorted(of.keys() | told.keys()):
        mine, most = of[kind], lambda those: Counter(those).most_common(1)[0][0]
        its = found[kind] = {"states": {}, "hidden": []}
        if mine:
            its |= {name: most(one[field_] for one in mine) for name, field_ in (("gm", "spriteID"), ("over", "overlaySpriteID"), ("size", "graphicSize"))}
            its["origin"] = most((one["spriteOriginX"], one["spriteOriginY"]) for one in mine)
            fits = {"owner": lambda one: one["owner"], "some8": lambda one: one["fixedRng"] & 7, "some9": lambda one: one["fixedRng"] % 9, "none": lambda one: 0}
            its["colour"] = max(fits, key=lambda name: sum(fits[name](one) == one["calculatedOwnerPlayerIndex"] for one in mine))
        by = defaultdict(list)
        for one in mine:
            by[one["state"]].append(one)
        for state in sorted(by.keys() | told.get(kind, {}).keys()):
            those, rule = by[state], told.get(kind, {}).get(state, {"walk": [], "still": []})
            if those and all(one["isHidden"] for one in those):
                its["hidden"].append(state)
                continue
            look = {}
            walks = [one for one in those if one["loopAnimationType"] in LOOPS]
            loops = Counter((one["loopAnimationType"], one["animationSheetFrameOffset"]) for one in walks)
            walk = list(loops.most_common(1)[0][0]) if loops else next((one for one in rule["walk"] if one[1] is not None), None)
            if walk:
                look["walk"] = walk
                wares = defaultdict(Counter)
                for one in walks:
                    wares[one["resourceToDeposit"]][one["loopAnimationType"], one["animationSheetFrameOffset"]] += 1
                wares = {ware: list(those.most_common(1)[0][0]) for ware, those in wares.items()}
                look |= {"wares": wares} if any(its != walk for its in wares.values()) else {}
            stands = [one for one in those if not one["loopAnimationType"]]
            faces = {one["facingDirectionMapOrientationCorrected"] & 7 for one in stands}
            if len(faces) == 1 and len(stands) > 20:  # all of them look the same way
                look["faces"] = faces.pop()
            still = [*rule["still"], *(one for other in told.get(kind, {}).values() for one in other["still"])]
            shows = lambda row, one: one["gfxNumber"] in {row[2] + row[3][one["facingDirectionMapOrientationCorrected"] & 7] + frame * row[4] for frame in row[0]}  # noqa: E731
            used = []
            for one in stands:
                row = next((row for row in still if shows(row, one)), None)
                if row is None:  # the code above does not tell it: this very picture
                    row = [[0], 1, one["gfxNumber"], [0] * 8, 0]
                used.append(json.dumps(row))
            count = Counter(used)
            known = [json.loads(row) for row, many in count.most_common(6) if many * 20 >= len(used)]
            known += [row for row in rule["still"] if row not in known] if len(used) < 20 else []
            if known:
                look["still"] = known[:8]
            if state in once:
                look["once"] = 1
                # The update function knows the whole fall. A saved game may only show its last pose.
                if rule["still"]:
                    fall = max(rule["still"], key=lambda row: len(set(row[0])))
                    look["still"] = [fall]
                    ends = {row[2] for row in rule["still"] if not row[4]}
                    if fall[4] and len(ends) == 1:
                        look["end"] = ends.pop()
            for name, other, high in (("over", "overlayImageID", "overlayImageYOffset"), ("third", "imageID2", "imageID2YOffset_OR_trailImageID")):
                its2 = Counter((one[other] - one["gfxNumber"], one[high]) for one in those if one["graphicSize"] >= (2 if name == "over" else 3) and one["graphicSize"] != (4 if name == "over" else 0) and one[other] > 0)
                look |= {name: list(its2.most_common(1)[0][0])} if its2 else {}
            if "over" not in look and rule.get("overlay"):
                overlay = max(rule["overlay"], key=lambda row: len(set(row[0])))
                if look.get("still") == [overlay]:
                    look["over"] = [0, 0]
                else:
                    look["overlay"] = overlay
            if look:
                its["states"][state] = look
        for what in ("walk", "still"):  # for a state nobody has told of
            all_of_them = Counter(json.dumps(look[what]) for look in its["states"].values() if what in look and not look.get("once"))
            its |= {what: json.loads(all_of_them.most_common(1)[0][0])} if all_of_them else {}
    return found


def trees(job):
    """Counter((kind, file, origin)) of the trees of one saved game."""
    path, folder = job
    try:
        whole, *_ = saved.views(saved.Memory(path, folder))
    except (OSError, ValueError, IndexError, struct.error):
        return Counter()
    head = scenes.HEAD.unpack_from(whole)
    begin = 64 + head[5] * head[6] + head[7] * head[8]
    fields = ("treeType", "treeGmID", "gmOriginX", "gmOriginY")
    return Counter(tuple(field("tree", whole, at, name) for name in fields) for at in range(begin, begin + head[11] * head[12], head[12]) if field("tree", whole, at, "state"))


def edges(seen):
    """{wall, crenel, moat: {the same neighbours: the commonest tile}}: only the commonest height of each, which is the whole wall."""
    high = {what: Counter(tile[-1] for one, _, tile in seen if one == what).most_common(1)[0][0] for what in ("wall", "crenel", "moat")}
    of = defaultdict(Counter)
    for what, mask, tile in seen:
        if tile[-1] == high[what]:
            of[what, mask][tile] += 1
    return {what: {mask: of[one, mask].most_common(1)[0][0] for one, mask in sorted(of) if one == what} for what in high}


def north_tiles(one):
    """Parts of a square building as the normal camera arranges and numbers them. One that faces nowhere (its turn is none of the eight) has
    one bank of pictures for every camera; of one that does only those of NORMAL_HOUSES are known to follow the view's angle."""
    tiles, turn = one["tiles"], one["turn"]
    if one["kind"] not in NORMAL_HOUSES and 0 <= turn < 8 or not (camera := footprint_camera(tiles)):
        return tiles
    edge = int(len(tiles) ** 0.5) - 1
    if min(tile[0] for tile in tiles) != 0 or min(tile[1] for tile in tiles) != 0:
        return tiles
    # updateBuildingGraphicsLayer moves between banks by width squared for each direction.
    skip = (turn - (turn - camera) % 8) * len(tiles) if 0 <= turn < 8 else 0
    north = []
    for x, y, picture, *rest in tiles:
        a, b = ((x, y), (y, edge - x), (edge - x, edge - y), (edge - y, x))[camera // 2]
        north.append([a, b, picture + skip, *rest])
    return sorted(north, key=lambda tile: (tile[1], tile[0]))


def samples(seen):
    """{kind: [[turn, ware, stock, at work, record, tiles]]}: one of each sort, whole rather than hurt, and the commonest turn first."""
    of = defaultdict(list)
    for one in seen:
        of[one["kind"]].append(one)
    found = {}
    for kind, those in sorted(of.items()):
        size = Counter(len(one["tiles"]) for one in those).most_common(1)[0][0]
        turns = Counter(one["turn"] for one in those)
        keep = {}
        for one in sorted(those, key=lambda one: (one["kind"] == 24 and (one.get("lowered", False) or any(t[6] == 255 for t in one["tiles"])), one["camera"] != 0, one["hurt"], one["sleeps"], abs(len(one["tiles"]) - size))):
            key = (one["turn"], one["ware"], one["stock"]) if kind == PILE else (one["turn"], one["busy"])
            keep.setdefault(key, one)
        keep = sorted(keep.values(), key=lambda one: (-turns[one["turn"]], not one["busy"]))
        found[kind] = [[one["turn"], one["ware"], one["stock"], int(one["busy"]), one["record"], north_tiles(one)] for one in keep]
    return found


def with_courses(kinds, those):
    """Puts the courses in place of the loose movements. Who only thinks what to do next (state 0) shows what he showed before, so nothing is told of it."""
    for kind, its in those.items():
        states = kinds[kind]["states"]
        states.pop(0, None)
        for state, course in its.items():
            states.setdefault(state, {}).pop("still", None)
            states[state]["course"] = course
            if "under" in course:  # it tells of both pictures
                states[state].pop("over", None)


def made(source, folder, paths):
    exe = saved.Exe(os.path.join(folder, saved.EXE))
    told, states = code(source, exe)
    with ProcessPoolExecutor(6) as pool:
        parts = list(pool.map(opened, [(path, folder) for path in paths]))
    seen = [one for units, *_ in parts for one in units]
    looks = {"people": people(seen, told, states), "houses": samples([one for _, built, _ in parts for one in built])}
    looks["moves"], looks["work"] = moves(source, exe), work(source, exe)
    with_courses(looks["people"], courses(drawn(source, exe)))
    for by, states, *_ in WORK.values():  # one at work in a house is not to be seen, also in a state no saved game has
        looks["people"][by]["hidden"] = sorted({*looks["people"][by]["hidden"], *states})
    roofs = defaultdict(Counter)
    for one in seen:
        if one["roof"] and one["roof"][1] and not one["isHidden"]:
            roofs[one["roof"][0]][one["roof"][1]] += 1
    looks["roofs"] = {kind: count.most_common(1)[0][0] for kind, count in sorted(roofs.items()) if sum(count.values()) > 20}
    with ProcessPoolExecutor(6) as pool:
        grown = sum(pool.map(trees, [(path, folder) for path in paths]), Counter())
    looks["trees"] = {kind: its for (kind, *its), _ in sorted(grown.items(), key=lambda one: one[1])}  # the commonest of each kind is put in last
    looks["walls"] = edges([one for *_, those in parts for one in those])
    for name, at, many in (("sways", ORGANISMS + 0xC74, 168), ("waves", BUILT + 0x7E1C, 52)):  # both end with a zero
        row = struct.unpack("%db" % many, exe.read(at, many))
        looks[name] = row[: row.index(0) if 0 in row else many]
    return looks, seen


def pictures(looks, kind, state, turn, ware=0):
    """All pictures the catalogue gives for somebody."""
    its = looks["people"].get(kind, {})
    look = its.get("states", {}).get(state) or its
    found = set()
    for walk in (look.get("walk"), look.get("wares", {}).get(ware)):
        if walk:
            many, step = LOOPS[walk[0]]
            found |= {walk[1] + (turn * 16 if walk[0] == 17 else turn) + n * step for n in range(many)}
    course = look.get("course", {})
    told = [row for name in ("of", "wall") for both in course.get(name) or () for part in both for row in part] + [course[name] for name in ("up",) if name in course]
    for row, _, first, turns, step in [*look.get("still", ()), *told]:
        found |= {first + turns[turn] + frame * step for frame in row}
    return found


def test(looks, seen):
    """(how many units have a picture the catalogue knows, how many there are, the commonest of the others)"""
    seen = [one for one in seen if not one["isHidden"]]
    bad = Counter((one["unitType"], one["state"]) for one in seen if one["gfxNumber"] not in pictures(looks, one["unitType"], one["state"], one["facingDirectionMapOrientationCorrected"] & 7, one["resourceToDeposit"]))
    return len(seen) - sum(bad.values()), len(seen), bad.most_common(12)


def main(argv):
    looks, seen = made(argv[0], argv[1], argv[2:])
    with open(OUT, "w", encoding="utf-8", newline="\n") as file:
        json.dump(looks, file, separators=(",", ":"))
        file.write("\n")
    print("%d of %d units, others: %s" % test(looks, seen))
    print({kind: len(those) for kind, those in looks["houses"].items()}, os.path.getsize(OUT))


if __name__ == "__main__":
    main(sys.argv[1:])
