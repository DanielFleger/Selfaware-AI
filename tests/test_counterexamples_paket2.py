"""Samurai's three counterexamples to Paket 2 on top of the eyes' viewer (02.01.2027), each from one end to the other:

1. a goal has been replaced meanwhile: the number of a unit or a building belongs to somebody else when the order goes out,
2. a view is only half written,
3. a hidden assassin whom no soldier of hers and no soldier of an ally sees.

The game's memory is a stand-in. The bridge (logik.lua), the eye (eye.lua), her hands, her runner and the page's reader are real."""

import json
import os
import struct
from pathlib import Path

import pytest

lupa = pytest.importorskip("lupa")

import test_brain_situation as eyes  # noqa: E402
import test_eye_bridge_kernel_safety as bench  # noqa: E402
import test_eye_tells_everything as world  # noqa: E402

from ai.eye import eye_page, pictures  # noqa: E402
from ai.eye import scene as scenes  # noqa: E402

hands, situation = bench.hands, eyes.situation
ME, HIS = 2, 3
MAN, FOE, HOUSE = 15, 77, 55  # numbers in the game's lists
ARCHER, LORD, KEEP_TOWER = 22, 55, 45
ATTACK, AT_A_UNIT, AT_A_BUILDING = 36, 4, 9  # source: bridge/villagestudio/logik.lua, "angriff"


# ---- 1. a goal has been replaced meanwhile


@pytest.fixture
def match(tmp_path, monkeypatch):
    """(the bridge, her runner at place 2, what the record holds): a man of hers, an archer and a tower of his. At this computer
    somebody else plays, on place 1, as in her matches: the bridge puts its tables into the folder of that place."""
    memory = {bench.TICK: 850, bench.PAUSE: 0, bench.SLOT_SELF: 1}
    memory |= {bench.UNITS_STATE: 200, bench.BUILDING_COUNT: 100}
    bench.populate_row_table(memory)
    bench._put_unit(memory, MAN, owner=ME, kind=39, uid=4015)
    bench._put_unit(memory, FOE, owner=HIS, kind=ARCHER, uid=7001, x=200, y=290)
    house(memory, 901)
    bridge = bench._BridgeHarness(tmp_path, monkeypatch, memory)
    run, player, recorded = bench._make_minimal_player(bridge.send, slot=ME, validate_record=True)
    player.read_file = lambda name: (bridge.folder / "abzug" / name).read_text(encoding="utf-8")
    player.press = run.hands.Press(bridge.send)
    return bridge, player, recorded


def house(memory, uid, kind=KEEP_TOWER, number=HOUSE):
    bench._put_building(memory, number, owner=HIS, kind=kind, uid=uid, state=2)
    memory[bench.BUILDINGS_BASE + number * bench.BUILDING_SIZE + 0x120] = 500  # its health


def look(player):
    """What she does at every look: the lists from the bridge, and who carries which number in them."""
    seen = player.lists(player.hands.tick or 0)
    player._update_building_meta(seen["buildings"])
    player.know(seen)
    return seen


def order(verb, number, units=(MAN,)):
    aim = {"attack": "target"}.get(verb, "building")
    because = {"reason": "strike_house", "place": HIS}
    return {"verb": verb, "mode": "strike", "units": list(units), aim: number, "because": because}


def dispatched(bridge, ticks=3):
    """The orders at a goal the game has got - (kind, number, uid) each -, and what the bridge says became of them."""
    lines = [line for _ in range(ticks) for line in bridge.step_tick()]
    told = hands.parse_dispatch_results(lines)
    return [tuple(p[1:4]) for nr, p in bridge.queued_engine_cmds if nr == ATTACK], told


def test_her_list_tells_of_everybody_who_carries_the_number(match):
    _bridge, player, _ = match
    seen = look(player)
    assert seen["units"]["columns"][-2:] == ["stone_ammo", "uid"]
    assert player.who["unit", FOE] == (7001, ARCHER) and player.who["unit", MAN] == (4015, 39)
    assert player.who["building", HOUSE] == (901, KEEP_TOWER)
    assert player.hands.who is player.who


