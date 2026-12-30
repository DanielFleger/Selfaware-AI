//! Compiled hot path for `ai/brain/breach.py`: `breach_cheapest` (`Breach._cheapest`).

use std::cell::RefCell;
use std::cmp::Ordering;

use crate::cover::RadixHeap;
use crate::grid::{CELLS, LOOK_LEN, LOOK_OFF, WIDE_I32, link_border_closed, tile_of};

pub const BREACH_PACE: f64 = 12.0;
pub const BREACH_DIG_TICKS: f64 = 4.0 * 48.0; // STROKES * STROKE = 192
pub const BREACH_NEAR: i32 = 3;

const BF_DONE: u8 = 0x01;
const BF_SHUT: u8 = 0x02;
const BF_FLOODED: u8 = 0x04;
const BF_WET: u8 = 0x08;
const BF_HOT: u8 = 0x10;
const BF_DOOR: u8 = 0x20;
const BF_BEYOND: u8 = 0x40;
const BF_SEEN: u8 = 0x80;

struct BreachScratch {
    costs: Vec<f64>,
    before: Vec<i32>,
    flags: Vec<u8>, // Single 163 KB L2-cached byte array!
    hot_val: Vec<f64>,

    beyond_list: Vec<u32>,
    front: Vec<u32>,
    next_front: Vec<u32>,
    reached: Vec<u32>,
    heap: RadixHeap,
}

impl BreachScratch {
    fn new() -> Self {
        Self {
            costs: vec![f64::INFINITY; CELLS],
            before: vec![-1; CELLS],
            flags: vec![0; CELLS],
            hot_val: vec![0.0; CELLS],
            beyond_list: Vec::with_capacity(4096),
            front: Vec::with_capacity(4096),
            next_front: Vec::with_capacity(4096),
            reached: Vec::with_capacity(65536),
            heap: RadixHeap::new(),
        }
    }
}

thread_local! {
    static BREACH_SCRATCH: RefCell<BreachScratch> = RefCell::new(BreachScratch::new());
}

