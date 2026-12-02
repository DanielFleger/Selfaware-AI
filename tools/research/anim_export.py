"""Exports of every wiki animation (Daniel 01.12.2026 22:03: "... exportieren als video oder als png sequence bzw. auch die tilemap"):
- <worker>/<key>_frames.zip: all single frames as PNG, one folder per direction (d0..d7), in play order
- <worker>/<key>_d<n>.webm: one video per direction (VP9 with transparency)
- the picture sheet ("tilemap") is the strip the page already shows (worker_frames/<worker>/<key>.png)
written to docs/research/shc_wiki/exports/, plus exports.json for the page.

Video speed: the page's default playback of 20 game ticks per second (a viewer choice - the game itself runs 40 ticks per second at its default speed, decompiled_tick.c),
so frames per second = 20 / ticks per step; building animations count building updates (one per game tick, decompiled_tick.c:325).

Call: python tools/research/anim_export.py <game dir> <AI-Toolkit dir> <temp dir>
"""

import io
import json
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TICKS_PER_SECOND_VIEW = 20  # source: the page's default playback (worker_knowledge_sheet.py input #tps value 20) - a viewer choice
FFMPEG = shutil.which("ffmpeg") or os.path.expandvars(
    r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe"
    r"\ffmpeg-8.1.1-full_build\bin\ffmpeg.exe"
)


def main(game, toolkit, tmp):
    os.makedirs(tmp, exist_ok=True)
    frames = os.path.join("data", "research", "worker_states", "frames_by_state.json")
    spec = os.path.join("data", "research", "worker_states", "frames_spec.json")
    res = subprocess.run(
        ["node", os.path.join(HERE, "anim_export.js"), toolkit, game, frames, spec, tmp],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise SystemExit("anim_export.js failed: " + res.stderr.strip())
    manifest = json.load(io.open(os.path.join(tmp, "manifest.json"), encoding="utf-8"))
    out_root = os.path.join("docs", "research", "shc_wiki", "exports")
    index = {}
    for key, m in manifest.items():
        worker, anim = key.split("/")
        out_dir = os.path.join(out_root, worker)
        os.makedirs(out_dir, exist_ok=True)
        src_dir = os.path.join(tmp, worker, anim)
        zpath = os.path.join(out_dir, anim + "_frames.zip")
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_STORED) as z:
            for d in m["dirs"]:
                for f in sorted(os.listdir(os.path.join(src_dir, d))):
                    z.write(os.path.join(src_dir, d, f), "%s/%s/%s" % (anim, d, f))
        videos = []
        tps = m["ticks_per_step"] or 1
        for d in m["dirs"]:
            v = os.path.join(out_dir, "%s_%s.webm" % (anim, d))
            r = subprocess.run(
                [
                    FFMPEG,
                    "-v",
                    "error",
                    "-y",
                    "-framerate",
                    "%d/%d" % (TICKS_PER_SECOND_VIEW, tps),
                    "-i",
                    os.path.join(src_dir, d, "%04d.png"),
                    "-c:v",
                    "libvpx-vp9",
                    "-pix_fmt",
                    "yuva420p",
                    "-b:v",
                    "0",
                    "-crf",
                    "20",
                    v,
                ],
                capture_output=True,
                text=True,
            )
            if r.returncode != 0:
                raise SystemExit("ffmpeg failed for %s: %s" % (v, r.stderr.strip()))
            videos.append(os.path.relpath(v, os.path.join("docs", "research")).replace("\\", "/"))
        index[key] = {
            "frames_zip": os.path.relpath(zpath, os.path.join("docs", "research")).replace(
                "\\", "/"
            ),
            "videos": videos,
            "frames": m["frames"],
            "fps": "%d/%d" % (TICKS_PER_SECOND_VIEW, tps),
            "step_unit": m["step_unit"],
        }
    io.open(os.path.join(out_root, "exports.json"), "w", encoding="utf-8").write(
        json.dumps(index, ensure_ascii=False, indent=1)
    )
    print("exports", len(index), "videos", sum(len(x["videos"]) for x in index.values()))


if __name__ == "__main__":
    main(*sys.argv[1:])
