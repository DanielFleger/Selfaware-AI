# Unified AI Framework, Balance-Agnostic Mind/Hand, League & Toolkit Blueprint

> **Synthesized from 5 OpenSHC-grounded NEON Strategic Audits (`STRAT-NEON-1`..`5`) + 5 Wave-1 Performance/Architecture Audits (`NEON-1`..`5`), cross-referenced directly against `OpenSHC` (SHC 1.41 C++), `Selfaware-AI`, `AgeOfTrashcan`, `MarjapussiAI`, `AI-Toolkit`, `VillageStudio`, `rebalancer-1.1.9`, `Ascension-AI-Balance-1.2.0`, and `ucp_startResources-1.0.3`.**

---

## 1. Bigger-Picture North Star & Core Architectural Laws

1. **Zero Game Slowdown (Hard Performance Law & Realistic Game-Thread Budget):**
   - Never add per-tick Lua detours (`goodsDetoursInstall`/`goldHooksInstall`), per-tick disk reloads (`checkLogic()`), cross-tick mutable Lua terrain caches, or synchronous polling loops (`Hands.halt()` 150-peek loop, `Press` 480-peek storms).
   - Game-thread budget: target **`p99 < 0.2 ms` per game tick** on the main thread (eliminating per-tick full `eye.json` disk rewrites via delta/shared-memory/ring-buffer snapshots), with Tick-0 balance probing running **once (<5 ms)** and all micro/tactical optimizations reducing bridge round-trips (`unit_snap`, `GCT_UNIT_STANCE`, `MatchCache`, delta `wegkarte`).
2. **OpenSHC as Authoritative Ground Truth (Zero Weak Self-Auditing):**
   - Every engine formula, memory VA (`SHC_3BB0A8C1`), command opcode (`GCT_*`, `UIT_*`), struct layout (`PlayerData`, `BuildingsState`, `MapAndTimeState`), and combat rule is derived from compiler-verified `OpenSHC` C++ sources and emitted into a single provenance-pinned `openshc-facts` package â€” eliminating 5-way table drift across `Selfaware-AI`, `AI-Toolkit`, `VillageStudio`, and `shc-lexicon`.
