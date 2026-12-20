# Plan: build ledger ("Bau-Zähler") - why something was or was not built (#367 follow-up)

Working file (Grundgesetz P3.8); sheet for Daniel: `Documents/DD-Berichte/SAI/SAI_2026-11-30_plan-bau-zaehler.html`.

## Daniel's words (original)
- 30.11.2026 19:01: "es wäre wie beim wie kommen rohstoffe an/weg/werden modifierziert vielleciht mal ganz sinnvol das gleiche zu machen
  für warum kann etwas nicht gebaut werden/kann etwas gebaut werden und ort wirklich mal ALLE gründe auflisten von terrain über darf nicht
  gebaut werden wegen wegweiser oder feindlichen einheiten etc. Damit wäre als abfallprodukt jeglicher grund erkennbar warum jemals
  irgendetwas gebaut/nicht gebaut wurde"
- 30.11.2026 19:03: "ja plan zeigen. Übrigens weiß ich aus alten exploit videos dass man holzfällerhütten und auch ochsenjoche gefühlt
  überall bauen kann sind die einfach als außnahmen oder irgendwie in der liste? Das müsste ja dann auch da drinnen stehen"
- 30.11.2026 18:59 (on my too narrow expectation): "Es kann ja jede entität drüberlaufen und blockeirte ... so eng zu fassen macht dich
  unnötig blind."

## Read in the game code today (19:01-19:05), not yet measured
Source: data/research/funktionswissen/eingang/spiel_100.txt (checkBuildingCanBePlacedHere 0x005037B0, lines 364-1155) and spiel_096.txt
(isBuildingPlacementAllowedAtTile 0x004F9A60).

1. The game keeps its own reason: TileMapState.buildingPlacementFail (0 ok, 1 refused, 2 refused at map edge/outside the map) and
   buildingPlacementFailReason (BuildingFailReasonEnum). Values set in the function: 0x11, 0x12, 0x15, 0x16, 0x17, 1000 and the named
   BFRE_NOT_IRON_ORE, BFRE_NOT_OIL_MARSH, BFRE_NOT_ADJ_STOCKPILE, BFRE_NOT_ADJ_GRANARY, BFRE_NOT_ADJ_ARMORY,
   BFRE_DEFAULT_CANT_PLACE_THAT_THERE. Measured in run K (02.11.): values 3, 17, 22, 23 occurred.
2. Exception group (answer to Daniel 19:03): woodcutter (M_MAPPER_WOODSMAN), ox tether (M_MAPPER_OXENBASE), quarry, tunnel, the four
   farms, iron mine, pitch workings and quarry pile jump straight to the tile checks. They skip "enemy too close" (0x11), "signpost
   nearby" (0x15), the castle build range (0x12, multiplayer only) and findSomeSuitableLocationUnk (0x11). That is why they can be
   built "everywhere".
3. Other groups: stockpile/granary/armoury - multiplayer only an enemy within 3 tiles; killing pit/pitch ditch/drawbridge/dog cage -
   dog cages at most 10 (reason 1000), enemy too close (30 tiles single player, 15 multiplayer), opponent building within range,
   castle build range, signpost; every other building - enemy too close, signpost, findSomeSuitableLocationUnk.
4. Per tile: outside the map / map edge / LogicLayer 0x30 -> fail 2; isBuildingPlacementAllowedAtTile: height limit and height
   difference, another building, any unit except a chicken (for an AI: the lord or a selectable foreign unit), sea, river, walls/gates,
   trees, farm fields, ford, moat, marsh.
5. Ground: farms need fertile land on every tile (0x16) and at least 50 grass tiles (0x17); iron mine more than 3 iron tiles; pitch
   workings at least one oil tile; stockpile/granary/armoury next to the existing one (BFRE_NOT_ADJ_*).
6. Not read yet: checkRequiredResourcesForBuildingOrPlanToBuy 0x00457B80 (resources), placeBuilding 0x005162D0 (what happens after the
   check), the callees (isEnemyTooCloseUnk, isSignPostWithinDistance, isTileInRangeOfKeepRange, findSomeSuitableLocationUnk,
   isOpponentBuildingInRange, getEmptyBuildingCount) and the full BuildingFailReasonEnum with the game's message texts.

## Steps (each with a measurement and a negative run)
0. Inventory: read the open functions of point 6 completely; table "check | reason value | which buildings | game mode | source".
   Read the full reason enum (numbers + names + the message text the game shows). Done = every value the code can set is in the table.
