"""shc pruefe (shc.health): one look at everything, without waiting and without changing anything (Daniel 23.12.2026: "ob die
ki richtig läd, ob das spiel richtig läd ob es an ist ob es hängt"). Logic only - the game folder, the windows, the
process and the bridge are stand-ins. Tried in the real game on 23.12.2026: DD-Berichte/SAI/belege/2026-12-23_shc-befehle,
pruefe_probelauf.txt."""

import json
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


class Windows:
    """Stands in for tools/windows/start_check.py: what Windows shows of the game, and the starter's lock."""

    LOGS = ("ucp3-error-log.log", "ucp3.log")

    def __init__(self, own=(("Stronghold Crusader", False),), other=(), locks=()):
        self.own, self.other, self.locks = list(own), list(other), set(locks)

    def game_windows(self, pid):
        return self.own, self.other

    def lock_held(self, name):
        return name in self.locks

    @staticmethod
    def is_error(line):
        return "ERR|" in line or "FATAL" in line


def game(
    monkeypatch,
    tmp_path,
    pid=4711,
    log=LOG,
    state=MENU,
    windows=None,
    eye=None,
    command="{}",
    bridge="x\n",
):
    """A game folder with its log, the files next to the bridge, and the answers of process, windows and bridge."""
    files = tmp_path / "ucp" / "villagestudio"
    files.mkdir(parents=True)
    (tmp_path / "ucp3.log").write_text("\n".join(log) + "\n", encoding="utf-8")
    (tmp_path / "ucp3-error-log.log").write_text("", encoding="utf-8")
    (files / "logik.lua").write_text(bridge, encoding="utf-8")
    (files / "befehl.json").write_text(command, encoding="ascii")
    if eye is not None:
        (files / "eye.lua").write_text("return {}", encoding="utf-8")
        (files / "eye.json").write_text(json.dumps(eye), encoding="utf-8")
    asked = []

    def zustand():
        asked.append(1)
        if state is None:
            pytest.fail("the bridge is not asked in this state")
        return state

    monkeypatch.setattr(shc, "_start_check", lambda: windows or Windows())
    monkeypatch.setattr(shc, "game_folder", lambda: str(tmp_path))
    monkeypatch.setattr(shc, "game_process_id", lambda check=None: pid)
    monkeypatch.setattr(shc, "zustand", zustand)
    monkeypatch.setattr(shc, "starter_lock_name", lambda: "SamurAI-test")
    monkeypatch.setattr(
        shc, "_kanal", lambda: type("Channel", (), {"BEFEHL": str(files / "befehl.json")})
    )
    monkeypatch.setattr(shc, "senden", lambda *a, **k: pytest.fail("pruefe sends nothing itself"))
    return asked


def verdicts(text):
    """{question: verdict} of the answer's lines."""
    rows = [line.split(None, 1) for line in text.splitlines()[1:]]
    return {rest[:16].strip(): verdict for verdict, rest in rows}


def test_all_is_well_at_the_main_menu_with_one_question_to_the_bridge(monkeypatch, tmp_path):
    asked = game(monkeypatch, tmp_path, eye={"tick": 0, "view": 41})
    answer = shc.health()
    assert answer.startswith("kein Fehler in 8 Punkten")
    v = verdicts(answer)
    assert (v["Ist es an"], v["Richtig geladen"], v["Bruecke"], v["Haengt es"], v["Charakter"]) == (
        "OK",
    ) * 5
    assert (v["Auge"], v["Starter"], v["Befehlsdatei"]) == ("--", "--", "OK")
    assert len(asked) == 1


def test_the_command_word_exists_and_the_answer_names_what_was_looked_at(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, bridge="SingleplayerMapChoice_MapTable = 1\n")
    assert shc.BEFEHLE["pruefe"] is shc.health
    answer = shc.health()
    assert (
        "Prozess 4711" in answer and "2 Erweiterungen" not in answer and "3 Erweiterungen" in answer
    )
    assert "Burgenbau-Knoepfe: ja" in answer


@pytest.mark.parametrize(
    "eye, verdict",
    [
        ({"tick": 50, "view": shc.IN_PARTIE}, "OK"),  # at the game's tick
        (
            {"tick": 53, "view": shc.IN_PARTIE},
            "OK",
        ),  # past it: the eye wrote on while the answer came
        ({"tick": 49, "view": shc.IN_PARTIE}, "FEHLER"),  # behind the game
        (
            {"tick": 50, "view": shc.HAUPTMENUE},
            "FEHLER",
        ),  # the right tick, but another screen (measured 23.12.2026)
    ],
)
def test_in_a_match_the_eye_must_be_at_the_games_tick_and_screen(
    monkeypatch, tmp_path, eye, verdict
):
    match = dict(MENU, ansicht=shc.IN_PARTIE, text="Partie laeuft (angehalten)", tick=50)
    game(monkeypatch, tmp_path, state=match, eye=eye)
    if verdict == "OK":
        assert verdicts(shc.health())["Auge"] == "OK"
    else:
        with pytest.raises(shc.Fehler, match="1 von 8") as error:
            shc.health()
        assert verdicts(str(error.value))["Auge"] == "FEHLER"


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


