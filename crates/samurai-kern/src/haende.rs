//! Haende (B-145 S2, docs/plans/Plan_Kern.md "Bauplan S2"): der Kern befiehlt Einheiten ueber den Befehlsweg des Spiels -
//! derselbe Weg wie logik.lua (befehlAbsetzen + angriff), nur in Rust und in dem Takt, in dem der Kern es entscheidet.
//! Das Auftragsbuch (Buch) ist reine Logik und offline geprueft; laufen()/befehl_absetzen() schreiben in den Spielspeicher
//! und rufen queueCommand - nur im Spiel.

use std::collections::{BTreeMap, HashMap};

pub const LAUF: i32 = 17;
/// S155 (Daniel 15.11.2026 00:20 "Ja, Kern bauen"; 00:04 "sie braucht noch weitere laufbefehle um durchzuspammen"): ein Laufauftrag,
/// den der Kern durchsetzt - kaempft die Einheit (Zustand 106/107), legt er ihn jeden Takt neu in die Schlange, bis sie wieder laeuft
pub const LAUF_DURCHSETZEN: i32 = 18;
/// S155: der Gegner, gegen den der Kampf gewollt ist (a = Einheit, 0 = keiner) - zum Beispiel der Arbeiter, den der Raid als Ziel hat.
/// Gegen ihn setzt der Kern den Laufauftrag nicht durch.
pub const GEGNER_ERLAUBT: i32 = 19;
/// S156 (Partie 25, 15.11.2026 00:43: 858 von 982 durchgesetzten Kaempfen lagen hoechstens 3 Felder vom Laufziel - dort gibt es nichts
/// durchzusetzen, die Einheit blieb 660-mal einfach stehen): so nah am Laufziel setzt der Kern nichts durch - wie wegfuehrung.AM_WEGPUNKT,
/// ab dem die Wegfuehrung den naechsten Wegpunkt oder den Angriff gibt
pub const AM_LAUFZIEL: i32 = 3;
/// S159 (Daniel 15.11.2026 01:10 "er sollte doch sofort reagieren koennen", 01:13 "einbauen und schauen obs klappt"): die
/// Wegpunktkette einer Einheit. Nach einem Laufauftrag (17/18) haengt der Lenker die weiteren Wegpunkte an (WEGPUNKT, a b = Ort) und
/// zuletzt den Angriff (DANACH_EINHEIT / DANACH_GEBAEUDE, a = Ziel). Der Kern gibt den naechsten Schritt im Takt, in dem die Einheit
/// hoechstens AM_LAUFZIEL Felder vor dem jetzigen Wegpunkt steht - statt bis zur naechsten Lenker-Runde (Partie 26/27: Median
/// 169,5 / 236,5 Takte). Ein neuer Laufauftrag beginnt eine neue Kette, ein Angriffsauftrag beendet sie.
pub const WEGPUNKT: i32 = 20;
pub const DANACH_EINHEIT: i32 = 21;
pub const DANACH_GEBAEUDE: i32 = 22;
/// Daniel 15.11.2026 23:07 ("Einheiten brauche immer noch zu lange um ziele zu waehlen und reagieren nicht nachdem sie eins kaputt gemacht
/// haben"): das Folgeziel einer Einheit, die ein Gebaeude angreift - a = dieses Gebaeude, b = das naechste Ziel (FOLGE_GEBAEUDE: ein
/// Gebaeude, FOLGE_EINHEIT: eine Einheit, 0 = keins). Faellt das Gebaeude, gibt der Kern den Angriff aufs Folgeziel im selben Takt - statt
/// eine Lenker-Runde spaeter (Probe 23:05: Runde im Median 229 Takte, nur 136 von 601 Zerstoerungen mit neuem Ziel in der naechsten Runde).
/// Ein anderer Auftrag an die Einheit loescht das Folgeziel - ausser dem Angriff auf dasselbe Gebaeude.
pub const FOLGE_GEBAEUDE: i32 = 23;
pub const FOLGE_EINHEIT: i32 = 24;
/// Kern 39 (Daniel 16.11.2026 21:42 "assassinen schienen gar nicht immer auf den lord zu spammklicken", 21:52 "Ja, bauen"): ein Angriff
/// auf Einheit a, den der Kern wiederholt wie ein Spieler, der immer wieder klickt. Laeuft die Einheit nicht (101) und kaempft sie nicht
/// gegen das Ziel (106 mit nahziel oder zieleinheit = Ziel), kommt der Angriff neu in die Schlange - hoechstens alle ANGRIFF_WIEDERHOLEN
/// Takte. Ein anderer Auftrag an die Einheit beendet das Wiederholen, ebenso der Tod des Ziels.
pub const ANGRIFF_DURCHSETZEN: i32 = 25;
/// STARTWERT, nicht gemessen: so viele Takte liegen mindestens zwischen zwei Wiederholungen. Jeden Takt waere zu oft - je Takt geht nur
/// ein Gruppenbefehl hinaus (Vorrang Angriff vor Laufen, er verdraengte alle Laufbefehle), und ein Befehl braucht bis zu WIRK_TAKTE, bis
/// er an der Einheit sichtbar ist. Gemessen wird mit den Zeilen "angriff tick" im Kern-Protokoll (Takte bis Kampf gegen das Ziel).
pub const ANGRIFF_WIEDERHOLEN: i32 = 10;
/// Zustand einer Einheit im Kampf gegen eine Einheit (chain_audit ATTACK_STATES)
pub const KAMPF_EINHEIT: i32 = 106;
/// #362 (16.11.2026): Zustand im Gebaeudekampf (schlag_messen.py) und beim Laufen (Lageprotokolle Probe 7 und 8: Assassinen in 101 bewegten
/// sich 780 von 780 und 697 von 697 Runden)
pub const KAMPF_GEBAEUDE: i32 = 107;
pub const LAEUFT: i32 = 101;
pub const ANGRIFF_EINHEIT: i32 = 4;
pub const ANGRIFF_GEBAEUDE: i32 = 9;
/// So lange wartet der naechste Gruppenbefehl hoechstens, bis die Einheiten des letzten in ihrer Gruppe stehen
pub const WARTEN_TAKTE: i32 = 20;

// P5 (B-157, docs/plans/Plan_Befehlsweg.md): je Takt ein Gruppenbefehl, also entscheidet der Vorrang, wer ihn bekommt.
pub const VORRANG_REFLEX: i32 = 1;
pub const VORRANG_FLUCHT: i32 = 2;
pub const VORRANG_ANGRIFF: i32 = 3;
pub const VORRANG_LAUFEN: i32 = 4;
pub const VORRANG_ROUTINE: i32 = 5;
/// So lange leiht sich ein Reflex ohne Frist eine Einheit, dann geht sie an ihren alten Auftrag zurueck
pub const LEIHE_TAKTE: i32 = 30;
/// So lange darf ein abgesetzter Befehl brauchen, bis er an der Einheit sichtbar ist
pub const WIRK_TAKTE: i32 = 40;

// Ergebnisse im Auftragsring (Python liest sie mit kern_leitung.Leitung.ergebnis): erst die Annahme, spaeter der Fortgang
pub const ERG_DOPPELT: i32 = 0;
pub const ERG_ANGENOMMEN: i32 = 1;
pub const ERG_ABGESETZT: i32 = 2;
pub const ERG_WIRKT: i32 = 3;
pub const ERG_GEPARKT: i32 = 4;
pub const ERG_NICHT_UEBERNOMMEN: i32 = -4;
pub const ERG_UNBEKANNT: i32 = -5;
pub const ERG_FREMD: i32 = -6;
pub const ERG_VERFALLEN: i32 = -8;
pub const ERG_FEHLER: i32 = -9;
pub const ERG_EINHEIT_WEG: i32 = -10;
pub const ERG_WIRKT_NICHT: i32 = -11;

/// Ein Auftrag: Laufen nach (a, b) oder Angriff auf Einheit/Gebaeude a
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, PartialOrd, Ord)]
pub struct Auftrag {
    pub art: i32,
    pub a: i32,
    pub b: i32,
}

#[derive(Debug, PartialEq, Eq)]
pub enum Annahme {
    Angenommen,
    /// derselbe Auftrag laeuft schon und die Einheit ist nicht untaetig - kein Dauer-Neubefehl
    Doppelt,
    /// die Einheit ist dem Kern nicht uebergeben - ein Schreiber je Einheit
    NichtUebernommen,
    UnbekannteArt,
    /// die Einheit gehoert einem anderen Auftraggeber
    Fremd,
    /// die Einheit ist an einen Reflex verliehen - der Auftrag gilt, sobald sie zurueck ist
    Geparkt,
    /// die Frist war schon beim Eintreffen vorbei
    Verfallen,
}

impl Annahme {
    /// Der Wert fuer das Ergebnisfeld im Auftragsring
    pub fn ergebnis(&self) -> i32 {
        match self {
            Annahme::Angenommen => ERG_ANGENOMMEN,
            Annahme::Doppelt => ERG_DOPPELT,
            Annahme::NichtUebernommen => ERG_NICHT_UEBERNOMMEN,
            Annahme::UnbekannteArt => ERG_UNBEKANNT,
            Annahme::Fremd => ERG_FREMD,
            Annahme::Geparkt => ERG_GEPARKT,
            Annahme::Verfallen => ERG_VERFALLEN,
        }
    }
}

/// Wie dringend ein Auftrag ist und von wem er kommt. vorrang 0 = nach Art (Angriff oder Laufen), frist 0 = ohne Frist,
/// auftraggeber 0 = die alte Schnittstelle ohne Besitzer.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub struct Anspruch {
    pub vorrang: i32,
    pub frist: i32,
    pub auftraggeber: i32,
    pub ring: Option<u32>,
}

fn vorrang_von(a: Auftrag, an: Anspruch) -> i32 {
    match (an.vorrang, a.art) {
        (0, LAUF) => VORRANG_LAUFEN,
        (0, _) => VORRANG_ANGRIFF,
        (v, _) => v,
    }
}

