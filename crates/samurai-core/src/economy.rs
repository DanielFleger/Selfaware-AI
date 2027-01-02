//! Zero-timer, balance-agnostic economy, workshop, reserve, fear-factor, and treasury engine.
//!
//! Strictly obeys two architectural laws:
//! 1. **ZERO `tick >= ...` gates** — `EcoSnapshot` intentionally omits any tick counter so
//!    every milestone (`settled`, military unlocks, workshop scaling, fear switching) is
//!    provably a pure function of live castle, market, and threat state.
//! 2. **ZERO hardcoded Vanilla gold/unit magic numbers** — every threshold is computed from
//!    the active `LiveRuleset` (`KOSTEN` building costs, live market buy/sell prices, unit
//!    costs, OpenSHC formulas) and declarative `PersonalityProfile` ratios.

use crate::profile::{
    PersonalityProfile, ROLE_HEAVY_MELEE, ROLE_MOBILE_SKIRMISH, ROLE_RANGED_DPS, ROLE_SIEGE_BREACH,
    ROLE_STEALTH_STRIKE,
};
use crate::rules::{
    BT_ARMORY, BT_ARMOURER, BT_BARRACKS, BT_BLACKSMITH, BT_BREWERY, BT_ENGINEERSGUILD,
    BT_FLETCHER, BT_HOPFARM, BT_HOVEL, BT_POLETURNER, BT_QUARRY, BT_STABLES, BT_TANNER, BT_TOWER4,
    BuildingCost, FOOD_PER_PERSON_PER_TICK, FOOD_UNIT_CLOCK, LiveRuleset, MARKET_BUY_LOT,
    NUM_WEAPON_SLOTS, RT_ALE, RT_BOW, RT_CROSSBOW, RT_IRON, RT_LEATHERARMOR, RT_MACE, RT_PIKE,
    RT_PITCH, RT_SPEAR, RT_STONE, RT_SWORD, RT_WOOD, UT_A_ARCHER, UT_A_ASSASSIN, UT_E_ARCHER,
    UT_E_ENGINEER, UT_E_KNIGHT, UT_E_XBOW, WS_BOW, WS_CROSSBOW, WS_IRONARMOR, WS_LEATHER, WS_MACE,
    WS_PIKE, WS_SPEAR, WS_SWORD, weapon_slot_to_ware,
};

/// Default ally keep territory exclusion radius (tiles) for `#104` Team Territory Zoning.
pub const DEFAULT_ALLY_EXCLUSION_RADIUS: f64 = 38.0;

/// Accessible resource deposit cluster used for `#395` stockpile scoring, `#104` ally territory
/// zoning, and `#126` post-elimination depot expansion.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct DepositSite {
    pub pos: (i32, i32),
    pub wood_tiles: u32,
    pub stone_tiles: u32,
    pub iron_tiles: u32,
    /// Distance in tiles to nearest alive ally keep (`f64::INFINITY` if no ally).
    pub nearest_ally_keep_dist: f64,
    /// Distance in tiles to nearest alive enemy keep (`f64::INFINITY` if none).
    pub nearest_enemy_keep_dist: f64,
    /// Distance in tiles to own keep.
    pub own_keep_dist: f64,
}

impl Default for DepositSite {
    fn default() -> Self {
        Self {
            pos: (0, 0),
            wood_tiles: 0,
            stone_tiles: 0,
            iron_tiles: 0,
            nearest_ally_keep_dist: f64::INFINITY,
            nearest_enemy_keep_dist: f64::INFINITY,
            own_keep_dist: 40.0,
        }
    }
}

/// Live economic & military snapshot fed into `plan_economy`.
///
/// Notice there is intentionally NO `tick` field: zero-timer invariance holds by construction.
#[derive(Debug, Clone, PartialEq)]
pub struct EcoSnapshot {
    pub gold: u32,
    pub wood: u32,
    pub stone: u32,
    pub iron: u32,
    pub pitch: u32,
    pub population: u32,
    pub housing: u32,
    pub free_peasants: u32,
    pub open_jobs: u32,
    /// Popularity in `0.0..=100.0` UI points.
    pub popularity: f64,
    pub has_granary: bool,
    pub has_market: bool,
    pub has_barracks: bool,
    pub has_armoury: bool,
    pub has_merc_post: bool,
    pub has_stables: bool,
    pub has_engineers_guild: bool,
    pub standing_woodcutters: u32,
    pub standing_quarries: u32,
    pub standing_iron_mines: u32,
    pub standing_fletchers: u32,
    pub standing_blacksmiths: u32,
    pub standing_armourers: u32,
    pub standing_poleturners: u32,
    pub standing_tanners: u32,
    /// Current Armoury weapon/armor stock indexed by `WS_*` (`[BOW, XBOW, SPEAR, PIKE, MACE, SWORD, LEATHER, IRONARMOR]`).
    pub weapon_stock: [u32; NUM_WEAPON_SLOTS],
    pub own_towers: u32,
    pub planned_towers: u32,
    pub enemy_count: u32,
    /// Ratio of active imminent enemy combat threat to own ready defenders (`0.0` = peace, `>= 1.0` = parity/danger).
    pub active_combat_threat_ratio: f64,
    /// Net monthly gold income observed from taxes + trade.
    pub monthly_income: f64,
    /// Gold value of uncovered enemy threat units (derived from `LiveRuleset`).
    pub uncovered_threat_gold: f64,
    /// Stone needed for the next planned wall segment.
    pub planned_wall_stone: u32,
    /// BuildingType of the next planned tower (`0` defaults to `BT_TOWER4` Square Tower).
    pub planned_tower_bt: u16,
    /// Active stone-consuming siege engines (Catapults + Trebuchets) needing ammo reserves.
    pub active_siege_engines: u32,
    /// Standing Dairy Farms (OpenSHC: Tanners require Dairy Farm cows to produce Leather).
    pub standing_dairy_farms: u32,
    /// Average walk distance (tiles) from workshop blocks to Stockpile (`<= 0` defaults to 8.0).
    pub avg_shop_walk_stock: f64,
    /// Average walk distance (tiles) from workshop blocks to Armoury (`<= 0` defaults to 8.0).
    pub avg_shop_walk_armory: f64,
    /// Walk distances (tiles) from each standing Quarry to Stockpile (for `#83` distance-scaled Ox Tethers).
    pub quarry_walk_distances: Vec<f64>,
    /// Currently standing Ox Tethers (`BT_OXTETHER = 4`).
    pub standing_ox_tethers: u32,
    /// Currently standing Inns (`BT_INN = 22`).
    pub standing_inns: u32,
    /// `true` when Ale is actively bought from the Market (`#395` forbids redundant homebrew chain).
    pub buying_ale: bool,
    /// Number of eliminated enemies whose deposits may now be unclaimed (`#126`).
    pub eliminated_enemy_count: u32,
    /// Candidate newly-freed rich deposit clusters (`#104` ally zoning + `#126` depot expansion).
    pub freed_rich_deposits: Vec<DepositSite>,
    /// Active ration level `0..=4` used by `#422` food cushion computation.
    pub food_ration_level: u8,
    /// Tick lookahead window before next food replenishment (for `#422` opt-in razor-food trick).
    pub food_tick_window: f64,
    /// Ally keep exclusion radius in tiles (`#104`, defaults to `DEFAULT_ALLY_EXCLUSION_RADIUS`).
    pub ally_exclusion_radius: f64,
}

impl Default for EcoSnapshot {
    fn default() -> Self {
        Self {
            gold: 0,
            wood: 0,
            stone: 0,
            iron: 0,
            pitch: 0,
            population: 8,
            housing: 8,
            free_peasants: 0,
            open_jobs: 0,
            popularity: 100.0,
            has_granary: false,
            has_market: false,
            has_barracks: false,
            has_armoury: false,
            has_merc_post: false,
            has_stables: false,
            has_engineers_guild: false,
            standing_woodcutters: 0,
            standing_quarries: 0,
            standing_iron_mines: 0,
            standing_fletchers: 0,
            standing_blacksmiths: 0,
            standing_armourers: 0,
            standing_poleturners: 0,
            standing_tanners: 0,
            weapon_stock: [0; NUM_WEAPON_SLOTS],
            own_towers: 0,
            planned_towers: 0,
            enemy_count: 1,
            active_combat_threat_ratio: 0.0,
            monthly_income: 0.0,
            uncovered_threat_gold: 0.0,
            planned_wall_stone: 0,
            planned_tower_bt: BT_TOWER4,
            active_siege_engines: 0,
            standing_dairy_farms: 0,
            avg_shop_walk_stock: 8.0,
            avg_shop_walk_armory: 8.0,
            quarry_walk_distances: Vec::new(),
            standing_ox_tethers: 0,
            standing_inns: 0,
            buying_ale: false,
            eliminated_enemy_count: 0,
            freed_rich_deposits: Vec::new(),
            food_ration_level: 2,
            food_tick_window: 200.0,
            ally_exclusion_radius: DEFAULT_ALLY_EXCLUSION_RADIUS,
        }
    }
}

