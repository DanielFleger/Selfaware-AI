//! Compiled hot paths for `ai/brain/ring.py`:
//! - `ring_flood` (`ring.flood` for `_Walk`)
//! - `ring_path` (`ring.path` for `_Walk`)
//! - `ring_loose` (`ring.loose`)

use std::cell::RefCell;

use crate::grid::{
    AROUND, CELLS, CW_OFF, LOOK_LEN, MERLON, WIDE, compute_link_at, link_border_closed, next_gen_u8,
};

struct RingScratch {
    seen_gen: Vec<u8>,
    seen_cur: u8,
    shut_gen: Vec<u8>,
    shut_cur: u8,
    goal_gen: Vec<u8>,
    goal_cur: u8,
    clear_gen: Vec<u8>,
    clear_cur: u8,
    touch_gen: Vec<u8>,
    touch_cur: u8,
    pass_gen: Vec<u8>,
    pass_cur: u8,
    pass_bits: Vec<u8>,

    came: Vec<i32>,
    queue_cell: Vec<u32>,
    queue_dist: Vec<i32>,
    late: Vec<usize>,
}

impl RingScratch {
    fn new() -> Self {
        Self {
            seen_gen: vec![0; CELLS],
            seen_cur: 0,
            shut_gen: vec![0; CELLS],
            shut_cur: 0,
            goal_gen: vec![0; CELLS],
            goal_cur: 0,
            clear_gen: vec![0; CELLS],
            clear_cur: 0,
            touch_gen: vec![0; CELLS],
            touch_cur: 0,
            pass_gen: vec![0; CELLS],
            pass_cur: 0,
            pass_bits: vec![0; CELLS],
            came: vec![-1; CELLS],
            queue_cell: Vec::with_capacity(65536),
            queue_dist: Vec::with_capacity(65536),
            late: Vec::with_capacity(256),
        }
    }
}

thread_local! {
    static RING_SCRATCH: RefCell<RingScratch> = RefCell::new(RingScratch::new());
}

