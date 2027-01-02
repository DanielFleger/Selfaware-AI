"""Squeeze at the end (base game, skirmish): highest tax and no rations, week by week, from the lexicon's rules.

Rules (shc-lexicon b901868, popularity_rules.json; processSingleTimeTick @ 0045ca20 lines 151-239):
- popularity 0..10000, updated once a week (200 ticks) by the sum of the parts; tax level 11 = -600, rations none = -200,
  kinds-of-food bonus gone (none with no rations)
- tax gold: per month (level - 1) x population x 0.2 (updateTaxing, month = 4 weeks)
- peasant clock 0..4000, every tick + step[popularity / 500] (skirmish table); with full housing it sits at 4000; when it falls
  below 1 and more than 4 peasants and workers live there, one leaves and the clock goes to 2000
"""

import sys

SKIRMISH = [
    -8,
    -6,
    -5,
    -4,
    -3,
    -3,
    -2,
    -2,
    -1,
    -1,
    10,
    12,
    14,
    16,
    20,
    24,
    28,
    32,
    36,
    40,
    40,
]  # source: popularity_rules.json arrivals.skirmish
WEEK = (
    200  # time: week_ticks in popularity_rules.json calendar (processSingleTimeTick lines 123-125)
)
MONTH_WEEKS = 4  # source: popularity_rules.json calendar month_weeks


def run(pop, start_pop, rest, weeks, level=11, rations=-200):
    p = start_pop
    clock = 4000  # housing full before the squeeze (full_clock rule)
    gold = 0.0
    left_week = None
    rows = []
    for w in range(1, weeks + 1):
        for _ in range(WEEK):
            step = SKIRMISH[p // 500]
            if step < 0 or clock < 4000:
                clock = max(0, min(4000, clock + step))
            if clock < 1 and pop > 4:
                pop -= 1
                clock = 2000
                if left_week is None:
                    left_week = w
        p = max(0, min(10000, p + rest + (-600 if level == 11 else -50) + rations))
        gold += (level - 1) * pop * 0.2 / MONTH_WEEKS
        rows.append((w, pop, p, round(gold)))
    return rows, left_week


if __name__ == "__main__":
    for start, rest in ((10000, 0), (10000, 400), (7500, 0)):
        rows, lw = run(100, start, rest, 24)
        base = sum((4 - 1) * 100 * 0.2 / MONTH_WEEKS for _ in range(24))
        print(
            "start popularity %d, other parts %+d per week: first leaves in week %s"
            % (start // 100, rest, lw)
        )
        for w, pop, p, g in rows:
            if w in (4, 8, 12, 16, 20, 24) or w == lw:
                print(
                    "  week %2d  people %3d  popularity %5.1f  squeeze gold %5d   ('Niedrige Steuern' 100 people: %4d)"
                    % (w, pop, p / 100, g, round(base * w / 24))
                )
    sys.exit(0)
