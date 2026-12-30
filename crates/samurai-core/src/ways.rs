//! Compiled hot path for `ai/brain/ways.py`: `ways_reachable` (`Ways.reachable`).

use std::cell::RefCell;

use crate::grid::{CELLS, CW_OFF, DIR_GRID, LOOK_LEN, OFF, next_gen_u8, tile_of};

struct ReachScratch {
    barred_gen: Vec<u8>,
    barred_cur: u8,
    barred_mask: Vec<u8>,

    want_gen: Vec<u8>,
    want_cur: u8,

    seen_gen: Vec<u8>,
    seen_cur: u8,

    queue: Vec<u32>,
}

impl ReachScratch {
    fn new() -> Self {
        Self {
            barred_gen: vec![0; CELLS],
            barred_cur: 0,
            barred_mask: vec![0; CELLS],
            want_gen: vec![0; CELLS],
            want_cur: 0,
            seen_gen: vec![0; CELLS],
            seen_cur: 0,
            queue: Vec::with_capacity(16384),
        }
    }
}

thread_local! {
    static REACH_SCRATCH: RefCell<ReachScratch> = RefCell::new(ReachScratch::new());
}

/// Exact equivalent of the straight-line + BFS core of `ways.Ways.reachable()`.
pub fn ways_reachable(
    link: &[u8],
    barred_cells: &[i32],
    barred_masks: &[u8],
    start_cell: usize,
    goal_cells: &[i32],
    out_reached: &mut [u8],
) -> bool {
    if link.len() != CELLS || start_cell >= CELLS || out_reached.len() < goal_cells.len() {
        return false;
    }
    if goal_cells.is_empty() {
        return true;
    }

    REACH_SCRATCH.with(|cell_ref| {
        let mut guard = cell_ref.borrow_mut();
        let s = &mut *guard;

        let has_barred = !barred_cells.is_empty();
        let barred_tag = if has_barred {
            let tag = next_gen_u8(&mut s.barred_cur, &mut s.barred_gen);
            for (&c, &mask) in barred_cells.iter().zip(barred_masks.iter()) {
                let idx = c as usize;
                if idx < CELLS {
                    s.barred_gen[idx] = tag;
                    s.barred_mask[idx] = mask;
                }
            }
            tag
        } else {
            0
        };

        let want_tag = next_gen_u8(&mut s.want_cur, &mut s.want_gen);
        let seen_tag = next_gen_u8(&mut s.seen_cur, &mut s.seen_gen);

        let ReachScratch {
            barred_gen,
            barred_mask,
            want_gen,
            seen_gen,
            queue,
            ..
        } = s;

        let eff_link = |c: usize| -> u8 {
            if has_barred && barred_gen[c] == barred_tag {
                link[c] & !barred_mask[c]
            } else {
                link[c]
            }
        };

        let (sx, sy) = tile_of(start_cell);
        let mut rem_unique = 0usize;

        for (i, &z_i32) in goal_cells.iter().enumerate() {
            let z = z_i32 as usize;
            if z >= CELLS {
                out_reached[i] = 0;
                continue;
            }
            if z == start_cell {
                out_reached[i] = 1;
                continue;
            }
            let (gx, gy) = tile_of(z);
            let mut cur = start_cell;
            let mut x = sx;
            let mut y = sy;
            let mut ok = true;
            while cur != z {
                let dx = (gx > x) as i32 - (gx < x) as i32;
                let dy = (gy > y) as i32 - (gy < y) as i32;
                let d = DIR_GRID[((dx + 1) * 3 + (dy + 1)) as usize] as usize;
                if ((eff_link(cur) >> d) & 1) == 0 {
                    ok = false;
                    break;
                }
                cur = (cur as i32 + OFF[d]) as usize;
                x += dx;
                y += dy;
            }
            if ok {
                out_reached[i] = 1;
                continue;
            }

            let has_in = (eff_link((z as i32 + OFF[0]) as usize) & 16) != 0
                || (eff_link((z as i32 + OFF[1]) as usize) & 32) != 0
                || (eff_link((z as i32 + OFF[2]) as usize) & 64) != 0
                || (eff_link((z as i32 + OFF[3]) as usize) & 128) != 0
                || (eff_link((z as i32 + OFF[4]) as usize) & 1) != 0
                || (eff_link((z as i32 + OFF[5]) as usize) & 2) != 0
                || (eff_link((z as i32 + OFF[6]) as usize) & 4) != 0
                || (eff_link((z as i32 + OFF[7]) as usize) & 8) != 0;
            if has_in {
                out_reached[i] = 2;
                if want_gen[z] != want_tag {
                    want_gen[z] = want_tag;
                    rem_unique += 1;
                }
            } else {
                out_reached[i] = 0;
            }
        }

        if rem_unique == 0 {
            return true;
        }

        queue.clear();
        seen_gen[start_cell] = seen_tag;
        queue.push(start_cell as u32);
        let mut head = 0usize;

        if !has_barred {
            'bfs_open: while head < queue.len() {
                let place = queue[head] as usize;
                head += 1;
                let bits = link[place] as usize;
                let len = LOOK_LEN[bits] as usize;
                let offs = &CW_OFF[bits];
                for &off in &offs[..len] {
                    let other = (place as i32 + off) as usize;
                    if seen_gen[other] != seen_tag {
                        seen_gen[other] = seen_tag;
                        if want_gen[other] == want_tag {
                            rem_unique -= 1;
                            if rem_unique == 0 {
                                break 'bfs_open;
                            }
                        }
                        queue.push(other as u32);
                    }
                }
            }
        } else {
            'bfs_barred: while head < queue.len() {
                let place = queue[head] as usize;
                head += 1;
                let bits = if barred_gen[place] == barred_tag {
                    (link[place] & !barred_mask[place]) as usize
                } else {
                    link[place] as usize
                };
                let len = LOOK_LEN[bits] as usize;
                let offs = &CW_OFF[bits];
                for &off in &offs[..len] {
                    let other = (place as i32 + off) as usize;
                    if seen_gen[other] != seen_tag {
                        seen_gen[other] = seen_tag;
                        if want_gen[other] == want_tag {
                            rem_unique -= 1;
                            if rem_unique == 0 {
                                break 'bfs_barred;
                            }
                        }
                        queue.push(other as u32);
                    }
                }
            }
        }

        for (i, &z_i32) in goal_cells.iter().enumerate() {
            if out_reached[i] == 2 {
                let z = z_i32 as usize;
                out_reached[i] = if seen_gen[z] == seen_tag { 1 } else { 0 };
            }
        }
        true
    })
}
