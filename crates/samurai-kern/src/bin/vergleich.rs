//! Model against game, per plan entry (#367). Daniel 30.11.2026 20:22 "gut, dann nächsten lauf mit erwartung zeigen": before the next
//! expectation, see where the model of run 40l (1398) and the game (1332) part. For a plan (best.txt) this builds the same order as
//! plansuche (plaziere_huetten), runs the per-tick model with values learned from a journal, and puts next to each entry the tick the
//! Kern built it in a run journal (lines "bau tick T nr K ...").
//! Call: vergleich <best.txt> <lern-journal> <lauf-journal>

use samurai_kern::{lauf_journal, suche, takt};

fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a.len() < 4 {
        eprintln!("vergleich <best.txt> <lern-journal> <lauf-journal>");
        std::process::exit(2);
    }
    let plan = suche::lesen(&std::fs::read_to_string(&a[1]).expect("plan")).expect("plan format");
    let lern_text = std::fs::read_to_string(&a[2]).expect("lern journal");
    let lern = takt::Lernwerte { verzug: takt::verzug_aus_mitschrift(&lern_text).unwrap_or(0), lager_nach_und_nach: true };
    let lauf = std::fs::read_to_string(&a[3]).expect("run journal");
    let (reihe, _) = takt::plaziere_huetten(plan.granary, plan.market, &plan.farms, &plan.hovels);
    let (food, ready, _) = takt::simulate_takt_mit(plan.granary, &reihe, takt::PICK, takt::WALK, lern);
    let spiel = lauf_journal::bautakte(&lauf, reihe.len());
    println!("lern verzug {} model food {}", lern.verzug, food);
    // Split the error: the farmer model fed with what the game really did.
    // B: game build ticks, arrivals as the model computes them (game hut ticks + verzug)
    // C: game build ticks, farmer starts = the ticks idle peasants got a job in the game (drops of "ohne_arbeit"), first job to
    //    the farm built first
    let farm_idx: Vec<usize> = reihe.iter().enumerate().filter(|(_, e)| e.art == takt::Art::Farm).map(|(i, _)| i).collect();
    let farms: Vec<(i32, i32)> = farm_idx.iter().map(|&i| (reihe[i].x, reihe[i].y)).collect();
    let built: Vec<i32> = farm_idx.iter().map(|&i| spiel[i].unwrap_or(samurai_kern::modell::END)).collect();
    let mut hut_ticks: Vec<i32> = reihe.iter().enumerate().filter(|(_, e)| e.art == takt::Art::Huette)
        .map(|(i, _)| spiel[i].unwrap_or(samurai_kern::modell::END)).collect();
    hut_ticks.sort_unstable();
    let entry = (plan.granary.0 + samurai_kern::modell::ENTRY_OFFSET.0, plan.granary.1 + samurai_kern::modell::ENTRY_OFFSET.1);
    let by_rank: Vec<i32> = takt::arrivals(farms.len(), &hut_ticks, samurai_kern::modell::END).iter().map(|t| t + lern.verzug).collect();
    let arr = lauf_journal::starts_nach_bau(&built, &by_rank, samurai_kern::modell::END);
    let mut order: Vec<usize> = (0..farms.len()).collect();
    order.sort_by_key(|&k| (built[k], k));
    let (food_b, _) = samurai_kern::modell::run_farmers_lieferungen(&farms, takt::PICK, takt::WALK, samurai_kern::modell::END, entry,
                                                                    &built, Some(&arr));
    let jobs = lauf_journal::arbeitsbeginn(&lauf);
    let arr_c = lauf_journal::starts_nach_bau(&built, &jobs, samurai_kern::modell::END);
    let (food_c, dl_c) = samurai_kern::modell::run_farmers_lieferungen(&farms, takt::PICK, takt::WALK, samurai_kern::modell::END, entry,
                                                                    &built, Some(&arr_c));
    // the journal's coordinates must be the plan's (same order), else the comparison is void
    let mut falsch = 0;
    for z in lauf.lines().filter(|z| z.starts_with("bau tick ") || z.starts_with("steht tick ")) {
        let t: Vec<&str> = z.split_whitespace().collect();
        let nr: usize = t[4].parse().unwrap_or(usize::MAX);
        let xy = z.find('(').and_then(|a| z[a..].find(')').map(|b| &z[a + 1..a + b])).unwrap_or("");
        if nr >= reihe.len() || xy != format!("{},{}", reihe[nr].x, reihe[nr].y) {
            falsch += 1;
        }
    }
    println!("journal-zeilen mit anderer lage als der plan: {}", falsch);
    // pick time that makes C equal to a given game result (argument 4), walk stays measured
    if let Some(ziel) = a.get(4).and_then(|s| s.parse::<i32>().ok()) {
        let mut best = (i32::MAX, 0, 0);
        for pick in 90..=160 {
            let f = samurai_kern::modell::run_farmers_lieferungen(&farms, pick, takt::WALK, samurai_kern::modell::END, entry, &built,
                                                                  Some(&arr_c)).0;
            if (f - ziel).abs() < best.0 {
                best = ((f - ziel).abs(), pick, f);
            }
        }
        println!("pick passend zum spiel {}: {} (food {})", ziel, best.1, best.2);
        // Daniel 20:41 "Ja, prüfen": cost of a diagonal step (tenths of a straight one) against this run - food with pick 110 and
        // the pick that would fit; one rule that fits every run with the same pick would explain the gap
        if a.get(5).is_some_and(|s| s == "diag") {
            println!("diag_zehntel food_pick110 pick_passend food_passend");
            for d in [10, 12, 14, 15, 17, 20] { // source: candidate rules - 10 = model so far, 14 = sqrt(2), 20 = only straight steps
                samurai_kern::modell::DIAG_ZEHNTEL.store(d, std::sync::atomic::Ordering::Relaxed);
                let f110 = samurai_kern::modell::run_farmers_lieferungen(&farms, takt::PICK, takt::WALK, samurai_kern::modell::END,
                                                                         entry, &built, Some(&arr_c)).0;
                let mut best = (i32::MAX, 0, 0);
                for pick in 40..=160 {
                    let f = samurai_kern::modell::run_farmers_lieferungen(&farms, pick, takt::WALK, samurai_kern::modell::END,
                                                                          entry, &built, Some(&arr_c)).0;
                    if (f - ziel).abs() < best.0 {
                        best = ((f - ziel).abs(), pick, f);
                    }
                }
                println!("{} {} {} {}", d, f110, best.1, best.2);
            }
            samurai_kern::modell::DIAG_ZEHNTEL.store(10, std::sync::atomic::Ordering::Relaxed);
        }
    }
    println!("B spiel-bautakte + modell-zuzug: food {}", food_b);
    println!("C spiel-bautakte + spiel-arbeitsbeginn ({} jobs): food {}", jobs.len(), food_c);
    println!("arbeitsbeginn spiel {:?}", jobs);
    // Kern 185 journal: "liefer tick T menge M summe S" - apples per month, game against model C (3 apples per model delivery)
    let liefer: Vec<(i32, i64)> = lauf.lines().filter(|z| z.starts_with("liefer tick ")).filter_map(|z| {
        let t: Vec<&str> = z.split_whitespace().collect();
        Some((t.get(2)?.parse().ok()?, t.get(4)?.parse().ok()?))
    }).collect();
    if !liefer.is_empty() {
        const MONAT: i32 = 800; // source: kern_bauen.txt "monat" lines every 800 ticks (bauen.rs month line)
        println!("monat bis_takt spiel modell_C diff spiel_summe modell_summe");
        let (mut ss, mut ms) = (0i64, 0i64);
        let mut ende = MONAT;
        while ende <= samurai_kern::modell::END {
            let s: i64 = liefer.iter().filter(|&&(t, _)| t > ende - MONAT && t <= ende).map(|&(_, m)| m).sum();
            let m: i64 = 3 * dl_c.iter().filter(|&&t| t > ende - MONAT && t <= ende).count() as i64;
            ss += s;
            ms += m;
            println!("{} {} {} {} {} {} {}", ende / MONAT, ende, s, m, s - m, ss, ms);
            ende += MONAT;
        }
    }
    let mut arr_sorted: Vec<i32> = order.iter().map(|&k| arr[k]).collect();
    arr_sorted.truncate(jobs.len().max(1));
    println!("arbeitsbeginn modell(B) {:?}", arr_sorted);
    println!("nr art x y modell spiel spaeter");
    for (i, e) in reihe.iter().enumerate() {
        let m = ready[i];
        let s = spiel[i];
        let d = match (m, s) {
            (Some(m), Some(s)) => (s - m).to_string(),
            _ => "-".into(),
        };
        println!("{} {} {} {} {} {} {}", i, e.art.name(), e.x, e.y, m.map_or("-".into(), |v| v.to_string()),
                 s.map_or("-".into(), |v| v.to_string()), d);
    }
}
