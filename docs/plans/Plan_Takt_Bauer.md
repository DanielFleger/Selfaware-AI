# Plan: per-tick builder in the Kern (#367, food scenario)

Working file (Grundgesetz P3.8); the sheet for Daniel is `Documents/DD-Berichte/SAI/SAI_2026-11-30_plan-takt-bauer.html`.

## Daniel's words (original)
- 30.11.2026 ~18:04 on my sentence "Dort kann die KI in jedem Takt Holz, Gold und die Zuzugs-Uhr lesen und sofort bauen, ohne das
  Spiel anzuhalten. Das ist noch nicht gebaut.": "das hört sich geil an bitte so bauen danke. Ja plan vorzeigen"
- 30.11.2026 ~17:59: "das müsste ja rein logisch jeder takt sein weil ich sonst nichts gesagt habe"
- 30.11.2026 ~17:5x (huts): "wäre es nicht sinnvoller zu schauen wann man das nötige geld hat holz zu kaufen bzw. ob man das holz
  noch zur verfügung hat und dann schonmal das haus zu bauen sodass sofort wenn der bauer spawned er in diesem momentan zum farmer
  werden kann framegenau?" and "Würde dieses skript dann eifnach nur eine zusatzfarm bestellen wenn die anzahl der farmen die der
  wohnplätze übersteigt? ... du machst gerade unnötige abhängikeiten"
- 30.11.2026 17:40 (selling): "so viel äpfel [verkaufen] dass deine beliebheit bei 100 bliebt"

## Open question to Daniel (asked before building, P1.10)
My sentence named logik.lua. Read today: the Rust Kern (B-145) also runs every tick, after the game's own tick (Plan_Kern.md row 1),
already reads every player's stock every tick (leitung.rs: 9 players x 25 goods) and can queue any game command
(haende.rs `befehl_absetzen`, same path as logik.lua `befehlAbsetzen`). Daniel 20.10.2026 decided "absolute Kontrolle in jedem
Tick" for the Kern. Recommendation: build it in the Kern. Lua would be a second per-tick decision path next to it (P4.1).

## What it does (each new tick, player 1, only when a build plan file is present)
1. Read: wood, gold, apples (stock), popularity, people, housing room, `campgroundVclock` (building record +72,
   struktur_Building.txt:55) of the own campground.
2. Next entry of the plan (order fixed before tick 1 by the plan search): stands -> next. Sent last tick and not standing ->
   send again (whitelist "nachklicken").
3. Wood short and gold enough -> buy wood (command 38 [0, 2]) in batches; price read from the game's price array
   (0x0117CFD4, read 29.11.), not a constant. The build is sent on the following tick, when the wood shows in the stock.
4. Huts are plan entries like farms (decoupled, Daniel ~17:5x): built in the first tick their wood (own or bought) is there.
5. Selling (Daniel 17:40): keep what the people eat until the week change after next, sell the rest. Source: popularity is
   computed only at a week change (`updatePopularity` 0x0045B830, Wissensstand 13z), one week = 200 ticks (measured, Wissensstand
   line 2800), eating = people x 3 per tick, one apple per 15000 (Wissensstand 13ac). Derived, not measured: that food must still be
   in stock at the week change. Check: the Kern logs every week change with popularity; below 10000 = rule wrong.
6. Journal `ucp/villagestudio/kern_bauen.txt`: every send, stand, refusal, buy, sale, every peasant arrival (vclock wraps), every
   tick the clock stood at 4000 without room (a peasant waiting for a house), idle peasants per tick (people - workers).
7. Building costs: read from the game's cost table (address still to find in the decompile; if not found: one measuring run).

## Files, in order (each with a measurement and a negative run)
1. `crates/samurai-kern/src/bauen.rs` (new): pure decision `entscheide(lage, plan) -> Vec<Befehl>`, offline unit tests:
   build when wood is there (negative: wood and gold short -> nothing); buy the right number of batches (negative: gold short ->
   no buy); resend a refused build (negative: standing -> no resend); hut without any farm pending is built; sale keeps the reserve
   (negative: reserve above stock -> no sale); guard refuses any building type other than farm 72 / granary 80 / market 77 / hovel 54.
