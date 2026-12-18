# Plan: SHC wiki - the remaining game areas (SAI, 07.12.2026)

## Request (Daniel's wording)

- 18:59 "Nice ist damit alles erledigt? Was fehlt denn noch? Jetzt mal wirklich von ALLEM ALLEM vom spiel. Ich meine schon das spiel"
- 19:03 "Auf deiner liste fehlt noch Taktiken: -Stacking -Seasoning Funfacts (z.B: den Extra baumodus siege that, was passiert wenn
  man gewissen dinge im spiel macht z.B: wenn man bei einem ki gegner den eingang versperrt reißt er seine außenwirtschaft ab etc."
- 19:07 pasted list 1-9; "Ja, mit Handel" (answer to "Soll ich die neun Bereiche der Reihe nach abarbeiten, mit Handel beginnend?")

## Order (one after another; each: search code + page first (feedback_archiv_vor_gibt_es_nicht), read code, data json, text in a
## section, build, German check, browser, checker, commit #367, sheet)

1. Handel: buy / sell prices per good, trader, Liga prices (goods.json / goods_liga.json exist - check first what they hold).
2. Feuer: how a fire starts, spreads (SomeFireSpreadFunction 00405130, AFireSpreadFunction 004054e0, spreadFireRandomlyToBuildings
   00422c60), damages, is put out (well / water pot).
3. KI-Gegner: how AI lords build, trade, recruit, attack (AI functions 004c..-004f..; Liga AI files).
4. Karte und Rohstoffe: deposits, fertile ground, oases, trees (part 3 has trees / growth).
5. Spielablauf: start goods and gold, victory / defeat, campaign.
6. Belagerung im Ganzen: HP and repair of walls, towers, gates in one place.
7. Krankheit: how plague starts and spreads.
8. Taktiken: stacking, seasoning (SamurAI wirtschaft.py has seasoning - read it, not in the wiki).
9. Funfacts: build mode "Siege That", AI tears down its outer economy when its entrance is blocked, etc.

## Rules

- Search before "fehlt": git log -S, grep tools/ and the built page (07.12.2026: stage F was already done).
- Every number with its code line; Liga values from liga_ai.json / rebalancer / code_abgleich; "nicht gemessen" where it is so.
- Game names only from cr.tex (the page check stops made-up German words).
- No game start without Daniel's yes (start-riegel).
- Before a tool reads a data file another program wrote (e.g. daten_abgleich.txt), read the writer's code for the format - never
  infer it from a few lines (12.12.2026: trail_read.py spread the Liga words gap-free, but daten_abgleich.py groups changed words
  with gaps of up to 3 and lists at most 8 values; 41 of 57 Liga troop rows were wrong, the checker caught it).
