"""shc.py and the save helper: the commands wait for the game's own signs, never for the clock (Daniel 23.12.2026: "Ja, alle
bereinigen"). Logic only - the game, the channel and the files are stand-ins.

The signs were measured in vanilla on 23.12.2026 (DD-Berichte/SAI/belege/2026-12-23_shc-befehle, messung_zeichen_*.txt):
a screen change shows in the game's change field; the lobby notes the entry whose map it has read; while it saves or
loads, the game shows its progress box (shc.MODAL_BUSY) and is back at "no dialog" when it is done. While any dialog is
open the game counts no ticks (game code 0x0046BD20)."""

import ast
import inspect
import os
import sys
from pathlib import Path

import pytest
from test_time_values_only_sink import bare_values

from selfaware.game.ucp import laden as LD
from selfaware.game.ucp import shc, speichern

REPO = Path(__file__).resolve().parent.parent
NO_PLACE = shc.NO_CHANGE  # the game's -1 read without sign: a shield that is not used
SAVE_DIALOG, QUESTION, LOAD_DIALOG = shc.MODAL_SAVE, shc.MODAL_QUESTION, shc.MODAL_LOAD


def state(**changes):
    z = {"antwortet": True, "ansicht": shc.IN_PARTIE, "text": "Partie laeuft (angehalten)"}
    z.update(gameover=0, pause=1, tick=1)
    z.update(changes)
    return z


def answer(screen, change=shc.NO_CHANGE, pause=1, tick=1):
    return {
        shc.ANSICHT: [screen],
        shc.SCREEN_CHANGE: [change],
        shc.GAMEOVER: [0],
        shc.PAUSE: [pause],
        shc.TICK: [tick],
    }


def first_keys(commands):
    return [next(iter(c)) for c in commands]


def peek_line(address, value):
    return "[villagestudio]: PEEK 0x%08X: %08X" % (address, value)


# ---------------------------------------------------------------- the channel and the looks


class Channel:
    def __init__(self):
        self.calls, self.number = [], 0

    def new_ids(self, count):
        self.number += count
        return list(range(self.number - count + 1, self.number + 1))

    def sende(self, packet, *args, **kwargs):
        self.calls.append((args, kwargs))
        return []


def test_senden_names_no_time_and_hands_a_callers_own_value_on(monkeypatch):
    channel = Channel()
    monkeypatch.setattr(shc, "_kanal", lambda: channel)
    own = object()
    shc.senden([{"pause": True}])
    shc.senden([{"pause": True}], own, bis="x")
    assert [(own_time, more["bis"]) for own_time, more in channel.calls] == [
        ((), None),
        ((own,), "x"),
    ]


def test_a_silent_game_is_asked_again_while_its_process_runs(monkeypatch, capsys):
    answers = iter([shc.Fehler("keine Antwort"), shc.Fehler("keine Antwort"), {shc.MODAL: [0]}])

    def lesen(places):
        a = next(answers)
        if isinstance(a, Exception):
            raise a
        return a

    monkeypatch.setattr(shc, "lesen", lesen)
    monkeypatch.setattr(shc, "game_process_id", lambda: 4711)
    assert shc.ask([(shc.MODAL, 1)]) == {shc.MODAL: [0]}
    assert capsys.readouterr().out.count("antwortet gerade nicht") == 2


def test_a_silent_game_whose_process_is_gone_is_an_error(monkeypatch):
    def lesen(places):
        raise shc.Fehler("keine Antwort")

    monkeypatch.setattr(shc, "lesen", lesen)
    monkeypatch.setattr(shc, "game_process_id", lambda: None)
    with pytest.raises(shc.Fehler, match="beendet"):
        shc.ask([(shc.MODAL, 1)])


def test_the_screen_wait_gives_the_state_of_its_own_look_and_asks_a_silent_game_again(monkeypatch):
    asked = []
    monkeypatch.setattr(shc, "ask", lambda places: asked.append(places) or answer(shc.IN_PARTIE))
    monkeypatch.setattr(shc, "lesen", lambda places: pytest.fail("the screen wait asks with ask"))
    monkeypatch.setattr(shc, "zustand", lambda: pytest.fail("no second look"))
    z = shc.until_screen(shc.IN_PARTIE)
    assert (z["ansicht"], z["pause"], z["tick"], len(asked)) == (shc.IN_PARTIE, 1, 1, 1)


