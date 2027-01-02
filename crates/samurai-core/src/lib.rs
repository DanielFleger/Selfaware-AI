//! `samurai-core`: Zero-dependency Rust native hot-path core for SamurAI's brain.
//!
//! Exports both clean safe Rust APIs (`rlib`, callable directly from `crates/samurai-kern`)
//! and `extern "C"` FFI entry points (`cdylib`, loaded by `ai/_native.py` via stdlib `ctypes`).

#![allow(unknown_lints, linker_messages)]

pub mod breach;
pub mod castle;
pub mod cover;
pub mod economy;
pub mod grid;
pub mod json_lite;
pub mod micro;
pub mod military;
pub mod mind;
pub mod profile;
pub mod ring;
pub mod rules;
pub mod siege;
pub mod wave;
pub mod ways;

#[cfg(feature = "ffi")]
use std::panic::{AssertUnwindSafe, catch_unwind};
#[cfg(feature = "ffi")]
use std::slice;

pub const ABI_VERSION: u32 = 5;

#[cfg(feature = "ffi")]
fn ffi_guard(f: impl FnOnce() -> i32) -> i32 {
    catch_unwind(AssertUnwindSafe(f)).unwrap_or(-99)
}

#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
pub extern "C" fn samurai_core_version() -> u32 {
    ABI_VERSION
}

/// FFI wrapper for `cover::cover_see` (`cover.Scene._see`).
/// Returns `0` on success, `< 0` on error.
///
/// # Safety
/// - `level` must be valid for reads and writes of `level_len` bytes (`CELLS`).
/// - If `n_eyes > 0`, `eye_x` and `eye_y` must each be valid for reads of `n_eyes` `i32`s
///   and must not alias `level`.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn samurai_cover_see(
    level: *mut u8,
    level_len: usize,
    eye_x: *const i32,
    eye_y: *const i32,
    n_eyes: usize,
) -> i32 {
    ffi_guard(|| {
        if level.is_null() || level_len != grid::CELLS {
            return -1;
        }
        if n_eyes == 0 {
            return 0;
        }
        if eye_x.is_null() || eye_y.is_null() {
            return -2;
        }
        let level_buf = unsafe { slice::from_raw_parts_mut(level, level_len) };
        let xs = unsafe { slice::from_raw_parts(eye_x, n_eyes) };
        let ys = unsafe { slice::from_raw_parts(eye_y, n_eyes) };
        if cover::cover_see(level_buf, xs, ys) {
            0
        } else {
            -3
        }
    })
}

/// FFI wrapper for `cover::lines_sweep` (`cover.Lines._sweep`).
/// Returns number of visible cells written to `out_cells`, or `< 0` on error.
///
/// # Safety
/// - `top`, `feet`, `link`, `number`, and `logic` must each point to `CELLS` initialized elements
///   of their respective types.
/// - If `out_cap > 0`, `out_cells` must be valid for writes of `out_cap` `i32`s and must not alias
///   any input slice.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn samurai_lines_sweep(
    top: *const i32,
    feet: *const i32,
    link: *const u8,
    number: *const u16,
    logic: *const u32,
    cell: i32,
    reach: i32,
    out_cells: *mut i32,
    out_cap: usize,
) -> i32 {
    ffi_guard(|| {
        if top.is_null()
            || feet.is_null()
            || link.is_null()
            || number.is_null()
            || logic.is_null()
            || (out_cap > 0 && out_cells.is_null())
            || cell < 0
            || (cell as usize) >= grid::CELLS
        {
            return -1;
        }
        let top_s = unsafe { slice::from_raw_parts(top, grid::CELLS) };
        let feet_s = unsafe { slice::from_raw_parts(feet, grid::CELLS) };
        let link_s = unsafe { slice::from_raw_parts(link, grid::CELLS) };
        let num_s = unsafe { slice::from_raw_parts(number, grid::CELLS) };
        let logic_s = unsafe { slice::from_raw_parts(logic, grid::CELLS) };
        let out_s = if out_cap == 0 {
            &mut []
        } else {
            unsafe { slice::from_raw_parts_mut(out_cells, out_cap) }
        };
        match cover::lines_sweep(
            top_s,
            feet_s,
            link_s,
            num_s,
            logic_s,
            cell as usize,
            reach,
            out_s,
        ) {
            Some(n) => n as i32,
            None => -2,
        }
    })
}

/// FFI helper to maintain `Aim._takes_tenths` in O(view_len) native speed.
///
/// # Safety
/// - `takes_tenths` must be valid for reads and writes of `CELLS` `i32`s.
/// - If `n_cells > 0 && delta != 0`, `cells` must be valid for reads of `n_cells` `i32`s and
///   must not alias `takes_tenths`.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn samurai_aim_add_tenths(
    takes_tenths: *mut i32,
    cells: *const i32,
    n_cells: usize,
    delta: i32,
) -> i32 {
    ffi_guard(|| {
        if takes_tenths.is_null() {
            return -1;
        }
        if n_cells == 0 || delta == 0 {
            return 0;
        }
        if cells.is_null() {
            return -2;
        }
        let tt = unsafe { slice::from_raw_parts_mut(takes_tenths, grid::CELLS) };
        let cs = unsafe { slice::from_raw_parts(cells, n_cells) };
        if cover::aim_add_tenths(tt, cs, delta) {
            0
        } else {
            -3
        }
    })
}

/// FFI wrapper for `cover::cover_flood_and_grow`.
///
/// Writes `out_costs[CELLS]`, `out_before[CELLS]`, `out_done[CELLS]`, `out_order[CELLS]`,
/// `out_topo[2*CELLS]`, and stores `*out_order_len` (`-1` if order is None) and `*out_topo_len`.
/// Returns `0` on success, `< 0` on error.
///
/// # Safety
/// - Every non-null grid pointer (`link`, `over_link`, `logic`, `height`, `level`, `takes_tenths`,
///   `falls`, `safe`) must point to `CELLS` initialized elements of its type.
/// - Every non-empty sparse input pointer must point to the declared count of initialized elements
///   (`n_fights`, `n_heat`, `n_drawn`, `drawn_lens[i]`, `n_starts`, `n_gates`, `n_goal_entries`).
/// - Output pointers (`out_costs`, `out_before`, `out_done`, `out_order`, `out_topo`,
///   `out_order_len`, `out_topo_len`) must be non-null, properly aligned, non-aliasing, and valid
///   for writes of their required lengths (`CELLS`, `CELLS`, `CELLS`, `CELLS`, `2 * CELLS`, 1, 1).
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn samurai_cover_flood_and_grow(
    mode: i32,
    use_flood: u8,
    link: *const u8,
    over_link: *const u8,
    logic: *const u32,
    height: *const u8,
    level: *const u8,
    takes_tenths: *const i32,
    fight_cells: *const i32,
    fight_vals: *const f64,
    n_fights: usize,
    heat_cells: *const i32,
    heat_vals: *const f64,
    n_heat: usize,
    drawn_ptrs: *const *const i32,
    drawn_lens: *const usize,
    drawn_tenths: *const i32,
    n_drawn: usize,
    falls: *const f64,
    safe: *const u8,
    start_cells: *const i32,
    start_costs: *const f64,
    n_starts: usize,
    has_within: u8,
    within_lx: i32,
    within_ly: i32,
    within_hx: i32,
    within_hy: i32,
    gates: *const i32,
    n_gates: usize,
    goal_cells: *const i32,
    goal_groups: *const i32,
    n_goal_entries: usize,
    price: f64,
    pace: f64,
    share: f64,
    men: f64,
    spare: f64,
    most: i64, // < 0 means inf (usize::MAX)
    far: f64,
    out_costs: *mut f64,
    out_before: *mut i32,
    out_done: *mut u8,
    out_order: *mut i32,
    out_order_len: *mut i32,
    out_topo: *mut i32,
    out_topo_len: *mut i32,
) -> i32 {
    ffi_guard(|| {
        if link.is_null()
            || out_costs.is_null()
            || out_before.is_null()
            || out_done.is_null()
            || out_order.is_null()
            || out_order_len.is_null()
            || out_topo.is_null()
            || out_topo_len.is_null()
        {
            return -1;
        }
        let link_s = unsafe { slice::from_raw_parts(link, grid::CELLS) };
        let over_opt = if over_link.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(over_link, grid::CELLS) })
        };
        let logic_opt = if logic.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(logic, grid::CELLS) })
        };
        let height_opt = if height.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(height, grid::CELLS) })
        };
        let level_opt = if level.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(level, grid::CELLS) })
        };
        let takes_opt = if takes_tenths.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(takes_tenths, grid::CELLS) })
        };
        let fight_c = if n_fights == 0 {
            &[]
        } else if fight_cells.is_null() || fight_vals.is_null() {
            return -2;
        } else {
            unsafe { slice::from_raw_parts(fight_cells, n_fights) }
        };
        let fight_v = if n_fights == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(fight_vals, n_fights) }
        };
        let heat_c = if n_heat == 0 {
            &[]
        } else if heat_cells.is_null() || heat_vals.is_null() {
            return -3;
        } else {
            unsafe { slice::from_raw_parts(heat_cells, n_heat) }
        };
        let heat_v = if n_heat == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(heat_vals, n_heat) }
        };

        let mut drawn_vec: Vec<(&[i32], i32)> = Vec::with_capacity(n_drawn);
        if n_drawn > 0 {
            if drawn_ptrs.is_null() || drawn_lens.is_null() || drawn_tenths.is_null() {
                return -4;
            }
            let ptrs = unsafe { slice::from_raw_parts(drawn_ptrs, n_drawn) };
            let lens = unsafe { slice::from_raw_parts(drawn_lens, n_drawn) };
            let tvals = unsafe { slice::from_raw_parts(drawn_tenths, n_drawn) };
            for i in 0..n_drawn {
                if lens[i] > 0 {
                    if ptrs[i].is_null() {
                        return -4;
                    }
                    let sl = unsafe { slice::from_raw_parts(ptrs[i], lens[i]) };
                    drawn_vec.push((sl, tvals[i]));
                }
            }
        }

        let falls_opt = if falls.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(falls, grid::CELLS) })
        };
        let safe_opt = if safe.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(safe, grid::CELLS) })
        };
        let start_c = if n_starts == 0 {
            &[]
        } else if start_cells.is_null() || start_costs.is_null() {
            return -5;
        } else {
            unsafe { slice::from_raw_parts(start_cells, n_starts) }
        };
        let start_v = if n_starts == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(start_costs, n_starts) }
        };
        let gate_s = if n_gates == 0 {
            &[]
        } else if gates.is_null() {
            return -6;
        } else {
            unsafe { slice::from_raw_parts(gates, n_gates) }
        };
        let goal_c = if n_goal_entries == 0 {
            &[]
        } else if goal_cells.is_null() || goal_groups.is_null() {
            return -7;
        } else {
            unsafe { slice::from_raw_parts(goal_cells, n_goal_entries) }
        };
        let goal_g = if n_goal_entries == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(goal_groups, n_goal_entries) }
        };

        let within_box = if has_within != 0 {
            Some((within_lx, within_ly, within_hx, within_hy))
        } else {
            None
        };
        let most_usize = if most < 0 { usize::MAX } else { most as usize };

        let params = cover::FloodGrowParams {
            mode,
            use_flood: use_flood != 0,
            link: link_s,
            over_link: over_opt,
            logic: logic_opt,
            height: height_opt,
            level: level_opt,
            takes_tenths: takes_opt,
            fight_cells: fight_c,
            fight_vals: fight_v,
            heat_cells: heat_c,
            heat_vals: heat_v,
            drawn_slices: &drawn_vec,
            falls: falls_opt,
            safe: safe_opt,
            start_cells: start_c,
            start_costs: start_v,
            within_box,
            gates: gate_s,
            goal_cells: goal_c,
            goal_groups: goal_g,
            price,
            pace,
            share,
            men,
            spare,
            most: most_usize,
            far,
        };

        let costs_out = unsafe { slice::from_raw_parts_mut(out_costs, grid::CELLS) };
        let before_out = unsafe { slice::from_raw_parts_mut(out_before, grid::CELLS) };
        let done_out = unsafe { slice::from_raw_parts_mut(out_done, grid::CELLS) };
        let order_out = unsafe { slice::from_raw_parts_mut(out_order, grid::CELLS) };
        let topo_out = unsafe { slice::from_raw_parts_mut(out_topo, 2 * grid::CELLS) };

        match cover::cover_flood_and_grow(
            &params, costs_out, before_out, done_out, order_out, topo_out,
        ) {
            Some(res) => {
                unsafe {
                    *out_order_len = res.order_len;
                    *out_topo_len = res.topo_len;
                }
                0
            }
            None => -8,
        }
    })
}