#[derive(Default)]
struct Offen {
    /// Einheit -> (Frist, Nummer im Auftragsring)
    einheiten: BTreeMap<i32, (i32, Option<u32>)>,
    /// laufende Nummer des aeltesten Eintrags: bei gleicher Dringlichkeit geht der aeltere vor
    eingang: u64,
}

impl Offen {
    fn frist(&self) -> i32 {
        self.einheiten.values().map(|e| e.0).filter(|f| *f != 0).min().unwrap_or(i32::MAX)
    }
}

/// Ein Reflex hat die Einheit bis zum Takt `bis`; danach kommt `zurueck` wieder an die Reihe.
struct Leihe {
    bis: i32,
    zurueck: Option<(Auftrag, Anspruch)>,
}

/// Der Gruppenbefehl dieses Takts
#[derive(Debug, PartialEq, Eq)]
pub struct Abgabe {
    pub vorrang: i32,
    pub auftrag: Auftrag,
    pub einheiten: Vec<i32>,
    /// (Einheit, Nummer im Auftragsring) der Auftraege, die aus dem Ring kamen
    pub ringe: Vec<(i32, u32)>,
}

/// Was der Kern von einer Einheit sieht, um die Wirkung eines Befehls zu pruefen
#[derive(Clone, Copy)]
pub struct Blick {
    pub gruppe: i32,
    pub zieleinheit: i32,
    pub zielgebaeude: i32,
    /// S123 (13.11.2026): beim Gebaeudeangriff traegt das Spiel das Ziel im Gruppenblock ein (Trupp +0x2D0); das Feld der
    /// Einheit (+0x336) blieb in 3 von 3 Versuchen 0 - ohne dieses Feld hiess jeder Gebaeudeangriff "wirkt nicht".
    pub gruppenziel: i32,
}

struct Wirkung {
    ring: u32,
    nr: i32,
    auftrag: Auftrag,
    gruppe: i32,
    takt: i32,
}

#[derive(Default)]
pub struct Buch {
    /// uebergebene Einheiten -> Auftraggeber (0 = keiner benannt)
    pub eigene: BTreeMap<i32, i32>,
    letzter: HashMap<i32, Auftrag>,
    offen: BTreeMap<(i32, Auftrag), Offen>,
    leihe: HashMap<i32, Leihe>,
    wirkung: Vec<Wirkung>,
    zaehler: u64,
    /// Ring-Nummern von Auftraegen, die verfallen oder ersetzt sind - der Aufrufer meldet sie und leert die Liste
    pub verfallen: Vec<u32>,
    /// (Gruppe, Einheiten, Takt) des zuletzt abgesetzten Gruppenbefehls
    pub warten: Option<(i32, Vec<i32>, i32)>,
    /// S155: Einheit -> Laufauftrag, den der Kern durchsetzt (LAUF_DURCHSETZEN)
    durchsetzen: BTreeMap<i32, Auftrag>,
    /// S155: so oft hat der Kern einen Laufauftrag wegen eines Kampfes neu in die Schlange gelegt
    pub durchgesetzt: u64,
    /// S155: Einheit -> Gegner, gegen den der Kampf gewollt ist (GEGNER_ERLAUBT)
    erlaubt: BTreeMap<i32, i32>,
    /// S155: Einheit -> (Takt, seit dem sie gegen einen anderen kaempft, so oft kam ihr Laufauftrag seither neu)
    im_kampf: BTreeMap<i32, (i32, u32)>,
    /// S159: Einheit -> ihre Wegpunktkette
    ketten: BTreeMap<i32, Kette>,
    /// S159: so oft gab der Kern den naechsten Schritt einer Kette
    pub kette_schritte: u64,
    /// Daniel 23:07: Einheit -> (Gebaeude, das sie angreift, Auftrag aufs Folgeziel)
    folge: BTreeMap<i32, (i32, Auftrag)>,
    /// so oft gab der Kern ein Folgeziel im Takt der Zerstoerung
    pub folge_schritte: u64,
    /// Kern 39: Einheit -> (Angriffsauftrag, den der Kern wiederholt, Takt der letzten Wiederholung oder der Annahme)
    angriff_durch: BTreeMap<i32, (Auftrag, i32)>,
    /// Kern 39: so oft hat der Kern einen Angriff wiederholt
    pub angriff_wiederholt: u64,
}

/// Kern 39: eine Wiederholung des Angriffs - fuer das Protokoll
#[derive(Debug, PartialEq)]
pub struct Wiederholt {
    pub nr: i32,
    pub ziel: i32,
    pub zustand: i32,
    pub gegner: i32,
}

/// S159: der jetzige Wegpunkt einer Einheit, ob er durchgesetzt wird, und was danach kommt
struct Kette {
    jetzt: (i32, i32),
    durch: bool,
    rest: std::collections::VecDeque<Auftrag>,
}

/// S159: ein Schritt, den der Kern in einer Kette gab - fuer das Protokoll
#[derive(Debug, PartialEq)]
pub struct Weiter {
    pub nr: i32,
    pub von: (i32, i32),
    pub nach: Auftrag,
    pub rest: usize,
}

/// S155: was durchsetzen_pruefen in einem Takt sah - fuer das Protokoll
#[derive(Debug, PartialEq)]
pub enum Durchsetzen {
    /// die Einheit kaempft gegen einen anderen als den erlaubten Gegner: ihr Laufauftrag liegt ab jetzt jeden Takt wieder in der Schlange
    Beginn { nr: i32, gegner: i32, auftrag: Auftrag },
    /// sie kaempft nicht mehr gegen einen anderen - nach so vielen Takten, ihr Laufauftrag kam so oft neu in die Schlange
    Ende { nr: i32, takte: i32, mal: u32 },
}

impl Buch {
    pub fn uebernehmen(&mut self, nr: i32) {
        self.eigene.entry(nr).or_insert(0);
    }

    /// Uebergibt die Einheit an einen benannten Auftraggeber. false, wenn sie schon einem anderen gehoert.
    pub fn uebernehmen_fuer(&mut self, nr: i32, wer: i32) -> bool {
        let b = self.eigene.entry(nr).or_insert(wer);
        if *b == 0 {
            *b = wer;
        }
        wer == 0 || *b == wer
    }

    pub fn freigeben(&mut self, nr: i32) {
        self.eigene.remove(&nr);
        self.letzter.remove(&nr);
        self.durchsetzen.remove(&nr);
        self.erlaubt.remove(&nr);
        self.ketten.remove(&nr);
        self.folge.remove(&nr);
        self.wirkung.retain(|w| w.nr != nr);
        if let Some((_, an)) = self.aus_offen_nehmen(nr) {
            self.verfallen.extend(an.ring);
        }
        if let Some(l) = self.leihe.remove(&nr) {
            self.verfallen.extend(l.zurueck.and_then(|(_, an)| an.ring));
        }
    }

    /// Nimmt den offenen Auftrag der Einheit heraus (eine Einheit hat hoechstens einen).
    fn aus_offen_nehmen(&mut self, nr: i32) -> Option<(Auftrag, Anspruch)> {
        let mut raus = None;
        for ((vorrang, a), o) in self.offen.iter_mut() {
            if let Some((frist, ring)) = o.einheiten.remove(&nr) {
                raus = Some((*a, Anspruch { vorrang: *vorrang, frist, auftraggeber: 0, ring }));
                break;
            }
        }
        self.offen.retain(|_, o| !o.einheiten.is_empty());
        raus
    }

    fn einreihen(&mut self, nr: i32, a: Auftrag, an: Anspruch) {
        let schluessel = (vorrang_von(a, an), a);
        self.zaehler += 1;
        let zaehler = self.zaehler;
        let o = self.offen.entry(schluessel).or_insert_with(|| Offen { eingang: zaehler, ..Offen::default() });
        o.einheiten.insert(nr, (an.frist, an.ring));
    }

    /// Tut die Einheit (Zustand) NICHT, was der Auftrag art will? Dann ist derselbe Auftrag noch einmal kein Dauer-Neubefehl, sondern noetig.
    /// #362 (Daniel 16.11.2026 19:03 "das wichtigste ist dass daraus eine aktion an den code folgt"): untaetig hiess nur Zustand 0 oder 1 -
    /// Speertraeger stehen aber im Zustand 2 (Probe 7 und 8: 27 bzw. 35 Stand-Runden in 2, 1 bzw. 2 in 1). Ihr wiederholter Gebaeudeangriff
    /// kam als Doppelt zurueck, sie standen 25 bis 69 % der Zeit am Zielgebaeude ohne zu schlagen (Assassinen, Zustand 1: 0 bis 12 %).
    /// Ein Gebaeudeangriff gilt darum als doppelt nur, solange die Einheit laeuft oder schon aufs Gebaeude schlaegt; alles andere wie vorher.
    pub fn untaetig(zustand: i32, art: i32) -> bool {
        if art == ANGRIFF_GEBAEUDE {
            !matches!(zustand, LAEUFT | KAMPF_GEBAEUDE)
        } else {
            matches!(zustand, 0 | 1)
        }
    }

    pub fn auftrag(&mut self, nr: i32, a: Auftrag, untaetig: bool) -> Annahme {
        self.auftrag_mit(nr, a, untaetig, Anspruch::default(), i32::MIN)
    }

