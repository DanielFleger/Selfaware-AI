"""What a match teaches: read from its record (record.py) after it, one line for each match in data/research/lernen/matches.jsonl.

Three questions (order of 30.12.2026): who has won with what; what was good against what; where was she strong and where weak.
Everything is counted alike for every place, hers and the others', for a match between two others teaches as much. A computer player is
kept with the version of his castles and his logic, for a mod may change both. Of a human only how he played is kept - what he raised,
when he came, what he went at - and never who he is.

To whom somebody fell the game does not tell. Whom a unit aims at is its last order: it stays when he is long dead, and a shooter who shoots
of his own accord aims at nobody. So whoever aimed at the one who is gone and could reach him has killed him; else those who stood near
enough. Over 39 matches workers vanished 31 times as often with a shooter within half his reach as with none in reach, and 5 times as often
within all of it (DD-Berichte/SAI/belege/2026-12-30_richtig-rechnen/reach.txt). What was only near is kept apart from what was aimed.

What a loss is worth: a soldier his gold and weapons (units.py), a house what raid.WORTH says he can no longer do without it, a worker
what he would have brought until his house has paid for itself, where it is held against all a place has; to who killed him he counts as
long as he was missed, for another one comes (takings.FALLS). And each loss is told as part of all that place had: whoever has more can
afford more.

    py -3.11 ai/record/memory.py <match_....jsonl.gz>     this record (it may hold several matches)
    py -3.11 ai/record/memory.py --all                    every record that lies there, anew
"""

import collections
import contextlib
import datetime
import glob
import hashlib
import importlib.util
import json
import math
import os
import sys
from typing import NamedTuple

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "..", "data", "research")


def _load(folder, name):
    key = "samurai_" + name
    cached = sys.modules.get(key)
    if cached is not None:
        return cached
    path = os.path.join(HERE, "..", folder, name + ".py")
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(key, None)
        raise
    return module


record, units, raid = _load("record", "record"), _load("brain", "units"), _load("brain", "raid")
takings = _load("brain", "takings")

PEASANT = 1  # source: shc-lexicon units.json, UT_PEASANT
LORD = 55  # source: shc-lexicon units.json, UT_LORD
WORKERS = takings.WORKERS
WORKER = (
    12.8 * 15
)  # source: ai/catalog/worths.json (an apple farmer brings 12.8 gold a month) times ai/brain/economy.py PAYBACK_MONTHS
RELOAD = {
    22: 129,
    70: 90,
    23: 228,
    74: 78,
}  # source: ai/brain/volley.py HARDER (22, 70, 23) and tactics.json mil.horse_archer_kite
PHASE = 2000  # source: own choice SAI 30.12.2026 - in steps of so many ticks a match is told; it changes no count
NEAR = 40  # source: ai/brain/situation.py THREAT_RADIUS - what stands that near a lord's home stands at his castle
BLOW = 2  # source: own choice SAI 30.12.2026, tiles - who fights hand to hand and stands that near can have struck
UNSEEN = 50  # source: own choice SAI 30.12.2026, a game day - who is gone after a longer gap in the snapshots fell to nobody we saw
FRESH = record.FRESH


def split(lines):
    """[[part, ...]] - the parts of a record (record.parts) by match. A game keeps its mark when a new match is started from its menu, so
    until 30.12.2026 one record could hold several: whatever begins on the first day is a new one, not a load."""
    found = []
    for part in record.parts(lines):
        if not found or part["start"] < FRESH <= max(one["end"] for one in found[-1]):
            found.append([])
        found[-1].append(part)
    for group in found:
        numbers = {part["number"] for part in group}
        for part in group:
            part["parent"] = (
                part["parent"] if part["parent"] in numbers and part is not group[0] else None
            )
    return found


def seen(path, group):
    """The snapshots of one match as it stood at its end, one after the other."""
    files = dict(record.snapshot_files(path))
    for part, up_to in record.way(group, group[-1]):
        for snapshot in record.each(files[part["number"]]) if part["number"] in files else ():
            if up_to is None or snapshot["tick"] <= up_to:
                yield snapshot


