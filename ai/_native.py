"""Stdlib-only ctypes bridge to the compiled Rust `samurai_core` native library.

Loads `samurai_core.dll` (matching Python's 64-bit / 32-bit / ARM64 ABI) from:
  1. `SAMURAI_CORE_DLL` environment variable (if set)
  2. `crates/samurai-core/target/<triple>/release/samurai_core.dll`
  3. `crates/samurai-core/target/release/samurai_core.dll`
  4. `<repo>/samurai_core.dll`
  5. `ai/_native_bin/<arch>/samurai_core.dll` or `ai/_native_bin/samurai_core.dll`

If the DLL is unavailable or disabled, report the reason once via samurai.native.
Set SAMURAI_REQUIRE_NATIVE=1 to reject fallback. See readiness() for diagnostics.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import logging
import math
import os
import struct
import sys
import sysconfig
import threading
from array import array
from collections.abc import KeysView, Mapping
from typing import Any

SIZE = 400
WIDE = 404
CELLS = WIDE * WIDE  # 163_216
ABI_VERSION = 5

MODE_SCENE_FOOT = 0
MODE_PLAIN = 1
MODE_TO_GO_FOOT = 2
MODE_SCENE_CLIMBS = 3
MODE_TO_GO_CLIMBS = 4

_LIB: ctypes.CDLL | None = None
_LIB_PATH: str | None = None
_LIB_SHA256: str | None = None
_LIB_ABI_VERSION: int | None = None
_LOAD_ERROR: str | None = None
_REJECTED: tuple[str, ...] = ()
_LOAD_TRIED = False
_LOAD_LOCK = threading.Lock()
_DISABLE_REPORTED = False
_LOG = logging.getLogger("samurai.native")
_PE_MACHINES = {"x86": 0x014C, "x64": 0x8664, "arm64": 0xAA64}


def _is_truthy_env(name: str) -> bool:
    val = os.environ.get(name, "")
    return bool(val) and val.strip().lower() in ("1", "true", "yes", "on")


def _is_disabled() -> bool:
    global _DISABLE_REPORTED
    if not _is_truthy_env("SAMURAI_DISABLE_NATIVE"):
        return False
    if not _DISABLE_REPORTED:
        with _LOAD_LOCK:
            if _DISABLE_REPORTED:
                return True
            _DISABLE_REPORTED = True
        if _is_required():
            _LOG.warning("SAMURAI_DISABLE_NATIVE=1 conflicts with SAMURAI_REQUIRE_NATIVE=1")
        else:
            _LOG.warning("Using pure Python by request (SAMURAI_DISABLE_NATIVE=1)")
    return True


def _is_required() -> bool:
    return _is_truthy_env("SAMURAI_REQUIRE_NATIVE")


def _arch_label() -> str:
    if sys.platform == "win32" and sysconfig.get_platform() == "win-arm64":
        return "arm64"
    return "x64" if struct.calcsize("P") == 8 else "x86"


def _check_pe_machine(path: str) -> None:
    """Compare the DLL's COFF machine with this Python process, even on 64-bit Windows."""
    with open(path, "rb") as fh:
        dos = fh.read(64)
        if len(dos) != 64 or dos[:2] != b"MZ":
            raise OSError("invalid DOS header")
        fh.seek(struct.unpack_from("<I", dos, 60)[0])
        pe = fh.read(6)
    if len(pe) != 6 or pe[:4] != b"PE\0\0":
        raise OSError("invalid PE header")
    machine = struct.unpack_from("<H", pe, 4)[0]
    arch = _arch_label()
    expected = _PE_MACHINES[arch]
    if machine != expected:
        name = next((k for k, v in _PE_MACHINES.items() if v == machine), "unknown")
        raise OSError(
            f"architecture mismatch (DLL {name} 0x{machine:04x}, Python {arch} 0x{expected:04x})"
        )


def _sha256_file(path: str | None) -> str | None:
    if not path or not os.path.isfile(path):
        return None
    try:
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def _candidate_paths() -> list[str]:
    paths: list[str] = []
    env_path = os.environ.get("SAMURAI_CORE_DLL")
    if env_path:
        paths.append(env_path)

    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.dirname(here)
    target_dir = os.path.join(repo, "crates", "samurai-core", "target")

    if sys.platform == "win32":
        arch = _arch_label()
        cpu = {"x64": "x86_64", "x86": "i686", "arm64": "aarch64"}[arch]
        triple = f"{cpu}-pc-windows-msvc"
        lib_name = "samurai_core.dll"
        paths.extend(
            [
                os.path.join(target_dir, triple, "release", lib_name),
                os.path.join(target_dir, "release", lib_name),
                os.path.join(repo, lib_name),
                os.path.join(here, "_native_bin", arch, lib_name),
                os.path.join(here, "_native_bin", lib_name),
            ]
        )
    else:
        ext = "dylib" if sys.platform == "darwin" else "so"
        lib_name = f"libsamurai_core.{ext}"
        paths.extend(
            [
                os.path.join(target_dir, "release", lib_name),
                os.path.join(repo, lib_name),
                os.path.join(here, "_native_bin", lib_name),
            ]
        )
    return paths


def _configure_signatures(lib: ctypes.CDLL) -> None:
    c_vp = ctypes.c_void_p
    c_sz = ctypes.c_size_t
    c_i32 = ctypes.c_int32
    c_i64 = ctypes.c_int64
    c_u32 = ctypes.c_uint32
    c_u8 = ctypes.c_uint8
    c_f64 = ctypes.c_double

    lib.samurai_core_version.argtypes = []
    lib.samurai_core_version.restype = c_u32

    lib.samurai_cover_see.argtypes = [c_vp, c_sz, c_vp, c_vp, c_sz]
    lib.samurai_cover_see.restype = c_i32

    lib.samurai_lines_sweep.argtypes = [
        c_vp,
        c_vp,
        c_vp,
        c_vp,
        c_vp,
        c_i32,
        c_i32,
        c_vp,
        c_sz,
    ]
    lib.samurai_lines_sweep.restype = c_i32

    lib.samurai_aim_add_tenths.argtypes = [c_vp, c_vp, c_sz, c_i32]
    lib.samurai_aim_add_tenths.restype = c_i32

    lib.samurai_cover_flood_and_grow.argtypes = [
        c_i32,  # mode
        c_u8,  # use_flood
        c_vp,  # link
        c_vp,  # over_link
        c_vp,  # logic
        c_vp,  # height
        c_vp,  # level
        c_vp,  # takes_tenths
        c_vp,  # fight_cells
        c_vp,  # fight_vals
        c_sz,  # n_fights
        c_vp,  # heat_cells
        c_vp,  # heat_vals
        c_sz,  # n_heat
        c_vp,  # drawn_ptrs
        c_vp,  # drawn_lens
        c_vp,  # drawn_tenths
        c_sz,  # n_drawn
        c_vp,  # falls
        c_vp,  # safe
        c_vp,  # start_cells
        c_vp,  # start_costs
        c_sz,  # n_starts
        c_u8,  # has_within
        c_i32,  # within_lx
        c_i32,  # within_ly
        c_i32,  # within_hx
        c_i32,  # within_hy
        c_vp,  # gates
        c_sz,  # n_gates
        c_vp,  # goal_cells
        c_vp,  # goal_groups
        c_sz,  # n_goal_entries
        c_f64,  # price
        c_f64,  # pace
        c_f64,  # share
        c_f64,  # men
        c_f64,  # spare
        c_i64,  # most
        c_f64,  # far
        c_vp,  # out_costs
        c_vp,  # out_before
        c_vp,  # out_done
        c_vp,  # out_order
        ctypes.POINTER(c_i32),  # out_order_len
        c_vp,  # out_topo
        ctypes.POINTER(c_i32),  # out_topo_len
    ]
    lib.samurai_cover_flood_and_grow.restype = c_i32

    lib.samurai_ways_reachable.argtypes = [
        c_vp,
        c_vp,
        c_vp,
        c_sz,
        c_u8,
        c_vp,
        c_sz,
        c_i32,
        c_vp,
        c_sz,
        c_vp,
    ]
    lib.samurai_ways_reachable.restype = c_i32

    lib.samurai_ring_flood.argtypes = [
        c_vp,
        c_vp,
        c_sz,
        c_vp,
        c_sz,
        c_i32,
        c_vp,
        c_vp,
        c_vp,
    ]
    lib.samurai_ring_flood.restype = c_i32

    lib.samurai_ring_path.argtypes = [
        c_vp,
        c_vp,
        c_sz,
        c_vp,
        c_sz,
        c_vp,
        c_sz,
        c_vp,
        c_sz,
    ]
    lib.samurai_ring_path.restype = c_i32

    lib.samurai_ring_loose.argtypes = [
        c_vp,
        c_vp,
        c_vp,
        c_vp,
        c_vp,
        c_vp,
        c_sz,
        c_vp,
    ]
    lib.samurai_ring_loose.restype = c_i32

    lib.samurai_breach_cheapest.argtypes = [
        c_vp,
        c_vp,
        c_i32,
        c_vp,
        c_sz,
        c_vp,
        c_sz,
        c_vp,
        c_sz,
        c_f64,
        c_vp,
        c_sz,
    ]
    lib.samurai_breach_cheapest.restype = c_i32

    lib.samurai_ways_spread_paths.argtypes = [
        c_vp,  # link
        c_vp,  # back_link
        c_vp,  # shut_cells
        c_sz,  # n_shut
        c_i32,  # start_cell
        c_vp,  # goal_cells
        c_vp,  # goal_most
        c_sz,  # n_goals
        c_i32,  # far
        c_vp,  # out_paths
        c_sz,  # out_cap
        c_vp,  # out_offsets
        c_vp,  # out_lens
    ]
    lib.samurai_ways_spread_paths.restype = c_i32

    lib.samurai_wave_run_const_sides.argtypes = [
        c_sz,  # n_shooters
        c_sz,  # w
        c_vp,  # rates
        c_f64,  # fewer
        c_f64,  # step_ticks
        c_f64,  # gold
        c_i32,  # least
        c_sz,  # n_offers
        c_sz,  # max_sides
        c_vp,  # nrs
        c_vp,  # worth
        c_vp,  # same
        c_vp,  # blows
        c_vp,  # n_sides
        c_vp,  # work_steps
        c_vp,  # way_lens
        c_vp,  # side_bands
        c_vp,  # side_has_fire
        c_sz,  # men
        c_f64,  # health
        c_u8,  # use_per_man
        c_f64,  # per_man
        c_vp,  # out_chosen
        c_vp,  # out_brings
        c_vp,  # out_lost
    ]
    lib.samurai_wave_run_const_sides.restype = c_i32

    lib.samurai_cover_tile_bands.argtypes = [
        c_vp,  # level
        c_u8,  # shows
        c_vp,  # link_nz
        c_vp,  # tile_cells
        c_sz,  # n_tiles
        c_sz,  # n_shooters
        c_vp,  # far_sq
        c_sz,  # w
        c_vp,  # all_rates
        c_f64,  # fewer
        c_vp,  # view_ptrs
        c_vp,  # view_lens
        c_sz,  # n_views
        c_vp,  # view_bbox_has
        c_vp,  # view_vx
        c_vp,  # view_vy
        c_vp,  # view_reach
        c_vp,  # view_sh_off
        c_vp,  # exact_sh_at
        c_vp,  # exact_sh_sx
        c_vp,  # exact_sh_sy
        c_sz,  # n_exact_sh
        c_vp,  # def_at
        c_vp,  # def_sx
        c_vp,  # def_sy
        c_vp,  # def_dx
        c_vp,  # def_dy
        c_vp,  # def_reach
        c_sz,  # n_def
        c_vp,  # out_active_ats
        c_vp,  # out_tile_bands
        c_sz,  # out_bands_cap
        c_vp,  # out_tile_has_fire
        c_vp,  # out_tile_fire_1
    ]
    lib.samurai_cover_tile_bands.restype = c_i32

    lib.samurai_core_decide_json.argtypes = [
        c_vp,  # in_ptr
        c_sz,  # in_len
        c_vp,  # out_ptr
        c_sz,  # out_cap
        ctypes.POINTER(c_sz),  # out_len
    ]
    lib.samurai_core_decide_json.restype = c_i32


