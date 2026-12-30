"""What a match teaches (ai/record/memory.py), from records made up here: who won, what was good against what, where she fell back."""

import concurrent.futures
import gzip
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def load(folder, name):
    spec = importlib.util.spec_from_file_location(
        "samurai_" + name, ROOT / "ai" / folder / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


memory = load("record", "memory")
UNITS = "number owner type x y health target_unit target_building melee_target".split()
HOUSES = "number owner type x y fire".split()
LORD, FARMER, IDLE, ARCHER, RIDER, ASSASSIN, SLAVE = (
    55,
    13,
    1,
    22,
    74,
    73,
    71,
)  # source: shc-lexicon units.json
GRANARY, HOVEL = 19, 1  # source: ai/brain/raid.py WORTH
ME, FOE, FRIEND = 3, 2, 1  # source: chosen for these tests
HOME, HIS = (100, 100), (300, 300)  # source: chosen for these tests, further apart than any reach
LORDS = ((1, ME, LORD, HOME), (2, FOE, LORD, HIS))


def man(number, owner, kind, at, aims=0, house=0, blow=0):
    return [number, owner, kind, *at, 100, aims, house, blow]


def look(tick, *men, houses=()):
    lords = [man(*one) for one in LORDS if one[0] not in {m[0] for m in men}]
    return {
        "tick": tick,
        "units": {"columns": UNITS, "rows": [one for one in [*lords, *men] if one[1]]},
        "buildings": {"columns": HOUSES, "rows": [list(one) for one in houses]},
    }


GONE = man(2, 0, LORD, HIS)  # his lord is not on the map any more
LOST = man(1, 0, LORD, HOME)


def write(folder, *parts, teams=True, name="match_test", **head):
    """A record with these parts: [(its events, its snapshots)]."""
    places = [{"place": place, "current_ai": ai} for place, ai in ((FRIEND, 0), (FOE, 4), (ME, 16))]
    if teams:
        for one in places:
            one["team"] = 2 if one["place"] == FOE else 1
    lines = [
        {
            "kind": "header",
            "match": "m",
            "time_utc": "2026-12-30T00:00:00Z",
            "seat": ME,
            "seed": 7,
            "map": "Name",
            "places": places,
            **head,
        }
    ]
    for number, (events, snapshots) in enumerate(parts, 1):
        if number > 1:
            lines.append(
                {
                    "kind": "event",
                    "name": "resumed",
                    "tick": snapshots[0]["tick"],
                    "segment": number,
                    "parent": 1,
                }
            )
        lines += [
            {"kind": "event", "tick": snapshots[-1]["tick"], "name": "halted"},
            *({"kind": "event", "tick": 1, **one} for one in events),
        ]
        with gzip.open(
            folder / f"{name}.snapshots-{number}.jsonl.gz", "wt", encoding="utf-8"
        ) as out:
            out.writelines(json.dumps(one) + "\n" for one in snapshots)
    path = folder / f"{name}.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as out:
        out.writelines(json.dumps(one) + "\n" for one in lines)
    return str(path)


def one(folder, *snapshots, events=(), **how):
    found = memory.read(write(folder, (events, snapshots), **how))
    assert len(found) == 1
    return found[0]


def test_whoever_aimed_at_him_and_could_reach_him_has_killed_him(tmp_path):
    near = (HOME[0] + 20, HOME[1])
    before = look(
        1, man(5, ME, FARMER, HOME), man(6, FOE, RIDER, near, aims=5), man(7, FOE, ARCHER, near)
    )
    match = one(tmp_path, before, look(5, man(6, FOE, RIDER, near)))
    assert match["kills"] == [[FOE, RIDER, ME, 0, "home", 1, 1]]
    assert [one[:2] for one in match["part_lost"]] == [[FOE, "men"], [ME, "workers"]]


def test_an_order_from_long_ago_at_somebody_out_of_reach_has_killed_nobody(tmp_path):
    match = one(
        tmp_path,
        look(1, man(5, ME, SLAVE, HOME), man(6, FOE, RIDER, HIS, aims=5)),
        look(5, man(6, FOE, RIDER, HIS)),
    )
    assert match["kills"] == [] and match["unknown"] == [[ME, SLAVE, 1]]


def test_a_shooter_who_shoots_of_his_own_accord_is_told_by_his_reach_and_not_as_seen(tmp_path):
    far = (HOME[0] + 50, HOME[1])  # source: ai/catalog/fight.json, he reaches 54 tiles
    slave, rider = man(9, ME, SLAVE, far), man(6, FOE, RIDER, far, aims=9)
    match = one(tmp_path, look(1, slave, rider, man(5, ME, FARMER, HOME)), look(5, slave, rider))
    assert match["kills"] == [[FOE, RIDER, ME, 0, "home", 1, 0]]
    match = one(tmp_path, look(1, slave, rider, man(5, ME, IDLE, HOME)), look(5, slave, rider))
    assert match["kills"] == []  # who waits without work goes off by himself too


def test_of_those_who_only_stood_near_the_ones_within_half_their_reach_have_killed_him(tmp_path):
    near, far = (
        (HOME[0] + 20, HOME[1]),
        (HOME[0] + 50, HOME[1]),
    )  # source: ai/catalog/fight.json, both reach 54 tiles
    others = man(9, ME, SLAVE, far), man(6, FOE, RIDER, near, aims=9), man(7, FOE, ARCHER, far)
    match = one(tmp_path, look(1, *others, man(5, ME, IDLE, HOME)), look(5, *others))
    assert match["kills"] == [[FOE, RIDER, ME, 0, "home", 1, 0]]


def test_who_has_found_work_or_goes_with_his_lord_has_not_fallen(tmp_path):
    near = (HIS[0] + 1, HIS[1])
    before = look(
        1, man(5, FOE, IDLE, HIS), man(6, FOE, SLAVE, HIS), man(8, ME, ASSASSIN, near, blow=5)
    )
    then = look(
        5, man(5, FOE, FARMER, HIS), man(6, FOE, SLAVE, HIS), man(8, ME, ASSASSIN, near, blow=2)
    )
    match = one(tmp_path, before, then, look(9, GONE, man(8, ME, ASSASSIN, near)))
    assert match["kills"] == [] and match["unknown"] == []
    assert match["result"] == "won" and match["fell"] == [[FOE, 9, [[ME, ASSASSIN]]]]


def test_a_match_is_won_when_every_foe_has_fallen_and_open_when_one_is_left(tmp_path):
    assert one(tmp_path, look(1), look(5))["result"] == "open"
    assert one(tmp_path, look(1), look(5, GONE), look(9, GONE))["result"] == "won"
    assert one(tmp_path, look(1), look(5, LOST))["result"] == "lost"


def test_a_record_without_teams_counts_only_those_as_foes_she_has_fought(tmp_path):
    ally = man(3, FRIEND, LORD, (100, 300))
    events = [{"name": "strike_wave", "against": FOE}]
    match = one(tmp_path, look(1, ally), look(5, GONE, ally), events=events, teams=False)
    assert match["result"] == "won" and [one["foe"] for one in match["opponents"]] == [False, True]


def test_a_record_with_two_matches_is_told_apart_and_a_load_is_not_a_second_match(tmp_path):
    first, second = [look(1), look(500)], [look(2), look(400, GONE)]
    found = memory.read(write(tmp_path, ((), first), ((), second)))
    assert [(one["match"], one["end"], one["result"]) for one in found] == [
        ("m-1", 500, "open"),
        ("m-2", 400, "won"),
    ]
    loaded = memory.read(write(tmp_path, ((), first), ((), [look(300), look(400, GONE)])))
    assert [(one["match"], one["start"], one["end"]) for one in loaded] == [("m", 1, 400)]


def test_what_was_good_against_what_is_told_by_where_it_happened(tmp_path):
    near = (HIS[0] + 1, HIS[1])
    archers = man(5, FOE, ARCHER, HIS, aims=8), man(6, FOE, ARCHER, HIS)
    match = one(
        tmp_path,
        look(1, *archers, man(8, ME, ASSASSIN, near, blow=6), man(9, ME, ASSASSIN, near)),
        look(5, archers[0], man(9, ME, ASSASSIN, near)),
    )
    pairs = memory.counters(
        [match, dict(match, match="twin")]
    )  # two records of the same match count once
    price, attack = memory.units.price, pairs[ASSASSIN, ARCHER, "attack"]
    assert (attack["took"], attack["lost"], attack["matches"]) == (
        price(ARCHER),
        price(ASSASSIN),
        1,
    )
    assert pairs[ARCHER, ASSASSIN, "defence"]["took"] == price(ASSASSIN)
    # a worker is missed until another one comes, not for good
    rider = dict(match, kills=[[FOE, RIDER, ME, 0, "home", 3, 3]], match="other", mark="other")
    workers = memory.counters([rider])[RIDER, 0, "attack"]
    assert (
        workers["took"] == pytest.approx(3 * memory.takings.FALLS)
        and memory.takings.FALLS < memory.WORKER
    )


def test_where_she_fell_back_and_what_cost_her_most(tmp_path):
    phase, near = memory.PHASE, (HOME[0] + 5, HOME[1])
    farmers = [man(20 + n, ME, FARMER, HOME) for n in range(4)]
    his = [man(40 + n, FOE, FARMER, HIS) for n in range(3)]
    rider = man(60, FOE, RIDER, near, aims=20)
    start, later = look(1, *farmers, *his), look(phase + 1, *farmers, *his, rider)
    match = one(
        tmp_path, start, later, look(phase + 9, *his, rider), look(2 * phase + 1, *his, rider)
    )
    assert match["weak"]["tick"] == 2 * phase + 1 and match["weak"]["why"] == "workers"
    assert match["worst"] == {"tick": phase + 1, "why": "workers", "part": 1.0}
    assert [one["tick"] for one in match["phases"]] == [1, phase + 1, 2 * phase + 1]
    ahead = one(tmp_path, look(1, *farmers), look(9, *farmers))
    assert ahead["weak"] is None and ahead["worst"] is None


def test_a_house_that_burns_down_counts_and_one_its_owner_tears_down_does_not(tmp_path):
    slave = man(8, ME, SLAVE, HIS, house=70)
    houses = [(70, FOE, GRANARY, *HIS, 0), (71, FOE, HOVEL, *HIS, 0)]
    burning = [(70, FOE, GRANARY, *HIS, 1), (71, FOE, HOVEL, *HIS, 0)]
    after = look(9, man(8, ME, SLAVE, HIS))
    match = one(tmp_path, look(1, slave, houses=houses), look(5, slave, houses=burning), after)
    assert match["razed"] == [[ME, FOE, GRANARY, True, 1]]


def test_the_memory_keeps_a_match_once_and_no_name(tmp_path):
    (tmp_path / "in").mkdir()
    places = [
        {"place": FOE, "current_ai": 0, "team": 2},
        {"place": ME, "current_ai": 16, "team": 1},
    ]
    path = write(
        tmp_path / "in", ((), [look(1, man(6, FOE, RIDER, HOME)), look(5, GONE)]), places=places
    )
    memory.keep(memory.read(path), str(tmp_path / "out"))
    first = (tmp_path / "out" / "experience.json").read_bytes()
    memory.keep(memory.read(path), str(tmp_path / "out"))
    text = (tmp_path / "out" / "matches.jsonl").read_text(encoding="utf-8")
    assert len(text.splitlines()) == 1 and "Name" not in text and str(tmp_path) not in text
    assert (tmp_path / "out" / "experience.json").read_bytes() == first
    # of a human the way he plays is kept: here he came with riders
    assert list(json.loads(first)["humans"]) == [f"human:{RIDER}"]


def test_a_computer_player_is_kept_by_the_version_of_his_castles_and_his_logic(tmp_path):
    found = []
    for mark in ("old", "new"):
        game = {"lords": [{"current_ai": 4, "version": mark}]}
        found += memory.read(
            write(tmp_path, ((), [look(1), look(5, GONE)]), match=mark, seed=mark, game=game)
        )
    told = memory.experience(json.loads(json.dumps(found)))
    assert set(told["against"]) == {"4:old", "4:new"} and told["against"]["4:new"]["won"] == 1


def test_the_army_the_winner_ended_with(tmp_path):
    mine, his = man(8, ME, ASSASSIN, HOME), man(9, FOE, ARCHER, HIS)
    match = json.loads(json.dumps(one(tmp_path, look(1, mine, his), look(5, GONE, mine))))
    assert memory.ended_with(match) == {ASSASSIN: memory.units.price(ASSASSIN)}
    assert memory.experience([match])["ended_with"] == {str(ASSASSIN): 1.0}


def test_a_file_that_is_no_record_is_said(tmp_path):
    path = tmp_path / "match_x.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as out:
        out.write('{"kind": "event", "tick": 1}\n')
    with pytest.raises(ValueError, match="record"):
        memory.read(str(path))


def test_a_gap_in_the_record_still_counts_the_losses_but_names_nobody(tmp_path):
    before = look(1, man(5, ME, ARCHER, HOME), man(6, FOE, RIDER, HOME, aims=5))
    far = memory.UNSEEN + 10
    told = one(tmp_path, before, look(far, man(6, FOE, RIDER, HOME)))
    assert told["kills"] == [] and [ME, ARCHER, 1] in told["unknown"]
    assert told["worst"]["why"] == "men"


def test_who_is_unhurt_with_nobody_near_was_dismissed(tmp_path):
    whole = man(5, ME, ARCHER, HOME)
    whole[5] = memory.units.UNITS[ARCHER].health
    told = one(tmp_path, look(1, whole), look(11))
    assert told["unknown"] == [] and told["worst"] is None
    hurt = man(5, ME, ARCHER, HOME)
    assert one(tmp_path, look(1, hurt), look(11))["unknown"] == [[ME, ARCHER, 1]]


def test_those_who_aimed_at_him_share_him_by_heads(tmp_path):
    near = (HOME[0] + 2, HOME[1])
    archers = [man(10 + n, FOE, ARCHER, near, aims=5) for n in range(3)]
    before = look(1, man(5, ME, FARMER, HOME), man(6, FOE, RIDER, near, aims=5), *archers)
    told = {
        row[1]: row[5]
        for row in one(tmp_path, before, look(11, *before["units"]["rows"][3:]))["kills"]
    }
    assert told == {ARCHER: 0.75, RIDER: 0.25}


def test_two_records_of_one_match_count_once_and_two_matches_with_one_mark_twice(tmp_path):
    base = one(tmp_path, look(1), look(11))
    foes = [{"place": place, "foe": place == FOE} for place in (FRIEND, FOE)]
    mine = dict(base, opponents=foes, fell=[[FOE, 11, []]], result="won")
    # the other of her has fought somebody else, who has not fallen: nobody has won yet
    twin = dict(
        mine, match="n", me=4, opponents=[dict(foe, foe=foe["place"] == FRIEND) for foe in foes]
    )
    (both,) = memory.once([twin, mine])
    assert both["result"] == "open" and all(foe["foe"] for foe in both["opponents"])
    assert len(memory.once([mine, dict(mine, match="n", map="other")])) == 2
    assert len(memory.once([mine, dict(mine, match="n", time_utc="2026-12-30T05:00:00Z")])) == 2


def test_two_who_write_the_memory_at_once_lose_nothing(tmp_path):
    base = one(tmp_path, look(1), look(11))
    folder = tmp_path / "learned"

    def write_some(who):
        for number in range(10):
            memory.keep([dict(base, match="%s%s" % (who, number), mark=None)], str(folder))

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        list(pool.map(write_some, "ab"))
    lines = (folder / "matches.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 20
