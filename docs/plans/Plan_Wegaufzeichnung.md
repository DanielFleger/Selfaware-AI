# Plan: record path layer and building entrances (#365)

Daniel 17.11.2026 19:04: "Ja, einbauen" (question: build path layer + entrances into the recording, then a measuring game).

## Goal
Same-game check of the path model (shortest path on the game's path layer x tempo, entrance = first free reachable ring tile).
Today the lenker reads the path layer (whole map on first read / many new buildings, cut-outs otherwise) but overwrites
`abzug_spN/wegkarte.txt` each time; the lage protocol has no entrance per building.

## Changes (order)
1. `logik.lua` (live in Team-Liga `ucp/villagestudio/logik.lua`, old copy kept with date; repo snapshot
   `bridge/snapshots/logik_stand_20261117.lua`): `gebaeude.txt` gets two trailing columns `ex ey` = building +0x112/+0x114
   (same offset space as x/y +0x102/+0x104, Wissensstand line 2610, game_logic.lua gebaeude command).
2. `micro/tasks/waechter.py lies_gebaeude`: read `ex`, `ey` when present (positional readers only use >= checks - safe).
3. `services/wegkarte.py`: `SICHERN_NACH` (None = off) + `_sichern()` - after every successful `karte_holen` / `ausschnitt_holen`
   the raw text just read is appended as one gzip member to `wegebene_<stamp>.txt.gz` next to the lage file. One place, all callers.
4. `runtime/live/erstes_spiel.py`: set `wegkarte.SICHERN_NACH` when the lage protocol opens (same stamp as lage/befehle).
5. `tools/experiments/kern_vergleich.py`: ex/ey as known exception (kern does not read entrances).
6. Belege `weg_pruefen.py`: same-game mode - per walk the last map read before its start, cut-outs patched in.

## Measurements / negative runs
- Unit test `sichern`: two reads -> one file, two members, both readable; SICHERN_NACH None -> no file (negative).
- Unit test `lies_gebaeude`: 15 columns -> ex/ey; 13 columns -> None (old files).
- Full test suite, ruff, module map.
- Live (needs a game, Daniel decides map etc.): gebaeude.txt header has ex ey and values on the ring of the building;
  wegebene file grows with each WEGKARTE line in the lenker log (count equal).

## Risks
- logik.lua syntax error stops all commands -> load-check: reload message in ucp3.log after first command; keep old file.
- Size: whole map gz ~84 KB, about 7 whole + ~100 cut-outs per game -> estimate under 2 MB (to be measured).

## Deviation (17.11.2026 19:15)
Team-Liga loads logik.lua from `ucp/modules/selfaware-runtime-0.1.0.zip`, not from `ucp/villagestudio/` - probe 34 runs without
ex/ey. Path layer saving works (Python side). Entrances for probe 34 are read once at the end with the zip's existing
`gebaeude` command (ex/ey via gebaeudeVon). The zip gets the new logik.lua only with the game closed (Daniel decides when).
19:21 Daniel "Ja, tauschen": game closed (taskkill without /F), zip swapped (backup `.zip.vor-eingang-20261117`, 19 entries,
testzip ok), game restarted to main menu; lagebild there writes the header with `ex ey`. Values per building: next game.

## Not touched
Kern (Rust), decisions of the lenker, fairness (recording only, analysis after the game).
