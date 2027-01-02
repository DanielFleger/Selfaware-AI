"""Her fighters while she is at work on a castle (ai/run.py: Player.play, Player.glance, Seats.glance).

The game does not wait for her: every question she puts to it takes it some ticks. In the matches of the night of 26.12.2026 the
work of a game month kept her from her fighters for up to 376 ticks, and half of her slaves fell in such a gap
(DD-Berichte/SAI/belege/2026-12-26_raubzug/blinde_zeit.txt). The stand-in here is a game that runs on while she asks."""

import pytest
import test_run as stand_in

run, hands, army = stand_in.run, stand_in.hands, stand_in.run.army
KEEPS, HERS = stand_in.FOUR_KEEPS, (2, 3)
TICKS_A_SECOND = 40  # source: the game's speed in the probes until 26.12.2026
QUESTION = 4  # ticks a question takes here


class Game(stand_in.Bridge):
    """The bridge of a match that runs on: every question takes `takes` ticks, one with a word of `slow` as many as named
    there. `comes`: (tick, unit) - that unit stands there from that tick on. `log`: (tick of the answer, commands)."""

    def __init__(self, takes=QUESTION, slow=None, **more):
        super().__init__(keeps=KEEPS, **more)
        self.takes, self.slow = takes, dict(slow or {})
        self.now, self.comes, self.log, self.entries = 1, [], [], (stand_in.GONE, stand_in.GONE)
        self.world = stand_in.World()
        self.shows = None  # what the eye shows instead of this match, when a test sets it

    def __call__(self, commands):
        words = {word for command in commands for word in command}
        self.now += max([self.takes, *(self.slow[word] for word in words & set(self.slow))])
        self.log.append((self.now, commands))
        self.world.tick, self.world.units = self.now, self.there()
        return super().__call__(commands)

    def there(self):
        return [unit for tick, unit in self.comes if tick <= self.now]

    def eye(self):
        """What the eye shows at this moment."""
        if self.shows is not None:
            return self.shows
        counts = stand_in.counted(self.there())
        return stand_in.team_view(self.now, entries=self.entries, counts=counts)

    def seconds(self):
        return self.now / TICKS_A_SECOND

    def asked(self, word, place=None):
        """The ticks at which a question with this word was answered, for one of her places or for any."""
        return [
            tick
            for tick, commands in self.log
            for command in commands
            if word in command and place in (None, command.get("player", command.get("fuer")))
        ]

    def attacks_of(self, place):
        """(tick, units, target) of every attack on a unit that this place ordered."""
        return [
            (tick, command["angriff"]["einheiten"], command["angriff"]["ziel"])
            for tick, commands in self.log
            for command in commands
            if command.get("player") == place and "ziel" in command.get("angriff", {})
        ]


def guard(place, first):
    """Three monks of a place at its keep, from the beginning."""
    x, y = KEEPS[place]
    return [(0, (first + i, place, stand_in.MONK, x + i, y)) for i in range(3)]


def raider(number, place, tick, owner):
    """A spearman who stands at the keep of a place from this tick on."""
    return (tick, (number, owner, stand_in.SPEARMAN, KEEPS[place][0] + 5, KEEPS[place][1]))


@pytest.fixture
def match(monkeypatch):
    """Gives start(questions, ...): her places 2 and 3 in a match under way, each with three monks at its keep. The work on a
    castle is `questions` questions to the game, one after the other: place 2 asks so many, place 3 none."""

    def start(questions, game=None, **more):
        game = game or Game(**more)
        said, notes, ended = [], {}, []

        def work(player, view, picture, seen):
            asked = questions if player.slot == 2 else 0
            for _question in range(asked):
                player.hands.where(3)
            if asked:
                ended.append(game.now)

        monkeypatch.setattr(run.Player, "work", work)

        def make(place, how, speak):
            notes[place] = stand_in.Notes()
            return run.Player(
                game,
                stand_in.TABLE,
                game.world,
                speak,
                slot=place,
                how=how,
                journal=notes[place],
                clock=game.seconds,
            )

        table = run.Seats(make, said.append, fresh=game.eye, clock=game.seconds)
        game.comes += guard(2, 30) + guard(3, 60)
        table.step(game.eye())  # she takes her places
        game.entries = (1, 1)
        for _taken_then_stock_then_a_look in range(3):
            game.now += 1
            table.step(game.eye())
        for log in [game.log, game.sent, said, ended] + [one.lines for one in notes.values()]:
            del log[:]
        return game, table, said, notes, ended

    return start


