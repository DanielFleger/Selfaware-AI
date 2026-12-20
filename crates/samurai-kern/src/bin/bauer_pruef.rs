//! Farmer by farmer: bauer_sim (game code) against a Kern run (#367, Daniel 30.11.2026 21:13 "Ja, nachbauen").
//! Reads <run>/sim_eingabe.txt (schraeg_probe/sim_eingabe.py): granary entry, campfire, farms with their build tick, trees with rng1,
//! job ticks and the game's "voll" ticks per farmer in order of appearance. Farmer k works at the k-th farm by build tick (the game
//! gives the first free job to the first farm - checked in lauf10q: farmer 63 -> farm (162,322), 64 -> (174,322)).
//! Prints per farmer: rounds in game and sim, mean |difference| of the matched voll ticks, and the sim's food against the game's.
//! Call: bauer_pruef <sim_eingabe.txt> <game food>

use samurai_kern::bauer_sim::{self, Baum};

fn main() {
    let a: Vec<String> = std::env::args().collect();
    let text = std::fs::read_to_string(&a[1]).expect("sim_eingabe");
    let spiel: i32 = a.get(2).and_then(|s| s.parse().ok()).unwrap_or(-1);
    let (mut eingang, mut lager) = ((0, 0), (0, 0));
    let mut farmen: Vec<(i32, i32, i32, i32)> = Vec::new();
    let mut baeume: Vec<Baum> = Vec::new();
    let mut jobs: Vec<i32> = Vec::new();
    let mut voll: Vec<Vec<i32>> = Vec::new();
    let mut boxen = (0, 0, -1, -1);
    let mut gesperrt: Vec<(i32, i32)> = Vec::new();
    for z in text.lines() {
        let w: Vec<i32> = z.split_whitespace().skip(1).filter_map(|s| s.parse().ok()).collect();
        match z.split_whitespace().next() {
            Some("granary") => eingang = (w[0], w[1]),
            Some("lager") => lager = (w[0], w[1]),
            Some("farm") => farmen.push((w[0], w[1], w[2], w[3])),
            Some("tree") => baeume.push(Baum { id: w[0], x: w[1], y: w[2], zaehler0: w[3] & 31, gepflanzt: w[4] }),
            Some("jobs") => jobs = w,
            Some("box") => boxen = (w[0], w[1], w[2], w[3]),
            Some("block") => gesperrt.push((w[0], w[1])),
            Some("voll") => voll.push(w[2..].to_vec()),
            _ => {}
        }
    }
    baeume.sort_by_key(|b| b.id);
    // fourth argument "mittel": every tree with the mean start counter 16 (rng1 & 31 is only known after planting - a prediction
    // before the run has only the mean; modell.rs TRACKER0)
    if a.get(4).is_some_and(|s| s == "mittel") {
        for b in baeume.iter_mut() {
            b.zaehler0 = samurai_kern::modell::TRACKER0;
        }
    }
    // third argument "gerade": straight lines as in step 1 (for the comparison)
    let gerade = a.get(3).is_some_and(|s| s == "gerade");
    let mut wege = bauer_sim::Wege::neu(boxen.0, boxen.1, boxen.2, boxen.3, &gesperrt);
    farmen.sort_by_key(|f| (f.2, f.3));
    let mut essen = 0;
    let mut summe_abw = 0i64;
    let mut paare = 0i64;
    println!("bauer farm runden_spiel runden_sim mittel_abw erste_spiel erste_sim");
    for (k, f) in farmen.iter().enumerate() {
        let Some(&job) = jobs.get(k) else { continue };
        let e = bauer_sim::bauer(&baeume, job, lager, (f.0 + 1, f.1 + 3), eingang, if gerade { None } else { Some(&mut wege) });
        essen += e.aepfel.len() as i32;
        let s = voll.get(k).cloned().unwrap_or_default();
        let n = s.len().min(e.voll.len());
        let abw: i64 = (0..n).map(|i| (s[i] - e.voll[i]).abs() as i64).sum();
        summe_abw += abw;
        paare += n as i64;
        println!("{} ({},{}) {} {} {} {:?} {:?}", k, f.0, f.1, s.len(), e.voll.len(), if n > 0 { abw / n as i64 } else { -1 },
                 &s[..s.len().min(4)], &e.voll[..e.voll.len().min(4)]);
    }
    println!("essen sim {} spiel {} abweichung {}  mittlere abweichung je runde {} takte", essen, spiel, essen - spiel,
             if paare > 0 { summe_abw / paare } else { -1 });
}
