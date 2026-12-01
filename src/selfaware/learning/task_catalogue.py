# -*- coding: utf-8 -*-
"""Targeted tests: task catalogue, scores and lessons (#367).

Daniel 29.11.2026 12:39: "Gezeilete Tests definieren ... Seasoning wird getestet was ist optimales seasoning bei x farmen
... immer wenn learnings entstehen diese notieren und im echten Spiel testen damit es auch verallgembares wissen ist".

The catalogue lives in configs/tasks.json. A task starts from a save, runs a fixed number of ticks and yields one score
per run. A run is a plain record written by a sandbox runner:
    {"task": "seasoning", "variant": {...}, "samples": [{"tick": 0, "apples": 0, ...}, ...],
     "events": [{"tick": 812, "type": "enemy_lord_dead", "enemy_gold": 340}, ...]}
Rules taken from the Slay-the-Spire work (Codex, 28.11.2026) and Daniel's meta notes:
  - A score only comes from measured fields. A missing field raises MeasurementError - no guessed value.
  - Every variant runs several times; results are compared by mean and spread (randomness as expected value).
  - A lesson is 'sandbox' until a real game confirms it (confirm_lesson needs a real-game reference).
Lessons are append-only (data/research/lernen/lessons.jsonl): a status change is a new line, nothing is overwritten.
"""

import io
import itertools
import json
import math
import os
from dataclasses import dataclass, field

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
DEFAULT_CATALOGUE = os.path.join(REPO, "configs", "tasks.json")
DEFAULT_LESSONS = os.path.join(REPO, "data", "research", "lernen", "lessons.jsonl")

GOALS = ("max", "min")
LESSON_MARKS = ("sandbox", "confirmed", "refuted")
REQUIRED = ("id", "title_de", "source", "start", "allowed", "duration_ticks", "repeats", "score")
OPTIONAL = ("secondary", "abort", "variants", "transfer", "prediction")


class TaskError(ValueError):
    """The catalogue is malformed."""


class MeasurementError(ValueError):
    """A run lacks a field the score needs - no score is produced."""


# ---------------------------------------------------------------- metrics


def _samples(run):
    s = run.get("samples") or []
    if not s:
        raise MeasurementError("run has no samples")
    return s


def _field(sample, name):
    if name not in sample:
        raise MeasurementError("sample at tick %s lacks field '%s'" % (sample.get("tick"), name))
    return sample[name]


def _events(run, kind):
    return [e for e in (run.get("events") or []) if e.get("type") == kind]


def food_end(run):
    return _field(_samples(run)[-1], "food")


def apples_delivered(run):
    s = _samples(run)
    return _field(s[-1], "apples") - _field(s[0], "apples")


def idle_farmer_ticks(run):
    """Ticks x idle farmers, each sample's count held until the next sample."""
    s = _samples(run)
    total = 0
    for a, b in zip(s, s[1:], strict=False):
        total += (_field(b, "tick") - _field(a, "tick")) * _field(a, "idle_farmers")
    return total


def lord_kill_tick(run):
    kills = _events(run, "enemy_lord_dead")
    return min(e["tick"] for e in kills) if kills else None


def enemy_gold_at_kill(run):
    kills = sorted(_events(run, "enemy_lord_dead"), key=lambda e: e["tick"])
    if not kills:
        return None
    if "enemy_gold" not in kills[0]:
        raise MeasurementError("enemy_lord_dead event lacks enemy_gold")
    return kills[0]["enemy_gold"]


def own_losses(run):
    _samples(run)
    return len(_events(run, "own_unit_dead"))


def own_lord_alive(run):
    _samples(run)
    return 0 if _events(run, "own_lord_dead") else 1


METRICS = {
    "food_end": food_end,
    "apples_delivered": apples_delivered,
    "idle_farmer_ticks": idle_farmer_ticks,
    "lord_kill_tick": lord_kill_tick,
    "enemy_gold_at_kill": enemy_gold_at_kill,
    "own_losses": own_losses,
    "own_lord_alive": own_lord_alive,
}


# ---------------------------------------------------------------- catalogue


@dataclass
class Task:
    id: str
    title_de: str
    source: str
    start: dict
    allowed: dict
    duration_ticks: int
    repeats: int
    score: dict
    secondary: list = field(default_factory=list)
    abort: dict = field(default_factory=dict)
    variants: list = field(default_factory=list)
    transfer: list = field(default_factory=list)
    prediction: dict = None

    def metrics(self):
        return [self.score] + list(self.secondary)


def _check_metric(task_id, m):
    if m.get("metric") not in METRICS:
        raise TaskError(
            "%s: unknown metric %r (known: %s)"
            % (task_id, m.get("metric"), ", ".join(sorted(METRICS)))
        )
    if m.get("goal") not in GOALS:
        raise TaskError("%s: goal must be max or min, not %r" % (task_id, m.get("goal")))


DEFAULT_ENUMS = os.path.join(REPO, "data", "research", "enums_einheit_gebaeude.txt")


def game_names(path=DEFAULT_ENUMS):
    """OpenSHC code names from the game's enum dump: {'BuildingType': {'BT_APPLEFARM': 32, ...}, 'UnitType': {...}}.
    Daniel 25.10.2026: no own translations - game things keep the code name the game itself uses."""
    names = {}
    with io.open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) == 5 and parts[0] == "ENUM" and parts[3] == "=":
                names.setdefault(parts[1], {})[parts[2]] = int(parts[4])
    return names


