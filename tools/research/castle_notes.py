"""Stage B notes of the castle buildings (Daniel 03.12.2026 08:07), from data/research/worker_states/decompiled_castle.c (C:) - English
note in buildings_spec.json, German in de.json. What was not read line by line is said so. Checker 03.12.2026
(pruefer_2026-12-03_wiki_burg.md) fixed. Call: python tools/research/castle_notes.py"""
import io
import json
import os

R = "data/research/shc_wiki/"
FLAG_EN = "outside game mode GM_SOLITARY it waves the owner's flag (table field177)"
FLAG_DE = "außerhalb des Spielmodus GM_SOLITARY weht die Fahne des Besitzers (Tabelle field177)"
GOLD_EN = ("Each update sets its health back to full, so the keep itself is never worn down. Every 4th game tick (not in the editor or in "
           "'Siege That') it moves the scenario's start gold into the treasury: 100 per step while more than 1000 are left, 10 while more than "
           "100, else 1.")
GOLD_DE = ("Jeder Durchlauf setzt seine Gesundheit wieder auf voll, der Bergfried selbst wird also nie abgenutzt. Jeden 4. Spieltakt (nicht im "
           "Editor und nicht in 'Siege That') bringt er das Startgold des Szenarios in die Schatzkammer: 100 je Schritt, solange mehr als 1000 "
           "übrig sind, 10 bei mehr als 100, sonst 1.")
