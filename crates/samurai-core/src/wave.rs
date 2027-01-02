//! Compiled hot path for `ai/brain/wave.py` (`wave._waves` with `cover.Scene.fire`).
//!
//! Bit-exact Rust implementation of `_waves()` for offers whose sides have constant shooter masks
//! (`way == [at] * way_len`, as produced by `aims.raids()`). Replaces multi-kilobit Python
//! integer loops with compact `u8[k_active]` per-shooter band arrays while preserving exact
//! house-ID tie breaking and exact floating-point evaluation order.

/// One house's precomputed local fire profile for a specific attacker count `m`.
struct HouseProfile {
    len: usize,
    down: usize,
    is_zero: bool,
    local_steps: Vec<f64>,
    // Packed `[t * n_shooters + a]` band (`0..w-1`, or `w` = unseen)
    bands: Vec<u8>,
    men: Vec<u32>,
}

#[inline]
fn ceil_div(a: i32, b: i32) -> i32 {
    (a + b - 1) / b
}

#[inline]
fn fire_val(bands: &[u8], men: u32, n_shooters: usize, w: usize, rates: &[f64], fewer: f64) -> f64 {
    if men == 0 || n_shooters == 0 {
        return 0.0;
    }
    let w_u8 = w as u8;
    let mut takes = 0.0f64;
    let mut num = 0u32;
    for a in 0..n_shooters {
        let b = bands[a];
        if b < w_u8 {
            takes += rates[a * w + b as usize];
            num += 1;
        }
    }
    if num == 0 {
        return 0.0;
    }
    if num <= men {
        takes
    } else {
        takes * ((num as f64) / (men as f64)).powf(-fewer)
    }
}

#[allow(clippy::too_many_arguments)]
fn build_house_profile(
    i: usize,
    m: usize,
    lead: usize,
    max_sides: usize,
    n_shooters: usize,
    w: usize,
    rates: &[f64],
    fewer: f64,
    step_ticks: f64,
    work_steps: &[i32],
    way_lens: &[i32],
    side_bands: &[u8],
    side_has_fire: &[u8],
) -> HouseProfile {
    let work = work_steps[i * max_sides + (m - 1)] as usize;
    let down = lead + work;
    let mut max_len = 0usize;
    for s in 0..m {
        let wl = way_lens[i * max_sides + s] as usize;
        let l = down + wl;
        if l > max_len {
            max_len = l;
        }
    }
    let w_u8 = w as u8;
    let mut bands = vec![w_u8; max_len * n_shooters];
    let mut men = vec![0u32; max_len];
    for s in 0..m {
        let s_idx = i * max_sides + s;
        if side_has_fire[s_idx] == 0 {
            continue;
        }
        let wl = way_lens[s_idx] as usize;
        let start = lead - wl;
        let end = down + wl;
        let sb = &side_bands[s_idx * n_shooters..(s_idx + 1) * n_shooters];
        for t in start..end {
            men[t] += 1;
            let dst = &mut bands[t * n_shooters..(t + 1) * n_shooters];
            for a in 0..n_shooters {
                if sb[a] < dst[a] {
                    dst[a] = sb[a];
                }
            }
        }
    }
    let mut local_steps = vec![0.0f64; max_len];
    let mut is_zero = true;
    {
        let mut t = 0usize;
        while t < max_len {
            let m0 = men[t];
            let b0 = &bands[t * n_shooters..(t + 1) * n_shooters];
            let mut j = t + 1;
            while j < max_len && men[j] == m0 && &bands[j * n_shooters..(j + 1) * n_shooters] == b0
            {
                j += 1;
            }
            if m0 > 0 {
                let v = fire_val(b0, m0, n_shooters, w, rates, fewer) * step_ticks;
                if v != 0.0 {
                    is_zero = false;
                }
                for slot in &mut local_steps[t..j] {
                    *slot = v;
                }
            }
            t = j;
        }
    }
    HouseProfile {
        len: max_len,
        down,
        is_zero,
        local_steps,
        bands,
        men,
    }
}

