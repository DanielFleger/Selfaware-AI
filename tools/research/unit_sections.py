"""Unit sections of the SHC wiki page (Plan_SHC_Wiki_Einheiten.md stage C; Daniel 06.12.2026 17:33 "Ja, weiter" after all buildings).

One point per origin group (units.json origin_groups), one section per unit type with the values of the code tables (units.json
'values', unit_values.py from DAT_UnitPropertiesDefinedData, byte-checked against the Team-Liga exe), the Team-Liga values
(liga_ai.json units, written by the rebalancer into the same tables), the game's name (editor button text or cr.tex group 88) and
the game's help text (help_texts.json units). Workers (27 types) have their own sections further up; 3 types are not used.
Rewritten 06.12.2026 after the checker: labels say what the code does with each table (notice 'range' is a tick interval, 'movable'
is a gate for group orders, 'climb towers' means allowed on walls and towers), Liga speedLevel / meleeEngage shown, melee table per
target, missile damage is a base value (halved for siege engines, scaled by fear factor, shot height ...).
"""

import io
import json
import os
import struct

D = os.path.join("data", "research", "shc_wiki")
# table -> (English label, German label, Liga key or None, Liga value converter)
LABELS = [
    ("DAT_BASE_HP", "health", "Lebenspunkte", "health", None),
    ("DAT_ARROW_DAMAGE", "base damage an arrow does to it", "Grundschaden, den ein Pfeil ihr macht", "arrowDamage", None),
    ("DAT_BOLT_DAMAGE", "base damage a crossbow bolt does to it", "Grundschaden, den ein Armbrustbolzen ihr macht", "xbowDamage", None),
    ("DAT_STONE_DAMAGE", "base damage a sling stone does to it", "Grundschaden, den ein Schleuderstein ihr macht", "stoneDamage", None),
    ("DAT_UNIT_MOVEMENT_SPEED_ARRAY", "speed level (smaller = faster)", "Tempostufe (kleiner = schneller)", "speedLevel", None),
    ("DAT_UNIT_ENEMY_NOTICE_RANGE", "how often it looks for the nearest enemy (every value + 1 ticks)",
     "wie oft sie den nächsten Feind sucht (alle Wert + 1 Takte)", None, None),
    ("DAT_UNIT_CAN_MELEE", "starts melee fights itself", "greift selbst im Nahkampf an", "meleeEngage", lambda v: int(bool(v))),
    ("DAT_ABLE_TO_CLIMB_TOWERS", "may go onto walls and towers", "darf auf Mauern und Türme", "allowedOnWalls", lambda v: int(bool(v))),
    ("DAT_UNIT_CLIMB", "counts as climbing for path finding (unitCanClimb)", "zählt als kletternd für die Wegsuche (unitCanClimb)", None, None),
    ("DAT_NotBlessableUnits", "cannot be blessed (1 = yes)", "kann nicht gesegnet werden (1 = ja)", None, None),
    ("DAT_UNIT_MOVABLE", "takes group move and attack orders", "nimmt Gruppen-Lauf- und Angriffsbefehle an", None, None),
]
NAMED_BY_REBALANCER = {"DAT_SomeUnitStatMatrix5": "jesterUnfriendly", "field66_0x7774": "meleeImmunity"}
SIEGE = {39, 40, 41, 58, 59, 60, 61, 77}  # source: processEntityDamageToUnit @ 00531920 bVar8 types (checker 06.12.2026)
LIGA_ONLY = [("buildingDamage", "damage to buildings (rebalancer key)", "Schaden an Gebäuden (rebalancer-Schlüssel)"),
             ("fortificationDamage", "damage to fortifications (rebalancer key)", "Schaden an Befestigungen (rebalancer-Schlüssel)"),
             ("wallDamage", "damage to walls (rebalancer key)", "Schaden an Mauern (rebalancer-Schlüssel)"),
             ("powerLevel", "strength for triggers like the dog cage (rebalancer key)", "Stärke für Auslöser wie den Hundezwinger (rebalancer-Schlüssel)")]


_WARN_EN = "at most every 30 seconds of real time"  # time: UpdateAssassin @ 005744d0 line 625, 30000 < timeGetTime() difference in ms
_WARN_DE = "höchstens alle 30 Sekunden echter Zeit"  # time: UpdateAssassin @ 005744d0 line 625, 30000 < timeGetTime() difference in ms
_DIG = ("digs and fills moats: each full dig animation adds 1 to the tile's progress, at 4 the tile is dug out (height 0, moat "
        "bit 0x40000000); filling takes 1 off per animation, at 0 the tile is land again (height 8). It stops when another unit "
        "stands on the tile. How long one dig animation takes was not read. Team-Liga: the fix o_fix_moat_digging_unit_disappearing "
        "is loaded (ucp3.log 30.11.2026; what it changes was not read)",
        "hebt Gräben aus und schüttet sie zu: jeder volle Grab-Durchgang zählt 1 auf den Fortschritt des Felds, bei 4 ist das Feld "
        "ausgehoben (Höhe 0, Graben-Bit 0x40000000); Zuschütten nimmt je Durchgang 1 weg, bei 0 ist das Feld wieder Land (Höhe 8). "
        "Steht eine andere Einheit auf dem Feld, bricht sie ab. Wie lange ein Grab-Durchgang dauert, ist nicht gelesen. Team-Liga: "
        "der Fix o_fix_moat_digging_unit_disappearing ist geladen (ucp3.log 30.11.2026; was er ändert, ist nicht gelesen)")
_SRC_DIG = ("advanceMoatDigProgress @ 00500500 lines 13-27, removeMoat @ 005113f0 lines 12-32, called from %s; advanceMoatDigProgress is called only by these 6 (6 calls in "
            "the exe, counted 17.12.2026), removeMoat also by ClickDestroy at 0x48276f, the player's delete")
_PITCH_ORDER = ("lights pitch ditches on the player's order: the group order to light pitch goes only to Archers and Arabian bows "
                "of the group (whether a brazier is needed for it was not read). The game's own lighting: in a skirmish only an "
                "AI's Arabian bow that stands near a brazier and whose target stands on the pitch ditch (base game); the "
                "automatic search for the nearest archer within about 50 tiles runs only outside skirmish, multiplayer, editor "
                "and Siege That",
                "zündet auf Befehl des Spielers Pechgräben an: der Gruppenbefehl, Pech anzuzünden, geht nur an Bogenschützen und "
                "arabische Bogenschützen der Gruppe (ob dafür eine Kohlenpfanne nötig ist, ist nicht gelesen). Von selbst zündet "
                "im Gefecht nur ein arabischer Bogenschütze einer KI, der nahe an einer Kohlenpfanne steht und dessen Ziel auf dem "
                "Pechgraben steht (Grundspiel); die automatische Suche nach dem nächsten Bogenschützen in etwa 50 Feldern läuft "
                "nur außerhalb von Gefecht, Mehrspieler, Editor und Siege That")
_SRC_PITCH = ("giveTribeAnInstruction @ 00527c80 lines 1479-1512; lightPitchIfNecessary @ 0051c1a0 lines 18-40 (called from "
              "UpdateArabianArcher @ 00570400 line 399); giveLightPitchInstructionToUnitClosestToPitch @ 0051bf70, only via "
              "aiControlNonSkirmishUnitMovement @ 00520f70 lines 18-23")
_PITCH_LIGA_EN = (" In the Team-Liga the fix ai_fix_crusader_archers_pitch is loaded (ucp3.log 30.11.2026), which "
                  "lets AI Archers light pitch too: its hook at 0x55bb79 in UpdateCrusaderArcher calls lightPitchIfNecessary @ 0051c1a0, "
                  "the check Arabian archers already make (ucp2-legacy-2.15.1.zip port/ai_fix_crusader_archers_pitch.lua; read 17.12.2026).")
_PITCH_LIGA_DE = (" In der Team-Liga ist der Fix ai_fix_crusader_archers_pitch geladen (ucp3.log 30.11.2026), der auch "
                  "KI-Bogenschützen anzünden lässt: sein Haken bei 0x55bb79 in UpdateCrusaderArcher ruft lightPitchIfNecessary @ 0051c1a0, "
                  "die Prüfung, die arabische Bogenschützen schon machen (ucp2-legacy-2.15.1.zip port/ai_fix_crusader_archers_pitch.lua; gelesen 17.12.2026).")
# special abilities per unit type (units stage D, read 06.12.2026; Daniel 06.12.2026 18:46 "Ja, weiter"): (en, de, source)
SPECIALS = {
    22: [_DIG + (_SRC_DIG % "UpdateCrusaderArcher @ 0055a800 lines 830, 901",),
         (_PITCH_ORDER[0] + _PITCH_LIGA_EN, _PITCH_ORDER[1] + _PITCH_LIGA_DE, _SRC_PITCH)],
    24: [_DIG + (_SRC_DIG % "UpdateSpearman @ 0055da50 lines 353, 430",)],
    25: [_DIG + (_SRC_DIG % "UpdatePikeman @ 0055f110 line 411",)],
    26: [_DIG + (_SRC_DIG % "UpdateMaceman @ 00560700 line 313",)],
    30: [_DIG + (_SRC_DIG % "UpdateEngineer @ 00564250 line 476",)],
    71: [_DIG + (_SRC_DIG % "UpdateSlave @ 00571c00 lines 278, 355",)],
    70: [_PITCH_ORDER + (_SRC_PITCH,),
         ("near a brazier it shoots a different missile kind: 0x5b instead of the normal arrow, 0x5d when lighting pitch "
          "(the code gives these kinds no name; that they burn was not read)",
          "nahe an einer Kohlenpfanne schießt er eine andere Geschossart: 0x5b statt des normalen Pfeils, 0x5d beim Pech-Anzünden "
          "(der Code gibt diesen Arten keinen Namen; dass sie brennen, ist nicht gelesen)",
          "UpdateArabianArcher @ 00570400 lines 389-402")],
    73: [("climbs walls with a hook: throws it (three throw animations: height difference below 70, below 160, above), climbs "
           "until it has done (height difference - 35) climbing steps, then walks on along the top. The owner of the wall hears a "
           "warning (General_Warning18.wav) " + _WARN_EN + " - not when the climber is on his team; the wait is shared by all "
           "assassins",
           "klettert mit einem Haken auf Mauern: wirft ihn (drei Wurf-Animationen: Höhenunterschied unter 70, unter 160, darüber), "
           "klettert, bis er (Höhenunterschied - 35) Kletterschritte gemacht hat, und läuft oben weiter. Der Besitzer der Mauer "
           "hört " + _WARN_DE + " eine Warnung (General_Warning18.wav) - nicht, wenn der Kletterer in seinem Team ist; die "
           "Wartezeit gilt für alle Meuchelmörder zusammen",
           "UpdateAssassin @ 005744d0 lines 578-699, 623-632"),
          ("stays hidden from enemy shooters: a shooter picks it on its own only when the assassin's nearest selectable enemy "
           "(soldiers, lord, slaves ... - not workers or peasants; any of its enemies, in a team game also a third player) stands "
           "within about 20 tiles of it. The game stores that distance only every 128 ticks; shooters who have seen it keep "
           "shooting for up to about 300 ticks. Editor test (17.10.2026, install not noted): found up to 20 tiles by bowmen, 15 by "
           "slingers, 10 by fire throwers. Attacking a building shows it on the screen and the minimap but not to the shooters "
           "(measured); striking units: open. Melee fighters chase it like any unit, depending on their stance",
           "bleibt für feindliche Schützen verdeckt: ein Schütze wählt ihn von sich aus nur, wenn der nächste wählbare Feind des "
           "Meuchelmörders (Soldaten, Burgherr, Sklaven ... - nicht Arbeiter oder Bauern; jeder seiner Gegner, im Teamspiel auch ein "
           "Dritter) in etwa 20 Feldern von ihm steht. Diesen Abstand speichert das Spiel nur alle 128 Takte; Schützen, die ihn "
           "gesehen haben, schießen bis etwa 300 Takte weiter. Editor-Test (17.10.2026, Installation nicht notiert): gefunden bis "
           "20 Felder von Bogenschützen, 15 von Schleuderschützen, 10 von Feuerwerfern. Ein Gebäudeangriff zeigt ihn auf dem "
           "Bildschirm und der Minikarte, aber nicht den Schützen (gemessen); beim Zuschlagen auf Einheiten offen. Nahkämpfer "
           "verfolgen ihn wie jede Einheit, je nach Haltung",
           "Wissensregister L75, L76, L77, L91 and L81 (editor measurement, docs/research/Wissensregister.md line 258); "
           "updateUnits @ 00579300 lines 380-383, acquireShootTarget @ 0054b0d0 lines 295-296")],
    74: [("shoots while riding: on a walk it checks at every 101st call - if it is not already shooting - whether its nearest "
          "enemy is closer than 432 fine units (54 tiles; Team-Liga 320 = 40 tiles) and it finds a target, then shoots without "
          "stopping (tested in the game: it shoots while walking, the crossbowman does not)",
          "schießt im Reiten: auf dem Weg prüft er bei jedem 101. Aufruf - wenn er nicht schon schießt -, ob sein nächster Feind "
          "näher als 432 Feinmaß ist (54 Felder; Team-Liga 320 = 40 Felder) und er ein Ziel findet, und schießt dann ohne "
          "anzuhalten (im Spiel getestet: er schießt im Laufen, der Armbrustschütze nicht)",
          "UpdateHorseArcher @ 0057ab50 lines 156-169, HorseArcher_DoShooting @ 00575820; Liga: code_abgleich.json 0057af36 "
          "(0x1b0 -> 0x140); Wissensregister S31")],
    76: [("editor test against a standing assassin (17.10.2026, install not noted): finds it up to 10 tiles away; it died after "
          "on average about 37 health per tick (12,500 health in 337 ticks, one run per distance). How fire spreads is part of "
          "the damage that is not from units (next stage)",
          "Editor-Test gegen einen stehenden Meuchelmörder (17.10.2026, Installation nicht notiert): findet ihn bis 10 Felder weit; "
          "er starb nach im Schnitt etwa 37 Lebenspunkten je Takt (12.500 Lebenspunkte in 337 Takten, ein Lauf je Abstand). Wie "
          "Feuer sich ausbreitet, gehört zum Schaden, der nicht von Einheiten kommt (nächste Stufe)",
          "Wissensregister L81 (editor measurement, docs/research/Wissensregister.md line 258); 337-339 ticks from the first loss to death, recomputed 17.12.2026 "
          "from data/research/editor_messung_20261017_233353.jsonl")],
}