/// Exact equivalent of `ring.flood(walk(m), starts, shut, most)`.
pub fn ring_flood(
    link: &[u8],
    starts: &[i32],
    shut: &[i32],
    most: i32,
    out_cells: &mut [i32],
    mut out_dists: Option<&mut [i32]>,
    mut out_dist_p1: Option<&mut [i32]>,
) -> Option<usize> {
    if link.len() != CELLS || !link_border_closed(link) || out_cells.len() < CELLS {
        return None;
    }
    if let Some(ref d) = out_dists
        && d.len() < CELLS
    {
        return None;
    }
    if let Some(ref mut dp1) = out_dist_p1 {
        if dp1.len() != CELLS {
            return None;
        }
        dp1.fill(0);
    }
    if starts.is_empty() {
        return Some(0);
    }

    // Fast single-buffer path when caller requests `out_dist_p1` without `out_dists`:
    // `out_cells` itself serves as the FIFO queue and `dp1[c] != 0` as the visited mark!
    if out_dists.is_none()
        && let Some(dp1) = out_dist_p1.as_deref_mut()
    {
        return RING_SCRATCH.with(|cell_ref| {
            let mut guard = cell_ref.borrow_mut();
            let s = &mut *guard;
            let has_shut = !shut.is_empty();
            let shut_tag = if has_shut {
                let tag = next_gen_u8(&mut s.shut_cur, &mut s.shut_gen);
                for &c in shut {
                    let idx = c as usize;
                    if idx < CELLS {
                        s.shut_gen[idx] = tag;
                    }
                }
                tag
            } else {
                0
            };
            let shut_gen = &s.shut_gen;
            let link_ptr = link.as_ptr();
            let dp1_ptr = dp1.as_mut_ptr();
            let out_ptr = out_cells.as_mut_ptr();
            let mut count = 0usize;
            for &c_i32 in starts {
                let c = c_i32 as usize;
                if c >= CELLS {
                    continue;
                }
                if (has_shut && shut_gen[c] == shut_tag) || dp1[c] != 0 {
                    continue;
                }
                dp1[c] = 1;
                out_cells[count] = c_i32;
                count += 1;
            }
            let mut head = 0usize;
            if !has_shut {
                while head < count {
                    let c = unsafe { *out_ptr.add(head) } as usize;
                    head += 1;
                    let n = unsafe { *dp1_ptr.add(c) }; // dist(c) + 1 == next_dist
                    if n > most {
                        break;
                    }
                    let next_p1 = n + 1;
                    let bits = unsafe { *link_ptr.add(c) } as usize;
                    let len = LOOK_LEN[bits] as usize;
                    let offs = &CW_OFF[bits];
                    for &off in &offs[..len] {
                        let other = (c as i32 + off) as usize;
                        unsafe {
                            if *dp1_ptr.add(other) == 0 {
                                *dp1_ptr.add(other) = next_p1;
                                *out_ptr.add(count) = other as i32;
                                count += 1;
                            }
                        }
                    }
                }
            } else {
                let shut_ptr = shut_gen.as_ptr();
                while head < count {
                    let c = unsafe { *out_ptr.add(head) } as usize;
                    head += 1;
                    let n = unsafe { *dp1_ptr.add(c) };
                    if n > most {
                        break;
                    }
                    let next_p1 = n + 1;
                    let bits = unsafe { *link_ptr.add(c) } as usize;
                    let len = LOOK_LEN[bits] as usize;
                    let offs = &CW_OFF[bits];
                    for &off in &offs[..len] {
                        let other = (c as i32 + off) as usize;
                        unsafe {
                            if *dp1_ptr.add(other) == 0 && *shut_ptr.add(other) != shut_tag {
                                *dp1_ptr.add(other) = next_p1;
                                *out_ptr.add(count) = other as i32;
                                count += 1;
                            }
                        }
                    }
                }
            }
            Some(count)
        });
    }

    RING_SCRATCH.with(|cell_ref| {
        let mut guard = cell_ref.borrow_mut();
        let s = &mut *guard;

        let has_shut = !shut.is_empty();
        let shut_tag = if has_shut {
            let tag = next_gen_u8(&mut s.shut_cur, &mut s.shut_gen);
            for &c in shut {
                let idx = c as usize;
                if idx < CELLS {
                    s.shut_gen[idx] = tag;
                }
            }
            tag
        } else {
            0
        };
        let seen_tag = next_gen_u8(&mut s.seen_cur, &mut s.seen_gen);

        let RingScratch {
            seen_gen,
            shut_gen,
            queue_cell,
            queue_dist,
            ..
        } = s;

        queue_cell.clear();
        queue_dist.clear();

        let mut count = 0usize;
        for &c_i32 in starts {
            let c = c_i32 as usize;
            if c >= CELLS {
                continue;
            }
            if (has_shut && shut_gen[c] == shut_tag) || seen_gen[c] == seen_tag {
                continue;
            }
            seen_gen[c] = seen_tag;
            queue_cell.push(c as u32);
            queue_dist.push(0);
            out_cells[count] = c_i32;
            if let Some(d) = out_dists.as_deref_mut() {
                d[count] = 0;
            }
            if let Some(dp1) = out_dist_p1.as_deref_mut() {
                dp1[c] = 1;
            }
            count += 1;
        }

        let mut head = 0usize;
        while head < queue_cell.len() {
            let c = queue_cell[head] as usize;
            let n = queue_dist[head] + 1;
            head += 1;
            if n > most {
                break;
            }
            let bits = link[c] as usize;
            let len = LOOK_LEN[bits] as usize;
            let offs = &CW_OFF[bits];
            if !has_shut {
                for &off in &offs[..len] {
                    let other = (c as i32 + off) as usize;
                    if seen_gen[other] != seen_tag {
                        seen_gen[other] = seen_tag;
                        queue_cell.push(other as u32);
                        queue_dist.push(n);
                        out_cells[count] = other as i32;
                        if let Some(d) = out_dists.as_deref_mut() {
                            d[count] = n;
                        }
                        if let Some(dp1) = out_dist_p1.as_deref_mut() {
                            dp1[other] = n + 1;
                        }
                        count += 1;
                    }
                }
            } else {
                for &off in &offs[..len] {
                    let other = (c as i32 + off) as usize;
                    if seen_gen[other] != seen_tag && shut_gen[other] != shut_tag {
                        seen_gen[other] = seen_tag;
                        queue_cell.push(other as u32);
                        queue_dist.push(n);
                        out_cells[count] = other as i32;
                        if let Some(d) = out_dists.as_deref_mut() {
                            d[count] = n;
                        }
                        if let Some(dp1) = out_dist_p1.as_deref_mut() {
                            dp1[other] = n + 1;
                        }
                        count += 1;
                    }
                }
            }
        }
        Some(count)
    })
}

