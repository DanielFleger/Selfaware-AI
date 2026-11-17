"""Command book per game: every command to own units, one JSON line each (docs/plans/Plan_Befehlsbuch.md).

Daniel 17.11.2026 17:50: "warum startest du das spiel wenn dann solltest du ja die befehle notieren weil das macht so etwas wie meine frage
insant beantwortenbar und fixbar vor allem"; 17:52 "ja bauen solange du damit sicher so etwas sagen kannst".

Two choke points write here: game/ucp/befehl.py::sende (command channel, "kanal") and game/kern_leitung.py::Leitung.auftrag (ring to the
Rust core, "ring"). The lenker opens the book next to its Lageprotokoll; while no book is open, nothing is written. Every line is flushed at
once - a STOP ends the lenker without a goodbye.
"""

import io
import json
import os
import sys
import threading
import time

# Code that only passes commands on - the source of a command is the first frame outside these files
PASS_THROUGH = (
    "/selfaware/game/ucp/befehl.py",
    "/selfaware/game/ucp/laden.py",
    "/selfaware/game/ucp/bauen.py",
    "/selfaware/game/kern_leitung.py",
    "/selfaware/telemetry/befehlsbuch.py",
    "/selfaware/execution/",
)

_book = {"file": None, "path": None}
_lock = threading.Lock()


def open_book(path, **header):
    """Opens (appends to) the book of a game and writes its header line. Returns the path."""
    close_book()
    _book["file"] = io.open(path, "a", encoding="utf-8")
    _book["path"] = path
    _write(dict(art="kopf", zeit=time.strftime("%Y-%m-%d %H:%M:%S"), **header))
    return path


def move_book(path, **header):
    """Continues the open book under a new name (the lenker opens it at its start and moves it next to the Lageprotokoll once that exists)
    and writes a second header line. Without an open book: opens one."""
    with _lock:
        old = _book["path"]
        if _book["file"] is not None:
            _book["file"].close()
        _book["file"] = _book["path"] = None
    if old and old != path and os.path.exists(old):
        if os.path.exists(path):
            with io.open(old, encoding="utf-8") as src, io.open(path, "a", encoding="utf-8") as dst:
                dst.write(src.read())
            os.remove(old)
        else:
            os.replace(old, path)
    return open_book(path, **header)


def first_header(path):
    """The first header line of a book (the one written at the lenker start, with the core log offset of the game's beginning)."""
    with io.open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                return json.loads(line)
    return {}


def close_book():
    with _lock:
        if _book["file"] is not None:
            _book["file"].close()
        _book["file"] = _book["path"] = None


def is_open():
    return _book["file"] is not None


def source():
    """module:function:line of the first frame outside the pass-through code - who gave the command."""
    frame = sys._getframe(1)
    while frame is not None:
        name = frame.f_code.co_filename.replace("\\", "/")
        if not any(p in name for p in PASS_THROUGH):
            return "%s:%s:%d" % (
                frame.f_globals.get("__name__", "?"),
                frame.f_code.co_name,
                frame.f_lineno,
            )
        frame = frame.f_back
    return "?"


def channel(entries):
    """Command channel: entries from befehl.einheiten_eintraege (tick, befehl, einheiten, ziel)."""
    if not is_open() or not entries:
        return
    where = source()
    for e in entries:
        _write(dict(art="kanal", quelle=where, **e))


def ring(tick, order, unit, a, b, priority, deadline, client):
    """Ring to the core: one order for one unit."""
    if not is_open():
        return
    _write(
        {
            "art": "ring",
            "t": tick,
            "auftrag": order,
            "nr": unit,
            "a": a,
            "b": b,
            "vorrang": priority,
            "frist": deadline,
            "auftraggeber": client,
            "quelle": source(),
        }
    )


def _write(entry):
    with _lock:
        f = _book["file"]
        if f is None:
            return
        f.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
        f.flush()


def read_book(path):
    """All lines of a book as dicts (header first)."""
    out = []
    with io.open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out