    /// Nimmt einen Auftrag an. Ein neuer Auftrag ersetzt den offenen derselben Einheit; ein Reflex leiht sich die Einheit,
    /// waehrend der Leihe wartet jeder andere Auftrag und kommt danach an die Reihe.
    pub fn auftrag_mit(&mut self, nr: i32, a: Auftrag, untaetig: bool, an: Anspruch, tick: i32) -> Annahme {
        let durch = a.art == LAUF_DURCHSETZEN;
        let angriff_durch = a.art == ANGRIFF_DURCHSETZEN;
        let a = if durch {
            Auftrag { art: LAUF, ..a }
        } else if angriff_durch {
            Auftrag { art: ANGRIFF_EINHEIT, ..a }
        } else {
            a
        };
        if ![LAUF, ANGRIFF_EINHEIT, ANGRIFF_GEBAEUDE].contains(&a.art) {
            return Annahme::UnbekannteArt;
        }
        let Some(&besitzer) = self.eigene.get(&nr) else {
            return Annahme::NichtUebernommen;
        };
        let reflex = vorrang_von(a, an) == VORRANG_REFLEX;
        if !reflex && besitzer != 0 && an.auftraggeber != 0 && an.auftraggeber != besitzer {
            return Annahme::Fremd;
        }
        if an.frist != 0 && an.frist < tick {
            return Annahme::Verfallen;
        }
        if durch {
            self.durchsetzen.insert(nr, a);
        } else if !reflex {
            self.durchsetzen.remove(&nr);
        }
        // Kern 39: ein wiederholter Angriff - jeder andere (nicht geliehene) Auftrag beendet das Wiederholen
        if angriff_durch {
            self.angriff_durch.insert(nr, (a, tick));
        } else if !reflex {
            self.angriff_durch.remove(&nr);
        }
        if !reflex {
            // S159: ein Laufauftrag beginnt eine neue Kette (auch wenn er doppelt ist - die Wegpunkte danach kommen neu), ein Angriff endet sie
            if a.art == LAUF {
                self.ketten.insert(nr, Kette { jetzt: (a.a, a.b), durch, rest: Default::default() });
            } else {
                self.ketten.remove(&nr);
            }
            // Daniel 23:07: ein anderer Auftrag loescht das Folgeziel - der Angriff auf dasselbe Gebaeude nicht
            if !(a.art == ANGRIFF_GEBAEUDE && self.folge.get(&nr).is_some_and(|f| f.0 == a.a)) {
                self.folge.remove(&nr);
            }
        }
        if self.letzter.get(&nr) == Some(&a) && !untaetig {
            return Annahme::Doppelt;
        }
        if reflex {
            let bisher = self.aus_offen_nehmen(nr);
            let alt = bisher.or_else(|| self.letzter.get(&nr).map(|x| (*x, Anspruch::default())));
            let bis = if an.frist != 0 { an.frist } else { tick.saturating_add(LEIHE_TAKTE) };
            let l = self.leihe.entry(nr).or_insert(Leihe { bis, zurueck: alt });
            l.bis = l.bis.max(bis);
        } else {
            if let Some(l) = self.leihe.get_mut(&nr) {
                let alt = l.zurueck.replace((a, an));
                self.verfallen.extend(alt.and_then(|(_, x)| x.ring));
                return Annahme::Geparkt;
            }
            if let Some((_, alt)) = self.aus_offen_nehmen(nr) {
                self.verfallen.extend(alt.ring);
            }
        }
        self.einreihen(nr, a, an);
        Annahme::Angenommen
    }

    /// Leihen, deren Zeit um ist, geben ihre Einheit zurueck; abgelaufene Auftraege verfallen.
    fn aufraeumen(&mut self, tick: i32) {
        let mut fertig: Vec<i32> = self.leihe.iter().filter(|(_, l)| l.bis <= tick).map(|(nr, _)| *nr).collect();
        fertig.sort_unstable();
        for nr in fertig {
            let reflex_offen = self.offen.iter().any(|((v, _), o)| *v == VORRANG_REFLEX && o.einheiten.contains_key(&nr));
            if reflex_offen {
                continue;
            }
            if let Some((a, an)) = self.leihe.remove(&nr).and_then(|l| l.zurueck) {
                self.einreihen(nr, a, an);
            }
        }
        let verfallen = &mut self.verfallen;
        for o in self.offen.values_mut() {
            o.einheiten.retain(|_, (frist, ring)| {
                let lebt = *frist == 0 || *frist >= tick;
                if !lebt {
                    verfallen.extend(*ring);
                }
                lebt
            });
        }
        self.offen.retain(|_, o| !o.einheiten.is_empty());
    }

    /// Der Gruppenbefehl dieses Takts: zuerst der hoechste Vorrang, dann die frueheste Frist, dann der aelteste Auftrag.
    pub fn naechster_mit(&mut self, tick: i32) -> Option<Abgabe> {
        self.aufraeumen(tick);
        let schluessel = *self.offen.iter().min_by_key(|((v, _), o)| (*v, o.frist(), o.eingang))?.0;
        let o = self.offen.remove(&schluessel)?;
        Some(Abgabe {
            vorrang: schluessel.0,
            auftrag: schluessel.1,
            einheiten: o.einheiten.keys().copied().collect(),
            ringe: o.einheiten.iter().filter_map(|(nr, (_, r))| r.map(|r| (*nr, r))).collect(),
        })
    }

    /// Wie naechster_mit, fuer Aufrufer ohne Takt und ohne Ring
    pub fn naechster(&mut self) -> Option<(Auftrag, Vec<i32>)> {
        self.naechster_mit(i32::MIN).map(|x| (x.auftrag, x.einheiten))
    }

    pub fn abgesetzt(&mut self, a: Auftrag, einheiten: &[i32], gruppe: i32, tick: i32) {
        for &nr in einheiten {
            self.letzter.insert(nr, a);
        }
        self.warten = Some((gruppe, einheiten.to_vec(), tick));
    }

    /// Merkt sich, an welchen Einheiten die Wirkung des abgesetzten Befehls zu pruefen ist.
    pub fn wirkung_beobachten(&mut self, abgabe: &Abgabe, gewaehlt: &[i32], gruppe: i32, tick: i32) {
        for &(nr, ring) in &abgabe.ringe {
            if gewaehlt.contains(&nr) {
                self.wirkung.push(Wirkung { ring, nr, auftrag: abgabe.auftrag, gruppe, takt: tick });
            }
        }
    }

    /// (Ring-Nummer, Ergebnis) aller Befehle, deren Wirkung jetzt feststeht: Die Einheit steht in der neuen Gruppe und hat
    /// beim Angriff ihr Ziel eingetragen, sie lebt nicht mehr, oder nach WIRK_TAKTE ist nichts zu sehen.
    pub fn wirkung_pruefen(&mut self, tick: i32, sieh: impl Fn(i32) -> Option<Blick>) -> Vec<(u32, i32)> {
        let mut fertig = Vec::new();
        self.wirkung.retain(|w| {
            let urteil = match sieh(w.nr) {
                None => Some(ERG_EINHEIT_WEG),
                Some(b) => {
                    let ziel = match w.auftrag.art {
                        ANGRIFF_EINHEIT => b.zieleinheit == w.auftrag.a,
                        ANGRIFF_GEBAEUDE => b.zielgebaeude == w.auftrag.a || b.gruppenziel == w.auftrag.a,
                        _ => true,
                    };
                    if b.gruppe == w.gruppe && ziel {
                        Some(ERG_WIRKT)
                    } else if tick - w.takt > WIRK_TAKTE {
                        Some(ERG_WIRKT_NICHT)
                    } else {
                        None
                    }
                }
            };
            if let Some(e) = urteil {
                fertig.push((w.ring, e));
            }
            urteil.is_none()
        });
        fertig
    }

    /// S3: (Einheit, Laufziel) aller zuletzt abgesetzten Laufauftraege von Einheiten, die der Kern noch fuehrt
    pub fn lauf_ziele(&self) -> Vec<(i32, (i32, i32))> {
        let mut v: Vec<_> = self.letzter.iter()
            .filter(|(nr, a)| a.art == LAUF && self.eigene.contains_key(*nr))
            .map(|(nr, a)| (*nr, (a.a, a.b)))
            .collect();
        v.sort();
        v
    }

    /// S159: haengt an die Kette der Einheit einen Wegpunkt oder den Angriff am Ende. Ergebnis fuer den Ring; ohne Kette (kein Laufauftrag
    /// vorher) verfaellt der Eintrag. Kern 54 (Probe 53): gehoert die Einheit einem anderen Auftraggeber, ist der Eintrag fremd - die
    /// Wegfuehrung (4) haengte ihre Wegpunkte an die Kette der Gruppe (5), deren Laufauftrag sie nicht bekommen hatte; am Sammelpunkt liefen
    /// 212 und 214 dann ihren Rest nach (190, 354).
    pub fn anhaengen(&mut self, nr: i32, art: i32, a: i32, b: i32, wer: i32) -> i32 {
        let auftrag = match art {
            WEGPUNKT => Auftrag { art: LAUF, a, b },
            DANACH_EINHEIT => Auftrag { art: ANGRIFF_EINHEIT, a, b: 0 },
            DANACH_GEBAEUDE => Auftrag { art: ANGRIFF_GEBAEUDE, a, b: 0 },
            _ => return ERG_UNBEKANNT,
        };
        let Some(&besitzer) = self.eigene.get(&nr) else {
            return ERG_NICHT_UEBERNOMMEN;
        };
        if besitzer != 0 && wer != 0 && besitzer != wer {
            return ERG_FREMD;
        }
        match self.ketten.get_mut(&nr) {
            Some(k) => {
                k.rest.push_back(auftrag);
                ERG_ANGENOMMEN
            }
            None => ERG_VERFALLEN,
        }
    }

