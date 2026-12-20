# -*- coding: utf-8 -*-
"""Full food plan search (#367, Daniel 29.11.2026 22:12): the validity rules every searched plan must pass."""

from selfaware.tools.analysis import food_full_search as S

FARMS = [[x, y, 0] for y in (310, 322) for x in (162, 174, 186, 198, 210)]


def plan(**k):
    p = {"granary": [190, 336], "market": [200, 336], "farms": [list(f) for f in FARMS]}
    p.update(k)
    return p


def test_the_measured_layout_is_valid():
    # granary (190,336), market (200,336) and these ten farms all stood in the game on 29.11.2026
    assert S.valid(plan())


def test_granary_on_the_keep_is_refused():
    assert not S.valid(plan(granary=[178, 347]))


def test_overlapping_farms_are_refused():
    farms = [list(f) for f in FARMS]
    farms[1] = [farms[0][0] + 5, farms[0][1], 0]
    assert not S.valid(plan(farms=farms))


def test_a_building_on_the_granary_entry_is_refused():
    # the real case: 22:2x the search scored 636 with farm (188,322) on the granary entry (196,322); every other rule passed
    import json
    import os

    d = os.path.join(
        os.path.dirname(__file__),
        "..",
        "data",
        "research",
        "stufe1_messung_20261129",
        "volle_suche_seed2",
        "best.json",
    )
    p = json.load(open(d, encoding="utf-8"))
    p.pop("expected", None)
    assert not S.valid(p)


def test_outside_the_map_is_refused():
    farms = [list(f) for f in FARMS]
    farms[0] = [10, 200, 0]
    assert not S.valid(plan(farms=farms))


def test_search_stops_after_stall_generations_without_a_better_plan():
    # Daniel 22:52 "8:19 gebraucht": a search that cannot improve any more stops instead of running all generations
    import io as _io
    import json as _json

    out = _io.StringIO()
    old = S.STALL
    try:
        S.STALL = 3
        S.search([plan()], generations=200, seed=1, journal=out)
    finally:
        S.STALL = old
    gens = [_json.loads(x)["generation"] for x in out.getvalue().splitlines()]
    assert len(gens) < 200


def test_markt_und_huetten_aus_dem_weg():
    # vorgabe markt_huetten_weg (Daniel 30.11.2026 19:29 "markt und häuser blockieren die farmen beim maximal nah bauen", 19:36 "Ja, so")
    import json

    d = json.load(
        open("data/research/stufe1_messung_20261129/farmzahl/plan40.json", encoding="utf-8")
    )
    start = {
        "granary": d["granary"],
        "market": d["market"],
        "farms": d["farms"],
        "hovels": d["hovels"],
    }
    assert S.valid(start)
    assert not S.valid(
        dict(start, markt_huetten_weg=True)
    )  # the plan of 29.11. had huts and market between the farms
    w = S.aus_dem_weg(start)
    assert w is not None and S.valid(w)
    gx, gy = w["granary"]
    e = (gx + S.M.GRANARY_ENTRY_OFFSET[0], gy + S.M.GRANARY_ENTRY_OFFSET[1])
    nah = max(S.abstand(e, (x, y, S.FARM)) for x, y, _ in w["farms"])
    assert all(S.abstand(e, (x, y, S.HOVEL_SIZE)) > nah for x, y in w["hovels"])
    assert S.abstand(e, (w["market"][0], w["market"][1], S.MARKET_SIZE)) > nah
