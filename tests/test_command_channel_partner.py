"""The command channel is shared, not taken: every word of the one tool (shc.py) notes itself as a partner while it
runs and gives the note back when it ends. And no two commands of the channel carry the same number.

The checker's finding R1 of 23.12.2026 (DD-Berichte/SAI/belege/2026-12-23_shc-befehle/pruefer_pruefe.md): the note of a
partner ("<pid> partner") was never given back, because giving back compared the file with the bare process number. So
every `shc` call - also the read-only `shc pruefe` - locked SamurAI's starter out of the channel ("KANAL BELEGT") until
the note had grown old. Logic only: the note lies in the test's own folder, nothing is sent."""

import importlib.util
import os
import threading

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


# ---- the numbers of the commands (#382)
# In the probe match of 26.12.2026 SamurAI's program and the driver of the probe sent at the same moment and were given the
# same numbers; the game's module took the driver's "go on" for done, and the match stood for 4 min 46 s.


def a_program(folder, name):
    """The channel as a program of its own has it: its own copy of the module, the files of the channel shared."""
    spec = importlib.util.spec_from_file_location(name, befehl.__file__)
    program = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(program)
    program.MERKER = str(folder / ".last_number")
    program.NUMBER_LOCK = str(folder / ".last_number.lock")
    return program


def test_a_number_that_was_given_leaves_no_lock_behind(tmp_path):
    program = a_program(tmp_path, "program_1")
    program.neue_id()
    assert os.listdir(tmp_path) == [".last_number"]


def test_two_programs_never_give_out_the_same_number(tmp_path):
    programs = [a_program(tmp_path, "program_%d" % n) for n in (1, 2)]
    given, together = [[], []], threading.Barrier(2)

    def draw(mine):
        for _ in range(60):
            together.wait()  # both ask at the same moment, every time
            given[mine].append(programs[mine].neue_id())

    drawers = [threading.Thread(target=draw, args=(n,)) for n in (0, 1)]
    for drawer in drawers:
        drawer.start()
    for drawer in drawers:
        drawer.join()
    assert len(set(given[0] + given[1])) == 120
    assert given[0] == sorted(given[0]) and given[1] == sorted(given[1])


def test_the_second_program_counts_on_from_the_first(tmp_path):
    first, second = (a_program(tmp_path, "program_%d" % n) for n in (1, 2))
    numbers = [first.neue_id(), second.neue_id(), first.neue_id(), second.neue_id()]
    assert numbers == sorted(set(numbers))


def test_a_list_gets_its_numbers_at_once_and_the_next_one_counts_on(tmp_path):
    program, other = (a_program(tmp_path, "program_%d" % n) for n in (1, 2))
    many = program.new_ids(5)
    assert many == sorted(set(many)) and len(many) == 5
    assert {number % 8 for number in many} == {
        program.SPIELER % 8
    }  # each player's numbers are his own
    assert other.neue_id() > many[-1]
    assert program.new_ids(0) == []


def test_a_list_of_commands_is_numbered_and_a_number_it_brings_stays(monkeypatch):
    sent = []
    monkeypatch.setattr(befehl, "new_ids", lambda count: list(range(100, 100 + count)))
    monkeypatch.setattr(befehl, "sende", lambda packet, bis=None: sent.append(packet) or [])
    shc.senden([{"pause": True}, {"tick": 1, "id": 7}, {"pause": False}])
    assert [c["id"] for c in sent[0]["befehle"]] == [100, 7, 101]


def test_a_number_that_cannot_be_written_leaves_no_lock_behind_either(tmp_path, monkeypatch):
    program = a_program(tmp_path, "program_1")

    def full(*_args, **_named):
        raise OSError("no space left")

    monkeypatch.setattr(program, "io", type("NoFile", (), {"open": staticmethod(full)}))
    with pytest.raises(OSError):
        program.neue_id()
    assert os.listdir(tmp_path) == []


def test_all_that_belongs_to_the_channel_lies_beside_it_in_the_games_folder():
    # in the state folder of a checkout two programs from two checkouts would not see each other
    beside = os.path.dirname(befehl.BEFEHL)
    program = a_program_as_it_is()
    for path in (program.MERKER, program.NUMBER_LOCK, program.SENDE, program.LAUF):
        assert os.path.dirname(path) == beside


def a_program_as_it_is():
    spec = importlib.util.spec_from_file_location("program_as_it_is", befehl.__file__)
    program = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(program)
    return program
