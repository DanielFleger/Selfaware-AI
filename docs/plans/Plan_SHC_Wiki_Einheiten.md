# Plan: SHC wiki - units and unit buildings (SAI, 03.12.2026)

## Request (Daniel's wording)

- 18:47: "Wenn du fertig bist mache danach bitte die EInheinte und einheitengebäude- alles was in irgendeinerweise eine einheit ist
  oder schaden macht, erweitere dabei auch alles was schaden macht und keine einheit ist von hundezwinger hunden, holzfäller oder
  anderen arbeitern, lord, alle einheiten, auch einheiten die keinen schaden machen wir belagernugsgeräte, engineers etc"
- 18:49: "und natürlich gut sortiert heißt man kann z.B. sehen welche einheiten aus welchen gebäude rekrutiert wernde können. deren
  vnailla pries und alles was man dazu wissen kann, aussehen, animationen, leben, attack, laufgeschwindiket, vorteile/sonderheiten
  sonderdamage etc., kann feuer machen, kann Burggraben ausheben/nicht, ist unsichtbar bis radius (x) (assassine) etc. und wie es
  funktioniert- z.B. auch bei reichweiten einheinte ab wann es hittet auch bei nahkampf, und wie es durch erhöhtes terrain oder höhe
  auf mauern etc. reagiert seine reichweiter erweitert etc. . Eine formel für laufgeschwindikeit related zum untergrund z.:B schlamm etc."
- Earlier (DONE 06.12.2026 as stage F - order_rows in worker_knowledge_sheet.py; this line was stale until 07.12.2026 19:0x): 17:48 "wie viele einheiten default auf ein gebäude kommen können ... können einheiten auf zinnen stehen?"
  (excluded at 17:52, belongs to units now).
- Standing rule 18:46: "es geht nicht darum was ich bestätigt habe sonder was richtig ist aus dem code" - the code decides.

## Simplest reading

A "Units" part of the same wiki page (docs/research/Worker_Knowledge.html), sorted by the building a unit comes from, one section per
unit type, every value from the game code with its line/address, base game and Team-Liga via the existing balance switch.
Not built: AI character behaviour (the AIV/AIC personalities), multiplayer netcode, anything only guessed.

## Measured starting point (03.12.2026)

- 79 unit types (types.json UnitType, 1 UT_PEASANT ... 79 UT_UNKNOWN3).
- 30 tables in DAT_UnitPropertiesDefinedData (data_dump.txt): DAT_BASE_HP, DAT_ARROW_DAMAGE, DAT_STONE_DAMAGE, DAT_BOLT_DAMAGE,
  DAT_MELEE_DAMAGE[80][80], DAT_UNIT_MOVEMENT_SPEED_ARRAY, DAT_ABLE_TO_CLIMB_TOWERS, DAT_UNIT_CLIMB, DAT_UNIT_CAN_MELEE,
  DAT_UNIT_ENEMY_NOTICE_RANGE, DAT_NotBlessableUnits, DAT_SPRITE_ID, DAT_UNIT_SPRITE_DIMENSIONS, DAT_UnitVisionBonus, ...
- Prices: DAT_BarracksUnitCost, DAT_NonEuroUnitCost, DAT_EuroUnitResourceCosts (VillageStudio Wissensstand "Einheitenkosten";
  Arabian index order still "vermutet" there - to be read from the recruit code).
- Existing results to link, not redo: shot scatter and hit (auge_plan/streuung_20261104/Ergebnis_Streuung.md), dodging
  (ausweichen_20261108), fire basket (streuung, section Feuerkorb), friendly fire S68 (Wissensregister), unit structure
  (Wissensstand "Einheiten"), balance JSON field mapping (shc-vergleichstabelle, SBA 04.09.2026), worker pages (already on the wiki).
- Mangonel (UT_S_MANGONEL 41) and ballista (UT_S_BALLISTA 61) are units, not buildings - that is why they had no page.

