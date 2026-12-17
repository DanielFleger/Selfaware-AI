"""Parts 11 and 12 of the SHC wiki: game areas 'Taktiken' and 'Funfacts' (Daniel 07.12.2026 19:03 "Auf deiner liste fehlt noch
Taktiken: -Stacking -Seasoning Funfacts (z.B: den Extra baumodus siege that, was passiert wenn man gewissen dinge im spiel macht
z.B: wenn man bei einem ki gegner den eingang versperrt reißt er seine außenwirtschaft ab etc."; 14.12.2026 "Das Wiki soll heute
fertig werden"). Facts: data/research/shc_wiki/tactics_rules.json and funfacts_rules.json (code read 14.12.2026, measurements
named at each rule). The apple tree stages are at the apple farm, disease in part 10, the AI's weekly removal also in part 6 -
linked, not repeated in full.
"""

import io
import json
import os

DATA = os.path.join("data", "research", "shc_wiki")
TACTICS = os.path.join(DATA, "tactics_rules.json")
FUNFACTS = os.path.join(DATA, "funfacts_rules.json")
CODE_DE = [("and the arrow paths", "und die Wege der Pfeile"), ("free tile and 1.71", "freies Feld und 1,71"), ("lines", "Zeilen"), ("line", "Zeile"), (" and ", " und "), ("only spearmen measured", "nur Lanzenträger gemessen"),
           ("loop ends at the first unit for which", "die Schleife endet bei der ersten Einheit, für die"),
           ("returns TRUE", "TRUE liefert"), ("returns FALSE for clouds", "liefert FALSE für Wolken"), ("diagonal directions", "schräge Richtungen"), ("directions", "Richtungen"),
           ("on the page at the apple farm", "auf der Seite bei der Apfelplantage"), ("no orchard or owner check", "keine Prüfung von Plantage oder Besitzer"),
           ("distance below", "Abstand unter"), ("the farmer's own position", "der eigene Standort des Bauern"), ("below 4", "unter 4"),
           ("read in the code", "im Code gelesen"), ("a new tree starts with a counter of 0 to 31, so the groups can be up to 31 updates apart",
           "ein neuer Baum beginnt mit einem Zähler von 0 bis 31, die Gruppen können also bis zu 31 Durchläufe auseinander liegen"),
           ("no measurement in", "keine Messung in"), ("of 93 instructions", "von 93 Befehlen"), ("after the search loop", "nach der Suchschleife"),
           ("from the campground's path area", "vom Wegebereich des Lagerfeuers aus"), ("locked gate", "verschlossenes Tor"),
           ("kept types: table", "bleibende Typen: Tabelle"), ("read from the exe", "aus der exe gelesen"), ("part 6", "Teil 6"),
           ("mode name", "Name des Modus"), ("by the checker", "laut Prüfer"), ("must be set on neighbour tiles", "muss auf Nachbarfeldern gesetzt sein"),
           ("return at the first hit", "Rücksprung beim ersten Treffer"), ("team check", "Team-Prüfung"),
           ("the table at", "die Tabelle bei"),
           ("of 676 instructions", "von 676 Befehlen"), ("the gap reckoned with", "die Lücke nachgerechnet mit"),
           ("all entrance tiles tried", "alle Eingangsfelder versucht"), ("which update functions set the mark: 29 functions",
           "welche Ablauf-Funktionen den Merker setzen: 29 Funktionen"), ("must be 0, also", "muss 0 sein, ebenso"), ("(menu)", "(Menü)"),
           ("advert text", "Werbetext"), ("recounted by me", "selbst nachgezählt"), ("checked by me", "selbst geprüft"),
           ("both read from the exe", "beide aus der exe gelesen"), ("and in no range of the Liga data diff", "und in keinem Bereich des Liga-Datenabgleichs"),
           ("curve type 0 in", "Bahnart 0 in"), ("keeps it", "behält es"), ("speeds:", "Tempo:"), ("with the table", "mit der Tabelle"),
           ("instead of", "statt"), ("stage lengths", "Stufenlängen"), ("part at the apple farm", "Teil bei der Apfelplantage"),
           ("ox, catapult, trebuchet, mangonel, siege tent, cow, siege tower, ram, shield, ballista", "Ochse, Katapult, Tribok, Mange, Belagerungszelt, Kuh, Belagerungsturm, Sturmbock, Schild, Balliste"),
           ("setters counted in the export", "Setzer im Export gezählt"), ("table 0x", "Tabelle 0x"), (" at 0", " bei 0")]


def code_de(code):
    for a, b in CODE_DE:
        code = code.replace(a, b)
    return code


def items(rules, ui):
    return "<ul>%s</ul>" % "".join(
        "<li>%s</li>" % ui("%s (%s)" % (r["en"], r["code"]), "%s (%s)" % (r["de"], code_de(r["code"]))) for r in rules)


def points(h):
    """Part 11 (tactics) and part 12 (fun facts)."""
    ui = h["ui"]
    t = json.load(io.open(TACTICS, encoding="utf-8"))
    f = json.load(io.open(FUNFACTS, encoding="utf-8"))
    tac = ("<p>%s</p><h3>%s</h3>%s<h3>%s</h3>%s<p>%s</p>%s") % (
        ui("Two tactics of experienced players, with what the game code says about them.",
           "Zwei Taktiken erfahrener Spieler, mit dem, was der Spielcode dazu sagt."),
        ui("Stacking: many units on one tile", "Stacking: viele Einheiten auf einem Feld"), items(t["stacking"], ui),
        ui("Seasoning: apple orchards in turns", "Seasoning: Apfelplantagen im Wechsel"), items(t["seasoning"], ui),
        ui("%s (%s)" % (t["liga"]["en"], t["liga"]["code"]), "%s (%s)" % (t["liga"]["de"], code_de(t["liga"]["code"]))),
        h["src"](TACTICS))
    fun = "<p>%s</p>%s%s" % (
        ui("Surprising things the game does - each read from the code.",
           "Überraschendes, was das Spiel tut – jedes aus dem Code gelesen."), items(f["facts"], ui), h["src"](FUNFACTS))
    return [{"titel": "11. Tactics: stacking and seasoning", "hint": "tactics_rules.json (read 14.12.2026; tools/research/tactics_section.py)",
             "html": tac, "rat": ""},
            {"titel": "12. Fun facts", "hint": "funfacts_rules.json (read 14.12.2026; tools/research/tactics_section.py)",
             "html": fun, "rat": ""}]
