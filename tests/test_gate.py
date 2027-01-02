"""Her gate stays open while her men go out through it (ai/brain/gate.py), and how she orders it."""

import importlib.util
import pathlib
import types

REPO = pathlib.Path(__file__).resolve().parents[1]


def load(name, *parts):
    spec = importlib.util.spec_from_file_location(name, REPO.joinpath(*parts))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gate = load("samurai_gate", "ai", "brain", "gate.py")
run = load("samurai_run_gate", "ai", "run.py")
HOME, GATE, FAR = (128, 140), (128, 161), (86, 205)
LISTED = {
    "columns": ["number", "uid", "type", "x", "y", "owner"],
    "rows": [[7, 70, 45, *GATE, 2], [8, 80, 3, 120, 150, 2], [9, 90, 45, 140, 250, 3]],
}


def opened(leave, foes, listed=LISTED):
    return gate.to_open(listed, 2, HOME, leave, foes)


def test_it_is_held_open_for_those_who_go_out_even_when_his_riders_are_near():
    riders = [(149, 166), (151, 166), (148, 166), (152, 168)]
    assert opened([((127, 150), FAR)] * 5, riders) == [(7, 70)]
    assert opened([((127, 150), FAR)] * 4, riders) == []  # as many of his as of hers: it shuts


def test_who_is_outside_or_stays_inside_needs_no_gate():
    assert opened([((91, 200), FAR)] * 5, []) == []
    assert opened([((127, 150), (128, 130))] * 5, []) == []
    assert opened([((127, 150), (130, 170))] * 5, []) == []  # he stays right before it
    assert opened([], []) == []


def test_without_the_uid_in_the_list_no_gate_is_opened():
    short = {"columns": ["number", "type", "x", "y", "owner"], "rows": [[7, 45, *GATE, 2]]}
    assert opened([((127, 150), FAR)], [], short) == []


def player(taken=True):
    told, said, notes = [], [], []
    hers = types.SimpleNamespace(
        stopped=False,
        slot=2,
        gates_open={},
        council=types.SimpleNamespace(
            strikes=types.SimpleNamespace(path={101: [(127, 155), FAR], 102: []})
        ),
        hands=types.SimpleNamespace(open_gate=lambda *one: told.append(one) or taken),
        note=lambda kind, tick, **more: notes.append((tick, more["verb"], more["answer"])),
        say=said.append,
    )
    return hers, told, said, notes


def test_she_opens_it_again_before_it_looks_for_enemies_and_says_so_once():
    hers, told, said, notes = player()
    picture = {"listed": LISTED, "home": HOME, "positions": {101: (127, 150)}, "hostile": {}}
    for tick in (1000, 1100, 1300, 1600):
        run.Player.hold_gate(hers, tick, picture)
    assert told == [(7, 70)] * 3 and len(said) == 1
    assert notes == [(tick, "open_gate", "queued") for tick in (1000, 1300, 1600)]
    picture["positions"] = {101: (91, 200)}  # he is through
    run.Player.hold_gate(hers, 3000, picture)
    assert len(told) == 3


def test_without_a_look_at_the_buildings_she_orders_nothing():
    hers, told, _said, _notes = player()
    run.Player.hold_gate(hers, 1000, {"home": HOME, "positions": {101: (127, 150)}, "hostile": {}})
    assert not told


def test_the_order_is_the_games_own_click_on_the_gate():
    hands, asked = run.hands, []
    h = hands.Hands(lambda _commands: [], 2)
    h.ask = lambda order, _sign: asked.append(order) or ["abgesetzt=true"]
    h.stamped = lambda lines: lines[0]
    assert h.open_gate(7, 70) is True
    assert asked == [{"player": 2, "spielbefehl": {"nr": 45, "werte": [7, 11, 70]}}]


def test_route_aware_opens_only_east_gate_never_west_gate_with_raiders():
    """With 5 friendly units leaving east and 4 raiders at the west gate, ONLY the east gate opens!"""
    home = (100, 100)
    east_gate = (115, 100)
    west_gate = (85, 100)
    listed = {
        "columns": ["number", "uid", "type", "x", "y", "owner"],
        "rows": [
            [11, 1101, 45, *east_gate, 2],
            [12, 1202, 45, *west_gate, 2],
        ],
    }
    leave_east = [((105, 100), (200, 100), [(105, 100), (115, 100), (200, 100)])] * 5
    west_raiders = {1: (80, 100), 2: (79, 100), 3: (81, 101), 4: (78, 99)}
    foe_kinds = {1: 74, 2: 74, 3: 74, 4: 74}

    opened_gates = gate.to_open(listed, 2, home, leave_east, west_raiders, foe_kinds=foe_kinds)
    assert opened_gates == [(11, 1101)]

    # Even with zero raiders at the west gate, west gate is NOT on the eastbound route and never opens
    assert gate.to_open(listed, 2, home, leave_east, {}) == [(11, 1101)]

    # Returning units approaching from the east open ONLY the east gate
    returning_east = [((135, 100), (100, 100))] * 3
    assert gate.to_open(listed, 2, home, returning_east, {}) == [(11, 1101)]


