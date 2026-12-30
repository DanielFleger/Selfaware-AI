//! Grid constants, direction tables, and terrain linkage helpers matching `ai/brain/ways.py`.

pub const SIZE: i32 = 400;
pub const WIDE: usize = 404;
pub const WIDE_I32: i32 = 404;
pub const CELLS: usize = WIDE * WIDE; // 163_216

/// The eight steps clockwise from north: (dx, dy) -> dx + dy * WIDE.
pub const OFF: [i32; 8] = [
    -WIDE_I32,     // 0: N  (0, -1)
    1 - WIDE_I32,  // 1: NE (1, -1)
    1,             // 2: E  (1, 0)
    1 + WIDE_I32,  // 3: SE (1, 1)
    WIDE_I32,      // 4: S  (0, 1)
    -1 + WIDE_I32, // 5: SW (-1, 1)
    -1,            // 6: W  (-1, 0)
    -1 - WIDE_I32, // 7: NW (-1, -1)
];

/// Center cell plus all eight neighbors clockwise from north.
pub const AROUND: [i32; 9] = [
    0,
    -WIDE_I32,
    1 - WIDE_I32,
    1,
    1 + WIDE_I32,
    WIDE_I32,
    -1 + WIDE_I32,
    -1,
    -1 - WIDE_I32,
];

/// Game search direction order (0x00497740): W, E, N, NW, NE, S, SW, SE.
pub const ORDER: [usize; 8] = [6, 2, 0, 7, 1, 4, 5, 3];

/// `(dx + 1) * 3 + (dy + 1) -> direction index (0..8)` matching `ways._DIR_GRID`.
pub const DIR_GRID: [i8; 9] = [7, 6, 5, 0, -1, 4, 1, 2, 3];

/// Precomputed neighbor offsets in `ORDER` order (`cover.STEPS` / `ways.LOOK`).
pub const LOOK_OFF: [[i32; 8]; 256] = {
    let mut table = [[0i32; 8]; 256];
    let mut bits = 0usize;
    while bits < 256 {
        let mut idx = 0usize;
        let mut k = 0usize;
        while k < 8 {
            let d = ORDER[k];
            if ((bits >> d) & 1) != 0 {
                table[bits][idx] = OFF[d];
                idx += 1;
            }
            k += 1;
        }
        bits += 1;
    }
    table
};

/// Number of valid neighbors for each link byte in `LOOK_OFF`.
pub const LOOK_LEN: [u8; 256] = {
    let mut table = [0u8; 256];
    let mut bits = 0usize;
    while bits < 256 {
        table[bits] = (bits as u8).count_ones() as u8;
        bits += 1;
    }
    table
};

/// Diagonal penalty (`1` for diagonal, `0` for orthogonal) aligned with `LOOK_OFF`.
pub const LOOK_SLANT: [[i32; 8]; 256] = {
    let mut table = [[0i32; 8]; 256];
    let mut bits = 0usize;
    while bits < 256 {
        let mut idx = 0usize;
        let mut k = 0usize;
        while k < 8 {
            let d = ORDER[k];
            if ((bits >> d) & 1) != 0 {
                table[bits][idx] = (d & 1) as i32;
                idx += 1;
            }
            k += 1;
        }
        bits += 1;
    }
    table
};

pub const LONGEST: i32 = 800;

/// Precomputed neighbor offsets in clockwise order 0..8 (`ways.CLOCKWISE`).
pub const CW_OFF: [[i32; 8]; 256] = {
    let mut table = [[0i32; 8]; 256];
    let mut bits = 0usize;
    while bits < 256 {
        let mut idx = 0usize;
        let mut d = 0usize;
        while d < 8 {
            if ((bits >> d) & 1) != 0 {
                table[bits][idx] = OFF[d];
                idx += 1;
            }
            d += 1;
        }
        bits += 1;
    }
    table
};

