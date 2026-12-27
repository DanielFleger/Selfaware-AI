"""shc.py: start, the way to the main menu and beenden wait for the game's own signs, never for the clock (Daniel
23.12.2026, trial piece for cleaning the SHC commands). Logic only; the game, the start check and the channel are stand-ins.

Measured before in vanilla on 23.12.2026 (DD-Berichte/SAI/belege/2026-12-23_shc-befehle): the game's field for a screen
change reads -1 at rest and 0 while a change is under way."""

import contextlib
import inspect
import sys

import pytest

from selfaware.game.ucp import befehl, shc

REST, UNDER_WAY = shc.NO_CHANGE, 0


def looks(monkeypatch, rows):
    """lesen() hands out one (screen, change field) row per look; the state comes from that same look."""
    seen = []

    def lesen(stellen):
        row = rows[min(len(seen), len(rows) - 1)]
        seen.append(row)
        return {
            shc.ANSICHT: [row[0]],
            shc.SCREEN_CHANGE: [row[1]],
            shc.GAMEOVER: [0],
            shc.PAUSE: [1],
            shc.TICK: [0],
        }

    monkeypatch.setattr(shc, "lesen", lesen)
    monkeypatch.setattr(
        shc, "zustand", lambda: {"antwortet": True, "ansicht": seen[-1][0], "pause": 1, "text": "x"}
    )
    return seen


def test_a_change_under_way_is_waited_out_by_looking_again(monkeypatch):
    seen = looks(monkeypatch, [(20, UNDER_WAY), (20, UNDER_WAY), (41, REST)])
    assert shc.until_screen(41)["ansicht"] == 41
    assert len(seen) == 3


def test_no_change_under_way_and_the_wrong_screen_is_an_error_not_an_endless_look(monkeypatch):
    seen = looks(monkeypatch, [(20, REST)])
    with pytest.raises(shc.Fehler):
        shc.until_screen(41)
    assert len(seen) == 1


def test_the_wanted_screen_can_be_a_check(monkeypatch):
    looks(monkeypatch, [(14, UNDER_WAY), (30, REST)])
    assert shc.until_screen(lambda a: a != 14)["ansicht"] == 30


def test_these_commands_hold_no_clock():
    # calls and arguments, not words: the descriptions may say that something sleeps until a sign comes
    for function in (
        shc.start,
        shc.menue,
        shc.until_screen,
        shc.close_game,
        shc.start_process,
        shc.empty_command_file,
    ):
        source = inspect.getsource(function)
        for clock in ("time.", "sleep(", "timeout=", "warte=", "frist=", "warte_ansicht("):
            assert clock not in source, (function.__name__, clock)


def test_menue_pauses_and_changes_in_one_call_and_names_no_time(monkeypatch):
    sent = []
    states = iter(
        [
            {"antwortet": True, "ansicht": 14, "pause": 0, "text": "Partie laeuft"},
            {"antwortet": True, "ansicht": 41, "pause": 1, "text": "Hauptmenue"},
        ]
    )
    monkeypatch.setattr(shc, "zustand", lambda: next(states))
    monkeypatch.setattr(shc, "senden", lambda *a, **k: sent.append((a, k)) or [])
    monkeypatch.setattr(
        shc,
        "until_screen",
        lambda wanted, loading=False: {
            "antwortet": True,
            "ansicht": wanted,
            "pause": 0,
            "text": "Hauptmenue",
        },
    )
    assert "Hauptmenue" in shc.menue()
    assert sent[0] == (([{"pause": True}, {"menue": shc.HAUPTMENUE}],), {})
    assert sent[1] == (([{"pause": True}],), {})


class Watcher:
    """Stands in for start_check.Check. `shows`: does the game's own window appear; `bridge`: does its log name the bridge."""

    made = []

    def __init__(self, base):
        self.base, self.active, self.window, self.pid, self.lines = base, False, False, 4711, []
        self.asked, self.reads = [], 0
        Watcher.made.append(self)

    def run(self, until=None, window=False):
        self.asked.append((until, window))
        self.window = Watcher.shows
        self.lines.append("game process 4711 started" if Watcher.shows else Watcher.seen)

    def read_logs(self):
        self.reads += 1
        self.active = Watcher.bridge


