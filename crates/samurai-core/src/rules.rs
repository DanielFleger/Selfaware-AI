//! Balance-agnostic Stronghold Crusader live ruleset (`LiveRuleset`).
//!
//! Defaults to exact OpenSHC 1.41 HD Vanilla constants verified directly against
//! `Stronghold Crusader.exe` (`3BB0A8C1`) and `shc-lexicon` binary dumps, and cleanly
//! accepts partial or full JSON overrides from ANY balance mod (e.g., Ascension 1.2.0,
//! Team-Liga, or custom rebalancers) with zero hardcoded balance-name branches.

use crate::json_lite::Json;

pub const NUM_UNITS: usize = 80;
pub const NUM_BUILDINGS: usize = 112;
pub const NUM_WARES: usize = 26;
pub const NUM_WEAPON_SLOTS: usize = 8;

/// Fixed market purchase batch size (`ProcessBuyOrSell` @ `0x00465E60`).
pub const MARKET_BUY_LOT: u32 = 5;
/// Calendar ticks verified in `processSingleTimeTick` (`0x0045CA20`) and `updateDateAndTime`.
pub const DAY_TICKS: f64 = 50.0;
pub const WEEK_TICKS: f64 = 200.0;
pub const MONTH_TICKS: f64 = 800.0;
pub const FOOD_PER_PERSON_PER_TICK: f64 = 3.0;
pub const FOOD_UNIT_CLOCK: f64 = 15_000.0;

/// OpenSHC `ResourceType` IDs (exact engine indices).
pub const RT_LOGS: u16 = 1;
pub const RT_WOOD: u16 = 2;
pub const RT_HOPS: u16 = 3;
pub const RT_STONE: u16 = 4;
pub const RT_PARTIALSTONE: u16 = 5;
pub const RT_IRON: u16 = 6;
pub const RT_PITCH: u16 = 7;
pub const RT_PARTIALPITCH: u16 = 8;
pub const RT_WHEAT: u16 = 9;
pub const RT_BREAD: u16 = 10;
pub const RT_CHEESE: u16 = 11;
pub const RT_MEAT: u16 = 12;
pub const RT_APPLE: u16 = 13;
pub const RT_ALE: u16 = 14;
pub const RT_GOLD: u16 = 15;
pub const RT_FLOUR: u16 = 16;
pub const RT_BOW: u16 = 17;
pub const RT_CROSSBOW: u16 = 18;
pub const RT_SPEAR: u16 = 19;
pub const RT_PIKE: u16 = 20;
pub const RT_MACE: u16 = 21;
pub const RT_SWORD: u16 = 22;
pub const RT_LEATHERARMOR: u16 = 23;
pub const RT_IRONARMOR: u16 = 24;

/// Contiguous Armoury equipment slot indices `0..8` matching `RT_BOW (17) ..= RT_IRONARMOR (24)`.
pub const WS_BOW: usize = 0;
pub const WS_CROSSBOW: usize = 1;
pub const WS_SPEAR: usize = 2;
pub const WS_PIKE: usize = 3;
pub const WS_MACE: usize = 4;
pub const WS_SWORD: usize = 5;
pub const WS_LEATHER: usize = 6;
pub const WS_IRONARMOR: usize = 7;

#[inline]
pub const fn weapon_slot_to_ware(slot: usize) -> u16 {
    (RT_BOW as usize + slot) as u16
}

#[inline]
pub const fn ware_to_weapon_slot(ware: u16) -> Option<usize> {
    if ware >= RT_BOW && ware <= RT_IRONARMOR {
        Some((ware - RT_BOW) as usize)
    } else {
        None
    }
}

/// OpenSHC `BuildingType` IDs (exact engine indices).
pub const BT_HOVEL: u16 = 1;
pub const BT_WOODCUTTERSHUT: u16 = 3;
pub const BT_OXTETHER: u16 = 4;
pub const BT_IRONMINE: u16 = 5;
pub const BT_PITCHRIG: u16 = 6;
pub const BT_HUNTERSHUT: u16 = 7;
pub const BT_MERCENARYPOST: u16 = 8;
pub const BT_BARRACKS: u16 = 9;
pub const BT_STOCKPILE: u16 = 10;
pub const BT_ARMORY: u16 = 11;
pub const BT_FLETCHER: u16 = 12;
pub const BT_BLACKSMITH: u16 = 13;
pub const BT_POLETURNER: u16 = 14;
pub const BT_ARMOURER: u16 = 15;
pub const BT_TANNER: u16 = 16;
pub const BT_BAKERY: u16 = 17;
pub const BT_BREWERY: u16 = 18;
pub const BT_GRANARY: u16 = 19;
pub const BT_QUARRY: u16 = 20;
pub const BT_INN: u16 = 22;
pub const BT_APOTHECARY: u16 = 23;
pub const BT_ENGINEERSGUILD: u16 = 24;
pub const BT_TUNNELERSGUILD: u16 = 25;
pub const BT_MARKETPLACE: u16 = 26;
pub const BT_WELL: u16 = 27;
pub const BT_OILSMELTER: u16 = 28;
pub const BT_WHEATFARM: u16 = 30;
pub const BT_HOPFARM: u16 = 31;
pub const BT_APPLEFARM: u16 = 32;
pub const BT_DAIRYFARM: u16 = 33;
pub const BT_MILL: u16 = 34;
pub const BT_STABLES: u16 = 35;
pub const BT_CHAPEL: u16 = 36;
pub const BT_CHURCH: u16 = 37;
pub const BT_CATHEDRAL: u16 = 38;
pub const BT_GATEHOUSELARGE: u16 = 45;
pub const BT_GATEHOUSESMALL: u16 = 46;
pub const BT_DRAWBRIDGE: u16 = 49;
pub const BT_FIREBALLISTA: u16 = 54;
pub const BT_GALLOWS: u16 = 62;
pub const BT_STOCKS: u16 = 63;
pub const BT_MAYPOLE: u16 = 65;
pub const BT_GARDEN: u16 = 66;
pub const BT_KILLINGPIT: u16 = 67;
pub const BT_PITCHDITCH: u16 = 68;
pub const BT_WATERPOT: u16 = 70;
pub const BT_TOWER1: u16 = 74;
pub const BT_TOWER2: u16 = 75;
pub const BT_TOWER3: u16 = 76;
pub const BT_TOWER4: u16 = 77;
pub const BT_TOWER5: u16 = 78;
pub const BT_CATAPULT: u16 = 80;
pub const BT_TREBUCHET: u16 = 81;
pub const BT_BATTERINGRAM: u16 = 82;
pub const BT_SIEGETOWER: u16 = 83;
pub const BT_SHIELD: u16 = 84;
pub const BT_MANGONEL: u16 = 86;
pub const BT_BALLISTA: u16 = 87;
pub const BT_CESSPIT: u16 = 91;
pub const BT_BURNINGSTAKE: u16 = 92;
pub const BT_GIBBET: u16 = 93;
pub const BT_DUNGEON: u16 = 94;
pub const BT_STRETCHINGRACK: u16 = 95;
pub const BT_CHOPPINGBLOCK: u16 = 97;
pub const BT_DUNKINGSTOOL: u16 = 98;
pub const BT_DOGCAGE: u16 = 99;
pub const BT_STATUE: u16 = 100;
pub const BT_SHRINE: u16 = 101;
pub const BT_DANCINGBEAR: u16 = 103;

/// OpenSHC `UnitType` IDs (exact engine indices).
pub const UT_TUNNELER: u16 = 5;
pub const UT_E_ARCHER: u16 = 22;
pub const UT_E_XBOW: u16 = 23;
pub const UT_E_SPEAR: u16 = 24;
pub const UT_E_PIKE: u16 = 25;
pub const UT_E_MACE: u16 = 26;
pub const UT_E_SWORD: u16 = 27;
pub const UT_E_KNIGHT: u16 = 28;
pub const UT_E_LADDER: u16 = 29;
pub const UT_E_ENGINEER: u16 = 30;
pub const UT_E_MONK: u16 = 37;
pub const UT_S_CATAPULT: u16 = 39;
pub const UT_S_TREBUCHET: u16 = 40;
pub const UT_S_MANGONEL: u16 = 41;
pub const UT_LORD: u16 = 55;
pub const UT_S_TOWER: u16 = 58;
pub const UT_S_BATTERINGRAM: u16 = 59;
pub const UT_S_SHIELD: u16 = 60;
pub const UT_S_BALLISTA: u16 = 61;
pub const UT_A_ARCHER: u16 = 70;
pub const UT_A_SLAVE: u16 = 71;
pub const UT_A_SLINGER: u16 = 72;
pub const UT_A_ASSASSIN: u16 = 73;
pub const UT_A_HARCHER: u16 = 74;
pub const UT_A_SWORDSMAN: u16 = 75;
pub const UT_A_FIRETHROWER: u16 = 76;
pub const UT_S_FBALLISTA: u16 = 77;

/// Projectile class used by ranged / siege units for OpenSHC victim-indexed damage lookup.
pub const PROJ_NONE: u8 = 0;
pub const PROJ_ARROW: u8 = 1;
pub const PROJ_BOLT: u8 = 2;
pub const PROJ_STONE: u8 = 3;
pub const PROJ_FIRE: u8 = 4;
pub const PROJ_SIEGE_ROCK: u8 = 5;
pub const PROJ_BALLISTA: u8 = 6;

/// Combat and cost specification of a single unit type.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct UnitSpec {
    pub id: u16,
    pub gold: u32,
    pub hp: f64,
    pub weapon_a: u16,
    pub weapon_b: u16,
    pub needs_horse: bool,
    pub is_euro: bool,
    pub is_ranged: bool,
    pub can_climb_towers: bool,
    pub range: f64,
    /// Baseline ranged HP damage per 100 ticks against a standard infantry target.
    pub ranged_dps: f64,
    /// Baseline melee HP damage per tick against standard infantry (`DAT_MELEE_DAMAGE`).
    pub melee_dps: f64,
    /// Movement speed in tiles per 100 ticks (`100.0 / pace_ticks_per_tile`; higher = faster).
    pub speed: f64,
    /// OpenSHC `buildingDamage` per melee strike against economic/military buildings.
    pub building_damage: f64,
    /// OpenSHC `wallDamage` per melee strike against stone walls/fortifications.
    pub wall_damage: f64,
    /// OpenSHC moat-digging eligibility (`UT_E_ARCHER`, `UT_E_SPEAR`, `UT_E_PIKE`, `UT_E_MACE`,
    /// `UT_E_ENGINEER`, `UT_A_SLAVE`).
    pub can_dig_moat: bool,
}

impl Default for UnitSpec {
    fn default() -> Self {
        Self {
            id: 0,
            gold: 0,
            hp: 0.0,
            weapon_a: 0,
            weapon_b: 0,
            needs_horse: false,
            is_euro: false,
            is_ranged: false,
            can_climb_towers: false,
            range: 0.0,
            ranged_dps: 0.0,
            melee_dps: 0.0,
            speed: 0.0,
            building_damage: 0.0,
            wall_damage: 0.0,
            can_dig_moat: false,
        }
    }
}

/// Resource cost (`KOSTEN` / `DAT_BUILDING_COST`) of a building type.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct BuildingCost {
    pub wood: u32,
    pub stone: u32,
    pub gold: u32,
    pub iron: u32,
    pub pitch: u32,
}

impl BuildingCost {
    #[inline]
    pub const fn new(wood: u32, stone: u32, iron: u32, pitch: u32, gold: u32) -> Self {
        Self {
            wood,
            stone,
            gold,
            iron,
            pitch,
        }
    }

    /// Evaluates total gold-equivalent build cost at live market buy prices.
    #[inline]
    pub fn total_gold_equiv(&self, rules: &LiveRuleset) -> f64 {
        self.gold as f64
            + self.wood as f64 * rules.market_buy_price(RT_WOOD)
            + self.stone as f64 * rules.market_buy_price(RT_STONE)
            + self.iron as f64 * rules.market_buy_price(RT_IRON)
            + self.pitch as f64 * rules.market_buy_price(RT_PITCH)
    }
}

