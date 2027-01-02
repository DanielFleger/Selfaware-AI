# 01 — Economy, Popularity & Production Chains (OpenSHC-Verified)

All equations below are verified against `OpenSHC` 1.41 HD (`3BB0A8C1`) and `Ascension-AI-Balance-1.2.0` (`rebalancer-1.1.9`).

## 1. Time & Calendar Constants
- **1 day** = 50 ticks | **1 week** = 200 ticks | **1 month** = 800 ticks (4 weeks) | **1 year** = 9,600 ticks.
- Popularity is stored in **hundredths** (`0..10000`, UI shows `value / 100`, report shows `(weekly * 4) / 100` = monthly change).
- Weekly update runs every 200 ticks (`updatePopularity.cpp:24`); peasant spawn clock runs **every tick** (`processSingleTimeTick.cpp`).

## 2. Popularity Components (Weekly Hundredths: Vanilla vs. Ascension)

| Factor | Vanilla 1.41 (`updatePopularity.cpp`) | Ascension 1.2.0 (`ascension_ai.json`) | Key Rule |
|---|---|---|---|
| **Rations (None/Half/Norm/Extra/Dbl)** | `-200 / -100 / 0 / +100 / +200` | `-250 / -125 / 0 / +125 / +250` | Empty granary = `-200` (`-250` A), variety = `0` |
| **Food Variety (2 / 3 / 4 types eaten)** | `+25 / +50 / +75` | `+25 / +75 / +125` | Counts `foodTypesCurrentlyEaten`, not idle stock |
| **Ale Coverage (25/50/75/100%)** | `+50 / +100 / +150 / +200` | Piecewise linear `[20,40,80,100]` × `[3,2,2,1]` floored to 25 (max `+200`) | `coverage = min(100, workingInns * 3000 / P)` -> **1 Inn per 30 pop** |
| **Religion Blessed (25/50/75/95%)** | `+50 / +100 / +150 / +200` | Piecewise linear `[20,56,61,92]` × `[2,2,3,4]` floored to 25 (max `+250`) | Blessing lasts **8,000 ticks** (10 mo); priest radius `< 41` tiles |
| **Church / Cathedral Owned** | `+25` / `+50` (once each!) | `+30` / `+45` (once each!) | Does **NOT** stack with multiple churches/cathedrals |
| **Fear Factor (`-5..+5`)** | `level * 25` (`-125..+125`) | `[-175,-125,-75,-50,-25,0,+50,+100,+125,+150,+175]` | `divisor = 1 + (P >> 4)` Vanilla (`ceil(P/16)` Ascension) |
| **Crowding (`<=100/120/140/160/180/>180`)** | `0 / -50 / -100 / -150 / -200 / -250` | Same | Add Hovels (`+8` pop each) before crowding hits |
| **Fair / Marriage / Jester** | `+400` / `+200` / `+50` | Same | Event/carnival boosts |

### Taxation Table (Levels `0..11`)

| Index | Vanilla Pop/wk | Vanilla Gold/pop/mo | Ascension Pop/wk | Ascension Gold/pop/mo |
|---:|---:|---:|---:|---:|
| 0 | +175 | -1.00 | +225 | -1.50 |
| 1 | +125 | -0.80 | +125 | -0.50 |
| 2 | +75 | -0.60 | **+25 (neutral)** | **0.00** |
| 3 | **+25 (neutral)** | **0.00** | -25 | +0.25 |
| 4 | -50 | +0.60 | -75 | +0.50 |
| 5 | -100 | +0.80 | -125 | +0.70 |
| 6 | -150 | +1.00 | -200 | +1.00 |
| 7 | -200 | +1.20 | -275 | +1.30 |
| 8 | -300 | +1.40 | -375 | +1.65 |
| 9 | -400 | +1.60 | -500 | +2.00 |
| 10 | -500 | +1.80 | -750 | +2.75 |
| 11 | -600 | +2.00 | -1000 | +4.00 |

