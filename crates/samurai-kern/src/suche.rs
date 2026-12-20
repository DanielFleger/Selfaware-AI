//! Plan search in Rust (#367). Daniel 30.11.2026 19:48 "ja, in den kern übertragen und messen dann schauen ob in rust schneller. wenn ja
//! weiter in rust" - Rust scored a 40-farm plan in 0.0019 s against 0.21 s in Python (same results), so the search moves too.
//! A port of food_full_search.py: valid() (same checks, compared plan by plan with Python in suche_vergleich.txt), mutate(), search()
//! with the same population sizes; the children of a generation are scored on all processor cores.

use crate::modell;
use crate::takt;

pub const SETTINGS: [(i32, i32); 2] = [(16, 110), (17, 100)]; // source: food_full_search.SETTINGS (walk, pick)
pub const FARM: i32 = 10; // source: food_full_search.FARM (apple farm 10 x 10, groesse 10 in every build order)
pub const GRANARY: i32 = 4; // source: food_full_search.GRANARY_SIZE
pub const MARKET: i32 = 5; // source: food_full_search.MARKET_SIZE
pub const HOVEL: i32 = 4; // source: food_full_search.HOVEL_SIZE (mapper 54 size 4)
pub const KEEP_BOX: (i32, i32, i32, i32) = (174, 344, 189, 358); // source: food_full_search.KEEP_BOX (x0, y0, x1 excl, y1 excl)
pub const LATEST: i32 = 2 * modell::CYCLE; // source: food_full_search.LATEST (first two tree cycles)
pub const POP: usize = 24; // source: food_full_search.POP
pub const CHILDREN: usize = 48; // source: food_full_search.CHILDREN
pub const STALL: usize = 30; // source: food_full_search.STALL (set 29.11. from three searches that never improved after gen 86)

#[derive(Clone, Debug, PartialEq)]
pub struct Plan {
    pub granary: (i32, i32),
    pub market: (i32, i32),
    pub farms: Vec<(i32, i32, i32)>,
    pub hovels: Vec<(i32, i32)>,
    /// vorgabe markt_huetten_weg (Daniel 30.11.2026 19:29 / 19:36)
    pub weg: bool,
}

pub fn inside_map(x: i32, y: i32, size: i32) -> bool {
    [y, y + size - 1].iter().all(|&yy| (yy - 199).abs() + 6 <= x && x + size - 1 <= 399 - (yy - 200).abs() - 7)
}

fn overlap(a: (i32, i32, i32, i32), b: (i32, i32, i32, i32)) -> bool {
    a.0 < b.0 + b.2 && b.0 < a.0 + a.2 && a.1 < b.1 + b.3 && b.1 < a.1 + a.3
}

pub fn abstand(p: (i32, i32), b: (i32, i32, i32)) -> i32 {
    let (x, y, s) = b;
    (x - p.0).max(0).max(p.0 - (x + s - 1)).max(y - p.1).max(p.1 - (y + s - 1))
}

pub fn entry(p: &Plan) -> (i32, i32) {
    (p.granary.0 + modell::ENTRY_OFFSET.0, p.granary.1 + modell::ENTRY_OFFSET.1)
}

/// Any map (Daniel 30.11.2026 22:26 "ich sage dir danach eine karte und du sollst dann den perfekten platz für den kornspeicher und die
/// farmen nehmen", 22:27 "ja beides"): where the game allows each building (its own placement check, tools/analysis/kartenpaket.py)
/// and the tiles nobody may cross. While it is set, valid() uses it instead of this map's fixed values (inside_map, KEEP_BOX).
#[derive(Debug, Default, Clone)]
pub struct Karte {
    pub erlaubt: std::collections::HashMap<String, std::collections::HashSet<(i32, i32)>>,
    /// the same corners as a list, for drawing a random allowed spot in the search
    pub liste: std::collections::HashMap<String, Vec<(i32, i32)>>,
    pub block: std::collections::HashSet<(i32, i32)>,
}