def _ensure_loaded() -> ctypes.CDLL | None:
    global _LIB, _LIB_PATH, _LIB_SHA256, _LIB_ABI_VERSION, _LOAD_ERROR, _LOAD_TRIED, _REJECTED
    if _LOAD_TRIED:
        return _LIB
    with _LOAD_LOCK:
        if _LOAD_TRIED:
            return _LIB
        errors: list[str] = []
        _LIB = None
        _LIB_PATH = None
        _LIB_SHA256 = None
        _LIB_ABI_VERSION = None
        _LOAD_ERROR = None
        candidates = _candidate_paths()
        for path in candidates:
            if not path or not os.path.isfile(path):
                if path and path == os.environ.get("SAMURAI_CORE_DLL"):
                    errors.append(f"SAMURAI_CORE_DLL={path} does not exist")
                continue
            try:
                if sys.platform == "win32":
                    _check_pe_machine(path)
                lib = ctypes.CDLL(path)
                ver_fn = lib.samurai_core_version
                ver_fn.argtypes = []
                ver_fn.restype = ctypes.c_uint32
                got_abi = int(ver_fn())
                if got_abi != ABI_VERSION:
                    errors.append(f"{path}: ABI mismatch (got {got_abi}, expected {ABI_VERSION})")
                    continue
                _configure_signatures(lib)
                _LIB = lib
                _LIB_PATH = os.path.abspath(path)
                _LIB_SHA256 = _sha256_file(_LIB_PATH)
                _LIB_ABI_VERSION = got_abi
                _LOAD_ERROR = None
                break
            except (OSError, AttributeError, ValueError) as exc:
                errors.append(f"{path}: {type(exc).__name__}: {exc}")
                continue
        if _LIB is None:
            _LOAD_ERROR = (
                "; ".join(errors) if errors else f"no samurai_core library found in {candidates}"
            )
        _REJECTED = tuple(errors)
        _LOAD_TRIED = True
    # Logging handlers may themselves query readiness(). Keep them outside the load lock.
    if _LIB is None:
        action = "Native execution required" if _is_required() else "Falling back to pure Python"
        _LOG.warning("%s (%s Python). %s", action, _arch_label(), _LOAD_ERROR)
    elif errors:
        _LOG.warning("Skipped %s. Loaded %s", "; ".join(errors), _LIB_PATH)
    return _LIB


def readiness() -> dict[str, Any]:
    """Return structured native-library readiness and provenance metadata (never raises)."""
    disabled = _is_disabled()
    required = _is_required()
    candidates = _candidate_paths()
    lib = None if disabled else _ensure_loaded()
    dll_path = _LIB_PATH if lib is not None else None
    sha256 = (_LIB_SHA256 or _sha256_file(dll_path)) if dll_path else None
    abi_ver = _LIB_ABI_VERSION if lib is not None else None
    if lib is not None and abi_ver is None:
        try:
            abi_ver = int(lib.samurai_core_version())
        except Exception:
            abi_ver = None
    if disabled:
        err = (
            "SAMURAI_REQUIRE_NATIVE=1 conflicts with SAMURAI_DISABLE_NATIVE=1"
            if required
            else "disabled via SAMURAI_DISABLE_NATIVE=1"
        )
    elif lib is None:
        err = _LOAD_ERROR or "samurai_core native library unavailable"
    else:
        err = None
    ready = (not disabled) and (lib is not None) and (abi_ver == ABI_VERSION)
    return {
        "ready": ready,
        "enabled": ready,
        "required": required,
        "disabled": disabled,
        "arch": _arch_label(),
        "platform": sys.platform,
        "expected_abi_version": ABI_VERSION,
        "abi_version": abi_ver,
        "dll_path": dll_path,
        "sha256": sha256,
        "error": err,
        "rejected": [] if disabled else list(_REJECTED),
        "candidate_paths": candidates,
    }


provenance = readiness


def require_native() -> dict[str, Any]:
    """Assert native acceleration is active and ABI-compatible; raise RuntimeError otherwise."""
    info = readiness()
    if not info["ready"]:
        raise RuntimeError(
            "Native samurai_core library is required (SAMURAI_REQUIRE_NATIVE=1) but unavailable: "
            f"{info['error']} (arch={info['arch']}, expected_abi={info['expected_abi_version']})"
        )
    return info


def _enforce_required_if_set() -> None:
    if _is_required():
        require_native()


def enabled() -> bool:
    """Return True if the compiled Rust native library is loaded and not disabled by env.

    When `SAMURAI_REQUIRE_NATIVE=1` is set, fails closed with `RuntimeError` if native is
    disabled via `SAMURAI_DISABLE_NATIVE=1` or unavailable/ABI-incompatible.
    """
    if _is_required():
        require_native()
        return True
    if _is_disabled():
        return False
    return _ensure_loaded() is not None


def library_path() -> str | None:
    """Path to the loaded `samurai_core` shared library, or None if unavailable."""
    return _LIB_PATH if not _is_disabled() and _ensure_loaded() is not None else None


def raw_library() -> ctypes.CDLL | None:
    """Return the loaded ctypes.CDLL (enforcing `SAMURAI_REQUIRE_NATIVE=1` when set)."""
    if _is_required():
        require_native()
    if _is_disabled():
        return None
    return _ensure_loaded()