/// Complete active-match ruleset holding unit stats, melee matrix, building costs (`KOSTEN`),
/// live market prices, fear/tax/food formulas, and workshop production parameters.
#[derive(Debug, Clone, PartialEq)]
pub struct LiveRuleset {
    pub units: [UnitSpec; NUM_UNITS],
    /// 80×80 OpenSHC `DAT_MELEE_DAMAGE[attacker][defender]` damage per melee tick.
    pub melee_matrix: Box<[[u16; NUM_UNITS]; NUM_UNITS]>,
    /// Victim-indexed OpenSHC ranged damage tables (`processEntityDamageToUnit.cpp:237-246`).
    pub arrow_dmg_taken: [u32; NUM_UNITS],
    pub bolt_dmg_taken: [u32; NUM_UNITS],
    pub stone_dmg_taken: [u32; NUM_UNITS],
    pub shot_cycle_ticks: [u16; NUM_UNITS],
    pub projectile_kind: [u8; NUM_UNITS],
    /// Building costs indexed by OpenSHC `BuildingType` (`0..112`).
    pub building_costs: [BuildingCost; NUM_BUILDINGS],
    /// Building max HP indexed by OpenSHC `BuildingType` (`0..112`).
    pub building_hp: [f64; NUM_BUILDINGS],
    /// Per-piece market buy price indexed by `ResourceType` (`0..26`).
    pub market_buy: [f64; NUM_WARES],
    /// Per-piece market sell price indexed by `ResourceType` (`0..26`).
    pub market_sell: [f64; NUM_WARES],
    /// Maximum Good Things (`+5`) combat damage bonus in percent (Vanilla `+25.0`, Ascension `+40.0`).
    pub fear_good_dmg_pct: f64,
    /// Maximum Bad Things (`-5`) combat damage penalty in percent (Vanilla `-25.0`, Ascension `-20.0`).
    pub fear_bad_dmg_pct: f64,
    /// Maximum Bad Things (`-5`) goods production bonus in percent (Vanilla `+50.0`, Ascension `+80.0`).
    pub fear_bad_prod_pct: f64,
    /// Maximum Good Things (`+5`) worker-break production penalty in percent (Vanilla `-50.0`, Ascension `-40.0`).
    pub fear_good_prod_pct: f64,
    /// Weekly popularity hundredths for fear factor `-5..=+5` (index `level + 5`).
    pub fear_pop_weekly: [i32; 11],
    /// Skirmish production bonus in percent (`+50.0` on boosted chains; Bread chain is NOT boosted).
    pub skirmish_boost_pct: f64,
    /// Engine Skirmish AI food consumption multiplier (`0.60` = `180/300`; human/held seats use `1.0`).
    pub ai_food_discount: f64,
    /// Neutral tax level (Vanilla `3`, Ascension `2`).
    pub tax_neutral_level: u8,
    /// Weekly popularity hundredths per tax level `0..=11`.
    pub tax_pop_weekly: [i32; 12],
    /// Monthly gold per peasant per tax level `0..=11` (negative = bribe).
    pub tax_gold_per_pop_month: [f64; 12],
    /// Weekly popularity hundredths per ration level `0..=4` (None..Double).
    pub ration_pop_weekly: [i32; 5],
    /// Stone consumed per catapult/trebuchet ammo refill (`TryAcquireAmmunitionOrPlanToBuyStone.cpp`).
    pub siege_ammo_refill_stone: u32,
    /// Shots gained per ammo refill (Vanilla `20`, Ascension `10`).
    pub siege_ammo_refill_shots: u32,
    /// Structural building damage per Catapult rock (Vanilla `30`, Ascension `40`).
    pub catapult_rock_damage: f64,
    /// Structural building damage per Trebuchet rock (Vanilla `90`, Ascension `120`).
    pub trebuchet_rock_damage: f64,
    /// Base Ballista bolt damage against standard infantry (Vanilla `10_000`, Ascension `15_000`).
    pub ballista_unit_damage: f64,
    /// Base `ComputeGoodsProduced` delivery per trip by `ResourceType`.
    pub delivery_base: [f64; NUM_WARES],
    /// Whether `ComputeGoodsProduced` receives the skirmish `+50%` boost by `ResourceType`.
    pub delivery_skirmish_boosted: [bool; NUM_WARES],
    /// Standing crafting ticks per workshop round for weapon slots `0..8`.
    pub workshop_work_ticks: [f64; NUM_WEAPON_SLOTS],
    /// Stockpile input resource quantity per workshop round for weapon slots `0..8`.
    pub workshop_input_qty: [f64; NUM_WEAPON_SLOTS],
    /// Stockpile input `ResourceType` (`0` = no stockpile ware, e.g. Tanner cows) for slots `0..8`.
    pub workshop_input_ware: [u16; NUM_WEAPON_SLOTS],
    /// Flagons poured per barrel of Ale at an Inn (Vanilla `160.0`, Ascension `120.0`).
    pub flagons_per_barrel: f64,
    /// Ticks between flagons poured at a staffed Inn (exact OpenSHC `updateAleRate`: `36.0`).
    pub ale_ticks_per_flagon: f64,
    /// Per-tick damage dealt by burning pitch/building fire tiles (exact OpenSHC `AFireSpreadFunction`: `75.0`).
    pub fire_tile_damage: f64,
}

impl Default for LiveRuleset {
    fn default() -> Self {
        Self::vanilla_default()
    }
}

