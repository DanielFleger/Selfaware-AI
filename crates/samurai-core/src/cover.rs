//! Compiled hot paths for `ai/brain/cover.py`:
//! - `cover_see` (`Scene._see`)
//! - `lines_sweep` (`Lines._sweep`)
//! - `aim_add_tenths` (maintaining flat shooter DPS array in `Aim.set`)
//! - `cover_flood_and_grow` (`cover.flood()` + `cover.grow()` for `Scene.tree`, `Scene.to_go`,
//!   `Plain.tree`, `Plain.branches`)

use std::cell::RefCell;
use std::collections::HashMap;
use std::sync::OnceLock;

use crate::grid::{
    CELLS, KEEP, LOOK_LEN, LOOK_OFF, SIZE, WIDE, WIDE_I32, link_border_closed, on_map, ways_hangs,
};

pub const EYE: i32 = 30;
pub const BREAST: i32 = 26;
pub const STEEP: i32 = 54;
pub const PACE: f64 = 16.0;
pub const SEEN_RADII: [i32; 4] = [28, 23, 20, 18];
pub const SURELY: [f64; 5] = [0.0, 0.2, 0.4, 0.65, 1.0];

// Mode tags for `cover_flood_and_grow`.
pub const MODE_SCENE_FOOT: i32 = 0;
pub const MODE_PLAIN: i32 = 1;
pub const MODE_TO_GO_FOOT: i32 = 2;
pub const MODE_SCENE_CLIMBS: i32 = 3;
pub const MODE_TO_GO_CLIMBS: i32 = 4;

// Single-byte L2-resident cell state flags for flood + Dijkstra.
const F_DONE: u8 = 0x01;
const F_SHUT: u8 = 0x02;
const F_FLOODED: u8 = 0x04;
const F_FIGHT: u8 = 0x08;
const F_HEAT: u8 = 0x10;
const F_DRAWN: u8 = 0x20;
const F_BEYOND: u8 = 0x40;
const F_GOAL: u8 = 0x80;

/// Distance metric matching `cover.distance(across, down)`.
#[inline]
pub fn sight_distance(across: i32, down: i32) -> f64 {
    let longer = across.max(down);
    let shorter = across.min(down);
    if longer == 0 {
        0.0
    } else {
        longer as f64 + 0.4 * ((shorter * shorter) as f64) / (longer as f64)
    }
}

struct SightLevel {
    level: u8,
    margin: i32,
    fast_spans: Vec<(isize, usize)>, // (rel_start, span_len)
    spans: Vec<(i32, i32)>,          // (down, aside)
}

static SIGHT_LEVELS: OnceLock<[SightLevel; 4]> = OnceLock::new();

fn sight_levels() -> &'static [SightLevel; 4] {
    SIGHT_LEVELS.get_or_init(|| {
        std::array::from_fn(|idx| {
            let tiles = SEEN_RADII[idx];
            let mut spans = Vec::with_capacity((2 * tiles + 1) as usize);
            let mut fast_spans = Vec::with_capacity((2 * tiles + 1) as usize);
            let mut margin = 0i32;
            for down in -tiles..=tiles {
                let mut aside = 0i32;
                while sight_distance(aside + 1, down.abs()) <= tiles as f64 {
                    aside += 1;
                }
                margin = margin.max(down.abs()).max(aside);
                spans.push((down, aside));
                fast_spans.push(((down * WIDE_I32 - aside) as isize, (2 * aside + 1) as usize));
            }
            SightLevel {
                level: (idx + 1) as u8,
                margin,
                fast_spans,
                spans,
            }
        })
    })
}

thread_local! {
    static SEE_EYES: RefCell<Vec<(i32, i32)>> = RefCell::new(Vec::with_capacity(128));
}

/// Exact equivalent of `cover.Scene._see(eyes)`.
/// Stamps sight-certainty levels 1..=4 into `level_buf` (in-place, without clearing existing bytes).
/// Returns `false` if `level_buf.len() != CELLS` or `eye_x.len() != eye_y.len()`.
pub fn cover_see(level_buf: &mut [u8], eye_x: &[i32], eye_y: &[i32]) -> bool {
    if level_buf.len() != CELLS || eye_x.len() != eye_y.len() {
        return false;
    }
    let n = eye_x.len();
    if n == 0 {
        return true;
    }
    SEE_EYES.with(|cell_ref| {
        let mut eyes = cell_ref.borrow_mut();
        eyes.clear();
        for i in 0..n {
            let x = eye_x[i];
            let y = eye_y[i];
            if on_map(x, y) {
                eyes.push((y + 2, x + 2));
            }
        }
        if eyes.is_empty() {
            return;
        }
        eyes.sort_unstable();
        eyes.dedup();

        let buf_ptr = level_buf.as_mut_ptr();
        for spec in sight_levels() {
            let lvl = spec.level;
            let margin = spec.margin;
            let limit = WIDE_I32 - margin;
            for &(row, middle) in eyes.iter() {
                if row >= margin && row < limit && middle >= margin && middle < limit {
                    let base = ((row as usize) * WIDE + (middle as usize)) as isize;
                    for &(rel_start, span) in &spec.fast_spans {
                        // SAFETY: `margin <= row < WIDE - margin` and `margin <= middle < WIDE - margin`
                        // guarantees `0 <= base + rel_start` and `base + rel_start + span <= CELLS`.
                        unsafe {
                            std::ptr::write_bytes(buf_ptr.offset(base + rel_start), lvl, span);
                        }
                    }
                } else {
                    for &(down, aside) in &spec.spans {
                        let r = row + down;
                        if (0..WIDE_I32).contains(&r) {
                            let first = (middle - aside).max(0);
                            let end = (middle + aside + 1).min(WIDE_I32);
                            if first < end {
                                let begin = (r as usize) * WIDE + first as usize;
                                let span = (end - first) as usize;
                                unsafe {
                                    std::ptr::write_bytes(buf_ptr.add(begin), lvl, span);
                                }
                            }
                        }
                    }
                }
            }
        }
    });
    true
}

/// One precomputed entry in `cover.fan(reach)`.
#[derive(Clone, Copy)]
struct FanEntry {
    x: i16,
    y: i16,
    off: i32,
    before: u32,
    back: i32,
    ring: i32,
}

fn build_fan(reach: i32) -> Vec<FanEntry> {
    if reach <= 0 || reach > SIZE {
        return Vec::new();
    }
    let reach_sq = reach * reach;
    let side_len = (2 * reach + 1) as usize;
    let mut grid_idx = vec![0u32; side_len * side_len];
    let to_grid =
        |x: i32, y: i32| -> usize { ((x + reach) as usize) * side_len + (y + reach) as usize };
    grid_idx[to_grid(0, 0)] = 0;

    let mut found = Vec::with_capacity(((std::f64::consts::PI * reach_sq as f64) as usize) + 64);
    for ring in 1..=reach {
        for x in -ring..=ring {
            for y in -ring..=ring {
                if x.abs().max(y.abs()) != ring {
                    continue;
                }
                if x * x + y * y > reach_sq {
                    continue;
                }
                let bx = (((x.abs() * (ring - 1)) as f64 / (ring as f64) + 0.5) as i32)
                    * if x > 0 { 1 } else { -1 };
                let by = (((y.abs() * (ring - 1)) as f64 / (ring as f64) + 0.5) as i32)
                    * if y > 0 { 1 } else { -1 };
                let before = grid_idx[to_grid(bx, by)];
                let back = if y.abs() <= x.abs() {
                    if x > 0 { 1 } else { -1 }
                } else if y > 0 {
                    WIDE_I32
                } else {
                    -WIDE_I32
                };
                let num = (found.len() + 1) as u32;
                grid_idx[to_grid(x, y)] = num;
                found.push(FanEntry {
                    x: x as i16,
                    y: y as i16,
                    off: y * WIDE_I32 + x,
                    before,
                    back,
                    ring,
                });
            }
        }
    }
    found
}

