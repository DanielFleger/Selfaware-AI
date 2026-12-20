//! Plan for any map from scratch (#367). Daniel 30.11.2026 22:26 "ich sage dir danach eine karte und du sollst dann den perfekten platz
//! für den kornspeicher und die farmen nehmen und ich sage dir danach auch erst wie viele apfelfarmen du platzieren sollst maximal",
//! 22:27 "ja beides ... alles mit rust".
//! Reads the map package (tools/analysis/kartenpaket.py: campfire, blocked tiles, where the game allows each building), builds a first
//! plan with at most <max> farms, searches with the farmers after the game code and writes <out>.txt and <out>.txt.takt.json for the
//! Kern's Takt-Bauer (food_speed_run).
//! Call: kartenplan <kartenpaket.txt> <max farms> <lern-journal> <generations> <seed> <out.txt>

use samurai_kern::{bauer_sim, suche, takt};

fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 7 {
        eprintln!("kartenplan <kartenpaket.txt> <max farms> <lern-journal> <generations> <seed> <out.txt>");
        std::process::exit(2);
    }
    let text = std::fs::read_to_string(&a[1]).expect("kartenpaket");
    let karte = suche::karte_lesen(&text);
    let u = bauer_sim::umgebung_lesen(&text);
    let max: usize = a[2].parse().expect("max farms");
    let lern = takt::Lernwerte { verzug: takt::verzug_aus_mitschrift(&std::fs::read_to_string(&a[3]).expect("journal")).unwrap_or(0),
                                 lager_nach_und_nach: true };
    println!("erlaubt: farm {} granary {} market {} huette {}; sperren {}; lager {:?}; verzug {}",
             karte.erlaubt.get("farm").map_or(0, |s| s.len()), karte.erlaubt.get("granary").map_or(0, |s| s.len()),
             karte.erlaubt.get("market").map_or(0, |s| s.len()), karte.erlaubt.get("huette").map_or(0, |s| s.len()), karte.block.len(),
             u.lager, lern.verzug);
    // first plans with 0..3 free tiles between farms - all of them seed the search (a dense first plan alone stalled at ~1115 on the
    // test map, 30.11. 22:36)
    // and the granary at several distances from the campfire (nearest spot only gave 1286 on the test map where plan S had 1413)
    let mut starts: Vec<suche::Plan> = Vec::new();
    for ab in [0usize, 30, 100, 200, 400, 800] { // source: my choice - spots along the list of granary spots nearest the campfire
        for l in 0..=2 {
            if let Some(p) = suche::startplan(&karte, max, u.lager, l, ab) {
                starts.push(p);
            }
        }
    }
    let _ = suche::KARTE.set(karte);
    let _ = suche::MAX_FARMEN.set(max);
    let _ = suche::LERN.set(lern);
    let _ = bauer_sim::UMGEBUNG.set(u);
    let gens: usize = a[4].parse().expect("generations");
    let seed: u64 = a[5].parse().expect("seed");
    let t = std::time::Instant::now();
    // optional 7th argument: a known plan (plan.txt) as yardstick and extra start - e.g. plan S on the first map
    if let Some(pfad) = a.get(7) {
        let p = suche::lesen(&std::fs::read_to_string(pfad).expect("plan")).expect("plan format");
        println!("massstab {}: gueltig {} aepfel {:.0}", pfad, suche::valid(&p), suche::score_takt(&p));
        if a.get(8).is_some_and(|s| s == "mit") {
            starts.push(p);
        }
    }
    if starts.is_empty() {
        eprintln!("no first plan fits - fewer farms or another map");
        std::process::exit(3);
    }
    for (i, s) in starts.iter().enumerate() {
        println!("startplan {}: {} farmen, {:.0} aepfel", i, s.farms.len(), suche::score_takt(s));
    }
    // growing (30.11. 22:5x, after random big steps only reached 1225 where plan S has 1413): from each first plan keep the 10
    // farms nearest the granary, then add one farm at a time at the allowed corner that gives the most apples in the simulation -
    // candidates: every allowed corner within 30 of the granary entry that fits (taken in steps of 2 to stay fast)
    // Daniel 30.11.2026 22:58 "wie schachengines ... alle nonsense züge einfach ausschließen und nur die vielversprechensten positionen
    // anschauen", "Ja, so machen": a beam of BREITE partial plans grows one farm per step; candidates (corners next to a farm, grid 10/11 -
    // my choice) are first ordered by a cheap check from measured game rules - how many first picking spots (tree + (2,2), lauf10q/40o)
    // land on a building square or another tree (the farmer then idles 395 ticks, lauf40r) - and only the VORAUSWAHL best go into the
    // simulation
    const BREITE: usize = 5; // source: Daniel 22:58 agreed to "die besten 5 Teilplaene" in my proposal
    const VORAUSWAHL: usize = 24; // source: my choice - one simulation per core on this PC (about 24 threads)
    let mut beam: Vec<(f64, suche::Plan)> = {
        let mut v: Vec<(f64, suche::Plan)> = starts.iter().map(|p| {
            let mut q = p.clone();
            let e = suche::entry(&q);
            q.farms.sort_by_key(|f| (f.0 - e.0).abs().max((f.1 - e.1).abs()));
            q.farms.truncate(10.min(max));
            (suche::score_takt(&q), q)
        }).collect();
        v.sort_by(|a, b| b.0.total_cmp(&a.0));
        v.truncate(BREITE);
        v
    };
    let mut fertig: Vec<(f64, suche::Plan)> = Vec::new();
    while !beam.is_empty() {
        let mut kinder: Vec<suche::Plan> = Vec::new();
        for (w, p) in &beam {
            if p.farms.len() >= max {
                fertig.push((*w, p.clone()));
                continue;
            }
            let mut kandidaten: Vec<(i32, i32)> = Vec::new();
            for f in &p.farms {
                for dx in [-11, -10, 0, 10, 11] {
                    for dy in [-11, -10, 0, 10, 11] {
                        let c = (f.0 + dx, f.1 + dy);
                        if (dx, dy) != (0, 0) && !kandidaten.contains(&c) {
                            kandidaten.push(c);
                        }
                    }
                }
            }
            let mut geordnet: Vec<(usize, suche::Plan)> = kandidaten.iter().filter_map(|&c| {
                let mut q = p.clone();
                q.farms.push((c.0, c.1, 0));
                suche::valid(&q).then(|| (konflikte(&q), q))
            }).collect();
            geordnet.sort_by_key(|x| x.0);
            // and each kept corner with several build ticks over one tree cycle: plan S with every farm at the earliest tick gave 1221
            // instead of 1413 (23:1x) - farms built apart ripen apart, so a farmer finds a ripe tree more often
            const TAKTE: i32 = 8; // source: my choice - the tree cycle (2080 ticks, TreeStageLevels) in 8 steps of 260
            for (_, q) in geordnet.into_iter().take(VORAUSWAHL) {
                for i in 0..TAKTE {
                    let mut r = q.clone();
                    r.farms.last_mut().unwrap().2 = samurai_kern::modell::CYCLE * i / TAKTE;
                    kinder.push(r);
                }
            }
        }
        if kinder.is_empty() {
            fertig.extend(beam.drain(..));
            break;
        }
        let kerne = std::thread::available_parallelism().map_or(1, |n| n.get());
        let stueck = kinder.len().div_ceil(kerne).max(1);
        let mut werte: Vec<(f64, suche::Plan)> = Vec::new();
        std::thread::scope(|sc| {
            let h: Vec<_> = kinder.chunks(stueck).map(|teil| sc.spawn(move || teil.iter().map(|q| (suche::score_takt(q), q.clone())).collect::<Vec<_>>())).collect();
            for x in h {
                werte.extend(x.join().unwrap_or_default());
            }
        });
        werte.sort_by(|a, b| b.0.total_cmp(&a.0));
        // a child that brings fewer apples than its plan stops growing there; equal farm sets count once
        let mut neu: Vec<(f64, suche::Plan)> = Vec::new();
        for (w, q) in werte {
            let mut fs = q.farms.iter().map(|f| (f.0, f.1)).collect::<Vec<_>>();
            fs.sort();
            let doppelt = neu.iter().any(|(_, n)| {
                let mut g = n.farms.iter().map(|f| (f.0, f.1)).collect::<Vec<_>>();
                g.sort();
                g == fs && n.granary == q.granary
            });
            if !doppelt && neu.len() < BREITE {
                neu.push((w, q));
            }
        }
        let bisher = beam.iter().map(|x| x.0).fold(f64::MIN, f64::max);
        fertig.extend(beam.drain(..));
        if neu.first().is_some_and(|x| x.0 > bisher) {
            println!("strahl: {} farmen, bester {:.0}", neu[0].1.farms.len(), neu[0].0);
            beam = neu;
        }
    }
    fertig.sort_by(|a, b| b.0.total_cmp(&a.0));
    let gewachsen: Vec<suche::Plan> = fertig.iter().take(BREITE).map(|x| x.1.clone()).collect();
    if let Some(b) = fertig.first() {
        println!("gewachsen: {} farmen {:.0}", b.1.farms.len(), b.0);
    }
    starts.extend(gewachsen);
    // several independent searches (seed, seed+1, ...): each one ends in its own best plan, the best of them wins
    const SUCHEN: u64 = 3; // source: my choice - runtime about 3 x 1 minute on the test map
    let _ = suche::GEDULD.set(60); // source: my choice - twice STALL; from scratch the search still improved after 30 quiet generations
    let mut alle = Vec::new();
    for i in 0..SUCHEN {
        let (pop, verlauf) = suche::search(&starts, gens, seed + i, true);
        println!("suche {}: best {} farmen {:.0}, generationen {}", seed + i, pop[0].1.farms.len(), pop[0].0, verlauf.len());
        alle.push(pop[0].clone());
    }
    alle.sort_by(|a, b| b.0.total_cmp(&a.0));
    let best = &alle[0].1;
    println!("best {} farmen {:.0}, {:.1} s", best.farms.len(), alle[0].0, t.elapsed().as_secs_f64());
    std::fs::write(&a[6], suche::schreiben(best)).expect("write plan");
    let (gesetzt, _) = takt::plaziere_huetten(best.granary, best.market, &best.farms, &best.hovels);
    let schnell = suche::reihe_schnell(best);
    let f_gesetzt = takt::simulate_takt_mit(best.granary, &gesetzt, takt::PICK, takt::WALK, lern).0;
    let f_schnell = takt::simulate_takt_mit(best.granary, &schnell, takt::PICK, takt::WALK, lern).0;
    let (reihe, food) = if f_schnell > f_gesetzt { (schnell, f_schnell) } else { (gesetzt, f_gesetzt) };
    let rj: Vec<String> = reihe.iter().map(|e| format!("[\"{}\", {}, {}, {}]", e.art.name(), e.x, e.y, e.ab)).collect();
    let fj: Vec<String> = best.farms.iter().map(|f| format!("[{}, {}, {}]", f.0, f.1, f.2)).collect();
    let hj: Vec<String> = best.hovels.iter().map(|h| format!("[{}, {}]", h.0, h.1)).collect();
    let json = format!("{{\"granary\": [{}, {}], \"market\": [{}, {}], \"farms\": [{}], \"hovels\": [{}], \"markt_huetten_weg\": {}, \
                        \"laufart\": \"farmzahl_frei\", \"takt_bauer\": true, \"economy\": true, \"reihe\": [{}], \
                        \"erwartung\": {{\"modell_takt\": {}, \"spielcode_bauern\": true, \"max_farmen\": {}}}}}\n",
                       best.granary.0, best.granary.1, best.market.0, best.market.1, fj.join(", "), hj.join(", "), best.weg, rj.join(", "),
                       food, max);
    std::fs::write(format!("{}.takt.json", a[6]), json).expect("write takt json");
    println!("vorhersage {} aepfel ({} farmen, {} huetten)", food, best.farms.len(), best.hovels.len());
}

