//! Apfel-Modell in Rust (#367). Daniel 30.11.2026 19:48: "ja, in den kern übertragen und messen dann schauen ob in rust schneller. wenn ja
//! weiter in rust". A 1:1 port of food_model.run_farmers (Python, src/selfaware/tools/analysis/food_model.py) - same rules, same order,
//! same tie-breaking - so the plan search can score a plan without Python. Checked against Python values in modell_vergleich.txt.

/// Tree stage lengths TreeStageLevels[15][1..6], read from memory 0x00B484BC on 29.11.2026 (food_model.STAGES).
pub const STAGES: [i32; 6] = [500, 300, 200, 1000, 40, 40]; // source: food_model.STAGES
pub const CYCLE: i32 = 2080; // source: sum of STAGES
pub const RIPE_FROM: i32 = 1000; // source: STAGES[0..3] summed (start of stage 3)
pub const TRACKER0: i32 = 16; // source: food_model.TRACKER0 (rng1 & 31 at planting, mean)
pub const REACH: i32 = 30; // source: selectClosestAppleTree _minimumDistance < 30 (food_model.REACH)
pub const KEEP: (i32, i32) = (175, 345); // source: food_model.KEEP
pub const ARRIVAL_STEP: i32 = 200; // source: food_model.ARRIVAL_STEP
pub const DROP: i32 = 5; // source: food_model.DROP (TAKE_RESOURCE_TO_GRANARY, one apple when updateTickTracker > 4)
pub const END: i32 = 19200; // source: food_model.END (two year changes, measured 29.11.2026 20:29)
pub const ENTRY_OFFSET: (i32, i32) = (2, 4); // source: food_model.GRANARY_ENTRY_OFFSET

#[derive(Clone, Copy)]
struct Baum {
    x: i32,
    y: i32,
    t0: i32,
}

fn dist(a: (i32, i32), b: (i32, i32)) -> i32 {
    (a.0 - b.0).abs().max((a.1 - b.1).abs())
}

/// Cost of a diagonal step in tenths of a straight one, for the walking time only (the choice of the closest tree stays the game's
/// axis distance, selectClosestAppleTree). 10 = a diagonal step costs as much as a straight one - the model as before. Only the
/// comparison program vergleich.rs sets other values, to test whether diagonal steps explain the gap to runs 40w/40l/40m
/// (Daniel 30.11.2026 20:41 "Ja, prüfen"); nothing in the Kern or the plan search changes it.
pub static DIAG_ZEHNTEL: std::sync::atomic::AtomicI32 = std::sync::atomic::AtomicI32::new(10); // source: model before 30.11. (axis distance)

/// Walking time per straight / diagonal tile in tenths of a tick; 0 = use the walk argument (the model as before). Daniel 30.11.2026
/// 20:51 "ja anpassen" on the measurement of run lauf40n (439 walks with apples: straight 16.3, diagonal 17.0 ticks per tile,
/// traeger_auswertung.txt). Set by the comparison programs through LAUF_ZEHNTEL="gerade,schraeg" (lauf_aus_umgebung).
pub static GERADE_ZEHNTEL: std::sync::atomic::AtomicI32 = std::sync::atomic::AtomicI32::new(0); // source: 0 = off, model before 30.11.
pub static SCHRAEG_ZEHNTEL: std::sync::atomic::AtomicI32 = std::sync::atomic::AtomicI32::new(0); // source: 0 = off

/// Reads LAUF_ZEHNTEL="gerade,schraeg" (e.g. "163,170") from the environment; returns what it set.
pub fn lauf_aus_umgebung() -> Option<(i32, i32)> {
    let v = std::env::var("LAUF_ZEHNTEL").ok()?;
    let mut t = v.split(',').map(|s| s.trim().parse::<i32>());
    let (g, s) = (t.next()?.ok()?, t.next()?.ok()?);
    GERADE_ZEHNTEL.store(g, std::sync::atomic::Ordering::Relaxed);
    SCHRAEG_ZEHNTEL.store(s, std::sync::atomic::Ordering::Relaxed);
    Some((g, s))
}

fn lauf(a: (i32, i32), b: (i32, i32), walk: i32) -> i32 {
    let (dx, dy) = ((a.0 - b.0).abs(), (a.1 - b.1).abs());
    let (lang, kurz) = (dx.max(dy), dx.min(dy));
    let g = GERADE_ZEHNTEL.load(std::sync::atomic::Ordering::Relaxed);
    if g > 0 {
        let s = SCHRAEG_ZEHNTEL.load(std::sync::atomic::Ordering::Relaxed);
        return ((lang - kurz) * g + kurz * s + 5) / 10;
    }
    let d = DIAG_ZEHNTEL.load(std::sync::atomic::Ordering::Relaxed);
    (walk * ((lang - kurz) * 10 + kurz * d) + 5) / 10
}

fn ripe(t0: i32, t: i32) -> bool {
    let age = t - t0 + TRACKER0;
    if age < 0 {
        return false;
    }
    let k = age % CYCLE;
    (RIPE_FROM..RIPE_FROM + STAGES[3]).contains(&k)
}

fn ripe_start(t0: i32, t: i32) -> i32 {
    let first = t0 + RIPE_FROM - TRACKER0;
    if t <= first {
        return first;
    }
    let k = (t - first) % CYCLE;
    if k < STAGES[3] { t } else { t + CYCLE - k }
}

fn closest_ripe(baeume: &[Baum], pos: (i32, i32), t: i32) -> Option<usize> {
    let mut best: Option<(i32, usize)> = None;
    for (i, b) in baeume.iter().enumerate() {
        if b.t0 <= t && ripe(b.t0, t) {
            let d = dist(pos, (b.x, b.y));
            if d < REACH && best.is_none_or(|(bd, _)| d < bd) {
                best = Some((d, i));
            }
        }
    }
    best.map(|(_, i)| i)
}

