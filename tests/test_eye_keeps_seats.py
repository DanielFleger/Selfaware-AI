"""ai/eye/eye.lua keeps the seat SamurAI holds - the one thing the eye writes into the game (Daniel 24.12.2026: "ja im
auge").

Measured in vanilla on the laptop on 24.12.2026 (probe "one entry"): the human entry alone silences the built-in computer
player of a place; a save keeps the place's computer player but not the entry, so after a load the built-in player plays
again. The eye puts the entry back inside the game, for the seat her starter names in seats.txt - and only while that
starter holds the file. Logic only: the game's memory is a stand-in, the real eye.lua runs in lupa. That a held file
answers the eye as the stand-in does here is Windows' part: tests/test_run.py holds a real file, and the game probe of
24.12.2026 shows it in the game."""

import json
from pathlib import Path

import pytest

lupa = pytest.importorskip("lupa")

EYE = Path(__file__).resolve().parent.parent / "ai" / "eye" / "eye.lua"
TICK, VIEW = 0x0117CADC, 0x01FE7D1C  # source: ai/eye/eye.lua TICK and VIEW (the same addresses)
FULL_ID, CURRENT_AI = (
    0x0191DE10,
    0x0191DE7C,
)  # source: ai/eye/eye.lua FULL_ID and CURRENT_AI (the same addresses)
PLAYERS, PLAYER_SIZE, AI_TYPE = (
    0x0115BDF8,
    0x39F4,
    8960,
)  # source: ai/eye/eye.lua PLAYERS, PLAYER_SIZE and P.ai_type (the same numbers)
MAP_NAME = 0x01A22F9C  # source: ai/eye/eye.lua MAP_NAME (the same address)
SEED = 0x01A279C4  # source: ai/eye/eye.lua SEED (the same address)
TEAMS = 0x0117D548  # source: ai/eye/eye.lua TEAMS (the same address)
MATCH, MENU, LOBBY = (
    14,
    41,
    13,
)  # source: selfaware.game.ucp.shc IN_PARTIE and HAUPTMENUE; 13 stands for any other screen
RAT = 1  # source: measured 24.12.2026 - the Rat's place read currentAI 1 (SAI_2026-12-24_probe_ein-eintrag.txt)
SAMURAI = (
    16  # source: BEFEHLE.md section 3 - she sits on head 16, the abbot's (her aiType 17 less one)
)
GONE = -1  # source: measured 24.12.2026 - the human entry of a computer place, and of any place after a load
DENIED = 13  # source: errno.h EACCES, what the C library answers for a file another program holds (ai/eye/eye.lua DENIED)

# The eye asks Windows whether her starter holds the order: it tries to open the file for writing. Here the answer comes
# from the test, so that the same logic is tested on every system.
HOLDER = (
    """
local real = io.open
opened, held = 0, false
io.open = function(path, mode)
  if path:find("seats.txt", 1, true) then
    opened = opened + 1
    if held and mode == "r+" then return nil, path .. ": Permission denied", %d end
  end
  return real(path, mode)
end
"""
    % DENIED
)


@pytest.fixture
def eye(tmp_path, monkeypatch):
    """(tick, memory, read, writes, seats): the real eye with a stand-in for the game's memory. `writes` collects what
    it writes into the game. seats(text) puts her starter's order next to it, held by a running starter;
    seats(text, held=False) leaves an order nobody holds. seats.opened() says how often the eye went to the file."""
    folder = tmp_path / "ucp" / "villagestudio"
    folder.mkdir(parents=True)
    monkeypatch.chdir(tmp_path)
    memory, writes = {VIEW: MATCH, TICK: 100}, []
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    core = lua.eval("{}")
    core.readInteger = lambda address: memory.get(address, 0)
    core.readSmallInteger = lambda address: memory.get(address, 0)
    core.readByte = lambda address: memory.get(address, 0)
    core.readString = lambda address: ""

    def write(address, value):
        writes.append((address, value))
        memory[address] = value

    core.writeInteger = write
    lua.globals().core = core
    lua.execute(HOLDER)
    module = lua.execute(EYE.read_text(encoding="utf-8"))

    def read():
        return json.loads((folder / "eye.json").read_text(encoding="utf-8"))

    def seats(text, held=True):
        (folder / "seats.txt").write_text(text, encoding="ascii")
        lua.globals().held = held

    seats.opened = lambda: lua.globals().opened
    return module.tick, memory, read, writes, seats


