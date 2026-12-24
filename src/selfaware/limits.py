"""Time limits of this project - the ONE place.

Every limit has a name, the measurement it rests on and the owner's decision. Code uses the name, never a bare number;
tests/test_time_values_only_sink.py keeps new bare numbers out.

A limit is a net against hanging, not a speed goal. When a limit ends a wait, the result is "hung, not measured" -
never "failed" and never a cause.

An entry is added only with the owner's decision, the value and the reason are put before him first:

    NAME = <value>  # time: Daniel DD.MM.YYYY: "<his own words>" | measured: <what, where, when>
"""

# Game ticks a build order of the new SamurAI (ai/run.py) may stay unconfirmed; after that she counts it as failed and
# takes the next place.
BUILD_ORDER_TICKS = 30  # time: Daniel 23.12.2026: "und wenn es bestätigt ist nach 4-20 sagen wir großzügig 30 takte" | measured: probe 2 on 23.12.2026, 58 build orders, each confirmed 4 to 20 ticks after its command (probe2_ergebnis.txt) # source: his message in the SAI chat

# Game ticks between two lists of every unit and building that the new SamurAI writes into a match's record
# (ai/run.py, Player.snapshot). 1: at every tick she sees - a list takes one round trip through the command channel, so
# at a fast game speed she gets one every few ticks, not every single one.
SNAPSHOT_TICKS = 1  # time: Daniel 24.12.2026: "jeden takt, später wenn man merkt dass es keinen mehrgewinn bietet auch weniger" | measured: probe of 24.12.2026 15:33 on the laptop, about 45 ms per list (7 round trips each at 84 and at 142 units)
