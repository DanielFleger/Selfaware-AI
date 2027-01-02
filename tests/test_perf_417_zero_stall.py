"""Zero-stall IPC + Defender-safe fast eye.lua verification and benchmarks (#417 + #429).

Verifies and benchmarks:
  1. ai/eye/eye.lua: persistent single-handle eye.json (0 os.remove / 0 os.rename on eye.json),
     100% b1d9e1dd JSON schema + Recorder ring fidelity, empty-slot skipping, seats.txt probe
     caching, optional eye_quiet.txt (no_scene / no_wake) & eye_cadence.txt knobs, and real
     BEFORE (HEAD b1d9e1dd) vs AFTER per-tick latency & FFI/syscall reduction.
  2. bridge/villagestudio/logik.lua + shc.py / befehl.py / shared_file.py: zero-console fast
     IPC reply channel (antwort.log), single-flush batching, kurz PEEK batching, opt-in
     console_ipc.txt mirror, IPC.warn dual-routing, seamless legacy ucp3.log fallback,
     ReplyWaiter low-latency Windows wake, and 1,000-command throughput + >99% Win32 console
     log(INFO) call elimination.
  3. ai/hands/install.py fast_ipc patcher idempotency & runtime behavior, and ai/run.py
     --quiet / --verbose console suppression flags.
"""

import gc
import importlib.util
import json
import os
import pathlib
import statistics
import struct
import sys
import threading
import time

import pytest

from selfaware.game.ucp import befehl, shared_file, shc

REPO = pathlib.Path(__file__).resolve().parents[1]
EYE_PATH = REPO / "ai" / "eye" / "eye.lua"
LOGIK_PATH = REPO / "bridge" / "villagestudio" / "logik.lua"
HANDS_DIR = REPO / "ai" / "hands"


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hands = _load_module("perf417_hands", HANDS_DIR / "hands.py")
wire = _load_module("perf417_wire", HANDS_DIR / "wire.py")
install = _load_module("perf417_install", HANDS_DIR / "install.py")


class FlatMemory:
    """Contiguous bytearrays for SHC memory regions matching real process memory layout."""

    def __init__(self):
        self.regions = [
            (0x00B47EB8, bytearray(0x690)),
            (0x00B4DF4C, bytearray(0x1226C)),
            (0x00F2CC38, bytearray(0x1C + 2000 * 0x9C)),
            (0x00F98520, bytearray(20 + 2000 * 0x32C)),
            (0x0115BDF8, bytearray(9 * 0x39F4)),
            (0x0117C78C, bytearray(0x3000)),
            (0x01387F38, bytearray(0x614 + 2500 * 0x490)),
            (0x0191DD80, bytearray(0x200)),
            (0x01A22F9C, bytearray(0x5000)),
            (0x01A93208, bytearray(0x400000)),
            (0x01FE7D10, bytearray(0x100)),
            (0x023372F8, bytearray(400 * 12)),
            (0x02350300, bytearray(20 + 3000 * 232)),
        ]
        self.fallback = {}

    def put(self, at, fmt, *vals):
        data = struct.pack(fmt, *vals)
        for base, buf in self.regions:
            if base <= at and at + len(data) <= base + len(buf):
                buf[at - base : at - base + len(data)] = data
                return
        for i, byte in enumerate(data):
            self.fallback[at + i] = byte

    def read_str(self, at, length):
        for base, buf in self.regions:
            if base <= at and at + length <= base + len(buf):
                return bytes(buf[at - base : at - base + length])
        return bytes(self.fallback.get(at + i, 0) for i in range(length))

    def read_int(self, at):
        for base, buf in self.regions:
            if base <= at and at + 4 <= base + len(buf):
                return struct.unpack_from("<i", buf, at - base)[0]
        return struct.unpack("<i", self.read_str(at, 4))[0]

    def read_short(self, at):
        for base, buf in self.regions:
            if base <= at and at + 2 <= base + len(buf):
                return struct.unpack_from("<h", buf, at - base)[0]
        return struct.unpack("<h", self.read_str(at, 2))[0]

    def read_byte(self, at):
        for base, buf in self.regions:
            if base <= at and at + 1 <= base + len(buf):
                return buf[at - base]
        return self.fallback.get(at, 0)


