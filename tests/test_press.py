"""Her quick hand (ai/hands/hands.py: Press; ai/run.py: Player.press_on, Seats.hear_press): who is held up on his way hears his
order again.

The game stops whoever walks past an enemy, a peasant as well, and lets him fight; when that one has fallen he stands on for a
while. In the storms from one saved match (27.12.2026, DD-Berichte/SAI/belege/2026-12-27_klicken, klick_zaehlen.py) 14 assassins from
the same two sides brought a Snake's lord down in none of 4 when they heard their order once, and in 7 of 8 when they heard it
again every 8 or 16 ticks; from all eight sides of two castles in 17 of 22."""

import threading

import pytest
import test_glance
import test_run as stand_in

run, hands = stand_in.run, stand_in.hands
match = test_glance.match  # the fixture: her places 2 and 3 in a match under way
LORD, OTHER = 113, 500  # an enemy lord's number, and a man of his
AT_LORD = hands.Goal("unit", LORD, True)
DEFENDS = hands.Goal("unit", LORD, False)
WALKS, FIGHTS = 101, hands.FIGHTS
SOON, LATER = hands.EVERY // 2, 10 * hands.EVERY


class Game:
    """The game's list of units: number -> [place, state, whom he strikes at, whether he falls]; `at`: number -> the tile he is on;
    `goes`: the one he goes to; `moving`: who is in the middle of a step; `silent`: the bridge leaves the last answer out; `mark`:
    the running number of whoever they strike at."""

    def __init__(self, **units):
        self.units = {
            int(name[1:]): list(unit) + [0] * (4 - len(unit)) for name, unit in units.items()
        }
        self.questions, self.silent, self.says, self.at, self.mark = [], False, [], {}, 9
        self.goes, self.moving, self.kinds = {}, set(), {}

    def __call__(self, commands):
        self.questions.append(commands)
        lines = [self.answer(command) for command in commands]
        return (lines[:-1] if self.silent else lines) + self.says

    def answer(self, command):
        if "laufDirekt" in command:
            return "[villagestudio]: LAUFDIREKT: true"
        if "peek" not in command:
            return "[villagestudio]: ANGRIFF eingereiht Tick 9: 1 Einheiten, Schlange 1"
        number, field = divmod(command["peek"] - hands.UNITS, hands.UNIT_SIZE)
        place, state, foe, falls = self.units.get(number, [0, 0, 0, 0])
        there = (
            2 if place else 0
        )  # two bytes: whether he is there; ten bytes further on: whose he is
        words = {
            hands.WHO: [there | self.kinds.get(number, 73) << 16, 0x11112222, 0x3333 | place << 16],
            hands.DYING: [falls],
            hands.STATE: [state | 7 << 16],
            hands.STRIKES_AT: [foe | self.mark << 16],
            hands.WALKS: [2 if number in self.moving else 0],
            hands.TILE: [
                x | y << 16 for x, y in (self.at.get(number, (0, 0)), self.goes.get(number, (0, 0)))
            ],
            hands.PLACE: [
                sum(
                    (tile * hands.EIGHTHS + 5) << 16 * n
                    for n, tile in enumerate(self.at.get(number, (0, 0)))
                )
            ],
        }[field]
        assert command["worte"] == len(words)
        # the bridge writes a word whose highest bit is set with eight F before it
        shown = ("%08X" % (w if w < 1 << 31 else w | 0xFFFFFFFF << 32) for w in words)
        return "[villagestudio]: PEEK 0x%08X: %s" % (command["peek"], " ".join(shown))

    @property
    def told(self):
        """[(place, men, at what)] of every order so far."""
        return [
            (
                c["player"],
                c["angriff"]["einheiten"],
                c["angriff"].get("ziel", c["angriff"].get("gebaeude")),
            )
            for question in self.questions
            for c in question
            if "angriff" in c and "lauf" not in c["angriff"]
        ]


def press(game, **places):
    """Her quick hand with these men out: p2={number: goal}."""
    hand = hands.Press(game)
    for name, goals in places.items():
        hand.send_out(int(name[1:]), goals)
    return hand


def test_whoever_is_held_up_on_his_way_hears_his_order_again():
    game = Game(
        u10=(2, FIGHTS, OTHER), u11=(2, FIGHTS, 0), u12=(2, FIGHTS, LORD), u13=(2, WALKS, OTHER)
    )
    hand = press(game, p2=dict.fromkeys((10, 11, 12, 13), AT_LORD))
    hand.turn(100)
    assert game.told == []  # she has to see it first
    hand.turn(100 + SOON)
    # neither the one who strikes the lord already nor the one who walks
    assert game.told == [(2, [10, 11], LORD)]
    assert len(game.questions) == 2  # and she looks again in the same question


def test_who_fights_somebody_with_a_high_running_number_hears_his_order_again_too():
    """Units born late in a match have running numbers past 32767 (0x9D7B in probe 49, tick 11,876)."""
    game = Game(u10=(2, FIGHTS, OTHER), u11=(2, FIGHTS, LORD))
    game.mark = 0x9D7B
    hand = press(game, p2=dict.fromkeys((10, 11), AT_LORD))
    hand.turn(100)
    hand.turn(100 + SOON)
    assert game.told == [(2, [10], LORD)] and hand.struck(2) == {LORD: SOON}
    assert hands.peeked("00000007 FFFFFFFF9D7B01F2") == [7, 0x9D7B01F2]


def test_many_who_are_held_up_hear_it_in_parts_so_that_all_of_them_have_him_as_their_target():
    many = list(range(10, 17))
    game = Game(**{"u%d" % nr: (2, FIGHTS, OTHER) for nr in many})
    hand = press(game, p2=dict.fromkeys(many, AT_LORD))
    hand.turn(100)
    hand.turn(100 + SOON)
    assert game.told == [(2, many[:5], LORD), (2, many[5:], LORD)]
    # at a house they go together: there every man gets a tile of his own
    house = hands.Goal("building", 77, True)
    hand = press(game, p2=dict.fromkeys(many, house))
    hand.turn(200)
    hand.turn(200 + SOON)
    assert game.told[2:] == [(2, many, 77)]


STANDS = (140, 120)  # the tile that lord stands on
RUNS_AT_LORD = hands.Goal("unit", LORD, True, STANDS)


def test_who_runs_to_the_lord_hears_the_order_to_strike_only_near_him():
    # he runs until he hears it, and walks from then on
    game = Game(u10=(2, hands.RALLIES, 0), u11=(2, hands.RALLIES, 0))
    game.at = {10: (140 - hands.AT_HIM - 1, 120), 11: (140, 120 + hands.AT_HIM)}
    hand = press(game, p2=dict.fromkeys((10, 11), RUNS_AT_LORD))
    hand.turn(100)
    hand.turn(100 + SOON)
    assert game.told == [(2, [11], LORD)]
    game.at[10] = (140 - hands.AT_HIM, 120)
    hand.turn(100 + 2 * SOON)
    hand.turn(100 + 3 * SOON)
    assert game.told == [(2, [11], LORD), (2, [10], LORD)]


@pytest.mark.parametrize("state", [FIGHTS, WALKS, 1])
def test_who_was_held_up_on_his_run_hears_it_at_once(state):
    # he does not run any more: without that order he would stand about in the middle of the castle
    game = Game(u10=(2, state, OTHER))
    game.at = {10: (100, 120)}
    hand = press(game, p2={10: RUNS_AT_LORD})
    hand.turn(100)
    hand.turn(100 + SOON)
    assert game.told == [(2, [10], LORD)]
    # and after that he is one like all the others: again only when somebody holds him up
    game.units[10] = [2, WALKS, 0, 0]
    for turn in range(2, 6):
        hand.turn(100 + turn * SOON)
    assert len(game.told) == 1
    game.units[10] = [2, FIGHTS, OTHER, 0]
    for turn in range(6, 10):
        hand.turn(100 + turn * SOON)
    assert len(game.told) == 2


def test_where_a_man_is_is_asked_only_for_those_who_run():
    game = Game(u10=(2, WALKS, 0), u11=(2, hands.RALLIES, 0))
    hand = press(game, p2={10: AT_LORD, 11: RUNS_AT_LORD})
    hand.turn(100)
    asked = [divmod(c["peek"] - hands.UNITS, hands.UNIT_SIZE) for c in game.questions[0]]
    assert [number for number, field in asked if field == hands.PLACE] == [11]


def test_who_defends_goes_on_only_when_the_one_he_fights_has_fallen():
    game = Game(u10=(2, FIGHTS, OTHER), u11=(2, FIGHTS, 0))
    hand = press(game, p2={10: DEFENDS, 11: DEFENDS})
    hand.turn(100)
    hand.turn(100 + SOON)
    assert game.told == [(2, [11], LORD)]


def test_a_man_at_a_house_is_not_sent_there_again_but_one_who_fights_on_his_way_to_it_is():
    house = hands.Goal("building", 77, True)
    game = Game(u10=(2, 107, 0), u11=(2, FIGHTS, OTHER))
    hand = press(game, p2={10: house, 11: house})
    hand.turn(100)
    hand.turn(100 + SOON)
    assert game.told == [(2, [11], 77)]


def test_nobody_hears_it_twice_within_a_few_ticks():
    game = Game(u10=(2, FIGHTS, OTHER))
    hand = press(game, p2={10: AT_LORD})
    told_at = []
    for tick in range(100, 100 + 5 * hands.EVERY):  # a look at every tick
        before = len(game.told)
        hand.turn(tick)
        told_at += [tick] * (len(game.told) - before)
    assert told_at[0] == 101  # seen at 100
    # after that as soon as he is seen held up EVERY ticks later: told at the look behind that
    assert {b - a for a, b in zip(told_at, told_at[1:], strict=False)} == {hands.EVERY + 1}


def test_who_has_fallen_or_has_got_another_goal_since_is_left_alone():
    game = Game(u10=(2, FIGHTS, OTHER), u11=(2, FIGHTS, OTHER), u12=(2, FIGHTS, OTHER))
    hand = press(game, p2=dict.fromkeys((10, 11, 12), AT_LORD))
    hand.turn(100)
    # her brain has looked in between: 10 is gone, 11 goes at a house now
    hand.send_out(2, {11: hands.Goal("building", 77, True), 12: AT_LORD})
    hand.turn(100 + SOON)
    assert game.told == [(2, [12], LORD)]


@pytest.mark.parametrize("now", [(4, FIGHTS, OTHER), (0, FIGHTS, OTHER), (2, FIGHTS, OTHER, 1)])
def test_a_number_that_belongs_to_somebody_else_by_now_and_a_man_who_falls_are_not_called(now):
    game = Game(u10=now)
    hand = press(game, p2={10: AT_LORD})
    hand.turn(100)
    hand.turn(100 + SOON)
    assert game.told == []


