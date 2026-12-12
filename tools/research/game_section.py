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
GOODS_GROUP = 2  # source: cr.tex group 2 'Goods types', entry = goods index (2 Wood ... 15 Gold ... 24 Metal Armor), read 12.12.2026
CODE_DE = [("lines", "Zeilen"), ("line", "Zeile"), (" and ", " und "), ("default advantage", "Vorgabe-Vorteil"),
           ("by the checker", "laut Prüfer"), ("counted down each call", "je Aufruf heruntergezählt"),
           ("weekly", "wöchentlich"), ("countdown", "Zähler"), ("no text at 3", "kein Text bei 3"), ("not evaluated mission by mission",
           "nicht Mission für Mission ausgewertet"), ("popularity", "Beliebtheit"), ("default and range", "Vorgabe und Bereich"),
           ("key", "Taste"), ("texts", "Texte")]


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
        ui("How a game ends", "Wie ein Spiel endet"), items(r["end_rules"], ui),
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
        ui("Not read yet: the Crusader Trail (50 linked games: order, settings per game), the course of missions 16-20 one by one, "
           "the start troop table number by number, and the mission score (computeMissionCompletionScore @ 004bde40).",
           "Noch nicht gelesen: der Kreuzzugsmarsch (50 zusammenhängende Spiele: Reihenfolge, Einstellungen je Spiel), der Ablauf der "
           "Missionen 16-20 im Einzelnen, die Starttruppen-Tabelle Zahl für Zahl und die Missionswertung "
           "(computeMissionCompletionScore @ 004bde40)."),
        h["src"](RULES))
    return [{"titel": "8. Game flow: start goods, start gold, how a game ends",
             "hint": "game_rules.json (read 12.12.2026; tools/research/game_section.py)", "html": html, "rat": ""}]
