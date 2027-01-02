"""ai/eye/eye_page.py --serve: the page with the map of everybody (ai/eye/scene.html), and what its server answers. The game's
memory is a stand-in (test_eye_tells_everything.Game); the eye, its files, Windows' notice of a change and the server are real."""

import base64
import gzip
import http.client
import importlib.util
import json
import sys
import threading
from pathlib import Path

import pytest

pytest.importorskip("lupa")

import test_eye_tells_everything as world  # noqa: E402

pytestmark = pytest.mark.skipif(
    sys.platform != "win32", reason="the page server uses Windows calls"
)
ROOT = Path(__file__).resolve().parent.parent


def load(name, *path):
    spec = importlib.util.spec_from_file_location(name, ROOT.joinpath(*path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def game(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    game = world.Game(tmp_path)
    game.building(7, world.HUT, world.HERS, (110, 200), entry=(111, 203), workers=[4], places=1)
    game.unit(4, world.WOODCUTTER, world.HERS, (100, 200), u338=7)
    game.unit(5, world.ASSASSIN, world.HERS, (101, 200))
    game.unit(6, world.ARCHER, world.HIS, (120, 210))
    game.tree(1, world.OLIVE, (120, 200))
    game.ground(world.IRON, *[(130 + a, 200) for a in range(4)])
    game.walk(4, (100, 200), [2, 3])
    # what an assassin takes off an archer in a tick
    melee = world.KINDS + 0xF14 + 4 * (80 * world.ASSASSIN + world.ARCHER)
    game.put(melee, "<i", 250)
    game.put(world.TILE_MAP + world.LOGIC + 4 * game.tile(105, 205), "<I", 0x1000)
    game.look()
    return game


@pytest.fixture
def ask(game, tmp_path, monkeypatch):
    """A function that asks the running server something and gives back (status, answer)."""
    page = load("eye_page_served", "ai", "eye", "eye_page.py")
    monkeypatch.setattr(page, "OUT", str(tmp_path / "page" / "SAI_auge_live.html"))
    monkeypatch.setattr(page, "LIVES", str(tmp_path / "lives"))
    monkeypatch.setattr(page, "MATCHES", str(tmp_path / "matches"))
    running, real = [], page.ThreadingHTTPServer

    class Server(real):
        def __init__(self, *arguments):
            super().__init__(*arguments)
            running.append(self)
            ready.set()

    ready = threading.Event()
    monkeypatch.setattr(page, "ThreadingHTTPServer", Server)
    source, names = str(game.folder / "eye.json"), page.names()
    threading.Thread(target=page.serve, args=(source, *names), daemon=True).start()
    ready.wait()

    def get(path):
        line = http.client.HTTPConnection("127.0.0.1", running[0].server_address[1])
        line.request("GET", path)
        answer = line.getresponse()
        body = answer.read()
        line.close()
        raw = path == "/" or path.startswith("/recordings/file?") or answer.status != 200
        return answer.status, body if raw else json.loads(body)

    def post(path, what, **headers):
        host = "127.0.0.1:%d" % running[0].server_address[1]
        line = http.client.HTTPConnection(host)
        own = {"Origin": "http://" + host, "Content-Type": "application/json"}
        line.request("POST", path, json.dumps(what), {**own, **headers})
        answer = line.getresponse()
        body = answer.read()
        line.close()
        return answer.status, json.loads(body) if answer.status == 200 else body

    get.page, get.post = page, post
    yield get
    running[0].shutdown()
    running[0].server_close()


def test_the_page_gets_everybody_and_all_about_the_one_who_was_clicked(ask):
    status, body = ask("/")
    assert status == 200
    assert b'id="languages"' in body and b"/*EYE_I18N*/" not in body
    assert b"eyeI18n = (()" in body
    names = ask("/names")[1]
    assert names["units"]["73"] == "Meuchelmörder" and names["buildings"]["3"] == "Holzfällerhütte"
    assert names["words"]["body"]["walks"]["de"] == "läuft" and 73 in names["fighters"]
    assert names["words"]["tree"]["grown"]["de"] and names["trees"]["1"] == "Olivenbaum"
    look = ask("/look?after=&pick=u5")[1]
    first = look["lines"][0]
    assert look["match"] and [row[0] for row in first["n"]] == [4, 5, 6]
    assert [row[0] for row in first["N"]] == [7] and [row[0] for row in first["T"]] == [1]
    # every key somebody has comes with what it means
    assert {row[1] for row in first["s"]} == first["w"].keys()
    iron = look["deposits"][0]
    assert (iron["ware"], iron["many"], iron["free"], iron["enough"]) == (6, 4, 4, True)
    assert look["ways"] is None and look["entries"] == [[111, 203]]
    assert ask("/look?after=&ways=1")[1]["ways"] == [[4, 100, 200, 101, 200, 102, 201]]
    his = look["pick"]
    assert his["tile"] == [101, 200] and len(his["record"]) > 200
    assert his["hits"] == [[world.ARCHER, 250]] and his["cause"]["by"]
    assert ask("/look?after=&pick=t1")[1]["pick"]["logs"] == 9
    its = ask("/look?after=&pick=b7")[1]["pick"]
    assert its["fares"] == "runs" and its["workers"] == [4] and len(its["record"]) > 150
    for nobody in ("u99", "b0", "x1", "u99999999", "../1", ""):
        assert ask("/look?after=&pick=" + nobody)[1]["pick"] is None
    assert ask("/else")[0] == 404


def test_the_next_look_comes_with_the_next_tick(game, ask):
    first = ask("/look?after=")[1]
    waiting, got = threading.Event(), []

    def wait():
        waiting.set()
        got.append(ask("/look?after=%d" % first["number"])[1])

    asking = threading.Thread(target=wait)
    asking.start()
    waiting.wait()
    game.put(world.UNITS + 5 * 0x490 + 0xC4, "<h", 102)
    game.look()
    asking.join()
    assert got[0]["number"] == first["number"] + 1 and got[0]["tick"] == first["tick"] + 1
    assert got[0]["lines"][-1]["m"] == [5, 400 * 200 + 102]


def test_a_page_gets_only_the_lines_it_does_not_have(game, ask):
    first = ask("/look?after=")[1]
    assert first["line"] == len(first["lines"]) == 1 and first["rest"] == 0
    game.put(world.UNITS + 5 * 0x490 + 0xC4, "<h", 102)
    game.look()
    more = "/look?after=%d&book=%d&line=%d"
    second = ask(more % (first["number"], first["book"], first["line"]))[1]
    assert [line["t"] for line in second["lines"]] == [second["tick"]] and second["line"] == 2
    # a page that holds another match gets this one from its beginning
    assert len(ask("/look?after=&book=99&line=1")[1]["lines"]) == 2


def test_only_listed_recordings_can_be_opened_and_packed_copies_win(ask):
    folder = Path(ask.page.LIVES)
    folder.mkdir(exist_ok=True)
    name = "lives_1798737584_1_1.jsonl"
    content = b'{"lives":1}\n{"t":1}\n'
    (folder / name).write_bytes(content)
    (folder / (name + ".gz")).write_bytes(gzip.compress(content))
    (folder / "titles.json").write_text("{}", encoding="utf-8")

    status, listed = ask("/recordings")
    assert status == 200
    (one,) = [entry for entry in listed["recordings"] if entry["seed"] == 1798737584]
    assert (one["file"], one["tick"], one["part"]) == (name + ".gz", 1, 1)
    assert one["folder"] == str(folder) == listed["folders"][0]
    status, raw = ask("/recordings/file?name=" + name + ".gz")
    assert status == 200 and gzip.decompress(raw) == content
    assert ask("/recordings/file?name=titles.json")[0] == 404


def test_a_recording_of_another_folder_is_named_noted_and_cut_from_the_page(ask, tmp_path):
    drive, name = tmp_path / "drive", "lives_77_1_1.jsonl.gz"
    drive.mkdir()
    lines = [{"lives": 1, "seed": 77, "map": "one"}]
    lines += [{"t": 1, "n": [[4, 1004, 2, 73, 900, 50, 100]]}, {"t": 5, "m": [4, 901]}]
    lines += [{"t": 9, "m": [4, 902]}]
    packed = gzip.compress("".join(json.dumps(line) + "\n" for line in lines).encode())
    (drive / name).write_bytes(packed)
    found = ask.post("/recordings/folder", {"add": str(drive)})[1]
    its = lambda: [one for one in found["recordings"] if one["seed"] == 77]  # noqa: E731
    assert found["added"] and [one["file"] for one in its()] == [name]
    assert gzip.decompress(ask("/recordings/file?name=" + name)[1]) == gzip.decompress(packed)
    ask.post("/recordings/name", {"file": name, "title": "Der Sturm"})
    found = ask.post("/recordings/mark", {"file": name, "tick": 5, "text": "hier"})[1]
    (one,) = its()
    assert one["title"] == "Der Sturm" and one["marks"] == [{"tick": 5, "text": "hier"}]
    cut = {"file": name, "from": 5, "to": 9, "title": "Ende"}
    found = ask.post("/recordings/cut", cut)[1]
    told = gzip.decompress(ask("/recordings/file?name=" + found["file"])[1]).decode().splitlines()
    assert json.loads(told[1])["n"] == [[4, 1004, 2, 73, 901, 50, 100]] and len(told) == 3
    assert ask.post("/recordings/cut", {**cut, "from": 9})[1]["trouble"]
    # nothing was written beside the recordings of the other folder
    assert [path.name for path in drive.iterdir()] == [name]
    assert (drive / name).read_bytes() == packed


def test_only_the_page_itself_may_change_the_shelf(ask, tmp_path):
    for headers in ({"Origin": "http://elsewhere"}, {"Content-Type": "text/plain"}):
        assert ask.post("/recordings/folder", {"add": str(tmp_path)}, **headers)[0] == 403
    assert ask.post("/recordings/name", {"file": "../x", "title": "x"})[0] == 404
    assert ask.post("/else", {})[0] == 404


def test_a_long_match_comes_in_pieces(game, ask, monkeypatch):
    first = ask("/look?after=")[1]
    for number in range(first["number"], first["number"] + 3):
        game.look()
        ask("/look?after=%d" % number)
    page = ask.page
    monkeypatch.setattr(page, "MOST_LINES", 3)
    piece = ask("/look?after=")[1]
    assert (piece["line"], piece["rest"]) == (3, 1)
    rest = ask("/look?after=&book=%d&line=3" % piece["book"])[1]
    assert (rest["line"], rest["rest"], len(rest["lines"])) == (4, 0, 1)


def test_the_map_of_the_page_shows_the_ground_and_who_stands_on_it(ask):
    land = ask("/land")[1]
    ground, sites = (base64.b64decode(land[part]) for part in ("ground", "sites"))
    at = lambda x, y: 400 * y + x  # noqa: E731
    assert ground[at(0, 0)] == 0 and ground[at(100, 200)] == 1 and ground[at(105, 205)] == 1
    assert sites[2 * at(112, 202)] == 7 and sites[2 * at(113, 202)] == 0
    assert ground[at(130, 200)] == 13 and len(base64.b64decode(land["areas"])) == 2 * 400 * 400
    assert land["number"] == ask("/look?after=")[1]["land"]


def test_a_fixed_page_needs_no_server_and_no_text_of_the_game_can_break_it(game):
    page = load("eye_page_fixed", "ai", "eye", "eye_page.py")
    scene = game.look()
    data = {"map": "</script><b>", "players": []}
    names = page.names()
    monkey = page.fixed_page(scene, None, *names) + page.json.dumps(page.page_look(scene, data, {}))
    assert "const FIXED = null" not in monkey and '"u5":{' in monkey and '"b7":{' in monkey
    assert '"t1":{' in monkey and '"lines":[{"t":' in monkey.replace(": ", ":")
    text = page.fixed_page(scene, None, *names, note="</script>")
    assert text.count("</script>") == page.fixed_page(scene, None, *names).count("</script>")


def test_who_sits_on_a_place_is_told_as_the_game_counts(game):
    page = load("eye_page_names", "ai", "eye", "eye_page.py")
    lords = page.names()[2]
    # the numbers of the match of 27.12.2026: a person, SamurAI on a place she has taken over, the Wolf
    seats = [(0, 0), (16, 0), (4, 5), (4, 0)]
    told = [page.player_name({"current_ai": now, "ai_type": kind}, lords) for now, kind in seats]
    assert told == ["Mensch", "SamurAI", "Wolf", "Wolf"]


def test_the_starter_puts_the_tasks_where_the_scene_reads_them(game, monkeypatch):
    run = load("run_for_the_tasks", "ai", "run.py")
    show, seed = run.task_file(str(game.folder)), game.look().seed
    home = ("guard_home", "move", (101, 200))
    show(world.HERS, seed, 100, {5: home})
    his = game.look().unit(5)
    assert his["task"] == "guards" and his["order"] == ("guard_home", "move", [101, 200])
    path = game.folder / "tasks2.json"
    before = path.read_bytes()
    show(world.HERS, seed, 101, {5: home})  # nothing has changed: the file stays as it is
    assert path.read_bytes() == before
    with monkeypatch.context() as held:  # somebody has the file open just then
        held.setattr(run.os, "replace", lambda *_: (_ for _ in ()).throw(PermissionError()))
        show(world.HERS, seed, 102, {5: ("strike_lord", "attack", 6)})
    assert game.look().unit(5)["task"] == "guards"
    show(world.HERS, seed, 103, {5: ("strike_lord", "attack", 6)})
    assert game.look().unit(5)["task"] == "attacks"
    # an earlier moment was loaded and her orders are the same: they hold for it, too
    game.tick = 50
    assert game.look().unit(5)["order"] is None
    show(world.HERS, seed, 50, {5: ("strike_lord", "attack", 6)})
    assert game.look().unit(5)["task"] == "attacks"
    show.forget(world.HERS)  # she plays there no longer: nobody knows what they are there for
    assert not path.exists() and game.look().unit(5)["order"] is None


def test_the_next_man_with_a_fallen_mans_number_has_none_of_his_orders(game):
    seed = game.look().seed
    orders = {"5": ["strike_lord", "attack", 6]}
    path = game.folder / "tasks2.json"
    path.write_text(json.dumps({"seed": seed, "tick": 1, "units": orders}))
    assert game.look().unit(5)["task"] == "attacks"
    game.put(world.UNITS + 5 * 0x490 + 0x98, "<i", 7777)
    his = game.look().unit(5)
    assert (his["order"], his["task"]) == (None, "free")


@pytest.mark.parametrize(
    "text", ["[]", '{"units": 3}', '{"units": {"5": null}, "seed": 0, "tick": 1}', "{"]
)
def test_a_file_of_orders_that_is_none_is_left_alone(game, text):
    (game.folder / "tasks2.json").write_text(text)
    assert game.look().unit(5)["order"] is None


def test_the_page_goes_on_after_a_view_that_goes_wrong(game, monkeypatch):
    page = load("eye_page_trouble", "ai", "eye", "eye_page.py")
    newest = page.Newest(str(game.folder / "eye.json"))
    looks = []

    def wait(_):
        goes_wrong = len(looks) % 2 == 0  # the first and the third view
        with newest.new:  # another thread writes it down
            newest.new.wait_for(lambda: (newest.trouble is not None) == goes_wrong)
            looks.append(newest.trouble)
        if len(looks) == 3:
            raise SystemExit
        game.look()

    take = newest.scribe.take
    monkeypatch.setattr(
        newest.scribe, "take", lambda *a: take(*a) if looks and looks[-1] else 1 / 0
    )
    game.look()
    with pytest.raises(SystemExit):
        newest.follow(None, wait)
    assert "ZeroDivisionError" in looks[0] and looks[1] is None
    scene, _, book, lines = newest.after(None)
    assert book == 1 and lines and scene.tick == newest.scene.tick
