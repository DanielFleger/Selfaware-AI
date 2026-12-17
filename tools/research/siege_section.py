"""Part 9 of the SHC wiki, game area 'Belagerung im Ganzen' (Daniel 07.12.2026 19:07 list item 6 "Lebenspunkte und Reparatur von
Mauern, Türmen und Toren an einer Stelle; bisher steht das verstreut"; 12.12.2026 "Ja, Bereich 6"): health of the castle parts,
close-combat and missile damage to them, repair - in one place, with links to what parts 2, 3 and 5 already say.

Facts: data/research/shc_wiki/siege_rules.json (code read 12.12.2026), siege_values.json (tools/research/siege_values.py), building
records data/research/shc_wiki/buildings/*.json (health base / Liga). Names: building names as in the fire part (fire_section.building_names),
unit names as in part 3 (recruit_tables.json, else cr.tex 88).
"""

import glob
import io
import json
import os

DATA = os.path.join("data", "research", "shc_wiki")
RULES = os.path.join(DATA, "siege_rules.json")
VALUES = os.path.join(DATA, "siege_values.json")
UNIT_GROUP = 88  # source: cr.tex group 88 = unit names by unit type (unit_sections.py names(), the fallback after recruit_tables)
CODE_DE = [("lines", "Zeilen"), ("line", "Zeile"), (" and ", " und "), ("assembly", "Assembler"), ("else", "sonst"),
           ("own team", "eigenes Team"), ("trebuchet", "Tribok"), ("catapult", "Katapult"), ("mangonel", "Mange"),
           ("read 12.12.2026: 1 at types", "gelesen 12.12.2026: 1 bei den Typen"), ("part 3", "Teil 3"), ("part 2", "Teil 2"),
           ("by the checker", "laut Prüfer"), ("only for blows that pass TRUE, as close combat does - not tunnels", "nur bei Schlägen, die TRUE übergeben, wie der Nahkampf - nicht bei Tunneln"), ("tiles 0-8", "Felder 0-8"), ("frames", "Bilder"), ("rewritten code at", "umgeschriebener Code bei"), ("gives the crossbowman no building values", "gibt dem Armbrustschützen keine Gebäude-Werte"), (" at 0", " bei 0"), ("wall MOV", "Mauer MOV"), ("on DAT_", "auf DAT_"),
           ("gatehouse tiles", "Torhaus-Felder"), ("gatehouses, wooden gate", "Torhäuser, Holztor"), ("towers", "Türme"),
           ("panel", "Panel"), ("passes 0", "übergibt 0"), ("brush table", "Pinsel-Tabelle"), ("only the health table", "nur die Lebenspunkte-Tabelle"),
           ("rubble", "Schutt"), ("Liga rewrite", "Liga-Umschreibung"), ("gives the same values", "ergibt dieselben Werte"),
           ("ram:", "Sturmbock:")]


def code_de(code):
    for a, b in CODE_DE:
        code = code.replace(a, b)
    return code


def items(rules, ui):
    return "<ul>%s</ul>" % "".join(
        "<li>%s</li>" % ui("%s (%s)" % (r["en"], r["code"]), "%s (%s)" % (r["de"], code_de(r["code"]))) for r in rules)


def table(head, rows):
    th = "".join("<th>%s</th>" % x for x in head)
    tb = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in row) for row in rows)
    return ("<div style='overflow-x:auto'><table border='1' cellpadding='4' style='border-collapse:collapse;font-size:13px'>"
            "<tr>%s</tr>%s</table></div>" % (th, tb))


