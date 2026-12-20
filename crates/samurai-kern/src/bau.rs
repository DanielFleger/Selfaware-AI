//! Bau-Zaehler (#368, docs/plans/Plan_Bau_Zaehler.md). Daniel 30.11.2026 19:01: "für warum kann etwas nicht gebaut werden/kann etwas
//! gebaut werden und ort wirklich mal ALLE gründe auflisten von terrain über darf nicht gebaut werden wegen wegweiser oder feindlichen
//! einheiten etc."; 19:07 "Ja, so bauen".
//!
//! logik.lua wraps checkBuildingCanBePlacedHere, placeBuilding and the cursor preview (core.hookCode) and reports every call to
//! samurai_bau_event with the game's own result (buildingPlacementFail, buildingPlacementFailReason). For a refused real build the
//! core reads, in the same call, every tile of the footprint and names the branch of isBuildingPlacementAllowedAtTile (0x004F9A60,
//! spiel_096.txt) that blocks it - the pure function `feld_zweig` below. Cross-check: if the game refuses with the tile reason
//! (BFRE_DEFAULT) and no tile blocks in the replica, the line says "grund_unbekannt" - then a branch is missing here.
//! Bit values read from the machine code of 0x004F9A60 on 30.11.2026 (capstone, Stronghold Crusader.exe of the Team-Liga instance).

use std::collections::BTreeMap;
use std::fs::OpenOptions;
use std::io::Write;
use std::sync::Mutex;

pub const JOURNAL: &str = "ucp/villagestudio/kern_bau.txt";
pub const SUMME: &str = "ucp/villagestudio/kern_bau_summe.txt";

// LogicLayer bits (test instructions in 0x004F9A60, read 30.11.2026)
pub const L_SEA: i32 = 0x1; // source: test bl,1 (decompile "is sea")
pub const L_PLAIN_FARM: i32 = 0x4; // source: test bl,4 (PLAIN1_AND_FARM)
pub const L_PITCH: i32 = 0x8; // source: test bl,8 with M_MAPPER_PITCH_DITCH
pub const L_BORDER: i32 = 0x30; // source: test bl,0x30 (L_BORDER | L_BORDER_EDGE)
pub const L_ROCK: i32 = 0x80; // source: (char)_tileLogic < 0; placeBuilding removes rocks on 0x80 with organism > 1999
pub const L_WALL: i32 = 0x100; // source: and ecx,0x100 (WALL_OR_GATEHOUSE); wall 0x100 measured 18.10.
pub const L_TREE: i32 = 0x3000; // source: test ebx,0x3000 (L_TREE | L_TREE_VARIATION)
pub const L_RIVER: i32 = 0x10_0000; // source: test ebx,0x100000 (L_RIVER)
pub const L_FORD: i32 = 0x20_0000; // source: test ebx,0x200000 (L_FORD)
pub const L_FIELD: i32 = 0x0F00_0000; // source: test ebx,0xf000000 (wheat | hop | apple | dairy field)
pub const L_BUILDING: i32 = 0x1000_0400; // source: test ebx,0x10000400 (L_BUILDING | L_KEEP_NON_MANOR_HOUSE)
pub const L_MARSH: i32 = 0x2000_0000; // source: test ebx,0x20000000 with property_6 (+0x554974)
pub const L_MOAT: i32 = 0x4000_0000; // source: test ebx,0x40000000 with property_7 (+0x554978); moat dug = 0x40000000 measured 20.10.
pub const UT_LORD: i16 = 55; // source: cmp word [eax+0x13885da],0x37 (UT_LORD, enums_einheit_gebaeude.txt:56)
pub const UT_CHICKEN: i16 = 62; // source: cmp word [ebp+0x13885da],0x3e (UT_CHICKEN, enums_einheit_gebaeude.txt:63)
pub const M_PITCH_DITCH: i32 = 99; // source: enum_mapper.txt M_MAPPER_PITCH_DITCH = 99
/// Gates and towers may stand on the player's own wall and are measured on DefaultHeightLayer (spiel_096.txt:18-38, 112-132);
/// mapper numbers from enum_mapper.txt (GATEHOUSE 100 ... POSTERN 104, TOWER1-5 110-114, GATE_WOOD1A-D 140-143, GATE_STONE1A-2B 144-147).
pub const TOR_TURM: [i32; 18] = [100, 101, 102, 103, 104, 110, 111, 112, 113, 114, 140, 141, 142, 143, 144, 145, 146, 147]; // source: see comment above

