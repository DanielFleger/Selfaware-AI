"""Part 8 of the SHC wiki, game area 'Spielablauf' (Daniel 07.12.2026 19:07 list item 5 "Spielablauf: Startwaren und Startgold, Sieg
und Niederlage, Kampagne"; 12.12.2026 "weitermachen"): start goods and start gold by game type and advantage, how a skirmish ends,
and the win / lose conditions the map editor offers.

Facts: data/research/shc_wiki/game_rules.json (code lines and exe tables read by hand, 12.12.2026). Names: cr.tex group 2 (goods,
entry = goods index), 241 (game types, advantage), 4 (Starting goods), 199 (editor conditions).
"""

import io
import json
import os

DATA = os.path.join("data", "research", "shc_wiki")
RULES = os.path.join(DATA, "game_rules.json")
TRAILS = os.path.join(DATA, "trails.json")
LORD_GROUP, LORD_FIRST, LORD_STEP = 79, 239, 9  # source: cr.tex 79/239 + 9 x (lord - 1) = short lord name (ai_rules.json lord_names)
UNIT_GROUP = 88  # source: cr.tex group 88 = unit names by unit type (unit_sections.py names(), the fallback after recruit_tables)
TRAIL_TITLES = {"crusader": 1, "warchest": 51, "extreme": 81}  # source: cr.tex 245/1-50, 51-80, 81-100 in record order (12.12.2026)
GOODS_GROUP = 2  # source: cr.tex group 2 'Goods types', entry = goods index (2 Wood ... 15 Gold ... 24 Metal Armor), read 12.12.2026
CODE_DE = [("lines", "Zeilen"), ("line", "Zeile"), (" and ", " und "), ("default advantage", "Vorgabe-Vorteil"),
           ("by the checker", "laut Prüfer"), ("counted down each call", "je Aufruf heruntergezählt"),
           ("weekly", "wöchentlich"), ("countdown", "Zähler"), ("no text at 3", "kein Text bei 3"), ("not evaluated mission by mission",
           "nicht Mission für Mission ausgewertet"), ("popularity", "Beliebtheit"), ("default and range", "Vorgabe und Bereich"),
           ("key", "Taste"), ("texts", "Texte"), ("assembly", "Assembler"), ("troops 0x", "Truppen 0x"), ("per cent", "Prozent"),
           ("game type", "Spieltyp"), ("lord x 3", "Burgherr x 3"), ("advantage", "Vorteil"), ("unit order", "Einheiten-Reihenfolge"),
           ("same in UCP", "ebenso im UCP-Modul"), ("table:", "Tabelle:"), ("records in", "Datensätze in"), ("lord = AI number",
           "Burgherr = KI-Nummer"), ("number + 1", "Nummer + 1"), ("reader of the skirmish list", "Leser der Gefecht-Liste"),
           ("unit switch", "Einheiten-Zuordnung"), ("place 7 skipped", "Platz 7 übersprungen"), ("same order in the builder-mode branch",
           "gleiche Reihenfolge im Aufbaumodus-Zweig"), ("titles", "Titel"), ("index", "Index"), ("its last line names the columns",
           "die letzte Zeile nennt die Spalten"), ("waiting month", "Wartemonat"), ("name", "Name")]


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


def troop_cell(counts, units, unit_name):
    parts = [(n, unit_name(units[i]["type"])) for i, n in enumerate(counts) if n and i < len(units)]
    return parts


