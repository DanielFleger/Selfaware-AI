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
ABI_VERSION = 1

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
                _configure_signatures(lib)
                if lib.samurai_core_version() == ABI_VERSION:
                    _LIB = lib
                    _LIB_PATH = path
                    break
            except OSError:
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
        self.ring_dists = array("i", bytes(4 * CELLS))
        self.path_out = array("i", bytes(4 * CELLS))
        self.loose_link = bytearray(CELLS)
        self.out_order_len = ctypes.c_int32(0)
        self.out_topo_len = ctypes.c_int32(0)


_SCRATCH = _Scratch()

# Thread-safe pool of warm large buffers (1.3 MB costs / 652 KB before & flood-map)
# so repeated Tree/ring.flood calls avoid Windows VirtualAlloc + soft page faults.
_POOL_LOCK = threading.Lock()
_POOL_MAX = 8
_POOL_8CELLS: list[bytearray] = []
_POOL_4CELLS: list[bytearray] = []


def _acquire_buf(pool: list[bytearray], size: int) -> bytearray:
    with _POOL_LOCK:
        if pool:
            return pool.pop()
    return bytearray(size)


def _release_buf(pool: list[bytearray], buf: bytearray | None) -> None:
    if buf is None:
        return
    with _POOL_LOCK:
        if len(pool) < _POOL_MAX:
            pool.append(buf)


def _buf_ptr_u8(buf: bytearray | bytes | array):
    """Return (ctypes_holder, pointer_value) for a byte buffer of length CELLS (zero-copy)."""
    if isinstance(buf, bytearray):
        arr = _U8_CELLS.from_buffer(buf)
        return arr, ctypes.addressof(arr)
    if isinstance(buf, bytes):
        return buf, ctypes.cast(buf, ctypes.c_void_p).value
    if isinstance(buf, array):
        return buf, buf.buffer_info()[0]
    ba = bytearray(buf)
    arr = _U8_CELLS.from_buffer(ba)
    return (ba, arr), ctypes.addressof(arr)


def _arr_i32(seq) -> array:
    if isinstance(seq, array) and seq.typecode == "i":
        return seq
    if isinstance(seq, _FloodMap):
        return seq._cells
    if isinstance(seq, _FloodKeysView):
        return seq._mapping._cells
    return array("i", seq)


# --- Lightweight zero-copy Python views for native buffers ---


class CostsView:
    """Zero-copy pooled view over a flat `f64[CELLS]` cost array."""

    __slots__ = ("_raw", "_arr")

    def __init__(self, raw: bytearray) -> None:
        self._raw = raw
        self._arr = memoryview(raw).cast("d")

    def __getitem__(self, idx):
        if isinstance(idx, slice):
            return self._arr[idx].tolist()
        return self._arr[idx]

    def __len__(self) -> int:
        return len(self._arr)

    def __iter__(self):
        return iter(self._arr)

    def __del__(self) -> None:
        arr = getattr(self, "_arr", None)
        raw = getattr(self, "_raw", None)
        if arr is not None:
            arr.release()
            self._arr = None
        if raw is not None:
            self._raw = None
            rel = _release_buf
            pool = _POOL_8CELLS
            if rel is not None and pool is not None:
                rel(pool, raw)


