//! Kern 187 (#367): measurement only - how long apple farmers walk with their apples. Daniel 30.11.2026 20:44 "Ja, messen" (on: where
//! and how long the farmers at the granary (193,320) need). Nothing here decides how the AI plays; it writes journal lines.
//!
//! An apple farmer (UnitType 13) carries when Unit +0x388 > 0 (Wissensstand 13 "getragene Ware"). Per farmer (identity +0x98) the
//! last state; a change gives a journal line: "voll" when he starts carrying (after picking), "abgelegt" when he is empty again, with
//! where he started carrying and how many ticks it took. The model says Chebyshev distance x WALK + 3 x DROP for that walk.

use crate::welt::{UNITS, UNITS_STATE, UNIT_GROESSE};
use std::collections::BTreeMap;

const UT_APFELBAUER: i16 = 13; // source: VillageStudio Wissensstand.md:2898 "Ein Apfelbauer (Typ 13)"
const U_TRAEGT: usize = 0x388; // source: VillageStudio Wissensstand.md:2609 "+0x388 getragene Ware (>0 = traegt)"
const U_KENNUNG: usize = 0x98; // source: welt.rs:80 (Kennung der Einheit, gemessen 18.11.)
const U_LEBT: usize = 0x8C; // source: bauen.rs einheiten_auf (same filter as the Takt-Bauer)
const U_STIRBT: usize = 672; // source: bauen.rs einheiten_auf
const U_TYP: usize = 0x8E; // source: bauen.rs einheiten_auf
const U_BESITZER: usize = 0x96; // source: bauen.rs einheiten_auf
const U_ZUSTAND: usize = 0x2C0; // source: VillageStudio Wissensstand.md:2609 "+0x2C0 Zustand"
const U_X: usize = 0xB6; // source: welt.rs (position in eighths of a tile)
const U_Y: usize = 0xB8; // source: welt.rs

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Traeger {
    pub traegt: bool,
    pub tick: i32,
    pub x: i32,
    pub y: i32,
    /// Kern 188: the tile he stood on at the last tick (for the step lines)
    pub fx: i32,
    pub fy: i32,
    /// Kern 190: the unit state (+0x2C0) at the last tick - its changes go into the journal with the step lines
    pub zustand: i16,
}

/// The new state and the journal line for a change (None without a change or at the first sight).
pub fn schritt(alt: Option<Traeger>, uid: i32, traegt: bool, tick: i32, x: i32, y: i32) -> (Traeger, Option<String>) {
    let neu = Traeger { traegt, tick, x, y, fx: x, fy: y, zustand: -1 };
    match alt {
        None => (neu, None),
        Some(a) if a.traegt == traegt => (Traeger { fx: x, fy: y, ..a }, None),
        Some(_) if traegt => (neu, Some(format!("voll tick {} bauer {} bei {},{}", tick, uid, x, y))),
        Some(a) => (neu, Some(format!("abgelegt tick {} bauer {} bei {},{} von {},{} dauer {}", tick, uid, x, y, a.x, a.y, tick - a.tick))),
    }
}

/// Kern 188 (Daniel 30.11.2026 20:55 "so nah wie möglich an 100% vorhersage ... in jedem"): a line each time a farmer is on a new tile -
/// "s <tick> <farmer> <x> <y> <1 carrying / 0>" - so the walked path (steps, detours, waiting, picking) can be measured, not guessed.
pub fn feld_zeile(alt: Option<Traeger>, uid: i32, traegt: bool, tick: i32, x: i32, y: i32) -> Option<String> {
    match alt {
        Some(a) if (a.fx, a.fy) == (x, y) => None,
        _ => Some(format!("s {} {} {} {} {}", tick, uid, x, y, traegt as i32)),
    }
}

/// Kern 190: "z <tick> <farmer> <state> <x> <y>" when the state differs from the last tick (first sight: always).
pub fn zustand_zeile(alt: Option<i16>, uid: i32, zustand: i16, tick: i32, x: i32, y: i32) -> Option<String> {
    if alt == Some(zustand) {
        return None;
    }
    Some(format!("z {} {} {} {} {}", tick, uid, zustand, x, y))
}

