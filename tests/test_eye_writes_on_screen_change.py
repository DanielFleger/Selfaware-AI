"""ai/eye/eye.lua: a view is written at every game tick and whenever the screen changes while the tick stands.

Measured in vanilla on 23.12.2026 with `shc pruefe`: after a saved game was loaded through the main menu, eye.json said
"tick 50, screen 41 (main menu)" while the game stood at tick 50 in the match - the eye wrote once when the tick jumped,
at that moment the screen field still said main menu, and nothing followed while the game was held. SamurAI's starter
acts only on a view of the match screen. Logic only: the game's memory is a stand-in."""

import json
from pathlib import Path

import game_memory
import pytest

lupa = pytest.importorskip("lupa")

EYE = Path(__file__).resolve().parent.parent / "ai" / "eye" / "eye.lua"
TICK, VIEW = 0x0117CADC, 0x01FE7D1C  # source: ai/eye/eye.lua TICK and VIEW (the same addresses)
GAME_OVER, PLAYER_ALIVE = 0x0117D500, 0x0117EF40  # source: ai/eye/eye.lua GAME_OVER & PLAYER_ALIVE
PLAYERS, PLAYER_SIZE, LORD_KILLED_BY = 0x0115BDF8, 0x39F4, 8720
MAP_NAME, SEED = (
    0x01A22F9C,
    0x01A279C4,
)  # source: ai/eye/eye.lua MAP_NAME and SEED (the same addresses)


def name_the_map(memory, name):
    """Put the map's name into the stand-in memory, byte by byte with a zero at its end, as the game holds it."""
    for place, letter in enumerate(name.encode("ascii") + b"\0"):
        memory[MAP_NAME + place] = letter


globals_of = []  # the Lua globals of the eye under test: fail_writes / fail_swaps fault injection

# io.open / os.rename hooks whose writes or atomic swaps fail as often as requested
FAILING = """
real = io.open; fail_writes = 0; opened = 0
real_rename = os.rename; real_remove = os.remove; fail_swaps = 0
io.open = function(path, mode)
  local file = real(path, mode)
  if not file or not path:find("eye.json", 1, true) then return file end
  opened = opened + 1
  local own = {}
  function own:setvbuf(...) return file:setvbuf(...) end
  function own:seek(...) return file:seek(...) end
  function own:read(...) return file:read(...) end
  function own:flush() return file:flush() end
  function own:close() return file:close() end
  function own:write(...)
    if fail_writes > 0 then fail_writes = fail_writes - 1; return nil, "no" end
    return file:write(...)
  end
  return own
end
os.remove = function(a)
  if fail_swaps > 0 and a:find("eye.json", 1, true) then return nil, "in use" end
  return real_remove(a)
end
os.rename = function(a, b)
  if fail_swaps > 0 and (a:find("eye.json", 1, true) or b:find("eye.json", 1, true)) then
    fail_swaps = fail_swaps - 1
    return nil, "in use"
  end
  return real_rename(a, b)
end
"""


@pytest.fixture
def eye(tmp_path, monkeypatch):
    """(tick function, memory, read): the eye loaded with a stand-in for the game's memory; it writes below tmp_path."""
    (tmp_path / "ucp" / "villagestudio").mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    memory = {}
    globals_of.clear()
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.globals().core = game_memory.core(lua, memory)
    lua.execute(FAILING)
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


def test_a_view_that_could_not_be_written_is_written_at_the_next_call(eye):
    # measured 23.12.2026: a view was lost and the eye counted it as written, so a held game kept the old view for good
    tick, memory, read = eye
    memory.update({TICK: 50, VIEW: 41})
    tick()
    memory[VIEW] = 14
    globals_of[0].fail_writes = 1
    tick()
    assert read()["view"] == 41  # the write failed: the old view still stands untouched
    tick()  # nothing changed in the game - but the view was never written
    assert (read()["tick"], read()["view"]) == (50, 14)


def test_the_file_stays_open_and_each_view_changes_a_name_in_the_folder(eye, tmp_path):
    # a file that stays open and is written over wakes nobody who watches the folder (measured 30.12.2026)
    tick, memory, read = eye
    folder = tmp_path / "ucp" / "villagestudio"
    names = []
    for at in (1, 2, 3):
        memory.update({TICK: at, VIEW: 14})
        tick()
        names.append(sorted(p.name for p in folder.iterdir()))
    assert globals_of[0].opened == 1
    assert names[0] != names[1] and names[1] != names[2]
    assert read()["tick"] == 3


def test_after_a_failed_write_the_next_match_at_the_same_tick_and_screen_is_written(eye):
    # the checker's R4 of 23.12.2026: match A held at tick 1, that view fails, then match B is held at tick 1 too - tick
    # and screen equal the view that was never written, and the file kept map A for good
    tick, memory, read = eye
    memory.update({TICK: 0, VIEW: 41})
    name_the_map(memory, "A")
    tick()
    memory.update({TICK: 1, VIEW: 14})
    globals_of[0].fail_writes = 1
    tick()
    assert (read()["tick"], read()["view"], read()["map"]) == (0, 41, "A")
    name_the_map(memory, "B")  # the next match stands at the same tick on the same screen
    tick()
    assert (read()["tick"], read()["view"], read()["map"]) == (1, 14, "B")


