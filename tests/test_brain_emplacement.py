"""Where a siege engine stands: only what it reaches counts, and a place out of his shooters' reach comes first."""

import importlib.util
import pathlib
import random

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "tested_emplacement", HERE.parent / "ai" / "brain" / "emplacement.py"
)
emplacement = importlib.util.module_from_spec(spec)
spec.loader.exec_module(emplacement)


def field(low, high):
    return [(x, y) for y in range(low, high) for x in range(low, high)]


def test_a_place_out_of_reach_of_his_archer_comes_first_and_a_better_one_under_fire_after_it():
    targets, archer = [(50, 0, 10), (59, 0, 7)], (50, 0, 43)
    found = emplacement.stands([(0, 0), (9, 0)], targets, [archer], 50)
    assert found == [((0, 0), 10, 0), ((9, 0), 17, 1)]


def test_a_place_that_reaches_no_more_under_fire_is_not_named():
    found = emplacement.stands([(0, 0), (9, 0)], [(50, 0, 10)], [(50, 0, 43)], 50)
    assert [stand.place for stand in found] == [(0, 0)]


def test_nothing_in_reach_is_no_place():
    assert emplacement.stands(field(0, 5), [(90, 90, 10)], [], 20) == []
    assert emplacement.stands([], [(1, 1, 10)], [], 20) == []


def test_among_equal_places_the_nearest_to_home_is_taken():
    [found] = emplacement.stands([(0, 0), (3, 0), (8, 0)], [(10, 0, 5)], [], 40, home=(9, 0))
    assert found.place == (8, 0)


def test_the_edge_of_the_reach_counts_as_in_reach_like_in_the_game():
    assert emplacement.stands([(0, 0)], [(3, 4, 1)], [], 5)
    assert not emplacement.stands([(0, 0)], [(4, 4, 1)], [], 5)


def test_the_targets_in_reach_come_the_most_valuable_first():
    targets = [(3, 0, 1), (9, 0, 5), (2, 0, 5), (40, 0, 99)]
    assert emplacement.in_reach((0, 0), targets, 10) == [(2, 0, 5), (9, 0, 5), (3, 0, 1)]


def test_the_quick_sum_is_the_same_as_measuring_every_distance():
    chance = random.Random(7)
    circles = [
        (
            chance.randrange(-10, 60),
            chance.randrange(-10, 60),
            chance.randrange(1, 40),
            chance.randrange(1, 9),
        )
        for _ in range(40)
    ]
    rows = emplacement.spread(circles, (0, 0), (49, 39))
    for x in range(50):
        for y in range(40):
            covered = [w for cx, cy, r, w in circles if (cx - x) ** 2 + (cy - y) ** 2 <= r**2]
            assert rows[y][x] == sum(covered)


def test_select_emplacement_target_isolation_and_in_range_blocked_fallback():
    """Missing explicit target_slot returns None instead of borrowing another seat, and fallback never returns zero-target tiles."""
    assert (
        emplacement.select_emplacement(
            39,
            (100, 200),
            target_slot=3,
            enemy_keeps={4: (250, 200)},
        )
        is None
    )

    ram_keep = (250, 200)
    all_in_range_blocked = {
        (250 + dx, 200 + dy)
        for dx in range(-5, 6)
        for dy in range(-5, 6)
        if dx * dx + dy * dy <= 25
    }
    assert (
        emplacement.select_emplacement(
            59,
            (100, 200),
            target_slot=4,
            target_keep=ram_keep,
            enemy_keeps={4: ram_keep},
            blocked=all_in_range_blocked,
            places=[(100, 200)],
        )
        is None
    )

    seed_blocked = {(250 + dx, 200 + dy) for dx in range(-4, 5) for dy in range(-4, 5) if dx <= 0}
    choice = emplacement.select_emplacement(
        59,
        (100, 200),
        target_slot=4,
        target_keep=ram_keep,
        enemy_keeps={4: ram_keep},
        blocked=seed_blocked,
        places=[],
    )
    assert choice is None or (choice.place not in seed_blocked and len(choice.in_range_targets) > 0)


def test_select_emplacement_target_keep_only_infers_matching_slot_and_ignores_other_seats():
    """Wave 14B Astra P1: supplying `target_keep=(300,200)` with `target_slot=None`,
    `enemy_keeps={3:(300,200), 4:(220,160)}`, and `enemy_fortifications={4:[...]}` MUST target
    seat 3 / (300,200) and NEVER seat 4's fortification!"""
    seat4_fort = [{"x": 220, "y": 160, "type": 78}]

    # 1. Unique matching slot in enemy_keeps -> infers active_target = 3, ignores seat 4's fort
    choice = emplacement.select_emplacement(
        39,
        (100, 200),
        target_slot=None,
        target_keep=(300, 200),
        enemy_keeps={3: (300, 200), 4: (220, 160)},
        enemy_fortifications={4: seat4_fort},
    )
    assert choice is not None
    assert choice.target_slot == 3
    assert choice.in_range_targets
    assert all((t[0], t[1]) == (300, 200) for t in choice.in_range_targets)
    assert all((t[0], t[1]) != (220, 160) for t in choice.in_range_targets)

    # 2. Unmatched target_keep with target_slot=None -> strictly constrains to target_keep only
    choice_unmatched = emplacement.select_emplacement(
        39,
        (100, 200),
        target_slot=None,
        target_keep=(300, 200),
        enemy_keeps={4: (220, 160)},
        enemy_fortifications={4: seat4_fort},
    )
    assert choice_unmatched is not None
    assert choice_unmatched.target_slot is None
    assert choice_unmatched.in_range_targets
    assert all((t[0], t[1]) == (300, 200) for t in choice_unmatched.in_range_targets)
    assert all((t[0], t[1]) != (220, 160) for t in choice_unmatched.in_range_targets)

    # 3. Ambiguous duplicate coordinates in enemy_keeps -> does not guess slot, strictly targets target_keep
    choice_ambig = emplacement.select_emplacement(
        39,
        (100, 200),
        target_slot=None,
        target_keep=(300, 200),
        enemy_keeps={3: (300, 200), 5: (300, 200), 4: (220, 160)},
        enemy_fortifications={4: seat4_fort},
    )
    assert choice_ambig is not None
    assert choice_ambig.target_slot is None
    assert all((t[0], t[1]) == (300, 200) for t in choice_ambig.in_range_targets)
