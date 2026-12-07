# Plan: SHC wiki - popularity and every setting (SAI, 06.12.2026)

## Request (Daniel's wording)

- 20:34: "Hast du auch schon alles verstellbare? ALso alles Steuern, alles Nahrung Komplette alles was positiven oder negative
  Beliebtheit gibt? Das brauchen wir auch für das Spiel. Wir brauchen auch alle regeln dahinter wie schnell fällt etwas in welchen
  intervallen wie wir es berechnet wie schnell wie viel es fällt/steigt etc."
- 20:35: "ja plannen und natürlich auch noch alles offene bei einheitne machen danke"

## Measured before (20:34)

Page docs/research/Worker_Knowledge.html: "Angstfaktor" 74x (fear factor part exists, fear_factor.json), "Steuer" 3x, "Ration" 3x,
"Religion" 6x - no part on settings or the popularity calculation. Liga file liga_ai.json has sections taxation, food, beer,
religion, population, fear_factor. Known facts: Wissensregister L21 (updateTaxing 0x0045bf50: tax per call = level x heads, paid at
each month change, no popularity condition), G13 (popularity 0 -> population falls to 4).

## Goal

New part "4. Popularity and settings" on the page: every setting the player can change (tax levels, rations, food kinds eaten,
ale coverage, religion, fear factor, bribes / gifts) with its popularity effect per level, base game and Liga; the calculation
behind it: in which function and how often the game recomputes popularity, how it moves toward the target (how fast it rises /
falls per interval), how population growth and leaving follow from it, and the month / tick intervals - each value with code lines.

## Order (each step: read code, write box, build, German check, browser, checker, commit, sheet)

P1 Find the functions: popularity target and its parts (search the export for popularity / happiness / taxation / ration / ale /
   religion), the per-tick or per-month update, population change. Write a map (function, what it computes, how often).
P2 Taxes: levels, gold per head, popularity per level, interval (updateTaxing), Liga taxation.
P3 Food: rations (none / half / normal / extra / double), food kinds count bonus, consumption rate, empty granary; Liga food.
P4 Ale: coverage by inns, popularity steps, consumption; Liga beer.
P5 Religion: church coverage, priests blessing, popularity steps; Liga religion.
P6 Fear factor: link the existing part, add the popularity side if missing.
P7 The total: how the parts add up, how fast the shown popularity follows the target, population growth / leaving, limits.
P8 Checker over part 4, close-out report.

## Units, still open (Plan_SHC_Wiki_Einheiten.md stage H) - done before or alongside

Running sheet 0x81, aim / fire via goto (archer, crossbowman), most deaths (iVar = iVar + base; goto), pikeman decimal bases,
DEATH_02 opposite facing, knight rider while walking and two rider variants; then batch 3 (8 Arabian units) and batch 4 (siege
engines, lord, monk, tunneler, laddermen, engineer). Done 06.12.2026 21:34 (commits up to 2be83414), checker for batch 3+4 running.

## Groundwork measured 06.12.2026 21:4x (for P1, before the go)

Function names searched in the export (name contains popular / tax / ration / ale / inn / relig / fear / population / food):
- central: updatePopularity 0045b830 (402 lines); display with its parts: RenderStatusMenu_Popularity 0043e6c0 (537 lines);
  SomePopularityRelatedComputation 0043e540; initPopularityAndRecruitableDefaults 0045ad10; displayPopularityAndGoldPopups 0040a060
- taxes: updateTaxing 0045bf50, calculateTaxIncomeForPlayer 00459080, calculateTaxBribeExpenseForPlayer 00459140, ChangeTaxes 00465800
- food: processFoodConsumption 00458ad0, updateFoodTypesInStockForAllPlayers 00458a70, applyFoodLossPercentageToPlayer 0041c240,
  ChangeRations 00465890