fn next_ripe(baeume: &[Baum], pos: (i32, i32), t: i32, end: i32) -> i32 {
    let mut best = end;
    for b in baeume {
        if dist(pos, (b.x, b.y)) < REACH {
            best = best.min(ripe_start(b.t0, t + 1).max(t + 1));
        }
    }
    best
}

/// food_model.run_farmers: farms (x, y), built[n] the tick farm n stands, arrivals[n] the tick its farmer comes (None = ARRIVAL_STEP
/// * (n + 1)). Returns the apples delivered and the sum of the delivery ticks (for the comparison with Python).
pub fn run_farmers(farms: &[(i32, i32)], pick: i32, walk: i32, end: i32, entry: (i32, i32), built: &[i32], arrivals: Option<&[i32]>)
                   -> (i32, i64) {
    let (food, l) = run_farmers_lieferungen(farms, pick, walk, end, entry, built, arrivals);
    (food, l.iter().map(|&t| t as i64).sum())
}

/// run_farmers with every delivery tick (food_model.run_farmers(..., deliveries=dl)) - the economy model needs them.
pub fn run_farmers_lieferungen(farms: &[(i32, i32)], pick: i32, walk: i32, end: i32, entry: (i32, i32), built: &[i32],
                               arrivals: Option<&[i32]>) -> (i32, Vec<i32>) {
    let mut baeume = Vec::with_capacity(farms.len() * 8);
    for (n, &(x, y)) in farms.iter().enumerate() {
        for j in 0..3 {
            for i in 0..3 {
                if (i, j) != (0, 0) {
                    baeume.push(Baum { x: x + 1 + 4 * i, y: y + 1 + 4 * j, t0: built[n] });
                }
            }
        }
    }
    let mut food = 0;
    let mut lieferungen = Vec::new();
    for (n, &(x, y)) in farms.iter().enumerate() {
        let home = (x + 1, y + 3);
        let arrive = arrivals.map_or(ARRIVAL_STEP * (n as i32 + 1), |a| a[n]);
        let mut t = arrive.max(built[n]) + lauf(KEEP, home, walk);
        let mut pos = home;
        while t < end {
            let mut got = 0;
            let Some(mut baum) = closest_ripe(&baeume, pos, t) else {
                t = next_ripe(&baeume, pos, t, end);
                continue;
            };
            while got < 4 {
                let b = baeume[baum];
                t += lauf(pos, (b.x, b.y), walk);
                pos = (b.x, b.y);
                if !ripe(b.t0, t) {
                    break;
                }
                t += pick;
                got += 1;
                if got < 4 {
                    match closest_ripe(&baeume, pos, t) {
                        Some(i) => baum = i,
                        None => break,
                    }
                }
            }
            if got == 4 {
                t += lauf(pos, entry, walk);
                if t + 3 * DROP > end {
                    break;
                }
                t += 3 * DROP;
                food += 3;
                lieferungen.push(t);
                pos = entry;
            }
            t += lauf(pos, home, walk);
            pos = home;
        }
    }
    (food, lieferungen)
}

/// food_model.simulate_plan(..., blocking=False): built = the planned ticks.
pub fn bewerte(granary: (i32, i32), farms: &[(i32, i32, i32)], pick: i32, walk: i32) -> (i32, i64) {
    let entry = (granary.0 + ENTRY_OFFSET.0, granary.1 + ENTRY_OFFSET.1);
    let xy: Vec<(i32, i32)> = farms.iter().map(|f| (f.0, f.1)).collect();
    let built: Vec<i32> = farms.iter().map(|f| f.2).collect();
    run_farmers(&xy, pick, walk, END, entry, &built, None)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn faelle() -> Vec<((i32, i32), i32, i32, i32, i64, Vec<(i32, i32, i32)>)> {
        include_str!("modell_vergleich.txt").lines().filter(|z| z.starts_with("plan ")).map(|z| {
            let t: Vec<&str> = z.split_whitespace().collect();
            let n = |i: usize| t[i].parse::<i64>().unwrap();
            let farms = t[7].split(';').map(|f| {
                let v: Vec<i32> = f.split(',').map(|s| s.parse().unwrap()).collect();
                (v[0], v[1], v[2])
            }).collect();
            ((n(1) as i32, n(2) as i32), n(3) as i32, n(4) as i32, n(5) as i32, n(6), farms)
        }).collect()
    }

    #[test]
    fn gleich_wie_python() {
        let f = faelle();
        assert!(f.len() >= 6);
        for (g, walk, pick, food, summe, farms) in f {
            assert_eq!(bewerte(g, &farms, pick, walk), (food, summe), "plan with {} farms, walk {} pick {}", farms.len(), walk, pick);
        }
    }

    #[test]
    fn zeit_je_bewertung() {
        // the Python search scores a plan with both settings ((16,110),(17,100)); measured 0.21 s per score in Python (30.11. 19:47)
        let f = faelle();
        let (g, _, _, _, _, farms) = &f[0];
        let runden: u32 = 50; // repetitions only for a stable mean
        let start = std::time::Instant::now();
        let mut s = 0;
        for _ in 0..runden {
            s += bewerte(*g, farms, 110, 16).0 + bewerte(*g, farms, 100, 17).0;
        }
        let je = start.elapsed().as_secs_f64() / runden as f64;
        println!("MODELL_ZEIT {} farms: {:.6} s je Bewertung (2 Einstellungen), Kontrolle {}", farms.len(), je, s);
    }
}
