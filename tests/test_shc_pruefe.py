"""shc pruefe (shc.health): one look at everything, without waiting and without changing anything (Daniel 23.12.2026: "ob die
ki richtig läd, ob das spiel richtig läd ob es an ist ob es hängt"). Logic only - the game folder, the windows, the
process, Windows' crash reports and the bridge are stand-ins. Its first version was tried in the real game on 23.12.2026
(DD-Berichte/SAI/belege/2026-12-23_shc-befehle, pruefe_probelauf.txt); the checker's findings of that day stand next to
it in pruefer_pruefe.md, and the cases marked R or Y below come from there."""

import json
import os
import sys

import pytest

from selfaware.game.ucp import shc

LOG = [
    "INFO| [main]: enabling extension: aiSwapper version: 1.3.0",
    "INFO| [main]: enabling extension: villagestudio version: 0.1.0",
    "INFO| [villagestudio]: villagestudio aktiv. AIV-Manager 0x1866AB0, Befehlsdatei 'ucp/villagestudio/befehl.json'.",
    "INFO| [main]: enabling extension: Selfaware-AI version: 0.2.0",
    "INFO| [aiSwapper]: Applied AI Options.",
]
MENU = {
    "antwortet": True,
    "ansicht": shc.HAUPTMENUE,
    "text": "Hauptmenue",
    "gameover": 0,
    "pause": 1,
    "tick": 0,
}
SILENT = {"antwortet": False, "text": "Spiel antwortet nicht (keine Antwort auf peek)"}
# what Windows wrote about a crashed program, in the wording of start_check.crash_text; the exception code is the one
# of a real report in this machine's log (read 23.12.2026)
CRASH = "exception c0000409 at Stronghold Crusader.exe+0033731f"


def match(tick, **more):
    """The bridge's answer in a match at this tick."""
    return dict(MENU, ansicht=shc.IN_PARTIE, text="Partie laeuft", tick=tick, **more)


def dated(lines):
    """The lines as UCP writes them, with date, time and uptime in front (format read in ucp3.log of 23.12.2026)."""
    return [
        "2026-12-23 18:25:12.%03d (   0.5s) [(main thread)   ] logging.cpp:102   %s" % (i, line)
        for i, line in enumerate(lines)
    ]


class Windows:
    """Stands in for tools/windows/start_check.py: what Windows shows and knows of the game, and the starter's lock."""

    LOGS = ("ucp3-error-log.log", "ucp3.log")

    def __init__(self, own=(("Stronghold Crusader", False),), other=(), locks=(), crashes=()):
        self.own, self.other, self.locks = list(own), list(other), set(locks)
        self.crashes = list(crashes)
        self.started = None  # when the game's process started; game() sets it
        self.crash_questions = []

    def game_windows(self, pid):
        return self.own, self.other

    def lock_held(self, name):
        return name in self.locks

    def process_started(self, pid):
        return self.started

    def crashes_since(self, base, since):
        self.crash_questions.append((base, since))
        return list(self.crashes)

    @staticmethod
    def is_error(line):  # the same rule as the real one; a test at the end holds the two together
        return "ERR|" in line or "FATL|" in line or "FATAL" in line


