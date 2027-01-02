"""Portable Dual-Engine Live Arena Runner.

Lets you run your own unmodified SamurAI checkout (`AI ID 16`, Abbot slot) directly
against all 5 Mind+Hand contender personalities (`Sovereign`, `SiegeFortress`,
`EcoBoomer`, `Quartermaster`, `ShadowRaider`) inside the same Stronghold Crusader
skirmish match on any map, any balance (Vanilla 1.41 or Ascension 1.2.0), and any colors.

Both engines share a single synchronized `wire.Line` lock on `befehl.json` / `ucp3.log`
so commands never collide, while executing in separate Python processes so neither stalls
the other.
"""

from __future__ import annotations

import argparse
import atexit
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKER_SCRIPT = Path(__file__).resolve().with_name("upstream_worker.py")


class UpstreamBridge:
    """Manages the isolated unmodified SamurAI worker subprocess over newline JSON-RPC."""

    def __init__(self, base: str, upstream_repo: str, ask_fn, ride_fn, say_fn):
        self.base = base
        self.upstream_repo = upstream_repo
        self.ask_fn = ask_fn
        self.ride_fn = ride_fn
        self.say_fn = say_fn
        self.ready = threading.Event()
        self.commit = "?"
        self._write_lock = threading.Lock()
        worker_env = dict(os.environ)
        worker_env["PYTHONUTF8"] = "1"
        worker_env["PYTHONIOENCODING"] = "utf-8"
        worker_env.pop("PYTHONPATH", None)
        self._proc = subprocess.Popen(
            [
                sys.executable,
                "-u",
                str(WORKER_SCRIPT),
                "--instance",
                base,
                "--upstream-repo",
                upstream_repo,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=sys.stderr,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            cwd=upstream_repo,
            env=worker_env,
        )
        self._thread = threading.Thread(target=self._loop, name="upstream-samurai-rpc", daemon=True)
        self._thread.start()
        self.ready.wait(timeout=15.0)

    def _emit(self, obj: dict[str, object]) -> None:
        if self._proc.poll() is not None or self._proc.stdin is None:
            return
        line = json.dumps(obj, ensure_ascii=False)
        with self._write_lock:
            try:
                self._proc.stdin.write(line + "\n")
                self._proc.stdin.flush()
            except OSError:
                pass

    def _loop(self) -> None:
        assert self._proc.stdout is not None
        for raw in self._proc.stdout:
            raw = raw.strip()
            if not raw:
                continue
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            kind = msg.get("type")
            if kind == "ready":
                self.commit = str(msg.get("commit") or "unknown")
                self.ready.set()
            elif kind == "say":
                self.say_fn("[SamurAI upstream] " + str(msg.get("text", "")))
            elif kind == "send":
                try:
                    fn = self.ride_fn if msg.get("channel") == "ride" else self.ask_fn
                    lines = fn(msg.get("commands") or [])
                    self._emit({"type": "answer", "lines": list(lines or [])})
                except Exception as err:
                    self._emit({"type": "answer", "error": f"{type(err).__name__}: {err}"})

    def step(self, view: dict[str, object]) -> None:
        self._emit({"type": "step", "view": view})

    def close(self) -> None:
        self._emit({"type": "close"})
        try:
            self._proc.wait(timeout=3.0)
        except Exception:
            try:
                self._proc.terminate()
            except OSError:
                pass


def _prepare_upstream_checkout(
    upstream_repo: str | None, upstream_ref: str
) -> tuple[str, Path | None]:
    """Return (repo_path, temp_worktree_to_cleanup)."""
    if upstream_repo:
        resolved = Path(upstream_repo).expanduser().resolve()
        if not (resolved / "ai" / "run.py").is_file():
            raise FileNotFoundError(f"Expected ai/run.py under --upstream-repo: {resolved}")
        return str(resolved), None

    tmp_dir = Path(tempfile.mkdtemp(prefix="samurai-upstream-"))
    wt_dir = tmp_dir / "repo"
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    proc = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "worktree", "add", "--detach", str(wt_dir), upstream_ref],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise RuntimeError(
            f"Could not create detached worktree for {upstream_ref!r}: {proc.stderr.strip()}"
        )
    return str(wt_dir), tmp_dir


