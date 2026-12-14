# -*- coding: utf-8 -*-
"""Food model (#367): the rules come from the original, the model must reproduce the four runs measured on 29.11.2026 21:03-21:05
(A 252, B 330, C 30, D 30; data/research/stufe1_messung_20261129/spannweite)."""

from selfaware.tools.analysis import food_model as M
from selfaware.tools.experiments import food_speed_run as F

NEAR, FAR = F.farm_spots()[:10], F.far_farm_spots()[:10]
PLANS = {
    "A": [(x, y, 0) for x, y in NEAR],
    "B": [(x, y, 800 * k) for k, (x, y) in enumerate(NEAR)],
    "C": [(x, y, 0) for x, y in FAR],
    "D": [(x, y, 800 * k) for k, (x, y) in enumerate(FAR)],
}
MEASURED = {"A": 252, "B": 330, "C": 30, "D": 30}


def test_stage_table_read_from_memory():
    assert M.STAGES == (500, 300, 200, 1000, 40, 40) and M.CYCLE == 2080 and M.RIPE_FROM == 1000


def test_a_new_tree_is_ripe_only_in_stage_3():
    tree = {"xy": (0, 0), "t0": 0}
    assert not M.ripe(tree, 1000 - M.TRACKER0 - 1)
    assert M.ripe(tree, 1000 - M.TRACKER0)
    assert not M.ripe(tree, 2000 - M.TRACKER0)
    assert M.ripe(tree, 1000 - M.TRACKER0 + M.CYCLE)


def test_model_reproduces_the_four_measured_runs():
    got = {k: M.simulate(v, 100) for k, v in PLANS.items()}
    assert all(abs(got[k] - MEASURED[k]) <= 10 for k in MEASURED), got


def test_neighbour_picking_is_what_makes_staggering_pay():
    # selectClosestAppleTree takes any ripe tree within 30: two staggered farms side by side share their ripe windows, two
    # staggered farms 48 tiles apart cannot - they only add up like two single farms
    from selfaware.tools.analysis import food_series as S

    t = S.tests()
    one = M.simulate(t["one_farm"], 100)
    apart = M.simulate(t["two_apart_half"], 100)
    adjacent = M.simulate(t["two_adjacent_half"], 100)
    assert one > 0
    assert abs(apart - 2 * one) <= 3
    assert adjacent >= 1.5 * apart


def test_waiting_jump_keeps_the_registered_predictions():
    # the faster wait (jump to the next ripe tree) must give exactly the values saved before the runs (commit c28d4c9d)
    import json
    import os

    from selfaware.tools.analysis import food_series as S

    path = os.path.join(
        os.path.dirname(__file__),
        "..",
        "data",
        "research",
        "stufe1_messung_20261129",
        "reihe",
        "vorhersage.json",
    )
    saved = json.load(open(path, encoding="utf-8"))
    for name in ("interval_208", "two_adjacent_half", "random_2"):
        farms = S.tests()[name]
        assert [M.simulate(farms, p, walk=w) for w, p in S.FIRST_SETTINGS] == saved[name][
            "expected"
        ]


def test_refit_settings_match_all_seven_game_runs():
    # 29.11.2026 21:35: walk 18 / pick 80 on A-D and the three searched plans (measured 396/402/402 at 21:27-21:29)
    import json
    import os

    d = os.path.join(os.path.dirname(__file__), "..", "data", "research", "stufe1_messung_20261129")
    plans = dict(PLANS)
    for n, f in (("s1", "suche"), ("s2", "suche_seed2"), ("s3", "suche_seed3")):
        plans[n] = [
            tuple(e)
            for e in json.load(open(os.path.join(d, f, "top1.json"), encoding="utf-8"))["farms"]
        ]
    measured = dict(MEASURED, s1=396, s2=402, s3=402)
    got = {k: M.simulate(v, 80, walk=18) for k, v in plans.items()}
    assert sum(abs(got[k] - measured[k]) for k in measured) <= 20, got
