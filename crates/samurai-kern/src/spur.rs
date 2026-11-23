//! Track of every unit per tick (Daniel 17.11.2026 18:04 "wir sollten wissen wo alle Arbeiter jederzeit sind hinlaufen oder herkommen was
//! sie machen wie viele einheiten von welcher ressource sie tragen, ihren kompletten lauf und arbeitsweg und die leben und schadenswerte";
//! 18:05 "Ja, bauen"). After the world is read each tick, every unit whose position, state, targets, walk target, load, workplace or life
//! changed gets one line in DATEI; a life drop names the units of other players that aim at it in this tick (shot target, attack target or
//! melee target) and its own melee attacker. A unit that left the list gets "weg". Analysis: selfaware/tools/analysis/einheit_warum.py.

use std::collections::HashMap;
use std::fmt::Write as _;

use crate::welt::{Einheit, Welt};

pub const DATEI: &str = "ucp/villagestudio/samurai_spur.log";
/// Kern 148: eigene Mitschrift der Wegplaene nicht steuerbarer Einheiten (Arbeiter) - Zeile "takt nr art besitzer anzahl x y x y ...",
/// geschrieben, wenn sich das Laufziel aendert oder der Plan laenger wird. Eigene Datei, damit die Auswerter der Spur nichts davon sehen
pub const PFAD_DATEI: &str = "ucp/villagestudio/samurai_pfad.log";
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
    /// Kern 71: feste Kennung (welt.rs Einheit::uid) - wechselt sie auf derselben Nummer, ist die alte Einheit weg
    uid: i32,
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
            uid: e.uid,
        }
    }
}

pub struct Spur {
    alt: HashMap<i32, Stand>,
    fehlt: HashMap<i32, i32>, // Einheit -> erster Takt, in dem sie fehlte
    pfad: HashMap<i32, (i16, i16, usize)>, // Einheit -> Laufziel und Laenge des zuletzt geschriebenen Wegplans
}

impl Spur {
    pub fn neu() -> Spur {
        Spur { alt: HashMap::new(), fehlt: HashMap::new(), pfad: HashMap::new() }
    }

    /// New game: the old units say nothing about the new ones.
    pub fn leeren(&mut self) {
        self.alt.clear();
        self.fehlt.clear();
        self.pfad.clear();
    }

    /// Kern 148: die Wegplaene dieses Takts, die neu sind (anderes Laufziel oder laengerer Plan als der zuletzt geschriebene)
    pub fn pfad_takt(&mut self, welt: &Welt, tick: i32) -> String {
        let mut text = String::new();
        for (nr, weg) in &welt.wege {
            let Some(e) = welt.einheiten.iter().find(|e| e.nr == *nr) else { continue };
            let neu = (e.laufx, e.laufy, weg.len());
            if self.pfad.get(nr).is_some_and(|alt| alt.0 == neu.0 && alt.1 == neu.1 && neu.2 <= alt.2) {
                self.pfad.insert(*nr, neu);
                continue;
            }
            self.pfad.insert(*nr, neu);
            let _ = write!(text, "{} {} {} {} {}", tick, nr, e.typ, e.besitzer, weg.len());
            for p in weg {
                let _ = write!(text, " {} {}", p.0, p.1);
            }
            text.push(char::from(10u8));
        }
        self.pfad.retain(|nr, _| welt.wege.iter().any(|w| w.0 == *nr));
        text
    }

