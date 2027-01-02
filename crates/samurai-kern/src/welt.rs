//! Augen (B-145 S1, Plan_Kern.md): Einheiten, Gebaeude und Kartenschicht direkt aus dem Spielspeicher, in jedem Takt.
//! Felder und Filter genau wie das Lagebild von logik.lua ({"lagebild": true}, logik_stand_20261020.lua Z. ~2027), damit
//! beide im selben Takt verglichen werden koennen (python -m selfaware.tools.experiments.kern_vergleich). Die Spalte
//! "erreichbar" braucht den Wegfinder des Spiels - das ist S3; bis dahin steht dort -9 (nicht berechnet).

use std::fs::File;
use std::io::{BufWriter, Write};

/// DAT_UnitsState 0x01387F38: +0 maxUnitCount; Einheiten ab 0x0138854C, je 1.168 Byte, 2.500 Plaetze (Spielkarte 2)
const UNITS_STATE: usize = 0x0138_7F38;
const UNITS: usize = 0x0138_854C;
const UNIT_GROESSE: usize = 1168;
/// Kern 148 (Daniel 23.11.2026 19:46 "arbeiter sind ausdruecklich keine ienheiten ... Eine einheit ist etwas steuerbares", FAIRNESS F13):
/// DAT_UNIT_MOVABLE 0x00B4E820, je Art ein i32 - 0 = der Spieler kann die Art nicht steuern (Arbeiter). Nur fuer sie liest der Kern den Weg
const STEUERBAR: usize = 0x00B4_E820;
/// Unit +254 pathPlanStart: 400 Byte, je Schritt ein Halbbyte (gerader Schritt: unteres, ungerader: oberes) mit der Richtung;
/// +250 currentIndexInPathPlan, +252 totalSizeOfPathPlan (abgelesen processUnitMove 0x00578C40, tracePathFromLadderExitSetDestination)
const WEGPLAN: usize = 254;
/// clockwiseCardinalTranslationMatrix 0x00B49048 (aus der Spieldatei gelesen): Richtung 0 = Norden, dann im Uhrzeigersinn
pub const WEG_RICHTUNG: [(i32, i32); 8] = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)];

/// Kern 148: die Felder, die eine Einheit nach ihrem Wegplan noch betritt - vom Ort aus die Richtungen der Schritte index..laenge
pub fn weg_aus_plan(ort: (i32, i32), index: i16, laenge: i16, plan: &[u8]) -> Vec<(i32, i32)> {
    let mut aus = Vec::new();
    let mut p = ort;
    for i in index.max(0) as usize..(laenge.max(0) as usize).min(plan.len() * 2) {
        let b = plan[i / 2];
        let r = if i % 2 == 0 { b & 0xF } else { b >> 4 } as usize;
        if r >= 8 {
            break; // keine Richtung - der Plan ist hier zu Ende oder beschaedigt
        }
        p = (p.0 + WEG_RICHTUNG[r].0, p.1 + WEG_RICHTUNG[r].1);
        aus.push(p);
    }
    aus
}
const UNIT_PLAETZE: i32 = 2500;
const UNIT_LETZTER: i32 = UNIT_PLAETZE - 1;
/// DAT_BuildingsState 0x00F98520: +8 Zahl der Plaetze (OpenSHC BuildingsState.hpp:45 `Building buildings[2000]`);
/// Datensatz je 0x32C Byte, Felder wie logik.lua (mit 0x14-Versatz)
const GEBAEUDE: usize = 0x00F9_8520;
const G_SCHRITT: usize = 0x32C;
const GEBAEUDE_PLAETZE: i32 = 2000;

/// OpenSHC UnitsState.hpp:64 `Unit units[2500]` + updateUnits.cpp:62-68:
/// `maxUnitCount` ist exklusiv (`highestActiveSlot + 1`), gueltige Plaetze sind `1..maxUnitCount` (< 2500).
pub fn einheiten_bereich(max_unit_count: i32) -> std::ops::Range<i32> {
    1..max_unit_count.clamp(1, UNIT_PLAETZE)
}

/// OpenSHC BuildingsState.hpp:45 `Building buildings[2000]` + countFarms.cpp:14:
/// `maxBuildingsCount` ist exklusiv (`1..maxBuildingsCount`), gekappt auf hoechstens 2000 Plaetze (`1..=1999`).
pub fn gebaeude_bereich(max_buildings_count: i32) -> std::ops::Range<i32> {
    if (2..=GEBAEUDE_PLAETZE).contains(&max_buildings_count) {
        1..max_buildings_count
    } else {
        1..1
    }
}
/// translationMatrix: je Kartenzeile 12 Byte - +0 erstes x, +4 Nummer des ersten Feldes, +8 addXgetTile (gemessen 20.10.:
/// Zeile y < 200 hat 2y+2 Felder, ab 200 entsprechend weniger; zusammen 80.400)
const ZEILEN: usize = 0x0233_72F8;
const KARTE_ZEILEN: usize = 400;
/// LogicLayer (TileMapState +0x165160): int je Feld, 80.400 Felder
const LOGIK: usize = 0x01BF_8368;
pub const FELDER: usize = 80_400;
/// Graben (L126): geplant = 0x4000 (L_MOAT_DUG_OR_PLANNED), ausgehoben = 0x40000000 (L_MOAT)
pub const GRABEN_GEPLANT: u32 = 0x4000;
pub const GRABEN: u32 = 0x4000_0000;
/// DAT_TribesState 0x01667F78: tribes[] ab +0x28, je 0x334 Byte, Plaetze 1 bis 1.249; frei = tribeState 0 (wie haende.rs)
const TRUPPS: usize = 0x0166_7F78 + 0x28;
const TRUPP_SCHRITT: usize = 0x334;
const TRUPP_LETZTER: usize = 1249;
/// DAT_EntityState 0x02350300: +4 maxEntityCount, entityArray ab +0x14 je 0xE8 Byte. Versatz unten = Feld in Entity.hpp + 0x14; frei = logicalState 0
const GESCHOSSE: usize = 0x0235_0300;
const GESCHOSS_SCHRITT: usize = 0xE8;
const GESCHOSS_LETZTER: i32 = 2999;

unsafe fn i16_bei(a: usize) -> i16 {
    unsafe { std::ptr::read_volatile(a as *const i16) }
}

unsafe fn i32_bei(a: usize) -> i32 {
    unsafe { std::ptr::read_volatile(a as *const i32) }
}

unsafe fn u8_bei(a: usize) -> u8 {
    unsafe { std::ptr::read_volatile(a as *const u8) }
}

unsafe fn f32_bei(a: usize) -> f32 {
    unsafe { std::ptr::read_volatile(a as *const f32) }
}