def test_her_fighters_get_their_orders_before_she_asks_anything_about_her_castle(match):
    game, table, said, notes, ended = match(questions=5)
    game.comes.append(raider(700, 2, game.now, owner=4))
    table.step(game.eye())
    assert game.attacks_of(2) and game.attacks_of(2)[0][0] < min(game.asked("gebaeude"))


def test_an_enemy_who_comes_while_she_is_at_work_on_her_castle_is_met_before_that_is_done(match):
    game, table, said, notes, ended = match(questions=40)
    comes = game.now + 50
    game.comes.append(raider(700, 2, comes, owner=4))
    table.step(game.eye())
    [(tick, units, target)] = game.attacks_of(2)
    # one of her three wins against him and loses nobody: the others keep their orders (army._answer)
    assert (units, target) == ([32], 700)
    # seen at the next look at her fighters: that is due GLANCE ticks after the one before, and takes a few questions
    assert comes < tick <= comes + run.GLANCE + 6 * QUESTION < ended[0]


def test_the_fighters_of_her_other_place_do_not_wait_for_it_either(match):
    game, table, said, notes, ended = match(questions=40)
    comes = game.now + 50
    game.comes.append(raider(700, 3, comes, owner=1))
    table.step(game.eye())
    [(tick, units, target), *_later] = game.attacks_of(3)
    assert (units, target) == ([62], 700)
    assert comes < tick <= comes + run.GLANCE + 6 * QUESTION < ended[0]
    # each place writes down what it does, at the tick at which it does it
    assert [o["units"] for o in stand_in.orders(notes[3], "attack")] == [[62]]
    assert stand_in.orders(notes[2], "attack") == []


def test_short_work_is_not_interrupted(match):
    game, table, said, notes, ended = match(questions=3)
    table.step(game.eye())
    assert len(game.asked("lagebild", 2)) == len(game.asked("lagebild", 3)) == 1


def test_a_look_itself_asks_for_the_lists_once(match):
    game, table, said, notes, ended = match(questions=0)
    for looks in (1, 2):
        game.now += 10 * run.GLANCE
        table.step(game.eye())
        assert len(game.asked("lagebild", 2)) == len(game.asked("lagebild", 3)) == looks


def test_a_place_without_fighters_is_not_looked_at_in_between(match):
    game, table, said, notes, ended = match(questions=40)
    game.comes[:] = guard(3, 60)
    table.players[2].snapshot_ticks = 1  # its record wants the lists at every look of its own
    table.step(game.eye())
    assert len(game.asked("lagebild", 2)) == 1
    assert len(game.asked("lagebild", 3)) > 2


def test_a_place_that_has_not_come_back_into_the_match_is_not_looked_at_in_between(match):
    game, table, said, notes, ended = match(questions=40)
    table.players[3].leave()
    table.players[2].step(game.eye())
    assert game.asked("lagebild", 3) == [] and len(game.asked("lagebild", 2)) > 2


def test_what_she_has_seen_in_between_is_in_her_record_and_the_next_look_counts_on_from_it(match):
    game, table, said, notes, ended = match(questions=40)
    player, began = table.players[2], game.now
    player.snapshot_ticks = 1
    player.step(game.eye())
    assert len(notes[2].of("snapshot")) == len(game.asked("lagebild", 2)) > 2
    # an older save, but of a tick later than the one this look began at
    assert player.load_seen(dict(game.eye(), tick=began + run.GLANCE))


@pytest.mark.parametrize(
    "change",
    [
        {"view": 3},  # a menu
        {"tick": 5},  # an older save of this match was loaded
        {"seed": stand_in.OTHER_SEED},  # another match
        {"seats_kept": 1},  # the eye put her seat back: the match was loaded
        {"buildings": {}},  # her keep is gone
    ],
)
def test_what_is_not_her_match_any_more_is_left_to_her_next_look(match, change):
    game, table, said, notes, ended = match(questions=40)
    now = game.eye()
    game.shows = dict(
        now, tick=now["tick"] + 200, **{k: v for k, v in change.items() if k != "tick"}
    )
    game.shows["tick"] = change.get("tick", game.shows["tick"])
    table.players[2].step(now)
    assert len(game.asked("lagebild")) == 1  # the look itself


