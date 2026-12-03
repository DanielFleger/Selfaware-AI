"""Stage B of the 14 fear-factor buildings (Daniel 03.12.2026 07:53). Writes buildings_spec.json (note, stage, block, garden buttons),
frames_spec.json (one entry per animated building, keyed by its page name) and de.json (German of every new text)."""
import io
import json
import os
import sys

GAME = sys.argv[1]
R = "data/research/shc_wiki/"
W = "data/research/worker_states/"
ff = json.load(io.open(R + "fear_factor.json", encoding="utf-8"))
spec = json.load(io.open(R + "buildings_spec.json", encoding="utf-8"))
fs = json.load(io.open(W + "frames_spec.json", encoding="utf-8"))
de = json.load(io.open(R + "de.json", encoding="utf-8"))
ex = de["exact"]

throttle = [int(x) for x in io.open(W + "data_dump.txt", encoding="utf-8").read()
            .split("animAdvanceThrottles @0x3de4 int[110] len=440 : ")[1].split("\n")[0].split()]

# table per animated building (the table the update function reads, decompiled_fearbuildings.c)
ANIM = {
    "Gallows": [("hang", "field158_0x75fc", "0x0", "the gallows: hanging", "der Galgen: Hängen", "B:186-192")],
    "Stocks": [("stocks", "field159_0x7624", "0x0", "the stocks", "der Pranger", "B:223-229")],
    "Maypole": [("dance", "field167_0x7974", "0x0", "maypole dance (popularity at least 5000 + random 0-255)",
                 "Maibaum-Tanz (Beliebtheit ab 5000 + Zufall 0-255)", "B:281-294"),
                ("dance_low", "field168_0x79c4", "0x20", "maypole: pictures from 33 on (popularity below that)",
                 "Maibaum: Bilder ab 33 (Beliebtheit darunter)", "B:269-279")],
    "Burning stake": [("burn", "field163_0x778c", "0x0", "the burning", "die Verbrennung", "B:353-359")],
    "Gibbet": [("swing", "field162_0x7768", "0x0", "the gibbet swings", "der Hängekäfig schwingt", "B:405-413")],
    "Dungeon": [("dungeon", "field160_0x766c", "0x0", "the dungeon", "das Verlies", "B:452-458")],
    "Stretching rack": [("rack", "field164_0x77e4", "0x0", "the stretching rack", "die Streckbank", "B:489-497")],
    "Chopping block": [("chop", "field165_0x7884", "0x0", "the chopping block", "der Hackblock", "B:540-555")],
    "Dunking stool": [("dunk", "field161_0x76bc", "0x0", "the dunking", "das Tauchen", "B:588-594")],
    "Dancing bear": [("bear", "field169_0x7a14", "0x0", "the dancing bear", "der Tanzbär", "B:690-698")],
}


def head(level):
    if level > 0:
        return "Fear level %d and higher" % level, "Angststufe %d und höher" % level
    return "Fear level %d and lower" % level, "Angststufe %d und tiefer" % level


added_de = 0


def add_de(en, dtext):
    global added_de
    if ex.get(en) != dtext:
        ex[en] = dtext
        added_de += 1


for name, b in ff["buildings"].items():
    s = spec["buildings"][name]
    good = b["fear"] > 0
    note_en = ("A %s thing for the fear factor: it counts %s (recomputeAllFearFactors @ 0040b260). How the level works, what it changes "
               "(popularity, work, combat) and this building's animation: in the block 'Fear factor' on this page."
               % ("good" if good else "bad", "+1" if good else "-1"))
    note_de = ("Ein %s Ding für den Angstfaktor: es zählt %s (recomputeAllFearFactors @ 0040b260). Wie die Stufe entsteht, was sie "
               "ändert (Beliebtheit, Arbeit, Kampf) und die Animation dieses Gebäudes: im Block „Angstfaktor“ auf dieser Seite."
               % ("gutes" if good else "böses", "+1" if good else "-1"))
    s["note"] = note_en
    add_de(note_en, note_de)
    s["stage"] = "B: fear factor, update function and animation read from the code (03.12.2026)"
    blocks = s.setdefault("blocks", [])
    if "fear_factor" not in blocks:
        blocks.append("fear_factor")
    if name == "Garden":
        s["menu_mappers_also"] = ["M_MAPPER_GARDEN1", "M_MAPPER_GARDEN10"]
    if name in ANIM:
        gm1 = b["gm1"]
        if not os.path.exists(os.path.join(GAME, *gm1.split("/"))):
            raise SystemExit("%s: %s not in the game folder" % (name, gm1))
        h_en, h_de = head(b["from_level"])
        add_de(h_en, h_de)
        anims = []
        for key, table, base, t_en, t_de, lines in ANIM[name]:
            a = {"key": "fear_" + key, "states": ["fear"], "head": h_en, "kind": "table", "gm1": gm1, "gfx_base": base,
                 "facing": False, "step": 1, "table": table, "title": t_en, "what": b["anim_en"],
                 "source": "%s, decompiled_fearbuildings.c:%s; picture = table value - 1 (renderBuildingAnimation 0x004E3870, renderGM counts from 1)"
                 % (b["fn"], lines[2:])}
            if name == "Chopping block":
                a["building_steps"] = 2
                a["steps_source"] = "its own counter field28_0x58: one step every second building update (decompiled_fearbuildings.c:540-555); animAdvanceThrottles is not used"
            else:
                a["building_steps"] = throttle[b["bt"]]
                a["steps_source"] = "animAdvanceThrottles[%d] = %d (data_dump.txt:42; updateBuildings, decompiled_tick.c:68-85)" % (b["bt"], throttle[b["bt"]])
            anims.append(a)
            add_de(t_en, t_de)
            add_de(b["anim_en"], b["anim_de"])
        fs["workers"][name] = {"gm1": gm1, "palette": 0, "anims": anims,
                               "_note": "building animation of a fear-factor building, not a worker; palette 0 = the colour the code passes for most of them (playerColorUnk 0; gibbet and maypole: fireRelatedRNG1 % 9)"}

for en, dtext in [("Fear factor", "Angstfaktor")]:
    add_de(en, dtext)


def save(p, d):
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)


save(R + "buildings_spec.json", spec)
save(W + "frames_spec.json", fs)
save(R + "de.json", de)
print("spec 14, frames", len(ANIM), "de added", added_de)