#[derive(Clone, Copy, Default)]
pub struct Einheit {
    pub nr: i32,
    /// Kern 71 (Daniel 18.11.2026 20:54 "wir messen die ziel kennung und vergleichen ob es mit der des angreifers uebereinstimmt"): eigene feste
    /// Kennung der Einheit, +0x98 (i32). Gemessen 18.11. 20:5x, Team-Liga Takt 11086 (eigene_kennung_messen.py): an dieser Stelle steht bei 7 von 8
    /// Paaren genau die zieluid (+928) des Angreifers, 467 lebende Einheiten tragen 467 verschiedene Werte; das 8. Paar zeigte auf einen neu
    /// vergebenen Platz (Ziel-Kennung 33561, dort jetzt 47718) - die Nummer wird neu vergeben, die Kennung nicht
    pub uid: i32,
    pub besitzer: i16,
    pub typ: i16,
    pub x: i32,
    pub y: i32,
    pub leben: i32,
    pub zustand: i16,
    pub zielart: i16,
    pub zieleinheit: i16,
    pub zieluid: i32,
    pub zielgebaeude: i16,
    pub ziel: i16,
    pub zielx: i16,
    pub ziely: i16,
    pub laufx: i16,
    pub laufy: i16,
    pub auswahlvon: i16,
    pub auswahlmarke: i16,
    pub gruppe: i16,
    pub gruppenuid: i32,
    pub ladung: i16,
    pub arbeitsplatz: i16,
    pub nahziel: i16,
    pub nahangreifer: i16,
    /// B-147: Mauerfeld, das die Einheit aufhacken soll (Unit +0x3A8 targetedBuildingTile, 0 = keins), und dessen x/y
    /// (+0x3E8/+0x3EA attackAtTile) - beim Mauerangriff bleibt zielart (targetingType) 0, abgelesen giveTribeAnInstruction
    pub mauerfeld: i32,
    pub mauerx: i16,
    pub mauery: i16,
    /// S3: wie logik.lua - fremde Einheit vom Startpunkt aus erreichbar 1/0, eigene -1; -9 = nicht berechnet
    pub erreichbar: i32,
    // B-169, Feldliste fuers Gehirn: was das Gehirn jeden Takt braucht (data/research/auge_plan/feldliste_gehirn.csv)
    /// Schuss und Schlag loesen an Bild und Zyklus aus (animationFrame, animationCycleNumber)
    pub bild: i32,
    pub bildzyklus: i32,
    /// UID des Schussziels (targetUID); die Einheit dazu steht in schusseinheit
    pub schussziel_uid: i32,
    pub naechstesfeld: i32,
    pub kletterstand: i32,
    /// Position in Achtelfeldern (microX/YPosition); x und y sind dieselbe Position in ganzen Feldern
    pub feinx: i16,
    pub feiny: i16,
    pub gelaendehoehe: i16,
    pub gebaeudehoehe: i16,
    pub schussx: i16,
    pub schussy: i16,
    pub schussz: i16,
    pub wegindex: i16,
    pub weglaenge: i16,
    /// Abstand zum naechsten Feind in Achtelfeldern, vom Spiel selbst je Takt gerechnet (closestEnemyMicroDistance)
    pub feindabstand: i16,
    pub planx: i16,
    pub plany: i16,
    pub schusseinheit: i16,
    pub tempo: i16,
    /// destinationNeeded: wartet die Einheit auf einen Weg?
    pub wegbedarf: i16,
    pub teilzustand: i16,
    pub getoetet: i16,
    // S139/S140 (Daniel 14.11.2026 20:56 "Ja, mitschreiben"): was giveTribeMoveInstruction je Einheit prueft, bevor es ihr ein Ziel
    // gibt (struct Unit aus OpenSHC, shc-lexicon/data/research/funktionswissen/unit_struktur_openshc_20261114.txt); dying (+672) ist schon
    // Bedingung der Liste
    /// logicalState (+140)
    pub logikzustand: i16,
    /// moveRelatedFlag (+148): == 1 -> kein neues Ziel
    pub laufmerker: i16,
    /// goToRallyPoint (+176)
    pub sammelgang: i16,
    /// usingTeleport (+670)
    pub teleport: i16,
    /// rallyRelatedFlag (+1068): != 0 -> kein neues Ziel
    pub sammelmerker: i16,
    /// moveableUnk (+1094): == 0 -> kein neues Ziel
    pub beweglich: i16,
    /// field320_0x413 (+1043, ein Byte): Bedingung des Marschbefehls, Bedeutung unbekannt (einziger Schreiber laut Ghidra:
    /// UpdateAssassin) - nur eigene Einheiten (S143, Daniel 14.11.2026 22:48 "Ja, mitschreiben")
    pub merker413: i16,
    /// S148 (Daniel 14.11.2026 23:19 "Ja, mitschreiben"): Gebiet des Wegnetzes (PathConnectionLayer) am Feld der Einheit
    /// (Feinposition / 8), wie logik.lua ZUGPRUEFUNG es liest; das Spiel baut die Ebene hoechstens alle 200 Takte neu.
    /// Kartendaten, die jeder sieht (Sichtschranke: eigen und fremd erlaubt)
    pub gebiet: i16,
}

/// Sichtschranke (docs/FAIRNESS.md R3, R4): Felder der Feldliste, die nur fuer eigene Einheiten erlaubt sind, fuer Fremde auf 0.
/// Gilt nur fuer die neuen Felder (B-169) und nur fuer das, was an Python geht; der Kern selbst rechnet weiter mit dem Vollbild.
pub fn fuer_fremde(e: &Einheit) -> Einheit {
    Einheit {
        ziel: 0, zielx: 0, ziely: 0, zieluid: 0, mauerfeld: 0, mauerx: 0, mauery: 0, nahangreifer: 0, schussziel_uid: 0,
        naechstesfeld: 0, schussx: 0, schussy: 0, schussz: 0, wegindex: 0, weglaenge: 0, feindabstand: 0, planx: 0, plany: 0,
        schusseinheit: 0, tempo: 0, wegbedarf: 0,
        laufmerker: 0, sammelgang: 0, teleport: 0, sammelmerker: 0, merker413: 0,   // logicalState, moveableUnk: auch fuer Fremde erlaubt
        ..*e
    }
}

/// B-169: eigene Gruppe (Python bekommt nur die eigenen: FAIRNESS F10)
#[derive(Clone, Copy, Default)]
pub struct Trupp {
    pub nr: i32,
    pub besitzer: i32,
    pub zustand: i16,
    pub zielx: i16,
    pub ziely: i16,
    pub zielgebaeude: i16,
    pub zielgebaeude_uid: i32,
}

/// B-169: alles, was als Objekt auf der Karte fliegt oder brennt (Pfeile, Steine, Feuer, Staub ...; Art in typ)
#[derive(Clone, Copy, Default)]
pub struct Geschoss {
    pub nr: i32,
    pub typ: i16,
    pub zustand: i16,
    pub besitzer: i16,
    pub feinx: i16,
    pub feiny: i16,
    pub hoehe: i16,
    pub x: i16,
    pub y: i16,
    pub weg: i16,
    pub feuer: i16,
    pub feld: i32,
    pub richtung: i32,
    pub vcos: f32,
    pub vsin: f32,
}