def between_looks(match):
    """How long her castle was worked on between two turns at her fighters, one after the other. A list of everything takes 50 ticks
    here, and a turn is a list for either place: that is longer than GLANCE, and she would never build again."""
    game, table, said, notes, ended = match(questions=60, slow={"lagebild": 50})
    table.players[2].step(game.eye())
    looks = [tick for tick, commands in game.log if "lagebild" in commands[0]]
    work = [tick for tick, commands in game.log if "gebaeude" in commands[0]]
    assert len(work) == 60
    turns = [tick for tick in looks[1:] if any(before < tick for before in work)]
    return [
        QUESTION * sum(before < tick < after for tick in work)
        for before, after in zip(turns[1::2], turns[2::2], strict=False)
    ]


def test_her_castle_gets_at_least_as_much_time_as_the_looks_at_her_fighters(match):
    assert all(worked >= 2 * 50 for worked in between_looks(match))


def test_while_men_of_hers_go_at_a_lord_her_castle_gets_a_quarter_of_that(match, monkeypatch):
    at_him = run.army.strike.Storming(10.0, 0.8, True, [(1, 1)])
    monkeypatch.setattr(run.army.strike.Strikes, "storms_at", lambda *_: {4: at_him})
    worked = between_looks(match)
    assert len(worked) > 1
    # and not less: whatever she builds goes on, a question longer at most than it should
    assert all(25 <= time <= 25 + 2 * QUESTION for time in worked)


def test_trouble_with_her_fighters_in_between_does_not_stop_the_work_and_is_said(
    match, monkeypatch
):
    game, table, said, notes, ended = match(questions=40)
    council = table.players[3].council

    def fails(picture):
        raise ValueError("a fault")

    monkeypatch.setattr(council, "decide", fails)
    table.players[2].step(game.eye())
    assert len(ended) == 1  # she did all of it
    assert [line for line in said if "a fault" in line] == [
        "Platz 3: Takt %s: Das ging nicht (ValueError: a fault). SamurAI versucht es mit den nächsten Ansichten wieder."
        % said[0].split("Takt ")[1].split(":")[0]
    ]


def test_a_fault_in_leading_her_fighters_does_not_keep_her_from_her_castle(match, monkeypatch):
    game, table, said, notes, ended = match(questions=5)
    player = table.players[2]

    def fails(picture):
        raise ValueError("a fault")

    monkeypatch.setattr(player.council, "decide", fails)
    with pytest.raises(ValueError, match="a fault"):  # said like any trouble of a view (Seats.step)
        player.step(game.eye())
    assert len(ended) == 1


def test_an_order_in_between_that_goes_in_without_her_stamp_stops_all_her_places(match):
    game, table, said, notes, ended = match(questions=40)
    game.comes.append(raider(700, 3, game.now + 50, owner=1))
    game.unstamped_orders = ("angriff",)
    table.step(game.eye())
    assert table.players[2].stopped and table.players[3].stopped
    assert len(game.attacks_of(3)) == 1 and ended == []


def test_a_warning_that_comes_with_the_lists_in_between_stops_all_her_places_too(
    match, monkeypatch
):
    # the bridge says it with whatever answer comes next: an order for units has gone in without her stamp
    game, table, said, notes, ended = match(questions=0)

    def work(player, view, picture, seen):
        game.late_warning = ("lagebild",)
        for _question in range(40):
            player.hands.where(3)
        ended.append(game.now)

    monkeypatch.setattr(run.Player, "work", work)
    table.step(game.eye())
    assert table.players[2].stopped and table.players[3].stopped and ended == []


@pytest.mark.parametrize("other_has_come_in", [True, False])
def test_when_her_first_order_goes_in_without_her_stamp_no_work_on_a_castle_of_hers_begins(
    match, monkeypatch, other_has_come_in
):
    game, table, said, notes, ended = match(questions=0)
    monkeypatch.setattr(run.Player, "work", lambda player, *_picture: ended.append(player.slot))
    game.comes.append(raider(700, 2, game.now, owner=4))
    game.unstamped_orders = ("angriff",)
    if not other_has_come_in:
        table.players[3].leave()  # it would begin the match anew, and not know of any halt
    table.step(game.eye())
    assert table.players[2].stopped and table.players[3].stopped and ended == []


def test_her_second_place_plays_by_what_the_eye_shows_when_its_turn_comes(match):
    game, table, said, notes, ended = match(questions=5)
    game.comes.append(raider(700, 3, 0, owner=1))
    began = game.now
    table.step(game.eye())
    assert stand_in.orders(notes[3], "attack")[0]["tick"] >= began + 5 * QUESTION