- ale: updateAleRate 00458d50, computeAleCoverage 00458e20, UpdateInn 004156f0
- fear factor: recomputeAllFearFactors 0040b260, updateFearFactorProductivity 00458ec0, SomeFearFactorComputation 0043e5a0
- population: computePopulationStatistics 0045af30; AI: aiUpdateTaxesAndRations 004caea0
Team-Liga: code_abgleich.json (lauf_s_20261103) lists updatePopularity with 66 of 471 instructions changed, RenderStatusMenu_Popularity
67 of 860, calculateTaxIncomeForPlayer 7, updateFearFactorProductivity 10, recomputeAllFearFactors 2, updateTaxing 1. The rules come
from the rebalancer module (rebalancer-1.1.3.zip config_schema.json keys: taxation, food, ration_bonuses, food_value, beer,
flagons_per_beer, religion, fear_factor, population, popularity_table, popularity_per_good_level / _bad_level,
population_gathering_rate_array / _map, reset_popularity_threshold / _value, minimum_population); values in liga_ai.json.
So every part gets two columns: base game (export) and Team-Liga (rebalancer code in init.lua / addresses.lua + liga_ai.json values,
only what ucp3.log shows loaded).

## P1 result: updatePopularity 0045b830, base game (read 06.12.2026 21:4x, export lines; Liga differs in 66 of 471 instructions)

- When: once per game week (GS.mapAndTime.weekChanged != 0, line 24), recomputeReligionBonuses first (line 25), players 1-8 with a
  keep and a campground (lines 26-29, 397-398). Siege-That builder mode: fixed value (lines 30-34).
- Unit: hundredths (10000 = 100 shown); clamped to 0..10000 after the sum (lines 357-362).
- Reset: population < 4 and popularity < 5000 -> popularity = 7500 (lines 36-40).
- Rule: NOT a target the shown value follows - each week popularity += sum of the parts below (lines 97, 123, 175, 189, 220, 243,
  262, 282-353); each part is also stored (popularityChangeBasedOnFood / Crowding / Tax / Fair / Religion, ...AleBased,
  ...FearFactorBased).
- Food (lines 48-98): population 0 -> +200; no food in stock -> -200 (and weeksWithoutFood + 1); else rations 0 none -200, 1 half
  -100, 2 normal 0, 3 extra +100, 4 double +200; plus kinds eaten 2 -> +25, 3 -> +50, 4 -> +75 (lines 86-95).
- Crowding (lines 103-124): crowding < 101 -> 0, < 121 -> -50, < 141 -> -100, < 161 -> -150, < 181 -> -200, else -250.
- Taxes (lines 129-177): setting < 3 and gold < 1 -> +25; setting 0 +175, 1 +125, 2 +75, 3 +25, 4 -50, 5 -100, 6 -150, 7 -200,
  8 -300, 9 -400, 10 -500, 11 -600.
- Fair (lines 187-190): carnival units present -> +400.
- Religion (lines 195-223): blessed people < 25 % -> 0, < 50 -> +50, < 75 -> +100, < 95 -> +150, else +200; church +25, cathedral
  +50; never below 0.
- Ale (lines 228-244): computeAleCoverage < 25 % -> 0, < 50 -> +50, < 75 -> +100, < 100 -> +150, else +200.
- Fear factor (lines 249-265): fearFactorLevel * 25.
- Timed effects (lines 269-354): someCount48 countdown with a falling penalty -150 / -125 / -100 / -75 / -50 / -25 / 0 by
  someCount60; someCount49 -75, someCount50 -125, someCount51 -50, someCount52 +200, someCount53 +50 per week while their counter
  runs - which events set them: not read yet (P1 follow-up: find the writers).
- Largest negative part -> someCount40 (codes: 1 food, 2 crowding, 4 tax, 5 fair, 6 religion, 7 ale, 8 fear; lines 99-268, 356).
- Speech "popularity falling / rising" when it moved 500 past the last announced value, population > 3 (lines 363-393).
- Calendar: processSingleTimeTick 0045ca20 lines 123-125 - gameTicksLoadBalancer 0..199, a week starts at 0 (line 138 ->
  updateDateAndTime 00456670 lines 30-33): 1 week = 200 game ticks; 4 weeks = 1 month (lines 34-38), 12 months = 1 year (39-43);
  a day = 50 ticks (lines 13-24). So popularity moves every 200 ticks.