#[derive(Clone, Copy, Default)]
pub struct Gebaeude {
    pub nr: i32,
    pub besitzer: i16,
    pub typ: i16,
    pub x: i16,
    pub y: i16,
    pub leben: i16,
    pub uid: i32,
    pub vorrat: i32,
    pub grenze: i32,
    pub verbund: i16,
    pub ware: i32,
    pub groesse: i32,
    /// S3: ein Feld am Rand des Grundrisses vom Startpunkt aus erreichbar 1/0; -9 = nicht berechnet
    pub erreichbar: i32,
    /// B-150 Feuer-Auge: fireDuration (Gebaeude +0x14+702 = +0x2D2), > 0 = brennt (L177)
    pub feuer: i16,
    /// B-169: gateState (ein Byte, Gebaeude +0x14+0x2A3)
    pub tor: i16,
}

/// Was die Grabenwache in einem Takt gesehen hat
#[derive(Default, Debug, PartialEq, Eq)]
pub struct GrabenAenderung {
    pub neu_geplant: Vec<usize>,
    pub neu_ausgehoben: Vec<usize>,
    /// ausgehobener Graben ist weg (zugeschuettet) - dort oeffnet sich ein Weg
    pub zugeschuettet: Vec<usize>,
    /// Planung ohne Aushub verschwunden (geloescht)
    pub plan_geloescht: usize,
    pub weg: usize,
    pub geplant: usize,
    pub ausgehoben: usize,
}

/// Kern 154: eine Einheit, die das Lesen in diesem Takt auslaesst, obwohl sie im Takt davor in der Liste stand
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Blind {
    pub nr: i32,
    /// Art beim letzten Lesen
    pub art_vorher: i16,
    /// unitType (+0x8E) jetzt - das Lesen ueberspringt bei <= 0
    pub art: i16,
    /// logicalState (+0x8C) jetzt - das Lesen ueberspringt bei 0
    pub logik: i16,
    /// dying (+672) jetzt - das Lesen ueberspringt bei != 0
    pub stirbt: i16,
    /// state.generic (+704) und Leben (+968) jetzt
    pub zustand: i16,
    pub leben: i32,
    /// Zahl der Einheiten-Plaetze (UNITS_STATE) jetzt - liegt die Nummer darueber, hat das Lesen den Platz gar nicht angesehen
    pub plaetze: i32,
}

/// Kern 155 (Messlauf 145: 1.202 von 1.210 ausgelassenen Einheiten lebten und hatten fuer genau einen Takt Zustand 0; 27 von 27 Meldungen
/// "nicht mehr in der Lage" im Kern-Protokoll hatten so eine Zeile): Zustand 0 ist im Spiel US_DETERMINE_NEXT_STATE (types.json,
/// UnitState) - die Einheit waehlt ihren naechsten Zustand, 286 Stellen im Spielcode setzen ihn. Kein "gibt es nicht". Elf Filter im
/// Kern (zustand != 0) liessen sie deshalb einen Takt aus. Hier, an einer Stelle: ein Takt Zustand 0 nach einem anderen Zustand traegt den
/// Zustand davor weiter; steht die 0 auch im naechsten Takt, gilt sie (roh = gelesener Wert, vorher_roh = gelesener Wert des Takts davor)
pub fn zustand_lesen(roh: i16, vorher_roh: Option<i16>) -> i16 {
    match vorher_roh {
        Some(v) if roh == 0 && v != 0 => v,
        _ => roh,
    }
}

/// Kern 154: stand die Nummer beim letzten Lesen in der Liste? Dann ihre Art von damals
pub fn war_da(vorher: &[(i32, i16)], nr: i32) -> Option<i16> {
    vorher.binary_search_by_key(&nr, |v| v.0).ok().map(|i| vorher[i].1)
}

/// Look up the previous tick's value for `(nr, uid)` only when BOTH slot number and unit UID
/// match (and `uid != 0`), preventing old state carryover when a slot is reused by a new unit.
pub fn previous_for_unit(history: &[(i32, i32, i16)], nr: i32, uid: i32) -> Option<i16> {
    if uid == 0 {
        return None;
    }
    history
        .binary_search_by_key(&nr, |v| v.0)
        .ok()
        .and_then(|i| (history[i].1 == uid).then_some(history[i].2))
}

pub struct Welt {
    pub einheiten: Vec<Einheit>,
    pub gebaeude: Vec<Gebaeude>,
    pub trupps: Vec<Trupp>,
    pub geschosse: Vec<Geschoss>,
    pub einheiten_max: i32,
    /// Kern 65: Felder mit Bodenfeuer (Welt::bodenfeuer), je Takt gesetzt von feuer_takt in lib.rs - fuer den Gruppenplaner
    pub boden: Vec<(i32, i32)>,
    /// Kern 148: je nicht steuerbarer Einheit (Arbeiter) die Felder, die sie nach ihrem Wegplan noch betritt (Nummer, Felder)
    pub wege: Vec<(i32, Vec<(i32, i32)>)>,
    /// Kern 154, nur Messung (Messlauf 144: Assassine 241 fehlte der Liste bei Takt 2709 und war bei 2710 wieder da, im Spiel unveraendert;
    /// Kern 41: 66.471-mal in Probe 33; Daniel 23.11.2026 21:48 "Ja, am Auge beheben"): Einheiten, die beim letzten Lesen in der Liste
    /// standen und jetzt uebersprungen wurden - mit den drei Merkmalen, an denen das Lesen eine Einheit auslaesst, im Augenblick des Lesens
    pub blind: Vec<Blind>,
    /// Kern 154: Nummer und Art der Einheiten des letzten Lesens (aufsteigend)
    vorher: Vec<(i32, i16)>,
    /// Kern 154: Nummer, UID und Zustand (state.generic) der Einheiten des letzten Lesens (aufsteigend)
    vorher_zustand: Vec<(i32, i32, i16)>,
    /// Kern 155: Nummer, UID und GELESENER Zustand (+704) des letzten Lesens - vorher_zustand haelt den weitergetragenen
    vorher_roh: Vec<(i32, i32, i16)>,
    /// je Feld: Bit 0 geplant, Bit 1 ausgehoben (Stand des letzten Takts); leer = noch keine Aufnahme in dieser Epoche
    graben: Vec<u8>,
    /// Kopie der ganzen Kartenschicht vom letzten Takt (Version 13: einziger Lesepfad der Grabenwache)
    roh: Vec<u32>,
    roh_neu: Vec<u32>,
}

impl Welt {
    pub const fn neu() -> Self {
        Welt { einheiten: Vec::new(), gebaeude: Vec::new(), trupps: Vec::new(), geschosse: Vec::new(), einheiten_max: 0, boden: Vec::new(), wege: Vec::new(), blind: Vec::new(), vorher: Vec::new(), vorher_zustand: Vec::new(), vorher_roh: Vec::new(),
               graben: Vec::new(), roh: Vec::new(), roh_neu: Vec::new() }
    }