class BeforeView:
    """Zero-copy pooled view over a flat `i32[CELLS]` parent array where `< 0` maps to `None`."""

    __slots__ = ("_raw", "_arr")

    def __init__(self, raw: bytearray) -> None:
        self._raw = raw
        self._arr = memoryview(raw).cast("i")

    def __getitem__(self, idx: int) -> int | None:
        v = self._arr[idx]
        return None if v < 0 else v

    def __len__(self) -> int:
        return len(self._arr)

    def __iter__(self):
        return (None if v < 0 else v for v in self._arr)

    def __del__(self) -> None:
        arr = getattr(self, "_arr", None)
        raw = getattr(self, "_raw", None)
        if arr is not None:
            arr.release()
            self._arr = None
        if raw is not None:
            self._raw = None
            rel = _release_buf
            pool = _POOL_4CELLS
            if rel is not None and pool is not None:
                rel(pool, raw)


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
    """Zero-copy Mapping returned by `ring.flood()` when native acceleration is enabled.

    Preserves exact BFS insertion order (`_cells`) and O(1) lookup (`_dist_p1[c] - 1`).
    """

    __slots__ = ("_cells", "_raw", "_dist_p1")

    def __init__(self, cells: array, raw: bytearray) -> None:
        self._cells = cells
        self._raw = raw
        self._dist_p1 = memoryview(raw).cast("i")

    def __del__(self) -> None:
        dp1 = getattr(self, "_dist_p1", None)
        raw = getattr(self, "_raw", None)
        if dp1 is not None:
            dp1.release()
            self._dist_p1 = None
        if raw is not None:
            self._raw = None
            rel = _release_buf
            pool = _POOL_4CELLS
            if rel is not None and pool is not None:
                rel(pool, raw)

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

    def __len__(self) -> int:
        return len(self._cells)

    def keys(self):
        return _FloodKeysView(self)

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if isinstance(other, _FloodMap):
            return len(self._cells) == len(other._cells) and self._raw == other._raw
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
    lvl_holder, lvl_ptr = _buf_ptr_u8(level_buf)
    rc = lib.samurai_cover_see(
        lvl_ptr,
        len(level_buf),
        xs.buffer_info()[0],
        ys.buffer_info()[0],
        n,
    )
    del lvl_holder
    return rc == 0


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
    link_holder, link_ptr = _buf_ptr_u8(link)
    n = lib.samurai_lines_sweep(
        top.buffer_info()[0],
        feet.buffer_info()[0],
        link_ptr,
        number.buffer_info()[0],
        logic.buffer_info()[0],
        int(cell),
        int(reach),
        s.sweep_out.buffer_info()[0],
        CELLS,
    )
    del link_holder
    if n < 0:
        return None
    return s.sweep_out[:n]


