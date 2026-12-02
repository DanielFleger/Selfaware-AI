"""Lore entries for every worker in data/research/shc_wiki/lore_spec.json, read from the game code instead of typed by hand
(Daniel 02.12.2026 19:13: "Gut dann mache von allen gebaeuden und arbeitern alles was offen ist danke").

What it reads, all in the repo:
- panel text per state: getUnitStateTextParameterAndResourceType @ 0x00537F60 (OpenSHC Ghidra export,
  data/research/funktionswissen/eingang/spiel_034.txt) - parsed case by case, gotos followed to their return
- own voice lines: getWorkerBlockingStateIfStuck @ 0x0053A150 (same file) - the table VOICE below, typed from lines 1187-1349
- first-name range: assignNameToUnit @ 0x0052EED0 (spiel_028.txt:961-997)
- sounds: every FX_ name in the worker's Update functions (data/research/worker_states/decompiled_*.c), the state it belongs to
  from the line ranges each state cites in worker_states_from_code.json; FX numbers from data/research/enum_sfx.txt
- gold: the goods the panel function names for the worker plus its buildings' goods (buildings_spec.json), and the building
  cost (data/research/shc_wiki/buildings/*.json, worked out in tools/research/worker_lore.py)

The Woodcutter keeps its hand-made entry (events, game texts, sound notes); only missing keys are added there.
Call: python tools/research/lore_spec_all.py
"""

import io
import json
import os
import re

RES = os.path.join("data", "research")
SPEC = os.path.join(RES, "shc_wiki", "lore_spec.json")
PANEL_FILE = os.path.join(RES, "funktionswissen", "eingang", "spiel_034.txt")
PANEL_LINES = (92, 928)  # source: spiel_034.txt header "### 0x00537f60" at line 92, next function header after line 928
WS = os.path.join(RES, "worker_states")
SOURCES = ["decompiled_workers.c", "decompiled_town.c", "decompiled_helpers.c"]

# worker name on the page -> unit type name in the code (data/research/enum_einheiten.txt)
UNIT = {
    "Woodcutter": "UT_WOODCUTTER",
    "Fletcher": "UT_FLETCHER",
    "PoleTurner": "UT_POLETURNER",
    "WheatFarmer": "UT_WHEATFARMER",
    "HopsFarmer": "UT_HOPSFARMER",
    "AppleFarmer": "UT_APPLEFARMER",
    "Miller": "UT_MILLER",
    "Baker": "UT_BAKER",
    "Brewer": "UT_BREWER",
    "Innkeeper": "UT_INNKEEPER",
    "QuarryMason": "UT_QUARRYMASON",
    "QuarryWorker": "UT_QUARRYWORKER",
    "QuarryOx": "UT_QUARRYOX",
    "IronMiner": "UT_MINER",
    "IronFetcher": "UT_TRANSPORTMINER",
    "Blacksmith": "UT_SMITH",
    "Armorer": "UT_ARMORER",
    "Peasant": "UT_PEASANT",
    "Pitchman": "UT_PITCHMAN",
    "Hunter": "UT_HUNTER",
    "DairyFarmer": "UT_DAIRYFARMER",
    "Healer": "UT_HEALER",
    "Priest": "UT_PRIEST",
    "Fireman": "UT_FIREFIGHTER",
    "Tanner": "UT_TANNER",
    "HunterDog": "UT_HUNTERDOG",
    "Cow": "UT_COW",
}

# Update functions with the worker's sounds besides those its states cite (the building's own update plays the work sounds)
BUILDING_FUNCS = {
    "Fletcher": ["UpdateFletchersWorkshop"],
    "PoleTurner": ["UpdatePoleturnersWorkshop"],
    "WheatFarmer": ["UpdateWheatFarm"],
    "HopsFarmer": ["UpdateHopsFarm"],
    "AppleFarmer": ["UpdateAppleFarm"],
    "Miller": ["UpdateMill"],
    "Baker": ["UpdateBakery"],
    "Brewer": ["UpdateBrewery"],
    "Innkeeper": ["UpdateInn"],
    "QuarryMason": ["UpdateQuarry"],
    "QuarryOx": ["UpdateOxTether"],
    "IronMiner": ["UpdateIronMine"],
    "Blacksmith": ["UpdateBlacksmithsWorkshop"],
    "Armorer": ["UpdateArmorersWorkshop"],
    "Tanner": ["UpdateTannersWorkshop"],
    "Hunter": ["UpdateHuntersPost"],
    "DairyFarmer": ["UpdateDairyFarm"],
    "Healer": ["UpdateApothecary"],
    "Fireman": ["UpdateFireWatch"],
}

