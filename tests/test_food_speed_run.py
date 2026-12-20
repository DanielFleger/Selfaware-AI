# -*- coding: utf-8 -*-
"""Food scenario run (#367): the score address and the sell rule come from the original and from measurements on 29.11.2026."""

from selfaware.tools.experiments import food_speed_run as F


def test_score_is_final_food_produced_of_player_1():
    # 'add [ecx*4 + 0x01A2722C], ebp' in UpdateAppleFarmer after addResourceToStockpile; player 1 is the second entry
    assert F.FOOD_PRODUCED == 0x01A27230


def test_sell_click_amounts_match_the_market_probe():
    assert [F.sell_amount(x) for x in (3, 40, 99, 100, 150, 250)] == [3, 5, 10, 20, 20, 50]


def test_ten_farm_spots_exist_inside_the_map():
    spots = F.farm_spots()
    assert len(spots) >= 10
    assert all(abs(y + 9 - 199) + 6 <= x <= 399 - abs(y - 200) - 16 for x, y in spots)


def test_far_spots_are_inside_the_map_and_farthest_first():
    # Daniel 21:01 "Ja, vier Pläne": the far extreme takes the 10 spots farthest from the granary (190, 336)
    spots = F.far_farm_spots()
    assert len(spots) >= 10
    assert all(abs(y + 9 - 199) + 6 <= x <= 399 - abs(y - 200) - 16 for x, y in spots)
    dist = [abs(x - 190) + abs(y - 336) for x, y in spots]
    assert dist == sorted(dist, reverse=True)
    near = [abs(x - 190) + abs(y - 336) for x, y in F.farm_spots()[:10]]
    assert min(dist[:10]) > max(near)


def test_far_spots_do_not_overlap():
    # farms are 10 x 10; the grid step 12 keeps every pair apart
    spots = F.far_farm_spots()[:10]
    assert all(
        abs(a[0] - b[0]) >= 10 or abs(a[1] - b[1]) >= 10
        for i, a in enumerate(spots)
        for b in spots[i + 1 :]
    )


def test_stagger_schedule_matches_the_measured_variants():
    # B (20:29 harness, stagger 1) built farm k at the k-th month hold = tick 800 * k
    assert [t for t, _ in F.schedule("near", "1")] == [800 * k for k in range(10)]
    assert [t for t, _ in F.schedule("near", "0")] == [0] * 10
    assert [xy for _, xy in F.schedule("far", "0")] == F.far_farm_spots()[:10]


def test_plan_file_schedule_is_sorted_by_tick(tmp_path):
    p = tmp_path / "plan.json"
    p.write_text('{"farms": [[186, 322, 1040], [198, 322, 0]]}', encoding="utf-8")
    assert F.schedule(str(p)) == [(0, (198, 322)), (1040, (186, 322))]


def test_next_hold_takes_a_build_before_the_month_end():
    assert F.next_hold(0, []) == 800
    assert F.next_hold(0, [(208, (1, 1))]) == 208
    assert F.next_hold(208, [(208, (1, 1)), (1040, (2, 2))]) == 800
    assert F.next_hold(800, [(1040, (2, 2))]) == 1040
    assert F.next_hold(1040, []) == 1600


def test_farm_standing_needs_an_own_apple_farm_at_the_spot():
    # 29.11.2026 21:42 lauf_r3: the log said abgesetzt=true for (198,322) and (186,322), the lagebild showed no farm there
    b = [
        {"typ": 32, "besitzer": 1, "x": 198, "y": 310},
        {"typ": 19, "besitzer": 1, "x": 190, "y": 336},
        {"typ": 32, "besitzer": 2, "x": 186, "y": 322},
    ]
    assert F.farm_standing(b, (198, 310))
    assert not F.farm_standing(b, (198, 322))
    assert not F.farm_standing(b, (186, 322))  # another player's farm does not count
    assert not F.farm_standing(b, (190, 336))  # a granary is no farm


def test_units_on_the_footprint_of_a_ten_tile_farm():
    # isBuildingPlacementAllowedAtTile: a unit on any of the 10 x 10 tiles blocks a human player's farm
    units = [
        {"x": 198, "y": 322},
        {"x": 207, "y": 331},
        {"x": 208, "y": 325},
        {"x": 197, "y": 325},
        {"x": 200, "y": 332},
    ]
    assert F.units_on(units, (198, 322)) == units[:2]


def test_retry_holds_on_the_next_tick_after_a_build():
    # Daniel 22:00 "ja nachklicken": after a build is sent, the next hold is one tick later so a refusal is seen at once
    assert F.next_hold(1783, [(2442, (210, 322))], verify=True) == 1784
    assert F.next_hold(1783, [(2442, (210, 322))]) == 2400
    assert F.next_hold(799, [], verify=True) == 800


