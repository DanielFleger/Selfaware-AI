//! Apple farmers after the game code (#367, docs/plans/Plan_Apfelbauer_Spielcode.md). Daniel 30.11.2026 21:13 "Ja, nachbauen";
//! goal 20:55 "100% oder so nah wie möglich an 100% vorhersage in dem szenario und in jedem". One rule for every farmer in any layout:
//! UpdateAppleFarmer 0x00553AE0 and selectClosestTree 0x004F3610 (research/native/dekomp_apfel.c, dekomp_baum_004f3610.c), trees after
//! UpdateAppleTree 0x004F26C0. Farmers do not change trees, so each farmer is simulated on his own; times are the ticks a farmer
//! reaches a tile (the step lines of Kern 188 measure exactly that).
//! Step 1 of the plan: walking is the straight-line (Chebyshev) distance x WALK - buildings in the way come in step 3.

use crate::modell;

pub const STUFEN: [i32; 6] = [500, 300, 200, 1000, 40, 40]; // source: TreeStageLevels[15] 0x00B484BC (modell.rs STAGES)
pub const KREIS: i32 = 2080; // source: sum of STUFEN
pub const REIF_AB: i32 = 1000; // source: stage 3 starts after 500 + 300 + 200
pub const REIF_BIS: i32 = 2000; // source: stage 3 lasts 1000
pub const REICHWEITE: i32 = 30; // source: selectClosestTree "iVar2 < 0x1e"
pub const WALK: i32 = 16; // source: step lines lauf10q/lauf40o 30.11.: 16 ticks per tile move (schritte_auswertung.txt)
pub const PFLUECKEN: i32 = 75; // source: lauf10q and lauf40o 30.11. 21:2x - (voll - arrival at the 1st spot - 6 x 16) / 4, median 75.25
pub const ABLEGEN: i32 = 5; // source: UpdateAppleFarmer LOOK_AROUND "4 < updateTickTracker" -> one apple per 5 ticks
pub const TRAGEN: i32 = 3; // source: ComputeGoodsProduced(3), castle builder (Wissensstand 13)
pub const WARTEN_FARM: i32 = 10; // source: UpdateAppleFarmer FIRE_WEAPON "10 < updateTickTracker"
pub const ERSTER_SCHRITT: i32 = 43; // source: step lines lauf10q 30.11.: job tick -> first tile change 43 (41-44)
pub const ENDE: i32 = 19200; // source: modell.rs END (two years)
pub const UNTAETIG: i32 = 395; // source: lauf40r 30.11. 21:31 - state 1 (US_IDLE) lasted 395 ticks in 107 of 107 cases (Kern 190 z-lines)

#[derive(Clone, Copy, Debug)]
pub struct Baum {
    pub id: i32,
    pub x: i32,
    pub y: i32,
    pub zaehler0: i32, // rng1 & 31 (placeAppleTree)
    pub gepflanzt: i32, // tick the farm stood
}

/// Stage 3 at tick t? Checked: 80 of 80 trees of lauf10q end exactly in the read stage with age t - gepflanzt - 1.
pub fn reif(b: &Baum, t: i32) -> bool {
    let alter = t - b.gepflanzt - 1;
    if alter < 0 {
        return false;
    }
    let k = (b.zaehler0 + alter) % KREIS;
    (REIF_AB..REIF_BIS).contains(&k)
}

fn abstand(a: (i32, i32), b: (i32, i32)) -> i32 {
    (a.0 - b.0).abs().max((a.1 - b.1).abs())
}

/// selectClosestTree: the ripe tree with the smallest axis distance (equal: the lowest id), only below REICHWEITE.
pub fn naechster(baeume: &[Baum], pos: (i32, i32), t: i32) -> Option<usize> {
    let mut best: Option<(i32, i32, usize)> = None;
    for (i, b) in baeume.iter().enumerate() {
        if reif(b, t) {
            let d = abstand(pos, (b.x, b.y));
            if best.is_none_or(|(bd, bid, _)| d < bd || (d == bd && b.id < bid)) {
                best = Some((d, b.id, i));
            }
        }
    }
    best.filter(|&(d, _, _)| d < REICHWEITE).map(|(_, _, i)| i)
}

/// The spot beside the tree for the n-th pick. n 1..3 as the code (y+2, x+2, y-2); n 0 measured at (+2,+2) in all 83 + 186 rounds of
/// lauf10q/lauf40o that follow the pattern (the code says x-2 - the difference is not understood yet).
pub fn platz(b: &Baum, n: i32) -> (i32, i32) {
    match n {
        0 => (b.x + 2, b.y + 2),
        1 => (b.x, b.y + 2),
        2 => (b.x + 2, b.y),
        _ => (b.x, b.y - 2),
    }
}