def sit(memory, place, computer, entry=GONE, kind=None):
    """A place as the game holds it: which computer player the lobby put there, its human entry, and its AI type (one
    above the computer player, as measured; `kind` puts another number there)."""
    memory[CURRENT_AI + place * 4] = computer
    memory[FULL_ID + place * 4] = entry
    own = computer + 1 if computer else 0
    memory[PLAYERS + place * PLAYER_SIZE + AI_TYPE] = own if kind is None else kind


def test_without_an_order_the_eye_writes_nothing_into_the_game(eye):
    tick, memory, read, writes, seats = eye
    sit(memory, 2, SAMURAI)
    tick()
    assert writes == [] and memory[FULL_ID + 2 * 4] == GONE
    assert read()["seats_kept"] == 0


def test_an_order_nobody_holds_is_not_followed(eye):
    # her starter was closed or died and left the file: the built-in computer player must go on playing
    tick, memory, read, writes, seats = eye
    seats("*:%d" % SAMURAI, held=False)
    sit(memory, 2, SAMURAI)
    tick()
    assert writes == [] and memory[FULL_ID + 2 * 4] == GONE


def test_her_own_kind_of_place_gets_its_entry_back_wherever_it_sits(eye):
    tick, memory, read, writes, seats = eye
    seats("*:%d" % SAMURAI)
    sit(memory, 2, RAT)
    sit(memory, 5, SAMURAI)
    tick()
    assert writes == [(FULL_ID + 5 * 4, 1)]
    assert memory[FULL_ID + 2 * 4] == GONE  # the Rat is not hers: it plays on


def test_every_place_of_her_kind_is_kept(eye):
    # Daniel 24.12.2026: he and SamurAI against a team that "hat auch eine samurai" - her program plays each of them
    tick, memory, read, writes, seats = eye
    seats("*:%d" % SAMURAI)
    sit(memory, 3, SAMURAI)
    sit(memory, 4, RAT)
    sit(memory, 6, SAMURAI)
    tick()
    tick()
    assert (
        writes == [(FULL_ID + 3 * 4, 1), (FULL_ID + 6 * 4, 1)] and memory[FULL_ID + 4 * 4] == GONE
    )
    assert read()["seats_kept"] == 2


def test_an_order_for_every_place_and_every_kind_is_no_order(eye):
    # it would silence every computer player of the match
    tick, memory, read, writes, seats = eye
    seats("*:*")
    sit(memory, 3, SAMURAI)
    sit(memory, 4, RAT)
    tick()
    assert writes == []


def test_several_orders_in_one_file_are_each_followed(eye):
    tick, memory, read, writes, seats = eye
    seats("2:* 5:*")
    sit(memory, 2, RAT)
    sit(memory, 3, RAT)
    sit(memory, 5, SAMURAI)
    tick()
    assert writes == [(FULL_ID + 2 * 4, 1), (FULL_ID + 5 * 4, 1)]


def test_every_view_shows_the_team_of_each_place(eye):
    tick, memory, read, writes, seats = eye
    for place, team in ((1, 1), (2, 1), (3, 2), (4, 2)):
        memory[TEAMS + place * 4] = team
    tick()
    assert [p["team"] for p in read()["players"][:4]] == [1, 1, 2, 2]


def test_a_place_daniel_named_gets_its_entry_back_whoever_sits_there(eye):
    tick, memory, read, writes, seats = eye
    seats("2:*")
    sit(memory, 2, RAT)
    sit(memory, 3, RAT)
    sit(memory, 5, SAMURAI)
    tick()
    assert writes == [
        (FULL_ID + 2 * 4, 1)
    ]  # the other Rat and the place of her own kind are left alone


def test_a_seat_named_with_its_computer_player_is_kept_only_while_that_one_sits_there(eye):
    tick, memory, read, writes, seats = eye
    seats("2:%d" % RAT)
    sit(memory, 2, 5)
    tick()
    assert writes == []
    sit(memory, 2, RAT)
    tick()
    assert writes == [(FULL_ID + 2 * 4, 1)]


def test_a_place_that_is_hers_by_both_writes_gets_its_entry_back_and_keeps_its_ai_type(eye):
    # a save of a place she holds reads entry -1 and AI type 0 after a load (measured 24.12.2026, team probe 3, step 7)
    tick, memory, read, writes, seats = eye
    seats("*:%d" % SAMURAI)
    sit(memory, 2, SAMURAI, kind=0)
    tick()
    assert writes == [(FULL_ID + 2 * 4, 1)]
    assert memory[PLAYERS + 2 * PLAYER_SIZE + AI_TYPE] == 0
    assert read()["seats_kept"] == 1


