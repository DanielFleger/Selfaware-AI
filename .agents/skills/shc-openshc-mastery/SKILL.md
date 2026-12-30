---
name: shc-openshc-mastery
description: Stronghold Crusader (1.41 HD Vanilla & UCP3 Ascension) game mechanics, unit/building stats, castle/siege/AI-lord strategy, and OpenSHC C++ ground-truth verification via tools/shc_kb.py and docs/shc_corpus/. Always load before designing SHC AI policies, economy/combat/siege logic, UCP3 modules, or answering any Stronghold Crusader mechanics question.
---

# Stronghold Crusader & OpenSHC Ground-Truth Mastery

## Mandatory Rule — NEVER Guess SHC Facts From Memory

Before writing **any** Stronghold Crusader economy model, combat/counter heuristic, siege planner, castle layout logic, UCP3 patch, or answering a gameplay question:

1. **Query `tools/shc_kb.py` first** (`<200ms`, 100% offline):
   ```bash
   uv run python tools/shc_kb.py unit <name_or_id>       # Vanilla 1.41 & Ascension 1.2.0 stats + counters
   uv run python tools/shc_kb.py building <name_or_id>   # Costs, footprint, height, employees, HP, update .cpp
   uv run python tools/shc_kb.py mechanic <topic>        # Exact OpenSHC C++ formulas & wiki myth corrections
   uv run python tools/shc_kb.py search <query>          # Ranked search across OpenSHC, Lexicon, Wiki & UCP3
   uv run python tools/shc_kb.py openshc <regex>         # Fast ripgrep search across OpenSHC/src/OpenSHC
   ```
2. **Verify engine behavior in OpenSHC C++ (`S:\Projects\UCP\OpenSHC\src\OpenSHC`)** whenever precision matters.
3. **Never trust community wikis over OpenSHC C++.** Read `docs/shc_corpus/WIKI_VS_OPENSHC_CORRECTIONS.md` first — community guides contain major factual errors.

## Authoritative Knowledge Hierarchy (Highest -> Lowest)

