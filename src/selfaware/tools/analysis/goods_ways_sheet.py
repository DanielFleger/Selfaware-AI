# -*- coding: utf-8 -*-
"""Sheet: every way goods enter or leave a store, and how each player is identified (#367).

Daniel 29.11.2026 13:42: "wenn ich was vergessen könnte schriebe ich es lieber nieder. in dem fall macht eine tabelle natürlich
sehr viel sinn weil wir zeilen und spalten haben. Natürlich müssten wir auch noch wissen welcher spieler wie eingelesen wird".
Rows come from data/research/lagerwege_20261129.txt (functions of the function knowledge that change store or player goods);
addresses are looked up there, so the sheet cannot carry a typo of its own. A function named below but missing in the list
stops the script (no silent gap).

Call: python -m selfaware.tools.analysis.goods_ways_sheet <out.html>
"""

import html
import io
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
WAYS = os.path.join(REPO, "data", "research", "lagerwege_20261129.txt")

# direction, reason (German, for Daniel), functions, wares, how the ledger tells it apart, status
ROWS = [
    (
        "rein",
        "Arbeiter liefert ab",
        "UpdateWheatFarmer UpdateHopsFarmer UpdateAppleFarmer UpdateDairyFarmer UpdateHunter UpdateWoodcutter "
        "UpdateOx UpdateMinerIronFetcher UpdatePitchman UpdateMiller UpdateBaker UpdateBrewer UpdateFletcher UpdatePoleTurner "
        "UpdateBlacksmith UpdateArmorer UpdateTanner",
        "je Arbeiter seine Ware",
        "bucht direkt ins Lager (addResourceToStockpile), ohne processResourceGain: rein minus alle Haken-Gründe",
        "abgelesen",
    ),
    (
        "rein",
        "Markt: Kauf Mensch",
        "ProcessBuyOrSell",
        "jede Ware, immer 5 Stück, Goldprüfung",
        "Haken processResourceGain, Aufrufer ProcessBuyOrSell",
        "abgelesen",
    ),
    (
        "rein",
        "Markt: Kauf KI",
        "buyGoods",
        "jede Ware, beliebige Menge, keine Goldprüfung",
        "Haken processResourceGain, Aufrufer buyGoods",
        "abgelesen",
    ),
    (
        "rein",
        "Verbündeter liefert",
        "ProcessAllyGoodsRequest ProcessAllyRequestingGoods",
        "jede Ware",
        "Haken processResourceGain, Aufrufer",
        "abgelesen",
    ),
    (
        "rein",
        "Abriss: Gebäude (auch Mörderloch, Hundezwinger)",
        "giveBackResourceForDestroyedBuilding",
        "Stein, Holz, Eisen, Pech, Gold",
        "Haken processResourceGain, Aufrufer",
        "abgelesen",
    ),
    (
        "rein",
        "Abriss: Mauer",
        "destroyWall",
        "Stein oder Holz",
        "Haken processResourceGain, Aufrufer",
        "abgelesen",
    ),
    (
        "rein",
        "Abriss: Pechgraben",
        "destroyPitch",
        "Pech",
        "Haken processResourceGain, Aufrufer",
        "abgelesen",
    ),
    (
        "rein",
        "Szenario: Gebäude wechselt den Besitzer",
        "processSingleplayerEvents",
        "Inhalt des Lagers",
        "Lager mit gleicher Nummer, neuer Besitzer (Kern 173)",
        "abgelesen",
    ),
    (
        "raus",
        "gegessen (Rationen)",
        "processFoodConsumption",
        "Brot, Käse, Fleisch, Äpfel reihum, je Uhr-Überlauf 1",
        "Haken processResourceLoss, Aufrufer",
        "abgelesen",
    ),
    (
        "raus",
        "Verarbeitung: Arbeiter holt ab",
        "UpdateMiller UpdateBaker UpdateBrewer UpdateInnkeeper UpdateFletcher UpdatePoleTurner "
        "UpdateBlacksmith UpdateArmorer UpdateEngineer",
        "Weizen, Mehl, Hopfen, Bier, Holz, Eisen, Pech",
        "nimmt direkt aus dem Lager: raus minus alle Haken-Gründe",
        "abgelesen",
    ),
    (
        "raus",
        "Baukosten Gebäude",
        "processPlacementResourceLossForBuildingType",
        "Holz, Stein, Eisen, Pech, Gold",
        "Haken processResourceLoss, Aufrufer",
        "abgelesen",
    ),
    (
        "raus",
        "Baukosten Mauer",
        "processWallBuildingLoss",
        "Stein, Holz",
        "Haken processResourceLoss, Aufrufer",
        "abgelesen",
    ),
    (
        "raus",
        "Rekrutieren",
        "euroRecruit",
        "Waffen, Rüstung, Gold",
        "Haken processResourceLoss, Aufrufer",
        "abgelesen",
    ),
    (
        "raus",
        "Turmreparatur",
        "ProcessTowerRepair",
        "Stein",
        "Haken processResourceLoss, Aufrufer",
        "abgelesen",
    ),
    (
        "raus",
        "Munition (Stein für Katapulte)",
        "SelectionReplenishAmmo TryAcquireAmmunitionOrPlanToBuyStone",
        "Stein",
        "Haken processResourceLoss, Aufrufer",
        "abgelesen",
    ),
    (
        "raus",
        "Feuerkorb / Gebilde setzen",
        "CommandSpawnEntity",
        "nicht nachgelesen",
        "Haken processResourceLoss, Aufrufer",
        "offen",
    ),
    (
        "raus",
        "Markt: Verkauf Mensch",
        "ProcessBuyOrSell",
        "jede Ware",
        "Haken processResourceLoss, Aufrufer",
        "abgelesen",
    ),
    (
        "raus",
        "Markt: Verkauf KI",
        "sellGoods",
        "jede Ware, ohne Bestandsprüfung",
        "Haken processResourceLoss, Aufrufer",
        "abgelesen",
    ),
    (
        "raus",
        "an Verbündeten",
        "ProcessAllyGoodsRequest ProcessAllyRequestingGoods",
        "jede Ware",
        "Haken processResourceLoss, Aufrufer",
        "abgelesen",
    ),
    (
        "raus",
        "Szenario: Nahrung verdorben",
        "processSingleplayerEvents",
        "Nahrung (Prozent)",
        "applyFoodLossPercentageToPlayer - eigener Haken oder Rest",
        "abgelesen",
    ),
    (
        "weg",
        "Lager zerstört oder abgerissen",
        "subtractResourcesStoredInBuilding",
        "Inhalt des Lagers",
        "Lager verschwindet (Kern 173)",
        "abgelesen",
    ),
    (
        "weg",
        "Szenario: Gebäude wechselt den Besitzer",
        "processSingleplayerEvents",
        "Inhalt des Lagers",
        "Lager mit neuem Besitzer (Kern 173)",
        "abgelesen",
    ),
    (
        "Gold",
        "Steuern / Bestechung",
        "updateTaxing",
        "Gold",
        "Goldänderung ohne Haken-Grund",
        "abgelesen",
    ),
    (
        "Gold",
        "KI-Belagerungsgerät",
        "aiCreateSiegeUnits",
        "Gold",
        "direkt geschrieben - eigener Haken oder Rest",
        "abgelesen",
    ),
    (
        "Gold",
        "Cheat Alt+X",
        "WindowMsgProcessingFunc",
        "Gold",
        "direkt geschrieben - Rest",
        "abgelesen",
    ),
    (
        "Gold",
        "Szenario-Startgold",
        "resetVariousCountsAndStatisticsAndStartGoodsAndResources",
        "Gold",
        "Startbestand",
        "abgelesen",
    ),
    (
        "Zwischenlager",
        "Vorrat am Arbeitsplatz, noch nicht im Lager (Käse in der Molkerei, Fleisch am Jägerposten, Erz an der Mine, "
        "Steinhaufen am Steinbruch)",
        "UpdateDairyFarm UpdateHuntersPost UpdateIronMine UpdateQuarry UpdateQuarryWorker",
        "Käse, Fleisch, Eisen, Stein",
        "eigene Zeile im großen Sheet - zählt nicht als Lager",
        "abgelesen",
    ),
    (
        "kein Fluss",
        "Spielstart oder Neuberechnung des Spielerbestands aus den Lagern",
        "countPlayerResources "
        "recomputePlayerDataStocksBasedOnStorageBuildings resetCountsAndStatistics clearCurrentResourcesAndStrongWalls "
        "setStartingYearAndStartingResources LaunchSinglePlayerGameUnk",
        "alle",
        "Startbestand; Gegenprobe Lager-Summe = Spielerbestand",
        "abgelesen",
    ),
    (
        "kein Fluss",
        "nur im Modus „Belagerung“ (Siege That): Startgold als Kasse",
        "PlaceUnit placeBuilding processEntityHitBuildingOrUnit "
        "spreadAlgorithmForFlagsAndBraziersUnk giveTribeAnInstruction disbandUnit subtractPitchAndMoatFromStartingGoldInSiegeThatMode",
        "Gold, Stein",
        "in Gefechten und Burgenbau nicht aktiv",
        "abgelesen",
    ),
    (
        "kein Fluss",
        "KI-Einkaufsplan, kein Bestand",
        "aiPlaceAIVBuilding",
        "Stein (geplant)",
        "zählt nicht",
        "abgelesen",
    ),
    (
        "offen",
        "fasst Bestände an, Wirkung nicht nachgelesen",
        "UpdateLord UpdateStockpile UpdateGranary UpdateArmory UpdateKeepManorHouse "
        "UpdateKeepStoneKeep UpdateKeepStronghold UpdateOilSmelter updateAllBuildingsSnoozedState applySnoozedStateBasedOnPlayerData "
        "computePopulationStatistics",
        "?",
        "bis dahin Spalte „unbekannt“",
        "offen",
    ),
]