def _check_names(task_id, allowed, names):
    for key, enum in (("buildings", "BuildingType"), ("units", "UnitType")):
        unknown = [n for n in allowed.get(key, []) if n not in names.get(enum, {})]
        if unknown:
            raise TaskError(
                "%s: unknown %s %s (use the OpenSHC code name)" % (task_id, key, ", ".join(unknown))
            )


def parse_task(d, names=None):
    tid = d.get("id", "?")
    missing = [k for k in REQUIRED if k not in d]
    if missing:
        raise TaskError("%s: missing %s" % (tid, ", ".join(missing)))
    unknown = [k for k in d if k not in REQUIRED + OPTIONAL]
    if unknown:
        raise TaskError("%s: unknown keys %s" % (tid, ", ".join(unknown)))
    if not isinstance(d["duration_ticks"], int) or d["duration_ticks"] <= 0:
        raise TaskError("%s: duration_ticks must be a positive integer" % tid)
    if not isinstance(d["repeats"], int) or d["repeats"] < 1:
        raise TaskError("%s: repeats must be at least 1" % tid)
    for m in [d["score"]] + list(d.get("secondary") or []):
        _check_metric(tid, m)
    _check_names(tid, d["allowed"], names if names is not None else game_names())
    return Task(**{k: d[k] for k in d})


def load_tasks(path=DEFAULT_CATALOGUE):
    with io.open(path, encoding="utf-8") as f:
        data = json.load(f)
    names = game_names()
    tasks = {}
    for d in data.get("tasks", []):
        t = parse_task(d, names)
        if t.id in tasks:
            raise TaskError("duplicate task id %s" % t.id)
        tasks[t.id] = t
    return tasks


def expand_variants(task):
    """Each variant entry may hold lists; every combination becomes one concrete variant."""
    if not task.variants:
        return [{}]
    out = []
    for v in task.variants:
        keys = sorted(v)
        choices = [v[k] if isinstance(v[k], list) else [v[k]] for k in keys]
        for combo in itertools.product(*choices):
            out.append(dict(zip(keys, combo, strict=False)))
    return out


# ---------------------------------------------------------------- scoring


def score_run(task, run):
    return {m["metric"]: METRICS[m["metric"]](run) for m in task.metrics()}


def summarize(values):
    """Mean and spread over repeats. None (e.g. lord never killed) counts as missing, not as zero."""
    vals = [v for v in values if v is not None]
    n = len(vals)
    mean = sum(vals) / n if n else None
    sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / (n - 1)) if n > 1 else 0.0 if n else None
    return {
        "n": n,
        "missing": len(values) - n,
        "mean": mean,
        "stdev": sd,
        "min": min(vals) if vals else None,
        "max": max(vals) if vals else None,
    }


def _variant_key(v):
    return json.dumps(v, sort_keys=True)


def rank_variants(task, runs):
    """runs: [{"variant": {...}, "scores": {...}}]. Best first by the primary metric's mean.
    A variant with any missing primary value ranks behind every complete one."""
    metric, goal = task.score["metric"], task.score["goal"]
    groups = {}
    for r in runs:
        groups.setdefault(_variant_key(r["variant"]), []).append(r)
    rows = []
    for _key, rs in groups.items():
        rows.append(
            {
                "variant": rs[0]["variant"],
                "summary": {
                    m["metric"]: summarize([r["scores"].get(m["metric"]) for r in rs])
                    for m in task.metrics()
                },
            }
        )

    def order(row):
        s = row["summary"][metric]
        if s["mean"] is None:
            return (2, 0)
        return (1 if s["missing"] else 0, -s["mean"] if goal == "max" else s["mean"])

    return sorted(rows, key=order)


# ---------------------------------------------------------------- lessons


def _read_lessons(path):
    if not os.path.exists(path):
        return []
    with io.open(path, encoding="utf-8") as f:
        return [json.loads(z) for z in f if z.strip()]


def _append(path, rec):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def lesson_status(path=DEFAULT_LESSONS):
    """Latest mark per lesson id."""
    status = {}
    for rec in _read_lessons(path):
        status[rec["lesson"]] = rec
    return status


def record_lesson(lesson_id, task_id, claim, evidence, when, who, path=DEFAULT_LESSONS):
    """New lesson from a sandbox task - always starts as 'sandbox'."""
    if lesson_id in lesson_status(path):
        raise ValueError("lesson %s already exists" % lesson_id)
    if not evidence:
        raise ValueError("a lesson needs evidence (run file and numbers)")
    rec = {
        "lesson": lesson_id,
        "task": task_id,
        "mark": "sandbox",
        "claim": claim,
        "evidence": evidence,
        "when": when,
        "who": who,
    }
    _append(path, rec)
    return rec


def mark_lesson(lesson_id, mark, real_game_ref, evidence, when, who, path=DEFAULT_LESSONS):
    """Confirm or refute a lesson in a real game. A sandbox run is no real game."""
    if mark not in ("confirmed", "refuted"):
        raise ValueError("mark must be confirmed or refuted")
    if not real_game_ref or str(real_game_ref).lower().startswith("sandbox"):
        raise ValueError("a lesson is confirmed or refuted only by a real game (real_game_ref)")
    current = lesson_status(path).get(lesson_id)
    if current is None:
        raise ValueError("unknown lesson %s" % lesson_id)
    rec = dict(current, mark=mark, real_game=real_game_ref, evidence=evidence, when=when, who=who)
    _append(path, rec)
    return rec


if __name__ == "__main__":
    for t in load_tasks().values():
        print(
            "%-10s %-40s %6d ticks  %d variants x %d repeats  score %s (%s)"
            % (
                t.id,
                t.title_de,
                t.duration_ticks,
                len(expand_variants(t)),
                t.repeats,
                t.score["metric"],
                t.score["goal"],
            )
        )