def game(
    monkeypatch,
    tmp_path,
    pid=4711,
    log=LOG,
    error_log=(),
    state=MENU,
    windows=None,
    eye=None,
    command="{}",
    bridge="x\n",
    started="before the files",
):
    """A game folder with its logs, the files next to the bridge, and the answers of process, windows and bridge.
    state: one answer of the bridge for every question, or a list with one answer per question, or None when the
    bridge must not be asked. started: the process began "before the files" were written, "after the files", or at a
    given moment. Returns the list that grows with every question to the bridge."""
    files = tmp_path / "ucp" / "villagestudio"
    files.mkdir(parents=True)
    if log is not None:  # None: the game folder holds no log at all
        (tmp_path / "ucp3.log").write_text("\n".join(log) + "\n", encoding="utf-8")
        (tmp_path / "ucp3-error-log.log").write_text(
            "".join(line + "\n" for line in error_log), encoding="utf-8"
        )
    (files / "logik.lua").write_text(bridge, encoding="utf-8")
    (files / "befehl.json").write_text(command, encoding="ascii")
    if eye is not None:
        (files / "eye.lua").write_text("return {}", encoding="utf-8")
        (files / "eye.json").write_text(json.dumps(eye), encoding="utf-8")
    windows = windows or Windows()
    written = (files / "befehl.json").stat().st_mtime
    apart = 1000  # far more than a test runs, so "before" and "after" can never be mixed up
    windows.started = {"before the files": written - apart, "after the files": written + apart}.get(
        started, started
    )
    asked = []

    def zustand():
        asked.append(1)
        if state is None:
            pytest.fail("the bridge is not asked in this state")
        if isinstance(state, dict):
            return state
        if len(asked) > len(state):
            pytest.fail("the bridge is asked more often than this test has answers for")
        return state[len(asked) - 1]

    monkeypatch.setattr(shc, "_start_check", lambda: windows)
    monkeypatch.setattr(shc, "game_folder", lambda: str(tmp_path))
    monkeypatch.setattr(shc, "game_process_id", lambda check=None: pid)
    monkeypatch.setattr(shc, "zustand", zustand)
    monkeypatch.setattr(shc, "instance_name", lambda: "test")
    monkeypatch.setattr(shc, "starter_lock_name", lambda: "SamurAI-test")
    monkeypatch.setattr(
        shc, "_kanal", lambda: type("Channel", (), {"BEFEHL": str(files / "befehl.json")})
    )
    monkeypatch.setattr(shc, "senden", lambda *a, **k: pytest.fail("pruefe sends nothing itself"))
    return asked


def rows(text):
    """{question: the whole line} of the answer."""
    lines = [line.split(None, 1) for line in text.splitlines()[1:]]
    return {rest[:16].strip(): "%s %s" % (verdict, rest) for verdict, rest in lines}


def verdicts(text):
    """{question: verdict} of the answer's lines."""
    return {question: line.split()[0] for question, line in rows(text).items()}


def failed(points=1):
    """The look must end as an error with this many points not in order; hands back the error for a closer look."""
    return pytest.raises(shc.Fehler, match="%d von 8" % points)


# ---------------------------------------------------------------- the whole answer


def test_all_is_well_at_the_main_menu_with_one_question_to_the_bridge(monkeypatch, tmp_path):
    windows = Windows()
    asked = game(monkeypatch, tmp_path, eye={"tick": 0, "view": 41}, windows=windows)
    answer = shc.health()
    assert answer.startswith("Instanz test: kein Fehler in 8 Punkten")
    v = verdicts(answer)
    assert (v["Ist es an"], v["Richtig geladen"], v["Bruecke"], v["Haengt es"], v["Charakter"]) == (
        "OK",
    ) * 5
    assert (v["Auge"], v["Starter"], v["Befehlsdatei"]) == ("--", "--", "OK")
    assert len(asked) == 1
    assert windows.crash_questions == []  # crash reports are read only for a game that is off


def test_the_command_word_exists_and_the_answer_names_what_was_looked_at(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, bridge="SingleplayerMapChoice_MapTable = 1\n")
    assert shc.BEFEHLE["pruefe"] is shc.health
    answer = shc.health()
    assert (
        "Prozess 4711" in answer and "2 Erweiterungen" not in answer and "3 Erweiterungen" in answer
    )
    assert "Burgenbau-Knoepfe: ja" in answer


def test_the_answer_names_the_instance_it_is_about(monkeypatch, tmp_path):
    # Y4: without SHC_INSTANZ the tool looks at team-liga while the starter plays vanilla - "the game is off" must
    # say which game
    game(monkeypatch, tmp_path, pid=None, state=None)
    assert shc.health().startswith("Instanz test, Spiel ist aus: ")


def test_a_game_that_is_off_is_no_error_and_a_past_start_is_no_verdict_about_now(
    monkeypatch, tmp_path
):
    game(monkeypatch, tmp_path, pid=None, state=None)
    answer = shc.health()
    assert "kein Fehler in 8 Punkten" in answer.splitlines()[0]
    v = verdicts(answer)
    assert set(v.values()) == {"--", "OK"} and [q for q, x in v.items() if x == "OK"] == [
        "Befehlsdatei"
    ]