GW = "getWorkerBlockingStateIfStuck 0x0053A150, spiel_034.txt:"
# own voice line ids (cr.tex group 89) - "if none": the code returns 0 when it finds the thing, then the general lines apply
VOICE = {
    "Woodcutter": [(47, "state 7", "Zustand 7", "1200-1202"), (50, "state 10 when findTree finds no tree", "Zustand 10, wenn findTree keinen Baum findet", "1203-1208")],
    "Fletcher": [(49, "state 6", "Zustand 6", "1211-1213"), (51, "state 8 when no stockpile has wood", "Zustand 8, wenn kein Lager Holz hat", "1214-1220")],
    "Hunter": [(48, "state 4", "Zustand 4", "1222-1224"), (52, "state 7 when findNearestShootableDeer finds no deer", "Zustand 7, wenn findNearestShootableDeer kein Wild findet", "1225-1229")],
    "QuarryWorker": [(47, "state 2", "Zustand 2", "1231-1235")],
    "Pitchman": [(47, "state 2", "Zustand 2", "1231-1235")],
    "WheatFarmer": [(47, "state 9 (US_STAND_UP | US_IDLE)", "Zustand 9 (US_STAND_UP | US_IDLE)", "1237-1240")],
    "HopsFarmer": [(47, "state 7", "Zustand 7", "1242-1245")],
    "AppleFarmer": [(48, "state 6", "Zustand 6", "1247-1250")],
    "DairyFarmer": [(48, "state 4", "Zustand 4", "1252-1255")],
    "Miller": [(53, "state 1 when no stockpile has wheat", "Zustand 1, wenn kein Lager Weizen hat", "1257-1262"), (47, "state 7", "Zustand 7", "1263, 1283-1286")],
    "Baker": [(54, "states 0-1 when his bakery holds no flour", "Zustände 0-1, wenn seine Bäckerei kein Mehl hat", "1265-1271"), (48, "state 5", "Zustand 5", "1272-1274")],
    "Brewer": [(55, "state 1 when no stockpile has hops", "Zustand 1, wenn kein Lager Hopfen hat", "1277-1282"), (47, "state 7", "Zustand 7", "1283-1286")],
    "PoleTurner": [(51, "state 1 when no stockpile has wood", "Zustand 1, wenn kein Lager Holz hat", "1288-1292, 1218-1220"), (49, "state 7", "Zustand 7", "1293, 1327-1330")],
    "Blacksmith": [(56, "states 1 and 9 when no stockpile has iron", "Zustände 1 und 9, wenn kein Lager Eisen hat", "1294-1305, 1317-1319"), (49, "state 7", "Zustand 7", "1296-1298")],
    "Armorer": [(56, "states 1 and 9 when no stockpile has iron", "Zustände 1 und 9, wenn kein Lager Eisen hat", "1306-1319"), (49, "state 7", "Zustand 7", "1308-1310")],
    "Tanner": [(57, "state 1 when findNearestIdleCowForPlayer finds no idle cow", "Zustand 1, wenn findNearestIdleCowForPlayer keine freie Kuh findet", "1320-1326"), (49, "state 7", "Zustand 7", "1327-1330")],
    "IronFetcher": [(47, "state 3", "Zustand 3", "1332-1335")],
    "Innkeeper": [(58, "state 1 when no stockpile has ale", "Zustand 1, wenn kein Lager Bier hat", "1337-1342")],
}

# goods the panel code only names through a building field (producedItemTypeNext) - from the goods line of each worker in
# data/research/worker_states/worker_states_from_code.json ("1 bow or crossbow", "1 spear or pike", "1 sword or mace", "iron: ...")
PRODUCTS = {
    "Fletcher": ["RT_BOW", "RT_CROSSBOW"],
    "PoleTurner": ["RT_SPEAR", "RT_PIKE"],
    "Blacksmith": ["RT_SWORD", "RT_MACE"],
    "IronFetcher": ["RT_IRON"],
}