def test_stores_come_from_the_plan_file_when_given(tmp_path):
    p = tmp_path / "plan.json"
    p.write_text(
        '{"granary": [193, 320], "market": [203, 341], "farms": [[188, 326, 0]]}', encoding="utf-8"
    )
    g, m = F.stores(str(p))
    assert (g[1], g[2], m[1], m[2]) == (80, (193, 320), 77, (203, 341))
    g0, m0 = F.stores("near")
    assert (g0[2], m0[2]) == ((190, 336), (200, 336))


def test_standing_checks_type_owner_and_place():
    b = [{"typ": 19, "besitzer": 1, "x": 193, "y": 320}]
    assert (
        F.standing(b, 19, (193, 320))
        and not F.standing(b, 26, (193, 320))
        and not F.standing(b, 19, (190, 336))
    )


def test_same_tick_keeps_the_plan_order(tmp_path):
    # 29.11.2026 23:2x: farms with the same tick were sorted by x/y, so extra farms were built before the outer half
    p = tmp_path / "plan.json"
    p.write_text(
        '{"farms": [[208, 322, 1036], [168, 326, 1036], [100, 300, 1036]]}', encoding="utf-8"
    )
    assert [xy for _, xy in F.schedule(str(p))] == [(208, 322), (168, 326), (100, 300)]


def test_whitelist_stops_a_run_with_a_rule_not_allowed_for_it():
    # Daniel 30.11.2026 17:45: only what is marked for this run; huts and "every tick" are Daniel's words for farmzahl_frei (~17:5x,
    # ~17:59, 18:04), not for the ten-farm runs
    base = ["karte", "startgueter", "wertung", "dauer", "farmzahl", "verkauf", "nachklicken"]
    assert F.missing_vorgaben("zehn_farmen", base) == []
    assert (
        F.missing_vorgaben("farmzahl_frei", base + ["holzkauf_abriss", "huetten", "lesetakt"]) == []
    )
    assert F.missing_vorgaben("zehn_farmen", base + ["huetten", "lesetakt"]) == [
        "huetten",
        "lesetakt",
    ]
    assert F.missing_vorgaben("zehn_farmen", ["strategie_haelfte"]) == []
    assert F.missing_vorgaben("farmzahl_frei", ["strategie_haelfte"]) == ["strategie_haelfte"]


def test_keep_what_the_people_eat_until_the_next_month_hold():
    # Daniel 30.11.2026 17:40 "so viel äpfel dass deine beliebheit bei 100 bleibt": 26 people eat 26*3*800/15000 = 4.16 -> keep 5
    assert F.keep_for_popularity(26) == 5
    assert F.keep_for_popularity(10) == 2
    assert F.keep_for_popularity(0) == 0


def test_kern_plan_file_has_eight_numbers_per_entry_and_marks_the_start():
    # bauen.rs Plan::lesen: "mapper typ x y size rotation sent ab"; entries sent while held at tick 0 carry sent 1
    text = F.kern_plan_text(
        [
            ["granary", 193, 320, 0],
            ["farm", 188, 326, 0],
            ["huette", 193, 300, 0],
            ["farm", 230, 300, 1040],
        ],
        {0, 1},
    )
    rows = [z.split() for z in text.splitlines() if z and not z.startswith("#")]
    assert rows[0] == ["spieler", "1"]
    assert [len(r) for r in rows[1:]] == [8, 8, 8, 8]
    assert [r[6] for r in rows[1:]] == ["1", "1", "0", "0"]
    assert [(r[0], r[1]) for r in rows[1:]] == [
        ("80", "19"),
        ("72", "32"),
        ("54", "1"),
        ("72", "32"),
    ]
    assert rows[4][7] == "1040"
    # Kern 189: step lines only when the plan asks for them
    assert "schritte 1" not in text
    assert (
        F.kern_plan_text([["farm", 188, 326, 0]], set(), schritte=True).splitlines()[2]
        == "schritte 1"
    )


def test_kind_table_matches_the_guard_in_the_kern():
    # one list, two languages (GG 161): every building the run script may put in a plan must pass bauen.rs ERLAUBT, and nothing else
    import os
    import re

    rs = open(
        os.path.join(os.path.dirname(__file__), "..", "crates", "samurai-kern", "src", "bauen.rs"),
        encoding="utf-8",
    ).read()
    line = [z for z in rs.splitlines() if z.startswith("pub const ERLAUBT")][0]
    allowed = {(int(a), int(b)) for a, b in re.findall(r"\((\d+), (\d+)\)", line)}
    assert {(m, t) for m, t, _ in F.KIND.values()} == allowed