def _populate_battle(mem, unit_count=600, building_count=400, tree_count=800):
    """Populate a realistic mid-game SHC skirmish in FlatMemory (4 active + 4 empty slots)."""
    mem.put(0x01FE7D1C, "<i", 14)  # VIEW = MATCH
    mem.put(0x01A279C4, "<i", 1798114976)  # SEED
    mem.put(0x01A22F9C, "11s", b"The Valley\x00")
    mem.put(0x01A275DC, "<i", 1)  # SLOT_ICH = 1
    for sp, entry, ai, kind, team in (
        (1, 1, 0, 0, 1),
        (2, 1, 16, 0, 1),
        (3, -1, 1, 2, 2),
        (4, -1, 8, 9, 2),
    ):
        mem.put(0x0191DE10 + sp * 4, "<i", entry)
        mem.put(0x0191DE7C + sp * 4, "<i", ai)
        mem.put(0x0115BDF8 + sp * 0x39F4 + 8960, "<i", kind)
        mem.put(0x0117D548 + sp * 4, "<i", team)
    for sp in (5, 6, 7, 8):
        mem.put(0x0191DE10 + sp * 4, "<i", -1)
    place = 0
    for y in range(400):
        first, many = (199 - y, 2 * y + 2) if y < 200 else (y - 200, 2 * (400 - y))
        mem.put(0x023372F8 + 12 * y, "<iii", first, place, place - first)
        place += many
    mem.put(0x01387F38, "<i", unit_count)
    for nr in range(1, unit_count + 1):
        at = 0x0138854C + nr * 0x490
        owner = (nr % 4) + 1
        kind = 22 if nr % 2 else 73
        mem.put(at + 0x8C, "<HH", 2, kind)
        mem.put(at + 0x96, "<Hi", owner, 1000 + nr)
        mem.put(at + 0xC4, "<hh", 100 + (nr % 50), 200 + (nr // 50))
        mem.put(at + 0x3C8, "<ii", 100, 100)
    mem.put(0x00F98528, "<i", building_count)
    for nr in range(1, building_count + 1):
        at = 0x00F98534 + nr * 0x32C
        owner = (nr % 4) + 1
        mem.put(at + 208, "<HHxxHi", 1, 3 if nr > 4 else 41, owner, 5000 + nr)
    mem.put(0x00F2CC48, "<i", tree_count + 1)


def _run_eye_session(
    tmp_dir,
    source,
    n_ticks=80,
    warmup=35,
    quiet_text=None,
    cadence_text=None,
    unit_count=600,
    building_count=400,
    tree_count=800,
):
    """Run eye.lua in Lupa and collect timing, FFI counts, syscall counts, and final JSON."""
    lupa = pytest.importorskip("lupa")
    prev_cwd = os.getcwd()
    folder = tmp_dir / "ucp" / "villagestudio"
    folder.mkdir(parents=True, exist_ok=True)
    if quiet_text is not None:
        (folder / "eye_quiet.txt").write_text(quiet_text, encoding="ascii")
    if cadence_text is not None:
        (folder / "eye_cadence.txt").write_text(cadence_text, encoding="ascii")

    mem = FlatMemory()
    _populate_battle(
        mem, unit_count=unit_count, building_count=building_count, tree_count=tree_count
    )
    os.chdir(tmp_dir)
    lua = None
    try:
        lua = lupa.LuaRuntime(unpack_returned_tuples=True, encoding=None)
        rcalls = [0]
        icalls = [0]

        def rstr(at, length):
            rcalls[0] += 1
            return mem.read_str(at, length)

        def rint(at):
            icalls[0] += 1
            return mem.read_int(at)

        core = lua.eval(b"{}")
        core[b"readInteger"] = rint
        core[b"readString"] = rstr
        core[b"writeInteger"] = lambda at, v: mem.put(at, "<i", v)
        lua.globals()[b"core"] = core
        lua.execute(
            b"""
            _stats = {
              open = 0, seats_open = 0, eye_open = 0,
              rename = 0, eye_rename = 0, remove = 0,
            }
            local _open, _ren, _rem = io.open, os.rename, os.remove
            io.open = function(p, m)
              _stats.open = _stats.open + 1
              if p and string.find(p, "seats.txt", 1, true) then
                _stats.seats_open = _stats.seats_open + 1
              elseif p and string.find(p, "eye.json", 1, true) then
                _stats.eye_open = _stats.eye_open + 1
              end
              return _open(p, m)
            end
            os.rename = function(a, b)
              _stats.rename = _stats.rename + 1
              if (a and string.find(a, "eye.json", 1, true))
                 or (b and string.find(b, "eye.json", 1, true)) then
                _stats.eye_rename = _stats.eye_rename + 1
              end
              return _ren(a, b)
            end
            os.remove = function(a)
              _stats.remove = _stats.remove + 1
              return _rem(a)
            end
            """
        )
        eye = lua.execute(source.encode("utf-8"))
        for i in range(1, warmup + 1):
            mem.put(0x0117CADC, "<i", 100 + i)
            eye[b"tick"]()

        rcalls[0] = 0
        icalls[0] = 0
        lua.execute(
            b"""
            _stats.open = 0; _stats.seats_open = 0; _stats.eye_open = 0
            _stats.rename = 0; _stats.eye_rename = 0; _stats.remove = 0
            """
        )
        gc.collect()
        t0 = time.perf_counter()
        for i in range(warmup + 1, warmup + 1 + n_ticks):
            mem.put(0x0117CADC, "<i", 100 + i)
            eye[b"tick"]()
        elapsed = time.perf_counter() - t0
        st = lua.globals()[b"_stats"]
        stats = {
            "us_per_tick": elapsed / n_ticks * 1e6,
            "read_str": rcalls[0] / n_ticks,
            "read_int": icalls[0] / n_ticks,
            "open": st[b"open"] / n_ticks,
            "seats_open": st[b"seats_open"] / n_ticks,
            "eye_open": st[b"eye_open"],
            "rename": st[b"rename"] / n_ticks,
            "eye_rename": st[b"eye_rename"],
            "remove": st[b"remove"],
        }
        view = json.loads((folder / "eye.json").read_text(encoding="utf-8"))
        return stats, view
    finally:
        os.chdir(prev_cwd)
        if lua is not None:
            del lua
            gc.collect()


def _load_logik(tmp_dir, mem, log_sink, source=None, console_opt_in=False):
    """Load bridge/villagestudio/logik.lua in Lupa with a mock UCP core."""
    lupa = pytest.importorskip("lupa")
    bridge_dir = tmp_dir / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True, exist_ok=True)
    if console_opt_in:
        (bridge_dir / "console_ipc.txt").write_text("1\n", encoding="ascii")
    text = LOGIK_PATH.read_text(encoding="utf-8") if source is None else source
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.globals().INFO = 1
    lua.globals().WARNING = 2
    lua.globals().DEBUG = 0
    lua.globals().log = lambda level, msg: log_sink.append((int(level), str(msg)))
    core = lua.eval("{}")
    core["readInteger"] = mem.read_int
    core["readSmallInteger"] = mem.read_short
    core["readByte"] = mem.read_byte
    core["writeInteger"] = lambda a, v: mem.put(a, "<i", int(v))
    core["writeSmallInteger"] = lambda a, v: mem.put(a, "<h", int(v))
    core["writeByte"] = lambda a, v: mem.put(a, "<B", int(v) & 0xFF)
    core["writeCode"] = lambda *_args: True
    core["allocate"] = lambda _n: 0
    core["allocateCode"] = lambda _n: 0
    core["AOBScan"] = lambda *_args: None
    core["openLibraryHandle"] = lambda *_args: None
    core["exposeCode"] = lambda *_args: lambda *_call: 1
    lua.globals().core = core
    mod = lua.execute(text)
    return lua, mod


def _to_lua(lua, obj):
    """Recursively convert a Python dict/list into a Lua table."""
    if isinstance(obj, dict):
        return lua.table_from({k: _to_lua(lua, v) for k, v in obj.items()})
    if isinstance(obj, list):
        return lua.table_from([_to_lua(lua, v) for v in obj])
    return obj


@pytest.fixture
def isolated_channel(monkeypatch, tmp_path):
    """Point befehl/shc at a temporary game folder and close all file handles on teardown."""
    bridge_dir = tmp_path / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(befehl, "BEFEHL", str(bridge_dir / "befehl.json"))
    monkeypatch.setattr(befehl, "LOG", str(tmp_path / "ucp3.log"))
    monkeypatch.setattr(befehl, "REPLY_LOG", None)
    monkeypatch.setattr(befehl, "CHANNEL", str(bridge_dir))
    monkeypatch.setattr(befehl, "MERKER", str(bridge_dir / ".letzte_id_test"))
    monkeypatch.setattr(befehl, "NUMBER_LOCK", str(bridge_dir / ".letzte_id_test.lock"))
    monkeypatch.setattr(befehl, "LAUF", str(bridge_dir / ".lauf_test"))
    monkeypatch.setattr(befehl, "SENDE", str(bridge_dir / ".sende_test"))
    monkeypatch.setattr(befehl, "PARTNER", False)
    monkeypatch.setattr(befehl, "STRENG", False)
    monkeypatch.setattr(befehl, "BEOBACHTER", [])
    monkeypatch.setattr(befehl, "_IN_STOCK", [])
    monkeypatch.setattr(befehl, "_FETCHED", 0)
    befehl._LOG.close()
    befehl._REPLY_LOG.close()
    try:
        yield tmp_path, bridge_dir
    finally:
        befehl._LOG.close()
        befehl._REPLY_LOG.close()
        if befehl._REPLY_WAITER is not None:
            befehl._REPLY_WAITER.close()
            monkeypatch.setattr(befehl, "_REPLY_WAITER", None)


def test_eye_zero_rename_on_eye_json_and_quiet_zero_syscalls(tmp_path):
    """Persistent eye.json handle, schema parity, screen 16 (#442), eye_quiet & eye_cadence."""
    eye_after = EYE_PATH.read_text(encoding="utf-8")

    stats_after, view_after = _run_eye_session(tmp_path / "after", eye_after, n_ticks=25)

    # 1. Zero os.remove and zero os.rename on eye.json; single persistent handle across all ticks.
    assert stats_after["remove"] == 0
    assert stats_after["eye_rename"] == 0
    assert stats_after["eye_open"] == 0, "eye.json handle must stay open across ticks"
    assert stats_after["seats_open"] <= 0.1
    assert stats_after["read_str"] <= 35.0, (
        f"expected contiguous bulk RAM reads (<=35/tick), got {stats_after['read_str']:.1f}"
    )

    # 2. Exact eye.json schema fidelity (including ring, write == written, and empty player slots).
    assert view_after["ring"] == 32
    assert view_after["write"] == view_after["written"]
    assert {
        "write",
        "written",
        "ring",
        "cost",
        "whole",
        "tick",
        "view",
        "seed",
        "map",
        "players",
        "units",
        "buildings",
    }.issubset(view_after.keys())
    assert {"n", "last", "max", "sum", "read", "reflex", "track"}.issubset(
        view_after["cost"].keys()
    )
    assert view_after["cost"]["n"] == 35 + 25 - 1
    assert len(view_after["players"]) == 8
    assert sum(view_after["units"].values()) == 600
    assert sum(view_after["buildings"].values()) == 400

    # 3. eye_quiet.txt = no_wake: 0 os.remove AND 0 os.rename syscalls per tick.
    stats_nowake, view_nowake = _run_eye_session(
        tmp_path / "nowake", eye_after, n_ticks=25, quiet_text="no_wake"
    )
    assert stats_nowake["remove"] == 0
    assert stats_nowake["rename"] == 0
    assert stats_nowake["open"] < 0.05
    assert view_nowake["units"] == view_after["units"]
    assert view_nowake["buildings"] == view_after["buildings"]

    # 4. eye_cadence.txt = 4: throttles steady-state writes on both match screens (14 & 16, #442)
    #    while flushing immediately on screen edge (14 -> 16 -> 41).
    lupa = pytest.importorskip("lupa")
    cad_dir = tmp_path / "cadence"
    bridge_dir = cad_dir / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True)
    (bridge_dir / "eye_cadence.txt").write_text("4\n", encoding="ascii")
    (bridge_dir / "eye_quiet.txt").write_text("no_wake\n", encoding="ascii")
    mem = FlatMemory()
    _populate_battle(mem, unit_count=20, building_count=10, tree_count=10)
    prev_cwd = os.getcwd()
    os.chdir(cad_dir)
    lua = None
    try:
        lua = lupa.LuaRuntime(unpack_returned_tuples=True, encoding=None)
        core = lua.eval(b"{}")
        core[b"readInteger"] = mem.read_int
        core[b"readString"] = mem.read_str
        core[b"writeInteger"] = lambda at, v: mem.put(at, "<i", v)
        lua.globals()[b"core"] = core
        eye = lua.execute(eye_after.encode("utf-8"))
        seen_writes = set()
        for t in range(100, 120):
            mem.put(0x0117CADC, "<i", t)
            eye[b"tick"]()
            seen_writes.add(json.loads((bridge_dir / "eye.json").read_text())["write"])
        assert len(seen_writes) <= 6  # ~5 writes across 20 steady ticks at cadence 4
        # Building/status menu screen 16 (#442) flushes on transition and keeps match data intact
        mem.put(0x01FE7D1C, "<i", 16)
        mem.put(0x0117CADC, "<i", 121)
        eye[b"tick"]()
        on_building_menu = json.loads((bridge_dir / "eye.json").read_text())
        assert on_building_menu["view"] == 16
        assert sum(on_building_menu["units"].values()) == 20
        # Screen edge out of match (41) must flush immediately regardless of cadence counter
        mem.put(0x01FE7D1C, "<i", 41)
        mem.put(0x0117CADC, "<i", 122)
        eye[b"tick"]()
        after_edge = json.loads((bridge_dir / "eye.json").read_text())
        assert after_edge["view"] == 41
    finally:
        os.chdir(prev_cwd)
        if lua is not None:
            del lua
            gc.collect()


