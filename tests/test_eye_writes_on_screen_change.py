"""ai/eye/eye.lua: a view is written at every game tick and whenever the screen changes while the tick stands.

Measured in vanilla on 23.12.2026 with `shc pruefe`: after a saved game was loaded through the main menu, eye.json said
"tick 50, screen 41 (main menu)" while the game stood at tick 50 in the match - the eye wrote once when the tick jumped,
at that moment the screen field still said main menu, and nothing followed while the game was held. SamurAI's starter
acts only on a view of the match screen. Logic only: the game's memory is a stand-in."""

import json
from pathlib import Path

import pytest

lupa = pytest.importorskip("lupa")

EYE = Path(__file__).resolve().parent.parent / "ai" / "eye" / "eye.lua"
TICK, VIEW = 0x0117CADC, 0x01FE7D1C  # source: ai/eye/eye.lua TICK and VIEW (the same addresses)


globals_of = []  # the Lua globals of the eye under test: fail_swaps = how many swaps of the file fail next


@pytest.fixture
def eye(tmp_path, monkeypatch):
    """(tick function, memory, read): the eye loaded with a stand-in for the game's memory; it writes below tmp_path."""
    (tmp_path / "ucp" / "villagestudio").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    memory = {}
    globals_of.clear()
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = lambda address: memory.get(address, 0)
    core.readSmallInteger = lambda address: memory.get(address, 0)
    core.readByte = lambda address: memory.get(address, 0)
    core.readString = lambda address: ""
    lua.globals().core = core
    # a reader that has eye.json open: Windows then refuses both to remove the file and to rename the side file onto it
    lua.execute(
        "real_rename = os.rename; real_remove = os.remove; fail_swaps = 0; "
        "os.remove = function(a) if fail_swaps > 0 then return nil, 'in use' end; return real_remove(a) end; "
        "os.rename = function(a, b) if fail_swaps > 0 then fail_swaps = fail_swaps - 1; return nil, 'in use' end; "
        "return real_rename(a, b) end"
    )
    globals_of.append(lua.globals())
    module = lua.execute(EYE.read_text(encoding="utf-8"))

    def read():
        return json.loads(
            (tmp_path / "ucp" / "villagestudio" / "eye.json").read_text(encoding="utf-8")
        )

    return module.tick, memory, read


def test_the_eye_writes_again_when_the_screen_changes_while_the_tick_stands(eye):
    tick, memory, read = eye
    memory.update({TICK: 50, VIEW: 41})
    tick()
    assert (read()["tick"], read()["view"]) == (50, 41)
    memory[VIEW] = 14  # the loaded game shows its match screen; the game is held, the tick stands
    tick()
    assert (read()["tick"], read()["view"]) == (50, 14)


def test_the_eye_writes_nothing_while_neither_tick_nor_screen_changes(eye, tmp_path):
    tick, memory, read = eye
    memory.update({TICK: 7, VIEW: 14})
    tick()
    file = tmp_path / "ucp" / "villagestudio" / "eye.json"
    file.write_text("{}", encoding="utf-8")
    tick()
    assert read() == {}
    memory[TICK] = 8
    tick()
    assert read()["tick"] == 8


def test_a_view_whose_swap_failed_is_written_again_at_the_next_call(eye):
    # measured 23.12.2026: a reader had eye.json open, the swap failed, a side file was left - and the eye counted the
    # view as written, so a held game kept the old view for good
    tick, memory, read = eye
    memory.update({TICK: 50, VIEW: 41})
    tick()
    memory[VIEW] = 14
    globals_of[0].fail_swaps = 1
    tick()
    assert read()["view"] == 41  # the swap failed: the old view still stands
    tick()  # nothing changed in the game - but the view was never written
    assert (read()["tick"], read()["view"]) == (50, 14)
