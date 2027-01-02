"""Playing a match on the page (ai/eye/scene.html): by the clock, forwards and backwards, and the ground of an earlier tick. The
browser's own clock is a stand-in that the test moves on."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "ai" / "eye" / "scene.html").read_text(encoding="utf-8")
node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def part(begin, end):
    start = PAGE.index(begin)
    return PAGE[start : PAGE.index(end, start)]


def run(code):
    done = subprocess.run(["node", "-"], input=code, capture_output=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def playing(what):
    """The page's own code for playing over a match from tick 100 to 1000, and what the test does with it."""
    return run(
        """
const book = {first: 100, last: 1000}, look = {}, still = true, boxes = {}, shown = [];
const $ = id => boxes[id] ||= {value: '', options: [], selectedIndex: 0, replaceChildren(...all) { this.options = all; }};
const tr = (text, its) => text.replace('{n}', its?.n), number = String, el = (kind, text) => ({text}), addEventListener = (what, does) => { boxes[what] = does; };
let clock = 100, tick = 100, playing = 0, live = false, next = null, moments = 0;
const moment = t => { clock = t; tick = Math.floor(t); moments++; }, requestAnimationFrame = does => { next = does; return 1; };
const show = () => shown.push('all'), draw = () => shown.push('picture'), drawClock = () => {}, drawTime = () => {}, follows = () => {}, run = () => {}, newest = () => book.last;
"""
        + part("function wind(t)", "// ---- which match this is")
        + "drawSpeeds(); const at = now => { const does = next; next = null; does(now); };\n"
        + what
    )


@node
def test_the_match_goes_on_by_the_clock_however_long_a_picture_takes():
    found = playing("""
$('speed').value = '40'; start(1); const seen = [];
for (const now of [5000, 5010, 5500, 6000]) { at(now); seen.push([clock, tick]); }
console.log(JSON.stringify([seen, moments]));
""")
    # the first picture only looks at the clock; between two ticks nobody is looked up anew
    assert found == [[[100, 100], [100.4, 100], [120, 120], [140, 140]], 2]


@node
def test_it_plays_backwards_and_stops_at_both_ends():
    found = playing("""
const seen = []; $('speed').value = '1000';
moment(600); start(-1); at(0); at(250); seen.push([tick, playing]); at(700); seen.push([tick, playing, next]);
start(1); at(0); at(400); seen.push([tick, playing]); at(5000); seen.push([tick, playing, live, next]);
start(1); at(0); seen.push([tick, playing]); start(1); seen.push([tick, playing]);
console.log(JSON.stringify(seen));
""")
    assert found == [
        [350, -1000],
        [100, 0, None],  # the beginning of the match
        [500, 1000],
        [1000, 0, True, None],  # its end
        [100, 1000],  # from the end it begins anew
        [100, 0],  # the same button again: it stands
    ]


@node
def test_the_speed_changes_while_it_plays_and_a_single_tick_stops_it():
    found = playing("""
const seen = [$('speed').options.map(o => o.value).join(), $('speed').value]; const s = $('speed');
s.value = '40'; start(-1); moment(500); at(0); s.value = '400'; s.onchange(); at(100); seen.push([tick, playing]);
step(1); seen.push([tick, clock, playing]); step(-1); step(-1); seen.push([tick, playing]);
console.log(JSON.stringify(seen));
""")
    assert found == ["4,10,20,40,90,200,400,1000,4000", "200", [460, -400], [461, 461, 0], [459, 0]]


@node
def test_time_away_from_the_page_is_not_made_up_for():
    found = playing("""
$('speed').value = '40'; start(1); at(0); at(100); boxes.visibilitychange(); at(900000); at(900100); console.log(JSON.stringify(clock));
""")
    assert found == 108


@node
def test_a_new_trade_is_known_by_what_somebody_does_where_no_line_tells_it():
    lines = [
        {"t": 1, "n": [[5, 1005, 3, 1, 950, 10, 10]], "s": [[5, "1|0|0||0", 0, 0]]},
        {"t": 4, "s": [[5, "4|4|0||0", "b7", 0]]},
        {"t": 6, "s": [[5, "4|1|0||0", 0, 0]]},
        {"t": 9, "k": [[5, 3, 22, 50]], "s": [[5, "22|1|0||0", 0, 0]]},
    ]
    found = run(
        part("const newBook = ", "let book = newBook();")
        + "let book = newBook();\n"
        + part("function read(line)", "// ----")
        + f"{json.dumps(lines)}.forEach(read); console.log(JSON.stringify(book.units.get(1005).been));"
    )
    assert found == [[1, 3, 1, 10], [4, 3, 4, 10], [9, 3, 22, 50]]


@node
def test_the_ground_of_an_earlier_tick_is_laid_back():
    found = run(
        part("function landAt(book, t)", "// The game's date at a tick")
        + """
const turns = [[10, [1, 5, 50, 2, 6, 60]], [20, [1, 7, 70, 1, 8, 80]], [30, [3, 9, 90]]];
const fresh = () => ({land: {ground: Uint8Array.of(1, 1, 1, 1), height: Uint8Array.of(8, 8, 8, 8), turns, at: 0}}), book = fresh(), out = [];
for (const t of [5, 30, 29, 10, 9, 25, 0, 40]) {
  const before = book.land.version, its = landAt(book, t), straight = landAt(fresh(), t), same = ['ground', 'height'].every(k => its[k].join() === straight[k].join());
  out.push([t, same, book.land.version !== before]);
}
console.log(JSON.stringify([out, [...landAt(book, 20).ground]]));
"""
    )
    ticks = [5, 30, 29, 10, 9, 25, 0, 40]
    assert found == [[[t, True, True] for t in ticks], [1, 8, 6, 1]]