def test_the_screen_wait_names_every_look_in_its_error(monkeypatch):
    rows = iter([answer(shc.LOBBY, change=10000), answer(shc.LOBBY)])
    monkeypatch.setattr(shc, "lesen", lambda places: next(rows))
    with pytest.raises(shc.Fehler, match="20/change, 20/-"):
        shc.until_screen(shc.IN_PARTIE)


def test_the_state_names_the_dialog_on_screen(monkeypatch):
    with_dialog = {**answer(shc.IN_PARTIE, pause=0), shc.MODAL: [SAVE_DIALOG]}
    monkeypatch.setattr(shc, "lesen", lambda places: with_dialog)
    assert shc.zustand()["dialog"] == SAVE_DIALOG
    assert shc.state_of(answer(shc.IN_PARTIE))["dialog"] == 0


def test_a_game_running_towards_its_tick_pause_is_looked_at_again(monkeypatch):
    later = iter([state(pause=0, tick=0), state(pause=1, tick=1)])
    monkeypatch.setattr(shc, "zustand", lambda: next(later))
    assert shc.held(state(pause=0, tick=0))["tick"] == 1


@pytest.mark.parametrize(
    "wrong",
    [
        state(pause=0, tick=2),
        state(pause=1, tick=44),
        state(ansicht=shc.LOBBY),
        state(pause=0, tick=0, dialog=SAVE_DIALOG),  # a dialog is open: the game counts no ticks
        state(pause=0, tick=0, gameover=1),
        {"antwortet": False, "text": "Spiel antwortet nicht"},
    ],
)
def test_a_game_that_does_not_stand_at_its_first_tick_is_an_error_without_another_look(
    monkeypatch, wrong
):
    monkeypatch.setattr(shc, "zustand", lambda: pytest.fail("nothing more to look at"))
    with pytest.raises(shc.Fehler):
        shc.held(wrong)


# ---------------------------------------------------------------- lobby


def lobby_answer(row=2, read=2, number=12):
    return {
        shc.KARTEN_INDEX + 4 * 2: [number],
        shc.SPIELART: [1],
        shc.VORTEIL: [3],
        shc.MAP_SCROLL: [0],
        shc.MAP_ROW: [row],
        shc.MAP_READ: [read],
        shc.SCHILDER: [10, 10, 20, 20] + [NO_PLACE] * 12,
    }


def lobby_game(monkeypatch, first, later=()):
    """first: what the call with the map clicks answers; later: what further looks at the lobby's map mark answer."""
    sent, looked = [], []
    later = iter(later)

    def senden(commands, warte=None, bis=None):
        assert warte is None
        sent.append(commands)
        return []

    def lesen(places):
        looked.append(places)
        return next(later)

    monkeypatch.setattr(shc, "zustand", lambda: {"antwortet": True, "ansicht": shc.HAUPTMENUE})
    monkeypatch.setattr(shc, "until_screen", lambda wanted: {"ansicht": wanted})
    monkeypatch.setattr(shc, "lobby_ready", lambda: sent.append([{"ready": 1}]))
    monkeypatch.setattr(shc, "kartenliste", lambda neu=False: (["A", "B", "C"], [0, 11, 12]))
    monkeypatch.setattr(shc, "senden", senden)
    monkeypatch.setattr(shc, "lesen_nach", lambda commands, warte=None: dict(first))
    monkeypatch.setattr(shc, "lesen", lesen)
    monkeypatch.setattr(
        shc,
        "lobby",
        lambda: {"belegung": {1: 0, 2: 1}, "schilder": {}, "rand": (0, 0), "teams": [0] * 9},
    )
    return sent, looked


def test_aufstellen_takes_the_shields_from_the_same_call_when_the_lobby_has_read_the_map(
    monkeypatch,
):
    sent, looked = lobby_game(monkeypatch, lobby_answer())
    assert "Karte 'C'" in shc.aufstellen("C", "1")
    assert looked == [] and sent[:2] == [[{"kreuzzug": 2}], [{"ready": 1}]]


