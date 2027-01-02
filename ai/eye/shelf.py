"""The shelf of recorded matches: where they lie, what they are called, what somebody noted at a tick, and pieces cut out of them.

    shelf = Shelf(home)             home: data/research/lives; folders.json in it names other folders, as on a drive that is plugged in
    shelf.files()                   {file name: Recording} of every folder that is there right now
    shelf.cut(file, 5000, 9000, "Der erste Sturm")     a recording of its own that begins at tick 5000 with everything as it was then
    shelf.mark(file, 5200, "hier bleiben sie stehen")  a note at a tick

Written is only into `home`, never into another folder: a title or a note for a match on another drive lies at home, too.

`Moment` is a match at one tick, made of the lines of its lives (lives.py LINE). A cut begins with it, and so does whatever plays a match on
from a recorded moment.
"""

import contextlib
import gzip
import io
import json
import os
import re
from dataclasses import dataclass
from itertools import groupby

RECORDING = re.compile(r"lives_(\d+)_(\d+)_(\d+)\.jsonl(?:\.gz)?")  # the match's seed, its first tick, and which file of these it is
SIZE = 400  # source: ai/eye/scene.py SIZE


@dataclass(frozen=True)
class Recording:
    path: str
    seed: int
    tick: int
    part: int


def lines(path):
    """The head of a recording, then line after line. A last line that is not whole (the PC went off) is left out."""
    with (gzip.open if path.endswith(".gz") else io.open)(path, "rt", encoding="utf-8") as file:
        for text in file:
            try:
                yield json.loads(text)
            except ValueError:
                return


class Moment:
    """Everybody and everything of a match as it was after the last line put in."""

    def __init__(self):
        self.tick = self.clock = self.ground = self.height = None
        self.means, self.movers, self.players = {}, {}, {}
        self.units = {}  # number -> {"uid", "owner", "kind", "tile", "health", "most", "did": [key, aim, load], "pose": [...]}
        self.houses, self.trees = {}, {}  # number -> {"is": the row of the line that made it, "fares": the last row of how it fares}

    def add(self, line):
        self.tick = line["t"]
        self.clock = line.get("c", self.clock)
        self.means.update(line.get("w", {}))
        self.movers.update(line.get("f", {}))
        if "B" in line:
            self.ground, self.height = (_unrolled(line["B"][name]) for name in ("ground", "height"))
        changed = line.get("L", ()) if self.ground else ()
        for tile, ground, height in zip(changed[::3], changed[1::3], changed[2::3], strict=True):
            self.ground[tile], self.height[tile] = ground, height
        for nr in line.get("g", ())[::2]:
            del self.units[nr]
        for nr, uid, owner, kind, tile, health, most in line.get("n", ()):
            self.units[nr] = {"uid": uid, "owner": owner, "kind": kind, "tile": tile, "health": health, "most": most, "did": None, "pose": None}
        for nr, owner, kind, most in line.get("k", ()):
            self.units[nr].update(owner=owner, kind=kind, most=most)
        for letter, name in (("m", "tile"), ("h", "health")):
            told = line.get(letter, ())
            for nr, value in zip(told[::2], told[1::2], strict=True):
                self.units[nr][name] = value
        for nr, *did in line.get("s", ()):
            self.units[nr]["did"] = did
            if (kind := did[0].split("|", 1)[0]).isdigit():  # the first recordings tell a new trade only so
                self.units[nr]["kind"] = int(kind)
        for nr, *pose in line.get("V", ()):
            self.units[nr]["pose"] = pose
        for those, gone, new, fares in ((self.houses, "G", "N", "S"), (self.trees, "X", "T", "U")):
            for nr in line.get(gone, ()):
                del those[nr]
            for row in line.get(new, ()):
                those[row[0]] = {"is": row, "fares": None}
            for row in line.get(fares, ()):
                those[row[0]]["fares"] = row
        for place, other in line.get("p", {}).items():
            self.players.setdefault(place, {}).update(other)

    def line(self, tick=None):
        """All of it as one line, as the first of a recording has it."""
        units = sorted(self.units.items())
        found = {
            "t": self.tick if tick is None else tick,
            "w": self.means,
            "f": self.movers,
            "n": [[nr, *(u[name] for name in ("uid", "owner", "kind", "tile", "health", "most"))] for nr, u in units],
            "s": [[nr, *u["did"]] for nr, u in units if u["did"]],
            "V": [[nr, *u["pose"]] for nr, u in units if u["pose"]],
            "N": [its["is"] for _, its in sorted(self.houses.items())],
            "S": [its["fares"] for _, its in sorted(self.houses.items()) if its["fares"]],
            "T": [its["is"] for _, its in sorted(self.trees.items())],
            "U": [its["fares"] for _, its in sorted(self.trees.items()) if its["fares"]],
            "p": self.players,
            "c": self.clock,
        }
        if self.ground:
            found["B"] = {"ground": _runs(self.ground), "height": _runs(self.height)}
        return {name: part for name, part in found.items() if part or name == "t"}


def _unrolled(runs):
    found = bytearray()
    for value, many in zip(runs[::2], runs[1::2], strict=True):
        found += bytes([value]) * many
    return found


def _runs(layer):
    return [one for value, same in groupby(layer) for one in (value, sum(1 for _ in same))]


def moment_of(path, tick):
    """The match at this tick: (the head of its file, Moment)."""
    head, now = {}, Moment()
    for line in lines(path):
        if "t" not in line:
            head = line
        elif line["t"] > tick:
            break
        else:
            now.add(line)
    if now.tick is None:
        raise ValueError("the recording begins after tick %d" % tick)
    return head, now


