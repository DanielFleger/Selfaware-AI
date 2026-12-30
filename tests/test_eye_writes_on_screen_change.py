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
GAME_OVER, PLAYER_ALIVE = 0x0117D500, 0x0117EF40  # source: ai/eye/eye.lua GAME_OVER & PLAYER_ALIVE
PLAYERS, PLAYER_SIZE, LORD_KILLED_BY = 0x0115BDF8, 0x39F4, 8720
MAP_NAME = 0x01A22F9C  # source: ai/eye/eye.lua MAP_NAME (the same address)


def name_the_map(memory, name):
    """Put the map's name into the stand-in memory, byte by byte with a zero at its end, as the game holds it."""
    for place, letter in enumerate(name.encode("ascii") + b"\0"):
        memory[MAP_NAME + place] = letter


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


def test_after_a_failed_swap_the_next_match_at_the_same_tick_and_screen_is_written(eye):
    # the checker's R4 of 23.12.2026, with the real eye.lua: match A held at tick 1, that swap fails, then match B is
    # held at tick 1 too - tick and screen equal the view that was never written, and the file kept map A for good
    tick, memory, read = eye
    memory.update({TICK: 0, VIEW: 41})
    name_the_map(memory, "A")
    tick()
    memory.update({TICK: 1, VIEW: 14})
    globals_of[0].fail_swaps = 1
    tick()
    assert (read()["tick"], read()["view"], read()["map"]) == (
        0,
        41,
        "A",
    )  # the view of match A was lost
    name_the_map(memory, "B")  # the next match stands at the same tick on the same screen
    tick()
    assert (read()["tick"], read()["view"], read()["map"]) == (1, 14, "B")


def test_after_a_failed_swap_a_game_back_at_the_last_written_tick_and_screen_is_written_too(eye):
    # match A is written at tick 1; the way back to the menu is the view whose swap fails; match B then stands at tick 1
    # on the match screen - the very tick and screen of the last view that WAS written. The view before the failed one
    # must not count as "the last one" either, or the file keeps map A.
    tick, memory, read = eye
    memory.update({TICK: 1, VIEW: 14})
    name_the_map(memory, "A")
    tick()
    assert (read()["tick"], read()["view"], read()["map"]) == (1, 14, "A")
    memory[VIEW] = 41
    globals_of[0].fail_swaps = 1
    tick()
    memory[VIEW] = 14
    name_the_map(memory, "B")
    tick()
    assert (read()["tick"], read()["view"], read()["map"]) == (1, 14, "B")


def test_a_swap_that_keeps_failing_is_tried_again_at_every_call_and_ends_when_it_works(eye):
    # a reader that keeps the file open: no view is counted as written until one really is (the checker's Y6)
    tick, memory, read = eye
    memory.update({TICK: 7, VIEW: 14})
    tick()
    memory[TICK] = 8
    globals_of[0].fail_swaps = 3
    for _ in range(3):
        tick()
        assert read()["tick"] == 7
    tick()
    assert read()["tick"] == 8 and globals_of[0].fail_swaps == 0


def test_the_eye_writes_immediately_when_game_over_flips_at_unchanged_tick_and_view(eye, tmp_path):
    # OpenSHC checkSkirmishGameDefeat.cpp:124 can set gameOver=1 and overwrite playerIsAlive[p] = won[p]
    # while tick and view stay unchanged; eye.lua must flush eye.json immediately and distinguish winning_team.
    tick, memory, read = eye
    memory.update(
        {
            TICK: 500,
            VIEW: 14,
            GAME_OVER: 0,
            PLAYER_ALIVE + 1 * 2: 1,
            PLAYER_ALIVE + 2 * 2: 1,
            PLAYER_ALIVE + 3 * 2: 1,
            PLAYERS
            + 2 * PLAYER_SIZE
            + LORD_KILLED_BY: 3,  # seat 2's lord fell, teammate seat 1 lives
        }
    )
    tick()
    snap0 = read()
    assert (snap0["tick"], snap0["view"], snap0["game_over"]) == (500, 14, 0)
    assert snap0["players"][0]["winning_team"] == 0
    assert snap0["players"][1]["winning_team"] == 0

    # Flip game_over 0 -> 1 at the EXACT same tick & view (team {1, 2} wins, seat 3 defeated)
    memory[GAME_OVER] = 1
    memory[PLAYER_ALIVE + 1 * 2] = 1
    memory[PLAYER_ALIVE + 2 * 2] = (
        1  # checkSkirmishGameDefeat sets won[2]=1 despite lord_killed_by=3
    )
    memory[PLAYER_ALIVE + 3 * 2] = 0
    tick()
    snap1 = read()
    assert (snap1["tick"], snap1["view"], snap1["game_over"]) == (500, 14, 1)
    assert snap1["players"][0]["alive"] == 1 and snap1["players"][0]["winning_team"] == 1
    assert (
        snap1["players"][1]["alive"] == 1
        and snap1["players"][1]["winning_team"] == 1
        and snap1["players"][1]["lord_killed_by"] == 3
    )
    assert snap1["players"][2]["alive"] == 0 and snap1["players"][2]["winning_team"] == 0

    # Subsequent call with unchanged tick, view, and game_over writes nothing
    file = tmp_path / "ucp" / "villagestudio" / "eye.json"
    file.write_text("{}", encoding="utf-8")
    tick()
    assert read() == {}