def test_the_lobby_is_asked_until_it_takes_clicks(monkeypatch):
    fades = iter(
        [0xFFFFFFFD, 0xFFFFFFFD, 0]
    )  # -3 while it fades in: the game drops what is pressed
    monkeypatch.setattr(shc, "lesen", lambda places: {shc.LOBBY_FADES: [next(fades)]})
    shc.lobby_ready()
    assert next(fades, None) is None


def test_a_lobby_that_is_being_left_is_an_error(monkeypatch):
    monkeypatch.setattr(shc, "lesen", lambda places: {shc.LOBBY_FADES: [1]})
    with pytest.raises(shc.Fehler, match="verlassen"):
        shc.lobby_ready()


def test_aufstellen_looks_again_until_the_lobby_has_read_the_chosen_map(monkeypatch):
    chosen = {shc.MAP_SCROLL: [0], shc.MAP_ROW: [2]}
    not_yet = {**chosen, shc.MAP_READ: [0], shc.SCHILDER: [NO_PLACE] * 16}
    read = {**chosen, shc.MAP_READ: [2], shc.SCHILDER: lobby_answer()[shc.SCHILDER]}
    _, looked = lobby_game(monkeypatch, lobby_answer(read=0), later=[not_yet, read])
    assert "Karte 'C'" in shc.aufstellen("C", "1")
    assert len(looked) == 2


def test_aufstellen_stops_looking_when_the_map_choice_was_changed_meanwhile(monkeypatch):
    other = {
        shc.MAP_SCROLL: [0],
        shc.MAP_ROW: [1],
        shc.MAP_READ: [1],
        shc.SCHILDER: [NO_PLACE] * 16,
    }
    _, looked = lobby_game(monkeypatch, lobby_answer(read=0), later=[other])
    with pytest.raises(shc.Fehler, match="inzwischen geaendert"):
        shc.aufstellen("C", "1")
    assert len(looked) == 1


def test_aufstellen_says_so_when_the_lobby_did_not_take_the_map_choice(monkeypatch):
    lobby_game(monkeypatch, lobby_answer(row=0, read=0))
    with pytest.raises(shc.Fehler, match="nicht gewaehlt"):
        shc.aufstellen("C", "1")


def test_aufstellen_says_so_when_the_lobby_does_not_answer_a_look(monkeypatch):
    incomplete = lobby_answer()
    del incomplete[shc.MAP_READ]
    lobby_game(monkeypatch, incomplete)
    with pytest.raises(shc.Fehler, match="keine Antwort auf peek"):
        shc.aufstellen("C", "1")


def test_aufstellen_reads_the_list_afresh_once_when_the_entry_holds_another_map_and_then_gives_up(
    monkeypatch,
):
    lobby_game(monkeypatch, lobby_answer(number=99))
    asked = []
    monkeypatch.setattr(
        shc, "kartenliste", lambda neu=False: asked.append(neu) or (["A", "B", "C"], [0, 11, 12])
    )
    with pytest.raises(shc.Fehler, match="Kartenliste passt nicht"):
        shc.aufstellen("C", "1")
    assert asked == [False, True, False]


def test_aufstellen_reads_the_map_list_afresh_when_the_remembered_one_does_not_know_the_map(
    monkeypatch,
):
    lobby_game(monkeypatch, lobby_answer())
    asked = []

    def kartenliste(neu=False):
        asked.append(neu)
        return (["A", "B", "C"], [0, 11, 12]) if neu else (["Oasis", "Valley"], [0, 5])

    monkeypatch.setattr(shc, "kartenliste", kartenliste)
    assert "Karte 'C'" in shc.aufstellen("C", "1")
    assert asked == [False, True]


def test_karten_lists_only_with_the_lobby_open(monkeypatch):
    read = []
    monkeypatch.setattr(
        shc, "kartenliste", lambda neu=False: read.append(neu) or (["Green Haven", "B"], [0, 1])
    )
    monkeypatch.setattr(
        shc, "zustand", lambda: {"antwortet": True, "ansicht": shc.MAP_CHOICE, "text": "x"}
    )
    with pytest.raises(shc.Fehler, match="offener Lobby"):
        shc.karten()
    assert read == []
    monkeypatch.setattr(
        shc, "zustand", lambda: {"antwortet": True, "ansicht": shc.LOBBY, "text": "x"}
    )
    assert "0 Green Haven" in shc.karten("green") and read == [True]


