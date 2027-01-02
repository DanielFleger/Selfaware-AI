# Selfaware-AI

Research toward Stronghold Crusader AIs that adapt on their own - reacting to the
live game state instead of following a fixed build plan.

## How SamurAI works

SamurAI plays Stronghold Crusader through a clean four-step loop that respects
what a human player can fairly see and do:

1. **See fairly (`ai/eye/`):** Reads the live match state through the UCP3 Lua
   bridge while hiding information a human player cannot see (such as stealthed
   enemy assassins outside vision range or hidden AI-lord troop limits; see
   [docs/FAIRNESS.md](docs/FAIRNESS.md)).
2. **Decide from real game rules (`ai/mind/` & `ai/brain/`):** Evaluates the
   economy, castle layout, and battles from actual Stronghold Crusader 1.41
   costs, travel distances, and combat math rather than scripted build lists.
   Decisions adjust automatically to both Vanilla 1.41 and custom mod balances
   such as Ascension 1.2.0.
3. **Act with verified orders (`ai/hands/` & `bridge/`):** Sends build, trade,
   recruitment, garrison, siege, and combat commands over the UCP3 bridge and
   checks that the game actually accepted each order before committing
   resources or moving on.
4. **Run fast (`crates/samurai-core` & `crates/samurai-kern`):** Speeds up
   heavy map, pathfinding, cover, and castle-ring math with an optional native
   Rust helper (`crates/samurai-core`, with automatic pure-Python fallback if
   not compiled), alongside the in-game 32-bit Rust steering DLL
   (`crates/samurai-kern`).

## How we improve the AI

- **Fast offline checks against real game rules:** Run
  `powershell -ExecutionPolicy Bypass -File tools/run_ci_local.ps1` to test
  economy, pathfinding, castle building, combat, siege, and Rust/Python parity
  offline in minutes against Stronghold Crusader 1.41 mechanics verified from
  OpenSHC—no running game needed, keeping cloud CI purely on demand.
- **Human-readable match logs and replays:** Every match writes a structured
  decision journal showing *why* each building was placed, *why* resources were
  reserved or traded, and *why* every squad moved, defended, or attacked, so
  mistakes can be replayed and diagnosed directly.
- **Fair head-to-head automated match testing:** Automated test harnesses run
  balanced series across starting gold tiers (`0k`, `2k`, `3k`, `10k`) and
  formats (`1v1`, `2v2`, `FFA`) with strict fair-vision profiles and locked
  test baselines so before/after changes are measured cleanly.
- **Custom AI personalities without writing code:** Use
  [`tools/creator.py`](tools/creator.py) (see [docs/CREATOR.md](docs/CREATOR.md))
  to scaffold, validate, simulate, compare, and package new AI personalities as
  simple JSON configuration files—ready to drop into UCP3 as standalone plugins.

## What is new in this unified branch

- **Latest gameplay updates + automatic mod balance support:** Combines recent
  upstream SamurAI upgrades (tree-by-tree woodcutter planning, tight keep
  rings, horse-archer raiding, moat clearing, and post-match learning) with
  live balance reading so prices, troop choices, workshops, brewing, chapels,
  and fear buildings adapt to both Vanilla 1.41 and mods like Ascension 1.2.0.
  Built-in personalities keep distinct identities, with unit counter-picking
  strongest in `sovereign` and `siege_fortress` by design.
- **Faster turns with zero game stutter:** Heavy map and cover math runs in
  optional native Rust (`crates/samurai-core`) with matching pure-Python
  fallback, faster focus-fire targeting, bounded caches, and shared planning
  across steps so large battles stay responsive.
- **Smarter fights, castle defense, sieges, and multiplayer play:** Improved
  worker hunting and kiting, cleaner assault timing and partial recalls,
  climbable tower and reachable wall garrisons, breaching closed plain walls
  with catapults/trebuchets and portable shields, range-checked siege spots,
  focused target selection in free-for-all games, and need-based ally tribute
  in team matches.
- **Safer bridge orders and honest resource budgets:** Each wall attack,
  building attack, and siege engineer order checks that its exact target still
  exists before firing and reports back whether the game accepted it; unified
  gold, wood, and stone budgets avoid double-counting defense reserves or
  overselling stone; and evaluation runs stay strictly isolated under locked
  baselines.
- **Custom AI tools and one-command local checks:** Complete CLI workflow
  (`tools/creator.py`) to build, test, and dry-run custom AI personalities
  offline, plus a local CI script (`tools/run_ci_local.ps1`).

---

The current bot and offline framework are organized together in `src/selfaware/`,
with separate packages for game access, live orchestration, macro, micro,
strategy, learning and telemetry. Start with the [repository map](docs/ORGANIZATION.md),
[agent handoff](docs/HANDOFF.md), [architecture](docs/ARCHITECTURE.md), and
[engineering acceptance details](docs/BACKLOG.md). Task status is maintained in
[the GitHub issues](https://github.com/DanielFleger/Selfaware-AI/issues).

The [strategy design](docs/plans/STRATEGY_DESIGN.md) develops the next behavior
ideas: sustained aggression, layered defense, phased castles, technology
choices and explicit state/decision gates, with linked implementation work.
To scaffold, validate, simulate, and package custom AI personalities, see the
[custom AI authoring guide](docs/CREATOR.md).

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

The package supports Python 3.11+; CI covers Windows/Linux with Python 3.11 and
3.14. Offline checks require no game installation. `uv build` builds the package.
Use `--extra legacy` for the old tools' Python libraries and `--extra audit` for
Lua audit probes. Dependency resolution is recorded in `uv.lock`.

The existing Rust game DLL is in [crates/samurai-kern](crates/samurai-kern/README.md),
including its explicit 32-bit Windows build command. It is compiled by Windows CI.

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