### Peasant Spawn Clock (Skirmish)
- Clock runs `0..4000`, resets to `2000` on spawn (`>=4000`) or departure (`<=0`, stops at 4 workers+peasants).
- Max **24 idle peasants** at campfire (`determinePeasantSitPosition.cpp`).
- **Vanilla increments (`pop // 500`, 0..20):** `[-8,-6,-5,-4,-3,-3,-2,-2,-1,-1 | +10,+12,+14,+16,+20,+24,+28,+32,+36,+40,+40]`.
  - At `50–54` pop: `+10/tick` -> 1 peasant every **200 ticks** (from reset 2000).
  - At **`95–100`** pop: `+40/tick` -> 1 peasant every **50 ticks** (4x faster!).
- **Ascension increments:** `[-40,-20,-10,-8,-6,-5,-4,-3,-2,-1 | +5,+8,+12,+16,+20,+24,+28,+32,+36,+40,+40]` (steeper penalties below 50, slower at 50–64).

## 3. Food Consumption & Ale Economics
- **Food Consumption (`processFoodConsumption` @ `0x00458AD0` — derived from `shc-lexicon` / binary analysis; pinned OpenSHC declares the symbol without the full function body):**
  - `foodClockSpeed = pop * 3` (Human) vs **`pop * 180 / 100` (Skirmish AI = 60% of human, per `shc-lexicon` / binary analysis of `0x00458AD0`)**.
  - Multipliers: None `0`, Half `/2`, Normal `×1`, Extra `×3/2`, Double `×2`.
  - Consumes 1 food when `foodClock > 15000` (rotating Bread -> Cheese -> Meat -> Apples).
  - Human Normal monthly burn = `800 * 3 * P / 15000 = 0.16 * P` food/month (e.g., 60 pop = **9.6 food/month**).
- **Ale Burn (`UpdateInn.cpp`, `updateAleRate.cpp`):**
  - Every staffed Inn burns 1 flagon every `aleRate = 36` ticks.
  - 1 barrel = **160 flagons** Vanilla (`5,760` ticks = **7.2 months**) or **120 flagons** Ascension (`4,320` ticks = **5.4 months**).
  - **Best ROI in SHC:** 2 Inns cover 60 pop for `+200/wk` (`+8/mo`) popularity -> enables +3 tax tiers (`+36 to +72g/mo`) for ~0.3 barrels/month!

## 4. Fear Factor: Economy vs. Combat Tradeoff
- **Bad Things (`-5`, e.g., Gallows/Dungeons):**
  - Vanilla: `150%` productivity (+`50%` skirmish bonus = **`2.0×`** goods on boosted chains!), `-125/wk` popularity, `75%` combat damage.
  - Ascension: `180%` productivity (`2.3×` boosted), `-175/wk` popularity, `80%` combat damage.
- **Good Things (`+5`, e.g., Gardens/Statues/Maypoles):**
  - Vanilla: **`125%` combat damage**, `+125/wk` popularity, `50%` productivity (breaks).
  - Ascension: **`140%` combat damage**, `+175/wk` popularity, `60%` productivity.
- **Switching cost:** Going from `-5` to `+5` at `P=60` requires deleting 20 Bad Things AND building 20 Good Things (`40` actions) BEFORE the weekly tick preceding combat!

## 5. Production Chains, Deliveries & Market Prices