# ---------------------------------------------------------------- start


def test_starten_arms_the_tick_pause_before_the_button_and_leaves_none_armed(monkeypatch):
    sent, waited = [], []
    used = ["STARTSPERRE: Start per menue mit Daniels Freigabe (jetzt verbraucht)"]
    monkeypatch.setattr(shc, "senden", lambda c, warte=None, bis=None: sent.append(c) or used)
    monkeypatch.setattr(shc, "until_screen", lambda wanted: waited.append(wanted) or state())
    assert "haelt bei Takt 1" in shc.starten()
    assert first_keys(sent[0]) == ["tickpause", "knopf"]
    assert waited == [shc.IN_PARTIE]
    assert sent[-1] == [{"tickpause": "aus"}]


def test_starten_leaves_no_tick_pause_armed_when_the_game_does_not_stand(monkeypatch):
    sent = []
    monkeypatch.setattr(shc, "senden", lambda c, warte=None, bis=None: sent.append(c) or [])
    monkeypatch.setattr(shc, "until_screen", lambda wanted: state(pause=0, tick=9))
    with pytest.raises(shc.Fehler, match="nicht bei Takt"):
        shc.starten()
    assert sent[-1] == [{"tickpause": "aus"}]


def test_starten_stops_at_the_start_lock_without_waiting(monkeypatch):
    refused = ["STARTSPERRE: kein Gefecht ohne Daniels Aufstellung"]
    monkeypatch.setattr(shc, "senden", lambda c, warte=None, bis=None: refused)
    monkeypatch.setattr(
        shc, "until_screen", lambda *a, **k: pytest.fail("a refused start is not waited for")
    )
    with pytest.raises(shc.Fehler, match="Startsperre"):
        shc.starten()


# ---------------------------------------------------------------- load


def load_game(monkeypatch, tmp_path, count=2, opened=None, after_button=None, states=(), line=True):
    """The game while a saved game is loaded: the load dialog with two names, the progress box, the bridge's log."""
    after_button = shc.MODAL_BUSY if after_button is None else after_button
    log = tmp_path / "ucp3.log"
    log.write_text("earlier lines\n", encoding="utf-8")
    sent = []
    boxes = iter([shc.MODAL_BUSY, 0])
    states = iter(states)

    def lesen_nach(commands, warte=None):
        sent.append(commands)
        if "laden" in first_keys(commands):
            return {shc.MODAL: [after_button]}
        return {LD.ANZAHL: [count], shc.MODAL: [LOAD_DIALOG if opened is None else opened]}

    def lesen(places):
        if places[0][0] == LD.LISTE:
            return {LD.LISTE: [3, 4]}
        words = [int.from_bytes(name, "little") for name in (b"neu\0", b"alt\0")]
        return {a: [word] + [0] * 9 for (a, _), word in zip(places, words, strict=True)}

    def ask(places):
        box = next(boxes)
        if box == 0 and line:
            with open(log, "a", encoding="utf-8") as f:
                f.write("LADEPAUSE: Laden erkannt (Pause aufgehoben) bei Tick 1 - angehalten.\n")
        return {shc.MODAL: [box]}

    monkeypatch.setattr(shc, "_kanal", lambda: type("Channel", (), {"LOG": str(log)}))
    monkeypatch.setattr(shc, "menue", lambda: "ok")
    monkeypatch.setattr(shc, "lesen_nach", lesen_nach)
    monkeypatch.setattr(shc, "lesen", lesen)
    monkeypatch.setattr(shc, "ask", ask)
    monkeypatch.setattr(shc, "zustand", lambda: next(states))
    monkeypatch.setattr(shc, "senden", lambda c, warte=None, bis=None: sent.append(c) or [])
    return sent