NO_SPEECH = (0x38, 0x37, 0x33, 0x3E, 0x34, 9, 0x2B, 0x43, 0x42, 0x41, 0x23, 0x36, 0x40)  # source: RenderStatusMenu_Chimp 0x00447A50 shows no comment and plays no speech for these unit types, funktionswissen/eingang/rest_062.txt:798-803
NO_SPEECH_RULE = (
    "No voice line: clicking this unit shows no comment and plays no speech - RenderStatusMenu_Chimp 0x00447A50 skips unit types "
    "0x38, 0x37, 0x33 (cow), 0x3E, 0x34 (hunting dog), 9 (ox), 0x2B, 0x43, 0x42, 0x41, 0x23, 0x36, 0x40 "
    "(funktionswissen/eingang/rest_062.txt:798-803)"
)

NAMES_SRC = "assignNameToUnit 0x0052EED0 (spiel_028.txt:961-997, reconstructed export)"
# first-name index range per unit type, spiel_028.txt:967-990; animals return before the surname is drawn (lines 967-982)
FIRST = {
    "UT_COW": ([73, 76], False, "967-969"),
    "UT_HUNTERDOG": ([81, 84], False, "975-977"),
    "UT_QUARRYOX": ([85, 88], False, "979-981"),
    "UT_TANNER": ([52, 71], True, "983-987"),
    "UT_BREWER": ([52, 71], True, "983-987"),
}


def enum(path, prefix):
    out = {}
    for line in io.open(path, encoding="utf-8"):
        m = re.match(r"\s*(-?\d+)\s+(%s\w+)\s*$" % prefix, line)
        if m and m.group(2) not in out:
            out[m.group(2)] = int(m.group(1))
    return out


# ---------------------------------------------------------------- panel text function
def statements(path, first, last):
    """The function body as statements (text, first line number); comments dropped, multi-line statements joined."""
    raw = io.open(path, encoding="utf-8").read().split("\n")
    out, buf, start, in_comment = [], "", None, False
    for no in range(first, last + 1):
        line = raw[no - 1].strip()
        clean = ""
        while line:
            if in_comment:
                k = line.find("*/")
                if k < 0:
                    line = ""
                else:
                    in_comment, line = False, line[k + 2 :]
            else:
                k = line.find("/*")
                if k < 0:
                    clean, line = clean + line, ""
                else:
                    clean, line, in_comment = clean + line[:k], line[k + 2 :], True
        clean = clean.strip()
        if not clean or clean.startswith("//") or clean.startswith("###"):
            continue
        if start is None:
            start = no
        buf = (buf + " " + clean).strip()
        if buf.endswith((";", "{", "}", ":")):
            out.extend(split_labels(buf, start))
            buf, start = "", None
    return out


def split_labels(s, no):
    """'default : LABEL : return 0;' -> label statements and the rest."""
    out = []
    while True:
        m = re.match(r"^(case\s+[^:]+?|default)\s*:(?!:)\s*(.*)$", s)
        if m:
            out.append(("case", m.group(1).strip(), no))
            s = m.group(2)
            if not s:
                return out
            continue
        m = re.match(r"^([A-Za-z_]\w*)\s*:(?!:)\s*(.*)$", s)
        if m and m.group(1) not in ("default",):
            out.append(("label", m.group(1), no))
            s = m.group(2)
            if not s:
                return out
            continue
        out.append(("stmt", s, no))
        return out


def number(e):
    e = e.strip()
    if re.fullmatch(r"0x[0-9a-fA-F]+", e):
        return int(e, 16)
    if re.fullmatch(r"\d+", e):
        return int(e)
    return None


