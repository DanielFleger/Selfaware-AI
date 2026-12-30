# Arbeitsregel fuer dieses Repo

Nach jeder echten Partie: Mitschrift (mit START-BEFEHL-Zeile), neu angelegte Karten-/Plan-Dateien,
Lageprotokoll (unter 50 MB) und geaenderte Umgebung committen und pushen.
Einzelheiten: README.md, Abschnitt "Pflicht nach jeder Partie" (Daniel 17.10.2026).

## Development and agent handoff

Read `docs/HANDOFF.md`, `docs/ARCHITECTURE.md` and `docs/BACKLOG.md` before new
implementation, then consult `docs/ORGANIZATION.md`. The current bot is sorted
into `src/selfaware/` by responsibility; `runtime/live/erstes_spiel.py` remains
its live entry point. Research evidence is in `data/research/`, archived
knowledge/plans in `docs/research/` and `docs/plans/`, Lua copies in
`bridge/snapshots/`, and AI assets in `assets/ai/`. `docs/relocations.json` maps
every old path and records original content hashes. Preserve that provenance.

Use `uv sync --locked --extra dev`, `uv run pytest`, `uv run ruff check .`,
and `uv run ruff format --check .`. The `tests/` suite is offline. Some existing
`selfaware.tools` modules start or modify a real game; inspect them before execution.

Policies receive immutable snapshots and return proposals. Keep game I/O and
native addresses in the adapter/execution boundary. Instance/player/game epoch
must be explicit; a receipt or queued command is not an observed effect.

The live GamePort and original connector defects remain implementation work.
Do not claim a live fix from offline tests alone. Record actual native/module
versions, postconditions and match evidence separately from policy improvement.

## Authoritative work tracking

Follow the backlog/focus rules in `CLAUDE.md`. The GitHub issues of this
repository are the one task/status list (since 15.11.2026; the former
`docs/backlog/backlog.json` was migrated there, titles keep the old B-number).
Use `uv run selfaware run backlog fokus` before work/reporting, work only on
the highest-impact issues (label "Impact: hoch", set only with Daniel's yes),
register or select the user-authorized issue,
and include `#n` (or the old B-number) in commits. Close, never delete.
`docs/BACKLOG.md` contains linked engineering acceptance details.

## Stronghold Crusader Knowledge & OpenSHC Ground Truth (Mandatory)

**NEVER guess Stronghold Crusader unit stats, building costs, formulas, or mechanics from memory or community wikis.** Always query the offline OpenSHC-verified knowledge CLI and verify in `S:\Projects\UCP\OpenSHC\src\OpenSHC` first:

- CLI (`<200ms`, pure stdlib): `uv run python tools/shc_kb.py {search|unit|building|mechanic|openshc} <query>`
- Curated corpus & myth audit: `docs/shc_corpus/` (`WIKI_VS_OPENSHC_CORRECTIONS.md`, `01_ECONOMY_AND_POPULARITY.md`..`05_UCP3_CALENDAR_MODULES.md`, `openshc_index.json`, `wiki_articles.json`)
- Authoritative C++ source: `S:\Projects\UCP\OpenSHC\src\OpenSHC` (plus `S:\Projects\UCP\OpenSHC-Tools-AI\canonical\openshc-facts.v1.json`)
- Cross-agent skill: `.agents/skills/shc-openshc-mastery/SKILL.md` (also mirrored in `S:\Projects\UCP\.{agents,claude,codex}\skills\shc-openshc-mastery\`)
