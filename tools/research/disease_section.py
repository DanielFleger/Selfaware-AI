"""Part 10 of the SHC wiki, game area 'Krankheit' (Daniel 07.12.2026 19:07 list item 7 "wie Seuchen entstehen und sich
ausbreiten"; 14.12.2026 "bitte weitermachen danke. Das Wiki soll heute fertig werden"): what a disease cloud does, who is safe,
how healers protect and cure, how long a cloud lives. Where the clouds come from is already on the apothecary page (part 2,
buildings_spec.json note) and the plague event's popularity penalty in part 4 - linked here, not repeated.

Facts: data/research/shc_wiki/disease_rules.json (code read 14.12.2026). Unit names as in part 9 (recruit_tables.json, else
cr.tex group 88).
"""

import io
import json
import os

DATA = os.path.join("data", "research", "shc_wiki")
RULES = os.path.join(DATA, "disease_rules.json")
UNIT_GROUP = 88  # source: cr.tex group 88 = unit names by unit type (unit_sections.py names(), the fallback after recruit_tables)
CODE_DE = [("lines", "Zeilen"), ("line", "Zeile"), (" and ", " und "), ("assembly", "Assembler"),
           ("the counter velocityUnk waits below", "der Zähler velocityUnk wartet unter"),
           ("a new direction every 0-63 steps", "eine neue Richtung alle 0-63 Schritte"), ("own tile", "eigenes Feld"),
           ("8 neighbours", "8 Nachbarn"), ("16 tiles of the table", "16 Felder der Tabelle"),
           ("read from the exe: the border of the 5 x 5 square", "aus der exe gelesen: der Rand des 5 x 5-Quadrats"),
           ("minus 50 at distance 2", "minus 50 bei Abstand 2"), ("building types", "Gebäudetypen"), ("the keeps", "die Bergfriede"),
           ("height difference below", "Höhenunterschied unter"), ("calls only", "ruft nur"), ("for clouds", "für Wolken auf"),
           ("above 799", "über 799"), ("called through the table at", "aufgerufen über die Tabelle bei"),
           ("how often it runs per game tick is not read", "wie oft sie je Spieltakt läuft, ist nicht gelesen"),
           ("game mode", "Spielmodus"), ("value 0 in the GameMode enum of types.json", "Wert 0 in der Aufzählung GameMode von types.json"),
           ("from updateEntities @", "aus updateEntities @"), ("which processGameTick @ 0045cd10 calls", "das processGameTick @ 0045cd10 aufruft"), ("the only write in the export", "der einzige Schreiber im Export"), ("below", "unter"), ("picture", "Bild"), ("called through the function table at", "aufgerufen über die Funktionstabelle bei"), ("entry 22 at", "Eintrag 22 bei"), ("once per tick by the checker", "einmal je Takt laut Prüfer"), ("by the checker", "laut Prüfer"), ("which fields carry these bits", "welche Felder diese Bits tragen"), ("difference below", "Unterschied unter"), ("new direction", "neue Richtung"), ("the 1/8 step", "der 1/8-Schritt"), ("healers inside the apothecary and dying healers count too", "Heiler in der Apotheke und sterbende Heiler zählen mit"), ("the mark unitID_healer is written only in", "der Vermerk unitID_healer wird nur geschrieben in"), ("one writer at", "ein Schreiber bei"), ("back to 0", "zurück auf 0"), ("has 4 Liga differences outside the cloud loops", "hat 4 Liga-Abweichungen außerhalb der Wolken-Schleifen"), ("differs only from", "weicht erst ab"), (" on, ", " ab, "), ("the cloud branch", "der Wolken-Zweig"),
           ("is unchanged", "ist unverändert"), ("differs at", "weicht ab bei"), ("entry jump", "Sprung am Anfang"),
           ("the tables", "die Tabellen"), ("lie in no range of", "liegen in keinem Bereich von"),
           ("counts the living healers of the hurt unit's owner", "zählt die lebenden Heiler des Besitzers der verletzten Einheit"),
           ("cleared in", "geleert in"), ("per healer in", "je Heiler in"), ("the apothecary panel shows healers x 20, at most 60",
           "das Fenster der Apotheke zeigt Heiler x 20, höchstens 60"), ("table at", "Tabelle bei"),
           ("one 4-byte value per unit type, 0 means no damage; read from the exe", "ein 4-Byte-Wert je Einheitentyp, 0 heißt kein Schaden; aus der exe gelesen"),
           ("checked in", "geprüft in"), ("rings:", "Ringe:")]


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
    """The disease part: one page section."""
    r = json.load(io.open(RULES, encoding="utf-8"))
    ui, gt = h["ui"], h["gt"]
    rec = json.load(io.open(os.path.join(DATA, "recruit_tables.json"), encoding="utf-8"))
    rnames = {x["type"]: x for rows_ in rec["pages"].values() for x in rows_}
    u_en, u_de = h["cr_en"](UNIT_GROUP), h["cr_de"](UNIT_GROUP)

    def unit(ty):
        x = rnames.get(ty)
        if x and x["name_source"] != "no game text found":
            return x["name"]["en"], x["name"]["de"]
        if ty < len(u_en) and u_en[ty]:
            return u_en[ty].strip(), u_de[ty].strip()
        raise SystemExit("disease_section: no unit name for type %d" % ty)

    d = r["damage"]
    # the code: value * percent / 100, integer division (processEntityDamageToUnit lines 96-111)
    rows = []
    for label, base in [(ui("on the cloud's own tile", "auf dem Feld der Wolke"), d["center"]),
                        (ui("on the %d tiles around it" % d["ring1_tiles"], "auf den %d Feldern darum" % d["ring1_tiles"]), d["ring1"]),
                        (ui("on the %d tiles of the next ring" % d["ring2_tiles"], "auf den %d Feldern des nächsten Rings" % d["ring2_tiles"]),
                         d["ring2"])]:
        rows.append([label] + [str(base * f["percent"] // 100) for f in r["healer_factor"]])
    head = [ui("Where the unit stands", "Wo die Einheit steht")] + [
        ui("%s healer%s" % (f["healers"], "" if f["healers"] == 1 else "s"), "%s Heiler" % f["healers"]) if f["healers"] < 3 else ui("3 or more healers", "3 und mehr Heiler")
        for f in r["healer_factor"]]
    t_dmg = table(head, rows)
    names = [unit(t) for t in r["immune_types"]]
    seen, en, de = set(), [], []
    for n in names:
        if n[0] not in seen:
            seen.add(n[0])
            en.append(n[0])
            de.append(n[1])
    immune = gt(", ".join(en), ", ".join(de))
    html = ("<p>%s</p><h3>%s</h3>%s<p class='note'>%s</p>%s<h3>%s</h3><p>%s</p><p class='note'>%s</p><h3>%s</h3>%s<p>%s</p><p>%s</p>%s") % (
        ui("What a disease cloud does, who is safe from it, and how healers protect and cure. Where the clouds come from (cows thrown "
           "by catapults and trebuchets, a newly placed cesspit, the plague event of a scenario) is on the apothecary page; the plague "
           "event's popularity penalty is in part 4.",
           "Was eine Seuchenwolke macht, wer vor ihr sicher ist und wie Heiler schützen und heilen. Woher die Wolken kommen (von "
           "Katapulten und Triboken geworfene Kühe, eine neu gesetzte Jauchegrube, das Pest-Ereignis eines Szenarios), steht bei der "
           "Apotheke; der Beliebtheits-Abzug des Pest-Ereignisses steht in Teil 4."),
        ui("Damage per hit", "Schaden je Treffer"), t_dmg,
        ui("Health points per hit, by how many healers the hurt unit's owner has. %s" % d["source"],
           "Lebenspunkte je Treffer, nach der Zahl der Heiler beim Besitzer der verletzten Einheit. %s" % code_de(d["source"])),
        items(r["rules"], ui),
        ui("Units that disease does not hurt", "Einheiten, denen Seuchen nichts tun"), immune,
        ui("Also unit types %s (no game name). %s %s" % (", ".join(map(str, r["immune_nameless"])), r["immune_nameless_note"]["en"],
                                                          r["immune_source"]),
           "Dazu die Einheitentypen %s (ohne Spielnamen). %s %s" % (", ".join(map(str, r["immune_nameless"])),
                                                                   r["immune_nameless_note"]["de"], code_de(r["immune_source"]))),
        ui("How long a cloud lives and how healers cure it", "Wie lange eine Wolke lebt und wie Heiler sie heilen"),
        items(r["cloud_rules"], ui),
        ui("%s (%s)" % (r["liga"]["en"], r["liga"]["code"]), "%s (%s)" % (r["liga"]["de"], code_de(r["liga"]["code"]))),
        ui("Not read by me: the map edge, the 1/8 step, which fields carry the safe bits and that dying healers count - these "
           "stand as 'by the checker'.",
           "Nicht selbst gelesen: der Kartenrand, der 1/8-Schritt, welche Felder die sicheren Bits tragen und dass sterbende Heiler "
           "mitzählen – diese stehen als „laut Prüfer“ da."),
        h["src"](RULES))
    return [{"titel": "10. Disease: clouds, healers, who is safe",
             "hint": "disease_rules.json (read 14.12.2026; tools/research/disease_section.py)",
             "html": html, "rat": ""}]
