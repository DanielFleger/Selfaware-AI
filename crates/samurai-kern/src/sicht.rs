//! Kern 129 (Daniel 22.11.2026 18:27 "die Spielberechnungen finden", 18:49 "gerne" - Sichtformel in den Kern): Sichtlinie genau so, wie
//! das Spiel sie rechnet. Nachbau Zeile fuer Zeile des Spielcodes (gleich services/sichtlinie_spiel.py, dort mit Quellen):
//!   arrowShootingRelated 0x404A10       frei, wenn die Linie Schuetze -> Ziel ODER Ziel -> Schuetze offen ist
//!   computeLineOfSightDistance 0x402E20 Bresenham in Achtelfeldern, jeder 2. Schritt geprueft; gesperrt, wenn die gerade Linie zwischen
//!                                       den beiden Hoehen unter der Feldhoehe liegt
//!   returnSomeHeight 0x4FF990           Feldhoehe = Gelaende + Gebaeudehoehe der Art (Tabelle 0x5BB910) / Turm-, Bergfried-,
//!                                       Torhaushoehe / Baum (+50, +70)
//!   recomputeUnitStandingHeight 0x52F0D0 Standhoehe (Boden, Mauer, Treppe, Gebaeude, Turm); acquireShootTarget: Schuetze +30, Ziel +26
//! Gegen den Sandkasten gehalten (22.11.): 480 von 491 gemessenen Aufstellungen, Gegenproben mit Vorhersage vor dem Lauf: Sicht 34/34.

use crate::gruppe::Karte;

pub const L_BAUM_ODER_SPERRE: u32 = 0x80;
pub const L_MAUER: u32 = 0x100;
pub const L_GEBAEUDE: u32 = 0x400;
pub const L_TREPPE: u32 = 0x800;
pub const L_TURM: u32 = 0x1000_0000;
const EIGENES_BAUWERK: u32 = 0x40_0300;
const DURCHSCHAUBAR_AM_START: u32 = 0x40_0200;
const SCHUETZE_PLUS: i32 = 0x1E;
const ZIEL_PLUS: i32 = 0x1A;
const HOCH: i32 = 0x36;
const JAEGERHUETTE: i32 = 7;

/// getBuildingHeightForBuildingID 0x409DB0 (Schalter im Code, Laufzeit-Gebaeudearten)
pub fn turm_hoehe(art: i32) -> i32 {
    match art {
        40 => 0x40,
        41 => 0x5C,
        42 => 0xBE,
        45 | 46 => 0x80,
        74 => 0x128,
        75 => 0x94,
        76 => 0xB4,
        77 | 78 => 0xC0,
        _ => 0,
    }
}

/// Gebaeudehoehe je Art, am 22.11.2026 aus dem laufenden Spiel gelesen (0x5BB910, Instanz team-liga, Datei
/// data/research/sichtformel_20261122/hoehentabelle_speicher.txt). Nur Vorgabe fuer Karten ohne Spiel (Tests) - die SpielKarte liest
/// die Tabelle selbst aus dem Speicher.
pub fn hoehe_gemessen(art: i32) -> i32 {
    match art {
        1 | 2 => 55,
        3 | 7 | 8 | 28 | 30 | 31 | 32 | 33 | 107 => 40,
        9 | 106 => 84,
        11 => 85,
        12..=18 | 34 => 75,
        19 | 23 => 80,
        22 => 95,
        24 | 25 | 26 | 35 => 70,
        36 => 90,
        37 | 38 => 100,
        69 => 200,
        70 => 65,
        _ => 0,
    }
}

/// Art des Gebaeudes nr (Karte liest sie aus dem Spiel; im Test liefert sie die Lage)
pub type ArtVon<'a> = &'a dyn Fn(i32) -> i32;

/// Art des Gebaeudes nr: zuerst die Karte (im Spiel aus dem Speicher), sonst die Lage (art_von)
fn art<K: Karte>(k: &K, art_von: ArtVon, nr: i32) -> i32 {
    let a = k.geb_art(nr);
    if a >= 0 { a } else { art_von(nr) }
}