class Panel:
    def __init__(self, path, first, last):
        self.st = statements(path, first, last)
        self.labels = {t: i for i, (k, t, _) in enumerate(self.st) if k == "label"}

    def block_end(self, i):
        """Index of the '}' closing the block opened by statement i."""
        depth = 0
        for j in range(i, len(self.st)):
            k, t, _ = self.st[j]
            if k != "stmt":
                continue
            depth += t.count("{") - t.count("}")
            if depth == 0 and j > i:
                return j
        raise SystemExit("unbalanced block at line %d" % self.st[i][2])

    def cases(self, i):
        """switch at statement i -> ([(label values, index)], default index or None, end index)."""
        end, groups, default = self.block_end(i), [], None
        depth = 0
        for j in range(i, end):
            k, t, _ = self.st[j]
            if k == "stmt":
                depth += t.count("{") - t.count("}")
            elif k == "case" and depth == 1:
                if t == "default":
                    default = j
                else:
                    v = t[4:].strip().strip("()")
                    v = re.sub(r"^\(\w+\)", "", v).strip("() ")
                    groups.append((v, j))
        return groups, default, end

    def resolve(self, i, rt=None, conds=None, depth=0):
        """Follows the code from statement i to the value it returns."""
        conds = list(conds or [])
        pre = []
        while i < len(self.st):
            k, t, no = self.st[i]
            if k != "stmt" or t == "}":
                i += 1
                continue
            if t.startswith("switch"):
                groups, default, end = self.cases(i)
                res = {"by": t[len("switch") :].strip(" ({").rstrip(")"), "line": no, "cases": {}}
                for v, j in groups:
                    res["cases"][v] = self.resolve(j, rt, None, depth + 1)
                res["else"] = self.resolve(default if default is not None else end + 1, rt, None, depth + 1)
                res["conds"] = conds
                return res
            if t.startswith("if"):
                end = self.block_end(i)
                conds.append({"if": t[2:].strip(" {"), "line": no, "then": self.resolve(i + 1, rt, None, depth + 1)})
                i = end + 1
                continue
            m = re.match(r"^\*pResourceType\s*=\s*(.+);$", t)
            if m:
                rt = re.sub(r"\s+", " ", m.group(1))
                i += 1
                continue
            m = re.match(r"^return\s+(.+);$", t)
            if m:
                e = re.sub(r"\s+", " ", m.group(1))
                r = {"entry": number(e), "line": no, "rt": rt, "conds": conds}
                if r["entry"] is None:
                    r["expr"] = e
                    r["pre"] = pre
                return r
            m = re.match(r"^goto\s+(\w+);$", t)
            if m:
                if depth > 40:
                    raise SystemExit("goto loop at line %d" % no)
                return self.resolve(self.labels[m.group(1)], rt, conds, depth + 1)
            pre.append(re.sub(r"\s+", " ", t))
            i += 1
        raise SystemExit("ran off the function")

    def unit(self, ut):
        """Per state of one unit type: the text entry (or the code that picks it) and the good it names."""
        i = next(j for j, (k, t, _) in enumerate(self.st) if k == "case" and t.strip() == "case " + ut)
        rt, states, start = None, {}, self.st[i][2]
        i += 1
        while i < len(self.st):
            k, t, no = self.st[i]
            if k != "stmt":
                i += 1
                continue
            m = re.match(r"^\*pResourceType\s*=\s*(RT_\w+);$", t)
            if m:
                rt = m.group(1)
                i += 1
                continue
            m = re.match(r"^if \(_state == (\w+)\) \{$", t)
            if m:
                v = number(m.group(1))
                end = self.block_end(i)
                states.setdefault(str(v), self.resolve(i + 1, rt))
                i = end + 1
                continue
            m = re.match(r"^goto\s+(\w+);$", t)
            if m:
                i = self.labels[m.group(1)]
                continue
            if t.startswith("switch (_state)"):
                groups, default, end = self.cases(i)
                for v, j in groups:
                    key = str(number(v)) if number(v) is not None else v
                    states.setdefault(key, self.resolve(j, rt))
                states["other"] = self.resolve(default if default is not None else end + 1, rt)
                return {"base_rt": rt, "states": states, "line": start}
            if t.startswith("return"):
                states["other"] = self.resolve(i, rt)
                return {"base_rt": rt, "states": states, "line": start}
            raise SystemExit("unexpected statement for %s at line %d: %s" % (ut, no, t))
        raise SystemExit("no end for " + ut)


def rts_in(r, out):
    """Every good named in a resolved result."""
    if isinstance(r, dict):
        if r.get("rt") and re.fullmatch(r"RT_\w+", r["rt"]):
            out.add(r["rt"])
        for c in r.get("conds", []):
            rts_in(c["then"], out)
        for v in r.get("cases", {}).values():
            rts_in(v, out)
        if "else" in r:
            rts_in(r["else"], out)
    return out