/// Step 3 of the plan: tiles a farmer cannot cross (the building squares, LogicLayer bit 0x400 - karte_40q.json 30.11. 21:2x), and the
/// shortest 8-way path around them (corners may be cut, the target itself may be blocked - a granary entry, a spot). Checked on the 439
/// carry walks of lauf40o: path x 16 + 14 hits the measured walk with median 0 ticks, mean |error| 7.6 (straight line 13.7).
/// Distance fields are kept per target, so each target is searched once.
pub struct Wege {
    x0: i32,
    y0: i32,
    breite: i32,
    hoehe: i32,
    gesperrt: Vec<bool>,
    felder: std::collections::HashMap<(i32, i32), Vec<i32>>,
}

impl Wege {
    pub fn neu(x0: i32, y0: i32, x1: i32, y1: i32, gesperrt: &[(i32, i32)]) -> Wege {
        let (breite, hoehe) = (x1 - x0 + 1, y1 - y0 + 1);
        let mut g = vec![false; (breite * hoehe) as usize];
        for &(x, y) in gesperrt {
            if x >= x0 && x <= x1 && y >= y0 && y <= y1 {
                g[((y - y0) * breite + (x - x0)) as usize] = true;
            }
        }
        Wege { x0, y0, breite, hoehe, gesperrt: g, felder: std::collections::HashMap::new() }
    }

    /// A building tile: the game cannot send a farmer there (setDestinationForUnit fails).
    pub fn gesperrt(&self, p: (i32, i32)) -> bool {
        self.index(p).is_some_and(|i| self.gesperrt[i])
    }

    fn index(&self, p: (i32, i32)) -> Option<usize> {
        let (x, y) = (p.0 - self.x0, p.1 - self.y0);
        if x >= 0 && y >= 0 && x < self.breite && y < self.hoehe { Some((y * self.breite + x) as usize) } else { None }
    }

    /// Tiles on the shortest path from a to b (straight-line distance when either lies outside the map box or no path exists).
    pub fn laenge(&mut self, a: (i32, i32), b: (i32, i32)) -> i32 {
        let luft = abstand(a, b);
        let (Some(ia), Some(ib)) = (self.index(a), self.index(b)) else { return luft };
        if !self.felder.contains_key(&b) {
            let mut d = vec![-1; self.gesperrt.len()];
            let mut q = std::collections::VecDeque::new();
            d[ib] = 0;
            q.push_back(b);
            while let Some(c) = q.pop_front() {
                let dc = d[self.index(c).unwrap()];
                for dx in -1..=1 {
                    for dy in -1..=1 {
                        let n = (c.0 + dx, c.1 + dy);
                        if let Some(i) = self.index(n) {
                            if d[i] < 0 && !self.gesperrt[i] {
                                d[i] = dc + 1;
                                q.push_back(n);
                            }
                        }
                    }
                }
            }
            self.felder.insert(b, d);
        }
        let v = self.felder[&b][ia];
        if v >= 0 { v } else { luft }
    }
}

fn weg(wege: &mut Option<&mut Wege>, a: (i32, i32), b: (i32, i32)) -> i32 {
    match wege {
        Some(w) => w.laenge(a, b),
        None => abstand(a, b),
    }
}

#[derive(Debug, Default, Clone)]
pub struct Ergebnis {
    pub voll: Vec<i32>,       // ticks the farmer started carrying (end of a picking round)
    pub aepfel: Vec<i32>,     // tick of every apple put into the granary
    pub lieferungen: Vec<i32>, // tick each load of TRAGEN apples is complete (the economy model books 3 apples per entry)
}

/// What the map gives besides the plan: the campfire tile where farmers appear and the fixed blocked tiles (keep). Read from a data
/// file (schraeg_probe/umgebung_karte.txt) by the plan search; while it is not set, the economy model uses the old farmer model.
#[derive(Debug, Clone, Default)]
pub struct Umgebung {
    pub lager: (i32, i32),
    pub feste: Vec<(i32, i32)>,
}

pub static UMGEBUNG: std::sync::OnceLock<Umgebung> = std::sync::OnceLock::new();

pub fn umgebung_lesen(text: &str) -> Umgebung {
    let mut u = Umgebung::default();
    for z in text.lines() {
        let w: Vec<i32> = z.split_whitespace().skip(1).filter_map(|s| s.parse().ok()).collect();
        match z.split_whitespace().next() {
            Some("lager") if w.len() == 2 => u.lager = (w[0], w[1]),
            Some("block") if w.len() == 2 => u.feste.push((w[0], w[1])),
            _ => {}
        }
    }
    u
}

