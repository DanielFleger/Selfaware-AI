# 04 — Vanilla AI Lords & 1vMany / 7-Wolf Survival Doctrine

## 1. All 16 Vanilla Skirmish AI Lords (Exact Binary AIC Parameters)

Extracted directly from the pinned 1.41 binary (`shc-lexicon/data/research/shc_wiki/ai_lords.json`) and cross-referenced with Fandom/UCP-Wiki guides. Remember: **all Skirmish AI lords consume only 60% as much food as humans** (`processFoodConsumption` @ `0x00458AD0`).

| # | AI Lord | Tier | Def Walls / Total | Core Defenders | Attack Base (+Rand) | Main Assault / Backup | Specialists / Siege Engines | Target Choice | Quarries | Best Counter Strategy |
|---:|---|---|---:|---|---:|---|---|---|---|---:|---|
| 1 | **The Rat** (Duc de Puce) | Easiest | 20 / 30 | Spearmen | 20 (+10) | Spearmen / Euro Archers | None (Harass: Catapult) | Player | 1 | A handful of Archers/Crossbows shred his spearman waves; rush early |
| 2 | **The Snake** (Duc Beauregard) | Easy | 50 / 80 | Euro Archers | 30 (+10) | Spearmen / Archers | 10 Laddermen, 1 Catapult, 30 Raid | Balanced | 2 | Early Slave/Archer harassment; moat stops ladders; rush with Macemen |
| 3 | **The Pig** (Duc Truffe) | Med | 30 / 40 | Crossbows | 10 (+10) | Macemen / Crossbows | 3× Catapult | Gold | 2 | Strong early Maceman rush; keep Crossbows on high towers + moat |
| 4 | **The Wolf** (Duc Volpe) | **Boss** | **80 / 100** | **Crossbows** | **40 (+15)** | **Swordsmen + Pikemen** / Crossbows | **Catapult, Trebuchet, Fire Ballista** | Closest | **6** | **Hardest Vanilla AI.** Never fight with Archers alone; use Crossbows + Ballistae + Pitch + Moats; starve quarries/iron |
| 5 | **Saladin** | High | 50 / 70 | Arab Swords + Arab Archers | **50 (+10)** | Arab Swordsmen / Horse Archers + Arab Archers | 5 Assassins, 2× Fire Ballista, Catapult | Gold | 4 | Strongest boom eco (bread/farms); burn his outer village, moat against Assassins, Crossbows vs Horse Archers |
| 6 | **The Caliph** | High | 60 / 60 | **Fire Throwers** + Arab Archers | 15 (+10) | Arab Swordsmen / Horse Archers | **3× Fire Ballista**, 30 Slave/Fire Raids | Balanced | 2 | Builds Wells/Water Pots & firebreaks; shoot Fire Throwers from elevated Crossbow towers; cut his Pitch Rigs |
| 7 | **The Sultan** | Easy | 40 / 50 | Slingers | 10 (+20) | Arab Swordsmen / Arab Archers | None (20 Raid) | Closest | 2 | Weak walls & towers; any ranged tower defense + early raid crushes him |
| 8 | **Richard the Lionheart** | High | 20 / 40 | Euro Archers | 20 (+5) | **Swordsmen + Pikemen** / Euro Archers | **3 Tunnelers**, 3× Catapult | Closest | 3 | Relentless pressure; **moat completely neutralizes his Tunnelers**; Crossbows shred his Swordsmen |
| 9 | **Emperor Frederick** | High | 50 / 80 | Euro Archers | 30 (+4) | **Swordsmen** / Euro Archers | **3× Trebuchet**, Knights | Gold | 4 | Slow start, massive late Trebuchet + Knight + Swordsman army; rush early or counter-snipe Trebs with Tower Ballistae |
| 10 | **King Phillip** | Easy | 4 / 20 | Knights + Euro Archers | 10 (+20) | Spearmen + Knights | None | Balanced | 1 | Tiny garrison (`DefWalls=4`); Knights raid early — Pikemen/Crossbows crush him, then walk right in |
| 11 | **The Wazir** | High | 40 / 40 | Arab Archers + Fire Throwers | 40 (+5) | Arab Swordsmen / Horse Archers | **Trebuchet + 2× Fire Ballista**, 30 Raid | Balanced | 3 | Caliph-style fire pressure + Trebuchets + Horse Archer raids; protect buildings with Wells & Ballista towers |
| 12 | **The Emir** | Med-High | 50 / 50 | Euro + Arab Archers | 30 (+10) | Arab Swordsmen / Horse Archers | 2× Catapult, Tower Ballista, 30 Raid | Gold | 4 | Balanced boom + constant Horse Archer raids; Crossbow towers + Portable Shields shut down his raids |
| 13 | **Nizar** | Med-High | **80 / 80** | Arab Archers | 40 (+0) | **40 Assassins** / Horse Archers | 1 Catapult, 40 Max Assassins! | Closest | 1 | **1-tile Moat completely hard-counters his 40 Assassins!** Weak stone eco (1 quarry), burns easily |
| 14 | **The Sheriff** | High | 40 / 50 | Crossbows | **50 (+20)** | **Macemen** / Crossbows | **10 Assassins**, 2× Catapult, Fire Ballista | Closest | 3 | Upgraded Pig with pitch + Maceman swarms + Assassins; Moat + Crossbow/Archer mix + Ballistae |
| 15 | **The Marshal** | Med | 30 / 40 | Euro Archers | 10 (+20) | Swordsmen + **Knights** / Euro Archers | 2× Trebuchet, 16 Raid | Balanced | 1 | Fast Knight raids (`RaidUnitsBase=16`); tiny stone eco (1 quarry), guard eco with Pikemen/Crossbows |
| 16 | **The Abbot** | Med | 30 / 30 | Euro Archers | **50 (+10)** | **Monks** / Euro Archers | 3× Catapult, 30 Raid | Balanced | 4 | Huge Monk swarms melt to Archers/Crossbows + Fire; weak castle defense |

