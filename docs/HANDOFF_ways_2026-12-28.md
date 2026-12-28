# Hand-over of session WEG, 28.12.2026: ways, castle ring, climbing, joint storm

State: branch `wip/2026-12-26-burgring`, last commit `838785bc`, directly on `a701640a`. Whole suite there: 5,709 passed, 6 skipped, 0 failed.
Commit numbers are those of the local history (complete in the git bundles on the disk); the public ones stand in `belege/2026-12-28_sicherung/commits_alt_neu.tsv`.
`belege/` = `%USERPROFILE%\Documents\DD-Berichte\SAI\belege`, on the disk `4_Blaetter\SAI\belege`. Backlog: #379, #384, #387, #388, #389 (all still in work: not accepted yet).

## 1. What is built

| block | what it answers | commit |
|---|---|---|
| `ai/brain/ways.py` | which way every kind of unit takes, tile by tile, with the tick at each tile; assassins over walls with the length of every climb | da69617c, 563552e7 |
| `ai/brain/ring.py` | low wall, moat, gate with drawbridge around her land on any map; crenels where the land allows no moat; is it shut? | ff8fb444, f29d49bc, d326d550, 715b023f, 495f4efa |
| `ai/brain/breach.py` | which strip of a foreign moat slaves fill in, how many men, how many ticks | c31375c7, fa3a6ec2 |
| `ai/brain/joint.py` | all her places storm one lord together when that brings more; a lord counts once; the victors wait in the field | f7ba791e, 8597b09f |
| storm over walls, march without halts, a third less reckoning time | in strike.py, storm.py, cover.py | a935b4d0, 7deb86b5, 9e9a6f37, 76998f62, f5bf8a5f |
| `ai/brain/roads.py` | the ground of a beaten lord is read once more when his castle goes (his walls stood on her map to the end before) | 838785bc |

How to call the map of ways:

    m = ways.Ways(); m.read(text); m.build(table)          # the bridge's layers, the list of buildings
    w = m.way(kind, start, goal, group=(), team=None, closed=(), alone=False, climbs=False)   # w.tiles, w.when, w.ticks
    m.ways(kind, start, goals, ...)  m.nearest(kind, start, goals)  m.gates(team)  m.errands(kind, workplace, table)

## 2. Open, the most useful first

1. **See 838785bc in the running game**: in the next match with two lords, 300 to 900 ticks after the first fall, do her men leave his castle?
2. **Men who come apart on the way** (needless climbs: 632 of 1,033 in the matches). Cause read in the game: a new order to walking men is planned from the tile they are leaving, so they walk one tile beside the way and hook onto walls. Cure stands in hands.py (stop, kind 31, then the new order), NOT tried in the game.
3. **Storms broken off with nearly everybody alive**: 24 of 38 broken-off storms of ten men and more; in 8 of these 24 the lord never fell.
4. **Long time between the two lords** (1,600 to 8,700 ticks in nine matches).
5. **Filling in a moat** is read and reckoned only: the bridge has no word for it yet (order kind 7 with the tile, beside `graben` = 6 in logik.lua; trial script `k31_ablauf.sh`, PARTS=moat). Wolf 4, 6, 7 and Emir 5 stay closed for assassins without it.
6. Two short trials in the game are prepared and need the owner's yes: `k31_ablauf.sh` with PARTS=storms and PARTS=moat.
7. Small ones: leftover men count 0 gold for bigger squads for 2,000 ticks; `sappers.fear` passes no fires; `Aims.luck` takes the upper middle case with an even number; `aims.wait` is infinite when the income is 0; lookouts 40 to 70 tiles out count for the joint storm but come later than reckoned; a plan won in all five cases counts as certain; when a camp chooses the tile, the men at her own keep are not counted (`_break_camps` runs first).

## 3. The bench: whole matches replayed without the game

Needs: Python 3.11, `belege/2026-12-27_klettern`, `belege/2026-12-25_eroeffnung/probe` (records), `belege/2026-12-26_burgring/skripte`. Tried on 28.12. from the commit and the zip alone: the same match, field by field.

    1. unpack belege/2026-12-27_klettern/daten/schichten.zip                    -> <layers>/schichten   (138 maps and saved games)
    2. git archive <commit> ai configs src pyproject.toml | tar -x -C <tree>     (the version to be measured, a frozen copy)
       and VillageStudio/lib/gebaeude.json into the folder BESIDE <tree>
    3. cd belege/2026-12-27_klettern/skripte
       env RELEASE=0 CUT=1500 HER=<tree> TREE=<tree> RING_PY=<tree>/ai/brain/ring.py SCHICHTEN=<layers>/schichten TEMPO=2.25 HARD=1.0 \
           MAP=s_SAI_P29_T6000 UNTIL=12000 RUINS=300 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 \
           py -3.11 -X utf8 k235_loslassen.py k247_partie_gehalten.py wolf 205438 1        (record, seed; about 45 seconds)
       check: this one gives {"4": 5896, "5": 8152} with 838785bc

