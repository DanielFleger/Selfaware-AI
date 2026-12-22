"""Time limits of this project - the ONE place.

Every limit has a name, the measurement it rests on and the owner's decision. Code uses the name, never a bare number;
tests/test_time_values_only_sink.py keeps new bare numbers out.

A limit is a net against hanging, not a speed goal. When a limit ends a wait, the result is "hung, not measured" -
never "failed" and never a cause.

An entry is added only with the owner's decision, the value and the reason are put before him first:

    NAME = <value>  # time: Daniel DD.MM.YYYY: "<his own words>" | measured: <what, where, when>
"""
