"""Part 5 of the SHC wiki, game area 'Feuer' (Daniel 07.12.2026 19:07 list item 2, 19:12 "ja"): which buildings burn, what
starts a fire, what a burning building suffers and how a fire is put out. Facts: data/research/shc_wiki/fire_rules.json (code
lines read by hand, 07.12.2026). Spreading, damage to units (with the Liga value), pitch ditches, killing pits and the engineer's
pitch pot are in part 3 (unit_sections.py, anchor units-fire) - linked here, not repeated.

Building names: the game's own words from cr.tex - the build-menu hover text of the building type (the same route as the page's
navigation, wiki_nav.game_name), else group 78 'This was a ...' whose entry is the building type (parade grounds, campground).
"""

import io
import json
import os
import re

DATA = os.path.join("data", "research", "shc_wiki")
RULES = os.path.join(DATA, "fire_rules.json")
RUBBLE_GROUP = 78  # source: cr.tex group 78 holds "This was a <building>" with the building type as entry (78/53 parade ground,
# 78/55 campground, 78/92 burning stake - read 07.12.2026)
PARADEGROUND5 = 59  # source: types.json BuildingType enum BT_PARADEGROUND5 = 59; cr.tex 78/59 is only "59" (read 07.12.2026)


def building_names(types, h):
    """English and German game names of building types, in the order given, each name once."""
    from wiki_nav import game_name

    bt = json.load(io.open(os.path.join(DATA, "building_types.json"), encoding="utf-8"))["by_building_type"]
    menu = json.load(io.open(os.path.join(DATA, "build_menu.json"), encoding="utf-8"))
    btn = {i["mapper_name"]: i for g in menu["groups"].values() for i in g}
    texts = {"lookup": json.load(io.open(os.path.join(DATA, "text_message_lookup.json"), encoding="utf-8"))["rows"],
             "en": h["cr_en"], "de": h["cr_de"]}
    en, de, placeholders = [], [], []
    for t in types:
        mapper = (bt.get(str(t)) or {}).get("mapper_name")
        # an empty mapper name matched the ruins button ("Ruins" for the parade grounds, 07.12.2026) - only real mappers count
        item = btn.get(mapper) if mapper else None
        n = game_name(item, texts) if item else None
        if not n or not n["en"]:
            ge, gd = h["cr_en"](RUBBLE_GROUP), h["cr_de"](RUBBLE_GROUP)
            if t >= len(ge) or t >= len(gd) or not ge[t]:
                raise SystemExit("fire_section: no game name for building type %d" % t)
            if not ge[t].startswith("This was"):
                if t != PARADEGROUND5:
                    raise SystemExit("fire_section: building type %d has no name in cr.tex group %d" % (t, RUBBLE_GROUP))
                # cr.tex 78/59 is only the placeholder "59" (BT_PARADEGROUND5) - named in the note, not in the list
                placeholders.append((t, ge[t]))
                continue
            n = {"en": re.sub(r"^This was an? ", "", ge[t]).rstrip("."),
                 "de": re.sub(r"^Dies war eine?r? ", "", gd[t]).rstrip(".")}
        if n["en"] not in en:
            en.append(n["en"])
            de.append(n["de"])
    return en, de, placeholders


CODE_DE = [("is called only from", "wird nur aufgerufen von"), ("called only from", "nur aufgerufen von"),
           ("called from", "aufgerufen von"), ("read by the checker", "vom Prüfer gelesen"), ("the well: not read",
           "der Brunnen: nicht gelesen"), ("workers of the water pot", "Arbeiter des Wassertrogs"), ("distance limit",
           "Entfernungsgrenze"), ("reachability check", "Prüfung der Erreichbarkeit"), ("health table at", "Lebenspunkte-Tabelle bei"),
           ("is 0 for types", "ist 0 für die Typen"), ("factor 0 returns before any fire", "Faktor 0 kehrt vor jedem Feuer zurück"),
           ("lines", "Zeilen"), ("line", "Zeile"), (" and ", " und "), (" at 0", " bei 0")]


def menu_types(listed, skip):
    """Building types with a build-menu button that are in none of the listed groups (they never burn: factor 0)."""
    bt = json.load(io.open(os.path.join(DATA, "building_types.json"), encoding="utf-8"))["by_building_type"]
    menu = json.load(io.open(os.path.join(DATA, "build_menu.json"), encoding="utf-8"))
    btn = {i["mapper_name"] for g in menu["groups"].values() for i in g}
    return sorted(int(t) for t, v in bt.items()
                  if v.get("mapper_name") and v["mapper_name"] in btn and int(t) not in listed and int(t) not in skip)


def code_de(code):
    for a, b in CODE_DE:
        code = code.replace(a, b)
    return code


def table(head, rows):
    """Header cells are ready two-language HTML (the sheet's rtable would translate plain English heads once more)."""
    th = "".join("<th>%s</th>" % x for x in head)
    tb = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in row) for row in rows)
    return ("<div style='overflow-x:auto'><table border='1' cellpadding='4' style='border-collapse:collapse;font-size:13px'>"
            "<tr>%s</tr>%s</table></div>" % (th, tb))