    /// Kern 159 (Rechenfaden): die Welt dieses Takts fuer die Planung auf einem eigenen Faden - Einheiten, Gebaeude, Trupps, Geschosse,
    /// Bodenfeuer, Wegplaene; ohne Grabenkarte und ohne die Merklisten des Lesens (die braucht nur der Spieltakt)
    pub fn kopie(&self) -> Welt {
        Welt { einheiten: self.einheiten.clone(), gebaeude: self.gebaeude.clone(), trupps: self.trupps.clone(), geschosse: self.geschosse.clone(),
               einheiten_max: self.einheiten_max, boden: self.boden.clone(), wege: self.wege.clone(), blind: self.blind.clone(), ..Welt::neu() }
    }

    /// Neue Epoche (Laden, neue Partie): Grabenwache und Einheiten-Verlauf zuruecksetzen, ohne Fehlalarm oder Zustandsuebertrag.
    pub fn epoche(&mut self) {
        self.graben.clear();
        self.roh.clear();
        self.vorher.clear();
        self.vorher_zustand.clear();
        self.vorher_roh.clear();
        self.blind.clear();
    }

    /// Resolve a unit's effective state using UID-scoped previous raw-state history.
    pub fn resolve_unit_state(&self, nr: i32, uid: i32, raw_state: i16) -> i16 {
        zustand_lesen(raw_state, previous_for_unit(&self.vorher_roh, nr, uid))
    }

    /// Commit this tick's unit-state history (keyed by slot number + UID) for the next tick.
    fn record_unit_history(&mut self, raw_states: Vec<(i32, i32, i16)>) {
        self.vorher = self.einheiten.iter().map(|e| (e.nr, e.typ)).collect();
        self.vorher_zustand = self.einheiten.iter().map(|e| (e.nr, e.uid, e.zustand)).collect();
        self.vorher_roh = raw_states;
    }

    pub fn lesen(&mut self) {
        self.einheiten.clear();
        self.wege.clear();
        self.gebaeude.clear();
        self.trupps.clear();
        self.geschosse.clear();
        unsafe {
            self.einheiten_max = i32_bei(UNITS_STATE);
            self.blind.clear();
            let mut roh_jetzt: Vec<(i32, i32, i16)> = Vec::new();
            let unit_bereich = einheiten_bereich(self.einheiten_max);
            let unit_ende = unit_bereich.end;
            for i in unit_bereich {
                let u = UNITS + i as usize * UNIT_GROESSE;
                let typ = i16_bei(u + 0x8E);
                if typ <= 0 || i16_bei(u + 0x8C) == 0 || i16_bei(u + 672) != 0 {
                    if let Some(art_vorher) = war_da(&self.vorher, i) {
                        self.blind.push(Blind { nr: i, art_vorher, art: typ, logik: i16_bei(u + 0x8C), stirbt: i16_bei(u + 672), zustand: i16_bei(u + 704),
                                                leben: i32_bei(u + 968), plaetze: self.einheiten_max });
                    }
                    continue;
                }
                if (0..80).contains(&typ) && i32_bei(STEUERBAR + typ as usize * 4) == 0 {
                    let (index, laenge) = (i16_bei(u + 0xFA), i16_bei(u + 0xFC));
                    if index >= 0 && laenge > index && laenge <= 800 {
                        let mut plan = [0u8; 400];
                        std::ptr::copy_nonoverlapping((u + WEGPLAN) as *const u8, plan.as_mut_ptr(), 400);
                        let ort = ((i16_bei(u + 0xB6) as i32).div_euclid(8), (i16_bei(u + 0xB8) as i32).div_euclid(8));
                        self.wege.push((i, weg_aus_plan(ort, index, laenge, &plan)));
                    }
                }
                let uid = i32_bei(u + 0x98);
                let roh = i16_bei(u + 704);
                roh_jetzt.push((i, uid, roh));
                let zustand = self.resolve_unit_state(i, uid, roh);
                self.einheiten.push(Einheit {
                    nr: i,
                    uid,
                    besitzer: i16_bei(u + 0x96),
                    typ,
                    x: (i16_bei(u + 0xB6) as i32).div_euclid(8),
                    y: (i16_bei(u + 0xB8) as i32).div_euclid(8),
                    leben: i32_bei(u + 968),
                    zustand,
                    zielart: i16_bei(u + 924),
                    zieleinheit: i16_bei(u + 926),
                    zieluid: i32_bei(u + 928),
                    zielgebaeude: i16_bei(u + 822),
                    ziel: i16_bei(u + 782),
                    zielx: i16_bei(u + 784),
                    ziely: i16_bei(u + 786),
                    laufx: i16_bei(u + 0xC8),
                    laufy: i16_bei(u + 0xCA),
                    auswahlvon: i16_bei(u + 178),
                    auswahlmarke: i16_bei(u + 180),
                    gruppe: i16_bei(u + 728),
                    gruppenuid: i32_bei(u + 740),
                    ladung: i16_bei(u + 904),
                    arbeitsplatz: i16_bei(u + 824),
                    nahziel: i16_bei(u + 830),
                    nahangreifer: i16_bei(u + 942),
                    mauerfeld: i32_bei(u + 0x3A8),
                    mauerx: i16_bei(u + 0x3E8),
                    mauery: i16_bei(u + 0x3EA),
                    erreichbar: -9,
                    bild: i32_bei(u + 0x48),
                    bildzyklus: i32_bei(u + 0x2B0),
                    schussziel_uid: i32_bei(u + 0xA0),
                    naechstesfeld: i32_bei(u + 0xE4),
                    kletterstand: i32_bei(u + 0x364),
                    feinx: i16_bei(u + 0xB6),
                    feiny: i16_bei(u + 0xB8),
                    gelaendehoehe: i16_bei(u + 0xBA),
                    gebaeudehoehe: i16_bei(u + 0xBC),
                    schussx: i16_bei(u + 0xBE),
                    schussy: i16_bei(u + 0xC0),
                    schussz: i16_bei(u + 0xC2),
                    wegindex: i16_bei(u + 0xFA),
                    weglaenge: i16_bei(u + 0xFC),
                    feindabstand: i16_bei(u + 0x2A6),
                    planx: i16_bei(u + 0x2DC),
                    plany: i16_bei(u + 0x2DE),
                    schusseinheit: i16_bei(u + 0x344),
                    tempo: i16_bei(u + 0x34A),
                    wegbedarf: i16_bei(u + 0x374),
                    teilzustand: i16_bei(u + 0x380),
                    getoetet: i16_bei(u + 0x3F0),
                    logikzustand: i16_bei(u + 140),
                    laufmerker: i16_bei(u + 148),
                    sammelgang: i16_bei(u + 176),
                    teleport: i16_bei(u + 670),
                    sammelmerker: i16_bei(u + 1068),
                    beweglich: i16_bei(u + 1094),
                    merker413: u8_bei(u + 1043) as i16,
                    gebiet: crate::wege::gebiet(i16_bei(u + 0xB6) as i32 / 8, i16_bei(u + 0xB8) as i32 / 8) as i16,
                });
            }
            // Kern 154: Plaetze oberhalb der Zahl sieht die Schleife gar nicht an - auch die werden gemeldet
            for &(nr, art_vorher) in self.vorher.iter().filter(|v| v.0 >= unit_ende && v.0 <= UNIT_LETZTER) {
                let u = UNITS + nr as usize * UNIT_GROESSE;
                self.blind.push(Blind { nr, art_vorher, art: i16_bei(u + 0x8E), logik: i16_bei(u + 0x8C), stirbt: i16_bei(u + 672), zustand: i16_bei(u + 704),
                                        leben: i32_bei(u + 968), plaetze: self.einheiten_max });
            }
            // zweiter Weg, auf dem eine Einheit der Lage des Planers fehlt: sie steht in der Liste, aber ihr Zustand ist 0 (der Planer nimmt
            // nur Zustand != 0) - gemeldet, wenn dieselbe Einheit (nr + uid) beim letzten Lesen nicht 0 war. Kennzeichen: logik != 0, stirbt == 0
            for e in self.einheiten.iter().filter(|e| e.zustand == 0) {
                if previous_for_unit(&self.vorher_zustand, e.nr, e.uid).is_some_and(|z| z != 0) {
                    let u = UNITS + e.nr as usize * UNIT_GROESSE;
                    self.blind.push(Blind { nr: e.nr, art_vorher: e.typ, art: e.typ, logik: i16_bei(u + 0x8C), stirbt: i16_bei(u + 672), zustand: 0, leben: e.leben,
                                            plaetze: self.einheiten_max });
                }
            }
            self.record_unit_history(roh_jetzt);
            let anz = i32_bei(GEBAEUDE + 8);
            for i in gebaeude_bereich(anz) {
                let b = GEBAEUDE + i as usize * G_SCHRITT;
                if i16_bei(b + 0xE4) == 0 {
                    continue;
                }
                self.gebaeude.push(Gebaeude {
                    nr: i,
                    besitzer: i16_bei(b + 0xEA),
                    typ: i16_bei(b + 0xE6),
                    x: i16_bei(b + 0x102),
                    y: i16_bei(b + 0x104),
                    leben: i16_bei(b + 0x120),
                    uid: i32_bei(b + 0xEC),
                    vorrat: i32_bei(b + 0x198),
                    grenze: i32_bei(b + 0x19C),
                    verbund: i16_bei(b + 0x1A6),
                    ware: i32_bei(b + 0x1A0),
                    groesse: i32_bei(b + 0x10C),
                    erreichbar: -9,
                    feuer: i16_bei(b + 0x2D2),
                    tor: u8_bei(b + 0x2B7) as i16,
                });
            }
            for i in 1..=TRUPP_LETZTER {
                let t = TRUPPS + i * TRUPP_SCHRITT;
                let zustand = i16_bei(t + 0x18);
                if zustand == 0 {
                    continue;
                }
                self.trupps.push(Trupp {
                    nr: i as i32,
                    besitzer: i32_bei(t + 4),
                    zustand,
                    zielx: i16_bei(t + 0x20E),
                    ziely: i16_bei(t + 0x210),
                    zielgebaeude: i16_bei(t + 0x2D0),
                    zielgebaeude_uid: i32_bei(t + 0x2D4),
                });
            }
            let anz = i32_bei(GESCHOSSE + 4);
            if (1..=GESCHOSS_LETZTER + 1).contains(&anz) {
                for i in 1..=anz.min(GESCHOSS_LETZTER) as usize {
                    let q = GESCHOSSE + i * GESCHOSS_SCHRITT;
                    let zustand = i16_bei(q + 0x3C);
                    if zustand == 0 {
                        continue;
                    }
                    self.geschosse.push(Geschoss {
                        nr: i as i32,
                        typ: i16_bei(q + 0x3E),
                        zustand,
                        besitzer: i16_bei(q + 0x40),
                        feinx: i16_bei(q + 0x4C),
                        feiny: i16_bei(q + 0x4E),
                        hoehe: i16_bei(q + 0x50),
                        x: i16_bei(q + 0x58),
                        y: i16_bei(q + 0x5A),
                        weg: i16_bei(q + 0x98),
                        feuer: i16_bei(q + 0xEC),
                        feld: i32_bei(q + 0x60),
                        richtung: i32_bei(q + 0x9C),
                        vcos: f32_bei(q + 0x90),
                        vsin: f32_bei(q + 0x94),
                    });
                }
            }
        }
    }