# ---------------------------------------------------------------- is it on, does it hang


@pytest.mark.parametrize(
    "windows, words",
    [
        (Windows(own=[("Stronghold Crusader", True)]), "reagiert nicht"),
        (Windows(other=["Stronghold Crusader.exe - Systemfehler"]), "Systemfehler"),
        (Windows(own=[]), "noch kein Fenster"),
    ],
)
def test_a_window_that_is_not_in_order_is_an_error_and_the_bridge_is_not_asked(
    monkeypatch, tmp_path, windows, words
):
    game(monkeypatch, tmp_path, state=None, windows=windows)
    with pytest.raises(shc.Fehler, match=words) as error:
        shc.health()
    v = verdicts(str(error.value))
    assert (v["Ist es an"], v["Haengt es"], v["Bruecke"]) == ("FEHLER", "FEHLER", "--")


def test_a_reacting_window_with_a_silent_bridge_is_named_as_hanging(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, state=SILENT)
    with failed(2) as error:
        shc.health()
    v = verdicts(str(error.value))
    assert (v["Ist es an"], v["Bruecke"], v["Haengt es"]) == ("OK", "FEHLER", "FEHLER")


# ---------------------------------------------------------------- did it load right


@pytest.mark.parametrize(
    "line",
    [
        "2026-12-23 ERR| [main]: failed to load extension: x",
        # R6: UCP writes its worst level as FATL, never as FATAL (read in ucp.dll on 23.12.2026)
        "2026-12-23 FATL| [main]: failed to load extension: x",
    ],
)
def test_an_error_line_in_the_logs_is_named(monkeypatch, tmp_path, line):
    game(monkeypatch, tmp_path, log=LOG + [line])
    with pytest.raises(shc.Fehler, match="failed to load extension") as error:
        shc.health()
    assert verdicts(str(error.value))["Richtig geladen"] == "FEHLER"


def test_a_line_that_stands_in_both_logs_is_counted_once(monkeypatch, tmp_path):
    # UCP writes an error into ucp3.log and into ucp3-error-log.log; the answer counts what happened, not the files
    twice = "2026-12-23 ERR| [main]: failed to load extension: x"
    other = "2026-12-23 ERR| [main]: load order is missing"
    game(monkeypatch, tmp_path, log=LOG + [twice, other], error_log=[twice])
    with failed() as error:
        shc.health()
    assert "2 Fehlerzeilen" in rows(str(error.value))["Richtig geladen"]


def test_an_error_that_stands_only_in_the_error_log_counts_too(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, error_log=["2026-12-23 ERR| [main]: failed to load extension: x"])
    with failed() as error:
        shc.health()
    line = rows(str(error.value))["Richtig geladen"]
    assert line.startswith("FEHLER") and "1 Fehlerzeilen" in line and "ucp3-error-log.log" in line


def test_a_game_folder_without_a_log_is_not_called_loaded_right(monkeypatch, tmp_path):
    # without a log nothing says that the bridge is on either: that line is the error, this one does not apply
    game(monkeypatch, tmp_path, log=None, state=None)
    with failed() as error:
        shc.health()
    answer = rows(str(error.value))
    assert (
        answer["Richtig geladen"].startswith("--") and "kein ucp3.log" in answer["Richtig geladen"]
    )
    assert answer["Bruecke"].startswith("FEHLER")


def test_warning_lines_are_counted_and_shown_but_are_no_error(monkeypatch, tmp_path):
    # the line the bridge writes at every start with an emptied command file (in the start logs of the home PC and of
    # the laptop, 23.12.2026)
    warning = "WARN| [villagestudio]: logik: 'player' fehlt im Befehl."
    game(monkeypatch, tmp_path, log=LOG + [warning])
    line = rows(shc.health())["Richtig geladen"]
    assert line.startswith("OK") and "1 Warnzeilen" in line and "'player' fehlt" in line