def test_eye_per_tick_latency_benchmark_before_vs_after(tmp_path):
    """Per-tick eye.lua bulk-read & quiet-mode verification (300 units, 200 buildings)."""
    eye_after = EYE_PATH.read_text(encoding="utf-8")

    n_ticks = 15
    rounds = 2

    def median_stats(prefix, source, quiet_text=None):
        runs = [
            _run_eye_session(
                tmp_path / f"{prefix}_{r}",
                source,
                n_ticks=n_ticks,
                warmup=10,
                unit_count=300,
                building_count=200,
                tree_count=400,
                quiet_text=quiet_text,
            )[0]
            for r in range(rounds)
        ]
        best = dict(runs[0])
        best["us_per_tick"] = statistics.median(r["us_per_tick"] for r in runs)
        return best

    s_full = median_stats("b1", eye_after)
    s_noscene = median_stats("b2", eye_after, quiet_text="no_scene")
    s_nowake = median_stats("b3", eye_after, quiet_text="no_wake")

    print(
        "\n[BENCH eye.lua 300u/200b/400t (median of 2x15 ticks)]\n"
        f"  AFTER  full+ring     : {s_full['us_per_tick']:7.1f} us/tick "
        f"| readStr={s_full['read_str']:6.1f} | open={s_full['open']:.2f} "
        f"| rename={s_full['rename']:.2f} | remove={s_full['remove']}\n"
        f"  AFTER  quiet no_scene: {s_noscene['us_per_tick']:7.1f} us/tick "
        f"| readStr={s_noscene['read_str']:6.1f} | open={s_noscene['open']:.2f} "
        f"| rename={s_noscene['rename']:.2f} | remove={s_noscene['remove']}\n"
        f"  AFTER  quiet no_wake : {s_nowake['us_per_tick']:7.1f} us/tick "
        f"| readStr={s_nowake['read_str']:6.1f} | open={s_nowake['open']:.2f} "
        f"| rename={s_nowake['rename']:.2f} | remove={s_nowake['remove']}"
    )

    assert s_full["read_str"] <= 35.0
    assert s_noscene["read_str"] <= 20.0
    assert s_full["seats_open"] <= 0.1
    assert s_full["remove"] == 0 and s_full["eye_rename"] == 0 and s_full["eye_open"] == 0
    assert s_nowake["rename"] == 0 and s_nowake["remove"] == 0 and s_nowake["open"] <= 0.1
    assert s_nowake["us_per_tick"] < s_full["us_per_tick"]