// Terrain logic flags matching `ai/brain/ways.py`.
pub const SEA: u32 = 0x1;
pub const STOCK: u32 = 0x2;
pub const BORDER: u32 = 0x30;
pub const ROCK: u32 = 0x80;
pub const WALL: u32 = 0x100;
pub const BUILT: u32 = 0x400;
pub const STAIRS: u32 = 0x800;
pub const TREE: u32 = 0x1000;
pub const RIVER: u32 = 0x100000;
pub const FORD: u32 = 0x200000;
pub const MERLON: u32 = 0x400000;
pub const LADDER: u32 = 0x800000;
pub const HOPS: u32 = 0x2000000;
pub const DAIRY: u32 = 0x8000000;
pub const KEEP: u32 = 0x10000000;
pub const MOAT: u32 = 0x40000000;
pub const CLOSED: u32 =
    SEA | BORDER | ROCK | BUILT | TREE | RIVER | MERLON | HOPS | DAIRY | MOAT;
pub const CLIFF: i32 = 16;

// Assassin climbing constants matching `ai/brain/ways.py`.
const HOOK: [(i32, i32); 3] = [(70, 92), (160, 124), (256, 156)];
const UP: i32 = 3;
const REPEAT: i32 = 20;
const LIFTS: [i32; 13] = [1, 2, 3, 4, 5, 6, 7, 8, 9, 17, 18, 19, 20];
const REACHES: i32 = 35;
const START_SLIDE: i32 = 36;
const SLIDES: i32 = 4;
const LANDS: i32 = 31;

/// Returns whether `(x, y)` lies inside the 400x400 diamond map.
#[inline]
pub const fn on_map(x: i32, y: i32) -> bool {
    if y < 0 || y >= SIZE {
        return false;
    }
    let first = if y < SIZE / 2 {
        SIZE / 2 - 1 - y
    } else {
        y - SIZE / 2
    };
    let last = SIZE - 1 - first;
    x >= first && x <= last
}

/// Converts map tile `(x, y)` to flat cell index `(y + 2) * 404 + (x + 2)`.
#[inline]
pub const fn cell(x: i32, y: i32) -> usize {
    ((y + 2) as usize) * WIDE + ((x + 2) as usize)
}

/// Converts flat cell index back to map tile `(x, y)`.
#[inline]
pub const fn tile_of(place: usize) -> (i32, i32) {
    ((place % WIDE) as i32 - 2, (place / WIDE) as i32 - 2)
}

/// `ways.ROOF.get(kind, 0)`.
#[inline]
pub const fn roof_height(kind: u8) -> i32 {
    match kind {
        40 => 64,
        41 => 92,
        42 => 190,
        69 => 118,
        74 => 296,
        75 => 148,
        76 => 180,
        77 | 78 => 192,
        _ => 0,
    }
}

/// `kind in ways.CORNERS`.
#[inline]
pub const fn is_corner_building(kind: u8) -> bool {
    matches!(kind, 8 | 9 | 11 | 34 | 36 | 40..=48 | 70..=79 | 106)
}

/// Exact port of `Ways._link(place)` (`ai/brain/ways.py`), accepting a custom `logic_at` closure
/// so callers (e.g., `ring::ring_loose`) can mask bits without copying the 652 KB logic array.
#[inline]
pub fn compute_link_at<F>(place: usize, logic_at: F, height: &[u8], kind: &[u8]) -> u8
where
    F: Fn(usize) -> u32,
{
    let what = logic_at(place);
    let high = height[place] as i32 + roof_height(kind[place]);
    let mut keep = false;
    let mut wall = false;
    let mut stair = false;
    let mut ground = false;
    let mut tower = false;

    if (what & LADDER) == 0 {
        if (what & KEEP) != 0 {
            keep = true;
            tower = true;
        } else if (what & (STOCK | FORD)) != 0 {
            ground = true;
        } else if (what & STAIRS) != 0 {
            stair = true;
        } else if (what & MERLON) != 0 {
            return 0;
        } else if (what & WALL) != 0 {
            wall = true;
            tower = kind[place] != 0;
        } else if (what & CLOSED) != 0 {
            return 0;
        } else {
            ground = true;
        }
    }

    let mut steps: u8 = 0;
    let mut shut: u8 = 0;
    let mut near = [0u32; 8];

    for (d, &off) in OFF.iter().enumerate() {
        let other_i = place as isize + off as isize;
        if other_i < 0 || other_i >= CELLS as isize {
            continue;
        }
        let other = other_i as usize;
        let lies = logic_at(other);
        near[d] = lies;
        let bit = 1u8 << d;
        if (lies & FORD) == 0 {
            if (lies & STAIRS) != 0 {
                if keep {
                    continue;
                }
            } else if (lies & STOCK) != 0 {
                if keep || (lies & BUILT) != 0 {
                    continue;
                }
            } else if (lies & BUILT) != 0 {
                if is_corner_building(kind[other]) {
                    shut |= bit;
                }
                continue;
            } else if (lies & KEEP) != 0 {
                shut |= bit;
            } else if (lies & MERLON) != 0 {
                shut |= bit;
                continue;
            } else if (lies & WALL) != 0 {
                shut |= bit;
            } else if (lies & BORDER) != 0 {
                shut |= bit;
                continue;
            } else if (lies & CLOSED) != 0 {
                continue;
            }
        }
        if (lies & KEEP) != 0 {
            if !keep && !wall {
                continue;
            }
        } else if (lies & WALL) != 0 && (tower || ((wall || stair) && kind[other] != 0)) {
            // Allowed without cliff height check.
        } else if (height[other] as i32 - high).abs() > CLIFF {
            continue;
        }
        steps |= bit;
    }

    const SLANTS: [(usize, usize, usize); 4] = [(1, 0, 2), (7, 0, 6), (3, 4, 2), (5, 4, 6)];
    for (slant, one, two) in SLANTS {
        let is_closed = if ground {
            ((shut >> one) & 1) != 0
                && ((shut >> two) & 1) != 0
                && (((steps >> one) | (steps >> two)) & 1) == 0
        } else {
            (near[one] & (KEEP | WALL)) != 0
                && (near[two] & (KEEP | WALL)) != 0
                && (near[slant] & (KEEP | WALL | STOCK)) == 0
                && ((near[one] | near[two]) & STAIRS) == 0
        };
        if is_closed {
            steps &= !(1u8 << slant);
        }
    }
    steps
}