def test_all_her_places_go_into_one_question_and_every_order_under_its_own_place():
    game = Game(u10=(2, FIGHTS, OTHER), u20=(3, FIGHTS, OTHER))
    hand = press(game, p2={10: AT_LORD}, p3={20: AT_LORD})
    hand.turn(100)
    hand.turn(100 + SOON)
    assert game.told == [(2, [10], LORD), (3, [20], LORD)] and len(game.questions) == 2


def test_with_nobody_out_she_asks_nothing():
    game = Game()
    hand = press(game, p2={})
    hand.turn(100)
    assert game.questions == [] and not hand.somebody.is_set()


def test_when_nobody_is_out_any_more_she_sleeps_again():
    hand = press(Game(), p2={10: AT_LORD}, p3={20: AT_LORD})
    hand.send_out(2, {})
    assert hand.somebody.is_set(), "of her other place somebody is still out"
    hand.send_out(3, {})
    assert not hand.somebody.is_set()


def test_a_number_somebody_else_has_by_now_has_heard_nothing_yet():
    # he runs up, hears his order and falls; the next one with his number hears it only when he is there himself
    game = Game(u10=(2, hands.RALLIES, 0))
    game.at = {10: STANDS}
    hand = press(game, p2={10: RUNS_AT_LORD})
    hand.turn(100)
    hand.turn(100 + SOON)
    assert game.told == [(2, [10], LORD)]
    hand.send_out(2, {})
    hand.turn(200)
    game.at[10] = (STANDS[0] - 40, STANDS[1])
    hand.send_out(2, {10: RUNS_AT_LORD})
    hand.turn(300)
    game.at[10] = STANDS
    hand.turn(300 + SOON)
    hand.turn(300 + 2 * SOON)
    assert game.told == [(2, [10], LORD)] * 2


def test_it_counts_for_how_long_her_men_strike_at_whom_they_were_sent_at():
    game = Game(
        u10=(2, FIGHTS, LORD), u11=(2, FIGHTS, LORD), u12=(2, FIGHTS, OTHER), u13=(3, FIGHTS, LORD)
    )
    hand = press(game, p2=dict.fromkeys((10, 11, 12), AT_LORD), p3={13: AT_LORD})
    hand.turn(100)
    assert hand.struck(2) == {}, "since when they strike nobody knows at the first look"
    hand.turn(106)
    # one has fallen, and one has got at him: each of them half of that time
    game.units[11], game.units[12] = [2, FIGHTS, LORD, 1], [2, FIGHTS, LORD, 0]
    hand.turn(116)
    assert hand.struck(2) == {LORD: 2 * 6 + 10 + 10 / 2 + 10 / 2} and hand.struck(3) == {LORD: 16}
    assert hand.struck(2) == {}, "it is told once"
    hand.turn(120)
    assert hand.struck(2) == {LORD: 2 * 4}


@pytest.mark.parametrize("then", [100 + hands.STEADY + 1, 60])
def test_after_a_long_gap_or_an_earlier_match_it_counts_no_blows(then):
    hand = press(Game(u10=(2, FIGHTS, LORD)), p2={10: AT_LORD})
    hand.turn(100)
    hand.turn(then)
    assert hand.struck(2) == {}
    hand.turn(then + SOON)
    assert hand.struck(2) == {LORD: SOON}


def test_who_tears_down_a_house_strikes_nobody():
    hand = press(Game(u10=(2, FIGHTS, 77)), p2={10: hands.Goal("building", 77, True)})
    hand.turn(100)
    hand.turn(100 + SOON)
    assert hand.struck(2) == {}


def test_how_often_they_had_to_hear_it_is_told_once():
    game = Game(u10=(2, FIGHTS, OTHER))
    hand = press(game, p2={10: AT_LORD})
    for turn in range(4):
        hand.turn(100 + turn * hands.EVERY)
    assert len(game.told) == 2
    assert hand.told(2) == {10: 2} and hand.told(2) == {} and hand.told(3) == {}


def shows(tick, screen=run.MATCH_VIEW):
    return {"tick": tick, "view": screen}


def test_she_looks_every_few_ticks_of_a_match_that_goes_on():
    hand = press(Game(u10=(2, WALKS, 0)), p2={10: AT_LORD})
    assert hand.due(None) is None and hand.due(shows(100, screen=3)) is None
    assert hand.due(shows(100)) == 100
    hand.turn(100)
    assert hand.due(shows(100)) is None and hand.due(shows(100 + SOON - 1)) is None
    assert hand.due(shows(100 + SOON)) == 100 + SOON
    assert hand.due(shows(40)) == 40  # a saved game was loaded, or another match has begun


def test_when_somebody_is_held_up_she_does_not_wait_for_her_next_look():
    hand = press(Game(u10=(2, FIGHTS, OTHER)), p2={10: AT_LORD})
    hand.turn(100)
    assert hand.due(shows(100)) is None  # the game stands still
    assert hand.due(shows(101)) == 101


# --- who shares a tile stays on it ---

TOGETHER, BESIDE = (100, 120), (101, 120)
AT_EASE = hands.FREE[1]


def sent_back(game):
    """[(place, men, tile)] of all whom her quick hand has told to walk."""
    found = []
    for question in game.questions:
        walks = [(c["player"], c["angriff"]) for c in question if "angriff" in c]
        # by the order that leads each of them straight there, and nothing is ever written into the game
        assert not walks or question[0] == {"laufDirekt": True}
        assert not any("poke" in c for c in question)
        found += [(place, w["einheiten"], tuple(w["lauf"])) for place, w in walks if "lauf" in w]
    return found


def stand_about(game, *numbers, at=BESIDE, goes=None):
    for nr in numbers:
        game.at[nr], game.goes[nr] = at, goes or at


def test_whoever_has_left_the_tile_of_the_others_is_told_to_go_there_again():
    game = Game(
        u10=(2, AT_EASE),  # on the tile
        u11=(2, AT_EASE),  # the game has sent him to the one beside it
        u12=(2, AT_EASE),  # still on his way to that one: in the middle of a step he is let go on
        u13=(2, FIGHTS, OTHER),
        u14=(4, AT_EASE),  # his number belongs to somebody else by now
        u15=(2, AT_EASE, 0, 1),  # he falls
        u16=(2, hands.HANGS[0]),
        u17=(2, hands.RALLIES),  # a recruit who runs: the bridge leads him
        u18=(3, AT_EASE),  # of her other place, with a tile of his own
        u19=(2, WALKS),
    )
    stand_about(game, *range(11, 20))
    stand_about(game, 10, at=TOGETHER)
    game.moving = {12}
    hand = hands.Press(game)
    hand.stay(2, dict.fromkeys([*range(10, 18), 19, 99], TOGETHER))
    hand.stay(3, {18: (60, 60)})
    hand.keep_together(500)
    assert sent_back(game) == [(2, [11, 19], TOGETHER), (3, [18], (60, 60))]
    # all of them there again: she only looks
    stand_about(game, *range(11, 18), 19, at=TOGETHER)
    stand_about(game, 18, at=(60, 60))
    game.questions.clear()
    hand.keep_together(516)
    assert sent_back(game) == [] and len(game.questions) == 1
    hand.stay(2, {})
    hand.stay(3, {})
    hand.keep_together(532)
    assert len(game.questions) == 1


def test_who_is_to_go_there_already_hears_it_only_when_he_has_not_set_off_by_the_next_look():
    # of men who share a tile one sets off after the other
    game = Game(u10=(2, AT_EASE), u11=(2, AT_EASE))
    stand_about(game, 10, 11, goes=TOGETHER)
    hand = hands.Press(game)
    hand.stay(2, dict.fromkeys((10, 11), TOGETHER))
    hand.keep_together(500)
    assert sent_back(game) == []
    game.at[11] = (BESIDE[0] + 9, BESIDE[1])
    hand.keep_together(516)
    assert sent_back(game) == [(2, [10], TOGETHER)]


def test_who_does_not_get_there_hears_it_less_and_less_often():
    game = Game(u10=(2, AT_EASE))
    stand_about(game, 10)
    hand, heard = hands.Press(game), []
    hand.stay(2, {10: TOGETHER})
    for look in range(1, 10):
        game.questions.clear()
        hand.keep_together(500 + look * hands.ASIDE)
        heard += [look] * len(sent_back(game))
    assert heard == [1, 2, 4, 8]
    # and at once again when he has got somewhere else meanwhile
    stand_about(game, 10, at=(98, 120))
    game.questions.clear()
    hand.keep_together(900)
    assert sent_back(game) == [(2, [10], TOGETHER)]


def test_whom_her_brain_gives_another_order_meanwhile_hears_nothing_of_her_quick_hand():
    game = Game(u10=(2, AT_EASE), u11=(3, AT_EASE))
    stand_about(game, 10, 11)
    hand = hands.Press(game)
    hand.stay(2, {10: TOGETHER})
    hand.stay(3, {11: TOGETHER})
    look = game.answer

    def answer(command):
        # her brain begins to tell the men of place 2 something else while she looks at them
        if "peek" in command:
            hand.stay(2, {})
        return look(command)

    game.answer = answer
    hand.keep_together(500)
    assert sent_back(game) == [(3, [11], TOGETHER)]


def test_whom_her_brain_calls_back_does_not_hear_behind_that_call_that_he_is_to_strike():
    """The last look had found him held up. In 40 of 40 calls back played with a stand-in for the game somebody went at the lord again
    (repro1_attack_after_walk.py in belege/2026-12-27_klicken/pruefer14)."""
    game = Game(u10=(2, FIGHTS, OTHER), u11=(2, FIGHTS, OTHER), u12=(3, FIGHTS, OTHER))
    hand = press(game, p2=dict.fromkeys((10, 11), AT_LORD), p3={12: AT_LORD})
    hand.stay(2, {13: TOGETHER})
    hand.turn(100)
    hand.let_be(2, {10})
    assert hand.out == {2: {11: AT_LORD}, 3: {12: AT_LORD}} and hand.stays == {2: {}}
    hand.turn(100 + SOON)
    assert game.told == [(2, [11], LORD), (3, [12], LORD)]
    hand.let_be(3, {12})
    assert hand.somebody.is_set()
    hand.let_be(2, {11})
    assert not hand.somebody.is_set(), "nobody is out any more: its loop sleeps"
    hand.let_be(6, {99})  # a place that has told it nothing yet
    assert hand.out[6] == {}


def test_no_order_of_her_quick_hand_is_under_way_while_her_brain_gives_another_one():
    game = Game(u10=(2, FIGHTS, OTHER), u11=(2, AT_EASE))
    stand_about(game, 11)
    hand, orders = press(game, p2={10: AT_LORD}), []
    look = game.answer

    def answer(command):
        if "angriff" in command:
            orders.append(("lauf" in command["angriff"], hand.sending.locked()))
        return look(command)

    game.answer = answer
    hand.stay(2, {11: TOGETHER})
    hand.turn(100)
    hand.turn(100 + SOON)
    hand.keep_together(200)
    assert orders == [(False, True), (True, True)]
    # and what her brain tells it waits until such an order is out
    for tells in (lambda: hand.let_be(2, {10}), lambda: hand.stay(2, {})):
        hand.sending.acquire()
        brain = threading.Thread(target=tells, daemon=True)
        brain.start()
        brain.join(0.05)
        waits = brain.is_alive()
        hand.sending.release()
        brain.join(5)
        assert waits and not brain.is_alive()