| Resource | Vanilla Base Delivery | Skirmish Bonus (V / A) | Vanilla Buy / Sell (per 5) | Ascension Buy / Sell (per 5) | Key Engine Bottleneck |
|---|---:|---|---|---|----|
| **Wood** | 12 | Yes / Yes | 20 / 5 (4g / 1g ea) | 15 / 5 (3g / 1g ea) | Only tree types 1–4, stage `<4`, 3 huts around 1 big tree (~54 wood) |
| **Stone** | 8 | **Yes / No** | 70 / 35 (14g / 7g ea) | 70 / 35 (14g / 7g ea) | Quarry dispatches Ox at **8 raw blocks**; place Ox Tethers beside Quarry |
| **Iron** | 1 (A: 2) | **Yes / No** | 225 / 115 (45g / 23g) | 270 / 135 (54g / 27g) | Slow ~6,500-tick startup; miner + carrier pair |
| **Pitch** | 1 | Yes / Yes | 100 / 50 (20g / 10g) | 200 / 75 (40g / 15g) | Requires marsh tile; high value in Ascension |
| **Apples** | 3 | Yes / Yes | 40 / 20 (8g / 4g) | 40 / 15 (8g / 3g) | Fastest food startup (~2,300 ticks); 10×10 fertile farm |
| **Cheese** | 3 (A: 4) | Yes / Yes | 40 / 20 | 55 / 30 | Dairy Farm (10×10); Tanners compete for the same cows! |
| **Meat** | 6 | Yes / Yes | 40 / 20 | 40 / 15 | Only build Hunters when `UT_ANTELOPESHDEER (44)` exists on map |
| **Wheat / Flour / Bread** | 2 / 1 / 8 | **No / No** | W 115/40, F 160/50, B 40/20 | W 115/50, F 145/75, B 40/20 | **Mill single-grinder mutex** (`300` ticks); 1 Mill ≈ 3–4 Wheat Farms ≈ 6–8 Bakeries |
| **Hops / Ale** | 2 / 1 | Yes / Yes | H 75/40, A 100/50 | H 180/90, A 240/120 | Hops takes ~7,000 ticks for first crop; huge Ascension export value |
| **Bows / Crossbows** | 1 / 1 | Yes / Yes | 155/75, 290/150 | 180/90, 270/150 | Fletcher uses 2 wood (bow) / 3 wood (xbow); high gold/worker |
| **Spears / Pikes** | 1 / 1 | Yes / Yes | 100/50, 180/90 | 90/45, 180/90 | Poleturner uses 1 wood (spear) / 2 wood (pike) |
| **Maces / Swords** | 1 / 1 | Yes / Yes | 290/150, 290/150 | 300/150, 350/155 | Blacksmith uses 1 iron; profitable ONLY from local iron, NEVER imported iron! |
| **Leather / Metal Armor** | 1 / 1 | Yes / Yes | 125/60, 290/150 | 160/60 (deliv 2), 400/180 | Armourer uses 1 iron; Tanner consumes Dairy Farm cows |

### Market & Storage Laws
1. **Sell Batches (`getSellResourceAmount.cpp`):** `<5` sells all; `5..49` sells **5**; `50..99` sells **10**; `100..199` sells **20**; `>=200` sells **50**.
2. **Buy Batches (`ProcessBuyOrSell.cpp`):** Always **5** units. Fails silently if stockpile/granary/armory has no free tile!
3. **Demolition Refund:** `floor(cost * 50 / 100)` per resource; lost if storage is full.
4. **Stockpile Relocation Trick:** Spend initial wood before demolishing an empty Stockpile (`0` cost) to relocate closer to wood/stone/iron; demolishing a non-empty Stockpile **destroys all stored goods**!
5. **Allied Tribute / Goods Transfer (`GCT_SEND_PLAYER_TO_PLAYER_REQUEST = 113`, `SendPlayerToPlayerRequestOrResponse.cpp`):** `Param0 = 2` dispatches `ProcessAllyGoodsRequest(receiver, resourceType, amount, sender)`. `RT_GOLD (15)` transfers directly (clamped to sender's gold); physical goods invoke `processResourceGain` / `processResourceLoss` so overflow above the receiver's free storage is lost silently. The engine handler does not check team membership — callers/bridges must enforce ally-only checks (Fairness F3) and verify receiver storage capacity before sending.
