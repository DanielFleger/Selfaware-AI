# Plan: SHC wiki - popularity and every setting (SAI, 06.12.2026)

## Request (Daniel's wording)

- 20:34: "Hast du auch schon alles verstellbare? ALso alles Steuern, alles Nahrung Komplette alles was positiven oder negative
  Beliebtheit gibt? Das brauchen wir auch für das Spiel. Wir brauchen auch alle regeln dahinter wie schnell fällt etwas in welchen
  intervallen wie wir es berechnet wie schnell wie viel es fällt/steigt etc."
- 20:35: "ja plannen und natürlich auch noch alles offene bei einheitne machen danke"

## Measured before (20:34)

Page docs/research/Worker_Knowledge.html: "Angstfaktor" 74x (fear factor part exists, fear_factor.json), "Steuer" 3x, "Ration" 3x,
"Religion" 6x - no part on settings or the popularity calculation. Liga file liga_ai.json has sections taxation, food, beer,
religion, population, fear_factor. Known facts: Wissensregister L21 (updateTaxing 0x0045bf50: tax per call = level x heads, paid at
each month change, no popularity condition), G13 (popularity 0 -> population falls to 4).

## Goal

New part "4. Popularity and settings" on the page: every setting the player can change (tax levels, rations, food kinds eaten,
ale coverage, religion, fear factor, bribes / gifts) with its popularity effect per level, base game and Liga; the calculation
behind it: in which function and how often the game recomputes popularity, how it moves toward the target (how fast it rises /
falls per interval), how population growth and leaving follow from it, and the month / tick intervals - each value with code lines.

## Order (each step: read code, write box, build, German check, browser, checker, commit, sheet)

P1 Find the functions: popularity target and its parts (search the export for popularity / happiness / taxation / ration / ale /
   religion), the per-tick or per-month update, population change. Write a map (function, what it computes, how often).
P2 Taxes: levels, gold per head, popularity per level, interval (updateTaxing), Liga taxation.
P3 Food: rations (none / half / normal / extra / double), food kinds count bonus, consumption rate, empty granary; Liga food.
P4 Ale: coverage by inns, popularity steps, consumption; Liga beer.
P5 Religion: church coverage, priests blessing, popularity steps; Liga religion.
P6 Fear factor: link the existing part, add the popularity side if missing.
P7 The total: how the parts add up, how fast the shown popularity follows the target, population growth / leaving, limits.
P8 Checker over part 4, close-out report.

## Units, still open (Plan_SHC_Wiki_Einheiten.md stage H) - done before or alongside

Running sheet 0x81, aim / fire via goto (archer, crossbowman), most deaths (iVar = iVar + base; goto), pikeman decimal bases,
DEATH_02 opposite facing, knight rider while walking and two rider variants; then batch 3 (8 Arabian units) and batch 4 (siege
engines, lord, monk, tunneler, laddermen, engineer).

## Measurement and risks

Every number from code lines or a measured run (Wissensregister), never estimated; Liga values from liga_ai.json and the rebalancer,
with "only Extreme" checks (ucp3.log). Risk: popularity code spread over many functions - P1 maps them first.