pub static KARTE: std::sync::OnceLock<Karte> = std::sync::OnceLock::new();
/// the most apple farms a plan may have (Daniel names it with the map); the search may use fewer
pub static MAX_FARMEN: std::sync::OnceLock<usize> = std::sync::OnceLock::new();
/// generations without a better plan before the search stops (kartenplan sets more than STALL: from scratch it needs longer)
pub static GEDULD: std::sync::OnceLock<usize> = std::sync::OnceLock::new();

pub fn karte_lesen(text: &str) -> Karte {
    let mut k = Karte::default();
    for z in text.lines() {
        let t: Vec<&str> = z.split_whitespace().collect();
        match t.as_slice() {
            ["erlaubt", art, x, y] => {
                if let (Ok(x), Ok(y)) = (x.parse(), y.parse()) {
                    k.erlaubt.entry(art.to_string()).or_default().insert((x, y));
                    k.liste.entry(art.to_string()).or_default().push((x, y));
                }
            }
            ["block", x, y] => {
                if let (Ok(x), Ok(y)) = (x.parse(), y.parse()) {
                    k.block.insert((x, y));
                }
            }
            _ => {}
        }
    }
    k
}

fn erlaubt(k: &Karte, art: &str, p: (i32, i32)) -> bool {
    k.erlaubt.get(art).is_some_and(|s| s.contains(&p))
}

pub fn valid(p: &Plan) -> bool {
    if let Some(k) = KARTE.get() {
        return valid_auf(p, k);
    }
    let mut boxes: Vec<(i32, i32, i32)> = vec![(p.granary.0, p.granary.1, GRANARY), (p.market.0, p.market.1, MARKET)];
    boxes.extend(p.farms.iter().map(|f| (f.0, f.1, FARM)));
    boxes.extend(p.hovels.iter().map(|h| (h.0, h.1, HOVEL)));
    let keep = (KEEP_BOX.0, KEEP_BOX.1, KEEP_BOX.2 - KEEP_BOX.0, KEEP_BOX.3 - KEEP_BOX.1);
    let sq = |b: (i32, i32, i32)| (b.0, b.1, b.2, b.2);
    for (i, &b) in boxes.iter().enumerate() {
        if !inside_map(b.0, b.1, b.2) || overlap(sq(b), keep) {
            return false;
        }
        if boxes[i + 1..].iter().any(|&c| overlap(sq(b), sq(c))) {
            return false;
        }
    }
    let (ex, ey) = entry(p);
    let ring = (ex - 1, ey - 1, 3, 3);
    if overlap(ring, keep) || boxes[1..].iter().any(|&c| overlap(ring, sq(c))) {
        return false;
    }
    if p.weg {
        let nah = p.farms.iter().map(|f| abstand((ex, ey), (f.0, f.1, FARM))).max().unwrap_or(0);
        let mut weg = vec![(p.market.0, p.market.1, MARKET)];
        weg.extend(p.hovels.iter().map(|h| (h.0, h.1, HOVEL)));
        if weg.iter().any(|&b| abstand((ex, ey), b) <= nah) {
            return false;
        }
    }
    true
}