class Channel:
    SPIEL = "C:/game"

    def __init__(self):
        self.put, self.steps = [], []

    @contextlib.contextmanager
    def alone(self):
        self.steps.append("nobody else")
        yield
        self.steps.append("everybody again")

    def put_down(self, commands):
        self.put.append(commands)
        self.steps.append("the order")
        return 99


def fresh_start(monkeypatch, shows=True, bridge=True, answers_after=0, seen="", alive=True):
    """A start from nothing. answers_after: how many state questions stay without an answer before the bridge answers."""
    Watcher.made, Watcher.shows, Watcher.bridge, Watcher.seen = [], shows, bridge, seen
    order, asked = [], []

    class Check:
        Check = Watcher

    def zustand():
        asked.append(1)
        if len(asked) > answers_after:
            return {"antwortet": True, "ansicht": 3, "text": "Ansicht 3"}
        return {"antwortet": False, "text": "Spiel antwortet nicht"}

    def game_process_id(check=None):
        return 4711 if (order and alive) else None

    monkeypatch.setattr(shc, "_start_check", lambda: Check)
    monkeypatch.setattr(shc, "_kanal", lambda: Channel())
    monkeypatch.setattr(shc, "game_process_id", game_process_id)
    monkeypatch.setattr(
        shc,
        "start_process",
        lambda: order.append("start, watchers so far: %d" % len(Watcher.made)),
    )
    monkeypatch.setattr(shc, "menue", lambda: order.append("menue"))
    monkeypatch.setattr(shc, "zustand", zustand)
    return order, asked


def test_start_watches_before_it_starts_and_sleeps_until_the_games_window_shows(monkeypatch):
    order, asked = fresh_start(monkeypatch)
    text = shc.start()
    assert order == ["start, watchers so far: 1", "menue"]
    assert Watcher.made[0].asked == [(None, True)]
    assert "Prozess 4711" in text


def test_start_asks_again_while_the_game_is_still_busy_loading(monkeypatch):
    order, asked = fresh_start(monkeypatch, answers_after=3)
    shc.start()
    assert Watcher.made[0].reads == 3 and order[-1] == "menue"


def test_start_says_what_was_seen_when_the_game_does_not_load(monkeypatch):
    order, asked = fresh_start(
        monkeypatch,
        shows=False,
        seen="WINDOW: process 4711 shows 'Stronghold Crusader.exe - Systemfehler'",
    )
    with pytest.raises(shc.Fehler, match="Systemfehler"):
        shc.start()
    assert order == ["start, watchers so far: 1"] and asked == []


def test_start_says_so_when_the_window_is_there_but_the_log_never_names_the_bridge(monkeypatch):
    order, asked = fresh_start(monkeypatch, bridge=False, answers_after=99)
    with pytest.raises(shc.Fehler, match="Bruecke nicht"):
        shc.start()
    assert len(asked) == 1 and "menue" not in order


def test_start_says_so_when_the_game_ends_while_it_is_asked(monkeypatch):
    order, asked = fresh_start(monkeypatch, answers_after=99, alive=False)
    with pytest.raises(shc.Fehler, match="wieder beendet"):
        shc.start()
    assert len(asked) == 1


def test_start_does_not_start_a_game_that_already_runs(monkeypatch):
    order = []
    monkeypatch.setattr(shc, "_start_check", lambda: None)
    monkeypatch.setattr(shc, "game_process_id", lambda check=None: 4711)
    monkeypatch.setattr(shc, "start_process", lambda: order.append("start"))
    monkeypatch.setattr(shc, "menue", lambda: order.append("menue"))
    monkeypatch.setattr(
        shc, "zustand", lambda: {"antwortet": True, "ansicht": shc.HAUPTMENUE, "text": "Hauptmenue"}
    )
    assert "Hauptmenue" in shc.start()
    assert order == []