struct SweepScratch {
    fans: HashMap<i32, Vec<FanEntry>>,
    steep: Vec<f64>,
    over: Vec<f64>,
}

impl SweepScratch {
    fn new() -> Self {
        Self {
            fans: HashMap::new(),
            steep: Vec::new(),
            over: Vec::new(),
        }
    }
}

thread_local! {
    static SWEEP_SCRATCH: RefCell<SweepScratch> = RefCell::new(SweepScratch::new());
}

/// Exact equivalent of `cover.Lines._sweep(fan(reach), cell, reach)`.
/// Writes visible cells into `out_cells` and returns the number of cells written.
#[allow(clippy::too_many_arguments)]
pub fn lines_sweep(
    top: &[i32],
    feet: &[i32],
    link: &[u8],
    number: &[u16],
    logic: &[u32],
    cell: usize,
    reach: i32,
    out_cells: &mut [i32],
) -> Option<usize> {
    if top.len() != CELLS
        || feet.len() != CELLS
        || link.len() != CELLS
        || number.len() != CELLS
        || logic.len() != CELLS
        || cell >= CELLS
        || reach > SIZE
    {
        return None;
    }
    if reach <= 0 {
        return Some(0);
    }
    SWEEP_SCRATCH.with(|scratch_cell| {
        let mut s = scratch_cell.borrow_mut();
        let fan_len = s
            .fans
            .entry(reach)
            .or_insert_with(|| build_fan(reach))
            .len();
        if out_cells.len() < fan_len {
            return None;
        }
        s.steep.clear();
        s.steep.resize(fan_len + 1, f64::NEG_INFINITY);
        s.over.clear();
        s.over.resize(fan_len + 1, f64::NEG_INFINITY);

        let SweepScratch { fans, steep, over } = &mut *s;
        let fan = &fans[&reach];

        let at_x = (cell % WIDE) as i32;
        let at_y = (cell / WIDE) as i32;
        let edge =
            !(at_x >= reach && at_x < WIDE_I32 - reach && at_y >= reach && at_y < WIDE_I32 - reach);
        let stands = feet[cell] + EYE;
        let own = number[cell];
        let eye = if (logic[cell] & KEEP) != 0 {
            stands + 10
        } else {
            stands
        };

        let mut count = 0usize;
        if !edge {
            for (idx, entry) in fan.iter().enumerate() {
                let num = idx + 1;
                let there = (cell as i32 + entry.off) as usize;
                let mut most = steep[entry.before as usize];
                let mut high = over[entry.before as usize];
                let ring_f = entry.ring as f64;
                if link[there] != 0 {
                    let man = feet[there] + BREAST;
                    let line = (man - eye) as f64 / ring_f;
                    let visible = line >= most
                        || (line >= high
                            && man + STEEP < stands
                            && !((entry.ring > 2
                                && top[(there as i32 - entry.back) as usize] > man)
                                || (entry.ring > 3
                                    && top[(there as i32 - 2 * entry.back) as usize] > man)
                                || (entry.ring > 4
                                    && top[(there as i32 - 3 * entry.back) as usize] > man)));
                    if visible {
                        out_cells[count] = there as i32;
                        count += 1;
                    }
                }
                if own == 0 || number[there] != own {
                    let line = (top[there] - eye) as f64 / ring_f;
                    if line > most {
                        most = line;
                    }
                    if line > high && entry.ring > 12 {
                        high = line;
                    }
                }
                steep[num] = most;
                over[num] = high;
            }
        } else {
            for (idx, entry) in fan.iter().enumerate() {
                let nx = at_x + entry.x as i32;
                let ny = at_y + entry.y as i32;
                if !(0..WIDE_I32).contains(&nx) || !(0..WIDE_I32).contains(&ny) {
                    continue;
                }
                let num = idx + 1;
                let there = (cell as i32 + entry.off) as usize;
                let mut most = steep[entry.before as usize];
                let mut high = over[entry.before as usize];
                let ring_f = entry.ring as f64;
                if link[there] != 0 {
                    let man = feet[there] + BREAST;
                    let line = (man - eye) as f64 / ring_f;
                    let visible = line >= most
                        || (line >= high
                            && man + STEEP < stands
                            && !((entry.ring > 2
                                && top[(there as i32 - entry.back) as usize] > man)
                                || (entry.ring > 3
                                    && top[(there as i32 - 2 * entry.back) as usize] > man)
                                || (entry.ring > 4
                                    && top[(there as i32 - 3 * entry.back) as usize] > man)));
                    if visible {
                        out_cells[count] = there as i32;
                        count += 1;
                    }
                }
                if own == 0 || number[there] != own {
                    let line = (top[there] - eye) as f64 / ring_f;
                    if line > most {
                        most = line;
                    }
                    if line > high && entry.ring > 12 {
                        high = line;
                    }
                }
                steep[num] = most;
                over[num] = high;
            }
        }
        Some(count)
    })
}

/// Adds `delta` to `takes_tenths[c]` for every valid `c` in `cells`.
/// Returns `false` if `takes_tenths.len() != CELLS`.
pub fn aim_add_tenths(takes_tenths: &mut [i32], cells: &[i32], delta: i32) -> bool {
    if takes_tenths.len() != CELLS {
        return false;
    }
    for &c in cells {
        let idx = c as usize;
        if idx < CELLS {
            takes_tenths[idx] += delta;
        }
    }
    true
}

/// Heap element storing IEEE-754 `u64` bits (monotone for `>= 0.0` floats) + cell index.
#[derive(Clone, Copy)]
pub(crate) struct HeapNode {
    pub bits: u64,
    pub cell: u32,
}

impl HeapNode {
    #[inline]
    pub fn new(cost: f64, cell: u32) -> Self {
        let bits = if cost == 0.0 { 0u64 } else { cost.to_bits() };
        Self { bits, cell }
    }

    #[inline]
    pub fn cost(self) -> f64 {
        f64::from_bits(self.bits)
    }
}

/// Monotone IEEE-754 `f64` 65-bucket Radix Heap for O(1) push / amortized O(1) pop Dijkstra.
///
/// Uses single-pass live compaction during bucket redistribution and O(1) LIFO drain for equal-cost
/// bucket 0 when `tie_break_cell` is false (`most >= CELLS`), falling back to exact min-cell
/// tie-breaking only when `most < CELLS`.
pub(crate) struct RadixHeap {
    buckets: Box<[Vec<HeapNode>; 65]>,
    mask: u64, // bit (b - 1) set iff !buckets[b].is_empty() for b in 1..=64
    last_bits: u64,
    b0_sorted: bool,
    temp: Vec<HeapNode>,
}

impl RadixHeap {
    pub fn new() -> Self {
        let buckets: Vec<Vec<HeapNode>> = (0..65).map(|_| Vec::new()).collect();
        let boxed: Box<[Vec<HeapNode>; 65]> = buckets.into_boxed_slice().try_into().ok().unwrap();
        Self {
            buckets: boxed,
            mask: 0,
            last_bits: 0,
            b0_sorted: true,
            temp: Vec::with_capacity(1024),
        }
    }

    #[inline]
    pub fn clear(&mut self) {
        self.buckets[0].clear();
        let mut m = self.mask;
        while m != 0 {
            let bit = m.trailing_zeros() as usize;
            self.buckets[bit + 1].clear();
            m &= m - 1;
        }
        self.mask = 0;
        self.last_bits = 0;
        self.b0_sorted = true;
    }

    #[inline]
    fn bucket_of(bits: u64, last_bits: u64) -> usize {
        let diff = bits ^ last_bits;
        if diff == 0 {
            0
        } else {
            64 - diff.leading_zeros() as usize
        }
    }

