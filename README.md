# Selfaware-AI

Research toward Stronghold Crusader AIs that adapt on their own - reacting to the
live game state instead of following a fixed build plan.

## How SamurAI works

Instead of replaying a fixed build order or cheating with free resources, SamurAI
plays Stronghold Crusader through a four-step loop:

1. **Seeing fairly from live memory.** SamurAI reads the live map, buildings,
   stockpiles, and units directly from the running game, limited to information a
   fair player is allowed to see (for example, keeping enemy hidden traps
   hidden).
2. **Deciding economy, castle, and battles.** Using that live snapshot, the
   Python brain plans food, taxes, workshops, walls, towers, recruitment, raids,
   defense, and sieges, adapting as the match unfolds rather than following a
   rigid script.
3. **Sending verified orders through the bridge.** Every build, trade, recruit,
   and unit command goes through the UCP3 Lua bridge and is checked against live
   game state so failed or duplicate orders do not pile up.
4. **Keeping the game fast with Rust helpers.** Time-critical hooks inside the
   32-bit game process run in the native Rust library (`crates/samurai-kern`) so
   the bot stays responsive even in large late-game battles without slowing down
   the match.

## How we test and improve the AI

- **Fast local checks first, cloud CI on demand.** Run `tools/run_ci_local.ps1`
  locally before pushing to verify tests, linting, formatting, packaging, and
  the 32-bit Rust DLL build. GitHub Actions (`.github/workflows/ci.yml`) runs
  strictly on manual demand so feature branches and pull requests never waste
  cloud runners or send unwanted alert emails.
- **Game mechanics checked against real engine code.** Instead of guessing how
  damage, armor, firing rates, building costs, or pathing work, we verify rules
  against the OpenSHC decompilation of Stronghold Crusader and confirm them with
  in-game measurements.
- **Clear decision logs and offline replays.** Matches record structured
  snapshots and decision traces that can be replayed offline without launching
  the game, making bugs reproducible and letting us see why the AI chose a move.
- **Fair head-to-head match comparisons.** Gameplay changes are compared in
  mirrored matches (swapping map seats and starting corners) across different
  starting golds and game modes so stronger results come from genuinely better
  play rather than lucky spawns.

## Planned step-by-step improvements

Upcoming work is split into small, focused pull requests so each change stays
easy to review and verify:

1. **Live game reader and bridge safety.** Harden the live game reader and
   command bridge against edge cases, stale states, and unexpected restarts.
2. **Optional Rust map speedup.** Add an optional native Rust helper for heavy
   map, pathing, and threat-grid calculations while keeping a matching
   pure-Python fallback.
3. **Live Vanilla and balance-mod rules.** Detect active game rules cleanly so
   the AI plays accurately under both Vanilla 1.41 and UCP3 balance mods.
4. **Battle, garrison, siege, and free-for-all fixes.** Sharpen tower and wall
   garrisoning, siege coordination, retreat timing, and multi-opponent target
   selection in free-for-all matches.
5. **Custom config-file AI personalities.** Let players and contributors tune or
   create new AI playstyles (rushing, booming, heavy siege, defensive turtle,
   and more) through clean configuration files without editing core bot code.

## Project layout and docs