def test_laden_waits_out_the_progress_box_and_takes_the_load_pauses_own_line_as_proof(
    monkeypatch, tmp_path
):
    sent = load_game(monkeypatch, tmp_path, states=[state()] * 3)
    assert "'alt' geladen" in shc.laden("alt")
    button = [c for c in sent if "laden" in first_keys(c)][0]
    assert first_keys(button) == ["ladepause", "poke", "poke", "laden", "peek"]
    assert sent[-1] == [{"pause": True}, {"ladepause": "aus"}]


@pytest.mark.parametrize("game", [dict(count=0), dict(opened=SAVE_DIALOG), dict(opened=0)])
def test_laden_says_at_once_when_the_load_dialog_is_not_there_or_empty(monkeypatch, tmp_path, game):
    sent = load_game(monkeypatch, tmp_path, **game)
    with pytest.raises(shc.Fehler, match="Lade-Dialog"):
        shc.laden("alt")
    assert len(sent) == 1


def test_laden_says_so_when_the_button_opens_no_progress_box(monkeypatch, tmp_path):
    sent = load_game(monkeypatch, tmp_path, after_button=LOAD_DIALOG)
    with pytest.raises(shc.Fehler, match="ohne Wirkung"):
        shc.laden("alt")
    assert sent[-1] == [{"ladepause": "aus"}]


def test_laden_says_so_when_no_match_stands_after_the_progress_box(monkeypatch, tmp_path):
    sent = load_game(monkeypatch, tmp_path, states=[state(ansicht=shc.HAUPTMENUE)])
    with pytest.raises(shc.Fehler, match="keine Partie"):
        shc.laden("alt")
    assert sent[-1] == [{"pause": True}, {"ladepause": "aus"}]


@pytest.mark.parametrize(
    "states",
    [
        [state(), state()],  # the game stands, but the load pause wrote no line
        [state(pause=0, tick=5), state(pause=0, tick=6)],  # the game runs on without the load pause
        [state(), state(ansicht=shc.HAUPTMENUE)],  # no match any more
        [
            state(pause=0, tick=5),
            state(pause=0, tick=5, dialog=SAVE_DIALOG),
        ],  # a dialog: no tick can come
    ],
)
def test_laden_without_the_load_pauses_line_is_an_error_and_leaves_nothing_armed(
    monkeypatch, tmp_path, states
):
    sent = load_game(monkeypatch, tmp_path, states=states, line=False)
    with pytest.raises(shc.Fehler, match="kein Laden erkannt"):
        shc.laden("alt")
    assert sent[-1] == [{"pause": True}, {"ladepause": "aus"}]


# ---------------------------------------------------------------- editor


def editor_game(monkeypatch, states):
    waited = []
    states = iter(states)
    monkeypatch.setattr(shc, "menue", lambda: "ok")
    monkeypatch.setattr(shc, "senden", lambda c, warte=None, bis=None: [])
    monkeypatch.setattr(
        shc, "until_screen", lambda wanted: waited.append(wanted) or {"ansicht": wanted}
    )
    monkeypatch.setattr(shc, "zustand", lambda: next(states))
    monkeypatch.setattr(shc, "ansicht_als", lambda player: "Ansicht als Spieler 1")
    return waited


def test_editor_waits_for_each_screen_and_sees_the_time_run_by_the_tick_counter(monkeypatch):
    in_editor = dict(ansicht=shc.EDITOR, pause=0)
    waited = editor_game(
        monkeypatch,
        [state(tick=4, **in_editor), state(tick=4, **in_editor), state(tick=7, **in_editor)],
    )
    assert "Zeit laeuft (Tick 4 -> 7)" in shc.editor()
    assert waited == [44, 18, 31, 17, shc.EDITOR]


@pytest.mark.parametrize(
    "cannot_run", [dict(pause=1), dict(pause=0, dialog=SAVE_DIALOG), dict(pause=0, ansicht=17)]
)
def test_editor_says_so_when_the_time_cannot_run(monkeypatch, cannot_run):
    first = state(ansicht=shc.EDITOR, pause=0, tick=4)
    editor_game(monkeypatch, [first, dict(first, **cannot_run)])
    with pytest.raises(shc.Fehler, match="laeuft die Zeit nicht"):
        shc.editor()


# ---------------------------------------------------------------- counting units, speed