    /// Grabenwache: die Kartenschicht (80.400 Felder) als ein Block kopieren, mit dem letzten Takt in Bloecken zu 64 Feldern
    /// vergleichen und nur geaenderte Bloecke auswerten; liefert, was seit dem letzten Takt neu geplant/ausgehoben/zugeschuettet
    /// wurde. (Version 12 lief parallel zum alten Weg Feld fuer Feld: 0 Abweichungen, ~35 statt ~140 us; Gegenprobe L166.)
    pub fn graben_lesen(&mut self) -> GrabenAenderung {
        self.roh_neu.resize(FELDER, 0);
        unsafe { std::ptr::copy_nonoverlapping(LOGIK as *const u32, self.roh_neu.as_mut_ptr(), FELDER) };
        let erste = self.roh.len() != FELDER;
        if erste {
            self.graben = self.roh_neu.iter().map(|&v| graben_bits(v)).collect();
            std::mem::swap(&mut self.roh, &mut self.roh_neu);
            return graben_vergleich(&[], &self.graben);
        }
        let mut a = GrabenAenderung::default();
        for (k, (alt, neu)) in self.roh.chunks(64).zip(self.roh_neu.chunks(64)).enumerate() {
            if alt == neu {
                continue;
            }
            for (j, (&va, &vn)) in alt.iter().zip(neu.iter()).enumerate() {
                let (v, n) = (graben_bits(va), graben_bits(vn));
                if v == n {
                    continue;
                }
                let i = k * 64 + j;
                if n & 1 != 0 && v & 1 == 0 {
                    a.neu_geplant.push(i);
                }
                if n & 2 != 0 && v & 2 == 0 {
                    a.neu_ausgehoben.push(i);
                }
                if v & 2 != 0 && n & 2 == 0 {
                    a.zugeschuettet.push(i);
                }
                if v & 1 != 0 && n & 1 == 0 && n & 2 == 0 {
                    a.plan_geloescht += 1;
                }
                if n == 0 && v != 0 {
                    a.weg += 1;
                }
                self.graben[i] = n;
            }
        }
        std::mem::swap(&mut self.roh, &mut self.roh_neu);
        a.geplant = self.graben.iter().filter(|&&b| b & 1 != 0).count();
        a.ausgehoben = self.graben.iter().filter(|&&b| b & 2 != 0).count();
        a
    }