unsafe fn lies<T: Copy>(a: usize) -> T {
    unsafe { std::ptr::read_volatile(a as *const T) }
}

/// One tick: every apple farmer of `spieler`; returns the journal lines.
pub fn takt(stand: &mut BTreeMap<i32, Traeger>, spieler: i32, tick: i32, schritte: bool) -> Vec<String> {
    let mut zeilen = Vec::new();
    unsafe {
        let max = lies::<i32>(UNITS_STATE).clamp(0, 2499) as usize;
        for i in 1..max {
            let u = UNITS + i * UNIT_GROESSE;
            if lies::<i16>(u + U_LEBT) == 0 || lies::<i16>(u + U_STIRBT) != 0 || lies::<i16>(u + U_TYP) != UT_APFELBAUER
                || lies::<i16>(u + U_BESITZER) as i32 != spieler {
                continue;
            }
            let uid = lies::<i32>(u + U_KENNUNG);
            let (x, y) = ((lies::<i16>(u + U_X) as i32).div_euclid(8), (lies::<i16>(u + U_Y) as i32).div_euclid(8));
            let traegt = lies::<i16>(u + U_TRAEGT) > 0;
            let alt = stand.get(&uid).copied();
            if schritte {
                // Kern 189: only with "schritte 1" in the plan file
                if let Some(z) = feld_zeile(alt, uid, traegt, tick, x, y) {
                    zeilen.push(z);
                }
            }
            let (mut n, z) = schritt(alt, uid, traegt, tick, x, y);
            let zustand = lies::<i16>(u + U_ZUSTAND);
            if schritte {
                // Kern 190 (Daniel 30.11.2026 21:20 "Ja, fahren" / 21:13 "Ja, nachbauen"): what a farmer does while he waits at home
                if let Some(zz) = zustand_zeile(alt.map(|a| a.zustand), uid, zustand, tick, x, y) {
                    zeilen.push(zz);
                }
            }
            n.zustand = zustand;
            stand.insert(uid, n);
            if let Some(z) = z {
                zeilen.push(z);
            }
        }
    }
    zeilen
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn schritt_nur_auf_neuem_feld() {
        assert_eq!(feld_zeile(None, 7, false, 5, 10, 20).as_deref(), Some("s 5 7 10 20 0"));
        let (a, _) = schritt(None, 7, false, 5, 10, 20);
        assert_eq!(feld_zeile(Some(a), 7, false, 6, 10, 20), None);
        assert_eq!(feld_zeile(Some(a), 7, true, 21, 11, 21).as_deref(), Some("s 21 7 11 21 1"));
        let (b, _) = schritt(Some(a), 7, false, 21, 11, 21); // no carrying change, but the tile moves on
        assert_eq!(feld_zeile(Some(b), 7, false, 22, 11, 21), None);
    }

    #[test]
    fn zustand_nur_bei_wechsel() {
        assert_eq!(zustand_zeile(None, 7, 2, 5, 1, 1).as_deref(), Some("z 5 7 2 1 1"));
        assert_eq!(zustand_zeile(Some(2), 7, 2, 6, 1, 1), None);
        assert_eq!(zustand_zeile(Some(2), 7, 3, 7, 1, 1).as_deref(), Some("z 7 7 3 1 1"));
    }

    #[test]
    fn meldet_nur_wechsel() {
        let (a, z) = schritt(None, 7, false, 100, 190, 330);
        assert_eq!(z, None);
        let (b, z) = schritt(Some(a), 7, false, 101, 191, 330);
        assert_eq!(z, None);
        assert_eq!(b.tick, 100); // unchanged state keeps the tick of the last change
        let (c, z) = schritt(Some(b), 7, true, 400, 200, 300);
        assert_eq!(z.as_deref(), Some("voll tick 400 bauer 7 bei 200,300"));
        let (_, z) = schritt(Some(c), 7, false, 650, 195, 324);
        assert_eq!(z.as_deref(), Some("abgelegt tick 650 bauer 7 bei 195,324 von 200,300 dauer 250"));
    }
}
