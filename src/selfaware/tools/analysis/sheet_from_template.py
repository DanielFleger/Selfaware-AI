# -*- coding: utf-8 -*-
"""Build a sheet for Daniel from the portal template (Grundgesetz P1.21, P1.22, P1.26).

Daniel 29.11.2026 19:00: "Deine ampelvorlage ist komplett random und entspricht nicht der vorlage aus dem grundgesetzt im
portal bitte fixen". The template (BERICHT-VORLAGE.html) builds traffic light, note field, image paste, "Alles passt" and the
file store itself; this module only fills the markers and the points, then runs the portal's blatt-pruefen.py and fails on red.
The portal's write guard (~/.claude/hooks/bericht-aus-vorlage.py) only matches "Dokumente/DD-Berichte/" and never fires on this
Windows PC (folder "Documents") - this check is chained to the build instead.

Content file (JSON): {"out": path, "kennung", "bereich", "datum", "titel", "aufgabe", "speicher", "ergebnis", "projekt",
"sitzung", "personen", "auftragsdatei", "schlagwort", "frage": {"text", "rat"} or null,
"punkte": [{"titel", "hint" (optional), "html", "rat"}]}. Texts are HTML.

Call: PYTHONPATH=src python -m selfaware.tools.analysis.sheet_from_template <content.json>
"""

import io
import json
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
CONFIG = os.path.join(ROOT, "configs", "sheet_template.json")
MARKERS = (
    "kennung",
    "bereich",
    "datum",
    "titel",
    "aufgabe",
    "speicher",
    "ergebnis",
    "projekt",
    "sitzung",
    "personen",
    "auftragsdatei",
    "schlagwort",
)


def paths():
    cfg = json.load(io.open(CONFIG, encoding="utf-8"))
    repo = os.path.expanduser(cfg["portal_repo"])
    return os.path.join(repo, cfg["template"]), os.path.join(repo, cfg["checker"])


def panel(nr, p):
    hint = '<p class="hint">%s</p>\n  ' % p["hint"] if p.get("hint") else ""
    return (
        '<div class="panel" data-punkt="p%d">\n  <h2><span class="nr">%d</span>%s</h2>\n  %s%s\n'
        '  <p class="rat"%s><b>Mein Rat:</b> %s</p>\n</div>\n'
        % (nr, nr, p["titel"], hint, p["html"], marke(p), p["rat"])
    )


def marke(p):
    """Short label of the advice (blatt-pruefen.py: every sheet dated 05.12.2026 or later needs data-rat on each advice)."""
    return ' data-rat="%s"' % p["marke"] if p.get("marke") else ""


def build(content, template_text):
    t = template_text
    start = t.index("<!-- ================= AB HIER DEINE PUNKTE ================= -->")
    end = t.index("<!-- ================= ENDE DEINER PUNKTE ================= -->")
    points = "\n".join(panel(i + 1, p) for i, p in enumerate(content["punkte"]))
    t = (
        t[:start]
        + "<!-- ================= AB HIER DEINE PUNKTE ================= -->\n\n"
        + points
        + "\n"
        + t[end:]
    )
    frage = content.get("frage")
    block = re.search(r"<div class=\"panel\" data-punkt=\"pfrage\">.*?</div>\n", t, re.S)
    if frage:
        t = t.replace("XXX-RAT-ZUR-FRAGE", frage["rat"]).replace("XXX-FRAGE", frage["text"])
    else:
        t = t[: block.start()] + t[block.end() :]
    for key in sorted(
        MARKERS, key=len, reverse=True
    ):  # no marker sits inside another (ANLEITUNG 2.), longest first anyway
        t = t.replace("XXX-" + key.upper(), content[key])
    left = sorted(set(re.findall(r"XXX-[A-Z-]+", t)))
    if left:
        raise ValueError("markers left: %s" % left)
    return t


def main(content_path):
    content = json.load(io.open(content_path, encoding="utf-8"))
    template, checker = paths()
    out = os.path.expanduser(content["out"])
    if os.path.exists(out):
        raise SystemExit("exists, nothing overwritten (P4.6): %s" % out)
    text = build(content, io.open(template, encoding="utf-8").read())
    io.open(out, "w", encoding="utf-8", newline="\n").write(text)
    check = subprocess.run(
        [sys.executable, checker, out],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    print(check.stdout.strip())
    if check.returncode != 0:
        print(check.stderr.strip())
        raise SystemExit(
            "blatt-pruefen red (%d) - sheet not handed over: %s" % (check.returncode, out)
        )
    print("ok", out)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