# field, where in memory, source, status
PLAYERS = [
    (
        "Platz 0 bis 8",
        "Index in jeder Tabelle (playerDataArray, finalResults, playerTeams)",
        "OpenSHC PlayerData.hpp, SkirmishStatistics.hpp",
        "abgelesen",
    ),
    (
        "Name",
        "DAT_PlayerNames[9][250] = 0x0191D768 + 0x105C1C; Endbildschirm finalResults.names[9][90] = 0x0191D768 + 0x1095C4",
        "OpenSHC GameSynchronyState.hpp",
        "abgelesen, im Spiel nicht gemessen",
    ),
    (
        "Mensch oder KI",
        "Funktion isAIPlayer(playerID)",
        "OpenSHC GameSynchronyState.hpp",
        "abgelesen",
    ),
    (
        "KI-Art (welcher Lord)",
        "aiType = 0x0115BDF8 + Platz × 0x39F4 + 0x2300",
        "OpenSHC PlayerData.hpp; erstes_spiel.py schaltet die KI darüber ab",
        "abgelesen, im Spiel benutzt",
    ),
    ("Team (Lobby)", "Team-Byte 0x01A275B5 + Platz", "shc.py TEAMS", "gemessen 15.11.2026"),
    (
        "Team (im Gefecht)",
        "playerTeams 0x0117D548 + Platz × 4",
        "VillageStudio Werkzeugkatalog",
        "berechnet, dreifach gegengeprüft",
    ),
    (
        "lebt noch",
        "playerIsAlive[9] (short) ab 0x0117EF40",
        "VillageStudio Wissensstand",
        "abgelesen",
    ),
    (
        "Farbe",
        "nicht gefunden",
        "gesucht in OpenSHC PlayerData/GameSynchronyState, shc.py, VillageStudio doku",
        "offen",
    ),
    (
        "SamurAI spielt diesen Platz",
        "Leitung des Kerns (eigene_plaetze)",
        "lib.rs",
        "belegt (Kern)",
    ),
]