def _rows(table, *names):
    at = [table["columns"].index(name) if name in table["columns"] else None for name in names]
    for row in table["rows"]:
        yield [None if i is None else row[i] for i in at]


def _apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


class Fighter(NamedTuple):
    owner: int
    kind: int
    at: tuple
    reach: int  # 0: hand to hand


class Count:
    """Goes through the snapshots of a match and counts."""

    def __init__(self):
        self.men, self.houses, self.fighters, self.tick = (
            {},
            {},
            [],
            None,
        )  # as they stood at the last snapshot
        self.last = None  # the tick of the last snapshot, one of the empty map after the match too
        self.home, self.fell = {}, {}
        self.aimed = {}  # whom -> {who aimed at him and could reach him: (whose, which kind, when last)}
        self.fought = set()  # {frozenset of two places}: one aimed at the other
        self.phases = []
        self.kills = collections.defaultdict(lambda: [0.0, 0.0])
        # (whose, which kind; of whom, which kind - 0 a worker -, where) -> [how many, how many of them were aimed at]
        self.unknown = (
            collections.Counter()
        )  # (of whom, which kind) -> who fell, and nobody saw to whom
        self.raised = collections.defaultdict(collections.Counter)
        self.razed = (
            collections.Counter()
        )  # (whose or 0, of whom, which house, whether it burned) -> how many
        self.raider = {}  # of whom -> who aimed at a house of his last
        self.lost = collections.defaultdict(
            collections.Counter
        )  # (phase, place) -> {"men", "workers", "houses": gold}
        self.came = {}  # (who, to whom) -> (tick, his army then)

    def look(self, snapshot):
        """The next snapshot. False once the match is over: the map is empty, or the clock has gone back to the next one's start."""
        tick, men, houses = snapshot["tick"], {}, {}
        self.last = tick
        if self.tick is not None and tick <= self.tick:
            return tick == self.tick
        for nr, owner, kind, x, y, health, unit, house, blow in _rows(
            snapshot["units"],
            "number",
            "owner",
            "type",
            "x",
            "y",
            "health",
            "target_unit",
            "target_building",
            "melee_target",
        ):
            if owner and (health is None or health > 0):
                men[nr] = owner, kind, (x, y), unit, house, blow, health
        for nr, owner, kind, x, y, fire in _rows(
            snapshot["buildings"], "number", "owner", "type", "x", "y", "fire"
        ):
            if owner and kind in raid.WORTH:
                houses[nr] = owner, kind, (x, y), bool(fire)
        lords = {man[0]: man[2] for man in men.values() if man[1] == LORD}
        if self.home and not lords:
            return False
        for owner, at in lords.items():
            self.home.setdefault(owner, at)
        fighters = [
            Fighter(
                man[0], man[1], man[2], units.UNITS[man[1]].reach if man[1] in units.UNITS else 0
            )
            for man in men.values()
            if man[1] == LORD or man[1] in units.UNITS
        ]
        if self.tick is not None:
            for owner in {man[0] for man in self.men.values() if man[1] == LORD} - set(lords):
                self.fell[owner] = tick, self._killers(tick, owner)
            self._gone(tick, men, houses, lords)
            for nr, man in men.items():
                if man[1] in units.UNITS and self.men.get(nr, ())[:2] != man[:2]:
                    self.raised[man[0]][man[1]] += 1
        self._aims(tick, men, houses, fighters)
        if not self.phases or tick >= self.phases[-1]["tick"] // PHASE * PHASE + PHASE:
            self.phases.append(self.stand(tick, men, houses))
        self.men, self.houses, self.fighters, self.tick = men, houses, fighters, tick
        return True

    def _aims(self, tick, men, houses, fighters):
        for nr, (owner, kind, at, unit, house, blow, _) in men.items():
            if kind != LORD and kind not in units.UNITS:
                continue
            reach = units.UNITS[kind].reach if kind in units.UNITS else 0
            for foe in {unit, blow}:
                whom = men.get(foe)
                if (
                    whom
                    and whom[0] != owner
                    and (foe == blow or _apart(at, whom[2]) <= (reach or BLOW))
                ):
                    self.aimed.setdefault(foe, {})[nr] = owner, kind, tick
                    self.fought.add(frozenset((owner, whom[0])))
            his = houses.get(house)
            if his and his[0] != owner:
                self.raider[his[0]] = owner
                self.fought.add(frozenset((owner, his[0])))
        for one in fighters:
            for other, home in self.home.items():
                if (
                    other != one.owner
                    and one.kind != LORD
                    and (one.owner, other) not in self.came
                    and _apart(one.at, home) <= NEAR
                ):
                    army = collections.Counter(
                        man.kind for man in fighters if man.owner == one.owner and man.kind != LORD
                    )
                    self.came[one.owner, other] = tick, army

    def _by(self, tick, nr):
        """({(whose, which kind): how many of them}, whether they aimed at him) of those who killed the one who is gone."""
        owner, kind, at = self.men[nr][:3]
        by = collections.Counter()
        for whose, which, when in self.aimed.get(nr, {}).values():
            if whose != owner and tick - when <= max(tick - self.tick, RELOAD.get(which, 0)):
                by[whose, which] += 1
        if by:
            return by, True
        near = []
        for one in self.fighters:
            if one.owner != owner and frozenset((one.owner, owner)) in self.fought:
                near.append((_apart(one.at, at) / (one.reach or 2 * BLOW), (one.owner, one.kind)))
        # who waits at the campground without work goes off by himself too, far more often than he is shot from far away
        half = collections.Counter(who for part, who in near if part <= 1 / 2)
        return half or collections.Counter(
            who for part, who in near if part <= 1 and kind != PEASANT
        ), False

    def _killers(self, tick, owner):
        """[(whose, which kind)] of those who killed this place's lord."""
        lord = next(nr for nr, man in self.men.items() if man[:2] == (owner, LORD))
        return sorted(self._by(tick, lord)[0]) if tick - self.tick <= UNSEEN else []

    def _gone(self, tick, men, houses, lords):
        phase = tick // PHASE
        for nr, (owner, kind, at, *_) in self.men.items():
            # with his lord everybody goes; and whoever has become something else has not fallen
            if nr in men and men[nr][0] == owner:
                continue
            if owner in lords and kind != LORD and (kind in units.UNITS or kind in WORKERS):
                (by, sure), worker = self._by(tick, nr), kind in WORKERS
                unseen = tick - self.tick > UNSEEN
                if not by and (
                    worker
                    or not unseen
                    and (self.men[nr][6] or 0) >= (units.UNITS[kind].health or math.inf)
                ):
                    continue  # unhurt, and nobody near: dismissed, or gone into an engine
                self.lost[phase, owner]["workers" if worker else "men"] += (
                    WORKER if worker else units.price(kind)
                )
                if unseen or not by:
                    self.unknown[owner, 0 if worker else kind] += 1
                    continue
                for (whose, which), number in by.items():
                    part = number / by.total()
                    where = (
                        "home"
                        if _apart(at, self.home[owner]) <= NEAR
                        else "there"
                        if _apart(at, self.home.get(whose, at)) <= NEAR
                        else "field"
                    )
                    count = self.kills[whose, which, owner, 0 if worker else kind, where]
                    count[0] += part
                    count[1] += sure * part
            self.aimed.pop(nr, None)
        for nr, (owner, kind, _, burned) in self.houses.items():
            if owner not in lords or nr in houses and houses[nr][:2] == (owner, kind):
                continue
            by = self.raider.get(owner, 0)
            if not burned and not any(man[4] == nr and man[0] == by for man in self.men.values()):
                continue  # torn down by its owner
            self.razed[by, owner, kind, burned] += 1
            self.lost[phase, owner]["houses"] += raid.WORTH[kind]

    @staticmethod
    def stand(tick, men, houses):
        """{"tick", "places": {place: how many workers, the soldiers by kind, and what his soldiers, houses and workers are worth}}."""
        places = {}
        for owner, kind, *_ in men.values():
            place = places.setdefault(
                owner, {"workers": 0, "army": collections.Counter(), "houses": 0}
            )
            if kind in units.UNITS:
                place["army"][kind] += 1
            place["workers"] += kind in WORKERS
        for owner, kind, *_ in houses.values():
            if owner in places:
                places[owner]["houses"] += raid.WORTH[kind]
        for place in places.values():
            place["men"] = sum(units.price(kind) * n for kind, n in place["army"].items())
            place["all"] = round(place["men"] + place["houses"] + place["workers"] * WORKER)
        return {"tick": tick, "places": places}