_WOLF_EN = "at most every 90 seconds of real time"  # time: UpdateLion @ 0056b0e0 line 180, 0x15f91 ms of timeGetTime()
_WOLF_DE = "höchstens alle 90 Sekunden echter Zeit"  # time: UpdateLion @ 0056b0e0 line 180, 0x15f91 ms of timeGetTime()


def siege_base(kind, t):
    """Fixed damage of a siege missile to unit type t in the base game (processEntityDamageToUnit @ 00531920 lines 194-275)."""
    lord, shield, ball, fball, mang, cata, treb, ram, tower = 55, 60, 61, 77, 41, 39, 40, 59, 58  # source: units.json type numbers
    if t == lord:
        return 50  # source: 00531920 lines 197-198, 209-210, 239, 244-245
    if kind == "mangonel":  # source: 00531920 lines 206-235
        return {shield: 1500, ball: 1000, fball: 1000, mang: 500, cata: 5000, treb: 5000, ram: 10000, tower: 10000}.get(t, 30000)
    if kind == "ballista":  # source: 00531920 lines 242-271 (fire ballista two thirds, lines 272-275)
        return {shield: 500, ball: 2000, mang: 2000, fball: 2000, cata: 2500, treb: 4000, ram: 20000, tower: 20000}.get(t, 10000)
    return 30000  # source: 00531920 lines 238-240 (catapult and trebuchet stones: 50 + 29950)


# animation strips the session looked at by eye per unit type (stage H, 06.12.2026; rule: each row keeps one direction) - EN, DE
ANIM_EYE = {
    22: ("reload, aim upwards (aim height -1), shoot, the death in the opposite direction, running, climbing a ladder",
         "Nachladen, Zielen nach oben (Zielhöhe -1), Schießen, das Sterben in Gegenrichtung, Rennen, Klettern auf der Leiter"),
    23: ("shoot (aim height 1), death; the pictures at the climbing offset", "Schießen (Zielhöhe 1), Sterben; die Bilder beim "
         "Kletter-Versatz"),
    24: ("melee, waiting, running, climbing a ladder", "Nahkampf, Warten, Rennen, Klettern auf der Leiter"),
    25: ("melee at a higher and at a lower target", "Nahkampf gegen ein höheres und ein tieferes Ziel"),
    26: ("melee (field51), running, climbing a ladder", "Nahkampf (field51), Rennen, Klettern auf der Leiter"),
    27: ("walk, melee, stand, death", "Laufen, Nahkampf, Stehen, Sterben"),
    28: ("walk, death, melee with both riders, wall attack (rider only), running with both riders and the attack run",
         "Laufen, Sterben, Nahkampf mit beiden Reitern, Mauerangriff (nur Reiter), Rennen mit beiden Reitern und der Angriffsritt"),
    70: ("shoot", "Schießen"),
    71: ("walk (8 pictures)", "Laufen (8 Bilder)"),
    72: ("aim at a higher target (aim height -1)", "Zielen auf ein höheres Ziel (Zielhöhe -1)"),
    73: ("standing (table 0), throwing the hook at a high wall", "Stehen (Tabelle 0), Hakenwurf an eine hohe Mauer"),
    74: ("riding with the rider, shooting 1/3, shooting while riding (the horse gallops, the rider draws and shoots)",
         "Reiten mit Reiter, Schießen 1/3, Schießen im Ritt (das Pferd galoppiert, der Reiter spannt und schießt)"),
    75: ("melee", "Nahkampf"),
    76: ("shoot", "Schießen"),
    5: ("digging in (US_STAND_UPUnk), waiting (table field225), the other deaths (US_STONE_DEATH_03 and the states sharing it)",
        "Eingraben (US_STAND_UPUnk), Warten (Tabelle field225), die übrigen Tode (US_STONE_DEATH_03 und die Zustände, die ihn "
        "teilen)"),
    29: ("state 2 with the ladder; the ladder at the wall (he holds it upright, 8 directions)",
         "Zustand 2 mit der Leiter; die Leiter an der Mauer (er hält sie aufgerichtet, 8 Richtungen)"),
    30: ("sitting down (table field187); walking with the pot (0x1f5), walking with pitch (0x2bd), standing with the pot (0x275)",
         "Hinsetzen (Tabelle field187); Laufen mit dem Topf (0x1f5), Laufen mit Pech (0x2bd), Stehen mit dem Topf (0x275)"),
    37: ("melee (table field71)", "Nahkampf (Tabelle field71)"),
    55: ("the gesture (table field311)", "die Geste (Tabelle field311)"),
    # checker 06.12.2026 (ROT 1, 2, GELB 8): the corrected load / fire strips looked at again
    39: ("load (the arm is pulled back) and fire (the arm whips up with the stone), with the crew",
         "Laden (der Wurfarm wird zurückgezogen) und Abschuss (der Arm schnellt mit dem Stein hoch), mit Mannschaft"),
    40: ("standing with all three layers; fire (the arm swings over and throws)",
         "Stehen mit allen drei Schichten; Abschuss (der Arm schwingt über und wirft)"),
    41: ("fire with the crew (the arm whips up)", "Abschuss mit Mannschaft (der Arm schnellt hoch)"),
    59: ("ramming with all three layers", "Rammen mit allen drei Schichten"),
    60: ("moving", "Bewegen"),
    61: ("fire with the crew (looked at under its old name 'reload')", "Abschuss mit Mannschaft (angesehen unter dem alten Namen "
         "„Nachladen“)"),
    77: ("moving with the crew", "Bewegen mit Mannschaft"),
}
# speeds the code sets while the unit works, overriding its table value (every write to movementSpeed in the export searched 17.12.2026,
# also the ones written through an offset of units[0]; lord read again 18.12.2026)
CODE_SPEED = {
    55: ("path index + 2, at most 4; 2 while aiming, on his idle walk, on the way to a building and on the way to an ordered place; 1 "
         "on the way to his keep (UpdateLord @ 0056c560 lines 210-213, 233, 110, 363, 594, 452)",
         "Wegindex + 2, höchstens 4; 2 beim Zielen, beim Gang im Leerlauf, auf dem Weg zu einem Gebäude und zu einem befohlenen Ort; "
         "1 auf dem Weg zu seinem Bergfried (UpdateLord @ 0056c560 Zeilen 210-213, 233, 110, 363, 594, 452)"),
    2: ("2 (UpdateBurningMan @ 0053bc20 line 42)", "2 (UpdateBurningMan @ 0053bc20 Zeile 42)"),
    47: ("20, 3 or 1 (UpdateCamel @ 0053be00 lines 48, 68, 72)", "20, 3 oder 1 (UpdateCamel @ 0053be00 Zeilen 48, 68, 72)"),
    64: ("1 (UpdateChild @ 005477c0 line 176)", "1 (UpdateChild @ 005477c0 Zeile 176)"),
    30: ("1 without, 2 with a load or pot; 2 in AI behaviour 10 (UpdateEngineer lines 40, 931, 1153)",
         "1 ohne, 2 mit Last oder Topf; 2 bei KI-Verhalten 10 (UpdateEngineer Zeilen 40, 931, 1153)"),
    5: ("5 (UpdateTunneler line 259)", "5 (UpdateTunneler Zeile 259)"),
    57: ("6 or 2, also 1 and 4 - path value, at least 1 (UpdateJester @ 0056e190 lines 60, 195-198, written through an offset; the Team-Liga changes this lower limit, code_abgleich.json 0056e61a)", "6 oder 2, auch 1 und 4 - Wegwert, mindestens 1 (UpdateJester @ 0056e190 Zeilen 60, 195-198, über einen Versatz geschrieben; die Team-Liga ändert diese Untergrenze, code_abgleich.json 0056e61a)"),
    35: ("6 to 9 at random (UpdateDrunkard)", "6 bis 9 zufällig (UpdateDrunkard)"),
    67: ("3 on the way home, 20, 1 or 2 in other states (UpdateCageDog @ 0056f9b0 lines 86, 121, 157, 162, 178, 215, 220)",
         "3 auf dem Heimweg, 20, 1 oder 2 in anderen Zuständen (UpdateCageDog @ 0056f9b0 Zeilen 86, 121, 157, 162, 178, 215, 220)"),
    45: ("20, 3, 2 or 1 (UpdateLion @ 0056b0e0 lines 52, 70, 75, 91, 126, 131)",
         "20, 3, 2 oder 1 (UpdateLion @ 0056b0e0 Zeilen 52, 70, 75, 91, 126, 131)"),
    46: ("40, or 1 or 2 by its fixed random value (UpdateRabbit @ 00542630 lines 101, 111, 119)", "40, oder 1 bzw. 2 nach seinem festen Zufallswert (UpdateRabbit @ 00542630 Zeilen 101, 111, 119)"), 44: ("1 to 3, 20 in two branches (UpdateDeer @ 00541de0 lines 23-29, 60, 81, 112)",
                                                       "1 bis 3, 20 in zwei Zweigen (UpdateDeer @ 00541de0 Zeilen 23-29, 60, 81, 112)"),
    51: ("2 (UpdateCow)", "2 (UpdateCow)"), 63: ("2 (UpdateMother)", "2 (UpdateMother)"), 54: ("2 (UpdateGhost)", "2 (UpdateGhost)"),
}


# Liga key -> field of the part 9 data (siege_values.json)
SIEGE_KEY = {"buildingDamage": "building", "fortificationDamage": "fortification", "wallDamage": "wall"}
# units with one value for every target (read 18.12.2026): value, where it was read, note
ONE_DAMAGE = {
    59: (50, "UpdateBatteringRam @ 005459b0 lines 356-360", None),  # source: PUSH 0x32 at 0054624c
    71: (8, "UpdateSlave @ 00571c00 lines 568-589",  # source: argument 8 in line 576
         ("only at buildings that cannot burn - all others he sets on fire",
          "nur an Gebäuden, die nicht brennen können - alle anderen zündet er an")),
}


def siege_damage():
    """Damage to buildings / towers / walls per unit type, as read for part 9: {type: (values, where it was read)}."""
    d = os.path.join("data", "research", "shc_wiki")
    units = json.load(io.open(os.path.join(d, "siege_values.json"), encoding="utf-8"))["units"]
    extra = json.load(io.open(os.path.join(d, "siege_rules.json"), encoding="utf-8"))["extra_units"]
    out = {u["type"]: (u, "%s (siege_values.json)" % u["function"]) for u in units}
    out.update({u["type"]: (u, u["source"].split(";")[0]) for u in extra})
    return out