def test_an_order_at_the_one_she_saw_goes_out(match):
    bridge, player, recorded = match
    look(player)
    player.hand_on(850, [order("attack", FOE)], {MAN: (190, 290)})
    went, told = dispatched(bridge)
    assert went == [(AT_A_UNIT, FOE, 7001)]
    assert [(one.status, one.uid) for one in told] == [("dispatched", 7001)]
    assert recorded[0][1]["answer"] == "queued"


NEXT_ONES = {  # what has the number of the archer by now -> why the bridge keeps the order back
    "another archer of his": (dict(owner=HIS, kind=ARCHER, uid=7002), "uid_mismatch"),
    "a man of her own": (dict(owner=ME, kind=39, uid=7002), "target_replaced"),
    "the same one, who is something else now": (
        dict(owner=HIS, kind=LORD, uid=7001),
        "target_replaced",
    ),
    "one who is dying": (dict(owner=HIS, kind=ARCHER, uid=7001, dying=1), "target_gone"),
}


@pytest.mark.parametrize("before_the_order_comes_in", [True, False])
@pytest.mark.parametrize("who", NEXT_ONES)
def test_an_order_at_a_unit_whose_number_has_gone_to_another_one_reaches_nobody(
    match, who, before_the_order_comes_in
):
    """Until this merge the number alone went out. What took its place before the order came in was what the bridge then held for her
    goal."""
    bridge, player, _ = match
    his, reason = NEXT_ONES[who]
    look(player)
    if before_the_order_comes_in:
        bench._put_unit(bridge.mem, FOE, **his)
    player.council.given[MAN] = ("attack", FOE)
    player.hand_on(850, [order("attack", FOE)], {MAN: (190, 290)})
    bench._put_unit(bridge.mem, FOE, **his)
    went, told = dispatched(bridge)
    assert went == [] and bridge.queued_engine_cmds == []
    assert [(one.status, one.reason, one.target, one.commands) for one in told] == [
        ("rejected", reason, FOE, 0)
    ]
    assert told[0].ref  # by it one finds the order it belongs to
    if reason != "target_gone":  # he has no goal any more as soon as she looks again
        look(player)
        assert MAN not in player.council.given


@pytest.mark.parametrize("verb", ["raze", "burn", "attack_building"])
@pytest.mark.parametrize(
    "uid, kind, reason", [(902, KEEP_TOWER, "uid_mismatch"), (901, 46, "target_replaced")]
)
def test_an_order_at_a_building_that_is_another_one_by_now_is_refused_and_forgotten(
    match, verb, uid, kind, reason
):
    bridge, player, recorded = match
    look(player)
    house(bridge.mem, uid, kind)
    player.council.given[MAN] = (verb, HOUSE)
    player.hand_on(850, [order(verb, HOUSE)], {MAN: (190, 290)})
    assert bridge.queued_engine_cmds == []
    (became,) = player._last_dispatch_outcomes
    assert (became["status"], became["reason"], became["commands"]) == ("rejected", reason, 0)
    assert recorded[0][1]["answer"] == "refused" and MAN not in player.council.given


@pytest.mark.parametrize("verb, number", [("attack", FOE), ("raze", HOUSE)])
def test_her_quick_hand_sends_nobody_at_the_next_one_with_the_number_either(match, verb, number):
    """It tells whoever is held up again and again, for as long as until her next look, and had the number alone as well."""
    bridge, player, _ = match
    look(player)
    player.council.given[MAN] = (verb, number)
    player.press_on(850)
    goal = player.press.out[ME][MAN]
    for replaced in (False, True):
        if replaced:
            bench._put_unit(bridge.mem, FOE, owner=HIS, kind=ARCHER, uid=7002)
            house(bridge.mem, 902)
        bridge.queued_engine_cmds.clear()
        player.press.held = {MAN: (ME, goal)}
        player.press.turn(850)
        went, told = dispatched(bridge)
        assert [one.status for one in told] == ["rejected" if replaced else "dispatched"]
        assert (went == []) is replaced
        bridge.complete_tribe([MAN], told[0].tribe)