    #[inline]
    pub fn push(&mut self, cost: f64, cell: u32) {
        let node = HeapNode::new(cost, cell);
        debug_assert!(node.bits >= self.last_bits);
        let b = Self::bucket_of(node.bits, self.last_bits);
        self.buckets[b].push(node);
        if b > 0 {
            self.mask |= 1u64 << (b - 1);
        } else if self.buckets[0].len() > 1 {
            self.b0_sorted = false;
        }
    }

    /// Pops the minimum `(cost, cell)` whose `(flags[cell] & skip_mask) == 0`, pruning stale
    /// nodes in a single pass during bucket redistribution so dead duplicates are never re-bucketed.
    /// When `tie_break_cell` is true, sorts equal-cost bucket 0 descending by `cell` once (O(k log k))
    /// so every pop is O(1) while matching Python `heapq`'s exact `(cost, cell)` tie-breaking.
    #[inline]
    pub fn pop_live(
        &mut self,
        flags: &[u8],
        skip_mask: u8,
        tie_break_cell: bool,
    ) -> Option<(f64, u32)> {
        loop {
            if !self.buckets[0].is_empty() {
                if tie_break_cell && !self.b0_sorted {
                    self.buckets[0].sort_unstable_by_key(|a| std::cmp::Reverse(a.cell));
                    self.b0_sorted = true;
                }
                while let Some(node) = self.buckets[0].pop() {
                    if (unsafe { *flags.get_unchecked(node.cell as usize) } & skip_mask) == 0 {
                        return Some((node.cost(), node.cell));
                    }
                }
                self.b0_sorted = true;
            }

            if self.mask == 0 {
                return None;
            }
            let bit = self.mask.trailing_zeros() as usize;
            let b = bit + 1;
            self.mask &= !(1u64 << bit);

            std::mem::swap(&mut self.temp, &mut self.buckets[b]);
            let mut min_bits = u64::MAX;
            let mut live_len = 0usize;
            for i in 0..self.temp.len() {
                let node = unsafe { *self.temp.get_unchecked(i) };
                if (unsafe { *flags.get_unchecked(node.cell as usize) } & skip_mask) == 0 {
                    if node.bits < min_bits {
                        min_bits = node.bits;
                    }
                    unsafe {
                        *self.temp.get_unchecked_mut(live_len) = node;
                    }
                    live_len += 1;
                }
            }
            if live_len == 0 {
                self.temp.clear();
                continue;
            }
            self.last_bits = min_bits;
            for &node in &self.temp[..live_len] {
                let nb = Self::bucket_of(node.bits, min_bits);
                self.buckets[nb].push(node);
                if nb > 0 {
                    self.mask |= 1u64 << (nb - 1);
                }
            }
            self.b0_sorted = self.buckets[0].len() <= 1;
            self.temp.clear();
        }
    }
}

/// Thread-local L2-cache-friendly scratch buffers for `cover_flood_and_grow`.
struct TreeScratch {
    flags: Vec<u8>, // Single 163 KB byte array replacing 5x 652 KB generation arrays!
    fight_val: Vec<f64>,
    heat_val: Vec<f64>,
    drawn_val: Vec<i32>,
    goal_head: Vec<i32>,
    goal_edges: Vec<(usize, i32)>,
    goal_groups: Vec<Vec<usize>>,
    group_done: Vec<bool>,

    beyond_list: Vec<u32>,
    front: Vec<u32>,
    next_front: Vec<u32>,
    reached: Vec<i32>,
    popped: Vec<i32>,
    heap: RadixHeap,
}

impl TreeScratch {
    fn new() -> Self {
        Self {
            flags: vec![0; CELLS],
            fight_val: vec![0.0; CELLS],
            heat_val: vec![0.0; CELLS],
            drawn_val: vec![0; CELLS],
            goal_head: vec![-1; CELLS],
            goal_edges: Vec::new(),
            goal_groups: Vec::new(),
            group_done: Vec::new(),
            beyond_list: Vec::with_capacity(4096),
            front: Vec::with_capacity(4096),
            next_front: Vec::with_capacity(4096),
            reached: Vec::with_capacity(65536),
            popped: Vec::with_capacity(65536),
            heap: RadixHeap::new(),
        }
    }
}

thread_local! {
    static TREE_SCRATCH: RefCell<TreeScratch> = RefCell::new(TreeScratch::new());
}

/// Parameters for `cover_flood_and_grow`.
pub struct FloodGrowParams<'a> {
    pub mode: i32,
    pub use_flood: bool,
    pub link: &'a [u8],
    pub over_link: Option<&'a [u8]>,
    pub logic: Option<&'a [u32]>,
    pub height: Option<&'a [u8]>,
    pub level: Option<&'a [u8]>,
    pub takes_tenths: Option<&'a [i32]>,
    pub fight_cells: &'a [i32],
    pub fight_vals: &'a [f64],
    pub heat_cells: &'a [i32],
    pub heat_vals: &'a [f64],
    pub drawn_slices: &'a [(&'a [i32], i32)],
    pub falls: Option<&'a [f64]>,
    pub safe: Option<&'a [u8]>,
    pub start_cells: &'a [i32],
    pub start_costs: &'a [f64],
    pub within_box: Option<(i32, i32, i32, i32)>,
    pub gates: &'a [i32],
    pub goal_cells: &'a [i32],
    pub goal_groups: &'a [i32],
    pub price: f64,
    pub pace: f64,
    pub share: f64,
    pub men: f64,
    pub spare: f64,
    pub most: usize,
    pub far: f64,
}

/// Output summary of `cover_flood_and_grow`.
pub struct FloodGrowOut {
    pub order_len: i32,
    pub topo_len: i32,
}

