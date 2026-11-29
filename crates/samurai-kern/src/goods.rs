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
/// Kern 178 (Daniel 14:58 "mit bruchsteinen oder bruchpechen"): RT_PARTIALSTONE / RT_PARTIALPITCH - the remainders of wall and
/// pitch costs. They live in the player total like gold, so they are counted from there, not from the stores.
pub const PARTIAL_STONE: usize = 5;
pub const PARTIAL_PITCH: usize = 8;
pub const FROM_TOTALS: [usize; 3] = [GOLD, PARTIAL_STONE, PARTIAL_PITCH];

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
const P_START_LEFT: usize = 0x46C;
const P_STONE_FRACTION: usize = 0x2218;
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
    Taxes,
    RecruitMercenary,
    GoldDonation,
    AiSiege,
    Unknown,
    /// Kern 179 (Daniel 16:28 "Warenzähler zuerst"): start goods, moved into the stockpile one piece per 4 ticks by
    /// UpdateStockpile (0x00412360) without processResourceGain - seen as a drop of PlayerData.startResources
    StartGoods,
    /// Kern 179: refunds split by the caller of giveBackResourceForDestroyedBuilding (0x00421D70, 8 callers in the original)
    EraserWall,
    EraserEmpty,
    DemolishBuildingHuman,
    DemolishBuildingAi,
    Overbuild,
    TowerEngineRemoved,
    /// Kern 181 (#367 Lauf 3): scenario event 0x1D takes food via applyFoodLossPercentageToPlayer (0x0041C240); the events
    /// never give goods (processSingleplayerEvents 0x004C31A0 has no processResourceGain call)
    ScenarioEvent,
}

pub const REASONS: usize = 29;
pub const ALL_REASONS: [Reason; REASONS] = [
    Reason::Worker, Reason::MarketHuman, Reason::MarketAi, Reason::Ally, Reason::DemolishBuilding, Reason::DemolishWall,
    Reason::DemolishPitch, Reason::Eaten, Reason::BuildBuilding, Reason::BuildWall, Reason::Recruit, Reason::TowerRepair,
    Reason::Ammo, Reason::SpawnEntity, Reason::PlaceUnit, Reason::OwnerChange, Reason::Taxes, Reason::RecruitMercenary,
    Reason::GoldDonation, Reason::AiSiege, Reason::Unknown, Reason::StartGoods, Reason::EraserWall, Reason::EraserEmpty,
    Reason::DemolishBuildingHuman, Reason::DemolishBuildingAi, Reason::Overbuild, Reason::TowerEngineRemoved,
    Reason::ScenarioEvent,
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
            Reason::Taxes => "taxes",
            Reason::RecruitMercenary => "recruit_mercenary",
            Reason::GoldDonation => "gold_donation",
            Reason::AiSiege => "ai_siege",
            Reason::Unknown => "unknown",
            Reason::StartGoods => "start_goods",
            Reason::EraserWall => "eraser_wall",
            Reason::EraserEmpty => "eraser_empty",
            Reason::DemolishBuildingHuman => "demolish_building_human",
            Reason::DemolishBuildingAi => "demolish_building_ai",
            Reason::Overbuild => "overbuild",
            Reason::TowerEngineRemoved => "tower_engine_removed",
            Reason::ScenarioEvent => "scenario_event",
        }
    }
}

/// Kern 179: giveBackResourceForDestroyedBuilding [start, end) - a gain from here takes the reason of the last refund call
pub const GIVEBACK: (u32, u32) = (0x0042_1D70, 0x0042_2230);
pub const ERASER: (u32, u32) = (0x0048_26C0, 0x0048_27E0);
/// The callers of giveBackResourceForDestroyedBuilding (funktionswissen/eingang, bounds from VillageStudio/lib/funktionen.csv).
/// ClickDestroy is split by the tile (EraserWall / EraserEmpty), see giveback_reason.
pub const GIVEBACK_CALLERS: [(u32, u32, Reason); 7] = [
    (0x0048_1F40, 0x0048_21E0, Reason::DemolishBuildingHuman), // ClickDestroyBuilding
    (0x0048_4B10, 0x0048_4C40, Reason::TowerEngineRemoved),    // RemoveTowerSiegeEngine
    (0x004C_B810, 0x004C_B890, Reason::DemolishBuildingAi),    // destroyHouse
    (0x004C_B890, 0x004C_B940, Reason::DemolishBuildingAi),    // shouldDestroyWoodCutterUnk
    (0x004C_B940, 0x004C_B9F0, Reason::DemolishBuildingAi),    // destroyBuildingIfNoWorker
    (0x004D_0280, 0x004D_0520, Reason::DemolishBuildingAi),    // destroyAnyBuildingInCategory
    (0x0051_60C0, 0x0051_62D0, Reason::Overbuild),             // prepareAreaForBuildingPlacement
];

/// One call of giveBackResourceForDestroyedBuilding reported by the Lua detour at its entry. kind: building id, or -1 stone /
/// -2 wood (the eraser), -3.. other refunds. percent is what the function gets (ClickDestroy has already halved it below height
/// 61). For the eraser the detour reads the tile it erases (DAT_GameCommandParam0) BEFORE the refund - the wall still stands:
/// height above ground and the building layer; -1 when not read.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct GiveBack {
    pub caller: u32,
    pub kind: i32,
    pub player: i32,
    pub percent: i32,
    pub tile_height: i32,
    pub tile_building: i32,
}