@pytest.mark.parametrize("seen_gone_between", [False, True])
def test_who_was_sent_at_a_number_that_is_somebody_else_now_has_no_goal_any_more(
    match, seen_gone_between
):
    bridge, player, _ = match
    for number, owner in ((16, ME), (17, ME), (78, HIS)):
        bench._put_unit(bridge.mem, number, owner=owner, kind=39, uid=4000 + number)
    look(player)
    given = {MAN: ("attack", FOE), 16: ("raze", HOUSE), 17: ("attack", 78), 18: ("move", (1, 2))}
    player.council.given = dict(given)
    look(player)
    assert player.council.given == given  # nobody is another one
    if seen_gone_between:
        bench._put_unit(bridge.mem, FOE, owner=HIS, kind=ARCHER, uid=7001, state=0)
        look(player)
    bench._put_unit(bridge.mem, FOE, owner=HIS, kind=ARCHER, uid=7002)
    house(bridge.mem, 902)
    look(player)
    assert player.council.given == {17: ("attack", 78), 18: ("move", (1, 2))}
    # and a new man of hers has not heard what the one before him had been told
    bench._put_unit(bridge.mem, 17, owner=ME, kind=39, uid=5017)
    look(player)
    assert player.council.given == {18: ("move", (1, 2))}


def test_men_for_several_houses_are_all_told_before_she_waits_for_the_first(match):
    """Handed over one by one the last of six came 20 to 33 ticks after the first (ai/hands/hands.py, order)."""
    bridge, player, recorded = match
    numbers = range(56, 59)
    for n, number in enumerate(numbers):
        house(bridge.mem, 910 + n, number=number)
        bench._put_unit(bridge.mem, 20 + n, owner=ME, kind=39, uid=4100 + n)
    look(player)
    asked, send = [], player.hands.send

    def watched(commands):
        asked.extend("waits" if "dispatchStatus" in one else "tells" for one in commands)
        lines = send(commands)
        for nr, values in bridge.queued_engine_cmds:
            if nr == 16:  # the group stands: the bridge goes on to the next order
                bridge.complete_tribe(range(20, 23), values[0])
        return lines

    player.hands.send = watched
    go = [order("raze", number, [20 + n]) for n, number in enumerate(numbers)]
    player.hand_on(850, go, {20 + n: (190, 290) for n in range(3)})
    assert asked[:3] == ["tells"] * 3 and set(asked[3:]) == {"waits"}
    assert [fields["answer"] for _, fields in recorded] == ["queued"] * 3
    went, _ = dispatched(bridge)
    assert went == [(AT_A_BUILDING, number, 910 + n) for n, number in enumerate(numbers)]


# ---- 2. a view is only half written


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    game = world.Game(tmp_path)
    game.unit(1, world.ARCHER, world.HERS, (100, 200))
    return game


def readers():
    """Everybody who reads eye.json: the page's server, and her brain with her quick hand."""
    run = bench._load_module("half_written_run", bench.ROOT / "ai" / "run.py")

    def page(path, text):
        path.write_bytes(text)
        return eye_page.read_eye(str(path))

    return [page, lambda _path, text: run.whole_view(text)]


