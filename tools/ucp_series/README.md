# Selfaware-AI UCP 3.0.8 Module + Plugin Series

This package builds and strictly validates the 11-extension Selfaware-AI series for UCP 3.0.8 (`SHC==1.41`, `SHCE==1.41`):

1. **Core engine module** (`modules/selfaware-engine-1.0.0`):
   - Strict `_ENV`-safe Lua module (`init.lua`) exposing `enable()`, `getConfig()`, `applyDifficultyPlugin(tier)`, and `disable()`.
   - Writes the runtime bridge configuration JSON to `ucp/villagestudio/selfaware_engine_config.json` and logs a `WARNING` if the target directory is missing or unwritable (never fails silently).
2. **Core content plugin** (`plugins/Selfaware-AI-Core-1.0.0`):
   - Pure declarative YAML plugin (zero Lua) rooting the mutually exclusive `selfaware-ai-tier` family.
3. **4 Difficulty family plugins** (`Casual`, `Standard`, `Tactician`, `Nemesis`):
   - Pure declarative YAML plugins scaling wits cadence, lookahead depth, squad cap, and counter adaptation with zero cheats.
4. **5 Personality plugins** (`SamurAI`, `EcoBoomer`, `SiegeFortress`, `Sovereign`, `Quartermaster`):
   - Pure declarative `ai.json` v2 + `aiSwapper` 1.5.0 plugins targeting distinct lobby slots (`abbot`, `emir`, `wolf`, `richard`, `saladin`).

## Build & Validate

```powershell
python -m tools.ucp_series.build_series --validate
```

## Unsigned Module Security (`--ucp-no-security`)

Because `selfaware-engine` ships executable Lua (`init.lua`), UCP 3.0.8 verifies module signatures at startup:

- **Signed release builds**: require a valid signature (`.sig` / signed release store) matching UCP3 security policy.
- **Local development builds (unsigned)**: `selfaware-engine` is unsigned until published through a signed UCP3 release store. UCP 3.0.8 requires launching Stronghold Crusader with `--ucp-no-security` to load unsigned Lua modules.
- **Honest verification & explicit opt-in**:
  - `tools.league.verify_install.verify_install()` explicitly reports unsigned modules in `InstallReport.unsigned_modules` (and fails closed when `require_signed_modules=True`).
  - `tools.league.provision_workers.build_launch_args()` (also re-exported from `tools.league.worker_runner`) defaults to `allow_unsigned_modules=False` and adds `--ucp-no-security` **only** when explicitly enabled by the caller (`allow_unsigned_modules=True`).
  - Unattended tooling never attempts to auto-click or bypass interactive UCP security dialogs.

## Runtime Bridge Configuration (`selfaware_engine_config.json`)

When `selfaware-engine` enables or changes difficulty tier, it writes `ucp/villagestudio/selfaware_engine_config.json`. The Python runtime (`ai.mind.decision.load_engine_config()`, `ai.observe.seat_view.build_seat_view(..., engine_config=...)`, `ai.mind.decision.MindEngine(..., engine_config=...)`, and `ai/run.py`) loads this file when present and honors `fairness_profile`, `wits_tier`, `telemetry_enabled`, and `balance_auto_probe`.
