# -*- coding: utf-8 -*-
"""Daniel 29.11.2026 19:53 "Ich will das am liebsten festschreiben": a castle builder start is held at tick 1 by the game's own
tick pause, armed BEFORE the start button in the same list - never by polling from outside and pausing afterwards (19:50: tick 44)."""

import pytest

from selfaware.game.ucp import shc


def peek(address, value):
    return "[villagestudio]: PEEK 0x%08X: %08X" % (address, value)


def run(monkeypatch, state, maps=10, bridge_knows=True):
    """The map choice lists `maps` maps; row 7 is asked for. Returns what was sent and what the start gave back."""
    sent = []

    def fake_send(lst, warte=None, bis=None):
        assert warte is None
        sent.append(lst)
        lines = []
        for c in lst:
            if "knopf" in c and not bridge_knows:
                lines.append(
                    "[villagestudio]: KNOPF: unbekannter Handler oder Nummer fehlt: " + c["knopf"]
                )
            for address, value in ((shc.MAP_COUNT, maps), (shc.MAP_SCROLL, 0), (shc.MAP_ROW, 7)):
                if c.get("peek") == address:
                    lines.append(peek(address, value))
        return lines

    monkeypatch.setattr(shc, "senden", fake_send)
    monkeypatch.setattr(shc, "menue", lambda: None)
    monkeypatch.setattr(
        shc, "until_screen", lambda wanted: dict(state, antwortet=True, ansicht=wanted)
    )
    monkeypatch.setattr(
        shc, "zustand", lambda: pytest.fail("a game that stands is not looked at again")
    )
    return sent, lambda: shc.castle_builder_start(7)


def pressed(sent):
    return [c.get("nr") for lst in sent for c in lst if "knopf" in c]


def test_tick_pause_is_armed_before_the_start_button(monkeypatch):
    sent, start = run(monkeypatch, {"pause": 1, "tick": 1, "gameover": 0})
    z = start()
    button = [lst for lst in sent if any(c.get("nr") == 0x41 for c in lst)][0]
    keys = [next(iter(k for k in c if k != "id")) for c in button]
    assert keys == ["tickpause", "knopf"]
    assert button[0]["tickpause"] == {"bei": 1}
    assert z["tick"] == 1


def test_a_game_that_begins_already_paused_before_its_first_tick_is_held(monkeypatch):
    _, start = run(monkeypatch, {"pause": 1, "tick": 0, "gameover": 0})
    z = start()
    assert (z["ansicht"], z["pause"], z["tick"]) == (shc.IN_PARTIE, 1, 0)


def test_a_later_tick_is_an_error_and_no_tick_pause_stays_armed(monkeypatch):
    sent, start = run(monkeypatch, {"pause": 1, "tick": 44, "gameover": 0})
    with pytest.raises(shc.Fehler):
        start()
    assert sent[-1] == [{"tickpause": "aus"}]


def test_no_tick_pause_stays_armed_after_a_good_start(monkeypatch):
    sent, start = run(monkeypatch, {"pause": 1, "tick": 1, "gameover": 0})
    start()
    assert sent[-1] == [{"tickpause": "aus"}]


def test_a_row_past_the_end_of_the_map_list_is_an_error_before_the_start_button(monkeypatch):
    sent, start = run(monkeypatch, {"pause": 1, "tick": 1, "gameover": 0}, maps=5)
    with pytest.raises(shc.Fehler, match="steht nicht in der Burgenbau-Kartenliste"):
        start()
    assert 0x41 not in pressed(sent)


def test_a_bridge_that_does_not_know_the_buttons_is_named(monkeypatch):
    sent, start = run(monkeypatch, {"pause": 1, "tick": 1, "gameover": 0}, bridge_knows=False)
    with pytest.raises(shc.Fehler, match="kennt den Knopf nicht"):
        start()
    assert 0x41 not in pressed(sent)
