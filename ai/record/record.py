"""SamurAI's match record: one file per match, English only.

Daniel 24.12.2026: "Sie sollte immer mitschreiben dafür haben wir ja die statstikenseite erstellt" and "Das mitschreiben
soll ausschließlich englisch sein". Plan: Documents/DD-Berichte/SAI/SAI_2026-12-24_plan-mitschreiben-uebernehmen.html,
piece 1 (#369).

A record is a gzip file of JSON lines in data/research/matches. Every line is a gzip member of its own, appended and
closed at once: a game or a starter that dies leaves the lines before it readable (the older Lageprotokoll does the same).
The text is plain ASCII; what the game itself names (a map) is kept, escaped.

A line has a "kind":
  header    the game, its balance, the map, the places that hold a keep - written when she enters a match
  event     something that happened (EVENTS)
  decision  what her brain asked for, the numbers it looked at, where, and what the game answered (ANSWERS)
  outcome   whether the eye showed the building of an order (RESULTS)

Nothing gets into a record by accident: every field name stands in WORDS, and every word she can put into "name",
"answer" and "result" in its own list. A line with anything else is refused, so no word of the bridge's German answers
and no field invented in passing ends up in a record.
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
    "place_taking",  # she sends her take-over for the place that shows SamurAI
    "place_taken",  # the eye shows that place without a computer player
    "place_given",  # she was started with her place
    "not_chosen",  # no place shows SamurAI: she only watches
    "no_keep",  # her place has no keep: she does not build
    "keep_found",  # where her keep stands and how far she looks for building places
    "trees_read",  # how many trees the map has
    "costs_read",  # what her buildings cost, as the game says it
    "keep_lost",  # her keep is gone: she builds no more
    "stopped",  # a build went into the game without her place as its sender: she sends nothing more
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
WORDS = frozenset(
    """kind format language match time_utc written_by commit game instance folder exe_bytes extensions name
    version map tick places place ai_type population housing home reach trees costs wanted because wood peasants
    open_jobs have around answer order_tick result""".split()
)
CODE_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")  # a name of the game's own code, like BT_GRANARY
EXTENSION = re.compile(r"-\s*extension:\s*(\S+)\s*\n\s*version:\s*(\S+)")
LISTED = (("event", "name", EVENTS), ("decision", "answer", ANSWERS), ("outcome", "result", RESULTS))


def _names(value):
    """Every field name inside a line, however deep."""
    if isinstance(value, dict):
        for name, inner in value.items():
            yield name
            yield from _names(inner)
    elif isinstance(value, (list, tuple)):
        for inner in value:
            yield from _names(inner)


def check(line):
    """Raise ValueError when a line holds a kind, a field name or a word that is not listed."""
    kind = line.get("kind")
    if kind not in KINDS:
        raise ValueError("a record has no lines of the kind %r" % (kind,))
    for name in _names(line):
        if not isinstance(name, str) or not (name in WORDS or CODE_NAME.match(name)):
            raise ValueError("%r is no field of a record (ai/record/record.py, WORDS)" % (name,))
    for of_kind, field, allowed in LISTED:
        if kind == of_kind and line.get(field) not in allowed:
            raise ValueError("%r is no %s of a record's %s" % (line.get(field), field, kind))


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


def read(path):
    """The lines of a record, in order. A last line that was cut off (the writer died in it) is left out."""
    lines = []
    try:
        with gzip.open(path, "rt", encoding="ascii") as file:
            for text in file:
                lines.append(json.loads(text))
    except (EOFError, gzip.BadGzipFile, zlib.error, ValueError):
        pass
    return lines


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


class Journal:
    """What the starter holds: it makes a record whenever she enters a match and writes her lines into it.

    A record that cannot be written is said once and given up for that match: she plays on, and the match is missing
    from the statistics (her line and this behaviour: Daniel's yes to the plan of 24.12.2026). A name that is not listed
    is a mistake in her own code and is not caught here."""

    def __init__(self, folder, game, now, new_id, say, commit=None):
        self.folder, self.game, self.now, self.new_id = folder, game, now, new_id
        self.say, self.commit = say, commit
        self.record = None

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
            tick=view["tick"],
            places=places,
        )

    def note(self, kind, **fields):
        """One line into the record of the match she is in. Without a record, nothing."""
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