def test_a_number_that_has_gone_to_another_kind_of_unit_is_not_sent_to_that_tile():
    """An assassin fell, and a peasant of hers got his number."""
    game = Game(u10=(2, AT_EASE))
    stand_about(game, 10)
    hand = hands.Press(game)
    hand.stay(2, {10: TOGETHER})
    hand.keep_together(500)
    assert sent_back(game) == [(2, [10], TOGETHER)]
    game.questions.clear()
    game.kinds[10] = 1
    stand_about(game, 10, at=(98, 120))
    hand.keep_together(516)
    assert sent_back(game) == []
    # when nobody of that number is to wait there any more she forgets what he was
    hand.stay(2, {})
    hand.keep_together(532)
    hand.stay(2, {10: TOGETHER})
    hand.keep_together(548)
    assert sent_back(game) == [(2, [10], TOGETHER)]


def test_it_looks_for_them_as_often_as_a_man_takes_a_step():
    hand = hands.Press(Game(u10=(2, AT_EASE)))
    assert hand.parts(shows(500)) is None
    hand.stay(2, {10: TOGETHER})
    assert hand.somebody.is_set() and hand.parts(shows(500)) == 500
    assert hand.parts(None) is None and hand.parts(shows(500, screen=3)) is None
    hand.keep_together(500)
    assert hand.parts(shows(500 + hands.ASIDE - 1)) is None
    assert hand.parts(shows(500 + hands.ASIDE)) == 500 + hands.ASIDE
    assert hand.parts(shows(40)) == 40  # a saved game was loaded
    hand.stay(2, {})
    assert not hand.somebody.is_set() and hand.parts(shows(900)) is None


def test_its_loop_does_that_too_and_what_goes_wrong_with_it_ends_it():
    game = Game(u10=(2, AT_EASE))
    stand_about(game, 10)
    hand = hands.Press(game)
    hand.stay(2, {10: TOGETHER})
    hand.work(views(shows(100), shows(110), shows(100 + hands.ASIDE), hand=hand))
    assert sent_back(game) == [(2, [10], TOGETHER)] * 2
    # an order without her place as its sender: nothing more goes out
    game.says, hand = [hands.UNSTAMPED], hands.Press(game)
    hand.stay(2, {10: TOGETHER})
    hand.work(views(shows(100), hand=hand))
    assert hand.unstamped and not hand.works
    # an answer that did not come: until her brain has looked once more
    game.says, game.silent, hand = [], True, hands.Press(game)
    hand.stay(2, {10: TOGETHER})
    hand.somebody.clear = hand.close  # the loop would sleep now
    hand.work(views(shows(100), hand=hand))
    assert hand.stays == {} and hand.trouble == "NoAnswer: PEEK"


def views(*shown, hand):
    """What the eye shows, one after the other; after the last one her quick hand is over."""
    left = list(shown)

    def next_view():
        if not left:
            hand.close()
            return None
        return left.pop(0)

    return next_view


def test_her_quick_hand_works_until_it_is_closed():
    game = Game(u10=(2, FIGHTS, OTHER))
    hand = press(game, p2={10: AT_LORD})
    hand.work(views(shows(100), None, shows(100 + SOON), hand=hand))
    assert game.told == [(2, [10], LORD)]


def test_it_sleeps_while_nobody_is_out_and_ends_when_the_game_does():
    game = Game(u10=(2, FIGHTS, OTHER))
    hand = press(game, p2={})
    began = threading.Event()

    def work():
        began.set()
        hand.work(lambda: pytest.fail("she looks although nobody is out"))

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    assert began.wait(5)
    hand.close()
    thread.join(5)
    assert not thread.is_alive() and game.questions == []


@pytest.mark.parametrize("goal", [AT_LORD, AT_LORD._replace(to=(50, 50))])  # he goes, or runs
def test_when_a_question_goes_wrong_nobody_hears_anything_until_her_brain_has_looked_again(goal):
    game = Game(u10=(2, FIGHTS, OTHER))
    game.silent = True
    hand = press(game, p2={10: goal})
    # the loop would sleep now: the test ends it as soon as it has gone wrong
    hand.somebody.clear = hand.close
    hand.work(views(shows(100), hand=hand))
    assert hand.trouble == "NoAnswer: PEEK" and hand.out == {} and hand.held == {}
    assert game.told == []


def test_a_command_without_her_stamp_ends_it():
    game = Game(u10=(2, FIGHTS, OTHER))
    game.says = ["[villagestudio]: ABSENDER: Eintrag 5 - Befehl 36 %s" % hands.UNSTAMPED]
    hand = press(game, p2={10: AT_LORD})
    hand.work(views(shows(100), shows(100 + SOON), hand=hand))
    assert hands.UNSTAMPED in hand.unstamped and len(game.questions) == 1


# --- what her brain tells it ---


def test_her_brain_tells_who_is_out_for_what_and_writes_down_who_had_to_hear_it_again(match):
    game, table, said, notes, ended = match(questions=0)
    hand = hands.Press(lambda commands: pytest.fail("the test asks nothing"))
    table.press = hand
    for player in table.players.values():
        player.press = hand
    game.comes.append(test_glance.raider(700, 2, game.now, owner=4))
    table.step(game.eye())
    # who defends her keep is no man on his way: he goes on when the one he fights has fallen
    assert hand.out[2] == {32: hands.Goal("unit", 700, False)}
    assert hand.out[3] == {} and hand.somebody.is_set()
    # and who guards her other keep is in his place anywhere around it
    assert hand.stays == {2: {}, 3: {}}
    hand.again[2] = {30: 2, 32: 1}
    game.now += 10 * run.GLANCE
    table.step(game.eye())
    [line] = [more for kind, more in notes[2].lines if more.get("name") == "pressed"]
    assert (line["units"], line["times"]) == ([30, 32], 3)
    game.shows = dict(game.eye(), view=3)  # a menu
    hand.stays[2] = {30: (1, 1)}
    table.step(game.eye())
    assert hand.out == {2: {}, 3: {}} and hand.stays == {2: {}, 3: {}}


def test_her_brain_hears_for_how_long_they_have_struck_whom_and_each_place_of_its_own_men(match):
    game, table, said, notes, ended = match(questions=0)
    hand = hands.Press(lambda commands: pytest.fail("the test asks nothing"))
    for player in table.players.values():
        player.press = hand
    hand.blows = {2: {LORD: 40.0}, 3: {LORD: 8.0}}
    table.step(game.eye())
    # as long as it does not work her brain reckons that by who stands beside him
    assert ["blows" in player.pictured for player in table.players.values()] == [False, False]
    hand.works = True
    game.now += 10 * run.GLANCE
    table.step(game.eye())
    assert {place: player.pictured["blows"] for place, player in table.players.items()} == {
        2: {LORD: 40.0},
        3: {LORD: 8.0},
    }
    assert hand.blows == {}


def test_a_new_place_of_hers_gets_the_same_quick_hand():
    hand, made = hands.Press(None), []

    def make(place, how, say):
        made.append(stand_in.player(stand_in.Bridge())[0])
        return made[-1]

    table = run.Seats(make, lambda text: None, 2, press=hand)
    table.seat(3, "told")
    assert [player.press for player in made] == [hand, hand]


def test_an_unstamped_command_of_her_quick_hand_stops_all_her_places(match):
    game, table, said, notes, ended = match(questions=0)
    table.press = hands.Press(None)
    table.press.unstamped = "nicht gestempelt"
    table.step(game.eye())
    assert all(player.stopped for player in table.players.values())
    assert any("HALT. Ein wiederholter Befehl" in line for line in said)


def test_what_went_wrong_with_it_is_said_once(match):
    game, table, said, notes, ended = match(questions=0)
    table.press = hands.Press(None)
    for _look in range(3):
        table.press.trouble = "NoAnswer: PEEK"
        game.now += 1
        table.step(game.eye())
    assert len([line for line in said if "schnelle Hand" in line]) == 1
    assert table.press.trouble is None


def test_an_assassin_on_a_strike_and_a_slave_go_past_who_stands_in_their_way_a_defender_does_not():
    council = run.army.Council()
    council.given = {
        1: ("attack", LORD),
        2: ("attack", LORD),
        3: ("burn", 77),
        4: ("raze", 78),
        5: ("guard", (1, 1)),
        6: ("move", (2, 2)),
    }
    council.strikes = type("Strikes", (), {"out": {1, 4}, "charges": {}})()
    assert council.goals() == {
        1: ("attack", LORD, True, None),
        2: ("attack", LORD, False, None),
        3: ("burn", 77, True, None),
        4: ("raze", 78, True, None),
    }


class Fires:
    """The game's camp fires: place -> [peasants there, her gold]; `now`: its tick. An order to raise somebody is worked off after the
    question it came in; with `full` it takes nobody."""

    def __init__(self, now=100, full=False, **places):
        self.fires = {int(name[1:]): list(told) for name, told in places.items()}
        self.now, self.full, self.questions, self.says = now, full, [], []

    def __call__(self, commands):
        self.questions.append(commands)
        lines, raised = [], []
        for command in commands:
            if "peek" in command:
                number = self.now
                if command["peek"] != hands.GAME_TICK:
                    place, field = divmod(command["peek"] - hands.PLACES, hands.PLACE_SIZE)
                    number = self.fires[place][{hands.AT_FIRE: 0, hands.GOLD: 1}[field]]
                lines.append("[villagestudio]: PEEK 0x%08X: %08X" % (command["peek"], number))
            else:
                raised.append((command["player"], command["werbe"]["typ"]))
                lines.append("WERBE Tick 9: Typ %d in Gebaeude 0 - abgesetzt=true" % raised[-1][1])
        for place, kind in raised:
            if not self.full and self.fires[place][0]:
                self.fires[place][0] -= 1
                self.fires[place][1] -= run.army.PRICE[kind]
        return lines + self.says

    @property
    def raised(self):
        """[(place, kind)] of every order to raise somebody so far."""
        orders = [c for question in self.questions for c in question if "werbe" in c]
        return [(c["player"], c["werbe"]["typ"]) for c in orders]


ASSASSIN, PRICE = run.army.ASSASSIN, run.army.PRICE[run.army.ASSASSIN]


def levy(number=9, **more):
    return hands.Levy(ASSASSIN, number, PRICE, **more)


def counts(hand, game, ticks=hands.COUNTS):
    """So many ticks later the hand counts the peasants at the fires again."""
    game.now += ticks
    hand.raise_men(game.now)


