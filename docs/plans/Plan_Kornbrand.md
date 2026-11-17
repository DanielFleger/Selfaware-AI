# Plan: early granary burn - slaves from the first mercenary post, with the start spearmen (#365)

Daniel 17.11.2026 19:51: "frame 1 soeldnerposten sofort sklaven ausbilden mit den speertraegern vor rennen und kornspeicher angreifen";
19:59 "gerne". Sheet: DD-Berichte/SAI/SAI_2026-11-17_plan-kornspeicher-brand-2.html.

## Measured basis (sklaven_tod_33_37.txt, fruehstart_zeitleiste.txt)
- 170 slaves sent alone to the granary in probes 33-37: 141 killed, 111 by archers, most 20-29 fields before; 28 unclear.
- First slave bought at tick 3,931-12,589; mercenary post stands at ~1,000. Slaves only in odd rounds, only gold above the build reserve.
- KORN_SCHWARM = 8 was an unmeasured start value (commit 264cd0c9).

## Changes
1. `baukasten/raid.py`: `Lage.frueh` (default False). `RaidBestellungAlles.schritt`: while `frueh`, slaves first, every round,
   gold without reserve, up to `RA.SKLAVEN_SOLL`, keeping `RA.FEUER_MIN` peasants; then the old purchases with what is left.
   `RaidEinsatz.begleitung(L, G)`: the brand target at the Pennerhof (`brand._lord_brandziel`) and the nahkampf members whose target
   is that building -> {"ziel", "punkt" (their centre), "am_ziel" (one of them within AM_ZIEL+2 fields)}; set on `brand.begleit`
   before `brand.schritt`. `RaidEinsatz.frueh(L, G)`: True while a Pennerhof target exists and at least one nahkampf member lives.
2. `micro/tasks/raids.py` Brandtrupp: `KORN_SCHWARM = 1` (no swarm wait, Daniel "die 8 faellt weg"). With `begleit`: the Pennerhof
   target is the escort's target; a slave on it follows `punkt` (Wegfuehrung "ort") until `am_ziel`, then sets fire (trotz).
3. `runtime/live/erstes_spiel.py`: `frueh=raid_e.frueh(L, G)` into the order.
4. Later, separately: spur.rs "weg" for living units.

## Tests / negative runs
- Order: frueh -> slaves before assassin, in an even round, gold below reserve; not frueh -> old behaviour (negative: frueh ignored -> red).
- Brandtrupp: escort far -> slave gets an "ort" order to the escort centre, no fire; escort at target -> fire on the building.
- Full suite, ruff, module map. Then 5 probes like probe 33 (success measure on the sheet, point 4).

## Not touched
Assassin lord attack, kern (except later spur fix), economy except the early purchase order.