    /// S3: die Spalte "erreichbar" genau wie das Lagebild von logik.lua (Startpunkt VON_LAGEBILD, Spieler "ich").
    pub fn erreichbar_berechnen(&mut self, ich: i32) {
        use crate::wege::{gebiet, kann_hin, VON_LAGEBILD};
        let von = gebiet(VON_LAGEBILD.0, VON_LAGEBILD.1);
        for e in &mut self.einheiten {
            e.erreichbar = -1;
            if e.besitzer as i32 != ich && e.besitzer > 0 && von > 0 {
                e.erreichbar = 0;
                let a = gebiet(e.x, e.y);
                if a > 0 && kann_hin(ich, von, a) {
                    e.erreichbar = 1;
                }
            }
        }
        for b in &mut self.gebaeude {
            b.erreichbar = 0;
            let (bx, by) = (b.x as i32, b.y as i32);
            let gr = if (1..=12).contains(&b.groesse) { b.groesse } else { 3 };
            if von > 0 && bx >= 1 && by >= 1 {
                'suche: for d in -1..=gr {
                    for (x, y) in [(bx + d, by - 1), (bx + d, by + gr), (bx - 1, by + d), (bx + gr, by + d)] {
                        if (0..400).contains(&x) && (0..400).contains(&y) {
                            let a = gebiet(x, y);
                            if a > 0 && kann_hin(ich, von, a) {
                                b.erreichbar = 1;
                                break 'suche;
                            }
                        }
                    }
                }
            }
        }
    }

    /// S3: liegt ein geplantes oder ausgehobenes Grabenfeld bis `r` Felder um (x, y)? (Stand der letzten Grabenwache)
    pub fn graben_nahe(&self, x: i32, y: i32, r: i32, zeilen: &[(i32, i32)]) -> bool {
        if self.graben.len() != FELDER {
            return false;
        }
        for yy in y - r..=y + r {
            for xx in x - r..=x + r {
                if let Some(f) = feld_aus(zeilen, xx, yy) {
                    if self.graben[f] != 0 {
                        return true;
                    }
                }
            }
        }
        false
    }

    /// B-150 Bodenfeuer: Feuer als eigene Objekte auf Feldern (EntityState 0x02350300: Anzahl +4, Eintraege je 0xE8 Byte,
    /// Zustand +0x3C == 2, Typ +0x3E == ET_FIRE 9, Feld +0x60; abgelesen getFireEntityIDAtTile 0x00401540 und
    /// recountActiveFires 0x00401620). Gibt die (x, y) aller brennenden Felder.
    pub fn bodenfeuer(zeilen: &[(i32, i32)]) -> Vec<(i32, i32)> {
        const ES: usize = 0x0235_0300;
        let anz = unsafe { i32_bei(ES + 4) };
        let mut aus = Vec::new();
        if !(1..=3000).contains(&anz) {
            return aus;
        }
        for i in 1..anz as usize {
            let e = ES + i * 0xE8;
            if unsafe { i16_bei(e + 0x3C) } == 2 && unsafe { i16_bei(e + 0x3E) } == 9 {
                let feld = unsafe { i32_bei(e + 0x60) };
                if (0..FELDER as i32).contains(&feld) {
                    if let Some(p) = feld_xy_aus(zeilen, feld as usize) {
                        aus.push(p);
                    }
                }
            }
        }
        aus
    }

    /// Zeilentabelle (erstes x, erstes Feld) je Kartenzeile
    pub fn zeilen() -> Vec<(i32, i32)> {
        (0..KARTE_ZEILEN).map(|y| unsafe { (i32_bei(ZEILEN + y * 12), i32_bei(ZEILEN + y * 12 + 4)) }).collect()
    }

    /// Feldnummer -> (x, y) ueber die Zeilentabelle des Spiels
    pub fn feld_xy(feld: usize) -> Option<(i32, i32)> {
        let zeilen: Vec<(i32, i32)> = (0..KARTE_ZEILEN)
            .map(|y| unsafe { (i32_bei(ZEILEN + y * 12), i32_bei(ZEILEN + y * 12 + 4)) })
            .collect();
        feld_xy_aus(&zeilen, feld)
    }

    /// Schreibt Einheiten und Gebaeude im Format von abzug/lagebild.txt und abzug/gebaeude.txt.
    pub fn schreiben(&self, tick: i32, pfad_einheiten: &str, pfad_gebaeude: &str) -> std::io::Result<()> {
        let mut f = BufWriter::new(File::create(pfad_einheiten)?);
        writeln!(f, "tick {}", tick)?;
        writeln!(f, "nr besitzer typ x y leben zustand zielart zieleinheit zieluid zielgebaeude ziel zielx ziely laufx laufy \
                     auswahlvon auswahlmarke gruppe gruppenuid ladung arbeitsplatz erreichbar nahziel nahangreifer uid")?;
        for e in &self.einheiten {
            writeln!(f, "{} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {}",
                     e.nr, e.besitzer, e.typ, e.x, e.y, e.leben, e.zustand, e.zielart, e.zieleinheit, e.zieluid,
                     e.zielgebaeude, e.ziel, e.zielx, e.ziely, e.laufx, e.laufy, e.auswahlvon, e.auswahlmarke, e.gruppe,
                     e.gruppenuid, e.ladung, e.arbeitsplatz, e.erreichbar, e.nahziel, e.nahangreifer, e.uid)?;
        }
        let mut g = BufWriter::new(File::create(pfad_gebaeude)?);
        writeln!(g, "nr besitzer typ x y leben uid erreichbar vorrat grenze verbund ware")?;
        for b in &self.gebaeude {
            writeln!(g, "{} {} {} {} {} {} {} {} {} {} {} {}", b.nr, b.besitzer, b.typ, b.x, b.y, b.leben, b.uid,
                     b.erreichbar, b.vorrat, b.grenze, b.verbund, b.ware)?;
        }
        Ok(())
    }
}

pub fn graben_bits(v: u32) -> u8 {
    (if v & GRABEN_GEPLANT != 0 { 1 } else { 0 }) | (if v & GRABEN != 0 { 2 } else { 0 })
}

/// Vergleich zweier Grabenaufnahmen. Ohne vorherige Aufnahme (neue Epoche) gibt es keinen Alarm, nur die Zaehlung.
pub fn graben_vergleich(vorher: &[u8], jetzt: &[u8]) -> GrabenAenderung {
    let mut a = GrabenAenderung {
        geplant: jetzt.iter().filter(|&&b| b & 1 != 0).count(),
        ausgehoben: jetzt.iter().filter(|&&b| b & 2 != 0).count(),
        ..Default::default()
    };
    if vorher.len() != jetzt.len() {
        return a;
    }
    for (i, (&v, &j)) in vorher.iter().zip(jetzt.iter()).enumerate() {
        if j & 1 != 0 && v & 1 == 0 {
            a.neu_geplant.push(i);
        }
        if j & 2 != 0 && v & 2 == 0 {
            a.neu_ausgehoben.push(i);
        }
        if v & 2 != 0 && j & 2 == 0 {
            a.zugeschuettet.push(i);
        }
        if v & 1 != 0 && j & 1 == 0 && j & 2 == 0 {
            a.plan_geloescht += 1;
        }
        if j == 0 && v != 0 {
            a.weg += 1;
        }
    }
    a
}

/// (x, y) -> Feldnummer, nur innerhalb der Zeilenbreite (sonst None)
pub fn feld_aus(zeilen: &[(i32, i32)], x: i32, y: i32) -> Option<usize> {
    let (x0, start) = *zeilen.get(usize::try_from(y).ok()?)?;
    let ende = zeilen.get(y as usize + 1).map_or(FELDER as i32, |z| z.1);
    let f = start + x - x0;
    if x >= x0 && f < ende { Some(f as usize) } else { None }
}

