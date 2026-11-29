# -*- coding: utf-8 -*-
"""Sheet: everything that can be built or placed in Siege That, with its price (#367). Daniel 29.11.2026 17:48: "kannst du mir eine
ausführliche liste an kosten bauen für alles was mit in Siege that bauen oder setzten kann?"

Sources: the cost table read from the running game (DAT_BuildingsState 0x00F98520 + buildingCosts 0x18C7D4, 110 x 5 ints,
data/research/siegethat_kosten_20261129/building_costs_memory.json) and the fixed prices in getBuildingCost 0x0040C5F0
(spiel_050.txt, marked "nachgebaut"). In Siege That the build menu asks getBuildingCost for stone and gold only
(renderCurrentlyDisplayedTextConstructionCost 0x004F4F60 sets wood, pitch and iron to 0).

Call: PYTHONPATH=src python -m selfaware.tools.analysis.siege_that_costs_sheet <costs.json> <out.html>
"""

import html
import io
import json
import sys

# getBuildingCost 0x0040C5F0: fixed gold prices in Siege That (units and small things)
FIXED = [
    # German names: only from cr.tex (troop list "Lanzenträger ... Ritter", siege list "Mange, Katapult, Tribok,
    # Belagerungsturm, Sturmbock, Tragbarer Schild"; matched by list order). "" = word not found in cr.tex (Daniel 17:57)
    ("M_MAPPER_PEOPLE_ARCHERS", "Bogenschütze", 12), ("M_MAPPER_PEOPLE_SPEARMEN", "Lanzenträger", 8),
    ("M_MAPPER_PEOPLE_PIKEMEN", "Pikenier", 20), ("M_MAPPER_PEOPLE_MACEMEN", "Streitkolbenkämpfer", 20),
    ("M_MAPPER_PEOPLE_XBOWMEN", "Armbrustschütze", 20), ("M_MAPPER_PEOPLE_TUNNELERS", "Tunnelgräber", 20),
    ("M_MAPPER_PEOPLE_SWORDSMEN", "Schwertkämpfer", 40), ("M_MAPPER_PEOPLE_KNIGHTS", "Ritter", 40),
    ("M_MAPPER_PEOPLE_LADDERMEN", "Leiterträger", 1), ("M_MAPPER_PEOPLE_ENGINEERS", "", 30),
    ("M_MAPPER_PEOPLE_MONKS", "Mönche", 10), ("M_MAPPER_MOAT", "Burggraben (je Feld)", 1),
    ("M_MAPPER_PITCH_DITCH", "Pechgraben (je Feld)", 2), ("M_MAPPER_KILLING_PIT", "", 5),
    ("M_MAPPER_BRAZIER", "", 5),
]
# same function: these read the gold column of the table; checked in the exe's jump table 18:00 (ram reads entry 83,
# siege tower 82)
FROM_TABLE = [("M_MAPPER_PEOPLE_CATAPULTS", "Katapult", 80), ("M_MAPPER_PEOPLE_TREBUCHETS", "Tribok", 81),
              ("M_MAPPER_MANGONEL", "Mange", 86), ("M_MAPPER_BALLISTA", "Balliste", 87),
              ("M_MAPPER_PEOPLE_PORTABLE_SHIELDS", "Tragbarer Schild", 84), ("M_MAPPER_PEOPLE_SIEGE_TOWERS", "Belagerungsturm", 82),
              ("M_MAPPER_PEOPLE_BATTERING_RAMS", "Sturmbock", 83), ("M_MAPPER_PEOPLE_ARAB_BALLISTA", "", 54)]
# checked in the game today (screenshot Daniel 17:24, Lauf 2 17:47, Lauf 4 17:27)
SEEN = {7: "dein Bild 17:24: 60 Gold", 30: "dein Bild: 15 Gold", 31: "dein Bild: 35 Gold", 32: "dein Bild: 15 Gold",
        33: "dein Bild: 15 Gold", 80: "Lauf 2: Zelt kostete 150 Gold + 10 Stein (normales Spiel)",
        77: "Lauf 2: 35 Stein (normales Spiel)"}
GERMAN = {7: "Jägerstand", 30: "Getreidefarm", 31: "Hopfenfarm", 32: "Obstgarten", 33: "Käserei"}


