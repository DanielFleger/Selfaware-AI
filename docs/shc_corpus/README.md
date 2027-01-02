# Stronghold Crusader Knowledge Corpus (OpenSHC-Verified)

This directory is the unified, offline-searchable knowledge base for **Selfaware-AI** and **UCP** agents working on *Stronghold Crusader* (1.41 HD Vanilla & UCP3 Ascension 1.2.0).

**Rule of Truth:** Whenever community wiki statements conflict with the decompiled engine, **OpenSHC C++ (`S:\Projects\UCP\OpenSHC\src\OpenSHC`, commit `9693bd15a`, binary SHA-256 `3BB0A8C1`) wins**. Never guess stats, costs, or formulas from memory — query `tools/shc_kb.py` first.

## Quick CLI Reference (`<200ms`, 100% offline)

```bash
uv run python tools/shc_kb.py search <query>       # Ranked search across OpenSHC, Lexicon, Wiki & UCP3
uv run python tools/shc_kb.py unit <name_or_id>    # Unified Vanilla + Ascension unit card & counters
uv run python tools/shc_kb.py building <name_or_id># Unified Vanilla + Ascension building card
uv run python tools/shc_kb.py mechanic <topic>     # C++ formulas, file:line refs & wiki myth corrections
uv run python tools/shc_kb.py openshc <regex>      # Fast search directly across OpenSHC/src/OpenSHC
```

## Corpus Contents

| File | Purpose |
|---|---|
| [`WIKI_VS_OPENSHC_CORRECTIONS.md`](WIKI_VS_OPENSHC_CORRECTIONS.md) | Master audit of community wiki myths & approximations vs exact OpenSHC C++ reality |
| [`01_ECONOMY_AND_POPULARITY.md`](01_ECONOMY_AND_POPULARITY.md) | Popularity loop, tax/bribe math, food (incl. AI 60%), ale, religion, fear factor, production chains, market batch law |
| [`02_UNITS_AND_COUNTERS.md`](02_UNITS_AND_COUNTERS.md) | Complete Vanilla 1.41 & Ascension 1.2.0 unit tables, damage pipeline, counters, and shot cycles |
| [`03_CASTLE_DEFENSE_AND_SIEGE.md`](03_CASTLE_DEFENSE_AND_SIEGE.md) | Walls, towers, height cutoff (`targetZ-30`), scatter, moats, tunnelers, ladders, siege engines, fire & pitch |
| [`04_AI_LORDS_AND_1VMANY_STRATEGY.md`](04_AI_LORDS_AND_1VMANY_STRATEGY.md) | All 16 Vanilla AI Lords (exact AIC parameters) + Krarilotus 7-Wolf / 1vMany survival & counter-siege doctrine |
| [`05_UCP3_CALENDAR_MODULES.md`](05_UCP3_CALENDAR_MODULES.md) | Complete catalog of modern UCP3 Calendar modules (`smarter-walls`, `improved-siegeengines`, `rebalancer`, etc.) |
| [`wiki_articles.json`](wiki_articles.json) | 147 cleaned community articles (125 Stronghold Fandom, 20 Stronghold Heaven, 2 StrategyWiki) |
| [`openshc_index.json`](openshc_index.json) | Structured offline index: 1,484 core OpenSHC C++ symbols (from 5,357 files), 38 units, 66 buildings, 16 mechanics, 62 UCP3 modules, 177 local wiki/lexicon docs |

## External Local Authoritative Sources (Indexed, Not Duplicated)

- **OpenSHC C++ Source:** `S:\Projects\UCP\OpenSHC\src\OpenSHC` (5,357 `.cpp`/`.hpp` files)
- **Canonical Facts:** `S:\Projects\UCP\OpenSHC-Tools-AI\canonical\openshc-facts.v1.json` & `python/openshc_facts/balance.py`
- **SHC Lexicon:** `S:\Projects\UCP\shc-lexicon` (1,720 files of decompiled binary tables & empirical measurements)
- **Local Wikis:** `S:\Projects\UCP\UCP-Wiki`, `S:\Projects\UCP\UnofficialCrusaderPatch-wiki`, `S:\Projects\UCP\sourcehold-wiki`
- **UCP3 Calendar Modules:** `S:\Projects\UCP\Calendar\ucp\modules\` (62 unique latest modules)
- **Ascension Balance Overlay:** `S:\Projects\UCP\Hillclimb-Ascension\ucp\plugins\Ascension-AI-Balance-1.2.0\resources\balance\ascension_ai.json`
