# Selfaware-AI

Research toward Stronghold Crusader AIs that adapt on their own - reacting to the
live game state instead of following a fixed build plan.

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

The package supports Python 3.11+; CI covers Windows/Linux with Python 3.11 and
3.14. Offline checks require no game installation. `uv build` builds the package.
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
- **No hidden enemy assassins leaking into counts.** Enemy assassins whom no
  soldier of hers and no soldier of an ally is near enough to see are left out
  of everything her brain gets: people, threats, and the tiles somebody stands on.
- **No out-of-bounds scans or stale history across matches.** Both the live
  reader and the Rust game library stay strictly within the game's real unit and
  building tables and clear saved per-unit history whenever a match restarts or
  a slot is reused.

For the low-level bridge protocol, wall-flag checks, and memory-layout details,
see [bridge/README.md](bridge/README.md).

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