def points(liga_path, h):
    """h: helpers from worker_knowledge_sheet (ui, mv, esc, src, rtable, german, cr_en, UI)."""
    ui, mv, esc, src, rtable, german, cr_en, UI = (h[k] for k in ("ui", "mv", "esc", "src", "rtable", "german", "cr_en", "UI"))
    units = json.load(io.open(os.path.join(D, "units.json"), encoding="utf-8"))
    us = units["units"] if isinstance(units["units"], list) else list(units["units"].values())
    by_type = {u["type"]: u for u in us}
    liga = json.load(io.open(liga_path, encoding="utf-8"))["units"]
    rec = json.load(io.open(os.path.join(D, "recruit_tables.json"), encoding="utf-8"))
    pic_name = {r["type"]: r for rows in rec["pages"].values() for r in rows}
    pp = os.path.join(D, "unit_portraits.json")
    portraits = json.load(io.open(pp, encoding="utf-8"))["units"] if os.path.exists(pp) else {}
    help_u = json.load(io.open(os.path.join(D, "help_texts.json"), encoding="utf-8"))["units"]
    g88_en = cr_en(88)
    rp = os.path.join(D, "unit_ranges.json")
    ranges = json.load(io.open(rp, encoding="utf-8"))["units"] if os.path.exists(rp) else {}

    def names(t):
        r = pic_name.get(t)
        if r and r["name_source"] != "no game text found":
            return r["name"]["en"], r["name"]["de"]
        if t < len(g88_en) and g88_en[t]:
            return g88_en[t], german().game(88, t)
        return None, None

    out = []
    # animation strips per unit (stage H)
    siege_dmg = siege_damage()
    ufp = os.path.join("data", "research", "worker_states", "unit_frames_by_state.json")
    unit_frames = {k: v for k, v in json.load(io.open(ufp, encoding="utf-8")).items() if not k.startswith("_")} if os.path.exists(ufp) else {}
    udp = os.path.join("data", "research", "worker_states", "unit_frames_draft.json")
    unit_draft = json.load(io.open(udp, encoding="utf-8"))["units"] if os.path.exists(udp) else {}
    unit_fn = {int(k): v["function"] for k, v in unit_draft.items()}
    # vanilla troop values (powerLevel) as the rebalancer's schema lists them (final checker 06.12.2026: they were "not read")
    power_base = {}
    rb = os.path.join(liga_path.split(os.sep + "plugins" + os.sep)[0] if os.sep + "plugins" + os.sep in liga_path
                      else liga_path.split("/plugins/")[0], "modules", "rebalancer-1.1.3.zip")
    if os.path.exists(rb):
        import zipfile
        z = zipfile.ZipFile(rb)
        schema = json.loads(z.read([n for n in z.namelist() if n.endswith("config_schema.json")][0]).decode("utf-8", "replace"))

        def find_desc(o):
            if isinstance(o, dict):
                if isinstance(o.get("powerLevel"), dict) and "description" in o["powerLevel"]:
                    return o["powerLevel"]["description"]
                for v in o.values():
                    r_ = find_desc(v)
                    if r_:
                        return r_
            return None

        for line in (find_desc(schema) or "").split("\n")[1:]:
            name_, _, val = line.partition(":")
            if val.strip().isdigit():
                power_base[name_.strip()] = int(val)
    # how a missile's damage is computed (stage D; processEntityDamageToUnit @ 00531920, read 06.12.2026)
    lr = json.load(io.open(liga_path, encoding="utf-8")).get("reduce_height_advantage")
    # units on buildings and crenels - a summary of the checked rows of 06.12.2026 (order_rows in worker_knowledge_sheet.py,
    # stage F) and the crenel rule of the building 'Crenulated Wall'; rewritten 07.12.2026 after a first version contradicted them
    out.append({"titel": "3. Units: on buildings and crenels", "hint": "isTowerTileOvercrowdedByCurrentPlayer @ 00536780, moveToFreeTileNearby @ 0054c610, setMoveDelayForUnitsOnSameTiles @ 0052f260", "rat": "", "html":
        "<h3 id='units-places'>%s</h3><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul>" % (
            ui("Units on buildings and crenels", "Einheiten auf Gebäuden und Zinnen"),
            ui("How many own units a human player's mouse order lets onto a tower or keep: the row 'own units on it (move order)' "
               "of each tower and keep in part 2 - from 5 to 121 places (size x size, the look-out tower a fixed 5; "
               "isTowerTileOvercrowdedByCurrentPlayer @ 00536780). Gatehouses and the manor house are not asked; AI orders do not "
               "pass this check.",
               "Wie viele eigene Einheiten der Mausbefehl eines Menschen auf einen Turm oder Bergfried lässt: die Zeile „eigene "
               "Einheiten darauf (Bewegungsbefehl)“ bei jedem Turm und Bergfried in Teil 2 - 5 bis 121 Plätze (Größe x Größe, der "
               "kleinste Turm fest 5; isTowerTileOvercrowdedByCurrentPlayer @ 00536780). Torhäuser und das Herrenhaus fragt die "
               "Prüfung nicht ab; KI-Befehle laufen nicht durch sie."),
            ui("Once up there, a soldier that shares a tile walks to an empty tile (moveToFreeTileNearby @ 0054c610 lines 12-34): "
               "on wall and gatehouse tiles over the connected walls and gatehouses, on tower and keep tiles only within the same "
               "building, at most 25 steps.",
               "Oben angekommen geht ein Soldat, der sich ein Feld teilt, zu einem leeren Feld (moveToFreeTileNearby @ 0054c610 "
               "Zeilen 12-34): auf Mauer- und Torhausfeldern über die verbundenen Mauern und Torhäuser, auf Turm- und "
               "Bergfriedfeldern nur im selben Gebäude, höchstens 25 Schritte weit."),
            ui("With no empty tile left they stay stacked - no limit per tile: the units of a tile hang in one list, the loops stop "
               "only at 2000; on a shared tile the faster units wait (setMoveDelayForUnitsOnSameTiles @ 0052f260 lines 28-89).",
               "Ist kein Feld mehr leer, bleiben sie gestapelt - ohne Grenze je Feld: die Einheiten eines Feldes hängen in einer "
               "Liste, die Schleifen enden erst bei 2000; auf einem geteilten Feld warten die schnelleren Einheiten "
               "(setMoveDelayForUnitsOnSameTiles @ 0052f260 Zeilen 28-89)."),
            ui("Crenels: units can stand on the crenel tiles without a merlon; a merlon tile (bit 0x400000, the checkerboard) gets "
               "no path connection - see the building 'Crenulated Wall' in part 2.",
               "Zinnen: Einheiten können auf den Zinnenfeldern ohne Klotz stehen; ein Klotzfeld (Bit 0x400000, das Schachbrett) "
               "bekommt keine Wegverbindung - siehe das Gebäude „Zinnenwall“ in Teil 2.")),
        })
    out.append({"titel": "3. Units: how missile damage works", "hint": "processEntityDamageToUnit @ 00531920", "rat": "", "html":
        "<h3 id='units-missiles'>%s</h3><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul>%s" % (
            ui("How missile damage works", "Wie Geschossschaden entsteht"),
            ui("Arrows, sling stones and crossbow bolts: the target's table value for that kind (rows in each entry below).",
               "Pfeile, Schleudersteine und Armbrustbolzen: der Tabellenwert des Ziels für diese Art (Zeilen in jedem Eintrag unten)."),
            ui("Then the fear factor of the shooter's owner changes it (ComputeDamageFearFactorBonus @ 005311f0: damage x (level + "
               "20) x 5 / 100; in the Team-Liga this function jumps into module code, code_abgleich 0x531200 - per rebalancer "
               "init.lua lines 1354-1373 it computes damage x combat_bonus[level + 5] / 100 from liga_ai.json, 80 to 140 %, see "
               "4. Fear factor), siege engines take half.",
               "Dann ändert ihn der Angstfaktor des Schützen-Besitzers (ComputeDamageFearFactorBonus @ 005311f0: Schaden x (Stufe + "
               "20) x 5 / 100; in der Team-Liga springt diese Funktion in Modul-Code, code_abgleich 0x531200 - laut rebalancer "
               "init.lua Zeilen 1354-1373 rechnet er Schaden x combat_bonus[Stufe + 5] / 100 aus liga_ai.json, 80 bis 140 %, siehe "
               "4. Angstfaktor), Belagerungsgeräte nehmen die Hälfte."),
            ui("Missiles of siege engines (catapult, trebuchet, mangonel, tower and fire ballista) use none of this: they do a fixed "
               "amount per target kind (row 'damage from siege missiles' in each entry); more than 20,000 kills at once. Catapult, "
               "trebuchet and a human player's mangonel also hit their own team, ballista bolts never, and own siege missiles never "
               "hurt shields, rams and siege towers (lines 159-170, 194-291). Team-Liga: the rebalancer sets these per unit "
               "(mangonelDamage, ballistaBoltDamage, catapultRockDamage, trebuchetRockDamage; 78 changed instructions in this "
               "function, code_abgleich of 03.11.2026).",
               "Geschosse von Belagerungsgeräten (Katapult, Tribok, Mange, Balliste und Feuerballiste) nutzen nichts davon: sie "
               "machen einen festen Wert je Zielart (Zeile 'Schaden durch Belagerungsgeschosse' in jedem Eintrag); über 20.000 "
               "tötet sofort. Katapult, Tribok und die Mange eines menschlichen Spielers treffen auch das eigene Team, "
               "Ballistenbolzen nie, und eigene Belagerungsgeschosse verletzen nie Schutzschilde, Rammen und Belagerungstürme "
               "(Zeilen 159-170, 194-291). Team-Liga: der rebalancer setzt diese Werte je Einheit (mangonelDamage, "
               "ballistaBoltDamage, catapultRockDamage, trebuchetRockDamage; 78 geänderte Befehle in dieser Funktion, code_abgleich "
               "vom 03.11.2026)."),
            ui("Shooting upwards: when the missile starts more than 30 height units below the target, it does a third - a ballista bolt "
               "half, and an engineer carrying something takes a twentieth (lines 318-329).",
               "Schuss nach oben: startet das Geschoss mehr als 30 Höheneinheiten unter dem Ziel, macht es ein Drittel - ein "
               "Ballistenbolzen die Hälfte, und ein Baumeister mit Last nimmt ein Zwanzigstel (Zeilen 318-329)."),
            ui("Team-Liga: reduce_height_advantage = %s is switched on but does nothing there - the rebalancer applies it only to "
               "SHC Extreme (ucp3.log 30.11.2026 line 1182: 'only available for SHC Extreme!', init.lua lines 1691-1693), and the "
               "Liga runs the other exe; so the third stays." % lr,
               "Team-Liga: reduce_height_advantage = %s ist eingeschaltet, wirkt dort aber nicht - der rebalancer setzt es nur bei "
               "SHC Extreme (ucp3.log 30.11.2026 Zeile 1182: 'only available for SHC Extreme!', init.lua Zeilen 1691-1693), und die "
               "Liga startet die andere exe; das Drittel bleibt also." % lr),
            src("processEntityDamageToUnit @ 00531920 lines 270-329; Liga: config_schema.json reduce_height_advantage")
            + "<p>%s</p>%s" % (ui(
                "Range against units: a shooter reaches a unit when the flat distance in tiles is within its range "
                "(dx² + dy² ≤ range²) - standing higher does not reach further. Height counts for the free flight path "
                "(computeLineOfSightDistance @ 00402e20, not read here), for a value the code sets when the two stand more than 70 "
                "height units apart (jugglerCount, lines 156-164; what it changes is not read) and for the damage above. Units "
                "without an entry of their own (%s, %s) take the archer's range in the base game; the Team-Liga gives them their "
                "own. Shots at buildings, walls and the ground are checked elsewhere (not read here)." % (names(70)[0], names(74)[0]),
                "Reichweite gegen Einheiten: ein Schütze erreicht eine Einheit, wenn der Abstand in Feldern auf ebener Karte in "
                "seiner Reichweite liegt (dx² + dy² ≤ Reichweite²) - wer höher steht, schießt nicht weiter. Die Höhe "
                "zählt für die freie Flugbahn (computeLineOfSightDistance @ 00402e20, hier nicht gelesen), für einen Wert, den "
                "der Code setzt, wenn beide mehr als 70 Höheneinheiten auseinander stehen (jugglerCount, Zeilen 156-164; was er "
                "bewirkt, ist nicht gelesen), und für den Schaden oben. Einheiten ohne eigenen Eintrag (%s, %s) nehmen im "
                "Grundspiel die Reichweite des Bogenschützen; die Team-Liga gibt ihnen eigene. Schüsse auf Gebäude, Mauern "
                "und Boden prüft anderer Code (hier nicht gelesen)." % (names(70)[1], names(74)[1])),
                src("acquireShootTarget @ 0054b0d0 lines 55-127, 156-164, 305; Liga: rebalancer templates.lua range_split_asm1")))})
    # how fast units walk on which ground (stage D; calculateUnitMovementSpeed @ 0052f7e0, read 06.12.2026 and held against the
    # measured walking model src/selfaware/services/laufmodell.py, docs/plans/alt_20261104/Wissensregister.md L190, Wissensregister S120 / S129)
    climb = [("1", "+0", None), ("2-3", "+1", None), ("4-7", "+3", None), ("8-11", "+4", 8), ("12-16", "+5", 12),
             ("17+", "+0", None)]  # source: calculateUnitMovementSpeed @ 0052f7e0 lines 57-96 (third value: movementRunUpTime)
    out.append({"titel": "3. Units: how fast units walk", "hint": "calculateUnitMovementSpeed @ 0052f7e0", "rat": "", "html":
        "<h3 id='units-speed'>%s</h3><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul>%s%s%s%s" % (
            ui("How fast units walk", "Wie schnell Einheiten laufen"),
            ui("Each unit has a speed level (in its table; smaller = faster). The game moves it one step every (speed level + "
               "ground surcharges + run + crowding delay + 1) ticks; a running unit (run 1 or 2, stateBasedSpeed) covers run + 1 "
               "micro steps per step, and 8 micro steps make a tile - so running is faster overall (updateUnits lines 551-565; "
               "measured in Wissensregister L190: run is running, not braking).",
               "Jede Einheit hat eine Tempostufe (in ihrer Tabelle; kleiner = schneller). Das Spiel bewegt sie alle (Tempostufe + "
               "Boden-Aufschläge + Rennen + Gedränge-Verzögerung + 1) Takte einen Schritt weiter; eine rennende Einheit "
               "(Rennen 1 oder 2, stateBasedSpeed) schafft je Schritt Rennen + 1 Mikroschritte, 8 Mikroschritte sind ein Feld - "
               "Rennen ist also insgesamt schneller (updateUnits Zeilen 551-565; gemessen in Wissensregister L190: Rennen, nicht Bremse)."),
            ui("Measured on flat ground on 12.11.2026 in the editor (install not noted; the swordsman's 3 and the Arabian swordsman's 2 "
               "are the Liga's levels): speed level 1 = 12 ticks per tile when running 1, 10.6 when "
               "running 2 (mounted), 16 without running; level 2 = 24, level 3 = 32 (laufmodell.py, "
               "data/research/lauf_messung_20261112_234314.jsonl / _234635.jsonl). The game runs 40 ticks per second at its default "
               "speed (determineGameTicksToPerform, see the settings). In the Team-Liga the running-units module lets macemen, slingers, slaves and spearmen run "
               "(ucp-config.yml), and some speed levels differ (balance switch at each unit).",
               "Gemessen auf ebenem Boden am 12.11.2026 im Editor (Installation nicht notiert; die 3 des Schwertkämpfers und die 2 des "
               "arabischen Schwertkämpfers sind die Stufen der Liga): Tempostufe 1 = 12 Takte je Feld mit Rennen 1, 10,6 mit Rennen 2 "
               "(beritten), 16 ohne Rennen; Stufe 2 = 24, Stufe 3 = 32 (laufmodell.py, "
               "data/research/lauf_messung_20261112_234314.jsonl / _234635.jsonl). Das Spiel läuft bei Grundgeschwindigkeit mit 40 "
               "Takten je Sekunde (determineGameTicksToPerform, siehe Einstellungen). In der Team-Liga lässt das Modul running-units Streitkolbenkämpfer, "
               "Schleuderschützen, Sklaven und Lanzenträger rennen (ucp-config.yml), und manche Tempostufen sind anders (Balance-Schalter "
               "bei jeder Einheit)."),
            ui("The ground surcharges are worked out anew only at every 8th step of a unit - every 4th on a tile with a building or "
               "LogicLayer bits 0x10000500, every step while its counter unknownCountdown_0x402 runs - so a short patch of bad ground "
               "can be stepped over unnoticed (lines 30-38, called from updateUnits line 604; measured: every 8th move, "
               "Wissensregister S120).",
               "Die Boden-Aufschläge rechnet das Spiel nur bei jedem 8. Schritt einer Einheit neu - auf einem Feld mit Gebäude "
               "oder LogicLayer-Bits 0x10000500 bei jedem 4., bei jedem Schritt, solange ihr Zähler unknownCountdown_0x402 läuft -, "
               "ein kurzes Stück schlechter Boden kann also unbemerkt bleiben (Zeilen 30-38, gerufen aus updateUnits Zeile 604; "
               "gemessen: jede 8. Bewegung, Wissensregister S120)."),
            ui("Uphill: the unit's climb height follows the ground in steps, each step up adds to the speed level (table). The run-up "
               "value counts down by one per step (updateUnits lines 556-562); while it is not 0 a knight does not run (UpdateKnight "
               "@ 00562aa0 lines 166-177; the same check stands in the move step of spearmen, macemen, monks, laddermen, archers, Arabian archers and slingers, and tunnelers and woodcutters test it too - movementRunUpTime searched in all functions 17.12.2026). Downhill adds nothing, but going down 1-3 "
               "keeps the previous value and water or mud surcharges are added on top of it (lines 107, 156-191). Tiles with "
               "LogicLayer bit 0x800000 skip the height rule and the group speed (lines 54, 152-154; meaning of the bit not read).",
               "Bergauf: die Steighöhe der Einheit folgt dem Boden in Stufen, jede Stufe nach oben erhöht die Tempostufe "
               "(Tabelle). Der Anlauf-Wert zählt je Schritt um eins herunter (updateUnits Zeilen 556-562); solange er nicht 0 ist, "
               "rennt ein Ritter nicht (UpdateKnight @ 00562aa0 Zeilen 166-177; dieselbe Prüfung steht im Laufschritt von Lanzenträgern, Streitkolbenkämpfern, Mönchen, Leiterträgern, Bogenschützen, arabischen Bogenschützen und Schleuderschützen, auch Tunnelbauer und Holzfäller fragen sie ab - movementRunUpTime in allen Funktionen gesucht 17.12.2026). "
               "Bergab kommt nichts dazu, aber 1-3 abwärts behält den vorigen Wert, und Aufschläge für Wasser oder "
               "Schlamm kommen obendrauf (Zeilen 107, 156-191). Felder mit LogicLayer-Bit 0x800000 überspringen die Höhenregel "
               "und das Gruppentempo (Zeilen 54, 152-154; Bedeutung des Bits nicht gelesen)."),
            ui("Water (LogicLayer 0x20000000, unless the MacroLayer says 1 there, or a dug moat 0x40000000): +3, then +4, from the "
               "third update +6. After leaving water or mud, +3 lasts until the wetness is gone (it drops by 8 per update). Bit "
               "0x200000 (mud by Wissensregister S129): +2 (lines 156-191).",
               "Wasser (LogicLayer 0x20000000, außer die MacroLayer sagt dort 1, oder ein ausgehobener Graben 0x40000000): +3, dann "
               "+4, ab der dritten Neuberechnung +6. Nach dem Verlassen von Wasser oder Schlamm bleibt +3, bis die Nässe weg ist "
               "(sie sinkt um 8 je Neuberechnung). Bit 0x200000 (Schlamm laut Wissensregister S129): +2 (Zeilen 156-191)."),
            ui("Groups: on level ground a soldier (at least 20 update functions set isSelectable_OR_matchTime to 1, e.g. "
               "UpdateSwordsman) takes its group's speed level when that is slower (isMatchingSpeed, lines 123-150) - if the group "
               "has mixed unit types (unitType 0, computeTribePercentages @ 005270f0 lines 64-67) and walks with matched speeds "
               "(freeUnitSpeeds 0, set by commandUnitsToLocation @ 00526f00 lines 56-58 when the move order asks for it; the "
               "player's move click passes 1, 004348d0 lines 1740-1752). The group's level is that of its slowest member (005270f0 "
               "lines 68-71; addUnitsToTribeAndComputeMovementSpeed @ 005229c0 line 50 sets it to the minimum when the group is formed); a knight that matches speed does not run (UpdateKnight line 168). Measured: a bowman in a troop walks "
               "at the slowest member's pace (Wissensregister L190). laufmodell.py does not include this yet.",
               "Gruppen: auf ebenem Boden nimmt ein Soldat (mindestens 20 Update-Funktionen setzen isSelectable_OR_matchTime auf 1, "
               "etwa UpdateSwordsman) die Tempostufe seiner Gruppe, wenn die langsamer ist (isMatchingSpeed, Zeilen 123-150) - "
               "falls die Gruppe gemischte Einheiten hat (unitType 0, computeTribePercentages @ 005270f0 Zeilen 64-67) und mit "
               "angeglichenem Tempo läuft (freeUnitSpeeds 0, gesetzt von commandUnitsToLocation @ 00526f00 Zeilen 56-58, wenn "
               "der Laufbefehl es verlangt; der Laufklick des Spielers übergibt 1, 004348d0 Zeilen 1740-1752). Die Stufe der Gruppe "
               "ist die ihres Langsamsten (005270f0 Zeilen 68-71; addUnitsToTribeAndComputeMovementSpeed @ 005229c0 Zeile 50 setzt beim Bilden der Gruppe das Minimum); ein Ritter, der angleicht, rennt nicht (UpdateKnight Zeile 168). "
               "Gemessen: ein Bogenschütze im Trupp läuft im Tempo des Langsamsten (Wissensregister L190). laufmodell.py kennt "
               "das noch nicht."),
            "<h4>%s</h4>" % ui("Uphill: height step and surcharge on the speed level", "Bergauf: Höhenstufe und Aufschlag auf die Tempostufe"),
            rtable(["height difference", "surcharge"],
                   [[a, ui("%s; then %d steps without running (knights)" % (b, r), "%s; danach %d Schritte ohne Rennen (Ritter)" % (b, r)) if r else b] for a, b, r in climb]),
            "<p class='src'>%s</p>" % ui("17+: the climb height jumps to the ground at once, no surcharge (lines 91-96).",
                                         "17+: die Steighöhe springt sofort auf den Boden, kein Aufschlag (Zeilen 91-96)."),
            src("calculateUnitMovementSpeed @ 0052f7e0 lines 24-191, updateUnits @ 00579300 lines 546-565 and 604; measured: "
                "src/selfaware/services/laufmodell.py, docs/plans/alt_20261104/Wissensregister.md L190, "
                "docs/research/Wissensregister.md S120, S129"))})
    # damage that does not come from a unit, part 1: fire and traps (stage E; read 06.12.2026, Daniel 06.12.2026 19:11 "Ja, weiter";
    # rewritten after the checker 19:34, report DD-Berichte/SAI/pruefer_2026-12-06_feuer_fallen.md)
    liga_all = json.load(io.open(liga_path, encoding="utf-8"))
    liga_fire = (liga_all.get("castle") or {}).get("fire_damage")
    pit = 18000  # source: processDamageFromKillingPit @ 00419800 line 31 (health - 18000)
    # kinds the pit never hurts: the code table field66_0x7774 is 1 (processDamageFromKillingPit line 26 unknownTestAgainst0_1,
    # filled per kind by setUnitValues @ 0053b8e0 lines 16-17)
    pit_immune = {u["type"] for u in us if u["values"].get("field66_0x7774") == 1} | {42, 43}  # source: line 19-20 traders
    named = {t for t in by_type if names(t)[0]}
    hp_base = {t: by_type[t]["values"].get("DAT_BASE_HP") for t in named}
    hp_liga = {t: (liga.get(by_type[t].get("liga_name") or "") or {}).get("health") or hp_base[t] for t in named}
    surv = {k: sorted(names(t)[i] for t, v in hp.items() if v and v > pit and t not in pit_immune)
            for k, hp, i in (("b_en", hp_base, 0), ("b_de", hp_base, 1), ("l_en", hp_liga, 0), ("l_de", hp_liga, 1))}
    fire_rows = [[ui("most units", "die meisten Einheiten"), mv("100", str(liga_fire) if liga_fire else None)],
                 [ui("Lord", "Burgherr"), mv("25", "25")], [ui("Fire thrower", "Feuerwerfer"), mv("10", "10")],
                 [ui("Fire watch", "Feuerwache"), mv("1", "1")]]
    out.append({"titel": "3. Units: damage that does not come from units (fire and traps)", "hint": "UpdateFireEntity @ 00405680",
                "rat": "", "html":
        "<h3 id='units-fire'>%s</h3><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul>"
        "<h4>%s</h4>%s%s" % (
            ui("Damage that does not come from units: fire and traps", "Schaden, der nicht von Einheiten kommt: Feuer und Fallen"),
            ui("Fire on a tile hurts every unit on that tile at every game tick (table below) - half only for fire a fire thrower "
               "laid and the fire spreading from it (fireIntensity 1); not on tiles with LogicLayer bits 0xba7001b1 (meaning not "
               "read). A unit that burns to death becomes a Burning Person (siege engines too), animals a burning animal; the lord "
               "dies in his own way (processFireDamageToUnit @ 00532460 lines 21-91; UpdateFirethrowEntity @ 00405b70 line 18; "
               "UpdateFireEntity @ 00405680 lines 215-221, every tick through updateEntities from processGameTick line 136).",
               "Feuer auf einem Feld schadet jeder Einheit auf diesem Feld bei jedem Spieltakt (Tabelle unten) - die Hälfte nur bei "
               "Feuer, das ein Feuerwerfer gelegt hat, und dem, was davon weiterbrennt (fireIntensity 1); nicht auf Feldern mit "
               "LogicLayer-Bits 0xba7001b1 (Bedeutung nicht gelesen). Wer verbrennt, wird zur Brennenden Person (auch "
               "Belagerungsgeräte), Tiere zum brennenden Tier; der Burgherr stirbt auf eigene Weise (processFireDamageToUnit @ "
               "00532460 Zeilen 21-91; UpdateFirethrowEntity @ 00405b70 Zeile 18; UpdateFireEntity @ 00405680 Zeilen 215-221, "
               "jeden Takt über updateEntities aus processGameTick Zeile 136)."),
            ui("Fire tries each of the 4 neighbour directions once, one level weaker each time (levels 5 to 1), when the height "
               "difference to the neighbour tile is at most 24; the new fire lands at a random offset around that point, "
               "0 to 2 tiles away, also diagonal (offset table DAT_XYOffsetsInAllDirections at 0x5b6e70: 64 offsets up to 8 fine units = 1 tile, read from the exe 17.12.2026). Gatehouses, towers and tiles with LogicLayer "
               "bits 0x10300131 never burn; trees do. Buildings: only flammable buildings of another owner catch "
               "fire - own fire lights own buildings only on camp ground and parade grounds (the campfire, type 51, never burns: fire_rules.json, part 5) - and a burning building with "
               "fireDuration above 399 throws embers up to about 3 tiles that start new fires and light pitch ditches "
               "(UpdateFireEntity lines 102-209; IgniteFireAtMiniTile @ 004052e0 lines 19-63; lightUpBuilding @ 0041c810 lines 33-50; "
               "embers: spawnRandomFireEffectOnBuilding @ 00410800 lines 15-42 throw kind 0x20, which lands up to 24 fine units away "
               "(spawnProjectileEntity @ 00404ae0 lines 123-125) and lights fire and pitch ditches there (processEntityHitBuildingOrUnit lines 242-266)).",
               "Feuer versucht jede der 4 Nachbarrichtungen einmal, jedes Mal eine Stufe schwächer (Stufen 5 bis 1), wenn der "
               "Höhenunterschied zum Nachbarfeld höchstens 24 ist; das neue Feuer landet mit einem Zufallsversatz um diesen Punkt, "
               "0 bis 2 Felder weit, auch schräg (Versatztabelle DAT_XYOffsetsInAllDirections bei 0x5b6e70: 64 Versätze bis 8 Feinmaß = 1 Feld, aus der exe gelesen 17.12.2026). Torhäuser, Türme und Felder mit "
               "LogicLayer-Bits 0x10300131 brennen nie, Bäume schon. Gebäude: nur brennbare Gebäude eines anderen "
               "Besitzers Feuer - eigenes Feuer zündet eigene Gebäude nur bei Lagerfeuer und Paradeplätzen (BT_CAMPFIRE, Typ 51, "
               "brennt nie: fire_rules.json, Teil 5) -, und ein brennendes "
               "Gebäude mit fireDuration über 399 wirft Glut bis etwa 3 Felder weit, die neue Feuer und Pechgräben "
               "entzündet (UpdateFireEntity Zeilen 102-209; IgniteFireAtMiniTile @ 004052e0 Zeilen 19-63; lightUpBuilding @ 0041c810 Zeilen 33-50; "
               "Glut: spawnRandomFireEffectOnBuilding @ 00410800 Zeilen 15-42 wirft Art 0x20, die bis 24 Feinmaß weit landet "
               "(spawnProjectileEntity @ 00404ae0 Zeilen 123-125) und dort Feuer und Pechgräben entzündet (processEntityHitBuildingOrUnit Zeilen 242-266))."),
            ui("Pitch Ditch: lit by a fire or embers on it, or by arrows of the kinds 0x5d / 0x5e - those shoot Archers and Arabian "
               "bows near a brazier that have the order to light pitch. 20 ticks after it is lit it lights its ready neighbours "
               "(height difference at most 24). Its fire is set once with level 3 and burns on its own clock; the ditch itself is "
               "removed 200 ticks after it was lit and the ground height comes back. How long the fire really burns: not measured "
               "(updatePitchDitches @ 005114c0 lines 39-72, once per tick from processGameTick line 129; spawnProjectileEntity @ "
               "00404ae0 lines 109-117; processEntityHitBuildingOrUnit @ 00407190 lines 219-266, 376-390).",
               "Pechgraben: ein Feuer oder Glut darauf zündet ihn an, oder Pfeile der Arten 0x5d / 0x5e - die schießen "
               "Bogenschützen und arabische Bogenschützen nahe an einer Kohlenpfanne, die den Auftrag zum Anzünden haben. 20 Takte "
               "nach dem Anzünden zündet er seine bereiten Nachbarfelder an (Höhenunterschied höchstens 24). Sein Feuer wird einmal "
               "mit Stufe 3 gesetzt und brennt nach eigener Uhr; der Graben selbst verschwindet 200 Takte nach dem Anzünden, und die "
               "Bodenhöhe kommt zurück. Wie lange das Feuer wirklich brennt: nicht gemessen (updatePitchDitches @ 005114c0 Zeilen "
               "39-72, einmal je Takt aus processGameTick Zeile 129; spawnProjectileEntity @ 00404ae0 Zeilen 109-117; "
               "processEntityHitBuildingOrUnit @ 00407190 Zeilen 219-266, 376-390)."),
            ui("Killing Pits: an enemy unit of another team that steps onto an armed pit loses %d health once - except traders and "
               "the kinds the code marks (quarry ox, animals, cows, dogs, chickens, mothers, children, jugglers, fire eaters); then "
               "the pit is used up and disappears after 2,000 updates without rubble. More than %d health, so it survives - base "
               "game: %s; Team-Liga: %s. Siege engines are not excepted in the code; whether a moving one is hit was not measured "
               "(processDamageFromKillingPit @ 00419800 lines 18-46, on every step onto a new tile from processUnitMove line 249; "
               "UpdateKillingPit @ 0041e650 lines 57-65; the Liga does not change the damage)." % (
                   pit, pit, ", ".join(surv["b_en"]) or "-", ", ".join(surv["l_en"]) or "-"),
               "Mörderlöcher: eine feindliche Einheit eines anderen Teams, die auf ein scharfes Loch tritt, verliert einmal %d "
               "Lebenspunkte - außer Händlern und den Arten, die der Code markiert (Arbeitsochse, Tiere, Kühe, Hunde, Hühner, "
               "Mütter, Kinder, Jongleure, Feuerschlucker); danach ist das Loch verbraucht und verschwindet nach 2.000 Aufrufen "
               "ohne Schutt. Mehr als %d Lebenspunkte, überlebt also - Grundspiel: %s; Team-Liga: %s. Belagerungsgeräte sind im "
               "Code nicht ausgenommen; ob ein fahrendes getroffen wird, ist nicht gemessen (processDamageFromKillingPit @ "
               "00419800 Zeilen 18-46, bei jedem Schritt auf ein neues Feld aus processUnitMove Zeile 249; UpdateKillingPit @ "
               "0041e650 Zeilen 57-65; die Liga ändert den Schaden nicht)." % (
                   pit, pit, ", ".join(surv["b_de"]) or "-", ", ".join(surv["l_de"]) or "-")),
            ui("Engineer with pitch: while he sits in a group he throws his pot on his own when an enemy is within 80 fine units "
               "(10 tiles) and, checked every 8th time, enough enemies stand within 4 tiles (5 when he stands higher than 110): "
               "with the aggressive stance one, otherwise at least 4 troops or troop value 20; not on the stand-ground stance of a "
               "human player, and not when the target stands on a campfire, camp ground or parade ground where his side has more "
               "troop value. Where the pot (missile kind 8) lands it starts a fire of level 5 (ifNecessaryThrowOilAutomatically @ "
               "0051c570 lines 26-116; UpdateEngineer @ 00564250 lines 768-791; UpdateEntityType8 @ 00406fd0 lines 44-50).",
               "Baumeister mit Pech: solange er in einer Gruppe sitzt, wirft er seinen Topf von selbst, wenn ein Feind näher als 80 "
               "Feinmaß (10 Felder) ist und - bei jeder 8. Prüfung - genug Feinde in 4 Feldern stehen (5, wenn er höher als 110 "
               "steht): bei Angriffshaltung einer, sonst mindestens 4 Truppen oder Truppenwert 20; nicht bei „Stellung halten“ eines "
               "menschlichen Spielers und nicht, wenn das Ziel auf einem Lagerfeuer oder Paradeplatz steht, wo seine Seite mehr "
               "Truppenwert hat. Wo der Topf (Geschossart 8) aufschlägt, entsteht Feuer der Stufe 5 (ifNecessaryThrowOilAutomatically "
               "@ 0051c570 Zeilen 26-116; UpdateEngineer @ 00564250 Zeilen 768-791; UpdateEntityType8 @ 00406fd0 Zeilen 44-50)."),
            ui("Fire Ballista on a building: 10 damage per hit; when the building then has less than 50 health a fire is set "
               "there, and it only catches if it is a flammable building of another owner (towers never). An Oil Smelter destroyed "
               "while it holds pitch burns: level 3 under 5 pitch, otherwise level 5 (processEntityHitBuildingOrUnit lines 337-353; "
               "processDamageToBuilding @ 00516b80 lines 243-264). In this function the Team-Liga changes other building damage "
               "values - trebuchet 60 -> 120, catapult 20 -> 40 and the catapult's splash damage 10 -> 15 (code_abgleich.json 00407cd4, "
               "00407ce4, 00407a95: the default for direct and splash damage of siege missiles, kept only by the catapult's splash); "
               "the fire ballista pushes a fixed 10 (0040805b, call at 00408065) that stays.",
               "Feuerballiste gegen ein Gebäude: 10 Schaden je Treffer; hat das Gebäude danach weniger als 50 Lebenspunkte, wird "
               "dort Feuer gelegt, und es fängt nur, wenn es ein brennbares Gebäude eines anderen Besitzers ist (Türme nie). Ein "
               "zerstörter Pechkessel mit Pech brennt: Stufe 3 unter 5 Pech, sonst Stufe 5 (processEntityHitBuildingOrUnit Zeilen "
               "337-353; processDamageToBuilding @ 00516b80 Zeilen 243-264). In dieser Funktion ändert die Team-Liga andere "
               "Gebäude-Schadenswerte - Tribok 60 -> 120, Katapult 20 -> 40 und den Umgebungsschaden des Katapults 10 -> 15 (code_abgleich.json "
               "00407cd4, 00407ce4, 00407a95: die Vorgabe für direkten und Umgebungsschaden der Belagerungsgeschosse, die nur der "
               "Umgebungsschaden des Katapults behält); die Feuerballiste schiebt fest 10 (0040805b, Aufruf bei 00408065), das bleibt."),
            ui("Slaves set flammable buildings on fire instead of hitting them - on every second blow, and not while the building "
               "burns or is in its cooldown; other buildings take 8 per blow (Team-Liga 1) "
               "(UpdateSlave @ 00571c00 lines 547-590, re-read 11.12.2026; Liga: liga_ai.json units.Arabian slave.buildingDamage).",
               "Sklaven zünden brennbare Gebäude an, statt sie zu schlagen - bei jedem zweiten Schlag und nicht, solange das Gebäude "
               "brennt oder in seiner Sperrzeit ist; andere Gebäude nehmen 8 je Schlag (Team-Liga 1) "
               "(UpdateSlave @ 00571c00 Zeilen 547-590, nachgelesen 11.12.2026; Liga: liga_ai.json units.Arabian slave.buildingDamage)."),
            ui("Fire damage to a unit per tick", "Feuerschaden an einer Einheit je Takt"),
            rtable(["who", "value (switch: Balance above)"], fire_rows),
            src("processFireDamageToUnit @ 00532460 lines 21-34; Liga: rebalancer init.lua lines 297-309 and 729-737, liga_ai.json "
                "castle.fire_damage (common units only; lord, fire watch and fire thrower keep their values)"))})
    # parts 2 and 3 of stage E (read 06.12.2026 19:2x; rewritten after the checker 19:52, report
    # DD-Berichte/SAI/pruefer_2026-12-06_hunde_tiere.md): war dogs, burning, collapsing buildings, the lord's household, wild
    # animals, workers who fight back. Who fights at all is the switch DAT_UNIT_CAN_MELEE (setUnitValues @ 0053b8e0 lines 58-59,
    # checked in processMeleeInitiation @ 00549c70 line 38, called for every unit from updateUnits @ 00579300 line 528)
    liga_dog = (liga_all.get("castle") or {}).get("dog_trigger_threshold")
    worker_types = [t for g in units["origin_groups"] if g[0] == "workers" for t in g[3] if t in by_type and names(t)[0]]
    fighters = [t for t in worker_types if by_type[t]["values"].get("DAT_UNIT_CAN_MELEE")]
    w_rows = []
    for t in fighters:
        md = [v for v in (by_type[t].get("melee_damage_to") or {}).values() if isinstance(v, int)]
        lg = liga.get(by_type[t].get("liga_name") or "") or {}
        hund = " (" + ui("the hunter's", "des Jägers") + ")" if by_type[t]["code_name"] == "UT_HUNTERDOG" else ""
        w_rows.append([ui(names(t)[0], names(t)[1]) + hund,
                       mv(str(by_type[t]["values"].get("DAT_BASE_HP")), str(lg["health"]) if lg.get("health") else None),
                       ("%d - %d" % (min(md), max(md))) if md else "-"])
    quiet = sorted(names(t)[1] for t in worker_types if not by_type[t]["values"].get("DAT_UNIT_CAN_MELEE"))
    quiet_en = sorted(names(t)[0] for t in worker_types if not by_type[t]["values"].get("DAT_UNIT_CAN_MELEE"))
    out.append({"titel": "3. Units: damage from dogs, animals and collapsing buildings", "hint": "UpdateCageDog @ 0056f9b0", "rat": "",
                "html":
        "<h3 id='units-dogs'>%s</h3><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul><h4>%s</h4><p>%s</p>%s%s"
        % (
            ui("Damage from dogs, animals and collapsing buildings; the lord's household",
               "Schaden durch Hunde, Tiere und einstürzende Gebäude; Burgherr, Burgfräulein und Barde"),
            ui("Caged War Dogs: the 4 dogs wait in the cage; each counts now and then (first after 33, 41, 49 or 57 "
               "calls, then every 33; UpdateCageDog @ 0056f9b0 lines 63-73, the dog's value 0-3 from setupBuildingData @ 00420d20 lines 340-387) the units within 16 path steps (not straight line) that belong to another team than the "
               "cage's owner - any kind, workers too, not the dogs themselves (they have owner 0). A troop value of 25 or more "
               "(Team-Liga %s - and the Liga also raises troop values, a pikeman counts 20, so one pikeman is enough) or more than 5 "
               "units: they run out on their own, for every owner, human or AI. They go for the closest enemy within 15 tiles of "
               "the cage entrance that is not already fighting (distance plus 3 x a unit value); with none they walk back into the "
               "cage (UpdateCageDog @ 0056f9b0 lines 45-111, line 70 calls computeTotalUnitsWithinDistance @ 0049c690; "
               "findClosestEnemyByAreaAndRange @ 00537c10 lines 28-38; Liga: castle.dog_trigger_threshold, units.powerLevel)."
               % (liga_dog or "-"),
               "Hundezwinger: die 4 Hunde warten im Zwinger; jeder zählt ab und zu (zuerst nach 33, 41, 49 oder 57 "
               "Aufrufen, dann alle 33; UpdateCageDog @ 0056f9b0 Zeilen 63-73, der Wert 0-3 je Hund aus setupBuildingData @ 00420d20 Zeilen 340-387) die Einheiten in 16 Wegschritten (nicht Luftlinie), die einem anderen Team gehören als der "
               "Besitzer des Zwingers - jede Art, auch Arbeiter, nicht die Hunde selbst (sie haben Besitzer 0). Truppenwert 25 oder "
               "mehr (Team-Liga %s - und die Liga erhöht auch die Truppenwerte, ein Pikenier zählt 20, einer genügt also) oder mehr "
               "als 5 Einheiten: sie laufen von selbst los, bei jedem Besitzer, Mensch oder KI. Sie nehmen den nächsten Feind in 15 "
               "Feldern um den Eingang des Zwingers, der nicht schon kämpft (Abstand plus 3 x ein Einheitenwert); ist keiner da, "
               "gehen sie zurück in den Zwinger (UpdateCageDog @ 0056f9b0 Zeilen 45-111, Zeile 70 ruft computeTotalUnitsWithinDistance "
               "@ 0049c690 auf; findClosestEnemyByAreaAndRange @ 00537c10 Zeilen 28-38; Liga: castle.dog_trigger_threshold, "
               "units.powerLevel)." % (liga_dog or "-")),
            ui("The order \"Release the dogs.\" (cr.tex 210/1): the cage forgets its 4 dogs and 4 new dogs appear at its corners; "
               "the old ones keep running. Whether 8 dogs then belong to the cage was not read. A cage without any dog disappears "
               "without rubble (ReleaseDogs2 @ 00466430 lines 19-79; UpdateDogCage @ 00420a30 lines 20-54).",
               "Der Knopf „Lasst die Hunde los!“ (cr.tex 210/1): der Zwinger vergisst seine 4 Hunde, und an seinen Ecken erscheinen "
               "4 neue; die alten laufen weiter. Ob danach 8 Hunde zum Zwinger gehören, ist nicht gelesen. Ein Zwinger ohne Hund "
               "verschwindet ohne Schutt (ReleaseDogs2 @ 00466430 Zeilen 19-79; UpdateDogCage @ 00420a30 Zeilen 20-54)."),
            ui("Collapsing towers and gatehouses hurt everyone on them: when one is destroyed, every unit on its tiles loses half "
               "of its full health (Look out Tower: a quarter), the lord too; whoever drops to 0 dies. Units on a wall that loses "
               "height: not read. Burning Person and burning animals do no damage and light nothing (processDamageToUnitsOnBuilding "
               "@ 004106d0 lines 30-40, called from processDamageToBuilding @ 00516b80 lines 298, 332, 342-376 and from "
               "processEntityDamageToBuildingCollateral @ 00517790 lines 205, 263, 274; UpdateBurningMan @ 0053bc20, UpdateBurningAnimal1 / 2).",
               "Einstürzende Türme und Torhäuser verletzen alle darauf: wird eines zerstört, verliert jede Einheit auf seinen Feldern "
               "die Hälfte ihrer vollen Lebenspunkte (Wachturm: ein Viertel), auch der Burgherr; wer auf 0 fällt, stirbt. "
               "Einheiten auf einer Mauer, die an Höhe verliert: nicht gelesen. Brennende Person und brennende Tiere machen keinen "
               "Schaden und zünden nichts an (processDamageToUnitsOnBuilding @ 004106d0 Zeilen 30-40, gerufen aus "
               "processDamageToBuilding @ 00516b80 Zeilen 298, 332, 342-376 und aus "
               "processEntityDamageToBuildingCollateral @ 00517790 Zeilen 205, 263, 274; UpdateBurningMan @ 0053bc20, UpdateBurningAnimal1 / 2)."),
            ui("Who fights at all is a switch per kind (DAT_UNIT_CAN_MELEE): without it a unit never starts a melee fight and never "
               "hits back. The Lord has it. The Lady does not; she walks to chapel, church, cathedral and garden, in 4 of 8 throws "
               "to another unit instead. The Jester has it in the base game and hits enemies next to him; in the Team-Liga not "
               "(meleeEngage false), and there UpdateJester is replaced, so his Liga walk was not read. The Drunkard has the switch too, Liga meleeEngage false; his update function is not replaced "
               "(UpdateLady @ 00543dc0 lines 77-121; UpdateJester @ 0056e190 lines 81-95, 332-354; Liga: liga_ai.json, "
               "code_abgleich.json 0056e190).",
               "Wer überhaupt kämpft, ist ein Schalter je Art (DAT_UNIT_CAN_MELEE): ohne ihn beginnt eine Einheit nie einen Nahkampf "
               "und schlägt nie zurück. Der Burgherr hat ihn. Das Burgfräulein nicht; es geht zu Kapelle, Kirche, Kathedrale und "
               "Garten, in 4 von 8 Würfen stattdessen zu einer anderen Einheit. Der Barde hat ihn im Grundspiel und schlägt Feinde "
               "neben sich; in der Team-Liga nicht (meleeEngage false), und dort ist UpdateJester ersetzt, sein Weg in der Liga ist "
               "also nicht gelesen. Der Betrunkene hat den Schalter auch, Liga meleeEngage false; seine Update-Funktion ist nicht ersetzt (UpdateLady @ 00543dc0 Zeilen 77-121; UpdateJester @ 0056e190 Zeilen "
               "81-95, 332-354; Liga: liga_ai.json, code_abgleich.json 0056e190)."),
            ui("Wild animals: only the Wolf has the switch, so it bites any unit next to it. It also hunts: a hunger counter of "
               "the whole pack decides - from 10 to under 3,000 deer, rabbits and cows within 25 tiles, from 3,000 other units "
               "within 50 tiles, when a map event or countdown sets the pack's flag within 200; after a bite the counter starts at 0 "
               "and the wolf waits 1,000 calls (the counter rises by 1 per pack update and by 1 per idle wolf, and jumps from above 7,999 to "
               "4,000: updateLionWolfTribeBehavior @ 0052b110 lines 16-22, UpdateLion lines 355-356). The player hears a warning (General_Warning17.wav) " + _WOLF_EN + " - only when the wolf has just struck "
               "a unit of his (UpdateLion lines 170-191: the attacked unit belongs to the player; whether eating a peasant counts: not read). Bear, deer, rabbit, cow, crow and seagull "
               "have no switch (UpdateLion @ 0056b0e0 lines 170-192, 347-388; findClosestAnimalStoreResult lines 31-58; "
               "updateLionWolfTribeBehavior @ 0052b110).",
               "Wilde Tiere: nur der Wolf hat den Schalter, er beißt also jede Einheit neben sich. Außerdem jagt er: ein Hungerzähler "
               "des ganzen Rudels entscheidet - von 10 bis unter 3.000 Hirsche, Hasen und Kühe in 25 Feldern, ab 3.000 andere "
               "Einheiten in 50 Feldern, wenn ein Kartenereignis oder ein Countdown den Merker des Rudels setzt, in 200; nach einem "
               "Biss beginnt der Zähler bei 0, und der Wolf wartet 1.000 Aufrufe (der Zähler steigt um 1 je Rudel-Durchlauf und um 1 je untätigem Wolf und "
               "springt über 7.999 auf 4.000: updateLionWolfTribeBehavior @ 0052b110 Zeilen 16-22, UpdateLion Zeilen 355-356). Der Spieler hört eine Warnung (General_Warning17.wav) " + _WOLF_DE + " - nur, "
               "wenn der Wolf gerade eine Einheit von ihm geschlagen hat (UpdateLion Zeilen 170-191: die angegriffene Einheit gehört dem Spieler; ob das Fressen eines Bauern zählt: nicht gelesen). Bär, "
               "Hirsch, Hase, Kuh, Krähe und Möwe haben keinen Schalter (UpdateLion @ 0056b0e0 Zeilen 170-192, 347-388; "
               "findClosestAnimalStoreResult Zeilen 31-58; updateLionWolfTribeBehavior @ 0052b110)."),
            ui("Workers who fight back: only %d kinds have the switch (table). All others never hit back: %s; traders and their "
               "horse are left out of melee entirely (shouldUnitsEngageInMelee @ 00531000 lines 15-18; ghosts too)."
               % (len(fighters), ", ".join(quiet_en)),
               "Arbeiter, die sich wehren: nur %d Arten haben den Schalter (Tabelle). Alle anderen schlagen nie zurück: %s; Händler "
               "und ihr Pferd sind ganz vom Nahkampf ausgenommen (shouldUnitsEngageInMelee @ 00531000 Zeilen 15-18; Geister ebenso)."
               % (len(fighters), ", ".join(quiet))),
            ui("Workers who fight back", "Arbeiter, die sich wehren"),
            ui("Health and the melee table value against all targets (lowest - highest; per target in units.json melee_damage_to). "
               "What is taken off per melee pass is table value x (fear factor + 20) x 5 / 100 "
               "(processUnitAttackOtherUnit @ 00531220 lines 29-33, ComputeDamageFearFactorBonus @ 005311f0), the lord excepted; the Team-Liga changes some of these values "
               "(damage values not shown here).",
               "Lebenspunkte und der Tabellenwert im Nahkampf gegen alle Ziele (kleinster - größter; je Ziel in units.json "
               "melee_damage_to). Abgezogen wird je Nahkampf-Durchlauf Tabellenwert x (Angstfaktor + 20) x 5 / 100 "
               "(processUnitAttackOtherUnit @ 00531220 Zeilen 29-33, ComputeDamageFearFactorBonus @ 005311f0), außer beim Burgherrn; die Team-Liga ändert einige dieser "
               "Werte (Schadenswerte hier nicht gezeigt)."),
            rtable(["worker", "health", "melee table value"], w_rows),
            src("units.json (DAT_BASE_HP, DAT_UNIT_CAN_MELEE, melee table from the exe); Liga health: liga_ai.json units"))})
    for key, en, de, types in units["origin_groups"]:
        if key == "unused":
            continue
        if key == "workers":
            body = "<h3 id='units-workers'>%s</h3><p>%s</p>" % (
                ui("Units: " + en, "Einheiten: " + de),
                ui("The worker types have their own sections in part 2 (at their buildings) - traders and the trader's horse have "
                   "none; the types 38, 78 and 79 are not used by the game and have no entry.",
                   "Die Arbeitertypen haben ihre eigenen Abschnitte in Teil 2 (bei ihren Gebäuden) - Händler und das Pferd des "
                   "Händlers haben keinen; die Typen 38, 78 und 79 benutzt das Spiel nicht, sie haben keinen Eintrag."))
            out.append({"titel": "3. Units: %s" % en, "hint": "units.json", "html": body, "rat": ""})
            continue
        body = "<h3 id='units-%s'>%s</h3>" % (key, ui("Units: " + en, "Einheiten: " + de))
        for t in types:
            u = by_type.get(t)
            if not u:
                continue
            n_en, n_de = names(t)
            title = ui("%s (%s = %d)" % (n_en, u["code_name"], t), "%s (%s = %d)" % (n_de, u["code_name"], t)) if n_en else \
                "<code>%s = %d</code> %s" % (esc(u["code_name"]), t, ui("(no game text)", "(kein Spieltext)"))
            r = pic_name.get(t)
            pic = "<img src='%s/%s' alt=''>" % (UI, esc(r["picture"])) if r and r.get("picture") else ""
            if not pic and str(t) in portraits:
                # no recruit-menu picture: the build button or picture 1 of the unit's own file (tools/research/unit_portraits.py;
                # Daniel 06.12.2026 22:59-23:01: Mange, Balliste, Belagerungszelt, Burg-Einheiten, Bürger, Tiere, Bauer)
                po = portraits[str(t)]
                pic = "<img src='%s' alt='' title='%s'>" % (esc(po["picture"]), esc(po["source"]))
            lg = liga.get(u["liga_name"]) or {}
            rows = []
            for table, l_en, l_de, lkey, conv in LABELS:
                if table not in u["values"]:
                    continue
                v = u["values"][table]
                lv = lg.get(lkey) if lkey else None
                if lv is not None and conv:
                    lv = conv(lv)
                rows.append([ui(l_en, l_de), mv(str(v), str(lv) if lv is not None else None)
                             + src(table + "[%d]" % t + ("; Liga: liga_ai.json %s" % lkey if lkey else ""))])
            if t in CODE_SPEED:
                rows.append([ui("speed level the code sets while it works (overrides the table)",
                                "Tempostufe, die der Code bei der Arbeit setzt (statt der Tabelle)"),
                             ui(*CODE_SPEED[t]) + src("every write to movementSpeed in the export, searched 17.12.2026")])
            sb = [siege_base(k, t) for k in ("mangonel", "ballista", "catapult", "trebuchet")]
            sl = [lg.get(k) for k in ("mangonelDamage", "ballistaBoltDamage", "catapultRockDamage", "trebuchetRockDamage")]
            rows.append([ui("damage from siege missiles: mangonel / ballista bolt / catapult / trebuchet (over 20,000 kills at once)",
                            "Schaden durch Belagerungsgeschosse: Mange / Ballistenbolzen / Katapult / Tribok (über 20.000 tötet sofort)"),
                         mv(" / ".join(str(x) for x in sb),
                            " / ".join(str(x if x is not None else b) for x, b in zip(sl, sb)) if any(x is not None for x in sl) else None)
                         + src("processEntityDamageToUnit @ 00531920 lines 194-291 (fire ballista two thirds of the bolt); Liga: "
                               "liga_ai.json mangonelDamage, ballistaBoltDamage, catapultRockDamage, trebuchetRockDamage (base value "
                               "where the Liga sets none)")])
            rg = ranges.get(str(t))
            if rg:
                base = str(rg["base"]) if rg["base"] is not None else None
                rows.append([ui("shooting range (table value; the code compares squared distances)",
                                "Schussweite (Tabellenwert; der Code vergleicht Abstände im Quadrat)"),
                             (mv(base, str(rg["liga"]) if rg["liga"] is not None else None) if base else
                              mv("not read here", str(rg["liga"]), "", "hier nicht gelesen"))
                             + src(rg["source"] + "; Liga: liga_ai.json ranges.%s" % rg["key"])])
            if t in SIEGE:
                rows.append([ui("missiles on a siege engine", "Geschosse auf ein Belagerungsgerät"), ui(
                    "the missile values above are halved for this type", "die Geschosswerte oben werden für diesen Typ halbiert")
                    + src("processEntityDamageToUnit @ 00531920 lines 129-155 (bVar8), halved at lines 311-312; for all units the fear factor, shots "
                          "upwards and some states change the value as well")])
            for lkey, l_en, l_de in LIGA_ONLY:
                if lkey == "powerLevel" and u["liga_name"] in power_base:
                    rows.append([ui(l_en, l_de), mv(str(power_base[u["liga_name"]]), str(lg[lkey]) if lkey in lg else None)
                                 + src("vanilla: rebalancer config_schema.json powerLevel description; Liga: liga_ai.json units[%s].%s"
                                       % (u["liga_name"], lkey))])
                elif lkey in SIEGE_KEY and t in siege_dmg:
                    # damage to buildings, towers and walls: read for part 9 (siege_values.json, siege_rules.json extra_units); the
                    # row showed "not read here" until 18.12.2026 although part 9 had the value
                    rows.append([ui(l_en, l_de), mv(str(siege_dmg[t][0][SIEGE_KEY[lkey]]), str(lg[lkey]) if lkey in lg else None)
                                 + src("%s; liga_ai.json units[%s].%s" % (siege_dmg[t][1], u["liga_name"], lkey))])
                elif lkey == "buildingDamage" and t in ONE_DAMAGE:
                    val, where, more = ONE_DAMAGE[t]
                    rows.append([ui(l_en, l_de), mv(str(val), str(lg[lkey]) if lkey in lg else None)
                                 + ("<br>" + ui(*more) if more else "")
                                 + src("%s; liga_ai.json units[%s].%s" % (where, u["liga_name"], lkey))])
                elif lkey in lg:
                    rows.append([ui(l_en, l_de), mv("in the code, not read here", str(lg[lkey]), "", "im Code, hier nicht gelesen")
                                 + src("liga_ai.json units[%s].%s" % (u["liga_name"], lkey))])
            # melee damage this type does to each target (units.json melee_damage_to = DAT_MELEE_DAMAGE row), Liga: base + per target
            md = u.get("melee_damage_to") or {}
            nz = [(int(k), v) for k, v in md.items() if v and int(k) != 0]  # type 0 is no unit (final checker)
            can = bool(u["values"].get("DAT_UNIT_CAN_MELEE"))
            if not can and lg.get("meleeEngage") is not True:
                rows.append([ui("melee", "Nahkampf"), ui("never starts a melee fight and never hits back (switch DAT_UNIT_CAN_MELEE 0)",
                                                         "beginnt nie einen Nahkampf und schlägt nie zurück (Schalter DAT_UNIT_CAN_MELEE 0)")
                             + src("processMeleeInitiation @ 00549c70 line 38")])
            elif nz or lg.get("baseMeleeDamage") is not None:
                vs = lg.get("meleeDamageVs") or {}
                c_en, c_de = [], []
                for k, v in nz:
                    tu = by_type.get(k)
                    ne, nd = names(k) if tu else (None, None)
                    ne = ne or (tu["code_name"] if tu else str(k))
                    nd = nd or ne
                    lval = vs.get(tu["liga_name"]) if tu else None
                    val = str(v) if lval is None else "%s / Liga %s" % (v, lval)
                    c_en.append("%s: %s" % (ne, val))
                    c_de.append("%s: %s" % (nd, val))
                cells = [ui("; ".join(c_en), "; ".join(c_de))]
                rows.append([ui("melee damage it does, per target", "Nahkampfschaden, den sie macht, je Ziel"),
                             "<details><summary>%s</summary>%s</details>" % (
                                 ui("%d targets" % len(nz), "%d Ziele" % len(nz)), "<br>".join(cells))
                             + (ui("Liga base value for all targets: %s (exceptions above)" % lg["baseMeleeDamage"],
                                   "Liga-Grundwert für alle Ziele: %s (Ausnahmen oben)" % lg["baseMeleeDamage"]) if "baseMeleeDamage" in lg else "")
                             + src("DAT_MELEE_DAMAGE[%d][target] (units.json melee_damage_to); Liga: baseMeleeDamage, meleeDamageVs" % t)])
            o = u.get("origin") or {}
            # how you get it, with the last step (Daniel 06.12.2026 18:12: "in welchem gebäude man diese ausbildet bzw. was der
            # letzte schritt ist ... dann sieht man die kette"): the corrected texts of recruit_tables.json per section
            sec = r.get("section") if r else None
            how = rec["how"].get(sec) if sec else None
            if how:
                how_src = "UpdateCatapultBuilding @ 0041f3b0 (siege chain), recruit_tables.json how" if "320" in how[0] else (o.get("source") or "-")
                rows.append([ui("how you get it", "so bekommt man sie"), ui(how[0], how[1]) + src(how_src)])
            if r and (r.get("gold") is not None or r.get("cost")):
                if r.get("gold") is not None:
                    price = mv(str(r["gold"]) + " Gold", (str(r["gold_liga"]) + " Gold") if r.get("gold_liga") is not None else None)
                    extra = ui(" + weapons/armour, see the building in part 2", " + Waffen/Rüstung, siehe das Gebäude in Teil 2") if r.get("needs") else ""
                else:
                    price = ui("material cost, see the Engineer's guild in part 2", "Materialkosten, siehe die Baumeistergilde in Teil 2")
                    extra = ""
                rows.append([ui("price (vanilla, switch: Balance)", "Preis (Grundspiel, Schalter: Balance)"), price + extra
                             + src(r.get("source") or "recruit_tables.json")])
            else:
                rows.append([ui("how you get it", "so bekommt man sie"), ui("not recruited; see the code source", "wird nicht rekrutiert; siehe Code-Quelle")
                             + src(o.get("source") or "-")])
            if u["code_name"] == "UT_E_ENGINEER":
                rows.append([ui("what he can do", "was er kann"), ui(
                    "builds siege engines (see the chain at the siege engines), mans siege engines, mangonel and tower ballista "
                    "(order UIT_MAN_SIEGE_EQUIPMENT); with a pot from the oil smelter he becomes the engineer with oil (own editor "
                    "button) - what he does with it: not read on this page yet",
                    "baut Belagerungsgeräte (siehe die Kette bei den Belagerungsgeräten), bemannt Belagerungsgeräte, Mange und "
                    "Balliste (Auftrag UIT_MAN_SIEGE_EQUIPMENT); mit einem Topf aus dem Pechkessel wird er zum Baumeister mit Pech "
                    "(eigener Editor-Knopf) - was er damit macht: auf dieser Seite noch nicht gelesen")
                    + src("UpdateCatapultBuilding @ 0041f3b0 line 95; editor button M_MAPPER_PEOPLE_ENGINEERS_POTS")])
            for s_en, s_de, s_src in SPECIALS.get(t, []):
                rows.append([ui("special ability", "Sonderfähigkeit"), ui(s_en, s_de) + src(s_src)])
            other = {NAMED_BY_REBALANCER.get(k, k): v for k, v in u["values"].items() if k not in {x[0] for x in LABELS}}
            rows.append([ui("further code tables (meaning not read; two named after the rebalancer)",
                            "weitere Code-Tabellen (Bedeutung nicht gelesen; zwei nach dem rebalancer benannt)"),
                         "<code>%s</code>" % esc(", ".join("%s %s" % (k, v) for k, v in other.items()))])
            hu = help_u.get(str(t)) or {}
            if hu.get("en"):
                helpbox = "<details class='helpbox'><summary>%s</summary><p>%s</p>%s</details>" % (
                    ui("Help text of the game", "Hilfetext des Spiels"),
                    ui(" ".join(hu["en"][1:]), " ".join(hu["de"][1:]) if hu.get("de") else " ".join(hu["en"][1:])), src(hu["source"]))
            else:
                helpbox = "<p class='src'>%s%s</p>" % (ui("No help text of the game for this unit.", "Kein Hilfetext des Spiels für diese Einheit."),
                                                       src(hu.get("source") or "DAT_ChimpHelpArray has no entry"))
            # animations (stage H, Daniel 06.12.2026 20:19): strips cut by worker_frames.py from unit_frames_spec.json, which
            # tools/research/unit_frames_spec.py drafts from Update<Unit>; only states whose picture base the reader found
            anim = ""
            fr = unit_frames.get(u["code_name"])
            # a unit without strips but with a hand note (the siege tower: its picture file does not decode) still gets the block
            if (fr or unit_draft.get(str(t), {}).get("hand_note")) and h.get("anim_rows"):
                fr = fr or []
                miss = sorted({st["state"] for st in unit_draft.get(str(t), {}).get("states", []) for a_ in st["anims"] if not a_["gfx_base"]})
                eye = ANIM_EYE.get(t)
                if unit_draft.get(str(t), {}).get("read_by_hand"):
                    # siege engines: the hand note says how they were read; only the eye check here
                    note = ui("Looked at by eye (06.12.2026): %s." % (eye[0] if eye else "none of the strips"),
                              "Per Auge angesehen (06.12.2026): %s." % (eye[1] if eye else "keiner der Streifen"))
                else:
                    note = ""
                note = note or ui("Read from %s by tools/research/unit_frames_spec.py: every state whose code sets a picture, plus walking "
                          "and running (drawn by updateUnits @ 00579300). Looked at by eye (06.12.2026): %s."
                          % (unit_fn.get(t, "?"), eye[0] if eye else "none of the strips"),
                          "Gelesen aus %s mit tools/research/unit_frames_spec.py: jeder Zustand, dessen Code ein Bild setzt, dazu "
                          "Laufen und Rennen (gezeichnet von updateUnits @ 00579300). Per Auge angesehen (06.12.2026): %s."
                          % (unit_fn.get(t, "?"), eye[1] if eye else "keiner der Streifen"))
                if miss:
                    note += " " + ui("Not shown (formula not found in the state's code): %s." % ", ".join(miss),
                                     "Nicht gezeigt (Formel im Code des Zustands nicht gefunden): %s." % ", ".join(miss))
                # which player gets which palette, read 07.12.2026 (the tower takes palette 0 - its own note says so)
                if t != 58:
                    note += " " + ui(
                        "Player colours: the strips use palette 2 - with the default table that is player 1's. The game takes palette "
                        "SEC_PlayerSlotUnitColor[player] of the unit's own file, players 1 and 4 swapped first (renderUnitAnimationUnk "
                        "@ 0044fbf0 lines 24-34; player = the unit's owner, e.g. UpdateCrossbowman @ 0055c7b0 lines 32, 44). Default "
                        "table at 0x00ab7e30 in Stronghold Crusader.exe: 0, 1, 3, 4, 2, 6, 5, 7, 8 - player 1 gets palette 2, 2 palette "
                        "3, 3 palette 4, 4 palette 1, 5 palette 6, 6 palette 5, 7 palette 7, 8 palette 8. Game starts and menus set "
                        "the table back to it; whether the lobby's colour choice writes there: not read.",
                        "Spielerfarben: Die Streifen nutzen Palette 2 - mit der Grundtabelle die von Spieler 1. Das Spiel nimmt "
                        "Palette SEC_PlayerSlotUnitColor[Spieler] aus der eigenen Bilddatei der Einheit, vorher sind Spieler 1 und 4 "
                        "vertauscht (renderUnitAnimationUnk @ 0044fbf0 Zeilen 24-34; Spieler = Besitzer der Einheit, z. B. "
                        "UpdateCrossbowman @ 0055c7b0 Zeilen 32, 44). Grundtabelle an 0x00ab7e30 in Stronghold Crusader.exe: 0, 1, "
                        "3, 4, 2, 6, 5, 7, 8 - Spieler 1 bekommt Palette 2, 2 Palette 3, 3 Palette 4, 4 Palette 1, 5 Palette 6, 6 "
                        "Palette 5, 7 Palette 7, 8 Palette 8. Spielstarts und Menüs setzen die Tabelle darauf zurück; ob die "
                        "Farbwahl in der Lobby dort schreibt: nicht gelesen.")
                for nk in ("climb_note", "hand_note", "liga_note"):
                    cn = unit_draft.get(str(t), {}).get(nk)
                    if cn:
                        note += " " + ui(cn[0], cn[1])
                if u["code_name"] == "UT_E_KNIGHT":
                    note += " " + ui("The game draws the rider from a second file (gm/body_knight_top.gm1, picture imageIDUnk) over "
                                     "the horse (renderUnits @ 004e7810 lines 215-234); the strips '... + rider' lay both over each "
                                     "other, step by step. Which rider: walking and running - updateUnits @ 00579300 lines 663-681, "
                                     "even unit number the horse's picture number (+ 0x80 at the end of an attack run), odd unit "
                                     "number + 0x270 (the rider with a banner); standing and melee - UpdateKnight lines 79-101 and "
                                     "263-285, even unit number rider table field111 / field117, odd field112 / field116, over the "
                                     "horse table field113 / field118. State 3 and the wall attack take the rider base 0x1d9 for every "
                                     "unit number (lines 139-140, 312-321) - so a knight with an odd number shows the same rider pictures "
                                     "there as one with an even number. The wall attack moves only the rider (lines 305-322), the horse keeps "
                                     "its picture.",
                                     "Den Reiter zeichnet das Spiel aus einer zweiten Datei (gm/body_knight_top.gm1, Bild imageIDUnk) "
                                     "über das Pferd (renderUnits @ 004e7810 Zeilen 215-234); die Streifen „... + Reiter“ legen beide "
                                     "Schritt für Schritt übereinander. Welcher Reiter: Laufen und Rennen - updateUnits @ 00579300 "
                                     "Zeilen 663-681, gerade Einheitennummer die Bildnummer des Pferdes (+ 0x80 am Ende eines "
                                     "Angriffsritts), ungerade Einheitennummer + 0x270 (der Reiter mit Fahne); Stehen und Nahkampf - "
                                     "UpdateKnight Zeilen 79-101 und 263-285, gerade Einheitennummer Reitertabelle field111 / "
                                     "field117, ungerade field112 / field116, über der Pferdetabelle field113 / field118. Zustand 3 "
                                     "und der Mauerangriff nehmen die Reiterbasis 0x1d9 für jede Einheitennummer (Zeilen 139-140, "
                                     "312-321) - ein Ritter mit ungerader Nummer zeigt dort also dieselben Reiterbilder wie einer mit gerader Nummer. "
                                     "Der Mauerangriff bewegt nur den Reiter (Zeilen 305-322), das Pferd behält sein Bild.")
                # the tower's own gallery counts too (Daniel 07.12.2026 18:50: "ich sehe nur Animation (0)"): the moving player
                # and the standing and docked strips
                n_anim = len(fr) + (3 if t == 58 and os.path.exists(os.path.join("docs", "research", "unit_frames", "ut_s_tower",
                                                                                  "tower_game_move.png")) else 0)
                anim = "<details class='anims'><summary>%s</summary><p class='src'>%s</p>%s</details>" % (
                    ui("Animations (%d)" % n_anim, "Animationen (%d)" % n_anim), note, h["anim_rows"](fr, "u%d" % t)[0])
                if t == 58:
                    # the siege tower in its own colours, layer by layer as the file holds them (tools/research/tower_frames.js;
                    # Daniel 06.12.2026 23:54 "Ja, Umrisse bauen", 07.12.2026 "Ja, Farben suchen"); the pictures are not in git -
                    # without them the page says how to draw them instead of promising a gallery (checker 07.12.2026, GELB 3)
                    tower_dir = os.path.join("docs", "research", "unit_frames", "ut_s_tower")
                    figs = [("stand", "Standing: the tower, facing + 1 (8 directions)", "Stehen: der Turm, Richtung + 1 (8 Richtungen)"),
                            ("stand_front", "Standing, ramp layer: (facing + 4) mod 8 + 0x49 - facings 0, 6, 7 draw it first (behind the "
                             "tower), the others last (in front); by eye: the raised ramp",
                             "Stehen, Rampen-Schicht: (Richtung + 4) mod 8 + 0x49 - Richtungen 0, 6, 7 zeichnen sie zuerst (hinter "
                             "dem Turm), die anderen zuletzt (davor); nach Augenschein: die hochgeklappte Rampe"),
                            ("move", "Moving: facing + 9 + step * 8 (8 steps), drawn 0x47 lower; by eye: the frame with the wheels",
                             "Bewegen: Richtung + 9 + Schritt * 8 (8 Schritte), 0x47 tiefer gezeichnet; nach Augenschein: das "
                             "Fahrgestell mit den Rädern"),
                            ("docked", "Docked at the wall: facing / 2 + 0x51 (4 pictures), 0x33 higher - facings 0, 6, 7 draw it "
                             "first, the others last; by eye: the lowered ramp",
                             "An der Mauer: Richtung / 2 + 0x51 (4 Bilder), 0x33 höher - Richtungen 0, 6, 7 zeichnen sie zuerst, "
                             "die anderen zuletzt; nach Augenschein: die abgelegte Rampe"),
                            ("destroyed", "Destroyed: 0x55", "Zerstört: 0x55")]
                    game_move = os.path.join(tower_dir, "tower_game_move.png")
                    if all(os.path.exists(os.path.join(tower_dir, "tower_%s.png" % k)) for k in [f[0] for f in figs] + ["game_move", "game_stand", "game_dock"]):
                        # the layers put together as renderMap draws them (Daniel 07.12.2026 18:45 "Ja, Turm-Bewegung"); the
                        # player steps the 8 wheel pictures of the chosen direction
                        mw, mh = struct.unpack(">II", open(game_move, "rb").read()[16:24])
                        cw, ch = mw // 8, mh // 8  # the strip is 8 directions x 8 wheel steps (tools/research/tower_frames.js)
                        tower_tps = 5  # source: updateUnits @ 00579300 lines 551-555, 583-587: a wheel picture per move, a move every movement speed 3 (units.json) + stateBasedSpeed 1 (UpdateSiegeTower line 359) + 1 ticks on plain ground
                        player = ("<figure><div class='anim' style='width:%dpx;height:%dpx;background-image:url(&quot;"
                                  "unit_frames/ut_s_tower/tower_game_move.png&quot;)' data-cw='%d' data-ch='%d' data-facings='8' "
                                  "data-seqs='[[0,1,2,3,4,5,6,7]]' data-tps='%d' data-exp='u58/game_move'></div><figcaption>%s"
                                  "</figcaption></figure>" % (cw, ch, cw, ch, tower_tps, ui(
                                      "Moving: 8 wheel pictures, one per move step = %d ticks on plain ground without group speed "
                                      "or crowding (direction: the choice at the top of the page)" % tower_tps,
                                      "Fahren: 8 Rad-Bilder, eines je Bewegungsschritt = %d Takte auf ebenem Boden ohne Gruppentempo "
                                      "und Gedränge (Richtung: die Auswahl oben auf der Seite)" % tower_tps)))
                        comp = "<h4>%s</h4><div class='dirs bld'>%s%s</div>" % (ui(
                            "As the game draws the tower: the three layers put together in the code's order and offsets "
                            "(renderMap @ 004e8cf0 lines 1015-1060; UpdateSiegeTower @ 00544750, updateUnits @ 00579300); standing and "
                            "docked show the wheel picture of the last move step - here picture 0; without the small flag "
                            "(outside GM_SOLITARY, see above)",
                            "So zeichnet das Spiel den Turm: die drei Schichten in Reihenfolge und Versatz des Codes übereinander "
                            "(renderMap @ 004e8cf0 Zeilen 1015-1060; UpdateSiegeTower @ 00544750, updateUnits @ 00579300); Stehen und "
                            "Andocken zeigen das Rad-Bild des letzten Fahrschritts - hier Bild 0; ohne die kleine Fahne "
                            "(außerhalb GM_SOLITARY, siehe oben)"), player,
                            "".join("<figure style='max-width:100%%'><img src='unit_frames/ut_s_tower/tower_%s.png' alt=''>"
                                    "<figcaption>%s</figcaption></figure>" % (k, ui(e, d)) for k, e, d in [
                                        ("game_stand", "Standing, 8 directions", "Stehen, 8 Richtungen"),
                                        ("game_dock", "Docking, 8 directions: top row before (ramp raised, UpdateSiegeTower "
                                         "lines 441-475), bottom row docked (ramp lowered 0x33 higher, lines 609-637) - the game "
                                         "switches in one step (line 486), the file has no pictures in between",
                                         "Andocken, 8 Richtungen: obere Reihe vorher (Rampe hochgeklappt, UpdateSiegeTower "
                                         "Zeilen 441-475), untere Reihe angedockt (Rampe abgelegt, 0x33 höher, Zeilen 609-637) - "
                                         "das Spiel wechselt in einem Schritt (Zeile 486), die Datei hat keine Bilder dazwischen")]))
                        # the raw layers fold away on a grey ground, so see-through parts show (Daniel 18:52 "Ja, so machen")
                        gal = comp + "<details class='rawlayers'><summary>%s</summary><h4>%s</h4><div class='dirs bld'>%s</div></details>" % (ui(
                            "The raw layers of the picture file (grey = see-through)", "Die Rohschichten der Bilddatei (grau = durchsichtig)"), ui(
                            "In the game's colours: palette 0 of the picture file - the tower carries no player colour (its colour "
                            "owner is 0 from spawn on and set back to 0 on every tick). The owner's colour is on its small flag only, "
                            "drawn outside the campaign mode GM_SOLITARY while the tower is not dying (renderUnits @ 004e7810 lines "
                            "255-259). The layers one by one, as the file holds them.",
                            "In den Farben des Spiels: Farbtafel 0 der Bilddatei - der Turm trägt keine Spielerfarbe (seine Farbnummer "
                            "ist ab dem Entstehen 0 und wird in jedem Takt wieder auf 0 gesetzt). Die Farbe des Besitzers steht nur auf "
                            "seiner kleinen Fahne, gezeichnet außerhalb des Kampagnen-Modus GM_SOLITARY, solange der Turm nicht stirbt "
                            "(renderUnits @ 004e7810 Zeilen 255-259). Die Schichten einzeln, wie die Datei sie hält."),
                            "".join("<figure style='max-width:100%%'><img src='unit_frames/ut_s_tower/tower_%s.png' alt='' style='background:#9a9a9a'>"
                                    "<figcaption>%s</figcaption></figure>" % (k, ui(e, d)) for k, e, d in figs))
                    else:
                        gal = "<p class='src'>%s</p>" % ui(
                            "The tower's pictures are not on this computer (docs/research/unit_frames is not in git) - draw them with "
                            "node tools/research/tower_frames.js ../AI-Toolkit <game dir> docs/research/unit_frames/ut_s_tower",
                            "Die Bilder des Turms liegen nicht auf diesem Rechner (docs/research/unit_frames ist nicht in git) - "
                            "zeichnen mit node tools/research/tower_frames.js ../AI-Toolkit <Spielordner> "
                            "docs/research/unit_frames/ut_s_tower")
                    k_ = anim.rfind("</details>")
                    anim = anim[:k_] + gal + anim[k_:]
            body += "<h4 id='unit-%d'>%s</h4><div class='dirs bld'>%s</div>%s%s%s" % (
                t, title, pic, rtable(["what", "value (switch: Balance above)"], rows), helpbox, anim)
        out.append({"titel": "3. Units: %s" % en, "hint": "units.json + recruit_tables.json + help_texts.json (tools/research/unit_sections.py)",
                    "html": body + src(units["_about"]), "rat": ""})
    return out
