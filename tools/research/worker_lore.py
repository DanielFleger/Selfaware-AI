"""Names, voice lines, sounds, panel texts, events, game texts and gold for a worker - everything around it besides states and pictures
(Daniel 01.12.2026 21:06/21:07: "die namen der holzfaeller - deren voicelines - alles andere ... das Event des Waldsterbens ... alles was
man mit Gold machen kann als querverweis ... das natuerlich alles in einem grossen verzeichnis").

Reads data/research/shc_wiki/lore_spec.json (where each thing is), cr.tex (German text of the install), the exe (sound and speech
file names, prices) and the Liga balance file; copies the sound files into docs/research/shc_wiki/audio/<worker>/ so the page can
play them. Output: data/research/shc_wiki/workers/<worker>_lore.json

Call: python tools/research/worker_lore.py <game dir (German, Liga)> <liga_ai.json> <English install dir>
"""

import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys

# ffmpeg converts the ADPCM speech copies to PCM; found on this PC 01.12.2026 (winget Gyan.FFmpeg 8.1.1)
FFMPEG = shutil.which("ffmpeg") or os.path.expandvars(
    r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\ffmpeg-8.1.1-full_build\bin\ffmpeg.exe"
)

IMAGE_BASE = 0x400000  # source: PE header of Stronghold Crusader.exe (file offset = VA - image base for .data)
GROUPS = 250  # source: cr.tex starts with 250 uint32 group offsets (text begins at byte 1040 = 260 x 4, checked 01.12.2026)
SPEECH_SLOT = 32  # source: MalePeasantSFXNames char[128][32] (VillageStudio/lib/strukturen.txt RenderingDefinedData +0xC)
SPEECH_COUNT = 128  # source: same declaration
MALE_SPEECH = 0xC  # source: VillageStudio/lib/strukturen.txt:8837 RenderingDefinedData +0xc MalePeasantSFXNames
FEMALE_SPEECH = 0x100C  # source: VillageStudio/lib/strukturen.txt:8838 RenderingDefinedData +0x100c FemalePeasantSFXNames
FEMALE_TYPES = (0x11, 0x15, 0x3F)  # source: RenderStatusMenu_Chimp, funktionswissen/eingang/rest_062.txt:813-818
SOUND_NAMES = (
    8  # source: each sound record lists 8 file names (seen 01.12.2026: chop1..4 + 4 x Null.wav)
)


def cr_tex(path, start):
    b = open(path, "rb").read()
    offs = struct.unpack_from("<%dI" % GROUPS, b, 0)

    def group(g):
        raw = b[start + 2 * offs[g] : start + 2 * offs[g + 1]].decode("utf-16-le", errors="replace")
        return raw.split("\0")[::2]

    return group