---

## 2. Krarilotus's 7-Wolf / 1vMany Survival & Counter-Siege Doctrine

Surviving and winning **1v7 Wolves** (or extreme outnumbered skirmishes, e.g., 3k gold vs. 7× 40k Wolves) is the acid test of Stronghold Crusader mastery. Every rule below combines community 1v7 doctrine (popularized by Krarilotus's deep-dive guides and AI/UCP3 work) with **OpenSHC C++ verification**:

### Phase 1 — Opening Seconds & Compact Core Economy
1. **No sprawling empire:** Space is a liability when 7 enemies converge. Build a **tight, protected fortress core** around the Keep with Granary, Stockpile, and critical production tucked behind your main line.
2. **Instant Market Liquidity:** On low-gold starts, immediately convert non-essential surplus (starting food/excess stone beyond fortress needs) via exact `5/50/100/200` sell batches to fund core stone, wood, or early Fletchers/Tanners.
3. **Rapid Popularity Engine (Ale + Religion + Food):**
   - Get **1 Inn per 30 peasants** ASAP (`+200/wk` popularity = `+8/mo`) -> immediately unlocks high taxes (`+36 to +99g/mo` at P=60).
   - Keep popularity **`>= 95`** while staffing defenses so peasant spawn clock stays at max **`+40/tick`** (1 peasant every 50 ticks).
   - Remember **Fear Factor sign** (`computeDamageFearFactorBonus.cpp`): run **-5 Bad Things** only while safely booming (`150%–180%` output), and pivot to **+5 Good Things** (`+25%` Vanilla / `+40%` Ascension combat damage!) BEFORE overlapping Wolf waves make contact!

### Phase 2 — The 1vMany Fortress Architecture
1. **Double-Wall + Moat Kill Alley ("Open Funnel"):**
   - Surround vulnerable flanks with a continuous **moat** (blocks ladders, tunnelers, assassins, rams, siege towers).
   - Leave ONE heavily fortified, winding **kill alley** lined with **Pitch Ditches** and **Killing Pits** running parallel to your highest Square/Round Towers.
   - Keep an Archer beside a **Brazier** (`<=4` tiles away) on the wall to ignite Pitch (`75` dmg/tick, zero scatter) right as Wolf Swordsmen/Pikemen clump up!
2. **Great Towers (`BT_TOWER4` Square / `BT_TOWER5` Round, height `192`):**
   - Immune to Tunnelers (`UpdateTunneler.cpp`), high HP (`1,600–2,000` V / `2,000–3,600` A), and trigger the **1/3 uphill damage cutoff** (`startingHeight < targetZ - 30`) + **uphill scatter** against ground shooters!
   - **Rule of 1 Engine per Tower:** Mount **1 Tower Ballista** on front-facing Square/Round Towers to counter-snipe Wolf Catapults (`2,500` dmg), Trebuchets (`4,000` dmg), and Fire Ballistae (`2,000` dmg) at max range (`85` V / `68` A).
   - **Crossbow Core + Portable Shield Roof Screen:** Pack Crossbowmen (plus a splash of Archers for fast fire vs. engineers) on towers, and place **Portable Shields** (`height 90`, Ballista only deals `500` dmg!) along the front rim to absorb enemy Crossbow & Ballista counter-fire.
3. **Fire Discipline Against Wolf Fire Ballistae:**
   - Separate economic buildings with firebreaks and place **Wells / Water Pots** with unobstructed road access to critical building doors (Wells walk to doors, not an area aura!).

### Phase 3 — Counter-Siege & Systematic Elimination
1. **Counter-Snipe Siege First:** Never let 7 Wolves accumulate Trebuchets/Catapults unchecked. Manually focus Tower Ballistae on newly assembling Siege Tents/Trebuchets, or sortie **Horse Archers / Knights** between waves to wipe unprotected engineers.
2. **Starve & Bleed Economies:** Once stabilized, raid the nearest Wolf's **6 Quarries, Iron Mines, and outer farms** with mobile Horse Archers or shielded Crossbows. Cutting stone/iron shuts down his Swordsman/Crossbow/Trebuchet pipeline.
3. **Methodical 1-by-1 Dismantling:**
   - Do **NOT** aggro multiple castles at once. Target the closest or most exposed Wolf first.
   - Build a protected **Trebuchet battery** (`range 85 V / 68 A`, 75% zero length error) behind Portable Shields + Crossbow cover (keep `10` stone reserved per refill!).
   - Flatten his outer Square/Round Towers and Tower Ballistae from max range, burn his inner Crossbows/traps, breach, and finish the **Lord** with tightly stacked **Swordsmen / Macemen / Assassins** (never waste siege rocks trying to kill the 150,000 HP Lord at 50 dmg/rock!).
   - Eliminating the first 1–2 Wolves permanently breaks the overlapping wave pressure and flips the economy decisively in your favor.

### Phase 4 — 4-Corner FFA & 2v2 Principles (Selfaware-AI Doctrine)
- **Sandwich Lock (FFA):** When two neighbors threaten overlapping arrival windows, hold the central reserve at the minimax intercept point, defend with static Crossbow arcs, and NEVER commit deep offensive armies until one front closes.
- **Third-Party Finish (FFA):** Strike a wounded neighbor right after mutual attrition — before a rival can claim the breach — while keeping enough deterrence at home so the opposite player doesn't free-kill you.
- **2v2 Anchor + Aggressor:** Assign the safer-economy seat as Anchor (boom, kit/gold tribute via `GCT 113`, relief reserve) and the closer-lane seat as Aggressor (harass carriers, pin opposing relief).
