# Plan: command book per unit (Befehlsbuch)

Origin (Daniel, 17.11.2026): 17:46 "was halt in der noch fehlt sind die befehle pro einheit weil sonst weißt du ja nie warum eine einheit
jetzt gestorben ist, ist das ein grundätzliches programmierfehler oder ist ein wert nicht richtig kalibriert"; 17:50 "warum startest du das
spiel wenn dann solltest du ja die befehle notieren weil das macht so etwas wie meine frage insant beantwortenbar und fixbar vor allem";
17:52 "ja bauen solange du damit sicher so etwas sagen kannst sodass wenn mir sowas auffällt ich dir sofort bescheid geben kann und du genau
weißt warum bzw. warum nicht".

## Measured state (17.11.2026, probe 27/31)

- Every command to the game passes `game/ucp/befehl.py::sende` (command channel) or `game/kern_leitung.py::Leitung.auftrag` (ring to the
  Rust core). The core itself acts on units (zigzag, repeated attacks, waypoint chains) and writes `haende tick N: ... Einheiten [n]` lines.
- Recorded today: game state per round incl. per-unit intents (`lage_*.jsonl.gz`, keys `einheiten`, `eigen`, `intents`); channel commands
  only as text lines `BEFEHL Tick ...` in the lenker console (no source module); ring orders not at all; the core log
  `ucp/villagestudio/samurai_kern.log` is appended across games (1,190,749 lines, never truncated) but nothing says where a game starts.

## Build

1. `src/selfaware/telemetry/befehlsbuch.py` (new): one JSONL file per game next to the Lageprotokoll (`befehle_<stamp>.jsonl`), each
   line flushed at once (a STOP kills the lenker, nothing may be lost). Header line: Lageprotokoll, core log path and byte offset at start.
   Lines: `kanal` (execution tick, command, units, target, source code location) and `ring` (core tick, order type, unit, a, b, priority,
   deadline, client, source code location).
2. `befehl.sende`: structured entries from the same parser as the `BEFEHL` lines (`einheiten_eintraege`, one source), written to the book.
3. `Leitung.auftrag`: every ring order written to the book.
4. `erstes_spiel.py`: opens the book right after the Lageprotokoll with the same stamp and the current size of the core log.
5. `src/selfaware/tools/analysis/einheit_warum.py` (new): for units (numbers, or a type plus a tick window) one timeline: state per round
   (position, life, state, game target, walk target), intent (module, action, target, reason), channel commands, ring orders, core actions;
   death with enemies in range. Every change of the walk target or target in the game without a command in between is marked UNERKLAERT.

## Checks (each with a negative run)

- Unit tests: book writes channel and ring lines (book closed: nothing written); source location points to the calling module, not the
  sending code; the analysis marks a walk change without command as UNERKLAERT and one with command as explained.
- Real game (probe): share of walk/target changes of own units that the analysis cannot explain - reported as a number, with the
  unexplained cases listed. Only then "sicher".

## Not touched

The Rust core (its log already has per-unit lines), the wertung page, the gold work.