def test_arrival_time_safety_window_catches_fast_riders_at_55_tiles_and_ignores_slow_or_far_foes():
    """No 50-tile blind spot: Knights/Horse Archers at 55 tiles arrive in <600 ticks and block opening,
    while slow Swordsmen at 55 tiles (2,200 ticks) or Knights at 95 tiles (>1,000 ticks) are safe."""
    home = (100, 100)
    east_gate = (115, 100)
    listed = {
        "columns": ["number", "uid", "type", "x", "y", "owner"],
        "rows": [[11, 1101, 45, *east_gate, 2]],
    }
    leave_east = [((105, 100), (200, 100))] * 5
    # 5 Horse Archers (74) / Knights (28) at 55 tiles east (x=170 -> dist 55, arrival ~587 ticks <= 850)
    fast_riders_55 = {i: (170, 100) for i in range(1, 6)}
    fast_kinds = {1: 28, 2: 28, 3: 74, 4: 74, 5: 74}
    assert gate.to_open(listed, 2, home, leave_east, fast_riders_55, foe_kinds=fast_kinds) == []

    # 5 slow European Swordsmen (27, 40 ticks/tile -> 2,200 ticks at 55 tiles) -> safely ignored!
    slow_kinds = dict.fromkeys(range(1, 6), 27)
    assert gate.to_open(listed, 2, home, leave_east, fast_riders_55, foe_kinds=slow_kinds) == [
        (11, 1101)
    ]

    # 5 Knights (28) at 95 tiles east (arrival ~1,013 ticks > 850) -> safely ignored!
    far_knights_95 = {i: (210, 100) for i in range(1, 6)}
    assert gate.to_open(listed, 2, home, leave_east, far_knights_95, foe_kinds=fast_kinds) == [
        (11, 1101)
    ]

    # Live modded rules boosting Swordsmen (27) to speed_level=0 (8 ticks/tile -> 440 ticks at 55 tiles) -> BLOCKS!
    modded_rules = types.SimpleNamespace(unit_speed_level={27: 0})
    assert (
        gate.to_open(
            listed,
            2,
            home,
            leave_east,
            fast_riders_55,
            foe_kinds=slow_kinds,
            rules=modded_rules,
        )
        == []
    )


def test_hold_gate_crisis_cancellation_refusal_no_cooldown_and_uid_change_clears_cooldown():
    """Verify:
    1. Refusal NEVER records cooldown so the next tick retries immediately.
    2. Rebuilt gatehouse with a new UID is NEVER suppressed by an old UID's cooldown.
    3. Crisis OR enemy arriving within arrival-time range cancels actively forced-open gate via GATE_CLOSE.
    """
    calls: list[tuple[int, int, int | None]] = []
    notes: list[tuple] = []
    allow_open = [False]

    class FakeHands:
        def gate_open_close(self, number, state, uid=None):
            calls.append((number, state, uid))
            if state == run.hands.GATE_OPEN:
                return allow_open[0]
            return True

    home = (100, 100)
    east_gate = (115, 100)
    listed = {
        "columns": ["number", "uid", "type", "x", "y", "owner"],
        "rows": [[11, 1101, 45, *east_gate, 2]],
    }
    picture = {
        "listed": listed,
        "home": home,
        "positions": {1: (105, 100), 2: (106, 100), 3: (107, 100)},
        "hostile": {},
        "hostile_kinds": {},
    }
    hers = types.SimpleNamespace(
        stopped=False,
        slot=2,
        mind_decision=None,
        gates_open={},
        council=types.SimpleNamespace(
            strikes=types.SimpleNamespace(
                path={
                    1: [(115, 100), (200, 100)],
                    2: [(115, 100), (200, 100)],
                    3: [(115, 100), (200, 100)],
                }
            )
        ),
        hands=FakeHands(),
        note=lambda *args, **kwargs: notes.append((args, kwargs)),
        say=lambda _msg: None,
        halt=lambda *_args: None,
    )

    # 1. Refused open -> MUST NOT record cooldown!
    run.Player.hold_gate(hers, 500, picture)
    assert calls == [(11, run.hands.GATE_OPEN, 1101)]
    assert hers.gates_open == {}
    assert notes[-1][1]["answer"] == "refused"

    # Very next tick (505, well inside STAYS/2) retries immediately and succeeds!
    allow_open[0] = True
    run.Player.hold_gate(hers, 505, picture)
    assert calls[-1] == (11, run.hands.GATE_OPEN, 1101)
    assert hers.gates_open == {(11, 1101): 505 + gate.STAYS}

    # 2. Gatehouse 11 destroyed & rebuilt with new UID 2202 -> NOT suppressed by 1101's cooldown!
    listed["rows"][0][1] = 2202
    run.Player.hold_gate(hers, 520, picture)
    assert calls[-1] == (11, run.hands.GATE_OPEN, 2202)
    assert hers.gates_open == {(11, 2202): 520 + gate.STAYS}

    # 3. Home crisis begins while gate (11, 2202) is actively forced open -> immediately sends GATE_CLOSE!
    run.Player.hold_gate(hers, 550, picture, home_crisis=True)
    assert calls[-1] == (11, run.hands.GATE_CLOSE, 2202)
    assert hers.gates_open == {}
    assert notes[-1][1]["verb"] == "close_gate"
    assert notes[-1][1]["purpose"] == "crisis"

    # 4. Re-open gate, then units finish leaving AND fast knights enter 55-tile arrival range -> sends GATE_CLOSE!
    run.Player.hold_gate(hers, 600, picture, home_crisis=False)
    assert hers.gates_open == {(11, 2202): 600 + gate.STAYS}
    picture["positions"] = {1: (180, 100), 2: (181, 100), 3: (182, 100)}
    picture["hostile"] = {90: (170, 100)}
    picture["hostile_kinds"] = {90: 28}  # Knight at 55 tiles
    run.Player.hold_gate(hers, 620, picture, home_crisis=False)
    assert calls[-1] == (11, run.hands.GATE_CLOSE, 2202)
    assert hers.gates_open == {}
    assert notes[-1][1]["verb"] == "close_gate"
    assert notes[-1][1]["purpose"] == "threat"