/// zeilen[y] = (erstes x, Nummer des ersten Feldes); die Zeile reicht bis zum ersten Feld der naechsten Zeile.
pub fn feld_xy_aus(zeilen: &[(i32, i32)], feld: usize) -> Option<(i32, i32)> {
    let feld = feld as i32;
    for (y, &(x0, start)) in zeilen.iter().enumerate() {
        let ende = zeilen.get(y + 1).map_or(FELDER as i32, |z| z.1);
        if feld >= start && feld < ende {
            return Some((x0 + feld - start, y as i32));
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn kopie_fuer_den_rechenfaden_kern159() {
        let mut w = Welt::neu();
        w.einheiten = vec![Einheit { nr: 5, typ: 24, x: 10, y: 11, ..Default::default() }];
        w.gebaeude = vec![Gebaeude { nr: 7, ..Default::default() }];
        w.wege = vec![(9, vec![(1, 2)])];
        w.boden = vec![(3, 4)];
        w.einheiten_max = 12;
        w.roh = vec![1; 10];
        let k = w.kopie();
        assert_eq!((k.einheiten.len(), k.einheiten[0].x, k.gebaeude.len(), k.wege.len(), k.boden.len(), k.einheiten_max), (1, 10, 1, 1, 1, 12));
        assert!(k.roh.is_empty() && k.graben.is_empty(), "die Grabenkarte bleibt im Spieltakt");
    }

    #[test]
    fn zustand_null_fuer_einen_takt_traegt_den_zustand_davor_kern155() {
        // Messlauf 145 Takt 2225: Assassine 252 las Zustand 0 (US_DETERMINE_NEXT_STATE), im Takt davor 1, im Takt danach wieder 1
        assert_eq!(zustand_lesen(0, Some(1)), 1, "ein Takt 0 nach 1 - weiter 1");
        assert_eq!(zustand_lesen(0, Some(0)), 0, "zwei Takte 0 - die 0 gilt");
        assert_eq!(zustand_lesen(0, None), 0, "neue Einheit mit 0 - die 0 gilt");
        assert_eq!(zustand_lesen(101, Some(0)), 101, "jeder andere Zustand gilt wie gelesen");
        assert_eq!(zustand_lesen(3, Some(1)), 3);
    }

    #[test]
    fn war_da_findet_nur_einheiten_des_letzten_lesens_kern154() {
        let vorher = [(3, 24i16), (7, 73), (240, 7)];
        assert_eq!(war_da(&vorher, 7), Some(73));
        assert_eq!(war_da(&vorher, 240), Some(7));
        assert_eq!(war_da(&vorher, 8), None, "stand nicht in der Liste - kein Eintrag (sonst meldete jede leere Nummer)");
    }

    #[test]
    fn weg_aus_plan_liest_halbbytes_im_uhrzeigersinn_kern148() {
        // Schritte: Osten (2), Suedosten (3), Sueden (4), Norden (0) -> Bytes 0x32, 0x04; ab Schritt 1, Laenge 4
        let plan = [0x32u8, 0x04, 0xFF];
        assert_eq!(weg_aus_plan((10, 10), 0, 4, &plan), vec![(11, 10), (12, 11), (12, 12), (12, 11)]);
        assert_eq!(weg_aus_plan((11, 10), 1, 4, &plan), vec![(12, 11), (12, 12), (12, 11)], "ab dem laufenden Schritt");
        assert_eq!(weg_aus_plan((10, 10), 4, 6, &plan), vec![], "0xF ist keine Richtung - Ende");
        assert_eq!(weg_aus_plan((10, 10), 3, 2, &plan), vec![], "Plan abgelaufen");
    }

    #[test]
    fn fuer_fremde_loescht_nur_was_die_sichtschranke_verbietet() {
        let e = Einheit {
            nr: 7, besitzer: 2, x: 100, y: 101, leben: 900, zustand: 6, laufx: 50, gruppe: 3,
            bild: 6, bildzyklus: 2, kletterstand: 1, feinx: 803, feiny: 811, gelaendehoehe: 40, gebaeudehoehe: 9, teilzustand: 1, getoetet: 1,
            ziel: 11, zielx: 12, ziely: 13, zieluid: 14, mauerfeld: 15, mauerx: 16, mauery: 17, nahangreifer: 18, schussziel_uid: 19,
            naechstesfeld: 20, schussx: 21, schussy: 22, schussz: 23, wegindex: 24, weglaenge: 25, feindabstand: 26, planx: 27, plany: 28,
            schusseinheit: 29, tempo: 30, wegbedarf: 31,
            logikzustand: 32, laufmerker: 33, sammelgang: 34, teleport: 35, sammelmerker: 37, beweglich: 38, merker413: 39, gebiet: 40,
            ..Default::default()
        };
        let f = fuer_fremde(&e);
        // S139: Filterfelder des Marschbefehls - Zustand und Beweglichkeit sichtbar, Lauf- und Sammelmerker, Teleport nur eigene
        assert_eq!((f.logikzustand, f.beweglich, f.gebiet), (32, 38, 40));   // S148: das Gebiet sieht jeder
        assert_eq!((f.laufmerker, f.sammelgang, f.teleport, f.sammelmerker, f.merker413), (0, 0, 0, 0, 0));
        // sichtbar: bleibt
        assert_eq!((f.bild, f.bildzyklus, f.kletterstand, f.feinx, f.feiny), (6, 2, 1, 803, 811));
        assert_eq!((f.gelaendehoehe, f.gebaeudehoehe, f.teilzustand, f.getoetet), (40, 9, 1, 1));
        assert_eq!((f.nr, f.besitzer, f.x, f.y, f.leben, f.zustand), (7, 2, 100, 101, 900, 6));
        // Ziele, Wege, innere Zaehler: weg
        assert_eq!((f.ziel, f.zielx, f.ziely, f.zieluid, f.mauerfeld, f.mauerx, f.mauery, f.nahangreifer), (0, 0, 0, 0, 0, 0, 0, 0));
        assert_eq!((f.schussziel_uid, f.naechstesfeld, f.schussx, f.schussy, f.schussz), (0, 0, 0, 0, 0));
        assert_eq!((f.wegindex, f.weglaenge, f.feindabstand, f.planx, f.plany, f.schusseinheit, f.tempo, f.wegbedarf), (0, 0, 0, 0, 0, 0, 0, 0));
    }

    #[test]
    fn graben_bits_trennen_geplant_und_ausgehoben() {
        assert_eq!(graben_bits(0x8000), 0);
        assert_eq!(graben_bits(0x4000 | 0x8000), 1);
        assert_eq!(graben_bits(0x4000_8000), 2);
        assert_eq!(graben_bits(0x4000_4000), 3);
    }

    #[test]
    fn openshc_grenzen_fuer_einheiten_und_gebaeude_sind_exklusiv_und_gekappt() {
        // UnitsState.hpp:64 `Unit units[2500]`, updateUnits.cpp:62-68 `maxUnitCount = highestActiveSlot + 1`
        assert!(einheiten_bereich(-5).is_empty());
        assert!(einheiten_bereich(0).is_empty());
        assert!(einheiten_bereich(1).is_empty());
        assert_eq!(einheiten_bereich(2), 1..2);
        assert_eq!(einheiten_bereich(10), 1..10); // exclusive: highest visited ID is 9, never 10
        assert_eq!(einheiten_bereich(2500), 1..2500); // highest visited ID is 2499
        assert_eq!(einheiten_bereich(9999), 1..2500); // capped strictly below units[2500]

        // BuildingsState.hpp:45 `Building buildings[2000]`, countFarms.cpp:14 `buildingID < maxBuildingsCount`
        assert!(gebaeude_bereich(-1).is_empty());
        assert!(gebaeude_bereich(0).is_empty());
        assert!(gebaeude_bereich(1).is_empty());
        assert_eq!(gebaeude_bereich(2), 1..2);
        assert_eq!(gebaeude_bereich(2000), 1..2000); // highest visited ID is 1999
        assert!(gebaeude_bereich(2001).is_empty(), "above BuildingsState::buildings[2000] rejected");
        assert!(gebaeude_bereich(4000).is_empty(), "old 4000 upper bound must no longer pass");
    }

    #[test]
    fn neue_epoche_gibt_keinen_alarm() {
        let jetzt = vec![0, 1, 2, 0];
        let a = graben_vergleich(&[], &jetzt);
        assert!(a.neu_geplant.is_empty() && a.neu_ausgehoben.is_empty());
        assert_eq!((a.geplant, a.ausgehoben), (1, 1));
    }

    #[test]
    fn neu_geplant_und_ausgehoben_werden_gemeldet() {
        let a = graben_vergleich(&[0, 1, 0, 2], &[1, 3, 0, 0]);
        assert_eq!(a.neu_geplant, vec![0]);
        assert_eq!(a.neu_ausgehoben, vec![1]);
        assert_eq!(a.weg, 1);
    }

    #[test]
    fn zuschuetten_und_planung_loeschen_werden_gemeldet() {
        // Feld 0: ausgehoben -> leer (zugeschuettet); Feld 1: geplant -> leer (geloescht); Feld 2: geplant -> ausgehoben
        let a = graben_vergleich(&[2, 1, 1], &[0, 0, 2]);
        assert_eq!(a.zugeschuettet, vec![0]);
        assert_eq!(a.plan_geloescht, 1);
        assert_eq!(a.neu_ausgehoben, vec![2]);
        assert_eq!(a.weg, 2);
    }

    #[test]
    fn feld_nach_xy_wie_gemessen() {
        // gemessene Zeilentabelle 20.10.: y 0 -> (199, 0), y 1 -> (198, 2), y 2 -> (197, 6)
        let zeilen = [(199, 0), (198, 2), (197, 6), (196, 12)];
        assert_eq!(feld_xy_aus(&zeilen, 0), Some((199, 0)));
        assert_eq!(feld_xy_aus(&zeilen, 1), Some((200, 0)));
        assert_eq!(feld_xy_aus(&zeilen, 2), Some((198, 1)));
        assert_eq!(feld_xy_aus(&zeilen, 7), Some((198, 2)));
    }

    #[test]
    fn feld_aus_ist_die_umkehrung_und_kennt_die_zeilenbreite() {
        let zeilen = [(199, 0), (198, 2), (197, 6), (196, 12)];
        for f in 0..12 {
            let (x, y) = feld_xy_aus(&zeilen, f).unwrap();
            assert_eq!(feld_aus(&zeilen, x, y), Some(f));
        }
        assert_eq!(feld_aus(&zeilen, 198, 0), None);   // links vor der Zeile
        assert_eq!(feld_aus(&zeilen, 201, 0), None);   // rechts nach der Zeile (Zeile 0 hat 2 Felder)
        assert_eq!(feld_aus(&zeilen, 5, -1), None);
    }

    #[test]
    fn epoch_reset_clears_unit_state_history_and_prevents_carryover() {
        let mut w = Welt::neu();
        w.graben = vec![1, 2];
        w.roh = vec![0x4000, 0x4000_0000];
        w.einheiten = vec![Einheit { nr: 12, uid: 901, typ: 24, zustand: 101, ..Default::default() }];
        w.record_unit_history(vec![(12, 901, 101)]);
        w.blind.push(Blind {
            nr: 12, art_vorher: 24, art: 24, logik: 1, stirbt: 0, zustand: 0, leben: 1000, plaetze: 20,
        });

        // Before epoch reset, same (slot, uid) carries over nonzero state across single zero tick.
        assert_eq!(w.resolve_unit_state(12, 901, 0), 101);
        assert_eq!(previous_for_unit(&w.vorher_zustand, 12, 901), Some(101));

        // Epoch reset clears moat buffers AND all unit-state history arrays.
        w.epoche();
        assert!(w.graben.is_empty());
        assert!(w.roh.is_empty());
        assert!(w.vorher.is_empty());
        assert!(w.vorher_zustand.is_empty());
        assert!(w.vorher_roh.is_empty());
        assert!(w.blind.is_empty());

        // After epoch reset, even identical slot + UID with raw state 0 MUST NOT inherit prior state.
        assert_eq!(w.resolve_unit_state(12, 901, 0), 0);
        assert_eq!(w.resolve_unit_state(12, 902, 0), 0);
        assert_eq!(previous_for_unit(&w.vorher_zustand, 12, 901), None);
    }

    #[test]
    fn reused_unit_slot_with_new_uid_never_inherits_old_nonzero_state() {
        let mut w = Welt::neu();
        // Tick T: slot 12 holds unit UID 901 (e.g. Shield) in active nonzero state 101.
        w.einheiten = vec![Einheit { nr: 12, uid: 901, typ: 60, zustand: 101, ..Default::default() }];
        w.record_unit_history(vec![(12, 901, 101)]);

        // Same unit (slot 12, UID 901) with one tick of raw state 0 carries over 101 (Kern 155).
        assert_eq!(w.resolve_unit_state(12, 901, 0), 101);
        assert_eq!(previous_for_unit(&w.vorher_zustand, 12, 901), Some(101));

        // Slot 12 reused in the SAME epoch by a brand-new unit UID 902 (e.g. Archer) with initial state 0:
        // MUST stay 0 and MUST NOT inherit UID 901's old nonzero state or trigger prior-state lookup!
        assert_eq!(w.resolve_unit_state(12, 902, 0), 0);
        assert_eq!(previous_for_unit(&w.vorher_zustand, 12, 902), None);

        // Zero UID (uninitialized) never inherits prior state either.
        w.einheiten = vec![Einheit { nr: 12, uid: 0, typ: 22, zustand: 5, ..Default::default() }];
        w.record_unit_history(vec![(12, 0, 5)]);
        assert_eq!(w.resolve_unit_state(12, 0, 0), 0);
        assert_eq!(previous_for_unit(&w.vorher_zustand, 12, 0), None);
    }
}