/// returnSomeHeight(feld, 1) - die Hoehe, mit der die Sichtlinie rechnet
pub fn feld_hoehe<K: Karte>(k: &K, art_von: ArtVon, f: (i32, i32)) -> i32 {
    let lg = k.logik(f.0, f.1);
    let h = k.hoehe(f.0, f.1);
    if lg & L_TURM != 0 {
        return h + turm_hoehe(art(k, art_von, k.geb(f.0, f.1)));
    }
    if lg & L_GEBAEUDE == 0 {
        if lg & L_BAUM_ODER_SPERRE != 0 && lg & L_MAUER == 0 {
            if let Some(b) = k.baum(f.0, f.1) {
                if b > 0xC {
                    return h + 0x46;
                }
                if b > 8 {
                    return h + 0x32;
                }
            }
        }
        return h;
    }
    let t = art(k, art_von, k.geb(f.0, f.1));
    match t {
        JAEGERHUETTE => h,
        40..=44 => h + turm_hoehe(t),
        45 | 46 | 61 | 74..=78 => h + turm_hoehe(t) + 10,
        _ => h + k.geb_hoehe(t),
    }
}

/// recomputeUnitStandingHeight: (buildingHeight, terrainOrClimbHeight) einer Einheit auf dem Feld (die einfachen Faelle)
pub fn stand_hoehe<K: Karte>(k: &K, art_von: ArtVon, f: (i32, i32)) -> (i32, i32) {
    let lg = k.logik(f.0, f.1);
    let g = k.geb(f.0, f.1);
    let h = k.hoehe(f.0, f.1);
    if lg & 0x1001_0D00 == 0 {
        (0, h)
    } else if lg & L_TREPPE != 0 {
        (0xC, h)
    } else if lg & L_MAUER != 0 {
        (if g == 0 { 4 } else { 0x28 }, h)
    } else if lg & L_GEBAEUDE != 0 {
        (2, h)
    } else if lg & L_TURM != 0 {
        (turm_hoehe(art(k, art_von, g)), h)
    } else {
        (0, h)
    }
}

fn kachel(m: i32) -> i32 {
    m.div_euclid(8)
}

/// C-Ganzzahldivision (Richtung null)
fn teile(a: i32, b: i32) -> i32 {
    a / b
}

/// Laufende Werte von computeLineOfSightDistance (bVar4 am_start, bVar5 getroffen, local_30 hoehe_feld, vorheriges Feld)
struct Zustand {
    am_start: bool,
    getroffen: bool,
    hoehe_feld: i32,
    vorher: Option<(i32, i32)>,
    h: i32,
    th: i32,
    eigen: i32,
}

impl Zustand {
    /// ein uebersprungenes Feld (erhoehter Schuetze): nur bVar4 wird nachgefuehrt
    fn vorbei<K: Karte>(&mut self, k: &K, feld: (i32, i32)) {
        if k.logik(feld.0, feld.1) & EIGENES_BAUWERK == 0 {
            self.am_start = false;
        }
    }

    /// ein geprueftes Feld: true = gesperrt
    fn pruefe<K: Karte>(&mut self, k: &K, art_von: ArtVon, feld: (i32, i32), weg: i32, gesamt: i32) -> bool {
        let lg = k.logik(feld.0, feld.1);
        if lg & EIGENES_BAUWERK == 0 {
            self.am_start = false;
        }
        let linie_h = teile(weg * (self.th - self.h), gesamt) + self.h;
        if self.vorher == Some(feld) {
            return self.getroffen && linie_h < self.hoehe_feld;
        }
        self.getroffen = false;
        if lg & L_BAUM_ODER_SPERRE != 0 || (self.eigen != k.geb(feld.0, feld.1) && (!self.am_start || lg & DURCHSCHAUBAR_AM_START == 0)) {
            self.getroffen = true;
            self.hoehe_feld = feld_hoehe(k, art_von, feld);
            return linie_h < self.hoehe_feld;
        }
        false
    }
}

