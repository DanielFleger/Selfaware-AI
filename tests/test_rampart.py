"""The ring of wall, moat and gate around her castle, as her starter plays it (ai/run.py, rampart): when it is planned, what she
orders, keeps and buys for it, and what changes once it is closed. When it is worth it is tested in tests/test_brain_mason.py,
where it runs in tests/test_brain_ring.py: the meadow of that file stands for the ground of the game, her door in its middle."""

import math

import pytest
import test_brain_ring as land
import test_run as stand_in

run = stand_in.run
mason, army, hands, W = run.mason, run.army, run.hands, run.works
ring = mason.ring
STONE, WOOD = mason.STONE, mason.WOOD
DOOR = land.spot(30, 30)
KEEP, HIS_KEEP = (DOOR[0] - 3, DOOR[1] - 7), land.spot(30, 58)  # her door lies so before her keep
HOUSE = (*land.spot(28, 25), 4)
SENDS = {"wall": 25, "moat": 21}  # the numbers of the game's commands
TICK = 5000

ARCHERS_HOME = 8  # source: own choice SAI 24.12.2026 - her archers at her keep in these castles


class Ground:
    """Stands in for the map of ways her places share (ai/brain/roads.py). What she orders comes about when the test says so."""

    def __init__(self):
        self.map, self.asked, self.silent = land.board(land.meadow())[0], [], False

    def lay(self):
        return self.map

    def again(self, sides, _ask):
        self.asked.append(sides)
        if self.silent:
            raise ValueError("no answer")


def threat(walkers=0, climbers=0, lasts=math.inf, income=10.0):
    return mason.Threat(walkers, climbers, lasts, income)


def picture(**more):
    """What her starter knows of her castle at this view, as far as the ring asks for it."""
    s = {
        "blind": False,
        "means": {"income": 1.0, "idle": 0, "fire": 16},
        "enemies": [1],
        "allies": [],
    }
    s.update(keeps={2: KEEP, 1: HIS_KEEP}, hostile={}, stone=200, wood=50, gold=0, tick=3000)
    s.update(
        goods={W.STONE: 200}, buildings={run.economy.MARKET_TYPE: 1}, positions={}, stood=set()
    )
    s.update(army={"melee": [], "ranged": [], "raiders": []}, home=KEEP)
    return dict(s, **more)


@pytest.fixture
def play(monkeypatch):
    """Her starter with her opening behind it on the meadow, where the game lets her build 20 tiles from her door; and with
    something to fear: an army that would cost her 3,000 gold. Around her keep alone there is no room for a ring (assassins_come)."""
    monkeypatch.setattr(ring, "REACH", {ring.SIZE: 20})
    p, said, notes, bridge, _world, _locked = stand_in.seated()
    p.roads, p.home, p.settled, p.feared, p.keep = Ground(), KEEP, True, threat(3000), {}
    p.no_close_ring = True
    monkeypatch.setattr(p, "threat", lambda _picture, _small=False: p.feared)
    monkeypatch.setattr(p, "ring_sites", lambda _seen, _small=False: [HOUSE])
    p.prices, p.buying = {W.STONE: 7, W.WOOD: 1}, {W.STONE: 14, W.WOOD: 4}

    class Play:
        player, lines, sent = p, said, bridge.sent
        bridge_, notes_ = bridge, notes

        @staticmethod
        def look(tick=TICK, **more):
            seen = picture(**more)
            p.rampart({"tick": tick}, seen, {"buildings": {}})
            return seen

        @classmethod
        def begun(cls, **more):
            """Her ring is planned, and she looks at it for the first time."""
            cls.look()
            p.mason._thread.join()
            return cls.look(TICK + mason.EVERY, **more)

        @staticmethod
        def orders(verb=None):
            return [
                (o["verb"], o["number"], o["answer"])
                for o in notes.of("order")
                if verb in (None, o["verb"])
            ]

        @staticmethod
        def events(name):
            return [e for e in notes.of("event") if e["name"] == name]

        @staticmethod
        def walls():
            commands = [c["spielbefehl"] for c in bridge.sent if "spielbefehl" in c]
            return [c["werte"] for c in commands if c["nr"] == SENDS["wall"]]

    return Play


def crew(count=8):
    """So many slaves of hers at home with nothing to do."""
    slaves = list(range(700, 700 + count))
    return {
        "army": {"melee": [], "ranged": [], "raiders": slaves},
        "positions": dict.fromkeys(slaves, (KEEP[0] + 3, KEEP[1] + 9)),
        "at_ease": set(slaves),
        "goes": {},
        "threats": {},
    }


# --- when it is planned ---