impl LiveRuleset {
    /// Constructs the exact OpenSHC 1.41 HD Vanilla ruleset verified from `Stronghold Crusader.exe`.
    pub fn vanilla_default() -> Self {
        let mut units = [UnitSpec::default(); NUM_UNITS];
        for (i, u) in units.iter_mut().enumerate() {
            u.id = i as u16;
        }

        let mut arrow_dmg_taken = [2000u32; NUM_UNITS];
        let mut bolt_dmg_taken = [10000u32; NUM_UNITS];
        let mut stone_dmg_taken = [1000u32; NUM_UNITS];
        let mut shot_cycle_ticks = [0u16; NUM_UNITS];
        let mut projectile_kind = [PROJ_NONE; NUM_UNITS];

        // Exact exe-verified DAT_BASE_HP, DAT_ARROW_DAMAGE, DAT_BOLT_DAMAGE, DAT_STONE_DAMAGE,
        // DAT_ABLE_TO_CLIMB_TOWERS, ranges (unit_ranges.json), paces (fight.json), and weapon IDs.
        #[allow(clippy::too_many_arguments)]
        let mut set_unit = |id: u16,
                            gold: u32,
                            hp: f64,
                            weapon_a: u16,
                            weapon_b: u16,
                            needs_horse: bool,
                            is_euro: bool,
                            is_ranged: bool,
                            can_climb_towers: bool,
                            range: f64,
                            pace_ticks: f64,
                            arr: u32,
                            bolt: u32,
                            stone: u32,
                            shot_cycle: u16,
                            proj: u8,
                            melee_base: f64| {
            let idx = id as usize;
            let speed = if pace_ticks > 0.0 {
                100.0 / pace_ticks
            } else {
                0.0
            };
            arrow_dmg_taken[idx] = arr;
            bolt_dmg_taken[idx] = bolt;
            stone_dmg_taken[idx] = stone;
            shot_cycle_ticks[idx] = shot_cycle;
            projectile_kind[idx] = proj;
            let ref_hit = match proj {
                PROJ_ARROW => 1500.0,       // vs Assassin/Xbow baseline
                PROJ_BOLT => 5000.0,        // vs Xbow/Mace baseline
                PROJ_STONE => 1000.0,       // vs Archer baseline
                PROJ_FIRE => 37.0 * 40.0,   // burning tile ticks
                PROJ_SIEGE_ROCK => 15000.0, // splash rock
                PROJ_BALLISTA => 10000.0,   // bolt vs troops
                _ => 0.0,
            };
            let ranged_dps = if is_ranged && shot_cycle > 0 {
                ref_hit * 100.0 / (shot_cycle as f64)
            } else {
                0.0
            };
            units[idx] = UnitSpec {
                id,
                gold,
                hp,
                weapon_a,
                weapon_b,
                needs_horse,
                is_euro,
                is_ranged,
                can_climb_towers,
                range,
                ranged_dps,
                melee_dps: melee_base,
                speed,
                building_damage: 0.0,
                wall_damage: 0.0,
                can_dig_moat: false,
            };
        };

        // European & Specialist units
        set_unit(UT_TUNNELER, 30, 10_000.0, 0, 0, false, true, false, true, 0.0, 12.0, 5000, 15000, 5000, 0, PROJ_NONE, 25.0);
        set_unit(UT_E_ARCHER, 12, 10_000.0, RT_BOW, 0, false, true, true, true, 54.0, 12.0, 2000, 15000, 1000, 129, PROJ_ARROW, 10.0);
        set_unit(UT_E_XBOW, 20, 15_000.0, RT_CROSSBOW, RT_LEATHERARMOR, false, true, true, true, 54.0, 24.0, 1500, 5000, 750, 228, PROJ_BOLT, 10.0);
        set_unit(UT_E_SPEAR, 8, 10_000.0, RT_SPEAR, 0, false, true, false, true, 0.0, 16.0, 3500, 15000, 1800, 0, PROJ_NONE, 20.0);
        set_unit(UT_E_PIKE, 20, 50_000.0, RT_PIKE, RT_IRONARMOR, false, true, false, true, 0.0, 24.0, 1000, 3000, 500, 0, PROJ_NONE, 20.0);
        set_unit(UT_E_MACE, 20, 15_000.0, RT_MACE, RT_LEATHERARMOR, false, true, false, true, 0.0, 12.0, 1000, 5000, 500, 0, PROJ_NONE, 75.0);
        set_unit(UT_E_SWORD, 40, 25_000.0, RT_SWORD, RT_IRONARMOR, false, true, false, true, 0.0, 40.0, 150, 2200, 150, 0, PROJ_NONE, 100.0);
        set_unit(UT_E_KNIGHT, 40, 20_000.0, RT_SWORD, RT_IRONARMOR, true, true, false, false, 0.0, 10.7, 150, 2500, 150, 0, PROJ_NONE, 80.0);
        set_unit(UT_E_LADDER, 4, 5_000.0, 0, 0, false, true, false, false, 0.0, 12.0, 1000, 2500, 2500, 0, PROJ_NONE, 2.0);
        set_unit(UT_E_ENGINEER, 30, 5_000.0, 0, 0, false, true, false, true, 0.0, 12.0, 2000, 10000, 2000, 0, PROJ_NONE, 2.0);
        set_unit(UT_E_MONK, 10, 15_000.0, 0, 0, false, true, false, true, 0.0, 24.0, 4000, 7000, 500, 0, PROJ_NONE, 50.0);
        set_unit(UT_LORD, 0, 150_000.0, 0, 0, false, true, false, true, 0.0, 24.0, 100, 150, 100, 0, PROJ_NONE, 150.0);

        // Siege engines
        set_unit(UT_S_CATAPULT, 150, 10_000.0, 0, 0, false, true, true, false, 75.0, 32.0, 300, 1500, 200, 320, PROJ_SIEGE_ROCK, 2.0);
        set_unit(UT_S_TREBUCHET, 150, 12_000.0, 0, 0, false, true, true, false, 85.0, 0.0, 200, 1000, 150, 360, PROJ_SIEGE_ROCK, 2.0);
        set_unit(UT_S_MANGONEL, 50, 10_000.0, 0, 0, false, true, true, false, 70.0, 0.0, 1200, 1500, 1000, 300, PROJ_SIEGE_ROCK, 2.0);
        set_unit(UT_S_TOWER, 150, 240_000.0, 0, 0, false, true, false, false, 0.0, 20.0, 3000, 8000, 2000, 0, PROJ_NONE, 2.0);
        set_unit(UT_S_BATTERINGRAM, 150, 150_000.0, 0, 0, false, true, false, false, 0.0, 32.0, 3000, 8000, 2000, 0, PROJ_NONE, 2.0);
        set_unit(UT_S_SHIELD, 5, 10_000.0, 0, 0, false, true, false, true, 0.0, 12.0, 50, 150, 10, 0, PROJ_NONE, 2.0);
        set_unit(UT_S_BALLISTA, 50, 10_000.0, 0, 0, false, true, true, true, 85.0, 0.0, 2000, 3000, 1000, 240, PROJ_BALLISTA, 2.0);
        set_unit(UT_S_FBALLISTA, 150, 10_000.0, 0, 0, false, false, true, false, 54.0, 48.0, 500, 500, 100, 260, PROJ_BALLISTA, 10.0);

        // Arabian mercenary units
        set_unit(UT_A_ARCHER, 75, 12_000.0, 0, 0, false, false, true, true, 54.0, 12.0, 2000, 10000, 500, 90, PROJ_ARROW, 15.0);
        set_unit(UT_A_SLAVE, 5, 6_000.0, 0, 0, false, false, false, true, 0.0, 12.0, 7000, 6000, 4000, 0, PROJ_NONE, 10.0);
        set_unit(UT_A_SLINGER, 12, 9_000.0, 0, 0, false, false, true, true, 22.0, 12.0, 4000, 8000, 3000, 65, PROJ_STONE, 20.0);
        set_unit(UT_A_ASSASSIN, 60, 15_000.0, 0, 0, false, false, false, true, 0.0, 16.0, 1500, 8000, 500, 0, PROJ_NONE, 80.0);
        set_unit(UT_A_HARCHER, 80, 10_000.0, 0, 0, false, false, true, false, 54.0, 10.7, 1250, 8000, 500, 78, PROJ_ARROW, 20.0);
        set_unit(UT_A_SWORDSMAN, 80, 20_000.0, 0, 0, false, false, false, true, 0.0, 32.0, 300, 8000, 200, 0, PROJ_NONE, 100.0);
        set_unit(UT_A_FIRETHROWER, 100, 7_000.0, 0, 0, false, false, true, true, 11.0, 24.0, 1250, 8000, 400, 120, PROJ_FIRE, 15.0);

        // Exact OpenSHC Vanilla buildingDamage / wallDamage / moat-digging flags (shc_kb.py verified)
        for (ut, bldg, wall, digs) in [
            (UT_TUNNELER, 30.0, 20.0, false),
            (UT_E_ARCHER, 4.0, 2.0, true),
            (UT_E_XBOW, 0.0, 0.0, false),
            (UT_E_SPEAR, 20.0, 4.0, true),
            (UT_E_PIKE, 20.0, 6.0, true),
            (UT_E_MACE, 35.0, 6.0, true),
            (UT_E_SWORD, 70.0, 10.0, false),
            (UT_E_KNIGHT, 70.0, 10.0, false),
            (UT_E_ENGINEER, 0.0, 0.0, true),
            (UT_E_MONK, 30.0, 4.0, false),
            (UT_LORD, 70.0, 10.0, false),
            (UT_A_ARCHER, 4.0, 2.0, false),
            (UT_A_SLAVE, 1.0, 0.0, true),
            (UT_A_SLINGER, 4.0, 2.0, false),
            (UT_A_ASSASSIN, 70.0, 10.0, false),
            (UT_A_HARCHER, 4.0, 2.0, false),
            (UT_A_SWORDSMAN, 5.0, 2.0, false),
            (UT_A_FIRETHROWER, 5.0, 0.0, false),
        ] {
            let u = &mut units[ut as usize];
            u.building_damage = bldg;
            u.wall_damage = wall;
            u.can_dig_moat = digs;
        }

        // Populate exact OpenSHC 80×80 melee damage matrix (openshc-melee.v1.json)
        let mut melee_matrix = Box::new([[0u16; NUM_UNITS]; NUM_UNITS]);
        let fill_row = |mat: &mut [[u16; NUM_UNITS]; NUM_UNITS],
                        atk: u16,
                        base: u16,
                        vs_heavy: u16,
                        vs_slave: u16,
                        vs_slinger: u16| {
            let row = &mut mat[atk as usize];
            for v in row.iter_mut() {
                *v = base;
            }
            row[UT_E_SWORD as usize] = vs_heavy;
            row[UT_E_KNIGHT as usize] = vs_heavy;
            row[UT_A_SLAVE as usize] = vs_slave;
            row[UT_A_SLINGER as usize] = vs_slinger;
        };
        fill_row(&mut melee_matrix, UT_TUNNELER, 25, 25, 40, 30);
        fill_row(&mut melee_matrix, UT_E_ARCHER, 10, 10, 20, 20);
        fill_row(&mut melee_matrix, UT_E_XBOW, 10, 10, 20, 20);
        fill_row(&mut melee_matrix, UT_E_SPEAR, 20, 20, 40, 30);
        fill_row(&mut melee_matrix, UT_E_PIKE, 20, 20, 40, 40);
        fill_row(&mut melee_matrix, UT_E_MACE, 75, 25, 150, 120);
        fill_row(&mut melee_matrix, UT_E_SWORD, 100, 50, 200, 150);
        fill_row(&mut melee_matrix, UT_E_KNIGHT, 80, 50, 160, 120);
        fill_row(&mut melee_matrix, UT_E_LADDER, 2, 2, 2, 2);
        fill_row(&mut melee_matrix, UT_E_ENGINEER, 2, 2, 2, 2);
        fill_row(&mut melee_matrix, UT_E_MONK, 50, 50, 80, 80);
        fill_row(&mut melee_matrix, UT_LORD, 150, 150, 200, 200);
        fill_row(&mut melee_matrix, UT_A_ARCHER, 15, 15, 30, 30);
        melee_matrix[UT_A_ARCHER as usize][UT_E_MONK as usize] = 10;
        melee_matrix[UT_A_ARCHER as usize][UT_LORD as usize] = 10;
        for t in [UT_A_ARCHER, UT_A_ASSASSIN, UT_A_HARCHER, UT_A_SWORDSMAN, UT_A_FIRETHROWER] {
            melee_matrix[UT_A_ARCHER as usize][t as usize] = 20;
        }
        fill_row(&mut melee_matrix, UT_A_SLAVE, 10, 10, 20, 20);
        fill_row(&mut melee_matrix, UT_A_SLINGER, 20, 20, 25, 25);
        fill_row(&mut melee_matrix, UT_A_ASSASSIN, 80, 80, 250, 250);
        fill_row(&mut melee_matrix, UT_A_HARCHER, 20, 20, 25, 25);
        fill_row(&mut melee_matrix, UT_A_SWORDSMAN, 100, 50, 200, 150);
        fill_row(&mut melee_matrix, UT_A_FIRETHROWER, 15, 15, 25, 15);
        for eng in [UT_S_CATAPULT, UT_S_TREBUCHET, UT_S_MANGONEL, UT_S_TOWER, UT_S_BATTERINGRAM, UT_S_SHIELD, UT_S_BALLISTA] {
            fill_row(&mut melee_matrix, eng, 2, 2, 2, 2);
        }
        fill_row(&mut melee_matrix, UT_S_FBALLISTA, 10, 10, 20, 10);
        // Trebuchet takes reduced melee damage (fight.json / units.json)
        melee_matrix[UT_E_ARCHER as usize][UT_S_TREBUCHET as usize] = 2;
        melee_matrix[UT_E_XBOW as usize][UT_S_TREBUCHET as usize] = 2;
        melee_matrix[UT_E_SPEAR as usize][UT_S_TREBUCHET as usize] = 6;
        melee_matrix[UT_E_PIKE as usize][UT_S_TREBUCHET as usize] = 12;
        melee_matrix[UT_E_MACE as usize][UT_S_TREBUCHET as usize] = 20;
        melee_matrix[UT_E_SWORD as usize][UT_S_TREBUCHET as usize] = 40;
        melee_matrix[UT_E_KNIGHT as usize][UT_S_TREBUCHET as usize] = 30;
        melee_matrix[UT_A_SWORDSMAN as usize][UT_S_TREBUCHET as usize] = 40;
        melee_matrix[UT_A_ASSASSIN as usize][UT_S_TREBUCHET as usize] = 2;

        // Exact Vanilla 1.41 DAT_BUILDING_COST (wood, stone, iron, pitch, gold)
        let mut building_costs = [BuildingCost::default(); NUM_BUILDINGS];
        building_costs[BT_HOVEL as usize] = BuildingCost::new(6, 0, 0, 0, 0);
        building_costs[BT_WOODCUTTERSHUT as usize] = BuildingCost::new(3, 0, 0, 0, 0);
        building_costs[BT_OXTETHER as usize] = BuildingCost::new(5, 0, 0, 0, 0);
        building_costs[BT_IRONMINE as usize] = BuildingCost::new(20, 0, 0, 0, 0);
        building_costs[BT_PITCHRIG as usize] = BuildingCost::new(20, 0, 0, 0, 0);
        building_costs[BT_HUNTERSHUT as usize] = BuildingCost::new(5, 0, 0, 0, 0);
        building_costs[BT_MERCENARYPOST as usize] = BuildingCost::new(10, 0, 0, 0, 0);
        building_costs[BT_BARRACKS as usize] = BuildingCost::new(0, 15, 0, 0, 0);
        building_costs[BT_STOCKPILE as usize] = BuildingCost::new(0, 0, 0, 0, 0);
        building_costs[BT_ARMORY as usize] = BuildingCost::new(5, 0, 0, 0, 0);
        building_costs[BT_FLETCHER as usize] = BuildingCost::new(20, 0, 0, 0, 100);
        building_costs[BT_BLACKSMITH as usize] = BuildingCost::new(20, 0, 0, 0, 200);
        building_costs[BT_POLETURNER as usize] = BuildingCost::new(10, 0, 0, 0, 100);
        building_costs[BT_ARMOURER as usize] = BuildingCost::new(20, 0, 0, 0, 100);
        building_costs[BT_TANNER as usize] = BuildingCost::new(10, 0, 0, 0, 100);
        building_costs[BT_BAKERY as usize] = BuildingCost::new(10, 0, 0, 0, 0);
        building_costs[BT_BREWERY as usize] = BuildingCost::new(10, 0, 0, 0, 0);
        building_costs[BT_GRANARY as usize] = BuildingCost::new(5, 0, 0, 0, 0);
        building_costs[BT_QUARRY as usize] = BuildingCost::new(20, 0, 0, 0, 0);
        building_costs[BT_INN as usize] = BuildingCost::new(20, 0, 0, 0, 100);
        building_costs[BT_APOTHECARY as usize] = BuildingCost::new(20, 0, 0, 0, 150);
        building_costs[BT_ENGINEERSGUILD as usize] = BuildingCost::new(10, 0, 0, 0, 100);
        building_costs[BT_TUNNELERSGUILD as usize] = BuildingCost::new(10, 0, 0, 0, 100);
        building_costs[BT_MARKETPLACE as usize] = BuildingCost::new(5, 0, 0, 0, 0);
        building_costs[BT_WELL as usize] = BuildingCost::new(0, 0, 0, 0, 30);
        building_costs[BT_OILSMELTER as usize] = BuildingCost::new(0, 0, 10, 0, 100);
        building_costs[BT_WHEATFARM as usize] = BuildingCost::new(15, 0, 0, 0, 0);
        building_costs[BT_HOPFARM as usize] = BuildingCost::new(15, 0, 0, 0, 0);
        building_costs[BT_APPLEFARM as usize] = BuildingCost::new(5, 0, 0, 0, 0);
        building_costs[BT_DAIRYFARM as usize] = BuildingCost::new(10, 0, 0, 0, 0);
        building_costs[BT_MILL as usize] = BuildingCost::new(20, 0, 0, 0, 0);
        building_costs[BT_STABLES as usize] = BuildingCost::new(20, 0, 0, 0, 400);
        building_costs[BT_CHAPEL as usize] = BuildingCost::new(0, 0, 0, 0, 250);
        building_costs[BT_CHURCH as usize] = BuildingCost::new(0, 0, 0, 0, 500);
        building_costs[BT_CATHEDRAL as usize] = BuildingCost::new(0, 0, 0, 0, 1000);
        building_costs[BT_GATEHOUSELARGE as usize] = BuildingCost::new(0, 20, 0, 0, 0);
        building_costs[BT_GATEHOUSESMALL as usize] = BuildingCost::new(0, 10, 0, 0, 0);
        building_costs[BT_DRAWBRIDGE as usize] = BuildingCost::new(10, 0, 0, 0, 0);
        building_costs[BT_GALLOWS as usize] = BuildingCost::new(0, 0, 0, 0, 50);
        building_costs[BT_STOCKS as usize] = BuildingCost::new(0, 0, 0, 0, 45);
        building_costs[BT_MAYPOLE as usize] = BuildingCost::new(0, 0, 0, 0, 25);
        building_costs[BT_GARDEN as usize] = BuildingCost::new(0, 0, 0, 0, 30);
        building_costs[BT_KILLINGPIT as usize] = BuildingCost::new(6, 0, 0, 0, 0);
        building_costs[BT_PITCHDITCH as usize] = BuildingCost::new(0, 0, 0, 1, 0);
        building_costs[BT_WATERPOT as usize] = BuildingCost::new(0, 0, 0, 0, 60);
        building_costs[BT_TOWER1 as usize] = BuildingCost::new(0, 10, 0, 0, 0);
        building_costs[BT_TOWER2 as usize] = BuildingCost::new(0, 10, 0, 0, 0);
        building_costs[BT_TOWER3 as usize] = BuildingCost::new(0, 15, 0, 0, 0);
        building_costs[BT_TOWER4 as usize] = BuildingCost::new(0, 35, 0, 0, 0);
        building_costs[BT_TOWER5 as usize] = BuildingCost::new(0, 40, 0, 0, 0);
        building_costs[BT_FIREBALLISTA as usize] = BuildingCost::new(0, 0, 0, 0, 150);
        building_costs[BT_CATAPULT as usize] = BuildingCost::new(0, 0, 0, 0, 150);
        building_costs[BT_TREBUCHET as usize] = BuildingCost::new(0, 0, 0, 0, 150);
        building_costs[BT_BATTERINGRAM as usize] = BuildingCost::new(0, 0, 0, 0, 150);
        building_costs[BT_SIEGETOWER as usize] = BuildingCost::new(0, 0, 0, 0, 150);
        building_costs[BT_SHIELD as usize] = BuildingCost::new(0, 0, 0, 0, 5);
        building_costs[BT_MANGONEL as usize] = BuildingCost::new(0, 0, 0, 0, 50);
        building_costs[BT_BALLISTA as usize] = BuildingCost::new(0, 0, 0, 0, 50);
        building_costs[BT_CESSPIT as usize] = BuildingCost::new(0, 0, 0, 0, 40);

        // Exact Vanilla 1.41 fortification & core building HP (`DAT_BUILDING_HP`)
        let mut building_hp = [200.0f64; NUM_BUILDINGS];
        building_hp[BT_GATEHOUSELARGE as usize] = 2000.0;
        building_hp[BT_GATEHOUSESMALL as usize] = 1000.0;
        building_hp[BT_DRAWBRIDGE as usize] = 100.0;
        building_hp[BT_TOWER1 as usize] = 250.0;
        building_hp[BT_TOWER2 as usize] = 1000.0;
        building_hp[BT_TOWER3 as usize] = 1200.0;
        building_hp[BT_TOWER4 as usize] = 1600.0;
        building_hp[BT_TOWER5 as usize] = 2000.0;
        building_hp[BT_BARRACKS as usize] = 600.0;
        building_hp[BT_ARMORY as usize] = 300.0;
        building_hp[BT_ENGINEERSGUILD as usize] = 400.0;
        building_hp[BT_STABLES as usize] = 500.0;
        building_hp[BT_CATAPULT as usize] = 600.0;
        building_hp[BT_TREBUCHET as usize] = 600.0;
        building_hp[BT_BATTERINGRAM as usize] = 600.0;
        building_hp[BT_SIEGETOWER as usize] = 600.0;
        building_hp[BT_SHIELD as usize] = 600.0;
        building_hp[BT_MANGONEL as usize] = 600.0;
        building_hp[BT_BALLISTA as usize] = 600.0;
        building_hp[BT_FIREBALLISTA as usize] = 600.0;
        building_costs[BT_BURNINGSTAKE as usize] = BuildingCost::new(0, 0, 0, 0, 45);
        building_costs[BT_GIBBET as usize] = BuildingCost::new(0, 0, 0, 0, 50);
        building_costs[BT_DUNGEON as usize] = BuildingCost::new(0, 0, 0, 0, 40);
        building_costs[BT_STRETCHINGRACK as usize] = BuildingCost::new(0, 0, 0, 0, 45);
        building_costs[BT_CHOPPINGBLOCK as usize] = BuildingCost::new(0, 0, 0, 0, 45);
        building_costs[BT_DUNKINGSTOOL as usize] = BuildingCost::new(0, 0, 0, 0, 40);
        building_costs[BT_DOGCAGE as usize] = BuildingCost::new(10, 0, 0, 0, 100);
        building_costs[BT_STATUE as usize] = BuildingCost::new(0, 0, 0, 0, 30);
        building_costs[BT_SHRINE as usize] = BuildingCost::new(0, 0, 0, 0, 30);
        building_costs[BT_DANCINGBEAR as usize] = BuildingCost::new(0, 0, 0, 0, 20);

        // Exact Vanilla 1.41 per-piece market buy/sell prices (goods.json lot-of-5 / 5.0)
        let mut market_buy = [0.0f64; NUM_WARES];
        let mut market_sell = [0.0f64; NUM_WARES];
        let mut set_price = |rt: u16, buy5: f64, sell5: f64| {
            market_buy[rt as usize] = buy5 / 5.0;
            market_sell[rt as usize] = sell5 / 5.0;
        };
        set_price(RT_WOOD, 20.0, 5.0);
        set_price(RT_HOPS, 75.0, 40.0);
        set_price(RT_STONE, 70.0, 35.0);
        set_price(RT_IRON, 225.0, 115.0);
        set_price(RT_PITCH, 100.0, 50.0);
        set_price(RT_PARTIALPITCH, 100.0, 50.0);
        set_price(RT_WHEAT, 115.0, 40.0);
        set_price(RT_BREAD, 40.0, 20.0);
        set_price(RT_CHEESE, 40.0, 20.0);
        set_price(RT_MEAT, 40.0, 20.0);
        set_price(RT_APPLE, 40.0, 20.0);
        set_price(RT_ALE, 100.0, 50.0);
        set_price(RT_FLOUR, 160.0, 50.0);
        set_price(RT_BOW, 155.0, 75.0);
        set_price(RT_CROSSBOW, 290.0, 150.0);
        set_price(RT_SPEAR, 100.0, 50.0);
        set_price(RT_PIKE, 180.0, 90.0);
        set_price(RT_MACE, 290.0, 150.0);
        set_price(RT_SWORD, 290.0, 150.0);
        set_price(RT_LEATHERARMOR, 125.0, 60.0);
        set_price(RT_IRONARMOR, 290.0, 150.0);

        // Exact OpenSHC ComputeGoodsProduced base delivery and skirmish boost flags
        let mut delivery_base = [1.0f64; NUM_WARES];
        delivery_base[RT_WOOD as usize] = 12.0;
        delivery_base[RT_HOPS as usize] = 2.0;
        delivery_base[RT_STONE as usize] = 8.0;
        delivery_base[RT_IRON as usize] = 1.0;
        delivery_base[RT_PITCH as usize] = 1.0;
        delivery_base[RT_WHEAT as usize] = 2.0;
        delivery_base[RT_BREAD as usize] = 8.0;
        delivery_base[RT_CHEESE as usize] = 3.0;
        delivery_base[RT_MEAT as usize] = 6.0;
        delivery_base[RT_APPLE as usize] = 3.0;
        delivery_base[RT_ALE as usize] = 1.0;
        delivery_base[RT_FLOUR as usize] = 1.0;

        let mut delivery_skirmish_boosted = [true; NUM_WARES];
        // OpenSHC UpdateMiller.cpp:218 / UpdateWheatFarmer / UpdateBaker: NO skirmish boost!
        delivery_skirmish_boosted[RT_WHEAT as usize] = false;
        delivery_skirmish_boosted[RT_FLOUR as usize] = false;
        delivery_skirmish_boosted[RT_BREAD as usize] = false;

        Self {
            units,
            melee_matrix,
            arrow_dmg_taken,
            bolt_dmg_taken,
            stone_dmg_taken,
            shot_cycle_ticks,
            projectile_kind,
            building_costs,
            building_hp,
            market_buy,
            market_sell,
            fear_good_dmg_pct: 25.0,
            fear_bad_dmg_pct: -25.0,
            fear_bad_prod_pct: 50.0,
            fear_good_prod_pct: -50.0,
            fear_pop_weekly: [-125, -100, -75, -50, -25, 0, 25, 50, 75, 100, 125],
            skirmish_boost_pct: 50.0,
            ai_food_discount: 0.60,
            tax_neutral_level: 3,
            tax_pop_weekly: [175, 125, 75, 25, -50, -100, -150, -200, -300, -400, -500, -600],
            tax_gold_per_pop_month: [
                -1.0, -0.8, -0.6, 0.0, 0.6, 0.8, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0,
            ],
            ration_pop_weekly: [-200, -100, 0, 100, 200],
            siege_ammo_refill_stone: 10,
            siege_ammo_refill_shots: 20,
            catapult_rock_damage: 30.0,
            trebuchet_rock_damage: 90.0,
            ballista_unit_damage: 10_000.0,
            delivery_base,
            delivery_skirmish_boosted,
            // Order: [BOW, CROSSBOW, SPEAR, PIKE, MACE, SWORD, LEATHER, IRONARMOR]
            workshop_work_ticks: [600.0, 550.0, 366.0, 500.0, 550.0, 600.0, 450.0, 600.0],
            workshop_input_qty: [2.0, 3.0, 1.0, 2.0, 1.0, 1.0, 0.0, 1.0],
            workshop_input_ware: [
                RT_WOOD, RT_WOOD, RT_WOOD, RT_WOOD, RT_IRON, RT_IRON, 0, RT_IRON,
            ],
            flagons_per_barrel: 160.0,
            ale_ticks_per_flagon: 36.0,
            fire_tile_damage: 75.0,
        }
    }