def extra(r, h, pair, gt, ui):
    """Start troops, Crusader Trails and missions 16-20 (Daniel 12.12.2026 "Erst Bereich 5 fertig")."""
    t = json.load(io.open(TRAILS, encoding="utf-8"))
    rec = json.load(io.open(os.path.join(DATA, "recruit_tables.json"), encoding="utf-8"))
    rnames = {x["type"]: x for rows in rec["pages"].values() for x in rows}
    u_en, u_de = h["cr_en"](UNIT_GROUP), h["cr_de"](UNIT_GROUP)

    def unit_name(ty):
        x = rnames.get(ty)
        if x and x["name_source"] != "no game text found":
            return x["name"]["en"], x["name"]["de"]
        if ty < len(u_en) and u_en[ty]:
            return u_en[ty].strip(), u_de[ty].strip()
        raise SystemExit("game_section: no unit name for type %d" % ty)

    def lord(k):
        return pair((LORD_GROUP, LORD_FIRST + LORD_STEP * (k - 1)))

    def joined(parts):
        if not parts:
            return "-"
        return gt(", ".join("%d %s" % (n, p[0]) for n, p in parts), ", ".join("%d %s" % (n, p[1]) for n, p in parts))

    units = t["troop_units"]
    rows = {}
    for x in t["troops"]:
        rows.setdefault(x["lord"], {})[x["startLevels"]] = x
    trs = []
    for lk in list(range(1, 17)) + [18, 19]:
        if lk not in rows:
            continue
        if lk <= 16:
            label = gt(*lord(lk))
        else:
            label = ui("Human, European lord", "Mensch, europäischer Burgherr") if lk == 18 else ui(
                "Human, Arabian lord", "Mensch, arabischer Burgherr")
        cells = [label]
        for s_ in (1, 2, 3):
            x = rows[lk].get(s_)
            if not x:
                cells.append("-")
                continue
            cells.append(joined(troop_cell(x["base"], units, unit_name)))
        trs.append(cells)
    t_troops = table([ui("Lord", "Burgherr"), gt(*pair((241, 0))), gt(*pair((241, 1))), gt(*pair((241, 2)))], trs)
    out = "<h3>%s</h3>%s%s<p class='note'>%s</p>" % (
        ui("Start troops in a skirmish", "Starttruppen im Gefecht"),
        items([r["troops_rule"]], ui), t_troops,
        ui("Row 17 of the table also holds numbers but LaunchSkirmishGame never picks it (lord 1-16, human 18 or 19). Team-Liga: the "
           "UCP module aiSwapper writes each Liga AI character's own start troops (its character.json) into this table, all 20 "
           "places - which values apply depends on the character set in ucp-config.yml, so there is no fixed Liga table here.",
           "Zeile 17 der Tabelle enthält auch Zahlen, LaunchSkirmishGame wählt sie aber nie (Burgherr 1-16, Mensch 18 oder 19). "
           "Team-Liga: das UCP-Modul aiSwapper schreibt die eigenen Starttruppen jedes Liga-KI-Charakters (seine character.json) in "
           "diese Tabelle, alle 20 Plätze - welche Werte gelten, hängt am eingestellten Charakter in ucp-config.yml, darum steht hier "
           "keine feste Liga-Tabelle."))
    out += "<h3>%s</h3>%s" % (gt(*pair((242, 1))), items([r["trail_rule"]], ui))
    # no game name was found for the 30-game and the Extreme trail (checker 12.12.2026: 0 hits in cr.tex) - shown by the game's own
    # first title and the number of games
    labels = {"crusader": ("50 games", "50 Spiele"), "warchest": ("30 games", "30 Spiele"), "extreme": ("20 games, Extreme",
                                                                                                   "20 Spiele, Extreme")}
    for key, games in t["trails"].items():
        grows = []
        for g in games:
            title = pair((245, TRAIL_TITLES[key] + g["nr"] - 1))
            foes = [lord(a) for a in g["ai"] if a]
            grows.append([str(TRAIL_TITLES[key] + g["nr"] - 1), gt(*title), "<code>%s</code>" % h["esc"](g["map"] or "-"), gt(*pair((241, g["startLevels"] - 1))),
                          str(g["fairness"]), gt(", ".join(f[0] for f in foes), ", ".join(f[1] for f in foes)) if foes else "-"])
        first = pair((245, TRAIL_TITLES[key]))
        out += "<details><summary>%s</summary>%s</details>" % (ui("%s ... (%s)" % (first[0], labels[key][0]),
                                                                  "%s ... (%s)" % (first[1], labels[key][1])), table(
            [ui("No.", "Nr."), ui("Title", "Titel"), ui("Map file", "Kartendatei"), ui("Game type", "Spieltyp"),
             ui("Advantage", "Vorteil"), ui("Computer lords", "Computer-Burgherren")], grows))
    out += "<p class='note'>%s</p>" % ui("No. = the title's entry in group 245, as the game counts it.",
                                         "Nr. = Eintrag des Titels in Gruppe 245, so wie das Spiel zählt.")
    mn = r["missions_name"]
    out += "<h3>%s</h3><p>%s</p><ul>%s</ul>" % (gt(*pair((8, 313))), ui("%s (%s)" % (mn["en"], mn["code"]), "%s (%s)" % (mn["de"],
                                                                                                             code_de(mn["code"]))),
                                        "".join("<li>%s</li>" % ui("%d: %s (%s)" % (m["nr"], m["en"], m["code"]),
                                                                   "%d: %s (%s)" % (m["nr"], m["de"], code_de(m["code"])))
                                                for m in r["missions"]))
    return out


