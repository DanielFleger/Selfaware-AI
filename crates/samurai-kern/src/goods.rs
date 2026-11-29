//! Goods ledger (#367, Kern 173). Daniel 29.11.2026 13:21: "Ich hätte lieber dass es eigens abliest welche ressourcen ein
//! spieler hat dann hätten wir den block maximal als vergleich ... jede Ressource zählbar einzeln damit ich zu jeder zeit sagen
//! kann wie viel Nahrung wurde im spiel in den kornspeicher gebracht, wie viele ressourcen auf das vorratslager und wie viele
//! waffen in die waffenkammer egal ob man danach neubaut/abreißt/hinzufügt/abändert durch verkauf/kauf/trade etc."
//!
//! Every tick the core reads the 25 goods slots of every own store (stockpile, granary, armory: buildings[nr].resources[25])
//! and compares each slot with the tick before:
//!   more than before  -> brought_in for that ware
//!   less than before  -> taken_out (eaten, sold, fetched, stolen)
//!   store gone        -> its last content goes to lost_with_store; brought_in never shrinks
//! Gold lives in no store; it is counted from the player total currentResources[15] the same way.
//! Two cross-checks: the sum over own stores must equal the player total for every ware but gold, and brought_in can be put
//! next to the end-screen table (finalFoodProduced etc.), which counts only own production.
//! Measuring is not reading (Daniel 29.11.2026 13:25): "Wir müssen hier klar unterscheiden zwischen dass Wir als developer klar
//! alle zahlen wissen müssen/auszählen müssen und was die KI liest ... beim datensammeln NIEMALS einschränken auf so eine
//! menschengemachte regel wie \"fairness\" ... Wir können später immer noch sagen - Fairness hat die und die filter für daten die
//! die ki nicht lesen kann." So every player is counted (ALL_PLAYERS); the ledger feeds the file for developers only and no
//! decision. Whatever the AI may read goes through a fairness filter later (docs/FAIRNESS.md R3).
//! Measurement only - nothing here gives an order.

use std::collections::BTreeMap;

pub const WARES: usize = 25;
pub const PLAYERS: usize = 9;
/// every player slot 0..8 - measurement is never restricted (Daniel 13:25)
pub const ALL_PLAYERS: u32 = (1u32 << PLAYERS) - 1;
pub const GOLD: usize = 15;
pub const STOCKPILE: i16 = 10;
pub const ARMORY: i16 = 11;
pub const GRANARY: i16 = 19;
/// RT_BREAD, RT_CHEESE, RT_MEAT, RT_APPLE - the four that raise finalFoodProduced (ale does not, UpdateBrewer)
pub const FOOD: [usize; 4] = [10, 11, 12, 13];
/// RT_BOW .. RT_IRONARMOR
pub const WEAPONS: [usize; 8] = [17, 18, 19, 20, 21, 22, 23, 24];
pub const WOOD: usize = 2;
pub const STONE: usize = 4;
pub const IRON: usize = 6;
pub const PITCH: usize = 7;