def points(h):
    """The siege part: one page section."""
    from fire_section import building_names

    r = json.load(io.open(RULES, encoding="utf-8"))
    v = json.load(io.open(VALUES, encoding="utf-8"))
    ui, gt = h["ui"], h["gt"]
    recs = {}
    for f in glob.glob(os.path.join(DATA, "buildings", "*.json")):
        d = json.load(io.open(f, encoding="utf-8"))
        recs[(d.get("code") or {}).get("building_type")] = d
    rows = []
    kind_txt = {"fort": ui("fortification value", "Befestigungs-Wert"), "wall": ui("wall value, every blow", "Mauer-Wert, jeder Schlag")}
    for t in r["health_types"]:
        ov = r.get("names_override", {}).get(str(t))
        if ov:
            en, de = [h["cr_en"](ov[0])[ov[1]].strip()], [h["cr_de"](ov[0])[ov[1]].strip()]
        else:
            en, de, _ = building_names([t], h)
        hp = r.get("extra_health", {}).get(str(t)) or (recs.get(t) or {}).get("health") or {}
        base = str(hp["game"]) if hp.get("has_health") else ui("none", "keine")
        liga = str(hp["liga"]) if hp.get("liga") is not None else "-"
        if t == 49:
            liga += " " + ui("(does not act)", "(wirkt nicht)")
        kind = kind_txt.get(r.get("melee_kind", {}).get(str(t)), "-")
        rows.append([gt(en[0], de[0]), base, liga, kind])
    t_hp = table([ui("Castle part", "Burgteil"), ui("Health (base game)", "Lebenspunkte (Grundspiel)"),
                  ui("Team-Liga", "In der Team-Liga"), ui("Close combat uses", "Nahkampf nimmt")], rows)
    rec = json.load(io.open(os.path.join(DATA, "recruit_tables.json"), encoding="utf-8"))
    rnames = {x["type"]: x for rows_ in rec["pages"].values() for x in rows_}
    u_en, u_de = h["cr_en"](UNIT_GROUP), h["cr_de"](UNIT_GROUP)

    def unit(ty):
        x = rnames.get(ty)
        if x and x["name_source"] != "no game text found":
            return gt(x["name"]["en"], x["name"]["de"])
        if ty < len(u_en) and u_en[ty]:
            return gt(u_en[ty].strip(), u_de[ty].strip())
        raise SystemExit("siege_section: no unit name for type %d" % ty)

    def liga_cell(base, lg):
        """No Liga key = the rebalancer writes nothing there = the base value."""
        return ui("same", "gleich") if lg is None or lg == base else str(lg)

    mrows = []
    for u in v["units"] + r.get("extra_units", []):
        lg = u["liga"]
        mrows.append([unit(u["type"]), str(u["building"]), str(u["fortification"]), str(u["wall"]),
                      liga_cell(u["building"], lg.get("buildingDamage")), liga_cell(u["fortification"], lg.get("fortificationDamage")),
                      liga_cell(u["wall"], lg.get("wallDamage"))])
    t_melee = table([ui("Unit", "Einheit"), ui("Building", "Gebäude"), ui("Tower (fortification)", "Turm (Befestigung)"),
                     ui("Wall and gatehouse", "Mauer und Torhaus"), ui("Liga: building", "Liga: Gebäude"),
                     ui("Liga: tower", "Liga: Turm"), ui("Liga: wall and gatehouse", "Liga: Mauer und Torhaus")], mrows)
    srows = []
    for m in r["missiles"]:
        srows.append([unit(m["type"]), str(m["direct"]), "-" if m["around"] is None else str(m["around"]),
                      liga_cell(m["direct"], m["liga_direct"]), "-" if m["around"] is None else liga_cell(m["around"], m["liga_around"])])
    t_missile = table([ui("Siege engine", "Belagerungsgerät"), ui("Damage to what it hits", "Schaden am Ziel"),
                       ui("Damage around", "Schaden ringsum"), ui("Liga: at the target", "Liga: am Ziel"),
                       ui("Liga: around", "Liga: ringsum")], srows)
    html = ("<p>%s</p><h3>%s</h3>%s%s<p class='note'>%s</p><h3>%s</h3>%s%s<p class='note'>%s</p><h3>%s</h3>%s%s<h3>%s</h3>%s"
            "<p>%s</p>%s") % (
        ui("Everything about a siege in one place: how much the castle parts take, who does how much damage to them, and how they "
           "are repaired. Read from the game code and the game file; each rule names its source.",
           "Alles zur Belagerung an einer Stelle: wie viel die Burgteile aushalten, wer ihnen wie viel Schaden macht und wie man sie "
           "repariert. Aus Spielcode und Spieldatei gelesen; jede Regel nennt ihre Quelle."),
        ui("How much the castle parts take", "Wie viel die Burgteile aushalten"), t_hp, items(r["health_rules"], ui),
        ui("'Fortification' in the code = gatehouses and towers (%s); gatehouses still take the wall value, because their fields carry "
           "the wall bit." % r["fortification_types"]["source"],
           "„Befestigung“ im Code = Torhäuser und Türme (%s); Torhäuser nehmen trotzdem den Mauer-Wert, weil ihre Felder das Mauer-Bit "
           "tragen." % code_de(r["fortification_types"]["source"])),
        ui("Close combat against buildings, fortifications and walls", "Nahkampf gegen Gebäude, Befestigungen und Mauern"),
        items(r["melee_rules"], ui), t_melee,
        ui("Base values: immediates in each unit's update function, found with the byte patterns of the UCP module rebalancer 1.1.3 "
           "and named by function (siege_values.json); Team-Liga: liga_ai.json units (the rebalancer writes them over these bytes). Crossbowman: "
           "UpdateCrossbowman lines 521-535.",
           "Grundspiel-Werte: feste Zahlen in der Ablauf-Funktion jeder Einheit, gefunden mit den Bytemustern des UCP-Moduls "
           "rebalancer 1.1.3 und je Funktion benannt (siege_values.json); Team-Liga: liga_ai.json units (der Rebalancer schreibt sie "
           "über diese Bytes). Armbrustschütze: UpdateCrossbowman Zeilen 521-535."),
        ui("Siege engines", "Belagerungsgeräte"), items(r["missile_rules"], ui), t_missile,
        ui("Repairing", "Reparieren"), items(r["repair_rules"], ui),
        ui("Not read yet: siege engines and siege towers move by move (how a siege tower docks is in part 3).",
           "Noch nicht gelesen: Belagerungsgeräte und Belagerungstürme Zug um Zug (wie ein Belagerungsturm andockt, steht in Teil 3)."),
        h["src"](RULES) + " " + h["src"](VALUES))
    return [{"titel": "9. Siege as a whole: health, damage, repair",
             "hint": "siege_rules.json, siege_values.json (read 12.12.2026; tools/research/siege_section.py, siege_values.py)",
             "html": html, "rat": ""}]