def aim_add_tenths(takes_tenths: array, cells: array, delta: int) -> bool:
    """Fast native accumulation into `Aim._takes_tenths`."""
    lib = raw_library()
    if lib is None or not isinstance(cells, array) or cells.typecode != "i":
        return False
    rc = lib.samurai_aim_add_tenths(
        takes_tenths.buffer_info()[0],
        cells.buffer_info()[0],
        len(cells),
        int(delta),
    )
    return rc == 0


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

    s = _SCRATCH
    keepalive = []

    link_h, link_ptr = _buf_ptr_u8(link)
    keepalive.append(link_h)

    over_ptr = 0
    if over_link is not None:
        oh, over_ptr = _buf_ptr_u8(over_link)
        keepalive.append(oh)

    logic_ptr = logic.buffer_info()[0] if logic is not None else 0
    height_ptr = 0
    if height is not None:
        hh, height_ptr = _buf_ptr_u8(height)
        keepalive.append(hh)

    level_ptr = 0
    if level is not None:
        lh, level_ptr = _buf_ptr_u8(level)
        keepalive.append(lh)

    takes_ptr = takes_tenths.buffer_info()[0] if takes_tenths is not None else 0

    if fights:
        fc = array("i", fights.keys())
        fv = array("d", fights.values())
        fc_ptr, fv_ptr, n_fights = fc.buffer_info()[0], fv.buffer_info()[0], len(fc)
        keepalive.extend((fc, fv))
    else:
        fc_ptr = fv_ptr = n_fights = 0

    if heat:
        hc = array("i", heat.keys())
        hv = array("d", heat.values())
        hc_ptr, hv_ptr, n_heat = hc.buffer_info()[0], hv.buffer_info()[0], len(hc)
        keepalive.extend((hc, hv))
    else:
        hc_ptr = hv_ptr = n_heat = 0

    if drawn_shooters:
        n_drawn = len(drawn_shooters)
        d_ptrs = (ctypes.c_void_p * n_drawn)()
        d_lens = (ctypes.c_size_t * n_drawn)()
        d_tvals = (ctypes.c_int32 * n_drawn)()
        for idx, (cells_arr, t10) in enumerate(drawn_shooters):
            d_ptrs[idx] = cells_arr.buffer_info()[0]
            d_lens[idx] = len(cells_arr)
            d_tvals[idx] = t10
            keepalive.append(cells_arr)
        dp_ptr = ctypes.addressof(d_ptrs)
        dl_ptr = ctypes.addressof(d_lens)
        dt_ptr = ctypes.addressof(d_tvals)
        keepalive.extend((d_ptrs, d_lens, d_tvals))
    else:
        dp_ptr = dl_ptr = dt_ptr = n_drawn = 0

    falls_ptr = 0
    if falls is not None:
        if isinstance(falls, array) and falls.typecode == "d":
            falls_ptr = falls.buffer_info()[0]
        else:
            fa = array("d", falls)
            falls_ptr = fa.buffer_info()[0]
            keepalive.append(fa)

    safe_ptr = 0
    if safe is not None:
        sh, safe_ptr = _buf_ptr_u8(safe)
        keepalive.append(sh)

    sc_ptr = start_cells.buffer_info()[0] if len(start_cells) else 0
    sv_ptr = start_costs.buffer_info()[0] if len(start_costs) else 0
    n_starts = len(start_cells)

    if within is not None:
        mid, rad = within
        has_within = 1
        wlx, wly = int(mid[0] - rad), int(mid[1] - rad)
        whx, why = int(mid[0] + rad), int(mid[1] + rad)
    else:
        has_within = wlx = wly = whx = why = 0

    if gates:
        ga = _arr_i32(gates)
        gates_ptr, n_gates = ga.buffer_info()[0], len(ga)
        keepalive.append(ga)
    else:
        gates_ptr = n_gates = 0

    if goals:
        gc, gg = _pack_goals(goals)
        gc_ptr, gg_ptr, n_goals = gc.buffer_info()[0], gg.buffer_info()[0], len(gc)
        keepalive.extend((gc, gg))
    else:
        gc_ptr = gg_ptr = n_goals = 0

    most_i64 = -1 if math.isinf(most) else int(most)

    # Acquire warm pooled large buffers (avoids VirtualAlloc + soft page faults on Windows).
    costs_raw = _acquire_buf(_POOL_8CELLS, 8 * CELLS)
    before_raw = _acquire_buf(_POOL_4CELLS, 4 * CELLS)
    done = bytearray(CELLS)
    c_arr = _U8_8CELLS.from_buffer(costs_raw)
    b_arr = _U8_4CELLS.from_buffer(before_raw)
    d_arr = _U8_CELLS.from_buffer(done)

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
        ctypes.addressof(c_arr),
        ctypes.addressof(b_arr),
        ctypes.addressof(d_arr),
        s.order_out.buffer_info()[0],
        ctypes.byref(s.out_order_len),
        s.topo_out.buffer_info()[0],
        ctypes.byref(s.out_topo_len),
    )
    del c_arr, b_arr, d_arr, keepalive
    if rc != 0:
        _release_buf(_POOL_8CELLS, costs_raw)
        _release_buf(_POOL_4CELLS, before_raw)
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
    gc = _arr_i32(goal_cells)
    out = bytearray(n_goals)
    out_arr = (ctypes.c_uint8 * n_goals).from_buffer(out)
    link_h, link_ptr = _buf_ptr_u8(link)
    if barred:
        bc = array("i", barred.keys())
        bm = bytearray(barred.values())
        bm_arr = (ctypes.c_uint8 * len(bm)).from_buffer(bm)
        bc_ptr, bm_ptr, n_barred = bc.buffer_info()[0], ctypes.addressof(bm_arr), len(bc)
    else:
        bc = bm = bm_arr = None
        bc_ptr = bm_ptr = n_barred = 0

    if has_fire and shut:
        sh = _arr_i32(shut)
        sh_ptr, n_shut = sh.buffer_info()[0], len(sh)
    else:
        sh = None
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
        gc.buffer_info()[0],
        n_goals,
        ctypes.addressof(out_arr),
    )
    del out_arr, link_h, bm_arr, bc, bm, sh
    if rc != 0:
        return None
    return out