@pytest.mark.parametrize(
    "why", ["nothing to fear", "her opening", "no list", "no prices", "no map", "blind"]
)
def test_no_ring_is_planned_while_there_is_nothing_to_fear_or_nothing_to_plan_with(why, play):
    p, seen, more = play.player, {"buildings": {}}, {}
    if why == "nothing to fear":
        p.feared = threat(80, lasts=2000)  # not even the gate is worth it
    elif why == "her opening":
        p.settled = False
    elif why == "no list":
        seen = None
    elif why == "no prices":
        p.prices = None
    elif why == "no map":
        p.roads.map = None
    else:
        more = {"blind": True}
    p.rampart({"tick": TICK}, picture(**more), seen)
    assert not p.mason.asked and play.sent == [] and play.lines == []


def test_her_ring_is_planned_beside_her_looks_and_begun_at_a_later_one(play):
    play.look()
    p = play.player
    assert p.mason.asked and play.orders() == []
    p.mason._thread.join()
    play.look(TICK + 1, **crew())  # as soon as it is planned
    walls = mason.takes(p.ring_work.lay)[STONE]
    ((_, laid, _), (_, marked, _)) = play.orders()
    assert play.orders() == [("lay", laid, "queued"), ("mark", marked, "queued")]
    assert laid == len(p.ring_work.lay) and marked > 0 and p.ring_work.men > 8
    gate = p.mason.ring.gate
    builds = [c["baue"] for c in play.sent if "baue" in c]
    corners = [corner for _type, _kind, corner in gate.buildings()]
    assert [(b["x"], b["y"]) for b in builds] == corners and len(builds) == 2
    assert {b["groesse"] for b in builds} == {ring.SIDE}
    assert play.walls() and all(values[4] in (25, 46) for values in play.walls())
    (event,) = play.events("ring_begun")
    assert event["gate"] == [list(gate.front), gate.out, 1]
    assert (event["line"], event["moat"]) == (len(p.mason.ring.line), len(p.mason.ring.strip))
    (line,) = [line for line in play.lines if "legt einen Ring um ihre Burg" in line]
    assert "das Tor mit Zugbrücke bei (%d,%d)" % gate.front in line
    assert "Männer für 3000 Gold gegen ein Heer" in line
    assert ("%.1f" % walls).replace(".", ",") + " Stein und %d Sklaven" % p.ring_work.men in line


def test_a_ring_not_worth_it_yet_is_looked_at_only_so_often(play):
    play.look()
    p = play.player
    p.mason._thread.join()
    enough, p.feared = p.feared, threat()
    play.look(TICK + 1, **crew())
    p.feared = enough
    play.look(TICK + mason.EVERY, **crew())
    assert play.orders() == []
    play.look(TICK + 1 + mason.MONTH, **crew())
    assert play.orders()


def test_a_plan_that_comes_to_nothing_is_told_once_and_she_plays_on(play, monkeypatch):
    monkeypatch.setattr(ring, "plan", lambda *_some: None)
    play.begun()
    play.look(TICK + 2 * mason.MONTH)
    assert len(play.events("ring_impossible")) == 1 and play.orders() == []
    assert ["baut sie keinen Ring: Für ein Tor ist kein Platz" in line for line in play.lines] == [
        True
    ]


def test_a_mistake_in_the_plan_is_told_as_one(play, monkeypatch):
    def breaks(*_some):
        raise KeyError("a tile")

    monkeypatch.setattr(ring, "plan", breaks)
    play.begun()
    assert ["der Plan ging nicht (KeyError: 'a tile')" in line for line in play.lines] == [True]


def test_after_a_restart_the_ring_is_planned_with_the_gate_her_record_names(play):
    play.begun(**crew())
    p, gate = play.player, play.player.mason.ring.gate
    (event,) = play.events("ring_begun")
    p.recall_ground({"ring_begun": event})
    p.ring_tick, p.feared = None, threat()  # whatever there is to fear by now
    assert p.mason.begun and not p.mason.ring
    play.look(TICK + 900)
    p.mason._thread.join()
    play.look(TICK + 900 + mason.EVERY)
    assert p.mason.ring.gate == gate and len(play.events("ring_begun")) == 1


def assassins_come(play, number=40, **more):
    """A picture in which so many assassins can come at her lord, and 9,000 gold is at stake with him; the ring around her keep alone
    has room and comes first."""
    play.player.no_close_ring = False
    play.player.feared = threat()._replace(lord=9000.0)
    his = {1: army.guard.aims.Unseen(number, 0)}
    lord = {"own_lord": (DOOR, army.FIGHT["health"][army.LORD]), "home_kinds": {}}
    return dict(crew(), his_assassins=his, teams={2: 1, 1: 2}, stake=9000, **lord, **more)


@pytest.mark.parametrize("market", [1, 0])
def test_nobody_digs_for_a_gate_whose_stone_she_can_not_buy(play, market):
    stands = {run.economy.MARKET_TYPE: 1} if market else {}
    s = assassins_come(play, stone=0, wood=50, gold=1000, goods={W.STONE: 0}, buildings=stands)
    play.look(**s)
    p = play.player
    p.mason._thread.join()
    p.buying = {W.STONE: 14, W.WOOD: 4}
    for n in range(3):
        play.look(TICK + 1 + n * mason.EVERY, **s)
    assert (bool(p.ring_work.men), p.mason.begun) == (bool(market), bool(market))


