# Expectation before run lauf40n (30.11.2026 20:48) - same plan as lauf40l/40m (farmzahl/weg40_lern/best.txt.takt.json), Kern 187
Daniel 20:44 "Ja, messen" (where and how long the farmers need at the granary (193,320)).
Already measured without a run (schraeg_probe/gebaeude_lauf40m.json, peek of the building records 20:46): granary entry (195,324) =
the model's assumption; all 40 farm entries at (x+1, y+3) = the model's home.
- Food 1304..1346 (40l 1332, 40m 1318: runs differ by 14, so +-14 around both).
- New lines "voll"/"abgelegt" for every apple farmer: 'abgelegt ... dauer D' is the carry walk from his last tree to the granary.
  Model: Chebyshev distance (start, 195,324) x 16 + 15 (3 apples x 5 ticks) - whether +0x388 drops to 0 after the last apple or
  earlier is not known, so the drop time may or may not be inside D.
- If walking around obstacles is the loss: D clearly above the model for far farms. If D matches within a few ticks, the loss is
  in the other part of the cycle (back home, to the trees, picking) - the 'voll' lines give the full cycle per farmer.
- 0 refusals, popularity 10000 in 24 of 24 months.