/// valid() on a read map: every building where the game allows it, no two buildings on the same tile, the granary entry and the tile
/// around it free (farmers put the apples down there), the market/hut rule (vorgabe markt_huetten_weg) as on the first map.
pub fn valid_auf(p: &Plan, k: &Karte) -> bool {
    if p.farms.is_empty() || MAX_FARMEN.get().is_some_and(|&m| p.farms.len() > m) {
        return false;
    }
    if !erlaubt(k, "granary", p.granary) || !erlaubt(k, "market", p.market) || p.farms.iter().any(|f| !erlaubt(k, "farm", (f.0, f.1)))
        || p.hovels.iter().any(|&h| !erlaubt(k, "huette", h)) {
        return false;
    }
    let mut boxes: Vec<(i32, i32, i32)> = vec![(p.granary.0, p.granary.1, GRANARY), (p.market.0, p.market.1, MARKET)];
    boxes.extend(p.farms.iter().map(|f| (f.0, f.1, FARM)));
    boxes.extend(p.hovels.iter().map(|h| (h.0, h.1, HOVEL)));
    let sq = |b: (i32, i32, i32)| (b.0, b.1, b.2, b.2);
    for (i, &b) in boxes.iter().enumerate() {
        if boxes[i + 1..].iter().any(|&c| overlap(sq(b), sq(c))) {
            return false;
        }
    }
    let (ex, ey) = entry(p);
    let ring = (ex - 1, ey - 1, 3, 3);
    if boxes[1..].iter().any(|&c| overlap(ring, sq(c))) || (0..9).any(|i| k.block.contains(&(ex - 1 + i % 3, ey - 1 + i / 3))) {
        return false;
    }
    if p.weg {
        let nah = p.farms.iter().map(|f| abstand((ex, ey), (f.0, f.1, FARM))).max().unwrap_or(0);
        let mut weg = vec![(p.market.0, p.market.1, MARKET)];
        weg.extend(p.hovels.iter().map(|h| (h.0, h.1, HOVEL)));
        if weg.iter().any(|&b| abstand((ex, ey), b) <= nah) {
            return false;
        }
    }
    true
}

/// A first plan on a read map: the granary at the allowed spot nearest the campfire, then farms one by one at the allowed spot nearest
/// the granary entry that fits, the market and the huts (people: KEEP_ROOM + HOVEL_ROOM per hut, one per farm) beyond the farthest farm.
/// Only a start for the search - my choice of order, not a game rule.
pub fn startplan(k: &Karte, n: usize, lager: (i32, i32), luecke: i32, ab_platz: usize) -> Option<Plan> {
    // luecke: free tiles kept between farms (0..3 tried by kartenplan) - a first plan only, the search moves everything afterwards
    let naechst = |art: &str, z: (i32, i32)| {
        let mut v: Vec<(i32, i32)> = k.erlaubt.get(art).map(|s| s.iter().copied().collect()).unwrap_or_default();
        v.sort_by_key(|&p| ((p.0 - z.0).abs().max((p.1 - z.1).abs()), p));
        v
    };
    let huetten = n.saturating_sub(takt::KEEP_ROOM as usize).div_ceil(takt::HOVEL_ROOM as usize);
    // ab_platz: start with the granary spot this far down the list of spots nearest the campfire (kartenplan tries several)
    for &g in naechst("granary", lager).iter().skip(ab_platz).take(20) {
        let mut p = Plan { granary: g, market: (0, 0), farms: Vec::new(), hovels: Vec::new(), weg: true };
        let e = entry(&p);
        let ring = (e.0 - 1, e.1 - 1, 3, 3);
        let mut belegt: Vec<(i32, i32, i32, i32)> = vec![(g.0, g.1, GRANARY, GRANARY), ring];
        // farms on a regular grid of period FARM + luecke anchored at the granary entry, like the plans that did well on the first map
        // (40o/Plan S: farm corners 10 apart) - nearest grid points first
        let schritt = FARM + luecke;
        for &f in naechst("farm", e).iter().filter(|f| (f.0 - e.0).rem_euclid(schritt) == 0 && (f.1 - e.1).rem_euclid(schritt) == 0) {
            if p.farms.len() == n {
                break;
            }
            if belegt.iter().all(|&b| !overlap((f.0, f.1, FARM, FARM), b)) {
                p.farms.push((f.0, f.1, 0));
                belegt.push((f.0, f.1, FARM, FARM));
            }
        }
        if p.farms.len() < n {
            continue;
        }
        // vorgabe markt_huetten_weg: market and huts farther from the granary entry than every farm - only those are tried
        let nah = p.farms.iter().map(|f| abstand(e, (f.0, f.1, FARM))).max().unwrap_or(0);
        let maerkte: Vec<(i32, i32)> = naechst("market", e).into_iter().filter(|&m| abstand(e, (m.0, m.1, MARKET)) > nah).collect();
        let huette_liste: Vec<(i32, i32)> = naechst("huette", e).into_iter().filter(|&h| abstand(e, (h.0, h.1, HOVEL)) > nah).collect();
        for &m in maerkte.iter().take(400) {
            p.market = m;
            p.hovels.clear();
            for &h in &huette_liste {
                if p.hovels.len() == huetten {
                    break;
                }
                p.hovels.push(h);
                if !valid_auf(&p, k) {
                    p.hovels.pop();
                }
            }
            if p.hovels.len() == huetten && valid_auf(&p, k) {
                return Some(p);
            }
        }
    }
    None
}

