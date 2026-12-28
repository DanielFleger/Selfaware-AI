"""The piece her hands put into a game's bridge (ai/hands/install.py): a walk that goes to the game as its own move command.

Text work only, without a game folder: the lines are the bridge's own (logik.lua, the order "angriff" with "lauf")."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def load(name, *parts):
    spec = importlib.util.spec_from_file_location(name, ROOT.joinpath(*parts))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


install = load("samurai_hands_install", "ai", "hands", "install.py")
hands = load("samurai_hands_for_install", "ai", "hands", "hands.py")

DIRECT = (
    '    if laufDirekt and type(a.lauf) == "table" and heimPlatz ~= nil and ich ~= heimPlatz then'
)
BRIDGE = "\r\n".join(
    [
        '    -- Kletterweg) bleibt abschaltbar vorhanden: {"laufDirekt": true}.',
        DIRECT,
        "      _setDest = _setDest or core.exposeCode(ADR_SETDEST, 5, 1)",
        "    end",
        "    ok2 = befehlAbsetzen(17, { gruppe, zielNr, zielUid, 0, 0 })",
        "",
    ]
)


def test_the_bridge_learns_the_walk_like_a_click_once_and_keeps_its_line_ends_and_its_indent():
    taught = install.taught(BRIDGE)
    lines = taught.split("\r\n")
    assert "\n" not in taught.replace("\r\n", "") and len(lines) == len(BRIDGE.split("\r\n")) + 1
    comment, direct = lines[1], lines[2]
    assert comment.startswith("    -- SamurAI (ai/hands/install.py)")
    # only a walk without the word goes the direct way: with it the bridge falls through to the game's commands 16 and 17
    assert direct == DIRECT.replace("if laufDirekt and ", "if laufDirekt and not a.wieKlick and ")
    assert DIRECT not in lines and lines[3:] == BRIDGE.split("\r\n")[2:]
    # a second time nothing changes
    assert install.taught(taught) is None


def test_her_hands_know_a_bridge_that_was_taught_and_send_the_word_it_was_taught():
    assert not hands.clicks(BRIDGE) and hands.clicks(install.taught(BRIDGE))
    assert install.MARK == "a.%s" % hands.AS_A_CLICK


@pytest.mark.parametrize("text", ["", BRIDGE + DIRECT + "\r\n"])
def test_another_bridge_than_the_one_it_was_written_for_is_not_touched(text):
    with pytest.raises(ValueError, match="direct walk"):
        install.taught(text)


def test_a_bridge_with_unix_line_ends_keeps_them():
    taught = install.taught(BRIDGE.replace("\r\n", "\n"))
    assert "\r" not in taught and taught.count("not a.wieKlick") == 1


def bridge_file(tmp_path, text=BRIDGE):
    path = tmp_path / "logik.lua"
    path.write_bytes(text.encode("utf-8"))
    return path


def test_it_teaches_the_file_keeps_the_bridge_as_it_was_beside_it_and_does_nothing_a_second_time(
    tmp_path,
):
    path = bridge_file(tmp_path)
    before = tmp_path / ("logik.lua" + install.BEFORE)
    code, line = install.install(str(path), lambda: False)
    assert code == 0 and "was taught" in line and str(before) in line
    assert path.read_bytes().decode("utf-8") == install.taught(
        BRIDGE
    ) and before.read_bytes() == BRIDGE.encode("utf-8")
    # a second time: nothing is written, and what lies beside it is still the bridge of before the first time
    taught = path.read_bytes()
    assert install.install(str(path), lambda: False) == (
        0,
        "the bridge knows the walk like a click already: %s" % path,
    )
    assert path.read_bytes() == taught and before.read_bytes() == BRIDGE.encode("utf-8")


def test_while_the_game_of_that_folder_runs_nothing_is_written(tmp_path):
    # the game reads its bridge at its start: her starter would take the file for what the running game knows
    path = bridge_file(tmp_path)
    code, line = install.install(str(path), lambda: True)
    assert code == 1 and "close the game first" in line
    assert path.read_bytes() == BRIDGE.encode("utf-8") and list(tmp_path.iterdir()) == [path]
    # a bridge that knows it already is no trouble while the game runs
    path.write_bytes(install.taught(BRIDGE).encode("utf-8"))
    assert install.install(str(path), lambda: True)[0] == 0


def test_another_bridge_is_refused_with_a_line_and_not_with_a_traceback(tmp_path):
    path = bridge_file(tmp_path, "-- another bridge\r\n")
    code, line = install.install(str(path), lambda: False)
    assert code == 1 and "another bridge" in line and str(path) in line
    assert list(tmp_path.iterdir()) == [path]
