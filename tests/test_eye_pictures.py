"""The page of the eye in the game's own pictures: what eye.lua and saved.py hand over (eye.pics), what the server answers (pictures.py), and
what the page makes of it (pictures.js, run in node). No picture of the game is needed for it; the small files of pictures are made here."""

import json
import shutil
import struct
import subprocess
from pathlib import Path

import pytest
from test_eye_tells_everything import Game

from ai.eye import eye_page, looks, pictures, saved
from ai.eye import scene as scenes

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "ai" / "eye" / "pictures.js"
ENTITY_COUNT = 0x02350304  # source: ai/eye/eye.lua ENTITY_COUNT
CASTLE, LAND, MEN, SIDES, FLATS, SEA = 54, 2, 30, 9, 157, 166
GFX, EDGE, SIDE, RANDOM, TREE_ON, ROWS, MISC = (saved.DRAWN[n][0] for n in (3, 4, 5, 7, 8, 9, 10))
LOGIC, HEIGHT = saved.PIECES[1][0], saved.PIECES[4][0]
CRACKS, LOGS = 136, 22
FIRST = {
    LAND: 1,
    SIDES: 500,
    LOGS: 600,
    MEN: 700,
    CASTLE: 1000,
    CRACKS: 5000,
    FLATS: 6000,
    SEA: 8000,
    240: 60000,
}  # the later the file, the higher its numbers, as in the game
node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


class Seen(saved.Memory):
    """The memory of the made game, read as saved.py reads a file."""

    def __init__(self, game):
        self.game = game

    def read(self, address, length):
        return self.game.read(address, length)


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # the eye writes beside the game
    its = Game(tmp_path)
    for place, number in FIRST.items():
        if place < 240:
            its.put(saved.FIRSTS + 4 * place, "<i", number)
    its.put(saved.TILE_MAP + 0x3840, "<256i", *range(256))
    its.put(saved.RAISED, "<i", 1)
    its.put(saved.COLOURS, "<9i", 0, 1, 3, 4, 2, 6, 5, 7, 8)
    return its


def file_of_pictures(kind, images, palettes=None):
    """A .gm1 of these pictures: (16 bytes of its head, its data)."""
    head = bytearray(88)
    struct.pack_into("<I", head, 12, len(images))
    struct.pack_into("<I", head, 20, kind)
    colours = palettes or bytes(5120)
    begins, at = [], 0
    for _, data in images:
        begins.append(at)
        at += len(data)
    sizes = [len(data) for _, data in images]
    return b"".join(
        (bytes(head), colours, struct.pack("<%dI" % len(images), *begins), struct.pack("<%dI" % len(images), *sizes),
         *(one for one, _ in images), *(data for _, data in images)))  # fmt: skip


def image(w, h, up=0, turn=0, aside=0, wide=0):
    return struct.pack("<4HBBHBbBB", w, h, 0, 0, 0, 0, up, turn, aside, wide, 0)