@pytest.mark.parametrize(
    "tail, complete",
    [
        (
            ["[villagestudio]: QUITTUNG 14384147185"],
            True,
        ),  # the receipt of the packet, as the bridge writes it
        ([], False),  # the channel gave up before the bridge was through
    ],
)
def test_the_unit_count_is_only_given_with_the_bridges_receipt_after_the_list(
    monkeypatch, tail, complete
):
    unit = "[villagestudio]:    [  18] zustand=2 typ=22 owner=2 uid=2702 leben=20000"
    earlier = [
        "[villagestudio]: QUITTUNG 14384147169"
    ]  # another command's receipt before the list proves nothing
    head = ["[villagestudio]: ROH: maxUnitCount = 22, Platz 0 logicalState = 2"]
    monkeypatch.setattr(
        shc, "senden", lambda c, warte=None, bis=None: earlier + head + [unit, unit] + tail
    )
    if complete:
        assert shc.einheiten_zaehlen() == {(2, 22): 2}
    else:
        with pytest.raises(shc.Fehler, match="unvollstaendig"):
            shc.einheiten_zaehlen()


def test_the_speed_is_refused_at_once_in_a_menu_where_the_bridge_would_never_answer(monkeypatch):
    monkeypatch.setattr(
        shc, "zustand", lambda: {"antwortet": True, "ansicht": shc.LOBBY, "text": "Ansicht 20"}
    )
    monkeypatch.setattr(shc, "_kanal", lambda: pytest.fail("nothing is sent from a menu"))
    with pytest.raises(shc.Fehler, match="nur in einer Partie"):
        shc.tempo_setzen(50)


# ---------------------------------------------------------------- save


def save_game(
    monkeypatch, tmp_path, exists=False, opened=None, after_button=None, after=0, writes=True
):
    """The game while it saves: the save dialog, the question for a name that exists, the progress box, the file."""
    folder = tmp_path / "Saves"
    folder.mkdir()
    target = folder / "Probe.sav"
    if exists:
        target.write_bytes(b"old")
        os.utime(target, (1, 1))
    calls = []

    def lesen_nach(commands, warte=None):
        calls.append(commands)
        keys = first_keys(commands)
        if "optionen" in keys:
            return {
                speichern.TEXT_INDEX: [2],
                shc.MODAL: [SAVE_DIALOG if opened is None else opened],
            }
        box = shc.MODAL_BUSY
        if "laden" in keys:
            box = after_button or (QUESTION if exists else shc.MODAL_BUSY)
        if box == shc.MODAL_BUSY and writes:
            target.write_bytes(b"new")
        return {shc.MODAL: [box]}

    monkeypatch.setattr(speichern, "ORDNER", str(folder))
    monkeypatch.setattr(speichern, "SAMMLUNG", str(tmp_path / "copies"))
    monkeypatch.setattr(shc, "lesen_nach", lesen_nach)
    monkeypatch.setattr(shc, "ask", lambda places: {shc.MODAL: [after]})
    return calls


def test_speichere_sends_name_lengths_and_button_in_one_call_and_proves_it_by_the_file(
    monkeypatch, tmp_path
):
    calls = save_game(monkeypatch, tmp_path)
    copy = speichern.speichere("Probe")
    assert open(copy, "rb").read() == b"new"
    assert [first_keys(c)[0] for c in calls] == ["optionen", "poke"]
    assert first_keys(calls[1]) == ["poke", "poke", "poke", "poke", "laden", "peek"]


def test_speichere_answers_the_games_question_for_a_name_that_exists(monkeypatch, tmp_path):
    calls = save_game(monkeypatch, tmp_path, exists=True)
    assert open(speichern.speichere("Probe"), "rb").read() == b"new"
    assert first_keys(calls[-1]) == ["dialogJa", "peek"]