- Weekly order (processSingleTimeTick 0045ca20 lines 139-150): updateCrowding, updateTrader, updateTaxing, updateAleRate,
  recomputeAllFearFactors, updateFearFactorProductivity, then updatePopularity.
- Arrivals and leaving (same function, lines 151-215, EVERY tick, not weekly): per player a clock 0..4000 moves by an increment
  from DAT_TroopDefinedData.DAT_PeasantSpawnClockIncrement... indexed by popularity / 500 (single player: table for population
  < 101 and one for more; skirmish: one table; lines 157-173); increment 0 -> clock 2000. Clock reaches 4000 and population below
  the housing limit and fewer than 24 at the campfire -> a peasant spawns, clock 2000 (lines 206-212). Clock at 0 and more than 4
  peasants + workers -> one leaves (despawnPeasantOrWorker), clock 2000 (lines 190-203).
  Table values, read from the base exe 06.12.2026 21:4x (DAT_TroopDefinedData 00ab8e14, field offsets from types.json), index =
  popularity / 500 (0..20):
  skirmish (+0xb4): -8 -6 -5 -4 -3 -3 -2 -2 -1 -1 | 10 12 14 16 20 24 28 32 36 40 40
  single player, population < 101 (+0x4): -20 -15 -12 -10 -9 -8 -7 -6 -5 -5 | 5 5 6 6 7 7 8 8 9 9 10
  single player, population > 100 (+0x5c): -20 -15 -12 -10 -9 -8 -7 -6 -5 -5 | 5 6 7 8 10 12 14 16 18 20 20
  So in skirmish from the reset value 2000: at 50-54 % a peasant every 200 ticks, at 95-100 % every 50; below 50 % one leaves
  after 2000 / |increment| ticks (0-4 %: 250, 45-49 %: 2000). Team-Liga: the rebalancer key population_gathering_rate_array /
  _map probably replaces these tables - P7 reads liga_ai.json and the rebalancer code.
- Team-Liga raw values, read 06.12.2026 21:4x from ucp/plugins/Mod-KI-Team-Liga-2.0.2/resources/balance/liga_ai.json (how the
  rebalancer applies them - index meaning, thresholds x multipliers - is read in P2-P5, not assumed):
  taxation.popularity 225 125 25 -25 -75 -125 -200 -275 -375 -500 -750 -1000; taxation.gold 1.50 0.50 0.00 0.25 0.50 0.70 1.00
  1.30 1.65 2.00 2.75 4.00 | food.ration_bonuses -250 -125 125 250, variety_bonuses 25 75 125 | beer.thresholds 20 40 80 100,
  multipliers 3 2 2 1, flagons_per_beer 120, flagon_cap 400 | religion.thresholds 20 56 61 92, multipliers 2 2 3 4, church_bonus
  30, cathedral_bonus 45 | fear_factor.popularity_table -175 -125 -75 -50 -25 0 50 100 125 150 175 (levels -5..+5), productivity
  180 .. 60, combat_bonus 80 .. 140, coverage 4, resting_factor 2 | population.gathering_rate_skirmish -40 -20 -10 -8 -6 -5 -4 -3
  -2 -1 | 5 8 12 16 20 24 28 32 36 40 40.
  Loaded? ucp3.log of the last Liga start (30.11.2026 20:10): "loading extension: rebalancer version: 1.1.3" (line 1123),
  "enabling extension" (line 1180), balance file liga_ai.json (ucp-config section, line 674); but "Beer flagon cap editing is only
  available for SHC Extreme!" (line 1181) - flagon_cap 400 does NOT apply in the Liga game.
