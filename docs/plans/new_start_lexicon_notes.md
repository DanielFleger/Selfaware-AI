# New start: reading notes on the lexicon (SAI, 20.12.2026)

Order from Daniel 20.12.2026: "Du liest das lexikon / Wir schreiben beide parallel eine fähigkeiten liste freie topics aber
mindestens mit den Bereichen Wirtschaft, Wirtschaft scaling, Militär, Militär Scaling, Sonderbarkeiten/ Zufall / Wenn diese
stehen dann Wirtschaft Taktiken, Wirtschaft Stragien (gleiches für Militär und Sonderbarkeiten/Zufall)".

Source: docs/research/Worker_Knowledge.html (state 18.12.2026, commit 733a42e7), English text, number/frame tables left out
(reading copy: scratchpad lexikon_lesen.txt, 1 275 662 chars). Per part: what an AI must be able to DO or SEE because of it,
and gaps the lexicon itself shows. Tags: [E] economy, [ES] economy scaling, [M] military, [MS] military scaling, [Z] oddities/chance,
[SEE] what the eye must read, [GAP] missing in the lexicon.

## Start + 0 + 1 (essentials, graphics, shared worker formulas)
- [E] Goods per trip depend on fear-factor productivity P (bad things raise output; P<100 causes breaks). AI must choose its
  fear-factor level as an economic lever: bad things = more goods per trip, good things = breaks but popularity.
- [E] Walking time = tiles x ticks_per_tile; path planner 8-way. AI must be able to compute travel times (placement distance to
  stockpile/granary = throughput). Kern already has bauer_sim::Wege (BFS), median 0 ticks off on 439 apple carries.
- [E] Peasants become workers once per 200 ticks, sorted by building idle timer, building priority table, id; first peasant by
  slot index. AI must manage peasant supply (campfire) and building priority (which building gets workers first).
- [SEE] live fear-factor productivity (Liga values differ: read from the game, not from files).
- [Z] 5 ticks after a lord dies his statue stands; skirmish lord death removes whole castle.
- [M] Building near enemies: no enemy unit within 30 (campaign) / 15 (skirmish) fields; towers/gatehouses only within castle range
  (45/50/60/70 by map size). -> placement rules the AI must check before ordering.
- [E] Deposits never run out.
- [GAP] Liga live values of productivity table; per-type movementSpeed/stateBasedSpeed are "data - read them from the game".

## 4. Popularity, taxes, food, ale, religion, fear factor
- [E] Popularity is a weekly SUM of parts (food, rations, kinds eaten, crowding, tax, fair, religion, ale, fear factor, events),
  0..10000 hundredths, no target value. AI needs a popularity MODEL: predict next week's change from its own settings and
  choose tax/rations/fear/ale/religion to steer it (the calculator in 4. The sum is exactly that model).
- [E] Peasant clock: step from table by popularity/500; at 4000 a peasant comes if below housing limit and <24 at campfire;
  below 50 % people leave. -> AI must keep popularity >= 50 for growth and plan housing (hovels) ahead of the clock.
- [E] Tax: >3 (Liga >2) gives ((level-1) x pop)/2 per week; bribe below. Liga table differs (gold per person). AI must trade
  popularity for gold continuously (tax as the main gold engine vs. popularity budget).
- [E] Food clock: pop x 3 per tick x ration factor (AI outside campaign x 1.8!); 15000 = one unit. Kinds eaten +25..+125.
  -> food demand per month is computable: AI plans farms from population and rations. Empty store: -200/week.
- [E] Ale: coverage = working inns x 3000 / population; one ale = 160 flagons (Liga 120) lasts ~7.2 months (Liga 5.4).
- [E] Religion: priest blesses for 8000 ticks within distance <41; church +25, cathedral +50.
- [E][M] Fear factor level = (good-bad)/(pop/16+1), -5..+5: changes popularity, worker productivity (150..50 %, Liga
  180..60) AND combat damage of own units (75..125 %, Liga 80..140; not siege engines, not vs buildings).
  -> a genuine strategic dial: bad things = more goods + stronger army, less popularity.
- [E] Crowding: pop above housing limit costs -50..-250.
- [Z] Timed scenario events (plague, lions, bandits, fire, marriage, jester) change popularity weekly.
- [E] Children need popularity >= 50 and (skirmish) low enemy troop value.
- [SEE] popularity, its parts (the game keeps the worst part), peasant clock, food clock, kinds in stock, coverage %, blessed %,
  fear level, crowding, tax setting, rations.