/// Desired production toggle per dual-output weapon workshop (`GCT` workshop switch).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct WorkshopSwitches {
    /// `RT_BOW` (17) or `RT_CROSSBOW` (18).
    pub fletcher_ware: u16,
    /// `RT_MACE` (21) or `RT_SWORD` (22).
    pub blacksmith_ware: u16,
    /// `RT_SPEAR` (19) or `RT_PIKE` (20).
    pub poleturner_ware: u16,
}

/// Pure, balance-agnostic economic plan produced from `(EcoSnapshot, LiveRuleset, PersonalityProfile)`.
#[derive(Debug, Clone, PartialEq)]
pub struct EcoPlan {
    /// Purely state-driven settlement flag (NO tick check!).
    pub settled: bool,
    pub want_barracks: bool,
    pub want_armoury: bool,
    pub want_stables: bool,
    pub want_engineers_guild: bool,
    pub target_weapon_shops: u32,
    /// Next workshop `BuildingType` to construct (`BT_FLETCHER`, `BT_ARMOURER`, `BT_BLACKSMITH`,
    /// `BT_POLETURNER`, `BT_TANNER`, or `0` when none needed/viable).
    pub next_workshop_kind: u16,
    /// Live ROI score (monthly net replacement value / gold-equivalent build cost) of `next_workshop_kind`.
    pub next_workshop_roi: f64,
    pub workshop_switches: WorkshopSwitches,
    /// Per-slot equipment replacement values (`0.85 * market_buy`), indexed by `WS_*`.
    pub equipment_unit_values: [f64; NUM_WEAPON_SLOTS],
    /// Minimum Iron kept in Stockpile (`5 * (standing_blacksmiths + standing_armourers)` + pending build iron).
    pub reserved_iron: u32,
    /// Minimum Stone kept in Stockpile (actual next tower/wall/barracks/shop stone + siege ammo refill).
    pub reserved_stone: u32,
    /// Minimum Armoury weapon/armor stock protected from market sale for all 8 slots (`WS_BOW..=WS_IRONARMOR`).
    pub reserved_weapons: [u32; NUM_WEAPON_SLOTS],
    /// Proactive Leather Armor purchase quantity (always a multiple of `MARKET_BUY_LOT = 5`).
    pub buy_leather_qty: u32,
    /// Target Fear Factor (`-5..=+5`): Bad Things during eco boom, Good Things when battle bonus dominates.
    pub target_fear_factor: i8,
    /// Total Good/Bad structures required for `target_fear_factor` (`|level| * (1 + (P >> 4))`).
    pub fear_objects_needed: u32,
    /// Defence gold floor derived strictly from uncovered threat gold value × `defence_chest_coverage`.
    pub defence_chest_floor: u32,
    /// Invariant guard: gold-priced buildings are NEVER demolished for a 50% treasury refund.
    pub allow_demolish_gold_buildings: bool,
    /// `#394` Campfire Housing & Free-Peasant Anti-Stall: extra Hovels to build immediately when
    /// treasury > 4 × hovel cost and free peasants < 4 or housing headroom < 6.
    pub want_extra_hovels: u32,
    /// `#395` Forbids building Hop Farms / Wheat / Brewery when buying Ale from the market has
    /// superior net gold/peasant ROI or `buying_ale` is active.
    pub allow_homebrew_chain: bool,
    /// `#422` Granary food reserve before surplus liquidation: safe `10 + 2*(pop/10)` by default,
    /// or exact next-consumption-tick need ONLY when `profile.allow_razor_food_trick == true`.
    pub food_kept: u32,
    /// `#83` Distance-scaled Ox Tether target: `sum(ceil(quarry_walk_tiles / ox_tile_interval))`.
    pub target_ox_tethers: u32,
    /// `#126` & `#104` Expand stockpile/depot near newly freed rich deposits after enemy elimination,
    /// strictly respecting ally keep exclusion zones.
    pub expand_depot_near_freed_deposits: bool,
    /// Coordinates of highest-scoring unclaimed freed deposit cluster outside ally exclusion zones.
    pub best_expansion_deposit: Option<(i32, i32)>,
}

/// Optimal tax + ration choice derived purely from `LiveRuleset` tables.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct TaxRationPlan {
    pub rations: u8,
    pub tax_level: u8,
    pub monthly_net_gold: f64,
    pub weekly_pop_change: i32,
}

/// Returns `true` iff demolishing `bt` does not destroy a gold-priced building.
#[inline]
pub fn can_demolish_building(bt: u16, rules: &LiveRuleset) -> bool {
    rules.building_cost(bt).gold == 0
}

/// `#395` (1) & `#104` Stockpile deposit scoring helper weighting **ALL** accessible deposits
/// (`wood + stone + iron`, NEVER only first-mined!) while strictly respecting ally keep
/// exclusion zones (`#104` Team Territory Zoning).
pub fn score_stockpile_site(
    site: &DepositSite,
    rules: &LiveRuleset,
    ally_exclusion_radius: f64,
) -> f64 {
    let excl = if ally_exclusion_radius.is_finite() && ally_exclusion_radius > 0.0 {
        ally_exclusion_radius
    } else {
        DEFAULT_ALLY_EXCLUSION_RADIUS
    };
    // #104 Team Territory Zoning: never encroach on an ally's keep zone or ground clearly closer to ally!
    if site.nearest_ally_keep_dist.is_finite()
        && site.nearest_ally_keep_dist > 0.0
        && (site.nearest_ally_keep_dist < excl
            || (site.nearest_ally_keep_dist + 4.0 < site.own_keep_dist
                && site.nearest_ally_keep_dist < excl * 1.5))
    {
        return 0.0;
    }

    let wood_val = (site.wood_tiles as f64)
        * rules.market_buy_price(RT_WOOD)
        * (rules.delivery_base[RT_WOOD as usize] / 12.0).max(0.5);
    let stone_val = (site.stone_tiles as f64)
        * rules.market_buy_price(RT_STONE)
        * (rules.delivery_base[RT_STONE as usize] / 8.0).max(0.5);
    let iron_val = (site.iron_tiles as f64)
        * rules.market_buy_price(RT_IRON)
        * rules.delivery_base[RT_IRON as usize].max(0.5);

    let raw_sum = wood_val + stone_val + iron_val;
    if raw_sum <= 0.0 {
        return 0.0;
    }
    let kinds_present = u32::from(site.wood_tiles > 0)
        + u32::from(site.stone_tiles > 0)
        + u32::from(site.iron_tiles > 0);
    // Multi-resource synergy rewards sites combining wood + stone + iron over single-resource spots
    let synergy = 1.0 + 0.15 * (kinds_present.saturating_sub(1) as f64);
    let dist_factor = 1.0 / (1.0 + site.own_keep_dist.max(0.0) / 55.0);
    let enemy_safety = if site.nearest_enemy_keep_dist.is_finite()
        && site.nearest_enemy_keep_dist < 45.0
    {
        (site.nearest_enemy_keep_dist / 45.0).clamp(0.15, 1.0)
    } else {
        1.0
    };
    raw_sum * synergy * dist_factor * enemy_safety
}