def run(tmp_path, answers, ask, files=None):
    """What `ask` gives in node, with `sight` after these answers of the server and `drawn(how)`: every picture from the back to the front."""
    (tmp_path / "answers.json").write_text(json.dumps([list(one) for one in answers]))
    (tmp_path / "files.json").write_text(
        json.dumps({str(place): list(raw) for place, raw in (files or {}).items()})
    )
    tables = {
        "flat": [0] * 110,
        "waves": list(range(12)),
        "shore": list(range(32)),
        "marsh_a": [0] * 512,
        "marsh_b": [0] * 512,
        "marsh_c": [0] * 256,
        "stones": [1] * 16,
    }
    code = """
const fs = require('fs'), {Sight, Files, AT} = require(%s), all = JSON.parse(fs.readFileSync(%s)), made = JSON.parse(fs.readFileSync(%s));
const bytes = list => Uint8Array.from(list).buffer, sight = new Sight(%s), files = new Files(Array.from({length: 206}, () => ['x', 2, 0, 0, 0]), null, () => {});
for (const [place, raw] of Object.entries(made)) files.add(+place, bytes(raw));
const answers = all.map(bytes), moving = {trees: true, water: true, houses: true, people: true}, whole = [-9000, 0, 9000, 9000];
const drawn = (how = {}, now = 0, box = whole) => { const list = []; sight.paint({...moving, ...how, box}, now, files, (g, p, c, x, y, m) => list.push([g, p, c, x, y, m.part || '', m.id || '', m.rows ?? null, m.blend || 0, ...(m.half || m.from ? [m.half, m.from] : [])])); return list; };
sight.take(answers[0]);
console.log(JSON.stringify(%s));
""" % (
        json.dumps(str(SCRIPT)),
        json.dumps(str(tmp_path / "answers.json")),
        json.dumps(str(tmp_path / "files.json")),
        json.dumps(tables),
        ask,
    )
    done = subprocess.run(["node", "-"], input=code, capture_output=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def answer(game, have=""):
    whole, land, drawn = saved.views(Seen(game))
    return pictures.answer(scenes.Scene(whole, scenes.Land(land)), drawn, have)


def place(x, y):
    """The corner of a tile's picture, in pixels of the game."""
    return [(x - y) * 16 - 15, (x + y) * 8 - 8]


# ---- what the eye hands over


def test_a_packed_piece_is_unpacked_as_its_maker_says():
    # source: zlib/contrib/blast/blast.c, the example in its comment
    assert saved.unpack(bytes.fromhex("00048224258f807f") + bytes(8)) == b"AIAIAIAIAIAIA"


def test_the_eye_reads_the_pictures_only_while_somebody_looks(game):
    first = game.look()
    assert (
        first.pictures_number == 0 and first.things == 0 and not (game.folder / "eye.pics").exists()
    )
    pictures.wish(str(game.folder), first)
    second = game.look()
    drawn = pictures.read(str(game.folder), second)
    assert second.pictures_number > 0 and pictures.of(second, drawn)
    (game.folder / "eye.wish").write_text(
        "%d %d" % (second.born, second.number)
    )  # the page has been closed
    assert game.look().pictures_number == 0
    (game.folder / "eye.wish").write_text(
        "%d %d" % (second.born + 1, second.number + 99)
    )  # a wish from another start of the game
    assert game.look().pictures_number == 0


def test_the_eye_and_a_saved_game_hand_over_the_same(game):
    game.unit(1, 22, 1, (200, 200))
    game.building(1, 3, 1, (190, 190))
    game.put(GFX + 2 * game.tile(150, 150), "<H", 777)
    game.put(ENTITY_COUNT, "<i", 2)
    game.put(saved.THINGS + 232 + 0x28, "<h", 1)
    pictures.wish(str(game.folder), game.look())
    scene = game.look()
    whole, land, drawn = saved.views(Seen(game))
    head, end = scenes.HEAD.size, scenes.END.size
    assert scene.things == 1
    for mine, its in (
        (scene.raw, whole),
        (scene.land.raw, land),
        (pictures.read(str(game.folder), scene), drawn),
    ):
        assert mine[head:-end] == its[head:-end]


def test_pictures_that_did_not_change_are_read_and_sent_once(game):
    pictures.wish(str(game.folder), game.look())
    scene = game.look()
    drawn = pictures.read(str(game.folder), scene)
    again = game.look()
    assert pictures.read(str(game.folder), again, drawn) is drawn
    have = "%d %d %d" % (again.born, again.land.number, again.pictures_number)
    assert pictures.answer(again, drawn, have) == struct.pack(
        "<I", len(again.raw)
    ) + again.raw + bytes(8)
    assert (
        len(pictures.answer(again, drawn, ""))
        == len(again.raw) + len(again.land.raw) + len(drawn) + 12
    )
    assert len(pictures.answer(again, drawn, "%d 0 0" % again.born)) == len(
        pictures.answer(again, drawn, "")
    )
    game.put(GFX + 2 * game.tile(150, 150), "<H", 778)
    later = game.look()
    assert not pictures.of(later, drawn) and pictures.read(str(game.folder), later, drawn) != drawn


def test_only_the_games_files_of_pictures_are_given_out(tmp_path):
    (tmp_path / "gm").mkdir()
    (tmp_path / "gm" / "body_archer.gm1").write_bytes(b"pictures")
    (tmp_path / "secret.gm1").write_bytes(b"no")
    files = object.__new__(pictures.Files)
    files.folder, files.index = (
        str(tmp_path / "gm"),
        [["body_archer", 2, 1, 0, 0], ["tile_null", 0, 0, 0, 0]],
    )
    assert files.read("body_archer") == b"pictures"
    assert files.read("../secret") is None and files.read("tile_null") is None


def test_a_saved_game_is_shown_without_touching_the_running_one(game):
    whole, land, drawn = saved.views(Seen(game))
    newest = eye_page.Newest(str(game.folder / "eye.json"))
    newest.hold(eye_page.scenes.Scene(whole, eye_page.scenes.Land(land)), drawn)
    scene, its = newest.drawn()
    assert its is drawn and scene.raw == whole and newest.after(None)[0] is scene
    assert not (game.folder / "eye.wish").exists()


# ---- what the page makes of it


@node
def test_the_page_reads_every_field_where_it_stands(tmp_path, game):
    at = run(tmp_path, [answer(game)], "AT")
    for part, known in (
        ("unit", scenes.MEMORY["unit"]),
        ("building", scenes.MEMORY["building"]),
        ("tree", scenes.MEMORY["tree"]),
    ):
        for name, where in at[part].items():
            if name in known:
                assert where == known[name][0], (part, name)
            else:
                continue  # the catalogue does not name it: read from the headers of OpenSHC


@node
def test_tiles_are_drawn_from_the_back_to_the_front_with_all_that_stands_on_them(tmp_path, game):
    behind, before = (200, 200), (201, 200)
    for n, (x, y) in enumerate((behind, before)):
        game.put(GFX + 2 * game.tile(x, y), "<H", FIRST[LAND] + 5 + n)
    game.put(HEIGHT + game.tile(*before), "<B", 10)
    game.put(ROWS + game.tile(*before), "<B", 10)
    game.put(SIDE + 2 * game.tile(*before), "<H", FIRST[SIDES] + 3)
    man = (
        game.field("gfxNumber"),
        game.field("spriteID"),
        game.field("calculatedOwnerPlayerIndex"),
        game.field("spriteOriginX"),
        game.field("spriteOriginY"),
    )
    game.unit(1, 22, 2, behind)
    for where, form, value in zip(man, "<i <h <i <h <h".split(), (41, MEN, 2, 30, 50), strict=True):
        game.put(saved.UNITS + 0x490 + where, form, value)
    near = [-200, 3000, 200, 3400]
    found = [
        one
        for one in run(tmp_path, [answer(game)], "drawn({}, 0, %s)" % near)
        if one[0] in (MEN, SIDES) or one[1] in (5, 6)
    ]
    X, Y = place(*behind)
    U, V = place(*before)
    assert found == [
        [LAND, 5, 0, X, Y, "tile", "", None, 0],
        [LAND, 5, 0, X, Y, "top", "", None, 0],
        [MEN, 40, 3, X - 30, Y - 50, "", "u1", None, 0],  # place 2 wears colour 3
        [LAND, 6, 0, U, V - 10, "tile", "", None, 0],
        [LAND, 6, 0, U, V - 10, "top", "", None, 0],
        [SIDES, 3, 0, U, V - 10 + 9, "side", "", 10, 0],
    ]


@node
def test_what_rises_above_a_building_comes_after_the_people_of_its_row(tmp_path, game):
    game.building(1, 3, 1, (200, 200), side=1)
    game.put(GFX + 2 * game.tile(200, 200), "<H", FIRST[LAND] + 9)
    game.unit(1, 22, 1, (201, 199))
    game.put(saved.UNITS + 0x490 + game.field("gfxNumber"), "<i", 1)
    game.put(saved.UNITS + 0x490 + game.field("spriteID"), "<h", MEN)
    found = [
        (one[0], one[5])
        for one in run(tmp_path, [answer(game)], "drawn()")
        if one[0] == MEN or one[1] == 9
    ]
    assert found == [(LAND, "tile"), (MEN, ""), (LAND, "top")]


@node
def test_who_moves_stands_still_when_his_kind_is_switched_off(tmp_path, game):
    game.unit(1, 22, 1, (200, 200))
    game.put(saved.UNITS + 0x490 + game.field("spriteID"), "<h", MEN)
    answers = []
    for picture in (11, 12):
        game.put(saved.UNITS + 0x490 + game.field("gfxNumber"), "<i", picture)
        answers.append(answer(game))
    game.put(saved.UNITS + 0x490 + game.field("state"), "<h", 101)  # he does something else
    answers.append(answer(game))
    ask = (
        "(men => [men({}), men({people: false}), (sight.take(answers[1]), men({})), men({people: false}), (sight.take(answers[2]), men({people: false}))])(how => drawn(how).filter(one => one[0] === %d)[0][1])"
        % MEN
    )
    assert run(tmp_path, answers, ask) == [10, 10, 11, 10, 11]


@node
def test_the_water_goes_on_by_its_own_clock_or_not_at_all(tmp_path, game):
    at = game.tile(200, 200)
    game.put(LOGIC + 4 * at, "<I", 1)
    game.put(MISC + 2 * at, "<H", 0x80)
    game.put(GFX + 2 * at, "<H", FIRST[SEA] + 100)
    ask = (
        "(sea => [sea({}, 0), sea({}, 159), sea({}, 160), sea({water: false}, 160)])((how, now) => drawn(how, now).filter(one => one[0] === %d)[0][1])"
        % SEA
    )
    assert run(tmp_path, [answer(game)], ask) == [100, 100, 101, 100]


@node
def test_lowered_and_flat_show_the_same_tile_further_down(tmp_path, game):
    at = game.tile(200, 200)
    game.put(HEIGHT + at, "<B", 40)
    game.put(GFX + 2 * at, "<H", FIRST[LAND] + 5)
    ask = "[{}, {low: true}, {flat: true}].map(how => [drawn(how).filter(one => one[1] === 5 && one[5] === 'tile')[0][4], sight.up(200, 200, how)])"
    Y = place(200, 200)[1]
    assert run(tmp_path, [answer(game)], ask) == [[Y - 40, 40], [Y - 11, 11], [Y - 8, 8]]


@node
def test_a_lowered_building_shows_its_low_picture(tmp_path, game):
    building = {name: where for name, (where, *_) in scenes.MEMORY["building"].items()}
    game.building(1, 74, 1, (200, 200), side=1)
    begin, high, low = saved.BUILDINGS + 0x32C, FIRST[CASTLE] + 7, FIRST[CASTLE] + 70
    for name, form, value in (
        ("spriteID", "<i", high),
        ("gfxOffset", "<i", low),
        ("buildingVariation", "<h", 15),
    ):
        game.put(
            begin
            + building.get(
                name, {"spriteID": 0, "gfxOffset": 0xAC, "buildingVariation": 0x102}[name]
            ),
            form,
            value,
        )
    game.put(GFX + 2 * game.tile(200, 200), "<H", high + 3)
    ask = (
        "[{}, {low: true}].map(how => drawn(how).filter(one => one[0] === %d && one[5] === 'tile')[0][1])"
        % CASTLE
    )
    assert run(tmp_path, [answer(game)], ask) == [10, 73]


@node
def test_the_tile_under_the_mouse_is_the_raised_one_in_front(tmp_path, game):
    game.put(
        HEIGHT + game.tile(203, 203), "<B", 48
    )  # three tiles of 16 pixels up: it covers (200, 200)
    assert run(
        tmp_path,
        [answer(game)],
        "[sight.tileAt(200, 200, {}), sight.tileAt(150, 150, {}), sight.tileAt(200, 200, {flat: true})]",
    )[:2] == [[203, 203], [150, 150]]


@node
def test_pictures_are_taken_out_of_the_games_files(tmp_path, game):
    palettes = bytearray(5120)
    struct.pack_into(
        "<H", palettes, 512 * 3 + 2 * 7, 0b0_11111_00000_00001
    )  # colour 7 of the third palette
    man = file_of_pictures(
        2, [(image(3, 2), bytes([0x20, 0x01, 7, 7, 0x80, 0x42, 7, 0x80]))], bytes(palettes)
    )
    ground = struct.pack("<256H", *[0b0_00000_11111_00000] * 256)
    hut = file_of_pictures(
        3,
        [
            (
                image(30, 16, up=2, turn=1, aside=-3, wide=2),
                ground + bytes([0x40, 0x1F, 0x00, 0x80]),
            ),
            (image(30, 16), ground),
        ],
    )
    side = file_of_pictures(5, [(image(30, 9), struct.pack("<60H", *range(60)))])
    ask = """[[30, 3, ''], [2, 0, 'tile'], [2, 0, 'top'], [2, 0, 'side'], [9, 0, 'side']].map(([g, c, part]) => { const its = files.picture(g, 0, part || undefined); return its && [its.w, its.h, its.dx, its.dy, [...its.pixels].slice(0, 6), its.pixels.filter(p => p & 1).length]; }).concat([files.picture(2, 1, 'top'), files.paint(30, 3), files.colours(303)[7], files.paint(2, 3)])"""
    red, green = 0b11111_00000_00001_1, 0b00000_11111_00000_1
    assert run(tmp_path, [answer(game)], ask, {MEN: man, LAND: hut, SIDES: side}) == [
        [
            3,
            2,
            0,
            0,
            [0, 15, 15, 15, 15, 15],
            5,
        ],  # the number of the colour; the row of a player's colours says which it is
        [30, 16, 0, 0, [0] * 6, 256],
        [2, 9, -3, -2, [0b00000_00000_11111_1, 0, 0, 0, 0, 0], 1],
        None,
        [30, 2, 0, 0, [1, 3, 5, 7, 9, 11], 60],
        None,
        303,
        red,
        -1,
    ]
    assert green & 1


@node
def test_the_page_says_it_is_not_ready_before_the_first_pictures_came(tmp_path, game):
    whole, land, drawn = saved.views(Seen(game))
    scene = scenes.Scene(whole, scenes.Land(land))
    first, second = pictures.answer(scene, None, ""), pictures.answer(scene, drawn, "")
    assert run(tmp_path, [first, second], "[sight.ready, sight.take(answers[1]), sight.ready]") == [
        False,
        True,
        True,
    ]


GATE, TOWER = 46, 76  # source: BuildingType.hpp
MAIN, OVERLAY, DEEP = 4, 8, 0x800  # source: MiscDisplay.hpp


def house(game, nr, kind, corner, **values):
    """A building of 5 x 5 tiles with these of its fields."""
    game.building(nr, kind, 1, corner, side=5)
    for name, value in {"displayOwnerFlag": 1, "renderAnimation": 1, **values}.items():
        where, form = {
            "displayOwnerFlag": (0x34, "<i"),
            "renderAnimation": (0x26, "<h"),
            "animationFrame": (0x1C, "<i"),
            "spriteID2": (0x22, "<h"),
            "door": (0x3C, "<i"),
            "front": (0x40, "<i"),
            "crack": (0x6C, "<i"),
        }[name]
        game.put(saved.BUILDINGS + 0x32C * nr + where, form, value)


@node
def test_a_tower_shows_its_door_and_its_cracks_and_not_the_picture_it_only_keeps(tmp_path, game):
    house(game, 1, TOWER, (200, 200), animationFrame=1, spriteID2=LOGS, door=81, crack=4)
    game.put(MISC + 2 * game.tile(204, 204), "<H", MAIN)
    X, Y = place(204, 204)
    found = [
        one for one in run(tmp_path, [answer(game)], "drawn()") if one[0] in (LOGS, CASTLE, CRACKS)
    ]
    assert found == [
        [CRACKS, 3, 0, X + 57, Y - 96, "", "b1", None, 0],
        [CASTLE, 80, 0, X - 36, Y - 119, "", "b1", None, 0],
    ]
    low = run(tmp_path, [answer(game)], "drawn({low: true})")
    assert not [one for one in low if one[0] in (LOGS, CASTLE, CRACKS)]


@node
def test_the_front_of_a_gate_does_not_show_through_the_tower_before_it(tmp_path, game):
    house(game, 1, GATE, (200, 200), front=11)
    house(game, 2, TOWER, (200, 205))
    house(game, 3, TOWER, (200, 195))
    game.put(MISC + 2 * game.tile(204, 204), "<H", OVERLAY)
    for n, tile in enumerate(
        ((203, 205), (204, 199), (203, 204))
    ):  # of the tower before it in the same row, the one behind it, its own
        game.put(GFX + 2 * game.tile(*tile), "<H", FIRST[LAND] + 50 + n)
    found = run(tmp_path, [answer(game)], "drawn()")
    front = [one[:2] for one in found].index([CASTLE, 10])
    after = [one[1] for one in found[front:] if one[0] == LAND and one[1] in (50, 51, 52)]
    assert after == [50]  # only what stands nearer is put on top of it again


@node
def test_only_the_free_half_of_a_side_is_drawn(tmp_path, game):
    for x, misc in ((200, 1), (210, 2 | DEEP), (220, 3 | DEEP), (230, 0)):
        at = game.tile(x, 200)
        game.put(HEIGHT + at, "<B", 40)
        game.put(ROWS + at, "<B", 12)
        game.put(SIDE + 2 * at, "<H", FIRST[SIDES] + 3)
        game.put(MISC + 2 * at, "<H", misc)
    found = [one[9:] for one in run(tmp_path, [answer(game)], "drawn()") if one[5] == "side"]
    assert found == [[1, 0], [2, 120], [3, 112], []]


@node
def test_a_reload_comes_back_to_what_was_open():
    """Recording, tick, part of the map and the turn of the camera; nothing of it when the file is gone or he went back to the running game."""
    page = (ROOT / "ai" / "eye" / "scene.html").read_text(encoding="utf-8")
    keeps = page[page.index("const KEPT = ") : page.index("function loadSave(")]
    code = (
        """
const store = {}, sessionStorage = {getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; }, removeItem: k => { delete store[k]; }};
let leave, recordings = [{file: 'a'}, {file: 'b'}], savedGames = [], libraryRequest = null, look = {}, tick = 700, middle = [12, 34], zoom = 9, cameraRotation = 3, looks = 'low';
const addEventListener = (kind, does) => { leave = does; }, boxes = {recordingList: {}, saveList: {}}, $ = id => boxes[id], pressed = () => {}, draw = () => {}, show = () => {};
const go = t => { tick = t; }, turnCamera = step => { cameraRotation = (cameraRotation + step + 4) & 3; }, asked = [];
const selectLibrary = async (kind, value) => { asked.push(value); opened = {kind, value}; tick = 9999; middle = [0, 0]; return true; };
%s
const anew = () => { opened = null; look = null; tick = 0; middle = [1, 1]; zoom = 1; cameraRotation = 0; looks = 'whole'; };
(async () => {
  const out = [];
  opened = {kind: 'recording', value: 'b'}; leave(); anew(); await comeBack();
  out.push([...asked, tick, middle, zoom, cameraRotation, looks, boxes.recordingList.value]);
  recordings = [{file: 'a'}]; anew(); await comeBack(); out.push([asked.length, opened]);
  recordings = [{file: 'b'}]; anew(); look = {}; leave(); anew(); await comeBack(); out.push([asked.length, opened]);
  console.log(JSON.stringify(out));
})();
"""
        % keeps
    )
    done = subprocess.run(["node", "-"], input=code, capture_output=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [["b", 700, [12, 34], 9, 3, "low", "b"], [1, None], [1, None]]


@node
def test_the_keys_change_the_view_as_they_do_in_the_game(tmp_path):
    page = (ROOT / "ai" / "eye" / "scene.html").read_text(encoding="utf-8")
    views = page[page.index("let looks = ") : page.index("const painted = ")]
    keys = page[
        page.index("const lowers = ") : page.index(
            "addEventListener('keydown', e => { if (e.key === 'Escape')"
        )
    ]
    code = """
let trees = true, shown = null, shows = true; const moving = {}, heard = {}, pressed = () => {}, draw = () => {}, painted = () => shows;
const addEventListener = (kind, does) => { (heard[kind] = heard[kind] || []).push(does); };
%s
%s
const press = (kind, key, more = {}) => { let kept = true; for (const does of heard[kind] || []) does({key, target: {tagName: 'BODY'}, preventDefault: () => { kept = false; }, ...more}); return [seen(), how().flat, how().low, kept]; };
const field = {target: {tagName: 'INPUT', type: 'text'}}, out = [
  press('keydown', ' '), press('keydown', ' ', {repeat: true}), press('keydown', 'v'), press('keyup', 'v'), press('keydown', ' '),
  press('keydown', 'V'), press('keyup', 'V'), press('keydown', 'ArrowDown'), press('keydown', 'ArrowDown', {ctrlKey: true}), press('keyup', 'Control'),
  press('keydown', 'v', {ctrlKey: true}), press('keydown', ' ', field), press('keydown', 'v', field), press('keydown', 'v'), press('blur')];
shows = false; out.push(press('keydown', ' '));
console.log(JSON.stringify(out));
""" % (views, keys)
    done = subprocess.run(["node", "-"], input=code, capture_output=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    flat, low = ["flat", True, False], ["low", False, True]
    whole = ["whole", False, False]
    assert json.loads(done.stdout) == [
        *(
            [*flat, False],
            [*flat, False],
            [*flat, False],
            [*flat, True],
            [*whole, False],
        ),  # the space bar: flat and back, and V does nothing there
        *(
            [*low, False],
            [*whole, True],
            [*whole, True],
            [*low, False],
            [*whole, True],
        ),  # lowered only while V, or control and down, is held
        *(
            [*whole, True],
            [*whole, True],
            [*whole, True],
            [*low, False],
            [*whole, True],
        ),  # copying and writing stay what they are; the window loses the keys
        [*whole, True],  # without the pictures the keys do nothing
    ]


@node
def test_the_door_of_a_tower_lies_under_the_roof_it_leads_to(tmp_path, game):
    small = 75  # source: BuildingType.hpp BT_TOWER2, four tiles wide
    house(game, 1, small, (200, 200), animationFrame=1, door=81)
    house(game, 2, GATE, (196, 204))
    house(game, 3, GATE, (200, 195))
    game.put(MISC + 2 * game.tile(203, 203), "<H", MAIN)
    game.put(
        GFX + 2 * game.tile(200, 204), "<H", FIRST[LAND] + 50
    )  # the roof before it, two rows further back than the door
    game.put(
        GFX + 2 * game.tile(203, 199), "<H", FIRST[LAND] + 51
    )  # the one behind it, four rows back
    found = run(tmp_path, [answer(game)], "drawn()")
    door = [one[:2] for one in found].index([CASTLE, 80])
    assert [one[1] for one in found[door:] if one[0] == LAND and one[1] in (50, 51)] == [50]


@node
def test_recorded_walls_and_moats_follow_the_selected_tick(tmp_path, game):
    replay_js = json.dumps(str(ROOT / "ai" / "eye" / "replay.js"))
    catalogue = json.dumps(str(ROOT / "ai" / "catalog" / "looks.json"))
    ask = """(() => {
      const {replaysOf} = require(%s), looks = JSON.parse(fs.readFileSync(%s));
      const {Replay} = replaysOf(Sight, AT);
      const replay = new Replay(sight.tables, looks, answers[0]);
      const wall = replay.tile(200, 200), moat = replay.tile(201, 200);
      const its = {units: [], houses: [], plants: []};
      const ground = new Uint8Array(160000), height = new Uint8Array(160000).fill(8);
      const view = () => [replay.height[wall], replay.height[moat], replay.logic[wall], replay.logic[moat]];
      ground[80200] = 7; height[80200] = 98;
      ground[80201] = 4; height[80201] = 0;
      replay.at(20, {...its, earth: {ground, height, version: 1}});
      const built = view();
      ground[80200] = ground[80201] = 1;
      height[80200] = height[80201] = 8;
      replay.at(1, {...its, earth: {ground, height, version: 2}});
      return [built, view()];
    })()""" % (replay_js, catalogue)
    built, before = run(tmp_path, [answer(game)], ask)
    assert built[:2] == [98, 0]
    assert before[:2] == [8, 8]
    assert built[2] != before[2] and built[3] != before[3]


@node
def test_the_plates_between_the_parts_of_an_unused_stockpile_go_with_it_and_a_wall_of_the_map_stays(
    tmp_path, game
):
    replay_js = json.dumps(str(ROOT / "ai" / "eye" / "replay.js"))
    catalogue = json.dumps(str(ROOT / "ai" / "catalog" / "looks.json"))
    ask = """(() => {
      const {replaysOf} = require(%s), looks = JSON.parse(fs.readFileSync(%s));
      const {Replay} = replaysOf(Sight, AT);
      const replay = new Replay(sight.tables, looks, answers[0]), on = (x, y) => replay.on(x, y);
      for (let y = 180; y < 220; y++) for (let x = 180; x < 220; x++) replay.logic[on(x, y)] = 0x8000;
      replay.houses = {view: new DataView(new ArrayBuffer(4 * 0x298)), many: 4, size: 0x298};
      [[0, 0], [3, 0], [0, 3], [3, 3]].forEach(([a, b], k) => {
        replay.houses.view.setInt16(k * 0x298 + AT.building.buildingType, 10, true);
        for (const [c, d] of [[0, 0], [1, 0], [0, 1], [1, 1]]) { replay.site[on(200 + a + c, 200 + b + d)] = k + 1; }
      });
      for (let b = 0; b < 5; b++) for (let a = 0; a < 5; a++) if (a === 2 || b === 2) replay.logic[on(200 + a, 200 + b)] = 0x8102;
      replay.logic[on(210, 210)] = 0x100;
      const tiles = new Set(replay.cleanStartingPlots().map(([tile]) => tile));
      let plates = 0;
      for (let b = 0; b < 5; b++) for (let a = 0; a < 5; a++) plates += tiles.has((200 + b) * 400 + 200 + a);
      return [plates, tiles.size, tiles.has(210 * 400 + 210)];
    })()""" % (replay_js, catalogue)
    assert run(tmp_path, [answer(game)], ask) == [25, 25, False]


@node
def test_the_entrance_of_a_keep_has_the_pictures_of_the_wall_it_is_on(tmp_path, game):
    replay_js = json.dumps(str(ROOT / "ai" / "eye" / "replay.js"))
    catalogue = json.dumps(str(ROOT / "ai" / "catalog" / "looks.json"))
    ask = """(() => {
      const {replaysOf} = require(%s), looks = JSON.parse(fs.readFileSync(%s));
      const {Replay} = replaysOf(Sight, AT);
      const replay = new Replay(sight.tables, looks, answers[0]);
      const common = {owner: 2, wide: 1, deep: 1, fares: 'stands', health: 0, most: 0, staff: 0};
      const door = (kind, x, y) => ({...common, nr: kind - 70, uid: kind + 100 * x, kind, x, y});
      const beside = [door(71, 202, 207), door(73, 203, 207), door(72, 204, 207)];
      const right = [door(72, 207, 202), door(73, 207, 203), door(71, 207, 204)];
      const shown = (houses, turn) => {
        replay.at(1, {units: [], houses, plants: []}, turn);
        return [71, 72, 73].map(kind => { const h = houses.find(h => h.kind === kind); return replay.gfx[replay.worldOn(h.x, h.y)] - replay.number_(looks.houses[kind][0][5][0][2]); });
      };
      return [shown(beside, 0), shown(right, 0), shown(beside, 1), shown(right, 1), shown(right, 2)];
    })()""" % (replay_js, catalogue)
    # source: 54 keeps in the saved games with their entrance on the wall at the left, 20 at the right, and one of each under a turned camera
    assert run(tmp_path, [answer(game)], ask) == [
        [0, 0, 0],
        [1, 1, 0],
        [1, 1, 1],
        [0, 0, 1],
        [1, 1, 0],
    ]


def test_every_building_that_faces_nowhere_lies_in_the_catalogue_as_the_normal_camera_sees_it():
    houses = json.loads((ROOT / "ai" / "catalog" / "looks.json").read_text(encoding="utf-8"))
    turned = [
        (kind, its[:4])
        for kind, those in houses["houses"].items()
        for its in those
        if not 0 <= its[0] < 8 and looks.footprint_camera(its[5])
    ]
    assert not turned


@pytest.mark.parametrize("turn, straight", [(15, True), (8, True), (2, False)])
def test_a_building_seen_by_a_turned_camera_is_put_straight_unless_its_pictures_may_follow_the_view(
    turn, straight
):
    turned = [[0, 0, 100, 7], [1, 0, 101, 7], [0, 1, 102, 7], [1, 1, 103, 7]]
    normal = [[0, 0, 103, 7], [1, 0, 102, 7], [0, 1, 101, 7], [1, 1, 100, 7]]
    found = looks.north_tiles(dict(kind=100, turn=turn, tiles=turned))
    assert found == (normal if straight else turned)


def test_building_catalogue_prefers_geometry_from_the_normal_camera():
    turned = [
        [0, 0, 100, 0, 0, 0, 0, 0, 0, 0, 0],
        [1, 0, 101, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 1, 102, 0, 0, 0, 0, 0, 0, 0, 0],
        [1, 1, 103, 0, 0, 0, 0, 0, 0, 0, 0],
    ]
    normal = [[x, y, 203 - (picture - 100), *rest] for x, y, picture, *rest in turned]
    assert looks.footprint_camera(turned) == 4
    assert looks.footprint_camera(normal) == 0
    base = dict(kind=76, turn=15, ware=0, stock=0, busy=False, hurt=False, sleeps=False)
    templates = looks.samples(
        [
            dict(base, camera=4, record="turned", tiles=turned),
            dict(base, camera=0, record="normal", tiles=normal),
        ]
    )
    assert templates[76] == [[15, 0, 0, 0, "normal", normal]]


@node
def test_replayed_gate_and_drawbridge_keep_their_height_and_orientation(tmp_path, game):
    for y in range(195, 205):
        for x in range(200, 205):
            game.put(HEIGHT + game.tile(x, y), "<B", 8)
    replay_js = json.dumps(str(ROOT / "ai" / "eye" / "replay.js"))
    catalogue = json.dumps(str(ROOT / "ai" / "catalog" / "looks.json"))
    ask = """(() => {
      const {replaysOf} = require(%s), looks = JSON.parse(fs.readFileSync(%s));
      const {Replay} = replaysOf(Sight, AT);
      const replay = new Replay(sight.tables, looks, answers[0]);
      const common = {owner: 2, x: 200, wide: 5, deep: 5, fares: 'stands', health: 100, most: 100, staff: 0};
      const gate = {...common, nr: 1, uid: 11, kind: 46, y: 200};
      const bridge = {...common, nr: 2, uid: 12, kind: 49, y: 195};
      const its = {units: [], houses: [gate, bridge], plants: []};
      const elevations = () => {
        const roof = replay.worldOn(200, 200);
        const deck = [...replay.site.entries()].filter(([, site]) => site === 2).map(([n]) => replay.height[n]);
        return [replay.height[roof], Math.min(...deck), Math.max(...deck)];
      };
      const orientation = house => replay.houses.view.getInt16(
        (house.nr - 1) * replay.houses.size + AT.building.buildingVariation, true);
      replay.at(1, its);
      const straight = [elevations(), orientation(gate), orientation(bridge)];
      replay.at(1, its, 1);
      return [straight, [elevations(), orientation(gate), orientation(bridge)]];
    })()""" % (replay_js, catalogue)
    assert run(tmp_path, [answer(game)], ask) == [[[98, 0, 8], 81, 4], [[98, 0, 8], 80, 6]]


@node
def test_replay_death_keeps_the_final_pose_until_the_recorded_fade(tmp_path, game):
    replay_js = json.dumps(str(ROOT / "ai" / "eye" / "replay.js"))
    catalogue = json.dumps(str(ROOT / "ai" / "catalog" / "looks.json"))
    ask = """(() => {
      const {replaysOf} = require(%s), looks = JSON.parse(fs.readFileSync(%s));
      const {Replay} = replaysOf(Sight, AT);
      const replay = new Replay(sight.tables, looks, answers[0]);
      const lordFall = '55|113|0||0', repeat = '55|113|0||1', lordFade = '55|110|0||0';
      const spearFall = '24|111|0||0', spearFade = '24|110|0||0';
      const standing = '24|9|0||0';
      const dying = {body: 'dies'}, stands = {body: 'stands'};
      const means = {[lordFall]: dying, [repeat]: dying, [lordFade]: dying, [spearFall]: dying, [spearFade]: dying, [standing]: stands};
      const lord = {nr: 1, uid: 12, kind: 55, owner: 2, x: 200, y: 200, health: 0, is: dying,
        life: {uid: 12, born: 10, ticks: [10], tiles: [80200], did: [[10, lordFall], [30, repeat], [283, lordFade]]}};
      const spear = {nr: 2, uid: 21, kind: 24, owner: 1, x: 201, y: 200, health: 0, is: dying,
        life: {uid: 21, born: 10, ticks: [10], tiles: [80201], did: [[10, spearFall], [259, spearFade]]}};
      const leaving = {nr: 3, uid: 22, kind: 24, owner: 1, x: 202, y: 200, health: 300, is: dying,
        life: {uid: 22, born: 10, ticks: [10], tiles: [80202], did: [[10, standing], [100, spearFade]]}};
      const its = {houses: [], plants: [], means, where: () => null};
      const take = (t, rotation = 0) => {
        const units = [lord, spear, leaving].filter(u => u !== lord || t < 317).filter(u => u !== spear || t < 293);
        replay.at(t, {...its, units}, rotation);
        const view = replay.units.view, U = AT.unit;
        return [0, 1, 2].map(n => {
          const at = n * replay.units.size;
          return [view.getInt32(at + U.gfxNumber, true), view.getInt8(at + U.disappearFadeAlphaCountdown), view.getInt32(at + U.tile, true)];
        });
      };
      const unturned = take(160), turned = take(160, 1);
      return {poses: [10, 31, 160, 275, 300, 315, 317, 31].map(t => take(t).map(one => one.slice(0, 2))),
        preserved: unturned[0][0] === turned[0][0], turnedTile: turned[0][2], expected: replay.on(199, 200)};
    })()""" % (replay_js, catalogue)
    actual = run(tmp_path, [answer(game)], ask)
    poses = actual["poses"]
    assert [row[0] for row in poses] == [
        [737, 0],
        [744, 0],
        [764, 0],
        [764, 0],
        [764, 17],
        [0, 0],
        [0, 0],
        [744, 0],
    ]
    assert [row[1] for row in poses[:5]] == [[625, 0], [632, 0], [648, 0], [648, 16], [0, 0]]
    assert all(row[2][1] == 0 for row in poses)  # despawning alive does not play the fall
    assert actual["preserved"] and actual["turnedTile"] == actual["expected"]


@node
def test_a_recruit_fades_away_as_a_peasant_and_comes_back_as_a_fighter(tmp_path, game):
    replay_js = json.dumps(str(ROOT / "ai" / "eye" / "replay.js"))
    catalogue = json.dumps(str(ROOT / "ai" / "catalog" / "looks.json"))
    ask = """(() => {
      const {replaysOf} = require(%s), looks = JSON.parse(fs.readFileSync(%s));
      const {Replay} = replaysOf(Sight, AT);
      const replay = new Replay(sight.tables, looks, answers[0]);
      const means = {'1|8|0||0': {body: 'stands'}, '1|109|0||0': {body: 'decides'}, '1|0|0||0': {body: 'decides'}, '73|0|0||0': {body: 'decides'}, '73|1|0||0': {body: 'stands'}, '73|105|1||0': {body: 'walks'}, '73|105|0||0': {body: 'stands'}};
      // the first assassin of a real match: at the fire, fading, one tick without a trade, an assassin who comes, then on his way
      const life = {uid: 9, born: 300, ticks: [300, 480, 496], tiles: [80200, 80201, 80202], been: [[300, 2, 1, 2500], [442, 2, 73, 15000]],
        did: [[302, '1|8|0||0'], [409, '1|109|0||0'], [441, '1|0|0||0'], [442, '73|0|0||0'], [475, '73|105|1||0'], [510, '73|105|0||0'], [511, '73|0|0||0'], [512, '73|105|1||0'], [513, '73|105|0||0']]};
      const view = () => replay.units.view, U = AT.unit;
      const take = t => {
        const kind = t < 442 ? 1 : 73, did = life.did.filter(([since]) => since <= t).pop();
        replay.at(t, {units: [{nr: 1, uid: 9, kind, owner: 2, x: 200, y: 200, is: means[did[1]], life}], houses: [], plants: [], means, where: () => null});
        return [view().getInt32(U.gfxNumber, true) > 0, view().getInt8(U.disappearFadeAlphaCountdown)];
      };
      const poses = [510, 511, 512, 513].map(t => { take(t); return view().getInt32(U.gfxNumber, true); });
      return {seen: [408, 419, 440, 441, 442, 452, 473, 474, 480].map(take), same: new Set(poses).size};
    })()""" % (replay_js, catalogue)
    actual = run(tmp_path, [answer(game)], ask)
    assert actual["seen"] == [
        *([True, 0], [True, 10], [True, 31]),
        *([False, 0], [False, 0]),  # one tick without a trade, and the first as an assassin: nobody
        *([True, 22], [True, 1], [True, 0], [True, 0]),
    ]
    assert actual["same"] == 1  # thinking for a tick, or a step that is none: he keeps his pose


@node
def test_replayed_horse_archers_use_the_owners_colour_on_the_overlay(tmp_path, game):
    replay_js = json.dumps(str(ROOT / "ai" / "eye" / "replay.js"))
    catalogue = json.dumps(str(ROOT / "ai" / "catalog" / "looks.json"))
    ask = """(() => {
      const {replaysOf} = require(%s), looks = JSON.parse(fs.readFileSync(%s));
      const {Replay} = replaysOf(Sight, AT);
      const replay = new Replay(sight.tables, looks, answers[0]);
      const idle = '74|1|0||0', moving = '74|101|1||0', melee = '74|106|0||0', death = '74|113|0||0';
      const means = {[idle]: {body: 'stands'}, [moving]: {body: 'walks'}, [melee]: {body: 'fights'}, [death]: {body: 'dies'}};
      const archer = (nr, uid, owner, state) => ({nr, uid, owner, kind: 74, x: 200, y: 200, is: means[state],
        life: {uid, born: 1, ticks: [1], tiles: [80200], did: [[1, state]]}});
      const units = [archer(4, 17, 3, idle), archer(5, 23, 3, moving), archer(8, 39, 2, idle),
        archer(6, 25, 3, melee), archer(7, 29, 3, death)];
      replay.at(1, {units, houses: [], plants: [], means});
      return units.map(({nr}) => {
        const layers = [];
        replay.person(nr, 0, 0, 8, 0, {people: true}, (gm, frame, colour) => layers.push([gm, colour]), () => {});
        return layers;
      });
    })()""" % (replay_js, catalogue)
    assert run(tmp_path, [answer(game)], ask) == [
        [[199, 1], [194, 4]],
        [[199, 6], [194, 4]],
        [[199, 0], [194, 3]],
        [[199, 5], [194, 4]],
        [[199, 7], [194, 4]],
    ]


@node
def test_a_replayed_house_hides_no_tile_of_its_own_and_a_wall_hides_what_lies_behind_it(
    tmp_path, game
):
    replay_js = json.dumps(str(ROOT / "ai" / "eye" / "replay.js"))
    catalogue = json.dumps(str(ROOT / "ai" / "catalog" / "looks.json"))
    ask = """(() => {
      const {replaysOf} = require(%s), looks = JSON.parse(fs.readFileSync(%s));
      const {Replay} = replaysOf(Sight, AT);
      const replay = new Replay(sight.tables, looks, answers[0]);
      const ground = new Uint8Array(160000).fill(1), height = new Uint8Array(160000).fill(8);
      const houses = [{nr: 1, uid: 20, owner: 3, kind: 1, x: 200, y: 200, wide: 4, deep: 4, health: 100, most: 100}];
      const its = {units: [], houses, plants: [], book: {units: new Map()}};
      const rows = () => { const all = []; for (let y = 200; y < 204; y++) for (let x = 200; x < 204; x++) all.push(replay.sideRows[replay.tile(x, y)]); return all; };
      const shown = [0, 1, 2, 3].map(turn => { replay.at(1, {...its, earth: {ground, height, version: 1}}, turn); return rows(); });
      replay.at(1, {...its, earth: {ground, height, version: 1}}, 0);
      const wall = 204 * 400 + 204; ground[wall] = 7; height[wall] = 98;
      replay.at(2, {...its, earth: {ground, height, version: 2}}, 0);
      const behind = rows(), side = replay.sideRows[replay.tile(204, 204)];
      ground[wall] = 1; height[wall] = 8;
      replay.at(3, {...its, earth: {ground, height, version: 3}}, 0);
      return {samples: looks.houses[1].map(one => Math.max(...one[5].map(tile => tile[6]))), shown, behind, side, after: rows()};
    })()""" % (replay_js, catalogue)
    its = run(tmp_path, [answer(game)], ask)
    assert (
        max(its["samples"]) == 255
    )  # the samples were taken where something stood before them: that must not come along
    assert its["shown"] == [[0] * 16] * 4 and its["after"] == [0] * 16
    assert its["side"] == 90  # # source: made up for this test, a wall of 98 on ground of 8
    assert [n for n, rows in enumerate(its["behind"]) if rows == 255] == [
        0,
        5,
        10,
        15,
    ]  # straight behind the wall on the screen


def test_the_hovels_of_a_player_go_round_through_their_looks_as_he_builds_them(tmp_path, game):
    replay_js = json.dumps(str(ROOT / "ai" / "eye" / "replay.js"))
    catalogue = json.dumps(str(ROOT / "ai" / "catalog" / "looks.json"))
    ask = """(() => {
      const {replaysOf} = require(%s), looks = JSON.parse(fs.readFileSync(%s));
      const {Replay} = replaysOf(Sight, AT);
      const replay = new Replay(sight.tables, looks, answers[0]);
      // who built what, in this order: the second one of player 3 is gone by now
      const all = [[11, 3, 1], [12, 4, 1], [13, 3, 1], [14, 3, 3], [15, 3, 1]];
      const book = {units: new Map(), houses: new Map(all.map(([uid, owner, kind]) => [uid, {uid, what: [owner, kind]}]))};
      const houses = [11, 12, 15].map((uid, i) => ({nr: i + 1, uid, owner: uid === 12 ? 4 : 3, kind: 1, x: 190 + 6 * i, y: 200, wide: 4, deep: 4, health: 100, most: 100}));
      replay.at(1, {units: [], houses, plants: [], book});
      const first = Math.min(...[0, 1, 2, 3].flatMap(a => [0, 1, 2, 3].map(b => replay.gfx[replay.tile(190 + a, 200 + b)])));
      return houses.map(h => Math.min(...[0, 1, 2, 3].flatMap(a => [0, 1, 2, 3].map(b => replay.gfx[replay.tile(h.x + a, 200 + b)]))) - first);
    })()""" % (replay_js, catalogue)
    assert run(tmp_path, [answer(game)], ask) == [0, 0, 32]  # two looks further, each of 16 pieces


def test_replayed_tower_uses_each_tiles_standing_height_in_all_four_views(tmp_path, game):
    replay_js = json.dumps(str(ROOT / "ai" / "eye" / "replay.js"))
    catalogue = json.dumps(str(ROOT / "ai" / "catalog" / "looks.json"))
    ask = """(() => {
      const {replaysOf} = require(%s), looks = JSON.parse(fs.readFileSync(%s));
      const {Replay} = replaysOf(Sight, AT);
      const replay = new Replay(sight.tables, looks, answers[0]);
      const kind = 77, tiles = looks.houses[kind][0][5];
      const foot = tiles.find(tile => tile[8] & 0x400), roof = tiles.find(tile => tile[8] & 0x10000000);
      const camp = '1|8|0||0', repeat = '1|8|0||1';
      const units = [
        {nr: 1, uid: 11, kind: 70, owner: 3, x: 200 + foot[0], y: 200 + foot[1]},
        {nr: 2, uid: 12, kind: 70, owner: 3, x: 200 + roof[0], y: 200 + roof[1]},
        {nr: 3, uid: 13, kind: 74, owner: 3, x: 200 + roof[0], y: 200 + roof[1]},
        {nr: 4, uid: 14, kind: 1, owner: 3, x: 195, y: 200, did: [[1, camp], [6, repeat]]},
        {nr: 5, uid: 15, kind: 1, owner: 3, x: 195, y: 200, did: [[1, camp]], draw: [5, 8, 92, 0, 0, 0, 0, 156]},
      ].map(({did, ...u}) => ({...u, is: {body: 'stands'}, life: {uid: u.uid, born: 1, ticks: [1], tiles: [u.x + 400 * u.y], did: did || []}}));
      const houses = [{nr: 1, uid: 20, owner: 3, kind, x: 200, y: 200, wide: 6, deep: 6, health: 100, most: 100}];
      const its = {units, houses, plants: [], means: {}, fighters: [70, 74]};
      const U = AT.unit;
      const shown = (t, rotation) => {
        replay.at(t, its, rotation);
        const v = replay.units.view;
        return units.map(u => {
          const at = (u.nr - 1) * replay.units.size;
          return [v.getInt16(at + U.buildingHeight, true), v.getInt32(at + U.gfxNumber, true),
            v.getInt32(at + U.tile, true) === replay.worldOn(u.x, u.y)];
        });
      };
      return {poses: [0, 1, 2, 3].map(r => shown(8, r)), early: shown(1, 0)[3]};
    })()""" % (replay_js, catalogue)
    actual = run(tmp_path, [answer(game)], ask)
    for rotation, poses in enumerate(actual["poses"]):
        assert [row[0] for row in poses] == [2, 192, 0, 0, 92]
        assert all(row[2] for row in poses)
        assert poses[4][1] == 153 + (3 + rotation) % 4
    assert actual["poses"][0][3] == actual["early"]