# ---------------------------------------------------------------- sounds
def functions():
    """name -> [(file, first line, last line)] for every '// ===== ...::Name @ addr' block."""
    out = {}
    for f in SOURCES:
        lines = io.open(os.path.join(WS, f), encoding="utf-8").read().split("\n")
        heads = [(i + 1, re.search(r"::(\w+) @ ([0-9a-f]+)", l)) for i, l in enumerate(lines) if l.startswith("// =====")]
        for n, (no, m) in enumerate(heads):
            if m:
                end = heads[n + 1][0] - 1 if n + 1 < len(heads) else len(lines)
                out.setdefault(m.group(1), []).append((f, no, end, m.group(2)))
    return out


def cited(text):
    """(function, file, [(a, b)]) for every 'Name @ addr, file.c:lines' citation in a state text."""
    out = []
    for m in re.finditer(r"(\w+) @ [0-9a-f]+, (decompiled_\w+\.c):([\d\-, ]+)", text):
        rng = []
        for part in m.group(3).split(","):
            part = part.strip()
            if re.fullmatch(r"\d+-\d+", part):
                a, b = part.split("-")
                rng.append((int(a), int(b)))
            elif part.isdigit():
                rng.append((int(part), int(part)))
        out.append((m.group(1), m.group(2), rng))
    return out


def sounds(worker, w_states, funcs, sfx):
    cites = []
    for key, text in w_states.get("states", {}).items():
        for fn, f, rng in cited(text):
            cites.append((key, fn, f, rng))
    wanted, count = {}, {}
    for _, fn, f, _ in cites:
        wanted.setdefault(fn, f)
        count[fn] = count.get(fn, 0) + 1
    # the worker's own update = the function its states cite most; another unit's function (the cow's states cite the tanner)
    # only gives the sounds at the lines those states cite
    own = max(count, key=count.get) if count else None
    for fn in BUILDING_FUNCS.get(worker, []):
        wanted.setdefault(fn, None)
    out = []
    for fn, f in wanted.items():
        places = [p for p in funcs.get(fn, []) if f is None or p[0] == f] or funcs.get(fn, [])
        if not places:
            continue
        file, a, b, addr = places[0]
        lines = io.open(os.path.join(WS, file), encoding="utf-8").read().split("\n")
        for no in range(a, b + 1):
            for m in re.finditer(r"\bFX_\w+", lines[no - 1]):
                name = m.group()
                inside = any(cfn == fn and cf == file and any(x <= no <= y for x, y in rng) for _, cfn, cf, rng in cites)
                if fn != own and fn not in BUILDING_FUNCS.get(worker, []) and not inside:
                    continue
                states = sorted(
                    {k for k, cfn, cf, rng in cites if cfn == fn and cf == file and any(x <= no <= y for x, y in rng)},
                    key=lambda s: (not s.isdigit(), int(s) if s.isdigit() else 0, s),
                )
                out.append(
                    {
                        "fx": name,
                        "id": sfx[name],
                        "when": ("state " + ", ".join(states) if states else "")
                        + ("; " if states else "")
                        + "%s @ %s, %s:%d" % (fn, addr, file, no),
                        "states": states,
                    }
                )
    # one row per sound and function: the same FX at several lines of one function is one sound
    merged = {}
    for s in out:
        k = (s["fx"], s["when"].split("; ")[-1].rsplit(":", 1)[0])
        if k in merged:
            m = merged[k]
            m["lines"].append(s["when"].rsplit(":", 1)[1])
            m["states"] = sorted(set(m["states"]) | set(s["states"]), key=lambda x: (not x.isdigit(), int(x) if x.isdigit() else 0, x))
        else:
            merged[k] = dict(s, lines=[s["when"].rsplit(":", 1)[1]], where=k[1])
    rows = []
    for m in merged.values():
        rows.append(
            {
                "fx": m["fx"],
                "id": m["id"],
                "states": m["states"],
                "where": "%s:%s" % (m["where"], ", ".join(m["lines"])),
                "when": ("state " + ", ".join(m["states"]) + " - " if m["states"] else "")
                + "%s:%s" % (m["where"], ", ".join(m["lines"])),
            }
        )
    return rows