def test_after_a_failed_write_a_game_back_at_the_last_written_tick_and_screen_is_written_too(eye):
    # match A is written at tick 1; the way back to the menu is the view that fails; match B then stands at tick 1 on the
    # match screen - the very tick and screen of the last view that WAS written. The view before the failed one must not
    # count as "the last one" either, or the file keeps map A.
    tick, memory, read = eye
    memory.update({TICK: 1, VIEW: 14})
    name_the_map(memory, "A")
    tick()
    assert (read()["tick"], read()["view"], read()["map"]) == (1, 14, "A")
    memory[VIEW] = 41
    globals_of[0].fail_writes = 1
    tick()
    memory[VIEW] = 14
    name_the_map(memory, "B")
    tick()
    assert (read()["tick"], read()["view"], read()["map"]) == (1, 14, "B")


def test_a_write_that_keeps_failing_is_tried_again_at_every_call_and_ends_when_it_works(eye):
    # no view is counted as written until one really is (the checker's Y6)
    tick, memory, read = eye
    memory.update({TICK: 7, VIEW: 14})
    tick()
    memory[TICK] = 8
    globals_of[0].fail_writes = 3
    for left in (2, 1, 0):
        tick()
        assert globals_of[0].fail_writes == left and read()["tick"] == 7
    tick()
    assert read()["tick"] == 8


def test_the_eye_says_what_reading_costs_apart_from_the_whole(eye):
    tick, memory, read = eye
    for at in (1, 2):
        memory.update({TICK: at, VIEW: 14})
        tick()
    cost = read()["cost"]
    assert cost["n"] == 1 and 0 <= cost["read"] <= cost["sum"]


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


def test_a_shorter_view_leaves_nothing_of_the_longer_one(eye, tmp_path):
    tick, memory, read = eye
    memory.update({TICK: 1, VIEW: 14, SEED: 1})
    name_the_map(memory, "A map with quite a long name")
    tick()
    long = read()
    memory.update({TICK: 2, SEED: 2})
    name_the_map(memory, "B")
    tick()
    short = read()  # a rest of the longer view would make this no JSON at all
    assert (long["map"], short["map"]) == ("A map with quite a long name", "B")
    assert not (tmp_path / "ucp" / "villagestudio" / "eye.json.tmp").exists()
    assert not (tmp_path / "ucp" / "villagestudio" / "eye.json.prev").exists()


def test_every_view_has_its_own_number_at_its_beginning_and_at_its_end(eye, tmp_path):
    tick, memory, _read = eye
    for at in (1, 2, 3):
        memory.update({TICK: at, VIEW: 14})
        tick()
        text = (tmp_path / "ucp" / "villagestudio" / "eye.json").read_text(encoding="utf-8")
        assert text.startswith('{"write":%d,' % at)
        assert text.rstrip(" ").endswith('"written":%d}' % at)


def test_the_view_shows_what_stands_in_the_games_memory(eye):
    tick, memory, read = eye
    him = game_memory.PLAYERS + 3 * game_memory.PLAYER_SIZE
    # OpenSHC exclusive upper bounds: maxUnitCount=5 scans slots 1..4; maxBuildingsCount=4 scans 1..3
    memory.update({TICK: 9, VIEW: 14, game_memory.UNIT_COUNT: 5, game_memory.BUILDING_COUNT: 4})
    memory.update({him + 96: 7500, him + 1340: 12, him + 8960: 17, him + 8584: 3})
    goods = him + 1232
    memory.update({goods + 1 * 4: 11, goods + 15 * 4: 2000, goods + 24 * 4: 5})
    memory[game_memory.FULL_ID + 3 * 4] = -1
    memory[game_memory.CURRENT_AI + 3 * 4] = 16
    memory[game_memory.TEAMS + 3 * 4] = 2
    for nr, state, kind in (
        (1, 2, 70),
        (2, 2, 70),
        (3, 0, 70),
        (4, 1, 22),
    ):  # the third place is empty
        at = game_memory.UNITS + nr * game_memory.UNIT_SIZE
        memory.update({at + 0x8C: state, at + 0x8E: kind, at + 0x96: 3})
    for nr, state, kind in ((1, 1, 41), (2, 3, 41), (3, 1, 6)):  # the second building is destroyed
        at = game_memory.BUILDINGS + nr * game_memory.BUILDING_SIZE
        memory.update({at + 208: state, at + 210: kind, at + 214: 3})
    tick()
    seen = read()
    him = seen["players"][2]
    assert (him["slot"], him["popularity"], him["army"], him["ai_type"]) == (3, 7500, 12, 17)
    assert him["tax_level"] == 3 and len(him["goods"]) == 24
    assert (him["goods"][0], him["goods"][14], him["goods"][23]) == (11, 2000, 5)
    assert (him["human_entry"], him["current_ai"], him["team"]) == (-1, 16, 2)
    assert seen["units"] == {"3:70": 2, "3:22": 1}
    assert seen["buildings"] == {"3:41": 1, "3:6": 1}
    assert (seen["max_units"], seen["building_slots"], len(seen["players"])) == (5, 4, 8)


def test_the_eye_records_the_cost_of_each_view(eye):
    tick, memory, read = eye
    for at in (1, 2):
        memory.update({TICK: at, VIEW: 14})
        tick()
    cost = read()["cost"]
    assert cost["n"] == 1 and 0 <= cost["last"] <= cost["max"] <= cost["sum"]
