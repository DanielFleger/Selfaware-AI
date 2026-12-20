//! Kern 191 (#367): worker state watch - measurement only, decides nothing.
//! Daniel 01.12.2026 18:30: "Du kannst doch einfach den status von jedem arbeiter in einer tabelle darstellen und diesen abfangen sodass
//! du immer genau weiß was jemadn macht"; 18:34: "baue das für alle mit allen status überhaupt für alle bauern".
//!
//! On while the file WATCH_FILE exists ("player <n>"). Every tick, for every living unit of that player whose type is a peasant or a
//! worker (WORKER_TYPES), it keeps (type, state, load); any change writes one line to WATCH_LOG:
//!   w <tick> <uid> <type> <state> <x> <y> <load> <workplace>
//! A peasant who becomes a worker keeps his uid and shows up as a type change. A unit that is no longer there (despawned, killed)
//! writes   gone <tick> <uid> <type> <state> <x> <y>   once. The meaning of each state per worker comes from the game code
//! (tools/research/worker_state_table.py), so this file stays a plain recorder.

use crate::welt::{UNITS, UNITS_STATE, UNIT_GROESSE};
use std::collections::BTreeMap;
use std::fs::OpenOptions;
use std::io::Write;

pub const WATCH_FILE: &str = "ucp/villagestudio/worker_watch.txt";
pub const WATCH_LOG: &str = "ucp/villagestudio/worker_watch.log";

/// UnitType of the peasant and of every worker that belongs to a building (enums_einheit_gebaeude.txt:2-37): peasant 1, woodcutter 3,
/// fletcher 4, hunter 6, quarry mason 7, quarry worker 8, quarry ox 9, pitchman 10, wheat 11, hops 12, apple 13, dairy 14, miller 15,
/// baker 16, brewer 17, poleturner 18, smith 19, armorer 20, tanner 21, iron miner 31, iron transport miner 32, innkeeper 36.
pub const WORKER_TYPES: [i16; 22] = [1, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 31, 32, 36]; // source: see comment above

const U_ALIVE: usize = 0x8C; // source: traeger.rs U_LEBT
const U_DYING: usize = 672; // source: traeger.rs U_STIRBT
const U_TYPE: usize = 0x8E; // source: traeger.rs U_TYP
const U_OWNER: usize = 0x96; // source: traeger.rs U_BESITZER
const U_UID: usize = 0x98; // source: traeger.rs U_KENNUNG
const U_STATE: usize = 0x2C0; // source: traeger.rs U_ZUSTAND
const U_LOAD: usize = 0x388; // source: traeger.rs U_TRAEGT, welt.rs ladung (u + 904)
const U_WORKPLACE: usize = 824; // source: welt.rs arbeitsplatz (u + 824)
const U_X: usize = 0xB6; // source: traeger.rs U_X (eighths of a tile)
const U_Y: usize = 0xB8; // source: traeger.rs U_Y

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Seen {
    pub typ: i16,
    pub state: i16,
    pub load: i16,
    pub workplace: i16,
    pub x: i32,
    pub y: i32,
}

/// The line for a unit seen this tick: on first sight and whenever type, state or load changed (position alone writes nothing).
pub fn change_line(old: Option<Seen>, now: Seen, uid: i32, tick: i32) -> Option<String> {
    if let Some(o) = old {
        if (o.typ, o.state, o.load) == (now.typ, now.state, now.load) {
            return None;
        }
    }
    Some(format!("w {} {} {} {} {} {} {} {}", tick, uid, now.typ, now.state, now.x, now.y, now.load, now.workplace))
}

/// The line for a unit that was watched and is not there any more.
pub fn gone_line(last: Seen, uid: i32, tick: i32) -> String {
    format!("gone {} {} {} {} {} {}", tick, uid, last.typ, last.state, last.x, last.y)
}

/// The watched player from the switch file ("player <n>"), None when the file is missing or unreadable.
pub fn player_from(text: &str) -> Option<i32> {
    let mut it = text.split_whitespace();
    match (it.next(), it.next()) {
        (Some("player"), Some(n)) => n.parse().ok().filter(|p| (1..=8).contains(p)),
        _ => None,
    }
}