def items(rules, h):
    ui = h["ui"]
    return "<ul>%s</ul>" % "".join(
        "<li>%s</li>" % ui("%s (%s)" % (r["en"], r["code"]), "%s (%s)" % (r["de"], code_de(r["code"]))) for r in rules)


def points(h):
    """The fire part: one page section."""
    r = json.load(io.open(RULES, encoding="utf-8"))
    ui, gt = h["ui"], h["gt"]
    rows, holes = [], []
    listed = {t for g in r["flammability"]["groups"] for t in g["types"]}
    for g in r["flammability"]["groups"]:
        types = g["types"] or (menu_types(listed, g.get("types_skip", [])) if g.get("types_from_menu") else [])
        if types:
            en, de, ph = building_names(types, h)
            holes += ph
            names = gt(", ".join(en), ", ".join(de))
        else:
            names = "-"
        rows.append([str(g["factor"]), names, ui(g["en"], g["de"])])
    t_flam = table([ui("Factor", "Faktor"), ui("Buildings (game names)", "Gebäude (Namen im Spiel)"), ui("What it means", "Was das heißt")],
                    rows)
    link = ("<p>%s</p>" % ui(
        "Further fire starters - slaves, the fire ballista, a destroyed oil smelter, embers, pitch ditches and the engineer's "
        "pitch pot - and how fire spreads from field to field, how much it hurts units (base game and Team-Liga) and killing "
        "pits: in part 3, section 'damage that does not come from units' (link below).",
        "Weitere Feuerquellen - Sklaven, die Feuerballiste, ein zerstörter Pechkessel, Glut, Pechgräben und der Pechtopf des "
        "Baumeisters - und wie Feuer von Feld zu Feld springt, wie sehr es Einheiten schadet (Grundspiel und Team-Liga) und "
        "Mörderlöcher: in Teil 3, Abschnitt „Schaden, der nicht von Einheiten kommt“ (Link unten).")) + "<p><a href='#units-fire'>%s</a></p>" % ui("to part 3: fire and traps", "zu Teil 3: Feuer und Fallen")
    liga = ui("Team-Liga: the fire rules on this page are the same. The code comparison of the running Liga game (04.11.2026, "
              "code_abgleich.json) changes values next to them: building damage of other missiles (the fire ballista's 10 "
              "stays), slave blows on buildings that cannot burn (8 -> 1), fire damage to units (part 3) and the AI fire "
              "ballista's search radius (52 -> 37). The UCP option o_firecooldown is off, so the cooldown stays 2000.",
              "Team-Liga: die Feuerregeln dieser Seite sind dieselben. Der Code-Abgleich des laufenden Liga-Spiels (04.11.2026, "
              "code_abgleich.json) ändert Werte daneben: Gebäudeschaden anderer Geschosse (die 10 der Feuerballiste bleiben), "
              "Sklavenschläge auf Gebäude, die nicht brennen können (8 -> 1), den Feuerschaden an Einheiten (Teil 3) und den "
              "Suchradius der KI-Feuerballiste (52 -> 37). Die UCP-Einstellung o_firecooldown ist aus, die Sperrzeit bleibt "
              "also 2000.")
    html = ("<p>%s</p><h3>%s</h3>%s<p class='note'>%s</p><h3>%s</h3>%s%s<h3>%s</h3>%s<h3>%s</h3>%s<p>%s</p>%s") % (
        ui("Fire in Stronghold Crusader: which buildings can burn, what sets them on fire, what a burning building suffers "
           "and how a fire is put out. Read from the game code; each rule names its code lines.",
           "Feuer in Stronghold Crusader: welche Gebäude brennen können, was sie anzündet, was ein brennendes Gebäude "
           "erleidet und wie ein Feuer gelöscht wird. Aus dem Spielcode gelesen; jede Regel nennt ihre Codezeilen."),
        ui("Which buildings burn", "Welche Gebäude brennen"), t_flam,
        ui(r["flammability"]["source"], code_de(r["flammability"]["source"])) + "".join(
            "; " + ui(g["source_extra"], code_de(g["source_extra"])) for g in r["flammability"]["groups"] if g.get("source_extra"))
        + "".join(
            "<br>" + ui("Building type %d has only the placeholder '%s' as its name in cr.tex (group %d); by the code it is the "
                        "fifth parade ground (BT_PARADEGROUND5)." % (t, txt, RUBBLE_GROUP),
                        "Gebäudetyp %d hat in cr.tex (Gruppe %d) nur den Platzhalter „%s“ als Namen; laut Code ist er der "
                        "fünfte Paradeplatz (BT_PARADEGROUND5)." % (t, RUBBLE_GROUP, txt)) for t, txt in holes),
        ui("What starts a fire", "Was ein Feuer auslöst"), items(r["starts"], h), link,
        ui("A burning building", "Ein brennendes Gebäude"), items(r["buildings"]["rules"] + r["spread"]["rules"], h),
        ui("Putting it out", "Löschen"), items(r["extinguish"]["rules"], h),
        liga, h["src"](RULES))
    return [{"titel": "5. Fire: what burns, what lights it, putting it out",
             "hint": "fire_rules.json (read 07.12.2026, corrected after the checker 11.12.2026; tools/research/fire_section.py)", "html": html, "rat": ""}]
