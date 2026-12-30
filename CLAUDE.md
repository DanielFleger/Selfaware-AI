# Arbeitsregel fuer dieses Repo

**VOR JEDEM SPIELSTART (Daniel 15.11.2026):** erst Daniel fragen - Karte, Gegner, Teams, Positionen, Gold. Fragebogen und Weg:
`../VillageStudio/doku/Partie-starten.md`. Nie per Skript starten; die Startsperre in `befehl.sende` verwirft `eigenesGefecht`
ohne `data/research/partie_freigabe.json` mit Daniels Wortlaut.

Nach jeder echten Partie: Mitschrift (mit START-BEFEHL-Zeile), neu angelegte Karten-/Plan-Dateien,
Lageprotokoll (unter 50 MB) und geaenderte Umgebung committen und pushen.
Einzelheiten: README.md, Abschnitt "Pflicht nach jeder Partie" (Daniel 17.10.2026).

Backlog = die GitHub-Issues dieses Repos (Daniel 15.11.2026 19:49: "wie ein klassischer Backlog in GitHub ... sofort von ueberall
und egal welcher Sitzung"; 19:53: nur noch die Punkte mit hoechstem Impact). EINE Liste: https://github.com/DanielFleger/Selfaware-AI/issues
- die fruehere docs/backlog/backlog.json ist dort als Issues uebernommen (Titel beginnt mit der alten B-Nummer) und liegt nur noch in der
Git-Geschichte. Neue Arbeit zuerst als Issue anlegen (`uv run selfaware run backlog neu --kategorie ... --unter ... ...`, Kategorien in
`docs/backlog/kategorien.json`: Spielstart/Bedienung, Kampf, Wirtschaft, Struktur, KI-Denken), jeder Commit nennt seinen Punkt (`#n` oder
die alte `B-n`) in der Nachricht, danach Stand setzen (`uv run selfaware run backlog stand #n gebaut --commit ...`); `backlog pruefen`
muss 0 Commits ohne Punkt melden. Nie loeschen, nur schliessen. Daniel 19:53: "wir machen nur noch die Punkte mit hoechstem impact
value" - welche das sind, traegt das Etikett "Impact: hoch", vergeben nur mit Daniels Ja; was gerade dran ist, traegt "Fokus" bzw. "in Arbeit". Vor jedem Schritt und jedem Bericht `uv run selfaware run backlog fokus`.
Jede Partie wird Trainingsdaten (Daniel 19.10.2026 22:48): nach jeder Partie `uv run selfaware run partie_lernen <konsole> <lage>`
(die SamurAI-Wache startet es am Partieende selbst) - eine Zeile je Partie in `data/research/lernen/partien.jsonl`; Lehren ins
Wissensregister, offene Folgen ins Backlog.

**Zwischenziele getrennt von Dauerzielen, keine Leichen (Daniel 24.11.2026 20:11):** "solche zwischenziele klar getrennt ... von "longterm zielen" ... archiviert und dann spaeter verallgemeinert ... wichtig ist das solche leichen nicht mehr unerkannt im code bleiben". Jedes Modul der Modulkarte hat in `configs/modulziele.json` seine Zielart (dauerziel, zwischenziel mit Datum und Satz, archiv mit Nachfolger, offen) mit Quelle und wer sie eingestuft hat. Ein neues Modul bekommt sie im selben Commit. Kein Modul haengt an einem Schalter, der ein Zwischenziel war (Beispiel: die Lord-Wache unter `if streitkolben:`). Pruefung: `python -m selfaware.baukasten.leichen` (jede Partie schreibt sie ins Lenker-Protokoll); Faenger: `tests/test_leichen.py` wird rot, wenn ein Dauerziel in der Partie-Aufstellung nicht laeuft.

Read [AGENTS.md](AGENTS.md), [docs/HANDOFF.md](docs/HANDOFF.md), and
[docs/ORGANIZATION.md](docs/ORGANIZATION.md). Direct user instructions determine
the active task; register that task before changing focus.

## Stronghold Crusader Knowledge & OpenSHC Ground Truth (Mandatory)

**NEVER guess SHC unit stats, building costs, game mechanics, or strategies from memory.** Query `tools/shc_kb.py` and verify against `S:\Projects\UCP\OpenSHC\src\OpenSHC` first:
- `uv run python tools/shc_kb.py unit <name_or_id>` | `building <name_or_id>` | `mechanic <topic>` | `search <query>` | `openshc <regex>`
- Verified cheat-sheets & wiki myth corrections: `docs/shc_corpus/` (`WIKI_VS_OPENSHC_CORRECTIONS.md`, `01..05_*.md`).
- Load skill `shc-openshc-mastery` before editing economy, combat, siege, or UCP3 logic.

## Tests

One file:  `py -3.11 -m pytest -q -p no:cacheprovider tests/test_<name>.py`
What a change can hit:  `py -3.11 -m pytest -q --testmon`
Whole suite:  `DD_ALLE_TESTS="vor dem Sichern" py -3.11 -m pytest -q -p no:cacheprovider` - once before a commit, not after every change.
  The selection sees only Python code that the test process itself runs. It misses code that runs in a helper process
  (the launcher tests in `tests/test_organization.py`), source files a test reads as text (for example
  `tests/test_architecture.py`, `tests/test_joch.py`) and data, docs or settings a test reads. After such a change: the whole suite.
  No PYTHONPATH needed: `pyproject.toml` tells pytest where the code is, `tests/conftest.py` hands it on to helper processes.

- A test waits for the thing itself (value, file, message, element), never a fixed time.
- If time has to pass (expiry, timer), move the clock in the test.
- Time limits live in ONE place: `pyproject.toml` for tests, `src/selfaware/limits.py` for code. No number at the call.
  A run ended by a limit is "hung, not measured", never "failed".
  On Windows, when a test hits the limit, the whole run stops there: the tests after it have not run. The output names
  the hanging test with file and line. On Linux (GitHub) only that test ends (read in the add-on's source, not tried).
- Test logic without the game; a run in the game only for what must be seen there.
- If the first selection run after your change in src/selfaware/runtime or src/selfaware/macro starts no test
  ('no tests ran'), no test runs that code. A test may still read it as text or start it in a helper process: search
  tests/ for the file name and run the whole suite. If nothing guards it, write a test for what it does today first,
  then change it. Judge each changed function on its own: a tested function in the same change hides an untested one.
  Logic only; the game is replaced by a stand-in, as tests/test_joch.py does.
- A test that is sometimes red gets `@pytest.mark.flaky_aside` and its cause is found, not repeated until green.
  The marker is only a label so far: the test still runs. What "set aside" does is not decided yet.
- After building, state the run time before and after, with the command.