/// Daniel 30.11.2026 20:02 "Ja, bauen" on scoring every plan with the per-tick model: the hut order for scoring is quick - each hut
/// right after its last neighbour farm (vorgabe markt_huetten_weg), at tick 0 if it has none or all of them go at tick 0. Only the
/// best plan gets the full hut placement (takt::plaziere_huetten). My simplification for speed, not a game rule.
pub fn reihe_schnell(p: &Plan) -> Vec<takt::Eintrag> {
    use takt::{Art, Eintrag};
    let mut reihe = vec![Eintrag { art: Art::Granary, x: p.granary.0, y: p.granary.1, ab: 0 },
                         Eintrag { art: Art::Market, x: p.market.0, y: p.market.1, ab: 0 }];
    reihe.extend(p.farms.iter().map(|f| Eintrag { art: Art::Farm, x: f.0, y: f.1, ab: f.2 }));
    for &(hx, hy) in &p.hovels {
        let nachbarn: Vec<usize> = reihe.iter().enumerate()
            .filter(|(_, e)| e.art == Art::Farm && takt::luecke((e.x, e.y, FARM), (hx, hy, HOVEL)) <= takt::NEBEN).map(|(i, _)| i).collect();
        let pos = nachbarn.iter().max().map_or(2, |&m| m + 1).max(2);
        let ab = if nachbarn.iter().all(|&i| reihe[i].ab == 0) { 0 } else { 1 };
        reihe.insert(pos, Eintrag { art: Art::Huette, x: hx, y: hy, ab });
    }
    reihe
}

/// What the model learned from the last run's journal (Daniel 20:06 "lass das modell die verspätungen doch selbst rechnen"); set
/// once by the search program, default = nothing learned.
pub static LERN: std::sync::OnceLock<takt::Lernwerte> = std::sync::OnceLock::new();

/// Score with the per-tick model (gold, wood, huts, people), mean over SETTINGS.
pub fn score_takt(p: &Plan) -> f64 {
    let reihe = reihe_schnell(p);
    let lern = LERN.get().copied().unwrap_or_default();
    if crate::bauer_sim::UMGEBUNG.get().is_some() {
        // farmers after the game code: walk and pick are measured, the two SETTINGS of the old model do not apply
        return takt::simulate_takt_mit(p.granary, &reihe, takt::PICK, takt::WALK, lern).0 as f64;
    }
    let s: i32 = SETTINGS.iter().map(|&(walk, pick)| takt::simulate_takt_mit(p.granary, &reihe, pick, walk, lern).0).sum();
    s as f64 / SETTINGS.len() as f64
}

pub fn score(p: &Plan) -> f64 {
    let s: i32 = SETTINGS.iter().map(|&(walk, pick)| modell::bewerte(p.granary, &p.farms, pick, walk).0).sum();
    s as f64 / SETTINGS.len() as f64
}

/// xorshift64* - the search needs only reproducible randomness, no particular generator
pub struct Zufall(u64);