unsafe fn read<T: Copy>(a: usize) -> T {
    unsafe { std::ptr::read_volatile(a as *const T) }
}

/// One tick for `player`: compares every worker with `seen`, returns the lines (also writes them to WATCH_LOG).
pub fn tick(seen: &mut BTreeMap<i32, Seen>, player: i32, tick: i32) -> Vec<String> {
    let mut lines = Vec::new();
    let mut here = std::collections::BTreeSet::new();
    unsafe {
        let max = read::<i32>(UNITS_STATE).clamp(0, 2499) as usize;
        for i in 1..max {
            let u = UNITS + i * UNIT_GROESSE;
            let typ = read::<i16>(u + U_TYPE);
            if read::<i16>(u + U_ALIVE) == 0 || read::<i16>(u + U_DYING) != 0 || read::<i16>(u + U_OWNER) as i32 != player
                || !WORKER_TYPES.contains(&typ) {
                continue;
            }
            let uid = read::<i32>(u + U_UID);
            let now = Seen {
                typ,
                state: read::<i16>(u + U_STATE),
                load: read::<i16>(u + U_LOAD),
                workplace: read::<i16>(u + U_WORKPLACE),
                x: (read::<i16>(u + U_X) as i32).div_euclid(8),
                y: (read::<i16>(u + U_Y) as i32).div_euclid(8),
            };
            if let Some(l) = change_line(seen.get(&uid).copied(), now, uid, tick) {
                lines.push(l);
            }
            seen.insert(uid, now);
            here.insert(uid);
        }
    }
    let gone: Vec<i32> = seen.keys().filter(|k| !here.contains(k)).copied().collect();
    for uid in gone {
        if let Some(last) = seen.remove(&uid) {
            lines.push(gone_line(last, uid, tick));
        }
    }
    if !lines.is_empty() {
        if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(WATCH_LOG) {
            for l in &lines {
                let _ = writeln!(f, "{}", l);
            }
        }
    }
    lines
}

#[cfg(test)]
mod tests {
    use super::*;

    fn s(typ: i16, state: i16, load: i16) -> Seen {
        Seen { typ, state, load, workplace: 4, x: 10, y: 20 }
    }

    #[test]
    fn first_sight_and_changes_only() {
        assert_eq!(change_line(None, s(1, 0, 0), 7, 5).as_deref(), Some("w 5 7 1 0 10 20 0 4"));
        assert_eq!(change_line(Some(s(1, 0, 0)), s(1, 0, 0), 7, 6), None);
        // a peasant becomes a woodcutter: same uid, new type
        assert_eq!(change_line(Some(s(1, 0, 0)), s(3, 9, 0), 7, 8).as_deref(), Some("w 8 7 3 9 10 20 0 4"));
        // only the load changes (picking up wood)
        assert_eq!(change_line(Some(s(3, 8, 0)), s(3, 8, 12), 7, 9).as_deref(), Some("w 9 7 3 8 10 20 12 4"));
    }

    #[test]
    fn position_alone_writes_nothing() {
        let mut moved = s(3, 1, 0);
        moved.x = 99;
        assert_eq!(change_line(Some(s(3, 1, 0)), moved, 7, 10), None);
    }

    #[test]
    fn gone_and_switch_file() {
        assert_eq!(gone_line(s(3, 9, 0), 7, 11), "gone 11 7 3 9 10 20");
        assert_eq!(player_from("player 1\n"), Some(1));
        assert_eq!(player_from("player 9"), None);
        assert_eq!(player_from("spieler 1"), None);
        assert_eq!(player_from(""), None);
    }

    #[test]
    fn every_worker_type_is_watched() {
        // the types the probe builds (probe_ketten.py PLAN) must all be in the list, plus the peasant
        for t in [1, 3, 4, 7, 8, 9, 11, 12, 14, 15, 16, 17, 18, 19, 20, 31, 32] {
            assert!(WORKER_TYPES.contains(&t), "type {} missing", t);
        }
    }
}
