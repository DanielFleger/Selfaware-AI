"""ai/eye/shelf.py: where recorded matches lie, what somebody notes about them, and pieces cut out of them."""

import gzip
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("samurai_shelf", ROOT / "ai" / "eye" / "shelf.py")
shelf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shelf)

GROUND = {"ground": [1, 160000], "height": [8, 160000]}
LINES = [
    {"t": 1, "B": GROUND, "w": {"73|1|0||0": {"does": "steht"}}, "c": 1000}
    | {"n": [[4, 1004, 2, 73, 900, 50, 100], [5, 1005, 3, 1, 950, 10, 10]]}
    | {"s": [[4, "73|1|0||0", 0, 0]], "V": [[4, 8, 0, 0, 0, 0, 0, 0]]}
    | {"N": [[7, 2007, 2, 3, 905, 3, 3, 400, 0]], "S": [[7, "runs", 400, 1, 0, 0]]}
    | {"T": [[1, 3001, 1, 910]], "U": [[1, "grown", 9, 4, None]], "p": {"2": {"g15": 40000}}},
    {"t": 3, "m": [4, 901], "h": [4, 40], "L": [901, 4, 0], "p": {"2": {"g15": 39000, "army": 1}}},
    {"t": 6, "k": [[5, 3, 22, 20]], "S": [[7, "burns", 300, 0, 0, 0]], "g": [4, 0], "X": [1]},
    {"t": 8, "m": [5, 951], "G": [7], "N": [[7, 2008, 3, 22, 800, 3, 3, 500, 0]]}
    | {"S": [[7, "stands", 500, 0, 0, 0, 1]]},
    {"t": 9, "m": [5, 952]},
]


def put(folder, name, lines=LINES, **head):
    folder.mkdir(exist_ok=True)
    told = [{"lives": 1, "seed": 77, "map": "one", **head}, *lines]
    text = "".join(json.dumps(line) + "\n" for line in told)
    with gzip.open(folder / name, "wt", encoding="utf-8") as file:
        file.write(text)


def whole(lines):
    now = shelf.Moment()
    for line in lines:
        now.add(line)
    return now


@pytest.mark.parametrize("many", range(1, len(LINES) + 1))
def test_one_line_holds_all_that_the_lines_before_it_told(many):
    told = whole(LINES[:many]).line()
    assert whole([json.loads(json.dumps(told))]).line() == told


def test_a_new_trade_is_known_by_what_somebody_does_where_no_line_tells_it():
    now = whole(LINES[:1] + [{"t": 2, "s": [[5, "4|4|0||0", "b7", 0]]}])
    assert now.units[5]["kind"] == 4 and now.units[5]["owner"] == 3 and now.units[4]["kind"] == 73


@pytest.mark.parametrize("begin", range(1, 9))
def test_a_piece_goes_on_as_the_match_did(tmp_path, begin):
    put(tmp_path / "home", "lives_77_1_1.jsonl.gz")
    kept = shelf.Shelf(str(tmp_path / "home"))
    name = kept.cut("lives_77_1_1.jsonl.gz", begin, 9, "Mein Stück", "warum")
    path = kept.files()[name].path
    head, now = shelf.moment_of(path, begin)
    assert head["cut"] == {"file": "lives_77_1_1.jsonl.gz", "from": begin, "to": 9}
    assert now.line() == shelf.moment_of(str(tmp_path / "home" / "lives_77_1_1.jsonl.gz"), begin)[
        1
    ].line(begin)
    assert shelf.moment_of(path, 9)[1].line() == whole(LINES).line()
    (own,) = [one for one in kept.listed() if one["file"] == name]
    assert own["title"] == "Mein Stück" and own["note"] == "warum"


def test_a_second_piece_from_the_same_tick_does_not_go_over_the_first(tmp_path):
    put(tmp_path, "lives_77_1_1.jsonl.gz")
    kept = shelf.Shelf(str(tmp_path))
    first, second = (kept.cut("lives_77_1_1.jsonl.gz", 3, 9) for _ in range(2))
    assert first != second and len(kept.files()) == 3
    with pytest.raises(ValueError):
        kept.cut("lives_77_1_1.jsonl.gz", 9, 12)
    with pytest.raises(KeyError):
        kept.cut("../lives_77_1_1.jsonl.gz", 3, 9)


def test_folders_that_are_not_there_do_no_harm_and_home_counts_first(tmp_path):
    put(tmp_path / "drive", "lives_77_1_1.jsonl.gz")
    put(tmp_path / "drive", "lives_88_1_1.jsonl.gz")
    (tmp_path / "drive" / "titles.json").write_text('{"77": "dort", "88": "auch"}')
    kept = shelf.Shelf(str(tmp_path / "home"))
    assert kept.files() == {} and kept.add('"%s"' % (tmp_path / "drive"))
    assert not kept.add(str(tmp_path / "drive")) and not kept.add(str(tmp_path / "none"))
    assert not kept.add("drive")
    assert {one["title"] for one in kept.listed()} == {"dort", "auch"}
    kept.name("lives_77_1_1.jsonl.gz", "hier")
    assert {one["title"] for one in kept.listed()} == {"hier", "auch"}
    kept.name("lives_77_1_1.jsonl.gz", "")
    assert {one["title"] for one in kept.listed()} == {"dort", "auch"}
    (tmp_path / "drive").rename(tmp_path / "away")
    assert kept.files() == {} and len(kept.folders()) == 2
    kept.drop(str(tmp_path / "drive"))
    assert kept.folders() == [str(tmp_path / "home")]


def test_notes_stand_in_order_and_an_empty_one_goes(tmp_path):
    put(tmp_path, "lives_77_1_1.jsonl.gz")
    kept = shelf.Shelf(str(tmp_path))
    for tick, text in ((9, "zwei"), (3, "eins"), (9, "drei")):
        found = kept.mark("lives_77_1_1.jsonl.gz", tick, text)
    assert found == [{"tick": 3, "text": "eins"}, {"tick": 9, "text": "drei"}]
    assert kept.mark("lives_77_1_1.jsonl.gz", 3, " ") == [{"tick": 9, "text": "drei"}]
