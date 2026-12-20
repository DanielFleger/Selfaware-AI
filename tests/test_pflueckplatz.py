# -*- coding: utf-8 -*-
"""Daniel 30.11.2026 23:38 "ja bitte einbauen": apple farms whose first picking spot (tree + (2,2)) lands on the other farm's tree
or house may not both be built (farmen_mischen.pflueckplatz_konflikte, Wissensstand 13af)."""

from selfaware.macro import farmen_mischen as F


class V:
    def __init__(self, n):
        self.n = n


def paare(var):
    return sorted(set(tuple(sorted((a.n, b.n))) for a, b in F.pflueckplatz_konflikte(var)))


def test_versetzt_um_zwei_stoert_gleiche_hoehe_nicht():
    var = {
        ("apfel", 0, 0): V("a"),
        ("apfel", 10, 2): V("b"),
        ("apfel", 30, 0): V("c"),
        ("apfel", 40, 0): V("d"),
    }
    p = paare(var)
    assert ("a", "b") in p  # neighbour 2 lower: a's spot (11,3) is b's farm house
    assert ("c", "d") not in p  # side by side at the same height: no spot on a tree or house


def test_nur_apfelfarmen():
    assert paare({("weizen", 0, 0): V("a"), ("apfel", 10, 2): V("b")}) == []
