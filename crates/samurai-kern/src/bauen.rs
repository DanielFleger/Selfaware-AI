//! Takt-Bauer (#367, docs/plans/Plan_Takt_Bauer.md). Daniel 30.11.2026 ~18:04 on "Dort kann die KI in jedem Takt Holz, Gold und die
//! Zuzugs-Uhr lesen und sofort bauen, ohne das Spiel anzuhalten": "das hört sich geil an bitte so bauen danke"; 18:11 "Ja, in den Kern".
//!
//! The plan (what, where, in which order) is made before tick 1 and comes as a file; this module only decides WHEN: every new tick it
//! reads stock, gold, people, popularity and the campground clock and sends the next plan entry in the first tick it can be paid,
//! buying wood with gold when wood is short (Daniel 29.11. 20:43), sending a refused build again on the next tick until it stands
//! (Daniel 29.11. 22:00), and selling apples down to the food the people eat in the next two weeks (Daniel 30.11. 17:40 "so viel
//! äpfel [verkaufen] dass deine beliebheit bei 100 bliebt"). Huts are plan entries like farms, built as soon as their wood is there
//! (Daniel 30.11. ~17:5x, decoupled from farms).
//!
//! The decision part (Plan::takt) is pure and tested offline; the reading/sending part (Bauer::takt_im_spiel) only runs in the game.

use std::fs::OpenOptions;
use std::io::Write;

