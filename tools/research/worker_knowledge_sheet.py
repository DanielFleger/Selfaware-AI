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
import re
import sys

ORT = os.path.join("data", "research", "worker_states")


def esc(s):
    return html.escape(str(s))


def table(head, rows):
    h = "".join("<th>%s</th>" % ui(x) for x in head)
    b = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % esc(c) for c in r) for r in rows)
    return (
        "<div style='overflow-x:auto'><table border='1' cellpadding='4' style='border-collapse:collapse;font-size:13px'><tr>%s</tr>%s</table></div>"
        % (h, b)
    )


def compact(nums):
    """[768, 776, 784] -> '768-784 step 8' when evenly spaced, else the list."""
    if len(nums) > 2 and len({b - a for a, b in zip(nums, nums[1:], strict=False)}) == 1:
        return "%d-%d step %d" % (nums[0], nums[-1], nums[1] - nums[0])
    return ", ".join(map(str, nums))


def anim_rows(rows, prefix="w"):
    """Animations of one worker (frames_by_state.json), one block per state (no wide table - Daniel 01.12.2026 20:18 "die tabelle
    wird zu breit ... die animationen standardmaessig ausklappen"): heading, a player per facing (all 8 where the code turns the
    worker), the full picture sheet folded, and where it is stored in the game."""
    out, toc = [], []

    def first_state(r):
        # cards in the order of the state numbers (Daniel 01.12.2026 22:29 review: 108 stood between 8 and 10); named states last
        n = r["states"][0]
        return int(n) if n.isdigit() else 10**6

    def short(r):
        # contents entry: the spec's title, else the description up to its first explanation - never cut inside a word or bracket
        if r.get("title"):
            return r["title"]
        t = re.split(r" \(|: |; |\. | - ", r["what"])[0]
        return t + (" (uphill)" if "uphill" in r["key"] else "")

    for r in sorted(rows, key=first_state):
        bid = "%s-st-%s" % (prefix, r["key"])
        # a building animation of a fear-factor building names its fear level instead of a state (frames_spec "head", 03.12.2026)
        st_en = r.get("head") or "State %s" % ", ".join(r["states"])
        toc.append((bid, st_en, short(r), 2))
        # short head like the contents entry, the explanation below it (review 01.12.2026: a whole paragraph stood in the bold head)
        head = "<div class='sthead' id='%s'><b>%s</b></div>%s" % (
            bid,
            heading(st_en, short(r), " · "),
            "<p class='stwhat'>%s</p>" % esc(r["what"]) if r["what"] != short(r) else "",
        )
        if "pictures" not in r:
            out.append(
                "<div class='st'>%s<p><i>no picture of its own</i></p><p class='src'>code: %s</p></div>"
                % (head, esc(r["source"]))
            )
            continue
        seqs = r["sequences"]
        tps = r.get("ticks_per_step")
        steps = sum(len(q) for q in seqs)
        # a building animation steps per building update, not per tick (checker 01.12.2026: "96 x 4 ticks" was wrong)
        unit = "building updates" if r["gm1"].startswith("gm/anim_") else "ticks"
        length = (
            # "x 1 building update", not "x 1 building updates" (checker 02.12.2026)
            "%d steps x %d %s = %d %s" % (steps, tps, unit[:-1] if tps == 1 else unit, steps * tps, unit)
            if tps
            else "one still picture"
        )
        if len(seqs) > 1:
            length += " (%d variants: %s steps)" % (len(seqs), ", ".join(str(len(q)) for q in seqs))
        # one player; the page-wide direction choice (speedbar) picks its sheet row (Daniel 01.12.2026 20:20: "global auswaehlen in
        # welcher rotations richtung man das asset/die animation sehen will ... damit die tabelle nicht zu crowded ist")
        players = (
            "<figure><div class='anim' style='width:%dpx;height:%dpx;background-image:url(&quot;%s&quot;)' data-cw='%d' data-ch='%d' "
            "data-facings='%d' data-seqs='%s' data-tps='%s' data-exp='%s'></div><figcaption>%s</figcaption></figure>"
            % (
                r["cell_w"],
                r["cell_h"],
                esc(r["strip"]),
                r["cell_w"],
                r["cell_h"],
                r["facings"],
                esc(json.dumps(seqs)),
                tps or 0,
                esc("%s/%s" % (prefix, r["key"])),
                "<span class='dirlabel'>direction 0</span>"
                if r["facings"] > 1
                else "no direction (the code adds none)",
            )
        )
        if r["kind"] == "set":
            # still pictures shown side by side, no player
            players = "<div class='stripbox'><img src='%s' alt='%s'></div>" % (
                esc(r["strip"]),
                esc(r["key"]),
            )
        # a set of still pictures is already shown whole - no second copy of the same sheet (review 01.12.2026)
        sheet = (
            ""
            if r["kind"] == "set"
            else (
                "<details class='allpics'><summary>all single pictures (%d direction%s x %d)</summary>"
                "<div class='stripbox'><img src='%s' alt='all pictures of %s' loading='lazy'></div></details>"
                % (
                    r["facings"],
                    "s" if r["facings"] > 1 else "",
                    len(r["pictures"]),
                    esc(r["strip"]),
                    esc(r["key"]),
                )
            )
        )
        extra = [r["formula"]]
        for k in ("sound", "end_gfx"):
            if k in r:
                label = (
                    "end picture (gfxNumber; picture index = value - 1)" if k == "end_gfx" else k
                )
                extra.append("%s: %s" % (label, r[k]))
        if "tables" in r:
            extra.append(
                "table values: "
                + " | ".join(
                    "%s = %s" % (n, " ".join(map(str, v)))
                    for n, v in zip(r["tables"], r["table_values"], strict=True)
                )
            )
        rng = compact(r["pictures"])
        if r["facings"] > 1:
            # a shifted direction (worker_frames "facing_shift", e.g. the opposite one) names the sheet row, not the direction
            # four sheet rows where the code adds facing / 2 (checker 06.12.2026: "direction d = index + d" was wrong there)
            rng += (" (sheet row 0; direction d = index + (d + %d) mod 8)" % r["facing_shift"] if r.get("facing_shift")
                    else " (sheet row r for directions 2r and 2r + 1: index + r)" if r["facings"] == 4
                    else " (direction 0; direction d = index + d)")
        # where it is stored stays visible; formulas, table values and code lines fold away (review 01.12.2026: number walls)
        stored = (
            "<p class='where'>Stored in the game: <b>%s</b>, picture index %s, of %d pictures in the file</p>"
            "<details class='code'><summary>code details</summary><p class='where'>%s<br><span class='src'>code: %s &middot; %s</span>"
            "</p></details>"
            % (
                esc(r["gm1"]),
                esc(rng),
                r["pictures_in_file"],
                "<br>".join(esc(x) for x in extra),
                esc(r["source"]),
                esc(r.get("ticks_note", "")),
            )
        )
        out.append(
            "<div class='st'>%s<details class='ani' open><summary>animation &middot; %s</summary><div class='dirs'>%s</div>%s"
            "</details>%s</div>" % (head, esc(length), players, sheet, stored)
        )
    return "<h3 id='%s-states'>%s</h3>%s" % (
        prefix,
        ui("States: animations (pictures from the game file)"),
        "".join(out),
    ), toc


UI = "shc_wiki/ui"  # build-menu button pictures, relative to docs/research/
# the Team-Liga balance file of this PC - the same path build.sh passes to building_record.py and worker_lore.py
LIGA_AI = "C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader Extreme Team-Liga/ucp/plugins/Mod-KI-Team-Liga-2.0.2/resources/balance/liga_ai.json"
BLD = "shc_wiki/buildings"  # building pictures, relative to docs/research/


def _answers():
    p = os.path.join(ORT, "open_points_answers.json")
    return json.load(io.open(p, encoding="utf-8")) if os.path.exists(p) else {"open": [], "reports": {}}


STATUS = {
    "answered": ("answered", "beantwortet"),
    "partly": ("partly answered", "teilweise beantwortet"),
    "as coded": ("as coded", "so im Code"),
    "open": ("still open", "weiter offen"),
}


def open_points_table(points):
    """The 'open' list of worker_states_from_code.json with the answer found later (Daniel 02.12.2026 21:06)."""
    ans = {a["point"]: a for a in _answers()["open"]}
    rows = []
    for o in points:
        a = ans.get(o)
        if a is None:
            # every open point needs its own entry (status "open" if still open) - a missing or reworded entry would silently
            # show "still open" (Daniel 02.12.2026 21:34: the movementSpeed point was answered but shown open)
            raise SystemExit("open point without exact entry in open_points_answers.json: %r" % o)
        st = STATUS.get(a["status"], (a["status"], a["status"])) if a else ("still open", "weiter offen")
        rows.append([esc(o), ui(*st), ui(a["en"], a["de"]) if a else ""])
    return rtable(["point", "status", "answer"], rows)


def answers_box(report):
    """Above a verbatim helper report: what became of its open points (open_points_answers.json)."""
    items = _answers()["reports"].get(report, [])
    if not items:
        return ""
    rows = [[esc(x["n"]), ui(*STATUS.get(x["status"], (x["status"], x["status"]))), ui(x["en"], x["de"])] for x in items]
    return "<div class='openbox'><b>%s</b>%s</div>" % (
        ui("The open points of this report, answered later", "Die offenen Punkte dieses Berichts, später beantwortet"),
        rtable(["open point", "status", "answer"], rows),
    )


_VIDEOS = {}


def building_videos():
    """building type (str) -> {bik, mp4} from data/research/shc_wiki/building_videos.json (empty if the file is missing)."""
    if not _VIDEOS:
        p = os.path.join("data", "research", "shc_wiki", "building_videos.json")
        if os.path.exists(p):
            _VIDEOS.update(json.load(io.open(p, encoding="utf-8"))["by_building_type"])
    return _VIDEOS


def fear_block(rec, bid):
    """Fear factor of a good / bad thing (Daniel 03.12.2026 07:53): how it counts, its update function and animation rule, the shared
    rules, the level table with the Liga values behind the balance switch, and the animation strips (frames_by_state.json under the
    building's name). Everything from data/research/shc_wiki/fear_factor.json."""
    ff = json.load(io.open(os.path.join("data", "research", "shc_wiki", "fear_factor.json"), encoding="utf-8"))
    b = ff["buildings"][rec["name"]]
    liga = rec.get("fear_liga") or {}
    counts = (
        ui("good thing: counts +1", "gutes Ding: zählt +1")
        if b["fear"] > 0
        else ui("bad thing: counts -1", "böses Ding: zählt -1")
    )
    rows = [
        [ui("counts as", "zählt als"), counts + src("recomputeAllFearFactors @ 0040b260, decompiled_fear.c:124-180")],
        [ui("update function", "Gebäudefunktion"), "<code>%s</code>" % esc(b["fn"]) + src("decompiled_fearbuildings.c:" + b["lines"][2:])],
        [ui("animation", "Animation"), ui(b["anim_en"], b["anim_de"])],
    ]
    html = "<h4 id='%s-fear'>%s</h4>%s" % (bid, ui("Fear factor", "Angstfaktor"), rtable(["what", "value"], rows))
    html += "<ul class='ffrules'>%s</ul>" % "".join(
        "<li>%s%s</li>" % (ui(r["en"], r["de"]), src(r["source"])) for r in ff["rules"]
    )
    lv = ff["levels"]

    def cell(k, i):
        lg = liga.get(lv[k]["liga_key"])
        return mv(str(lv[k]["game"][i]), str(lg[i]) if lg else None)

    table_rows = [
        ["%+d" % lvl if lvl else "0", cell("popularity", i), cell("productivity", i), cell("combat", i)]
        for i, lvl in enumerate(lv["order"])
    ]
    d = lv["divisor"]
    html += "<h4 id='%s-fearlevels'>%s</h4>%s%s<p>%s: %s%s</p>" % (
        bid,
        ui("Fear levels (switch: Balance above)", "Angststufen (Umschalter: Balance oben)"),
        rtable(["fear level", "popularity per update", "work speed %", "combat damage %"], table_rows),
        src(
            "game: %s, %s, %s; Liga: liga_ai.json fear_factor via rebalancer-1.1.3 edit_fear_factor (init.lua:1283-1378)"
            % (lv["popularity"]["source"], lv["productivity"]["source"], lv["combat"]["source"])
        ),
        ui("divided by", "geteilt durch"),
        mv(d["game_en"], d["liga_en"] if liga.get("coverage") is not None else None, game_de=d["game_de"], liga_de=d["liga_de"]),
        src(d["source"]),
    )
    html += "<p class='note'>%s</p>" % ui(ff["common_en"], ff["common_de"])
    fpath = os.path.join(ORT, "frames_by_state.json")
    frames = json.load(io.open(fpath, encoding="utf-8")) if os.path.exists(fpath) else {}
    if rec["name"] in frames:
        html += anim_rows(frames[rec["name"]], bid + "-ff")[0]
    return html