/// computeLineOfSightDistance(x, y, hoehe, zielX, zielY, zielHoehe, 0) in Achtelfeldern - 0 = gesperrt, sonst Schritte
#[allow(clippy::too_many_arguments)]
pub fn linie<K: Karte>(k: &K, art_von: ArtVon, x: i32, y: i32, h0: i32, tx: i32, ty: i32, th: i32) -> i32 {
    let mut h = h0;
    let mut hoch = 0;
    if th + HOCH < h {
        hoch = 100;
    }
    let start = (kachel(x), kachel(y));
    if k.logik(start.0, start.1) & L_TURM != 0 {
        h += 10;
    }
    let g0 = k.geb(start.0, start.1);
    let eigen = if g0 != 0 { g0 } else { 0xFFFF };
    let dy = (ty - y).abs();
    let dx = (tx - x).abs();
    let sx = if x <= tx { 1 } else { -1 };
    let sy = if y <= ty { 1 } else { -1 };
    if dx == 0 && dy == 0 {
        return 0;
    }
    let mut z = Zustand { am_start: true, getroffen: false, hoehe_feld: 0, vorher: None, h, th, eigen };
    if dx == 0 || dy == 0 {
        let mut n = hoch.min(0x1C) / 2;
        let (mut cx, mut cy, mut i) = (x, y, 0);
        loop {
            if dx == 0 {
                cy += sy;
            } else {
                cx += sx;
            }
            if i & 1 == 1 {
                let feld = (kachel(cx), kachel(cy));
                if n == 0 {
                    let (weg, gesamt) = if dx == 0 { ((cy - y).abs(), dy) } else { ((cx - x).abs(), dx) };
                    if z.pruefe(k, art_von, feld, weg, gesamt) {
                        return 0;
                    }
                } else {
                    n -= 1;
                    z.vorbei(k, feld);
                }
                z.vorher = Some(feld);
            }
            if cx == tx && cy == ty {
                return i;
            }
            i += 1;
            if i > 999 {
                return i;
            }
        }
    }
    let x_haupt = dy <= dx;
    let (haupt, neben, hs, ns) = if x_haupt { (dx, dy, sx, sy) } else { (dy, dx, sy, sx) };
    if th < h && hoch != 0 {
        // liegt nahe am Ziel etwas hoeher als das Ziel, werden nur 0x1c/2 Schritte uebersprungen statt 50
        let n = ((haupt >> 3) - 1).min(4);
        for j in 1..n.max(1) {
            let f = if x_haupt { (kachel(tx) - sx * j, kachel(ty)) } else { (kachel(tx), kachel(ty) - sy * j) };
            if th < feld_hoehe(k, art_von, f) {
                hoch = 0x1C;
            }
        }
    }
    let mut n = hoch / 2;
    let mut fehler = 2 * neben - haupt;
    let (mut a, mut b) = if x_haupt { (x, y) } else { (y, x) };
    let a0 = a;
    let mut i = 0;
    loop {
        a += hs;
        if fehler > 0 {
            b += ns;
            fehler += 2 * neben - 2 * haupt;
        } else {
            fehler += 2 * neben;
        }
        let (cx, cy) = if x_haupt { (a, b) } else { (b, a) };
        if i & 1 == 1 {
            let feld = (kachel(cx), kachel(cy));
            if n == 0 {
                if z.pruefe(k, art_von, feld, (a - a0).abs(), haupt) {
                    return 0;
                }
            } else {
                n -= 1;
                z.vorbei(k, feld);
            }
            z.vorher = Some(feld);
        }
        if cx == tx && cy == ty {
            return i;
        }
        i += 1;
        if i > 999 {
            return i;
        }
    }
}