@pytest.mark.parametrize(
    "change",
    [
        None,  # the eye's file is just being swapped
        {"view": 3},  # a menu
        {"seed": stand_in.OTHER_SEED},  # another match
        {"tick": 5},  # an older save of this match was loaded
        {"players": []},  # none of her places is shown
    ],
)
def test_her_second_place_does_nothing_by_a_view_of_something_else(match, change):
    game, table, said, notes, ended = match(questions=5)
    game.comes.append(raider(700, 3, 0, owner=1))
    view = game.eye()
    table.fresh = lambda: None if change is None else dict(game.eye(), **change)
    table.step(view)
    assert len(ended) == 1 and game.attacks_of(3) == []
    table.fresh = game.eye
    table.step(game.eye())  # her next look tells what it is: still her match
    assert len(game.attacks_of(3)) == 1


@pytest.mark.parametrize("lists", [True, False])
def test_whom_she_recruits_is_reckoned_with_the_picture_her_fighters_were_led_by(
    match, monkeypatch, lists
):
    # a man the older picture of the look does not show may be on a strike by now: her council looks for him in it.
    # Without lists there is no newer picture
    game, table, said, notes, ended = match(questions=1)
    player, asked = table.players[2], []
    monkeypatch.setattr(player.council.strikes, "offer", lambda s: asked.append(s["tick"]))

    def work(self, view, picture, seen):
        game.silent["lagebild"] = 0 if lists else 9
        for _question in range(20):
            self.hands.where(3)
        self.muster(view, dict(picture, idle_peasants=0))

    monkeypatch.setattr(run.Player, "work", work)
    now = game.eye()
    player.step(now)
    assert asked and (asked[0] >= now["tick"] + run.GLANCE if lists else asked[0] == now["tick"])


def test_a_look_that_took_her_long_is_written_down_with_what_took_it(match):
    game, table, said, notes, ended = match(questions=40)
    table.players[2].step(game.eye())
    [slow] = [e for e in notes[2].of("event") if e["name"] == "slow_look"]
    # 41 questions of her own: her list and the 40 of her work; what her fighters took in between is told beside it
    assert slow["seconds"] == pytest.approx(41 * QUESTION / TICKS_A_SECOND, abs=0.02)
    assert (slow["questions"], slow["waited"]) == (41, slow["seconds"])
    assert slow["fighters"] == pytest.approx(
        (len(game.log) - 41) * QUESTION / TICKS_A_SECOND, abs=0.02
    )
    assert slow["parts"] == {"lists": 0.1}
    table.players[3].step(game.eye())
    assert "slow_look" not in notes[3].events()


def test_the_parts_of_a_look_are_added_up_without_the_looks_at_her_fighters_in_between(
    match, monkeypatch
):
    game, table, said, notes, ended = match(questions=0)

    def work(player, view, picture, seen):
        for part, questions in (("books", 20), ("market", 5), ("books", 20)):
            with player.part(part):
                for _question in range(questions):
                    player.hands.where(3)

    monkeypatch.setattr(run.Player, "work", work)
    table.players[2].step(game.eye())
    [slow] = [e for e in notes[2].of("event") if e["name"] == "slow_look"]
    assert slow["fighters"] > 0
    assert slow["parts"] == {"books": 40 * QUESTION / TICKS_A_SECOND, "market": 0.5, "lists": 0.1}


def test_whoever_comes_to_her_fire_while_she_builds_is_raised_before_that_is_done(
    match, monkeypatch
):
    mustered = []
    monkeypatch.setattr(
        run.Player,
        "muster",
        lambda player, view, _picture: mustered.append((player.slot, view["tick"])),
    )
    game, table, said, notes, ended = match(questions=40)
    began = game.now
    table.players[2].step(game.eye())
    assert mustered == []  # she has no post that could raise him
    monkeypatch.setattr(army, "POST_TYPE", 41)
    began = game.now
    table.players[2].step(game.eye())
    assert {place for place, _tick in mustered} == set(HERS)
    assert all(began < tick < ended[1] for _place, tick in mustered)


def test_while_she_raises_men_a_look_in_between_does_not_raise_the_same_ones(match, monkeypatch):
    raised = []

    def raises(player, view, picture):
        raised.append(player.slot)
        for _question in range(40 if player.slot == 2 else 0):
            player.hands.where(3)

    monkeypatch.setattr(run.Player, "raise_men", raises)
    game, table, said, notes, ended = match(questions=0)
    monkeypatch.setattr(army, "POST_TYPE", 41)
    monkeypatch.setattr(
        run.Player, "work", lambda player, view, picture, _seen: player.muster(view, picture)
    )
    table.players[2].step(game.eye())
    assert raised.count(2) == 1 and len(game.asked("lagebild", 2)) > 2
    assert 3 in raised  # her other place raises its own meanwhile
    assert not table.players[2].mustering