def test_she_does_not_give_a_tile_of_her_moat_up_while_an_enemy_stands_there(play):
    s = assassins_come(play)
    play.look(**s)
    p = play.player
    p.mason._thread.join()
    asked, real = [], p.mason.strokes
    p.mason.strokes = lambda m, men, near: asked.append(near) or real(m, men, near)
    there = land.spot(30, 30)
    play.look(TICK + mason.EVERY, **dict(s, hostile={900: there}))
    (near,) = asked
    assert near(there) and not near((there[0] + mason.NEAR + 1, there[1]))


def test_against_assassins_the_ring_around_her_keep_comes_first_and_says_what_is_at_stake(play):
    s = assassins_come(play)
    play.look(**s)
    p = play.player
    assert p.mason.small
    p.mason._thread.join()
    play.look(TICK + mason.EVERY, **s)
    (event,) = play.events("ring_begun")
    assert event["small"] == 1 and event["worth"] == 9000
    (line,) = [
        line
        for line in play.lines
        if "legt einen kleinen Ring um Bergfried, Lord und Lagerfeuer" in line
    ]
    assert (
        "Fällt ihr Lord, verliert sie bis dahin im Schnitt 9000 Gold" in line
        and "niedrige Mauer" not in line
    )
    # the moat first: against assassins no low wall is worth its stone, and her diggers hear of the ring, not of a raid
    assert ("lay", len(p.ring_work.lay), "queued") in play.orders() and play.orders("mark")
    p.raid_size = 5
    assert (p.moat().men, p.moat().kept) == (p.ring_work.men, 0) and p.ring_work.men >= 8
    p.recall_ground({"ring_begun": event})
    assert p.mason.small and p.mason.begun  # and so it is after a restart


def test_around_her_keep_they_dig_while_the_stone_for_the_gate_is_on_its_way(play):
    s = assassins_come(play, stone=0, wood=50, gold=1000)
    play.look(**s)
    p = play.player
    p.mason._thread.join()
    p.buying = {}  # nobody sells her stone: without a gate no ring
    play.look(TICK + 1, **s)
    assert play.orders() == [] and not p.mason.begun
    p.buying = {W.STONE: 14, W.WOOD: 4}
    play.look(TICK + 1 + mason.MONTH, **s)
    assert p.ring_work.lack[STONE] >= ring.GATE_STONE
    assert play.orders("mark") and p.mason.begun and p.moat().men == p.ring_work.men > 0


def test_the_ring_around_her_keep_is_dug_before_the_moat_of_her_granary(play):
    p = play.player
    p.stores = [land.spot(20, 26)]
    s = dict(
        assassins_come(play), **crew(0)
    )  # no slave waits for a raid: he would keep her from the granary's moat as well
    play.look(**s)
    p.granary_moat({"tick": TICK}, picture(**s))
    assert p.water is None  # her plan is still being made
    p.mason._thread.join()
    play.look(TICK + 1, **s)
    p.granary_moat({"tick": TICK + 1}, picture(**s))
    assert p.ring_work.men and p.water is None
    p.ring_work = p.ring_work._replace(men=0)  # it is dug
    p.granary_moat({"tick": TICK + 2}, picture(**s))
    assert p.water is not None


def test_the_small_ring_is_planned_before_anybody_can_come_and_begun_when_it_is_worth_it(play):
    s = assassins_come(play, number=0)
    play.player.feared = threat()  # nobody has raised an assassin yet
    play.look(**s)
    p = play.player
    assert p.mason.small and p.mason.asked
    p.mason._thread.join()
    play.look(TICK + mason.EVERY, **s)
    assert play.orders() == [] and p.mason.takes(ring.tile_of(min(p.mason.ring.line)), 1)
    # she keeps the stone for what the moat cannot do without, not for the low wall
    first, whole = (
        mason.takes(parts)[STONE]
        for parts in (p.mason.at_first(p.roads.map), p.mason.ring.parts(p.roads.map))
    )
    assert first <= p.ring_stone < first + 1 < whole
    p.feared = threat()._replace(lord=9000.0)
    play.look(TICK + mason.EVERY + mason.MONTH, **s)
    assert [event["small"] for event in play.events("ring_begun")] == [1]


