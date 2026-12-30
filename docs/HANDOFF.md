# Handover of 30.12.2026, evening (session SAI) - read this first

Newest state on top. What stood here before is kept below, unchanged. This part is for whoever goes on while the session SAI
rests: Codex takes the tasks C1 to C4 (code and tests), Pi the two orders P1 and P2 (reading only).

## What was changed last, and what is proven

The trial match of 30.12.2026 (!KOphase Map 1, place 3 with a human ally against Nizar) showed five faults. All are changed in
`ai/`; the tests are green, **none of it has been seen in the game yet**.

| Fault in the match | Cause, measured | Now |
|---|---|---|
| eight swordsmen beside her lord without need | she took Nizar to have as many assassins as she had raised herself | `run.Player.his_assassins`: only those she has seen |
| first inn at tick 15,837 | men of a strike took all gold | `Player.castle_wants`, `army.kept_from`, `strike.Strikes.first`: gold goes where it brings more for a tick |
| recruiting post fell only at tick 3,600 to 5,083 | it was worth 90 gold to her, less than a hovel | `raid.TRAINS` (post 1,097, barracks 2,378 gold, from 27 records), a granary at its whole worth |
| no ring | it waited for free diggers she never had | `mason.py`, `Player.rampart`: begins from the first look on, stone of the start is kept |
| men shot while they waited or fought before his walls | only distance counted, not the free line of a shooter | `cover.Scene.covered`, `shot`, `strike._lets_him_come` |

Direction set by the owner on 30.12.2026, instead of "the fastest win": keep every enemy small (recruiting buildings, granary) while
her own economy grows. A lord who raises nobody any more can wait. No "only if" rules by kind of unit or opponent: what brings more decides.

## Tasks for Codex

Each in a git worktree and on a branch of its own, `wip/codex-<issue>`, cut from `main`. Do not merge into `main`; SAI reads and merges.

### First of all: why the strike of the match 20261230T121929Z failed (C0, issue #420)

Codex leads from here and also hands reading and counting work to Pi. Nothing of C0 is built yet; main holds no half-done work.
Measured in the record of that match (scripts wodurch.py, posten.py, sturm3.py in the evidence folder 2026-12-30_partie-probe):

- The enemy's mercenary post NEVER fell. One single assassin was sent at it (order at tick 2,287), struck one blow (300 to 230 health) and
  died of arrows. Her line "reisst bei Platz 2 ab" only means that somebody begins.
- No order at the post followed until tick 2,865. Then she sent 25 men at his lord (chance 0.58). He had 30 soldiers, and 46 when they
  arrived, for the post went on recruiting. 24 of her 27 fell.
- From tick 850 to 1,529 she gave that strike a chance of 1.0 and put her gold into it man by man.

Tasks, in this order, each with tests:

- **C0a - `ai/brain/wave.py`, `played()`** (read in the code, not yet tried): whether a house falls is reckoned with the health of ALL men who wait
  there, not of those who go to that house. So one man at the post seems to live. Reckon loss and survival for each house from its own men;
  `_waves()` must then weigh a further man by the better chance, too, not only by the fire he saves. See also MEN and LEAST in `aims.py`.
