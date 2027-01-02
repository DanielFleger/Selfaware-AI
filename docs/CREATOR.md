# Custom AI Personality Creator Guide (`tools/creator.py`)

`tools/creator.py` is an offline command-line tool for creating, checking, testing, comparing, and packaging custom Stronghold Crusader AI lords. You can design a lord with 10 simple personality sliders (`strategy-author.v1`), turn it into a full bot configuration (`ai-pack.v2`), test how it reacts in Vanilla 1.41 and Ascension 1.2.0, and export a ready-to-install UCP 3.0.8 plugin — all without launching the game.

Both command styles work identically and always use your local checkout:

```powershell
uv run python tools/creator.py <subcommand> ...
uv run python -m tools.creator <subcommand> ...
```

## Quick Start (Create -> Check -> Test -> Build -> Package)

### 1. Create a Starter Personality (`scaffold`)

```powershell
uv run python tools/creator.py scaffold my_lord.author.json `
  --name "Iron Baron" `
  --archetype siege `
  --slot pig
```

- Pick an `--archetype` starting style: `rush`, `boom`, `siege`, `turtle`, or `team`.
- By default, `scaffold` picks an unused Stronghold Crusader lobby character so your custom lord does not overwrite the 5 built-in Selfaware-AI personalities (`abbot`, `rat`, `wolf`, `saladin`, `richard`). Free slots include `caliph`, `sultan`, `pig`, `frederick`, `phillip`, `snake`, `wazir`, `emir`, `nizar`, `sheriff`, and `marshal`.
- Only pass `--allow-slot-collision` if you intentionally want to replace one of the built-in slots (this prints a warning instead of stopping).
- Every starter template uses strict fair-play rules (`fair_human_strict`: the bot only sees what a human player can legitimately see, with zero enemy gold/stockpile peeking) and keeps all settings active, so every fresh scaffold passes `validate --strict` immediately.

### 2. Check for Invalid or Inactive Settings (`validate`)

```powershell
uv run python tools/creator.py validate my_lord.author.json --strict
uv run python tools/creator.py validate my_lord.pack.json --strict --json
```

`validate` checks both slider files (`strategy-author.v1`) and compiled packs (`ai-pack.v2`). Beyond basic file formatting, it catches settings that would never take effect during a real match:

- **Settings not yet active in live matches** (`code: "unimplemented_runtime_knob"`, `telemetry_only: true`):
  - `economy.relocate_stockpile=True` — flagged whether inherited from a template, written directly in a pack, or added as an override. The live bot does not yet demolish and rebuild its starting stockpile, so this setting is only recorded in test reports.
  - `difficulty.lookahead_depth` / `lookahead_depth` (checked when passing `--engine-config path/to/selfaware_engine_config.json`) — recorded for difficulty metadata only; it does not currently change live match execution.
- **Unreachable or overridden limits**:
  - `castle.enclose_perimeter_max_tiles <= 80` — real Stronghold Crusader castle rings are roughly 110 to 260 tiles around, so a cap of 80 or less prevents the bot from ever finishing a full wall ring.
  - `economy.payback_max_months` set higher than `economy.growth_horizon_ticks` allows, or set below realistic building payback times (`< 5` months mid-game, or `< 10` months for workshop-heavy lords).
  - `military.spare_peasant_raid_floor > 24` — Stronghold Crusader's campfire only holds 24 peasants at once.
  - `military.lord_sortie_min_hp_frac < 0.35` — the bot's hard survival rule never sends a Lord out below 35% health.
- **Contradicting abilities and zeroed priorities**: for example, turning on `retool_fletchers` while disabling weapon workshops (`eco.weapon_chain`), setting high Assassin priority without `mil.assassins`, or setting `tower_investment_bias` to `0.0`.
- Plain `validate` exits `0` for valid files and prints helpful warnings; `--strict` exits `1` if any inactive setting or lobby-slot collision warning is found.

### 3. Preview Decisions Across Vanilla 1.41 and Ascension 1.2.0 (`simulate-switches`)

```powershell
# Test one balance ruleset (vanilla or ascension)
uv run python tools/creator.py simulate-switches my_lord.author.json --balance vanilla
uv run python tools/creator.py simulate-switches my_lord.author.json --balance ascension