class CellOrder:
    """Zero-copy sequence wrapper around an `array('i')` of cell indices that supports `== list`."""

    __slots__ = ("_arr",)

    def __init__(self, arr: array) -> None:
        self._arr = arr

    def __len__(self) -> int:
        return len(self._arr)

    def __iter__(self):
        return iter(self._arr)

    def __reversed__(self):
        return reversed(self._arr)

    def __getitem__(self, idx):
        return self._arr[idx]

    def __contains__(self, item) -> bool:
        return item in self._arr

    def __bool__(self) -> bool:
        return bool(self._arr)

    def __eq__(self, other) -> bool:
        if isinstance(other, CellOrder):
            return self._arr == other._arr
        if isinstance(other, array):
            return self._arr == other
        if isinstance(other, list):
            return len(self._arr) == len(other) and self._arr.tolist() == other
        return NotImplemented

    def tolist(self) -> list[int]:
        return self._arr.tolist()

    def __repr__(self) -> str:
        return f"CellOrder(len={len(self._arr)})"


class _Scratch(threading.local):
    """Per-thread reusable scratch buffers (zero contention across concurrent seats)."""

    def __init__(self) -> None:
        self.sweep_out = array("i", bytes(4 * CELLS))
        self.order_out = array("i", bytes(4 * CELLS))
        self.topo_out = array("i", bytes(8 * CELLS))
        self.ring_cells = array("i", bytes(4 * CELLS))
        self.path_out = array("i", bytes(4 * CELLS))
        self.loose_link = bytearray(CELLS)
        self.tile_bands_out = bytearray(262144)
        self.decide_out = bytearray(16384)
        self.out_order_len = ctypes.c_int32(0)
        self.out_topo_len = ctypes.c_int32(0)
        self.out_decide_len = ctypes.c_size_t(0)


_SCRATCH = _Scratch()

# Lock-free GC-safe pool of warm large buffers (1.3 MB costs / 652 KB before & flood-map)
# using CPython atomic list ops so GC finalizers can never deadlock on a reentrant lock.
_POOL_MAX = 8
_POOL_8CELLS: list[bytearray] = []
_POOL_4CELLS: list[bytearray] = []


def _acquire_buf(pool: list[bytearray], size: int) -> bytearray:
    try:
        return pool.pop()
    except IndexError:
        return bytearray(size)


def _release_buf(pool: list[bytearray], buf: bytearray | None) -> None:
    if buf is not None and len(pool) < _POOL_MAX:
        pool.append(buf)


class _PyBuffer(ctypes.Structure):
    """Exact CPython `Py_buffer` layout (Python 3.11-3.14, 32-bit & 64-bit)."""

    _fields_ = [
        ("buf", ctypes.c_void_p),
        ("obj", ctypes.c_void_p),
        ("len", ctypes.c_ssize_t),
        ("itemsize", ctypes.c_ssize_t),
        ("readonly", ctypes.c_int),
        ("ndim", ctypes.c_int),
        ("format", ctypes.c_char_p),
        ("shape", ctypes.POINTER(ctypes.c_ssize_t)),
        ("strides", ctypes.POINTER(ctypes.c_ssize_t)),
        ("suboffsets", ctypes.POINTER(ctypes.c_ssize_t)),
        ("internal", ctypes.c_void_p),
    ]


_PyBUF_SIMPLE = 0
_PyBUF_WRITABLE = 1

# Private PYFUNCTYPE prototypes bound to this module's `_PyBuffer` class so shared
# `ctypes.pythonapi.PyObject_GetBuffer` / `PyBuffer_Release` argtypes are never mutated.
_PyObject_GetBuffer = ctypes.PYFUNCTYPE(
    ctypes.c_int, ctypes.py_object, ctypes.POINTER(_PyBuffer), ctypes.c_int
)(("PyObject_GetBuffer", ctypes.pythonapi))

_PyBuffer_Release = ctypes.PYFUNCTYPE(None, ctypes.POINTER(_PyBuffer))(
    ("PyBuffer_Release", ctypes.pythonapi)
)


class _PinSet:
    """Pins buffers via CPython's buffer protocol FIRST, then validates format/len/writability
    and rejects any mutable-output address aliasing before crossing FFI."""

    __slots__ = ("_pbs", "_views", "_keepalive", "_ro_ranges", "_rw_ranges")

    def __init__(self) -> None:
        self._pbs: list[_PyBuffer] = []
        self._views: list[memoryview] = []
        self._keepalive: list = []
        self._ro_ranges: list[tuple[int, int]] = []
        self._rw_ranges: list[tuple[int, int]] = []

    def pin_len(
        self,
        buf,
        fmt: str,
        itemsize: int,
        expected_len: int | None,
        *,
        writable: bool = False,
    ) -> tuple[int, int] | None:
        """Pin `buf` FIRST via `memoryview`, then validate and return `(raw_ptr, len)` or None."""
        try:
            mv = memoryview(buf)
        except (TypeError, ValueError):
            return None
        try:
            if (
                mv.ndim != 1
                or not mv.c_contiguous
                or mv.format != fmt
                or mv.itemsize != itemsize
                or (writable and mv.readonly)
            ):
                mv.release()
                return None
            length = len(mv)
            if expected_len is not None and length != expected_len:
                mv.release()
                return None
            nbytes = mv.nbytes
            if nbytes == 0:
                self._views.append(mv)
                return 0, 0
            pb = _PyBuffer()
            flags = _PyBUF_WRITABLE if writable else _PyBUF_SIMPLE
            try:
                rc = _PyObject_GetBuffer(mv, ctypes.byref(pb), flags)
            except (BufferError, TypeError, ValueError):
                mv.release()
                return None
            if rc != 0:
                mv.release()
                return None
            ptr = pb.buf
            if not ptr or pb.len != nbytes:
                _PyBuffer_Release(ctypes.byref(pb))
                mv.release()
                return None
            start, end = ptr, ptr + nbytes
            if writable:
                # Enforce Rust `&mut [T]` exclusivity: must not overlap ANY other buffer!
                for a, b in self._ro_ranges:
                    if start < b and a < end:
                        _PyBuffer_Release(ctypes.byref(pb))
                        mv.release()
                        return None
                for a, b in self._rw_ranges:
                    if start < b and a < end:
                        _PyBuffer_Release(ctypes.byref(pb))
                        mv.release()
                        return None
                self._rw_ranges.append((start, end))
            else:
                # Read-only input must not overlap ANY mutable output buffer!
                for a, b in self._rw_ranges:
                    if start < b and a < end:
                        _PyBuffer_Release(ctypes.byref(pb))
                        mv.release()
                        return None
                self._ro_ranges.append((start, end))
            self._pbs.append(pb)
            self._views.append(mv)
            return ptr, length
        except BaseException:
            mv.release()
            raise

    def pin(
        self,
        buf,
        fmt: str,
        itemsize: int,
        expected_len: int | None,
        *,
        writable: bool = False,
    ) -> int | None:
        pair = self.pin_len(buf, fmt, itemsize, expected_len, writable=writable)
        return None if pair is None else pair[0]

    def pin_falls(self, falls) -> int | None:
        """Pin `f64[CELLS]` `falls` (`array('d')`, `memoryview`, or `list`/`tuple` of len CELLS)."""
        if falls is None:
            return 0
        ptr = self.pin(falls, "d", 8, CELLS)
        if ptr is not None:
            return ptr
        if isinstance(falls, (list, tuple)):
            if len(falls) != CELLS:
                return None
            try:
                fa = array("d", falls)
            except (TypeError, ValueError):
                return None
            self.keep(fa)
            return self.pin(fa, "d", 8, CELLS)
        return None

    def keep(self, obj) -> None:
        self._keepalive.append(obj)

    def release(self) -> None:
        for pb in self._pbs:
            _PyBuffer_Release(ctypes.byref(pb))
        self._pbs.clear()
        for mv in self._views:
            mv.release()
        self._views.clear()
        self._keepalive.clear()
        self._ro_ranges.clear()
        self._rw_ranges.clear()


def _arr_i32(seq):
    if isinstance(seq, array) and seq.typecode == "i" and seq.itemsize == 4:
        return seq
    if (
        isinstance(seq, memoryview)
        and seq.ndim == 1
        and seq.c_contiguous
        and seq.format == "i"
        and seq.itemsize == 4
    ):
        return seq
    if isinstance(seq, _FloodMap):
        return seq._cells
    if isinstance(seq, _FloodKeysView):
        return seq._mapping._cells
    return array("i", seq)


# --- Lightweight zero-copy single-owner Python views for native buffers ---


class _PoolOwner:
    """Single owner of a pooled bytearray + typed memoryview; recycles once when all views die."""

    __slots__ = ("buf", "mv", "pool")

    def __init__(self, buf: bytearray, fmt: str, pool: list[bytearray] | None) -> None:
        self.buf = buf
        self.mv = memoryview(buf).cast(fmt)
        self.pool = pool

    def __del__(self) -> None:
        mv = getattr(self, "mv", None)
        buf = getattr(self, "buf", None)
        pool = getattr(self, "pool", None)
        self.mv = None
        self.buf = None
        self.pool = None
        if mv is not None:
            mv.release()
        if buf is not None and pool is not None:
            rel = _release_buf
            if rel is not None:
                rel(pool, buf)


