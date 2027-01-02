//! Compiled hot path for `ai/brain/ways.py`: exact `ways_reachable` (`Ways.reachable`)
//! matching `_straight` + 2-pass burning-bottleneck `_spread` + `_back` with `LONGEST = 800`.

use std::cell::RefCell;

use crate::grid::{
    CELLS, CW_OFF, DIR_GRID, LONGEST, LOOK_LEN, LOOK_OFF, LOOK_SLANT, OFF, link_border_closed,
    next_gen_u8, tile_of,
};

const CROWDED: usize = 10;

struct ReachScratch {
    barred_gen: Vec<u8>,
    barred_cur: u8,
    barred_mask: Vec<u8>,

    want_gen: Vec<u8>,
    want_cur: u8,
    want_res: Vec<u8>,
    want_most: Vec<usize>,

    spread_gen: Vec<u8>,
    spread_cur: u8,
    spread_val: Vec<i32>,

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
            want_res: vec![0; CELLS],
            want_most: vec![0; CELLS],
            spread_gen: vec![0; CELLS],
            spread_cur: 0,
            spread_val: vec![0; CELLS],
            queue: Vec::with_capacity(16384),
        }
    }
}

thread_local! {
    static REACH_SCRATCH: RefCell<ReachScratch> = RefCell::new(ReachScratch::new());
}

/// Exact equivalent of `Ways._back(spread, a, z, link)` returning whether a valid backtrack exists.
#[inline]
#[allow(clippy::too_many_arguments)]
fn back_ok(
    spread_gen: &[u8],
    spread_val: &[i32],
    spread_tag: u8,
    link: &[u8],
    has_barred: bool,
    barred_gen: &[u8],
    barred_mask: &[u8],
    barred_tag: u8,
    a: usize,
    z: usize,
) -> bool {
    let mut place = z;
    let mut steps_len = 1i32;
    while place != a {
        let mut number = if spread_gen[place] == spread_tag {
            spread_val[place]
        } else {
            0
        };
        let mut best: Option<usize> = None;
        let bits = if has_barred && barred_gen[place] == barred_tag {
            (link[place] & !barred_mask[place]) as usize
        } else {
            link[place] as usize
        };
        let len = LOOK_LEN[bits] as usize;
        let offs = &CW_OFF[bits];
        for &off in &offs[..len] {
            let nbr = (place as i32 + off) as usize;
            if spread_gen[nbr] == spread_tag {
                let v = spread_val[nbr];
                if v > 0 && v < number && number <= v + 2 {
                    best = Some(nbr);
                    number = v;
                }
            }
        }
        let Some(next_place) = best else {
            return false;
        };
        if steps_len > LONGEST {
            return false;
        }
        place = next_place;
        steps_len += 1;
    }
    true
}