/// Cheap check from measured game rules: first picking spots (tree + (2,2)) of all trees that land on a building square (granary 4x4,
/// market 5x5, hut 4x4, farm house 3x3) or on another tree's tile - each one makes a farmer idle for 395 ticks when that tree is his
/// nearest ripe one (lauf40r, 30.11.2026).
fn konflikte(p: &suche::Plan) -> usize {
    let mut gesperrt = std::collections::HashSet::new();
    let mut quadrat = |x: i32, y: i32, g: i32| {
        for dx in 0..g {
            for dy in 0..g {
                gesperrt.insert((x + dx, y + dy));
            }
        }
    };
    quadrat(p.granary.0, p.granary.1, suche::GRANARY);
    quadrat(p.market.0, p.market.1, suche::MARKET);
    for h in &p.hovels {
        quadrat(h.0, h.1, suche::HOVEL);
    }
    for f in &p.farms {
        quadrat(f.0, f.1, 3); // source: karte_40q.json - the farm house blocks 3x3
    }
    let mut baeume = std::collections::HashSet::new();
    for f in &p.farms {
        for j in 0..3 {
            for i in 0..3 {
                if (i, j) != (0, 0) {
                    baeume.insert((f.0 + 1 + 4 * i, f.1 + 1 + 4 * j));
                }
            }
        }
    }
    baeume.iter().filter(|b| {
        let s = (b.0 + 2, b.1 + 2);
        gesperrt.contains(&s) || baeume.contains(&s)
    }).count()
}
