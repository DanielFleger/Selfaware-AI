"""Writes named game functions from the Ghidra export into one .c file in the format of data/research/worker_states/
decompiled_workers.c (header line "// ===== <full name> @ <address> =====", then the decompiler text), so the wiki can cite
"<file>:<line>" like it does for the workers.

Source: the engine-knowledge export (one JSON per function: name, address, pseudocode) of the base SHC.exe - the same exe as
decompiled_workers.c (UpdateHunter is 0054f860 in both, checked 02.12.2026).

Call: python tools/research/function_dump.py <export>/functions <out.c> <Name> [<Name> ...]
(Name = the part after "_HoldStrong::Global::", e.g. UpdateHealer)
"""

import glob
import io
import json
import os
import sys


def main(func_dir, out_path, names):
    want = set(names)
    found = {}
    for path in glob.glob(os.path.join(func_dir, "*.json")):
        d = json.load(io.open(path, encoding="utf-8"))
        short = (d.get("name") or "").split("::")[-1]
        if short in want:
            found[short] = d
    missing = sorted(want - set(found))
    if missing:
        raise SystemExit("not in the export: %s" % ", ".join(missing))
    parts = []
    # address order, like the existing dump
    for short in sorted(found, key=lambda n: int(found[n]["address"], 16)):
        d = found[short]
        text = d.get("pseudocode") or ""
        if not text.strip():
            raise SystemExit("no decompiler text for %s" % short)
        parts.append("\n// ================= %s @ %s =================\n%s\n" % (d["name"], d["address"], text.rstrip("\n")))
    io.open(out_path, "w", encoding="utf-8", newline="\n").write("".join(parts))
    print(out_path, len(found), "functions")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
