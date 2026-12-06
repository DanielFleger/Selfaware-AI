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

D = os.path.join("data", "research", "shc_wiki")
# table -> (English label, German label, Liga key or None, Liga value converter)
LABELS = [
    ("DAT_BASE_HP", "health", "Lebenspunkte", "health", None),
    ("DAT_ARROW_DAMAGE", "base damage an arrow does to it", "Grundschaden, den ein Pfeil ihr macht", "arrowDamage", None),
    ("DAT_BOLT_DAMAGE", "base damage a crossbow bolt (and other missiles) does to it", "Grundschaden, den ein Armbrustbolzen (und andere Geschosse) ihr macht", "xbowDamage", None),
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
_SRC_DIG = ("advanceMoatDigProgress @ 00500500 lines 13-27, removeMoat @ 005113f0 lines 12-32, called from %s; only these 6 update "
            "functions call them (checker: byte scan of the exe)")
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
_PITCH_LIGA_EN = (" In the Team-Liga the fix ai_fix_crusader_archers_pitch is loaded (ucp3.log 30.11.2026), which by the checker "
                  "lets AI Archers light pitch too (hook at 0x55bb79, not read by me).")
_PITCH_LIGA_DE = (" In der Team-Liga ist der Fix ai_fix_crusader_archers_pitch geladen (ucp3.log 30.11.2026), der laut Prüfer auch "
                  "KI-Bogenschützen anzünden lässt (Haken bei 0x55bb79, von mir nicht gelesen).")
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
           "Meuchelmörders (Soldaten, Lord, Sklaven ... - nicht Arbeiter oder Bauern; jeder seiner Gegner, im Teamspiel auch ein "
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
          "Wissensregister L81 (editor measurement, docs/research/Wissensregister.md line 258); 337 ticks by the checker from "
          "daten/editor_messung_20261017_233353.jsonl")],
}