/// Building types the builder may place (BuildingType, data/research/enums_einheit_gebaeude.txt lines 81/99/106/112) and the mapper the
/// build command takes for each (food_speed_run.py GRANARY/MARKET/FARM/HOVEL, used in all runs of 29.11.). Anything else is refused.
pub const ERLAUBT: [(i32, i16); 4] = [(72, 32), (80, 19), (77, 26), (54, 1)]; // source: see comment above
pub const TYP_MARKT: i16 = 26; // source: BT_MARKETPLACE, enums_einheit_gebaeude.txt:106
pub const TYP_LAGERPLATZ: i16 = 55; // source: BT_CAMPGROUND, enums_einheit_gebaeude.txt:135
pub const WARE_HOLZ: i32 = 2; // source: ware ids logik.lua:2958 (2 Holz, 13 Apfel, 15 Gold)
pub const WARE_APFEL: i32 = 13; // source: same
pub const WARE_GOLD: i32 = 15; // source: same
/// One buy click gives 5 goods (ProcessBuyOrSell 0x00465E60, Plan_Nahrung_Stufe1.md "Measured in the original", read 29.11.).
pub const KAUF_MENGE: i32 = 5; // source: see comment above
/// Eating: people x 3 per tick into a counter, one apple per 15000 (Wissensstand 13ac, cross-check 38 vs 36 measured 29.11.).
pub const ESSEN_JE_TAKT: i64 = 3; // source: see comment above
pub const ESSEN_EINHEIT: i64 = 15000; // source: see comment above
/// Popularity is computed only at a week change (updatePopularity 0x0045B830, Wissensstand 13z, read); one week = 200 ticks
/// (Wissensstand line 2800, measured). The reserve covers two weeks, so at any tick the stock still holds food at the next week
/// change and the one after. Derived, not measured - the journal writes popularity at every change to check it.
pub const RESERVE_TAKTE: i64 = 400; // time: two weeks of 200 ticks (Wissensstand.md:2800, measured), derived rule above
/// Fastest arrival of a peasant: the clock rises by 10 per tick from popularity 95 on and a peasant needs 2000 (Wissensstand 13z,
/// measured 02.11.) -> one per 200 ticks. The reserve also feeds those who can arrive within RESERVE_TAKTE (self-check 30.11.
/// 18:23: with only the people already there, the 20 start apples were sold before the first peasant came).
pub const ZUZUG_TAKTE: i64 = 200; // time: 2000 / 10 per tick, Wissensstand 13z (measured 02.11.)

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Eintrag {
    pub mapper: i32,
    pub typ: i16,
    pub x: i32,
    pub y: i32,
    pub groesse: i32,
    pub richtung: i32,
    /// not before this tick (the plan search may still set time gaps, e.g. Daniel's "half at once, the rest later")
    pub ab: i32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stand {
    Offen,
    /// sent in this tick; the game runs it on the next tick, so it is checked then
    Geschickt(i32),
    Steht,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Befehl {
    Bauen(usize),
    HolzKaufen,
    ApfelVerkaufen,
}

/// What the builder sees in one tick (read by Bauer::takt_im_spiel in the game, built by hand in the tests).
pub struct Lage<'a> {
    pub tick: i32,
    pub holz: i32,
    pub gold: i32,
    pub aepfel: i32,
    pub leute: i32,
    /// housing room (PlayerData +116) - caps the peasants that can still arrive
    pub platz: i32,
    pub markt: bool,
    /// gold for one buy click of wood (buyAndSalesPriceArray, read from the game every tick)
    pub holz_preis: i32,
    pub steht: &'a dyn Fn(&Eintrag) -> bool,
    /// (wood, gold) of a building type (buildingCosts table, read from the game)
    pub kosten: &'a dyn Fn(i16) -> (i32, i32),
}

pub struct Plan {
    pub eintraege: Vec<Eintrag>,
    pub stand: Vec<Stand>,
    pub versuche: Vec<u32>,
    /// why the first open entry waits (index, reason) - journalled only when it changes
    wartet: Option<(usize, &'static str)>,
    /// Kern 189 (Daniel 30.11.2026 21:03 "gut dann mache schalter dafür"): a line "schritte 1" in the plan file turns on the step
    /// lines of the apple farmers (traeger.rs, about 30,000 lines per run with 40 farmers) - for measuring runs only, off by default
    pub schritte: bool,
}

/// One sell click (getSellResourceAmount 0x00458940, measured 82/82 on 29.11. 16:58): 0-4 all, 5-49 -> 5, 50-99 -> 10,
/// 100-199 -> 20, 200+ -> 50. Same table as food_speed_run.sell_amount.
pub fn verkauf_menge(bestand: i32) -> i32 {
    match bestand {
        b if b < 5 => b,
        b if b < 50 => 5,
        b if b < 100 => 10,
        b if b < 200 => 20,
        _ => 50,
    }
}

/// Apples eaten in the next RESERVE_TAKTE ticks (rounded up) by the people there now plus those who can still arrive in that time
/// (at most one per ZUZUG_TAKTE, never more than the housing room).
pub fn reserve(leute: i32, platz: i32) -> i32 {
    let bald = (leute.max(0) as i64 + RESERVE_TAKTE / ZUZUG_TAKTE).min(platz.max(leute).max(0) as i64);
    let n = bald * ESSEN_JE_TAKT * RESERVE_TAKTE;
    ((n + ESSEN_EINHEIT - 1) / ESSEN_EINHEIT) as i32
}

impl Plan {
    /// Plan file: one entry per line "mapper typ x y groesse richtung gesendet ab" (ab = not before this tick; gesendet 1 = the run script already sent it while the
    /// game was held at tick 0; it is checked on the first tick like any sent entry). Empty lines and lines starting with '#' are skipped;
    /// a line "spieler N" sets the player, a line "schritte 1" turns on the farmers' step lines. Any (mapper, typ) outside ERLAUBT refuses the whole file.
    pub fn lesen(text: &str) -> Result<(Plan, i32), String> {
        let mut spieler = 1;
        let mut p = Plan { eintraege: Vec::new(), stand: Vec::new(), versuche: Vec::new(), wartet: None, schritte: false };
        for (nr, zeile) in text.lines().enumerate() {
            let z = zeile.trim();
            if z.is_empty() || z.starts_with('#') {
                continue;
            }
            let teile: Vec<&str> = z.split_whitespace().collect();
            if teile[0] == "schritte" {
                p.schritte = teile.get(1) == Some(&"1");
                continue;
            }
            if teile[0] == "spieler" {
                spieler = teile.get(1).and_then(|s| s.parse().ok()).ok_or(format!("Zeile {}: spieler ohne Zahl", nr + 1))?;
                continue;
            }
            let w: Result<Vec<i32>, _> = teile.iter().map(|s| s.parse::<i32>()).collect();
            let w = w.map_err(|_| format!("Zeile {}: keine Zahlen: {}", nr + 1, z))?;
            if w.len() != 8 {
                return Err(format!("Zeile {}: 8 Zahlen erwartet, {} gefunden", nr + 1, w.len()));
            }
            let e = Eintrag { mapper: w[0], typ: w[1] as i16, x: w[2], y: w[3], groesse: w[4], richtung: w[5], ab: w[7] };
            if !ERLAUBT.contains(&(e.mapper, e.typ)) {
                return Err(format!("Zeile {}: Gebaeude mapper {} typ {} nicht erlaubt", nr + 1, e.mapper, e.typ));
            }
            p.eintraege.push(e);
            p.stand.push(if w[6] == 1 { Stand::Geschickt(0) } else { Stand::Offen });
            p.versuche.push(w[6].clamp(0, 1) as u32);
        }
        Ok((p, spieler))
    }

    pub fn fertig(&self) -> bool {
        self.stand.iter().all(|s| *s == Stand::Steht)
    }

    /// One tick. Returns the game commands to send now and the journal lines.
    pub fn takt(&mut self, l: &Lage) -> (Vec<Befehl>, Vec<String>) {
        let mut befehle = Vec::new();
        let mut log = Vec::new();
        // 1. entries sent in an earlier tick: standing or refused (Daniel 22:00 "nachklicken": refused = open again, sent next)
        for i in 0..self.eintraege.len() {
            if let Stand::Geschickt(t) = self.stand[i] {
                if t < l.tick {
                    let e = self.eintraege[i];
                    if (l.steht)(&e) {
                        self.stand[i] = Stand::Steht;
                        log.push(format!("steht tick {} nr {} typ {} ({},{}) versuche {}", l.tick, i, e.typ, e.x, e.y, self.versuche[i]));
                    } else {
                        self.stand[i] = Stand::Offen;
                        log.push(format!("abgelehnt tick {} nr {} typ {} ({},{}) versuch {}", l.tick, i, e.typ, e.x, e.y, self.versuche[i]));
                    }
                }
            }
        }
        // 2. open entries in plan order, each in the first tick it can be paid; the first one that cannot be paid stops the walk
        // (the plan's order decides who gets wood and gold first - my choice, not Daniel's; the journal shows every wait)
        let (mut holz, mut gold) = (l.holz, l.gold);
        let mut warte: Option<(usize, &'static str)> = None;
        for i in 0..self.eintraege.len() {
            if self.stand[i] != Stand::Offen {
                continue;
            }
            let e = self.eintraege[i];
            if l.tick < e.ab {
                warte = Some((i, "noch nicht dran (Takt ab im Plan)"));
                break;
            }
            let (kh, kg) = (l.kosten)(e.typ);
            if gold < kg {
                warte = Some((i, "Gold fuer den Bau fehlt"));
                break;
            }
            let fehlt = kh - holz;
            if fehlt > 0 {
                if !l.markt {
                    warte = Some((i, "Holz fehlt, kein Markt zum Kaufen"));
                    break;
                }
                let klicks = (fehlt + KAUF_MENGE - 1) / KAUF_MENGE;
                if l.holz_preis <= 0 || gold - kg < klicks * l.holz_preis {
                    warte = Some((i, "Holz fehlt, Gold reicht nicht fuer Bau und Holz"));
                    break;
                }
                for _ in 0..klicks {
                    befehle.push(Befehl::HolzKaufen);
                }
                log.push(format!("kauf tick {} holz {}x{} fuer {} gold (fuer nr {}, hat holz {} gold {})", l.tick, klicks, KAUF_MENGE,
                                 klicks * l.holz_preis, i, holz, gold));
                // the wood is in stock on the next tick - the build goes then (queue order of buy and build in one tick not measured)
                warte = Some((i, "Holz gekauft, Bau im naechsten Takt"));
                break;
            }
            befehle.push(Befehl::Bauen(i));
            self.stand[i] = Stand::Geschickt(l.tick);
            self.versuche[i] += 1;
            holz -= kh;
            gold -= kg;
            log.push(format!("bau tick {} nr {} typ {} ({},{}) holz {} gold {} versuch {}", l.tick, i, e.typ, e.x, e.y, kh, kg, self.versuche[i]));
        }
        if warte != self.wartet {
            if let Some((i, grund)) = warte {
                log.push(format!("wartet tick {} nr {}: {} (holz {} gold {})", l.tick, i, grund, l.holz, l.gold));
            }
            self.wartet = warte;
        }
        // 3. selling (Daniel 17:40): one click per tick while the stock after the click still holds the two-week reserve
        if l.markt {
            let r = reserve(l.leute, l.platz);
            let m = verkauf_menge(l.aepfel);
            if m > 0 && l.aepfel - m >= r {
                befehle.push(Befehl::ApfelVerkaufen);
                log.push(format!("verkauf tick {} aepfel {} von {} (reserve {} fuer {} leute, platz {})", l.tick, m, l.aepfel, r, l.leute,
                                 l.platz));
            }
        }
        (befehle, log)
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// In the game: reading and sending

pub const PLANDATEI: &str = "ucp/villagestudio/kern_bauplan.txt";
pub const GELADEN: &str = "ucp/villagestudio/kern_bauplan.geladen.txt";
pub const JOURNAL: &str = "ucp/villagestudio/kern_bauen.txt";

const SPIELERDATEN: usize = 0x0115_BDF8; // source: PlayerData base, leitung.rs:34 / logik.lua status
const SD_SCHRITT: usize = 0x39F4; // source: same
const SD_WAREN: usize = 0x4D0; // source: same
const SD_BELIEBT: usize = 0x60; // source: logik.lua status 'beliebt' (PDs + 0x60)
const SD_LEUTE: usize = 8576; // source: logik.lua status 'leute' (PDs + 8576)
const SD_PLATZ: usize = 116; // source: logik.lua status 'platz' (PDs + 116)
const GEBAEUDE: usize = 0x00F9_8520; // source: DAT_BuildingsState, welt.rs:39
const G_SCHRITT: usize = 0x32C; // source: welt.rs (record size)
/// Building fields as welt.rs reads them (struct offset + 0x14): zustand +0xE4, typ +0xE6, besitzer +0xEA, x +0x102, y +0x104;
/// campgroundVclock struct +72 (struktur_Building.txt:55) -> +0x5C.
const G_ZUSTAND: usize = 0xE4; // source: welt.rs
const G_TYP: usize = 0xE6; // source: welt.rs
const G_BESITZER: usize = 0xEA; // source: welt.rs
const G_X: usize = 0x102; // source: welt.rs
const G_Y: usize = 0x104; // source: welt.rs
const G_VCLOCK: usize = 0x14 + 72; // source: struktur_Building.txt:55 + the 0x14 shift of welt.rs
/// buildingCosts[110] (BuildingCostStruct: wood +0, gold +16) at DAT_BuildingsState + 0x18C7D4 (strukturen_kern.txt:824); read in the
/// running game 30.11.2026 18:2x: hovel 5/0, granary 5/0, market 0/0, apple farm 3/15 - matches the costs measured 29.11.
const KOSTEN: usize = GEBAEUDE + 0x18_C7D4; // source: see comment above
/// buyAndSalesPriceArray: per ware (buy, sell) as i32 pairs, per 5 goods (read 30.11.2026 18:2x: wood 15/5, apples 40/15).
const PREISE: usize = 0x0117_CFD4; // source: see comment above
const UNITS_STATE: usize = 0x0138_7F38; // source: welt.rs:10
const UNITS: usize = 0x0138_854C; // source: welt.rs:11
const UNIT_GROESSE: usize = 1168; // source: welt.rs
const UT_BAUER: i16 = 1; // source: UT_PEASANT, enums_einheit_gebaeude.txt:2
/// Value at which the campground clock (+72) stands when no place is free. Measured 30.11.2026 run lauf40 (journal kern_bauen.txt):
/// it counts 0..49, drops 49 -> 0 at every arrival (every 200 ticks), and stays at 50 from tick 8800 on, when people = room = 42. The
/// 2000..4000 of Wissensstand 13z belong to another counter; with 4000 here the "uhr_voll" line never came (my error, fixed 18:3x).
const UHR_VOLL: i32 = 50; // source: see comment above
/// One journal line with the eyes at every month end, to compare the run month by month with the model (Daniel 30.11. 18:29: an open
/// point gets an expectation that the run checks - e.g. wood 40 at tick 800 if the tick-0 huts cost no wood).
const MONAT_TAKTE: i32 = 800; // time: one calendar month, measured 29.08. and 29.11. (food_speed_run MONTH_TICKS)

unsafe fn lies<T: Copy>(a: usize) -> T {
    unsafe { std::ptr::read_volatile(a as *const T) }
}

pub struct Bauer {
    pub plan: Plan,
    pub spieler: i32,
    letzter: i32,
    beliebt: i32,
    uhr: i32,
    uhr_steht_seit: Option<i32>,
    muessig: i32,
    aus: bool,
    fertig_gemeldet: bool,
}

/// Kern 185 (#367, Daniel 30.11.2026 20:26 "Ja, so" on the sheet lauf40m-erwartung-v2: "eine Zeile je Apfel-Lieferung (Takt, Menge)"):
/// `neu` is the goods ledger's running count of apples workers brought into the granary (in_by Worker + hidden_in). A rise since the
/// last call is a delivery line; the model compares these ticks with its own deliveries to learn where the farmers lose time.
pub fn lieferung(tick: i32, alt: &mut i64, neu: i64) -> Option<String> {
    if neu <= *alt {
        if neu < *alt {
            *alt = neu; // ledger reset (new game) - start again from its value
        }
        return None;
    }
    let menge = neu - *alt;
    *alt = neu;
    Some(format!("liefer tick {} menge {} summe {}", tick, menge, neu))
}

pub fn journal_zeile(zeile: String) {
    journal(&[zeile]);
}

fn journal(zeilen: &[String]) {
    if zeilen.is_empty() {
        return;
    }
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(JOURNAL) {
        for z in zeilen {
            let _ = writeln!(f, "{}", z);
        }
    }
}

impl Bauer {
    /// Loads the plan file if there is one and moves it to GELADEN, so one file serves exactly one game. No file -> None (Kern as before).
    pub fn laden(tick: i32) -> Option<Bauer> {
        let text = std::fs::read_to_string(PLANDATEI).ok()?;
        let _ = std::fs::rename(PLANDATEI, GELADEN);
        match Plan::lesen(&text) {
            Ok((plan, spieler)) => {
                journal(&[format!("plan tick {} spieler {} eintraege {}", tick, spieler, plan.eintraege.len())]);
                Some(Bauer { plan, spieler, letzter: tick - 1, beliebt: -1, uhr: -1, uhr_steht_seit: None, muessig: -1, aus: false,
                             fertig_gemeldet: false })
            }
            Err(f) => {
                journal(&[format!("plan tick {} abgewiesen: {}", tick, f)]);
                None
            }
        }
    }

    pub fn ist_aus(&self) -> bool {
        self.aus
    }

    /// Own buildings of the player: (typ, x, y, address).
    fn gebaeude(&self) -> Vec<(i16, i32, i32, usize)> {
        let mut v = Vec::new();
        unsafe {
            let n = lies::<i32>(GEBAEUDE + 8);
            if !(2..=4000).contains(&n) {
                return v;
            }
            for i in 1..n as usize {
                let b = GEBAEUDE + i * G_SCHRITT;
                if lies::<i16>(b + G_ZUSTAND) != 0 && lies::<i16>(b + G_BESITZER) as i32 == self.spieler {
                    v.push((lies::<i16>(b + G_TYP), lies::<i16>(b + G_X) as i32, lies::<i16>(b + G_Y) as i32, b));
                }
            }
        }
        v
    }

    /// Units on the footprint of a plan entry: "typ@x,y(besitzer)" each, or "keine".
    fn einheiten_auf(&self, e: &Eintrag) -> String {
        let mut v = Vec::new();
        unsafe {
            let max = lies::<i32>(UNITS_STATE).clamp(0, 2499) as usize;
            for i in 1..max {
                let u = UNITS + i * UNIT_GROESSE;
                if lies::<i16>(u + 0x8C) == 0 || lies::<i16>(u + 672) != 0 {
                    continue;
                }
                let (x, y) = ((lies::<i16>(u + 0xB6) as i32).div_euclid(8), (lies::<i16>(u + 0xB8) as i32).div_euclid(8)); // as welt.rs
                if x >= e.x && x < e.x + e.groesse && y >= e.y && y < e.y + e.groesse {
                    v.push(format!("{}@{},{}({})", lies::<i16>(u + 0x8E), x, y, lies::<i16>(u + 0x96)));
                }
            }
        }
        if v.is_empty() { "keine".to_string() } else { v.join(" ") }
    }

    fn bauern_ohne_arbeit(&self) -> i32 {
        let mut n = 0;
        unsafe {
            let max = lies::<i32>(UNITS_STATE).clamp(0, 2499) as usize;
            for i in 1..max {
                let u = UNITS + i * UNIT_GROESSE;
                if lies::<i16>(u + 0x8C) != 0 && lies::<i16>(u + 672) == 0 && lies::<i16>(u + 0x96) as i32 == self.spieler
                    && lies::<i16>(u + 0x8E) == UT_BAUER {
                    n += 1;
                }
            }
        }
        n
    }

    /// Every call; acts once per new tick. A tick that goes back is a new game: the builder stops (the next plan file starts it again).
    pub fn takt_im_spiel(&mut self, tick: i32) {
        if self.aus || tick == self.letzter {
            return;
        }
        if tick < self.letzter {
            journal(&[format!("ende tick {}: Takt ging zurueck (neue Partie), Bauer aus", tick)]);
            self.aus = true;
            return;
        }
        self.letzter = tick;
        let sp = self.spieler as usize;
        let pd = SPIELERDATEN + sp * SD_SCHRITT;
        let ware = |w: i32| unsafe { lies::<i32>(pd + SD_WAREN + w as usize * 4) };
        let geb = self.gebaeude();
        let mut log = Vec::new();
        // eyes (Daniel 18:04: wood, gold and the arrival clock every tick)
        let (beliebt, leute, platz) = unsafe { (lies::<i32>(pd + SD_BELIEBT), lies::<i32>(pd + SD_LEUTE), lies::<i32>(pd + SD_PLATZ)) };
        if beliebt != self.beliebt {
            log.push(format!("beliebt tick {} {} -> {}", tick, self.beliebt, beliebt));
            self.beliebt = beliebt;
        }
        if let Some(&(_, _, _, b)) = geb.iter().find(|g| g.0 == TYP_LAGERPLATZ) {
            let uhr = unsafe { lies::<i32>(b + G_VCLOCK) };
            if self.uhr >= 0 && uhr < self.uhr {
                log.push(format!("zuzug tick {} uhr {} -> {} leute {} platz {}", tick, self.uhr, uhr, leute, platz));
            }
            if uhr >= UHR_VOLL && self.uhr_steht_seit.is_none() {
                self.uhr_steht_seit = Some(tick);
                log.push(format!("uhr_voll tick {} leute {} platz {}: ein Bauer wartet auf einen Wohnplatz", tick, leute, platz));
            } else if uhr < UHR_VOLL && let Some(seit) = self.uhr_steht_seit.take() {
                log.push(format!("uhr_frei tick {} nach {} takten", tick, tick - seit));
            }
            self.uhr = uhr;
        }
        let muessig = self.bauern_ohne_arbeit();
        if tick % MONAT_TAKTE == 0 {
            log.push(format!("monat tick {} holz {} gold {} aepfel {} leute {} platz {} beliebt {} uhr {} ohne_arbeit {}", tick,
                             ware(WARE_HOLZ), ware(WARE_GOLD), ware(WARE_APFEL), leute, platz, beliebt, self.uhr, muessig));
        }
        if muessig != self.muessig {
            log.push(format!("ohne_arbeit tick {} {} -> {} (leute {})", tick, self.muessig, muessig, leute));
            self.muessig = muessig;
        }
        let steht = |e: &Eintrag| geb.iter().any(|g| g.0 == e.typ && g.1 == e.x && g.2 == e.y);
        let kosten = |typ: i16| unsafe {
            let k = KOSTEN + typ.max(0) as usize * 20;
            (lies::<i32>(k), lies::<i32>(k + 16))
        };
        let lage = Lage {
            tick,
            holz: ware(WARE_HOLZ),
            gold: ware(WARE_GOLD),
            aepfel: ware(WARE_APFEL),
            leute,
            platz,
            markt: geb.iter().any(|g| g.0 == TYP_MARKT),
            holz_preis: unsafe { lies::<i32>(PREISE + WARE_HOLZ as usize * 8) },
            steht: &steht,
            kosten: &kosten,
        };
        let (befehle, mut zeilen) = self.plan.takt(&lage);
        // next test for the open refusal cause (Daniel 30.11. 18:29: expect, then measure): on every refusal the units on the footprint.
        // Expectation from the game code: apple farmers walking through (isBuildingPlacementAllowedAtTile 0x004F9A60 refuses any unit
        // but a chicken; farmers walk through other farms, measured 29.11. 147/147)
        for z in zeilen.iter_mut().filter(|z| z.starts_with("abgelehnt ")) {
            if let Some(i) = z.split_whitespace().nth(4).and_then(|n| n.parse::<usize>().ok()) {
                if let Some(e) = self.plan.eintraege.get(i) {
                    z.push_str(&format!(" | auf der flaeche: {}", self.einheiten_auf(e)));
                }
            }
        }
        log.append(&mut zeilen);
        if !befehle.is_empty() && !crate::haende::absender_aktiv() {
            log.push(format!("halt tick {}: Absender-Umbau (B-94) fehlt - der Kern befiehlt nicht, Bauer aus", tick));
            self.aus = true;
            journal(&log);
            return;
        }
        for b in befehle {
            let (nr, werte) = match b {
                Befehl::Bauen(i) => {
                    let e = self.plan.eintraege[i];
                    (28, [e.x, e.y, e.mapper, e.groesse, e.richtung, 0])
                }
                Befehl::HolzKaufen => (38, [0, WARE_HOLZ, 0, 0, 0, 0]),
                Befehl::ApfelVerkaufen => (38, [1, WARE_APFEL, 0, 0, 0, 0]),
            };
            if let Err(f) = crate::haende::spielbefehl(nr, werte, self.spieler) {
                log.push(format!("fehler tick {} befehl {}: {}", tick, nr, f));
            }
        }
        // after the last build the builder keeps selling (self-check 30.11. 18:23: otherwise the granary fills up)
        if self.plan.fertig() && !self.fertig_gemeldet {
            log.push(format!("plan_fertig tick {}", tick));
            self.fertig_gemeldet = true;
        }
        journal(&log);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const FARM: Eintrag = Eintrag { mapper: 72, typ: 32, x: 180, y: 300, groesse: 10, richtung: 0, ab: 0 };
    const HUETTE: Eintrag = Eintrag { mapper: 54, typ: 1, x: 170, y: 330, groesse: 4, richtung: 0, ab: 0 };

    fn kosten(typ: i16) -> (i32, i32) {
        // the values read from the game on 30.11. (see KOSTEN)
        match typ {
            32 => (3, 15),
            1 | 19 => (5, 0),
            _ => (0, 0),
        }
    }

    fn plan(e: &[Eintrag]) -> Plan {
        Plan { eintraege: e.to_vec(), stand: vec![Stand::Offen; e.len()], versuche: vec![0; e.len()], wartet: None, schritte: false }
    }

    fn lage<'a>(tick: i32, holz: i32, gold: i32, steht: &'a dyn Fn(&Eintrag) -> bool) -> Lage<'a> {
        Lage { tick, holz, gold, aepfel: 0, leute: 0, platz: 10, markt: true, holz_preis: 15, steht, kosten: &kosten }
    }

    #[test]
    fn baut_wenn_holz_und_gold_da() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[FARM]);
        let (b, _) = p.takt(&lage(5, 3, 15, &nie));
        assert_eq!(b, vec![Befehl::Bauen(0)]);
        assert_eq!(p.stand[0], Stand::Geschickt(5));
    }

    #[test]
    fn gegenprobe_nichts_ohne_holz_und_gold() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[FARM]);
        let (b, log) = p.takt(&lage(5, 0, 14, &nie));
        assert!(b.is_empty());
        assert!(log.iter().any(|z| z.contains("Gold fuer den Bau fehlt")));
    }

    #[test]
    fn kauft_genau_das_fehlende_holz() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[HUETTE]);
        // hut needs 5 wood, 1 there -> 4 missing -> one click of 5 for 15 gold
        let (b, _) = p.takt(&lage(7, 1, 15, &nie));
        assert_eq!(b, vec![Befehl::HolzKaufen]);
        assert_eq!(p.stand[0], Stand::Offen);
        // next tick the wood is there -> build
        let (b, _) = p.takt(&lage(8, 6, 0, &nie));
        assert_eq!(b, vec![Befehl::Bauen(0)]);
    }

    #[test]
    fn gegenprobe_kein_kauf_ohne_gold_oder_markt() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[HUETTE]);
        let (b, _) = p.takt(&lage(7, 1, 14, &nie));
        assert!(b.is_empty());
        let mut l = lage(8, 1, 100, &nie);
        l.markt = false;
        let (b, log) = p.takt(&l);
        assert!(b.is_empty());
        assert!(log.iter().any(|z| z.contains("kein Markt")));
    }

    #[test]
    fn klickt_abgelehnten_bau_nach() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[FARM]);
        p.takt(&lage(5, 3, 15, &nie));
        let (b, log) = p.takt(&lage(6, 3, 15, &nie));
        assert!(log.iter().any(|z| z.starts_with("abgelehnt tick 6")));
        assert_eq!(b, vec![Befehl::Bauen(0)]);
        assert_eq!(p.versuche[0], 2);
    }

    #[test]
    fn gegenprobe_stehender_bau_kein_zweites_mal() {
        let nie = |_: &Eintrag| false;
        let immer = |_: &Eintrag| true;
        let mut p = plan(&[FARM]);
        p.takt(&lage(5, 3, 15, &nie));
        let (b, log) = p.takt(&lage(6, 3, 15, &immer));
        assert!(b.is_empty());
        assert!(log.iter().any(|z| z.starts_with("steht tick 6")));
        assert!(p.fertig());
    }

    #[test]
    fn huette_ohne_offene_farm_wird_gebaut() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[HUETTE]);
        let (b, _) = p.takt(&lage(1, 5, 0, &nie));
        assert_eq!(b, vec![Befehl::Bauen(0)]);
    }

    #[test]
    fn reihenfolge_erster_unbezahlbarer_haelt_den_rest() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[FARM, HUETTE]);
        // farm needs 15 gold, only 0 there; the hut would be payable but waits behind it (plan order)
        let (b, _) = p.takt(&lage(1, 5, 0, &nie));
        assert!(b.is_empty());
    }

    #[test]
    fn mehrere_bauten_in_einem_takt() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[FARM, FARM, HUETTE]);
        let (b, _) = p.takt(&lage(1, 11, 30, &nie));
        assert_eq!(b, vec![Befehl::Bauen(0), Befehl::Bauen(1), Befehl::Bauen(2)]);
        let mut p = plan(&[FARM, FARM, HUETTE]);
        // wood 10: two farms (6), hut needs 5, 4 left -> buy one click, but gold 30 - 30 = 0 -> waits
        let (b, _) = p.takt(&lage(1, 10, 30, &nie));
        assert_eq!(b, vec![Befehl::Bauen(0), Befehl::Bauen(1)]);
    }

    #[test]
    fn verkauf_laesst_reserve_stehen() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[]);
        let mut l = lage(1, 0, 0, &nie);
        l.leute = 10;
        l.platz = 10;
        // 10 people (room full, nobody can come) x 3 x 400 / 15000 = 0.8 -> 1 apple reserve
        assert_eq!(reserve(10, 10), 1);
        l.aepfel = 30;
        let (b, _) = p.takt(&l);
        assert_eq!(b, vec![Befehl::ApfelVerkaufen]);
    }

    #[test]
    fn gegenprobe_kein_verkauf_unter_reserve() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[]);
        let mut l = lage(1, 0, 0, &nie);
        l.leute = 200;
        l.platz = 200;
        // 200 x 3 x 400 / 15000 = 16 reserve; 20 apples - 5 = 15 < 16 -> no sale
        assert_eq!(reserve(200, 200), 16);
        l.aepfel = 20;
        let (b, _) = p.takt(&l);
        assert!(b.is_empty());
        l.aepfel = 21;
        let (b, _) = p.takt(&l);
        assert_eq!(b, vec![Befehl::ApfelVerkaufen]);
    }

    #[test]
    fn wartet_bis_takt_ab() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[Eintrag { ab: 1040, ..FARM }]);
        let (b, log) = p.takt(&lage(1039, 3, 15, &nie));
        assert!(b.is_empty());
        assert!(log.iter().any(|z| z.contains("noch nicht dran")));
        let (b, _) = p.takt(&lage(1040, 3, 15, &nie));
        assert_eq!(b, vec![Befehl::Bauen(0)]);
    }

    #[test]
    fn reserve_zaehlt_wer_noch_kommen_kann() {
        // nobody there yet, room 10: two peasants can arrive in 400 ticks -> 2 x 3 x 400 / 15000 = 0.16 -> 1 apple kept
        assert_eq!(reserve(0, 10), 1);
        // room full: nobody else can come
        assert_eq!(reserve(10, 10), 1);
        assert_eq!(reserve(9, 10), 1);
        // 100 people, room 120: 102 x 3 x 400 / 15000 = 8.16 -> 9
        assert_eq!(reserve(100, 120), 9);
    }

    #[test]
    fn gegenprobe_startaepfel_nicht_ganz_verkauft() {
        let nie = |_: &Eintrag| false;
        let mut p = plan(&[]);
        let mut l = lage(2, 0, 0, &nie);
        l.aepfel = 1;
        // one apple left, nobody there, room 10: it stays for the peasants about to come
        let (b, _) = p.takt(&l);
        assert!(b.is_empty());
    }

    #[test]
    fn verkauft_auch_nach_dem_letzten_bau() {
        let immer = |_: &Eintrag| true;
        let mut p = plan(&[FARM]);
        p.stand[0] = Stand::Steht;
        let mut l = lage(5000, 0, 0, &immer);
        l.aepfel = 200;
        let (b, _) = p.takt(&l);
        assert_eq!(b, vec![Befehl::ApfelVerkaufen]);
    }

    #[test]
    fn verkauf_menge_wie_im_spiel() {
        assert_eq!([3, 5, 49, 50, 99, 100, 199, 200].map(verkauf_menge), [3, 5, 5, 10, 10, 20, 20, 50]);
    }

    #[test]
    fn plan_datei_lesen_und_waechter() {
        let (p, sp) = Plan::lesen("# test\nspieler 1\n72 32 180 300 10 0 1 0\n54 1 170 330 4 0 0 0\n").unwrap();
        assert_eq!(sp, 1);
        assert_eq!(p.eintraege, vec![FARM, HUETTE]);
        assert_eq!(p.stand, vec![Stand::Geschickt(0), Stand::Offen]);
        // guard: a barracks or a wrong mapper/type pair refuses the whole file
        assert!(Plan::lesen("72 32 180 300 10 0 0 0\n86 25 1 1 10 0 0 0\n").is_err());
        assert!(Plan::lesen("72 1 180 300 10 0 0 0\n").is_err());
        assert!(Plan::lesen("72 32 180 300\n").is_err());
        // Kern 189: step lines only with "schritte 1", off without the line or with another value
        assert!(!p.schritte);
        assert!(Plan::lesen("schritte 1\n72 32 180 300 10 0 0 0\n").unwrap().0.schritte);
        assert!(!Plan::lesen("schritte 0\n72 32 180 300 10 0 0 0\n").unwrap().0.schritte);
        assert!(!Plan::lesen("schritte ja\n72 32 180 300 10 0 0 0\n").unwrap().0.schritte); // only exactly "1" turns it on
    }

    #[test]
    fn am_start_gesendetes_wird_im_ersten_takt_geprueft() {
        let (mut p, _) = Plan::lesen("72 32 180 300 10 0 1 0\n").unwrap();
        let nie = |_: &Eintrag| false;
        let (b, log) = p.takt(&lage(1, 3, 15, &nie));
        assert!(log.iter().any(|z| z.starts_with("abgelehnt tick 1")));
        assert_eq!(b, vec![Befehl::Bauen(0)]);
    }

    #[test]
    fn lieferung_nur_bei_zuwachs() {
        let mut alt = 0;
        assert_eq!(lieferung(10, &mut alt, 0), None);
        assert_eq!(lieferung(11, &mut alt, 3).as_deref(), Some("liefer tick 11 menge 3 summe 3"));
        assert_eq!(lieferung(12, &mut alt, 3), None);
        assert_eq!(lieferung(13, &mut alt, 7).as_deref(), Some("liefer tick 13 menge 4 summe 7"));
        assert_eq!(lieferung(14, &mut alt, 0), None); // ledger reset: no line, start from 0
        assert_eq!(lieferung(15, &mut alt, 2).as_deref(), Some("liefer tick 15 menge 2 summe 2"));
    }
}