- Before building: list EVERY section and h3 of the built page and every builder line that names the topic, in full, not cut by
  `head` (07.12.2026 Feuer: `grep ... | sort | uniq -c | head -40` hid the existing block "3. Units: damage that does not come
  from units (fire and traps)"; found only while building). Handgriff: `grep -n -i "<topic>" tools/research/*.py | grep -i "titel\|<h3\|id='"`
  and `grep -o "<h[23][^>]*>[^<]*<" docs/research/Worker_Knowledge.html | grep -i "<topic word en>\|<topic word de>"` - read all hits.

## Log

- 19:08 plan written, starting 1 Handel.
- 19:09 1 Handel: ALREADY ON THE PAGE - building 'Marketplace' has the price table of all goods (buy / sell 5 pieces, base and Liga, worker_knowledge_sheet.py lines 461-473, goods.json from goods_read.py) and 'how a trade works' (ProcessBuyOrSell @ 00465e60). My inventory sheet of 19:02 called it missing: the sample read only the first 300 characters of the German spans and counted German words - a weak sample generalised (my error, told Daniel). Before each next area: grep the built page in both languages AND the sheet builder for the topic. Next: 2 Feuer.
- 19:10 2 Feuer, started. On the page so far (grep): fire watch walks to burning buildings (worker_knowledge_sheet.py ~583-594, UpdateFireWatch @ 00543340 lines 156-165), pitch store destroyed sets fire (strength 3, ~877); NO rule section on fire. Read: spreadFireRandomlyToBuildings @ 00422c60 - lights `count` random buildings of a player, weighted by getBuildingFlammabilityFactor (factor 0 or 4: never, 5: weight 5, else 1; lines 21-83; lightUpBuilding). Next: callers of it (events?), SomeFireSpreadFunction @ 00405130, AFireSpreadFunction @ 004054e0, lightUpBuilding, getBuildingFlammabilityFactor table per building type, fire damage per tick, how wells / water pots put it out, Liga changes (code_abgleich).
- 19:19 2 Feuer read: getBuildingFlammabilityFactor (groups 1 / 5 / 4 / 0), lightUpBuilding (own fire spares own buildings except
  factor 4; cooldown; warning every 800), updateBuildings (damage 1 or 4 per 20th pass, parade grounds go out below 490),
  extinguishBuildingFire (cooldown 2000), UpdateFireWatch + findClosestReachableAlliedBuilding (team, nearest reachable, whole
  building + same uidWhenPlaced), fire sources (slaves, fire ballista < 50 health, pitch store, events, trees), Liga: only
  processFireDamageToUnit differs (rebalancer fire table, liga_ai castle.fire_damage 75). Found while building: part 3 already has
  spreading / unit damage / pitch ditches / killing pits / pitch pot (unit_sections.py 418-500, anchor units-fire) - my first
  grep missed it (rule added above). New part "5. Fire" (fire_section.py, fire_rules.json) holds only what was missing and links
  to part 3; parts 5-7 renumbered 6-8. Name bug fixed: empty mapper matched the ruins button. cr.tex 78/59 is a placeholder "59".
  Browser checked EN + DE. Checker running.
- 11.12. 20:43 2 Feuer, checker (new session, other account; report DD-Berichte/SAI/pruefer_2026-12-11_feuer.md): 4 red, 13 yellow,
  5 missing, 4 grey. Re-read by me before changing: UpdateFireEntity 107-137 (counter +1, check ==6, +1 -> check only sees odd
  values: level never drops to 2, out after the 5th step), igniteFireAtTilesDistanceAway 36-48 (distance 1 = own field, so trees
  1-4 light own field + 8 around, kind 15 only its own field), processDamageToBuilding 243-262 (oil smelter only),
  code_abgleich (processEntityHitBuildingOrUnit, UpdateSlave, processFireDamageToUnit, UpdateFireBallista listed; ballista
  PUSH 0xa at 0040805b not in diff), lightUpBuilding 24-50 (grounds skip cooldown; campfire type 51 factor 0), updateBuildings
  120-172, spreadFireRandomlyToBuildings 21-83 (line 68 uses building 2000), updateTrees 15/83-95, aiFindBuildingToAttack 27-35
  (only caller UpdateFireBallista 80), findClosestReachableAlliedBuilding 17-40, water pot 3 workers 0040f9d0 77-94,
  ucp-config o_firecooldown off. Fixed: fire_rules.json (rules rewritten, slaves / ballista / oil smelter removed as repeats of
  part 3, game words Vorratslager / Wassertrog from the menu names, stale export path), fire_section.py (factor-0 row from the
  build menu, Liga sentence, link text), unit_sections.py part 3 (EN "campfire" removed, slave every second blow). Not taken:
  the six other AI target places the checker named (not re-read by me).
- 11.12. 21:2x 3 KI-Gegner (Daniel 11.12. "gut dann starte ihn schau an und mache sofort bereich 3 ki gegner"). Searched first: page
  headings in both languages (no AI section), tools/research (none), VillageStudio doku/Wissensstand.md (sections Bautempo, 4.
  Verhalten - read, used as pointer only, every rule re-read in the export). New: tools/research/ai_lords.py ->
  ai_lords.json (16 lords x 169 values from setAICParameters_01..16, checked against vanilla.json of UCP aicloader-1.1.2: 0
  mismatches; negative run with 2 falsified values: both caught), ai_rules.json + ai_section.py (part 6: timing, building,
  taxes and rations, trading, recruiting, strength/mood, target choice, Team-Liga). Read: updateDateAndTime, updateAIBehaviour,
  004f1860, aiDecideOnNewBuildings, aiShouldBuild*, setNextFarmTypeToBuild, aiUpdateTaxesAndRations, aiBuyAndSellGoods,
  sellExcessGoods, sellGoods, buyRequiredGoods, requestGoods, shareGoldAmongTeamMembers, aiRecruitUnits,
  updateAIStrengthState, selectAttackTarget, setCurrentAttackStrength. Liga: code_abgleich lists 8 AI functions; evaluated 2
  (6-month defend phase removed, weekly 'units that cannot reach the keep vanish' skipped), 6 hooks not evaluated. Lord names
  cr.tex 79/239+9k. Parts 6-8 renumbered 7-9. Not read yet: siege engines, tunnels, raids in detail, sorties, patrols, AIV
  plans, answers to a human ally. Notes for area 9 (Funfacts): 'Siege that!' is "Sturmfrei!" in German (cr.tex 94/23); AI units
  that cannot reach their keep vanish weekly (004f1860 line 64, not in the Liga); short of supplies the AI tears buildings
  down (updateAIStrengthState 209-240).
- 11.12. 3 KI-Gegner, checker (DD-Berichte/SAI/pruefer_2026-12-11_ki_gegner.md): 6 red, 16 yellow, 4 missing. Re-read by me:
  processDamageToBuilding 200-204 (ResourceRebuildDelay comes from losing a building, not from a missing resource),
  aiShouldBuildFarm (0 = always for farms), updateAIStrengthState 164-216 (nervous while the team stays weak, first month no
  teardown), aiShouldAttackOrWaitForTeamCoordination 25-34 (AttForceBase + extra; extra 0 vs troop value < 101), requestGoods
  (human allies only), code_abgleich: destroyAnyBuildingInCategory RET 8 (Liga never tears down), setCurrentAttackStrength cap
  200 -> 3000, 00424270 / 00530650 (weekly block: unreachable AI buildings removed, units that cannot reach the campground
  vanish). All fixed in ai_rules.json; checker-only claims marked "laut Prüfer". Not taken over: missing items 23-25 (listed
  as not read on the page). Test tests/test_ai_lords.py (3 cases, two negative). Browser 11.12. (own window, German): part 5
  table and part 6 with the 16-lord table seen.
- 11.12. 4 Karte und Rohstoffe (Daniel "Ja, Bereich 4"). Searched first: page headings + text in both languages (only the game's
  help texts "must be placed on fertile oasis grassland"; building_properties.py already shows height limit and rock / marsh /
  moat per building; part 3 has trees). Read: checkBuildingCanBePlacedHere 005037b0 (iron >= 4, oil >= 1, boulders >= 8, farms
  all fertile + >= 50 oasis grass / thick scrub, distances 30/15, keep range, adjacency 32/8/8, dog cages 10), isBuildingPlacement
  AllowedAtTile 004f9a60 (sea, river, ford, rocky AI-only, marsh, moat, trees), getCastleBuildRangeForMapSize (160:45, 200:50,
  300:60, else 70), enums Logic1 / Logic2 / BuildingFailReasonEnum; ground names cr.tex 8/155-186; messages cr.tex 77 (entry =
  fail reason, 7 of 7 named reasons match). Liga: none of the 5 functions differ (all 4581 compared). New: map_rules.json,
  map_section.py (part 7); parts 7-9 renumbered 8-10. Browser 11.12. (own window, German): part 7 seen.
- 12.12. 4 Karte und Rohstoffe, checker round (DD-Berichte/SAI/pruefer_2026-12-11_karte.md): 2 red fixed 11.12. (empty stores, farm
  height = sound only). Yellow applied 12.12.: re-read isTileInRangeOfKeepRange 004a1c40 (own keep entrance, ally keep half range),
  findSomeSuitableLocationUnk 004a1d30 (no building of another team right next to it, except quarry / killing pit), setTerrain
  260-272 (moat digging) and 368-402 + placeWheatfarm 58-66 / placeKillingPit 48-56 (placing farm / keep / killing pit turns free
  fields around into thick scrub and erases iron, boulders, rocks, pitch); game names cr.tex 8/58-61, 8/169-173, 11/34, 8/26.
  Checker-only claims marked "laut Prüfer" (walls via validateWallBuildPath, signpost distance, tree kind -> name, Liga data
  tables unchanged). Wiki server not running after the app restart (start-riegel: no go-ahead in Daniel's last message) - the
  corrected part 7 is checked as text, not in the browser.
- 12.12. 5 Spielablauf (Daniel "weitermachen"). Searched first: page text (keep / stockpile / armory already say how start gold
  and goods trickle in; nothing on amounts or game end). Read: resetVariousCountsAndStatisticsAndStartGoodsAndResources 00455e10
  (assembly 00456027-00456063: gold = 0x616650 + (fairness + startLevels x 5) x 8, human +0 / computer +4, x3 on the Extreme
  trail), LaunchSkirmishGame 00441270 (start goods DAT_StartGoods 0x6151F8 by startLevels; start troops 592-626; popularity
  slider 631; year 1181 month 6), setStartingYearAndStartingResources 004be590, checkSkirmishGameDefeat 00486600, UpdateLord
  0056c560 657-669 (dead lord: player destroyed, statue after 5 rounds), updateMilitaryCampaignMissionState 004c2280 29-87,
  processSingleplayerEvents 004c31a0 61-62. Exe tables read with read_exe_ints.py (base + Liga file identical); Liga memory:
  daten_abgleich 5601-5602, 5667 (normal game goods and gold), code_abgleich line 112 (start tax 3 -> 2). Game words cr.tex 2,
  4/0, 241/0-4, 242/1, 199/106-129, 79/36-37. Checker (pruefer_2026-12-12_spielablauf.md): 1 red (popularity x 10 wrong - it is
  x 100 inside, shown as set), 10 yellow, all applied; checker-only claims marked. New: game_rules.json, game_section.py (part 8);
  parts renumbered 9-11, de.json 'Full report' pattern widened to (\d+). Not read: Crusader Trail order, missions 16-20 one by
  one, start troop table numbers, mission score. Browser 12.12.: part 7 (corrected) and part 8 (before the checker fixes) seen;
  table gap bug (separate language spans) fixed and seen.
- 12.12. 5 Spielablauf, addition (Daniel "Erst Bereich 5 fertig"): start troop table (LaunchSkirmishGame assembly 004420bc-0044212a:
  troops 0x615308 + (game type + lord x 3) x 80, per cent 0x615324 / 0x61533C + advantage x 4; unit order spawnQueuedReinforcementWaves
  skirmish branch 328-448, place 7 skipped), Crusader Trails (CampaignTrailMission records at 0xB3EB34 + 276 / 7476; the Extreme trail
  from extremeTrail.csv - its last line names the columns), missions 16-20 = historic campaign 4 "Kreuzfahrerstaaten" (cr.tex 8/313).
  New tool tools/research/trail_read.py -> trails.json. Checker (pruefer_2026-12-12_spielablauf_nachtrag.md): 5 red - Liga troops
  wrongly decoded from daten_abgleich (rule added above; Liga column removed: aiSwapper writes each character's troops), Extreme record
  list is a placeholder (now CSV), "Militär-Kampagne" wrong, mission 20 has no order and no waiting month, "on top" wrong; 9 yellow
  applied (waiting months 18/19, mission 16 videos, titles proven by 004dd7b0, invented trail names removed, troops.lua). Browser
  12.12. (own window, German): troop table, trails, Kreuzfahrerstaaten seen; titles match the map files (Look_out = Wachsam).
- 12.12. 6 Belagerung im Ganzen (Daniel "Ja, Bereich 6"). Searched first: page (scattered: tower / gate health on the building
  pages, wall height = health in castle_parts, gate damage pictures, units on destroyed towers in part 3). New: siege_values.py ->
  siege_values.json (close-combat damage per unit: rebalancer 1.1.3 byte patterns searched in the base exe, each hit named by
  function - all 15 in the right Update* function; spearman read in assembly), siege_rules.json + siege_section.py (part 9: health,
  close combat, siege engines, repair); parts renumbered 10-12. Read: UpdateSpearman 650-683, processEntityHitBuildingOrUnit
  322-528, processEntityDamageToBuildingCollateral 30-101, UpdateBatteringRam 356, updateRepairCostAndReturnIfDamaged,
  ProcessTowerRepair, repair button 00466160 / 00466320, openBuildingStatusMenuForBuildingID 160-167 / 237-243, placeGatehouseSmall 31,
  DAT_IsGateOrTowerArray 0x5B9980, health tables 0x5BA218 / 0x5B9458 (wooden gate 200). Checker (pruefer_2026-12-12_belagerung.md):
  5 red - gatehouses take the wall value (wall bit on their fields), stones hit 3 x 3 around incl. own team, repair button only
  towers / gatehouses / wooden gate, drawbridge falls with its gatehouse and the Liga 100 does not act, walls only every second
  blow; 7 yellow - ballista / fire ballista do not hurt castle parts, crossbowman values, tunnels, gate names 8/91 and 8/29,
  "Sturmbock", English leftovers, stones on walls get the wall rules. All applied; checker-only claims marked.
- 14.12. 7 Krankheit, 8 Taktiken, 9 Funfacts (Daniel 14.12. /dreizeiler "bitte weitermachen danke. Das Wiki soll heute fertig
  werden"). Searched first: page (cloud sources at the apothecary, plague popularity row in part 4, apple tree stages at the apple
  farm, AI weekly removal in part 6), repo (economy.py seasoning, gruppenplan.py stacking measurement, assassinen.py). New parts:
  10 Krankheit (disease_rules.json + disease_section.py: damage 400/200/150 x healer steps 100/80/60/40 %, safe places, immune
  unit table 0xb55d00, cloud life, healer search, Liga unchanged except o_healer), 11 Taktiken and 12 Funfacts (tactics_rules.json,
  funfacts_rules.json, tactics_section.py: stacking measurement + one unit per missile, seasoning from selectClosestTree, weekly
  removal of unreachable AI buildings with the kept-types table 0x5b7d98, 'Sturmfrei!' mode). Parts renumbered 13-15. Page check
  stopped "Assassine"/"Lord" in a paraphrase of Daniel's rule - game names Meuchelmoerder/Burgherr used. Browser look: wiki server
  was not running (start only with Daniel's yes), the pane cannot open local files - German text checked from the built page instead.
- 14.12. 7-9, checker round (DD-Berichte/SAI/pruefer_2026-12-14_krankheit.md: 3 red, 11 yellow; pruefer_2026-12-14_taktiken_funfacts.md:
  5 red, 10 yellow). Re-read by me: UpdateHealer 408 / 427 (a picked cloud is frozen for good - velocityUnk -10000, it lives only
  ~830 ticks by the checker), limits are "below 31 / below 7" = at most 30 / 6 tiles (square), 00407190 lines 162-182 (a stone hits at
  most ONE unit; neighbour tiles only for units with field67_0x90), 00530650 lines 21-22 (only non-soldiers vanish), 004f1860 line 17
  (not in GM_SOLITARY). Also fixed: apothecary state text "cloud reserved" -> frozen, part 6 vanish sentence, apple farmer 4 picking
  walks (3 apples), seasoning gap lies in B's stages 4/5, stacking measurement only beside hovel/granary, menu name "Sturmfrei"
  (cr.tex 11/34). Checker-only claims marked "laut Pruefer". Server started on Daniel's "du darfst ihn auch ohne mein ja starten go
  ahead"; parts 10-12 seen in German in the own browser tab.
- 17.12.2026 20:31 open points (Daniel 17:49 "Ich habe gesagt alles", 17:51 "Einstiegsseite (Empfohlen)", 18:02 "Erst kleiner PR, dann
  Rest (Empfohlen)"; 18:18 the Seasoning-measurement question was rejected - that way stays open with Daniel). (1) Every
  "by the checker" / "laut Pruefer" re-read in the code: 46 in the data files, 13 in the builders. Wrong or incomplete and fixed:
  Liga apples unchanged (no baseDelivery for Fruit, UpdateAppleFarmer not in code_abgleich); lord statue after 5 TICKS (end check
  runs every tick, processGameTick line 132), not 5 weeks; start popularity reset to 80 by the game-type button (00429a40 134-139
  -> 00429710 line 36); deposit bits also cleared by setLand, placeRock, walls (searched all LogicLayer writes); signpost distances
  30 / 0 / 15 / 37 / 7 (00500bb0); stables/knight address was the horse archer's (UpdateKnight 484-490); run-up rule in 7 troop
  kinds + tunneler, woodcutter; wolf warning only "struck a unit of his"; my own 00407a95 label (base value, not fire ballista).
  (2) Part 0 "The essentials in two minutes": essentials.json (20 facts) + essentials_section.py - the build stops when a number
  is no longer in its source (negative run: 401 instead of 400 -> stop); '#@@title' links resolved in worker_knowledge_sheet.py
  link_parts. Build green, German complete, links checked in the browser (20 of 20 land on their part). (3) UCP-Wiki: read-only
  clone beside the repo (Tools/UCP-Wiki), branch docs/fire-mechanics, one page Game-Mechanics/Fire.md made by
  tools/research/ucp_wiki_export.py + link in Game-Mechanics.md, committed locally (noreply author). Fork, push and PR wait for
  Daniel's yes to exactly that push.
- 17.12.2026 21:xx checker (DD-Berichte/SAI/pruefer_2026-12-17_pruefer_stellen.md): 2 red, 7 yellow, 7 grey - both reds re-read and
  true: Liga apples follow the Liga's fear-factor productivity (ComputeGoodsProduced @ 00530d70 via UpdateAppleFarmer line 189), my
  "unchanged" was wrong; the soldier mark has 29 writers (7 write the game time, not 0) - archers etc. do not vanish either.
  Yellows: code fields back to pure references, prose moved into en/de (no English left in German brackets, 20 patterns = 0);
  00407a95 = catapult splash; lore name rule with cow/chicken/dog/ox; deposit bits per function with lines; essentials facts 5/11/
  16/19 narrowed; essentials check now also tests the shown sentences (every digit number must be checked; negative: "50 ticks"
  stops). Grey: range 7 lines 162/180, fire ballista PUSH at 0040805b, tree names marked as button order, AI delay callers, part 0
  renamed "Start: ..." (two parts began with "0."). Open, told Daniel: about 8 older dated checker notes ("Pruefer 06.12./01.12.",
  36 of them the movementSpeed writer search in worker sections) were not re-read today.
- 17.12.2026 UCP-Wiki PR opened on Daniel's "Ja, PR öffnen": fork DanielFleger/UCP-Wiki, branch docs/fire-mechanics (924d5c8),
  https://github.com/UnofficialCrusaderPatch/UCP-Wiki/pull/18 (open, mergeable, 2 files +56, "Part of #10"). Next pages on the same
  way after the maintainers answer (tools/research/ucp_wiki_export.py).
- 17.12.2026 late: older dated checker notes re-read (18 statements; corrected: aim height writers, lord picture shift, moat
  callers incl. ClickDestroy, CODE_SPEED gaps 2/47/64 + 44/45/55/67; button brightness measured on 87 pairs). Checker
  (pruefer_2026-12-17_aeltere_vermerke.md): R1-R4 fixed in builders and data (aim height text in unit_frames_spec.py, rabbit,
  jester incl. Liga 0056e61a, healer states 5/6). STILL OPEN (usage limit): G2 lord line 110 and "looking around" wording, G3 27
  setters / 2 clearers in ai_rules, greys (knight +0x270 only when walking, cage dog line 70 DE, 374+1 animationSpeed writers,
  unit_sections.py comment line 253); then rebuild, browser, commit #367, push via worktree, sheet. Nothing of this round is
  committed yet.
- 18.12.2026 round of 17.12. finished (other session stopped by the usage limit). Read again in the code: lord speed line 110 (idle
  walk) and 363 = state 7, walk to a building, not "looking around"; 452 = walk to his keep (speed 1); soldier mark: 31 writes in 29
  functions, 27 set it, setUnitValues and UpdateGhost only clear it (UpdateLord line 55 writes mapTimeInTicks via dVar12). Greys done:
  knight sentence, cage dog line 70, animationSpeed 374 + 1 (HorseArcher_DoShooting), comment. Regenerating unit_frames_spec.py gives 0
  differences in unit_frames_spec.json, unit_frames_draft.json, de.json (checker R1 closed). New while looking at the page: part 3 said
  "not read here" for damage to buildings / towers / walls although part 9 has the values - now shown from siege_values.json
  (unit_sections.py siege_damage). Seasoning: in-game measurement dropped (Daniel 17.12. 21:03 "Ich weiss nicht warum du seasoning
  messen musst"); the page keeps "reckoned from the code, not measured". UCP-Wiki PR #18: open, no comment yet (18.12.).