impl Zufall {
    pub fn neu(seed: u64) -> Zufall {
        Zufall(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1)
    }
    fn next(&mut self) -> u64 {
        self.0 ^= self.0 >> 12;
        self.0 ^= self.0 << 25;
        self.0 ^= self.0 >> 27;
        self.0.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }
    pub fn real(&mut self) -> f64 {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }
    pub fn bis(&mut self, n: usize) -> usize {
        (self.next() % n as u64) as usize
    }
    pub fn zwischen(&mut self, a: i32, b: i32) -> i32 {
        a + self.bis((b - a + 1) as usize) as i32
    }
    pub fn gauss(&mut self, sigma: f64) -> f64 {
        let (u, v) = (self.real().max(1e-12), self.real());
        (-2.0 * u.ln()).sqrt() * (2.0 * std::f64::consts::PI * v).cos() * sigma
    }
}

/// food_full_search.mutate (without the two-group delta): granary 20 %, market or a hut 10 %, a farm's place 35 %, a farm's tick 35 %
pub fn mutate(p: &Plan, r: &mut Zufall) -> Plan {
    let mut c = p.clone();
    // big steps on a read map (Daniel 30.11.2026 22:48 "trainieren bis es spontan egal welche karte/anzahl an apfelfarmen auch ans
    // maximum drankommt"): small moves alone stalled at 1314 where plan S has 1413 on the same ground - my choice of steps
    if let Some(k) = KARTE.get() {
        let w = r.real();
        if w < 0.05 {
            let (dx, dy) = (r.zwischen(-3, 3), r.zwischen(-3, 3));
            for f in c.farms.iter_mut() {
                f.0 += dx;
                f.1 += dy;
            }
            return c;
        } else if w < 0.10 {
            if let Some(v) = k.liste.get("farm").filter(|v| !v.is_empty()) {
                let e = entry(&c);
                for _ in 0..50 {
                    let z = v[r.bis(v.len())];
                    if (z.0 - e.0).abs().max((z.1 - e.1).abs()) <= 30 {
                        let i = r.bis(c.farms.len());
                        c.farms[i] = (z.0, z.1, c.farms[i].2);
                        return c;
                    }
                }
            }
        } else if w < 0.13 {
            let (dx, dy) = (r.zwischen(-15, 15), r.zwischen(-15, 15));
            c.granary = (c.granary.0 + dx, c.granary.1 + dy);
            return c;
        } else if w < 0.23 {
            // a build tick anywhere in the first two tree cycles (build ticks are worth ~190 apples on plan S, 23:1x)
            let i = r.bis(c.farms.len());
            c.farms[i].2 = r.zwischen(0, LATEST);
            return c;
        }
    }
    let k = r.real();
    if k < 0.2 {
        c.granary = (c.granary.0 + r.zwischen(-6, 6), c.granary.1 + r.zwischen(-6, 6));
    } else if k < 0.3 {
        let wer = r.bis(1 + c.hovels.len());
        if wer == 0 {
            c.market = (c.market.0 + r.zwischen(-8, 8), c.market.1 + r.zwischen(-8, 8));
        } else {
            let h = c.hovels[wer - 1];
            c.hovels[wer - 1] = (h.0 + r.zwischen(-8, 8), h.1 + r.zwischen(-8, 8));
        }
    } else if k < 0.65 {
        let i = r.bis(c.farms.len());
        let (x, y, t) = c.farms[i];
        c.farms[i] = (x + r.zwischen(-6, 6), y + r.zwischen(-6, 6), t);
    } else if k < 0.95 || KARTE.get().is_none() {
        let i = r.bis(c.farms.len());
        let (x, y, t) = c.farms[i];
        let neu = t + r.gauss(modell::CYCLE as f64 / 8.0) as i32;
        c.farms[i] = (x, y, neu.clamp(0, LATEST));
    } else if r.real() < 0.5 && c.farms.len() > 1 {
        // on a read map the number of farms is free up to MAX_FARMEN (Daniel 22:26 "wie viele apfelfarmen du platzieren sollst maximal")
        c.farms.remove(r.bis(c.farms.len()));
    } else if MAX_FARMEN.get().is_none_or(|&m| c.farms.len() < m) {
        let i = r.bis(c.farms.len());
        let (x, y, _) = c.farms[i];
        c.farms.push((x + r.zwischen(-12, 12), y + r.zwischen(-12, 12), r.zwischen(0, LATEST)));
    }
    c
}