def test_normal_player_sight_populates_filtered_listed_and_wires_hold_gate():
    """Player.sight() MUST populate picture['listed'] with hidden enemy traps stripped so hold_gate() fires."""
    from ai.observe.seat_view import FairnessGate

    sent_gates: list[tuple[int, int, int | None]] = []

    class FakeHands:
        def gate_open_close(self, number, state, uid=None):
            sent_gates.append((number, state, uid))
            return True

        def ground(self, *_args, **_kwargs):
            raise run.hands.NoAnswer("wegkarte")

    btable = {
        name: {"laufzeit": i, "mapper": i, "b": 3, "h": 3}
        for i, name in enumerate(run.PLAN, start=1)
    }
    btable[run.STOCKPILE] = {"laufzeit": 10, "mapper": 52, "b": 5, "h": 5}
    p = run.Player(
        lambda _cmds: [],
        btable,
        lambda _path: "",
        lambda _m: None,
        slot=2,
    )
    p.new_match()
    p.slot = 2
    p.hands = FakeHands()
    p.fairness_profile = "fair_human_strict"
    p.fairness_gate = FairnessGate(profile="fair_human_strict")
    p.keeps = {2: (100, 100), 3: (300, 300)}
    p.standing = lambda _view: {2: (100, 100), 3: (300, 300)}
    p.council.strikes.path = {
        1: [(115, 100), (200, 100)],
        2: [(115, 100), (200, 100)],
        3: [(115, 100), (200, 100)],
        4: [(115, 100), (200, 100)],
        5: [(115, 100), (200, 100)],
    }

    goods = [0] * 24
    goods[14] = 2000
    view = {
        "tick": 500,
        "view": 14,
        "seed": 42,
        "map": "Test",
        "players": [
            {
                "slot": 2,
                "team": 1,
                "goods": goods,
                "popularity": 5000,
                "pop_food": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fear": 0,
                "fear_level": 0,
                "pop_tax": 0,
                "pop_crowding": 0,
                "pop_fair": 0,
                "population": 20,
                "housing": 24,
                "tax_level": 3,
                "rations": 2,
                "army": 5,
                "ai_type": 0,
                "human_entry": 1,
                "current_ai": 16,
                "alive": 1,
            },
            {
                "slot": 3,
                "team": 2,
                "goods": goods,
                "popularity": 5000,
                "pop_food": 0,
                "pop_ale": 0,
                "pop_religion": 0,
                "pop_fear": 0,
                "fear_level": 0,
                "pop_tax": 0,
                "pop_crowding": 0,
                "pop_fair": 0,
                "population": 20,
                "housing": 24,
                "tax_level": 3,
                "rations": 2,
                "army": 4,
                "ai_type": 2,
                "human_entry": -1,
                "current_ai": 1,
                "alive": 1,
            },
        ],
        "units": {"2:73": 5, "3:74": 4},
        "buildings": {"2:41": 1, "2:45": 2, "3:41": 1},
    }
    seen = {
        "tick": 500,
        "units": {
            "columns": [
                "number",
                "owner",
                "type",
                "x",
                "y",
                "health",
                "state",
                "walk_x",
                "walk_y",
                "melee_target",
                "uid",
            ],
            "rows": [
                [1, 2, 73, 105, 100, 15000, 101, 200, 100, 0, 1001],
                [2, 2, 73, 106, 100, 15000, 101, 200, 100, 0, 1002],
                [3, 2, 73, 107, 100, 15000, 101, 200, 100, 0, 1003],
                [4, 2, 73, 108, 100, 15000, 101, 200, 100, 0, 1004],
                [5, 2, 73, 109, 100, 15000, 101, 200, 100, 0, 1005],
                [60, 2, 55, 100, 100, 150000, 1, 100, 100, 0, 1060],
                [70, 3, 55, 300, 300, 150000, 1, 300, 300, 0, 2070],
                # 4 raiders at west gate (85, 100)
                [81, 3, 74, 80, 100, 10000, 1, 80, 100, 0, -1],
                [82, 3, 74, 79, 100, 10000, 1, 79, 100, 0, -1],
                [83, 3, 74, 81, 101, 10000, 1, 81, 101, 0, -1],
                [84, 3, 74, 78, 99, 10000, 1, 78, 99, 0, -1],
            ],
        },
        "buildings": {
            "columns": [
                "number",
                "uid",
                "type",
                "x",
                "y",
                "owner",
                "size",
                "health",
                "max_health",
                "fire",
                "door_x",
                "door_y",
                "ware",
                "stock",
                "capacity",
                "sleeping",
            ],
            "rows": [
                [1, 5001, 41, 100, 100, 2, 7, 1000, 1000, 0, 103, 107, 0, 0, 0, 0],
                [11, 5011, 45, 115, 100, 2, 5, 1000, 1000, 0, 117, 105, 0, 0, 0, 0],  # east gate
                [12, 5012, 45, 85, 100, 2, 5, 1000, 1000, 0, 87, 105, 0, 0, 0, 0],  # west gate
                [20, 6020, 41, 300, 300, 3, 7, 1000, 1000, 0, 303, 307, 0, 0, 0, 0],
                [21, 6021, 67, 290, 290, 3, 1, 100, 100, 0, 0, 0, 0, 0, 0, 0],  # hidden enemy pit!
            ],
        },
    }

    picture = p.sight(view, seen)
    assert "listed" in picture
    listed_types = [(row[2], row[5]) for row in picture["listed"]["rows"]]
    assert (67, 3) not in listed_types  # hidden enemy pit never leaked!
    p.hold_gate(500, picture, home_crisis=False)
    assert sent_gates == [(11, run.hands.GATE_OPEN, 5011)]