def points(h):
    """The game flow part: one page section."""
    r = json.load(io.open(RULES, encoding="utf-8"))
    ui, gt = h["ui"], h["gt"]

    def pair(gi):
        g, i = gi
        en, de = h["cr_en"](g), h["cr_de"](g)
        if i >= len(en) or i >= len(de) or not en[i]:
            raise SystemExit("game_section: no text at cr.tex %d/%d" % (g, i))
        return en[i].strip(), de[i].strip()

    def name(gi):
        return gt(*pair(gi))

    order = r["goods_order"]

    def goods(d):
        """One cell from one pair of texts: separate language spans side by side leave the hidden language's width as a gap."""
        parts = [(n, pair((GOODS_GROUP, order.index(k)))) for k, n in d.items() if n]
        if not parts:
            return "-"
        return gt(", ".join("%d %s" % (n, p[0]) for n, p in parts), ", ".join("%d %s" % (n, p[1]) for n, p in parts))

    sg = r["start_goods"]
    rows = [[name(t["label"]), goods(t["goods"]), goods(t["liga"]) if t["liga"] else ui("same", "gleich")] for t in sg["types"]]
    t_goods = table([ui("Game type", "Spieltyp"), name((4, 0)), ui("Team-Liga (running game)", "Team-Liga (laufendes Spiel)")], rows)
    gold = r["start_gold"]
    adv = [pair(a) for a in gold["advantage_labels"]]
    # the game shows 'Human Advantage' below 3 and 'Computer Advantage' above, no text at 3 (0042a480 lines 63-76, checker 12.12.2026)
    steps = [gt(*adv[0]), gt(*adv[0]), ui("default", "Vorgabe"), gt(*adv[1]), gt(*adv[1])]
    grow = []
    for row in gold["rows"]:
        for k, (hm, cp) in enumerate(row["pairs"]):
            lg = row["liga"][k] if row["liga"] else None
            liga = ("%d / %d" % tuple(lg)) if lg and lg != [hm, cp] else ui("same", "gleich")
            grow.append([name(row["label"]), "%d - %s" % (k + 1, steps[k]), "%d / %d" % (hm, cp), liga])
    t_gold = table([ui("Game type", "Spieltyp"), ui("Advantage", "Vorteil"), ui("Gold human / computer", "Gold Mensch / Computer"),
                    ui("Team-Liga (running game)", "Team-Liga (laufendes Spiel)")], grow)
    ec = r["editor_conditions"]
    cp = [pair((ec["group"], i)) for i in ec["entries"]]
    win, lose = pair((ec["group"], ec["win"])), pair((ec["group"], ec["lose"]))
    conds = gt("; ".join(x[0] for x in cp) + " - " + win[0] + " / " + lose[0], "; ".join(x[1] for x in cp) + " - " + win[1] + " / " +
               lose[1])
    html = ("<p>%s</p><h3>%s</h3>%s%s<p class='note'>%s</p>%s<p class='note'>%s</p><h3>%s</h3>%s<h3>%s</h3><p>%s</p><p>%s</p>%s") % (
        ui("How a game starts and ends: start goods and start gold by game type and advantage, how a skirmish is won or lost, and "
           "which conditions the map editor offers. Read from the game code and the game file; each rule names its source.",
           "Wie ein Spiel beginnt und endet: Startgüter und Startgold nach Spieltyp und Vorteil, wie ein Gefecht gewonnen oder "
           "verloren wird und welche Bedingungen der Karteneditor anbietet. Aus Spielcode und Spieldatei gelesen; jede Regel nennt "
           "ihre Quelle."),
        ui("Start goods and start gold", "Startgüter und Startgold"), items(r["start_rules"], ui), t_goods,
        ui(sg["source"] + ". Team-Liga: " + sg["liga_source"], sg["source"].replace("read", "gelesen").replace("copied in", "kopiert in").replace("lines", "Zeilen").replace(
               "by the game type", "nach Spieltyp") + ". Team-Liga: " + sg["liga_source"].replace("file", "Datei").replace(
               "memory", "Speicher").replace("lines", "Zeilen").replace("both in the block of the normal game",
                                                                         "beide im Block des normalen Spiels")),
        t_gold,
        ui(gold["source"] + ". On an Extreme Crusader Trail x 3. Team-Liga: " + gold["liga_source"],
           gold["source"].replace("read", "gelesen").replace("pairs human, computer", "Paare Mensch, Computer").replace(
               "lines", "Zeilen").replace("assembly", "Assembler") + ". Auf einem Extreme-Kreuzzugsmarsch x 3. Team-Liga: " + gold["liga_source"].replace("file", "Datei").replace(
               "memory", "Speicher").replace("line", "Zeile").replace("normal game, advantage", "normales Spiel, Vorteil")),
        ui("How a game ends", "Wie ein Spiel endet"), items(r["end_rules"], ui) + extra(r, h, pair, gt, ui),
        ui("What the map editor offers", "Was der Karteneditor anbietet"),
        ui("Conditions for the events of a scenario (names from the game; 'Goods Acquired' comes with a goods name): ",
           "Bedingungen für die Ereignisse eines Szenarios (Namen aus dem Spiel; „Güter herangeschafft“ steht mit einem Warennamen): ")
        + conds + ". " +
        ui("They are checked only in single player (campaign and single missions), never in a skirmish or multiplayer game; how each "
           "one is checked: not read (" + ec["source"] + ").",
           "Geprüft werden sie nur im Einzelspieler (Kampagne und Einzelmissionen), nie im Gefecht oder Mehrspieler-Spiel; wie jede "
           "einzelne geprüft wird: nicht gelesen (" + ec["source"].replace("shows group", "zeigt Gruppe").replace(
               "for the buttons", "für die Knöpfe").replace("buttons", "Knöpfe").replace("all show text 113 plus a goods name",
                                                                                          "zeigen alle Text 113 und einen Warennamen")
           .replace("lines", "Zeilen").replace("by the checker", "laut Prüfer").replace("checked only in", "geprüft nur in")
           .replace(" and ", " und ") + ")."),
        ui("Not read yet: the mission score (computeMissionCompletionScore @ 004bde40), the trail start dates (filled at run time), "
           "and missions 16-20 state by state.",
           "Noch nicht gelesen: die Missionswertung (computeMissionCompletionScore @ 004bde40), die Startdaten der Märsche (werden "
           "erst zur Laufzeit gefüllt) und die Missionen 16-20 Zustand für Zustand."),
        h["src"](RULES))
    return [{"titel": "8. Game flow: start goods, start gold, how a game ends",
             "hint": "game_rules.json (read 12.12.2026; tools/research/game_section.py)", "html": html, "rat": ""}]