/// arrowShootingRelated mit den Hoehen aus acquireShootTarget: darf der Schuetze auf das Ziel schiessen? Orte in Achtelfeldern.
pub fn schuss_frei<K: Karte>(k: &K, art_von: ArtVon, s: (i32, i32), z: (i32, i32)) -> bool {
    let (sb, st) = stand_hoehe(k, art_von, (kachel(s.0), kachel(s.1)));
    let hs = sb + st + SCHUETZE_PLUS;
    let (zb, zt) = stand_hoehe(k, art_von, (kachel(z.0), kachel(z.1)));
    let hz = zb + ZIEL_PLUS + zt;
    linie(k, art_von, s.0, s.1, hs, z.0, z.1, hz) != 0 || linie(k, art_von, z.0, z.1, hz, s.0, s.1, hs) != 0
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashMap;

    /// Grundrisse aus dem Spiel (data/research/sichtformel_20261122/grundrisse.json, wegkarte 22.11.): (Art, dx, dy, LogicLayer,
    /// Gebaeudenummer, Art des Feldes) - nur Felder mit Gebaeude oder Logik-Bits; Anker (0, 0)
    const GRUNDRISSE: &[(i32, i32, i32, u32, i32, i32)] = &[
        (9, 0, 0, 0x8400, 1009, 9),
        (9, 0, 1, 0x8400, 1009, 9),
        (9, 0, 2, 0x8400, 1009, 9),
        (9, 0, 3, 0x8400, 1009, 9),
        (9, 0, 4, 0x8400, 1009, 9),
        (9, 0, 5, 0x8000, 1058, 58),
        (9, 0, 6, 0x8000, 1058, 58),
        (9, 1, 0, 0x8400, 1009, 9),
        (9, 1, 1, 0x8400, 1009, 9),
        (9, 1, 2, 0x8400, 1009, 9),
        (9, 1, 3, 0x8400, 1009, 9),
        (9, 1, 4, 0x8400, 1009, 9),
        (9, 1, 5, 0x8000, 1058, 58),
        (9, 1, 6, 0x8000, 1058, 58),
        (9, 2, 0, 0x8400, 1009, 9),
        (9, 2, 1, 0x8400, 1009, 9),
        (9, 2, 2, 0x8400, 1009, 9),
        (9, 2, 3, 0x8400, 1009, 9),
        (9, 2, 4, 0x8400, 1009, 9),
        (9, 2, 5, 0x8000, 1058, 58),
        (9, 2, 6, 0x8000, 1058, 58),
        (9, 3, 0, 0x8400, 1009, 9),
        (9, 3, 1, 0x8400, 1009, 9),
        (9, 3, 2, 0x8400, 1009, 9),
        (9, 3, 3, 0x8400, 1009, 9),
        (9, 3, 4, 0x8400, 1009, 9),
        (9, 3, 5, 0x8000, 1058, 58),
        (9, 3, 6, 0x8000, 1058, 58),
        (9, 4, 0, 0x8400, 1009, 9),
        (9, 4, 1, 0x8400, 1009, 9),
        (9, 4, 2, 0x8400, 1009, 9),
        (9, 4, 3, 0x8400, 1009, 9),
        (9, 4, 4, 0x8400, 1009, 9),
        (9, 4, 5, 0x8000, 1058, 58),
        (9, 4, 6, 0x8000, 1058, 58),
        (9, 5, 0, 0x8000, 1057, 57),
        (9, 5, 1, 0x8000, 1057, 57),
        (9, 5, 2, 0x8000, 1057, 57),
        (9, 5, 3, 0x8000, 1057, 57),
        (9, 5, 4, 0x8000, 1057, 57),
        (9, 5, 5, 0x8000, 1056, 56),
        (9, 5, 6, 0x8000, 1056, 56),
        (9, 6, 0, 0x8000, 1057, 57),
        (9, 6, 1, 0x8000, 1057, 57),
        (9, 6, 2, 0x8000, 1057, 57),
        (9, 6, 3, 0x8000, 1057, 57),
        (9, 6, 4, 0x8000, 1057, 57),
        (9, 6, 5, 0x8000, 1056, 56),
        (9, 6, 6, 0x8000, 1056, 56),
        (3, 0, 0, 0x8400, 1003, 3),
        (3, 0, 1, 0x8400, 1003, 3),
        (3, 0, 2, 0x8400, 1003, 3),
        (3, 1, 0, 0x8400, 1003, 3),
        (3, 1, 1, 0x8400, 1003, 3),
        (3, 1, 2, 0x8400, 1003, 3),
        (3, 2, 0, 0x8400, 1003, 3),
        (3, 2, 1, 0x8400, 1003, 3),
        (3, 2, 2, 0x8400, 1003, 3),
        (7, 0, 0, 0x8400, 1007, 7),
        (7, 0, 1, 0x8400, 1007, 7),
        (7, 0, 2, 0x8400, 1007, 7),
        (7, 1, 0, 0x8400, 1007, 7),
        (7, 1, 1, 0x8400, 1007, 7),
        (7, 1, 2, 0x8400, 1007, 7),
        (7, 2, 0, 0x8400, 1007, 7),
        (7, 2, 1, 0x8400, 1007, 7),
        (7, 2, 2, 0x8400, 1007, 7),
        (32, 0, 0, 0x8404, 1032, 32),
        (32, 0, 1, 0x8404, 1032, 32),
        (32, 0, 2, 0x8404, 1032, 32),
        (32, 1, 0, 0x8404, 1032, 32),
        (32, 1, 1, 0x8404, 1032, 32),
        (32, 1, 2, 0x8404, 1032, 32),
        (32, 2, 0, 0x8404, 1032, 32),
        (32, 2, 1, 0x8404, 1032, 32),
        (32, 2, 2, 0x8404, 1032, 32),
        (74, 0, 0, 0x8400, 1074, 74),
        (74, 0, 1, 0x10008000, 1074, 74),
        (74, 0, 2, 0x8400, 1074, 74),
        (74, 1, 0, 0x10008000, 1074, 74),
        (74, 1, 1, 0x10008000, 1074, 74),
        (74, 1, 2, 0x10008000, 1074, 74),
        (74, 2, 0, 0x8400, 1074, 74),
        (74, 2, 1, 0x10008000, 1074, 74),
        (74, 2, 2, 0x8400, 1074, 74),
    ];
    /// Gegenproben im Sandkasten 22.11. 18:46 (gegenproben_ergebnis.jsonl): (Art, Schuetze, Ziel, Sicht gemessen = der Bogenschuetze
    /// schiesst). Orte relativ zum Gebaeudeanker, wie im Spiel gelesen; die Vorhersage stand vor dem Lauf fest.
    const GEMESSEN: &[(i32, (i32, i32), (i32, i32), bool)] = &[
        (3, (12, 1), (-3, -4), true),
        (3, (12, 1), (-3, -3), true),
        (3, (12, 1), (-3, -2), true),
        (3, (12, 1), (-3, -1), true),
        (3, (12, 1), (-3, 0), false),
        (3, (12, 1), (-3, 1), false),
        (3, (12, 1), (-3, 2), false),
        (3, (12, 1), (-3, 3), false),
        (74, (12, -2), (-1, 5), true),
        (74, (-9, -13), (4, 10), true),
        (32, (12, 1), (-2, 1), false),
        (7, (4, 1), (-1, 1), true),
        (3, (12, 1), (-3, 4), false),
        (3, (12, 1), (-3, 5), true),
        (3, (12, 1), (-3, 6), true),
        (3, (8, 8), (-1, -1), false),
        (3, (8, 8), (-2, -2), false),
        (3, (8, 8), (-3, -3), false),
        (3, (8, 8), (-4, -4), false),
        (3, (8, 8), (-5, -5), false),
        (74, (-6, 16), (9, -6), true),
        (74, (9, -12), (0, 10), true),
        (32, (14, 5), (-2, 5), true),
        (7, (4, 1), (-2, 1), true),
        (3, (12, -2), (-1, 5), true),
        (3, (-9, -13), (4, 10), true),
        (3, (-6, 16), (9, -6), true),
        (3, (9, -12), (0, 10), true),
        (3, (-11, -9), (6, 9), false),
        (3, (12, 15), (-6, -13), false),
        (3, (10, 2), (0, 2), true),
        (74, (-11, -9), (6, 9), false),
        (74, (12, 15), (-6, -13), false),
        (32, (14, 6), (-1, 6), true),
    ];

    struct Feld {
        f: HashMap<(i32, i32), (u32, i32)>,
        arten: HashMap<i32, i32>,
    }
    impl Karte for Feld {
        fn link(&self, _x: i32, _y: i32) -> u8 {
            0xFF
        }
        fn geb(&self, x: i32, y: i32) -> i32 {
            self.f.get(&(x, y)).map_or(0, |v| v.1)
        }
        fn erreichbar(&self, _s: i32, _a: (i32, i32), _b: (i32, i32)) -> bool {
            true
        }
        fn logik(&self, x: i32, y: i32) -> u32 {
            self.f.get(&(x, y)).map_or(0x8000, |v| v.0)
        }
        fn geb_art(&self, nr: i32) -> i32 {
            *self.arten.get(&nr).unwrap_or(&-1)
        }
    }

    fn karte(art: i32) -> Feld {
        let mut k = Feld { f: HashMap::new(), arten: HashMap::new() };
        for &(a, dx, dy, lg, nr, ty) in GRUNDRISSE {
            if a == art {
                k.f.insert((dx, dy), (lg, nr));
                if nr != 0 {
                    k.arten.insert(nr, ty);
                }
            }
        }
        k
    }

    /// Kern 129: jede im Sandkasten gemessene Gegenprobe sagt die Formel richtig vorher (Einheiten auf der Feldecke, wie gemessen)
    #[test]
    fn sichtformel_trifft_die_gegenproben_kern129() {
        let keine = |_: i32| -1;
        let mut falsch = Vec::new();
        for &(art, s, z, frei) in GEMESSEN {
            let k = karte(art);
            let got = schuss_frei(&k, &keine, (s.0 * 8, s.1 * 8), (z.0 * 8, z.1 * 8));
            if got != frei {
                falsch.push((art, s, z, frei, got));
            }
        }
        assert!(falsch.is_empty(), "falsch vorhergesagt: {:?}", falsch);
        assert_eq!(GEMESSEN.len(), 34);
        // nicht hohl: beide Ausgaenge kommen vor
        assert!(GEMESSEN.iter().any(|f| f.3) && GEMESSEN.iter().any(|f| !f.3));
    }

    /// Kern 129: am Boden deckt jedes Feld mit Gebaeudehoehe >= 40 auf jeden Abstand (die Linie liegt nie ueber 38) - Holzfaellerhuette
    /// im Raster 22.11. 18:19: 0 von 216 getroffen; ohne Huette frei
    #[test]
    fn huette_deckt_jeden_abstand_kern129() {
        let keine = |_: i32| -1;
        let k = karte(3);
        let leer = Feld { f: HashMap::new(), arten: HashMap::new() };
        for d in 1..=36 {
            for g in 1..=36 {
                if d + 3 + g > 40 {
                    continue;
                }
                let s = ((2 + d) * 8, 8);
                let z = ((-g) * 8, 8);
                assert!(!schuss_frei(&k, &keine, s, z), "d {} g {}", d, g);
                assert!(schuss_frei(&leer, &keine, s, z), "ohne Huette frei: d {} g {}", d, g);
            }
        }
    }

    /// Kern 129 (Daniel 18.11. 23:39: "die Ausbildungsplaetze sind ebenso flach", Probe 57: der Pennerhof hielt im Kern Pfeile auf, im
    /// Spiel nicht): die Formel laesst Ausbildungsplaetze ohne Liste durch - ihre Felder tragen kein L_GEBAEUDE (wegkarte 22.11.)
    #[test]
    fn ausbildungsplaetze_halten_keine_pfeile_auf_kern129() {
        let keine = |_: i32| -1;
        let k = karte(9);
        // Linie in Zeile 6 quer ueber den Ausbildungsplatz (0..4, 5..6) und (5..6, 5..6)
        assert!(schuss_frei(&k, &keine, (12 * 8, 6 * 8), (-6 * 8, 6 * 8)), "ueber die Ausbildungsplaetze frei");
        // Linie in Zeile 2 durch das Kasernengebaeude (0..4, 0..4)
        assert!(!schuss_frei(&k, &keine, (12 * 8, 2 * 8), (-6 * 8, 2 * 8)), "durch die Kaserne gesperrt");
    }
}
