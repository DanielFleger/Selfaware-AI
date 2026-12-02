"""Goods per trip of every production worker, read from the decompiled worker code (Daniel 01.12.2026 23:44: "jetzt mit allen gebaeuden
weitermachen ohne luecke"). Every worker hands its load to ComputeGoodsProduced(unit, base, boost) (decompiled_helpers.c:4688-4715):
goods = base + (P - 100) x base / 100, P = max(fear-factor productivity, 100), + 50 when boost is TRUE and the game mode is not
GM_SOLITARY. This tool finds every call in data/research/worker_states/decompiled_workers.c, takes the function it stands in (the
"// ===== ... ::<name> @ <address>" headers) and writes data/research/shc_wiki/goods_per_trip.json: per function the calls with
line, base and boost. Which function belongs to which building: economy_buildings.json "update_fn".

Call: python tools/research/goods_per_trip.py
"""

import io
import json
import os
import re

SRC = os.path.join("data", "research", "worker_states", "decompiled_workers.c")


def main():
    fn, fn_addr = None, None
    out = {}
    for no, line in enumerate(io.open(SRC, encoding="utf-8", errors="replace"), 1):
        h = re.match(r"// =+ .*::(\w+) @ ([0-9a-f]+) =+", line)
        if h:
            fn, fn_addr = h.group(1), h.group(2)
            continue
        m = re.search(r"ComputeGoodsProduced\(\s*[^,]+,\s*([^,]+?),\s*(TRUE|FALSE)\s*\)", line)
        if m and fn:
            base = m.group(1).strip()
            b = int(base, 16) if base.startswith("0x") else (int(base) if base.isdigit() else None)
            out.setdefault(fn, {"address": fn_addr, "calls": []})["calls"].append(
                {"line": no, "base": b, "base_text": base, "boost": m.group(2) == "TRUE"}
            )
    res = {
        "_source": "tools/research/goods_per_trip.py from %s (ComputeGoodsProduced call sites; base = second argument, a name "
        "instead of a number means the base comes from a variable - read the code there)"
        % SRC.replace("\\", "/"),
        "functions": out,
    }
    p = os.path.join("data", "research", "shc_wiki", "goods_per_trip.json")
    io.open(p, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    print(p, {k: [(c["base_text"], c["boost"]) for c in v["calls"]] for k, v in out.items()})


if __name__ == "__main__":
    main()