/// FFI wrapper for `ways::ways_reachable` (`ways.Ways.reachable`).
/// Returns `0` on success, `< 0` on error.
///
/// # Safety
/// - `link` must be valid for reads of `CELLS` `u8`s.
/// - If `n_barred > 0`, `barred_cells` and `barred_masks` must be valid for `n_barred` elements.
/// - If `n_shut > 0`, `shut_cells` must be valid for `n_shut` `i32`s.
/// - If `n_goals > 0`, `goal_cells` and `out_reached` must be valid for `n_goals` elements and
///   `out_reached` must not alias any input slice.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn samurai_ways_reachable(
    link: *const u8,
    barred_cells: *const i32,
    barred_masks: *const u8,
    n_barred: usize,
    has_fire: u8,
    shut_cells: *const i32,
    n_shut: usize,
    start_cell: i32,
    goal_cells: *const i32,
    n_goals: usize,
    out_reached: *mut u8,
) -> i32 {
    ffi_guard(|| {
        if link.is_null() || start_cell < 0 || (start_cell as usize) >= grid::CELLS {
            return -1;
        }
        if n_goals == 0 {
            return 0;
        }
        if goal_cells.is_null() || out_reached.is_null() {
            return -2;
        }
        let link_s = unsafe { slice::from_raw_parts(link, grid::CELLS) };
        let bc = if n_barred == 0 {
            &[]
        } else if barred_cells.is_null() || barred_masks.is_null() {
            return -3;
        } else {
            unsafe { slice::from_raw_parts(barred_cells, n_barred) }
        };
        let bm = if n_barred == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(barred_masks, n_barred) }
        };
        let sc = if n_shut == 0 {
            &[]
        } else if shut_cells.is_null() {
            return -5;
        } else {
            unsafe { slice::from_raw_parts(shut_cells, n_shut) }
        };
        let gc = unsafe { slice::from_raw_parts(goal_cells, n_goals) };
        let out = unsafe { slice::from_raw_parts_mut(out_reached, n_goals) };
        if ways::ways_reachable(
            link_s,
            bc,
            bm,
            has_fire != 0,
            sc,
            start_cell as usize,
            gc,
            out,
        ) {
            0
        } else {
            -4
        }
    })
}

/// FFI wrapper for `ring::ring_flood` (`ring.flood`).
/// Returns count of reached cells (`>= 0`), or `< 0` on error.
///
/// # Safety
/// - `link` must be valid for reads of `CELLS` `u8`s.
/// - `starts` / `shut` must be valid for `n_starts` / `n_shut` `i32`s when non-empty.
/// - `out_cells` and any non-null `out_dists` / `out_dist_p1` must be valid for writes of `CELLS`
///   `i32`s and must not alias each other or any input slice.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn samurai_ring_flood(
    link: *const u8,
    starts: *const i32,
    n_starts: usize,
    shut: *const i32,
    n_shut: usize,
    most: i32,
    out_cells: *mut i32,
    out_dists: *mut i32,
    out_dist_p1: *mut i32,
) -> i32 {
    ffi_guard(|| {
        if link.is_null() || out_cells.is_null() {
            return -1;
        }
        let link_s = unsafe { slice::from_raw_parts(link, grid::CELLS) };
        let start_s = if n_starts == 0 {
            &[]
        } else if starts.is_null() {
            return -2;
        } else {
            unsafe { slice::from_raw_parts(starts, n_starts) }
        };
        let shut_s = if n_shut == 0 {
            &[]
        } else if shut.is_null() {
            return -3;
        } else {
            unsafe { slice::from_raw_parts(shut, n_shut) }
        };
        let oc = unsafe { slice::from_raw_parts_mut(out_cells, grid::CELLS) };
        let od = if out_dists.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts_mut(out_dists, grid::CELLS) })
        };
        let odp1 = if out_dist_p1.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts_mut(out_dist_p1, grid::CELLS) })
        };
        match ring::ring_flood(link_s, start_s, shut_s, most, oc, od, odp1) {
            Some(k) => k as i32,
            None => -4,
        }
    })
}

/// FFI wrapper for `ring::ring_path` (`ring.path`).
/// Returns path length (`>= 1`), `0` if unreachable (`None`), or `< 0` on error.
///
/// # Safety
/// - `link` must be valid for reads of `CELLS` `u8`s.
/// - `starts`, `goals`, and `shut` must be valid for `n_starts`, `n_goals`, and `n_shut` `i32`s
///   when non-empty.
/// - If `out_cap > 0`, `out_path` must be valid for writes of `out_cap` `i32`s and must not alias
///   any input slice.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn samurai_ring_path(
    link: *const u8,
    starts: *const i32,
    n_starts: usize,
    goals: *const i32,
    n_goals: usize,
    shut: *const i32,
    n_shut: usize,
    out_path: *mut i32,
    out_cap: usize,
) -> i32 {
    ffi_guard(|| {
        if link.is_null() || (out_cap > 0 && out_path.is_null()) {
            return -1;
        }
        let link_s = unsafe { slice::from_raw_parts(link, grid::CELLS) };
        let start_s = if n_starts == 0 {
            &[]
        } else if starts.is_null() {
            return -2;
        } else {
            unsafe { slice::from_raw_parts(starts, n_starts) }
        };
        let goal_s = if n_goals == 0 {
            &[]
        } else if goals.is_null() {
            return -3;
        } else {
            unsafe { slice::from_raw_parts(goals, n_goals) }
        };
        let shut_s = if n_shut == 0 {
            &[]
        } else if shut.is_null() {
            return -4;
        } else {
            unsafe { slice::from_raw_parts(shut, n_shut) }
        };
        let op = if out_cap == 0 {
            &mut []
        } else {
            unsafe { slice::from_raw_parts_mut(out_path, out_cap) }
        };
        match ring::ring_path(link_s, start_s, goal_s, shut_s, op) {
            Some(k) => k as i32,
            None => -5,
        }
    })
}

