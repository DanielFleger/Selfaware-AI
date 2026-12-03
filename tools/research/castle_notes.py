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
        "UpdateMercenaryPost @ 004113c0 (C:2-36): wie die Kaserne, mit 5 statt 10 auf someCount04; " + FLAG_DE + ". Das Anwerben steht nicht in "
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
        "it waits while the no-rush time runs. Its picture from the code is the same as the barracks' (#325) and the mercenary post's (#252).",
        "UpdateOutpostBuilding @ 00411540 (C:76-607), dieselbe Funktion für beide Außenposten: ein Einheiten-Erzeuger. Er hält eine Wache aus 6 "
        "oder 7 Bogenschützen (einmal zufällig; europäische, beim arabischen Außenposten arabische Bogenschützen) und erzeugt alle 1201 "
        "Durchläufe einen fehlenden neu (Zähler 0x4B0 unter 0, C:188-195). Aus der Tabelle field413_0xa04c (eine Zeile je Wellenart, gewählt aus den Bits des Außenpostens, 8 "
        "Arten je Kultur) baut er Angriffstrupps aus Soldaten und Belagerungsgerät - jedes Gerät mit seinen Ingenieuren - und übergibt den "
        "Trupp der KI zum Angriff (aiRegisterTribeAndAssignTarget). Nur im Mehrspieler (nicht GM_SOLITARY, nicht GM_SKIRMISH_SINGLE_PLAYER) wartet er, solange die "
        "Nicht-Angriffszeit läuft. Sein Bild ist laut Code dasselbe wie bei der Kaserne (#325) und beim Söldnerposten (#252)."),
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
        "go back to 0. A pit whose tile no longer belongs to it is removed at once.",
        "UpdateKillingPit @ 0041e650 (C:1880-1975): Zustand 0 verdeckt (eines von 8 Bildern nach einem je Grube festen Wert); Zustand 1 "
        "schnappt zu (Tabelle field418 bis -1) -> Zustand 2 offen, der die Grube nach 2000 Durchläufen ohne Schutt entfernt; die Zustände -1 "
        "/ -2 spielen Tabelle field417 und kehren zu 0 zurück. Eine Grube, deren Kachel ihr nicht mehr gehört, wird sofort entfernt."),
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
        "UpdateGateHouseSmall @ 00423cd0 (C:2757-2929): the same kind of function as the large gatehouse (portcullis, paths, damage pictures); "
        "not compared with it line by line.",
        "UpdateGateHouseSmall @ 00423cd0 (C:2757-2929): dieselbe Art Funktion wie beim großen Torhaus (Fallgitter, Wege, Schadensbilder); nicht "
        "Zeile für Zeile mit ihm verglichen."),
    "Stables": (
        "UpdateStables @ 004174e0 (C:1286-1407): a new horse every 551 updates up to 4 (numberOfAnimals, recountStablesAndHorses); every 6th "
        "update each horse place steps through table field147 - a place whose number is not above randomOutpostField gets a fixed picture "
        "instead (0x2a, 0x29, 0x28, 0x27; C:1324-1387), places beyond the horses stay empty; " + FLAG_EN + " (C:1389-1402).",
        "UpdateStables @ 004174e0 (C:1286-1407): ein neues Pferd alle 551 Durchläufe bis 4 (numberOfAnimals, recountStablesAndHorses); jeden "
        "6. Durchlauf geht jeder Pferdeplatz einen Schritt in Tabelle field147 weiter - ein Platz, dessen Nummer randomOutpostField nicht "
        "übersteigt, bekommt stattdessen ein festes Bild (0x2a, 0x29, 0x28, 0x27; C:1324-1387), Plätze ohne Pferd bleiben leer; " + FLAG_DE + " (C:1389-1402)."),
    "Drawbridge": (
        "UpdateDrawBridge @ 00417b90 (C:1595-1772): raises and lowers with FX_DRAWBRIDGE_RAISING / RAISED / LOWERING / LOWERED / CONTROL "
        "(tables field139, field140). When the raise command comes (drawbridgeState2 = 10) and no unit blocks it, it starts to raise and calls "
        "floodMoatUnderRemovedBuilding (C:1632-1637); lowering calls createWaterForDrawBridge (C:1714). Not read line by line yet.",
        "UpdateDrawBridge @ 00417b90 (C:1595-1772): hebt und senkt sich mit FX_DRAWBRIDGE_RAISING / RAISED / LOWERING / LOWERED / CONTROL "
        "(Tabellen field139, field140). Kommt der Befehl zum Hochziehen (drawbridgeState2 = 10) und steht keine Einheit im Weg, beginnt sie "
        "hochzugehen und ruft floodMoatUnderRemovedBuilding (C:1632-1637); das Herunterlassen ruft createWaterForDrawBridge (C:1714). Noch "
        "nicht Zeile für Zeile gelesen."),
    "Oil smelter": ("UpdateOilSmelter @ 00415e80 (C:942-1285): ten picture tables (field148 to field157) and the sounds FX_POT_OPEN, FX_OIL_REFILL "
                    "and FX_POT_FLARE_UP. Not read line by line yet.",
                    "UpdateOilSmelter @ 00415e80 (C:942-1285): zehn Bildtabellen (field148 bis field157) und die Töne FX_POT_OPEN, FX_OIL_REFILL "
                    "und FX_POT_FLARE_UP. Noch nicht Zeile für Zeile gelesen."),
}
for t, (fn, lines) in {"Look out Tower": ("UpdateTower1 @ 00418c80", "1773-1879"), "Perimeter Turret": ("UpdateTower2 @ 0041e870", "1976-2097"),
                       "Defense Turret": ("UpdateTower3 @ 0041eb00", "2098-2219"), "Square Tower": ("UpdateTower4 @ 0041eda0", "2220-2376"),
                       "Round Tower": ("UpdateTower5 @ 0041f110", "2377-2498")}.items():
    NOTES[t] = ("%s (C:%s): dumped, not read line by line yet." % (fn, lines), "%s (C:%s): ausgelesen, noch nicht Zeile für Zeile gelesen." % (fn, lines))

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