def test_a_crash_report_of_windows_about_the_last_start_is_an_error_when_the_game_is_off(
    monkeypatch, tmp_path
):
    # R7: a start that ended in a crash left "kein Fehler" behind
    log = dated(LOG)
    stamp = shc.first_stamp("\n".join(log))
    a_moment_later = 5
    windows = Windows(crashes=[(stamp + a_moment_later, CRASH)])
    game(monkeypatch, tmp_path, pid=None, state=None, log=log, windows=windows)
    with failed() as error:
        shc.health()
    line = rows(str(error.value))["Richtig geladen"]
    assert line.startswith("FEHLER") and "Absturz" in line and CRASH in line
    # Windows was asked about this game folder, for reports since this start began to write its log
    assert windows.crash_questions == [(os.path.normcase(os.path.normpath(str(tmp_path))), stamp)]


def test_without_a_crash_report_the_line_about_the_last_start_says_so(monkeypatch, tmp_path):
    windows = Windows()
    game(monkeypatch, tmp_path, pid=None, state=None, log=dated(LOG), windows=windows)
    line = rows(shc.health())["Richtig geladen"]
    assert line.startswith("--") and "kein Absturzbericht von Windows seit diesem Start" in line
    assert len(windows.crash_questions) == 1


def test_for_a_running_game_windows_is_not_asked_for_crash_reports(monkeypatch, tmp_path):
    # a report since this start began could only be about this very process, and that one runs
    log = dated(LOG)
    began_to_write = shc.first_stamp("\n".join(log))
    a_minute = 60
    windows = Windows(crashes=[(began_to_write, CRASH)])
    game(monkeypatch, tmp_path, log=log, windows=windows, started=began_to_write - a_minute)
    assert verdicts(shc.health())["Richtig geladen"] == "OK"
    assert windows.crash_questions == []


def test_a_log_older_than_the_running_game_is_the_last_starts_and_is_not_judged(
    monkeypatch, tmp_path
):
    # Y3: right after a start the folder still holds the log of the start before. Its errors are not this game's.
    log = dated(
        LOG
        + [
            "ERR| [main]: failed to load extension: x",
            "WARN| [aiSwapper]: AI 'SamurAI' has no portrait",
        ]
    )
    began_to_write = shc.first_stamp("\n".join(log))
    a_minute = 60
    game(monkeypatch, tmp_path, log=log, state=None, started=began_to_write + a_minute)
    answer = shc.health()
    v = verdicts(answer)
    assert (v["Ist es an"], v["Richtig geladen"], v["Bruecke"], v["Haengt es"], v["Charakter"]) == (
        "OK",
        "--",
        "--",
        "--",
        "--",
    )
    assert "noch nicht geschrieben" in rows(answer)["Richtig geladen"]


def test_the_log_of_the_running_game_is_judged(monkeypatch, tmp_path):
    # the counterpart: the same log, but the process started before its first line - it is this game's own log
    log = dated(LOG + ["ERR| [main]: failed to load extension: x"])
    began_to_write = shc.first_stamp("\n".join(log))
    a_minute = 60
    game(monkeypatch, tmp_path, log=log, started=began_to_write - a_minute)
    with failed() as error:
        shc.health()
    assert verdicts(str(error.value))["Richtig geladen"] == "FEHLER"


# ---------------------------------------------------------------- the bridge


def test_a_bridge_that_is_not_active_is_not_asked(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, state=None, log=[line for line in LOG if "aktiv" not in line])
    with failed() as error:
        shc.health()
    v = verdicts(str(error.value))
    assert (v["Bruecke"], v["Haengt es"]) == ("FEHLER", "--")


@pytest.mark.parametrize("trouble", shc.BRIDGE_TROUBLE)
def test_a_failure_the_bridge_reports_itself_is_an_error_and_it_is_not_asked(
    monkeypatch, tmp_path, trouble
):
    # R6: the bridge reports its own failures as WARN lines, so "no ERR line" said OK about a broken bridge
    game(monkeypatch, tmp_path, state=None, log=LOG + ["WARN| [villagestudio]: %s x" % trouble])
    with failed() as error:
        shc.health()
    line = rows(str(error.value))["Bruecke"]
    assert line.startswith("FEHLER") and trouble in line


