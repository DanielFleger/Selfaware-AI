"""SamurAI's match record: one file per match, English only.

Daniel 24.12.2026: "Sie sollte immer mitschreiben dafür haben wir ja die statstikenseite erstellt" and "Das mitschreiben
soll ausschließlich englisch sein". Plan: Documents/DD-Berichte/SAI/SAI_2026-12-24_plan-mitschreiben-uebernehmen.html,
piece 1 (#369) and piece 2 (#370).

A record is a gzip file of JSON lines in data/research/matches. Every line is a gzip member of its own, appended and
closed at once: a game or a starter that dies leaves the lines before it readable (the older Lageprotokoll does the same).
The text is plain ASCII; what the game itself names (a map) is kept, escaped.

A line has a "kind":
  header    the game, its balance, the map, the mark of the match, the places that hold a keep - the first line
  event     something that happened (EVENTS)
  decision  what her brain asked for, the numbers it looked at, where, and what the game answered (ANSWERS)
  outcome   whether the eye showed the building of an order (RESULTS)

One match, one record - through saves and loads (Daniel 24.12.2026: "es soll übernehmen können egal welches spiel geladne
wird und dir richtigen befehle lesen können"). A match is known by its "seed": the game's random start value, which the
lobby's start button sets from the clock and a saved game keeps (ai/eye/eye.lua SEED; measured 24.12.2026 in two matches
and four saves: the second the match was started, the same after every load). It is a mark for finding the record, no
knowledge about the match. When she comes into a match whose record exists, she goes on in it after an event "resumed".
If the match was loaded, lines above that event can carry a later tick: they tell a way the match went before and that
the load undid (standing_lines).

Nothing gets into a record by accident: every field name stands in WORDS, every word she can put into "name", "answer",
"result" and "how" in its own list, and text may stand only in the fields of TEXTS. A line with anything else is
refused, so no word of the bridge's German answers and no field invented in passing ends up in a record.
"""

import gzip
import io
import json
import os
import re
import zlib

FORMAT = 1  # source: own count SAI 24.12.2026 - the first shape of a record; a reader looks at this number first
ID_LETTERS = 8  # source: own choice SAI 24.12.2026 - letters of the match id in the file name; the whole id is in the header
EXE = "Stronghold Crusader.exe"  # the program that runs in every instance (tools/windows/start_check.py, EXE)

KINDS = ("header", "event", "decision", "outcome")
EVENTS = (
    "place_taking",  # she writes the human entry of a computer place
    "place_taken",  # the eye shows the place as hers
    "place_unknown",  # she cannot tell which place is hers: she only watches
    "place_refused",  # the place she was to take is neither a human's nor a computer player's: she writes nothing
    "no_keep",  # her place has no keep: she does not build
    "keep_found",  # where her keep stands and how far she looks for building places
    "eye_mismatch",  # the eye shows a keep where the game's own list names none: she does not play in this game
    "trees_read",  # how many trees the map has
    "costs_read",  # what her buildings cost, as the game says it
    "keep_lost",  # her keep is gone: she builds no more
    "stopped",  # a build went into the game without her place as its sender: she sends nothing more
    "no_record",  # she came into a match that was under way and has no record of it
    "resumed",  # she came back into the match of this record: what follows is the match as she found it then
    "match_left",  # the game left the match screen (menu, load, end)
    "game_closed",  # the game ended while she was in this match
)
ANSWERS = (
    "queued",  # the game took the build into its command queue
    "refused",  # the game did not take it
    "not_stamped",  # it went in without her place as its sender
    "no_place",  # the game offers no free place within her reach
    "no_answer",  # a wide place search stayed without an answer
)
RESULTS = ("confirmed", "not_built")
HOWS = (
    "told",  # Daniel named the place when he started her
    "record",  # the record of the match names it
    "shown",  # the game shows SamurAI on the place
)
WORDS = frozenset(
    """kind format language match time_utc written_by commit game instance folder exe_bytes extensions name
    version map seed tick places place ai_type population housing home reach trees costs wanted because wood peasants
    open_jobs have around answer order_tick result how human_entry current_ai segment""".split()
)
TEXTS = frozenset(
    """kind language match time_utc written_by commit instance folder name version map wanted answer result
    how""".split()
)  # the only fields that may hold text; every other field holds numbers, lists or further fields
CODE_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")  # a name of the game's own code, like BT_GRANARY
EXTENSION = re.compile(r"-\s*extension:\s*(\S+)\s*\n\s*version:\s*(\S+)")
LISTED = (
    ("event", "name", EVENTS),
    ("decision", "answer", ANSWERS),
    ("outcome", "result", RESULTS),
)