def test_whoever_comes_to_her_fire_is_raised_at_the_next_count():
    game = Fires(p2=[0, 1000])
    hand = hands.Press(game)
    hand.enlist(2, levy())
    counts(hand, game)
    assert game.raised == []
    game.fires[2][0] = 2
    counts(hand, game)
    assert game.raised == [(2, ASSASSIN)] * 2 and hand.recruits(2) == ([], 0)  # not seen yet
    before = (game.now, 2, hand.levies[2], 1000, 2, 9)
    counts(hand, game)
    assert hand.recruits(2) == ([hands.Raised(*before)], 2)
    assert hand.recruits(2) == ([], 2)  # told once
    game.fires[2][0] = 1
    counts(hand, game)
    assert len(game.raised) == 3


@pytest.mark.parametrize(
    "fire, gold, more, raises",
    [
        (4, 1000, {}, 4),
        (9, 1000, {}, hands.AT_ONCE),  # so many commands in one go at most
        (4, 1000, {"number": 3}, 3),
        (4, 2 * PRICE + 1, {}, 2),  # her gold pays for two
        (4, 3 * PRICE, {"keeps": 1}, 2),
        (4, 1000, {"leaves": 3}, 1),  # three workplaces are open
        (4, 1000, {"leaves": 5}, 0),
        (4, 1000, {"number": 0}, 0),
    ],
)
def test_it_raises_as_many_as_are_wanted_paid_for_and_free(fire, gold, more, raises):
    game = Fires(p2=[fire, gold])
    hand = hands.Press(game)
    hand.enlist(2, levy(**more))
    counts(hand, game)
    assert len(game.raised) == raises


def test_it_never_raises_more_than_her_brain_wanted_whatever_it_has_heard_of_them():
    game = Fires(p2=[3, 1000])
    hand = hands.Press(game)
    hand.enlist(2, levy(3))
    counts(hand, game)
    # her brain looks now and has not heard of these three: it still lacks three
    found, in_all = hand.recruits(2)
    assert (found, in_all, len(game.raised)) == ([], 0, 3)
    hand.enlist(2, levy(3, after=in_all))
    game.fires[2][0] = 5
    counts(hand, game)
    counts(hand, game)
    assert len(game.raised) == 3
    # it has heard of them, and wants two more
    found, in_all = hand.recruits(2)
    assert ([one.number for one in found], in_all) == ([3], 3)
    hand.enlist(2, levy(2, after=in_all))
    counts(hand, game)
    counts(hand, game)
    assert len(game.raised) == 5


def test_an_order_the_game_took_nobody_of_is_not_given_again_until_something_changes():
    game = Fires(full=True, p2=[2, 1000])
    hand = hands.Press(game)
    hand.enlist(2, levy())
    for _count in range(4):
        counts(hand, game)
    assert len(game.raised) == 2 and hand.recruits(2) == ([], 0)
    game.fires[2][0] = 3
    counts(hand, game)
    assert len(game.raised) == 5


def test_what_the_game_has_not_worked_off_yet_is_not_ordered_twice():
    game = Fires(p2=[1, 1000], p3=[1, 1000])
    hand = hands.Press(game)
    for place in (2, 3):
        hand.enlist(place, levy())
    counts(hand, game)
    game.fires[2][0] = game.fires[3][0] = 1  # as if the order still lay in the queue
    counts(hand, game, ticks=hands.WORKED_OFF - 1)
    assert game.raised == [(2, ASSASSIN), (3, ASSASSIN)]
    counts(hand, game)
    assert len(game.raised) == 4


def test_after_an_earlier_match_was_loaded_an_order_of_before_counts_for_nothing():
    game = Fires(now=900, p2=[1, 1000])
    hand = hands.Press(game)
    hand.enlist(2, levy())
    counts(hand, game)
    game.now, game.fires[2] = 50, [0, 100]
    hand.raise_men(game.now)
    assert hand.recruits(2) == ([], 0) and not hand.calls


def test_it_counts_every_few_ticks_of_a_match_while_somebody_is_wanted():
    hand = hands.Press(Fires(p2=[0, 0]))
    assert hand.counts(shows(5)) is None
    hand.enlist(2, levy())
    assert hand.counts(shows(5)) == 5 and hand.counts(None) is None
    assert hand.counts(shows(5, screen=1)) is None
    hand.raise_men(5)
    assert hand.counts(shows(5 + hands.COUNTS - 1)) is None
    assert hand.counts(shows(5 + hands.COUNTS)) == 5 + hands.COUNTS
    assert hand.counts(shows(3)) == 3  # an earlier match was loaded
    hand.enlist(2, None)
    assert hand.counts(shows(900)) is None and not hand.somebody.is_set()


def test_its_loop_raises_her_men_too_and_says_when_it_cannot():
    game = Fires(p2=[1, 1000])
    hand = hands.Press(game)
    assert not hand.works
    hand.enlist(2, levy())
    hand.work(views(shows(5), shows(6), hand=hand))
    assert game.raised == [(2, ASSASSIN)] and not hand.works
    # an answer that lacks something: her brain says it, and nobody is raised until it has looked again
    game = Fires(p2=[1, 1000])
    hand = hands.Press(lambda commands: game(commands)[:-1])
    hand.enlist(2, levy())
    hand.somebody.clear = hand.close  # it would sleep now
    hand.work(views(shows(5), hand=hand))
    assert "PEEK" in hand.trouble and not hand.levies and not game.raised
    # without her stamp on PEEK it aborts before raising (Astra P0-1)
    game = Fires(p2=[1, 1000])
    game.says = [hands.UNSTAMPED]
    hand = hands.Press(game)
    hand.enlist(2, levy())
    hand.work(views(shows(5), shows(60), hand=hand))
    assert hand.unstamped and len(game.raised) == 0
    # without her stamp on WERBE it stops after that batch and never raises again
    game = Fires(p2=[1, 1000])
    hand = hands.Press(
        lambda cmds: game(cmds) + ([hands.UNSTAMPED] if any("werbe" in c for c in cmds) else [])
    )
    hand.enlist(2, levy())
    hand.work(views(shows(5), shows(60), hand=hand))
    assert hand.unstamped and len(game.raised) == 1


def test_while_its_loop_runs_her_brain_leaves_the_raising_to_it_and_writes_down_whom_it_raised(
    monkeypatch,
):
    p, said, notes, bridge, world, locked = stand_in.seated()
    fires = Fires(p2=[0, 1000])
    p.press = hands.Press(fires)
    p.press.works = True
    needs = {"purpose": "strike", "unit_type": ASSASSIN, "size": 9, "missing": 7, "against": 3}
    needs["what"] = "lord"
    raises = stand_in.scene(3, world, stand_in.monks(6), buildings=stand_in.HIS_POST)
    p.step(raises)
    p.step(stand_in.scene(4, world, stand_in.monks(6), buildings=stand_in.HIS_POST))
    picture = p.pictured
    picture["buildings"] = {**picture["buildings"], run.army.POST_TYPE: 1}
    wants = lambda s, **_kw: [dict(needs, missing=7 - s["coming"].get(ASSASSIN, 0))]  # noqa: E731
    monkeypatch.setattr(run.army, "needs", wants)
    p.raise_men({**raises, "tick": 5}, picture)
    told = p.press.levies[2]
    assert (told.kind, told.number, told.price, told.after) == (ASSASSIN, 7, PRICE, 0)
    assert not [c for c in bridge.sent if "werbe" in c]
    fires.fires[2][0] = 2
    for fires.now in (20, 40):
        p.press.raise_men(fires.now)
    del said[:], notes.lines[:]
    # her list of units was read before they were raised: it does not show them on their way yet
    p.raise_men({**raises, "tick": 20}, picture)
    assert p.press.levies[2].number == 5 and p.press.levies[2].after == 2
    assert p.coming == {ASSASSIN: 2}
    ((_kind, order), (_what, outcome)) = [
        line for line in notes.lines if line[0] in ("order", "outcome")
    ]
    assert (order["tick"], order["verb"], order["number"]) == (20, "recruit", 2)
    assert (order["because"]["gold"], order["because"]["missing"]) == (1000, 7)
    assert (outcome["order_tick"], outcome["number"], outcome["result"]) == (20, 2, "recruited")
    assert len(said) == 1 and said[0].startswith("Takt 20: wirbt 2 Meuchelmörder an. Zweck: ")
    # at her next look it does: of whom it shows nobody any more nobody comes
    p.raise_men({**raises, "tick": 60}, dict(picture, busy_peasants=1))
    assert p.coming == {ASSASSIN: 1} and p.press.levies[2].number == 6
    # with no need open nobody is raised, and nobody when her place is given up
    wants = lambda s, **_kw: []  # noqa: E731
    monkeypatch.setattr(run.army, "needs", wants)
    p.raise_men({**raises, "tick": 80}, picture)
    assert p.press.levies == {2: None}
    p.press.enlist(2, told)
    p.rest_hand()
    assert p.press.levies == {2: None} and not p.press.somebody.is_set()


# --- out of fire ---


def leaves(*men):
    """A game in which these stand on one tile, and where they turn on their way out."""
    game = Game(**{"u%d" % nr: (2, AT_EASE) for nr in men})
    game.at = dict.fromkeys(men, (50, 50))
    game.goes = dict(game.at)
    return game, ((52, 52), (54, 50), (56, 52))


def test_whoever_leaves_under_fire_is_sent_from_turn_to_turn_one_tile_before_each():
    game, turns = leaves(10)
    hand = hands.Press(game)
    hand.weave(2, {10: turns})
    where = [((50, 50), 1), ((51, 51), 2), ((52, 51), 2), ((53, 51), 3), ((55, 51), 3)]
    for tick, (here, told) in enumerate(where):
        game.at[10] = here
        hand.lead_out(100 + tick)
        orders = sent_back(game)
        game.goes[10] = tuple(orders[-1][2])
        assert [tuple(tile) for _, _, tile in orders] == list(turns[:told])
        assert {(place, tuple(men)) for place, men, _ in orders} == {(2, (10,))}


def test_who_stands_before_his_turn_hears_it_again():
    game, turns = leaves(10)
    hand = hands.Press(game)
    hand.weave(2, {10: turns})
    hand.lead_out(100)
    hand.lead_out(104)
    assert [tuple(tile) for _, _, tile in sent_back(game)] == [turns[0], turns[0]]


def test_whom_her_brain_sends_elsewhere_turns_no_more():
    game, turns = leaves(10, 11)
    hand = hands.Press(game)
    hand.weave(2, {10: turns, 11: turns})
    hand.let_be(2, {10})
    hand.lead_out(100)
    assert [list(men) for _, men, _ in sent_back(game)] == [[11]]
    assert hand.bends(shows(100 + hands.EVERY)) and not hands.Press(game).bends(shows(100))


def test_whom_her_brain_sends_on_goes_on_at_the_turn_nearest_to_him():
    """Her brain sent a man straight on in the middle of his turns: he had passed the one he was waited for at and turned no more."""
    game, turns = leaves(10)
    hand = hands.Press(game)
    hand.weave(2, {10: turns})
    hand.lead_out(100)
    hand.let_be(2, {10})
    hand.weave(2, {10: turns})
    game.at[10], game.goes[10] = (54, 51), (70, 52)
    hand.lead_out(104)
    assert tuple(sent_back(game)[-1][2]) == turns[2]


