"""tools/windows/start_check.py: the watcher can stop at a sign from the game's log and remembers what it said
(used by shc.start since 23.12.2026)."""

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32", reason="the start check uses Windows calls"
)


def load():
    path = Path(__file__).resolve().parent.parent / "tools" / "windows" / "start_check.py"
    spec = importlib.util.spec_from_file_location("start_check_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_sign_in_the_log_is_found_and_old_lines_do_not_count(tmp_path):
    check_module = load()
    log = tmp_path / "ucp3.log"
    log.write_text("old start: villagestudio aktiv\nQUITTUNG 7\n", encoding="utf-8")
    check = check_module.Check(str(tmp_path))
    check.until = "QUITTUNG 7"
    check.read_logs()
    assert not check.found and not check.active
    with log.open("a", encoding="utf-8") as f:
        f.write("INFO| [villagestudio]: villagestudio aktiv.\n")
    check.read_logs()
    assert check.active and not check.found
    assert check.lines == ["OK: villagestudio aktiv"]
    with log.open("a", encoding="utf-8") as f:
        f.write("INFO| [villagestudio]: QUITTUNG 7\n")
    check.read_logs()
    assert check.found


def test_an_error_line_is_counted_and_kept_for_the_caller(tmp_path):
    check_module = load()
    (tmp_path / "ucp3.log").write_text("", encoding="utf-8")
    check = check_module.Check(str(tmp_path))
    with (tmp_path / "ucp3.log").open("a", encoding="utf-8") as f:
        f.write("2026-12-23 ERR| [main]: something broke\n")
    check.read_logs()
    assert check.errors == 1 and "something broke" in check.lines[0]


def test_a_window_of_the_game_makes_the_check_read_the_logs(tmp_path, monkeypatch):
    # the log's growth alone wakes nothing (measured 23.12.2026); a window of the game is the sign to read it
    check_module = load()
    (tmp_path / "ucp3.log").write_text("", encoding="utf-8")
    check = check_module.Check(str(tmp_path))
    with (tmp_path / "ucp3.log").open("a", encoding="utf-8") as f:
        f.write("INFO| [villagestudio]: villagestudio aktiv.\n")
    check.pid = 4711
    monkeypatch.setattr(check_module.u32, "GetAncestor", lambda hwnd, flag: hwnd)
    monkeypatch.setattr(
        check_module.u32,
        "GetWindowTextW",
        lambda hwnd, buf, n: setattr(buf, "value", "Stronghold Crusader"),
    )

    def owner(hwnd, pid):
        pid._obj.value = 4711

    monkeypatch.setattr(check_module.u32, "GetWindowThreadProcessId", owner)
    assert not check.active and not check.window
    check.window_shown(1)
    assert check.active and check.window and check.errors == 0