def lore(worker, w, game, exe, t, text, liga, en_dir, t_en, text_en):
    """Builds and writes the lore record of one worker."""
    g = w["gold"]
    rdd = int(g["rendering_data_va"], 16) - IMAGE_BASE
    # RenderStatusMenu_Chimp (rest_062.txt:813-818): unit types 0x11, 0x15, 0x3F speak from FemalePeasantSFXNames (+0x100C,
    # VillageStudio/lib/strukturen.txt:8838), every other from MalePeasantSFXNames (+0xC)
    names_at = FEMALE_SPEECH if w["unit_type"] in FEMALE_TYPES else MALE_SPEECH
    speech_names = [
        exe[rdd + names_at + i * SPEECH_SLOT : rdd + names_at + (i + 1) * SPEECH_SLOT]
        .split(b"\0")[0]
        .decode("latin-1")
        for i in range(SPEECH_COUNT)
    ]
    st = w["sound_table"]
    first = int(st["first_name_va"], 16) - IMAGE_BASE - st["fx_of_first_name"] * st["record_bytes"]

    def sound_files(fx):
        blk = exe[first + fx * st["record_bytes"] : first + (fx + 1) * st["record_bytes"]]
        names = [m.group().decode() for m in re.finditer(rb"[A-Za-z0-9_ \-]+\.wav", blk)][
            :SOUND_NAMES
        ]
        return [n for n in names if n != "Null.wav"]

    audio_dir = os.path.join("docs", "research", "shc_wiki", "audio", worker.lower())
    os.makedirs(audio_dir, exist_ok=True)

    def copy(rel, root=None, lang=""):
        src = os.path.join(root or game, *rel.split("/"))
        if not os.path.exists(src):
            return None
        os.makedirs(os.path.join(audio_dir, lang), exist_ok=True)
        dst = os.path.join(audio_dir, lang, os.path.basename(rel).replace(" ", "_"))
        shutil.copyfile(src, dst)
        # the speech files are IMA ADPCM (wav format 17), which browsers do not play - convert the copy to 16-bit PCM
        # (Daniel 01.12.2026 21:19: "die voicelines lassen sich nicht abspielen"); the game files stay untouched
        with open(dst, "rb") as fh:
            fmt = struct.unpack_from("<H", fh.read(24), 20)[0]
        if fmt != 1:
            tmp = dst + ".pcm.wav"
            subprocess.run(
                [FFMPEG, "-v", "error", "-y", "-i", dst, "-acodec", "pcm_s16le", tmp], check=True
            )
            os.replace(tmp, dst)
        return os.path.relpath(dst, os.path.join("docs", "research")).replace("\\", "/")

    def line(i, when, source):
        f = speech_names[i]
        return {
            "text_en": t_en(89, i),
            "audio_en": copy("fx/speech/" + f, en_dir, "en"),
            "id": i,
            "text_de": t(89, i),
            "speech_file": "fx/speech/" + f,
            "audio": copy("fx/speech/" + f),
            "when": when,
            "source": source,
        }

    sounds = []
    for s in w["sounds"]:
        files = sound_files(s["id"])
        sounds.append(
            dict(
                s,
                files=["fx/" + f for f in files],
                audio=[copy("fx/" + f) for f in files],
                missing=[f for f in files if not os.path.exists(os.path.join(game, "fx", f))],
            )
        )
    events = []
    for e in w.get("events", []):
        ev = dict(
            e,
            text_de=t(e["text"]["group"], e["text"]["entry"]),
            text_en=t_en(e["text"]["group"], e["text"]["entry"]),
        )
        if "editor_name" in e:
            ev["editor_name_de"] = t(e["editor_name"]["group"], e["editor_name"]["entry"])
            ev["editor_name_en"] = t_en(e["editor_name"]["group"], e["editor_name"]["entry"])
        if "speech" in e:
            ev["audio"] = copy("fx/speech/" + e["speech"])
            ev["audio_en"] = copy("fx/speech/" + e["speech"], en_dir, "en")
        if "speech_id" in e:
            ev["line"] = line(e["speech_id"], "worker comment", e["code"])
        events.append(ev)
    p = w["panel_texts"]

    def panel(v):
        """A panel entry (int) or what the code picks it from (lore_spec_all.py: entry / expr / conds / by-cases)."""
        if isinstance(v, int):
            return {"entry": v, "text_de": t(p["group"], v), "text_en": t_en(p["group"], v)}
        out = {k: v[k] for k in ("line", "rt", "expr", "pre", "by") if v.get(k) is not None}
        if v.get("entry") is not None:
            out.update(panel(v["entry"]))
        if v.get("conds"):
            out["conds"] = [{"if": c["if"], "line": c["line"], "then": panel(c["then"])} for c in v["conds"]]
        if v.get("cases"):
            out["cases"] = {k: panel(x) for k, x in v["cases"].items()}
            out["else"] = panel(v["else"])
        return out

    # goods: the hand-made Woodcutter entry names one (good_rt), generated entries a list
    rts = g["goods"] if "goods" in g else [g["good_rt"]]
    goods_liga = json.load(io.open(os.path.join("data", "research", "shc_wiki", "goods_liga.json"), encoding="utf-8"))
    goods = []
    for rt in rts:
        key = g["liga_key"] if rt == g.get("good_rt") else goods_liga["rt_to_liga_key"].get(str(rt))
        lb = liga["resources"].get(key, {}) if key else {}
        goods.append(
            {
                "rt": rt,
                "good_en": t_en(2, rt),
                "good_de": t(2, rt),
                "buy_game": struct.unpack_from("<26i", exe, rdd + 0x54754)[rt],
                "sell_game": struct.unpack_from("<25i", exe, rdd + 0x547BC)[rt],
                "buy_liga": lb.get("buy"),
                "sell_liga": lb.get("sell"),
                "liga_key": key,
            }
        )
    # building cost in gold (DAT_BUILDING_COST via tools/research/building_record.py: cost order wood, stone, iron, pitch, gold)
    buildings = []
    bdir = os.path.join("data", "research", "shc_wiki", "buildings")
    for f in sorted(os.listdir(bdir)):
        b = json.load(io.open(os.path.join(bdir, f), encoding="utf-8"))
        if (b.get("workers") or {}).get("unit_type") == w["unit_type"] and b.get("cost"):
            c = b["cost"]
            gi = c["order"].index("gold")
            buildings.append(
                {
                    "name": b["name"],
                    "gold_game": c["game"][gi],
                    "gold_liga": c["liga"][gi] if c.get("liga") else None,
                    "source": "%s (data/research/shc_wiki/buildings/%s)" % (c["source"], f),
                }
            )
    out = {
        "worker": worker,
        "_source": "tools/research/worker_lore.py from data/research/shc_wiki/lore_spec.json (cr.tex = German text of this install)",
        "names": {
            "first_names_en": text_en(w["names"]["first_names"]["group"])[
                w["names"]["first_names"]["range"][0] : w["names"]["first_names"]["range"][1] + 1
            ],
            # animals draw no surname (lore_spec "surnames": null)
            "surnames_en": [n for n in text_en(w["names"]["surnames"]["group"])[1:] if n]
            if w["names"].get("surnames")
            else [],
            "occupation_en": t_en(
                w["names"]["occupation"]["group"], w["names"]["occupation"]["entry"]
            ),
            "first_names_de": text(w["names"]["first_names"]["group"])[
                w["names"]["first_names"]["range"][0] : w["names"]["first_names"]["range"][1] + 1
            ],
            "surnames_de": [n for n in text(w["names"]["surnames"]["group"])[1:] if n]
            if w["names"].get("surnames")
            else [],
            "occupation_de": t(
                w["names"]["occupation"]["group"], w["names"]["occupation"]["entry"]
            ),
            "first_range": w["names"]["first_names"]["range"],
            "source": "%s; %s; %s"
            % (
                w["names"]["first_names"]["source"],
                (w["names"].get("surnames") or {}).get("source", "no surname"),
                w["names"]["occupation"]["source"],
            ),
        },
        "own_voice_lines": [dict(line(v["id"], v["when"], v["source"]), when_de=v.get("when_de")) for v in w["own_voice_lines"]],
        "voice_rule": w["voice_rule"],
        "panel_texts": {k: panel(v) for k, v in p["by_state"].items()},
        "panel_source": p["source"],
        "sounds": sounds,
        "events": events,
        "game_texts": [
            dict(x, text_de=t(x["group"], x["entry"]), text_en=t_en(x["group"], x["entry"]))
            for x in w.get("game_texts", [])
        ],
        "gold": {
            # per good: the game name in both languages (cr.tex group 2 is in RT order) - the page builds "buy <good>" from it
            "goods": goods,
            "goods_source": g.get("goods_source", "lore_spec good_rt"),
            "source": "%s / %s [RT]; liga_ai.json resources[key from data/research/shc_wiki/goods_liga.json]"
            % (g["buy_table"], g["sell_table"]),
            "buildings": buildings,
        },
    }
    os.makedirs(os.path.join("data", "research", "shc_wiki", "workers"), exist_ok=True)
    path = os.path.join("data", "research", "shc_wiki", "workers", "%s_lore.json" % worker.lower())
    io.open(path, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print(
        path,
        "names",
        len(out["names"]["first_names_de"]),
        len(out["names"]["surnames_de"]),
        "lines",
        [x["id"] for x in out["own_voice_lines"]],
        "gold",
        [(x["rt"], x["buy_game"], x["sell_game"]) for x in goods],
        [(b["name"], b["gold_game"]) for b in buildings],
        "missing",
        [m for s in sounds for m in s["missing"]],
    )


def main(game, liga_path, en_dir):
    spec = json.load(
        io.open(os.path.join("data", "research", "shc_wiki", "lore_spec.json"), encoding="utf-8")
    )
    liga = json.load(io.open(liga_path, encoding="utf-8"))
    exe = open(os.path.join(game, "Stronghold Crusader.exe"), "rb").read()
    text = cr_tex(os.path.join(game, "cr.tex"), spec["cr_tex"]["text_start_byte"])

    def t(g, e):
        items = text(g)
        return items[e] if e < len(items) else ""

    # English install (text and speech), Daniel 01.12.2026 21:19: "die englische version anschauen damit wir spaeter einfach komplett
    # auf deutsch uebersetzen koennen"
    text_en = cr_tex(os.path.join(en_dir, "cr.tex"), spec["cr_tex"]["text_start_byte"])

    def t_en(g, e):
        items = text_en(g)
        return items[e] if e < len(items) else ""

    for worker, w in spec["workers"].items():
        lore(worker, w, game, exe, t, text, liga, en_dir, t_en, text_en)


if __name__ == "__main__":
    main(*sys.argv[1:])
