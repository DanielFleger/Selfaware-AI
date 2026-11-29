# Plan: learning AI, stage 1 (food scenario, #367)

Working file (Grundgesetz P3.8); the sheet for Daniel is `DD-Berichte/SAI/SAI_2026-11-29_plan-stufe1.html`.
Daniel 29.11.2026 20:49: "Ja, Stufe 1". Stage 1 = the AI writes its whole plan before tick 1, the run plays it, the score comes back.

## Fixed by Daniel (wording in the sheets of 29.11.)
- Map "SAI Gruen 10 Farmen", castle builder, start popularity 100, 40 wood, 150 gold, 20 apples.
- Score: `finalFoodProduced` of player 1 (0x01A2722C + 4). End: two year changes (19,200 ticks, measured 20:29).
- Up to 10 apple farms; demolish allowed with real rules; wood may be bought with apple gold (20:39-20:43).
- The harness sells every apple above 100 (Daniel 19:37), not the AI.
- Tempo is ours; the AI decides only while the game is held.

## Measured in the original today (20:50-20:56)
- Building demolish = command 29 `ClickDestroyBuilding` [buildingID, percent, uid] (befehlstabelle.txt:30). Command 41 only erases
  wall tiles (spiel_055.txt:989). The percent is chosen by the SENDER: the human delete tool sends 50
  (`MenuItemActionHandler_BuildMenu_DeleteAction` 0x004387D0, rest_021.txt:926); a short undo window after placing sends 100
  (`confirmAndQueueDestructionCommand` 0x005118C0, spiel_068.txt:953), only outside skirmish/Siege That, only at full health and
  empty storage (spiel_068.txt:860). The window length was not found in the decompile.
- Buy = command 38 [0, ware]: +5 goods for `getBatchBuyPrice` gold (`ProcessBuyOrSell` 0x00465E60). The function does NOT check that
  a market stands; only the UI does.

## Steps (each with a measurement and a negative run)
0. Restart cycle: result -> `menue` -> `castle_builder_start(7)` -> held at tick 0. Measure wall time of 3 cycles.
   Negative: a start that is not held raises `Fehler` (already in shc.castle_builder_start).
1. Repeatability: the 20:29 fixed plan twice. Compare finalFoodProduced and every tree's rng1. Needs Daniel's Ja (2 runs).
2. Plan runner `food_plan_run.py`: plan JSON = list of actions {tick, build|demolish|buy_wood}. Holds at min(next month, next
   action) with the game's tick pause; a guard checks every action: only farm 72/granary 80/market 77/hovel, at most 10 farms
   standing, demolish percent fixed 50 via command 29, buy only with a standing market, never other goods. Records per month:
   food_produced, apples, gold, wood, people, tree list (reife, plantage). Unit tests with a fake channel: guard refuses an
   11th farm, percent 100, a buy without market; holds come in tick order. Negative run for each.
3. Learner `food_plan_learner.py`: cross-entropy search over plan parameters (per farm slot: used, x, y, build tick, demolish
   tick or none; granary x/y; hovel yes/no). Population 16, elite 4 (own choice, not measured - change after step 0/1).
   Journal after every run, resumes after a break (ADR-073). Unit test on a toy score: converges; resume reads the journal.
4. First learning session: generations x 16 runs - only with Daniel's Ja and the numbers from step 0.

## Not touched
logik.lua, the Kern, macro/wirtschaft.py and ertragsplaner.py (the AI does not get their seasoning rule).

## Risks
- Same plan, different score (game RNG at load) -> each plan needs several runs; step 1 decides.
- Throughput: 37.5 s per run measured at 20:29 plus the unmeasured restart; far from "millions of runs".
- Failed placements waste a run -> the runner reads back every building and journals refusals.

## Daniel's strategy (29.11.2026 22:09), original wording
"Gut unabhängit was rauskommt, wir wissen jetzt iwr können nachklicken (ob das was bringt wissen wir noch nicht)- wir wissen aber wleche strategie am bestne ist- möglichst früh möglichst die hälfte platzieren auf einmal danach mit besten abstand die andere hälfte- Dann sollte die erste hälfte den minimal abstand zum kornspeicher haben und die nächste hälfte "außenrum" sein, damit man nicht außversthen arbeiter hätte die dawzsichenläuft und den bau blockierne könnte. Dann selbst wenn dem so wäre müsste man wieder nachklicken und nachweislich gebaut werden."

Status of each part (measured / not yet measured):
- Half at once, then the other half at the best offset: measured - checkerboard 411 (21:50); rows staggered 411 (21:41), whole rows 402.
- First half nearest the granary, second half around the outside: NOT measured cleanly. In the staggered row plan the near row
  started first, but both rows overlapped in time; in the checkerboard two of the late farms (7, 9) lay next to the granary.
  Rationale: a farmer walking from an outer farm to the granary entry (192,340) then never crosses a later build spot.
- Retry until the farm provably stands: built (food_speed_run retry=1, check one tick after each build, journal refused /
  placed_after_retry); measured 387 for plan 3 with two blocked farms (14 and 135 attempts, 22:03-22:06).