def weak(phases, lost, me, foes):
    """Where she fell back for good: {"tick": the phase from which on the strongest of them has more than she has, "why": what she lost
    most in that phase and the one before - "men", "workers", "houses" -, or "slower" when he only grew faster}. None when she led at the end."""
    behind = None
    for phase in phases:
        mine, theirs = (
            phase["places"].get(me, {}).get("all", 0),
            [phase["places"].get(foe, {}).get("all", 0) for foe in foes],
        )
        if mine >= max(theirs, default=0):
            behind = None
        elif behind is None:
            behind = phase
    if behind is None:
        return None
    at = behind["tick"] // PHASE
    mine = collections.Counter()
    for one in (at - 1, at):
        mine.update(lost.get((one, me), {}))
    what, gold = max(mine.items(), key=lambda one: one[1], default=("slower", 0))
    his = max(phase_all(behind, foe) for foe in foes)
    return {
        "tick": behind["tick"],
        "why": what if gold >= his - phase_all(behind, me) else "slower",
        "lost": round(gold),
    }


def worst(phases, lost, me):
    """The phase that cost her the largest part of all she had: {"tick", "why", "part"}. None when she lost nothing."""
    told = []
    for number, phase in first_of(phases).items():
        for what, gold in lost.get((number, me), {}).items():
            told.append((round(part_of(gold, phase, me), 3), phase["tick"], what))
    if not told:
        return None
    part, tick, what = max(told)
    return {"tick": tick, "why": what, "part": part}


