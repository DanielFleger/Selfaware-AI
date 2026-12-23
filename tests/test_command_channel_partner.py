"""The command channel is shared, not taken: every word of the one tool (shc.py) notes itself as a partner while it
runs and gives the note back when it ends.

The checker's finding R1 of 23.12.2026 (DD-Berichte/SAI/belege/2026-12-23_shc-befehle/pruefer_pruefe.md): the note of a
partner ("<pid> partner") was never given back, because giving back compared the file with the bare process number. So
every `shc` call - also the read-only `shc pruefe` - locked SamurAI's starter out of the channel ("KANAL BELEGT") until
the note had grown old. Logic only: the note lies in the test's own folder, nothing is sent."""

import os

import pytest

from selfaware.game.ucp import befehl, shc


@pytest.fixture
def note(monkeypatch, tmp_path):
    """The file in which a process notes that it uses the channel - here in the test's own folder, and the channel
    starts as no partner, whatever an earlier test left behind."""
    path = tmp_path / "state" / ".lauf_test"
    monkeypatch.setattr(befehl, "LAUF", str(path))
    monkeypatch.setattr(befehl, "PARTNER", False)
    return path


def test_the_note_of_a_partner_is_given_back(note, monkeypatch):
    monkeypatch.setattr(befehl, "PARTNER", True)
    befehl.belege()
    assert note.read_text() == "%d partner" % os.getpid()
    befehl.freigeben()
    assert not note.exists()


def test_the_note_of_a_single_owner_is_given_back(note):
    befehl.belege()
    assert note.read_text() == str(os.getpid())
    befehl.freigeben()
    assert not note.exists()


@pytest.mark.parametrize("text", ["%d", "%d partner"])
def test_the_note_of_another_process_stays(note, text):
    note.parent.mkdir(parents=True)
    someone_else = text % (os.getpid() + 1)
    note.write_text(someone_else)
    befehl.freigeben()
    assert note.read_text() == someone_else


def test_giving_back_without_a_note_is_no_error(note):
    befehl.freigeben()
    assert not note.exists()


def test_the_tool_takes_the_channel_as_a_partner(note):
    channel = shc.share_channel()
    assert channel is befehl and befehl.PARTNER is True
    assert note.read_text() == "%d partner" % os.getpid()


def test_a_word_of_the_tool_holds_the_note_while_it_runs_and_leaves_none_behind(note, monkeypatch):
    seen = []
    monkeypatch.setitem(shc.BEFEHLE, "zustand", lambda: seen.append(note.read_text()) or "fine")
    assert shc.main(["zustand"]) == 0
    assert seen == ["%d partner" % os.getpid()]
    assert not note.exists()


@pytest.mark.parametrize("failure", [shc.Fehler("the game said no"), RuntimeError("unexpected")])
def test_a_word_that_fails_leaves_no_note_behind_either(note, monkeypatch, failure):
    def word():
        raise failure

    monkeypatch.setitem(shc.BEFEHLE, "zustand", word)
    # an unexpected failure is reported together with the game's state: that question is a stand-in here
    monkeypatch.setattr(shc, "zustand", lambda: {"antwortet": False, "text": "Spiel ist aus"})
    assert shc.main(["zustand"]) == 1
    assert not note.exists()


def test_after_a_look_with_the_tool_a_sender_that_is_no_partner_is_not_locked_out(
    note, monkeypatch
):
    # what SamurAI's starter met on 23.12.2026: "KANAL BELEGT: ein Lauf (Prozess 9412 partner) benutzt den Befehlskanal"
    monkeypatch.setitem(shc.BEFEHLE, "zustand", lambda: "fine")
    assert shc.main(["zustand"]) == 0
    # now another process comes that never became a partner
    monkeypatch.setattr(befehl, "PARTNER", False)
    monkeypatch.setattr(befehl.os, "getpid", lambda: -1)  # a process number no real process has
    befehl._kanal_frei()  # raises "KANAL BELEGT" if the look left its note behind
