"""Isolated worker running an unmodified SamurAI checkout (e.g. main) over JSON-RPC.

Runs SamurAI (`current_ai == 16`) in its own Python process with its full unmodified
`ai/run.py` + `hands.Press` quick hand, while routing all `send()` / `ride()` calls
through the parent arena runner's single synchronized `wire.Line` channel so both engines
never race on `befehl.json` or `ucp3.log`.

Also projects `abzug/lagebild.txt` and `abzug/gebaeude.txt` to the columns known to the
target checkout's `ai/record/tables.py`, so an older `main` checkout can share a newer
bridge (`munition`, `uid` columns) without raising a column-name `ValueError`.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from collections.abc import Mapping


def project_table(text: str, allowed_columns: Mapping[str, str], tick_prefix: str = "tick ") -> str:
    """Drop columns not listed in `allowed_columns` while keeping tick header and row order intact."""
    lines = text.splitlines()
    if not lines:
        return text
    out: list[str] = []
    idx = 0
    if lines[0].startswith(tick_prefix):
        out.append(lines[0])
        idx = 1
    while idx < len(lines) and not lines[idx].strip():
        idx += 1
    if idx >= len(lines):
        return text
    header = lines[idx].split()
    keep = [i for i, col in enumerate(header) if col in allowed_columns]
    if len(keep) == len(header):
        return text
    out.append(" ".join(header[i] for i in keep))
    for raw_line in lines[idx + 1 :]:
        stripped = raw_line.strip()
        if not stripped:
            continue
        parts = stripped.split()
        if len(parts) == len(header):
            out.append(" ".join(parts[i] for i in keep))
        else:
            out.append(stripped)
    return "\n".join(out) + "\n"


def _isolate_sys_path(upstream_repo: str) -> None:
    target = os.path.abspath(upstream_repo)
    target_lower = target.lower()
    cleaned: list[str] = []
    for entry in sys.path:
        abs_entry = os.path.abspath(entry)
        low = abs_entry.lower()
        # Drop any editable install pointing to a sibling Selfaware-AI worktree
        if "selfaware-ai" in low and not low.startswith(target_lower):
            continue
        cleaned.append(entry)
    sys.path[:] = cleaned
    src_dir = os.path.join(target, "src")
    if os.path.isdir(src_dir):
        sys.path.insert(0, src_dir)
    sys.path.insert(0, target)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run an unmodified SamurAI checkout inside an isolated JSON-RPC worker."
    )
    parser.add_argument("--instance", required=True, help="Stronghold Crusader game directory")
    parser.add_argument(
        "--upstream-repo",
        required=True,
        help="Path to the unmodified SamurAI repository checkout to run on AI slot 16",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    base = os.path.abspath(args.instance)
    upstream_repo = os.path.abspath(args.upstream_repo)
    _isolate_sys_path(upstream_repo)

    os.environ["SHC_INSTANZ"] = base
    bridge = os.path.join(base, "ucp", "villagestudio")

    # Keep dedicated stdio pipes for JSON-RPC; send any stray prints to stderr
    rpc_in = sys.stdin
    rpc_out = sys.stdout
    sys.stdout = sys.stderr

    rpc_lock = threading.Lock()
    answer_lock = threading.Lock()
    answer_event = threading.Event()
    answer_box: dict[str, object] = {}
    step_queue: list[dict[str, object]] = []
    step_cond = threading.Condition()
    press_queue: list[dict[str, object]] = []
    press_cond = threading.Condition()
    closing_flag = {"done": False}

    def emit(obj: dict[str, object]) -> None:
        line = json.dumps(obj, ensure_ascii=False)
        with rpc_lock:
            rpc_out.write(line + "\n")
            rpc_out.flush()

    def say(text: str) -> None:
        emit({"type": "say", "text": text})

    import ai.run as upstream_run
    from ai.brain import mason as upstream_mason
    from ai.hands import hands as upstream_hands
    from ai.hands import wire as upstream_wire
    from ai.record import tables as upstream_tables
    from selfaware import limits

    def send(commands, *, channel: str = "ask"):
        with answer_lock:
            answer_event.clear()
            answer_box.clear()
            emit({"type": "send", "channel": channel, "commands": commands})
            answer_event.wait()
            if "error" in answer_box:
                raise upstream_hands.NoAnswer(str(answer_box["error"]))
            lines = answer_box.get("lines")
            return list(lines) if isinstance(lines, list) else []

    def send_ask(commands):
        return send(commands, channel="ask")

    def send_ride(commands):
        return send(commands, channel="ride")

    def reader_loop() -> None:
        for raw in rpc_in:
            raw = raw.strip()
            if not raw:
                continue
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            kind = msg.get("type")
            if kind == "answer":
                answer_box.clear()
                if msg.get("error"):
                    answer_box["error"] = msg["error"]
                else:
                    answer_box["lines"] = msg.get("lines", [])
                answer_event.set()
            elif kind == "step":
                view = msg["view"]
                with step_cond:
                    step_queue.clear()
                    step_queue.append(view)
                    step_cond.notify()
                with press_cond:
                    press_queue.clear()
                    press_queue.append(view)
                    press_cond.notify()
            elif kind == "close":
                with step_cond:
                    closing_flag["done"] = True
                    step_cond.notify()
                with press_cond:
                    closing_flag["done"] = True
                    press_cond.notify()
                answer_box["error"] = "closing"
                answer_event.set()
                break
        with step_cond:
            closing_flag["done"] = True
            step_cond.notify()
        with press_cond:
            closing_flag["done"] = True
            press_cond.notify()
        answer_box.setdefault("error", "eof")
        answer_event.set()

    since = int(time.time())
    names = upstream_run.building_names(say)
    lists = upstream_run.Rewritten()

    def read_file(name: str) -> str:
        text = lists.read(os.path.join(bridge, "abzug", name)).decode("utf-8")
        text = text.replace("\r\n", "\n")
        if name == "lagebild.txt":
            return project_table(text, upstream_tables.UNIT_COLUMNS, upstream_tables.TICK)
        if name == "gebaeude.txt":
            return project_table(text, upstream_tables.BUILDING_COLUMNS, upstream_tables.TICK)
        return text

    os.makedirs(os.path.join(bridge, "abzug"), exist_ok=True)
    table = upstream_run.building_table()
    game = upstream_run.record.describe_game(base, os.path.basename(base))
    head = upstream_run.commit()
    game_key = "%s:%s" % (game.get("instance"), game.get("exe_bytes"))
    fills = upstream_run.fills_moats(bridge)
    asks = upstream_wire.Line(send_ask)
    press = upstream_hands.Press(send_ride)

    def lord_lock(tick, units, place):
        from selfaware.execution import lordschutz

        known = {u["nr"]: {"typ": u["type"], "besitzer": u["owner"]} for u in units}
        lordschutz.aktualisieren(tick, known, place)

    def make(place, how, speak):
        return upstream_run.Player(
            asks.ask,
            table,
            read_file,
            speak,
            names,
            getattr(limits, "BUILD_ORDER_TICKS", None),
            place,
            journal=None,
            since=since,
            snapshot_ticks=None,
            release=lambda: None,
            how=how,
            lock=lord_lock,
            seat_kept=True,
            experience=None,
            game_key=game_key,
            known=upstream_run.told(upstream_run.PRIOR, game_key),
            learnt=[],
            retool=upstream_run.retools(upstream_run.SELECTION),
            aside=(),
            fills=fills,
            ring_plans=upstream_mason.aside,
        )

    latest_view_box: dict[str, object] = {"view": None}

    def fresh_view():
        return latest_view_box["view"]

    def next_press_view():
        with press_cond:
            while not press_queue and not closing_flag["done"]:
                press_cond.wait(timeout=0.5)
            if closing_flag["done"]:
                return None
            return press_queue.pop(0)

    seats = upstream_run.Seats(make, say, None, (), fresh=fresh_view, press=press)
    emit({"type": "ready", "commit": head, "repo": upstream_repo})

    # Start stdin reader AFTER commit()'s git subprocess so Windows pipes never stall init
    t_reader = threading.Thread(target=reader_loop, name="rpc-reader", daemon=True)
    t_reader.start()
    t_press = threading.Thread(
        target=press.work, args=(next_press_view,), name="upstream-quick-hand", daemon=True
    )
    t_press.start()

    trouble = None
    while True:
        with step_cond:
            while not step_queue and not closing_flag["done"]:
                step_cond.wait(timeout=0.5)
            if closing_flag["done"]:
                break
            view = step_queue.pop(0)
        latest_view_box["view"] = view
        try:
            seats.step(view)
            trouble = None
        except Exception as err:
            text = "%s: %s" % (type(err).__name__, err)
            if text != trouble:
                trouble = text
                say("Takt %s: Das ging nicht (%s)." % (view.get("tick"), text))

    press.close()
    with press_cond:
        closing_flag["done"] = True
        press_cond.notify()
    t_press.join(timeout=2.0)
    seats.closing()
    if hasattr(lists, "close"):
        lists.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