- **C0b - `ai/brain/aims.py`, `growth()`**: for a lord without a table (Nizar, a human) it only prolongs the growth she saw, so nothing at the start
  and nothing after a pause. Add Nizar to `ai/catalog/garrisons.json` from recorded matches (never from the game's own files, FAIRNESS.md F5);
  for a human start from the mean of the known lords (`garrison.at`).
- **C0c - `ai/brain/strike.py`, `_think()`**: why did nobody go at the post between tick 2,407 and 2,865? Cause not known yet.
- **C0d**: at tick 2,865 the wave stood at 82.0 and the storm at 35.4, and she stormed: the wave is multiplied by one minus the chance of the
  storm. With a true chance this may settle itself; measure before changing it.
- **Then the same match again**, after asking the owner. Look at: tick at which the post is GONE from the building list, men lost, ring, first inn.

No rules of the form "only if": benefits are compared. More weight on recruiting buildings and the granary, two men where one is too few,
no masses of assassins, and an economy that grows while the enemy cannot rebuild.

**Work for Pi, handed out by Codex** (`py -3.11 -X utf8 C:/Tools/Eigene/Pi-Auftrag/pi_auftrag.py neu|los|liste|urteil`; P1 and P2 are done, judged good):

- P3, for C0b: how many shooters and other fighters Nizar has at every 250th tick, one table per recorded match, before he is attacked.
- P4, for C0c: every order to her assassins between tick 1,600 and 2,900 of that match: tick, men, verb, goal, reason.
- P5, for #384: every line of her protocol on the ring, the moat and stone, with its tick.

Pi only reads and counts. Every result is checked against the source by a script before it is used, and gets a verdict.

- **C1, issue #418 - done by SAI on 30.12.2026, nothing left for Codex.** `run.Player.his_assassins` counts, for every enemy alike, the
  assassins her soldiers have seen, less those she saw fall. The tables "assassins" and "assassins_at_once" are gone: no player sees that.
- **C2, issue #416 - recruit by benefit.** A new module `ai/brain/choice.py` without any input or output: given the purposes with their worth and
  the kinds she can recruit with price and strength (`ai/catalog/*.json`, `battle.py`), which man next brings most for his gold. All kinds
  for all purposes. Not wired into `army.py` yet. Done when: tests cover European and Arabian kinds, shooters, and "nobody is worth it".
- **C3, issue #414 - siege engines.** The hands exist (`ai/hands`), the reckoning of the place exists. Missing: when an engine is worth its gold against a
  recruiting building behind walls. Reckon it as an `aims.Aim`, so that it stands beside houses and lord and the best rate wins. Done
  when: a test with a walled-in post chooses the engine and one with an open post chooses men.
- **C4 - records of the trial.** `selfaware run partie_lernen` for the matches 20261230T113659Z and 20261230T114333Z. Do not add
  `data/research/matches/` as a whole: it is untracked on purpose until SAI has decided what goes into the public repo.

## Orders for Pi (already in its sandbox)

- **P1** `gruende-fuer-kaempfer`: every place that asks for swordsmen, with its conditions (helps C1).
- **P2** `partie-was-gekauft`: where her gold went in the second match, from her own log.

## Left for SAI

1. The same match again, with photos: ring, inns, tick at which the post falls, men lost while waiting; what the eye costs (#417).
2. Not seen in the game: filling of moats (#388), the siege orders (#414), workers at a shut gate.
3. A new package for the human opponent. The two released on 30.12.2026 do not hold any of the changes above.
4. Later: mounted archers and other mercenaries (#410), knights and shields (#415), a walled-in enemy with a moat (#419).

## Rules that hold for everybody

- Never start, end or restart the game without the owner's yes. Files in the main folder do not change while a match runs.
- This repo is public: no sentences of the owner, no player names, no user paths in code, comments, commits or issues.
- Every constant carries `# source:` on its line. What is not measured says so. No time values of one's own.
- Stage files one by one, name the issue in the commit, never force-push, nothing in repos of DATADRUCK.
- Tests: one file `py -3.11 -m pytest -q -p no:cacheprovider tests/test_<name>.py`; the whole suite once before a commit, with
  `DD_ALLE_TESTS="vor dem Sichern"` in front. `uv run selfaware` fails here at the moment; use
  `PYTHONPATH=src py -3.11 -m selfaware.tools.planning.backlog fokus`.

---

# Handover of 28.12.2026 (session SAI, laptop)

Newest state on top. What stood here before is kept below, unchanged.

## Where everything is

| What | Where |
|---|---|
| finished state, all tests green (5,725 passed, 6 skipped, 28.12.2026 11:24) | `main` on GitHub: e4c8fccf and the documents after it |
| session WEG: ways, castle ring, joint storm, and how to run the bench of replayed matches | [HANDOFF_ways_2026-12-28.md](HANDOFF_ways_2026-12-28.md) |
| the lexicon | github.com/DanielFleger/shc-lexicon, main 451fbe62 |
| full history with every old branch, the evidence, sheets, game, saves, transcripts, memory | Daniel's disk, folder `SamurAI-Sicherung_2026-12-28` (start with `LIES_MICH.md` there) |

The 86 commits since faf9b409 were written anew before the upload: the code of each is the same, but sentences of Daniel's
in comments and commit messages were taken out, because this repo is public. So the hashes named in evidence, notes and
issues of 25. to 28.12.2026 are the OLD ones. The table old -> new is [commits_old_new_2026-12-28.tsv](commits_old_new_2026-12-28.tsv);
the old commits themselves are in the bundle on the disk (`2_Code/buendel`).

## What SamurAI can do now, and what is only reckoned

- Seen in the game (probe matches 19 to 67, up to 27.12.2026): opening, economy, workshops with crossbows, raids with slaves,
  hunts, storms at a lord by two places together. Two Snakes: won in every full match. Wolf and Saladin: 11 of 22 full
  matches won, the last four in a row (60, 62, 63, 67).
- NOT seen in the game yet, only replayed: (1) both places gather on one common tile, re-stack before they come apart and
  storm from there at once, without needless climbing; (2) the storm reckoning that sees who comes late, with one table
  instead of four. In twelve replayed matches the first lord falls 397 ticks sooner (+- 121), the second 755 (+- 253);
  (3) the walls of a beaten lord leave her map when his castle goes (f7810fc1): 12 of 12 replayed matches with both lords down
  instead of 11. In the next match look 300 to 900 ticks after the first fall whether her men leave his castle;
  (4) the fixes for the 14th checker's findings (e4c8fccf; report: `belege/2026-12-27_klicken/pruefer14/bericht.md` on the disk).
  The one that cost men: whom she called back from a lord heard the old attack order again. Also: one man shut in behind his walls
  no longer takes the common tile from all others, men in the field are reckoned at a walk, a stop holds up nobody else.
  In the same twelve replayed matches both lords fall in 12 of 12, 0.2 storms a match are broken off instead of 0.6 and none
  fails; the first lord falls as before, the second one 244 ticks later (+- 173: not proven to be worse, but look at it). The
  replay does not hold the calls back themselves.
- The ring (low wall, moat, gate with drawbridge) is built by its own code; see `ai/brain/ring.py`, `mason.py`.

## Next steps, in this order

1. Probe match 68, to see the four new things in the game: two SamurAIs against Wolf and Saladin, Close Encounters, speed 90.
   Ask Daniel before EVERY start of the game; the question was put to him and is not answered yet.
2. An open lead: both places have 29 to 33 assassins by tick 2,000 but set off only at about 2,700. Why is not known.
3. Why the second lord falls a little later in the replays since e4c8fccf (file `gegenproben_2812/nachspiel_ergebnis.txt` beside
   that report). Supposed, not measured: men in the field are reckoned slower now, so she waits for more of them.
   Not the cause (24 replays more, `gegenproben_2812/nachspiel_ohne.txt`): the slower pace of men in the field (8,571 without it, 8,575
   with it) and the choice of the common tile (8,583). Left to look at: `army.stays`, `Strikes._ends` and `Player.hand_on`.
4. Finding 7 of that report (small): the men can be sent once to another tile and back. The rule "who are enough do not wait for a
   few from far away" was tried on the bench and left out: with the one table of luck it does harm (HANDOFF_ways_2026-12-28.md).

## How to run things

- Tests: `py -3.11 -m pytest -q -p no:cacheprovider tests/test_<name>.py`; the whole suite with
  `DD_ALLE_TESTS="vor dem Sichern"` in front. After a cold start `tests/test_architecture.py` can hit its 10-second limit
  once, because it reads 640 MB; run it again.
- Everything that is done with the game goes through the commands listed in `Claude - SHC Befehle/BEFEHLE.md` (on the disk).
- What she may do in a match: `docs/FAIRNESS.md`.

## Waiting for Daniel

Acceptance of the points in work (#373 to #378, #380, #381, #383, #385 to #389), and the questions in
`4_Blaetter/SAI/SAI_2026-12-27_abschluss-nachmittag.html` on the disk (gold reserve, gathering of recruits, an order for filling
moats, the ring when it does not pay, what she may know of killing pits).

---

# GamerGrill / next-agent handoff

## Start here

The current implementation has been moved into the package structure, not left
in a parallel flat source tree. See [ORGANIZATION.md](ORGANIZATION.md) for the
full repository map and [relocations.json](relocations.json) for every old/new
path and original content hash.

- `src/selfaware/runtime/live/`: current live runner and orchestration.
- `src/selfaware/{macro,micro,strategy,services,learning,telemetry}/`: existing
  policies, models, queries and analysis, sorted by responsibility.
- `src/selfaware/game/ucp/`: existing native/file-channel helpers.
- `src/selfaware/{domain,coordination,runtime,game,execution}/`: typed offline
  framework contracts alongside explicitly named current implementation modules.
- `src/selfaware/tools/`: setup, analysis, checks and live experiments.
- `data/research/`, `docs/research/`, `docs/plans/`, `research/native/`,
  `bridge/snapshots/`, `assets/ai/`: evidence, knowledge, plans and assets.

The current task/status source is the [GitHub issues](https://github.com/DanielFleger/Selfaware-AI/issues)
(since 15.11.2026; titles keep the old B-number); read the focus with
`uv run selfaware run backlog fokus`. The engineering acceptance details in
`BACKLOG.md` link back to those point IDs.

The framework does not yet drive the real game. A green CI run proves the
offline contracts, relocation integrity, selected existing checks and Python syntax; it does not prove live matches or
fix the original connector. Read [BACKLOG.md](BACKLOG.md) before live work.

This organization work starts from upstream `58a0d50`, which already includes
the opening optimization (`813a98b`) and the separate
[Audit_Sharky.html](research/Audit_Sharky.html). Those upstream changes are preserved.
Latest upstream through `a1f41a2` is merged, including the active backlog tool,
B-114 command/player research, the B-115 Rust DLL and Lua loader,
post-match training, the paired 1v1 learning loop and B-132 army budgeting.
Research, match records and Ghidra captures are preserved. The path manifest uses that updated source baseline. The earlier
source audit in `audit/` remains pinned to its `7b994b7` baseline.

## Fresh checkout

Install uv 0.12.9, then run from the repository root:

```sh
uv sync --locked --extra dev
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run selfaware doctor --offline
uv run selfaware replay tests/fixtures/legacy_sample.jsonl
uv build
```

Python 3.11 is the default in `.python-version`; CI covers Windows/Linux on
Python 3.11 and 3.14. `uv.lock` pins resolved dependencies. The base package has
no third-party runtime dependencies and never discovers/starts a game on import.

For optional legacy libraries and Lua audit probes:

```sh
uv sync --locked --extra dev --extra legacy --extra audit
```

Do not run every `*_pruefen.py` script indiscriminately: some launch or modify
real games. The new `tests/` suite is offline. The historical audit runner is a
separate read-only diagnostic described in [audit/README.md](../audit/README.md).

## Inspect real recorded state

```sh
uv run selfaware replay data/research/lage_20261018_162313_i1.jsonl.gz --player 1 --limit 3
```

Specify the actual player whose `st` values the trace records. A trace does not
reliably encode that identity itself. Omitting `--limit` reads the complete
file. The decoder verifies tick coherence and table shape; any failure names
its source line. Inspect damaged traces instead of suppressing the error.
For example, the real trace above has a known tick mismatch at line 37; see
`DATA-01` in the backlog. The three-sample command is a successful schema smoke
check, not an assertion that the entire archive is clean.

## Before actual-game debugging

1. Obtain the real VillageStudio project/module, its building catalogue and
   `VillageStudio/werkzeug/instanz.py`. They are not contained in this repository. Capture
   their authoritative source/revision and hashes; do not fabricate replacements.
2. Copy `configs/local.example.toml` to `configs/local.toml` and fill actual
   paths and installed module SHA256. Run:

   ```sh
   uv run selfaware doctor --config configs/local.toml
   ```

   Exit code 2 means live setup remains blocked/unverified. The doctor only
   reads files and reports hashes; even matching files are not native API tests.
3. Read `bridge/README.md`, `audit/AUDIT.txt`, `README.md`'s match-record rule,
   and the map/opponent/environment entries in `docs/research/Wissensregister.md`.
4. Existing scripts retain their Steam installation default and `SHC_*` instance/
   player settings. `SELFAWARE_VILLAGE_STUDIO_PATH` now also selects the external
   catalogue/helper folder used by the relocated tools. Read the path and
   runtime-state migration notes in [ORGANIZATION.md](ORGANIZATION.md) before
   invoking a live tool. TOML diagnostics do not reconfigure the old sender.
5. Resolve the connector blockers with isolated failure tests, then validate
   one controlled native operation at a time using the actual module.

## Next implementation boundaries

Read the [strategy expansion design](plans/STRATEGY_DESIGN.md) for the requested
aggressive/defensive repertoire, state transitions, castle construction phases,
technology prerequisites and evaluation scenarios. B-133 delivers that design;
B-134 through B-139 remain implementation points. Reuse the existing raid,
guard and granary-ring behavior as the first migration slices.

Follow the authoritative backlog focus. B-96 selects Rust for the native core,
and B-115 is built upstream. Its crate is now in `crates/samurai-kern/`;
[build it explicitly for 32-bit Windows](../crates/samurai-kern/README.md).
The upstream native-check evidence is preserved, and Windows CI compiles the DLL.
No game was run to revalidate native behavior during this organization work.
Keep the Python offline harness/current policies as a baseline while that core develops. `LIVE-01` describes acceptance for
a reliable single-owner UCP
GamePort with typed request/results and observation-based effect confirmation.
Apply the GamePort ownership/evidence contracts across that native boundary.
Use the existing channel as a starting transport. Its wire contract must be
verified against the missing init.lua before making it the new executor.

After that, migrate one defense/raid task behind `runtime.Engine` and route all
its commands through the coordinator. Do not enable a migrated task alongside
an unrestricted legacy writer that can command the same units.

## How to build on the framework

- Subclass `runtime.Engine`; override `propose(snapshot)` and optionally
  `on_start(session)`, `on_outcomes(outcomes)` and `on_end()`.
- Return immutable `Intent`s using logical `Command`s. Give each intent a
  producer-specific ID, source snapshot, deadline, explicit actors/targets,
  complete resource cost and reason. Higher numeric priority wins fresh conflicts.
- Reuse the ID while it is pending. A deliberate new attempt gets a new ID;
  historical IDs stay deduplicated for the game epoch.
- Implement/extend GamePort separately. A transport receipt is never game
  success. Verify postconditions from later samples and emit typed outcomes.
- Start with the failure scenarios in `tests/test_runtime.py`,
  `test_execution.py`, `test_coordination.py` and `test_replay.py`.
- Record behavior compatibility and policy-strength improvement separately.
  Replaying an old future does not measure the result of different actions.

## Repository transfer

No automated action transfers ownership or assumes GamerGrill credentials.
The workflow, package and local configuration contain no owner-specific API
credentials. After the owner transfer, update the clone's origin as needed,
check Actions availability/permissions, run the offline checks, and configure
the receiving machine's paths. Preserve the PR/commit history and research
provenance. Pinned reference links identify the sources used in the audit.

## Evidence and current limits

The audited live-code baseline is `7b994b7`. Original Python/Lua syntax and
data-schema checks succeeded; the legacy runtime was not played or benchmarked.
The audit found reproducible channel/rule/native-call defects and missing
VillageStudio dependencies. Its raw generated outputs are deliberately ignored;
the reproducible runner and written findings are versioned.

No real match was run during this organization work. After every future actual
match, preserve and commit/push the evidence required by the existing root rules.

The upstream backlog inventory references one console log absent from the source
checkout: `data/research/samurai_20261019_211644_sp2_konsole.txt` (B-105). The
backlog view continues to flag it as missing; obtain the original evidence
before reproducing or evaluating that run.
The B-116 desktop shortcut is also specific to the original machine and absent
here. Its external path remains in the backlog rather than being fabricated.