## Order (each stage: change, measure, German check, then the next)

A. units.json from the code: tools/research/unit_values.py reads all per-type tables from data_dump.txt (base game) and the exe
   (same bytes check), names from types.json and cr.tex, Liga values from liga_ai.json. Measure: every table has 80 entries; a
   second source per value where one exists (shc-vergleichstabelle) - stop at any mismatch (P2.30). Negative run: a wrong index
   shift must show up as mismatches against the comparison table.
B. Where a unit comes from: recruit functions (barracks, mercenary post, engineers' and tunnelers' guild, church/cathedral,
   stables, keep/campground, workers' workplaces, dog cage, siege tent/engineer for engines), prices gold + weapons/armour.
C. Page structure: a units menu like the build menu (groups = origin building), one section per unit: picture, all animation
   strips per state (reuse anim_export / worker_frames), HP, damage taken per missile, melee damage against every target class,
   damage to buildings/walls, speed, notice range, climb/ladder, can melee, blessable.
D. How it works, from the update/attack code: when a ranged shot hits (link to the scatter model), melee hit timing, range and
   height (range bonus from walls/towers/terrain height), terrain speed formula (mud, marsh, stairs ...), specials: lights fire,
   digs moat, assassin invisibility radius, climbs walls, ladders, horse archer shoot while moving, fire thrower, monk, etc.
E. Non-unit damage: war dogs, killing pit, pitch ditch fire, oil, braziers/fire, burning man/animals, collapsing walls; workers'
   melee (woodcutter, hunter, ...); lord, lady, jester (what they do); animals (wolf, bear, lion).
F. Unit places on buildings: how many units fit on towers, gatehouses, keeps, walls; crenels (17:48 question).
G. Checker (pruefer), sheet, commit (#367).

## Risks

- Names: game names only from the German cr.tex (Daniel's rule), never ours.
- Liga changes values in memory (rebalancer): every value shown with the base game number AND the Liga number where liga_ai.json
  has one; values the Liga might change in memory without a JSON entry are marked "Grundspiel, Liga nicht gemessen".
- No game start without Daniel's word (start-riegel); everything here comes from code and files unless he allows an in-game test.

## Untouched

Buildings part of the page (except links from unit buildings to their units), worker pages (only linked), SamurAI code.

## Stage H: animations per unit (Daniel 06.12.2026 20:14: "Passt, Animationen" - units stages C-G accepted)

Goal: every fighting unit entry shows its animations (idle, walk, attack, shoot/reload, death, specials) as playable strips like the
workers (frames_spec.json -> worker_frames.py -> anim_rows on the page), with code lines per animation.
Probe 20:1x: a reader over the Update<Unit> functions finds the animation table per state automatically (UpdateCrusaderArcher: 14
states with tables, UpdateSwordsman: 4), but the picture base numbers appear in several code forms and walking / dying run through
shared functions - so: semi-automatic reader + manual check per unit, not a blind automat.
Order: H1 reader (tools/research/unit_frames_spec.py) writes a draft spec per unit type (gm1 from DAT_SPRITE_ID, states, tables,
bases, line refs) -> H2 manual check of the barracks units (9 types) against the code, strips via worker_frames.py, rows on the page
-> H3 Arabian units (8) -> H4 siege engines, lord, monk, tunneler, laddermen, engineer -> checker, commit, sheet after each batch.
Measurement per batch: every strip shown in the browser plays; negative run: a wrong base number must give a visibly wrong picture
(compare with the in-game picture of the same state).
Risks: shared walk/death tables (one source for many units); units with several picture sets (mounted, carrying). Unchanged: part 2.
- H1+H2 built, commit ca15d3be 20:25 (Daniel 20:19 "Ja, anfangen"): tools/research/unit_frames_spec.py reads Update<Unit> (7 barracks units - not 9 as
  planned: archer, crossbowman, spearman, pikeman, maceman, swordsman, knight), picture file from the exe's GM name table (index 18 =
  body_archer, 1000 bytes apart), per state the table and the picture formula (with facing * 8 or without); writes
  unit_frames_spec.json; worker_frames.py got spec/out file arguments and cuts the strips into docs/research/unit_frames/ (ignored
  like worker_frames). Page: folded block "Animations" per entry. Checked by eye: swordsman walk/attack/idle, archer reload, knight
  walk/death; knight shows only the horse (rider in body_knight_top.gm1, not overlaid - open). Negative run: base 0x79 -> 0x7a gives
  a different strip. Browser: players step (background position -300 -> -800 px). Not found by the reader: several states per unit
  (no base) - listed as open.
- Knight composed, commit ed79ba65 20:30 (Daniel 20:26 "Auch dieser zusammengesetzte ritter stuff"): renderUnits @ 004e7810 lines 215-234 draws a
  second layer (imageIDUnk from gmIDUnk, offset field63_0x88 - not set in UpdateKnight) when graphicSize > 1; UpdateKnight sets
  gmIDUnk = 0x6e (110 = body_knight_top) and per state a rider formula into imageIDUnk. Reader: formulas to gfxNumber (body) and
  imageIDUnk (top), also via a variable; layered units stop at the next table read; rider paired with the body animation of the
  same state. worker_frames.py + gm1_frames.js lay the rider over the horse cell by cell. Checked by eye: melee composite (rider
  with sword on the horse, 8 directions); strip 89 % transparent (measured in the browser canvas). Open: rider while walking (shared
  move code), rider variants field111 / field117 not paired.
- Checker batch 2 (C:\Users\danie\Documents\DD-Berichte\SAI\pruefer_2026-12-06_animationen_schub2.md, 5 red / 7 yellow / 5 grey),
  fixed, commit d2445c00 20:32: end picture never taken as base, facing carried by variables (spearman melee 0x281, archer wall 0x311 - checked, strip
  rows keep one direction); knight rider pairing (red 3) solved by the composite; no invented animation speed (None, page says so);
  page note names only the strips looked at and lists the states without formula per unit, plus running 0x81 and some deaths; state
  names for SIT_DOWN / FIRE_WEAPON. Still open (yellow 6-10): running sheet 0x81, aim/fire via goto (archer, crossbow), most deaths,
  pikeman decimal bases, DEATH_02 opposite facing.
- goto followed, commit e5dcff29 20:35 (unit_frames_spec.py): archer aim/fire found (17 -> 21 formulas), fire strip checked by eye (rows keep one direction).
- Running, ladder, rider while walking (06.12.2026 evening, unit_frames_spec.py + worker_frames.py): walking and running pictures come
  from updateUnits @ 00579300 lines 652-658 (walk mode 0x10 in all seven: facing + animationSheetFrameOffset + field234 * 8, field234
  0..15). Running = offset 0x81 in archer, spearman, maceman, knight, with the condition per unit read in its Update function
  (RUN_WHEN). Knight rider while walking/running: updateUnits lines 663-681 - even unit number: same number in body_knight_top,
  + 0x80 at the end of an attack run (sword swing); odd unit number: + 0x270 (rider with banner) - 5 strips. Ladder: state 0x68 +
  unitClimbing @ 0054c1c0 lines 130-145 (offset + table * 8 - 8 + facing, 12 pictures, 8 updates each) for units with
  DAT_UNIT_CLIMB 1 (archer, spearman, maceman); the crossbowman has the case but DAT_UNIT_CLIMB 0, its pictures there show the
  crossbow being spanned - note on the page instead of a strip. Checked by eye: all 4 running strips, the 5 knight strips, climbing
  of archer, spearman, maceman (rows keep one direction); browser 76 frames/s, players step. de.json entries of d2445c00 / e5dcff29
  were not committed then - in this commit.
- All formulas of the 7 barracks units found (06.12.2026 evening, unit_frames_spec.py): reader follows a goto to a label above the
  jump or in another state's code (deaths share one end, LAB_ in DEATH_03), stops when the label starts another table read (knight
  horse after rider); base put into a variable first (maceman melee 'iVarN = 0x269; goto' -> 0x261 with '+ -8'); 4 directions
  ('facing / 2 + base + frame * 4': spearman wait, maceman state 3); aim height variants by jugglerCount (acquireShootTarget
  0054b0d0 lines 151-166: 0 level or far, 1 target > 0x46 lower, -1 > 0x46 higher; archer field20-23, crossbow field60-65);
  fall-through case labels kept (states list); DEATH_02 of archer/spearman/maceman uses (facing + 4) mod 8 - strip rows turned
  (facing_shift); pikeman melee base by height (lines 581-594: 0x123 / 0x163 / 0x1a3, hand table PIKE_MELEE_BASES); strike
  order per substate (MELEE_ORDER); knight rider pick by unit number in standing / melee (field111/112, field117/116 over horse
  field113/118) via look-ahead to the shared 'imageIDUnk = iVar'; knight wall attack rider only (own strip from the rider file).
  Reader counts: archer 23, crossbow 17, spearman 17, pikeman 28 (9 melee = 3 tables x 3 heights), maceman 15, swordsman 12,
  knight 13 with base, 0 without. Check against HEAD: no shown base changed. Looked at by eye: archer aim -1 (bow up), pikeman
  0x123 up / 0x1a3 down, spearman wait (4 rows), maceman melee field51, crossbow fire aim 1, deaths (swordsman, crossbow,
  archer DEATH_02), knight melee odd rider, wall attack rider only. Browser: all new strips load, German heads present.
- Batch 3 (Arabian fighters 70-76) and checker fixes, commit 04af69f1 (06.12.2026 21:16): reader + hand texts cover all states (0
  without formula): Arab. Bogenschuetze, Sklave (walk mode 8: field231 0, 2 .. 14), Schleuderschuetze (aim height variants),
  Meuchelmoerder (four standing tables, hook throw by wall height 0x46 / 0xa0, climb with rope picture 1-7 by height - text, not
  laid in), Beritt. Bogenschuetze (walk mode 8 + rider, stateBasedSpeed 2; shooting from HorseArcher_DoShooting @ 00575820 in 3
  parts over a still horse), Arab. Schwertkaempfer, Feuerwerfer. Fire ballista (77) moved to batch 4 (no state switch). Arabian
  units: DAT_UNIT_CLIMB 0 -> climbing case noted, no strip. Checker over 3109c5a0 (C:/Users/danie/Documents/DD-Berichte/SAI/
  pruefer_2026-12-06_animationen_schub3.md): 2 red (running ticks; ladder tables swapped), 6 yellow, 3 grey - all fixed. Own find:
  own_words key 'Assassine' lost by a broad de.json filter -> build stops when own_words loses a key of the last commit (negative
  run done). 16 stale strips moved to docs/research/unit_frames/_alt_20261206/. Browser: 236 strips load, 0 errors.
- Batch 4, 06.12.2026 21:33 (this commit): people - Tunnelbauer 12, Leitertraeger 6, Baumeister 19, Moenche 14, Burgherr 13
  animations, 0 without formula (reader: chains of state tests by states_by_if, pointer form of gfxNumber, window 80, table
  variable never an end picture, small negative base, shared assignment after a test chain; by hand: the lord's death
  field18 + 0x2e0, the lord looking around field309, the engineer waiting field196). Siege engines read by hand (SIEGE in
  unit_frames_spec.py): up to three layers from the unit's own file (setUnitValues @ 0053b8e0 lines 18-20 - the place preview
  in 004381d0 is the map editor, not the game), worker_frames kind 'layers' + gm1_frames.js any number of layers; Katapult 5,
  Tribok 4, Mange 5, Sturmbock 4, Tragbarer Schild 3, Balliste 4, Feuerballiste 5 animations, cow throw found (targetingType
  UIT_THROW_COW). Belagerungsturm: its file does not decode with the AI-Toolkit reader (noise with all 10 palettes and without)
  -> formulas as text, no strips. 27 units, 334 animations on the page, browser: all load. Checker for batch 4: next.
