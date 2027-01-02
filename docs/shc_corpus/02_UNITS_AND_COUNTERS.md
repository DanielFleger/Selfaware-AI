# 02 — Units, Stats & Counter Matrix (Vanilla 1.41 & Ascension 1.2.0)

All values extracted directly from `DAT_UnitPropertiesDefinedData` (`OpenSHC` / `shc-lexicon/units.json`) and `ascension_ai.json`.
Remember: **Arrow / Bolt / Stone damage in SHC is indexed by the VICTIM's unit type** (`processEntityDamageToUnit.cpp:237-246`), then scaled by the shooter's Fear Factor (`floor((20 + f) * dmg * 5 / 100)`) and uphill cutoff (`/3` if `startingHeight < targetZ - 30`).

## 1. European & Specialist Units

| Unit (`UnitType`) | Gold (V / A) | Weapons | HP (V / A) | Arrow Dmg Taken (V / A) | Bolt Dmg Taken (V / A) | Range (V / A) | Speed (V / A) | Power (V / A) | Primary Role |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| **Euro Archer** (`22`) | 12 / 10 | Bow | 10k / 10k | 2,000 / 1,800 | 15,000 / 5,600 | 54 / 40 | 1 / 1 | 5 / 6 | Cheap garrison, worker/light sniping, digs moats, lights pitch |
| **Crossbowman** (`23`) | 20 / 30 | Xbow + Leather | 15k / 17.5k | 1,500 / 1,400 | 5,000 / 5,000 | 54 / 40 | 2 / 2 | 10 / 15 | **#1 armor-piercing tower defender** (228-tick reload) |
| **Spearman** (`24`) | 8 / 5 | Spear | 10k / 12.5k | 5,000 / 3,000 | 15,000 / 7,000 | — | 1 / 1 | 4 / 4 | Cheap moat digger/filler, pushes ladders, early screen |
| **Pikeman** (`25`) | 20 / 40 | Pike + Armor | 50k / 100k | 1,000 / 1,000 | 5,000 / 4,000 | — | 2 / 2 | 10 / 20 | Ultra-tanky wall/gate holder, anti-Knight, moat digger |
| **Maceman** (`26`) | 20 / 20 | Mace + Leather | 15k / 25k | 1,000 / 1,000 | 5,000 / 4,000 | — | 1 / 1 | 10 / 15 | Fast shock melee, ladder climber, building/siege wrecker |
| **Euro Swordsman** (`27`) | 40 / 80 | Sword + Armor | 25k / 40k | **150** / **180** | 2,200 / 3,000 | — | 4 / 3 | 30 / 40 | Arrow-proof heavy infantry, breach fighter, Lord killer |
| **Knight** (`28`) | 40 / 160 | Sword+Armor+Horse | 20k / 40k | **150** / **200** | 2,500 / 2,500 | — | 1 / 1 | 35 / 50 | Fastest heavy shock cavalry; snipes siege & exposed eco |
| **Ladderman** (`29`) | 4 / 20 | — | 10k / 20k | 2,000* / 800* | 15,000 / 1,500 | — | 1 / 1 | 1 / 3 | Wall scaler (*`/4` arrow dmg while carrying ladder!) |
| **Engineer** (`30`) | 30 / 100 | — | 10k / 10k | 2,000 / 500 | 15,000 / 500 | — | 1 / 1 | 5 / 3 | Builds/crews siege, pours boiling oil (`1/20` uphill dmg w/ oil!) |
| **Tunneler** (`5`) | 30 / 25 | — | 10k / 20k | 2,500 / 2,400 | 15,000 / 6,500 | — | 1 / 1 | 5 / 5 | Undermines unmoated walls & small towers (1–3) |
| **Monk** (`37`) | 10 / 10 | — | 15k / 15k | 1,500 / 1,500 | 10,000 / 4,000 | — | 2 / 2 | 8 / 5 | Cheap gold-only Cathedral melee vs light units |
| **Lord** (`55`) | — | — | **150k** / **150k** | **100** / **100** | **150** / **250** | — | 2 / 2 | — | Never heals! Siege projectiles deal only **50 dmg**! |

*(Speed level: lower number = faster; 1 = fastest infantry/cavalry, 4 = slow Vanilla Swordsman, 6 = Catapult.)*

## 2. Arabian Mercenary Units (Gold-Only, Instant at Mercenary Post)

