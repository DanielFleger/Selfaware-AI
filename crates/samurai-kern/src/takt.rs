//! Economy model per tick and hut order in Rust (#367). Daniel 30.11.2026 19:56: "Ja starte und mache alles in rust".
//! 1:1 port of food_economy.economy_takt / simulate_takt / arrivals and takt_erwartung.place_huts (Python) - same rules as the Kern's
//! Takt-Bauer (bauen.rs). Compared with Python in takt_vergleich.txt.

use crate::modell;

pub const START: (i32, i32, i32) = (40, 150, 20); // source: food_economy.START (wood, gold, apples; map "SAI Gruen 10 Farmen")
pub const WOOD_BATCH: i32 = 5; // source: food_economy.WOOD_BATCH (one buy click, ProcessBuyOrSell +5)
pub const WOOD_BATCH_GOLD: i32 = 15; // source: food_economy.WOOD_BATCH_GOLD (price array read 30.11.)
pub const APPLE_GOLD: i32 = 3; // source: food_economy.APPLE_GOLD (15 gold per 5 apples)
pub const KEEP_ROOM: i32 = 10; // source: food_economy.KEEP_ROOM (measured 29.11.)
pub const HOVEL_ROOM: i32 = 8; // source: food_economy.HOVEL_ROOM (measured 29.11.)
pub const ARRIVAL: i32 = 200; // source: food_economy.ARRIVAL (vclock, Wissensstand 13z; lauf40 zuzug every 200 ticks)
pub const EAT_PER_TICK: i64 = 3; // source: food_economy.EAT_PER_TICK (Wissensstand 13ac)
pub const EAT_UNIT: i64 = 15000; // source: food_economy.EAT_UNIT
pub const RESERVE_TICKS: i64 = 400; // source: food_economy.RESERVE_TICKS (two weeks of 200 ticks)
pub const ARRIVAL_FASTEST: i64 = 200; // source: food_economy.ARRIVAL_FASTEST
pub const PICK: i32 = 110; // source: takt_erwartung.PICK (fit of 13 runs, 29.11.)
pub const WALK: i32 = 16; // source: takt_erwartung.WALK (measured 29.11. 22:06)
pub const NEBEN: i32 = 2; // source: takt_erwartung.NEBEN, fakt lauf40c/muetter_kinder_abstand.json

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Art {
    Granary,
    Market,
    Farm,
    Huette,
}