/// FFI wrapper for `ring::ring_loose` (`ring.loose`).
/// Returns number of late merlons found (`0` => caller keeps original `link` untouched;
/// `> 0` => `out_link` holds relinked copy), or `< 0` on error.
///
/// # Safety
/// - `link`, `logic`, `height`, and `kind` must each be valid for reads of `CELLS` elements.
/// - If `n_passage > 0`, `passage_cells` and `passage_bits` must be valid for `n_passage` elements.
/// - `out_link` must be valid for writes of `CELLS` `u8`s and must not alias any input slice.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn samurai_ring_loose(
    link: *const u8,
    logic: *const u32,
    height: *const u8,
    kind: *const u8,
    passage_cells: *const i32,
    passage_bits: *const u8,
    n_passage: usize,
    out_link: *mut u8,
) -> i32 {
    ffi_guard(|| {
        if link.is_null()
            || logic.is_null()
            || height.is_null()
            || kind.is_null()
            || out_link.is_null()
        {
            return -1;
        }
        let link_s = unsafe { slice::from_raw_parts(link, grid::CELLS) };
        let logic_s = unsafe { slice::from_raw_parts(logic, grid::CELLS) };
        let height_s = unsafe { slice::from_raw_parts(height, grid::CELLS) };
        let kind_s = unsafe { slice::from_raw_parts(kind, grid::CELLS) };
        let pc = if n_passage == 0 {
            &[]
        } else if passage_cells.is_null() || passage_bits.is_null() {
            return -2;
        } else {
            unsafe { slice::from_raw_parts(passage_cells, n_passage) }
        };
        let pb = if n_passage == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(passage_bits, n_passage) }
        };
        let out_s = unsafe { slice::from_raw_parts_mut(out_link, grid::CELLS) };
        match ring::ring_loose(link_s, logic_s, height_s, kind_s, pc, pb, out_s) {
            Some(k) => k as i32,
            None => -3,
        }
    })
}

/// FFI wrapper for `breach::breach_cheapest` (`breach.Breach._cheapest`).
/// Returns path length (`>= 1`), `0` if unreachable, or `< 0` on error.
///
/// # Safety
/// - `link` (and `falls` if non-null) must be valid for reads of `CELLS` elements.
/// - `wet`, `gates`, and `doors` must be valid for `n_wet`, `n_gates`, and `n_doors` `i32`s when
///   non-empty.
/// - If `out_cap > 0`, `out_path` must be valid for writes of `out_cap` `i32`s and must not alias
///   any input slice.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn samurai_breach_cheapest(
    link: *const u8,
    falls: *const f64,
    start: i32,
    wet: *const i32,
    n_wet: usize,
    gates: *const i32,
    n_gates: usize,
    doors: *const i32,
    n_doors: usize,
    price: f64,
    out_path: *mut i32,
    out_cap: usize,
) -> i32 {
    ffi_guard(|| {
        if link.is_null() || start < 0 || (start as usize) >= grid::CELLS {
            return -1;
        }
        if n_doors == 0 {
            return 0;
        }
        if doors.is_null() || (out_cap > 0 && out_path.is_null()) {
            return -2;
        }
        let link_s = unsafe { slice::from_raw_parts(link, grid::CELLS) };
        let falls_opt = if falls.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(falls, grid::CELLS) })
        };
        let wet_s = if n_wet == 0 {
            &[]
        } else if wet.is_null() {
            return -3;
        } else {
            unsafe { slice::from_raw_parts(wet, n_wet) }
        };
        let gate_s = if n_gates == 0 {
            &[]
        } else if gates.is_null() {
            return -4;
        } else {
            unsafe { slice::from_raw_parts(gates, n_gates) }
        };
        let door_s = unsafe { slice::from_raw_parts(doors, n_doors) };
        let op = if out_cap == 0 {
            &mut []
        } else {
            unsafe { slice::from_raw_parts_mut(out_path, out_cap) }
        };
        match breach::breach_cheapest(
            link_s,
            falls_opt,
            start as usize,
            wet_s,
            gate_s,
            door_s,
            price,
            op,
        ) {
            Some(k) => k as i32,
            None => -5,
        }
    })
}

/// FFI wrapper for `ways::ways_spread_paths` (`ways.Ways._spread(...)[1]`).
/// Returns total path cells written (`>= 0`), or `< 0` on error / overflow.
///
/// # Safety
/// - `link` (and `back_link` if non-null) must be valid for reads of `CELLS` `u8`s.
/// - `shut_cells`, `goal_cells`, `goal_most` (if non-null) must match their declared lengths.
/// - `out_paths` (`out_cap`) and `out_offsets` (`n_goals + 1`) must be non-aliasing writable buffers.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn samurai_ways_spread_paths(
    link: *const u8,
    back_link: *const u8,
    shut_cells: *const i32,
    n_shut: usize,
    start_cell: i32,
    goal_cells: *const i32,
    goal_most: *const i32,
    n_goals: usize,
    far: i32,
    out_paths: *mut i32,
    out_cap: usize,
    out_offsets: *mut i32,
    out_lens: *mut i32,
) -> i32 {
    ffi_guard(|| {
        if link.is_null() || start_cell < 0 || (start_cell as usize) >= grid::CELLS {
            return -1;
        }
        if n_goals == 0 {
            return 0;
        }
        if out_offsets.is_null() || out_lens.is_null() {
            return -1;
        }
        let link_s = unsafe { slice::from_raw_parts(link, grid::CELLS) };
        let bl_opt = if back_link.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(back_link, grid::CELLS) })
        };
        let shut_s = if n_shut == 0 {
            &[]
        } else if shut_cells.is_null() {
            return -2;
        } else {
            unsafe { slice::from_raw_parts(shut_cells, n_shut) }
        };
        let goal_s = if goal_cells.is_null() {
            return -3;
        } else {
            unsafe { slice::from_raw_parts(goal_cells, n_goals) }
        };
        let most_opt = if goal_most.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(goal_most, n_goals) })
        };
        let op = if out_cap == 0 {
            &mut []
        } else if out_paths.is_null() {
            return -4;
        } else {
            unsafe { slice::from_raw_parts_mut(out_paths, out_cap) }
        };
        let oo = unsafe { slice::from_raw_parts_mut(out_offsets, n_goals) };
        let ol = unsafe { slice::from_raw_parts_mut(out_lens, n_goals) };
        match ways::ways_spread_paths(
            link_s,
            bl_opt,
            shut_s,
            start_cell as usize,
            goal_s,
            most_opt,
            far,
            op,
            oo,
            ol,
        ) {
            Some(k) => k as i32,
            None => -5,
        }
    })
}

/// FFI wrapper for `wave::wave_run_const_sides` (`wave._waves` with `cover.Scene.fire`).
/// Returns number of yielded steps (`>= 0`), or `< 0` on error.
///
/// # Safety
/// - Every input slice pointer must point to the declared number of initialized elements.
/// - `out_chosen`, `out_brings`, `out_lost` must each be non-aliasing writable buffers of length `>= men`.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn samurai_wave_run_const_sides(
    n_shooters: usize,
    w: usize,
    rates: *const f64,
    fewer: f64,
    step_ticks: f64,
    gold: f64,
    least: i32,
    n_offers: usize,
    max_sides: usize,
    nrs: *const i64,
    worth: *const f64,
    same: *const f64,
    blows: *const i32,
    n_sides: *const i32,
    work_steps: *const i32,
    way_lens: *const i32,
    side_bands: *const u8,
    side_has_fire: *const u8,
    men: usize,
    health: f64,
    use_per_man: u8,
    per_man: f64,
    out_chosen: *mut i32,
    out_brings: *mut f64,
    out_lost: *mut f64,
) -> i32 {
    ffi_guard(|| {
        if n_offers == 0 || men == 0 {
            return 0;
        }
        if nrs.is_null()
            || worth.is_null()
            || same.is_null()
            || blows.is_null()
            || n_sides.is_null()
            || work_steps.is_null()
            || way_lens.is_null()
            || side_has_fire.is_null()
            || out_chosen.is_null()
            || out_brings.is_null()
            || out_lost.is_null()
        {
            return -1;
        }
        let rates_len = n_shooters.saturating_mul(w);
        let rates_s = if rates_len == 0 {
            &[]
        } else if rates.is_null() {
            return -2;
        } else {
            unsafe { slice::from_raw_parts(rates, rates_len) }
        };
        let nm = n_offers.saturating_mul(max_sides);
        let sb_len = nm.saturating_mul(n_shooters);
        let sb_s = if sb_len == 0 {
            &[]
        } else if side_bands.is_null() {
            return -3;
        } else {
            unsafe { slice::from_raw_parts(side_bands, sb_len) }
        };
        let nrs_s = unsafe { slice::from_raw_parts(nrs, n_offers) };
        let worth_s = unsafe { slice::from_raw_parts(worth, n_offers) };
        let same_s = unsafe { slice::from_raw_parts(same, n_offers) };
        let blows_s = unsafe { slice::from_raw_parts(blows, n_offers) };
        let ns_s = unsafe { slice::from_raw_parts(n_sides, n_offers) };
        let ws_s = unsafe { slice::from_raw_parts(work_steps, nm) };
        let wl_s = unsafe { slice::from_raw_parts(way_lens, nm) };
        let shf_s = unsafe { slice::from_raw_parts(side_has_fire, nm) };
        let oc = unsafe { slice::from_raw_parts_mut(out_chosen, men) };
        let ob = unsafe { slice::from_raw_parts_mut(out_brings, men) };
        let ol = unsafe { slice::from_raw_parts_mut(out_lost, men) };
        match wave::wave_run_const_sides(
            n_shooters,
            w,
            rates_s,
            fewer,
            step_ticks,
            gold,
            least,
            n_offers,
            max_sides,
            nrs_s,
            worth_s,
            same_s,
            blows_s,
            ns_s,
            ws_s,
            wl_s,
            sb_s,
            shf_s,
            men,
            health,
            use_per_man != 0,
            per_man,
            oc,
            ob,
            ol,
        ) {
            Some(k) => k as i32,
            None => -4,
        }
    })
}