def test_a_read_that_falls_into_the_eyes_swap_is_done_once_more(monkeypatch, tmp_path):
    match = dict(MENU, ansicht=shc.IN_PARTIE, text="Partie laeuft", pause=0, tick=50)
    game(monkeypatch, tmp_path, state=match, eye={"tick": 51, "view": shc.IN_PARTIE})
    real, misses = shc.read_text, []

    def read_text(path):
        if path.endswith("eye.json") and not misses:
            misses.append(path)
            return ""  # the file is just being swapped in
        return real(path)

    monkeypatch.setattr(shc, "read_text", read_text)
    assert verdicts(shc.health())["Auge"] == "OK" and len(misses) == 1


def test_an_eye_file_that_stays_unreadable_is_an_error(monkeypatch, tmp_path):
    match = dict(MENU, ansicht=shc.IN_PARTIE, text="Partie laeuft", pause=0, tick=50)
    game(monkeypatch, tmp_path, state=match, eye={"tick": 51, "view": shc.IN_PARTIE})
    (tmp_path / "ucp" / "villagestudio" / "eye.json").write_text("{half a fi", encoding="utf-8")
    with pytest.raises(shc.Fehler, match="nicht lesbar"):
        shc.health()


def test_an_error_line_in_the_logs_is_named(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, log=LOG + ["2026-12-23 ERR| [main]: failed to load extension: x"])
    with pytest.raises(shc.Fehler, match="failed to load extension") as error:
        shc.health()
    assert verdicts(str(error.value))["Richtig geladen"] == "FEHLER"


def test_a_bridge_that_is_not_active_is_not_asked(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, state=None, log=[line for line in LOG if "aktiv" not in line])
    with pytest.raises(shc.Fehler) as error:
        shc.health()
    v = verdicts(str(error.value))
    assert (v["Bruecke"], v["Haengt es"]) == ("FEHLER", "--")


def test_a_reacting_window_with_a_silent_bridge_is_named_as_hanging(monkeypatch, tmp_path):
    game(
        monkeypatch,
        tmp_path,
        state={"antwortet": False, "text": "Spiel antwortet nicht (keine Antwort auf peek)"},
    )
    with pytest.raises(shc.Fehler, match="2 von 8") as error:
        shc.health()
    v = verdicts(str(error.value))
    assert (v["Ist es an"], v["Bruecke"], v["Haengt es"]) == ("OK", "FEHLER", "FEHLER")


def test_the_character_is_judged_by_the_swappers_own_lines(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, log=LOG + ["WARN| [aiSwapper]: AI 'SamurAI' has no portrait"])
    with pytest.raises(shc.Fehler, match="has no portrait") as error:
        shc.health()
    assert verdicts(str(error.value))["Charakter"] == "FEHLER"


def test_without_the_character_modules_the_line_does_not_apply(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, log=[line for line in LOG if "Selfaware-AI" not in line])
    assert verdicts(shc.health())["Charakter"] == "--"


def test_the_starters_lock_shows_that_it_runs(monkeypatch, tmp_path):
    game(monkeypatch, tmp_path, windows=Windows(locks=["SamurAI-test"]))
    assert verdicts(shc.health())["Starter"] == "OK"


def test_a_game_that_is_off_is_no_error_and_a_past_start_is_no_verdict_about_now(
    monkeypatch, tmp_path
):
    game(monkeypatch, tmp_path, pid=None, state=None)
    answer = shc.health()
    assert answer.startswith("Spiel ist aus - kein Fehler")
    v = verdicts(answer)
    assert set(v.values()) == {"--", "OK"} and [q for q, x in v.items() if x == "OK"] == [
        "Befehlsdatei"
    ]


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
        with pytest.raises(shc.Fehler) as error:
            shc.health()
        assert verdicts(str(error.value))["Befehlsdatei"] == "FEHLER"
    else:
        assert verdicts(shc.health())["Befehlsdatei"] == verdict


def test_pruefe_changes_nothing_in_the_game_folder(monkeypatch, tmp_path):
    game(
        monkeypatch,
        tmp_path,
        eye={"tick": 0, "view": 41},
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


@pytest.mark.skipif(sys.platform != "win32", reason="Windows locks and windows")
def test_the_start_check_sees_a_held_lock_and_an_error_line():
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
    assert (
        check.is_error("2026 ERR| x")
        and check.is_error("FATAL y")
        and not check.is_error("INFO| fine")
    )
    own, other = check.game_windows(
        0
    )  # no process has the number 0: none of its windows, error boxes only if open
    assert own == [] and isinstance(other, list)
