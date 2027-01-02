"""The command channel is shared, not taken: every word of the one tool (shc.py) notes itself as a partner while it
runs and gives the note back when it ends. And no two commands of the channel carry the same number.

The checker's finding R1 of 23.12.2026 (DD-Berichte/SAI/belege/2026-12-23_shc-befehle/pruefer_pruefe.md): the note of a
partner ("<pid> partner") was never given back, because giving back compared the file with the bare process number. So
every `shc` call - also the read-only `shc pruefe` - locked SamurAI's starter out of the channel ("KANAL BELEGT") until
the note had grown old. Logic only: the note lies in the test's own folder, nothing is sent."""

import importlib.util
import io
import json
import os
import threading

import pytest

from selfaware.game.ucp import befehl, shared_file, shc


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


def test_whatever_stood_in_the_file_of_the_last_number_the_next_program_finds_a_number_there(
    tmp_path,
):
    (tmp_path / ".last_number").write_text(
        "no number, and longer than any of them", encoding="utf-8"
    )
    first, second = (a_program(tmp_path, "program_%d" % n) for n in (1, 2))
    given = first.neue_id()
    assert (tmp_path / ".last_number").read_text(encoding="utf-8") == str(given)
    assert second.neue_id() > given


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

    def sende(packet, warte=None, bis=None, nummer=None):
        sent.append(([c["id"] for c in packet["befehle"]], warte, nummer))
        return []

    monkeypatch.setattr(befehl, "new_ids", lambda count: list(range(100, 100 + count)))
    monkeypatch.setattr(befehl, "sende", sende)
    shc.senden([{"pause": True}, {"tick": 1, "id": 7}, {"pause": False}])
    shc.senden([{"pause": True}], 5.0)
    # the last number is the list's own, fetched together with those of its commands
    assert sent == [([100, 7, 101], None, 102), ([100], 5.0, 101)]


def test_a_program_that_sends_for_long_fetches_its_numbers_in_blocks_and_one_that_sends_once_takes_one(
    tmp_path, monkeypatch
):
    programs = [a_program(tmp_path, "program_%d" % n) for n in (1, 2)]
    fetched = []

    def counting(fetch):
        def _fetch(count):
            fetched.append(count)
            assert len(fetched) < 50, "the file is asked for every number"
            return fetch(count)

        return _fetch

    for program in programs:
        monkeypatch.setattr(program, "_fetch", counting(program._fetch))
    given = [program.neue_id() for _ in range(700) for program in programs]
    assert len(set(given)) == 1400
    mine = fetched[::2]
    assert mine == [1, 1, 2, 4, 8, 16, 32, 64, 128, 256, 256]
    assert fetched[1::2] == mine


class Game:
    """The game behind the channel: every time the channel waits, a tick passes in which it reads the command file and
    writes its lines into the log - the receipt last."""

    def __init__(self, folder, monkeypatch):
        self.command, self.log = folder / "befehl.json", folder / "ucp3.log"
        self.write("what stood there before QUITTUNG 5")
        self.read, self.ticks, self.answers = [], 0, {}
        self.later = 0  # ticks it is busy before it reads the file
        self.receipt_after, self.owed = (
            0,
            [],
        )  # ticks from an answer to the receipt; [ticks left, line]
        monkeypatch.setattr(befehl, "BEFEHL", str(self.command))
        monkeypatch.setattr(befehl, "LOG", str(self.log))
        monkeypatch.setattr(befehl, "SENDE", str(folder / ".send"))
        monkeypatch.setattr(befehl, "MERKER", str(folder / ".number"))
        monkeypatch.setattr(befehl, "NUMBER_LOCK", str(folder / ".number.lock"))
        monkeypatch.setattr(befehl, "LAUF", str(folder / ".note"))
        monkeypatch.setattr(befehl, "PARTNER", True)
        monkeypatch.setattr(befehl, "_IN_STOCK", [])
        monkeypatch.setattr(befehl, "_LOG", shared_file.Growing())
        monkeypatch.setattr(befehl.time, "sleep", self.tick)

    def tick(self, _seconds):
        self.ticks += 1
        assert self.ticks < 100, "the channel waits for ever"
        if self.later:
            self.later -= 1
            self.write("somebody else's line")
            return
        if not self.owed:
            packet = json.loads(self.command.read_text(encoding="utf-8"))
            self.read.append(packet)
            for command in packet["befehle"]:
                for word, line in self.answers.items():
                    if word in command:
                        self.write(line)
            self.owed = [self.receipt_after, "QUITTUNG %d" % packet["id"]]
        left, receipt = self.owed
        self.owed = [left - 1, receipt] if left else []
        if not left:
            self.write(receipt)

    def write(self, line):
        with open(self.log, "a", encoding="utf-8") as log:
            log.write("2026-12-26 12:00:00.000 | [villagestudio]: %s\n" % line)