def test_who_is_held_up_on_his_way_out_is_taken_out_of_the_fight_each_time():
    game, turns = leaves(10, 11)
    hand = hands.Press(game)
    hand.weave(2, {10: turns, 11: turns})
    hand.lead_out(100)
    game.at[10] = game.at[11] = (51, 51)
    hand.lead_out(104)
    game.goes[10] = game.goes[11] = turns[1]
    game.at[10], game.units[10][1] = (53, 51), hands.FIGHTS
    for tick in (108, 112):
        game.questions.clear()
        hand.lead_out(tick)
        orders = [c["angriff"] for one in game.questions for c in one if "angriff" in c]
        assert orders == [
            {"einheiten": [10], "lauf": list(turns[2]), hands.AS_A_CLICK: True},
            {"einheiten": [10], "lauf": list(turns[2])},
        ]


# --- P0-3: wire.Line in-lock epoch guard prevents stale epoch-0 recruitment in epoch 1 ---


def _wait_for_riders(line, count):
    with line.free:
        for _ in range(5000):
            if len(line.riders) >= count:
                return
            line.free.wait(0.001)
    raise AssertionError(f"timed out waiting for {count} rider(s) in wire.Line.riders")


def test_press_raise_men_epoch_race_wire_busy_solo_dispatch_emits_zero_werbe(monkeypatch):
    """P0-3 regression (solo ride path): if wire.Line is busy when epoch-0 raise_men queues werbe
    orders and reset_epoch() runs before the wire frees, ZERO werbe commands reach transport."""
    from ai.hands import wire

    monkeypatch.setattr(wire, "COMPANY", 0)
    fires = Fires(p2=[3, 1000])
    brain_in_transport = threading.Event()
    release_brain = threading.Event()
    sent_batches = []

    def transport(commands):
        sent_batches.append(list(commands))
        if any("brain_hold" in c for c in commands):
            brain_in_transport.set()
            assert release_brain.wait(timeout=5.0)
            return ["[villagestudio]: BRAIN OK"]
        return fires(commands)

    line = wire.Line(transport)
    werbe_ready = threading.Event()
    wire_held = threading.Event()

    def synced_ride(commands, guard=None):
        if any("werbe" in c for c in commands):
            werbe_ready.set()
            assert wire_held.wait(timeout=5.0)
        return line.ride(commands, guard=guard)

    hand = hands.Press(synced_ride)
    hand.enlist(2, levy(3))

    press_errors = []

    def run_raise():
        try:
            hand.raise_men(100 + hands.COUNTS)
        except BaseException as exc:
            press_errors.append(exc)

    t_press = threading.Thread(target=run_raise, daemon=True)
    t_press.start()
    assert werbe_ready.wait(timeout=5.0)

    # Hold wire.Line genuinely busy on another thread before raise_men's werbe rider enters ride()
    brain_res = []
    t_brain = threading.Thread(
        target=lambda: brain_res.append(line.ask([{"brain_hold": 1}])), daemon=True
    )
    t_brain.start()
    assert brain_in_transport.wait(timeout=5.0)

    # Allow raise_men to enter line.ride() while wire is busy, and wait until queued in line.riders
    wire_held.set()
    _wait_for_riders(line, 1)

    # Epoch transition (0 -> 1) while the stale epoch-0 werbe rider is waiting for the wire lock!
    hand.reset_epoch()
    assert hand.epoch == 1

    # Release wire -> rider acquires wire lock, evaluates guard inside lock, aborts cleanly
    release_brain.set()
    t_brain.join(timeout=5.0)
    t_press.join(timeout=5.0)
    assert not t_brain.is_alive() and not t_press.is_alive()
    assert not press_errors
    assert brain_res == [["[villagestudio]: BRAIN OK"]]
    assert fires.raised == []
    assert not any("werbe" in c for batch in sent_batches for c in batch)
    assert hand.calls == {}


def test_press_raise_men_epoch_race_wire_piggyback_on_epoch1_ask_emits_zero_werbe(monkeypatch):
    """P0-3 regression (piggyback path): an epoch-1 brain ask() draining line.riders MUST also
    evaluate each rider's guard inside the wire lock and drop stale epoch-0 werbe commands."""
    from ai.hands import wire

    monkeypatch.setattr(wire, "COMPANY", 30)
    fires = Fires(p2=[3, 1000])
    brain_in_transport = threading.Event()
    release_brain = threading.Event()
    sent_batches = []

    def transport(commands):
        sent_batches.append(list(commands))
        if any("brain_hold" in c for c in commands):
            brain_in_transport.set()
            assert release_brain.wait(timeout=5.0)
            return ["[villagestudio]: BRAIN HOLD OK"]
        if any("brain_epoch1" in c for c in commands):
            return ["[villagestudio]: BRAIN EPOCH1 OK"]
        return fires(commands)

    line = wire.Line(transport)
    werbe_ready = threading.Event()
    wire_held = threading.Event()

    def synced_ride(commands, guard=None):
        if any("werbe" in c for c in commands):
            werbe_ready.set()
            assert wire_held.wait(timeout=5.0)
        return line.ride(commands, guard=guard)

    hand = hands.Press(synced_ride)
    hand.enlist(2, levy(3))

    press_errors = []

    def run_raise():
        try:
            hand.raise_men(100 + hands.COUNTS)
        except BaseException as exc:
            press_errors.append(exc)

    t_press = threading.Thread(target=run_raise, daemon=True)
    t_press.start()
    assert werbe_ready.wait(timeout=5.0)

    t_brain = threading.Thread(target=lambda: line.ask([{"brain_hold": 1}]), daemon=True)
    t_brain.start()
    assert brain_in_transport.wait(timeout=5.0)

    wire_held.set()
    _wait_for_riders(line, 1)

    hand.reset_epoch()
    release_brain.set()
    t_brain.join(timeout=5.0)

    # Immediately dispatch epoch-1 brain ask() while the stale rider waits for COMPANY
    ans = line.ask([{"brain_epoch1": 1}])
    t_press.join(timeout=5.0)
    assert not t_press.is_alive()
    assert not press_errors
    assert ans == ["[villagestudio]: BRAIN EPOCH1 OK"]
    assert fires.raised == []
    assert not any("werbe" in c for batch in sent_batches for c in batch)


def test_wire_line_ride_guard_backward_compat_and_direct_press_binding():
    """Direct hands.Press(line.ride) passes epoch guard automatically while preserving full
    backward compatibility for callers of line.ride(commands) without guard."""
    from ai.hands import wire

    fires = Fires(p2=[2, 1000])
    line = wire.Line(fires)
    hand = hands.Press(line.ride)
    assert hand._can_guard(line.ride) is True

    # Normal uncontended recruitment through real Press(line.ride) still works cleanly
    hand.enlist(2, levy(2))
    hand.raise_men(100 + hands.COUNTS)
    assert fires.raised == [(2, ASSASSIN), (2, ASSASSIN)]

    # Backward-compatible line.ride(commands) without guard & explicit guard=False / guard=True
    dispatched = []
    simple = wire.Line(lambda cmds: dispatched.append(cmds) or ["OK"])
    assert simple.ride([{"peek": 1, "worte": 1}]) == ["OK"]
    assert simple.ride([{"peek": 2, "worte": 1}], guard=lambda: False) is None
    assert simple.ride([{"peek": 3, "worte": 1}], guard=lambda: True) == ["OK"]
    assert dispatched == [[{"peek": 1, "worte": 1}], [{"peek": 3, "worte": 1}]]


# --- Astra P0-1: Unstamped PEEK response in Press.raise_men() ---


def test_press_raise_men_unstamped_peek_sets_unstamped_and_dispatches_zero_werbe():
    """Astra P0-1 regression: if ANY `_send_guarded` response (specifically PEEK in `raise_men()`)
    contains `UNSTAMPED`, immediately record `hand.unstamped`, abort `raise_men()`, and dispatch
    ZERO `werbe` commands — both on direct calls and inside `Press.work()` through `wire.Line`."""
    from ai.hands import wire

    # 1. Direct raise_men() call
    fires = Fires(p2=[4, 1000])
    fires.says = [f"[villagestudio]: ABSENDER: Eintrag 5 - Befehl 36 {hands.UNSTAMPED}"]
    hand = hands.Press(fires)
    hand.enlist(2, levy(4))

    with pytest.raises(hands.NotStamped):
        hand.raise_men(100 + hands.COUNTS)

    assert hand.unstamped is not None and hands.UNSTAMPED in hand.unstamped
    assert fires.raised == []
    assert hand.calls == {}
    assert hand._in_flight == 0

    # Once `hand.unstamped` is latched, any further guarded dispatch is immediately refused fail-closed.
    questions_before = len(fires.questions)
    hand.raise_men(200 + hands.COUNTS)
    assert len(fires.questions) == questions_before
    assert fires.raised == []

    # 2. Through Press.work() + real wire.Line.ride transport
    fires_wire = Fires(p2=[3, 1000])
    fires_wire.says = [f"[villagestudio]: ABSENDER: Eintrag 2 - Befehl 36 {hands.UNSTAMPED}"]
    line = wire.Line(fires_wire)
    hand_wire = hands.Press(line.ride)
    hand_wire.enlist(2, levy(3))
    hand_wire.work(views(shows(100), shows(100 + hands.COUNTS), hand=hand_wire))

    assert hand_wire.unstamped is not None and hands.UNSTAMPED in hand_wire.unstamped
    assert not hand_wire.works
    assert fires_wire.raised == []
    assert hand_wire.calls == {}
    assert hand_wire._in_flight == 0
    assert not line.busy


# --- Astra P0-3: Atomic enter/exit guard fence between guard() approval and _sent() ---


