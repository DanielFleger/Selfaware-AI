# Expectation before run lauf40w (30.11.2026 19:5x) - plan40w_takt (Rust search, market and huts out of the way), Kern 184

Plan: data/research/stufe1_messung_20261129/farmzahl/weg40_rust/plan40w_takt.json (vorgabe markt_huetten_weg, Daniel 19:29 / 19:36).
| What | Expectation | Source |
|---|---|---|
| Score | model per tick 1419 (old plan40_takt: model 1362, measured 1278 after a restart). If the model is as high as before (1278/1362): about 1332. Range 1332..1419, at least above 1278 | takt_erwartung.py; lauf40b/40c |
| Refusals | no long blocking by mothers (63) / children (64): huts lie outside the farms and come after their neighbour farms | kern_bau.txt |
| Huts | stand at ticks 1, 2, 4936, 6199 in the model | plan40w_takt.json erwartung |
| As before | hooks installed, wood 40 at tick 800, popularity 10000, 0 grund_unbekannt / nachbildung_zu_streng | lauf40b |
