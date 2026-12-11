"""Part 6 of the SHC wiki, game area 'KI-Gegner' (Daniel 07.12.2026 19:07 list item 3 "wie die Computer-Burgherren bauen, handeln,
rekrutieren und angreifen"; 11.12.2026 "mache sofort bereich 3 ki gegner"): when a computer lord acts, how it builds, sets taxes,
trades, recruits, judges its strength and picks whom to attack, and the character values of the 16 lords.

Facts: data/research/shc_wiki/ai_rules.json (code lines read by hand, 11.12.2026); values: data/research/shc_wiki/ai_lords.json
(tools/research/ai_lords.py, code checked against vanilla.json of UCP aicloader, 0 mismatches). Lord names: cr.tex group 79.
"""

import io
import json
import os

DATA = os.path.join("data", "research", "shc_wiki")
RULES = os.path.join(DATA, "ai_rules.json")
LORDS = os.path.join(DATA, "ai_lords.json")
# the values the rules above name, shown first in the table (the rest follows in struct order)
MAIN = ["CriticalPopularity", "LowestPopularity", "HighestPopularity", "TaxesMin", "TaxesMax", "DoubleRationsFoodThreshold",
        "BuildInterval", "ResourceRebuildDelay", "PopulationPerFarm", "MaxFarms", "PopulationPerWoodcutter", "MaxWoodcutters",
        "PopulationPerQuarry", "MaxQuarries", "PopulationPerIronmine", "MaxIronmines", "PopulationPerPitchrig", "MaxPitchrigs",
        "Farm1", "MaxFood", "MaxWood", "MaxStone", "MaxEquipment", "MaxBeer", "MaxResourceOther", "MaxResourceVariance",
        "TradeAmountEquipment", "RecruitGoldThreshold", "RecruitInterval", "RecruitIntervalWeak", "RecruitIntervalStrong",
        "DefTotal", "DefWalls", "DefUnit1", "RaidUnit1", "AttForceRandom", "TargetChoice"]
CODE_DE = [("lines", "Zeilen"), ("line", "Zeile"), (" and ", " und "), ("per lord slot", "je Burgherren-Platz"),
           ("the skipped block", "der übersprungene Block"), ("by the checker", "laut Prüfer"),
           (" at 0", " bei 0"), ("jumps over the calls", "springt über die Aufrufe"), ("then", "dann"),
           ("counter set to 1", "Zähler auf 1"), ("per day, building only from ResourceRebuildDelay on", "je Tag, gebaut wird erst ab ResourceRebuildDelay"),
           ("tree count", "Baumzählung"), ("pause index", "Pausen-Zähler"), ("pause", "Pause"), ("scale", "Skala"),
           ("= human", "= Mensch")]


def code_de(code):
    for a, b in CODE_DE:
        code = code.replace(a, b)
    return code


def items(rules, ui):
    return "<ul>%s</ul>" % "".join(
        "<li>%s</li>" % ui("%s (%s)" % (r["en"], r["code"]), "%s (%s)" % (r["de"], code_de(r["code"]))) for r in rules)


def lord_names(r, h):
    n = r["lord_names"]
    en, de = h["cr_en"](n["group"]), h["cr_de"](n["group"])
    out = []
    for k in range(16):
        i = n["first"] + n["step"] * k
        if i >= len(en) or i >= len(de) or not en[i]:
            raise SystemExit("ai_section: no lord name at cr.tex %d/%d" % (n["group"], i))
        out.append((en[i], de[i]))
    return out


def value_cell(f, k):
    lab = f["labels"][k]
    return "%s" % lab if lab is not None else str(f["values"][k])


def lord_table(lords, names, gt, ui, esc):
    fields = lords["fields"]
    by_ucp = {f["ucp"]: f for f in fields}
    missing = [m for m in MAIN if m not in by_ucp]
    if missing:
        raise SystemExit("ai_section: fields %s not in ai_lords.json" % missing)
    head = "<tr><th>%s</th>%s</tr>" % (ui("Value (UCP name)", "Wert (UCP-Name)"),
                                        "".join("<th>%s</th>" % gt(e, d) for e, d in names))

    def rows(fs):
        return "".join("<tr><td><code>%s</code></td>%s</tr>" % (esc(f["ucp"]), "".join(
            "<td><code>%s</code></td>" % esc(value_cell(f, k)) for k in range(16))) for f in fs)

    main = rows([by_ucp[m] for m in MAIN])
    rest = rows([f for f in fields if f["ucp"] not in MAIN])
    style = "<div style='overflow-x:auto'><table border='1' cellpadding='3' style='border-collapse:collapse;font-size:12px'>"
    return (style + head + main + "</table></div><details><summary>%s</summary>" % ui(
        "all %d values of the 16 lords" % len(fields), "alle %d Werte der 16 Burgherren" % len(fields))
        + style + head + rest + "</table></div></details>")