def test_lua_bridge_rejects_mismatched_gate_uid_with_zero_engine_commands(tmp_path, monkeypatch):
    """Real bridge/villagestudio/logik.lua verifies live gate UID BEFORE command 45 and returns
    a rejected DISPATCH_RESULT (uid_mismatch, 0 engine commands) on mismatch."""
    pytest = __import__("pytest")
    pytest.importorskip("lupa")
    from tests import test_wave13_bridge_eye_kern as w13

    mem = {
        w13.TICK: 200,
        w13.VIEW: w13.MATCH,
        w13.PAUSE: 0,
        w13.SLOT_ICH: 2,
        w13.GEBAEUDE + 8: 20,  # exclusive maxBuildingsCount
    }
    w13._put_building(mem, 11, owner=2, kind=45, uid=5011, state=1)
    harness = w13._BridgeHarness(tmp_path, monkeypatch, mem)
    h = run.hands.Hands(harness.send, 2)

    # 1. Stale/mismatched UID -> rejected with 0 engine commands and DISPATCH_RESULT uid_mismatch!
    ok_stale = h.gate_open_close(11, run.hands.GATE_OPEN, uid=9999)
    assert ok_stale is False
    assert harness.queued_engine_cmds == []
    assert h.last_dispatch is not None
    assert h.last_dispatch.status == "rejected"
    assert h.last_dispatch.reason == "uid_mismatch"
    assert h.last_dispatch.commands == 0

    # 2. Matching live UID -> dispatches OpenSHC command 45 with exact [11, 11, 5011]!
    ok_live = h.gate_open_close(11, run.hands.GATE_OPEN, uid=5011)
    assert ok_live is True
    assert len(harness.queued_engine_cmds) == 1
    cmd_nr, params = harness.queued_engine_cmds[0]
    assert cmd_nr == 45
    assert params[:3] == [11, run.hands.GATE_OPEN, 5011]
    assert h.last_dispatch.status == "dispatched"
    assert h.last_dispatch.commands == 1
