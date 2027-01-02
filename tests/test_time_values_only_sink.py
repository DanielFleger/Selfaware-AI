"""Bare time values in the code may only become fewer.

A pause, a channel limit or a deadline written as a bare number at the call is a time value nobody decided in one place.
The ones that exist stay until they are named; a NEW one makes this test red. The fix is always the same: give the value
a name in src/selfaware/limits.py (one place, each with its measurement and the owner's decision) and use the name.

Counted per area, as code and not as text:
  pause     a call of a function named like the time module's pause, with a number written as its first argument
  channel   a call of senden / sende / lesen / befehl / warte_ansicht with a decimal number written as a later argument
  deadline  a number added to the current time (time.time, time.monotonic, time.perf_counter)

The allowed counts stand in tests/time_values_baseline.json. Lower them when the count sank:
    py -3.11 tests/test_time_values_only_sink.py --write-baseline
"""

import ast
import json
import subprocess
import sys
import unicodedata
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BASELINE = Path(__file__).resolve().with_name("time_values_baseline.json")
PAUSE_NAMES = {"sleep"}
CHANNEL_NAMES = {"senden", "sende", "lesen", "befehl", "warte_ansicht"}
CLOCK_NAMES = {"time", "monotonic", "perf_counter"}
_ALL_TIME_TOKENS = tuple(sorted(PAUSE_NAMES | CHANNEL_NAMES | CLOCK_NAMES))


def area(path):
    p = path.split("/")
    if p[0] == "src":
        return "/".join(p[:4]) if len(p) > 4 else "/".join(p[:3])
    return "/".join(p[:2]) if len(p) > 2 else p[0]


def is_number(node, decimal_only=False):
    if not isinstance(node, ast.Constant) or isinstance(node.value, bool):
        return False
    return isinstance(node.value, float) if decimal_only else isinstance(node.value, (int, float))


def is_clock_call(node):
    if not isinstance(node, ast.Call):
        return False
    f = node.func
    return (f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")) in CLOCK_NAMES


def bare_values(source):
    """(line, kind) of every bare time value in one file's code."""
    norm = source if source.isascii() else unicodedata.normalize("NFKC", source)
    if not any(tok in norm for tok in _ALL_TIME_TOKENS):
        return []
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            kw_vals = [kw.value for kw in node.keywords]
            if name in PAUSE_NAMES and (
                (node.args and is_number(node.args[0])) or any(is_number(v) for v in kw_vals)
            ):
                found.append((node.lineno, "pause"))
            elif name in CHANNEL_NAMES and any(
                is_number(a, decimal_only=True) for a in node.args[1:]
            ):
                found.append((node.lineno, "channel"))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            if (is_clock_call(node.left) and is_number(node.right)) or (
                is_clock_call(node.right) and is_number(node.left)
            ):
                found.append((node.lineno, "deadline"))
    return found


def tracked_code_files():
    # also files not yet added to git: a new file is written and tested before it is staged
    out = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "--cached", "--others", "--exclude-standard", "*.py"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout
    files = [f for f in out.split("\n") if f]
    files = [f for f in files if not (f.startswith("tests/") or Path(f).name.startswith("test_"))]
    # without this the count below is empty and the test green without having looked at anything
    assert files, f"git lists no Python code files in {REPO}"
    return files


def count_all():
    counts = Counter()
    places = {}
    for f in tracked_code_files():
        try:
            found = bare_values((REPO / f).read_text(encoding="utf-8", errors="replace"))
        except (SyntaxError, ValueError, OSError):
            continue
        for line, kind in found:
            key = f"{area(f)} | {kind}"
            counts[key] += 1
            places.setdefault(key, []).append(f"{f}:{line}")
    return counts, places


def test_bare_time_values_only_sink():
    allowed = json.loads(BASELINE.read_text(encoding="utf-8"))["allowed"]
    counts, places = count_all()
    risen = {k: (n, allowed.get(k, 0)) for k, n in counts.items() if n > allowed.get(k, 0)}
    lines = []
    for key, (now, before) in sorted(risen.items()):
        lines.append(
            f"{key}: {now} now, {before} allowed. All places of this kind there: "
            + ", ".join(places[key])
        )
    assert not risen, (
        "New bare time value in the code:\n  " + "\n  ".join(lines) + "\n"
        "Give the value a name in src/selfaware/limits.py (with its measurement and the owner's decision) and use the name. "
        "Waiting for something? Wait for the thing itself with a named limit instead of pausing."
    )


def test_the_counter_sees_each_kind():
    """Counter-check: one of each kind is found, a named value is not."""
    code = (
        "import time\n"
        "LIMIT = object()\n"
        "def f(shc, t):\n"
        "    time.sleep(PAUSE_NUMBER)\n"  # line 4, replaced below by a written number
        "    shc.senden({'a': 1}, CHANNEL_NUMBER)\n"  # line 5
        "    end = time.time() + DEADLINE_NUMBER\n"  # line 6
        "    time.sleep(LIMIT)\n"  # a name: not counted
        "    shc.lesen([(t, 1)])\n"  # a whole number is a word count there: not counted
    )
    code = (
        code.replace("PAUSE_NUMBER", "2")
        .replace("CHANNEL_NUMBER", "3.0")
        .replace("DEADLINE_NUMBER", "5")
    )
    assert bare_values(code) == [(4, "pause"), (5, "channel"), (6, "deadline")]
    # Differential checks: parenthesized call & NFKC Unicode identifier must still be detected
    assert bare_values("import time\ndef g():\n    (time.sleep)(1)\n") == [(3, "pause")]
    assert bare_values("import time\ndef h():\n    time.\uff53leep(1)\n") == [(3, "pause")]


if __name__ == "__main__" and "--write-baseline" in sys.argv:
    counts, _ = count_all()
    head = subprocess.run(
        ["git", "-C", str(REPO), "log", "-1", "--format=%h"], capture_output=True, text=True
    ).stdout.strip()
    BASELINE.write_text(
        json.dumps({"counted_at_commit": head, "allowed": dict(sorted(counts.items()))}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    print(
        f"baseline written at {head}: {sum(counts.values())} bare time values in {len(counts)} area/kind groups"
    )