NOTES = {
    "Armory": (
        "UpdateArmory @ 00412730 (C:610-903): every 4th game tick (not in the editor or in 'Siege That', and only while the owner's counter "
        "someCountdown01 is 0 - its meaning not read) it takes one piece of each of the scenario's start weapons and armour - bow, crossbow, spear, pike, mace, sword, leather "
        "armour, metal armour - into the armory, as long as an armory has space (getArmoryIDIfSpaceLeft).",
        "UpdateArmory @ 00412730 (C:610-903): Jeden 4. Spieltakt (nicht im Editor und nicht in 'Siege That', und nur solange der Zähler "
        "someCountdown01 des Besitzers 0 ist - seine Bedeutung nicht gelesen) holt sie je ein Stück der Start-Waffen und -Rüstungen des Szenarios - Bogen, Armbrust, Speer, Pike, Streitkolben, "
        "Schwert, Lederrüstung, Metallrüstung - in die Waffenkammer, solange eine Waffenkammer Platz hat (getArmoryIDIfSpaceLeft)."),
    "Barracks": (
        "UpdateBarracks @ 00411480 (C:39-73): adds itself to the buildings an AI can attack (addBuildingToTargetableBuildings) and adds 10 to the owner's counter someCount04 (meaning not "
        "read); " + FLAG_EN + ". Recruiting is not part of this function.",
        "UpdateBarracks @ 00411480 (C:39-73): trägt sich in die Gebäude ein, die eine KI angreifen kann (addBuildingToTargetableBuildings), und zählt 10 auf den Zähler someCount04 des Besitzers (Bedeutung "
        "nicht gelesen); " + FLAG_DE + ". Das Anwerben steht nicht in dieser Funktion."),
    "Mercenary post": (
        "UpdateMercenaryPost @ 004113c0 (C:2-36): like the barracks, with 5 instead of 10 on someCount04; " + FLAG_EN + ". Recruiting is not "
        "part of this function.",
        "UpdateMercenaryPost @ 004113c0 (C:2-36): wie die Unterkünfte, mit 5 statt 10 auf someCount04; " + FLAG_DE + ". Das Anwerben steht nicht in "
        "dieser Funktion."),
    "Manor house": ("UpdateKeepManorHouse @ 004178e0 (C:1444-1490). " + GOLD_EN, "UpdateKeepManorHouse @ 004178e0 (C:1444-1490). " + GOLD_DE),
    "Stone keep": ("UpdateKeepStoneKeep @ 004179b0 (C:1493-1541): sets displayOwnerFlag and field20_0x38 = 0x18 (what these draw here: not read). " + GOLD_EN,
                   "UpdateKeepStoneKeep @ 004179b0 (C:1493-1541): setzt displayOwnerFlag und field20_0x38 = 0x18 (was das hier zeichnet: nicht gelesen). " + GOLD_DE),
    "Stronghold": ("UpdateKeepStronghold @ 00417aa0 (C:1544-1592): sets displayOwnerFlag and field20_0x38 = 0x1b (what these draw here: not read). " + GOLD_EN,
                   "UpdateKeepStronghold @ 00417aa0 (C:1544-1592): setzt displayOwnerFlag und field20_0x38 = 0x1b (was das hier zeichnet: nicht gelesen). " + GOLD_DE),
    "Outpost": (
        "UpdateOutpostBuilding @ 00411540 (C:76-607), the same function for both outposts: a unit spawner. It keeps a guard of 6 or 7 archers "
        "(random once; European archers, Arabian archers at the Arabian outpost) and spawns a missing one every 1201 updates (countdown 0x4B0 below 0, C:188-195). From the table "
        "field413_0xa04c (one row per kind of wave chosen from the outpost's bits, 8 kinds per culture) it builds attack groups of soldiers and "
        "siege engines - each engine with its engineers - and hands the group to the AI to attack (aiRegisterTribeAndAssignTarget). Only in multiplayer (not GM_SOLITARY, not GM_SKIRMISH_SINGLE_PLAYER) "
        "it waits while the no-rush time runs. Its picture from the code is the same as the barracks' (#325) and the mercenary post's (#252). "
        "Unlike the barracks it gets no parade ground or forecourt: placeBuilding @ 005162d0 sends both outposts to its default branch "
        "placeWorkshopOrHovel @ 00506bd0 (decompiled_place.c:1016-1027), which creates only the one 5 x 5 building (a single setupBuildingData "
        "call); the barracks and the mercenary post go to placeBarracks with their 3 parade grounds.",
        "UpdateOutpostBuilding @ 00411540 (C:76-607), dieselbe Funktion für beide Außenposten: ein Einheiten-Erzeuger. Er hält eine Wache aus 6 "
        "oder 7 Bogenschützen (einmal zufällig; europäische, beim arabischen Außenposten arabische Bogenschützen) und erzeugt alle 1201 "
        "Durchläufe einen fehlenden neu (Zähler 0x4B0 unter 0, C:188-195). Aus der Tabelle field413_0xa04c (eine Zeile je Wellenart, gewählt aus den Bits des Außenpostens, 8 "
        "Arten je Kultur) baut er Angriffstrupps aus Soldaten und Belagerungsgerät - jedes Gerät mit seinen Baumeistern - und übergibt den "
        "Trupp der KI zum Angriff (aiRegisterTribeAndAssignTarget). Nur im Mehrspieler (nicht GM_SOLITARY, nicht GM_SKIRMISH_SINGLE_PLAYER) wartet er, solange die "
        "Nicht-Angriffszeit läuft. Sein Bild ist laut Code dasselbe wie bei den Unterkünften (#325) und beim Söldnerposten (#252). "
        "Anders als die Unterkünfte bekommt er keinen Exerzierplatz und keinen Vorplatz: placeBuilding @ 005162d0 schickt beide Außenposten in "
        "seinen Standardzweig placeWorkshopOrHovel @ 00506bd0 (decompiled_place.c:1016-1027), der nur das eine 5 x 5-Gebäude anlegt (ein "
        "einziger setupBuildingData-Aufruf); Unterkünfte und Söldnerposten gehen zu placeBarracks mit ihren 3 Exerzierplätzen."),
    "Engineer's guild": ("UpdateBuildingShared2 @ 00417740 (C:1408-1441; the same function also serves building types 36 and 37): adds itself to the buildings an AI can attack; " + FLAG_EN + ".",
                         "UpdateBuildingShared2 @ 00417740 (C:1408-1441; dieselbe Funktion bedient auch die Gebäudetypen 36 und 37): trägt sich in die Gebäude ein, die eine KI angreifen kann; " + FLAG_DE + "."),
    "Tunneler's guild": ("UpdateTunnelersGuild @ 00415bf0 (C:904-939): adds itself to the buildings an AI can attack; " + FLAG_EN + ".",
                         "UpdateTunnelersGuild @ 00415bf0 (C:904-939): trägt sich in die Gebäude ein, die eine KI angreifen kann; " + FLAG_DE + "."),
    "Pitch ditch": ("Its update function is DoNothing @ 00469f10 (building update table of the exe); the ditch itself is placed by "
                    "placePitchDitch (placeBuilding @ 005162d0).",
                    "Seine Gebäudefunktion ist DoNothing @ 00469f10 (Tabelle der Gebäudefunktionen der exe); der Graben selbst wird von "
                    "placePitchDitch gesetzt (placeBuilding @ 005162d0)."),
    "Killing pit": (
        "UpdateKillingPit @ 0041e650 (C:1880-1975): state 0 hidden (one of 8 pictures by a value fixed per pit); state 1 springs (table "
        "field418 until -1) -> state 2 open, which removes the pit after 2000 updates without rubble; states -1 / -2 play table field417 and "
        "go back to 0. A pit whose tile no longer belongs to it is removed at once. What springs it: processDamageFromKillingPit @ 00419800 (called by "
        "updateUnits) checks only the tile the unit stands on - the direction it comes from does not matter. A hidden pit (state 0) of "
        "another team takes 18000 health from a unit on its tile (not traders or their horses, not a dying unit) and goes to state 1; a "
        "unit that only passes the corner without standing on the pit tile is not hit. The entrance view of this page is the general one "
        "of every building; a pit has no entrance.",
        "UpdateKillingPit @ 0041e650 (C:1880-1975): Zustand 0 verdeckt (eines von 8 Bildern nach einem je Grube festen Wert); Zustand 1 "
        "schnappt zu (Tabelle field418 bis -1) -> Zustand 2 offen, der die Grube nach 2000 Durchläufen ohne Schutt entfernt; die Zustände -1 "
        "/ -2 spielen Tabelle field417 und kehren zu 0 zurück. Eine Grube, deren Kachel ihr nicht mehr gehört, wird sofort entfernt. Was sie auslöst: processDamageFromKillingPit @ 00419800 "
        "(gerufen von updateUnits) prüft nur die Kachel, auf der die Einheit steht - aus welcher Richtung sie kommt, spielt keine Rolle. "
        "Eine verdeckte Grube (Zustand 0) eines anderen Teams nimmt einer Einheit auf ihrer Kachel 18000 Gesundheit (nicht Händlern und "
        "ihren Pferden, nicht einer sterbenden Einheit) und geht auf Zustand 1; eine Einheit, die nur an der Ecke vorbeigeht, ohne auf "
        "der Grubenkachel zu stehen, wird nicht getroffen. Die Eingangs-Ansicht dieser Seite ist die allgemeine jedes Gebäudes; eine "
        "Grube hat keinen Eingang."),
    "Caged war dogs": (
        "UpdateDogCage @ 00420a30 (C:2499-2576): up to 4 dogs live in the cage (insideUnitID1-4). While at least one is still caged (state "
        "0xd2) the cage plays table field166; when all are out it stands still; when no dog is left the cage is removed without rubble.",
        "UpdateDogCage @ 00420a30 (C:2499-2576): Bis zu 4 Hunde leben im Zwinger (insideUnitID1-4). Solange noch einer eingesperrt ist "
        "(Zustand 0xd2), spielt der Zwinger Tabelle field166; sind alle draußen, steht er still; ist kein Hund mehr übrig, wird der Zwinger "
        "ohne Schutt entfernt."),
    "Large stone gatehouse": (
        "UpdateGateHouseLarge @ 004238b0 (C:2577-2756): opens and closes through updateGateDrawBridgeOpenCloseLogic; the portcullis drops "
        "(table field142, FX_PC_DROP at step 1, FX_PC_SLAM at step 20) and lifts (table field141, FX_PC_LIFT), and each end re-links the paths "
        "(updatePathLinkageTileMapRelatedToGates). Up to 4 damage pictures by health (5 - health x 5 / max health).",
        "UpdateGateHouseLarge @ 004238b0 (C:2577-2756): öffnet und schließt über updateGateDrawBridgeOpenCloseLogic; das Fallgitter fällt "
        "(Tabelle field142, FX_PC_DROP bei Schritt 1, FX_PC_SLAM bei Schritt 20) und hebt sich (Tabelle field141, FX_PC_LIFT), und jedes Ende "
        "verknüpft die Wege neu (updatePathLinkageTileMapRelatedToGates). Bis zu 4 Schadensbilder je nach Gesundheit (5 - Gesundheit x 5 / "
        "volle Gesundheit)."),
    "Small stone gatehouse": (
        "UpdateGateHouseSmall @ 00423cd0 (C:2757-2929): built like the large gatehouse - the same calls, tables (field141, field142), sounds "
        "and steps (FX_PC_DROP at 1, FX_PC_SLAM at 20, FX_PC_LIFT at 1), the same damage formula (5 - health x 5 / max health) and the same "
        "gate states 10 / 11; it differs only in its pictures (0xb / 0xc instead of 0xd / 0xe) and its anchor point (key lines and whole functions compared 03.12.2026).",
        "UpdateGateHouseSmall @ 00423cd0 (C:2757-2929): gebaut wie das große Torhaus - dieselben Aufrufe, Tabellen (field141, field142), Töne "
        "und Schritte (FX_PC_DROP bei 1, FX_PC_SLAM bei 20, FX_PC_LIFT bei 1), dieselbe Schadensformel (5 - Gesundheit x 5 / volle "
        "Gesundheit) und dieselben Torzustände 10 / 11; es unterscheidet sich nur in den Bildern (0xb / 0xc statt 0xd / 0xe) und im Ankerpunkt (Schlüsselzeilen und ganze Funktionen verglichen 03.12.2026)."),
    "Stables": (
        "UpdateStables @ 004174e0 (C:1286-1407): a new horse every 551 updates up to 4 (numberOfAnimals, recountStablesAndHorses); every 6th "
        "update each horse place steps through table field147 - a place whose number is not above randomOutpostField gets a fixed picture "
        "instead (0x2a, 0x29, 0x28, 0x27; C:1324-1387), places beyond the horses stay empty; " + FLAG_EN + " (C:1389-1402).",
        "UpdateStables @ 004174e0 (C:1286-1407): ein neues Pferd alle 551 Durchläufe bis 4 (numberOfAnimals, recountStablesAndHorses); jeden "
        "6. Durchlauf geht jeder Pferdeplatz einen Schritt in Tabelle field147 weiter - ein Platz, dessen Nummer randomOutpostField nicht "
        "übersteigt, bekommt stattdessen ein festes Bild (0x2a, 0x29, 0x28, 0x27; C:1324-1387), Plätze ohne Pferd bleiben leer; " + FLAG_DE + " (C:1389-1402)."),
    "Drawbridge": (
        "UpdateDrawBridge @ 00417b90 (C:1595-1772), four states: 0 down - its picture by its own direction minus the map orientation (table field414) and the owner's "
        "flag; on the raise command (drawbridgeState2 = 10) and when no unit stands on the tiles its 5x5 mask marks (isUnitBlockingSizeFiveFootprint) it goes to 1 and calls "
        "floodMoatUnderRemovedBuilding (C:1628-1640). 1 raising: table field139, FX_DRAWBRIDGE_RAISING at step 1, FX_DRAWBRIDGE_RAISED at step "
        "24, then 2 up. 2 up: on the lower command (11) it goes to 3. 3 lowering: table field140, FX_DRAWBRIDGE_CONTROL at step 1, "
        "FX_DRAWBRIDGE_LOWERING at step 5 and FX_DRAWBRIDGE_LOWERED at step 28 (C:1736-1740); at the end 0 again and createWaterForDrawBridge (C:1712-1715). While it "
        "is not down each update adds 1 to the owner's counter someCount31 (meaning not read).",
        "UpdateDrawBridge @ 00417b90 (C:1595-1772), vier Zustände: 0 unten - ihr Bild nach eigener Richtung minus Kartendrehung (Tabelle field414) und die Fahne "
        "des Besitzers; beim Befehl zum Hochziehen (drawbridgeState2 = 10) und wenn keine Einheit auf den Feldern steht, die ihre 5x5-Maske markiert (isUnitBlockingSizeFiveFootprint), geht sie auf 1 "
        "und ruft floodMoatUnderRemovedBuilding (C:1628-1640). 1 hochziehen: Tabelle field139, FX_DRAWBRIDGE_RAISING bei Schritt 1, "
        "FX_DRAWBRIDGE_RAISED bei Schritt 24, dann 2 oben. 2 oben: beim Befehl zum Herunterlassen (11) geht sie auf 3. 3 herunterlassen: "
        "Tabelle field140, FX_DRAWBRIDGE_CONTROL bei Schritt 1, FX_DRAWBRIDGE_LOWERING bei Schritt 5 und FX_DRAWBRIDGE_LOWERED bei Schritt 28 (C:1736-1740); am Ende "
        "wieder 0 und createWaterForDrawBridge (C:1712-1715). Solange sie nicht unten ist, zählt jeder Durchlauf 1 auf den Zähler someCount31 "
        "des Besitzers (Bedeutung nicht gelesen)."),
    "Oil smelter": (
        "UpdateOilSmelter @ 00415e80 (C:942-1285), a state machine: 0 -> 2 -> 3 heating (table field148 on the pictures from 33 on, until the "
        "counter field66 set to 31 runs out - the 32nd update) -> 4 boiling (table field149; at step 28 one oil is added to the smelter's stock, resourcePitch) -> 5 cooling (table "
        "field150, also ends when field66 counts back up to 31) -> 1 ready. States 6-8 fill an engineer's pot: 6 (field151) -> 7 (field152, FX_POT_OPEN at step 10, FX_OIL_REFILL at step "
        "13; at its end one oil less and the waiting engineer - unit type UT_E_ENGINEER in state 9 - gets resourceToDeposit 1) -> 8 (field153) "
        "-> 1. Separate picture tracks: the fire (field154 / field155 by stock), one picture place for the stock: table field156 counted from one of 9 start pictures (0x4d to 0x75 in steps of 5 for 1 to 8 pots and for 9 or more; C:1161-1259) and the flare-up with "
        "FX_POT_FLARE_UP (field157). What starts state 6 is not in this function.",
        "UpdateOilSmelter @ 00415e80 (C:942-1285), ein Zustandsautomat: 0 -> 2 -> 3 anheizen (Tabelle field148 auf den Bildern ab 33, bis der auf "
        "31 gesetzte Zähler field66 abgelaufen ist - im 32. Durchlauf) -> 4 kochen (Tabelle field149; bei Schritt 28 kommt ein Öl in den Vorrat der Ölsiederei, resourcePitch) -> 5 abkühlen "
        "(Tabelle field150, endet auch, wenn field66 wieder auf 31 hochgezählt ist) -> 1 bereit. Die Zustände 6-8 füllen den Topf eines Baumeisters: 6 (field151) -> 7 (field152, FX_POT_OPEN bei "
        "Schritt 10, FX_OIL_REFILL bei Schritt 13; am Ende ein Öl weniger, und der wartende Baumeister - Einheitentyp UT_E_ENGINEER im Zustand 9 "
        "- bekommt resourceToDeposit 1) -> 8 (field153) -> 1. Eigene Bildspuren: das Feuer (field154 / field155 nach Vorrat), ein Bildplatz für den "
        "Vorrat: Tabelle field156, gezählt ab einem von 9 Startbildern (0x4d bis 0x75 in 5er-Schritten für 1 bis 8 Töpfe und für 9 oder mehr; C:1161-1259) und das Aufflammen mit FX_POT_FLARE_UP (field157). Was den Zustand 6 auslöst, steht nicht in dieser Funktion."),
}
TOWER_EN = ("each update: animation on, owner's flag, up to 8 damage pictures by health (9 - health x 9 / max health, 8 at most; places "
            "picked from the building's fireRelatedRNG1)")