/// Run exact `wave._waves()` for `n_offers` with constant-mask sides up to `men` steps.
///
/// Writes `out_chosen[k]` (0-based offer index), `out_brings[k]`, and `out_lost[k]` for each
/// yielded step `k in 0..steps_written`, and returns `Some(steps_written)`.
#[allow(clippy::too_many_arguments)]
pub fn wave_run_const_sides(
    n_shooters: usize,
    w: usize,
    rates: &[f64],
    fewer: f64,
    step_ticks: f64,
    gold: f64,
    least: i32,
    n_offers: usize,
    max_sides: usize,
    nrs: &[i64],
    worth: &[f64],
    same: &[f64],
    blows: &[i32],
    n_sides: &[i32],
    work_steps: &[i32],
    way_lens: &[i32],
    side_bands: &[u8],
    side_has_fire: &[u8],
    men: usize,
    health: f64,
    use_per_man: bool,
    per_man: f64,
    out_chosen: &mut [i32],
    out_brings: &mut [f64],
    out_lost: &mut [f64],
) -> Option<usize> {
    if n_offers == 0 || max_sides == 0 || w == 0 || w > 255 || men == 0 {
        return Some(0);
    }
    if rates.len() != n_shooters * w
        || nrs.len() != n_offers
        || worth.len() != n_offers
        || same.len() != n_offers
        || blows.len() != n_offers
        || n_sides.len() != n_offers
        || work_steps.len() != n_offers * max_sides
        || way_lens.len() != n_offers * max_sides
        || side_bands.len() != n_offers * max_sides * n_shooters
        || side_has_fire.len() != n_offers * max_sides
        || out_chosen.len() < men
        || out_brings.len() < men
        || out_lost.len() < men
    {
        return None;
    }

    let mut lead = 0usize;
    for i in 0..n_offers {
        let ns = n_sides[i] as usize;
        if ns == 0 || ns > max_sides {
            return None;
        }
        for s in 0..ns {
            let wl = way_lens[i * max_sides + s];
            if wl < 0 {
                return None;
            }
            if (wl as usize) > lead {
                lead = wl as usize;
            }
        }
    }

    // Lazily populated profiles[i * max_sides + (m - 1)]
    let mut profiles: Vec<Option<HouseProfile>> = (0..n_offers * max_sides).map(|_| None).collect();
    // Alone metadata for every offer (m == 1) + sparse active shooters for O(|active_i|) run updates
    let w_u8 = w as u8;
    let mut alone_start = vec![0usize; n_offers];
    let mut alone_end = vec![0usize; n_offers];
    let mut alone_has_fire = vec![false; n_offers];
    let mut alone_one_hit = vec![0.0f64; n_offers];
    let mut alone_sparse: Vec<Vec<(usize, u8, f64)>> = Vec::with_capacity(n_offers);

    for i in 0..n_offers {
        let wl0 = way_lens[i * max_sides] as usize;
        let wk0 = work_steps[i * max_sides] as usize;
        alone_start[i] = lead - wl0;
        alone_end[i] = lead + wk0 + wl0;
        let hf = side_has_fire[i * max_sides] != 0;
        alone_has_fire[i] = hf;
        if hf {
            let sb = &side_bands[i * max_sides * n_shooters..(i * max_sides + 1) * n_shooters];
            alone_one_hit[i] = fire_val(sb, 1, n_shooters, w, rates, fewer);
            let mut sp = Vec::new();
            for a in 0..n_shooters {
                let b = sb[a];
                if b < w_u8 {
                    sp.push((a, b, rates[a * w + b as usize]));
                }
            }
            alone_sparse.push(sp);
        } else {
            alone_sparse.push(Vec::new());
        }
    }

    // Help-gain cache: gains[i * max_sides + (n - 1)] for 1 <= n < n_sides[i]
    let mut gains: Vec<Option<f64>> = vec![None; n_offers * max_sides];

    let mut count = vec![0usize; n_offers];
    // Preserve exact insertion order of `count` (matches Python dict iteration order)
    let mut count_order: Vec<usize> = Vec::with_capacity(n_offers);
    let mut remaining: Vec<usize> = (0..n_offers).collect();

    let mut fire_len = 0usize;
    let mut fire_bands: Vec<u8> = Vec::new();
    let mut fire_men: Vec<u32> = Vec::new();
    let mut cur_weights: Vec<f64> = Vec::new();

    // Cached (takes, num) per run-band vector across steps so unchanged runs cost O(1)
    struct CachedRun {
        bands: Vec<u8>,
        takes: Vec<f64>,
        num: Vec<u32>,
    }
    let mut prev_run_cache: Vec<CachedRun> = Vec::new();
    let mut pow_cache: Vec<Vec<f64>> = Vec::new();

    let ensure_pow = |pow_cache: &mut Vec<Vec<f64>>, m_u32: u32, max_num: usize| {
        let m_idx = m_u32 as usize;
        if pow_cache.len() <= m_idx {
            pow_cache.resize_with(m_idx + 1, Vec::new);
        }
        let tbl = &mut pow_cache[m_idx];
        if tbl.len() <= max_num {
            let start = tbl.len();
            let m_f = m_u32 as f64;
            for num in start..=max_num {
                if num <= m_idx || m_idx == 0 {
                    tbl.push(1.0);
                } else {
                    tbl.push((num as f64 / m_f).powf(-fewer));
                }
            }
        }
    };

    let mut cur_sum = 0usize;
    let mut cur_gone = 0.0f64;

    // Scratch buffers reused across candidate evaluations
    let mut cand_bands: Vec<u8> = Vec::new();
    let mut cand_men: Vec<u32> = Vec::new();
    let mut cand_weights: Vec<f64> = Vec::new();
    let mut cand_f_steps: Vec<f64> = Vec::new();
    let mut cand_shares: Vec<f64> = Vec::new();
    let mut recompute_t: Vec<usize> = Vec::new();
    let mut b0_rates: Vec<f64> = vec![0.0; n_shooters];

    let mut best_bands: Vec<u8> = Vec::new();
    let mut best_men: Vec<u32> = Vec::new();
    let mut best_weights: Vec<f64> = Vec::new();

    while cur_sum < men {
        // 1. Shortlist best new house `new`
        let mut new_cand: Option<usize> = None;
        if !remaining.is_empty() {
            // Run-length encode current `fire`
            // Each run: (fs, fe, r_men, base_val, cache_idx_or_usize_max)
            let mut fruns: Vec<(usize, usize, u32, f64, usize)> = Vec::new();
            let mut next_run_cache: Vec<CachedRun> = Vec::new();
            if fire_len > 0 {
                let mut t = 0usize;
                while t < fire_len {
                    let m0 = fire_men[t];
                    let b0 = &fire_bands[t * n_shooters..(t + 1) * n_shooters];
                    let mut j = t + 1;
                    while j < fire_len
                        && fire_men[j] == m0
                        && &fire_bands[j * n_shooters..(j + 1) * n_shooters] == b0
                    {
                        j += 1;
                    }
                    if m0 > 0 {
                        let base_val = fire_val(b0, m0, n_shooters, w, rates, fewer);
                        // Reuse cached (takes, num) if this exact band vector existed in previous step
                        let cache_idx = if let Some(pos) =
                            next_run_cache.iter().position(|c| c.bands.as_slice() == b0)
                        {
                            pos
                        } else if let Some(pos) =
                            prev_run_cache.iter().position(|c| c.bands.as_slice() == b0)
                        {
                            let reused = CachedRun {
                                bands: prev_run_cache[pos].bands.clone(),
                                takes: prev_run_cache[pos].takes.clone(),
                                num: prev_run_cache[pos].num.clone(),
                            };
                            next_run_cache.push(reused);
                            next_run_cache.len() - 1
                        } else {
                            let mut base_t = 0.0f64;
                            let mut base_n = 0u32;
                            for a in 0..n_shooters {
                                let b_a = b0[a];
                                if b_a < w_u8 {
                                    let r = rates[a * w + b_a as usize];
                                    b0_rates[a] = r;
                                    base_t += r;
                                    base_n += 1;
                                } else {
                                    b0_rates[a] = 0.0;
                                }
                            }
                            let mut takes = vec![0.0f64; n_offers];
                            let mut num = vec![0u32; n_offers];
                            for &ri in &remaining {
                                if !alone_has_fire[ri] {
                                    continue;
                                }
                                let mut t_sum = base_t;
                                let mut n_cnt = base_n;
                                for &(a, h_b, h_r) in &alone_sparse[ri] {
                                    let b_a = b0[a];
                                    if h_b < b_a {
                                        if b_a == w_u8 {
                                            t_sum += h_r;
                                            n_cnt += 1;
                                        } else {
                                            t_sum += h_r - b0_rates[a];
                                        }
                                    }
                                }
                                takes[ri] = t_sum;
                                num[ri] = n_cnt;
                            }
                            next_run_cache.push(CachedRun {
                                bands: b0.to_vec(),
                                takes,
                                num,
                            });
                            next_run_cache.len() - 1
                        };
                        fruns.push((t, j, m0, base_val, cache_idx));
                    } else {
                        fruns.push((t, j, 0, 0.0, usize::MAX));
                    }
                    t = j;
                }
            }
            prev_run_cache = next_run_cache;

            // Ensure pow tables are sized for every run's `others + 1`
            for &(_, _, m0, _, _) in &fruns {
                if m0 > 0 {
                    ensure_pow(&mut pow_cache, m0 + 1, n_shooters);
                }
            }

            let mut best_score = f64::NEG_INFINITY;
            let mut best_nr = i64::MIN;
            let mut best_idx: Option<usize> = None;
            let nf = fruns.len();

            for &ri in &remaining {
                let more_cost = if !alone_has_fire[ri] {
                    0.0
                } else if fire_len == 0 {
                    ((alone_end[ri] - alone_start[ri]) as f64) * alone_one_hit[ri] * step_ticks
                } else {
                    let s = alone_start[ri];
                    let e = alone_end[ri];
                    let mut pos = s;
                    let mut fi = 0usize;
                    let mut more_sum = 0.0f64;
                    while pos < e && pos < fire_len {
                        while fi < nf && fruns[fi].1 <= pos {
                            fi += 1;
                        }
                        if fi >= nf {
                            break;
                        }
                        let (_fs, fe, m0, bval, c_idx) = fruns[fi];
                        let end = if fe < e { fe } else { e };
                        if m0 > 0 {
                            let cr = &prev_run_cache[c_idx];
                            let t_u = cr.takes[ri];
                            let n_u = cr.num[ri];
                            let oth1 = m0 + 1;
                            let val = if n_u <= oth1 {
                                t_u
                            } else {
                                t_u * pow_cache[oth1 as usize][n_u as usize]
                            };
                            more_sum += ((end - pos) as f64) * (val - bval);
                        } else {
                            more_sum += ((end - pos) as f64) * alone_one_hit[ri];
                        }
                        pos = end;
                    }
                    if pos < e {
                        more_sum += ((e - pos) as f64) * alone_one_hit[ri];
                    }
                    more_sum * step_ticks
                };
                let less = if same[ri] < cur_gone {
                    same[ri]
                } else {
                    cur_gone
                };
                let score = worth[ri] - less - gold * more_cost;
                if best_idx.is_none()
                    || score > best_score
                    || (score == best_score && nrs[ri] > best_nr)
                {
                    best_score = score;
                    best_nr = nrs[ri];
                    best_idx = Some(ri);
                }
            }
            new_cand = best_idx;
        }

        // 2. Shortlist `longest` (exact `_longest` tie-breaking)
        let mut longest_cand: Option<usize> = None;
        if !count_order.is_empty() {
            let mut best_rounds = -1i32;
            let mut best_nr = i64::MIN;
            let mut best_i = 0usize;
            for &i in &count_order {
                let r = ceil_div(blows[i], count[i] as i32);
                if r > best_rounds || (r == best_rounds && nrs[i] > best_nr) {
                    best_rounds = r;
                    best_nr = nrs[i];
                    best_i = i;
                }
            }
            let next_m = count[best_i] as i32 + 1;
            let sooner = ceil_div(blows[best_i], next_m) < best_rounds;
            if sooner && blows[best_i] >= least * next_m && next_m <= n_sides[best_i] {
                longest_cand = Some(best_i);
            }
        }

        // 3. Shortlist `helper` (exact `help_gain` tie-breaking)
        let mut helper_cand: Option<usize> = None;
        {
            let mut best_gain = f64::NEG_INFINITY;
            let mut best_nr = i64::MIN;
            for &i in &count_order {
                let n = count[i];
                let n1 = (n + 1) as i32;
                if n1 <= n_sides[i] && blows[i] >= least * n1 && alone_has_fire[i] {
                    let g_slot = i * max_sides + (n - 1);
                    let g_val = if let Some(v) = gains[g_slot] {
                        v
                    } else {
                        let mut val_for = |k: usize| -> f64 {
                            let life = if use_per_man {
                                per_man * (k as f64)
                            } else {
                                health * (k as f64) / (men as f64)
                            };
                            if life <= 0.0 {
                                return 0.0;
                            }
                            let p_slot = i * max_sides + (k - 1);
                            if profiles[p_slot].is_none() {
                                profiles[p_slot] = Some(build_house_profile(
                                    i,
                                    k,
                                    lead,
                                    max_sides,
                                    n_shooters,
                                    w,
                                    rates,
                                    fewer,
                                    step_ticks,
                                    work_steps,
                                    way_lens,
                                    side_bands,
                                    side_has_fire,
                                ));
                            }
                            let prof = profiles[p_slot].as_ref().unwrap();
                            if prof.is_zero {
                                return worth[i];
                            }
                            let mut sum_down = 0.0f64;
                            let mut sum_all = 0.0f64;
                            for (t, &v) in prof.local_steps.iter().enumerate() {
                                sum_all += v;
                                if t < prof.down {
                                    sum_down += v;
                                }
                            }
                            let alive = (1.0 - sum_down / life).max(0.0);
                            let lost = life.min(sum_all);
                            worth[i] * alive - gold * lost
                        };
                        let gv = val_for(n + 1) - val_for(n);
                        gains[g_slot] = Some(gv);
                        gv
                    };
                    if helper_cand.is_none()
                        || g_val > best_gain
                        || (g_val == best_gain && nrs[i] > best_nr)
                    {
                        best_gain = g_val;
                        best_nr = nrs[i];
                        helper_cand = Some(i);
                    }
                }
            }
        }

        let mut candidates = [0usize; 3];
        let mut n_cands = 0usize;
        if let Some(c) = new_cand {
            candidates[n_cands] = c;
            n_cands += 1;
        }
        if let Some(c) = longest_cand {
            candidates[n_cands] = c;
            n_cands += 1;
        }
        if let Some(c) = helper_cand
            && longest_cand != Some(c)
        {
            candidates[n_cands] = c;
            n_cands += 1;
        }
        if n_cands == 0 {
            break;
        }

        let active = if use_per_man {
            per_man * ((cur_sum + 1) as f64)
        } else {
            health * ((cur_sum + 1) as f64) / (men as f64)
        };
        let pm = active / ((cur_sum + 1) as f64);

        let mut best_res: Option<(f64, f64)> = None;
        let mut chosen_i = 0usize;
        let mut best_len = 0usize;

        for &cand_i in &candidates[..n_cands] {
            let old_n = count[cand_i];
            let new_n = old_n + 1;
            let p_slot = cand_i * max_sides + (new_n - 1);
            if profiles[p_slot].is_none() {
                profiles[p_slot] = Some(build_house_profile(
                    cand_i,
                    new_n,
                    lead,
                    max_sides,
                    n_shooters,
                    w,
                    rates,
                    fewer,
                    step_ticks,
                    work_steps,
                    way_lens,
                    side_bands,
                    side_has_fire,
                ));
            }

            let cand_len: usize;
            if old_n == 0 {
                let new_prof = profiles[p_slot].as_ref().unwrap();
                cand_len = if fire_len >= new_prof.len {
                    fire_len
                } else {
                    new_prof.len
                };
                cand_bands.clear();
                cand_bands.extend_from_slice(&fire_bands);
                if cand_len > fire_len {
                    cand_bands.resize(cand_len * n_shooters, w_u8);
                }
                cand_men.clear();
                cand_men.extend_from_slice(&fire_men);
                if cand_len > fire_len {
                    cand_men.resize(cand_len, 0);
                }
                for t in 0..new_prof.len {
                    if new_prof.men[t] > 0 {
                        cand_men[t] += new_prof.men[t];
                        let src = &new_prof.bands[t * n_shooters..(t + 1) * n_shooters];
                        let dst = &mut cand_bands[t * n_shooters..(t + 1) * n_shooters];
                        for a in 0..n_shooters {
                            if src[a] < dst[a] {
                                dst[a] = src[a];
                            }
                        }
                    }
                }
                cand_weights.clear();
                cand_weights.extend_from_slice(&cur_weights);
                if cand_len > cand_weights.len() {
                    cand_weights.resize(cand_len, 0.0);
                }
                for (t, &v) in new_prof.local_steps.iter().enumerate() {
                    cand_weights[t] += v;
                }
            } else {
                let old_prof = profiles[cand_i * max_sides + (old_n - 1)].as_ref().unwrap();
                let new_prof = profiles[p_slot].as_ref().unwrap();
                // Compute exact max length across `after`
                cand_len = if old_prof.len < fire_len || new_prof.len >= fire_len {
                    fire_len.max(new_prof.len)
                } else {
                    let mut ml = new_prof.len;
                    for &h in &count_order {
                        if h != cand_i {
                            let hl = profiles[h * max_sides + (count[h] - 1)]
                                .as_ref()
                                .unwrap()
                                .len;
                            if hl > ml {
                                ml = hl;
                            }
                        }
                    }
                    ml
                };

                // Exact integer `cand_men` update in O(cand_len)
                let copy_len = fire_len.min(cand_len);
                cand_men.clear();
                cand_men.extend_from_slice(&fire_men[..copy_len]);
                if cand_len > copy_len {
                    cand_men.resize(cand_len, 0);
                }
                let old_lim = old_prof.len.min(cand_len);
                for (dst, &src) in cand_men.iter_mut().zip(old_prof.men.iter()).take(old_lim) {
                    *dst -= src;
                }
                for (dst, &src) in cand_men.iter_mut().zip(new_prof.men.iter()).take(new_prof.len) {
                    *dst += src;
                }

                // Exact `cand_weights` sum in O(|count_order| * prof.len) (avoids float drift)
                cand_weights.clear();
                cand_weights.resize(cand_len, 0.0);
                for &h in &count_order {
                    let m_h = if h == cand_i { new_n } else { count[h] };
                    let prof = profiles[h * max_sides + (m_h - 1)].as_ref().unwrap();
                    for (dst, &src) in cand_weights.iter_mut().zip(prof.local_steps.iter()).take(prof.len) {
                        *dst += src;
                    }
                }

                // Incremental `cand_bands` update:
                // Every side s in 0..old_n stays active through at least `new_prof.down + min_wl_old`,
                // so for all `t < superset_end`, `new_prof.bands[t]` is a guaranteed superset of
                // `old_prof.bands[t]` and a single O(n_shooters) min-merge is exact.
                cand_bands.clear();
                cand_bands.extend_from_slice(&fire_bands[..copy_len * n_shooters]);
                if cand_len > copy_len {
                    cand_bands.resize(cand_len * n_shooters, w_u8);
                }
                let mut min_wl_old = usize::MAX;
                for s in 0..old_n {
                    let wl = way_lens[cand_i * max_sides + s] as usize;
                    if wl < min_wl_old {
                        min_wl_old = wl;
                    }
                }
                let superset_end = new_prof.down.saturating_add(min_wl_old);
                recompute_t.clear();
                for t in 0..cand_len {
                    let old_has = t < old_prof.len && old_prof.men[t] > 0;
                    let new_has = t < new_prof.len && new_prof.men[t] > 0;
                    if !old_has || t < superset_end {
                        if new_has {
                            let src = &new_prof.bands[t * n_shooters..(t + 1) * n_shooters];
                            let dst = &mut cand_bands[t * n_shooters..(t + 1) * n_shooters];
                            for a in 0..n_shooters {
                                if src[a] < dst[a] {
                                    dst[a] = src[a];
                                }
                            }
                        }
                    } else if cand_men[t] == 0 {
                        let dst = &mut cand_bands[t * n_shooters..(t + 1) * n_shooters];
                        dst.fill(w_u8);
                    } else {
                        let dst = &mut cand_bands[t * n_shooters..(t + 1) * n_shooters];
                        if new_has {
                            dst.copy_from_slice(
                                &new_prof.bands[t * n_shooters..(t + 1) * n_shooters],
                            );
                        } else {
                            dst.fill(w_u8);
                        }
                        recompute_t.push(t);
                    }
                }
                if !recompute_t.is_empty() {
                    let min_rt = recompute_t[0];
                    for &h in &count_order {
                        if h == cand_i {
                            continue;
                        }
                        let prof = profiles[h * max_sides + (count[h] - 1)].as_ref().unwrap();
                        if prof.len <= min_rt || prof.is_zero {
                            continue;
                        }
                        for &t in &recompute_t {
                            if t < prof.len && prof.men[t] > 0 {
                                let src = &prof.bands[t * n_shooters..(t + 1) * n_shooters];
                                let dst = &mut cand_bands[t * n_shooters..(t + 1) * n_shooters];
                                for a in 0..n_shooters {
                                    if src[a] < dst[a] {
                                        dst[a] = src[a];
                                    }
                                }
                            }
                        }
                    }
                }
            }

            let res = if active <= 0.0 {
                (0.0, 0.0)
            } else {
                cand_f_steps.clear();
                cand_f_steps.resize(cand_len, 0.0);
                {
                    let mut t = 0usize;
                    while t < cand_len {
                        let m0 = cand_men[t];
                        let b0 = &cand_bands[t * n_shooters..(t + 1) * n_shooters];
                        let mut j = t + 1;
                        while j < cand_len
                            && cand_men[j] == m0
                            && &cand_bands[j * n_shooters..(j + 1) * n_shooters] == b0
                        {
                            j += 1;
                        }
                        let val = if m0 > 0 {
                            fire_val(b0, m0, n_shooters, w, rates, fewer) * step_ticks
                        } else {
                            0.0
                        };
                        cand_f_steps[t..j].fill(val);
                        t = j;
                    }
                }
                cand_shares.clear();
                cand_shares.resize(cand_len, 0.0);
                for t in 0..cand_len {
                    let wt = cand_weights[t];
                    if wt != 0.0 {
                        cand_shares[t] = cand_f_steps[t] / wt;
                    }
                }

                let mut brought = 0.0f64;
                let mut same_max = 0.0f64;
                let mut lost = 0.0f64;

                // Evaluate existing houses in insertion order, then `cand_i` if new
                for &h in &count_order {
                    let m_h = if h == cand_i { new_n } else { count[h] };
                    let prof = profiles[h * max_sides + (m_h - 1)].as_ref().unwrap();
                    let alive = if prof.is_zero {
                        1.0
                    } else {
                        let life = pm * (m_h as f64);
                        let mut sum_down = 0.0f64;
                        let mut sum_all = 0.0f64;
                        for (t, &hit) in prof.local_steps.iter().enumerate() {
                            let h_t = hit * cand_shares[t];
                            sum_all += h_t;
                            if t < prof.down {
                                sum_down += h_t;
                            }
                        }
                        lost += if life < sum_all { life } else { sum_all };
                        (1.0 - sum_down / life).max(0.0)
                    };
                    brought += (worth[h] - same[h]) * alive;
                    let sv = same[h] * alive;
                    if sv > same_max {
                        same_max = sv;
                    }
                }
                if old_n == 0 {
                    let h = cand_i;
                    let prof = profiles[p_slot].as_ref().unwrap();
                    let alive = if prof.is_zero {
                        1.0
                    } else {
                        let life = pm;
                        let mut sum_down = 0.0f64;
                        let mut sum_all = 0.0f64;
                        for (t, &hit) in prof.local_steps.iter().enumerate() {
                            let h_t = hit * cand_shares[t];
                            sum_all += h_t;
                            if t < prof.down {
                                sum_down += h_t;
                            }
                        }
                        lost += if life < sum_all { life } else { sum_all };
                        (1.0 - sum_down / life).max(0.0)
                    };
                    brought += (worth[h] - same[h]) * alive;
                    let sv = same[h] * alive;
                    if sv > same_max {
                        same_max = sv;
                    }
                }
                (brought + same_max - gold * lost, lost)
            };

            if best_res.is_none() || res.0 > best_res.unwrap().0 {
                best_res = Some(res);
                chosen_i = cand_i;
                best_len = cand_len;
                std::mem::swap(&mut best_bands, &mut cand_bands);
                std::mem::swap(&mut best_men, &mut cand_men);
                std::mem::swap(&mut best_weights, &mut cand_weights);
            }
        }

        let (brings, lost) = best_res.unwrap();
        if count[chosen_i] == 0 {
            count_order.push(chosen_i);
            if let Some(pos) = remaining.iter().position(|&x| x == chosen_i) {
                remaining.swap_remove(pos);
            }
            if same[chosen_i] > cur_gone {
                cur_gone = same[chosen_i];
            }
        }
        count[chosen_i] += 1;
        fire_len = best_len;
        std::mem::swap(&mut fire_bands, &mut best_bands);
        std::mem::swap(&mut fire_men, &mut best_men);
        std::mem::swap(&mut cur_weights, &mut best_weights);

        out_chosen[cur_sum] = chosen_i as i32;
        out_brings[cur_sum] = brings;
        out_lost[cur_sum] = lost;
        cur_sum += 1;
    }

    Some(cur_sum)
}
