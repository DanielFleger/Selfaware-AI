"""Worker state table from the decompiled game code (Daniel 01.12.2026 18:34: "baue das für alle mit allen status überhaupt für alle
bauern ... tabellenartig für jeden arbeiter").

Input: the Ghidra dump of the worker update functions (tools/research/ghidra/DumpFunktionen.java -> decompiled_workers.c) and the
UnitState enum (data/research/enum_einheitenzustaende.txt). For every Update<Worker> function it finds the state switch
(`if (UVarN == <state>)` on `state.generic`) and lists per state: the states it sets next, the game functions it calls and the
resources it moves (addResourceToStockpile / ComputeGoodsProduced). Output: JSON + a plain text table, read by the sheet builder.

Pure text analysis - no game, no Ghidra. Call:
  python tools/research/worker_state_table.py <decompiled_workers.c> <enum file> <out.json>
"""

import json
import re
import sys

HEADER = re.compile(r"^// =+ (\S+) @ ([0-9a-f]+) =+$")
STATE_VAR = re.compile(r"(\w+) = DAT_UnitsState\.units\[[^\]]+\]\.state\.generic;")
SET_STATE = re.compile(r"\.state\.generic = ([^;]+);")
# the decompiler sometimes writes the state through a raw offset (state.generic sits at -0x54 from manningEngineerRef in this dump)
SET_STATE_RAW = re.compile(r"manningEngineerRef \+ \w+ \+ -0x54\) = (\w+);")
CALL = re.compile(r"(?:\w+::)*(\w+)\s*\(")
RESOURCE = re.compile(r"addResourceToStockpile\s*\(([^;]*?)\);", re.S)
GOODS = re.compile(r"ComputeGoodsProduced\s*\(\s*\w+\s*,\s*(0x[0-9a-f]+|\d+)")
SKIP_CALLS = {
    "if",
    "while",
    "for",
    "return",
    "switch",
    "sizeof",
    "CONCAT22",
    "CONCAT31",
    "SUB41",
    "SUB42",
}


def enum_values(path):
    vals = {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"ENUM UnitState(?:Short)? (\w+) = (\d+)", line.strip())
        if m:
            vals[m.group(1)] = int(m.group(2))
    return vals


def state_value(expr, enum):
    """'US_STAND_UPUnk|US_IDLEUnk' -> 9, '10' -> 10, '0x6c' -> 108; None if not understood."""
    total = 0
    for part in expr.replace("(", "").replace(")", "").split("|"):
        part = part.strip()
        if part in enum:
            total |= enum[part]
        elif re.fullmatch(r"0x[0-9a-fA-F]+", part):
            total |= int(part, 16)
        elif part.isdigit():
            total |= int(part)
        else:
            return None
    return total


def functions(text):
    out, name, addr, buf = [], None, None, []
    for line in text.splitlines():
        m = HEADER.match(line)
        if m:
            if name:
                out.append((name, addr, "\n".join(buf)))
            name, addr, buf = m.group(1), m.group(2), []
        else:
            buf.append(line)
    if name:
        out.append((name, addr, "\n".join(buf)))
    return out


def state_blocks(body, enum):
    """Split the function body at the top-level state tests `if (UVar == X)` (also `UVar == X ||` chains not handled)."""
    m = STATE_VAR.search(body)
    if not m:
        return None, {}
    var = m.group(1)
    # any depth: after the first test the decompiler nests the rest in "else {", and a test may hold "(A|B)" in parentheses
    test = re.compile(r"^\s*(?:if|else if) \(" + re.escape(var) + r" == (.+?)\) \{\s*$", re.M)
    hits = list(test.finditer(body))
    blocks = {}
    for i, h in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(body)
        v = state_value(h.group(1), enum)
        key = v if v is not None else h.group(1)
        blocks.setdefault(key, "")
        blocks[key] += body[h.start() : end]
    return var, blocks


def describe(block, enum):
    nxt = []
    for e in SET_STATE.findall(block) + SET_STATE_RAW.findall(block):
        v = state_value(e, enum)
        nxt.append(v if v is not None else e.strip())
    calls = []
    for c in CALL.findall(block):
        if (
            c not in SKIP_CALLS
            and c not in calls
            and not c.startswith("UVar")
            and not c.startswith("iVar")
        ):
            calls.append(c)
    res = [" ".join(r.split()) for r in RESOURCE.findall(block)]
    goods = GOODS.findall(block)
    return {
        "next": sorted(set(nxt), key=str),
        "calls": calls,
        "resources": res,
        "goods_base": goods,
    }


def main(dump, enum_path, out_path):
    enum = enum_values(enum_path)
    text = open(dump, encoding="utf-8").read()
    table = {}
    for name, addr, body in functions(text):
        short = name.split("::")[-1]
        if not short.startswith("Update") or short.endswith(
            ("Hut", "Workshop", "Bakery", "Brewery", "Tether", "Post")
        ):
            continue
        var, blocks = state_blocks(body, enum)
        table[short] = {
            "address": addr,
            "state_var": var,
            "states": {
                str(k): describe(b, enum)
                for k, b in sorted(blocks.items(), key=lambda kv: str(kv[0]))
            },
        }
    json.dump(table, open(out_path, "w", encoding="utf-8"), indent=1)
    for w, d in table.items():
        print(
            "%s @ %s: %d states %s"
            % (w, d["address"], len(d["states"]), ",".join(d["states"].keys()))
        )


if __name__ == "__main__":
    main(*sys.argv[1:])