/// FFI wrapper for `cover::cover_tile_bands`.
/// Returns `k_active` (`>= 0`) on success, or `< 0` on error.
///
/// # Safety
/// - `level` (and `link_nz` if non-null) must each point to `CELLS` `u8`s.
/// - All slice pointers must point to the declared number of initialized elements.
/// - Output buffers must be writable, non-aliasing, and sized at least as declared.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn samurai_cover_tile_bands(
    level: *const u8,
    shows: u8,
    link_nz: *const u8,
    tile_cells: *const i32,
    n_tiles: usize,
    n_shooters: usize,
    far_sq: *const i32,
    w: usize,
    all_rates: *const f64,
    fewer: f64,
    view_ptrs: *const *const i32,
    view_lens: *const usize,
    n_views: usize,
    view_bbox_has: *const u8,
    view_vx: *const i32,
    view_vy: *const i32,
    view_reach: *const i32,
    view_sh_off: *const i32,
    exact_sh_at: *const i32,
    exact_sh_sx: *const i32,
    exact_sh_sy: *const i32,
    n_exact_sh: usize,
    def_at: *const i32,
    def_sx: *const i32,
    def_sy: *const i32,
    def_dx: *const i32,
    def_dy: *const i32,
    def_reach: *const i32,
    n_def: usize,
    out_active_ats: *mut i32,
    out_tile_bands: *mut u8,
    out_bands_cap: usize,
    out_tile_has_fire: *mut u8,
    out_tile_fire_1: *mut f64,
) -> i32 {
    ffi_guard(|| {
        if level.is_null() || far_sq.is_null() || w == 0 || w > 255 {
            return -1;
        }
        if n_tiles == 0 {
            return 0;
        }
        if tile_cells.is_null() || out_tile_has_fire.is_null() || out_tile_fire_1.is_null() {
            return -1;
        }
        if n_shooters > 0 && (all_rates.is_null() || out_active_ats.is_null()) {
            return -2;
        }
        let level_s = unsafe { slice::from_raw_parts(level, grid::CELLS) };
        let link_opt = if link_nz.is_null() {
            None
        } else {
            Some(unsafe { slice::from_raw_parts(link_nz, grid::CELLS) })
        };
        let tc_s = unsafe { slice::from_raw_parts(tile_cells, n_tiles) };
        let far_s = unsafe { slice::from_raw_parts(far_sq, w) };
        let rates_len = n_shooters.saturating_mul(w);
        let rates_s = if rates_len == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(all_rates, rates_len) }
        };

        let mut view_slices: Vec<&[i32]> = Vec::with_capacity(n_views);
        if n_views > 0 {
            if view_ptrs.is_null()
                || view_lens.is_null()
                || view_bbox_has.is_null()
                || view_vx.is_null()
                || view_vy.is_null()
                || view_reach.is_null()
            {
                return -3;
            }
            let ptrs = unsafe { slice::from_raw_parts(view_ptrs, n_views) };
            let lens = unsafe { slice::from_raw_parts(view_lens, n_views) };
            for i in 0..n_views {
                if lens[i] == 0 {
                    view_slices.push(&[]);
                } else {
                    if ptrs[i].is_null() {
                        return -3;
                    }
                    view_slices.push(unsafe { slice::from_raw_parts(ptrs[i], lens[i]) });
                }
            }
        }
        let v_has = if n_views == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(view_bbox_has, n_views) }
        };
        let v_vx = if n_views == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(view_vx, n_views) }
        };
        let v_vy = if n_views == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(view_vy, n_views) }
        };
        let v_r = if n_views == 0 {
            &[]
        } else {
            unsafe { slice::from_raw_parts(view_reach, n_views) }
        };
        let v_off = if view_sh_off.is_null() {
            if n_views == 0 {
                &[0i32][..]
            } else {
                return -3;
            }
        } else {
            unsafe { slice::from_raw_parts(view_sh_off, n_views + 1) }
        };
        let (e_at, e_sx, e_sy) = if n_exact_sh == 0 {
            (&[][..], &[][..], &[][..])
        } else if exact_sh_at.is_null() || exact_sh_sx.is_null() || exact_sh_sy.is_null() {
            return -4;
        } else {
            unsafe {
                (
                    slice::from_raw_parts(exact_sh_at, n_exact_sh),
                    slice::from_raw_parts(exact_sh_sx, n_exact_sh),
                    slice::from_raw_parts(exact_sh_sy, n_exact_sh),
                )
            }
        };
        let (d_at, d_sx, d_sy, d_dx, d_dy, d_r) = if n_def == 0 {
            (&[][..], &[][..], &[][..], &[][..], &[][..], &[][..])
        } else if def_at.is_null()
            || def_sx.is_null()
            || def_sy.is_null()
            || def_dx.is_null()
            || def_dy.is_null()
            || def_reach.is_null()
        {
            return -5;
        } else {
            unsafe {
                (
                    slice::from_raw_parts(def_at, n_def),
                    slice::from_raw_parts(def_sx, n_def),
                    slice::from_raw_parts(def_sy, n_def),
                    slice::from_raw_parts(def_dx, n_def),
                    slice::from_raw_parts(def_dy, n_def),
                    slice::from_raw_parts(def_reach, n_def),
                )
            }
        };
        let oa = if n_shooters == 0 {
            &mut [][..]
        } else {
            unsafe { slice::from_raw_parts_mut(out_active_ats, n_shooters) }
        };
        let ob = if out_bands_cap == 0 {
            &mut [][..]
        } else if out_tile_bands.is_null() {
            return -6;
        } else {
            unsafe { slice::from_raw_parts_mut(out_tile_bands, out_bands_cap) }
        };
        let ohf = unsafe { slice::from_raw_parts_mut(out_tile_has_fire, n_tiles) };
        let of1 = unsafe { slice::from_raw_parts_mut(out_tile_fire_1, n_tiles) };

        match cover::cover_tile_bands(
            level_s,
            shows,
            link_opt,
            tc_s,
            n_shooters,
            far_s,
            rates_s,
            fewer,
            &view_slices,
            v_has,
            v_vx,
            v_vy,
            v_r,
            v_off,
            e_at,
            e_sx,
            e_sy,
            d_at,
            d_sx,
            d_sy,
            d_dx,
            d_dy,
            d_r,
            oa,
            ob,
            ohf,
            of1,
        ) {
            Some(k) => k as i32,
            None => -7,
        }
    })
}

