"""No fixed wait in a test file.

A test that pauses a fixed time is slow when the thing is fast and wrong when the thing is slow. Tests wait for the thing
itself (a value, a file, a message) through a wait helper with a named limit, or they move the clock.

This test reads every test file as code (not as text, so a comment or a string that mentions a pause does not count) and
fails on any call that pauses: the sleep of the time module (also when imported by name), the sleep of asyncio, and the
browser pauses wait_for_timeout and waitForTimeout.
"""

import ast
import unicodedata
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PAUSE_ATTRIBUTES = {"sleep", "wait_for_timeout", "waitForTimeout"}


def pauses_in(path):
    """(line, text) of every pausing call in one file."""
    source = path.read_text(encoding="utf-8")
    norm = source if source.isascii() else unicodedata.normalize("NFKC", source)
    if not any(tok in norm for tok in PAUSE_ATTRIBUTES):
        return []
    tree = ast.parse(source, str(path))
    from_time = {
        a.asname or a.name
        for n in ast.walk(tree)
        if isinstance(n, ast.ImportFrom) and n.module in ("time", "asyncio")
        for a in n.names
        if a.name == "sleep"
    }
    lines = source.splitlines()
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        hit = (isinstance(f, ast.Attribute) and f.attr in PAUSE_ATTRIBUTES) or (
            isinstance(f, ast.Name) and f.id in from_time
        )
        if hit:
            found.append((node.lineno, lines[node.lineno - 1].strip()))
    return found


def test_no_test_file_pauses_a_fixed_time():
    found = []
    for path in sorted(TESTS.rglob("*.py")):
        for line, text in pauses_in(path):
            found.append(f"{path.relative_to(TESTS.parent).as_posix()}:{line}: {text}")
    assert not found, (
        "Fixed wait in a test:\n  " + "\n  ".join(found) + "\n"
        "Wait for the thing itself instead (poll the value, the file or the message with a named limit), "
        "or hand the code a clock and move it. See the Tests block in CLAUDE.md."
    )


def test_the_check_sees_a_pause(tmp_path):
    """Counter-check: the reader above really finds a pause when there is one."""
    probe = tmp_path / "test_probe.py"
    probe.write_text(
        "import time\nfrom time import sleep as nap\n\ndef test_x():\n    time.sleep(SECONDS)\n    nap(SECONDS)\n",
        encoding="utf-8",
    )
    assert [line for line, _ in pauses_in(probe)] == [5, 6]
    unicode_probe = tmp_path / "test_unicode_probe.py"
    unicode_probe.write_text(
        "import time\ndef test_u():\n    time.\uff53leep(1)\n", encoding="utf-8"
    )
    assert [line for line, _ in pauses_in(unicode_probe)] == [3]
