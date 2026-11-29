# Glossary German – English (#367, stage 1 of the English switch)

Daniel 29.11.2026 12:39: "kompletter Code/Bezeichnungen auf English mit tests". 12:45 "Ja, so anfangen" to the plan
(sheet `Documents/DD-Berichte/SAI/SAI_2026-11-29_plan-heute.html`, point T2):

1. This glossary. **New code from 29.11.2026 is English** and uses the names below.
2. Then one module per step is renamed (first the ones the task catalogue needs, starting with
   `macro/wirtschaft.py` -> `macro/economy.py`). The old name stays as a forwarding import, all tests green,
   one commit per module.
3. A guard test counts German identifiers so the remaining work is visible.

Two kinds of names, never mixed:

- **Game things** (buildings, units, goods) keep the **OpenSHC code name** with its number from
  `data/research/enums_einheit_gebaeude.txt` (Daniel 25.10.2026: "nicht dass du jetzt mit Uebersetzungen kommst die
  dann wieder anders interpretiert werden koennen"). No own translation such as "horse_archer". In reports to Daniel the
  in-game German name from `cr.tex` comes first, plus code name and number on first mention.
- **Our own ideas** (things the game has no name for) get one English name each, listed here. A new idea gets its line
  here in the same commit.

## Game things (code name from the enum dump, German name from cr.tex)

| In-game German (cr.tex) | Used so far in our code / talk | Code name | No. |
|---|---|---|---|
| Kornspeicher | Kornspeicher | BT_GRANARY | 19 |
| Vorratslager | Vorratslager, Lager | BT_STOCKPILE | 10 |
| Söldnerposten | Soeldnerposten, Posten | BT_MERCENARYPOST | 8 |
| Obstgarten | Apfelplantage, Apfelfarm | BT_APPLEFARM | 32 |
| (not checked) | Weizenfarm | BT_WHEATFARM | 30 |
| (not checked) | Hopfenfarm | BT_HOPFARM | 31 |
| (not checked) | Milchfarm, Kuehe | BT_DAIRYFARM | 33 |
| (not checked) | Huette | BT_HOVEL | 1 |
| Bauer | Bauer | UT_PEASANT | 1 |
| (not checked) | Apfelbauer | UT_APPLEFARMER | 13 |
| Meuchelmörder | Assassine | UT_A_ASSASSIN | 73 |
| Berittene Bogenschützen | berittener Bogenschuetze, Reiter | UT_A_HARCHER | 74 |
| Streitkolbenkämpfer | Streitkolben | UT_E_MACE | 26 |
| (not checked) | Lord | UT_LORD | 55 |

German names checked on 29.11.2026 by searching `Tools/Text Compiling Tool/cr.tex` (UTF-16). "(not checked)" means the
name was not looked up yet, not that it is missing.

## Our own ideas

| German (code and talk so far) | English name | Meaning |
|---|---|---|
| Takt | tick | one game tick |
| Partie | match | one real game |
| Spielstand | save | saved game state (`shc.laden`) |
| Sandkasten | sandbox | short run from a save, no real opponent decisions needed |
| gezielter Test, Aufgabe | task | catalogue entry in `configs/tasks.json` |
| Punktzahl | score | one number per run, goal max or min |
| Lehre | lesson | what a task taught; mark sandbox / confirmed / refuted |
| Gegenprobe | control run | same save, same settings, only one thing changed |
| Erfolgsmass | success measure | lowest enemy gold (< 500) at the earliest lord kill |
| Kern | core | Rust DLL `samurai-kern`, decides every tick |
| Lenker | driver | Python process that steers the game through the command channel |
| Auge / Gehirn / Haende | eye / brain / hands | read the game / decide / give orders |
| Wache | watchdog | stops or pauses a match on fixed events |
| Lagebild | situation snapshot | full read of the game state at one tick |
| Mitschrift | console log | text log of a match |
| Lageprotokoll | situation log | log of snapshots over a match |
| Wissensregister | knowledge register | measured facts with mark and source |
| Baukasten / Modulkarte / Steckplatz | module kit / module map / slot | plug-in game modules |
| Dauerziel / Zwischenziel / Leiche | standing goal / interim goal / dead module | `configs/modulziele.json` |
| Bestellung | order | which module families may run (e.g. raid) |
| Verteiler / Zielvergabe | dispatcher / target assignment | which unit goes where |
| Sammelpunkt | rally point | where a group gathers before an attack |
| Durchbruch | breach | way to the lord through buildings or walls |
| Lord-Schutz / Lord-Jagd / Lord-Flucht | lord guard / lord hunt / lord retreat | protect own lord / hunt enemy lord / own lord flees to own army |
| Schlafwerbung | sleep recruiting | put buildings to sleep, recruit the freed peasants, wake again |
| Seasoning, Gruppe A/B, Versatz | seasoning, group A/B, offset | time-shifted apple farms so farmers always find ripe trees |
| Wirtschaft | economy | |
| Abwehr | defence | |
| Verluste | losses | |
| Freigabe | approval | Daniel's yes for a match (`partie_freigabe.json`) |

## Progress

- 29.11.2026 stage 2, first module: `macro/wirtschaft.py` -> `macro/economy.py`. `macro/wirtschaft.py` is only a forwarder
  (the same module object), the CLI name `wirtschaft` points to `selfaware.macro.economy`, `docs/relocations.json` names the
  new place. Classes and functions inside keep their names for now (`Wirtschaft`, `apfel_gruppen`) - renaming them is the
  next step of this stage.
- 29.11.2026 stage 3: `tests/test_english_progress.py` with `configs/english_progress.json` counts names that contain a German
  word from a fixed list (measured start: 4,364 names, 130 module files). The numbers may only go down; a rename writes the
  new numbers in the same commit.