- Timed effects come from scenario events: processSingleplayerEvents 004c31a0 (and the editor's event dialog 004c1770) set
  someCount48 = 24 weeks (case 0xb, line 1158), 49 = 12 (case 0x11, 1405), 50 = 16 (case 0x12, 1466), 52 = 12 (case 0x15, 1684),
  53 = 48 (case 0x16, 1700), 51 = 8 (case 0x1e, 1862) - event names: not read yet.

## P1 result, part 2 (read 06.12.2026 22:1x): names, display, how the Liga's rebalancer applies its values

- Event names (cr.tex group 201 = TEXT_ACTION, German from the Liga install): case 0xb entry 2 plague, 0x11 entry 8 lions,
  0x12 entry 9 bandits, 0x15 entry 12 marriage, 0x16 entry 13 jester (German "Barde"), 0x1e fire without wells (general_warning16).
  Plague and lions also cut a popularity above 60 to 60 + half the rest at once (lines 1160-1161, 1407-1408).
- Report names (RenderStatusMenu_Popularity 0043e6c0, cr.tex group 14 = TEXT_REPORTS entries 1, 5, 6, 7, 9, 10, 11, 12; group 199
  = TEXT_SCENARIO 0x8b, 0x91, 0x92, 0x95, 0x96, 0xb3): Beliebtheit, Nahrung, Steuern, Ueberfuellung, Jahrmaerkte, Religion,
  Bierausschank, Angstfaktor; Pest, Loewenangriff, Banditen, Vermaehlung, Barde (German install texts).
- Display: TransformAndRenderPercentage 00433c20 line 16 shows (value * 4) / 100 - the weekly hundredths as whole points per
  month (4 weeks). The report recomputes each part itself (e.g. food lines 123-165), the rebalancer patches those copies too.
- rebalancer-1.1.3 init.lua (extracted to the scratchpad, read lines 917-1039, 1040-1377, 1379-1455; templates.lua 1-51):
  taxation.gold -> 12 values * 100 into an allocated table (line 1386), the level whose gold is 0 becomes the neutral level
  (lines 1387-1395: Liga 0.00 at index 3 -> level 2, base level 3); taxation.popularity -> table per level read at three places
  (keep menu, report, actual effect, lines 1396-1440): Liga level 0..11 = 225 125 25 -25 -75 -125 -200 -275 -375 -500 -750 -1000;
  below the neutral level without gold the neutral value applies. food.ration_bonuses [none/no food, half, extra, double] (lines
  1245-1262; AOB food_addr_1 offsets 1/70, 61, 44, 31): Liga -250, -125, 0 (normal unchanged), +125, +250; variety_bonuses 2/3/4
  kinds = 25 / 75 / 125. beer and religion with multipliers: templates.discrete_scaling_code - points = piecewise linear over the
  coverage % (below t1: x*m1, then + (x - t_i)*m_(i+1)), capped at t4, then rounded down to a multiple of 25 (x * 0x147AE148
  >> 32 >> 1 * 25). Liga beer t 20/40/80/100 m 3/2/2/1 -> 100 % = 200; religion t 20/56/61/92 m 2/2/3/4 -> from 92 % 251 -> 250;
  church_bonus 30, cathedral_bonus 45 (base 25, 50). fear_factor.popularity_table: index = level + 5 (lines 1292-1317), Liga
  -175 -125 -75 -50 -25 0 50 100 125 150 175. population.gathering_rate_skirmish -> the skirmish clock table (AOB = the base
  values -8 -6 -5 ... found at DAT_TroopDefinedData + 0xb4, line 931); the Liga sets no other population key (liga_ai.json).

## P1 box on the page (06.12.2026 22:19, commit fcc54495)

New part "4. Popularity: how the game computes it" (tools/research/popularity_section.py from data/research/shc_wiki/
popularity_rules.json + liga_ai.json, the Liga values computed the rebalancer's way): when and in which order, the weekly sum,
limits, reset, the report's per-month display; table of every part (game names from cr.tex 14 / 199 / 201) base vs Team-Liga;
ale and religion by coverage; the six timed events; peasants coming and going with the base, Liga and campaign tables. The
parts after it moved up one number (5 open points, 6 full reports, 7 formulas). German check: game texts from cr.tex now carry
class 'de gt' (game_text in worker_knowledge_sheet.py) and are skipped by the own-word check - negative run: an own "Loewe" in
our text still stops the build. Browser: section s109 renders in German, 4 tables.

## P2 taxes on the page (06.12.2026 22:23)

Box "4. Taxes: levels, gold and popularity" (popularity_rules.json 'taxes', popularity_section.tax_html): updateTaxing @ 0045bf50
runs weekly (processSingleTimeTick line 145): level < 3 bribe ((5 - level) x population) / 2 (00459140 line 11, 0 without gold),
level > 3 tax ((level - 1) x population) / 2 (00459080 line 14); at the month change both sums / 10, gold never below 0 (lines
28-46) - per month (level - 1) x population x 0.2. Population = PlayerData.currentPopulation (offset 8576, all people). Skirmish
advantage x 1.5 / 2.5 / 1.2 on the tax (lines 16-41). Names cr.tex 19 entry level + 7 (RenderBuildingMenu_Keep lines 98, 125).
Liga: rebalancer lines 476-526 - tax gold100 x population / 5 / 8 per week, bribe / 5 / 4 / 2 (the 'divby10' divides by 5), so
taxation.gold = gold per person per month; neutral level 2 in the Liga, slider text unchanged. Table for 100 people, exact integer
steps (e.g. 1.65 -> 164). Checked: math.floor(1.65 * 100) = 165 in Python - my first note blaming floating point was wrong and
is removed.

## P3 food on the page (06.12.2026 22:52)

Box "4. Food: rations, eating, empty stores" (popularity_rules.json 'food', popularity_section.food_html): processFoodConsumption
@ 00458ad0 runs every tick (processGameTick @ 0045cd10 line 138). foodClockSpeed = currentPopulation x 3 (AI outside the campaign
x 180 / 100), rations none 0 / half / 2 / full / extra x 3 / 2 / double x 2 (lines 32-52); foodClock + speed, above 15000 one
unit eaten (processResourceLoss), clock 0, kinds eaten = kinds in stock (lines 97-100, 126-127), kind rotates bread, cheese,
meat, apples (lines 101-124); empty: nothing eaten, kinds 0 (lines 28-30); months of supply (15000 / speed) x totalFood / 800
(line 54), month warnings food_warning2/3/4 (lines 57-96). Field names from types.json PlayerData (rationsSetting at 8588 =
piVar4[0x37]). Ration names cr.tex 23 (RenderBuildingMenu_Granary lines 151-169: 3 -> 12, 4 -> 6, else + 3). Liga: no
food_value -> 15000 stays. 100 people, full rations: one unit every 51 ticks (computed, not measured in the game).

## P4 ale on the page (06.12.2026 22:54)

Box "4. Ale: inns, coverage, flagons" (popularity_rules.json 'ale', popularity_section.ale_html): coverage = working inns x 3000 /
population, max 100 (computeAleCoverage @ 00458e20 lines 11-18); working = flagons and an innkeeper (UpdateInn @ 004156f0 lines
143-147; the reset of workingInnsCount: not found by name - open); every tick (updateBuildings @ 00422e20 line 112) an inn with
an innkeeper counts up and drops one flagon at aleRate 36 (UpdateInn lines 130-142, updateAleRate @ 00458d50 sets 36 weekly);
one ale = 160 flagons (UpdateInnkeeper @ 00540ec0 line 130), Liga flagons_per_beer 120. Computed: one ale lasts 5760 ticks = 7.2
months (Liga 4320 = 5.4). Table by population: inns for 100 %, coverage with 1 inn, popularity base vs Liga.

## P5 religion on the page (06.12.2026 23:04)

Box "4. Religion: blessing, churches": every tick each blessable unit counts blessed (blessedAmount > 0, - 1) or unblessed
(updateUnits @ 00579300 lines 80-95); blessed % = blessed x 100 / (blessed + unblessed) (computePopulationStatistics @ 0045af30
lines 40-52, PlayerData 8760 / 8764 / 8768); a priest blesses for 8000 ticks (UpdatePriest @ 00566750 line 246), picks own people
under 4000 within distance < 41 (selectNewBlessingTarget @ 005346d0 lines 24-40); weekly church / cathedral count
(recomputeReligionBonuses @ 00458f70). Liga values written from liga_ai.json at build time.

## P6 fear factor on the page (06.12.2026 23:05)

Box "4. Fear factor: levels and what they change" (popularity_section.fear_html) renders fear_factor.json (read 03.12.2026: rules,
levels -5..+5 popularity / work / combat, divisor) with the Liga tables from liga_ai.json - nothing typed again; checked against
updateFearFactorProductivity @ 00458ec0 lines 13-45 (level < -4 150 ... 0 100, -1 110, 5 50).

## P7 the sum on the page (06.12.2026 23:06)

Box "4. The sum: calculator" (popularity_section.calc_html): inputs tax, rations, kinds, no food, ale %, blessed %, church,
cathedral, fear level, crowding value, fair, popularity now; base game or Team-Liga; output the parts, the weekly sum (and the
report's per-month value), weeks to 100 / 0, the peasant clock step at today's popularity (skirmish table). All numbers from
popularity_rules.json / fear_factor.json / liga_ai.json at build time; the Liga slope for ale and religion in JS like scaled().
Tried in the browser: Liga default -25 / week, 200 weeks to 0, clock +5 = a peasant every 400 ticks; base default +25, 200 weeks,
+10 = 200 ticks; base maximum +1450 = +58 per month, 4 weeks from 50 to 100 - all equal to the hand calculation. Open: the
crowding value itself (updateCrowding) is not read yet. (Closed in the checker fix 42c0696e, 06.12.2026 23:22: updateCrowding
@ 00458e60 lines 15-29, weekly, on the page - noticed stale 07.12.2026.)

## Checker over part 4 and the Balance switch (06.12.2026 23:52)

Checker (report C:/Users/danie/Documents/DD-Berichte/SAI/pruefer_2026-12-06_teil4_beliebtheit.md): 3 red, 8 yellow, 5 grey - fixed
in 42c0696e except the open points (lobby start popularity, mothers / children from 50 %, maypole, AI hovels under 50 %, the Liga's
skirmish-advantage check at an Extreme address, the clock special case at 4000). Daniel 23:51 "Ja, an den Schalter": the Team-Liga
columns of the 7 tables follow the page's Balance switch (SWITCH_PAIRS / SWITCH_JS in popularity_section.py; with Base game
they show the base value), the calculator's rule set follows too - tried in the browser (tax row -150 / +225 vs -100 / +175).

## Open points of part 4 (Daniel 07.12.2026 18:10 "Ja, Teil 4 weiter")

Wording "Soll ich mit den 7 offenen Punkten aus Teil 4 weitermachen?" - the 7 from the checker report of 06.12. (GELB 6, GELB 10,
GRAU 14, "not checked: fear factor columns"), plus an 8th found while reading the raw report ("not checked: currentPopulation").
Each: read the code myself (the checker's lines are a hint), data into popularity_rules.json, text in popularity_section.py,
build, German check, browser, commit. Not touched: other parts, the calculator's logic (only where a point changes a value),
the units part (the raw report's "same pictures" note goes into the report as found, not done).

| # | Point | Where on the page | Measure |
|---|---|---|---|
| O1 | start popularity in the skirmish lobby | box 4. Popularity, new "start value" sentence | commitSkirmishSettings @ 00486c40 ~line 111, initMultiplayerLobbyState |
| O2 | mothers / children only from 50 % | box 4. Popularity, new table "what reads the popularity" | spawnMotherOrChild @ 00458280 ~75, UpdateChild @ 005477c0 ~70 |
| O3 | maypole | same table | UpdateGoodBuildingMaypole @ 00418740 ~26 |
| O4 | AI builds no hovels under 50 % | same table | shouldNotBeBuildingHovel @ 004cb5b0 |
| O5 | Liga: what lies at 0x02354DF0 | box 4. Taxes, the open question | PE sections of the Liga exe, code_abgleich, rebalancer init.lua 504-511 |
| O6 | peasant clock stays at 4000 when housing is full | box 4. Popularity, clock paragraph | the clock function's lines ~200-210 |
| O7 | fear factor: work, combat, divisor columns | box 4. Fear factor | fear_factor.json vs. recomputeAllFearFactors, updateFearFactorProductivity, ComputeDamageFearFactorBonus |
| O8 | currentPopulation: which groups line 28 subtracts | box 4. Taxes (population field) | computePopulationStatistics line 28 |

Negative run: the page build check (de_missing = [], each new sentence present) is chained to the commit and run once on the
old page. Risk: a checker line number off by a few - read the function, never copy the number.

Results (07.12.2026 18:1x-18:2x, all read in the engine-knowledge export; Liga from code_abgleich lauf_s 03.11.2026 + rebalancer):
- O1 start value: resetVariousCountsAndStatisticsAndStartGoodsAndResources @ 00455e10 lines 29-31 popularity = startingPopularity
  x 10 (offset 96 via types.json; same loop: vclock 2000 line 27, taxesSetting 3 line 33, rationsSetting 2 line 34); skirmish
  startingPopularity = lobby x 10 (LaunchSkirmishGame 631-632); lobby 100 (setupSkirmishLobby 145, initMultiplayerLobbyState
  138), slider 0-100 (AdvancedGameOptions 85-89), tech-level button -> 80 (AdvancedGameOptions 134-139 -> SetupSkirmish... 36;
  it is called nowhere else); maps: loadMap 143. Liga: only taxesSetting 3 -> 2.
- O2 children: spawnMotherOrChild @ 00458280 - mothers without condition (52-64), child at popularity / 100 > 49 (76; offset
  check 468 - 400 + 28 = 96), budget 75 (43), skirmish single player enemy troop value < 41 / < 101 (30-40, export comment);
  called once per 200 ticks (processSingleTimeTick 43 at step 0x50, cycle 123-125) - each house counts down 1-3 of these
  weeks (corrected after the checker: not one child per week). UpdateChild @ 005477c0: < 50 -> state
  US_AIM_WEAPONUnk (70-72), that branch walks to the house entry (990-1006); 75 limit (42).
- O3 maypole: UpdateGoodBuildingMaypole @ 00418740 22-23 (animation only at fear level > 0), 26-51 (dance + FX_MAYPOLE every
  8th run at popularity >= 5000 + rng 0-255, else table field168) - already in fear_factor.json buildings.Maypole.
- O4 AI hovels: shouldNotBeBuildingHovel @ 004cb5b0 13-24 (cap <= 12 -> build; else only if full, waiting < 5, 8-day average of waiting < 5 (not 'growth', checker) and
  popularity >= 5000). Liga: 6 changed instructions (004cb5cc jump into module code, 004cb5e1 5 -> 8, 004cb5ee-f6).
- O5 Liga 0x02354DF0: in Stronghold Crusader.exe .data (VA 005b6000-02429240, raw part ends 00b96000 -> no start value) =
  EntityState.entityArray[82] + 0x8c (field58_0x8c; array at 0x02350314, 232 bytes, symbols.json/types.json). Base game check
  calculateTaxIncomeForPlayer @ 00459080 line 16 currentGameMode != GM_SOLITARY (0, types.json GameMode). Runtime value: not
  measured (would need a running Liga game - not started).
- O6 clock: processSingleTimeTick 177-184 clamp, 206 arrive only if population < cap and < 24 waiting, else it stays 4000;
  191 leave only if > 4 peasants + workers, else it stays 0; no table step is 0 (popularity_rules.json arrivals).
- O7 fear factor: divisor 0040b260 line 104 (floor + 1; the export comment "ceiling" is wrong), level 105-123, work 00458ec0
  13-45 (150..50), combat 005311f0 line 9 ((level + 20) x 5 %; callers processUnitAttackOtherUnit, processEntityDamageToUnit).
  Liga memory = liga_ai.json (work 180..60, coverage 4 = rounded up, combat table); NEW: resting_factor 2 -> SetRestingForUnit @
  00549b30 line 17 idle + 2 (00549b40, memory confirmed) - breaks shorter, by how much not measured ('half as long' was
  wrong, checker); was not on the page.
- O8 currentPopulation: computePopulationStatistics @ 0045af30 28-38 = countEntities - armySize - field645_0x2174 (drunkards,
  UpdateDrunkard) - nonInteractiveCitizenCountUnk (UpdateChild, UpdateMother, UpdateCow, UpdateChicken, UpdateOx, UpdateHunterDog,
  UpdateJuggler, UpdateFireEater, UpdateGhost) - lord, lady, jester. German names from cr.tex group 88 (the page check stopped
  "Narr" -> Barde; Burgfräulein, Hund, Arbeitsochse).
Page: box 4. Popularity (start value, clock sentence, new table "What else reads the popularity"), box 4. Taxes (Liga advantage,
population), box 4. Fear factor (checked note, Liga breaks). Browser: all 6 new texts visible, table 5 rows, no overflow.

## Checker over the open points (07.12.2026 18:36, report C:/Users/danie/Documents/DD-Berichte/SAI/pruefer_2026-12-07_teil4_offene_punkte.md)

5 red, 3 yellow, 6 grey - each read again by me before the fix:
- ROT children: one child per house every 1-3 weeks (spawnMotherOrChild 76-99), several per week possible; other modes need
  sumOfTotalEnemyUnitsCount 0 (line 116, offset 8924 types.json). ROT hovels: averagePopulationGrowthUnk = average of the waiting
  peasants over 8 days (computePopulationStatistics 53-62, offset 11016); Liga: bytes 004cb5b0-004cb609 decoded by hand -
  004cb5ee JL to 004cb5b7 (xor eax, eax; ret 8 = build), so below 8 waiting the average and the popularity are skipped.
  ROT breaks: SetRestingForUnit counts on the way (17, arrival 35), overshoot banked (41; ConsiderHavingABreakNowUnk 17-28),
  SetStateToFreetimeWalking 00530cf0 line 12 still + 1 - "half as long" not covered, now "shorter, not measured".
- GELB 0x02354DF0: writers only initializeProjectileVelocities (4 lines), deleteEntity zeroes; the checker's "slot 82 only
  every ~2900 entities" is WRONG - updateEntities @ 004087c0 lines 14-16 resets the search pointer to 25 every 10 ticks, so
  entry 82 is in use whenever about 58 objects exist at once; text says so, frequency not measured. Bytes 0x459091-0x459098:
  cmp, je to 0x459133 = ret without factor (checked). GELB lobby: restoreSkirmishLobbySetup 110 after a lost / finished game.
  GELB Liga memory: divisor and combat are jumps in the memory, values from init.lua 1344-1373; the missile note in
  unit_sections.py ("effect not read") now names the table.
- GRAU: peasants block 151-239; 4 bytes at 0x8c (field58 2 bytes + 2 unnamed); child checks only on its next activity
  (UpdateChild 53); "this check does not stop" instead of "builds always"; population "e.g. trader: not checked"; plan time.

## Measurement and risks

Every number from code lines or a measured run (Wissensregister), never estimated; Liga values from liga_ai.json and the rebalancer,
with "only Extreme" checks (ucp3.log). Risk: popularity code spread over many functions - P1 maps them first.
