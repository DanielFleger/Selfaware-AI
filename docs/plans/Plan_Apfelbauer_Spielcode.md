# Plan: apple farmer after the game code (#367)

Daniel 30.11.2026 21:13 "Ja, nachbauen" (on: rebuild the apple farmer after the game code and check farmer by farmer against the step
lines); 21:13 question "alle apfelbauern egal welche konstellation? oder nur die aus diesem speziellen szenario" - answer: all, the game
code is one rule for every farmer; the two scenarios only check it. Goal (Daniel 20:55): "100% oder so nah wie möglich an 100%
vorhersage in dem szenario und in jedem".

## What the game does (read, research/native/dekomp_apfel.c, dekomp_baum_004f3610.c)

- Tree (UpdateAppleTree 0x004F26C0): planted with stage 0, tracker = rng1 & 31 (placeAppleTree). Each tick tracker + 1; at
  TreeStageLevels[15][stage + 1] tracker 0 and stage + 1, after 5 back to 0. Checked: 80 of 80 trees of lauf10q reproduced exactly
  from their build tick and rng1 (trees_end.json).
- selectClosestTree(x, y, n) 0x004F3610: every apple tree in state 2 and stage 3, axis distance from the farmer's tile, strictly smaller
  wins (equal: lowest tree id), only below 30. Destination 2 tiles beside the tree: n=0 x-2, n=1 y+2, n=2 x+2, else y-2. Picking does
  not change the tree - the same tree can be chosen again.
- Farmer (UpdateAppleFarmer 0x00553AE0), states:
  - 0 next: count 0; closest tree (n=0) -> walk there (2); none -> idle (1, free-time walking, back to 0 after its animation).
  - 2 walking to the first tree: on arrival tree not stage 3 -> back to workplace (AIM, no apples); else picking (3).
  - 3 picking: after the animation count + 1; count < 4 -> closest tree (n=count) -> walk (STAND_UP); none -> back to workplace (RELOAD);
    count = 4 -> granary (LOOK_AROUND) with ComputeGoodsProduced(3) = 3 apples.
  - STAND_UP walking to the next tree: on arrival not stage 3 -> RELOAD; else picking.
  - RELOAD: walk to workplace, then FIRE (6): after 10 ticks to the granary with 3 apples (even after 1-3 trees).
  - LOOK_AROUND: one apple per 5 ticks at the entry (tracker > 4), then AIM.
  - AIM: walk to workplace (may take a break: ConsiderTakingABreakUnk - not read yet), then 0.

## Differences to the model today (modell.rs)

Model walks to the tree itself, never picks the same tree twice in a row by side, has no RELOAD/FIRE path (3 apples after fewer trees),
no idle walking, pick time fitted (110), walking as a straight line.

## Steps (each with its check)

1. bauer_sim.rs: trees and farmers tick by tick after the rules above; walking first as straight line x 16 ticks per tile (the step
   lines show 16 per move). Check: farmer by farmer against the step lines of lauf10q (10 farms, few buildings): delivery ticks.
   Negative run: one rule changed (e.g. side order) must make the check worse.
2. Picking time: from the step lines (arrival on the spot tile to leaving it), not fitted to the food.
3. Walking around buildings and trees: shortest 8-way path on the map's walkable tiles (LogicLayer read from the game) - check against
   lauf40o (40 farms, many buildings), out of sample.
4. Idle walking and breaks: read ConsiderTakingABreakUnk / SetStateToFreetimeWalking before building them.
5. All runs (11 old, 40w/l/m/n/o/p, 10p/q): food per run against the game. Only then the plan search uses the new model.

Not touched: the Kern's Takt-Bauer, the plan search (until step 5), anything committed (only on Daniel's word).
Known limit: rng1 of a tree is only known after it is planted - before a run the model uses the mean (16); the run itself is repeatable.

## Stand 30.11.2026 21:36 (bauer_sim.rs, bin bauer_pruef; schraeg_probe/bauer_sim_vergleich_2131.txt)

Done: steps 1-4. Step 4 turned out not to be idle walking or breaks: a farmer goes idle (state 1, 395 ticks, lauf40r Kern 190 z-lines)
when the first spot lies on a building (78 of 111) or on another tree's tile (31 of 111) - the game cannot set the destination.
Breaks need positive fear-factor buildings (ConsiderHavingABreakNow / SetRestingForUnit) - none here.
Food sim against game, with the run's build and job ticks: 10q 399/402, 40o 1316/1318, 40w 1260/1249, 40l 1313/1332, 40m/n 1316/1318,
40b/c 1260/1278, 40 1260/1284. With the mean tree counter (prediction before a run): within 2.2 %.
Next (step 5): build ticks and farmer starts from the economy model (takt.rs) instead of the journal, then the plan search uses bauer_sim.