def test_a_failure_the_bridge_reported_at_the_last_start_is_an_error_when_the_game_is_off(
    monkeypatch, tmp_path
):
    trouble = shc.BRIDGE_TROUBLE[0]
    game(
        monkeypatch,
        tmp_path,
        pid=None,
        state=None,
        log=LOG + ["WARN| [villagestudio]: %s x" % trouble],
    )
    with failed() as error:
        shc.health()
    line = rows(str(error.value))["Bruecke"]
    assert line.startswith("FEHLER") and trouble in line and "Protokoll des letzten Starts" in line


def test_a_bridge_that_is_not_switched_on_is_named_as_that(monkeypatch, tmp_path):
    # the extension does not stand in the log at all - another fault than "switched on, but never active"
    log = [line for line in LOG if "villagestudio" not in line]
    game(monkeypatch, tmp_path, state=None, log=log)
    with failed() as error:
        shc.health()
    line = rows(str(error.value))["Bruecke"]
    assert line.startswith("FEHLER") and "nicht eingeschaltet" in line


def test_a_last_start_that_never_got_the_bridge_up_is_an_error_when_the_game_is_off(
    monkeypatch, tmp_path
):
    # R7: "Spiel ist aus - kein Fehler" although the last start never reported the bridge as active
    game(
        monkeypatch,
        tmp_path,
        pid=None,
        state=None,
        log=[line for line in LOG if "aktiv" not in line],
    )
    with failed() as error:
        shc.health()
    line = rows(str(error.value))["Bruecke"]
    assert line.startswith("FEHLER") and "nie aktiv gemeldet" in line


# ---------------------------------------------------------------- SamurAI's character and her starter


def test_the_character_is_judged_by_the_swappers_own_lines(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, log=LOG + ["WARN| [aiSwapper]: AI 'SamurAI' has no portrait"])
    with pytest.raises(shc.Fehler, match="has no portrait") as error:
        shc.health()
    assert verdicts(str(error.value))["Charakter"] == "FEHLER"


@pytest.mark.parametrize("pid, verdict", [(4711, "FEHLER"), (None, "--")])
def test_character_modules_without_the_swappers_options_line_did_not_load(
    monkeypatch, tmp_path, pid, verdict
):
    # Daniel's own question, "ob die ki richtig läd": both modules are on, but the swapper never set the AI options.
    # For a game that is off it is the last start's log and no verdict about now.
    log = [line for line in LOG if "Applied AI Options" not in line]
    game(monkeypatch, tmp_path, pid=pid, state=MENU if pid else None, log=log)
    if verdict == "FEHLER":
        with failed() as error:
            shc.health()
        line = rows(str(error.value))["Charakter"]
        assert line.startswith("FEHLER") and "Applied AI Options" in line
    else:
        assert verdicts(shc.health())["Charakter"] == "--"


def test_without_the_character_modules_the_line_does_not_apply(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, log=[line for line in LOG if "Selfaware-AI" not in line])
    assert verdicts(shc.health())["Charakter"] == "--"


def test_the_starters_lock_shows_that_it_runs(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, windows=Windows(locks=["SamurAI-test"]))
    assert verdicts(shc.health())["Starter"] == "OK"


# ---------------------------------------------------------------- the eye