// Memory (same building fields as welt.rs: OpenSHC Building.hpp offset + 0x14 head)
const BUILDINGS: usize = 0x00F9_8520;
const B_STEP: usize = 0x32C;
const B_STATE: usize = 0xE4;
const B_TYPE: usize = 0xE6;
const B_OWNER: usize = 0xEA;
const B_UID: usize = 0xEC;
const B_GOODS: usize = 0x134;
// Player data (erstes_spiel.py PD): currentResources[25]
const PLAYER_DATA: usize = 0x0115_BDF8;
const PLAYER_STEP: usize = 0x39F4;
const P_GOODS: usize = 0x4D0;
// End-screen table: DAT_GameSynchronyState 0x0191D768 + finalResults 0x1095C4 (OpenSHC GameSynchronyState.hpp) - not yet
// measured in a running game
const FINAL_RESULTS: usize = 0x0191_D768 + 0x0010_95C4;
const F_FOOD: usize = 0x500;
const F_IRON: usize = 0x524;
const F_STONE: usize = 0x548;
const F_WOOD: usize = 0x56C;
const F_PITCH: usize = 0x590;
const F_WEAPONS: usize = 0x5C8;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Store {
    pub player: i16,
    pub nr: i32,
    pub uid: i32,
    pub kind: i16,
    pub goods: [i32; WARES],
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Flow {
    pub brought_in: i64,
    pub taken_out: i64,
    pub lost_with_store: i64,
}

impl Flow {
    pub const ZERO: Flow = Flow { brought_in: 0, taken_out: 0, lost_with_store: 0 };
}

/// End-screen counters per player (finalResults), only for the cross-check
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Table {
    pub food: i32,
    pub wood: i32,
    pub stone: i32,
    pub iron: i32,
    pub pitch: i32,
    pub weapons: i32,
}

pub struct Ledger {
    prev: BTreeMap<(i32, i32), Store>,
    prev_gold: [i32; PLAYERS],
    /// players with a baseline (bit per player)
    started: u32,
    pub flows: [[Flow; WARES]; PLAYERS],
    pub start: [[i32; WARES]; PLAYERS],
    pub ticks: u64,
    /// ticks in which the sum over own stores differed from the player total (any ware but gold)
    pub mismatch_ticks: [u64; PLAYERS],
    /// last difference seen: (tick, ware, sum over stores, player total)
    pub last_mismatch: [Option<(i32, usize, i32, i32)>; PLAYERS],
}

pub fn is_store(kind: i16) -> bool {
    kind == STOCKPILE || kind == ARMORY || kind == GRANARY
}

fn in_mask(player: i16, mask: u32) -> bool {
    (0..PLAYERS as i16).contains(&player) && mask & (1u32 << player) != 0
}

impl Ledger {
    pub const fn new() -> Self {
        Ledger {
            prev: BTreeMap::new(),
            prev_gold: [0; PLAYERS],
            started: 0,
            flows: [[Flow::ZERO; WARES]; PLAYERS],
            start: [[0; WARES]; PLAYERS],
            ticks: 0,
            mismatch_ticks: [0; PLAYERS],
            last_mismatch: [None; PLAYERS],
        }
    }

    /// New match: everything starts again from the next observation
    pub fn reset(&mut self) {
        *self = Ledger::new();
    }

    fn add(&mut self, player: i16, ware: usize, delta: i64) {
        let f = &mut self.flows[player as usize][ware];
        if delta > 0 {
            f.brought_in += delta;
        } else if delta < 0 {
            f.taken_out += -delta;
        }
    }

    /// One tick: `stores` = all stores in the game (filtered here by `mask`), `totals` = currentResources of every player.
    pub fn observe(&mut self, tick: i32, mask: u32, stores: &[Store], totals: &[[i32; WARES]; PLAYERS]) {
        let mut current: BTreeMap<(i32, i32), Store> = BTreeMap::new();
        for s in stores.iter().filter(|s| is_store(s.kind) && in_mask(s.player, mask)) {
            current.insert((s.nr, s.uid), *s);
        }
        // baseline for players counted for the first time: their current stock is the start, not "brought in"
        let newcomers = mask & !self.started & ((1u32 << PLAYERS) - 1);
        for p in 0..PLAYERS {
            if newcomers & (1u32 << p) != 0 {
                for s in current.values().filter(|s| s.player as usize == p) {
                    for w in 0..WARES {
                        self.start[p][w] += s.goods[w];
                    }
                }
                self.start[p][GOLD] = totals[p][GOLD];
                self.prev_gold[p] = totals[p][GOLD];
            }
        }
        let started = self.started;
        let counted = |p: i16| p >= 0 && (p as usize) < PLAYERS && started & (1u32 << p) != 0;
        let prev = std::mem::take(&mut self.prev);
        for (key, s) in &current {
            match prev.get(key) {
                Some(old) if old.player == s.player => {
                    if counted(s.player) {
                        for w in 0..WARES {
                            self.add(s.player, w, s.goods[w] as i64 - old.goods[w] as i64);
                        }
                    }
                }
                Some(old) => {
                    // same building, new owner: gone for the old one, new for the new one
                    if counted(old.player) {
                        for w in 0..WARES {
                            self.flows[old.player as usize][w].lost_with_store += old.goods[w] as i64;
                        }
                    }
                    if counted(s.player) {
                        for w in 0..WARES {
                            self.add(s.player, w, s.goods[w] as i64);
                        }
                    }
                }
                None => {
                    if counted(s.player) {
                        for w in 0..WARES {
                            self.add(s.player, w, s.goods[w] as i64);
                        }
                    }
                }
            }
        }
        for (key, old) in &prev {
            if !current.contains_key(key) && counted(old.player) {
                for w in 0..WARES {
                    self.flows[old.player as usize][w].lost_with_store += old.goods[w] as i64;
                }
            }
        }
        for p in 0..PLAYERS {
            if self.started & (1u32 << p) != 0 && mask & (1u32 << p) != 0 {
                let d = totals[p][GOLD] as i64 - self.prev_gold[p] as i64;
                self.add(p as i16, GOLD, d);
                self.prev_gold[p] = totals[p][GOLD];
            }
        }
        // cross-check 1: sum over own stores = player total (gold excluded)
        for p in 0..PLAYERS {
            if mask & (1u32 << p) == 0 {
                continue;
            }
            for w in (0..WARES).filter(|&w| w != GOLD) {
                let sum: i32 = current.values().filter(|s| s.player as usize == p).map(|s| s.goods[w]).sum();
                if sum != totals[p][w] {
                    self.mismatch_ticks[p] += 1;
                    self.last_mismatch[p] = Some((tick, w, sum, totals[p][w]));
                    break;
                }
            }
        }
        self.started |= newcomers;
        self.prev = current;
        self.ticks += 1;
    }

    pub fn stock(&self, player: usize, ware: usize) -> i64 {
        let f = self.flows[player][ware];
        self.start[player][ware] as i64 + f.brought_in - f.taken_out - f.lost_with_store
    }

    pub fn brought_in_sum(&self, player: usize, wares: &[usize]) -> i64 {
        wares.iter().map(|&w| self.flows[player][w].brought_in).sum()
    }

    /// Text for ucp/villagestudio/kern_goods.txt: one line per counted player and ware with activity, then the check line.
    pub fn report(&self, tick: i32, mask: u32, table: &[Table; PLAYERS]) -> String {
        let mut out = String::new();
        for p in 0..PLAYERS {
            if mask & (1u32 << p) == 0 || self.started & (1u32 << p) == 0 {
                continue;
            }
            for w in 1..WARES {
                let f = self.flows[p][w];
                if f == Flow::ZERO && self.start[p][w] == 0 {
                    continue;
                }
                out.push_str(&format!("tick={} player={} ware={} start={} in={} out={} lost={} stock={}\n",
                                      tick, p, w, self.start[p][w], f.brought_in, f.taken_out, f.lost_with_store, self.stock(p, w)));
            }
            let t = table[p];
            out.push_str(&format!(
                "check tick={} player={} ticks={} food_in={} food_table={} wood_in={} wood_table={} stone_in={} stone_table={} \
                 iron_in={} iron_table={} pitch_in={} pitch_table={} weapons_in={} weapons_table={} store_vs_player_mismatch_ticks={} last_mismatch={}\n",
                tick, p, self.ticks, self.brought_in_sum(p, &FOOD), t.food, self.flows[p][WOOD].brought_in, t.wood,
                self.flows[p][STONE].brought_in, t.stone, self.flows[p][IRON].brought_in, t.iron, self.flows[p][PITCH].brought_in, t.pitch,
                self.brought_in_sum(p, &WEAPONS), t.weapons, self.mismatch_ticks[p],
                self.last_mismatch[p].map_or("-".to_string(), |(tk, w, s, tot)| format!("{}:{}:{}:{}", tk, w, s, tot))));
        }
        out
    }
}

unsafe fn i16_at(a: usize) -> i16 {
    unsafe { std::ptr::read_volatile(a as *const i16) }
}

unsafe fn i32_at(a: usize) -> i32 {
    unsafe { std::ptr::read_volatile(a as *const i32) }
}

/// All stores of the game this tick (filtering by player happens in Ledger::observe).
pub fn read_stores() -> Vec<Store> {
    let mut out = Vec::new();
    let count = unsafe { i32_at(BUILDINGS + 8) };
    if !(2..=4000).contains(&count) {
        return out;
    }
    for i in 1..count {
        let b = BUILDINGS + i as usize * B_STEP;
        unsafe {
            if i16_at(b + B_STATE) == 0 {
                continue;
            }
            let kind = i16_at(b + B_TYPE);
            if !is_store(kind) {
                continue;
            }
            let mut goods = [0i32; WARES];
            for (w, g) in goods.iter_mut().enumerate() {
                *g = i32_at(b + B_GOODS + w * 4);
            }
            out.push(Store { player: i16_at(b + B_OWNER), nr: i, uid: i32_at(b + B_UID), kind, goods });
        }
    }
    out
}

pub fn read_totals() -> [[i32; WARES]; PLAYERS] {
    let mut t = [[0i32; WARES]; PLAYERS];
    for (p, row) in t.iter_mut().enumerate() {
        for (w, v) in row.iter_mut().enumerate() {
            *v = unsafe { i32_at(PLAYER_DATA + p * PLAYER_STEP + P_GOODS + w * 4) };
        }
    }
    t
}

pub fn read_table() -> [Table; PLAYERS] {
    let mut t = [Table::default(); PLAYERS];
    for (p, row) in t.iter_mut().enumerate() {
        let at = |f: usize| unsafe { i32_at(FINAL_RESULTS + f + p * 4) };
        *row = Table { food: at(F_FOOD), wood: at(F_WOOD), stone: at(F_STONE), iron: at(F_IRON), pitch: at(F_PITCH), weapons: at(F_WEAPONS) };
    }
    t
}

#[cfg(test)]
mod tests {
    use super::*;

    const APPLE: usize = 13;

    fn store(player: i16, nr: i32, uid: i32, kind: i16, pairs: &[(usize, i32)]) -> Store {
        let mut goods = [0; WARES];
        for &(w, n) in pairs {
            goods[w] = n;
        }
        Store { player, nr, uid, kind, goods }
    }

    fn totals_of(stores: &[Store], gold: [i32; PLAYERS]) -> [[i32; WARES]; PLAYERS] {
        let mut t = [[0; WARES]; PLAYERS];
        for s in stores {
            for w in 0..WARES {
                t[s.player as usize][w] += s.goods[w];
            }
        }
        for p in 0..PLAYERS {
            t[p][GOLD] = gold[p];
        }
        t
    }

    fn step(l: &mut Ledger, tick: i32, mask: u32, stores: &[Store]) {
        l.observe(tick, mask, stores, &totals_of(stores, [0; PLAYERS]));
    }

    #[test]
    fn start_stock_is_not_brought_in() {
        let mut l = Ledger::new();
        step(&mut l, 1, 1 << 1, &[store(1, 5, 50, GRANARY, &[(APPLE, 7)])]);
        assert_eq!(l.start[1][APPLE], 7);
        assert_eq!(l.flows[1][APPLE], Flow::ZERO);
    }

    #[test]
    fn deliveries_and_rations_are_counted_apart() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 0)])]);
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 1)])]);
        step(&mut l, 3, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 4)])]);
        step(&mut l, 4, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 2)])]);
        assert_eq!(l.flows[1][APPLE], Flow { brought_in: 4, taken_out: 2, lost_with_store: 0 });
        assert_eq!(l.stock(1, APPLE), 2);
    }

    #[test]
    fn demolition_keeps_brought_in_and_new_store_counts_on() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[])]);
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 6)])]);
        step(&mut l, 3, m, &[]); // granary demolished with 6 apples inside
        step(&mut l, 4, m, &[store(1, 5, 51, GRANARY, &[])]); // slot 5 reused by a new granary (new uid)
        step(&mut l, 5, m, &[store(1, 5, 51, GRANARY, &[(APPLE, 3)]), store(1, 9, 90, GRANARY, &[(APPLE, 2)])]);
        assert_eq!(l.flows[1][APPLE], Flow { brought_in: 11, taken_out: 0, lost_with_store: 6 });
        assert_eq!(l.stock(1, APPLE), 5);
    }

    #[test]
    fn every_player_is_measured_but_only_stores_count() {
        let mut l = Ledger::new();
        let m = ALL_PLAYERS;
        step(&mut l, 1, m, &[store(2, 7, 70, GRANARY, &[]), store(1, 3, 30, 32, &[])]);
        step(&mut l, 2, m, &[store(2, 7, 70, GRANARY, &[(APPLE, 9)]), store(1, 3, 30, 32, &[(APPLE, 9)])]);
        assert_eq!(l.flows[2][APPLE].brought_in, 9); // Daniel 13:25: measuring is never restricted
        assert_eq!(l.flows[1][APPLE], Flow::ZERO); // apple farm (32) is no store
    }

    #[test]
    fn gold_is_counted_from_the_player_total() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        let mut gold = [0; PLAYERS];
        gold[1] = 100;
        l.observe(1, m, &[], &totals_of(&[], gold));
        gold[1] = 75;
        l.observe(2, m, &[], &totals_of(&[], gold));
        gold[1] = 130;
        l.observe(3, m, &[], &totals_of(&[], gold));
        assert_eq!(l.flows[1][GOLD], Flow { brought_in: 55, taken_out: 25, lost_with_store: 0 });
        assert_eq!(l.stock(1, GOLD), 130);
    }

    #[test]
    fn store_sum_differing_from_player_total_is_reported() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        let s = [store(1, 5, 50, STOCKPILE, &[(WOOD, 10)])];
        let mut t = totals_of(&s, [0; PLAYERS]);
        l.observe(1, m, &s, &t);
        assert_eq!(l.mismatch_ticks[1], 0);
        t[1][WOOD] = 12;
        l.observe(2, m, &s, &t);
        assert_eq!(l.mismatch_ticks[1], 1);
        assert_eq!(l.last_mismatch[1], Some((2, WOOD, 10, 12)));
    }

    #[test]
    fn report_puts_food_next_to_the_table() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[])]);
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 3), (10, 2)])]);
        let mut table = [Table::default(); PLAYERS];
        table[1].food = 5;
        let r = l.report(2, m, &table);
        assert!(r.contains("tick=2 player=1 ware=13 start=0 in=3 out=0 lost=0 stock=3"));
        assert!(r.contains("food_in=5 food_table=5"));
        assert!(!r.contains("player=2"));
    }

    #[test]
    fn reset_starts_a_new_match() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[])]);
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 4)])]);
        l.reset();
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 4)])]);
        assert_eq!(l.flows[1][APPLE], Flow::ZERO);
        assert_eq!(l.start[1][APPLE], 4);
    }
}
