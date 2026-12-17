"""Part 7 of the SHC wiki, game area 'Karte und Rohstoffe' (Daniel 07.12.2026 19:07 list item 4 "Karte und Rohstoffe: Vorkommen,
fruchtbarer Boden, Oasen"; 11.12.2026 "Ja, Bereich 4"): the ground kinds of the map and what can stand on them, what a farm, iron
mine, pitch rig and quarry need under them, and how far from the enemy and the castle a building may stand.

Facts: data/research/shc_wiki/map_rules.json (code lines read by hand, 11.12.2026). Ground names: cr.tex group 8 (map editor);
messages: cr.tex group 77. Height limits and rock / marsh / moat per building are on each building's page (building_properties.py).
"""

import io
import json
import os

DATA = os.path.join("data", "research", "shc_wiki")
RULES = os.path.join(DATA, "map_rules.json")
LIGA_FUNCS = ["005037b0", "004f9a60", "0041cc70", "00410ee0", "004fbc30"]  # source: the functions map_rules.json cites
# (004fbc30 = getCastleBuildRangeForMapSize); code_abgleich.txt line 2: all 4581 functions compared, none of these differ
ABGLEICH = os.path.join("data", "research", "auge_plan", "lauf_s_20261103", "code_abgleich.json")
CODE_DE = [("lines", "Zeilen"), ("line", "Zeile"), (" and ", " und "), ("fail reasons", "Fehlergründe"), ("straight to the field check",
           "direkt zur Feldprüfung"), ("no assignment to LogicLayer; searched", "keine Zuweisung an LogicLayer; gesucht"), ("text", "Text"), ("by the checker", "laut Prüfer"), ("names", "Namen"), ("also", "ebenso"), ("signpost distance", "Wegweiser-Abstand"), ("walls", "Mauern")]


def code_de(code):
    for a, b in CODE_DE:
        code = code.replace(a, b)
    return code


def items(rules, ui):
    return "<ul>%s</ul>" % "".join(
        "<li>%s</li>" % ui("%s (%s)" % (r["en"], r["code"]), "%s (%s)" % (r["de"], code_de(r["code"]))) for r in rules)


def points(h):
    """The map part: one page section."""
    r = json.load(io.open(RULES, encoding="utf-8"))
    ui, gt, esc = h["ui"], h["gt"], h["esc"]
    en, de = h["cr_en"](r["names_group"]), h["cr_de"](r["names_group"])
    rows = ""
    for g in r["ground"]:
        i = g["entry"]
        if i >= len(en) or i >= len(de) or not en[i]:
            raise SystemExit("map_section: no ground name at cr.tex %d/%d" % (r["names_group"], i))
        rows += "<tr><td>%s</td><td><code>%s</code></td><td>%s</td></tr>" % (
            gt(en[i], de[i]), esc(g["bit"]), ui("%s (%s)" % (g["en"], g["code"]), "%s (%s)" % (g["de"], code_de(g["code"]))))
    table = ("<div style='overflow-x:auto'><table border='1' cellpadding='4' style='border-collapse:collapse;font-size:13px'>"
             "<tr><th>%s</th><th>%s</th><th>%s</th></tr>%s</table></div>" % (
                 ui("Ground (map editor name)", "Boden (Name im Karteneditor)"), ui("Bit in the code", "Bit im Code"),
                 ui("What it means for building", "Was das fürs Bauen heißt"), rows))
    ab = json.load(io.open(ABGLEICH, encoding="utf-8"))
    changed = sorted(e["funktion"] for e in ab if e["adresse"] in LIGA_FUNCS)
    liga = (ui("Team-Liga: none of the functions named here differ in the running Liga game (code_abgleich of 04.11.2026, all 4581 "
               "functions compared); the placement tables (height limits, rock / marsh / moat per building, "
               "0x5B7F50-0x5B8B58) are unchanged too (daten_abgleich.txt has no range there, checked 17.12.2026).",
               "Team-Liga: keine der hier genannten Funktionen weicht im laufenden Liga-Spiel ab (code_abgleich vom 04.11.2026, alle "
               "4581 Funktionen verglichen); auch die Platzierungs-Tabellen (Höhengrenzen, Fels / Sumpf / Graben je Gebäude, "
               "0x5B7F50-0x5B8B58) sind unverändert (daten_abgleich.txt hat dort keinen Bereich, geprüft 17.12.2026).") if not changed else
            ui("Team-Liga: changed in the running game: %s - not evaluated." % ", ".join(changed),
               "Team-Liga: im laufenden Spiel geändert: %s - nicht ausgewertet." % ", ".join(changed)))
    html = ("<p>%s</p><h3>%s</h3>%s<h3>%s</h3>%s<h3>%s</h3>%s<p>%s</p><p>%s</p>%s") % (
        ui("The ground of the map decides what can be built where: deposits (iron, pitch, boulders), fertile ground and oases for "
           "farms, and the distance to the enemy and to the own castle. Read from the game code, each rule with its code lines; "
           "the game's own messages are quoted. Height limit and rocks / marsh / moat per building: on each building's page.",
           "Der Boden der Karte entscheidet, was wo gebaut werden kann: Vorkommen (Eisen, Pech, Felsblöcke), fruchtbarer Boden und "
           "Oasen für Farmen und der Abstand zum Feind und zur eigenen Burg. Aus dem Spielcode gelesen, jede Regel mit ihren "
           "Codezeilen; die Meldungen des Spiels sind zitiert. Höhengrenze und Felsen / Sumpf / Graben je Gebäude: auf der Seite "
           "jedes Gebäudes."),
        ui("Ground kinds", "Bodenarten"), table,
        ui("Deposits, fertile ground and oases", "Vorkommen, fruchtbarer Boden und Oasen"), items(r["deposits"], ui),
        ui("Distance to the enemy and the castle", "Abstand zum Feind und zur Burg"), items(r["distance"], ui),
        liga,
        ui("Not read yet: how the map editor lays ground and rocks (setTerrain, placeRock), the drought event (on the woodcutter's page), "
           "and how a farm lays out its fields.",
           "Noch nicht gelesen: wie der Karteneditor Boden und Felsen legt (setTerrain, placeRock), das Dürre-Ereignis (auf der Seite "
           "der Holzfällerhütte) und wie eine Farm ihre Felder anlegt."),
        h["src"](RULES))
    return [{"titel": "7. Map and resources: ground, deposits, fertile land, distances",
             "hint": "map_rules.json (read 11.12.2026; tools/research/map_section.py)", "html": html, "rat": ""}]