    /// The lines of this tick (empty when nothing changed). Header of a line: tick, unit number; then the fields as in Stand.
    pub fn takt(&mut self, welt: &Welt, tick: i32) -> String {
        let mut text = String::new();
        let mut jetzt: HashMap<i32, Stand> = HashMap::with_capacity(welt.einheiten.len());
        // Kern 147 (Hang-Tempo: Speertraeger und Bogenschuetzen liefen am Hang langsamer als eben, aber anders als die Regel des Spiels
        // erwarten laesst - die Spur zeigte weder Tempo noch Hoehe der Einheit): zwei Spalten am Zeilenende, das berechnete Tempo
        // (calculatedMovementSpeed) und die Hoehe der Einheit (terrainOrClimbHeight). Sie loesen allein keine Zeile aus - sonst schriebe
        // jede laufende Einheit jeden Takt
        let mut hang: HashMap<i32, (i16, i16)> = HashMap::with_capacity(welt.einheiten.len());
        for e in welt.einheiten.iter().filter(|e| e.typ > 0 && e.zustand != 0) {
            jetzt.insert(e.nr, Stand::von(e));
            hang.insert(e.nr, (e.tempo, e.gelaendehoehe));
        }
        let mut nummern: Vec<i32> = jetzt.keys().copied().collect();
        nummern.sort_unstable();
        for nr in nummern {
            let s = jetzt[&nr];
            let mut vorher = self.alt.get(&nr).copied();
            if vorher == Some(s) {
                continue;
            }
            // Kern 71: dieselbe Nummer, eine andere Kennung - das Spiel hat die Nummer neu vergeben, die alte Einheit ist weg
            if let Some(v) = vorher.filter(|v| v.uid != 0 && s.uid != 0 && v.uid != s.uid) {
                let _ = writeln!(text, "{} {} weg seit {} uid {} (Nummer neu vergeben an uid {})", tick, nr, tick, v.uid, s.uid);
                vorher = None;
            }
            let _ = write!(
                text,
                "{} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {}",
                tick, nr, s.besitzer, s.typ, s.x, s.y, s.zustand, s.zielart, s.zieleinheit, s.zielgebaeude, s.laufx, s.laufy,
                s.ladung, s.arbeitsplatz, s.leben, s.nahziel, s.nahangreifer, s.uid, hang[&nr].0, hang[&nr].1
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
                    // Kern 130 (Lauf 129 Takt 4290-4336: Speertraeger 216 verlor im Brand 75 je Takt, nahangreifer stand auf 1 - Einheit 1 war
                    // 84 Felder weg): der Nahangreifer zaehlt nur, wenn er als Feind hoechstens 3 Felder entfernt steht
                    let nah_da = welt.einheiten.iter().any(|a| {
                        a.nr == s.nahangreifer as i32 && a.besitzer != s.besitzer && a.besitzer != 0 && (a.x - s.x).abs().max((a.y - s.y).abs()) <= 3
                    });
                    if s.nahangreifer > 0 && nah_da && !wer.contains(&(s.nahangreifer as i32)) {
                        wer.push(s.nahangreifer as i32);
                    }
                    // Kern 71: Art und feste Kennung je Angreifer im selben Takt - eindeutig, auch wenn das Spiel Nummern neu vergibt
                    let art_uid: Vec<(i16, i32)> = wer
                        .iter()
                        .map(|n| welt.einheiten.iter().find(|a| a.nr == *n).map_or((0, 0), |a| (a.typ, a.uid)))
                        .collect();
                    let _ = write!(text, " | treffer {} von {:?} art {:?} uid {:?}", v.leben - s.leben, wer,
                                   art_uid.iter().map(|x| x.0).collect::<Vec<_>>(), art_uid.iter().map(|x| x.1).collect::<Vec<_>>());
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
                match self.alt.get(nr).map(|s| s.uid).filter(|u| *u != 0) {
                    Some(u) => {
                        let _ = writeln!(text, "{} {} weg seit {} uid {}", tick, nr, seit, u);
                    }
                    None => {
                        let _ = writeln!(text, "{} {} weg seit {}", tick, nr, seit);
                    }
                }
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
        assert!(t3.lines().any(|z| z.starts_with("3 5 ") && z.ends_with("| treffer 10 von [9] art [22] uid [0]")), "{}", t3);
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

    /// Kern 71 (Daniel 18.11. 20:54): die feste Kennung steht in jeder Zeile und bei jedem Angreifer; vergibt das Spiel eine Nummer neu
    /// (andere Kennung), ist die alte Einheit sofort "weg" - nicht erst nach WEG_NACH Takten und nie mit dem Leben der neuen verwechselt
    #[test]
    fn kennung_in_zeile_angreifer_und_neu_vergebene_nummer_kern71() {
        let mut welt = Welt::neu();
        let mut spur = Spur::neu();
        let mut opfer = Einheit { uid: 40001, tempo: 4, gelaendehoehe: 12, ..einheit(5, 2, 10, 100) };
        let mut steinmetz = Einheit { uid: 40500, typ: 7, nahziel: 5, ..einheit(9, 1, 11, 100) };
        steinmetz.zustand = 106;
        welt.einheiten = vec![opfer, steinmetz];
        // Kern 147: hinter der Kennung (Spalte 18) stehen das berechnete Tempo und die Hoehe der Einheit
        assert!(spur.takt(&welt, 1).lines().any(|z| z.starts_with("1 5 ") && z.split(' ').nth(17) == Some("40001") && z.ends_with(" 40001 4 12")));
        // ... und ihre Aenderung allein schreibt keine Zeile (sonst schriebe jede laufende Einheit jeden Takt)
        opfer.tempo = 6;
        opfer.gelaendehoehe = 16;
        welt.einheiten = vec![opfer, steinmetz];
        assert_eq!(spur.takt(&welt, 1), "", "Tempo und Hoehe loesen allein keine Zeile aus");
        opfer.leben = 80;
        welt.einheiten = vec![opfer, steinmetz];
        let t2 = spur.takt(&welt, 2);
        assert!(t2.lines().any(|z| z.starts_with("2 5 ") && z.ends_with("| treffer 20 von [9] art [7] uid [40500]")), "{}", t2);
        // Nummer 5 geht an eine neue Einheit (andere Kennung): die alte ist weg, die neue bekommt ihre eigene Zeile ohne "treffer"
        let neu = Einheit { uid: 47718, ..einheit(5, 2, 50, 100) };
        steinmetz.nahziel = 0;
        welt.einheiten = vec![neu, steinmetz];
        let t3 = spur.takt(&welt, 3);
        assert!(t3.lines().any(|z| z == "3 5 weg seit 3 uid 40001 (Nummer neu vergeben an uid 47718)"), "{}", t3);
        assert!(t3.lines().any(|z| z.starts_with("3 5 ") && z.split(' ').nth(17) == Some("47718")), "{}", t3);
        assert!(!t3.contains("treffer"), "{}", t3);
    }

    /// Kern 130 (Lauf 129 Takt 4290-4336): ein Brand nimmt Leben, nahangreifer steht auf 1, Einheit 1 ist 84 Felder weit - kein Taeter;
    /// steht der Nahangreifer daneben, ist er es
    #[test]
    fn nahangreifer_nur_wenn_nah_kern130() {
        let mut welt = Welt::neu();
        let mut spur = Spur::neu();
        let mut opfer = einheit(216, 2, 280, 12350);
        let fern = einheit(1, 1, 196, 2500);
        welt.einheiten = vec![opfer, fern];
        spur.takt(&welt, 1);
        opfer.leben -= 75;
        opfer.nahangreifer = 1;
        welt.einheiten = vec![opfer, fern];
        let t2 = spur.takt(&welt, 2);
        assert!(t2.lines().any(|z| z.starts_with("2 216 ") && z.ends_with("| treffer 75 von [] art [] uid []")), "{}", t2);
        let nah = einheit(1, 1, 281, 2500);
        opfer.leben -= 75;
        welt.einheiten = vec![opfer, nah];
        let t3 = spur.takt(&welt, 3);
        assert!(t3.lines().any(|z| z.starts_with("3 216 ") && z.contains("| treffer 75 von [1]")), "{}", t3);
    }
}