def building_html(rec, bid, link=None):
    """The building part on top (Daniel 01.12.2026 21:03: "oben Gebaeude - Aussehen - kosten - leben und eben alles programmtechnische
    wie type goods aussehen der goods"), from data/research/shc_wiki/buildings/<slug>.json."""
    figs = "".join(
        "<figure><img src='%s/%s' alt='%s'><figcaption>%s<br><span class='src'>%s</span></figcaption></figure>"
        % (BLD, esc(p["file"]), esc(p["what"]), ui(p["what"], p["what_de"]) if p.get("what_de") else esc(p["what"]), esc(p["source"]))
        for p in rec["pictures"]
        if p["what"] != "worker sketch picture"
    )
    btn = rec.get("menu_button") or {}
    if btn.get("picture"):
        idx = btn["picture"]["index"]
        gm = os.path.basename(btn["picture"]["gm1"])[:-4]
        figs += (
            "<figure><img src='%s/%s_%d.png' alt='menu button'> <img src='%s/%s_%d.png' alt='menu button hover'>"
            "<figcaption>build-menu button, normal and hover<br><span class='src'>%s #%d, #%d; menu group %s at x %s, y %s</span>"
            "</figcaption></figure>"
            % (
                UI,
                gm,
                idx,
                UI,
                gm,
                idx + 1,
                btn["picture"]["gm1"],
                idx,
                idx + 1,
                btn["tab_group"],
                btn["position"]["x"],
                btn["position"]["y"],
            )
        )
    # the panel video the game plays when this building's panel opens (tools/research/building_videos.py, Daniel 02.12.2026 21:06)
    vid = building_videos().get(str((rec.get("code") or {}).get("building_type")))
    if vid and vid.get("mp4"):
        figs += (
            "<figure><video src='%s' controls loop muted playsinline preload='metadata'></video><figcaption>%s<br>"
            "<span class='src'>binks/%s; DAT_BuildingBikArray[%s], MenuView_BuildingAndStatusMenu_Prepare @ 00446c00</span>"
            "</figcaption></figure>"
            % (
                esc(vid["mp4"]),
                ui("panel video - the game plays it when the building's panel opens",
                   "Fenstervideo - das Spiel spielt es, wenn sich das Fenster des Gebäudes öffnet"),
                esc(vid["bik"]),
                (rec.get("code") or {}).get("building_type"),
            )
        )
    figs += entrance_view(rec)
    c, h, w = rec["cost"], rec["health"], rec["workers"]
    # the same worker as at another building (priest: chapel; fireman: well) - one click jumps to him there instead of a
    # second copy (Daniel 02.12.2026 08:25: "der verweis einfach besser sein man klickt drauf und kommt zum priester")
    goto = ""
    if link and not w["names"]:
        goto = "<a class='wlink' href='#%s-worker'>%s</a> " % (
            link["worker"].lower(),
            ui(
                "%s - see %s" % (link["worker"], link["at"].lower()),
                "%s - siehe %s" % (worker_de(link["worker"]), german().names.get(link["at"]) or de_of(link["at"])),
            ),
        )

    def cost_text(v):
        # every resource with its number, also 0 - another balance may charge gold (Daniel 01.12.2026 21:19)
        return ", ".join("%d %s" % (n, k) for n, k in zip(v, c["order"], strict=True))

    def cost_text_de(v):
        return ", ".join(
            "%d %s" % (n, german().good(k)) for n, k in zip(v, c["order"], strict=True)
        )

    rows = [
        [
            "building type (code)",
            esc("%s = %s" % (rec["code"]["building_type_name"], rec["code"]["building_type"])),
        ],
        [
            "AIV number, build-menu mapper",
            esc("%s, %s" % (rec["code"]["aiv_number"] if rec["code"]["aiv_number"] is not None else "-", rec["code"]["menu_mapper"])),
        ],
        [
            "size",
            esc(rec["code"]["size_tiles"] + " tiles")
            # the game's own size per button where it differs (apple farm: 11 in the code, 10 in VillageStudio - checker 03.12.2026)
            + (esc(" (code: %dx%d)" % (rec["code"]["size_code"], rec["code"]["size_code"]))
               if rec["code"].get("size_code") and "%dx%d" % (rec["code"]["size_code"], rec["code"]["size_code"]) != rec["code"]["size_tiles"]
               else "")
            + ("<br>" + ui(*SIZE_NOTES[rec["code"]["building_type_name"]]) if rec["code"].get("building_type_name") in SIZE_NOTES else "")
            + src(rec["code"].get("size_source") or "VillageStudio/lib/gebaeude.json (own project table, AIV number and size)"),
        ],
        [
            "cost",
            mv(
                cost_text(c["game"]),
                cost_text(c["liga"]) if c["liga"] else None,
                "",
                cost_text_de(c["game"]),
                cost_text_de(c["liga"]) if c["liga"] else None,
            )
            + src(c["source"]),
        ],
        ["health", mv(h["game"], h["liga"]) + src(h["source"])],
    ]
    rows += property_rows(rec, c, cost_text, cost_text_de)
    rows += [
        [
            "population provided",
            esc(rec["population_provided"]["game"]) + src(rec["population_provided"]["source"]),
        ],
        [
            "workers employed",
            esc(rec["employees"]["game"]) + src(rec["employees"]["source"]),
        ],
        [
            "worker",
            goto
            + ui(
                "no worker (DAT_WorkerTypeForBuildingType = 0)"
                if not w["unit_type"]
                else "%s (unit type %s, %s hit points)"
                % (
                    ", ".join(w["names"]) or ("same worker" if goto else "worker not researched yet"),
                    w["unit_type"],
                    w["unit_hp_game"],
                ),
                # German from the game names of the workers (cr.tex), never translated by us
                "kein Arbeiter (DAT_WorkerTypeForBuildingType = 0)"
                if not w["unit_type"]
                else "%s (Einheitentyp %s, %s Lebenspunkte)"
                % (
                    ", ".join(german().workers.get(n) or german().text(n) or n for n in w["names"])
                    or ("derselbe Arbeiter" if goto else "Arbeiter noch nicht erforscht"),
                    w["unit_type"],
                    w["unit_hp_game"],
                ),
            )
            + "<br>extra values of the balance: "
            + mv("none", liga_values(w["unit_liga"]) if w["unit_liga"] else None, "", "keine")
            + src(w["source"]),
        ],
        # where the entrance is and how it moves (Daniel 02.12.2026 08:27) - one rule for all buildings, explained once
        [
            "entrance",
            "<a href='#entrances'>%s</a>"
            % ui("a tile of the ring around the building; moves on along the ring when that tile is blocked - see building entrances"),
        ],
    ]
    for g in rec["goods"]:
        rows.append(["goods: " + esc(g["good"]), esc("%s - %s" % (g["rt"], g["role"]))])
    # production at a glance - what goes in and out, how long (review 01.12.2026 for people and an AI)
    prod = ""
    if rec.get("production") or rec.get("liga_delivery"):
        prod_rows = [[esc(p["what"]), esc(p["value"]) + src(p["source"])] for p in rec.get("production", [])]
        # the Liga's own goods per trip, shown by the page-wide balance switch (checker 02.12.2026: only the base game was shown)
        for d in rec.get("liga_delivery", []):
            bonus = {
                None: ("bonus rule as in the base game (rows above)", "Zuschlag wie im Grundspiel (Zeilen darüber)"),
                True: ("+50 bonus outside GM_SOLITARY", "+50 Zuschlag außerhalb GM_SOLITARY"),
                False: ("no +50 bonus in any game mode", "kein +50 Zuschlag in keinem Spielmodus"),
            }[d["skirmishBonus"]]
            base = d["baseDelivery"]
            liga_en = "Team-Liga: %s%s" % ("base %d, " % base if base is not None else "", bonus[0])
            liga_de = "Team-Liga: %s%s" % ("Grundmenge %d, " % base if base is not None else "", bonus[1])
            prod_rows.append(
                [
                    ui("goods per trip (%s) with the balance switch" % d["resource"], "Waren je Gang (%s) mit dem Balance-Umschalter" % d["resource"]),
                    mv("base game: as in the rows above", liga_en, game_de="Grundspiel: wie in den Zeilen darüber", liga_de=liga_de)
                    + src(
                        "rebalancer 1.1.3 writes liga_ai.json resources.%s into %s at runtime (ucp/modules/rebalancer-1.1.3.zip init.lua:122-142, "
                        "455-474, 878-915; data/research/shc_wiki/liga_delivery_map.json)" % (d["resource"], d["function"])
                    ),
                ]
            )
        prod = "<h4 id='%s-prod'>%s</h4>%s" % (bid, ui("Production at a glance"), rtable(["what", "value"], prod_rows))
    # extra blocks of a building (marketplace: the market prices of all goods, from goods.json)
    for blk in rec.get("blocks", []):
        if blk == "prices":
            gd = json.load(
                io.open(
                    os.path.join("data", "research", "shc_wiki", "goods.json"), encoding="utf-8"
                )
            )
            prod += "<h4 id='%s-prices'>%s</h4>%s%s" % (
                bid,
                ui("Market prices (switch: Balance above)"),
                rtable(
                    ["good", "buy (5 pieces)", "sell (5 pieces)"],
                    [
                        [
                            ui(g["name_en"], g["name_de"]),
                            mv(g["buy_game"], g["buy_liga"]),
                            mv(g["sell_game"], g["sell_liga"])
                            if g["sell_game"] is not None
                            else "-",
                        ]
                        for g in gd["goods"]
                    ],
                ),
                src(gd["_source"]),
            )
    if "fear_factor" in rec.get("blocks", []):
        prod += fear_block(rec, bid)
    prod += storage_block(rec, bid)
    prod += recruit_block(rec, bid)
    open_box = help_box(rec)
    # what is not known or not in the game - its own box instead of a wall of text in the table
    open_box += (
        "<div class='openbox'><b>%s</b><p>%s</p></div>" % (ui("Notes from the code", "Aus dem Code"), esc(rec["note"]))
        if rec.get("note")
        else ""
    )
    return "<h3 id='%s'>%s</h3><div class='dirs bld'>%s</div>%s%s%s" % (
        bid,
        heading("Building", rec["name"]),
        figs,
        prod,
        rtable(["what", "value (switch: Balance above)"], rows),
        open_box,
    )


def liga_values(d):
    """Balance values as 'name: key value, ...' instead of raw JSON (review 01.12.2026)."""

    def flat(v):
        if isinstance(v, dict):
            return ", ".join("%s %s" % (k, flat(x)) for k, x in v.items())
        return str(v)

    return "; ".join("%s: %s" % (k, flat(v)) for k, v in d.items())


# ring tile tables per building edge length (setupBuildingEntrancesOffset @ 0040ba10, decompiled_entrance.c:78-162): size -> field
RING_FIELDS = {1: "field193_0x8da8", 2: "field198_0x8dcc", 3: "field199_0x8e0c", 4: "field200_0x8e6c", 5: "field201_0x8eec",
               6: "field202_0x8f8c", 7: "field203_0x904c", 8: "field204_0x912c", 9: "field205_0x922c", 10: "field206_0x934c",
               11: "field207_0x948c", 12: "field208_0x95ec", 13: "field209_0x976c"}


def ring_tiles(size):
    """The ring around a size x size building in the game's search order: (dx, dy) from the building corner; 4 x size tiles
    (DAT_BuildingAccessibleTilesCount, data_dump.txt:194). The jump table after the table read only shifts by the 4th argument,
    which is 0 in the entrance search (bytes at 0x0040bb7e-0x0040bbab, read 02.12.2026)."""
    name = RING_FIELDS.get(size)
    if not name:
        return []
    for line in io.open(os.path.join(ORT, "data_dump.txt"), encoding="utf-8"):
        if ".%s @" % name in line:
            v = [int(x) for x in line.split(" : ", 1)[1].split()]
            return [(v[i], v[i + 1]) for i in range(0, 2 * 4 * size, 2)]
    return []


# what the two sizes mean where VillageStudio and the code differ (Daniel 03.12.2026 18:07: "fixe auch alle nebenfunde")
SIZE_NOTES = {
    "BT_APPLEFARM": (
        "placeApplefarm @ 00515740 marks 10 x 10 tiles as farmland (markBuildingFootprintFlag(x, y, 10), line 24) and builds the "
        "house itself as 3 x 3 (setupBuildingData with size 3, line 22). The build command's size differs: in the base game "
        "getBuildingSizeForCommandBuildingType @ 004fa550 gives 11 x 11 (case byte 08 at 0x4fa630 of the exe file, taken by "
        "MenuItemActionHandler_InGameMenu_TriggerPlaceBuildingCommand @ 004451c0 lines 38-40) - one tile more than the farmland. "
        "In the Team-Liga the ucp2-legacy patch fix_apple_orchard_build_size (ucp-config.yml lines 177-180, loaded per ucp3.log "
        "30.11.2026) writes case byte 0A there, which gives 10 x 10 - the size VillageStudio lists.",
        "placeApplefarm @ 00515740 markiert 10 x 10 Felder als Ackerland (markBuildingFootprintFlag(x, y, 10), Zeile 24) und baut "
        "das Haus selbst 3 x 3 (setupBuildingData mit Größe 3, Zeile 22). Die Größe des Bau-Befehls weicht ab: Im Grundspiel gibt "
        "getBuildingSizeForCommandBuildingType @ 004fa550 11 x 11 (Fallbyte 08 bei 0x4fa630 der exe-Datei, genommen von "
        "MenuItemActionHandler_InGameMenu_TriggerPlaceBuildingCommand @ 004451c0 Zeilen 38-40) - ein Feld mehr als das Ackerland. "
        "In der Team-Liga schreibt der ucp2-legacy-Patch fix_apple_orchard_build_size (ucp-config.yml Zeilen 177-180, laut "
        "ucp3.log am 30.11.2026 geladen) dort Fallbyte 0A, das ergibt 10 x 10 - die Größe, die VillageStudio führt."),
}

# buildings whose entrance tile no unit uses -> their update function (exe table BuildingDefinedData + 0x34, read 03.12.2026)
NO_ENTRANCE = {"BT_KILLINGPIT": "UpdateKillingPit @ 0041e650", "BT_PITCHDITCH": "DoNothing @ 00469f10",
               "BT_DRAWBRIDGE": "UpdateDrawBridge @ 00417b90", "BT_CESSPIT": "UpdateBadBuildingCessPitOrDancingBearUnk @ 00418f70"}


def corner_ring_tiles(size):
    """Second search round: the same ring WITH its 4 corners, 4 x size + 4 tiles (setupNextCandidateLocationComputeOffsets2
    @ 0040bc40, tables field179_0x7e8c ... field191_0x89cc, one per size; lengths DAT_BuildingAccessibleTilesCountForOneLarger,
    data_dump.txt:180). The game only gets here when no edge tile fits (decompiled_entrance.c:260-301). Daniel 03.12.2026:
    "man kann was abgeben z.B: in einerm kornepsicher oder waffenkammer selbst wenn nur die ecken frei sind"."""
    if not 1 <= size <= 13:
        return []
    prefix = ".field%d_0x" % (178 + size)
    for line in io.open(os.path.join(ORT, "data_dump.txt"), encoding="utf-8"):
        if prefix in line and "XYPair" in line:
            v = [int(x) for x in line.split(" : ", 1)[1].split()]
            return [(v[i], v[i + 1]) for i in range(0, 2 * (4 * size + 4), 2)]
    return []