class CostsView:
    """Zero-copy read-only pooled view over a flat `f64[CELLS]` cost array."""

    __slots__ = ("_owner", "_mv")

    def __init__(self, raw: bytearray, *, pool: list[bytearray] | None = _POOL_8CELLS) -> None:
        owner = _PoolOwner(raw, "d", pool)
        self._owner = owner
        self._mv = owner.mv

    @classmethod
    def _from_owner(cls, owner: _PoolOwner) -> CostsView:
        obj = cls.__new__(cls)
        obj._owner = owner
        obj._mv = owner.mv
        return obj

    def __getitem__(self, idx):
        if isinstance(idx, slice):
            return self._mv[idx].tolist()
        return self._mv[idx]

    def __len__(self) -> int:
        return len(self._mv)

    def __iter__(self):
        owner = self._owner
        mv = owner.mv
        yield from mv

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if isinstance(other, CostsView):
            return self._mv == other._mv
        if isinstance(other, list):
            return len(self._mv) == len(other) and self._mv.tolist() == other
        return NotImplemented

    def __copy__(self) -> CostsView:
        return CostsView._from_owner(self._owner)

    def __deepcopy__(self, memo: dict) -> CostsView:
        return CostsView(bytearray(self._owner.buf), pool=None)


class BeforeView:
    """Zero-copy read-only pooled view over a flat `i32[CELLS]` parent array (`< 0` -> `None`)."""

    __slots__ = ("_owner", "_mv")

    def __init__(self, raw: bytearray, *, pool: list[bytearray] | None = _POOL_4CELLS) -> None:
        owner = _PoolOwner(raw, "i", pool)
        self._owner = owner
        self._mv = owner.mv

    @classmethod
    def _from_owner(cls, owner: _PoolOwner) -> BeforeView:
        obj = cls.__new__(cls)
        obj._owner = owner
        obj._mv = owner.mv
        return obj

    def __getitem__(self, idx):
        if isinstance(idx, slice):
            return [None if x < 0 else x for x in self._mv[idx]]
        v = self._mv[idx]
        return None if v < 0 else v

    def __len__(self) -> int:
        return len(self._mv)

    def __iter__(self):
        owner = self._owner
        for x in owner.mv:
            yield None if x < 0 else x

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if isinstance(other, BeforeView):
            return self._mv == other._mv
        if isinstance(other, list):
            return len(self._mv) == len(other) and [None if x < 0 else x for x in self._mv] == other
        return NotImplemented

    def __copy__(self) -> BeforeView:
        return BeforeView._from_owner(self._owner)

    def __deepcopy__(self, memo: dict) -> BeforeView:
        return BeforeView(bytearray(self._owner.buf), pool=None)


class _FloodKeysView(KeysView):
    """Fast KeysView over `_FloodMap` with O(min(|A|, |B|)) set intersections."""

    __slots__ = ()

    def __contains__(self, key: object) -> bool:
        return key in self._mapping

    def __and__(self, other):
        if isinstance(other, (set, frozenset, _FloodKeysView)) and len(other) < len(self._mapping):
            m = self._mapping
            return {k for k in other if k in m}
        return super().__and__(other)

    def __rand__(self, other):
        return self.__and__(other)

    def isdisjoint(self, other) -> bool:
        if isinstance(other, (set, frozenset, _FloodKeysView, list, tuple)) and len(other) < len(
            self._mapping
        ):
            m = self._mapping
            return all(k not in m for k in other)
        return super().isdisjoint(other)


class _FloodMap(Mapping):
    """Zero-copy read-only Mapping returned by `ring.flood()` when native acceleration is enabled.

    Preserves exact BFS insertion order (`_cells`) and O(1) lookup (`_dist_p1[c] - 1`).
    """

    __slots__ = ("_cells", "_owner", "_dist_p1")

    def __init__(
        self,
        cells: array,
        raw: bytearray,
        *,
        pool: list[bytearray] | None = _POOL_4CELLS,
    ) -> None:
        owner = _PoolOwner(raw, "i", pool)
        self._cells = cells
        self._owner = owner
        self._dist_p1 = owner.mv

    @classmethod
    def _from_owner(cls, cells: array, owner: _PoolOwner) -> _FloodMap:
        obj = cls.__new__(cls)
        obj._cells = cells
        obj._owner = owner
        obj._dist_p1 = owner.mv
        return obj

    def __getitem__(self, key: int) -> int:
        if isinstance(key, int) and 0 <= key < CELLS:
            d = self._dist_p1[key]
            if d > 0:
                return d - 1
        raise KeyError(key)

    def __contains__(self, key: object) -> bool:
        return isinstance(key, int) and 0 <= key < CELLS and self._dist_p1[key] > 0

    def get(self, key: int, default=None):
        if isinstance(key, int) and 0 <= key < CELLS:
            d = self._dist_p1[key]
            if d > 0:
                return d - 1
        return default

    def __iter__(self):
        return iter(self._cells)

    def __reversed__(self):
        return reversed(self._cells)

    def __len__(self) -> int:
        return len(self._cells)

    def keys(self):
        return _FloodKeysView(self)

    def copy(self) -> dict[int, int]:
        dp1 = self._dist_p1
        return {c: dp1[c] - 1 for c in self._cells}

    def __or__(self, other: object):
        if isinstance(other, Mapping):
            out = self.copy()
            out.update(other)
            return out
        return NotImplemented

    def __ror__(self, other: object):
        if isinstance(other, Mapping):
            out = dict(other)
            dp1 = self._dist_p1
            for c in self._cells:
                out[c] = dp1[c] - 1
            return out
        return NotImplemented

    def __copy__(self) -> _FloodMap:
        return _FloodMap._from_owner(self._cells[:], self._owner)

    def __deepcopy__(self, memo: dict) -> _FloodMap:
        return _FloodMap(self._cells[:], bytearray(self._owner.buf), pool=None)

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if isinstance(other, _FloodMap):
            return len(self._cells) == len(other._cells) and self._owner.buf == other._owner.buf
        if isinstance(other, Mapping):
            if len(self._cells) != len(other):
                return False
            dp1 = self._dist_p1
            get = other.get
            for c in self._cells:
                if get(c, -1) != dp1[c] - 1:
                    return False
            return True
        return NotImplemented


# --- High-level wrappers ---


def cover_see(level_buf: bytearray, eyes) -> bool:
    """In-place equivalent of `cover.Scene._see(eyes)`."""
    lib = raw_library()
    if lib is None:
        return False
    pins = _PinSet()
    try:
        lvl_ptr = pins.pin(level_buf, "B", 1, CELLS, writable=True)
        if lvl_ptr is None:
            return False
        if not eyes:
            return True
        xs = array("i")
        ys = array("i")
        ax, ay = xs.append, ys.append
        for x, y in eyes:
            ax(x)
            ay(y)
        n = len(xs)
        if n == 0:
            return True
        xs_ptr = pins.pin(xs, "i", 4, n)
        ys_ptr = pins.pin(ys, "i", 4, n)
        if xs_ptr is None or ys_ptr is None:
            return False
        rc = lib.samurai_cover_see(lvl_ptr, CELLS, xs_ptr, ys_ptr, n)
        return rc == 0
    finally:
        pins.release()


def lines_sweep(
    top: array,
    feet: array,
    link: bytearray,
    number: array,
    logic: array,
    cell: int,
    reach: int,
) -> array | None:
    """Exact equivalent of `cover.Lines._sweep()`, returning an `array('i')` of visible cells."""
    lib = raw_library()
    if lib is None:
        return None
    s = _SCRATCH
    pins = _PinSet()
    try:
        top_ptr = pins.pin(top, "i", 4, CELLS)
        feet_ptr = pins.pin(feet, "i", 4, CELLS)
        link_ptr = pins.pin(link, "B", 1, CELLS)
        num_ptr = pins.pin(number, "H", 2, CELLS)
        logic_ptr = pins.pin(logic, "I", 4, CELLS)
        out_ptr = pins.pin(s.sweep_out, "i", 4, CELLS, writable=True)
        if (
            top_ptr is None
            or feet_ptr is None
            or link_ptr is None
            or num_ptr is None
            or logic_ptr is None
            or out_ptr is None
        ):
            return None
        n = lib.samurai_lines_sweep(
            top_ptr,
            feet_ptr,
            link_ptr,
            num_ptr,
            logic_ptr,
            int(cell),
            int(reach),
            out_ptr,
            CELLS,
        )
    finally:
        pins.release()
    if n < 0:
        return None
    return s.sweep_out[:n]