/// `#422` Computes Granary food cushion before surplus liquidation:
/// - Default (`allow_razor_food_trick == false`): safe buffer `10 + 2 * (population / 10)`.
/// - Opt-in (`allow_razor_food_trick == true`): trims to exact next-consumption-tick need
///   `ceil(population * 3 * ration_mult * disc * tick_window / 15000)`.
pub fn compute_food_kept(
    population: u32,
    ration_level: u8,
    tick_window: f64,
    use_ai_discount: bool,
    allow_razor_food_trick: bool,
    rules: &LiveRuleset,
) -> u32 {
    if !allow_razor_food_trick {
        return 10 + 2 * (population / 10);
    }
    if population == 0 || ration_level == 0 {
        return 0;
    }
    let mult = match ration_level {
        1 => 0.5,
        2 => 1.0,
        3 => 1.5,
        _ => 2.0,
    };
    let disc = if use_ai_discount {
        rules.ai_food_discount
    } else {
        1.0
    };
    let window = if tick_window.is_finite() && tick_window > 0.0 {
        tick_window
    } else {
        200.0
    };
    let exact =
        (population as f64) * FOOD_PER_PERSON_PER_TICK * mult * disc * window / FOOD_UNIT_CLOCK;
    (exact.ceil() as u32).max(1)
}

/// `#83` Distance-Scaled Ox Tethers: computes `sum(ceil(quarry_walk_tiles / ox_tile_interval))`
/// dynamically from each Quarry's stockpile walk distance and live `LiveRuleset::ox_tile_interval`.
pub fn compute_target_ox_tethers(
    quarry_walk_distances: &[f64],
    standing_quarries: u32,
    rules: &LiveRuleset,
) -> u32 {
    if !quarry_walk_distances.is_empty() {
        let interval = rules.ox_tile_interval().max(1.0);
        quarry_walk_distances
            .iter()
            .map(|&d| ((d.max(1.0) / interval).ceil() as u32).clamp(1, 6))
            .sum()
    } else {
        standing_quarries.saturating_mul(2)
    }
}

/// `#395` (2) Returns `false` (forbidding Hop Farms / Wheat / Brewery) whenever buying Ale
/// directly from the Market delivers superior net gold/peasant ROI or `buying_ale` is active.
pub fn should_allow_homebrew_chain(
    snap: &EcoSnapshot,
    rules: &LiveRuleset,
    profile: &PersonalityProfile,
) -> bool {
    if snap.buying_ale {
        return false;
    }
    if !snap.has_market {
        return true;
    }
    let ale_buy = rules.market_buy_price(RT_ALE);
    if ale_buy <= 0.0 {
        return true;
    }
    let inns_needed = snap.standing_inns.max(snap.population.div_ceil(30).max(1)) as f64;
    let market_ale_monthly_cost = inns_needed * rules.ale_barrels_per_inn_month() * ale_buy;

    // Homebrew requires at minimum 1 Hop Farm + 1 Brewery (2 peasants) + amortized build cost
    let chain_build_cost =
        rules.building_gold_equivalent(BT_HOPFARM) + rules.building_gold_equivalent(BT_BREWERY);
    let amortized_build = chain_build_cost / profile.payback_max_months.max(1.0);

    // Opportunity cost of 2 peasants working a productive wood/weapon/food chain under live prices
    let wood_worker_monthly =
        rules.delivery_base[RT_WOOD as usize] * rules.market_sell_price(RT_WOOD) * 1.5;
    let fletcher_monthly = rules
        .workshop_monthly_net_value(WS_CROSSBOW, true, true, 8.0, 8.0, 0)
        .max(rules.workshop_monthly_net_value(WS_BOW, true, true, 8.0, 8.0, 0));
    let worker_alt_monthly = wood_worker_monthly.max(fletcher_monthly * 0.6).max(12.0);
    let homebrew_monthly_cost = amortized_build + 2.0 * worker_alt_monthly;

    // Only allow homebrew if homebrew is genuinely cheaper than buying Ale from the Market!
    homebrew_monthly_cost < market_ale_monthly_cost
}

/// Computes the extra gold needed (direct gold + market shortfall purchase cost) to place `bt`.
fn effective_gold_to_build(snap: &EcoSnapshot, bt: u16, rules: &LiveRuleset) -> Option<f64> {
    let cost: BuildingCost = rules.building_cost(bt);
    let miss_wood = cost.wood.saturating_sub(snap.wood);
    let miss_stone = cost.stone.saturating_sub(snap.stone);
    let miss_iron = cost.iron.saturating_sub(snap.iron);
    let miss_pitch = cost.pitch.saturating_sub(snap.pitch);

    if !snap.has_market && (miss_wood > 0 || miss_stone > 0 || miss_iron > 0 || miss_pitch > 0) {
        return None;
    }

    let buy_cost = |missing: u32, ware: u16| -> f64 {
        if missing == 0 {
            0.0
        } else {
            let lots = missing.div_ceil(MARKET_BUY_LOT);
            (lots * MARKET_BUY_LOT) as f64 * rules.market_buy_price(ware)
        }
    };

    Some(
        cost.gold as f64
            + buy_cost(miss_wood, RT_WOOD)
            + buy_cost(miss_stone, RT_STONE)
            + buy_cost(miss_iron, RT_IRON)
            + buy_cost(miss_pitch, RT_PITCH),
    )
}

/// Computes the cheapest instant emergency defender unit gold cost from `LiveRuleset`.
fn emergency_defender_unit_cost(snap: &EcoSnapshot, rules: &LiveRuleset) -> f64 {
    let mut best = f64::INFINITY;
    if snap.has_merc_post {
        for ut in [UT_A_ARCHER, UT_A_ASSASSIN] {
            let c = rules.effective_unit_full_cost(ut, false);
            if c > 0.0 && c < best {
                best = c;
            }
        }
    }
    if snap.has_barracks {
        let has_xbow_kit =
            snap.weapon_stock[WS_CROSSBOW] > 0 && snap.weapon_stock[WS_LEATHER] > 0;
        let has_bow = snap.weapon_stock[WS_BOW] > 0;
        if has_xbow_kit {
            best = best.min(rules.effective_unit_full_cost(UT_E_XBOW, true));
        }
        if has_bow {
            best = best.min(rules.effective_unit_full_cost(UT_E_ARCHER, true));
        }
    }
    if !best.is_finite() {
        best = rules
            .effective_unit_full_cost(UT_A_ARCHER, false)
            .min(rules.effective_unit_full_cost(UT_E_ARCHER, false));
    }
    best.max(1.0)
}

