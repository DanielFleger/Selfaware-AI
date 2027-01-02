# Custom AI Authoring & Packaging Guide (`tools/creator.py`)

`tools/creator.py` is the offline CLI for creating, auditing, simulating, comparing, and packaging custom Stronghold Crusader AI personalities (`strategy-author.v1` -> `ai-pack.v2` -> standalone UCP 3.0.8 plugin).

Both invocation styles are supported identically and always load the live repository checkout:

```powershell
uv run python tools/creator.py <subcommand> ...
uv run python -m tools.creator <subcommand> ...
```

## Quick Workflow (Scaffold -> Validate -> Simulate -> Compile -> Package)

### 1. Scaffold a starter `strategy-author.v1` spec

```powershell
uv run python tools/creator.py scaffold my_lord.author.json `
  --name "Iron Baron" `
  --archetype siege `
  --slot pig
```

- Available `--archetype` presets: `rush`, `boom`, `siege`, `turtle`, `team`.
- By default, `scaffold` assigns a free SHC lobby slot that does not collide with the 5 built-in Selfaware-AI personalities (`abbot`, `rat`, `wolf`, `saladin`, `richard`). Free slots include `caliph`, `sultan`, `pig`, `frederick`, `phillip`, `snake`, `wazir`, `emir`, `nizar`, `sheriff`, `marshal`.
- Pass `--allow-slot-collision` only if you intentionally want to override a built-in slot (emits a warning instead of failing).
- All 5 untouched archetype scaffolds start with `fair_human_strict` (strict L0 zero-peeking) and `economy.relocate_stockpile: false`, so they pass `validate --strict` cleanly out of the box.

### 2. Validate & Audit Dead / Telemetry-Only Knobs

```powershell
uv run python tools/creator.py validate my_lord.author.json --strict
uv run python tools/creator.py validate my_lord.pack.json --strict --json
```

`validate` accepts either `strategy-author.v1` or `ai-pack.v2` JSON (schema documented in `OpenSHC-Tools-AI/schemas/ai-pack.v2.schema.json`) and performs a full dead-knob and honesty audit:

- **Telemetry-only / unwired runtime knobs** (`code: "unimplemented_runtime_knob"`, `telemetry_only: true`):
  - `economy.relocate_stockpile=True` — flagged whether inherited from a template (`sovereign`, `assassin_raider`), set directly in `ai-pack.v2`, or passed in `overrides`. Currently evaluated only in offline `MindEngine` opening gates and telemetry; live `ai/run.py` has no stockpile tear-down/relocation executor.
  - `difficulty.lookahead_depth` / `lookahead_depth` (checked via `--engine-config path/to/selfaware_engine_config.json`) — metadata/telemetry-only in `WitsProfile` and audit traces.
- **Shadowed or unreachable thresholds**:
  - `castle.enclose_perimeter_max_tiles <= 80` (real SHC castle rings run ~110–260 tiles).
  - `economy.payback_max_months` masked by `economy.growth_horizon_ticks` or below realistic chain payback floors (`< 5m` midgame, `< 10m` when workshop-biased).
  - `military.spare_peasant_raid_floor > 24` (SHC hard campfire capacity is 24).
  - `military.lord_sortie_min_hp_frac < 0.35` (hard survival floor in `MindEngine`).
- **Ability contradictions & zeroed weights**: e.g. `retool_fletchers=True` without `eco.weapon_chain`, high `stealth_strike` without `mil.assassins`, or `tower_investment_bias=0.0`.
- Default `validate` exits `0` for schema-valid packs while printing warnings; `--strict` exits `1` if any dead-knob or slot-collision warning is present.

### 3. Simulate Posture Switches Across Vanilla 1.41 vs Ascension 1.2.0

```powershell
# Single balance (vanilla or ascension)
uv run python tools/creator.py simulate-switches my_lord.author.json --balance vanilla
uv run python tools/creator.py simulate-switches my_lord.author.json --balance ascension

# Side-by-side Vanilla 1.41 vs Ascension 1.2.0 comparison
uv run python tools/creator.py simulate-switches my_lord.author.json --both-balances