def points(liga_path, h):
    """h: helpers from worker_knowledge_sheet (ui, mv, esc, src, rtable, german, cr_en, UI)."""
    ui, mv, esc, src, rtable, german, cr_en, UI = (h[k] for k in ("ui", "mv", "esc", "src", "rtable", "german", "cr_en", "UI"))
    units = json.load(io.open(os.path.join(D, "units.json"), encoding="utf-8"))
    us = units["units"] if isinstance(units["units"], list) else list(units["units"].values())
    by_type = {u["type"]: u for u in us}
    liga = json.load(io.open(liga_path, encoding="utf-8"))["units"]
    rec = json.load(io.open(os.path.join(D, "recruit_tables.json"), encoding="utf-8"))
    pic_name = {r["type"]: r for rows in rec["pages"].values() for r in rows}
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
    # how a missile's damage is computed (stage D; processEntityDamageToUnit @ 00531920, read 06.12.2026)
    lr = json.load(io.open(liga_path, encoding="utf-8")).get("reduce_height_advantage")
    out.append({"titel": "3. Units: how missile damage works", "hint": "processEntityDamageToUnit @ 00531920", "rat": "", "html":
        "<h3 id='units-missiles'>%s</h3><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul>%s" % (
            ui("How missile damage works", "Wie Geschossschaden entsteht"),
            ui("Start: the target's table value for the missile kind (arrow, sling stone, everything else = crossbow bolt column).",
               "Anfang: der Tabellenwert des Ziels für die Geschossart (Pfeil, Schleuderstein, alles andere = Spalte Armbrustbolzen)."),
            ui("Then the fear factor of the shooter's owner changes it (ComputeDamageFearFactorBonus), siege engines take half.",
               "Dann ändert ihn der Angstfaktor des Schützen-Besitzers (ComputeDamageFearFactorBonus), Belagerungsgeräte nehmen die Hälfte."),
            ui("Shooting upwards: when the missile starts more than 30 height units below the target, it does a third - a ballista bolt "
               "half, and an engineer carrying something takes a twentieth (lines 318-329).",
               "Schuss nach oben: startet das Geschoss mehr als 30 Höheneinheiten unter dem Ziel, macht es ein Drittel - ein "
               "Ballistenbolzen die Hälfte, und ein Baumeister mit Last nimmt ein Zwanzigstel (Zeilen 318-329)."),
            ui("Team-Liga: reduce_height_advantage = %s - by its description the upward penalty becomes 50 %% instead of 66 %% less "
               "(not read in the rebalancer code)." % lr,
               "Team-Liga: reduce_height_advantage = %s - laut ihrer Beschreibung macht ein Schuss nach oben dann 50 %% statt 66 %% "
               "weniger (im rebalancer-Code nicht gelesen)." % lr),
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
            ui("Measured on flat ground on 12.11.2026 in the editor: speed level 1 = 12 ticks per tile when running 1, 10.6 when "
               "running 2 (mounted), 16 without running; level 2 = 24, level 3 = 32 (laufmodell.py, "
               "data/research/lauf_messung_20261112_234314.jsonl / _234635.jsonl). The game runs 40 ticks per second at its default "
               "speed (see the settings). In the Team-Liga the running-units module lets macemen, slingers, slaves and spearmen run "
               "(ucp-config.yml), and some speed levels differ (balance switch at each unit).",
               "Gemessen auf ebenem Boden am 12.11.2026 im Editor: Tempostufe 1 = 12 Takte je Feld mit Rennen 1, 10,6 mit Rennen 2 "
               "(beritten), 16 ohne Rennen; Stufe 2 = 24, Stufe 3 = 32 (laufmodell.py, "
               "data/research/lauf_messung_20261112_234314.jsonl / _234635.jsonl). Das Spiel läuft bei Grundgeschwindigkeit mit 40 "
               "Takten je Sekunde (siehe Einstellungen). In der Team-Liga lässt das Modul running-units Streitkolbenkämpfer, "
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
               "@ 00562aa0 lines 166-177; by the checker also spearmen, not read by me). Downhill adds nothing, but going down 1-3 "
               "keeps the previous value and water or mud surcharges are added on top of it (lines 107, 156-191). Tiles with "
               "LogicLayer bit 0x800000 skip the height rule and the group speed (lines 54, 152-154; meaning of the bit not read).",
               "Bergauf: die Steighöhe der Einheit folgt dem Boden in Stufen, jede Stufe nach oben erhöht die Tempostufe "
               "(Tabelle). Der Anlauf-Wert zählt je Schritt um eins herunter (updateUnits Zeilen 556-562); solange er nicht 0 ist, "
               "rennt ein Ritter nicht (UpdateKnight @ 00562aa0 Zeilen 166-177; laut Prüfer auch Lanzenträger, von mir nicht "
               "gelesen). Bergab kommt nichts dazu, aber 1-3 abwärts behält den vorigen Wert, und Aufschläge für Wasser oder "
               "Schlamm kommen obendrauf (Zeilen 107, 156-191). Felder mit LogicLayer-Bit 0x800000 überspringen die Höhenregel "
               "und das Gruppentempo (Zeilen 54, 152-154; Bedeutung des Bits nicht gelesen)."),
            ui("Water (LogicLayer 0x20000000, unless the MacroLayer says 1 there, or a dug moat 0x40000000): +3, then +4, from the "
               "third update +6. After leaving water or mud, +3 lasts until the wetness is gone (it drops by 8 per update). Bit "
               "0x200000 (mud by Wissensregister S129): +2 (lines 156-191).",
               "Wasser (LogicLayer 0x20000000, außer die MacroLayer sagt dort 1, oder ein ausgehobener Graben 0x40000000): +3, dann "
               "+4, ab der dritten Neuberechnung +6. Nach dem Verlassen von Wasser oder Schlamm bleibt +3, bis die Nässe weg ist "
               "(sie sinkt um 8 je Neuberechnung). Bit 0x200000 (Schlamm laut Wissensregister S129): +2 (Zeilen 156-191)."),
            ui("Groups: on level ground a soldier (20 soldier update functions set isSelectable_OR_matchTime to 1, e.g. "
               "UpdateSwordsman) takes its group's speed level when that is slower (isMatchingSpeed, lines 123-150) - if the group "
               "has mixed unit types (unitType 0, computeTribePercentages @ 005270f0 lines 64-67) and walks with matched speeds "
               "(freeUnitSpeeds 0, set by commandUnitsToLocation @ 00526f00 lines 56-58 when the move order asks for it; the "
               "player's move click passes 1, 004348d0 lines 1740-1752). The group's level is that of its slowest member (005270f0 "
               "lines 68-71); a knight that matches speed does not run (UpdateKnight line 168). Measured: a bowman in a troop walks "
               "at the slowest member's pace (Wissensregister L190). laufmodell.py does not include this yet.",
               "Gruppen: auf ebenem Boden nimmt ein Soldat (20 Soldaten-Update-Funktionen setzen isSelectable_OR_matchTime auf 1, "
               "etwa UpdateSwordsman) die Tempostufe seiner Gruppe, wenn die langsamer ist (isMatchingSpeed, Zeilen 123-150) - "
               "falls die Gruppe gemischte Einheiten hat (unitType 0, computeTribePercentages @ 005270f0 Zeilen 64-67) und mit "
               "angeglichenem Tempo läuft (freeUnitSpeeds 0, gesetzt von commandUnitsToLocation @ 00526f00 Zeilen 56-58, wenn "
               "der Laufbefehl es verlangt; der Laufklick des Spielers übergibt 1, 004348d0 Zeilen 1740-1752). Die Stufe der Gruppe "
               "ist die ihres Langsamsten (005270f0 Zeilen 68-71); ein Ritter, der angleicht, rennt nicht (UpdateKnight Zeile 168). "
               "Gemessen: ein Bogenschütze im Trupp läuft im Tempo des Langsamsten (Wissensregister L190). laufmodell.py kennt "
               "das noch nicht."),
            "<h4>%s</h4>" % ui("Uphill: height step and surcharge on the speed level", "Bergauf: Höhenstufe und Aufschlag auf die Tempostufe"),
            rtable(["height difference", "surcharge"],
                   [[a, ui("%s, run-up %d steps" % (b, r), "%s, Anlauf %d Schritte" % (b, r)) if r else b] for a, b, r in climb]),
            "<p class='src'>%s</p>" % ui("17+: the climb height jumps to the ground at once, no surcharge (lines 91-96).",
                                         "17+: die Steighöhe springt sofort auf den Boden, kein Aufschlag (Zeilen 91-96)."),
            src("calculateUnitMovementSpeed @ 0052f7e0 lines 24-191, updateUnits @ 00579300 lines 546-565 and 604; measured: "
                "src/selfaware/services/laufmodell.py, docs/plans/alt_20261104/Wissensregister.md L190, "
                "docs/research/Wissensregister.md S120, S129"))})
    for key, en, de, types in units["origin_groups"]:
        if key == "unused":
            continue
        if key == "workers":
            body = "<h3 id='units-workers'>%s</h3><p>%s</p>" % (
                ui("Units: " + en, "Einheiten: " + de),
                ui("The %d worker types have their own sections in part 2 (at their buildings)." % len(types),
                   "Die %d Arbeitertypen haben ihre eigenen Abschnitte in Teil 2 (bei ihren Gebäuden)." % len(types)))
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
                    + src("processEntityDamageToUnit @ 00531920 (bVar8), read by the checker; for all units the fear factor, shots "
                          "upwards and some states change the value as well")])
            for lkey, l_en, l_de in LIGA_ONLY:
                if lkey in lg:
                    rows.append([ui(l_en, l_de), mv("in the code, not read here", str(lg[lkey]), "", "im Code, hier nicht gelesen")
                                 + src("liga_ai.json units[%s].%s" % (u["liga_name"], lkey))])
            # melee damage this type does to each target (units.json melee_damage_to = DAT_MELEE_DAMAGE row), Liga: base + per target
            md = u.get("melee_damage_to") or {}
            nz = [(int(k), v) for k, v in md.items() if v]
            if nz or lg.get("baseMeleeDamage") is not None:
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
                rows.append([ui("how you get it", "so bekommt man sie"), ui(how[0], how[1]) + src(o.get("source") or "-")])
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
            body += "<h4 id='unit-%d'>%s</h4><div class='dirs bld'>%s</div>%s%s" % (
                t, title, pic, rtable(["what", "value (switch: Balance above)"], rows), helpbox)
        out.append({"titel": "3. Units: %s" % en, "hint": "units.json + recruit_tables.json + help_texts.json (tools/research/unit_sections.py)",
                    "html": body + src(units["_about"]), "rat": ""})
    return out