def _fields(value, name=None):
    """(field name, value) of everything inside a line, however deep; what stands in a list goes by the list's name."""
    if isinstance(value, dict):
        for inner_name, inner in value.items():
            yield inner_name, inner
            yield from _fields(inner, inner_name)
    elif isinstance(value, (list, tuple)):
        for inner in value:
            if not isinstance(inner, (dict, list, tuple)):
                yield name, inner
            yield from _fields(inner, name)


def check(line):
    """Raise ValueError when a line holds a kind, a field name or a word that is not listed, or text in a field that
    holds none."""
    kind = line.get("kind")
    if kind not in KINDS:
        raise ValueError("a record has no lines of the kind %r" % (kind,))
    for name, value in _fields(line):
        if not isinstance(name, str) or not (name in WORDS or CODE_NAME.match(name)):
            raise ValueError("%r is no field of a record (ai/record/record.py, WORDS)" % (name,))
        if isinstance(value, str) and name not in TEXTS:
            raise ValueError("the field %r of a record holds no text (%r)" % (name, value))
    for of_kind, field, allowed in LISTED:
        if kind == of_kind and line.get(field) not in allowed:
            raise ValueError("%r is no %s of a record's %s" % (line.get(field), field, kind))
    if "how" in line and line["how"] not in HOWS:
        raise ValueError("%r is no way she comes to a place (HOWS)" % (line["how"],))


class Record:
    """One match's file. line() appends one line; it raises ValueError on a name that is not listed and OSError on a
    file it cannot write."""

    def __init__(self, path):
        self.path = path

    def line(self, kind, **fields):
        line = dict(kind=kind, **fields)
        check(line)
        text = json.dumps(line, ensure_ascii=True, separators=(",", ":"))
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with io.open(self.path, "ab") as file:
            file.write(gzip.compress((text + "\n").encode("ascii")))


def read(path, most=None):
    """The lines of a record, in order - all of them, or the first `most`. A last line that was cut off (the writer
    died in it) is left out, and so is a file that cannot be read."""
    lines = []
    try:
        with gzip.open(path, "rt", encoding="ascii") as file:
            for text in file:
                lines.append(json.loads(text))
                if most is not None and len(lines) >= most:
                    break
    except (OSError, EOFError, zlib.error, ValueError):
        pass
    return lines


def header(path):
    """The header of a record, without reading the rest of the file; None when its first line is none."""
    first = read(path, most=1)
    if first and isinstance(first[0], dict) and first[0].get("kind") == "header":
        return first[0]
    return None


def new_path(folder, instance, now, ident):
    """Where a new record goes: match_<UTC time>_<instance>_<first letters of its id>.jsonl.gz."""
    name = re.sub(r"[^a-z0-9-]", "-", str(instance).lower())
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    return os.path.join(folder, "match_%s_%s_%s.jsonl.gz" % (stamp, name, ident[:ID_LETTERS]))


def extensions(config):
    """[{"name", "version"}] of the extensions a game loads, in loading order, from the text of its ucp-config.yml.
    The file lists them twice: under config-sparse as chosen, under config-full with every default filled in. The full
    list is taken; a file without that part gives the first list it has."""
    full = config.split("\nconfig-full:", 1)
    order = (full[1] if len(full) > 1 else config).split("load-order:", 1)
    if len(order) < 2:
        return []
    return [{"name": name, "version": version} for name, version in EXTENSION.findall(order[1])]