/// Exact equivalent of `cover.flood()` + `cover.grow()` across `Scene.tree()`, `Scene.to_go()`,
/// `Plain.tree()`, and `Plain.branches()`.
pub fn cover_flood_and_grow(
    p: &FloodGrowParams<'_>,
    out_costs: &mut [f64],
    out_before: &mut [i32],
    out_done: &mut [u8],
    out_order: &mut [i32],
    out_topo: &mut [i32],
) -> Option<FloodGrowOut> {
    if !matches!(
        p.mode,
        MODE_SCENE_FOOT | MODE_PLAIN | MODE_TO_GO_FOOT | MODE_SCENE_CLIMBS | MODE_TO_GO_CLIMBS
    ) || p.fight_cells.len() != p.fight_vals.len()
        || p.heat_cells.len() != p.heat_vals.len()
        || p.start_cells.len() != p.start_costs.len()
        || p.goal_cells.len() != p.goal_groups.len()
        || p.link.len() != CELLS
        || !link_border_closed(p.link)
        || out_costs.len() != CELLS
        || out_before.len() != CELLS
        || out_done.len() != CELLS
        || out_order.len() < CELLS
        || out_topo.len() < 2 * CELLS
        || !p.price.is_finite()
        || p.price < 0.0
        || !p.pace.is_finite()
        || p.pace < 0.0
        || !p.share.is_finite()
        || p.share < 0.0
        || !p.men.is_finite()
        || p.men < 0.0
        || !p.spare.is_finite()
        || p.spare < 0.0
        || p.far.is_nan()
    {
        return None;
    }

    match p.mode {
        MODE_SCENE_FOOT => {
            if !p.level.is_some_and(|s| s.len() == CELLS)
                || !p
                    .takes_tenths
                    .is_some_and(|s| s.len() == CELLS && s.iter().all(|&t| t >= 0))
            {
                return None;
            }
        }
        MODE_PLAIN => {
            if !p
                .falls
                .is_some_and(|s| s.len() == CELLS && s.iter().all(|&v| v.is_finite() && v >= 0.0))
            {
                return None;
            }
            if p.use_flood && !p.safe.is_some_and(|s| s.len() == CELLS) {
                return None;
            }
            if let Some(s) = p.safe
                && s.len() != CELLS
            {
                return None;
            }
        }
        MODE_SCENE_CLIMBS => {
            if !p.level.is_some_and(|s| s.len() == CELLS)
                || !p
                    .takes_tenths
                    .is_some_and(|s| s.len() == CELLS && s.iter().all(|&t| t >= 0))
                || !p.logic.is_some_and(|s| s.len() == CELLS)
                || !p.height.is_some_and(|s| s.len() == CELLS)
            {
                return None;
            }
            if let Some(ov) = p.over_link
                && (ov.len() != CELLS || !link_border_closed(ov))
            {
                return None;
            }
        }
        MODE_TO_GO_CLIMBS => {
            if !p.logic.is_some_and(|s| s.len() == CELLS)
                || !p.height.is_some_and(|s| s.len() == CELLS)
            {
                return None;
            }
            if let Some(ov) = p.over_link
                && (ov.len() != CELLS || !link_border_closed(ov))
            {
                return None;
            }
        }
        MODE_TO_GO_FOOT => {}
        _ => return None,
    }

    if p.start_costs.iter().any(|&c| !c.is_finite() || c < 0.0)
        || p.fight_vals.iter().any(|&v| !v.is_finite() || v < 0.0)
        || p.heat_vals.iter().any(|&v| !v.is_finite() || v < 0.0)
        || p.drawn_slices.iter().any(|&(_, t)| t < 0)
    {
        return None;
    }

    // 1. Initialize output arrays.
    out_costs.fill(f64::INFINITY);
    out_before.fill(-1);

    // Fast path: Mode 2 = Scene.to_go(goal, climbs=False) -> pure unweighted BFS directly on `out_done`.
    if p.mode == MODE_TO_GO_FOOT {
        out_done.fill(0);
        for &g in p.gates {
            let idx = g as usize;
            if idx < CELLS {
                out_done[idx] = 2;
            }
        }
        return TREE_SCRATCH.with(|cell_ref| {
            let mut guard = cell_ref.borrow_mut();
            let TreeScratch {
                front,
                next_front,
                reached,
                ..
            } = &mut *guard;
            front.clear();
            reached.clear();
            let link = p.link;
            if let Some(&start_i32) = p.start_cells.first() {
                let start = start_i32 as usize;
                if start < CELLS {
                    out_costs[start] = 0.0;
                    out_done[start] = 1;
                    front.push(start as u32);
                    reached.push(start as i32);
                    let mut spent = 0.0f64;
                    let link_ptr = link.as_ptr();
                    let done_ptr = out_done.as_mut_ptr();
                    let costs_ptr = out_costs.as_mut_ptr();
                    let before_ptr = out_before.as_mut_ptr();
                    while !front.is_empty() {
                        spent += 1.0;
                        next_front.clear();
                        for &cell_u32 in front.iter() {
                            let bits = unsafe { *link_ptr.add(cell_u32 as usize) } as usize;
                            let len = LOOK_LEN[bits] as usize;
                            let offs = &LOOK_OFF[bits];
                            for &off in &offs[..len] {
                                let there = (cell_u32 as i32 + off) as usize;
                                unsafe {
                                    if *done_ptr.add(there) == 0 {
                                        *done_ptr.add(there) = 1;
                                        *costs_ptr.add(there) = spent;
                                        *before_ptr.add(there) = cell_u32 as i32;
                                        next_front.push(there as u32);
                                    }
                                }
                            }
                        }
                        next_front.sort_unstable();
                        for &there_u32 in next_front.iter() {
                            reached.push(there_u32 as i32);
                        }
                        std::mem::swap(front, next_front);
                    }
                }
            }
            for &g in p.gates {
                let idx = g as usize;
                if idx < CELLS && out_done[idx] == 2 {
                    out_done[idx] = 0;
                }
            }
            let n = reached.len();
            out_order[..n].copy_from_slice(reached);
            out_topo[..n].copy_from_slice(reached);
            Some(FloodGrowOut {
                order_len: n as i32,
                topo_len: n as i32,
            })
        });
    }

    if let Some((lx, ly, hx, hy)) = p.within_box {
        out_done.fill(2);
        let low_x = lx.max(0);
        let high_x = hx.min(WIDE_I32 - 5);
        let low_y = ly.max(0);
        let high_y = hy.min(WIDE_I32 - 5);
        if high_x >= low_x && high_y >= low_y {
            let span = (high_x - low_x + 1) as usize;
            for y in low_y..=high_y {
                let first = ((y + 2) as usize) * WIDE + ((low_x + 2) as usize);
                out_done[first..first + span].fill(0);
            }
        }
    } else {
        out_done.fill(0);
    }
    for &g in p.gates {
        let idx = g as usize;
        if idx < CELLS {
            out_done[idx] = 2;
        }
    }

    TREE_SCRATCH.with(|cell_ref| {
        let mut guard = cell_ref.borrow_mut();
        let s = &mut *guard;

        // Copy `out_done` (0 or 2 = F_SHUT) directly into our single 163 KB L2-cached `flags` array!
        s.flags.copy_from_slice(out_done);

        // Stamp sparse scene flags directly into `flags` (O(nnz), ZERO 652 KB arrays!).
        for (&c, &v) in p.fight_cells.iter().zip(p.fight_vals.iter()) {
            let idx = c as usize;
            if idx < CELLS {
                s.flags[idx] |= F_FIGHT;
                s.fight_val[idx] = v;
            }
        }
        for (&c, &v) in p.heat_cells.iter().zip(p.heat_vals.iter()) {
            let idx = c as usize;
            if idx < CELLS {
                s.flags[idx] |= F_HEAT;
                s.heat_val[idx] = v;
            }
        }
        for &(cells, tenths) in p.drawn_slices {
            for &c in cells {
                let idx = c as usize;
                if idx < CELLS {
                    if (s.flags[idx] & F_DRAWN) == 0 {
                        s.flags[idx] |= F_DRAWN;
                        s.drawn_val[idx] = tenths;
                    } else {
                        s.drawn_val[idx] += tenths;
                    }
                }
            }
        }

        // Build compact goal-group map stamped into `F_GOAL`.
        s.goal_edges.clear();
        s.goal_groups.clear();
        s.group_done.clear();
        let mut left_groups = 0usize;
        if !p.goal_cells.is_empty() {
            let mut dense_map: HashMap<i32, usize> = HashMap::new();
            for (&c_i32, &gid) in p.goal_cells.iter().zip(p.goal_groups.iter()) {
                let c = c_i32 as usize;
                if c >= CELLS || gid < 0 {
                    continue;
                }
                let dense_g = *dense_map.entry(gid).or_insert_with(|| {
                    let new_g = s.goal_groups.len();
                    s.goal_groups.push(Vec::new());
                    s.group_done.push(false);
                    new_g
                });
                s.goal_groups[dense_g].push(c);
                let prev_head = if (s.flags[c] & F_GOAL) != 0 {
                    s.goal_head[c]
                } else {
                    s.flags[c] |= F_GOAL;
                    -1
                };
                let edge_idx = s.goal_edges.len() as i32;
                s.goal_edges.push((dense_g, prev_head));
                s.goal_head[c] = edge_idx;
            }
            left_groups = s.goal_groups.len();
        }

        let TreeScratch {
            flags,
            fight_val,
            heat_val,
            drawn_val,
            goal_head,
            goal_edges,
            goal_groups,
            group_done,
            beyond_list,
            front,
            next_front,
            reached,
            popped,
            heap,
        } = &mut *s;

        let link = p.link;
        let level_slice = p.level.unwrap_or(&[]);
        let takes_slice = p.takes_tenths.unwrap_or(&[]);
        let falls_slice = p.falls.unwrap_or(&[]);
        let safe_slice = p.safe.unwrap_or(&[]);
        let price = p.price;
        let pace = p.pace;
        let share = p.share;
        let men = p.men;

        #[inline]
        fn mark_goals(
            c: usize,
            goal_head: &[i32],
            goal_edges: &[(usize, i32)],
            group_done: &mut [bool],
            left_groups: &mut usize,
        ) {
            let mut e = goal_head[c];
            while e >= 0 {
                let (g, nxt) = goal_edges[e as usize];
                if !group_done[g] {
                    group_done[g] = true;
                    *left_groups -= 1;
                }
                e = nxt;
            }
        }

        let scene_tick = |c: usize, f: u8| -> f64 {
            let mut harm = if (f & F_FIGHT) != 0 {
                fight_val[c]
            } else {
                0.0
            };
            if (f & F_HEAT) != 0 {
                harm += men * heat_val[c];
            }
            let seen = level_slice[c];
            if seen != 0
                && let Some(&sure) = SURELY.get(seen as usize)
            {
                let total_t = takes_slice[c];
                let take = if (f & F_DRAWN) != 0 {
                    let d_t = drawn_val[c];
                    (((total_t - d_t).max(0)) as f64) / 10.0 + share * ((d_t as f64) / 10.0)
                } else {
                    (total_t as f64) / 10.0
                };
                harm += sure * take;
            }
            price + harm
        };

        front.clear();
        next_front.clear();
        reached.clear();
        popped.clear();
        heap.clear();
        beyond_list.clear();

        let did_flood = p.use_flood
            && p.start_cells.len() == 1
            && p.most == usize::MAX
            && p.start_costs[0] == 0.0
            && (p.mode == MODE_SCENE_FOOT || p.mode == MODE_PLAIN)
            && (p.start_cells[0] as usize) < CELLS;
        let mut grow_end = p.far;

        // 2. Specialized 0-harm BFS flood pre-pass matching `cover.flood()` exactly:
        //    sorted waves, `spent >= min_beyond` handoff to Dijkstra, and `F_DONE` before `grow()`.
        if did_flood {
            let start = p.start_cells[0] as usize;
            let free_cost = if p.mode == MODE_SCENE_FOOT {
                PACE * price
            } else {
                pace * price
            };

            out_costs[start] = 0.0;
            flags[start] |= F_FLOODED;
            front.push(start as u32);

            let mut flood_end = f64::INFINITY;
            let mut min_beyond = f64::INFINITY;
            let mut spent = 0.0f64;

            if p.mode == MODE_SCENE_FOOT {
                let link_ptr = link.as_ptr();
                let flags_ptr = flags.as_mut_ptr();
                let level_ptr = level_slice.as_ptr();
                let costs_ptr = out_costs.as_mut_ptr();
                let before_ptr = out_before.as_mut_ptr();
                while !front.is_empty() {
                    if spent > flood_end {
                        break;
                    }
                    if spent >= min_beyond {
                        for &c in front.iter() {
                            let idx = c as usize;
                            if (flags[idx] & F_BEYOND) == 0 {
                                flags[idx] |= F_BEYOND;
                                beyond_list.push(c);
                            }
                        }
                        break;
                    }
                    for &c in front.iter() {
                        reached.push(c as i32);
                    }
                    if left_groups > 0 {
                        for &c in front.iter() {
                            let idx = c as usize;
                            if (flags[idx] & F_GOAL) != 0 {
                                mark_goals(
                                    idx,
                                    goal_head,
                                    goal_edges,
                                    group_done,
                                    &mut left_groups,
                                );
                                if left_groups == 0 {
                                    flood_end = spent + p.spare;
                                    break;
                                }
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
                            unsafe {
                                let f = *flags_ptr.add(there);
                                if (f & (F_FLOODED | F_SHUT)) != 0 {
                                    continue;
                                }
                                // Exact `cover.Scene.tree` free mask: unseen and no fight/heat.
                                if (f & (F_FIGHT | F_HEAT)) == 0 && *level_ptr.add(there) == 0 {
                                    *flags_ptr.add(there) = f | F_FLOODED;
                                    *costs_ptr.add(there) = next_spent;
                                    *before_ptr.add(there) = cell_u32 as i32;
                                    next_front.push(there as u32);
                                } else if *costs_ptr.add(there) > spent {
                                    let other = spent + PACE * scene_tick(there, f);
                                    if other < *costs_ptr.add(there) {
                                        *costs_ptr.add(there) = other;
                                        *before_ptr.add(there) = cell_u32 as i32;
                                        if (f & F_BEYOND) == 0 {
                                            *flags_ptr.add(there) = f | F_BEYOND;
                                            beyond_list.push(there as u32);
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
            } else {
                // MODE_PLAIN flood
                let link_ptr = link.as_ptr();
                let flags_ptr = flags.as_mut_ptr();
                let safe_ptr = safe_slice.as_ptr();
                let falls_ptr = falls_slice.as_ptr();
                let costs_ptr = out_costs.as_mut_ptr();
                let before_ptr = out_before.as_mut_ptr();
                while !front.is_empty() {
                    if spent > flood_end {
                        break;
                    }
                    if spent >= min_beyond {
                        for &c in front.iter() {
                            let idx = c as usize;
                            if (flags[idx] & F_BEYOND) == 0 {
                                flags[idx] |= F_BEYOND;
                                beyond_list.push(c);
                            }
                        }
                        break;
                    }
                    for &c in front.iter() {
                        reached.push(c as i32);
                    }
                    if left_groups > 0 {
                        for &c in front.iter() {
                            let idx = c as usize;
                            if (flags[idx] & F_GOAL) != 0 {
                                mark_goals(
                                    idx,
                                    goal_head,
                                    goal_edges,
                                    group_done,
                                    &mut left_groups,
                                );
                                if left_groups == 0 {
                                    flood_end = spent + p.spare;
                                    break;
                                }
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
                            unsafe {
                                let f = *flags_ptr.add(there);
                                if (f & (F_FLOODED | F_SHUT)) != 0 {
                                    continue;
                                }
                                if *safe_ptr.add(there) != 0 {
                                    *flags_ptr.add(there) = f | F_FLOODED;
                                    *costs_ptr.add(there) = next_spent;
                                    *before_ptr.add(there) = cell_u32 as i32;
                                    next_front.push(there as u32);
                                } else if *costs_ptr.add(there) > spent {
                                    let other = spent + pace * (price + *falls_ptr.add(there));
                                    if other < *costs_ptr.add(there) {
                                        *costs_ptr.add(there) = other;
                                        *before_ptr.add(there) = cell_u32 as i32;
                                        if (f & F_BEYOND) == 0 {
                                            *flags_ptr.add(there) = f | F_BEYOND;
                                            beyond_list.push(there as u32);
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
            }

            for &c in reached.iter() {
                let idx = c as usize;
                flags[idx] |= F_DONE;
                out_done[idx] = 1;
            }

            if !goal_groups.is_empty() && left_groups == 0 {
                let mut max_min = f64::NEG_INFINITY;
                for grp in goal_groups.iter() {
                    let mut g_min = f64::INFINITY;
                    for &c in grp {
                        if out_costs[c] < g_min {
                            g_min = out_costs[c];
                        }
                    }
                    if g_min > max_min {
                        max_min = g_min;
                    }
                }
                grow_end = p.spare + max_min;
            }

            for &c in beyond_list.iter() {
                if (flags[c as usize] & F_DONE) == 0 {
                    heap.push(out_costs[c as usize], c);
                }
            }
        } else {
            for (&c_i32, &cost) in p.start_cells.iter().zip(p.start_costs.iter()) {
                let c = c_i32 as usize;
                if c < CELLS {
                    out_costs[c] = cost;
                    heap.push(cost, c_i32 as u32);
                }
            }
        }

        // 3. Mode-specialized Radix-Heap Dijkstra grow loop.
        let mut met = 0usize;
        let most = p.most;
        let spare = p.spare;
        // Always preserve exact Python `heapq` `(cost, cell)` tie-breaking via O(k log k) sort-once
        // on bucket 0 so downstream `go.before` / `tree.before` walks (e.g. `aims.gatherings`) are identical.
        let tie_break = true;

        if p.mode == MODE_SCENE_FOOT {
            let link_ptr = link.as_ptr();
            let done_ptr = out_done.as_mut_ptr();
            let level_ptr = level_slice.as_ptr();
            let costs_ptr = out_costs.as_mut_ptr();
            let before_ptr = out_before.as_mut_ptr();
            let min_step = PACE * price;

            while let Some((cost, cell_u32)) = heap.pop_live(flags, F_DONE | F_SHUT, tie_break) {
                let cell = cell_u32 as usize;
                if cost > grow_end || met >= most {
                    break;
                }
                let cf = unsafe { *flags.get_unchecked(cell) };
                unsafe {
                    *flags.get_unchecked_mut(cell) = cf | F_DONE;
                    *done_ptr.add(cell) = 1;
                }
                met += 1;
                popped.push(cell_u32 as i32);

                if left_groups > 0 && (cf & F_GOAL) != 0 {
                    mark_goals(cell, goal_head, goal_edges, group_done, &mut left_groups);
                    if left_groups == 0 {
                        grow_end = cost + spare;
                    }
                }

                let base_new = cost + min_step;
                let bits = unsafe { *link_ptr.add(cell) } as usize;
                let len = LOOK_LEN[bits] as usize;
                let offs = &LOOK_OFF[bits];
                for &off in &offs[..len] {
                    let there = (cell_u32 as i32 + off) as usize;
                    unsafe {
                        let tf = *flags.get_unchecked(there);
                        if (tf & (F_DONE | F_SHUT)) != 0 {
                            continue;
                        }
                        let cur_cost = *costs_ptr.add(there);
                        if base_new >= cur_cost {
                            continue;
                        }
                        let new_cost =
                            if (tf & (F_FIGHT | F_HEAT)) == 0 && *level_ptr.add(there) == 0 {
                                base_new
                            } else {
                                cost + PACE * scene_tick(there, tf)
                            };
                        if new_cost < cur_cost {
                            *costs_ptr.add(there) = new_cost;
                            *before_ptr.add(there) = cell_u32 as i32;
                            heap.push(new_cost, there as u32);
                        }
                    }
                }
            }
        } else if p.mode == MODE_PLAIN {
            let link_ptr = link.as_ptr();
            let done_ptr = out_done.as_mut_ptr();
            let falls_ptr = falls_slice.as_ptr();
            let has_safe = safe_slice.len() == CELLS;
            let safe_ptr = safe_slice.as_ptr();
            let costs_ptr = out_costs.as_mut_ptr();
            let before_ptr = out_before.as_mut_ptr();
            let min_step = pace * price;

            while let Some((cost, cell_u32)) = heap.pop_live(flags, F_DONE | F_SHUT, tie_break) {
                let cell = cell_u32 as usize;
                if cost > grow_end || met >= most {
                    break;
                }
                let cf = unsafe { *flags.get_unchecked(cell) };
                unsafe {
                    *flags.get_unchecked_mut(cell) = cf | F_DONE;
                    *done_ptr.add(cell) = 1;
                }
                met += 1;
                popped.push(cell_u32 as i32);

                if left_groups > 0 && (cf & F_GOAL) != 0 {
                    mark_goals(cell, goal_head, goal_edges, group_done, &mut left_groups);
                    if left_groups == 0 {
                        grow_end = cost + spare;
                    }
                }

                let base_new = cost + min_step;
                let bits = unsafe { *link_ptr.add(cell) } as usize;
                let len = LOOK_LEN[bits] as usize;
                let offs = &LOOK_OFF[bits];
                for &off in &offs[..len] {
                    let there = (cell_u32 as i32 + off) as usize;
                    unsafe {
                        let tf = *flags.get_unchecked(there);
                        if (tf & (F_DONE | F_SHUT)) != 0 {
                            continue;
                        }
                        let cur_cost = *costs_ptr.add(there);
                        if base_new >= cur_cost {
                            continue;
                        }
                        let new_cost = if has_safe && *safe_ptr.add(there) != 0 {
                            base_new
                        } else {
                            cost + pace * (price + *falls_ptr.add(there))
                        };
                        if new_cost < cur_cost {
                            *costs_ptr.add(there) = new_cost;
                            *before_ptr.add(there) = cell_u32 as i32;
                            heap.push(new_cost, there as u32);
                        }
                    }
                }
            }
        } else {
            // MODE_SCENE_CLIMBS or MODE_TO_GO_CLIMBS
            let over_link = p.over_link;
            let logic_slice = p.logic.unwrap_or(&[]);
            let height_slice = p.height.unwrap_or(&[]);
            let is_scene = p.mode == MODE_SCENE_CLIMBS;

            while let Some((cost, cell_u32)) = heap.pop_live(flags, F_DONE | F_SHUT, tie_break) {
                let cell = cell_u32 as usize;
                if cost > grow_end || met >= most {
                    break;
                }
                let cf = flags[cell];
                flags[cell] = cf | F_DONE;
                out_done[cell] = 1;
                met += 1;
                popped.push(cell_u32 as i32);

                if left_groups > 0 && (cf & F_GOAL) != 0 {
                    mark_goals(cell, goal_head, goal_edges, group_done, &mut left_groups);
                    if left_groups == 0 {
                        grow_end = cost + spare;
                    }
                }

                let bits = link[cell] as usize;
                let len = LOOK_LEN[bits] as usize;
                let offs = &LOOK_OFF[bits];
                for &off in &offs[..len] {
                    let there = (cell_u32 as i32 + off) as usize;
                    let tf = flags[there];
                    if (tf & (F_DONE | F_SHUT)) != 0 {
                        continue;
                    }
                    let step = if is_scene {
                        PACE * scene_tick(there, tf)
                    } else {
                        1.0
                    };
                    let new_cost = cost + step;
                    if new_cost < out_costs[there] {
                        out_costs[there] = new_cost;
                        out_before[there] = cell_u32 as i32;
                        heap.push(new_cost, there as u32);
                    }
                }

                if let Some(ov) = over_link {
                    let obits = ov[cell] as usize;
                    if obits != 0 {
                        let olen = LOOK_LEN[obits] as usize;
                        let ooffs = &LOOK_OFF[obits];
                        let cell_tick = if is_scene { scene_tick(cell, cf) } else { 0.0 };
                        for &off in &ooffs[..olen] {
                            let there = (cell_u32 as i32 + off) as usize;
                            let tf = flags[there];
                            if (tf & (F_DONE | F_SHUT)) != 0 {
                                continue;
                            }
                            let climb_cost = if is_scene {
                                if let Some((at, after)) =
                                    ways_hangs(logic_slice, height_slice, cell, there)
                                {
                                    (at as f64) * cell_tick
                                        + PACE.max(after as f64) * scene_tick(there, tf)
                                } else {
                                    f64::INFINITY
                                }
                            } else if let Some((at, after)) =
                                ways_hangs(logic_slice, height_slice, there, cell)
                            {
                                (at.div_euclid(16) + after.div_euclid(16) + 1) as f64
                            } else {
                                f64::INFINITY
                            };
                            let new_cost = cost + climb_cost;
                            if new_cost < out_costs[there] {
                                out_costs[there] = new_cost;
                                out_before[there] = cell_u32 as i32;
                                heap.push(new_cost, there as u32);
                            }
                        }
                    }
                }
            }
        }

        if did_flood {
            let r_len = reached.len();
            let p_len = popped.len();
            let t_len = r_len + p_len;
            out_topo[..r_len].copy_from_slice(reached);
            out_topo[r_len..t_len].copy_from_slice(popped);
            out_order[..t_len].copy_from_slice(&out_topo[..t_len]);
            Some(FloodGrowOut {
                order_len: t_len as i32,
                topo_len: t_len as i32,
            })
        } else {
            let p_len = popped.len();
            out_order[..p_len].copy_from_slice(popped);
            out_topo[..p_len].copy_from_slice(popped);
            Some(FloodGrowOut {
                order_len: p_len as i32,
                topo_len: p_len as i32,
            })
        }
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::grid::cell;

    #[test]
    fn test_cover_rejects_non_finite_scalars_and_negative_falls() {
        let mut link = vec![0u8; CELLS];
        let s = cell(200, 200);
        let n1 = cell(201, 200);
        let n2 = cell(202, 200);
        link[s] = 1 << 2;
        link[n1] = (1 << 2) | (1 << 6);
        link[n2] = 1 << 6;

        let safe = vec![1u8; CELLS];
        let mut falls = vec![0.0f64; CELLS];
        let starts = [s as i32];
        let start_costs = [0.0f64];
        let mut costs = vec![0.0f64; CELLS];
        let mut before = vec![0i32; CELLS];
        let mut done = vec![0u8; CELLS];
        let mut order = vec![0i32; CELLS];
        let mut topo = vec![0i32; 2 * CELLS];

        fn make_params<'a>(
            link: &'a [u8],
            safe: &'a [u8],
            starts: &'a [i32],
            start_costs: &'a [f64],
            price: f64,
            pace: f64,
            f: &'a [f64],
        ) -> FloodGrowParams<'a> {
            FloodGrowParams {
                mode: MODE_PLAIN,
                use_flood: false,
                link,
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
                falls: Some(f),
                safe: Some(safe),
                start_cells: starts,
                start_costs,
                within_box: None,
                gates: &[],
                goal_cells: &[],
                goal_groups: &[],
                price,
                pace,
                share: 0.0,
                men: 1.0,
                spare: 0.0,
                most: usize::MAX,
                far: f64::INFINITY,
            }
        }

        // +inf and -inf price / pace must be rejected cleanly.
        for &(price, pace) in &[
            (f64::INFINITY, 1.0),
            (f64::NEG_INFINITY, 1.0),
            (1.0, f64::INFINITY),
            (1.0, f64::NEG_INFINITY),
        ] {
            let p = make_params(&link, &safe, &starts, &start_costs, price, pace, &falls);
            assert!(
                cover_flood_and_grow(
                    &p,
                    &mut costs,
                    &mut before,
                    &mut done,
                    &mut order,
                    &mut topo
                )
                .is_none()
            );
        }

        // Negative, +inf, and NaN entries in `falls` must be rejected cleanly before RadixHeap.
        for bad in [-1.5, f64::INFINITY, f64::NEG_INFINITY, f64::NAN] {
            falls[n2] = bad;
            let p = make_params(&link, &safe, &starts, &start_costs, 1.0, 1.0, &falls);
            assert!(
                cover_flood_and_grow(
                    &p,
                    &mut costs,
                    &mut before,
                    &mut done,
                    &mut order,
                    &mut topo
                )
                .is_none()
            );
        }
        falls[n2] = 0.0;
        let p_ok = make_params(&link, &safe, &starts, &start_costs, 1.0, 1.0, &falls);
        assert!(
            cover_flood_and_grow(
                &p_ok,
                &mut costs,
                &mut before,
                &mut done,
                &mut order,
                &mut topo,
            )
            .is_some()
        );
    }
}

struct TileBandScratch {
    tile_gen: Vec<u32>,
    tile_idx: Vec<u32>,
    epoch: u32,
    vis_tiles: Vec<(u32, i32, i32, bool)>,
    vis_def_tiles: Vec<(u32, i32, i32)>,
    matched: Vec<(u32, i32, i32)>,
    hits: Vec<(u32, u32, u8)>,
    shooter_used: Vec<u8>,
    at_to_col: Vec<usize>,
}

impl TileBandScratch {
    fn new() -> Self {
        Self {
            tile_gen: vec![0; CELLS],
            tile_idx: vec![0; CELLS],
            epoch: 0,
            vis_tiles: Vec::with_capacity(512),
            vis_def_tiles: Vec::with_capacity(512),
            matched: Vec::with_capacity(512),
            hits: Vec::with_capacity(32768),
            shooter_used: Vec::with_capacity(1024),
            at_to_col: Vec::with_capacity(1024),
        }
    }
}

thread_local! {
    static TILE_BAND_SCRATCH: RefCell<TileBandScratch> = RefCell::new(TileBandScratch::new());
}

#[inline]
fn band_for_d2(d2: i32, far_sq: &[i32]) -> u8 {
    let w = far_sq.len();
    if w == 7 {
        if d2 <= far_sq[0] {
            0
        } else if d2 <= far_sq[1] {
            1
        } else if d2 <= far_sq[2] {
            2
        } else if d2 <= far_sq[3] {
            3
        } else if d2 <= far_sq[4] {
            4
        } else if d2 <= far_sq[5] {
            5
        } else {
            6
        }
    } else {
        for (idx, &m2) in far_sq.iter().enumerate() {
            if d2 <= m2 {
                return idx as u8;
            }
        }
        (w - 1) as u8
    }
}

/// Computes compact per-tile shooter distance bands and single-man fire rates directly from
/// exact shooter view slices and deferred shooter disks without constructing multi-kilobit masks.
///
/// Matches `Scene.marks(tile)` + `Scene.fire(marks, 1)` bit-for-bit.
/// Returns `Some(k_active)` (count of active shooters written to `out_active_ats[..k_active]`).
#[allow(clippy::too_many_arguments)]
pub fn cover_tile_bands(
    level: &[u8],
    shows: u8,
    link_nz: Option<&[u8]>,
    tile_cells: &[i32],
    n_shooters: usize,
    far_sq: &[i32],
    all_rates: &[f64],
    fewer: f64,
    view_slices: &[&[i32]],
    view_bbox_has: &[u8],
    view_vx: &[i32],
    view_vy: &[i32],
    view_reach: &[i32],
    view_sh_off: &[i32],
    exact_sh_at: &[i32],
    exact_sh_sx: &[i32],
    exact_sh_sy: &[i32],
    def_at: &[i32],
    def_sx: &[i32],
    def_sy: &[i32],
    def_dx: &[i32],
    def_dy: &[i32],
    def_reach: &[i32],
    out_active_ats: &mut [i32],
    out_tile_bands: &mut [u8],
    out_tile_has_fire: &mut [u8],
    out_tile_fire_1: &mut [f64],
) -> Option<usize> {
    let n_tiles = tile_cells.len();
    let w = far_sq.len();
    let n_views = view_slices.len();
    let n_exact_sh = exact_sh_at.len();
    let n_def = def_at.len();
    if level.len() != CELLS
        || link_nz.is_some_and(|l| l.len() != CELLS)
        || w == 0
        || w > 255
        || all_rates.len() != n_shooters.saturating_mul(w)
        || view_bbox_has.len() != n_views
        || view_vx.len() != n_views
        || view_vy.len() != n_views
        || view_reach.len() != n_views
        || view_sh_off.len() != n_views + 1
        || exact_sh_sx.len() != n_exact_sh
        || exact_sh_sy.len() != n_exact_sh
        || def_sx.len() != n_def
        || def_sy.len() != n_def
        || def_dx.len() != n_def
        || def_dy.len() != n_def
        || def_reach.len() != n_def
        || out_active_ats.len() < n_shooters
        || out_tile_has_fire.len() < n_tiles
        || out_tile_fire_1.len() < n_tiles
    {
        return None;
    }
    if n_tiles == 0 || n_shooters == 0 {
        out_tile_has_fire[..n_tiles].fill(0);
        out_tile_fire_1[..n_tiles].fill(0.0);
        return Some(0);
    }

    TILE_BAND_SCRATCH.with(|cell_ref| {
        let mut s = cell_ref.borrow_mut();
        s.epoch = s.epoch.wrapping_add(1);
        if s.epoch == 0 {
            s.tile_gen.fill(0);
            s.epoch = 1;
        }
        let epoch = s.epoch;
        s.vis_tiles.clear();
        s.vis_def_tiles.clear();
        s.hits.clear();

        let mut min_tx = i32::MAX;
        let mut max_tx = i32::MIN;
        let mut min_ty = i32::MAX;
        let mut max_ty = i32::MIN;
        let mut d_min_tx = i32::MAX;
        let mut d_max_tx = i32::MIN;
        let mut d_min_ty = i32::MAX;
        let mut d_max_ty = i32::MIN;

        for (ti, &c_i32) in tile_cells.iter().enumerate() {
            if c_i32 < 0 || (c_i32 as usize) >= CELLS {
                return None;
            }
            let c = c_i32 as usize;
            if level[c] < shows {
                continue;
            }
            if s.tile_gen[c] == epoch {
                // Duplicate visible tile cell not allowed
                return None;
            }
            s.tile_gen[c] = epoch;
            s.tile_idx[c] = ti as u32;
            let tx = (c % WIDE) as i32;
            let ty = (c / WIDE) as i32;
            if tx < min_tx {
                min_tx = tx;
            }
            if tx > max_tx {
                max_tx = tx;
            }
            if ty < min_ty {
                min_ty = ty;
            }
            if ty > max_ty {
                max_ty = ty;
            }
            let link_ok = link_nz.is_none_or(|l| l[c] != 0);
            s.vis_tiles.push((ti as u32, tx, ty, link_ok));
            if link_ok {
                s.vis_def_tiles.push((ti as u32, tx, ty));
                if tx < d_min_tx {
                    d_min_tx = tx;
                }
                if tx > d_max_tx {
                    d_max_tx = tx;
                }
                if ty < d_min_ty {
                    d_min_ty = ty;
                }
                if ty > d_max_ty {
                    d_max_ty = ty;
                }
            }
        }

        if s.vis_tiles.is_empty() {
            out_tile_has_fire[..n_tiles].fill(0);
            out_tile_fire_1[..n_tiles].fill(0.0);
            return Some(0);
        }

        s.shooter_used.clear();
        s.shooter_used.resize(n_shooters, 0);

        let TileBandScratch {
            tile_gen,
            tile_idx,
            vis_def_tiles,
            matched,
            hits,
            shooter_used,
            at_to_col,
            ..
        } = &mut *s;

        // Pass A: exact shooter views
        for v in 0..n_views {
            let start_sh = view_sh_off[v] as usize;
            let end_sh = view_sh_off[v + 1] as usize;
            if start_sh > end_sh || end_sh > n_exact_sh {
                return None;
            }
            if start_sh == end_sh {
                continue;
            }
            if view_bbox_has[v] != 0 {
                let vx = view_vx[v];
                let vy = view_vy[v];
                let vr = view_reach[v];
                if vx + vr < min_tx || vx - vr > max_tx || vy + vr < min_ty || vy - vr > max_ty {
                    continue;
                }
            }
            matched.clear();
            for &c_i32 in view_slices[v] {
                let c = c_i32 as usize;
                if c < CELLS && unsafe { *tile_gen.get_unchecked(c) } == epoch {
                    let ti = unsafe { *tile_idx.get_unchecked(c) };
                    matched.push((ti, (c % WIDE) as i32, (c / WIDE) as i32));
                }
            }
            if matched.is_empty() {
                continue;
            }
            for sh in start_sh..end_sh {
                let at_i32 = exact_sh_at[sh];
                if at_i32 < 0 || (at_i32 as usize) >= n_shooters {
                    return None;
                }
                let at = at_i32 as usize;
                let sx = exact_sh_sx[sh];
                let sy = exact_sh_sy[sh];
                shooter_used[at] = 1;
                for &(ti, tx, ty) in matched.iter() {
                    let dx = sx - tx;
                    let dy = sy - ty;
                    let b = band_for_d2(dx * dx + dy * dy, far_sq);
                    hits.push((at as u32, ti, b));
                }
            }
        }

        // Pass B: deferred shooters (open-range disk `0 < d2 <= r^2`, walkable tiles only)
        if !vis_def_tiles.is_empty() {
            for d in 0..n_def {
                let dcx = def_dx[d];
                let dcy = def_dy[d];
                let r = def_reach[d];
                if r <= 0
                    || dcx + r < d_min_tx
                    || dcx - r > d_max_tx
                    || dcy + r < d_min_ty
                    || dcy - r > d_max_ty
                {
                    continue;
                }
                let at_i32 = def_at[d];
                if at_i32 < 0 || (at_i32 as usize) >= n_shooters {
                    return None;
                }
                let at = at_i32 as usize;
                let sx = def_sx[d];
                let sy = def_sy[d];
                let r2 = r * r;
                let same_center = sx == dcx && sy == dcy;
                let mut any_hit = false;
                for &(ti, tx, ty) in vis_def_tiles.iter() {
                    let dx = tx - dcx;
                    let dy = ty - dcy;
                    let d2 = dx * dx + dy * dy;
                    if d2 > 0 && d2 <= r2 {
                        let b = if same_center {
                            band_for_d2(d2, far_sq)
                        } else {
                            let sdx = sx - tx;
                            let sdy = sy - ty;
                            band_for_d2(sdx * sdx + sdy * sdy, far_sq)
                        };
                        hits.push((at as u32, ti, b));
                        any_hit = true;
                    }
                }
                if any_hit {
                    shooter_used[at] = 1;
                }
            }
        }

        // Pass C: compact active shooters (in ascending `at` order) and compute `tile_bands` + `tile_fire_1`
        at_to_col.clear();
        at_to_col.resize(n_shooters, 0);
        let mut k_active = 0usize;
        for at in 0..n_shooters {
            if shooter_used[at] != 0 {
                out_active_ats[k_active] = at as i32;
                at_to_col[at] = k_active;
                k_active += 1;
            }
        }
        let bands_needed = n_tiles.checked_mul(k_active)?;
        if out_tile_bands.len() < bands_needed {
            return None;
        }
        let w_u8 = w as u8;
        out_tile_bands[..bands_needed].fill(w_u8);
        out_tile_has_fire[..n_tiles].fill(0);
        out_tile_fire_1[..n_tiles].fill(0.0);

        if k_active == 0 {
            return Some(0);
        }

        for &(at_u32, ti_u32, b) in hits.iter() {
            let col = at_to_col[at_u32 as usize];
            let ti = ti_u32 as usize;
            let idx = ti * k_active + col;
            if b < out_tile_bands[idx] {
                out_tile_bands[idx] = b;
            }
            out_tile_has_fire[ti] = 1;
        }

        for ti in 0..n_tiles {
            if out_tile_has_fire[ti] == 0 {
                continue;
            }
            let row = &out_tile_bands[ti * k_active..(ti + 1) * k_active];
            let mut takes = 0.0f64;
            let mut num = 0u32;
            for col in 0..k_active {
                let b = row[col];
                if b < w_u8 {
                    let at = out_active_ats[col] as usize;
                    takes += all_rates[at * w + b as usize];
                    num += 1;
                }
            }
            out_tile_fire_1[ti] = if num <= 1 {
                takes
            } else {
                takes * (num as f64).powf(-fewer)
            };
        }

        Some(k_active)
    })
}