def test_a_house_without_another_place_gets_the_ground_kept_for_a_small_ring_not_begun(
    play, monkeypatch
):
    p, hovel = play.player, run.growth.HOVEL
    p.no_close_ring = False
    play.player.feared = threat()  # nothing makes it worth beginning yet
    play.look(**crew())
    p.mason._thread.join()
    play.look(TICK + mason.EVERY, **crew())
    assert p.mason.small and p.mason.ring and not p.mason.begun
    on_it = ring.tile_of(min(p.mason.ring.line))
    free = [on_it]

    def place(_building, _around, _bad, _reach, fits, _known=None):
        return next((spot for spot in free if fits is None or fits(spot)), None)

    monkeypatch.setattr(p.hands, "place", place)
    assert p.nearest_place(TICK, hovel)[0] == on_it
    # with another place she keeps off it
    beside = next(
        (x, y)
        for x in range(KEEP[0] + 60, KEEP[0] + 90)
        for y in range(KEEP[1], KEEP[1] + 30)
        if p.allowed(hovel)((x, y))
    )
    free.append(beside)
    assert p.nearest_place(TICK, hovel)[0] == beside
    # and a ring she has begun gives nothing away
    free.remove(beside)
    p.mason.begun = True
    assert p.nearest_place(TICK, hovel)[0] is None


def test_against_an_army_without_assassins_the_ring_around_her_keep_comes_first_too(play):
    p = play.player
    p.no_close_ring = False
    play.look(**crew())
    p.mason._thread.join()
    play.look(TICK + mason.EVERY, **crew())
    assert p.mason.small and [event["small"] for event in play.events("ring_begun")] == [1]


def test_with_no_enemy_left_no_ring_is_planned_around_her_keep(play):
    play.player.no_close_ring, play.player.feared = False, threat()
    play.look(enemies=[], keeps={2: KEEP})
    assert not play.player.mason.asked


def test_without_room_for_the_small_ring_the_large_one_is_planned(play, monkeypatch):
    monkeypatch.setattr(mason, "planned_close", lambda *_some: None)
    s = assassins_come(play)
    play.look(**s)
    p = play.player
    p.mason._thread.join()
    play.look(TICK + mason.EVERY, **s)
    assert ["Um Bergfried und Lord allein baut sie keinen Ring" in line for line in play.lines] == [
        True
    ]
    p.feared = threat(3000)
    play.look(TICK + mason.EVERY + mason.MONTH, **s)
    assert p.mason.asked and not p.mason.small
    p.mason._thread.join()
    play.look(TICK + 2 * mason.EVERY + mason.MONTH, **s)
    assert [event["small"] for event in play.events("ring_begun")] == [0]


# --- what is ordered ---


def test_only_what_she_can_pay_is_ordered_and_nothing_where_an_enemy_stands(play):
    play.begun(**crew(), stone=10, wood=0)
    facing = play.player.mason.ring.gate.out % 4
    assert [c["baue"]["mapper"] for c in play.sent if "baue" in c] == [ring.GATE[facing][0]]
    assert play.walls() == []
    del play.sent[:]
    around = {900 + i: tile for i, tile in enumerate(ring.course((180, 180), (225, 180)))}
    around.update({950 + i: tile for i, tile in enumerate(ring.course((180, 225), (225, 225)))})
    play.look(TICK + 2 * mason.EVERY, **crew(), hostile=around)
    near = [w for w in play.walls() if min(abs(w[1] - 180), abs(w[1] - 225)) <= mason.NEAR]
    assert near == []


def test_the_stone_her_granary_needs_goes_there_first(play):
    play.player.keep[W.STONE] = 195
    play.begun(**crew())
    assert [c for c in play.sent if "baue" in c] == [] == play.walls()


def test_a_ring_whose_ground_the_game_does_not_show_is_left_alone(play):
    play.look()
    play.player.mason._thread.join()
    play.player.roads.silent = True
    play.look(TICK + mason.EVERY, **crew())
    assert play.orders() == [] and len(play.events("ways_unknown")) == 1
    assert play.player.roads.asked == [play.player.mason.sides()]


def test_when_an_order_goes_in_without_her_stamp_she_stops(play):
    play.bridge_.unstamped_orders = ("spielbefehl",)
    play.begun(**crew())
    assert play.player.stopped and play.orders()[0][2] == "not_stamped"
    assert len(play.orders()) == 1


def test_a_plan_is_begun_although_her_town_has_grown_meanwhile(play, monkeypatch):
    play.look()
    p = play.player
    p.mason._thread.join()
    monkeypatch.setattr(
        p, "ring_sites", lambda _seen, _small=False: [HOUSE, (*land.spot(14, 14), 4)]
    )
    play.look(TICK + mason.EVERY, **crew())
    assert play.orders() and len(play.events("ring_begun")) == 1