1. **Live RAM probe / Active UCP3 balance config** (`ucp-config.yml` + `ascension_ai.json` / `rebalancer-1.1.9.zip`) — ground truth for the running match.
2. **OpenSHC C++ Decompilation** (`S:\Projects\UCP\OpenSHC\src\OpenSHC`, commit `9693bd15a`, binary SHA-256 `3BB0A8C1`) + `S:\Projects\UCP\OpenSHC-Tools-AI\canonical\openshc-facts.v1.json`.
3. **SHC Lexicon** (`S:\Projects\UCP\shc-lexicon\data\research\shc_wiki\`) — binary table dumps & empirical tick-by-tick measurements.
4. **Curated Corpus Cheat-Sheets** (`S:\Projects\UCP\Selfaware-AI-wt-unified\docs\shc_corpus\`):
   - `WIKI_VS_OPENSHC_CORRECTIONS.md` — 22 major wiki myths busted with `file:line` citations.
   - `01_ECONOMY_AND_POPULARITY.md` — popularity cycle, tax/bribe rounding, food, ale, religion, fear, production chains, market batch thresholds.
   - `02_UNITS_AND_COUNTERS.md` — full Vanilla 1.41 vs. Ascension 1.2.0 unit tables, damage pipeline, counters, shot cycles.
   - `03_CASTLE_DEFENSE_AND_SIEGE.md` — fortifications, `targetZ - 30` height cutoff, scatter, moats, tunnelers, ladders, siege engines, fire.
   - `04_AI_LORDS_AND_1VMANY_STRATEGY.md` — all 16 Vanilla AI lords (exact AIC parameters) + Krarilotus 7-Wolf / 1vMany survival & counter-siege doctrine.
   - `05_UCP3_CALENDAR_MODULES.md` — catalog of 62 modern UCP3 modules (`smarter-walls`, `improved-siegeengines`, `rebalancer`, etc.).
5. **Community Wikis** (`docs/shc_corpus/wiki_articles.json`, `UCP-Wiki`, `UnofficialCrusaderPatch-wiki`, `sourcehold-wiki`) — useful for tactics & lore; always cross-check numbers against levels 1–4.

## Top Engine Truths Every Model Must Respect

- **AI 60% Food Consumption (`processFoodConsumption` @ `0x00458AD0`):** Skirmish AI lords run `foodClockSpeed = pop * 180 / 100` vs. human `pop * 3`. Never apply the AI discount to a human/bot seat.
- **Market Sell Thresholds (`getSellResourceAmount.cpp`):** Buying is always **5**; selling scales by current stock: `<5 -> all`, `<50 -> 5`, `<100 -> 10`, `<200 -> 20`, `>=200 -> 50`.
- **Fear Factor (`recomputeAllFearFactors.cpp`, `computeDamageFearFactorBonus.cpp`):**
  - Divisor is **`1 + (P >> 4)`** (Vanilla).
  - Combat formula: **`floor(((fearFactorLevel + 20) * damage * 5) / 100)`**.
  - **Good Things (`+5`)** = **+25% combat damage** (`+40%` Ascension) & `+125/wk` pop, with worker breaks (`50%` prod).
  - **Bad Things (`-5`)** = **150% goods output** (`180%` Ascension; `+50%` skirmish boost on boosted goods -> `2.0x`/`2.3x`) & `-25%` combat damage (`80%` Ascension).
  - Does **NOT** apply to Lord melee, siege projectiles, building damage, fire, or HP.
- **Mill Mutex (`UpdateMiller.cpp:240-248`):** Only ONE miller grinds at a time (`300`-tick `outpostRelatedUnk4` lock); Wheat/Flour/Bread receive **NO** skirmish `+50%` bonus.
- **Height Cutoff (`processEntityDamageToUnit.cpp:335-344`):** Shooting **uphill** (`startingHeight < targetZ - 30`) cuts arrow/bolt/stone damage to **`/3`**, Ballista to **`/2`**, oil-carrying Engineer to **`/20`**, and introduces uphill scatter. Downhill has 0% scatter and full damage. (`reduce_height_advantage` in Ascension is **Extreme-only**, NOT active in SHC 1.41 HD!)
- **Siege & Lord Rules (`processEntityDamageToUnit.cpp`, `TryAcquireAmmunitionOrPlanToBuyStone.cpp`):**
  - Siege projectiles deal only **50 damage** to `UT_LORD` (out of 150,000 HP — never try to kill a Lord with catapults/ballistae!).
  - Ammo refill costs **10 `RT_STONE`** for **+20** stones Vanilla (**+10** Ascension).
  - Max **1** mounted Ballista or Mangonel per Square/Round Tower (`BT_TOWER4`/`BT_TOWER5`).
  - Diseased cow clouds deal **0** damage to units on walls, towers, gatehouses, or keeps.
- **Assassins (`UpdateAssassin.cpp`, `isTribeAllAssassins.cpp`):** Do NOT share Maceman stats (`1,500` arrow / `8,000` bolt dmg vs. Maceman `1,000` / `5,000`). Must be in a **pure-assassin** selection for wall climbing to activate.
- **Keep & Granary Drip (`UpdateKeepStoneKeep.cpp`, `UpdateGranary.cpp`):** Starting gold drips every 4th tick (`100`/`10`/`1` chunks); starting food only drips after a Granary is built.
- **Kill Matrix (`processUnitLossStatistic.cpp`):** `finalKillMatrix[lastEncounteredEnemy][victimOwner] += 1`; destroyed siege engines credit weighted loss for their **manning engineers only**.

## Strict L0 Fairness Reminder

Using this corpus teaches general engine physics and strategy — **never** read foreign treasury, inventories, hidden traps, unrevealed assassins, RNG state, or opponent AIC/AIV files inside a competitive bot policy.