fn bewerte_alle(plaene: Vec<Plan>, mit_takt: bool) -> Vec<(f64, Plan)> {
    let f: fn(&Plan) -> f64 = if mit_takt { score_takt } else { score };
    let kerne = std::thread::available_parallelism().map_or(1, |n| n.get());
    let stueck = plaene.len().div_ceil(kerne).max(1);
    let mut out = Vec::with_capacity(plaene.len());
    std::thread::scope(|s| {
        let haende: Vec<_> = plaene.chunks(stueck).map(|teil| s.spawn(move || teil.iter().map(|p| (f(p), p.clone())).collect::<Vec<_>>())).collect();
        for h in haende {
            out.extend(h.join().unwrap_or_default());
        }
    });
    out
}

/// food_full_search.search: returns the population (best first) and one mean per generation.
pub fn search(seeds: &[Plan], generations: usize, seed: u64, mit_takt: bool) -> (Vec<(f64, Plan)>, Vec<f64>) {
    let mut r = Zufall::neu(seed);
    let mut start: Vec<Plan> = seeds.iter().filter(|p| valid(p)).cloned().collect();
    while start.len() < POP {
        let p = mutate(&seeds[r.bis(seeds.len())], &mut r);
        if valid(&p) {
            start.push(p);
        }
    }
    let mut pop = bewerte_alle(start, mit_takt);
    let (mut best, mut last_better, mut verlauf) = (-1.0, 0, Vec::new());
    for g in 0..generations {
        let mut kinder = Vec::with_capacity(CHILDREN);
        while kinder.len() < CHILDREN {
            let c = mutate(&pop[r.bis(pop.len())].1, &mut r);
            if valid(&c) {
                kinder.push(c);
            }
        }
        pop.extend(bewerte_alle(kinder, mit_takt));
        pop.sort_by(|a, b| b.0.total_cmp(&a.0));
        pop.dedup_by(|a, b| a.1 == b.1);
        pop.truncate(POP);
        verlauf.push(pop[0].0);
        if pop[0].0 > best {
            best = pop[0].0;
            last_better = g;
        } else if g - last_better >= GEDULD.get().copied().unwrap_or(STALL) {
            break;
        }
    }
    (pop, verlauf)
}

/// Plan as text (no JSON parser in the core): "granary x y", "market x y", "weg 0|1", "farm x y t", "huette x y".
pub fn lesen(text: &str) -> Result<Plan, String> {
    let mut p = Plan { granary: (0, 0), market: (0, 0), farms: Vec::new(), hovels: Vec::new(), weg: false };
    for z in text.lines().map(str::trim).filter(|z| !z.is_empty() && !z.starts_with('#')) {
        let t: Vec<&str> = z.split_whitespace().collect();
        let n = |i: usize| t.get(i).and_then(|s| s.parse::<i32>().ok()).ok_or(format!("Zeile ohne Zahl: {}", z));
        match t[0] {
            "granary" => p.granary = (n(1)?, n(2)?),
            "market" => p.market = (n(1)?, n(2)?),
            "weg" => p.weg = n(1)? != 0,
            "farm" => p.farms.push((n(1)?, n(2)?, n(3)?)),
            "huette" => p.hovels.push((n(1)?, n(2)?)),
            _ => return Err(format!("unbekannte Zeile: {}", z)),
        }
    }
    Ok(p)
}