def test_the_answer_is_what_the_log_has_grown_by_up_to_the_commands_own_receipt(
    tmp_path, monkeypatch
):
    game = Game(tmp_path, monkeypatch)
    game.answers, game.later = {"peek": "PEEK 0x00000001: 7 ä"}, 3
    lines = shc.senden([{"peek": 1, "worte": 1}])
    assert lines[-2:] == [
        "[villagestudio]: PEEK 0x00000001: 7 ä",
        "[villagestudio]: QUITTUNG %d" % game.read[0]["id"],
    ]
    assert game.ticks == 4 and not any("before" in line for line in lines)
    assert not (tmp_path / ".send").exists()  # the next one may send
    # the number fetched for the list is the one it is sent with
    assert game.read[0]["id"] == game.read[0]["befehle"][0]["id"] + 8


@pytest.mark.parametrize(("shared", "ticks", "last"), [(True, 3, "QUITTUNG"), (False, 1, "PEEK")])
def test_who_shares_the_channel_waits_for_the_receipt_and_who_has_it_alone_for_the_word_he_names(
    tmp_path, monkeypatch, shared, ticks, last
):
    # else the other one would write his command over one the game has not read to its end
    game = Game(tmp_path, monkeypatch)
    monkeypatch.setattr(befehl, "PARTNER", shared)
    game.answers, game.receipt_after = {"peek": "PEEK 1: 7"}, 2
    lines = shc.senden([{"peek": 1}], bis="PEEK")
    assert game.ticks == ticks and last in lines[-1]


def test_the_log_stays_open_between_two_questions_and_a_new_log_of_the_game_is_noticed(
    tmp_path, monkeypatch
):
    game = Game(tmp_path, monkeypatch)
    game.answers = {"peek": "PEEK 1: 7"}
    opened, really_open = [], shared_file.open_shared
    monkeypatch.setattr(shared_file, "open_shared", lambda p: opened.append(p) or really_open(p))
    for _ in range(3):
        assert "PEEK 1: 7" in shc.senden([{"peek": 1}])[0]
    assert len(opened) == 1
    # a new run of the game: the old log is put aside while the channel still holds it, and a new one begun
    os.rename(game.log, tmp_path / "the log before.log")
    game.log.write_text("begins anew\n", encoding="utf-8")
    assert "PEEK 1: 7" in shc.senden([{"peek": 1}])[0]
    assert len(opened) == 2
    # one that was emptied and written again under the same name
    game.log.write_text("", encoding="utf-8")
    assert "PEEK 1: 7" in shc.senden([{"peek": 1}])[0]


def test_a_list_the_game_writes_again_and_again_is_opened_once_and_always_read_as_it_is_now(
    tmp_path, monkeypatch
):
    path = tmp_path / "gebaeude.txt"
    opened, really_open = [], shared_file.open_shared
    monkeypatch.setattr(shared_file, "open_shared", lambda p: opened.append(p) or really_open(p))
    lists = shared_file.Rewritten()
    for text in ("nr typ\n1 41\n" * 900, "nr typ\n", "", "nr typ\n2 19\n" * 40):
        path.write_text(text, encoding="utf-8", newline="")
        assert lists.read(str(path)).decode("utf-8") == text
    assert len(opened) == 1
    # another file under the same name: the game may write it so while she holds the old one
    os.rename(path, tmp_path / "the one before.txt")
    path.write_text("anew", encoding="utf-8")
    assert lists.read(str(path)) == b"anew" and len(opened) == 2
    # each name has a file of its own
    (tmp_path / "lagebild.txt").write_text("units", encoding="utf-8")
    assert lists.read(str(tmp_path / "lagebild.txt")) == b"units"
    assert lists.read(str(path)) == b"anew" and len(opened) == 3


def test_what_the_channel_notes_goes_where_it_was_told_to_and_leaves_the_screen_alone(
    tmp_path, monkeypatch, capsys
):
    game = Game(tmp_path, monkeypatch)
    game.answers = {"angriff": "ANGRIFF eingereiht Tick 900: 1 Einheiten, Schlange 1"}
    order = {"angriff": {"einheiten": [30], "ziel": 12}}
    shc.senden([dict(order)])
    assert "30" in capsys.readouterr().out  # to the screen as long as nobody says otherwise
    notes = io.StringIO()
    monkeypatch.setattr(befehl, "OUT", notes)
    shc.senden([dict(order)])
    assert "30" in notes.getvalue() and not capsys.readouterr().out


def test_without_an_answer_the_channel_gives_up_after_its_time_and_lets_the_next_one_send(
    tmp_path, monkeypatch
):
    Game(tmp_path, monkeypatch)
    now = [1000.0]
    monkeypatch.setattr(befehl.time, "time", lambda: now[0])

    def nothing_happens(seconds):
        now[0] += 1
        assert now[0] < 1100, "the channel waits for ever"

    monkeypatch.setattr(befehl.time, "sleep", nothing_happens)
    assert shc.senden([{"peek": 1, "worte": 1}]) == []
    assert now[0] >= 1020 and not (tmp_path / ".send").exists()