@pytest.mark.parametrize(
    "before, after, eye, verdict",
    [
        # a held game: both answers show the same tick, and the eye stands there
        (50, 50, {"tick": 50, "view": shc.IN_PARTIE}, "OK"),
        # a running game: the eye wrote at one of the ticks between the two answers
        (50, 53, {"tick": 50, "view": shc.IN_PARTIE}, "OK"),
        (50, 53, {"tick": 51, "view": shc.IN_PARTIE}, "OK"),
        (50, 53, {"tick": 53, "view": shc.IN_PARTIE}, "OK"),
        # behind the game
        (50, 50, {"tick": 49, "view": shc.IN_PARTIE}, "FEHLER"),
        # R3: a dead eye, and the file of an earlier match that ran further (the checker's case: file tick 5000, game 3)
        (3, 3, {"tick": 5000, "view": shc.IN_PARTIE}, "FEHLER"),
        # the right tick, but another screen (measured 23.12.2026 after a load through the main menu)
        (50, 50, {"tick": 50, "view": shc.HAUPTMENUE}, "FEHLER"),
    ],
)
def test_in_a_match_the_eye_must_stand_between_two_answers_of_the_bridge_and_show_its_screen(
    monkeypatch, tmp_path, before, after, eye, verdict
):
    asked = game(monkeypatch, tmp_path, state=[match(before), match(after)], eye=eye)
    if verdict == "OK":
        assert verdicts(shc.health())["Auge"] == "OK"
    else:
        with failed() as error:
            shc.health()
        assert verdicts(str(error.value))["Auge"] == "FEHLER"
    assert len(asked) == 2


def test_the_eye_is_judged_in_the_editor_too(monkeypatch, tmp_path):
    editor = dict(MENU, ansicht=shc.EDITOR, text="Editor", tick=7)
    asked = game(monkeypatch, tmp_path, state=editor, eye={"tick": 7, "view": shc.EDITOR})
    assert verdicts(shc.health())["Auge"] == "OK" and len(asked) == 2


def test_an_eye_file_older_than_this_game_start_is_an_error(monkeypatch, tmp_path):
    # R3: nothing removes eye.json between two game starts - a file of the game run before proves nothing about this one
    game(
        monkeypatch,
        tmp_path,
        state=match(50),
        eye={"tick": 50, "view": shc.IN_PARTIE},
        started="after the files",
    )
    with failed() as error:
        shc.health()
    line = rows(str(error.value))["Auge"]
    assert line.startswith("FEHLER") and "aelter als dieser Spielstart" in line


def test_a_second_question_without_an_answer_is_an_error_of_the_eye_line(monkeypatch, tmp_path):
    game(
        monkeypatch,
        tmp_path,
        state=[match(50), SILENT],
        eye={"tick": 50, "view": shc.IN_PARTIE},
    )
    with failed() as error:
        shc.health()
    v = verdicts(str(error.value))
    assert (v["Bruecke"], v["Haengt es"], v["Auge"]) == ("OK", "OK", "FEHLER")


def test_a_screen_that_changes_between_the_two_questions_is_not_judged(monkeypatch, tmp_path):
    game(
        monkeypatch,
        tmp_path,
        state=[match(50), dict(MENU, tick=50)],
        eye={"tick": 50, "view": shc.IN_PARTIE},
    )
    answer = shc.health()
    line = rows(answer)["Auge"]
    assert line.startswith("--") and "noch einmal rufen" in line


def test_a_read_that_falls_into_the_eyes_swap_is_done_once_more(monkeypatch, tmp_path):
    game(
        monkeypatch,
        tmp_path,
        state=[match(50, pause=0), match(52, pause=0)],
        eye={"tick": 51, "view": shc.IN_PARTIE},
    )
    real, misses = shc.read_text, []

    def read_text(path):
        if path.endswith("eye.json") and not misses:
            misses.append(path)
            return ""  # the file is just being swapped in
        return real(path)

    monkeypatch.setattr(shc, "read_text", read_text)
    assert verdicts(shc.health())["Auge"] == "OK" and len(misses) == 1


def test_an_eye_file_that_stays_unreadable_is_an_error(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, state=match(50), eye={"tick": 50, "view": shc.IN_PARTIE})
    (tmp_path / "ucp" / "villagestudio" / "eye.json").write_text("{half a fi", encoding="utf-8")
    with pytest.raises(shc.Fehler, match="nicht lesbar"):
        shc.health()


def test_an_eye_the_bridge_could_not_load_is_an_error(monkeypatch, tmp_path):
    # R6: the bridge reports a failing eye.lua as a WARN line when it loads it, and never again
    game(
        monkeypatch,
        tmp_path,
        log=LOG + ["WARN| [villagestudio]: eye.lua: attempt to index a nil value"],
        eye={"tick": 0, "view": 41},
    )
    with failed() as error:
        shc.health()
    line = rows(str(error.value))["Auge"]
    assert line.startswith("FEHLER") and "nicht laden" in line