def addresses():
    out = {}
    for line in io.open(WAYS, encoding="utf-8"):
        m = re.match(r"^(0x[0-9a-f]{8})\s+(\S+)", line)
        if m:
            out[m.group(2)] = m.group(1)
    return out


def funcs(names, adr):
    cells = []
    for n in names.split():
        if n not in adr:
            raise SystemExit("function %s is not in %s - row would be unbacked" % (n, WAYS))
        cells.append("<code>%s</code> %s" % (html.escape(n), adr[n]))
    return "<br>".join(cells)


def build(out_path, created):
    adr = addresses()
    head = io.open(
        os.path.join(os.path.dirname(out_path), "SAI_2026-11-29_plan-warenzaehler.html"),
        encoding="utf-8",
    ).read()
    style = head[: head.index("</head>")]
    style = re.sub(
        r"<title>.*?</title>", "<title>SAI · Warenwege und Spieler-Kennung</title>", style
    )
    marke = {"abgelesen": "ok", "offen": "off"}
    rows = "".join(
        "<tr class='r-%s'><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
        % (
            marke.get(st, "ok"),
            html.escape(d),
            html.escape(g),
            funcs(f, adr),
            html.escape(w),
            html.escape(how),
            html.escape(st),
        )
        for d, g, f, w, how, st in ROWS
    )
    prow = "".join(
        "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % tuple(html.escape(x) for x in r)
        for r in PLAYERS
    )
    body = """
<style>table.t{width:100%%;border-collapse:collapse;font-size:13.5px}table.t th,table.t td{border-bottom:1px solid var(--rand);padding:5px 7px;text-align:left;vertical-align:top}
table.t tr:hover td{background:rgba(127,127,127,.08)}tr.r-off td{background:rgba(214,158,46,.12)}.rolle{overflow-x:auto;max-width:100%%}table.t code{word-break:normal;white-space:nowrap}</style>
</head>
<body><main>
<div class="leiste"><button id="kopieren" title="Klicken: Ampeln und Notizen als Text kopieren">Kopieren</button><button id="laden" title="Klicken: Ampeln und Notizen als Textdatei speichern">Herunterladen</button></div>
<h1>SAI · Warenwege und Spieler-Kennung</h1>
<div class="timestamps">Erstellt: %s · Sitzung SAI · Backlog #367 · Quelle: Funktionswissen <code>shc-lexicon/data/research/funktionswissen/funktionen_spiel.jsonl</code>
(Ghidra-Auswertung), Liste <code>data/research/lagerwege_20261129.txt</code> (71 Funktionen), OpenSHC · erzeugt mit <code>python -m selfaware.tools.analysis.goods_ways_sheet</code></div>
<div class="tags"><span>SamurAI</span><span>Auge</span><span>Waren</span></div>
<p>Deine Worte (13:42): „wenn ich was vergessen könnte schriebe ich es lieber nieder. in dem fall macht eine tabelle natürlich sehr viel sinn weil wir zeilen und spalten haben. Natürlich müssten wir auch noch wissen welcher spieler wie eingelesen wird“.
„abgelesen“ heißt: aus dem Funktionswissen gelesen, im laufenden Spiel noch nicht gemessen. Gelb hinterlegt = offen.</p>
<div class="punkt" data-id="w"><h3>Warenwege: jeder Weg, auf dem eine Ware in ein Lager kommt oder es verlässt (%d Zeilen)</h3>
<div class="rolle"><table class="t"><tr><th>Richtung</th><th>Grund</th><th>Funktion im Spiel</th><th>Waren</th><th>Wie der Zähler es erkennt</th><th>Stand</th></tr>%s</table></div>
<div class="ampel"><button data-f="gruen">passt</button><button data-f="gelb">Frage</button><button data-f="rot">stimmt nicht</button></div><textarea placeholder="Notiz: was fehlt?"></textarea></div>
<div class="punkt" data-id="s"><h3>Spieler-Kennung: woran jeder Spieler erkannt wird (%d Zeilen)</h3>
<div class="rolle"><table class="t"><tr><th>Angabe</th><th>Wo im Speicher</th><th>Quelle</th><th>Stand</th></tr>%s</table></div>
<div class="ampel"><button data-f="gruen">passt</button><button data-f="gelb">Frage</button><button data-f="rot">stimmt nicht</button></div><textarea placeholder="Notiz: was fehlt?"></textarea></div>
</main>
""" % (created, len(ROWS), rows, len(PLAYERS), prow)
    tail = head[head.index("<script>") :]
    tail = tail.replace("sai-plan-waren-20261129", "sai-warenwege-20261129").replace(
        "SAI Plan Warenzaehler (29.11.2026)", "SAI Warenwege (29.11.2026)"
    )
    tail = tail.replace(
        "SAI_2026-11-29_plan-warenzaehler_notizen", "SAI_2026-11-29_warenwege_notizen"
    )
    io.open(out_path, "w", encoding="utf-8").write(style + body + tail)
    return len(ROWS), len(PLAYERS)


if __name__ == "__main__":
    print(build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "29.11.2026"))
