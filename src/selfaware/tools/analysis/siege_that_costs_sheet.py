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
from datetime import datetime
from zoneinfo import ZoneInfo

STAMP = datetime.now(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M")

# getBuildingCost 0x0040C5F0: fixed gold prices in Siege That (units and small things)
FIXED = [
    # German names: only from cr.tex (troop list "Lanzenträger ... Ritter", siege list "Mange, Katapult, Tribok,
    # Belagerungsturm, Sturmbock, Tragbarer Schild"; matched by list order). "" = word not found in cr.tex (Daniel 17:57)
    ("M_MAPPER_PEOPLE_ARCHERS", "Bogenschütze", 12),
    ("M_MAPPER_PEOPLE_SPEARMEN", "Lanzenträger", 8),
    ("M_MAPPER_PEOPLE_PIKEMEN", "Pikenier", 20),
    ("M_MAPPER_PEOPLE_MACEMEN", "Streitkolbenkämpfer", 20),
    ("M_MAPPER_PEOPLE_XBOWMEN", "Armbrustschütze", 20),
    ("M_MAPPER_PEOPLE_TUNNELERS", "Tunnelgräber", 20),
    ("M_MAPPER_PEOPLE_SWORDSMEN", "Schwertkämpfer", 40),
    ("M_MAPPER_PEOPLE_KNIGHTS", "Ritter", 40),
    ("M_MAPPER_PEOPLE_LADDERMEN", "Leiterträger", 1),
    ("M_MAPPER_PEOPLE_ENGINEERS", "", 30),
    ("M_MAPPER_PEOPLE_MONKS", "Mönche", 10),
    ("M_MAPPER_MOAT", "Burggraben (je Feld)", 1),
    ("M_MAPPER_PITCH_DITCH", "Pechgraben (je Feld)", 2),
    ("M_MAPPER_KILLING_PIT", "", 5),
    ("M_MAPPER_BRAZIER", "", 5),
]
# same function: these read the gold column of the table; checked in the exe's jump table 18:00 (ram reads entry 83,
# siege tower 82)
FROM_TABLE = [
    ("M_MAPPER_PEOPLE_CATAPULTS", "Katapult", 80),
    ("M_MAPPER_PEOPLE_TREBUCHETS", "Tribok", 81),
    ("M_MAPPER_MANGONEL", "Mange", 86),
    ("M_MAPPER_BALLISTA", "Balliste", 87),
    ("M_MAPPER_PEOPLE_PORTABLE_SHIELDS", "Tragbarer Schild", 84),
    ("M_MAPPER_PEOPLE_SIEGE_TOWERS", "Belagerungsturm", 82),
    ("M_MAPPER_PEOPLE_BATTERING_RAMS", "Sturmbock", 83),
    ("M_MAPPER_PEOPLE_ARAB_BALLISTA", "", 54),
]
# checked in the game today (screenshot Daniel 17:24, Lauf 2 17:47, Lauf 4 17:27)
SEEN = {
    7: "dein Bild 17:24: 60 Gold",
    30: "dein Bild: 15 Gold",
    31: "dein Bild: 35 Gold",
    32: "dein Bild: 15 Gold",
    33: "dein Bild: 15 Gold",
    86: "Probe 18:16: 80 Gold aus dem Budget, Mange auf dem Turm",
    80: "Lauf 2: Zelt kostete 150 Gold + 10 Stein (normales Spiel)",
    77: "Lauf 2: 35 Stein (normales Spiel)",
}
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
    out = [
        "<!doctype html><html lang='de'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>",
        "<title>Siege That Kosten</title><style>%s</style></head><body><main>" % css,
        "<h1>Siege That – was kostet was</h1>",
        "<div class='kopf'>SAI · #367 · Erstellt 29.11.2026 17:54, Stand %s (Berlin) · Team-Liga-Instanz · Kostentabelle aus dem laufenden Spiel gelesen</div>"
        % STAMP,
        "<h2>Wie Siege That rechnet</h2><div class='karte'>",
        "<b>Es gibt nur zwei Währungen: Stein und Gold</b>, beide als Budget („Verfügbare Güter“), nicht im Lager. Das Baumenü fragt "
        "<code>getBuildingCost</code> nur nach Stein und Gold; Holz, Pech und Eisen setzt es auf 0 (0x004F4F60). "
        "Darum sind die Preise hier andere als im normalen Spiel: Ein Gebäude, das normal nur Holz kostet, hat in Siege That keinen Holzpreis.<br>"
        "<b>Gemessen heute:</b> Mauer 1 Stein je Feld (normal ½), Radieren gibt 1 Stein ins Budget zurück, Feuerkorb 5 Gold. "
        "<b>Gemessen 18:00–18:01:</b> Hütte und Holzfällerhütte (Tabelle 0 Stein / 0 Gold) wurden in Siege That gebaut, das Budget blieb unverändert – kostenlos; viereckiger Turm 35 Stein aus dem Budget.</div>",
        "<h2>Welche Gebäude das Menü anbietet</h2><div class='karte'>"
        "<b>Im Original gelesen (29.11. bis 18:12):</b> Jeder Gebäudeknopf fragt <code>isMapperAvailable</code> (0x004BB010). "
        "Außerhalb des Editors gibt das die Gebäudeliste der Karte zurück (im Editor „Verfügbare Gebäude“, übernommen von "
        "<code>commitBuildingAvailability</code> 0x004BAEC0). Siege That hat dort <b>keine eigene Sperre</b>; es gibt nur Sonderfälle für "
        "Hundezwinger und Jägerstand. Die gelesenen Reiter-Funktionen (0x00466920, 0x0046B320) prüfen den Modus auch nicht; 0x00434230 (Burg-Reiter) habe ich nicht gelesen.<br>"
        "<b>Gemessen im laufenden Siege That (18:10:41, Spielmodus 6):</b> Auf dieser Testkarte ist jede der 78 bekannten Gebäudearten "
        "freigegeben (Befehl: <code>siege_that_menu_offer</code>, Rohdaten <code>data/research/siegethat_menue_20261129/menu_offer.json</code>). "
        "Wer in Siege That nur bestimmte Gebäude sehen soll, legt das also in der Karte fest, nicht im Modus.<br>"
        "<b>Was Siege That sonst anders macht (im Original gelesen):</b> Gebäude dürfen beliebig nah am Feind stehen "
        "(<code>checkBuildingCanBePlacedHere</code> 0x005037B0 überspringt die Abstandsprüfung), die Pause-Taste wirkt nicht, "
        "Esc führt ins Siege-That-Menü (<code>WindowMsgProcessingFunc</code> 0x004B2AE0).</div>",
        "<h2>Mange und Balliste auf dem Turm</h2><div class='karte'>"
        "<b>Im Original gelesen (29.11. bis 18:12):</b> Turmgeräte gehen nicht über den Baubefehl, sondern über den Befehl "
        "„Belagerungszelt“ (Nr. 42, <code>ClickPlaceSiegeTent</code> 0x004827E0). Sein Inhalt: Turmmitte (Turm-Ecke + 2 Felder) "
        "als x·8+4 und y·8+4, die Höhe des Feldes und die Einheitenart 0x29 für die Mange bzw. 0x3D für die Balliste. "
        "Erlaubt ist das nur auf <code>BT_TOWER4</code> und <code>BT_TOWER5</code>, wenn dem Spieler der Turm gehört und noch kein Gerät darauf steht "
        "(Menü-Handler 0x004451C0). Bezahlt wird über <code>processPlacementResourceLossForBuildingType</code>. "
        "Darum war mein früherer Versuch mit dem Baubefehl der falsche Weg. "
        "<b>Im Spiel geprobt (29.11. 18:16:17, Daniel: „Ja, Mange setzen“):</b> Befehl 42 mit [1780, 1700, 8, 0x29] auf den viereckigen Turm Nr. 12 "
        "(220/210, Mitte 222/212): eine neue Mange-Einheit, Gold-Budget 1500 → 1420, also genau 80 wie in der Tabelle (Eintrag 86). "
        "Der Warenzähler hat diese 80 Gold auch in der Datei von Takt 460 nicht gebucht (Probe lief bis Takt 369): Er sieht das Siege-That-Budget nicht. "
        "Rohdaten <code>data/research/siegethat_mange_20261129/</code>, Skript <code>siege_that_mangonel_probe</code>.</div>",
        "<h2>Einheiten und Kleinkram (feste Preise im Code)</h2><div class='karte tab'><table><tr><th>Was</th><th>Codename</th><th>Gold</th></tr>",
    ]
    for code, name, gold in FIXED:
        out.append(
            "<tr><td>%s</td><td><code>%s</code></td><td class='z'>%d</td></tr>"
            % (html.escape(name) or "–", code, gold)
        )
    for code, name, t in FROM_TABLE:
        r = by_type.get(t, {})
        out.append(
            "<tr><td>%s</td><td><code>%s</code></td><td class='z'>%s</td></tr>"
            % (html.escape(name) or "–", code, r.get("gold", 0))
        )
    out.append(
        "</table><small><b>Preise im Maschinencode der exe geprüft</b> (Sprungtabelle von getBuildingCost 0x0040C5F0, "
        "29.11. 18:00): alle festen Preise wie oben; Sturmbock liest Tabelleneintrag 83, Belagerungsturm 82, Tragbarer Schild "
        "84 – alle drei haben in dieser Instanz 0 Gold. <b>Namen nur aus der Textdatei des Spiels</b> (cr.tex: Truppenliste "
        "„Lanzenträger … Ritter“, Belagerungsliste „Mange, Katapult, Tribok, Belagerungsturm, Sturmbock, Tragbarer Schild“; "
        "zugeordnet über die Reihenfolge dieser Listen). – = in cr.tex nicht gefunden (gesucht nach Ingenieur, Fallgrube, "
        "Feuerkorb, Kohlebecken); dort steht nur der Codename.</small></div>"
    )
    out.append(
        "<h2>Gebäude (Kostentabelle des Spiels)</h2><div class='karte'><input id='suche' placeholder='Suchen …'>"
        "<div class='tab'><table id='geb'><tr><th>Nr</th><th>Gebäude</th><th>Siege That: Stein</th><th>Siege That: Gold</th>"
        "<th>normal: Holz / Stein / Eisen / Pech / Gold</th><th>geprüft</th></tr>"
    )
    for r in sorted(rows, key=lambda r: (-(r["gold"] > 0 or r["stone"] > 0), r["type"])):
        name = GERMAN.get(r["type"], "")
        label = (
            ("%s <code>%s</code>" % (html.escape(name), r["name"]))
            if name
            else "<code>%s</code>" % r["name"]
        )
        seen = SEEN.get(r["type"], "")
        out.append(
            "<tr><td class='z'>%d</td><td>%s</td><td class='z'>%d</td><td class='z'>%d</td><td>%d / %d / %d / %d / %d</td><td>%s</td></tr>"
            % (
                r["type"],
                label,
                r["stone"],
                r["gold"],
                r["wood"],
                r["stone"],
                r["iron"],
                r["pitch"],
                r["gold"],
                ("<span class='ok'>✓</span> " + html.escape(seen)) if seen else "",
            )
        )
    out.append(
        "</table></div><small>Nur Einträge, bei denen die Tabelle irgendeinen Preis hat (gelesen aus dem Speicher, Befehl im Skript "
        "<code>siege_that_costs_sheet.py</code>, Rohdaten <code>building_costs_memory.json</code>). Ob ein Gebäude "
        "angeboten wird, entscheidet die Gebäudeliste der Karte (siehe oben). Die Werte gelten für diese Team-Liga-Instanz.</small></div>"
    )
    out.append(
        "<script>document.getElementById('suche').addEventListener('input',e=>{const q=e.target.value.toLowerCase();"
        "document.querySelectorAll('#geb tr').forEach((tr,i)=>{if(i)tr.style.display=tr.textContent.toLowerCase().includes(q)?'':'none';});});</script>"
    )
    out.append("</main></body></html>")
    return "\n".join(out)


if __name__ == "__main__":
    rows = json.load(io.open(sys.argv[1], encoding="utf-8"))
    io.open(sys.argv[2], "w", encoding="utf-8").write(build(rows))
    print("ok", len(rows))