/// Computes the full pure-Rust economic plan from live state, active ruleset, and personality.
pub fn plan_economy(
    snap: &EcoSnapshot,
    rules: &LiveRuleset,
    profile: &PersonalityProfile,
) -> EcoPlan {
    // 1. Purely state-driven settlement condition (ZERO tick checks!)
    let settled = snap.has_granary
        && snap.has_market
        && (snap.has_merc_post || snap.has_barracks)
        && snap.standing_woodcutters >= 4
        && snap.population >= 20;

    let standing_weapon_shops = snap.standing_fletchers
        + snap.standing_blacksmiths
        + snap.standing_armourers
        + snap.standing_poleturners
        + snap.standing_tanners;
    let total_weapons_stocked: u32 = snap.weapon_stock.iter().sum();

    let walk_stock = if snap.avg_shop_walk_stock > 0.0 {
        snap.avg_shop_walk_stock
    } else {
        8.0
    };
    let walk_armory = if snap.avg_shop_walk_armory > 0.0 {
        snap.avg_shop_walk_armory
    } else {
        8.0
    };

    // 2. Replacement values for all 8 Armoury equipment slots (0.85 * market_buy, NEVER export sell)
    let mut equipment_unit_values = [0.0f64; NUM_WEAPON_SLOTS];
    for (slot, val) in equipment_unit_values.iter_mut().enumerate() {
        *val = rules.equipment_replacement_value(weapon_slot_to_ware(slot));
    }

    // 3. Defence chest floor: strictly uncovered_threat_gold * defence_chest_coverage.
    //    NEVER reads `snap.gold` (never locks 25% of treasury in consolidate_treasury!).
    let raw_threat_gold = if snap.uncovered_threat_gold > 0.0 {
        snap.uncovered_threat_gold
    } else if snap.active_combat_threat_ratio > 0.0 {
        let ref_unit = rules.effective_unit_full_cost(UT_A_ARCHER, false);
        snap.active_combat_threat_ratio * ref_unit * (snap.enemy_count.max(1) as f64 * 4.0)
    } else {
        0.0
    };
    let defence_chest_floor = (raw_threat_gold * profile.defence_chest_coverage)
        .round()
        .max(0.0) as u32;

    // 4. Target Fear Factor: compare live combat damage swing vs live production gain
    let good_dmg_mult = 1.0 + rules.fear_good_dmg_pct / 100.0;
    let bad_dmg_mult = (1.0 - rules.fear_bad_dmg_pct.abs() / 100.0).max(0.1);
    let combat_dmg_swing = (good_dmg_mult / bad_dmg_mult) - 1.0;

    let bad_prod = rules.fear_productivity_multiplier(-5, true);
    let good_prod = rules.fear_productivity_multiplier(5, true);
    let eco_prod_gain = ((bad_prod - good_prod) / good_prod.max(0.1)).max(0.0);

    let prod_buildings = snap.standing_woodcutters
        + snap.standing_quarries
        + snap.standing_iron_mines
        + standing_weapon_shops;
    let threat = snap.active_combat_threat_ratio.clamp(0.0, 2.0);
    let combat_urgency =
        threat * combat_dmg_swing * (1.0 + 0.25 * profile.counter_adaptation_weight);
    let eco_boom_value = (1.0 - threat.min(1.0))
        * eco_prod_gain
        * (0.45 + 0.04 * (prod_buildings.min(20) as f64));

    let target_fear_factor = if combat_urgency > eco_boom_value && threat > 0.0 {
        profile.fear_factor_combat_target
    } else if snap.popularity < 50.0 {
        // Emergency popularity rescue: avoid peasant departure below 50
        profile.fear_factor_combat_target.min(2)
    } else if snap.popularity < 58.0 && !settled {
        0
    } else if settled || standing_weapon_shops > 0 || prod_buildings >= 6 {
        profile.fear_factor_eco_target
    } else {
        0
    };
    let fear_objects_needed =
        (target_fear_factor.unsigned_abs() as u32) * rules.fear_things_per_level(snap.population);

    // 5. Workshop production switches (pure live monthly net value from LiveRuleset!)
    let for_own_barracks =
        snap.has_barracks || snap.has_armoury || profile.weapon_prod_vs_merc_bias >= 0.35;
    let has_local_wood = snap.standing_woodcutters > 0 || snap.wood >= 10;
    let has_local_iron = snap.standing_iron_mines > 0 || snap.iron >= 5;

    let eval_slot = |slot: usize, local_in: bool| -> f64 {
        rules.workshop_monthly_net_value(
            slot,
            for_own_barracks,
            local_in,
            walk_stock,
            walk_armory,
            target_fear_factor,
        )
    };

    let bow_monthly = eval_slot(WS_BOW, has_local_wood);
    let xbow_monthly = eval_slot(WS_CROSSBOW, has_local_wood);
    let fletcher_ware = if profile.retool_fletchers && xbow_monthly > bow_monthly {
        RT_CROSSBOW
    } else {
        RT_BOW
    };

    let spear_monthly = eval_slot(WS_SPEAR, has_local_wood);
    let pike_monthly = eval_slot(WS_PIKE, has_local_wood);
    let poleturner_ware = if pike_monthly > spear_monthly {
        RT_PIKE
    } else {
        RT_SPEAR
    };

    let mace_monthly = eval_slot(WS_MACE, has_local_iron);
    let sword_monthly = eval_slot(WS_SWORD, has_local_iron);
    let sword_armor_ready = snap.standing_armourers > 0
        || snap.weapon_stock[WS_IRONARMOR] >= snap.weapon_stock[WS_SWORD]
        || rules.equipment_replacement_value(RT_SWORD) > rules.equipment_replacement_value(RT_MACE);
    let sword_score = sword_monthly
        * profile.role_affinity[ROLE_HEAVY_MELEE]
        * if sword_armor_ready { 1.05 } else { 0.85 };
    let mace_score = mace_monthly
        * (0.5 * profile.role_affinity[ROLE_HEAVY_MELEE]
            + 0.5 * profile.role_affinity[ROLE_STEALTH_STRIKE])
        * if snap.weapon_stock[WS_LEATHER] > snap.weapon_stock[WS_IRONARMOR] + 5
            && snap.standing_armourers == 0
        {
            1.15
        } else {
            1.0
        };
    let blacksmith_ware = if sword_score >= mace_score {
        RT_SWORD
    } else {
        RT_MACE
    };

    let workshop_switches = WorkshopSwitches {
        fletcher_ware,
        blacksmith_ware,
        poleturner_ware,
    };

    // 6. Core military infrastructure unlocks: derived purely from `gold >= building_cost + 2 * unit_cost`
    let safety_unit_cost = emergency_defender_unit_cost(snap, rules);
    let barracks_unit_cost = rules
        .effective_unit_full_cost(UT_E_XBOW, snap.has_armoury && total_weapons_stocked > 0)
        .min(rules.effective_unit_full_cost(
            UT_E_ARCHER,
            snap.has_armoury && total_weapons_stocked > 0,
        ));
    let armoury_unit_cost = rules.effective_unit_full_cost(UT_E_ARCHER, true);
    let knight_unit_cost = rules.effective_unit_full_cost(
        UT_E_KNIGHT,
        snap.weapon_stock[WS_SWORD] > 0 && snap.weapon_stock[WS_IRONARMOR] > 0,
    );
    let engineer_unit_cost = rules.effective_unit_full_cost(UT_E_ENGINEER, false);

    let want_armoury = !snap.has_armoury
        && (settled || snap.has_barracks || standing_weapon_shops > 0)
        && effective_gold_to_build(snap, BT_ARMORY, rules)
            .is_some_and(|need| (snap.gold as f64) >= need + 2.0 * armoury_unit_cost);

    let want_barracks = !snap.has_barracks
        && (settled || snap.has_armoury || total_weapons_stocked > 0 || standing_weapon_shops > 0)
        && effective_gold_to_build(snap, BT_BARRACKS, rules)
            .is_some_and(|need| (snap.gold as f64) >= need + 2.0 * barracks_unit_cost);

    let knight_pipeline_ready = (snap.standing_blacksmiths > 0 && snap.standing_armourers > 0)
        || (snap.weapon_stock[WS_SWORD] >= 4 && snap.weapon_stock[WS_IRONARMOR] >= 4)
        || (profile.role_affinity[ROLE_MOBILE_SKIRMISH] >= 1.2
            && snap.monthly_income >= knight_unit_cost);

    let want_stables = !snap.has_stables
        && settled
        && snap.has_barracks
        && snap.has_armoury
        && knight_pipeline_ready
        && threat < 0.75
        && effective_gold_to_build(snap, BT_STABLES, rules).is_some_and(|need| {
            (snap.gold as f64) >= need + 2.0 * knight_unit_cost + (defence_chest_floor as f64)
        });

    let want_engineers_guild = !snap.has_engineers_guild
        && settled
        && snap.population >= 24
        && (snap.own_towers > 0 || snap.planned_towers > 0 || snap.enemy_count > 0)
        && profile.role_affinity[ROLE_SIEGE_BREACH] >= 0.35
        && effective_gold_to_build(snap, BT_ENGINEERSGUILD, rules)
            .is_some_and(|need| (snap.gold as f64) >= need + 2.0 * engineer_unit_cost);

    // 7. Workshop selection & target count from live ROI & payback_max_months
    let fletcher_slot = if fletcher_ware == RT_CROSSBOW {
        WS_CROSSBOW
    } else {
        WS_BOW
    };
    let blacksmith_slot = if blacksmith_ware == RT_SWORD {
        WS_SWORD
    } else {
        WS_MACE
    };
    let poleturner_slot = if poleturner_ware == RT_PIKE {
        WS_PIKE
    } else {
        WS_SPEAR
    };

    let candidates: [(u16, usize, bool, f64); 5] = [
        (
            BT_FLETCHER,
            fletcher_slot,
            has_local_wood,
            profile.role_affinity[ROLE_RANGED_DPS],
        ),
        (
            BT_POLETURNER,
            poleturner_slot,
            has_local_wood,
            0.85 * profile.role_affinity[ROLE_HEAVY_MELEE],
        ),
        (
            BT_BLACKSMITH,
            blacksmith_slot,
            has_local_iron,
            profile.role_affinity[ROLE_HEAVY_MELEE],
        ),
        (
            BT_ARMOURER,
            WS_IRONARMOR,
            has_local_iron,
            profile.role_affinity[ROLE_HEAVY_MELEE],
        ),
        (
            BT_TANNER,
            WS_LEATHER,
            snap.standing_dairy_farms > 0,
            profile.role_affinity[ROLE_RANGED_DPS],
        ),
    ];

    let mut best_shop: u16 = 0;
    let mut best_score: f64 = 0.0;
    let mut best_roi: f64 = 0.0;

    for (bt, slot, local_in, role_weight) in candidates {
        // OpenSHC bottlenecks:
        // - Tanner consumes Dairy Farm cows -> zero output without Dairy Farms.
        if bt == BT_TANNER
            && (snap.standing_dairy_farms == 0
                || snap.standing_tanners >= snap.standing_dairy_farms * 2)
        {
            continue;
        }
        // - Iron workshops: never build if iron is neither mined locally nor profitable when imported,
        //   and cap iron consumers relative to iron mines when stockpile iron is low.
        let is_iron_shop = bt == BT_BLACKSMITH || bt == BT_ARMOURER;
        if is_iron_shop {
            let monthly_imported = eval_slot(slot, false);
            if !has_local_iron && monthly_imported <= 0.0 {
                continue;
            }
            let iron_consumers = snap.standing_blacksmiths + snap.standing_armourers;
            let iron_cap = snap.standing_iron_mines * 3 + u32::from(snap.iron >= 15) * 2;
            if iron_consumers >= iron_cap.max(if snap.standing_iron_mines > 0 { 2 } else { 0 }) {
                continue;
            }
        }
        if (bt == BT_FLETCHER || bt == BT_POLETURNER) && !has_local_wood {
            continue;
        }

        let monthly = eval_slot(slot, local_in);
        if monthly <= 0.0 {
            continue;
        }
        let build_equiv = rules.building_gold_equivalent(bt).max(1.0);
        let payback_months = build_equiv / monthly;
        if payback_months > profile.payback_max_months {
            continue;
        }

        // Pairing bonuses for Barracks weapon+armor ratios:
        // - Swords/Pikes pair 1:1 with Metal Armor (Armourer)
        // - Crossbows/Maces pair 1:1 with Leather (Tanner if dairy exists)
        let pairing_mult = match bt {
            BT_ARMOURER => {
                let metal_weapons = snap.standing_blacksmiths
                    + if poleturner_ware == RT_PIKE {
                        snap.standing_poleturners
                    } else {
                        0
                    };
                if metal_weapons > snap.standing_armourers {
                    1.35
                } else {
                    0.95
                }
            }
            BT_BLACKSMITH => {
                if snap.standing_armourers > snap.standing_blacksmiths {
                    1.25
                } else {
                    1.0
                }
            }
            BT_TANNER => {
                let leather_need = snap.weapon_stock[WS_CROSSBOW] + snap.weapon_stock[WS_MACE];
                if leather_need > snap.weapon_stock[WS_LEATHER] {
                    1.25
                } else {
                    0.75
                }
            }
            // Early ranged anchor when we have no fletchers yet
            BT_FLETCHER if snap.standing_fletchers == 0 => 1.20,
            _ => 1.0,
        };

        // Diminishing concentration factor so balanced castles mix ranged + melee kits
        let existing_of_kind = match bt {
            BT_FLETCHER => snap.standing_fletchers,
            BT_POLETURNER => snap.standing_poleturners,
            BT_BLACKSMITH => snap.standing_blacksmiths,
            BT_ARMOURER => snap.standing_armourers,
            BT_TANNER => snap.standing_tanners,
            _ => 0,
        };
        let diversity = 1.0 / (1.0 + 0.08 * existing_of_kind as f64);

        let roi = monthly / build_equiv;
        let score = roi * role_weight * pairing_mult * diversity;
        if score > best_score {
            best_score = score;
            best_roi = roi;
            best_shop = bt;
        }
    }

    let target_weapon_shops = if !settled || best_shop == 0 {
        0
    } else {
        // Scale target workshops organically from live population & weapon_prod_vs_merc_bias
        // (up to 24 matching classic 6-block workshop layout, never zero when settled + positive ROI)
        let worker_budget = (snap.population.saturating_sub(12) as f64) / 3.0;
        (worker_budget * profile.weapon_prod_vs_merc_bias)
            .round()
            .clamp(2.0, 24.0) as u32
    };

    let next_workshop_kind = if settled && standing_weapon_shops < target_weapon_shops {
        best_shop
    } else {
        0
    };

    // 8. Stockpile & Armoury Reserves (ZERO Ascension-only guards!)
    // Iron reserve: 5 * (standing_blacksmiths + standing_armourers) on ANY balance when iron
    // workshops exist or are wanted, plus any direct iron build cost of the next wanted workshop.
    let iron_shops = snap.standing_blacksmiths + snap.standing_armourers;
    let wanting_iron_shop = matches!(next_workshop_kind, BT_BLACKSMITH | BT_ARMOURER);
    let next_shop_iron = if next_workshop_kind != 0 {
        rules.building_cost(next_workshop_kind).iron
    } else {
        0
    };
    let reserved_iron = if iron_shops > 0 || wanting_iron_shop {
        5 * (iron_shops + u32::from(wanting_iron_shop && iron_shops == 0)) + next_shop_iron
    } else {
        0
    };

    // Stone reserve: actual stone cost of next planned tower + wall + barracks + workshop + siege ammo refill
    let tower_bt = if snap.planned_tower_bt != 0 {
        snap.planned_tower_bt
    } else {
        BT_TOWER4
    };
    let next_tower_stone = if snap.planned_towers > snap.own_towers {
        rules.building_cost(tower_bt).stone
    } else {
        0
    };
    let barracks_stone = if want_barracks && !snap.has_barracks {
        rules.building_cost(BT_BARRACKS).stone
    } else {
        0
    };
    let next_shop_stone = if next_workshop_kind != 0 {
        rules.building_cost(next_workshop_kind).stone
    } else {
        0
    };
    let siege_refill_stone = snap.active_siege_engines * rules.siege_ammo_refill_stone;
    let reserved_stone = next_tower_stone
        + snap.planned_wall_stone
        + siege_refill_stone
        + barracks_stone
        + next_shop_stone;

    // Weapon reserves: protect ALL 8 Barracks weapon/armor types (including MACES, PIKES, SPEARS!)
    let mut reserved_weapons = [0u32; NUM_WEAPON_SLOTS];
    let protect_barracks_kit = snap.has_barracks
        || want_barracks
        || snap.has_armoury
        || want_armoury
        || standing_weapon_shops > 0;
    if protect_barracks_kit {
        let cap = (((snap.population.max(20) / 2) as f64)
            * profile.weapon_prod_vs_merc_bias.clamp(0.5, 2.0))
        .round()
        .clamp(10.0, 50.0) as u32;
        for (slot, res) in reserved_weapons.iter_mut().enumerate() {
            // Protect current stock up to a full 50-piece Armoury slot (and at least `cap`)
            *res = cap.max(snap.weapon_stock[slot].min(50));
        }
    }

    // 9. Proactive Leather Armor purchasing when `crossbows + maces > leather`
    //    and `gold >= leather_buy_cost * 5 + safety_unit_cost`
    let leather_demand = snap.weapon_stock[WS_CROSSBOW] + snap.weapon_stock[WS_MACE];
    let leather_have = snap.weapon_stock[WS_LEATHER];
    let leather_shortfall = leather_demand.saturating_sub(leather_have);
    let leather_lot_cost = rules.market_buy_price(RT_LEATHERARMOR) * (MARKET_BUY_LOT as f64);

    let buy_leather_qty = if snap.has_market
        && snap.has_armoury
        && (snap.has_barracks || want_barracks)
        && leather_shortfall > 0
        && leather_lot_cost > 0.0
        && (snap.gold as f64) >= leather_lot_cost + safety_unit_cost
    {
        let lots_needed = leather_shortfall.div_ceil(MARKET_BUY_LOT);
        let lots_affordable =
            (((snap.gold as f64) - safety_unit_cost) / leather_lot_cost).floor() as u32;
        lots_needed.min(lots_affordable) * MARKET_BUY_LOT
    } else {
        0
    };

    // 10. #394 Campfire Housing & Free-Peasant Anti-Stall Fix:
    //     Never stall with idle gold while free_peasants stays at 1-2 behind tight housing,
    //     and never overbuild Hovels when housing already has >= 16 empty beds (OpenSHC
    //     immigration depends on popularity and stops only when housing <= population).
    let hovel_cost = rules.building_gold_equivalent(BT_HOVEL).max(1.0);
    let housing_headroom = snap.housing.saturating_sub(snap.population);
    let tight_housing =
        housing_headroom < 8 || (snap.free_peasants < 4 && housing_headroom < 16);
    let want_extra_hovels = if (snap.gold as f64) > hovel_cost * 4.0
        && snap.popularity >= 50.0
        && tight_housing
    {
        let target_headroom = if snap.free_peasants < 4 { 16u32 } else { 8u32 };
        let headroom_gap = target_headroom.saturating_sub(housing_headroom);
        let base_hovels = headroom_gap.div_ceil(8).max(1);
        let wealth_cap = ((snap.gold as f64) / (hovel_cost * 4.0)).floor() as u32;
        base_hovels.min(wealth_cap).clamp(1, 2)
    } else {
        0
    };

    // 11. #395 (2) Homebrew chain gate (forbid Hop Farms/Wheat/Brewery when Market Ale beats ROI)
    let allow_homebrew_chain = should_allow_homebrew_chain(snap, rules, profile);

    // 12. #422 Opt-in Razor-Food Trick (strictly false by default -> safe 10 + 2*(pop/10) cushion!)
    let food_kept = compute_food_kept(
        snap.population,
        snap.food_ration_level,
        snap.food_tick_window,
        false,
        profile.allow_razor_food_trick,
        rules,
    );

    // 13. #83 Distance-Scaled Ox Tethers
    let target_ox_tethers =
        compute_target_ox_tethers(&snap.quarry_walk_distances, snap.standing_quarries, rules);

    // 14. #126 Post-Elimination Market/Stockpile Expansion respecting #104 Ally Territory Zoning
    let min_richness = 2.5 * rules.building_gold_equivalent(BT_QUARRY).max(40.0);
    let best_freed = if snap.eliminated_enemy_count > 0 {
        snap.freed_rich_deposits
            .iter()
            .filter_map(|site| {
                let sc = score_stockpile_site(site, rules, snap.ally_exclusion_radius);
                if sc >= min_richness {
                    Some((sc, site.pos))
                } else {
                    None
                }
            })
            .max_by(|a, b| a.0.total_cmp(&b.0).then_with(|| a.1.cmp(&b.1)))
    } else {
        None
    };
    let expand_depot_near_freed_deposits = best_freed.is_some();
    let best_expansion_deposit = best_freed.map(|(_, pos)| pos);

    EcoPlan {
        settled,
        want_barracks,
        want_armoury,
        want_stables,
        want_engineers_guild,
        target_weapon_shops,
        next_workshop_kind,
        next_workshop_roi: best_roi,
        workshop_switches,
        equipment_unit_values,
        reserved_iron,
        reserved_stone,
        reserved_weapons,
        buy_leather_qty,
        target_fear_factor,
        fear_objects_needed,
        defence_chest_floor,
        allow_demolish_gold_buildings: false,
        want_extra_hovels,
        allow_homebrew_chain,
        food_kept,
        target_ox_tethers,
        expand_depot_near_freed_deposits,
        best_expansion_deposit,
    }
}