/// Run one `_spread` pass over `link` (optionally avoiding `shut_cells`, optional per-goal `most` limit).
#[allow(clippy::too_many_arguments)]
fn run_spread_pass(
    link: &[u8],
    has_barred: bool,
    barred_gen: &[u8],
    barred_mask: &[u8],
    barred_tag: u8,
    shut_cells: &[i32],
    use_most: bool,
    max_most: usize,
    far: i32,
    start_cell: usize,
    want_gen: &mut [u8],
    want_tag: u8,
    want_res: &mut [u8],
    want_most: &[usize],
    rem_unique: &mut usize,
    spread_gen: &mut [u8],
    spread_cur: &mut u8,
    spread_val: &mut [i32],
    queue: &mut Vec<u32>,
) {
    if *rem_unique == 0 {
        return;
    }
    let spread_tag = next_gen_u8(spread_cur, spread_gen);
    for &c_i32 in shut_cells {
        let idx = c_i32 as usize;
        if idx < CELLS {
            spread_gen[idx] = spread_tag;
            spread_val[idx] = -1;
        }
    }
    spread_gen[start_cell] = spread_tag;
    spread_val[start_cell] = 1;
    queue.clear();
    queue.push(start_cell as u32);
    let mut head = 0usize;
    let limit = if use_most { max_most } else { usize::MAX };

    while head < queue.len() && head < limit {
        let order = head;
        let place = queue[head] as usize;
        head += 1;
        if want_gen[place] == want_tag {
            if !use_most || order < want_most[place] {
                let ok = back_ok(
                    spread_gen,
                    spread_val,
                    spread_tag,
                    link,
                    has_barred,
                    barred_gen,
                    barred_mask,
                    barred_tag,
                    start_cell,
                    place,
                );
                // Mark as decided in pass 1 (even if !ok: matches `found[place] = None` in `met`).
                want_res[place] = if ok { 1 } else { 0 };
                want_gen[place] = 0;
                *rem_unique -= 1;
                if *rem_unique == 0 {
                    break;
                }
            } else {
                // `order >= most[place]`: `_spread` discards it from `left` without putting in `found`,
                // so pass 2 will retry it!
                // Wait: `_spread` checks `if not left: break`, so we track `left_this_pass` separately if needed;
                // keeping `want_gen[place] = want_tag` lets pass 2 retry it! To stop pass 1 early when all
                // active goals in pass 1 are seen, count `pass_left`? `max_most` bounds pass 1 tightly anyway,
                // and stopping only when `rem_unique == 0` is already O(max_most).
            }
        }
        let number = spread_val[place] + 1;
        if number >= far {
            break;
        }
        let bits = if has_barred && barred_gen[place] == barred_tag {
            (link[place] & !barred_mask[place]) as usize
        } else {
            link[place] as usize
        };
        let len = LOOK_LEN[bits] as usize;
        let offs = &LOOK_OFF[bits];
        let slants = &LOOK_SLANT[bits];
        for k in 0..len {
            let other = (place as i32 + offs[k]) as usize;
            if spread_gen[other] != spread_tag {
                spread_gen[other] = spread_tag;
                spread_val[other] = number + slants[k];
                queue.push(other as u32);
            }
        }
    }
}

/// Exact equivalent of `ways.Ways.reachable()`, including straight-line (`LONGEST` cap),
/// burning-bottleneck pass 1 (`shut = taken | flames`, `most`, `far = CELLS`), and fallback pass 2
/// (`shut = ()`, `far = LONGEST`) with exact `_back()`.
#[allow(clippy::too_many_arguments)]
pub fn ways_reachable(
    link: &[u8],
    barred_cells: &[i32],
    barred_masks: &[u8],
    has_fire: bool,
    shut_cells: &[i32],
    start_cell: usize,
    goal_cells: &[i32],
    out_reached: &mut [u8],
) -> bool {
    if link.len() != CELLS
        || !link_border_closed(link)
        || barred_cells.len() != barred_masks.len()
        || start_cell >= CELLS
        || out_reached.len() < goal_cells.len()
    {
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

        let ReachScratch {
            barred_gen,
            barred_mask,
            want_gen,
            want_res,
            want_most,
            spread_gen,
            spread_cur,
            spread_val,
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
        let mut max_most = 0usize;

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
            let mut ok = false;
            if !has_fire {
                let mut cur = start_cell;
                let mut x = sx;
                let mut y = sy;
                let mut steps_cost = 1i32;
                ok = true;
                while cur != z {
                    let dx = (gx > x) as i32 - (gx < x) as i32;
                    let dy = (gy > y) as i32 - (gy < y) as i32;
                    let d = DIR_GRID[((dx + 1) * 3 + (dy + 1)) as usize] as usize;
                    if ((eff_link(cur) >> d) & 1) == 0 {
                        ok = false;
                        break;
                    }
                    steps_cost += 1 + (d & 1) as i32;
                    if steps_cost >= LONGEST {
                        ok = false;
                        break;
                    }
                    cur = (cur as i32 + OFF[d]) as usize;
                    x += dx;
                    y += dy;
                }
            }
            if ok {
                out_reached[i] = 1;
                continue;
            }

            let in_step = |off: i32, bit: u8| -> bool {
                let nb = z as isize + off as isize;
                nb >= 0 && (nb as usize) < CELLS && (eff_link(nb as usize) & bit) != 0
            };
            let has_in = in_step(OFF[0], 16)
                || in_step(OFF[1], 32)
                || in_step(OFF[2], 64)
                || in_step(OFF[3], 128)
                || in_step(OFF[4], 1)
                || in_step(OFF[5], 2)
                || in_step(OFF[6], 4)
                || in_step(OFF[7], 8);
            if has_in {
                out_reached[i] = 2;
                if want_gen[z] != want_tag {
                    want_gen[z] = want_tag;
                    want_res[z] = 0;
                    if has_fire {
                        let ap = (sx - gx).abs().max((sy - gy).abs()) as usize;
                        let m = (ap + 4) * (ap + 4) * CROWDED;
                        want_most[z] = m;
                        if m > max_most {
                            max_most = m;
                        }
                    }
                    rem_unique += 1;
                }
            } else {
                out_reached[i] = 0;
            }
        }

        if rem_unique == 0 {
            return true;
        }

        if has_fire {
            run_spread_pass(
                link,
                has_barred,
                barred_gen,
                barred_mask,
                barred_tag,
                shut_cells,
                true,
                max_most,
                CELLS as i32,
                start_cell,
                want_gen,
                want_tag,
                want_res,
                want_most,
                &mut rem_unique,
                spread_gen,
                spread_cur,
                spread_val,
                queue,
            );
        }
        if rem_unique > 0 {
            run_spread_pass(
                link,
                has_barred,
                barred_gen,
                barred_mask,
                barred_tag,
                &[],
                false,
                usize::MAX,
                LONGEST,
                start_cell,
                want_gen,
                want_tag,
                want_res,
                want_most,
                &mut rem_unique,
                spread_gen,
                spread_cur,
                spread_val,
                queue,
            );
        }

        for (i, &z_i32) in goal_cells.iter().enumerate() {
            if out_reached[i] == 2 {
                out_reached[i] = want_res[z_i32 as usize];
            }
        }
        true
    })
}