def test_a_plan_she_could_not_begin_at_once_is_made_anew_when_her_town_has_outgrown_it(
    play, monkeypatch
):
    play.begun(stone=0, wood=0)  # nothing to lay it with, nobody to dig
    p = play.player
    first = p.mason.ring
    assert play.orders() == [] and first
    assert (
        p.ring_work.lay and p.ring_work.men == 0
    )  # and nobody digs before its first part is paid for
    monkeypatch.setattr(
        p, "ring_sites", lambda _seen, _small=False: [HOUSE, (*land.spot(14, 14), 4)]
    )
    monkeypatch.setitem(p.__dict__, "ring_tick", None)
    play.look(TICK + mason.EVERY, **crew())
    assert play.orders() == [] and p.mason.planning() or p.mason._found is not first
    p.mason._thread.join()
    assert not p.mason.ring  # not the old one any more
    play.look(TICK + 2 * mason.EVERY, **crew())
    assert play.orders() and len(p.mason.ring.line) > len(first.line)


def houses(*rows):
    """A list of buildings: (owner, type, x, y, how it burns) each."""
    columns = ["number", "owner", "type", "x", "y", "fire"]
    return {"columns": columns, "rows": [[nr, *row] for nr, row in enumerate(rows)]}


def test_which_of_her_houses_raids_have_cost_her_and_how(monkeypatch):
    p, *_rest = stand_in.seated()
    p.stood, p.raided, me = {}, [], p.slot
    hovel, granary, hut = (p.types[c] for c in ("BT_HOVEL", "BT_GRANARY", run.growth.HUT))
    stands = [(me, hovel, 10, 10, 0), (me, granary, 20, 10, 0), (me, p.pile_type, 30, 10, 0)]
    p.losses(
        100, houses(*stands, (me, hovel, 40, 10, 3), (me, hut, 50, 10, 0), (1, hovel, 60, 10, 0))
    )
    assert p.raided == []
    # a hovel that burned, a hut nobody had lit, her stockpile, which she moves herself, and a house of somebody else
    p.losses(200, houses(*stands[:2]))
    assert sorted(p.raided) == sorted([(200, hovel, True), (200, hut, False)])
    p.losses(300, houses(*stands[:2]))
    assert len(p.raided) == 2


def test_raids_of_late_go_on_costing_her_what_they_did_where_her_ring_would_go(monkeypatch):
    p, *_rest = stand_in.seated()
    monkeypatch.setattr(army, "watch_need", lambda s: (0, 1, 0))
    monkeypatch.setattr(army.guard, "can_come", lambda _picture: (1, 0))
    p.open_needs, worth = [], run.raid.WORTH
    hovel, market, hut = (p.types[c] for c in ("BT_HOVEL", "BT_MARKETPLACE", run.growth.HUT))
    now = 5000
    p.raided = [
        (now - run.RAIDS_COUNT, market, False),  # that is too long ago
        (now - 100, hovel, True),
        (now - 50, market, False),
        (now - 50, hut, False),  # her ring does not go around her huts
    ]
    found = p.threat(picture(tick=now))
    assert found.burnt == pytest.approx(worth[hovel] / run.RAIDS_COUNT)
    assert found.torn == pytest.approx(worth[market] / run.RAIDS_COUNT)


def test_what_her_ring_goes_around_is_everything_of_hers_but_her_huts_and_her_quarries(monkeypatch):
    p, *_rest = stand_in.seated()
    types = p.types
    p.corners = {
        types["BT_GRANARY"]: [(150, 150)],
        types["BT_HOVEL"]: [(160, 150)],
        types[run.growth.HUT]: [(190, 190)],
        types[W.QUARRY]: [(195, 190)],
        41: [KEEP],
    }
    p.orders = [
        {"code": "BT_HOVEL", "place": (164, 150)},
        {"code": run.growth.HUT, "place": (99, 99)},
    ]
    p.fields, p.pile_next = [(170, 150)], (140, 150)
    p.shop_plan = stand_in.types.SimpleNamespace(places=[(145, 160)])
    sites = p.ring_sites(None)
    side = {code: p.table[code]["b"] for code in ("BT_GRANARY", "BT_HOVEL", "BT_APPLEFARM")}
    assert sorted(sites) == sorted(
        [
            (150, 150, side["BT_GRANARY"]),
            (160, 150, side["BT_HOVEL"]),
            (164, 150, side["BT_HOVEL"]),
            (170, 150, side["BT_APPLEFARM"]),
            (140, 150, run.ground.STOCKPILE_SIDE),
            (145, 160, run.shops.SIDE),
        ]
    )


# --- the stone she lacks ---


def buys(play):
    return [c for c in play.notes_.of("order") if c["verb"] == "buy"]


def test_what_her_ring_lacks_is_bought_as_far_as_her_gold_goes(play):
    play.begun(**crew(), stone=10, gold=army.GOLD_RESERVE + 14 * 5 * 2 + 69)
    (order,) = buys(play)
    assert (order["ware"], order["number"], order["purpose"]) == (W.STONE, 10, "castle")
    p = play.player
    assert p.bought[W.STONE] == 10 and p.awaited[W.STONE] == (200, TICK + mason.EVERY, 10)
    assert [line for line in play.lines if "kauft 10 Stein am Markt (14 Gold das Stück)" in line]
    # what is on its way is waited for
    play.look(TICK + 2 * mason.EVERY, **crew(), stone=10, gold=5000)
    assert len(buys(play)) == 1


