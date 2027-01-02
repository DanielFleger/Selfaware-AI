"""Concurrency, Win32 handle safety, IPC resilience, record recovery, and packaging safety tests.

No fixed waits (time.sleep): every synchronization uses barriers, events, or injected clocks."""

import datetime
import gzip
import importlib.util
import json
import os
import sys
import threading
from pathlib import Path

import pytest

from selfaware.execution import lordschutz
from selfaware.game.ucp import befehl, shared_file

ROOT = Path(__file__).resolve().parent.parent


def _load(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


hands = _load("samurai_hands_safety", "ai/hands/hands.py")
record = _load("samurai_record_safety", "ai/record/record.py")
pkg_build = _load("play_build_safety", "tools/windows/play_package/build.py")


# ---------------------------------------------------------------------------
# 1. lordschutz multi-seat isolation, thread safety & bounded MELDUNGEN
# ---------------------------------------------------------------------------


def test_lordschutz_multiseat_isolation_under_concurrent_threads(monkeypatch):
    monkeypatch.setattr(
        lordschutz,
        "STAND",
        {"t": None, "feind": set(), "eigen": set(), "lords": {}, "sp": None},
    )
    lordschutz.MELDUNGEN.clear()
    units = {
        10: {"typ": 55, "besitzer": 2},
        20: {"typ": 55, "besitzer": 3},
        30: {"typ": 55, "besitzer": 4},
        101: {"typ": 73, "besitzer": 2},
        201: {"typ": 73, "besitzer": 3},
    }
    lordschutz.aktualisieren(100, units, sp=2)

    errors = []
    barrier = threading.Barrier(4)

    def updater(slot):
        try:
            barrier.wait()
            for tick in range(100, 350):
                lordschutz.aktualisieren(tick, units, sp=slot)
        except Exception as exc:
            errors.append(exc)

    def sender(slot, own_lord, soldier):
        try:
            barrier.wait()
            for _ in range(250):
                # Own lord alone against enemy lord 30 -> MUST always be dropped
                cmd_alone = {"player": slot, "angriff": {"einheiten": [own_lord], "ziel": 30}}
                kept, msg = lordschutz.pruefe(cmd_alone)
                assert kept is None and msg and "verworfen" in msg
                # Own lord + soldier against enemy lord 30 -> own lord stripped, soldier stays
                cmd_mix = {
                    "player": slot,
                    "angriff": {"einheiten": [own_lord, soldier], "ziel": 30},
                }
                kept, msg = lordschutz.pruefe(cmd_mix)
                assert kept is not None and kept["angriff"]["einheiten"] == [soldier] and msg
                # Soldier alone against enemy lord 30 -> passes untouched
                cmd_ok = {"player": slot, "angriff": {"einheiten": [soldier], "ziel": 30}}
                kept, msg = lordschutz.pruefe(cmd_ok)
                assert kept == cmd_ok and msg is None
        except Exception as exc:
            errors.append(exc)

    threads = [
        threading.Thread(target=updater, args=(2,)),
        threading.Thread(target=updater, args=(3,)),
        threading.Thread(target=sender, args=(2, 10, 101)),
        threading.Thread(target=sender, args=(3, 20, 201)),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
        assert not t.is_alive()
    assert not errors


def test_lordschutz_meldungen_is_bounded(monkeypatch):
    monkeypatch.setattr(
        lordschutz,
        "STAND",
        {"t": 500, "feind": {30}, "eigen": {10}, "lords": {10: 2, 30: 4}, "sp": 2},
    )
    lordschutz.MELDUNGEN.clear()
    for _ in range(lordschutz.MELDUNGEN_MAX + 150):
        paket, meld = lordschutz.filtern(
            {"befehle": [{"player": 2, "angriff": {"einheiten": [10], "ziel": 30}}]}
        )
        assert paket is None and len(meld) == 1
    assert len(lordschutz.MELDUNGEN) == lordschutz.MELDUNGEN_MAX


# ---------------------------------------------------------------------------
# 2. Press concurrency stress, calls preservation, OWN_LORD, due & raise_men
# ---------------------------------------------------------------------------


def _make_peek_bridge(owner_by_unit, state_by_unit, fire_gold_by_slot=None):
    """Minimal deterministic stand-in for Press.send()."""
    fire_gold_by_slot = fire_gold_by_slot or {}
    sent_orders = []
    lock = threading.Lock()

    def send(commands):
        lines = []
        for c in commands:
            if "laufDirekt" in c:
                lines.append("[villagestudio]: LAUFDIREKT: true")
            elif "angriff" in c:
                with lock:
                    sent_orders.append(c)
                lines.append(
                    "[villagestudio]: ANGRIFF eingereiht Tick 100: 1 Einheiten, Schlange 1"
                )
            elif "werbe" in c:
                with lock:
                    sent_orders.append(c)
                lines.append(
                    "[villagestudio]: WERBE Tick 100: Typ 73 in Gebaeude 0 - abgesetzt=true"
                )
            elif "peek" in c:
                addr = c["peek"]
                if addr == hands.GAME_TICK:
                    val = 200
                    lines.append("[villagestudio]: PEEK 0x%08X: %08X" % (addr, val))
                    continue
                if addr >= hands.UNITS:
                    nr, field = divmod(addr - hands.UNITS, hands.UNIT_SIZE)
                    place = owner_by_unit.get(nr, 2)
                    st = state_by_unit.get(nr, hands.FIGHTS)
                    if field == hands.WHO:
                        words = [2 | (73 << 16), 0, place << 16]
                    elif field == hands.TILE:
                        words = [50 | (50 << 16), 50 | (50 << 16)]
                    elif field == hands.STATE:
                        words = [st]
                    elif field == hands.STRIKES_AT:
                        words = [999]
                    elif field == hands.PLACE:
                        words = [(50 * 8) | ((50 * 8) << 16)]
                    else:
                        words = [0]
                    shown = " ".join("%08X" % w for w in words[: c["worte"]])
                    lines.append("[villagestudio]: PEEK 0x%08X: %s" % (addr, shown))
                else:
                    slot, field = divmod(addr - hands.PLACES, hands.PLACE_SIZE)
                    fg = fire_gold_by_slot.get(slot, (0, 0))
                    val = fg[0] if field == hands.AT_FIRE else fg[1]
                    lines.append("[villagestudio]: PEEK 0x%08X: %08X" % (addr, val))
        return lines

    return send, sent_orders


def test_press_concurrent_stress_no_races_or_deadlocks():
    send, _ = _make_peek_bridge(
        {10: 2, 11: 2, 20: 3}, {10: hands.FIGHTS, 11: hands.FREE[1], 20: hands.FIGHTS}
    )
    hand = hands.Press(send)
    goal = hands.Goal("unit", 500, True)
    levy = hands.Levy(73, 5, 60)

    errors = []
    done = threading.Event()
    tick_counter = [100]

    def next_view():
        if done.is_set():
            hand.close()
            return None
        tick_counter[0] += hands.EVERY
        return {"tick": tick_counter[0], "view": hands.MATCH_VIEW}

    worker = threading.Thread(target=hand.work, args=(next_view,), daemon=True)
    hand.send_out(2, {10: goal})
    worker.start()

    def brain():
        try:
            for i in range(120):
                hand.send_out(2, {10: goal} if i % 2 == 0 else {10: goal, 20: goal})
                hand.stay(2, {11: (60, 60)} if i % 3 == 0 else {})
                hand.weave(2, {11: ((52, 52), (55, 55))} if i % 4 == 0 else {})
                hand.enlist(2, levy if i % 2 == 0 else None)
                again = hand.told(2)
                for _k, _v in again.items():
                    pass
                hand.let_be(2, {10})
                hand.recruits(2)
                hand.struck(2)
                hand.pop_trouble()
        except Exception as exc:
            errors.append(exc)
        finally:
            done.set()
            hand.close()

    t_brain = threading.Thread(target=brain)
    t_brain.start()
    t_brain.join(timeout=10)
    worker.join(timeout=10)
    assert not t_brain.is_alive() and not worker.is_alive()
    assert not errors


def test_press_transient_exception_preserves_inflight_calls():
    fail_once = [True]
    gold = [1000]
    fire = [2]

    def bridge(commands):
        if any("peek" in c for c in commands):
            if fail_once[0]:
                fail_once[0] = False
                raise hands.NoAnswer("PEEK")
            lines = []
            for c in commands:
                addr = c["peek"]
                if addr == hands.GAME_TICK:
                    val = 200
                else:
                    _slot, field = divmod(addr - hands.PLACES, hands.PLACE_SIZE)
                    val = fire[0] if field == hands.AT_FIRE else gold[0]
                lines.append("[villagestudio]: PEEK 0x%08X: %08X" % (addr, val))
            return lines
        return ["[villagestudio]: WERBE Tick 200: Typ 73 in Gebaeude 0 - abgesetzt=true"]

    hand = hands.Press(bridge)
    levy = hands.Levy(73, 5, 60)
    in_flight = hands.Raised(100, 2, levy, 1120, 4, 5)
    hand.calls[2] = in_flight
    hand.enlist(2, levy)

    views = iter([{"tick": 150, "view": hands.MATCH_VIEW}])

    def next_view():
        try:
            return next(views)
        except StopIteration:
            hand.close()
            return None

    hand.somebody.clear = hand.close
    hand.work(next_view)

    assert hand.pop_trouble() == "NoAnswer: PEEK"
    assert hand.pop_trouble() is None
    assert hand.levies == {}
    assert 2 in hand.calls and hand.calls[2] == in_flight

    # Next count reconciles the preserved in-flight call!
    hand.raise_men(200)
    raised, total = hand.recruits(2)
    assert total == 2 and len(raised) == 1 and raised[0].number == 2
    assert not hand.calls


def test_press_goal_own_lord_preserved_on_retry():
    send, sent_orders = _make_peek_bridge({7: 2, 10: 2}, {7: hands.FIGHTS, 10: hands.FIGHTS})
    hand = hands.Press(send)
    hand.send_out(
        2,
        {
            7: hands.Goal("unit", 113, True, own_lord=True),
            10: hands.Goal("unit", 113, True),
        },
    )
    hand.turn(100)
    hand.turn(100 + hands.EVERY // 2)
    by_unit = {o["angriff"]["einheiten"][0]: o["angriff"] for o in sent_orders}
    assert by_unit[7].get(hands.OWN_LORD) is True
    assert hands.OWN_LORD not in by_unit[10]


def test_press_due_skips_when_nobody_is_out_and_raise_men_eye_fast_path():
    calls = []

    def bridge(commands):
        calls.append(commands)
        return []

    hand = hands.Press(bridge)
    levy = hands.Levy(73, 5, 60, leaves=2, keeps=100)
    hand.enlist(2, levy)

    # Nobody is in self.out -> due() returns None even in a match view
    assert hand.due({"tick": 100, "view": hands.MATCH_VIEW}) is None

    # eye view has at_fire <= leaves -> raise_men skips PEEK completely
    goods_rich = [0] * 24
    goods_rich[14] = 500
    view_no_fire = {
        "tick": 100,
        "view": hands.MATCH_VIEW,
        "players": [{"slot": 2, "at_fire": 2, "goods": goods_rich}],
    }
    hand.raise_men(100, view_no_fire)
    assert calls == []

    # eye view has fire > leaves but gold < keeps + price -> still skips PEEK
    goods_poor = [0] * 24
    goods_poor[14] = 150  # < 100 + 60
    view_poor = {
        "tick": 116,
        "view": hands.MATCH_VIEW,
        "players": [{"slot": 2, "at_fire": 5, "goods": goods_poor}],
    }
    hand.raise_men(116, view_poor)
    assert calls == []

    # eye view has fire > leaves AND gold >= keeps + price -> performs PEEK
    view_ready = {
        "tick": 132,
        "view": hands.MATCH_VIEW,
        "players": [{"slot": 2, "at_fire": 5, "goods": goods_rich}],
    }
    with pytest.raises(hands.NoAnswer):
        hand.raise_men(132, view_ready)
    assert len(calls) == 1


def test_hands_halt_guards_save_load_tick_drop_and_wegtest_sends_erster():
    sent = []
    ticks = iter([1000, 1005, 50])  # save-load drops tick to 50 mid-halt

    def bridge(commands):
        sent.append(commands)
        if any("wegtest" in c for c in commands):
            return ["[villagestudio]: WEGTEST 7: 001"]
        if any("angriff" in c for c in commands):
            return ["[villagestudio]: ANGRIFF eingereiht Tick 1000: 1 Einheiten, Schlange 1"]
        t = next(ticks)
        out = []
        for c in commands:
            addr = c["peek"]
            if addr == hands.GAME_TICK:
                val = t
            else:
                _, field = divmod(addr - hands.UNITS, hands.UNIT_SIZE)
                val = 1 if field in (hands.WHO, hands.WALKS) else 0
            out.append("[villagestudio]: PEEK 0x%08X: %08X" % (addr, val))
        return out

    h = hands.Hands(bridge, 2)
    h.halt([7])
    assert h.stopped == ([7], 0)

    found = h.targets([([7], (50, 50))])
    assert found[0] == hands.rings((50, 50), hands.NEAR)[2]
    wegtest_cmd = next(c["wegtest"] for batch in sent for c in batch if "wegtest" in c)
    assert wegtest_cmd.get("erster") is True


# ---------------------------------------------------------------------------
# 3. shared_file: Rewritten recovery after transient OSError + fd cleanup
# ---------------------------------------------------------------------------


def test_rewritten_recovers_after_transient_oserror_and_closes_handles(tmp_path, monkeypatch):
    path = tmp_path / "data.txt"
    path.write_bytes(b"first")

    real_open = shared_file.open_shared
    fail_next = [False]

    def flaky_open(p):
        if fail_next[0]:
            fail_next[0] = False
            raise OSError("transient swap collision")
        return real_open(p)

    monkeypatch.setattr(shared_file, "open_shared", flaky_open)

    with shared_file.Rewritten() as reader:
        assert reader.read(str(path)) == b"first"
        # Swap the underlying file so samestat fails and old handle is closed
        os.rename(path, tmp_path / "old.txt")
        path.write_bytes(b"second")
        fail_next[0] = True
        with pytest.raises(OSError, match="transient"):
            reader.read(str(path))
        # Must NOT have left a closed handle poisoned in reader.files
        assert str(path) not in reader.files
        assert reader.read(str(path)) == b"second"
        opened_handle = reader.files[str(path)]
        assert not opened_handle.closed
    assert opened_handle.closed and reader.files == {}


def test_growing_context_manager_closes_handle(tmp_path):
    log = tmp_path / "ucp3.log"
    log.write_text("hello\n", encoding="utf-8")
    with shared_file.Growing() as g:
        f = g.from_here_on(str(log))
        assert not f.closed
    assert f.closed and g.file is None


@pytest.mark.skipif(sys.platform != "win32", reason="Win32 handle/fd split test")
def test_open_shared_closes_fd_without_double_closing_handle(tmp_path, monkeypatch):
    import msvcrt

    path = tmp_path / "probe.bin"
    path.write_bytes(b"abc")
    closed_handles = []
    closed_fds = []

    class FakeKernel:
        def CreateFileW(self, *_a):
            return 12345

        def CloseHandle(self, h):
            closed_handles.append(h)

    monkeypatch.setattr(shared_file, "kernel", lambda: FakeKernel())
    monkeypatch.setattr(msvcrt, "open_osfhandle", lambda h, flags: 99)
    monkeypatch.setattr(shared_file.os, "close", lambda fd: closed_fds.append(fd))
    monkeypatch.setattr(
        shared_file.io,
        "open",
        lambda *_a, **_k: (_ for _ in ()).throw(OSError("io.open boom")),
    )
    with pytest.raises(OSError, match="io.open boom"):
        shared_file.open_shared(str(path))
    assert closed_fds == [99] and closed_handles == []


# ---------------------------------------------------------------------------
# 4. befehl: thread-safe new_ids, PID-aware _sperren, chunked receipt & atomic write
# ---------------------------------------------------------------------------


def test_befehl_new_ids_thread_safe(tmp_path, monkeypatch):
    monkeypatch.setattr(befehl, "MERKER", str(tmp_path / ".merker"))
    monkeypatch.setattr(befehl, "NUMBER_LOCK", str(tmp_path / ".merker.lock"))
    monkeypatch.setattr(befehl, "_IN_STOCK", [])
    monkeypatch.setattr(befehl, "_FETCHED", 0)
    monkeypatch.setattr(befehl, "_LETZTE", 0)

    barrier = threading.Barrier(4)
    buckets = [[] for _ in range(4)]

    def worker(idx):
        barrier.wait()
        for _ in range(50):
            buckets[idx].extend(befehl.new_ids(3))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
        assert not t.is_alive()

    all_ids = [n for b in buckets for n in b]
    assert len(all_ids) == 4 * 50 * 3
    assert len(set(all_ids)) == len(all_ids)


def test_befehl_sperren_checks_pid_liveness_before_evicting(tmp_path, monkeypatch):
    lock = tmp_path / ".sende"
    now = [10_000.0]

    class FakeClock:
        def time(self):
            return now[0]

        def sleep(self, sec):
            now[0] += sec

    monkeypatch.setattr(befehl, "time", FakeClock())

    # 1. Dead PID -> evicted immediately even if lockfile is brand new
    lock.write_text("999999", encoding="ascii")
    os.utime(lock, (now[0], now[0]))
    monkeypatch.setattr(befehl, "_pid_alive", lambda pid: False)
    befehl._sperren(str(lock))
    assert lock.read_text(encoding="ascii") == str(os.getpid())
    befehl._entsperren(str(lock))

    # 2. Live PID aged 10s (< STALE_LOCK_S) -> NOT evicted until STALE_LOCK_S passes
    lock.write_text("12345", encoding="ascii")
    os.utime(lock, (now[0] - 10.0, now[0] - 10.0))
    monkeypatch.setattr(befehl, "_pid_alive", lambda pid: True)
    start = now[0]
    befehl._sperren(str(lock))
    waited = now[0] - start
    # Had to wait at least STALE_LOCK_S - 10s before evicting the live PID lock
    assert waited >= befehl.STALE_LOCK_S - 10.0
    assert lock.read_text(encoding="ascii") == str(os.getpid())
    befehl._entsperren(str(lock))


def test_befehl_atomic_write_and_split_chunk_receipt(tmp_path, monkeypatch):
    cmd_path = tmp_path / "befehl.json"
    log_path = tmp_path / "ucp3.log"
    log_path.write_text("", encoding="utf-8")

    monkeypatch.setattr(befehl, "BEFEHL", str(cmd_path))
    monkeypatch.setattr(befehl, "LOG", str(log_path))
    monkeypatch.setattr(befehl, "LAUF", str(tmp_path / ".lauf"))
    monkeypatch.setattr(befehl, "PARTNER", False)
    monkeypatch.setattr(befehl, "_LOG", shared_file.Growing())

    writes = iter(["2026-12-30 | [villagestudio]: QUIT", "TUNG 777\n"])

    def fake_sleep(_sec):
        try:
            piece = next(writes)
        except StopIteration:
            return
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(piece)

    monkeypatch.setattr(befehl.time, "sleep", fake_sleep)
    lines = befehl.sende({"befehle": [{"peek": 1, "worte": 1}]}, nummer=777)
    assert any("QUITTUNG 777" in line for line in lines)
    assert cmd_path.is_file() and not (tmp_path / "befehl.json.tmp").exists()
    assert json.loads(cmd_path.read_text(encoding="utf-8"))["id"] == 777


# ---------------------------------------------------------------------------
# 5. Journal.find skips snapshots & Journal.resume survives crash-truncated resume
# ---------------------------------------------------------------------------


def test_journal_find_never_opens_snapshot_files(tmp_path, monkeypatch):
    when = datetime.datetime(2026, 12, 30, 12, 0, 0, tzinfo=datetime.timezone.utc)
    game = {"instance": "vanilla", "folder": "c:/game", "exe_bytes": 1, "extensions": []}
    j = record.Journal(str(tmp_path), game, lambda: when, lambda: "abcd12349999", lambda _m: None)
    view = {"tick": 1, "map": "Green Haven", "seed": 424242}
    j.enter(view, [{"place": 2, "ai_type": 17, "population": 0, "housing": 0}])
    j.note(
        "snapshot",
        tick=1,
        all_knowing=True,
        units={"columns": ["number", "owner"], "rows": [[1, 2]]},
        buildings={"columns": ["number", "owner"], "rows": [[1, 2]]},
    )
    j.close()
    (tmp_path / "extra.txt").write_text("ignore me", encoding="utf-8")

    opened = []
    real_gzip_open = gzip.open

    def spy_open(filename, *args, **kwargs):
        opened.append(os.path.basename(str(filename)))
        return real_gzip_open(filename, *args, **kwargs)

    monkeypatch.setattr(record.gzip, "open", spy_open)
    found = j.find(424242)
    assert found is not None
    assert all(".snapshots-" not in name and name.endswith(record.ENDING) for name in opened)


def test_journal_resume_survives_crash_truncated_resumed_line(tmp_path):
    when = datetime.datetime(2026, 12, 30, 12, 0, 0, tzinfo=datetime.timezone.utc)
    game = {"instance": "vanilla", "folder": "c:/game", "exe_bytes": 1, "extensions": []}
    said = []
    j = record.Journal(str(tmp_path), game, lambda: when, lambda: "abcd12349999", said.append)
    view = {"tick": 1, "map": "Green Haven", "seed": 424242}
    j.enter(view, [{"place": 2, "ai_type": 17, "population": 0, "housing": 0}])
    j.note(
        "snapshot",
        tick=1,
        all_knowing=True,
        units={"columns": ["number", "owner"], "rows": [[1, 2]]},
        buildings={"columns": ["number", "owner"], "rows": [[1, 2]]},
    )
    j.close()

    # Simulate a previous run that created .snapshots-2.jsonl.gz, but whose "resumed" line was lost in a crash!
    orphan_snap = record.snapshot_path(j.record.path, 2)
    Path(orphan_snap).write_bytes(b"orphaned partial snapshot stream")

    j2 = record.Journal(str(tmp_path), game, lambda: when, lambda: "ffff00001111", said.append)
    path, lines = j2.find(424242)
    j2.resume(path, lines, tick=50, parent=1)
    j2.note(
        "snapshot",
        tick=50,
        all_knowing=True,
        units={"columns": ["number", "owner"], "rows": [[1, 2]]},
        buildings={"columns": ["number", "owner"], "rows": [[1, 2]]},
    )
    j2.close()

    assert not said, "record must NOT be dropped on orphaned snapshot file"
    resumed = [line for line in record.read(path) if line.get("name") == "resumed"]
    assert resumed == [{"kind": "event", "tick": 50, "name": "resumed", "segment": 3, "parent": 1}]
    assert Path(record.snapshot_path(path, 3)).is_file()


def test_record_and_stream_allow_bare_relative_filename(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    r = record.Record("bare.jsonl.gz")
    r.line("event", tick=1, name="place_taken", place=2)
    assert len(record.read("bare.jsonl.gz")) == 1

    s = record.Stream("bare.snapshots-1.jsonl.gz")
    s.line(
        tick=1,
        all_knowing=True,
        units={"columns": ["number"], "rows": [[1]]},
        buildings={"columns": ["number"], "rows": [[1]]},
    )
    s.close()
    assert len(record.read("bare.snapshots-1.jsonl.gz")) == 1
    assert sys.modules["samurai_tables"] is record.tables


# ---------------------------------------------------------------------------
# 6. build.without_comments inline separator + start_check handle safety
# ---------------------------------------------------------------------------


def test_without_comments_preserves_token_boundary():
    assert pkg_build.without_comments("return--[[c]]1") == "return 1"
    assert pkg_build.without_comments("a--[[c]]--[[d]]b") == "a b"


@pytest.mark.skipif(sys.platform != "win32", reason="Win32 start_check tests")
def test_start_check_wait_signature_and_handle_cleanup(monkeypatch):
    sc = _load("start_check_safety", "tools/windows/start_check.py")
    assert sc.k32.WaitForSingleObject.argtypes == [sc.H, sc.wintypes.DWORD]
    assert sc.k32.WaitForSingleObject.restype == sc.wintypes.DWORD

    # game_process returns (None, None) cleanly on INVALID_HANDLE_VALUE
    monkeypatch.setattr(sc.k32, "CreateToolhelp32Snapshot", lambda *_a: sc.BAD_HANDLE)
    assert sc.game_process("c:\\nonexistent") == (None, None)

    # crashes_since closes both event handle and query handle even when event_xml raises
    closed = []

    class FakeEvt:
        def __init__(self):
            self.n = 0

        def EvtQuery(self, *_a):
            return 101

        def EvtNext(self, _q, _c, arr, *_a):
            if self.n:
                return False
            self.n += 1
            arr[0] = 202
            return True

        def EvtClose(self, h):
            closed.append(h)

    monkeypatch.setattr(sc, "wevt", FakeEvt())
    monkeypatch.setattr(sc, "event_xml", lambda _h: (_ for _ in ()).throw(RuntimeError("boom")))
    with pytest.raises(RuntimeError, match="boom"):
        sc.crashes_since("c:\\game", 0)
    assert closed == [202, 101]