def test_press_reset_epoch_waits_for_solo_ride_paused_after_guard_before_sent():
    """Astra P0-3 deterministic barrier test (solo `ride()`): if `wire.Line.ride()` pauses AFTER
    `guard.enter()` returns True and BEFORE `_sent()` calls transport, `Press.reset_epoch()` MUST
    wait for the in-flight epoch-0 dispatch to finish before returning, so ZERO epoch-0 commands
    ever hit transport after `reset_epoch()` returns."""
    from ai.hands import wire

    fires = Fires(p2=[3, 1000])
    epoch_fence_completed = threading.Event()
    paused_after_guard = threading.Event()
    allow_sent = threading.Event()
    transport_log = []
    log_lock = threading.Lock()

    def transport(commands):
        with log_lock:
            transport_log.append((epoch_fence_completed.is_set(), list(commands)))
        return fires(commands)

    line = wire.Line(transport)
    real_sent = line._sent

    def paused_sent(commands, riders, solo_exit=None):
        if any("werbe" in c for c in commands):
            paused_after_guard.set()
            assert allow_sent.wait(timeout=5.0)
        return real_sent(commands, riders, solo_exit=solo_exit)

    line._sent = paused_sent
    hand = hands.Press(line.ride)
    hand.enlist(2, levy(3))

    press_errors = []

    def run_raise():
        try:
            hand.raise_men(100 + hands.COUNTS)
        except BaseException as exc:
            press_errors.append(exc)

    t_press = threading.Thread(target=run_raise, daemon=True)
    t_press.start()
    assert paused_after_guard.wait(timeout=5.0)
    assert hand._in_flight == 1

    # Invoke reset_epoch() from another thread while solo ride is paused between guard and _sent
    reset_errors = []

    def run_reset():
        try:
            hand.reset_epoch()
            epoch_fence_completed.set()
        except BaseException as exc:
            reset_errors.append(exc)

    t_reset = threading.Thread(target=run_reset, daemon=True)
    t_reset.start()

    # Wait deterministically until reset_epoch() has bumped hand.epoch -> 1 and is draining
    for _ in range(5000):
        with hand._state:
            if hand.epoch == 1:
                break
        threading.Event().wait(0.001)
    assert hand.epoch == 1

    # reset_epoch() MUST still be waiting (cannot return while epoch-0 solo ride is in-flight)
    t_reset.join(timeout=0.05)
    assert t_reset.is_alive() and not epoch_fence_completed.is_set()

    # Queue an additional stale epoch-0 command on another thread while draining; once wire frees,
    # its guard.enter() sees epoch == 1 != 0 and cancels cleanly without hitting transport.
    stale_res = []
    stale_errors = []
    t_stale = threading.Thread(
        target=lambda: _capture_errors(
            stale_errors,
            lambda: stale_res.append(
                hand._send_guarded([{"player": 2, "werbe": {"typ": ASSASSIN, "gebaeude": 0}}], 0)
            ),
        ),
        daemon=True,
    )
    t_stale.start()
    _wait_for_riders(line, 1)

    # Release paused solo _sent() -> finishes transport BEFORE reset_epoch() returns
    allow_sent.set()
    t_press.join(timeout=5.0)
    t_reset.join(timeout=5.0)
    t_stale.join(timeout=5.0)

    assert not t_press.is_alive() and not t_reset.is_alive() and not t_stale.is_alive()
    assert not press_errors and not reset_errors and not stale_errors
    assert stale_res == [None]
    assert epoch_fence_completed.is_set()
    assert hand._in_flight == 0 and hand._in_flight_by_epoch_tid == {}
    assert not line.busy

    # ZERO epoch-0 commands hit transport after reset_epoch() returned!
    werbe_batches = [
        (after_reset, cmds)
        for after_reset, cmds in transport_log
        if any("werbe" in c for c in cmds)
    ]
    assert len(werbe_batches) == 1
    assert werbe_batches[0][0] is False


def test_press_reset_epoch_waits_for_ask_piggyback_paused_after_guard_before_sent(monkeypatch):
    """Astra P0-3 deterministic barrier test (`ask()` piggyback): if `wire.Line.ask()` approves a
    piggybacked epoch-0 `werbe` rider via `guard.enter()` inside `Line.free` and pauses BEFORE
    `_sent()`, `Press.reset_epoch()` MUST wait until `_sent()` completes and `exit()` runs, so
    ZERO epoch-0 commands ever hit transport after `reset_epoch()` returns."""
    from ai.hands import wire

    monkeypatch.setattr(wire, "COMPANY", 30)
    fires = Fires(p2=[3, 1000])
    brain_in_transport = threading.Event()
    release_brain_hold = threading.Event()
    werbe_ready = threading.Event()
    wire_held = threading.Event()
    paused_after_guard = threading.Event()
    allow_sent = threading.Event()
    epoch_fence_completed = threading.Event()
    transport_log = []
    log_lock = threading.Lock()

    def transport(commands):
        with log_lock:
            transport_log.append((epoch_fence_completed.is_set(), list(commands)))
        if any("brain_hold" in c for c in commands):
            brain_in_transport.set()
            assert release_brain_hold.wait(timeout=5.0)
            return ["[villagestudio]: BRAIN HOLD OK"]
        if any("brain_piggy" in c for c in commands):
            # Split around wire.BREAK and answer both brain_piggy and the piggybacked werbe orders
            out = ["[villagestudio]: BRAIN PIGGY OK"]
            werbe_cmds = [c for c in commands if "werbe" in c]
            if werbe_cmds:
                out.append(f"[villagestudio]: {wire.BROKEN}: 00905A4D")
                out.extend(fires(werbe_cmds))
            return out
        return fires(commands)

    line = wire.Line(transport)
    real_sent = line._sent

    def paused_sent(commands, riders, solo_exit=None):
        if riders and any("werbe" in c for r in riders for c in r.commands):
            paused_after_guard.set()
            assert allow_sent.wait(timeout=5.0)
        return real_sent(commands, riders, solo_exit=solo_exit)

    line._sent = paused_sent

    def synced_ride(commands, guard=None):
        if any("werbe" in c for c in commands):
            werbe_ready.set()
            assert wire_held.wait(timeout=5.0)
        return line.ride(commands, guard=guard)

    hand = hands.Press(synced_ride)
    hand.enlist(2, levy(3))

    press_errors = []
    t_press = threading.Thread(
        target=lambda: _capture_errors(press_errors, hand.raise_men, 100 + hands.COUNTS),
        daemon=True,
    )
    t_press.start()
    assert werbe_ready.wait(timeout=5.0)

    # Hold wire.Line busy so raise_men's werbe queues into line.riders
    t_hold = threading.Thread(target=lambda: line.ask([{"brain_hold": 1}]), daemon=True)
    t_hold.start()
    assert brain_in_transport.wait(timeout=5.0)

    wire_held.set()
    _wait_for_riders(line, 1)

    # Release initial hold and immediately launch piggybacking ask() on its own thread
    release_brain_hold.set()
    t_hold.join(timeout=5.0)

    piggy_res = []
    piggy_errors = []
    t_piggy = threading.Thread(
        target=lambda: _capture_errors(
            piggy_errors, lambda: piggy_res.append(line.ask([{"brain_piggy": 1}]))
        ),
        daemon=True,
    )
    t_piggy.start()
    assert paused_after_guard.wait(timeout=5.0)
    assert hand._in_flight == 1

    # Now call reset_epoch() on another thread -> MUST block until piggyback finishes
    reset_errors = []
    t_reset = threading.Thread(
        target=lambda: _capture_errors(
            reset_errors, lambda: (hand.reset_epoch(), epoch_fence_completed.set())
        ),
        daemon=True,
    )
    t_reset.start()

    for _ in range(5000):
        with hand._state:
            if hand.epoch == 1:
                break
        threading.Event().wait(0.001)
    assert hand.epoch == 1

    t_reset.join(timeout=0.05)
    assert t_reset.is_alive() and not epoch_fence_completed.is_set()

    # Release paused piggyback _sent()
    allow_sent.set()
    t_piggy.join(timeout=5.0)
    t_press.join(timeout=5.0)
    t_reset.join(timeout=5.0)

    assert not t_piggy.is_alive() and not t_press.is_alive() and not t_reset.is_alive()
    assert not press_errors and not piggy_errors and not reset_errors
    assert piggy_res == [["[villagestudio]: BRAIN PIGGY OK"]]
    assert epoch_fence_completed.is_set()
    assert hand._in_flight == 0 and hand._in_flight_by_epoch_tid == {}
    assert not line.busy

    # ZERO epoch-0 werbe commands hit transport after reset_epoch() returned!
    werbe_batches = [
        (after_reset, cmds)
        for after_reset, cmds in transport_log
        if any("werbe" in c for c in cmds)
    ]
    assert len(werbe_batches) == 1
    assert werbe_batches[0][0] is False