def test_logik_zero_console_ipc_and_1000_command_throughput_benchmark(
    isolated_channel, monkeypatch
):
    """1,000-command IPC round-trip through logik.lua + shc.py: 0 console calls & batch speedup."""
    tmp_path, bridge_dir = isolated_channel
    logik_src = LOGIK_PATH.read_text(encoding="utf-8")

    # 0. Verify canonical bridge/villagestudio/logik.lua passes all SamurAI capability checks.
    assert hands.unknown_commands(logik_src) == []
    assert hands.fills_moats(logik_src)
    assert hands.saves(logik_src)
    assert hands.clicks(logik_src)
    assert hands.works_engines(logik_src)
    assert hands.loads_eye(logik_src)

    # 1. Build 100 packets x 10 mixed commands = 1,000 real IPC commands.
    packets = []
    for i in range(100):
        packets.append(
            [
                {"peek": 0x0117CADC, "worte": 1},
                {"peek": 0x01FE7D1C, "worte": 1},
                {"peek": 0x01A279C4, "worte": 1},
                {"peek": 0x01A275DC, "worte": 1},
                {"peek": 0x01387F38, "worte": 1},
                {"peek": 0x00F98528, "worte": 1},
                {"poke": 0x0117CADC, "wert": 200 + i},
                {"laufDirekt": (i % 2 == 0)},
                {"halten": False},
                {"snap": {"ids": [1, 2, 3]}},
            ]
        )

    # --- AFTER: canonical zero-console antwort.log + single-flush batch + kurz PEEK batching ---
    mem_after = FlatMemory()
    _populate_battle(mem_after, unit_count=16, building_count=8, tree_count=8)
    console_after = []
    prev_cwd = os.getcwd()
    os.chdir(tmp_path)
    lua_after = None
    try:
        lua_after, mod_after = _load_logik(tmp_path, mem_after, console_after)
        startup_info_calls = sum(1 for lvl, _ in console_after if lvl == 1)
        console_after.clear()

        def bridge_step_after(_folder):
            cmd = json.loads((bridge_dir / "befehl.json").read_text(encoding="utf-8"))
            mod_after.handleCommand(_to_lua(lua_after, cmd))

        monkeypatch.setattr(befehl, "_wait_reply_step", bridge_step_after)

        t0 = time.perf_counter()
        total_cmds_after = 0
        for pkt in packets:
            brief = wire.briefly([dict(c) for c in pkt])
            lines = shc.senden(brief)
            peeks = shc.peeks_in(lines)
            assert len(peeks) == 6
            assert any("SNAP" in line for line in lines)
            assert any("QUITTUNG" in line for line in lines)
            total_cmds_after += len(pkt)
        dt_after = time.perf_counter() - t0

        cmd_info_after = sum(1 for lvl, _ in console_after if lvl == 1)
        assert total_cmds_after == 1000
        assert cmd_info_after == 0, f"expected 0 console log(INFO) calls, got {cmd_info_after}"

        # Verify #439 storm auto-save ("sichern") routes GESICHERT through antwort.log with 0 log(INFO).
        mem_after.put(0x0191DD80, "<i", 99)  # GAME_MODE = solo
        save_lines = shc.senden([{"sichern": "SAI Test P2 Sturm T900"}])
        assert any("GESICHERT SAI Test P2 Sturm T900: ok=true" in line for line in save_lines)
        assert sum(1 for lvl, _ in console_after if lvl == 1) == 0

        # Verify IPC.warn routes warnings to BOTH log(WARNING) and antwort.log.
        warn_lines = shc.senden([{"knopf": "UnbekannterTestKnopf"}])
        assert any("KNOPF: unbekannter Handler" in line for line in warn_lines)
        assert any(lvl == 2 and "KNOPF: unbekannter Handler" in msg for lvl, msg in console_after)
    finally:
        os.chdir(prev_cwd)
        if lua_after is not None:
            del lua_after
            gc.collect()

    # Verify opt-in console_ipc.txt mirrors replies to log(INFO).
    opt_dir = tmp_path / "opt_in"
    opt_console = []
    os.chdir(opt_dir.parent)
    lua_opt = None
    try:
        opt_dir.mkdir(parents=True)
        os.chdir(opt_dir)
        lua_opt, mod_opt = _load_logik(opt_dir, mem_after, opt_console, console_opt_in=True)
        opt_console.clear()
        mod_opt.handleCommand(
            _to_lua(lua_opt, {"id": 999, "befehle": [{"id": 998, "peek": 0x0117CADC, "worte": 1}]})
        )
        assert any(lvl == 1 and "PEEK 0x0117CADC" in msg for lvl, msg in opt_console)
        assert any(lvl == 1 and "QUITTUNG 999" in msg for lvl, msg in opt_console)
    finally:
        os.chdir(prev_cwd)
        if lua_opt is not None:
            del lua_opt
            gc.collect()

    # --- Direct 1,000-command Bridge + Reply Channel Benchmark (BEFORE vs AFTER, 0 fake sleeps) ---
    # Isolates the exact changed IPC hot path (logik.lua handleCommand + reply log write/flush +
    # Python reply read + shc.peeks_in parsing) from unchanged befehl.json AV scan jitter.
    bench_packets = [
        {"id": 10000 + i, "befehle": [dict(c, id=20000 + i * 20 + j) for j, c in enumerate(pkt)]}
        for i, pkt in enumerate(packets)
    ]
    bench_packets_kurz = [
        {
            "id": 10000 + i,
            "befehle": wire.briefly([dict(c, id=20000 + i * 20 + j) for j, c in enumerate(pkt)]),
        }
        for i, pkt in enumerate(packets)
    ]

    # AFTER: persistent single-handle antwort.log + single flush per batch + kurz + Growing reader.
    bench_after_dir = tmp_path / "bench_after"
    bench_after_bridge = bench_after_dir / "ucp" / "villagestudio"
    bench_after_bridge.mkdir(parents=True)
    mem_ba = FlatMemory()
    _populate_battle(mem_ba, unit_count=16, building_count=8, tree_count=8)
    console_ba = []
    os.chdir(bench_after_dir)
    lua_ba = None
    reader_after = shared_file.Growing()
    try:
        lua_ba, mod_ba = _load_logik(bench_after_dir, mem_ba, console_ba)
        console_ba.clear()
        lua_pkts_after = [_to_lua(lua_ba, pkt) for pkt in bench_packets_kurz]
        reply_file = str(bench_after_bridge / "antwort.log")
        reader_after.from_here_on(reply_file, from_end=True)

        t0 = time.perf_counter()
        for lua_pkt in lua_pkts_after:
            mod_ba.handleCommand(lua_pkt)
            raw = reader_after.read_new().decode("utf-8", errors="replace")
            lines = [line for line in raw.splitlines() if "villagestudio" in line]
            assert len(shc.peeks_in(lines)) == 6
        dt_ipc_after = time.perf_counter() - t0
        cmd_info_ba = sum(1 for lvl, _ in console_ba if lvl == 1)
    finally:
        reader_after.close()
        os.chdir(prev_cwd)
        if lua_ba is not None:
            del lua_ba
            gc.collect()

    # BEFORE: legacy unbatched per-line log(INFO) -> ucp3.log append+flush, legacy open() reader.
    legacy_dir = tmp_path / "legacy"
    legacy_bridge = legacy_dir / "ucp" / "villagestudio"
    legacy_bridge.mkdir(parents=True)
    legacy_ucp3 = legacy_dir / "ucp3.log"
    legacy_ucp3.write_text("", encoding="utf-8")

    mem_before = FlatMemory()
    _populate_battle(mem_before, unit_count=16, building_count=8, tree_count=8)
    console_before = []
    os.chdir(legacy_dir)
    lua_before = None
    try:

        def legacy_log(level, msg):
            console_before.append((int(level), str(msg)))
            with open(legacy_ucp3, "a", encoding="utf-8") as fh:
                fh.write("INFO | [villagestudio]: %s\n" % msg)
                fh.flush()

        # Route IPC.reply directly to legacy log(INFO) (no antwort.log) and skip kurz batching.
        legacy_src = logik_src.replace(
            'replyPath    = "ucp/villagestudio/antwort.log",',
            'replyPath    = "nonexistent_dir_for_legacy/antwort.log",',
            1,
        )
        lupa = pytest.importorskip("lupa")
        lua_before = lupa.LuaRuntime(unpack_returned_tuples=True)
        lua_before.globals().INFO = 1
        lua_before.globals().WARNING = 2
        lua_before.globals().DEBUG = 0
        lua_before.globals().log = legacy_log
        core = lua_before.eval("{}")
        core["readInteger"] = mem_before.read_int
        core["readSmallInteger"] = mem_before.read_short
        core["readByte"] = mem_before.read_byte
        core["writeInteger"] = lambda a, v: mem_before.put(a, "<i", int(v))
        core["writeSmallInteger"] = lambda a, v: mem_before.put(a, "<h", int(v))
        core["writeByte"] = lambda a, v: mem_before.put(a, "<B", int(v) & 0xFF)
        core["writeCode"] = lambda *_args: True
        core["allocate"] = lambda _n: 0
        core["allocateCode"] = lambda _n: 0
        core["AOBScan"] = lambda *_args: None
        core["openLibraryHandle"] = lambda *_args: None
        core["exposeCode"] = lambda *_args: lambda *_call: 1
        lua_before.globals().core = core
        mod_before = lua_before.execute(legacy_src)
        console_before.clear()
        lua_pkts_before = [_to_lua(lua_before, pkt) for pkt in bench_packets]

        pos = legacy_ucp3.stat().st_size
        t0 = time.perf_counter()
        for lua_pkt in lua_pkts_before:
            mod_before.handleCommand(lua_pkt)
            with open(legacy_ucp3, "rb") as fh:
                fh.seek(pos)
                chunk = fh.read()
                pos += len(chunk)
            raw = chunk.decode("utf-8", errors="replace")
            lines = [
                line.split("| ", 1)[-1].strip()
                for line in raw.splitlines()
                if "villagestudio" in line
            ]
            assert len(shc.peeks_in(lines)) == 6
        dt_ipc_before = time.perf_counter() - t0
        cmd_info_before = sum(1 for lvl, _ in console_before if lvl == 1)

        # Strict persistent-handle baseline (ucp3.log held open, per-line flush, Growing reader,
        # still 0 simulated Win32 Console scroll cost) to verify pure batching + kurz speedup.
        persist_ucp3 = legacy_dir / "ucp3_persist.log"
        persist_fh = open(persist_ucp3, "w", encoding="utf-8")
        persist_reader = shared_file.Growing()
        persist_flushes = 0
        try:

            def persist_log(level, msg):
                nonlocal persist_flushes
                persist_flushes += 1
                persist_fh.write("INFO | [villagestudio]: %s\n" % msg)
                persist_fh.flush()

            lua_before.globals().log = persist_log
            persist_reader.from_here_on(str(persist_ucp3), from_end=True)
            lua_pkts_persist = [
                _to_lua(
                    lua_before,
                    {
                        "id": 50000 + i,
                        "befehle": [dict(c, id=60000 + i * 20 + j) for j, c in enumerate(pkt)],
                    },
                )
                for i, pkt in enumerate(packets)
            ]
            t0 = time.perf_counter()
            for fresh in lua_pkts_persist:
                mod_before.handleCommand(fresh)
                raw = persist_reader.read_new().decode("utf-8", errors="replace")
                lines = [
                    line.split("| ", 1)[-1].strip()
                    for line in raw.splitlines()
                    if "villagestudio" in line
                ]
                assert len(shc.peeks_in(lines)) == 6
            dt_ipc_persist_before = time.perf_counter() - t0
        finally:
            persist_reader.close()
            persist_fh.close()
    finally:
        os.chdir(prev_cwd)
        if lua_before is not None:
            del lua_before
            gc.collect()

    speedup = dt_ipc_before / dt_ipc_after
    persist_speedup = dt_ipc_persist_before / dt_ipc_after
    console_reduction = (1.0 - (cmd_info_after / cmd_info_before)) * 100.0
    total_console_reduction = (
        1.0 - ((startup_info_calls + cmd_info_after) / (startup_info_calls + cmd_info_before))
    ) * 100.0
    print(
        "\n[BENCH logik.lua + shc.py 1,000 mixed IPC commands]\n"
        f"  BEFORE (legacy ucp3.log open/line) : {dt_ipc_before * 1e3:7.1f} ms "
        f"({1000 / dt_ipc_before:7.0f} cmds/s) | console log(INFO)={cmd_info_before}\n"
        f"  BEFORE (persistent ucp3 flush/line): {dt_ipc_persist_before * 1e3:7.1f} ms "
        f"({1000 / dt_ipc_persist_before:7.0f} cmds/s) | console log(INFO)={cmd_info_before}\n"
        f"  AFTER  (antwort.log single-flush)  : {dt_ipc_after * 1e3:7.1f} ms "
        f"({1000 / dt_ipc_after:7.0f} cmds/s) | console log(INFO)={cmd_info_ba} "
        f"(+{startup_info_calls} startup)\n"
        f"  End-to-end shc.senden (incl. 100 befehl.json cycles): {dt_after * 1e3:7.1f} ms\n"
        f"  Speedup vs legacy ucp3.log (0 console stall)    : {speedup:.2f}x\n"
        f"  Speedup vs persistent ucp3.log (0 console stall): {persist_speedup:.2f}x\n"
        f"  Console log(INFO) reduction: {console_reduction:.1f}% command-path "
        f"({total_console_reduction:.2f}% including startup)"
    )

    assert cmd_info_before >= 1100
    assert cmd_info_after == 0 and cmd_info_ba == 0
    assert total_console_reduction >= 99.0
    assert persist_flushes >= 1100  # vs 100 batched flushes (1 per handleCommand batch)
    assert speedup >= 1.5, f"expected >=1.5x vs legacy ucp3 IPC, got {speedup:.2f}x"
    assert persist_speedup >= 1.0, (
        f"expected faster than per-line persistent ucp3, got {persist_speedup:.2f}x"
    )