/// Exact equivalent of `ways.Ways._spread(a, goals, shut, link, most, far, back)[1]`
/// (when `lost is None`). Writes reversed paths for each goal `i` into `out_paths`:
/// - `out_offsets[i]` = start index in `out_paths`
/// - `out_lens[i]` = `-2` if goal was NOT met within `most` (absent from `found` dict),
///   `-1` if goal was met within `most` but `_back` returned `None` (`found[z] = None`),
///   or `>= 1` path length in `out_paths[offset..offset + len]`.
/// Returns `Some(total_written)` or `None` on invalid input / capacity overflow.
#[allow(clippy::too_many_arguments)]
pub fn ways_spread_paths(
    link: &[u8],
    back_link: Option<&[u8]>,
    shut_cells: &[i32],
    start_cell: usize,
    goal_cells: &[i32],
    goal_most: Option<&[i32]>,
    far: i32,
    out_paths: &mut [i32],
    out_offsets: &mut [i32],
    out_lens: &mut [i32],
) -> Option<usize> {
    if link.len() != CELLS
        || !link_border_closed(link)
        || start_cell >= CELLS
        || out_offsets.len() < goal_cells.len()
        || out_lens.len() < goal_cells.len()
    {
        return None;
    }
    if let Some(bl) = back_link {
        if bl.len() != CELLS {
            return None;
        }
    }
    if let Some(gm) = goal_most {
        if gm.len() != goal_cells.len() {
            return None;
        }
    }
    let n_goals = goal_cells.len();
    if n_goals == 0 {
        return Some(0);
    }

    REACH_SCRATCH.with(|cell_ref| {
        let mut guard = cell_ref.borrow_mut();
        let s = &mut *guard;

        let want_tag = next_gen_u8(&mut s.want_cur, &mut s.want_gen);
        let spread_tag = next_gen_u8(&mut s.spread_cur, &mut s.spread_gen);

        let ReachScratch {
            want_gen,
            want_most,
            spread_gen,
            spread_val,
            queue,
            ..
        } = s;

        let use_most = goal_most.is_some();
        let mut max_most = 0usize;
        let mut rem_unique = 0usize;
        for (i, &z_i32) in goal_cells.iter().enumerate() {
            let z = z_i32 as usize;
            if z >= CELLS {
                return None;
            }
            if want_gen[z] != want_tag {
                want_gen[z] = want_tag;
                if let Some(gm) = goal_most {
                    let m = gm[i].max(0) as usize;
                    want_most[z] = m;
                    if m > max_most {
                        max_most = m;
                    }
                }
                rem_unique += 1;
            } else if let Some(gm) = goal_most {
                let m = gm[i].max(0) as usize;
                if m > want_most[z] {
                    want_most[z] = m;
                }
                if m > max_most {
                    max_most = m;
                }
            }
        }

        for &c_i32 in shut_cells {
            let idx = c_i32 as usize;
            if idx < CELLS {
                spread_gen[idx] = spread_tag;
                spread_val[idx] = -1;
            }
        }
        spread_gen[start_cell] = spread_tag;
        spread_val[start_cell] = 1;
        queue.clear();
        queue.push(start_cell as u32);
        let mut head = 0usize;
        let limit = if use_most { max_most } else { usize::MAX };

        // Backtrack immediately at the exact moment each goal is popped (matching `Ways._spread`)
        let bl = back_link.unwrap_or(link);
        // (goal_cell, Option<path_cells>) — present iff met within `most`
        let mut goal_paths: Vec<(usize, Option<Vec<i32>>)> = Vec::with_capacity(rem_unique);

        while head < queue.len() && head < limit {
            let order = head;
            let place = queue[head] as usize;
            head += 1;
            if want_gen[place] == want_tag {
                let within = !use_most || order < want_most[place];
                if within {
                    let mut tmp_path: Vec<i32> = Vec::with_capacity(128);
                    tmp_path.push(place as i32);
                    let mut cur = place;
                    let mut ok = true;
                    while cur != start_cell {
                        let mut number = if spread_gen[cur] == spread_tag {
                            spread_val[cur]
                        } else {
                            0
                        };
                        let mut best: Option<usize> = None;
                        let bits = bl[cur] as usize;
                        let len = LOOK_LEN[bits] as usize;
                        let offs = &CW_OFF[bits];
                        for &off in &offs[..len] {
                            let nbr = (cur as i32 + off) as usize;
                            if spread_gen[nbr] == spread_tag {
                                let v = spread_val[nbr];
                                if v > 0 && v < number && number <= v + 2 {
                                    best = Some(nbr);
                                    number = v;
                                }
                            }
                        }
                        let Some(next_place) = best else {
                            ok = false;
                            break;
                        };
                        if tmp_path.len() > LONGEST as usize {
                            ok = false;
                            break;
                        }
                        cur = next_place;
                        tmp_path.push(cur as i32);
                    }
                    if ok {
                        tmp_path.reverse();
                        goal_paths.push((place, Some(tmp_path)));
                    } else {
                        goal_paths.push((place, None));
                    }
                }
                want_gen[place] = 0;
                rem_unique -= 1;
                if rem_unique == 0 {
                    break;
                }
            }
            let number = spread_val[place] + 1;
            if number >= far {
                break;
            }
            let bits = link[place] as usize;
            let len = LOOK_LEN[bits] as usize;
            let offs = &LOOK_OFF[bits];
            let slants = &LOOK_SLANT[bits];
            for k in 0..len {
                let other = (place as i32 + offs[k]) as usize;
                if spread_gen[other] != spread_tag {
                    spread_gen[other] = spread_tag;
                    spread_val[other] = number + slants[k];
                    queue.push(other as u32);
                }
            }
        }

        // Pack paths in requested goal order
        let mut written = 0usize;
        for (i, &z_i32) in goal_cells.iter().enumerate() {
            let z = z_i32 as usize;
            out_offsets[i] = written as i32;
            if let Some((_, opt_path)) = goal_paths.iter().find(|(g, _)| *g == z) {
                match opt_path {
                    Some(path) => {
                        if written + path.len() > out_paths.len() {
                            return None;
                        }
                        out_paths[written..written + path.len()].copy_from_slice(path);
                        written += path.len();
                        out_lens[i] = path.len() as i32;
                    }
                    None => {
                        out_lens[i] = -1;
                    }
                }
            } else {
                out_lens[i] = -2;
            }
        }
        Some(written)
    })
}