def entrance_view(rec):
    """Iso sketch of the building and its ring: 1 = entrance without rotation, 2, 3 ... = the next tiles the game tries when the
    tile before is blocked (Daniel 02.12.2026 19:13: "wo der eingang ist und in welcher reihenfolge wenn dieser nicht
    zugaenglich ist")."""
    # Daniel 03.12.2026 17:52 / 18:07: the entrance view only where the entrance is used. Every building gets an entrance tile when
    # placed (setupBuildingData export 00420d20 line 170), but for these no unit walks there (checked 03.12.2026: their update
    # functions in the exe's table at 0x5b79a8 do not call addBuildingInRegistry, so no AI attack picks them, and they have no
    # workers; only the fire watch walks to burning buildings - not checked whether these burn); keeps use a fixed point instead
    bt_name = rec["code"].get("building_type_name")
    if bt_name in NO_ENTRANCE:
        return "<p>%s</p>" % ui(
            "No entrance view: the game computes an entrance tile when placing it (setupBuildingData @ 00420d20, line 170), but "
            "normally no unit walks there - its update function %s does not put it on the AI attack list (addBuildingInRegistry) "
            "and no worker belongs to it. Only the fire watch walks to the entrance of a burning building (UpdateFireWatch @ "
            "00543340, lines 156-165); whether this one can burn was not checked." % NO_ENTRANCE[bt_name],
            "Keine Eingangs-Ansicht: Das Spiel rechnet beim Setzen ein Eingangsfeld aus (setupBuildingData @ 00420d20, Zeile 170), "
            "aber normalerweise geht keine Einheit dorthin - seine Update-Funktion %s setzt es nicht auf die Angriffsliste der "
            "KI (addBuildingInRegistry), und kein Arbeiter gehört dazu. Nur die Feuerwache geht zum Eingang eines brennenden "
            "Gebäudes (UpdateFireWatch @ 00543340, Zeilen 156-165); ob dieses brennen kann, ist nicht geprüft." % NO_ENTRANCE[bt_name])
    if bt_name in ("BT_MANORHOUSE", "BT_STONEKEEP", "BT_STRONGHOLD"):
        return "<p>%s</p>" % ui(
            "No ring entrance view: for the keep the game takes a fixed entry point instead - building corner + (3, 7) without "
            "rotation, + (3, -1), (-1, 3) or (7, 3) for orientation 4, 2 or 6 "
            "(computeBuildingCategoryEntryPointAndDestroyEarlierBuilding @ 00456fd0, lines 25-43); the keep itself is not on the "
            "AI attack list (its update function does not call addBuildingInRegistry).",
            "Keine Ring-Eingangs-Ansicht: Beim Bergfried nimmt das Spiel stattdessen einen festen Eintrittspunkt - Gebäudeecke + "
            "(3, 7) ohne Drehung, + (3, -1), (-1, 3) oder (7, 3) bei Ausrichtung 4, 2 oder 6 "
            "(computeBuildingCategoryEntryPointAndDestroyEarlierBuilding @ 00456fd0, Zeilen 25-43); der Bergfried selbst steht "
            "nicht auf der Angriffsliste der KI (seine Update-Funktion ruft addBuildingInRegistry nicht auf).")
    m = re.match(r"(\d+)x(\d+)", rec["code"].get("size_tiles") or "")
    if not m or m.group(1) != m.group(2):
        return ""
    n = int(m.group(1))
    ring = ring_tiles(n)
    if not ring:
        return ""
    # start tile: (rotation + 4) / 2 * size, no rotation (15) -> 2 * size; ox tether always 9 (decompiled_entrance.c:2-44)
    start = 9 if rec["code"]["building_type_name"] == "BT_OXTETHER" else 2 * n
    order = {ring[(start + k) % len(ring)]: k + 1 for k in range(len(ring))}
    # tile width: readable numbers for small huts (48 px), the 13 x 13 cathedral still fits in about 360 px
    w = max(18, min(48, 360 // (n + 2)))
    h = w // 2

    def poly(x, y):
        cx, cy = (x - y) * w / 2, (x + y) * h / 2
        return "%.1f,%.1f %.1f,%.1f %.1f,%.1f %.1f,%.1f" % (cx, cy - h / 2, cx + w / 2, cy, cx, cy + h / 2, cx - w / 2, cy)

    parts = []
    for x in range(n):
        for y in range(n):
            parts.append("<polygon points='%s' fill='#b9b0a0' stroke='#8a8070' stroke-width='0.5'/>" % poly(x, y))
    # round 2 walks the ring with corners from the same start index (decompiled_entrance.c:260-264: buildingID keeps the start);
    # the corners get their place in that walk, counted on after the edge tiles of round 1
    big = corner_ring_tiles(n)
    # tiles only round 2 has: the 4 corners, for 7 x 7 also the two edge tiles round 1's table misses (see below)
    corners = set(big) - set(ring)
    start2 = start % len(ring)  # entranceAttemptTileIndex % ring length (decompiled_entrance.c:212-213): ox tether 9 -> 1
    for i, t in enumerate(big):
        if t in corners:
            order[t] = len(ring) + (i - start2) % len(big) + 1
    # the game's 7 x 7 edge table (field203_0x904c, same bytes in the Team-Liga exe at 0x5c09c0) ends with (1,0), (1,-1), (1,-2)
    # instead of (0,-1), (1,-1), (2,-1): (1,0) lies on the building itself and fails once its tiles are marked, (1,-2) is two tiles out
    inside = {t for t in ring if 0 <= t[0] < n and 0 <= t[1] < n}
    far = {t for t in ring if min(t) < -1 or max(t) > n}
    for (x, y), k in order.items():
        corner = (x, y) in corners
        fill = "#3a9a3a" if k == 1 else ("#d04040" if (x, y) in inside else ("#f0a050" if corner else (
            "#e8d48a" if k <= 4 else "#f4f0e6")))
        parts.append("<polygon points='%s' fill='%s' stroke='#777' stroke-width='0.5'/>" % (poly(x, y), fill))
        cx, cy = (x - y) * w / 2, (x + y) * h / 2
        parts.append(
            "<text x='%.1f' y='%.1f' font-size='%d' text-anchor='middle' dominant-baseline='central'%s>%d</text>"
            % (cx, cy, max(6, h - 3), " fill='#fff' font-weight='bold'" if k == 1 else "", k)
        )
    minx, maxx = (-1 - n) * w / 2 - w / 2, (n + 1) * w / 2 + w / 2
    miny, maxy = -2 * h, (2 * n) * h / 2 + h
    svg = "<svg class='entr' viewBox='%.0f %.0f %.0f %.0f' width='%.0f'>%s</svg>" % (
        minx, miny, maxx - minx, maxy - miny, maxx - minx, "".join(parts))
    odd = ""
    missed = {t for t in corners if t not in {(-1, -1), (n, -1), (n, n), (-1, n)}}

    def nums(tiles):
        return ", ".join(str(order[t]) for t in sorted(tiles))

    if inside or far:
        odd = "<br>" + ui(
            "The game's own table for %d x %d buildings is faulty (field203_0x904c, the same bytes in the Team-Liga exe at "
            "0x5c09c0): it ends with (1,0), (1,-1), (1,-2) instead of (0,-1), (1,-1), (2,-1). Tile %s (red) lies on the building "
            "itself and fails in every search after placing (keep tiles carry the blocking bit 0x400 or 0x10000000 of the check mask 0x50501481, "
            "gatehouse tiles lie 90 height steps up, only 16 are allowed; decompiled_place.c:90, 143, 631-636; only the search during placing runs before these tiles are marked, setupBuildingData "
            "line 170); tile %s lies two "
            "tiles out and can become the entrance; the edge tiles (0,-1) and (2,-1) are missing in round 1 and only come in round 2 "
            "(orange %s)." % (n, n, nums(inside), nums(far), nums(missed)),
            "Die Tabelle des Spiels für %d x %d-Gebäude ist fehlerhaft (field203_0x904c, dieselben Bytes in der Team-Liga-exe "
            "bei 0x5c09c0): Sie endet mit (1,0), (1,-1), (1,-2) statt (0,-1), (1,-1), (2,-1). Feld %s (rot) liegt auf dem "
            "Gebäude selbst und fällt bei jeder Suche nach dem Setzen durch (Bergfried-Felder tragen das Sperrbit 0x400 oder 0x10000000 der Prüfmaske "
            "0x50501481, Torhaus-Felder liegen 90 Höhenstufen höher, erlaubt sind 16; decompiled_place.c:90, 143, 631-636; nur die Suche beim Setzen läuft, bevor diese Felder markiert sind, "
            "setupBuildingData Zeile 170); Feld %s liegt zwei Felder weit draußen und kann Eingang werden; die Kantenfelder (0,-1) und (2,-1) fehlen in Runde 1 "
            "und kommen erst in Runde 2 (orange %s)." % (n, n, nums(inside), nums(far), nums(missed)),
        )
    return "<figure>%s<figcaption><a href='#entrances'>%s</a>%s</figcaption></figure>" % (
        svg,
        ui("entrance view: 1 = entrance (green), 2, 3 ... = next tile when the one before is blocked; corners (orange) only in a "
           "second round when no edge tile fits; that round walks the ring again with its corners, their numbers count on after the edge "
           "tiles; worker N takes the Nth free tile"),
        odd,
    )


_RECRUIT = {}
# needs (units.json origin words) -> RT of the good, names then come from cr.tex through goods.json (checker 06.12.2026: no own words)
NEED_RT = {"bow": 17, "crossbow": 18, "spear": 19, "pike": 20, "mace": 21, "sword": 22, "leather armour": 23, "metal armour": 24}
COST_RT = (2, 4, 6, 7, 15)  # source: DAT_BUILDING_COST order wood, stone, iron, pitch, gold = RT 2, 4, 6, 7, 15 (goods.json)


def recruit_block(rec, bid):
    """Which units this building gives and what they cost (recruit_tables.json, tools/research/recruit_tables.py; plan step 3,
    Daniel 06.12.2026 17:12 and his wish of 03.12.2026 18:49 "welche einheiten aus welchen gebäude rekrutiert werden können.
    deren vanilla preis"). Rewritten after the checker: one part per way of getting the unit, siege engines with crew and Liga cost."""
    if not _RECRUIT:
        p = os.path.join("data", "research", "shc_wiki", "recruit_tables.json")
        _RECRUIT.update(json.load(io.open(p, encoding="utf-8")) if os.path.exists(p) else {"pages": {}})
    liga_same = ui("Team-Liga: these functions do not differ in the running Liga game (code_abgleich.json, 03.11.2026).",
                   "Team-Liga: diese Funktionen weichen im laufenden Liga-Spiel nicht ab (code_abgleich.json, 03.11.2026).")
    if rec["name"] == "Stables" and _RECRUIT.get("stables"):
        s = _RECRUIT["stables"]
        liga = liga_same if not s["liga_changed"] else esc("Team-Liga differs: " + ", ".join(s["liga_changed"]))
        return "<h4 id='%s-units'>%s</h4><p>%s</p><p>%s</p>%s" % (
            bid, ui("Horses for knights", "Pferde für Ritter"), ui(
                "A stable grows one horse every %d calls of UpdateStables, up to %d. A knight recruited at the barracks needs a free "
                "horse (without one: no knight) and keeps it while he lives - so at most %d living knights per stable. When the "
                "knight dies the horse goes too and the stable grows a new one." % (s["calls_per_horse"], s["max_horses"], s["max_horses"]),
                "Ein Stall bekommt alle %d Aufrufe von UpdateStables ein Pferd, bis %d. Ein Ritter, der an den Unterkünften rekrutiert "
                "wird, braucht ein freies Pferd (ohne: kein Ritter) und behält es, solange er lebt - also höchstens %d lebende Ritter je "
                "Stall. Stirbt der Ritter, geht das Pferd mit, und der Stall bekommt ein neues." % (
                    s["calls_per_horse"], s["max_horses"], s["max_horses"])), liga, src(s["source"]))
    rows_in = _RECRUIT["pages"].get(rec["name"])
    if not rows_in:
        return ""
    goods = {g["rt"]: g for g in json.load(io.open(os.path.join("data", "research", "shc_wiki", "goods.json"),
                                                   encoding="utf-8"))["goods"]}

    def cost_parts(v):
        parts = [(n, goods[rt]) for n, rt in zip(v, COST_RT) if n]
        return (", ".join("%d %s" % (n, g["name_en"]) for n, g in parts) or "free",
                ", ".join("%d %s" % (n, g["name_de"]) for n, g in parts) or "kostenlos")

    def name_cell(u):
        label = (ui("no game text", "kein Spieltext") if u["name_source"] == "no game text found"
                 else ui(u["name"]["en"], u["name"]["de"]))
        return label + "<br><code>%s = %d</code>" % (esc(u["code"]), u["type"])

    out = "<h4 id='%s-units'>%s</h4>" % (bid, ui("Who comes from here", "Wer hier entsteht"))
    sections = []
    for u in rows_in:
        if u["section"] not in sections:
            sections.append(u["section"])
    for sec in sections:
        rows = []
        for u in [x for x in rows_in if x["section"] == sec]:
            pic = "<img src='%s/%s' alt=''>" % (UI, esc(u["picture"])) if u["picture"] else ""
            if "cost" in u:
                g_en, g_de = cost_parts(u["cost"])
                l_en, l_de = cost_parts(u["cost_liga"]) if u.get("cost_liga") else (None, None)
                cost = mv(g_en, l_en, "", g_de, l_de)
                rows.append([pic, name_cell(u), cost + src(u["source"] + "; name: " + u["name_source"]), esc(str(u["crew"]))])
            elif u["gold"] is not None:
                cost = mv("%d gold" % u["gold"], "%d gold" % u["gold_liga"] if u["gold_liga"] is not None else None, "",
                          "%d Gold" % u["gold"], "%d Gold" % u["gold_liga"] if u["gold_liga"] is not None else None)
                if u["needs"]:
                    en = [goods[NEED_RT[n]]["name_en"] if n in NEED_RT else ("Horse" if n == "horse" else n) for n in u["needs"]]
                    de = [goods[NEED_RT[n]]["name_de"] if n in NEED_RT else (german().game(88, 43) if n == "horse" else n)
                          for n in u["needs"]]
                    cost += "<br>" + ui("plus 1 each: " + ", ".join(en), "dazu je 1: " + ", ".join(de))
                rows.append([pic, name_cell(u), cost + src(u["source"] + "; name: " + u["name_source"])])
            else:
                count = u.get("count")
                rows.append([pic, name_cell(u), ui("%s per cage, paid with the cage" % count, "%s je Zwinger, bezahlt mit dem Zwinger" % count)
                             + src(u["source"] + "; name: " + u["name_source"])])
        how = _RECRUIT["how"].get(sec, ["", ""])
        head = (["picture", "unit (game name, code)", "cost (switch: Balance above)", "crew (engineers)"] if rows and len(rows[0]) == 4
                else ["picture", "unit (game name, code)", "price (switch: Balance above)"])
        out += "<p>%s</p>%s" % (ui(how[0], how[1]), rtable(head, rows))
    return out


def code_only_html(co):
    """Building types of the code without a section of their own (code_only_types.json; plan step 4, Daniel 06.12.2026 17:26).
    Only what code and game files say - no guess what an 'UNKNOWN' type is."""
    goods = {g["rt"]: g for g in json.load(io.open(os.path.join("data", "research", "shc_wiki", "goods.json"),
                                                   encoding="utf-8"))["goods"]}
    rows = []
    for t in co["types"]:
        if t.get("at_guild"):
            cost = "<a href='#engineer_s_guild-building-units'>%s</a>" % ui("see Engineer's guild (with Liga cost)",
                                                                            "siehe Baumeistergilde (mit Liga-Kosten)")
        elif t["cost"] and any(t["cost"]):
            parts = [(n, goods[rt]) for n, rt in zip(t["cost"], COST_RT) if n]
            cost = ui(", ".join("%d %s" % (n, g["name_en"]) for n, g in parts), ", ".join("%d %s" % (n, g["name_de"]) for n, g in parts))
        else:
            cost = "0"
        if t["shown_as_part_of"]:
            where = ui("built along with: " + ", ".join(t["shown_as_part_of"]),
                       "wird mitgebaut bei: " + ", ".join(german().names.get(n, n) for n in t["shown_as_part_of"]))
        else:
            where = ""
        if t["help_title"]:
            title = ui(t["help_title"]["en"], t["help_title"]["de"]) + src(t["help_source"])
        elif t.get("help_section"):
            title = ui("named: %s - not in the help file" % t["help_section"], "genannt: %s - nicht in der Hilfedatei" % t["help_section"])
        else:
            title = ui("none in the help table", "keiner in der Hilfe-Tabelle")
        used = ("<details><summary>%s</summary><code>%s</code></details>" % (
            ui("%d functions" % len(t["used_by"]), "%d Funktionen" % len(t["used_by"])), "<br>".join(esc(u) for u in t["used_by"]))
            if t["used_by"] else ui("no name of the type in the export", "kein Name des Typs im Export"))
        names = "<code>%s = %d</code>" % (esc(t["code_main"] or t["code_other"]), t["bt"])
        if t["code_main"] and t["code_other"] and t["code_main"] != t["code_other"]:
            names += "<br>%s <code>%s</code>" % (ui("second type list:", "zweite Typenliste:"), esc(t["code_other"]))
        if t.get("from_commands"):
            names += "<br>%s <code>%s</code>" % (ui("made from:", "entsteht aus:"), esc(", ".join(t["from_commands"])))
        rows.append([names, title, esc(str(t["hp"])), cost, where, used])
    return "<h3 id='code-only-types'>%s</h3><p>%s</p>%s%s" % (
        ui("Building types only in the code", "Gebäudetypen nur im Code"),
        ui("Every building type of the code that has no section of its own on this page. Only what the code and the game files "
           "say: the game's help section (if its help table names one; several types share the help of another building), health, cost "
           "(base game), the build-menu commands that turn into the type, the functions that name it. The two type lists of the "
           "decompiler disagree at several numbers - where they do, both names are shown; at 82 and 83 the first list has them "
           "swapped (convertBuildingTypeToCommandBuildingType @ 00409930 makes 82 the siege tower).",
           "Jeder Gebäudetyp des Codes, der auf dieser Seite keinen eigenen Abschnitt hat. Nur, was Code und Spieldateien sagen: der "
           "Hilfe-Abschnitt des Spiels (wenn seine Hilfe-Tabelle einen nennt; mehrere Typen teilen die Hilfe eines anderen Gebäudes), "
           "Gesundheit, Kosten (Grundspiel), die Baumenü-Befehle, die zu dem Typ werden, die Funktionen, die ihn nennen. Die beiden "
           "Typenlisten des Decompilers widersprechen sich bei mehreren Nummern - dort stehen beide Namen; bei 82 und 83 hat die erste "
           "Liste sie vertauscht (convertBuildingTypeToCommandBuildingType @ 00409930 macht 82 zum Belagerungsturm)."),
        rtable(["type (code)", "help section title of the game", "health", "cost (base game)", "part of", "named by"], rows),
        src(co["_about"]))


_HELP = {}


def help_box(rec):
    """The game's own help text of the building (help_texts.py: DAT_BuildingHelpArray -> help/crusader_help.hlp), English and
    German from the game files (plan step 2, 'game text')."""
    if not _HELP:
        p = os.path.join("data", "research", "shc_wiki", "help_texts.json")
        _HELP.update(json.load(io.open(p, encoding="utf-8")) if os.path.exists(p) else {"buildings": {}})
    h = _HELP["buildings"].get(str(rec["code"]["building_type"]))
    if not h:
        return ""
    if not h.get("en"):
        return "<p class='src'>%s%s</p>" % (ui("The game has no help text for this building.", "Das Spiel hat für dieses Gebäude keinen "
                                                "Hilfetext."), src(h["source"]))
    en, de = h["en"][1:], h["de"][1:]  # the first paragraph is the title
    if len(en) == len(de):
        body = "".join("<p>%s</p>" % ui(a, b) for a, b in zip(en, de))
    else:
        body = "<p>%s</p>" % ui(" ".join(en), " ".join(de))
    return "<details class='helpbox'><summary>%s</summary>%s%s</details>" % (
        ui("Help text of the game: " + h["en"][0], "Hilfetext des Spiels: " + (h["de"][0] if h["de"] else h["en"][0])),
        body, src(h["source"]))


_PROPS = {}


def property_rows(rec, c, cost_text, cost_text_de):
    """Placement, height, rubble, enemy-building flag and demolish refund from building_properties.json
    (tools/research/building_properties.py; plan step 2, Daniel 06.12.2026 16:52)."""
    if not _PROPS:
        p = os.path.join("data", "research", "shc_wiki", "building_properties.json")
        _PROPS.update(json.load(io.open(p, encoding="utf-8")) if os.path.exists(p) else {"buildings": {}})
    b = _PROPS["buildings"].get(rec["name"])
    if not b:
        return []
    # the unit-order handler 004348d0 differs in the Liga game, but only in 33 'MOV reg, number' constants - it belongs to the
    # 'units on it' row only, not to placement / height / rubble / refund
    # ClickDestroyBuilding 00481f40 differs too (UCP fix) - that sentence goes to the demolish row only (checker 06.12.2026)
    general = [f for f in _PROPS["liga_changed_functions"] if not f.startswith(("004348d0", "00536780", "00481f40", "004cb810"))]
    demolish_liga = any(f.startswith("00481f40") for f in _PROPS["liga_changed_functions"])
    btn = rec["code"]["building_type_name"]
    liga = (ui("Team-Liga: these functions do not differ in the running Liga game (code_abgleich.json, 03.11.2026).",
               "Team-Liga: diese Funktionen weichen im laufenden Liga-Spiel nicht ab (code_abgleich.json, 03.11.2026).")
            if not general else esc("Team-Liga differs: %s" % ", ".join(general)))
    lim = b["height_limit"]
    hl_en = "ground height at most %d" % lim if lim >= 0 else "ground height at least %d" % -lim
    hl_de = "Bodenhöhe höchstens %d" % lim if lim >= 0 else "Bodenhöhe mindestens %d" % -lim

    def yn(v, en_yes, en_no, de_yes, de_no):
        return (en_yes, de_yes) if v else (en_no, de_no)

    marsh = yn(b["on_marsh"], "on marsh: yes", "on marsh: no", "auf Sumpf: ja", "auf Sumpf: nein")
    moat = yn(b["on_dug_moat"], "on a dug moat: yes", "on a dug moat: no", "auf ausgehobenem Graben: ja", "auf ausgehobenem Graben: nein")
    rock = yn(b["on_rock_ai_only"], "on rock: only AI players, and not in game mode GM_SOLITARY", "on rock: no",
              "auf Fels: nur KI-Spieler, und nicht im Spielmodus GM_SOLITARY", "auf Fels: nein")
    # what is left after destruction - per kind (checker 06.12.2026: towers become a ruin building, oil smelter with pitch burns,
    # the AI demolishes without the no-rubble switch)
    if btn.startswith("BT_TOWER"):
        after = ("destroyed by damage: becomes a tower ruin - a building of its own (M_MAPPER_%s_DESTROYED), no ground rubble" % btn[3:],
                 "durch Schaden zerstört: wird zur Turmruine - einem eigenen Gebäude (M_MAPPER_%s_DESTROYED), kein Boden-Schutt" % btn[3:])
        after_src = "processDamageToBuilding @ 00516b80 lines 331-385"
    elif btn == "BT_OILSMELTER":
        after = ("destroyed by damage while it holds pitch: removed without rubble and sets fire (strength 3, from 5 pitch on 5 and a "
                 "burst); without pitch: rubble picture on the ground", "durch Schaden zerstört, während es Pech hat: ohne Schutt "
                 "entfernt und setzt Feuer (Stärke 3, ab 5 Pech 5 und eine Stichflamme); ohne Pech: Schutt-Bodenbild")
        after_src = "processDamageToBuilding @ 00516b80 lines 244-268"
    elif b["rubble"]:
        after = ("destroyed by damage, or its player is out: rubble picture on the ground (gm/tile_ruins.gm1)",
                 "durch Schaden zerstört oder sein Spieler ist raus: Schutt-Bodenbild (gm/tile_ruins.gm1)")
        after_src = "DAT_BuildingShowRubbleWhenDestroyed[%d]; processDamageToBuilding @ 00516b80, destroyBuildings @ 0041a860" % b["bt"]
    else:
        after = ("destroyed by damage: no rubble, the ground is cleared", "durch Schaden zerstört: kein Schutt, der Boden wird geräumt")
        after_src = "DAT_BuildingShowRubbleWhenDestroyed[%d]; processDamageToBuilding @ 00516b80" % b["bt"]
    after = (after[0] + "; demolished with the delete button: never rubble; demolished by the AI: always rubble marks",
             after[1] + "; mit dem Abriss-Knopf abgerissen: nie Schutt; von der KI abgerissen: immer Schutt-Marken")
    after_src += ("; delete button: ClickDestroyBuilding @ 00481f40 line 82 sets the no-rubble switch; AI: destroyHouse @ 004cb810 "
                  "(and 004cb890, 004cb940, 004d0280) call destroyBuilding @ 0041a7a0 without it; marks: "
                  "clearBuildingFootprintAndResetUnits @ 004fab70, drawn by updateGfxLayer @ 00509180; Team-Liga: destroyHouse skips one check "
                  "(0x004cb824 JNZ -> NOP) and destroyAnyBuildingInCategory is switched off (starts with RET) - the rubble way stays "
                  "(code_abgleich.json, 03.11.2026)")
    keep_names = [german().names.get(n, n) for n in ("Manor house", "Stone keep", "Stronghold")]
    place_en = "%s; highest minus lowest tile of the footprint at most %d; %s; %s; %s" % (
        hl_en, b["max_height_difference"], marsh[0], moat[0], rock[0])
    place_de = "%s; höchstes minus niedrigstes Feld der Grundfläche höchstens %d; %s; %s; %s" % (
        hl_de, b["max_height_difference"], marsh[1], moat[1], rock[1])
    half = _PROPS["refund_percent"]

    def back(v):
        return [n * half // 100 for n in v]

    return [
        [ui("where it may stand", "wo es stehen darf"), ui(place_en, place_de) + src(
            "DAT_BuildingPlacement_* [%d] (data_dump.txt), isBuildingPlacementAllowedAtTile @ 004f9a60; rock only for AI: "
            "checkBuildingCanBePlacedHere @ 005037b0 lines 71-75" % b["bt"])],
        [ui("height (code)", "Höhe (Code)"), ui(
            "%d (base value; getTotalHeightAt adds 20 for towers, returnSomeHeight adds 10 for towers and gatehouses)" % b["height"],
            "%d (Grundwert; getTotalHeightAt zählt bei Türmen 20 dazu, returnSomeHeight bei Türmen und Torhäusern 10)" % b["height"])
            + src("%s; getTotalHeightAt @ 004ffba0 lines 55-62, returnSomeHeight @ 004ff990" % b["height_from"])],
        [ui("after destruction", "nach der Zerstörung"), ui(*after) + src(after_src)],
        [ui("counts as enemy building", "zählt als Feindgebäude"), ui(*(
            ("yes - an opponent may not place certain things near it", "ja - ein Gegner darf bestimmte Dinge nicht nah daran setzen")
            if b["enemy_building"] else ("no", "nein"))) + src(
            "DAT_BuildingTypeOwnable[%d]; only reader: isOpponentBuildingInRange @ 004a9200" % b["bt"])],
        [ui("demolish gives back", "Abriss gibt zurück"), (
            ui("nothing through this way: a pitch ditch is removed by destroyPitchDitch (ClickDestroyBuilding @ 00481f40 lines 42-48)",
               "nichts auf diesem Weg: ein Pechgraben wird von destroyPitchDitch entfernt (ClickDestroyBuilding @ 00481f40 Zeilen 42-48)")
            if btn == "BT_PITCHDITCH" else
            ui("cannot be demolished: the delete tool refuses it (except in the editor and the 'Siege That' mode)",
               "kann nicht abgerissen werden: das Abriss-Werkzeug lehnt es ab (außer im Editor und im \"Sturmfrei\"-Modus)")
            + src("evaluateBuildingPlacementAtCursor @ 00504a30 lines 170-182")
            if btn in ("BT_MANORHOUSE", "BT_STONEKEEP", "BT_STRONGHOLD") else mv(
                cost_text(back(c["game"])), cost_text(back(c["liga"])) if c["liga"] else None, "",
                cost_text_de(back(c["game"])), cost_text_de(back(c["liga"])) if c["liga"] else None)
            + "<br>" + ui("A part that does not fit into the store any more is lost (only a sound plays).",
                          "Ein Teil, der nicht mehr ins Lager passt, verfällt (es kommt nur ein Ton).") + src(
                "%d %% of every cost part, rounded down: MenuItemActionHandler_BuildMenu_DeleteAction @ 004387d0 line 103, "
                "ClickDestroyBuilding @ 00481f40 lines 83-88 (only while field230_0x288 is 0 - its meaning not read), "
                "giveBackResourceForDestroyedBuilding @ 00421d70 (processResourceGain FALSE -> playSFXNoSpaceInTheStockPile)" % half))
            + "<br>" + liga + ("<br>" + ui(
                "Team-Liga: ClickDestroyBuilding has a UCP fix in the running game (o_fix_rapid_deletion_bug, jump at 0x0048201b).",
                "Team-Liga: ClickDestroyBuilding hat im laufenden Spiel einen UCP-Fix (o_fix_rapid_deletion_bug, Sprung an 0x0048201b).")
                if demolish_liga else "")],
    ] + order_rows(b, keep_names)


def order_rows(b, keep_names):
    """How many own units a human's mouse move order lets onto a tower or keep (Daniel 03.12.2026 17:48: "wie viele einheiten
    default auf ein gebäude kommen können ... auf türme, torhäuser, keeps oder mauern"); checker 06.12.2026: only the mouse order
    passes this check, some unit kinds are not counted, assassins alone are an exception."""
    if "order_places" not in b:
        return []
    src_ = src("isTowerTileOvercrowdedByCurrentPlayer @ 00536780 (counted kinds: lines 57-77), its only caller is the mouse handler "
               "004348d0 line 1231 (assassin exception lines 1275-1280); Team-Liga: 00536780 unchanged, the 33 differences of "
               "004348d0 lie at 0x0043571d-0x0043689c (code_abgleich.json, 03.11.2026)")
    head = ui("own units on it (move order)", "eigene Einheiten darauf (Bewegungsbefehl)")
    # stage F (06.12.2026, rewritten after the final checker): how units spread once they are up. A soldier that shares a tile
    # walks to an empty tile: on wall and gatehouse tiles (LogicLayer 0x100) over the connected walls and gatehouses, on tower and
    # keep tiles only within the same building and at most 25 steps (moveToFreeTileNearby @ 0054c610 lines 12-34)
    if b.get("bt") in (45, 46):  # source: building_properties.json bt of the two stone gatehouses
        spread = ui(" Once up there, a soldier that shares a tile with another unit walks to the nearest empty tile of the "
                    "connected walls and gatehouses; with none left they stay stacked - no limit per tile found "
                    "(moveToFreeTileNearby @ 0054c610 lines 12-34, called by 19 update functions; findFreeTileOnDefensiveStructure "
                    "@ 0049d0e0 lines 45-77).",
                    " Oben angekommen geht ein Soldat, der sich ein Feld mit einer anderen Einheit teilt, zum nächsten leeren Feld "
                    "der verbundenen Mauern und Torhäuser; ist keins mehr leer, bleiben sie gestapelt - eine Grenze je Feld habe ich "
                    "nicht gefunden (moveToFreeTileNearby @ 0054c610 Zeilen 12-34, aus 19 Update-Funktionen; "
                    "findFreeTileOnDefensiveStructure @ 0049d0e0 Zeilen 45-77).")
    else:
        spread = ui(" Once up there, a soldier that shares a tile with another unit walks to an empty tile of the same building, "
                    "at most 25 steps away; with none left they stay stacked - no limit per tile found (moveToFreeTileNearby @ "
                    "0054c610 lines 12-34, called by 19 update functions; findPathableTileWithoutUnitWithBuildingAtXY @ 0049ce40 "
                    "lines 54-69).",
                    " Oben angekommen geht ein Soldat, der sich ein Feld mit einer anderen Einheit teilt, zu einem leeren Feld "
                    "desselben Gebäudes, höchstens 25 Schritte weit; ist keins mehr leer, bleiben sie gestapelt - eine Grenze je Feld "
                    "habe ich nicht gefunden (moveToFreeTileNearby @ 0054c610 Zeilen 12-34, aus 19 Update-Funktionen; "
                    "findPathableTileWithoutUnitWithBuildingAtXY @ 0049ce40 Zeilen 54-69).")
    if b["order_places"] is None:
        return [[head, ui(
            "no limit in this check - it asks only the towers, %s and %s" % (keep_names[1], keep_names[2]),
            "keine Grenze in dieser Prüfung - sie fragt nur die Türme, %s und %s ab" % (keep_names[1], keep_names[2])) + spread + src_]]
    n = b["order_places"]
    return [[head, ui(
        "%d places (%s). Only for a human player's mouse order - AI orders do not pass this check. Full (%d own units on its "
        "tiles): the cursor refuses the order. At least half full (half rounded down): refused when more units are selected than "
        "twice the free places - not all kinds are counted (see the check's lines 57-77); Assassins (UT_A_ASSASSIN, game text 8/318) alone may still go when the "
        "target is reachable for them. Less than half full: this check does not limit the order (whether all then fit: not read)."
        % (n, b["order_places_from"], n),
        "%d Plätze (%s). Nur beim Mausbefehl eines Menschen - KI-Befehle laufen nicht durch diese Prüfung. Voll (%d eigene "
        "Einheiten auf seinen Feldern): der Mauszeiger lehnt den Befehl ab. Mindestens halb voll (Hälfte abgerundet): abgelehnt, "
        "wenn mehr Einheiten ausgewählt sind als doppelt so viele wie freie Plätze - nicht alle Arten werden mitgezählt (siehe "
        "Zeilen 57-77 der Prüfung); Meuchelmörder (UT_A_ASSASSIN, Spieltext 8/318) allein dürfen trotzdem hin, wenn das Ziel für sie erreichbar ist. Weniger als halb "
        "voll: diese Prüfung begrenzt den Befehl nicht (ob dann alle Platz finden: nicht gelesen)." % (
            n, b["order_places_from"].replace("fixed", "fest").replace("for", "für").replace("tiles", "Felder"), n)) + spread + src_]]


def castle_part_html(p, bid):
    """One castle button that is not a building (wall, stairs, moat, brazier, heads, flag) from castle_parts.json
    (tools/research/castle_parts.py, Daniel 06.12.2026 16:15: plan step 1)."""
    figs = ""
    if p["button"]:
        figs = (
            "<figure><img src='%s/%s' alt='menu button'> <img src='%s/%s' alt='menu button hover'><figcaption>%s</figcaption></figure>"
            % (UI, esc(p["button"][0]), UI, esc(p["button"][1]), ui("build-menu button, normal and hover"))
        )
    rows = [[ui("kind", "Art"), ui(p["kind_en"], p["kind_de"])], [ui("button (code)", "Knopf (Code)"), "<code>%s</code>" % esc(p["mapper"])]]
    rows += [[ui(r["what_en"], r["what_de"]), ui(r["en"], r["de"]) + src(r["src"])] for r in p["rows"]]
    rule = ""
    if p.get("rule"):
        rule = "".join("<p>%s</p>" % ui(p["rule"][i], p["rule"][i + 1]) for i in range(0, len(p["rule"]), 2))
    return "<h3 id='%s'>%s</h3><div class='dirs bld'>%s</div>%s%s" % (
        bid, ui("Castle part: " + p["name_en"], "Burgteil: " + p["name_de"]), figs, rule, rtable(["what", "value"], rows))


STORE_OF = {"Stockpile": "Stockpile", "Granary": "Granary", "Armory": "Armory", "Manor house": "keep", "Stone keep": "keep",
            "Stronghold": "keep"}


def storage_block(rec, bid):
    """What fits into a store, from data/research/shc_wiki/storage.json (tools/research/storage_capacity.py; Daniel 06.12.2026
    16:15: "wie viel kapazität pro ressource/essen/waffen in jeweils deren lager passen")."""
    key = STORE_OF.get(rec["name"])
    if not key:
        return ""
    st = json.load(io.open(os.path.join("data", "research", "shc_wiki", "storage.json"), encoding="utf-8"))
    s = st["stores"][key]
    goods = {g["rt"]: g for g in json.load(io.open(os.path.join("data", "research", "shc_wiki", "goods.json"),
                                                   encoding="utf-8"))["goods"]}
    def name(rt):
        return ui(goods[rt]["name_en"], goods[rt]["name_de"])

    if s["mode"] == "per_place":
        # RT number and the code's enum name: RT 5 / 8 are RT_PARTIALSTONE / RT_PARTIALPITCH although cr.tex names them
        # 'Animal skins' / 'Pitch' (checker 06.12.2026)
        head = ["good", "RT (code)", "pieces per place"]
        rows = [[name(g["rt"]), "%d <code>%s</code>" % (g["rt"], esc(g["code"])), str(g["limit"])] for g in s["goods"]]
    else:
        head = ["goods", "fits in (all goods together)"]
        rows = [[", ".join(name(g["rt"]) for g in s["goods"]), str(s["total"])]]
    liga = st["liga"]
    same = all(liga["unchanged_in_running_liga_game"].values()) and liga["limit_table_found_in_liga_exe"] == 1
    note = ui("Team-Liga: none of the storage functions differs in the running Liga game (code comparison of 03.11.2026), its exe has "
              "the same limit table, its balance file has no storage key - same values. Only the granary menu draws differently.",
              "Team-Liga: keine der Lager-Funktionen weicht im laufenden Liga-Spiel ab (Code-Vergleich vom 03.11.2026), ihre exe hat "
              "dieselbe Grenzen-Tabelle, ihre Balance-Datei keinen Lager-Schlüssel - gleiche Werte. Nur das Kornspeicher-Menü zeichnet "
              "anders.") if same else ui("Team-Liga: differs from the base game, see storage.json.",
                                         "Team-Liga: weicht vom Grundspiel ab, siehe storage.json.")
    return "<h4 id='%s-storage'>%s</h4><p>%s</p>%s<p>%s</p>%s" % (
        bid, ui("What fits in", "Was hineinpasst"), ui(s["rule_en"], s["rule_de"]), rtable(head, rows), note,
        src(s["source"] + "; Liga: " + liga["abgleich"]))


def entrances():
    """data/research/shc_wiki/entrances.json: the entrance rule (list of sentences) and per worker the states in which he leaves
    the map when his entrance cannot be reached."""
    return json.load(io.open(os.path.join("data", "research", "shc_wiki", "entrances.json"), encoding="utf-8"))


def src(text):
    return "<br><span class='src'>%s</span>" % esc(text)


def mv(game, liga, label="", game_de=None, liga_de=None):
    """A value that follows the page-wide balance switch (Daniel 01.12.2026 21:19: "einen globalen umschalter fuer mods ... spaeter
    nicht nur liga sondern auch ascension"); a mod without its own value shows the game value. Both languages stacked like ui()."""
    liga = game if liga is None else liga
    game_de = game if game_de is None else game_de
    liga_de = (game_de if liga == game else liga) if liga_de is None else liga_de
    return (
        "%s<span class='mv' data-game='%s' data-liga='%s' data-game-de='%s' data-liga-de='%s'><span class='lt2'>"
        "<span class='en'>%s</span><span class='de'>%s</span></span></span>"
        % (
            label if label and liga != game else "",
            esc(game),
            esc(liga),
            esc(game_de),
            esc(liga_de),
            esc(game),
            esc(game_de),
        )
    )


def rtable(head, rows):
    """Like table(), but the cells are ready HTML."""
    h = "".join("<th>%s</th>" % ui(x) for x in head)
    b = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in r) for r in rows)
    return (
        "<div style='overflow-x:auto'><table border='1' cellpadding='4' style='border-collapse:collapse;font-size:13px'>"
        "<tr>%s</tr>%s</table></div>" % (h, b)
    )


def audio(path, lang=""):
    if not path:
        return "<i>file missing in the game</i>"
    return (
        "<span class='aud'>%s<audio controls preload='none' src='%s'></audio> <span class='src'>%s</span></span>"
        % (
            "<b>%s</b> " % lang if lang else "",
            esc(path),
            esc(os.path.basename(path)),
        )
    )


_GERMAN = []


def link_parts(html, sections):
    """'#@@<part title>' (essentials_section.py) -> the anchor of that part; an unknown title stops the build."""
    def to(m):
        if m.group(1) not in sections:
            raise SystemExit("link to an unknown part: %s" % m.group(1))
        return "#" + sections[m.group(1)]
    return re.sub(r"#@@([^'\"]+)", to, html)


def german():
    """The one German layer of the page (tools/research/wiki_de.py, words in data/research/shc_wiki/de.json)."""
    if not _GERMAN:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from wiki_de import German

        _GERMAN.append(German())
    return _GERMAN[0]


def de_of(en):
    """German of one of our texts, the English where none is known (and noted as missing)."""
    de = german().text(en)
    if de is None:
        german().missing.append(en)
        return en
    return de


def worker_de(name):
    """German name of a worker key: the occupation from cr.tex (group 88), else the German layer's text."""
    return german().workers.get(name) or de_of(name)


def heading(label, rest, sep=": "):
    """'Building: Woodcutter hut' as ONE two-language span - two spans side by side left a gap after the shorter word."""
    return ui(label + sep + rest, de_of(label) + sep + de_of(rest))


def ui(en, de=None):
    """Both languages stacked in the same place, only the chosen one visible - the page never moves when the language changes
    (Daniel 01.12.2026 21:59: "die seite sollte niemals springen nur weil man die sprache umstellt")."""
    if de is None:
        de = german().text(en)
        if de is None:
            german().missing.append(en)
            de = en
    return "<span class='lt2'><span class='en'>%s</span><span class='de'>%s</span></span>" % (
        esc(en),
        esc(de),
    )


def both(en, de):
    """Game text in the page-wide language: English install text and the German text of the Liga install (nothing translated by us)."""
    return ui(en, de)


def game_text(en, de):
    """A text straight from cr.tex of both installs (06.12.2026, part 4: the event "Löwenangriff" and its message): the game's own
    words, so the German span carries the class 'gt' and the checks for our own words (own_words, German = English) skip it - they
    match only <span class='de'>. Use it only for cr.tex texts read at build time, never for a text we wrote."""
    return "<span class='lt2'><span class='en'>%s</span><span class='de gt'>%s</span></span>" % (esc(en), esc(de))


def lang_audio(en_path, de_path):
    """The recording of the chosen language only."""
    return "<span class='only-en'>%s</span><span class='only-de'>%s</span>" % (
        audio(en_path),
        audio(de_path),
    )


def panel_cell(v):
    """One panel entry of lore JSON: the game text, or how the code picks it (worker_lore.py panel())."""
    out = ""
    for c in v.get("conds", []):
        out += "%s %s<br>" % (
            ui("if", "wenn") + src("%s (spiel_034.txt:%d)" % (c["if"], c["line"])),
            panel_cell(c["then"]),
        )
        out += ui("otherwise:", "sonst:") + " "
    if "cases" in v:
        out += ui("by", "nach") + src("%s (spiel_034.txt:%d)" % (v["by"], v["line"]))
        out += "<br>".join("%s: %s" % (esc(k), panel_cell(x)) for k, x in v["cases"].items())
        out += "<br>" + ui("other values:", "andere Werte:") + " " + panel_cell(v["else"])
        return out
    if "entry" in v:
        out += both(v["text_en"], v["text_de"])
    elif "expr" in v:
        out += ui("computed by the code", "vom Code berechnet") + src(
            "; ".join(v.get("pre", []) + ["return " + v["expr"]])
        )
    if v.get("rt"):
        out += src("resource: %s" % v["rt"])
    if v.get("line") and "expr" not in v:
        out += src("spiel_034.txt:%d" % v["line"])
    return out


def lore_html(lo, prefix):
    """Everything around the worker (data/research/shc_wiki/workers/<worker>_lore.json, tools/research/worker_lore.py) as blocks
    with ids for the contents list - Daniel 01.12.2026 21:06/21:07/21:19. Texts: English game text (English install) and the German
    game text of the Liga install; nothing translated by us. Blocks without content are left out (events, game texts)."""
    blocks, toc = [], []

    def add(key, title, html):
        bid = "%s-%s" % (prefix, key)
        blocks.append("<h3 id='%s'>%s</h3>%s" % (bid, ui(title), html))
        toc.append((bid, title, "", 1))

    n = lo["names"]
    a, z = n["first_range"]
    has_surname = bool(n["surnames_en"])
    add(
        "names",
        "Names",
        "<p>Occupation shown: %s</p><p>%s</p>"
        "<p><b>First names (%d):</b> %s</p>%s<p class='src'>%s</p>%s"
        % (
            both(n["occupation_en"], n["occupation_de"]),
            ui(
                "Gets one of the first names %d-%d and always one surname." % (a, z),
                "Bekommt einen der Vornamen %d-%d und immer einen Nachnamen." % (a, z),
            )
            if has_surname
            else ui(
                "Gets one of the names %d-%d and no surname." % (a, z),
                "Bekommt einen der Namen %d-%d und keinen Nachnamen." % (a, z),
            ),
            len(n["first_names_en"]),
            both(", ".join(n["first_names_en"]), ", ".join(n["first_names_de"])),
            "<p><b>%s (%d):</b> %s</p>"
            % (
                ui("Surnames", "Nachnamen"),
                len(n["surnames_en"]),
                both(", ".join(n["surnames_en"]), ", ".join(n["surnames_de"])),
            )
            if has_surname
            else "",
            ui(
                "Lists as in the game, names that appear twice included.",
                "Listen wie im Spiel, doppelte Namen eingeschlossen.",
            ),
            src(n["source"]),
        ),
    )
    voice = lo["own_voice_lines"]
    add(
        "voice",
        "Voice lines",
        (
            rtable(
                ["id", "text (game)", "sound", "when"],
                [
                    [
                        str(v["id"]),
                        both(v["text_en"], v["text_de"]),
                        lang_audio(v["audio_en"], v["audio"]),
                        (ui(v["when"], v["when_de"]) if v.get("when_de") else ui(v["when"]))
                        + src("%s - %s" % (v["speech_file"], v["source"])),
                    ]
                    for v in voice
                ],
            )
            if voice
            else "<p>%s</p>"
            % ui(
                "No line of its own - getWorkerBlockingStateIfStuck has no case for this unit type.",
                "Kein eigener Spruch - getWorkerBlockingStateIfStuck hat keinen Fall für diesen Einheitentyp.",
            )
        )
        + src(lo["voice_rule"]),
    )

    def state_label(k):
        if k == "dying":
            return ui("dying", "stirbt")
        if k == "other":
            return ui("every other state", "jeder andere Zustand")
        return esc(k)

    add(
        "panel",
        "Panel text per state",
        rtable(
            ["state", "text in the worker panel (game)"],
            [[state_label(k), panel_cell(v)] for k, v in lo["panel_texts"].items()],
        )
        + src(lo["panel_source"]),
    )
    sounds = lo["sounds"]

    def sound_when(x):
        if "where" not in x:  # hand-made entry (Woodcutter)
            return ui(x["when"])
        st = x.get("states") or []
        if not st:
            return ui("building or helper code", "Gebäude- oder Hilfscode") + src(x["where"])
        en = ("states " if len(st) > 1 else "state ") + ", ".join(st)
        de = ("Zustände " if len(st) > 1 else "Zustand ") + ", ".join(st)
        return ui(en.replace("death", "death"), de.replace("death", "Tod")) + src(x["where"])

    add(
        "sounds",
        "Sounds",
        rtable(
            ["sound", "when", "files (fx/)"],
            [
                [
                    esc("%s (%d)" % (x["fx"], x["id"])),
                    sound_when(x),
                    "".join(audio(a) for a in x["audio"] if a)
                    + (
                        "<i>missing in the game: %s</i>" % esc(", ".join(x["missing"]))
                        if x["missing"]
                        else ""
                    ),
                ]
                for x in sounds
            ],
        )
        if sounds
        else "<p>%s</p>"
        % ui(
            "No FX_ call in the update functions read for this worker.",
            "Kein FX_-Aufruf in den gelesenen Update-Funktionen dieses Arbeiters.",
        ),
    )
    ev = ""
    for e in lo["events"]:
        # an event that is only a voice line shows its text once, with the recording (doubled before - review 01.12.2026 22:29)
        own_text = not (e.get("line") and e["line"]["text_de"] == e["text_de"])
        ev += "<div class='st'><b>%s</b>%s" % (
            esc(e["name"]),
            "<p>%s</p>" % both(e.get("text_en", ""), e["text_de"]) if own_text else "",
        )
        if e.get("editor_name_de"):
            ev += "<p>Scenario editor name: %s</p>" % both(
                e.get("editor_name_en", ""), e["editor_name_de"]
            )
        if e.get("audio"):
            ev += lang_audio(e.get("audio_en"), e["audio"])
        if e.get("line"):
            ev += "<p>%s</p>%s" % (
                both(e["line"]["text_en"], e["line"]["text_de"]),
                lang_audio(e["line"]["audio_en"], e["line"]["audio"]),
            )
        ev += src(e.get("code", "")) + "</div>"
    if ev:
        add("events", "Events", ev)
    g = lo["gold"]
    rows = []
    for x in g["goods"]:
        if not (x["buy_game"] or x["sell_game"] or x["buy_liga"] or x["sell_liga"]):
            continue  # a good without a price (logs, animal skins) - nothing to do with gold
        rows.append(
            [ui("buy 5 " + x["good_en"].lower(), "5 " + x["good_de"] + " kaufen"), mv(x["buy_game"], x["buy_liga"])]
        )
        rows.append(
            [ui("sell 5 " + x["good_en"].lower(), "5 " + x["good_de"] + " verkaufen"), mv(x["sell_game"], x["sell_liga"])]
        )
    for b in g["buildings"]:
        rows.append(
            [
                ui("build: %s" % b["name"], "bauen: %s" % (german().text(b["name"]) or b["name"])),
                mv(b["gold_game"], b["gold_liga"]) + src(b["source"]),
            ]
        )
    if rows:
        add(
            "gold",
            "Gold",
            rtable(["what", "gold (switch: Balance above)"], rows)
            + src(g["source"] + "; goods: " + g["goods_source"]),
        )
    if lo["game_texts"]:
        add(
            "texts",
            "Game texts",
            rtable(
                ["what", "text (game)", "cr.tex group / entry"],
                [
                    [
                        esc(x["what"]),
                        both(x["text_en"], x["text_de"]),
                        "%d / %d" % (x["group"], x["entry"]),
                    ]
                    for x in lo["game_texts"]
                ],
            ),
        )
    return "".join(blocks), toc


def write_ai_file(rec, workers, frames):
    """data/research/shc_wiki/pages/<building>.json: building, all its workers with states, animations and lore in one file;
    returns the link relative to docs/research/ (where the page lies)."""
    slug = os.path.basename(rec.get("_file", "")) or rec["name"].lower().replace(" ", "_") + ".json"
    parts = []
    for name, w in workers:
        lp = os.path.join("data", "research", "shc_wiki", "workers", "%s_lore.json" % name.lower())
        parts.append(
            {
                "name": name,
                "worker": w,
                "animations": [
                    dict(
                        a,
                        step_unit="building updates"
                        if a.get("gm1", "").startswith("gm/anim_")
                        else "ticks",
                    )
                    for a in (frames.get(name) or [])
                ],
                "lore": json.load(io.open(lp, encoding="utf-8")) if os.path.exists(lp) else None,
            }
        )
    out = {
        "_about": "All data of the SHC wiki page for this building in one file, written by tools/research/worker_knowledge_sheet.py "
        "from buildings/<building>.json (tools/research/building_record.py), worker_states_from_code.json, frames_by_state.json and "
        "workers/<worker>_lore.json. Every value carries its source next to it. Times: 'ticks' are game ticks, one worker 'call' is "
        "counted as one tick (see building.production); one worker call and one building update happen once per game tick, and the game "
        "runs 40 ticks per second at its default speed (decompiled_tick.c). "
        "Production rows with 'numbers' hold the values to compute with. A building in stage A has no researched workers yet.",
        "building": {k: v for k, v in rec.items() if k != "_file"},
        "workers": parts,
    }
    d = os.path.join("data", "research", "shc_wiki", "pages")
    os.makedirs(d, exist_ok=True)
    io.open(os.path.join(d, slug), "w", encoding="utf-8").write(
        json.dumps(out, ensure_ascii=False, indent=1)
    )
    return "../../data/research/shc_wiki/pages/" + slug


def worker_part(name, w, prefix, rec, frames):
    """One worker inside a building section: sketch, field table, states table, animations, lore - returns (html, toc)."""
    toc = []
    meta = [[k, w[k]] for k in w if k not in ("states", "order_note")]
    # the worker's German name from the occupations (cr.tex group 88), not the building of the same spelling
    body = "<h3 id='%s-worker'>%s</h3>" % (prefix, ui("Worker: " + name, de_of("Worker") + ": " + worker_de(name)))
    if rec:
        body += "".join(
            "<figure class='bld'><img src='%s/%s' alt='worker sketch'><figcaption><span class='src'>%s</span>"
            "</figcaption></figure>" % (BLD, esc(p["file"]), esc(p["source"]))
            for p in rec["pictures"]
            if p["what"] == "worker sketch picture"
        )
    body += table(["field", "value"], meta)
    toc.append((prefix + "-worker", "Worker", name))
    if "states" in w:
        body += table(
            ["state", "what the worker does, timers, next states (from the code)"],
            [[s, t] for s, t in w["states"].items()],
        )
        gone = entrances()["workers"].get(name)
        if gone:
            body += "<p class='note'><a href='#entrances'>%s</a>: %s</p>" % (
                ui("Entrance not reachable"),
                esc(gone),
            )
        if w.get("order_note"):
            body += "<p class='note'>%s</p>" % esc(w["order_note"])
    if name in frames:
        html_a, toc_a = anim_rows(frames[name], prefix)
        body += html_a
        toc += [(prefix + "-states", "States", "", 1)] + toc_a
    lpath = os.path.join("data", "research", "shc_wiki", "workers", "%s_lore.json" % name.lower())
    if os.path.exists(lpath):
        html_l, toc_l = lore_html(json.load(io.open(lpath, encoding="utf-8")), prefix)
        body += html_l
        toc += toc_l
    return body, toc


def with_toc(body, toc):
    """Content left, a sticky, nested table of contents on the right that stays with this building / unit (Daniel 01.12.2026
    21:02, 21:19: "verschachtelte contents ... gerade bei den states, gehts ja um den Woodcutter")."""
    items = []
    for entry in toc:
        i, t, d = entry[:3]
        level = entry[3] if len(entry) > 3 else 0
        items.append(
            "<li class='l%d'><a href='#%s'><b>%s</b>%s%s</a></li>"
            % (
                level,
                i,
                esc(t),
                "<span class='td'>" if level >= 2 else " ",
                (ui(d, worker_de(d)) if t == "Worker" else esc(d)) + ("</span>" if level >= 2 else ""),
            )
        )
    return (
        "<div class='wl'><div class='wm'>%s</div><aside class='toc'><b>%s</b><ul>%s</ul></aside></div>"
        % (body, ui("Contents"), "".join(items))
    )


def main(out, stamp):
    st = json.load(io.open(os.path.join(ORT, "worker_states_from_code.json"), encoding="utf-8"))
    ex = json.load(io.open(os.path.join(ORT, "exe_data.json"), encoding="utf-8"))
    formulas = io.open(os.path.join(ORT, "shared_formulas.md"), encoding="utf-8").read()
    fpath = os.path.join(ORT, "frames_by_state.json")
    frames = json.load(io.open(fpath, encoding="utf-8")) if os.path.exists(fpath) else {}

    points = []
    # 0 where the game keeps its graphics (data/research/shc_wiki/graphics_locations.json)
    gl = json.load(
        io.open(
            os.path.join("data", "research", "shc_wiki", "graphics_locations.json"),
            encoding="utf-8",
        )
    )
    points.append(
        {
            "titel": "0. Where the game keeps its graphics",
            "hint": "data/research/shc_wiki/graphics_locations.json - " + gl["_about"],
            "html": table(
                ["what", "where", "how it was found"],
                [[r["what"], r["where"], r["how"]] for r in gl["rows"]],
            ),
            "rat": "",
        }
    )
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
    # 2 one section per building in build-menu order (Daniel 01.12.2026 23:16: "ja mache direkt alle gebaeude nacheinander"):
    # building on top, then each of its workers (Gebaeude -> Arbeiter -> Zustaende); workers without a building follow after
    bdir = os.path.join("data", "research", "shc_wiki", "buildings")
    spec = json.load(
        io.open(
            os.path.join("data", "research", "shc_wiki", "buildings_spec.json"), encoding="utf-8"
        )
    )
    records = {}
    for f in sorted(os.listdir(bdir)) if os.path.isdir(bdir) else []:
        rec = json.load(io.open(os.path.join(bdir, f), encoding="utf-8"))
        rec["_file"] = f
        records[rec["name"]] = rec
    order = spec.get("order") or sorted(records)
    used = set()
    pages = {}
    # building entrances: one section for every building, linked from each building's 'entrance' row (Daniel 02.12.2026 08:34)
    points.append(
        {
            "titel": "2. Building entrances (all buildings)",
            "hint": "shc_wiki/entrances.json + decompiled_entrance.c + removal_sites.json",
            "html": "<h3 id='entrances'>%s</h3><ul>%s</ul>"
            % (ui("Building entrances"), "".join("<li>%s</li>" % esc(t) for t in entrances()["rule"])),
            "rat": "",
        }
    )
    for bname in order:
        rec = records.get(bname)
        if not rec:
            continue
        ws = [n for n in rec["workers"]["names"] if n in st["workers"]]
        # the woodcutter keeps its anchors (prefix = first worker), a building without researched worker gets its own
        slug = re.sub(r"[^a-z0-9]+", "_", bname.lower())
        # a worker shown at a second building (priest: chapel, church, cathedral; fireman: well, water pot - Daniel 02.12.2026:
        # "Cathedral hat ja einen priester") gets anchors of that building, so no id appears twice on the page
        prefix = ws[0].lower() if ws and ws[0] not in used else slug
        toc = []
        body = building_html(rec, prefix + "-building", spec["buildings"].get(bname, {}).get("worker_link"))
        toc.append((prefix + "-building", "Building", rec["name"]))
        if rec.get("production") or rec.get("liga_delivery"):
            toc.append((prefix + "-building-prod", "Production at a glance", "", 1))
        if "fear_factor" in rec.get("blocks", []):
            toc.append((prefix + "-building-fear", "Fear factor", "", 1))
        for n in ws:
            wprefix = n.lower() if n not in used else "%s-%s" % (slug, n.lower())
            used.add(n)
            b, t = worker_part(n, st["workers"][n], wprefix, rec, frames)
            body += b
            toc += t
        page_file = write_ai_file(rec, [(n, st["workers"][n]) for n in ws], frames)
        body = (
            "<p class='src'>%s <a href='%s'>%s</a></p>"
            % (
                ui("All data of this page as one file (for an AI):"),
                esc(page_file),
                esc(os.path.basename(page_file)),
            )
            + body
        )
        if len(toc) > 2:
            body = with_toc(body, toc)
        title = "2. %s" % ("%s - %s" % (bname, ", ".join(ws)) if ws else bname)
        pages[rec["code"]["menu_mapper"]] = title
        # variant buttons of the same building type jump to the same section (the three garden buttons, 03.12.2026)
        for m in rec["code"].get("menu_mappers_also", []):
            pages[m] = title
        points.append(
            {
                "titel": title,
                "hint": "buildings/%s + worker_states_from_code.json" % rec["_file"]
                + (" + frames_by_state.json (pictures)" if any(n in frames for n in ws) else ""),
                "html": body,
                "rat": "",
            }
        )
    # castle buttons that are not buildings (walls, stairs, moat, brazier, heads, flags) - castle_parts.json, 06.12.2026
    cp_path = os.path.join("data", "research", "shc_wiki", "castle_parts.json")
    for p in json.load(io.open(cp_path, encoding="utf-8"))["parts"] if os.path.exists(cp_path) else []:
        title = "2. %s" % p["name_en"]
        pages[p["mapper"]] = title
        points.append(
            {
                "titel": title,
                "hint": "castle_parts.json (tools/research/castle_parts.py)",
                "html": castle_part_html(p, re.sub(r"[^a-z0-9]+", "_", p["name_en"].lower()) + "-part"),
                "rat": "",
            }
        )
    # 3 units, grouped by where they come from (tools/research/unit_sections.py; Daniel 06.12.2026 17:33)
    try:
        from unit_sections import points as unit_points
        from wiki_nav import cr_tex
        tx = json.load(io.open(os.path.join("data", "research", "shc_wiki", "texts.json"), encoding="utf-8"))
        unit_pts = unit_points(LIGA_AI, {"ui": ui, "mv": mv, "esc": esc, "src": src, "rtable": rtable, "german": german, "anim_rows": anim_rows,
                                         "cr_en": cr_tex(tx["en"], tx["text_start_byte"]), "UI": UI})
    except FileNotFoundError as e:
        # visible instead of silent (checker 06.12.2026): without the Liga file the units part would vanish
        print("UNITS PART MISSING: %s" % e)
        unit_pts = [{"titel": "3. Units", "hint": "missing input", "html": "<p>%s</p>" % esc("Units part not built: %s" % e), "rat": ""}]
    co_path = os.path.join("data", "research", "shc_wiki", "code_only_types.json")
    if os.path.exists(co_path):
        points.append({"titel": "2. Building types only in the code", "hint": "code_only_types.json (tools/research/code_only_types.py)",
                       "html": code_only_html(json.load(io.open(co_path, encoding="utf-8"))), "rat": ""})
    # the editor's ruin buttons, so the ruins group of the bottom bar has somewhere to jump (Daniel 06.12.2026 18:20)
    from wiki_nav import ruin_buttons
    ruins = ruin_buttons(os.path.join("docs", "research", "shc_wiki", "ui"))
    if ruins:
        rows = "".join(
            "<h4 id='ruin-%s'>%s</h4><div class='dirs bld'><img src='%s/%s' alt=''></div>%s" % (
                # all 13 carry the same game name, so the button number tells them apart
                r["n"], ui("%s %s" % (r["gn"]["en"], r["n"]), "%s %s" % (r["gn"]["de"], r["n"])) if r["gn"] and r["gn"]["en"]
                else ui("Ruin %s" % r["n"], "Ruine %s" % r["n"]),
                UI, esc(r["png"]), src("editor button M_MAPPER_RUINS%s = %s (types.json), menu record %s, picture %s"
                                       % (r["n"], r["mapper"], r["record"], r["src"])))
            for r in ruins)
        points.append({"titel": "2. Ruins (map editor)", "hint": "nav_assets.json (tools/research/wiki_nav.py ruin_buttons)",
                       "html": "<p>%s</p>%s" % (ui(
                           "The 13 ruins of the map editor's build menu. All 13 buttons (M_MAPPER_RUINS1-13 = 248-260) become the "
                           "same building type 39 (BT_UNKNOWN1): the conversion table of convertCommandBuildingTypeToBuildingType @ "
                           "00409370 (bytes at 0x4097C4 + button, read from the exe) gives case 0x48 = 0x27 (line 156-157), and "
                           "placeBuilding @ 005162d0 lines 212-215 stores the button minus 248 as its variant 0-12. Type 39 has 0 "
                           "health, costs nothing and takes its pictures from GM_TILE_RUINS (149) - the same picture file as the "
                           "rubble on the ground; it is also listed under building types only in the code. Not the same as the "
                           "tower ruins.",
                           "Die 13 Ruinen aus dem Baumenü des Karteneditors. Alle 13 Knöpfe (M_MAPPER_RUINS1-13 = 248-260) werden "
                           "derselbe Gebäudetyp 39 (BT_UNKNOWN1): die Umrechnungstabelle von convertCommandBuildingTypeToBuildingType "
                           "@ 00409370 (Bytes bei 0x4097C4 + Knopf, aus der exe gelesen) gibt Fall 0x48 = 0x27 (Zeile 156-157), und "
                           "placeBuilding @ 005162d0 Zeilen 212-215 legt Knopf minus 248 als Variante 0-12 ab. Typ 39 hat 0 "
                           "Lebenspunkte, kostet nichts und nimmt seine Bilder aus GM_TILE_RUINS (149) - dieselbe Bilddatei wie der "
                           "Schutt auf dem Boden; er steht auch unter Gebäudetypen nur im Code. Nicht dasselbe wie die Turmruinen."), rows),
                       "rat": ""})
    points += unit_pts
    for name, w in st["workers"].items():
        if name in used:
            continue
        body, toc = worker_part(name, w, name.lower(), None, frames)
        if len(toc) > 2:
            body = with_toc(body, toc)
        points.append(
            {
                "titel": "2. %s" % name,
                "hint": "worker_states_from_code.json",
                "html": body,
                "rat": "",
            }
        )
    # the build-menu buttons lead to these sections (written here, so the menu and the page never disagree)
    io.open(
        os.path.join("data", "research", "shc_wiki", "pages.json"), "w", encoding="utf-8"
    ).write(
        json.dumps(
            dict(
                {
                    "_about": "Which build-menu button leads to which wiki section - written by worker_knowledge_sheet.py from the "
                    "building records (buildings_spec.json order). Buttons without an entry show 'page not built yet'."
                },
                **pages,
            ),
            ensure_ascii=False,
            indent=1,
        )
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
    # 4 popularity and everything that changes it (tools/research/popularity_section.py; Daniel 06.12.2026 20:34 / 21:40) - the
    # parts after it moved one number up (5 open points, 6 full reports, 7 formulas as code)
    from wiki_nav import cr_tex as _cr
    _tx = json.load(io.open(os.path.join("data", "research", "shc_wiki", "texts.json"), encoding="utf-8"))
    from popularity_section import points as popularity_points
    points += popularity_points(LIGA_AI, {"ui": ui, "esc": esc, "src": src, "rtable": rtable, "gt": game_text,
                                          "cr_en": _cr(_tx["en"], _tx["text_start_byte"]),
                                          "cr_de": _cr(_tx["de"], _tx["text_start_byte"])})
    # 5 game areas (Daniel 07.12.2026 19:07 list 1-9, plan docs/plans/Plan_SHC_Wiki_Spielbereiche.md): fire (fire_section.py);
    # the parts after it moved one number up (6 open points, 7 full reports, 8 formulas as code)
    from fire_section import points as fire_points
    points += fire_points({"ui": ui, "src": src, "rtable": rtable, "gt": game_text,
                           "cr_en": _cr(_tx["en"], _tx["text_start_byte"]), "cr_de": _cr(_tx["de"], _tx["text_start_byte"])})
    # 6 game area 'KI-Gegner' (same list, item 3; Daniel 11.12.2026 "mache sofort bereich 3 ki gegner"): ai_section.py;
    # the parts after it moved one number up again (7 open points, 8 full reports, 9 formulas as code)
    from ai_section import points as ai_points
    points += ai_points({"ui": ui, "src": src, "gt": game_text, "esc": esc,
                         "cr_en": _cr(_tx["en"], _tx["text_start_byte"]), "cr_de": _cr(_tx["de"], _tx["text_start_byte"])})
    # 7 game area 'Karte und Rohstoffe' (same list, item 4; Daniel 11.12.2026 "Ja, Bereich 4"): map_section.py;
    # the parts after it moved one number up again (8 open points, 9 full reports, 10 formulas as code)
    from map_section import points as map_points
    points += map_points({"ui": ui, "src": src, "gt": game_text, "esc": esc,
                          "cr_en": _cr(_tx["en"], _tx["text_start_byte"]), "cr_de": _cr(_tx["de"], _tx["text_start_byte"])})
    # 8 game area 'Spielablauf' (same list, item 5; Daniel 12.12.2026 "weitermachen"): game_section.py;
    # the parts after it moved one number up again (9 open points, 10 full reports, 11 formulas as code)
    from game_section import points as game_points
    points += game_points({"ui": ui, "src": src, "gt": game_text, "esc": esc,
                           "cr_en": _cr(_tx["en"], _tx["text_start_byte"]), "cr_de": _cr(_tx["de"], _tx["text_start_byte"])})
    # 9 game area 'Belagerung im Ganzen' (same list, item 6; Daniel 12.12.2026 "Ja, Bereich 6"): siege_section.py;
    # the parts after it moved one number up again (10 open points, 11 full reports, 12 formulas as code)
    from siege_section import points as siege_points
    points += siege_points({"ui": ui, "src": src, "gt": game_text, "esc": esc,
                            "cr_en": _cr(_tx["en"], _tx["text_start_byte"]), "cr_de": _cr(_tx["de"], _tx["text_start_byte"])})
    # 10 game area 'Krankheit' (same list, item 7; Daniel 14.12.2026 "bitte weitermachen danke. Das Wiki soll heute fertig werden"):
    # disease_section.py; the parts after it moved one number up again (11 open points, 12 full reports, 13 formulas as code)
    from disease_section import points as disease_points
    points += disease_points({"ui": ui, "src": src, "gt": game_text, "esc": esc,
                              "cr_en": _cr(_tx["en"], _tx["text_start_byte"]), "cr_de": _cr(_tx["de"], _tx["text_start_byte"])})
    # 11 and 12 game areas 'Taktiken' and 'Funfacts' (same list, items 8 and 9; Daniel 14.12.2026): tactics_section.py;
    # the parts after them moved two numbers up (13 open points, 14 full reports, 15 formulas as code)
    from tactics_section import points as tactics_points
    points += tactics_points({"ui": ui, "src": src})
    # 13 open points, verbatim
    points.append(
        {
            "titel": "13. Open points",
            "hint": "worker_states_from_code.json 'open', answered later: data/research/worker_states/open_points_answers.json",
            "html": open_points_table(st.get("open", [])),
            "rat": "",
        }
    )

    # 14 the five full code-reading reports, verbatim (every line reference) - so no detail is lost
    for f in sorted(x for x in os.listdir(ORT) if x.startswith("helper_") and x.endswith(".md")):
        text = io.open(os.path.join(ORT, f), encoding="utf-8").read()
        points.append(
            {
                "titel": "14. Full report: %s" % f[:-3],
                "hint": "data/research/worker_states/%s (code reading with line references, spot-checked)"
                % f,
                "html": answers_box(f[:-3]) + "<pre style='white-space:pre-wrap;font-size:12px'>%s</pre>" % esc(text),
                "rat": "",
            }
        )

    # 15 the formulas as code (constants, Liga values, tests) - crates/samurai-kern/src/worker_model.rs verbatim
    code = io.open(
        os.path.join("crates", "samurai-kern", "src", "worker_model.rs"), encoding="utf-8"
    ).read()
    points.append(
        {
            "titel": "15. Formulas as code: worker_model.rs",
            "hint": "crates/samurai-kern/src/worker_model.rs - tests: cargo test --release --lib worker_model",
            "html": "<pre style='white-space:pre-wrap;font-size:12px'>%s</pre>" % esc(code),
            "rat": "",
        }
    )

    # 0 the essentials in two minutes, first on the page (Daniel 17.12.2026 17:51 "Einstiegsseite (Empfohlen)"); its numbers are
    # checked against the parts above at every build (tools/research/essentials_section.py)
    from essentials_section import points as essentials_points
    points.insert(0, essentials_points({"ui": ui}, [p["titel"] for p in points])[0])

    sheet = {
        "out": "~/Documents/DD-Berichte/SAI/SAI_2026-12-01_worker-knowledge-v5.html",
        "kennung": "SAI",
        "bereich": "SamurAI",
        "datum": stamp,
        "titel": "Stronghold Crusader Wiki (mostly everything)",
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


# Plays every open animation: steps through its strip in the game's table order, one step per (ticks per step / ticks per second).
# The ticks-per-second box is a viewer setting (time: playback only, not a game value); 20 is just a start value.
PLAYER_JS = """<script>
(function () {
  var box = document.getElementById('tps');
  var anims = [].slice.call(document.querySelectorAll('.anim')).map(function (el) {
    var seqs = JSON.parse(el.getAttribute('data-seqs'));
    return { el: el, cw: +el.getAttribute('data-cw'), tps: +el.getAttribute('data-tps'),
             ch: +el.getAttribute('data-ch'), facings: +el.getAttribute('data-facings'),
             label: el.parentNode.querySelector('.dirlabel'),
             seq: [].concat.apply([], seqs), i: 0, acc: 0 };
  });
  var dirBox = document.getElementById('dir');
  var dir = 0;
  try { dir = +(localStorage.getItem('workerWikiDir') || 0); } catch (e) { dir = 0; }
  dirBox.value = String(dir);
  // 8 rows: the facing itself; 4 rows: the game uses facing / 2 (hops farmer: decompiled_workers.c:7580, 7642)
  function row(a) { return a.facings > 1 ? Math.floor(dir * a.facings / 8) : 0; }
  function show(a) { a.el.style.backgroundPosition = (-a.seq[a.i] * a.cw) + 'px ' + (-row(a) * a.ch) + 'px'; }
  dirBox.onchange = function () {
    dir = +dirBox.value;
    try { localStorage.setItem('workerWikiDir', String(dir)); } catch (e) { /* the page works without it */ }
    anims.forEach(function (a) { if (a.label) a.label.textContent = 'direction ' + dir; show(a); });
  };
  anims.forEach(function (a) { if (a.label) a.label.textContent = 'direction ' + dir; });
  function setAll(open) {
    // details.ani = the workers' animation blocks; details.anims = the units' "Animations (n)" blocks (stage H) - the button
    // left the units closed (Daniel 06.12.2026 22:54: "expand all animationen gemacht aber es hat nicht die animationen expanded")
    [].forEach.call(document.querySelectorAll('details.ani, details.anims'), function (d) { d.open = open; });
  }
  document.getElementById('openall').onclick = function () { setAll(true); };
  document.getElementById('closeall').onclick = function () { setAll(false); };
  anims.forEach(show);
  var last = null;
  function frame(t) {
    var dt = last === null ? 0 : (t - last) / 1000;
    last = t;
    var perSecond = Math.max(1, +box.value || 1);
    anims.forEach(function (a) {
      if (!a.tps || a.seq.length < 2 || !a.el.closest('details').open) return;
      a.acc += dt * perSecond;
      while (a.acc >= a.tps) { a.acc -= a.tps; a.i = (a.i + 1) % a.seq.length; }
      show(a);
    });
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  // page-wide balance switch: every value with a mod variant follows it; remembered per viewer
  var modBox = document.getElementById('mod');
  var mod = 'game';
  try { mod = localStorage.getItem('shcWikiMod') || 'game'; } catch (e) { mod = 'game'; }
  function applyMod() {
    [].forEach.call(document.querySelectorAll('.mv'), function (el) {
      el.querySelector('.en').textContent = el.getAttribute('data-' + mod);
      el.querySelector('.de').textContent = el.getAttribute('data-' + mod + '-de') || el.getAttribute('data-' + mod);
    });
  }
  modBox.value = mod;
  modBox.onchange = function () {
    mod = modBox.value;
    try { localStorage.setItem('shcWikiMod', mod); } catch (e) { /* works without it */ }
    applyMod();
  };
  applyMod();
  // page-wide language of the game texts (flags); remembered per viewer
  var lang = 'en';
  try { lang = localStorage.getItem('shcWikiLang') || 'en'; } catch (e) { lang = 'en'; }
  function applyLang() {
    document.body.classList.toggle('lang-de', lang === 'de');
    [].forEach.call(document.querySelectorAll('.flag'), function (f) { f.classList.toggle('on', f.getAttribute('data-lang') === lang); });
  }
  [].forEach.call(document.querySelectorAll('.flag'), function (f) {
    f.onclick = function () {
      lang = f.getAttribute('data-lang');
      try { localStorage.setItem('shcWikiLang', lang); } catch (e) { /* works without it */ }
      applyLang();
    };
  });
  applyLang();
})();
</script>"""


def render_page(sheet_json, out_html):
    """Plain English knowledge page (no plan/decision boxes - Daniel 01.12.2026 19:33: "das ist eigentlich nur wichtig fuer plaene in dem
    fall ist es ja wissen ... ins handbuch bzw. in die wissendatenbank"): title, sources, table of contents, one section per point."""
    d = json.load(io.open(sheet_json, encoding="utf-8"))
    # the sticky build-menu navigation on top (tools/research/wiki_nav.py, Daniel 01.12.2026 20:34)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from wiki_nav import nav_html
    from wiki_viewer import viewer

    vw_css, vw_html, vw_js = viewer()

    sections = {p["titel"]: "s%d" % i for i, p in enumerate(d["punkte"])}
    nav_css, nav_body, nav_js = nav_html(
        os.path.join(os.path.dirname(os.path.abspath(out_html)), "shc_wiki", "ui"), sections
    )
    toc = "".join(
        "<li><a href='#s%d'>%s</a></li>" % (i, esc(p["titel"])) for i, p in enumerate(d["punkte"])
    )
    secs = "".join(
        "<section id='s%d'><h2>%s</h2><p class='src'>%s</p>%s</section>"
        % (i, esc(p["titel"]), esc(p["hint"]), link_parts(p["html"], sections))
        for i, p in enumerate(d["punkte"])
    )
    # built from separate pieces: one %-format over strings joined with + only formats the last piece (bug 01.12.2026 20:5x:
    # "100%%" stayed literal in the CSS once the nav CSS was joined in)
    style = (
        "body{font-family:Segoe UI,Arial,sans-serif;max-width:1200px;margin:0 auto;padding:16px;"
        "background:#fff;color:#111}h1{font-size:22px}h2{font-size:17px;margin-top:28px;border-bottom:1px solid #ccc}.src{color:#555;font-size:12px}"
        "table td,table th{vertical-align:top;text-align:left}pre{background:#f6f6f6;padding:8px}"
        "summary{cursor:pointer;color:#0645ad}summary:hover{text-decoration:underline}"
        ".anim{background-repeat:no-repeat;border:1px solid #ddd;image-rendering:pixelated}"
        ".st{border:1px solid #ccc;border-radius:6px;padding:8px 10px;margin:10px 0}.sthead{margin-bottom:4px}"
        ".dirs{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}.dirs figure{margin:0;text-align:center;font-size:11px;color:#555}"
        ".where{font-size:13px;margin:6px 0 0}.allpics{margin:4px 0}"
        ".stripbox{max-width:100%;overflow-x:auto;border:1px solid #eee}.stripbox img{display:block}"
        "#top{position:fixed;left:0;right:0;bottom:0;z-index:5;background:#1b1712}"
        ".note{font-size:12px;color:#555}.stwhat{margin:2px 0 4px;font-size:13px}details.code summary{font-size:12px;color:#555}"
        ".openbox{border:1px solid #c9a227;background:#fff8e1;border-radius:6px;padding:6px 10px;margin:10px 0;font-size:13px}"
        ".lt2{display:inline-grid}.lt2>span{grid-area:1/1}body:not(.lang-de) .lt2>.de,body.lang-de .lt2>.en{visibility:hidden}"
        "#pops{width:min(640px,calc(100vw - 32px));box-sizing:border-box}"
        ".srow{display:grid;grid-template-columns:150px 1fr;align-items:center;gap:8px;margin:5px 0}.sl{font-weight:600}"
        "#pops{position:fixed;right:16px;bottom:240px;z-index:7;display:flex;flex-direction:column;gap:8px;max-width:640px}"
        ".pop{display:none;position:relative;background:#f4ead2;color:#2b1a0c;"
        "border:3px ridge #8a6a3a;border-radius:6px;padding:10px 14px;font-size:13px;box-shadow:0 4px 18px #0008}.pop.open{display:block}"
        ".pop label{display:block;margin:6px 0}.popx{position:absolute;right:8px;top:4px;cursor:pointer;font-weight:bold}"
        "#speedbar{color:#e8dcc0;padding:6px 16px;font-size:13px;text-align:center}#speedbar input,#speedbar select{background:#fff}"
        "section{scroll-margin-top:12px}.sthead,h3{scroll-margin-top:12px}"
        ".wl{display:flex;gap:16px;align-items:flex-start}.wm{flex:1;min-width:0}"
        ".toc{position:sticky;top:8px;width:230px;flex:0 0 230px;max-height:calc(100vh - 300px);overflow:auto;font-size:12px;"
        "border:1px solid #ccc;border-radius:6px;padding:6px 8px;background:#fafafa}.toc ul{list-style:none;margin:4px 0;padding:0}"
        "body.lang-de .only-en,body:not(.lang-de) .only-de{display:none}.flag{cursor:pointer;border:2px solid transparent;"
        "border-radius:3px;vertical-align:middle;margin:0 2px}.flag{opacity:.35;transition:opacity .1s}.flag:hover{opacity:.8;filter:brightness(1.25)}.flag.on{opacity:1;border-color:#2b1a0c;box-shadow:0 0 0 2px #e0b040}"
        ".toc li.l1{margin-left:10px}.toc li.l2{margin-left:22px;font-size:11px}.toc .td{display:block;font-weight:normal}"
        ".aud{display:inline-flex;align-items:center;gap:4px;margin:2px 8px 2px 0}.aud audio{height:28px}"
        ".toc li{margin:2px 0}.toc a{text-decoration:none;color:#0645ad;display:block}.toc a:hover{background:#eef}"
        # a figure as wide as its picture, the next one flows to its right or into the next row - a fixed max width let the
        # cathedral picture spill over the menu buttons (Daniel 02.12.2026 08:2x: "zu gross und verdraengt ... mach es fliessend")
        ".wlink{font-weight:bold}.wlink::before{content:'→ '}.bld{align-items:flex-end;gap:12px 18px}.bld figure{max-width:none;flex:0 0 auto}"
        ".bld figcaption{max-width:260px;margin:0 auto}.bld img{image-rendering:pixelated;max-width:100%}"
        "@media (max-width:900px){.wl{display:block}.toc{position:static;width:auto}}" + nav_css
    )
    options = "".join("<option value='%d'>%d</option>" % (i, i) for i in range(8))
    speedbar = (
        "<div id='settings' class='pop'><div class='popx' data-close='settings'>&#10005;</div><b>Settings</b>"
        "<div class='srow'><span class='sl'>Language:</span><span>"
        "<svg class='flag' data-lang='en' width='24' height='16' viewBox='0 0 60 40'><title>English</title><rect width='60' height='40' fill='#012169'/><path d='M0 0L60 40M60 0L0 40' stroke='#fff' stroke-width='8'/><path d='M0 0L60 40M60 0L0 40' stroke='#C8102E' stroke-width='3'/><path d='M30 0V40M0 20H60' stroke='#fff' stroke-width='12'/><path d='M30 0V40M0 20H60' stroke='#C8102E' stroke-width='7'/></svg><svg class='flag' data-lang='de' width='24' height='16' viewBox='0 0 5 3'><title>Deutsch</title><rect width='5' height='1' fill='#000'/><rect y='1' width='5' height='1' fill='#D00'/><rect y='2' width='5' height='1' fill='#FFCE00'/></svg></span></div>"
        "<div class='srow'><span class='sl'>Balance:</span><select id='mod'><option value='game'>Base game (exe)</option>"
        "<option value='liga'>Team-Liga 2.0.2 (liga_ai.json)</option></select></div>"
        "<div class='srow'><span class='sl'>Animation playback:</span><span><input id='tps' type='number' min='1' max='200' value='20' "
        "style='width:60px'> <span class='st2'>game ticks per second</span></span></div>"
        "<div class='srow'><span class='sl'>Direction:</span><span><select id='dir'>"
        + options
        + "</select> <span class='st2'>(0-7)</span></span></div>"
        "<div class='srow'><span class='sl' data-de='Spielordner:'>Game folder:</span><span><input id='gamedir' type='text' "
        "style='width:100%;box-sizing:border-box' title='Where the game is installed - used by the picture viewer to show and open "
        "the game files'></span></div>"
        "<div class='srow'><span class='sl'>Animations:</span><span><button type='button' id='openall'>Expand all animations</button> "
        "<button type='button' id='closeall'>Collapse all animations</button></span></div>"
        "<p class='src'><span class='st2'>Playback speed is a viewer setting - the game itself runs 40 ticks per second at its default speed (20 to 90 with + / - in the base game, determineGameTicksToPerform; 10 to 1000 in the Team-Liga, UCP option o_gamespeed); frame order and ticks per picture come from the game code.</span></p></div>"
    )
    head = (
        "<h1>%s</h1><p><b>SAI</b> &middot; %s &middot; built by tools/research/worker_knowledge_sheet.py from "
        "data/research/worker_states/</p><p>%s</p><p class='src'>Request: %s</p><h2>Contents</h2><ol>%s</ol>"
        % (esc(d["titel"]), esc(d["datum"]), esc(d["ergebnis"]), esc(d["aufgabe"]), toc)
    )
    g = german()
    head, secs = g.page(head), g.page(secs)
    # Faenger (review 01.12.2026: "Production at a glance" stood English on the German page while the check said 0): a stacked pair
    # whose German equals the English is a gap too, unless the text needs no German (code names, file paths)
    for en_t, de_t in re.findall(
        r"<span class='en'>([^<]*)</span><span class='de'>([^<]*)</span>", head + secs
    ):
        if (
            en_t == de_t
            and re.search("[A-Za-z]{3}", en_t)
            and g.text(html.unescape(en_t)) != html.unescape(en_t)
        ):
            g.missing.append(html.unescape(en_t) + "  [German = English]")
    # Faenger (06.12.2026: Speerträger, Schleuderer, Kohlebecken, Fallgrube, Lord, Kaserne, Ingenieur - own German words instead of the
    # game's names, each caught only by the checker): de.json "own_words" maps a word we made up to the game's name (cr.tex); any of
    # them in the German text of the page is a gap and lands in de_missing.json like a missing translation
    own = {k: v for k, v in json.load(io.open(os.path.join("data", "research", "shc_wiki", "de.json"),
                                              encoding="utf-8")).get("own_words", {}).items() if not k.startswith("_")}
    # the list itself must not shrink unnoticed (06.12.2026: twice a broad text filter over de.json took an own_words key with it,
    # "Exerzierplatz" and "Assassine"): every key of the last commit must still stand there, else stop
    import subprocess

    committed = subprocess.run(["git", "show", "HEAD:data/research/shc_wiki/de.json"], capture_output=True, encoding="utf-8")
    if committed.returncode == 0:
        lost = [k for k in json.loads(committed.stdout).get("own_words", {}) if not k.startswith("_") and k not in own]
        if lost:
            raise SystemExit("STOP: de.json own_words lost %d key(s) of the last commit: %s" % (len(lost), ", ".join(lost)))
    own_hits = []
    # German texts stand in the de spans and, for Liga texts, in data-...de attributes (final checker 06.12.2026)
    for de_t in re.findall(r"<span class='de'>([^<]*)</span>", head + secs) + re.findall(r"data-[a-z-]*de='([^']*)'", head + secs):
        for word, right in own.items():
            # "re:..." keys are a regex (for words with an allowed use, e.g. the dog name "Lord Bellheim"), the rest plain words
            pat = word[3:] if word.startswith("re:") else re.escape(word)
            if re.search(r"(?<![A-Za-zÄÖÜäöüß])" + pat, html.unescape(de_t)):
                g.missing.append("own word '%s' instead of the game name: %s  [in: %s]" % (word, right, html.unescape(de_t)[:80]))
                own_hits.append(word)
    print("German: %d texts of ours still only in English" % len(g.missing))
    io.open(
        os.path.join("data", "research", "shc_wiki", "de_missing.json"), "w", encoding="utf-8"
    ).write(json.dumps(sorted(set(g.missing)), ensure_ascii=False, indent=0))
    if own_hits:
        # the check stops the build instead of only listing (checker 06.12.2026: "Treffer landen nur in de_missing.json")
        raise SystemExit("STOP: %d made-up German word(s) on the page (de.json own_words): %s - see de_missing.json" % (
            len(own_hits), ", ".join(sorted(set(own_hits)))))
    page = (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,"
        "initial-scale=1'><title>Stronghold Crusader Wiki</title><style>"
        + style
        + vw_css
        + "</style></head><body><div id='top'>"
        + speedbar
        + nav_body
        + "</div>"
        + head
        + secs
        + vw_html
        + PLAYER_JS
        + nav_js
        + vw_js
        + "</body></html>"
    )
    io.open(out_html, "w", encoding="utf-8").write(page)
    print(out_html, len(page))


if __name__ == "__main__":
    if sys.argv[1] == "page":
        render_page(sys.argv[2], sys.argv[3])
    else:
        main(*sys.argv[1:])
