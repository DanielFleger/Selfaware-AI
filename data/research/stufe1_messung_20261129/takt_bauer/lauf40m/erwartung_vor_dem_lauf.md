# Expectation before run lauf40m (30.11.2026 20:30) - same plan as lauf40l (farmzahl/weg40_lern/best.txt.takt.json), Kern 185
Daniel 20:26 "Ja, so" on sheet SAI_2026-11-30_lauf40m-erwartung-v2.html. Game freshly started (it was not running).
- Food exactly 1332 (two freshly started runs with one plan gave 1278 twice: lauf40b, lauf40c).
- All 46 build ticks as in lauf40l (kern_bauen.txt "bau"/"steht" lines).
- New "liefer" lines: the last sum near the game's food 1332 (lauf40l kern_goods.txt: in_worker 1327, hidden_in 23 - whether in_worker already
  holds the hidden ones is not checked, so 1327 or 1350; the line itself sums worker + hidden).
  Model with the game's build ticks gives 1383 (vergleich.rs); the delivery lines show from when the game falls behind - expected
  from about tick 2000 on (the build ticks agreed up to entry 15).
- 0 refusals, popularity 10000 in 24 of 24 months.
If the food differs from 1332, runs are not identical - every later expectation then gets a range.