/// FFI entry point for the unified pure-Rust strategic/tactical AI brain (`mind::decide_json_str`).
///
/// Return codes:
/// - `0`: success — UTF-8 JSON written to `out_ptr`, `*out_len = bytes.len()`.
/// - `-1`: null or invalid pointer arguments.
/// - `-2`: invalid UTF-8 input.
/// - `-3`: JSON parse or mind decision error.
/// - `-4`: `out_cap < bytes.len()` — sets `*out_len = bytes.len()` so caller can reallocate and retry.
/// - `-99`: unexpected panic caught by `ffi_guard`.
///
/// # Safety
/// - `in_ptr` must be valid for reads of `in_len` bytes.
/// - `out_len` must be a valid non-null writable pointer to a `usize`.
/// - If `out_cap > 0`, `out_ptr` must be valid for writes of `out_cap` bytes and must not alias `in_ptr`.
#[cfg(feature = "ffi")]
#[unsafe(no_mangle)]
pub unsafe extern "C" fn samurai_core_decide_json(
    in_ptr: *const u8,
    in_len: usize,
    out_ptr: *mut u8,
    out_cap: usize,
    out_len: *mut usize,
) -> i32 {
    ffi_guard(|| {
        if in_ptr.is_null() || out_len.is_null() || (out_cap > 0 && out_ptr.is_null()) {
            return -1;
        }
        let in_bytes = unsafe { slice::from_raw_parts(in_ptr, in_len) };
        let Ok(in_str) = std::str::from_utf8(in_bytes) else {
            return -2;
        };
        let Ok(out_str) = mind::decide_json_str(in_str) else {
            return -3;
        };
        let out_bytes = out_str.as_bytes();
        unsafe {
            *out_len = out_bytes.len();
        }
        if out_cap < out_bytes.len() {
            return -4;
        }
        if !out_bytes.is_empty() {
            let dst = unsafe { slice::from_raw_parts_mut(out_ptr, out_bytes.len()) };
            dst.copy_from_slice(out_bytes);
        }
        0
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::grid::{BORDER, CELLS, MERLON, MOAT, OFF, WALL, cell, on_map, tile_of};

    /// Builds an open walkable rectangle `[x0..=x1] x [y0..=y1]` with optional blocked tiles.
    fn make_rect_link(
        x0: i32,
        y0: i32,
        x1: i32,
        y1: i32,
        blocked: &[(i32, i32)],
    ) -> (Vec<u8>, Vec<u32>, Vec<u8>) {
        let mut link = vec![0u8; CELLS];
        let mut logic = vec![BORDER; CELLS];
        let mut height = vec![8u8; CELLS];
        let is_blocked = |x: i32, y: i32| blocked.contains(&(x, y));
        for y in y0..=y1 {
            for x in x0..=x1 {
                let c = cell(x, y);
                if is_blocked(x, y) {
                    logic[c] = grid::ROCK;
                    continue;
                }
                logic[c] = 0x8000;
                height[c] = 8;
                let mut bits = 0u8;
                for (d, &(dx, dy)) in [
                    (0, -1),
                    (1, -1),
                    (1, 0),
                    (1, 1),
                    (0, 1),
                    (-1, 1),
                    (-1, 0),
                    (-1, -1),
                ]
                .iter()
                .enumerate()
                {
                    let nx = x + dx;
                    let ny = y + dy;
                    if nx >= x0 && nx <= x1 && ny >= y0 && ny <= y1 && !is_blocked(nx, ny) {
                        bits |= 1u8 << d;
                    }
                }
                link[c] = bits;
            }
        }
        (link, logic, height)
    }

    #[test]
    fn test_on_map_diamond_boundaries() {
        assert!(on_map(199, 0));
        assert!(on_map(200, 0));
        assert!(!on_map(198, 0));
        assert!(!on_map(201, 0));
        assert!(on_map(0, 199));
        assert!(on_map(399, 199));
        assert!(on_map(0, 200));
        assert!(on_map(399, 200));
        assert!(on_map(199, 399));
        assert!(on_map(200, 399));
        assert!(!on_map(0, 0));
        assert!(!on_map(-1, 200));
        assert!(!on_map(200, 400));
    }

    #[test]
    fn test_cover_see_radii_and_edges() {
        let mut level = vec![0u8; CELLS];
        // Center observer + map-edge observer + off-map observer
        cover::cover_see(&mut level, &[200, 0, -5], &[200, 199, 200]);
        assert_eq!(level[cell(200, 200)], 4);
        assert_eq!(level[cell(218, 200)], 4);
        assert_eq!(level[cell(219, 200)], 3);
        assert_eq!(level[cell(220, 200)], 3);
        assert_eq!(level[cell(221, 200)], 2);
        assert_eq!(level[cell(223, 200)], 2);
        assert_eq!(level[cell(224, 200)], 1);
        assert_eq!(level[cell(228, 200)], 1);
        assert_eq!(level[cell(229, 200)], 0);
        // Edge observer must not wrap onto the opposite side of the map.
        assert_eq!(level[cell(0, 199)], 4);
        assert_eq!(level[cell(399, 198)], 0);
        assert_eq!(level[cell(399, 199)], 0);
    }

    #[test]
    fn test_lines_sweep_open_and_blocked() {
        let (link, logic, height) = make_rect_link(170, 170, 230, 230, &[]);
        let mut top: Vec<i32> = height.iter().map(|&h| h as i32).collect();
        let feet = top.clone();
        let number = vec![0u16; CELLS];
        let mut out = vec![0i32; CELLS];

        // Open meadow: shooter at (200, 200), reach 15 sees all tiles with 0 < r^2 <= 225.
        let n = cover::lines_sweep(
            &top,
            &feet,
            &link,
            &number,
            &logic,
            cell(200, 200),
            15,
            &mut out,
        )
        .unwrap();
        let expected_count = (-15i32..=15)
            .flat_map(|x| (-15i32..=15).map(move |y| (x, y)))
            .filter(|&(x, y)| {
                let d2 = x * x + y * y;
                d2 > 0 && d2 <= 225
            })
            .count();
        assert_eq!(n, expected_count);

        // Place a tall wall at (205, 198..=202) -> blocks (210, 200).
        for y in 198..=202 {
            top[cell(205, y)] = 200;
        }
        let n2 = cover::lines_sweep(
            &top,
            &feet,
            &link,
            &number,
            &logic,
            cell(200, 200),
            15,
            &mut out,
        )
        .unwrap();
        assert!(!out[..n2].contains(&(cell(210, 200) as i32)));
        assert!(out[..n2].contains(&(cell(200, 210) as i32)));
    }

    #[test]
    fn test_lines_sweep_edge_no_wrap() {
        let (link, logic, height) = make_rect_link(300, 180, 399, 220, &[]);
        let top: Vec<i32> = height.iter().map(|&h| h as i32).collect();
        let feet = top.clone();
        let number = vec![0u16; CELLS];
        let mut out = vec![0i32; CELLS];
        let n = cover::lines_sweep(
            &top,
            &feet,
            &link,
            &number,
            &logic,
            cell(394, 200),
            20,
            &mut out,
        )
        .unwrap();
        assert!(n > 0);
        for &c in &out[..n] {
            let (x, _) = tile_of(c as usize);
            assert!(x >= 374, "wrapped across east edge: x={x}");
        }
    }

    #[test]
    fn test_cover_flood_and_grow_scene_and_plain() {
        // Wall of rocks at x=200 with a single gap at y=195.
        let rocks: Vec<(i32, i32)> = (180..=220)
            .filter(|&y| y != 195)
            .map(|y| (200, y))
            .collect();
        let (link, _logic, _height) = make_rect_link(180, 180, 220, 220, &rocks);
        let mut level = vec![0u8; CELLS];
        // Put high sight + shooter fire around the gap at (200, 195).
        level[cell(200, 195)] = 4;
        let mut takes_tenths = vec![0i32; CELLS];
        takes_tenths[cell(200, 195)] = 100; // 10.0 damage/tick

        let start = cell(190, 200) as i32;
        let goal = cell(210, 200) as i32;

        let mut costs = vec![0.0f64; CELLS];
        let mut before = vec![0i32; CELLS];
        let mut done = vec![0u8; CELLS];
        let mut order = vec![0i32; CELLS];
        let mut topo = vec![0i32; 2 * CELLS];

        let params = cover::FloodGrowParams {
            mode: cover::MODE_SCENE_FOOT,
            use_flood: true,
            link: &link,
            over_link: None,
            logic: None,
            height: None,
            level: Some(&level),
            takes_tenths: Some(&takes_tenths),
            fight_cells: &[],
            fight_vals: &[],
            heat_cells: &[],
            heat_vals: &[],
            drawn_slices: &[],
            falls: None,
            safe: None,
            start_cells: &[start],
            start_costs: &[0.0],
            within_box: None,
            gates: &[],
            goal_cells: &[goal],
            goal_groups: &[0],
            price: 1.0,
            pace: cover::PACE,
            share: 0.0,
            men: 1.0,
            spare: 10.0 * cover::PACE * 1.0,
            most: usize::MAX,
            far: f64::INFINITY,
        };
        let res = cover::cover_flood_and_grow(
            &params,
            &mut costs,
            &mut before,
            &mut done,
            &mut order,
            &mut topo,
        )
        .unwrap();
        assert_eq!(res.order_len, res.topo_len);
        assert!(res.topo_len > 0);
        assert_eq!(done[goal as usize], 1);
        // 10 steps to (200,195) + 10 steps to (210,200) = 20 steps, plus 10.0*16 extra fire at gap.
        let expected = 20.0 * cover::PACE + 10.0 * cover::PACE;
        assert!((costs[goal as usize] - expected).abs() < 1e-9);
        // Rock itself must be unreachable.
        assert_eq!(done[cell(200, 200)], 0);

        // Compare against pure grow (use_flood = false) for exact parity.
        let mut costs2 = vec![0.0f64; CELLS];
        let mut before2 = vec![0i32; CELLS];
        let mut done2 = vec![0u8; CELLS];
        let mut order2 = vec![0i32; CELLS];
        let mut topo2 = vec![0i32; 2 * CELLS];
        let mut params2 = params;
        params2.use_flood = false;
        let res2 = cover::cover_flood_and_grow(
            &params2,
            &mut costs2,
            &mut before2,
            &mut done2,
            &mut order2,
            &mut topo2,
        )
        .unwrap();
        assert!(res2.order_len > 0);
        assert_eq!(res.order_len, res2.order_len);
        assert_eq!(done2[goal as usize], 1);
        assert!((costs2[goal as usize] - costs[goal as usize]).abs() < 1e-12);
    }

    #[test]
    fn test_ways_reachable_straight_bfs_and_barred() {
        let rocks: Vec<(i32, i32)> = (180..=210)
            .filter(|&y| y != 195)
            .map(|y| (195, y))
            .collect();
        let (link, _, _) = make_rect_link(180, 180, 210, 210, &rocks);
        let start = cell(185, 195);
        let goals = [
            cell(185, 195) as i32, // start
            cell(190, 195) as i32, // straight
            cell(205, 205) as i32, // through gap
            cell(195, 190) as i32, // rock (unreachable)
        ];
        let mut out = [0u8; 4];
        assert!(ways::ways_reachable(
            &link,
            &[],
            &[],
            false,
            &[],
            start,
            &goals,
            &mut out
        ));
        assert_eq!(out, [1, 1, 1, 0]);

        // Bar all steps leaving the gap cell (195, 195) -> (205, 205) becomes unreachable.
        let mut out2 = [0u8; 4];
        assert!(ways::ways_reachable(
            &link,
            &[cell(195, 195) as i32],
            &[0xFF],
            false,
            &[],
            start,
            &goals,
            &mut out2
        ));
        assert_eq!(out2, [1, 1, 0, 0]);
    }

    #[test]
    fn test_ring_flood_path_and_loose() {
        let rocks = vec![(195, 194), (195, 195), (195, 196)];
        let (link, mut logic, mut height) = make_rect_link(190, 190, 200, 200, &rocks);
        let start = cell(192, 195) as i32;
        let goal = cell(198, 195) as i32;

        let mut out_cells = vec![0i32; CELLS];
        let mut out_dists = vec![0i32; CELLS];
        let mut out_dp1 = vec![0i32; CELLS];
        let k = ring::ring_flood(
            &link,
            &[start],
            &[],
            CELLS as i32,
            &mut out_cells,
            Some(&mut out_dists),
            Some(&mut out_dp1),
        )
        .unwrap();
        assert_eq!(k, 11 * 11 - 3);
        assert_eq!(out_dp1[start as usize], 1);
        assert_eq!(out_dp1[cell(195, 195)], 0);

        let mut out_path = vec![0i32; CELLS];
        let plen = ring::ring_path(&link, &[start], &[goal], &[], &mut out_path).unwrap();
        assert!(plen > 0);
        // ring.path returns [goal, ..., start].
        assert_eq!(out_path[0], goal);
        assert_eq!(out_path[plen - 1], start);
        assert_eq!((plen as i32) - 1, out_dp1[goal as usize] - 1);

        // ring_loose: no merlons -> returns 0 immediately.
        let kind = vec![0u8; CELLS];
        let mut out_link = vec![0u8; CELLS];
        assert_eq!(
            ring::ring_loose(&link, &logic, &height, &kind, &[], &[], &mut out_link).unwrap(),
            0
        );

        // Add an even merlon at (194, 192) -> (196 + 194) % 2 == 0 -> late!
        let even_c = cell(194, 192);
        let odd_c = cell(195, 192);
        logic[even_c] = WALL | MERLON;
        logic[odd_c] = WALL | MERLON;
        height[even_c] = 98;
        height[odd_c] = 98;
        // Neighboring wall at (193, 192) at same height 98 should gain step east onto even_c once MERLON is cleared.
        let wall_w = cell(193, 192);
        logic[wall_w] = WALL;
        height[wall_w] = 98;

        let late_cnt =
            ring::ring_loose(&link, &logic, &height, &kind, &[], &[], &mut out_link).unwrap();
        assert_eq!(late_cnt, 1);
        // Step east (bit 2) from wall_w onto even_c is now open, while odd_c stays closed.
        assert_ne!(out_link[wall_w] & (1 << 2), 0);
        assert_eq!(out_link[odd_c], 0);
    }

    #[test]
    fn test_breach_cheapest_finds_less_fire_moat() {
        // Two corridors from S=(190,195) to L=(200,195): north via y=191 (under fire) and south via y=199 (quiet).
        let mut blocked = Vec::new();
        for x in 191..=199 {
            for y in 192..=198 {
                blocked.push((x, y));
            }
        }
        let (mut link, mut logic, _) = make_rect_link(190, 191, 200, 199, &blocked);
        let north_moat = cell(195, 191);
        let south_moat = cell(195, 199);
        // Both moats are walkable in `dry.link` (as Breach.filled does) and marked wet.
        logic[north_moat] = MOAT;
        logic[south_moat] = MOAT;
        // Ensure east-west links across moats are present in dry link.
        let _ = (OFF[2], logic[north_moat]);
        link[north_moat] |= (1 << 2) | (1 << 6);
        link[south_moat] |= (1 << 2) | (1 << 6);

        let mut falls = vec![0.0f64; CELLS];
        falls[cell(194, 191)] = 5.0; // fire near north moat

        let mut path = vec![0i32; CELLS];
        let plen = breach::breach_cheapest(
            &link,
            Some(&falls),
            cell(190, 195),
            &[north_moat as i32, south_moat as i32],
            &[],
            &[north_moat as i32, south_moat as i32],
            0.3,
            &mut path,
        )
        .unwrap();
        assert!(plen > 0);
        assert_eq!(path[0], cell(190, 195) as i32);
        assert_eq!(path[plen - 1], south_moat as i32);
    }

    #[test]
    fn test_to_go_gates_and_most_cap_and_drawn_share() {
        let (link, _, _) = make_rect_link(190, 190, 210, 210, &[]);
        let gate = cell(195, 200) as i32;
        let goal = cell(200, 200) as i32;

        let mut costs = vec![0.0f64; CELLS];
        let mut before = vec![0i32; CELLS];
        let mut done = vec![0u8; CELLS];
        let mut order = vec![0i32; CELLS];
        let mut topo = vec![0i32; 2 * CELLS];

        // Mode TO_GO_FOOT leaves gate done == 0 (not 2) and orders cells monotonically.
        let p_togo = cover::FloodGrowParams {
            mode: cover::MODE_TO_GO_FOOT,
            use_flood: false,
            link: &link,
            over_link: None,
            logic: None,
            height: None,
            level: None,
            takes_tenths: None,
            fight_cells: &[],
            fight_vals: &[],
            heat_cells: &[],
            heat_vals: &[],
            drawn_slices: &[],
            falls: None,
            safe: None,
            start_cells: &[goal],
            start_costs: &[0.0],
            within_box: None,
            gates: &[gate],
            goal_cells: &[],
            goal_groups: &[],
            price: 0.0,
            pace: 1.0,
            share: 0.0,
            men: 1.0,
            spare: 0.0,
            most: usize::MAX,
            far: f64::INFINITY,
        };
        let r = cover::cover_flood_and_grow(
            &p_togo,
            &mut costs,
            &mut before,
            &mut done,
            &mut order,
            &mut topo,
        )
        .unwrap();
        assert_eq!(done[gate as usize], 0);
        assert_eq!(done[goal as usize], 1);
        assert_eq!(r.order_len as usize, 21 * 21 - 1);

        // Mode SCENE_FOOT with `most = 25` settles exactly 25 cells.
        let level = vec![4u8; CELLS];
        let takes_tenths = vec![42i32; CELLS]; // 2 archers (2.1 + 2.1)
        let drawn_cells = vec![cell(201, 200) as i32];
        let drawn_slices = [(drawn_cells.as_slice(), 21i32)];
        let p_drawn = cover::FloodGrowParams {
            mode: cover::MODE_SCENE_FOOT,
            use_flood: false,
            link: &link,
            over_link: None,
            logic: None,
            height: None,
            level: Some(&level),
            takes_tenths: Some(&takes_tenths),
            fight_cells: &[],
            fight_vals: &[],
            heat_cells: &[],
            heat_vals: &[],
            drawn_slices: &drawn_slices,
            falls: None,
            safe: None,
            start_cells: &[goal],
            start_costs: &[0.0],
            within_box: None,
            gates: &[],
            goal_cells: &[],
            goal_groups: &[],
            price: 0.0,
            pace: cover::PACE,
            share: 0.25,
            men: 1.0,
            spare: 0.0,
            most: 25,
            far: f64::INFINITY,
        };
        let r2 = cover::cover_flood_and_grow(
            &p_drawn,
            &mut costs,
            &mut before,
            &mut done,
            &mut order,
            &mut topo,
        )
        .unwrap();
        assert_eq!(r2.order_len, 25);
        // Stepping onto (201, 200): 1 undrawn archer (2.1) + 0.25 * 1 drawn archer (2.1) = 2.625 * 16 = 42.0
        assert!((costs[cell(201, 200)] - 42.0).abs() < 1e-12);
    }

    #[test]
    fn test_ways_hangs_up_and_down_parity() {
        let mut logic = vec![0x8000u32; CELLS];
        let mut height = vec![8u8; CELLS];
        let foot = cell(200, 200);
        let wall = cell(201, 200);
        logic[wall] = WALL;
        height[wall] = 98; // rise = +90
        // Matches test_brain_cover.py: rise=90 => 373 ticks up, 36 on top + 15 sliding down
        assert_eq!(
            grid::ways_hangs(&logic, &height, foot, wall),
            Some((373, 0))
        );
        assert_eq!(
            grid::ways_hangs(&logic, &height, wall, foot),
            Some((36, 15))
        );
        // Merlon blocks climbing up, allows climbing down
        logic[wall] = WALL | MERLON;
        assert_eq!(grid::ways_hangs(&logic, &height, foot, wall), None);
        assert_eq!(
            grid::ways_hangs(&logic, &height, wall, foot),
            Some((36, 15))
        );
    }

    #[test]
    fn test_safe_api_input_validation_never_panics() {
        // cover_see rejects undersized buffer and mismatched eye slices
        let mut short_u8 = vec![0u8; 10];
        assert!(!cover::cover_see(&mut short_u8, &[200], &[200]));
        let mut full_u8 = vec![0u8; CELLS];
        assert!(!cover::cover_see(&mut full_u8, &[200, 201], &[200]));
        assert!(cover::cover_see(&mut full_u8, &[200], &[200]));

        // lines_sweep rejects undersized slices and huge reach (no integer overflow)
        let full_i32 = vec![0i32; CELLS];
        let full_u16 = vec![0u16; CELLS];
        let full_u32 = vec![0u32; CELLS];
        let mut out = vec![0i32; CELLS];
        assert!(
            cover::lines_sweep(
                &[0i32; 10],
                &full_i32,
                &full_u8,
                &full_u16,
                &full_u32,
                cell(200, 200),
                10,
                &mut out,
            )
            .is_none()
        );
        assert!(
            cover::lines_sweep(
                &full_i32,
                &full_i32,
                &full_u8,
                &full_u16,
                &full_u32,
                cell(200, 200),
                i32::MAX,
                &mut out,
            )
            .is_none()
        );

        // aim_add_tenths rejects undersized buffer
        let mut short_tt = vec![0i32; 10];
        assert!(!cover::aim_add_tenths(&mut short_tt, &[0], 21));

        // cover_flood_and_grow rejects bad mode, missing slices, and mismatched paired slices
        let mut costs = vec![0.0f64; CELLS];
        let mut before = vec![0i32; CELLS];
        let mut done = vec![0u8; CELLS];
        let mut order = vec![0i32; CELLS];
        let mut topo = vec![0i32; 2 * CELLS];
        let base_params = cover::FloodGrowParams {
            mode: 99,
            use_flood: false,
            link: &full_u8,
            over_link: None,
            logic: None,
            height: None,
            level: None,
            takes_tenths: None,
            fight_cells: &[],
            fight_vals: &[],
            heat_cells: &[],
            heat_vals: &[],
            drawn_slices: &[],
            falls: None,
            safe: None,
            start_cells: &[cell(200, 200) as i32],
            start_costs: &[0.0],
            within_box: None,
            gates: &[],
            goal_cells: &[],
            goal_groups: &[],
            price: 1.0,
            pace: cover::PACE,
            share: 0.0,
            men: 1.0,
            spare: 0.0,
            most: usize::MAX,
            far: f64::INFINITY,
        };
        assert!(
            cover::cover_flood_and_grow(
                &base_params,
                &mut costs,
                &mut before,
                &mut done,
                &mut order,
                &mut topo,
            )
            .is_none()
        );
        // Valid mode 0 but missing level / takes_tenths
        let mut p_scene_missing = base_params;
        p_scene_missing.mode = cover::MODE_SCENE_FOOT;
        assert!(
            cover::cover_flood_and_grow(
                &p_scene_missing,
                &mut costs,
                &mut before,
                &mut done,
                &mut order,
                &mut topo,
            )
            .is_none()
        );

        // ways_reachable rejects mismatched barred lengths and safely handles rim goal cells
        let mut reached = [0u8; 2];
        assert!(!ways::ways_reachable(
            &full_u8,
            &[1, 2],
            &[0xFF],
            false,
            &[],
            cell(200, 200),
            &[0, (CELLS - 1) as i32],
            &mut reached,
        ));
        assert!(ways::ways_reachable(
            &full_u8,
            &[],
            &[],
            false,
            &[],
            cell(200, 200),
            &[0, (CELLS - 1) as i32],
            &mut reached,
        ));
        assert_eq!(reached, [0, 0]);

        // ring_loose rejects mismatched passage lengths
        let mut out_link = vec![0u8; CELLS];
        assert!(
            ring::ring_loose(
                &full_u8,
                &full_u32,
                &full_u8,
                &full_u8,
                &[cell(200, 200) as i32],
                &[],
                &mut out_link,
            )
            .is_none()
        );

        // breach_cheapest rejects undersized falls
        let mut path = vec![0i32; CELLS];
        assert!(
            breach::breach_cheapest(
                &full_u8,
                Some(&[0.0; 10]),
                cell(200, 200),
                &[],
                &[],
                &[cell(201, 200) as i32],
                0.3,
                &mut path,
            )
            .is_none()
        );
    }

    #[test]
    fn test_breach_price_zero_diamond_and_wet_shortcut_parity() {
        // 1. price = 0.0 four-node diamond: S=(200,200) -> north wet (200,199) or south dry (200,201) -> door (201,200)
        let mut link = vec![0u8; CELLS];
        let s = cell(200, 200);
        let n_wet = cell(200, 199);
        let s_dry = cell(200, 201);
        let door = cell(201, 200);
        // Connect S -> N (dir 0) and S -> S (dir 4); N -> door (dir 3 SE); S -> door (dir 1 NE)
        link[s] = (1 << 0) | (1 << 4);
        link[n_wet] = 1 << 3;
        link[s_dry] = 1 << 1;
        let mut path = vec![0i32; CELLS];
        let plen = breach::breach_cheapest(
            &link,
            None,
            s,
            &[n_wet as i32, door as i32],
            &[],
            &[door as i32],
            0.0,
            &mut path,
        )
        .unwrap();
        // Since n_wet < s_dry by cell index and both have cost 0.0, exact Dijkstra pops n_wet first!
        assert_eq!(&path[..plen], &[s as i32, n_wet as i32, door as i32]);

        // 2. price = 0.3: 1-wet + 1-dry shortcut (204*0.3 + 12*0.3 = 64.8) vs 25-step dry detour (25*12*0.3 = 90.0)
        let mut link2 = vec![0u8; CELLS];
        let start2 = cell(190, 200);
        let wet_mid = cell(191, 200);
        let land_after = cell(192, 200);
        let door2 = cell(193, 200);
        // Short wet route: (190,200) -> (191,200)[wet] -> (192,200)[dry] -> (193,200)[wet door]
        link2[start2] |= 1 << 2;
        link2[wet_mid] |= 1 << 2;
        link2[land_after] |= 1 << 2;
        // Long 25-step dry detour north around y=195..200 into land_after (192, 200)
        // Build simple chain of 25 dry cells from start2 to land_after
        let mut prev = start2;
        let detour_pts: Vec<(i32, i32)> = (1..=12)
            .map(|k| (190, 200 - k))
            .chain([(191, 188), (192, 188)])
            .chain((1..=12).map(|k| (192, 188 + k)))
            .collect();
        for &(x, y) in &detour_pts {
            let nxt = cell(x, y);
            let off = nxt as i32 - prev as i32;
            let d = OFF.iter().position(|&o| o == off).unwrap();
            link2[prev] |= 1 << d;
            prev = nxt;
        }
        assert_eq!(prev, land_after);
        let mut path2 = vec![0i32; CELLS];
        let plen2 = breach::breach_cheapest(
            &link2,
            None,
            start2,
            &[wet_mid as i32, door2 as i32],
            &[],
            &[door2 as i32],
            0.3,
            &mut path2,
        )
        .unwrap();
        // Wet shortcut (cost 61.2 + 3.6 + 61.2 = 126.0) beats 26-step dry detour (26*3.6 + 61.2 = 154.8)!
        assert_eq!(
            &path2[..plen2],
            &[
                start2 as i32,
                wet_mid as i32,
                land_after as i32,
                door2 as i32
            ]
        );
    }

    #[test]
    fn test_ways_spread_paths_and_most_cap() {
        let (link, _, _) = make_rect_link(190, 190, 210, 210, &[]);
        let start = cell(200, 200);
        let g_near = cell(203, 200) as i32;
        let g_far = cell(210, 200) as i32;
        let g_off = cell(195, 195) as i32;
        let goals = [g_near, g_far, g_off];
        let most = [100i32, 10i32, 500i32]; // g_far capped at queue order 10 -> absent (-2)
        let mut out_paths = vec![0i32; 256];
        let mut out_offsets = vec![0i32; 3];
        let mut out_lens = vec![0i32; 3];
        let total = ways::ways_spread_paths(
            &link,
            None,
            &[],
            start,
            &goals,
            Some(&most),
            800,
            &mut out_paths,
            &mut out_offsets,
            &mut out_lens,
        )
        .unwrap();
        assert!(total > 0);
        assert_eq!(out_lens[0], 4); // start -> 3 steps -> g_near
        assert_eq!(out_lens[1], -2); // exceeded most=10 queue pops -> absent
        assert!(out_lens[2] >= 2);
        let p0 = &out_paths[out_offsets[0] as usize..(out_offsets[0] + out_lens[0]) as usize];
        assert_eq!(p0[0], start as i32);
        assert_eq!(*p0.last().unwrap(), g_near);

        // With empty back_link, met goal produces -1 (found[goal] = None)
        let empty_bl = vec![0u8; CELLS];
        let mut out_offsets2 = vec![0i32; 1];
        let mut out_lens2 = vec![0i32; 1];
        let total2 = ways::ways_spread_paths(
            &link,
            Some(&empty_bl),
            &[],
            start,
            &[g_near],
            None,
            800,
            &mut out_paths,
            &mut out_offsets2,
            &mut out_lens2,
        )
        .unwrap();
        assert_eq!(total2, 0);
        assert_eq!(out_lens2[0], -1);
    }

    #[test]
    fn test_cover_tile_bands_and_wave_run_const_sides() {
        let mut level = vec![0u8; CELLS];
        let link_nz = vec![1u8; CELLS];
        let t0 = cell(200, 200) as i32;
        let t1 = cell(215, 200) as i32;
        let t2 = cell(230, 200) as i32; // unseen (level < 3)
        level[t0 as usize] = 4;
        level[t1 as usize] = 3;
        level[t2 as usize] = 2;

        // Shooter 0 (exact view hitting t0 & t1) at (200, 205), Shooter 1 (deferred r=20) at (205, 200)
        let view0 = [t0, t1, t2];
        let far_sq = [100, 225, 400, 625, 900, 1225, 2916];
        let mut all_rates = vec![0.0f64; 2 * 7];
        for b in 0..7 {
            all_rates[b] = 3.0 - 0.2 * (b as f64);
            all_rates[7 + b] = 2.0 - 0.1 * (b as f64);
        }
        let mut out_active = vec![0i32; 2];
        let mut out_bands = vec![0u8; 3 * 2];
        let mut out_hf = vec![0u8; 3];
        let mut out_f1 = vec![0.0f64; 3];
        let k = cover::cover_tile_bands(
            &level,
            3,
            Some(&link_nz),
            &[t0, t1, t2],
            2,
            &far_sq,
            &all_rates,
            0.4,
            &[&view0],
            &[1],
            &[202],
            &[207],
            &[30],
            &[0, 1],
            &[0],
            &[202],
            &[207],
            &[1],
            &[207],
            &[202],
            &[207],
            &[202],
            &[20],
            &mut out_active,
            &mut out_bands,
            &mut out_hf,
            &mut out_f1,
        )
        .unwrap();
        assert_eq!(k, 2);
        assert_eq!(&out_active[..2], &[0, 1]);
        assert_eq!(out_hf, vec![1, 1, 0]);
        assert!(out_f1[0] > 0.0 && out_f1[1] > 0.0 && out_f1[2] == 0.0);

        // Run wave_run_const_sides on 2 offers (one safe, one under fire, then reinforcement)
        let nrs = [10i64, 20i64];
        let worth = [100.0, 200.0];
        let same = [0.0, 0.0];
        let blows = [12i32, 16i32];
        let n_sides = [2i32, 2i32];
        let work_steps = [4i32, 2i32, 6i32, 3i32];
        let way_lens = [3i32, 3i32, 3i32, 3i32];
        let mut side_bands = vec![7u8; 2 * 2 * 2];
        // Offer 0 safe (band=7), Offer 1 uses t0 bands on both sides
        side_bands[4..6].copy_from_slice(&out_bands[0..2]);
        side_bands[6..8].copy_from_slice(&out_bands[0..2]);
        let side_hf = [0u8, 0u8, 1u8, 1u8];
        let mut out_chosen = vec![0i32; 4];
        let mut out_brings = vec![0.0f64; 4];
        let mut out_lost = vec![0.0f64; 4];
        let steps = wave::wave_run_const_sides(
            2,
            7,
            &all_rates,
            0.4,
            64.0,
            0.004,
            2,
            2,
            2,
            &nrs,
            &worth,
            &same,
            &blows,
            &n_sides,
            &work_steps,
            &way_lens,
            &side_bands,
            &side_hf,
            4,
            60000.0,
            false,
            0.0,
            &mut out_chosen,
            &mut out_brings,
            &mut out_lost,
        )
        .unwrap();
        assert_eq!(steps, 4);
        assert!(out_brings[3] > 200.0);
    }

    #[cfg(feature = "ffi")]
    #[test]
    fn test_ffi_decide_json_roundtrip_retry_errors_and_speed() {
        use std::ptr;
        use std::time::Instant;

        assert_eq!(samurai_core_version(), 5);

        let payload = br#"{"deterministic":true,"eco":{"gold":5000,"wood":80,"stone":40,"iron":20,"population":52,"housing":64,"free_peasants":18,"popularity":95,"has_granary":true,"has_market":true,"has_barracks":true,"has_armoury":true,"has_engineers_guild":true,"standing_woodcutters":6,"standing_iron_mines":2,"weapon_stock":[4,16,0,8,0,10,16,12],"enemy_count":2},"castle":{"uncovered_moat_tiles":120,"total_moat_tiles":120,"enemy_siege_engines":2,"gate_threat_distances":[[40,9.35],[40,2.5]]},"military":{"observed_enemy_units":[[27,12],[23,14]]},"siege":{"enemy_towers":3,"enemy_walls":35,"enemy_gatehouses":1,"own_ranged_count":20,"own_assault_melee_count":16}}"#;

        // 1. Null pointer validation -> -1
        let mut out_len = 0usize;
        let rc_null = unsafe {
            samurai_core_decide_json(ptr::null(), 10, ptr::null_mut(), 0, &mut out_len)
        };
        assert_eq!(rc_null, -1);

        // 2. Invalid UTF-8 -> -2
        let bad_utf8 = [0xFFu8, 0xFEu8];
        let rc_utf8 = unsafe {
            samurai_core_decide_json(bad_utf8.as_ptr(), bad_utf8.len(), ptr::null_mut(), 0, &mut out_len)
        };
        assert_eq!(rc_utf8, -2);

        // 3. Invalid JSON -> -3
        let bad_json = b"{broken";
        let rc_json = unsafe {
            samurai_core_decide_json(bad_json.as_ptr(), bad_json.len(), ptr::null_mut(), 0, &mut out_len)
        };
        assert_eq!(rc_json, -3);

        // 4. Too-small output buffer -> -4 with exact needed *out_len, then clean retry -> 0
        let mut tiny = [0u8; 32];
        let rc_small = unsafe {
            samurai_core_decide_json(
                payload.as_ptr(),
                payload.len(),
                tiny.as_mut_ptr(),
                tiny.len(),
                &mut out_len,
            )
        };
        assert_eq!(rc_small, -4);
        assert!(out_len > tiny.len());

        let mut buf = vec![0u8; out_len];
        let mut written = 0usize;
        let rc_ok = unsafe {
            samurai_core_decide_json(
                payload.as_ptr(),
                payload.len(),
                buf.as_mut_ptr(),
                buf.len(),
                &mut written,
            )
        };
        assert_eq!(rc_ok, 0);
        assert_eq!(written, out_len);

        let text = std::str::from_utf8(&buf[..written]).unwrap();
        let parsed = json_lite::parse(text).unwrap();
        assert_eq!(parsed.get("abi_version").and_then(json_lite::Json::as_u32), Some(5));
        assert_eq!(
            parsed
                .get_path(&["castle", "safe_to_open_gates"])
                .and_then(|a| a.get_index(0))
                .and_then(json_lite::Json::as_bool),
            Some(false)
        );
        assert_eq!(
            parsed
                .get_path(&["castle", "safe_to_open_gates"])
                .and_then(|a| a.get_index(1))
                .and_then(json_lite::Json::as_bool),
            Some(true)
        );

        // 5. Repeat call produces bit-identical bytes & fast latency
        let mut buf2 = vec![0u8; out_len + 64];
        let mut written2 = 0usize;
        let t0 = Instant::now();
        let iters = 200u32;
        for _ in 0..iters {
            let rc = unsafe {
                samurai_core_decide_json(
                    payload.as_ptr(),
                    payload.len(),
                    buf2.as_mut_ptr(),
                    buf2.len(),
                    &mut written2,
                )
            };
            assert_eq!(rc, 0);
        }
        let avg_us = t0.elapsed().as_micros() as f64 / (iters as f64);
        assert_eq!(&buf[..written], &buf2[..written2]);
        // Even in unoptimized debug builds, should be well under 5ms; in release < 0.15ms.
        assert!(avg_us < 5000.0, "unexpectedly slow FFI decision: {avg_us:.1} us");
    }
}
