//! Bereitschaft: Startbefehl je Einheitentyp im selben Takt (Kern 42, docs/plans/Plan_Taktstart.md). Daniel 17.11.2026 20:31: "nicht
//! alle speertraeger auf einmal losgelaufen genauso wenig wie viele bogenschuetzen, sofort sofort meine ich sobald sie aus dem keep
//! rauskommen, nicht erst 1 frame danach ... die sollen 1 tick jeden tick passieren"; 20:32 "Ja, beides". Der Lenker setzt je Typ einen
//! stehenden Befehl (Ring-Art BEREIT_GEBAEUDE / BEREIT_LAUF); jede eigene Einheit dieses Typs, die der Kern noch nicht beauftragt hat,
//! bekommt ihn im ersten Takt, in dem sie in der Welt steht.

use std::collections::{HashMap, HashSet};

use crate::haende::{Auftrag, ANGRIFF_GEBAEUDE, LAUF};
use crate::welt::Welt;

pub const BEREIT_GEBAEUDE: i32 = 26;
pub const BEREIT_LAUF: i32 = 27;

#[derive(Default)]
pub struct Bereit {
    befehl: HashMap<i32, (Auftrag, i32)>, // Typ -> (Auftrag, Auftraggeber = Spieler)
    gesehen: HashSet<(i32, i32)>,         // (Typ, Einheit) - schon beauftragt
}

impl Bereit {
    /// Ring-Eintrag: art BEREIT_*, nr = Typ, a/b = Gebaeude bzw. Feld; a = 0 und b = 0 loescht den Befehl dieses Typs.
    pub fn setzen(&mut self, art: i32, typ: i32, a: i32, b: i32, auftraggeber: i32) -> i32 {
        self.gesehen.retain(|(t, _)| *t != typ);
        if a == 0 && b == 0 {
            self.befehl.remove(&typ);
            return 1;
        }
        let auftrag = if art == BEREIT_GEBAEUDE { Auftrag { art: ANGRIFF_GEBAEUDE, a, b: 0 } } else { Auftrag { art: LAUF, a, b } };
        self.befehl.insert(typ, (auftrag, auftraggeber));
        1
    }

    /// Einheiten, die in diesem Takt ihren Startbefehl bekommen: (Einheit, Typ, Auftrag, Auftraggeber).
    pub fn neue(&mut self, welt: &Welt) -> Vec<(i32, i32, Auftrag, i32)> {
        let mut aus = Vec::new();
        if self.befehl.is_empty() {
            return aus;
        }
        for e in welt.einheiten.iter().filter(|e| e.typ > 0 && e.zustand != 0 && e.leben > 0) {
            let typ = e.typ as i32;
            if let Some(&(auftrag, wer)) = self.befehl.get(&typ) {
                if wer != 0 && e.besitzer as i32 != wer {
                    continue;
                }
                if self.gesehen.insert((typ, e.nr)) {
                    aus.push((e.nr, typ, auftrag, wer));
                }
            }
        }
        aus
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::welt::Einheit;

    fn speer(nr: i32, besitzer: i16) -> Einheit {
        Einheit { nr, besitzer, typ: 24, x: 10, y: 10, leben: 12500, zustand: 1, ..Default::default() }
    }

    #[test]
    fn neue_einheit_bekommt_den_befehl_im_selben_takt_und_nur_einmal() {
        let mut b = Bereit::default();
        let mut welt = Welt::neu();
        assert_eq!(b.setzen(BEREIT_GEBAEUDE, 24, 20, 0, 2), 1);
        welt.einheiten = vec![speer(5, 2), speer(6, 1)]; // 6 gehoert dem Gegner
        let n = b.neue(&welt);
        assert_eq!(n.len(), 1);
        assert_eq!((n[0].0, n[0].2.art, n[0].2.a), (5, ANGRIFF_GEBAEUDE, 20));
        assert!(b.neue(&welt).is_empty(), "nur einmal");
        welt.einheiten.push(speer(7, 2)); // kommt spaeter aus dem Bergfried
        let n = b.neue(&welt);
        assert_eq!(n.iter().map(|x| x.0).collect::<Vec<_>>(), vec![7]);
        b.setzen(BEREIT_LAUF, 24, 0, 0, 2); // loeschen
        welt.einheiten.push(speer(8, 2));
        assert!(b.neue(&welt).is_empty());
    }
}
