//! Prediction before a run (#367, Daniel 30.11.2026 22:16 "Ja, umstellen"): food of a plan from the plan alone - economy model
//! (takt.rs: gold, wood, huts, people) with the farmers after the game code (bauer_sim.rs), tree counters at their mean. Nothing from
//! the run itself is used, so the result can be compared with the game as a real prediction.
//! Call: vorhersage <umgebung_karte.txt> <lern-journal> <plan.takt.json:game food> ...

use samurai_kern::{bauer_sim, takt};

/// The "reihe" of a plan .takt.json: [["granary", 193, 320, 0], ...] - read by hand, the crate has no JSON library.
fn reihe_lesen(text: &str) -> Vec<takt::Eintrag> {
    let start = text.find("\"reihe\"").expect("reihe");
    let teil = &text[start..];
    let ende = teil.find("]]").map(|i| i + 2).unwrap_or(teil.len());
    let mut v = Vec::new();
    for stueck in teil[..ende].split('[').skip(2) {
        let felder: Vec<&str> = stueck.split(&[',', ']'][..]).map(|s| s.trim().trim_matches('"')).filter(|s| !s.is_empty()).collect();
        if felder.len() >= 4 {
            if let (Some(art), Ok(x), Ok(y), Ok(ab)) = (takt::Art::aus(felder[0]), felder[1].parse(), felder[2].parse(), felder[3].parse()) {
                v.push(takt::Eintrag { art, x, y, ab });
            }
        }
    }
    v
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let u = bauer_sim::umgebung_lesen(&std::fs::read_to_string(&a[1]).expect("umgebung"));
    let lern = takt::Lernwerte { verzug: takt::verzug_aus_mitschrift(&std::fs::read_to_string(&a[2]).expect("journal")).unwrap_or(0),
                                 lager_nach_und_nach: true };
    println!("verzug {} lager {:?} feste sperren {}", lern.verzug, u.lager, u.feste.len());
    let mut alt_modell = Vec::new();
    for arg in &a[3..] {
        let (pfad, spiel) = arg.rsplit_once('|').expect("plan|food");
        let text = std::fs::read_to_string(pfad).expect("plan");
        let reihe = reihe_lesen(&text);
        let granary = reihe.iter().find(|e| e.art == takt::Art::Granary).map(|e| (e.x, e.y)).expect("granary");
        alt_modell.push(takt::simulate_takt_mit(granary, &reihe, takt::PICK, takt::WALK, lern).0);
        println!("plan {} eintraege {} spiel {}", pfad, reihe.len(), spiel);
    }
    let _ = bauer_sim::UMGEBUNG.set(u);
    for (i, arg) in a[3..].iter().enumerate() {
        let (pfad, spiel) = arg.rsplit_once('|').unwrap();
        let spiel: i32 = spiel.parse().unwrap();
        let reihe = reihe_lesen(&std::fs::read_to_string(pfad).unwrap());
        let granary = reihe.iter().find(|e| e.art == takt::Art::Granary).map(|e| (e.x, e.y)).unwrap();
        let t = std::time::Instant::now();
        let neu = takt::simulate_takt_mit(granary, &reihe, takt::PICK, takt::WALK, lern).0;
        println!("{} spiel {} alt {} ({:+.1} %) neu {} ({:+.1} %) {:.3} s", pfad, spiel, alt_modell[i],
                 (alt_modell[i] - spiel) as f64 * 100.0 / spiel as f64, neu, (neu - spiel) as f64 * 100.0 / spiel as f64,
                 t.elapsed().as_secs_f64());
    }
}