def _capture_errors(bucket, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except BaseException as exc:
        bucket.append(exc)


def test_wire_guard_tuple_and_object_protocols_and_callback_reset_epoch_no_deadlock(monkeypatch):
    """Verify wire.Line supports `(enter, exit)` 2-tuples and `enter`/`exit` objects on both solo
    and piggyback paths (including transport exceptions), and verify calling `Press.reset_epoch()`
    from inside a transport callback on the same thread never self-deadlocks."""
    from ai.hands import wire

    events = []
    fail_next = [False]

    def send(cmds):
        events.append(("send", list(cmds)))
        if fail_next[0]:
            fail_next[0] = False
            raise RuntimeError("transport boom")
        out = []
        for c in cmds:
            if c == wire.BREAK:
                out.append(wire.BROKEN)
            else:
                out.append("OK")
        return out

    line = wire.Line(send)

    # 1. 2-tuple (enter, exit) returning False -> neither send nor exit runs
    assert (
        line.ride(
            [{"x": 1}],
            guard=(
                lambda: events.append("enter_false") or False,
                lambda: events.append("exit_bad"),
            ),
        )
        is None
    )
    assert events == ["enter_false"]
    assert not line.busy

    # 2. 2-tuple (enter, exit) returning True when send raises -> exit STILL runs & line recovers
    events.clear()
    fail_next[0] = True
    with pytest.raises(RuntimeError, match="transport boom"):
        line.ride(
            [{"x": 2}],
            guard=(lambda: events.append("enter_ok") or True, lambda: events.append("exit_ok")),
        )
    assert events == ["enter_ok", ("send", [{"x": 2}]), "exit_ok"]
    assert not line.busy

    # 3. Object with enter()/exit() on piggyback path when send raises -> exit STILL runs
    monkeypatch.setattr(wire, "COMPANY", 30)
    events.clear()
    hold_entered = threading.Event()
    hold_release = threading.Event()

    def send_piggy(cmds):
        if any("hold" in c for c in cmds):
            hold_entered.set()
            assert hold_release.wait(timeout=5.0)
            return ["HOLD"]
        events.append(("send_piggy", len(cmds)))
        raise RuntimeError("piggy boom")

    class ObjGuard:
        def enter(self):
            events.append("obj_enter")
            return True

        def exit(self):
            events.append("obj_exit")

    line2 = wire.Line(send_piggy)
    t_hold = threading.Thread(target=lambda: line2.ask([{"hold": 1}]), daemon=True)
    t_hold.start()
    assert hold_entered.wait(timeout=5.0)

    ride_errs = []
    t_ride = threading.Thread(
        target=lambda: _capture_errors(ride_errs, line2.ride, [{"y": 1}], guard=ObjGuard()),
        daemon=True,
    )
    t_ride.start()
    _wait_for_riders(line2, 1)
    hold_release.set()
    t_hold.join(timeout=5.0)

    with pytest.raises(RuntimeError, match="piggy boom"):
        line2.ask([{"brain": 1}])
    t_ride.join(timeout=5.0)
    assert not t_ride.is_alive()
    assert len(ride_errs) == 1 and isinstance(ride_errs[0], RuntimeError)
    assert events == ["obj_enter", ("send_piggy", 3), "obj_exit"]
    assert not line2.busy

    # 4. Calling Press.reset_epoch() from inside transport callback on same thread never deadlocks
    hand_box = []

    def self_reset_transport(cmds):
        hand_box[0].reset_epoch()
        return ["OK"]

    line3 = wire.Line(self_reset_transport)
    hand = hands.Press(line3.ride)
    hand_box.append(hand)
    assert hand._send_guarded([{"cmd": 1}], 0) == ["OK"]
    assert hand.epoch == 1
    assert hand._in_flight == 0 and hand._in_flight_by_epoch_tid == {}


def test_press_wire_concurrent_reset_epoch_stress_no_deadlock_no_stale_leak(monkeypatch):
    """Astra P0-3 concurrent stress probe: heavy concurrent solo `ride()`, piggyback `ask()`, and
    repeated `Press.reset_epoch()` transitions must NEVER deadlock and NEVER let a prior-epoch
    command hit transport after `reset_epoch()` returns."""
    from ai.hands import wire

    monkeypatch.setattr(wire, "COMPANY", 0.001)
    stop = threading.Event()
    fence_lock = threading.Lock()
    completed_epoch = [0]
    violations = []
    dispatched_count = [0]
    errors = []

    def transport(commands):
        with fence_lock:
            cur_completed = completed_epoch[0]
            for cmd in commands:
                ep = cmd.get("epoch_tag")
                if ep is not None:
                    dispatched_count[0] += 1
                    if ep < cur_completed:
                        violations.append((ep, cur_completed))
        out = []
        for cmd in commands:
            if cmd == wire.BREAK:
                out.append(wire.BROKEN)
            else:
                out.append("OK")
        return out

    line = wire.Line(transport)
    hand = hands.Press(line.ride)

    def press_worker():
        try:
            while not stop.is_set():
                with hand._state:
                    ep = hand.epoch
                hand._send_guarded([{"epoch_tag": ep, "werbe": 1}], ep)
        except BaseException as exc:
            errors.append(exc)

    def brain_worker():
        try:
            i = 0
            while not stop.is_set():
                i += 1
                line.ask([{"brain_ask": i}])
        except BaseException as exc:
            errors.append(exc)

    def reset_worker():
        try:
            for _ in range(60):
                hand.reset_epoch()
                with fence_lock:
                    completed_epoch[0] = hand.epoch
                threading.Event().wait(0.001)
        except BaseException as exc:
            errors.append(exc)
        finally:
            stop.set()

    threads = [
        threading.Thread(target=press_worker, daemon=True),
        threading.Thread(target=press_worker, daemon=True),
        threading.Thread(target=brain_worker, daemon=True),
        threading.Thread(target=reset_worker, daemon=True),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10.0)
        assert not t.is_alive(), "Deadlock detected in concurrent Press/wire.Line stress probe!"

    assert not errors
    assert not violations, f"Stale-epoch commands hit transport after reset_epoch(): {violations}"
    assert hand.epoch == 60
    assert dispatched_count[0] > 0
    assert hand._in_flight == 0 and hand._in_flight_by_epoch_tid == {}
    assert not line.busy and line.riders == []


# --- Wave 5: Press SNAP batching (99.5% PEEK reduction) + Hands engineer siege commands ---


class SnapGame(Game):
    """Bridge mock matching `logik.lua` `cmd.snap` (15-field own-only, fairness-masked `-1` for
    `owner ~= player`, inactive units omitted) alongside full legacy `peek` support."""

    def __init__(self, *, snap_fields=15, drop_snap=False, **units):
        super().__init__(**units)
        self.snap_fields = snap_fields
        self.drop_snap = drop_snap

    def answer(self, command):
        if "snap" in command:
            if self.drop_snap:
                return "[villagestudio]: QUITTUNG 1"
            ich = command.get("player", 1)
            parts = []
            for nr in command["snap"]:
                place, state, foe, falls = self.units.get(nr, [0, 0, 0, 0])
                if not place:
                    continue  # inactive slot (who == 0) omitted just like logik.lua
                utype = self.kinds.get(nr, 73)
                ux, uy = self.at.get(nr, (0, 0))
                walks = 2 if nr in self.moving else 0
                if place == ich:
                    gx, gy = self.goes.get(nr, (0, 0))
                    sent_at, tribe, strikes_at, who_val = 4, 1, foe, 2
                else:
                    gx = gy = sent_at = tribe = strikes_at = who_val = -1
                vals = [
                    nr,
                    place,
                    utype,
                    falls,
                    state,
                    ux,
                    uy,
                    gx,
                    gy,
                    walks,
                    sent_at,
                    tribe,
                    12000,
                    strikes_at,
                    who_val,
                ][: self.snap_fields]
                parts.append(",".join(str(v) for v in vals))
            return "[villagestudio]: SNAP " + ";".join(parts)
        return super().answer(command)


def test_press_again_batches_large_army_into_one_snap_per_seat_with_exact_parity():
    """Wave 5: A 40-unit multi-seat army auto-switches to 1 `snap` per seat (ZERO `PEEK`s!) with
    exact behavioral parity against legacy `PEEK` (`held`, `at_work`, `blows`, `told`, `NotStamped`,
    and epoch cancellation)."""

    # Seat 2: 24 units; Seat 3: 16 units (total 40 >= SNAP_THRESHOLD=12)
    def build_world(cls):
        spec = {}
        for nr in range(10, 18):
            spec[f"u{nr}"] = (2, FIGHTS, OTHER)  # held up fighting OTHER
        for nr in range(18, 22):
            spec[f"u{nr}"] = (2, FIGHTS, LORD)  # actively striking LORD (at_work -> blows!)
        for nr in range(22, 26):
            spec[f"u{nr}"] = (2, WALKS, 0)  # walking freely
        spec["u26"] = (2, FIGHTS, OTHER)  # DEFENDS (past=False) -> stays on OTHER
        spec["u27"] = (2, FIGHTS, 0)  # DEFENDS (past=False), foe fell -> retargets LORD
        spec["u28"] = (2, hands.RALLIES, 0)  # RUNS_AT_LORD, near -> triggers
        spec["u29"] = (2, hands.RALLIES, 0)  # RUNS_AT_LORD, far -> waits
        spec["u30"] = (2, FIGHTS, OTHER, 1)  # dying -> ignored
        spec["u31"] = (4, FIGHTS, OTHER)  # foreign-reused slot -> ignored
        # u32, u33 omitted from spec -> inactive/dead slots (who == 0) -> ignored
        for nr in range(40, 50):
            spec[f"u{nr}"] = (3, FIGHTS, OTHER)  # seat 3 held up
        for nr in range(50, 56):
            spec[f"u{nr}"] = (3, FIGHTS, LORD)  # seat 3 striking LORD
        g = cls(**spec)
        g.at[28] = (STANDS[0], STANDS[1] + hands.AT_HIM)
        g.at[29] = (STANDS[0] - hands.AT_HIM - 3, STANDS[1])
        return g

    def goals_for_world():
        p2 = {
            **dict.fromkeys(range(10, 26), AT_LORD),
            26: DEFENDS,
            27: DEFENDS,
            28: RUNS_AT_LORD,
            29: RUNS_AT_LORD,
            30: AT_LORD,
            31: AT_LORD,
            32: AT_LORD,
            33: AT_LORD,
        }
        p3 = dict.fromkeys(range(40, 56), AT_LORD)
        return p2, p3

    snap_game = build_world(SnapGame)
    peek_game = build_world(Game)
    p2_goals, p3_goals = goals_for_world()

    snap_hand = hands.Press(snap_game)  # default auto mode switches at >= 12 units
    peek_hand = hands.Press(peek_game, use_snap=False)
    for h in (snap_hand, peek_hand):
        h.send_out(2, p2_goals)
        h.send_out(3, p3_goals)

    # Tick 100 (first look) + Tick 100+SOON (re-orders + blows) + Tick 100+2*SOON
    for tick in (100, 100 + SOON, 100 + 2 * SOON):
        snap_hand.turn(tick)
        peek_hand.turn(tick)

    # Zero PEEKs on snap_hand; exactly 2 SNAP commands (1 per seat) per look vs 162 PEEKs per look!
    snap_peeks = [c for q in snap_game.questions for c in q if "peek" in c]
    snap_cmds = [[c for c in q if "snap" in c] for q in snap_game.questions]
    peek_cmds_first = [c for c in peek_game.questions[0] if "peek" in c]
    assert snap_peeks == []
    assert len(peek_cmds_first) >= 160
    assert all(len(sc) == 2 and [c["player"] for c in sc] == [2, 3] for sc in snap_cmds)
    # Never mix seat 2 and seat 3 unit IDs in one snap command
    assert set(snap_cmds[0][0]["snap"]) == set(p2_goals.keys())
    assert set(snap_cmds[0][1]["snap"]) == set(p3_goals.keys())

    # Exact behavioral parity between SNAP and PEEK
    assert snap_game.told == peek_game.told
    assert snap_hand.held == peek_hand.held
    assert snap_hand.at_work == peek_hand.at_work
    assert snap_hand.struck(2) == peek_hand.struck(2)
    assert snap_hand.struck(3) == peek_hand.struck(3)
    assert snap_hand.told(2) == peek_hand.told(2)
    assert snap_hand.told(3) == peek_hand.told(3)

    # NotStamped on a SNAP response latches unstamped and aborts immediately
    snap_game.says = [f"[villagestudio]: ABSENDER: Eintrag 5 - Befehl 36 {hands.UNSTAMPED}"]
    with pytest.raises(hands.NotStamped):
        snap_hand.turn(100 + 3 * SOON)
    assert snap_hand.unstamped is not None and hands.UNSTAMPED in snap_hand.unstamped

    # Epoch cancellation drops stale SNAP look cleanly (mid-flight epoch bump during SNAP!)
    cancel_game = build_world(SnapGame)
    cancel_hand = hands.Press(cancel_game, use_snap=True)
    cancel_hand.send_out(2, p2_goals)
    real_call = cancel_game.__call__

    def cancel_on_snap(cmds):
        res = real_call(cmds)
        with cancel_hand._state:
            cancel_hand._reset_epoch_locked()
        return res

    cancel_hand.send = cancel_on_snap
    cancel_hand.turn(100)
    assert cancel_hand.epoch == 1
    assert cancel_hand.held == {} and cancel_hand.at_work == {}


def test_press_keep_together_and_lead_out_batch_large_groups_into_one_snap_per_seat():
    """Wave 5: `keep_together()` and `lead_out()` batch large unit groups into 1 `snap` per seat
    with exact parity (`astray`, `kinds`, backoff `1, 2, 4, 8`, weave turns, and melee break-off)."""

    def make_stay_game(cls):
        spec = {
            **{f"u{nr}": (2, AT_EASE) for nr in range(10, 20)},
            "u20": (2, FIGHTS, OTHER),
            "u21": (4, AT_EASE),  # foreign-reused
            "u22": (2, AT_EASE, 0, 1),  # dying
            "u23": (2, hands.RALLIES),
            **{f"u{nr}": (3, AT_EASE) for nr in range(30, 36)},
        }
        g = cls(**spec)
        stand_about(g, *range(11, 24), at=BESIDE)
        stand_about(g, 10, at=TOGETHER)
        g.goes[11] = TOGETHER  # heading there already -> waits until 2nd look
        g.moving = {12}  # mid-step -> skipped
        stand_about(g, *range(30, 36), at=(61, 60))
        return g

    snap_game = make_stay_game(SnapGame)
    peek_game = make_stay_game(Game)
    p2_stays = dict.fromkeys([*range(10, 24), 99], TOGETHER)  # 99 is dead/omitted
    p3_stays = dict.fromkeys(range(30, 36), (60, 60))

    snap_hand = hands.Press(snap_game)
    peek_hand = hands.Press(peek_game, use_snap=False)
    for h in (snap_hand, peek_hand):
        h.stay(2, p2_stays)
        h.stay(3, p3_stays)

    # Run 4 consecutive looks to verify backoff (1, 2, 4) & kind-change guard
    for step in range(4):
        if step == 2:
            snap_game.kinds[13] = 1
            peek_game.kinds[13] = 1
        snap_hand.keep_together(500 + step * hands.ASIDE)
        peek_hand.keep_together(500 + step * hands.ASIDE)

    assert [c for q in snap_game.questions for c in q if "peek" in c] == []
    snap_look_batches = [
        [c for c in q if "snap" in c] for q in snap_game.questions if any("snap" in c for c in q)
    ]
    assert len(snap_look_batches) == 4
    assert all(len(b) == 2 and [c["player"] for c in b] == [2, 3] for b in snap_look_batches)
    assert sent_back(snap_game) == sent_back(peek_game)
    assert snap_hand.astray == peek_hand.astray
    assert snap_hand.kinds == peek_hand.kinds

    # lead_out with 14 units batches into 1 SNAP (0 PEEKs) and preserves melee AS_A_CLICK break-off
    turns = ((52, 52), (54, 50), (56, 52))
    w_snap_game = SnapGame(**{f"u{nr}": (2, AT_EASE) for nr in range(10, 24)})
    w_peek_game = Game(**{f"u{nr}": (2, AT_EASE) for nr in range(10, 24)})
    for g in (w_snap_game, w_peek_game):
        g.at = dict.fromkeys(range(10, 24), (50, 50))
        g.goes = dict(g.at)
        g.units[10][1] = hands.FIGHTS  # unit 10 held in melee -> gets AS_A_CLICK disengage!

    w_snap = hands.Press(w_snap_game)
    w_peek = hands.Press(w_peek_game, use_snap=False)
    for h in (w_snap, w_peek):
        h.weave(2, dict.fromkeys(range(10, 24), turns))
        h.lead_out(200)

    assert [c for q in w_snap_game.questions for c in q if "peek" in c] == []
    assert sum(1 for q in w_snap_game.questions for c in q if "snap" in c) == 1
    snap_orders = [c["angriff"] for q in w_snap_game.questions for c in q if "angriff" in c]
    peek_orders = [c["angriff"] for q in w_peek_game.questions for c in q if "angriff" in c]
    assert snap_orders == peek_orders
    assert snap_orders[0][hands.AS_A_CLICK] is True and snap_orders[0]["einheiten"] == [10]


def test_press_snap_graceful_fallback_on_legacy_bridge_and_13_field_snap():
    """Wave 5: Automatic fallback when bridge lacks `cmd.snap` (never double-sending `angriff`
    orders!), when bridge emits legacy 13-field `SNAP`, and `NoAnswer('SNAP')` on verified drop."""
    many = list(range(10, 24))  # 14 units >= SNAP_THRESHOLD

    # 1. Legacy bridge without cmd.snap (regular Game mock): falls back once, latches False, never re-sends angriff
    legacy = Game(**{f"u{nr}": (2, FIGHTS, OTHER) for nr in many})
    hand = hands.Press(legacy)
    hand.send_out(2, dict.fromkeys(many, AT_LORD))
    hand.held = {
        10: (2, AT_LORD)
    }  # pre-existing held order that goes in the same batch as SNAP probe
    hand.turn(100)
    assert hand._snap_supported is False
    # `angriff` for unit 10 went out EXACTLY ONCE (not duplicated during PEEK fallback!)
    assert legacy.told == [(2, [10], LORD)]
    assert set(hand.held.keys()) == set(many) - {10}

    # Next turn goes straight to PEEK (0 snap commands sent)
    legacy.questions.clear()
    hand.turn(100 + SOON)
    assert not any("snap" in c for q in legacy.questions for c in q)

    # 2. Legacy 13-field SNAP bridge (missing strikes_at): keep_together uses SNAP; _again falls back to PEEK
    g13 = SnapGame(snap_fields=13, **{f"u{nr}": (2, AT_EASE) for nr in many})
    stand_about(g13, *many, at=BESIDE)
    h13 = hands.Press(g13)
    h13.stay(2, dict.fromkeys(many, TOGETHER))
    h13.keep_together(500)
    assert h13._snap_supported is True
    assert not any("peek" in c for q in g13.questions for c in q)
    assert sent_back(g13) == [(2, many, TOGETHER)]

    for nr in many:
        g13.units[nr] = [2, FIGHTS, OTHER, 0]
    g13.questions.clear()
    h13.send_out(2, dict.fromkeys(many, AT_LORD))
    h13.turn(600)
    assert h13._snap_has_strikes is False
    assert set(h13.held.keys()) == set(many)
    g13.questions.clear()
    h13.turn(600 + SOON)
    assert not any("snap" in c for q in g13.questions for c in q)

    # 3. Verified SNAP bridge that later drops its SNAP line raises NoAnswer("SNAP")
    flaky = SnapGame(**{f"u{nr}": (2, FIGHTS, OTHER) for nr in many})
    hf = hands.Press(flaky)
    hf.send_out(2, dict.fromkeys(many, AT_LORD))
    hf.turn(100)
    assert hf._snap_supported is True
    flaky.drop_snap = True
    with pytest.raises(hands.NoAnswer, match="SNAP"):
        hf.turn(100 + SOON)


def test_hands_construct_siege_and_man_siege_command_formatting_and_receipts():
    """Wave 5: `Hands.construct_siege` and `Hands.man_siege` send exact `zelt`/`besetzen`
    `cmd.angriff` payloads, enforce stamp checks, and handle queued/refused/no-answer/empty cases."""
    sent = []
    reply = ["[villagestudio]: ANGRIFF eingereiht Tick 42: 2 Einheiten, Schlange 1"]
    h = hands.Hands(lambda cmds: sent.extend(cmds) or list(reply), 2)

    assert h.construct_siege([10, 11], 50) is True
    assert sent[-1] == {"player": 2, "angriff": {"einheiten": [10, 11], "zelt": 50}}
    assert h.tick == 42

    reply[:] = ["[villagestudio]: ANGRIFF Tick 43: 2 Einheiten angenommen"]
    assert h.man_siege((12, 13), 80) is True
    assert sent[-1] == {"player": 2, "angriff": {"einheiten": [12, 13], "besetzen": 80}}
    assert h.tick == 43

    # Empty unit lists send nothing and return False
    sent_len = len(sent)
    assert h.construct_siege([], 50) is False
    assert h.man_siege([], 80) is False
    assert len(sent) == sent_len

    # Refusals return False
    reply[:] = ["[villagestudio]: ANGRIFF abgelehnt: Zelt-Gebaeude 50 ungueltig/fremd"]
    assert h.construct_siege([10], 50) is False
    reply[:] = ["[villagestudio]: ANGRIFF abgelehnt: Besetzen-Einheit 80 ungueltig/fremd/sterbend"]
    assert h.man_siege([10], 80) is False

    # Unstamped commands raise NotStamped
    reply[:] = [
        "[villagestudio]: ABSENDER: Eintrag 5 passt nicht - Befehl 36 nicht gestempelt",
        "[villagestudio]: ANGRIFF eingereiht Tick 44: 1 Einheiten, Schlange 1",
    ]
    with pytest.raises(hands.NotStamped):
        h.construct_siege([10], 50)
    with pytest.raises(hands.NotStamped):
        h.man_siege([10], 80)

    # Missing ANGRIFF line raises NoAnswer
    reply[:] = ["[villagestudio]: QUITTUNG 1"]
    with pytest.raises(hands.NoAnswer):
        h.construct_siege([10], 50)
    with pytest.raises(hands.NoAnswer):
        h.man_siege([10], 80)


def test_press_held_up_epoch_race_discards_stale_response():
    """Wave 6 Astra P1: If `reset_epoch()` runs after `_again()` returns (or concurrently while
    `_held_up()` parses a PEEK/SNAP response before acquiring `self._state`), `_held_up()` MUST
    verify `self.epoch == epoch` inside `with self._state:` and discard stale entries so neither
    `self.held`, `self.at_work`, nor `self.blows` is polluted across a match/load boundary."""
    # 1. Stale epoch passed directly to _held_up after reset_epoch() (PEEK and SNAP paths)
    for use_snap, cls in ((False, Game), (True, SnapGame)):
        game = cls(u10=(2, FIGHTS, OTHER), u11=(2, FIGHTS, LORD))
        hand = hands.Press(game, use_snap=use_snap)
        hand.send_out(2, {10: AT_LORD, 11: AT_LORD})
        with hand.sending:
            told = hand._again(100)
        assert told is not None
        men, since, read, epoch = told
        assert epoch == 0

        # Match/save boundary happens between _again() returning and _held_up() writing self.held
        hand.reset_epoch()
        assert hand.epoch == 1

        # Calling _held_up with the stale epoch MUST discard everything cleanly
        hand._held_up(100, men, since, read, epoch=epoch)
        assert hand.held == {}
        assert hand.at_work == {}
        assert hand.struck(2) == {}

        # Next turn emits zero stale attack orders
        game.questions.clear()
        hand.turn(100 + SOON)
        assert game.told == []

    # 2. Race DURING _held_up() right before acquiring `with self._state:` to update `self.held`
    game2 = SnapGame(u10=(2, FIGHTS, OTHER), u11=(2, FIGHTS, LORD))
    hand2 = hands.Press(game2, use_snap=True)
    hand2.send_out(2, {10: AT_LORD, 11: AT_LORD})

    orig_held_up = hand2._held_up

    def racing_held_up(tick, men, since, read, epoch=None):
        # Simulate another thread resetting epoch right as _held_up runs!
        hand2.reset_epoch()
        return orig_held_up(tick, men, since, read, epoch=epoch)

    hand2._held_up = racing_held_up
    hand2.turn(100)
    assert hand2.epoch == 1
    assert hand2.held == {}
    assert hand2.at_work == {}
    assert hand2.struck(2) == {}
