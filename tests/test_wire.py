"""ai/hands/wire.py: the one line to the game's bridge, for her brain and for her quick hand beside it."""

import importlib.util
import os
import threading

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = importlib.util.spec_from_file_location(
    "samurai_wire", os.path.join(ROOT, "ai", "hands", "wire.py")
)
wire = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(wire)


class Bridge:
    """Answers a list of commands with a line for each, as the game's bridge does. While `held` is clear a question stays open."""

    def __init__(self):
        self.lists, self.begun, self.held = [], threading.Semaphore(0), threading.Event()
        self.held.set()
        self.at_once = self.most = 0

    def send(self, commands):
        self.at_once += 1
        self.most = max(self.most, self.at_once)
        self.lists.append(commands)
        self.begun.release()
        self.held.wait()
        self.at_once -= 1
        return [
            "PEEK 0x%08X: 1" % c["peek"] if "peek" in c else "ANGRIFF %s" % c["angriff"]
            for c in commands
        ]


def peek(address):
    return {"peek": address, "worte": 1}


def beside(work, *args):
    """Runs work in a thread of its own; its result or its error comes back by the list it gives."""
    came = []

    def run():
        try:
            came.append(work(*args))
        except Exception as error:
            came.append(error)

    thread = threading.Thread(target=run)
    thread.start()
    return thread, came


def waiting(line, number):
    """Waits until so many wait for company."""
    with line.free:
        while len(line.riders) < number:
            line.free.wait(0)


def test_a_question_goes_out_as_it_is_and_brings_its_answer():
    bridge = Bridge()
    line = wire.Line(bridge.send)
    assert line.ask([peek(1), peek(2)]) == ["PEEK 0x00000001: 1", "PEEK 0x00000002: 1"]
    assert line.ride([peek(3)]) == ["PEEK 0x00000003: 1"]
    assert bridge.lists == [[peek(1), peek(2)], [peek(3)]]


def test_what_her_quick_hand_asks_while_the_line_is_busy_goes_along_with_the_next_question(
    monkeypatch,
):
    monkeypatch.setattr(wire, "COMPANY", 30)  # her brain asks again well within that
    bridge = Bridge()
    line = wire.Line(bridge.send)
    bridge.held.clear()
    first, _ = beside(line.ask, [peek(1)])
    bridge.begun.acquire()
    hand, answer = beside(line.ride, [{"angriff": "7"}, peek(3)])
    waiting(line, 1)
    bridge.held.set()
    first.join()
    assert line.ask([peek(2)]) == ["PEEK 0x00000002: 1"]  # she gets her own answer only
    hand.join()
    assert answer == [["ANGRIFF 7", "PEEK 0x00000003: 1"]]
    assert bridge.lists == [[peek(1)], [peek(2), wire.BREAK, {"angriff": "7"}, peek(3)]]


def test_without_a_next_question_her_quick_hand_asks_by_itself(monkeypatch):
    monkeypatch.setattr(wire, "COMPANY", 0)
    bridge = Bridge()
    line = wire.Line(bridge.send)
    bridge.held.clear()
    first, _ = beside(line.ask, [peek(1)])
    bridge.begun.acquire()
    hand, answer = beside(line.ride, [peek(3)])
    waiting(line, 1)
    bridge.held.set()
    first.join()
    hand.join()
    assert answer == [["PEEK 0x00000003: 1"]]
    assert bridge.lists == [[peek(1)], [peek(3)]] and not line.riders


def test_only_one_list_at_a_time_is_out(monkeypatch):
    monkeypatch.setattr(wire, "COMPANY", 0)
    bridge = Bridge()
    line = wire.Line(bridge.send)
    threads = [
        beside(lambda ask=ask, n=n: [ask([peek(n * 100 + k)]) for k in range(40)])
        for n, ask in ((1, line.ask), (2, line.ride))
    ]
    for thread, _ in threads:
        thread.join()
    for n, (_, came) in zip((1, 2), threads, strict=True):
        assert came == [[["PEEK 0x%08X: 1" % (n * 100 + k)] for k in range(40)]]
    assert bridge.most == 1


def test_when_the_list_goes_wrong_everybody_in_it_hears_it(monkeypatch):
    monkeypatch.setattr(wire, "COMPANY", 30)
    bridge = Bridge()

    def send(commands):
        lines = bridge.send(commands)
        if len(bridge.lists) == 2:
            raise RuntimeError("the channel is taken")
        return lines

    line = wire.Line(send)
    bridge.held.clear()
    first, _ = beside(line.ask, [peek(1)])
    bridge.begun.acquire()
    hand, answer = beside(line.ride, [peek(3)])
    waiting(line, 1)
    bridge.held.set()
    first.join()
    with pytest.raises(RuntimeError, match="taken"):
        line.ask([peek(2)])
    hand.join()
    assert isinstance(answer[0], RuntimeError)
    assert line.ask([peek(4)]) == ["PEEK 0x00000004: 1"]  # and the line is free again


def test_whom_the_bridge_answers_nothing_gets_nothing_instead_of_the_answer_to_another():
    asked = "%s: 00905A4D" % wire.BROKEN
    assert wire.parted(["a", asked, "b", "c"], 2) == [["a"], ["b", "c"]]
    assert wire.parted(["a"], 3) == [["a"], [], []]
    assert wire.parted([], 1) == [[]]


def test_nobody_asks_while_something_is_to_be_done_in_quiet(monkeypatch):
    monkeypatch.setattr(wire, "COMPANY", 0)
    bridge = Bridge()
    line = wire.Line(bridge.send)
    begun, go_on = threading.Event(), threading.Event()

    def work():
        begun.set()
        go_on.wait()
        return list(bridge.lists)

    thread, seen = beside(line.quiet, work)
    begun.wait()
    hand, answer = beside(line.ride, [peek(3)])
    waiting(line, 1)
    go_on.set()
    thread.join()
    hand.join()
    assert seen == [[]] and answer == [["PEEK 0x00000003: 1"]]