/// Exact equivalent of `ring.path(walk(m), starts, goals, shut)`.
pub fn ring_path(
    link: &[u8],
    starts: &[i32],
    goals: &[i32],
    shut: &[i32],
    out_path: &mut [i32],
) -> Option<usize> {
    if link.len() != CELLS || !link_border_closed(link) {
        return None;
    }
    if starts.is_empty() || goals.is_empty() {
        return Some(0);
    }

    RING_SCRATCH.with(|cell_ref| {
        let mut guard = cell_ref.borrow_mut();
        let s = &mut *guard;

        let goal_tag = next_gen_u8(&mut s.goal_cur, &mut s.goal_gen);
        for &g in goals {
            let idx = g as usize;
            if idx < CELLS {
                s.goal_gen[idx] = goal_tag;
            }
        }

        let has_shut = !shut.is_empty();
        let shut_tag = if has_shut {
            let tag = next_gen_u8(&mut s.shut_cur, &mut s.shut_gen);
            for &c in shut {
                let idx = c as usize;
                if idx < CELLS {
                    s.shut_gen[idx] = tag;
                }
            }
            tag
        } else {
            0
        };
        let seen_tag = next_gen_u8(&mut s.seen_cur, &mut s.seen_gen);

        let RingScratch {
            seen_gen,
            shut_gen,
            goal_gen,
            came,
            queue_cell,
            ..
        } = s;

        queue_cell.clear();
        for &c_i32 in starts {
            let c = c_i32 as usize;
            if c < CELLS && seen_gen[c] != seen_tag {
                seen_gen[c] = seen_tag;
                came[c] = -1;
                queue_cell.push(c as u32);
            }
        }

        let mut head = 0usize;
        while head < queue_cell.len() {
            let c = queue_cell[head] as usize;
            head += 1;
            if goal_gen[c] == goal_tag {
                let mut len = 0usize;
                let mut cur = c as i32;
                while cur >= 0 {
                    if len >= out_path.len() {
                        return None;
                    }
                    out_path[len] = cur;
                    len += 1;
                    cur = came[cur as usize];
                }
                return Some(len);
            }
            let bits = link[c] as usize;
            let nlen = LOOK_LEN[bits] as usize;
            let offs = &CW_OFF[bits];
            if !has_shut {
                for &off in &offs[..nlen] {
                    let other = (c as i32 + off) as usize;
                    if seen_gen[other] != seen_tag {
                        seen_gen[other] = seen_tag;
                        came[other] = c as i32;
                        queue_cell.push(other as u32);
                    }
                }
            } else {
                for &off in &offs[..nlen] {
                    let other = (c as i32 + off) as usize;
                    if seen_gen[other] != seen_tag && shut_gen[other] != shut_tag {
                        seen_gen[other] = seen_tag;
                        came[other] = c as i32;
                        queue_cell.push(other as u32);
                    }
                }
            }
        }
        Some(0)
    })
}

/// Exact equivalent of `ring.loose(m)`.
#[allow(clippy::too_many_arguments)]
pub fn ring_loose(
    link: &[u8],
    logic: &[u32],
    height: &[u8],
    kind: &[u8],
    passage_cells: &[i32],
    passage_bits: &[u8],
    out_link: &mut [u8],
) -> Option<usize> {
    if link.len() != CELLS
        || logic.len() != CELLS
        || height.len() != CELLS
        || kind.len() != CELLS
        || passage_cells.len() != passage_bits.len()
        || out_link.len() != CELLS
    {
        return None;
    }

    RING_SCRATCH.with(|cell_ref| {
        let mut guard = cell_ref.borrow_mut();
        let s = &mut *guard;
        s.late.clear();

        // 8-wide OR-reduce scan so LLVM emits SIMD vector checks across 163K u32s (~0.025 ms).
        let (chunks, rem) = logic.as_chunks::<8>();
        let base_rem = chunks.len() * 8;
        for (ci, chunk) in chunks.iter().enumerate() {
            let any = chunk[0]
                | chunk[1]
                | chunk[2]
                | chunk[3]
                | chunk[4]
                | chunk[5]
                | chunk[6]
                | chunk[7];
            if (any & MERLON) != 0 {
                let base = ci * 8;
                for (k, &lies) in chunk.iter().enumerate() {
                    if (lies & MERLON) != 0 {
                        let c = base + k;
                        if (((c % WIDE) + (c / WIDE)) & 1) == 0 {
                            s.late.push(c);
                        }
                    }
                }
            }
        }
        for (k, &lies) in rem.iter().enumerate() {
            if (lies & MERLON) != 0 {
                let c = base_rem + k;
                if (((c % WIDE) + (c / WIDE)) & 1) == 0 {
                    s.late.push(c);
                }
            }
        }

        if s.late.is_empty() {
            return Some(0);
        }

        out_link.copy_from_slice(link);

        let clear_tag = next_gen_u8(&mut s.clear_cur, &mut s.clear_gen);
        for &c in &s.late {
            s.clear_gen[c] = clear_tag;
        }

        let has_pass = !passage_cells.is_empty();
        let pass_tag = if has_pass {
            let tag = next_gen_u8(&mut s.pass_cur, &mut s.pass_gen);
            for (&c, &bits) in passage_cells.iter().zip(passage_bits.iter()) {
                let idx = c as usize;
                if idx < CELLS {
                    s.pass_gen[idx] = tag;
                    s.pass_bits[idx] = bits;
                }
            }
            tag
        } else {
            0
        };

        let touch_tag = next_gen_u8(&mut s.touch_cur, &mut s.touch_gen);

        let RingScratch {
            clear_gen,
            touch_gen,
            pass_gen,
            pass_bits,
            late,
            ..
        } = s;

        for &c in late.iter() {
            for &off in &AROUND {
                let nb_i = c as isize + off as isize;
                if nb_i < 0 || nb_i >= CELLS as isize {
                    continue;
                }
                let nb = nb_i as usize;
                if touch_gen[nb] == touch_tag {
                    continue;
                }
                touch_gen[nb] = touch_tag;
                let base_bits = compute_link_at(
                    nb,
                    |p| {
                        let raw = logic[p];
                        if clear_gen[p] == clear_tag {
                            raw & !MERLON
                        } else {
                            raw
                        }
                    },
                    height,
                    kind,
                );
                let extra = if has_pass && pass_gen[nb] == pass_tag {
                    pass_bits[nb]
                } else {
                    0
                };
                out_link[nb] = base_bits | extra;
            }
        }
        Some(late.len())
    })
}
