"""The 16 computer lords of Stronghold Crusader and their character values (AIC), read from the game code, checked against a second
source. Game area 3 'KI-Gegner' (Daniel 07.12.2026 19:07 list item 3 "wie die Computer-Burgherren bauen, handeln, rekrutieren und
angreifen"; 11.12.2026 "mache sofort bereich 3 ki gegner").

Source 1 (the code): setInitialAIC @ 004d18b0 calls setAICParameters_01..16 with aicID 1..16; each sets fields of
AICState.aics[aicID] (struct AICSpecification, 676 bytes = 169 ints, types.json). wipeAICMemory @ 004c6d30 zeroes everything first,
so a field a function does not set is 0.
Source 2 (check): vanilla.json of the UCP module aicloader-1.1.2 (Team-Liga install, ucp/modules) - 16 characters, 169 fields in
struct order (field i = offset 4*i). Every code value is compared with it; numbers must be equal, a named value (farm type, unit,
target choice ...) must map to the same code number for all 16 lords.

Call: python tools/research/ai_lords.py   -> data/research/shc_wiki/ai_lords.json (stops on any mismatch)
"""

import io
import json
import os
import re
import sys
import zipfile

EXPORT = os.environ.get("SELFAWARE_GHIDRA_EXPORT", "")
LIGA = r"C:\Program Files (x86)\Steam\steamapps\common\Stronghold Crusader Extreme Team-Liga"
AICLOADER = os.path.join(LIGA, "ucp", "modules", "aicloader-1.1.2.zip")
OUT = os.path.join("data", "research", "shc_wiki", "ai_lords.json")
ADDR = ["004c6d60", "004c7120", "004c7520", "004c7910", "004c7d20", "004c8110", "004c8530", "004c8920", "004c8d20", "004c9120",
        "004c94f0", "004c9900", "004c9cf0", "004ca0c0", "004ca4d0", "004ca8a0"]  # source: function export, names setAICParameters_01..16
STRUCT_SIZE = 676  # source: types.json /_HoldStrong/AI/AIC/AICSpecification length 676


def pseudo(addr):
    d = json.load(io.open(os.path.join(EXPORT, "functions", addr + ".json"), encoding="utf-8"))
    return d["name"], d["pseudocode"].split("\n")


def struct_fields(types):
    d = next(t for t in types if t["path"] == "/_HoldStrong/AI/AIC/AICSpecification")
    if d["length"] != STRUCT_SIZE:
        raise SystemExit("AICSpecification is %d bytes, expected %d" % (d["length"], STRUCT_SIZE))
    out = []
    for ln in d["definition"].split("\n"):
        m = re.match(r"\s+(\d+)\s+(\S+)\s+(\d+)\s+(\w+)", ln)
        if m:
            out.append({"offset": int(m.group(1)), "type": m.group(2), "size": int(m.group(3)), "name": m.group(4)})
    return out


def enum_values(types):
    """Every enum constant name -> number, from the type export."""
    vals = {}
    for t in types:
        for m in re.finditer(r"\n\t(\w+): (-?\d+)", t.get("definition", "")):
            vals.setdefault(m.group(1), int(m.group(2)))
    return vals


def number(text, enums):
    text = text.strip()
    text = re.sub(r"^\((\w+)\)", "", text).strip()  # a cast like (AIUnitTypeInt)
    if re.fullmatch(r"-?0x[0-9a-fA-F]+", text):
        return int(text, 16)
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if text in enums:
        return enums[text]
    raise SystemExit("cannot read value %r" % text)


def main():
    if not EXPORT:
        raise SystemExit("SELFAWARE_GHIDRA_EXPORT is not set")
    types = json.load(io.open(os.path.join(EXPORT, "types.json"), encoding="utf-8"))
    fields = struct_fields(types)
    enums = enum_values(types)
    by_name = {f["name"]: f for f in fields}
    lords_code, lines = [], []
    for i, a in enumerate(ADDR):
        name, ps = pseudo(a)
        if not name.endswith("setAICParameters_%02d" % (i + 1)):
            raise SystemExit("%s is %s, expected setAICParameters_%02d" % (a, name, i + 1))
        vals, where = {}, {}
        for n, ln in enumerate(ps, 1):
            m = re.match(r"\s*DAT_AICState\.aics\[(?:aicID|param_1)\]\.(\w+) = (.+);\s*$", ln)
            if m:
                if m.group(1) not in by_name:
                    raise SystemExit("%s line %d: field %s not in the struct" % (a, n, m.group(1)))
                vals[m.group(1)] = number(m.group(2), enums)
                where[m.group(1)] = n
        lords_code.append(vals)
        lines.append({"address": a, "function": name.split("::")[-1], "fields_set": len(vals), "lines": [min(where.values()),
                                                                                                          max(where.values())]})
    z = zipfile.ZipFile(AICLOADER)
    van = json.loads(z.read("vanilla.json/vanilla.json"))["AICharacters"]
    if len(van) != 16:
        raise SystemExit("vanilla.json has %d characters" % len(van))
    ucp_names = list(van[0]["Personality"].keys())
    if len(ucp_names) != len(fields):
        raise SystemExit("vanilla.json has %d fields, the struct %d" % (len(ucp_names), len(fields)))
    labels, bad, out_fields = {}, [], []
    for k, f in enumerate(fields):
        un = ucp_names[k]
        row = {"offset": f["offset"], "code": f["name"], "type": f["type"], "ucp": un, "values": [], "labels": []}
        for li in range(16):
            cv = lords_code[li].get(f["name"], 0)
            uv = van[li]["Personality"][un]
            row["values"].append(cv)
            if isinstance(uv, bool):
                uv = int(uv)
            if isinstance(uv, (int, float)):
                if uv != cv:
                    bad.append("%s %s: code %s, vanilla.json %s" % (van[li]["Name"], un, cv, uv))
                row["labels"].append(None)
            else:
                seen = labels.setdefault((un, cv), uv)
                if seen != uv:
                    bad.append("%s %s: code %s is '%s' here but '%s' elsewhere" % (van[li]["Name"], un, cv, uv, seen))
                row["labels"].append(uv)
        out_fields.append(row)
    # the same label must not stand for two numbers inside one field kind (e.g. Farm1..8 share the farm names)
    rev = {}
    for (un, cv), lab in labels.items():
        kind = re.sub(r"\d+$", "", un)
        if rev.setdefault((kind, lab), cv) != cv:
            bad.append("%s: '%s' is %s and %s" % (kind, lab, rev[(kind, lab)], cv))
    if bad:
        print("\n".join(bad[:40]))
        raise SystemExit("ai_lords: %d mismatches between code and vanilla.json" % len(bad))
    res = {
        "_about": "16 computer lords (AIC slot 1-16) and their 169 character values from setAICParameters_01..16 (setInitialAIC @ "
                  "004d18b0 lines 7-23; wipeAICMemory @ 004c6d30 zeroes first). Checked field by field against vanilla.json of "
                  "the UCP module aicloader-1.1.2: 0 mismatches. Field names: code = types.json AICSpecification, ucp = "
                  "aicloader. Built by tools/research/ai_lords.py on 11.12.2026.",
        "lords": [x["Name"] for x in van],
        "functions": lines,
        "fields": out_fields,
    }
    io.open(OUT, "w", encoding="utf-8", newline="\n").write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print("ai_lords: 16 lords, %d fields, %d values set in code, 0 mismatches -> %s" % (
        len(fields), sum(len(v) for v in lords_code), OUT))


if __name__ == "__main__":
    sys.exit(main())
