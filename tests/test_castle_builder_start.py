# -*- coding: utf-8 -*-
"""Daniel 29.11.2026 19:53 "Ich will das am liebsten festschreiben": a castle builder start is held at tick 1 by the game's own
tick pause, armed BEFORE the start button in the same list - never by polling from outside and pausing afterwards (19:50: tick 44)."""

import pytest

from selfaware.game.ucp import shc


def run(monkeypatch, state):
    sent = []

    def fake_send(lst, warte=2.5, bis=None):
        sent.append(lst)
        return ["TICKPAUSE: angehalten bei Tick 1"] if any("tickpause" in c for c in lst) else []

    monkeypatch.setattr(shc, "senden", fake_send)
    monkeypatch.setattr(shc, "menue", lambda: None)
    monkeypatch.setattr(shc, "warte_ansicht", lambda *a, **k: state)
    monkeypatch.setattr(shc, "zustand", lambda: state)
    return sent, shc.castle_builder_start(7)


def test_tick_pause_is_armed_before_the_start_button(monkeypatch):
    sent, z = run(monkeypatch, {"pause": 1, "tick": 1})
    start = [lst for lst in sent if any(c.get("nr") == 0x41 for c in lst)][0]
    keys = [next(iter(k for k in c if k != "id")) for c in start]
    assert keys == ["tickpause", "knopf"]
    assert start[0]["tickpause"] == {"bei": 1}
    assert z["tick"] == 1


def test_a_later_tick_is_an_error(monkeypatch):
    with pytest.raises(shc.Fehler):
        run(monkeypatch, {"pause": 1, "tick": 44})