    /// Parses a `LiveRuleset` by overlaying any provided JSON fields onto `vanilla_default()`.
    ///
    /// Supports both per-piece prices (`market_buy`, `market_sell`) and lot-of-5 tables
    /// (`market_buy_lot5`, `market_sell_lot5`, `five_pieces`), sparse or dense `units`,
    /// `building_costs`, `melee_matrix`, and fear/tax/food/delivery overrides.
    pub fn from_json(json: &Json) -> Self {
        let mut r = Self::vanilla_default();

        if let Some(v) = json.get("fear_good_dmg_pct").and_then(Json::as_f64) {
            r.fear_good_dmg_pct = v.clamp(0.0, 200.0);
        }
        if let Some(v) = json.get("fear_bad_dmg_pct").and_then(Json::as_f64) {
            r.fear_bad_dmg_pct = -v.abs().clamp(0.0, 95.0);
        }
        if let Some(v) = json.get("fear_bad_prod_pct").and_then(Json::as_f64) {
            r.fear_bad_prod_pct = v.clamp(0.0, 400.0);
        }
        if let Some(v) = json.get("fear_good_prod_pct").and_then(Json::as_f64) {
            r.fear_good_prod_pct = -v.abs().clamp(0.0, 95.0);
        }
        if let Some(v) = json.get("skirmish_boost_pct").and_then(Json::as_f64) {
            r.skirmish_boost_pct = v.clamp(0.0, 300.0);
        }
        if let Some(v) = json.get("ai_food_discount").and_then(Json::as_f64) {
            r.ai_food_discount = v.clamp(0.0, 2.0);
        }
        if let Some(v) = json.get("tax_neutral_level").and_then(Json::as_u32) {
            r.tax_neutral_level = (v as u8).min(11);
        }
        if let Some(v) = json.get("siege_ammo_refill_stone").and_then(Json::as_u32) {
            r.siege_ammo_refill_stone = v;
        }
        if let Some(v) = json.get("siege_ammo_refill_shots").and_then(Json::as_u32) {
            r.siege_ammo_refill_shots = v.max(1);
        }

        if let Some(arr) = json.get("fear_pop_weekly").and_then(Json::as_arr) {
            for (i, item) in arr.iter().take(11).enumerate() {
                if let Some(v) = item.as_i64() {
                    r.fear_pop_weekly[i] = v as i32;
                }
            }
        }
        if let Some(arr) = json.get("tax_pop_weekly").and_then(Json::as_arr) {
            for (i, item) in arr.iter().take(12).enumerate() {
                if let Some(v) = item.as_i64() {
                    r.tax_pop_weekly[i] = v as i32;
                }
            }
        }
        if let Some(arr) = json.get("tax_gold_per_pop_month").and_then(Json::as_arr) {
            for (i, item) in arr.iter().take(12).enumerate() {
                if let Some(v) = item.as_f64() {
                    r.tax_gold_per_pop_month[i] = v;
                }
            }
        }
        if let Some(arr) = json.get("ration_pop_weekly").and_then(Json::as_arr) {
            for (i, item) in arr.iter().take(5).enumerate() {
                if let Some(v) = item.as_i64() {
                    r.ration_pop_weekly[i] = v as i32;
                }
            }
        }

        // Market prices: per-piece OR lot-of-5 (both object keyed by ware ID and array supported)
        let lot5_mode = json
            .get("price_unit")
            .and_then(Json::as_str)
            .is_some_and(|s| s.eq_ignore_ascii_case("lot5"));
        let default_div = if lot5_mode { 5.0 } else { 1.0 };

        if let Some(v) = json.get("market_buy") {
            apply_ware_f64_table(&mut r.market_buy, v, default_div);
        }
        if let Some(v) = json.get("market_sell") {
            apply_ware_f64_table(&mut r.market_sell, v, default_div);
        }
        if let Some(v) = json.get("market_buy_lot5").or_else(|| json.get("five_pieces")) {
            apply_ware_f64_table(&mut r.market_buy, v, 5.0);
        }
        if let Some(v) = json.get("market_sell_lot5") {
            apply_ware_f64_table(&mut r.market_sell, v, 5.0);
        }
        if let Some(v) = json.get("delivery_base") {
            apply_ware_f64_table(&mut r.delivery_base, v, 1.0);
        }
        if let Some(v) = json.get("delivery_skirmish_boosted") {
            apply_ware_bool_table(&mut r.delivery_skirmish_boosted, v);
        }

        // Building costs (`KOSTEN`)
        if let Some(bc_node) = json.get("building_costs").or_else(|| json.get("kosten")) {
            match bc_node {
                Json::Obj(pairs) => {
                    for (k, val) in pairs {
                        if let Ok(bt) = k.parse::<usize>()
                            && bt < NUM_BUILDINGS
                        {
                            apply_building_cost(&mut r.building_costs[bt], val);
                        }
                    }
                }
                Json::Arr(items) => {
                    for (bt, val) in items.iter().enumerate().take(NUM_BUILDINGS) {
                        if !val.is_null() {
                            apply_building_cost(&mut r.building_costs[bt], val);
                        }
                    }
                }
                _ => {}
            }
        }

        // Building HP overrides (numeric ID object or array)
        if let Some(hp_node) = json.get("building_hp") {
            match hp_node {
                Json::Obj(pairs) => {
                    for (k, val) in pairs {
                        if let Ok(bt) = k.parse::<usize>()
                            && bt < NUM_BUILDINGS
                            && let Some(hp) = val.as_f64()
                        {
                            r.building_hp[bt] = hp.max(1.0);
                        }
                    }
                }
                Json::Arr(items) => {
                    for (bt, val) in items.iter().enumerate().take(NUM_BUILDINGS) {
                        if let Some(hp) = val.as_f64() {
                            r.building_hp[bt] = hp.max(1.0);
                        }
                    }
                }
                _ => {}
            }
        }

        // UCP3 Rebalancer / Ascension preset schema ("buildings", "resources", "ranges",
        // "fear_factor", "taxation", "food", "siege", and named entries in "units")
        apply_rebalancer_schema(&mut r, json);

        // Units overrides (supports both numeric unit IDs and English UCP3 unit names)
        if let Some(units_node) = json.get("units") {
            match units_node {
                Json::Obj(pairs) => {
                    for (k, val) in pairs {
                        let ut_opt = k
                            .parse::<usize>()
                            .ok()
                            .or_else(|| unit_name_to_id(k).map(|u| u as usize));
                        if let Some(ut) = ut_opt
                            && ut < NUM_UNITS
                        {
                            apply_unit_override(&mut r, ut, val);
                        }
                    }
                }
                Json::Arr(items) => {
                    for (idx, val) in items.iter().enumerate() {
                        let ut = val
                            .get("id")
                            .and_then(Json::as_usize)
                            .unwrap_or(idx);
                        if ut < NUM_UNITS && !val.is_null() {
                            apply_unit_override(&mut r, ut, val);
                        }
                    }
                }
                _ => {}
            }
        }

        // Sync siege engine unit gold with siege building gold cost if building_costs were overridden
        for (ut, bt) in [
            (UT_S_CATAPULT, BT_CATAPULT),
            (UT_S_TREBUCHET, BT_TREBUCHET),
            (UT_S_MANGONEL, BT_MANGONEL),
            (UT_S_BALLISTA, BT_BALLISTA),
            (UT_S_BATTERINGRAM, BT_BATTERINGRAM),
            (UT_S_TOWER, BT_SIEGETOWER),
            (UT_S_SHIELD, BT_SHIELD),
            (UT_S_FBALLISTA, BT_FIREBALLISTA),
        ] {
            if r.building_costs[bt as usize].gold > 0
                || r.building_costs[bt as usize].wood > 0
                || r.building_costs[bt as usize].stone > 0
                || r.building_costs[bt as usize].iron > 0
            {
                r.units[ut as usize].gold = r.building_costs[bt as usize].gold;
            }
        }

        // Optional 80×80 melee matrix overrides (sparse object or dense array)
        if let Some(mat_node) = json.get("melee_matrix") {
            match mat_node {
                Json::Obj(rows) => {
                    for (atk_k, row_val) in rows {
                        if let Ok(atk) = atk_k.parse::<usize>()
                            && atk < NUM_UNITS
                            && let Some(cols) = row_val.as_obj()
                        {
                            for (def_k, dmg_v) in cols {
                                if let Ok(def) = def_k.parse::<usize>()
                                    && def < NUM_UNITS
                                    && let Some(dmg) = dmg_v.as_u16()
                                {
                                    r.melee_matrix[atk][def] = dmg;
                                }
                            }
                        }
                    }
                }
                Json::Arr(rows) => {
                    for (atk, row_val) in rows.iter().enumerate().take(NUM_UNITS) {
                        if let Some(cols) = row_val.as_arr() {
                            for (def, dmg_v) in cols.iter().enumerate().take(NUM_UNITS) {
                                if let Some(dmg) = dmg_v.as_u16() {
                                    r.melee_matrix[atk][def] = dmg;
                                }
                            }
                        }
                    }
                }
                _ => {}
            }
        }

        r
    }

