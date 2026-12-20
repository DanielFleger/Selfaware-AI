//! Pick time fitted to every run (#367). Daniel 30.11.2026 20:51 "ja anpassen dann sollte es ja eigentlich 100% stimmen": the model
//! walks with the measured 16.3 / 17.0 ticks per straight / diagonal tile (LAUF_ZEHNTEL), and the pick time is fitted to all runs
//! together - the 10-farm runs of 29.11. (alte_laeufe.txt) and the Kern runs 40w/40l/40m/40n (farms, build ticks and farmer starts
//! from their journals). Prints, per run, the game's food, the model before (walk 16, pick 110) and after (measured walk, common pick).
//! Call: pflueck_fit <alte_laeufe.txt> <verzug> <skip,names> <plan.txt:journal:food:name> ...

use samurai_kern::{lauf_journal, modell, suche, takt};
use std::sync::atomic::Ordering;

struct Lauf {
    name: String,
    food: i32,
    entry: (i32, i32),
    farms: Vec<(i32, i32)>,
    built: Vec<i32>,
    arr: Vec<i32>,
}

fn starts(built: &[i32], ab: &[i32]) -> Vec<i32> {
    lauf_journal::starts_nach_bau(built, ab, modell::END)
}

fn alte(text: &str, verzug: i32, skip: &[&str]) -> Vec<Lauf> {
    let mut out = Vec::new();
    for z in text.lines().filter(|z| z.starts_with("lauf ")) {
        let t: Vec<&str> = z.split_whitespace().collect();
        if skip.contains(&t[1]) {
            continue;
        }
        let g = (t[5].parse::<i32>().unwrap(), t[6].parse::<i32>().unwrap());
        let f: Vec<(i32, i32, i32)> = t[10].split(';').map(|s| {
            let v: Vec<i32> = s.split(',').map(|x| x.parse().unwrap()).collect();
            (v[0], v[1], v[2])
        }).collect();
        let built: Vec<i32> = f.iter().map(|x| x.2).collect();
        let ab: Vec<i32> = takt::arrivals(f.len(), &[], modell::END).iter().map(|a| a + verzug).collect();
        out.push(Lauf { name: t[1].into(), food: t[3].parse().unwrap(), entry: (g.0 + modell::ENTRY_OFFSET.0, g.1 + modell::ENTRY_OFFSET.1),
                        farms: f.iter().map(|x| (x.0, x.1)).collect(), arr: starts(&built, &ab), built });
    }
    out
}

fn kern(arg: &str) -> Lauf {
    // "plan|journal|food|name" - '|' because Windows paths contain ':'
    let t: Vec<&str> = arg.split('|').collect();
    let plan = suche::lesen(&std::fs::read_to_string(t[0]).expect("plan")).expect("plan format");
    let lauf = std::fs::read_to_string(t[1]).expect("journal");
    let (reihe, _) = takt::plaziere_huetten(plan.granary, plan.market, &plan.farms, &plan.hovels);
    let spiel = lauf_journal::bautakte(&lauf, reihe.len());
    let idx: Vec<usize> = reihe.iter().enumerate().filter(|(_, e)| e.art == takt::Art::Farm).map(|(i, _)| i).collect();
    let built: Vec<i32> = idx.iter().map(|&i| spiel[i].unwrap_or(modell::END)).collect();
    let ab = lauf_journal::arbeitsbeginn(&lauf);
    Lauf { name: t[3].into(), food: t[2].parse().unwrap(), entry: (plan.granary.0 + modell::ENTRY_OFFSET.0, plan.granary.1 + modell::ENTRY_OFFSET.1),
           farms: idx.iter().map(|&i| (reihe[i].x, reihe[i].y)).collect(), arr: starts(&built, &ab), built }
}

fn food(l: &Lauf, pick: i32) -> i32 {
    modell::run_farmers_lieferungen(&l.farms, pick, takt::WALK, modell::END, l.entry, &l.built, Some(&l.arr)).0
}

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let verzug: i32 = a[2].parse().expect("verzug");
    let skip: Vec<&str> = a[3].split(',').collect();
    let mut laeufe = alte(&std::fs::read_to_string(&a[1]).expect("alte"), verzug, &skip);
    for k in &a[4..] {
        laeufe.push(kern(k));
    }
    // before: the model as it was (walk 16 straight = diagonal, pick 110)
    modell::GERADE_ZEHNTEL.store(0, Ordering::Relaxed);
    let vorher: Vec<i32> = laeufe.iter().map(|l| food(l, takt::PICK)).collect();
    let gesetzt = modell::lauf_aus_umgebung();
    println!("laufzeit zehntel {:?} laeufe {}", gesetzt, laeufe.len());
    let picks: Vec<i32> = (40..=160).collect(); // source: search range around the earlier fits (50..133)
    let tab: Vec<Vec<i32>> = laeufe.iter().map(|l| picks.iter().map(|&p| food(l, p)).collect()).collect();
    let fehler = |k: usize| laeufe.iter().enumerate().map(|(i, l)| (tab[i][k] - l.food).abs()).sum::<i32>();
    let k = (0..picks.len()).min_by_key(|&k| fehler(k)).unwrap();
    let rel = |k: usize| laeufe.iter().enumerate().map(|(i, l)| (tab[i][k] - l.food).abs() as f64 / l.food as f64).sum::<f64>()
        / laeufe.len() as f64 * 100.0;
    println!("gemeinsamer pick {} fehlersumme {} mittlerer fehler {:.1} %", picks[k], fehler(k), rel(k));
    let vs: i32 = laeufe.iter().zip(&vorher).map(|(l, v)| (v - l.food).abs()).sum();
    println!("vorher (walk 16, pick {}): fehlersumme {}", takt::PICK, vs);
    println!("lauf spiel vorher nachher abw_vorher abw_nachher eigener_pick");
    for (i, l) in laeufe.iter().enumerate() {
        let eigen = picks[(0..picks.len()).min_by_key(|&j| (tab[i][j] - l.food).abs()).unwrap()];
        println!("{} {} {} {} {} {} {}", l.name, l.food, vorher[i], tab[i][k], vorher[i] - l.food, tab[i][k] - l.food, eigen);
    }
}
