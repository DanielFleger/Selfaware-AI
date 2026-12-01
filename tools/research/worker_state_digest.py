"""Condensed view of each worker state for reading by hand: per state only the lines that say what the worker does - the next state,
where he walks (setDestination target), what he takes or puts (addResourceToStockpile), stores, goods, breaks, tree/field/rock search.

Call: python tools/research/worker_state_digest.py <decompiled_workers.c> <enum file> <out.txt> [Worker,Worker,...]
"""

import re
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0].rsplit("/", 1)[0])
from worker_state_table import enum_values, functions, state_blocks  # noqa: E402

KEEP = re.compile(
    r"state\.generic =|-0x54\) =|setDestinationForUnit|addResourceToStockpile|getBuildingThatCanStore|canBuildingStore"
    r"|ComputeGoodsProduced|Resting|ConsiderTaking|ConsiderHaving|findTree|isTree|isFarmTile|Farm|Quarry|Iron|Ox|"
    r"setWorkplaceBuildingEntryAsTarget|getBuildingResourceAmount|updateBuildingSignpost|PlayStockpileIsFull|<|>|"
    r"logicalState|despawn|Peasant|Campfire|campground",
    re.I,
)


def main(dump, enum_path, out, only=""):
    enum = enum_values(enum_path)
    want = {w.strip() for w in only.split(",") if w.strip()}
    with open(out, "w", encoding="utf-8") as f:
        for name, addr, body in functions(open(dump, encoding="utf-8").read()):
            short = name.split("::")[-1]
            if want and short not in want:
                continue
            if not short.startswith("Update") or short.endswith(
                ("Hut", "Workshop", "Bakery", "Brewery", "Tether", "Post")
            ):
                continue
            _, blocks = state_blocks(body, enum)
            f.write("##### %s @ %s\n" % (short, addr))
            for s, b in sorted(blocks.items(), key=lambda kv: (len(str(kv[0])), str(kv[0]))):
                f.write("  -- state %s\n" % s)
                lines = [" ".join(row.split()) for row in b.splitlines()[1:]]
                text = "\n".join(lines)
                # join a call spread over several lines
                text = re.sub(r"\(\s*\n", "(", text)
                text = re.sub(r",\n", ", ", text)
                for row in text.splitlines():
                    if KEEP.search(row) and len(row) < 260:
                        f.write("     " + row + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