/// isAIPlayer 0x004010B0 (spiel_002.txt:693): not AI if currentPlayerFullIDArray[p] != -1, else AI if currentAIArray[p] != 0
/// (Pruefer 30.11. 19:20: the first version read only the first array and treated every AI as a human).
pub fn ist_ki(voll_id: i32, ki_feld: i32) -> bool {
    voll_id == -1 && ki_feld != 0
}

/// What the game reads for one tile (filled from memory in the game, by hand in the tests).
#[derive(Clone, Copy, Debug, Default)]
pub struct Feld {
    pub logik: i32,
    pub hoehe: i32,
    /// DefaultHeightLayer - used instead of hoehe for gates and towers on the player's own wall
    pub hoehe_standard: i32,
    pub gebaeude: i32,
    pub einheit: i32,
    pub einheit_typ: i16,
    pub einheit_besitzer: i16,
    pub einheit_waehlbar: bool,
    pub mauer_besitzer: i32,
    pub organismus: i32,
}

/// The building's placement settings the check set for this call (TileMapState fields, read right after the call).
#[derive(Clone, Copy, Debug, Default)]
pub struct Regeln {
    pub hoehe_grenze: i32,
    pub hoehe_min: i32,
    pub hoehe_diff: i32,
    pub prop4: i32,
    pub prop6: i32,
    pub prop7: i32,
}

/// The branch of isBuildingPlacementAllowedAtTile that refuses this tile for player `sp`, or None if the tile is allowed.
/// Order and conditions as in the decompile (spiel_096.txt); the tree type switch is not read (any tree counts as blocking in
/// single player, the decompile's default branch for GM_SOLITARY).
pub fn feld_zweig(f: &Feld, r: &Regeln, sp: i32, ki: bool, bau: i32) -> Option<String> {
    let eigene_mauer = f.logik & L_WALL != 0 && f.mauer_besitzer + 1 == sp;
    let h = if eigene_mauer && TOR_TURM.contains(&bau) { f.hoehe_standard } else { f.hoehe };
    if r.hoehe_grenze < 0 {
        if h < -r.hoehe_grenze {
            return Some(format!("hoehe {} unter {}", h, -r.hoehe_grenze));
        }
    } else if r.hoehe_grenze < h {
        return Some(format!("hoehe {} ueber {}", h, r.hoehe_grenze));
    }
    if r.hoehe_diff + r.hoehe_min < h {
        return Some(format!("hoehenunterschied {} > {}", h, r.hoehe_diff + r.hoehe_min));
    }
    if f.logik & L_PITCH != 0 && bau == M_PITCH_DITCH {
        return Some("pechgraben".into());
    }
    if f.gebaeude != 0 {
        return Some(format!("gebaeude {}", f.gebaeude));
    }
    if f.einheit != 0 {
        let blockt = if !ki {
            f.einheit_typ != UT_CHICKEN
        } else {
            f.einheit_typ == UT_LORD || (f.einheit_waehlbar && f.einheit_besitzer as i32 != sp)
        };
        if blockt {
            return Some(format!("einheit typ {} besitzer {} nr {}", f.einheit_typ, f.einheit_besitzer, f.einheit));
        }
    }
    let l = f.logik;
    if l & L_SEA != 0 {
        return Some("meer".into());
    }
    if l & L_BORDER != 0 {
        return Some("kartenrand".into());
    }
    if l & L_RIVER != 0 {
        return Some("fluss".into());
    }
    if l & L_WALL != 0 {
        if !eigene_mauer {
            return Some("fremde mauer".into());
        }
        if !TOR_TURM.contains(&bau) {
            return Some("mauer".into());
        }
    }
    if l & L_BUILDING != 0 {
        return Some("gebaeudeflaeche".into());
    }
    if l & L_PLAIN_FARM != 0 {
        return Some("flaeche 0x4 (PLAIN1_AND_FARM)".into());
    }
    if l & L_TREE != 0 && f.organismus != 0 && f.organismus < 2000 {
        return Some(format!("baum {}", f.organismus));
    }
    if l & L_FIELD != 0 {
        return Some("feldflaeche".into());
    }
    if l & L_FORD != 0 {
        return Some("furt".into());
    }
    if l & L_ROCK != 0 && r.prop4 == 0 {
        return Some("fels".into());
    }
    if l & L_MOAT != 0 && r.prop7 == 0 {
        return Some("graben".into());
    }
    if l & L_MARSH != 0 && r.prop6 == 0 {
        return Some("sumpf".into());
    }
    None
}

