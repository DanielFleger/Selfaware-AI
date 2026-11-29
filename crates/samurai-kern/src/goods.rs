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

/// Why a ware entered or left a store (Kern 174, Daniel 13:30 "das sollte es aber zeigen ... von einem arbeiter von einem
/// verbündeten, von einem Abriss eines gebäudes oder vom shop"; 13:47 "auf englisch"). Every way is listed in the sheet
/// SAI_2026-11-29_warenwege.html (71 functions of the game).
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Reason {
    Worker,
    MarketHuman,
    MarketAi,
    Ally,
    DemolishBuilding,
    DemolishWall,
    DemolishPitch,
    Eaten,
    BuildBuilding,
    BuildWall,
    Recruit,
    TowerRepair,
    Ammo,
    SpawnEntity,
    PlaceUnit,
    OwnerChange,
    Unknown,
}

pub const REASONS: usize = 17;
pub const ALL_REASONS: [Reason; REASONS] = [
    Reason::Worker, Reason::MarketHuman, Reason::MarketAi, Reason::Ally, Reason::DemolishBuilding, Reason::DemolishWall,
    Reason::DemolishPitch, Reason::Eaten, Reason::BuildBuilding, Reason::BuildWall, Reason::Recruit, Reason::TowerRepair,
    Reason::Ammo, Reason::SpawnEntity, Reason::PlaceUnit, Reason::OwnerChange, Reason::Unknown,
];

impl Reason {
    pub fn key(self) -> &'static str {
        match self {
            Reason::Worker => "worker",
            Reason::MarketHuman => "market_human",
            Reason::MarketAi => "market_ai",
            Reason::Ally => "ally",
            Reason::DemolishBuilding => "demolish_building",
            Reason::DemolishWall => "demolish_wall",
            Reason::DemolishPitch => "demolish_pitch",
            Reason::Eaten => "eaten",
            Reason::BuildBuilding => "build_building",
            Reason::BuildWall => "build_wall",
            Reason::Recruit => "recruit",
            Reason::TowerRepair => "tower_repair",
            Reason::Ammo => "ammo",
            Reason::SpawnEntity => "spawn_entity",
            Reason::PlaceUnit => "place_unit",
            Reason::OwnerChange => "owner_change",
            Reason::Unknown => "unknown",
        }
    }
}

/// Callers of processResourceGain (0x0041C310) and processResourceLoss (0x0041BD70): [start, end) = own start up to the start
/// of the next function in VillageStudio/lib/funktionen.csv (4,581 functions), computed 29.11.2026.
pub const CALLERS: [(u32, u32, Reason); 17] = [
    (0x0041_BFD0, 0x0041_C190, Reason::BuildBuilding),     // processPlacementResourceLossForBuildingType
    (0x0041_C190, 0x0041_C240, Reason::BuildWall),         // processWallBuildingLoss
    (0x0042_1D70, 0x0042_2230, Reason::DemolishBuilding),  // giveBackResourceForDestroyedBuilding
    (0x0043_81D0, 0x0043_87D0, Reason::PlaceUnit),         // PlaceUnit (Siege That)
    (0x0045_8AD0, 0x0045_8D50, Reason::Eaten),             // processFoodConsumption
    (0x0046_5E60, 0x0046_5F20, Reason::MarketHuman),       // ProcessBuyOrSell
    (0x0046_5F20, 0x0046_5F90, Reason::Ammo),              // TryAcquireAmmunitionOrPlanToBuyStone
    (0x0046_5F90, 0x0046_60B0, Reason::Ammo),              // SelectionReplenishAmmo
    (0x0046_6260, 0x0046_6320, Reason::TowerRepair),       // ProcessTowerRepair
    (0x0048_45B0, 0x0048_47B0, Reason::SpawnEntity),       // CommandSpawnEntity
    (0x004A_D7C0, 0x004A_D920, Reason::Ally),              // ProcessAllyRequestingGoods
    (0x004A_DDD0, 0x004A_E010, Reason::Ally),              // ProcessAllyGoodsRequest
    (0x004C_BFA0, 0x004C_C000, Reason::MarketAi),          // sellGoods
    (0x004C_C000, 0x004C_C070, Reason::MarketAi),          // buyGoods
    (0x0050_0E20, 0x0050_0EE0, Reason::DemolishWall),      // destroyWall
    (0x0050_0EE0, 0x0050_0F40, Reason::DemolishPitch),     // destroyPitch
    (0x0052_E960, 0x0052_EC10, Reason::Recruit),           // euroRecruit
];