| Unit (`UnitType`) | Gold (V / A) | HP (V / A) | Arrow Dmg Taken (V / A) | Bolt Dmg Taken (V / A) | Range (V / A) | Shot Cycle | Power (V / A) | Primary Role |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **Arabian Archer** (`70`) | 75 / 60 | 10k / 15k | 2,000 / 1,800 | 15,000 / 7,000 | 54 / 40 | **90 ticks** | 8 / 8 | Faster RoF than Euro Archer (90 vs 129 ticks); instant rush/defense |
| **Slave** (`71`) | 5 / 12 | 5k / 15k | 5,000 / 5,000 | 15,000 / 8,000 | — | — | 1 / 1 | Cheapest torch arsonist, moat digger/filler, trap clearer |
| **Slinger** (`72`) | 12 / 12 | 10k / 10k | 3,000 / 2,800 | 15,000 / 4,000 | 30 / 18 | Fast | 2 / 2 | Cheap early anti-slave / anti-archer skirmisher |
| **Assassin** (`73`) | 60 / 70 | 15k / 12.5k | 1,500 / 1,200 | **8,000** / 6,000 | — | — | 14 / 20 | Stealth wall climber, gatehouse capturer, stacked Lord killer |
| **Horse Archer** (`74`) | 80 / 75 | 10k / 15k | 1,250 / 1,500 | 8,000 / 7,000 | 54 / 40 | **78 ticks** | 15 / 15 | **Fires while moving**; supreme kiter, worker/siege harasser |
| **Arabian Swordsman** (`75`) | 80 / 140 | 20k / 42k | 300 / 400 | 8,000 / 3,200 | — | — | 20 / 21 | Fast-muster heavy infantry; weaker vs bows/bolts than Euro Sword |
| **Fire Thrower** (`76`) | 100 / 125 | 10k / 10k | 2,000 / 2,000 | 15,000 / 6,500 | 15 / 11 | — | 16 / 25 | Ignites tiles (`37` dmg/tick), melts Swordsman blobs & dense villages |

## 3. Siege Engines

| Engine (`UnitType`) | Crew | Build Cost W/S/I/P/G (V -> A) | HP (V / A) | Range (V / A) | Key Targets & Notes |
|---|---:|---|---:|---:|---|
| **Portable Shield** (`60`) | 1 | `0/0/0/0/5` -> `3/0/0/0/0` | 8k / 8k | — | Height-90 projectile blocker; Ballista only deals **500** dmg (V) / 1,000 (A); stack on towers or screen Crossbows |
| **Catapult** (`39`) | 2 | `0/0/0/0/150` -> `0/10/0/0/150` | 10k / 20k | 75 / 57 | Mobile; 20 ammo (10 A); overshoots ~4 tiles on average; can lob cows |
| **Trebuchet** (`40`) | 3 | `0/0/0/0/150` -> `0/15/0/0/250` | 12k / 60k | **85 / 68** | Immobile; 75% zero length error; highest tower-busting DPS; can lob cows |
| **Tower Ballista** (`61`) | 2 | `0/0/0/0/50` -> `0/0/0/0/80` | 10k / 20k | **85 / 68** | **#1 counter-siege**: 20k vs Ram/Tower, 4k vs Treb, 2.5k vs Catapult, 10k vs troops, 50 vs Lord |
| **Mangonel** (`41`) | 2 | `0/0/0/0/50` -> `0/0/0/0/80` | 10k / 20k | 70 / 54 | Fires 7 chained scattered rocks; AI has zero friendly fire; destroys dense masses |
| **Fire Ballista** (`77`) | 2 | `0/0/0/0/150` -> `0/0/0/5/120` | 10k / 15k | 54 / 39 | Mobile; `2/3` of Ballista bolt dmg + ignites buildings/trees |
| **Battering Ram** (`59`) | 4 | `0/0/0/0/150` -> `20/0/1/0/0` | 150k / 500k | Melee | Smashes Gatehouses & walls; weak to Boiling Oil, Fire, Tower Ballistae (20k V / 30k A) |
| **Siege Tower** (`58`) | 4 | `0/0/0/0/150` -> `30/0/0/0/0` | 150k / 500k | Dock | Docks onto unmoated high walls so Swordsmen can walk onto battlements |

## 4. High-Leverage Tactical Counter Rules
- **Armor Wall vs. Arrows:** European Swordsmen take **167 arrows** to kill in Vanilla (`25,000 / 150`) and **223 arrows** in Ascension — NEVER defend against Swordsmen with Archers alone. Use **Crossbowmen** (12 bolts V / 14 A, or 9 with +5 Good Things), **Pitch/Fire**, or **Boiling Oil**.
- **Stacking Wins Melee & Lord Kills:** The Lord hits only **1 unit at a time** and never heals. 10–20 tightly stacked Assassins or Macemen overwhelm a lone Lord in seconds, whereas trickling units in 1-by-1 feeds free kills.
- **Economy Raid Cap:** Send **at most 6 Assassins per building**; more than 6 waste contact ticks circling the footprint.
- **Arabian vs. European Cost Crossover:** Buying a full European Crossbowman kit from scratch (`290/5 + 125/5 + 20 = 103g` V; `116g` A) is expensive for 1 unit (lot of 5 = 460g+ upfront), so early single-unit emergencies favor the Mercenary Post while sustained production favors local Fletchers/Tanners/Blacksmiths.
- **Ranged RoF Advantage:** Horse Archers fire every **78 ticks**, Arabian Archers every **90 ticks**, Euro Archers every **129 ticks**, Crossbowmen every **228 ticks** — mix Archers with Crossbows on towers to shred both unarmored Laddermen/Slaves and armored Swordsmen.
