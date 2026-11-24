//! Gruppenangriff im Kern (Kern 43, docs/plans/Plan_Gruppenangriff.md). Daniel 17.11.2026 20:45 "sie sollen alle auf einen punkt und
//! gebündelt vorgeschickt werden, und es soll ein weg gefunden werden wo minimal beschuss erwartet wird"; 20:47 "dabei soll das spiel das
//! ja schlaue berechnen was das beste ist"; 21:04 "eigentlich je takt weil jeden takt ein spiel eine neue einheit bauen könnte"; 21:05
//! "Ja, in den Kern".
//!
//! Dasselbe Modell wie baukasten/gruppenplan.py (Python rechnet es offline nach, die Zahlen stehen dort):
//!   Feuer je Feld   = jeder feindliche Schuetze mit Reichweite und freier Linie (Gebaeude sperren ausser flachen, auf erhoehten steht er
//!                     ueber allem) trifft die Gruppe mit seiner Schussrate, mal EICHUNG (gemessen: wirklicher / vorhergesagter Schaden).
//!   Weg             = Zellen mit dem kleinsten Schaden (Feuer x Takte in der Zelle), Begehbarkeit aus der Weg-Ebene des Spiels.
//!   Schuetze toeten = Leben / (n x Schaden je Takt gegen ihn); Gebaeude = Arbeit eines Mitglieds x Restanteil / n.
//! Gesucht wird die Folge (bis TIEFE Schuetzen, dann das Hauptziel) mit dem fruehesten Fall des Hauptziels, bei der die Gruppe lebt.
//! Jeden Takt: aendert sich etwas, das den Plan betrifft (Mitglieder, Schuetzen und ihre Zelle, Hauptziel), rechnet der Kern neu - im
//! selben Takt. Erst sammeln alle am Sammelpunkt (letztes Feld ohne Feuer auf dem ersten Weg), dann bekommen alle im selben Takt dieselbe
//! Kette. Ueberlebt die Gruppe keinen Plan, wartet sie am Sammelpunkt auf mehr (Daniel 20:13 "so viele sammeln dass einer davon ueberlebt").
//! Alle Werte kommen aus gruppe_werte.txt (schreibt der Lenker vor dem Ring-Eintrag), keiner steht hier fest.

use std::cmp::Ordering;
use std::collections::{BinaryHeap, HashMap, HashSet};

use crate::haende::{self, Auftrag, Buch, ANGRIFF_EINHEIT, ANGRIFF_GEBAEUDE, DANACH_EINHEIT, DANACH_GEBAEUDE, LAUF, WEGPUNKT};
use crate::welt::Welt;

pub const GRUPPE: i32 = 28;
/// Kern 162: so viele Takte zwischen zwei Lord-Pruefungen je Gruppe (eigener Startwert gegen Ruckeln; Rechenzeit je Pruefung im Protokoll)
pub const LORD_PRUEF: i32 = 100;
/// Kern 166: ein angreifender Feind bis so viele Felder an unserem Lord bedroht ihn - dann verteidigen alle, Verluste egal (eigener Startwert)
pub const LORD_SCHUTZ_R: i32 = 30;
/// Kern 168: Bedrohungswert eines Feindes an unserem Lord - groesser als jedes Gebaeude, damit er in Verteiler und Fernkampf zuerst kommt
pub const LORD_SCHUTZ_WERT: f64 = 1.0e6;
/// Kern 172: so viele Felder darf ein feindliches Gebaeude neben der Linie Gruppe -> Lord liegen, um Durchbruch-Kandidat zu sein (eigener Startwert)
pub const DURCHBRUCH_KORRIDOR: i32 = 8;
/// Kern 172: die Zugbruecke ist nie ein Durchbruch (Oktober B-256: "ZUGBRUECKE = 49 ... fuer uns nie ein Weg und kein Abrissziel")
pub const ZUGBRUECKE: i32 = 49;

/// Kern 172 (Daniel 24.11.2026 23:46 "das ist eine luege wir haben das schon vor ueber einem monat geschafft z.B. mit den streitkolben ... da sollte auch das stacken um maximal schnell ein gebaeude/mauer zu zerstoeren und auch die wegberechnung mit minimalem schaden/minimaler weg/schnellste zeit zum lordkill drinne sein", 23:51 "Ja, so bauen" (Blatt SAI_2026-11-24_plan-durchbruch.html)):
/// feindliche Gebaeude zwischen der Gruppe (start) und dem Lord (ziel) - Mitte hoechstens DURCHBRUCH_KORRIDOR Felder neben der Strecke und
/// nicht weiter vom Lord als die Gruppe. Die Stufensuche (planen_ziel) prueft sie als Zwischenziel; ob einer gewaehlt wird, entscheidet die
/// Rechnung (Beschuss, Zeit bis zum Lord-Kill). Vorbild: durchbruch.plane (B-170, 22.10., im Archiv 2026-11-15) - Gebaeude-Kosten
/// Leben / (Schaden x Maenner) x Takte je Treffer; hier rechnet das simulieren mit arbeit je Art und den Koepfen der Gruppe
pub fn durchbruch_kandidaten(welt: &Welt, spieler: i32, start: (i32, i32), ziel: (i32, i32)) -> Vec<i32> {
    let schach = |a: (i32, i32), b: (i32, i32)| (a.0 - b.0).abs().max((a.1 - b.1).abs());
    let n = schach(start, ziel).max(1);
    let punkte: Vec<(i32, i32)> = (0..=n).map(|i| (start.0 + (ziel.0 - start.0) * i / n, start.1 + (ziel.1 - start.1) * i / n)).collect();
    let mut aus: Vec<i32> = welt
        .gebaeude
        .iter()
        .filter(|g| g.besitzer as i32 != spieler && g.besitzer > 0 && g.leben > 0 && g.typ > 0 && g.feuer <= 0 && g.typ as i32 != ZUGBRUECKE)
        .filter(|g| {
            let m = (g.x as i32, g.y as i32);
            schach(m, ziel) <= n && punkte.iter().any(|p| schach(*p, m) <= DURCHBRUCH_KORRIDOR)
        })
        .map(|g| g.nr)
        .collect();
    aus.sort_unstable();
    aus
}

/// Kern 168 (Daniel 24.11.2026 22:30 "wenn dieser bedroht wird dann ist es egal ob alle einheiten sterben hauptsache der lord ueberlebt", 22:55 "ja so umbauen"): bewaffnete Feinde bis LORD_SCHUTZ_R
/// Felder an unserem lebenden Lord - auch weit weg von jedem Gebaeude (Versuch 6 Takt 82410: Lord bei (200, 370), Feind 964 am Lord, nur 1 Freier ging)
pub fn lord_feinde(welt: &Welt, w: &Werte, spieler: i32) -> HashSet<i32> {
    if w.lord == 0 {
        return HashSet::new();
    }
    let lords: Vec<(i32, i32)> = welt.einheiten.iter()
        .filter(|e| e.besitzer as i32 == spieler && e.typ as i32 == w.lord && e.leben > 0)
        .map(|e| (e.x, e.y)).collect();
    welt.einheiten.iter()
        .filter(|e| {
            let t = e.typ as i32;
            e.besitzer as i32 != spieler && e.besitzer > 0 && e.leben > 0 && e.zustand != 0
                && (w.schuetze.contains_key(&t) || w.nahkampf.contains_key(&t)) && (w.bewaffnet.is_empty() || w.bewaffnet.contains(&t))
                && lords.iter().any(|l| (e.x - l.0).abs().max((e.y - l.1).abs()) <= LORD_SCHUTZ_R)
        })
        .map(|e| e.nr).collect()
}
const EPS: f64 = 0.001;

/// Kern 127 (Daniel 22.11.2026 17:43 "wie oft habe ich gesagt dass wir sichtlinien messen muessen nicht luftlinie"): die Abstandsformel des Spiels
/// (findNearestEnemyAndHeadTowardsIt, sicht.abstand_fein) in Feinmass, a und b in Feldern - mit ihr misst das Spiel, ob ein Feind eine Assassine
/// sieht (SICHT 160 Feinmass). Gemessen Lauf 126 Takt 6664: Bogenschuetze 189 bei genau 160 Feinmass sah Assassine 224 (Luftlinie 20,1 Felder)
pub fn abstand_fein(a: (i32, i32), b: (i32, i32)) -> i32 {
    let (dx, dy) = ((a.0 - b.0).abs() * 8, (a.1 - b.1).abs() * 8);
    if dx < dy {
        return ((dx * 2) / 5) * dx / dy + dy;
    }
    if dx == 0 {
        return 0;
    }
    ((dy * 2) / 5) * dy / dx + dx
}

/// Kern 128 (Daniel 22.11.2026 17:48 "Und dieses sichtfeld bekommt literally jede einheit ever im kompletten spiel? Falls nicht get cooking"):
/// liegt b in r Feldern um a - gemessen wie das Spiel seine Feinde sucht (abstand_fein, r x 8 Feinmass), nicht als Luftlinie. Fuer jeden
/// Nahkaempfer, Arbeiter und Feind, der auf eine Einheit zulaeuft oder sie schlaegt
/// Kern 147 (Daniel 22.11.2026 21:11 "abhaengig davon wie schnell unsere einheit ist ... und dem terrain", 23:20 "Ja, so bauen"): die
/// Regel des Spiels fuers Tempo am Hang (calculateUnitMovementSpeed 0x0052F7E0, gerufen einmal je Bewegungsschritt in updateUnits
/// 0x00579300; alle 8 Aufrufe - ein Feld hat 8 Schritte, Ort in Achtelfeldern - gleicht das Spiel die Hoehe der Einheit an die ihres
/// Feldes an). r = Hoehe des Feldes - Hoehe der Einheit; zurueck: (Zuschlag aufs Tempo fuer die naechsten 8 Schritte, Aenderung der
/// Einheitenhoehe). Ab 17 springt die Hoehe ohne Zuschlag (Mauern, Treppen); bergab gibt es keinen Zuschlag.
/// Belegt an Assassine 201, Messlauf 137: 16, 16, 40, 48, 40, 48 Takte auf den Hoehen 8, 9, 14, 21, 23, 27 (data/research/hangtempo_20261122)
pub fn hang_stufe(r: i32) -> (i32, i32) {
    match r {
        17.. => (0, r),
        12..=16 => (5, 4),
        8..=11 => (4, 4),
        4..=7 => (3, 3),
        2..=3 => (1, 2),
        1 => (0, 1),
        0 => (0, 0),
        -3..=-1 => (0, -1),
        -7..=-4 => (0, -2),
        -11..=-8 => (0, -3),
        -16..=-12 => (0, -4),
        _ => (0, r),
    }
}

/// Kern 147: Merker der LogicLayer, bei dem calculateUnitMovementSpeed die Hoehenregel ueberspringt (uVar6 & 0x800000) - dort gilt das
/// Grundtempo. Welche Felder ihn tragen, ist nicht gemessen
pub const HANG_AUS: u32 = 0x0080_0000;

/// Kern 147: Bewegungsschritte je Feld (der Ort einer Einheit zaehlt in Achtelfeldern) - ein Zuschlag z kostet je Feld 8 x z Takte
pub const SCHRITTE_JE_FELD: f64 = 8.0;

/// Kern 147: so viele Achtelfelder muss sich der Feinort einer Einheit vom gemerkten entfernen, damit es als Fortschritt gilt. Eigene
/// Wahl, nicht gemessen: 2 ist der kleinste Wert, bei dem ein Zittern um ein Achtelfeld nicht zaehlt; am steilsten Hang (Zuschlag 5)
/// macht eine Assassine alle 7 Takte einen Schritt, also 2 Achtelfelder in 14 Takten - weit unter neu_nach
pub const FEIN_FORTSCHRITT: i32 = 2;

pub fn in_fein(r: f64, a: (i32, i32), b: (i32, i32)) -> bool {
    abstand_fein(a, b) as f64 <= r * 8.0
}

/// Kern 128: wie in_fein, aber zur naechsten Stelle der Zelle c (zelle Felder breit) - fuer Wege, die durch eine ganze Zelle gehen
pub fn zelle_in_fein(zelle: i32, r: f64, c: (i32, i32), o: (i32, i32)) -> bool {
    let (x0, y0) = (c.0 * zelle, c.1 * zelle);
    let n = (o.0.clamp(x0, x0 + zelle - 1), o.1.clamp(y0, y0 + zelle - 1));
    in_fein(r, n, o)
}
/// Kern 117: so viele Felder bleibt der Stand eines Fernkaempfers innerhalb seiner Schussweite, weil das Ziel weiterlaeuft - STARTWERT, nicht gemessen
const FERN_SPIEL: f64 = 2.0;
const RICHTUNG: [(u8, i32, i32); 8] =
    [(1, 0, -1), (2, 1, -1), (4, 1, 0), (8, 1, 1), (0x10, 0, 1), (0x20, -1, 1), (0x40, -1, 0), (0x80, -1, -1)];

/// Zugriff auf die Karte des Spiels - im Spiel der Speicher, im Test eine Tabelle.
pub trait Karte {
    /// erlaubte Schritte vom Feld zu den Nachbarn (Bits wie RICHTUNG), 0 = gesperrt oder ausserhalb
    fn link(&self, x: i32, y: i32) -> u8;
    /// Nummer des Gebaeudes auf dem Feld, 0 = keins
    fn geb(&self, x: i32, y: i32) -> i32;
    /// kommt eine Einheit des Spielers von a nach b (Wegnetz des Spiels)?
    fn erreichbar(&self, spieler: i32, a: (i32, i32), b: (i32, i32)) -> bool;
    /// Kern 129 (Sichtformel des Spiels, sicht.rs): LogicLayer des Feldes. Vorgabe ohne Spiel: Gebaeudefeld = L_GEBAEUDE
    fn logik(&self, x: i32, y: i32) -> u32 {
        if self.geb(x, y) != 0 { crate::sicht::L_GEBAEUDE } else { 0 }
    }
    /// Kern 129: Gelaendehoehe (HeightLayer); Vorgabe flacher Boden 8 (gemessen im Sandkasten 22.11.)
    fn hoehe(&self, _x: i32, _y: i32) -> i32 {
        8
    }
    /// Kern 129: Baumwert (treeTypeBasedValue1) auf dem Feld, None = kein Baum
    fn baum(&self, _x: i32, _y: i32) -> Option<i32> {
        None
    }
    /// Kern 129: Laufzeit-Art des Gebaeudes nr, -1 = unbekannt (dann aus der Lage)
    fn geb_art(&self, _nr: i32) -> i32 {
        -1
    }
    /// Kern 129: Gebaeudehoehe der Art (Tabelle des Spiels 0x5BB910); Vorgabe die am 22.11. aus dem Speicher gelesenen Werte
    fn geb_hoehe(&self, art: i32) -> i32 {
        crate::sicht::hoehe_gemessen(art)
    }
    /// Kern 137 (Daniel 22.11.2026 20:44 "Ja, Raster 1"): Sichtlinien, die alle Rechner dieser Karte teilen. Die Spielkarte entsteht je
    /// Takt neu und die Linie haengt nur an der Karte - so rechnet jede Linie einmal je Takt statt einmal je Plan (gemessen Probe 42,
    /// Raster 1: 77 ms Sichtlinien je Plan, bis 18 Plaene je Takt). Vorgabe: kein geteilter Speicher
    fn linien(&self) -> Option<&std::cell::RefCell<HashMap<((i32, i32), (i32, i32)), bool>>> {
        None
    }
    /// Kern 138: Feuer je Feld (welcher Schuetze trifft mit wie viel), geteilt von allen Rechnern dieser Karte mit gleichem Schluessel
    /// (Schuetzen, Melder, Beschiesser, Werte ohne Zellgroesse) - so rechnen alle Plaene einer Gruppe im Takt und ihr grober Weg es
    /// einmal (gemessen Probe 42 Raster 1: ein Rechner fuer 5 Plaene 98 / dann 56 ms). Vorgabe: kein geteilter Speicher
    fn feuer(&self) -> Option<&std::cell::RefCell<HashMap<(u64, (i32, i32)), Vec<(i32, f64)>>>> {
        None
    }
}

#[derive(Clone, Debug, Default)]
pub struct Werte {
    pub eichung: f64,
    /// Kern 56: Eichung fuer Feuer auf die stehende Gruppe (Arbeit am Ziel); 0 = wie eichung (feuer_eichung_phasen.py, Probe 55)
    pub eichung_steht: f64,
    pub tempo: f64,
    pub zelle: i32,
    pub rand: i32,
    pub sammel_r: i32,
    pub neu_nach: i32,
    pub wegpunkt_abstand: i32,
    pub neu_ab_feldern: i32,
    pub weg_nach: i32,
    pub nachsehen: i32,
    pub rest_min: f64,
    /// Zeithorizont der Bewertung (wie wirkung.HORIZONT)
    pub horizont: f64,
    /// Schuetzen-Typ -> (Reichweite in Feldern, [(bis Feld, Schaden je Takt)])
    pub schuetze: HashMap<i32, (f64, Vec<(f64, f64)>)>,
    pub groesse: HashMap<i32, i32>,
    /// Schaden je Takt eines Mitglieds gegen eine Art (0 = sonst)
    pub dps_gegen: HashMap<i32, f64>,
    /// Kern 132: Schaden EINES Treffers je Schuetzenart gegen diese Art (gemessen aus der Spur, tools/analysis/treffer_je_art.py)
    pub treffer: HashMap<i32, f64>,
    /// Takte eines Mitglieds an einem Gebaeude der Art (volles Leben), und volles Leben der Art
    pub arbeit: HashMap<i32, f64>,
    pub leben_max: HashMap<i32, f64>,
    pub kein_folgeziel: HashSet<i32>,
    /// Kern 68 (Daniel 18.11. 19:52 "die sollten dann spaeter nachkommen", 20:21 "Ja, dann Laeufe" auf "die Sklaven gehen los, sobald die
    /// Speertraeger am Kornspeicher stehen"): diese Art geht erst los, wenn die Welle der Art folgt_auf am Ziel steht; 0 = sofort
    pub folgt_auf: i32,
    /// Kern 72 (Daniel 18.11. 21:00 "beim kornspeicher eigentlich immer durchspammen ich wuerde das eigentlich bei allem sagen ... wenn man sich
    /// aufhaelt mit bogenschuetzen wird man von anderen bogenschuetzen/nahkaempfern oder bauern getoetet"): Schuetzen sind kein Ziel - nur
    /// Gebaeude und der Lord; unterwegs wird durchgespammt
    pub kein_schuetzenziel: bool,
    /// Kern 72 (Daniel 21:00 "sklaven sammeln sich ... an einem platz wo man ganz einfach als bogenschuetze draufschiessen kann"): der Sammelpunkt
    /// liegt nicht naeher als sammel_abstand an einem Feind (auch Arbeiter, Wild) und ausserhalb der Gefahrenweite jedes Schuetzen
    pub sammel_abstand: f64,
    /// Kern 72: Gefahrenweite je Schuetzenart (spielwerte.gefahr: Erfassen + Weg waehrend des Zielens, gemessen)
    pub gefahr: HashMap<i32, f64>,
    /// Kern 72 (Daniel 21:01 "die sklaven kapieren nicht dass woelfe da sind"): wilde Tiere, die angreifen - zaehlen als Feind fuer den Sammelpunkt
    pub wild: HashSet<i32>,
    /// Kern 74 (Lauf Rotkaeppchen Kern 73: der Sammelpunkt wechselte zwischen Takt 468 und 2212 zwoelfmal, weil wandernde Arbeiter naeher als
    /// 25 Felder kamen - die Speertraeger standen nie an einem Punkt; Daniel 21:18): Arten, die als Feind fuer den Sammelpunkt zaehlen -
    /// bewaffnete (sicht.WAEHLBAR), keine Arbeiter. Leer = alle
    pub bewaffnet: HashSet<i32>,
    /// Kern 79 (Daniel 18.11. 21:36 "ja aber logischerweise nur gleichschnelle einheiten", 21:37 "ja" - Sklaven greifen sofort mit an, 21:43
    /// "ja"): weitere Arten, die in dieser Gruppe mitlaufen - eine Welle, ein Sammelpunkt, ein Plan (gemessen gleich schnell: Speertraeger
    /// und Sklaven je 12 Takte je Feld)
    pub mit: HashSet<i32>,
    /// Kern 59 (Daniel 23:47 "Ja, bauen" - Tausch-Rechnung): Goldpreis je Einheitenart (aus dem Spiel gelesen, gruppenplan.werte_text) und
    /// die eigene Art der Gruppe; ohne beide zaehlen getoetete Gegner nichts
    pub gold: HashMap<i32, f64>,
    /// Kern 160 (Daniel 23.11.2026 22:50 "hatte er holz zum tragen besonders early game ist das viel mehr wert", 23:05 "Ja, weiter so"): je
    /// Arbeiterart Preis je getragenem Stueck und Fluss in Gold je Takt (baukasten/wert.py aus dem Arbeiter-Modell)
    pub arbeiter_wert: HashMap<i32, (f64, f64)>,
    /// Kern 160: Takte bis zum Ersatz eines getoeteten Arbeiters und Aufschlag frueher Ware (frueh, skala) - eigene Startwerte, Regler
    pub ersatz_takte: f64,
    pub frueh: (f64, f64),
    /// Kern 161 (Daniel 23.11.2026 23:13 "einheiten die schon beim gegner sind sind natuerlich besonder wertvoll ... eigene einheiten bekommen
    /// auch ein wertigkeitsbonus je nachdem wie viel einheiten wir haben/gold wir haben und wie nah sie am gegner sind ... Spaeter wenn man mehr
    /// hat kann man auch hoehere risk/rewards eingehen"): (anlauf_skala, knapp, knapp_skala) aus der Werte-Zeile eigen_wert - eigene Startwerte
    pub eigen_wert: (f64, f64, f64),
    /// Kern 161: Faktor auf den Goldpreis eigener Einheiten, je Takt von der Gruppe gesetzt (0 = nicht gesetzt, gilt als 1)
    pub eigen_faktor: f64,
    pub eigen: i32,
    /// Kern 60: Wert je Gebaeudeart in Gold (data/research/gebaeude_werte_gold.json, Vorschlag mit Daniels Freigabe 18.11. 00:06) - nur
    /// Arten mit Wert sind Ziele nach dem Hauptziel
    pub wert_gebaeude: HashMap<i32, f64>,
    /// Kern 62 (Lauf Rotkaeppchen 18.11.: die Gruppe griff den Lord an und starb, 7 -> 1 bis Takt 3466): Schaden, den ein Ziel dieser Art
    /// je Takt an der Gruppe macht, solange sie es bekaempft (gemessen: Lord gegen Speertraeger 150, wirkung.Wissen.dps)
    pub gegenwehr: HashMap<i32, f64>,
    /// Kern 61: Einheitenart des Lords (UT_LORD 55, enums_einheit_gebaeude.txt); 0 = der Lord ist kein Ziel der Gruppe
    pub lord: i32,
    /// Kern 65 (Lauf Rotkaeppchen 18.11.: 19 Assassinen verbrannt, Daniel 19:49 "ich hoffe es gibt den status verbrennen"): Schaden je Takt
    /// an JEDER Einheit im Brand - bis feuer::FEUER_R Felder um ein brennendes Gebaeude und auf/neben Bodenfeuer (feuer::BODEN_R).
    /// Quelle schreibt der Lenker (gruppenplan.BRAND); 0 = Brand zaehlt nicht
    pub brand: f64,
    /// Kern 65 (Daniel 18.11. 19:19 "ausser ... spezielle regeln z.B. Unsichtbarkeit fuer assasinen"): Sichtweite in Feldern, ab der die
    /// Gruppe gesehen wird - feindliche Schuetzen waehlen sie nur, wenn ein waehlbarer Feind hoechstens so weit weg steht (sicht.py, L75:
    /// 160 Feinmass ~ 20 Felder). 0 = immer sichtbar (alle Arten ausser Assassinen)
    pub sicht: f64,
    /// Kern 65: Arten, die eine unsichtbare Gruppe verraten (sicht.WAEHLBAR - kein Arbeiter)
    pub waehlbar: HashSet<i32>,
    /// Kern 83 (Lauf Rotkaeppchen Kern 82: 7 Speertraeger bei Gebaeude 16 von feindlichen Nahkaempfern getoetet - der Plan sagte 3003 Schaden,
    /// er kannte nur Schuetzen; Daniel 22:08 "Ja, alle drei bauen"): Schaden je Takt, den ein feindlicher Nahkaempfer dieser Art an einem
    /// Mitglied macht (wirkung.Wissen.dps, Duell), und wie weit er auf die Gruppe zulaeuft (sicht.HALTUNG_RADIUS); 0 = Nahkampf zaehlt nicht
    pub nahkampf: HashMap<i32, f64>,
    /// Kern 94: eigene Reichweite je Nahkaempfer-Art (dritte Zahl der Zeile nahkampf), sonst nah_reichweite - Arbeiter schlagen nur zu, wer
    /// neben ihnen steht (Lauf Kern 92: Steinmetz 238 traf Speertraeger aus 2 Feldern)
    pub nah_r: HashMap<i32, f64>,
    /// Kern 149: Takte je Feld einer feindlichen Art (Werte-Zeile lauf_art) - wann ein Arbeiter auf seinem Weg wo ankommt
    pub lauf_art: HashMap<i32, f64>,
    /// Kern 150 (Messlauf 139 Takt 2548 und 140 Takt 2537, Daniel 23.11.2026 20:22 "Ja, so bauen" auf "Soll der Sammelpunkt von einer
    /// feindlichen Figur wegruecken, sobald eine daneben steht?"): so viele Felder haelt der Sammelpunkt von einer stehenden feindlichen
    /// Figur ohne Waffe (Art nicht in bewaffnet). 0 = aus
    pub figur_abstand: f64,
    /// Kern 150: so viele Takte auf demselben Feld, dann gilt die Figur als stehend (wandernde Arbeiter liessen den Sammelpunkt im Lauf
    /// Kern 73 zwoelfmal wechseln - Kern 74)
    pub figur_steht: i32,
    /// Kern 151 (Messlauf 141 Takt 2795: Truppe 91 plante in 96 Takten zehnmal neu, das Laufziel sprang; Messlauf 137 ohne Halt: hoechstens
    /// 6 Plaene einer Gruppe in 100 Takten, Messlauf 138-141: 10 bis 15): so viele Plaene (0) derselben Gruppe in so vielen Takten (1)
    /// halten das Spiel an - PLAN FLATTERT. (0, 0) = aus. Die Grenze ist eine eigene Wahl zwischen den gemessenen 6 und 10
    pub flattern: (i32, i32),
    pub nah_reichweite: f64,
    /// Kern 83 (Daniel 22:02 "bevor sie loslaufen muessen sie alle auf einem punkt sein"): Einheiten je Feld einer stehenden Menge (gemessen
    /// Kern 69: 236 von 380 Assassinen hoechstens 6 Felder vom Punkt = 1,4 je Feld; gruppenplan.DICHTE) - daraus der Umkreis, in dem eine Gruppe als "an einem Punkt" gilt; 0 = sammel_r
    pub dichte: f64,
    /// Kern 136 (Stapel-Messung 22.11., je Einheit ein eigener Befehl wie der Kern ihn gibt): bis stapel_max Koepfe stehen alle auf dem
    /// einen Feld am Gebaeude (2-9 Speertraeger in 9 von 9 Faellen, den ganzen Angriff ueber); darueber verteilen sie sich mit dichte_stand
    /// Einheiten je Feld (Median 2,4 aus 8 Aufstellungen bei 10-12). 0 = ein Feld je Kopf
    pub stapel_max: f64,
    /// Kern 138 (Daniel 22.11.2026 20:53 "Ja, Korridor"): feine Wegsuche nur in einem Streifen um den groben Weg - korridor_grob = Zellgroesse
    /// des groben Wegs (0 = aus), korridor = halbe Breite des Streifens in groben Zellen. Findet die feine Suche im Streifen nichts, sucht
    /// sie ohne Streifen
    pub korridor_grob: i32,
    pub korridor: i32,
    pub dichte_stand: f64,
    /// Kern 93 (Daniel 18.11. 23:17 "immer die minimale pause moeglich nehmen ... das ist 1 tick"): bei Tod oder unerwartetem Schaden
    /// eines Mitglieds haelt der Kern das Spiel im selben Takt an (Werte-Zeile halt 1)
    pub halt: bool,
    /// Kern 143 (Daniel 22.11.2026 21:56 "Ja, Messlauf"): der Rechenzeit-Waechter schreibt nur eine Zeile statt anzuhalten - fuer einen
    /// Messlauf, der die Gruende und Zeiten ueber eine ganze Partie zaehlt. Vorgabe aus: er haelt an
    pub rechenzeit_nur_melden: bool,
    /// Kern 158 (Daniel 23.11.2026 22:14 "du hast kein ganzes spiel gemacht", 22:17 ganze 1v2-Partie): die Waechter halten nicht an,
    /// sie schreiben "MELDUNG tick T: <Grund>" - fuer ganze Partien, deren Meldungen danach nach Wirkung geordnet werden
    pub halt_nur_melden: bool,
    /// Kern 147: Laufzeit am Hang nach der Spielregel (hang_stufe) in Wegkosten, Takten und Schaden - nur fuer Arten, bei denen die Regel
    /// an gemessenen Schritten belegt ist (Werte-Zeile "hang 1"; Python: spielwerte.HANG_BELEGT), und nur bei zelle 1
    pub hang: bool,
    /// Kern 108 (Lauf Rotkaeppchen Kern 107, Takt 3425: geplanter Kampf gegen Arbeiter 259, vorhergesagt 224, verloren 240 - das Modell
    /// rechnet unseren Schaden mit 26,75 je Takt, gemessen 25): Spielraum des Halts ueber einer Vorhersage groesser 0 (0,25 = 25 % mehr);
    /// eine Vorhersage von 0 haelt weiter beim ersten Verlust. Quelle: gruppenplan.HALT_SPIEL
    pub halt_spiel: f64,
    /// Kern 109 (Fehler-Auge Lauf 88, Daniel 22.11.2026 15:46 "Fixe alle offensichtlichen probleme sodass die längsten Wartezeiten behoben
    /// sind"): bis zu 46 freie Assassinen standen bis zu 2006 Takte am Sammelpunkt (Takt 25645-27651) - die Welle wartete auf Nachzuegler und
    /// neu gekaufte, obwohl ihr Plan aufging. Ist der Schalter an, geht die Welle mit den Anwesenden los, sobald deren eigener Plan ohne Tote
    /// aufgeht (Daniel 18.11. 22:32 "nur so viel drauf wie es braucht"); die anderen sammeln fuer die naechste. Quelle: gruppenplan.MIT_ANWESENDEN
    pub mit_anwesenden: bool,
    /// Kern 102 (Lauf Rotkaeppchen Kern 101, Takt 7169: Sklave 325 zuendete Haus 78 an und verlor im ersten Takt 75 Leben - der Plan sagte
    /// 0): die Gruppe hat Sklaven (A_SLAVE 71), die ein Gebaeude anzuenden, bevor es faellt (L132: nach ~165 Takten Angriff). Dann steht jeder
    /// Kopf am Gebaeude im Brand (Grundflaeche + feuer::FEUER_R) und braucht FEUER_R Felder, um herauszukommen - das rechnet der Plan je
    /// Gebaeudeziel mit (brand x Koepfe x FEUER_R x tempo), und der Halt nimmt diesen Brand aus, solange er nicht laenger als doppelt so lange dauert
    /// Kern 103 (Lauf 102 Takt 5455: ein Speertraeger allein bekam den Brand angerechnet): die Arten, die anzuenden (Werte-Zeile zuenden 71) -
    /// der Brand zaehlt nur, wenn ein Mitglied der Gruppe eine davon ist
    pub zuender: HashSet<i32>,
    /// Kern 83: so viele Male neu_nach Takte darf ein Kandidat nicht naeher kommen (er bekommt dabei immer wieder den Lauf auf den Punkt),
    /// bevor die Welle ohne ihn geht
    pub aufgeben_nach: i32,
    /// Kern 117 (Daniel 22.11.2026 16:07 "literally jeder einheit soll eine haben und es gibt gemeinsame module und getrennt pro einheit",
    /// 16:17 "ja mach alle vier"): eigene Schussweite der Art in Feldern (Luftlinie, spielwerte.ERFASSEN_FERN, gemessen) - die Gruppe ist eine
    /// Fernkampf-Gruppe und fuehrt jedes Mitglied einzeln (fern_takt). 0 = Nahkampf
    pub fern: f64,
    /// Kern 120 (Daniel 22.11.2026 16:50 "Deine räte" auf "Der Kern übernimmt die Verteidigung - ein Chef je Einheit und dieselbe
    /// Wert-Rechnung für Angriff und Abwehr"): ein feindlicher Kaempfer hoechstens so viele Felder an einem eigenen Gebaeude mit Wert (oder sein
    /// Laufziel hoechstens verteidigen_ziel_r) ist eine Bedrohung - Quelle rollen.BEI_GEBAEUDE / ZIEL_AM_GEBAEUDE (Regel des Waechters seit
    /// 12.10.). 0 = keine Verteidigung
    pub verteidigen_r: f64,
    pub verteidigen_ziel_r: f64,
    /// Kern 164 (Daniel 24.11.2026 22:20 "hier muessen wir eigentlich sofort nach links um den einfallenden angriff des rotkaeppchen
    /// abwehren ... im keim ersticken"): ein bewaffneter Feind, dessen Laufziel hoechstens anmarsch_r Felder an ein eigenes Gebaeude mit Wert
    /// heranfuehrt und naeher ist als er selbst (er kommt), ist schon jetzt eine Bedrohung. 0 = aus
    pub anmarsch_r: f64,
    /// Kern 122 (Lauf 121 Takt 4110: Gebaeude 15 (BT_OXTETHER 4) fing im Takt seines Falls Feuer, Speertraeger 218 daneben verlor 150 - der
    /// Plan sagte 0): Gebaeudearten, die beim Fall brennen (gemessen Laeufe 120/121: Art 4 in 3 von 3 Faellen, alle 27 anderen gefallenen
    /// Ziele nie) - ihr Brand gehoert in den Plan wie der Brand nach dem eigenen Anzuenden (Kern 102). Quelle: gruppenplan.BRENNT_BEIM_FALL
    pub brennt_beim_fall: HashSet<i32>,
}

impl Werte {
    /// Goldpreis eines Mitglieds der Gruppe (0 = unbekannt)
    /// Kern 160 (wie baukasten/wert.py): Wert eines feindlichen Arbeiters jetzt - getragene Ware + Fluss bis zum Ersatz, mal Aufschlag fuer fruehe
    /// Ware, der mit der geschaetzten Ersatzkraft des Gegners (Gold) faellt. None fuer Arten ohne Messung
    pub fn wert_arbeiter(&self, typ: i32, ladung: f64, ersatzkraft: f64) -> Option<f64> {
        let (preis, fluss) = *self.arbeiter_wert.get(&typ)?;
        let (frueh, skala) = self.frueh;
        let gewicht = 1.0 + frueh / (1.0 + ersatzkraft.max(0.0) / skala.max(1.0));
        Some((ladung.max(0.0) * preis + fluss * self.ersatz_takte) * gewicht)
    }

    pub fn gold_eigen(&self) -> f64 {
        // Kern 161: mal dem Faktor fuer Anlauf und Knappheit (ohne Werte-Zeile eigen_wert bleibt es der Goldpreis)
        let f = if self.eigen_faktor > 0.0 { self.eigen_faktor } else { 1.0 };
        self.gold.get(&self.eigen).copied().unwrap_or(0.0) * f
    }

    /// Kern 161: Faktor auf den Goldpreis eigener Einheiten - (1 + Anlauf-Takte zum Gegner / anlauf_skala) x (1 + knapp / (1 + Armeewert /
    /// knapp_skala)). Wer schon beim Gegner steht, ersetzt sich nur mit dem ganzen Weg; wer wenig hat, verliert mehr an einer Einheit
    pub fn eigen_faktor_fuer(&self, anlauf_takte: f64, armeewert: f64) -> f64 {
        let (skala, knapp, knapp_skala) = self.eigen_wert;
        if skala <= 0.0 {
            return 1.0;
        }
        (1.0 + anlauf_takte.max(0.0) / skala) * (1.0 + knapp / (1.0 + armeewert.max(0.0) / knapp_skala.max(1.0)))
    }

    /// Faktor fuer Feuer auf die stehende Gruppe gegenueber dem Feuer beim Laufen (feuer_an rechnet mit eichung)
    pub fn steht(&self) -> f64 {
        if self.eichung_steht > 0.0 && self.eichung > 0.0 { self.eichung_steht / self.eichung } else { 1.0 }
    }

    /// Zeilen "name wert ..." (gruppe_werte.txt); unbekannte Namen sind ein Fehler, damit kein Wert still fehlt.
    /// Kern 102: so viele Takte braucht ein Kopf aus dem Brand seines angezuendeten Ziels heraus (FEUER_R Felder)
    pub fn zuend_takte(&self) -> f64 {
        crate::feuer::FEUER_R as f64 * self.tempo
    }

    pub fn lesen(text: &str) -> Result<Werte, String> {
        let mut w = Werte::default();
        for (i, z) in text.lines().enumerate() {
            let t: Vec<&str> = z.split_whitespace().collect();
            if t.is_empty() || t[0].starts_with('#') {
                continue;
            }
            let f = |k: usize| -> Result<f64, String> {
                t.get(k).ok_or(format!("Zeile {}: zu kurz", i + 1))?.parse::<f64>().map_err(|e| format!("Zeile {}: {}", i + 1, e))
            };
            match t[0] {
                "eichung" => w.eichung = f(1)?,
                "eichung_steht" => w.eichung_steht = f(1)?,
                "tempo" => w.tempo = f(1)?,
                "zelle" => w.zelle = f(1)? as i32,
                "rand" => w.rand = f(1)? as i32,
                "sammel_r" => w.sammel_r = f(1)? as i32,
                "neu_nach" => w.neu_nach = f(1)? as i32,
                "wegpunkt_abstand" => w.wegpunkt_abstand = f(1)? as i32,
                "neu_ab_feldern" => w.neu_ab_feldern = f(1)? as i32,
                "weg_nach" => w.weg_nach = f(1)? as i32,
                "nachsehen" => w.nachsehen = f(1)? as i32,
                "rest_min" => w.rest_min = f(1)?,
                "horizont" => w.horizont = f(1)?,
                "schuetze" => {
                    w.schuetze.insert(f(1)? as i32, (f(2)?, Vec::new()));
                }
                "band" => {
                    let typ = f(1)? as i32;
                    let e = w.schuetze.get_mut(&typ).ok_or(format!("Zeile {}: band vor schuetze {}", i + 1, typ))?;
                    e.1.push((f(2)?, f(3)?));
                }
                // Kern 129: die Sicht rechnet die Formel des Spiels mit Hoehen je Feld (sicht.rs) - die Listen "erhoeht" und "flach"
                // gelten nicht mehr; aeltere Werte-Dateien tragen sie noch
                "erhoeht" | "flach" => {}
                "groesse" => {
                    w.groesse.insert(f(1)? as i32, f(2)? as i32);
                }
                "treffer" => {
                    w.treffer.insert(f(1)? as i32, f(2)?);
                }
                "dps_gegen" => {
                    w.dps_gegen.insert(f(1)? as i32, f(2)?);
                }
                "arbeit" => {
                    w.arbeit.insert(f(1)? as i32, f(2)?);
                }
                "leben_max" => {
                    w.leben_max.insert(f(1)? as i32, f(2)?);
                }
                "gold" => {
                    w.gold.insert(f(1)? as i32, f(2)?);
                }
                "arbeiter_wert" => {
                    w.arbeiter_wert.insert(f(1)? as i32, (f(2)?, f(3)?));
                }
                "ersatz_takte" => w.ersatz_takte = f(1)?,
                "frueh" => w.frueh = (f(1)?, f(2)?),
                "eigen_wert" => w.eigen_wert = (f(1)?, f(2)?, f(3)?),
                "eigen" => w.eigen = f(1)? as i32,
                "brand" => w.brand = f(1)?,
                "sicht" => w.sicht = f(1)?,
                "waehlbar" => {
                    w.waehlbar.insert(f(1)? as i32);
                }
                "lord" => w.lord = f(1)? as i32,
                "gegenwehr" => {
                    w.gegenwehr.insert(f(1)? as i32, f(2)?);
                }
                "wert_gebaeude" => {
                    w.wert_gebaeude.insert(f(1)? as i32, f(2)?);
                }
                "folgt_auf" => w.folgt_auf = f(1)? as i32,
                "kein_schuetzenziel" => w.kein_schuetzenziel = f(1)? != 0.0,
                "sammel_abstand" => w.sammel_abstand = f(1)?,
                "gefahr" => {
                    w.gefahr.insert(f(1)? as i32, f(2)?);
                }
                "wild" => {
                    w.wild.insert(f(1)? as i32);
                }
                "bewaffnet" => {
                    w.bewaffnet.insert(f(1)? as i32);
                }
                "mit" => {
                    w.mit.insert(f(1)? as i32);
                }
                "nahkampf" => {
                    w.nahkampf.insert(f(1)? as i32, f(2)?);
                    if t.len() > 3 {
                        w.nah_r.insert(f(1)? as i32, f(3)?);
                    }
                }
                "nah_reichweite" => w.nah_reichweite = f(1)?,
                "figur_abstand" => w.figur_abstand = f(1)?,
                "figur_steht" => w.figur_steht = f(1)? as i32,
                "flattern" => w.flattern = (f(1)? as i32, f(2)? as i32),
                "lauf_art" => {
                    w.lauf_art.insert(f(1)? as i32, f(2)?);
                }
                "dichte" => w.dichte = f(1)?,
                "dichte_stand" => w.dichte_stand = f(1)?,
                "stapel_max" => w.stapel_max = f(1)?,
                "korridor" => {
                    w.korridor_grob = f(1)? as i32;
                    w.korridor = f(2)? as i32;
                }
                "aufgeben_nach" => w.aufgeben_nach = f(1)? as i32,
                "fern" => w.fern = f(1)?,
                "verteidigen_r" => w.verteidigen_r = f(1)?,
                "verteidigen_ziel_r" => w.verteidigen_ziel_r = f(1)?,
                "anmarsch_r" => w.anmarsch_r = f(1)?,
                "brennt_beim_fall" => {
                    for j in 1..t.len() {
                        w.brennt_beim_fall.insert(f(j)? as i32);
                    }
                }
                "halt" => w.halt = f(1)? != 0.0,
                "rechenzeit_nur_melden" => w.rechenzeit_nur_melden = f(1)? != 0.0,
                "halt_nur_melden" => w.halt_nur_melden = f(1)? != 0.0,
                "hang" => w.hang = f(1)? != 0.0,
                "halt_spiel" => w.halt_spiel = f(1)?,
                "mit_anwesenden" => w.mit_anwesenden = f(1)? != 0.0,
                "zuenden" => {
                    for j in 1..t.len() {
                        w.zuender.insert(f(j)? as i32);
                    }
                }
                "kein_folgeziel" => {
                    w.kein_folgeziel.insert(f(1)? as i32);
                }
                x => return Err(format!("Zeile {}: unbekannter Wert {}", i + 1, x)),
            }
        }
        if w.zelle <= 0 || w.tempo <= 0.0 {
            return Err("zelle und tempo fehlen".into());
        }
        Ok(w)
    }

    fn dps(&self, typ: i32, d: f64) -> f64 {
        self.schuetze.get(&typ).and_then(|(_, b)| b.iter().find(|(bis, _)| d < *bis).map(|x| x.1)).unwrap_or(0.0)
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, PartialOrd, Ord)]
pub enum Ziel {
    Einheit(i32),
    Gebaeude(i32),
}

#[derive(Clone, Copy, Debug)]
pub struct Schuetze {
    pub nr: i32,
    pub typ: i32,
    pub ort: (i32, i32),
    pub leben: f64,
    pub erreichbar: bool,
}

#[derive(Clone, Copy, Debug)]
pub struct Haus {
    pub typ: i32,
    pub ort: (i32, i32),
    pub leben: f64,
}

/// Was eine Planung braucht - aus der Welt des Kerns oder aus einem Test.
pub struct Lage {
    pub schuetzen: Vec<Schuetze>,
    pub haeuser: HashMap<i32, Haus>,
    /// Kern 61 (Daniel 18.11. 00:06 "schnellste killzeit"): Wert des gegnerischen Lords - alles, was mit ihm faellt: die Werte aller
    /// gegnerischen Gebaeude (wert_gebaeude) und das Gold aller gegnerischen Einheiten (gold). Keine eigene Zahl
    pub lord_wert: f64,
    /// Kern 65: Felder im Brand (brennende Gebaeude jeden Besitzers mit feuer::FEUER_R Rand, Bodenfeuer mit feuer::BODEN_R Rand)
    pub brand: HashSet<(i32, i32)>,
    /// Kern 65: Orte der feindlichen Einheiten, die eine unsichtbare Gruppe verraten (nur mit Werte::sicht > 0)
    pub melder: Vec<(i32, i32)>,
    /// Kern 72: Orte aller Feinde (jede Art, auch Arbeiter) und wilder Tiere - der Sammelpunkt haelt sammel_abstand davon (nur mit sammel_abstand > 0)
    pub feinde: Vec<(i32, i32)>,
    /// Kern 75: Zellen, an denen eine Welle nicht weiterkam (Mauer, die die Wegkarte nicht als gesperrt zeigt) - fuer diese Gruppe unbegehbar
    pub sperre: HashSet<(i32, i32)>,
    /// Kern 83: feindliche Nahkaempfer (Arten mit Werte::nahkampf) - Ort, Leben, Art
    pub nah: Vec<Schuetze>,
    /// Kern 95: Arbeitsplatz (Gebaeude-Nummer) je feindlichem Nahkaempfer - ein Arbeiter verteidigt sein eigenes Gebaeude
    pub platz: HashMap<i32, i32>,
    /// Kern 103: eigene Einheiten (Nummer), die anzuenden (Art in Werte.zuender)
    pub zuender: HashSet<i32>,
    /// Kern 113 (Daniel 22.11.2026 16:07 "ODER unterstuetzung kommt dazu egal ob auf unserer oder der Seite des gegners"): eigene Kaempfer
    /// (Arten mit Goldpreis in den Werten) - wer nicht zur Gruppe gehoert und am Stand steht, teilt das feindliche Feuer
    pub eigene: Vec<(i32, (i32, i32))>,
    /// Kern 120: feindliche Kaempfer an eigenen Gebaeuden -> Wert des wertvollsten bedrohten Gebaeudes
    pub bedrohung: HashMap<i32, f64>,
    /// Kern 127: feindliche Schuetzen, die gerade auf eine unserer Einheiten zielen (zieleinheit, jeden Takt aus dem Spiel gelesen)
    pub beschiesst: HashSet<i32>,
    /// Kern 149 (Daniel 23.11.2026 19:43 "der plan sollte nicht erst a b 5 felder zaehlen sondern sobald er weiss dass er im weg kommen
    /// kann. Aber eben mit steigender wertigkeit"; FAIRNESS F13): je feindlichem Arbeiter (Art mit eigener Reichweite) die Felder, die er
    /// nach dem Wegplan des Spiels noch betritt
    pub wege: HashMap<i32, Vec<(i32, i32)>>,
    /// Kern 150: feindliche Figuren ohne Waffe (Nummer, Ort). lage_aus liefert alle; die Gruppe laesst vor dem Planen nur die stehenden
    /// uebrig (figuren_stehend)
    pub figuren: Vec<(i32, (i32, i32))>,
    /// Kern 152 (Messlauf 142 Takt 2246-2308: "Arbeiter auf dem Weg" loeste fuer Arbeiter 223 alle 8 Takte aus, obwohl er keinen neuen
    /// Wegplan bekam - das aus dem Plan errechnete Wegende wechselte zweimal je Feld): Laufziel des Spiels je feindlichem Arbeiter mit
    /// Wegplan (FAIRNESS F13) - daran erkennt die Gruppe einen neuen Weg
    pub wegziel: HashMap<i32, (i32, i32)>,
}

#[derive(Clone, Debug)]
pub struct Schritt {
    pub ziel: Ziel,
    pub zellen: Vec<(i32, i32)>,
    pub takte: f64,
    pub schaden: f64,
    /// Kern 102: davon der Brand nach dem eigenen Anzuenden (in schaden enthalten)
    pub zuend: f64,
    pub n_danach: i32,
}

#[derive(Clone, Debug)]
pub struct Plan {
    pub folge: Vec<Ziel>,
    pub schritte: Vec<Schritt>,
    pub fall: Option<f64>,
    pub rest: f64,
    pub sammel: (i32, i32),
    /// Kern 59: Gold der Gegner, die der Plan unterwegs toetet (Goldpreis ihrer Art)
    pub beute: f64,
}

impl Plan {
    pub fn text(&self) -> String {
        let s: Vec<String> = self.schritte.iter().map(|s| format!("{:?} {:.0} Takte, Schaden {:.0}, danach {}", s.ziel, s.takte, s.schaden, s.n_danach)).collect();
        format!("{:?} -> faellt {}, Rest-Leben {:.0}, Sammelpunkt {:?} | {}", self.folge,
                self.fall.map_or("NIE (Gruppe tot)".to_string(), |t| format!("nach {:.0} Takten", t)), self.rest, self.sammel, s.join("; "))
    }
}

#[derive(PartialEq)]
struct Knoten(f64, (i32, i32));
impl Eq for Knoten {}
impl PartialOrd for Knoten {
    fn partial_cmp(&self, o: &Self) -> Option<Ordering> {
        Some(self.cmp(o))
    }
}
impl Ord for Knoten {
    fn cmp(&self, o: &Self) -> Ordering {
        o.0.partial_cmp(&self.0).unwrap_or(Ordering::Equal).then_with(|| o.1.cmp(&self.1))
    }
}

/// Eine Planung: Feuer je getoeteter Menge zwischengespeichert, Wege je (Menge, Start, Ziel).
pub struct Rechner<'a, K: Karte> {
    karte: &'a K,
    w: &'a Werte,
    lage: &'a Lage,
    spieler: i32,
    box_: (i32, i32, i32, i32),
    frei: HashMap<(i32, i32), bool>,
    quellen: HashMap<(i32, i32), Vec<(i32, f64)>>,
    kosten_je: HashMap<Vec<i32>, Vec<f64>>,
    /// Kern 137: Feuer am Platz je (Tote, Feld, Koepfe) - die Wegsuche fragt es fuer jedes Randfeld des Ziels (Raster 4: 10 -> 44 ms je Plan)
    platz: HashMap<(Vec<i32>, (i32, i32), usize), f64>,
    wege: HashMap<(Vec<i32>, (i32, i32), (i32, i32), i64), Option<(Vec<(i32, i32)>, f64, f64)>>,
    linie: HashMap<((i32, i32), i32, (i32, i32)), bool>,
    pub zaehler_feuer: usize,
    /// Leben, das ein Takt wert ist (Leben der Gruppe / Horizont): der Weg zaehlt Zeit im selben Mass wie die Bewertung
    pub zeitwert: f64,
    /// Kern 65: Koepfe, die durch den Weg gehen - ein Schuetze trifft je Schuss einen, der Brand trifft jeden (planen: Mitglieder,
    /// laufkette: 1)
    koepfe: f64,
    /// Kern 103: unter den Koepfen ist ein Zuender (planen: Mitglieder in Lage.zuender, laufkette: nein)
    zuendet: bool,
    /// Kern 113: die Nummern der planenden Gruppe - wer sonst am Stand steht, ist Unterstuetzung
    mitglieder_nr: HashSet<i32>,
    /// Kern 172: Gebaeude, die planen_ziel als Durchbruch (Zwischenziel vor dem Hauptziel) prueft - setzt die Gruppe fuer Lord-Ziele
    pub durchbruch: Vec<i32>,
    /// Kern 138: Schluessel fuer das geteilte Feuer der Karte (0 = Karte ohne Speicher)
    feuer_schl: u64,
}

impl<'a, K: Karte> Rechner<'a, K> {
    pub fn neu(karte: &'a K, w: &'a Werte, lage: &'a Lage, spieler: i32) -> Self {
        Rechner { karte, w, lage, spieler, box_: (0, 0, 0, 0), frei: HashMap::new(), quellen: HashMap::new(), kosten_je: HashMap::new(), platz: HashMap::new(), wege: HashMap::new(),
                  linie: HashMap::new(), zaehler_feuer: 0, zeitwert: 0.0, koepfe: 1.0, zuendet: false, mitglieder_nr: HashSet::new(), durchbruch: Vec::new(),
                  feuer_schl: if karte.feuer().is_some() { Self::feuer_schluessel(w, lage) } else { 0 } }
    }

    /// Kern 138: alles, wovon quellen_von abhaengt - Schuetzen, Melder, Beschiesser und die Werte (ohne Zellgroesse und Korridor, die das
    /// Feuer je Feld nicht aendern). Gleicher Text = gleiches Feuer; ein ungleicher Text ist nur ein verpasster Treffer, nie ein falscher
    fn feuer_schluessel(w: &Werte, lage: &Lage) -> u64 {
        use std::hash::{Hash, Hasher};
        let mut wf = w.clone();
        wf.zelle = 0;
        wf.korridor_grob = 0;
        wf.korridor = 0;
        let mut b: Vec<i32> = lage.beschiesst.iter().copied().collect();
        b.sort_unstable();
        let mut h = std::collections::hash_map::DefaultHasher::new();
        format!("{:?}|{:?}|{:?}|{:?}", lage.schuetzen, lage.melder, b, wf).hash(&mut h);
        h.finish() | 1
    }

    pub fn mitte(&self, c: (i32, i32)) -> (i32, i32) {
        (c.0 * self.w.zelle + self.w.zelle / 2, c.1 * self.w.zelle + self.w.zelle / 2)
    }

    /// Kern 54 (Probe 53): das Feld, auf das eine Einheit in dieser Zelle geschickt wird - das begehbare Feld mit Eingang, das der Mitte am
    /// naechsten liegt. Vorher war es immer die Mitte: (198,278) lag im Holzfaeller 59 (Weg-Ebene gemessen Takt 2798: Link 0, kein Eingang),
    /// die Zelle zaehlte mit 10 von 16 freien Feldern als begehbar, und das Spiel verwarf jeden Laufbefehl der Gruppe still (wie Probe 16).
    /// Ohne ein solches Feld bleibt es die Mitte.
    pub fn ziel_feld(&self, c: (i32, i32)) -> (i32, i32) {
        let m = self.mitte(c);
        let z = self.w.zelle;
        let mut best: Option<((i32, i32), (i32, i32))> = None;
        for y in c.1 * z..c.1 * z + z {
            for x in c.0 * z..c.0 * z + z {
                if !self.feld_betretbar(x, y) {
                    continue;
                }
                let (dx, dy) = (x - m.0, y - m.1);
                let schl = (dx.abs().max(dy.abs()), dx * dx + dy * dy);
                if best.is_none_or(|(b, _)| schl < b) {
                    best = Some((schl, (x, y)));
                }
            }
        }
        if let Some((_, f)) = best {
            return f;
        }
        // Kern 140 (Lauf 133: Speertraeger 219 bekam von Takt 4079 bis 7719 183-mal den Laufbefehl auf (180, 330) - Wegnetz 0, am stehenden
        // Spiel gemessen; bei Zelle 1 hat die Zelle nur dieses eine Feld und die Mitte kam unbesehen zurueck): ohne betretbares Feld in der
        // Zelle das naechste betretbare Feld im Umkreis sammel_r. Gibt es auch das nicht, bleibt die Mitte - der Waechter haelt dann an
        for d in 1..=self.w.sammel_r.max(1) {
            let mut naechst: Option<(i32, (i32, i32))> = None;
            for dy in -d..=d {
                for dx in -d..=d {
                    if dx.abs().max(dy.abs()) != d || !self.feld_betretbar(m.0 + dx, m.1 + dy) {
                        continue;
                    }
                    let q = dx * dx + dy * dy;
                    if naechst.is_none_or(|(b, _)| q < b) {
                        naechst = Some((q, (m.0 + dx, m.1 + dy)));
                    }
                }
            }
            if let Some((_, f)) = naechst {
                return f;
            }
        }
        m
    }

    fn zelle_von(&self, p: (i32, i32)) -> (i32, i32) {
        (p.0.clamp(0, 399) / self.w.zelle, p.1.clamp(0, 399) / self.w.zelle)
    }

    fn feld_betretbar(&self, x: i32, y: i32) -> bool {
        if self.karte.link(x, y) == 0 {
            return false;
        }
        // man kommt auch hinein (wegkarte._betretbar, Probe 16: Felder mit Ausgang, aber ohne Eingang)
        RICHTUNG.iter().any(|&(bit, dx, dy)| self.karte.link(x - dx, y - dy) & bit != 0)
    }

    /// Zelle begehbar: mehr als die Haelfte ihrer Felder (wie schussfeld.Gitter)
    pub(crate) fn zelle_frei(&mut self, c: (i32, i32)) -> bool {
        if self.lage.sperre.contains(&c) {
            return false; // Kern 75: hier kam eine Welle nicht weiter
        }
        if let Some(&f) = self.frei.get(&c) {
            return f;
        }
        let z = self.w.zelle;
        let mut gut = 0;
        for y in c.1 * z..c.1 * z + z {
            for x in c.0 * z..c.0 * z + z {
                gut += self.feld_betretbar(x, y) as i32;
            }
        }
        let f = gut * 2 > z * z;
        self.frei.insert(c, f);
        f
    }

    fn haus_typ(&self, nr: i32) -> i32 {
        self.lage.haeuser.get(&nr).map_or(-1, |h| h.typ)
    }

    /// Bresenham wie sicht.linie_frei: ein Gebaeude (nicht flach, nicht das unter dem Schuetzen) dazwischen sperrt
    fn linie_frei(&mut self, s: (i32, i32), steht: i32, z: (i32, i32)) -> bool {
        if let Some(&f) = self.linie.get(&(s, steht, z)) {
            return f;
        }
        // Kern 137: erst der Speicher der Karte (alle Plaene dieses Takts)
        let geteilt = self.karte.linien().and_then(|c| c.borrow().get(&(s, z)).copied());
        let frei = match geteilt {
            Some(f) => f,
            None => {
                let f = self.linie_offen(s, steht, z);
                if let Some(c) = self.karte.linien() {
                    c.borrow_mut().insert((s, z), f);
                }
                f
            }
        };
        self.linie.insert((s, steht, z), frei);
        frei
    }

    /// Kern 128: Sichtlinie ohne Zwischenspeicher (fuer Pruefungen, die den Rechner nur lesen) - dieselbe Bresenham-Linie wie linie_frei
    /// Kern 129 (Daniel 22.11.2026 18:49): die Sichtlinie des Spiels (sicht.rs) statt eigener Linie mit flach-Liste. Die Einheiten stehen
    /// in der Feldmitte (Achtelfeld +4) - eine laufende Einheit steht irgendwo im Feld; gemessen ist nur die Ecke frisch gesetzter.
    /// steht (Gebaeude unter dem Schuetzen) liest die Formel selbst aus der Karte
    fn linie_offen(&self, s: (i32, i32), _steht: i32, z: (i32, i32)) -> bool {
        let art_von = |nr: i32| self.haus_typ(nr); // nur wenn die Karte die Art nicht kennt (Tests)
        crate::sicht::schuss_frei(self.karte, &art_von, (s.0 * 8 + 4, s.1 * 8 + 4), (z.0 * 8 + 4, z.1 * 8 + 4))
    }

    /// Feuer auf die Gruppe am Feld p ohne die getoeteten Schuetzen; quellen: je Schuetze sein Teil
    /// Je Feld einmal: welche Schuetzen es mit welchem Schaden treffen (Sichtlinie nur hier) - jede Menge Getoeteter zieht nur ab.
    fn quellen_von(&mut self, p: (i32, i32)) -> &Vec<(i32, f64)> {
        if !self.quellen.contains_key(&p) {
            // Kern 138: erst das geteilte Feuer der Karte
            let geteilt = self.karte.feuer().and_then(|c| c.borrow().get(&(self.feuer_schl, p)).cloned());
            if let Some(v) = geteilt {
                self.quellen.insert(p, v);
                return &self.quellen[&p];
            }
            self.zaehler_feuer += 1;
            let mut q = Vec::new();
            // Kern 65: eine unsichtbare Gruppe (Assassinen) beschiesst keiner, solange kein waehlbarer Feind sie sieht (sicht.py L75)
            // Kern 127 (Lauf 126 Takt 6664, Daniel 22.11. 17:43): gesehen nach der Abstandsformel des Spiels (abstand_fein, SICHT = sicht x 8
            // Feinmass), nicht nach Luftlinie. Und: wer schon auf eines unserer Mitglieder zielt, schiesst weiter, bis die Sichtlinie bricht -
            // ohne Sichtpruefung (Backlog SRE P15 aus dem Code: "einmal beschossen bleibt beschossen bis Sichtlinie gebrochen"); die freie
            // Linie prueft die Schleife unten fuer jeden Schuetzen
            let grenze = (self.w.sicht * 8.0).round() as i32;
            let gesehen = self.w.sicht <= 0.0 || self.lage.melder.iter().any(|m| abstand_fein(*m, p) <= grenze);
            for i in 0..self.lage.schuetzen.len() {
                let sch = self.lage.schuetzen[i];
                if !gesehen && !self.lage.beschiesst.contains(&sch.nr) {
                    continue;
                }
                let Some((r, baender)) = self.w.schuetze.get(&sch.typ) else { continue };
                // Kern 111 (Lauf 109 Takt 5864 und Lauf 110 Takt 8368: Speertraeger 213 bekam 3000 aus 42 bzw. 45 Feldern, der Plan rechnete
                // bis 40; gemessen 22.11. in 4 Mio. Spurzeilen: 691 von 729 echten Pfeiltreffern bis 40 Felder, 21 aus 40-45, 17 weiter): die
                // Gefahr reicht bis zum aeussersten Band (sicht.BAENDER, Bogen 45) - ein Schuetze, der schon zielt, schiesst dort weiter
                let r = baender.iter().map(|b| b.0).fold(*r, f64::max);
                let d2 = ((sch.ort.0 - p.0).pow(2) + (sch.ort.1 - p.1).pow(2)) as f64;
                if d2 > r * r {
                    continue;
                }
                // Kern 129: erhoehte Schuetzen rechnet die Sichtformel selbst (Standhoehe, Ueberspringen nahe Felder)
                let steht = self.karte.geb(sch.ort.0, sch.ort.1);
                if self.linie_frei(sch.ort, steht, p) {
                    q.push((sch.nr, self.w.dps(sch.typ, d2.sqrt()) * self.w.eichung));
                }
            }
            if let Some(c) = self.karte.feuer() {
                c.borrow_mut().insert((self.feuer_schl, p), q.clone());
            }
            self.quellen.insert(p, q);
        }
        &self.quellen[&p]
    }

    /// Feuer auf die Gruppe am Feld p ohne die getoeteten Schuetzen (tot sortiert); quellen: je Schuetze sein Teil
    fn feuer_an(&mut self, tot: &[i32], p: (i32, i32), quellen: Option<&mut HashMap<i32, f64>>) -> f64 {
        let q = self.quellen_von(p);
        let mut s = 0.0;
        match quellen {
            Some(aus) => {
                for &(nr, d) in q.iter().filter(|(nr, _)| tot.binary_search(nr).is_err()) {
                    s += d;
                    *aus.entry(nr).or_insert(0.0) += d;
                }
            }
            None => {
                for &(nr, d) in q {
                    if tot.binary_search(&nr).is_err() {
                        s += d;
                    }
                }
            }
        }
        s
    }

    /// Kern 134 (Schatten-Vergleich 22.11.: der Stand war ein Schattenfeld, die Gruppe drumherum stand in 37 von 50 Lagen mehr im Feuer;
    /// Daniel 19:54 "Ja, so bauen"): Feuer auf die Gruppe, die bei p ihren Platz braucht: so viele begehbare Felder, wie sie Koepfe
    /// hat, die naechsten um p (bei gleichem Abstand die weniger beschossenen). Nicht der ganze dicht_r-Umkreis - der hat 2 Felder Rand
    /// fuers Sammeln und reicht ueber die Schattenkante (Test gruppe_greift_von_der_seite_an_die_kein_schuetze_sieht: mit dem Quadrat
    /// sah jede Seite gleich viel Feuer). Jeder Schuetze, der eines dieser Felder sieht, zaehlt einmal.
    /// Annahme, UNGEMESSEN: die Koepfe stehen so dicht um ihren Stand (im Sandkasten nachzumessen)
    fn feuer_platz(&mut self, tot: &[i32], p: (i32, i32)) -> f64 {
        let koepfe = self.koepfe.round().max(1.0) as usize;
        let schl = (tot.to_vec(), p, koepfe);
        if let Some(&v) = self.platz.get(&schl) {
            return v;
        }
        // Kern 135 (Daniel 20:05 "was wenn ... sich einheiten auf einen punkt stacken?"): so viele Felder, wie die Koepfe bei der Dichte
        // brauchen. Kern 136 (Daniel 20:25 "wenn du die gruppengroesse auf 1 laesst dann sind sie alle auf dem selben ziel"): die Stapel-
        // Messung am Arbeitsplatz, nicht die Sammel-Dichte - bis stapel_max Koepfe stehen alle auf dem einen Feld, darueber dichte_stand je
        // Feld. Ohne Werte ein Feld je Kopf
        let n = if self.w.stapel_max > 0.0 && koepfe as f64 <= self.w.stapel_max {
            1
        } else if self.w.dichte_stand > 0.0 {
            (koepfe as f64 / self.w.dichte_stand).ceil().max(1.0) as usize
        } else {
            koepfe
        };
        let r = Self::dicht_r(self.w, koepfe);
        // Kern 137: Ring fuer Ring nach aussen, bis genug Felder da sind - die naechsten Felder zaehlen zuerst, darum aendert das die Auswahl
        // nicht; vorher wurde jedes Feld des Umkreises bewertet (gemessen Probe 42: 32 ms je Plan nur dafuer)
        let mut felder: Vec<(f64, i32, (i32, i32))> = Vec::new();
        for d in 0..=r {
            for dy in -d..=d {
                for dx in -d..=d {
                    if dx.abs().max(dy.abs()) != d {
                        continue;
                    }
                    let q = (p.0 + dx, p.1 + dy);
                    if self.karte.link(q.0, q.1) == 0 {
                        continue;
                    }
                    felder.push((self.feuer_an(tot, q, None), d, q));
                }
            }
            if felder.len() >= n {
                break;
            }
        }
        felder.sort_by(|a, b| a.1.cmp(&b.1).then(a.0.total_cmp(&b.0)));
        let mut je: HashMap<i32, f64> = HashMap::new();
        for &(_, _, q) in felder.iter().take(n) {
            for &(nr, d) in self.quellen_von(q).iter() {
                if tot.binary_search(&nr).is_err() {
                    let e = je.entry(nr).or_insert(0.0);
                    *e = e.max(d);
                }
            }
        }
        let v = je.values().fold(0.0, |a, b| a + b);
        self.platz.insert(schl, v);
        v
    }

    /// Kern 65: Brand in der Zelle des Feldes p - Schaden je Takt an der ganzen Gruppe (jeder Kopf brennt). Die Zelle brennt, sobald ein
    /// Feld darin brennt: nur die Mitte zu pruefen liess den Weg die Ecke des Brandes anschneiden (Test brand_ist_feuer_je_feld_kern65)
    /// Kern 102: Brand nach dem eigenen Anzuenden eines Gebaeudeziels - jeder Kopf, FEUER_R Felder lang (0 ohne zuenden oder brand)
    pub(crate) fn zuend_schaden(&self, k: Ziel) -> f64 {
        // Kern 122: auch ein Gebaeude, das beim Fall selbst brennt - jeder Kopf am Stand muss FEUER_R Felder heraus
        let faellt_brennend = matches!(k, Ziel::Gebaeude(nr) if self.w.brennt_beim_fall.contains(&self.haus_typ(nr)));
        if (self.zuendet || faellt_brennend) && matches!(k, Ziel::Gebaeude(_)) {
            self.w.brand * self.koepfe * self.w.zuend_takte()
        } else {
            0.0
        }
    }

    pub(crate) fn brand_an(&self, p: (i32, i32)) -> f64 {
        if self.w.brand <= 0.0 || self.lage.brand.is_empty() {
            return 0.0;
        }
        let (c, z) = (self.zelle_von(p), self.w.zelle);
        let brennt = (0..z).any(|dy| (0..z).any(|dx| self.lage.brand.contains(&(c.0 * z + dx, c.1 * z + dy))));
        if brennt { self.w.brand * self.koepfe } else { 0.0 }
    }

    /// Kern 83: Schaden je Takt der feindlichen Nahkaempfer, in deren Reichweite p liegt (ohne die getoeteten) - fuer die Wegkosten: der Weg
    /// weicht ihnen aus wie dem Feuer
    fn nah_an(&self, tot: &[i32], p: (i32, i32)) -> f64 {
        if self.w.nah_reichweite <= 0.0 && self.w.nah_r.is_empty() {
            return 0.0;
        }
        self.lage
            .nah
            .iter()
            .filter(|e| tot.binary_search(&e.nr).is_err())
            .filter(|e| {
                let r = self.w.nah_r.get(&e.typ).copied().unwrap_or(self.w.nah_reichweite);
                in_fein(r, e.ort, p) // Kern 128
            })
            .map(|e| self.w.nahkampf.get(&e.typ).copied().unwrap_or(0.0))
            .sum()
    }

    /// Kern 103 (Lauf Rotkaeppchen Kern 102, Takt 5455: Speertraeger 218 lief 2,8 Felder an Arbeiter 272 (Reichweite 5) vorbei - die Mitte der
    /// Zelle (210, 358) lag 5,4 weg, ihre Ecke (208, 359) 3,2): Nahkaempfer, die irgendein Feld der Zelle c erreichen - wie brand_an (Kern 65)
    pub(crate) fn nah_an_zelle(&self, tot: &[i32], c: (i32, i32)) -> f64 {
        if self.w.nah_reichweite <= 0.0 && self.w.nah_r.is_empty() {
            return 0.0;
        }
        self.lage
            .nah
            .iter()
            .filter(|e| tot.binary_search(&e.nr).is_err())
            .filter(|e| {
                let r = self.w.nah_r.get(&e.typ).copied().unwrap_or(self.w.nah_reichweite);
                zelle_in_fein(self.w.zelle, r, c, e.ort) // Kern 128
            })
            .map(|e| self.w.nahkampf.get(&e.typ).copied().unwrap_or(0.0))
            .sum()
    }

    /// Kern 83: Umkreis, in dem n Mitglieder "an einem Punkt" stehen - so viele Felder, wie sie bei der gemessenen Dichte brauchen, plus zwei
    /// (Lauf Rotkaeppchen Kern 83, Takt 3291: 7 Speertraeger standen 0 bis 3 Felder vom Punkt, der Punkt selbst besetzt - mit plus eins (2)
    /// galt Einheit 219 bei 3 Feldern als festhaengend und blieb zurueck)
    pub(crate) fn dicht_r(w: &Werte, n: usize) -> i32 {
        if w.dichte <= 0.0 {
            return w.sammel_r;
        }
        let seite = (n.max(1) as f64 / w.dichte).sqrt();
        (((seite - 1.0) / 2.0).ceil().max(0.0) as i32) + 2
    }

    /// Kern 72: liegt p fuer einen Sammelpunkt zu nah am Feind - in der Gefahrenweite eines lebenden Schuetzen oder naeher als sammel_abstand an
    /// irgendeinem Feind oder wilden Tier
    pub(crate) fn sammel_gefahr(&self, tot: &[i32], p: (i32, i32)) -> bool {
        self.sammel_gefahr_rand(tot, p, 0.0)
    }

    /// Kern 146 (Messlauf 136: 71 von 153 Plaenen kamen von "Sammelpunkt in Gefahr" - 22-mal kam derselbe Punkt wieder, 41-mal ein Punkt
    /// 1 bis 5 Felder daneben; der Sammelpunkt lag genau auf der Grenze, jeder Schritt eines Schuetzen verschob ihn): dieselbe Pruefung,
    /// jede Weite um rand Felder groesser. Ein Punkt, der so sicher ist, liegt rand Felder hinter der Grenze (wie der Rueckzugsort seit Kern 81)
    pub(crate) fn sammel_gefahr_rand(&self, tot: &[i32], p: (i32, i32), rand: f64) -> bool {
        let d2 = |a: (i32, i32)| ((a.0 - p.0).pow(2) + (a.1 - p.1).pow(2)) as f64;
        // Kern 128: ein Schuetze ist nur Gefahr, wenn er die Stelle sieht - die Sichtlinie (Mauern, Gebaeude) wie beim Feuer
        let schuetze = self.lage.schuetzen.iter().any(|s| {
            tot.binary_search(&s.nr).is_err()
                && self.w.gefahr.get(&s.typ).is_some_and(|g| d2(s.ort) <= (g + rand) * (g + rand))
                && self.linie_offen(s.ort, self.karte.geb(s.ort.0, s.ort.1), p)
        });
        let a = self.w.sammel_abstand;
        // Kern 80 (Lauf Rotkaeppchen Kern 79, Daniel 21:49 "du laesst die sklaven einfach verbrennen"): ein Sammelpunkt im Brand ist genauso
        // Gefahr - der Sammelpunkt (282, 210) lag neben Haus 82 (280, 210), das die eigenen Sklaven angezuendet hatten; 5 Sklaven warteten dort
        // und verbrannten (je 75 Schaden je Takt, Takt-Spur 9838-10802)
        // Kern 101 (Lauf 100, Takt 2631: Sammelpunkt (258, 230) neben dem Steinbruch, Steinmetz 253 traf Speertraeger 215 auf dem Weg dorthin -
        // Arbeiter zaehlen seit Kern 74 nicht als Feind fuer den Sammelpunkt): Nahkaempfer mit eigener Reichweite (Arbeiter, die zurueckschlagen)
        // halten den Sammelpunkt in ihrer Reichweite fern
        let arbeiter = self.lage.nah.iter().any(|e| self.w.nah_r.get(&e.typ).is_some_and(|r| in_fein(*r + rand, e.ort, p)));
        // Kern 128: Feinde laufen nach der Abstandsformel des Spiels auf uns zu (findNearestEnemyAndHeadTowardsIt)
        // Kern 150 (Messlauf 140 Takt 2473-2537: Speertraeger 215 schlug 2 Felder vor dem Sammelpunkt (279, 216) von selbst auf Figur 308,
        // Art 9, die seit Takt 2345 auf (280, 218) stand - 62 Treffer, kein Schritt naeher, Halt): eine stehende Figur ohne Waffe haelt den
        // Sammelpunkt figur_abstand Felder fern
        let fa = self.w.figur_abstand;
        let figur = fa > 0.0 && self.lage.figuren.iter().any(|(_, f)| in_fein(fa + rand, *f, p));
        schuetze || (a > 0.0 && self.lage.feinde.iter().any(|f| in_fein(a + rand, *f, p))) || self.brand_an(p) > 0.0 || arbeiter || figur
    }

    /// Kern 81: begehbar, ohne Brand und ohne Gefahr
    pub(crate) fn feld_frei_sicher(&mut self, q: (i32, i32)) -> bool {
        self.feld_betretbar(q.0, q.1) && self.zelle_frei(self.zelle_von(q)) && self.brand_an(q) <= 0.0 && !self.sammel_gefahr(&[], q)
    }

    /// Kern 80: das naechste begehbare Feld um p ohne Brand und ohne Gefahr (sammel_gefahr), Ring fuer Ring bis max Felder; gibt es keines,
    /// das naechste ohne Brand; sonst None
    /// Kern 132 (Lauf 131 Takt 7255-7356: Speertraeger 218 mit 2.860 Leben lief in die Reichweite von Bogenschuetze 212 - der Weg kostete
    /// im Mittel 2.346, ein Pfeil nimmt 3.000): toetet ein einziger Treffer eines gesehenen Schuetzen diesen Kopf?
    pub(crate) fn ein_treffer_toetet(&self, leben: f64) -> bool {
        self.lage.schuetzen.iter().any(|s| self.w.treffer.get(&s.typ).is_some_and(|t| *t >= leben))
    }

    /// Kern 132: Kette fuer einen Kopf, den ein Treffer toetet - nie durch Feuer: steht er sicher, bleibt er (leer); sonst zum naechsten
    /// sicheren Punkt, wenn der Weg dorthin feuerfrei ist. None = die Kette darf bleiben (kein Feuer auf dem Weg oder der Kopf traegt Treffer)
    pub(crate) fn kette_fuer_verwundeten(&mut self, ort: (i32, i32), leben: f64, ziel: (i32, i32), max: i32) -> Option<(Vec<Auftrag>, f64)> {
        if !self.ein_treffer_toetet(leben) {
            return None;
        }
        let (_, s) = self.laufkette_schaden(ort, ziel);
        if s <= 0.0 {
            return None;
        }
        if self.feuer_an(&[], ort, None) <= 0.0 {
            return Some((Vec::new(), 0.0));
        }
        let p = self.sicherer_punkt(ort, max)?;
        let (k, s2) = self.laufkette_schaden(ort, p);
        Some((k, s2))
    }

    pub(crate) fn sicherer_punkt(&mut self, p: (i32, i32), max: i32) -> Option<(i32, i32)> {
        self.sicherer_punkt_wo(p, max, 0.0, None)
    }

    /// Kern 146: der naechste Punkt um p, der rand Felder hinter jeder Gefahrengrenze liegt (sammel_gefahr_rand); gibt es keinen, der
    /// naechste ohne Gefahr, sonst der naechste ohne Brand. Mit von zaehlen nur Felder, die eine Einheit von dort erreicht (Wegnetz des
    /// Spiels) - ein Sammelpunkt hinter einer Mauer nuetzt nichts
    pub(crate) fn sicherer_punkt_wo(&mut self, p: (i32, i32), max: i32, rand: f64, von: Option<(i32, i32)>) -> Option<(i32, i32)> {
        let mut ohne_rand: Option<(i32, i32)> = None;
        let mut ohne_brand: Option<(i32, i32)> = None;
        for d in 1..=max {
            for dy in -d..=d {
                for dx in -d..=d {
                    if dx.abs().max(dy.abs()) != d {
                        continue;
                    }
                    let q = (p.0 + dx, p.1 + dy);
                    if !(0..400).contains(&q.0) || !(0..400).contains(&q.1) || !self.feld_betretbar(q.0, q.1) {
                        continue;
                    }
                    if !self.zelle_frei(self.zelle_von(q)) || self.brand_an(q) > 0.0 {
                        continue;
                    }
                    if von.is_some_and(|v| !self.karte.erreichbar(self.spieler, v, q)) {
                        continue;
                    }
                    if !self.sammel_gefahr_rand(&[], q, rand) {
                        return Some(q);
                    }
                    if rand > 0.0 && ohne_rand.is_none() && !self.sammel_gefahr(&[], q) {
                        ohne_rand = Some(q);
                    }
                    ohne_brand.get_or_insert(q);
                }
            }
        }
        ohne_rand.or(ohne_brand)
    }

    fn in_box(&self, c: (i32, i32)) -> bool {
        c.0 >= self.box_.0 && c.0 <= self.box_.2 && c.1 >= self.box_.1 && c.1 <= self.box_.3
    }

    /// Zellen der Box: Breite, Hoehe, Index einer Zelle (None ausserhalb)
    fn box_masse(&self) -> (i32, i32) {
        (self.box_.2 - self.box_.0 + 1, self.box_.3 - self.box_.1 + 1)
    }
    fn idx(&self, c: (i32, i32)) -> Option<usize> {
        let (bw, _) = self.box_masse();
        if self.in_box(c) { Some(((c.1 - self.box_.1) * bw + (c.0 - self.box_.0)) as usize) } else { None }
    }

    /// Kosten einer Zelle fuer diese Menge Getoeteter: Feuer je Takt, -1 = unbegehbar (je Menge ein Feld, Wert erst bei Bedarf)
    /// Kosten einer Zelle (-1 = unbegehbar). Kern 137: ohne eigenen Speicher - die Wegsuche haelt die Tabelle je Menge Getoeteter
    /// (kosten_je) selbst und schlaegt sie direkt nach; vorher lief je Nachbarfeld ein Nachschlagen ueber die ganze Liste der Toten
    /// Kern 172 P1: eine Zelle, die erst durch ein im Plan gefallenes Gebaeude begehbar wird - tot traegt gefallene Gebaeude als -nr
    /// (simulieren), damit Wege- und Kosten-Ablage (Schluessel tot) sie unterscheiden
    fn zelle_frei_offen(&self, tot: &[i32], c: (i32, i32)) -> bool {
        if !tot.iter().any(|t| *t < 0) || self.lage.sperre.contains(&c) {
            return false;
        }
        let z = self.w.zelle;
        let mut gut = 0;
        for y in c.1 * z..c.1 * z + z {
            for x in c.0 * z..c.0 * z + z {
                let g = self.karte.geb(x, y);
                gut += (self.feld_betretbar(x, y) || (g != 0 && tot.contains(&-g))) as i32;
            }
        }
        gut * 2 > z * z
    }

    fn kosten_neu(&mut self, tot: &[i32], c: (i32, i32)) -> f64 {
        if self.zelle_frei(c) || self.zelle_frei_offen(tot, c) {
            let m = self.mitte(c);
            self.feuer_an(tot, m, None) + self.brand_an(m) + self.nah_an_zelle(tot, c) // Kern 83/103: Nahkaempfern ausweichen (ganze Zelle)
        } else {
            -1.0
        }
    }

    /// (Zellen, Takte, Schaden) des Wegs mit dem kleinsten Schaden plus Zeitwert (Dijkstra ueber die Box, Felder statt Tabellen)
    /// arbeit: Takte, die die Gruppe am Ziel steht - Kern 49 (Daniel 22:11 "davon schießen doch nur die die sicht haben ... weil du hinter
    /// dem kornspeicher bist"): die Gruppe arbeitet auf der Zelle VOR dem Ziel, deren Feuer zaehlt arbeit Takte lang; so waehlt der Weg die
    /// Seite, von der am wenigsten Schuetzen sehen. Vorher zaehlte das Feuer in der Mitte des Gebaeudes - dort sieht keiner hin (Probe 42:
    /// Kornspeicher 20 Mitte 0 je Takt, Seiten 13,4 bis 43,5).
    pub fn weg(&mut self, tot: &[i32], start: (i32, i32), ziel: (i32, i32), arbeit: f64) -> Option<(Vec<(i32, i32)>, f64, f64)> {
        let z = self.zelle_von(ziel);
        self.weg_zu(tot, start, &[z], arbeit)
    }

    /// Kern 57 (Probe 56, Daniel 23:28 "Ja, Seite festlegen"): wie weg, aber das Ziel sind mehrere Zellen - bei einem Gebaeude jede Zelle,
    /// die es bedeckt. Vorher war es nur die Zelle seiner Mitte; an die grenzten beim Kornspeicher 20 (224..229 x 304..309) nur die Nord-
    /// und Westseite, die Suedseite (Feuer-Modell bei Takt 3016: 52 je Takt gegen 74 im Norden) konnte der Plan nie waehlen.
    pub fn weg_zu(&mut self, tot: &[i32], start: (i32, i32), ziele: &[(i32, i32)], arbeit: f64) -> Option<(Vec<(i32, i32)>, f64, f64)> {
        let s = self.zelle_von(start);
        let (Some(&z0), Some(&z1)) = (ziele.first(), ziele.last()) else { return None };
        let z = (z0.0 * 1000 + z1.0, z0.1 * 1000 + z1.1); // Schluessel fuer die Ablage: erste und letzte Zielzelle
        let schl = (tot.to_vec(), s, z, arbeit.round() as i64);
        if let Some(w) = self.wege.get(&schl) {
            return w.clone();
        }
        // Kern 138: erst der grobe Weg, dann feldgenau im Streifen darum; ohne Treffer im Streifen die volle Suche
        let maske = self.korridor_maske(tot, start, ziele, arbeit);
        let mut erg = self.weg_suche(tot, start, s, ziele, arbeit, maske.as_deref());
        if erg.is_none() && maske.is_some() {
            erg = self.weg_suche(tot, start, s, ziele, arbeit, None);
        }
        self.wege.insert(schl, erg.clone());
        erg
    }

    /// Kern 138: Zellen der Box, die im Streifen um den groben Weg liegen (None = Korridor aus oder kein grober Weg). Der grobe Weg ist
    /// derselbe Rechner mit korridor_grob als Zellgroesse - dieselben Kosten, dieselbe Zeit, nur auf groeberen Zellen
    fn korridor_maske(&mut self, tot: &[i32], start: (i32, i32), ziele: &[(i32, i32)], arbeit: f64) -> Option<Vec<bool>> {
        let (z, g) = (self.w.zelle, self.w.korridor_grob);
        if g <= z || z <= 0 || g % z != 0 {
            return None;
        }
        let f = g / z;
        let mut wg = self.w.clone();
        wg.zelle = g;
        wg.korridor_grob = 0;
        let mut grob = Rechner::neu(self.karte, &wg, self.lage, self.spieler);
        grob.zeitwert = self.zeitwert;
        grob.koepfe = self.koepfe;
        grob.zuendet = self.zuendet;
        grob.mitglieder_nr = self.mitglieder_nr.clone();
        grob.box_ = (self.box_.0 / f, self.box_.1 / f, self.box_.2 / f, self.box_.3 / f);
        let mut gz: Vec<(i32, i32)> = ziele.iter().map(|c| (c.0 / f, c.1 / f)).collect();
        gz.sort_unstable();
        gz.dedup();
        let (weg, _, _) = grob.weg_zu(tot, start, &gz, arbeit)?;
        // Streifen als grobes Raster (direkt ausgerechnet, kein Nachschlagen in einer Menge - das kostete 40.000 Abfragen je Suche)
        let k = self.w.korridor.max(0);
        let (g0, g1) = (grob.box_.0, grob.box_.1);
        let (gw, gh) = grob.box_masse();
        let mut drin = vec![false; (gw * gh).max(0) as usize];
        for &c in weg.iter().chain(gz.iter()) {
            for dy in -k..=k {
                for dx in -k..=k {
                    let (x, y) = (c.0 + dx - g0, c.1 + dy - g1);
                    if x >= 0 && y >= 0 && x < gw && y < gh {
                        drin[(y * gw + x) as usize] = true;
                    }
                }
            }
        }
        let (bw, bh) = self.box_masse();
        let mut maske = vec![false; (bw * bh) as usize];
        for y in 0..bh {
            let gy = (self.box_.1 + y) / f - g1;
            for x in 0..bw {
                let gx = (self.box_.0 + x) / f - g0;
                maske[(y * bw + x) as usize] = gx >= 0 && gy >= 0 && gx < gw && gy < gh && drin[(gy * gw + gx) as usize];
            }
        }
        Some(maske)
    }

    /// Kern 147: gilt die Hang-Regel fuer diese Planung (Werte-Zeile hang, Raster 1 - bei groeberen Zellen liegen mehrere Felder zwischen
    /// zwei Zellmitten, der Rueckstand liesse sich nicht je Feld rechnen)
    fn hang_an(&self) -> bool {
        self.w.hang && self.w.zelle == 1
    }

    /// Kern 147: Takte, die das Feld nach ueber die ebene Laufzeit hinaus kostet, wenn die Einheit vom Feld von kommt und dort schon auf
    /// dessen Hoehe steht - fuer die Wegsuche (jeder Schritt kennt nur seine zwei Felder)
    fn hang_schritt(&self, von: (i32, i32), nach: (i32, i32)) -> f64 {
        if !self.hang_an() {
            return 0.0;
        }
        if self.karte.logik(nach.0, nach.1) & HANG_AUS != 0 {
            return 0.0;
        }
        SCHRITTE_JE_FELD * hang_stufe(self.karte.hoehe(nach.0, nach.1) - self.karte.hoehe(von.0, von.1)).0 as f64
    }

    /// Kern 147: Zusatztakte je Feld eines Weges, genau nach der Regel - die Hoehe der Einheit rueckt je Feld nur um ihre Stufe nach, auf
    /// einem steilen Stueck waechst der Rueckstand. Feld 0 ist der Start (die Einheit steht dort auf seiner Hoehe)
    pub(crate) fn hang_folge(&self, zellen: &[(i32, i32)]) -> Vec<f64> {
        let mut aus = vec![0.0; zellen.len()];
        if !self.hang_an() || zellen.is_empty() {
            return aus;
        }
        let mut u = self.karte.hoehe(zellen[0].0, zellen[0].1);
        let mut z_alt = 0;
        for (k, c) in zellen.iter().enumerate().skip(1) {
            // Felder mit dem Merker HANG_AUS: das Spiel setzt das Grundtempo und laesst die Hoehe der Einheit, wie sie ist
            if self.karte.logik(c.0, c.1) & HANG_AUS != 0 {
                z_alt = 0;
                continue;
            }
            let r = self.karte.hoehe(c.0, c.1) - u;
            let (z, dh) = hang_stufe(r);
            // 1 bis 3 Stufen bergab: das Spiel senkt nur die Hoehe und fasst das Tempo nicht an - der Zuschlag von vorher gilt weiter
            let z = if (-3..=-1).contains(&r) { z_alt } else { z };
            aus[k] = SCHRITTE_JE_FELD * z as f64;
            u += dh;
            z_alt = z;
        }
        aus
    }

    fn weg_suche(&mut self, tot: &[i32], start: (i32, i32), s: (i32, i32), ziele: &[(i32, i32)], arbeit: f64, maske: Option<&[bool]>)
        -> Option<(Vec<(i32, i32)>, f64, f64)> {
        let tz = self.w.tempo * self.w.zelle as f64;
        let (bw, bh) = self.box_masse();
        let zi_alle: Vec<usize> = ziele.iter().filter_map(|&c| self.idx(c)).collect();
        let (Some(si), false) = (self.idx(s), zi_alle.is_empty()) else {
            return None;
        };
        let n = (bw * bh) as usize;
        // Kern 137: Zielzellen und Kosten als Tabellen zum direkten Nachschlagen (Raster 1: 16 Zielzellen je Gebaeude, 335.000 Schritte)
        let mut ziel_tab = vec![false; n];
        for &i in &zi_alle {
            ziel_tab[i] = true;
        }
        let ist_ziel = |i: usize| ziel_tab[i];
        let mut tabelle = self.kosten_je.remove(tot).unwrap_or_else(|| vec![-2.0; n]);
        let mut zi = usize::MAX;
        let mut dist = vec![f64::MAX; n];
        let mut vor = vec![usize::MAX; n];
        let mut fertig = vec![false; n];
        let mut q = BinaryHeap::new();
        dist[si] = 0.0;
        // A*: jeder Zellschritt kostet mindestens Zeitwert x Takte (+ EPS) - die Schachdistanz zum Ziel mal das ist nie zu viel
        let schritt_min = self.zeitwert * tz + EPS;
        let h = |c: (i32, i32)| ziele.iter().map(|z| (c.0 - z.0).abs().max((c.1 - z.1).abs())).min().unwrap_or(0) as f64 * schritt_min;
        q.push(Knoten(h(s), s));
        while let Some(Knoten(_, c)) = q.pop() {
            let ci = self.idx(c).unwrap();
            if fertig[ci] {
                continue;
            }
            let d = dist[ci];
            fertig[ci] = true;
            if ist_ziel(ci) {
                zi = ci;
                break;
            }
            for &(_, dx, dy) in RICHTUNG.iter() {
                let nc = (c.0 + dx, c.1 + dy);
                let Some(ni) = self.idx(nc) else { continue };
                if maske.is_some_and(|m| !m[ni]) && !ist_ziel(ni) {
                    continue; // Kern 138: ausserhalb des Streifens um den groben Weg
                }
                if fertig[ni] {
                    continue;
                }
                let k = if tabelle[ni] > -1.5 {
                    tabelle[ni]
                } else {
                    let v = self.kosten_neu(tot, nc);
                    tabelle[ni] = v;
                    v
                };
                let am_ziel = ist_ziel(ni);
                if am_ziel && ist_ziel(ci) {
                    continue; // innerhalb des Gebaeudes geht es nicht weiter
                }
                if k < 0.0 && !am_ziel {
                    continue; // das Ziel selbst (Gebaeude, Schuetze auf einem Gebaeude) darf unbegehbar sein
                }
                let nd = if am_ziel {
                    // am Ziel: die Gruppe steht auf c und arbeitet dort
                    let m = self.mitte(c);
                    // Kern 95: auch Nahkaempfer am Standplatz (vorher nur Feuer und Brand - die Gruppe stand auf der Seite der Arbeiter)
                    d + (self.feuer_platz(tot, m) * self.w.steht() + self.brand_an(m) + self.nah_an(tot, m)) * arbeit + self.zeitwert * tz + EPS // Kern 134
                } else {
                    // Kern 147: am Hang steht die Einheit laenger auf dem Feld - Zeit und Feuer zaehlen so lange
                    d + (k + self.zeitwert) * (tz + self.hang_schritt(c, nc)) + EPS
                };
                if nd < dist[ni] {
                    dist[ni] = nd;
                    vor[ni] = ci;
                    q.push(Knoten(nd + h(nc), nc));
                }
            }
        }
        self.kosten_je.insert(tot.to_vec(), tabelle);
        let erg = if zi != usize::MAX {
            let mut ind = vec![zi];
            while *ind.last().unwrap() != si {
                ind.push(vor[*ind.last().unwrap()]);
            }
            ind.reverse();
            let zellen: Vec<(i32, i32)> = ind.iter().map(|&i| (self.box_.0 + i as i32 % bw, self.box_.1 + i as i32 / bw)).collect();
            // Kern 147: die Folge genau - auf jedem Feld ausser dem Start und dem Ziel die Zusatztakte der Hang-Regel
            let hang = self.hang_folge(&zellen);
            let innen = 1..zellen.len().saturating_sub(1).max(1);
            let takte = (zellen.len() - 1) as f64 * tz + hang[innen.clone()].iter().sum::<f64>();
            // Schaden unterwegs: alle Zellen ausser dem Ziel selbst (dort arbeitet die Gruppe von der Zelle davor aus)
            // Kern 121 (Lauf 120 Takt 4358-4361: Sklave 278 stand im Brand von Gebaeude 81, der Plan der Hauptgruppe sagte 131 - die Startzelle
            // zaehlte nie): auch der Ort, an dem die Gruppe steht, kostet Feuer und Brand - fuer die halbe Zelle, die sie braucht, um herauszukommen
            let mut schaden = (self.feuer_an(tot, start, None) + self.brand_an(start)) * tz / 2.0;
            for k in innen {
                let m = self.mitte(zellen[k]);
                schaden += (self.feuer_an(tot, m, None) + self.brand_an(m)) * (tz + hang[k]);
            }
            Some((zellen, takte, schaden))
        } else {
            None
        };
        erg
    }

    /// Kern 57: die Zellen, die das Ziel bedeckt - ein Gebaeude von seiner Ecke (h.ort) ueber groesse Felder, eine Einheit ihre Zelle
    fn ziel_zellen(&self, z: Ziel, ort: (i32, i32)) -> Vec<(i32, i32)> {
        match z {
            Ziel::Gebaeude(n) => match self.lage.haeuser.get(&n) {
                Some(h) => {
                    let b = self.w.groesse.get(&h.typ).copied().unwrap_or(1).max(1);
                    let (a, e) = (self.zelle_von(h.ort), self.zelle_von((h.ort.0 + b - 1, h.ort.1 + b - 1)));
                    (a.1..=e.1).flat_map(|y| (a.0..=e.0).map(move |x| (x, y))).collect()
                }
                None => vec![self.zelle_von(ort)],
            },
            Ziel::Einheit(_) => vec![self.zelle_von(ort)],
        }
    }

    /// Kern 120: eine feindliche Einheit als Ziel - Schuetze, Lord oder Nahkaempfer (vorher nur die Liste der Schuetzen)
    fn einheit(&self, nr: i32) -> Option<&Schuetze> {
        self.lage.schuetzen.iter().find(|s| s.nr == nr).or_else(|| self.lage.nah.iter().find(|s| s.nr == nr))
    }

    fn ort(&self, z: Ziel) -> Option<(i32, i32)> {
        match z {
            Ziel::Einheit(n) => self.einheit(n).map(|s| s.ort),
            Ziel::Gebaeude(n) => self.lage.haeuser.get(&n).map(|h| {
                let b = self.w.groesse.get(&h.typ).copied().unwrap_or(1);
                (h.ort.0 + b / 2, h.ort.1 + b / 2)
            }),
        }
    }

    fn arbeit(&self, z: Ziel, n: i32) -> Option<f64> {
        let n = n.max(1) as f64;
        match z {
            Ziel::Einheit(nr) => {
                let s = self.einheit(nr)?;
                let d = self.w.dps_gegen.get(&s.typ).or(self.w.dps_gegen.get(&0)).copied().unwrap_or(0.0);
                if d <= 0.0 { None } else { Some(s.leben / (n * d)) }
            }
            Ziel::Gebaeude(nr) => {
                let h = self.lage.haeuser.get(&nr)?;
                let a = *self.w.arbeit.get(&h.typ).or(self.w.arbeit.get(&0))?;
                let voll = self.w.leben_max.get(&h.typ).copied().unwrap_or(h.leben).max(h.leben).max(1.0);
                Some(a * (h.leben / voll).max(self.w.rest_min) / n)
            }
        }
    }

    pub fn simulieren(&mut self, start: (i32, i32), mut leben: f64, einzel: f64, folge: &[Ziel]) -> Plan {
        let mut tot: Vec<i32> = Vec::new();
        let (mut ort, mut t) = (start, 0.0);
        let mut schritte = Vec::new();
        let mut sammel = start;
        let mut beute = 0.0;
        for (i, &k) in folge.iter().enumerate() {
            let Some(zo) = self.ort(k) else {
                return Plan { folge: folge.to_vec(), schritte, fall: None, rest: leben, sammel, beute };
            };
            let n_vorher = (leben / einzel).ceil().max(1.0) as i32;
            let arbeit_schaetzung = self.arbeit(k, n_vorher).unwrap_or(0.0);
            let ziel_zellen = self.ziel_zellen(k, zo);
            let Some((zellen, takte, mut schaden)) = self.weg_zu(&tot, ort, &ziel_zellen, arbeit_schaetzung) else {
                return Plan { folge: folge.to_vec(), schritte, fall: None, rest: leben, sammel, beute };
            };
            // wer unterwegs faellt, arbeitet am Ziel nicht mehr mit
            let n = ((leben - schaden) / einzel).ceil().max(1.0) as i32;
            let Some(arbeit) = self.arbeit(k, n) else {
                return Plan { folge: folge.to_vec(), schritte, fall: None, rest: leben, sammel, beute };
            };
            if i == 0 {
                // Kern 54: der Sammelpunkt ist ein begehbares Feld der Zelle (ziel_feld), das Feuer zaehlt weiter an der Mitte
                let mut sicher_bis = 0; // die letzte Zelle vor der ersten Gefahr auf dem Weg
                for (j, &c) in zellen.iter().enumerate() {
                    let m = self.mitte(c);
                    if self.feuer_an(&tot, m, None) + self.brand_an(m) > 0.0 || self.sammel_gefahr(&tot, m) {
                        break;
                    }
                    sicher_bis = j;
                }
                // Kern 146 (Messlauf 136: 41-mal wanderte der Sammelpunkt um 1 bis 5 Felder, je ein erzwungener Plan - er lag auf der
                // letzten sicheren Zelle, also genau auf der Grenze): von dort zurueck bis zur ersten Zelle, die sammel_r Felder hinter
                // der Grenze liegt, wie der Rueckzugsort seit Kern 81. Der Rand ist sammel_r, bei einer grossen Gruppe ihr Platzbedarf
                // (dicht_r) - die ganze Menge soll hinter der Grenze stehen. Gibt es auf dem Weg keine solche Zelle, steht die Gruppe schon
                // im Randstreifen: sie bleibt, wo sie ist, und rueckt nicht nach vorn auf die Grenze (dort laege der Punkt beim naechsten
                // Schritt eines Schuetzen wieder in Gefahr - hin und her)
                let rand = self.w.sammel_r.max(Self::dicht_r(self.w, self.koepfe as usize)) as f64;
                let j = (0..=sicher_bis).rev().find(|&j| !self.sammel_gefahr_rand(&tot, self.mitte(zellen[j]), rand)).unwrap_or(0);
                sammel = self.ziel_feld(zellen[j]);
            }
            // die Gruppe arbeitet von der Zelle vor dem Ziel aus (Kern 49) - nicht in der Mitte des Gebaeudes, wohin keiner sieht
            let stand = if zellen.len() >= 2 { self.mitte(zellen[zellen.len() - 2]) } else { zo };
            // Kern 113: eigene Kaempfer, die nicht zur Gruppe gehoeren und am Stand stehen (sammel_r), ziehen Schuesse auf sich - jeder
            // Schuss trifft einen Kopf, die Gruppe traegt ihren Anteil
            let helfer = self
                .lage
                .eigene
                .iter()
                .filter(|(nr, o)| !self.mitglieder_nr.contains(nr) && (o.0 - stand.0).abs().max((o.1 - stand.1).abs()) <= self.w.sammel_r)
                .count() as f64;
            let anteil = self.koepfe / (self.koepfe + helfer);
            schaden += (self.feuer_platz(&tot, stand) * self.w.steht() * anteil + self.brand_an(stand)) * arbeit; // Kern 134: ganzer Platz
            // Kern 102: Sklaven zuenden das Gebaeude an - jeder Kopf am Stand brennt, bis er FEUER_R Felder weg ist
            let zuend = self.zuend_schaden(k);
            schaden += zuend;
            // Kern 62: eine Einheit schlaegt zurueck, solange die Gruppe sie bekaempft (der Lord 150 je Takt) - vorher fehlte das ganz
            if let Ziel::Einheit(nr) = k {
                // Kern 120: ein Nahkaempfer als Ziel schlaegt mit seinem Nahkampfschaden zurueck (die Schleife der Nahkaempfer unten
                // uebergeht das Ziel selbst - vorher zaehlte sein Schlag gar nicht)
                let typ = self.einheit(nr).map_or(-1, |s| s.typ);
                schaden += self.w.gegenwehr.get(&typ).or(self.w.nahkampf.get(&typ)).copied().unwrap_or(0.0) * arbeit;
            }
            // Kern 83: feindliche Nahkaempfer in Reichweite des Weges oder des Standes - jeder schlaegt zu, bis die Gruppe ihn getoetet hat
            // (sein Leben / Schaden der Gruppe an ihm) oder sie aus seiner Reichweite ist; wer faellt, zaehlt als Beute
            if self.w.nah_reichweite > 0.0 || !self.w.nah_r.is_empty() {
                let tz = self.w.tempo * self.w.zelle as f64;
                let n_kampf = ((leben - schaden) / einzel).ceil().max(1.0);
                let innen = zellen.len().saturating_sub(1).max(1);
                // Kern 103: Zellen, nicht ihre Mitten. Kern 105 (Lauf Rotkaeppchen Kern 104, Takt 2716: Speertraeger 217 stand nach dem Aufgeben
                // seiner Truppe 2 Felder neben Arbeiter 254, der ihn schon schlug - der neue Plan sagte 0): auch die Startzelle zaehlt, aus ihr
                // muss die Gruppe erst heraus
                let wege: Vec<(i32, i32)> = zellen[0..innen].to_vec();
                let mut gefallen = Vec::new();
                for e in &self.lage.nah {
                    if tot.binary_search(&e.nr).is_ok() || k == Ziel::Einheit(e.nr) {
                        continue;
                    }
                    let dps = self.w.nahkampf.get(&e.typ).copied().unwrap_or(0.0);
                    if dps <= 0.0 {
                        continue;
                    }
                    let r = self.w.nah_r.get(&e.typ).copied().unwrap_or(self.w.nah_reichweite); // Kern 94
                    // Kern 149 (Messlauf 138 Takt 2635-2701: Steinmetz 252 lief auf seinem Arbeitsweg an den Stand von Speertraeger 219 heran,
                    // der Plan zaehlte ihn nur an seinem Ort von damals; Messlauf 139: der gelesene Wegplan trifft in 147 von 153 Faellen auf
                    // 2 Felder): ein Arbeiter mit Wegplan steht zur Zeit z dort, wo sein Plan ihn hinfuehrt - Feld j nach (j + 1) x seinen
                    // Takten je Feld, am Ende des Plans bleibt er. Die Gruppe ist auf Wegzelle i zur Zeit t + i x tz und am Stand von
                    // t + takte bis t + takte + arbeit. Gezaehlt wird die Zeit, in der beide in Reichweite sind - je frueher er da ist,
                    // desto mehr (Daniels "steigende Wertigkeit")
                    let plan_e = self.lage.wege.get(&e.nr).filter(|f| !f.is_empty());
                    let tzw = self.w.lauf_art.get(&e.typ).copied().unwrap_or(self.w.tempo).max(1.0);
                    let ort_um = |z: f64| -> (i32, i32) {
                        match plan_e {
                            Some(f) => {
                                let j = (z / tzw).floor() as i64 - 1;
                                if j < 0 { e.ort } else { f[(j as usize).min(f.len() - 1)] }
                            }
                            None => e.ort,
                        }
                    };
                    let mut zeit = wege.iter().enumerate().filter(|(i, c)| zelle_in_fein(self.w.zelle, r, **c, ort_um(t + *i as f64 * tz))).count() as f64 * tz;
                    // Kern 95: wer am Zielgebaeude arbeitet, verteidigt es - er kommt an jeden Standplatz (gemessen: Holzfaeller 223 griff den
                    // Speertraeger an seiner Huette 66 an)
                    let verteidigt = matches!(k, Ziel::Gebaeude(g) if self.lage.platz.get(&e.nr) == Some(&g));
                    if verteidigt {
                        zeit += arbeit;
                    } else {
                        // am Stand: ab dem ersten Zeitpunkt der Arbeit, zu dem er in Reichweite steht, bis zu ihrem Ende
                        let (von, bis) = (t + takte, t + takte + arbeit);
                        let mut zeiten = vec![von];
                        if let Some(f) = plan_e {
                            zeiten.extend((0..f.len()).map(|j| (j + 1) as f64 * tzw).filter(|z| *z > von && *z < bis));
                        }
                        if let Some(z) = zeiten.into_iter().find(|z| in_fein(r, ort_um(*z), stand)) {
                            zeit += bis - z;
                        }
                    }
                    if zeit <= 0.0 {
                        continue;
                    }
                    let unser = self.w.dps_gegen.get(&e.typ).or(self.w.dps_gegen.get(&0)).copied().unwrap_or(0.0) * n_kampf;
                    let toeten = if unser > 0.0 { e.leben / unser } else { f64::INFINITY };
                    schaden += dps * zeit.min(toeten);
                    if zeit >= toeten {
                        gefallen.push(e.nr);
                        beute += self.w.gold.get(&e.typ).copied().unwrap_or(0.0);
                    }
                }
                tot.extend(gefallen);
                tot.sort_unstable();
            }
            leben -= schaden;
            t += takte + arbeit;
            let n_danach = if leben > 0.0 { (leben / einzel).ceil() as i32 } else { 0 };
            schritte.push(Schritt { ziel: k, zellen, takte: takte + arbeit, schaden, zuend, n_danach });
            if leben <= 0.0 {
                return Plan { folge: folge.to_vec(), schritte, fall: None, rest: leben, sammel, beute };
            }
            if let Ziel::Einheit(nr) = k {
                tot.push(nr);
                tot.sort_unstable();
                // Kern 59: der getoetete Schuetze zaehlt mit seinem Goldpreis
                let typ = self.einheit(nr).map_or(-1, |s| s.typ);
                beute += if self.w.lord != 0 && typ == self.w.lord { self.lage.lord_wert } else { self.w.gold.get(&typ).copied().unwrap_or(0.0) };
                beute += self.lage.bedrohung.get(&nr).copied().unwrap_or(0.0); // Kern 120: das Gebaeude, das er nicht mehr zerstoert
            }
            if let Ziel::Gebaeude(nr) = k {
                // Kern 60: das zerstoerte Gebaeude zaehlt mit seinem Wert
                let typ = self.lage.haeuser.get(&nr).map_or(-1, |h| h.typ);
                beute += self.w.wert_gebaeude.get(&typ).copied().unwrap_or(0.0);
                // Kern 172 P1: seine Felder sind fuer den Rest des Plans begehbar (Durchbruch)
                tot.push(-nr);
                tot.sort_unstable();
            }
            ort = zo;
        }
        Plan { folge: folge.to_vec(), schritte, fall: Some(t), rest: leben, sammel, beute }
    }

    /// Bewertung: Arbeit der Gruppe nach dem Fall bis zum Horizont = (Horizont - Fallzeit) x uebrige Mitglieder (Leben / volles Leben eines).
    /// Frueh fertig UND viele uebrig zaehlen beide (Daniel 20:45 "dann direkt weg nd die gebäude darunter killen"). Ohne Fall: nach Rest-Leben.
    pub fn wert(&self, p: &Plan, einzel: f64) -> f64 {
        match p.fall {
            // Kern 59 (Tausch): getoetete Gegner zaehlen wie Mitglieder im Wert ihres Goldes - ein Bogenschuetze (10 Gold) wie ein
            // Speertraeger (10 Gold); ohne Goldpreise wie bisher nur die Mitglieder
            Some(t) => {
                let g = self.w.gold_eigen();
                let beute = if g > 0.0 { p.beute / g } else { 0.0 };
                (self.w.horizont - t) * (p.rest.max(0.0) / einzel + beute)
            }
            // stirbt die Gruppe, zaehlt, wie weit sie kommt (Rest-Leben) - f64::MIN + rest verlor den Unterschied durch Rundung (Kern 49)
            None => -1.0e12 + p.rest,
        }
    }

    /// Alle Plaene, bester zuerst (nach wert).
    pub fn planen(&mut self, mitglieder: &[(i32, (i32, i32), f64)], haupt: i32) -> Vec<Plan> {
        self.planen_ziel(mitglieder, Ziel::Gebaeude(haupt))
    }

    /// Kern 56: das Hauptziel darf auch ein Schuetze sein (Daniel 23:17 "nach dem kill des kornspeichers auch einfach auf die
    /// naechstgelegenen zugaenglichen bogenschuetzen gehen")
    /// Kern 86: Rahmen, Koepfe und Zeitwert fuer eine Planung dieser Mitglieder zu diesem Ziel - (Start, Leben, Einzelleben)
    fn vorbereiten(&mut self, mitglieder: &[(i32, (i32, i32), f64)], haupt_z: Ziel) -> Option<((i32, i32), f64, f64)> {
        if mitglieder.is_empty() {
            return None;
        }
        self.koepfe = mitglieder.len() as f64;
        self.zuendet = mitglieder.iter().any(|m| self.lage.zuender.contains(&m.0));
        self.mitglieder_nr = mitglieder.iter().map(|m| m.0).collect();
        let n = mitglieder.len() as i32;
        let start = (mitglieder.iter().map(|m| m.1 .0).sum::<i32>() / n, mitglieder.iter().map(|m| m.1 .1).sum::<i32>() / n);
        let leben: f64 = mitglieder.iter().map(|m| m.2).sum();
        let einzel = mitglieder.iter().map(|m| m.2).fold(1.0, f64::max);
        let ziel = self.ort(haupt_z)?;
        self.zeitwert = if self.w.horizont > 0.0 { leben / self.w.horizont } else { 0.0 };
        self.wege.clear();
        self.kosten_je.clear();
        self.platz.clear();
        let mut punkte = vec![start, ziel];
        punkte.extend(self.lage.schuetzen.iter().map(|s| s.ort));
        let r = self.w.rand;
        let z = self.w.zelle;
        self.box_ = (
            (punkte.iter().map(|p| p.0).min().unwrap() - r).max(0) / z,
            (punkte.iter().map(|p| p.1).min().unwrap() - r).max(0) / z,
            (punkte.iter().map(|p| p.0).max().unwrap() + r).min(399) / z,
            (punkte.iter().map(|p| p.1).max().unwrap() + r).min(399) / z,
        );
        Some((start, leben, einzel))
    }

    /// Kern 166 (Daniel 24.11.2026 22:30 "der verteiler darf immer truppen au...): faellt das Ziel mit diesen Mitgliedern - (Plan, eigener Verlust an Leben); Tote erlaubt
    pub fn schafft_mit_verlust(&mut self, mitglieder: &[(i32, (i32, i32), f64)], haupt_z: Ziel) -> Option<(Plan, f64)> {
        let (start, leben, einzel) = self.vorbereiten(mitglieder, haupt_z)?;
        let p = self.simulieren(start, leben, einzel, &[haupt_z]);
        let verlust = leben - p.rest.max(0.0);
        p.fall.is_some().then_some((p, verlust))
    }

    /// Kern 86: schaffen diese Mitglieder das eine Ziel, ohne dass einer faellt? (nur das Ziel, keine Schuetzen unterwegs - durchspammen)
    pub fn schafft_ohne_verlust(&mut self, mitglieder: &[(i32, (i32, i32), f64)], haupt_z: Ziel) -> Option<Plan> {
        let (start, leben, einzel) = self.vorbereiten(mitglieder, haupt_z)?;
        let p = self.simulieren(start, leben, einzel, &[haupt_z]);
        let n = mitglieder.len() as i32;
        (p.fall.is_some() && p.schritte.last().is_some_and(|s| s.n_danach >= n) && traegt_spielraum(&p, n, leben, einzel, self.w.halt_spiel))
            .then_some(p)
    }

    pub fn planen_ziel(&mut self, mitglieder: &[(i32, (i32, i32), f64)], haupt_z: Ziel) -> Vec<Plan> {
        let Some((start, leben, einzel)) = self.vorbereiten(mitglieder, haupt_z) else { return Vec::new() };
        let abwehr_ziel = matches!(haupt_z, Ziel::Einheit(n) if self.lage.bedrohung.contains_key(&n));
        let kandidaten_alle: Vec<Schuetze> = self
            .lage
            .schuetzen
            .iter()
            .copied()
            .filter(|s| s.erreichbar && self.karte.erreichbar(self.spieler, start, s.ort) && haupt_z != Ziel::Einheit(s.nr))
            .filter(|s| !self.w.kein_schuetzenziel || s.typ == self.w.lord) // Kern 72: durchspammen, nur der Lord bleibt Ziel
            // Kern 167 (Versuch 6, Takt 56144: die Abwehr-Truppe gegen Bogenschuetze 201 plante zuerst den Lord 138, 120 Felder abseits):
            // ein Abwehr-Plan (Hauptziel ist ein Angreifer) nimmt keinen feindlichen Lord als Zwischenziel, ausser er greift selbst an
            .filter(|s| !(abwehr_ziel && self.w.lord != 0 && s.typ == self.w.lord && !self.lage.bedrohung.contains_key(&s.nr)))
            .collect();
        // Kern 49 (Daniel 17.11.2026 22:05 "da steht jetzt nicht drinnen er bis zu x schützen hoffentlich oder?", 22:06 "Ja, ersetzen"):
        // keine feste Zahl (vorher hoechstens 6 Kandidaten, 3 davon zuerst; Grundgesetz P2.34). Jeder erreichbare Schuetze ist Kandidat;
        // Stufe fuer Stufe kommt ein Schuetze dazu. Weiter verfolgt wird jede Folge, die den besten Plan der Stufe davor schlaegt - eine
        // Folge, die nichts verbessert, wird nicht verlaengert. Ohne eine solche Folge ist die Suche zu Ende.
        // Kern 172 P2: dazu die Durchbruch-Gebaeude (nur wenn die Gruppe sie gesetzt hat, fuer Lord-Ziele)
        let kand: Vec<Ziel> = kandidaten_alle.iter().map(|s| Ziel::Einheit(s.nr))
            .chain(self.durchbruch.iter().filter(|nr| self.lage.haeuser.contains_key(nr)).map(|&nr| Ziel::Gebaeude(nr)))
            .filter(|z| *z != haupt_z)
            .collect();
        let mut plaene: Vec<Plan> = vec![self.simulieren(start, leben, einzel, &[haupt_z])];
        let mut bester = self.wert(&plaene[0], einzel);
        let mut stufe: Vec<Vec<Ziel>> = vec![vec![]];
        while !stufe.is_empty() {
            let mut neu: Vec<(f64, Vec<Ziel>)> = Vec::new();
            for p in &stufe {
                for &k in &kand {
                    if p.contains(&k) {
                        continue;
                    }
                    let mut q = p.clone();
                    q.push(k);
                    let mut f: Vec<Ziel> = q.clone();
                    f.push(haupt_z);
                    let plan = self.simulieren(start, leben, einzel, &f);
                    let w = self.wert(&plan, einzel);
                    plaene.push(plan);
                    neu.push((w, q));
                }
            }
            let vorher = bester;
            neu.retain(|(w, _)| *w > vorher);
            if neu.is_empty() {
                break; // ein Schuetze mehr verbessert nichts mehr
            }
            // Kern 59: weiter verlaengert wird nur die beste Folge dieser Stufe. Mit Beute (Tausch) verbessert fast jeder weitere Schuetze den
            // Wert - jede bessere Folge zu verlaengern probierte bei 12 dichten Schuetzen alle Reihenfolgen durch (Test rechenzeit_zwoelf_
            // dichte_schuetzen: 512 MB, Absturz). Keine feste Zahl: die Suche endet weiter erst, wenn kein Schuetze mehr etwas verbessert
            let (bw, bq) = neu.into_iter().fold((f64::MIN, Vec::new()), |a, x| if x.0 > a.0 { (x.0, x.1) } else { a });
            bester = bester.max(bw);
            stufe = vec![bq];
        }
        plaene.sort_by(|a, b| self.wert(b, einzel).partial_cmp(&self.wert(a, einzel)).unwrap_or(Ordering::Equal));
        plaene
    }

    /// Kern 60 (Daniel 18.11. 00:04 "in der situation waere es wohl besser sie gehen auf die zwei bogenschuetzen ... dann [markt] dann haus",
    /// 00:06 "bitte fixen"): nach dem Hauptziel die beste Folge aus erreichbaren Schuetzen und Gebaeuden mit Wert - Stufe fuer Stufe die
    /// beste Folge um ein Ziel verlaengert, solange das den Wert verbessert. Ein Kill macht die spaeteren Ziele billiger (weniger Feuer),
    /// das sieht nur die ganze Folge. Gibt den Plan, wenn er mehr wert ist als nichts zu tun (alle bleiben, Horizont ganz), und diesen Wert.
    pub fn folge_danach(&mut self, mitglieder: &[(i32, (i32, i32), f64)], ziele: &[Ziel]) -> (Option<Plan>, f64) {
        let n = mitglieder.len().max(1) as i32;
        let start = (mitglieder.iter().map(|m| m.1 .0).sum::<i32>() / n, mitglieder.iter().map(|m| m.1 .1).sum::<i32>() / n);
        let leben: f64 = mitglieder.iter().map(|m| m.2).sum();
        let einzel = mitglieder.iter().map(|m| m.2).fold(1.0, f64::max);
        let ohne = self.w.horizont * leben / einzel;
        if ziele.is_empty() {
            return (None, ohne);
        }
        self.zeitwert = if self.w.horizont > 0.0 { leben / self.w.horizont } else { 0.0 };
        self.wege.clear();
        self.kosten_je.clear();
        self.platz.clear();
        let (r, z) = (self.w.rand, self.w.zelle);
        let mut punkte = vec![start];
        punkte.extend(ziele.iter().filter_map(|&k| self.ort(k)));
        punkte.extend(self.lage.schuetzen.iter().map(|s| s.ort));
        self.box_ = (
            (punkte.iter().map(|p| p.0).min().unwrap() - r).max(0) / z,
            (punkte.iter().map(|p| p.1).min().unwrap() - r).max(0) / z,
            (punkte.iter().map(|p| p.0).max().unwrap() + r).min(399) / z,
            (punkte.iter().map(|p| p.1).max().unwrap() + r).min(399) / z,
        );
        // Kern 61 (Lauf gegen den Kriegsfuerst: ab Takt 6576 griff die Gruppe nicht mehr an, Daniel 00:15 "dann haben sie einfach aufgehoert
        // zu angreifen"): Warten zaehlte die Mitglieder bis zum Horizont - als waeren stehende Speertraeger etwas wert. Jetzt lohnt eine
        // Folge, wenn ihre Beute (in Mitgliedern gleichen Goldes) groesser ist als die Mitglieder, die sie kostet; unter diesen gewinnt der
        // beste Wert. ohne bleibt nur fuer das Protokoll
        let g = self.w.gold_eigen();
        let tausch = |p: &Plan| g > 0.0 && p.beute / g > (leben - p.rest.max(0.0)) / einzel;
        let (mut beste, mut bester) = (None::<Plan>, f64::MIN);
        let mut folge: Vec<Ziel> = Vec::new();
        loop {
            let mut stufe: Option<(f64, Plan)> = None;
            // jedes neue Ziel an jeder Stelle der Folge - ein Schuetze, der ein Gebaeude bestreicht, lohnt sich vor ihm, nicht danach
            // (Test nach_dem_hauptziel_erst_den_schuetzen_dann_das_gebaeude)
            for &k in ziele {
                if folge.contains(&k) {
                    continue;
                }
                for stelle in 0..=folge.len() {
                    let mut f = folge.clone();
                    f.insert(stelle, k);
                    let p = self.simulieren(start, leben, einzel, &f);
                    if p.fall.is_none() || !tausch(&p) {
                        continue;
                    }
                    let w = self.wert(&p, einzel);
                    if stufe.as_ref().is_none_or(|(sw, _)| w > *sw) {
                        stufe = Some((w, p));
                    }
                }
            }
            match stufe {
                Some((w, p)) if w > bester => {
                    bester = w;
                    folge = p.folge.clone();
                    beste = Some(p);
                }
                _ => break,
            }
        }
        (beste, ohne)
    }

    /// Kern 64 (Lauf Kriegsfuerst 18.11. 19:29, Daniel 19:38 "Ja, fixen"): Laufkette von start nach ziel um das Feuer herum - Wegpunkte der
    /// Wegsuche (Feuer je Feld, wie der Angriffsweg), am Ende das Ziel selbst. Vorher gingen Sammeln und Rueckzug als ein einziger Laufbefehl:
    /// das Spiel nahm den geraden Weg, Sklave 264 lief von (267, 283) mitten durch die Bogenschuetzen zum Sammelpunkt und starb (Takt 7964)
    pub fn laufkette(&mut self, start: (i32, i32), ziel: (i32, i32)) -> Vec<Auftrag> {
        self.laufkette_schaden(start, ziel).0
    }

    /// Kern 124: die Laufkette und der Schaden, den ein Kopf auf diesem Weg erwartet (Feuer und Brand je Zelle, Startort seit Kern 121)
    pub fn laufkette_schaden(&mut self, start: (i32, i32), ziel: (i32, i32)) -> (Vec<Auftrag>, f64) {
        // Rahmen der Suche: rand plus die groesste Reichweite der Schuetzen (aus den Spielwerten) - sonst kann der Weg das Feuer nicht
        // verlassen (Test kern64: Reichweite 40, rand 30, der Umweg blieb im Feuer)
        let reich = self.lage.schuetzen.iter().filter_map(|s| self.w.schuetze.get(&s.typ).map(|x| x.0.ceil() as i32)).max().unwrap_or(0);
        let (r, z) = (self.w.rand + reich, self.w.zelle);
        let mut punkte = vec![start, ziel];
        punkte.extend(self.lage.schuetzen.iter().map(|s| s.ort));
        self.box_ = (
            (punkte.iter().map(|p| p.0).min().unwrap() - r).max(0) / z,
            (punkte.iter().map(|p| p.1).min().unwrap() - r).max(0) / z,
            (punkte.iter().map(|p| p.0).max().unwrap() + r).min(399) / z,
            (punkte.iter().map(|p| p.1).max().unwrap() + r).min(399) / z,
        );
        // Kern 65: die Kosten je Zelle gehoeren zum Suchrahmen und zur Kopfzahl - beide aendern sich hier (Kern 64 nutzte sie weiter)
        self.wege.clear();
        self.kosten_je.clear();
        self.platz.clear();
        self.koepfe = 1.0;
        self.zuendet = false;
        let zz = self.zelle_von(ziel);
        let tz = self.w.tempo * self.w.zelle as f64;
        let (mut kette, schaden): (Vec<Auftrag>, f64) = match self.weg_zu(&[], start, &[zz], 0.0) {
            Some((zellen, _, s)) => {
                // Kern 125 (Lauf 124 Takt 5974: Speertraeger 215 stand zwischen Jaeger, Jagdhund und Holzfaeller, 15 je Takt - der Weg zaehlte
                // nur Feuer und Brand): auch zuschlagende Nahkaempfer am Start (halbe Zelle) und an jeder Zelle des Weges
                let nah = self.nah_an(&[], start) * tz / 2.0
                    + zellen.iter().skip(1).map(|c| self.nah_an(&[], self.mitte(*c)) * tz).sum::<f64>();
                (self.wegpunkte(&zellen).into_iter().map(|p| Auftrag { art: LAUF, a: p.0, b: p.1 }).collect(), s + nah)
            }
            None => (Vec::new(), 0.0),
        };
        kette.push(Auftrag { art: LAUF, a: ziel.0, b: ziel.1 });
        (kette, schaden)
    }

    /// Wegpunkte einer Zellfolge: Zellmitten, wo die Richtung wechselt, hoechstens alle wegpunkt_abstand Felder einer
    /// Kern 140 (Lauf 133: Speertraeger 215 bekam bei Zelle 1 Ketten mit 33-39 Wegpunkten, 1-3 Felder auseinander - an jedem Knick des
    /// feinen Wegs einer; er lief im Zickzack, Daniel 21:18 "laeuft hin und her"): ein Wegpunkt steht nur dort, wo er noetig ist. Vom letzten
    /// Punkt aus reicht der naechste Abschnitt so weit, wie die gerade Linie dorthin begehbar bleibt und kein Feld gefaehrlicher ist als die
    /// Wegzellen dazwischen (Feuer, Brand, Nahkaempfer) - hoechstens wegpunkt_abstand Felder. Gilt fuer jedes Raster
    pub fn wegpunkte(&mut self, zellen: &[(i32, i32)]) -> Vec<(i32, i32)> {
        let n = zellen.len();
        let mut aus = Vec::new();
        if n < 3 {
            return aus;
        }
        let gefahr: Vec<f64> = zellen.iter().map(|&c| self.kosten_neu(&[], c).max(0.0)).collect();
        let mut von = 0;
        while von + 1 < n {
            let mut weit = von + 1;
            let mut k = von + 2;
            while k < n && (k - von) as i32 * self.w.zelle <= self.w.wegpunkt_abstand {
                // ohne die Zelle, aus der die Einheit gerade herausgeht (Test brand_ist_feuer_je_feld_kern65: die Startzelle brannte am Rand,
                // damit galt die Linie quer durch den Brand als nicht gefaehrlicher)
                let grenze = gefahr[von + 1..=k].iter().cloned().fold(0.0, f64::max) + EPS;
                if self.gerade_frei(self.mitte(zellen[von]), self.mitte(zellen[k]), grenze, k + 1 == n) {
                    weit = k;
                }
                k += 1;
            }
            if weit + 1 >= n {
                break; // der Rest geht gerade bis ins Ziel
            }
            aus.push(self.ziel_feld(zellen[weit]));
            von = weit;
        }
        aus
    }

    /// Kern 140: ist die gerade Linie a -> b Feld fuer Feld betretbar und hoechstens so gefaehrlich wie grenze? ins_ziel: das letzte Feld
    /// ist das Ziel selbst (Gebaeude, Einheit) und muss nicht betretbar sein
    fn gerade_frei(&mut self, a: (i32, i32), b: (i32, i32), grenze: f64, ins_ziel: bool) -> bool {
        let schritte = (b.0 - a.0).abs().max((b.1 - a.1).abs());
        for i in 1..=schritte {
            let p = (a.0 + ((b.0 - a.0) * i + schritte / 2 * (b.0 - a.0).signum()) / schritte, a.1 + ((b.1 - a.1) * i + schritte / 2 * (b.1 - a.1).signum()) / schritte);
            if i == schritte && ins_ziel {
                break;
            }
            if !self.feld_betretbar(p.0, p.1) {
                return false;
            }
            if self.feuer_an(&[], p, None) + self.brand_an(p) + self.nah_an(&[], p) > grenze {
                return false;
            }
        }
        true
    }
}

/// Kern 103: Quadrat des Abstands von q zum naechsten Feld der Zelle c (Zellen sind z x z Felder, Zelle c beginnt bei c * z)
pub(crate) fn zelle_abstand2(z: i32, c: (i32, i32), q: (i32, i32)) -> f64 {
    let ab = |a: i32, q: i32| (a - q).max(q - (a + z - 1)).max(0);
    let (dx, dy) = (ab(c.0 * z, q.0), ab(c.1 * z, q.1));
    (dx * dx + dy * dy) as f64
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Phase {
    Sammeln,
    Angriff,
}

/// Kern 121 (Lauf 120, Takt 3678: Truppe 99 mit Sklave 278 - Plan "Schaden 13797, Rest-Leben 1203", also 92 % des Lebens; er verlor im Kampf
/// gegen einen Apfelbauern im Brand ~8000 Leben, ohne dass der Halt anschlug, weil der Plan es so vorhersagte): ein Plan ist nur ohne Verlust,
/// wenn alle Koepfe auch mit dem Spielraum des Halts (halt_spiel, Kern 108: so viel mehr Schaden laesst der Halt zu) ueberleben - sonst
/// stirbt eine Einheit, bevor der Halt anschlaegt
pub fn traegt_spielraum(p: &Plan, n: i32, leben: f64, einzel: f64, spiel: f64) -> bool {
    let schaden: f64 = p.schritte.iter().map(|s| s.schaden).sum();
    let rest = leben - schaden * (1.0 + spiel.max(0.0));
    rest > 0.0 && (rest / einzel.max(1.0)).ceil() as i32 >= n
}

/// Die Gruppe ueber die Takte
/// Kern 146: wie weit um einen Punkt nach einem sicheren Feld gesucht wird - 2 x sammel_abstand, mindestens 30 Felder (Kern 80). Stand
/// vorher an vier Stellen
pub(crate) fn such_weite(sammel_abstand: f64) -> i32 {
    ((2.0 * sammel_abstand) as i32).max(30)
}

pub struct Gruppe {
    pub werte: Werte,
    pub typ: i32,
    pub spieler: i32,
    pub auftraggeber: i32,
    pub haupt: i32,
    /// Kern 56: nach dem Fall des Hauptziels der Schuetze, den die Gruppe jagt (0 = keiner)
    pub jagd: i32,
    /// Kern 162: ab diesem Takt prueft die Gruppe wieder, ob sie einen feindlichen Lord toeten kann
    lord_pruef_ab: i32,
    /// Kern 172 P4: (Ziel-Schluessel, Sammelpunkt) - einmal je Ziel gewaehlt, bleibt bei jedem neuen Plan
    sammel_merk: Option<(i32, (i32, i32))>,
    /// Kern 172 P4: der Sammelpunkt dieses Ziels wurde wegen Gefahr schon einmal verlegt
    sammel_verlegt: bool,
    /// Kern 60: Rueckzugsort (Sammelpunkt beim Losgehen, dort war kein Feuer) und bis wann die Gruppe dort ruht, bevor sie neu sucht
    heim: Option<(i32, i32)>,
    ruhe_bis: i32,
    pub plan: Option<Plan>,
    signatur: Vec<i64>,
    /// Orte der Schuetzen beim letzten Plan
    plan_orte: HashMap<i32, (i32, i32)>,
    /// zuletzt gesehene Schuetzen und ihr Takt - fehlt einer nur kurz in der Einheitenliste, bleibt er (Probe 43: 17/18 im Wechsel)
    gesehen: HashMap<i32, (Schuetze, i32)>,
    /// Sammelpunkt fuer diese Folge - fest, bis sich die Folge aendert (Probe 43: er wanderte mit jedem neuen Plan, keiner kam an)
    sammel_fest: Option<(i32, i32)>,
    /// zuletzt gesehene Mitglieder und ihr Takt (Probe 51: 6/7 im Wechsel)
    mitglieder_gesehen: HashMap<i32, ((i32, (i32, i32), f64), i32)>,
    /// kleinster Abstand der Gruppenmitte zum Ziel im Angriff (Probe 50: die Gruppe lief 90 Felder zurueck, niemand merkte es)
    naechst: Option<(Ziel, i32, bool)>,
    /// Kern 75: Takt, an dem die Welle dem Ziel zuletzt naeher kam, und die Zellen, an denen sie nicht weiterkam
    naeher_t: i32,
    /// Kern 78: Ort der Wellenmitte beim letzten Fortschritt - festhaengend ist nur, wer sich seitdem kaum bewegt hat (ein Umweg ist kein Festhaengen)
    naeher_ort: (i32, i32),
    pub sperre: HashSet<(i32, i32)>,
    pub phase: Phase,
    /// je Mitglied die zuletzt gegebene Kette und ihr Takt
    gegeben: HashMap<i32, (Vec<Auftrag>, i32)>,
    /// Kern 67 (Daniel 18.11. 19:52 "mit perfektem sammeln auf einen pnkt", 20:16 "Erst Sammeln bauen"): die Welle - wer beim Losgehen am
    /// Sammelpunkt stand. Nur sie plant und greift an; wer spaeter dazukommt, wartet am Sammelpunkt auf die naechste Welle
    welle: Option<HashSet<i32>>,
    /// Kern 69: je Mitglied sein kleinster Abstand zum Sammelpunkt und der Takt, an dem er kleiner wurde - wer neu_nach Takte nicht
    /// naeher kommt, laeuft nicht mehr zum Punkt (angekommen in der Menge oder festhaengend). Gilt fuer sammel_fuer
    naeher: HashMap<i32, (i32, i32)>,
    sammel_fuer: Option<(i32, i32)>,
    /// Kern 69: wer Mitglied war, als der Sammelpunkt fest wurde - nur auf sie wartet die Welle; wer spaeter dazukommt, blockiert nicht
    /// (Lauf Kriegsfuerst Kern 68: staendig neue Assassinen, 378/379 im Wechsel, die Gruppe ging nie los)
    kandidaten: HashSet<i32>,
    /// Kern 68: alle lebenden Mitglieder der Welle stehen an ihrem Ziel (fuer die Art, die auf diese folgt)
    pub am_ziel: bool,
    /// Kern 68: Zahl der Mitglieder im letzten Takt (0 = keine - dann wartet keine folgende Art auf diese Gruppe)
    pub mitglieder_zahl: usize,
    /// Kern 68: darf losgehen - setzt lib.rs je Takt aus der Gruppe der Art folgt_auf (ohne folgt_auf immer)
    pub vorgaenger_frei: bool,
    /// Kern 68: die Zeile "wartet auf Art ..." steht einmal je Wartezeit im Protokoll
    wartet_gemeldet: bool,
    /// Kern 73: beim Losgehen Leben der Welle und vorhergesagtes Rest-Leben - stirbt die Welle ganz, lernt die Gruppe daraus ihre Eichung
    pub welle_start: Option<(f64, f64)>,
    /// Kern 77 (Daniel 18.11. 21:30, vier Laeufe Rotkaeppchen: 7 Speertraeger allein schaffen den Kornspeicher nicht): bereit = alle am Punkt
    /// und ein ueberlebbarer Plan; kann_angreifen = es gibt einen ueberlebbaren Plan. lib.rs startet die Gruppen gemeinsam
    pub bereit: bool,
    pub kann_angreifen: bool,
    /// Kern 82: die Eichung wurde in diesem Takt gelernt - lib.rs schreibt sie fuer die naechste Partie weg; basis = die Eichung aus der
    /// Werte-Datei beim Anlegen (gelernt gilt nur, solange die Basis gleich ist)
    pub gelernt: bool,
    pub basis: (f64, f64),
    /// Kern 85: Gegenprobe zum Fehlerfang je Gruppe - takt loest absichtlich einen Fehler aus
    pub testfehler: bool,
    /// Kern 86 (Daniel 18.11. 22:32 "SamurAI sollte sich halt anschauen was ist am wenigsten beschuetzt und was kann ich nehmen ... es sollte
    /// nur so viel drauf wie es braucht. Wenn eine apfelfarm auch mit nur einem speertraeger fallen kann reicht der auch komplett", 22:34
    /// "die einheiten stehen halt doch manchmal rum vor allem auch nachdem sie einige gebaeude zerstoert haben"): eine Truppe hat feste
    /// Mitglieder (nur) und genau ein Ziel; faellt es oder ist es nicht mehr zu schaffen, ist sie erledigt und ihre Mitglieder sind wieder
    /// frei. Die Hauptgruppe der Art fuehrt alle anderen (ohne = Mitglieder der Truppen) und buendelt fuer das, was keine Truppe schafft
    pub nur: Option<HashSet<i32>>,
    pub ohne: HashSet<i32>,
    pub truppe: bool,
    pub erledigt: bool,
    /// Kern 97: die Truppe gab auf (ihr Plan sagte Tote) - der Verteiler soll ihr Ziel nicht gleich wieder vergeben
    pub aufgegeben: bool,
    /// Kern 120: eine Abwehr-Truppe - ihr Ziel ist die Bedrohung jagd; fertig, wenn sie tot ist oder keine Bedrohung mehr
    pub abwehr: bool,
    /// Kern 92 (Daniel 18.11. 23:11 "eigentlich solltest du jedesmal wenn eine einheit unnoetig schaden aber auf jedenfall wenn sie getoetet
    /// wird das spiel stoppen und erklaeren und fixen"): Leben je Mitglied im letzten Takt und wer schon gemeldet ist (je Plan einmal)
    leben_vorher: HashMap<i32, f64>,
    /// Kern 102: seit wann ein Mitglied im Brand des angezuendeten Ziels steht
    brand_seit: HashMap<i32, i32>,
    /// Kern 104: Leben, das die Gruppe seit dem laufenden Plan verloren hat
    verlust_plan: f64,
    /// Kern 124: ohne Plan der Schaden, den die gegebenen Wege (Rueckzug, Stand der Fernkaempfer) erwarten lassen
    erwartet_wege: f64,
    /// Kern 109: fuer welche Anwesenden zuletzt geprueft wurde, ob ihr Plan allein ohne Tote aufgeht (Nummern, Ergebnis, Rest-Leben)
    da_geprueft: Option<(Vec<i32>, bool, f64)>,
    /// Kern 110 (Fehler-Auge Lauf 109: Speertraeger 217 stand 2194 Takte am Wegpunkt (274, 218) - 44-mal "kommt nicht naeher - neuer Weg",
    /// jedes Mal "Ergebnis 0" = doppelt: er war im Spiel noch im Zustand "laeuft", das Buch hielt denselben Laufbefehl fuer erteilt): wer
    /// festhaengt und einen neuen Weg bekommt, bekommt ihn erzwungen
    neu_erzwingen: HashSet<i32>,
    schaden_gemeldet: HashSet<i32>,
    /// Kern 117: je Fernkaempfer sein Ziel (Einheit), sein Stand und der Takt der Wahl
    fern_auftrag: HashMap<i32, (i32, (i32, i32), i32)>,
    /// Kern 93: Mitglieder, die seit dem Anlegen Leben verloren haben (fehlt so eines laenger als weg_nach, ist es tot), und der Grund
    /// fuer einen Halt in diesem Takt (lib.rs setzt die Pause des Spiels)
    beschaedigt: HashSet<i32>,
    pub halt_grund: Option<String>,
    /// Kern 140 (Waechter 1, Daniel 22.11.2026 21:24 "erste Ablehnung = sofort Halt"): Bild der Einheit, als sie ihren Befehl bekam -
    /// (x, y, Laufziel x, y, Zustand). Sieht sie beim Nachsehen genauso aus und folgt der Kette nicht, hat das Spiel den Befehl verworfen
    pub bild: HashMap<i32, (i32, i32, i32, i32, i32)>,
    /// Kern 140, Waechter 3: die letzten Laufziele je Einheit (erstes Laufziel jeder neuen Kette) und wie oft sie auf das vorletzte
    /// zurueckgesprungen ist (A, B, A). Die Grenze 2 ist eine eigene Wahl (Daniel 21:24 vorgelegt), nicht gemessen
    pub laufziele: HashMap<i32, (Vec<(i32, i32)>, u32)>,
    /// Kern 156 (Messlauf 146 Takt 2425-2455: Speertraeger 213 bekam abwechselnd (288, 264) und (286, 278), die Befehlszeile nannte keine
    /// Quelle; Daniel 23.11.2026 22:01 "Ja, bauen und messen"): je Einheit und Laufziel die Stelle im Kern, die es zuletzt gab
    pub laufziel_quelle: HashMap<(i32, (i32, i32)), &'static str>,
    /// Kern 157: Nummer des Plans - zaehlt bei jedem "Plan neu" hoch
    pub plan_gen: u32,
    /// Kern 157 (Messlauf 147 Takt 2768-2807: kein neuer Plan, trotzdem drei neue Befehle an Speertraeger 214, erster Wegpunkt abwechselnd
    /// (173, 314) / (174, 315); die Kette wurde jeden Takt neu gebaut und ihre Wegpunkte hingen an Feuer und Nahkaempfern dieses Takts;
    /// Daniel 23.11.2026 22:09 "Ja, bauen und messen"): die Wegpunkte des Plans (Plan-Nummer, Zellen, Wegpunkte) - ein Plan, ein Weg
    pub kette_cache: Option<(u32, Vec<(i32, i32)>, Vec<(i32, i32)>)>,
    /// Kern 144: welche Stelle den naechsten Plan erzwungen hat (Signatur geloescht) - steht in der Grund-Zeile
    pub erzwungen: &'static str,
    /// Kern 144: kuerzester Restweg entlang der Wegpunkte je Mitglied (neben der Luftlinie in naeher)
    pub naeher_weg: HashMap<i32, i32>,
    /// Kern 145: Ort je Mitglied im letzten Takt des Sammelns (Bewegung = Fortschritt)
    pub ort_zuletzt: HashMap<i32, ((i32, i32), (i16, i16))>,
    /// Kern 147: kleinster Abstand der Welle zum Ziel in Achtelfeldern (Fortschritt am Hang, wo ein Feld ueber neu_nach Takte dauert)
    pub naeher_fein: i32,
    /// Kern 149/151/152: je feindlichem Arbeiter mit Wegplan sein Laufziel beim letzten Plan
    pub plan_wege: HashMap<i32, (i32, i32)>,
    /// Kern 151: Takt und Grund der letzten Plaene (Waechter PLAN FLATTERT)
    pub plan_zeiten: Vec<(i32, String)>,
    /// Kern 153: die Nahkaempfer in der Naehe beim letzten Plan (Nummer -> Art, Ort) - fuer die Zeile "Menge Nahkaempfer"
    pub plan_nah: HashMap<i32, (i32, (i32, i32))>,
    /// Kern 150: je feindlicher Figur ohne Waffe das Feld, auf dem sie steht, und seit welchem Takt
    pub figur_seit: HashMap<i32, ((i32, i32), i32)>,
    /// Kern 146: fuer diesen Sammelpunkt in Gefahr gab es keinen sicheren Punkt in der Suchweite - gemeldet, nicht jeden Takt neu gesucht
    pub gefahr_gemeldet: Option<(i32, i32)>,
    /// Kern 146: wer am Sammelpunkt steht, aber in Gefahr - mit dem Takt, in dem er zuletzt so stand (neu in Gefahr = Lauf auf den Punkt)
    pub gefahr_am_punkt: HashMap<i32, i32>,
}

/// Befehle eines Takts: (Einheit, Kette) - die erste ist ein Auftrag, die weiteren werden angehaengt
pub type Befehle = Vec<(i32, Vec<Auftrag>, bool)>;

/// Folgt die Einheit dieser Kette? Ihr Laufziel liegt hoechstens r Felder neben einem Wegpunkt der Kette, oder sie greift das Ziel am
/// Ende an. Probe 45: der Sammelbefehl kam bei Takt 600, der Raid fuehrte sie bis Takt 753 weiter - keiner lief je zum Sammelpunkt.
/// ziel: Ort und Halbmesser des Ziels am Ende - Probe 47: beim Gebaeudeangriff traegt das Spiel kein Zielgebaeude ein (0), das Laufziel
/// zeigt aufs Gebaeude (223, 304); die Pruefung hielt das fuer "folgt nicht" und schickte alle an den Anfang der Kette zurueck, ins Feuer.
pub fn folgt(e: &crate::welt::Einheit, kette: &[Auftrag], r: i32, ziel: Option<((i32, i32), i32)>, weg: &[(i32, i32)]) -> bool {
    let lauf = (e.laufx as i32, e.laufy as i32);
    // Probe 52: Laufziel (190,270) auf dem geplanten Weg nach (198,278) - das ist folgen, kein Abweichen
    if weg.iter().any(|p| (lauf.0 - p.0).abs().max((lauf.1 - p.1).abs()) <= r) {
        return true;
    }
    if let Some((o, halb)) = ziel {
        if (lauf.0 - o.0).abs().max((lauf.1 - o.1).abs()) <= r + halb {
            return true;
        }
    }
    kette.iter().any(|a| match a.art {
        LAUF => (lauf.0 - a.a).abs().max((lauf.1 - a.b).abs()) <= r,
        ANGRIFF_EINHEIT => e.zieleinheit as i32 == a.a,
        ANGRIFF_GEBAEUDE => e.zielgebaeude as i32 == a.a,
        _ => false,
    })
}

/// Kern 144: Restweg der Einheit entlang ihrer Kette bis zum Punkt ziel - vom Ort zum naechsten Wegpunkt, den sie noch nicht hinter sich
/// hat (ab_hier), dann von Wegpunkt zu Wegpunkt (Schachdistanz). Ohne Laufpunkte die Schachdistanz zum Ziel
pub fn restweg(kette: &[Auftrag], ort: (i32, i32), r: i32, ziel: (i32, i32)) -> i32 {
    let d = |a: (i32, i32), b: (i32, i32)| (a.0 - b.0).abs().max((a.1 - b.1).abs());
    let rest: Vec<(i32, i32)> = ab_hier(kette, ort, r, Some(ziel)).iter().filter(|a| a.art == LAUF).map(|a| (a.a, a.b)).collect();
    if rest.is_empty() {
        return d(ort, ziel);
    }
    d(ort, rest[0]) + rest.windows(2).map(|p| d(p[0], p[1])).sum::<i32>()
}

/// Kern 142: welche Teile der Plan-Signatur sich geaendert haben (Teile durch die Marken -1 .. -6 getrennt, in dieser Reihenfolge)
pub fn sig_grund(alt: &[i64], neu: &[i64]) -> Vec<&'static str> {
    if alt.is_empty() {
        return vec!["erzwungen (Signatur geloescht)"];
    }
    const NAMEN: [&str; 7] = ["Ziel oder Mitglieder", "Schuetzen", "Nahkaempfer in der Naehe", "eigene Hilfe am Stand", "Sichtgrenze", "Beschuss", "Brand"];
    let teile = |s: &[i64]| -> Vec<Vec<i64>> {
        let mut aus = vec![Vec::new()];
        let mut marke = -1i64;
        for (i, &x) in s.iter().enumerate() {
            // die erste Zahl ist das Ziel (bei einer Jagd negativ) - keine Marke
            if i > 0 && x < 0 && x >= -6 && x <= marke {
                while marke > x {
                    aus.push(Vec::new());
                    marke -= 1;
                }
                aus.push(Vec::new());
                marke = x - 1;
            } else {
                aus.last_mut().unwrap().push(x);
            }
        }
        while aus.len() < 7 {
            aus.push(Vec::new());
        }
        aus
    };
    let (a, n) = (teile(alt), teile(neu));
    (0..7).filter(|&i| a[i] != n[i]).map(|i| NAMEN[i]).collect()
}

/// Die Kette ab dem ersten Wegpunkt, den die Einheit noch nicht hinter sich hat: ein Wegpunkt ist hinter ihr, wenn sie ihm bis auf r nahe
/// ist oder dem naechsten Punkt (Wegpunkt oder Ziel) mindestens so nahe wie der Wegpunkt selbst. Der Angriff am Ende bleibt.
/// Kern 157: die Wegpunkte zu den Zellen eines Plans - beim ersten Aufruf je Plan gebaut (bauen), danach aus dem Speicher, solange Plan-Nummer
/// und Zellen gleich sind
#[allow(clippy::type_complexity)]
pub fn wegpunkte_je_plan(speicher: &mut Option<(u32, Vec<(i32, i32)>, Vec<(i32, i32)>)>, plan: u32, zellen: &[(i32, i32)],
                         bauen: impl FnOnce(&[(i32, i32)]) -> Vec<(i32, i32)>) -> Vec<(i32, i32)> {
    if let Some((p, z, w)) = speicher.as_ref() {
        if *p == plan && z.as_slice() == zellen {
            return w.clone();
        }
    }
    let w = bauen(zellen);
    *speicher = Some((plan, zellen.to_vec(), w.clone()));
    w
}

pub fn ab_hier(kette: &[Auftrag], ort: (i32, i32), r: i32, ziel: Option<(i32, i32)>) -> Vec<Auftrag> {
    let d = |a: (i32, i32), b: (i32, i32)| (a.0 - b.0).abs().max((a.1 - b.1).abs());
    // Probe 50 / Test: bei dichten Wegpunkten ((114,98), (118,98), ...) griff "naechster naeher als der Wegpunkt" nicht - darum ab dem
    // Wegpunkt, der der Einheit am naechsten liegt; auch ihn ueberspringen, wenn sie dort ist oder dem Punkt danach schon naeher ist
    let lauf: Vec<usize> = (0..kette.len()).filter(|&i| kette[i].art == LAUF).collect();
    let Some(&i) = lauf.iter().min_by_key(|&&i| (d(ort, (kette[i].a, kette[i].b)), i)) else { return kette.to_vec() };
    let wp = (kette[i].a, kette[i].b);
    let naechster = kette.get(i + 1).filter(|a| a.art == LAUF).map(|a| (a.a, a.b)).or(ziel);
    // Kern 139 (Lauf 132 Takt 4829: Speertraeger 218 stand am Sammelpunkt (218, 233), 2 Felder vom geplanten Stand - der Laufbefehl dorthin
    // fiel weg, er bekam nur "greif an", das Spiel stellte ihn an die naechste Kante neben Arbeiter 277): der letzte Wegpunkt vor dem Angriff
    // ist der Stand, den der Plan gewaehlt hat (Kern 57) - er faellt nur weg, wenn die Einheit genau auf ihm steht
    let stand = kette.get(i + 1).is_some_and(|a| a.art != LAUF);
    let vorbei = if stand { d(ort, wp) == 0 } else { d(ort, wp) <= r || naechster.is_some_and(|n| d(ort, n) <= d(wp, n)) };
    kette[if vorbei { i + 1 } else { i }..].to_vec()
}

impl Gruppe {
    pub fn neu(werte: Werte, haupt: i32, typ: i32, spieler: i32, auftraggeber: i32) -> Self {
        let basis = (werte.eichung, werte.eichung_steht);
        Gruppe { basis, werte, typ, spieler, auftraggeber, haupt, plan: None, signatur: Vec::new(), plan_orte: HashMap::new(), gesehen: HashMap::new(), sammel_fest: None, mitglieder_gesehen: HashMap::new(), naechst: None, phase: Phase::Sammeln,
                 gegeben: HashMap::new(), jagd: 0, lord_pruef_ab: 0, sammel_merk: None, sammel_verlegt: false, heim: None, ruhe_bis: -1, welle: None, naeher: HashMap::new(), sammel_fuer: None, kandidaten: HashSet::new(),
                 am_ziel: false, mitglieder_zahl: 0, vorgaenger_frei: true, wartet_gemeldet: false, welle_start: None, bereit: false, kann_angreifen: false, gelernt: false, testfehler: false, nur: None, ohne: HashSet::new(), truppe: false, erledigt: false, aufgegeben: false, abwehr: false, leben_vorher: HashMap::new(), brand_seit: HashMap::new(), verlust_plan: 0.0, erwartet_wege: 0.0, da_geprueft: None, neu_erzwingen: HashSet::new(), fern_auftrag: HashMap::new(), schaden_gemeldet: HashSet::new(), beschaedigt: HashSet::new(), halt_grund: None, bild: HashMap::new(), laufziele: HashMap::new(), laufziel_quelle: HashMap::new(), plan_gen: 0, kette_cache: None, erzwungen: "", naeher_weg: HashMap::new(), ort_zuletzt: HashMap::new(), naeher_fein: i32::MAX, plan_wege: HashMap::new(), plan_zeiten: Vec::new(), plan_nah: HashMap::new(), figur_seit: HashMap::new(), gefahr_gemeldet: None, gefahr_am_punkt: HashMap::new(), naeher_t: 0, naeher_ort: (0, 0), sperre: HashSet::new() }
    }

    /// Kern 140, Waechter 3: merkt das neue Laufziel der Einheit; springt es zurueck auf das vorletzte (A, B, A), zaehlt das und meldet es,
    /// beim zweiten Mal haelt das Spiel an
    pub fn laufziel_merken(&mut self, nr: i32, z: (i32, i32), tick: i32, quelle: &'static str) -> Option<String> {
        let vorher_quelle = |q: &HashMap<(i32, (i32, i32)), &'static str>, p: (i32, i32)| q.get(&(nr, p)).copied().unwrap_or("unbekannt");
        let (liste, zurueck) = self.laufziele.entry(nr).or_insert((Vec::new(), 0));
        if liste.last() == Some(&z) {
            self.laufziel_quelle.insert((nr, z), quelle);
            return None;
        }
        let mut zeile = None;
        if liste.len() >= 2 && liste[liste.len() - 2] == z {
            *zurueck += 1;
            let vorher = liste[liste.len() - 1];
            // Kern 156: beide Laufziele mit der Stelle, die sie gab
            let woher = format!("{:?} von \"{}\", {:?} von \"{}\"", z, quelle, vorher, vorher_quelle(&self.laufziel_quelle, vorher));
            zeile = Some(format!("gruppe tick {}: Einheit {} - Laufziel springt zurueck auf {:?} (vorher {:?}), zum {}. Mal - {}", tick, nr, z, vorher, zurueck, woher));
            if *zurueck >= 2 && self.werte.halt && self.halt_grund.is_none() {
                self.halt_grund = Some(format!("ZIEL SPRINGT Einheit {}: {:?} <-> {:?} - {}", nr, z, vorher, woher));
            }
        }
        self.laufziel_quelle.insert((nr, z), quelle);
        liste.push(z);
        if liste.len() > 4 {
            liste.remove(0);
        }
        zeile
    }

    pub fn lage_aus(welt: &Welt, w: &Werte, spieler: i32) -> Lage {
        let schuetzen: Vec<Schuetze> = welt
            .einheiten
            .iter()
            .filter(|e| e.besitzer as i32 != spieler && e.besitzer > 0 && e.leben > 0 && e.zustand != 0 && w.schuetze.contains_key(&(e.typ as i32)))
            .map(|e| Schuetze { nr: e.nr, typ: e.typ as i32, ort: (e.x, e.y), leben: e.leben as f64, erreichbar: true })
            .collect();
        // Kern 65 (Daniel 15.11.2026 23:31 "es brennt und sie verbrennen auch ... bitte sofort ein neues Gebaeude auswaehlen"): ein
        // brennendes Gebaeude faellt - es ist kein Ziel mehr (wie zielvergabe.brennt); als Hindernis zaehlt es weiter (Karte)
        let haeuser = welt
            .gebaeude
            .iter()
            .filter(|g| g.typ > 0 && g.feuer <= 0)
            .map(|g| (g.nr, Haus { typ: g.typ as i32, ort: (g.x as i32, g.y as i32), leben: g.leben as f64 }))
            .collect();
        // Kern 61: der Lord steht als Ziel in der Liste der Schuetzen - er schiesst nicht (keine schuetze-Zeile), quellen_von uebergeht ihn
        let mut schuetzen: Vec<Schuetze> = schuetzen;
        if w.lord != 0 {
            schuetzen.extend(
                welt.einheiten
                    .iter()
                    .filter(|e| e.besitzer as i32 != spieler && e.besitzer > 0 && e.leben > 0 && e.typ as i32 == w.lord)
                    .map(|e| Schuetze { nr: e.nr, typ: e.typ as i32, ort: (e.x, e.y), leben: e.leben as f64, erreichbar: true }),
            );
        }
        let feind = |b: i32| b != spieler && b > 0;
        let lord_wert = welt
            .gebaeude
            .iter()
            .filter(|g| feind(g.besitzer as i32) && g.leben > 0 && g.typ > 0)
            .map(|g| w.wert_gebaeude.get(&(g.typ as i32)).copied().unwrap_or(0.0))
            .sum::<f64>()
            + welt
                .einheiten
                .iter()
                .filter(|e| feind(e.besitzer as i32) && e.leben > 0 && e.typ as i32 != w.lord)
                .map(|e| w.gold.get(&(e.typ as i32)).copied().unwrap_or(0.0))
                .sum::<f64>();
        let mut brand = HashSet::new();
        for g in welt.gebaeude.iter().filter(|g| g.typ > 0 && g.feuer > 0) {
            let b = w.groesse.get(&(g.typ as i32)).copied().unwrap_or(1).max(1);
            let r = crate::feuer::FEUER_R;
            for x in g.x as i32 - r..g.x as i32 + b + r {
                for y in g.y as i32 - r..g.y as i32 + b + r {
                    brand.insert((x, y));
                }
            }
        }
        let r = crate::feuer::BODEN_R;
        for &(bx, by) in &welt.boden {
            for x in bx - r..=bx + r {
                for y in by - r..=by + r {
                    brand.insert((x, y));
                }
            }
        }
        let melder = if w.sicht > 0.0 {
            welt.einheiten
                .iter()
                .filter(|e| feind(e.besitzer as i32) && e.leben > 0 && e.zustand != 0 && w.waehlbar.contains(&(e.typ as i32)))
                .map(|e| (e.x, e.y))
                .collect()
        } else {
            Vec::new()
        };
        let feinde = if w.sammel_abstand > 0.0 {
            welt.einheiten
                .iter()
                .filter(|e| e.leben > 0 && e.zustand != 0 && (feind(e.besitzer as i32) || w.wild.contains(&(e.typ as i32))))
                .filter(|e| w.bewaffnet.is_empty() || w.bewaffnet.contains(&(e.typ as i32)) || w.wild.contains(&(e.typ as i32)))
                .map(|e| (e.x, e.y))
                .collect()
        } else {
            Vec::new()
        };
        let figuren: Vec<(i32, (i32, i32))> = if w.figur_abstand > 0.0 {
            welt.einheiten
                .iter()
                .filter(|e| feind(e.besitzer as i32) && e.leben > 0 && e.zustand != 0 && !w.bewaffnet.contains(&(e.typ as i32)))
                .map(|e| (e.nr, (e.x, e.y)))
                .collect()
        } else {
            Vec::new()
        };
        // Kern 83: feindliche Nahkaempfer - laufen auf die Gruppe zu, wenn sie nah_reichweite nah kommt
        let wege: HashMap<i32, Vec<(i32, i32)>> = welt
            .wege
            .iter()
            .filter(|(nr, _)| welt.einheiten.iter().any(|e| e.nr == *nr && feind(e.besitzer as i32) && w.nah_r.contains_key(&(e.typ as i32))))
            .map(|(nr, f)| (*nr, f.clone()))
            .collect();
        let nah = welt
            .einheiten
            .iter()
            .filter(|e| feind(e.besitzer as i32) && e.leben > 0 && e.zustand != 0 && w.nahkampf.contains_key(&(e.typ as i32)))
            .map(|e| Schuetze { nr: e.nr, typ: e.typ as i32, ort: (e.x, e.y), leben: e.leben as f64, erreichbar: true })
            .collect();
        // Kern 95 (Lauf Rotkaeppchen Kern 94, Takt 2647-3163: Speertraeger 219 griff Holzfaellerhuette 66 an, Holzfaeller 223 (Arbeitsplatz 66,
        // 10000 Leben) ging auf ihn los - 219 verlor 8000 Leben): wer wo arbeitet
        let platz = welt
            .einheiten
            .iter()
            .filter(|e| feind(e.besitzer as i32) && e.leben > 0 && e.arbeitsplatz > 0 && w.nahkampf.contains_key(&(e.typ as i32)))
            .map(|e| (e.nr, e.arbeitsplatz as i32))
            .collect();
        let zuender = welt
            .einheiten
            .iter()
            .filter(|e| e.besitzer as i32 == spieler && e.leben > 0 && w.zuender.contains(&(e.typ as i32)))
            .map(|e| e.nr)
            .collect();
        let eigene = welt
            .einheiten
            .iter()
            .filter(|e| e.besitzer as i32 == spieler && e.leben > 0 && w.gold.contains_key(&(e.typ as i32)))
            .map(|e| (e.nr, (e.x, e.y)))
            .collect();
        // Kern 120: Bedrohungen - Ort bis verteidigen_r oder Laufziel bis verteidigen_ziel_r an einem eigenen Gebaeude mit Wert; nur
        // bewaffnete Kaempfer, die die Gruppe kennt (Schuetzen, Nahkaempfer) - die kann sie planen
        let mut bedrohung: HashMap<i32, f64> = HashMap::new();
        if w.verteidigen_r > 0.0 {
            let eigene_geb: Vec<((i32, i32, i32, i32), f64)> = welt
                .gebaeude
                .iter()
                .filter(|g| g.besitzer as i32 == spieler && g.leben > 0 && g.typ > 0)
                .filter_map(|g| {
                    let wert = w.wert_gebaeude.get(&(g.typ as i32)).copied().unwrap_or(0.0);
                    let b = w.groesse.get(&(g.typ as i32)).copied().unwrap_or(1).max(1);
                    (wert > 0.0).then_some(((g.x as i32, g.y as i32, g.x as i32 + b - 1, g.y as i32 + b - 1), wert))
                })
                .collect();
            let abst = |p: (i32, i32), r: &(i32, i32, i32, i32)| (r.0 - p.0).max(p.0 - r.2).max(0).max((r.1 - p.1).max(p.1 - r.3).max(0)) as f64;
            for e in welt.einheiten.iter().filter(|e| {
                let t = e.typ as i32;
                feind(e.besitzer as i32) && e.leben > 0 && e.zustand != 0 && (w.schuetze.contains_key(&t) || w.nahkampf.contains_key(&t))
                    && (w.bewaffnet.is_empty() || w.bewaffnet.contains(&t))
            }) {
                let (ort, lauf) = ((e.x, e.y), (e.laufx as i32, e.laufy as i32));
                let wert = eigene_geb
                    .iter()
                    .filter(|(r, _)| {
                        abst(ort, r) <= w.verteidigen_r
                            || (lauf.0 > 0 && abst(lauf, r) <= w.verteidigen_ziel_r)
                            // Kern 164: Anmarsch - Versuch 5 Takt 59617: 220 Truppen von Rotkaeppchen, Mitte 52 Felder vor der Eisenmine
                            // (259,189), Laufziel 31 Felder davor - fuer Kern 120 unsichtbar, bis sie ankamen
                            || (w.anmarsch_r > 0.0 && lauf.0 > 0 && abst(lauf, r) <= w.anmarsch_r && abst(lauf, r) < abst(ort, r))
                    })
                    .map(|(_, v)| *v)
                    .fold(0.0, f64::max);
                if wert > 0.0 {
                    bedrohung.insert(e.nr, wert);
                }
            }
        }
        // Kern 168: ein Feind an unserem Lord ist Bedrohung, ueberall auf der Karte, mit dem hoechsten Wert
        for nr in lord_feinde(welt, w, spieler) {
            bedrohung.insert(nr, LORD_SCHUTZ_WERT);
        }
        // Kern 127: wer zielt auf eine unserer Einheiten - jeden Takt neu (sichtbar: der Schuetze dreht sich zum Ziel und schiesst)
        let unsere: HashSet<i32> = welt.einheiten.iter().filter(|e| e.besitzer as i32 == spieler && e.leben > 0).map(|e| e.nr).collect();
        let beschiesst = welt
            .einheiten
            .iter()
            .filter(|e| feind(e.besitzer as i32) && e.leben > 0 && w.schuetze.contains_key(&(e.typ as i32)) && unsere.contains(&(e.zieleinheit as i32)))
            .map(|e| e.nr)
            .collect();
        let wegziel: HashMap<i32, (i32, i32)> =
            welt.einheiten.iter().filter(|e| wege.get(&e.nr).is_some_and(|f| !f.is_empty())).map(|e| (e.nr, (e.laufx as i32, e.laufy as i32))).collect();
        Lage { schuetzen, haeuser, lord_wert, brand, melder, feinde, sperre: HashSet::new(), nah, platz, zuender, eigene, bedrohung, beschiesst, wege, figuren, wegziel }
    }

    /// Kern 73: die ganze Welle ist tot - verloren hat sie ihr ganzes Leben l0, vorhergesagt war l0 - rest; das Feuer der Gruppe wird ab jetzt
    /// um dieses Verhaeltnis hoeher gerechnet (gemessen im Lauf, je Art)
    /// Kern 80 (Lauf Rotkaeppchen Kern 79, Daniel 21:49 "du laesst die sklaven einfach verbrennen"): der Sammelpunkt vom Losgehen (heim) lag
    /// neben dem Ziel; die Sklaven zuendeten es an, die Wartenden liefen zum heim und verbrannten. Brennt es dort oder ist dort Gefahr, wird
    /// heim das naechste sichere Feld (bis 2 x sammel_abstand, mindestens 30 Felder)
    fn heim_neu<K: Karte>(heim: Option<(i32, i32)>, r: &mut Rechner<K>, sammel_abstand: f64, rand: i32, tick: i32, log: &mut Vec<String>)
                          -> Option<(i32, i32)> {
        let h = heim?;
        if !r.sammel_gefahr(&[], h) {
            return None;
        }
        // Kern 81 (Lauf Rotkaeppchen Kern 80: Bogenschuetzen patrouillierten bei 45 Feldern um den Rueckzugsort der Assassinen, Gefahrenweite 44 -
        // heim rueckte 63-mal um je ein Feld, jedes Mal neue Laufbefehle): der neue Punkt liegt rand Felder hinter der Grenze, nicht auf der Kante
        // Kern 146: dieselbe Suche wie beim Sammelpunkt (sicherer_punkt_wo) - vorher "weiter in dieselbe Richtung, wenn auch dort sicher"
        let neu = r.sicherer_punkt_wo(h, such_weite(sammel_abstand), rand as f64, None)?;
        if r.brand_an(h) > 0.0 || !r.sammel_gefahr(&[], neu) {
            log.push(format!("gruppe tick {}: Rueckzugsort {:?} brennt oder liegt in Gefahr - neu {:?}", tick, h, neu));
            return Some(neu);
        }
        None
    }

    /// Kern 98: sicherer Ort der Gruppe - Rueckzugsort vom Losgehen, sonst der feste Sammelpunkt, sonst der Sammelpunkt des Plans
    /// Kern 115 (Daniel 22.11.2026 16:17 "alle einheiten brauchen einen plan was sie machen"; Lauf 112 Takt 5158: Assassine 202 stand ohne
    /// Plan 256 Takte im Nahkampf und starb): hat die Gruppe kein Ziel, ist ihr Plan "sicher warten" - ein Ort ohne Gefahr (Schuetzen bis zum
    /// aeussersten Band, Nahkaempfer, Brand); wer weit weg ist oder in Gefahr steht, laeuft hin, in Gefahr erzwungen. Feldweise Funktion,
    /// weil der Rechner die Werte der Gruppe leiht
    fn sicher_warten<K: Karte>(heim: &mut Option<(i32, i32)>, gegeben: &mut HashMap<i32, (Vec<Auftrag>, i32)>, werte: &Werte, r: &mut Rechner<K>,
                               alle: &[(i32, (i32, i32), f64)], tick: i32, log: &mut Vec<String>) -> (Befehle, f64) {
        let mut befehle = Vec::new();
        let mut erwartet = 0.0; // Kern 124
        if alle.is_empty() {
            return (befehle, erwartet);
        }
        if heim.is_none() {
            let n = alle.len() as i32;
            let mitte = (alle.iter().map(|m| m.1 .0).sum::<i32>() / n, alle.iter().map(|m| m.1 .1).sum::<i32>() / n);
            let max = such_weite(werte.sammel_abstand);
            *heim = if r.sammel_gefahr(&[], mitte) || r.brand_an(mitte) > 0.0 { r.sicherer_punkt(mitte, max) } else { Some(mitte) };
            if let Some(h) = *heim {
                log.push(format!("gruppe tick {}: kein Ziel - Plan: sicher warten bei {:?}", tick, h));
            }
        }
        if let Some(n) = Self::heim_neu(*heim, r, werte.sammel_abstand, werte.sammel_r, tick, log) {
            *heim = Some(n);
        }
        let Some(h) = *heim else { return (befehle, erwartet) };
        let ziel = Auftrag { art: LAUF, a: h.0, b: h.1 };
        for m in alle {
            let gefahr = r.brand_an(m.1) > 0.0 || r.sammel_gefahr(&[], m.1);
            let weit = (m.1 .0 - h.0).abs().max((m.1 .1 - h.1).abs()) > werte.sammel_r;
            let schon = gegeben.get(&m.0).is_some_and(|(k, t)| k.last() == Some(&ziel) && (!gefahr || tick - t < werte.neu_nach));
            if (weit || gefahr) && !schon {
                let max = such_weite(werte.sammel_abstand);
                // Kern 132: ein Kopf, den ein Treffer toetet, laeuft nicht durch Feuer zum Rueckzugsort
                if let Some((kette, s)) = r.kette_fuer_verwundeten(m.1, m.2, h, max) {
                    log.push(format!("gruppe tick {}: Einheit {} mit {:.0} Leben - ein Treffer toetet sie: meidet den Weg durchs Feuer, {}", tick, m.0,
                                     m.2, if kette.is_empty() { "bleibt sicher stehen".to_string() } else { format!("geht nach {:?}", kette.last().map(|a| (a.a, a.b))) }));
                    if !kette.is_empty() {
                        erwartet += s;
                        gegeben.insert(m.0, (kette.clone(), tick));
                        befehle.push((m.0, kette, gefahr));
                    }
                    continue;
                }
                let (kette, s) = r.laufkette_schaden(m.1, h);
                erwartet += s;
                gegeben.insert(m.0, (kette.clone(), tick));
                befehle.push((m.0, kette, gefahr));
            }
        }
        (befehle, erwartet)
    }

    /// Kern 117: Stand fuer einen Fernkaempfer bei ort gegen ein Ziel bei z - sein eigener Ort, wenn er schon in Reichweite und sicher steht,
    /// sonst die naechste Zelle (Mitte), deren Mitte hoechstens reich vom Ziel liegt und ausserhalb jeder Gefahr (feld_frei_sicher: Schuetzen bis
    /// zum aeussersten Band, bewaffnete Feinde mit sammel_abstand, zurueckschlagende Arbeiter, Brand). Zellen statt Felder: ein Viertel der
    /// Pruefungen je Achse; sicher merkt sich jede gepruefte Stelle fuer den ganzen Takt
    fn fern_stand<K: Karte>(r: &mut Rechner<K>, sicher: &mut HashMap<(i32, i32), bool>, ort: (i32, i32), gefahr_hier: bool, z: (i32, i32),
                            reich: f64) -> Option<(i32, i32)> {
        let luft = |a: (i32, i32), b: (i32, i32)| (((a.0 - b.0).pow(2) + (a.1 - b.1).pow(2)) as f64).sqrt();
        // Kern 128: der Stand muss das Ziel sehen - freie Sichtlinie (Mauern, Gebaeude), sonst schiesst der Fernkaempfer nicht
        let sieht = |r: &mut Rechner<K>, q: (i32, i32)| {
            let steht = r.karte.geb(q.0, q.1);
            r.linie_frei(q, steht, z)
        };
        if !gefahr_hier && luft(ort, z) <= reich && sieht(r, ort) {
            return Some(ort);
        }
        let zelle = r.w.zelle.max(1);
        let k = (reich.ceil() as i32) / zelle + 1;
        let (cx, cy) = (z.0 / zelle, z.1 / zelle);
        let mut best: Option<((i32, i32), f64)> = None;
        for dy in -k..=k {
            for dx in -k..=k {
                let q = r.mitte((cx + dx, cy + dy));
                if !(0..400).contains(&q.0) || !(0..400).contains(&q.1) || luft(q, z) > reich {
                    continue;
                }
                let d = luft(q, ort);
                if best.is_some_and(|b| b.1 <= d) {
                    continue;
                }
                let ok = *sicher.entry(q).or_insert_with(|| r.feld_frei_sicher(q));
                if ok && sieht(r, q) {
                    best = Some((q, d));
                }
            }
        }
        best.map(|b| b.0)
    }

    /// Kern 117 (Daniel 22.11.2026 16:07 "literally jeder einheit soll eine haben und es gibt gemeinsame module und getrennt pro einheit. Oder
    /// ein gegener kommt dazu (oder ein gegener geht weg)", 16:17 "ja mach alle vier - alle einheiten brauchen einen plan was sie machen"):
    /// Fernkaempfer jeder Art, jedes Mitglied einzeln. Ziel = die feindliche Einheit mit dem hoechsten Wert je Takt Weg bis in Reichweite (Wert
    /// = Goldpreis der Art; ein Arbeiter ohne Preis zaehlt mit dem Wert seines Arbeitsplatzes; der Lord mit allem, was mit ihm faellt). Stand =
    /// fern_stand. Gewaehlt wird neu, wenn das Ziel tot ist, der Stand oder der eigene Ort gefaehrlich wird (ein Nahkaempfer kommt, ein Schuetze
    /// zieht heran - dann erzwungen) oder neu_nach Takte vergangen sind. Ohne Ziel mit sicherem Stand: sicher warten (Kern 115)
    #[allow(clippy::too_many_arguments)]
    fn fern_takt<K: Karte>(heim: &mut Option<(i32, i32)>, gegeben: &mut HashMap<i32, (Vec<Auftrag>, i32)>,
                           auftrag: &mut HashMap<i32, (i32, (i32, i32), i32)>, werte: &Werte, karte: &K, lage: &Lage, welt: &Welt, spieler: i32,
                           alle: &[(i32, (i32, i32), f64)], tick: i32, log: &mut Vec<String>) -> (Befehle, f64) {
        let mut r = Rechner::neu(karte, werte, lage, spieler);
        // Kern 160: geschaetzte Ersatzkraft des Gegners - was seine gesehenen Arbeiter bis jetzt erwirtschaftet haben koennen (Fluss x Takt);
        // echtes Gegnergold ist verborgen (FAIRNESS R3/F4)
        let ersatzkraft: f64 = welt
            .einheiten
            .iter()
            .filter(|e| e.besitzer as i32 != spieler && e.besitzer > 0 && e.leben > 0)
            .filter_map(|e| werte.arbeiter_wert.get(&(e.typ as i32)).map(|w| w.1))
            .sum::<f64>()
            * tick.max(0) as f64;
        let mut erwartet = 0.0; // Kern 124: Schaden der Wege zum Stand
        let luft = |a: (i32, i32), b: (i32, i32)| (((a.0 - b.0).pow(2) + (a.1 - b.1).pow(2)) as f64).sqrt();
        let haus: HashMap<i32, i32> = welt.gebaeude.iter().map(|g| (g.nr, g.typ as i32)).collect();
        let ziele: Vec<(i32, i32, (i32, i32), f64)> = welt
            .einheiten
            .iter()
            .filter(|e| e.besitzer as i32 != spieler && e.besitzer > 0 && e.leben > 0 && e.zustand != 0)
            .filter_map(|e| {
                let t = e.typ as i32;
                // Kern 167 (Versuch 6, Takt 56327: 16 berittene Bogenschuetzen beschossen den Lord von Spieler 2 aus 32-38 Feldern, waehrend
                // Feinde auf uns zukamen; Daniel 24.11.2026 22:44 "ich habe pausiert weil sie immer noch den lord angreifen", 22:46 "Ja, so
                // umbauen"): solange lage.bedrohung besteht, ist ein feindlicher Lord kein Fernkampfziel (ausser er bedroht selbst)
                let w = if werte.lord != 0 && t == werte.lord {
                    if !lage.bedrohung.is_empty() && !lage.bedrohung.contains_key(&e.nr) { 0.0 } else { lage.lord_wert }
                } else {
                    match werte.gold.get(&t) {
                        Some(&g) if g > 0.0 => g,
                        // Kern 160: ein Arbeiter ist wert, was er traegt und bis zu seinem Ersatz liefern wuerde (Arbeiter-Modell)
                        _ if werte.wert_arbeiter(t, e.ladung as f64, ersatzkraft).is_some() => werte.wert_arbeiter(t, e.ladung as f64, ersatzkraft).unwrap_or(0.0),
                        _ if e.arbeitsplatz > 0 => haus.get(&(e.arbeitsplatz as i32)).and_then(|ht| werte.wert_gebaeude.get(ht)).copied().unwrap_or(0.0),
                        _ => 0.0,
                    }
                };
                let w = w + lage.bedrohung.get(&e.nr).copied().unwrap_or(0.0); // Kern 120
                (w > 0.0).then_some((e.nr, t, (e.x, e.y), w))
            })
            .collect();
        let reich = (werte.fern - FERN_SPIEL).max(1.0);
        let mut sicher: HashMap<(i32, i32), bool> = HashMap::new();
        let mut befehle = Vec::new();
        let mut ohne_ziel = Vec::new();
        for m in alle {
            let gefahr = r.sammel_gefahr(&[], m.1) || r.brand_an(m.1) > 0.0;
            // Kern 119 (eigene Pruefung 22.11.2026): ein Mitglied, das weder auf sein Ziel zielt noch laeuft noch kaempft, seit es seinen Befehl
            // vor mindestens nachsehen Takten bekam, ist untaetig - der Befehl ging verloren oder das Ziel ist weg aus der Sicht. Dann wird neu
            // gewaehlt und gegeben (vorher: dieselbe Wahl kam nie wieder, das Mitglied stand)
            let e = welt.einheiten.iter().find(|e| e.nr == m.0);
            let untaetig = |z: i32| {
                e.is_some_and(|e| e.zieleinheit as i32 != z && e.nahziel as i32 != z && !matches!(e.zustand as i32, haende::LAEUFT | haende::KAMPF_EINHEIT))
                    && gegeben.get(&m.0).is_some_and(|(_, t)| tick - t >= werte.nachsehen)
            };
            if let Some(&(z, stand, t)) = auftrag.get(&m.0) {
                let ziel = ziele.iter().find(|x| x.0 == z);
                let stand_gut = ziel.is_some_and(|x| luft(stand, x.2) <= werte.fern) && *sicher.entry(stand).or_insert_with(|| r.feld_frei_sicher(stand));
                if !gefahr && stand_gut && tick - t < werte.neu_nach && !untaetig(z) {
                    continue; // die Wahl gilt weiter
                }
            }
            let mut kand: Vec<&(i32, i32, (i32, i32), f64)> = ziele.iter().collect();
            let wert_je_weg = |x: &(i32, i32, (i32, i32), f64)| x.3 / (1.0 + (luft(m.1, x.2) - reich).max(0.0) * werte.tempo);
            // Kern 167: Angreifer (lage.bedrohung) vor jedem anderen Ziel - "den einfallenden angriff ... im keim ersticken" (Daniel 22:20)
            let droht = |x: &(i32, i32, (i32, i32), f64)| lage.bedrohung.contains_key(&x.0);
            kand.sort_by(|a, b| droht(b).cmp(&droht(a))
                .then(wert_je_weg(b).partial_cmp(&wert_je_weg(a)).unwrap_or(Ordering::Equal)).then(a.0.cmp(&b.0)));
            let mut wahl = None;
            // Kern 160 (Daniel 23.11.2026 22:50 "Wenn nicht, warum toetest du dich selbst unnoetig?"; 1v2-Partie: Bogen- und Pferdebogenschuetzen
            // starben auf dem Weg zum Lord): ein Ziel lohnt nur, wenn sein Wert groesser ist als der erwartete eigene Verlust auf dem Weg zum Stand -
            // eigener Goldwert x Anteil des Lebens, den der Weg kostet (ab vollem Leben: die ganze Einheit)
            let eigen = werte.gold_eigen();
            for x in kand {
                if let Some(stand) = Self::fern_stand(&mut r, &mut sicher, m.1, gefahr, x.2, reich) {
                    let s = if stand == m.1 { 0.0 } else { r.laufkette_schaden(m.1, stand).1 };
                    let verlust = eigen * (s / m.2.max(1.0)).min(1.0);
                    if eigen > 0.0 && verlust >= x.3 {
                        log.push(format!("gruppe tick {}: Fernkampf - Einheit {}: Ziel {} (Art {}, Wert {:.0}) ausgelassen - der Weg kostet {:.0} Leben von {:.0}, Verlust {:.0}",
                                         tick, m.0, x.0, x.1, x.3, s, m.2, verlust));
                        continue;
                    }
                    wahl = Some((*x, stand));
                    break;
                }
            }
            let Some((x, stand)) = wahl else {
                auftrag.remove(&m.0);
                ohne_ziel.push(*m);
                continue;
            };
            let neu = auftrag.get(&m.0).map(|a| (a.0, a.1)) != Some((x.0, stand));
            auftrag.insert(m.0, (x.0, stand, tick));
            let angriff = Auftrag { art: ANGRIFF_EINHEIT, a: x.0, b: 0 };
            // Kern 126 (Lauf 125 Takt 10317-10522: Bogenschuetze 195 im Nahkampf mit Speertraeger 228 bekam 222 erzwungene Befehle in 220 Takten -
            // jeder setzte das Durchsetzen des Laufauftrags zurueck ("0 mal neu"), er kam nie heraus und starb): dieselbe Wahl wird auch in Gefahr
            // nicht jeden Takt neu gegeben - nur wenn die Einheit untaetig ist (Kern 119); kaempft sie, setzt das Buch den Lauf durch
            let schon = !neu && !untaetig(x.0) && gegeben.get(&m.0).is_some_and(|(k, _)| k.last() == Some(&angriff));
            if schon {
                continue;
            }
            let mut kette = if stand == m.1 {
                Vec::new()
            } else {
                let (k, s) = r.laufkette_schaden(m.1, stand);
                if neu {
                    erwartet += s; // Kern 126: je Wahl einmal - eine wiederholte Kette verspricht keinen neuen Schaden
                }
                k
            };
            kette.push(angriff);
            if neu || gefahr {
                log.push(format!("gruppe tick {}: Fernkampf - Einheit {} -> Ziel {} (Art {}, Wert {:.0}) vom Stand ({}, {}), {:.0} Felder{}", tick, m.0,
                                 x.0, x.1, x.3, stand.0, stand.1, luft(stand, x.2), if gefahr { " - in Gefahr, erzwungen" } else { "" }));
            }
            gegeben.insert(m.0, (kette.clone(), tick));
            befehle.push((m.0, kette, gefahr));
        }
        if !ohne_ziel.is_empty() {
            let (b, s) = Self::sicher_warten(heim, gegeben, werte, &mut r, &ohne_ziel, tick, log);
            befehle.extend(b);
            erwartet += s;
        }
        (befehle, erwartet)
    }

    /// Kern 123: eine Truppe dieser Gruppe auf das Ziel ziel (Gebaeude positiv, Abwehr einer Einheit negativ, Kern 120) mit den Mitgliedern nrs -
    /// eine Stelle fuer die Probe im Verteiler und die Truppe in lib.rs; sie erbt Werte, Eichungsbasis und das Schuetzen-Gedaechtnis der Gruppe
    pub fn truppe_aus(&self, ziel: i32, nrs: HashSet<i32>) -> Gruppe {
        let mut t = Gruppe::neu(self.werte.clone(), ziel.max(0), self.typ, self.spieler, self.auftraggeber);
        if ziel < 0 {
            t.jagd = -ziel;
            t.abwehr = true;
        }
        t.basis = self.basis;
        t.truppe = true;
        t.nur = Some(nrs);
        t.gesehen = self.gesehen.clone();
        t
    }

    /// Kern 120: Nummer des Ziels einer Truppe - Gebaeude positiv, Abwehr einer Einheit negativ (so traegt der Verteiler beides in einer Liste)
    pub fn ziel_nr(&self) -> i32 {
        if self.abwehr { -self.jagd } else { self.haupt }
    }

    /// Kern 116: Einheiten, die aus einer aufgeloesten Truppe zurueckkommen - was die Gruppe ihnen frueher gab, gilt nicht mehr; im naechsten
    /// Takt bekommen sie den Befehl ihres jetzigen Plans (Sammelpunkt, Reserve oder sicher warten)
    pub fn vergessen(&mut self, nrs: &[i32]) {
        for n in nrs {
            self.gegeben.remove(n);
            self.naeher.remove(n);
        }
        self.signatur.clear();
self.erzwungen = "Mitglieder geaendert"; // die Menge der Mitglieder aendert sich: neu planen
    }

    /// Kern 86: Mitglieder, die der Verteiler einer Truppe geben darf - alle zuletzt gesehenen ausser der laufenden Welle
    pub fn frei(&self) -> Vec<(i32, (i32, i32), f64)> {
        let mut f: Vec<_> = self
            .mitglieder_gesehen
            .values()
            .map(|x| x.0)
            .filter(|m| self.welle.as_ref().is_none_or(|w| !w.contains(&m.0)) && !self.ohne.contains(&m.0))
            .collect();
        f.sort_by_key(|m| m.0);
        f
    }

    /// Kern 86 (Daniel 22:32/22:34): verteilt freie Mitglieder auf Ziele - je Ziel die kleinste Truppe (die naechsten n), die es ohne Verlust
    /// schafft. Reihenfolge: das am wenigsten beschuetzte Ziel zuerst (wenigste Schuetzen, die es erreichen; dann das naechste). Was keine
    /// Truppe ohne Verlust schafft, bleibt der Hauptgruppe (sie buendelt). budget = hoechstens so viele Planungen je Aufruf
    #[allow(clippy::type_complexity)]
    /// Kern 89 (Daniel 18.11. 22:59 "Ja, so bauen" - Sklaven nach Bedarf des Verteilers statt fest 12): dritter Rueckgabewert der
    /// Verteilung ist offen = unbewachte Ziele (kein Schuetze hat sie in seiner Gefahrenweite), fuer die keine freie Einheit mehr da war -
    /// so viele Einheiten fehlen mindestens (eine je Ziel). Mit freien Einheiten, die nur keine Truppe bildeten, ist offen 0
    #[allow(clippy::type_complexity)]
    pub fn verteilen<K: Karte>(&mut self, welt: &Welt, karte: &K, frei: &[(i32, (i32, i32), f64)], belegt: &HashSet<i32>, budget: usize,
                               tick: i32) -> (Vec<(i32, Vec<(i32, (i32, i32), f64)>, String)>, Vec<String>, usize, usize) {
        if self.werte.fern > 0.0 {
            return (Vec::new(), Vec::new(), 0, 0); // Kern 117: Fernkaempfer waehlen je Mitglied selbst (fern_takt), keine Truppen
        }
        let mut log = Vec::new();
        let mut aus = Vec::new();
        let mut lage = Self::lage_aus(welt, &self.werte, self.spieler);
        lage.sperre = self.sperre.clone();
        self.figuren_stehend(&mut lage, tick, false);
        // Kern 123 (Lauf 121 Takt 3895-3900: der Verteiler bildete alle 2 Takte eine Truppe fuer Ziel 24 - Schaden 7398 -, die im naechsten Takt mit
        // 12927 aufgab; die Hauptgruppe kannte 15 Schuetzen, die frische Truppe 11, der Verteiler nur die des Takts): Schuetzen fehlen der
        // Einheitenliste einzelne Takte (Probe 43) - der Verteiler rechnet mit dem Gedaechtnis der Hauptgruppe (gesehen, bis weg_nach Takte)
        for (nr, (s, t)) in &self.gesehen {
            if tick - *t <= self.werte.weg_nach && !lage.schuetzen.iter().any(|x| x.nr == *nr) {
                lage.schuetzen.push(*s);
            }
        }
        lage.schuetzen.sort_by_key(|x| x.nr);
        let mut pool: Vec<(i32, (i32, i32), f64)> = frei.to_vec();
        // ohne freie Mitglieder: von den Mitgliedern der ganzen Art aus (fuer den Bedarf), sonst vom Mittel der freien
        let bezug: Vec<(i32, i32)> = if pool.is_empty() {
            welt.einheiten
                .iter()
                .filter(|e| e.besitzer as i32 == self.spieler && e.leben > 0 && (e.typ as i32 == self.typ || self.werte.mit.contains(&(e.typ as i32))))
                .map(|e| (e.x, e.y))
                .collect()
        } else {
            pool.iter().map(|m| m.1).collect()
        };
        if bezug.is_empty() {
            return (aus, log, 0, 0);
        }
        let n0 = bezug.len() as i32;
        let mitte = (bezug.iter().map(|p| p.0).sum::<i32>() / n0, bezug.iter().map(|p| p.1).sum::<i32>() / n0);
        let d2 = |a: (i32, i32), b: (i32, i32)| (a.0 - b.0).pow(2) + (a.1 - b.1).pow(2);
        // Ziele wie beim Neuwaehlen: feindliche Gebaeude mit Wert, nicht brennend, erreichbar - keins, das schon eine Truppe hat
        let mut ziele: Vec<(i32, (i32, i32), usize)> = welt
            .gebaeude
            .iter()
            .filter(|g| g.besitzer as i32 != self.spieler && g.besitzer > 0 && g.leben > 0 && g.typ > 0)
            .filter(|g| !self.werte.kein_folgeziel.contains(&(g.typ as i32)) && lage.haeuser.contains_key(&g.nr) && !belegt.contains(&g.nr))
            .filter(|g| self.werte.wert_gebaeude.get(&(g.typ as i32)).is_some_and(|w| *w > 0.0))
            .filter(|g| {
                // Kern 87 (Lauf Kern 86, Takt 7689: 17 frei, 0 Ziele - die Ecke eines Gebaeudes liegt IM Gebaeude, ihr Gebiet ist 0, jedes
                // Ziel galt als unerreichbar): erreichbar ist ein Gebaeude, wenn ein Feld rund um seine Grundflaeche fuer ein freies Mitglied
                // erreichbar ist
                let b = self.werte.groesse.get(&(g.typ as i32)).copied().unwrap_or(1).max(1);
                let (x0, y0) = (g.x as i32 - 1, g.y as i32 - 1);
                let rand: Vec<(i32, i32)> = (0..=b + 1)
                    .flat_map(|i| [(x0 + i, y0), (x0 + i, y0 + b + 1), (x0, y0 + i), (x0 + b + 1, y0 + i)])
                    .filter(|p| (0..400).contains(&p.0) && (0..400).contains(&p.1))
                    .collect();
                bezug.iter().take(3).any(|m| rand.iter().any(|p| karte.erreichbar(self.spieler, *m, *p)))
            })
            .map(|g| {
                let o = (g.x as i32, g.y as i32);
                // Schutz = Schuetzen, die das Ziel in ihrer Gefahrenweite haben
                let schutz = lage
                    .schuetzen
                    .iter()
                    .filter(|s| self.werte.gefahr.get(&s.typ).or(self.werte.schuetze.get(&s.typ).map(|x| &x.0)).is_some_and(|r| (d2(s.ort, o) as f64) <= r * r))
                    .count();
                (g.nr, o, schutz)
            })
            .collect();
        ziele.sort_by_key(|(nr, o, schutz)| (*schutz, d2(*o, mitte), *nr));
        // Kern 120: Bedrohungen zuerst, der hoechste Wert zuerst (dann die naechste) - als negative Nummer, die Rechnung ist dieselbe
        let mut abwehr: Vec<(i32, (i32, i32), usize, f64)> = lage
            .bedrohung
            .iter()
            .filter(|(nr, _)| !belegt.contains(&-**nr))
            .filter_map(|(nr, w)| lage.schuetzen.iter().chain(lage.nah.iter()).find(|s| s.nr == *nr).map(|s| (-*nr, s.ort, 0, *w)))
            .collect();
        abwehr.sort_by(|a, b| b.3.partial_cmp(&a.3).unwrap_or(Ordering::Equal).then(d2(a.1, mitte).cmp(&d2(b.1, mitte))).then(a.0.cmp(&b.0)));
        let ziele: Vec<(i32, (i32, i32), usize)> = abwehr.into_iter().map(|a| (a.0, a.1, a.2)).chain(ziele).collect();
        // Kern 112 (Daniel 22.11.2026 16:05 "Eigentlich sollte es niemals eine sperre geben"): keine Zielsperre mehr (Kern 88/97 sperrten ein
        // gescheitertes Ziel 10 x neu_nach Takte). Gleiche Lage, gleiches Ergebnis - der Kern verteilt darum nur neu, wenn sich die Lage
        // aendert (lib.rs verteil_lage), statt dieselben bewachten Ziele immer wieder zu rechnen
        let _ = tick;
        let mut planungen = 0;
        let mut offen = 0;
        for (nr, o, schutz) in ziele {
            if pool.is_empty() {
                offen += (schutz == 0) as usize; // Kern 89: unbewacht, aber keine freie Einheit mehr
                continue;
            }
            if planungen >= budget {
                break;
            }
            pool.sort_by_key(|m| (d2(m.1, o), m.0));
            // Kern 166 (Versuch 5, 24.11.2026: 148 freie Assassinen, 40 Planungen, 0 Truppen gegen 168 Angreifer - nur "ohne Verlust" war erlaubt;
            // Lord tot bei Takt 64103): je Ziel die Truppe mit den geringsten eigenen Verlusten, mit denen das Ziel faellt; ohne Verlust: sofort.
            // Bedroht ein Angreifer unseren Lord (bis LORD_SCHUTZ_R Felder), gehen alle Freien - auch ohne Plan, in dem er faellt
            let ziel = if nr < 0 { Ziel::Einheit(-nr) } else { Ziel::Gebaeude(nr) };
            let lord_nah = nr < 0 && lord_feinde(welt, &self.werte, self.spieler).contains(&-nr);
            let weiter = |n: usize, len: usize| if n < 4 { n + 1 } else if n * 2 > len && n < len { len } else { n * 2 };
            // Kern 169 (Versuch 6, Takt 119093: Kern 166 schickte alle 193 Assassinen gegen einen Speertraeger mit 120 Leben - der Verlust an
            // Leben sinkt fast immer mit jedem weiteren Mitglied, also gewann immer die ganze Gruppe; als Rotkaeppchen mit 204 Kaempfern kam,
            // war keiner frei. Daniel 23:05 "ja so bauen"): gewaehlt wird die Truppe mit den wenigsten Toten (Koepfe, nicht Leben), bei
            // gleich vielen Toten die kleinste
            let mut bester: Option<(usize, Plan, f64)> = None;
            let mut bester_tote = i32::MAX;
            // Kern 168: am Lord nicht die kleinste Truppe, sondern alle Freien ("egal ob alle einheiten sterben")
            let mut n = if lord_nah { pool.len() } else { 1 };
            while n <= pool.len() && planungen < budget {
                planungen += 1;
                let mut r = Rechner::neu(karte, &self.werte, &lage, self.spieler);
                if let Some((p, verlust)) = r.schafft_mit_verlust(&pool[..n], ziel) {
                    let tote = n as i32 - p.schritte.last().map_or(n as i32, |s| s.n_danach.max(0));
                    if tote < bester_tote {
                        bester_tote = tote;
                        bester = Some((n, p, verlust));
                    }
                    if tote <= 0 {
                        break; // keiner stirbt: kleiner geht es nicht
                    }
                }
                if n >= pool.len() {
                    break;
                }
                n = weiter(n, pool.len());
            }
            if lord_nah && bester.is_none() {
                let mut r = Rechner::neu(karte, &self.werte, &lage, self.spieler);
                if let Some(p) = r.planen_ziel(&pool[..], ziel).into_iter().next() {
                    bester = Some((pool.len(), p, f64::MAX));
                }
            }
            if lord_nah && bester.is_some() {
                log.push(format!("LORD BEDROHT: alle {} Freien gegen Feind {} - Verluste egal (Kern 166/168)", pool.len(), -nr));
            }
            let mut geschafft = false;
            if let Some((n, p, verlust)) = bester {
                {
                    // Kern 118 (Lauf 111, 22.11.2026: 56 von 81 Truppen gaben auf, 20 davon mit ihrem allerersten eigenen Plan - Takt 2810 verteilte
                    // Speertraeger 215 auf Ziel 88 mit Schaden 2832, Sammelpunkt (266, 274); die Truppe rechnete im Takt 2811 Schaden 19668,
                    // Sammelpunkt (286, 274), tot): eine Rechnung auf beiden Seiten - die Truppe rechnet ihren ersten Plan hier schon, mit ihrem
                    // eigenen Weg (takt); sagt er Tote, wird sie nicht gebildet. Beide Ergebnisse und beide Startorte stehen im Protokoll, damit der
                    // naechste Lauf zeigt, woher der Unterschied kommt
                    let ids: HashSet<i32> = pool[..n].iter().map(|m| m.0).collect();
                    let mut probe = self.truppe_aus(nr, ids.clone()); // Kern 123: genau die Truppe, die lib.rs dann bildet
                    let _ = probe.takt(welt, karte, tick);
                    if probe.erledigt {
                        let mut nrs: Vec<i32> = ids.iter().copied().collect();
                        nrs.sort_unstable();
                        let jetzt: Vec<(i32, i32)> = nrs.iter().filter_map(|nr| welt.einheiten.iter().find(|e| e.nr == *nr).map(|e| (e.x, e.y))).collect();
                        log.push(format!("Verteiler und Truppe uneins - Ziel {} mit {:?}: Verteiler (Orte {:?}) {} | Truppe (Orte {:?}) {}", nr, nrs,
                                         pool[..n].iter().map(|m| m.1).collect::<Vec<_>>(), p.text(), jetzt,
                                         probe.plan.as_ref().map_or("kein Plan".to_string(), |q| q.text())));
                        let _ = weiter;
                        continue;
                    }
                    let truppe: Vec<_> = pool.drain(..n).collect();
                    log.push(format!("verteilt: Ziel {} (Schutz {} Schuetzen) - {} Mitglieder {:?}, Verlust {:.0}, Tote {}: {}", nr, schutz, n,
                                     truppe.iter().map(|m| m.0).collect::<Vec<_>>(), if verlust == f64::MAX { -1.0 } else { verlust },
                                     if bester_tote == i32::MAX { -1 } else { bester_tote }, p.text()));
                    aus.push((nr, truppe, p.text()));
                    geschafft = true;
                }
            }
            let _ = geschafft;
        }
        (aus, log, planungen, offen)
    }

    /// Kern 82 (Lauf Rotkaeppchen Kern 80, Daniel 21:30 "wenn der kornspeicher noch steht ... direkt ans fixen"): die gelernte Eichung ging
    /// mit jeder Partie verloren - in den Laeufen Kern 76 und 77 lernte die Speertraeger-Gruppe zweimal x 2,10 (vorhergesagt 41665 Verlust,
    /// verloren 87500), Lauf 79 und 80 begannen wieder bei 1,064 und schickten die 7 Speertraeger allein in den Tod. Text fuer die Datei
    /// gruppe_eichung_<art>.txt: Basis (Werte-Datei) und gelernte Eichung
    pub fn gelernt_text(&self) -> String {
        format!("basis {} {}\neichung {}\neichung_steht {}\n", self.basis.0, self.basis.1, self.werte.eichung, self.werte.eichung_steht)
    }

    /// Kern 82: gelernte Eichung aus einer frueheren Partie uebernehmen - nur wenn sie von derselben Basis gelernt wurde (wird die Eichung je
    /// Art neu gemessen, gilt das alte Gelernte nicht mehr). Gibt die uebernommenen Werte zurueck
    pub fn gelernt_anwenden(&mut self, text: &str) -> Option<(f64, f64)> {
        let mut basis = None;
        let (mut e, mut es) = (None, None);
        for z in text.lines() {
            let t: Vec<&str> = z.split_whitespace().collect();
            match t.as_slice() {
                ["basis", a, b] => basis = Some((a.parse::<f64>().ok()?, b.parse::<f64>().ok()?)),
                ["eichung", a] => e = a.parse::<f64>().ok(),
                ["eichung_steht", a] => es = a.parse::<f64>().ok(),
                _ => {}
            }
        }
        let (b, e, es) = (basis?, e?, es?);
        let gleich = |x: f64, y: f64| (x - y).abs() < 1e-9;
        if !gleich(b.0, self.basis.0) || !gleich(b.1, self.basis.1) || e <= 0.0 || es < 0.0 { // eichung_steht 0 = nicht gesetzt (Werte::steht)
            return None;
        }
        // Kern 99: auch Gelerntes aus frueheren Partien hoechstens das Doppelte der Basis
        self.werte.eichung = e.min(2.0 * self.basis.0);
        self.werte.eichung_steht = es.min(2.0 * self.basis.1);
        Some((self.werte.eichung, self.werte.eichung_steht))
    }

    fn lernen(&mut self, tick: i32, log: &mut Vec<String>) {
        let Some((l0, rest)) = self.welle_start.take() else { return };
        let vorher = l0 - rest.max(0.0);
        if vorher > 0.0 && l0 > vorher {
            let f = l0 / vorher;
            // Kern 99 (Lauf Kern 98: die gelernte Eichung stand nach vielen toten Wellen bei 7,53 statt 1,064 - jede Welle hatte auch Tode durch
            // Nahkaempfer und Arbeiter dem Feuer zugeschrieben, die der Kern seit Kern 83/94 selbst rechnet; kein Ziel galt mehr als machbar):
            // hoechstens das Doppelte der Basis (Werte-Datei)
            self.werte.eichung = (self.werte.eichung * f).min(2.0 * self.basis.0.max(0.0));
            self.werte.eichung_steht = (self.werte.eichung_steht * f).min(2.0 * self.basis.1.max(0.0));
            self.gelernt = true;
            log.push(format!("gruppe tick {}: lernt - vorhergesagt {:.0} Verlust, verloren {:.0}: Eichung x {:.2} -> {:.3} / {:.3}", tick, vorher, l0,
                             f, self.werte.eichung, self.werte.eichung_steht));
        } else if vorher <= 0.0 {
            log.push(format!("gruppe tick {}: lernt nicht - die Vorhersage hatte keinen Verlust ({:.0} von {:.0} Rest)", tick, rest, l0));
        }
    }

    fn mitglieder(&self, welt: &Welt) -> Vec<(i32, (i32, i32), f64)> {
        welt.einheiten
            .iter()
            .filter(|e| (e.typ as i32 == self.typ || self.werte.mit.contains(&(e.typ as i32))) && e.besitzer as i32 == self.spieler)
            .filter(|e| e.leben > 0 && e.zustand != 0)
            .filter(|e| self.nur.as_ref().is_none_or(|n| n.contains(&e.nr)) && !self.ohne.contains(&e.nr)) // Kern 86
            .map(|e| (e.nr, (e.x, e.y), e.leben as f64))
            .collect()
    }

    /// Ein Takt. Gibt die Befehle zurueck und Protokollzeilen.
    /// Kern 150: merkt je Figur, seit wann sie auf ihrem Feld steht (nur mit merken), und laesst in der Lage nur die Figuren uebrig, die
    /// seit figur_steht Takten auf demselben Feld stehen
    fn figuren_stehend(&mut self, lage: &mut Lage, tick: i32, merken: bool) {
        if merken {
            let da: HashSet<i32> = lage.figuren.iter().map(|f| f.0).collect();
            self.figur_seit.retain(|nr, _| da.contains(nr));
            for (nr, ort) in &lage.figuren {
                if self.figur_seit.get(nr).map(|v| v.0) != Some(*ort) {
                    self.figur_seit.insert(*nr, (*ort, tick));
                }
            }
        }
        let (seit, lang) = (&self.figur_seit, self.werte.figur_steht);
        lage.figuren.retain(|(nr, ort)| seit.get(nr).is_some_and(|(o, t)| o == ort && tick - t >= lang));
    }

    pub fn takt<K: Karte>(&mut self, welt: &Welt, karte: &K, tick: i32) -> (Befehle, Vec<String>) {
        assert!(!self.testfehler, "Testfehler der Gruppe (Kern 85)");
        let mut log = Vec::new();
        self.am_ziel = false;
        self.bereit = false;
        self.kann_angreifen = false;
        let mut lage = Self::lage_aus(welt, &self.werte, self.spieler);
        lage.sperre = self.sperre.clone();
        self.figuren_stehend(&mut lage, tick, true);
        // Kern 161: Wert eigener Einheiten fuer diesen Takt - Armeewert (Goldpreis aller eigenen Kaempfer) und Anlauf (mittlere Takte vom eigenen
        // Lord bis zu den eigenen Einheiten dieser Gruppe, Schachabstand x Tempo)
        {
            let sp = self.spieler;
            let eigene: Vec<&crate::welt::Einheit> = welt.einheiten.iter().filter(|e| e.besitzer as i32 == sp && e.leben > 0).collect();
            let armee: f64 = eigene.iter().filter_map(|e| self.werte.gold.get(&(e.typ as i32))).sum();
            let lord = eigene.iter().find(|e| self.werte.lord != 0 && e.typ as i32 == self.werte.lord).map(|e| (e.x, e.y));
            let meine: Vec<(i32, i32)> = eigene.iter().filter(|e| e.typ as i32 == self.typ).map(|e| (e.x, e.y)).collect();
            let anlauf = match lord {
                Some(l) if !meine.is_empty() => {
                    meine.iter().map(|p| (p.0 - l.0).abs().max((p.1 - l.1).abs()) as f64).sum::<f64>() / meine.len() as f64 * self.werte.tempo
                }
                _ => 0.0,
            };
            self.werte.eigen_faktor = self.werte.eigen_faktor_fuer(anlauf, armee);
        }
        // Probe 43, Kern-Protokoll Takt 1105-1112: 17 und 18 Schuetzen im Wechsel, jeder Takt ein neuer Plan (6 ms). Ein Schuetze, der
        // weniger als weg_nach Takte fehlt, zaehlt weiter (wie spur.rs WEG_NACH: Einheiten fehlen der Liste fuer einen Takt)
        for sch in &lage.schuetzen {
            self.gesehen.insert(sch.nr, (*sch, tick));
        }
        let weg_nach = self.werte.weg_nach;
        let vorher = self.gesehen.len();
        self.gesehen.retain(|_, (_, t)| tick - *t <= weg_nach);
        if self.gesehen.len() < vorher {
            log.push(format!("gruppe tick {}: {} Schuetzen seit mehr als {} Takten nicht gesehen - vergessen", tick, vorher - self.gesehen.len(), weg_nach));
        }
        let mut alle: Vec<Schuetze> = self.gesehen.values().map(|x| x.0).collect();
        alle.sort_by_key(|x| x.nr);
        lage.schuetzen = alle;
        // Kern 56 (Daniel 23:17 "du koenntest nach dem kill des kornspeichers auch einfach auf die naechstgelegenen zugaenglichen
        // bogeschuetzen gehen"): faellt das Hauptziel (oder stirbt der gejagte Schuetze), jagt die Gruppe den erreichbaren Schuetzen mit dem
        // kuerzesten Weg; erst ohne einen solchen das naechste Gebaeude (Probe 55: Gebaeude 5, der Plan sah die Gruppe dort sterben)
        // Kern 69 (Lauf Kriegsfuerst Kern 68: 15.273 Zeilen "kein Plan" der Sklaven): ein brennendes Hauptziel ist seit Kern 65 kein Ziel
        // mehr (lage_aus) - es gilt als gefallen, sonst findet die Gruppe keinen Plan, bis es einstuerzt
        let haupt_lebt = self.jagd == 0 && welt.gebaeude.iter().any(|g| g.nr == self.haupt && g.leben > 0 && g.typ > 0 && g.feuer <= 0);
        let jagd_lebt = self.jagd != 0
            && (lage.schuetzen.iter().any(|s| s.nr == self.jagd) || lage.nah.iter().any(|s| s.nr == self.jagd))
            && (!self.abwehr || lage.bedrohung.contains_key(&self.jagd)); // Kern 120
        let neu_waehlen = !haupt_lebt && !jagd_lebt;
        if neu_waehlen && tick >= self.ruhe_bis {
            if self.jagd != 0 {
                log.push(format!("gruppe tick {}: gejagter Schuetze {} ist tot", tick, self.jagd));
            } else if self.haupt != 0 {
                log.push(format!("gruppe tick {}: Hauptziel {} gefallen", tick, self.haupt));
            }
        }
        // Kern 86: eine Truppe hat genau ein Ziel - faellt es, ist sie fertig, ihre Mitglieder verteilt der Kern im selben Takt neu
        if self.truppe && neu_waehlen {
            log.push(format!("gruppe tick {}: Truppe fertig (Ziel {}) - Mitglieder wieder frei", tick, self.haupt));
            self.erledigt = true;
            return (Vec::new(), log);
        }
        // Probe 51 (Takt 2453/2454, 2474/2475: 6 und 7 Mitglieder im Wechsel, jedes Mal ein neuer Plan): wie bei den Schuetzen zaehlt ein
        // Mitglied, das weniger als weg_nach Takte in der Liste fehlt, mit seinem letzten Stand weiter
        for m in self.mitglieder(welt) {
            self.mitglieder_gesehen.insert(m.0, (m, tick));
        }
        let weg_nach = self.werte.weg_nach;
        // Kern 93: ein beschaedigtes Mitglied, das laenger als weg_nach Takte fehlt (und nicht nur einer Truppe uebergeben wurde), ist tot
        let tote: Vec<(i32, (i32, i32), f64)> = self
            .mitglieder_gesehen
            .iter()
            .filter(|(nr, (_, t))| tick - *t > weg_nach && self.beschaedigt.contains(nr) && !self.ohne.contains(nr))
            .map(|(_, (m, _))| *m)
            .collect();
        for m in &tote {
            log.push(format!("gruppe tick {}: TOD - Einheit {} zuletzt bei ({}, {}) mit {:.0} Leben, Plan {:?}", tick, m.0, m.1 .0, m.1 .1, m.2,
                             self.plan.as_ref().map(|p| p.folge.clone())));
            self.beschaedigt.remove(&m.0);
            if self.werte.halt && self.halt_grund.is_none() {
                self.halt_grund = Some(format!("TOD Einheit {} bei ({}, {})", m.0, m.1 .0, m.1 .1));
            }
        }
        self.mitglieder_gesehen.retain(|_, (_, t)| tick - *t <= weg_nach);
        // Kern 86: wer einer Truppe gehoert, faellt sofort heraus - nicht erst nach weg_nach Takten (Test kern86)
        let (nur, ohne) = (&self.nur, &self.ohne);
        self.mitglieder_gesehen.retain(|nr, _| !ohne.contains(nr) && nur.as_ref().is_none_or(|n| n.contains(nr)));
        let mut mitglieder: Vec<(i32, (i32, i32), f64)> = self.mitglieder_gesehen.values().map(|x| x.0).collect();
        mitglieder.sort_by_key(|m| m.0);
        self.mitglieder_zahl = mitglieder.len();
        // Kern 171 (Versuch 7, Takt ~98.000: der Lord lief zu den Assassinen, die Hauptgruppe hielt ihren Sammelpunkt von der Gefahr fern
        // und ging weg - Daniel 23:39 "der lord will zu den assassinen aber diese gehen weg weil sie eine gefahr sehen ... dabei sollten sie
        // doch den lord beschuetzen", 23:40 "Ja, so umbauen"): steht ein Feind an unserem Lord (lord_feinde, Kern 168), weicht die Hauptgruppe
        // nicht aus - jedes Mitglied greift den naechsten Feind am Lord an, Verluste egal; danach plant sie neu (ihr Ziel bleibt)
        if !self.truppe && !mitglieder.is_empty() {
            let feinde = lord_feinde(welt, &self.werte, self.spieler);
            if !feinde.is_empty() {
                let ziele: Vec<(i32, (i32, i32))> = welt.einheiten.iter().filter(|e| feinde.contains(&e.nr)).map(|e| (e.nr, (e.x, e.y))).collect();
                let mut befehle: Befehle = Vec::new();
                for m in &mitglieder {
                    let Some(z) = ziele.iter().min_by_key(|z| ((z.1 .0 - m.1 .0).pow(2) + (z.1 .1 - m.1 .1).pow(2), z.0)) else { continue };
                    let kette = vec![Auftrag { art: ANGRIFF_EINHEIT, a: z.0, b: 0 }];
                    let schon = self.gegeben.get(&m.0).is_some_and(|(k, t)| *k == kette && tick - *t < self.werte.nachsehen);
                    if !schon {
                        self.gegeben.insert(m.0, (kette.clone(), tick));
                        befehle.push((m.0, kette, false));
                    }
                }
                self.signatur.clear();
                log.push(format!("gruppe tick {}: LORD-SCHUTZ - {} Mitglieder greifen {} Feinde an unserem Lord an, {} neue Befehle (Kern 171)",
                                 tick, mitglieder.len(), ziele.len(), befehle.len()));
                return (befehle, log);
            }
        }
        // Kern 92: ein Mitglied verliert Leben, obwohl der laufende Plan keinen Schaden vorhersagt - "UNERWARTETER SCHADEN" (der Waechter haelt
        // das Spiel dann an). Je Mitglied und Plan einmal
        // Kern 102: der vorhergesagte Brand nach dem eigenen Anzuenden zaehlt nicht als Schaden des Plans - aber nur fuer ein Mitglied, das im
        // Brand steht, und hoechstens doppelt so lange, wie es zum Herauslaufen braucht; jeder andere Verlust haelt weiter an
        // Kern 104 (Lauf Rotkaeppchen Kern 103: Assassine 203 verlor sechsmal 1200 Leben durch Bogenschuetzen, der Plan sagte 294 - kein Halt,
        // weil nur "Plan sagt 0" anhielt; bei Takt 16812 starb er): angehalten wird, sobald die Gruppe seit dem Plan mehr Leben verloren hat,
        // als der ganze Plan vorhersagt (ohne den erwarteten Brand). Der Plan rechnet bis zum Fall des Ziels, gezaehlt wird bis zum naechsten
        // Plan - die Pruefung ist also eher zu milde als zu streng
        // Kern 114 (Lauf 112 Takt 5158: Assassine 202 starb nach 256 Takten Nahkampf - ihre Gruppe hatte keinen Plan, der Halt verglich nichts):
        // ohne Plan sagt die Gruppe 0 Schaden voraus - jeder Verlust ist unerwartet
        // Kern 124 (Lauf 123 Takt 9103: Speertraeger 217 zog sich ohne Plan aus der Reichweite von Bogenschuetze 184 zurueck und bekam einen
        // Pfeil (3000) - "der Plan [] sagte 0", obwohl der Rueckzug durchs Feuer musste): ohne Plan sagt der Schaden der gegebenen Wege voraus
        // Kern 125: mit Plan kommt der erwartete Schaden der Wege der Reserve dazu (Lauf 124 Takt 5974)
        let vorhergesagt = Some(self.plan.as_ref().map_or(0.0, |p| p.schritte.iter().map(|s| (s.schaden - s.zuend).max(0.0)).sum::<f64>())
            + self.erwartet_wege);
        let zuend_erwartet = self.plan.as_ref().is_some_and(|p| p.schritte.iter().any(|s| s.zuend > 0.0));
        let frist = (2.0 * self.werte.zuend_takte()).ceil() as i32;
        // Kern 122: Felder im Brand eines Gebaeudes, das beim Fall brennt (Art in brennt_beim_fall) - wer dort steht, wurde vom Fall ueberrascht,
        // nicht vom Plan; erwartet wie der Brand nach dem eigenen Anzuenden, solange er binnen frist herauskommt
        let fall_brand: HashSet<(i32, i32)> = welt
            .gebaeude
            .iter()
            .filter(|g| g.feuer > 0 && self.werte.brennt_beim_fall.contains(&(g.typ as i32)))
            .flat_map(|g| {
                let b = self.werte.groesse.get(&(g.typ as i32)).copied().unwrap_or(1).max(1);
                let r = crate::feuer::FEUER_R;
                let (x0, y0) = (g.x as i32, g.y as i32);
                (x0 - r..x0 + b + r).flat_map(move |x| (y0 - r..y0 + b + r).map(move |y| (x, y)))
            })
            .collect();
        self.brand_seit.retain(|nr, _| mitglieder.iter().any(|m| m.0 == *nr && lage.brand.contains(&m.1)));
        for m in &mitglieder {
            if let Some(&vorher) = self.leben_vorher.get(&m.0) {
                if m.2 < vorher - 0.5 {
                    self.beschaedigt.insert(m.0); // Kern 93
                }
                if (zuend_erwartet || fall_brand.contains(&m.1)) && m.2 < vorher - 0.5 && lage.brand.contains(&m.1) {
                    let neu = !self.brand_seit.contains_key(&m.0);
                    let seit = *self.brand_seit.entry(m.0).or_insert(tick);
                    if tick - seit <= frist {
                        if neu {
                            log.push(format!("gruppe tick {}: Einheit {} bei ({}, {}) im Brand des angezuendeten Ziels - erwartet ({:.0} Leben, raus binnen {} Takten)",
                                             tick, m.0, m.1 .0, m.1 .1, vorher - m.2, frist));
                        }
                        continue;
                    }
                }
                if m.2 < vorher - 0.5 {
                    self.verlust_plan += vorher - m.2;
                }
                let spiel = self.werte.halt_spiel;
                let zu_viel = vorhergesagt.is_some_and(|v| self.verlust_plan > if v <= 0.0 { 0.5 } else { v * (1.0 + spiel) + 0.5 });
                if zu_viel && m.2 < vorher - 0.5 && self.schaden_gemeldet.insert(m.0) {
                    let folge = self.plan.as_ref().map(|p| p.folge.clone()).unwrap_or_default();
                    log.push(format!("gruppe tick {}: UNERWARTETER SCHADEN - Einheit {} bei ({}, {}) verlor {:.0} Leben ({:.0} -> {:.0}), die Gruppe seit dem Plan {:.0}, der Plan {:?} sagte {:.0}",
                                     tick, m.0, m.1 .0, m.1 .1, vorher - m.2, vorher, m.2, self.verlust_plan, folge, vorhergesagt.unwrap_or(0.0)));
                    if self.werte.halt && self.halt_grund.is_none() {
                        self.halt_grund = Some(format!("UNERWARTETER SCHADEN Einheit {} bei ({}, {})", m.0, m.1 .0, m.1 .1));
                    }
                }
            }
        }
        self.leben_vorher = mitglieder.iter().map(|m| (m.0, m.2)).collect();
        if mitglieder.is_empty() {
            self.erledigt = self.truppe; // Kern 86: eine Truppe ohne Mitglieder ist fertig
            // Kern 73: auch wenn die ganze Gruppe mit der Welle stirbt (keiner wartet), lernt sie daraus
            if self.phase == Phase::Angriff && self.welle.is_some() {
                log.push(format!("gruppe tick {}: Welle tot - keiner wartet", tick));
                self.lernen(tick, &mut log);
                self.phase = Phase::Sammeln;
                self.welle = None;
                self.sammel_fest = None;
            }
            // Kern 62 (Lauf Rotkaeppchen: 1.588 Zeilen "Hauptziel 25 gefallen", jeden Takt, nachdem alle Mitglieder tot waren): ohne
            // Mitglieder gibt es kein Ziel - kommen neue, sucht die Gruppe von vorn
            if neu_waehlen {
                self.haupt = 0;
                self.jagd = 0;
            }
            return (Vec::new(), log);
        }
        let alle = mitglieder.clone();
        // Kern 117: Fernkaempfer - gemeinsam bleiben Mitglieder, Halt und sicher warten; Ziel und Stand je Mitglied
        if self.werte.fern > 0.0 {
            let (befehle, s) = Self::fern_takt(&mut self.heim, &mut self.gegeben, &mut self.fern_auftrag, &self.werte, karte, &lage, welt, self.spieler,
                                               &alle, tick, &mut log);
            self.erwartet_wege += s; // Kern 124
            return (befehle, log);
        }
        // Kern 69: wer am Sammelpunkt angekommen ist (None = noch kein fester Sammelpunkt)
        let mut angekommen: Option<HashSet<i32>> = None;
        // Kern 70: wer nicht da ist und neu_nach Takte nicht naeher kam (Lauf Kriegsfuerst Kern 69: alle 7 Speertraeger standen ab Takt ~1000
        // am ersten Wegpunkt (150, 126) bis zum Ende - die Pruefung "folgt der Kette" sah den Wegpunkt als Laufziel und schickte nichts neu)
        let mut festhaengend: HashSet<i32> = HashSet::new();
        let mut reserve: Vec<(i32, (i32, i32), f64)> = Vec::new();
        if self.phase == Phase::Angriff {
            if let Some(w) = &self.welle {
                let (drin, aus): (Vec<_>, Vec<_>) = alle.iter().copied().partition(|m| w.contains(&m.0));
                if drin.is_empty() {
                    log.push(format!("gruppe tick {}: Welle tot - die Gruppe sammelt neu ({} warten)", tick, aus.len()));
                    // Kern 73 (Lauf Rotkaeppchen Kern 72: viermal gingen 5-6 Sklaven los, der Plan sagte Ueberleben voraus, alle starben; Daniel
                    // 21:10 "machs diesmal wirklich richtig"): die ganze Welle ist tot - verloren hat sie ihr ganzes Leben, vorhergesagt war weniger.
                    // Die Gruppe rechnet ihr Feuer ab jetzt um genau dieses Verhaeltnis hoeher (gemessen im Lauf, je Art) und geht nicht mehr so
                    // klein los
                    self.lernen(tick, &mut log);
                    self.phase = Phase::Sammeln;
                    self.welle = None;
                    self.sammel_fest = None;
                    self.signatur.clear();
self.erzwungen = "Welle tot";
                    self.gegeben.clear();
                } else {
                    mitglieder = drin;
                    reserve = aus;
                }
            }
        } else if let Some(sf) = self.sammel_fest {
            let d = |p: (i32, i32), q: (i32, i32)| (p.0 - q.0).abs().max((p.1 - q.1).abs());
            if self.sammel_fuer != Some(sf) {
                self.sammel_fuer = Some(sf);
                self.naeher.clear();
                self.naeher_weg.clear();
                self.kandidaten = alle.iter().map(|m| m.0).collect();
            }
            let feinorte: HashMap<i32, (i16, i16)> = welt.einheiten.iter().map(|e| (e.nr, (e.feinx, e.feiny))).collect(); // Kern 147
            for m in &alle {
                // Kern 144 (Messlauf 134b Takt 456: die Speertraeger 215, 217 und 219 liefen ihren Weg - zuerst um ein Hindernis herum, weg
                // vom Sammelpunkt - und galten nach 50 Takten als festhaengend, weil die Luftlinie nicht kuerzer wurde): Fortschritt ist der
                // die Luftlinie ODER der Restweg entlang der gegebenen Wegpunkte kuerzer wird. Die Luftlinie allein uebersieht den Umweg, der
                // Restweg allein den, der geradewegs laeuft statt ueber seine Wegpunkte (Test perfektes_sammeln_welle_und_wartende_kern67).
                // Wird der Restweg durch einen neuen Plan um mehr als sammel_r laenger, zaehlt er von dort - die Uhr laeuft weiter (ein
                // laengerer Weg allein ist kein Fortschritt, sonst gaebe die Welle einen Festhaengenden nie auf)
                let a = d(m.1, sf);
                let mut fortschritt = self.naeher.get(&m.0).is_none_or(|(best, _)| a < *best);
                let best_luft = self.naeher.get(&m.0).map_or(a, |x| x.0.min(a));
                if let Some((k, _)) = self.gegeben.get(&m.0) {
                    let w = restweg(k, m.1, self.werte.sammel_r, sf);
                    match self.naeher_weg.get(&m.0).copied() {
                        Some(best) if w < best => {
                            self.naeher_weg.insert(m.0, w);
                            fortschritt = true;
                        }
                        Some(best) if w > best + self.werte.sammel_r => {
                            self.naeher_weg.insert(m.0, w);
                        }
                        None => {
                            self.naeher_weg.insert(m.0, w);
                        }
                        _ => {}
                    }
                }
                // Kern 145 (Messlauf 135 Takt 578: Speertraeger 214 lief waagerecht von (170, 103) nach (175, 103), sein Wegpunkt lag schraeg
                // unten - die Schachdistanz (groessere der beiden Richtungen) blieb 50 Takte gleich, Fehlalarm): wer seinen Ort aendert,
                // haengt nicht fest. Festhaengend ist nur, wer neu_nach Takte auf demselben Feld steht und nicht am Punkt ist
                // Kern 147 (Messlauf 136 Takt 2134 und 137 Takt 2203: Assassine 201 stieg einen Hang hinauf - 16, 40, 48, 40, 48 Takte je
                // Feld, das naechste haette 56 gebraucht, der Waechter hielt nach 50 ohne Feldwechsel; Daniel 22.11.2026 23:20 "Ja, so
                // bauen"): auch der Ort in Achtelfeldern (feinx/feiny des Spiels) zaehlt. Wer bergauf laeuft, aendert ihn alle paar Takte;
                // wer festhaengt, gar nicht. Kein Zeitmodell noetig, gilt fuer jede Art und jedes Gelaende
                // Gemerkt wird der Ort beim letzten Fortschritt; Fortschritt ist ein anderes Feld oder FEIN_FORTSCHRITT Achtelfelder Abstand
                // vom gemerkten Feinort - ein Zittern um ein Achtelfeld auf der Stelle zaehlt nicht (eigene Pruefung vor dem Bericht)
                let fein = feinorte.get(&m.0).copied().unwrap_or((0, 0));
                match self.ort_zuletzt.get(&m.0).copied() {
                    Some((feld, anker)) => {
                        let weit = (fein.0 as i32 - anker.0 as i32).abs().max((fein.1 as i32 - anker.1 as i32).abs());
                        if feld != m.1 || weit >= FEIN_FORTSCHRITT {
                            fortschritt = true;
                            self.ort_zuletzt.insert(m.0, (m.1, fein));
                        }
                    }
                    None => {
                        self.ort_zuletzt.insert(m.0, (m.1, fein));
                    }
                }
                let seit = if fortschritt { tick } else { self.naeher.get(&m.0).map_or(tick, |x| x.1) };
                self.naeher.insert(m.0, (best_luft, seit));
            }
            self.naeher.retain(|nr, _| alle.iter().any(|m| m.0 == *nr));
            self.naeher_weg.retain(|nr, _| alle.iter().any(|m| m.0 == *nr));
            self.ort_zuletzt.retain(|nr, _| alle.iter().any(|m| m.0 == *nr));
            let naehert = |nr: i32| self.naeher.get(&nr).is_some_and(|(_, t)| tick - t < self.werte.neu_nach);
            // Kern 83 (Daniel 22:02 "die einheiten sammeln sich zwar an einem punkt werden aber nie wieder zu diesem einen punkt zusammengefasst
            // ... bevor sie loslaufen muessen sie alle auf einem punkt sein"; Lauf Kern 82 Takt 6722: ein Sklave 7 Felder vom Punkt galt als
            // festhaengend, die Welle ging mit 2): da ist, wer hoechstens dicht_r Felder vom Punkt steht - der Umkreis, den die Menge bei der
            // gemessenen Dichte braucht (ersetzt die Kette von Nachbarfeldern aus Kern 69). Wer nicht da ist, bekommt immer wieder den Lauf auf
            // den Punkt; geplant und gewartet wird mit allen Kandidaten - zurueck bleibt nur, wer nach aufgeben_nach neuen Wegen nicht kam
            let r_dicht = Rechner::<K>::dicht_r(&self.werte, self.kandidaten.len().max(1));
            let da: HashSet<i32> = alle.iter().filter(|m| d(m.1, sf) <= r_dicht).map(|m| m.0).collect();
            let warten = self.werte.aufgeben_nach.max(1) * self.werte.neu_nach;
            let aufgegeben = |nr: i32| self.naeher.get(&nr).is_some_and(|(_, t)| tick - t >= warten);
            let laufen: Vec<_> = alle
                .iter()
                .copied()
                .filter(|m| da.contains(&m.0) || (self.kandidaten.contains(&m.0) && !aufgegeben(m.0)))
                .collect();
            if !laufen.is_empty() {
                mitglieder = laufen;
            }
            festhaengend = alle.iter().filter(|m| !da.contains(&m.0) && !naehert(m.0)).map(|m| m.0).collect();
            angekommen = Some(da);
        }
        if neu_waehlen && tick < self.ruhe_bis {
            return (Vec::new(), log); // Kern 60: die Gruppe ruht am Rueckzugsort, neu gesucht wird ab ruhe_bis
        }
        if neu_waehlen {
            let n = mitglieder.len() as i32;
            let mitte = (mitglieder.iter().map(|m| m.1 .0).sum::<i32>() / n, mitglieder.iter().map(|m| m.1 .1).sum::<i32>() / n);
            let leben: f64 = mitglieder.iter().map(|m| m.2).sum();
            let mut r = Rechner::neu(karte, &self.werte, &lage, self.spieler);
            self.plan = None;
            let _ = (mitte, leben);
            // Kern 60: Ziele sind die erreichbaren Schuetzen und die feindlichen Gebaeude mit Wert (Probe 59: der Pennerhof war Folgeziel)
            let mut ziele: Vec<Ziel> = lage
                .schuetzen
                .iter()
                .filter(|s| s.erreichbar && karte.erreichbar(self.spieler, mitte, s.ort))
                .filter(|s| !self.werte.kein_schuetzenziel || s.typ == self.werte.lord) // Kern 72: durchspammen
                .map(|s| Ziel::Einheit(s.nr))
                .collect();
            ziele.extend(
                welt.gebaeude
                    .iter()
                    .filter(|g| g.besitzer as i32 != self.spieler && g.besitzer > 0 && g.leben > 0 && g.typ > 0)
                    .filter(|g| !self.werte.kein_folgeziel.contains(&(g.typ as i32)) && lage.haeuser.contains_key(&g.nr))
                    .filter(|g| self.werte.wert_gebaeude.get(&(g.typ as i32)).is_some_and(|w| *w > 0.0))
                    .map(|g| Ziel::Gebaeude(g.nr)),
            );
            let (best, ohne) = r.folge_danach(&mitglieder, &ziele);
            match best {
                Some(p) => {
                    let w = r.wert(&p, mitglieder.iter().map(|m| m.2).fold(1.0, f64::max));
                    log.push(format!("gruppe tick {}: naechste Folge {:?} - Wert {:.0} gegen {:.0} ohne ({} Ziele geprueft)", tick, p.folge, w, ohne,
                                     ziele.len()));
                    match p.folge[0] {
                        Ziel::Einheit(nr) => self.jagd = nr,
                        Ziel::Gebaeude(nr) => {
                            self.jagd = 0;
                            self.haupt = nr;
                        }
                    }
                    self.ruhe_bis = -1;
                }
                None => {
                    // nichts lohnt sich: zurueck an den Sammelpunkt vom Losgehen (dort war kein Feuer) - Probe 59: die Gruppe blieb im Feuer
                    // am gefallenen Kornspeicher stehen. Neu gesucht wird nach neu_nach Takten
                    self.jagd = 0;
                    self.haupt = 0;
                    self.ruhe_bis = tick + self.werte.neu_nach;
                    // Kern 67: nach dem Rueckzug sammelt die ganze Gruppe neu (Welle und Wartende zusammen)
                    self.phase = Phase::Sammeln;
                    self.welle = None;
                    self.sammel_fest = None;
                    log.push(format!("gruppe tick {}: kein lohnendes Ziel ({} geprueft, ohne {:.0}) - zurueck nach {:?}", tick, ziele.len(), ohne,
                                     self.heim));
                    // Kern 64/80/115: um das Feuer herum zum sicheren Ort, wer weit weg ist oder in Gefahr steht
                    // Kern 124: ohne Ziel gilt kein alter Plan mehr - der Verlust zaehlt ab hier gegen den Schaden des Rueckzugs
                    if self.plan.take().is_some() {
                        self.verlust_plan = 0.0;
                        self.erwartet_wege = 0.0;
                    }
                    let (befehle, s) = Self::sicher_warten(&mut self.heim, &mut self.gegeben, &self.werte, &mut r, &alle, tick, &mut log);
                    self.erwartet_wege += s;
                    return (befehle, log);
                }
            }
        }
        // Kern 162 (Daniel 24.11.2026 22:08 "man kann den lord kille auch ohne den kornespiecher zu zerstören", 22:09 "am ende ist den lord
        // killen das wichtigste im ganzen spiel weil wir uns dadurch auf die anderen lords konzentrieren und das spiel beenden", 22:13 "das
        // regelmäßige abfragen kannst du gerne machen solange es nicht zu viel lagged"): Versuch 5 - 134 Assassinen sammelten fuer den
        // Kornspeicher, der Lord (38.527 Leben, 1 Schleuderer in 25 Feldern) stand nie zur Wahl, weil er nur als Folge NACH dem Hauptziel
        // geprueft wurde. Jetzt rechnet die Gruppe alle LORD_PRUEF Takte jeden erreichbaren feindlichen Lord mit der vollen Simulation (Weg mit
        // jedem Schuetzen und seinem Schussfeld, Gegenwehr, Ueberleben) - ohne den Lohnt-Vergleich von folge_danach. Faellt er und lebt die
        // Gruppe, jagt sie ihn sofort, vor jedem Hauptziel. Die Rechenzeit steht in der Zeile (Messung gegen Ruckeln).
        // Kern 165 (Daniel 24.11.2026 22:24 "so schnell kann er sonst wahrscheinlich keine abwehr ausbilden und wenn unsere assassinen
        // schon so nahe dran sind koennen sie wahrscheinlich schneller reagieren"): solange ein Feind auf uns zukommt oder an unseren
        // Gebaeuden steht (lage.bedrohung, Kern 120/164), ruht die Lord-Jagd - die Mitglieder werden frei fuer die Abwehr-Truppen des
        // Verteilers; ist die Bedrohung weg, prueft die naechste Lord-Pruefung wieder
        let lord_gejagt = self.jagd != 0 && self.werte.lord != 0
            && lage.schuetzen.iter().any(|s| s.nr == self.jagd && s.typ == self.werte.lord);
        // Kern 170 (Versuch 6/7, 24.11.2026: Takt 59753-78345 KEINE einzige Lord-Pruefung - irgendein Gebaeude war immer bedroht, Kern 165
        // verschob die Pruefung jedes Mal. Daniel 23:36 "Wenn erwartet wird dass wir gewinnen sollten SamurAI direkt auf den Lord gehen",
        // 23:38 "Ja, so umbauen"): die Lord-Jagd ruht nur noch, wenn ein Feind an UNSEREM Lord steht (lord_feinde, Kern 168); eine Bedrohung
        // unserer Gebaeude haelt sie nicht mehr auf
        let am_eigenen_lord = lord_feinde(welt, &self.werte, self.spieler);
        if !self.abwehr && !am_eigenen_lord.is_empty() {
            if lord_gejagt {
                log.push(format!("gruppe tick {}: LORD-JAGD RUHT - {} Feinde an unserem Lord: Lord-Schutz zuerst (Kern 170)",
                                 tick, am_eigenen_lord.len()));
                self.jagd = 0;
                self.signatur.clear();
            }
            self.lord_pruef_ab = tick + LORD_PRUEF;
        }
        if self.werte.lord != 0 && !self.abwehr && tick >= self.lord_pruef_ab && !mitglieder.is_empty() {
            self.lord_pruef_ab = tick + LORD_PRUEF;
            let lords: Vec<i32> = lage.schuetzen.iter().filter(|s| s.typ == self.werte.lord && s.erreichbar).map(|s| s.nr).collect();
            if !lords.is_empty() && !lords.contains(&self.jagd) {
                let t0 = std::time::Instant::now();
                let leben: f64 = mitglieder.iter().map(|m| m.2).sum();
                let mut r = Rechner::neu(karte, &self.werte, &lage, self.spieler);
                let mut bester: Option<(i32, Plan)> = None;
                for &nr in &lords {
                    // Kern 172: Durchbruch-Gebaeude zwischen Gruppe und diesem Lord
                    let n_m = mitglieder.len().max(1) as i32;
                    let mitte = (mitglieder.iter().map(|m| m.1 .0).sum::<i32>() / n_m, mitglieder.iter().map(|m| m.1 .1).sum::<i32>() / n_m);
                    if let Some(lo) = lage.schuetzen.iter().find(|s| s.nr == nr).map(|s| s.ort) {
                        r.durchbruch = durchbruch_kandidaten(welt, self.spieler, mitte, lo);
                    }
                    // der Planer, mit dem die Gruppe jedes Ziel plant: Weg mit Schuetzen und Schussfeldern, Gegenwehr am Ziel, Rest-Leben
                    if let Some(p) = r.planen_ziel(&mitglieder, Ziel::Einheit(nr)).into_iter().next() {
                        if p.fall.is_some() && p.rest > 0.0 && bester.as_ref().is_none_or(|(_, b)| p.fall < b.fall) {
                            bester = Some((nr, p));
                        }
                    }
                }
                let us = t0.elapsed().as_micros();
                match bester {
                    Some((nr, p)) => {
                        log.push(format!("gruppe tick {}: LORD ZUERST - Lord {} faellt nach {:.0} Takten, Gruppe behaelt {:.0} von {:.0} Leben ({} us)",
                                         tick, nr, p.fall.unwrap_or(0.0), p.rest, leben, us));
                        self.jagd = nr;
                        self.ruhe_bis = -1;
                        self.signatur.clear();
                    }
                    None => log.push(format!("gruppe tick {}: Lord-Pruefung: in keinem Plan faellt einer von {} Lords und die Gruppe lebt ({} Mitglieder, {} us)",
                                             tick, lords.len(), mitglieder.len(), us)),
                }
            }
        }
        let haupt_z = if self.jagd != 0 { Ziel::Einheit(self.jagd) } else { Ziel::Gebaeude(self.haupt) };
        // neu rechnen, wenn: Hauptziel, Mitglieder oder die Menge der Schuetzen anders sind, oder ein Schuetze seit dem letzten Plan mehr als
        // neu_ab_feldern gezogen ist (Startwert - sonst rechnete jedes Zucken eines Schuetzen den ganzen Plan neu)
        let mut sig: Vec<i64> = vec![if self.jagd != 0 { -(self.jagd as i64) } else { self.haupt as i64 }];
        sig.extend(mitglieder.iter().map(|m| m.0 as i64));
        sig.push(-1);
        let mut sch: Vec<i64> = lage.schuetzen.iter().map(|s| s.nr as i64).collect();
        sch.sort_unstable();
        sig.extend(sch);
        // Kern 90 (Lauf Rotkaeppchen Kern 89, Daniel 23:07 "Speertraeger sterben weil sie ein ziel haben aber dann nicht mehr ausweichen auf
        // der strecke obwohl assassinen sie angreifen wollen"): die Gruppe plante nur neu, wenn Schuetzen kamen, gingen oder zogen - nicht,
        // wenn feindliche Nahkaempfer auf sie zuliefen. Jetzt zaehlen auch die Nahkaempfer in der Naehe (2 x nah_reichweite um ein Mitglied):
        // kommt einer dazu oder zieht er mehr als neu_ab_feldern, wird im selben Takt neu geplant - der Weg weicht ihm aus (Kosten seit Kern 83)
        // Kern 94: je Art ihre Reichweite (Arbeiter 3 statt 25) - sonst plante jede Gruppe neu, sobald ein Arbeiter 8 Felder ging
        let nah: Vec<Schuetze> = lage
            .nah
            .iter()
            .copied()
            // Kern 151 (Messlauf 141: 113 von 206 Plaenen kamen von "Nahkaempfer in der Naehe", bei Takt 2729 stand im Umkreis nur Arbeiter
            // 240 auf seinem Arbeitsweg; Daniel 23.11.2026 20:41 "Ja, so bauen" auf "Soll bei Arbeitern nur noch neu geplant werden, wenn
            // sich ihr gelesener Weg aendert?"): ein Arbeiter mit gelesenem Wegplan steht schon im Plan (Kern 149) - seine Schritte loesen
            // keinen neuen Plan aus. Neu geplant wird, wenn sein Weg ein anderes Ende bekommt (unten, "Arbeiter auf dem Weg"), wenn er
            // stehen bleibt (kein Wegplan mehr) oder wieder losgeht
            .filter(|e| !lage.wege.get(&e.nr).is_some_and(|f| !f.is_empty()))
            .filter(|e| {
                let weit = (2.0 * self.werte.nah_r.get(&e.typ).copied().unwrap_or(self.werte.nah_reichweite)) as i32;
                weit > 0 && mitglieder.iter().any(|m| (m.1 .0 - e.ort.0).abs().max((m.1 .1 - e.ort.1).abs()) <= weit)
            })
            .collect();
        let mut nah_nr: Vec<i64> = nah.iter().map(|e| e.nr as i64).collect();
        nah_nr.sort_unstable();
        sig.push(-2);
        sig.extend(nah_nr);
        // Kern 113 (Daniel 22.11.2026 16:07 "ODER unterstuetzung kommt dazu egal ob auf unserer oder der Seite des gegners"): eigene Kaempfer
        // ausserhalb der Gruppe in nah_reichweite eines Mitglieds - kommt einer dazu oder geht er, plant die Gruppe neu (feindliche Schuetzen
        // und Nahkaempfer stehen schon oben in der Signatur)
        // Kern 142 (Lauf 133: 1.170 von 1.758 Plaenen ergaben dasselbe wie der Plan davor, 1.069 davon ohne sichtbaren Ausloeser; Daniel
        // 22.11.2026 21:49 "ja mach"): der Ausloeser ist genau das, was der Plan benutzt - Helfer zaehlen in simulieren nur im Umkreis
        // sammel_r um den Stand (dort teilen sie das Feuer). Vorher loeste jede eigene Einheit im Umkreis nah_reichweite (25 Felder) um
        // irgendein Mitglied einen neuen Plan aus, der dasselbe ergab
        let z = self.werte.zelle;
        let staende: Vec<(i32, i32)> = self
            .plan
            .as_ref()
            .map(|p| p.schritte.iter().filter(|s| s.zellen.len() >= 2).map(|s| { let c = s.zellen[s.zellen.len() - 2]; (c.0 * z + z / 2, c.1 * z + z / 2) }).collect())
            .unwrap_or_default();
        let eigen: HashSet<i32> = alle.iter().map(|m| m.0).collect(); // die eigene Reserve ist keine Unterstuetzung
        let mut hilfe: Vec<i64> = lage
            .eigene
            .iter()
            .filter(|(nr, o)| !eigen.contains(nr) && staende.iter().any(|st| (st.0 - o.0).abs().max((st.1 - o.1).abs()) <= self.werte.sammel_r))
            .map(|(nr, _)| *nr as i64)
            .collect();
        hilfe.sort_unstable();
        sig.push(-3);
        sig.extend(hilfe);
        // Kern 127 (Lauf 126 Takt 6595-6664: die Bogenschuetzen rueckten 1-2 Felder an die Sichtgrenze heran - unter neu_ab_feldern, kein neuer
        // Plan): eine unsichtbare Gruppe plant neu, sobald ein Melder bis ein Feld vor die Sichtgrenze eines Mitglieds kommt oder sie verlaesst
        // (wie Kern 107 bei Nahkaempfern: Reichweite + 1)
        if self.werte.sicht > 0.0 {
            let grenze = (self.werte.sicht * 8.0).round() as i32 + 8; // ein Feld vor der Sichtgrenze (Feinmass, abstand_fein)
            let nah_sicht = mitglieder.iter().any(|mm| lage.melder.iter().any(|m| abstand_fein(*m, mm.1) <= grenze));
            sig.push(-4);
            sig.push(nah_sicht as i64);
        }
        // Kern 127: beginnt oder endet der Beschuss eines Mitglieds (ein Schuetze zielt auf es), wird im selben Takt neu bewertet.
        // Kern 142: nur fuer unsichtbare Gruppen (sicht > 0) - nur dort benutzt der Plan, wer schon schiesst (quellen_von); bei sichtbaren
        // (Speertraeger: sicht 0) ergab jeder Zielwechsel eines Schuetzen einen neuen Plan mit demselben Ergebnis
        sig.push(-5);
        if self.werte.sicht > 0.0 {
            let ziel_auf_uns: HashSet<i32> = mitglieder.iter().map(|m| m.0).collect();
            let mut schiesst: Vec<i64> = welt
                .einheiten
                .iter()
                .filter(|e| lage.beschiesst.contains(&e.nr) && ziel_auf_uns.contains(&(e.zieleinheit as i32)))
                .map(|e| e.nr as i64)
                .collect();
            schiesst.sort_unstable();
            sig.extend(schiesst);
        }
        // Kern 130 (Lauf 129 Takt 4232-4336: Speertraeger 216 schlug auf Ochsenkarren 88 ein, daneben fing Ochsenkarren 83 Feuer - er stand
        // 104 Takte im Brand und verlor 7.800 Leben, weil kein neuer Plan kam): erreicht ein Brand ein Mitglied oder gibt es es frei, wird im
        // selben Takt neu geplant - der Plan rechnet den Brand an der Arbeitsstelle mit und waehlt eine Seite ohne Feuer
        let r_brand = Rechner::neu(karte, &self.werte, &lage, self.spieler);
        let mut im_feuer: Vec<i64> = mitglieder.iter().filter(|m| r_brand.brand_an(m.1) > 0.0).map(|m| m.0 as i64).collect();
        im_feuer.sort_unstable();
        sig.push(-6);
        sig.extend(im_feuer);
        let gezogen = lage.schuetzen.iter().chain(nah.iter()).find(|s| {
            self.plan_orte.get(&s.nr).is_some_and(|o| (o.0 - s.ort.0).abs().max((o.1 - s.ort.1).abs()) > self.werte.neu_ab_feldern)
        });
        if let Some(s) = gezogen {
            log.push(format!("gruppe tick {}: {} {} ist von {:?} nach {:?} gezogen", tick, if nah.iter().any(|e| e.nr == s.nr) { "Nahkaempfer" } else { "Schuetze" },
                             s.nr, self.plan_orte[&s.nr], s.ort));
        }
        // Kern 107 (Lauf Rotkaeppchen Kern 106 mit neuen Werten, Takt 2622: Steinmetz 262 stand beim letzten Plan (Takt 2532) 9 Felder von
        // Speertraeger 218, ausser seiner Reichweite 5, und lief dann 6 Felder heran - unter neu_ab_feldern 8, also kein neuer Plan; er schlug
        // zu, der Plan sagte 0): ein Nahkaempfer, der seit dem Plan in die Reichweite (+1 Feld) eines Mitglieds kam, plant neu
        let in_r = |o: (i32, i32), e: &Schuetze| {
            let r = self.werte.nah_r.get(&e.typ).copied().unwrap_or(self.werte.nah_reichweite) + 1.0;
            mitglieder.iter().any(|m| in_fein(r, o, m.1)) // Kern 128
        };
        let kommt = nah.iter().find(|e| self.plan_orte.get(&e.nr).is_some_and(|o| !in_r(*o, e) && in_r(e.ort, e)));
        // Kern 149: ein Arbeiter, dessen Wegplan durch die Reichweite eines Mitglieds fuehrt und beim letzten Plan noch nicht dorthin
        // fuehrte (neues Laufziel, neues Gebaeude des Gegners) - neu planen, bevor er da ist
        // Kern 151 (Messlauf 141: Arbeiter 240, 241, 240 loesten im Wechsel aus, weil nur gemerkt wurde, wer gerade in Reichweite fuehrt):
        // gemerkt wird je Arbeiter das Ende seines Wegplans beim letzten Plan - derselbe Weg loest nie zweimal aus
        let mut auf_weg: Vec<i32> = lage
            .nah
            .iter()
            .filter(|e| {
                let r = self.werte.nah_r.get(&e.typ).copied().unwrap_or(self.werte.nah_reichweite);
                lage.wege.get(&e.nr).is_some_and(|f| f.iter().any(|p| mitglieder.iter().any(|m| in_fein(r, *p, m.1))))
            })
            .map(|e| e.nr)
            .collect();
        auf_weg.sort_unstable();
        // Kern 152: ein neuer Weg ist ein anderes Laufziel des Spiels - nicht das errechnete Ende (das wechselte in Messlauf 142 zweimal je Feld)
        let weg_ende = |nr: i32| lage.wegziel.get(&nr).copied();
        let weg_neu = auf_weg.iter().copied().find(|nr| self.plan_wege.get(nr).copied() != weg_ende(*nr));
        if let Some(nr) = weg_neu {
            log.push(format!("gruppe tick {}: Arbeiter {} ist auf dem Weg in die Reichweite eines Mitglieds", tick, nr));
        }
        if let Some(e) = kommt {
            log.push(format!("gruppe tick {}: Nahkaempfer {} kommt in Reichweite ({:?} -> {:?})", tick, e.nr, self.plan_orte[&e.nr], e.ort));
        }
        let mut neu_geplant = false; // Kern 125: die Reserve rechnet ihren Restweg dann neu in die Vorhersage
        if sig != self.signatur || self.plan.is_none() || gezogen.is_some() || kommt.is_some() || weg_neu.is_some() {
            // Kern 142: jeder neue Plan nennt seinen Grund (vorher blieb er im Protokoll unsichtbar)
            let mut gruende = sig_grund(&self.signatur, &sig);
            if self.signatur.is_empty() && !self.erzwungen.is_empty() {
                gruende = vec![self.erzwungen]; // Kern 144: die Stelle, die den Plan erzwungen hat
            }
            self.erzwungen = "";
            if self.plan.is_none() {
                gruende.push("kein Plan");
            }
            if gezogen.is_some() {
                gruende.push("Feind gezogen");
            }
            if kommt.is_some() {
                gruende.push("Nahkaempfer in Reichweite");
            }
            if weg_neu.is_some() {
                gruende.push("Arbeiter auf dem Weg");
            }
            self.plan_wege = lage.nah.iter().filter_map(|e| weg_ende(e.nr).map(|z| (e.nr, z))).collect();
            log.push(format!("gruppe tick {}: neu planen - Grund: {}", tick, gruende.join(", ")));
            // Kern 153, nur Messung (Messlauf 143 Takt 2427-2483: acht Plaene "Nahkaempfer in der Naehe" in Paaren, die Spur zeigte keine
            // Einheit, die sich an diesen Takten aenderte; Daniel 23.11.2026 21:41 "Ja, bauen und messen"): wer kam in die Menge, wer
            // verliess sie - mit Art, Ort, Abstand zum naechsten Mitglied und ob das Spiel ihm gerade einen Wegplan gibt
            let abstand = |o: (i32, i32)| mitglieder.iter().map(|m| (m.1 .0 - o.0).abs().max((m.1 .1 - o.1).abs())).min().unwrap_or(-1);
            let hat_weg = |nr: i32| if lage.wege.get(&nr).is_some_and(|f| !f.is_empty()) { "ja" } else { "nein" };
            let jetzt: HashMap<i32, (i32, (i32, i32))> = nah.iter().map(|e| (e.nr, (e.typ, e.ort))).collect();
            let mut dazu: Vec<String> = jetzt
                .iter()
                .filter(|(nr, _)| !self.plan_nah.contains_key(nr))
                .map(|(nr, (typ, ort))| format!("{} (Art {}, {:?}, {} Felder, Wegplan {})", nr, typ, ort, abstand(*ort), hat_weg(*nr)))
                .collect();
            let mut weg: Vec<String> = self
                .plan_nah
                .iter()
                .filter(|(nr, _)| !jetzt.contains_key(nr))
                .map(|(nr, (typ, alt))| match lage.nah.iter().find(|e| e.nr == *nr) {
                    Some(e) => format!("{} (Art {}, {:?} -> {:?}, {} Felder, Wegplan {})", nr, typ, alt, e.ort, abstand(e.ort), hat_weg(*nr)),
                    None => format!("{} (Art {}, zuletzt {:?}, nicht mehr in der Lage - tot oder nicht sichtbar)", nr, typ, alt),
                })
                .collect();
            dazu.sort();
            weg.sort();
            if !dazu.is_empty() || !weg.is_empty() {
                log.push(format!("gruppe tick {}: Menge Nahkaempfer - dazu: [{}]; weg: [{}]", tick, dazu.join(", "), weg.join(", ")));
            }
            self.plan_nah = jetzt;
            // Kern 151, Waechter PLAN FLATTERT: zu viele Plaene derselben Gruppe in kurzer Zeit - Halt mit den letzten Gruenden
            let (fl_n, fl_t) = self.werte.flattern;
            if fl_n > 0 {
                self.plan_zeiten.retain(|(t, _)| tick - *t < fl_t);
                self.plan_zeiten.push((tick, gruende.join(", ")));
                if self.plan_zeiten.len() as i32 >= fl_n && self.werte.halt && self.halt_grund.is_none() {
                    let mut zahl: Vec<(String, usize)> = Vec::new();
                    for (_, g) in &self.plan_zeiten {
                        match zahl.iter_mut().find(|(n, _)| n == g) {
                            Some(z) => z.1 += 1,
                            None => zahl.push((g.clone(), 1)),
                        }
                    }
                    zahl.sort_by(|a, b| b.1.cmp(&a.1));
                    let text: Vec<String> = zahl.iter().map(|(g, n)| format!("{} x {}", n, g)).collect();
                    self.halt_grund = Some(format!("PLAN FLATTERT {} Plaene in {} Takten (seit Takt {}): {}", self.plan_zeiten.len(), fl_t,
                                                   self.plan_zeiten[0].0, text.join("; ")));
                    self.plan_zeiten.clear();
                }
            }
            self.plan_orte = lage.schuetzen.iter().chain(nah.iter()).map(|s| (s.nr, s.ort)).collect();
            let t0 = std::time::Instant::now();
            let mut r = Rechner::neu(karte, &self.werte, &lage, self.spieler);
            // Kern 172: gegen einen Lord prueft der Plan auch den Durchbruch durch Gebaeude
            if let Ziel::Einheit(z_nr) = haupt_z {
                if let Some(lo) = lage.schuetzen.iter().find(|s| s.nr == z_nr && self.werte.lord != 0 && s.typ == self.werte.lord).map(|s| s.ort) {
                    let n_m = mitglieder.len().max(1) as i32;
                    let mitte = (mitglieder.iter().map(|m| m.1 .0).sum::<i32>() / n_m, mitglieder.iter().map(|m| m.1 .1).sum::<i32>() / n_m);
                    r.durchbruch = durchbruch_kandidaten(welt, self.spieler, mitte, lo);
                }
            }
            let plaene = r.planen_ziel(&mitglieder, haupt_z);
            let us = t0.elapsed().as_micros();
            self.signatur = sig;
            if let Some(best) = plaene.into_iter().next() {
                self.plan_gen = self.plan_gen.wrapping_add(1); // Kern 157
                log.push(format!("gruppe tick {}: Plan neu ({} Mitglieder, {} Schuetzen, {} Feuerwerte, {} us): {}", tick, mitglieder.len(),
                                 lage.schuetzen.len(), r.zaehler_feuer, us, best.text()));
                let vorher = self.plan.as_ref().map(|p| p.folge.clone());
                // Kern 96 (Lauf Rotkaeppchen Kern 95, Takt 3524-3823: Truppe 22 mit 4 Speertraegern - gebildet, weil ohne Verlust - plante nach dem
                // Auftauchen einer Assassine "3 von 4 tot" und machte weiter; Speertraeger 217 starb): eine Truppe gibt auf, sobald ihr Plan Tote
                // vorhersagt - dieselbe Bedingung, unter der der Verteiler sie bildete. Ihre Mitglieder fuehrt wieder die Hauptgruppe (Sammeln)
                let n_jetzt = mitglieder.len() as i32;
                let danach = best.schritte.iter().map(|s| s.n_danach).min().unwrap_or(0);
                // Kern 166 (Daniel 22:30 Verluste erlaubt): aufgeben nur, wenn das Ziel laut Plan nicht faellt - und nie, solange der Feind unseren
                // Lord bedroht (bis LORD_SCHUTZ_R Felder): dann "egal ob alle einheiten sterben hauptsache der lord ueberlebt"
                let ort_jagd = welt.einheiten.iter().find(|e| e.nr == self.jagd).map(|e| (e.x, e.y));
                let lord_schutz = self.abwehr && self.werte.lord != 0 && ort_jagd.is_some_and(|o| welt.einheiten.iter().any(|e| {
                    e.besitzer as i32 == self.spieler && e.typ as i32 == self.werte.lord && e.leben > 0
                        && (e.x - o.0).abs().max((e.y - o.1).abs()) <= LORD_SCHUTZ_R
                }));
                let _ = danach;
                if self.truppe && best.fall.is_none() && !lord_schutz {
                    log.push(format!("gruppe tick {}: Truppe gibt auf - der Plan sagt {} von {} tot: {}", tick, n_jetzt - danach.max(0), n_jetzt, best.text()));
                    self.erledigt = true;
                    self.aufgegeben = true;
                    self.plan = Some(best);
                    return (Vec::new(), log);
                }
                if self.phase == Phase::Angriff && best.fall.is_none() {
                    // Kern 87 (Lauf Rotkaeppchen Kern 86, Takt 11584: 6 Speertraeger/Sklaven fast an Gebaeude 23 neben dem Kornspeicher drehten
                    // um, durch dasselbe Feuer zurueck; Daniel 22:41 "20 sklaven nach vorn und sind dann aber wieder direkt zurueck obwohl sie
                    // schon fast am kornspeicher waren"): wer naeher am Ziel ist als am Rueckzugsort, kaempft sich durch - der Weg zurueck fuehrt
                    // durch mehr Feuer als der Rest nach vorn. Zurueck geht es nur aus der ersten Haelfte des Weges
                    let n = mitglieder.len().max(1) as i32;
                    let mitte = (mitglieder.iter().map(|m| m.1 .0).sum::<i32>() / n, mitglieder.iter().map(|m| m.1 .1).sum::<i32>() / n);
                    let d = |a: (i32, i32), b: (i32, i32)| (a.0 - b.0).abs().max((a.1 - b.1).abs());
                    let zo = best.folge.first().and_then(|z| r.ort(*z));
                    // Kern 91 (Lauf Rotkaeppchen Kern 90, Takt 3228-3726: ein Speertraeger 1 Feld vor Kornspeicher 19, Plan: 282159 Schaden bei 9910
                    // Leben - er "kaempfte sich durch" und starb, Daniel 23:09 "das hat offensichtlich nicht geklappt"): durch nur, wenn die Gruppe
                    // vor ihrem Tod mindestens die Haelfte der Arbeit schafft (Leben / vorhergesagter Schaden des Schritts); sonst weicht sie aus
                    let leben: f64 = mitglieder.iter().map(|m| m.2).sum();
                    let schaden = best.schritte.first().map_or(f64::INFINITY, |s| s.schaden).max(1.0);
                    let anteil = leben / schaden;
                    match (zo, self.heim) {
                        (Some(z), Some(h)) if d(mitte, z) < d(mitte, h) && anteil >= 0.5 => {
                            log.push(format!("gruppe tick {}: kein Plan mit lebender Gruppe - aber naeher am Ziel ({} Felder) als am Rueckzugsort ({}                                               Felder) und schafft vorher {:.0} % der Arbeit: kaempft sich durch", tick, d(mitte, z), d(mitte, h),
                                             100.0 * anteil.min(1.0)));
                        }
                        _ => {
                            // ueberlebt keinen Plan mehr: zurueck an den Sammelpunkt und auf mehr warten
                            self.phase = Phase::Sammeln;
                            self.welle = None;
                            log.push(format!("gruppe tick {}: kein Plan mit lebender Gruppe - zurueck sammeln (schaffte vor dem Tod {:.0} % der Arbeit)", tick,
                                             100.0 * anteil.min(1.0)));
                        }
                    }
                }
                if vorher.as_ref() != Some(&best.folge) {
                    self.gegeben.clear();
                    self.sammel_fest = None;
                }
                // Probe 49: der Plan fuehrte spaeter links herum (Sammelpunkt (174, 250)), die Befehle gingen weiter nach (258, 262).
                // Der feste Sammelpunkt bleibt nur, solange er auf dem ersten Weg des neuen Plans liegt
                if let (Some(sf), Some(s0)) = (self.sammel_fest, best.schritte.first()) {
                    let z = self.werte.zelle;
                    let auf_weg = s0.zellen.iter().any(|c| {
                        let m = (c.0 * z + z / 2, c.1 * z + z / 2);
                        (m.0 - sf.0).abs().max((m.1 - sf.1).abs()) <= self.werte.sammel_r
                    });
                    if !auf_weg {
                        log.push(format!("gruppe tick {}: Sammelpunkt {:?} liegt nicht auf dem neuen Weg - neu {:?}", tick, sf, best.sammel));
                        self.sammel_fest = None;
                        self.gegeben.clear();
                    }
                }
                if self.plan.as_ref().map(|p| &p.folge) != Some(&best.folge) {
                    self.schaden_gemeldet.clear(); // Kern 92: je Plan einmal
                }
                // Kern 106 (Lauf Rotkaeppchen Kern 105, Takt 3226: Speertraeger 219 im geplanten Kampf an Gebaeude 81, der Plan von Takt 3225
                // sagte 3701 - gezaehlt waren 4160 seit dem ersten Plan fuer dieses Ziel): jeder neue Plan sagt den Rest voraus, also zaehlt
                // der Verlust ab jedem neuen Plan
                self.verlust_plan = 0.0;
                self.erwartet_wege = 0.0; // Kern 124
                neu_geplant = true;
                self.plan = Some(best);
            } else {
                log.push(format!("gruppe tick {}: kein Plan ({} us)", tick, us));
                if self.plan.take().is_some() {
                    self.verlust_plan = 0.0; // Kern 124
                    self.erwartet_wege = 0.0;
                }
                // Kern 115: ohne Plan fuer das Ziel bleibt der Plan "sicher warten"
                let (befehle, s) = Self::sicher_warten(&mut self.heim, &mut self.gegeben, &self.werte, &mut r, &alle, tick, &mut log);
                self.erwartet_wege += s;
                return (befehle, log);
            }
        }
        let plan = self.plan.as_ref().unwrap();
        let mut r = Rechner::neu(karte, &self.werte, &lage, self.spieler);
        let mut befehle = Vec::new();
        let mut reserve_zwang: HashSet<i32> = HashSet::new(); // Kern 125
        if self.phase == Phase::Sammeln && plan.fall.is_none() && self.jagd == 0 && self.haupt != 0 {
            // Kern 73 (Lauf Rotkaeppchen Kern 72: die Assassinen warteten von Takt 11552 bis 20117 am Sammelpunkt, weil kein Plan fuer den
            // Kornspeicher mit ihrer Zahl ueberlebbar war; Daniel 21:10 "die assassinen standen da fuer eine ewigkeit"): ist das Hauptziel fuer
            // diese Gruppe nicht zu schaffen, gilt es fuer sie als erledigt - im naechsten Takt sucht sie das beste Ziel, das sie schafft
            // (folge_danach: Gebaeude mit Wert und der Lord, nur mit lebender Gruppe), sonst Rueckzug und neu nach neu_nach Takten
            log.push(format!("gruppe tick {}: kein ueberlebbarer Plan fuer Hauptziel {} mit {} Mitgliedern - sucht ein anderes Ziel", tick, self.haupt,
                             mitglieder.len()));
            // Kern 130: bis ein neues Ziel kommt, warten alle sicher - wer im Brand oder in Gefahr steht, geht sofort heraus (sicher_warten
            // verlegt auch einen brennenden Rueckzugsort); vorher kam in diesem Takt kein Befehl und wer im Feuer stand, blieb stehen
            let (befehle, s) = Self::sicher_warten(&mut self.heim, &mut self.gegeben, &self.werte, &mut r, &alle, tick, &mut log);
            self.erwartet_wege += s;
            if self.truppe {
                self.erledigt = true; // Kern 86: die Truppe schafft ihr Ziel nicht mehr - ihre Mitglieder verteilt der Kern neu
                return (befehle, log);
            }
            self.haupt = 0;
            self.sammel_fest = None;
            self.signatur.clear();
self.erzwungen = "Ziel aufgegeben";
            return (befehle, log);
        }
        if self.phase == Phase::Sammeln {
            // Kern 73: der feste Sammelpunkt wird jeden Takt geprueft - taucht ein Feind in seiner Naehe auf (Lauf Kern 72: Sammelpunkt
            // (246, 238) neben dem Steinbruch, festgelegt bei Takt 636, bevor die Steinmetze kamen), gilt er nicht mehr
            // Kern 74 (eigene Pruefung vor dem Bericht): nur wechseln, wenn der Plan einen sicheren anderen Punkt hat - sonst flackerte der Punkt
            // jeden zweiten Takt (verworfen, wieder gesetzt, verworfen) und alle Befehle gingen neu
            // Kern 146 (Messlauf 136, Daniel 22.11.2026 22:21 "Ja, Schleife zuerst"): bis Kern 145 loeschte diese Stelle die Signatur, damit der
            // naechste Plan einen anderen Punkt liefert. Stand die Gruppe schon auf dem Punkt, lieferte der Plan denselben wieder - Truppe 54
            // plante von Takt 695 bis 706 jeden Takt neu (je rund 25 ms); sonst lieferte er die naechste Zelle auf der Grenze (41-mal 1 bis 5
            // Felder weiter). Der Plan selbst haengt am Sammelpunkt nicht (beim Losgehen wird neu geplant): die Gruppe verlegt den Punkt
            // jetzt selbst auf das naechste erreichbare Feld, das sammel_r Felder hinter der Grenze liegt - dieselbe Suche wie beim
            // Rueckzugsort (Kern 81). Kein erzwungener Plan mehr. Gesucht wird, wenn die Gefahr neu ist oder ein neuer Plan kam
            if let Some(sf) = self.sammel_fest {
                if !r.sammel_gefahr(&[], sf) {
                    if self.gefahr_gemeldet == Some(sf) {
                        self.gefahr_gemeldet = None;
                    }
                } else if (self.gefahr_gemeldet != Some(sf) || neu_geplant) && !self.sammel_verlegt {
                    let weite = such_weite(self.werte.sammel_abstand);
                    let von = mitglieder.first().map(|m| m.1);
                    // der Rand: sammel_r, bei einer grossen Gruppe ihr Platzbedarf (dicht_r) - die ganze Menge soll hinter der Grenze stehen
                    let rand = self.werte.sammel_r.max(Rechner::<K>::dicht_r(&self.werte, self.kandidaten.len().max(1))) as f64;
                    match r.sicherer_punkt_wo(sf, weite, rand, von) {
                        // wie beim Rueckzugsort: aus dem Brand immer heraus, sonst nur auf einen Punkt ohne Gefahr (Kern 74: kein Flackern)
                        Some(n) if r.brand_an(sf) > 0.0 || !r.sammel_gefahr(&[], n) => {
                            log.push(format!("gruppe tick {}: Sammelpunkt {:?} liegt jetzt in Gefahr - neu {:?} (einmal je Ziel, Kern 172)", tick, sf, n));
                            self.sammel_fest = Some(n);
                            self.sammel_verlegt = true;
                            self.gegeben.clear();
                            self.gefahr_gemeldet = None;
                        }
                        _ => {
                            if self.gefahr_gemeldet != Some(sf) {
                                log.push(format!("gruppe tick {}: Sammelpunkt {:?} liegt jetzt in Gefahr - kein sicherer Punkt in {} Feldern, die Gruppe bleibt", tick,
                                                 sf, weite));
                            }
                            self.gefahr_gemeldet = Some(sf);
                        }
                    }
                }
            }
            // Kern 172 P4 (Daniel 23:46 "wir muessen einfach einmal einen sammelpunkt festlegen ... schlau gewaehlt aber er muss halt gewaehlt
            // werden, sonst ist es kontraproduktiv"; Versuch 7 ab Takt 105076: sechs Sammelpunkte in 670 Takten, 122 Assassinen kamen nie an):
            // der erste Sammelpunkt eines Ziels bleibt - jeder neue Plan (Feind gezogen, Nahkaempfer in der Naehe) aendert nur noch die Folge
            let ziel_schl = if self.jagd != 0 { -self.jagd } else { self.haupt };
            if self.sammel_merk.is_some_and(|(k, _)| k != ziel_schl) {
                self.sammel_merk = None;
                self.sammel_verlegt = false;
            }
            if self.sammel_fest.is_none() {
                if let Some((_, p)) = self.sammel_merk {
                    self.sammel_fest = Some(p);
                }
            }
            let sammel = *self.sammel_fest.get_or_insert(plan.sammel);
            self.sammel_merk = Some((ziel_schl, sammel));
            let ab = |m: &(i32, (i32, i32), f64)| (m.1 .0 - sammel.0).abs().max((m.1 .1 - sammel.1).abs());
            // Kern 80: wer am Sammelpunkt im Brand steht, ist nicht da - er laeuft auf den Punkt selbst (der nicht brennt, sonst haette ihn die
            // Pruefung oben verworfen)
            let im_brand: HashSet<i32> = alle.iter().filter(|m| r.brand_an(m.1) > 0.0).map(|m| m.0).collect();
            let am_punkt = |m: &(i32, (i32, i32), f64)| angekommen.as_ref().map_or(ab(m) <= self.werte.sammel_r, |a| a.contains(&m.0));
            // Kern 146: wer am Punkt steht, aber in Gefahr (Gefahrenweite eines Schuetzen, naher Feind), laeuft auf den Punkt selbst - im Test
            // stand die Einheit nach dem Verlegen 5 Felder neben dem neuen Punkt, noch in der Gefahr, ohne Befehl. Er zaehlt weiter als
            // angekommen: zaehlte er nicht, ginge eine grosse Gruppe, deren Rand in die Gefahr reicht, nie los (eigene Pruefung vor dem
            // Bericht). Im ersten Takt in Gefahr bekommt er den Lauf sofort - sein alter Befehl endet am selben Punkt und gaelte sonst als
            // doppelt. Nur wenn der Punkt selbst sicher ist, sonst gibt es nichts, wohin er ausweicht
            let in_gefahr: HashSet<i32> = if r.sammel_gefahr(&[], sammel) {
                HashSet::new()
            } else {
                alle.iter().filter(|m| am_punkt(m) && !im_brand.contains(&m.0) && r.sammel_gefahr(&[], m.1)).map(|m| m.0).collect()
            };
            for nr in &in_gefahr {
                if self.gefahr_am_punkt.insert(*nr, tick).is_none_or(|t| t < tick - 1) {
                    self.gegeben.remove(nr);
                }
            }
            self.gefahr_am_punkt.retain(|_, t| *t == tick);
            let ist_da = |m: &(i32, (i32, i32), f64)| !im_brand.contains(&m.0) && am_punkt(m);
            let da = mitglieder.iter().filter(|m| ist_da(m)).count();
            let da_m: Vec<(i32, (i32, i32), f64)> = mitglieder.iter().filter(|m| ist_da(m)).copied().collect();
            // Kern 109: reicht der Plan nur mit den Anwesenden ohne Tote, warten sie nicht auf die anderen (je Menge der Anwesenden einmal
            // gerechnet - die Planung kostet Millisekunden)
            let mut mit_da: Option<f64> = None;
            if self.werte.mit_anwesenden && plan.fall.is_some() && da > 0 && da < mitglieder.len() {
                let schluessel: Vec<i32> = da_m.iter().map(|m| m.0).collect();
                let (ok, rest) = match &self.da_geprueft {
                    Some((k, ok, rest)) if *k == schluessel => (*ok, *rest),
                    _ => {
                        let p = r.planen_ziel(&da_m, haupt_z).into_iter().next();
                        // Kern 163 (Versuch 5, Takt 54089: "126 von 135 am Sammelpunkt - der Plan nur mit ihnen reicht nicht: sie warten" - der
                        // Lord mit 36.481 Leben; neue Assassinen kamen laufend dazu, "alle da" trat nie ein. Daniel 22:09 "am ende ist den lord
                        // killen das wichtigste im ganzen spiel"): ist das Ziel ein feindlicher Lord, gehen die Anwesenden, sobald er in ihrem Plan
                        // faellt und die Gruppe lebt - einzelne Tote auf dem Weg sind in Kauf genommen. Andere Ziele: weiter ohne Tote.
                        let lord_ziel = self.jagd != 0 && self.werte.lord != 0
                            && lage.schuetzen.iter().any(|s| s.nr == self.jagd && s.typ == self.werte.lord);
                        // Kern 169 (Versuch 6, Takt 121334: "191 von 192 am Sammelpunkt - der Plan nur mit ihnen reicht nicht: sie warten",
                        // Einheit 910 hing fest; Daniel 22:30 Verluste erlaubt, 23:05 "ja so bauen"): fuer jedes Ziel gehen die Anwesenden los,
                        // sobald es in ihrem Plan faellt und die Gruppe lebt - Tote sind in Kauf genommen
                        let _ = lord_ziel;
                        let ok = p.as_ref().is_some_and(|p| p.fall.is_some() && p.rest > 0.0);
                        let rest = p.as_ref().map_or(0.0, |p| p.rest);
                        log.push(format!("gruppe tick {}: {} von {} am Sammelpunkt - der Plan nur mit ihnen {}", tick, da, mitglieder.len(),
                                         if ok { "geht auf: los ohne die anderen" } else { "reicht nicht: sie warten" }));
                        self.da_geprueft = Some((schluessel, ok, rest));
                        (ok, rest)
                    }
                };
                if ok {
                    mit_da = Some(rest);
                }
            }
            // Kern 67 (Daniel 19:52 "perfektes sammeln"): keine Frist mehr - vorher ging die Gruppe nach Abstand x Lauftempo los, Umwege ums
            // Feuer dauerten laenger: 4 von 7 Angriffen mit einem Teil der Gruppe (Takt 18595: 7 von 12). Jetzt erst, wenn alle da sind, die
            // noch laufen; wer festhaengt, ist oben schon aus der Planung genommen
            let bereit = plan.fall.is_some() && (da == mitglieder.len() || mit_da.is_some());
            self.bereit = bereit;
            self.kann_angreifen = plan.fall.is_some();
            if bereit && !self.vorgaenger_frei {
                if !self.wartet_gemeldet {
                    log.push(format!("gruppe tick {}: {} am Sammelpunkt bereit - wartet, bis die Welle der Art {} am Ziel steht bzw. die anderen Gruppen bereit sind", tick, da,
                                     self.werte.folgt_auf));
                    self.wartet_gemeldet = true;
                }
            }
            if bereit && self.vorgaenger_frei {
                self.wartet_gemeldet = false;
                let (welle_m, rest) = match mit_da {
                    Some(rest) if da < mitglieder.len() => (da_m.clone(), rest),
                    _ => (mitglieder.clone(), plan.rest),
                };
                self.welle = Some(welle_m.iter().map(|m| m.0).collect());
                self.welle_start = Some((welle_m.iter().map(|m| m.2).sum(), rest));
                self.da_geprueft = None;
                self.heim = Some(sammel);
                self.phase = Phase::Angriff;
                self.gegeben.clear();
                self.sammel_fest = None;
                // Probe 50: die Angriffskette kam aus einem Plan vom alten Standort (erster Wegpunkt (162,166), 90 Felder zurueck) - die
                // Gruppe lief von Takt 2438 bis 3677 zurueck. Beim Losgehen wird vom Sammelpunkt aus neu geplant (naechster Takt)
                self.signatur.clear();
self.erzwungen = "Losgehen vom Sammelpunkt";
                // Probe 52: zwei Ketten in zwei Takten (2619 vom alten Plan, 2620 vom neuen) - das Spiel nahm die zweite nicht an.
                // In diesem Takt kein Befehl; der naechste plant vom Sammelpunkt und gibt genau einen
                // Kern 54: die Zeile stand hinter dem return und wurde nie geschrieben
                log.push(format!("gruppe tick {}: {} von {} am Sammelpunkt {:?}{} - Angriff {:?}", tick, da, alle.len(), sammel,
                                 if alle.len() > da { format!(" ({} haengen fest oder fehlen - sie warten auf die naechste Welle)", alle.len() - da) }
                                 else { String::new() }, plan.folge));
                return (Vec::new(), log);
            } else {
                for m in &alle {
                    if !ist_da(m) || in_gefahr.contains(&m.0) {
                        // Kern 70: haengt es fest und kam der letzte Befehl vor mindestens neu_nach Takten, bekommt es einen neuen Weg von seinem Ort
                        if festhaengend.contains(&m.0) && self.gegeben.get(&m.0).is_some_and(|(_, t)| tick - t >= self.werte.neu_nach) {
                            self.gegeben.remove(&m.0);
                            self.neu_erzwingen.insert(m.0); // Kern 110
                            log.push(format!("gruppe tick {}: Einheit {} kommt seit {} Takten nicht naeher ({:?}) - neuer Weg zum Sammelpunkt", tick, m.0,
                                             self.werte.neu_nach, m.1));
                            // Kern 140, Waechter 2 (Daniel 21:24 "lauten alarm es wird instant pausiert du loest das problem nachhaltig";
                            // Lauf 133: 218 stand von Takt 2040 bis 6117 bei (274, 217), diese Zeile kam 80-mal, ein neuer Befehl nie):
                            // kein stiller neuer Weg mehr - Halt
                            if self.werte.halt && self.halt_grund.is_none() {
                                // Kern 150: der Halt nennt den Gegner, auf den die Einheit gerade schlaegt (nahziel) - die Ursache steht im Halt
                                let kampf = welt
                                    .einheiten
                                    .iter()
                                    .find(|e| e.nr == m.0 && e.nahziel > 0)
                                    .map(|e| {
                                        let g = welt.einheiten.iter().find(|x| x.nr == e.nahziel as i32);
                                        format!(" - kaempft gegen {} (Art {}, Ort {:?})", e.nahziel, g.map_or(-1, |x| x.typ as i32), g.map(|x| (x.x, x.y)))
                                    })
                                    .unwrap_or_default();
                                self.halt_grund = Some(format!("KEIN FORTSCHRITT Einheit {} bei ({}, {}) seit {} Takten, Sammelpunkt {:?}{}", m.0, m.1 .0, m.1 .1,
                                                               self.werte.neu_nach, sammel, kampf));
                            }
                        }
                        // Kern 64: der Weg zum Sammelpunkt um das Feuer herum, je Mitglied von seinem Ort - nicht mehr ein Laufbefehl auf geradem Weg
                        let (kette, quelle) = match self.gegeben.get(&m.0) {
                            Some((k, _)) if k.last() == Some(&Auftrag { art: LAUF, a: sammel.0, b: sammel.1 }) => (k.clone(), "Sammeln - Weg wie gegeben"),
                            _ => (r.laufkette(m.1, sammel), "Sammeln - neuer Weg zum Sammelpunkt"),
                        };
                        befehle.push((m.0, kette, quelle));
                    }
                }
            }
        }
        let mut ziel_ort: Option<((i32, i32), i32)> = None;
        let mut weg_felder: Vec<(i32, i32)> = Vec::new();
        if self.phase == Phase::Angriff {
            // der erste Schritt, dessen Ziel noch lebt
            let lebt = |k: &Ziel| match *k {
                Ziel::Einheit(n) => lage.schuetzen.iter().any(|s| s.nr == n),
                Ziel::Gebaeude(n) => lage.haeuser.get(&n).is_some_and(|h| h.leben > 0.0),
            };
            // Kern 74 (Lauf Rotkaeppchen Kern 73, Daniel 21:18 "die ki hat eine mauer gezogen ... dann sind sie an der wand abgeprallt"): der Plan
            // wurde nur neu gerechnet, wenn sich Schuetzen oder Mitglieder aenderten - nicht, wenn eine neue Mauer den Weg sperrt. Ist eine Zelle
            // des Weges (ohne das Ziel selbst) nicht mehr begehbar, plant die Gruppe im naechsten Takt neu
            if let Some(s) = plan.schritte.iter().find(|s| lebt(&s.ziel)) {
                let bis = s.zellen.len().saturating_sub(1);
                // Kern 76: ab der zweiten Zelle - die erste ist die eigene Startzelle der Gruppe (Lauf Kern 75: sie stand in der Sperre, die Gruppe
                // meldete jeden Takt "Weg gesperrt" und bekam nie wieder einen Befehl)
                if let Some(c) = s.zellen[1.min(bis)..bis].iter().copied().find(|c| !r.zelle_frei(*c)) {
                    log.push(format!("gruppe tick {}: Weg gesperrt bei Zelle {:?} (neue Mauer?) - plane neu", tick, c));
                    self.signatur.clear();
self.erzwungen = "Weg gesperrt";
                    return (Vec::new(), log);
                }
            }
            if let Some(s) = plan.schritte.iter().find(|s| lebt(&s.ziel)) {
                if let Some(zo) = r.ort(s.ziel) {
                    let n = mitglieder.len() as i32;
                    let mitte = (mitglieder.iter().map(|m| m.1 .0).sum::<i32>() / n, mitglieder.iter().map(|m| m.1 .1).sum::<i32>() / n);
                    let d = (mitte.0 - zo.0).abs().max((mitte.1 - zo.1).abs());
                    let halb_ziel = match s.ziel {
                        Ziel::Gebaeude(n) => lage.haeuser.get(&n).map_or(1, |h| self.werte.groesse.get(&h.typ).copied().unwrap_or(1) / 2 + 1),
                        Ziel::Einheit(_) => 1,
                    };
                    // Kern 147: Mitte der Welle in Achtelfeldern (ohne Feinort einer Einheit - Tests - ihre Feldmitte) und ihr Abstand zum Ziel
                    let fein_summe = mitglieder.iter().fold((0i64, 0i64), |a, m| {
                        let f = welt.einheiten.iter().find(|e| e.nr == m.0).map_or((0, 0), |e| (e.feinx as i64, e.feiny as i64));
                        let f = if f == (0, 0) { (m.1 .0 as i64 * 8 + 4, m.1 .1 as i64 * 8 + 4) } else { f };
                        (a.0 + f.0, a.1 + f.1)
                    });
                    let d_fein = ((fein_summe.0 / n as i64 - (zo.0 as i64 * 8 + 4)).abs().max((fein_summe.1 / n as i64 - (zo.1 as i64 * 8 + 4)).abs())) as i32;
                    match self.naechst {
                        Some((z, best, gemeldet)) if z == s.ziel => {
                            let bewegt = (mitte.0 - self.naeher_ort.0).abs().max((mitte.1 - self.naeher_ort.1).abs());
                            if d < best {
                                self.naechst = Some((z, d, false));
                                self.naeher_t = tick;
                                self.naeher_ort = mitte;
                                self.naeher_fein = d_fein;
                            } else if d_fein < self.naeher_fein {
                                // Kern 147: naeher in Achtelfeldern - am Hang dauert ein Feld laenger als neu_nach Takte
                                self.naeher_fein = d_fein;
                                self.naeher_t = tick;
                                self.naeher_ort = mitte;
                            } else if tick - self.naeher_t >= self.werte.neu_nach && bewegt >= 2 { // laufend ~4 Felder je 50 Takte (12 Takte je Feld), festhaengend hoechstens 1
                                // Kern 78 (Lauf Kern 77: die Welle lief um eine Mauer herum, entfernte sich dabei vom Ziel, und Kern 75 sperrte alle 50
                                // Takte weitere Zellen): sie bewegt sich - ein Umweg, kein Festhaengen; die Zaehlung beginnt neu
                                self.naeher_t = tick;
                                self.naeher_ort = mitte;
                                self.naeher_fein = d_fein;
                            } else if tick - self.naeher_t >= self.werte.neu_nach && d > halb_ziel + self.werte.sammel_r {
                                // Kern 75 (Lauf Rotkaeppchen Kern 74: die Speertraeger standen ab Takt ~2940 bei (266, 266) im Laufzustand und kamen
                                // nicht weiter - eine Mauer, die die Wegkarte nicht als gesperrt zeigte; Daniel 21:18/21:23): die Welle kommt
                                // neu_nach Takte nicht naeher - die naechsten zwei Zellen ihres Weges gelten fuer sie als gesperrt, sie plant drumherum
                                let n = s.zellen.len();
                                let i = (0..n.saturating_sub(1)).min_by_key(|&i| {
                                    let m = r.mitte(s.zellen[i]);
                                    (m.0 - mitte.0).abs().max((m.1 - mitte.1).abs())
                                });
                                if let Some(i) = i {
                                    // die Zellen vor der Welle - nie eine Zelle, in der ein Mitglied steht (Kern 76)
                                    let eigene: HashSet<(i32, i32)> = mitglieder.iter().map(|m| r.zelle_von(m.1)).collect();
                                    let neu: Vec<(i32, i32)> = s.zellen[(i + 1).min(n.saturating_sub(1))..(i + 3).min(n.saturating_sub(1))]
                                        .iter()
                                        .copied()
                                        .filter(|c| !eigene.contains(c))
                                        .collect();
                                    log.push(format!("gruppe tick {}: Welle kommt seit {} Takten nicht naeher (Mitte {:?}, {} Felder) - sperrt {:?}, plant neu",
                                                     tick, tick - self.naeher_t, mitte, d, neu));
                                    self.sperre.extend(neu);
                                    // Kern 140, Waechter 2: auch hier Halt statt nur Sperren und Neuplanen
                                    if self.werte.halt && self.halt_grund.is_none() {
                                        self.halt_grund = Some(format!("KEIN FORTSCHRITT Welle bei ({}, {}) seit {} Takten, {} Felder vor dem Ziel", mitte.0,
                                                                       mitte.1, tick - self.naeher_t, d));
                                    }
                                }
                                self.naeher_t = tick;
                                self.naeher_ort = mitte;
                                self.naeher_fein = d_fein;
                                self.naechst = Some((z, d, false)); // Kern 78: nach dem Neuplanen zaehlt der Fortschritt ab hier
                                self.signatur.clear();
self.erzwungen = "Welle kommt nicht naeher";
                                return (Vec::new(), log);
                            } else if d > best + self.werte.sammel_r && !gemeldet {
                                log.push(format!("gruppe tick {}: ENTFERNT SICH vom Ziel {:?}: Mitte {:?} jetzt {} Felder, schon {} Felder nah", tick, z, mitte, d, best));
                                self.naechst = Some((z, best, true));
                            }
                        }
                        _ => {
                            self.naechst = Some((s.ziel, d, false));
                            self.naeher_t = tick;
                            self.naeher_ort = mitte;
                            self.naeher_fein = d_fein;
                        }
                    }
                }
                // Kern 157: die Wegpunkte werden einmal je Plan gebaut; aendert sich die Gefahr, plant die Gruppe neu (Ausloeser oben)
                let wp = wegpunkte_je_plan(&mut self.kette_cache, self.plan_gen, &s.zellen, |z| r.wegpunkte(z));
                let mut kette: Vec<Auftrag> = wp.into_iter().map(|p| Auftrag { art: LAUF, a: p.0, b: p.1 }).collect();
                // Kern 57 (Daniel 23:28 "Ja, Seite festlegen"): der letzte Wegpunkt liegt auf der Zelle, von der aus der Plan arbeitet - beim
                // Gebaeudeangriff stellen sich die Einheiten an die Kante, die ihnen am naechsten ist (Probe 56: sie standen bei (223..225,
                // 303..304), direkt neben dem letzten Wegpunkt); ohne ihn lief die Gruppe zur Kante auf ihrem Weg, nicht zur geplanten Seite
                if s.zellen.len() >= 2 {
                    let st = r.ziel_feld(s.zellen[s.zellen.len() - 2]);
                    if kette.last().is_none_or(|a| (a.a, a.b) != st) {
                        kette.push(Auftrag { art: LAUF, a: st.0, b: st.1 });
                    }
                }
                kette.push(match s.ziel {
                    Ziel::Einheit(n) => Auftrag { art: ANGRIFF_EINHEIT, a: n, b: 0 },
                    Ziel::Gebaeude(n) => Auftrag { art: ANGRIFF_GEBAEUDE, a: n, b: 0 },
                });
                let halb = match s.ziel {
                    Ziel::Gebaeude(n) => lage.haeuser.get(&n).map_or(1, |h| self.werte.groesse.get(&h.typ).copied().unwrap_or(1) / 2 + 1),
                    Ziel::Einheit(_) => 1,
                };
                ziel_ort = r.ort(s.ziel).map(|o| (o, halb));
                // Kern 68: die Welle steht am Ziel, wenn jedes lebende Mitglied hoechstens halb + sammel_r Felder davon steht
                if let Some((o, h)) = ziel_ort {
                    let r_ziel = h + self.werte.sammel_r;
                    self.am_ziel = mitglieder.iter().all(|m| (m.1 .0 - o.0).abs().max((m.1 .1 - o.1).abs()) <= r_ziel);
                }
                weg_felder = s.zellen.iter().map(|c| r.mitte(*c)).collect();
                // jede Einheit bekommt die Kette ab dem ersten Wegpunkt, den sie noch nicht hinter sich hat - nie einen hinter ihr
                for m in &mitglieder {
                    let mut k = ab_hier(&kette, m.1, self.werte.sammel_r, ziel_ort.map(|z| z.0));
                    // Kern 130: wer schon am Ziel steht, bekaeme nur "greif an" - und bliebe an seiner Seite, auch wenn sie brennt. Steht er im
                    // Brand, geht er zuerst an die geplante Seite (letzter Wegpunkt), wenn dort kein Feuer ist
                    if r.brand_an(m.1) > 0.0 && k.first().is_some_and(|a| a.art != LAUF) {
                        if let Some(st) = kette.iter().rev().find(|a| a.art == LAUF).copied() {
                            if (st.a, st.b) != m.1 && r.brand_an((st.a, st.b)) <= 0.0 {
                                k.insert(0, st);
                            }
                        }
                    }
                    // Kern 132: der Plan rechnet mit der Summe der Leben - einen Kopf, den ein Treffer toetet, schickt er nicht durch Feuer
                    if let Some(st) = k.iter().rev().find(|a| a.art == LAUF).map(|a| (a.a, a.b)) {
                        let max = such_weite(self.werte.sammel_abstand);
                        if let Some((k2, _)) = r.kette_fuer_verwundeten(m.1, m.2, st, max) {
                            log.push(format!("gruppe tick {}: Einheit {} mit {:.0} Leben - ein Treffer toetet sie: nicht in den Angriff durchs Feuer", tick,
                                             m.0, m.2));
                            if !k2.is_empty() {
                                befehle.push((m.0, k2, "Angriff - Verwundeter meidet das Feuer"));
                            }
                            continue;
                        }
                    }
                    befehle.push((m.0, k, "Angriff - Weg des Plans"));
                }
            }
            // Kern 67: wer nicht zur Welle gehoert, laeuft zum Sammelpunkt der Welle und wartet dort (Lauf Kriegsfuerst Kern 65: neue
            // Assassinen liefen einzeln in den Angriff, 12 -> 16 Mitglieder)
            if let Some(n) = Self::heim_neu(self.heim, &mut r, self.werte.sammel_abstand, self.werte.sammel_r, tick, &mut log) {
                self.heim = Some(n);
            }
            if let Some(h) = self.heim {
                let ziel = Auftrag { art: LAUF, a: h.0, b: h.1 };
                for m in &reserve {
                    // Kern 125 (Lauf 124 Takt 5974): auch wer in Gefahr steht (Nahkaempfer, Schuetzen, Brand - wie beim sicheren Warten), laeuft
                    // zum Treffpunkt, erzwungen; der erwartete Schaden des Weges zaehlt fuer den Halt
                    let gefahr = r.brand_an(m.1) > 0.0 || r.sammel_gefahr(&[], m.1);
                    if (m.1 .0 - h.0).abs().max((m.1 .1 - h.1).abs()) > self.werte.sammel_r || gefahr {
                        let kette = match self.gegeben.get(&m.0) {
                            Some((k, _)) if k.last() == Some(&ziel) => {
                                if neu_geplant {
                                    self.erwartet_wege += r.laufkette_schaden(m.1, h).1; // der Rest des Weges ab hier
                                }
                                k.clone()
                            }
                            _ => {
                                let (k, s) = r.laufkette_schaden(m.1, h);
                                self.erwartet_wege += s;
                                if gefahr {
                                    reserve_zwang.insert(m.0);
                                }
                                k
                            }
                        };
                        befehle.push((m.0, kette, "Reserve - Weg zum Treffpunkt"));
                    }
                }
            }
        }
        // wer eine andere Kette braucht - oder dieselbe, aber nachsehen Takte spaeter nicht danach laeuft (ein anderer Befehl kam dazwischen)
        // oder lange untaetig steht: dann noch einmal, und erzwungen (sonst haelt das Buch denselben Auftrag fuer doppelt)
        let mut aus = Vec::new();
        for (nr, kette, quelle) in befehle {
            // Kern 85 (Lauf Rotkaeppchen Kern 83, Takt ~21906: "index out of bounds: the len is 0 but the index is 0" - der ganze Kern ging aus,
            // 184 Assassinen stauten sich): eine leere Kette (die Einheit steht hinter allen Wegpunkten) ist kein Befehl
            if kette.is_empty() {
                continue;
            }
            let e = welt.einheiten.iter().find(|e| e.nr == nr);
            let zwang = reserve_zwang.contains(&nr); // Kern 125: Reserve in Gefahr - erzwungen, aber die Kette unverkuerzt
            let (neu, erzwingen) = match self.gegeben.get(&nr) {
                None => (true, self.neu_erzwingen.remove(&nr)),
                Some((k, _)) if *k != kette => (true, false),
                Some((_, t)) => {
                    let abweg = tick - t >= self.werte.nachsehen && e.is_some_and(|e| !folgt(e, &kette, self.werte.sammel_r, ziel_ort, &weg_felder));
                    let steht = tick - t >= self.werte.neu_nach && e.is_some_and(|e| Buch::untaetig(e.zustand as i32, kette[0].art));
                    if abweg {
                        let e = e.unwrap();
                        // Kern 140, Waechter 1: nichts an der Einheit hat sich seit dem Befehl geaendert - das Spiel hat ihn verworfen
                        // (Lauf 133: 219 stand 3.640 Takte bei (192, 342), der Kern schickte 183-mal dasselbe). Kein "noch einmal": Halt
                        let jetzt = (e.x, e.y, e.laufx as i32, e.laufy as i32, e.zustand as i32);
                        if self.bild.get(&nr) == Some(&jetzt) {
                            let was = kette.first().map_or(String::new(), |a| format!("{:?}", a));
                            log.push(format!("gruppe tick {}: BEFEHL ABGELEHNT - Einheit {} bei ({}, {}) nahm {} nicht an (Laufziel weiter ({}, {}), Zustand {})",
                                             tick, nr, e.x, e.y, was, e.laufx, e.laufy, e.zustand));
                            if self.werte.halt && self.halt_grund.is_none() {
                                self.halt_grund = Some(format!("BEFEHL ABGELEHNT Einheit {} bei ({}, {}): {}", nr, e.x, e.y, was));
                            }
                        }
                        log.push(format!("gruppe tick {}: Einheit {} laeuft nach ({}, {}) statt der Kette - noch einmal", tick, nr, e.laufx, e.laufy));
                    }
                    (abweg || steht, true)
                }
            };
            if neu {
                self.gegeben.insert(nr, (kette.clone(), tick));
                if let Some(e) = e {
                    self.bild.insert(nr, (e.x, e.y, e.laufx as i32, e.laufy as i32, e.zustand as i32)); // Kern 140: Bild beim Befehl
                }
                // Kern 140, Waechter 3: springt das Laufziel zurueck auf das vorletzte (A, B, A), zaehlt das; beim zweiten Mal Halt
                if let Some(z) = kette.first().filter(|a| a.art == LAUF).map(|a| (a.a, a.b)) {
                    log.push(format!("gruppe tick {}: Einheit {} - Laufziel {:?} von \"{}\"", tick, nr, z, quelle)); // Kern 156
                    if let Some(zeile) = self.laufziel_merken(nr, z, tick, quelle) {
                        log.push(zeile);
                    }
                }
                // noch einmal: ab dem Wegpunkt, der vor der Einheit liegt - nie zurueck an den Anfang (Probe 47)
                let gesendet = match (erzwingen && !zwang, e) {
                    (true, Some(e)) => ab_hier(&kette, (e.x, e.y), self.werte.sammel_r, ziel_ort.map(|z| z.0)),
                    _ => kette,
                };
                aus.push((nr, gesendet, erzwingen || zwang));
            }
        }
        (aus, log)
    }
}

/// Setzt die Befehle ins Buch: erster Schritt als Auftrag (Vorrang Angriff, Auftraggeber der Gruppe), der Rest als Kette.
pub fn absetzen(buch: &mut Buch, welt: &Welt, befehle: &Befehle, auftraggeber: i32, tick: i32) -> Vec<String> {
    let mut log = Vec::new();
    for (nr, kette, erzwingen) in befehle {
        if kette.is_empty() {
            continue; // Kern 85
        }
        // die Gruppe fuehrt ihre Mitglieder (Daniel 21:05 "Ja, in den Kern"): gehoert eine Einheit noch einem anderen Auftraggeber
        // (Raid der Eroeffnung), gibt der Kern sie frei und nimmt sie fuer die Gruppe
        if !buch.uebernehmen_fuer(*nr, auftraggeber) {
            buch.freigeben(*nr);
            buch.uebernehmen_fuer(*nr, auftraggeber);
            log.push(format!("gruppe tick {}: Einheit {} von einem anderen Auftraggeber uebernommen", tick, nr));
        }
        // Kern 55 (Probe 54, Daniel 23:10 "du kannst durch die gegner durchspammen ... natuerlich gegen lebentrades"): jeder Laufbefehl der
        // Gruppe wird durchgesetzt - kaempft ein Mitglied unterwegs, kommt er jeden Takt neu (haende.durchsetzen_pruefen, Kern 30). Vorher
        // blieb die Gruppe bei Takt 2886 rund 370 Takte bei vier Bogenschuetzen stehen; der Plan rechnet mit Vorbeilaufen unter Beschuss
        let erster = if kette[0].art == LAUF { Auftrag { art: haende::LAUF_DURCHSETZEN, ..kette[0] } } else { kette[0] };
        let untaetig = *erzwingen || welt.einheiten.iter().find(|e| e.nr == *nr).is_none_or(|e| Buch::untaetig(e.zustand as i32, erster.art));
        let an = haende::Anspruch { vorrang: haende::VORRANG_ANGRIFF, frist: 0, auftraggeber, ring: None };
        let erg = buch.auftrag_mit(*nr, erster, untaetig, an, tick).ergebnis();
        let mut angehaengt = 0;
        if kette[0].art == LAUF {
            for a in &kette[1..] {
                let art = match a.art {
                    LAUF => WEGPUNKT,
                    ANGRIFF_EINHEIT => DANACH_EINHEIT,
                    _ => DANACH_GEBAEUDE,
                };
                if buch.anhaengen(*nr, art, a.a, a.b, auftraggeber) == haende::ERG_ANGENOMMEN {
                    angehaengt += 1;
                }
            }
        }
        log.push(format!("gruppe tick {}: Einheit {} -> {:?} (+{} angehaengt von {}), Ergebnis {}", tick, nr, erster, angehaengt, kette.len() - 1, erg));
    }
    log
}

/// Die Karte im Spiel: Weg-Ebene (PathLinkageLayer) und Gebaeude-Ebene, Feld ueber die Zeilentabelle; Wegnetz fuer erreichbar
pub struct SpielKarte {
    zeilen: Vec<(i32, i32)>,
    linien: std::cell::RefCell<HashMap<((i32, i32), (i32, i32)), bool>>,
    feuer: std::cell::RefCell<HashMap<(u64, (i32, i32)), Vec<(i32, f64)>>>,
}

const LINKS: usize = 0x01E1_E4F8;
const GEB_EBENE: usize = 0x01C9_5BB8;
// Kern 129: aus der Disassemblierung von returnSomeHeight 0x4FF990 (TileMapState 0x01A93208 + Versatz; LogicLayer +0x165160 =
// 0x01BF8368 und BuildingLayer +0x2029B0 = GEB_EBENE stimmen mit den bekannten Konstanten ueberein)
const LOGIK_EBENE: usize = 0x01BF_8368;
const HOEHEN_EBENE: usize = 0x01D3_2C38;
const PFLANZEN_EBENE: usize = 0x01C6_E798;
const BAUM_TABELLE: usize = 0x00F7_8F40;
const GEB_ART: usize = 0x00F9_8606;
const GEB_HOEHE_TABELLE: usize = 0x005B_B910;

impl SpielKarte {
    pub fn neu() -> Self {
        SpielKarte { zeilen: Welt::zeilen(), linien: std::cell::RefCell::new(HashMap::new()), feuer: std::cell::RefCell::new(HashMap::new()) }
    }
    fn feld(&self, x: i32, y: i32) -> Option<usize> {
        if !(0..400).contains(&x) || !(0..400).contains(&y) {
            return None;
        }
        crate::welt::feld_aus(&self.zeilen, x, y)
    }
}

impl Karte for SpielKarte {
    fn linien(&self) -> Option<&std::cell::RefCell<HashMap<((i32, i32), (i32, i32)), bool>>> {
        Some(&self.linien)
    }
    fn feuer(&self) -> Option<&std::cell::RefCell<HashMap<(u64, (i32, i32)), Vec<(i32, f64)>>>> {
        Some(&self.feuer)
    }
    fn link(&self, x: i32, y: i32) -> u8 {
        self.feld(x, y).map_or(0, |k| unsafe { std::ptr::read_volatile((LINKS + k) as *const u8) })
    }
    fn geb(&self, x: i32, y: i32) -> i32 {
        self.feld(x, y).map_or(0, |k| unsafe { std::ptr::read_volatile((GEB_EBENE + k * 2) as *const i16) } as i32)
    }
    fn erreichbar(&self, spieler: i32, a: (i32, i32), b: (i32, i32)) -> bool {
        let (ga, gb) = (crate::wege::gebiet(a.0, a.1), crate::wege::gebiet(b.0, b.1));
        ga > 0 && gb > 0 && crate::wege::kann_hin(spieler, ga, gb)
    }
    fn logik(&self, x: i32, y: i32) -> u32 {
        self.feld(x, y).map_or(0, |k| unsafe { std::ptr::read_volatile((LOGIK_EBENE + k * 4) as *const u32) })
    }
    fn hoehe(&self, x: i32, y: i32) -> i32 {
        self.feld(x, y).map_or(0, |k| unsafe { std::ptr::read_volatile((HOEHEN_EBENE + k) as *const u8) } as i32)
    }
    fn baum(&self, x: i32, y: i32) -> Option<i32> {
        let k = self.feld(x, y)?;
        let org = unsafe { std::ptr::read_volatile((PFLANZEN_EBENE + k * 2) as *const i16) } as i32;
        if org < 2000 {
            return None;
        }
        Some(unsafe { std::ptr::read_volatile((BAUM_TABELLE + (org as usize - 2000) * 32) as *const u16) } as i32)
    }
    fn geb_art(&self, nr: i32) -> i32 {
        if !(1..2000).contains(&nr) {
            return -1;
        }
        unsafe { std::ptr::read_volatile((GEB_ART + nr as usize * 0x32C) as *const i16) as i32 }
    }
    fn geb_hoehe(&self, art: i32) -> i32 {
        if !(0..110).contains(&art) {
            return 0;
        }
        unsafe { std::ptr::read_volatile((GEB_HOEHE_TABELLE + art as usize * 4) as *const i32) }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::welt::{Einheit, Gebaeude};

    /// Offenes Feld 400 x 400, ein Gebaeude-Feld je Eintrag in geb
    struct Test {
        geb: HashMap<(i32, i32), i32>,
        wand: HashSet<(i32, i32)>,
    }
    impl Karte for Test {
        fn link(&self, x: i32, y: i32) -> u8 {
            if !(0..400).contains(&x) || !(0..400).contains(&y) || self.wand.contains(&(x, y)) { 0 } else { 0xFF }
        }
        fn geb(&self, x: i32, y: i32) -> i32 {
            *self.geb.get(&(x, y)).unwrap_or(&0)
        }
        fn erreichbar(&self, _s: i32, _a: (i32, i32), _b: (i32, i32)) -> bool {
            true
        }
    }

    fn werte() -> Werte {
        Werte::lesen(&werte_text()).unwrap()
    }

    fn werte_text() -> String {
        String::from(
            "eichung 1\ntempo 12\nzelle 4\nrand 30\nsammel_r 6\nneu_nach 50\nwegpunkt_abstand 24\nneu_ab_feldern 8\nweg_nach 2\nnachsehen 20\n\
             rest_min 0.05\nhorizont 5000\nschuetze 22 40\nband 22 45 60\nflach 10\ngroesse 19 4\ndps_gegen 0 20\narbeit 19 1500\nleben_max 19 300\ngold 22 10\ngold 24 10\neigen 24\n\
             groesse 32 4\narbeit 32 300\nleben_max 32 200\nwert_gebaeude 32 50\n",
        )
    }

    fn speer(nr: i32, x: i32, y: i32) -> Einheit {
        Einheit { nr, besitzer: 2, typ: 24, x, y, leben: 12500, zustand: 1, ..Default::default() }
    }
    fn bogen(nr: i32, x: i32, y: i32) -> Einheit {
        Einheit { nr, besitzer: 1, typ: 22, x, y, leben: 2500, zustand: 1, ..Default::default() }
    }

    /// Echte Runde: Probe 42, Takt 1769 (tests/daten/gruppe_probe42_t1769.txt, gruppe_fixture.py). Misst die Rechenzeit einer ganzen
    /// Planung im Kern und vergleicht den besten Plan mit dem Python-Rechner (Zeile P).
    struct Ausschnitt {
        x0: i32,
        y0: i32,
        link: Vec<Vec<u8>>,
        geb: Vec<Vec<i32>>,
        linien: Option<std::cell::RefCell<HashMap<((i32, i32), (i32, i32)), bool>>>,
        feuer: Option<std::cell::RefCell<HashMap<(u64, (i32, i32)), Vec<(i32, f64)>>>>,
    }
    impl Karte for Ausschnitt {
        fn feuer(&self) -> Option<&std::cell::RefCell<HashMap<(u64, (i32, i32)), Vec<(i32, f64)>>>> {
            self.feuer.as_ref()
        }
        fn linien(&self) -> Option<&std::cell::RefCell<HashMap<((i32, i32), (i32, i32)), bool>>> {
            self.linien.as_ref()
        }
        fn link(&self, x: i32, y: i32) -> u8 {
            self.link.get((y - self.y0) as usize).and_then(|z| z.get((x - self.x0) as usize)).copied().filter(|_| x >= self.x0 && y >= self.y0).unwrap_or(0)
        }
        fn geb(&self, x: i32, y: i32) -> i32 {
            self.geb.get((y - self.y0) as usize).and_then(|z| z.get((x - self.x0) as usize)).copied().filter(|_| x >= self.x0 && y >= self.y0).unwrap_or(0)
        }
        fn erreichbar(&self, _s: i32, _a: (i32, i32), _b: (i32, i32)) -> bool {
            true
        }
    }

    /// Testdaten aus gruppe_fixture.py: Werte, Karte, Lage, Mitglieder, Hauptziel, bester Plan des Python-Rechners
    #[allow(clippy::type_complexity)]
    fn fixture(text: &str) -> (Werte, Ausschnitt, Lage, Vec<(i32, (i32, i32), f64)>, i32, String) {
        let mut werte_text = String::new();
        let (mut schuetzen, mut haeuser, mut m) = (Vec::new(), HashMap::new(), Vec::new());
        let (mut haupt, mut python, mut x0, mut y0) = (0, String::new(), 0, 0);
        let (mut link, mut geb) = (Vec::new(), Vec::new());
        for z in text.lines() {
            let t: Vec<&str> = z.split_whitespace().collect();
            let i = |k: usize| t[k].parse::<i32>().unwrap();
            match t.first().copied() {
                Some("W") => {
                    werte_text.push_str(&t[1..].join(" "));
                    werte_text.push(char::from(10u8));
                }
                Some("S") => schuetzen.push(Schuetze { nr: i(1), typ: i(2), ort: (i(3), i(4)), leben: i(5) as f64, erreichbar: i(6) == 1 }),
                Some("H") => {
                    haeuser.insert(i(1), Haus { typ: i(2), ort: (i(3), i(4)), leben: i(5) as f64 });
                }
                Some("M") => m.push((i(1), (i(2), i(3)), i(4) as f64)),
                Some("Z") => haupt = i(1),
                Some("P") => python = t[1..].join(" "),
                Some("K") => {
                    x0 = i(1);
                    y0 = i(2);
                }
                Some("L") => link.push(t[1..].iter().map(|v| u8::from_str_radix(v, 16).unwrap()).collect()),
                Some("G") => geb.push(t[1..].iter().map(|v| v.parse::<i32>().unwrap()).collect()),
                _ => {}
            }
        }
        (Werte::lesen(&werte_text).unwrap(), Ausschnitt { x0, y0, link, geb, linien: None, feuer: None }, Lage { schuetzen, haeuser, lord_wert: 0.0, brand: HashSet::new(), melder: Vec::new(), feinde: Vec::new(), sperre: HashSet::new(), nah: Vec::new(), platz: HashMap::new(), zuender: HashSet::new(), eigene: Vec::new(), bedrohung: HashMap::new(), beschiesst: HashSet::new(), wege: HashMap::new(), figuren: Vec::new(), wegziel: HashMap::new() }, m, haupt, python)
    }

    /// Mess-Werkzeug (Probe 57, Daniel 23:28 "Ja, Seite festlegen"): plant auf einer echten Runde und zeigt je Seite des Hauptziels das
    /// Feuer an der Stand-Zelle. Nur auf Abruf: GRUPPE_FIXTURE=<datei> cargo test --release seiten_aus_fixture -- --ignored --nocapture
    #[test]
    #[ignore]
    fn seiten_aus_fixture() {
        let pfad = std::env::var("GRUPPE_FIXTURE").expect("GRUPPE_FIXTURE fehlt");
        let text = std::fs::read_to_string(&pfad).unwrap();
        let (w, karte, lage, m, haupt, python) = fixture(&text);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let p = r.planen(&m, haupt);
        eprintln!("Python bester: {}", python);
        for x in p.iter().take(5) {
            eprintln!("Kern: {} | Wert {:.0}", x.text(), r.wert(x, m.iter().map(|q| q.2).fold(1.0, f64::max)));
        }
        let direkt = p.iter().find(|x| x.folge == vec![Ziel::Gebaeude(haupt)]).unwrap();
        let z = &direkt.schritte[0].zellen;
        eprintln!("direkt: Stand-Zelle {:?} (Mitte {:?}), Weg {:?}", z[z.len() - 2], r.mitte(z[z.len() - 2]), z);
        let zo = r.ort(Ziel::Gebaeude(haupt)).unwrap();
        let ziele = r.ziel_zellen(Ziel::Gebaeude(haupt), zo);
        let mut rand: Vec<(i32, i32)> = Vec::new();
        for c in &ziele {
            for &(_, dx, dy) in RICHTUNG.iter() {
                let n = (c.0 + dx, c.1 + dy);
                if !ziele.contains(&n) && !rand.contains(&n) {
                    rand.push(n);
                }
            }
        }
        rand.sort();
        for c in rand {
            let mitte = r.mitte(c);
            eprintln!("Stand-Zelle {:?} Mitte {:?}: Feuer je Takt {:.1}, frei {}", c, mitte, r.feuer_an(&[], mitte, None), r.zelle_frei(c));
        }
        if let Ok(p) = std::env::var("GRUPPE_PUNKT") {
            let v: Vec<i32> = p.split(',').map(|x| x.trim().parse().unwrap()).collect();
            let q = r.quellen_von((v[0], v[1])).clone();
            eprintln!("Quellen an {:?}: {:?}", (v[0], v[1]), q.iter().map(|(n, d)| format!("{}:{:.1}", n, d)).collect::<Vec<_>>());
            for sch in &lage.schuetzen {
                let d2 = ((sch.ort.0 - v[0]).pow(2) + (sch.ort.1 - v[1]).pow(2)) as f64;
                if d2.sqrt() <= 45.0 && !q.iter().any(|(n, _)| *n == sch.nr) {
                    let steht = karte.geb(sch.ort.0, sch.ort.1);
                    eprintln!("  ohne Feuer: Schuetze {} bei {:?} Abstand {:.1}, steht auf Gebaeude {}, Linie frei {}", sch.nr, sch.ort, d2.sqrt(), steht,
                              r.linie_frei(sch.ort, steht, (v[0], v[1])));
                }
            }
        }
    }

    #[test]
    fn echte_runde_probe42_rechenzeit_und_gleicher_plan_wie_python() {
        let (w, karte, lage, m, haupt, python) = fixture(include_str!("../tests/daten/gruppe_probe42_t1769.txt"));
        let t0 = std::time::Instant::now();
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let p = r.planen(&m, haupt);
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        let rust: Vec<String> = p[0].folge.iter().map(|z| match z { Ziel::Einheit(n) => format!("e{}", n), Ziel::Gebaeude(n) => format!("g{}", n) }).collect();
        eprintln!("Kern-Planung Probe 42 Takt 1769: {} Folgen in {:.1} ms (Release-Test), {} Feuerwerte; bester {}; Python bester {}", p.len(), ms,
                  r.zaehler_feuer, p[0].text(), python);
        assert_eq!(rust.join(" "), python, "Kern und Python waehlen verschieden");
    }

    /// Kern 133 Messung (Daniel 22.11. 19:24 "mach minimales grid"): Rechenzeit derselben echten Runde je Rastergroesse. Ausfuehren:
    #[test]
    fn korridor_aus_den_werten_plant_wie_volles_raster_1_kern138() {
        // Kern 138: die Werte-Zeile "korridor 4 1" schaltet die Suche im Streifen ein; auf Probe 42 entsteht derselbe Plan wie mit voller
        // Suche (Schatten-Vergleich: 56 von 58 Lagen gleich), und es gibt ihn ueberhaupt (kein stiller Rueckfall auf nichts)
        let (mut w, karte, lage, m, haupt, _) = fixture(include_str!("../tests/daten/gruppe_probe42_t1769.txt"));
        let mit = Werte::lesen(&(werte_text() + "korridor 4 1
")).unwrap();
        assert_eq!((mit.korridor_grob, mit.korridor), (4, 1));
        w.zelle = 1;
        let voll = Rechner::neu(&karte, &w, &lage, 2).planen(&m, haupt)[0].text();
        w.korridor_grob = 4;
        w.korridor = 1;
        let streifen = Rechner::neu(&karte, &w, &lage, 2).planen(&m, haupt)[0].text();
        assert_eq!(streifen, voll);
        assert!(streifen.contains("faellt nach"), "{}", streifen);
    }

    #[test]
    fn geteilte_sichtlinien_aendern_den_plan_nicht_kern137() {
        // Kern 137: der Sichtlinien-Speicher der Karte ist nur schneller - Probe 42 plant mit und ohne ihn genau dasselbe, auch beim
        // zweiten Plan, der die Linien des ersten liest
        let (w, karte, lage, m, haupt, _) = fixture(include_str!("../tests/daten/gruppe_probe42_t1769.txt"));
        let ohne = Rechner::neu(&karte, &w, &lage, 2).planen(&m, haupt).iter().map(|p| p.text()).collect::<Vec<_>>();
        let mut mit_karte = karte;
        mit_karte.linien = Some(std::cell::RefCell::new(HashMap::new()));
        mit_karte.feuer = Some(std::cell::RefCell::new(HashMap::new())); // Kern 138
        for runde in 0..2 {
            let mit = Rechner::neu(&mit_karte, &w, &lage, 2).planen(&m, haupt).iter().map(|p| p.text()).collect::<Vec<_>>();
            assert_eq!(mit, ohne, "Runde {}", runde);
        }
        assert!(!mit_karte.linien.as_ref().unwrap().borrow().is_empty(), "der Speicher wurde benutzt");
        assert!(!mit_karte.feuer.as_ref().unwrap().borrow().is_empty(), "das Feuer wurde geteilt");
    }

    /// Kern 137: Raster 1 mit geteilten Sichtlinien - wie im Spiel mehrere Plaene in einem Takt auf derselben Karte
    /// cargo test --release rasterzeit_geteilt -- --ignored --nocapture
    #[test]
    #[ignore]
    fn rasterzeit_geteilt_kern137() {
        for (name, z, kg, kb) in [("R4", 4, 0, 0), ("R1", 1, 0, 0), ("K1", 1, 4, 1), ("K2", 1, 4, 2)] {
            let (mut w, karte, lage, m, haupt, _) = fixture(include_str!("../tests/daten/gruppe_probe42_t1769.txt"));
            w.zelle = z;
            w.korridor_grob = kg;
            w.korridor = kb;
            let mut k = karte;
            k.linien = Some(std::cell::RefCell::new(HashMap::new()));
            k.feuer = Some(std::cell::RefCell::new(HashMap::new())); // Kern 138
            let mut zeiten = Vec::new();
            let mut text = String::new();
            for _ in 0..5 {
                let t0 = std::time::Instant::now();
                let mut r = Rechner::neu(&k, &w, &lage, 2);
                text = r.planen(&m, haupt).first().map(|x| x.text()).unwrap_or_default();
                zeiten.push(t0.elapsed().as_secs_f64() * 1000.0);
            }
            eprintln!("GETEILT {}: {:?} ms - {}", name, zeiten.iter().map(|x| (x * 10.0).round() / 10.0).collect::<Vec<_>>(), &text[..text.len().min(120)]);
        }
    }

    /// cargo test --release rasterzeit -- --ignored --nocapture
    #[test]
    #[ignore]
    fn rasterzeit_probe42_kern133() {
        for z in [4, 2, 1] {
            let (mut w, karte, lage, m, haupt, _) = fixture(include_str!("../tests/daten/gruppe_probe42_t1769.txt"));
            w.zelle = z;
            let mut zeiten = Vec::new();
            let mut text = String::new();
            for _ in 0..3 {
                let t0 = std::time::Instant::now();
                let mut r = Rechner::neu(&karte, &w, &lage, 2);
                let p = r.planen(&m, haupt);
                zeiten.push(t0.elapsed().as_secs_f64() * 1000.0);
                text = p.first().map(|x| x.text()).unwrap_or_default();
            }
            eprintln!("RASTER {}: {:.1} / {:.1} / {:.1} ms - {}", z, zeiten[0], zeiten[1], zeiten[2], &text[..text.len().min(160)]);
            // eine einzelne Laufkette (wie sie Befehle bekommen): vom ersten Mitglied zum Ziel
            let mut r = Rechner::neu(&karte, &w, &lage, 2);
            let ziel = r.ort(Ziel::Gebaeude(haupt)).unwrap();
            let t0 = std::time::Instant::now();
            let (k, s) = r.laufkette_schaden(m[0].1, ziel);
            eprintln!("LAUFKETTE {}: {:.1} ms, {} Wegpunkte, Schaden {:.0}", z, t0.elapsed().as_secs_f64() * 1000.0, k.len(), s);
        }
    }

    /// Kern 133 Schatten-Vergleich (Daniel 22.11. 19:51; Vorhersage data/research/sichtformel_20261122/schatten_vergleich_vorhersage.md):
    /// Ziel Kornspeicher 4x4 bei (100,100), eine Holzfaellerhuette 3x3 an einer Seite, Bogenschuetzen aus 1-3 Richtungen; je Lage, Kopfzahl
    /// und Raster: Feuer am gewaehlten Stand und ueber den Platzbedarf, dazu das kleinste Feuer, das irgendein Feld an der Zielkante haette.
    /// Ausfuehren: cargo test --release schatten_vergleich -- --ignored --nocapture
    #[test]
    #[ignore]
    fn schatten_vergleich_kern133() {
        let huetten = [("Nord", (100, 96)), ("Ost", (105, 100)), ("Sued", (100, 105)), ("West", (96, 100))];
        let schuetzen_lagen: [(&str, Vec<(i32, i32)>); 6] = [
            ("O15", vec![(119, 101)]),
            ("O30", vec![(134, 101)]),
            ("O15+N15", vec![(119, 101), (101, 84)]),
            ("O15+W15", vec![(119, 101), (84, 101)]),
            ("NO20", vec![(116, 85)]),
            ("O15+N15+W15", vec![(119, 101), (101, 84), (84, 101)]),
        ];
        for (hname, h) in huetten {
            for (sname, schuetzen) in &schuetzen_lagen {
                for n in [1usize, 3, 7] {
                    let mut zeile = format!("SCHATTEN Huette {:4} Schuetzen {:12} Koepfe {}:", hname, sname, n);
                    let mut folge4: Option<Vec<Ziel>> = None;
                    // Kern 138: dazu Raster 1 im Korridor (K1/K2: Streifen von 1/2 groben Zellen zu 4 Feldern um den groben Weg)
                    for (name, z, kg, kb) in [("R4", 4, 0, 0), ("R1", 1, 0, 0), ("K1", 1, 4, 1), ("K2", 1, 4, 2)] {
                        let mut geb = HashMap::new();
                        let mut wand = HashSet::new();
                        for x in 100..104 {
                            for y in 100..104 {
                                geb.insert((x, y), 7);
                                wand.insert((x, y));
                            }
                        }
                        for x in h.0..h.0 + 3 {
                            for y in h.1..h.1 + 3 {
                                geb.insert((x, y), 99);
                                wand.insert((x, y));
                            }
                        }
                        let karte = Test { geb, wand };
                        let mut w = Werte::lesen(&(werte_text() + "gefahr 22 45
")).unwrap();
                        w.zelle = z;
                        w.korridor_grob = kg;
                        w.korridor = kb;
                        let mut welt = Welt::neu();
                        welt.einheiten = schuetzen.iter().enumerate().map(|(i, p)| bogen(50 + i as i32, p.0, p.1)).collect();
                        welt.gebaeude = vec![
                            Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 100, y: 100, leben: 300, ..Default::default() },
                            Gebaeude { nr: 99, besitzer: 1, typ: 3, x: h.0 as i16, y: h.1 as i16, leben: 60, ..Default::default() },
                        ];
                        let lage = Gruppe::lage_aus(&welt, &w, 2);
                        let m: Vec<(i32, (i32, i32), f64)> = (0..n).map(|i| (10 + i as i32, (60 + i as i32, 140), 12500.0)).collect();
                        let t0 = std::time::Instant::now();
                        let mut r = Rechner::neu(&karte, &w, &lage, 2);
                        let p = r.planen(&m, 7);
                        let ms = t0.elapsed().as_secs_f64() * 1000.0;
                        // der Schritt, der das Gebaeude angreift (vorher kann der Plan Schuetzen jagen)
                        let Some(s0) = p.first().and_then(|p| p.schritte.iter().find(|s| s.ziel == Ziel::Gebaeude(7))) else {
                            zeile += &format!(" | {} kein Plan", name);
                            continue;
                        };
                        let stand = if s0.zellen.len() >= 2 { r.ziel_feld(s0.zellen[s0.zellen.len() - 2]) } else { r.mitte(s0.zellen[0]) };
                        // wer vor dem Gebaeudeschritt getoetet wurde, schiesst am Stand nicht mehr (bis 22.11. 20:15 zaehlte er mit - Fehler der Messung)
                        let mut tot_g: Vec<i32> = p[0].schritte.iter().take_while(|s| s.ziel != Ziel::Gebaeude(7)).filter_map(|s| match s.ziel { Ziel::Einheit(nr) => Some(nr), _ => None }).collect();
                        tot_g.sort_unstable();
                        let dr = Rechner::<Test>::dicht_r(&w, n);
                        let mut platz = 0.0;
                        for dx in -dr..=dr {
                            for dy in -dr..=dr {
                                let q = (stand.0 + dx, stand.1 + dy);
                                if karte.link(q.0, q.1) != 0 {
                                    platz += r.feuer_an(&tot_g, q, None);
                                }
                            }
                        }
                        let platz = platz / ((2 * dr + 1) * (2 * dr + 1)) as f64 * n as f64;
                        // bestes Feld an der Zielkante (feldgenau, unabhaengig vom Raster)
                        let mut best = f64::MAX;
                        for x in 99..105 {
                            for y in 99..105 {
                                if (100..104).contains(&x) && (100..104).contains(&y) || karte.link(x, y) == 0 {
                                    continue;
                                }
                                best = best.min(r.feuer_an(&tot_g, (x, y), None));
                            }
                        }
                        // Kern 134: dazu das Feuer, das der Kern selbst fuer die Gruppe am Stand rechnet (die n naechsten Felder)
                        let gruppe = r.feuer_platz(&tot_g, stand);
                        zeile += &format!(" | {} Stand {:?} Feuer {:.1} Platz {:.1} Gruppe {:.1} Rest {:.0} ({:.0} ms)", name, stand, r.feuer_an(&tot_g, stand, None), platz, gruppe, p[0].rest, ms);
                        // Ursache "Raster 1 plant schlechter" (22.11. 20:10): jedes Raster bewertet sich mit seiner eigenen Feuerkarte - darum den GANZEN
                        // Plan bis zum Fall des Ziels mit DERSELBEN feinen Rechnung (Feld fuer Feld) nachbewerten: Weg von Zellmitte zu Zellmitte Feld um
                        // Feld, je Feld Feuer x Lauftempo, am Stand Gruppenfeuer x Arbeit, wer vorher getoetet wurde schiesst nicht mehr
                        let mut w1 = w.clone();
                        w1.zelle = 1;
                        let mut rf = Rechner::neu(&karte, &w1, &lage, 2);
                        rf.koepfe = n as f64;
                        let tz = w.tempo * z as f64;
                        let (mut fein, mut eigen, mut zeit_fein, mut gesperrt, mut nach_summe) = (0.0, 0.0, 0.0, 0, 0);
                        let mut tot_s: Vec<i32> = Vec::new();
                        for s in &p[0].schritte {
                            let mut felder = vec![r.mitte(s.zellen[0])];
                            for c in &s.zellen[1..s.zellen.len().saturating_sub(1).max(1)] {
                                let ziel = r.mitte(*c);
                                while *felder.last().unwrap() != ziel {
                                    let l = *felder.last().unwrap();
                                    felder.push((l.0 + (ziel.0 - l.0).signum(), l.1 + (ziel.1 - l.1).signum()));
                                }
                            }
                            // Kern-Raster zaehlt den letzten Schritt in die Zielzelle nicht: feldgenau bis direkt ans Ziel weiterlaufen - an eine
                            // Einheit bis daneben, an ein Gebaeude bis vor das erste unbegehbare Feld
                            let ziel_m = match s.ziel {
                                Ziel::Einheit(nr) => lage.schuetzen.iter().find(|x| x.nr == nr).map(|x| x.ort).unwrap(),
                                _ => r.mitte(*s.zellen.last().unwrap()),
                            };
                            let lauf_vorher = felder.len();
                            loop {
                                let l = *felder.last().unwrap();
                                if (ziel_m.0 - l.0).abs().max((ziel_m.1 - l.1).abs()) <= 1 {
                                    break;
                                }
                                let nf = (l.0 + (ziel_m.0 - l.0).signum(), l.1 + (ziel_m.1 - l.1).signum());
                                if karte.link(nf.0, nf.1) == 0 {
                                    break;
                                }
                                felder.push(nf);
                            }
                            let nachgelaufen = felder.len() - lauf_vorher;
                            gesperrt += felder.iter().filter(|f| karte.link(f.0, f.1) == 0).count();
                            fein += rf.feuer_an(&tot_s, felder[0], None) * w.tempo / 2.0;
                            for f in &felder[1..] {
                                fein += rf.feuer_an(&tot_s, *f, None) * w.tempo;
                            }
                            let arbeit = s.takte - (s.zellen.len() - 1) as f64 * tz;
                            zeit_fein += (felder.len() - 1) as f64 * w.tempo + arbeit; // bis direkt ans Ziel gelaufen
                            nach_summe += nachgelaufen;
                            fein += rf.feuer_platz(&tot_s, *felder.last().unwrap()) * w.steht() * arbeit;
                            eigen += s.schaden;
                            if let Ziel::Einheit(nr) = s.ziel {
                                tot_s.push(nr);
                                tot_s.sort_unstable();
                            }
                        }
                        // Planwert (wert) mit dem feinen Rest-Leben, Fallzeit und Beute wie geplant
                        let leben0 = n as f64 * 12500.0;
                        let mut pf = p[0].clone();
                        pf.rest = leben0 - fein;
                        pf.fall = pf.fall.map(|_| zeit_fein);
                        if name == "R4" {
                            folge4 = Some(p[0].folge.clone());
                        } else if let (Some(f4), "R1") = (&folge4, name) {
                            // Gegenprobe: Raster 1 rechnet die Folge, die Raster 4 gewaehlt hat
                            let (st, le, ei) = r.vorbereiten(&m, Ziel::Gebaeude(7)).unwrap();
                            let q = r.simulieren(st, le, ei, f4);
                            zeile += &format!(" R1mitFolgeR4 Schaden {:.0} Wert {:.0} Fall {:.0} Folge {:?}/{:?}", le - q.rest, r.wert(&q, ei), q.fall.unwrap_or(-1.0), f4, p[0].folge);
                        }
                        zeile += &format!(" Fein {:.0} eigen {:.0} Schritte {} Wert {:.0} WertFein {:.0} Fall {:.0} FallFein {:.0} unbegehbar {} nachgelaufen {}", fein, eigen, p[0].schritte.len(), r.wert(&p[0], 12500.0), r.wert(&pf, 12500.0), p[0].fall.unwrap_or(-1.0), zeit_fein, gesperrt, nach_summe);
                        if name == "R1" {
                            zeile += &format!(" | bestes Kantenfeld {:.1}", best);
                        }
                    }
                    eprintln!("{}", zeile);
                }
            }
        }
    }

    #[test]
    fn wegpunkte_nur_wo_noetig_auch_bei_zelle_1_lauf133_kern140() {
        // Lauf 133: Speertraeger 215 bekam bei Zelle 1 Ketten mit 33-39 Wegpunkten (jeder Knick des feinen Wegs). Auf freiem Feld ohne
        // Gefahr darf nur der Hoechstabstand Wegpunkte erzeugen - und die Zahl haengt nicht am Raster
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let welt = Welt::neu();
        let mut zahl = Vec::new();
        for z in [4, 1] {
            let mut w = Werte::lesen(&werte_text()).unwrap();
            w.zelle = z;
            let lage = Gruppe::lage_aus(&welt, &w, 2);
            let mut r = Rechner::neu(&karte, &w, &lage, 2);
            let kette = r.laufkette((100, 100), (160, 123));
            let felder = 60;
            assert!(kette.len() <= (felder / w.wegpunkt_abstand as usize) + 2, "Zelle {}: {} Wegpunkte fuer {} Felder: {:?}", z, kette.len(), felder, kette);
            zahl.push(kette.len());
        }
        assert!(zahl[1] <= zahl[0] + 1, "Zelle 1 braucht nicht mehr Wegpunkte als Zelle 4: {:?}", zahl);
        // eine Wand quer im Weg: der Wegpunkt an ihrem Ende bleibt (die gerade Linie ginge durch die Wand)
        // lang genug, dass der Weg eng um ihre Spitze muss - dort wuerde eine gerade Abkuerzung die Wand schneiden (Negativlauf 4)
        // (die Wand muss in den Suchrahmen passen: rand 30 um Start und Ziel)
        let wand: HashSet<(i32, i32)> = (75..=125).map(|y| (130, y)).collect();
        let karte2 = Test { geb: HashMap::new(), wand: wand.clone() };
        let mut w = Werte::lesen(&werte_text()).unwrap();
        w.zelle = 1;
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte2, &w, &lage, 2);
        let kette = r.laufkette((100, 100), (160, 100));
        let mut weg = vec![(100, 100)];
        weg.extend(kette.iter().map(|a| (a.a, a.b)));
        for p in weg.windows(2) {
            let (mut x, mut y) = p[0];
            while (x, y) != p[1] {
                x += (p[1].0 - x).signum();
                y += (p[1].1 - y).signum();
                assert!(!wand.contains(&(x, y)), "Linie {:?} -> {:?} geht durch die Wand: {:?}", p[0], p[1], kette);
            }
        }
        assert!(kette.len() >= 2, "um die Wand braucht es Wegpunkte: {:?}", kette);
    }

    #[test]
    fn umweg_ist_fortschritt_messlauf134b_kern144() {
        // Messlauf 134b Takt 456: die Speertraeger 215, 217 und 219 liefen ihren Weg zuerst um ein Hindernis herum - weg vom Sammelpunkt -
        // und der Waechter hielt nach 50 Takten mit KEIN FORTSCHRITT an. Hier: eine nach Westen offene Mulde, das Ziel liegt im Osten.
        // Die Einheit geht ein Feld je 6 Takte (10 Felder nach Westen = 60 Takte ohne kuerzere Luftlinie) - kein Halt
        let mut w = Werte::lesen(&(werte_text() + "halt 1
")).unwrap();
        w.nachsehen = 20;
        w.zelle = 1; // wie im Spiel; bei Zelle 4 gilt eine Zelle mit einer 1 Feld dicken Wand als frei und der Weg ginge hindurch
        let mut wand: HashSet<(i32, i32)> = (90..=110).map(|y| (110, y)).collect();
        wand.extend((96..=110).flat_map(|x| [(x, 90), (x, 110)]));
        let karte = Test { geb: HashMap::new(), wand };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 105, 100)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 160, y: 100, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let mut kette: Vec<Auftrag> = Vec::new();
        let mut westlichster = 105;
        for t in 1..200 {
            let (b, _) = g.takt(&welt, &karte, t);
            if let Some((_, k, _)) = b.iter().find(|x| x.0 == 10) {
                kette = k.clone();
            }
            let e = &mut welt.einheiten[0];
            while kette.first().is_some_and(|a| a.art == LAUF && (a.a, a.b) == (e.x, e.y)) {
                kette.remove(0);
            }
            if let Some(a) = kette.first().filter(|a| a.art == LAUF) {
                e.laufx = a.a as _;
                e.laufy = a.b as _;
                e.zustand = 101;
                if t % 6 == 0 {
                    e.x += (a.a - e.x).signum();
                    e.y += (a.b - e.y).signum();
                }
            }
            westlichster = westlichster.min(e.x);
            assert!(g.halt_grund.is_none(), "Takt {} bei ({}, {}): {:?}", t, e.x, e.y, g.halt_grund);
        }
        assert!(westlichster <= 95, "Vorbedingung: der Weg fuehrt erst nach Westen aus der Mulde (bis x {})", westlichster);
    }

    #[test]
    fn waagerecht_laufen_ist_fortschritt_messlauf135_kern145() {
        // Messlauf 135 Takt 578: 214 lief waagerecht (y gleich), der Wegpunkt lag schraeg - Schachdistanz zu Sammelpunkt und Wegpunkt blieb
        // gleich, der Waechter hielt an. Hier: das Ziel liegt 30 Felder rechts und 100 Felder unten; die Einheit geht erst nur nach rechts,
        // ein Feld je 10 Takte, 100 Takte lang - kein Halt
        let mut w = Werte::lesen(&(werte_text() + "halt 1
")).unwrap();
        w.nachsehen = 20;
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 130, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let mut kette: Vec<Auftrag> = Vec::new();
        for t in 1..110 {
            let (b, _) = g.takt(&welt, &karte, t);
            if let Some((_, k, _)) = b.iter().find(|x| x.0 == 10) {
                kette = k.clone();
            }
            let e = &mut welt.einheiten[0];
            if let Some(a) = kette.first().filter(|a| a.art == LAUF) {
                e.laufx = a.a as _;
                e.laufy = a.b as _;
                e.zustand = 101;
                if t % 10 == 0 {
                    e.x += 1; // nur waagerecht, wie 214 an der Burg entlang
                }
            }
            assert!(g.halt_grund.is_none(), "Takt {} bei ({}, {}): {:?}", t, e.x, e.y, g.halt_grund);
        }
        assert_eq!(welt.einheiten[0].y, 100);
    }

    #[test]
    fn kein_fortschritt_haelt_an_lauf133_kern140() {
        // Lauf 133: 218 stand 4.000 Takte 6 Felder vor dem Sammelpunkt, "neuer Weg" kam 80-mal. Waechter 2: wer laeuft (das Spiel nimmt den
        // Befehl an, das Laufziel stimmt) und trotzdem nicht naeher kommt, haelt das Spiel an - ohne Waechter 1 (der Befehl wirkt ja)
        let mut w = Werte::lesen(&(werte_text() + "halt 1
")).unwrap();
        w.nachsehen = 20;
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let mut halt = None;
        for t in 1..400 {
            let (b, _) = g.takt(&welt, &karte, t);
            // die Einheiten uebernehmen das Laufziel, treten aber auf der Stelle (Zustand wechselt, damit es kein "abgelehnt" ist)
            for (nr, kette, _) in &b {
                if let (Some(e), Some(a)) = (welt.einheiten.iter_mut().find(|e| e.nr == *nr), kette.first()) {
                    if a.art == LAUF {
                        e.laufx = a.a as _;
                        e.laufy = a.b as _;
                        e.zustand = 101;
                    }
                }
            }
            if let Some(x) = g.halt_grund.take() {
                halt = Some((t, x));
                break;
            }
        }
        let (_, grund) = halt.expect("Stillstand haelt an");
        assert!(grund.contains("KEIN FORTSCHRITT"), "{}", grund);
    }

    #[test]
    fn laufziel_springt_hin_und_her_haelt_an_kern140() {
        // Waechter 3: dasselbe Mitglied bekommt A, B, A, B als Laufziel - beim zweiten Sprung zurueck Halt (Grenze 2: eigene Wahl)
        let w = Werte::lesen(&(werte_text() + "halt 1
")).unwrap();
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let (a, b) = ((120, 100), (100, 120));
        let mut halt = None;
        for (i, k) in [a, b, a, b, a].iter().enumerate() {
            g.laufziel_merken(10, *k, i as i32 + 1, if i % 2 == 0 { "Quelle A" } else { "Quelle B" });
            if let Some(x) = g.halt_grund.take() {
                halt = Some((i, x));
                break;
            }
        }
        let (i, grund) = halt.expect("Hin und Her haelt an");
        assert!(grund.contains("ZIEL SPRINGT Einheit 10") && i == 3, "Schritt {}: {}", i, grund);
    }

    #[test]
    fn abgelehnter_befehl_haelt_sofort_an_lauf133_kern140() {
        // Lauf 133: 219 bekam 183-mal denselben Laufbefehl und stand 3.640 Takte unveraendert. Waechter 1 (Daniel 21:24 "erste Ablehnung =
        // sofort Halt"): sieht die Einheit beim Nachsehen genauso aus wie beim Befehl und folgt ihm nicht, haelt das Spiel an
        let mut w = Werte::lesen(&(werte_text() + "halt 1
")).unwrap();
        w.nachsehen = 20;
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let mut halt = None;
        for t in 1..60 {
            g.takt(&welt, &karte, t);
            if let Some(x) = g.halt_grund.take() {
                halt = Some((t, x));
                break;
            }
        }
        let (t, grund) = halt.expect("ein Befehl ohne jede Wirkung haelt an");
        assert!(grund.contains("BEFEHL ABGELEHNT Einheit 10"), "{}", grund);
        assert!(t <= 1 + 20 + 2, "beim ersten Nachsehen, nicht erst nach vielen Wiederholungen: Takt {}", t);
        // Gegenstueck: die Einheit nimmt den Befehl an (laeuft los) - kein Halt
        let mut w2 = Werte::lesen(&(werte_text() + "halt 1
")).unwrap();
        w2.nachsehen = 20;
        let mut g2 = Gruppe::neu(w2, 7, 24, 2, 5);
        for t in 1..60 {
            let (b, _) = g2.takt(&welt, &karte, t);
            for (nr, kette, _) in &b {
                if let (Some(e), Some(a)) = (welt.einheiten.iter_mut().find(|e| e.nr == *nr), kette.first()) {
                    if a.art == LAUF {
                        e.laufx = a.a as _;
                        e.laufy = a.b as _;
                        e.x += (a.a - e.x).signum();
                        e.y += (a.b - e.y).signum();
                    }
                }
            }
            assert!(g2.halt_grund.is_none(), "Takt {}: {:?}", t, g2.halt_grund);
        }
    }

    #[test]
    fn stand_bleibt_auch_nah_am_sammelpunkt_lauf132_kern139() {
        // Lauf 132 Takt 4829: 218 am Sammelpunkt (218, 233), Kette nur [Stand, Angriff auf 100] - der Stand fiel weg, weil er naeher als
        // sammel_r lag; das Spiel stellte 218 an (218, 230), 2 Felder neben Arbeiter 277
        let kette = vec![Auftrag { art: LAUF, a: 219, b: 231 }, Auftrag { art: ANGRIFF_GEBAEUDE, a: 100, b: 0 }];
        assert_eq!(ab_hier(&kette, (218, 233), 6, Some((221, 230))), kette.clone(), "der Stand bleibt");
        assert_eq!(ab_hier(&kette, (219, 231), 6, Some((221, 230))), kette[1..].to_vec(), "am Stand nur noch der Angriff");
        // ein Wegpunkt mitten im Weg faellt weiter in sammel_r weg
        let k2 = vec![Auftrag { art: LAUF, a: 210, b: 233 }, Auftrag { art: LAUF, a: 219, b: 231 }, Auftrag { art: ANGRIFF_GEBAEUDE, a: 100, b: 0 }];
        assert_eq!(ab_hier(&k2, (212, 233), 6, Some((221, 230))), k2[1..].to_vec());
    }

    #[test]
    fn gebaeudeangriff_ohne_zielgebaeude_folgt_und_nachschieben_geht_nie_zurueck() {
        // Probe 47 Takt 2922: Laufziel aufs Gebaeude (223, 304), Zielgebaeude 0
        let kette = vec![Auftrag { art: LAUF, a: 182, b: 262 }, Auftrag { art: LAUF, a: 206, b: 286 }, Auftrag { art: ANGRIFF_GEBAEUDE, a: 20, b: 0 }];
        let e = Einheit { nr: 1, laufx: 223, laufy: 304, zielgebaeude: 0, x: 207, y: 283, ..Default::default() };
        assert!(folgt(&e, &kette, 6, Some(((226, 306), 3)), &[]));
        assert!(!folgt(&e, &kette, 6, None, &[]), "ohne Zielort waere es wie in Probe 47");
        // Probe 52: Laufziel auf dem Weg zwischen zwei Wegpunkten
        let e2 = Einheit { nr: 2, laufx: 190, laufy: 270, ..Default::default() };
        let k2 = vec![Auftrag { art: LAUF, a: 198, b: 278 }, Auftrag { art: ANGRIFF_GEBAEUDE, a: 20, b: 0 }];
        assert!(!folgt(&e2, &k2, 6, None, &[]));
        assert!(folgt(&e2, &k2, 6, None, &[(174, 254), (182, 262), (190, 270), (198, 278)]));
        // nachschieben bei (207, 283): nicht zurueck nach (182, 262). Kern 139: (206, 286) ist der letzte Wegpunkt vor dem Angriff, also der
        // Stand (Kern 57) - er bleibt, bis die Einheit genau dort steht (vorher fiel er in 6 Feldern weg: Lauf 132 Takt 4829)
        assert_eq!(ab_hier(&kette, (207, 283), 6, Some((226, 306))), kette[1..].to_vec());
        assert_eq!(ab_hier(&kette, (206, 286), 6, Some((226, 306))), vec![Auftrag { art: ANGRIFF_GEBAEUDE, a: 20, b: 0 }]);
        // zwischen den Wegpunkten: weiter zum zweiten, nicht zurueck zum ersten
        assert_eq!(ab_hier(&kette, (195, 270), 6, Some((226, 306))), kette[1..].to_vec());
        // noch vor dem ersten: die ganze Kette
        assert_eq!(ab_hier(&kette, (150, 230), 6, Some((226, 306))), kette.clone());
    }

    #[test]
    fn gruppe_spammt_durch_kaempfende_mitglieder_laufen_weiter_probe54() {
        // Probe 54: Speertraeger 215 kaempfte ab Takt 2886 gegen Bogenschuetze 210 (Zustand 106) und blieb mit der Gruppe ~370 Takte stehen.
        // Daniel 23:10: "du kannst durch die gegner durchspammen" - der Laufbefehl der Gruppe wird durchgesetzt
        let mut buch = Buch::default();
        let mut welt = Welt::neu();
        welt.einheiten = vec![Einheit { zustand: 106, nahziel: 210, ..speer(215, 208, 288) }];
        let kette = vec![Auftrag { art: LAUF, a: 222, b: 298 }, Auftrag { art: LAUF, a: 226, b: 302 }, Auftrag { art: ANGRIFF_GEBAEUDE, a: 20, b: 0 }];
        let befehle = vec![(215, kette, false)];
        absetzen(&mut buch, &welt, &befehle, 5, 3000);
        let x = buch.naechster().unwrap();
        buch.abgesetzt(x.0, &x.1, 1, 1);
        let gegner = |nr: i32| (nr == 215).then_some(([210, 0], (208, 288)));
        let m = buch.durchsetzen_pruefen(3001, gegner);
        assert!(matches!(m.first(), Some(haende::Durchsetzen::Beginn { nr: 215, gegner: 210, .. })), "{:?}", m);
        let y = buch.naechster().expect("der Laufbefehl kommt im Kampf neu");
        assert_eq!((y.0, y.1), (Auftrag { art: LAUF, a: 222, b: 298 }, vec![215]));
    }

    #[test]
    fn wegpunkt_nie_auf_gesperrtem_feld_probe53() {
        // Probe 53: Holzfaeller 59 auf (198..200, 277..279), Zelle (49, 69) = Felder 196..199 x 276..279 hat 10 von 16 freien Feldern, ihre
        // Mitte (198, 278) ist gesperrt - das Spiel verwarf den Laufbefehl. Weg von (43, 63) schraeg bis (49, 69), dann nach rechts: der Knick
        // liegt in dieser Zelle
        let w = werte();
        let wand: HashSet<(i32, i32)> = (198..=200).flat_map(|x| (277..=279).map(move |y| (x, y))).collect();
        let karte = Test { geb: HashMap::new(), wand: wand.clone() };
        let welt = Welt::neu();
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let zellen: Vec<(i32, i32)> = (0..=6).map(|i| (43 + i, 63 + i)).chain((50..=56).map(|x| (x, 69))).collect();
        let wp = r.wegpunkte(&zellen);
        assert!(!wp.is_empty());
        for p in &wp {
            assert!(!wand.contains(p), "Wegpunkt {:?} liegt im Gebaeude", p);
        }
        let f = r.ziel_feld((49, 69));
        assert!(!wand.contains(&f) && (196..=199).contains(&f.0) && (276..=279).contains(&f.1), "{:?}", f);
        assert_eq!((f.0 - 198).abs().max((f.1 - 278).abs()), 1, "das naechste freie Feld zur Mitte: {:?}", f);
        // freie Zelle: weiter die Mitte
        assert_eq!(r.ziel_feld((10, 10)), (42, 42));
        // Kern 140 (Lauf 133, Speertraeger 219 auf dem unbetretbaren Feld (180, 330)): ist die ganze Zelle zu, das naechste betretbare Feld
        // im Umkreis sammel_r - nie mehr die unbetretbare Mitte
        let zu: HashSet<(i32, i32)> = (36..=43).flat_map(|x| (36..=43).map(move |y| (x, y))).collect();
        let karte2 = Test { geb: HashMap::new(), wand: zu };
        let r2 = Rechner::neu(&karte2, &w, &lage, 2);
        assert_eq!(r2.ziel_feld((10, 10)), (44, 42));
        // Zelle 1 wie in Lauf 133: das eine Feld der Zelle ist zu - das Nachbarfeld
        let mut w1 = w.clone();
        w1.zelle = 1;
        let karte3 = Test { geb: HashMap::new(), wand: [(180, 330)].into_iter().collect() };
        let f1 = Rechner::neu(&karte3, &w1, &lage, 2).ziel_feld((180, 330));
        assert!(f1 != (180, 330) && (f1.0 - 180).abs().max((f1.1 - 330).abs()) == 1, "{:?}", f1);
        // weit und breit kein betretbares Feld: die Mitte bleibt (dann haelt der Waechter an)
        let alles_zu: HashSet<(i32, i32)> = (20..=64).flat_map(|x| (20..=64).map(move |y| (x, y))).collect();
        let karte4 = Test { geb: HashMap::new(), wand: alles_zu };
        assert_eq!(Rechner::neu(&karte4, &w, &lage, 2).ziel_feld((10, 10)), (42, 42));
    }

    #[test]
    fn angriffsseite_mit_dem_wenigsten_feuer_auch_hinter_dem_gebaeude_probe56() {
        // Probe 56: der Kornspeicher 20 bedeckt mehrere Zellen, der Plan kannte nur die Zelle seiner Mitte - die Gegenseite war nie
        // waehlbar. Gebaeude 7 (Groesse 4) auf (202..205, 202..205) = Zellen (50..51, 50..51), Mitte (204, 204) in Zelle (51, 51); ein
        // Schuetze suedlich bei (204, 240) reicht 40 Felder - die Suedkante (y 206) liegt in seinem Feuer, die Nordkante (y 201) nicht.
        // Die Gruppe kommt von Westen: der Plan arbeitet von Norden, und der letzte Wegpunkt vor dem Angriff liegt noerdlich
        let w = werte();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 150, 200 + i)).collect();
        welt.einheiten.push(bogen(50, 204, 240));
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 202, y: 202, leben: 300, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let p = r.planen(&m, 7);
        let direkt = p.iter().find(|x| x.folge == vec![Ziel::Gebaeude(7)]).unwrap();
        let z = &direkt.schritte[0].zellen;
        let stand = z[z.len() - 2];
        assert!(stand.1 < 50, "arbeitet von Norden (Zellen-y < 50): Stand {:?}, Weg {:?}", stand, z);
        // im Takt: die Gruppe steht am Sammelpunkt, der letzte Laufpunkt der Angriffskette liegt auf dieser Seite
        let sp = direkt.sammel;
        for e in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2) {
            (e.x, e.y) = sp;
        }
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        let mut kette_angriff = None;
        for t in 0..40 {
            if g.phase == Phase::Angriff {
                // losgegangen: die Gruppe ist wieder im Westen (sonst stuende sie schon an der feuerfreien Nordseite und braeuchte keinen Weg)
                for (i, e) in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2).enumerate() {
                    (e.x, e.y) = (150, 200 + i as i32);
                }
            }
            let (b, _l) = g.takt(&welt, &karte, t);
            if let Some((_, k, _)) = b.iter().find(|(_, k, _)| k.last().is_some_and(|a| a.art == ANGRIFF_GEBAEUDE)) {
                kette_angriff = Some(k.clone());
                break;
            }
        }
        let k = kette_angriff.expect("keine Angriffskette in 40 Takten");
        let letzter = k[k.len() - 2];
        assert!(letzter.art == LAUF && letzter.b < 202, "letzter Wegpunkt noerdlich der Kante y 202: {:?}", k);
        let stand_feld = r.ziel_feld(stand);
        assert_eq!((letzter.a, letzter.b), stand_feld, "der letzte Wegpunkt ist das Feld der Stand-Zelle {:?}: {:?}", stand, k);
    }

    #[test]
    fn bogenschuetze_am_weg_lohnt_als_beute_probe58() {
        // Daniel 23:44 ("den linken bogenschuetzen beim hinlaufen bekommen"): ein schwacher Bogenschuetze dicht neben dem Weg, sein Feuer kaum
        // der Rede wert - ohne Goldpreise geht die Gruppe direkt zum Kornspeicher, mit ihnen nimmt sie ihn mit (10 Gold wie ein Speertraeger)
        let mit = Werte::lesen(&werte_text().replace("band 22 45 60", "band 22 45 1")).unwrap();
        let ohne = Werte::lesen(&werte_text().replace("band 22 45 60", "band 22 45 1").replace("eigen 24", "eigen 0")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(Einheit { leben: 300, ..bogen(50, 152, 148) });
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let bester = |w: &Werte| {
            let lage = Gruppe::lage_aus(&welt, w, 2);
            let mut r = Rechner::neu(&karte, w, &lage, 2);
            r.planen(&m, 7)[0].folge.clone()
        };
        assert_eq!(bester(&ohne), vec![Ziel::Gebaeude(7)], "ohne Goldpreis lohnt der Umweg nicht");
        assert_eq!(bester(&mit), vec![Ziel::Einheit(50), Ziel::Gebaeude(7)], "mit Goldpreis nimmt die Gruppe ihn mit");
    }

    #[test]
    fn warten_zaehlt_nicht_ein_ferner_harmloser_schuetze_lohnt_lauf_kriegsfuerst() {
        // Lauf gegen den Kriegsfuerst (18.11.): ab Takt 6576 griff die Gruppe nicht mehr an - Warten zaehlte die Mitglieder bis zum Horizont.
        // Ein schwacher Bogenschuetze weit weg kostet Zeit, aber kein Leben: der Tausch (10 Gold gegen nichts) lohnt
        let w = Werte::lesen(&werte_text().replace("band 22 45 60", "band 22 45 1")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(Einheit { leben: 300, ..bogen(80, 300, 300) });
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let (p, ohne) = r.folge_danach(&m, &[Ziel::Einheit(80)]);
        let p = p.expect("der Tausch lohnt");
        assert_eq!(p.folge, vec![Ziel::Einheit(80)]);
        assert!(r.wert(&p, 12500.0) < ohne, "frueher haette Warten gewonnen: {:.0} gegen {:.0}", r.wert(&p, 12500.0), ohne);
    }

    #[test]
    fn der_lord_zaehlt_mit_allem_was_mit_ihm_faellt_und_nur_wenn_die_gruppe_ihn_toetet() {
        // Daniel 18.11. 00:06 "schnellste killzeit", 00:18 "wenn ein sieg nicht machbar ist gegen den lord ist das ein suizid abkommen"
        let w = Werte::lesen(&(werte_text() + "lord 55\n")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(Einheit { nr: 90, besitzer: 1, typ: 55, x: 150, y: 150, leben: 10000, zustand: 1, ..Default::default() });
        welt.einheiten.push(Einheit { leben: 300, ..bogen(50, 300, 300) });
        welt.gebaeude = vec![Gebaeude { nr: 9, besitzer: 1, typ: 32, x: 250, y: 250, leben: 200, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        assert_eq!(lage.lord_wert, 50.0 + 10.0, "Gebaeude 9 (Wert 50) und Bogenschuetze 50 (10 Gold)");
        assert!(lage.schuetzen.iter().any(|s| s.nr == 90), "der Lord ist ein Ziel");
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        assert_eq!(r.feuer_an(&[], (150, 152), None), 0.0, "der Lord schiesst nicht");
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let (p, _) = r.folge_danach(&m, &[Ziel::Einheit(90), Ziel::Gebaeude(9)]);
        let p = p.expect("der Lord lohnt");
        assert_eq!(p.folge[0], Ziel::Einheit(90), "{}", p.text());
        // ein Lord, den die Gruppe nicht toeten kann (sie stirbt vorher im Feuer), ist kein Ziel
        welt.einheiten.extend((0..12).map(|i| bogen(200 + i, 140 + i, 145)));
        let lage2 = Gruppe::lage_aus(&welt, &w, 2);
        let mut r2 = Rechner::neu(&karte, &w, &lage2, 2);
        let (p2, _) = r2.folge_danach(&m, &[Ziel::Einheit(90)]);
        assert!(p2.is_none(), "Selbstmord: {:?}", p2.map(|x| x.text()));
    }

    #[test]
    fn der_lord_schlaegt_zurueck_kein_selbstmord_lauf_rotkaeppchen() {
        // Lauf Rotkaeppchen (18.11.): Lord 3 mit 75.000 Leben, die Gruppe griff ihn an und schrumpfte bis Takt 3466 von 7 auf 1. Gemessen
        // (wirkung.Wissen.dps): Lord gegen Speertraeger 150 je Takt, Speertraeger gegen Lord 26,75. 7 brauchen ~400 Takte, verlieren dabei
        // ~60.000 Leben, knapp 5 Mitglieder - der Tausch lohnt nicht, wenn mit dem Lord weniger faellt (hier ein Gebaeude mit 40)
        let text = werte_text().replace("wert_gebaeude 32 50", "wert_gebaeude 32 40") + "lord 55\ndps_gegen 55 26.75\n";
        let mit = Werte::lesen(&(text.clone() + "gegenwehr 55 150\n")).unwrap();
        let ohne = Werte::lesen(&text).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(Einheit { nr: 3, besitzer: 1, typ: 55, x: 130, y: 130, leben: 75000, zustand: 1, ..Default::default() });
        welt.gebaeude = vec![Gebaeude { nr: 9, besitzer: 1, typ: 32, x: 250, y: 250, leben: 200, ..Default::default() }];
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let folge = |w: &Werte| {
            let lage = Gruppe::lage_aus(&welt, w, 2);
            let mut r = Rechner::neu(&karte, w, &lage, 2);
            r.folge_danach(&m, &[Ziel::Einheit(3)]).0.map(|p| p.text())
        };
        assert!(folge(&ohne).is_some(), "ohne Gegenwehr haette der Plan den Lord angegriffen (wie im Lauf)");
        assert_eq!(folge(&mit), None, "mit Gegenwehr ist das Selbstmord");
    }

    #[test]
    fn lord_zuerst_vor_dem_kornspeicher_kern162() {
        // Versuch 5 (24.11.2026): 134 Assassinen sammelten fuer den Kornspeicher, der Lord (38.527 Leben, 1 Schleuderer) stand nie zur Wahl;
        // Daniel 22:08 "man kann den lord kille auch ohne den kornespiecher zu zerstören"
        let text = werte_text() + "lord 55
dps_gegen 55 26.75
gegenwehr 55 150
";
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(Einheit { nr: 3, besitzer: 1, typ: 55, x: 130, y: 100, leben: 2000, zustand: 1, ..Default::default() });
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(Werte::lesen(&text).unwrap(), 7, 24, 2, 5);
        let (_, log) = g.takt(&welt, &karte, 1);
        assert_eq!(g.jagd, 3, "schwacher Lord: sofort jagen, vor dem Kornspeicher {:?}", log);
        assert!(log.iter().any(|z| z.contains("LORD ZUERST")), "{:?}", log);
        // Gegenprobe (Lauf Rotkaeppchen 18.11.): Lord mit 150.000 Leben und Gegenwehr 150 - die 7 Speertraeger fielen vorher -> kein Lord-Ziel
        welt.einheiten.last_mut().unwrap().leben = 150000;
        let mut g2 = Gruppe::neu(Werte::lesen(&text).unwrap(), 7, 24, 2, 5);
        let (_, log2) = g2.takt(&welt, &karte, 1);
        assert_ne!(g2.jagd, 3, "{:?}", log2);
        assert!(log2.iter().any(|z| z.contains("Lord-Pruefung")), "die Pruefung laeuft und sagt, warum nicht: {:?}", log2);
        // Kern 170 (Daniel 23:36/23:38): kommt ein Feind auf ein eigenes Gebaeude zu, jagt die Gruppe den Lord WEITER (Kern 165 liess sie ruhen)
        let text3 = text.clone() + "nahkampf 24 25\nbewaffnet 24\nverteidigen_r 8\nverteidigen_ziel_r 6\nanmarsch_r 40\n";
        welt.einheiten.last_mut().unwrap().leben = 2000;
        welt.gebaeude.push(Gebaeude { nr: 8, besitzer: 2, typ: 32, x: 60, y: 100, leben: 100, ..Default::default() });
        welt.einheiten.push(Einheit { nr: 40, besitzer: 1, typ: 24, x: 30, y: 100, laufx: 50, laufy: 100, leben: 1000, zustand: 1, ..Default::default() });
        let mut g3 = Gruppe::neu(Werte::lesen(&text3).unwrap(), 7, 24, 2, 5);
        g3.jagd = 3;
        let (_, log3) = g3.takt(&welt, &karte, 1);
        assert_eq!(g3.jagd, 3, "nur Gebaeude bedroht: die Lord-Jagd laeuft weiter {:?}", log3);
        assert!(!log3.iter().any(|z| z.contains("LORD-JAGD RUHT")), "{:?}", log3);
        // Gegenprobe: steht der Feind an UNSEREM Lord, ruht die Jagd (Lord-Schutz zuerst, Kern 168)
        welt.einheiten.push(Einheit { nr: 4, besitzer: 2, typ: 55, x: 34, y: 100, leben: 150000, zustand: 1, ..Default::default() });
        let mut g4 = Gruppe::neu(Werte::lesen(&text3).unwrap(), 7, 24, 2, 5);
        g4.jagd = 3;
        let (_, log4) = g4.takt(&welt, &karte, 1);
        // Kern 171: die Hauptgruppe schuetzt dann zuerst den eigenen Lord (die Jagd geht danach weiter)
        assert!(log4.iter().any(|z| z.contains("LORD-SCHUTZ")), "Feind am eigenen Lord: Lord-Schutz zuerst {:?}", log4);
        assert!(!log4.iter().any(|z| z.contains("LORD ZUERST")), "keine Lord-Jagd, solange unser Lord bedroht ist {:?}", log4);
    }

    #[test]
    fn werte_lesen_meldet_unbekanntes() {
        assert!(Werte::lesen("gibtsnicht 3\nzelle 4\ntempo 1").is_err());
        assert_eq!(werte().dps(22, 30.0), 60.0);
        assert_eq!(werte().dps(22, 50.0), 0.0);
        // Kern 56: ohne eichung_steht wirkt das Feuer auf die stehende Gruppe wie beim Laufen
        assert_eq!(werte().steht(), 1.0);
    }

    #[test]
    fn stehende_gruppe_bekommt_ihr_eigenes_feuer_probe55() {
        // Probe 55: am Kornspeicher verlor die Gruppe gut doppelt so viel wie vorhergesagt (feuer_eichung_phasen.py). Mit eichung_steht
        // doppelt so hoch wie eichung zaehlt das Arbeitsfeuer doppelt, das Feuer unterwegs bleibt
        let w1 = werte();
        let w2 = Werte::lesen(&(werte_text() + "eichung_steht 2
")).unwrap();
        assert_eq!(w2.steht(), 2.0);
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(bogen(50, 200, 180));
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        // nur der direkte Plan (Kornspeicher allein): gleicher Weg-Anteil, das Arbeitsfeuer doppelt
        let schaden = |w: &Werte| {
            let lage = Gruppe::lage_aus(&welt, w, 2);
            let mut r = Rechner::neu(&karte, w, &lage, 2);
            let p = r.planen(&m, 7);
            p.iter().find(|x| x.folge == vec![Ziel::Gebaeude(7)]).map(|x| x.schritte[0].schaden).unwrap()
        };
        let (s1, s2) = (schaden(&w1), schaden(&w2));
        assert!(s2 > s1 * 1.05, "Schaden am Kornspeicher mit doppeltem Arbeitsfeuer: {} -> {}", s1, s2);
    }

    #[test]
    fn schuetze_am_weg_wird_zuerst_getoetet_wenn_es_schneller_ist() {
        // Kornspeicher bei (200, 200), ein Bogenschuetze (60 je Takt) davor bei (200, 180): direkt arbeitet die Gruppe 1500/n Takte in
        // seinem Feuer; er selbst stirbt in 2500 / (n x 20) Takten - erst ihn, dann den Speicher: etwas spaeter, aber viel mehr uebrig
        let w = werte();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(bogen(50, 200, 180));
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let p = r.planen(&m, 7);
        assert_eq!(p[0].folge, vec![Ziel::Einheit(50), Ziel::Gebaeude(7)], "{}", p.iter().map(|x| format!("{:.0} {}", r.wert(x, 12500.0), x.text())).collect::<Vec<_>>().join("
"));
        let direkt = p.iter().find(|x| x.folge.len() == 1).unwrap();
        assert!(p[0].rest > direkt.rest, "erst den Schuetzen kostet weniger Leben: {} gegen {}", p[0].text(), direkt.text());
        assert!(r.wert(&p[0], 12500.0) > r.wert(direkt, 12500.0));
    }

    #[test]
    fn keine_feste_obergrenze_vier_schuetzen_zuerst_wenn_es_sich_lohnt() {
        // Daniel 22:05 "da steht jetzt nicht drinnen er bis zu x schützen hoffentlich oder?": vier Schuetzen rund um den Kornspeicher -
        // vorher waren hoechstens 3 vor dem Hauptziel moeglich. Sie stehen dicht beieinander: der naechste kostet kaum Weg, sein Tod spart
        // Feuer am Kornspeicher
        let w = Werte::lesen(&werte_text().replace("band 22 45 60", "band 22 45 15")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + i, 100)).collect();
        for (i, (x, y)) in [(196, 196), (197, 196), (196, 197), (197, 197)].iter().enumerate() {
            welt.einheiten.push(bogen(50 + i as i32, *x, *y));
        }
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let p = r.planen(&m, 7);
        let schuetzen = p[0].folge.iter().filter(|z| matches!(z, Ziel::Einheit(_))).count();
        assert_eq!(schuetzen, 4, "alle vier zuerst: {}", p[0].text());
        assert!(p[0].fall.is_some());
    }

    #[test]
    fn rechenzeit_zwoelf_dichte_schuetzen() {
        // Wie lange braucht die Suche ohne Obergrenze, wenn viele Schuetzen sich lohnen? (Messung, P2.34) - Zeit steht in der Ausgabe
        let w = Werte::lesen(&werte_text().replace("band 22 45 60", "band 22 45 4")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + i, 100)).collect();
        for i in 0..12 {
            welt.einheiten.push(bogen(50 + i, 194 + i % 4, 194 + i / 4));
        }
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let t0 = std::time::Instant::now();
        let p = r.planen(&m, 7);
        let ms = t0.elapsed().as_secs_f64() * 1000.0;
        let n = p[0].folge.iter().filter(|z| matches!(z, Ziel::Einheit(_))).count();
        eprintln!("12 dichte Schuetzen: {} Folgen in {:.1} ms, bester mit {} Schuetzen zuerst: {}", p.len(), ms, n, p[0].text());
        assert!(p[0].fall.is_some(), "{}", p[0].text());
    }

    #[test]
    fn platz_der_gruppe_reicht_ueber_die_schattenkante_kern134() {
        // Kern 134 (Schatten-Vergleich 22.11.: der Stand war ein Schattenfeld, die Gruppe drumherum stand im Feuer): Aufbau wie
        // gruppe_greift_von_der_seite_an_die_kein_schuetze_sieht - Schatten links des Speichers nur in den Reihen 200..203. Am Feld
        // (198, 203) steht ein Kopf im Schatten; sieben Koepfe brauchen auch ein Feld der Reihe 204, und die sieht der Schuetze.
        let text = werte_text().replace("schuetze 22 40", "schuetze 22 100").replace("band 22 45 60", "band 22 101 60");
        let w = Werte::lesen(&text).unwrap();
        let mut geb = HashMap::new();
        let mut wand = HashSet::new();
        for x in 200..204 {
            for y in 200..204 {
                geb.insert((x, y), 7);
                wand.insert((x, y));
            }
        }
        let karte = Test { geb, wand };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 150, 150), bogen(50, 260, 202)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        assert!(r.feuer_an(&[], (198, 203), None) == 0.0 && r.feuer_an(&[], (198, 204), None) > 0.0, "Aufbau: Schattenkante bei Reihe 204");
        r.koepfe = 1.0;
        assert_eq!(r.feuer_platz(&[], (198, 203)), 0.0, "ein Kopf steht im Schatten");
        r.koepfe = 7.0;
        assert!(r.feuer_platz(&[], (198, 203)) > 0.0, "sieben Koepfe stehen auch in Reihe 204");
        assert_eq!(r.feuer_platz(&[], (198, 201)), 0.0, "mitten im Schatten passen sieben Koepfe");
        // Kern 135/136: bei 1,4 Einheiten je Feld am Stand brauchen sieben Koepfe 5 Felder - die passen an (198, 203) in den Schatten
        let mut wd = w.clone();
        wd.dichte_stand = 1.4;
        let mut rd = Rechner::neu(&karte, &wd, &lage, 2);
        rd.koepfe = 7.0;
        assert_eq!(rd.feuer_platz(&[], (198, 203)), 0.0, "sieben Koepfe auf fuenf Feldern stehen im Schatten");
        rd.koepfe = 12.0;
        assert!(rd.feuer_platz(&[], (198, 203)) > 0.0, "zwoelf Koepfe brauchen 9 Felder - auch Reihe 204");
        // Kern 136: bis stapel_max stehen alle auf einem Feld - an (199, 203) im Schatten, auch wenn die Nachbarfelder nicht reichen
        let mut wst = w.clone();
        wst.stapel_max = 9.0;
        wst.dichte_stand = 2.4;
        let mut rst = Rechner::neu(&karte, &wst, &lage, 2);
        rst.koepfe = 9.0;
        assert_eq!(rst.feuer_platz(&[], (199, 203)), 0.0, "neun Koepfe gestapelt auf einem Schattenfeld");
        // unterscheidet Stapeln von Verteilen (Negativlauf 20:34: mit 9 Koepfen passen auch 4 verteilte Felder in den Schatten): zwoelf
        // Koepfe gestapelt bleiben auf dem einen Schattenfeld, verteilt (5 Felder) ragen sie in Reihe 204
        let mut w12 = wst.clone();
        w12.stapel_max = 12.0;
        let mut r12 = Rechner::neu(&karte, &w12, &lage, 2);
        r12.koepfe = 12.0;
        assert_eq!(r12.feuer_platz(&[], (199, 203)), 0.0, "zwoelf gestapelt auf einem Schattenfeld");
        rst.koepfe = 12.0;
        assert!(rst.feuer_platz(&[], (199, 203)) > 0.0, "zwoelf verteilen sich auf 5 Felder - nur 4 begehbare im Schatten");
        // Kern 136: die Sammel-Dichte zaehlt am Stand nicht
        let mut ws = w.clone();
        ws.dichte = 1.4;
        let mut rs = Rechner::neu(&karte, &ws, &lage, 2);
        rs.koepfe = 7.0;
        assert!(rs.feuer_platz(&[], (198, 203)) > 0.0, "Sammel-Dichte setzt sieben Koepfe nicht auf fuenf Felder");
    }

    #[test]
    fn gruppe_greift_von_der_seite_an_die_kein_schuetze_sieht() {
        // Daniel 22:11 "wenn nur vielleicht 3 sicht haben weil du hinter dem kornspeicher bist": Kornspeicher genau eine Zelle (200..203),
        // ein Schuetze weit rechts (260, 202) sieht ueberall hin - nur nicht hinter den Speicher (links davon). Die Gruppe kommt von oben
        // rechts: oben oder rechts zu arbeiten waere kuerzer, links im Schatten kostet ein paar Felder mehr, aber kein Arbeitsfeuer.
        let text = werte_text().replace("schuetze 22 40", "schuetze 22 100").replace("band 22 45 60", "band 22 101 60");
        let w = Werte::lesen(&text).unwrap();
        let mut geb = HashMap::new();
        let mut wand = HashSet::new();
        for x in 200..204 {
            for y in 200..204 {
                geb.insert((x, y), 7);
                wand.insert((x, y));
            }
        }
        let karte = Test { geb, wand };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 214 + i % 2, 186)).collect();
        welt.einheiten.push(bogen(50, 260, 202));
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut lage = Gruppe::lage_aus(&welt, &w, 2);
        lage.schuetzen[0].erreichbar = false; // nur die Seite zaehlt, nicht das Toeten
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        assert!(r.feuer_an(&[], (198, 202), None) == 0.0 && r.feuer_an(&[], (202, 198), None) > 0.0, "Aufbau: nur links im Schatten");
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let p = r.planen(&m, 7);
        let z = p[0].schritte.last().unwrap().zellen.clone();
        let stand = r.mitte(z[z.len() - 2]);
        assert_eq!(r.feuer_an(&[], stand, None), 0.0, "Stand {:?} im Feuer: {}", stand, p[0].text());
    }

    #[test]
    fn perfektes_sammeln_welle_und_wartende_kern67() {
        // Kern 67 (Daniel 18.11. 19:52 "mit perfektem sammeln auf einen pnkt", 20:16 "Erst Sammeln bauen"): keine Frist mehr - die Gruppe
        // wartet, solange ein Nachzuegler noch laeuft; wer neu_nach Takte am selben Fleck steht, haengt fest und wartet auf die naechste Welle.
        // Nur die Welle plant und greift an; wer nicht dazugehoert, laeuft zum Sammelpunkt der Welle (Lauf Kriegsfuerst Kern 65: 7 von 12
        // gingen los, der Plan rechnete mit 12; neue Assassinen liefen einzeln hinterher)
        let w = werte();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 101, 100)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        (welt.einheiten[0].x, welt.einheiten[0].y) = s;
        (welt.einheiten[1].x, welt.einheiten[1].y) = (s.0 - 40, s.1);
        // der Nachzuegler laeuft: jeden Takt ein Feld naeher - die Gruppe wartet weit ueber die alte Frist (40 Felder x 12 = 480) hinaus
        for t in (100..700).step_by(20) {
            welt.einheiten[1].x = (s.0 - 40 + (t - 100) / 20).min(s.0 - 10);
            g.takt(&welt, &karte, t);
            if t < 700 - 20 * 4 {
                assert_eq!(g.phase, Phase::Sammeln, "Takt {}: er laeuft noch - warten", t);
            }
        }
        // jetzt steht er bei s.0 - 10 still und bekommt immer wieder den Lauf auf den Punkt; Kern 83: erst wenn er aufgeben_nach x neu_nach
        // Takte nicht naeher kam (hier 1 x 50, Werte ohne Zeile), geht die Welle ohne ihn
        let mut los = None;
        let mut nochmal = 0;
        for t in (700..1000).step_by(10) {
            let (_b, l) = g.takt(&welt, &karte, t);
            nochmal += l.iter().filter(|z| z.contains("Einheit 11")).count();
            if g.phase == Phase::Angriff {
                los = Some((t, l));
                break;
            }
        }
        let (t_los, l_los) = los.expect("nach aufgeben_nach x neu_nach Takten ohne Naeherkommen geht die Welle los");
        assert!(nochmal >= 1, "vorher bekam er den Lauf noch einmal");
        assert!(t_los >= 680 + g.werte.neu_nach, "nicht vor neu_nach Takten Stillstand (zuletzt naeher bei Takt 680): {}", t_los);
        assert!(l_los.iter().any(|z| z.contains("1 von 2 am Sammelpunkt") && z.contains("naechste Welle")), "{:?}", l_los);
        assert_eq!(g.welle, Some([10].into_iter().collect()));
        // die Welle plant allein (1 Mitglied) und greift an; Einheit 11 bekommt den Weg zum Sammelpunkt, keine Angriffskette
        let (b, l) = g.takt(&welt, &karte, t_los + 1);
        assert!(l.iter().any(|z| z.contains("Plan neu (1 Mitglieder")), "{:?}", l);
        let k10 = &b.iter().find(|x| x.0 == 10).expect("Welle bekommt die Angriffskette").1;
        assert!(matches!(k10.last(), Some(Auftrag { art: ANGRIFF_GEBAEUDE, a: 7, .. })), "{:?}", k10);
        let k11 = &b.iter().find(|x| x.0 == 11).expect("der Wartende laeuft zum Sammelpunkt").1;
        assert_eq!(k11.last(), Some(&Auftrag { art: LAUF, a: s.0, b: s.1 }), "{:?}", k11);
        // ein Neuer (angeworben) kommt im Angriff dazu: auch er wartet am Sammelpunkt
        welt.einheiten.push(speer(12, 60, 60));
        let (b, _l) = g.takt(&welt, &karte, t_los + 2);
        let k12 = &b.iter().find(|x| x.0 == 12).expect("der Neue laeuft zum Sammelpunkt").1;
        assert_eq!(k12.last(), Some(&Auftrag { art: LAUF, a: s.0, b: s.1 }), "{:?}", k12);
        // die Welle stirbt: die Gruppe sammelt neu, mit allen
        welt.einheiten.retain(|e| e.nr != 10);
        let mut neu = false;
        for t in t_los + 3..t_los + 3 + g.werte.weg_nach + 2 {
            let (_b, l) = g.takt(&welt, &karte, t);
            neu |= l.iter().any(|z| z.contains("Welle tot"));
        }
        assert!(neu && g.phase == Phase::Sammeln && g.welle.is_none());
    }

    #[test]
    fn mitglied_fehlt_einen_takt_kein_neuer_plan() {
        // Probe 51: 6/7 Mitglieder im Wechsel -> jeden Takt ein neuer Plan
        let w = werte();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..3).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let weg = welt.einheiten.remove(1);
        let (_b, l) = g.takt(&welt, &karte, 2);
        assert!(!l.iter().any(|z| z.contains("Plan neu")), "{:?}", l);
        welt.einheiten.push(weg);
        let (_b, l) = g.takt(&welt, &karte, 3);
        assert!(!l.iter().any(|z| z.contains("Plan neu")), "{:?}", l);
    }

    #[test]
    fn mauer_sperrt_die_linie() {
        let w = werte();
        let mut geb = HashMap::new();
        for y in 150..250 {
            geb.insert((190, y), 99); // Mauer (Typ 25, nicht flach) zwischen Schuetze und Feld
        }
        let karte = Test { geb, wand: HashSet::new() };
        let lage = Lage {
            schuetzen: vec![Schuetze { nr: 1, typ: 22, ort: (180, 200), leben: 2500.0, erreichbar: true }],
            haeuser: [(99, Haus { typ: 25, ort: (190, 150), leben: 1000.0 })].into_iter().collect(),
            lord_wert: 0.0,
            brand: HashSet::new(),
            melder: Vec::new(),
            feinde: Vec::new(),
            sperre: HashSet::new(),
            nah: Vec::new(),
            platz: HashMap::new(),
            zuender: HashSet::new(),
            eigene: Vec::new(),
            bedrohung: HashMap::new(),
            beschiesst: HashSet::new(), wege: HashMap::new(), figuren: Vec::new(), wegziel: HashMap::new(),
        };
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        assert_eq!(r.feuer_an(&[], (200, 200), None), 0.0);
        assert_eq!(r.feuer_an(&[], (170, 200), None), 60.0);
        assert_eq!(r.feuer_an(&[1], (170, 200), None), 0.0, "getoetet schiesst nicht");
    }

    #[test]
    fn gruppe_sammelt_erst_und_greift_dann_im_selben_takt_an() {
        let w = werte();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + 3 * i, 100)).collect();
        welt.einheiten.push(bogen(50, 200, 180));
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let (b, log) = g.takt(&welt, &karte, 1);
        assert_eq!(g.phase, Phase::Sammeln, "{:?}", log);
        assert_eq!(b.len(), 7, "alle laufen zum Sammelpunkt");
        let s = g.plan.as_ref().unwrap().sammel;
        let (b2, _) = g.takt(&welt, &karte, 2);
        assert!(b2.is_empty(), "derselbe Befehl nicht jeden Takt neu");
        // Probe 43: ein neuer Plan derselben Folge hatte jedes Mal einen anderen Sammelpunkt, keiner kam an - der Sammelpunkt bleibt fest
        // Probe 49: liegt der feste Sammelpunkt nicht mehr auf dem Weg eines neuen Plans, gilt der neue
        let mut g2 = Gruppe::neu(werte(), 7, 24, 2, 5);
        g2.takt(&welt, &karte, 1);
        g2.sammel_fest = Some((20, 20));
        welt.einheiten.push(bogen(52, 120, 260)); // neuer Schuetze -> neuer Plan
        let (_b, lneu) = g2.takt(&welt, &karte, 2);
        welt.einheiten.retain(|e| e.nr != 52);
        assert!(lneu.iter().any(|z| z.contains("liegt nicht auf dem neuen Weg")), "{:?}", lneu);
        assert_ne!(g2.sammel_fest, Some((20, 20)));
        g.plan.as_mut().unwrap().sammel = (s.0 + 20, s.1 + 20);
        let (b2b, _) = g.takt(&welt, &karte, 2);
        assert!(b2b.iter().all(|(_, k, _)| k.last() == Some(&Auftrag { art: LAUF, a: s.0, b: s.1 })), "Sammelpunkt fest: {:?}", b2b);
        // Probe 45: ein anderer Befehl kam dazwischen - wer nach nachsehen Takten nicht zum Sammelpunkt laeuft, bekommt ihn noch einmal
        for e in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2) {
            e.laufx = s.0 as i16;
            e.laufy = s.1 as i16;
        }
        welt.einheiten.iter_mut().find(|e| e.nr == 12).unwrap().laufx = 300;
        // Probe 46: der Weg zum Sammelpunkt ist lang - solange keiner da ist, laeuft die Wartezeit nicht ab
        let (_b, l_lang) = g.takt(&welt, &karte, 700);
        assert_eq!(g.phase, Phase::Sammeln, "keiner da, Wartezeit laeuft nicht: {:?}", l_lang);
        g.gegeben.values_mut().for_each(|x| x.1 = 2);
        let (b2c, _) = g.takt(&welt, &karte, 10);
        assert!(b2c.is_empty(), "vor nachsehen Takten nicht: {:?}", b2c);
        let (b2d, l2d) = g.takt(&welt, &karte, 30);
        assert_eq!(b2d.iter().map(|x| (x.0, x.2)).collect::<Vec<_>>(), vec![(12, true)], "{:?}", l2d);
        for e in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2) {
            e.x = s.0;
            e.y = s.1;
        }
        let (b3, log3) = g.takt(&welt, &karte, 3);
        assert_eq!(g.phase, Phase::Angriff, "{:?}", log3);
        assert!(b3.is_empty(), "Probe 52: im Takt des Losgehens kein Befehl - erst nach der Neuplanung genau einer");
        let (b3, _) = g.takt(&welt, &karte, 3);
        assert_eq!(b3.len(), 7);
        assert!(b3.iter().all(|x| x.1 == b3[0].1), "alle dieselbe Kette im selben Takt");
        assert!(b3.iter().all(|x| !x.2), "neue Kette - nicht erzwungen");
        // Probe 50: kein Wegpunkt hinter der Einheit (die Kette kam aus einem Plan vom alten Standort, die Gruppe lief 90 Felder zurueck)
        let ziel = (204, 204);
        let d = |p: (i32, i32)| (p.0 - ziel.0).abs().max((p.1 - ziel.1).abs());
        for (nr, k, _) in &b3 {
            let e = welt.einheiten.iter().find(|e| e.nr == *nr).unwrap();
            if let Some(w) = k.iter().find(|a| a.art == LAUF) {
                assert!(d((w.a, w.b)) <= d((e.x, e.y)), "Einheit {} bei {:?}: erster Wegpunkt {:?} liegt hinter ihr: {:?}", nr, (e.x, e.y), (w.a, w.b), k);
            }
        }
        assert_eq!(*b3[0].1.last().unwrap(), Auftrag { art: ANGRIFF_EINHEIT, a: 50, b: 0 });
        // Probe 50: entfernt sich die Gruppe im Angriff vom Ziel, meldet der Kern es (der Waechter haelt dann an)
        for e in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2) {
            e.x -= 30;
            e.y -= 30;
        }
        let (_b, lw) = g.takt(&welt, &karte, 3);
        assert!(lw.iter().any(|z| z.contains("ENTFERNT SICH")), "{:?}", lw);
        for e in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2) {
            e.x += 30;
            e.y += 30;
        }
        // ein neuer Schuetze erscheint: im selben Takt neu geplant
        welt.einheiten.push(bogen(51, 150, 160));
        let (_b4, log4) = g.takt(&welt, &karte, 4);
        assert!(log4.iter().any(|z| z.contains("Plan neu")), "{:?}", log4);
        // er zuckt um 3 Felder: kein neuer Plan; er zieht 12 Felder: neuer Plan im selben Takt
        welt.einheiten.iter_mut().find(|e| e.nr == 51).unwrap().x += 3;
        let (_b, l) = g.takt(&welt, &karte, 5);
        assert!(!l.iter().any(|z| z.contains("Plan neu")), "{:?}", l);
        welt.einheiten.iter_mut().find(|e| e.nr == 51).unwrap().x += 9;
        let (_b, l) = g.takt(&welt, &karte, 6);
        assert!(l.iter().any(|z| z.contains("gezogen")) && l.iter().any(|z| z.contains("Plan neu")), "{:?}", l);
        // Probe 43: fehlt er einen Takt in der Liste, kein neuer Plan - erst nach weg_nach Takten ist er weg
        let s51 = welt.einheiten.iter().position(|e| e.nr == 51).unwrap();
        let b51 = welt.einheiten.remove(s51);
        let (_b, l) = g.takt(&welt, &karte, 7);
        assert!(!l.iter().any(|z| z.contains("Plan neu")), "flackern: {:?}", l);
        welt.einheiten.push(b51);
        let (_b, l) = g.takt(&welt, &karte, 8);
        assert!(!l.iter().any(|z| z.contains("Plan neu")), "wieder da: {:?}", l);
        // Schuetze tot -> naechster Schritt Kornspeicher
        welt.einheiten.retain(|e| e.nr != 50 && e.nr != 51);
        let (b5, _) = g.takt(&welt, &karte, 20);
        assert_eq!(*b5[0].1.last().unwrap(), Auftrag { art: ANGRIFF_GEBAEUDE, a: 7, b: 0 });
        // Kern 60: Kornspeicher faellt -> die beste Folge aus Schuetzen und Gebaeuden mit Wert: hier das Gebaeude 8 (Art 32, Wert 50)
        welt.gebaeude[0].leben = 0;
        welt.gebaeude.push(Gebaeude { nr: 8, besitzer: 1, typ: 32, x: 205, y: 215, leben: 200, ..Default::default() });
        let (_b6, log6) = g.takt(&welt, &karte, 21);
        assert_eq!((g.jagd, g.haupt), (0, 8), "{:?}", log6);
        assert!(log6.iter().any(|z| z.contains("naechste Folge [Gebaeude(8)")), "{:?}", log6);
        // Gebaeude 8 faellt, ein schwacher Bogenschuetze steht direkt neben der Gruppe, einer weit weg: die Gruppe jagt den nahen
        let eig: Vec<(i32, i32)> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.x, e.y)).collect();
        let mitte = (eig.iter().map(|p| p.0).sum::<i32>() / eig.len() as i32, eig.iter().map(|p| p.1).sum::<i32>() / eig.len() as i32);
        welt.einheiten.push(Einheit { leben: 300, ..bogen(60, mitte.0 + 2, mitte.1) });
        welt.einheiten.push(bogen(61, (mitte.0 + 150).min(399), (mitte.1 + 150).min(399)));
        welt.gebaeude[1].leben = 0;
        let (_b7, log7) = g.takt(&welt, &karte, 22);
        assert_eq!(g.jagd, 60, "{:?}", log7);
        // er stirbt; nur noch der ferne Schuetze, kein Gebaeude: nichts lohnt sich - zurueck an den Sammelpunkt vom Losgehen (Probe 59: die
        // Gruppe blieb im Feuer stehen), danach Ruhe bis neu_nach
        welt.einheiten.retain(|e| e.nr != 60);
        let heim = g.heim.expect("Sammelpunkt vom Losgehen");
        for e in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2) {
            (e.x, e.y) = (heim.0 + 40, heim.1);
        }
        let t8 = 23 + g.werte.weg_nach;
        let (b8, log8) = g.takt(&welt, &karte, t8);
        assert!(log8.iter().any(|z| z.contains("kein lohnendes Ziel")), "{:?}", log8);
        // Kern 64: die Kette endet am Sammelpunkt vom Losgehen (davor die Wegpunkte um das Feuer herum)
        assert!(!b8.is_empty() && b8.iter().all(|(_, k, _)| k.last() == Some(&Auftrag { art: LAUF, a: heim.0, b: heim.1 })), "{:?}", b8);
        let (b9, log9) = g.takt(&welt, &karte, t8 + 1);
        assert!(b9.is_empty() && log9.is_empty(), "Ruhe: {:?} {:?}", b9, log9);
    }

    /// Kern 64 (Lauf Kriegsfuerst 18.11.: Sklave 264 lief mit einem einzigen Laufbefehl von (267, 283) gerade durch die Bogenschuetzen zum
    /// Sammelpunkt und starb): der Weg zum Sammelpunkt und der Rueckzug gehen um das Feuer herum
    #[test]
    fn sammeln_und_rueckzug_laufen_um_das_feuer_herum_kern64() {
        let w = werte();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten.push(bogen(50, 160, 100));
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let (start, ziel) = ((100, 100), (220, 100));
        let kette = r.laufkette(start, ziel);
        assert_eq!(kette.last(), Some(&Auftrag { art: LAUF, a: ziel.0, b: ziel.1 }));
        assert!(kette.len() > 1, "nicht mehr ein Laufbefehl auf geradem Weg: {:?}", kette);
        // Feuer entlang des Weges (je Feld, Schachbrett-Schritte wie im Spiel): um den Schuetzen herum weniger als geradeaus
        let mut feuer = |punkte: &[(i32, i32)]| -> f64 {
            let mut summe = 0.0;
            for p in punkte.windows(2) {
                let (mut x, mut y) = p[0];
                while (x, y) != p[1] {
                    x += (p[1].0 - x).signum();
                    y += (p[1].1 - y).signum();
                    summe += r.feuer_an(&[], (x, y), None);
                }
            }
            summe
        };
        let mut umweg = vec![start];
        umweg.extend(kette.iter().map(|a| (a.a, a.b)));
        let (f_gerade, f_umweg) = (feuer(&[start, ziel]), feuer(&umweg));
        assert!(f_umweg < 0.5 * f_gerade, "Umweg {:.0} gegen geradeaus {:.0}: {:?}", f_umweg, f_gerade, kette);
        // im Takt: die Gruppe sammelt hinter dem Schuetzen - jedes Mitglied bekommt seine Kette um das Feuer herum
        let mut welt2 = Welt::neu();
        welt2.einheiten = (0..7).map(|i| speer(10 + i, 100, 100 + i)).collect();
        welt2.einheiten.push(bogen(50, 300, 300));
        welt2.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 300, y: 330, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        let (b, log) = g.takt(&welt2, &karte, 1);
        assert_eq!(g.phase, Phase::Sammeln, "{:?}", log);
        let s = g.plan.as_ref().unwrap().sammel;
        assert!(!b.is_empty() && b.iter().all(|(_, k, _)| k.last() == Some(&Auftrag { art: LAUF, a: s.0, b: s.1 })), "{:?}", b);
    }

    /// Kern 65 (Lauf Rotkaeppchen 18.11.: 19 Assassinen bei (226-234, 304-307) mit vollem Leben verbrannt, 11 ohne Angreifer in der Spur;
    /// Daniel 19:49 "ich hoffe es gibt den status verbrennen"): Brand zaehlt als Feuer je Feld - um ein brennendes Gebaeude herum laufen,
    /// ein brennendes Gebaeude ist kein Ziel mehr, und ein Stand im Brand kostet die Gruppe Leben
    #[test]
    fn brand_ist_feuer_je_feld_kern65() {
        let w = Werte::lesen(&(werte_text() + "brand 75\n")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        // brennendes Gebaeude (Art 32, 4 Felder) mitten auf dem geraden Weg von (100,100) nach (220,100)
        welt.gebaeude = vec![Gebaeude { nr: 8, besitzer: 1, typ: 32, x: 158, y: 98, leben: 200, feuer: 40, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        assert!(lage.brand.contains(&(155, 100)) && lage.brand.contains(&(164, 101)) && !lage.brand.contains(&(166, 100)), "Brand = Grundflaeche + 3");
        assert!(!lage.haeuser.contains_key(&8), "Daniel 15.11. 23:31: ein brennendes Gebaeude ist kein Ziel");
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let (start, ziel) = ((152, 100), (168, 100));
        let kette = r.laufkette(start, ziel);
        let mut weg = vec![start];
        weg.extend(kette.iter().map(|a| (a.a, a.b)));
        let mut im_brand = 0;
        for p in weg.windows(2) {
            let (mut x, mut y) = p[0];
            while (x, y) != p[1] {
                x += (p[1].0 - x).signum();
                y += (p[1].1 - y).signum();
                im_brand += lage.brand.contains(&(x, y)) as i32;
            }
        }
        assert_eq!(im_brand, 0, "um den Brand herum: {:?}", kette);
        // Bodenfeuer: auch das Feld daneben brennt (BODEN_R 1)
        welt.boden = vec![(50, 50)];
        let lage_b = Gruppe::lage_aus(&welt, &w, 2);
        assert!(lage_b.brand.contains(&(51, 51)) && !lage_b.brand.contains(&(52, 50)));
        // Stand am Ziel im Brand: der Plan rechnet ihn mit - jedes Mitglied verliert brand je Takt
        let mut welt2 = Welt::neu();
        welt2.einheiten = (0..7).map(|i| speer(10 + i, 150, 200 + i)).collect();
        welt2.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 202, y: 202, leben: 300, ..Default::default() }];
        let m: Vec<_> = welt2.einheiten.iter().map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let ohne = {
            let lage = Gruppe::lage_aus(&welt2, &w, 2);
            let mut r = Rechner::neu(&karte, &w, &lage, 2);
            r.planen(&m, 7)[0].rest
        };
        // rundum brennen kleine Haeuser: jede Seite des Kornspeichers liegt im Brand
        for (i, (x, y)) in [(196, 196), (196, 208), (208, 196), (208, 208), (202, 194), (202, 210), (194, 202), (210, 202)].iter().enumerate() {
            welt2.gebaeude.push(Gebaeude { nr: 30 + i as i32, besitzer: 1, typ: 32, x: *x, y: *y, leben: 100, feuer: 10, ..Default::default() });
        }
        let lage = Gruppe::lage_aus(&welt2, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let mit = r.planen(&m, 7)[0].rest;
        assert!(mit < ohne - 75.0 * 7.0 * 100.0, "Brand am Stand kostet: ohne {:.0}, mit {:.0}", ohne, mit);
    }

    /// Kern 65 (Daniel 18.11. 19:19 "ausser ... spezielle regeln z.B. Unsichtbarkeit fuer assasinen"): die Assassinen-Gruppe beschiesst
    /// ein Schuetze nur, wenn ein waehlbarer Feind sie sieht (sicht.py L75: hoechstens 20 Felder) - sonst ist ihr Feld feuerfrei
    #[test]
    fn unsichtbare_gruppe_beschiesst_keiner_ohne_melder_kern65() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten.push(bogen(50, 100, 100));
        let p = (130, 100); // 30 Felder vom Schuetzen: in seiner Reichweite (40), ausserhalb der Sicht (20)
        let sichtbar = werte();
        let lage = Gruppe::lage_aus(&welt, &sichtbar, 2);
        assert!(Rechner::neu(&karte, &sichtbar, &lage, 2).feuer_an(&[], p, None) > 0.0, "sichtbare Arten: Feuer wie bisher");
        let w = Werte::lesen(&(werte_text() + "sicht 20\nwaehlbar 22\nwaehlbar 24\n")).unwrap();
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        assert_eq!(Rechner::neu(&karte, &w, &lage, 2).feuer_an(&[], p, None), 0.0, "der Schuetze selbst steht 30 Felder weg - sieht sie nicht");
        // ein feindlicher Speertraeger 5 Felder daneben verraet sie: jetzt schiesst der Schuetze
        welt.einheiten.push(Einheit { besitzer: 1, ..speer(60, 125, 100) });
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        assert!(Rechner::neu(&karte, &w, &lage, 2).feuer_an(&[], p, None) > 0.0, "verraten: Feuer");
        // ein Arbeiter (Art 9, nicht waehlbar) verraet nicht
        welt.einheiten.retain(|e| e.nr != 60);
        welt.einheiten.push(Einheit { nr: 61, besitzer: 1, typ: 9, x: 125, y: 100, leben: 1000, zustand: 1, ..Default::default() });
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        assert_eq!(Rechner::neu(&karte, &w, &lage, 2).feuer_an(&[], p, None), 0.0, "Arbeiter verraten nicht");
    }

    /// Kern 128 (Daniel 22.11. 17:48 "dieses sichtfeld bekommt literally jede einheit"): Nahkaempfer nach der Spielformel, Schuetzengefahr nur mit
    /// Sichtlinie, Fernkaempfer-Stand nur mit Sicht aufs Ziel
    #[test]
    fn sichtfeld_fuer_jede_einheit_kern128() {
        // (19, 17): Luftlinie 25,5 - aber abstand_fein 200 = 25 Felder: das Spiel laeuft hin
        assert!(in_fein(25.0, (100, 100), (119, 117)) && (19f64 * 19.0 + 17.0 * 17.0).sqrt() > 25.0);
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "nahkampf 24 25\nnah_reichweite 25\ngefahr 22 45\n")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![Einheit { besitzer: 1, ..speer(60, 119, 117) }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        assert!(Rechner::neu(&karte, &w, &lage, 2).nah_an(&[], (100, 100)) > 0.0, "der Speertraeger erreicht uns nach der Spielformel");
        // Schuetzengefahr: hinter einer Mauer keine Gefahr
        let mut welt = Welt::neu();
        welt.einheiten = vec![bogen(50, 130, 100)];
        let mut geb = HashMap::new();
        for y in 80..=120 {
            geb.insert((115, y), 99);
        }
        let karte_m = Test { geb, wand: HashSet::new() };
        let mut lage = Gruppe::lage_aus(&welt, &w, 2);
        lage.haeuser.insert(99, Haus { typ: 25, ort: (115, 80), leben: 1000.0 });
        assert!(Rechner::neu(&karte, &w, &lage, 2).sammel_gefahr(&[], (100, 100)), "ohne Mauer: 30 Felder vom Bogen - Gefahr");
        assert!(!Rechner::neu(&karte_m, &w, &lage, 2).sammel_gefahr(&[], (100, 100)), "hinter der Mauer: keine Sichtlinie - keine Gefahr");
        // Fernkaempfer: der Stand muss das Ziel sehen
        let wf = Werte::lesen(&(werte_text() + "fern 40\n")).unwrap();
        let mut lage_f = Gruppe::lage_aus(&Welt::neu(), &wf, 2);
        // Kern 129: die Sichtformel braucht die Art der Mauer (Hoehe je Art); im Spiel liest die Karte sie aus dem Speicher
        lage_f.haeuser.insert(99, Haus { typ: 25, ort: (115, 80), leben: 1000.0 });
        let mut r = Rechner::neu(&karte_m, &wf, &lage_f, 2);
        let mut sicher = HashMap::new();
        let st = Gruppe::fern_stand(&mut r, &mut sicher, (100, 100), false, (130, 100), 38.0).expect("ein Stand mit Sicht");
        assert!(r.linie_frei(st, 0, (130, 100)), "vom Stand {:?} aus ist das Ziel zu sehen", st);
        assert_ne!(st, (100, 100), "vom eigenen Ort aus versperrt die Mauer die Sicht");
    }

    /// Kern 127 (Lauf 126 Takt 6664): ein Melder im Schachabstand 20 (Luftlinie 20,1) sieht die unsichtbare Gruppe; kommt er bis 21 Felder heran,
    /// plant sie neu
    #[test]
    fn sicht_im_schachabstand_und_neuplanung_an_der_grenze_kern127() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "sicht 20\nwaehlbar 22\nwaehlbar 24\n")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten.push(bogen(50, 102, 120)); // dx 2, dy 20: abstand_fein 160 (die Grenze), Luftlinie 20,1
        assert_eq!(abstand_fein((100, 100), (102, 120)), 160);
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        assert!(Rechner::neu(&karte, &w, &lage, 2).feuer_an(&[], (100, 100), None) > 0.0, "bei 160 Feinmass gesehen");
        // einmal beschossen bleibt beschossen: ein Schuetze 30 Felder weg (kein Melder sieht uns) zielt schon auf unser Mitglied 10
        let mut welt_b = Welt::neu();
        welt_b.einheiten = vec![Einheit { nr: 10, besitzer: 2, typ: 73, x: 100, y: 100, leben: 12500, zustand: 1, ..Default::default() }];
        welt_b.einheiten.push(Einheit { zieleinheit: 10, ..bogen(51, 130, 100) });
        let lage_b = Gruppe::lage_aus(&welt_b, &w, 2);
        assert!(Rechner::neu(&karte, &w, &lage_b, 2).feuer_an(&[], (100, 100), None) > 0.0, "er zielt schon auf uns - er schiesst weiter");
        welt_b.einheiten[1].zieleinheit = 0;
        let lage_c = Gruppe::lage_aus(&welt_b, &w, 2);
        assert_eq!(Rechner::neu(&karte, &w, &lage_c, 2).feuer_an(&[], (100, 100), None), 0.0, "zielt er nicht, sieht er uns nicht");
        // die Sichtlinie bricht: eine Mauer zwischen ihm und uns
        let mut geb = HashMap::new();
        for y in 90..=110 {
            geb.insert((115, y), 99);
        }
        let karte_m = Test { geb, wand: HashSet::new() };
        welt_b.einheiten[1].zieleinheit = 10;
        let mut lage_m = Gruppe::lage_aus(&welt_b, &w, 2);
        lage_m.haeuser.insert(99, Haus { typ: 25, ort: (115, 90), leben: 1000.0 });
        assert_eq!(Rechner::neu(&karte_m, &w, &lage_m, 2).feuer_an(&[], (100, 100), None), 0.0, "hinter der Mauer: Linie gebrochen");
        // Neuplanung: der Melder rueckt von 23 auf 21 Felder heran (2 Felder, unter neu_ab_feldern)
        let mut welt = Welt::neu();
        welt.einheiten = vec![Einheit { nr: 10, besitzer: 2, typ: 73, x: 100, y: 100, leben: 12500, zustand: 1, ..Default::default() }];
        welt.einheiten.push(Einheit { besitzer: 1, ..speer(60, 100, 123) });
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 60, y: 60, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(Werte::lesen(&(werte_text() + "sicht 20\nwaehlbar 22\nwaehlbar 24\neigen 73\n")).unwrap(), 7, 73, 2, 5);
        let _ = g.takt(&welt, &karte, 1);
        let (_, l2) = g.takt(&welt, &karte, 2);
        assert!(!l2.iter().any(|z| z.contains("Plan neu")), "nichts geaendert: kein neuer Plan {:?}", l2);
        welt.einheiten[1].y = 121;
        let (_, l3) = g.takt(&welt, &karte, 3);
        assert!(l3.iter().any(|z| z.contains("Plan neu")), "Melder an der Sichtgrenze: neuer Plan {:?}", l3);
    }

    /// Kern 68: eine Gruppe mit folgt_auf geht nicht los, solange vorgaenger_frei falsch ist; eine angreifende Welle meldet am_ziel erst,
    /// wenn jedes Mitglied am Ziel steht
    #[test]
    fn folgt_auf_wartet_und_am_ziel_kern68() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 101, 100)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(Werte::lesen(&(werte_text() + "folgt_auf 24\n")).unwrap(), 7, 24, 2, 5);
        g.vorgaenger_frei = false;
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = s;
        }
        let (_b, l) = g.takt(&welt, &karte, 2);
        assert_eq!(g.phase, Phase::Sammeln, "bereit, aber der Vorgaenger steht noch nicht am Ziel");
        assert!(l.iter().any(|z| z.contains("wartet, bis die Welle der Art 24 am Ziel steht")), "{:?}", l);
        let (_b, l) = g.takt(&welt, &karte, 3);
        assert!(!l.iter().any(|z| z.contains("wartet, bis")), "nur einmal gemeldet: {:?}", l);
        g.vorgaenger_frei = true;
        g.takt(&welt, &karte, 4);
        assert_eq!(g.phase, Phase::Angriff);
        // am Ziel: erst, wenn beide am Kornspeicher (202,202) stehen - ohne Schuetzen liegt der Sammelpunkt direkt daneben, darum erst weg
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = (150, 150);
        }
        g.takt(&welt, &karte, 5);
        assert!(!g.am_ziel, "unterwegs, 50 Felder vor dem Ziel");
        welt.einheiten[0].x = 200;
        welt.einheiten[0].y = 198;
        g.takt(&welt, &karte, 6);
        assert!(!g.am_ziel, "nur einer da");
        welt.einheiten[1].x = 205;
        welt.einheiten[1].y = 198;
        g.takt(&welt, &karte, 7);
        assert!(g.am_ziel, "beide am Ziel");
    }

    /// Kern 69 (Lauf Kriegsfuerst Kern 68, Takt 69000: 380 Assassinen am Punkt, 236 bis 6 Felder, 343 bis 10 - die Gruppe ging nie los):
    /// die ganze Menge zaehlt als angekommen, wer erst nach dem Festlegen des Punkts dazukommt, blockiert nicht; eine anlaufende Kolonne
    /// zaehlt erst am Punkt
    #[test]
    fn grosse_menge_geht_los_neue_blockieren_nicht_kern69() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..50).map(|i| speer(100 + i, 100, 100)).collect();
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 300, y: 300, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        // 40 dicht um den Punkt (bis 3 Felder), 10 in einer Reihe daneben bis 13 Felder - alle stehen still
        let mut i = 0;
        for dy in -3..=3 {
            for dx in -3..=3 {
                if i < 40 {
                    (welt.einheiten[i].x, welt.einheiten[i].y) = (s.0 + dx, s.1 + dy);
                    i += 1;
                }
            }
        }
        for k in 0..10 {
            (welt.einheiten[40 + k].x, welt.einheiten[40 + k].y) = (s.0 + 4 + k as i32, s.1);
        }
        g.takt(&welt, &karte, 2);
        // Kern 83 (Daniel 22:02 "bevor sie loslaufen muessen sie alle auf einem punkt sein"): die Reihe (bis 13 Felder) zaehlt nicht mehr als
        // angekommen - jeder aus ihr ausserhalb des Umkreises bekommt den Lauf auf den Punkt; sie laufen hin
        for k in 0..10usize {
            let e = &welt.einheiten[40 + k];
            if (e.x - s.0).abs().max((e.y - s.1).abs()) > g.werte.sammel_r {
                let kette = &g.gegeben.get(&e.nr).unwrap_or_else(|| panic!("{} bekommt den Lauf", e.nr)).0;
                assert_eq!(kette.last(), Some(&Auftrag { art: LAUF, a: s.0, b: s.1 }));
            }
        }
        for k in 0..10 {
            (welt.einheiten[40 + k].x, welt.einheiten[40 + k].y) = (s.0 - 2 + k as i32 % 5, s.1 + 4 + k as i32 / 5);
        }
        // ein Neuer kommt weit weg dazu und laeuft heran - er war kein Mitglied, als der Punkt fest wurde
        welt.einheiten.push(speer(999, s.0 - 80, s.1));
        let mut los = None;
        for t in (10..400).step_by(10) {
            welt.einheiten.last_mut().unwrap().x = s.0 - 80 + t / 10;
            let (_b, l) = g.takt(&welt, &karte, t);
            if g.phase == Phase::Angriff {
                los = Some((t, l));
                break;
            }
        }
        let (_t, l) = los.expect("die Menge geht los, obwohl der Neue noch laeuft");
        let w = g.welle.clone().unwrap();
        assert_eq!(w.len(), 50, "alle 50 der Menge, auch die Reihe, nachdem sie zum Punkt kam: {:?}", l);
        assert!(!w.contains(&999), "der Neue wartet auf die naechste Welle");
        // Kolonne: zwei laufen von 12 Feldern heran - sie zaehlen erst am Punkt, die Gruppe wartet
        let mut g2 = Gruppe::neu(werte(), 7, 24, 2, 5);
        let mut welt2 = Welt::neu();
        welt2.einheiten = vec![speer(1, 100, 100), speer(2, 100, 100), speer(3, 100, 100)];
        welt2.gebaeude = welt.gebaeude.clone();
        g2.takt(&welt2, &karte, 1);
        let s2 = g2.sammel_fest.unwrap();
        (welt2.einheiten[0].x, welt2.einheiten[0].y) = s2;
        for t in (10..120).step_by(10) {
            let schritt = (t / 10) as i32;
            (welt2.einheiten[1].x, welt2.einheiten[1].y) = (s2.0 + 20 - schritt, s2.1);
            (welt2.einheiten[2].x, welt2.einheiten[2].y) = (s2.0 + 21 - schritt, s2.1);
            g2.takt(&welt2, &karte, t);
            assert_eq!(g2.phase, Phase::Sammeln, "Takt {}: die Kolonne kommt noch naeher - warten", t);
        }
    }

    /// Kern 69: ein brennendes Hauptziel gilt als gefallen - die Gruppe sucht das naechste (Lauf Kriegsfuerst Kern 68: 15.273 Zeilen
    /// "kein Plan" der Sklaven vor ihrem brennenden Ziel)
    #[test]
    fn brennendes_hauptziel_gilt_als_gefallen_kern69() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..3).map(|i| speer(10 + i, 100, 100 + i)).collect();
        welt.gebaeude = vec![
            Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() },
            Gebaeude { nr: 8, besitzer: 1, typ: 32, x: 150, y: 150, leben: 200, ..Default::default() },
        ];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        welt.gebaeude[0].feuer = 30;
        let (_b, l) = g.takt(&welt, &karte, 2);
        assert!(l.iter().any(|z| z.contains("Hauptziel 7 gefallen")), "{:?}", l);
        assert!(!l.iter().any(|z| z.contains("kein Plan (")), "{:?}", l);
        assert_eq!(g.haupt, 8, "das naechste Ziel mit Wert");
    }

    /// Kern 70 (Lauf Kriegsfuerst Kern 69: alle 7 Speertraeger standen ab Takt ~1000 am ersten Wegpunkt (150, 126) bis zum Ende, ihr
    /// Laufziel war der Wegpunkt - "folgt der Kette" - und keiner bekam einen neuen Befehl): wer neu_nach Takte nicht naeher kommt, bekommt
    /// einen neuen Weg von seinem Ort
    #[test]
    fn festhaengende_bekommen_einen_neuen_weg_kern70() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 101, 100)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 300, y: 300, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        let (b, _l) = g.takt(&welt, &karte, 1);
        assert_eq!(b.len(), 2, "beide laufen zum Sammelpunkt");
        // beide bleiben 40 Felder vor dem Punkt stehen, ihr Laufziel ist ein Wegpunkt der Kette (sie "folgen")
        let s = g.sammel_fest.unwrap();
        for (i, e) in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2).enumerate() {
            (e.x, e.y) = (s.0 - 40, s.1 - 40 + i as i32);
            let w = b[i].1[0];
            (e.laufx, e.laufy) = (w.a as i16, w.b as i16);
            e.zustand = 2;
        }
        let mut neu = Vec::new();
        for t in (10..200).step_by(10) {
            let (b, l) = g.takt(&welt, &karte, t);
            if l.iter().any(|z| z.contains("kommt seit")) {
                neu = b.iter().map(|x| x.0).collect();
                break;
            }
        }
        neu.sort();
        assert_eq!(neu, vec![10, 11], "beide bekommen einen neuen Weg");
        assert_eq!(g.phase, Phase::Sammeln);
    }

    /// Kern 72 (Daniel 18.11. 21:00/21:01): Schuetzen sind kein Ziel mehr (durchspammen), der Sammelpunkt liegt ausserhalb der Gefahrenweite
    /// jedes Schuetzen und mindestens sammel_abstand von jedem Feind und wilden Tier (Lauf Rotkaeppchen Kern 71: am Sammelpunkt (266, 274)
    /// 48 Treffer-Zeilen bei Sklaven - Assassinen, Bogenschuetzen, Arbeiter, Speertraeger)
    #[test]
    fn durchspammen_und_sammelpunkt_ausser_gefahr_kern72() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100, 100 + i)).collect();
        welt.einheiten.push(Einheit { leben: 300, ..bogen(50, 185, 185) }); // schwacher Schuetze am Weg
        welt.einheiten.push(Einheit { nr: 60, besitzer: 0, typ: 45, x: 150, y: 150, leben: 5000, zustand: 1, ..Default::default() }); // Wolf
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let plane = |w: &Werte| {
            let lage = Gruppe::lage_aus(&welt, w, 2);
            let mut r = Rechner::neu(&karte, w, &lage, 2);
            r.planen(&m, 7).into_iter().next().unwrap()
        };
        let alt = plane(&werte());
        assert!(alt.folge.contains(&Ziel::Einheit(50)), "ohne Schalter jagt die Gruppe den schwachen Schuetzen: {}", alt.text());
        let w = Werte::lesen(&(werte_text() + "kein_schuetzenziel 1
sammel_abstand 25
gefahr 22 44
wild 45
")).unwrap();
        let neu = plane(&w);
        assert!(!neu.folge.iter().any(|z| matches!(z, Ziel::Einheit(_))), "durchspammen: kein Schuetze als Ziel: {}", neu.text());
        let d = |a: (i32, i32), b: (i32, i32)| (((a.0 - b.0).pow(2) + (a.1 - b.1).pow(2)) as f64).sqrt();
        assert!(d(neu.sammel, (185, 185)) > 44.0, "Sammelpunkt {:?} ausserhalb der Gefahrenweite des Schuetzen", neu.sammel);
        assert!(d(neu.sammel, (150, 150)) > 25.0, "Sammelpunkt {:?} mindestens 25 Felder vom Wolf", neu.sammel);
        assert!(d(alt.sammel, (185, 185)) <= 44.0 || d(alt.sammel, (150, 150)) <= 25.0, "Gegenprobe: ohne die Werte lag er naeher: {:?}", alt.sammel);
    }

    /// Kern 73 (Lauf Rotkaeppchen Kern 72, Daniel 21:10 "machs diesmal wirklich richtig"): (1) stirbt die ganze Welle, rechnet die Gruppe ihr
    /// Feuer um verloren/vorhergesagt hoeher; (2) ist das Hauptziel nicht ueberlebbar, sucht sie ein anderes Ziel statt zu warten; (3) taucht
    /// ein Feind am festen Sammelpunkt auf, gilt er nicht mehr
    #[test]
    fn lernen_ausweichziel_und_sammelpunkt_pruefen_kern73() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        // Kern 111: die Lage dieses Tests liegt an der alten Grenze von 40 Feldern - das Band bleibt hier bei 40 (es geht ums Lernen)
        let w = || Werte::lesen(&(werte_text().replace("band 22 45 60", "band 22 40 60") + "sammel_abstand 25
")).unwrap();
        // (1) Lernen: zwei Speertraeger gehen los, der Plan sagt einen Rest voraus; beide sterben
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101), bogen(50, 215, 215)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for e in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2) {
            (e.x, e.y) = s;
        }
        for t in 2..5 {
            g.takt(&welt, &karte, t);
        }
        assert_eq!(g.phase, Phase::Angriff);
        let (l0, rest) = g.welle_start.expect("beim Losgehen gemerkt");
        let e0 = g.werte.eichung;
        welt.einheiten.retain(|e| e.besitzer != 2);
        let mut log = Vec::new();
        for t in 10..10 + g.werte.weg_nach + 2 {
            log.extend(g.takt(&welt, &karte, t).1);
        }
        assert!(log.iter().any(|z| z.contains("lernt - vorhergesagt")), "{:?}", log);
        let f = l0 / (l0 - rest);
        assert!((g.werte.eichung - e0 * f).abs() < 1e-9, "Eichung {} statt {} x {}", g.werte.eichung, e0, f);
        // (2) Ausweichziel: drei Speertraeger, der Kornspeicher steht mitten unter 12 Bogenschuetzen, ein Markt (Art 32, Wert 50) frei
        let mut welt = Welt::neu();
        welt.einheiten = (0..3).map(|i| speer(10 + i, 100, 100 + i)).collect();
        for i in 0..12 {
            welt.einheiten.push(bogen(60 + i, 196 + (i % 4) * 4, 196 + (i / 4) * 6));
        }
        welt.gebaeude = vec![
            Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() },
            Gebaeude { nr: 8, besitzer: 1, typ: 32, x: 100, y: 180, leben: 100, ..Default::default() },
        ];
        let mut g = Gruppe::neu(w(), 7, 24, 2, 5);
        let mut log = Vec::new();
        for t in 1..5 {
            log.extend(g.takt(&welt, &karte, t).1);
        }
        assert!(log.iter().any(|z| z.contains("kein ueberlebbarer Plan fuer Hauptziel 7")), "{:?}", log);
        assert_eq!(g.haupt, 8, "das Ziel, das sie schafft: {:?}", log);
        // (3) Sammelpunkt pruefen: ein Feind taucht neben dem festen Sammelpunkt auf
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 140, 140)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 300, y: 300, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        welt.einheiten.push(Einheit { nr: 70, besitzer: 1, typ: 7, x: s.0 + 3, y: s.1, leben: 1000, zustand: 1, ..Default::default() });
        let (_b, l) = g.takt(&welt, &karte, 2);
        assert!(l.iter().any(|z| z.contains("liegt jetzt in Gefahr")), "{:?}", l);
        g.takt(&welt, &karte, 3);
        let s2 = g.sammel_fest.unwrap_or_else(|| panic!("neuer Sammelpunkt: {:?}", log));
        // Kern 74: kein Flackern - der Punkt bleibt gesetzt, auch wenn auch der neue noch in Gefahr laege
        for t in 4..10 {
            g.takt(&welt, &karte, t);
            assert!(g.sammel_fest.is_some(), "Takt {}: Sammelpunkt verworfen", t);
        }
        assert!(((s2.0 - s.0 - 3).pow(2) + (s2.1 - s.1).pow(2)) as f64 > 25.0 * 25.0, "neuer Punkt {:?} 25 Felder vom Steinmetz", s2);
    }

    /// Kern 74 (Lauf Rotkaeppchen Kern 73, Daniel 21:18): wandernde Arbeiter verschieben den Sammelpunkt nicht mehr (nur bewaffnete Feinde
    /// zaehlen), und eine neue Mauer auf dem Weg loest einen neuen Plan aus
    #[test]
    fn arbeiter_kein_feind_und_mauer_plant_neu_kern74() {
        let mut welt = Welt::neu();
        welt.einheiten = vec![
            Einheit { nr: 70, besitzer: 1, typ: 7, x: 50, y: 50, leben: 1000, zustand: 1, ..Default::default() },
            Einheit { nr: 71, besitzer: 1, typ: 24, x: 60, y: 60, leben: 1000, zustand: 1, ..Default::default() },
        ];
        let w = Werte::lesen(&(werte_text() + "sammel_abstand 25
bewaffnet 24
")).unwrap();
        assert_eq!(Gruppe::lage_aus(&welt, &w, 2).feinde, vec![(60, 60)], "der Steinmetz (Art 7) zaehlt nicht, der Speertraeger schon");
        // Mauer: die Gruppe greift an, dann sperrt eine Mauer eine Zelle ihres Weges
        let mut karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = s;
        }
        for t in 2..5 {
            g.takt(&welt, &karte, t);
        }
        assert_eq!(g.phase, Phase::Angriff);
        // ohne Schuetzen liegt der Sammelpunkt direkt am Ziel: die Gruppe 50 Felder davor stellen und von dort neu planen lassen
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = (150, 150);
        }
        g.signatur.clear();
        g.takt(&welt, &karte, 5);
        let zellen = g.plan.as_ref().unwrap().schritte[0].zellen.clone();
        assert!(zellen.len() > 4, "Weg {:?}", zellen);
        let c = zellen[zellen.len() / 2];
        for y in c.1 * 4..c.1 * 4 + 4 {
            for x in c.0 * 4..c.0 * 4 + 4 {
                karte.wand.insert((x, y));
            }
        }
        let (_b, l) = g.takt(&welt, &karte, 6);
        assert!(l.iter().any(|z| z.contains("Weg gesperrt")), "{:?}", l);
        let (_b, l) = g.takt(&welt, &karte, 7);
        assert!(l.iter().any(|z| z.contains("Plan neu")), "{:?}", l);
        assert!(!g.plan.as_ref().unwrap().schritte[0].zellen.contains(&c), "der neue Weg meidet die Mauer");
    }

    /// Kern 78 (Lauf Kern 77: die Welle lief um eine Mauer herum und entfernte sich dabei; Kern 75 sperrte alle 50 Takte weitere Zellen): wer sich
    /// bewegt, haengt nicht fest - auch wenn er sich vom Ziel entfernt
    #[test]
    fn umweg_ist_kein_festhaengen_kern78() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = s;
        }
        for t in 2..5 {
            g.takt(&welt, &karte, t);
        }
        // die Welle laeuft 300 Takte lang weg vom Ziel (Umweg), je 10 Takte ein Feld
        let mut log = Vec::new();
        for k in 0..30 {
            for e in welt.einheiten.iter_mut() {
                (e.x, e.y) = (150 - k, 150 - k);
            }
            log.extend(g.takt(&welt, &karte, 10 + 10 * k).1);
        }
        assert!(!log.iter().any(|z| z.contains("Takten nicht naeher")), "Umweg ist kein Festhaengen: {:?}", log.iter().filter(|z| z.contains("naeher")).collect::<Vec<_>>());
        assert!(g.sperre.is_empty(), "{:?}", g.sperre);
    }

    /// Kern 75 (Lauf Rotkaeppchen Kern 74: die Speertraeger standen ab Takt ~2940 bei (266, 266) im Laufzustand fest, die Wegkarte zeigte
    /// keine Sperre): kommt die Welle neu_nach Takte nicht naeher, sperrt sie die naechsten Zellen ihres Weges und plant drumherum
    #[test]
    fn welle_kommt_nicht_weiter_sperrt_und_plant_neu_kern75() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = s;
        }
        for t in 2..5 {
            g.takt(&welt, &karte, t);
        }
        assert_eq!(g.phase, Phase::Angriff);
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = (150, 150);
        }
        g.signatur.clear();
        g.takt(&welt, &karte, 5);
        let alt = g.plan.as_ref().unwrap().schritte[0].zellen.clone();
        // sie bleiben stehen (eine Mauer, die die Karte nicht zeigt)
        let mut log = Vec::new();
        for t in 6..6 + 2 * g.werte.neu_nach + 5 { // Kern 78: der Sprung auf (150,150) zaehlt als Bewegung, danach 50 Takte Stillstand
            log.extend(g.takt(&welt, &karte, t).1);
        }
        assert!(log.iter().any(|z| z.contains("kommt seit")), "{:?}", log);
        assert!(!g.sperre.is_empty());
        let neu = g.plan.as_ref().unwrap().schritte[0].zellen.clone();
        assert!(!neu.iter().any(|c| g.sperre.contains(c)), "der neue Weg meidet die Sperre {:?}: {:?}", g.sperre, neu);
        assert_ne!(neu, alt);
        // Kern 76 (Lauf Kern 75: die Sperre traf die Zelle der Welle, jeden Takt "Weg gesperrt", nie wieder ein Befehl): die eigene Zelle ist nie
        // gesperrt, und danach bekommt die Welle wieder Befehle statt jeden Takt neu zu planen
        assert!(!g.sperre.contains(&(150 / 4, 150 / 4)), "die eigene Zelle ist nicht gesperrt: {:?}", g.sperre);
        // wie im Lauf: die eigene Zelle steht doch in der Sperre - die Wegpruefung darf daran nicht haengen bleiben
        g.sperre.insert((150 / 4, 150 / 4));
        g.signatur.clear();
        let mut befehle = 0;
        let mut gesperrt = 0;
        for t in 200..210 {
            let (b, l) = g.takt(&welt, &karte, t);
            befehle += b.len();
            gesperrt += l.iter().filter(|z| z.contains("Weg gesperrt")).count();
        }
        assert!(gesperrt <= 1 && befehle > 0, "gesperrt {} mal, {} Befehle", gesperrt, befehle);
    }

    /// Kern 79 (Daniel 18.11. 21:36-21:43): mit "mit 71" gehoeren die Sklaven zur Welle der Speertraeger - ein Plan, ein Sammelpunkt
    #[test]
    fn sklaven_laufen_in_der_welle_der_speertraeger_mit_kern79() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101), Einheit { typ: 71, leben: 15000, ..speer(12, 101, 100) }];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(Werte::lesen(&(werte_text() + "mit 71
")).unwrap(), 7, 24, 2, 5);
        let (b, l) = g.takt(&welt, &karte, 1);
        assert!(l.iter().any(|z| z.contains("Plan neu (3 Mitglieder")), "{:?}", l);
        assert!(b.iter().any(|x| x.0 == 12), "der Sklave bekommt den Weg zum selben Sammelpunkt: {:?}", b);
        let mut ohne = Gruppe::neu(werte(), 7, 24, 2, 5);
        let (_b, l) = ohne.takt(&welt, &karte, 1);
        assert!(l.iter().any(|z| z.contains("Plan neu (2 Mitglieder")), "ohne mit: nur die Speertraeger: {:?}", l);
    }

    #[test]
    fn nach_dem_hauptziel_erst_den_schuetzen_dann_das_gebaeude_probe59() {
        // Daniel 18.11. 00:04: nach dem Kornspeicher erst die zwei Bogenschuetzen, dann Markt und Haus - ein Kill macht das Gebaeude
        // billiger. Gebaeude 9 (Wert 50) wird von Bogenschuetze 70 bestrichen (60 je Takt); er hat wenig Leben und steht auf dem Weg
        let w = werte();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..7).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(Einheit { leben: 300, ..bogen(70, 140, 140) });
        welt.gebaeude = vec![Gebaeude { nr: 9, besitzer: 1, typ: 32, x: 150, y: 150, leben: 200, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let (p, ohne) = r.folge_danach(&m, &[Ziel::Gebaeude(9), Ziel::Einheit(70)]);
        let p = p.expect("eine Folge lohnt sich");
        assert_eq!(p.folge, vec![Ziel::Einheit(70), Ziel::Gebaeude(9)], "{} (ohne {:.0})", p.text(), ohne);
        // Gegenprobe: ohne Wert des Gebaeudes lohnt sich hier gar nichts - erst der Wert des Gebaeudes macht den Kill davor lohnend
        let w0 = Werte::lesen(&werte_text().replace("wert_gebaeude 32 50", "wert_gebaeude 32 0")).unwrap();
        let lage0 = Gruppe::lage_aus(&welt, &w0, 2);
        let mut r0 = Rechner::neu(&karte, &w0, &lage0, 2);
        let (p0, _) = r0.folge_danach(&m, &[Ziel::Gebaeude(9), Ziel::Einheit(70)]);
        assert_eq!(p0.map(|x| x.folge), None);
    }

    /// Kern 80 (Lauf Rotkaeppchen Kern 79, Daniel 21:49 "du laesst die sklaven einfach verbrennen"): brennt es am Sammelpunkt oder am
    /// Rueckzugsort (heim), wechselt die Gruppe auf das naechste sichere Feld und schickt die Wartenden aus dem Feuer
    #[test]
    fn kein_warten_im_brand_kern80() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = || Werte::lesen(&(werte_text() + "sammel_abstand 25
brand 75
")).unwrap();
        let im_brand = |g: &Gruppe, welt: &Welt, p: (i32, i32)| {
            let lage = Gruppe::lage_aus(welt, &g.werte, 2);
            let r = Rechner::neu(&karte, &g.werte, &lage, 2);
            r.brand_an(p) > 0.0
        };
        // (1) Rueckzugsort: zwei Speertraeger gehen los, ein dritter kommt spaeter (Reserve); am heim faengt ein Haus Feuer
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = s;
        }
        for t in 2..5 {
            g.takt(&welt, &karte, t);
        }
        assert_eq!(g.phase, Phase::Angriff);
        let heim = g.heim.unwrap();
        welt.einheiten.push(speer(12, heim.0 + 1, heim.1)); // Reserve, steht schon am heim
        welt.gebaeude.push(Gebaeude { nr: 8, besitzer: 1, typ: 32, x: (heim.0 - 1) as i16, y: (heim.1 - 1) as i16, leben: 100, feuer: 500, ..Default::default() });
        assert!(im_brand(&g, &welt, heim), "Vorbedingung: heim {:?} brennt", heim);
        let (b, log) = g.takt(&welt, &karte, 5);
        let neu = g.heim.unwrap();
        assert!(neu != heim && !im_brand(&g, &welt, neu), "heim {:?} -> {:?}: {:?}", heim, neu, log);
        assert!(log.iter().any(|z| z.contains("Rueckzugsort")), "{:?}", log);
        let k12 = b.iter().find(|x| x.0 == 12).expect("die Reserve im Brand bekommt einen Befehl");
        assert_eq!(k12.1.last(), Some(&Auftrag { art: LAUF, a: neu.0, b: neu.1 }));
        // Kern 81: ein Schuetze kommt bis knapp an die Gefahrenweite - heim weicht mit Abstand aus, nicht um ein Feld; rueckt er ein Feld nach,
        // bleibt heim stehen
        let w81 = || Werte::lesen(&(werte_text() + "sammel_abstand 25
brand 75
gefahr 22 44
")).unwrap();
        let mut g = Gruppe::neu(w81(), 7, 24, 2, 5);
        g.heim = Some((100, 100));
        g.werte.sammel_abstand = 0.0; // nur die Schuetzen-Gefahr
        let mut welt81 = Welt::neu();
        welt81.einheiten = vec![bogen(60, 143, 100)];
        let lage = Gruppe::lage_aus(&welt81, &g.werte, 2);
        let mut r = Rechner::neu(&karte, &g.werte, &lage, 2);
        let mut l = Vec::new();
        let n1 = Gruppe::heim_neu(g.heim, &mut r, 25.0, g.werte.sammel_r, 1, &mut l).expect("heim liegt 43 Felder vom Schuetzen");
        assert!((n1.0 - 143).abs() >= 44 + g.werte.sammel_r, "mit Abstand: {:?}", n1);
        welt81.einheiten[0].x -= 1;
        let lage = Gruppe::lage_aus(&welt81, &g.werte, 2);
        let mut r = Rechner::neu(&karte, &g.werte, &lage, 2);
        assert_eq!(Gruppe::heim_neu(Some(n1), &mut r, 25.0, g.werte.sammel_r, 2, &mut l), None, "ein Feld nachgerueckt: heim bleibt");
        // (2) Sammelpunkt: die Gruppe steht am festen Sammelpunkt, dort faengt ein Haus Feuer - der Punkt wechselt, keiner wartet im Brand
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101), speer(13, 60, 60), bogen(50, 215, 215)]; // der Schuetze legt den Sammelpunkt weg vom Ziel
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for e in welt.einheiten.iter_mut().filter(|e| e.nr == 10 || e.nr == 11) {
            (e.x, e.y) = s;
        }
        g.takt(&welt, &karte, 2);
        assert_eq!(g.phase, Phase::Sammeln, "Einheit 13 laeuft noch");
        welt.gebaeude.push(Gebaeude { nr: 8, besitzer: 1, typ: 32, x: (s.0 - 1) as i16, y: (s.1 - 1) as i16, leben: 100, feuer: 500, ..Default::default() });
        let mut log = Vec::new();
        let mut befehle = Vec::new();
        for t in 3..6 {
            let (b, l) = g.takt(&welt, &karte, t);
            log.extend(l);
            befehle.extend(b);
        }
        let s2 = g.sammel_fest.unwrap_or_else(|| panic!("neuer Sammelpunkt: {:?}", log));
        assert!(s2 != s && !im_brand(&g, &welt, s2), "Sammelpunkt {:?} -> {:?}: {:?}", s, s2, log);
        assert!(befehle.iter().any(|x| x.0 == 10 && x.1.last() == Some(&Auftrag { art: LAUF, a: s2.0, b: s2.1 })), "{:?}", befehle);
    }

    /// Kern 130 (Lauf 129 Takt 4232-4336: Speertraeger 216 schlug auf Ochsenkarren 88 ein, daneben fing Ochsenkarren 83 Feuer - er blieb 104
    /// Takte im Brand an seiner Seite, 7.800 Leben): faengt es an der Seite eines angreifenden Mitglieds an zu brennen, plant die Gruppe im
    /// selben Takt neu und das Mitglied geht aus dem Feuer - an eine Seite ohne Feuer oder sicher warten; nie bleibt es mit "greif an" stehen
    #[test]
    fn angreifer_geht_aus_dem_brand_kern130() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = || Werte::lesen(&(werte_text() + "sammel_abstand 25
brand 75
")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = s;
        }
        for t in 2..4 {
            g.takt(&welt, &karte, t);
        }
        assert_eq!(g.phase, Phase::Angriff);
        // wie Lauf 129: das Mitglied steht an einer Seite des Ziels (hier West, (198, 201)) und schlaegt zu
        let west = (198, 201);
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = west;
            e.zustand = 107;
        }
        g.takt(&welt, &karte, 4);
        let werte_b = g.werte.clone();
        let im_brand = |welt: &Welt, p: (i32, i32)| {
            let lage = Gruppe::lage_aus(welt, &werte_b, 2);
            Rechner::neu(&karte, &werte_b, &lage, 2).brand_an(p) > 0.0
        };
        // das Nachbarhaus im Westen faengt Feuer (4x4 bei 193..196): sein Brand erreicht die Westseite, die Ostseite bleibt frei
        welt.gebaeude.push(Gebaeude { nr: 8, besitzer: 1, typ: 32, x: 193, y: 199, leben: 100, feuer: 500, ..Default::default() });
        assert!(im_brand(&welt, west), "Vorbedingung: die Westseite brennt");
        assert!(!im_brand(&welt, (205, 201)), "Vorbedingung: die Ostseite ist frei");
        let (b, log) = g.takt(&welt, &karte, 5);
        assert!(log.iter().any(|z| z.contains("Plan neu") || z.contains("kein ueberlebbarer Plan")), "der Brand loest einen neuen Plan aus: {:?}", log);
        let k10 = b.iter().find(|x| x.0 == 10).unwrap_or_else(|| panic!("Mitglied 10 im Brand bekommt einen Befehl: {:?} {:?}", b, log));
        let erster = k10.1.first().copied().expect("nicht leer");
        assert_eq!(erster.art, LAUF, "zuerst aus dem Feuer laufen, nicht 'greif an' an der brennenden Seite: {:?}", k10);
        assert!(!im_brand(&welt, (erster.a, erster.b)), "das Laufziel {:?} brennt nicht", (erster.a, erster.b));
    }

    /// Kern 132 (Lauf 131 Takt 7255-7356: Speertraeger 218 mit 2.860 Leben lief zum Rueckzugsort durch die Reichweite von Bogenschuetze 212
    /// - im Mittel kostete der Weg 2.346, ein Pfeil nimmt 3.000): ein Kopf, den ein Treffer toetet, laeuft nicht durchs Feuer; ein gesunder
    /// Kopf nimmt denselben Weg
    #[test]
    fn verwundeter_meidet_feuer_kern132() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "sammel_abstand 25
treffer 22 3000
")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![bogen(50, 100, 130)]; // der Weg von (100, 100) nach (100, 170) fuehrt an ihm vorbei
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let laufen = |leben: f64| {
            let mut r = Rechner::neu(&karte, &w, &lage, 2);
            let (mut heim, mut gegeben, mut log) = (Some((100, 170)), HashMap::new(), Vec::new());
            let (b, _) = Gruppe::sicher_warten(&mut heim, &mut gegeben, &w, &mut r, &[(218, (100, 92), leben)], 1, &mut log);
            (b, log)
        };
        let (b_gesund, _) = laufen(12500.0);
        assert!(b_gesund.iter().any(|x| x.0 == 218 && x.1.last() == Some(&Auftrag { art: LAUF, a: 100, b: 170 })), "gesund: zum Rueckzugsort {:?}", b_gesund);
        let (b_wund, log) = laufen(2860.0);
        assert!(log.iter().any(|z| z.contains("ein Treffer toetet sie")), "{:?}", log);
        assert!(!b_wund.iter().any(|x| x.0 == 218 && x.1.last() == Some(&Auftrag { art: LAUF, a: 100, b: 170 })),
                "verwundet: nicht durchs Feuer zum Rueckzugsort {:?}", b_wund);
        // nicht hohl: der Weg des Gesunden kostet wirklich Feuer
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        assert!(r.laufkette_schaden((100, 92), (100, 170)).1 > 0.0, "Vorbedingung: der Weg liegt im Feuer");
    }

    /// Kern 82: was eine Gruppe lernt, gilt in der naechsten Partie weiter - aber nur auf derselben Basis
    #[test]
    fn gelernte_eichung_gilt_in_der_naechsten_partie_kern82() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        // Kern 111: die Lage dieses Tests liegt an der alten Grenze von 40 Feldern - das Band bleibt hier bei 40 (es geht ums Lernen)
        let w = || Werte::lesen(&(werte_text().replace("band 22 45 60", "band 22 40 60") + "sammel_abstand 25
")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101), bogen(50, 215, 215)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for e in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2) {
            (e.x, e.y) = s;
        }
        for t in 2..5 {
            g.takt(&welt, &karte, t);
        }
        assert!(!g.gelernt);
        welt.einheiten.retain(|e| e.besitzer != 2);
        for t in 10..10 + g.werte.weg_nach + 2 {
            g.takt(&welt, &karte, t);
        }
        assert!(g.gelernt, "die tote Welle lernt");
        let (e, es) = (g.werte.eichung, g.werte.eichung_steht);
        assert!(e > w().eichung);
        let text = g.gelernt_text();
        // naechste Partie: neue Gruppe aus derselben Werte-Datei uebernimmt das Gelernte
        let mut g2 = Gruppe::neu(w(), 7, 24, 2, 5);
        assert_eq!(g2.gelernt_anwenden(&text), Some((e, es)));
        assert_eq!((g2.werte.eichung, g2.werte.eichung_steht), (e, es));
        // Gegenprobe: die Eichung je Art wurde neu gemessen (andere Basis) - das alte Gelernte gilt nicht
        let mut w3 = w();
        w3.eichung = 0.5;
        let mut g3 = Gruppe::neu(w3, 7, 24, 2, 5);
        assert_eq!(g3.gelernt_anwenden(&text), None);
        assert_eq!(g3.werte.eichung, 0.5);
        assert_eq!(g3.gelernt_anwenden("kaputt"), None);
    }

    /// Kern 83 (Lauf Rotkaeppchen Kern 82: 7 Speertraeger von Nahkaempfern getoetet, Plan sagte 3003 Schaden; Daniel 22:08 "Ja, alle drei
    /// bauen"): (1) Umkreis "an einem Punkt" aus der Dichte, (2) Nahkaempfer zaehlen im Plan, getoetete als Beute, (3) der Weg weicht ihnen aus
    #[test]
    fn nahkampf_gefahr_und_dichtes_sammeln_kern83() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        // (1) Dichte 1,4 je Feld (gemessen Kern 69: 236 Assassinen auf 13 x 13 Feldern): 1 -> 2 Felder, 7 -> 3 (gemessen Lauf Kern 83: 0 bis
        // 3), 380 -> 10 (gemessen: 343 von 380 bis 10 Felder)
        let mut wd = werte();
        wd.dichte = 1.4;
        assert_eq!(Rechner::<Test>::dicht_r(&wd, 1), 2);
        assert_eq!(Rechner::<Test>::dicht_r(&wd, 7), 3);
        assert_eq!(Rechner::<Test>::dicht_r(&wd, 380), 10);
        assert_eq!(Rechner::<Test>::dicht_r(&werte(), 7), werte().sammel_r, "ohne Dichte: sammel_r");
        // (2) drei Speertraeger gegen Kornspeicher 7; vier feindliche Assassinen stehen daneben
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101), speer(12, 101, 100)];
        for i in 0..4 {
            welt.einheiten.push(Einheit { nr: 80 + i, besitzer: 1, typ: 73, x: 206 + i, y: 206, leben: 2000, zustand: 1, ..Default::default() });
        }
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let plane = |w: &Werte| {
            let lage = Gruppe::lage_aus(&welt, w, 2);
            let mut r = Rechner::neu(&karte, w, &lage, 2);
            r.planen(&m, 7).into_iter().next().unwrap()
        };
        let ohne = plane(&werte());
        let wn = Werte::lesen(&(werte_text() + "nahkampf 73 30
nah_reichweite 25
gold 73 60
")).unwrap();
        let mit = plane(&wn);
        // 20 je Takt (dps_gegen 0) x 3 = 60: ein Assassine (2000) faellt nach 33 Takten und trifft so lange mit 30
        assert!(mit.schritte[0].schaden > ohne.schritte[0].schaden + 3.0 * 30.0 * 30.0, "mit {} ohne {}", mit.text(), ohne.text());
        assert!(mit.beute >= 4.0 * 60.0, "die vier getoeteten Assassinen zaehlen als Beute: {}", mit.beute);
        let w0 = Werte::lesen(&(werte_text() + "nahkampf 73 0
nah_reichweite 25
")).unwrap();
        assert!((plane(&w0).schritte[0].schaden - ohne.schritte[0].schaden).abs() < 1e-6, "Gegenprobe: ohne Schaden je Takt wie ohne Nahkampf");
        // (3) der Weg weicht aus: ein Nahkaempfer auf dem Weg, den die Gruppe ohne ihn nimmt (gemessen in der Gegenprobe: ueber (154, 122)),
        // Reichweite 10
        let mut welt3 = Welt::neu();
        welt3.einheiten = vec![Einheit { nr: 90, besitzer: 1, typ: 73, x: 150, y: 124, leben: 2000, zustand: 1, ..Default::default() }];
        let w3 = Werte::lesen(&(werte_text() + "nahkampf 73 30
nah_reichweite 10
")).unwrap();
        let lage = Gruppe::lage_aus(&welt3, &w3, 2);
        let mut r = Rechner::neu(&karte, &w3, &lage, 2);
        r.zeitwert = 0.01;
        let k = r.laufkette((100, 150), (200, 150));
        let kette: Vec<(i32, i32)> = k.iter().map(|a| (a.a, a.b)).collect();
        let (zellen, _, _) = r.weg(&[], (100, 150), (200, 150), 0.0).expect("Weg");
        let naechst = zellen.iter().map(|c| r.mitte(*c)).map(|p| (((p.0 - 150).pow(2) + (p.1 - 124).pow(2)) as f64).sqrt()).fold(f64::MAX, f64::min);
        assert!(naechst > 10.0, "der Weg bleibt ausser Reichweite: {:.1} Felder, Kette {:?}", naechst, kette);
    }

    /// Kern 86 (Daniel 22:32 "was ist am wenigsten beschuetzt und was kann ich nehmen ... nur so viel drauf wie es braucht", 22:34 "die
    /// einheiten stehen halt doch manchmal rum"): drei unbewachte Apfelfarmen bekommen je einen Speertraeger, der bewachte Kornspeicher
    /// keinen (die zwei uebrigen schaffen ihn nicht ohne Verlust) - sie bleiben der Hauptgruppe; eine Truppe ist fertig, wenn ihr Ziel faellt
    #[test]
    fn kleinste_truppe_je_ziel_das_unbewachte_zuerst_kern86() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..5).map(|i| speer(10 + i, 100 + i, 100)).collect();
        for i in 0..6 {
            welt.einheiten.push(bogen(50 + i, 205 + i, 210)); // bewachen den Kornspeicher
        }
        welt.gebaeude = vec![
            Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() },
            Gebaeude { nr: 21, besitzer: 1, typ: 32, x: 130, y: 100, leben: 200, ..Default::default() },
            Gebaeude { nr: 22, besitzer: 1, typ: 32, x: 100, y: 140, leben: 200, ..Default::default() },
            Gebaeude { nr: 23, besitzer: 1, typ: 32, x: 150, y: 150, leben: 200, ..Default::default() },
            Gebaeude { nr: 24, besitzer: 1, typ: 32, x: 206, y: 204, leben: 200, ..Default::default() }, // unter den Bogenschuetzen
        ];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let frei = g.frei();
        assert_eq!(frei.len(), 5);
        let (neu, log, planungen, offen) = g.verteilen(&welt, &karte, &frei, &HashSet::new(), 40, 1);
        assert_eq!(offen, 0, "freie blieben uebrig - kein Bedarf");
        let ziele: Vec<i32> = neu.iter().map(|x| x.0).collect();
        assert_eq!(ziele.len(), 3, "drei Truppen: {:?} {:?}", ziele, log);
        assert!(ziele.iter().all(|z| [21, 22, 23].contains(z)), "nur die unbewachten Apfelfarmen: {:?}", ziele);
        assert!(neu.iter().all(|x| x.1.len() == 1), "je Apfelfarm einer reicht: {:?}", log);
        assert!(!ziele.contains(&7), "der bewachte Kornspeicher bekommt keine Truppe");
        assert!(planungen <= 40);
        // Kern 112 (Daniel 22.11. 16:05 "niemals eine sperre"): die bewachte Apfelfarm 24 scheiterte mit den uebrigen (2) - beim naechsten
        // Aufruf wird sie wieder gerechnet; ob der Aufruf kommt, entscheidet die Lage (lib.rs), nicht eine Sperre
        let rest: Vec<_> = frei.iter().copied().filter(|m| !neu.iter().any(|x| x.1.iter().any(|t| t.0 == m.0))).collect();
        let belegt: HashSet<i32> = ziele.iter().copied().collect();
        let (_n, _l, p2, _o) = g.verteilen(&welt, &karte, &rest, &belegt, 40, 2);
        assert!(p2 > 0, "keine Sperre: das gescheiterte Ziel wird wieder gerechnet {:?}", log);
        // Kern 89: keiner frei - die drei unbewachten Apfelfarmen sind der Bedarf (die bewachte 24 zaehlt nicht)
        let (n4, _l, p4, offen4) = g.verteilen(&welt, &karte, &[], &HashSet::new(), 40, 3);
        assert!(n4.is_empty() && p4 == 0);
        assert_eq!(offen4, 3, "drei unbewachte Ziele ohne freie Einheit");
        let (_n, _l, _p, offen5) = g.verteilen(&welt, &karte, &[], &[21].into_iter().collect(), 40, 3);
        assert_eq!(offen5, 2, "ein belegtes Ziel ist kein Bedarf");
        // die Truppe fuer Ziel 21 laeuft; die Hauptgruppe fuehrt sie nicht mehr
        let (z21, m21, _) = neu.iter().find(|x| x.0 == 21).unwrap().clone();
        let mut t = Gruppe::neu(werte(), z21, 24, 2, 5);
        t.truppe = true;
        t.nur = Some(m21.iter().map(|m| m.0).collect());
        g.ohne = t.nur.clone().unwrap();
        g.takt(&welt, &karte, 2);
        assert_eq!(g.mitglieder_zahl, 4, "die Hauptgruppe fuehrt die Truppe nicht mehr");
        t.takt(&welt, &karte, 2);
        assert_eq!(t.mitglieder_zahl, 1);
        assert!(!t.erledigt);
        // Ziel 21 faellt: die Truppe ist fertig
        welt.gebaeude[1].leben = 0;
        let (_b, l) = t.takt(&welt, &karte, 3);
        assert!(t.erledigt && l.iter().any(|z| z.contains("Truppe fertig")), "{:?}", l);
        // belegte Ziele werden nicht noch einmal vergeben
        let (neu2, _, _, _) = g.verteilen(&welt, &karte, &frei, &[22, 23].into_iter().collect(), 40, 3);
        assert!(neu2.iter().all(|x| x.0 != 22 && x.0 != 23), "{:?}", neu2.iter().map(|x| x.0).collect::<Vec<_>>());
    }

    /// Kern 87 (Daniel 22:41 "sind dann aber wieder direkt zurueck obwohl sie schon fast am kornspeicher waren"): eine Welle, die keinen
    /// ueberlebbaren Plan mehr hat, kaempft sich durch, wenn sie naeher am Ziel als am Rueckzugsort ist; sonst zurueck. Kern 91: 2 Schuetzen -
    /// sie schafft vor dem Tod mehr als die Haelfte der Arbeit (bei 12 nur 13 %, dann weicht sie aus: Test kern91). Kern 121: vorher 3 Schuetzen -
    /// seit das Feuer am Startort zaehlt, schaffte die Welle damit nur noch 47 %, die Aufstellung lag unter der Regel, die der Test prueft
    #[test]
    fn kurz_vor_dem_ziel_nicht_umdrehen_kern87() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let lauf = |ort: (i32, i32)| {
            let mut welt = Welt::neu();
            welt.einheiten = vec![speer(10, ort.0, ort.1), speer(11, ort.0 + 1, ort.1)];
            for i in 0..2 {
                welt.einheiten.push(bogen(50 + i, 210 + i, 214));
            }
            welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
            let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
            g.phase = Phase::Angriff;
            g.welle = Some([10, 11].into_iter().collect());
            g.heim = Some((100, 100));
            let (_b, l) = g.takt(&welt, &karte, 1);
            (g.phase, l)
        };
        let (phase, l) = lauf((194, 196));
        assert!(l.iter().any(|z| z.contains("NIE (Gruppe tot)")), "Vorbedingung: kein ueberlebbarer Plan {:?}", l);
        assert_eq!(phase, Phase::Angriff, "kurz vor dem Ziel: durch {:?}", l);
        assert!(l.iter().any(|z| z.contains("kaempft sich durch")));
        let (phase, l) = lauf((110, 110));
        assert_eq!(phase, Phase::Sammeln, "kurz nach dem Losgehen: zurueck {:?}", l);
    }

    /// Kern 91 (Lauf Kern 90, Takt 3228: 1 Feld vor dem Ziel, Plan 282159 Schaden bei 9910 Leben, "kaempft sich durch", tot): kurz vor dem
    /// Ziel durch nur, wenn die Gruppe vorher mindestens die Haelfte der Arbeit schafft - sonst ausweichen
    #[test]
    fn hoffnungslos_kurz_vor_dem_ziel_ausweichen_kern91() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let lauf = |schuetzen: i32| {
            let mut welt = Welt::neu();
            welt.einheiten = vec![speer(10, 194, 196), speer(11, 195, 196)];
            for i in 0..schuetzen {
                welt.einheiten.push(bogen(50 + i, 210 + i % 20, 214 + i / 20));
            }
            welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
            let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
            g.phase = Phase::Angriff;
            g.welle = Some([10, 11].into_iter().collect());
            g.heim = Some((100, 100));
            let (_b, l) = g.takt(&welt, &karte, 1);
            (g.phase, l)
        };
        let (phase, l) = lauf(80);
        assert!(l.iter().any(|z| z.contains("NIE (Gruppe tot)")), "Vorbedingung {:?}", l);
        assert_eq!(phase, Phase::Sammeln, "80 Schuetzen: hoffnungslos - ausweichen {:?}", l);
        assert!(l.iter().any(|z| z.contains("zurueck sammeln (schaffte vor dem Tod")), "{:?}", l);
    }

    /// Kern 90 (Daniel 23:07 "Speertraeger sterben weil sie ein ziel haben aber dann nicht mehr ausweichen auf der strecke obwohl assassinen
    /// sie angreifen wollen"): ein feindlicher Nahkaempfer, der dazukommt oder naeher zieht, loest im selben Takt einen neuen Plan aus
    #[test]
    fn neuer_weg_wenn_nahkaempfer_kommen_kern90() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = || Werte::lesen(&(werte_text() + "nahkampf 73 120
nah_reichweite 10
")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 150), speer(11, 101, 150)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 150, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w(), 7, 24, 2, 5);
        g.phase = Phase::Angriff;
        g.welle = Some([10, 11].into_iter().collect());
        g.heim = Some((90, 150));
        g.takt(&welt, &karte, 1);
        let (_b, l) = g.takt(&welt, &karte, 2);
        assert!(!l.iter().any(|z| z.contains("Plan neu")), "nichts geaendert: kein neuer Plan {:?}", l);
        // eine Assassine taucht 18 Felder vor der Gruppe auf
        welt.einheiten.push(Einheit { nr: 90, besitzer: 1, typ: 73, x: 118, y: 150, leben: 2000, zustand: 1, ..Default::default() });
        let (_b, l) = g.takt(&welt, &karte, 3);
        assert!(l.iter().any(|z| z.contains("Plan neu")), "neuer Nahkaempfer: neuer Plan {:?}", l);
        // sie zieht 10 Felder weiter auf die Gruppe zu
        welt.einheiten.iter_mut().find(|e| e.nr == 90).unwrap().y += 10;
        let (_b, l) = g.takt(&welt, &karte, 4);
        assert!(l.iter().any(|z| z.contains("Nahkaempfer 90 ist von")) && l.iter().any(|z| z.contains("Plan neu")), "{:?}", l);
        // weit weg (ausserhalb 2 x nah_reichweite) zaehlt sie nicht
        welt.einheiten.iter_mut().find(|e| e.nr == 90).unwrap().x = 300;
        g.takt(&welt, &karte, 5);
        welt.einheiten.iter_mut().find(|e| e.nr == 90).unwrap().y += 30;
        let (_b, l) = g.takt(&welt, &karte, 6);
        assert!(!l.iter().any(|z| z.contains("Nahkaempfer 90")), "weit weg: kein Anlass {:?}", l);
    }

    /// Kern 92 (Daniel 23:11 "jedesmal wenn eine einheit unnoetig schaden ... das spiel stoppen"): verliert ein Mitglied Leben, obwohl der Plan
    /// keinen Schaden vorhersagt, steht "UNERWARTETER SCHADEN" im Protokoll - einmal je Einheit und Plan
    #[test]
    fn unerwarteter_schaden_wird_gemeldet_kern92() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        let (_b, l1) = g.takt(&welt, &karte, 1);
        assert!(l1.iter().any(|z| z.contains("Schaden 0")), "Vorbedingung: Plan ohne Schaden {:?}", l1);
        let (_b, l2) = g.takt(&welt, &karte, 2);
        assert!(!l2.iter().any(|z| z.contains("UNERWARTETER")), "kein Verlust - keine Meldung");
        welt.einheiten[0].leben -= 300;
        let (_b, l3) = g.takt(&welt, &karte, 3);
        assert!(l3.iter().any(|z| z.contains("UNERWARTETER SCHADEN - Einheit 10") && z.contains("verlor 300")), "{:?}", l3);
        welt.einheiten[0].leben -= 300;
        let (_b, l4) = g.takt(&welt, &karte, 4);
        assert!(!l4.iter().any(|z| z.contains("UNERWARTETER SCHADEN - Einheit 10")), "je Plan einmal {:?}", l4);
    }

    /// Kern 102 (Lauf Rotkaeppchen Kern 101, Takt 7169): Sklaven zuenden ihr Ziel an - der Plan rechnet den Brand mit, ein Mitglied im Brand
    /// verliert erwartet Leben (kein Halt), eines ausserhalb haelt an, und wer laenger als die Frist brennt, haelt auch an
    #[test]
    fn brand_nach_dem_anzuenden_ist_erwartet_kern102() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 130)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut w = werte();
        w.halt = true;
        w.brand = 75.0;
        let ohne = {
            let mut g = Gruppe::neu(w.clone(), 7, 24, 2, 5);
            g.takt(&welt, &karte, 1);
            g.plan.as_ref().unwrap().schritte[0].schaden
        };
        // Kern 103: Zuender sind andere Arten - die Speertraeger zuenden nicht an, kein Brand
        w.zuender.insert(71);
        let mut g0 = Gruppe::neu(w.clone(), 7, 24, 2, 5);
        g0.takt(&welt, &karte, 1);
        assert_eq!(g0.plan.as_ref().unwrap().schritte[0].zuend, 0.0, "ohne Zuender kein Brand");
        w.zuender.insert(24);
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = &g.plan.as_ref().unwrap().schritte[0];
        let erwartet = 75.0 * 2.0 * g.werte.zuend_takte();
        assert!((s.zuend - erwartet).abs() < 1e-6 && (s.schaden - ohne - erwartet).abs() < 1e-6, "Plan rechnet den Brand: {} / {} ohne {}", s.zuend, s.schaden, ohne);
        g.takt(&welt, &karte, 2);
        // ein Haus brennt neben Einheit 10 (nicht neben 11)
        welt.gebaeude.push(Gebaeude { nr: 8, besitzer: 1, typ: 19, x: 101, y: 100, leben: 300, feuer: 5, ..Default::default() });
        welt.einheiten[0].leben -= 75;
        let (_b, l3) = g.takt(&welt, &karte, 3);
        assert!(l3.iter().any(|z| z.contains("Einheit 10") && z.contains("erwartet")), "{:?}", l3);
        assert!(!l3.iter().any(|z| z.contains("UNERWARTETER")) && g.halt_grund.is_none(), "im Brand: kein Halt {:?}", l3);
        // Einheit 11 steht nicht im Brand - ihr Verlust haelt an
        welt.einheiten[1].leben -= 75;
        let (_b, l4) = g.takt(&welt, &karte, 4);
        assert!(l4.iter().any(|z| z.contains("UNERWARTETER SCHADEN - Einheit 11")), "{:?}", l4);
        assert!(g.halt_grund.take().is_some_and(|x| x.contains("Einheit 11")));
        // Einheit 10 brennt laenger als die Frist - haelt an
        let frist = (2.0 * g.werte.zuend_takte()).ceil() as i32;
        let mut halt = None;
        for t in 5..5 + frist + 2 {
            welt.einheiten[0].leben -= 75;
            g.takt(&welt, &karte, t);
            if let Some(x) = g.halt_grund.take() {
                // Kern 140: in dieser Testwelt bewegt sich keine Einheit - der Waechter "Befehl abgelehnt" meldet das zu Recht; hier
                // geht es um die Brand-Frist
                if x.contains("BEFEHL ABGELEHNT") {
                    continue;
                }
                halt = Some((t, x));
                break;
            }
        }
        let (t, grund) = halt.expect("zu lange im Brand haelt an");
        assert!(grund.contains("Einheit 10") && t > 3 + frist, "Takt {} Frist {}: {}", t, frist, grund);
    }

    /// Kern 104 (Lauf 103: Assassine 203 verlor 6 x 1200, der Plan sagte 294): Verlust ueber der Vorhersage haelt an, darunter nicht
    #[test]
    fn mehr_schaden_als_vorhergesagt_haelt_an_kern104() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut w = werte();
        w.halt = true;
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        g.takt(&welt, &karte, 2);
        // der Plan sagt 500 Schaden voraus
        g.plan.as_mut().unwrap().schritte[0].schaden = 500.0;
        welt.einheiten[0].leben -= 300;
        let (_b, l3) = g.takt(&welt, &karte, 3);
        assert!(!l3.iter().any(|z| z.contains("UNERWARTETER")) && g.halt_grund.is_none(), "300 von 500: kein Halt {:?}", l3);
        welt.einheiten[1].leben -= 300;
        let (_b, l4) = g.takt(&welt, &karte, 4);
        assert!(l4.iter().any(|z| z.contains("UNERWARTETER SCHADEN - Einheit 11") && z.contains("seit dem Plan 600") && z.contains("sagte 500")), "{:?}", l4);
        assert!(g.halt_grund.take().is_some_and(|x| x.contains("Einheit 11")));
        // Kern 106: ein neuer Plan fuer dasselbe Ziel zaehlt neu - 300 nach dem neuen Plan bei 500 Vorhersage halten nicht an
        let t = 4 + g.werte.neu_nach;
        g.signatur.clear(); // erzwingt den neuen Plan (dasselbe Ziel)
        let (_b, l5) = g.takt(&welt, &karte, t);
        assert!(l5.iter().any(|z| z.contains("Plan neu")), "Vorbedingung: neuer Plan {:?}", l5);
        g.plan.as_mut().unwrap().schritte[0].schaden = 500.0;
        g.schaden_gemeldet.clear();
        welt.einheiten[0].leben -= 300;
        let (_b, l6) = g.takt(&welt, &karte, t + 1);
        // Kern 140: die Testwelt steht still - die Waechter "Befehl abgelehnt"/"kein Fortschritt" melden das zu Recht; hier zaehlt nur der Schaden
        assert!(!l6.iter().any(|z| z.contains("UNERWARTETER")) && g.halt_grund.as_ref().is_none_or(|x| !x.contains("UNERWARTETER")), "neu gezaehlt: {:?} {:?}", l6, g.halt_grund);
    }

    /// Kern 108 (Lauf 108 Takt 3425): mit Spielraum 25 % haelt 600 bei 500 vorhergesagt nicht an, 700 schon; Vorhersage 0 bleibt streng
    #[test]
    fn halt_mit_spielraum_kern108() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut w = Werte::lesen(&(werte_text() + "halt_spiel 0.25
")).unwrap();
        assert_eq!(w.halt_spiel, 0.25);
        w.halt = true;
        let mut g = Gruppe::neu(w.clone(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        g.takt(&welt, &karte, 2);
        g.plan.as_mut().unwrap().schritte[0].schaden = 500.0;
        welt.einheiten[0].leben -= 600;
        let (_b, l3) = g.takt(&welt, &karte, 3);
        assert!(!l3.iter().any(|z| z.contains("UNERWARTETER")) && g.halt_grund.is_none(), "600 bei 500 und 25 %: kein Halt {:?}", l3);
        welt.einheiten[1].leben -= 100;
        let (_b, l4) = g.takt(&welt, &karte, 4);
        assert!(l4.iter().any(|z| z.contains("UNERWARTETER SCHADEN - Einheit 11")), "700 > 625: Halt {:?}", l4);
        // Vorhersage 0: der erste Verlust haelt an, auch mit Spielraum
        let mut welt2 = Welt::neu();
        welt2.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt2.gebaeude = welt.gebaeude.clone();
        let mut g2 = Gruppe::neu(w, 7, 24, 2, 5);
        g2.takt(&welt2, &karte, 1);
        g2.takt(&welt2, &karte, 2);
        welt2.einheiten[0].leben -= 20;
        let (_b, l5) = g2.takt(&welt2, &karte, 3);
        assert!(l5.iter().any(|z| z.contains("UNERWARTETER SCHADEN - Einheit 10")), "{:?}", l5);
    }

    /// Kern 93 (Daniel 23:17 "immer die minimale pause moeglich nehmen ... das ist 1 tick"): unerwarteter Schaden und Tod setzen den Grund
    /// fuer den Halt im selben Takt - nur mit der Werte-Zeile halt 1
    #[test]
    fn halt_im_selben_takt_bei_schaden_und_tod_kern93() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let lauf = |halt: bool| {
            let mut welt = Welt::neu();
            welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
            welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
            let mut w = werte();
            w.halt = halt;
            let mut g = Gruppe::neu(w, 7, 24, 2, 5);
            g.takt(&welt, &karte, 1);
            g.takt(&welt, &karte, 2);
            welt.einheiten[0].leben -= 300;
            g.takt(&welt, &karte, 3);
            let schaden = g.halt_grund.take();
            // Einheit 10 stirbt: sie fehlt in der Liste
            welt.einheiten.remove(0);
            let mut tod = None;
            let mut log = Vec::new();
            for t in 4..4 + g.werte.weg_nach + 3 {
                log.extend(g.takt(&welt, &karte, t).1);
                if let Some(x) = g.halt_grund.take() {
                    tod = Some((t, x));
                }
            }
            (schaden, tod, log)
        };
        let (schaden, tod, log) = lauf(true);
        assert!(schaden.is_some_and(|x| x.contains("UNERWARTETER SCHADEN Einheit 10")), "Schaden haelt an");
        let (_t, grund) = tod.expect("Tod haelt an");
        assert!(grund.contains("TOD Einheit 10") && log.iter().any(|z| z.contains("TOD - Einheit 10")), "{:?}", log);
        let (s2, t2, l2) = lauf(false);
        assert!(s2.is_none() && t2.is_none(), "ohne halt kein Halt");
        assert!(l2.iter().any(|z| z.contains("TOD - Einheit 10")), "gemeldet wird trotzdem");
    }

    /// Kern 94: ein Steinmetz (Art 7) mit Reichweite 3 - der Weg weicht ihm nur aus, wenn er direkt daneben fuehrt
    #[test]
    fn arbeiter_mit_eigener_reichweite_kern94() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "nahkampf 7 20 3
nah_reichweite 25
")).unwrap();
        assert_eq!(w.nah_r.get(&7), Some(&3.0));
        let mut welt = Welt::neu();
        welt.einheiten = vec![Einheit { nr: 90, besitzer: 1, typ: 7, x: 150, y: 150, leben: 2000, zustand: 1, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let r = Rechner::neu(&karte, &w, &lage, 2);
        assert_eq!(r.nah_an(&[], (152, 150)), 20.0, "2 Felder: in Reichweite");
        assert_eq!(r.nah_an(&[], (160, 150)), 0.0, "10 Felder: ausserhalb (nicht 25)");
    }

    /// Kern 103 (Lauf 102 Takt 5455): ein Arbeiter erreicht die Ecke einer Zelle, deren Mitte er nicht erreicht - die Zelle zaehlt
    #[test]
    fn nahkaempfer_an_der_ecke_der_zelle_kern103() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "nahkampf 3 20 5\nnah_reichweite 25\n")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![Einheit { nr: 272, besitzer: 1, typ: 3, x: 205, y: 360, leben: 10000, zustand: 1, arbeitsplatz: 20, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let r = Rechner::neu(&karte, &w, &lage, 2);
        assert_eq!(w.zelle, 4);
        assert_eq!(r.mitte((52, 89)), (210, 358));
        assert_eq!(r.nah_an(&[], (210, 358)), 0.0, "Vorbedingung: die Mitte liegt 5,4 Felder weg");
        assert_eq!(r.nah_an_zelle(&[], (52, 89)), 20.0, "die Ecke (208, 359) liegt 3,2 Felder weg");
        assert_eq!(r.nah_an_zelle(&[], (54, 89)), 0.0, "zwei Zellen weiter: naechstes Feld (216, 359) 11 Felder weg");
        assert_eq!(zelle_abstand2(4, (51, 90), (205, 360)), 0.0, "in der Zelle selbst");
    }

    /// Kern 105 (Lauf 104 Takt 2716): ein Nahkaempfer an der Startzelle kostet den Plan Leben - die Gruppe muss erst aus seiner Reichweite
    #[test]
    fn nahkaempfer_am_start_zaehlt_kern105() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "nahkampf 7 20 5
nah_reichweite 25
")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(217, 100, 150)];
        welt.gebaeude = vec![Gebaeude { nr: 83, besitzer: 1, typ: 32, x: 160, y: 150, leben: 200, ..Default::default() }];
        let m: Vec<_> = welt.einheiten.iter().map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let plane = |welt: &Welt| {
            let lage = Gruppe::lage_aus(welt, &w, 2);
            let mut r = Rechner::neu(&karte, &w, &lage, 2);
            r.planen(&m, 83).into_iter().next().unwrap()
        };
        let ohne = plane(&welt);
        assert_eq!(ohne.schritte[0].schaden, 0.0, "Vorbedingung: {}", ohne.text());
        // ein Steinmetz steht 2 Felder hinter dem Speertraeger (vom Ziel weg) und schlaegt ihn
        welt.einheiten.push(Einheit { nr: 254, besitzer: 1, typ: 7, x: 98, y: 151, leben: 9000, zustand: 106, ..Default::default() });
        let mit = plane(&welt);
        assert!(mit.schritte[0].schaden > 0.0, "der Weg aus seiner Reichweite kostet: {}", mit.text());
    }

    /// Kern 107 (Lauf 107 Takt 2622): ein Nahkaempfer kommt weniger als neu_ab_feldern naeher, aber in Reichweite - die Gruppe plant neu
    #[test]
    fn nahkaempfer_kommt_in_reichweite_plant_neu_kern107() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(218, 100, 100), Einheit { nr: 262, besitzer: 1, typ: 7, x: 100, y: 109, leben: 10000, zustand: 2, ..Default::default() }];
        welt.gebaeude = vec![Gebaeude { nr: 15, besitzer: 1, typ: 32, x: 200, y: 100, leben: 200, ..Default::default() }];
        let w = Werte::lesen(&(werte_text() + "nahkampf 7 20 5
nah_reichweite 25
")).unwrap();
        assert!(w.neu_ab_feldern > 5, "Vorbedingung: neu_ab_feldern {} groesser als die Reichweite", w.neu_ab_feldern);
        let mut g = Gruppe::neu(w, 15, 24, 2, 5);
        let (_b, l1) = g.takt(&welt, &karte, 1);
        assert!(l1.iter().any(|z| z.contains("Plan neu")), "{:?}", l1);
        // er geht 2 Felder naeher (weniger als neu_ab_feldern) - mit 7 Feldern noch ausser Reichweite (5 + 1): kein neuer Plan
        welt.einheiten[1].y = 107;
        let (_b, l2) = g.takt(&welt, &karte, 2);
        assert!(!l2.iter().any(|z| z.contains("Plan neu") || z.contains("kommt in Reichweite")), "{:?}", l2);
        // noch 3 Felder: jetzt in Reichweite (4 Felder) - neuer Plan im selben Takt
        welt.einheiten[1].y = 104;
        let (_b, l3) = g.takt(&welt, &karte, 3);
        assert!(l3.iter().any(|z| z.contains("Nahkaempfer 262 kommt in Reichweite")) && l3.iter().any(|z| z.contains("Plan neu")), "{:?}", l3);
    }

    /// Kern 109 (Fehler-Auge Lauf 88): mit dem Schalter geht die Welle mit dem Anwesenden los, wenn dessen Plan ohne Tote aufgeht - der
    /// Nachzuegler sammelt fuer die naechste; ohne Schalter wartet sie wie seit Kern 67
    #[test]
    fn welle_geht_mit_den_anwesenden_kern109() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let lauf = |schalter: bool| {
            let mut w = werte();
            w.mit_anwesenden = schalter;
            let mut welt = Welt::neu();
            welt.einheiten = vec![speer(10, 100, 100), speer(11, 101, 100)];
            welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
            let mut g = Gruppe::neu(w, 7, 24, 2, 5);
            g.takt(&welt, &karte, 1);
            let s = g.sammel_fest.unwrap();
            (welt.einheiten[0].x, welt.einheiten[0].y) = s;
            (welt.einheiten[1].x, welt.einheiten[1].y) = (s.0 - 40, s.1);
            let mut log = Vec::new();
            for t in (100..300).step_by(20) {
                welt.einheiten[1].x = s.0 - 40 + (t - 100) / 20; // er laeuft noch, ein Feld je 20 Takte
                log.extend(g.takt(&welt, &karte, t).1);
                if g.phase == Phase::Angriff {
                    return (Some(t), g.welle.clone(), log);
                }
            }
            (None, g.welle.clone(), log)
        };
        let (t, welle, log) = lauf(true);
        assert!(t.is_some(), "mit Schalter: los ohne den Laufenden {:?}", log);
        assert_eq!(welle, Some([10].into_iter().collect()), "nur der Anwesende geht");
        assert!(log.iter().any(|z| z.contains("1 von 2 am Sammelpunkt - der Plan nur mit ihnen geht auf")), "{:?}", log);
        let (t0, _w, _l) = lauf(false);
        assert!(t0.is_none(), "ohne Schalter wartet die Welle auf den, der noch laeuft (Kern 67)");
    }

    /// Kern 169 (Versuch 6, Takt 121334): drei von vier am Sammelpunkt, das Ziel unter einem Bogenschuetzen faellt mit ihnen, aber mit Toten -
    /// sie gehen los (vorher: warten auf den vierten, der festhing)
    #[test]
    fn anwesende_gehen_auch_mit_toten_los_kern169() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut w = werte();
        w.mit_anwesenden = true;
        let mut welt = Welt::neu();
        welt.einheiten = (0..4).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(bogen(50, 166, 106));
        welt.gebaeude = vec![Gebaeude { nr: 24, besitzer: 1, typ: 32, x: 160, y: 100, leben: 200, ..Default::default() }];
        let mut g = Gruppe::neu(w.clone(), 24, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for i in 0..3 {
            (welt.einheiten[i].x, welt.einheiten[i].y) = (s.0, s.1 + i as i32 - 1);
        }
        (welt.einheiten[3].x, welt.einheiten[3].y) = (s.0 - 40, s.1);
        // Vorbedingung: mit den drei faellt das Ziel nur mit Toten
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let drei: Vec<_> = welt.einheiten[..3].iter().map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let p = r.planen_ziel(&drei, Ziel::Gebaeude(24)).into_iter().next().unwrap();
        assert!(p.fall.is_some() && p.schritte.iter().any(|x| x.n_danach < 3), "Vorbedingung: faellt, mit Toten {}", p.text());
        let mut log = Vec::new();
        let mut los = None;
        for t in (100..300).step_by(20) {
            welt.einheiten[3].x = s.0 - 40 + (t - 100) / 20;
            log.extend(g.takt(&welt, &karte, t).1);
            if g.phase == Phase::Angriff {
                los = Some(t);
                break;
            }
        }
        assert!(los.is_some(), "die drei gehen los {:?}", log);
        assert!(log.iter().any(|z| z.contains("3 von 4 am Sammelpunkt - der Plan nur mit ihnen geht auf")), "{:?}", log);
    }

    /// Kern 169: der Verteiler nimmt die Truppe mit den wenigsten Toten, bei gleich vielen Toten die kleinste - nicht die mit dem
    /// kleinsten Verlust an Leben (der sinkt mit jedem weiteren Mitglied)
    #[test]
    fn verteiler_wenigste_tote_dann_kleinste_kern169() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..12).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(bogen(50, 166, 106));
        welt.gebaeude = vec![Gebaeude { nr: 24, besitzer: 1, typ: 32, x: 160, y: 100, leben: 200, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 0, 24, 2, 5);
        let _ = g.takt(&welt, &karte, 1);
        let frei = g.frei();
        // Erwartung aus derselben Rechnung, Groesse fuer Groesse wie der Verteiler (1, 2, 3, 4, 8, 12)
        let lage = Gruppe::lage_aus(&welt, &werte(), 2);
        let w = werte();
        let mut je_n = Vec::new();
        let mut pool = frei.clone();
        pool.sort_by_key(|m| ((m.1 .0 - 160).pow(2) + (m.1 .1 - 100).pow(2), m.0));
        for n in [1usize, 2, 3, 4, 8, 12] {
            let mut r = Rechner::neu(&karte, &w, &lage, 2);
            if let Some((p, v)) = r.schafft_mit_verlust(&pool[..n], Ziel::Gebaeude(24)) {
                je_n.push((n, n as i32 - p.schritte.last().unwrap().n_danach, v));
            }
        }
        let min_tote = je_n.iter().map(|x| x.1).min().unwrap();
        let soll = je_n.iter().filter(|x| x.1 == min_tote).map(|x| x.0).min().unwrap();
        let min_verlust_n = je_n.iter().min_by(|a, b| a.2.partial_cmp(&b.2).unwrap()).unwrap().0;
        assert!(soll < min_verlust_n, "Vorbedingung: wenigste Tote schon mit weniger Koepfen als der kleinste Verlust {:?}", je_n);
        let (neu, log, _, _) = g.verteilen(&welt, &karte, &frei, &HashSet::new(), 10, 2);
        assert_eq!(neu.len(), 1, "{:?}", log);
        assert_eq!(neu[0].1.len(), soll, "wenigste Tote ({}), dann kleinste: {:?} {:?}", min_tote, je_n, log);
    }

    /// Kern 110 (Lauf 109, Speertraeger 217): ein Nachzuegler, der im Zustand "laeuft" festhaengt, bekommt den neuen Weg erzwungen - sonst
    /// haelt das Buch ihn fuer doppelt und schickt nichts
    #[test]
    fn neuer_weg_fuer_festhaengende_wird_erzwungen_kern110() {
        // wie Truppe 76 in Lauf 109: ein einziges Mitglied, es haengt fest - die Gruppe wartet und schickt ihm alle neu_nach Takte einen Weg
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(11, 101, 100)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        (welt.einheiten[0].x, welt.einheiten[0].y) = (s.0 - 30, s.1);
        // im Spiel "laeuft" er (Zustand 101) und sein Laufziel ist der erste Wegpunkt des Befehls, den die Gruppe schickte - fuer "folgt der
        // Kette" sieht das richtig aus, nur kommt er nicht vom Fleck (Lauf 109: Einheit 217 am Wegpunkt (274, 218))
        welt.einheiten[0].zustand = crate::haende::LAEUFT as i16;
        let mut erzwungen = None;
        for t in (100..1000).step_by(10) {
            let (b, l) = g.takt(&welt, &karte, t);
            if l.iter().any(|z| z.contains("Einheit 11 kommt seit")) {
                erzwungen = b.iter().find(|x| x.0 == 11).map(|x| x.2);
                break;
            }
            if let Some(k) = b.iter().find(|x| x.0 == 11).and_then(|x| x.1.first().copied()) {
                (welt.einheiten[0].laufx, welt.einheiten[0].laufy) = (k.a as i16, k.b as i16);
            }
        }
        assert_eq!(erzwungen, Some(true), "der neue Weg geht erzwungen raus");
    }

    /// Kern 111 (Lauf 109/110: Treffer aus 42-45 Feldern, der Plan rechnete bis 40): Feuer zaehlt bis zum aeussersten Band
    #[test]
    fn schuetzengefahr_bis_zum_aeussersten_band_kern111() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "schuetze 22 40
band 22 45 9.3
")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![Einheit { nr: 184, besitzer: 1, typ: 22, x: 100, y: 100, leben: 10000, zustand: 1, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        assert!(r.feuer_an(&[], (143, 100), None) > 0.0, "43 Felder: im Band bis 45");
        assert_eq!(r.feuer_an(&[], (146, 100), None), 0.0, "46 Felder: ausserhalb");
    }

    /// Kern 113 (Daniel 22.11.2026 16:07): eigene Unterstuetzung am Stand teilt das Feuer im Plan; kommt sie dazu, plant die Gruppe neu
    #[test]
    fn unterstuetzung_kommt_dazu_kern113() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = werte();
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), bogen(50, 215, 215)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let plane = |welt: &Welt| {
            let lage = Gruppe::lage_aus(welt, &w, 2);
            let mut r = Rechner::neu(&karte, &w, &lage, 2);
            r.planen(&m, 7).into_iter().next().unwrap()
        };
        let allein = plane(&welt);
        assert!(allein.schritte[0].schaden > 0.0, "Vorbedingung: Feuer am Stand {}", allein.text());
        // drei eigene Speertraeger (keine Mitglieder) stehen am Ziel: sie ziehen Schuesse auf sich
        let mut mit = Welt::neu();
        mit.einheiten = welt.einheiten.clone();
        mit.gebaeude = welt.gebaeude.clone();
        for (i, p) in allein.schritte[0].zellen.iter().rev().take(1).enumerate() {
            let c = (p.0 * w.zelle + w.zelle / 2, p.1 * w.zelle + w.zelle / 2);
            for k in 0..3 {
                mit.einheiten.push(speer(60 + i as i32 * 3 + k, c.0 + k, c.1));
            }
        }
        let geteilt = plane(&mit);
        assert!(geteilt.schritte[0].schaden < allein.schritte[0].schaden, "geteiltes Feuer: {} gegen {}", geteilt.text(), allein.text());
        // die Gruppe selbst (ohne den Bogenschuetzen, damit sie einen Plan hat): ein eigener Kaempfer kommt in ihre Naehe - neuer Plan
        welt.einheiten.retain(|e| e.besitzer == 2);
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        g.ohne = [70].into_iter().collect();
        let (_b, l1) = g.takt(&welt, &karte, 1);
        assert!(l1.iter().any(|z| z.contains("Plan neu")));
        let (_b, l2) = g.takt(&welt, &karte, 2);
        assert!(!l2.iter().any(|z| z.contains("Plan neu")), "nichts geaendert: kein neuer Plan {:?}", l2);
        // Kern 142: ein eigener Kaempfer neben dem Mitglied, aber 100 Felder vom Stand, aendert den Plan nicht (Helfer teilen das Feuer nur
        // am Stand) - kein neuer Plan mehr. Vorher: jede eigene Einheit im Umkreis 25 loeste einen aus (Lauf 133: 67 % gleiche Plaene)
        welt.einheiten.push(speer(70, 104, 100));
        let (_b, l3) = g.takt(&welt, &karte, 3);
        assert!(!l3.iter().any(|z| z.contains("Plan neu")), "Helfer fern vom Stand: kein neuer Plan {:?}", l3);
        // derselbe Kaempfer steht am Stand des Plans: neuer Plan, und der Grund steht dabei
        let st = {
            let p = g.plan.as_ref().unwrap();
            let c = p.schritte[0].zellen[p.schritte[0].zellen.len() - 2];
            (c.0 * g.werte.zelle + g.werte.zelle / 2, c.1 * g.werte.zelle + g.werte.zelle / 2)
        };
        let e = welt.einheiten.iter_mut().find(|e| e.nr == 70).unwrap();
        (e.x, e.y) = (st.0 + 1, st.1);
        let (_b, l4) = g.takt(&welt, &karte, 4);
        assert!(l4.iter().any(|z| z.contains("Plan neu")), "Unterstuetzung am Stand: neuer Plan {:?}", l4);
        assert!(l4.iter().any(|z| z.contains("neu planen - Grund: eigene Hilfe am Stand")), "{:?}", l4);
    }

    #[test]
    fn zielwechsel_eines_schuetzen_plant_sichtbare_nicht_neu_kern142() {
        // Kern 142: bei sichtbaren Gruppen (sicht 0) benutzt der Plan nicht, wer gerade auf sie zielt - ein Schuetze, der ein Mitglied
        // ins Ziel nimmt, loest keinen neuen Plan aus. Unsichtbare (sicht > 0) planen weiter neu (Kern 127)
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        for (sicht, soll) in [(0.0, false), (20.0, true)] {
            let mut w = werte();
            w.sicht = sicht;
            let mut welt = Welt::neu();
            welt.einheiten = vec![speer(10, 100, 100), bogen(50, 110, 100)];
            welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
            let mut g = Gruppe::neu(w, 7, 24, 2, 5);
            let (_b, l1) = g.takt(&welt, &karte, 1);
            assert!(l1.iter().any(|z| z.contains("Plan neu")), "{:?}", l1);
            // Takt 2: beim Losgehen plant die Gruppe einmal vom Sammelpunkt aus neu (Probe 50) - danach ist Ruhe. Kern 144: der Grund steht dabei
            let (_b, l2) = g.takt(&welt, &karte, 2);
            // (die unsichtbare Gruppe plant in Takt 2 nicht neu - wo ein Plan kommt, steht sein Grund)
            if l2.iter().any(|z| z.contains("Plan neu")) {
                assert!(l2.iter().any(|z| z.contains("neu planen - Grund: Losgehen vom Sammelpunkt")), "{:?}", l2);
            } else {
                assert!(sicht > 0.0, "die sichtbare Gruppe plant beim Losgehen neu: {:?}", l2);
            }
            let (_b, l3) = g.takt(&welt, &karte, 3);
            assert!(!l3.iter().any(|z| z.contains("Plan neu")), "nichts geaendert {:?}", l3);
            // der Bogenschuetze nimmt Mitglied 10 ins Ziel (Zustand 6 = schiesst)
            let e = welt.einheiten.iter_mut().find(|e| e.nr == 50).unwrap();
            e.zieleinheit = 10;
            e.zustand = 6;
            let (_b, l4) = g.takt(&welt, &karte, 4);
            assert_eq!(l4.iter().any(|z| z.contains("Plan neu")), soll, "sicht {}: {:?}", sicht, l4);
        }
    }

    #[test]
    fn plan_grund_nennt_den_geaenderten_teil_kern142() {
        let alt = vec![7, 10, 11, -1, 50, 51, -2, -3, -5, -6];
        assert_eq!(sig_grund(&alt, &alt), Vec::<&str>::new());
        assert_eq!(sig_grund(&alt, &[7, 10, 11, -1, 50, -2, -3, -5, -6]), vec!["Schuetzen"]);
        assert_eq!(sig_grund(&alt, &[7, 10, -1, 50, 51, -2, 30, -3, -5, -6]), vec!["Ziel oder Mitglieder", "Nahkaempfer in der Naehe"]);
        assert_eq!(sig_grund(&alt, &[7, 10, 11, -1, 50, 51, -2, -3, 70, -5, -6, 10]), vec!["eigene Hilfe am Stand", "Brand"]);
        // mit der Sicht-Marke (-4) einer unsichtbaren Gruppe
        assert_eq!(sig_grund(&[7, 10, -1, -2, -3, -4, 0, -5, -6], &[7, 10, -1, -2, -3, -4, 1, -5, 50, -6]), vec!["Sichtgrenze", "Beschuss"]);
        assert_eq!(sig_grund(&[], &alt), vec!["erzwungen (Signatur geloescht)"]);
    }

    /// Kern 114 (Lauf 112, Assassine 202): ohne Plan sagt die Gruppe 0 voraus - der erste Verlust haelt an
    #[test]
    fn ohne_plan_ist_jeder_verlust_unerwartet_kern114() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100)];
        let mut w = werte();
        w.halt = true;
        let mut g = Gruppe::neu(w, 7, 24, 2, 5); // Hauptziel 7 gibt es nicht, kein anderes Ziel - kein Plan
        g.takt(&welt, &karte, 1);
        g.takt(&welt, &karte, 2);
        assert!(g.plan.is_none(), "Vorbedingung: kein Plan");
        welt.einheiten[0].leben -= 450;
        let (_b, l) = g.takt(&welt, &karte, 3);
        assert!(l.iter().any(|z| z.contains("UNERWARTETER SCHADEN - Einheit 10")), "{:?}", l);
        assert!(g.halt_grund.is_some());
    }

    /// Kern 115 (Daniel 22.11. 16:17 "alle einheiten brauchen einen plan"): eine Gruppe ohne Ziel wartet an einem sicheren Ort - wer in
    /// Gefahr steht, bekommt den Lauf dorthin erzwungen
    #[test]
    fn ohne_ziel_sicher_warten_kern115() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), bogen(50, 120, 100)]; // kein Gebaeude: kein Ziel; ein Bogenschuetze 20 Felder weit
        // die Gefahrenweite der Bogenschuetzen (spielwerte.gefahr) und der Abstand zu Feinden wie in den echten Werten
        let w = Werte::lesen(&(werte_text() + "gefahr 22 45
sammel_abstand 25
")).unwrap();
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let mut befehle = Vec::new();
        let mut log = Vec::new();
        for t in 1..4 {
            let (b, l) = g.takt(&welt, &karte, t);
            befehle.extend(b);
            log.extend(l);
        }
        let h = g.heim.expect("ein sicherer Ort");
        let d = (((h.0 - 120).pow(2) + (h.1 - 100).pow(2)) as f64).sqrt();
        assert!(d > 45.0, "sicherer Ort ausserhalb der Bogengefahr: {:?} ({:.0} Felder) {:?}", h, d, log);
        let k = befehle.iter().find(|x| x.0 == 10).expect("der Speertraeger in Gefahr bekommt einen Befehl");
        assert!(k.2, "in Gefahr erzwungen");
        assert_eq!(k.1.last(), Some(&Auftrag { art: LAUF, a: h.0, b: h.1 }));
    }

    /// Kern 116: wer aus einer Truppe zurueckkommt, bekommt im naechsten Takt den Befehl des Plans der Hauptgruppe - auch wenn sie ihm
    /// frueher schon denselben gab
    #[test]
    fn zurueck_aus_der_truppe_bekommt_den_plan_der_hauptgruppe_kern116() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 140, 100)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        let (b1, _) = g.takt(&welt, &karte, 1);
        let (b2, _) = g.takt(&welt, &karte, 2);
        assert!(b1.iter().any(|x| x.0 == 11) || b2.iter().any(|x| x.0 == 11), "Vorbedingung: 11 bekam seinen Weg");
        let (b3, _) = g.takt(&welt, &karte, 3);
        assert!(!b3.iter().any(|x| x.0 == 11), "derselbe Befehl kommt nicht jeden Takt neu");
        // 11 war in einer Truppe (hat dort andere Befehle bekommen) und kommt zurueck
        g.vergessen(&[11]);
        let (b4, _) = g.takt(&welt, &karte, 4);
        assert!(b4.iter().any(|x| x.0 == 11), "zurueck aus der Truppe: der Plan der Hauptgruppe fuehrt ihn sofort {:?}", b4);
    }

    /// Kern 117 (Daniel 22.11. 16:18 "eine dummy-test einheit aufstellen welche module diese automatisch bekommt"): eine erfundene Art 99 mit
    /// Werte-Zeile fern bekommt den Fernkampf-Teil ohne eigenen Code - Ziel nach Wert, Stand ausserhalb der feindlichen Bogengefahr, Ausweichen
    /// vor einem Nahkaempfer erzwungen
    #[test]
    fn dummy_fernkaempfer_ziel_stand_und_ausweichen_kern117() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let text = werte_text() + "fern 40\neigen 99\ngold 99 10\ngefahr 22 45\nsammel_abstand 25\nbewaffnet 22\nbewaffnet 24\n";
        let w = Werte::lesen(&text).unwrap();
        let mut welt = Welt::neu();
        let ich = Einheit { nr: 10, besitzer: 2, typ: 99, x: 100, y: 100, leben: 2500, zustand: 1, ..Default::default() };
        let arbeiter = Einheit { nr: 20, besitzer: 1, typ: 3, x: 170, y: 100, leben: 1000, zustand: 1, arbeitsplatz: 7, ..Default::default() };
        let haus = Gebaeude { nr: 7, besitzer: 1, typ: 32, x: 180, y: 96, leben: 200, ..Default::default() };
        let feindbogen = Einheit { nr: 30, besitzer: 1, typ: 22, x: 170, y: 130, leben: 2500, zustand: 1, ..Default::default() };
        welt.einheiten = vec![ich, arbeiter, feindbogen];
        welt.gebaeude = vec![haus];
        let mut g = Gruppe::neu(w, 7, 99, 2, 5);
        let (b, log) = g.takt(&welt, &karte, 1);
        let k = b.iter().find(|x| x.0 == 10).unwrap_or_else(|| panic!("der Fernkaempfer bekommt einen Befehl {:?}", log));
        assert_eq!(k.1.last(), Some(&Auftrag { art: ANGRIFF_EINHEIT, a: 20, b: 0 }), "Ziel = der Arbeiter (Wert 50 > Bogenschuetze 10) {:?}", log);
        let st = k.1.iter().rev().find(|a| a.art == LAUF).map(|a| (a.a, a.b)).expect("ein Lauf zum Stand");
        let luft = |a: (i32, i32), b: (i32, i32)| (((a.0 - b.0).pow(2) + (a.1 - b.1).pow(2)) as f64).sqrt();
        assert!(luft(st, (170, 100)) <= 40.0, "Stand in eigener Reichweite: {:?}", st);
        assert!(luft(st, (170, 130)) > 45.0, "Stand ausserhalb der Bogengefahr: {:?}", st);
        assert!(g.plan.is_none() && !g.kann_angreifen, "kein Gebaeudeplan fuer Fernkaempfer");
        // derselbe Takt noch einmal: kein neuer Befehl
        let (b2, _) = g.takt(&welt, &karte, 2);
        assert!(b2.iter().all(|x| x.0 != 10), "die Wahl gilt weiter - kein Befehl jeden Takt");
        // ein feindlicher Speertraeger kommt bis 5 Felder heran: erzwungen weg, an einen Stand ausserhalb seiner Reichweite
        welt.einheiten.push(Einheit { nr: 40, besitzer: 1, typ: 24, x: 105, y: 100, leben: 12500, zustand: 1, ..Default::default() });
        let (b3, log3) = g.takt(&welt, &karte, 3);
        let k3 = b3.iter().find(|x| x.0 == 10).unwrap_or_else(|| panic!("Ausweichen {:?}", log3));
        assert!(k3.2, "in Gefahr erzwungen");
        let st3 = k3.1.iter().rev().find(|a| a.art == LAUF).map(|a| (a.a, a.b)).expect("Lauf weg vom Speertraeger");
        assert!(luft(st3, (105, 100)) > 25.0, "neuer Stand ausserhalb der Nahkampf-Weite: {:?}", st3);
        // keine Truppen fuer Fernkaempfer
        let frei = g.frei();
        let (neu, _, _, _) = g.verteilen(&welt, &karte, &frei, &HashSet::new(), 10, 4);
        assert!(neu.is_empty());
    }

    /// Kern 126 (Lauf 125 Takt 10522): ein Fernkaempfer, der in Gefahr gegen seinen Angreifer kaempft, bekommt nicht jeden Takt einen neuen Befehl,
    /// die Vorhersage waechst nicht mit - verliert er weiter Leben, haelt der Kern an
    #[test]
    fn fernkaempfer_im_nahkampf_kein_dauerbefehl_kern126() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let text = werte_text() + "fern 40
eigen 99
gold 99 10
sammel_abstand 25
bewaffnet 24
";
        let w = Werte::lesen(&text).unwrap();
        let mut welt = Welt::neu();
        let ich = Einheit { nr: 10, besitzer: 2, typ: 99, x: 100, y: 100, leben: 10000, zustand: 106, nahziel: 40, ..Default::default() };
        let feind = Einheit { nr: 40, besitzer: 1, typ: 24, x: 102, y: 100, leben: 12500, zustand: 106, ..Default::default() };
        welt.einheiten = vec![ich, feind];
        let mut g = Gruppe::neu(w, 0, 99, 2, 5);
        let (b1, l1) = g.takt(&welt, &karte, 1);
        assert!(b1.iter().any(|x| x.0 == 10 && x.2), "Vorbedingung: erzwungen weg {:?}", l1);
        let e1 = g.erwartet_wege;
        let (b2, _) = g.takt(&welt, &karte, 2);
        assert!(b2.iter().all(|x| x.0 != 10), "er kaempft gegen sein Ziel - kein neuer Befehl jeden Takt");
        assert_eq!(g.erwartet_wege, e1, "die Vorhersage waechst nicht mit");
        welt.einheiten[0].leben = 10000 - (2.0 * e1) as i32 - 100;
        let (_, l3) = g.takt(&welt, &karte, 3);
        assert!(l3.iter().any(|z| z.contains("UNERWARTETER")), "er kommt nicht heraus und verliert weiter: Halt {:?}", l3);
    }

    /// Kern 125 (Lauf 124 Takt 5974): ein Mitglied der Reserve steht neben einem zuschlagenden Arbeiter - es laeuft erzwungen zum Treffpunkt,
    /// und der erwartete Schaden (Nahkampf am Start) haelt den Halt bei einem kleinen Verlust zurueck
    #[test]
    fn reserve_in_gefahr_laeuft_mit_vorhersage_kern125() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "nahkampf 3 20 5\nbewaffnet 24\n")).unwrap();
        let mut welt = Welt::neu();
        let arbeiter = Einheit { nr: 60, besitzer: 1, typ: 3, x: 151, y: 150, leben: 1000, zustand: 1, ..Default::default() };
        welt.einheiten = vec![speer(10, 190, 196), speer(11, 150, 150), arbeiter];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        g.phase = Phase::Angriff;
        g.welle = Some([10].into_iter().collect());
        g.heim = Some((100, 100));
        let (b1, l1) = g.takt(&welt, &karte, 1);
        let k = b1.iter().find(|x| x.0 == 11).unwrap_or_else(|| panic!("die Reserve bekommt den Weg {:?}", l1));
        assert!(k.2, "in Gefahr erzwungen");
        assert!(g.erwartet_wege > 0.0, "der Arbeiter am Start zaehlt");
        welt.einheiten[1].leben = 12480; // ein Schlag des Arbeiters
        let (_, l2) = g.takt(&welt, &karte, 2);
        assert!(!l2.iter().any(|z| z.contains("UNERWARTETER")), "erwartet ({:.0}): {:?}", g.erwartet_wege, l2);
    }

    /// Kern 124 (Lauf 123 Takt 9103): wer sich ohne Plan durchs Feuer zurueckzieht, hat eine Vorhersage - ein Verlust darunter haelt nicht an,
    /// einer weit darueber schon
    #[test]
    fn rueckzug_durchs_feuer_hat_eine_vorhersage_kern124() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), bogen(50, 120, 100)];
        // ein schwacher Schuetze (6 je Takt): der Rueckzug kostet weniger als ein Leben, sonst prueft der Test den Tod statt den Halt
        // kein_schuetzenziel wie im Spiel (Kern 72) - sonst greift die Gruppe den schwachen Schuetzen an statt sich zurueckzuziehen
        let w = Werte::lesen(&(werte_text().replace("band 22 45 60", "band 22 45 6") + "gefahr 22 45\nsammel_abstand 25\nkein_schuetzenziel 1\n")).unwrap();
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let (b1, l1) = g.takt(&welt, &karte, 1);
        assert!(b1.iter().any(|x| x.0 == 10 && x.2), "Vorbedingung: Rueckzug erzwungen {:?}", l1);
        assert!(g.erwartet_wege * 3.0 + 100.0 < 12500.0, "Vorbedingung: der Test bleibt unter einem Leben ({})", g.erwartet_wege);
        let erw = g.erwartet_wege;
        assert!(erw > 0.0, "der Weg aus der Reichweite kostet etwas");
        welt.einheiten[0].leben = 12500 - (erw * 0.5) as i32; // weniger als erwartet
        let (_, l2) = g.takt(&welt, &karte, 2);
        assert!(!l2.iter().any(|z| z.contains("UNERWARTETER")), "unter der Vorhersage kein Halt (erwartet {:.0}): {:?}", erw, l2);
        welt.einheiten[0].leben = 12500 - (erw * 3.0) as i32 - 100; // weit mehr als erwartet
        let (_, l3) = g.takt(&welt, &karte, 3);
        assert!(l3.iter().any(|z| z.contains("UNERWARTETER")), "weit darueber: Halt {:?}", l3);
    }

    /// Kern 123 (Lauf 121 Takt 3895-3900): ein Schuetze fehlt der Liste einen Takt - der Verteiler rechnet trotzdem mit ihm, die Truppe erbt ihn
    #[test]
    fn verteiler_kennt_die_schuetzen_der_gruppe_kern123() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 32, x: 100, y: 40, leben: 100, ..Default::default() }];
        welt.einheiten = vec![speer(10, 100, 70)];
        for (i, x) in (60..=140).step_by(8).enumerate() {
            welt.einheiten.push(bogen(50 + i as i32, x, 20));
        }
        let mut g = Gruppe::neu(werte(), 0, 24, 2, 5);
        let _ = g.takt(&welt, &karte, 1); // die Hauptgruppe sieht die Schuetzen
        let frei = g.frei();
        welt.einheiten.truncate(1); // naechster Takt: die Schuetzen fehlen der Liste (Flackern)
        let (neu, log, _, _) = g.verteilen(&welt, &karte, &frei, &HashSet::new(), 10, 2);
        assert!(neu.is_empty(), "mit dem Gedaechtnis ist Ziel 7 toedlich - keine Truppe {:?}", log);
        assert!(!log.iter().any(|l| l.contains("uneins")), "schon der Verteiler selbst rechnet mit den Schuetzen (nicht erst die Probe) {:?}", log);
        let t = g.truppe_aus(7, [10].into_iter().collect());
        assert!(!t.gesehen.is_empty() && t.truppe && t.nur.is_some(), "die Truppe erbt das Gedaechtnis");
        // nach weg_nach Takten sind sie vergessen - dann ist das Ziel frei
        let (neu2, _, _, _) = g.verteilen(&welt, &karte, &frei, &HashSet::new(), 10, 1 + werte().weg_nach + 1);
        assert_eq!(neu2.len(), 1, "vergessene Schuetzen zaehlen nicht mehr");
    }

    /// Kern 122 (Lauf 121 Takt 4110): ein Ochsengespann-Anbindeplatz (Art 4) brennt beim Fall - der Plan rechnet den Brand ein, und wer im
    /// Takt des Falls daneben Leben verliert, ist erwartet (kein Halt); ohne die Werte-Zeile beides nicht (Gegenprobe im selben Test)
    #[test]
    fn brand_beim_fall_ist_erwartet_kern122() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let basis = werte_text() + "brand 75\ngroesse 4 2\narbeit 4 300\nleben_max 4 100\nwert_gebaeude 4 10\n";
        for mit in [true, false] {
            let w = Werte::lesen(&(basis.clone() + if mit { "brennt_beim_fall 4\n" } else { "" })).unwrap();
            // Plan: der Brand beim Fall steht als zuend im Schritt
            let mut welt = Welt::neu();
            welt.einheiten = vec![speer(10, 100, 100)];
            welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 4, x: 101, y: 103, leben: 100, ..Default::default() }];
            let lage = Gruppe::lage_aus(&welt, &w, 2);
            let mut r = Rechner::neu(&karte, &w, &lage, 2);
            let p = r.schafft_ohne_verlust(&[(10, (100, 100), 12500.0)], Ziel::Gebaeude(7)).expect("ein Plan");
            assert_eq!(p.schritte[0].zuend > 0.0, mit, "Brand beim Fall im Plan: {:?}", p.schritte[0]);
            // Halt: das Gebaeude faellt brennend, das Mitglied daneben verliert 75
            let mut g = Gruppe::neu(w, 0, 24, 2, 5);
            let _ = g.takt(&welt, &karte, 1);
            welt.gebaeude[0].feuer = 1;
            welt.einheiten[0].leben = 12425;
            let (_, l) = g.takt(&welt, &karte, 2);
            assert_eq!(!l.iter().any(|z| z.contains("UNERWARTETER SCHADEN")), mit, "unerwartet nur ohne brennt_beim_fall: {:?}", l);
        }
    }

    /// Kern 121: ein Plan, der 92 % des Lebens kostet, traegt den Spielraum des Halts nicht; einer mit genug Rest schon
    #[test]
    fn spielraum_des_halts_im_plan_kern121() {
        let p = |schaden: f64| Plan {
            folge: vec![Ziel::Gebaeude(99)],
            schritte: vec![Schritt { ziel: Ziel::Gebaeude(99), zellen: vec![], takte: 1.0, schaden, zuend: 0.0, n_danach: 1 }],
            fall: Some(1.0),
            rest: 15000.0 - schaden,
            sammel: (0, 0),
            beute: 0.0,
        };
        assert!(!traegt_spielraum(&p(13797.0), 1, 15000.0, 15000.0, 0.25), "Lauf 120 Truppe 99: 13797 x 1,25 > 15000");
        assert!(traegt_spielraum(&p(5000.0), 1, 15000.0, 15000.0, 0.25));
        assert!(traegt_spielraum(&p(9000.0), 2, 30000.0, 15000.0, 0.25), "zwei Koepfe: 9000 x 1,25 = 11250 - beide leben noch");
        assert!(!traegt_spielraum(&p(13000.0), 2, 30000.0, 15000.0, 0.25), "zwei Koepfe: 13000 x 1,25 = 16250 kostet einen");
    }

    /// Kern 121 (Lauf 120 Takt 4358): wer im Brand startet, bekommt den Brand bis aus der Startzelle in den Plan
    #[test]
    fn brand_am_startort_zaehlt_kern121() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "brand 75
")).unwrap(); // gruppenplan.BRAND, gemessen L177
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100)];
        welt.gebaeude = vec![
            Gebaeude { nr: 5, besitzer: 1, typ: 32, x: 94, y: 100, leben: 100, feuer: 1, ..Default::default() }, // brennt: Brand x 91..100
            Gebaeude { nr: 7, besitzer: 1, typ: 32, x: 108, y: 100, leben: 100, ..Default::default() },
        ];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        assert!(lage.brand.contains(&(100, 100)), "Vorbedingung: der Startort liegt im Brand");
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let p = r.schafft_ohne_verlust(&[(10, (100, 100), 12500.0)], Ziel::Gebaeude(7)).expect("ein Plan");
        let halbe_zelle = w.brand * w.tempo * w.zelle as f64 / 2.0;
        assert!(halbe_zelle > 0.0);
        assert!(p.schritte[0].schaden >= halbe_zelle - 0.5, "Brand am Start im Plan: {} >= {}", p.schritte[0].schaden, halbe_zelle);
    }

    /// Kern 120 (Daniel 22.11.2026 16:50 "Deine räte" - der Kern verteidigt): ein feindlicher Speertraeger am eigenen Gebaeude ist ein Ziel; die
    /// Abwehr-Truppe rechnet seinen Gegenschlag und ist fertig, sobald er nicht mehr bedroht
    #[test]
    fn bedrohung_am_eigenen_gebaeude_wird_abgewehrt_kern120() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let text = werte_text() + "nahkampf 24 25\nbewaffnet 24\nverteidigen_r 8\nverteidigen_ziel_r 6\ndps_gegen 24 25\n";
        let w = Werte::lesen(&text).unwrap();
        let mut welt = Welt::neu();
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 2, typ: 32, x: 100, y: 100, leben: 100, ..Default::default() }];
        let feind = Einheit { nr: 30, besitzer: 1, typ: 24, x: 108, y: 101, leben: 1000, zustand: 1, ..Default::default() };
        welt.einheiten = vec![speer(10, 140, 101), feind];
        let mut g = Gruppe::neu(w.clone(), 0, 24, 2, 5);
        let _ = g.takt(&welt, &karte, 1);
        let frei = g.frei();
        let (neu, log, _, _) = g.verteilen(&welt, &karte, &frei, &HashSet::new(), 10, 2);
        assert_eq!(neu.iter().map(|x| x.0).collect::<Vec<_>>(), vec![-30], "Abwehr-Truppe auf Einheit 30 {:?}", log);
        let mut t = Gruppe::neu(w, 0, 24, 2, 5);
        t.truppe = true;
        t.jagd = 30;
        t.abwehr = true;
        t.nur = Some([10].into_iter().collect());
        let (_, l3) = t.takt(&welt, &karte, 3);
        assert!(!t.erledigt, "die Abwehr laeuft {:?}", l3);
        let p = t.plan.as_ref().expect("ein Plan");
        assert_eq!(p.folge, vec![Ziel::Einheit(30)]);
        assert!(p.schritte[0].schaden >= 999.0, "sein Gegenschlag zaehlt: 25 je Takt x 40 Takte {:?}", p.schritte);
        // er geht weg - keine Bedrohung mehr, die Truppe ist fertig
        welt.einheiten[1].x = 250;
        welt.einheiten[1].y = 250;
        let _ = t.takt(&welt, &karte, 4);
        assert!(t.erledigt, "keine Bedrohung mehr: fertig");
    }

    #[test]
    fn anmarsch_ist_bedrohung_kern164() {
        // Versuch 5 (24.11.2026): Rotkaeppchens Heer 52 Felder vor unserem Gebaeude, Laufziel 31 Felder davor - erst Kern 164 erkennt es
        let text = werte_text() + "nahkampf 24 25\nbewaffnet 24\nverteidigen_r 8\nverteidigen_ziel_r 6\nanmarsch_r 40\ndps_gegen 24 25\n";
        let w = Werte::lesen(&text).unwrap();
        let mut welt = Welt::neu();
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 2, typ: 32, x: 100, y: 100, leben: 100, ..Default::default() }];
        let kommt = Einheit { nr: 30, besitzer: 1, typ: 24, x: 150, y: 101, laufx: 125, laufy: 101, leben: 1000, zustand: 1, ..Default::default() };
        let geht = Einheit { nr: 31, besitzer: 1, typ: 24, x: 125, y: 110, laufx: 138, laufy: 110, leben: 1000, zustand: 1, ..Default::default() };
        welt.einheiten = vec![speer(10, 140, 101), kommt, geht];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        assert!(lage.bedrohung.contains_key(&30), "kommt: Laufziel 25 Felder vor dem Gebaeude, er 50 - Bedrohung");
        assert!(!lage.bedrohung.contains_key(&31), "geht weg: Laufziel weiter weg als er - keine Bedrohung");
        let ohne = Werte::lesen(&text.replace("anmarsch_r 40\n", "")).unwrap();
        assert!(!Gruppe::lage_aus(&welt, &ohne, 2).bedrohung.contains_key(&30), "Gegenprobe: ohne anmarsch_r (Kern 120) unsichtbar");
    }

    /// Kern 119: ein untaetiger Fernkaempfer bekommt seinen Befehl nach nachsehen Takten neu - einer, der zielt, nicht
    #[test]
    fn untaetiger_fernkaempfer_bekommt_den_befehl_neu_kern119() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "fern 40\neigen 99\ngold 99 10\n")).unwrap();
        let mut welt = Welt::neu();
        let ich = Einheit { nr: 10, besitzer: 2, typ: 99, x: 100, y: 100, leben: 2500, zustand: 1, ..Default::default() };
        let ziel = Einheit { nr: 20, besitzer: 1, typ: 22, x: 120, y: 100, leben: 2500, zustand: 1, ..Default::default() };
        welt.einheiten = vec![ich, ziel];
        let mut g = Gruppe::neu(w, 0, 99, 2, 5);
        let (b1, l1) = g.takt(&welt, &karte, 1);
        assert!(b1.iter().any(|x| x.0 == 10), "erster Befehl {:?}", l1);
        let (b2, _) = g.takt(&welt, &karte, 5);
        assert!(b2.is_empty(), "vor nachsehen Takten nichts neu");
        let (b3, _) = g.takt(&welt, &karte, 21);
        assert!(b3.iter().any(|x| x.0 == 10 && x.1.last() == Some(&Auftrag { art: ANGRIFF_EINHEIT, a: 20, b: 0 })), "untaetig: neu gegeben");
        welt.einheiten[0].zieleinheit = 20; // zielt jetzt auf das Ziel
        let (b4, _) = g.takt(&welt, &karte, 45);
        assert!(b4.is_empty(), "wer zielt, bekommt nichts neu");
    }

/// Kern 166 (Daniel 24.11.2026 22:30 "der verteiler darf immer truppen ausrechnen mit verlusten ... welche einheiten kann ich ausbilden
    /// mit minimalen verlusten ... nummer 1 prio immer noch der lord"): ein Ziel unter einem Bogenschuetzen faellt nur mit Toten - frueher
    /// keine Truppe (Versuch 5: 0 Abwehr-Truppen gegen 168 Angreifer), jetzt die Truppe mit dem geringsten Verlust. Bedroht ein Feind unseren
    /// Lord, gehen alle Freien, auch wenn kein Plan ihn fallen sieht
    #[test]
    fn verluste_erlaubt_lord_zuerst_kern166() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..5).map(|i| speer(10 + i, 100 + i, 100)).collect();
        welt.einheiten.push(bogen(50, 166, 106));
        welt.gebaeude = vec![Gebaeude { nr: 24, besitzer: 1, typ: 32, x: 160, y: 100, leben: 200, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 0, 24, 2, 5);
        let _ = g.takt(&welt, &karte, 1);
        let frei = g.frei();
        // Gegenprobe: nach der alten Regel (ohne einen Toten) schafft es keine Zahl
        let lage = Gruppe::lage_aus(&welt, &werte(), 2);
        for n in 1..=frei.len() {
            let w = werte();
            let mut r = Rechner::neu(&karte, &w, &lage, 2);
            assert!(r.schafft_ohne_verlust(&frei[..n], Ziel::Gebaeude(24)).is_none(), "Vorbedingung: ohne Verlust geht es mit {} nicht", n);
        }
        let (neu, log, _, _) = g.verteilen(&welt, &karte, &frei, &HashSet::new(), 10, 2);
        assert_eq!(neu.len(), 1, "mit Verlust: eine Truppe {:?}", log);
        // Kern 169: wenigste Tote (1), bei gleich vielen die kleinste - 4 (5 verlieren weniger Leben, aber ebenso einen Mann)
        assert_eq!(neu[0].1.len(), 4, "wenigste Tote, dann kleinste {:?}", log);
        assert!(log.iter().any(|z| z.contains("Verlust")), "{:?}", log);

        // Lord-Schutz: ein uebermaechtiger Nahkaempfer steht an unserem Gebaeude, 6 Felder neben unserem Lord - kein Plan sieht ihn fallen
        let text = werte_text() + "lord 55\nnahkampf 24 25\nbewaffnet 24\nverteidigen_r 8\nverteidigen_ziel_r 6\n";
        let w = Werte::lesen(&text).unwrap();
        let bau = |lord_x: i32| {
            let mut welt = Welt::neu();
            welt.einheiten = (0..5).map(|i| speer(10 + i, 100 + i, 100)).collect();
            welt.einheiten.push(Einheit { nr: 40, besitzer: 1, typ: 24, x: 104, y: 140, leben: 50_000_000, zustand: 1, ..Default::default() });
            welt.einheiten.push(Einheit { nr: 3, besitzer: 2, typ: 55, x: lord_x, y: 140, leben: 20000, zustand: 1, ..Default::default() });
            welt.gebaeude = vec![Gebaeude { nr: 8, besitzer: 2, typ: 32, x: 100, y: 144, leben: 200, ..Default::default() }];
            welt
        };
        let welt = bau(110);
        let mut g = Gruppe::neu(w.clone(), 0, 24, 2, 5);
        let _ = g.takt(&welt, &karte, 1);
        let frei = g.frei();
        assert!(Gruppe::lage_aus(&welt, &w, 2).bedrohung.contains_key(&40), "Vorbedingung: Feind 40 ist Bedrohung");
        let (neu, log, _, _) = g.verteilen(&welt, &karte, &frei, &HashSet::new(), 10, 2);
        assert!(log.iter().any(|z| z.contains("LORD BEDROHT")), "{:?}", log);
        assert!(neu.iter().any(|x| x.0 == -40 && x.1.len() == frei.len()), "alle Freien gegen Feind 40 {:?}", log);
        // Gegenprobe: der Lord steht 60 Felder weg - dann keine Truppe in den sicheren Tod
        let welt = bau(170);
        let mut g = Gruppe::neu(w.clone(), 0, 24, 2, 5);
        let _ = g.takt(&welt, &karte, 1);
        let frei = g.frei();
        let (neu, log, _, _) = g.verteilen(&welt, &karte, &frei, &HashSet::new(), 10, 2);
        assert!(!neu.iter().any(|x| x.0 == -40), "Lord weit weg: keine Truppe gegen den Uebermaechtigen {:?}", log);
    }

    /// Kern 95: der Arbeiter des Zielgebaeudes verteidigt es (auch ausser Reichweite), und der Standplatz meidet Nahkaempfer
    #[test]
    fn arbeiter_verteidigt_sein_gebaeude_kern95() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let w = Werte::lesen(&(werte_text() + "nahkampf 3 20 3
nah_reichweite 25
")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 150)];
        welt.gebaeude = vec![Gebaeude { nr: 66, besitzer: 1, typ: 32, x: 150, y: 150, leben: 200, ..Default::default() }];
        let m: Vec<_> = welt.einheiten.iter().map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        let plane = |welt: &Welt| {
            let lage = Gruppe::lage_aus(welt, &w, 2);
            let mut r = Rechner::neu(&karte, &w, &lage, 2);
            r.planen(&m, 66).into_iter().next().unwrap()
        };
        let ohne = plane(&welt);
        // ein Holzfaeller arbeitet an der Huette 66 - er steht 12 Felder weg (ausser seiner Reichweite 3), verteidigt sie aber
        let mut welt2 = Welt::neu();
        welt2.einheiten = welt.einheiten.clone();
        welt2.gebaeude = welt.gebaeude.clone();
        welt2.einheiten.push(Einheit { nr: 223, besitzer: 1, typ: 3, x: 162, y: 150, leben: 10000, zustand: 1, arbeitsplatz: 66, ..Default::default() });
        let mit = plane(&welt2);
        assert!(mit.schritte[0].schaden > ohne.schritte[0].schaden + 1000.0, "Verteidiger zaehlt: {} gegen {}", mit.text(), ohne.text());
        // derselbe Holzfaeller, aber Arbeitsplatz woanders: ausser Reichweite zaehlt er nicht
        welt2.einheiten.last_mut().unwrap().arbeitsplatz = 99;
        let fremd = plane(&welt2);
        assert!((fremd.schritte[0].schaden - ohne.schritte[0].schaden).abs() < 1.0, "fremder Arbeiter weit weg: kein Schaden {}", fremd.text());
    }

    /// Kern 96: eine Truppe gibt auf, sobald ihr Plan Tote vorhersagt (gebildet wurde sie ohne Verlust)
    #[test]
    fn truppe_gibt_auf_wenn_der_plan_tote_sagt_kern96() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 190, 196), speer(11, 191, 196)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut t = Gruppe::neu(werte(), 7, 24, 2, 5);
        t.truppe = true;
        t.nur = Some([10, 11].into_iter().collect());
        t.takt(&welt, &karte, 1);
        assert!(!t.erledigt, "ohne Gefahr: weiter");
        for i in 0..12 {
            welt.einheiten.push(bogen(50 + i, 210 + i, 214)); // Schuetzen tauchen auf
        }
        let (_b, l) = t.takt(&welt, &karte, 2);
        assert!(t.erledigt && l.iter().any(|z| z.contains("Truppe gibt auf")), "{:?}", l);
    }

    /// Kern 146 (Messlauf 136, Daniel 22.11.2026 22:21 "Ja, Schleife zuerst"): Truppe 54 stand auf ihrem Sammelpunkt (222, 354), Bogenschuetze
    /// 189 rueckte ein Feld nach - der Punkt lag in Gefahr, der Plan lieferte denselben Punkt wieder, 12 Plaene in 12 Takten. 41 weitere
    /// Male wanderte der Punkt 1 bis 5 Felder (je ein erzwungener Plan), weil er genau auf der Grenze lag.
    /// (1) Der Plan legt den Sammelpunkt sammel_r Felder hinter die Grenze. (2) Liegt der Punkt in Gefahr, verlegt ihn die Gruppe selbst -
    /// ohne neuen Plan, ein Laufbefehl. (3) Rueckt der Schuetze Feld fuer Feld nach, bleibt der Punkt, bis der Rand aufgebraucht ist
    #[test]
    fn sammelpunkt_in_gefahr_verlegt_ohne_neuen_plan_messlauf136_kern146() {
        let w = Werte::lesen(&(werte_text().replace("zelle 4", "zelle 1") + "korridor 4 1\nsammel_abstand 25\ngefahr 22 80\n")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        // der Schuetze steht 70 Felder hinter dem Ziel: es liegt ausser seiner Schussweite (45), aber in seiner Gefahrenweite (80) - wie
        // im Messlauf (Plan der Truppe 54: Schaden 0, der Sammelpunkt an der Grenze der Gefahrenweite)
        welt.einheiten = vec![speer(10, 100, 100), bogen(60, 230, 170)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 230, y: 100, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        g.vorgaenger_frei = false; // sie wartet am Sammelpunkt auf die anderen Gruppen, wie Truppe 54
        let (_b, l1) = g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap_or_else(|| panic!("Sammelpunkt: {:?}", l1));
        let rand = g.werte.sammel_r as f64;
        let gefahr = |welt: &Welt, g: &Gruppe, p: (i32, i32), rand: f64| {
            let lage = Gruppe::lage_aus(welt, &g.werte, 2);
            Rechner::neu(&karte, &g.werte, &lage, 2).sammel_gefahr_rand(&[], p, rand)
        };
        let weit = |welt: &Welt, p: (i32, i32)| (((welt.einheiten[1].x - p.0).pow(2) + (welt.einheiten[1].y - p.1).pow(2)) as f64).sqrt();
        // (1) hinter der Grenze (80 + 6 Felder vom Schuetzen), aber nicht weiter als noetig (der Weg geht je Schritt hoechstens 1,5 Felder naeher)
        assert!(!gefahr(&welt, &g, s, rand), "Sammelpunkt {:?} liegt nicht {} Felder hinter der Grenze: {:?}", s, rand, l1);
        assert!(weit(&welt, s) < 80.0 + rand + 1.5, "Sammelpunkt {:?} liegt {:.1} Felder vom Schuetzen: {:?}", s, weit(&welt, s), l1);
        // die Einheit ist angekommen und steht auf dem Punkt
        (welt.einheiten[0].x, welt.einheiten[0].y) = s;
        g.takt(&welt, &karte, 2);
        // (2) der Schuetze rueckt 8 Felder auf den Punkt zu (nicht mehr als neu_ab_feldern: kein "Feind gezogen") - der Punkt liegt in Gefahr
        let (dx, dy) = (s.0 - welt.einheiten[1].x, s.1 - welt.einheiten[1].y);
        let m = dx.abs().max(dy.abs());
        welt.einheiten[1].x += dx * 8 / m;
        welt.einheiten[1].y += dy * 8 / m;
        assert!(8 <= g.werte.neu_ab_feldern && gefahr(&welt, &g, s, 0.0), "Vorbedingung: {:?} liegt in Gefahr, {:.1} Felder", s, weit(&welt, s));
        let (mut log, mut bef) = (Vec::new(), Vec::new());
        for t in 3..15 {
            let (b, l) = g.takt(&welt, &karte, t);
            log.extend(l);
            bef.extend(b);
        }
        assert_eq!(log.iter().filter(|z| z.contains("neu planen")).count(), 0, "kein neuer Plan wegen des Sammelpunkts: {:?}", log);
        assert_eq!(log.iter().filter(|z| z.contains("liegt jetzt in Gefahr")).count(), 1, "{:?}", log);
        let n = g.sammel_fest.unwrap();
        assert!(n != s && !gefahr(&welt, &g, n, rand), "neuer Punkt {:?} liegt {} Felder hinter der Grenze: {:?}", n, rand, log);
        let an_10: Vec<_> = bef.iter().filter(|x| x.0 == 10).collect();
        assert_eq!(an_10.len(), 1, "ein Befehl, nicht jeden Takt: {:?}", bef);
        assert_eq!(an_10[0].1.last(), Some(&Auftrag { art: LAUF, a: n.0, b: n.1 }));
        // (3) die Einheit steht am neuen Punkt; der Schuetze rueckt sammel_r - 1 Felder gerade nach, eines nach dem anderen
        (welt.einheiten[0].x, welt.einheiten[0].y) = n;
        let (dx, dy) = (n.0 - welt.einheiten[1].x, n.1 - welt.einheiten[1].y);
        let mut log3 = Vec::new();
        let mut t = 15;
        for _ in 0..g.werte.sammel_r - 1 {
            if dx.abs() >= dy.abs() {
                welt.einheiten[1].x += dx.signum();
            } else {
                welt.einheiten[1].y += dy.signum();
            }
            for _ in 0..3 {
                log3.extend(g.takt(&welt, &karte, t).1);
                t += 1;
            }
        }
        assert_eq!(g.sammel_fest, Some(n), "der Punkt bleibt: {:?}", log3);
        assert!(!log3.iter().any(|z| z.contains("liegt jetzt in Gefahr")), "{:?}", log3);
        assert!(log3.iter().filter(|z| z.contains("neu planen")).all(|z| z.contains("Feind gezogen")), "nur der Plan, den die Bewegung des Schuetzen ausloest: {:?}", log3);
    }

    /// Kern 146: gibt es in der Suchweite keinen sicheren Punkt, bleibt die Gruppe - einmal gemeldet, kein neuer Plan, kein Befehl je Takt
    #[test]
    fn sammelpunkt_in_gefahr_ohne_sicheren_punkt_meldet_einmal_kern146() {
        let w = Werte::lesen(&(werte_text() + "sammel_abstand 25\n")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 150, 200)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 250, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        g.vorgaenger_frei = false;
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.expect("Sammelpunkt");
        // Feinde ohne Schuss im Raster von 16 Feldern: jedes Feld in der Suchweite liegt naeher als sammel_abstand an einem von ihnen
        let weite = such_weite(g.werte.sammel_abstand);
        let mut nr = 500;
        for dx in (-(weite + 32)..=weite + 32).step_by(16) {
            for dy in (-(weite + 32)..=weite + 32).step_by(16) {
                welt.einheiten.push(Einheit { nr, besitzer: 1, typ: 7, x: s.0 + dx, y: s.1 + dy, leben: 1000, zustand: 1, ..Default::default() });
                nr += 1;
            }
        }
        let (mut log, mut bef) = (Vec::new(), Vec::new());
        for t in 2..13 {
            let (b, l) = g.takt(&welt, &karte, t);
            log.extend(l);
            bef.extend(b);
        }
        assert_eq!(log.iter().filter(|z| z.contains("kein sicherer Punkt")).count(), 1, "einmal gemeldet: {:?}", log);
        assert_eq!(log.iter().filter(|z| z.contains("neu planen")).count(), 0, "{:?}", log);
        assert_eq!(g.sammel_fest, Some(s));
        assert!(bef.is_empty(), "kein neuer Befehl: {:?}", bef);
    }

    /// Kern 146: der neue Sammelpunkt muss erreichbar sein - ein sicheres Feld hinter einer Mauer zaehlt nicht
    #[test]
    fn sicherer_punkt_nur_auf_erreichbaren_feldern_kern146() {
        struct Geteilt; // eine Mauer bei x = 145 trennt zwei Gebiete
        impl Karte for Geteilt {
            fn link(&self, x: i32, y: i32) -> u8 {
                if (0..400).contains(&x) && (0..400).contains(&y) { 0xFF } else { 0 }
            }
            fn geb(&self, _x: i32, _y: i32) -> i32 {
                0
            }
            fn erreichbar(&self, _s: i32, a: (i32, i32), b: (i32, i32)) -> bool {
                (a.0 < 145) == (b.0 < 145)
            }
        }
        let w = Werte::lesen(&(werte_text() + "gefahr 22 44\n")).unwrap();
        let mut welt = Welt::neu();
        welt.einheiten = vec![bogen(60, 193, 100)];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let mut r = Rechner::neu(&Geteilt, &w, &lage, 2);
        let p = (150, 100);
        let ohne = r.sicherer_punkt_wo(p, 50, 6.0, None).unwrap();
        assert!(ohne.0 < 145, "ohne die Pruefung liegt der naechste Punkt hinter der Mauer: {:?}", ohne);
        let mit = r.sicherer_punkt_wo(p, 50, 6.0, Some(p)).unwrap();
        assert!(mit.0 >= 145 && !r.sammel_gefahr_rand(&[], mit, 6.0), "erreichbar und 6 Felder hinter der Grenze: {:?}", mit);
    }

    /// Kern 146: wer am Sammelpunkt steht, aber in Gefahr, bekommt im selben Takt den Lauf auf den Punkt (einmal, nicht jeden Takt) - und
    /// zaehlt weiter als angekommen: die Gruppe bleibt bereit und geht los. Zaehlte er nicht, ginge eine grosse Gruppe, deren Rand in die
    /// Gefahr reicht, nie los (der Punkt ist voll, er kommt nicht naeher heran)
    #[test]
    fn wer_am_sammelpunkt_in_gefahr_steht_laeuft_auf_den_punkt_kern146() {
        let w = Werte::lesen(&(werte_text().replace("zelle 4", "zelle 1") + "korridor 4 1\nsammel_abstand 25\ngefahr 22 80\n")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101), bogen(60, 230, 170)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 230, y: 100, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        g.vorgaenger_frei = false;
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.expect("Sammelpunkt");
        let r_s = g.werte.sammel_r;
        // beide sind angekommen
        for e in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2) {
            (e.x, e.y) = s;
        }
        g.takt(&welt, &karte, 2);
        assert!(g.bereit, "Vorbedingung: beide am Punkt, die Gruppe ist bereit");
        // Einheit 10 steht jetzt auf einem Feld im Umkreis sammel_r des Punktes, das in der Gefahrenweite des Schuetzen liegt
        let ort = {
            let lage = Gruppe::lage_aus(&welt, &g.werte, 2);
            let r = Rechner::neu(&karte, &g.werte, &lage, 2);
            assert!(!r.sammel_gefahr(&[], s), "Vorbedingung: der Punkt selbst ist sicher");
            (-r_s..=r_s)
                .flat_map(|dx| (-r_s..=r_s).map(move |dy| (s.0 + dx, s.1 + dy)))
                .find(|p| r.sammel_gefahr(&[], *p))
                .unwrap_or_else(|| panic!("Vorbedingung: im Umkreis {} um {:?} liegt ein Feld in Gefahr", r_s, s))
        };
        (welt.einheiten[0].x, welt.einheiten[0].y) = ort;
        let (b, l) = g.takt(&welt, &karte, 3);
        let an_10 = b.iter().find(|x| x.0 == 10).unwrap_or_else(|| panic!("{:?} liegt in Gefahr neben dem Sammelpunkt {:?} - kein Befehl: {:?}", ort, s, l));
        assert_eq!(an_10.1.last(), Some(&Auftrag { art: LAUF, a: s.0, b: s.1 }));
        assert!(g.bereit, "sie zaehlt weiter als angekommen - die Gruppe bleibt bereit: {:?}", l);
        let (b, _) = g.takt(&welt, &karte, 4);
        assert!(b.is_empty(), "derselbe Befehl nicht jeden Takt: {:?}", b);
        g.vorgaenger_frei = true;
        g.takt(&welt, &karte, 5);
        assert_eq!(g.phase, Phase::Angriff, "die Gruppe geht los, auch wenn einer am Rand in der Gefahr steht");
    }

    /// Kern 146: der Rand hinter der Grenze ist sammel_r, bei einer grossen Gruppe ihr Platzbedarf (dicht_r) - im Plan und beim Verlegen
    #[test]
    fn sammelpunkt_rand_waechst_mit_der_gruppe_kern146() {
        let w = Werte::lesen(&(werte_text().replace("zelle 4", "zelle 1") + "korridor 4 1\nsammel_abstand 25\ngefahr 22 80\ndichte 1.4\n")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..200).map(|i| speer(300 + i, 90 + i % 20, 95 + i / 20)).collect();
        welt.einheiten.push(bogen(60, 230, 170));
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 230, y: 100, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        g.vorgaenger_frei = false;
        let (_b, l1) = g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap_or_else(|| panic!("Sammelpunkt: {:?}", l1));
        let rand = Rechner::<Test>::dicht_r(&g.werte, 200);
        assert!(rand > g.werte.sammel_r, "Vorbedingung: 200 Koepfe brauchen {} Felder Umkreis, mehr als sammel_r {}", rand, g.werte.sammel_r);
        let gefahr = |welt: &Welt, g: &Gruppe, p: (i32, i32), rand: f64| {
            let lage = Gruppe::lage_aus(welt, &g.werte, 2);
            Rechner::neu(&karte, &g.werte, &lage, 2).sammel_gefahr_rand(&[], p, rand)
        };
        assert!(!gefahr(&welt, &g, s, rand as f64), "Plan: Sammelpunkt {:?} liegt nicht {} Felder hinter der Grenze: {:?}", s, rand, l1);
        // alle stehen am Punkt; ein Feind ohne Schuss taucht 20 Felder daneben auf (naeher als sammel_abstand 25) - die Gruppe verlegt
        for e in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2) {
            (e.x, e.y) = s;
        }
        g.takt(&welt, &karte, 2);
        welt.einheiten.push(Einheit { nr: 70, besitzer: 1, typ: 7, x: s.0 - 20, y: s.1, leben: 1000, zustand: 1, ..Default::default() });
        let (_b, l3) = g.takt(&welt, &karte, 3);
        let n = g.sammel_fest.unwrap();
        assert!(n != s && l3.iter().any(|z| z.contains("liegt jetzt in Gefahr - neu")), "{:?}", l3);
        assert!(!gefahr(&welt, &g, n, rand as f64), "Verlegen: der neue Punkt {:?} liegt nicht {} Felder hinter der Grenze: {:?}", n, rand, l3);
    }

    /// Kern 146: steht die Gruppe schon im Randstreifen (naeher als sammel_r an der Grenze, aber nicht in Gefahr) und hat der Weg kein Feld
    /// mit vollem Rand, bleibt der Sammelpunkt ihr Standort - der Plan legt ihn nicht nach vorn auf die letzte sichere Zelle an der Grenze
    #[test]
    fn im_randstreifen_bleibt_die_gruppe_stehen_kern146() {
        let w = || Werte::lesen(&(werte_text().replace("zelle 4", "zelle 1") + "korridor 4 1\nsammel_abstand 25\ngefahr 22 80\n")).unwrap();
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), bogen(60, 230, 170)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 230, y: 100, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w(), 7, 24, 2, 5);
        g.vorgaenger_frei = false;
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.expect("Sammelpunkt");
        // drei Zellen weiter auf demselben Weg: im Randstreifen, noch nicht in Gefahr
        let zellen = g.plan.as_ref().unwrap().schritte[0].zellen.clone();
        let i = zellen.iter().position(|c| *c == s).expect("der Sammelpunkt ist eine Zelle des Weges (Raster 1)");
        let ort = zellen[i + 3];
        {
            let lage = Gruppe::lage_aus(&welt, &g.werte, 2);
            let r = Rechner::neu(&karte, &g.werte, &lage, 2);
            assert!(!r.sammel_gefahr(&[], ort) && r.sammel_gefahr_rand(&[], ort, g.werte.sammel_r as f64), "Vorbedingung: {:?} liegt im Randstreifen", ort);
        }
        (welt.einheiten[0].x, welt.einheiten[0].y) = ort;
        let mut g2 = Gruppe::neu(w(), 7, 24, 2, 5);
        g2.vorgaenger_frei = false;
        let (b, l) = g2.takt(&welt, &karte, 1);
        assert_eq!(g2.sammel_fest, Some(ort), "sie bleibt, wo sie steht: {:?}", l);
        assert!(b.is_empty(), "kein Lauf nach vorn an die Grenze: {:?}", b);
    }

    /// Kern 147 (Messlauf 136 Takt 2134, Messlauf 137 Takt 2203: Assassine 201 stieg einen Hang hinauf, das naechste Feld haette 56 Takte
    /// gebraucht - der Waechter hielt nach 50 Takten ohne Feldwechsel): wer seinen Ort in Achtelfeldern aendert, haengt nicht fest.
    /// Hier bleibt die Einheit 120 Takte auf demselben Feld, ihr Feinort rueckt alle 7 Takte ein Achtelfeld - kein Halt. Steht auch der
    /// Feinort, haelt der Waechter weiter an (kein_fortschritt_haelt_an_lauf133_kern140)
    #[test]
    fn hang_ist_kein_stillstand_feinort_zaehlt_messlauf137_kern147() {
        let mut w = Werte::lesen(&(werte_text() + "halt 1\n")).unwrap();
        w.nachsehen = 20;
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100)];
        welt.einheiten[0].feinx = 804;
        welt.einheiten[0].feiny = 804;
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 130, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let mut kette: Vec<Auftrag> = Vec::new();
        for t in 1..121 {
            let (b, _) = g.takt(&welt, &karte, t);
            if let Some((_, k, _)) = b.iter().find(|x| x.0 == 10) {
                kette = k.clone();
            }
            let e = &mut welt.einheiten[0];
            if let Some(a) = kette.first().filter(|a| a.art == LAUF) {
                e.laufx = a.a as _;
                e.laufy = a.b as _;
                e.zustand = 101;
                if t % 7 == 0 {
                    e.feinx += 1; // ein Bewegungsschritt alle 7 Takte (Zuschlag 5 am steilen Hang), das Feld bleibt (100, 100)
                }
            }
            assert!(g.halt_grund.is_none(), "Takt {} Feinort ({}, {}): {:?}", t, e.feinx, e.feiny, g.halt_grund);
        }
        assert_eq!((welt.einheiten[0].x, welt.einheiten[0].y), (100, 100), "Vorbedingung: das Feld hat sich nie geaendert");
    }

    /// Kern 147: die Regel des Spiels fuers Tempo am Hang in Takten und Schaden eines Weges. Assassine 201 im Messlauf 137 brauchte auf den
    /// Feldern der Hoehe 8, 9, 14, 21, 23, 27 je 16, 16, 40, 48, 40, 48 Takte (data/research/hangtempo_20261122/hang_modell_pruefung.txt).
    /// Derselbe Hang hier: mit der Werte-Zeile "hang 1" rechnet der Weg genau diese Takte, ohne sie 16 je Feld; das Feuer auf einem Hangfeld
    /// zaehlt so lange, wie die Einheit dort steht
    #[test]
    fn laufzeit_am_hang_nach_der_spielregel_messlauf137_kern147() {
        struct Hang {
            h: HashMap<(i32, i32), i32>,
        }
        impl Karte for Hang {
            fn link(&self, x: i32, y: i32) -> u8 {
                // ein Gang von einem Feld Breite (y = 100): der Weg muss ueber den Hang
                if y == 100 && (90..=120).contains(&x) { 0xFF } else { 0 }
            }
            fn geb(&self, _x: i32, _y: i32) -> i32 {
                0
            }
            fn erreichbar(&self, _s: i32, _a: (i32, i32), _b: (i32, i32)) -> bool {
                true
            }
            fn hoehe(&self, x: i32, y: i32) -> i32 {
                *self.h.get(&(x, y)).unwrap_or(&8)
            }
            fn logik(&self, x: i32, _y: i32) -> u32 {
                if (110..=112).contains(&x) { HANG_AUS } else { 0 }
            }
        }
        // Stufen der Regel
        assert_eq!([1, 3, 5, 9, 12, 16, 17].map(|r| hang_stufe(r).0), [0, 1, 3, 4, 5, 5, 0], "Zuschlag je Rueckstand; ab 17 springt die Hoehe");
        assert_eq!([-3, -9, -20].map(|r| hang_stufe(r).0), [0, 0, 0], "bergab kein Zuschlag");
        // Felder (100..=106, 100) mit den Hoehen aus Messlauf 137; Start (100, 100) eben, Ziel dahinter
        let hoehen = [8, 9, 14, 21, 23, 27, 39];
        let karte = Hang { h: hoehen.iter().enumerate().map(|(i, h)| ((100 + i as i32, 100), *h)).collect() };
        let text = werte_text().replace("zelle 4", "zelle 1").replace("tempo 12", "tempo 16");
        let lage = |w: &Werte| {
            let mut welt = Welt::neu();
            welt.einheiten = vec![Einheit { nr: 10, besitzer: 2, typ: 73, x: 100, y: 100, leben: 12500, zustand: 1, ..Default::default() }];
            Gruppe::lage_aus(&welt, w, 2)
        };
        let weg = |w: &Werte| {
            let l = lage(w);
            let mut r = Rechner::neu(&karte, w, &l, 2);
            r.zeitwert = 12500.0 / w.horizont; // wie vorbereiten: Leben der Gruppe / Horizont
            r.box_ = (90, 95, 120, 105);
            r.weg_zu(&[], (100, 100), &[(107, 100)], 0.0).expect("Weg ueber den Hang")
        };
        let mit = Werte::lesen(&(text.clone() + "hang 1\n")).unwrap();
        let ohne = Werte::lesen(&text).unwrap();
        let (zellen, takte, _) = weg(&mit);
        assert_eq!(zellen.len(), 8, "Start, sechs Hangfelder, Ziel: {:?}", zellen);
        // auf dem Start 16, dann auf den Hoehen 9, 14, 21, 23, 27, 39: 16, 40, 48, 40, 48, 56 (das letzte Feld vor dem Ziel zaehlt mit)
        assert_eq!(takte, 16.0 + 16.0 + 40.0 + 48.0 + 40.0 + 48.0 + 56.0, "Takte nach der Spielregel");
        assert_eq!(weg(&ohne).1, 7.0 * 16.0, "ohne die Werte-Zeile hang: eben gerechnet");
        // die Folge je Feld
        let l = lage(&mit);
        let r = Rechner::neu(&karte, &mit, &l, 2);
        assert_eq!(r.hang_folge(&zellen), vec![0.0, 0.0, 24.0, 32.0, 24.0, 32.0, 40.0, 0.0], "Zusatztakte je Feld (8 x Zuschlag)");
        // leichtes Bergab (1 bis 3 Stufen unter der Hoehe der Einheit): das Spiel fasst das Tempo nicht an, der Zuschlag von vorher gilt
        // weiter. Hoehen 8, 16, 16, 14, 14: Rueckstand 8 (Zuschlag 4, Einheit auf 12), 4 (3, auf 15), -1 (bleibt 3, auf 14), 0 (kein Zuschlag)
        let karte2 = Hang { h: [8, 16, 16, 14, 14].iter().enumerate().map(|(i, h)| ((100 + i as i32, 100), *h)).collect() };
        let r2 = Rechner::neu(&karte2, &mit, &l, 2);
        let weg2: Vec<(i32, i32)> = (100..=104).map(|x| (x, 100)).collect();
        assert_eq!(r2.hang_folge(&weg2), vec![0.0, 32.0, 24.0, 24.0, 0.0], "bergab 1 bis 3: das alte Tempo gilt weiter");
        // ein Feld mit dem Merker HANG_AUS (hier x = 110 bis 112): Grundtempo, die Hoehe der Einheit bleibt
        let karte3 = Hang { h: [(109, 8), (110, 20), (111, 20), (112, 20)].iter().map(|(x, h)| ((*x, 100), *h)).collect() };
        let r3 = Rechner::neu(&karte3, &mit, &l, 2);
        let weg3: Vec<(i32, i32)> = (109..=112).map(|x| (x, 100)).collect();
        assert_eq!(r3.hang_folge(&weg3), vec![0.0, 0.0, 0.0, 0.0], "Merker 0x800000: kein Zuschlag");
    }

    /// Kern 147: die Wegsuche rechnet den Hang mit. Zwei Wege zum selben Ziel: gerade ueber den Hang aus Messlauf 137 (7 Schritte, 264
    /// Takte) oder eben aussen herum (9 Schritte, 144 Takte). Mit "hang 1" nimmt sie den ebenen Umweg, ohne den geraden Weg
    #[test]
    fn wegsuche_nimmt_den_ebenen_umweg_statt_des_hangs_kern147() {
        struct Zwei {
            h: HashMap<(i32, i32), i32>,
        }
        impl Karte for Zwei {
            fn link(&self, x: i32, y: i32) -> u8 {
                let reihe = (y == 100 || y == 102) && (100..=107).contains(&x);
                let quer = y == 101 && (x == 100 || x == 107);
                if reihe || quer { 0xFF } else { 0 }
            }
            fn geb(&self, _x: i32, _y: i32) -> i32 {
                0
            }
            fn erreichbar(&self, _s: i32, _a: (i32, i32), _b: (i32, i32)) -> bool {
                true
            }
            fn hoehe(&self, x: i32, y: i32) -> i32 {
                *self.h.get(&(x, y)).unwrap_or(&8)
            }
        }
        let hoehen = [9, 14, 21, 23, 27, 39];
        let karte = Zwei { h: hoehen.iter().enumerate().map(|(i, h)| ((101 + i as i32, 100), *h)).collect() };
        let text = werte_text().replace("zelle 4", "zelle 1").replace("tempo 12", "tempo 16");
        let weg = |w: &Werte| {
            let mut welt = Welt::neu();
            welt.einheiten = vec![Einheit { nr: 10, besitzer: 2, typ: 73, x: 100, y: 100, leben: 12500, zustand: 1, ..Default::default() }];
            let l = Gruppe::lage_aus(&welt, w, 2);
            let mut r = Rechner::neu(&karte, w, &l, 2);
            r.zeitwert = 12500.0 / w.horizont; // wie vorbereiten: Leben der Gruppe / Horizont - Zeit kostet
            r.box_ = (95, 95, 112, 107);
            assert!(r.zeitwert > 0.0, "Vorbedingung: Zeit kostet");
            r.weg_zu(&[], (100, 100), &[(107, 100)], 0.0).expect("Weg")
        };
        let (z_mit, t_mit, _) = weg(&Werte::lesen(&(text.clone() + "hang 1\n")).unwrap());
        assert!(z_mit.contains(&(103, 102)) && t_mit == 9.0 * 16.0, "mit hang: der ebene Umweg, 144 Takte - {:?} {}", z_mit, t_mit);
        let (z_ohne, t_ohne, _) = weg(&Werte::lesen(&text).unwrap());
        assert!(z_ohne.contains(&(103, 100)) && t_ohne == 7.0 * 16.0, "ohne hang: gerade, 112 Takte - {:?} {}", z_ohne, t_ohne);
    }

    /// Kern 147: auch die Welle im Angriff. Sie bleibt 105 Takte auf demselben Feld, ihr Feinort rueckt alle 14 Takte ein Achtelfeld
    /// aufs Ziel zu (steiler Hang) - kein "kommt seit ... nicht naeher", keine Sperre. Ohne Bewegung des Feinorts sperrt sie weiter
    /// (welle_kommt_nicht_weiter_sperrt_und_plant_neu_kern75)
    #[test]
    fn welle_am_hang_haengt_nicht_fest_feinort_zaehlt_kern147() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100), speer(11, 100, 101)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s = g.sammel_fest.unwrap();
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = s;
        }
        for t in 2..5 {
            g.takt(&welt, &karte, t);
        }
        assert_eq!(g.phase, Phase::Angriff);
        for e in welt.einheiten.iter_mut() {
            (e.x, e.y) = (150, 150);
            (e.feinx, e.feiny) = (150 * 8, 150 * 8);
        }
        g.signatur.clear();
        g.takt(&welt, &karte, 5);
        let mut log = Vec::new();
        for t in 6..6 + 2 * g.werte.neu_nach + 5 {
            if t % 14 == 0 {
                for e in welt.einheiten.iter_mut() {
                    e.feinx += 1; // ein Bewegungsschritt aufs Ziel (200, 200) zu; das Feld bleibt (150, 150), solange feinx < 151 * 8
                    e.feiny += 1;
                }
            }
            log.extend(g.takt(&welt, &karte, t).1);
        }
        assert!(welt.einheiten.iter().all(|e| e.feinx < 151 * 8 && (e.x, e.y) == (150, 150)), "Vorbedingung: das Feld blieb (150, 150)");
        assert!(!log.iter().any(|z| z.contains("kommt seit")), "{:?}", log);
        assert!(g.sperre.is_empty(), "keine Sperre: {:?}", g.sperre);
    }

    /// Kern 147: ein Zittern um ein Achtelfeld auf der Stelle ist kein Fortschritt - der Waechter haelt wie bei vollem Stillstand
    #[test]
    fn zittern_auf_der_stelle_haelt_an_kern147() {
        let mut w = Werte::lesen(&(werte_text() + "halt 1\n")).unwrap();
        w.nachsehen = 20;
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(10, 100, 100)];
        (welt.einheiten[0].feinx, welt.einheiten[0].feiny) = (804, 804);
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 130, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let mut kette: Vec<Auftrag> = Vec::new();
        let mut halt = None;
        for t in 1..200 {
            let (b, _) = g.takt(&welt, &karte, t);
            if let Some((_, k, _)) = b.iter().find(|x| x.0 == 10) {
                kette = k.clone();
            }
            let e = &mut welt.einheiten[0];
            if let Some(a) = kette.first().filter(|a| a.art == LAUF) {
                e.laufx = a.a as _;
                e.laufy = a.b as _;
                e.zustand = 101;
                e.feinx = 804 + (t % 2) as i16; // hin und her um ein Achtelfeld
            }
            if g.halt_grund.is_some() {
                halt = g.halt_grund.clone();
                break;
            }
        }
        assert!(halt.as_ref().is_some_and(|h| h.contains("KEIN FORTSCHRITT Einheit 10")), "{:?}", halt);
    }

    /// Kern 149 (Messlauf 138 Takt 2635-2701: Steinmetz 252 lief auf seinem Arbeitsweg an Speertraeger 219 heran und schlug ihn, der Plan
    /// sagte 241 Schaden, es wurden 320): ein Arbeiter steht 15 Felder weg (Reichweite 5), sein Wegplan fuehrt aber am Stand der Gruppe vorbei. Sobald der
    /// Plan da ist, plant die Gruppe neu ("Arbeiter auf dem Weg") und der neue Plan rechnet seinen Schlag ein - lange bevor er in Reichweite ist
    #[test]
    fn arbeiter_auf_dem_weg_zaehlt_im_plan_messlauf138_kern149() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(218, 100, 100), Einheit { nr: 262, besitzer: 1, typ: 7, x: 100, y: 115, leben: 10000, zustand: 2, ..Default::default() }];
        welt.gebaeude = vec![Gebaeude { nr: 15, besitzer: 1, typ: 32, x: 104, y: 100, leben: 200, ..Default::default() }];
        let w = Werte::lesen(&(werte_text() + "nahkampf 7 20 5\nnah_reichweite 25\nlauf_art 7 16\n")).unwrap();
        let mut g = Gruppe::neu(w, 15, 24, 2, 5);
        g.vorgaenger_frei = false;
        let (_b, l1) = g.takt(&welt, &karte, 1);
        assert!(l1.iter().any(|z| z.contains("Plan neu")), "{:?}", l1);
        let ohne = g.plan.as_ref().unwrap().schritte[0].schaden;
        // der Arbeiter bekommt einen Weg: von (100, 115) nach Norden bis (100, 102) - 2 Felder neben dem Speertraeger; er selbst steht noch
        welt.wege = vec![(262, (102..115).rev().map(|y| (100, y)).collect())];
        let (_b, l2) = g.takt(&welt, &karte, 2);
        assert!(l2.iter().any(|z| z.contains("Arbeiter auf dem Weg")) && l2.iter().any(|z| z.contains("Plan neu")), "{:?}", l2);
        let mit = g.plan.as_ref().unwrap().schritte[0].schaden;
        assert!(mit > ohne, "der Plan rechnet den Arbeiter ein, obwohl er 15 Felder weg steht: {} -> {}", ohne, mit);
        // derselbe Weg loest keinen weiteren Plan aus
        let (_b, l3) = g.takt(&welt, &karte, 3);
        assert!(!l3.iter().any(|z| z.contains("Plan neu")), "{:?}", l3);
    }

    /// Kern 150 (Messlauf 140 Takt 2345-2537: Figur 308, Art 9, erschien 2 Felder neben dem Sammelpunkt und blieb stehen; Speertraeger 215
    /// schlug von selbst auf sie ein und kam nicht an): steht eine feindliche Figur ohne Waffe figur_steht Takte neben dem Sammelpunkt,
    /// rueckt er weg - mindestens figur_abstand Felder. Eine Figur, die jeden Takt das Feld wechselt, verlegt ihn nicht (Kern 74)
    #[test]
    fn sammelpunkt_rueckt_von_stehender_figur_weg_messlauf140_kern150() {
        let text = werte_text().replace("zelle 4", "zelle 1") + "korridor 4 1\nsammel_abstand 25\ngefahr 22 80\nbewaffnet 22\nfigur_abstand 5\nfigur_steht 50\n";
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let lauf = |wandert: bool| {
            let mut welt = Welt::neu();
            welt.einheiten = vec![speer(300, 90, 100), bogen(60, 230, 170)];
            welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 230, y: 100, leben: 300, ..Default::default() }];
            let mut g = Gruppe::neu(Werte::lesen(&text).unwrap(), 7, 24, 2, 5);
            g.vorgaenger_frei = false;
            let (_b, l1) = g.takt(&welt, &karte, 1);
            let s = g.sammel_fest.unwrap_or_else(|| panic!("Sammelpunkt: {:?}", l1));
            let f = (s.0 + 1, s.1 + 2);
            welt.einheiten.push(Einheit { nr: 308, besitzer: 1, typ: 9, x: f.0, y: f.1, leben: 2500, zustand: 4, ..Default::default() });
            let mut log = Vec::new();
            for t in 2..=60 {
                if wandert {
                    welt.einheiten[2].x = f.0 + t % 2;
                }
                log.extend(g.takt(&welt, &karte, t).1);
                if t == 40 {
                    assert_eq!(g.sammel_fest, Some(s), "nach 38 Takten steht die Figur noch nicht lange genug: {:?}", log);
                }
            }
            (s, f, g.sammel_fest.unwrap(), log)
        };
        let (s, f, n, log) = lauf(false);
        assert!(n != s && log.iter().any(|z| z.contains("liegt jetzt in Gefahr - neu")), "{:?} -> {:?}: {:?}", s, n, log);
        assert!(!in_fein(5.0, f, n), "der neue Punkt {:?} liegt mehr als 5 Felder von der Figur {:?}", n, f);
        let (s, _f, n, log) = lauf(true);
        assert_eq!(n, s, "eine wandernde Figur verlegt den Sammelpunkt nicht: {:?}", log);
    }

    /// Kern 150: der Halt KEIN FORTSCHRITT nennt den Gegner, auf den die Einheit schlaegt
    #[test]
    fn halt_kein_fortschritt_nennt_den_kampfgegner_kern150() {
        let text = werte_text().replace("zelle 4", "zelle 1") + "korridor 4 1\nsammel_abstand 25\ngefahr 22 80\nbewaffnet 22\nhalt 1\n";
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(300, 90, 100), bogen(60, 230, 170)];
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 230, y: 100, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(Werte::lesen(&text).unwrap(), 7, 24, 2, 5);
        g.vorgaenger_frei = false;
        welt.einheiten.push(Einheit { nr: 308, besitzer: 1, typ: 9, x: 91, y: 101, leben: 2500, zustand: 4, ..Default::default() });
        welt.einheiten[0].nahziel = 308;
        let mut grund = None;
        for t in 1..=400 {
            let (b, _) = g.takt(&welt, &karte, t);
            // die Einheit uebernimmt das Laufziel, tritt aber auf der Stelle (wie kein_fortschritt_haelt_an_lauf133_kern140)
            for (nr, kette, _) in &b {
                if let (Some(e), Some(a)) = (welt.einheiten.iter_mut().find(|e| e.nr == *nr), kette.first()) {
                    if a.art == LAUF {
                        e.laufx = a.a as _;
                        e.laufy = a.b as _;
                        e.zustand = 106;
                    }
                }
            }
            if let Some(h) = g.halt_grund.clone() {
                grund = Some(h);
                break;
            }
        }
        let grund = grund.expect("Stillstand haelt an");
        assert!(grund.contains("KEIN FORTSCHRITT") && grund.contains("kaempft gegen 308 (Art 9, Ort Some((91, 101)))"), "{}", grund);
    }

    /// Kern 151 (Messlauf 141 Takt 2699-2795: Truppe 91 plante zehnmal neu, weil Arbeiter 240 neben Speertraeger 219 seinen Arbeitsweg
    /// ging): ein Arbeiter, dessen Wegplan der Plan kennt, loest mit seinen Schritten keinen neuen Plan aus - auch nicht, wenn er dabei
    /// in die Naehe und in die Reichweite kommt. Bekommt sein Weg ein anderes Ende, gibt es genau einen neuen Plan
    #[test]
    fn arbeiter_auf_bekanntem_weg_loest_keinen_plan_aus_messlauf141_kern151() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(218, 100, 100), Einheit { nr: 262, besitzer: 1, typ: 7, x: 100, y: 130, leben: 10000, zustand: 2, ..Default::default() }];
        welt.gebaeude = vec![Gebaeude { nr: 15, besitzer: 1, typ: 32, x: 104, y: 100, leben: 200, ..Default::default() }];
        let w = Werte::lesen(&(werte_text() + "nahkampf 7 20 5\nnah_reichweite 25\nlauf_art 7 16\n")).unwrap();
        let mut g = Gruppe::neu(w, 15, 24, 2, 5);
        g.vorgaenger_frei = false;
        welt.wege = vec![(262, (102..130).rev().map(|y| (100, y)).collect())];
        let (_b, l1) = g.takt(&welt, &karte, 1);
        assert!(l1.iter().any(|z| z.contains("Plan neu")), "{:?}", l1);
        // der Arbeiter geht seinen Weg Feld fuer Feld bis 4 Felder an den Speertraeger heran (Naehe 10, Reichweite 5) - kein neuer Plan
        let mut log = Vec::new();
        for (i, y) in (104..130).rev().enumerate() {
            welt.einheiten[1].y = y;
            welt.wege = vec![(262, (102..y).rev().map(|y| (100, y)).collect())];
            log.extend(g.takt(&welt, &karte, 2 + i as i32).1);
        }
        assert!(!log.iter().any(|z| z.contains("Plan neu")), "Schritte auf dem bekannten Weg: {:?}", log);
        // sein Weg bekommt ein anderes Ende (neues Laufziel) - genau ein neuer Plan, im Takt danach keiner
        welt.wege = vec![(262, vec![(100, 103), (101, 102), (102, 101)])];
        (welt.einheiten[1].laufx, welt.einheiten[1].laufy) = (102, 101);
        let (_b, l2) = g.takt(&welt, &karte, 40);
        assert!(l2.iter().any(|z| z.contains("Arbeiter auf dem Weg")) && l2.iter().any(|z| z.contains("Plan neu")), "{:?}", l2);
        let (_b, l3) = g.takt(&welt, &karte, 41);
        assert!(!l3.iter().any(|z| z.contains("Plan neu")), "{:?}", l3);
        // Kern 152 (Messlauf 142 Takt 2246-2308): das errechnete Ende des Wegs wechselt, das Laufziel bleibt - kein neuer Plan
        welt.wege = vec![(262, vec![(100, 103), (101, 102)])];
        let (_b, l4) = g.takt(&welt, &karte, 42);
        assert!(!l4.iter().any(|z| z.contains("Plan neu")), "{:?}", l4);
    }

    /// Kern 151, Waechter PLAN FLATTERT: so viele Plaene derselben Gruppe in so vielen Takten (Werte-Zeile flattern) halten das Spiel an und
    /// nennen die Gruende; darunter kein Halt
    #[test]
    fn plan_flattert_haelt_an_kern151() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let lauf = |grenze: &str| {
            let mut welt = Welt::neu();
            welt.einheiten = vec![speer(218, 100, 100), Einheit { nr: 262, besitzer: 1, typ: 7, x: 100, y: 130, leben: 10000, zustand: 2, ..Default::default() }];
            welt.gebaeude = vec![Gebaeude { nr: 15, besitzer: 1, typ: 32, x: 104, y: 100, leben: 200, ..Default::default() }];
            let w = Werte::lesen(&(werte_text() + "nahkampf 7 20 5\nnah_reichweite 25\nlauf_art 7 16\nhalt 1\n" + grenze)).unwrap();
            let mut g = Gruppe::neu(w, 15, 24, 2, 5);
            g.vorgaenger_frei = false;
            // der Weg des Arbeiters bekommt jeden Takt ein anderes Ende neben dem Speertraeger - jeden Takt ein neuer Plan
            for t in 1..=6 {
                welt.wege = vec![(262, (102 + t % 2..130).rev().map(|y| (100, y)).collect())];
                welt.einheiten[1].laufy = (102 + t % 2) as _;
                g.takt(&welt, &karte, t);
            }
            g.halt_grund.clone()
        };
        let grund = lauf("flattern 4 100\n").expect("vier Plaene in 100 Takten halten an");
        assert!(grund.contains("PLAN FLATTERT 4 Plaene in 100 Takten") && grund.contains("Arbeiter auf dem Weg"), "{}", grund);
        assert_eq!(lauf("flattern 9 100\n"), None, "sechs Plaene liegen unter der Grenze 9");
    }

    /// Kern 153, nur Messung: ein neuer Plan wegen der Nahkaempfer nennt, wer dazukam und wer ging
    #[test]
    fn neuer_plan_nennt_die_nahkaempfer_die_kamen_und_gingen_kern153() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = vec![speer(218, 100, 100)];
        welt.gebaeude = vec![Gebaeude { nr: 15, besitzer: 1, typ: 32, x: 104, y: 100, leben: 200, ..Default::default() }];
        let w = Werte::lesen(&(werte_text() + "nahkampf 7 20 5\nnah_reichweite 25\n")).unwrap();
        let mut g = Gruppe::neu(w, 15, 24, 2, 5);
        g.vorgaenger_frei = false;
        g.takt(&welt, &karte, 1);
        // ein Arbeiter ohne Wegplan steht 8 Felder neben dem Speertraeger (Naehe 10) - neuer Plan, die Zeile nennt ihn
        welt.einheiten.push(Einheit { nr: 262, besitzer: 1, typ: 7, x: 100, y: 108, leben: 10000, zustand: 2, ..Default::default() });
        let (_b, l2) = g.takt(&welt, &karte, 2);
        assert!(l2.iter().any(|z| z.contains("Menge Nahkaempfer - dazu: [262 (Art 7, (100, 108), 8 Felder, Wegplan nein)]; weg: []")), "{:?}", l2);
        // er bekommt einen Wegplan - Kern 151 nimmt ihn aus der Menge, die Zeile nennt ihn als gegangen, mit Wegplan ja
        welt.wege = vec![(262, vec![(100, 109), (100, 110)])];
        let (_b, l3) = g.takt(&welt, &karte, 3);
        assert!(l3.iter().any(|z| z.contains("weg: [262 (Art 7, (100, 108) -> (100, 108), 8 Felder, Wegplan ja)]")), "{:?}", l3);
        // er verschwindet aus der Lage, nachdem er wieder ohne Wegplan in der Menge war
        welt.wege.clear();
        g.takt(&welt, &karte, 4);
        welt.einheiten.pop();
        let (_b, l5) = g.takt(&welt, &karte, 5);
        assert!(l5.iter().any(|z| z.contains("weg: [262 (Art 7, zuletzt (100, 108), nicht mehr in der Lage")), "{:?}", l5);
    }

    /// Kern 156, nur Messung: springt ein Laufziel hin und her, nennen Zeile und Halt beide Quellen
    #[test]
    fn ziel_springt_nennt_beide_quellen_kern156() {
        let w = Werte::lesen(&(werte_text() + "halt 1\n")).unwrap();
        let mut g = Gruppe::neu(w, 7, 24, 2, 5);
        let (a, b) = ((288, 264), (286, 278));
        let mut zeilen = Vec::new();
        for (i, (z, q)) in [(a, "Angriff - Weg des Plans"), (b, "Sammeln - neuer Weg zum Sammelpunkt"), (a, "Angriff - Weg des Plans"),
                            (b, "Sammeln - neuer Weg zum Sammelpunkt")].iter().enumerate() {
            zeilen.extend(g.laufziel_merken(213, *z, 2425 + i as i32, q));
        }
        let grund = g.halt_grund.clone().expect("zweiter Sprung haelt an");
        assert!(grund.contains("(286, 278) von \"Sammeln - neuer Weg zum Sammelpunkt\", (288, 264) von \"Angriff - Weg des Plans\""), "{}", grund);
        assert!(zeilen[0].contains("(288, 264) von \"Angriff - Weg des Plans\", (286, 278) von \"Sammeln - neuer Weg zum Sammelpunkt\""), "{:?}", zeilen);
    }

    /// Kern 157 (Messlauf 147 Takt 2768-2807): dieselben Zellen desselben Plans geben dieselben Wegpunkte, auch wenn der Bau jetzt anders
    /// ausfiele (ein Feind ist ein Feld weiter); ein neuer Plan oder andere Zellen bauen neu
    #[test]
    fn ein_plan_ein_weg_messlauf147_kern157() {
        let zellen = vec![(40, 72), (41, 73), (42, 74), (43, 78)];
        let mut sp = None;
        let a = wegpunkte_je_plan(&mut sp, 7, &zellen, |_| vec![(173, 314)]);
        let b = wegpunkte_je_plan(&mut sp, 7, &zellen, |_| vec![(174, 315)]);
        assert_eq!(a, b, "derselbe Plan - derselbe Weg");
        let c = wegpunkte_je_plan(&mut sp, 8, &zellen, |_| vec![(174, 315)]);
        assert_eq!(c, vec![(174, 315)], "neuer Plan - neu gebaut");
        let d = wegpunkte_je_plan(&mut sp, 8, &zellen[1..], |_| vec![(175, 316)]);
        assert_eq!(d, vec![(175, 316)], "andere Zellen - neu gebaut");
    }

    /// Kern 158: die Werte-Zeile halt_nur_melden wird gelesen (Vorgabe aus)
    #[test]
    fn werte_zeile_halt_nur_melden_kern158() {
        assert!(!Werte::lesen(&werte_text()).unwrap().halt_nur_melden);
        assert!(Werte::lesen(&(werte_text() + "halt_nur_melden 1
")).unwrap().halt_nur_melden);
    }

    /// Kern 160: ein Holzfaeller mit 18 Holz ist mehr wert als ohne; frueh (Ersatzkraft 0) mehr als spaet; ohne Werte-Zeile kein Arbeiterwert
    #[test]
    fn arbeiter_wert_aus_ladung_und_fluss_kern160() {
        let w = Werte::lesen(&(werte_text() + "arbeiter_wert 3 1 0.004595\nersatz_takte 1500\nfrueh 2 500\n")).unwrap();
        let ohne = w.wert_arbeiter(3, 0.0, 0.0).unwrap();
        let mit = w.wert_arbeiter(3, 18.0, 0.0).unwrap();
        assert!((mit - ohne - 18.0 * 3.0).abs() < 1e-9, "18 Holz zu 1 Gold, Aufschlag 3 frueh: {} -> {}", ohne, mit);
        assert!((ohne - 0.004595 * 1500.0 * 3.0).abs() < 1e-9);
        let spaet = w.wert_arbeiter(3, 18.0, 100000.0).unwrap();
        assert!(spaet < mit / 2.5, "spaet zaehlt viel weniger: {} vs {}", spaet, mit);
        assert!(w.wert_arbeiter(7, 0.0, 0.0).is_none(), "Art ohne Messung");
    }

    /// Kern 160 (Daniel 22:50 "warum toetest du dich selbst unnoetig"): ein Arbeiter, dessen Wert kleiner ist als der erwartete Verlust auf dem
    /// Weg (Schuetze am Weg), wird ausgelassen; ohne Schuetzen am Weg wird er beschossen
    #[test]
    fn fernkampf_laesst_ziel_aus_wenn_der_weg_mehr_kostet_kern160() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let text = werte_text() + "fern 40\neigen 99\ngold 99 10\ngold 22 0\narbeiter_wert 3 1 0.000001\nersatz_takte 1500\nfrueh 2 500\n";
        let lauf = |mit_schuetze: bool| {
            let mut welt = Welt::neu();
            welt.einheiten = vec![
                Einheit { nr: 10, besitzer: 2, typ: 99, x: 100, y: 100, leben: 2500, zustand: 1, ..Default::default() },
                Einheit { nr: 20, besitzer: 1, typ: 3, x: 175, y: 100, leben: 1000, zustand: 1, ..Default::default() },
            ];
            if mit_schuetze {
                welt.einheiten.push(Einheit { nr: 30, besitzer: 1, typ: 22, x: 125, y: 104, leben: 2500, zustand: 1, ..Default::default() });
            }
            let mut g = Gruppe::neu(Werte::lesen(&text).unwrap(), 0, 99, 2, 5);
            let (b, l) = g.takt(&welt, &karte, 1);
            (b.iter().any(|x| x.0 == 10 && x.1.last() == Some(&Auftrag { art: ANGRIFF_EINHEIT, a: 20, b: 0 })), l)
        };
        let (angriff, l) = lauf(false);
        assert!(angriff, "ohne Schuetzen am Weg: Arbeiter beschiessen {:?}", l);
        let (angriff, l) = lauf(true);
        assert!(!angriff && l.iter().any(|z| z.contains("ausgelassen")), "Schuetze am Weg, Wert 0,0045: auslassen {:?}", l);
    }

    /// Kern 167 (Daniel 24.11.2026 22:44/22:46): kommt ein Feind auf uns zu, beschiessen die Fernkaempfer ihn statt des feindlichen Lords;
    /// ohne Angreifer wieder den Lord. Ein Abwehr-Plan nimmt den Lord nicht als Zwischenziel
    #[test]
    fn fernkampf_erst_angreifer_dann_lord_kern167() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let text = werte_text() + "fern 40
eigen 99
gold 99 10
lord 55
nahkampf 24 25
bewaffnet 24
verteidigen_r 8
verteidigen_ziel_r 6
";
        let w = Werte::lesen(&text).unwrap();
        let bau = |angreifer: bool| {
            let mut welt = Welt::neu();
            welt.einheiten = vec![
                Einheit { nr: 10, besitzer: 2, typ: 99, x: 100, y: 100, leben: 2500, zustand: 1, ..Default::default() },
                Einheit { nr: 3, besitzer: 1, typ: 55, x: 125, y: 100, leben: 20000, zustand: 1, ..Default::default() },
            ];
            if angreifer {
                welt.einheiten.push(Einheit { nr: 40, besitzer: 1, typ: 24, x: 100, y: 128, leben: 1000, zustand: 1, ..Default::default() });
            }
            welt.gebaeude = vec![
                Gebaeude { nr: 9, besitzer: 1, typ: 32, x: 140, y: 100, leben: 200, ..Default::default() },
                Gebaeude { nr: 8, besitzer: 2, typ: 32, x: 98, y: 132, leben: 200, ..Default::default() },
            ];
            welt
        };
        let schiesst = |welt: &Welt| {
            let mut g = Gruppe::neu(w.clone(), 0, 99, 2, 5);
            let (b, l) = g.takt(welt, &karte, 1);
            (b.iter().find(|x| x.0 == 10).and_then(|x| x.1.last().copied()), l)
        };
        let welt = bau(true);
        assert!(Gruppe::lage_aus(&welt, &w, 2).bedrohung.contains_key(&40), "Vorbedingung: 40 bedroht Gebaeude 8");
        let (a, l) = schiesst(&welt);
        assert_eq!(a, Some(Auftrag { art: ANGRIFF_EINHEIT, a: 40, b: 0 }), "Angreifer zuerst {:?}", l);
        // Gegenprobe: kein Angreifer - der Lord ist wieder Ziel
        let (a, l) = schiesst(&bau(false));
        assert_eq!(a, Some(Auftrag { art: ANGRIFF_EINHEIT, a: 3, b: 0 }), "ohne Angreifer: Lord {:?}", l);
        // Abwehr-Plan gegen 40: der Lord steht nicht als Zwischenziel drin
        let welt = bau(true);
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let m = vec![(10, (100, 100), 2500.0)];
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        for p in r.planen_ziel(&m, Ziel::Einheit(40)) {
            assert!(!p.text().contains("Einheit(3)"), "kein Lord im Abwehr-Plan: {}", p.text());
        }
    }

    /// Kern 168 (Daniel 22:30/22:55): ein Feind am Lord ist Bedrohung, auch weit weg von jedem Gebaeude; der Verteiler schickt alle Freien
    #[test]
    fn lord_bedroht_alle_freien_kern168() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let text = werte_text() + "lord 55\nnahkampf 24 25\nbewaffnet 24\nverteidigen_r 8\nverteidigen_ziel_r 6\n";
        let w = Werte::lesen(&text).unwrap();
        let bau = |lord_x: i32| {
            let mut welt = Welt::neu();
            welt.einheiten = (0..6).map(|i| speer(10 + i, 100 + i, 100)).collect();
            welt.einheiten.push(Einheit { nr: 40, besitzer: 1, typ: 24, x: 104, y: 300, leben: 1, zustand: 1, ..Default::default() }); // einer schafft ihn ohne Verlust
            welt.einheiten.push(Einheit { nr: 3, besitzer: 2, typ: 55, x: lord_x, y: 300, leben: 20000, zustand: 1, ..Default::default() });
            welt
        };
        // kein eigenes Gebaeude in der Naehe: nur der Lord macht 40 zur Bedrohung
        let welt = bau(110);
        assert_eq!(lord_feinde(&welt, &w, 2), [40].into_iter().collect::<HashSet<i32>>());
        assert_eq!(Gruppe::lage_aus(&welt, &w, 2).bedrohung.get(&40), Some(&LORD_SCHUTZ_WERT));
        let mut g = Gruppe::neu(w.clone(), 0, 24, 2, 5);
        let _ = g.takt(&welt, &karte, 1);
        let frei = g.frei();
        assert_eq!(frei.len(), 6);
        let (neu, log, _, _) = g.verteilen(&welt, &karte, &frei, &HashSet::new(), 2, 2); // Budget 2: die Suche ab 1 kaeme nur bis 2 - am Lord gehen alle mit der ersten Planung
        assert!(neu.iter().any(|x| x.0 == -40 && x.1.len() == 6), "alle 6 gegen 40 (schon in der ersten Planung) {:?}", log);
        // Gegenprobe: Lord 100 Felder weg - 40 ist keine Bedrohung
        let welt = bau(210);
        assert!(lord_feinde(&welt, &w, 2).is_empty());
        assert!(!Gruppe::lage_aus(&welt, &w, 2).bedrohung.contains_key(&40));
    }

    /// Kern 171 (Daniel 23:39/23:40): steht ein Feind an unserem Lord, greift jedes Mitglied der Hauptgruppe den naechsten Feind am Lord an,
    /// statt auszuweichen; derselbe Befehl wird nicht jeden Takt wiederholt; ohne Feind am Lord bleibt alles wie vorher
    #[test]
    fn hauptgruppe_schuetzt_den_lord_kern171() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let text = werte_text() + "lord 55\nnahkampf 24 25\nbewaffnet 24\n";
        let w = Werte::lesen(&text).unwrap();
        let bau = |lord_x: i32| {
            let mut welt = Welt::neu();
            welt.einheiten = (0..6).map(|i| speer(10 + i, 100 + i, 100)).collect();
            welt.einheiten.push(Einheit { nr: 40, besitzer: 1, typ: 24, x: 104, y: 300, leben: 1000, zustand: 1, ..Default::default() });
            welt.einheiten.push(Einheit { nr: 41, besitzer: 1, typ: 24, x: 96, y: 302, leben: 1000, zustand: 1, ..Default::default() });
            welt.einheiten.push(Einheit { nr: 3, besitzer: 2, typ: 55, x: lord_x, y: 300, leben: 20000, zustand: 1, ..Default::default() });
            welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
            welt
        };
        let welt = bau(100);
        let mut g = Gruppe::neu(w.clone(), 7, 24, 2, 5);
        let (b, l) = g.takt(&welt, &karte, 1);
        assert!(l.iter().any(|z| z.contains("LORD-SCHUTZ")), "{:?}", l);
        assert_eq!(b.len(), 6, "jedes Mitglied bekommt einen Befehl {:?}", b);
        assert!(b.iter().all(|x| x.1 == vec![Auftrag { art: ANGRIFF_EINHEIT, a: 41, b: 0 }] || x.1 == vec![Auftrag { art: ANGRIFF_EINHEIT, a: 40, b: 0 }]),
                "Angriff auf einen Feind am Lord {:?}", b);
        let (b2, _) = g.takt(&welt, &karte, 2);
        assert!(b2.is_empty(), "derselbe Befehl nicht jeden Takt neu {:?}", b2);
        // Gegenprobe: unser Lord steht 100 Felder weg - kein Lord-Schutz
        let welt = bau(200);
        let mut g = Gruppe::neu(w.clone(), 7, 24, 2, 5);
        let (_b, l) = g.takt(&welt, &karte, 1);
        assert!(!l.iter().any(|z| z.contains("LORD-SCHUTZ")), "{:?}", l);
    }

    /// Kern 172 P1/P2: der Lord steht in einer Sackgasse aus Wand, der Eingang ist ein Gebaeude - ohne Durchbruch faellt er in keinem Plan,
    /// mit Durchbruch lautet der Plan [Gebaeude, Lord]; Gegenprobe: ein freier Eingang braucht kein Gebaeude
    #[test]
    fn durchbruch_durch_ein_gebaeude_zum_lord_kern172() {
        let text = werte_text() + "lord 55
dps_gegen 55 26.75
gegenwehr 55 150
groesse 33 12
arbeit 33 300
leben_max 33 200
";
        let w = Werte::lesen(&text).unwrap();
        // Sackgasse aus ganzen Zellen (zelle 4): oben y 88..91, unten 108..111, rechts x 136..139; links x 116..127 der Eingang:
        // y 92..103 Gebaeude 9 (12x12, drei Zellen tief), y 104..107 Wand. Nach dem Fall steht die Gruppe in der Mitte des Gebaeudes
        // (Zelle 30), innen beginnt es bei Zelle 32 - der Weg geht durch Zelle 31, ein Feld des gefallenen Gebaeudes: ohne P1 bleibt es Wand
        let mut wand = HashSet::new();
        for x in 116..=139 {
            for y in (88..=91).chain(108..=111) {
                wand.insert((x, y));
            }
        }
        for y in 88..=111 {
            for x in 136..=139 {
                wand.insert((x, y));
            }
        }
        let mit_tor = |offen: bool| {
            let mut wand = wand.clone();
            let mut geb: HashMap<(i32, i32), i32> = HashMap::new();
            for y in 92..108 {
                for x in 116..128 {
                    let eingang = y < 104;
                    if eingang && offen {
                        continue;
                    }
                    if eingang {
                        geb.insert((x, y), 9);
                    }
                    wand.insert((x, y));
                }
            }
            Test { geb, wand }
        };
        let mut welt = Welt::neu();
        welt.einheiten = (0..8).map(|i| speer(10 + i, 80 + i, 100)).collect();
        welt.einheiten.push(Einheit { nr: 3, besitzer: 1, typ: 55, x: 132, y: 100, leben: 2000, zustand: 1, ..Default::default() });
        welt.gebaeude = vec![Gebaeude { nr: 9, besitzer: 1, typ: 33, x: 116, y: 92, leben: 200, ..Default::default() }];
        let lage = Gruppe::lage_aus(&welt, &w, 2);
        let m: Vec<_> = welt.einheiten.iter().filter(|e| e.besitzer == 2).map(|e| (e.nr, (e.x, e.y), e.leben as f64)).collect();
        assert_eq!(durchbruch_kandidaten(&welt, 2, (84, 100), (132, 100)), vec![9]);
        let karte = mit_tor(false);
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        let ohne = r.planen_ziel(&m, Ziel::Einheit(3)).into_iter().next().unwrap();
        assert!(ohne.fall.is_none(), "ohne Durchbruch kein Weg zum Lord: {}", ohne.text());
        let mut r = Rechner::neu(&karte, &w, &lage, 2);
        r.durchbruch = vec![9];
        let mit = r.planen_ziel(&m, Ziel::Einheit(3)).into_iter().next().unwrap();
        assert!(mit.fall.is_some() && mit.folge == vec![Ziel::Gebaeude(9), Ziel::Einheit(3)], "Durchbruch: {}", mit.text());
        // Gegenprobe: der Eingang ist frei - der Plan nimmt kein Gebaeude
        let karte2 = mit_tor(true);
        let mut welt2 = welt.kopie();
        welt2.gebaeude.clear();
        let lage2 = Gruppe::lage_aus(&welt2, &w, 2);
        let mut r = Rechner::neu(&karte2, &w, &lage2, 2);
        r.durchbruch = vec![9];
        let frei = r.planen_ziel(&m, Ziel::Einheit(3)).into_iter().next().unwrap();
        assert!(frei.fall.is_some() && frei.folge == vec![Ziel::Einheit(3)], "freier Eingang: {}", frei.text());
    }

    /// Kern 172 P4: ein neuer Plan (anderer Sammelpunkt im Plan) verschiebt den festen Sammelpunkt nicht mehr; ein neues Ziel schon
    #[test]
    fn fester_sammelpunkt_je_ziel_kern172() {
        let karte = Test { geb: HashMap::new(), wand: HashSet::new() };
        let mut welt = Welt::neu();
        welt.einheiten = (0..5).map(|i| speer(10 + i, 100, 200 + i)).collect(); // westlich des Ziels
        welt.einheiten.push(bogen(50, 205, 205)); // ein Schuetze am Ziel: der Sammelpunkt liegt vor seiner Reichweite, auf der Anmarschseite
        welt.gebaeude = vec![Gebaeude { nr: 7, besitzer: 1, typ: 19, x: 200, y: 200, leben: 300, ..Default::default() }];
        let mut g = Gruppe::neu(werte(), 7, 24, 2, 5);
        g.takt(&welt, &karte, 1);
        let s1 = g.sammel_fest.expect("Sammelpunkt gesetzt");
        assert!(s1.0 < 200, "Vorbedingung: Sammelpunkt auf der Westseite {:?}", s1);
        // ein neuer Plan wird erzwungen (wie "Feind gezogen") und der Sammelpunkt geloescht
        g.signatur.clear();
        g.sammel_fest = None;
        for (i, e) in welt.einheiten.iter_mut().filter(|e| e.besitzer == 2).enumerate() {
            (e.x, e.y) = (300, 200 + i as i32); // die Gruppe steht jetzt oestlich des Ziels - ohne P4 ein Punkt auf der Ostseite
        }
        g.takt(&welt, &karte, 2);
        assert_eq!(g.sammel_fest, Some(s1), "derselbe Sammelpunkt nach neuem Plan");
        // Gegenprobe: neues Ziel - neuer Sammelpunkt erlaubt
        g.sammel_merk = Some((999, (1, 1)));
        g.sammel_fest = None;
        g.takt(&welt, &karte, 3);
        assert_ne!(g.sammel_fest, Some((1, 1)), "Merk eines anderen Ziels gilt nicht");
    }

    /// Kern 161 (Daniel 23:13): eine eigene Einheit weit beim Gegner ist mehr wert als eine an der Burg; wer wenig Armee hat, verliert mehr an
    /// ihr; ohne Werte-Zeile bleibt es der Goldpreis
    #[test]
    fn eigener_wert_nach_anlauf_und_knappheit_kern161() {
        let w = Werte::lesen(&(werte_text() + "eigen_wert 2000 2 500\n")).unwrap();
        let burg = w.eigen_faktor_fuer(0.0, 0.0);
        let beim_gegner = w.eigen_faktor_fuer(4000.0, 0.0);
        assert!((burg - 3.0).abs() < 1e-9 && (beim_gegner - 9.0).abs() < 1e-9, "{} {}", burg, beim_gegner);
        let reich = w.eigen_faktor_fuer(0.0, 100000.0);
        assert!(reich < 1.02, "viel Armee: kaum Aufschlag ({})", reich);
        let ohne = Werte::lesen(&werte_text()).unwrap();
        assert_eq!(ohne.eigen_faktor_fuer(4000.0, 0.0), 1.0);
        let mut w2 = Werte::lesen(&(werte_text() + "eigen 24\neigen_wert 2000 2 500\n")).unwrap();
        w2.eigen_faktor = 3.0;
        assert_eq!(w2.gold_eigen(), 30.0, "Goldpreis 10 x Faktor 3");
    }
}