def describe_game(folder, instance):
    """What tells one game and one balance from another, for a record's header: the instance as the list of instances
    names it, the game's folder, the size of the program that runs, and the extensions it loads. The list's own note on
    an instance's mod is left out: it is German free text ("keine (nur villagestudio)"), and the extensions say it."""
    try:
        size = os.path.getsize(os.path.join(folder, EXE))
    except OSError:
        size = None
    try:
        with io.open(os.path.join(folder, "ucp-config.yml"), encoding="utf-8", errors="replace") as f:
            config = f.read()
    except OSError:
        config = ""
    return {
        "instance": instance,
        "folder": folder,
        "exe_bytes": size,
        "extensions": extensions(config),
    }


def standing_lines(lines, tick):
    """The lines that tell how the match came to stand at this tick. Whenever she came back into the match at a tick T
    ("resumed"), it went on from there: what an earlier way of it wrote after T did not happen in the match that
    stands now. The header is not among them when it began later than this tick; it is always lines[0]."""
    kept = []
    for line in lines:
        if line.get("name") == "resumed":
            kept = [old for old in kept if old.get("tick") is None or old["tick"] <= line["tick"]]
        kept.append(line)
    return [line for line in kept if line.get("tick") is None or line["tick"] <= tick]


def her_place(lines):
    """The place these lines name as hers: the last one the eye showed as taken, or None."""
    places = [line["place"] for line in lines if line.get("name") == "place_taken"]
    return places[-1] if places else None


def later_than(lines, tick):
    """True when these lines tell of a later tick than this one: the match stood further once, so it was loaded."""
    return any(line.get("tick", tick) > tick for line in lines)


class Journal:
    """What the starter holds: the record of the match she is in.

    When she comes into a match she first looks for its record (find) and goes on in it (resume), or begins one (enter).
    A record that cannot be written is said once and given up for that match: she plays on, and the match is missing
    from the statistics (her line and this behaviour: Daniel's yes to the plan of 24.12.2026). A name that is not listed
    is a mistake in her own code and is not caught here."""

    def __init__(self, folder, game, now, new_id, say, commit=None):
        self.folder, self.game, self.now, self.new_id = folder, game, now, new_id
        self.say, self.commit = say, commit
        self.record = None

    def find(self, seed):
        """(path, lines) of the newest record of this game for the match with this mark, or None."""
        if seed is None:
            return None
        try:
            names = sorted(os.listdir(self.folder), reverse=True)
        except OSError:
            return None
        for name in names:
            path = os.path.join(self.folder, name)
            head = header(path)
            if not head or head.get("seed") != seed:
                continue
            if (head.get("game") or {}).get("instance") != self.game["instance"]:
                continue
            return path, read(path)
        return None

    def enter(self, view, places):
        """A new record for the match this view belongs to, with its header."""
        ident = self.new_id()
        now = self.now()
        self.record = Record(new_path(self.folder, self.game["instance"], now, ident))
        self.note(
            "header",
            format=FORMAT,
            language="en",
            match=ident,
            time_utc=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            written_by="ai/run.py",
            commit=self.commit,
            game=self.game,
            map=view.get("map"),
            seed=view.get("seed"),
            tick=view["tick"],
            places=places,
        )

    def resume(self, path, lines, tick):
        """Go on in the record of a match she has come back into. Its parts are counted: the first is 1."""
        segment = 2 + len([line for line in lines if line.get("name") == "resumed"])
        self.record = Record(path)
        self.note("event", tick=tick, name="resumed", segment=segment)

    def note(self, kind, **fields):
        """One line into the record of the match she is in; without one, nothing."""
        if self.record is None:
            return
        try:
            self.record.line(kind, **fields)
        except OSError as error:
            self.record = None
            self.say(
                "Ich kann die Aufzeichnung nicht schreiben (%s). Ich spiele weiter; diese Partie fehlt in der "
                "Statistik." % error
            )