- [GAP] Liga tax factor at advantage balance depends on a projectile slot (how often: not measured); Liga break length not
  measured; whether trader etc. count as population not checked.

## 5. Fire
- [M] Fire spreads only to buildings of OTHER players (own fire never lights own buildings except own parade grounds/campground).
  Flammable list with factors (1; blacksmith/bakery/inn/oil smelter 5; parade/campground 4; 0 = never: stockpile, keep,
  towers, walls, gatehouses, pitch rig, well...). -> AI: fire as a weapon (which enemy buildings burn), and fire defence
  (wells/water pots: fire watch takes nearest burning own/allied building, one throw puts out the whole placed group).
- [M] Burning building loses 4 (hovel, woodcutter, hunter, farms) or 1 every 20th pass; burns until destroyed or put out;
  after putting out: immune 2000 passes. Campground fire hits the enemy's campfire (Daniel 17.11.: burn the granary,
  fire jumps to the campfire).
- [M] Trees 1-4 burn when grown and max 19 burning at once; they light 3x3.
- [M] AI fire ballista: radius 52 (Liga 37), only non-burning flammable buildings.
- [SEE] burning state per building, cooldown, fire entities on tiles, enemy wells/water pots.

## 6. AI lords (the opponents)
- [M] Opponent model: AI acts once a day (50 ticks) at its player-number tick; weekly taxes/rations/food plan; monthly
  strength, recruit purpose, attack target. Everything is driven by a character table (16 lords; Liga swaps own characters).
  -> SamurAI can PREDICT the opponent: build pace by gold (<5001 every BuildInterval-th turn; >16000 two steps), what it
  recruits (Def/Raid/Att units in turn), when it attacks (AttForceBase + extra), whom (TargetChoice: gold/closest/human/balanced).