- Checker over batch 3+4 (commits 04af69f1, 2be83414), fixed 06.12.2026 22:08 (report C:/Users/danie/Documents/DD-Berichte/SAI/
  pruefer_2026-12-06_animationen_schub4.md): 8 red, 9 yellow, 3 grey - each read again in the code before the fix. Siege engines:
  state 2 = load (FX_*_LOAD), US_RELOAD_WEAPONUnk = fire (FX_*_FIRE + shootProjectile) - catapult / trebuchet "Abschuss (Stein
  oder Rind)", the cow only a target choice. Reader states_by_if: only tests on the unit's own state, else part of
  'if (state != X) {}' starts block X, the state also from checkIfCitizenUnitIsAliveBasedOnState (lord melee 0x6a, lord wall
  attack line 941, tunneler US_AIM_WEAPONUnk line 635), hand line for the tunneler's other deaths (571). Per-unit state names
  (tunneler, lord, spearman wait; 'Shoot' for the shooters). Walk stateBasedSpeed 1: slave, tunneler, shield, catapult (3, 3, 3,
  8 ticks per picture). Run strips carry the states of RUN_WHEN. Slinger Liga hook 00573182 (movementRunUpTime, units at
  0x138854c - types.json). Every unit: Team-Liga changes of its Update function from code_abgleich.json. Engineer: walking with
  the pot 0x1f5 (movementSpeed 2), with pitch 0x2bd, standing with the pot 0x275 (code name US_SIT_DOWNUnk, pictures show him
  standing - eye). Tower: outlines decode, colours unknown; docked state, dead offset, flag of tower and ram. Lord: look-around
  state and row wrap, local_10, victory sounds. Assassin: rope drawn before him, five directions; after-image in melee. de.json:
  table pattern for any table name; 9 unused own entries removed (4 siege stand-hold sentences from the earlier generic pass).
  Strips: 17 + 1 stale moved to docs/research/unit_frames/_alt_20261206/. Browser 22:0x: 338 strips load, 0 errors; eye: catapult
  load / fire, trebuchet fire, mangonel fire, tunneler wait and other deaths, engineer 0x1f5 / 0x2bd / 0x275.
