"""Stdlib-only ctypes bridge to the compiled Rust `samurai_core` native library.

Loads `samurai_core.dll` (matching Python's 64-bit / 32-bit ABI) from:
  1. `SAMURAI_CORE_DLL` environment variable (if set)
  2. `crates/samurai-core/target/<triple>/release/samurai_core.dll`
  3. `crates/samurai-core/target/release/samurai_core.dll`
  4. `ai/_native_bin/<arch>/samurai_core.dll` or `ai/_native_bin/samurai_core.dll`

Graceful fallback: if the DLL is absent, fails to load, or `SAMURAI_DISABLE_NATIVE=1`
is set, every caller transparently falls back to pure Python with zero errors.
"""

from __future__ import annotations

import ctypes
import math
import os
import struct
import sys
import threading
from array import array
from collections.abc import KeysView, Mapping

SIZE = 400
WIDE = 404
CELLS = WIDE * WIDE  # 163_216
ABI_VERSION = 2

MODE_SCENE_FOOT = 0
MODE_PLAIN = 1
MODE_TO_GO_FOOT = 2
MODE_SCENE_CLIMBS = 3
MODE_TO_GO_CLIMBS = 4

_U8_CELLS = ctypes.c_uint8 * CELLS
_U8_4CELLS = ctypes.c_uint8 * (4 * CELLS)
_U8_8CELLS = ctypes.c_uint8 * (8 * CELLS)

_LIB: ctypes.CDLL | None = None
_LIB_PATH: str | None = None
_LOAD_TRIED = False
_LOAD_LOCK = threading.Lock()


def _is_disabled() -> bool:
    val = os.environ.get("SAMURAI_DISABLE_NATIVE", "")
    return bool(val) and val.strip().lower() in ("1", "true", "yes", "on")