def _cleanup_temp_worktree(tmp_dir: Path | None) -> None:
    if tmp_dir is None:
        return
    wt_dir = tmp_dir / "repo"
    subprocess.run(
        ["git", "-C", str(REPO_ROOT), "worktree", "remove", "--force", str(wt_dir)],
        capture_output=True,
        text=True,
        check=False,
    )
    shutil.rmtree(tmp_dir, ignore_errors=True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run unmodified SamurAI (AI ID 16) head-to-head against our 5 Mind+Hand contenders."
    )
    parser.add_argument(
        "--instance",
        default=os.environ.get("SHC_INSTANZ", ""),
        help="Path to Stronghold Crusader install folder (or set SHC_INSTANZ).",
    )
    parser.add_argument(
        "--upstream-repo",
        default="",
        help=(
            "Path to your local unmodified SamurAI checkout (e.g. your own working main repo). "
            "If omitted, a temporary detached git worktree is created from --upstream-ref."
        ),
    )
    parser.add_argument(
        "--upstream-ref",
        default="origin/main",
        help="Git ref to check out when --upstream-repo is omitted (default: origin/main).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.instance:
        print("Pass --instance <Stronghold Crusader folder> or set SHC_INSTANZ.")
        return 2
    base = str(Path(args.instance).expanduser().resolve())
    os.environ["SHC_INSTANZ"] = base

    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    src_dir = REPO_ROOT / "src"
    if src_dir.is_dir() and str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

    import ai.run as r
    from ai.brain import mason
    from ai.hands import hands, wire
    from selfaware import limits
    from selfaware.game.ucp import shc

    upstream_path, tmp_wt = _prepare_upstream_checkout(
        args.upstream_repo or None, args.upstream_ref
    )
    atexit.register(_cleanup_temp_worktree, tmp_wt)

    check = r.load("start_check", "tools", "windows", "start_check.py")
    k32, u32 = check.k32, check.u32
    bridge = os.path.join(base, "ucp", "villagestudio")
    eye_file = os.path.join(bridge, "eye.json")
    since = int(time.time())

    lock = r.only_one(shc.starter_lock_name())
    if lock is None:
        r.say("Arena runner is already active for this Stronghold Crusader folder.")
        return 1

    held, proc, lists, channel, press, player, upstream = [], None, None, None, None, None, None
    change, beside, quick_thread = None, None, None
    try:
        r.say(f"Live Arena starting (game folder: {base}).")
        pid, proc = check.game_process(base)
        running = {"process": proc}
        engine_config = r.load_bridge_engine_config(bridge)
        if engine_config is None:
            r.say("Waiting for selfaware_engine_config.json from UCP3...")
            for _ in range(40):
                time.sleep(0.25)
                engine_config = r.load_bridge_engine_config(bridge)
                if engine_config is not None:
                    break

        held = r.hold_seats(bridge, None, (), engine_config=engine_config)
        atexit.register(r.release_seats, held, bridge)
        r.say(f"Reserved AI seats: {r.seat_order(None, (), engine_config=engine_config)}")

        names = r.building_names(r.say)
        lists = r.Rewritten()

        def read_file(name: str) -> str:
            text = lists.read(os.path.join(bridge, "abzug", name)).decode("utf-8")
            return text.replace("\r\n", "\n")

        os.makedirs(os.path.join(bridge, "abzug"), exist_ok=True)
        table, game, head = r.building_table(), r.game_description(base), r.commit()
        game_key = "%s:%s" % (game.get("instance"), game.get("exe_bytes"))
        fills = r.fills_moats(bridge)

        def send(commands):
            if r.ended(k32, running["process"]):
                raise hands.NoAnswer("the game has ended")
            return shc.senden(commands)

        channel = shc.share_channel()
        atexit.register(channel.freigeben)
        try:
            cmd_dir = os.path.dirname(r.COMMAND_LOG)
            if cmd_dir:
                os.makedirs(cmd_dir, exist_ok=True)
            channel.OUT = io.open(r.COMMAND_LOG, "a", encoding="utf-8")
        except OSError:
            channel.OUT = None

        asks = wire.Line(send)
        upstream = UpstreamBridge(base, upstream_path, asks.ask, asks.ride, r.say)
        r.say(
            "Dual-Engine ready: SamurAI (ID 16) = %s (%s) | "
            "Sovereign(8), SiegeFortress(4), EcoBoomer(12), Quartermaster(5), ShadowRaider(6) = Mind+Hand (%s)"
            % (upstream_path, upstream.commit, head)
        )

        def lord_lock(tick, units, place):
            from selfaware.execution import lordschutz

            known = {u["nr"]: {"typ": u["type"], "besitzer": u["owner"]} for u in units}
            lordschutz.aktualisieren(tick, known, place)

        def make_contender(place, how, speak, *, frozen_prior=None):
            return r.Player(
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
                known=r.told(r.PRIOR, game_key),
                learnt=[],
                retool=r.retools(r.SELECTION),
                aside=(),
                fills=fills,
                ring_plans=mason.aside,
                frozen=True,
                frozen_prior=None,
                physics_priors=True,
                profile=None,
                probe_rules=True,
                yield_memory_path=None,
                engine_config=engine_config,
            )

        class ContenderOnlySeats(r.Seats):
            """Claims only our Mind+Hand contenders; leaves AI ID 16 for the upstream SamurAI worker."""

            def places(self, view):
                players = view.get("players") or []
                cfg = getattr(self, "engine_config", None)
                if cfg is None or not hasattr(cfg, "configured_ai_ids"):
                    return [None]
                ai_ids = frozenset(cfg.configured_ai_ids(repo_root=Path(r.REPO))) - {r.HER_COMPUTER}
                shown = {p["slot"] for p in players if p.get("current_ai") in ai_ids}
                return sorted(shown) or [None]

        press, eye = hands.Press(asks.ride), r.Eye(eye_file)
        player = ContenderOnlySeats(
            make_contender,
            lambda msg: r.say("[Mind+Hand] " + msg),
            None,
            (),
            fresh=lambda: eye.look()[0],
            press=press,
            engine_config=engine_config,
        )
        stale, written = eye.look()
        seen = r.mark(stale, written) if stale else None

        change = k32.FindFirstChangeNotificationW(bridge, False, check.FILE_NOTIFY)
        if change in (None, check.BAD_HANDLE):
            r.say("Cannot watch bridge directory for eye.json updates.")
            return 1
        beside = k32.FindFirstChangeNotificationW(bridge, False, check.FILE_NOTIFY)
        if beside not in (None, check.BAD_HANDLE):
            shown = r.watch_eye(k32, beside, eye.look, press.close)
            quick_thread = threading.Thread(
                target=press.work, args=(shown,), name="quick hand", daemon=True
            )
            quick_thread.start()

        r.say("Ready! Start any skirmish with SamurAI and any combination of the 5 contenders.")
        trouble = None
        while True:
            if not proc:
                pid, proc = check.game_process(base)
                running["process"] = proc
                if proc:
                    r.say(f"Game attached (PID {pid}).")
            handles = [change] + ([proc] if proc else [])
            arr = (check.H * len(handles))(*handles)
            woke = u32.MsgWaitForMultipleObjects(
                len(handles), arr, False, check.INFINITE, r.NO_MESSAGES
            )
            if woke == r.WAIT_FAILED:
                return 1
            if woke == len(handles) - 1 and proc:
                r.say("Game exited.")
                return 0
            if not k32.FindNextChangeNotification(change):
                return 1
            view, written = eye.look()
            if view is None or r.mark(view, written) == seen:
                continue
            seen = r.mark(view, written)
            upstream.step(view)
            try:
                player.step(view)
                trouble = None
            except Exception as err:
                text = "%s: %s" % (type(err).__name__, err)
                if text != trouble:
                    trouble = text
                    r.say("Tick %s: Contender error (%s)." % (view.get("tick"), text))
    finally:
        if upstream is not None:
            upstream.close()
        if press is not None:
            press.close()
        if quick_thread is not None and quick_thread.is_alive():
            quick_thread.join(r.THREAD_JOIN_S)
        if player is not None:
            player.closing(reason="starter_stopped")
        if held:
            r.release_seats(held, bridge)
        if lists is not None and hasattr(lists, "close"):
            lists.close()
        if channel is not None and getattr(channel, "OUT", None) is not None:
            try:
                channel.OUT.close()
            except OSError:
                pass
        for handle in (change, beside):
            if handle not in (None, check.BAD_HANDLE):
                k32.FindCloseChangeNotification(handle)
        for handle in (proc, lock):
            if handle not in (None, check.BAD_HANDLE):
                k32.CloseHandle(handle)
        _cleanup_temp_worktree(tmp_wt)


if __name__ == "__main__":
    sys.exit(main())