/// The 8 trees of a farm at (x, y) in the game's order (placeAppleTree loop: rows y, then x, without the corner with the house) -
/// checked against trees_end.json of lauf10q (tree 1 (167,323), 2 (171,323), 3 (163,327) for the farm at (162,322)).
pub fn baeume_der_farmen(farms: &[(i32, i32)], built: &[i32], zaehler0: i32) -> Vec<Baum> {
    let mut order: Vec<usize> = (0..farms.len()).collect();
    order.sort_by_key(|&k| (built[k], k));
    let mut v = Vec::with_capacity(farms.len() * 8);
    for &k in &order {
        let (x, y) = farms[k];
        for j in 0..3 {
            for i in 0..3 {
                if (i, j) != (0, 0) {
                    v.push(Baum { id: v.len() as i32 + 1, x: x + 1 + 4 * i, y: y + 1 + 4 * j, zaehler0, gepflanzt: built[k] });
                }
            }
        }
    }
    v
}

/// All farmers of a plan: farm k (position, tick it stands, tick its farmer starts), the granary and the other buildings (corner, size).
/// Returns the apples put into the granary up to ENDE and the load ticks for the economy model.
pub fn alle(farms: &[(i32, i32)], built: &[i32], starts: &[i32], granary: (i32, i32), gebaeude: &[((i32, i32), i32)], u: &Umgebung)
            -> (i32, Vec<i32>) {
    let mut wege = wege_fuer(farms, granary, gebaeude, u);
    alle_mit(farms, built, starts, granary, u, &mut wege)
}

/// The path map of a plan - it depends only on where the buildings stand, so one map serves every round of the economy model.
pub fn wege_fuer(farms: &[(i32, i32)], granary: (i32, i32), gebaeude: &[((i32, i32), i32)], u: &Umgebung) -> Wege {
    const HAUS: i32 = 3; // source: karte_40q.json - the farm house blocks 3x3 at the farm's corner (LogicLayer 0x400)
    const RAND: i32 = 15; // source: my choice - margin around the plan for the path search box (spots lie 2 beyond trees, paths may go round)
    let mut gesperrt: Vec<(i32, i32)> = u.feste.clone();
    let mut punkte: Vec<(i32, i32)> = vec![u.lager, granary];
    for &(x, y) in farms {
        punkte.push((x, y));
        punkte.push((x + 10, y + 10));
        for dx in 0..HAUS {
            for dy in 0..HAUS {
                gesperrt.push((x + dx, y + dy));
            }
        }
    }
    for &((x, y), g) in gebaeude {
        punkte.push((x, y));
        for dx in 0..g {
            for dy in 0..g {
                gesperrt.push((x + dx, y + dy));
            }
        }
    }
    let x0 = punkte.iter().map(|p| p.0).min().unwrap_or(0) - RAND;
    let y0 = punkte.iter().map(|p| p.1).min().unwrap_or(0) - RAND;
    let x1 = punkte.iter().map(|p| p.0).max().unwrap_or(0) + RAND;
    let y1 = punkte.iter().map(|p| p.1).max().unwrap_or(0) + RAND;
    Wege::neu(x0, y0, x1, y1, &gesperrt)
}

pub fn alle_mit(farms: &[(i32, i32)], built: &[i32], starts: &[i32], granary: (i32, i32), u: &Umgebung, wege: &mut Wege)
                -> (i32, Vec<i32>) {
    let eingang = (granary.0 + modell::ENTRY_OFFSET.0, granary.1 + modell::ENTRY_OFFSET.1);
    let baeume = baeume_der_farmen(farms, built, modell::TRACKER0);
    let (mut essen, mut lieferungen) = (0, Vec::new());
    for k in 0..farms.len() {
        if built[k] >= ENDE || starts[k] >= ENDE {
            continue;
        }
        let e = bauer(&baeume, starts[k], u.lager, (farms[k].0 + 1, farms[k].1 + 3), eingang, Some(&mut *wege));
        essen += e.aepfel.len() as i32;
        lieferungen.extend(e.lieferungen);
    }
    (essen, lieferungen)
}