@pytest.mark.parametrize(
    "order", [None, ("*:%d" % SAMURAI, False), ("3:*", True), ("*:%d" % RAT, True)]
)
def test_a_place_she_held_that_no_starter_keeps_gets_its_computer_player_back(eye, order):
    # else the castle stands there and nobody plays it: 9 buildings and not one more in 1000 ticks (the same probe);
    # with the AI type written back its computer player built again (step 8)
    tick, memory, read, writes, seats = eye
    if order:
        seats(*order)
    sit(memory, 2, SAMURAI, kind=0)
    tick()
    assert writes == [(PLAYERS + 2 * PLAYER_SIZE + AI_TYPE, SAMURAI + 1)]
    assert memory[FULL_ID + 2 * 4] == GONE and read()["seats_kept"] == 0


@pytest.mark.parametrize("order", ["*:%d" % SAMURAI, "2:*"])
def test_a_place_she_holds_is_left_as_it_is_while_her_starter_names_it(eye, order):
    tick, memory, read, writes, seats = eye
    seats(order)
    sit(memory, 2, SAMURAI, entry=1, kind=0)
    sit(memory, 4, RAT)
    tick()
    assert writes == []


@pytest.mark.parametrize(
    "order", [None, ("*:%d" % SAMURAI, False), ("3:*", True), ("*:%d" % RAT, True)]
)
def test_a_place_she_held_when_her_program_went_away_in_a_running_match_gets_its_computer_player_back(
    eye, order
):
    # the checker's finding R4 of 24.12.2026: her window closed in the middle of a match, and the castles she had
    # held stood there with nobody playing them - entry 1 and AI type 0, which no load had touched. Built on that
    # finding; in the game it is seen for a load only (team probes 3 and 6)
    tick, memory, read, writes, seats = eye
    if order:
        seats(*order)
    sit(memory, 2, SAMURAI, entry=1, kind=0)
    tick()
    assert writes == [(PLAYERS + 2 * PLAYER_SIZE + AI_TYPE, SAMURAI + 1), (FULL_ID + 2 * 4, GONE)]
    assert read()["seats_kept"] == 0
    tick()
    assert len(writes) == 2  # it reads as a computer player's place now: nothing more


def test_a_humans_place_is_never_given_to_a_computer_player(eye):
    # the human's own place reads entry 1 and AI type 0 too - but no computer player
    tick, memory, read, writes, seats = eye
    sit(memory, 1, 0, entry=1)
    sit(memory, 4, RAT)
    tick()
    assert writes == []


def test_of_two_places_she_held_the_named_one_is_kept_and_the_other_gets_its_computer_player_back(
    eye,
):
    tick, memory, read, writes, seats = eye
    seats("2:*")
    sit(memory, 2, SAMURAI, kind=0)
    sit(memory, 3, SAMURAI, kind=0)
    tick()
    assert sorted(writes) == sorted(
        [(FULL_ID + 2 * 4, 1), (PLAYERS + 3 * PLAYER_SIZE + AI_TYPE, SAMURAI + 1)]
    )


@pytest.mark.parametrize("named", ["2:*", "2:0", "*:0", "*:*"])
def test_a_place_without_a_computer_player_is_never_entered(eye, named):
    # the eye must not make a place take part that the game itself does not count
    tick, memory, read, writes, seats = eye
    seats(named)
    sit(memory, 2, 0)
    tick()
    assert writes == []


@pytest.mark.parametrize(
    "computer, kind",
    [(SAMURAI, 1), (SAMURAI, SAMURAI), (17, 18), (200, 201), (0, 1)],
)
def test_a_place_whose_fields_do_not_read_as_a_computer_players_place_is_never_written(
    eye, computer, kind
):
    # the three fields have to agree before anything is written: in a game these addresses do not fit, they will not
    tick, memory, read, writes, seats = eye
    seats("2:* *:%d" % computer)
    sit(memory, 2, computer, kind=kind)
    tick()
    assert writes == []


@pytest.mark.parametrize("entry", [1, 7])
def test_an_entry_that_is_there_is_not_touched(eye, entry):
    tick, memory, read, writes, seats = eye
    seats("*:%d" % SAMURAI)
    sit(memory, 2, SAMURAI, entry)
    tick()
    assert writes == [] and memory[FULL_ID + 2 * 4] == entry


def test_a_seat_that_is_kept_is_not_written_or_counted_again_while_another_computer_player_plays(
    eye,
):
    # the count tells her starter that a load took the seat away: it must rise only when the entry was really put back
    tick, memory, read, writes, seats = eye
    seats("*:%d" % SAMURAI)
    sit(memory, 2, SAMURAI, 1)
    sit(memory, 3, RAT)
    tick()
    memory[TICK] += 1
    tick()
    assert writes == [] and read()["seats_kept"] == 0


