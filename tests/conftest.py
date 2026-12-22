from __future__ import annotations

import importlib.util
import itertools
import os
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from selfaware.domain import Command, Entity, EntityRef, Intent, Resources, Session, Snapshot

# pytest finds the code through "pythonpath" in pyproject.toml. Helper processes that tests start in a foreign folder
# (tests/test_organization.py) find it only through an absolute PYTHONPATH, so it is set here once - no caller has to set
# anything, and a caller's relative "src" no longer leaves those tests red.
_SRC = str(Path(__file__).resolve().parent.parent / "src")
os.environ["PYTHONPATH"] = os.pathsep.join(
    [_SRC]
    + [
        entry
        for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep)
        if entry and os.path.normcase(os.path.abspath(entry)) != os.path.normcase(_SRC)
    ]
)

# B-167: Diese Testdateien brauchen, was es in der Pruefung auf GitHub nicht gibt - ohne es werden sie nicht gesammelt.
collect_ignore = []
if importlib.util.find_spec("numpy") is None:  # numpy kommt nur mit dem Extra "legacy"
    collect_ignore += ["test_auge_lauf_s.py", "test_streuung.py"]
if sys.platform != "win32":  # spielcode_rufen laedt Windows-Bibliotheken (ctypes.WinDLL)
    collect_ignore += ["test_spielcode_rufen.py"]

# B-192 (15.11.2026): game/ucp/befehl.py bricht beim Laden ab, wenn es keinen Spielordner gibt (so auf GitHub). Tests, die den
# Lenker laden, bekommen dann einen leeren Ersatzordner; senden tut dort kein Test. Die Ordner-Regel bleibt in befehl.py.
try:
    import selfaware.game.ucp.befehl  # noqa: F401
except RuntimeError:
    import tempfile

    os.environ["SHC_SPIELORDNER"] = tempfile.mkdtemp(prefix="shc_spielordner_test_")


@pytest.fixture(autouse=True)
def _keine_echten_lenker(monkeypatch, tmp_path):
    """24.11.2026 19:46: ein Testlauf waehrend der 1v2-Partie beendete den echten Lenker - test_partie_startet_nie_ohne_freigabe ruft
    shc.partie, das zuerst lenker_stoppen() ruft, und das las die PIDs aus der echten data/research/partie_laufend.json (taskkill /T /F).
    Jeder Test bekommt deshalb seine eigene Laufdatei; kein Test sieht die Lenker einer laufenden Partie."""
    try:
        from selfaware.game.ucp import shc
    except Exception:  # ohne Spielordner (GitHub) laedt shc nicht - dann gibt es auch keine Lenker
        return
    monkeypatch.setattr(shc, "_laufend_datei", lambda: str(tmp_path / "partie_laufend.json"))


@pytest.fixture
def session():
    return Session(1, 1, "test-game")


@pytest.fixture
def snapshot(session):
    return Snapshot(
        session,
        "sample-1",
        100,
        Resources({"gold": 100, "wood": 30}),
        (
            Entity(EntityRef("unit", 1, 1001), 1, 73, 10, 10, 12500),
            Entity(EntityRef("unit", 2, 1002), 1, 70, 11, 10, 10000),
            Entity(EntityRef("unit", 3, 2001), 2, 73, 20, 20, 12500),
        ),
    )


@pytest.fixture
def intent(snapshot):
    return Intent(
        "raid:move:1",
        "raid",
        Command("move", {"x": 20, "y": 20}),
        snapshot.snapshot_id,
        200,
        priority=10,
        actors=(snapshot.entities[0].ref,),
        cost=Resources({"gold": 70}),
        reason="test task",
    )


@pytest.fixture
def evolve():
    return replace


_test_folder_number = itertools.count()


@pytest.fixture(autouse=True)
def _regler_ohne_datei(tmp_path_factory, monkeypatch):
    """Tests lesen nie Daniels echte Regler (data/research/wertung/regler.json, Wertungsseite) - ohne Datei gilt das Verhalten der
    Startgewichte (baukasten/regler.py). Tests, die Regler brauchen, setzen eigene (tests/test_regler_handeln.py)."""
    from selfaware.baukasten import regler as _rg

    # One own folder per test, made directly. tmp_path_factory.mktemp lists the whole temp base of the run on every
    # call, and this fixture runs for every test.
    folder = tmp_path_factory.getbasetemp() / "regler_ohne_datei" / str(next(_test_folder_number))
    for name in ("regler", "schalter", "stell"):
        (folder / name).mkdir(parents=True)
    monkeypatch.setattr(_rg, "DATEI", str(folder / "regler" / "keine.json"))
    monkeypatch.setattr(_rg, "SCHALTER_DATEI", str(folder / "schalter" / "keine.json"))
    monkeypatch.setattr(_rg, "STELL_DATEI", str(folder / "stell" / "keine.json"))
    _rg.neu_lesen()
    yield
    _rg.neu_lesen()