def aim_add_tenths(takes_tenths: array, cells: array, delta: int) -> bool:
    """Fast native accumulation into `Aim._takes_tenths`."""
    lib = raw_library()
    if lib is None:
        return False
    pins = _PinSet()
    try:
        tt_ptr = pins.pin(takes_tenths, "i", 4, CELLS, writable=True)
        if tt_ptr is None:
            return False
        cs_pair = pins.pin_len(cells, "i", 4, None)
        if cs_pair is None:
            return False
        cs_ptr, n_cells = cs_pair
        rc = lib.samurai_aim_add_tenths(tt_ptr, cs_ptr, n_cells, int(delta))
        return rc == 0
    finally:
        pins.release()


def _pack_goals(goals) -> tuple[array, array]:
    g_cells = array("i")
    g_groups = array("i")
    if goals:
        append_c = g_cells.append
        append_g = g_groups.append
        for gid, tiles in enumerate(goals):
            for x, y in tiles:
                append_c((y + 2) * WIDE + x + 2)
                append_g(gid)
    return g_cells, g_groups


def _run_flood_and_grow(
    *,
    mode: int,
    use_flood: bool,
    link: bytearray,
    over_link=None,
    logic=None,
    height=None,
    level=None,
    takes_tenths=None,
    fights=None,
    heat=None,
    drawn_shooters=None,
    falls=None,
    safe=None,
    start_cells: array,
    start_costs: array,
    within=None,
    gates=None,
    goals=(),
    price: float = 0.0,
    pace: float = 16.0,
    share: float = 0.0,
    men: float = 1.0,
    spare: float = 0.0,
    most: float = math.inf,
    far: float = math.inf,
):
    lib = raw_library()
    if lib is None:
        return None
    if mode not in (
        MODE_SCENE_FOOT,
        MODE_PLAIN,
        MODE_TO_GO_FOOT,
        MODE_SCENE_CLIMBS,
        MODE_TO_GO_CLIMBS,
    ):
        return None
    if math.isnan(most) or math.isnan(far):
        return None
    if math.isinf(most):
        most_i64 = -1 if most > 0 else 0
    else:
        most_i64 = max(0, min(math.ceil(most), CELLS + 1))
    if most_i64 >= 0:
        use_flood = False

    s = _SCRATCH
    pins = _PinSet()
    costs_raw: bytearray | None = None
    before_raw: bytearray | None = None
    rc = -1
    try:
        link_ptr = pins.pin(link, "B", 1, CELLS)
        if link_ptr is None:
            return None

        over_ptr = 0
        if over_link is not None:
            over_ptr = pins.pin(over_link, "B", 1, CELLS)
            if over_ptr is None:
                return None

        logic_ptr = 0
        if logic is not None:
            logic_ptr = pins.pin(logic, "I", 4, CELLS)
            if logic_ptr is None:
                return None

        height_ptr = 0
        if height is not None:
            height_ptr = pins.pin(height, "B", 1, CELLS)
            if height_ptr is None:
                return None

        level_ptr = 0
        if level is not None:
            level_ptr = pins.pin(level, "B", 1, CELLS)
            if level_ptr is None:
                return None

        takes_ptr = 0
        if takes_tenths is not None:
            takes_ptr = pins.pin(takes_tenths, "i", 4, CELLS)
            if takes_ptr is None:
                return None

        if fights:
            fc = array("i", fights.keys())
            fv = array("d", fights.values())
            n_fights = len(fc)
            pins.keep(fc)
            pins.keep(fv)
            fc_ptr = pins.pin(fc, "i", 4, n_fights)
            fv_ptr = pins.pin(fv, "d", 8, n_fights)
            if fc_ptr is None or fv_ptr is None:
                return None
        else:
            fc_ptr = fv_ptr = n_fights = 0

        if heat:
            hc = array("i", heat.keys())
            hv = array("d", heat.values())
            n_heat = len(hc)
            pins.keep(hc)
            pins.keep(hv)
            hc_ptr = pins.pin(hc, "i", 4, n_heat)
            hv_ptr = pins.pin(hv, "d", 8, n_heat)
            if hc_ptr is None or hv_ptr is None:
                return None
        else:
            hc_ptr = hv_ptr = n_heat = 0

        if drawn_shooters:
            n_drawn = len(drawn_shooters)
            d_ptrs = (ctypes.c_void_p * n_drawn)()
            d_lens = (ctypes.c_size_t * n_drawn)()
            d_tvals = (ctypes.c_int32 * n_drawn)()
            for idx, (cells_arr, t10) in enumerate(drawn_shooters):
                c_pair = pins.pin_len(cells_arr, "i", 4, None)
                if c_pair is None:
                    return None
                d_ptrs[idx] = c_pair[0]
                d_lens[idx] = c_pair[1]
                d_tvals[idx] = int(t10)
            dp_ptr = ctypes.addressof(d_ptrs)
            dl_ptr = ctypes.addressof(d_lens)
            dt_ptr = ctypes.addressof(d_tvals)
            pins.keep(d_ptrs)
            pins.keep(d_lens)
            pins.keep(d_tvals)
        else:
            dp_ptr = dl_ptr = dt_ptr = n_drawn = 0

        falls_ptr = pins.pin_falls(falls)
        if falls_ptr is None:
            return None

        safe_ptr = 0
        if safe is not None:
            safe_ptr = pins.pin(safe, "B", 1, CELLS)
            if safe_ptr is None:
                return None

        sc_pair = pins.pin_len(start_cells, "i", 4, None)
        sv_pair = pins.pin_len(start_costs, "d", 8, None)
        if sc_pair is None or sv_pair is None or sc_pair[1] != sv_pair[1]:
            return None
        sc_ptr, n_starts = sc_pair
        sv_ptr = sv_pair[0]

        if within is not None:
            mid, rad = within
            has_within = 1
            wlx, wly = int(mid[0] - rad), int(mid[1] - rad)
            whx, why = int(mid[0] + rad), int(mid[1] + rad)
        else:
            has_within = wlx = wly = whx = why = 0

        if gates:
            ga = _arr_i32(gates)
            pins.keep(ga)
            g_pair = pins.pin_len(ga, "i", 4, None)
            if g_pair is None:
                return None
            gates_ptr, n_gates = g_pair
        else:
            gates_ptr = n_gates = 0

        if goals:
            gc, gg = _pack_goals(goals)
            n_goals = len(gc)
            pins.keep(gc)
            pins.keep(gg)
            gc_ptr = pins.pin(gc, "i", 4, n_goals)
            gg_ptr = pins.pin(gg, "i", 4, n_goals)
            if gc_ptr is None or gg_ptr is None:
                return None
        else:
            gc_ptr = gg_ptr = n_goals = 0

        # Acquire warm pooled large buffers (avoids VirtualAlloc + soft page faults on Windows).
        costs_raw = _acquire_buf(_POOL_8CELLS, 8 * CELLS)
        before_raw = _acquire_buf(_POOL_4CELLS, 4 * CELLS)
        done = bytearray(CELLS)
        c_ptr = pins.pin(costs_raw, "B", 1, 8 * CELLS, writable=True)
        b_ptr = pins.pin(before_raw, "B", 1, 4 * CELLS, writable=True)
        d_ptr = pins.pin(done, "B", 1, CELLS, writable=True)
        ord_ptr = pins.pin(s.order_out, "i", 4, CELLS, writable=True)
        topo_ptr = pins.pin(s.topo_out, "i", 4, 2 * CELLS, writable=True)
        if c_ptr is None or b_ptr is None or d_ptr is None or ord_ptr is None or topo_ptr is None:
            return None

        rc = lib.samurai_cover_flood_and_grow(
            mode,
            1 if use_flood else 0,
            link_ptr,
            over_ptr,
            logic_ptr,
            height_ptr,
            level_ptr,
            takes_ptr,
            fc_ptr,
            fv_ptr,
            n_fights,
            hc_ptr,
            hv_ptr,
            n_heat,
            dp_ptr,
            dl_ptr,
            dt_ptr,
            n_drawn,
            falls_ptr,
            safe_ptr,
            sc_ptr,
            sv_ptr,
            n_starts,
            has_within,
            wlx,
            wly,
            whx,
            why,
            gates_ptr,
            n_gates,
            gc_ptr,
            gg_ptr,
            n_goals,
            float(price),
            float(pace),
            float(share),
            float(men),
            float(spare),
            most_i64,
            float(far),
            c_ptr,
            b_ptr,
            d_ptr,
            ord_ptr,
            ctypes.byref(s.out_order_len),
            topo_ptr,
            ctypes.byref(s.out_topo_len),
        )
    finally:
        pins.release()
        if rc != 0:
            _release_buf(_POOL_8CELLS, costs_raw)
            _release_buf(_POOL_4CELLS, before_raw)

    if rc != 0 or costs_raw is None or before_raw is None:
        return None

    costs_view = CostsView(costs_raw)
    before_view = BeforeView(before_raw)
    order_len = s.out_order_len.value
    topo_len = s.out_topo_len.value
    if order_len < 0:
        order = None
        topo = CellOrder(s.topo_out[:topo_len])
    else:
        order = CellOrder(s.order_out[:order_len])
        topo = order
    return costs_view, before_view, done, order, topo