/// One farmer: job tick, the campfire tile he starts from, his workplace (farm entry) and the granary entry.
pub fn bauer(baeume: &[Baum], job: i32, lager: (i32, i32), heim: (i32, i32), eingang: (i32, i32), mut wege: Option<&mut Wege>)
             -> Ergebnis {
    let mut e = Ergebnis::default();
    let mut t = job + ERSTER_SCHRITT + (weg(&mut wege, lager, heim) - 1).max(0) * WALK;
    let mut pos = heim;
    while t < ENDE {
        // state 0 at the workplace
        let Some(mut b) = naechster(baeume, pos, t) else {
            t += 1; // idle (free-time walking) - its length is not read yet; tried again next tick
            continue;
        };
        // lauf40r 30.11. 21:3x: when the first spot lies on a building (78 of 111) or on another tree's tile (31 of 111) the game cannot
        // set the destination - the farmer goes idle (state 1) for UNTAETIG ticks and decides again; when he walked, the spot was free in
        // 548 of 552 cases (UpdateAppleFarmer: setDestinationForUnit == FALSE -> US_IDLE)
        let ziel0 = platz(&baeume[b], 0);
        let auf_baum = baeume.iter().any(|x| (x.x, x.y) == ziel0);
        if auf_baum || wege.as_ref().is_some_and(|w| w.gesperrt(ziel0)) {
            t += UNTAETIG;
            continue;
        }
        let mut n = 0;
        let mut zurueck_mit_aepfeln = false;
        loop {
            let ziel = platz(&baeume[b], n);
            t += weg(&mut wege, pos, ziel) * WALK;
            pos = ziel;
            if !reif(&baeume[b], t) {
                zurueck_mit_aepfeln = n > 0; // first tree: AIM home without apples; later: RELOAD
                break;
            }
            t += PFLUECKEN;
            n += 1;
            if n == 4 {
                break;
            }
            match naechster(baeume, pos, t) {
                Some(i) => b = i,
                None => {
                    zurueck_mit_aepfeln = true;
                    break;
                }
            }
        }
        if n == 4 || zurueck_mit_aepfeln {
            if n < 4 {
                t += weg(&mut wege, pos, heim) * WALK + WARTEN_FARM; // RELOAD to the workplace, FIRE waits 10
                pos = heim;
            }
            e.voll.push(t);
            t += weg(&mut wege, pos, eingang) * WALK;
            pos = eingang;
            for k in 1..=TRAGEN {
                if t + k * ABLEGEN <= ENDE {
                    e.aepfel.push(t + k * ABLEGEN);
                }
            }
            if t + TRAGEN * ABLEGEN <= ENDE {
                e.lieferungen.push(t + TRAGEN * ABLEGEN);
            }
            t += TRAGEN * ABLEGEN;
        }
        t += weg(&mut wege, pos, heim) * WALK; // AIM back to the workplace
        pos = heim;
    }
    e
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn baum_reift_nach_der_tabelle() {
        let b = Baum { id: 1, x: 0, y: 0, zaehler0: 0, gepflanzt: 0 };
        assert!(!reif(&b, 1000)); // age 999
        assert!(reif(&b, 1001)); // age 1000 = start of stage 3
        assert!(!reif(&b, 2001));
        assert!(reif(&b, 1001 + KREIS));
    }

    #[test]
    fn erster_platz_auf_gebaeude_heisst_untaetig() {
        // one tree at (20,20), ripe from tick 0 to 999: with its first spot (22,22) free the farmer picks it; with a building on the
        // spot he stays idle (UNTAETIG each time) and never picks it - the game can never send him there
        let b = Baum { id: 1, x: 20, y: 20, zaehler0: 0, gepflanzt: -1001 };
        let mut frei = Wege::neu(0, 0, 40, 40, &[]);
        let a = bauer(&[b], 0, (20, 30), (20, 30), (25, 35), Some(&mut frei));
        let mut zu = Wege::neu(0, 0, 40, 40, &[(22, 22)]);
        let c = bauer(&[b], 0, (20, 30), (20, 30), (25, 35), Some(&mut zu));
        assert!(!a.voll.is_empty());
        assert!(c.voll.is_empty() && c.aepfel.is_empty());
    }

    #[test]
    fn weg_um_gesperrte_felder() {
        // a wall x=5, y=0..15 between (0,4) and (10,4): straight line 10, around the end of the wall via (5,16): 12 + 12
        let wand: Vec<(i32, i32)> = (0..=15).map(|y| (5, y)).collect();
        let mut w = Wege::neu(0, 0, 20, 20, &wand);
        assert_eq!(w.laenge((0, 4), (10, 4)), 24);
        let mut frei = Wege::neu(0, 0, 20, 20, &[]);
        assert_eq!(frei.laenge((0, 4), (10, 4)), 10);
        assert_eq!(frei.laenge((30, 30), (0, 0)), 30); // outside the box: straight line
    }

    #[test]
    fn gleicher_abstand_kleinste_nummer() {
        let a = Baum { id: 5, x: 10, y: 0, zaehler0: 0, gepflanzt: 0 };
        let c = Baum { id: 2, x: -10, y: 0, zaehler0: 0, gepflanzt: 0 };
        assert_eq!(naechster(&[a, c], (0, 0), 1500), Some(1));
        let fern = Baum { id: 1, x: 30, y: 0, zaehler0: 0, gepflanzt: 0 };
        assert_eq!(naechster(&[fern], (0, 0), 1500), None); // not below 30
    }
}