/// Reason for a return address inside one of the callers; anything else is Unknown (and its address is kept).
pub fn reason_of(ret: u32) -> Reason {
    CALLERS.iter().find(|&&(a, b, _)| ret >= a && ret < b).map_or(Reason::Unknown, |&(_, _, r)| r)
}

/// One call of processResourceGain / processResourceLoss reported by the Lua detour.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Event {
    pub into_store: bool,
    pub player: i32,
    pub ware: i32,
    pub amount: i32,
    pub ret: u32,
    pub probe: bool,
}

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
    /// Kern 174: brought_in / taken_out split by reason
    pub in_by: [[[i64; REASONS]; WARES]; PLAYERS],
    pub out_by: [[[i64; REASONS]; WARES]; PLAYERS],
    /// reported by a detour but not seen in the stores (e.g. a purchase without room)
    pub in_reported_not_seen: [[i64; WARES]; PLAYERS],
    pub out_reported_not_seen: [[i64; WARES]; PLAYERS],
    /// events of the running tick, consumed by observe
    pending: Vec<(Event, Reason)>,
    /// return addresses outside every known caller: address -> count (a way we do not know yet)
    pub unknown_callers: BTreeMap<u32, u64>,
    /// events with impossible values (player, ware, amount) - never attributed
    pub invalid_events: u64,
    pub events: u64,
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
            in_by: [[[0; REASONS]; WARES]; PLAYERS],
            out_by: [[[0; REASONS]; WARES]; PLAYERS],
            in_reported_not_seen: [[0; WARES]; PLAYERS],
            out_reported_not_seen: [[0; WARES]; PLAYERS],
            pending: Vec::new(),
            unknown_callers: BTreeMap::new(),
            invalid_events: 0,
            events: 0,
        }
    }

    /// One detour report. Returns the reason index, -1 for impossible values, -2 for a probe call (counts nothing).
    pub fn event(&mut self, e: Event) -> i32 {
        self.events += 1;
        if !(0..PLAYERS as i32).contains(&e.player) || !(1..WARES as i32).contains(&e.ware) || !(1..=100_000).contains(&e.amount) {
            self.invalid_events += 1;
            return -1;
        }
        if e.probe {
            return -2;
        }
        let r = reason_of(e.ret);
        if r == Reason::Unknown {
            *self.unknown_callers.entry(e.ret).or_insert(0) += 1;
        }
        self.pending.push((e, r));
        r as i32
    }

    /// Split this tick's change of one player and ware over the reported reasons; the rest goes to `rest`.
    fn attribute(&mut self, p: usize, w: usize, into_store: bool, change: i64, rest: Reason) {
        let mut left = change;
        let mut reported_left = 0i64;
        let mine: Vec<(i64, Reason)> = self.pending.iter()
            .filter(|(e, _)| e.into_store == into_store && e.player as usize == p && e.ware as usize == w)
            .map(|(e, r)| (e.amount as i64, *r)).collect();
        for (amount, r) in mine {
            let take = amount.min(left);
            if into_store {
                self.in_by[p][w][r as usize] += take;
            } else {
                self.out_by[p][w][r as usize] += take;
            }
            left -= take;
            reported_left += amount - take;
        }
        if into_store {
            self.in_by[p][w][rest as usize] += left;
            self.in_reported_not_seen[p][w] += reported_left;
        } else {
            self.out_by[p][w][rest as usize] += left;
            self.out_reported_not_seen[p][w] += reported_left;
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
        let mut tick_in = [[0i64; WARES]; PLAYERS];
        let mut tick_out = [[0i64; WARES]; PLAYERS];
        for (key, s) in &current {
            match prev.get(key) {
                Some(old) if old.player == s.player => {
                    if counted(s.player) {
                        for w in 0..WARES {
                            let d = s.goods[w] as i64 - old.goods[w] as i64;
                            self.add(s.player, w, d);
                            if d > 0 {
                                tick_in[s.player as usize][w] += d;
                            } else {
                                tick_out[s.player as usize][w] -= d;
                            }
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
                            self.in_by[s.player as usize][w][Reason::OwnerChange as usize] += s.goods[w] as i64;
                        }
                    }
                }
                None => {
                    // a new store normally starts empty; content found in it has no known source
                    if counted(s.player) {
                        for w in 0..WARES {
                            self.add(s.player, w, s.goods[w] as i64);
                            self.in_by[s.player as usize][w][Reason::Unknown as usize] += s.goods[w] as i64;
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
                if d > 0 {
                    tick_in[p][GOLD] += d;
                } else {
                    tick_out[p][GOLD] -= d;
                }
                self.prev_gold[p] = totals[p][GOLD];
            }
        }
        // Kern 174: reasons - reported calls first, the rest of a store change is a worker; gold has no worker, its rest is unknown
        for p in 0..PLAYERS {
            if started & (1u32 << p) == 0 || mask & (1u32 << p) == 0 {
                continue;
            }
            for w in 1..WARES {
                let rest = if w == GOLD { Reason::Unknown } else { Reason::Worker };
                self.attribute(p, w, true, tick_in[p][w], rest);
                self.attribute(p, w, false, tick_out[p][w], rest);
            }
        }
        self.pending.clear();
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
                let mut reasons = String::new();
                for r in ALL_REASONS {
                    let (i, o) = (self.in_by[p][w][r as usize], self.out_by[p][w][r as usize]);
                    if i != 0 {
                        reasons.push_str(&format!(" in_{}={}", r.key(), i));
                    }
                    if o != 0 {
                        reasons.push_str(&format!(" out_{}={}", r.key(), o));
                    }
                }
                if self.in_reported_not_seen[p][w] != 0 {
                    reasons.push_str(&format!(" in_reported_not_seen={}", self.in_reported_not_seen[p][w]));
                }
                if self.out_reported_not_seen[p][w] != 0 {
                    reasons.push_str(&format!(" out_reported_not_seen={}", self.out_reported_not_seen[p][w]));
                }
                out.push_str(&format!("tick={} player={} ware={} start={} in={} out={} lost={} stock={}{}\n",
                                      tick, p, w, self.start[p][w], f.brought_in, f.taken_out, f.lost_with_store, self.stock(p, w), reasons));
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
        out.push_str(&format!("events tick={} total={} invalid={} unknown_callers={}\n", tick, self.events, self.invalid_events,
                              if self.unknown_callers.is_empty() { "-".to_string() } else {
                                  self.unknown_callers.iter().map(|(a, n)| format!("0x{:08X}:{}", a, n)).collect::<Vec<_>>().join(",") }));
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

    // ---- Kern 174: reasons ----

    fn ev(into_store: bool, player: i32, ware: usize, amount: i32, ret: u32) -> Event {
        Event { into_store, player, ware: ware as i32, amount, ret, probe: false }
    }

    const IN_MARKET: u32 = 0x0046_5E90; // inside ProcessBuyOrSell
    const IN_FOOD: u32 = 0x0045_8B00; // inside processFoodConsumption

    fn by_in(l: &Ledger, p: usize, w: usize, r: Reason) -> i64 {
        l.in_by[p][w][r as usize]
    }

    fn by_out(l: &Ledger, p: usize, w: usize, r: Reason) -> i64 {
        l.out_by[p][w][r as usize]
    }

    #[test]
    fn return_address_maps_to_its_caller() {
        assert_eq!(reason_of(IN_MARKET), Reason::MarketHuman);
        assert_eq!(reason_of(0x0046_5F20), Reason::Ammo); // end of ProcessBuyOrSell is exclusive
        assert_eq!(reason_of(0x004C_C010), Reason::MarketAi);
        assert_eq!(reason_of(0x0040_0000), Reason::Unknown);
    }

    #[test]
    fn purchase_and_worker_are_told_apart() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[])]);
        l.event(ev(true, 1, APPLE, 5, IN_MARKET));
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 7)])]); // 5 bought + 2 delivered in the same tick
        step(&mut l, 3, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 8)])]); // 1 delivered
        assert_eq!(by_in(&l, 1, APPLE, Reason::MarketHuman), 5);
        assert_eq!(by_in(&l, 1, APPLE, Reason::Worker), 3);
        assert_eq!(l.flows[1][APPLE].brought_in, 8);
    }

    #[test]
    fn reported_but_not_arrived_is_kept_apart() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[])]);
        l.event(ev(true, 1, APPLE, 5, IN_MARKET)); // no room: nothing booked
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[])]);
        assert_eq!(by_in(&l, 1, APPLE, Reason::MarketHuman), 0);
        assert_eq!(l.in_reported_not_seen[1][APPLE], 5);
    }

    #[test]
    fn eaten_and_fetched_are_told_apart() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 10)])]);
        l.event(ev(false, 1, APPLE, 1, IN_FOOD));
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 7)])]);
        assert_eq!(by_out(&l, 1, APPLE, Reason::Eaten), 1);
        assert_eq!(by_out(&l, 1, APPLE, Reason::Worker), 2);
    }

    #[test]
    fn unknown_caller_invalid_values_and_probes() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[])]);
        assert_eq!(l.event(ev(true, 1, APPLE, 2, 0x0040_1234)), Reason::Unknown as i32);
        assert_eq!(l.event(ev(true, 1, 30, 2, IN_MARKET)), -1); // ware 30 does not exist
        assert_eq!(l.event(ev(true, 12, APPLE, 2, IN_MARKET)), -1); // player 12 does not exist
        let mut probe = ev(false, 1, APPLE, 3, IN_FOOD);
        probe.probe = true;
        assert_eq!(l.event(probe), -2);
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 2)])]);
        assert_eq!(by_in(&l, 1, APPLE, Reason::Unknown), 2);
        assert_eq!(by_out(&l, 1, APPLE, Reason::Eaten), 0);
        assert_eq!(l.invalid_events, 2);
        assert_eq!(l.unknown_callers.get(&0x0040_1234), Some(&1));
    }

    #[test]
    fn gold_rest_is_unknown_not_worker() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        let mut gold = [0; PLAYERS];
        gold[1] = 100;
        l.observe(1, m, &[], &totals_of(&[], gold));
        gold[1] = 140;
        l.observe(2, m, &[], &totals_of(&[], gold));
        assert_eq!(by_in(&l, 1, GOLD, Reason::Unknown), 40);
        assert_eq!(by_in(&l, 1, GOLD, Reason::Worker), 0);
    }

    #[test]
    fn owner_change_has_its_own_reason() {
        let mut l = Ledger::new();
        let m = ALL_PLAYERS;
        step(&mut l, 1, m, &[store(2, 5, 50, GRANARY, &[(APPLE, 4)])]);
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 4)])]);
        assert_eq!(by_in(&l, 1, APPLE, Reason::OwnerChange), 4);
        assert_eq!(l.flows[2][APPLE].lost_with_store, 4);
    }

    #[test]
    fn report_names_the_reasons() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[])]);
        l.event(ev(true, 1, APPLE, 5, IN_MARKET));
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 6)])]);
        let r = l.report(2, m, &[Table::default(); PLAYERS]);
        assert!(r.contains(" in_worker=1 "), "{}", r);
        assert!(r.contains(" in_market_human=5"), "{}", r);
        assert!(r.contains("events tick=2 total=1 invalid=0 unknown_callers=-"), "{}", r);
    }
}
