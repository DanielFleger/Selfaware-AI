"""What she foretold of a storm, held against what came of it.

    py -3.11 ai/eye/foretold.py <match_....jsonl.gz> [<lives_....jsonl.gz>]

When a storm begins she writes down how she reckons it will go, step for step (storm.Storm.course, event "storm_foretold" of the match's
record), and at every later look what she makes of it now ("storm_looked"). What came of it is in the snapshots of the same record: how many
of these men lived and what his lord had left. Who hurt them is only in the lives of the match (lives.py), which are written while
eye_page.py runs; without that file the last five numbers of what came are missing."""

import glob
import io
import json
import os
import sys
import zlib
from bisect import bisect_right
from collections.abc import Mapping

try:
    from ai.eye import lives as lived
except ImportError:  # started by its path
    import lives as lived

FULL = 15000  # Vanilla 1.41 fallback health of an assassin (73); overridden by live rules when provided
ASSASSIN, LORD = 73, 55  # source: UnitType.hpp
BY = ("shots", "fire", "oil", "lord", "blows")  # in the order of storm.Storm.course
SHOTS = ("arrow", "bolt", "stone", "engine")  # source: harm.py
ROWS = 16  # so many lines are printed of one storm; own choice, every look is in found["rows"]


def assassin_hp(rules=None, one=None):
    """Live assassin HP for converting health losses into men (12,500 on Ascension, 15,000 on Vanilla).

    Resolution order:
    1. Explicit `rules` (`rules.unit_hp[ASSASSIN]` or `rules.unit_health[ASSASSIN]`)
    2. Storm event's recorded `unit_hp` (written by `ai/run.py:foretold_out` from live `self.rules`)
    3. Vanilla fallback (`FULL = 15_000`)
    """
    if rules is not None:
        for attr in ("unit_hp", "unit_health"):
            table = getattr(rules, attr, None)
            if isinstance(table, Mapping):
                hp = table.get(ASSASSIN) or table.get(str(ASSASSIN))
                if hp is not None and int(hp) > 0:
                    return int(hp)
        if isinstance(rules, Mapping):
            for key in ("unit_hp", "unit_health"):
                table = rules.get(key)
                if isinstance(table, Mapping):
                    hp = table.get(ASSASSIN) or table.get(str(ASSASSIN))
                    if hp is not None and int(hp) > 0:
                        return int(hp)
    if isinstance(one, Mapping):
        recorded = one.get("unit_hp")
        if recorded is not None and int(recorded) > 0:
            return int(recorded)
    return FULL


def lines(path):
    """Every whole line of a record. A match that was cut off ends in the middle of a block: what is whole before that counts."""
    with open(path, "rb") as file:
        raw = file.read()
    text, block = b"", zlib.decompressobj(31)
    while raw:
        text += block.decompress(raw)
        raw, block = block.unused_data, zlib.decompressobj(31)
    for line in io.StringIO(text.decode("utf-8", "replace")):
        try:
            yield json.loads(line)
        except ValueError:
            return


def snapshots(path):
    """[(tick, {number: (owner, kind, health)})] of the match in this file."""
    found = []
    for part in sorted(glob.glob(path.replace(".jsonl.gz", ".snapshots-*.jsonl.gz"))):
        for line in lines(part):
            table = line.get("units")
            if isinstance(table, dict) and "columns" in table:
                at = [
                    table["columns"].index(name) for name in ("number", "owner", "type", "health")
                ]
                found.append(
                    (
                        line["tick"],
                        {row[at[0]]: tuple(row[i] for i in at[1:]) for row in table["rows"]},
                    )
                )
    return sorted(found, key=lambda one: one[0])


def harmed(lives, units, since, until):
    """The health these have lost between two ticks, by what took it, as in BY. Oil burns as any fire does: both are in "fire"."""
    taken = dict.fromkeys(BY, 0)
    for life in lives.units.values():
        if life.number not in units or life.was(since)[1] != ASSASSIN or life.born > since:
            continue
        for _, tick, loss, harm in life.harms:
            if since < tick <= until and loss > 0:
                by = "lord" if harm.kind == LORD else "blows"
                taken["shots" if harm.how in SHOTS else "fire" if harm.how == "fire" else by] += (
                    loss
                )
    return [taken[name] for name in BY]