impl Art {
    pub fn kosten(self) -> (i32, i32) {
        match self {
            Art::Farm => (3, 15),   // source: food_economy.FARM_COST, buildingCosts read 30.11.
            Art::Huette => (5, 0),  // source: food_economy.HOVEL_WOOD
            Art::Granary => (5, 0), // source: food_economy.GRANARY_WOOD
            Art::Market => (0, 0),  // source: food_economy TAKT_COSTS market
        }
    }
    pub fn name(self) -> &'static str {
        match self {
            Art::Granary => "granary",
            Art::Market => "market",
            Art::Farm => "farm",
            Art::Huette => "huette",
        }
    }
    pub fn aus(s: &str) -> Option<Art> {
        match s {
            "granary" => Some(Art::Granary),
            "market" => Some(Art::Market),
            "farm" => Some(Art::Farm),
            "huette" => Some(Art::Huette),
            _ => None,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Eintrag {
    pub art: Art,
    pub x: i32,
    pub y: i32,
    pub ab: i32,
}

fn verkauf_menge(b: i32) -> i32 {
    match b {
        b if b < 5 => b,
        b if b < 50 => 5,
        b if b < 100 => 10,
        b if b < 200 => 20,
        _ => 50,
    }
}

pub fn reserve(people: i32, room: i32) -> i32 {
    let soon = (people as i64 + RESERVE_TICKS / ARRIVAL_FASTEST).min(room.max(people) as i64);
    ((soon * EAT_PER_TICK * RESERVE_TICKS + EAT_UNIT - 1) / EAT_UNIT) as i32
}

/// food_economy.arrivals (START_DELAY 0)
pub fn arrivals(n: usize, huts: &[i32], end: i32) -> Vec<i32> {
    let mut out = Vec::with_capacity(n);
    let mut t = 0;
    for k in 1..=n as i32 {
        t += ARRIVAL;
        let room_from = if k <= KEEP_ROOM {
            0
        } else {
            let i = ((k - KEEP_ROOM - 1) / HOVEL_ROOM) as usize;
            huts.get(i).copied().unwrap_or(end)
        };
        t = t.max(room_from);
        out.push(t);
    }
    out
}

/// food_economy.economy_takt: tick each entry stands (None = never) and the hut ticks.
pub fn economy_takt(reihe: &[Eintrag], deliveries: &[i32], end: i32) -> (Vec<Option<i32>>, Vec<i32>) {
    economy_takt_mit(reihe, deliveries, end, Lernwerte::default())
}

pub fn economy_takt_mit(reihe: &[Eintrag], deliveries: &[i32], end: i32, lern: Lernwerte) -> (Vec<Option<i32>>, Vec<i32>) {
    let (start_wood, mut gold, start_apples) = START;
    let (mut wood, mut apples) = if lern.lager_nach_und_nach { (0, 0) } else { (start_wood, start_apples) };
    let gebucht = |t: i32, n: i32| if lern.lager_nach_und_nach { (t * 10 / LAGER_ZEHNTEL).min(n) - ((t - 1).max(0) * 10 / LAGER_ZEHNTEL).min(n) } else { 0 };
    let mut ready: Vec<Option<i32>> = vec![None; reihe.len()];
    let mut huts = Vec::new();
    for (i, e) in reihe.iter().enumerate() {
        if e.ab == 0 && gold >= e.art.kosten().1 {
            gold -= e.art.kosten().1;
            ready[i] = Some(1);
            if e.art == Art::Huette {
                huts.push(1);
            }
        }
    }
    let mut dl = deliveries.to_vec();
    dl.sort_unstable();
    let (mut d, mut eat_acc, mut people) = (0usize, 0i64, 0i32);
    let mut next_arrival = ARRIVAL;
    let (mut gold_next, mut wood_next) = (0, 0);
    let mut first_open = 0;
    for t in 1..=end {
        gold += gold_next;
        wood += wood_next + gebucht(t, start_wood);
        apples += gebucht(t, start_apples);
        gold_next = 0;
        wood_next = 0;
        while d < dl.len() && dl[d] <= t {
            apples += 3;
            d += 1;
        }
        let room = KEEP_ROOM + HOVEL_ROOM * reihe.iter().zip(&ready).filter(|(e, r)| e.art == Art::Huette && r.is_some_and(|r| r <= t)).count() as i32;
        if people < room && t >= next_arrival {
            people += 1;
            next_arrival = t + ARRIVAL;
        } else if people >= room {
            next_arrival = next_arrival.max(t);
        }
        eat_acc += people as i64 * EAT_PER_TICK;
        while eat_acc >= EAT_UNIT && apples > 0 {
            apples -= 1;
            eat_acc -= EAT_UNIT;
        }
        let market = reihe.iter().zip(&ready).any(|(e, r)| e.art == Art::Market && r.is_some_and(|r| r <= t));
        while first_open < reihe.len() && ready[first_open].is_some() {
            first_open += 1;
        }
        for i in first_open..reihe.len() {
            if ready[i].is_some() {
                continue;
            }
            let e = reihe[i];
            let (kw, kg) = e.art.kosten();
            if t < e.ab || gold < kg {
                break;
            }
            let missing = kw - wood;
            if missing > 0 {
                let clicks = (missing + WOOD_BATCH - 1) / WOOD_BATCH;
                if !market || gold - kg < clicks * WOOD_BATCH_GOLD {
                    break;
                }
                gold -= clicks * WOOD_BATCH_GOLD;
                wood_next += clicks * WOOD_BATCH;
                break;
            }
            wood -= kw;
            gold -= kg;
            ready[i] = Some(t + 1);
            if e.art == Art::Huette {
                huts.push(t + 1);
            }
        }
        if market {
            let n = verkauf_menge(apples);
            if n > 0 && apples - n >= reserve(people, room) {
                apples -= n;
                gold_next += n * APPLE_GOLD;
            }
        }
    }
    (ready, huts)
}

/// food_economy.simulate_takt: food, ready ticks, hut ticks.
pub fn simulate_takt(granary: (i32, i32), reihe: &[Eintrag], pick: i32, walk: i32) -> (i32, Vec<Option<i32>>, Vec<i32>) {
    simulate_takt_mit(granary, reihe, pick, walk, Lernwerte::default())
}

pub fn simulate_takt_mit(granary: (i32, i32), reihe: &[Eintrag], pick: i32, walk: i32, lern: Lernwerte) -> (i32, Vec<Option<i32>>, Vec<i32>) {
    let end = modell::END;
    let entry = (granary.0 + modell::ENTRY_OFFSET.0, granary.1 + modell::ENTRY_OFFSET.1);
    let farm_idx: Vec<usize> = reihe.iter().enumerate().filter(|(_, e)| e.art == Art::Farm).map(|(i, _)| i).collect();
    let farms: Vec<(i32, i32)> = farm_idx.iter().map(|&i| (reihe[i].x, reihe[i].y)).collect();
    let (mut dl, mut food): (Vec<i32>, i32) = (Vec::new(), 0);
    let (mut ready, mut huts): (Option<Vec<Option<i32>>>, Vec<i32>) = (None, Vec::new());
    // the path map of the plan once for all rounds (bauer_sim, only when the map's data are loaded)
    let mut wege = crate::bauer_sim::UMGEBUNG.get().map(|u| {
        let geb: Vec<((i32, i32), i32)> = reihe.iter().filter(|e| e.art != Art::Farm)
            .map(|e| ((e.x, e.y), match e.art { Art::Granary => 4, Art::Market => 5, _ => 4 })).collect(); // source: karte_40q.json squares
        crate::bauer_sim::wege_fuer(&farms, granary, &geb, u)
    });
    for _ in 0..8 {
        // rounds: food_economy.simulate_takt rounds=8
        let (nr, nh) = economy_takt_mit(reihe, &dl, end, lern);
        if ready.as_ref() == Some(&nr) && nh == huts {
            break;
        }
        ready = Some(nr);
        huts = nh;
        let r = ready.as_ref().unwrap();
        let built: Vec<i32> = farm_idx.iter().map(|&i| r[i].unwrap_or(end)).collect();
        let mut order: Vec<usize> = (0..farms.len()).collect();
        order.sort_by_key(|&k| (built[k], k));
        let by_rank = arrivals(farms.len(), &huts, end);
        let mut arr = vec![0; farms.len()];
        for (rank, &k) in order.iter().enumerate() {
            arr[k] = by_rank[rank] + lern.verzug;
        }
        // Daniel 30.11.2026 22:16 "Ja, umstellen": with the map's data loaded the farmers follow the game code (bauer_sim.rs, within
        // 2 % of 10 runs) - pick and walk are then the measured ones, the arguments only serve the old model
        let (f, l) = match (crate::bauer_sim::UMGEBUNG.get(), wege.as_mut()) {
            (Some(u), Some(w)) => crate::bauer_sim::alle_mit(&farms, &built, &arr, granary, u, w),
            _ => modell::run_farmers_lieferungen(&farms, pick, walk, end, entry, &built, Some(&arr)),
        };
        food = f;
        dl = l;
    }
    (food, ready.unwrap_or_default(), huts)
}

pub fn luecke(a: (i32, i32, i32), b: (i32, i32, i32)) -> i32 {
    ((b.0 - (a.0 + a.2)).max(a.0 - (b.0 + b.2)).max(b.1 - (a.1 + a.2)).max(a.1 - (b.1 + b.2)).max(-1)) + 1
}

/// takt_erwartung.place_huts: base order granary, market, farms; each hut at tick 0 or every allowed place, best food wins
/// (first one on a tie); a hut never comes before a farm next to it (vorgabe markt_huetten_weg).
pub fn plaziere_huetten(granary: (i32, i32), market: (i32, i32), farms: &[(i32, i32, i32)], hovels: &[(i32, i32)]) -> (Vec<Eintrag>, i32) {
    let mut reihe = vec![Eintrag { art: Art::Granary, x: granary.0, y: granary.1, ab: 0 },
                         Eintrag { art: Art::Market, x: market.0, y: market.1, ab: 0 }];
    reihe.extend(farms.iter().map(|f| Eintrag { art: Art::Farm, x: f.0, y: f.1, ab: f.2 }));
    let mut best_food = simulate_takt(granary, &reihe, PICK, WALK).0;
    for &(hx, hy) in hovels {
        let nachbarn: Vec<usize> = reihe.iter().enumerate()
            .filter(|(_, e)| e.art == Art::Farm && luecke((e.x, e.y, 10), (hx, hy, 4)) <= NEBEN).map(|(i, _)| i).collect();
        let frueh = nachbarn.iter().max().map_or(1, |&m| m) + 1;
        let nur_takt0 = nachbarn.iter().all(|&i| reihe[i].ab == 0);
        let erste = frueh.max(2);
        let mut kandidaten = Vec::new();
        for pos in erste..=reihe.len() {
            for ab in [0, 1] {
                if ab == 0 && (pos != erste || !nur_takt0) {
                    continue;
                }
                let mut c = reihe.clone();
                c.insert(pos, Eintrag { art: Art::Huette, x: hx, y: hy, ab });
                kandidaten.push(c);
            }
        }
        // score all candidates on every core, keep the first best (same tie rule as Python)
        let kerne = std::thread::available_parallelism().map_or(1, |n| n.get());
        let stueck = kandidaten.len().div_ceil(kerne).max(1);
        let mut werte = vec![0; kandidaten.len()];
        std::thread::scope(|s| {
            for (teil, w) in kandidaten.chunks(stueck).zip(werte.chunks_mut(stueck)) {
                s.spawn(move || {
                    for (c, x) in teil.iter().zip(w.iter_mut()) {
                        *x = simulate_takt(granary, c, PICK, WALK).0;
                    }
                });
            }
        });
        let mut beste = 0;
        for i in 1..werte.len() {
            if werte[i] > werte[beste] {
                beste = i;
            }
        }
        reihe = kandidaten.swap_remove(beste);
        best_food = werte[beste];
    }
    (reihe, best_food)
}

#[cfg(test)]
mod tests {
    use super::*;

    struct Fall {
        granary: (i32, i32),
        walk: i32,
        pick: i32,
        food: i32,
        reihe: Vec<Eintrag>,
        ready: Vec<Option<i32>>,
        huts: Vec<i32>,
    }

    fn faelle() -> Vec<Fall> {
        include_str!("takt_vergleich.txt").lines().filter(|z| z.starts_with("takt ")).map(|z| {
            let teile: Vec<&str> = z.split(" | ").collect();
            let k: Vec<i32> = teile[0].split_whitespace().skip(1).map(|s| s.parse().unwrap()).collect();
            let reihe = teile[1].split(';').map(|e| {
                let v: Vec<&str> = e.split(',').collect();
                Eintrag { art: Art::aus(v[0]).unwrap(), x: v[1].parse().unwrap(), y: v[2].parse().unwrap(), ab: v[3].parse().unwrap() }
            }).collect();
            let ready = teile[2].split(',').map(|s| { let v: i32 = s.parse().unwrap(); if v < 0 { None } else { Some(v) } }).collect();
            let huts = if teile[3].trim() == "-" { Vec::new() } else { teile[3].trim().split(',').map(|s| s.parse().unwrap()).collect() };
            Fall { granary: (k[0], k[1]), walk: k[2], pick: k[3], food: k[4], reihe, ready, huts }
        }).collect()
    }

    #[test]
    fn takt_gleich_wie_python() {
        let f = faelle();
        assert!(f.len() >= 6);
        for c in f {
            let (food, ready, huts) = simulate_takt(c.granary, &c.reihe, c.pick, c.walk);
            assert_eq!((food, &ready, &huts), (c.food, &c.ready, &c.huts), "{} entries walk {}", c.reihe.len(), c.walk);
        }
    }

    #[test]
    fn huetten_reihenfolge_wie_python() {
        // plan40w_takt (case 3/4 in the file): the Rust hut order must equal the Python order of takt_erwartung.place_huts
        let f = faelle();
        let c = &f[2];
        let farms: Vec<(i32, i32, i32)> = c.reihe.iter().filter(|e| e.art == Art::Farm).map(|e| (e.x, e.y, e.ab)).collect();
        let market = c.reihe.iter().find(|e| e.art == Art::Market).map(|e| (e.x, e.y)).unwrap();
        let hovels: Vec<(i32, i32)> = vec![(180, 289), (229, 281), (214, 280), (235, 302)]; // plan40w.json hovels, in plan order
        let t = std::time::Instant::now();
        let (reihe, _) = plaziere_huetten(c.granary, market, &farms, &hovels);
        println!("HUETTEN_ZEIT {:.3} s", t.elapsed().as_secs_f64());
        assert_eq!(reihe, c.reihe);
    }
}

#[cfg(test)]
mod zeit {
    #[test]
    fn zeit_je_takt_rechnung() {
        let f = super::tests_daten();
        let t = std::time::Instant::now();
        let runden: u32 = 20; // repetitions only for a stable mean
        for _ in 0..runden {
            super::simulate_takt(f.0, &f.1, super::PICK, super::WALK);
        }
        println!("TAKT_ZEIT {:.4} s je Rechnung ({} Eintraege)", t.elapsed().as_secs_f64() / runden as f64, f.1.len());
    }
}

#[cfg(test)]
fn tests_daten() -> ((i32, i32), Vec<Eintrag>) {
    let z = include_str!("takt_vergleich.txt").lines().filter(|z| z.starts_with("takt ")).nth(2).unwrap();
    let teile: Vec<&str> = z.split(" | ").collect();
    let k: Vec<i32> = teile[0].split_whitespace().skip(1).map(|s| s.parse().unwrap()).collect();
    let reihe = teile[1].split(';').map(|e| {
        let v: Vec<&str> = e.split(',').collect();
        Eintrag { art: Art::aus(v[0]).unwrap(), x: v[1].parse().unwrap(), y: v[2].parse().unwrap(), ab: v[3].parse().unwrap() }
    }).collect();
    ((k[0], k[1]), reihe)
}

// ---------------------------------------------------------------------------------------------------------------------------------
// Daniel 30.11.2026 20:06: "ok dann lass das modell die verspätungen doch selbst rechnen und kennen". The model learns from a run's
// Kern journal (kern_bauen.txt) how long a new peasant waits before he works (zuzug -> ohne_arbeit goes down), and books the start
// goods into the stores one by one as measured (Wissensstand line 2815, 02.11.2026: one stockpile good per 4.1 ticks, granary in
// parallel) instead of all at tick 0.

pub const LAGER_ZEHNTEL: i32 = 41; // source: Wissensstand.md:2815 (measured 02.11.2026: 1 good per 4.1 ticks), in tenths of a tick

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Lernwerte {
    /// ticks from a peasant's arrival until he becomes a worker (median from the journal)
    pub verzug: i32,
    /// start goods booked into the stores one by one (true) instead of all at tick 0 (false = the Python model)
    pub lager_nach_und_nach: bool,
}

/// From a Kern journal: arrival ticks ("zuzug tick T ...") in order, and every drop of "ohne_arbeit" (a peasant got a job) - the oldest
/// waiting peasant is the one who got it. Returns the median wait, or None without data.
pub fn verzug_aus_mitschrift(text: &str) -> Option<i32> {
    let mut wartend: std::collections::VecDeque<i32> = std::collections::VecDeque::new();
    let mut verzug = Vec::new();
    for z in text.lines() {
        let t: Vec<&str> = z.split_whitespace().collect();
        match t.first() {
            Some(&"zuzug") => {
                if let Some(tick) = t.get(2).and_then(|s| s.parse().ok()) {
                    wartend.push_back(tick);
                }
            }
            Some(&"ohne_arbeit") => {
                let (tick, vor, nach) = (t.get(2)?.parse::<i32>().ok()?, t.get(3)?.parse::<i32>().ok()?, t.get(5)?.parse::<i32>().ok()?);
                for _ in 0..(vor - nach).max(0) {
                    if let Some(a) = wartend.pop_front() {
                        verzug.push(tick - a);
                    }
                }
            }
            _ => {}
        }
    }
    if verzug.is_empty() {
        return None;
    }
    verzug.sort_unstable();
    Some(verzug[verzug.len() / 2])
}

#[cfg(test)]
mod lernen {
    use super::*;

    #[test]
    fn verzug_aus_beispiel() {
        let t = "zuzug tick 200 uhr 49 -> 0\nohne_arbeit tick 200 0 -> 1 (leute 1)\nzuzug tick 400 uhr 49 -> 0\nohne_arbeit tick 400 1 -> 2 (leute 2)\nohne_arbeit tick 529 2 -> 1 (leute 2)\n";
        assert_eq!(verzug_aus_mitschrift(t), Some(329));
        assert_eq!(verzug_aus_mitschrift("nichts"), None);
    }

    #[test]
    fn modell_gegen_laeufe() {
        // lauf40b (plan40_takt, measured 1278) and lauf40w (plan40w_takt, measured 1249): model without and with what it learned
        let faelle = include_str!("takt_vergleich.txt").lines().filter(|z| z.starts_with("takt ")).collect::<Vec<_>>();
        for (zeile, lauf, gemessen) in [(0usize, "lauf40b", 1278), (2usize, "lauf40w", 1249)] {
            let z = faelle[zeile];
            let teile: Vec<&str> = z.split(" | ").collect();
            let k: Vec<i32> = teile[0].split_whitespace().skip(1).map(|s| s.parse().unwrap()).collect();
            let reihe: Vec<Eintrag> = teile[1].split(';').map(|e| {
                let v: Vec<&str> = e.split(',').collect();
                Eintrag { art: Art::aus(v[0]).unwrap(), x: v[1].parse().unwrap(), y: v[2].parse().unwrap(), ab: v[3].parse().unwrap() }
            }).collect();
            let pfad = format!("../../data/research/stufe1_messung_20261129/takt_bauer/{}/kern_bauen.txt", lauf);
            let Ok(text) = std::fs::read_to_string(&pfad) else { println!("LERN {} fehlt", lauf); continue };
            let v = verzug_aus_mitschrift(&text).unwrap_or(0);
            let ohne = simulate_takt((k[0], k[1]), &reihe, PICK, WALK).0;
            let nur_verzug = simulate_takt_mit((k[0], k[1]), &reihe, PICK, WALK, Lernwerte { verzug: v, lager_nach_und_nach: false }).0;
            let beides = simulate_takt_mit((k[0], k[1]), &reihe, PICK, WALK, Lernwerte { verzug: v, lager_nach_und_nach: true }).0;
            println!("LERN {} gemessen {} | Modell ohne {} | mit Verzug {} ({} Takte) {} | mit Verzug + Lager {}", lauf, gemessen, ohne, v, v, nur_verzug, beides);
        }
    }
}
