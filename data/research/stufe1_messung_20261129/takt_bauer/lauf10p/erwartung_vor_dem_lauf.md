# Expectation before run lauf10p (30.11.2026 20:58), Kern 188 (step lines of every apple farmer)
Daniel 20:55 "ja hauptsache du hast 100% oder so nah wie möglich an 100% vorhersage in dem szenario und in jedem".
lauf40o: plan of 40l/40m/40n, granary (193,320). lauf10p: plan from lauf_r2 (granary 190,336, market 200,336, 10 farms), Kern builder.
Measured before: the map is flat around both granaries (height 8, schraeg_probe/hoehen.json) - a slope cannot be the cause.
- Hypothesis: the farmers walk detours around buildings. Then: ticks per step stay 16 (straight) on both sites, and the number of
  steps per walk is larger than the straight-line (Chebyshev) distance - more at (193,320) than at (190,336).
- If instead the ticks per step are above 16 with steps = distance, the farmers are slower, not detouring.
- lauf40o food: 1318 (same plan as 40m/40n, which were identical); 1304..1346 if not.
- lauf10p food: not predicted as a number - its start goods and builder differ from lauf_r2 (402 then); the model with its real build
  ticks is compared after the run.