def cover_scene_tree(
    link: bytearray,
    level: bytearray,
    takes_tenths: array,
    fights: dict,
    heat: dict,
    drawn_shooters: list | None,
    start_cell: int,
    price: float,
    goals,
    most: float,
    within,
    gates,
    share: float,
    men: float,
    spare: float,
    climbs: bool,
    use_flood: bool,
    over_link=None,
    logic=None,
    height=None,
):
    return _run_flood_and_grow(
        mode=MODE_SCENE_CLIMBS if climbs else MODE_SCENE_FOOT,
        use_flood=use_flood,
        link=link,
        over_link=over_link,
        logic=logic,
        height=height,
        level=level,
        takes_tenths=takes_tenths,
        fights=fights,
        heat=heat,
        drawn_shooters=drawn_shooters,
        start_cells=array("i", (start_cell,)),
        start_costs=array("d", (0.0,)),
        within=within,
        gates=gates,
        goals=goals,
        price=price,
        pace=16.0,
        share=share,
        men=men,
        spare=spare,
        most=most,
        far=math.inf,
    )


def cover_to_go(
    link: bytearray,
    goal_cell: int,
    gates,
    climbs: bool,
    over_link=None,
    logic=None,
    height=None,
    far: float = math.inf,
):
    return _run_flood_and_grow(
        mode=MODE_TO_GO_CLIMBS if climbs else MODE_TO_GO_FOOT,
        use_flood=False,
        link=link,
        over_link=over_link,
        logic=logic,
        height=height,
        start_cells=array("i", (goal_cell,)),
        start_costs=array("d", (0.0,)),
        gates=gates,
        far=far,
    )


def cover_plain_tree(
    link: bytearray,
    falls,
    safe: bytearray,
    start_cell: int,
    price: float,
    pace: float,
    goals,
    within,
    gates,
    spare: float,
):
    return _run_flood_and_grow(
        mode=MODE_PLAIN,
        use_flood=True,
        link=link,
        falls=falls,
        safe=safe,
        start_cells=array("i", (start_cell,)),
        start_costs=array("d", (0.0,)),
        within=within,
        gates=gates,
        goals=goals,
        price=price,
        pace=pace,
        spare=spare,
    )


def cover_plain_branches(
    link: bytearray,
    falls,
    starts: dict,
    price: float,
    pace: float,
    goals,
    within,
    gates,
    spare: float,
):
    return _run_flood_and_grow(
        mode=MODE_PLAIN,
        use_flood=False,
        link=link,
        falls=falls,
        start_cells=array("i", starts.keys()),
        start_costs=array("d", starts.values()),
        within=within,
        gates=gates,
        goals=goals,
        price=price,
        pace=pace,
        spare=spare,
    )


def ways_reachable(
    link: bytearray,
    barred: dict | None,
    start_cell: int,
    goal_cells: list[int] | array,
    has_fire: bool = False,
    shut=(),
) -> bytearray | None:
    """Exact equivalent of `ways.Ways.reachable()` (including burning-bottleneck 2-pass)."""
    lib = raw_library()
    if lib is None:
        return None
    pins = _PinSet()
    try:
        link_ptr = pins.pin(link, "B", 1, CELLS)
        if link_ptr is None:
            return None
        gc = _arr_i32(goal_cells)
        pins.keep(gc)
        gc_pair = pins.pin_len(gc, "i", 4, None)
        if gc_pair is None:
            return None
        gc_ptr, n_goals = gc_pair
        if n_goals == 0:
            return bytearray()
        out = bytearray(n_goals)
        out_ptr = pins.pin(out, "B", 1, n_goals, writable=True)
        if out_ptr is None:
            return None

        if barred:
            bc = array("i", barred.keys())
            bm = bytearray(barred.values())
            n_barred = len(bc)
            pins.keep(bc)
            pins.keep(bm)
            bc_ptr = pins.pin(bc, "i", 4, n_barred)
            bm_ptr = pins.pin(bm, "B", 1, n_barred)
            if bc_ptr is None or bm_ptr is None:
                return None
        else:
            bc_ptr = bm_ptr = n_barred = 0

        if has_fire and shut:
            sh = _arr_i32(shut)
            pins.keep(sh)
            sh_pair = pins.pin_len(sh, "i", 4, None)
            if sh_pair is None:
                return None
            sh_ptr, n_shut = sh_pair
        else:
            sh_ptr = n_shut = 0

        rc = lib.samurai_ways_reachable(
            link_ptr,
            bc_ptr,
            bm_ptr,
            n_barred,
            1 if has_fire else 0,
            sh_ptr,
            n_shut,
            int(start_cell),
            gc_ptr,
            n_goals,
            out_ptr,
        )
    finally:
        pins.release()
    if rc != 0:
        return None
    return out


def ring_flood(link: bytearray, starts, shut=(), most: int = CELLS):
    """Exact equivalent of `ring.flood(walk(m), starts, shut, most)`."""
    lib = raw_library()
    if lib is None:
        return None
    if isinstance(most, float):
        if math.isnan(most):
            return None
        most_i32 = (
            (CELLS if most > 0 else -1) if math.isinf(most) else max(-1, min(int(most), CELLS))
        )
    else:
        most_i32 = max(-1, min(int(most), CELLS))

    s = _SCRATCH
    pins = _PinSet()
    dist_raw: bytearray | None = None
    k = -1
    try:
        link_ptr = pins.pin(link, "B", 1, CELLS)
        if link_ptr is None:
            return None
        st = _arr_i32(starts)
        pins.keep(st)
        st_pair = pins.pin_len(st, "i", 4, None)
        if st_pair is None:
            return None
        st_ptr, n_starts = st_pair
        if n_starts == 0:
            return {}
        rc_ptr = pins.pin(s.ring_cells, "i", 4, CELLS, writable=True)
        if rc_ptr is None:
            return None

        if shut:
            sh = _arr_i32(shut)
            pins.keep(sh)
            sh_pair = pins.pin_len(sh, "i", 4, None)
            if sh_pair is None:
                return None
            sh_ptr, n_shut = sh_pair
        else:
            sh_ptr = n_shut = 0

        dist_raw = _acquire_buf(_POOL_4CELLS, 4 * CELLS)
        dp1_ptr = pins.pin(dist_raw, "B", 1, 4 * CELLS, writable=True)
        if dp1_ptr is None:
            return None

        k = lib.samurai_ring_flood(
            link_ptr,
            st_ptr,
            n_starts,
            sh_ptr,
            n_shut,
            most_i32,
            rc_ptr,
            0,
            dp1_ptr,
        )
    finally:
        pins.release()
        if k < 0:
            _release_buf(_POOL_4CELLS, dist_raw)

    if k < 0 or dist_raw is None:
        return None
    if k <= 256:
        cells = s.ring_cells
        dp1 = memoryview(dist_raw).cast("i")
        out = {cells[i]: dp1[cells[i]] - 1 for i in range(k)}
        dp1.release()
        _release_buf(_POOL_4CELLS, dist_raw)
        return out
    return _FloodMap(s.ring_cells[:k], dist_raw)


def ring_path(link: bytearray, starts, goals, shut=()) -> tuple[bool, list[int] | None]:
    """Exact equivalent of `ring.path(walk(m), starts, goals, shut)`.

    Returns `(True, path_or_None)` if handled natively, or `(False, None)` to trigger fallback.
    """
    lib = raw_library()
    if lib is None:
        return False, None
    s = _SCRATCH
    pins = _PinSet()
    try:
        link_ptr = pins.pin(link, "B", 1, CELLS)
        if link_ptr is None:
            return False, None
        st = _arr_i32(starts)
        gl = _arr_i32(goals)
        pins.keep(st)
        pins.keep(gl)
        st_pair = pins.pin_len(st, "i", 4, None)
        gl_pair = pins.pin_len(gl, "i", 4, None)
        if st_pair is None or gl_pair is None:
            return False, None
        st_ptr, n_starts = st_pair
        gl_ptr, n_goals = gl_pair
        if n_starts == 0 or n_goals == 0:
            return True, None
        op_ptr = pins.pin(s.path_out, "i", 4, CELLS, writable=True)
        if op_ptr is None:
            return False, None

        if shut:
            sh = _arr_i32(shut)
            pins.keep(sh)
            sh_pair = pins.pin_len(sh, "i", 4, None)
            if sh_pair is None:
                return False, None
            sh_ptr, n_shut = sh_pair
        else:
            sh_ptr = n_shut = 0

        k = lib.samurai_ring_path(
            link_ptr,
            st_ptr,
            n_starts,
            gl_ptr,
            n_goals,
            sh_ptr,
            n_shut,
            op_ptr,
            CELLS,
        )
    finally:
        pins.release()
    if k < 0:
        return False, None
    if k == 0:
        return True, None
    return True, s.path_out[:k].tolist()


