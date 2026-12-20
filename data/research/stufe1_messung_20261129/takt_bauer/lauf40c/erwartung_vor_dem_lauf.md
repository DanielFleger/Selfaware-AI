# Expectation before run lauf40c (30.11.2026 19:3x) - same as lauf40b: game restarted, plan40_takt, Kern 184 (Takt-Bauer + Bau-Zaehler)

Daniel 30.11.2026 19:29: "ja nochmal" on "Darf ich denselben Lauf nach einem Neustart noch einmal spielen?".
Question it answers: lauf40 (long-running game, Kern 182) 1284, lauf40b (fresh restart, Kern 184 with build hooks) 1278.
- If 1278 again and the same build ticks as lauf40b: a fresh start is deterministic; the 6 apples came from the restart or the hooks
  (lauf40 had neither) - not separable by this run alone.
- If anything else: the game is not deterministic after a restart -> every plan must be played several times.
Also expected as in lauf40b: hooks installed, 46/46 stand, 0 grund_unbekannt / nachbildung_zu_streng, wood 40 at tick 800, popularity 10000.
