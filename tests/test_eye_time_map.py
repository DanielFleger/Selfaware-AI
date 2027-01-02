"""The map of the time on the page of the eye (ai/eye/scene.html): what everybody spent every tick of a storm on, and how much of it the
game's own rules tell. The page's reckoning runs in node, on lines as the eye's scribe writes them (ai/eye/lives.py)."""

import gzip
import importlib.util
import json
import re
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "ai" / "eye" / "scene.html").read_text(encoding="utf-8")
BOOK = re.search(r'<script id="book">(.*?)</script>', PAGE, re.S)[1]
HERS, HIS, ASSASSIN, LORD = 2, 3, 73, 55
WALKS = "73|101|1|strike_lord|0"
STANDS = "73|1|0|strike_lord|0"
CLIMBS = "73|127|0|strike_lord|0"
FIGHTS = "73|106|0|strike_lord|0"
WAITS = "73|1|0|strike_waits|0"
MEANS = {
    WALKS: {"body": "walks", "task": "attacks"},
    STANDS: {"body": "stands", "task": "attacks"},
    CLIMBS: {"body": "climbs", "task": "attacks"},
    FIGHTS: {"body": "fights", "task": "attacks"},
    WAITS: {"body": "stands", "task": "waits"},
    "55|1|0||0": {"body": "stands", "task": None},
}

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def run(lines, ask):
    """What `ask`, an expression of the page's language, gives after these lines."""
    code = (
        BOOK
        + "for (const line of %s) read(line);\nconst plain = m => Object.fromEntries(m);\n"
        % json.dumps(lines)
    )
    code += "process.stdout.write(JSON.stringify(%s));" % ask
    done = subprocess.run(
        ["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8"
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


class Match:
    """The lines of a match, put together from what each of its people does when."""

    def __init__(self):
        self.at = {1: {"w": MEANS}}

    def put(self, tick, letter, entry):
        self.at.setdefault(tick, {}).setdefault(letter, []).append(entry)

    def man(self, nr, tile, does, owner=HERS, kind=ASSASSIN, aim="u9"):
        """does: [(tick, key)]"""
        self.put(1, "n", [nr, 1000 + nr, owner, kind, tile, 100, 100])
        for tick, key in does:
            self.put(tick, "s", [nr, key, aim, 0])

    def goes(self, nr, *steps):
        for tick, tile in steps:
            self.at.setdefault(tick, {}).setdefault("m", []).extend([nr, tile])

    def lord(self, falls=None, last=400):
        self.man(9, 5000, [(1, "55|1|0||0")], HIS, LORD, 0)
        if falls:
            self.at.setdefault(falls, {})["h"] = [9, 0]
        self.at.setdefault(last, {})

    @property
    def lines(self):
        return [{"t": tick, **self.at[tick]} for tick in sorted(self.at)]


STORM = "storms(book, 55).map(s => ({...s, lord: null, aims: null, begins: plain(s.begins)}))"
SPENT = "(s => { const r = spent(book, s.begins, s.to); return {men: r.men.map(m => ({nr: m.life.nr, sums: m.sums, holes: m.holes})), tiles: plain(r.tiles)}; })(storms(book, 55)[0])"


def test_a_storm_ends_with_the_lord_s_health_and_not_with_his_body():
    match = Match()
    match.man(5, 100, [(10, WALKS), (60, FIGHTS)])
    match.man(6, 101, [(1, WAITS), (20, WALKS)])
    match.lord(falls=100)
    match.at[390] = {"g": [9, 1005]}
    (storm,) = run(match.lines, STORM)
    assert (storm["owner"], storm["enemy"], storm["from"], storm["to"]) == (HERS, HIS, 10, 100)
    assert storm["fell"] and storm["begins"] == {"1005": 10, "1006": 20}
    spent = run(match.lines, SPENT)
    # he struck for 40 ticks; what he did beside the dead one is not counted
    assert next(m for m in spent["men"] if m["nr"] == 5)["sums"]["fights"] == 40


def test_orders_with_nobody_between_them_are_two_storms_and_one_that_fails_ends_with_its_orders():
    match = Match()
    match.man(5, 100, [(10, WALKS), (50, WAITS), (200, WALKS), (250, WAITS)])
    match.lord()
    told = [(s["from"], s["to"], s["fell"]) for s in run(match.lines, STORM)]
    assert told == [(10, 50, False), (200, 250, False)]


def test_every_tick_is_told_once_and_by_what_he_did():
    match = Match()
    match.man(
        5, 100, [(10, WALKS), (42, STANDS), (62, WALKS), (78, CLIMBS), (98, FIGHTS), (118, WAITS)]
    )
    match.goes(5, (26, 101), (42, 102), (78, 103))
    match.lord()
    lines = match.lines
    (man,) = run(lines, SPENT)["men"]
    assert man["sums"] == {"free": 48, "stands": 20, "climbs": 20, "fights": 20}
    assert man["holes"] == [[42, 62, "stands", 102]]
    tiles = run(lines, SPENT)["tiles"]
    assert tiles["102"] == {"stands": 20, "free": 16} and tiles["103"] == {
        "climbs": 20,
        "fights": 20,
    }


def test_the_crowding_of_the_game_is_told_and_what_goes_beyond_it_is_not():
    match = Match()
    # alone on his tiles he takes 16 ticks for one, and that is measured here, not written down anywhere
    match.man(4, 300, [(10, WALKS), (90, WAITS)])
    match.goes(4, *[(26 + 16 * n, 301 + n) for n in range(4)])
    # two on one tile: the second waits one tick at each of the eight steps, 24 instead of 16
    match.man(5, 100, [(10, WALKS), (90, WAITS)])
    match.man(6, 100, [(10, WALKS), (90, WAITS)])
    match.goes(5, (34, 101), (50, 102), (66, 103), (82, 104))
    match.goes(6, (34, 111), (50, 112), (80, 113))  # and for the tile 112, alone, he takes 30
    match.lord()
    found = {m["nr"]: m for m in run(match.lines, SPENT)["men"]}
    assert "crowd" not in found[4]["sums"] and "slow" not in found[4]["sums"]
    assert found[6]["sums"]["crowd"] == 8 and found[6]["sums"]["slow"] == 14
    assert found[6]["holes"] == [[66, 80, "slow", 112]]
    # the lower number goes freely in the game: that he took as long as the other one is not told by it
    assert found[5]["sums"]["slow"] == 8 and "crowd" not in found[5]["sums"]


def test_nobody_is_held_up_by_who_only_stands_there():
    match = Match()
    match.man(4, 100, [(10, STANDS), (90, WAITS)])
    match.man(6, 99, [(10, WALKS), (90, WAITS)])
    match.goes(6, (26, 100), (50, 101), (66, 102), (82, 103))
    match.lord()
    found = {m["nr"]: m["sums"] for m in run(match.lines, SPENT)["men"]}
    assert found[6]["slow"] == 8 and "crowd" not in found[6]


def test_the_page_opens_a_match_from_its_file(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "eye_page_match", ROOT / "ai" / "eye" / "eye_page.py"
    )
    page = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(page)
    match = Match()
    match.man(5, 100, [(10, WALKS)])
    text = (
        json.dumps({"lives": 1, "map": "</script>"})
        + "\n"
        + "".join(json.dumps(line) + "\n" for line in match.lines)
    )
    loose, packed = tmp_path / "lives_1.jsonl", tmp_path / "lives_1.jsonl.gz"
    loose.write_text(text, encoding="utf-8", newline="\n")
    packed.write_bytes(gzip.compress(loose.read_bytes()))
    for path in (loose, packed):
        told = page.match_page(str(path), None, None, {}, {})
        assert told.count("</script>") == PAGE.count("</script>")
        inside = json.loads(re.search(r"const FIXED = (\{.*\});$", told, re.M)[1])
        assert gzip.decompress(page.base64.b64decode(inside["packed"])).decode("utf-8") == text
        assert inside["land"] is None and "fehlen" in inside["note"]


def test_tree_statuses_update_while_seeking_a_match():
    panel = PAGE[PAGE.index("let doingNow =") : PAGE.index("function drawGround()")]
    count = re.search(r"^const count = .*;$", PAGE, re.M)[0]
    ask = """(() => {
      const shown = new Set(), units = [], houses = [], marked = null;
      let plants = [{kind: 1, fares: 'grown', logs: 4}, {kind: 15, fares: 'ripe', logs: 0}];
      const tr = text => text, langText = (_, en) => en, number = String;
      const word = (part, state) => part + ':' + state;
      const el = (tag, text) => ({tag, text, children: [], append(node) { this.children.push(node); }});
      const panes = new Map(), $ = id => ({replaceChildren(...nodes) { panes.set(id, nodes); }});
      %s
      %s
      const labels = () => panes.get('trees').flatMap(node => node.children || [])
        .filter(node => node.tag === 'button').map(node => node.text);
      drawDoing();
      const before = labels();
      plants = [{kind: 1, fares: 'burns', logs: 4}, {kind: 15, fares: 'grows', logs: 0}];
      drawDoing();
      return [before, labels()];
    })()""" % (count, panel)
    assert run([], ask) == [["1 tree:grown", "1 tree:ripe"], ["1 tree:burns", "1 tree:grows"]]


def test_the_map_is_played_forwards_and_back():
    lines = [
        {"t": 1, "B": {"ground": [0, 5, 1, 159995], "height": [8, 160000]}},
        {"t": 5, "L": [10, 15, 8]},
        {"t": 9, "L": [10, 4, 0, 11, 7, 90]},
    ]
    ask = "[1, 5, 9, 4, 200].map(t => { const n = landAt(book, t); return [n.ground[4], n.ground[10], n.height[10], n.ground[11], n.height[11]]; })"
    dug = [0, 4, 0, 7, 90]
    assert run(lines, ask) == [[0, 1, 8, 1, 8], [0, 15, 8, 1, 8], dug, [0, 1, 8, 1, 8], dug]
    assert run([{"t": 1}], "landAt(book, 1)") is None


def test_the_game_s_date_is_reckoned_from_the_one_it_is_known_for():
    began = {"tick": 0, "year": 1181, "month": 0, "week": 0}
    ticks = [0, 49, 50, 799, 800, 9599, 9600, 13064]
    told = run(
        [], "%s.map(t => Object.values(dateAt(%s, t)))" % (json.dumps(ticks), json.dumps(began))
    )
    assert told == [
        [1181, 0, 1],
        [1181, 0, 1],
        [1181, 0, 2],
        [1181, 0, 16],
        [1181, 1, 1],
        [1181, 11, 16],
        [1182, 0, 1],
        [1182, 4, 6],
    ]
    # known in the middle of a week: that week has begun before
    middle = {"tick": 1070, "year": 1182, "month": 11, "week": 3}
    assert run([], "[1000, 1200].map(t => Object.values(dateAt(%s, t)))" % json.dumps(middle)) == [
        [1182, 11, 13],
        [1183, 0, 1],
    ]
    assert run([], "dateAt(undefined, 5)") is None


def sheet():
    spec = importlib.util.spec_from_file_location(
        "eye_page_facts", ROOT / "ai" / "eye" / "eye_page.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def a_map(path, year, month, packed=0):
    """A file with the directory of a map: two sections of four bytes, and before them the two that every map begins its list with."""
    numbers = [1001, 1033, 1056, 1057] + [0] * 146
    full, begins = [0, 0, 4, 4] + [0] * 146, [0, 0, 0, 4] + [0] * 146
    table = [full, full, numbers, [0, 0, packed, packed] + [0] * 146, begins]
    raw = b"head" + b"".join(struct.pack("<150I", *column) for column in table) + b"gap!"
    path.write_bytes(raw + struct.pack("<2I", year, month))


def test_the_date_a_map_begins_with_is_read_from_its_file(tmp_path):
    page, path = sheet(), tmp_path / "one.map"
    a_map(path, 1181, 7)
    assert page.start_date(path) == (1181, 7)
    a_map(path, 1181, 7, packed=1)
    assert page.start_date(path) is None
    path.write_bytes(b"no map")
    assert page.start_date(path) is None and page.start_date(tmp_path / "none.map") is None


def test_what_an_old_file_lacks_comes_from_the_match_s_own_file(tmp_path, monkeypatch):
    page = sheet()
    monkeypatch.setattr(page, "LIVES", str(tmp_path / "lives"))
    monkeypatch.setattr(page, "MATCHES", str(tmp_path / "matches"))
    for folder in ("lives", "matches"):
        (tmp_path / folder).mkdir()
    for seed in (77, 88):
        (tmp_path / "lives" / ("lives_%d_1_1.jsonl.gz" % seed)).write_bytes(b"")
    (tmp_path / "lives" / "titles.json").write_text('{"77": "Partie 3"}', encoding="utf-8")
    places = [
        {"place": 2, "team": 1, "ai_type": 0, "current_ai": 16},
        {"place": 3, "team": 2, "ai_type": 6, "current_ai": 5},
    ]
    with gzip.open(tmp_path / "matches" / "match_a.jsonl.gz", "wt") as file:
        file.write(json.dumps({"seed": 77, "map": "one", "places": places}) + "\n")
    a_map(tmp_path / "one.map", 1190, 2)
    found = page.recorded(str(tmp_path), {6: "Saladin"})
    assert found["77"]["title"] == "Partie 3" and found["77"]["began"] == 77
    assert [(p["place"], p["team"], p["name"]) for p in found["77"]["players"]] == [
        (2, 1, "SamurAI"),
        (3, 2, "Saladin"),
    ]
    assert found["77"]["date"] == {"tick": 0, "year": 1190, "month": 2, "week": 0}
    assert found["88"] == {"began": 88}  # nobody has written down more about this one


def test_every_sort_of_ground_has_a_word_and_a_colour_of_its_own():
    page = sheet()
    numbers = {number for *_, number in page.scenes.LOOKS} | {page.scenes.GROUND}
    told = re.search(r"const LOOKS = \{(.*?)\};", PAGE, re.S)[1]
    rows = re.findall(r"(\d+): \['([^']+)', (\[[\d,]+\])\]", told)
    assert {int(number) for number, *_ in rows} == numbers
    assert len({word for _, word, _ in rows}) == len({rgb for *_, rgb in rows}) == len(rows)