The current bot and offline framework are organized together in `src/selfaware/`,
with separate packages for game access, live orchestration, macro, micro,
strategy, learning and telemetry. Start with the [repository map](docs/ORGANIZATION.md),
[agent handoff](docs/HANDOFF.md), [architecture](docs/ARCHITECTURE.md), and
[engineering acceptance details](docs/BACKLOG.md). Task status is maintained in
[the GitHub issues](https://github.com/DanielFleger/Selfaware-AI/issues).

The [strategy design](docs/plans/STRATEGY_DESIGN.md) develops the next behavior
ideas: sustained aggression, layered defense, phased castles, technology
choices and explicit state/decision gates, with linked implementation work.

## Play against SamurAI

Download `SamurAI.zip` from the [latest release](https://github.com/DanielFleger/Selfaware-AI/releases/latest) and follow
[HOW_TO_PLAY.md](tools/windows/play_package/HOW_TO_PLAY.md). You need your own copy of Stronghold Crusader 1.41 and UCP 3.

## Development quick start

With uv 0.12.9 installed, run from a fresh checkout:

```sh
uv sync --locked --extra dev
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run selfaware doctor --offline
uv run selfaware replay tests/fixtures/legacy_sample.jsonl
```

On Windows, you can run the offline checks (including linting, tests, packaging,
and the 32-bit Rust game DLL build) in one command before pushing:

```powershell
# Fast core check
powershell -NoProfile -ExecutionPolicy Bypass -File tools/run_ci_local.ps1 -Quick

# Full offline check (add -FormatAll to check formatting across the entire repo)
powershell -NoProfile -ExecutionPolicy Bypass -File tools/run_ci_local.ps1
```

The package supports Python 3.11+; CI covers Windows/Linux with Python 3.11 and
3.14 (triggered manually on demand). Offline checks require no game installation. `uv build` builds the package.
Use `--extra legacy` for the old tools' Python libraries and `--extra audit` for
Lua audit probes. Dependency resolution is recorded in `uv.lock`.

The existing Rust game DLL is in [crates/samurai-kern](crates/samurai-kern/README.md),
including its explicit 32-bit Windows build command. It is compiled by Windows CI.

### Live game reader, bridge, and kernel safety

The live game reader, command bridge, fairness filter, and Rust game library
include safety checks that protect matches without changing AI strategy:

- **No broken live snapshots.** If writing a snapshot is interrupted (for
  example on a full disk or locked file), the reader automatically falls back to
  the last complete snapshot, detects match endings and restarts immediately,
  and lets the live viewer read without blocking the game.
- **No orders hitting the wrong target or stale slot.** Building, wall, and
  siege commands confirm that the target still exists and still belongs to the
  same unit or building before the game executes them, keep wall targets exact
  instead of silently shifting to another wall, and drop refused orders cleanly
  so units are not left stuck waiting.
- **No hidden enemy assassins leaking into counts.** Enemy assassins outside
  normal soldier sight range are excluded from enemy people counts as well as
  combat threat lists.
- **No out-of-bounds scans or stale history across matches.** Both the live
  reader and the Rust game library stay strictly within the game's real unit and
  building tables and clear saved per-unit history whenever a match restarts or
  a slot is reused.

For the low-level bridge protocol, wall-flag checks, and memory-layout details,
see [bridge/README.md](bridge/README.md).

### Optional Rust map speedup

Heavy map, line-of-sight, pathing, breach, and castle-ring calculations can run
in an optional native Rust helper library ([crates/samurai-core](crates/samurai-core/Cargo.toml))
loaded automatically through [ai/_native.py](ai/_native.py):

- **Drop-in speed with automatic pure-Python fallback.** When the native library
  is compiled (`cargo build --release --locked --manifest-path crates/samurai-core/Cargo.toml`),
  the brain uses it automatically to keep late-game planning fast. If it is not
  built—or when `SAMURAI_DISABLE_NATIVE=1` is set—every routine falls back
  transparently to an equivalent pure-Python implementation.
- **Verified exact parity.** [tests/test_rust_native_equivalence.py](tests/test_rust_native_equivalence.py)
  checks that the native Rust kernels and pure-Python fallbacks return the same
  routes, cover costs, reachability sets, breach paths, and ring floods, and
  `tools/run_ci_local.ps1` verifies both native and fallback modes.
- **Smoother late-game planning.** Alongside the Rust kernels, the brain caches
  per-observation aim and strike plans cleanly (including side-effect-free
  read-only previews), bounds per-step line-of-sight and retreat routing work,
  and indexes estate tiles spatially so large late-game armies do not stall the
  decision loop.

### Live game rules and balance-mod support

- SamurAI reads active game rules directly from the running match—building
  costs, market prices, unit health, weapon ranges, damage tables, taxes, and
  production rates—grounded in Stronghold Crusader 1.41 rules verified against
  the OpenSHC engine source ([ai/corpus/](ai/corpus/),
  [docs/shc_corpus/](docs/shc_corpus/), and [tools/shc_kb.py](tools/shc_kb.py)).
- This lets the bot adapt automatically to both Vanilla 1.41 (Steam and clean
  installs alike) and UCP3 balance mods such as Ascension without hardcoding
  mod-specific values.
- Saved yield estimates and match memories are separated by each ruleset's live
  balance fingerprint so Vanilla installs share learned experience cleanly
  while modded games never mix with Vanilla memories.
- Economy, opening, and battle decisions account for worker travel distances,
  live weapon ranges, siege damage rules, and same-tick resource reservations
  across different balances and starting golds.

### Battle, garrison, siege, and free-for-all improvements

- **Castle garrisoning and multi-tower defense.** SamurAI builds layered
  multi-tower bastions, places archers and crossbowmen onto towers and
  gatehouses using confirmed climbable roofs, guards gatehouses and shields
  vulnerable fronts, and tracks positive and negative fear-factor trade-offs
  ([ai/brain/fortress.py](ai/brain/fortress.py),
  [ai/brain/garrison.py](ai/brain/garrison.py),
  [ai/brain/fear.py](ai/brain/fear.py)).
- **Coordinated sieges and breaching.** Engineers construct siege equipment
  from safe in-range firing positions, catapults and trebuchets reload stone
  automatically when running low, portable shields advance ahead of shooters,
  and assault waves commit cleanly once a breach opens instead of stalling or
  oscillating ([ai/brain/siege.py](ai/brain/siege.py),
  [ai/brain/emplacement.py](ai/brain/emplacement.py),
  [ai/brain/army.py](ai/brain/army.py), [ai/brain/strike.py](ai/brain/strike.py)).
- **Matchup-aware recruitment and harassment.** Both Mercenary Post and
  European Barracks recruitment choose counters based on observed enemy forces
  and live game stats, while horse archers and raiding squads dodge incoming
  fire, retreat on time, and target exposed workers rather than walking into
  fortified kills ([ai/brain/riders.py](ai/brain/riders.py),
  [ai/brain/raid.py](ai/brain/raid.py), [ai/brain/weave.py](ai/brain/weave.py)).
- **Teamplay and free-for-all awareness.** In team games (such as 2v2), SamurAI
  sends relief troops to allies under attack, coordinates shared assault
  targets, and ships surplus goods as tribute. In free-for-all matches, it
  ranks opponents by threat and vulnerability, avoids getting caught between
  two fronts, and keeps solo seats strictly isolated when team numbers are
  zero ([ai/brain/diplomacy.py](ai/brain/diplomacy.py)).
- **Fair observation and multi-seat execution safety.** Every seat observes the
  match through a fair visibility filter that hides enemy traps, underground
  tunnelers, and private economy data, while verified building and unit
  targeting prevents stale orders from landing on recycled slots across
  multi-seat runs ([ai/observe/](ai/observe/),
  [ai/hands/hands.py](ai/hands/hands.py), [ai/run.py](ai/run.py)).

### Custom AI personalities, creator tools, and fair league runner

Players and contributors can create, tune, test, and package custom Stronghold
Crusader AI opponents through readable JSON configuration files—without editing
core bot code:

- **Five ready-to-play AI personalities.** The declarative strategy layer
  ([ai/mind/](ai/mind/)) ships with five distinct personalities under
  [ai/personalities/](ai/personalities/): `assassin_raider` (fast early raids
  and pressure), `eco_boomer` (rapid economy scaling), `quartermaster` (team
  support and steady macro), `siege_fortress` (heavy fortifications and siege
  engines), and `sovereign` (adaptive all-rounder). Counter-picking against
  observed enemy armies is strongest in `sovereign` and `siege_fortress` by
  personality design, while specialist archetypes stay true to their core
  playstyle.
- **Offline AI creator tool.** Use [tools/creator.py](tools/creator.py) (or
  `uv run selfaware author`) to scaffold a new personality, validate settings,
  preview decisions, simulate how strategy switches behave under both Vanilla
  and Ascension balances, compare two personalities side by side, and export a
  finished AI. See [docs/CREATOR.md](docs/CREATOR.md) for the step-by-step
  creator guide.
- **One-step UCP3 plugin and play packaging.** [tools/ucp_series/](tools/ucp_series/)
  builds ready-to-install UCP 3 AI plugins (pre-built series templates live in
  [plugin/ucp-series/](plugin/ucp-series/)) alongside updated standalone play
  package scripts in [tools/windows/play_package/](tools/windows/play_package/).
- **Fair head-to-head match and league runner.** [tools/league/](tools/league/)
  schedules mirrored multi-seat matches (swapping map seats and starting
  corners), verifies worker installs before running, enforces separate rating
  tracks per game balance so modded and Vanilla results never mix, and produces
  rating and playstyle diversity reports.

The new `BotRuntime` currently operates on recorded observations. The current
live bot is `selfaware.runtime.live.erstes_spiel`; its policies and external
game requirements are preserved. Launch existing modules with `uv run selfaware
run <name> [arguments]`, or `uv run python -m <module>`. `uv run selfaware modules`
lists all 184 relocated module names. Missing external
VillageStudio files and known connector defects are documented in the backlog;
a green offline check does not establish live-game readiness.

This repository collects the reverse-engineering handbook behind that goal:
memory addresses, data structures and measured in-game behaviour for
Stronghold Crusader / Crusader Extreme under UCP3.

## Contents
- [Wissensstand.md](docs/research/Wissensstand.md) - the handbook: what is known about the AI build lists, units,
  tiles and walls, and the runtime. Every fact carries a confidence mark
  (proven / measured / read-from-code / assumed).

## Status
Early research. Assumptions are labelled and must not be relied on.

## Pflicht nach jeder Partie: alles ins Repo (Daniel 17.10.2026)

Jeder Rechner (Laptop, Desktop-PC, jede Sitzung) committet und pusht nach jeder
echten Partie, spaetestens vor dem Eintrag im `docs/research/Wissensregister.md`:

1. **Die Mitschrift** `data/research/<name>_konsole.txt`. Ihre ersten Zeilen sind
   `CODE-KENNUNG ...` und `START-BEFEHL Instanz N: uv run python -m selfaware.runtime.live.erstes_spiel ...`
   (schreibt `erstes_spiel.py` selbst). Wer nicht ueber `erstes_spiel.py`
   startet, schreibt den vollstaendigen Aufruf von Hand als erste Zeile.
2. **Alles, was die Partie neu angelegt hat und zum Nachspielen noetig ist:**
   `data/research/start_<karte>*.json`/`.txt`, `data/research/eroeffnung_plan_<karte>.json`,
   `data/research/baeume_*`, `data/research/rohstoffe_*`, Saat-Dateien.
3. **Das Lageprotokoll** `data/research/lage_<stempel>_i<n>.jsonl.gz`, wenn es kleiner
   als 50 MB ist. Alles Groessere (Lageprotokolle, Kern-Protokolle, Auge-Laeufe) kommt in den
   Datenordner neben dem Repo (`../Selfaware-AI-daten`, B-192 Schritt 6, 15.11.2026):
   `python -m selfaware.tools.checks.datenordner auslagern` zeigt, was hinueber gehoert,
   `... auslagern --tun` verschiebt es und traegt Pfad, Groesse und Pruefsumme in
   `data/research/datenordner.json` ein (das gehoert dann in den Commit), `... pruefen` muss
   gruen sein. Die Auge-Werkzeuge schreiben ihre Laeufe gleich dorthin.
4. **Die Umgebung, wenn sie anders ist als zuletzt notiert:** Karte, Gegner-KI
   und deren Plugin-Fassung, Instanz, geaenderte `ucp-config.yml`-Stellen und
   die Pruefsumme der `ucp/villagestudio/logik.lua`. Aendert sich die
   `logik.lua`, kommt die neue Fassung als Kopie nach `bridge/snapshots/`.

Die Registerzeile einer Partie nennt den Dateinamen ihrer Mitschrift.
Ohne diese Dateien kann kein anderer Rechner einen Lauf nachspielen oder
auswerten (17.10.: der Laptop musste Karte und Schalter von 1017a-g raten).