TOWER_DE = ("bei jedem Durchlauf: Animation an, Fahne des Besitzers, bis zu 8 Schadensbilder je nach Gesundheit (9 - Gesundheit x 9 / "
            "volle Gesundheit, höchstens 8; die Stellen aus fireRelatedRNG1 des Gebäudes)")
ONTOP_EN = "every 100 updates it checks whether units stand on its tiles (hasUnitsOntop)"
ONTOP_DE = "alle 100 Durchläufe prüft er, ob Einheiten auf seinen Feldern stehen (hasUnitsOntop)"
DOORS_EN = ("every 40 updates it works out its entrance and exit for the map orientation (computeBuildingEntranceFlagsForOrientations); "
            "while those flags are set it shows the door pictures 0x51 (exit) and 0x5a (entrance); while the global field "
            "field34_0x18e074 is set it clears bit 0x10 of the MiscDisplayLayer on its tiles and sets it again on the tiles listed in table %s "
            "for the map orientation (meaning not read)")
DOORS_DE = ("alle 40 Durchläufe ermittelt er Eingang und Ausgang für die Kartendrehung (computeBuildingEntranceFlagsForOrientations); "
            "solange diese Merker gesetzt sind, zeigt er die Türbilder 0x51 (Ausgang) und 0x5a (Eingang); solange das globale Feld "
            "field34_0x18e074 gesetzt ist, löscht er auf seinen Feldern Bit 0x10 der MiscDisplayLayer und setzt es wieder auf den Feldern aus "
            "Tabelle %s je Kartendrehung (Bedeutung nicht gelesen)")