    /// S159: Steht eine Einheit hoechstens AM_LAUFZIEL Felder vor ihrem jetzigen Wegpunkt und hat ihre Kette einen naechsten Schritt, kommt er
    /// in diesem Takt in die Schlange (ein Laufauftrag bleibt durchgesetzt, wenn der erste es war). ort(nr): Feld der Einheit, None wenn weg.
    pub fn ketten_weiter(&mut self, ort: impl Fn(i32) -> Option<(i32, i32)>) -> Vec<Weiter> {
        let mut aus = Vec::new();
        let nummern: Vec<i32> = self.ketten.keys().copied().collect();
        for nr in nummern {
            if !self.eigene.contains_key(&nr) || self.leihe.contains_key(&nr) {
                continue;
            }
            let Some(p) = ort(nr) else { continue };
            let Some(k) = self.ketten.get_mut(&nr) else { continue };
            if (p.0 - k.jetzt.0).abs().max((p.1 - k.jetzt.1).abs()) > AM_LAUFZIEL {
                continue;
            }
            let Some(naechster) = k.rest.pop_front() else { continue };
            let (von, rest, durch) = (k.jetzt, k.rest.len(), k.durch);
            if naechster.art == LAUF {
                k.jetzt = (naechster.a, naechster.b);
                if durch {
                    self.durchsetzen.insert(nr, naechster);
                }
            } else {
                self.ketten.remove(&nr);
                self.durchsetzen.remove(&nr);
            }
            if let Some((_, alt)) = self.aus_offen_nehmen(nr) {
                self.verfallen.extend(alt.ring);
            }
            self.einreihen(nr, naechster, Anspruch::default());
            self.kette_schritte += 1;
            aus.push(Weiter { nr, von, nach: naechster, rest });
        }
        aus
    }

    /// Daniel 23:07: setzt das Folgeziel der Einheit (FOLGE_GEBAEUDE / FOLGE_EINHEIT; jetzt = Gebaeude, das sie angreift; ziel 0 = keins).
    /// Ergebnis fuer den Ring.
    pub fn folge_setzen(&mut self, nr: i32, art: i32, jetzt: i32, ziel: i32) -> i32 {
        let auftrag = match art {
            FOLGE_GEBAEUDE => Auftrag { art: ANGRIFF_GEBAEUDE, a: ziel, b: 0 },
            FOLGE_EINHEIT => Auftrag { art: ANGRIFF_EINHEIT, a: ziel, b: 0 },
            _ => return ERG_UNBEKANNT,
        };
        if !self.eigene.contains_key(&nr) {
            return ERG_NICHT_UEBERNOMMEN;
        }
        if ziel == 0 {
            self.folge.remove(&nr);
        } else {
            self.folge.insert(nr, (jetzt, auftrag));
        }
        ERG_ANGENOMMEN
    }

    /// Daniel 23:07: Steht das Gebaeude einer Einheit mit Folgeziel nicht mehr (steht(g) == false), kommt der Angriff aufs Folgeziel in diesem
    /// Takt in die Schlange - wenn das Folgeziel noch da ist (Gebaeude: steht, Einheit: lebt) und die Einheit lebt. Eine laufende Wegkette
    /// endet damit. Gibt (Einheit, gefallenes Gebaeude, Folgeauftrag) je gegebenem Schritt.
    pub fn folge_weiter(&mut self, steht: impl Fn(i32) -> bool, lebt: impl Fn(i32) -> bool) -> Vec<(i32, i32, Auftrag)> {
        let mut aus = Vec::new();
        let nummern: Vec<i32> = self.folge.keys().copied().collect();
        for nr in nummern {
            if !self.eigene.contains_key(&nr) || !lebt(nr) {
                self.folge.remove(&nr);
                continue;
            }
            if self.leihe.contains_key(&nr) {
                continue;
            }
            let Some(&(jetzt, f)) = self.folge.get(&nr) else { continue };
            if steht(jetzt) {
                continue;
            }
            self.folge.remove(&nr);
            let da = if f.art == ANGRIFF_GEBAEUDE { steht(f.a) } else { lebt(f.a) };
            if !da {
                continue;
            }
            self.ketten.remove(&nr);
            self.durchsetzen.remove(&nr);
            if let Some((_, alt)) = self.aus_offen_nehmen(nr) {
                self.verfallen.extend(alt.ring);
            }
            self.einreihen(nr, f, Anspruch::default());
            self.folge_schritte += 1;
            aus.push((nr, jetzt, f));
        }
        aus
    }

    /// S155: GEGNER_ERLAUBT - gegen diesen Gegner (0 = keiner) setzt der Kern den Laufauftrag der Einheit nicht durch. Ergebnis fuer den Ring.
    pub fn erlauben(&mut self, nr: i32, gegner: i32) -> i32 {
        if !self.eigene.contains_key(&nr) {
            return ERG_NICHT_UEBERNOMMEN;
        }
        if gegner == 0 {
            self.erlaubt.remove(&nr);
        } else {
            self.erlaubt.insert(nr, gegner);
        }
        ERG_ANGENOMMEN
    }

    /// S155: Einheiten mit einem durchzusetzenden Laufauftrag, die gerade gegen einen anderen als den erlaubten Gegner kaempfen, bekommen
    /// ihn neu in die Schlange - ausser er liegt dort schon oder ein Reflex hat die Einheit geliehen, oder sie steht hoechstens AM_LAUFZIEL
    /// Felder vom Laufziel (S156). gegner(nr): Some(([nahziel, zieleinheit], (x, y))) im Kampf gegen eine Einheit (Zustand KAMPF_EINHEIT),
    /// sonst None.
    pub fn durchsetzen_pruefen(&mut self, tick: i32, gegner: impl Fn(i32) -> Option<([i32; 2], (i32, i32))>) -> Vec<Durchsetzen> {
        let mut aus = Vec::new();
        let liste: Vec<(i32, Auftrag)> = self.durchsetzen.iter().map(|(n, a)| (*n, *a)).collect();
        for (nr, a) in liste {
            let erlaubt = self.erlaubt.get(&nr).copied();
            // der Gegner im Nahkampf (nahziel), sonst das Ziel der Einheit (zieleinheit) - wie nahkampf._bekaempft
            let fremd = self.eigene.contains_key(&nr)
                .then(|| gegner(nr))
                .flatten()
                .filter(|(_, (x, y))| (x - a.a).abs().max((y - a.b).abs()) > AM_LAUFZIEL)
                .map(|(g, _)| if g[0] != 0 { g[0] } else { g[1] })
                .filter(|g| erlaubt.is_none_or(|e| e != *g));
            let Some(g) = fremd else {
                if let Some((seit, mal)) = self.im_kampf.remove(&nr) {
                    aus.push(Durchsetzen::Ende { nr, takte: tick - seit, mal });
                }
                continue;
            };
            if !self.im_kampf.contains_key(&nr) {
                self.im_kampf.insert(nr, (tick, 0));
                aus.push(Durchsetzen::Beginn { nr, gegner: g, auftrag: a });
            }
            let wartet = self.offen.values().any(|o| o.einheiten.contains_key(&nr)) || self.leihe.contains_key(&nr);
            if wartet {
                continue;
            }
            self.einreihen(nr, a, Anspruch::default());
            self.durchgesetzt += 1;
            if let Some(k) = self.im_kampf.get_mut(&nr) {
                k.1 += 1;
            }
        }
        // ein gewoehnlicher Auftrag (Angriff, Freigabe) beendete das Durchsetzen
        let vorbei: Vec<i32> = self.im_kampf.keys().filter(|nr| !self.durchsetzen.contains_key(nr)).copied().collect();
        for nr in vorbei {
            if let Some((seit, mal)) = self.im_kampf.remove(&nr) {
                aus.push(Durchsetzen::Ende { nr, takte: tick - seit, mal });
            }
        }
        aus
    }

    /// Kern 39: Einheiten mit einem wiederholten Angriff, die nicht laufen und nicht gegen das Ziel kaempfen, bekommen ihn neu in die
    /// Schlange - hoechstens alle ANGRIFF_WIEDERHOLEN Takte, und nicht, solange er dort noch liegt oder ein Reflex die Einheit geliehen hat.
    /// zustand(nr): Some((Zustand, nahziel, zieleinheit)), None = Einheit weg; lebt(ziel): lebt das Ziel noch?
    pub fn angriff_wiederholen(&mut self, tick: i32, zustand: impl Fn(i32) -> Option<(i32, i32, i32)>, lebt: impl Fn(i32) -> bool)
                               -> Vec<Wiederholt> {
        let mut aus = Vec::new();
        let liste: Vec<(i32, Auftrag, i32)> = self.angriff_durch.iter().map(|(n, (a, t))| (*n, *a, *t)).collect();
        for (nr, a, letzt) in liste {
            let z = zustand(nr);
            if !self.eigene.contains_key(&nr) || z.is_none() || !lebt(a.a) {
                self.angriff_durch.remove(&nr);
                continue;
            }
            let (zu, nahziel, zieleinheit) = z.unwrap_or_default();
            if zu == LAEUFT || (zu == KAMPF_EINHEIT && (nahziel == a.a || zieleinheit == a.a)) || tick - letzt < ANGRIFF_WIEDERHOLEN {
                continue;
            }
            let wartet = self.offen.values().any(|o| o.einheiten.contains_key(&nr)) || self.leihe.contains_key(&nr);
            if wartet {
                continue;
            }
            self.einreihen(nr, a, Anspruch::default());
            self.angriff_durch.insert(nr, (a, tick));
            self.angriff_wiederholt += 1;
            aus.push(Wiederholt { nr, ziel: a.a, zustand: zu, gegner: if nahziel > 0 { nahziel } else { zieleinheit } });
        }
        aus
    }