def ring_loose(
    link: bytearray,
    logic: array,
    height: bytearray,
    kind: bytearray,
    passage: dict,
) -> bytearray | None:
    """Exact equivalent of `ring.loose(m)` returning the resulting `link` bytearray."""
    lib = raw_library()
    if lib is None:
        return None
    s = _SCRATCH
    pins = _PinSet()
    try:
        link_ptr = pins.pin(link, "B", 1, CELLS)
        logic_ptr = pins.pin(logic, "I", 4, CELLS)
        height_ptr = pins.pin(height, "B", 1, CELLS)
        kind_ptr = pins.pin(kind, "B", 1, CELLS)
        out_ptr = pins.pin(s.loose_link, "B", 1, CELLS, writable=True)
        if (
            link_ptr is None
            or logic_ptr is None
            or height_ptr is None
            or kind_ptr is None
            or out_ptr is None
        ):
            return None

        if passage:
            pc = array("i", passage.keys())
            pb = bytearray(passage.values())
            n_pass = len(pc)
            pins.keep(pc)
            pins.keep(pb)
            pc_ptr = pins.pin(pc, "i", 4, n_pass)
            pb_ptr = pins.pin(pb, "B", 1, n_pass)
            if pc_ptr is None or pb_ptr is None:
                return None
        else:
            pc_ptr = pb_ptr = n_pass = 0

        late_cnt = lib.samurai_ring_loose(
            link_ptr,
            logic_ptr,
            height_ptr,
            kind_ptr,
            pc_ptr,
            pb_ptr,
            n_pass,
            out_ptr,
        )
    finally:
        pins.release()
    if late_cnt < 0:
        return None
    if late_cnt == 0:
        return link
    return s.loose_link[:]


def breach_cheapest(
    link: bytearray,
    falls,
    start: int,
    wet,
    gates,
    doors,
    price: float,
) -> tuple[bool, list[int]]:
    """Exact equivalent of `breach.Breach._cheapest()` returning `(handled, cell_path)`."""
    lib = raw_library()
    if lib is None:
        return False, []
    s = _SCRATCH
    pins = _PinSet()
    try:
        link_ptr = pins.pin(link, "B", 1, CELLS)
        falls_ptr = pins.pin_falls(falls)
        op_ptr = pins.pin(s.path_out, "i", 4, CELLS, writable=True)
        if link_ptr is None or falls_ptr is None or op_ptr is None:
            return False, []

        if wet:
            wa = _arr_i32(wet)
            pins.keep(wa)
            w_pair = pins.pin_len(wa, "i", 4, None)
            if w_pair is None:
                return False, []
            w_ptr, n_wet = w_pair
        else:
            w_ptr = n_wet = 0

        if gates:
            ga = _arr_i32(gates)
            pins.keep(ga)
            g_pair = pins.pin_len(ga, "i", 4, None)
            if g_pair is None:
                return False, []
            g_ptr, n_gates = g_pair
        else:
            g_ptr = n_gates = 0

        da = _arr_i32(doors)
        pins.keep(da)
        d_pair = pins.pin_len(da, "i", 4, None)
        if d_pair is None:
            return False, []
        d_ptr, n_doors = d_pair
        if n_doors == 0:
            return True, []

        k = lib.samurai_breach_cheapest(
            link_ptr,
            falls_ptr,
            int(start),
            w_ptr,
            n_wet,
            g_ptr,
            n_gates,
            d_ptr,
            n_doors,
            float(price),
            op_ptr,
            CELLS,
        )
    finally:
        pins.release()
    if k < 0:
        return False, []
    if k == 0:
        return True, []
    return True, s.path_out[:k].tolist()


def ways_spread_paths(
    link: bytearray,
    start_cell: int,
    goals,
    shut=(),
    most: dict[int, int] | None = None,
    far: int = 800,
    back: bytearray | None = None,
) -> dict[int, list[int] | None] | None:
    """Exact equivalent of `ways.Ways._spread(a, goals, shut, link, most, far, back)[1]`."""
    lib = raw_library()
    if lib is None:
        return None
    goal_list = list(goals)
    n_goals = len(goal_list)
    if n_goals == 0:
        return {}
    s = _SCRATCH
    pins = _PinSet()
    try:
        link_ptr = pins.pin(link, "B", 1, CELLS)
        if link_ptr is None:
            return None
        if back is not None:
            bl_ptr = pins.pin(back, "B", 1, CELLS)
            if bl_ptr is None:
                return None
        else:
            bl_ptr = 0
        if shut:
            sh = _arr_i32(shut)
            pins.keep(sh)
            sh_pair = pins.pin_len(sh, "i", 4, None)
            if sh_pair is None:
                return None
            sh_ptr, n_shut = sh_pair
        else:
            sh_ptr = n_shut = 0
        gc = _arr_i32(goal_list)
        pins.keep(gc)
        gc_ptr = pins.pin(gc, "i", 4, n_goals)
        if gc_ptr is None:
            return None
        if most is not None:
            gm = array("i", (int(most[g]) for g in goal_list))
            pins.keep(gm)
            gm_ptr = pins.pin(gm, "i", 4, n_goals)
            if gm_ptr is None:
                return None
        else:
            gm_ptr = 0
        out_offsets = array("i", bytes(4 * n_goals))
        out_lens = array("i", bytes(4 * n_goals))
        oo_ptr = pins.pin(out_offsets, "i", 4, n_goals, writable=True)
        ol_ptr = pins.pin(out_lens, "i", 4, n_goals, writable=True)
        op_ptr = pins.pin(s.path_out, "i", 4, CELLS, writable=True)
        if oo_ptr is None or ol_ptr is None or op_ptr is None:
            return None
        rc = lib.samurai_ways_spread_paths(
            link_ptr,
            bl_ptr,
            sh_ptr,
            n_shut,
            int(start_cell),
            gc_ptr,
            gm_ptr,
            n_goals,
            int(far),
            op_ptr,
            CELLS,
            oo_ptr,
            ol_ptr,
        )
    finally:
        pins.release()
    if rc < 0:
        return None
    out: dict[int, list[int] | None] = {}
    path_buf = s.path_out
    for i, g in enumerate(goal_list):
        ln = out_lens[i]
        if ln == -2:
            continue
        if ln == -1:
            out[g] = None
        else:
            off = out_offsets[i]
            out[g] = path_buf[off : off + ln].tolist()
    return out


def wave_run_const_sides(
    n_shooters: int,
    w: int,
    rates: array,
    fewer: float,
    step_ticks: float,
    gold: float,
    least: int,
    n_offers: int,
    max_sides: int,
    nrs: array,
    worth: array,
    same: array,
    blows: array,
    n_sides: array,
    work_steps: array,
    way_lens: array,
    side_bands: bytearray,
    side_has_fire: bytearray,
    men: int,
    health: float,
    per_man: float | None,
) -> tuple[list[int], list[float], list[float]] | None:
    """Exact native equivalent of `wave._waves()` for constant-mask sides."""
    lib = raw_library()
    if lib is None or n_offers <= 0 or men <= 0:
        return None
    pins = _PinSet()
    try:
        rates_ptr = pins.pin(rates, "d", 8, n_shooters * w) if n_shooters > 0 else 0
        if n_shooters > 0 and rates_ptr is None:
            return None
        nrs_ptr = pins.pin(nrs, "q", 8, n_offers)
        worth_ptr = pins.pin(worth, "d", 8, n_offers)
        same_ptr = pins.pin(same, "d", 8, n_offers)
        blows_ptr = pins.pin(blows, "i", 4, n_offers)
        ns_ptr = pins.pin(n_sides, "i", 4, n_offers)
        nm = n_offers * max_sides
        ws_ptr = pins.pin(work_steps, "i", 4, nm)
        wl_ptr = pins.pin(way_lens, "i", 4, nm)
        sb_ptr = pins.pin(side_bands, "B", 1, nm * n_shooters) if n_shooters > 0 else 0
        shf_ptr = pins.pin(side_has_fire, "B", 1, nm)
        if None in (nrs_ptr, worth_ptr, same_ptr, blows_ptr, ns_ptr, ws_ptr, wl_ptr, shf_ptr) or (
            n_shooters > 0 and sb_ptr is None
        ):
            return None
        out_chosen = array("i", bytes(4 * men))
        out_brings = array("d", bytes(8 * men))
        out_lost = array("d", bytes(8 * men))
        oc_ptr = pins.pin(out_chosen, "i", 4, men, writable=True)
        ob_ptr = pins.pin(out_brings, "d", 8, men, writable=True)
        ol_ptr = pins.pin(out_lost, "d", 8, men, writable=True)
        if None in (oc_ptr, ob_ptr, ol_ptr):
            return None
        k = lib.samurai_wave_run_const_sides(
            n_shooters,
            w,
            rates_ptr,
            float(fewer),
            float(step_ticks),
            float(gold),
            int(least),
            n_offers,
            max_sides,
            nrs_ptr,
            worth_ptr,
            same_ptr,
            blows_ptr,
            ns_ptr,
            ws_ptr,
            wl_ptr,
            sb_ptr,
            shf_ptr,
            men,
            float(health),
            1 if per_man is not None else 0,
            float(per_man) if per_man is not None else 0.0,
            oc_ptr,
            ob_ptr,
            ol_ptr,
        )
    finally:
        pins.release()
    if k < 0:
        return None
    return out_chosen[:k].tolist(), out_brings[:k].tolist(), out_lost[:k].tolist()