def test_a_view_missing_once_does_not_cost_her_castle_its_time(match):
    game, table, said, notes, ended = match(questions=300, slow={"lagebild": 50})
    eye, calls = table.fresh, []

    def fresh():
        calls.append(1)
        return None if len(calls) == 4 else eye()  # missing for the second place of a round

    table.fresh, began = fresh, game.now
    table.players[2].step(game.eye())
    assert 300 * QUESTION >= 0.45 * (game.now - began)


def test_opposing_storm_drift_does_not_starve_castle_after_storm_ends():
    """When two opposing seats drift out of phase due to a storm, castle work still gets ~50% share."""
    now = [0.0]

    class _StubPlayer:
        def __init__(self, slot):
            self.slot = slot
            self.stopped = False

        def glance(self, _view):
            now[0] += 0.5

    class _StubFront:
        def __init__(self, storms=False):
            self.storms = storms

    table = run.Seats(
        lambda slot, _how, _say: _StubPlayer(slot),
        lambda _msg: None,
        slot=2,
        fresh=lambda: {"tick": int(now[0] * 100)},
        clock=lambda: now[0],
    )
    table.seat(3, "told")
    table._team_of = {2: 1, 3: 2}
    table.fronts = {2: _StubFront(False), 3: _StubFront(True)}

    # Drift seats out of phase while seat 3 storms, then end the storm
    for step in range(40):
        if step == 10:
            table.fronts[3].storms = False
        now[0] += 0.05
        table.glance()

    # Measure castle share over 200 castle steps once both seats are calm (out of phase)
    began = now[0]
    castle_work = 0.0
    for _ in range(200):
        now[0] += 0.05
        castle_work += 0.05
        table.glance()
    elapsed = now[0] - began
    assert castle_work / elapsed >= 0.45, f"castle starved: {castle_work / elapsed:.2%}"


def test_four_seat_step_round_robin_never_starves_trailing_seats():
    """In 4-seat 2v2/FFA4 matches, `fresh()` returning None or `seats_kept` bumping mid-pass
    MUST resume at the next unserved seat rather than restarting at seat 2 and starving seat 5."""
    served = []

    class _StubPlayer:
        stopped = False

        def __init__(self, place):
            self.place = place

        def step(self, _view):
            served.append(self.place)

        def leave(self):
            pass

        def halt(self, *_args):
            self.stopped = True

    fresh_calls = [0]
    cur_tick = [1000]

    def flaky_fresh():
        fresh_calls[0] += 1
        # Simulate eye.json mid-swap None on every 3rd fresh() check (right before seat 5!)
        if fresh_calls[0] % 3 == 0:
            return None
        cur_tick[0] += 10
        return {
            "view": run.MATCH_VIEW,
            "seed": 42,
            "map": "Green Haven",
            "tick": cur_tick[0],
            "seats_kept": 4,
            "players": [
                {"slot": s, "team": 1 if s in (2, 3) else 2, "current_ai": 16} for s in (2, 3, 4, 5)
            ],
            "buildings": {f"{s}:41": 1 for s in (2, 3, 4, 5)},
        }

    table = run.Seats(
        lambda place, _how, _say: _StubPlayer(place),
        lambda _msg: None,
        also=(2, 3, 4, 5),
        fresh=flaky_fresh,
    )
    base_view = {
        "view": run.MATCH_VIEW,
        "seed": 42,
        "map": "Green Haven",
        "tick": 1000,
        "seats_kept": 4,
        "players": [
            {"slot": s, "team": 1 if s in (2, 3) else 2, "current_ai": 16} for s in (2, 3, 4, 5)
        ],
        "buildings": {f"{s}:41": 1 for s in (2, 3, 4, 5)},
    }
    # Step 1 runs seats 2, 3, 4 then breaks on fresh()==None before seat 5!
    table.step(base_view)
    assert served == [2, 3, 4]
    # Step 2 MUST resume at seat 5 first (zero starvation!), then continue round-robin!
    cur_tick[0] += 20
    table.step(dict(base_view, tick=cur_tick[0]))
    assert served[:4] == [2, 3, 4, 5]
    # Over 6 steps with persistent flaky fresh(), all 4 seats stay strictly balanced (max diff <= 1)
    for _ in range(4):
        cur_tick[0] += 20
        table.step(dict(base_view, tick=cur_tick[0]))
    counts = {s: served.count(s) for s in (2, 3, 4, 5)}
    assert min(counts.values()) >= 4
    assert max(counts.values()) - min(counts.values()) <= 1