- Siege tower outlines (Daniel 06.12.2026 23:54 "Ja, Umrisse bauen"), try 1 at 23:56 - NOT on the page: tools/research/tower_outline.py
  (untracked, own TGX reader, grey shape with dark edge) draws wrong shapes (line diamonds), output moved to
  docs/research/unit_frames/_alt_20261206/ut_s_tower_umriss_versuch1/. Measured: header ok (89 pictures, 250 x 250, type 2, the
  last offset + size ends exactly at the file length 269928); every picture's data starts with many single 0x80 tokens. Next:
  decode a picture of a working unit (catapult) with the same reader and compare with the AI-Toolkit's gm1.js output to learn
  the real token rules for type 2, then rerun on the tower.
- Siege tower colours found (Daniel 07.12.2026 "Ja, Farben suchen"): palette 0 of gm/body_siege_tower.gm1. Code: UpdateSiegeTower
  @ 00544750 lines 50-51 set calculatedOwnerPlayerIndex and displayColorPlayerID to 0 on every tick; renderMap @ 004e8cf0 line 910
  passes calculatedOwnerPlayerIndex as DAT_RenderedUnitOwner (line 913: 9 if field43_0x5a != 0 - its only writer in the export,
  setMoveDelayForUnitsOnSameTiles @ 0052f260 line 25, sets 0); renderUnitAnimationUnk @ 0044fbf0 lines 24-34: owner 1 <-> 4
  swapped, palette = header of the unit's own gm (0x1fea604 + gm * 0x1458) + SEC_PlayerSlotUnitColor[owner] * 0x200 (mbr_0x10 = 1
  only for trees, renderMap 1852); SEC_PlayerSlotUnitColor reset from DAT_DefaultPlayerSlotUnitColor, measured at 0x00ab7e30 in
  Stronghold Crusader.exe: 0, 1, 3, 4, 2, 6, 5, 7, 8 (scratchpad pe_read_ints.py). loadGMFile @ 004559b0 loads the palettes
  unchanged (only 555 -> 565 for type 2, line 67). File measured (scratchpad tower_palette_probe.js): palettes 1-8 identical, the
  general default palette (75 of 199 gm files hold it, palette_scan.js; e.g. palette 0 of body_catapult.gm1) - noise; palettes 0
  and 9: wood colours, the tower looks right (eye, pictures 0, 72, 84; gm1_frames.js with palette 0, crc 547486484 - without a
  palette argument it takes the picture's own palette byte, 0 for all 89 pictures, so that is the same palette, no second check).
  MY ERROR of 06.12.2026: "noise with all 10 palettes and without" (batch 4 log above) was wrong. The test then made 7 pictures
  (scratchpad tower_pal0..5.png with gm1_frames.js, tower_nopal.png decoded as 2-byte colours) and I opened 2 of them - palette 1
  and the 2-byte decode - plus the strips move.png and stand_body.png drawn with palette 2 (the default palette too); Read calls
  counted in the session transcript: tower_pal1 1, tower_nopal 1, tower_pal0 0, pal2-5 0; palettes 6-9 were never drawn. "All
  10" was a generalisation from the default palette. The outline page text "Farben unbekannt" came from that. Fixed: tower_outline.js -> tower_frames.js
  (git mv, palette 0, files tower_<set>.png), gallery heading and captions in unit_sections.py, TOWER_NOTE in unit_frames_spec.py.
  Old outline pictures moved to docs/research/unit_frames/_alt_20261207/ut_s_tower_umriss/, try 1 script tower_outline.py moved
  to _alt_20261206/ut_s_tower_umriss_versuch1/ next to its output. Not built: the layers put together as the game draws them
  (body + wheels 0x47 lower + ramp) - offered to Daniel as the next step.
- Browser look (Daniel 07.12.2026 18:00 "Ja, öffnen"): colours right, but each tower only ~50 px - my max-height 420px squeezed
  the 250 x 2000 strips (the outlines had the same). tower_frames.js now cuts each set to the box its pictures fill together and
  lays one-picture-per-facing sets in one row (stand 1120 x 201, front 800 x 83, move 1152 x 624, docked 648 x 81, destroyed
  141 x 124); figures max-width 100 % (column 977 px, no sideways overflow). Generic unit note "which player gets which palette:
  not read" replaced for 27 units: players 1 and 4 swapped, then SEC_PlayerSlotUnitColor (default 0,1,3,4,2,6,5,7,8): player 1
  -> palette 2, 2 -> 3, 3 -> 4, 4 -> 1, 5 -> 6, 6 -> 5, 7 -> 7, 8 -> 8; owner = unit owner (UpdateCrossbowman @ 0055c7b0 lines
  32, 44; UpdateCatapult @ 00568320 lines 39, 45); lobby colour choice: not read.
- Checker over the tower colours (07.12.2026, report C:/Users/danie/Documents/DD-Berichte/SAI/pruefer_2026-12-07_turm_farben.md):
  0 red, 4 yellow, 4 grey, each read again by me and fixed. GELB: 89 pictures, 86-89 not set by UpdateSiegeTower (highest 0x55);
  ramp layer is behind the tower for facings 0, 6, 7 (gfxNumber, line 67) - captions now give the draw order, part names marked
  "by eye"; the page no longer promises pictures that a fresh checkout lacks (gallery or a "draw them with" sentence); the flag
  only outside GM_SOLITARY and while not dying. GRAU: "without palette" = palette byte 0 (all 89), not a second check; default
  palette in 75 of 199 gm files; error account completed (2-byte decode, the palette-2 strips, palettes 6-9 never drawn);
  both owner fields named (renderMap 910 / 1034 / 1434). Also added: spawnUnit @ 0053e440 lines 48-51 set 0 at spawn;
  singleplayer events set 5/6/8 for a tribe (processSingleplayerEvents 1496, 1604, 1613, 1730), the next update sets 0 again.
- Siege tower as the game draws it (Daniel 07.12.2026 18:45 "Ja, Turm-Bewegung"): tower_frames.js composes the three layers per
  state in renderMap's order (gfxNumber, imageIDUnk, imageID2; renderMap @ 004e8cf0 lines 1015-1060) with their offsets
  (field62_0x86 / field63_0x88 / drawYOffset; a positive offset also cuts that many bottom rows): standing and moving
  UpdateSiegeTower lines 56-91 / 325-353, docked 615-637; facings 0, 6, 7 put the ramp first (behind). Moving: updateUnits @
  00579300 steps only the wheel layer (lines 698-713 mode 0x13 imageIDUnk, 754-761 mode 99 imageID2) by (field231 / 2) * 8;
  field231 + 2 per completed move (lines 583-587), a move every movement speed 3 (units.json) + stateBasedSpeed 1 + 1 = 5 ticks on
  plain ground (lines 551-555, the same rule the catapult strip uses: 6 + 1 + 1 = 8). Page: heading "As the game draws the tower"
  with a player (tower_game_move.png 8 x 8 cells 145 x 201, data-tps 5 - same markup as the other units' players) and the
  composed standing and docked strips; the layer gallery stays below. Eye: composed stand and docked look like the game's tower
  (wheels under it, ramp in front for facings 1-5, behind for 0, 6, 7). Browser: the pane was closed, reopening needs Daniel's OK.
- Daniel 18:50 "Animation (0)", no docking animation, "sieht schräg aus": counter now counts the tower gallery (3, 6356eecf);
  docking has no animation in the code (US_STAND_UPUnk lines 441-475 raised ramp, line 486 switches, 609-637 lowered, no pictures
  in between) - shown as a before/after pair; raw layers folded on grey (Daniel 18:52 "Ja, so machen", e59becfc). Browser 18:49:
  the player stepped through 8 positions in 2.5 s (149 rAF frames). Checker (pruefer_2026-12-07_turm_zusammengesetzt.md): 0 red,
  4 yellow, 4 grey - layer table, drawing rule, 5 ticks and markup hold. Fixed: standing / docked keep the wheel picture of the
  last move step (modes 99 / 0x13 also there, field231 never reset on stopping) - captions say "here picture 0"; flag left out -
  said in the heading; "5 ticks" only without group speed or crowding; existence check covers all composed files. Open: no unit
  test for compose() (checked by eye and by the checker's byte-equal rebuild); TOWER_NOTE line refs for standing (99-135 is the
  standing state, 56-91 a one-tick transition) not changed.
- 07.12.2026 19:0x (Daniel "Einheiten auf Zinnen", "Ja, Felder zählen"): a new units block first claimed "no fixed number per building" and "towers spill onto walls" - both contradict the checked stage F rows (mouse order limit 5-121 places, isTowerTileOvercrowdedByCurrentPlayer; tower / keep tiles spread only within the building, <= 25 steps). Found by reading order_rows before counting; block rewritten as a summary that points to the rows. My error: took the plan's 'still open' without searching the code for the question.