1. Kern hooks like the goods ledger: at the end of checkBuildingCanBePlacedHere (player, mapper, x, y, fail, reason, caller), at
   placeBuilding (built id or nothing), at the resource check (result). Caller filter: the human preview calls the check on every
   mouse move - only calls from the command path and from the AI count, the rest is counted separately as "Vorschau".
   Negative: a build on a free spot gives "gebaut", a build on the keep gives the game's reason.
2. Per refused tile: which branch of isBuildingPlacementAllowedAtTile hit (Rust replica that reads the same layers), with unit type
   and owner. Cross-check (like the goods ledger against the end screen): the replica's verdict must equal the game's for every tile;
   every mismatch is written as "Grund unbekannt" - that means a branch was missed.
3. Output ucp/villagestudio/kern_bau.txt: one line per attempt, a sum per reason, all players (as the goods ledger, Daniel 29.11.
   13:25 "messen ohne Einschraenkung").
4. Offline tests for the replica with built layers, each branch with a negative run.
5. Test run on a test map (only with Daniel's Ja, expectation first): one attempt per reason, e.g. woodcutter far from the castle
   (expect: built), farm on stone (expect 0x16), barracks next to an enemy (expect 0x11), farm under a walking unit (expect: tile branch
   "Einheit"). Then the farm-26 run with the full ledger.

## Not touched
The Takt-Bauer's decisions, the goods ledger, the plan search.

## Risks
- logik.lua installs the detours (as for the goods ledger) -> the active logik.lua in the module zip changes; backup before.
- AI players check many spots per tick -> cost; measure the Kern time per tick (waechter line) before and after.
- The replica can drift from the game -> the cross-check of step 2 catches it on every attempt.

## Step 0 result (read 30.11.2026 19:07-19:15)
- Places that set buildingPlacementFailReason: checkBuildingCanBePlacedHere (0x11 enemy too close / findSomeSuitableLocationUnk,
  0x12 outside castle range, 0x15 signpost, 0x16 not all tiles fertile, 0x17 fewer than 50 grass tiles, 1000 dog cages > 10,
  BFRE_NOT_IRON_ORE, BFRE_NOT_OIL_MARSH, BFRE_NOT_ADJ_STOCKPILE/GRANARY/ARMORY, BFRE_DEFAULT); validateWallBuildPath 0x005029D0
  (0x11, 0x12, 0x13, 0x15); isTileInRangeOfKeepRange (0x12); evaluateBuildingPlacementAtCursor (0x14, DEFAULT); UI handlers (DEFAULT, 1000).
- Refusals without a reason value: map edge / outside the map / LogicLayer 0x30 (fail 2); stockpile >= 32, granary >= 8, armoury >= 8
  empty ones; quarry fewer than 8 boulder tiles; drawbridge height; tunnel without target; extra parts of barracks, guilds, oil smelter.
- Resources: ClickPlaceBuilding (command 28, 0x00481D90) checks resources ONLY in multiplayer; in single player the UI checks before
  sending. Payment in processPlacementResourceLossForBuildingType 0x0041BFD0: free with solitaryAllBuildingsAreFree, in the editor, for
  the keep in single player, and when a player has less wood than a woodcutter's hut costs and no woodcutter.
- placeBuilding 0x005162D0 runs the check itself (unless field122) and stops on fail; tutorial can forbid.
- The text the game shows: cr.tex group 77 (0x4D) via setBottomLeftTextDisplayText(1, 0x4d, reason); the mapping number -> text is
  NOT a plain index (enemy and castle-range texts are not neighbours) - open, measured in the test run.
- LogicLayer bits read from the machine code of 0x004F9A60: sea 0x1, PLAIN1_AND_FARM 0x4, pitch 0x8, border 0x30, rock 0x80, wall 0x100,
  tree 0x3000, river 0x100000, ford 0x200000, fields 0xF000000, building 0x10000400, marsh 0x20000000, moat 0x40000000.

## Built (19:15-19:16)
- bau.rs (Kern 184): feld_zweig replica + 8 tests, 5 negative runs (takt_bauer/gegenprobe_bau_rs.txt); export samurai_bau_event; journal
  kern_bau.txt (one line per real build check and per placeBuilding), sums kern_bau_summe.txt every 100 ticks. Kern tests 249 green.
- logik_stand_20261130.lua: hooks on check / place / preview (core.hookCode, entry bytes checked); compiles in Lua 5.4. NOT active:
  the module zip is locked while the game runs - ready copy in data/research/stufe1_messung_20261129/bau_zaehler/, backup of the live
  zip as selfaware-runtime-0.1.0.zip.vor-bauzaehler-20261130. Goes live at the next game start.
- Footprint assumption x..x+size-1 / y..y+size-1 and "every tree blocks" are checked by the cross-check (grund_unbekannt).
