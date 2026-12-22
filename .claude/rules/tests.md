---
paths:
  - "tests/**/*.py"
---

# Writing a test in this repo

- Wait for the thing, not for time: poll the value, the file or the message with a named limit (this repo has no shared
  wait helper yet); never `time.sleep(<number>)` in a test. `tests/test_no_fixed_waits.py` keeps the count at zero.
- Time that has to pass is moved, not waited: hand the code a clock (a function returning the time) and advance it.
- One test, one behaviour: assert what comes out, not the wording of the source.
- No test may touch the real game, the real run file or real processes; `tests/conftest.py` gives each test its own
  run file - keep it that way.
- A new test file is run on its own first: `py -3.11 -m pytest -q -p no:cacheprovider tests/test_<name>.py`.
- Slow test? Say so in the report with `--durations 10`; do not raise a limit to make it pass.
