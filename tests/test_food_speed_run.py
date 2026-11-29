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
    assert all(abs(a[0] - b[0]) >= 10 or abs(a[1] - b[1]) >= 10 for i, a in enumerate(spots) for b in spots[i + 1:])