- [M] Exploit-level facts: a building destroyed by a DIRECT unit blow (soldiers, archers' melee, ram - not missiles/fire/tunnel)
  stops ALL AI building for ResourceRebuildDelay-2 days (8..80 by lord). -> raids that hit a building directly freeze the AI.
- [E-opp] AI economy: one resource building per turn in a fixed round (woodcutter, farm, quarry, iron, pitch) by PopulationPer/Max;
  woodcutters need wood on map; then AIV castle plan step by step.
- [E-opp] AI taxes by mood (critical/low/good popularity thresholds per lord): critical -> tax 2 and rations by food. Hurting
  its popularity (burn granary -> no food -> -200/week) drives its tax down = less gold (measured 17.11.: Probe 35b/36/37).
- [M] AI trades only with a marketplace; sells above ceilings; buys from a 25-good preference list; asks human allies.
- [M] AI strength points (gold, pop, food, troops) -> weak/normal/strong -> recruit purpose. Nervous when team weak: only
  defends, <501 gold tears buildings (base game; Liga: never tears down), >2500 gives gold to allies.
- [M] Recruits need an idle peasant and the right building (barracks/merc post/guilds/cathedral) and gold > RecruitGoldThreshold.
- [Z] Liga changes: first 6 months not forced defensive; unreachable-building removal OFF; attack extra cap 3000 instead of
  200; hooks in selectAttackTarget, aiRecruitUnits, siege creation ... NOT evaluated.
- [SEE] per opponent: gold, popularity mood, strength state, nervous flag, aiPlayerState (attack under way), recruit purpose,
  attack target, building delay counter, AIV step.
- [GAP] (lexicon's own list) siege engines and tunnels, raids in detail, sorties, patrols, AIV plans themselves, answers to
  human ally requests, food buying plan, building materials on buying list, woodcutter teardown, 'short of supplies';
  all Liga hooks not evaluated.

## 7. Map and resources
- [E] Placement rules are fully known (ground bits: sea/river/ford never; rocks only AI in skirmish; marsh only marsh buildings;
  pitch >= 1 oil field; iron >= 4; quarry >= 8 boulders; farms: all fields fertile and >= 50 oasis grass/thick scrub; trees
  1-4 and 15 block humans, AI may build over them in skirmish; units on a tile block). -> AI needs a PLACEMENT CHECKER that
  reproduces checkBuildingCanBePlacedHere before ordering (no blind trial and error).
- [E] Placing a farm/killing pit/keep turns free fields around into thick scrub and wipes deposits there -> farm placement can
  destroy own iron/stone/pitch. Deposits never run out.
- [M] Towers/gatehouses/moats: within castle range (45/50/60/70 by map size; half around an ally's keep), not within 7 of enemy
  buildings; stockpile/granary/armory: further ones must touch existing ones, max 32/8 empty; siege engines not within 3 of enemy.
- [M] Resource buildings have NO enemy-distance rule -> can be placed right at the enemy (forward economy / blocking).
- [GAP] (own list) how the editor lays ground and rocks, drought event, how a farm lays out its fields.

## 8. Game flow
- [E] Start gold by game type and advantage (human/computer columns, Extreme trail x3); it trickles into the keep (100 per 4th
  tick while >1000). Start goods by game type (Liga memory differs from the file). Tax 3 (Liga 2), rations 2, popularity
  slider (default 100; 80 after the game-type click). Skirmish starts 1181 month 6.
- [M] Win/lose: a team is out when all its lords are dead; lord death removes the whole castle at once.
- [M] Start troops per lord x advantage %, arriving in groups of <= 9 every 201 calls of the reinforcement routine (Extreme
  51), after the no-rush time in multiplayer. Liga: aiSwapper writes each character's own start troops -> must be read live.
- [Z] Crusader trails are fixed records (map, lords, positions, AIV). Missions 16-20 win conditions read.
- [GAP] mission score, trail start dates, missions state by state.

## 9. Siege
- [M] Walls: height = health; few neighbours weaker; undamaged > 60 loses 20 at first hit. Keeps/manor no health; drawbridge falls
  with its gatehouse (first melee/ram blow). Units on a destroyed tower lose half health (lookout a quarter).
- [M] Melee hits towers with fortification value, walls/gatehouses with wall value, others with building value; on wall tiles
  only every 2nd blow counts; ram always hits (50, Liga 125). Slaves light flammable buildings, else 8 (Liga 1).
- [M] Trebuchet/catapult/mangonel: direct + 3x3 around (trebuchet up to 330 on a big building; Liga trebuchet 120 + 30 around,
  catapult 40 + 15); own-team direct 0 but splash hits own/allied walls. Ballistae do not hurt castle parts.
- [M] Tunnels: 10 + 10 around for 5 rounds at the end, building on end field destroyed outright, every tunnel field takes 5.
- [M] Repair: only towers, stone gatehouses, wooden gate; costs missing share; instant; not with enemy within 15 (skirmish).
  Walls: drag a new wall over a tile with >= 12 damage (Liga 1).
- [GAP] siege engines and siege towers move by move.

## 10. Disease
- [M][Z] Cloud hurts everyone (no owner): 400 / 200 / 150 on rings, every 31st pass, drifts 1/8 tile, lives ~830 ticks; safe on
  walls/towers/gatehouses/keep and on outer rings when height differs >= 120. Immune unit list (lord, healer, siege engines,
  animals, mother, child...). Healers (count units, max 3) cut to 80/60/40 %.
- [M] A picked cloud never moves/hurts again (even if the healer dies) -> one healer per apothecary within 30 tiles (skirmish) neutralises clouds.
- [M] Cows thrown by catapults/trebuchets spawn clouds (source on the apothecary page) -> disease as a weapon against unhealed
  enemies, and the need for healers against it.

## 11-12. Tactics and fun facts
- [M] Stacking: one move order per unit stacks up to 9 spearmen on one tile beside a hovel (every run), 12 on a free tile;
  one group order spreads 1 per tile. Missiles (stones, arrows, bolts, sling) hit only the FIRST unit on a tile -> stacking
  protects against missiles; clouds hit all. Lord hits one unit -> stacked assassins add damage (not measured as a number).
- [E] Seasoning: apple tree stages 500/300/200/1000/40/40; ripe only stage 3 (48 %); two offset groups -> 96 % ripe. Apple
  farmers pick ANY ripe tree within 30, also the enemy's. Not measured in the game.
- [M] (base game only, not Liga) blocking an AI's path from its campground removes its unreachable buildings weekly and makes its
  non-soldier units vanish.
- [Z] 'Siege That' mode: time stands still.

## 13 + 15. Open points, formulas as code
- [E] crates/samurai-kern/src/worker_model.rs already turns the worker formulas into code (goods per trip, breaks, ticks per tile,
  woodcutter round trip, priority table) - a reusable piece for the new economy model.
- [GAP] animation table lengths per unit/building are parameters (data in the exe, not dumped); Liga movementSpeed values.

## 2. Buildings (resource chain part 1: entrances, market, wood, stone, iron, pitch, food farms)
- [E] Entrances: ring tile around the building, start side by rotation; must be free, <=16 height steps (quarry 32) and reachable
  from the keep camp; Nth worker takes Nth fitting tile. No entrance/path -> worker removed. -> layout planner must keep
  entrance tiles free and reachable; a worker standing on a tile blocks a whole wall line.
- [M] AI raids/attacks pick a RANDOM building from the owner's registry (up to 500, not burning) and walk to its entrance.
  -> opponent raids are predictable to the entrance tiles of our buildings.
- [E] Market: price = 5 pieces; Liga prices from liga_ai.json resources (rebalancer). Refund 50 % on delete.
- [E] Delete refund: 50 % of cost; a part that does not fit in store is lost.
- [E] Woodcutter: nearest adult tree over the WHOLE map (no radius!); 18 wood per load in skirmish (12 solitary, up to 24 with
  bad fear); hut holds 3 logs; cycle known (worker_model.rs). Tree placement near huts = throughput.
- [E] Quarry: 3 masons stand in the quarry (building does the work); ox tether needs a quarry worker: carries 1 stone per walk
  from pile to tether, ox leaves at 8 (base 8 +50 % skirmish); ox walks with speed 1 (skirmish). Burning ox blocks tether 300.
  -> quarry-to-tether-to-stockpile distance is the stone throughput.
- [E] Iron mine: miner + fetcher; mine stock cap 8; fetcher base 1 per trip (+50 % skirmish).
- [E] Pitch rig: on marsh, needs oil; 1 per trip (more outside solitary); stockpile place holds 16.
- [E] Hunter: needs the dog alive; hunts deer anywhere; 6 meat per trip; enemy nearer than 401 changes his behaviour.
- [E] Wheat farm: 2 wheat per trip, no boost (fear factor does not raise it); hoe/sow/cut cycle; stockpile place 32.
- [E] Apple farm: 3 apples per trip (+50 %), picks nearest ripe tree < 30 (any owner); granary holds 250 food in total.
  Base game build footprint 11x11 vs farmland 10x10 (Liga fix: 10x10).
- [E] Hop farm: 1 solitary / 3 otherwise per trip; place 16.
- [E] Dairy: 3 cheese (+50 %); cows can be taken by the tanner for hides (cow = leather source).
- [E] Farms' idle timer set to 4000 when the worker fades -> priority for new workers.
- [SEE] per building: worker present, stock inside (logs, iron, stone on tether), entrance tile, idle timer; per worker: state,
  load, target; tree stages; deer; granary/stockpile free space per good.

## 2. Buildings (part 2: town, weapons, food processing)
- [E] Apothecary: healer stays inside 300 updates; notes clouds every 10th (freezes them); otherwise garden walks.
- [E] Priest: inside 300 updates, then blesses up to 4 people per round (8000 each), or goes to camp/inn.
- [M] Well/water pot: fire watch takes the nearest burning own/allied building (distance limit 1000, reachable), one throw
  puts out the whole placed group (same uidWhenPlaced) -> walls of buildings placed together share one extinguish.
- [E] Weapon workshops: each trip 1 item (+50 % outside solitary, fear factor raises it); 30-update work + workshop animation;
  armory place holds 50; workers fetch raw goods themselves from stockpile (fletcher 2 wood bow / 3 crossbow; poleturner 1 spear
  / 2 pike; smith and armourer 1 iron). Tanner slaughters the nearest idle COW (from dairy farms) -> 3 hides -> 3 leather
  armour; no cow, no leather. -> chain planning: dairy count limits leather armour.
- [E] Workshop worker walks raw-good fetch AND finished-good delivery himself -> distance workshop<->stockpile<->armory is the
  production rate (layout matters as much as building count).
- [E] Granary 250 food total any mix; stockpile per place: wood 48?, stone 48, iron 48, pitch 16, wheat 32, hops 16, flour 32.
- [E] Mill: 1 miller per wheat, grind timer 300, only one miller inside at a time (others wait!) - mill has 3 workers; flour 1 per
  trip; full stockpile -> flour lost. Bakery: 8 bread per oven run, no boost (fear does not raise it).
- [Z] Base-game quirks that lose goods: full stockpile/granary/armory -> rest of load lost; mill flour lost when stockpile full.
- [SEE] free space per storage per good; workshop raw stock; cows idle; armory free places.

## 2. Buildings (part 3: ale, fear buildings, military, castle, siege, walls)
- [E] Brewery 1 ale per trip (+50 %); innkeeper fetches ale himself, +160 flagons each, stays inside at >= 400 flagons.
  Inn spawns drunkards (drunkards do not count as population/tax).
- [E] Fear-factor buildings: good (maypole, garden, statue, shrine, dancing bear) +1, bad (gallows, stocks, cesspit, burning
  stake, gibbet, dungeon, rack, chopping block, dunking stool) -1; animations only show the level. CESSPIT places a disease
  cloud at its middle when placed (!). Garden/statue placing tool rotates variants every second.
- [E] Armory 50 items total any mix. Barracks: European units cost gold + weapon (+ armour, + horse for knights); outside
  solitary with 'troops cost gold' off the gold is 0 (!). Mercenary post / guilds / cathedral: gold only.
- [M] Stables: one horse per 551 updates, max 4 -> max 4 living knights per stable.
- [M] Tower places for a HUMAN mouse order: lookout 5, perimeter 16, defence 25, square/round 36, stone keep 49, stronghold
  121; AI orders skip the check; half-full rule refuses more than twice the free places; assassins exempt. Destroyed towers
  become ruins. Gatehouses: units spread to free tiles on connected walls.
- [M] Large gatehouse entrance table bug (7x7) - entrance can be 2 tiles out.
- [E] Manor house/keep holds unlimited gold; keep cannot be demolished.
- [M] Outpost (map object): spawns 6-7 archers, attack waves with siege engines handed to the AI; no-rush only in multiplayer.
- [M] Siege engines: engineers build in a siege tent (progress += engineers per update, done above 320); full crew mans it
  at once, fewer = engine idle (only shield cover). Tower ballista/mangonel placed on towers, manned by engineers.
- [M] Oil smelter destroyed while holding pitch -> fire burst (strength 3) -> a target for fire raids.
- [M] Walls: stone = (2 x stone tiles + 1 x low wall)/4; one drag max 2 x stone tiles, max 250; enemy within 5 blocks; repair
  by dragging over tiles with >= 12 damage (Liga 1). Crenels: merlon checkerboard; units on merlon tiles impossible; ladders
  not set against merlons. Stairs drop 16 per step.
- [M] Moat: dig marks tiles; who digs and how fast NOT read; shared moat table needs >= 15 free entries.
- [GAP] Arabian outpost not researched; moat digging speed; brazier on crenels contradiction (code vs Daniel).

## 3. Units (part 1: general mechanics, traps, European troops)
- [M] Missile damage = target's table value per missile kind (arrow/bolt/stone) x fear bonus; siege engines take half;
  shooting UP (start > 30 height below target) does a THIRD (ballista half) - base and Liga (Liga's height switch inactive).
  Range = flat distance (dx²+dy² <= range²); height does not add range. Siege missiles fixed per target kind; > 20000 kills.
  -> positioning rules: shoot from above or level, never from 30+ below.
- [M] Walking: speed level per unit; flat ground ticks/tile: level 1 = 12 running / 16 walking, 10.6 mounted; level 2 = 24;
  level 3 = 32 (measured 12.11.). Ground surcharges (uphill, water +3..+6, mud +2) only recomputed every 8th step.
  Mixed groups with matched speed walk at the slowest member's level; knights do not run when matching speed.
  -> movement model for timing raids and arrivals; one-type groups keep their speed.
- [M] Fire on a tile hurts every unit on it every tick (half for fire-thrower fire); fire spreads to 4 neighbours one level
  weaker (height diff <= 24) with random offset 0-2 tiles; buildings burning > 399 throw embers ~3 tiles.
- [M] Pitch ditch: lit by fire/embers or by archers' fire arrows near a brazier on order; spreads to ready neighbours after
  20 ticks; ditch removed 200 ticks after lighting. Liga: AI crusader archers light pitch too.
- [M] Killing pit: 18000 damage once to an enemy stepping on it (survivors listed, Liga more: maceman, pikeman, swordsman,
  knights, siege engines...). Used up after one hit.
- [M] Engineer with pitch pot throws automatically when enemies within 10 tiles and enough stand within 4 tiles (stance rules).
- [M] Fire ballista: 10 per hit to buildings; < 50 health -> sets fire. Slaves ignite flammable buildings every 2nd blow.
- [M] Dog cage: 4 dogs run out by themselves when within 16 PATH steps enemy troop value >= 25 (Liga 16; Liga pikeman counts
  20) or > 5 units; attack closest within 15 tiles of the entrance. -> both a defence and a trap to avoid/bait.
- [M] Collapsing tower/gatehouse: units on it lose half max health (lookout a quarter).
- [M] Only 6 worker kinds fight back; lady/jester/drunkard rules; trader excluded from melee.
- [M] Unit tables: hp, arrow/bolt/stone damage taken, speed level, search interval, can melee, may climb towers, siege
  missile damage taken, range, building/fortification/wall damage, power level (dog trigger), melee damage matrix vs 78
  targets. Liga changes many (e.g. maceman vs knights 25 -> 45, knight vs archers 80 -> 200, Liga base values 20..150).
  -> the combat model must load BOTH tables and pick by game install (read live where the rebalancer writes).
- [M] Archers dig and fill moats (4 dig animations per tile; stops when another unit stands on the tile); archers light pitch.
- [M] Knights need a free horse; run except when matching speed/run-up; even/odd slot only changes the look.
- [M] Laddermen ladders: climb up max 5 rounds of 12 pictures = 480 ticks (read, not measured).
- [GAP] (own) how fast one dig animation is; shots at buildings/walls/ground checked elsewhere (not read);
  computeLineOfSightDistance not read; jugglerCount aim-height effect not read; Liga's running/target code not read.

## 3. Units (part 2: Arabian troops, engineers, siege engines, lord, peasant, data tables)
- [M] Arabian bow near a brazier shoots other missile kinds (fire arrows; burning not read). Slave ignites flammable
  buildings, hits others for 8 (Liga 1).
- [M] Assassin: hidden from enemy shooters unless its nearest selectable enemy is within ~20 tiles (stored every 128 ticks;
  seen shooters keep firing ~300 ticks); found by bows at 20, slingers 15, fire throwers 10 tiles (editor test). Hook height
  classes < 0x46, 0x46-0x9f, >= 0xa0. -> stealth raids are a real mechanic with measurable detection distance.
- [M] Horse archer shoots while riding: nearest enemy < 54 tiles (Liga 40) checked every 101st call.
- [M] Fire thrower vs standing assassin ~37 health per tick (editor test).
- [M] Engineers: never melee; build/man engines; with a pot (oil smelter) throw oil automatically. Laddermen place ladders
  (state 3 = ladder stands).
- [M] Catapult/trebuchet can throw a COW (removes the nearest idle own cow, needs value counter) -> disease cloud on target.
  Mangonel fires 7 shots at once. Siege tower: 5 ticks per wheel step on flat ground; docks in one step.
- [M] Peasants at the campfire: no free place -> removed; assignPeasantToBuilding takes the lowest unit number.
- [E] Worker speeds outside solitary: brewer, mason, ox, iron fetcher 1; fletcher, poleturner, smith 2; innkeeper 3.
  Worker priority table: apple, hunter, dairy, wheat, bakery, mill, woodcutter, quarry, ox, iron, pitch, fletcher, smith,
  poleturner, armourer, tanner, water pot, well, hops, brewery, inn (fire: water pot and well first).
- [E] Liga runtime patches: breaks half as long; o_fix_fletcher_bug (fletcher goes straight to wood after unloading).
- [M] Workers that fight back: woodcutter/mason/worker/smith 10000 hp & 20 dmg; hunter 5000.
- [GAP] (own) how often a worker strikes in melee; Arabian outpost; fire arrows burning; how the AI uses each unit.

## Not read in full (stated honestly)
- Part 14 (helper reports, 111 129 chars of prose) - the raw worker reports that part 2 is built from; skimmed by section
  titles only, because part 2 holds their result.
- All number tables (unit values, AI character values, popularity/coverage tables, start goods): read as table NAMES and
  structure, not value by value - they are data the new core loads from data/research/shc_wiki/*.json.
- Picture/animation/sound lines (dropped by filter: picture index, gm1, tgx, animation tables).