    #[inline]
    pub fn market_buy_price(&self, ware: u16) -> f64 {
        self.market_buy.get(ware as usize).copied().unwrap_or(0.0)
    }

    #[inline]
    pub fn market_sell_price(&self, ware: u16) -> f64 {
        self.market_sell.get(ware as usize).copied().unwrap_or(0.0)
    }

    /// Cost of one market purchase batch (always 5 units per OpenSHC `ProcessBuyOrSell`).
    #[inline]
    pub fn market_lot_buy_cost(&self, ware: u16) -> f64 {
        self.market_buy_price(ware) * (MARKET_BUY_LOT as f64)
    }

    /// Exact OpenSHC `getSellResourceAmount` (`0x00458940`) batch size for selling a resource.
    #[inline]
    pub const fn market_sell_batch(&self, stock: u32) -> u32 {
        if stock < 5 {
            stock
        } else if stock < 50 {
            5
        } else if stock < 100 {
            10
        } else if stock < 200 {
            20
        } else {
            50
        }
    }

    /// Replacement value of a weapon/armor piece produced for own Barracks use:
    /// strictly `0.85 * market_buy(ware)` (NEVER export sell price!).
    #[inline]
    pub fn equipment_replacement_value(&self, ware: u16) -> f64 {
        0.85 * self.market_buy_price(ware)
    }

    /// Marginal replacement/opportunity cost of consuming one already-stocked weapon/armor piece.
    #[inline]
    pub fn weapon_marginal_cost(&self, ware: u16) -> f64 {
        if ware == 0 {
            return 0.0;
        }
        let sell = self.market_sell_price(ware);
        let rep = self.equipment_replacement_value(ware);
        let raw_input = if let Some(slot) = ware_to_weapon_slot(ware) {
            let in_ware = self.workshop_input_ware[slot];
            let qty = self.workshop_input_qty[slot];
            let deliv = (self.delivery_base.get(ware as usize).copied().unwrap_or(1.0)
                * self.fear_productivity_multiplier(0, self.delivery_skirmish_boosted[ware as usize]))
            .max(1.0);
            if in_ware != 0 {
                qty * self.market_buy_price(in_ware) / deliv
            } else {
                0.0
            }
        } else {
            0.0
        };
        let floor_val = if sell > 0.0 {
            sell.max(raw_input)
        } else {
            (0.5 * self.market_buy_price(ware)).max(raw_input)
        };
        floor_val.min(rep)
    }

    /// Effective full gold cost to field one unit of `unit_id`:
    /// - `use_own_weapons == false`: recruit gold + live market buy prices for required weapons/armor.
    /// - `use_own_weapons == true`: recruit gold + marginal replacement cost of stocked weapons/armor.
    pub fn effective_unit_full_cost(&self, unit_id: u16, use_own_weapons: bool) -> f64 {
        let spec = self.unit_spec(unit_id);
        let mut total = spec.gold as f64;
        for w in [spec.weapon_a, spec.weapon_b] {
            if w != 0 {
                total += if use_own_weapons {
                    self.weapon_marginal_cost(w)
                } else {
                    self.market_buy_price(w)
                };
            }
        }
        total
    }

    #[inline]
    pub fn building_cost(&self, bt: u16) -> BuildingCost {
        self.building_costs
            .get(bt as usize)
            .copied()
            .unwrap_or_default()
    }

    #[inline]
    pub fn building_gold_equivalent(&self, bt: u16) -> f64 {
        self.building_cost(bt).total_gold_equiv(self)
    }

    #[inline]
    pub fn building_hp(&self, bt: u16) -> f64 {
        self.building_hp
            .get(bt as usize)
            .copied()
            .unwrap_or(200.0)
    }

    /// Maps a siege engine `UnitType` to its corresponding `KOSTEN` `BuildingType`.
    #[inline]
    pub const fn siege_building_for_unit(ut: u16) -> Option<u16> {
        match ut {
            UT_S_CATAPULT => Some(BT_CATAPULT),
            UT_S_TREBUCHET => Some(BT_TREBUCHET),
            UT_S_MANGONEL => Some(BT_MANGONEL),
            UT_S_BALLISTA => Some(BT_BALLISTA),
            UT_S_BATTERINGRAM => Some(BT_BATTERINGRAM),
            UT_S_TOWER => Some(BT_SIEGETOWER),
            UT_S_SHIELD => Some(BT_SHIELD),
            UT_S_FBALLISTA => Some(BT_FIREBALLISTA),
            _ => None,
        }
    }

    /// Exact OpenSHC `getRequiredEngineerCountForSiegeBuilding` engineer crew requirement.
    #[inline]
    pub const fn siege_crew_required(ut: u16) -> u32 {
        match ut {
            UT_S_SHIELD => 1,
            UT_S_CATAPULT | UT_S_MANGONEL | UT_S_BALLISTA | UT_S_FBALLISTA => 2,
            UT_S_TREBUCHET => 3,
            UT_S_BATTERINGRAM | UT_S_TOWER => 4,
            _ => 0,
        }
    }

    /// Full resource cost (`KOSTEN`) to construct a siege engine (excluding Engineer recruitment).
    #[inline]
    pub fn siege_engine_cost(&self, ut: u16) -> BuildingCost {
        if let Some(bt) = Self::siege_building_for_unit(ut) {
            self.building_cost(bt)
        } else {
            BuildingCost::new(0, 0, 0, 0, self.unit_spec(ut).gold)
        }
    }

    /// Gold-equivalent construction cost of a siege engine at live market buy prices (excluding crew).
    #[inline]
    pub fn siege_engine_gold_equiv(&self, ut: u16) -> f64 {
        let c = self.siege_engine_cost(ut);
        let eq = c.total_gold_equiv(self);
        if eq > 0.0 {
            eq
        } else {
            self.unit_spec(ut).gold as f64
        }
    }

    /// Structural building damage per stone shot for Catapult/Trebuchet.
    #[inline]
    pub fn siege_rock_damage(&self, ut: u16) -> f64 {
        match ut {
            UT_S_CATAPULT => self.catapult_rock_damage,
            UT_S_TREBUCHET => self.trebuchet_rock_damage,
            UT_S_MANGONEL => self.catapult_rock_damage * 0.75,
            _ => 0.0,
        }
    }

    /// Flat-ground march pace in ticks per tile (`100.0 / speed`, or `INFINITY` if immobile).
    #[inline]
    pub fn unit_pace_ticks_per_tile(&self, ut: u16) -> f64 {
        let spd = self.unit_spec(ut).speed;
        if spd > 0.0 {
            100.0 / spd
        } else {
            f64::INFINITY
        }
    }

    /// Live OpenSHC ranged shot reload cycle in ticks (`0` for non-shooters).
    #[inline]
    pub fn shot_cycle_ticks(&self, ut: u16) -> u16 {
        self.shot_cycle_ticks.get(ut as usize).copied().unwrap_or(0)
    }

    /// Barrels of Ale poured per game month by a single staffed Inn (`UpdateInn` / `updateAleRate`).
    #[inline]
    pub fn ale_barrels_per_inn_month(&self) -> f64 {
        let ticks_per_barrel = (self.flagons_per_barrel * self.ale_ticks_per_flagon).max(1.0);
        MONTH_TICKS / ticks_per_barrel
    }

    /// Exact OpenSHC per-tick fire damage (`AFireSpreadFunction` / `UpdateFireThrower`).
    ///
    /// - Regular unit: `fire_tile_damage` (`75`) on pitch/building fire, `~37` on Fire Thrower flame.
    /// - Lord: `25` / `12`; Fire Thrower: `10` / `5`.
    #[inline]
    pub fn fire_damage_per_tick(&self, ut: u16, is_pitch_or_building_fire: bool) -> f64 {
        let scale = (self.fire_tile_damage / 75.0).max(0.1);
        match ut {
            UT_LORD => (if is_pitch_or_building_fire { 25.0 } else { 12.0 }) * scale,
            UT_A_FIRETHROWER => (if is_pitch_or_building_fire { 10.0 } else { 5.0 }) * scale,
            _ => (if is_pitch_or_building_fire { 75.0 } else { 37.0 }) * scale,
        }
    }

    /// Exact OpenSHC cow plague-cloud periodic damage (`processEntityDamageToUnit.cpp:62-125`).
    ///
    /// - Units standing on walls, towers, gatehouses, or keeps take **0** plague damage!
    /// - Ground units take `400` at tile distance 0, `200` at distance 1, `150` at distance >= 2,
    ///   reduced by standing Apothecaries (`1 -> 80%`, `2 -> 60%`, `>= 3 -> 40%`).
    #[inline]
    pub fn plague_cloud_damage(
        &self,
        tile_dist: u32,
        healer_count: u32,
        on_fortification: bool,
    ) -> f64 {
        if on_fortification {
            return 0.0;
        }
        let base: f64 = match tile_dist {
            0 => 400.0,
            1 => 200.0,
            _ => 150.0,
        };
        let mult: f64 = match healer_count {
            0 => 1.0,
            1 => 0.80,
            2 => 0.60,
            _ => 0.40,
        };
        (base * mult).floor()
    }

    /// Dynamic one-way walk-tile interval covered by a single Ox Tether (`#83`, `UpdateOx.cpp` +
    /// `UpdateQuarry.cpp`): an Ox takes an 80-tick hitch delay + `2 * D * 16` walk ticks per
    /// 8-block quarry batch (~800 ticks), tightened when stone output multiplier is higher.
    #[inline]
    pub fn ox_tile_interval(&self) -> f64 {
        let base_interval = (800.0 - 80.0) / (2.0 * 16.0); // 22.5 tiles
        let stone_ratio = (self.delivery_base[RT_STONE as usize] / 8.0).clamp(0.5, 2.0);
        (base_interval / stone_ratio).clamp(12.0, 32.0)
    }

    #[inline]
    pub fn unit_spec(&self, unit_id: u16) -> UnitSpec {
        self.units
            .get(unit_id as usize)
            .copied()
            .unwrap_or_default()
    }

    #[inline]
    pub fn melee_damage(&self, attacker: u16, defender: u16) -> u16 {
        let a = attacker as usize;
        let d = defender as usize;
        if a < NUM_UNITS && d < NUM_UNITS {
            self.melee_matrix[a][d]
        } else {
            0
        }
    }