2. Glue in `lib.rs`: read the plan file `ucp/villagestudio/kern_bauplan.txt` at each new epoch; no file -> builder off, Kern as
   before (GG 185). `haende.rs`: `befehl_absetzen` usable from bauen.rs. VERSION 182. Build the DLL, hot swap by new name (S0).
   Negative: without the file the journal stays empty and nothing is built.
3. `food_speed_run.py` mode `kern=1`: write the plan file, start, no holds during the run except the end tick (two years), read
   finalFoodProduced and the Kern journal, move the plan file away after the run (the way back). Unit test on the file writer.
4. `configs/nahrung_vorgaben.json`: "huetten" with Daniel's ~17:5x words (farmzahl_frei), new "lesetakt" = every tick (Daniel
   ~17:59), "verkauf" reserve horizon as derived above.
5. `food_economy.py`: decisions every tick like the Kern (buy, build, sell), so the expectation fits the run.
6. Expectation for plan20/plan40 with hut entries -> shown to Daniel -> run only after his Ja.

## Not touched
logik.lua, the Kern's unit modules (haende Buch, gruppe, beschuss ...), the plan search, the 10-farm runs.

## Risks
- The Kern only commands with the sender rebuild of logik.lua (B-94) active: check "ABSENDER beim Laden" in ucp3.log first.
- Which building is the own campground (type id) is not read yet: read from struktur/Lagebild before step 2.
- Build and buy in the same tick: queue order not measured -> buy first, build next tick (costs one tick per buy).
- This moves part of "stage 2" (deciding during the run) into stage 1: the plan (what, where, order) stays fixed before tick 1;
  only the tick of each build is decided live. The 29.11. 20:57 sheet said "the AI decides only once, before the start".

## Built 30.11.2026 18:11-18:2x (Daniel 18:11 "Ja, in den Kern") - deviations from the plan above
- Pre-checks measured: sender rebuild active (ucp3.log 17:32 "ABSENDER beim Laden: eingebaut"); campground = BuildingType 55; cost
  table found and read in the running game (hovel 5/0, granary 5/0, market 0/0, apple farm 3 wood/15 gold); price array layout =
  (buy, sell) i32 pairs per ware (wood 15/5, apples 40/15).
- The Kern looks for the plan file once per tick (not only at a new epoch) and renames it on loading, so one file serves one game.
- New column "ab" (not before tick) so the plan search can keep time gaps (Daniel's "half at once, the rest later").
- Entries with ab 0 are sent by the run script while the game is held at tick 0 (measured 29.11.: builds at tick 0 cost no wood); the
  Kern checks them on its first tick and sends them again if refused.
- Order rule (my choice, not Daniel's): the first entry that cannot be paid stops the walk; every wait is in the journal.
- Model: food_economy.economy_takt / simulate_takt decide every tick like bauen.rs; takt_erwartung.py places each hut greedily (tick 0
  or a place in the order) for the most expected food (Daniel 29.11.: "nimm einfach die die am meisten erwartbaren äpfel geben").
- Tests: bauen.rs 15 + 5 negative runs (data/research/stufe1_messung_20261129/takt_bauer/gegenprobe_bauen_rs.txt); Kern all 238 green;
  test_food_speed_run 18 (KIND table tied to bauen.rs ERLAUBT, negative run red); test_food_economy_takt 5 + 3 negative runs.
- Kern 182 copied as samurai_kern_182.dll into the Team-Liga module folder (sha256 e1e5eea45c94...), not loaded yet.

## Run lauf40 (30.11.2026 18:30-18:32, Daniel 18:29 "Gut los gehts") - plan40_takt, Kern 182
- finalFoodProduced 1284 in exactly two years (previous best 40 farms: 768 with month holds). Model 1362 (1353 with farm 26 as late as
  in the run); expectation written before: ~870 (scaled by the old model's ratio - that scaling was wrong: the new model is ~5 % high).
- Expectations met: wood 40 at tick 800 (tick-0 huts cost no wood), popularity 10000 in every month line, 0 errors, 46/46 entries stood.
- 6412 refusals, all entry 26 (farm 217,312), refused 4097..10508 - cause not measured; Kern 183 logs the units on the footprint.
- Campground clock +72 counts 0..49 and drops at every arrival (every 200 ticks), stays 50 when full (from 8800) - not 2000..4000;
  Kern 183 uses 50.