def test_she_buys_no_more_than_her_ring_lacks_and_no_more_than_her_stockpile_holds(play):
    play.begun(**crew(), stone=10, gold=9999)
    p = play.player
    lacks = p.ring_work.lack[STONE]
    (order,) = buys(play)
    assert lacks <= order["number"] < lacks + run.economy.LOT
    p.awaited, p.slots = {}, [(W.STONE, 40, 48, (0, 0)), (W.WOOD, 48, 48, (0, 0))]
    play.look(TICK + 2 * mason.EVERY, **crew(), stone=10, gold=9999)
    assert buys(play)[1]["number"] == 5  # eight pieces find room


@pytest.mark.parametrize("why", ["dear", "her men", "her strike", "no market", "refused before"])
def test_she_buys_no_stone_when_it_is_not_worth_it_or_the_gold_is_needed_elsewhere(why, play):
    p, gold, more = play.player, army.GOLD_RESERVE + 500, {}
    if why == "dear":
        p.buying = {W.STONE: 400, W.WOOD: 4}
    elif why == "her men":
        p.open_needs = [{"purpose": "defence", "unit_type": army.ARAB_SWORDSMAN, "missing": 6}]
    elif why == "her strike":
        p.open_needs = [{"purpose": "strike", "unit_type": army.ASSASSIN, "missing": 8}]
        storm = army.strike.aims.Aim(1, "lord", 8, 99999.0, 2000.0, chance=1.0)
        p.council.strikes.planned = (TICK, frozenset(), army.strike.aims.Plan(None, storm, 8, 0.0))
    elif why == "no market":
        more = {"buildings": {}}
    else:
        p.shut[W.STONE] = (TICK + mason.EVERY) // run.economy.MONTH_TICKS
    play.begun(**crew(), stone=10, gold=gold, **more)
    assert buys(play) == [] and p.ring_work.lay


def test_a_strike_that_brings_less_for_its_gold_does_not_keep_her_from_buying(play):
    p = play.player
    p.open_needs = [{"purpose": "strike", "unit_type": army.ASSASSIN, "missing": 8}]
    raid = army.strike.aims.Aim(1, "houses", 8, 1.0, 2000.0)
    p.council.strikes.planned = (TICK, frozenset(), army.strike.aims.Plan(None, raid, 8, 0.0))
    play.begun(**crew(), stone=10, gold=army.GOLD_RESERVE + 500)
    assert buys(play)


def test_a_purchase_the_market_does_not_take_is_tried_again_only_the_next_month(play):
    play.bridge_.not_taken = {"spielbefehl": 99}
    play.begun(**crew(), stone=0, gold=9999)
    assert [o["answer"] for o in buys(play)] == ["refused"]
    play.look(TICK + mason.EVERY + 100, **crew(), stone=0, gold=9999)
    assert len(buys(play)) == 1 and play.player.shut[W.STONE] == (TICK + mason.EVERY) // 800


# --- once it stands ---


def built(play):
    """The look at which all of her ring stands, the moat dug."""
    p = play.player
    p.roads.map = land.moated(land.finished(p.roads.map, p.mason.ring), p.mason.ring)
    play.look(p.ring_tick + mason.EVERY, **crew())
    return p


def test_when_it_is_closed_and_when_it_has_a_gap_again_she_says_so_once(play):
    play.begun(**crew())
    p, bare = play.player, play.player.roads.map
    built(play)
    (closed,) = play.events("ring_closed")
    assert (closed["ticks"], closed["climbs"]) == (sum(mason.HOLDS.values()), 0)
    assert len([line for line in play.lines if "Der Ring um ihre Burg ist zu." in line]) == 1
    assert (p.ring_work.lay, p.ring_work.men) == ([], 0)
    sent = len(play.sent)
    play.look(p.ring_tick + mason.EVERY, **crew())
    assert len(p.roads.asked) == 2  # a ring that is closed is looked at once a month
    play.look(p.ring_tick + mason.MONTH, **crew())
    assert len(p.roads.asked) == 3 and len(play.events("ring_closed")) == 1
    assert play.sent[sent:] == []
    p.roads.map = bare
    play.look(p.ring_tick + mason.MONTH, **crew())
    assert len(play.events("ring_open")) == 1 and play.orders()[-1][0] == "lay"
    assert len([line for line in play.lines if "hat eine Lücke" in line]) == 1


