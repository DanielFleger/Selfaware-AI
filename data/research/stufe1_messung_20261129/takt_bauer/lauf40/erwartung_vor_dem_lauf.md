# Expectation before the run (written 30.11.2026 18:3x, before the start) - plan40_takt with the Takt-Bauer, Kern 182

Daniel 30.11.2026 18:29: "Gut los gehts" (Ja to exactly this run, shown in SAI_2026-11-30_erwartung-takt-bauer.html); same message:
"du hast etwas nicht gemessenes nd geine gegenprüfung ist offen ... warum du das dann nicht einfach erwartest" -> both open points
carry an expectation from game logic here.

| What | Expectation | From |
|---|---|---|
| Kern loaded | answer contains 182 | run_kern aborts otherwise |
| Kern builds | journal has "bau" and "steht" lines, 0 "fehler", 0 "halt" | bauen.rs |
| Huts at tick 0 cost no wood | "monat tick 800" line: holz 40 (if they cost wood: 30) | start goods sit in startResources at tick 0 and are booked into the stockpile one by one (Wissensstand 13z line 2815); the tick-0 farms + granary cost no wood (measured 29.11.: holz 40 at tick 800); the model says wood 40 at tick 800 |
| Popularity stays 100 | every "monat" line beliebt 10000, no "beliebt" line below 10000 | reserve = food for two weeks for the people there and those who can arrive; popularity is only computed at a week change (Wissensstand 13z) |
| Two years | result two_years true at tick0 + 19200 | measured 29.11. 20:29 |
| Score finalFoodProduced | model 1362, scaled by the old model's measured ratio (768 / 1203): ~870 | takt_erwartung.py, erwartung.txt; scaling is derived, not measured |
| Month 1 (tick 800) | model: gold 120, apples 5, people 4, 9 entries standing | food_economy.simulate_takt log; the game's first farmer came at tick 560 (measured 30.11. 17:32), model earlier -> fewer people likely |