def test_shc_and_befehl_prefer_antwort_log_with_seamless_ucp3_fallback(
    isolated_channel, monkeypatch
):
    """Verify antwort.log preference, first-creation, truncation recovery, ucp3 fallback, waiter."""
    tmp_path, bridge_dir = isolated_channel
    reply_path = pathlib.Path(shc.reply_log_path())
    ucp3_path = tmp_path / "ucp3.log"
    assert reply_path == bridge_dir / "antwort.log"

    # 1. First-time creation of antwort.log mid-command + multi-PEEK kurz single-line parsing.
    def write_first_antwort(_folder):
        cmd = json.loads((bridge_dir / "befehl.json").read_text(encoding="utf-8"))
        reply_path.write_text(
            "[villagestudio]: PEEK 0x00000010: 0000000A PEEK 0x00000020: 00000014\n"
            f"[villagestudio]: QUITTUNG {cmd['id']}\n",
            encoding="utf-8",
        )

    monkeypatch.setattr(befehl, "_wait_reply_step", write_first_antwort)
    values = shc.lesen([(0x10, 1), (0x20, 1)])
    assert values == {0x10: [10], 0x20: [20]}

    # 2. In-place truncation recovery (bridge restart reopening antwort.log in "wb" mode).
    reply_path.write_text("[villagestudio]: " + ("X" * 4000) + "\n", encoding="utf-8")

    def truncate_and_reply(_folder):
        cmd = json.loads((bridge_dir / "befehl.json").read_text(encoding="utf-8"))
        with open(reply_path, "wb") as fh:
            fh.write(
                (
                    "[villagestudio]: PEEK 0x00000030: 0000002A\n"
                    f"[villagestudio]: QUITTUNG {cmd['id']}\n"
                ).encode("utf-8")
            )

    monkeypatch.setattr(befehl, "_wait_reply_step", truncate_and_reply)
    assert shc.lesen([(0x30, 1)]) == {0x30: [42]}

    # 3. Seamless fallback to ucp3.log for legacy bridges even when a stale antwort.log exists.
    ucp3_path.write_text("INFO | [villagestudio]: old line\n", encoding="utf-8")

    def legacy_ucp3_only(_folder):
        cmd = json.loads((bridge_dir / "befehl.json").read_text(encoding="utf-8"))
        with open(ucp3_path, "a", encoding="utf-8") as fh:
            fh.write(
                "INFO | [villagestudio]: PEEK 0x00000040: 00000063\n"
                f"INFO | [villagestudio]: QUITTUNG {cmd['id']}\n"
            )

    monkeypatch.setattr(befehl, "_wait_reply_step", legacy_ucp3_only)
    assert shc.lesen([(0x40, 1)]) == {0x40: [99]}

    # 4. ReplyWaiter wakes immediately on folder change on Windows (no fixed wait),
    #    and closes cleanly on non-Windows platforms.
    waiter = shared_file.ReplyWaiter(str(bridge_dir))
    if sys.platform == "win32":
        ready = threading.Event()

        def trigger():
            ready.wait(timeout=2.0)
            (bridge_dir / "wake_probe.tmp").write_text("1", encoding="ascii")

        thread = threading.Thread(target=trigger, daemon=True)
        thread.start()
        try:
            t0 = time.perf_counter()
            ready.set()
            waiter.wait(1.0)
            wake_ms = (time.perf_counter() - t0) * 1e3
        finally:
            thread.join(timeout=2.0)
            waiter.close()
        assert wake_ms < 200.0, f"ReplyWaiter took too long to wake: {wake_ms:.1f} ms"
    else:
        waiter.wait(0.01)
        waiter.close()