pub fn schreiben(p: &Plan) -> String {
    let mut s = format!("granary {} {}\nmarket {} {}\nweg {}\n", p.granary.0, p.granary.1, p.market.0, p.market.1, p.weg as i32);
    for f in &p.farms {
        s.push_str(&format!("farm {} {} {}\n", f.0, f.1, f.2));
    }
    for h in &p.hovels {
        s.push_str(&format!("huette {} {}\n", h.0, h.1));
    }
    s
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn karte_erlaubt_nur_was_das_spiel_erlaubt() {
        // a made-up map: every corner allowed in a box; one farm corner taken out of the allowed set
        let mut text = String::from("lager 0 50
");
        for (art, g) in [("farm", 10), ("granary", 4), ("market", 5), ("huette", 4)] {
            for x in 0..100 - g {
                for y in 0..100 - g {
                    if !(art == "farm" && (x, y) == (40, 40)) {
                        text.push_str(&format!("erlaubt {} {} {}
", art, x, y));
                    }
                }
            }
        }
        let k = karte_lesen(&text);
        let p = startplan(&k, 6, (0, 50), 0, 0).expect("a first plan fits");
        assert_eq!(p.farms.len(), 6);
        assert!(valid_auf(&p, &k));
        // the same plan on a map where the game does not allow the first farm's corner: only the allowed-check can refuse it
        let mut k2 = k.clone();
        k2.erlaubt.get_mut("farm").unwrap().remove(&(p.farms[0].0, p.farms[0].1));
        assert!(!valid_auf(&p, &k2));
        let mut r = p.clone();
        r.farms[1] = (r.farms[0].0 + 3, r.farms[0].1, 0); // two farms on the same tiles
        assert!(!valid_auf(&r, &k));
    }

    fn faelle() -> Vec<(Plan, bool)> {
        include_str!("suche_vergleich.txt").lines().filter(|z| z.starts_with("plan ")).map(|z| {
            let t: Vec<&str> = z.split_whitespace().collect();
            let n = |i: usize| t[i].parse::<i32>().unwrap();
            let farms = t[7].split(';').map(|f| {
                let v: Vec<i32> = f.split(',').map(|s| s.parse().unwrap()).collect();
                (v[0], v[1], v[2])
            }).collect();
            let hovels = if t[8] == "-" { Vec::new() } else {
                t[8].split(';').map(|h| {
                    let v: Vec<i32> = h.split(',').map(|s| s.parse().unwrap()).collect();
                    (v[0], v[1])
                }).collect()
            };
            (Plan { granary: (n(1), n(2)), market: (n(3), n(4)), farms, hovels, weg: n(5) != 0 }, n(6) != 0)
        }).collect()
    }

    #[test]
    fn pruefung_gleich_wie_python() {
        let f = faelle();
        assert!(f.len() >= 300);
        let falsch: Vec<usize> = f.iter().enumerate().filter(|(_, (p, v))| valid(p) != *v).map(|(i, _)| i).collect();
        assert!(falsch.is_empty(), "{} plans judged differently, first at {:?}", falsch.len(), falsch.first());
        assert!(f.iter().any(|(_, v)| *v) && f.iter().any(|(_, v)| !*v));
    }

    #[test]
    fn text_hin_und_zurueck() {
        let (p, _) = faelle().remove(0);
        assert_eq!(lesen(&schreiben(&p)).unwrap(), p);
    }

    #[test]
    fn huette_hinter_ihrer_nachbarfarm() {
        let p = Plan { granary: (193, 320), market: (175, 288), farms: vec![(188, 326, 0), (230, 300, 1036)], hovels: vec![(230, 311)], weg: true };
        let r = reihe_schnell(&p);
        let h = r.iter().position(|e| e.art == takt::Art::Huette).unwrap();
        let f = r.iter().position(|e| e.art == takt::Art::Farm && e.x == 230).unwrap();
        assert!(h > f);
        assert_eq!(r[h].ab, 1);
    }

    #[test]
    fn mutation_bleibt_im_rahmen() {
        let (p, _) = faelle().remove(0);
        let mut r = Zufall::neu(1);
        for _ in 0..2000 {
            let c = mutate(&p, &mut r);
            assert_eq!(c.farms.len(), p.farms.len());
            assert!(c.farms.iter().all(|f| (0..=LATEST).contains(&f.2) || p.farms.contains(f)));
        }
    }
}