    /// OpenSHC `computeDamageFearFactorBonus` (`0x005311F0`), generalized to active mod percentages.
    ///
    /// On Vanilla (`+25%` / `-25%`), equals exact `floor(((fear_level + 20) * damage * 5) / 100)`.
    /// Note: per OpenSHC, fear factor does NOT apply to Lord melee, siege projectiles, or fire.
    #[inline]
    pub fn compute_damage_fear_factor_bonus(&self, base_damage: f64, fear_level: i8) -> f64 {
        let lvl = fear_level.clamp(-5, 5);
        if (self.fear_good_dmg_pct - 25.0).abs() < 1e-9
            && (self.fear_bad_dmg_pct + 25.0).abs() < 1e-9
        {
            return (((lvl as f64 + 20.0) * base_damage * 5.0) / 100.0).floor();
        }
        let mult = if lvl >= 0 {
            1.0 + (lvl as f64 / 5.0) * (self.fear_good_dmg_pct / 100.0)
        } else {
            1.0 + (lvl as f64 / 5.0) * (self.fear_bad_dmg_pct.abs() / 100.0)
        };
        (base_damage * mult).floor().max(0.0)
    }

    /// OpenSHC `recomputeAllFearFactors.cpp:74`: number of Good/Bad structures required per level.
    #[inline]
    pub const fn fear_things_per_level(&self, population: u32) -> u32 {
        1 + (population >> 4)
    }

    /// Effective goods productivity multiplier combining fear factor (`-5..=+5`) and skirmish boost.
    ///
    /// Vanilla `-5` boosted: `1.0 + 0.5 + 0.5 = 2.0x`. Ascension `-5` boosted: `1.0 + 0.8 + 0.5 = 2.3x`.
    /// Unboosted Bread chain (`skirmish_boosted = false`) gets zero skirmish boost (OpenSHC `UpdateMiller.cpp:218`).
    #[inline]
    pub fn fear_productivity_multiplier(&self, fear_level: i8, skirmish_boosted: bool) -> f64 {
        let lvl = fear_level.clamp(-5, 5) as f64;
        let boost = if skirmish_boosted {
            self.skirmish_boost_pct / 100.0
        } else {
            0.0
        };
        if lvl <= 0.0 {
            1.0 + (-lvl / 5.0) * (self.fear_bad_prod_pct / 100.0) + boost
        } else {
            let break_factor = (1.0 - (lvl / 5.0) * (self.fear_good_prod_pct.abs() / 100.0)).max(0.1);
            break_factor * (1.0 + boost)
        }
    }

    /// Exact OpenSHC victim-indexed ranged hit damage with fear bonus and uphill cutoff (`/3`, Ballista `/2`).
    pub fn ranged_damage_per_hit(
        &self,
        attacker: u16,
        defender: u16,
        fear_level: i8,
        uphill: bool,
    ) -> f64 {
        let a = attacker as usize;
        let d = defender as usize;
        if a >= NUM_UNITS || d >= NUM_UNITS {
            return 0.0;
        }
        let proj = self.projectile_kind[a];
        let raw = match proj {
            PROJ_ARROW => self.arrow_dmg_taken[d] as f64,
            PROJ_BOLT => self.bolt_dmg_taken[d] as f64,
            PROJ_STONE => self.stone_dmg_taken[d] as f64,
            PROJ_FIRE => 37.0 * 40.0,
            PROJ_SIEGE_ROCK => {
                if defender == UT_LORD {
                    50.0
                } else {
                    30_000.0
                }
            }
            PROJ_BALLISTA => {
                if defender == UT_LORD {
                    50.0
                } else if defender == UT_S_BATTERINGRAM || defender == UT_S_TOWER {
                    self.ballista_unit_damage * 2.0
                } else if defender == UT_S_SHIELD {
                    (self.ballista_unit_damage * 0.05).max(500.0)
                } else {
                    self.ballista_unit_damage
                }
            }
            _ => 0.0,
        };
        if raw <= 0.0 {
            return 0.0;
        }
        // Fear bonus applies only to arrows, bolts, and stones (not siege/fire)
        let after_fear = match proj {
            PROJ_ARROW | PROJ_BOLT | PROJ_STONE => {
                self.compute_damage_fear_factor_bonus(raw, fear_level)
            }
            _ => raw,
        };
        if uphill {
            match proj {
                PROJ_ARROW | PROJ_BOLT | PROJ_STONE => (after_fear / 3.0).floor(),
                PROJ_BALLISTA => (after_fear / 2.0).floor(),
                _ => after_fear,
            }
        } else {
            after_fear
        }
    }

    /// Ranged DPS (HP per 100 ticks) of `attacker` against `defender`.
    pub fn ranged_dps_vs(
        &self,
        attacker: u16,
        defender: u16,
        fear_level: i8,
        uphill: bool,
    ) -> f64 {
        let a = attacker as usize;
        if a >= NUM_UNITS || self.shot_cycle_ticks[a] == 0 {
            return 0.0;
        }
        let hit = self.ranged_damage_per_hit(attacker, defender, fear_level, uphill);
        hit * 100.0 / (self.shot_cycle_ticks[a] as f64)
    }

    /// Exact OpenSHC monthly food consumption (`processFoodConsumption` @ `0x00458AD0`).
    ///
    /// Pass `use_ai_discount = false` for human / SamurAI-held seats (`100%`), `true` for engine AI (`60%`).
    pub fn food_eaten_per_month(
        &self,
        population: u32,
        ration_level: u8,
        use_ai_discount: bool,
    ) -> f64 {
        let mult = match ration_level {
            0 => 0.0,
            1 => 0.5,
            2 => 1.0,
            3 => 1.5,
            _ => 2.0,
        };
        let disc = if use_ai_discount {
            self.ai_food_discount
        } else {
            1.0
        };
        (population as f64) * FOOD_PER_PERSON_PER_TICK * disc * mult * MONTH_TICKS / FOOD_UNIT_CLOCK
    }

    /// Ticks for one complete workshop production cycle (walking to stockpile, crafting, carrying to armoury).
    pub fn workshop_round_ticks(
        &self,
        weapon_slot: usize,
        walk_to_stock: f64,
        walk_to_armory: f64,
    ) -> f64 {
        if weapon_slot >= NUM_WEAPON_SLOTS {
            return f64::INFINITY;
        }
        const TICKS_PER_TILE: f64 = 25.0;
        const LOAD_TICKS: f64 = 50.0;
        const DROP_TICKS: f64 = 100.0;
        let fetches = self.workshop_input_qty[weapon_slot];
        let stock_walk = walk_to_stock.max(1.0);
        let arm_walk = walk_to_armory.max(1.0);
        let fetch_ticks = fetches * (2.0 * stock_walk * TICKS_PER_TILE + LOAD_TICKS);
        let work_ticks = self.workshop_work_ticks[weapon_slot];
        work_ticks + fetch_ticks + 2.0 * arm_walk * TICKS_PER_TILE + DROP_TICKS
    }

    /// Net gold value generated per game month by one workshop producing `weapon_slot`.
    ///
    /// - When `for_own_barracks == true`, output pieces are valued at `equipment_replacement_value(ware)`
    ///   (`0.85 * market_buy`), NOT half-price market export value.
    /// - When `use_local_input == true`, raw inputs are valued at local opportunity cost (`market_sell`);
    ///   when importing raw inputs (`false`), inputs are valued at full `market_buy`.
    pub fn workshop_monthly_net_value(
        &self,
        weapon_slot: usize,
        for_own_barracks: bool,
        use_local_input: bool,
        walk_to_stock: f64,
        walk_to_armory: f64,
        fear_level: i8,
    ) -> f64 {
        if weapon_slot >= NUM_WEAPON_SLOTS {
            return 0.0;
        }
        let ware = weapon_slot_to_ware(weapon_slot);
        let unit_val = if for_own_barracks {
            self.equipment_replacement_value(ware)
        } else {
            self.market_sell_price(ware)
        };
        let base_deliv = self.delivery_base[ware as usize];
        let pieces_per_round = base_deliv
            * self.fear_productivity_multiplier(fear_level, self.delivery_skirmish_boosted[ware as usize]);

        let in_ware = self.workshop_input_ware[weapon_slot];
        let in_qty = self.workshop_input_qty[weapon_slot];
        let input_cost = if in_ware != 0 {
            let unit_in = if use_local_input {
                self.market_sell_price(in_ware).max(0.25 * self.market_buy_price(in_ware))
            } else {
                self.market_buy_price(in_ware)
            };
            in_qty * unit_in
        } else {
            0.0
        };

        let round_net = pieces_per_round * unit_val - input_cost;
        let round_ticks = self.workshop_round_ticks(weapon_slot, walk_to_stock, walk_to_armory);
        if round_ticks <= 0.0 || !round_ticks.is_finite() {
            return 0.0;
        }
        (MONTH_TICKS / round_ticks) * round_net
    }
}

fn apply_ware_f64_table(dst: &mut [f64; NUM_WARES], node: &Json, divisor: f64) {
    match node {
        Json::Obj(pairs) => {
            for (k, v) in pairs {
                if let Ok(rt) = k.parse::<usize>()
                    && rt < NUM_WARES
                    && let Some(n) = v.as_f64()
                {
                    dst[rt] = (n / divisor).max(0.0);
                }
            }
        }
        Json::Arr(items) => {
            for (rt, v) in items.iter().enumerate().take(NUM_WARES) {
                if let Some(n) = v.as_f64() {
                    dst[rt] = (n / divisor).max(0.0);
                }
            }
        }
        _ => {}
    }
}

fn apply_ware_bool_table(dst: &mut [bool; NUM_WARES], node: &Json) {
    match node {
        Json::Obj(pairs) => {
            for (k, v) in pairs {
                if let Ok(rt) = k.parse::<usize>()
                    && rt < NUM_WARES
                    && let Some(b) = v.as_bool()
                {
                    dst[rt] = b;
                }
            }
        }
        Json::Arr(items) => {
            for (rt, v) in items.iter().enumerate().take(NUM_WARES) {
                if let Some(b) = v.as_bool() {
                    dst[rt] = b;
                }
            }
        }
        _ => {}
    }
}

fn apply_building_cost(dst: &mut BuildingCost, node: &Json) {
    match node {
        Json::Obj(_) => {
            if let Some(v) = node.get("wood").and_then(Json::as_u32) {
                dst.wood = v;
            }
            if let Some(v) = node.get("stone").and_then(Json::as_u32) {
                dst.stone = v;
            }
            if let Some(v) = node.get("iron").and_then(Json::as_u32) {
                dst.iron = v;
            }
            if let Some(v) = node.get("pitch").and_then(Json::as_u32) {
                dst.pitch = v;
            }
            if let Some(v) = node.get("gold").and_then(Json::as_u32) {
                dst.gold = v;
            }
        }
        // Standard OpenSHC/shc-lexicon order: [wood, stone, iron, pitch, gold]
        Json::Arr(arr) if arr.len() >= 5 => {
            if let Some(v) = arr[0].as_u32() {
                dst.wood = v;
            }
            if let Some(v) = arr[1].as_u32() {
                dst.stone = v;
            }
            if let Some(v) = arr[2].as_u32() {
                dst.iron = v;
            }
            if let Some(v) = arr[3].as_u32() {
                dst.pitch = v;
            }
            if let Some(v) = arr[4].as_u32() {
                dst.gold = v;
            }
        }
        _ => {}
    }
}