def test_a_wall_without_its_moat_stops_an_army_and_no_assassin(play):
    play.begun(**crew())
    p = play.player
    kinds = ("wall", "gate", "bridge", "moat")
    p.roads.map = land.finished(p.roads.map, p.mason.ring, kinds)
    play.look(p.ring_tick + mason.EVERY, **crew())
    (closed,) = play.events("ring_closed")
    assert (closed["ticks"], closed["climbs"]) == (mason.HOLDS["wall"], 1)
    assert [line for line in play.lines if "Meuchelmörder klettern aber noch hinüber" in line]
    assert not p.mason.shut


def test_no_man_has_to_stand_beside_her_lord_while_her_ring_is_closed(monkeypatch):
    monkeypatch.setattr(army.guard, "wanted", lambda _picture: (1, 14, 5))
    p, _said, _notes, _bridge, world, _locked = stand_in.seated()
    for look, since in enumerate((None, 30, 30 - mason.INSIDE)):
        p.mason.since = since
        p.step(stand_in.scene(30 + 30 * look, world, stand_in.monks(1)))
        assert p.pictured["lord_guard"] == (None if look == 2 else (1, 14, 5))


def test_what_holds_an_army_up_frees_the_gold_she_earns_meanwhile():
    p, *_rest = stand_in.seated()
    p.open_needs, p.coming, p.chest_seen = [], {}, 0
    seen = {"blind": False, "gold": 5000, "means": {"income": 0.5}, "torches": []}
    chest = 900
    patch = pytest.MonkeyPatch()
    patch.setattr(army, "watch_chest", lambda _picture: chest)
    try:
        for holds, free in ((0, 0), (1000, 500), (99999, chest)):
            p.mason.holds = holds
            assert p.gold_to_spare(seen) == 5000 - army.GOLD_RESERVE - chest + free
    finally:
        patch.undo()


def test_the_stone_of_her_start_is_kept_for_the_ring_around_her_keep():
    p, _said, _notes, bridge, world, _locked = stand_in.seated()
    more = {"buildings": stand_in.MARKET, "wares": {W.STONE: 20}}
    p.close_ring = lambda _picture: True
    p.step(stand_in.scene(3, world, **more))
    assert bridge.sales() == []
    p.close_ring = lambda _picture: False  # there is no room for one, or no enemy
    p.step(stand_in.scene(4, world, **more))
    assert bridge.sales() == [W.STONE]


def test_the_ring_around_her_keep_does_not_wait_for_her_opening(play):
    s = assassins_come(play)
    play.player.settled = False
    play.look(**s)
    assert play.player.mason.small and play.player.mason.asked


def test_the_stone_for_her_ring_is_not_sold():
    p, _said, notes, bridge, world, _locked = stand_in.seated()
    p.ring_work = mason.Work([], {STONE: 32.25, WOOD: 10}, {STONE: 0, WOOD: 0}, 0, 90.0)
    p.ring_tick, p.no_close_ring = 3, True
    more = {"buildings": stand_in.MARKET}
    p.step(stand_in.scene(3, world, wares={W.STONE: 40}, **more))
    assert bridge.sales() == []  # with 33 kept seven are left, and eight belong to her granary
    p.step(stand_in.scene(4, world, wares={W.STONE: 46}, **more))
    assert bridge.sales() == [W.STONE]


def test_no_house_is_built_on_the_ground_of_a_ring_she_has_begun(play):
    play.begun(**crew())
    p = play.player
    on_it = ring.tile_of(min(p.mason.ring.taken))
    fits = p.allowed("BT_HOVEL")
    assert not fits(on_it) and fits((on_it[0] + 60, on_it[1]))
    p.mason.begun = False
    unlaid = p.allowed("BT_HOVEL")
    assert unlaid is None or unlaid(on_it)


# --- who digs ---


def test_her_slaves_hear_where_to_dig_and_it_goes_into_the_record(play):
    play.begun(**crew(3))
    p = play.player
    moat = p.moat()
    assert (moat.men, moat.kept) == (p.ring_work.men, p.raid_size) and moat.men > 3
    at = {nr: (DOOR[0], DOOR[1] + n) for n, nr in enumerate((700, 701, 702))}
    told = moat.spades(at, [])
    marked = {c for c in p.mason.ring.strip if p.roads.map.logic[c] & ring.PLANNED}
    assert {nr for who in told.values() for nr in who} == set(at)
    assert {run.mason.cell(tile) for tile in told} <= marked
    assert moat.spades({}, []) == {}
    del play.sent[:]
    order = {"verb": "dig", "mode": "dig", "units": [700, 701], "to": (190, 180)}
    p.hand_on(TICK, [dict(order, because={"reason": "digs_moat", "place": 2})], at)
    ((sent,),) = [play.sent]
    assert sent["angriff"] == {"einheiten": [700, 701], "graben": [190, 180]}
    (noted,) = [o for o in play.notes_.of("order") if o["verb"] == "dig"]
    assert (noted["units"], noted["to"], noted["answer"]) == ([700, 701], [190, 180], "queued")