def main():
    spec = json.load(io.open(SPEC, encoding="utf-8"))
    ws = json.load(io.open(os.path.join(WS, "worker_states_from_code.json"), encoding="utf-8"))["workers"]
    sfx = enum(os.path.join(RES, "enum_sfx.txt"), "FX_")
    rt_no = enum(os.path.join(RES, "enum_rt.txt"), "RT_")
    ut_no = enum(os.path.join(RES, "enum_einheiten.txt"), "UT_")
    bspec = json.load(io.open(os.path.join(RES, "shc_wiki", "buildings_spec.json"), encoding="utf-8"))["buildings"]
    panel = Panel(PANEL_FILE, *PANEL_LINES)
    funcs = functions()
    wood = spec["workers"]["Woodcutter"]
    for worker, ut in UNIT.items():
        p = panel.unit(ut)
        by_state = {"dying": 12}
        for k, r in p["states"].items():
            by_state[k] = r["entry"] if r.get("entry") is not None and not r["conds"] and r["rt"] in (None, p["base_rt"]) else r
        # the checks before the unit switch win over the unit's own case 0x6a (spiel_034.txt:107-141)
        by_state["106"] = 0x73
        goods = rts_in({"cases": p["states"]}, set()) | ({p["base_rt"]} if p["base_rt"] else set())
        for b in bspec.values():
            if worker in b.get("workers", []):
                goods |= {g["rt"] for g in b.get("goods", []) if g.get("rt") in rt_no}
        goods |= set(PRODUCTS.get(worker, []))
        rng, surname, lines = FIRST.get(ut, ([1, 50], True, "988-990"))
        entry = {
            "unit_type": ut_no[ut],
            "names": {
                "first_names": {"group": 84, "source": "%s lines %s" % (NAMES_SRC, lines), "range": rng},
                "surnames": {"group": 85, "source": "%s: rng %% 70 + 1 for every person but animals (line 993)" % NAMES_SRC}
                if surname
                else None,
                "occupation": {"group": 88, "entry": ut_no[ut], "source": "RenderStatusMenu_Chimp: TEXT_CHIMP_NAMES[unitType]"},
            },
            "own_voice_lines": [{"id": i, "when": w, "when_de": wd, "source": GW + l} for i, w, wd, l in VOICE.get(worker, [])],
            "voice_rule": NO_SPEECH_RULE if ut_no[ut] in NO_SPEECH else wood["voice_rule"],
            "panel_texts": {
                "group": 86,
                "by_state": by_state,
                "source": "getUnitStateTextParameterAndResourceType 0x00537F60, spiel_034.txt:%d (case %s%s); dying 0xc, state 121 "
                "(break) or production paused a random entry 92-98, state 106 entry 115 before the unit switch (lines 104-141); "
                "category 10 adds 'Taking' + good, 6 'Returning with' + good, 9 'Going to get' + good (RenderPeasantMenu_CurrentActionUnk "
                "0x0043CC30); read by tools/research/lore_spec_all.py"
                % (p["line"], ut, ", resource %s" % p["base_rt"] if p["base_rt"] else ""),
            },
            "sounds": sounds(worker, ws.get(worker, {}), funcs, sfx),
            "sound_table": wood["sound_table"],
            "events": [],
            "game_texts": [],
            "gold": dict(
                {k: wood["gold"][k] for k in ("buy_table", "sell_table", "rendering_data_va", "rendering_data_check")},
                goods=sorted(rt_no[g] for g in goods),
                goods_source="the goods the panel function names for %s (spiel_034.txt), buildings_spec.json goods%s" % (ut, " and the goods line in worker_states_from_code.json" if worker in PRODUCTS else ""),
            ),
        }
        if worker == "Woodcutter":
            # hand-made entry stays; check the parser against it and add what it lacks
            mine = {k: v for k, v in by_state.items() if not isinstance(v, dict)}
            hand = {k: v for k, v in wood["panel_texts"]["by_state"].items()}
            diff = {k: (mine.get(k), hand.get(k)) for k in set(mine) | set(hand) if k != "other" and mine.get(k) != hand.get(k)}
            print("Woodcutter parser vs hand table:", diff or "same")
            wood["gold"].setdefault("goods", entry["gold"]["goods"])
            wood["gold"].setdefault("goods_source", entry["gold"]["goods_source"])
            continue
        spec["workers"][worker] = entry
        print(worker, ut_no[ut], "states", len(by_state), "lines", len(entry["own_voice_lines"]), "sounds", len(entry["sounds"]), "goods", entry["gold"]["goods"])
    tmp = SPEC + ".tmp"
    io.open(tmp, "w", encoding="utf-8").write(json.dumps(spec, ensure_ascii=False, indent=1) + "\n")
    os.replace(tmp, SPEC)


if __name__ == "__main__":
    main()
