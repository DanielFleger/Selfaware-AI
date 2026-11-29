# -*- coding: utf-8 -*-
"""The eraser proof's predictions follow the original arithmetic (ClickDestroy 0x004826C0, giveBack 0x00421D70). No game."""

from selfaware.tools.experiments import eraser_proof as P


def test_refund_arithmetic_from_original():
    assert P.refund_quarters(100, 0) == 1      # empty ground: halved to 50 -> 2*50/100
    assert P.refund_quarters(99, 0) == 0       # 49 -> 98/100
    assert P.refund_quarters(127, 0) == 1      # largest signed byte: 63 -> 126/100
    assert P.refund_quarters(50, 61) == 1      # human eraser on a high wall: half the cost
    assert P.refund_quarters(100, 61) == 2
    assert P.refund_quarters(49, 200) == 0
    assert P.refund_quarters(-1, 200) == 0     # moat branch


def test_fixed_expectations_agree_with_formula():
    height = {"empty": 0, "wall": 61}
    for name, what, percent, kind, expected in P.EXPECT:
        if what == "erase" and expected is not None:
            assert expected == P.refund_quarters(percent, height[kind]), name
        if what == "idle":
            assert expected == 0


def test_proof_has_idle_controls_and_a_negative_case():
    names = [e[0] for e in P.EXPECT]
    assert names[0].startswith("idle") and names[-1].startswith("idle")
    assert any(e[4] == 0 and e[3] == "empty" and e[2] == 99 for e in P.EXPECT)
