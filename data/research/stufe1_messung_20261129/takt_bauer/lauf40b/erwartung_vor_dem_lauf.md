# Expectation before the run lauf40b (written 30.11.2026 19:2x, before the start) - plan40_takt, Kern 184 (Takt-Bauer + Bau-Zaehler)

Daniel 30.11.2026 19:23: "Ja, starten" on "Darf ich das Spiel neu starten, die neue logik.lua einspielen und den 40-Farmen-Plan mit
Kern 184 spielen?" (sheet SAI_2026-11-30_bau-zaehler-gebaut-v2.html, point 5).

| What | Expectation | Decides it |
|---|---|---|
| New logik.lua live | module zip = data/research/stufe1_messung_20261129/bau_zaehler/selfaware-runtime-0.1.0.zip.bereit | sha of zip entry after the swap |
| Hooks active | ucp3.log "KERN bau: build hooks installed (check 0x005037B0, place 0x005162D0, preview 0x00504A30)" | ucp3.log after the Kern load |
| Every plan entry | a "platziert ... gebaut <id>" line in kern_bau.txt; 46 entries stand (kern_bauen.txt) | journals |
| Farm 26 (217,312) | if refused again: every "pruefung ... fail 1" line names the blocking tiles and branches; broad on purpose (Daniel 18:59): any branch of the tile check (unit of any type/owner, building, tree, field, terrain, height) | kern_bau.txt |
| Cross-check | no "grund_unbekannt" and no "nachbildung_zu_streng" | kern_bau.txt |
| Score | 1284 again (the hooks only read; same plan was deterministic before: 252/252, 282/282, 387/387) - a different score means the hooks changed something | speed_run.jsonl result |
| Takt-Bauer | wood 40 at tick 800, popularity 10000 in every month line | kern_bauen.txt |
