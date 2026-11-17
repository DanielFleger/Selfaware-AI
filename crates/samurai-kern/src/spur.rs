//! Track of every unit per tick (Daniel 17.11.2026 18:04 "wir sollten wissen wo alle Arbeiter jederzeit sind hinlaufen oder herkommen was
//! sie machen wie viele einheiten von welcher ressource sie tragen, ihren kompletten lauf und arbeitsweg und die leben und schadenswerte";
//! 18:05 "Ja, bauen"). After the world is read each tick, every unit whose position, state, targets, walk target, load, workplace or life
//! changed gets one line in DATEI; a life drop names the units of other players that aim at it in this tick (shot target, attack target or
//! melee target) and its own melee attacker. A unit that left the list gets "weg". Analysis: selfaware/tools/analysis/einheit_warum.py.

use std::collections::HashMap;
use std::fmt::Write as _;

use crate::welt::{Einheit, Welt};

pub const DATEI: &str = "ucp/villagestudio/samurai_spur.log";
/// 17.11.2026 (Kern 41, Daniel 19:51 "verschwinden ist kein akzeptabler status"): in Probe 33 fehlte eine Einheit 66.471-mal fuer genau
/// einen Takt in der Weltliste und war im naechsten wieder da - "weg" erst, wenn sie so viele Takte am Stueck fehlt (Zeile "T nr weg seit S").
pub const WEG_NACH: i32 = 50;

#[derive(Clone, Copy, PartialEq, Eq)]
struct Stand {
    besitzer: i16,
    typ: i16,
    x: i32,
    y: i32,
    zustand: i16,
    zielart: i16,
    zieleinheit: i16,
    zielgebaeude: i16,
    laufx: i16,
    laufy: i16,
    ladung: i16,
    arbeitsplatz: i16,
    leben: i32,
    nahziel: i16,
    nahangreifer: i16,
}

impl Stand {
    fn von(e: &Einheit) -> Stand {
        Stand {
            besitzer: e.besitzer,
            typ: e.typ,
            x: e.x,
            y: e.y,
            zustand: e.zustand,
            zielart: e.zielart,
            zieleinheit: e.zieleinheit,
            zielgebaeude: e.zielgebaeude,
            laufx: e.laufx,
            laufy: e.laufy,
            ladung: e.ladung,
            arbeitsplatz: e.arbeitsplatz,
            leben: e.leben,
            nahziel: e.nahziel,
            nahangreifer: e.nahangreifer,
        }
    }
}

pub struct Spur {
    alt: HashMap<i32, Stand>,
    fehlt: HashMap<i32, i32>, // Einheit -> erster Takt, in dem sie fehlte
}

impl Spur {
    pub fn neu() -> Spur {
        Spur { alt: HashMap::new(), fehlt: HashMap::new() }
    }

    /// New game: the old units say nothing about the new ones.
    pub fn leeren(&mut self) {
        self.alt.clear();
        self.fehlt.clear();
    }

    /// The lines of this tick (empty when nothing changed). Header of a line: tick, unit number; then the fields as in Stand.
    pub fn takt(&mut self, welt: &Welt, tick: i32) -> String {
        let mut text = String::new();
        let mut jetzt: HashMap<i32, Stand> = HashMap::with_capacity(welt.einheiten.len());
        for e in welt.einheiten.iter().filter(|e| e.typ > 0 && e.zustand != 0) {
            jetzt.insert(e.nr, Stand::von(e));
        }
        let mut nummern: Vec<i32> = jetzt.keys().copied().collect();
        nummern.sort_unstable();
        for nr in nummern {
            let s = jetzt[&nr];
            let vorher = self.alt.get(&nr).copied();
            if vorher == Some(s) {
                continue;
            }
            let _ = write!(
                text,
                "{} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {}",
                tick, nr, s.besitzer, s.typ, s.x, s.y, s.zustand, s.zielart, s.zieleinheit, s.zielgebaeude, s.laufx, s.laufy,
                s.ladung, s.arbeitsplatz, s.leben, s.nahziel, s.nahangreifer
            );
            if let Some(v) = vorher {
                if s.leben < v.leben {
                    let mut wer: Vec<i32> = welt
                        .einheiten
                        .iter()
                        .filter(|a| a.typ > 0 && a.zustand != 0 && a.besitzer != s.besitzer && a.besitzer != 0)
                        .filter(|a| a.schusseinheit as i32 == nr || a.zieleinheit as i32 == nr || a.nahziel as i32 == nr)
                        .map(|a| a.nr)
                        .collect();
                    if s.nahangreifer > 0 && !wer.contains(&(s.nahangreifer as i32)) {
                        wer.push(s.nahangreifer as i32);
                    }
                    let _ = write!(text, " | treffer {} von {:?}", v.leben - s.leben, wer);
                }
            }
            text.push('\n');
        }
        let mut fehlend: Vec<i32> = self.alt.keys().filter(|nr| !jetzt.contains_key(nr)).copied().collect();
        fehlend.sort_unstable();
        let mut neu_alt = jetzt;
        for nr in &fehlend {
            let seit = *self.fehlt.entry(*nr).or_insert(tick);
            if tick - seit >= WEG_NACH {
                let _ = writeln!(text, "{} {} weg seit {}", tick, nr, seit);
                self.fehlt.remove(nr);
            } else if let Some(s) = self.alt.get(nr) {
                neu_alt.insert(*nr, *s); // fehlt erst kurz: letzter Stand bleibt, keine Zeile
            }
        }
        self.fehlt.retain(|nr, _| !neu_alt.contains_key(nr) || fehlend.contains(nr));
        self.alt = neu_alt;
        text
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn einheit(nr: i32, besitzer: i16, x: i32, leben: i32) -> Einheit {
        Einheit { nr, besitzer, typ: 3, x, y: 10, leben, zustand: 1, ..Default::default() }
    }

    #[test]
    fn nur_aenderungen_treffer_mit_schuetze_und_weg() {
        let mut welt = Welt::neu();
        let mut spur = Spur::neu();
        welt.einheiten = vec![einheit(5, 2, 10, 100)];
        assert_eq!(spur.takt(&welt, 1).lines().count(), 1);
        assert_eq!(spur.takt(&welt, 2), ""); // nothing changed: no line
        let mut schuetze = einheit(9, 1, 30, 100);
        schuetze.typ = 22;
        schuetze.schusseinheit = 5;
        welt.einheiten = vec![einheit(5, 2, 10, 90), schuetze];
        let t3 = spur.takt(&welt, 3);
        assert!(t3.lines().any(|z| z.starts_with("3 5 ") && z.ends_with("| treffer 10 von [9]")), "{}", t3);
        welt.einheiten = vec![schuetze];
        assert!(!spur.takt(&welt, 4).contains("weg"), "kurz fehlen ist kein weg");
        welt.einheiten = vec![einheit(5, 2, 10, 90), schuetze];
        assert_eq!(spur.takt(&welt, 5), "", "wieder da, unveraendert: keine Zeile");
        welt.einheiten = vec![schuetze];
        assert!(!spur.takt(&welt, 6).contains("weg"));
        assert!(!spur.takt(&welt, 6 + WEG_NACH - 1).contains("weg"));
        assert!(spur.takt(&welt, 6 + WEG_NACH).lines().any(|z| z == format!("{} 5 weg seit 6", 6 + WEG_NACH)));
        assert!(!spur.takt(&welt, 7 + WEG_NACH).contains("weg"), "nur einmal");
        spur.leeren();
        assert_eq!(spur.takt(&welt, 200).lines().count(), 1); // after a new game everything is new
    }
}