@pytest.mark.parametrize(
    "fire",
    [0, 3, army.SPARE + 4],
)
def test_everybody_at_her_fire_can_dig_and_nobody_who_has_yet_to_come(fire, play, monkeypatch):
    """Those who come later are asked when they are there: in her opening they would all have dug (the checker of 30.12.2026)."""
    p, asked = play.player, []
    choose = p.mason.choose
    monkeypatch.setattr(p.mason, "choose", lambda *told: asked.append(told[6]) or choose(*told))
    play.begun(means={"income": 1.0, "idle": 0, "fire": fire}, **crew(3))
    assert asked == [fire]
    assert p.ring_work.men == 3 if not fire else p.ring_work.men > 3


def test_people_whose_work_brings_more_than_the_ring_do_not_dig(play):
    p = play.player
    # who digs is missing at a workplace that waits for him, and never comes back to it
    dear = {"income": 1.0, "idle": 0, "fire": 9, "open": 9, "jobs": 10.0}
    play.begun(means=dear, **crew(3))
    assert p.ring_work.men == 3


def test_without_work_at_the_ring_there_is_nothing_to_dig(play):
    p = play.player
    assert p.moat() is None
    p.ring_work = mason.Work([], {}, {}, 0, 0.0)
    assert p.moat() is None
    p.ring_work, p.roads.map = p.ring_work._replace(men=4), None
    assert p.moat() is None


def test_she_raises_the_slaves_the_moat_is_worth():
    p, said, _notes, bridge, world, _locked = stand_in.seated()
    p.ring_work = mason.Work([], {STONE: 0, WOOD: 0}, {STONE: 0, WOOD: 0}, 9, 90.0)
    p.ring_tick = 3
    guard = stand_in.archers(ARCHERS_HOME)
    more = {"gold": 1000, "buildings": dict(stand_in.AFTER_OPENING), "workers": stand_in.STAFF}
    p.step(stand_in.scene(3, world, guard, peasants=army.WAVE, **more))
    (need,) = [need for need in p.open_needs if need["purpose"] == "moat"]
    assert (need["unit_type"], need["size"], need["missing"]) == (army.SLAVE, 9, 9)
    assert [c["werbe"]["typ"] for c in bridge.sent if "werbe" in c] == [army.SLAVE] * army.WAVE
    assert [line for line in said if "Zweck: einen Graben an ihrer Burg ausheben" in line]


# --- what there is to fear ---


def test_what_her_castle_has_to_fear_is_the_price_of_the_men_she_lacks(monkeypatch):
    p, *_rest = stand_in.seated()
    monkeypatch.setattr(army, "watch_need", lambda s: (4 - s["coming"].get(75, 0), 1, 9))
    monkeypatch.setattr(mason, "FELL", ())
    monkeypatch.setattr(army.guard, "can_come", lambda _picture: (1, 11))
    p.coming = {75: 1}
    p.open_needs = [{"purpose": "lord_guard", "unit_type": army.ARAB_SWORDSMAN, "missing": 2}]
    storm = army.strike.aims.Aim(1, "lord", 8, 900.0, 1500.0, chance=0.5, waits=500.0)
    p.council.strikes.aims.looked_at = [storm]
    # against another one enough are on their way: nobody more could add anything (the thirteenth checker, 27.12.2026)
    on_the_way = army.strike.aims.Aim(4, "lord", 14, 0.0, 1800.0, chance=0.9)
    p.council.strikes.aims.under_way = [on_the_way]
    seen = picture(means={"income": 1.5, "idle": 0}, enemies=[1, 3])
    found = p.threat(seen)
    price = army.PRICE
    assert found == (
        3 * price[army.ARAB_SWORDSMAN],
        11 * price[army.ASSASSIN] + 2 * price[army.ARAB_SWORDSMAN],
        4000.0,  # the enemy without a keep is not reckoned with any more
        1.5,
        0.0,
        0.0,
        0.0,
        None,
    )
    # The ring around her keep alone keeps off who comes for her lord, and with him all she has is lost: it is at stake as long as
    # an enemy stands, whatever he has today - a Nizar with 29 archers made it worth nothing at 15 looks (match 20261230T154958Z).
    # Of the gold for men only what she has can lie ready
    guard = 2 * price[army.ARAB_SWORDSMAN]
    rich = dict(seen, stake=1000, means={"income": 1.5, "idle": 0, "gold": 9999})
    chest = 3 * price[army.ARAB_SWORDSMAN]
    assert p.threat(rich, True) == (chest, guard, 4000.0, 1.5, 0.0, 0.0, 1000, 3000)
    assert p.threat(dict(rich, enemies=[3]), True).lord == 0, "he has no keep any more"
    rich["means"]["gold"] = 30
    assert p.threat(rich, True).walkers == 30
    both = dict(seen, enemies=[1, 4], keeps={**seen["keeps"], 4: (1, 1)})
    assert p.threat(both).lasts == pytest.approx(4000 + 2000)