NOTES["Look out Tower"] = (
    "UpdateTower1 @ 00418c80 (C:1773-1879): " + TOWER_EN + "; " + ONTOP_EN + " (3x3); roof picture 0x7c, or 0x7e while units stood on the "
    "tower at the last check (hasUnitsOntop, C:1873-1875).",
    "UpdateTower1 @ 00418c80 (C:1773-1879): " + TOWER_DE + "; " + ONTOP_DE + " (3x3); Dachbild 0x7c, oder 0x7e, solange beim letzten Check "
    "Einheiten auf dem Turm standen (hasUnitsOntop, C:1873-1875).")
for t, (fn, lines, size, table, extra_en, extra_de) in {
    "Perimeter Turret": ("UpdateTower2 @ 0041e870", "1976-2097", 4, "field419", "", ""),
    "Defense Turret": ("UpdateTower3 @ 0041eb00", "2098-2219", 5, "field420", "", ""),
    "Square Tower": ("UpdateTower4 @ 0041eda0", "2220-2376", 6, "field421", "; " + ONTOP_EN + "; roof picture 0x7a - while units stand on it the "
                     "roof is off and an overlay 0x7b is drawn (C:2369-2371)", "; " + ONTOP_DE + "; Dachbild 0x7a - solange Einheiten oben stehen, "
                     "ist das Dach weg und ein Überbild 0x7b wird gezeichnet (C:2369-2371)"),
    "Round Tower": ("UpdateTower5 @ 0041f110", "2377-2498", 6, "field421", "", ""),
}.items():
    NOTES[t] = ("%s (C:%s): %s; %s (%dx%d tiles)%s." % (fn, lines, TOWER_EN, DOORS_EN % table, size, size, extra_en),
                "%s (C:%s): %s; %s (%dx%d Felder)%s." % (fn, lines, TOWER_DE, DOORS_DE % table, size, size, extra_de))

spec = json.load(io.open(R + "buildings_spec.json", encoding="utf-8"))
de = json.load(io.open(R + "de.json", encoding="utf-8"))
for name, (en, dt) in NOTES.items():
    s = spec["buildings"][name]
    pre = "" if name == "Pitch ditch" else "Code: decompiled_castle.c (C:). "
    s["note"] = pre + en
    partly = any(w in en.lower() for w in ("not read line by line", "not compared"))
    s["stage"] = "B partly: update function dumped, not all read (03.12.2026)" if partly else "B: update function read from the code (03.12.2026)"
    de["exact"][s["note"]] = pre + dt
for p, d in ((R + "buildings_spec.json", spec), (R + "de.json", de)):
    io.open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1))
    os.replace(p + ".tmp", p)
print("notes", len(NOTES))
