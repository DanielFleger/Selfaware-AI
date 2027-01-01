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