    pub fn offen_zahl(&self) -> usize {
        self.offen.values().map(|o| o.einheiten.len()).sum()
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Spielspeicher und Befehlsweg (nur im Spiel)

const GSS: usize = 0x0191_D768;
const PARAM: usize = GSS + 0x7A850;
const QUEUE_COMMAND: usize = 0x0048_9100;
const EINTRAG_NR: usize = GSS + 0x2D824;
const EINTRAEGE: usize = GSS + 0x3C67C;
const EINTRAG_GROESSE: usize = 0x4F8;
const ABSENDER_STELLE: usize = 0x0048_9387;
const ABSENDER_KENNUNG: u32 = 0x5341_4D00;
const SLOT_ICH: usize = 0x01A2_75DC;
const UNITS_STATE: usize = 0x0138_7F38;
const UNITS: usize = 0x0138_854C;
const UNIT_GROESSE: usize = 1168;
const AUSWAHL: usize = UNITS_STATE + 116;
const AUSWAHL_WORTE: usize = 100;
const GRUPPEN: usize = 0x0166_7F78 + 40;
const GRUPPE_GROESSE: usize = 0x334;
const GRUPPE_LETZTE: i32 = 1249;
const GEBAEUDE: usize = 0x00F9_8520;
const G_SCHRITT: usize = 0x32C;

// thiscall gibt es nur auf 32 Bit (das Spiel); auf dem Testrechner wird nie gerufen, nur uebersetzt (B-157)
#[cfg(target_arch = "x86")]
type QueueCommand = unsafe extern "thiscall" fn(this: usize, nr: i32) -> i32;
#[cfg(not(target_arch = "x86"))]
type QueueCommand = unsafe extern "C" fn(this: usize, nr: i32) -> i32;

unsafe fn lies<T: Copy>(a: usize) -> T {
    unsafe { std::ptr::read_volatile(a as *const T) }
}

unsafe fn schreib<T: Copy>(a: usize, v: T) {
    unsafe { std::ptr::write_volatile(a as *mut T, v) }
}

/// Ist der Absender-Umbau von logik.lua (B-94) eingebaut? Ohne ihn gingen Befehle an den Menschen.
pub fn absender_aktiv() -> bool {
    unsafe { lies::<u8>(ABSENDER_STELLE) == 0xE8 }
}

unsafe fn befehl_absetzen(nr: i32, werte: [i32; 6], platz: i32) -> Result<(), String> {
    unsafe {
        for (i, w) in werte.iter().enumerate() {
            schreib::<i32>(PARAM + 4 * i, *w);
        }
        let f: QueueCommand = std::mem::transmute::<usize, QueueCommand>(QUEUE_COMMAND);
        f(GSS, nr);
        let idx = lies::<i32>(EINTRAG_NR);
        if !(0..200).contains(&idx) {
            return Err(format!("Befehl {}: Eintragsnummer {} ausserhalb", nr, idx));
        }
        let e = EINTRAEGE + idx as usize * EINTRAG_GROESSE;
        let (art, zustand) = (lies::<u8>(e + 8), lies::<u8>(e + 9));
        if art != (nr & 0xFF) as u8 || zustand != 1 {
            return Err(format!("Befehl {}: Eintrag {} passt nicht (Art {}, Zustand {}) - nicht gestempelt", nr, idx, art, zustand));
        }
        schreib::<u32>(e + 4, ABSENDER_KENNUNG + platz as u32);
        Ok(())
    }
}

fn gruppe_frei() -> Option<i32> {
    // von 1 aufwaerts - logik.lua sucht von 1249 abwaerts; so greifen beide im selben Takt nie dieselbe Gruppe
    (1..=GRUPPE_LETZTE).find(|&g| unsafe { lies::<i16>(GRUPPEN + g as usize * GRUPPE_GROESSE + 24) } == 0)
}

/// Stehen alle noch lebenden Einheiten des letzten Gruppenbefehls in ihrer Gruppe (Einheit +728 tribeID)?
pub fn in_gruppe(gruppe: i32, einheiten: &[i32]) -> bool {
    einheiten.iter().all(|&nr| unsafe {
        let u = UNITS + nr as usize * UNIT_GROESSE;
        lies::<i16>(u + 0x8C) == 0 || lies::<i16>(u + 672) != 0 || lies::<i16>(u + 728) as i32 == gruppe
    })
}

/// Setzt einen Gruppenbefehl fuer `einheiten` (alle von Spieler `platz`) ab - wie angriff in logik.lua. Gibt die Gruppe zurueck.
pub fn absetzen(a: Auftrag, einheiten: &[i32], platz: i32) -> Result<(i32, Vec<i32>), String> {
    unsafe {
        let alt_ich = lies::<i32>(SLOT_ICH);
        schreib::<i32>(SLOT_ICH, platz);
        let mut alte_auswahl = [0i32; AUSWAHL_WORTE];
        for (k, w) in alte_auswahl.iter_mut().enumerate() {
            *w = lies::<i32>(AUSWAHL + 4 * k);
        }
        let ergebnis = absetzen_innen(a, einheiten, platz, &alte_auswahl);
        for (k, w) in alte_auswahl.iter().enumerate() {
            schreib::<i32>(AUSWAHL + 4 * k, *w);
        }
        schreib::<i32>(SLOT_ICH, alt_ich);
        ergebnis
    }
}

/// Takt-Bauer (#367, bauen.rs): a plain game command (28 build, 38 buy/sell) for player `platz`, sent the same way as a group order -
/// the active player slot is swapped for the call like in absetzen(), the entry is stamped with the sender (B-94).
pub fn spielbefehl(nr: i32, werte: [i32; 6], platz: i32) -> Result<(), String> {
    unsafe {
        let alt_ich = lies::<i32>(SLOT_ICH);
        schreib::<i32>(SLOT_ICH, platz);
        let r = befehl_absetzen(nr, werte, platz);
        schreib::<i32>(SLOT_ICH, alt_ich);
        r
    }
}

unsafe fn absetzen_innen(a: Auftrag, einheiten: &[i32], platz: i32, alte_auswahl: &[i32; AUSWAHL_WORTE])
                         -> Result<(i32, Vec<i32>), String> {
    unsafe {
        // Auswahlmarken aller eigenen Einheiten loeschen (logik.lua, gemessen 04.10.: sonst rutschen alte Einheiten in jede Gruppe)
        let max = lies::<i32>(UNITS_STATE).clamp(0, 2499);
        for i in 1..=max {
            let u = UNITS + i as usize * UNIT_GROESSE;
            if lies::<i16>(u + 0x96) as i32 == platz && lies::<i16>(u + 178) != 0 {
                schreib::<i16>(u + 178, 0);
                schreib::<i16>(u + 180, 0);
            }
        }
        for k in 0..AUSWAHL_WORTE {
            schreib::<i32>(AUSWAHL + 4 * k, 0);
        }
        let mut gewaehlt = Vec::new();
        for &nr in einheiten {
            let u = UNITS + nr as usize * UNIT_GROESSE;
            if nr > 0 && lies::<i16>(u + 0x96) as i32 == platz && lies::<i16>(u + 672) == 0 {
                let b = AUSWAHL + (nr as usize / 8);
                schreib::<u8>(b, lies::<u8>(b) | (1 << (nr % 8)));
                gewaehlt.push(nr);
            }
        }
        if gewaehlt.is_empty() {
            return Err("keine lebende Einheit des Spielers dabei".into());
        }
        let gruppe = gruppe_frei().ok_or("keine freie Gruppe")?;
        befehl_absetzen(16, [gruppe, 0, 0, 0, 0, 0], platz)?;
        // die Auswahl steckt jetzt im Eintrag (B-94) - dem Menschen seine sofort zurueck
        for (k, w) in alte_auswahl.iter().enumerate() {
            schreib::<i32>(AUSWAHL + 4 * k, *w);
        }
        match a.art {
            LAUF => befehl_absetzen(17, [gruppe, a.a, a.b, 0, 0, 0], platz)?,
            ANGRIFF_EINHEIT => {
                let uid = lies::<i32>(UNITS + a.a as usize * UNIT_GROESSE + 0x98);
                befehl_absetzen(36, [gruppe, 4, a.a, uid, 0, 0], platz)?
            }
            ANGRIFF_GEBAEUDE => {
                let uid = lies::<i32>(GEBAEUDE + a.a as usize * G_SCHRITT + 0xEC);
                befehl_absetzen(36, [gruppe, 9, a.a, uid, 0, 0], platz)?
            }
            _ => return Err(format!("unbekannte Art {}", a.art)),
        }
        Ok((gruppe, gewaehlt))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn kern39_angriff_wird_wiederholt_solange_die_einheit_nicht_gegen_das_ziel_kaempft() {
        let mut b = Buch::default();
        b.uebernehmen(5);
        let a = Auftrag { art: ANGRIFF_DURCHSETZEN, a: 3, b: 0 };
        assert_eq!(b.auftrag_mit(5, a, true, Anspruch::default(), 100), Annahme::Angenommen);
        let angriff = Auftrag { art: ANGRIFF_EINHEIT, a: 3, b: 0 };
        let x = b.naechster().unwrap();
        assert_eq!(x.0, angriff);
        b.abgesetzt(x.0, &x.1, 100, 1);
        let lebt = |_| true;
        let steht = |_| Some((1, 0, 0));
        assert_eq!(b.angriff_wiederholen(100 + ANGRIFF_WIEDERHOLEN - 1, steht, lebt), vec![]); // zu frueh
        assert_eq!(b.angriff_wiederholen(100 + ANGRIFF_WIEDERHOLEN, steht, lebt),
                   vec![Wiederholt { nr: 5, ziel: 3, zustand: 1, gegner: 0 }]);
        assert_eq!(b.naechster().unwrap().0, angriff);
        // kaempft gegen das Ziel: nichts; laeuft: nichts
        assert_eq!(b.angriff_wiederholen(200, |_| Some((KAMPF_EINHEIT, 3, 3)), lebt), vec![]);
        assert_eq!(b.angriff_wiederholen(200, |_| Some((LAEUFT, 0, 3)), lebt), vec![]);
        // kaempft gegen einen anderen (Leibwache 77): wieder auf das Ziel
        assert_eq!(b.angriff_wiederholen(200, |_| Some((KAMPF_EINHEIT, 77, 77)), lebt),
                   vec![Wiederholt { nr: 5, ziel: 3, zustand: KAMPF_EINHEIT, gegner: 77 }]);
        // liegt noch in der Schlange: nicht doppelt
        assert_eq!(b.angriff_wiederholen(300, steht, lebt), vec![]);
        assert_eq!(b.angriff_wiederholt, 2);
    }

    #[test]
    fn kern39_anderer_auftrag_oder_totes_ziel_beendet_das_wiederholen() {
        let mut b = Buch::default();
        b.uebernehmen(5);
        b.uebernehmen(6);
        b.auftrag_mit(5, Auftrag { art: ANGRIFF_DURCHSETZEN, a: 3, b: 0 }, true, Anspruch::default(), 0);
        b.auftrag_mit(6, Auftrag { art: ANGRIFF_DURCHSETZEN, a: 3, b: 0 }, true, Anspruch::default(), 0);
        b.naechster();
        b.auftrag_mit(5, Auftrag { art: LAUF, a: 50, b: 50 }, true, Anspruch::default(), 1);
        b.naechster();
        let steht = |_| Some((1, 0, 0));
        assert_eq!(b.angriff_wiederholen(100, steht, |_| true).iter().map(|w| w.nr).collect::<Vec<_>>(), vec![6]);
        b.naechster();
        assert_eq!(b.angriff_wiederholen(200, steht, |_| false), vec![]); // Ziel tot
        assert_eq!(b.angriff_wiederholen(300, steht, |_| true), vec![]); // und bleibt vergessen
        // ein gewoehnlicher Angriff wiederholt sich nicht
        b.auftrag_mit(6, Auftrag { art: ANGRIFF_EINHEIT, a: 3, b: 0 }, true, Anspruch::default(), 301);
        b.naechster();
        assert_eq!(b.angriff_wiederholen(400, steht, |_| true), vec![]);
    }

    #[test]
    fn s155_ein_durchzusetzender_laufauftrag_kommt_bei_kampf_jeden_takt_neu_in_die_schlange() {
        let mut b = Buch::default();
        b.uebernehmen(5);
        let a = Auftrag { art: LAUF_DURCHSETZEN, a: 230, b: 70 };
        assert_eq!(b.auftrag_mit(5, a, true, Anspruch::default(), 0), Annahme::Angenommen);
        let x = b.naechster().unwrap();
        assert_eq!(x.0, Auftrag { art: LAUF, a: 230, b: 70 });
        b.abgesetzt(x.0, &x.1, 1, 1);
        let laeuft = |_| None;
        let kaempft = |_| Some(([365, 0], (100, 100)));
        assert_eq!(b.durchsetzen_pruefen(2, laeuft), vec![]); // sie laeuft: nichts
        let lauf = Auftrag { art: LAUF, a: 230, b: 70 };
        assert_eq!(b.durchsetzen_pruefen(3, kaempft), vec![Durchsetzen::Beginn { nr: 5, gegner: 365, auftrag: lauf }]);
        assert_eq!(b.durchsetzen_pruefen(4, kaempft), vec![]); // liegt schon in der Schlange
        assert_eq!(b.naechster().unwrap().0, lauf);
        assert_eq!(b.durchsetzen_pruefen(5, kaempft), vec![]); // naechster Takt: wieder hinein
        assert_eq!(b.naechster().unwrap().0, lauf);
        assert_eq!(b.durchsetzen_pruefen(6, laeuft), vec![Durchsetzen::Ende { nr: 5, takte: 3, mal: 2 }]);
        assert_eq!(b.durchgesetzt, 2);
        // ein gewoehnlicher Auftrag beendet das Durchsetzen
        assert_eq!(b.durchsetzen_pruefen(7, kaempft).len(), 1);
        b.auftrag_mit(5, Auftrag { art: ANGRIFF_EINHEIT, a: 365, b: 0 }, true, Anspruch::default(), 8);
        b.naechster();
        assert_eq!(b.durchsetzen_pruefen(8, kaempft), vec![Durchsetzen::Ende { nr: 5, takte: 1, mal: 1 }]);
        assert_eq!(b.durchsetzen_pruefen(9, kaempft), vec![]);
        assert_eq!(b.durchgesetzt, 3);
    }

    #[test]
    fn s155_gegen_den_erlaubten_gegner_setzt_der_kern_nichts_durch() {
        let mut b = Buch::default();
        assert_eq!(b.erlauben(5, 365), ERG_NICHT_UEBERNOMMEN);
        b.uebernehmen(5);
        assert_eq!(b.erlauben(5, 365), ERG_ANGENOMMEN);
        b.auftrag_mit(5, Auftrag { art: LAUF_DURCHSETZEN, a: 230, b: 70 }, true, Anspruch::default(), 0);
        let x = b.naechster().unwrap();
        b.abgesetzt(x.0, &x.1, 1, 1);
        // sie kaempft gegen ihr Ziel (im Feld nahziel oder zieleinheit): kein neuer Laufbefehl
        assert_eq!(b.durchsetzen_pruefen(2, |_| Some(([365, 0], (100, 100)))), vec![]);
        assert_eq!(b.durchsetzen_pruefen(3, |_| Some(([0, 365], (100, 100)))), vec![]);
        assert!(b.naechster().is_none());
        // gegen einen anderen: durchsetzen
        assert_eq!(b.durchsetzen_pruefen(4, |_| Some(([400, 365], (100, 100)))).len(), 1);
        assert!(b.naechster().is_some());
        // ohne erlaubten Gegner zaehlt jeder Kampf
        assert_eq!(b.erlauben(5, 0), ERG_ANGENOMMEN);
        assert_eq!(b.durchsetzen_pruefen(5, |_| Some(([365, 0], (100, 100)))), vec![]); // laeuft seit Takt 4 weiter
        assert!(b.naechster().is_some());
        // freigeben vergisst alles
        b.freigeben(5);
        assert_eq!(b.durchsetzen_pruefen(6, |_| Some(([400, 0], (100, 100)))), vec![Durchsetzen::Ende { nr: 5, takte: 2, mal: 2 }]);
    }

    #[test]
    fn kern54_fremder_auftraggeber_haengt_nichts_an_die_kette() {
        // Probe 53: die Gruppe (5) fuehrt 212 mit einer Kette zum Sammelpunkt, die Wegfuehrung (4) haengt ihre Wegpunkte an
        let mut b = Buch::default();
        assert!(b.uebernehmen_fuer(212, 5));
        b.auftrag_mit(212, Auftrag { art: LAUF, a: 174, b: 254 }, true, Anspruch { auftraggeber: 5, ..Default::default() }, 0);
        assert_eq!(b.anhaengen(212, WEGPUNKT, 190, 354, 4), ERG_FREMD);
        assert_eq!(b.anhaengen(212, DANACH_GEBAEUDE, 188, 0, 4), ERG_FREMD);
        assert_eq!(b.anhaengen(212, WEGPUNKT, 198, 278, 5), ERG_ANGENOMMEN);
        assert_eq!(b.anhaengen(212, WEGPUNKT, 200, 280, 0), ERG_ANGENOMMEN); // ohne Auftraggeber: die alte Schnittstelle
        let x = b.naechster().unwrap();
        b.abgesetzt(x.0, &x.1, 1, 1);
        let w = b.ketten_weiter(|_| Some((174, 254)));
        assert_eq!(w.len(), 1);
        assert_eq!(w[0].nach, Auftrag { art: LAUF, a: 198, b: 278 }, "am Sammelpunkt geht es mit der Kette der Gruppe weiter");
    }

    #[test]
    fn s159_der_kern_gibt_den_naechsten_wegpunkt_und_am_ende_den_angriff() {
        let mut b = Buch::default();
        assert_eq!(b.anhaengen(5, WEGPUNKT, 120, 100, 0), ERG_NICHT_UEBERNOMMEN);
        b.uebernehmen(5);
        assert_eq!(b.anhaengen(5, WEGPUNKT, 120, 100, 0), ERG_VERFALLEN); // ohne Laufauftrag keine Kette
        b.auftrag_mit(5, Auftrag { art: LAUF_DURCHSETZEN, a: 110, b: 100 }, true, Anspruch::default(), 0);
        assert_eq!(b.anhaengen(5, WEGPUNKT, 120, 100, 0), ERG_ANGENOMMEN);
        assert_eq!(b.anhaengen(5, DANACH_GEBAEUDE, 77, 0, 0), ERG_ANGENOMMEN);
        assert_eq!(b.anhaengen(5, 99, 0, 0, 0), ERG_UNBEKANNT);
        let x = b.naechster().unwrap();
        b.abgesetzt(x.0, &x.1, 1, 1);
        // unterwegs, 4 Felder vor dem Wegpunkt: nichts
        assert_eq!(b.ketten_weiter(|_| Some((106, 100))), vec![]);
        // 3 Felder davor: der naechste Wegpunkt, weiter durchgesetzt
        let lauf2 = Auftrag { art: LAUF, a: 120, b: 100 };
        assert_eq!(b.ketten_weiter(|_| Some((107, 100))), vec![Weiter { nr: 5, von: (110, 100), nach: lauf2, rest: 1 }]);
        assert_eq!(b.naechster().unwrap().0, lauf2);
        assert_eq!(b.durchsetzen_pruefen(3, |_| Some(([400, 0], (100, 100)))).len(), 1); // der neue Wegpunkt wird durchgesetzt
        b.naechster();
        // am zweiten Wegpunkt: der Angriff, das Durchsetzen endet
        let angriff = Auftrag { art: ANGRIFF_GEBAEUDE, a: 77, b: 0 };
        assert_eq!(b.ketten_weiter(|_| Some((119, 101))), vec![Weiter { nr: 5, von: (120, 100), nach: angriff, rest: 0 }]);
        assert_eq!(b.naechster().unwrap().0, angriff);
        assert!(b.ketten_weiter(|_| Some((119, 101))).is_empty());
        assert!(b.durchsetzen_pruefen(4, |_| Some(([400, 0], (130, 100)))).iter().all(|d| matches!(d, Durchsetzen::Ende { .. })));
        assert_eq!(b.kette_schritte, 2);
    }

    #[test]
    fn folgeziel_kommt_im_takt_der_zerstoerung() {
        // Daniel 15.11.2026 23:07: faellt das Gebaeude, geht es im selben Takt aufs Folgeziel
        let mut b = Buch::default();
        b.uebernehmen(5);
        b.auftrag_mit(5, Auftrag { art: ANGRIFF_GEBAEUDE, a: 77, b: 0 }, true, Anspruch::default(), 0);
        let _ = b.naechster_mit(0);
        assert_eq!(b.folge_setzen(5, FOLGE_GEBAEUDE, 77, 88), ERG_ANGENOMMEN);
        assert!(b.folge_weiter(|g| g == 77 || g == 88, |_| true).is_empty(), "77 steht noch");
        let w = b.folge_weiter(|g| g == 88, |_| true);
        assert_eq!(w, vec![(5, 77, Auftrag { art: ANGRIFF_GEBAEUDE, a: 88, b: 0 })]);
        let ab = b.naechster_mit(1).expect("Folgeauftrag in der Schlange");
        assert_eq!(ab.auftrag, Auftrag { art: ANGRIFF_GEBAEUDE, a: 88, b: 0 });
        assert_eq!(b.folge_schritte, 1);
        assert!(b.folge_weiter(|_| false, |_| true).is_empty(), "nur einmal");
    }

    #[test]
    fn folgeziel_faellt_weg_bei_neuem_auftrag_aber_nicht_beim_selben_angriff() {
        let mut b = Buch::default();
        b.uebernehmen(5);
        b.auftrag_mit(5, Auftrag { art: ANGRIFF_GEBAEUDE, a: 77, b: 0 }, true, Anspruch::default(), 0);
        b.folge_setzen(5, FOLGE_EINHEIT, 77, 400);
        b.auftrag_mit(5, Auftrag { art: ANGRIFF_GEBAEUDE, a: 77, b: 0 }, false, Anspruch::default(), 1); // derselbe Angriff
        assert_eq!(b.folge_weiter(|_| false, |_| true).len(), 1, "Folge-Einheit nach dem selben Angriff");
        b.folge_setzen(5, FOLGE_GEBAEUDE, 77, 88);
        b.auftrag_mit(5, Auftrag { art: LAUF, a: 10, b: 10 }, false, Anspruch::default(), 2); // anderer Auftrag
        assert!(b.folge_weiter(|_| false, |_| true).is_empty(), "anderer Auftrag loescht das Folgeziel");
        b.folge_setzen(5, FOLGE_GEBAEUDE, 77, 88);
        assert!(b.folge_weiter(|_| false, |_| true).is_empty(), "Folgeziel selbst schon weg: kein Befehl");
        b.folge_setzen(5, FOLGE_GEBAEUDE, 77, 88);
        assert!(b.folge_weiter(|g| g == 88, |e| e != 5).is_empty(), "Einheit tot: kein Befehl");
        assert_eq!(b.folge_setzen(6, FOLGE_GEBAEUDE, 1, 2), ERG_NICHT_UEBERNOMMEN);
        b.folge_setzen(5, FOLGE_GEBAEUDE, 77, 88);
        b.freigeben(5);
        b.uebernehmen(5);
        assert!(b.folge_weiter(|g| g == 88, |_| true).is_empty(), "freigeben vergisst das Folgeziel");
    }

    #[test]
    fn s159_ein_neuer_laufauftrag_beginnt_eine_neue_kette_ein_angriff_beendet_sie() {
        let mut b = Buch::default();
        b.uebernehmen(5);
        b.auftrag_mit(5, Auftrag { art: LAUF, a: 110, b: 100 }, true, Anspruch::default(), 0);
        b.anhaengen(5, WEGPUNKT, 120, 100, 0);
        b.auftrag_mit(5, Auftrag { art: LAUF, a: 110, b: 100 }, false, Anspruch::default(), 1); // doppelt - die Kette beginnt trotzdem neu
        assert_eq!(b.ketten_weiter(|_| Some((110, 100))), vec![]);
        b.anhaengen(5, WEGPUNKT, 130, 100, 0);
        b.auftrag_mit(5, Auftrag { art: ANGRIFF_EINHEIT, a: 365, b: 0 }, true, Anspruch::default(), 2);
        assert_eq!(b.anhaengen(5, WEGPUNKT, 140, 100, 0), ERG_VERFALLEN);
        assert!(b.ketten_weiter(|_| Some((110, 100))).is_empty());
        // freigeben vergisst die Kette
        b.auftrag_mit(5, Auftrag { art: LAUF, a: 110, b: 100 }, true, Anspruch::default(), 3);
        b.anhaengen(5, WEGPUNKT, 120, 100, 0);
        b.freigeben(5);
        b.uebernehmen(5);
        assert!(b.ketten_weiter(|_| Some((110, 100))).is_empty());
    }

    #[test]
    fn s156_am_laufziel_setzt_der_kern_nichts_durch() {
        let mut b = Buch::default();
        b.uebernehmen(5);
        b.auftrag_mit(5, Auftrag { art: LAUF_DURCHSETZEN, a: 230, b: 70 }, true, Anspruch::default(), 0);
        let x = b.naechster().unwrap();
        b.abgesetzt(x.0, &x.1, 1, 1);
        // 3 Felder vom Laufziel: angekommen, nichts durchzusetzen
        assert_eq!(b.durchsetzen_pruefen(2, |_| Some(([400, 0], (233, 67)))), vec![]);
        assert!(b.naechster().is_none());
        // 4 Felder: noch unterwegs
        assert_eq!(b.durchsetzen_pruefen(3, |_| Some(([400, 0], (234, 70)))).len(), 1);
        assert!(b.naechster().is_some());
        // erreicht sie das Laufziel im Kampf, endet das Durchsetzen
        assert_eq!(b.durchsetzen_pruefen(4, |_| Some(([400, 0], (230, 70)))), vec![Durchsetzen::Ende { nr: 5, takte: 1, mal: 1 }]);
    }

    const L1: Auftrag = Auftrag { art: LAUF, a: 100, b: 200 };
    const L2: Auftrag = Auftrag { art: LAUF, a: 110, b: 200 };

    #[test]
    fn nur_uebergebene_einheiten() {
        let mut b = Buch::default();
        assert_eq!(b.auftrag(5, L1, false), Annahme::NichtUebernommen);
        b.uebernehmen(5);
        assert_eq!(b.auftrag(5, L1, false), Annahme::Angenommen);
        b.freigeben(5);
        assert_eq!(b.offen_zahl(), 0);
        assert_eq!(b.auftrag(5, L1, false), Annahme::NichtUebernommen);
    }

    #[test]
    fn kein_dauer_neubefehl_ausser_untaetig() {
        let mut b = Buch::default();
        b.uebernehmen(5);
        b.auftrag(5, L1, false);
        let (a, e) = b.naechster().unwrap();
        b.abgesetzt(a, &e, 7, 1000);
        assert_eq!(b.auftrag(5, L1, false), Annahme::Doppelt);
        assert_eq!(b.auftrag(5, L1, true), Annahme::Angenommen);   // steht untaetig -> neu befehlen ist richtig
        assert_eq!(b.auftrag(5, L2, false), Annahme::Angenommen);  // neues Ziel
    }

    #[test]
    fn s362_gebaeudeangriff_an_einen_stehenden_speertraeger_ist_nicht_doppelt() {
        let g = Auftrag { art: ANGRIFF_GEBAEUDE, a: 19, b: 0 };
        let mut b = Buch::default();
        b.uebernehmen(5);
        b.auftrag(5, g, false);
        let (a, e) = b.naechster().unwrap();
        b.abgesetzt(a, &e, 7, 1000);
        // steht im Zustand 2 am Gebaeude (Speertraeger, Probe 8): derselbe Angriff muss noch einmal hinaus
        assert_eq!(b.auftrag(5, g, Buch::untaetig(2, ANGRIFF_GEBAEUDE)), Annahme::Angenommen);
        let (a, e) = b.naechster().unwrap();
        b.abgesetzt(a, &e, 7, 1001);
        // schlaegt schon (107) oder laeuft hin (101): doppelt wie vorher
        assert_eq!(b.auftrag(5, g, Buch::untaetig(107, ANGRIFF_GEBAEUDE)), Annahme::Doppelt);
        assert_eq!(b.auftrag(5, g, Buch::untaetig(101, ANGRIFF_GEBAEUDE)), Annahme::Doppelt);
        // Laufbefehle und Einheitenangriffe unveraendert: Zustand 2 ist dort nicht untaetig
        assert!(!Buch::untaetig(2, LAUF) && !Buch::untaetig(2, ANGRIFF_EINHEIT));
        assert!(Buch::untaetig(0, LAUF) && Buch::untaetig(1, ANGRIFF_EINHEIT));
    }

    #[test]
    fn gleiche_auftraege_werden_eine_gruppe() {
        let mut b = Buch::default();
        for nr in [3, 4, 5] {
            b.uebernehmen(nr);
        }
        b.auftrag(3, L1, false);
        b.auftrag(4, L1, false);
        b.auftrag(5, L2, false);
        b.auftrag(4, L2, false);   // 4 wechselt das Ziel -> nur noch in L2
        assert_eq!(b.naechster(), Some((L1, vec![3])));
        assert_eq!(b.naechster(), Some((L2, vec![4, 5])));
        assert_eq!(b.naechster(), None);
    }

    fn an(vorrang: i32, frist: i32, auftraggeber: i32, ring: u32) -> Anspruch {
        Anspruch { vorrang, frist, auftraggeber, ring: Some(ring) }
    }

    fn buch(einheiten: &[i32]) -> Buch {
        let mut b = Buch::default();
        for &nr in einheiten {
            b.uebernehmen(nr);
        }
        b
    }

    #[test]
    fn vorrang_entscheidet_nicht_die_reihenfolge_des_eingangs() {
        let mut b = buch(&[1, 2, 3, 4]);
        b.auftrag_mit(1, L1, false, an(VORRANG_ROUTINE, 0, 0, 1), 100);
        b.auftrag_mit(2, L2, false, an(VORRANG_ANGRIFF, 0, 0, 2), 100);
        b.auftrag_mit(3, Auftrag { art: LAUF, a: 7, b: 7 }, false, an(VORRANG_FLUCHT, 0, 0, 3), 100);
        b.auftrag_mit(4, Auftrag { art: LAUF, a: 8, b: 8 }, false, an(VORRANG_REFLEX, 150, 0, 4), 100);
        let reihe: Vec<i32> = std::iter::from_fn(|| b.naechster_mit(100)).map(|x| x.vorrang).collect();
        assert_eq!(reihe, [VORRANG_REFLEX, VORRANG_FLUCHT, VORRANG_ANGRIFF, VORRANG_ROUTINE]);
    }

    #[test]
    fn in_einer_klasse_erst_die_fruehste_frist_dann_der_aelteste() {
        let mut b = buch(&[1, 2, 3]);
        let z = |x| Auftrag { art: LAUF, a: x, b: 0 };
        b.auftrag_mit(1, z(1), false, an(VORRANG_FLUCHT, 0, 0, 1), 100);
        b.auftrag_mit(2, z(2), false, an(VORRANG_FLUCHT, 300, 0, 2), 100);
        b.auftrag_mit(3, z(3), false, an(VORRANG_FLUCHT, 200, 0, 3), 100);
        let reihe: Vec<i32> = std::iter::from_fn(|| b.naechster_mit(100)).map(|x| x.auftrag.a).collect();
        assert_eq!(reihe, [3, 2, 1]);
    }

    #[test]
    fn abgelaufene_auftraege_verfallen_und_werden_gemeldet() {
        let mut b = buch(&[1, 2]);
        b.auftrag_mit(1, L1, false, an(VORRANG_FLUCHT, 110, 0, 7), 100);
        b.auftrag_mit(2, L1, false, an(VORRANG_FLUCHT, 0, 0, 8), 100);
        let x = b.naechster_mit(111).unwrap();
        assert_eq!(x.einheiten, [2]);
        assert_eq!(b.verfallen, [7]);
        assert_eq!(b.auftrag_mit(1, L2, false, an(VORRANG_FLUCHT, 105, 0, 9), 111), Annahme::Verfallen);
    }

    #[test]
    fn gebuendelt_wird_nur_innerhalb_einer_klasse() {
        let mut b = buch(&[1, 2, 3]);
        b.auftrag_mit(1, L1, false, an(VORRANG_LAUFEN, 0, 0, 1), 100);
        b.auftrag_mit(2, L1, false, an(VORRANG_LAUFEN, 0, 0, 2), 100);
        b.auftrag_mit(3, L1, false, an(VORRANG_FLUCHT, 0, 0, 3), 100);
        let x = b.naechster_mit(100).unwrap();
        assert_eq!((x.vorrang, x.einheiten), (VORRANG_FLUCHT, vec![3]));
        let x = b.naechster_mit(100).unwrap();
        assert_eq!((x.vorrang, x.einheiten, x.ringe), (VORRANG_LAUFEN, vec![1, 2], vec![(1, 1), (2, 2)]));
    }

    #[test]
    fn fremde_einheit_wird_abgewiesen_der_reflex_darf() {
        let mut b = Buch::default();
        assert!(b.uebernehmen_fuer(1, 10));
        assert!(!b.uebernehmen_fuer(1, 20));
        assert_eq!(b.auftrag_mit(1, L1, false, an(VORRANG_LAUFEN, 0, 20, 1), 100), Annahme::Fremd);
        assert_eq!(b.auftrag_mit(1, L1, false, an(VORRANG_LAUFEN, 0, 10, 2), 100), Annahme::Angenommen);
        assert_eq!(b.auftrag_mit(1, L2, false, an(VORRANG_REFLEX, 150, 20, 3), 100), Annahme::Angenommen);
    }

    #[test]
    fn leihe_gibt_die_einheit_mit_dem_alten_auftrag_zurueck() {
        let mut b = buch(&[1]);
        b.auftrag_mit(1, L1, false, an(VORRANG_LAUFEN, 0, 0, 1), 100);
        let x = b.naechster_mit(100).unwrap();
        b.abgesetzt(x.auftrag, &x.einheiten, 5, 100);
        let weg = Auftrag { art: LAUF, a: 50, b: 50 };
        assert_eq!(b.auftrag_mit(1, weg, false, an(VORRANG_REFLEX, 130, 0, 2), 110), Annahme::Angenommen);
        let x = b.naechster_mit(110).unwrap();
        assert_eq!((x.auftrag, x.vorrang), (weg, VORRANG_REFLEX));
        b.abgesetzt(x.auftrag, &x.einheiten, 6, 110);
        assert_eq!(b.naechster_mit(129), None);
        let x = b.naechster_mit(130).unwrap();
        assert_eq!((x.auftrag, x.einheiten), (L1, vec![1]));
    }

    #[test]
    fn waehrend_der_leihe_wartet_der_neueste_auftrag() {
        let mut b = buch(&[1]);
        let weg = Auftrag { art: LAUF, a: 50, b: 50 };
        b.auftrag_mit(1, weg, false, an(VORRANG_REFLEX, 130, 0, 1), 100);
        assert_eq!(b.auftrag_mit(1, L1, false, an(VORRANG_ANGRIFF, 0, 0, 2), 101), Annahme::Geparkt);
        assert_eq!(b.auftrag_mit(1, L2, false, an(VORRANG_ANGRIFF, 0, 0, 3), 102), Annahme::Geparkt);
        assert_eq!(b.verfallen, [2]);                           // der aeltere geparkte Auftrag ist erledigt
        let x = b.naechster_mit(103).unwrap();
        assert_eq!(x.auftrag, weg);
        b.abgesetzt(x.auftrag, &x.einheiten, 6, 103);
        let x = b.naechster_mit(130).unwrap();
        assert_eq!((x.auftrag, x.ringe), (L2, vec![(1, 3)]));
    }

    #[test]
    fn ein_neuer_auftrag_ersetzt_den_offenen_und_meldet_ihn() {
        let mut b = buch(&[1]);
        b.auftrag_mit(1, L1, false, an(VORRANG_LAUFEN, 0, 0, 1), 100);
        b.auftrag_mit(1, L2, false, an(VORRANG_LAUFEN, 0, 0, 2), 100);
        assert_eq!(b.verfallen, [1]);
        assert_eq!(b.offen_zahl(), 1);
    }

    #[test]
    fn freigeben_beendet_offene_und_geparkte_auftraege() {
        let mut b = buch(&[1, 2]);
        b.auftrag_mit(1, L1, false, an(VORRANG_LAUFEN, 0, 0, 1), 100);
        b.auftrag_mit(2, L2, false, an(VORRANG_REFLEX, 130, 0, 2), 100);
        b.auftrag_mit(2, L1, false, an(VORRANG_LAUFEN, 0, 0, 3), 100);
        b.freigeben(1);
        b.freigeben(2);
        assert_eq!(b.offen_zahl(), 0);
        let mut v = b.verfallen.clone();
        v.sort_unstable();
        assert_eq!(v, [1, 2, 3]);
        assert_eq!(b.naechster_mit(200), None);
    }

    fn abgabe(ringe: Vec<(i32, u32)>, a: Auftrag) -> Abgabe {
        Abgabe { vorrang: VORRANG_ANGRIFF, auftrag: a, einheiten: ringe.iter().map(|r| r.0).collect(), ringe }
    }

    #[test]
    fn wirkung_erst_wenn_gruppe_und_ziel_stimmen() {
        let mut b = Buch::default();
        let a = Auftrag { art: ANGRIFF_EINHEIT, a: 77, b: 0 };
        b.wirkung_beobachten(&abgabe(vec![(1, 11), (2, 12), (3, 13)], a), &[1, 2, 3], 9, 100);
        let sieh = |nr| match nr {
            1 => Some(Blick { gruppe: 9, zieleinheit: 77, zielgebaeude: 0, gruppenziel: 0 }),
            2 => Some(Blick { gruppe: 9, zieleinheit: 5, zielgebaeude: 0, gruppenziel: 0 }),
            _ => None,
        };
        assert_eq!(b.wirkung_pruefen(101, sieh), [(11, ERG_WIRKT), (13, ERG_EINHEIT_WEG)]);
        assert_eq!(b.wirkung_pruefen(120, sieh), []);
        assert_eq!(b.wirkung_pruefen(141, sieh), [(12, ERG_WIRKT_NICHT)]);
    }

    #[test]
    fn wirkung_nur_fuer_ausgewaehlte_einheiten() {
        let mut b = Buch::default();
        b.wirkung_beobachten(&abgabe(vec![(1, 11), (2, 12)], L1), &[2], 9, 100);
        let sieh = |_| Some(Blick { gruppe: 9, zieleinheit: 0, zielgebaeude: 0, gruppenziel: 0 });
        assert_eq!(b.wirkung_pruefen(101, sieh), [(12, ERG_WIRKT)]);
    }

    #[test]
    fn gebaeudeangriff_wirkt_ueber_das_ziel_der_gruppe() {
        // S123: Assassine im Kampf gegen Huette 50 - Feld der Einheit 0, Gruppenblock 50
        let mut b = Buch::default();
        let a = Auftrag { art: ANGRIFF_GEBAEUDE, a: 50, b: 0 };
        b.wirkung_beobachten(&abgabe(vec![(1, 11), (2, 12)], a), &[1, 2], 29, 100);
        let sieh = |nr| match nr {
            1 => Some(Blick { gruppe: 29, zieleinheit: 0, zielgebaeude: 0, gruppenziel: 50 }),
            _ => Some(Blick { gruppe: 29, zieleinheit: 0, zielgebaeude: 0, gruppenziel: 49 }),
        };
        assert_eq!(b.wirkung_pruefen(105, sieh), [(11, ERG_WIRKT)]);
        assert_eq!(b.wirkung_pruefen(141, sieh), [(12, ERG_WIRKT_NICHT)]);
    }

    #[test]
    fn unbekannte_art_wird_abgelehnt() {
        let mut b = Buch::default();
        b.uebernehmen(5);
        assert_eq!(b.auftrag(5, Auftrag { art: 99, a: 0, b: 0 }, false), Annahme::UnbekannteArt);
    }
}