def first_of(phases):
    """{number of the phase: how things stood when it began}: the end of the match stands in the list too."""
    return {phase["tick"] // PHASE: phase for phase in reversed(phases)}


def part_of(gold, phase, place):
    """Which part of all a place had it lost in a phase: 1 at most, for who has next to nothing loses what comes to him in the meantime."""
    return min(1.0, gold / max(1, phase_all(phase, place)))


def phase_all(phase, place):
    return phase["places"].get(place, {}).get("all", 0)


def _foes(head, me, others, fought, told):
    """Who of the others is against her: by the teams the record names; a record from before 30.12.2026 names none, and it is those she
    has fought or gone at."""
    teams = {place["place"]: place.get("team") for place in head.get("places", ())}
    if teams.get(me) is not None:
        return [place for place in others if teams.get(place) != teams[me]]
    met = {line["against"] for line in told if isinstance(line.get("against"), int)}
    return [place for place in others if place in met or frozenset((place, me)) in fought]


def read(path):
    """[what each match of this record teaches], oldest first."""
    lines = record.read(path)
    if not lines or lines[0]["kind"] != "header":
        raise ValueError("Not a record of a match")
    groups, found = split(lines), []
    for number, group in enumerate(groups, 1):
        one = _match(path, lines[0], group)
        if one:
            one["match"] = lines[0]["match"] + ("" if len(groups) == 1 else f"-{number}")
            found.append(one)
    return found


def _match(path, head, group):
    count, told = (
        Count(),
        [
            line
            for part, up_to in record.way(group, group[-1])
            for line in part["lines"]
            if up_to is None or line.get("tick", 0) <= up_to
        ],
    )
    for snapshot in seen(path, group):
        if not count.look(snapshot):
            break
    if count.tick is None or not count.home:
        return None
    if count.phases[-1]["tick"] != count.tick:
        count.phases.append(count.stand(count.tick, count.men, count.houses))
    me = (
        record.her_place(told)
        or next((line["place"] for line in told if line.get("name") == "keep_found"), None)
        or head.get("seat")
    )
    for line in told:
        if line.get("name") == "storm_wins":
            count.fell.setdefault(line["against"], (line["tick"], []))
    foes = _foes(head, me, sorted(set(count.home) - {me}), count.fought, told)
    left = [foe for foe in foes if foe not in count.fell]
    result = "lost" if me in count.fell else "open" if left or not foes else "won"
    names = {place["place"]: place for place in head.get("places", ())}
    lords = {
        one["current_ai"]: one["version"] for one in (head.get("game") or {}).get("lords") or ()
    }
    gold = next(
        (line["because"]["gold"] for line in told if "gold" in (line.get("because") or {})), None
    )
    first, whole, stood = count.phases[0], collections.Counter(), first_of(count.phases)
    for (number, place), one in count.lost.items():
        for what, worth in one.items():
            whole[place, what] += part_of(worth, stood[number], place) if number in stood else 0
    opponents = []
    for foe in sorted(set(count.home) - {me}):
        ai = names.get(foe, {}).get("current_ai") or 0
        came = count.came.get((foe, me))
        opponents.append(
            {
                "place": foe,
                "ai": ai,
                "version": lords.get(ai) if ai else None,
                "foe": foe in foes,
                "came": came and {"tick": came[0], "army": came[1]},
            }
        )
    return {
        "time_utc": head.get("time_utc"),
        "read_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": head.get("commit"),
        "exe_bytes": (head.get("game") or {}).get("exe_bytes"),
        # a map's name may tell who made it; its mark is enough to know it again
        "map": hashlib.sha256(str(head.get("map")).encode()).hexdigest()[:8],
        "mark": head.get("seed"),
        "me": me,
        "gold": gold,
        "start": first["tick"],
        "end": count.tick,
        "seen": count.last,
        "result": result,
        # whose lord, when, and the kinds that killed him
        "fell": sorted(
            [place, tick, [list(one) for one in by]] for place, (tick, by) in count.fell.items()
        ),
        "opponents": opponents,
        # with those a place has from the start, when they stood there only after the first look
        "raised": {place: dict(kinds) for place, kinds in sorted(count.raised.items())},
        "phases": count.phases,
        "lost": [
            [phase * PHASE, place, {what: round(gold) for what, gold in one.items()}]
            for (phase, place), one in sorted(count.lost.items())
        ],
        # each loss as part of all the place had when that phase began, added up over the match: it can be more than 1, for he built anew
        "part_lost": [
            [place, what, round(part, 3)] for (place, what), part in sorted(whole.items())
        ],
        "kills": [
            [*key, round(n, 2), round(sure, 2)] for key, (n, sure) in sorted(count.kills.items())
        ],
        "unknown": [[*key, n] for key, n in sorted(count.unknown.items())],
        "razed": [[*key, n] for key, n in sorted(count.razed.items())],
        "worst": worst(count.phases, count.lost, me),
        "weak": weak(count.phases, count.lost, me, foes),
    }


def once(matches):
    """Each match once: two of her who play in the same one keep a record each. The game's mark is not enough, for it stays the same
    over all matches between two starts of the game: the map, the number in the record and the minute it began tell more. A record
    without teams names as foes only whom that one of her has fought: here everybody one of them has fought is a foe of both."""
    groups = collections.defaultdict(list)
    for one in matches:
        number = one["match"].partition("-")[2]
        groups[
            (one["mark"], one["map"], number, (one["time_utc"] or "")[:16])
            if one["mark"]
            else one["match"]
        ].append(one)
    found = []
    for twins in groups.values():
        one = dict(twins[-1])
        if len(twins) > 1:
            foes = {foe["place"] for twin in twins for foe in twin["opponents"] if foe["foe"]} - {
                twin["me"] for twin in twins
            }
            fell = {place for place, *_ in one["fell"]}
            one["opponents"] = [dict(foe, foe=foe["place"] in foes) for foe in one["opponents"]]
            one["result"] = (
                "lost" if one["me"] in fell else "won" if foes and foes <= fell else "open"
            )
        found.append(one)
    return found


@contextlib.contextmanager
def _alone(folder):
    """Nobody else writes into this memory meanwhile: whoever comes second waits, or gets an OSError."""
    with open(os.path.join(folder, "memory.lock"), "a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


OTHER = {"home": ("attack", "defence"), "there": ("defence", "attack"), "field": ("field", "field")}
# where he fell: at his own castle or at the one who killed him -> what it was for the one who killed, and for the one who fell


def counters(matches):
    """{(which kind, against which, where): {"took": gold, "lost": gold, "kills": n, "fell": n, "sure": n, "matches": n}} over all places
    of all matches: what units of a kind took from the other in gold, and what they lost to it, when they went at his castle ("attack"),
    stood at their own ("defence") or in the open ("field"). Kind 0 are workers. "sure": how many of kills and fell were aimed at."""

    def worth(kind):
        return takings.FALLS if kind == 0 else units.price(kind) if kind in units.UNITS else 0

    found = collections.defaultdict(
        lambda: {"took": 0.0, "lost": 0.0, "kills": 0.0, "fell": 0.0, "sure": 0.0, "matches": set()}
    )
    for match in once(matches):
        for _, by, _, of, where, n, sure in match["kills"]:
            for pair, what, gold in (
                ((by, of, OTHER[where][0]), "kills", "took"),
                ((of, by, OTHER[where][1]), "fell", "lost"),
            ):
                one = found[pair]
                one[what] += n
                one[gold] += n * worth(of)
                one["sure"] += sure
                one["matches"].add(match["match"])
    return {pair: dict(one, matches=len(one["matches"])) for pair, one in found.items()}


def ended_with(match):
    """{kind: gold} of the soldiers the winner of a match had when the last lord against him fell. {} when it was not decided."""
    if match["result"] == "open":
        return {}
    foes = [one["place"] for one in match["opponents"] if one["foe"]]
    if match["result"] == "lost" and len(foes) != 1:
        return {}
    who = match["me"] if match["result"] == "won" else foes[0]
    last = max(
        tick for place, tick, _ in match["fell"] if (place in foes) == (match["result"] == "won")
    )
    before = [phase for phase in match["phases"] if phase["tick"] <= last]
    army = (before or match["phases"])[-1]["places"].get(str(who), {}).get("army", {})
    return {int(kind): units.price(int(kind)) * n for kind, n in army.items()}


def style(opponent, match):
    """How an opponent plays, without who he is: the two kinds he had put most gold into when he came first, or by the end."""
    army = (
        opponent["came"]["army"] if opponent["came"] else match["raised"].get(opponent["place"], {})
    )
    most = sorted(army.items(), key=lambda one: -units.price(int(one[0])) * one[1])
    return sorted(int(kind) for kind, _ in most[:2])


def experience(matches):
    """What all these matches (as they stand in the memory) say together: against whom, with what they were won, what against what, and
    where she falls back."""
    against, humans, backs, worsts, ended, lords = (
        {},
        {},
        *(collections.Counter() for _ in range(4)),
    )
    for match in once(matches):
        foes = [one for one in match["opponents"] if one["foe"]]
        for one in foes:
            key = (
                f"{one['ai']}:{one['version'] or '?'}"
                if one["ai"]
                else "human:" + "+".join(map(str, style(one, match)))
            )
            row = (against if one["ai"] else humans).setdefault(
                key + ("" if len(foes) == 1 else ":among others"),
                {"won": 0, "lost": 0, "open": 0, "ends": [], "came": []},
            )
            row[match["result"]] += 1
            row["ends"].append(match["end"])
            row["came"] += [one["came"]["tick"]] if one["came"] else []
        if match["weak"]:
            backs[match["weak"]["why"]] += 1
        if match["worst"]:
            worsts[match["worst"]["why"]] += 1
        army = ended_with(match)
        for kind, gold in army.items():
            ended[kind] += gold / sum(army.values())
        for _, _, by in match["fell"]:
            for kind in {one[1] for one in by}:
                lords[kind] += 1
    pairs = [
        [
            *pair,
            *(round(one[what]) for what in ("took", "lost")),
            *(round(one[what], 1) for what in ("kills", "fell", "sure")),
            one["matches"],
        ]
        for pair, one in sorted(counters(matches).items())
    ]
    return {
        "matches": len(once(matches)),
        "against": against,
        "humans": humans,
        "falls_back": dict(backs),
        "worst": dict(worsts),
        # the winner's soldiers at the end, each match counting as one: what part of their gold was in which kind
        "ended_with": {str(kind): round(part, 2) for kind, part in ended.most_common()},
        "lords_fell_to": {str(kind): n for kind, n in lords.most_common()},
        "pairs": pairs,
    }


def keep(found, folder):
    """Writes these matches into the memory, each once, and what all of them say beside it."""
    os.makedirs(folder, exist_ok=True)
    with _alone(folder):
        path, known = os.path.join(folder, "matches.jsonl"), {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                known = {one["match"]: one for one in map(json.loads, handle)}
        # through the text once: a number that is a key becomes text there, and what is told must not depend on when it was read
        known.update((one["match"], json.loads(json.dumps(one))) for one in found)
        matches = sorted(known.values(), key=lambda one: (one["time_utc"] or "", one["match"]))
        for name, text in (
            (
                "matches.jsonl",
                "".join(json.dumps(one, separators=(",", ":")) + "\n" for one in matches),
            ),
            ("experience.json", json.dumps(experience(matches), indent=1) + "\n"),
        ):
            with open(
                os.path.join(folder, name + ".new"), "w", encoding="utf-8", newline="\n"
            ) as handle:
                handle.write(text)
            os.replace(os.path.join(folder, name + ".new"), os.path.join(folder, name))
    return matches


RESULT = {"won": "gewonnen", "lost": "verloren", "open": "nicht zu Ende gespielt"}
WHY = {
    "men": "Soldaten verloren",
    "workers": "Arbeiter verloren",
    "houses": "Gebäude verloren",
    "slower": "er wuchs schneller",
}


def tell(match):
    """One line for her log."""
    weak = match["weak"]
    back = (
        "sie lag am Ende vorn"
        if not weak
        else "ab Takt %d lag sie zurück (%s)" % (weak["tick"], WHY[weak["why"]])
    )
    return "Gelernt: Partie bis Takt %d %s, %s." % (match["end"], RESULT[match["result"]], back)


def main(argv):
    folder = os.path.join(DATA, "matches")
    paths = argv
    if argv == ["--all"]:
        paths = [
            path
            for path in sorted(glob.glob(os.path.join(folder, "match_*.jsonl.gz")))
            if ".snapshots-" not in path
        ]
    if not paths:
        raise SystemExit(__doc__)
    found = []
    if len(paths) == 1:
        found = read(paths[0])
    else:
        import concurrent.futures

        with concurrent.futures.ProcessPoolExecutor() as pool:
            for one in pool.map(read, paths):
                found += one
    keep(found, os.path.join(DATA, "lernen"))
    for match in found:
        print(tell(match))


if __name__ == "__main__":
    main(sys.argv[1:])