# Side-by-side Vanilla 1.41 vs Ascension 1.2.0 comparison
uv run python tools/creator.py simulate-switches my_lord.author.json --both-balances

# Sweep across all 4 skirmish starting gold levels (0, 2000, 3000, 10000)
uv run python tools/creator.py simulate-switches my_lord.author.json --both-balances --gold all --json
```

`simulate-switches` loads the complete Vanilla 1.41 and canonical Ascension 1.2.0 game rules (built directly into the repository, so it works identically offline even without a local `Hillclimb-Ascension` game folder). It computes exact building paybacks, wood usage, weapon profits, tower costs, and troop prices, then runs your personality through 10 realistic match situations — including a recruitment and tribute preview:

- **8 core 1v1 situations**: `tight_budget`, `neutral`, `rush`, `boom`, `turtle`, `siege`, `home_crisis`, and `post_crisis_recovery`.
- **`2v2_ally_crisis`**: a 2v2 match where your ally's castle is under attack and their Lord is wounded, showing how your `tribute_surplus_share` and `ally_defense_priority` settings respond.
- **`ffa_weak_neighbor`**: a 4-player Free-For-All with one weak neighbor and two strong distant players, verifying that your lord picks the right target (`commit_attack`, `target_slot`).
- **Recruitment & tribute preview (`hand_dry_run`)**: checks whether your bot can actually buy the unit it wants given its gold, defense reserve, mercenary post or barracks, campfire peasants, and army cap — reporting either the exact unit and batch size (`status: "recruit"`) or the clear reason it waited (`no_merc_post`, `defence_chest_reserve`, `army_cap_reached`, `no_peasants`), plus any gold tribute sent to an ally.

### 4. Compare Two Personalities (`diff`)

```powershell
uv run python tools/creator.py diff ai/personalities/assassin_raider/ai.json my_lord.author.json
uv run python tools/creator.py diff pack_a.json pack_b.json --gold 3000 --json
```

Shows every numeric setting difference between two personalities along with a side-by-side table of where their decisions diverge across Vanilla 1.41 and Ascension 1.2.0.

### 5. Compile Sliders into a Full Pack (`compile`)

```powershell
uv run python tools/creator.py compile my_lord.author.json `
  --out my_lord.pack.json `
  --policy-out my_lord.policy.json
```

Converts your 10 sliders (`0..100`) and fallback plan into a validated `ai-pack.v2` configuration file (plus an optional `operation_policy.json`).

### 6. Package as a UCP 3.0.8 Plugin (`package`)

```powershell
uv run python tools/creator.py package my_lord.author.json `
  --author "YourName" `
  --version "1.0.0" `
  --output-dir dist/custom-plugins `
  --display-name "Iron Baron" `
  --description "Siege specialist forged in stone and trebuchets." `
  --title "Master of Engines" `
  --taunt "Your walls will crumble." `
  --portrait path/to/portrait.png
```

- Works directly from either a slider file (`strategy-author.v1`) or a compiled pack (`ai-pack.v2`).
- Exports safely into `--output-dir` (default: `dist/custom-plugins/plugins/<plugin_name>`) without modifying built-in plugins in `plugin/ucp-series`.
- Automatically checks the finished plugin (`definition.yml`, `ai.json`, Lua hooks, and art assets) before finishing.
- Add `--competitive` for equalized competitive starting troops, and `--json` for machine-readable output.

## Tips for Designing Lords That Play Well in Both Vanilla and Ascension

- **Describe roles, not fixed unit prices:** Rather than baking Vanilla gold costs into your assumptions, express your lord's taste through unit roles (`ranged_dps`, `heavy_melee`, `siege_breach`, `mobile_skirmish`, `stealth_strike`, `fire_raider`) and relative payback horizons (`payback_max_months`). At match start, the bot reads live unit prices, ranges, weapon margins, and siege damage directly from the active game rules.
- **Always test with `--both-balances`:** Ascension 1.2.0 changes neutral tax (`3 -> 2`), cuts stone tower costs (`35 -> 25` stone for a Square Tower), halves siege stone ammo (`20 -> 10`), boosts Tower Ballista damage (`10,000 -> 15,000`) and one-shot thresholds (`20,000 -> 150,000`), and doubles iron mine pickup. Running `simulate-switches --both-balances` lets you confirm your personality adapts naturally to both rule sets.