def points(h):
    """The AI part: one page section."""
    r = json.load(io.open(RULES, encoding="utf-8"))
    lords = json.load(io.open(LORDS, encoding="utf-8"))
    ui, gt, esc = h["ui"], h["gt"], h["esc"]
    names = lord_names(r, h)
    note = ui("Values with a name (farm kind, unit, target choice ...) are shown by their UCP name; the code holds a number for each. "
              "Read from setAICParameters_01..16 (setInitialAIC @ 004d18b0 lines 7-23) and checked field by field against vanilla.json "
              "of the UCP module aicloader-1.1.2: 0 differences.",
              "Werte mit Namen (Farmart, Einheit, Zielwahl ...) stehen mit ihrem UCP-Namen da; im Code ist es je eine Zahl. Gelesen "
              "aus setAICParameters_01..16 (setInitialAIC @ 004d18b0 Zeilen 7-23) und Feld für Feld gegen vanilla.json des "
              "UCP-Moduls aicloader-1.1.2 geprüft: 0 Abweichungen.")
    secs = [("When a computer lord acts", "Wann ein Computer-Burgherr handelt", "timing"),
            ("Building", "Bauen", "build"),
            ("Taxes and rations", "Steuern und Rationen", "taxes"),
            ("Trading", "Handeln", "trade"),
            ("Recruiting", "Anwerben", "recruit"),
            ("Strength, mood and what it recruits for", "Stärke, Stimmung und wofür er anwirbt", "state"),
            ("Whom it attacks", "Wen er angreift", "attack")]
    body = "".join("<h3>%s</h3>%s" % (ui(en, de), items(r[key], ui)) for en, de, key in secs)
    html = ("<p>%s</p>%s<h3>%s</h3>%s<p class='note'>%s</p><h3>%s</h3>%s<p>%s</p>%s") % (
        ui("How the computer lords build, trade, recruit and attack - read from the game code, each rule with its code lines. "
           "The names in capitals (BuildInterval, DefTotal ...) are the character values of each lord; the table below has them "
           "for all 16.",
           "Wie die Computer-Burgherren bauen, handeln, anwerben und angreifen - aus dem Spielcode gelesen, jede Regel mit ihren "
           "Codezeilen. Die Namen wie BuildInterval oder DefTotal sind die Charakterwerte jedes Burgherrn; die Tabelle unten hat "
           "sie für alle 16."),
        body,
        ui("The 16 lords and their values", "Die 16 Burgherren und ihre Werte"), lord_table(lords, names, gt, ui, esc), note,
        ui("Team-Liga", "In der Team-Liga"), items(r["liga"], ui),
        ui("Not read yet: siege engines and tunnels, raids in detail, sorties, patrols, the AIV castle plans themselves, how the "
           "AI answers a human ally's requests, the food buying plan (setFoodBuyPlan), how building materials get onto the buying "
           "list, when a woodcutter hut is torn down, and the condition 'short of supplies'.",
           "Noch nicht gelesen: Belagerungsgeräte und Tunnel, Überfälle im Einzelnen, Ausfälle, Rundgänge, die AIV-Burgpläne "
           "selbst, wie die KI auf Bitten eines menschlichen Verbündeten antwortet, der Nahrungs-Einkaufsplan (setFoodBuyPlan), "
           "wie Baustoffe auf die Einkaufsliste kommen, wann eine Holzfällerhütte abgerissen wird und die Bedingung „fehlen "
           "Vorräte“."),
        h["src"](RULES) + " " + h["src"](LORDS))
    return [{"titel": "6. AI lords: how they build, trade, recruit and attack",
             "hint": "ai_rules.json, ai_lords.json (read 11.12.2026; tools/research/ai_section.py, ai_lords.py)", "html": html,
             "rat": ""}]