/// Exact port of `Ways.hangs(one, two)` (`ai/brain/ways.py`).
#[inline]
pub fn ways_hangs(logic: &[u32], height: &[u8], one: usize, two: usize) -> Option<(i32, i32)> {
    let lies = logic[two];
    let rise = height[two] as i32 - height[one] as i32;
    if (lies & CLOSED) != 0 || (logic[one] & MOAT) != 0 || ((lies ^ logic[one]) & WALL) == 0 {
        return None;
    }
    if (lies & WALL) == 0 {
        let down = (-rise - LANDS).div_euclid(SLIDES) + 1;
        return Some((START_SLIDE, down.max(1)));
    }
    let climb = (rise - REACHES).max(1);
    let len_lifts = LIFTS.len() as i32;
    let rounds = climb.div_euclid(len_lifts);
    let more = climb.rem_euclid(len_lifts) as usize;
    let pictures = REPEAT * rounds + if more > 0 { LIFTS[more - 1] } else { 0 };
    let hook_ticks = HOOK
        .iter()
        .find(|&&(high, _)| rise < high)
        .map(|&(_, ticks)| ticks)
        .unwrap_or(HOOK[HOOK.len() - 1].1);
    Some((hook_ticks + UP * pictures, 0))
}

/// Verifies that the 1-tile outer rim of `link` is closed (0), which guarantees every
/// step `cell + off` from any `cell` with `link[cell] != 0` stays strictly inside `0..CELLS`.
#[inline]
pub fn link_border_closed(link: &[u8]) -> bool {
    if link.len() != CELLS {
        return false;
    }
    if link[..WIDE].iter().any(|&b| b != 0) || link[CELLS - WIDE..].iter().any(|&b| b != 0) {
        return false;
    }
    for row in 1..WIDE - 1 {
        let base = row * WIDE;
        if link[base] != 0 || link[base + WIDE - 1] != 0 {
            return false;
        }
    }
    true
}

/// Advances a `u8` generation counter (163 KB L2-cached arrays), clearing `stamp` only every 255 calls.
#[inline]
pub fn next_gen_u8(cur: &mut u8, stamp: &mut [u8]) -> u8 {
    if *cur == u8::MAX {
        stamp.fill(0);
        *cur = 1;
    } else {
        *cur += 1;
    }
    *cur
}

/// Advances a generation counter, clearing `stamp` only on u32 wraparound.
#[inline]
pub fn next_gen(cur: &mut u32, stamp: &mut [u32]) -> u32 {
    if *cur == u32::MAX {
        stamp.fill(0);
        *cur = 1;
    } else {
        *cur += 1;
    }
    *cur
}