#[derive(Clone, Copy, Debug)]
pub struct Meldung {
    pub art: i32,
    pub spieler: i32,
    pub x: i32,
    pub y: i32,
    pub bau: i32,
    pub groesse: i32,
    pub fail: i32,
    pub grund: i32,
    pub zusammenhang: i32,
    pub gebaut: i32,
}

pub static MELDUNGEN: Mutex<Vec<(Meldung, Option<String>)>> = Mutex::new(Vec::new());

/// Sums per (player, art, context, fail, reason) - every call, also the preview and the AI search.
pub struct Buch {
    pub summe: BTreeMap<(i32, i32, i32, i32, i32), u64>,
    pub geschrieben: i32,
    pub tick: i32,
}

/// One journal line per real build attempt (context 1) and per placeBuilding call; preview and search only count.
pub fn zeile(tick: i32, m: &Meldung, felder: &Option<String>) -> Option<String> {
    let ctx = match m.zusammenhang {
        1 => "bau",
        2 => "vorschau",
        _ => "sonst",
    };
    if m.art == 1 && m.zusammenhang != 1 {
        return None;
    }
    let was = if m.art == 2 { "platziert" } else { "pruefung" };
    Some(format!("{} tick {} spieler {} bau {} ({},{}) groesse {} fail {} grund {} {} gebaut {}{}", was, tick, m.spieler, m.bau, m.x, m.y,
                 m.groesse, m.fail, m.grund, ctx, m.gebaut, felder.as_ref().map_or(String::new(), |f| format!(" | {}", f))))
}

impl Buch {
    pub const fn neu() -> Buch {
        Buch { summe: BTreeMap::new(), geschrieben: -1, tick: -1 }
    }

    pub fn zaehlen(&mut self, m: &Meldung) {
        *self.summe.entry((m.spieler, m.art, m.zusammenhang, m.fail, m.grund)).or_insert(0) += 1;
    }

    pub fn bericht(&self, tick: i32) -> String {
        let mut s = format!("kern_bau tick {} - Summe je spieler art(1 pruefung, 2 platziert) zusammenhang(1 bau, 2 vorschau, 0 sonst) fail grund\n", tick);
        for ((sp, art, ctx, fail, grund), n) in &self.summe {
            s.push_str(&format!("spieler {} art {} zusammenhang {} fail {} grund {}: {}\n", sp, art, ctx, fail, grund, n));
        }
        s
    }
}