/// Exact equivalent of `breach.Breach._cheapest(price)`.
#[allow(clippy::too_many_arguments)]
pub fn breach_cheapest(
    link: &[u8],
    falls: Option<&[f64]>,
    start: usize,
    wet: &[i32],
    gates: &[i32],
    doors: &[i32],
    price: f64,
    out_path: &mut [i32],
) -> Option<usize> {
    if link.len() != CELLS
        || !link_border_closed(link)
        || start >= CELLS
        || !price.is_finite()
        || price < 0.0
    {
        return None;
    }
    if let Some(f) = falls
        && f.len() != CELLS
    {
        return None;
    }
    if doors.is_empty() {
        if let Some(f) = falls
            && f.iter().any(|&v| !v.is_finite() || v < 0.0)
        {
            return None;
        }
        return Some(0);
    }

    BREACH_SCRATCH.with(|cell_ref| {
        let mut guard = cell_ref.borrow_mut();
        let s = &mut *guard;

        s.flags.fill(0);

        for &g in gates {
            let idx = g as usize;
            if idx < CELLS {
                s.flags[idx] |= BF_SHUT;
            }
        }
        for &w in wet {
            let idx = w as usize;
            if idx < CELLS {
                s.flags[idx] |= BF_WET;
            }
        }
        for &d in doors {
            let idx = d as usize;
            if idx < CELLS {
                s.flags[idx] |= BF_DOOR;
            }
        }
        // Single sequential L1-prefetched scan: validate all `falls` entries are finite & >= 0.0
        // (protecting the monotone radix heap) AND stamp `BF_HOT` on dry non-zero `falls` cells
        // so flood & Dijkstra skip 1.3 MB random `falls` reads on 0-fire tiles (`BF_HOT` on wet
        // cells remains free for caching the 7x7 max `hot_val`).
        if let Some(fa) = falls {
            let flags = &mut s.flags;
            for (c, &v) in fa.iter().enumerate() {
                if !v.is_finite() || v < 0.0 {
                    return None;
                }
                if v != 0.0 && (flags[c] & BF_WET) == 0 {
                    flags[c] |= BF_HOT;
                }
            }
        }
        if (s.flags[start] & BF_SHUT) != 0 {
            return Some(0);
        }

        let BreachScratch {
            costs,
            before,
            flags,
            hot_val,
            beyond_list,
            front,
            next_front,
            reached,
            heap,
        } = s;

        #[inline]
        fn compute_step(
            c: usize,
            flags: &mut [u8],
            hot_val: &mut [f64],
            falls: Option<&[f64]>,
            price: f64,
        ) -> f64 {
            let f = unsafe { *flags.get_unchecked(c) };
            let is_wet = (f & BF_WET) != 0;
            let ticks = if is_wet {
                BREACH_PACE + BREACH_DIG_TICKS
            } else {
                BREACH_PACE
            };
            let fire = match falls {
                None => 0.0,
                Some(fa) => {
                    if !is_wet {
                        unsafe { *fa.get_unchecked(c) }
                    } else if (f & BF_HOT) != 0 {
                        unsafe { *hot_val.get_unchecked(c) }
                    } else {
                        let mut mx = f64::NEG_INFINITY;
                        let ci = c as isize;
                        for x in -BREACH_NEAR..=BREACH_NEAR {
                            for y in -BREACH_NEAR..=BREACH_NEAR {
                                let idx = ci + x as isize + (y * WIDE_I32) as isize;
                                let v = if idx >= 0 && (idx as usize) < CELLS {
                                    unsafe { *fa.get_unchecked(idx as usize) }
                                } else {
                                    0.0
                                };
                                if v > mx {
                                    mx = v;
                                }
                            }
                        }
                        unsafe {
                            *flags.get_unchecked_mut(c) = f | BF_HOT;
                            *hot_val.get_unchecked_mut(c) = mx;
                        }
                        mx
                    }
                }
            };
            ticks * (price + fire)
        }

        // 1. Exact sorted-wave 0-fire dry BFS flood pre-pass matching `cover.flood()` + `cover.grow()`:
        //    sorted waves, `spent >= min_beyond` handoff to Dijkstra, exact `spent` (no subtraction),
        //    and `BF_DONE` stamped on finalized flood waves before Dijkstra.
        let free_cost = BREACH_PACE * price;
        front.clear();
        next_front.clear();
        beyond_list.clear();
        reached.clear();
        heap.clear();

        costs[start] = 0.0;
        before[start] = -1;
        flags[start] |= BF_FLOODED | BF_SEEN;
        front.push(start as u32);

        let link_ptr = link.as_ptr();
        let flags_ptr = flags.as_mut_ptr();
        let costs_ptr = costs.as_mut_ptr();
        let before_ptr = before.as_mut_ptr();

        let mut flood_end = f64::INFINITY;
        let mut min_beyond = f64::INFINITY;
        let mut hit_door = false;
        let mut spent = 0.0f64;

        while !front.is_empty() {
            if spent > flood_end {
                break;
            }
            if spent >= min_beyond {
                for &c in front.iter() {
                    let idx = c as usize;
                    if (flags[idx] & BF_BEYOND) == 0 {
                        flags[idx] |= BF_BEYOND;
                        beyond_list.push(c);
                    }
                }
                break;
            }
            for &c in front.iter() {
                reached.push(c);
            }
            if !hit_door {
                for &c in front.iter() {
                    if (flags[c as usize] & BF_DOOR) != 0 {
                        hit_door = true;
                        flood_end = spent;
                        break;
                    }
                }
            }
            let next_spent = spent + free_cost;
            next_front.clear();
            for &cell_u32 in front.iter() {
                let bits = unsafe { *link_ptr.add(cell_u32 as usize) } as usize;
                let len = LOOK_LEN[bits] as usize;
                let offs = &LOOK_OFF[bits];
                for &off in &offs[..len] {
                    let there = (cell_u32 as i32 + off) as usize;
                    let f = unsafe { *flags_ptr.add(there) };
                    if (f & (BF_FLOODED | BF_SHUT)) != 0 {
                        continue;
                    }
                    if (f & (BF_WET | BF_HOT)) == 0 {
                        unsafe {
                            *flags_ptr.add(there) = f | BF_FLOODED | BF_SEEN;
                            *costs_ptr.add(there) = next_spent;
                            *before_ptr.add(there) = cell_u32 as i32;
                        }
                        next_front.push(there as u32);
                    } else {
                        let cur_cost = if (f & BF_SEEN) != 0 {
                            unsafe { *costs_ptr.add(there) }
                        } else {
                            f64::INFINITY
                        };
                        if cur_cost > spent {
                            let other = spent + compute_step(there, flags, hot_val, falls, price);
                            if other < cur_cost {
                                unsafe {
                                    *costs_ptr.add(there) = other;
                                    *before_ptr.add(there) = cell_u32 as i32;
                                    let nf = *flags_ptr.add(there);
                                    if (nf & BF_BEYOND) == 0 {
                                        *flags_ptr.add(there) = nf | BF_SEEN | BF_BEYOND;
                                        beyond_list.push(there as u32);
                                    } else {
                                        *flags_ptr.add(there) = nf | BF_SEEN;
                                    }
                                }
                                if other < min_beyond {
                                    min_beyond = other;
                                }
                            }
                        }
                    }
                }
            }
            next_front.sort_unstable();
            std::mem::swap(front, next_front);
            spent = next_spent;
        }

        for &c in reached.iter() {
            flags[c as usize] |= BF_DONE;
        }

        let mut end = f64::INFINITY;
        if hit_door {
            let mut d_min = f64::INFINITY;
            for &d_i32 in doors {
                let d = d_i32 as usize;
                if d < CELLS && (flags[d] & BF_SEEN) != 0 && costs[d] < d_min {
                    d_min = costs[d];
                }
            }
            end = d_min;
        }

        // 2. Monotone Radix-Heap Dijkstra grow with single goal group [doors] and spare = 0.0.
        for &c in beyond_list.iter() {
            if (flags[c as usize] & BF_DONE) == 0 {
                heap.push(costs[c as usize], c);
            }
        }

        while let Some((cost, cell_u32)) = heap.pop_live(flags, BF_DONE | BF_SHUT, true) {
            let cell = cell_u32 as usize;
            if cost > end {
                break;
            }
            let cf = unsafe { *flags.get_unchecked(cell) };
            unsafe { *flags.get_unchecked_mut(cell) = cf | BF_DONE };
            if !hit_door && (cf & BF_DOOR) != 0 {
                hit_door = true;
                end = cost;
            }
            let base_new = cost + free_cost;
            let bits = unsafe { *link_ptr.add(cell) } as usize;
            let len = LOOK_LEN[bits] as usize;
            let offs = &LOOK_OFF[bits];
            for &off in &offs[..len] {
                let there = (cell_u32 as i32 + off) as usize;
                let tf = unsafe { *flags.get_unchecked(there) };
                if (tf & (BF_DONE | BF_SHUT)) != 0 {
                    continue;
                }
                let seen = (tf & BF_SEEN) != 0;
                let cur_cost = if seen {
                    let cc = unsafe { *costs_ptr.add(there) };
                    if base_new >= cc {
                        continue;
                    }
                    cc
                } else {
                    f64::INFINITY
                };
                let new_cost = if (tf & (BF_WET | BF_HOT)) == 0 {
                    base_new
                } else {
                    cost + compute_step(there, flags, hot_val, falls, price)
                };
                if !seen || new_cost < cur_cost {
                    unsafe {
                        *flags_ptr.add(there) |= BF_SEEN;
                        *costs_ptr.add(there) = new_cost;
                        *before_ptr.add(there) = cell_u32 as i32;
                    }
                    if new_cost <= end {
                        heap.push(new_cost, there as u32);
                    }
                }
            }
        }

        if !hit_door {
            return Some(0);
        }

        // 3. Pick cheapest reached door (`BF_DONE` only), tie-breaking by (cost, x, y).
        let mut best_cell: Option<usize> = None;
        let mut best_key: (f64, i32, i32) = (f64::INFINITY, i32::MAX, i32::MAX);
        for &d_i32 in doors {
            let d = d_i32 as usize;
            if d < CELLS && (flags[d] & BF_DONE) != 0 {
                let (dx, dy) = tile_of(d);
                let key = (costs[d], dx, dy);
                let better = match key.0.total_cmp(&best_key.0) {
                    Ordering::Less => true,
                    Ordering::Greater => false,
                    Ordering::Equal => (key.1, key.2) < (best_key.1, best_key.2),
                };
                if best_cell.is_none() || better {
                    best_cell = Some(d);
                    best_key = key;
                }
            }
        }

        let goal = match best_cell {
            Some(g) => g,
            None => return Some(0),
        };

        let mut len = 0usize;
        let mut cur = goal as i32;
        while cur >= 0 {
            if len >= out_path.len() {
                return None;
            }
            out_path[len] = cur;
            len += 1;
            cur = before[cur as usize];
        }
        out_path[..len].reverse();
        Some(len)
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::grid::cell;

    #[test]
    fn test_breach_rejects_non_finite_price_and_negative_falls() {
        let mut link = vec![0u8; CELLS];
        let s = cell(200, 200);
        let n1 = cell(201, 200);
        let door = cell(202, 200);
        link[s] = 1 << 2;
        link[n1] = (1 << 2) | (1 << 6);
        link[door] = 1 << 6;

        let mut falls = vec![0.0f64; CELLS];
        let mut out = vec![0i32; CELLS];

        for bad_price in [f64::INFINITY, f64::NEG_INFINITY, -0.1, f64::NAN] {
            assert!(
                breach_cheapest(
                    &link,
                    Some(&falls),
                    s,
                    &[door as i32],
                    &[],
                    &[door as i32],
                    bad_price,
                    &mut out,
                )
                .is_none()
            );
        }

        for bad_fall in [-1.5, f64::INFINITY, f64::NEG_INFINITY, f64::NAN] {
            falls[n1] = bad_fall;
            assert!(
                breach_cheapest(
                    &link,
                    Some(&falls),
                    s,
                    &[door as i32],
                    &[],
                    &[door as i32],
                    1.0,
                    &mut out,
                )
                .is_none()
            );
        }
        falls[n1] = 0.0;
        assert_eq!(
            breach_cheapest(
                &link,
                Some(&falls),
                s,
                &[door as i32],
                &[],
                &[door as i32],
                1.0,
                &mut out,
            ),
            Some(3)
        );
    }
}
