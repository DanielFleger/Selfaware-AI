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

struct BreachScratch {
    costs: Vec<f64>,
    before: Vec<i32>,
    flags: Vec<u8>, // Single 163 KB L2-cached byte array!
    hot_val: Vec<f64>,

    beyond_list: Vec<u32>,
    front: Vec<u32>,
    next_front: Vec<u32>,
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
    if link.len() != CELLS || !link_border_closed(link) || start >= CELLS {
        return None;
    }
    if let Some(f) = falls
        && f.len() != CELLS
    {
        return None;
    }
    if doors.is_empty() {
        return Some(0);
    }

    BREACH_SCRATCH.with(|cell_ref| {
        let mut guard = cell_ref.borrow_mut();
        let s = &mut *guard;

        s.costs.fill(f64::INFINITY);
        s.before.fill(-1);
        s.flags.fill(0);

        for &g in gates {
            let idx = g as usize;
            if idx < CELLS {
                s.flags[idx] |= BF_SHUT;
            }
        }
        if (s.flags[start] & BF_SHUT) != 0 {
            return Some(0);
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

        let BreachScratch {
            costs,
            before,
            flags,
            hot_val,
            beyond_list,
            front,
            next_front,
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

        // 1. Fast 0-fire dry BFS flood pre-pass (L2-cached single-byte `flags`).
        let free_cost = BREACH_PACE * price;
        front.clear();
        next_front.clear();
        beyond_list.clear();
        heap.clear();

        costs[start] = 0.0;
        flags[start] |= BF_FLOODED;
        front.push(start as u32);

        let link_ptr = link.as_ptr();
        let flags_ptr = flags.as_mut_ptr();
        let costs_ptr = costs.as_mut_ptr();
        let before_ptr = before.as_mut_ptr();

        let mut end = f64::INFINITY;
        let mut hit_door = false;
        if (flags[start] & BF_DOOR) != 0 {
            hit_door = true;
            end = 0.0;
        }

        let mut spent = 0.0f64;
        while !front.is_empty() {
            spent += free_cost;
            let prev_spent = spent - free_cost;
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
                    if (f & BF_WET) == 0
                        && falls.is_none_or(|fa| unsafe { *fa.as_ptr().add(there) } == 0.0)
                    {
                        unsafe {
                            *flags_ptr.add(there) = f | BF_FLOODED;
                            *costs_ptr.add(there) = spent;
                            *before_ptr.add(there) = cell_u32 as i32;
                        }
                        if (f & BF_DOOR) != 0 && (!hit_door || spent < end) {
                            hit_door = true;
                            end = spent;
                        }
                        next_front.push(there as u32);
                    } else if unsafe { *costs_ptr.add(there) } > spent {
                        let other = prev_spent + compute_step(there, flags, hot_val, falls, price);
                        if other < unsafe { *costs_ptr.add(there) } {
                            unsafe {
                                *costs_ptr.add(there) = other;
                                *before_ptr.add(there) = cell_u32 as i32;
                                if (*flags_ptr.add(there) & BF_BEYOND) == 0 {
                                    *flags_ptr.add(there) |= BF_BEYOND;
                                    beyond_list.push(there as u32);
                                }
                            }
                        }
                    }
                }
            }
            std::mem::swap(front, next_front);
        }

        // 2. Monotone Radix-Heap Dijkstra grow with single goal group [doors] and spare = 0.0.
        for &c in beyond_list.iter() {
            heap.push(costs[c as usize], c);
        }

        while let Some((cost, cell_u32)) = heap.pop_live(flags, BF_DONE | BF_SHUT, true) {
            let cell = cell_u32 as usize;
            if cost > end {
                break;
            }
            let cf = unsafe { *flags.get_unchecked(cell) };
            unsafe { *flags.get_unchecked_mut(cell) = cf | BF_DONE };
            if (cf & BF_DOOR) != 0 && (!hit_door || cost < end) {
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
                let cur_cost = unsafe { *costs_ptr.add(there) };
                if base_new >= cur_cost {
                    continue;
                }
                let new_cost = if (tf & BF_WET) == 0
                    && falls.is_none_or(|fa| unsafe { *fa.as_ptr().add(there) } == 0.0)
                {
                    base_new
                } else {
                    cost + compute_step(there, flags, hot_val, falls, price)
                };
                if new_cost < cur_cost {
                    unsafe {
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

        // 3. Pick cheapest reached door (flooded or grown), tie-breaking by (cost, x, y).
        let mut best_cell: Option<usize> = None;
        let mut best_key: (f64, i32, i32) = (f64::INFINITY, i32::MAX, i32::MAX);
        for &d_i32 in doors {
            let d = d_i32 as usize;
            if d < CELLS && (flags[d] & (BF_DONE | BF_FLOODED)) != 0 {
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
