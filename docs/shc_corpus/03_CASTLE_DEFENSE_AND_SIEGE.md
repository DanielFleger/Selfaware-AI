# 03 — Castle Defense, Elevation, Moats & Siege Engineering (OpenSHC-Verified)

## 1. Fortification Specs (Vanilla 1.41 vs. Ascension 1.2.0)

| Structure (`BuildingType`) | Size | Height (`getBuildingHeightForBuildingID.cpp`) | Stone Cost (V / A) | HP (V / A) | Mounted Engine? | Tunneler-Vulnerable? |
|---|---|---:|---:|---:|---|---|
| **Lookout Tower** (`74`) | 3×3 | 296 (highest!) | 10 / 12 | 250 / 500 | No | **Yes** |
| **Perimeter Turret** (`75`) | 4×4 | 148 | 10 / 6 | 1,000 / 2,000 | No | **Yes** |
| **Defense Turret** (`76`) | 5×5 | 180 | 15 / 12 | 1,200 / 2,000 | No | **Yes** |
| **Square Tower** (`77`) | 6×6 | 192 | 35 / 25 | 1,600 / 2,000 | **Yes (1 max)** | **No (immune!)** |
| **Round Tower** (`78`) | 6×6 | 192 | 40 / 40 | 2,000 / 3,600 | **Yes (1 max)** | **No (immune!)** |
| **Small Stone Gatehouse** (`46`) | 5×5 | 128 | 10 / 10 | 1,000 / 1,500 | No | No (undermined via walls) |
| **Large Stone Gatehouse** (`45`) | 7×7 | 128 | 20 / 18 | 2,000 / 3,000 | No | No |
| **Drawbridge** (`49`) | 5×5 | — | 10 wood | 100 / 100 | No | Bridges a moat |
| **High Stone Wall** (`M_MAPPER_WALL=25`) | 1×1 | 98 | 1 stone/tile | Wall HP | No | **Yes** |

- **Repair vs. Rebuild:** Demolishing returns `floor(cost * 50 / 100)` stone. A heavily damaged Small Gatehouse (10 stone) or Perimeter Tower can sometimes be replaced cleanly once safe, whereas Square/Round Towers should be repaired (`GCT_REPAIR_TOWER = 68`) when stone is available.
- **No Building Rotation:** Buildings cannot rotate in Vanilla SHC 1.41. Entrances can only be steered indirectly by blocking default entrance tiles with adjacent walls/structures.

## 2. Elevation, Scatter & The `targetZ - 30` Rule (`processEntityDamageToUnit.cpp:335-345`)
- **The 1/3 Uphill Cutoff:** Whenever `projectile.startingHeight < projectile.targetZ - 30`, incoming damage is cut to:
  - **`/3`** for Arrows, Crossbow Bolts, and Sling Stones (tripling effective HP of tower defenders!)
  - **`/2`** for Tower Ballista / Fire Ballista bolts
  - **`/20`** against an Engineer carrying a Boiling Oil pot (`resourceToDeposit != 0`)!
- **Asymmetric Scatter (`Ergebnis_Streuung.md`):**
  - Shooting on flat ground or **downhill** has **0% random scatter**.
  - Shooting **uphill** adds scatter probability `heightDiff / 300` (`1.5×` above 75 height, capped at 280): at +100 height, **50% of enemy shots scatter**!
- **Arrow Arc & Line-of-Sight:**
  - Arrows fly on deterministic ballistic parabolas (`dist = speed * cos(a) * t / 4`).
  - Within `<= 8` tiles on flat ground, arrows stay below height 42 and hit the front line. At `>= 15` tiles, arrows fly over intermediate tiles (height `68..182`) and only intersect units near the shooter or target.
  - **Portable Shield Stack:** Portable Shields have height `90` (more than double infantry `42`) and halve incoming missile damage (`_damage /= 2`), plus Ballista bolts deal only `500` dmg (`1,000` A). Stacking Portable Shields on front tower edges or directly over Crossbowmen absorbs huge enemy volleys!
- **Extreme-Only Mod Caveat:** `reduce_height_advantage: true` in `ascension_ai.json` does **NOT** apply in standard *Stronghold Crusader 1.41 HD* — full 1/3 uphill advantage remains active!