- **Watch one**: `k249_zusehen.py` instead of k247 with `ENEMY LOW HIGH STEP`, `TILES=1`, `WALLS=1`.
- **Many**: `k118_viele_leise.py <jobs.jsonl> <at a time> 3` (a line: key, out, env, args; see `daten/marsch/jobs49.jsonl`). Keys already in the out file are skipped, failed ones too.
- **Read**: `[SHOW=1] k248_gehalten_lesen.py <rows.jsonl> <version> <version> ...` (paired against the first; a lord who stands counts as 12,000).
- **Records** (Green Haven, Wolf place 4, Saladin 5): 205958, 205438, 202904, 213948, 195809, 19372, each with seeds 1 and 2. Whole matches without holding the castles: k126 with 140103 and 170223.
- Switches: `CUT` castles held as they stood so many ticks before the first real fall; `RUINS` ticks after a fall until houses and walls vanish (empty = never, as before 28.12. 01:26); `HARD` wounds times; `TEMPO` pace of her looks (2.25 = as in the matches, 10 = slow machine); `KEEPS` other keeps, `AIS` other lords, `HUNTS`, `STAKES`, `VALUE` see the heads of k126, k116, k64.
- `daten/messstaende_tempo.zip` = all frozen versions and patches; `daten/zwischenordner_skripte.zip` = all helper scripts; `daten/karten_und_spielstaende.zip` = the maps; `k261_zip_pruefen.py` checks a zip.
- **Limits**: losses of a single storm are off by a factor of about 2; men who wait lose too many; castles do not grow after CUT; popularity fixed. Compare versions with it, do not foretell a match.

## 4. Measured, not to be lost

Bench of 28.12. (12 pairs, ruins vanish; first / second lord, mean tick):

| version | both down | first | second |
|---|---|---|---|
| a701640a | 11 of 12 | 5,492 | 8,585 |
| **838785bc** | **12** | 5,492 | 8,331 (-254 +- 319: not proven sooner) |
| + "who are enough do not wait for a few" (tile rule) | 11 | 6,171 | 8,796: worse, left out (`treffpunkt_patch*.py`) |
| 838785bc with luck 0.59 0.72 0.80 0.94 1.14 | 12 | 5,539 | 7,913 (-417 +- 442: promising, not proven; 75 instead of 82 men) |

- **After a fall** the keep, houses and soldiers stay some 300 ticks; then houses and walls go in one tick, the moat stays (0x00457B40, 0x004F93E0).
- **Coming together decides a storm**: 25 men and more at once won 22 of 22 real storms, others 6 of 11. A stack is 1.5 x sqrt(men) tiles long, first to last 5 to 9 tiles.
- One attack order gives at most 16 men the target (0x004A79A0). Assassins sent together look for a way on foot first. High wall 373 ticks at the foot, 36 on top, 15 down; low wall 209, 36, 8.
- **Ring**: 538 of 539 closed on foot at 492 starting places on 102 maps and 50 castles in saved games; crenels tried in the game: 8 assassins at 4 places, none got in, with plain wall 8 of 8.
- **Ways**: 415 of 416 men of a real match walked as reckoned.
- Everything else with function addresses: `belege/2026-12-25_karte-der-wege/notizen_wege_des_spiels.md` and `belege/2026-12-26_burgring/notizen_bauregeln_des_spiels.md`.

## 5. Supposed or only read, not seen

- Whoever stands inside a closed moat when that castle falls is shut in (assassins cannot fill in).
- Filling in a foreign moat with slaves; the stop order before a new one; the climb over a gate that is just shutting.
- Both lords at the same time: not proven better (21 of 24 lords instead of 24).
- All second-lord numbers of the bench before 28.12. 01:26 were played with the ruins standing; most whole-match numbers of 27.12. at slow looks.
- Own trials in the game only on Green Haven and one other map; the independent checker has not seen fusion, joint storm, march, camps and 838785bc.

## 6. Sheets

`%USERPROFILE%\Documents\DD-Berichte\SAI\`: `WEG_2026-12-26_karte-der-wege.html`, `..._burgring.html`, `WEG_2026-12-27_sturm-ueber-mauern.html`, closing reports `WEG_*_abschluss-*.html`. The newest closing report (27.12. 17:33) ends with probe 39; sections 2 to 5 here are newer. Lines told too strongly and corrected since: `belege/2026-12-27_klettern/ergebnisse/korrekturen_neu.md`.