# Sweep across all SHC start-gold tiers (0, 2000, 3000, 10000)
uv run python tools/creator.py simulate-switches my_lord.author.json --both-balances --gold all --json
```

`simulate-switches` loads the live OpenSHC Vanilla 1.41 and Ascension 1.2.0 rulesets (`ascension_ai.json`, with an exact offline fallback when the sibling checkout is absent), computes balance-aware marginal paybacks, wood burn, fletcher margins, tower/gate ROI, and unit gold costs, and runs `MindEngine` plus a **Mind→Hand dry-run** across 10 canonical regimes:

- 8 core 1v1 regimes: `tight_budget`, `neutral`, `rush`, `boom`, `turtle`, `siege`, `home_crisis`, `post_crisis_recovery`.
- `2v2_ally_crisis`: 2v2 scenario with an active ally seat under attack and wounded Lord so team knobs (`tribute_surplus_share`, `ally_defense_priority`) visibly diverge in `team_action` and `tribute_gold`.
- `ffa_weak_neighbor`: 4-corner FFA scenario (weak neighbor + two strong far neighbors) verifying per-target FFA commit (`commit_attack`, `target_slot`).
- **Hand dry-run (`hand_dry_run`)**: evaluates live Hand recruitment, budget/chest gating, and tribute checks (`army.choose_role_unit`, defence chest reserve, mercenary post/barracks availability, army cap) and reports either the actual recruited unit + count (`status: "recruit"`) or the exact Hand refusal reason (`no_merc_post`, `defence_chest_reserve`, `army_cap_reached`, `no_peasants`) alongside tribute status (`tribute_gold` / `tribute_refusal_reason`).

### 4. Compare Two Personalities (`diff`)

```powershell
uv run python tools/creator.py diff ai/personalities/assassin_raider/ai.json my_lord.author.json
uv run python tools/creator.py diff pack_a.json pack_b.json --gold 3000 --json
```

Reports exact leaf parameter deltas plus scenario-by-scenario behavioral differences across both Vanilla 1.41 and Ascension 1.2.0.

### 5. Compile to `ai-pack.v2`

```powershell
uv run python tools/creator.py compile my_lord.author.json `
  --out my_lord.pack.json `
  --policy-out my_lord.policy.json
```

Compiles the 10 continuous axes (`0..100`) and fallback policy into a schema-validated `ai-pack.v2` JSON (plus optional `operation_policy.json`).

### 6. Package as a Standalone UCP 3.0.8 Plugin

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

- Accepts either `strategy-author.v1` or `ai-pack.v2` directly.
- Writes safely to `--output-dir` (default `dist/custom-plugins/plugins/<plugin_name>`) and never overwrites `plugin/ucp-series`.
- Automatically validates the built plugin (`definition.yml`, `ai.json`, Lua hooks, assets) via `tools.ucp_series.build_series.validate_single_plugin`.
- Add `--competitive` for equalized competitive `startTroops`, and `--json` for machine-readable output.

## Vanilla vs Ascension Authoring Guidance

- **Keep packs balance-agnostic:** Never hardcode Vanilla unit costs or HP assumptions into names/notes expecting fixed ratios. `ai-pack.v2` expresses abstract role affinities (`ranged_dps`, `heavy_melee`, `siege_breach`, `mobile_skirmish`, `stealth_strike`, `fire_raider`) and relative payback horizons (`payback_max_months`); live unit costs, ranges, weapon margins, and siege damage tables (`ballistaBoltDamage`, `mangonelDamage`, `catapultRockDamage`, `trebuchetRockDamage`, `siegeProjectileOneShotThreshold`) are resolved automatically from the active ruleset at match start.
- **Always run `--both-balances`:** Ascension 1.2.0 shifts neutral tax from level `3 -> 2`, cuts tower stone costs (`35 -> 25` Square Tower), halves siege ammo (`20 -> 10`), raises Tower Ballista default bolt damage (`10,000 -> 15,000`) and one-shot threshold (`20,000 -> 150,000`), and doubles iron pickup. Reviewing `simulate-switches --both-balances` confirms your personality adapts cleanly across both economies.