def build(rows):
    by_type = {r["type"]: r for r in rows}
    css = """:root{--bg:#f6f4ef;--karte:#fff;--text:#1d1d1b;--leise:#6b6b66;--linie:#e2ded5;--akzent:#2f6f5e;--gruen:#2e8b57}
@media (prefers-color-scheme:dark){:root{--bg:#17181a;--karte:#212326;--text:#ecebe6;--leise:#a3a29c;--linie:#34363a;--akzent:#6fc1a8}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,Segoe UI,sans-serif}
main{max-width:980px;margin:0 auto;padding:24px 16px 60px}h1{font-size:1.5rem;margin:0 0 4px}h2{font-size:1.15rem;margin:26px 0 8px;color:var(--akzent)}
.kopf{color:var(--leise);font-size:.9rem}.karte{background:var(--karte);border:1px solid var(--linie);border-radius:10px;padding:12px 14px;margin:10px 0}
.tab{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.92rem}td,th{border-bottom:1px solid var(--linie);padding:5px 6px;text-align:left}
td.z{text-align:right;font-variant-numeric:tabular-nums}tr:hover td{background:var(--bg)}code{font-size:.86em}
.ok{color:var(--gruen);font-weight:600}input{width:100%;padding:8px;border:1px solid var(--linie);border-radius:8px;background:var(--karte);color:var(--text);font:inherit;margin:6px 0}"""
    out = ["<!doctype html><html lang='de'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>",
           "<title>Siege That Kosten</title><style>%s</style></head><body><main>" % css,
           "<h1>Siege That – was kostet was</h1>",
           "<div class='kopf'>SAI · #367 · Erstellt 29.11.2026 17:54, Stand 18:01 (Berlin) · Team-Liga-Instanz · Kostentabelle aus dem laufenden Spiel gelesen</div>",
           "<h2>Wie Siege That rechnet</h2><div class='karte'>",
           "<b>Es gibt nur zwei Währungen: Stein und Gold</b>, beide als Budget („Verfügbare Güter“), nicht im Lager. Das Baumenü fragt "
           "<code>getBuildingCost</code> nur nach Stein und Gold; Holz, Pech und Eisen setzt es auf 0 (0x004F4F60). "
           "Darum sind die Preise hier andere als im normalen Spiel: Ein Gebäude, das normal nur Holz kostet, hat in Siege That keinen Holzpreis.<br>"
           "<b>Gemessen heute:</b> Mauer 1 Stein je Feld (normal ½), Radieren gibt 1 Stein ins Budget zurück, Feuerkorb 5 Gold. "
           "<b>Gemessen 18:00–18:01:</b> Hütte und Holzfällerhütte (Tabelle 0 Stein / 0 Gold) wurden in Siege That gebaut, das Budget blieb unverändert – kostenlos; viereckiger Turm 35 Stein aus dem Budget. Mange auf dem Turm: auf 5 Turmfeldern mit dem Baubefehl versucht, nie gesetzt (Weg für Turmgeräte noch nicht nachgelesen). <b>Nicht geklärt:</b> welche Gebäude das Siege-That-Menü anbietet – im Original noch nicht gefunden, wo das festgelegt wird; die Hütte ließ sich per Befehl trotzdem bauen.</div>",
           "<h2>Einheiten und Kleinkram (feste Preise im Code)</h2><div class='karte tab'><table><tr><th>Was</th><th>Codename</th><th>Gold</th></tr>"]
    for code, name, gold in FIXED:
        out.append("<tr><td>%s</td><td><code>%s</code></td><td class='z'>%d</td></tr>" % (html.escape(name) or '–', code, gold))
    for code, name, t in FROM_TABLE:
        r = by_type.get(t, {})
        out.append("<tr><td>%s</td><td><code>%s</code></td><td class='z'>%s</td></tr>" % (html.escape(name) or '–', code, r.get("gold", 0)))
    out.append("</table><small><b>Preise im Maschinencode der exe geprüft</b> (Sprungtabelle von getBuildingCost 0x0040C5F0, "
               "29.11. 18:00): alle festen Preise wie oben; Sturmbock liest Tabelleneintrag 83, Belagerungsturm 82, Tragbarer Schild "
               "84 – alle drei haben in dieser Instanz 0 Gold. <b>Namen nur aus der Textdatei des Spiels</b> (cr.tex: Truppenliste "
               "„Lanzenträger … Ritter“, Belagerungsliste „Mange, Katapult, Tribok, Belagerungsturm, Sturmbock, Tragbarer Schild“; "
               "zugeordnet über die Reihenfolge dieser Listen). – = in cr.tex nicht gefunden (gesucht nach Ingenieur, Fallgrube, "
               "Feuerkorb, Kohlebecken); dort steht nur der Codename.</small></div>")
    out.append("<h2>Gebäude (Kostentabelle des Spiels)</h2><div class='karte'><input id='suche' placeholder='Suchen …'>"
               "<div class='tab'><table id='geb'><tr><th>Nr</th><th>Gebäude</th><th>Siege That: Stein</th><th>Siege That: Gold</th>"
               "<th>normal: Holz / Stein / Eisen / Pech / Gold</th><th>geprüft</th></tr>")
    for r in sorted(rows, key=lambda r: (-(r["gold"] > 0 or r["stone"] > 0), r["type"])):
        name = GERMAN.get(r["type"], "")
        label = ("%s <code>%s</code>" % (html.escape(name), r["name"])) if name else "<code>%s</code>" % r["name"]
        seen = SEEN.get(r["type"], "")
        out.append("<tr><td class='z'>%d</td><td>%s</td><td class='z'>%d</td><td class='z'>%d</td><td>%d / %d / %d / %d / %d</td><td>%s</td></tr>" % (
            r["type"], label, r["stone"], r["gold"], r["wood"], r["stone"], r["iron"], r["pitch"], r["gold"],
            ("<span class='ok'>✓</span> " + html.escape(seen)) if seen else ""))
    out.append("</table></div><small>Nur Einträge, bei denen die Tabelle irgendeinen Preis hat (gelesen aus dem Speicher, Befehl im Skript "
               "<code>siege_that_costs_sheet.py</code>, Rohdaten <code>building_costs_memory.json</code>). Ob jedes Gebäude im "
               "Siege-That-Menü überhaupt angeboten wird, habe ich nicht geprüft. Die Werte gelten für diese Team-Liga-Instanz.</small></div>")
    out.append("<script>document.getElementById('suche').addEventListener('input',e=>{const q=e.target.value.toLowerCase();"
               "document.querySelectorAll('#geb tr').forEach((tr,i)=>{if(i)tr.style.display=tr.textContent.toLowerCase().includes(q)?'':'none';});});</script>")
    out.append("</main></body></html>")
    return "\n".join(out)


if __name__ == "__main__":
    rows = json.load(io.open(sys.argv[1], encoding="utf-8"))
    io.open(sys.argv[2], "w", encoding="utf-8").write(build(rows))
    print("ok", len(rows))