def ring_flood(link: bytearray, starts, shut=(), most: int = CELLS):
    """Exact equivalent of `ring.flood(walk(m), starts, shut, most)`."""
    lib = raw_library()
    if lib is None:
        return None
    s = _SCRATCH
    st = _arr_i32(starts)
    if len(st) == 0:
        return {}
    if shut:
        sh = _arr_i32(shut)
        sh_ptr, n_shut = sh.buffer_info()[0], len(sh)
    else:
        sh = None
        sh_ptr = n_shut = 0

    most_i32 = CELLS if most > CELLS else int(most)
    dist_raw = _acquire_buf(_POOL_4CELLS, 4 * CELLS)
    dp1_arr = _U8_4CELLS.from_buffer(dist_raw)
    link_h, link_ptr = _buf_ptr_u8(link)

    k = lib.samurai_ring_flood(
        link_ptr,
        st.buffer_info()[0],
        len(st),
        sh_ptr,
        n_shut,
        most_i32,
        s.ring_cells.buffer_info()[0],
        s.ring_dists.buffer_info()[0],
        ctypes.addressof(dp1_arr),
    )
    del dp1_arr, link_h, sh
    if k < 0:
        _release_buf(_POOL_4CELLS, dist_raw)
        return None
    if k <= 256:
        _release_buf(_POOL_4CELLS, dist_raw)
        cells = s.ring_cells
        dists = s.ring_dists
        return {cells[i]: dists[i] for i in range(k)}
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
    if shut:
        sh = _arr_i32(shut)
        sh_ptr, n_shut = sh.buffer_info()[0], len(sh)
    else:
        sh = None
        sh_ptr = n_shut = 0

    link_h, link_ptr = _buf_ptr_u8(link)
    k = lib.samurai_ring_path(
        link_ptr,
        st.buffer_info()[0],
        len(st),
        gl.buffer_info()[0],
        len(gl),
        sh_ptr,
        n_shut,
        s.path_out.buffer_info()[0],
        CELLS,
    )
    del link_h, sh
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
    link_h, link_ptr = _buf_ptr_u8(link)
    height_h, height_ptr = _buf_ptr_u8(height)
    kind_h, kind_ptr = _buf_ptr_u8(kind)
    out_arr = _U8_CELLS.from_buffer(s.loose_link)

    if passage:
        pc = array("i", passage.keys())
        pb = bytearray(passage.values())
        pb_arr = (ctypes.c_uint8 * len(pb)).from_buffer(pb)
        pc_ptr, pb_ptr, n_pass = pc.buffer_info()[0], ctypes.addressof(pb_arr), len(pc)
    else:
        pc = pb = pb_arr = None
        pc_ptr = pb_ptr = n_pass = 0

    late_cnt = lib.samurai_ring_loose(
        link_ptr,
        logic.buffer_info()[0],
        height_ptr,
        kind_ptr,
        pc_ptr,
        pb_ptr,
        n_pass,
        ctypes.addressof(out_arr),
    )
    del out_arr, link_h, height_h, kind_h, pb_arr, pc, pb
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
    link_h, link_ptr = _buf_ptr_u8(link)
    keepalive = [link_h]

    if falls is None:
        falls_ptr = 0
    elif isinstance(falls, array) and falls.typecode == "d":
        falls_ptr = falls.buffer_info()[0]
    else:
        fa = array("d", falls)
        falls_ptr = fa.buffer_info()[0]
        keepalive.append(fa)

    if wet:
        wa = _arr_i32(wet)
        w_ptr, n_wet = wa.buffer_info()[0], len(wa)
        keepalive.append(wa)
    else:
        w_ptr = n_wet = 0

    if gates:
        ga = _arr_i32(gates)
        g_ptr, n_gates = ga.buffer_info()[0], len(ga)
        keepalive.append(ga)
    else:
        g_ptr = n_gates = 0

    da = _arr_i32(doors)
    if len(da) == 0:
        del keepalive
        return True, []
    keepalive.append(da)

    k = lib.samurai_breach_cheapest(
        link_ptr,
        falls_ptr,
        int(start),
        w_ptr,
        n_wet,
        g_ptr,
        n_gates,
        da.buffer_info()[0],
        len(da),
        float(price),
        s.path_out.buffer_info()[0],
        CELLS,
    )
    del keepalive
    if k < 0:
        return False, []
    if k == 0:
        return True, []
    return True, s.path_out[:k].tolist()


if __name__ in sys.modules:
    sys.modules.setdefault("samurai__native", sys.modules[__name__])
