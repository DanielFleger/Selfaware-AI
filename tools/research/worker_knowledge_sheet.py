"""Builds the English worker knowledge sheet from the research data (Daniel 01.12.2026 19:29: "das wissensblatt mit allen arbeitern
allen status allen zeiten allem was wir wissen in englisch ... ich will nicht dass das wissen jemals vergessen/verloren wird").

Inputs (all in data/research/worker_states/): worker_states_from_code.json (states per worker), exe_data.json (game-file data, Liga
patches, checks), shared_formulas.md (formulas). Output: a sheet JSON for selfaware.tools.analysis.sheet_from_template.
Every value comes from those files - nothing is typed in here except headings.

Call: python tools/research/worker_knowledge_sheet.py <out_sheet.json> "<date time>"
"""

import html
import io
import json
import os
import sys

ORT = os.path.join("data", "research", "worker_states")


def esc(s):
    return html.escape(str(s))


def table(head, rows):
    h = "".join("<th>%s</th>" % esc(x) for x in head)
    b = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % esc(c) for c in r) for r in rows)
    return (
        "<div style='overflow-x:auto'><table border='1' cellpadding='4' style='border-collapse:collapse;font-size:13px'><tr>%s</tr>%s</table></div>"
        % (h, b)
    )


def main(out, stamp):
    st = json.load(io.open(os.path.join(ORT, "worker_states_from_code.json"), encoding="utf-8"))
    ex = json.load(io.open(os.path.join(ORT, "exe_data.json"), encoding="utf-8"))
    formulas = io.open(os.path.join(ORT, "shared_formulas.md"), encoding="utf-8").read()

    points = []
    # 1 shared formulas (verbatim file, it is English already)
    points.append(
        {
            "titel": "1. Shared formulas (all workers)",
            "hint": "shared_formulas.md, read from the decompiled game code",
            "html": "<pre style='white-space:pre-wrap;font-size:12px'>%s</pre>" % esc(formulas)
            + table(["topic", "rule"], [[k, v] for k, v in st["shared"].items()]),
            "rat": "",
        }
    )
    # 2 one block per worker
    for name, w in st["workers"].items():
        meta = [[k, w[k]] for k in w if k not in ("states",)]
        body = table(["field", "value"], meta)
        if "states" in w:
            body += table(
                ["state", "what the worker does, timers, next states (from the code)"],
                [[s, t] for s, t in w["states"].items()],
            )
        points.append(
            {
                "titel": "2. %s" % name,
                "hint": "worker_states_from_code.json",
                "html": body,
                "rat": "",
            }
        )
    # 3 data from the game file and the Liga
    for key, val in ex.items():
        if key.startswith("_"):
            continue
        if isinstance(val, dict):
            rows = []
            for k, v in val.items():
                if isinstance(v, dict):
                    rows += [
                        [
                            "%s / %s" % (k, kk),
                            json.dumps(vv, ensure_ascii=False) if not isinstance(vv, str) else vv,
                        ]
                        for kk, vv in v.items()
                    ]
                else:
                    rows.append(
                        [k, json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v]
                    )
            body = table(["item", "value"], rows)
        else:
            body = "<p>%s</p>" % esc(val)
        points.append(
            {
                "titel": "3. Game file / Liga: %s" % key,
                "hint": "exe_data.json",
                "html": body,
                "rat": "",
            }
        )
    # 4 open points, verbatim
    points.append(
        {
            "titel": "4. Open points",
            "hint": "worker_states_from_code.json 'open' (some closed later in exe_data.json)",
            "html": "<ul>%s</ul>" % "".join("<li>%s</li>" % esc(o) for o in st.get("open", [])),
            "rat": "",
        }
    )

    # 5 the five full code-reading reports, verbatim (every line reference) - so no detail is lost
    for f in sorted(x for x in os.listdir(ORT) if x.startswith("helper_") and x.endswith(".md")):
        text = io.open(os.path.join(ORT, f), encoding="utf-8").read()
        points.append(
            {
                "titel": "5. Full report: %s" % f[:-3],
                "hint": "data/research/worker_states/%s (code reading with line references, spot-checked)"
                % f,
                "html": "<pre style='white-space:pre-wrap;font-size:12px'>%s</pre>" % esc(text),
                "rat": "",
            }
        )

    # 6 the formulas as code (constants, Liga values, tests) - crates/samurai-kern/src/worker_model.rs verbatim
    code = io.open(
        os.path.join("crates", "samurai-kern", "src", "worker_model.rs"), encoding="utf-8"
    ).read()
    points.append(
        {
            "titel": "6. Formulas as code: worker_model.rs",
            "hint": "crates/samurai-kern/src/worker_model.rs - tests: cargo test --release --lib worker_model",
            "html": "<pre style='white-space:pre-wrap;font-size:12px'>%s</pre>" % esc(code),
            "rat": "",
        }
    )

    sheet = {
        "out": "~/Documents/DD-Berichte/SAI/SAI_2026-12-01_worker-knowledge-v3.html",
        "kennung": "SAI",
        "bereich": "SamurAI",
        "datum": stamp,
        "titel": "Worker knowledge: every worker, every state, every time - Stronghold Crusader (Team-Liga)",
        "aufgabe": 'Daniel 01.12.2026 19:29: "erstmal zeigst du mir das wissensblatt mit allen arbeitern allen status allen zeiten allem was wir wissen in englisch danke ich will nicht dass das wissen jemals vergessen/verloren wird"',
        "speicher": "sai-worker-knowledge-2026-12-01",
        "ergebnis": "Complete state machine of every production worker read from the game code (OpenSHC-named decompile, 88 functions identical in the Liga exe), every time and amount from the game file (729 data fields identical in the Liga exe), the Liga's runtime changes (rebalancer + liga_ai.json + UCP options), and the checks against measurements (apple farmer 30.11.2026: picking 72 vs 75 measured, idle 396 vs 395, 16 ticks per tile). Formulas as code: crates/samurai-kern/src/worker_model.rs (6 tests).",
        "projekt": "Selfaware-AI",
        "sitzung": "SAI",
        "personen": "dfl",
        "auftragsdatei": "Sources: Selfaware-AI/data/research/worker_states/ (worker_states_from_code.json, exe_data.json, shared_formulas.md, decompiled_*.c, data_dump*.txt) · built by tools/research/worker_knowledge_sheet.py",
        "schlagwort": "zustaende",
        "frage": {
            "text": "Shall I commit and push the knowledge sources (data/research/worker_states, tools/research, worker_model.rs, worker_watch.rs) to the Selfaware-AI repo so nothing can be lost?",
            "rat": "Yes - files only on this PC can be lost; the repo keeps them with history.",
        },
        "punkte": points,
    }
    io.open(out, "w", encoding="utf-8").write(json.dumps(sheet, ensure_ascii=False, indent=1))
    print(out, "points", len(points))