@pytest.mark.parametrize(
    "game, message, yes_sent",
    [
        (dict(opened=LOAD_DIALOG), "Speichern-Dialog nicht offen", False),
        (dict(after_button=SAVE_DIALOG), "ohne Wirkung", False),
        (
            dict(after_button=QUESTION),
            "unerwarteter Dialog",
            False,
        ),  # a question although the name is new
        (
            dict(exists=True, after_button=LOAD_DIALOG),
            "unerwarteter Dialog",
            False,
        ),  # not the game's question
        (dict(after=SAVE_DIALOG), "nach dem Speichern steht Dialog", False),
        (dict(writes=False), "keine neue Datei", False),
        (dict(exists=True, writes=False), "keine neue Datei", True),
    ],
)
def test_speichere_says_what_went_wrong_and_answers_no_other_dialog(
    monkeypatch, tmp_path, game, message, yes_sent
):
    calls = save_game(monkeypatch, tmp_path, **game)
    with pytest.raises(RuntimeError, match=message):
        speichern.speichere("Probe")
    assert any("dialogJa" in first_keys(c) for c in calls) == yes_sent


def test_speichere_says_so_when_a_program_still_writes_the_file(monkeypatch, tmp_path):
    save_game(monkeypatch, tmp_path)
    monkeypatch.setattr(speichern, "free", lambda path: False)
    with pytest.raises(RuntimeError, match="schreibt noch ein Programm"):
        speichern.speichere("Probe")


@pytest.mark.skipif(sys.platform != "win32", reason="the sharing rules of Windows files")
def test_a_file_counts_as_free_while_others_read_it_but_not_while_one_writes_it(tmp_path):
    target = tmp_path / "x.sav"
    target.write_bytes(b"saved")
    assert speichern.free(str(target))
    with open(target, "rb"):
        assert speichern.free(str(target))
    with open(target, "ab"):
        assert not speichern.free(str(target))
    assert speichern.free(str(target))


# ---------------------------------------------------------------- nobody calls what is gone


def uses_of_the_tool(root):
    """(file, line, name) of every `shc.<name>` in code that imports the tool from selfaware.game.ucp."""
    import unicodedata

    found = []
    for path in sorted(root.rglob("*.py")):
        source = path.read_text(encoding="utf-8", errors="replace")
        norm = source if source.isascii() else unicodedata.normalize("NFKC", source)
        if "selfaware" not in norm or "ucp" not in norm or "shc" not in norm:
            continue
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        aliases = {
            alias.asname or alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module == "selfaware.game.ucp"
            for alias in node.names
            if alias.name == "shc"
        }
        if aliases:
            found += [
                (path.relative_to(REPO).as_posix(), node.lineno, node.attr)
                for node in ast.walk(tree)
                if isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id in aliases
            ]
    return found


def test_no_code_in_the_repo_uses_a_name_the_tool_no_longer_has():
    # 23.12.2026: warte_ansicht was removed while four tools under tools/experiments still called it - no test ran them
    uses = [use for folder in ("src", "ai", "tools") for use in uses_of_the_tool(REPO / folder)]
    assert len(uses) > 100, "the scan found too little to prove anything: %d uses" % len(uses)
    gone = ["%s:%d shc.%s" % use for use in uses if not hasattr(shc, use[2])]
    assert gone == []