class Shelf:
    def __init__(self, home):
        self.home, self._heads = home, {}

    # ---- where the recordings lie

    def folders(self):
        """[folder] that somebody has added, whether they are there right now or not; home is always the first."""
        return [self.home, *self._kept("folders.json", [])]

    def add(self, folder):
        """Says whether the folder is there and is a new one."""
        folder = os.path.normpath(folder.strip().strip('"'))
        known = [os.path.normcase(one) for one in self.folders()]
        if not os.path.isabs(folder) or not os.path.isdir(folder) or os.path.normcase(folder) in known:
            return False
        self._keep("folders.json", [*self.folders()[1:], folder])
        return True

    def drop(self, folder):
        """Takes a folder off the list. Nothing in it is touched."""
        self._keep("folders.json", [one for one in self.folders()[1:] if one != folder])

    def files(self):
        """{file name: Recording}, the newest match first; of the same file in two folders the first counts, and of a loose and a packed
        one the packed one."""
        found = {}
        for folder in self.folders():
            here = {}
            with contextlib.suppress(OSError), os.scandir(folder) as entries:
                for entry in entries:
                    match = RECORDING.fullmatch(entry.name)
                    if match and entry.is_file(follow_symlinks=False):
                        key = tuple(map(int, match.groups()))
                        if key not in here or entry.name.endswith(".gz"):
                            here[key] = entry.path
            for key, path in here.items():
                found.setdefault(key, path)
        return {os.path.basename(found[key]): Recording(found[key], *key) for key in sorted(found, reverse=True)}

    def head(self, path):
        """The first line of a recording: which match it is, and the name of a piece that was cut out."""
        with contextlib.suppress(OSError, EOFError):
            sign = path, os.path.getmtime(path)
            if sign not in self._heads:
                self._heads[sign] = next(iter(lines(path)), {})
            return self._heads[sign]
        return {}

    def listed(self):
        """What the page shows of each: [{"file", "seed", "tick", "part", "folder", "title", "note", "marks", "cut"}]"""
        titles, marks, found = self.titles(), self._kept("marks.json", {}), []
        for file, it in self.files().items():
            head, stem = self.head(it.path), file.split(".")[0]
            own = head.get("title") if "cut" in head or "variant" in head else None
            found.append(
                {"file": file, "seed": it.seed, "tick": it.tick, "part": it.part, "folder": os.path.dirname(it.path), "map": head.get("map")}
                | {"title": titles.get(stem) or own or titles.get(str(it.seed)), "note": head.get("note"), "marks": marks.get(stem, [])}
                | {name: head[name] for name in ("cut", "variant") if name in head}
            )
        return found

    # ---- names and notes

    def titles(self):
        """{seed or file name without its end: title}; what stands at home counts before what lies beside the recordings."""
        found = {}
        for folder in reversed(self.folders()):
            found |= self._kept("titles.json", {}, folder)
        return found

    def name(self, file, title):
        """Gives a recording a title, or takes it away with an empty one."""
        self._known(file)
        kept, stem = self._kept("titles.json", {}), file.split(".")[0]
        kept.pop(stem, None)
        self._keep("titles.json", kept | ({stem: title.strip()} if title.strip() else {}))

    def mark(self, file, tick, text):
        """A note at a tick; an empty text takes the note of this tick away."""
        self._known(file)
        kept, stem = self._kept("marks.json", {}), file.split(".")[0]
        those = [one for one in kept.get(stem, []) if one["tick"] != tick]
        if text.strip():
            those.append({"tick": tick, "text": text.strip()})
        kept[stem] = sorted(those, key=lambda one: one["tick"])
        self._keep("marks.json", kept)
        return kept[stem]

    # ---- a piece of a match

    def cut(self, file, begin, end, title="", note=""):
        """Writes the match from `begin` to `end` as a recording of its own and gives back its file name."""
        source, head, now, kept = self._known(file), {}, Moment(), []
        for line in lines(source.path):
            if "t" not in line:
                head = line
            elif line["t"] <= begin or now.tick is None:
                now.add(line)
            elif line["t"] <= end:
                kept.append(line)
            else:
                break
        if not kept:
            raise ValueError("nothing happens between tick %d and %d" % (begin, end))
        first = max(begin, now.tick)
        named = title.strip() or "%s ab Takt %d" % (self.titles().get(str(source.seed), "Partie"), first)
        head |= {"title": named, "note": note.strip(), "cut": {"file": file, "from": first, "to": kept[-1]["t"]}}
        return self.write(source.seed, first, head, [now.line(first), *kept])

    def write(self, seed, tick, head, its):
        """A new recording at home: never over one that is there."""
        os.makedirs(self.home, exist_ok=True)
        part, known = 1, {(it.seed, it.tick, it.part) for it in self.files().values()}
        while (seed, tick, part) in known:
            part += 1
        name = "lives_%d_%d_%d.jsonl.gz" % (seed, tick, part)
        path = os.path.join(self.home, name)
        with gzip.open(path + ".new", "wt", encoding="utf-8", newline="\n") as file:
            for line in ({"lives": 1, **head, "seed": seed}, *its):
                file.write(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n")
        os.replace(path + ".new", path)
        return name

    # ---- small files at home

    def _known(self, file):
        found = self.files().get(file)
        if found is None:
            raise KeyError(file)
        return found

    def _kept(self, name, otherwise, folder=None):
        with contextlib.suppress(OSError, ValueError), io.open(os.path.join(folder or self.home, name), encoding="utf-8") as file:
            return json.load(file)
        return otherwise

    def _keep(self, name, what):
        os.makedirs(self.home, exist_ok=True)
        path = os.path.join(self.home, name)
        with io.open(path + ".new", "w", encoding="utf-8", newline="\n") as file:
            json.dump(what, file, ensure_ascii=False, indent=1)
        os.replace(path + ".new", path)