fn apply_unit_override(r: &mut LiveRuleset, ut: usize, node: &Json) {
    let spec = &mut r.units[ut];
    spec.id = ut as u16;
    if let Some(v) = node
        .get("gold")
        .or_else(|| node.get("goldCost"))
        .and_then(Json::as_u32)
    {
        spec.gold = v;
    }
    if let Some(v) = node
        .get("hp")
        .or_else(|| node.get("health"))
        .and_then(Json::as_f64)
    {
        spec.hp = v.max(1.0);
    }
    if let Some(v) = node.get("weapon_a").and_then(Json::as_u16) {
        spec.weapon_a = v;
    }
    if let Some(v) = node.get("weapon_b").and_then(Json::as_u16) {
        spec.weapon_b = v;
    }
    if let Some(v) = node.get("needs_horse").and_then(Json::as_bool) {
        spec.needs_horse = v;
    }
    if let Some(v) = node.get("is_euro").and_then(Json::as_bool) {
        spec.is_euro = v;
    }
    if let Some(v) = node.get("is_ranged").and_then(Json::as_bool) {
        spec.is_ranged = v;
    }
    if let Some(v) = node.get("can_climb_towers").and_then(Json::as_bool) {
        spec.can_climb_towers = v;
    }
    if let Some(v) = node.get("range").and_then(Json::as_f64) {
        spec.range = v.max(0.0);
    }
    if let Some(v) = node.get("ranged_dps").and_then(Json::as_f64) {
        spec.ranged_dps = v.max(0.0);
    }
    if let Some(v) = node.get("melee_dps").and_then(Json::as_f64) {
        spec.melee_dps = v.max(0.0);
    }
    if let Some(v) = node.get("speed").and_then(Json::as_f64) {
        spec.speed = v.max(0.0);
    } else if let Some(lvl) = node.get("speedLevel").and_then(Json::as_f64) {
        // OpenSHC updateUnits.cpp: flat-ground pace scales with ~8 * (speedLevel + 1) ticks/tile
        let pace = 8.0 * (lvl.max(0.0) + 1.0);
        spec.speed = 100.0 / pace;
    }
    if let Some(v) = node
        .get("arrow_dmg_taken")
        .or_else(|| node.get("arrowDamage"))
        .and_then(Json::as_u32)
    {
        r.arrow_dmg_taken[ut] = v;
    }
    if let Some(v) = node
        .get("bolt_dmg_taken")
        .or_else(|| node.get("xbowDamage"))
        .and_then(Json::as_u32)
    {
        r.bolt_dmg_taken[ut] = v;
    }
    if let Some(v) = node
        .get("stone_dmg_taken")
        .or_else(|| node.get("stoneDamage"))
        .and_then(Json::as_u32)
    {
        r.stone_dmg_taken[ut] = v;
    }
    if let Some(v) = node.get("shot_cycle_ticks").and_then(Json::as_u16) {
        r.shot_cycle_ticks[ut] = v;
    }
    if let Some(v) = node
        .get("buildingDamage")
        .or_else(|| node.get("building_damage"))
        .and_then(Json::as_f64)
    {
        r.units[ut].building_damage = v.max(0.0);
    }
    if let Some(v) = node
        .get("wallDamage")
        .or_else(|| node.get("wall_damage"))
        .and_then(Json::as_f64)
    {
        r.units[ut].wall_damage = v.max(0.0);
    }
    if let Some(base_melee) = node.get("baseMeleeDamage").and_then(Json::as_u16) {
        r.units[ut].melee_dps = base_melee as f64;
        for cell in r.melee_matrix[ut].iter_mut() {
            *cell = base_melee;
        }
    }
    if let Some(vs_obj) = node.get("meleeDamageVs").and_then(Json::as_obj) {
        for (def_name, dmg_v) in vs_obj {
            if let Some(dmg) = dmg_v.as_u16() {
                let def_opt = def_name
                    .parse::<usize>()
                    .ok()
                    .or_else(|| unit_name_to_id(def_name).map(|u| u as usize));
                if let Some(def) = def_opt
                    && def < NUM_UNITS
                {
                    r.melee_matrix[ut][def] = dmg;
                }
            }
        }
    }
}

fn building_name_to_id(name: &str) -> Option<u16> {
    match name {
        "Hovel" => Some(BT_HOVEL),
        "Woodcutter hut" => Some(BT_WOODCUTTERSHUT),
        "Ox tether" => Some(BT_OXTETHER),
        "Iron mine" => Some(BT_IRONMINE),
        "Pitch rig" => Some(BT_PITCHRIG),
        "Hunters hut" => Some(BT_HUNTERSHUT),
        "Mercenary post" => Some(BT_MERCENARYPOST),
        "Barracks" => Some(BT_BARRACKS),
        "Stockpile" => Some(BT_STOCKPILE),
        "Armory" => Some(BT_ARMORY),
        "Fletcher" => Some(BT_FLETCHER),
        "Blacksmith" => Some(BT_BLACKSMITH),
        "Poleturner" => Some(BT_POLETURNER),
        "Armourer" => Some(BT_ARMOURER),
        "Tanner" => Some(BT_TANNER),
        "Bakery" => Some(BT_BAKERY),
        "Brewery" => Some(BT_BREWERY),
        "Granary" => Some(BT_GRANARY),
        "Quarry" => Some(BT_QUARRY),
        "Inn" => Some(BT_INN),
        "Apothecary" => Some(BT_APOTHECARY),
        "Engineers guild" => Some(BT_ENGINEERSGUILD),
        "Tunnelers guild" => Some(BT_TUNNELERSGUILD),
        "Marketplace" => Some(BT_MARKETPLACE),
        "Well" => Some(BT_WELL),
        "Oil smelter" => Some(BT_OILSMELTER),
        "Wheat farm" => Some(BT_WHEATFARM),
        "Hop farm" => Some(BT_HOPFARM),
        "Apple farm" => Some(BT_APPLEFARM),
        "Dairy farm" => Some(BT_DAIRYFARM),
        "Mill" => Some(BT_MILL),
        "Stables" => Some(BT_STABLES),
        "Chapel" => Some(BT_CHAPEL),
        "Church" => Some(BT_CHURCH),
        "Cathedral" => Some(BT_CATHEDRAL),
        "Large gatehouse" => Some(BT_GATEHOUSELARGE),
        "Small gatehouse" => Some(BT_GATEHOUSESMALL),
        "Drawbridge" => Some(BT_DRAWBRIDGE),
        "Fire ballista" => Some(BT_FIREBALLISTA),
        "Gallows" => Some(BT_GALLOWS),
        "Stocks" => Some(BT_STOCKS),
        "Maypole" => Some(BT_MAYPOLE),
        "Garden" => Some(BT_GARDEN),
        "Killing pit" => Some(BT_KILLINGPIT),
        "Pitch ditch" => Some(BT_PITCHDITCH),
        "Water pot" => Some(BT_WATERPOT),
        "Tower one" => Some(BT_TOWER1),
        "Tower two" => Some(BT_TOWER2),
        "Tower three" => Some(BT_TOWER3),
        "Tower four" => Some(BT_TOWER4),
        "Tower five" => Some(BT_TOWER5),
        "Catapult" => Some(BT_CATAPULT),
        "Trebuchet" => Some(BT_TREBUCHET),
        "Battering ram" => Some(BT_BATTERINGRAM),
        "Siege tower" => Some(BT_SIEGETOWER),
        "Portable shield" => Some(BT_SHIELD),
        "Mangonel" => Some(BT_MANGONEL),
        "Tower Ballista" | "Tower ballista" => Some(BT_BALLISTA),
        "Cesspit" => Some(BT_CESSPIT),
        "Burning stake" => Some(BT_BURNINGSTAKE),
        "Gibbet" => Some(BT_GIBBET),
        "Dungeon" => Some(BT_DUNGEON),
        "Stretching rack" => Some(BT_STRETCHINGRACK),
        "Chopping block" => Some(BT_CHOPPINGBLOCK),
        "Dunking stool" => Some(BT_DUNKINGSTOOL),
        "Dog cage" => Some(BT_DOGCAGE),
        "Statue" => Some(BT_STATUE),
        "Shrine" => Some(BT_SHRINE),
        "Dancing bear" => Some(BT_DANCINGBEAR),
        _ => None,
    }
}

fn resource_name_to_id(name: &str) -> Option<u16> {
    match name {
        "Wood" => Some(RT_WOOD),
        "Hop" | "Hops" => Some(RT_HOPS),
        "Stone" => Some(RT_STONE),
        "Iron" => Some(RT_IRON),
        "Pitch" => Some(RT_PITCH),
        "Wheat" => Some(RT_WHEAT),
        "Bread" => Some(RT_BREAD),
        "Cheese" => Some(RT_CHEESE),
        "Meat" => Some(RT_MEAT),
        "Fruit" | "Apple" | "Apples" => Some(RT_APPLE),
        "Beer" | "Ale" => Some(RT_ALE),
        "Flour" => Some(RT_FLOUR),
        "Bow" => Some(RT_BOW),
        "Xbow" | "Crossbow" => Some(RT_CROSSBOW),
        "Spear" => Some(RT_SPEAR),
        "Pike" => Some(RT_PIKE),
        "Mace" => Some(RT_MACE),
        "Sword" => Some(RT_SWORD),
        "Leather" => Some(RT_LEATHERARMOR),
        "Armor" | "IronArmor" => Some(RT_IRONARMOR),
        _ => None,
    }
}

fn unit_name_to_id(name: &str) -> Option<u16> {
    match name {
        "Tunneler" => Some(UT_TUNNELER),
        "European archer" => Some(UT_E_ARCHER),
        "European crossbowman" => Some(UT_E_XBOW),
        "European spearman" => Some(UT_E_SPEAR),
        "European pikeman" => Some(UT_E_PIKE),
        "European maceman" => Some(UT_E_MACE),
        "European swordsman" => Some(UT_E_SWORD),
        "European knight" => Some(UT_E_KNIGHT),
        "Ladderman" => Some(UT_E_LADDER),
        "Engineer" => Some(UT_E_ENGINEER),
        "Monk" => Some(UT_E_MONK),
        "Catapult" => Some(UT_S_CATAPULT),
        "Trebuchet" => Some(UT_S_TREBUCHET),
        "Mangonel" => Some(UT_S_MANGONEL),
        "Lord" => Some(UT_LORD),
        "Siege tower" => Some(UT_S_TOWER),
        "Battering ram" => Some(UT_S_BATTERINGRAM),
        "Portable shield" => Some(UT_S_SHIELD),
        "Tower ballista" | "Tower Ballista" => Some(UT_S_BALLISTA),
        "Arabian archer" => Some(UT_A_ARCHER),
        "Arabian slave" => Some(UT_A_SLAVE),
        "Arabian slinger" => Some(UT_A_SLINGER),
        "Arabian assassin" => Some(UT_A_ASSASSIN),
        "Arabian horse archer" => Some(UT_A_HARCHER),
        "Arabian swordsman" => Some(UT_A_SWORDSMAN),
        "Arabian firethrower" => Some(UT_A_FIRETHROWER),
        "Fire ballista" => Some(UT_S_FBALLISTA),
        _ => None,
    }
}