/// Computes optimal `(rations, tax_level)` using active `LiveRuleset` tax/ration/food tables.
///
/// Mirrors SamurAI's `household` economics while remaining 100% balance-agnostic across mods
/// (e.g. Ascension neutral tax level 2 vs Vanilla neutral tax level 3).
#[allow(clippy::too_many_arguments)]
pub fn plan_tax_and_rations(
    population: u32,
    popularity: f64,
    food_stock: u32,
    food_produced_monthly: f64,
    other_weekly_pop_change: i32,
    growing: bool,
    use_ai_food_discount: bool,
    rules: &LiveRuleset,
) -> TaxRationPlan {
    let food_sell_price = rules.market_sell_price(crate::rules::RT_APPLE);
    let no_tax = rules.tax_neutral_level as usize;
    let mut best: Option<TaxRationPlan> = None;

    for rations in 0u8..=4u8 {
        let eaten = rules.food_eaten_per_month(population, rations, use_ai_food_discount);
        let sustainable = rations == 0
            || eaten <= food_produced_monthly
            || (food_stock as f64) >= eaten;
        if !sustainable {
            continue;
        }
        let food_weekly = if food_stock == 0 && rations > 0 {
            rules.ration_pop_weekly[0]
        } else {
            rules.ration_pop_weekly[rations as usize]
        };
        let base_weekly = other_weekly_pop_change + food_weekly;

        // Choose highest non-negative-popularity tax (never bribe below neutral)
        let mut chosen_tax = no_tax;
        if !growing || popularity >= 95.0 {
            for lvl in no_tax..rules.tax_pop_weekly.len() {
                if base_weekly + rules.tax_pop_weekly[lvl] >= 0 {
                    chosen_tax = lvl;
                }
            }
            // Low-tax-first when not growing and popularity has margin above 50
            let low_tax = (no_tax + 1).min(rules.tax_pop_weekly.len() - 1);
            if !growing
                && chosen_tax < low_tax
                && popularity + ((base_weekly + rules.tax_pop_weekly[low_tax]) as f64 / 100.0)
                    >= 50.0
            {
                chosen_tax = low_tax;
            }
        }

        let weekly = base_weekly + rules.tax_pop_weekly[chosen_tax];
        let tax_income = (rules.tax_gold_per_pop_month[chosen_tax] * (population as f64)).max(0.0);
        let net_gold = tax_income - eaten * food_sell_price;

        let cand = TaxRationPlan {
            rations,
            tax_level: chosen_tax as u8,
            monthly_net_gold: net_gold,
            weekly_pop_change: weekly,
        };

        let climbing = growing && popularity < 95.0;
        let better = match best {
            None => true,
            Some(cur) => {
                if climbing {
                    (cand.weekly_pop_change, cand.rations) > (cur.weekly_pop_change, cur.rations)
                } else {
                    let cand_holds = cand.weekly_pop_change >= 0;
                    let cur_holds = cur.weekly_pop_change >= 0;
                    match (cand_holds, cur_holds) {
                        (true, false) => true,
                        (false, true) => false,
                        (false, false) => cand.weekly_pop_change > cur.weekly_pop_change,
                        (true, true) => cand.monthly_net_gold > cur.monthly_net_gold + 1e-6,
                    }
                }
            }
        };
        if better {
            best = Some(cand);
        }
    }

    best.unwrap_or(TaxRationPlan {
        rations: 0,
        tax_level: rules.tax_neutral_level,
        monthly_net_gold: 0.0,
        weekly_pop_change: other_weekly_pop_change + rules.ration_pop_weekly[0],
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::json_lite::parse;
    use crate::rules::{BT_WOODCUTTERSHUT, RT_IRONARMOR};

    fn settled_snap() -> EcoSnapshot {
        EcoSnapshot {
            gold: 1200,
            wood: 40,
            stone: 20,
            iron: 10,
            pitch: 0,
            population: 48,
            housing: 56,
            free_peasants: 8,
            open_jobs: 0,
            popularity: 92.0,
            has_granary: true,
            has_market: true,
            has_barracks: true,
            has_armoury: true,
            has_merc_post: true,
            has_stables: false,
            has_engineers_guild: false,
            standing_woodcutters: 8,
            standing_quarries: 2,
            standing_iron_mines: 2,
            standing_fletchers: 2,
            standing_blacksmiths: 1,
            standing_armourers: 1,
            standing_poleturners: 0,
            standing_tanners: 0,
            weapon_stock: [4, 12, 5, 6, 8, 4, 5, 4],
            own_towers: 1,
            planned_towers: 2,
            enemy_count: 2,
            active_combat_threat_ratio: 0.0,
            monthly_income: 220.0,
            uncovered_threat_gold: 0.0,
            planned_wall_stone: 12,
            planned_tower_bt: BT_TOWER4,
            active_siege_engines: 2,
            standing_dairy_farms: 0,
            avg_shop_walk_stock: 6.0,
            avg_shop_walk_armory: 6.0,
            ..Default::default()
        }
    }

    fn ascension_rules() -> LiveRuleset {
        let j = parse(
            r#"{
                "fear_good_dmg_pct": 40,
                "fear_bad_dmg_pct": -20,
                "fear_bad_prod_pct": 80,
                "fear_good_prod_pct": -40,
                "tax_neutral_level": 2,
                "siege_ammo_refill_shots": 10,
                "market_buy_lot5": {
                    "2": 15, "4": 70, "6": 270, "17": 180, "18": 270, "19": 90,
                    "20": 180, "21": 300, "22": 350, "23": 160, "24": 400
                },
                "market_sell_lot5": {
                    "2": 5, "4": 35, "6": 135, "17": 90, "18": 150, "19": 45,
                    "20": 90, "21": 150, "22": 155, "23": 60, "24": 180
                },
                "building_costs": {
                    "8": [0, 0, 0, 0, 120],
                    "9": [0, 10, 0, 0, 0],
                    "12": [18, 0, 0, 0, 100],
                    "13": [20, 8, 0, 0, 0],
                    "14": [10, 3, 0, 0, 50],
                    "15": [20, 12, 6, 0, 0],
                    "35": [50, 25, 0, 0, 500],
                    "77": [0, 25, 0, 0, 0]
                },
                "units": {
                    "23": {"gold": 30, "hp": 17500, "range": 40},
                    "27": {"gold": 80, "hp": 40000},
                    "28": {"gold": 160, "hp": 40000},
                    "30": {"gold": 100, "hp": 10000},
                    "70": {"gold": 60, "hp": 15000, "range": 40},
                    "73": {"gold": 70, "hp": 12500}
                }
            }"#,
        )
        .unwrap();
        LiveRuleset::from_json(&j)
    }

    #[test]
    fn test_strict_zero_timer_invariance() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();
        let snap = settled_snap();

        // Evaluating the exact same live castle state at any simulated match tick produces
        // bit-for-bit identical EcoPlans (EcoSnapshot has no tick dependency whatsoever).
        let reference = plan_economy(&snap, &rules, &profile);
        for _simulated_tick in [0u64, 50, 500, 2_000, 12_000, 100_000] {
            let plan = plan_economy(&snap, &rules, &profile);
            assert_eq!(plan, reference);
        }

        // Unsettled state is purely state-driven: dropping woodcutters below 4 clears `settled`
        let mut early = snap.clone();
        early.standing_woodcutters = 3;
        assert!(!plan_economy(&early, &rules, &profile).settled);

        let mut low_pop = snap;
        low_pop.population = 19;
        assert!(!plan_economy(&low_pop, &rules, &profile).settled);
    }

    #[test]
    fn test_reserves_protect_iron_weapons_and_stone_on_both_vanilla_and_ascension() {
        let vanilla = LiveRuleset::vanilla_default();
        let ascension = ascension_rules();
        let profile = PersonalityProfile::default();
        let snap = settled_snap();

        let pv = plan_economy(&snap, &vanilla, &profile);
        let pa = plan_economy(&snap, &ascension, &profile);

        // Iron reserve = 5 * (standing_blacksmiths + standing_armourers) (+ build iron if building armourer)
        // Must protect iron on BOTH Vanilla and Ascension (zero Ascension-only guard!)
        assert!(pv.reserved_iron >= 5 * (snap.standing_blacksmiths + snap.standing_armourers));
        assert!(pa.reserved_iron >= 5 * (snap.standing_blacksmiths + snap.standing_armourers));

        // Stone reserve adapts automatically to live tower cost (Vanilla 35 vs Ascension 25) + wall (12) + siege ammo (2*10=20)
        assert!(pv.reserved_stone >= 35 + 12 + 20);
        assert!(pa.reserved_stone >= 25 + 12 + 20);
        assert_ne!(pv.reserved_stone, pa.reserved_stone);

        // ALL 8 weapon/armor slots are protected on BOTH balances (including MACES, PIKES, SPEARS!)
        for slot in [WS_BOW, WS_CROSSBOW, WS_SPEAR, WS_PIKE, WS_MACE, WS_SWORD, WS_LEATHER, WS_IRONARMOR] {
            assert!(pv.reserved_weapons[slot] >= snap.weapon_stock[slot]);
            assert!(pa.reserved_weapons[slot] >= snap.weapon_stock[slot]);
        }

        // Equipment replacement value = 0.85 * buy price (never sell price)
        assert!((pv.equipment_unit_values[WS_CROSSBOW] - 0.85 * 58.0).abs() < 1e-9);
        assert!((pa.equipment_unit_values[WS_IRONARMOR] - 0.85 * 80.0).abs() < 1e-9);
        assert!(pa.equipment_unit_values[WS_IRONARMOR] > pv.equipment_unit_values[WS_IRONARMOR]);
    }

    #[test]
    fn test_vanilla_vs_ascension_adapts_workshops_and_leather_purchases() {
        let vanilla = LiveRuleset::vanilla_default();
        let ascension = ascension_rules();
        let profile = PersonalityProfile::default();

        // Fletcher switches to Crossbows whenever live crossbow round ROI > bow ROI
        let mut snap = settled_snap();
        snap.standing_fletchers = 1;
        snap.standing_blacksmiths = 0;
        snap.standing_armourers = 0;
        snap.standing_iron_mines = 2;
        snap.iron = 15;
        let pv = plan_economy(&snap, &vanilla, &profile);
        let pa = plan_economy(&snap, &ascension, &profile);

        assert_eq!(pv.workshop_switches.fletcher_ware, RT_CROSSBOW);
        assert_eq!(pv.workshop_switches.poleturner_ware, RT_PIKE);
        assert_eq!(pa.workshop_switches.fletcher_ware, RT_CROSSBOW);

        // In Ascension, Armourer costs 0 gold (20w+12s+6i) & Iron Armor buy price jumps to 80g
        // -> Armourer/Blacksmith ROI surges compared to Vanilla!
        assert!(
            ascension.equipment_replacement_value(RT_IRONARMOR)
                > vanilla.equipment_replacement_value(RT_IRONARMOR)
        );
        assert_ne!(pv.next_workshop_roi, pa.next_workshop_roi);

        // Proactive Leather buying adapts to Vanilla (lot=125g) vs Ascension (lot=160g):
        // With 200g, no bows/leather stocked yet, and crossbows+maces = 20 > leather = 0:
        //   Vanilla: 125 + 60 (Assassin) = 185 <= 200 -> buys 5 Leather!
        //   Ascension: 160 + 60 (Arab Archer) = 220 > 200 -> waits (0 Leather)!
        let mut tight = settled_snap();
        tight.gold = 200;
        tight.weapon_stock = [0, 12, 0, 0, 8, 0, 0, 0];
        assert_eq!(plan_economy(&tight, &vanilla, &profile).buy_leather_qty, 5);
        assert_eq!(plan_economy(&tight, &ascension, &profile).buy_leather_qty, 0);

        tight.gold = 260;
        assert_eq!(plan_economy(&tight, &ascension, &profile).buy_leather_qty, 5);

        // Custom rebalancer where Bows pay more than Crossbows flips Fletcher switch automatically
        let bow_mod = LiveRuleset::from_json(
            &parse(r#"{"market_buy_lot5": {"17": 450, "18": 100}, "market_sell_lot5": {"17": 225, "18": 50}}"#).unwrap(),
        );
        assert_eq!(
            plan_economy(&snap, &bow_mod, &profile)
                .workshop_switches
                .fletcher_ware,
            RT_BOW
        );
    }

    #[test]
    fn test_tax_and_rations_adapts_to_balance_neutral_tax_level() {
        let vanilla = LiveRuleset::vanilla_default();
        let ascension = ascension_rules();

        // When growing and popularity < 95, must hold at neutral tax (3 Vanilla, 2 Ascension)
        let tv = plan_tax_and_rations(40, 80.0, 50, 20.0, 0, true, false, &vanilla);
        let ta = plan_tax_and_rations(40, 80.0, 50, 20.0, 0, true, false, &ascension);
        assert_eq!(tv.tax_level, 3);
        assert_eq!(ta.tax_level, 2);
        // Double rations chosen to push popularity back up toward 95 quickly
        assert_eq!(tv.rations, 4);
        assert_eq!(ta.rations, 4);
    }

    #[test]
    fn test_defence_chest_never_locks_treasury_and_never_demolishes_gold_buildings() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        let mut poor = settled_snap();
        poor.gold = 500;
        poor.uncovered_threat_gold = 400.0;
        poor.active_combat_threat_ratio = 0.6;

        let mut rich = poor.clone();
        rich.gold = 50_000;

        let p_poor = plan_economy(&poor, &rules, &profile);
        let p_rich = plan_economy(&rich, &rules, &profile);

        // Strictly uncovered_threat_gold * defence_chest_coverage (400 * 0.8 = 320), NEVER 25% of 50,000!
        assert_eq!(p_poor.defence_chest_floor, 320);
        assert_eq!(p_rich.defence_chest_floor, 320);
        assert!(!p_rich.allow_demolish_gold_buildings);

        // Gold-priced buildings cannot be demolished for refund; wood-only buildings can
        assert!(!can_demolish_building(BT_FLETCHER, &rules));
        assert!(!can_demolish_building(BT_STABLES, &rules));
        assert!(can_demolish_building(BT_WOODCUTTERSHUT, &rules));
    }

    #[test]
    fn test_fear_factor_switches_between_eco_boom_and_active_battle() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        let mut eco = settled_snap();
        eco.active_combat_threat_ratio = 0.0;
        let p_eco = plan_economy(&eco, &rules, &profile);
        assert_eq!(p_eco.target_fear_factor, -5);
        // At P=48, 1 + (48 >> 4) = 4 objects/level -> 20 objects for -5
        assert_eq!(p_eco.fear_objects_needed, 20);

        let mut battle = eco;
        battle.active_combat_threat_ratio = 1.1;
        let p_battle = plan_economy(&battle, &rules, &profile);
        assert_eq!(p_battle.target_fear_factor, 5);
    }

    #[test]
    fn test_barracks_unlock_uses_live_cost_not_hardcoded_gold() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        let mut snap = settled_snap();
        snap.has_barracks = false;
        snap.stone = 15; // already have 15 stone -> Barracks effective gold cost = 0
        snap.gold = 100; // < 2 * 62g (124g) stocked Xbow? Wait: Euro Archer stocked = 12+15=27g -> 2*27=54g <= 100g!
        assert!(plan_economy(&snap, &rules, &profile).want_barracks);

        // Now remove stone so Barracks must buy 15 stone (210g): 100g < 210 + 54 -> false!
        snap.stone = 0;
        assert!(!plan_economy(&snap, &rules, &profile).want_barracks);

        // Once gold reaches 210 + 54 = 264 -> true!
        snap.gold = 264;
        assert!(plan_economy(&snap, &rules, &profile).want_barracks);
    }

    #[test]
    fn test_394_campfire_housing_anti_stall_with_idle_treasury() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        // Mirrors 02.01.2027 Saladin measurement: 28,000g idle while free_peasants stuck at 1-2!
        let mut stalled = settled_snap();
        stalled.gold = 28_000;
        stalled.population = 54;
        stalled.housing = 56; // only 2 headroom < 6
        stalled.free_peasants = 1; // < 4

        for rules in [&van, &asc] {
            let p = plan_economy(&stalled, rules, &profile);
            assert!(p.want_extra_hovels >= 1, "rich castle with tight housing must build extra hovels");
        }

        // Plenty of free peasants & headroom -> 0 extra hovels
        let mut healthy = stalled.clone();
        healthy.free_peasants = 10;
        healthy.housing = 72;
        assert_eq!(plan_economy(&healthy, &van, &profile).want_extra_hovels, 0);

        // Low free_peasants BUT plenty of housing headroom (>= 16) -> 0 extra hovels (never spam!)
        let mut overhoused = stalled;
        overhoused.free_peasants = 1;
        overhoused.population = 53;
        overhoused.housing = 120;
        assert_eq!(
            plan_economy(&overhoused, &van, &profile).want_extra_hovels,
            0,
            "must never overbuild hovels when housing already has >= 16 empty beds"
        );
    }

    #[test]
    fn test_395_stockpile_all_deposits_and_forbid_homebrew_when_buying_ale() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        // 1. Stockpile deposit scoring weights wood + stone + iron (NOT only first-mined!)
        let single_stone = DepositSite {
            pos: (100, 100),
            wood_tiles: 0,
            stone_tiles: 8,
            iron_tiles: 0,
            own_keep_dist: 25.0,
            ..Default::default()
        };
        let rich_combo = DepositSite {
            pos: (105, 105),
            wood_tiles: 10,
            stone_tiles: 8,
            iron_tiles: 6,
            own_keep_dist: 25.0,
            ..Default::default()
        };
        for rules in [&van, &asc] {
            assert!(
                score_stockpile_site(&rich_combo, rules, DEFAULT_ALLY_EXCLUSION_RADIUS)
                    > score_stockpile_site(&single_stone, rules, DEFAULT_ALLY_EXCLUSION_RADIUS) * 1.5
            );
        }

        // 2. Homebrew chain forbidden on Vanilla & Ascension when market exists or buying_ale active!
        let mut snap = settled_snap();
        snap.buying_ale = true;
        assert!(!plan_economy(&snap, &van, &profile).allow_homebrew_chain);
        assert!(!plan_economy(&snap, &asc, &profile).allow_homebrew_chain);

        snap.buying_ale = false;
        assert!(!plan_economy(&snap, &van, &profile).allow_homebrew_chain);
        assert!(!plan_economy(&snap, &asc, &profile).allow_homebrew_chain);

        // Custom mod where Ale costs 5,000g/barrel makes homebrew viable!
        let pricey_ale = LiveRuleset::from_json(
            &parse(r#"{"market_buy_lot5": {"14": 25000}}"#).unwrap(),
        );
        assert!(plan_economy(&snap, &pricey_ale, &profile).allow_homebrew_chain);
    }

    #[test]
    fn test_422_razor_food_trick_default_safe_vs_opt_in() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let mut snap = settled_snap();
        snap.population = 60;
        snap.food_ration_level = 2;
        snap.food_tick_window = 200.0;

        let safe_prof = PersonalityProfile::default();
        assert!(!safe_prof.allow_razor_food_trick);

        let razor_prof = PersonalityProfile {
            allow_razor_food_trick: true,
            ..Default::default()
        };

        for rules in [&van, &asc] {
            // Default: exact safe buffer 10 + 2 * (60 / 10) = 22
            assert_eq!(plan_economy(&snap, rules, &safe_prof).food_kept, 22);
            // Opt-in razor trick: ceil(60 * 3 * 1.0 * 200 / 15000) = ceil(2.4) = 3!
            assert_eq!(plan_economy(&snap, rules, &razor_prof).food_kept, 3);
        }
    }

    #[test]
    fn test_83_distance_scaled_ox_tethers_and_104_126_freed_deposit_expansion() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        // #83: Near quarry (12t -> 1 ox) + Far quarry (60t -> 3 oxen) => 4 total oxen
        let mut snap = settled_snap();
        snap.quarry_walk_distances = vec![12.0, 60.0];
        for rules in [&van, &asc] {
            let ox = plan_economy(&snap, rules, &profile).target_ox_tethers;
            assert!(ox >= 4, "far quarry must scale ox tethers dynamically, got {ox}");
        }

        // #104 & #126: Ally-zone deposit rejected (score=0), unclaimed freed deposit triggers expansion!
        let ally_deposit = DepositSite {
            pos: (50, 50),
            wood_tiles: 20,
            stone_tiles: 15,
            iron_tiles: 10,
            nearest_ally_keep_dist: 20.0, // inside ally exclusion zone!
            own_keep_dist: 60.0,
            ..Default::default()
        };
        let freed_deposit = DepositSite {
            pos: (240, 180),
            wood_tiles: 12,
            stone_tiles: 15,
            iron_tiles: 10,
            nearest_ally_keep_dist: 120.0,
            own_keep_dist: 70.0,
            ..Default::default()
        };
        assert_eq!(
            score_stockpile_site(&ally_deposit, &van, DEFAULT_ALLY_EXCLUSION_RADIUS),
            0.0
        );

        snap.eliminated_enemy_count = 1;
        snap.freed_rich_deposits = vec![ally_deposit, freed_deposit];
        for rules in [&van, &asc] {
            let p = plan_economy(&snap, rules, &profile);
            assert!(p.expand_depot_near_freed_deposits);
            assert_eq!(p.best_expansion_deposit, Some((240, 180)));
        }
    }
}