## 3. Moats, Kill Alleys & Traps
- **Moat Hard-Counters:** A continuous 1–2 tile wide moat completely blocks **Assassins, Laddermen, Tunnelers, Battering Rams, Siege Towers, and melee** until filled.
- **Moat Progress (`advanceMoatDigProgress.cpp` / `removeMoat.cpp`):** Digging runs `0 -> 4` work cycles; filling decrements `4 -> 0`. Dig with **Slaves (5g)** or **Spearmen (8g)**; protect diggers with Crossbows + Portable Shields.
- **Kill-Alley ("Maze Moat") Design:**
  - Never wall yourself in with zero open path if facing massive AI waves without counter-siege; AI troops path toward an **open/reachable kill alley** lined with double walls, Crossbow towers, Killing Pits (`6` wood V / `4` wood A), and **Pitch Ditches** (`1` pitch = 1 tile V / 2 tiles A).
  - Place an **Archer + Brazier** within 4 tiles on a wall/tower overlooking the Pitch Ditch; igniting pitch has **0% scatter** and creates stage-3 fire dealing **75 dmg/tick** (melting even 25k–40k HP Swordsmen in seconds!).
- **Caged War Dogs (`BT_DOGCAGE = 99`):** Release dogs automatically (or manually) to shred unarmored raiders/Assassins; dogs have 20k HP in Ascension (`dog_trigger_threshold: 16`).

## 4. Siege Breaking & Counter-Siege Engineering
1. **Counter-Siege Priority #1 — Tower Ballistae:** Mount **1 Tower Ballista** on each front Square/Round Tower (`range 85 V / 68 A`). Ballistae deal **20,000 dmg** to Rams/Siege Towers, **4,000** to Trebuchets, **2,500** to Catapults, and **10,000** to infantry (zero friendly fire). Manually focus enemy Trebuchets/Catapults the instant they assemble!
2. **Trebuchets vs. Catapults:**
   - **Catapult (`2` eng, range `75 V / 57 A`):** Mobile, cheaper, shoots 20 rocks (10 A), **overshoots ~4 tiles** on average — aim slightly short of walls/towers.
   - **Trebuchet (`3` eng, range `85 V / 68 A`):** Immobile, highest structural DPS (`3×` catapult direct+collateral damage in Vanilla!), 75% zero longitudinal error — park behind your own walls/shields to flatten enemy Great Towers out of Archer reach.
   - **Ammo Logistics:** Always reserve **10 `RT_STONE` per refill** (`+20` ammo V / `+10` A). Never sell earmarked stone during a siege!
3. **Cow Biological Warfare (Exact Rule):** Diseased cow clouds deal `400/200/150` dmg to ground units (reduced to `80/60/40%` by 1/2/3+ Apothecaries) and **ZERO damage to units standing on walls, towers, gatehouses, or keeps** (`processEntityDamageToUnit.cpp:69-100`). Lob cows at enemy **village economies, campfires, and ground armies**, NOT towers!
4. **Breach Methods Compared:**
   - **Assassins:** Pure-assassin group ONLY (`isTribeAllAssassins`), scale unmoated walls, capture Gatehouse, flood melee through open gate. Countered by moats, outer low-wall skirt, and Crossbow towers.
   - **Tunnelers:** Automatically target nearest unmoated wall or small tower (1–3). Immune to arrows underground. Countered by moats and Square/Round Towers.
   - **Ladders + Macemen:** Cheapest breach against unmoated walls; Laddermen take `/4` arrow damage while carrying ladders. Suppress wall defenders with Crossbows so ladders aren't pushed off.
   - **Battering Ram / Siege Tower:** Highest HP (`150k V / 500k A`), requires 4 Engineers; escort with Portable Shields and suppress Oil Smelters/Fire Throwers/Tower Ballistae first!

## 5. Fire & Firefighter Physics
- **Damage per tick:** `37` (Fire Thrower) / `75` (building/pitch fire) on regular troops; `12 / 25` on Lord; `5 / 10` on Fire Throwers; `0 / 1` on Firefighters. First tick of a new fire deals full `75/112`.
- **Well & Water Pot Mechanics:** Firefighters physically walk to a **burning building's entrance** (`UpdateFireWatch.cpp`) — they are NOT an aura, and they CANNOT extinguish burning ground pitch. Build firebreaks between economy clusters and keep Well-to-building roads clear!
- **Forest Fire Chain:** Igniting a mature tree (types 1–4, stage ≥3) spawns up to **8 stage-2 fires** simultaneously — devastating against clustered enemy Woodcutter huts!