pub fn journal(zeilen: &[String]) {
    if zeilen.is_empty() {
        return;
    }
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(JOURNAL) {
        for z in zeilen {
            let _ = writeln!(f, "{}", z);
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------------------------
// In the game: reading the tiles of a refused build in the same call

const TILEMAP: usize = 0x01A9_3208; // source: DAT_TileMapState, strukturen_global.txt:993
const T_LOGIK: usize = 0x16_5160; // source: struktur_TileMapState.txt:13 (LogicLayer +1462624), welt.rs LOGIK
const T_ORGANISMUS: usize = 1_947_024; // source: struktur_TileMapState.txt:18 (OrganismLayer, ushort)
const T_GEBAEUDE: usize = 2_107_824; // source: struktur_TileMapState.txt:19 (BuildingLayer, ushort)
const T_EINHEIT: usize = 0x23_D7E0; // source: struktur_TileMapState.txt:21 (UnitLayer +2349024), movzx in 0x004F9A60
const T_HOEHE: usize = 0x29_FA30; // source: struktur_TileMapState.txt:24 (HeightLayer +2751024), movzx in 0x004F9A60
const T_MAUER_BESITZER: usize = 0x2C_6E50; // source: struktur_TileMapState.txt:26 (WallOwnerLayer +2911824)
const T_GRENZE: usize = 0x55_4958; // source: buildingHeightLimit +5589336
const T_MIN: usize = 0x55_495C; // source: buildingMinHeight +5589340
const T_DIFF: usize = 0x55_4964; // source: buildingMaxHeightDifference +5589348
const T_PROP4: usize = 0x55_496C; // source: buildingPlacementProperty_4 +5589356
const T_PROP6: usize = 0x55_4974; // source: buildingPlacementProperty_6 +5589364
const T_PROP7: usize = 0x55_4978; // source: buildingPlacementProperty_7 +5589368
const UNITS: usize = 0x0138_854C; // source: welt.rs:11
const UNIT_GROESSE: usize = 1168; // source: welt.rs
const VOLL_ID: usize = 0x0191_DE10; // source: GameSynchronyState 0x0191D768 + 0x6A8 currentPlayerFullIDArray (strukturen_global.txt:1040)
const KI_FELD: usize = 0x0191_DE7C; // source: GameSynchronyState 0x0191D768 + 0x714 currentAIArray (strukturen_global.txt:1043)
const T_STANDARD_HOEHE: usize = 0x2B_3440; // source: struktur_TileMapState.txt:25 (DefaultHeightLayer +2831424)

unsafe fn lies<T: Copy>(a: usize) -> T {
    unsafe { std::ptr::read_volatile(a as *const T) }
}

/// Every refused tile of the footprint (x..x+size-1, y..y+size-1 - the footprint rule of all farm runs, checked by the cross-check)
/// with its branch; "grund_unbekannt" when the game refused with the tile reason and no tile blocks here.
pub fn felder_lesen(m: &Meldung) -> String {
    let zeilen: Vec<(i32, i32)> = crate::welt::zeilen_lesen();
    let r = unsafe {
        Regeln { hoehe_grenze: lies(TILEMAP + T_GRENZE), hoehe_min: lies(TILEMAP + T_MIN), hoehe_diff: lies(TILEMAP + T_DIFF),
                 prop4: lies(TILEMAP + T_PROP4), prop6: lies(TILEMAP + T_PROP6), prop7: lies(TILEMAP + T_PROP7) }
    };
    let p = m.spieler.clamp(0, 8) as usize * 4;
    let ki = unsafe { ist_ki(lies(VOLL_ID + p), lies(KI_FELD + p)) };
    let mut gruende: BTreeMap<String, u32> = BTreeMap::new();
    let mut gesperrt = 0;
    for dy in 0..m.groesse.clamp(1, 20) {
        for dx in 0..m.groesse.clamp(1, 20) {
            let Some(t) = crate::welt::feld_aus(&zeilen, m.x + dx, m.y + dy) else {
                *gruende.entry("ausserhalb der karte".into()).or_insert(0) += 1;
                gesperrt += 1;
                continue;
            };
            let f = unsafe {
                let einheit = lies::<u16>(TILEMAP + T_EINHEIT + t * 2) as i32;
                let u = UNITS + einheit as usize * UNIT_GROESSE;
                Feld {
                    logik: lies(TILEMAP + T_LOGIK + t * 4),
                    hoehe: lies::<u8>(TILEMAP + T_HOEHE + t) as i32,
                    hoehe_standard: lies::<u8>(TILEMAP + T_STANDARD_HOEHE + t) as i32,
                    gebaeude: lies::<u16>(TILEMAP + T_GEBAEUDE + t * 2) as i32,
                    einheit,
                    einheit_typ: if einheit != 0 { lies(u + 0x8E) } else { 0 },
                    einheit_besitzer: if einheit != 0 { lies(u + 0x96) } else { 0 },
                    einheit_waehlbar: einheit != 0 && lies::<u16>(u + 0x2A4) != 0, // cmp word [eax+0x13887f0] in 0x004F9A60
                    mauer_besitzer: (lies::<u8>(TILEMAP + T_MAUER_BESITZER + t) & 7) as i32,
                    organismus: lies::<u16>(TILEMAP + T_ORGANISMUS + t * 2) as i32,
                }
            };
            if let Some(g) = feld_zweig(&f, &r, m.spieler, ki, m.bau) {
                gesperrt += 1;
                let art = g.split(" nr ").next().unwrap_or(&g).to_string();
                *gruende.entry(art).or_insert(0) += 1;
            }
        }
    }
    if gesperrt == 0 {
        return if m.fail != 0 { "felder frei - grund_unbekannt (Sperre ausserhalb der Feld-Pruefung oder Zweig fehlt)".into() }
               else { "felder frei".into() };
    }
    let liste: Vec<String> = gruende.iter().map(|(g, n)| format!("{} x{}", g, n)).collect();
    // cross-check in both directions (Pruefer 19:20): the game built, but the replica blocks -> the replica is too strict
    let vorsatz = if m.fail == 0 { "nachbildung_zu_streng - " } else { "" };
    format!("{}{} felder gesperrt: {}", vorsatz, gesperrt, liste.join(", "))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn regeln() -> Regeln {
        // a farm on flat ground: limit and difference high enough, no special property
        Regeln { hoehe_grenze: 50, hoehe_min: 0, hoehe_diff: 50, prop4: 0, prop6: 0, prop7: 0 }
    }

    #[test]
    fn freies_feld_geht() {
        assert_eq!(feld_zweig(&Feld::default(), &regeln(), 1, false, 72), None);
    }

    #[test]
    fn jede_einheit_sperrt_den_menschen_ausser_huhn() {
        let mut f = Feld { einheit: 7, einheit_typ: 13, einheit_besitzer: 1, ..Default::default() };
        assert!(feld_zweig(&f, &regeln(), 1, false, 72).unwrap().starts_with("einheit typ 13"));
        f.einheit_typ = 46; // rabbit
        assert!(feld_zweig(&f, &regeln(), 1, false, 72).is_some());
        f.einheit_typ = UT_CHICKEN;
        assert_eq!(feld_zweig(&f, &regeln(), 1, false, 72), None);
    }

    #[test]
    fn ki_sperren_nur_lord_und_fremde_waehlbare() {
        let mut f = Feld { einheit: 7, einheit_typ: 13, einheit_besitzer: 2, einheit_waehlbar: false, ..Default::default() };
        assert_eq!(feld_zweig(&f, &regeln(), 2, true, 72), None);
        f.einheit_typ = UT_LORD;
        assert!(feld_zweig(&f, &regeln(), 2, true, 72).is_some());
        f.einheit_typ = 22;
        f.einheit_besitzer = 1;
        f.einheit_waehlbar = true;
        assert!(feld_zweig(&f, &regeln(), 2, true, 72).is_some());
    }

    #[test]
    fn gelaende_zweige() {
        let r = regeln();
        let mit = |logik: i32| feld_zweig(&Feld { logik, ..Default::default() }, &r, 1, false, 72);
        assert_eq!(mit(L_SEA).as_deref(), Some("meer"));
        assert_eq!(mit(0x10).as_deref(), Some("kartenrand"));
        assert_eq!(mit(L_RIVER).as_deref(), Some("fluss"));
        assert_eq!(mit(L_FIELD & 0x0400_0000).as_deref(), Some("feldflaeche"));
        assert_eq!(mit(L_FORD).as_deref(), Some("furt"));
        assert_eq!(mit(L_ROCK).as_deref(), Some("fels"));
        assert_eq!(mit(L_MOAT).as_deref(), Some("graben"));
        assert_eq!(mit(L_MARSH).as_deref(), Some("sumpf"));
        assert_eq!(mit(0x1000_0000).as_deref(), Some("gebaeudeflaeche"));
        // a tree bit without an organism does not block (the game checks OrganismLayer too)
        assert_eq!(mit(L_TREE), None);
        assert!(feld_zweig(&Feld { logik: 0x1000, organismus: 12, ..Default::default() }, &r, 1, false, 72).unwrap().starts_with("baum"));
    }

    #[test]
    fn eigenschaften_erlauben_fels_graben_sumpf() {
        let r = Regeln { prop4: 1, prop6: 1, prop7: 1, ..regeln() };
        for l in [L_ROCK, L_MOAT, L_MARSH] {
            assert_eq!(feld_zweig(&Feld { logik: l, ..Default::default() }, &r, 1, false, 72), None);
        }
    }

    #[test]
    fn hoehe_und_mauer() {
        let r = Regeln { hoehe_grenze: 10, ..regeln() };
        assert!(feld_zweig(&Feld { hoehe: 11, ..Default::default() }, &r, 1, false, 72).unwrap().starts_with("hoehe"));
        let f = Feld { logik: L_WALL, mauer_besitzer: 1, ..Default::default() };
        assert_eq!(feld_zweig(&f, &regeln(), 1, false, 72).as_deref(), Some("fremde mauer"));
        let f = Feld { logik: L_WALL, mauer_besitzer: 0, ..Default::default() };
        assert_eq!(feld_zweig(&f, &regeln(), 1, false, 72).as_deref(), Some("mauer"));
    }

    #[test]
    fn ki_erkennung_wie_isaiplayer() {
        assert!(!ist_ki(1, 0));
        assert!(!ist_ki(1, 5));
        assert!(ist_ki(-1, 3));
        assert!(!ist_ki(-1, 0));
    }

    #[test]
    fn pechgraben_nur_fuer_den_graben() {
        let f = Feld { logik: L_PITCH, ..Default::default() };
        assert_eq!(feld_zweig(&f, &regeln(), 1, false, M_PITCH_DITCH).as_deref(), Some("pechgraben"));
        assert_eq!(feld_zweig(&f, &regeln(), 1, false, 72), None);
    }

    #[test]
    fn tor_und_turm_auf_eigener_mauer() {
        let f = Feld { logik: L_WALL, mauer_besitzer: 0, hoehe: 40, hoehe_standard: 5, ..Default::default() };
        let r = Regeln { hoehe_grenze: 10, ..regeln() };
        // a tower on the own wall: default height 5 counts, the wall does not block
        assert_eq!(feld_zweig(&f, &r, 1, false, 110), None);
        // a farm on the same tile: height 40 over 10
        assert!(feld_zweig(&f, &r, 1, false, 72).unwrap().starts_with("hoehe"));
        // a tower on a foreign wall
        let g = Feld { mauer_besitzer: 2, ..f };
        assert_eq!(feld_zweig(&g, &regeln(), 1, false, 110).as_deref(), Some("fremde mauer"));
    }

    #[test]
    fn zeile_nur_fuer_echte_bauversuche() {
        let m = Meldung { art: 1, spieler: 1, x: 5, y: 6, bau: 72, groesse: 10, fail: 1, grund: 0, zusammenhang: 2, gebaut: 0 };
        assert_eq!(zeile(9, &m, &None), None);
        let m = Meldung { zusammenhang: 1, ..m };
        assert!(zeile(9, &m, &Some("x".into())).unwrap().starts_with("pruefung tick 9 spieler 1 bau 72 (5,6)"));
        let m = Meldung { art: 2, zusammenhang: 0, ..m };
        assert!(zeile(9, &m, &None).unwrap().starts_with("platziert"));
    }

    #[test]
    fn summe_zaehlt_alles() {
        let mut b = Buch::neu();
        let m = Meldung { art: 1, spieler: 1, x: 0, y: 0, bau: 72, groesse: 10, fail: 1, grund: 17, zusammenhang: 2, gebaut: 0 };
        b.zaehlen(&m);
        b.zaehlen(&m);
        assert!(b.bericht(1).contains("spieler 1 art 1 zusammenhang 2 fail 1 grund 17: 2"));
    }
}