def storms(record, seen, lives=None, *, rules=None):
    """[{"tick", "chance", "rows", "looks", "ends", "unit_hp"}] of every storm she foretold: `rows` [(ticks since it began, foretold, came)], each of
    the two [how many live, what his lord has left, then BY in health], the last five of `came` None without `lives`."""
    found = []
    record_hp = None
    for line in record:
        if record_hp is None and isinstance(line, Mapping):
            hdr_hp = assassin_hp(rules=line.get("rules"), one=line)
            if hdr_hp != FULL or line.get("unit_hp") is not None:
                record_hp = hdr_hp
        if line.get("name") == "storm_looked" and found and line["tick"] > found[-1]["tick"]:
            found[-1]["looks"].append(
                {k: line[k] for k in ("tick", "men", "chance", "fall", "ticks", "health")}
            )
        if (
            line.get("name") in ("storm_wins", "storm_breaks_off", "storm_fails")
            and found
            and "ends" not in found[-1]
        ):
            found[-1]["ends"] = line["tick"], line["name"]
        if line.get("name") == "storm_foretold":
            entry = {
                **{
                    k: line[k]
                    for k in ("tick", "units", "lord", "chance", "fall", "ticks", "course")
                },
                "looks": [],
            }
            hp_val = assassin_hp(rules=rules, one=line if line.get("unit_hp") else None)
            if rules is None and line.get("unit_hp") is None and record_hp is not None:
                hp_val = record_hp
            entry["unit_hp"] = hp_val
            found.append(entry)
    for one in found:
        start, units, course = one["tick"], set(one["units"]), one["course"]
        before = [state for tick, state in seen if tick <= start]
        owner = next((before[-1][nr][0] for nr in units if before and nr in before[-1]), None)
        mine, last = (owner, ASSASSIN), one.get("ends", (start + course[-1][0],))[0]
        one["rows"], steps = [], [row[0] for row in course]
        gone = set()
        for tick, state in seen:
            if start <= tick <= last:
                # a number the game has given to somebody new is no man who lives again
                gone |= {nr for nr in units if state.get(nr, (None, None))[:2] != mine}
                his = state.get(one["lord"], (None, None, 0))
                came = [len(units - gone), his[2] if his[1] == LORD else 0]
                came += harmed(lives, units, start, tick) if lives else [None] * len(BY)
                at = max(0, bisect_right(steps, tick - start) - 1)
                one["rows"].append((tick - start, course[at][1:], came))
    return found


def told(one, *, rules=None):
    """A storm in lines for Daniel."""
    hp = assassin_hp(rules=rules, one=one)
    men = len(one["units"])
    yield (
        "Sturm ab Takt %d mit %d Mann. Vorhersage: er fällt in %d von 100 Fällen, %d fallen, es dauert %d Takte."
        % (
            *(
                one["tick"],
                men,
                round(100 * one["chance"]),
                round(one["fall"]),
                round(one["ticks"]),
            ),
        )
    )
    if "ends" in one:
        yield "Ausgang: %s nach %d Takten." % (
            one["ends"][1].removeprefix("storm_"),
            one["ends"][0] - one["tick"],
        )
    yield "%6s | %-17s | %-21s | %s" % (
        "Takte",
        "leben: soll / ist",
        "Lord in %: soll / ist",
        "verloren in Mann, soll/ist: Schüsse, Feuer+Pech, Lord, Nahkampf",
    )
    rows, full = one["rows"], max((row[2][1] for row in one["rows"]), default=0) or 1
    picks = sorted({round(i * (len(rows) - 1) / (ROWS - 1)) for i in range(ROWS)}) if rows else []
    for since, should, came in (rows[i] for i in picks):
        pairs = []
        for parts in ((2,), (3, 4), (5,), (6,)):
            is_ = "?" if came[2] is None else "%.0f" % (sum(came[i] for i in parts) / hp)
            pairs.append("%.0f/%s" % (sum(should[i] for i in parts) / hp, is_))
        yield "%6d | %7d / %-7d | %9d / %-9d | %s" % (
            *(since, should[0], came[0], 100 * max(0, should[1]) / full, 100 * came[1] / full),
            "  ".join(pairs),
        )


def main(paths):
    lives = lived.Lives.read(paths[1]) if len(paths) > 1 else None
    found = storms(lines(paths[0]), snapshots(paths[0]), lives)
    for one in found:
        print("\n".join(told(one)), end="\n\n")
    if not found:
        print("In %s steht keine Vorhersage eines Sturms." % os.path.basename(paths[0]))


if __name__ == "__main__":
    main(sys.argv[1:])