/// Applies UCP3 Rebalancer / Ascension preset sections (`buildings`, `resources`, `ranges`,
/// `fear_factor`, `taxation`, `food`, `siege`) when present in `json`.
fn apply_rebalancer_schema(r: &mut LiveRuleset, json: &Json) {
    if let Some(bldgs) = json.get("buildings").and_then(Json::as_obj) {
        for (name, val) in bldgs {
            let bt_opt = name
                .parse::<usize>()
                .ok()
                .or_else(|| building_name_to_id(name).map(|b| b as usize));
            if let Some(bt) = bt_opt
                && bt < NUM_BUILDINGS
            {
                if let Some(cost_v) = val.get("cost") {
                    apply_building_cost(&mut r.building_costs[bt], cost_v);
                }
                if let Some(hp) = val.get("health").and_then(Json::as_f64) {
                    r.building_hp[bt] = hp.max(1.0);
                }
            }
        }
    }

    if let Some(res_obj) = json.get("resources").and_then(Json::as_obj) {
        for (name, val) in res_obj {
            let rt_opt = name
                .parse::<usize>()
                .ok()
                .or_else(|| resource_name_to_id(name).map(|id| id as usize));
            if let Some(rt) = rt_opt
                && rt < NUM_WARES
            {
                if let Some(buy5) = val.get("buy").and_then(Json::as_f64) {
                    r.market_buy[rt] = (buy5 / 5.0).max(0.0);
                }
                if let Some(sell5) = val.get("sell").and_then(Json::as_f64) {
                    r.market_sell[rt] = (sell5 / 5.0).max(0.0);
                }
                if let Some(deliv) = val.get("baseDelivery").and_then(Json::as_f64) {
                    r.delivery_base[rt] = deliv.max(0.1);
                }
                if let Some(sb) = val.get("skirmishBonus").and_then(Json::as_bool) {
                    r.delivery_skirmish_boosted[rt] = sb;
                }
            }
        }
    }

    if let Some(ranges) = json.get("ranges").and_then(Json::as_obj) {
        for (k, v) in ranges {
            if let Some(rng) = v.as_f64() {
                let ut_opt = match k.as_str() {
                    "archer_range" => Some(UT_E_ARCHER),
                    "xbow_range" => Some(UT_E_XBOW),
                    "arabbow_range" => Some(UT_A_ARCHER),
                    "horse_archer_range" => Some(UT_A_HARCHER),
                    "slinger_range" => Some(UT_A_SLINGER),
                    "firethrower_range" => Some(UT_A_FIRETHROWER),
                    "catapult_range" => Some(UT_S_CATAPULT),
                    "treb_range" => Some(UT_S_TREBUCHET),
                    "fbal_range" => Some(UT_S_FBALLISTA),
                    "towerbal_range" => Some(UT_S_BALLISTA),
                    "mangonel_range" => Some(UT_S_MANGONEL),
                    _ => None,
                };
                if let Some(ut) = ut_opt {
                    r.units[ut as usize].range = rng.max(0.0);
                }
            }
        }
    }

    if let Some(ff) = json.get("fear_factor") {
        if let Some(pop_arr) = ff.get("popularity_table").and_then(Json::as_arr) {
            for (i, item) in pop_arr.iter().take(11).enumerate() {
                if let Some(v) = item.as_i64() {
                    r.fear_pop_weekly[i] = v as i32;
                }
            }
        }
        if let Some(prod_arr) = ff.get("productivity").and_then(Json::as_arr)
            && prod_arr.len() >= 11
        {
            if let Some(bad5) = prod_arr[0].as_f64() {
                r.fear_bad_prod_pct = (bad5 - 100.0).clamp(0.0, 400.0);
            }
            if let Some(good5) = prod_arr[10].as_f64() {
                r.fear_good_prod_pct = (good5 - 100.0).clamp(-95.0, 0.0);
            }
        }
        if let Some(cb_arr) = ff.get("combat_bonus").and_then(Json::as_arr)
            && cb_arr.len() >= 11
        {
            if let Some(bad5) = cb_arr[0].as_f64() {
                r.fear_bad_dmg_pct = (bad5 - 100.0).clamp(-95.0, 0.0);
            }
            if let Some(good5) = cb_arr[10].as_f64() {
                r.fear_good_dmg_pct = (good5 - 100.0).clamp(0.0, 200.0);
            }
        }
    }

    if let Some(tax) = json.get("taxation") {
        if let Some(pop_arr) = tax.get("popularity").and_then(Json::as_arr) {
            for (i, item) in pop_arr.iter().take(12).enumerate() {
                if let Some(v) = item.as_i64() {
                    r.tax_pop_weekly[i] = v as i32;
                }
            }
        }
        if let Some(gold_arr) = tax.get("gold").and_then(Json::as_arr) {
            let mut parsed = [0.0f64; 12];
            let mut neutral_idx: Option<usize> = None;
            for (i, item) in gold_arr.iter().take(12).enumerate() {
                let g = item
                    .as_f64()
                    .or_else(|| item.as_str().and_then(|s| s.parse::<f64>().ok()))
                    .unwrap_or(0.0);
                parsed[i] = g;
                if g.abs() < 1e-9 && neutral_idx.is_none() {
                    neutral_idx = Some(i);
                }
            }
            if let Some(ni) = neutral_idx {
                r.tax_neutral_level = ni as u8;
                for (i, val) in parsed.iter().enumerate() {
                    r.tax_gold_per_pop_month[i] = if i < ni { -val.abs() } else { *val };
                }
            }
        }
    }

    if let Some(food) = json.get("food")
        && let Some(rb) = food.get("ration_bonuses").and_then(Json::as_arr)
        && rb.len() >= 4
    {
        if let Some(v) = rb[0].as_i64() {
            r.ration_pop_weekly[0] = v as i32;
        }
        if let Some(v) = rb[1].as_i64() {
            r.ration_pop_weekly[1] = v as i32;
        }
        r.ration_pop_weekly[2] = 0;
        if let Some(v) = rb[2].as_i64() {
            r.ration_pop_weekly[3] = v as i32;
        }
        if let Some(v) = rb[3].as_i64() {
            r.ration_pop_weekly[4] = v as i32;
        }
    }

    if let Some(beer) = json.get("beer") {
        if let Some(v) = beer.get("flagons_per_beer").and_then(Json::as_f64) {
            r.flagons_per_barrel = v.max(10.0);
        }
        if let Some(v) = beer.get("ale_rate").and_then(Json::as_f64) {
            r.ale_ticks_per_flagon = v.max(1.0);
        }
    }

    if let Some(castle) = json.get("castle")
        && let Some(v) = castle.get("fire_damage").and_then(Json::as_f64)
    {
        r.fire_tile_damage = v.max(1.0);
    }

    if let Some(siege) = json.get("siege") {
        if siege
            .get("enable_half_siege_ammo")
            .and_then(Json::as_bool)
            == Some(true)
        {
            r.siege_ammo_refill_shots = 10;
        }
        if let Some(v) = siege.get("catapultRockDamage").and_then(Json::as_f64) {
            r.catapult_rock_damage = v.max(1.0);
        }
        if let Some(v) = siege.get("trebuchetRockDamage").and_then(Json::as_f64) {
            r.trebuchet_rock_damage = v.max(1.0);
        }
        if let Some(v) = siege
            .get("defaultBallistaBoltUnitDamage")
            .and_then(Json::as_f64)
        {
            r.ballista_unit_damage = v.max(1.0);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::json_lite::parse;

    #[test]
    fn test_vanilla_openshc_formulas_exact() {
        let r = LiveRuleset::vanilla_default();

        // Fear factor combat damage: exact floor(((lvl + 20) * dmg * 5) / 100)
        assert_eq!(r.compute_damage_fear_factor_bonus(1500.0, 5), 1875.0);
        assert_eq!(r.compute_damage_fear_factor_bonus(1500.0, 0), 1500.0);
        assert_eq!(r.compute_damage_fear_factor_bonus(1500.0, -5), 1125.0);

        // Fear factor divisor: 1 + (P >> 4)
        assert_eq!(r.fear_things_per_level(15), 1);
        assert_eq!(r.fear_things_per_level(16), 2);
        assert_eq!(r.fear_things_per_level(60), 4);

        // Market sell tiers (getSellResourceAmount)
        assert_eq!(r.market_sell_batch(3), 3);
        assert_eq!(r.market_sell_batch(5), 5);
        assert_eq!(r.market_sell_batch(49), 5);
        assert_eq!(r.market_sell_batch(50), 10);
        assert_eq!(r.market_sell_batch(100), 20);
        assert_eq!(r.market_sell_batch(200), 50);

        // Equipment replacement value = 0.85 * buy_price (never sell price!)
        assert!((r.equipment_replacement_value(RT_CROSSBOW) - 0.85 * 58.0).abs() < 1e-9);
        assert!(r.equipment_replacement_value(RT_CROSSBOW) > r.market_sell_price(RT_CROSSBOW));

        // Crossbowman full cost: 20 + 58 + 25 = 103g bought vs 20 + 30 + 12 = 62g stocked
        assert!((r.effective_unit_full_cost(UT_E_XBOW, false) - 103.0).abs() < 1e-9);
        assert!((r.effective_unit_full_cost(UT_E_XBOW, true) - 62.0).abs() < 1e-9);

        // Bread chain has NO skirmish boost (UpdateMiller.cpp:218)
        assert!(!r.delivery_skirmish_boosted[RT_WHEAT as usize]);
        assert!(!r.delivery_skirmish_boosted[RT_FLOUR as usize]);
        assert!(!r.delivery_skirmish_boosted[RT_BREAD as usize]);
        assert!((r.fear_productivity_multiplier(-5, false) - 1.5).abs() < 1e-9);
        assert!((r.fear_productivity_multiplier(-5, true) - 2.0).abs() < 1e-9);

        // Uphill cutoff (/3 for arrows/bolts) and siege vs Lord (50 dmg)
        assert_eq!(r.ranged_damage_per_hit(UT_E_ARCHER, UT_A_ASSASSIN, 0, false), 1500.0);
        assert_eq!(r.ranged_damage_per_hit(UT_E_ARCHER, UT_A_ASSASSIN, 0, true), 500.0);
        assert_eq!(r.ranged_damage_per_hit(UT_S_BALLISTA, UT_LORD, 5, false), 50.0);

        // AI food discount 60% vs Human 100% (60 pop = 9.6 food/mo human, 5.76 AI)
        assert!((r.food_eaten_per_month(60, 2, false) - 9.6).abs() < 1e-9);
        assert!((r.food_eaten_per_month(60, 2, true) - 5.76).abs() < 1e-9);
    }

    #[test]
    fn test_ascension_json_override_changes_economics_and_combat() {
        let ascension_json = parse(
            r#"{
                "fear_good_dmg_pct": 40,
                "fear_bad_dmg_pct": -20,
                "fear_bad_prod_pct": 80,
                "fear_good_prod_pct": -40,
                "tax_neutral_level": 2,
                "siege_ammo_refill_shots": 10,
                "market_buy_lot5": {
                    "2": 15, "6": 270, "17": 180, "18": 270, "22": 350, "23": 160, "24": 400
                },
                "market_sell_lot5": {
                    "2": 5, "6": 135, "17": 90, "18": 150, "22": 155, "23": 60, "24": 180
                },
                "building_costs": {
                    "9": [0, 10, 0, 0, 0],
                    "13": [20, 8, 0, 0, 0],
                    "15": [20, 12, 6, 0, 0],
                    "77": [0, 25, 0, 0, 0]
                },
                "units": {
                    "23": {"gold": 30, "hp": 17500, "range": 40},
                    "27": {"gold": 80, "hp": 40000},
                    "70": {"gold": 60, "hp": 15000, "range": 40}
                }
            }"#,
        )
        .unwrap();

        let vanilla = LiveRuleset::vanilla_default();
        let asc = LiveRuleset::from_json(&ascension_json);

        // Ascension fear damage bonus: +40% at +5, -20% at -5
        assert_eq!(asc.compute_damage_fear_factor_bonus(1000.0, 5), 1400.0);
        assert_eq!(asc.compute_damage_fear_factor_bonus(1000.0, -5), 800.0);
        assert!((asc.fear_productivity_multiplier(-5, true) - 2.3).abs() < 1e-9);

        // Crossbowman bought cost rises in Ascension: 30 + 54 + 32 = 116g (vs 103g Vanilla)
        assert!((asc.effective_unit_full_cost(UT_E_XBOW, false) - 116.0).abs() < 1e-9);
        assert!(asc.effective_unit_full_cost(UT_E_XBOW, false) > vanilla.effective_unit_full_cost(UT_E_XBOW, false));

        // Metal armor replacement value jumps in Ascension (68g vs 49.3g Vanilla)
        assert!(
            asc.equipment_replacement_value(RT_IRONARMOR)
                > vanilla.equipment_replacement_value(RT_IRONARMOR)
        );
        assert_eq!(asc.building_cost(BT_TOWER4).stone, 25);
        assert_eq!(vanilla.building_cost(BT_TOWER4).stone, 35);
    }

    #[test]
    fn test_loads_real_ascension_1_2_0_preset_file_verbatim() {
        let raw = include_str!("../../../ai/corpus/presets/ascension_1_2_0.json");
        let parsed = parse(raw).expect("ascension_1_2_0.json must parse");
        let asc = LiveRuleset::from_json(&parsed);
        let van = LiveRuleset::vanilla_default();

        // Fear factor +40% / -20% combat and 180% bad-things productivity
        assert_eq!(asc.fear_good_dmg_pct, 40.0);
        assert_eq!(asc.fear_bad_dmg_pct, -20.0);
        assert_eq!(asc.fear_bad_prod_pct, 80.0);
        assert_eq!(asc.compute_damage_fear_factor_bonus(1000.0, 5), 1400.0);
        assert_eq!(asc.compute_damage_fear_factor_bonus(1000.0, -5), 800.0);

        // Ranges: Trebuchet 68 vs 85, Catapult 57 vs 75, Xbow 40 vs 54
        assert_eq!(van.unit_spec(UT_S_TREBUCHET).range, 85.0);
        assert_eq!(asc.unit_spec(UT_S_TREBUCHET).range, 68.0);
        assert_eq!(van.unit_spec(UT_S_CATAPULT).range, 75.0);
        assert_eq!(asc.unit_spec(UT_S_CATAPULT).range, 57.0);
        assert_eq!(asc.unit_spec(UT_E_XBOW).range, 40.0);

        // Tower costs & HP
        assert_eq!(asc.building_cost(BT_TOWER3).stone, 12);
        assert_eq!(asc.building_hp(BT_TOWER3), 2000.0);
        assert_eq!(asc.building_cost(BT_TOWER4).stone, 25);
        assert_eq!(asc.building_hp(BT_TOWER4), 2000.0);
        assert_eq!(asc.building_cost(BT_TOWER5).stone, 40);
        assert_eq!(asc.building_hp(BT_TOWER5), 3600.0);

        // Siege costs & half ammo
        assert_eq!(asc.siege_ammo_refill_shots, 10);
        assert_eq!(asc.siege_engine_cost(UT_S_TREBUCHET).gold, 250);
        assert_eq!(asc.siege_engine_cost(UT_S_TREBUCHET).stone, 15);
        assert_eq!(asc.siege_engine_cost(UT_S_BALLISTA).gold, 80);

        // Market prices & taxation
        assert!((asc.market_buy_price(RT_IRON) - 54.0).abs() < 1e-9);
        assert!((asc.market_buy_price(RT_LEATHERARMOR) - 32.0).abs() < 1e-9);
        assert!((asc.market_buy_price(RT_SWORD) - 70.0).abs() < 1e-9);
        assert_eq!(asc.tax_neutral_level, 2);
        assert_eq!(asc.unit_spec(UT_E_SWORD).gold, 80);
        assert_eq!(asc.unit_spec(UT_E_KNIGHT).gold, 160);
        assert_eq!(asc.melee_damage(UT_E_SWORD, UT_E_ARCHER), 250);

        // OpenSHC Ale, Fire, Plague, and buildingDamage adaptation across Vanilla vs Ascension
        assert_eq!(van.flagons_per_barrel, 160.0);
        assert_eq!(asc.flagons_per_barrel, 120.0);
        assert!(asc.ale_barrels_per_inn_month() > van.ale_barrels_per_inn_month());
        assert_eq!(van.unit_spec(UT_E_MACE).building_damage, 35.0);
        assert_eq!(asc.unit_spec(UT_E_MACE).building_damage, 80.0);
        assert_eq!(van.plague_cloud_damage(0, 0, false), 400.0);
        assert_eq!(van.plague_cloud_damage(1, 0, false), 200.0);
        assert_eq!(van.plague_cloud_damage(2, 0, false), 150.0);
        assert_eq!(van.plague_cloud_damage(0, 3, false), 160.0);
        assert_eq!(van.plague_cloud_damage(0, 0, true), 0.0);
        assert_eq!(van.fire_damage_per_tick(UT_E_SWORD, true), 75.0);
        assert_eq!(van.fire_damage_per_tick(UT_LORD, true), 25.0);
    }
}