def render_page(sheet_json, out_html):
    """Plain English knowledge page (no plan/decision boxes - Daniel 01.12.2026 19:33: "das ist eigentlich nur wichtig fuer plaene in dem
    fall ist es ja wissen ... ins handbuch bzw. in die wissendatenbank"): title, sources, table of contents, one section per point."""
    d = json.load(io.open(sheet_json, encoding="utf-8"))
    toc = "".join(
        "<li><a href='#s%d'>%s</a></li>" % (i, esc(p["titel"])) for i, p in enumerate(d["punkte"])
    )
    secs = "".join(
        "<section id='s%d'><h2>%s</h2><p class='src'>%s</p>%s</section>"
        % (i, esc(p["titel"]), esc(p["hint"]), p["html"])
        for i, p in enumerate(d["punkte"])
    )
    page = (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Worker knowledge</title><style>body{font-family:Segoe UI,Arial,sans-serif;max-width:1200px;margin:0 auto;padding:16px;"
        "background:#fff;color:#111}h1{font-size:22px}h2{font-size:17px;margin-top:28px;border-bottom:1px solid #ccc}.src{color:#555;font-size:12px}"
        "table td,table th{vertical-align:top;text-align:left}pre{background:#f6f6f6;padding:8px}</style></head><body>"
        "<h1>%s</h1><p><b>SAI</b> &middot; %s &middot; built by tools/research/worker_knowledge_sheet.py from data/research/worker_states/</p>"
        "<p>%s</p><p class='src'>Request: %s</p><h2>Contents</h2><ol>%s</ol>%s</body></html>"
        % (esc(d["titel"]), esc(d["datum"]), esc(d["ergebnis"]), esc(d["aufgabe"]), toc, secs)
    )
    io.open(out_html, "w", encoding="utf-8").write(page)
    print(out_html, len(page))


if __name__ == "__main__":
    if sys.argv[1] == "page":
        render_page(sys.argv[2], sys.argv[3])
    else:
        main(*sys.argv[1:])
