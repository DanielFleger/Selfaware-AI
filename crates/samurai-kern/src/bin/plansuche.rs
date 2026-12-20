//! Plan search in Rust (#367). Daniel 30.11.2026 19:48 "wenn ja weiter in rust", 20:02 "Ja, bauen" (score with the per-tick model).
//!   plansuche <plan.txt> <best.txt> <generations> <seed> [takt]
//! With "takt" every plan is scored with the per-tick model (gold, wood, huts); the best plan then gets the full hut placement and is
//! also written as <best.txt>.takt.json for the run script (food_speed_run, takt_bauer).

use samurai_kern::{suche, takt};

fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 5 {
        eprintln!("plansuche <plan.txt> <best.txt> <generations> <seed> [takt]");
        std::process::exit(2);
    }
    let start = suche::lesen(&std::fs::read_to_string(&a[1]).expect("plan file")).expect("plan text");
    if !suche::valid(&start) {
        eprintln!("start plan is not valid");
        std::process::exit(3);
    }
    let mit_takt = a.get(5).is_some_and(|s| s == "takt");
    // optional 7th argument: a Kern journal (kern_bauen.txt) - the model learns the peasants' wait from it and books the start
    // goods one by one (Daniel 30.11.2026 20:06)
    if let Some(pfad) = a.get(6) {
        let text = std::fs::read_to_string(pfad).expect("journal");
        let lern = takt::Lernwerte { verzug: takt::verzug_aus_mitschrift(&text).unwrap_or(0), lager_nach_und_nach: true };
        println!("gelernt aus {}: verzug {} takte, lager nach und nach", pfad, lern.verzug);
        let _ = suche::LERN.set(lern);
    }
    // optional 8th argument: the map's data (schraeg_probe/umgebung_karte.txt) - then every plan is scored with the farmers after the
    // game code (bauer_sim.rs, Daniel 30.11.2026 22:16 "Ja, umstellen")
    if let Some(pfad) = a.get(7) {
        let u = samurai_kern::bauer_sim::umgebung_lesen(&std::fs::read_to_string(pfad).expect("umgebung"));
        println!("spielcode-bauern: lager {:?}, feste sperren {}", u.lager, u.feste.len());
        let _ = samurai_kern::bauer_sim::UMGEBUNG.set(u);
    }
    let gens: usize = a[3].parse().expect("generations");
    let seed: u64 = a[4].parse().expect("seed");
    let t = std::time::Instant::now();
    let (pop, verlauf) = suche::search(std::slice::from_ref(&start), gens, seed, mit_takt);
    let dauer = t.elapsed().as_secs_f64();
    for (g, m) in verlauf.iter().enumerate() {
        println!("gen {} mean {:.1}", g + 1, m);
    }
    let start_wert = if mit_takt { suche::score_takt(&start) } else { suche::score(&start) };
    println!("start {:.1} best {:.1} generations {} seconds {:.2} per_generation {:.3} takt {}", start_wert, pop[0].0, verlauf.len(), dauer,
             dauer / verlauf.len().max(1) as f64, mit_takt);
    let best = &pop[0].1;
    std::fs::write(&a[2], suche::schreiben(best)).expect("write best");
    if mit_takt {
        let t2 = std::time::Instant::now();
        // the order the Kern builds: the search scored the plan with reihe_schnell; plaziere_huetten may find another hut order - the
        // better of the two is written (30.11.2026 22:2x: with the game-code farmers plaziere_huetten gave 1368 where the search scored 1413)
        let lern = suche::LERN.get().copied().unwrap_or_default();
        let (gesetzt, _) = takt::plaziere_huetten(best.granary, best.market, &best.farms, &best.hovels);
        let schnell = suche::reihe_schnell(best);
        let f_gesetzt = takt::simulate_takt_mit(best.granary, &gesetzt, takt::PICK, takt::WALK, lern).0;
        let f_schnell = takt::simulate_takt_mit(best.granary, &schnell, takt::PICK, takt::WALK, lern).0;
        println!("reihe plaziere_huetten {} reihe_schnell {}", f_gesetzt, f_schnell);
        let (reihe, food) = if f_schnell > f_gesetzt { (schnell, f_schnell) } else { (gesetzt, f_gesetzt) };
        let rj: Vec<String> = reihe.iter().map(|e| format!("[\"{}\", {}, {}, {}]", e.art.name(), e.x, e.y, e.ab)).collect();
        let fj: Vec<String> = best.farms.iter().map(|f| format!("[{}, {}, {}]", f.0, f.1, f.2)).collect();
        let hj: Vec<String> = best.hovels.iter().map(|h| format!("[{}, {}]", h.0, h.1)).collect();
        let json = format!("{{\"granary\": [{}, {}], \"market\": [{}, {}], \"farms\": [{}], \"hovels\": [{}], \"markt_huetten_weg\": {}, \
                            \"laufart\": \"farmzahl_frei\", \"takt_bauer\": true, \"economy\": true, \"reihe\": [{}], \
                            \"erwartung\": {{\"modell_takt\": {}, \"pick\": {}, \"walk\": {}, \"spielcode_bauern\": {}}}}}\n",
                           best.granary.0, best.granary.1, best.market.0, best.market.1, fj.join(", "), hj.join(", "), best.weg, rj.join(", "),
                           food, takt::PICK, takt::WALK, samurai_kern::bauer_sim::UMGEBUNG.get().is_some());
        std::fs::write(format!("{}.takt.json", a[2]), json).expect("write takt json");
        println!("huts placed in {:.3} s, model per tick {}", t2.elapsed().as_secs_f64(), food);
    }
}