# ---------------------------------------------------------------- the command file


@pytest.mark.parametrize(
    "command, verdict",
    [
        (
            '{"befehle": [{"beenden": true, "id": 1}], "id": 2}',
            "FEHLER",
        ),  # a hand-started game would close itself
        ('{"befehle": [{"peek": 1, "worte": 1, "id": 1}], "id": 2}', "--"),
        ("not json", "FEHLER"),
    ],
)
def test_what_is_left_in_the_command_file_of_a_game_that_is_off(
    monkeypatch, tmp_path, command, verdict
):
    game(monkeypatch, tmp_path, pid=None, state=None, command=command)
    if verdict == "FEHLER":
        with failed() as error:
            shc.health()
        assert verdicts(str(error.value))["Befehlsdatei"] == "FEHLER"
    else:
        assert verdicts(shc.health())["Befehlsdatei"] == verdict


def test_beenden_in_the_command_file_is_an_error_while_the_game_runs_too(monkeypatch, tmp_path):
    # R7: with the game on, the line said OK about the very command that was about to close it
    game(monkeypatch, tmp_path, command='{"befehle": [{"beenden": true, "id": 1}], "id": 2}')
    with failed() as error:
        shc.health()
    line = rows(str(error.value))["Befehlsdatei"]
    assert line.startswith("FEHLER") and "beenden" in line


def test_the_command_file_is_judged_as_it_stood_before_this_look_asked_the_bridge(
    monkeypatch, tmp_path
):
    # Y1: the look's own question goes through the command channel, which writes it into that very file
    game(monkeypatch, tmp_path, command='{"befehle": [{"tempo": 90, "id": 1}], "id": 2}')
    file = tmp_path / "ucp" / "villagestudio" / "befehl.json"
    answer_of_the_bridge = shc.zustand

    def zustand():
        file.write_text(
            '{"befehle": [{"peek": 1, "worte": 1, "id": 3}], "id": 4}', encoding="ascii"
        )
        return answer_of_the_bridge()

    monkeypatch.setattr(shc, "zustand", zustand)
    line = rows(shc.health())["Befehlsdatei"]
    assert line.startswith("OK") and "tempo" in line and "peek" not in line


def test_pruefe_itself_writes_nothing_into_the_game_folder(monkeypatch, tmp_path):
    # its own code writes no file. Its questions to the bridge do go through the command channel and end up in
    # befehl.json (Y1) - the channel is a stand-in here, so this test cannot see that; the test above covers it.
    game(
        monkeypatch,
        tmp_path,
        state=match(0),
        eye={"tick": 0, "view": shc.IN_PARTIE},
        command='{"befehle": [{"peek": 1, "id": 1}], "id": 2}',
    )
    before = {
        p.relative_to(tmp_path).as_posix(): p.read_bytes()
        for p in tmp_path.rglob("*")
        if p.is_file()
    }
    shc.health()
    after = {
        p.relative_to(tmp_path).as_posix(): p.read_bytes()
        for p in tmp_path.rglob("*")
        if p.is_file()
    }
    assert after == before


# ---------------------------------------------------------------- the real start check


@pytest.mark.skipif(sys.platform != "win32", reason="Windows locks and windows")
def test_the_start_check_sees_a_held_lock_and_judges_lines_like_the_stand_in():
    import ctypes

    check = shc._start_check()
    name = "SamurAI-test-%d" % id(check)
    assert not check.lock_held(name)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = k32.CreateMutexW(None, False, name)
    try:
        assert check.lock_held(name)
    finally:
        k32.CloseHandle(handle)
    assert not check.lock_held(name)
    for line in ("2026 ERR| x", "2026 FATL| x", "FATAL y", "2026 WARN| x", "INFO| fine"):
        assert check.is_error(line) == Windows.is_error(line), line
    assert check.LOGS == Windows.LOGS
    own, other = check.game_windows(
        0
    )  # no process has the number 0: none of its windows, error boxes only if open
    assert own == [] and isinstance(other, list)
