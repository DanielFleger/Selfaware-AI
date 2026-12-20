//! Diagonal-step test on the 10-farm runs of 29.11. (#367). Daniel 30.11.2026 20:41 "Ja, prüfen". Reads alte_laeufe.txt (written by
//! data/research/stufe1_messung_20261129/schraeg_probe/alte_laeufe.py: granary, farms with the tick they really stood, food) and,
//! for every cost of a diagonal step, the pick time that fits each run and the one common pick with the smallest error over all.
//! Farmers start like in the learned model: ranked by build tick, every ARRIVAL ticks, plus the peasants' wait (argument 2).
//! Call: schraeg <alte_laeufe.txt> <verzug> [skip names, comma separated]

use samurai_kern::{lauf_journal, modell, takt};
use std::sync::atomic::Ordering;

struct Lauf {
    name: String,
    food: i32,
    entry: (i32, i32),
    farms: Vec<(i32, i32)>,
    built: Vec<i32>,
    arr: Vec<i32>,
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let text = std::fs::read_to_string(&a[1]).expect("runs");
    let verzug: i32 = a[2].parse().expect("verzug");
    let skip: Vec<&str> = a.get(3).map(|s| s.split(',').collect()).unwrap_or_default();
    let mut laeufe = Vec::new();
    for z in text.lines().filter(|z| z.starts_with("lauf ")) {
        let t: Vec<&str> = z.split_whitespace().collect();
        if skip.contains(&t[1]) {
            println!("ausgelassen {}", t[1]);
            continue;
        }
        let g = (t[5].parse::<i32>().unwrap(), t[6].parse::<i32>().unwrap());
        let f: Vec<(i32, i32, i32)> = t[10].split(';').map(|s| {
            let v: Vec<i32> = s.split(',').map(|x| x.parse().unwrap()).collect();
            (v[0], v[1], v[2])
        }).collect();
        let farms: Vec<(i32, i32)> = f.iter().map(|x| (x.0, x.1)).collect();
        let built: Vec<i32> = f.iter().map(|x| x.2).collect();
        let by_rank: Vec<i32> = takt::arrivals(f.len(), &[], modell::END).iter().map(|t| t + verzug).collect();
        let arr = lauf_journal::starts_nach_bau(&built, &by_rank, modell::END);
        laeufe.push(Lauf { name: t[1].into(), food: t[3].parse().unwrap(),
                           entry: (g.0 + modell::ENTRY_OFFSET.0, g.1 + modell::ENTRY_OFFSET.1), farms, built, arr });
    }
    println!("laeufe {}", laeufe.len());
    for d in [10, 12, 14, 15, 17, 20] { // source: candidate rules - 10 = model so far, 14 = sqrt(2), 20 = only straight steps
        modell::DIAG_ZEHNTEL.store(d, Ordering::Relaxed);
        let picks: Vec<i32> = (40..=160).collect(); // source: search range around the earlier fits (50..133)
        let food: Vec<Vec<i32>> = laeufe.iter().map(|l| picks.iter().map(|&p| {
            modell::run_farmers_lieferungen(&l.farms, p, takt::WALK, modell::END, l.entry, &l.built, Some(&l.arr)).0
        }).collect()).collect();
        let eigen: Vec<i32> = laeufe.iter().enumerate().map(|(i, l)| {
            let k = (0..picks.len()).min_by_key(|&k| (food[i][k] - l.food).abs()).unwrap();
            picks[k]
        }).collect();
        let k = (0..picks.len()).min_by_key(|&k| laeufe.iter().enumerate().map(|(i, l)| (food[i][k] - l.food).abs()).sum::<i32>()).unwrap();
        let fehler: Vec<i32> = laeufe.iter().enumerate().map(|(i, l)| food[i][k] - l.food).collect();
        let summe: i32 = fehler.iter().map(|x| x.abs()).sum();
        println!("diag {} gemeinsamer_pick {} fehlersumme {} eigene_picks {:?} spanne {} fehler_je_lauf {:?}", d, picks[k], summe, eigen,
                 eigen.iter().max().unwrap() - eigen.iter().min().unwrap(), fehler);
    }
    for l in &laeufe {
        println!("lauf {} food {}", l.name, l.food);
    }
}