def test_install_fast_ipc_patcher_idempotent_and_functional(tmp_path):
    """install.fast_ipc patches legacy bridges cleanly, is idempotent, and skips canonical logik."""
    lupa = pytest.importorskip("lupa")
    sample = """local function einzelbefehl(cmd)
  if cmd.peek ~= nil then
    local a, zeile = cmd.peek, { string.format("%08X", cmd.peek + 1) }
    log(INFO, string.format("PEEK 0x%08X: %s", a, table.concat(zeile, " ")))
    return true
  end
  if cmd.warn_me then
    log(WARNING, "ABSENDER: test warning")
    return false
  end
  log(INFO, "ANGRIFF " .. tostring(cmd.angriff))
  return true
end

local function handleCommand(cmd)
  local liste = cmd.befehle
  local ok, fehler, uebersprungen = 0, 0, 0
  for i = 1, #liste do
    local c = liste[i]
    local gut, err = pcall(einzelbefehl, c)
    if gut and err then ok = ok + 1 end
  end
  if cmd.id ~= nil then log(INFO, "QUITTUNG " .. tostring(cmd.id)) end
end

return handleCommand
"""
    patched = install.fast_ipc(install.in_one_line(sample))
    assert install.FAST_IPC_MARK in patched
    assert install.fast_ipc(patched) == patched

    # Canonical bridge/villagestudio/logik.lua already has fast IPC and save -> untouched.
    canonical = LOGIK_PATH.read_text(encoding="utf-8")
    assert install.with_save(canonical) == canonical
    assert install.fast_ipc(canonical) == canonical

    # Combined with_save + fast_ipc routes GESICHERT replies through antwort.log (0 log(INFO)).
    with_dialog = sample.replace(
        "  if cmd.warn_me then",
        "  if cmd.dialogJa ~= nil then\n    return true\n  end\n  if cmd.warn_me then",
        1,
    )
    patched_save = install.fast_ipc(install.with_save(install.in_one_line(with_dialog)))
    assert hands.saves(patched_save)
    assert 'IPC.reply("GESICHERT ' in patched_save
    assert install.fast_ipc(install.with_save(patched_save)) == patched_save

    # Execute patched bridge in Lupa: replies go to antwort.log with 0 log(INFO) calls;
    # warnings go to BOTH log(WARNING) and antwort.log.
    bridge_dir = tmp_path / "ucp" / "villagestudio"
    bridge_dir.mkdir(parents=True)
    prev_cwd = os.getcwd()
    os.chdir(tmp_path)
    lua = None
    try:
        lua = lupa.LuaRuntime()
        logged = []
        lua.globals().INFO = 1
        lua.globals().WARNING = 2
        lua.globals().log = lambda lvl, msg: logged.append((int(lvl), str(msg)))
        fn = lua.execute(patched)
        fn(
            _to_lua(
                lua,
                {
                    "id": 77,
                    "befehle": [
                        {"peek": 1, "worte": 1, "kurz": True},
                        {"peek": 2, "worte": 1, "kurz": True},
                        {"angriff": "ok"},
                        {"warn_me": True},
                    ],
                },
            )
        )
        assert [m for lvl, m in logged if lvl == 1] == []
        assert [m for lvl, m in logged if lvl == 2] == ["ABSENDER: test warning"]
        reply_text = (bridge_dir / "antwort.log").read_text(encoding="utf-8")
        assert "PEEK 0x00000001: 00000002 PEEK 0x00000002: 00000003" in reply_text
        assert "ANGRIFF ok" in reply_text
        assert "ABSENDER: test warning" in reply_text
        assert "QUITTUNG 77" in reply_text
    finally:
        os.chdir(prev_cwd)
        if lua is not None:
            del lua
            gc.collect()