class Kernel:
    def __init__(self):
        self.calls = []

    class _Call:
        def __init__(self, kernel, name):
            self.kernel, self.name, self.argtypes = kernel, name, None

        def __call__(self, *args):
            self.kernel.calls.append(self.name)
            return 0

    def __getattr__(self, name):
        call = Kernel._Call(self, name)
        self.__dict__[name] = call
        return call


def closing(monkeypatch, tmp_path, pid):
    import ctypes
    from ctypes import wintypes

    kernel, channel = Kernel(), Channel()
    channel.BEFEHL = str(tmp_path / "befehl.json")
    (tmp_path / "befehl.json").write_text('{"befehle": [{"peek": 1}]}', encoding="ascii")

    class Check:
        k32, INFINITE = kernel, 0xFFFFFFFF

        @staticmethod
        def game_process(base):
            return (pid, 77) if pid else (None, None)

    Check.ctypes, Check.wintypes = ctypes, wintypes
    monkeypatch.setattr(shc, "_start_check", lambda: Check)
    monkeypatch.setattr(shc, "_kanal", lambda: channel)
    return kernel, channel, tmp_path / "befehl.json"


@pytest.mark.skipif(sys.platform != "win32", reason="the wait for the process is a Windows call")
def test_beenden_sends_no_question_waits_for_the_process_and_empties_the_file_last(
    monkeypatch, tmp_path
):
    kernel, channel, file = closing(monkeypatch, tmp_path, 4711)
    text = shc.close_game()
    assert channel.put == [[{"beenden": True}]]
    assert kernel.calls == ["WaitForSingleObject", "GetExitCodeProcess", "CloseHandle"]
    assert file.read_text(encoding="ascii") == "{}"
    assert "Prozess 4711" in text and "geleert" in text


@pytest.mark.skipif(sys.platform != "win32", reason="the wait for the process is a Windows call")
def test_beenden_keeps_the_channel_until_the_game_is_gone(monkeypatch, tmp_path):
    kernel, channel, _ = closing(monkeypatch, tmp_path, 4711)
    kernel.WaitForSingleObject = lambda *_: channel.steps.append("the game is gone") or 0
    shc.close_game()
    assert channel.steps == ["nobody else", "the order", "the game is gone", "everybody again"]


def test_whoever_has_the_channel_alone_holds_the_lock_that_every_sender_waits_for(
    monkeypatch, tmp_path
):
    lock = tmp_path / "sende.lock"
    monkeypatch.setattr(befehl, "SENDE", str(lock))
    monkeypatch.setattr(befehl, "PARTNER", True)
    with befehl.alone():
        assert lock.exists()
    assert not lock.exists()
    monkeypatch.setattr(befehl, "PARTNER", False)
    with befehl.alone():  # nobody else sends: there is nothing to wait for
        assert not lock.exists()


def test_beenden_without_a_game_only_empties_the_file(monkeypatch, tmp_path):
    kernel, channel, file = closing(monkeypatch, tmp_path, None)
    assert "lief nicht" in shc.close_game()
    assert channel.put == [] and kernel.calls == []
    assert file.read_text(encoding="ascii") == "{}"


def test_the_channel_puts_down_only_questions_and_beenden_without_waiting(monkeypatch, tmp_path):
    import json

    monkeypatch.setattr(befehl, "BEFEHL", str(tmp_path / "befehl.json"))
    numbers = iter(range(100, 200))
    monkeypatch.setattr(befehl, "neue_id", lambda: next(numbers))
    last = befehl.put_down([{"peek": 5, "worte": 1}, {"beenden": True}])
    written = json.loads((tmp_path / "befehl.json").read_text(encoding="utf-8"))
    assert [c["id"] for c in written["befehle"]] == [100, 101] and written["id"] == last == 102
    with pytest.raises(RuntimeError, match="baue"):
        befehl.put_down([{"player": 2, "baue": {"mapper": 51}}])


def test_beenden_is_a_command_word():
    assert shc.BEFEHLE["beenden"] is shc.close_game
    assert "beenden" in shc.__doc__