3. **Shared Knowledge, Distinct Declarative Minds (AoT Lesson #1 + Marjapussi Gate):**
   - *"Whatever is shared must be knowledge, never a decision."*
   - *"Every authored trait/knob in `ai.json` must change at least one decision on canonical fixtures (CI-enforced; zero dead knobs)."*
4. **Fairness by Construction (`docs/FAIRNESS.md`):**
   - L0 `SeatView` structurally strips hidden enemy goods (`F4`), enemy destinations/internal AI rules (`R3`, `F5`), hidden assassins (`>20` tiles), un-triggered killing pits/pitch (`F12`), and enemy internal counters (`R4`) before L1â€“L4 ever run; own internal counters remain permitted (`F8`), and raw developer measurements remain unrestricted (`Messen ist nicht Lesen`).
   - Difficulty scales **calculation depth (`WitsProfile`: Casual / Standard / Tactician / Nemesis)** â€” never gold cheats, food cheats, or hidden reads.
5. **Balance-Agnostic First Principles (Vanilla 1.41 + Ascension AI Balance + Any UCP3 Rebalancer Mod):**
   - Zero hardcoded Vanilla prices, tax levels, delivery loads, unit costs, or fixed wood openings (`growth.py:100`, `economy.py:88`, `army.py:130`, `ground.py:62`). Every economic and military decision derives from Tick-0 live probed `LiveRuleset` + `balance_fingerprint`.
6. **Rigorous Multi-Balance Evaluation (Anti-Overfit & Anti-Homogenization):**
   - All hillclimbing & league matches run strictly on `art=1 (Normal) + gold=3 (noAdvantage)` (avoiding the hidden `120%â€“250%` tax-cheat multiplier in `calculateTaxIncomeForPlayer.cpp:11-30`, and explicitly overriding `logik.lua:3480`'s default `ausgleich = 2` / `logik.lua:3491` team overwrite with post-init Tick-1 validation of advantage, teams, resources, and ownership).
   - Freeze cross-match learning during evaluation, isolate worker experience, pair map/seed/resources/lineups with corner/teammate rotations, score 2v2 team outcomes separately from 4p FFA placements, enforce deterministic observation cadence, apply **offline pre-screening + sequential early-stopping (`SPRT` / Bradley-Terry CI pruning)** before `N >= 40` paired gauntlets, enforce per-balance minimum floors alongside joint Vanilla + Ascension fitness, reserve unseen holdout maps/balances for promotion, and apply JSD diversity gating only after competitive viability is established.

---

## 2. Unified 5-Layer Mind & Hand Architecture

```text
  OpenSHC / Bridge (villagestudio logik.lua + eye.lua)  â”€â”€â–º  .snapshots-*.jsonl.gz (dev replay only)
        â”‚
        â–¼
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ L0: OBSERVATION & EXECUTABLE FAIRNESS GATE  (ai/observe/)                    â”‚
â”‚   SeatView(session, epoch, tick, seat) filtered by FairnessProfile (F1â€“F12)  â”‚
â”‚   Strict team-only TeamBoard[team_id]; zero cross-team board/learnt leaks!   â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
        â”‚
        â–¼
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ L1: OPENSHC PHYSICS & TICK-0 LIVE BALANCE CORPUS  (ai/corpus/, ai/facts.py)  â”‚
â”‚   LiveRuleset probed once at Tick 0 (<5 ms, batched peek + 0xE8/0xE9 hops):  â”‚
â”‚   costs[110], housing[110], employees[110], storage[26], buy[26]/sell[25],   â”‚
â”‚   startGold[3][5][2], noRush[5] (RenderingDefinedData.hpp:170-176),          â”‚
â”‚   peasantClock[21], unitCosts, tax/food/beer/religion/fear, baseDelivery.    â”‚
â”‚   Emits separate (layout_fingerprint, balance_fingerprint) + UnitTaxonomy.   â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
        â”‚
        â–¼
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ L2: INVALIDATION-SAFE LAZY CONCEPT & BELIEF STORE  (ai/mind/store.py)        â”‚
â”‚   Provenance-tagged (PROVEN / ESTIMATE / UNKNOWN), narrow dep invalidation:  â”‚
â”‚   1. threat_assessment  2. economy_roi (+ Fear/Religion/16 chains)           â”‚
â”‚   3. castle_vulnerability (sector graph + tower/stair/gate/fire exposure)    â”‚
â”‚   4. opportunity_windows (raid / snipe / breach / counter-timing / FFA)      â”‚
â”‚   5. opponent_beliefs (Bayesian posture, comp_profile, eco_est, hazard_mem)  â”‚
â”‚   6. ally_need (proactive ETA intercept, 2v2 hammer-anvil, F3 tribute)       â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
        â”‚
        â–¼
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ L3: DECLARATIVE CHARACTER MIND & MULTI-ACE PORTFOLIO  (ai/mind/ + ai.json)   â”‚
â”‚   Compiled from ai/<char>/ai.json v2 + executable ai/catalog/*.json:         â”‚
â”‚   - WitsProfile (Casual / Standard / Tactician / Nemesis)                    â”‚
â”‚   - Multi-Ace Strategy State Machine (hysteresis + dwell + crisis preempt)   â”‚
â”‚   - Soft Role Affinities, Risk Quantiles, Eco Shadow Price lambda(G, t)      â”‚
â”‚   - 5 Distinct Personalities: eco_boomer, assassin_raider, siege_fortress,   â”‚
â”‚     sovereign (all-rounder), quartermaster (2v2 support)                     â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
        â”‚
        â–¼
â”Œâ”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”
â”‚ L4: ACTION ARBITRATION, LEDGER & OPENSHC HAND  (ai/execute/, ai/hands/)      â”‚
â”‚   Unified Planner + ActionLedger (gold/wood/stone/peasant/actor leases)      â”‚
â”‚   Full SHC Hand: zuschuetten (UIT=7), stance (GCT=70), rally (GCT=71),       â”‚
â”‚   gate/drawbridge (45/37), perpendicular stairs (27), attached towers,       â”‚
â”‚   Euro barracks + workshop switch (33), siege tents/tower ballistas (42/72)  â”‚
â”‚   + mandatory boulder reload (GCT=86), batched unit_snap (0 polling lag!).   â”‚
â””â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”˜
```

---

## 3. Critical OpenSHC Findings & Immediate High-Impact Fixes

### 3.1 Balance-Agnostic Economy (`STRAT-NEON-1`)
- **Ascension Neutral Tax Bug:** `economy.py:88` hardcodes `NO_TAX = 3` (`+0.25/wk`), whereas Ascension shifts neutral tax to **`2`** (level `3` drains `-0.25/wk` and taxes `0.25g/head/mo`, stalling openings!).
- **Opening Wood Deadlock:** `growth.py:100` hardcodes 99-wood Vanilla `OPENING` (`4 Hovels, 10 Huts, 7 Apples`), which costs **131 wood** in Ascension and breaks `0k` gold starts.
  - **Fix:** Replace static `OPENING` with continuous marginal-ROI + capital-shadow-price $\lambda(K,t)$ using live `buildingCosts`, `startResources`, `noRushTicks`, and `LiveRuleset` â€” automatically adapting across **0k, 2k, 3k, 10k** starts and **Vanilla vs Ascension**.
- **Missing Production Chains & Iron-Cost Block:** `works.py:86-98` covers only 8 of 16 chains (omitting `DAIRY_FARM`, `HUNTER`, `BLACKSMITH`, `ARMOURER`, `TANNER`, `PITCH_RIG`, `PIKES`) and `ai/run.py:4795` rejects buildings costing iron/pitch (blocking Ascension Blacksmith/Armourer).
- **Dynamic Fear Factor (`ai/brain/fear.py`):** Currently zero Fear Factor logic â€” forfeiting `+33%` to `+80%` industrial output (`-5` fear) and `+25%` to `+40%` combat damage (`+5` fear pivot)!
- **Exact OpenSHC Chain Mechanics:**
  - `UpdateMill.cpp:47-62`: 300-tick single-grinder mutex (~2.4 flour/mo cap, unaffected by fear) â†’ flow-balanced Wheat:Mill:Bakery ratio (`1:1:2` at F0 â†’ `2:3:6â€“7` at F-5), Mill adjacent to Stockpile.
  - `ComputeGoodsProduced.cpp`: Wheat & Baker have `boost=FALSE` (no +50% skirmish bonus); Ascension disables Stone's `skirmishBonus` (`8/trip` at F0 â†’ needs `3â€“4` oxen/quarry) and enables Iron double-pickup (`2.0/trip` at F0, `3.6` at F-5).
  - Multi-Food Buy-5 Variety Arbitrage (`+25/+75/+125` in Ascension) + Religion/Chapel ROI (`UpdatePriest.cpp`: 8000-tick bless duration, `~65â€“85` citizens/priest).
- **Balance-Fingerprinted Yield Learning:** Replace broken `instance:exe_bytes` keying in `worths.jsonl` with `(physics_fingerprint, balance_fingerprint)` + fear/distance-normalized physical trip-rate Empirical-Bayes shrinkage onto OpenSHC worker-cycle priors (with raid/storage-block gating).

### 3.2 Tactical Hand, Micro & 2v2/FFA (`STRAT-NEON-3`)
- **3-Line Bridge Hotfix Unlocks Moat Filling:** `sappers.py`, `breach.py`, and `hands.py:217,502` already emit `"zuschuetten"`, but `logik.lua:2639-2750` omits `a.zuschuetten` (`UIT_FILL_MOAT = 7`).
- **Stance & Native Waypoints (`GCT_UNIT_STANCE = 70`, `GCT_UNIT_EXTEND_RALLY_POINT = 71`):** Setting `USE_STAND_GROUND (0)` on tower/wall/gate/keep defenders stops `moveToFreeTileNearby` idle wandering, eliminating `Press.keep_together` command spam AND stopping stealth assassin gatehouse captures (`updateGateDrawBridgeOpenCloseLogic.cpp:31-294`).
- **Why `castle.py` Stairs & Towers Matter (20Ã—â€“45Ã— Ranged Multiplier):**
  - Stairs (`M_MAPPER_STAIR = 27`, `validateWallBuildPath.cpp:80-95`): must start 1 tile inside the wall and drag **perpendicularly inward ~5 tiles**.
  - Towers (`placeTower.cpp`) NEVER call `createClimbData` â€” every garrisonable Square/Round tower MUST attach to a gatehouse or stair-connected wall with no crenellations on the door tile.
  - Uphill ranged fire suffers up to `93.3%` scatter (`prepareProjectileTarget.cpp:67-115`) AND `1/3` damage (`processEntityDamageToUnit.cpp:328-337`) while downhill fire has `0%` scatter!
- **Full Siege Pipeline + Mandatory Stone Reload (`GCT_UNKNOWN_86 = 86`):** Confirmed in OpenSHC `MenuItemActionHandler_General_ToolbarButtonPressed.cpp:348-373` (needs `>= 10` stone; `Param0 = unitID, Param1 = 0` for single engine or `Param0 = tribeID, Param1 = 1` for selected tribe). Tower Ballistas (`GCT_SIEGE_TENT = 42`, 85-tile range) shred enemy siege (`20,000` dmg to rams/siege towers).
- **European Roster + Workshop Switching (`GCT_UNKNOWN_33 = 33`):** `euroRecruit` already works via `GCT_RECRUIT_UNIT = 31`; enforce fairness F2 gate (`BT_BARRACKS` + `BT_ARMOURY` + `BT_STABLES` for Knights) before recruiting.
- **Zero-Slowdown Protocol:** Replace `Hands.halt()` 150-peek polling and `Press` 480-peek bursts with single batched `unit_snap`, O(k) selection clear, per-seat `angriffSchlange`, and `ActionLedger` receipt/reservation unification.
- **2v2 & 4-Corner FFA Brain:** Proactive ETA-based ally relief (including ranged/cavalry), Hammer & Anvil pinning, F3 allied resource transfers (`GCT = 113`), FFA threat/inactivity target scoring, sandwich castle-first lock, opportunistic wounded-lord finishing, and Lord-HP-scaled `lordschutz` invariants.

### 3.3 Declarative Mind, Wits Tiers & Safe 3-Tier Learning (`STRAT-NEON-2`)
- **Active Multi-Seat Bug to Fix Immediately:** `ai/run.py:7028,7080` passes one shared mutable `learnt` list to every seat (opposing SamurAI seats leak calibration mid-match!), and `Seats.glance()` (`ai/run.py:6472`) peeks across enemy teams.
- **3-Tier Poison-Proof Learning:**
  - *Tier 1 (In-Match, Ephemeral, Seat-Isolated):* Bayesian `opponent_beliefs` (posture + observed unit comp â†’ L1 dynamic counter-recruiting), Empirical-Bayes chain yield, post-trigger hazard/breach memory, bounded combat residual EMA.
  - *Tier 2 (Cross-Match, Atomic Match-End Commit):* Scoped by `(balance_fingerprint, ruleset, map_archetype, model_version, context_bucket)` with shrinkage `n_0 = 5`, sample cap `N_max = 50` (damped EMA), winsorization `Â±3Ïƒ`, excluding cheat/aborted matches.
  - *Tier 3 (Offline Quality-Diversity League Evolution):* Evolves ONLY `ai.json` traits within character-identity bounds, enforcing JSD niche separation (`INTER_JSD_HARD = 0.14`, `INTER_JSD_SOFT = 0.22`), `N >= 40` paired multi-map matches, and monotonic difficulty ladder (`Nemesis > Tactician > Standard > Casual`).

### 3.4 Unattended Multi-Balance Hillclimbing & League Harness (`STRAT-NEON-4`)
- **Two Verified UCP 3.0.8 Base Installs Built:**
  - `S:\Projects\UCP\Hillclimb-Vanilla` (UCP 3.0.8 + `timeprovider 0.1.0` + `o_onlyai` + `o_gamespeed` + 43 Vanilla-Retraced maps / 114 total + NEON-ENG-1 bridge + `Selfaware-AI 0.2.0` + `0k/2k/3k/10k` fair `noAdvantage` presets).
  - `S:\Projects\UCP\Hillclimb-Ascension` (identical + `rebalancer 1.1.9` + `Ascension-AI-Balance 1.2.0` with verified `population.gathering_rate_skirmish` and 0 deprecated keys).
- **Hidden Tax-Cheat Eliminated:** All matches strictly run `art=1 (Normal) + gold=3 (noAdvantage)`; zero-restart `cmd.startGold` (or `ucp-config.gold-{0k,2k,3k,10k}.yml`) switches gold cleanly with Tick-1 `eye.json` integrity check.
- **Native UCP 3.0.8 Parallel Workers:** `--ucp-no-security --ucp-allow-multiple-instances --ucp-game-data-path <worker>/userdata` + asset directory junctions (~150 MB/worker) + adaptive Tempo Governor (`p95(ticks_per_look) <= 25`) + 5-condition match-end/stalemate/hang/crash detector (`eye.lua`: `game_over`, `alive`, `lord_killed_by`, `troops_lost`, `troops_killed`, `last_month_tax`).
- **4-Division League Ladder:** Div 1 Vanilla Foundry â†’ Div 2 Calendar/UCP2 Enhanced â†’ Div 3 Community/Tournament Bosses â†’ Div 4 Champion Hall-of-Fame & Sibling Personalities, scored via online/MLE Plackett-Luce (`1v1 + 2v2 + 4p FFA`) + 1,000Ã— paired-block bootstrap CIs + Balance-Agnostic harmonic/mean composite fitness.

### 3.5 Human AI-Creation UX, `openshc-facts` & Toolkit Unification (`STRAT-NEON-5`)
- **Single Source of Truth (`openshc-facts` in `OpenSHC-Tools-AI`):** Provenance-pinned extraction from `OpenSHC` headers + `shc-lexicon` rules â†’ generates Python (`openshc_facts`), Lua (`openshc_facts.lua`), JS/TS (`@openshc/facts`), and Rust (`openshc-facts`) + unified `apply_balance()` overlay for Vanilla/Ascension/mods.
- **Selfaware-AI Engineering Hygiene:** Package `ai/` in `pyproject.toml`, enable `ruff` across `ai/**/*.py` (currently only 3 lint issues!), add tiered `pyright` (`strict` on `facts`/`character`/`record`/`domain`, `standard` on `brain`), delete all remaining `importlib` `_beside()` hacks, remove hardcoded `../VillageStudio` sibling dependencies (move to `~/.ucp/instances.json`), split 7,192-LoC `ai/run.py` into `ai/runtime/*` + EN/DE `narrator.py`, add 9-situation deterministic golden-trace CI tests + AST magic-ID guard.
- **Unified AI-Toolkit + SamurAI Inspector v2:** License & merge `AI-Toolkit-0143` + `AI-Toolkit-DE` (`crates/toolkit-core`), absorb `VillageStudio` (`umrisse`, `/pruefen.html`, live watch), add schema-driven `ai.json` v2 authoring with live AoT #8 knob-bite & fairness-conflict linting, embed **SamurAI Inspector v2** (live SSE + `.jsonl.gz` replay with tick scrubber, causal decision feed, eco ROI charts, 2D castle/volley/cover/stealth heatmaps, Fair-vs-All-Knowing toggle), and add one-click Tier 0/1/2 **Test Bench** (Windows Kill-on-Close Job Objects + `scorecard.html`).

---

## 4. UCP3 Store Module + Plugin Series & Compiled Rust Native Core (â‰¥97% Speedup)

### 4.1 Proper UCP 3.0.8 Module + Plugin Series Architecture (`family`, `tags`, Zero `--ucp-no-security`)
Following UCP 3.0.8 conventions (`ChristmasCalendar` family pattern, `aiSwapper-1.5.0`, `luajit-1.0.0`, `cffi-1.0.1`), the whole AI packages cleanly as a modular, signed UCP3 extension series so humans install and play directly through UCP3-GUI with zero external Python setup and zero `--ucp-no-security` warnings:

1. **Core Signed Engine Module (`selfaware-engine` â€” `type: module`, `tags: [ai, engine, tools]`):**
   - Depends on `framework: ^3.0.8`, `aivloader: ^1.1.0`, `files: ^1.5.0`, `aiSwapper: ^1.5.0` (and optional `cffi: ^1.0.1`).
   - **Delivery Architecture (Explicit Two-Stage Split):**
     - *Stage A (Immediate / Playable Now):* Signed UCP3 engine module hosting the existing `crates/samurai-kern` 32-bit `i686` watch/snapshot DLL (ring-buffer telemetry targeting `p99 < 0.2 ms` game-thread copy budget, eliminating per-tick `eye.json` disk writes) paired with the bundled Python Mind helper process accelerated by `crates/samurai-core` (`samurai_core.dll` via `ctypes`) on the 7 heaviest graph/geometry hot paths.
     - *Stage B (Longer-Term Full Native Port):* Incrementally migrate the remaining ~28,000 LoC Python Mind into the shared Rust workspace (`crates/samurai-core` + `crates/samurai-kern`) so `selfaware-engine` eventually ships with zero Python sidecar dependency.
   - Exposes UCP3 `options.yml` settings: Fairness Profile (`fair_human_strict`, `fair_vs_shc_ai`, `handicap_human_apm`), Telemetry Export, and Balance Auto-Probe.
2. **Base Content Plugin (`Selfaware-AI-Core` â€” `type: plugin`, `tags: [ai, content]`):**
   - Depends on `selfaware-engine: ^0.2.0`, `aiSwapper: ^1.5.0`, `gmResourceModifier: ^0.3.2`, `textResourceModifier: ^0.3.2`.
   - Provides portraits, voice lines, empty AIV placeholder, default Arabian/European starting troops, and the shared declarative catalogs (`abilities`, `fairness`, `tactics`, `strategies`).
3. **Difficulty & Personality Plugin Family (`ChristmasCalendar` reciprocal `family` root + member pattern):**
   - **Difficulty Family (`selfaware-ai-tier`, `root: true` on `Selfaware-AI-Core`, reciprocal `member` in each preset, `default: Selfaware-AI-Standard`):**
     - Mutually exclusive global `WitsProfile` calculation-depth presets (`Selfaware-AI-Casual`, `Selfaware-AI-Standard`, `Selfaware-AI-Tactician`, `Selfaware-AI-Nemesis`) â€” zero cheats, zero Lua code!
   - **Personality / Character Pack Plugins (`tags: [ai, pack]`, independently composable across seats):**
     - `Selfaware-AI-SamurAI` (Assassin Raider), `Selfaware-AI-EcoBoomer`, `Selfaware-AI-SiegeFortress`, `Selfaware-AI-Sovereign`, `Selfaware-AI-Quartermaster` â€” pure declarative `ai.json` v2 + assets plugins, immediately authorable & lintable in `AI-Toolkit`!
   - **Store Compatibility Gate:** Release packages are always verified under ordinary secure UCP 3.0.8 settings (dev `--ucp-no-security` worker flags never establish Store compatibility).

### 4.2 Compiled Rust Native Acceleration (`crates/samurai-core`, â‰¥97% Hot-Kernel Speedup)
Single zero-dependency portable Rust library crate (`crates/samurai-core`, completely independent of game VAs, UCP, Python, and `crates/samurai-kern/src/lib.rs:160`'s global kernel mutex; cleanly factored alongside `crates/samurai-kern` and shared by BOTH `x86_64` Python `ctypes` bridge `ai/_native.py` AND `i686` in-process UCP3 `samurai_kern.dll`) targeting the 7 heaviest O(NÂ²)/O(N log N) brain hot kernels (note Amdahl's Law: â‰¥97% = â‰¥33.3Ã— applies to the compiled kernels; x64 FFI benchmarks report BOTH raw kernel time AND full marshaling/transfer round-trip time separately from i686 in-process zero-copy benchmarks). **Equivalence contract:** exact cost/distance, valid route, zero duplicate traversal entries, identical goal termination (`HURRY`) and engine `LONGEST`/backtrack semantics, with graceful pure-Python fallback:

| Hot Path | Wave-2 Python (median) | Compiled Rust Target (`â‰¥97%` reduction) | Shared Ownership |
|---|---:|---:|---|
| `cover.Scene.tree()` (400Ã—400 Dijkstra + 0-harm BFS) | 60.91 ms | **â‰¤ 1.5 ms** (`â‰¥ 97.5%` / `Ã—40+`) | `crates/samurai-core/src/path.rs` |
| `cover.Scene._see()` (400Ã—400 archer line-of-sight) | 1.65 ms | **â‰¤ 0.05 ms** (`â‰¥ 97.0%` / `Ã—33+`) | `crates/samurai-core/src/sight.rs` |
| `cover.Plain.__init__()` + `Plain.tree()` | 11.86 ms | **â‰¤ 0.30 ms** (`â‰¥ 97.5%` / `Ã—40+`) | `crates/samurai-core/src/plain.rs` |
| `ways.Ways.reachable()` + `steep()` + `_wet()` | 11.84 ms | **â‰¤ 0.25 ms** (`â‰¥ 97.9%` / `Ã—47+`) | `crates/samurai-core/src/ways.rs` |
| `ring.flood()` + `ring.path()` + `ring.loose()` | 40.02 ms | **â‰¤ 0.80 ms** (`â‰¥ 98.0%` / `Ã—50+`) | `crates/samurai-core/src/ring.rs` |
| `breach.Breach.__init__()` + `_cheapest()` | 92.64 ms | **â‰¤ 2.0 ms** (`â‰¥ 97.8%` / `Ã—46+`) | `crates/samurai-core/src/breach.rs` |
| `aims.Aims.entrances()` (multi-pass gather/entry) | 212.00 ms | **â‰¤ 5.0 ms** (`â‰¥ 97.6%` / `Ã—42+`) | `crates/samurai-core/src/aims.rs` |

---

## 5. Integrated Cross-Track Execution Roadmap (Stacked PR Sequence)

| Wave / Track | PR | Scope | Key Acceptance Gate |
|---|---|---|---|
| **Wave 2 (Current)** | **PR-W2** (`neon-perf-audit-unify`) | Tracked `bridge/villagestudio/{init,logik}.lua` perf (`-99.8%` `logik.lua` opens, `-99.996%` `exposeCode`), concurrency/safety fixes (C1â€“C4, H1â€“H6), `ai/facts.py` + `ai/_loader.py`, brain caches (`volley` 6â€“8Ã—, bounded `cover`/`escort`/`FOUGHT`), `MatchCache` (`-86.1%` 4-seat IPC), 4 live freeze bugs fixed + Opus/Astra review fixes. | Full `pytest` suite + `ruff` + `test_time_values_only_sink` + `test_framework_contracts` + `test_lua_perf_guards` (no CI skips) + Astra & Opus `APPROVE`. |
| **Phase 0 (Completed)** | **PR-0.1** (`OpenSHC-Tools-AI`: `feat/openshc-facts-ssot`) | Minimal provenance-pinned `openshc-facts` SSOT (936 constants from `OpenSHC` â†’ JSON, Python, Lua, JS/TS, Rust `#![no_std]`) + `balance.py`/`openshc-balance.mjs` Vanilla & Ascension overlay + `ai-pack.v2.schema.json`. | Parity tests green across Python, Lua (`_ENV`), Node, Rust (`cargo test` 0 warnings). |
| **Phase 1: Immediate Unblocks & Packaging** | **PR-1.1** (`feat/phase1-bridge-isolation-blueprint`) | Seat isolation (`SeatView` fairness boundary BEFORE further shared caching, `team_board`/`team_fronts`/per-seat `learnt` + `--frozen` + `--seat-profile` + `--snapshot-ticks`), bridge `zuschuetten` (`UIT=7`), `GCT_UNIT_STANCE=70`, gate (`45`) & drawbridge (`37`), `eye.lua` match-end telemetry (`game_over`, `lord_killed_by`, `alive`, `troops_lost/killed`, `last_month_tax`), `cmd.startGold`, O(k) selection clear, `pyproject.toml` packaging `ai/`, `ruff` + `pyright` setup, `startsperre` explicit `league_batch` opt-in. | Zero cross-team leak test; moat-fill test green; `ruff` & `pyright` clean; zero `spec_from_file_location` drift. |
| **Phase 1B: Compiled Rust Native Core** | **PR-1.2** (`feat/rust-native-brain-core`) | Zero-dep `crates/samurai-core` (shared with `crates/samurai-kern`, dual `x86_64` + `i686` targets) + `ai/_native.py` ctypes bridge accelerating `cover.tree`, `cover._see`, `Plain`, `ways`, `ring`, `breach`, `aims` with equal-cost/valid-route equivalence & pure-Python fallback. | `cargo test` green on both targets; â‰¥97% median latency reduction on ported hot paths; equivalence suite 100% pass. |
| **Phase 2A: OpenSHC Corpus** | **PR-2.1** (`feat/openshc-corpus-and-eco` part 1) | `ai/corpus/` Tick-0 live RAM probe (`<5 ms` once) consuming `openshc-facts` + `LiveRuleset` + `(physics_fingerprint, balance_fingerprint)` + `UnitTaxonomy`. | 100% decode match against Vanilla 1.41 + `ascension_ai.json`; R3/F2/F8 fairness verified. |
| **Phase 2B: Balance-Agnostic Eco Mind** | **PR-2.2** (`feat/openshc-corpus-and-eco` part 2) | Balance-agnostic `economy.py`/`growth.py`/`works.py`/`ground.py`/`fear.py`: fix Ascension neutral tax `2`, continuous $\lambda(K,t)$ 0k/2k/3k/10k opening, all 16 chains + iron-cost unblock, dynamic ox/iron/mill-mutex ratios, multi-food variety, Chapel/Church ROI, dynamic Fear `-5 â†” +5`, Empirical-Bayes yield memory. | 0 wood deadlocks on 0k Ascension; +25â€“45% eco output; `<5%` yield error in 3 clean months; 0 wood buy-back churn. |
| **Phase 3: Declarative Mind & UCP3 Plugin Series** | **PR-3.1** (`feat/declarative-mind-ucp3-plugins-and-league`) | L0 `SeatView` + executable `FairnessProfile`, L3 executable `ai.json` v2 + `WitsProfile` + initial 2 core contrasting personalities (expanding to 5) + `test_trait_sensitivity.py` (AoT #8), L4 `ActionLedger` + batched `unit_snap`, AND proper **UCP 3.0.8 Module + Plugin Series** (`selfaware-engine`, `Selfaware-AI-Core`, `selfaware-ai-tier` difficulty family, personality packs, builder + validator). | 100% of `ai.json` knobs bite on â‰¥1 fixture; personalities diverge â‰¥35%; zero fairness leaks; UCP3 manifest/family validation 100% green. |
| **Phase 4: Full Tactical Hand, 2v2 & FFA** | **PR-4.1 / PR-4.2** (split: Siege/Fortification vs 2v2/FFA & Bayesian Beliefs) | **PR-4.1:** Perpendicular stairs + attached Square/Round towers + stand-ground roof garrison + gate guard + Lord-HP `lordschutz`; Euro roster + workshop switching (`33`); focus-fire + horse-archer kiting; full Siege + Tower Ballistas (`42`) + boulder reload (`86`). **PR-4.2:** Bayesian `OpponentBeliefs`, 2v2 ETA relief/pinning/F3 transfers + 4-corner FFA threat/sandwich/opportunism. | Offline tactical golden suite + live Vanilla & Ascension 1v1/2v2/FFA verification. |
| **Phase 5: Automated League & QD Hillclimber** | **PR-5.1** (`tools/league/` â€” gated on `CLAUDE.md` startsperre consent) | Parallel UCP 3.0.8 worker pool (`--ucp-allow-multiple-instances`), adaptive Tempo Governor, `League-Opponents-1.0.0`, offline pre-screen + sequential early-stopping + Plackett-Luce + paired-block bootstrap ratings, JSD anti-clone `(Î¼+Î»)` hillclimber, automated `league_report.md`. | Simulated multi-gen QD hillclimb + `verify_install.py` green; live unattended runs enabled ONLY after Daniel/maintainer startsperre sign-off. |
| **Phase 6: Cross-Repo Toolkit & Inspector** | **PR-6.1** | Consume `openshc-facts` across `Selfaware-AI`, `AI-Toolkit`, `VillageStudio`, `shc-lexicon`; build **SamurAI Inspector v2** (live + replay + heatmaps) and one-click AI-Toolkit **Test Bench**. | All 4 repos consume `openshc-facts`; single creator workflow from edit â†’ lint â†’ sandbox â†’ 4-Corners duel â†’ Inspector. |

---

## 6. Open User Decisions to Confirm

1. **Map Confirmation ("4 Corners"):** Both `Hillclimb-Vanilla\maps\` and `Hillclimb-Ascension\maps\` contain all 43 Vanilla-Retraced maps including **`Drawn and Quartered.map`** (the symmetric 4-corner map). Confirm whether "4 Corners" means `Drawn and Quartered.map` or a separate custom `4 Corners.map` file to copy in.
2. **Unattended League Starts vs `CLAUDE.md` `startsperre`:** `CLAUDE.md` currently requires explicit permission from Daniel before every game launch and forbids scripted starts. Confirm the explicit opt-in boundary (`league_batch` mode on isolated `Hillclimb-Vanilla` / `Hillclimb-Ascension` installs) before Phase 5 runs unattended matches against live EXEs.
3. **Wave-2 & Strategic PR Targets:** Confirm whether PRs should target `DanielFleger/Selfaware-AI` (`main`) directly (as feature branches/PRs) and whether we should open GitHub Issues for the new tracks per `CLAUDE.md`'s backlog rule.
4. **AI-Toolkit Licensing (`STRAT-NEON-5`):** Confirm intended open-source license (`MIT` vs `Apache-2.0`) for `AI-Toolkit` when unifying shared code with MIT-licensed `VillageStudio` and `Selfaware-AI`.