/// Reports of the Lua detours in the order the game made them (a refund call comes before the gains it causes).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Msg {
    Goods(Event),
    GiveBack(GiveBack),
}

fn in_giveback(ret: u32) -> bool {
    ret >= GIVEBACK.0 && ret < GIVEBACK.1
}

pub fn giveback_reason(g: &GiveBack) -> Reason {
    if g.caller >= ERASER.0 && g.caller < ERASER.1 {
        return if g.tile_height > 0 || g.tile_building > 0 { Reason::EraserWall } else { Reason::EraserEmpty };
    }
    GIVEBACK_CALLERS.iter().find(|&&(a, b, _)| g.caller >= a && g.caller < b).map_or(Reason::DemolishBuilding, |&(_, _, r)| r)
}

/// Quarters of a stone (or wood) one eraser refund adds to stoneGainedFraction: (2 * percent) / 100, integer division as in
/// giveBackResourceForDestroyedBuilding (0x00421D70); 0 for building refunds (kind >= 0), they pay whole wares.
pub fn refund_quarters(kind: i32, percent: i32) -> i64 {
    if kind == -1 || kind == -2 { ((2 * percent) / 100) as i64 } else { 0 }
}

/// Callers of processResourceGain (0x0041C310) and processResourceLoss (0x0041BD70): [start, end) = own start up to the start
/// of the next function in VillageStudio/lib/funktionen.csv (4,581 functions), computed 29.11.2026.
pub const CALLERS: [(u32, u32, Reason); 18] = [
    (0x0041_C240, 0x0041_C310, Reason::ScenarioEvent),     // applyFoodLossPercentageToPlayer (Kern 181)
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

/// Kern 176: gold is written directly by these functions (no processResourceGain/Loss). The Lua hook wraps each one, reads the
/// gold of all players before and after, and reports the change with this id. Signatures and entry bytes checked 29.11.2026
/// (capstone, Stronghold Crusader.exe) - see bridge/snapshots/logik_stand_20261129.lua.
pub fn gold_reason(id: i32) -> Option<Reason> {
    match id {
        1 => Some(Reason::Taxes),            // updateTaxing 0x0045BF50
        2 => Some(Reason::RecruitMercenary), // nonEuroRecruit 0x0052EC10
        3 => Some(Reason::Recruit),          // euroRecruit 0x0052E960
        4 => Some(Reason::MarketHuman),      // ProcessBuyOrSell 0x00465E60
        5 => Some(Reason::MarketAi),         // sellGoods 0x004CBFA0
        6 => Some(Reason::MarketAi),         // buyGoods 0x004CC000
        7 => Some(Reason::Ally),             // ProcessAllyGoodsRequest 0x004ADDD0
        8 => Some(Reason::AiSiege),          // aiCreateSiegeUnits 0x004D2000
        9 => Some(Reason::GoldDonation),     // computePopulationStatistics 0x0045AF30
        _ => None,
    }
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

impl Table {
    pub const ZERO: Table = Table { food: 0, wood: 0, stone: 0, iron: 0, pitch: 0, weapons: 0 };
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
    /// Kern 177: the first impossible reports, to find out what they are (Lauf 1, 29.11.: 97 of 438)
    pub invalid_samples: Vec<Event>,
    /// Kern 177: a delivery hidden by a reported removal of the same ware in the same tick (Lauf 1: 6 apples)
    pub hidden_in: [[i64; WARES]; PLAYERS],
    /// Kern 178: calls of the game that move nothing (ware 0 or amount 0, Lauf 1b: 135 from euroRecruit and the wall cost),
    /// counted per player and caller instead of as invalid
    pub empty_calls: BTreeMap<(usize, Reason), u64>,
    /// Kern 178: previous player totals of the partial wares (stone, pitch)
    prev_partial: [[i32; 2]; PLAYERS],
    /// Kern 178: a store held a partial ware - then it would be counted twice; must stay false
    pub partial_in_store: bool,
    pub events: u64,
    /// Kern 176: gold changes reported by the gold hooks this tick: (player, reason, signed change)
    gold_pending: Vec<(usize, Reason, i64)>,
    /// Kern 175: end-screen table at the baseline and now - the cross-check compares the gain, not the total since game start
    pub table_start: [Table; PLAYERS],
    pub table_now: [Table; PLAYERS],
    /// Kern 179: reason of the last refund call; gains from inside giveBackResourceForDestroyedBuilding take it
    giveback_ctx: Option<(Reason, i32)>,
    /// Kern 179: quarters of stone / wood given by eraser refunds, per player, ware and reason
    pub quarters: [[[i64; REASONS]; WARES]; PLAYERS],
    /// Kern 179: whole wares the eraser refunds reported (gain events inside a refund with kind -1 / -2)
    pub eraser_whole: [[i64; WARES]; PLAYERS],
    /// Kern 179: PlayerData.startResources of the tick before (start goods still to come) and who has a value yet
    start_left_prev: [[i32; WARES]; PLAYERS],
    start_left_seen: u32,
    /// Kern 179: stoneGainedFraction / woodGainedFraction at the first look and now - cross-check of the quarters
    pub frac_start: [[i32; 2]; PLAYERS],
    pub frac_now: [[i32; 2]; PLAYERS],
    frac_seen: u32,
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
            invalid_samples: Vec::new(),
            hidden_in: [[0; WARES]; PLAYERS],
            empty_calls: BTreeMap::new(),
            prev_partial: [[0; 2]; PLAYERS],
            partial_in_store: false,
            events: 0,
            gold_pending: Vec::new(),
            table_start: [Table::ZERO; PLAYERS],
            table_now: [Table::ZERO; PLAYERS],
            giveback_ctx: None,
            quarters: [[[0; REASONS]; WARES]; PLAYERS],
            eraser_whole: [[0; WARES]; PLAYERS],
            start_left_prev: [[0; WARES]; PLAYERS],
            start_left_seen: 0,
            frac_start: [[0; 2]; PLAYERS],
            frac_now: [[0; 2]; PLAYERS],
            frac_seen: 0,
        }
    }

    /// Kern 179: one refund call (giveBackResourceForDestroyedBuilding entry). Sets the reason for the gains it causes and
    /// counts the quarters of an eraser refund. Returns the reason index, -1 for impossible values.
    pub fn giveback(&mut self, g: GiveBack) -> i32 {
        self.events += 1;
        if !(0..PLAYERS as i32).contains(&g.player) || !(-128..=127).contains(&g.percent) {
            self.invalid_events += 1;
            self.giveback_ctx = None;
            return -1;
        }
        let r = giveback_reason(&g);
        self.giveback_ctx = Some((r, g.kind));
        let q = refund_quarters(g.kind, g.percent);
        let w = if g.kind == -2 { WOOD } else { STONE };
        if g.kind == -1 || g.kind == -2 {
            self.quarters[g.player as usize][w][r as usize] += q;
        }
        r as i32
    }

    /// Kern 179: start goods still to come (PlayerData.startResources) - a drop since the tick before is a delivery into the
    /// stockpile; it is booked as reported StartGoods before the rest of a store change counts as a worker. Call before observe.
    pub fn start_goods(&mut self, left: &[[i32; WARES]; PLAYERS], mask: u32) {
        for p in 0..PLAYERS {
            if mask & (1u32 << p) == 0 {
                continue;
            }
            if self.start_left_seen & (1u32 << p) != 0 {
                for w in 1..WARES {
                    let d = self.start_left_prev[p][w] - left[p][w];
                    if d > 0 {
                        let e = Event { into_store: true, player: p as i32, ware: w as i32, amount: d, ret: 0, probe: false };
                        self.pending.push((e, Reason::StartGoods));
                    }
                }
            }
            self.start_left_prev[p] = left[p];
            self.start_left_seen |= 1u32 << p;
        }
    }

    /// Kern 179: the game's own quarter remainders (stone, wood) for the cross-check of `quarters`
    pub fn fractions(&mut self, frac: &[[i32; 2]; PLAYERS], mask: u32) {
        for p in 0..PLAYERS {
            if mask & (1u32 << p) == 0 {
                continue;
            }
            if self.frac_seen & (1u32 << p) == 0 {
                self.frac_start[p] = frac[p];
                self.frac_seen |= 1u32 << p;
            }
            self.frac_now[p] = frac[p];
        }
    }

    /// Kern 176: one gold change measured around a gold-writing function. Returns 0, or -1 for impossible values.
    pub fn gold_event(&mut self, reason_id: i32, player: i32, delta: i32) -> i32 {
        self.events += 1;
        let r = match gold_reason(reason_id) {
            Some(r) if (0..PLAYERS as i32).contains(&player) && delta != 0 && delta.unsigned_abs() <= 10_000_000 => r,
            _ => {
                self.invalid_events += 1;
                return -1;
            }
        };
        self.gold_pending.push((player as usize, r, delta as i64));
        0
    }

    /// Kern 176: split one player's gold change of this tick: first the gold hooks (exact, signed), then the detour reports of
    /// processResourceGain/Loss with ware gold (e.g. a demolition refund), the rest is unknown. brought_in / taken_out are the
    /// sums of the positive and negative parts, so the stock stays start + in - out.
    fn total_tick(&mut self, p: usize, w: usize, change: i64) {
        let mut parts: Vec<(Reason, i64)> = if w == GOLD {
            self.gold_pending.iter().filter(|(q, _, _)| *q == p).map(|&(_, r, d)| (r, d)).collect()
        } else {
            Vec::new()
        };
        for (e, r) in self.pending.iter().filter(|(e, _)| e.player as usize == p && e.ware as usize == w) {
            parts.push((*r, if e.into_store { e.amount as i64 } else { -(e.amount as i64) }));
        }
        let explained: i64 = parts.iter().map(|&(_, d)| d).sum();
        if change != explained {
            parts.push((Reason::Unknown, change - explained));
        }
        for (r, d) in parts {
            let f = &mut self.flows[p][w];
            if d > 0 {
                self.in_by[p][w][r as usize] += d;
                f.brought_in += d;
            } else if d < 0 {
                self.out_by[p][w][r as usize] += -d;
                f.taken_out += -d;
            }
        }
    }

    /// One detour report. Returns the reason index, -1 for impossible values, -2 for a probe call (counts nothing).
    pub fn event(&mut self, e: Event) -> i32 {
        self.events += 1;
        if (0..PLAYERS as i32).contains(&e.player) && (e.ware == 0 || e.amount == 0) && (0..WARES as i32).contains(&e.ware) && e.amount >= 0 {
            *self.empty_calls.entry((e.player as usize, self.reason_for(e.ret))).or_insert(0) += 1;
            return -3;
        }
        if !(0..PLAYERS as i32).contains(&e.player) || !(1..WARES as i32).contains(&e.ware) || !(1..=100_000).contains(&e.amount) {
            self.invalid_events += 1;
            if self.invalid_samples.len() < 20 {
                self.invalid_samples.push(e);
            }
            return -1;
        }
        if e.probe {
            return -2;
        }
        let r = self.reason_for(e.ret);
        if r == Reason::Unknown {
            *self.unknown_callers.entry(e.ret).or_insert(0) += 1;
        }
        if let Some((_, kind)) = self.giveback_ctx {
            if in_giveback(e.ret) && e.into_store && (kind == -1 || kind == -2) {
                self.eraser_whole[e.player as usize][e.ware as usize] += e.amount as i64;
            }
        }
        self.pending.push((e, r));
        r as i32
    }

    /// Kern 179: the caller gives the reason; a gain from inside a refund takes the reason of that refund call
    fn reason_for(&self, ret: u32) -> Reason {
        match self.giveback_ctx {
            Some((r, _)) if in_giveback(ret) => r,
            _ => reason_of(ret),
        }
    }

    /// Split this tick's change of one player and ware over the reported reasons; the rest goes to `rest`.
    fn attribute(&mut self, p: usize, w: usize, into_store: bool, change: i64, rest: Reason, stock_before: i64) {
        let mut left = change;
        let mut reported_left = 0i64;
        let mine: Vec<(i64, Reason)> = self.pending.iter()
            .filter(|(e, _)| e.into_store == into_store && e.player as usize == p && e.ware as usize == w)
            .map(|(e, r)| (e.amount as i64, *r)).collect();
        // Kern 177: processResourceLoss takes the full amount when the stores hold it. If more was reported than the stores show
        // although they held enough, a worker delivered the same ware in the same tick and the difference hid it (Lauf 1:
        // 6 apples eaten while 6 were delivered). Then every reported removal counts in full and the hidden part is a delivery.
        let reported: i64 = mine.iter().map(|&(a, _)| a).sum();
        if !into_store && reported > change && stock_before >= reported {
            for (amount, r) in &mine {
                self.out_by[p][w][*r as usize] += amount;
            }
            let hidden = reported - change;
            self.in_by[p][w][Reason::Worker as usize] += hidden;
            self.hidden_in[p][w] += hidden;
            self.flows[p][w].brought_in += hidden;
            self.flows[p][w].taken_out += hidden;
            return;
        }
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
    pub fn observe(&mut self, tick: i32, mask: u32, stores: &[Store], totals: &[[i32; WARES]; PLAYERS], table: &[Table; PLAYERS]) {
        let mut current: BTreeMap<(i32, i32), Store> = BTreeMap::new();
        for s in stores.iter().filter(|s| is_store(s.kind) && in_mask(s.player, mask)) {
            current.insert((s.nr, s.uid), *s);
            if s.goods[PARTIAL_STONE] != 0 || s.goods[PARTIAL_PITCH] != 0 {
                self.partial_in_store = true;
            }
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
                for (i, &w) in [PARTIAL_STONE, PARTIAL_PITCH].iter().enumerate() {
                    self.start[p][w] = totals[p][w];
                    self.prev_partial[p][i] = totals[p][w];
                }
                self.table_start[p] = table[p];
            }
        }
        self.table_now = *table;
        let started = self.started;
        let counted = |p: i16| p >= 0 && (p as usize) < PLAYERS && started & (1u32 << p) != 0;
        let prev = std::mem::take(&mut self.prev);
        let mut tick_in = [[0i64; WARES]; PLAYERS];
        let mut tick_out = [[0i64; WARES]; PLAYERS];
        for (key, s) in &current {
            match prev.get(key) {
                Some(old) if old.player == s.player => {
                    if counted(s.player) {
                        for w in (0..WARES).filter(|&w| w != PARTIAL_STONE && w != PARTIAL_PITCH) {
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
                self.total_tick(p, GOLD, d);
                for (i, &w) in [PARTIAL_STONE, PARTIAL_PITCH].iter().enumerate() {
                    let dp = totals[p][w] as i64 - self.prev_partial[p][i] as i64;
                    self.total_tick(p, w, dp);
                    self.prev_partial[p][i] = totals[p][w];
                }
                self.prev_gold[p] = totals[p][GOLD];
            }
        }
        // Kern 174: reasons - reported calls first, the rest of a store change is a worker; gold has no worker, its rest is unknown
        for p in 0..PLAYERS {
            if started & (1u32 << p) == 0 || mask & (1u32 << p) == 0 {
                continue;
            }
            for w in (1..WARES).filter(|&w| !FROM_TOTALS.contains(&w)) {
                let before: i64 = prev.values().filter(|s| s.player as usize == p).map(|s| s.goods[w] as i64).sum();
                self.attribute(p, w, true, tick_in[p][w], Reason::Worker, before);
                self.attribute(p, w, false, tick_out[p][w], Reason::Worker, before);
            }
        }
        self.pending.clear();
        self.gold_pending.clear();
        self.giveback_ctx = None;
        // cross-check 1: sum over own stores = player total (gold excluded)
        for p in 0..PLAYERS {
            if mask & (1u32 << p) == 0 {
                continue;
            }
            for w in (1..WARES).filter(|&w| !FROM_TOTALS.contains(&w)) {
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
    pub fn report(&self, tick: i32, mask: u32) -> String {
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
                if self.hidden_in[p][w] != 0 {
                    reasons.push_str(&format!(" hidden_in={}", self.hidden_in[p][w]));
                }
                out.push_str(&format!("tick={} player={} ware={} start={} in={} out={} lost={} stock={}{}\n",
                                      tick, p, w, self.start[p][w], f.brought_in, f.taken_out, f.lost_with_store, self.stock(p, w), reasons));
            }
            // Kern 179: quarters from eraser refunds. Check: quarters = 4 x whole wares reported + change of the game's remainder
            // (stoneGainedFraction / woodGainedFraction since the first look)
            for (i, &w) in [STONE, WOOD].iter().enumerate() {
                let total: i64 = self.quarters[p][w].iter().sum();
                if total == 0 && self.eraser_whole[p][w] == 0 {
                    continue;
                }
                let mut by = String::new();
                for r in ALL_REASONS {
                    if self.quarters[p][w][r as usize] != 0 {
                        by.push_str(&format!(" {}={}", r.key(), self.quarters[p][w][r as usize]));
                    }
                }
                let frac_change = (self.frac_now[p][i] - self.frac_start[p][i]) as i64;
                let expected = 4 * self.eraser_whole[p][w] + frac_change;
                out.push_str(&format!("quarters tick={} player={} ware={} total={}{} whole_in={} frac_start={} frac_now={} check={}\n",
                                      tick, p, w, total, by, self.eraser_whole[p][w], self.frac_start[p][i], self.frac_now[p][i],
                                      if expected == total { "ok".to_string() } else { format!("diff:{}", total - expected) }));
            }
            // Kern 175: the end-screen table counts own production since game start; compared is its gain since our baseline
            // with what workers delivered (bought or received goods are not production)
            let (a, b) = (self.table_start[p], self.table_now[p]);
            let w = |wares: &[usize]| -> i64 { wares.iter().map(|&x| self.in_by[p][x][Reason::Worker as usize]).sum() };
            out.push_str(&format!(
                "check tick={} player={} ticks={} food_worker_in={} food_table_gain={} wood_worker_in={} wood_table_gain={} \
                 stone_worker_in={} stone_table_gain={} iron_worker_in={} iron_table_gain={} pitch_worker_in={} pitch_table_gain={} \
                 weapons_worker_in={} weapons_table_gain={} store_vs_player_mismatch_ticks={} last_mismatch={}\n",
                tick, p, self.ticks, w(&FOOD), b.food - a.food, w(&[WOOD]), b.wood - a.wood, w(&[STONE]), b.stone - a.stone,
                w(&[IRON]), b.iron - a.iron, w(&[PITCH]), b.pitch - a.pitch, w(&WEAPONS), b.weapons - a.weapons, self.mismatch_ticks[p],
                self.last_mismatch[p].map_or("-".to_string(), |(tk, w, s, tot)| format!("{}:{}:{}:{}", tk, w, s, tot))));
        }
        let samples: Vec<String> = self.invalid_samples.iter()
            .map(|e| format!("{}:{}:{}:{}:0x{:08X}", if e.into_store { "in" } else { "out" }, e.player, e.ware, e.amount, e.ret)).collect();
        let empty: Vec<String> = self.empty_calls.iter().map(|((p, r), n)| format!("{}:{}:{}", p, r.key(), n)).collect();
        out.push_str(&format!("empty_calls tick={} {} partial_in_store={}\n", tick,
                              if empty.is_empty() { "-".to_string() } else { empty.join(",") }, self.partial_in_store));
        out.push_str(&format!("invalid_samples tick={} {}\n", tick, if samples.is_empty() { "-".to_string() } else { samples.join(",") }));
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

/// Kern 179: PlayerData.startResources[25] (+0x46C, OpenSHC PlayerData.hpp) - start goods still to come
pub fn read_start_left() -> [[i32; WARES]; PLAYERS] {
    let mut t = [[0i32; WARES]; PLAYERS];
    for (p, row) in t.iter_mut().enumerate() {
        for (w, v) in row.iter_mut().enumerate() {
            *v = unsafe { i32_at(PLAYER_DATA + p * PLAYER_STEP + P_START_LEFT + w * 4) };
        }
    }
    t
}

/// Kern 179: stoneGainedFraction (+0x2218) and woodGainedFraction (+0x221A), shorts (OpenSHC PlayerData.hpp)
pub fn read_fractions() -> [[i32; 2]; PLAYERS] {
    let mut t = [[0i32; 2]; PLAYERS];
    for (p, row) in t.iter_mut().enumerate() {
        let base = PLAYER_DATA + p * PLAYER_STEP;
        *row = unsafe { [i16_at(base + P_STONE_FRACTION) as i32, i16_at(base + P_STONE_FRACTION + 2) as i32] };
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
        l.observe(tick, mask, stores, &totals_of(stores, [0; PLAYERS]), &[Table::ZERO; PLAYERS]);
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
        l.observe(1, m, &[], &totals_of(&[], gold), &[Table::ZERO; PLAYERS]);
        gold[1] = 75;
        l.observe(2, m, &[], &totals_of(&[], gold), &[Table::ZERO; PLAYERS]);
        gold[1] = 130;
        l.observe(3, m, &[], &totals_of(&[], gold), &[Table::ZERO; PLAYERS]);
        assert_eq!(l.flows[1][GOLD], Flow { brought_in: 55, taken_out: 25, lost_with_store: 0 });
        assert_eq!(l.stock(1, GOLD), 130);
    }

    #[test]
    fn store_sum_differing_from_player_total_is_reported() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        let s = [store(1, 5, 50, STOCKPILE, &[(WOOD, 10)])];
        let mut t = totals_of(&s, [0; PLAYERS]);
        l.observe(1, m, &s, &t, &[Table::ZERO; PLAYERS]);
        assert_eq!(l.mismatch_ticks[1], 0);
        t[1][WOOD] = 12;
        l.observe(2, m, &s, &t, &[Table::ZERO; PLAYERS]);
        assert_eq!(l.mismatch_ticks[1], 1);
        assert_eq!(l.last_mismatch[1], Some((2, WOOD, 10, 12)));
    }

    #[test]
    fn report_compares_worker_food_with_the_table_gain() {
        // Kern 175: the table counts since game start (here 100 before our baseline); compared is its gain since the baseline
        let mut l = Ledger::new();
        let m = 1 << 1;
        let mut table = [Table::ZERO; PLAYERS];
        table[1].food = 100;
        let s1 = [store(1, 5, 50, GRANARY, &[])];
        l.observe(1, m, &s1, &totals_of(&s1, [0; PLAYERS]), &table);
        l.event(ev(true, 1, APPLE, 5, IN_MARKET)); // bought apples are no production
        table[1].food = 105;
        let s2 = [store(1, 5, 50, GRANARY, &[(APPLE, 8), (10, 2)])];
        l.observe(2, m, &s2, &totals_of(&s2, [0; PLAYERS]), &table);
        let r = l.report(2, m);
        assert!(r.contains("tick=2 player=1 ware=13 start=0 in=8 out=0 lost=0 stock=8 in_worker=3 in_market_human=5"), "{}", r);
        assert!(r.contains("food_worker_in=5 food_table_gain=5"), "{}", r);
        assert!(!r.contains("player=2"));
    }

    #[test]
    fn gold_hooks_split_one_tick_exactly() {
        // Kern 176: taxes +30, a mercenary -75 and a demolition refund +4 (detour, ware gold) in the same tick: net -41
        let mut l = Ledger::new();
        let m = 1 << 1;
        let mut gold = [0; PLAYERS];
        gold[1] = 500;
        l.observe(1, m, &[], &totals_of(&[], gold), &[Table::ZERO; PLAYERS]);
        assert_eq!(l.gold_event(1, 1, 30), 0);
        assert_eq!(l.gold_event(2, 1, -75), 0);
        l.event(ev(true, 1, GOLD, 4, 0x0042_1D80));
        gold[1] = 459;
        l.observe(2, m, &[], &totals_of(&[], gold), &[Table::ZERO; PLAYERS]);
        assert_eq!(by_in(&l, 1, GOLD, Reason::Taxes), 30);
        assert_eq!(by_out(&l, 1, GOLD, Reason::RecruitMercenary), 75);
        assert_eq!(by_in(&l, 1, GOLD, Reason::DemolishBuilding), 4);
        assert_eq!(by_in(&l, 1, GOLD, Reason::Unknown) + by_out(&l, 1, GOLD, Reason::Unknown), 0);
        assert_eq!(l.flows[1][GOLD], Flow { brought_in: 34, taken_out: 75, lost_with_store: 0 });
        assert_eq!(l.stock(1, GOLD), 459);
    }

    #[test]
    fn gold_without_a_hook_is_unknown_and_bad_reports_are_refused() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        let mut gold = [0; PLAYERS];
        gold[1] = 100;
        l.observe(1, m, &[], &totals_of(&[], gold), &[Table::ZERO; PLAYERS]);
        assert_eq!(l.gold_event(99, 1, 5), -1); // unknown hook id
        assert_eq!(l.gold_event(1, 9, 5), -1); // player 9 does not exist
        assert_eq!(l.gold_event(1, 1, 0), -1); // no change is no report
        l.gold_event(1, 1, 20);
        gold[1] = 150; // 20 taxes + 30 from somewhere without a hook (e.g. the Alt+X cheat)
        l.observe(2, m, &[], &totals_of(&[], gold), &[Table::ZERO; PLAYERS]);
        assert_eq!(by_in(&l, 1, GOLD, Reason::Taxes), 20);
        assert_eq!(by_in(&l, 1, GOLD, Reason::Unknown), 30);
        assert_eq!(l.invalid_events, 3);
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
    fn empty_calls_are_counted_apart_from_invalid_ones() {
        let mut l = Ledger::new();
        assert_eq!(l.event(ev(false, 1, 0, 1, 0x0052_EB9C)), -3); // euroRecruit, unit without armour
        assert_eq!(l.event(ev(false, 2, 4, 0, 0x0041_C216)), -3); // wall cost 0
        assert_eq!(l.event(ev(true, 1, 30, 2, 0x0046_5E90)), -1); // a real error stays invalid
        assert_eq!(l.empty_calls.get(&(1, Reason::Recruit)), Some(&1));
        assert_eq!(l.empty_calls.get(&(2, Reason::BuildWall)), Some(&1));
        assert_eq!(l.invalid_events, 1);
    }

    #[test]
    fn partial_stone_and_pitch_come_from_the_player_total() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        let s = [store(1, 5, 50, STOCKPILE, &[(STONE, 10)])];
        let mut t = totals_of(&s, [0; PLAYERS]);
        t[1][PARTIAL_STONE] = 1;
        l.observe(1, m, &s, &t, &[Table::ZERO; PLAYERS]);
        t[1][PARTIAL_STONE] = 3;
        t[1][PARTIAL_PITCH] = 2;
        l.observe(2, m, &s, &t, &[Table::ZERO; PLAYERS]);
        assert_eq!(l.start[1][PARTIAL_STONE], 1);
        assert_eq!(l.flows[1][PARTIAL_STONE].brought_in, 2);
        assert_eq!(l.flows[1][PARTIAL_PITCH].brought_in, 2);
        assert_eq!(l.mismatch_ticks[1], 0); // partial wares are not compared with the stores
        assert!(!l.partial_in_store);
    }

    #[test]
    fn a_delivery_hidden_by_a_meal_in_the_same_tick_is_found() {
        // Kern 177 (Lauf 1: food 111 against 117): 1 apple delivered and 1 eaten in the same tick - the store does not change
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 10)])]);
        l.event(ev(false, 1, APPLE, 1, IN_FOOD));
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 10)])]);
        assert_eq!(by_out(&l, 1, APPLE, Reason::Eaten), 1);
        assert_eq!(by_in(&l, 1, APPLE, Reason::Worker), 1);
        assert_eq!(l.hidden_in[1][APPLE], 1);
        assert_eq!(l.out_reported_not_seen[1][APPLE], 0);
        assert_eq!(l.stock(1, APPLE), 10);
    }

    #[test]
    fn a_removal_larger_than_the_stock_is_not_a_hidden_delivery() {
        // the game takes what is there when the stores hold less than asked
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 2)])]);
        l.event(ev(false, 1, APPLE, 5, IN_FOOD));
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[])]);
        assert_eq!(by_out(&l, 1, APPLE, Reason::Eaten), 2);
        assert_eq!(l.out_reported_not_seen[1][APPLE], 3);
        assert_eq!(l.hidden_in[1][APPLE], 0);
    }

    #[test]
    fn ware_zero_is_no_ware_and_bad_reports_are_kept_as_samples() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        let s = [store(1, 5, 50, STOCKPILE, &[(WOOD, 3)])];
        let mut t = totals_of(&s, [0; PLAYERS]);
        t[1][0] = 1; // the game's counter in currentResources[0]
        // (Kern 178: ware 0 with an amount is an empty call, not invalid - see empty_calls_are_counted_apart_from_invalid_ones)
        l.observe(1, m, &s, &t, &[Table::ZERO; PLAYERS]);
        l.observe(2, m, &s, &t, &[Table::ZERO; PLAYERS]);
        assert_eq!(l.mismatch_ticks[1], 0);
        l.event(ev(true, 1, 31, 3, 0x0042_1D80));
        assert_eq!(l.invalid_samples.len(), 1);
        assert!(l.report(2, m).contains("invalid_samples tick=2 in:1:31:3:0x00421D80"));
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
        l.observe(1, m, &[], &totals_of(&[], gold), &[Table::ZERO; PLAYERS]);
        gold[1] = 140;
        l.observe(2, m, &[], &totals_of(&[], gold), &[Table::ZERO; PLAYERS]);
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
        let r = l.report(2, m);
        assert!(r.contains(" in_worker=1 "), "{}", r);
        assert!(r.contains(" in_market_human=5"), "{}", r);
        assert!(r.contains("events tick=2 total=1 invalid=0 unknown_callers=-"), "{}", r);
    }

    // ---- Kern 181 ----
    #[test]
    fn scenario_food_loss_has_its_reason() {
        assert_eq!(reason_of(0x0041_C2A0), Reason::ScenarioEvent);   // inside applyFoodLossPercentageToPlayer
        assert_eq!(reason_of(0x0041_C190), Reason::BuildWall);       // the function before keeps its reason
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 10)])]);
        l.event(ev(false, 1, APPLE, 3, 0x0041_C2A0));
        step(&mut l, 2, m, &[store(1, 5, 50, GRANARY, &[(APPLE, 7)])]);
        assert_eq!(by_out(&l, 1, APPLE, Reason::ScenarioEvent), 3);
        assert!(l.unknown_callers.is_empty());
    }

    // ---- Kern 179 ----
    const IN_GIVEBACK: u32 = 0x0042_1E00;

    fn gb(caller: u32, kind: i32, percent: i32, height: i32) -> GiveBack {
        GiveBack { caller, kind, player: 1, percent, tile_height: height, tile_building: 0 }
    }

    #[test]
    fn every_refund_caller_has_its_reason() {
        assert_eq!(giveback_reason(&gb(0x0048_2700, -1, 50, 90)), Reason::EraserWall);
        assert_eq!(giveback_reason(&gb(0x0048_2700, -1, 50, 0)), Reason::EraserEmpty);
        assert_eq!(giveback_reason(&GiveBack { tile_building: 3, ..gb(0x0048_2700, -1, 50, 0) }), Reason::EraserWall);
        assert_eq!(giveback_reason(&gb(0x0048_2000, 12, 50, -1)), Reason::DemolishBuildingHuman);
        assert_eq!(giveback_reason(&gb(0x0048_4B50, 12, 100, -1)), Reason::TowerEngineRemoved);
        for c in [0x004C_B850, 0x004C_B8A0, 0x004C_B990, 0x004D_0300] {
            assert_eq!(giveback_reason(&gb(c, 12, 50, -1)), Reason::DemolishBuildingAi);
        }
        assert_eq!(giveback_reason(&gb(0x0051_6100, 12, 50, -1)), Reason::Overbuild);
        assert_eq!(giveback_reason(&gb(0x0040_0000, 12, 50, -1)), Reason::DemolishBuilding); // unknown caller: old reason
    }

    #[test]
    fn eraser_quarters_follow_the_original() {
        // percent as passed to giveBack (ClickDestroy halved it below height 61 already); radierbeweis_20261129 14/14
        assert_eq!(refund_quarters(-1, 50), 1);
        assert_eq!(refund_quarters(-1, 100), 2);
        assert_eq!(refund_quarters(-1, 49), 0);
        assert_eq!(refund_quarters(-1, 63), 1);
        assert_eq!(refund_quarters(-2, 50), 1);
        assert_eq!(refund_quarters(7, 100), 0); // a building pays whole wares
    }

    #[test]
    fn gain_inside_a_refund_takes_the_refund_reason_and_others_keep_theirs() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        step(&mut l, 1, m, &[store(1, 5, 50, STOCKPILE, &[])]);
        l.giveback(gb(0x0048_2700, -1, 50, 0));
        l.event(ev(true, 1, STONE, 1, IN_GIVEBACK));
        l.event(ev(true, 1, STONE, 2, IN_MARKET)); // not from inside the refund
        step(&mut l, 2, m, &[store(1, 5, 50, STOCKPILE, &[(STONE, 3)])]);
        assert_eq!(by_in(&l, 1, STONE, Reason::EraserEmpty), 1);
        assert_eq!(by_in(&l, 1, STONE, Reason::MarketHuman), 2);
        assert_eq!(by_in(&l, 1, STONE, Reason::DemolishBuilding), 0);
        // next tick: the context is gone, a gain from inside the refund without a new call is the old reason
        l.event(ev(true, 1, STONE, 1, IN_GIVEBACK));
        step(&mut l, 3, m, &[store(1, 5, 50, STOCKPILE, &[(STONE, 4)])]);
        assert_eq!(by_in(&l, 1, STONE, Reason::DemolishBuilding), 1);
    }

    #[test]
    fn quarters_are_counted_and_checked_against_the_game() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        let mut frac = [[0; 2]; PLAYERS];
        frac[1][0] = 3;
        l.fractions(&frac, m);
        step(&mut l, 1, m, &[store(1, 5, 50, STOCKPILE, &[])]);
        l.giveback(gb(0x0048_2700, -1, 100, 90)); // 2 quarters, 3 + 2 = 5 -> 1 stone, rest 1
        l.event(ev(true, 1, STONE, 1, IN_GIVEBACK));
        l.giveback(gb(0x0048_2700, -1, 50, 0)); // 1 quarter -> rest 2, amount 0 = empty call
        assert_eq!(l.event(ev(true, 1, STONE, 0, IN_GIVEBACK)), -3);
        frac[1][0] = 2;
        l.fractions(&frac, m);
        step(&mut l, 2, m, &[store(1, 5, 50, STOCKPILE, &[(STONE, 1)])]);
        assert_eq!(l.quarters[1][STONE][Reason::EraserWall as usize], 2);
        assert_eq!(l.quarters[1][STONE][Reason::EraserEmpty as usize], 1);
        assert_eq!(by_in(&l, 1, STONE, Reason::EraserWall), 1);
        assert_eq!(l.empty_calls.get(&(1, Reason::EraserEmpty)), Some(&1));
        let r = l.report(2, m);
        assert!(r.contains("quarters tick=2 player=1 ware=4 total=3 eraser_wall=2 eraser_empty=1 whole_in=1 frac_start=3 frac_now=2 check=ok"), "{}", r);
    }

    #[test]
    fn start_goods_are_not_workers() {
        let mut l = Ledger::new();
        let m = 1 << 1;
        let mut left = [[0; WARES]; PLAYERS];
        left[1][STONE] = 100;
        l.start_goods(&left, m);
        step(&mut l, 1, m, &[store(1, 5, 50, STOCKPILE, &[])]);
        left[1][STONE] = 98; // two pieces moved in by UpdateStockpile, a worker brought one more in the same tick
        l.start_goods(&left, m);
        step(&mut l, 2, m, &[store(1, 5, 50, STOCKPILE, &[(STONE, 3)])]);
        assert_eq!(by_in(&l, 1, STONE, Reason::StartGoods), 2);
        assert_eq!(by_in(&l, 1, STONE, Reason::Worker), 1);
        assert!(l.report(2, m).contains(" in_start_goods=2"));
    }
}