def test_uses_of_the_tool_handles_spaced_and_unicode_imports(tmp_path, monkeypatch):
    import sys

    probe = tmp_path / "spaced.py"
    probe.write_text("from selfaware . game . ucp import shc\nshc.missing_fn()\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "REPO", tmp_path)
    assert uses_of_the_tool(tmp_path) == [("spaced.py", 2, "missing_fn")]


# ---------------------------------------------------------------- no clock


def test_the_cleaned_commands_hold_no_bare_time_value_and_no_pause():
    cleaned = (
        shc.senden,
        shc.lesen,
        shc.lesen_nach,
        shc.peeks_in,
        shc.state_of,
        shc.zustand,
        shc.ask,
        shc.until_screen,
        shc.held,
        shc.disarm_tick_pause,
        shc.refused_by_bridge,
        shc.kartenliste,
        shc.karten,
        shc.aufstellen,
        shc.starten,
        shc.laden,
        shc.castle_builder_start,
        shc.editor,
        shc.setze,
        shc.stopp,
        shc.einheiten_zaehlen,
        shc.tempo_setzen,
        shc.ansicht_als,
        speichern.speichere,
        speichern.free,
    )
    for function in cleaned:
        assert bare_values(inspect.getsource(function)) == [], function.__name__
    assert not hasattr(shc, "warte_ansicht")  # the wait that looked again on a clock is gone


# ---------------------------------------------------------------- teams for every player (24.12.2026)


def team_lobby(monkeypatch, team_bytes):
    """A lobby with four places that takes every click; its team bytes (index = player number) read as given."""
    answer = lobby_answer()
    answer[shc.SCHILDER] = [10, 10, 20, 20, 30, 30, 40, 40] + [NO_PLACE] * 8
    sent, looked = lobby_game(monkeypatch, answer)
    occupied = {1: 0, 2: 1, 3: 2, 4: 3}
    monkeypatch.setattr(
        shc,
        "lobby",
        lambda: {"belegung": occupied, "schilder": {}, "rand": (0, 0), "teams": team_bytes},
    )
    return sent


def round_table(sent):
    return [c["nr"] for commands in sent for c in commands if c.get("knopf") == "Roundtable_Main"]


def test_teams_for_every_player_put_the_human_and_the_last_ki_into_teams(monkeypatch):
    # Daniel 24.12.2026: he and SamurAI against SamurAI and the Snake - one entry more than there are KIs
    sent = team_lobby(monkeypatch, [0, 1, 1, 2, 2, 0, 0, 0, 0])
    text = shc.aufstellen("C", "16,16,2", teams="1,1,2,2")
    assert round_table(sent) == [1, 2, 3, 4, 100]  # seats 1+2, then 3+4, then the table is closed
    assert "Teams [1, 1, 2, 2]" in text


def test_teams_that_do_not_stand_as_asked_are_an_error_also_for_the_last_player(monkeypatch):
    team_lobby(monkeypatch, [0, 1, 1, 2, 0, 0, 0, 0, 0])  # the last KI got no team
    with pytest.raises(shc.Fehler, match="Teams stehen nicht wie verlangt"):
        shc.aufstellen("C", "16,16,2", teams="1,1,2,2")


def test_two_players_without_a_team_are_not_taken_for_allies(monkeypatch):
    team_lobby(monkeypatch, [0, 0, 0, 1, 1, 0, 0, 0, 0])
    assert "Teams [0, 0, 1, 1]" in shc.aufstellen("C", "16,16,2", teams="0,0,1,1")


def test_a_number_of_teams_that_fits_neither_form_is_refused_before_anything_is_clicked(
    monkeypatch,
):
    sent = team_lobby(monkeypatch, [0] * 9)
    with pytest.raises(shc.Fehler, match="teams braucht 3 Eintraege"):
        shc.aufstellen("C", "16,16,2", teams="1,1")
    assert sent == []


def test_places_for_every_player_are_checked_for_the_last_player_too(monkeypatch):
    # Daniel 24.12.2026: "die teams sollen auf einer seite sein" - four players, four places
    sent = team_lobby(monkeypatch, [0, 1, 1, 2, 2, 0, 0, 0, 0])
    shields = {1: (31, 41), 2: (164, 157), 7: (30, 100), 8: (165, 99)}
    standing = {"belegung": {1: 0, 7: 1, 8: 2, 2: 3}, "schilder": shields, "rand": (0, 0)}
    monkeypatch.setattr(shc, "lobby", lambda: dict(standing, teams=[0, 1, 1, 2, 2, 0, 0, 0, 0]))
    text = shc.aufstellen("C", "16,16,2", teams="1,1,2,2", plaetze="s1,s7,s8,s2")
    assert "Schilder {1: 0, 7: 1, 8: 2, 2: 3}" in text and not round_table(sent) == []

    standing["belegung"] = {
        1: 0,
        7: 1,
        8: 3,
        2: 2,
    }  # the last two stand the other way round, and no move changes it
    with pytest.raises(shc.Fehler, match="Schilder stehen nicht wie verlangt"):
        shc.aufstellen("C", "16,16,2", teams="1,1,2,2", plaetze="s1,s7,s8,s2")


def test_a_number_of_places_that_fits_neither_form_is_refused(monkeypatch):
    team_lobby(monkeypatch, [0] * 9)
    with pytest.raises(shc.Fehler, match="plaetze braucht 3 Eintraege"):
        shc.aufstellen("C", "16,16,2", plaetze="s1,s2")