@pytest.mark.parametrize("screen", [MENU, LOBBY])
def test_outside_a_match_nothing_is_written(eye, screen):
    # in the lobby the same places are being set up for the next match
    tick, memory, read, writes, seats = eye
    seats("*:%d" % SAMURAI)
    sit(memory, 2, SAMURAI)
    memory[VIEW] = screen
    tick()
    assert writes == []


def test_the_entry_is_put_back_also_while_tick_and_screen_stand(eye):
    # a loaded game is held at its first tick: the eye writes no new view then, but the seat has to be kept
    tick, memory, read, writes, seats = eye
    seats("*:%d" % SAMURAI)
    sit(memory, 2, SAMURAI, 1)
    tick()
    sit(
        memory, 2, SAMURAI, GONE
    )  # a load took the entry away; tick and screen are the same as before
    tick()
    assert writes == [(FULL_ID + 2 * 4, 1)]


def test_while_every_computer_place_has_its_entry_the_eye_does_not_go_to_the_file(eye):
    # the game calls the eye in its own loop: no file is opened there without need
    tick, memory, read, writes, seats = eye
    seats("*:%d" % SAMURAI)
    sit(memory, 1, 0, 1)
    sit(memory, 2, SAMURAI, 1)
    for _ in range(3):
        tick()
    assert seats.opened() == 0


def test_every_view_shows_the_entry_and_the_computer_player_of_each_place_and_how_often_a_seat_was_kept(
    eye,
):
    tick, memory, read, writes, seats = eye
    seats("*:%d" % SAMURAI)
    sit(memory, 1, 0, 1)
    sit(memory, 2, SAMURAI)
    tick()
    places = {p["slot"]: (p["human_entry"], p["current_ai"]) for p in read()["players"]}
    assert places[1] == (1, 0) and places[2] == (
        1,
        SAMURAI,
    )  # the view is taken after the seat was kept
    assert read()["seats_kept"] == 1


def test_every_view_carries_the_mark_of_the_match(eye):
    # the game's random start value: set when a match starts, kept by a save (measured 24.12.2026)
    tick, memory, read, writes, seats = eye
    memory[SEED] = 1798114976
    tick()
    assert read()["seed"] == 1798114976


def test_a_seats_file_that_holds_nonsense_does_not_stop_the_eye(eye):
    tick, memory, read, writes, seats = eye
    seats("hello :: 99:x *: :3 12:%d" % SAMURAI)
    sit(memory, 2, SAMURAI)
    tick()
    assert writes == [] and read()["tick"] == 100


def test_a_map_name_with_a_letter_beyond_ascii_is_still_a_view_that_reads(eye):
    # the game holds one byte per letter; written as it is, such a byte made eye.json a file no reader could take
    tick, memory, read, writes, seats = eye
    for place, letter in enumerate("Dicht gedrängt".encode("cp1252") + b"\0"):
        memory[MAP_NAME + place] = letter
    tick()
    assert read()["map"] == "Dicht gedrängt"


def test_every_view_reports_match_end_and_league_telemetry_fields(eye):
    # OpenSHC MapAndTimeState.hpp & PlayerData.hpp verified addresses/offsets
    tick, memory, read, writes, seats = eye
    memory[0x0117D500] = 1  # gameOver
    memory[0x0117EF40 + 1 * 2] = 1  # player 1 alive
    memory[0x0117EF40 + 2 * 2] = 0  # player 2 defeated
    p1 = PLAYERS + 1 * PLAYER_SIZE
    p2 = PLAYERS + 2 * PLAYER_SIZE
    memory[p1 + 0x2210] = 0  # lord_killed_by
    memory[p1 + 0x2230] = 12  # troops_lost
    memory[p1 + 0x2234] = 45  # troops_killed
    memory[p1 + 0x2154] = 310  # last_month_tax
    memory[p2 + 0x2210] = 1  # killed by player 1
    memory[p2 + 0x2230] = 45
    memory[p2 + 0x2234] = 12
    memory[p2 + 0x2154] = 180
    tick()
    snap = read()
    assert snap["game_over"] == 1
    pl1, pl2 = snap["players"][0], snap["players"][1]
    assert (
        pl1["alive"],
        pl1["lord_killed_by"],
        pl1["troops_lost"],
        pl1["troops_killed"],
        pl1["last_month_tax"],
    ) == (1, 0, 12, 45, 310)
    assert (
        pl2["alive"],
        pl2["lord_killed_by"],
        pl2["troops_lost"],
        pl2["troops_killed"],
        pl2["last_month_tax"],
    ) == (0, 1, 45, 12, 180)