def cover_tile_bands(
    level: bytearray,
    shows: int,
    link_nz,
    tile_cells: array,
    n_shooters: int,
    far_sq: array,
    all_rates: array,
    fewer: float,
    view_arrays: list,
    view_bbox_has: bytearray,
    view_vx: array,
    view_vy: array,
    view_reach: array,
    view_sh_off: array,
    exact_sh_at: array,
    exact_sh_sx: array,
    exact_sh_sy: array,
    def_at: array,
    def_sx: array,
    def_sy: array,
    def_dx: array,
    def_dy: array,
    def_reach: array,
) -> tuple[list[int], bytearray, bytearray, array] | None:
    """Compute compacted per-tile shooter distance bands and single-man fire rates natively."""
    lib = raw_library()
    if lib is None:
        return None
    n_tiles = len(tile_cells)
    w = len(far_sq)
    if n_tiles == 0 or w == 0 or w > 255:
        return [], bytearray(), bytearray(n_tiles), array("d", [0.0] * n_tiles)
    if n_shooters == 0:
        return [], bytearray(), bytearray(n_tiles), array("d", [0.0] * n_tiles)
    s = _SCRATCH
    need_bands = n_tiles * n_shooters
    if len(s.tile_bands_out) < need_bands:
        s.tile_bands_out = bytearray(need_bands)
    pins = _PinSet()
    try:
        level_ptr = pins.pin(level, "B", 1, CELLS)
        if level_ptr is None:
            return None
        link_ptr = 0
        if link_nz is not None:
            link_ptr = pins.pin(link_nz, "B", 1, CELLS)
            if link_ptr is None:
                return None
        tc_ptr = pins.pin(tile_cells, "i", 4, n_tiles)
        fs_ptr = pins.pin(far_sq, "i", 4, w)
        ar_ptr = pins.pin(all_rates, "d", 8, n_shooters * w)
        if None in (tc_ptr, fs_ptr, ar_ptr):
            return None

        n_views = len(view_arrays)
        if n_views > 0:
            v_ptrs = (ctypes.c_void_p * n_views)()
            v_lens = (ctypes.c_size_t * n_views)()
            for idx, cells_arr in enumerate(view_arrays):
                c_pair = pins.pin_len(cells_arr, "i", 4, None)
                if c_pair is None:
                    return None
                v_ptrs[idx] = c_pair[0]
                v_lens[idx] = c_pair[1]
            vp_ptr = ctypes.addressof(v_ptrs)
            vl_ptr = ctypes.addressof(v_lens)
            pins.keep(v_ptrs)
            pins.keep(v_lens)
            vbh_ptr = pins.pin(view_bbox_has, "B", 1, n_views)
            vvx_ptr = pins.pin(view_vx, "i", 4, n_views)
            vvy_ptr = pins.pin(view_vy, "i", 4, n_views)
            vr_ptr = pins.pin(view_reach, "i", 4, n_views)
            voff_ptr = pins.pin(view_sh_off, "i", 4, n_views + 1)
            if None in (vbh_ptr, vvx_ptr, vvy_ptr, vr_ptr, voff_ptr):
                return None
        else:
            vp_ptr = vl_ptr = vbh_ptr = vvx_ptr = vvy_ptr = vr_ptr = voff_ptr = 0

        n_exact = len(exact_sh_at)
        if n_exact > 0:
            eat_ptr = pins.pin(exact_sh_at, "i", 4, n_exact)
            esx_ptr = pins.pin(exact_sh_sx, "i", 4, n_exact)
            esy_ptr = pins.pin(exact_sh_sy, "i", 4, n_exact)
            if None in (eat_ptr, esx_ptr, esy_ptr):
                return None
        else:
            eat_ptr = esx_ptr = esy_ptr = 0

        n_def = len(def_at)
        if n_def > 0:
            dat_ptr = pins.pin(def_at, "i", 4, n_def)
            dsx_ptr = pins.pin(def_sx, "i", 4, n_def)
            dsy_ptr = pins.pin(def_sy, "i", 4, n_def)
            ddx_ptr = pins.pin(def_dx, "i", 4, n_def)
            ddy_ptr = pins.pin(def_dy, "i", 4, n_def)
            dr_ptr = pins.pin(def_reach, "i", 4, n_def)
            if None in (dat_ptr, dsx_ptr, dsy_ptr, ddx_ptr, ddy_ptr, dr_ptr):
                return None
        else:
            dat_ptr = dsx_ptr = dsy_ptr = ddx_ptr = ddy_ptr = dr_ptr = 0

        out_active = array("i", bytes(4 * n_shooters))
        out_hf = bytearray(n_tiles)
        out_f1 = array("d", bytes(8 * n_tiles))
        oa_ptr = pins.pin(out_active, "i", 4, n_shooters, writable=True)
        ob_ptr = pins.pin(s.tile_bands_out, "B", 1, len(s.tile_bands_out), writable=True)
        ohf_ptr = pins.pin(out_hf, "B", 1, n_tiles, writable=True)
        of1_ptr = pins.pin(out_f1, "d", 8, n_tiles, writable=True)
        if None in (oa_ptr, ob_ptr, ohf_ptr, of1_ptr):
            return None

        k_active = lib.samurai_cover_tile_bands(
            level_ptr,
            int(shows),
            link_ptr,
            tc_ptr,
            n_tiles,
            n_shooters,
            fs_ptr,
            w,
            ar_ptr,
            float(fewer),
            vp_ptr,
            vl_ptr,
            n_views,
            vbh_ptr,
            vvx_ptr,
            vvy_ptr,
            vr_ptr,
            voff_ptr,
            eat_ptr,
            esx_ptr,
            esy_ptr,
            n_exact,
            dat_ptr,
            dsx_ptr,
            dsy_ptr,
            ddx_ptr,
            ddy_ptr,
            dr_ptr,
            n_def,
            oa_ptr,
            ob_ptr,
            len(s.tile_bands_out),
            ohf_ptr,
            of1_ptr,
        )
    finally:
        pins.release()
    if k_active < 0:
        return None
    bands_copy = bytearray(s.tile_bands_out[: n_tiles * k_active])
    return out_active[:k_active].tolist(), bands_copy, out_hf, out_f1


def decide_json(payload: dict[str, Any] | str | bytes) -> dict[str, Any] | None:
    """Invoke the pure-Rust ABI v5 strategic/tactical brain (`samurai_core_decide_json`).

    Accepts a Python `dict` (or pre-encoded UTF-8 JSON `str`/`bytes`), automatically retries
    on `-4` (buffer too small) using the exact size reported by Rust, and returns the parsed
    decision `dict` (or `None` when native acceleration is disabled/unavailable).
    """
    lib = raw_library()
    if lib is None:
        return None
    if isinstance(payload, bytes):
        in_bytes = payload
    elif isinstance(payload, str):
        in_bytes = payload.encode("utf-8")
    else:
        in_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")

    s = _SCRATCH
    in_len = len(in_bytes)
    out_len = s.out_decide_len

    for _attempt in range(2):
        out_buf = s.decide_out
        pins = _PinSet()
        try:
            in_ptr = pins.pin(in_bytes, "B", 1, in_len)
            out_ptr = pins.pin(out_buf, "B", 1, len(out_buf), writable=True)
            if in_ptr is None or out_ptr is None:
                raise RuntimeError("failed to pin decide_json FFI buffers")
            rc = lib.samurai_core_decide_json(
                in_ptr,
                in_len,
                out_ptr,
                len(out_buf),
                ctypes.byref(out_len),
            )
        finally:
            pins.release()

        if rc == 0:
            return json.loads(memoryview(out_buf)[: out_len.value].tobytes().decode("utf-8"))
        if rc == -4:
            need = int(out_len.value)
            if need > len(s.decide_out):
                s.decide_out = bytearray(need + 4096)
            continue
        raise RuntimeError(f"samurai_core_decide_json failed with error code {rc}")

    raise RuntimeError("samurai_core_decide_json buffer-growth retry exhausted")


if __name__ in sys.modules:
    sys.modules.setdefault("samurai__native", sys.modules[__name__])
    sys.modules.setdefault("ai._native", sys.modules[__name__])