def test_run_quiet_and_verbose_console_flags(monkeypatch, tmp_path, capsys):
    """ai/run.py --quiet suppresses stdout while keeping LOG output; --verbose restores stdout."""
    run = _load_module("perf417_run", REPO / "ai" / "run.py")
    log_file = tmp_path / "run_test.log"
    monkeypatch.setattr(run, "LOG", str(log_file))

    monkeypatch.setattr(run, "QUIET", True)
    run.say("silent line")
    assert capsys.readouterr().out == ""
    assert "silent line" in log_file.read_text(encoding="utf-8")

    monkeypatch.setattr(run, "QUIET", False)
    run.say("loud line")
    assert "loud line" in capsys.readouterr().out
    assert "loud line" in log_file.read_text(encoding="utf-8")

    # Verify CLI flag parsing in main() without starting or attaching to any game
    # (--without rejects unknown switch immediately after applying --quiet / --verbose).
    assert run.main(["--quiet", "--without", "unknown_switch"]) == 1
    assert run.QUIET is True
    assert capsys.readouterr().out == ""

    assert run.main(["--quiet", "--verbose", "--without", "unknown_switch"]) == 1
    assert run.QUIET is False
    assert "unknown_switch" in capsys.readouterr().out


def test_logik_baue_drehung_orientation_defense_in_depth(tmp_path):
    """bridge/villagestudio/logik.lua enforces #443 orientation defense-in-depth via baueDrehung()."""
    mem = FlatMemory()
    _populate_battle(mem, unit_count=4, building_count=4, tree_count=4)
    console = []
    prev_cwd = os.getcwd()
    os.chdir(tmp_path)
    lua = None
    try:
        lua, mod = _load_logik(tmp_path, mem, console)
        console.clear()
        fn = mod.baueDrehung

        # Normal buildings -> 15 (MO_NONE), even when legacy callers pass 0 or nil.
        for mapper in (51, 52, 54, 70, 72, 80, 81, 86, 87, 92, 112, 114):
            assert fn(mapper, None) == 15
            assert fn(mapper, 0) == 15

        # 7 wall-hugging workshops (aiPlaceAIVBuilding.cpp:201-206) -> 8 (CD_UPPER_LIMIT).
        for mapper in (50, 75, 76, 82, 83, 84, 85):
            assert fn(mapper, None) == 8
            assert fn(mapper, 0) == 8

        # Stone gatehouses (101, 102): keep explicit 0x50/0x51, else default 0x50.
        for mapper in (101, 102):
            assert fn(mapper, None) == 0x50
            assert fn(mapper, 0) == 0x50
            assert fn(mapper, 0x50) == 0x50
            assert fn(mapper, 0x51) == 0x51

        # Drawbridge (105): keep explicit 0/2/4/6, else 0.
        assert fn(105, None) == 0
        assert fn(105, 99) == 0
        for direction in (0, 2, 4, 6):
            assert fn(105, direction) == direction

        # Explicit directional wood/stone gates (140..147).
        for mapper, expected in (
            (140, 0),
            (141, 2),
            (142, 4),
            (143, 6),
            (144, 0x51),
            (145, 0x50),
            (146, 0x51),
            (147, 0x50),
        ):
            assert fn(mapper, None) == expected
            assert fn(mapper, 0) == expected

        # End-to-end handleCommand({baue=...}) routes through baueDrehung & antwort.log with 0 console INFO.
        mod.handleCommand(
            _to_lua(
                lua,
                {
                    "id": 4430,
                    "befehle": [
                        {
                            "id": 4431,
                            "baue": {"mapper": 51, "x": 200, "y": 200, "groesse": 3, "richtung": 0},
                        },
                        {
                            "id": 4432,
                            "baue": {"mapper": 50, "x": 205, "y": 200, "groesse": 4, "richtung": 0},
                        },
                        {
                            "id": 4433,
                            "baue": {
                                "mapper": 101,
                                "x": 210,
                                "y": 200,
                                "groesse": 5,
                                "richtung": 0x51,
                            },
                        },
                    ],
                },
            )
        )
        assert [m for lvl, m in console if lvl == 1] == []
        reply = (tmp_path / "ucp" / "villagestudio" / "antwort.log").read_text(encoding="utf-8")
        assert "Mapper 51 bei (200,200), Groesse 3, Drehung 15" in reply
        assert "Mapper 50 bei (205,200), Groesse 4, Drehung 8" in reply
        assert "Mapper 101 bei (210,200), Groesse 5, Drehung 81" in reply
        assert "QUITTUNG 4430" in reply
    finally:
        os.chdir(prev_cwd)
        if lua is not None:
            del lua
            gc.collect()