def test_no_reader_takes_any_part_of_a_view_for_a_view(game, tmp_path):
    """Cut off at every byte, and at every byte the rest of the view before behind it, as a file that is written over shows it."""
    game.look()
    path = game.folder / "eye.json"
    before = path.read_bytes()
    game.unit(2, world.ARCHER, world.HIS, (120, 200))  # a longer view than the last one
    game.look()
    now = path.read_bytes()
    whole = [json.loads(text) for text in (before, now)]
    assert whole[0]["write"] != whole[1]["write"] and len(now) >= len(before)
    page, brain = readers()
    for cut in range(len(now)):
        mixed = now[:cut] + before[cut:]
        for text, allowed in ((now[:cut], [None]), (mixed, [None, *whole])):
            if text.rstrip() == now.rstrip():
                allowed = [whole[1]]
            assert brain(None, text) in allowed, cut
    for cut in (0, 1, 9, 10, 200, len(now) // 2, len(now.rstrip()) - 1):  # through a real file
        assert page(tmp_path / "half.json", now[:cut]) is None
    assert page(tmp_path / "half.json", now) == whole[1]


@pytest.mark.parametrize("lost", ["write", "written"])
def test_a_view_without_one_of_its_two_numbers_is_none(game, tmp_path, lost):
    game.look()
    view = json.loads((game.folder / "eye.json").read_bytes())
    del view[lost]
    for read in readers():
        assert read(tmp_path / "half.json", json.dumps(view).encode()) is None


@pytest.mark.parametrize("half", [b"", b'{"write":7,"tick":9', b'{"write":7,"written":6}'])
def test_the_fixed_page_keeps_its_last_picture_when_the_view_is_half(tmp_path, monkeypatch, half):
    page = tmp_path / "page.html"
    page.write_text("the last one", encoding="utf-8")
    monkeypatch.setattr(eye_page, "SNAPSHOT", str(page))
    monkeypatch.setattr(eye_page, "OUT", str(tmp_path / "live.html"))
    source = tmp_path / "eye.json"
    source.write_bytes(half)
    with pytest.raises(SystemExit, match="no whole view"):
        eye_page.build(str(source), {}, {})
    assert page.read_text(encoding="utf-8") == "the last one"
    assert sorted(os.listdir(tmp_path)) == ["eye.json", "page.html"]


def half_writes(game, count=1):
    """The next `count` times eye.json is written only half of it gets onto the disk."""
    game.lua.execute(
        b"""
      local real = io.open
      half_writes = 0
      io.open = function(path, mode)
        local file, why, code = real(path, mode)
        if not file or path:sub(-8) ~= "eye.json" or mode == "rb" then return file, why, code end
        local own = {}
        function own:setvbuf(...) return file:setvbuf(...) end
        function own:seek(...) return file:seek(...) end
        function own:flush() return file:flush() end
        function own:close() return file:close() end
        function own:write(text, ...)
          if half_writes > 0 then
            half_writes = half_writes - 1
            file:write(text:sub(1, #text // 2))
            file:flush()
            return nil, "No space left on device"
          end
          return file:write(text, ...) and self
        end
        return own
      end"""
    )
    game.eye = game.lua.execute(world.EYE.read_bytes())
    return lambda: game.lua.globals().__setitem__(b"half_writes", count)


def test_after_half_a_view_the_last_whole_one_is_back_and_the_viewer_misses_nothing(game):
    """eye.all goes out before eye.json and carries its number. The eye gives every attempt a number of its own: with the number of the
    attempt that failed the viewer would have taken the next eye.all for the one it had read, and left it out."""
    fail = half_writes(game)
    source = str(game.folder / "eye.json")
    newest = eye_page.Newest(source)
    game.look()
    newest.look()
    whole = eye_page.read_eye(source)
    assert whole["tick"] == newest.scene.tick == 100

    fail()
    game.unit(1, world.ARCHER, world.HERS, (101, 200))
    game.look()
    assert eye_page.read_eye(source) == whole  # the last whole one, and no rest of the half one
    assert not [name for name in os.listdir(game.folder) if name.endswith((".tmp", ".prev"))]
    newest.look()
    assert newest.scene.tick == 101 and newest.data == whole

    game.unit(1, world.ARCHER, world.HERS, (102, 200))
    game.look()
    newest.look()
    assert newest.scene.tick == 102 and newest.scene.unit(1)["tile"] == (102, 200)
    assert newest.data["tick"] == 102
    assert newest.data["write"] == newest.data["written"] == newest.scene.number == 3


def test_half_a_view_of_a_game_that_died_is_no_view_and_the_next_start_heals_it(game):
    game.look()
    path = game.folder / "eye.json"
    path.write_bytes(path.read_bytes()[:300])
    assert eye_page.read_eye(str(path)) is None
    game.eye = game.lua.execute(world.EYE.read_bytes())
    game.look()
    assert eye_page.read_eye(str(path))["tick"] == 101


@pytest.mark.parametrize("name", ["eye.all", "eye.land"])
def test_half_of_what_the_viewer_reads_is_no_scene_and_raises_nothing(game, name):
    game.look()
    path = game.folder / name
    raw = path.read_bytes()
    for cut in (0, 3, 63, 64, 70, 200, len(raw) // 2, len(raw) - 1):
        path.write_bytes(raw[:cut])
        assert scenes.read(str(game.folder)) is None, cut
    path.write_bytes(raw[:-4] + struct.pack("<i", 99))  # its end belongs to another one
    assert scenes.read(str(game.folder)) is None
    path.write_bytes(raw)
    assert scenes.read(str(game.folder)).unit(1)["kind"] == world.ARCHER


def test_half_of_the_games_pictures_is_none(game):
    pictures.wish(str(game.folder), game.look())
    scene = game.look()
    path = game.folder / "eye.pics"
    raw = path.read_bytes()
    assert pictures.read(str(game.folder), scene) == raw
    for cut in (64, 100, len(raw) // 2, len(raw) - 1):
        path.write_bytes(raw[:cut])
        assert pictures.read(str(game.folder), scene) is None, cut


def test_a_unit_that_is_being_cleared_counts_in_neither_half_of_the_eye(game):
    """eye.json's counts and the records of eye.all speak of the same places. source: ai/eye/scene.py GONE_UNIT"""
    game.unit(2, world.ARCHER, world.HIS, (120, 200))
    game.unit(3, world.ARCHER, world.HIS, (121, 200))
    game.put(world.UNITS + 2 * 0x490 + 0x8C, "<H", 12)
    scene = game.look()
    view = json.loads((game.folder / "eye.json").read_bytes())
    assert view["units"] == {"2:22": 1, "5:22": 1} and scene.units.there == (1, 3)
    assert view["max_units"] == 4 and scene.units.many == 3


# ---- 3. a hidden assassin whom no soldier of hers and no soldier of an ally sees

ALLY, ENEMY, OTHER_ENEMY = 1, 4, 3
ASSASSIN, SEEN = situation.ASSASSIN, situation.ASSASSIN_SEEN
FIELD = (200, 200)  # far from all four keeps
HER_MAN = eyes.unit(20, eyes.HERS, eyes.SWORDSMAN, *eyes.KEEPS[eyes.HERS])
ONE_OF_HIS = eyes.unit(40, ENEMY, eyes.MONK, 210, 200)


def assassin(x, y, number=50):
    return eyes.unit(number, ENEMY, ASSASSIN, x, y)


def picture(*units):
    """Her picture, with the eye's count of everybody: that one holds the hidden ones, too."""
    counts = {}
    for one in units:
        key = "%d:%d" % (one["owner"], one["type"])
        counts[key] = counts.get(key, 0) + 1
    return eyes.read([eyes.HER_LORD, HER_MAN, ONE_OF_HIS, *units], eyes.view(counts))


@pytest.mark.parametrize("at", [FIELD, eyes.beside(eyes.HERS, SEEN + 1), eyes.beside(ENEMY, 1)])
def test_a_hidden_assassin_leaves_no_trace_in_her_picture(at):
    """Not under `people` and `hostile` alone: nothing at all of her picture is another one because he is there."""
    friend = eyes.unit(30, ALLY, eyes.MONK, at[0] + SEEN + 1, at[1])
    hidden = assassin(*at)
    without, seen = picture(friend), picture(friend, hidden)
    assert seen == without
    assert 50 not in seen["people"] and 50 not in seen["hostile"] and at not in seen["stood"]


@pytest.mark.parametrize("owner", [eyes.HERS, ALLY])
@pytest.mark.parametrize("kind", [eyes.MONK, eyes.ARCHER, eyes.LORD, situation.RAIDERS[0]])
@pytest.mark.parametrize("far, shown", [(SEEN, True), (SEEN + 1, False)])
def test_a_soldier_of_hers_or_of_an_ally_shows_him(owner, kind, far, shown):
    """The screen of every player of a team shows whom a soldier of that team is near (shc-lexicon sight_terrain_rules.json)."""
    s = picture(assassin(*FIELD), eyes.unit(30, owner, kind, FIELD[0] + far, FIELD[1]))
    for name in ("people", "hostile", "hostile_kinds"):
        assert (50 in s[name]) is shown, name
    assert (FIELD in s["stood"]) is shown
    assert s["enemy_fighters"][ENEMY] == (1 if shown else 0)


@pytest.mark.parametrize(
    "owner, kind",
    [(eyes.HERS, eyes.PEASANT), (ALLY, eyes.PEASANT), (ALLY, 61), (OTHER_ENEMY, eyes.MONK)],
)
def test_neither_workers_nor_engines_nor_a_soldier_of_another_enemy_show_him(owner, kind):
    s = picture(assassin(*FIELD), eyes.unit(30, owner, kind, FIELD[0] + 1, FIELD[1]))
    assert 50 not in s["people"] and 50 not in s["hostile"] and FIELD not in s["stood"]


def test_her_brain_sees_him_exactly_where_the_viewers_filter_does(game):
    """ai/eye/scene.py, Known, reckons the distance in a straight line; her brain took the longer side alone, and saw one whom the game
    shows nobody - 20 tiles off both ways are 28 for it."""
    for owner in (world.HERS, world.MATE):
        game.unit(1, world.ARCHER, owner, (100, 200))
        at = [(100 + dx, 200 + dy) for dx in range(0, 24, 3) for dy in range(0, 24, 3)]
        at += [(114, 214), (115, 214), (120, 200), (121, 200)]
        for number, tile in enumerate(at, 2):
            game.unit(number, world.ASSASSIN, world.HIS, tile)
        known = game.look().known_to(world.HERS, friends=(world.MATE,))
        soldier = [(100, 200)]
        brain = {
            number
            for number, (x, y) in enumerate(at, 2)
            if situation.shows({"type": ASSASSIN, "x": x, "y": y}, soldier)
        }
        assert brain == set(known.unit_numbers) - {1}
        assert 0 < len(brain) < len(at)


def test_what_she_keeps_in_mind_of_his_assassins_holds_no_hidden_one(match):
    """What comes after her picture: whom she has met (run.Player.see_fall), and with that the guard of her lord and her strikes."""
    _bridge, player, _ = match
    hidden, near = assassin(*FIELD), eyes.unit(30, ALLY, eyes.MONK, FIELD[0] + 5, FIELD[1])
    for units, known in (([hidden], {}), ([hidden, near], {50: ENEMY})):
        everybody = [eyes.HER_LORD, *units]
        s = eyes.read(everybody)
        player.see_fall(s, everybody)
        assert player.his_known == known
        assert player.his_assassins(s)[ENEMY].all == len(known)


def test_this_file_plays_the_bridge_and_the_eye_of_this_repository():
    here = Path(__file__).resolve().parent.parent
    assert here == bench.LOGIK_LUA.parents[2] == world.EYE.parents[2]
