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
    `silent`: the bridge leaves the last answer out."""

    def __init__(self, **units):
        self.units = {
            int(name[1:]): list(unit) + [0] * (4 - len(unit)) for name, unit in units.items()
        }
        self.questions, self.silent, self.says, self.at = [], False, [], {}

    def __call__(self, commands):
        self.questions.append(commands)
        lines = [self.answer(command) for command in commands]
        return (lines[:-1] if self.silent else lines) + self.says

    def answer(self, command):
        if "peek" not in command:
            return "[villagestudio]: ANGRIFF eingereiht Tick 9: 1 Einheiten, Schlange 1"
        number, field = divmod(command["peek"] - hands.UNITS, hands.UNIT_SIZE)
        place, state, foe, falls = self.units.get(number, [0, 0, 0, 0])
        there = (
            2 if place else 0
        )  # two bytes: whether he is there; ten bytes further on: whose he is
        words = {
            hands.WHO: [there | 73 << 16, 0x11112222, 0x3333 | place << 16],
            hands.DYING: [falls],
            hands.STATE: [state | 7 << 16],
            hands.STRIKES_AT: [foe | 9 << 16],
            hands.PLACE: [
                sum(
                    (tile * hands.EIGHTHS + 5) << 16 * n
                    for n, tile in enumerate(self.at.get(number, (0, 0)))
                )
            ],
        }[field]
        assert command["worte"] == len(words)
        return "[villagestudio]: PEEK 0x%08X: %s" % (
            command["peek"],
            " ".join("%08X" % w for w in words),
        )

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
            if "angriff" in c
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


def test_when_a_question_goes_wrong_nobody_hears_anything_until_her_brain_has_looked_again():
    game = Game(u10=(2, FIGHTS, OTHER))
    game.silent = True
    hand = press(game, p2={10: AT_LORD})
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
    assert hand.out[2] == dict.fromkeys((30, 31, 32), hands.Goal("unit", 700, False))
    assert hand.out[3] == {} and hand.somebody.is_set()
    hand.again[2] = {30: 2, 32: 1}
    game.now += 10 * run.GLANCE
    table.step(game.eye())
    [line] = [more for kind, more in notes[2].lines if more.get("name") == "pressed"]
    assert (line["units"], line["times"]) == ([30, 32], 3)
    game.shows = dict(game.eye(), view=3)  # a menu
    table.step(game.eye())
    assert hand.out == {2: {}, 3: {}}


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