def test_what_the_lord_lock_takes_out_of_a_list_is_told_with_the_games_answer(
    tmp_path, monkeypatch
):
    # only when nothing was left of the list did the sender learn of it, until 26.12.2026
    from selfaware.execution import lordschutz

    game = Game(tmp_path, monkeypatch)
    game.answers = {"angriff": "ANGRIFF eingereiht Tick 900: 1 Einheiten, Schlange 1"}
    monkeypatch.setattr(lordschutz, "STAND", {"t": 900, "feind": {11}, "eigen": {7}})
    alone, hers = ({"angriff": {"einheiten": [nr], "ziel": 11}} for nr in (7, 30))
    lines = shc.senden([alone, hers])
    assert "gegnerischen Lord 11 allein mit unserem Lord verworfen" in lines[0]
    # her soldiers may go at an enemy lord at any tick: until 26.12.2026 not before tick 9600
    assert "ANGRIFF eingereiht" in lines[1] and game.read[0]["befehle"] == [hers]


def test_her_lord_goes_at_another_lord_only_with_the_word_that_he_surely_wins(monkeypatch):
    from selfaware.execution import lordschutz

    monkeypatch.setattr(lordschutz, "STAND", {"t": 900, "feind": {11}, "eigen": {7}})
    alone = {"einheiten": [7], "ziel": 11}
    # the word itself never reaches the game
    assert lordschutz.pruefe({"angriff": {**alone, lordschutz.LORD_MAY: True}}) == (
        {"angriff": alone},
        None,
    )
    for word in ({}, {lordschutz.LORD_MAY: False}, {lordschutz.LORD_MAY: 1}):
        kept, told = lordschutz.pruefe({"angriff": {**alone, **word}})
        assert kept is None and "verworfen" in told


def test_the_note_of_who_uses_the_channel_is_read_again_only_when_it_was_written_anew(
    tmp_path, monkeypatch
):
    note, read, really_open = tmp_path / ".note", [], io.open
    monkeypatch.setattr(befehl, "LAUF", str(note))
    monkeypatch.setattr(befehl, "PARTNER", True)
    monkeypatch.setattr(befehl, "_NOTE", (None, ""))
    monkeypatch.setattr(befehl.io, "open", lambda *a, **k: read.append(a) or really_open(*a, **k))
    befehl._kanal_frei()  # nobody
    note.write_text("1 partner", encoding="utf-8")
    read.clear()
    for _ in range(3):
        befehl._kanal_frei()
    assert len(read) == 1
    note.write_text("1", encoding="utf-8")  # one who shares the channel with nobody
    read.clear()
    for _ in range(3):
        with pytest.raises(RuntimeError, match="KANAL BELEGT"):
            befehl._kanal_frei()
    assert len(read) == 1
    old = os.stat(note).st_mtime - 60
    os.utime(note, (old, old))  # he has not been heard of for a minute
    befehl._kanal_frei()


def test_a_number_that_cannot_be_written_leaves_no_lock_behind_either(tmp_path, monkeypatch):
    program = a_program(tmp_path, "program_1")

    def full(*_args, **_named):
        raise OSError("no space left")

    monkeypatch.setattr(program, "io", type("NoFile", (), {"open": staticmethod(full)}))
    with pytest.raises(OSError):
        program.neue_id()
    assert os.listdir(tmp_path) == []


class Clock:
    """Time that passes only while somebody waits."""

    def __init__(self):
        self.now = 1_000_000.0

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


@pytest.mark.parametrize("tries, given", [(3, True), (None, False)])
def test_a_file_of_the_last_number_that_somebody_holds_is_asked_for_again(
    tmp_path, monkeypatch, tries, given
):
    # taken for empty it would give the numbers of the other program out a second time: they run ahead of the clock
    other, program, clock = a_program(tmp_path, "one"), a_program(tmp_path, "two"), Clock()
    last, asked = other.new_ids(5000)[-1], []

    def held(*args, **named):
        asked.append(clock.now)
        if tries is None or len(asked) <= tries:
            raise PermissionError("somebody else holds it")
        return open(*args, **named)

    monkeypatch.setattr(program, "io", type("Held", (), {"open": staticmethod(held)}))
    monkeypatch.setattr(program, "time", clock)
    if given:
        assert program.neue_id() > last and len(asked) == tries + 1
    else:
        with pytest.raises(PermissionError):
            program.neue_id()
        assert program.PATIENCE <= asked[-1] - asked[0] <= program.PATIENCE + 1
    assert os.listdir(tmp_path) == [".last_number"], "no lock is left behind"


def test_all_that_belongs_to_the_channel_lies_beside_it_in_the_games_folder():
    # in the state folder of a checkout two programs from two checkouts would not see each other
    program = (
        a_program_as_it_is()
    )  # loaded now: which game it takes may have changed since `befehl` was loaded
    beside = os.path.dirname(program.BEFEHL)
    for path in (program.MERKER, program.NUMBER_LOCK, program.SENDE, program.LAUF):
        assert os.path.dirname(path) == beside


def a_program_as_it_is():
    spec = importlib.util.spec_from_file_location("program_as_it_is", befehl.__file__)
    program = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(program)
    return program