def _candidate_paths() -> list[str]:
    paths: list[str] = []
    env_path = os.environ.get("SAMURAI_CORE_DLL")
    if env_path:
        paths.append(env_path)

    is_64 = struct.calcsize("P") == 8
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.dirname(here)
    target_dir = os.path.join(repo, "crates", "samurai-core", "target")

    if sys.platform == "win32":
        triple = "x86_64-pc-windows-msvc" if is_64 else "i686-pc-windows-msvc"
        arch = "x64" if is_64 else "x86"
        lib_name = "samurai_core.dll"
        paths.extend(
            [
                os.path.join(target_dir, triple, "release", lib_name),
                os.path.join(target_dir, "release", lib_name),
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


def _ensure_loaded() -> ctypes.CDLL | None:
    global _LIB, _LIB_PATH, _LOAD_TRIED
    if _LOAD_TRIED:
        return _LIB
    with _LOAD_LOCK:
        if _LOAD_TRIED:
            return _LIB
        for path in _candidate_paths():
            if not path or not os.path.isfile(path):
                continue
            try:
                lib = ctypes.CDLL(path)
                ver_fn = lib.samurai_core_version
                ver_fn.argtypes = []
                ver_fn.restype = ctypes.c_uint32
                if ver_fn() != ABI_VERSION:
                    continue
                _configure_signatures(lib)
                _LIB = lib
                _LIB_PATH = path
                break
            except (OSError, AttributeError):
                continue
        _LOAD_TRIED = True
        return _LIB


def enabled() -> bool:
    """Return True if the compiled Rust native library is loaded and not disabled by env."""
    if _is_disabled():
        return False
    return _ensure_loaded() is not None


def library_path() -> str | None:
    """Path to the loaded `samurai_core` shared library, or None if unavailable."""
    _ensure_loaded()
    return _LIB_PATH


def raw_library() -> ctypes.CDLL | None:
    """Return the loaded ctypes.CDLL (ignoring disable flag only if already loaded)."""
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
        self.out_order_len = ctypes.c_int32(0)
        self.out_topo_len = ctypes.c_int32(0)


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


def _release_views(views: list[memoryview]) -> None:
    for mv in views:
        mv.release()


def _pin_u8(
    buf,
    expected_len: int | None,
    views: list[memoryview],
    keepalive: list,
    *,
    writable: bool = False,
) -> int | None:
    """Validate and pin a contiguous u8 buffer across an FFI call, returning its address or None."""
    if isinstance(buf, bytearray):
        n = len(buf)
        if expected_len is not None and n != expected_len:
            return None
        if n == 0:
            return 0
        # `from_buffer` holds a CPython Py_buffer export on `buf`, pinning it against resize.
        c_arr = (_U8_CELLS if n == CELLS else (ctypes.c_uint8 * n)).from_buffer(buf)
        keepalive.append(c_arr)
        return ctypes.addressof(c_arr)
    if isinstance(buf, bytes):
        if writable:
            return None
        n = len(buf)
        if expected_len is not None and n != expected_len:
            return None
        mv = memoryview(buf)
        views.append(mv)
        keepalive.append(buf)
        return 0 if n == 0 else ctypes.cast(buf, ctypes.c_void_p).value
    if isinstance(buf, array):
        if buf.typecode != "B" or buf.itemsize != 1:
            return None
        n = len(buf)
        if expected_len is not None and n != expected_len:
            return None
        mv = memoryview(buf)
        if writable and mv.readonly:
            mv.release()
            return None
        views.append(mv)
        return 0 if n == 0 else buf.buffer_info()[0]
    if isinstance(buf, memoryview):
        n = len(buf)
        if (
            buf.ndim != 1
            or not buf.c_contiguous
            or buf.format != "B"
            or buf.itemsize != 1
            or (writable and buf.readonly)
            or (expected_len is not None and n != expected_len)
        ):
            return None
        if n == 0:
            return 0
        c_arr = (_U8_CELLS if n == CELLS else (ctypes.c_uint8 * n)).from_buffer(buf)
        keepalive.append(buf)
        keepalive.append(c_arr)
        return ctypes.addressof(c_arr)
    return None


def _pin_array(
    buf,
    typecode: str,
    itemsize: int,
    expected_len: int | None,
    views: list[memoryview],
    *,
    writable: bool = False,
) -> int | None:
    """Validate and pin an `array.array` across an FFI call, returning its address or None."""
    if not isinstance(buf, array) or buf.typecode != typecode or buf.itemsize != itemsize:
        return None
    n = len(buf)
    if expected_len is not None and n != expected_len:
        return None
    mv = memoryview(buf)
    if writable and mv.readonly:
        mv.release()
        return None
    views.append(mv)
    return 0 if n == 0 else buf.buffer_info()[0]


def _pin_falls(falls, views: list[memoryview], keepalive: list) -> int | None:
    """Validate and pin a `f64[CELLS]` `falls` buffer (`array('d')` or `list`/`tuple` of len CELLS)."""
    if falls is None:
        return 0
    if isinstance(falls, array):
        return _pin_array(falls, "d", 8, CELLS, views)
    if isinstance(falls, (list, tuple)):
        if len(falls) != CELLS:
            return None
        try:
            fa = array("d", falls)
        except (TypeError, ValueError):
            return None
        ptr = _pin_array(fa, "d", 8, CELLS, views)
        if ptr is None:
            return None
        keepalive.append(fa)
        return ptr
    return None


def _arr_i32(seq) -> array:
    if isinstance(seq, array) and seq.typecode == "i" and seq.itemsize == 4:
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
    views: list[memoryview] = []
    keepalive: list = []
    try:
        lvl_ptr = _pin_u8(level_buf, CELLS, views, keepalive, writable=True)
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
        xs_ptr = _pin_array(xs, "i", 4, n, views)
        ys_ptr = _pin_array(ys, "i", 4, n, views)
        if xs_ptr is None or ys_ptr is None:
            return False
        rc = lib.samurai_cover_see(lvl_ptr, CELLS, xs_ptr, ys_ptr, n)
        return rc == 0
    finally:
        keepalive.clear()
        _release_views(views)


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
    views: list[memoryview] = []
    keepalive: list = []
    try:
        top_ptr = _pin_array(top, "i", 4, CELLS, views)
        feet_ptr = _pin_array(feet, "i", 4, CELLS, views)
        link_ptr = _pin_u8(link, CELLS, views, keepalive)
        num_ptr = _pin_array(number, "H", 2, CELLS, views)
        logic_ptr = _pin_array(logic, "I", 4, CELLS, views)
        out_ptr = _pin_array(s.sweep_out, "i", 4, CELLS, views, writable=True)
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
        keepalive.clear()
        _release_views(views)
    if n < 0:
        return None
    return s.sweep_out[:n]


def aim_add_tenths(takes_tenths: array, cells: array, delta: int) -> bool:
    """Fast native accumulation into `Aim._takes_tenths`."""
    lib = raw_library()
    if lib is None:
        return False
    views: list[memoryview] = []
    try:
        tt_ptr = _pin_array(takes_tenths, "i", 4, CELLS, views, writable=True)
        cs_ptr = _pin_array(cells, "i", 4, None, views)
        if tt_ptr is None or cs_ptr is None:
            return False
        rc = lib.samurai_aim_add_tenths(tt_ptr, cs_ptr, len(cells), int(delta))
        return rc == 0
    finally:
        _release_views(views)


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
    views: list[memoryview] = []
    keepalive: list = []
    costs_raw: bytearray | None = None
    before_raw: bytearray | None = None
    rc = -1
    try:
        link_ptr = _pin_u8(link, CELLS, views, keepalive)
        if link_ptr is None:
            return None

        over_ptr = 0
        if over_link is not None:
            over_ptr = _pin_u8(over_link, CELLS, views, keepalive)
            if over_ptr is None:
                return None

        logic_ptr = 0
        if logic is not None:
            logic_ptr = _pin_array(logic, "I", 4, CELLS, views)
            if logic_ptr is None:
                return None

        height_ptr = 0
        if height is not None:
            height_ptr = _pin_u8(height, CELLS, views, keepalive)
            if height_ptr is None:
                return None

        level_ptr = 0
        if level is not None:
            level_ptr = _pin_u8(level, CELLS, views, keepalive)
            if level_ptr is None:
                return None

        takes_ptr = 0
        if takes_tenths is not None:
            takes_ptr = _pin_array(takes_tenths, "i", 4, CELLS, views)
            if takes_ptr is None:
                return None

        if fights:
            fc = array("i", fights.keys())
            fv = array("d", fights.values())
            n_fights = len(fc)
            fc_ptr = _pin_array(fc, "i", 4, n_fights, views)
            fv_ptr = _pin_array(fv, "d", 8, n_fights, views)
            if fc_ptr is None or fv_ptr is None:
                return None
            keepalive.extend((fc, fv))
        else:
            fc_ptr = fv_ptr = n_fights = 0

        if heat:
            hc = array("i", heat.keys())
            hv = array("d", heat.values())
            n_heat = len(hc)
            hc_ptr = _pin_array(hc, "i", 4, n_heat, views)
            hv_ptr = _pin_array(hv, "d", 8, n_heat, views)
            if hc_ptr is None or hv_ptr is None:
                return None
            keepalive.extend((hc, hv))
        else:
            hc_ptr = hv_ptr = n_heat = 0

        if drawn_shooters:
            n_drawn = len(drawn_shooters)
            d_ptrs = (ctypes.c_void_p * n_drawn)()
            d_lens = (ctypes.c_size_t * n_drawn)()
            d_tvals = (ctypes.c_int32 * n_drawn)()
            for idx, (cells_arr, t10) in enumerate(drawn_shooters):
                c_ptr = _pin_array(cells_arr, "i", 4, None, views)
                if c_ptr is None:
                    return None
                d_ptrs[idx] = c_ptr
                d_lens[idx] = len(cells_arr)
                d_tvals[idx] = int(t10)
                keepalive.append(cells_arr)
            dp_ptr = ctypes.addressof(d_ptrs)
            dl_ptr = ctypes.addressof(d_lens)
            dt_ptr = ctypes.addressof(d_tvals)
            keepalive.extend((d_ptrs, d_lens, d_tvals))
        else:
            dp_ptr = dl_ptr = dt_ptr = n_drawn = 0

        falls_ptr = _pin_falls(falls, views, keepalive)
        if falls_ptr is None:
            return None

        safe_ptr = 0
        if safe is not None:
            safe_ptr = _pin_u8(safe, CELLS, views, keepalive)
            if safe_ptr is None:
                return None

        if len(start_cells) != len(start_costs):
            return None
        n_starts = len(start_cells)
        sc_ptr = _pin_array(start_cells, "i", 4, n_starts, views)
        sv_ptr = _pin_array(start_costs, "d", 8, n_starts, views)
        if sc_ptr is None or sv_ptr is None:
            return None

        if within is not None:
            mid, rad = within
            has_within = 1
            wlx, wly = int(mid[0] - rad), int(mid[1] - rad)
            whx, why = int(mid[0] + rad), int(mid[1] + rad)
        else:
            has_within = wlx = wly = whx = why = 0

        if gates:
            ga = _arr_i32(gates)
            n_gates = len(ga)
            gates_ptr = _pin_array(ga, "i", 4, n_gates, views)
            if gates_ptr is None:
                return None
            keepalive.append(ga)
        else:
            gates_ptr = n_gates = 0

        if goals:
            gc, gg = _pack_goals(goals)
            n_goals = len(gc)
            gc_ptr = _pin_array(gc, "i", 4, n_goals, views)
            gg_ptr = _pin_array(gg, "i", 4, n_goals, views)
            if gc_ptr is None or gg_ptr is None:
                return None
            keepalive.extend((gc, gg))
        else:
            gc_ptr = gg_ptr = n_goals = 0

        # Acquire warm pooled large buffers (avoids VirtualAlloc + soft page faults on Windows).
        costs_raw = _acquire_buf(_POOL_8CELLS, 8 * CELLS)
        before_raw = _acquire_buf(_POOL_4CELLS, 4 * CELLS)
        done = bytearray(CELLS)
        c_ptr = _pin_u8(costs_raw, 8 * CELLS, views, keepalive, writable=True)
        b_ptr = _pin_u8(before_raw, 4 * CELLS, views, keepalive, writable=True)
        d_ptr = _pin_u8(done, CELLS, views, keepalive, writable=True)
        ord_ptr = _pin_array(s.order_out, "i", 4, CELLS, views, writable=True)
        topo_ptr = _pin_array(s.topo_out, "i", 4, 2 * CELLS, views, writable=True)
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
        keepalive.clear()
        _release_views(views)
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
    n_goals = len(goal_cells)
    if n_goals == 0:
        return bytearray()
    views: list[memoryview] = []
    keepalive: list = []
    try:
        link_ptr = _pin_u8(link, CELLS, views, keepalive)
        if link_ptr is None:
            return None
        gc = _arr_i32(goal_cells)
        gc_ptr = _pin_array(gc, "i", 4, n_goals, views)
        out = bytearray(n_goals)
        out_ptr = _pin_u8(out, n_goals, views, keepalive, writable=True)
        if gc_ptr is None or out_ptr is None:
            return None
        keepalive.append(gc)

        if barred:
            bc = array("i", barred.keys())
            bm = bytearray(barred.values())
            n_barred = len(bc)
            bc_ptr = _pin_array(bc, "i", 4, n_barred, views)
            bm_ptr = _pin_u8(bm, n_barred, views, keepalive)
            if bc_ptr is None or bm_ptr is None:
                return None
            keepalive.extend((bc, bm))
        else:
            bc_ptr = bm_ptr = n_barred = 0

        if has_fire and shut:
            sh = _arr_i32(shut)
            n_shut = len(sh)
            sh_ptr = _pin_array(sh, "i", 4, n_shut, views)
            if sh_ptr is None:
                return None
            keepalive.append(sh)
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
        keepalive.clear()
        _release_views(views)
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
    st = _arr_i32(starts)
    if len(st) == 0:
        return {}
    views: list[memoryview] = []
    keepalive: list = []
    dist_raw: bytearray | None = None
    k = -1
    try:
        link_ptr = _pin_u8(link, CELLS, views, keepalive)
        st_ptr = _pin_array(st, "i", 4, len(st), views)
        rc_ptr = _pin_array(s.ring_cells, "i", 4, CELLS, views, writable=True)
        if link_ptr is None or st_ptr is None or rc_ptr is None:
            return None
        keepalive.append(st)

        if shut:
            sh = _arr_i32(shut)
            n_shut = len(sh)
            sh_ptr = _pin_array(sh, "i", 4, n_shut, views)
            if sh_ptr is None:
                return None
            keepalive.append(sh)
        else:
            sh_ptr = n_shut = 0

        dist_raw = _acquire_buf(_POOL_4CELLS, 4 * CELLS)
        dp1_ptr = _pin_u8(dist_raw, 4 * CELLS, views, keepalive, writable=True)
        if dp1_ptr is None:
            return None

        k = lib.samurai_ring_flood(
            link_ptr,
            st_ptr,
            len(st),
            sh_ptr,
            n_shut,
            most_i32,
            rc_ptr,
            0,
            dp1_ptr,
        )
    finally:
        keepalive.clear()
        _release_views(views)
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
    st = _arr_i32(starts)
    gl = _arr_i32(goals)
    if len(st) == 0 or len(gl) == 0:
        return True, None
    views: list[memoryview] = []
    keepalive: list = []
    try:
        link_ptr = _pin_u8(link, CELLS, views, keepalive)
        st_ptr = _pin_array(st, "i", 4, len(st), views)
        gl_ptr = _pin_array(gl, "i", 4, len(gl), views)
        op_ptr = _pin_array(s.path_out, "i", 4, CELLS, views, writable=True)
        if link_ptr is None or st_ptr is None or gl_ptr is None or op_ptr is None:
            return False, None
        keepalive.extend((st, gl))

        if shut:
            sh = _arr_i32(shut)
            n_shut = len(sh)
            sh_ptr = _pin_array(sh, "i", 4, n_shut, views)
            if sh_ptr is None:
                return False, None
            keepalive.append(sh)
        else:
            sh_ptr = n_shut = 0

        k = lib.samurai_ring_path(
            link_ptr,
            st_ptr,
            len(st),
            gl_ptr,
            len(gl),
            sh_ptr,
            n_shut,
            op_ptr,
            CELLS,
        )
    finally:
        keepalive.clear()
        _release_views(views)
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
    views: list[memoryview] = []
    keepalive: list = []
    try:
        link_ptr = _pin_u8(link, CELLS, views, keepalive)
        logic_ptr = _pin_array(logic, "I", 4, CELLS, views)
        height_ptr = _pin_u8(height, CELLS, views, keepalive)
        kind_ptr = _pin_u8(kind, CELLS, views, keepalive)
        out_ptr = _pin_u8(s.loose_link, CELLS, views, keepalive, writable=True)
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
            pc_ptr = _pin_array(pc, "i", 4, n_pass, views)
            pb_ptr = _pin_u8(pb, n_pass, views, keepalive)
            if pc_ptr is None or pb_ptr is None:
                return None
            keepalive.extend((pc, pb))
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
        keepalive.clear()
        _release_views(views)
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
    views: list[memoryview] = []
    keepalive: list = []
    try:
        link_ptr = _pin_u8(link, CELLS, views, keepalive)
        falls_ptr = _pin_falls(falls, views, keepalive)
        op_ptr = _pin_array(s.path_out, "i", 4, CELLS, views, writable=True)
        if link_ptr is None or falls_ptr is None or op_ptr is None:
            return False, []

        if wet:
            wa = _arr_i32(wet)
            n_wet = len(wa)
            w_ptr = _pin_array(wa, "i", 4, n_wet, views)
            if w_ptr is None:
                return False, []
            keepalive.append(wa)
        else:
            w_ptr = n_wet = 0

        if gates:
            ga = _arr_i32(gates)
            n_gates = len(ga)
            g_ptr = _pin_array(ga, "i", 4, n_gates, views)
            if g_ptr is None:
                return False, []
            keepalive.append(ga)
        else:
            g_ptr = n_gates = 0

        da = _arr_i32(doors)
        if len(da) == 0:
            return True, []
        d_ptr = _pin_array(da, "i", 4, len(da), views)
        if d_ptr is None:
            return False, []
        keepalive.append(da)

        k = lib.samurai_breach_cheapest(
            link_ptr,
            falls_ptr,
            int(start),
            w_ptr,
            n_wet,
            g_ptr,
            n_gates,
            d_ptr,
            len(da),
            float(price),
            op_ptr,
            CELLS,
        )
    finally:
        keepalive.clear()
        _release_views(views)
    if k < 0:
        return False, []
    if k == 0:
        return True, []
    return True, s.path_out[:k].tolist()


if __name__ in sys.modules:
    sys.modules.setdefault("samurai__native", sys.modules[__name__])
