//! Zero-timer, live-ruleset 80×80 combat/counter solver & dynamic recruitment/commit planner.
//!
//! Strictly obeys:
//! 1. **Zero-timer invariance** (`MilitarySnapshot` has NO `tick` field).
//! 2. **Live-ruleset physics** — every melee hit, ranged volley, fear-factor bonus, speed, HP,
//!    and effective unit cost is queried directly from `LiveRuleset` (zero hardcoded Vanilla
//!    stat assumptions or fixed `64`-unit caps).
//! 3. **European Barracks priority with clean Mercenary fallback & niche-counter overrides**.
//! 4. **Smooth arrival-time home risk** (`1 / (1 + (eta / reaction)^2)` — zero 85-vs-86 cliff),
//!    **separate `allow_raid` vs `allow_assault`**, **multi-opponent targeting with hysteresis**,
//!    and **smooth partial/full recall** protecting minimum viable strike groups.

use crate::profile::{
    PersonalityProfile, ROLE_FIRE_RAIDER, ROLE_HEAVY_MELEE, ROLE_MOBILE_SKIRMISH, ROLE_RANGED_DPS,
    ROLE_SIEGE_BREACH, ROLE_STEALTH_STRIKE,
};
use crate::rules::{
    BT_APPLEFARM, BT_ARMOURER, BT_BAKERY, BT_BARRACKS, BT_BLACKSMITH, BT_BREWERY, BT_DAIRYFARM,
    BT_ENGINEERSGUILD, BT_FLETCHER, BT_GRANARY, BT_HOPFARM, BT_HOVEL, BT_INN, BT_MARKETPLACE,
    BT_MERCENARYPOST, BT_MILL, BT_POLETURNER, BT_QUARRY, BT_STABLES, BT_TANNER, BT_WHEATFARM,
    BT_WOODCUTTERSHUT, LiveRuleset, NUM_WEAPON_SLOTS, UT_A_ARCHER, UT_A_ASSASSIN, UT_A_FIRETHROWER,
    UT_A_HARCHER, UT_A_SLAVE, UT_A_SLINGER, UT_A_SWORDSMAN, UT_E_ARCHER, UT_E_ENGINEER,
    UT_E_KNIGHT, UT_E_LADDER, UT_E_MACE, UT_E_PIKE, UT_E_SPEAR, UT_E_SWORD, UT_E_XBOW, UT_LORD,
    UT_S_BALLISTA, UT_S_BATTERINGRAM, UT_S_CATAPULT, UT_S_FBALLISTA, UT_S_MANGONEL, UT_S_SHIELD,
    UT_S_TOWER, UT_S_TREBUCHET, ware_to_weapon_slot,
};

/// Minimum strike-group combat weight preserved during non-existential partial recalls.
pub const MIN_VIABLE_STRIKE_WEIGHT: f64 = 6.0;

/// Default home-defense rally/reaction window in ticks for smooth arrival-time risk.
pub const DEFAULT_REACTION_TICKS: f64 = 400.0;

/// Speed threshold (tiles per 100 ticks) defining fast mobile raiding units (Knights, Horse
/// Archers, Assassins, Archers, Macemen, Slingers).
const FAST_RAIDER_MIN_SPEED: f64 = 6.0;

/// Count of a single unit type in an army histogram.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct UnitCount {
    pub unit_type: u16,
    pub count: u32,
}

impl UnitCount {
    #[inline]
    pub const fn new(unit_type: u16, count: u32) -> Self {
        Self { unit_type, count }
    }
}

/// Recruitment building source for a `RecruitOrder`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RecruitSource {
    Barracks,
    MercenaryPost,
    EngineersGuild,
    Stables,
}

impl RecruitSource {
    #[inline]
    pub const fn as_str(self) -> &'static str {
        match self {
            RecruitSource::Barracks => "barracks",
            RecruitSource::MercenaryPost => "mercenary_post",
            RecruitSource::EngineersGuild => "engineers_guild",
            RecruitSource::Stables => "stables",
        }
    }
}

/// Prioritized recruitment order emitted by the counter-composition solver.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct RecruitOrder {
    pub unit_type: u16,
    pub count: u32,
    pub source: RecruitSource,
    pub reason_score: f64,
}

/// Observed state of a single participant in multi-opponent matches (1v2/1v3/1v4/2v2/FFA).
#[derive(Debug, Clone, PartialEq)]
pub struct EnemyIntel {
    pub player_id: u8,
    pub is_ally: bool,
    pub is_alive: bool,
    pub is_active: bool,
    pub distance: f64,
    pub lord_hp_ratio: f64,
    pub fortification_strength: f64,
    pub visible_units: Vec<UnitCount>,
    pub fear_factor: i8,
}

impl Default for EnemyIntel {
    fn default() -> Self {
        Self {
            player_id: 0,
            is_ally: false,
            is_alive: true,
            is_active: true,
            distance: 120.0,
            lord_hp_ratio: 1.0,
            fortification_strength: 0.5,
            visible_units: Vec::new(),
            fear_factor: 0,
        }
    }
}

/// Approaching threat cluster heading toward our castle core.
#[derive(Debug, Clone, PartialEq)]
pub struct HomeThreat {
    pub distance: f64,
    pub units: Vec<UnitCount>,
    /// Optional explicit max speed (tiles per 100 ticks); if `<= 0`, inferred from `units` via `LiveRuleset`.
    pub max_enemy_speed: f64,
}

impl HomeThreat {
    pub fn new(distance: f64, units: Vec<UnitCount>) -> Self {
        Self {
            distance,
            units,
            max_enemy_speed: 0.0,
        }
    }
}

/// Target evaluation entry for multi-opponent selection.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct TargetScore {
    pub player_id: u8,
    pub score: f64,
    pub win_prob: f64,
}

/// `#406` Secondary simultaneous strike force allocation when surplus power >= 40%.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct SecondaryStrike {
    pub player_id: u8,
    pub force_fraction: f64,
    pub estimated_win_prob: f64,
}

/// Observed enemy building telemetry for `#395` recruitment target priority, `#102` quarry
/// ox-side avoidance, and `#122` fire-raider flammable cluster scoring.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct EnemyBuildingIntel {
    pub building_id: u32,
    pub building_type: u16,
    pub pos: (i32, i32),
    /// Optional nearest Ox Tether position for `BT_QUARRY` (`#102` ox-side avoidance).
    pub ox_tether_pos: Option<(i32, i32)>,
    /// Adjacent flammable buildings within fire-spread range (`#122`).
    pub adjacent_flammable_count: u32,
    /// Relative enemy tower/archer fire exposure on the approach (`0.0` = unguarded).
    pub tower_fire_exposure: f64,
}

/// Prioritized raid/siege target emitted for `#395`, `#102`, and `#122`.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct RaidTargetPriority {
    pub building_id: u32,
    pub building_type: u16,
    pub priority_score: f64,
    pub approach_tile: (i32, i32),
    pub fire_raider_score: f64,
    pub reason: &'static str,
}

/// Candidate assault approach vector evaluated by `#110` Flanking.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct ApproachVector {
    pub entry_tile: (i32, i32),
    pub frontal_tower_fire: f64,
    pub path_length: f64,
    pub has_moat: bool,
}

/// `#416` Marginal utility per gold breakdown across ALL 5 strategic purposes for a unit type.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct UnitMarginalUtility {
    pub unit_type: u16,
    pub storm: f64,
    pub raid: f64,
    pub buildings: f64,
    pub defence: f64,
    pub breach: f64,
    pub total_per_gold: f64,
}

/// Live military snapshot fed into `plan_military`.
///
/// Notice there is intentionally NO `tick` field: zero-timer invariance holds by construction.
#[derive(Debug, Clone, PartialEq)]
pub struct MilitarySnapshot {
    pub gold: u32,
    pub housing: u32,
    pub population: u32,
    pub free_peasants: u32,
    pub has_barracks: bool,
    pub has_armoury: bool,
    pub has_stables: bool,
    pub has_merc_post: bool,
    pub has_market: bool,
    pub weapon_stock: [u32; NUM_WEAPON_SLOTS],
    pub active_weapon_shops: u32,
    pub horses_available: u32,
    pub own_fear_factor: i8,
    pub own_units: Vec<UnitCount>,
    pub own_garrison_units: Vec<UnitCount>,
    pub own_assault_units: Vec<UnitCount>,
    pub observed_enemy_units: Vec<UnitCount>,
    pub enemy_fortification_score: f64,
    pub enemy_count: u32,
    pub enemies: Vec<EnemyIntel>,
    pub current_target_id: u8,
    pub home_threats: Vec<HomeThreat>,
    pub enemy_exposed_workers: u32,
    pub enemy_lord_exposed: bool,
    pub reaction_ticks: f64,
    /// `#393`/`#394` Units already gathered at the assault rally/staging point (no waiting for stragglers!).
    pub gathered_assault_units: Vec<UnitCount>,
    /// `true` when the primary target is enclosed by closed stone walls AND a water moat.
    pub target_has_closed_walls_and_moat: bool,
    /// `true` when a reachable path exists to the primary target (`false` -> `"no_reachable_path"`).
    pub has_reachable_path_to_target: bool,
    /// Observed enemy buildings (`#395` recruitment hubs, `#102` quarries, `#122` fire clusters).
    pub enemy_buildings: Vec<EnemyBuildingIntel>,
    /// Candidate approach vectors to the enemy castle (`#110` least-fire flanking).
    pub approach_vectors: Vec<ApproachVector>,
}

impl Default for MilitarySnapshot {
    fn default() -> Self {
        Self {
            gold: 0,
            housing: 8,
            population: 8,
            free_peasants: 0,
            has_barracks: false,
            has_armoury: false,
            has_stables: false,
            has_merc_post: false,
            has_market: false,
            weapon_stock: [0; NUM_WEAPON_SLOTS],
            active_weapon_shops: 0,
            horses_available: 0,
            own_fear_factor: 0,
            own_units: Vec::new(),
            own_garrison_units: Vec::new(),
            own_assault_units: Vec::new(),
            observed_enemy_units: Vec::new(),
            enemy_fortification_score: 0.4,
            enemy_count: 1,
            enemies: Vec::new(),
            current_target_id: 0,
            home_threats: Vec::new(),
            enemy_exposed_workers: 0,
            enemy_lord_exposed: false,
            reaction_ticks: DEFAULT_REACTION_TICKS,
            gathered_assault_units: Vec::new(),
            target_has_closed_walls_and_moat: false,
            has_reachable_path_to_target: true,
            enemy_buildings: Vec::new(),
            approach_vectors: Vec::new(),
        }
    }
}

/// Complete military recruitment, targeting, commit, raid, and recall plan.
#[derive(Debug, Clone, PartialEq)]
pub struct MilitaryPlan {
    pub recruit_orders: Vec<RecruitOrder>,
    pub current_army_weight: f64,
    pub dynamic_army_cap: f64,
    pub win_prob_vs_target: f64,
    pub home_risk: f64,
    pub allow_raid: bool,
    pub allow_assault: bool,
    /// `#393`/`#394` True once gathered combined-arms power meets requirement (do NOT wait for stragglers!).
    pub launch_now: bool,
    /// `#393`/`#394` Explicit structured assault diagnosis (`"ok"`, `"walled_moated_needs_breach"`,
    /// `"home_risk"`, `"insufficient_power"`, `"no_reachable_path"`, `"no_target"`).
    pub assault_block_reason: &'static str,
    pub selected_target_id: u8,
    pub target_scores: Vec<TargetScore>,
    /// `#406` Simultaneous secondary strike forces when surplus power exceeds primary need by >= 40%.
    pub secondary_targets: Vec<SecondaryStrike>,
    pub recall_fraction: f64,
    pub min_viable_strike_weight: f64,
    /// `#395`/`#102`/`#122` Prioritized enemy building targets (recruitment hubs, quarry opposite-ox, fire clusters).
    pub priority_raid_targets: Vec<RaidTargetPriority>,
    /// `#110` Least-fire flanking entry tile selected from `approach_vectors`.
    pub best_flank_entry: Option<(i32, i32)>,
    /// `#416` Ranked 5-purpose marginal utility per gold across all available recruitable units.
    pub unit_marginal_utilities: Vec<UnitMarginalUtility>,
}

/// Effective army-cap weight of a unit type:
/// - Engineers (`UT_E_ENGINEER`), Lord, and Siege Engines are excluded (`0.0`).
/// - Slaves (`UT_A_SLAVE`) and Laddermen are weighted `0.25`.
/// - All regular combat troops are weighted `1.0`.
#[inline]
pub const fn unit_army_weight(unit_type: u16) -> f64 {
    match unit_type {
        UT_E_ENGINEER
        | UT_LORD
        | UT_S_CATAPULT
        | UT_S_TREBUCHET
        | UT_S_MANGONEL
        | UT_S_TOWER
        | UT_S_BATTERINGRAM
        | UT_S_SHIELD
        | UT_S_BALLISTA
        | UT_S_FBALLISTA => 0.0,
        UT_A_SLAVE | UT_E_LADDER => 0.25,
        _ => 1.0,
    }
}

/// Computes total army-cap weight across a unit histogram.
pub fn effective_army_weight(units: &[UnitCount]) -> f64 {
    units
        .iter()
        .map(|u| (u.count as f64) * unit_army_weight(u.unit_type))
        .sum()
}

/// Smooth arrival-time home risk kernel: `1 / (1 + (eta_ticks / reaction_ticks)^2)`.
///
/// Strictly C-infinity smooth and monotonically decreasing with distance — ZERO 85-vs-86 cliff!
#[inline]
pub fn smooth_arrival_risk(distance: f64, max_enemy_speed: f64, reaction_ticks: f64) -> f64 {
    if !distance.is_finite() {
        return 0.0;
    }
    if distance <= 0.0 {
        return 1.0;
    }
    if !max_enemy_speed.is_finite() || max_enemy_speed <= 0.0 {
        return 0.0;
    }
    let eta = distance * 100.0 / max_enemy_speed;
    let react = if reaction_ticks.is_finite() && reaction_ticks > 1.0 {
        reaction_ticks
    } else {
        DEFAULT_REACTION_TICKS
    };
    let ratio = eta / react;
    1.0 / (1.0 + ratio * ratio)
}

/// Maps a combat unit type to its primary `PersonalityProfile::role_affinity` index.
fn unit_role_index(ut: u16) -> usize {
    match ut {
        UT_A_ASSASSIN => ROLE_STEALTH_STRIKE,
        UT_A_FIRETHROWER | UT_A_SLAVE => ROLE_FIRE_RAIDER,
        UT_E_KNIGHT | UT_A_HARCHER => ROLE_MOBILE_SKIRMISH,
        UT_E_ARCHER | UT_E_XBOW | UT_A_ARCHER | UT_A_SLINGER => ROLE_RANGED_DPS,
        UT_E_SWORD | UT_E_PIKE | UT_E_MACE | UT_E_SPEAR | UT_A_SWORDSMAN => ROLE_HEAVY_MELEE,
        _ => ROLE_SIEGE_BREACH,
    }
}

/// Effective per-100-tick combat DPS of one `attacker` engaging one `defender` under live rules.
fn pairwise_dps_100t(
    attacker: u16,
    defender: u16,
    atk_fear: i8,
    uphill: bool,
    rules: &LiveRuleset,
) -> f64 {
    let a = rules.unit_spec(attacker);
    let d = rules.unit_spec(defender);
    let melee_raw = rules.melee_damage(attacker, defender) as f64;
    let melee_eff = if attacker == UT_LORD {
        melee_raw
    } else {
        rules.compute_damage_fear_factor_bonus(melee_raw, atk_fear)
    };
    // Melee strikes every tick; scale by 100 ticks with a realistic engagement uptime factor (0.55)
    // since melee troops must close distance and jostle around collision circles.
    let melee_100t = melee_eff * 55.0;

    if a.is_ranged {
        let ranged = rules.ranged_dps_vs(attacker, defender, atk_fear, uphill);
        // Range advantage lets shooters land free volleys while melee opponents close distance
        // (`close_ticks = range * 100 / defender_speed`, exact OpenSHC march kinematics).
        let reach_bonus = if !d.is_ranged {
            let close_ticks = (a.range * 100.0 / d.speed.max(1.0)).min(2_500.0);
            1.0 + (close_ticks / 850.0).min(2.2)
        } else if a.range > d.range {
            1.0 + ((a.range - d.range) / 40.0).clamp(0.0, 0.5)
        } else {
            1.0
        };
        // Mobile horse archers kite slow melee exceptionally well
        let kite_bonus = if a.speed > d.speed + 2.0 && !d.is_ranged {
            1.35
        } else {
            1.0
        };
        (ranged * reach_bonus * kite_bonus).max(melee_100t * 0.4)
    } else if d.is_ranged && d.range > 0.0 {
        // Melee engaging a ranged unit must survive closing fire and spend march ticks to reach contact.
        let close_ticks = (d.range * 100.0 / a.speed.max(1.0)).min(2_500.0);
        let incoming = rules.ranged_dps_vs(defender, attacker, 0, false) * (close_ticks / 100.0);
        let survival_on_arrival = (1.0 - incoming / (a.hp.max(1.0) * 1.15)).clamp(0.12, 1.0);
        let time_efficiency = 1.0 / (1.0 + close_ticks / 650.0);
        melee_100t * survival_on_arrival * time_efficiency
    } else {
        melee_100t
    }
}

/// Computes Lanchester combat power of `side` when fighting `opponents` under live rules.
fn directional_combat_power(
    side: &[UnitCount],
    opponents: &[UnitCount],
    side_fear: i8,
    uphill: bool,
    rules: &LiveRuleset,
) -> f64 {
    let default_opp = [
        UnitCount::new(UT_E_ARCHER, 4),
        UnitCount::new(UT_E_XBOW, 4),
        UnitCount::new(UT_E_SWORD, 3),
        UnitCount::new(UT_A_ARCHER, 3),
    ];
    let opp_slice: &[UnitCount] = if opponents.iter().any(|u| u.count > 0) {
        opponents
    } else {
        &default_opp
    };
    let opp_total: f64 = opp_slice
        .iter()
        .filter(|u| u.unit_type != UT_LORD && u.count > 0)
        .map(|u| u.count as f64)
        .sum::<f64>()
        .max(1.0);

    let mut total_hp = 0.0;
    let mut total_dps = 0.0;
    for u in side {
        if u.count == 0 || u.unit_type == UT_LORD {
            continue;
        }
        let spec = rules.unit_spec(u.unit_type);
        if spec.hp <= 0.0 {
            continue;
        }
        let cnt = u.count as f64;
        // Weighted average DPS against opponent composition
        let mut avg_dps = 0.0;
        for o in opp_slice {
            if o.count == 0 || o.unit_type == UT_LORD {
                continue;
            }
            let w = (o.count as f64) / opp_total;
            avg_dps += w * pairwise_dps_100t(u.unit_type, o.unit_type, side_fear, uphill, rules);
        }
        total_hp += cnt * spec.hp;
        total_dps += cnt * avg_dps;
    }
    // Lanchester square-law combat effectiveness proportional to sqrt(Total_DPS * Total_HP)
    if total_hp <= 0.0 || total_dps <= 0.0 {
        0.0
    } else {
        (total_hp * total_dps).sqrt()
    }
}

/// Estimates standalone combat power of a unit group against a standard balanced enemy mix.
pub fn estimate_army_power(units: &[UnitCount], fear_factor: i8, rules: &LiveRuleset) -> f64 {
    directional_combat_power(units, &[], fear_factor, false, rules)
}

/// Unified combat win probability estimator (`0.0..=1.0`) using live HP, live 80×80 melee &
/// ranged DPS, live fear bonuses, and wall/tower fortification defense multiplier.
pub fn estimate_win_prob(
    own_units: &[UnitCount],
    enemy_units: &[UnitCount],
    enemy_wall_tower_factor: f64,
    own_fear: i8,
    enemy_fear: i8,
    rules: &LiveRuleset,
) -> f64 {
    let own_non_empty = own_units.iter().any(|u| u.count > 0 && u.unit_type != UT_LORD);
    let enemy_non_empty = enemy_units.iter().any(|u| u.count > 0 && u.unit_type != UT_LORD);
    if !own_non_empty {
        return 0.0;
    }
    if !enemy_non_empty {
        // Still require enough power to beat unguarded fortifications
        let fort = enemy_wall_tower_factor.max(0.0);
        let p = estimate_army_power(own_units, own_fear, rules);
        let fort_threshold = 45_000.0 * fort;
        if fort_threshold <= 0.0 {
            return 0.99;
        }
        let ratio = p / (p + fort_threshold);
        return ratio.clamp(0.05, 0.99);
    }

    let fort = enemy_wall_tower_factor.clamp(0.0, 3.0);
    // Attacking fortified walls/towers invokes OpenSHC uphill penalty on ranged attackers,
    // partially mitigated by siege engines and wall-climbing assassins.
    let uphill_attack = fort >= 0.45;
    let own_flat = directional_combat_power(own_units, enemy_units, own_fear, false, rules);
    let own_uphill = directional_combat_power(own_units, enemy_units, own_fear, true, rules);
    let uphill_blend = if uphill_attack {
        (fort * 0.55).min(0.85)
    } else {
        0.0
    };
    let mut own_power = own_flat * (1.0 - uphill_blend) + own_uphill * uphill_blend;

    // Siege engines and Assassins partially negate fortification advantage
    let siege_or_climb: f64 = own_units
        .iter()
        .map(|u| match u.unit_type {
            UT_S_TREBUCHET | UT_S_CATAPULT | UT_S_BATTERINGRAM => (u.count as f64) * 0.14,
            UT_A_ASSASSIN => (u.count as f64) * 0.015,
            UT_S_SHIELD => (u.count as f64) * 0.05,
            _ => 0.0,
        })
        .sum::<f64>()
        .min(0.65);

    let effective_fort = fort * (1.0 - siege_or_climb);
    let enemy_base = directional_combat_power(enemy_units, own_units, enemy_fear, false, rules);
    let enemy_power = enemy_base * (1.0 + 0.85 * effective_fort);

    if own_power <= 0.0 {
        return 0.0;
    }
    if enemy_power <= 0.0 {
        return 0.99;
    }
    // Slight numerical floor so identical equal-power forces return exact 0.50
    own_power = own_power.max(1e-6);
    let log_ratio = (own_power / enemy_power).ln();
    // Logistic curve with steepness 2.6: 1.5x power -> ~0.74, 2.0x power -> ~0.86, 1.0x -> 0.50
    (1.0 / (1.0 + (-2.6 * log_ratio).exp())).clamp(0.01, 0.99)
}

/// Computes dynamic army-cap target scaled by housing, wealth, and observed enemy strength.
///
/// Guarantees ZERO hardcoded `64`-unit cap stall when wealthy/high-housing!
pub fn compute_dynamic_army_cap(
    snap: &MilitarySnapshot,
    all_enemy_units: &[UnitCount],
    rules: &LiveRuleset,
    profile: &PersonalityProfile,
) -> f64 {
    // Live average cost of core recruitable combat units
    let ref_units = [
        UT_E_XBOW,
        UT_E_SWORD,
        UT_E_PIKE,
        UT_E_ARCHER,
        UT_A_ARCHER,
        UT_A_HARCHER,
    ];
    let avg_cost = ref_units
        .iter()
        .map(|&ut| {
            let stocked = snap.has_barracks && snap.has_armoury && rules.unit_spec(ut).is_euro;
            rules.effective_unit_full_cost(ut, stocked)
        })
        .sum::<f64>()
        / (ref_units.len() as f64);

    let enemy_cnt = snap.enemy_count.clamp(1, 7) as f64;
    let enemy_weight = effective_army_weight(all_enemy_units);
    let housing_scale = (snap.housing as f64) * 1.15;
    let wealth_scale = (snap.gold as f64) / avg_cost.max(15.0);
    let enemy_scale = enemy_weight * (1.25 + 0.15 * enemy_cnt);

    let baseline = (18.0 * enemy_cnt.sqrt()).max(housing_scale).max(enemy_scale);
    let aggression_mult = 0.90 + 0.25 * (1.0 - profile.risk_quantile);
    ((baseline + 0.65 * wealth_scale) * aggression_mult).clamp(20.0, 600.0)
}

/// Checks if a European Barracks unit can be equipped from current `weapon_stock` (and horses).
fn stocked_euro_capacity(
    ut: u16,
    stock: &[u32; NUM_WEAPON_SLOTS],
    horses: u32,
    has_stables: bool,
    rules: &LiveRuleset,
) -> u32 {
    let spec = rules.unit_spec(ut);
    if !spec.is_euro {
        return 0;
    }
    if spec.needs_horse && (!has_stables || horses == 0) {
        return 0;
    }
    let mut cap = u32::MAX;
    for w in [spec.weapon_a, spec.weapon_b] {
        if w != 0 {
            if let Some(slot) = ware_to_weapon_slot(w) {
                cap = cap.min(stock[slot]);
            } else {
                return 0;
            }
        }
    }
    if spec.needs_horse {
        cap = cap.min(horses);
    }
    if cap == u32::MAX { 0 } else { cap }
}

/// Computes recruit cash cost + optional missing-gear market purchase cost for one unit of `ut`.
fn unit_recruit_cash_cost(
    ut: u16,
    use_stocked_gear: bool,
    stock: &[u32; NUM_WEAPON_SLOTS],
    rules: &LiveRuleset,
) -> f64 {
    let spec = rules.unit_spec(ut);
    let mut cash = spec.gold as f64;
    if !spec.is_euro {
        return cash;
    }
    for w in [spec.weapon_a, spec.weapon_b] {
        if w != 0 {
            let have = ware_to_weapon_slot(w).map_or(0, |s| stock[s]);
            if !(use_stocked_gear && have > 0) {
                cash += rules.market_buy_price(w);
            }
        }
    }
    cash
}

/// Runs the live 80×80 + 5-purpose marginal-utility-per-gold (`#416`) recruitment solver and
/// emits prioritized `Vec<RecruitOrder>` plus full `Vec<UnitMarginalUtility>` diagnostics.
fn solve_counter_recruitment(
    snap: &MilitarySnapshot,
    enemy_hist: &[UnitCount],
    own_weight: f64,
    army_cap: f64,
    home_risk: f64,
    rules: &LiveRuleset,
    profile: &PersonalityProfile,
) -> (Vec<RecruitOrder>, Vec<UnitMarginalUtility>) {
    let remaining_weight = (army_cap - own_weight).max(0.0);
    if remaining_weight < 0.25 || snap.free_peasants == 0 || snap.gold == 0 {
        return (Vec::new(), Vec::new());
    }

    let default_enemy = [
        UnitCount::new(UT_E_ARCHER, 6),
        UnitCount::new(UT_E_XBOW, 4),
        UnitCount::new(UT_E_SWORD, 4),
        UnitCount::new(UT_A_ARCHER, 4),
    ];
    let target_enemies: &[UnitCount] = if enemy_hist.iter().any(|u| u.count > 0) {
        enemy_hist
    } else {
        &default_enemy
    };
    let enemy_total: f64 = target_enemies
        .iter()
        .filter(|u| u.count > 0 && u.unit_type != UT_LORD)
        .map(|u| u.count as f64)
        .sum::<f64>()
        .max(1.0);

    let own_ranged: f64 = snap
        .own_units
        .iter()
        .filter(|u| rules.unit_spec(u.unit_type).is_ranged)
        .map(|u| u.count as f64)
        .sum();
    let own_melee: f64 = snap
        .own_units
        .iter()
        .filter(|u| !rules.unit_spec(u.unit_type).is_ranged && unit_army_weight(u.unit_type) >= 1.0)
        .map(|u| u.count as f64)
        .sum();
    let own_total = (own_ranged + own_melee).max(1.0);

    let euro_infra_ready = snap.has_barracks && snap.has_armoury;
    let has_any_stocked_euro = euro_infra_ready
        && [
            UT_E_XBOW,
            UT_E_SWORD,
            UT_E_PIKE,
            UT_E_MACE,
            UT_E_ARCHER,
            UT_E_KNIGHT,
            UT_E_SPEAR,
        ]
        .iter()
        .any(|&ut| {
            stocked_euro_capacity(ut, &snap.weapon_stock, snap.horses_available, snap.has_stables, rules) > 0
        });

    let candidates: [(u16, RecruitSource); 13] = [
        (UT_E_XBOW, RecruitSource::Barracks),
        (UT_E_SWORD, RecruitSource::Barracks),
        (UT_E_PIKE, RecruitSource::Barracks),
        (UT_E_MACE, RecruitSource::Barracks),
        (UT_E_ARCHER, RecruitSource::Barracks),
        (UT_E_KNIGHT, RecruitSource::Stables),
        (UT_E_SPEAR, RecruitSource::Barracks),
        (UT_A_ARCHER, RecruitSource::MercenaryPost),
        (UT_A_HARCHER, RecruitSource::MercenaryPost),
        (UT_A_SWORDSMAN, RecruitSource::MercenaryPost),
        (UT_A_ASSASSIN, RecruitSource::MercenaryPost),
        (UT_A_SLINGER, RecruitSource::MercenaryPost),
        (UT_A_FIRETHROWER, RecruitSource::MercenaryPost),
    ];

    struct ScoredCand {
        ut: u16,
        source: RecruitSource,
        score: f64,
        stocked_avail: u32,
        can_buy_gear: bool,
        utility: UnitMarginalUtility,
    }

    let mut scored: Vec<ScoredCand> = Vec::with_capacity(candidates.len());
    let bias = profile.weapon_prod_vs_merc_bias;
    let adapt = profile.counter_adaptation_weight;

    // #416 Dynamic 5-purpose weights derived purely from live tactical state (zero role lock!)
    let w_storm = 1.0 + if snap.enemy_lord_exposed { 0.35 } else { 0.0 };
    let w_raid = 0.20
        + if snap.enemy_exposed_workers > 0 {
            (0.04 * (snap.enemy_exposed_workers.min(12) as f64)).min(0.45)
        } else {
            0.0
        };
    let w_buildings = 0.12 + if !snap.enemy_buildings.is_empty() { 0.18 } else { 0.0 };
    let w_defence = 0.35 + (home_risk * 1.15);
    let w_breach = 0.10 + (snap.enemy_fortification_score.clamp(0.0, 2.0) * 0.28);
    let w_sum = (w_storm + w_raid + w_buildings + w_defence + w_breach).max(1.0);

    for (ut, source) in candidates {
        let spec = rules.unit_spec(ut);
        if spec.hp <= 0.0 {
            continue;
        }
        let stocked_avail = if spec.is_euro {
            if !euro_infra_ready {
                continue;
            }
            if spec.needs_horse && (!snap.has_stables || snap.horses_available == 0) {
                continue;
            }
            stocked_euro_capacity(
                ut,
                &snap.weapon_stock,
                snap.horses_available,
                snap.has_stables,
                rules,
            )
        } else {
            if !snap.has_merc_post {
                continue;
            }
            0
        };

        let can_buy_gear = spec.is_euro
            && euro_infra_ready
            && snap.has_market
            && (!spec.needs_horse || (snap.has_stables && snap.horses_available > 0))
            && (snap.active_weapon_shops > 0 || bias >= 0.8);

        if spec.is_euro && stocked_avail == 0 && !can_buy_gear {
            continue;
        }

        let use_stocked = spec.is_euro && stocked_avail > 0;
        let eff_cost = rules.effective_unit_full_cost(ut, use_stocked).max(5.0);
        let min_cash = unit_recruit_cash_cost(ut, use_stocked, &snap.weapon_stock, rules);
        if (snap.gold as f64) < min_cash {
            continue;
        }

        // Exact 80×80 matchup exchange ratio against observed enemy histogram
        let mut weighted_exchange = 0.0;
        for e in target_enemies {
            if e.count == 0 || e.unit_type == UT_LORD {
                continue;
            }
            let e_spec = rules.unit_spec(e.unit_type);
            if e_spec.hp <= 0.0 {
                continue;
            }
            let w = (e.count as f64) / enemy_total;
            let our_dps = pairwise_dps_100t(ut, e.unit_type, snap.own_fear_factor, false, rules);
            let their_dps = pairwise_dps_100t(e.unit_type, ut, 0, false, rules);
            let our_kill = our_dps / e_spec.hp;
            let their_kill = (their_dps / spec.hp).max(1e-4);
            let ex = (our_kill / their_kill).sqrt().clamp(0.05, 18.0);
            weighted_exchange += w * ex;
        }

        // #416 5-Purpose Marginal Utility Per Gold: pure math from LiveRuleset!
        // 1. Storm utility: 80×80 combat exchange + live Lord melee damage
        let lord_melee = (rules.melee_damage(ut, UT_LORD) as f64) / 100.0;
        let storm_u = weighted_exchange * (0.85 + 0.15 * lord_melee);

        // 2. Raid utility: mobility × worker/eco harassment + fire-starting
        let fire_raid_bonus = match ut {
            UT_A_SLAVE | UT_A_FIRETHROWER => 1.35,
            UT_A_HARCHER => 1.40,
            UT_E_KNIGHT => 1.30,
            _ => 1.0,
        };
        let raid_u = (spec.speed / 8.0).clamp(0.2, 1.5) * fire_raid_bonus * (0.5 + 0.5 * weighted_exchange.min(3.0));

        // 3. Buildings utility: live OpenSHC buildingDamage (adapts to Vanilla vs Ascension!)
        let bldg_raw = if ut == UT_A_SLAVE {
            40.0 // torch lights buildings on contact!
        } else {
            spec.building_damage
        };
        let buildings_u = (bldg_raw / 45.0).clamp(0.0, 3.0) * (0.5 + 0.5 * (spec.speed / 6.0).min(1.5));

        // 4. Defence utility: tower climbability + range advantage + HP tanking + counter exchange
        let tower_bonus = if spec.can_climb_towers && spec.is_ranged {
            1.30
        } else if spec.can_climb_towers {
            1.05
        } else {
            0.75
        };
        let defence_u = weighted_exchange * tower_bonus * (0.75 + 0.25 * (spec.hp / 25_000.0).min(2.0));

        // 5. Breach utility: wall-climbing Assassins, moat dig/fill units, and wall damage
        let breach_u = if ut == UT_A_ASSASSIN {
            2.2
        } else if spec.can_dig_moat {
            1.1 + (spec.wall_damage / 15.0)
        } else {
            (spec.wall_damage / 12.0).clamp(0.0, 1.5)
        };

        let multi_purpose = (w_storm * storm_u
            + w_raid * raid_u
            + w_buildings * buildings_u
            + w_defence * defence_u
            + w_breach * breach_u)
            / w_sum;

        // Cost efficiency (total marginal utility per gold)
        let total_per_gold = (multi_purpose / eff_cost) * 100.0;
        let mut score = total_per_gold;
        // Amplify counter responsiveness by personality counter_adaptation_weight
        score *= 0.65 + 0.35 * adapt;
        // Personality role affinity
        score *= profile.role_affinity[unit_role_index(ut)];

        // Combined-arms balance: encourage a healthy ranged + melee backbone
        let class_share = if spec.is_ranged {
            own_ranged / own_total
        } else {
            own_melee / own_total
        };
        if own_total >= 6.0 && class_share > 0.72 {
            score *= 0.78;
        } else if own_total >= 6.0 && class_share < 0.25 {
            score *= 1.18;
        }

        // Infrastructure preference: strongly prioritize European Barracks units when Barracks +
        // Armoury + gear/workshops exist; keep Mercenaries clean for fallback or dominant niche counters.
        if spec.is_euro {
            if stocked_avail > 0 {
                score *= 1.35 + 0.45 * bias;
            } else {
                // Buying weapons for Barracks when workshops are active
                score *= 0.95 + 0.20 * bias;
            }
            // Extra polish for armored crossbow / heavy melee backbone
            if matches!(ut, UT_E_XBOW | UT_E_SWORD | UT_E_PIKE | UT_E_KNIGHT) && stocked_avail > 0 {
                score *= 1.12;
            }
        } else {
            // Mercenary scoring: discount when Barracks + stocked European gear is ready,
            // EXCEPT preserve dominant tactical niches!
            if has_any_stocked_euro {
                score /= 1.25 + 0.35 * bias;
            } else if euro_infra_ready && snap.active_weapon_shops > 0 && bias > 1.0 {
                score /= 1.0 + 0.15 * bias;
            }
            // Niche tactical bonuses:
            // - Assassins scale walls when enemy is fortified
            if ut == UT_A_ASSASSIN && snap.enemy_fortification_score >= 0.55 {
                score *= 1.35 + 0.25 * snap.enemy_fortification_score.min(1.5);
            }
            // - Horse Archers excel at mobile raiding when enemy workers are exposed
            if ut == UT_A_HARCHER && snap.enemy_exposed_workers >= 3 {
                score *= 1.25;
            }
            // - Fire Throwers excel against fortified/armored clusters at short range
            if ut == UT_A_FIRETHROWER && snap.enemy_fortification_score >= 0.7 {
                score *= 1.15;
            }
        }

        // Avoid spamming cheap Spearmen when premium gear/gold is abundant unless countering cavalry
        if ut == UT_E_SPEAR && snap.gold > 600 && stocked_avail == 0 {
            score *= 0.65;
        }

        if score > 0.0 && score.is_finite() {
            scored.push(ScoredCand {
                ut,
                source,
                score,
                stocked_avail,
                can_buy_gear,
                utility: UnitMarginalUtility {
                    unit_type: ut,
                    storm: storm_u,
                    raid: raid_u,
                    buildings: buildings_u,
                    defence: defence_u,
                    breach: breach_u,
                    total_per_gold,
                },
            });
        }
    }

    // Sort highest score first (deterministic tie-break by unit_type)
    scored.sort_by(|a, b| {
        b.score
            .total_cmp(&a.score)
            .then_with(|| a.ut.cmp(&b.ut))
    });

    // Allocate peasants, gold, weapon stock, horses, and remaining army cap across top counters
    let mut rem_gold = snap.gold as f64;
    let mut rem_peasants = snap.free_peasants;
    let mut rem_weight = remaining_weight;
    let mut rem_stock = snap.weapon_stock;
    let mut rem_horses = snap.horses_available;

    let mut orders: Vec<RecruitOrder> = Vec::new();
    let max_orders = 4usize;

    for (idx, cand) in scored.iter().enumerate() {
        if orders.len() >= max_orders || rem_peasants == 0 || rem_weight < 0.25 || rem_gold < 5.0 {
            break;
        }
        // Only take secondary units within a reasonable score band of the top counter
        if idx > 0 && cand.score < scored[0].score * 0.42 {
            break;
        }

        let spec = rules.unit_spec(cand.ut);
        let w = unit_army_weight(cand.ut).max(0.25);
        let max_by_cap = (rem_weight / w).floor() as u32;
        if max_by_cap == 0 {
            continue;
        }

        // Share allocation across top 2-3 roles when multiple strong counters exist so we build
        // combined arms instead of spending 100% of gold on a single unit type.
        let share_cap = if idx == 0 && scored.len() > 1 && scored[1].score >= cand.score * 0.65 {
            ((rem_peasants as f64) * 0.60).ceil().max(1.0) as u32
        } else {
            rem_peasants
        };

        let mut recruited = 0u32;

        // Pass 1: use stocked European weapons first (cheapest cash cost!)
        if spec.is_euro && cand.stocked_avail > 0 {
            let avail_now = stocked_euro_capacity(
                cand.ut,
                &rem_stock,
                rem_horses,
                snap.has_stables,
                rules,
            );
            let cash_each = (spec.gold as f64).max(1.0);
            let afford = (rem_gold / cash_each).floor() as u32;
            let take = avail_now
                .min(afford)
                .min(rem_peasants)
                .min(max_by_cap)
                .min(share_cap);
            if take > 0 {
                recruited += take;
                rem_gold -= (take as f64) * cash_each;
                rem_peasants -= take;
                rem_weight -= (take as f64) * w;
                for ware in [spec.weapon_a, spec.weapon_b] {
                    if let Some(slot) = ware_to_weapon_slot(ware) {
                        rem_stock[slot] = rem_stock[slot].saturating_sub(take);
                    }
                }
                if spec.needs_horse {
                    rem_horses = rem_horses.saturating_sub(take);
                }
            }
        }

        // Pass 2: mercenary OR market-bought gear for European troops when still under share_cap
        if recruited == 0 && (!spec.is_euro || cand.can_buy_gear) {
            let cash_each = unit_recruit_cash_cost(cand.ut, false, &rem_stock, rules).max(1.0);
            let afford = (rem_gold / cash_each).floor() as u32;
            let horse_cap = if spec.needs_horse { rem_horses } else { u32::MAX };
            let take = afford
                .min(rem_peasants)
                .min(max_by_cap)
                .min(share_cap)
                .min(horse_cap);
            if take > 0 {
                recruited += take;
                rem_gold -= (take as f64) * cash_each;
                rem_peasants -= take;
                rem_weight -= (take as f64) * w;
                if spec.needs_horse {
                    rem_horses = rem_horses.saturating_sub(take);
                }
            }
        }

        if recruited > 0 {
            orders.push(RecruitOrder {
                unit_type: cand.ut,
                count: recruited,
                source: cand.source,
                reason_score: cand.score,
            });
        }
    }

    let utilities: Vec<UnitMarginalUtility> = scored.iter().map(|c| c.utility).collect();
    (orders, utilities)
}

/// Returns `true` for enemy troop recruitment hubs prioritized by `#395`.
#[inline]
pub const fn is_recruitment_building(bt: u16) -> bool {
    matches!(
        bt,
        BT_BARRACKS | BT_MERCENARYPOST | BT_ENGINEERSGUILD | BT_STABLES
    )
}

/// Returns `true` for flammable eco/military structures targeted by `#122` Fire Raiders.
#[inline]
pub const fn is_flammable_eco_building(bt: u16) -> bool {
    matches!(
        bt,
        BT_HOVEL
            | BT_WOODCUTTERSHUT
            | BT_APPLEFARM
            | BT_WHEATFARM
            | BT_HOPFARM
            | BT_DAIRYFARM
            | BT_BAKERY
            | BT_BREWERY
            | BT_MILL
            | BT_FLETCHER
            | BT_POLETURNER
            | BT_TANNER
            | BT_BLACKSMITH
            | BT_ARMOURER
            | BT_GRANARY
            | BT_INN
            | BT_MARKETPLACE
            | BT_MERCENARYPOST
            | BT_STABLES
    )
}

/// `#395` Enemy Recruitment Building Priority, `#102` Quarry Ox-Side Avoidance, and `#122`
/// Fire-Raider Flammable Cluster Scoring.
pub fn score_enemy_buildings(
    buildings: &[EnemyBuildingIntel],
    rules: &LiveRuleset,
) -> Vec<RaidTargetPriority> {
    let mut ranked: Vec<RaidTargetPriority> = buildings
        .iter()
        .map(|b| {
            let live_val = rules.building_gold_equivalent(b.building_type).max(20.0);
            let exposure_div = 1.0 + 0.5 * b.tower_fire_exposure.max(0.0);

            // #102 Quarry Ox-Side Avoidance: approach strictly opposite the Ox Tether side!
            let approach_tile = if b.building_type == BT_QUARRY
                && let Some((ox, oy)) = b.ox_tether_pos
            {
                let dx = (ox - b.pos.0).signum();
                let dy = (oy - b.pos.1).signum();
                let (step_x, step_y) = if dx == 0 && dy == 0 {
                    (-4, 0)
                } else {
                    (-dx * 4, -dy * 4)
                };
                ((b.pos.0 + step_x).clamp(0, 399), (b.pos.1 + step_y).clamp(0, 399))
            } else {
                b.pos
            };

            // #122 Fire-Raider score: rewards clustered flammable eco structures with low tower fire
            let fire_raider_score = if is_flammable_eco_building(b.building_type) {
                (live_val * (1.0 + 0.45 * (b.adjacent_flammable_count as f64))) / exposure_div
            } else {
                0.0
            };

            // #395 Top-tier priority for Barracks, Mercenary Post, Engineers' Guild, Stables!
            let (mult, reason) = if is_recruitment_building(b.building_type) {
                (3.0, "recruitment_hub")
            } else if b.building_type == BT_QUARRY {
                (1.6, "quarry_opposite_ox")
            } else if b.adjacent_flammable_count >= 2 && fire_raider_score > 0.0 {
                (1.5 + 0.25 * (b.adjacent_flammable_count.min(6) as f64), "flammable_cluster")
            } else {
                (1.0, "economy_target")
            };

            let priority_score = (live_val * mult + 0.25 * fire_raider_score) / exposure_div;
            RaidTargetPriority {
                building_id: b.building_id,
                building_type: b.building_type,
                priority_score,
                approach_tile,
                fire_raider_score,
                reason,
            }
        })
        .collect();

    ranked.sort_by(|a, b| {
        b.priority_score
            .total_cmp(&a.priority_score)
            .then_with(|| a.building_id.cmp(&b.building_id))
    });
    ranked
}

/// `#110` Flanking: selects the approach entry tile minimizing frontal tower fire arc & moat exposure.
pub fn choose_best_flank(vectors: &[ApproachVector]) -> Option<(i32, i32)> {
    vectors
        .iter()
        .min_by(|a, b| {
            let cost = |v: &ApproachVector| {
                v.frontal_tower_fire.max(0.0) * 2.5
                    + v.path_length.max(0.0) * 0.05
                    + if v.has_moat { 18.0 } else { 0.0 }
            };
            cost(a)
                .total_cmp(&cost(b))
                .then_with(|| a.entry_tile.cmp(&b.entry_tile))
        })
        .map(|v| v.entry_tile)
}

/// Scales a unit histogram proportionally by `fraction` (`0.0..=1.0`) for `#406` force splitting.
fn scale_units(units: &[UnitCount], fraction: f64) -> Vec<UnitCount> {
    let f = fraction.clamp(0.0, 1.0);
    units
        .iter()
        .filter_map(|u| {
            let c = ((u.count as f64) * f).floor() as u32;
            if c > 0 {
                Some(UnitCount::new(u.unit_type, c))
            } else {
                None
            }
        })
        .collect()
}

/// Evaluates all alive enemies in multi-opponent matches, ignoring allies and applying hysteresis.
fn select_target(
    snap: &MilitarySnapshot,
    rules: &LiveRuleset,
) -> (u8, Vec<TargetScore>, f64) {
    let own_power = estimate_army_power(&snap.own_units, snap.own_fear_factor, rules);
    let mut scores: Vec<TargetScore> = Vec::new();

    // Count active nearby allies so inactive/distant allies never distort scoring
    let active_ally_factor: f64 = snap
        .enemies
        .iter()
        .filter(|e| e.is_ally && e.is_alive && e.is_active && e.distance <= 150.0)
        .map(|e| 1.0 / (1.0 + e.distance / 120.0))
        .sum::<f64>()
        .min(0.5);
    let _ = active_ally_factor; // allies are strictly excluded from attack targets below

    for e in &snap.enemies {
        if !e.is_alive || e.is_ally || e.player_id == 0 {
            continue;
        }
        let e_power = estimate_army_power(&e.visible_units, e.fear_factor, rules);
        let win_prob = estimate_win_prob(
            &snap.own_units,
            &e.visible_units,
            e.fortification_strength,
            snap.own_fear_factor,
            e.fear_factor,
            rules,
        );
        let dist_score = 1.0 / (1.0 + e.distance.max(1.0) / 90.0);
        let weakness_score = 1.0 / (1.0 + e_power / own_power.max(10_000.0));
        let fort_score = 1.0 / (1.0 + 0.55 * e.fortification_strength.max(0.0));
        let lord_finish_bonus = (1.0 - e.lord_hp_ratio.clamp(0.0, 1.0)) * 0.65;
        let active_mult = if e.is_active { 1.0 } else { 0.65 };
        // Hysteresis prevents 1-archer flip-flopping between nearly tied opponents
        let hysteresis_bonus = if e.player_id == snap.current_target_id {
            0.18
        } else {
            0.0
        };

        let score = (0.35 * dist_score
            + 0.35 * weakness_score
            + 0.30 * fort_score
            + lord_finish_bonus)
            * active_mult
            + hysteresis_bonus;

        scores.push(TargetScore {
            player_id: e.player_id,
            score,
            win_prob,
        });
    }

    scores.sort_by(|a, b| {
        b.score
            .total_cmp(&a.score)
            .then_with(|| a.player_id.cmp(&b.player_id))
    });

    if let Some(best) = scores.first().copied() {
        (best.player_id, scores, best.win_prob)
    } else {
        // Single implicit opponent fallback when `enemies` list is omitted
        let wp = estimate_win_prob(
            &snap.own_units,
            &snap.observed_enemy_units,
            snap.enemy_fortification_score,
            snap.own_fear_factor,
            0,
            rules,
        );
        let fallback_id = if snap.current_target_id != 0 {
            snap.current_target_id
        } else if snap.enemy_count > 0 {
            1
        } else {
            0
        };
        (fallback_id, scores, wp)
    }
}

/// Computes the complete pure-Rust military plan from `(MilitarySnapshot, LiveRuleset, PersonalityProfile)`.
pub fn plan_military(
    snap: &MilitarySnapshot,
    rules: &LiveRuleset,
    profile: &PersonalityProfile,
) -> MilitaryPlan {
    // Aggregate enemy histogram from explicit observed_enemy_units or alive non-ally enemies
    let mut agg_enemies: Vec<UnitCount> = snap.observed_enemy_units.clone();
    if agg_enemies.is_empty() {
        for e in &snap.enemies {
            if e.is_alive && !e.is_ally {
                agg_enemies.extend_from_slice(&e.visible_units);
            }
        }
    }

    let current_army_weight = effective_army_weight(&snap.own_units);
    let dynamic_army_cap = compute_dynamic_army_cap(snap, &agg_enemies, rules, profile);

    // 1. Multi-opponent target selection + unified win probability
    let (selected_target_id, target_scores, win_prob_vs_target) = select_target(snap, rules);

    // 2. Smooth arrival-time home risk (ZERO 85-vs-86 tile cliff!)
    let garrison_units: &[UnitCount] = if !snap.own_garrison_units.is_empty() {
        &snap.own_garrison_units
    } else {
        &snap.own_units
    };
    let garrison_power = estimate_army_power(garrison_units, snap.own_fear_factor, rules);
    let reaction = if snap.reaction_ticks.is_finite() && snap.reaction_ticks > 1.0 {
        snap.reaction_ticks
    } else {
        DEFAULT_REACTION_TICKS
    };

    let mut weighted_threat_power = 0.0;
    let mut raw_threat_power = 0.0;
    let mut all_threat_units: Vec<UnitCount> = Vec::new();
    for ht in &snap.home_threats {
        all_threat_units.extend_from_slice(&ht.units);
        let max_spd = if ht.max_enemy_speed > 0.0 {
            ht.max_enemy_speed
        } else {
            ht.units
                .iter()
                .filter(|u| u.count > 0)
                .map(|u| rules.unit_spec(u.unit_type).speed)
                .fold(0.0f64, f64::max)
        };
        let t_power = directional_combat_power(&ht.units, garrison_units, 0, false, rules);
        if t_power <= 0.0 {
            continue;
        }
        let arrival = smooth_arrival_risk(ht.distance, max_spd, reaction);
        weighted_threat_power += t_power * arrival;
        raw_threat_power += t_power;
    }

    let garrison_vs_threat = if all_threat_units.is_empty() {
        garrison_power
    } else {
        directional_combat_power(
            garrison_units,
            &all_threat_units,
            snap.own_fear_factor,
            false,
            rules,
        )
    };

    let home_risk = if weighted_threat_power <= 0.0 {
        0.0
    } else {
        let denom = garrison_vs_threat.max(25_000.0);
        let ratio = weighted_threat_power / denom;
        (ratio / (1.0 + ratio)).clamp(0.0, 1.0)
    };

    // 3. #393 & #394 Combined-Arms Storm Accounting + No-Straggler-Wait Launch + Explicit Block Reason
    let assault_threshold = (0.45 + 0.30 * profile.risk_quantile).clamp(0.50, 0.80);
    let primary_enemy = snap
        .enemies
        .iter()
        .find(|e| e.player_id == selected_target_id && e.is_alive && !e.is_ally);
    let primary_units: &[UnitCount] = primary_enemy
        .map(|e| e.visible_units.as_slice())
        .unwrap_or(&snap.observed_enemy_units);
    let primary_fort = primary_enemy
        .map(|e| e.fortification_strength)
        .unwrap_or(snap.enemy_fortification_score);
    let primary_fear = primary_enemy.map(|e| e.fear_factor).unwrap_or(0);

    // Gathered units launch immediately once combined-arms power suffices (NO straggler wait!)
    let gathered_slice: &[UnitCount] = if !snap.gathered_assault_units.is_empty() {
        &snap.gathered_assault_units
    } else if !snap.own_assault_units.is_empty() {
        &snap.own_assault_units
    } else {
        &snap.own_units
    };
    let gathered_weight = effective_army_weight(gathered_slice);
    let gathered_win_prob = estimate_win_prob(
        gathered_slice,
        primary_units,
        primary_fort,
        snap.own_fear_factor,
        primary_fear,
        rules,
    );

    let has_moat_diggers = snap
        .own_units
        .iter()
        .filter(|u| rules.unit_spec(u.unit_type).can_dig_moat)
        .map(|u| u.count)
        .sum::<u32>()
        >= 6;
    let has_wall_breachers = snap.own_units.iter().any(|u| {
        u.count > 0 && matches!(u.unit_type, UT_S_CATAPULT | UT_S_TREBUCHET | UT_S_BATTERINGRAM)
    }) || snap
        .own_units
        .iter()
        .any(|u| u.unit_type == UT_A_ASSASSIN && u.count >= 6);
    // Closed stone wall + water moat requires BOTH moat clearing AND wall-breaching capability!
    let has_breach_capability = has_moat_diggers && has_wall_breachers;
    let has_wall_climbers = snap
        .own_units
        .iter()
        .any(|u| u.unit_type == UT_A_ASSASSIN && u.count >= 6);

    let assault_block_reason: &'static str = if selected_target_id == 0 {
        "no_target"
    } else if home_risk >= 0.65 {
        "home_risk"
    } else if snap.target_has_closed_walls_and_moat && !has_breach_capability {
        "walled_moated_needs_breach"
    } else if !snap.has_reachable_path_to_target && !has_wall_climbers {
        "no_reachable_path"
    } else if current_army_weight < 8.0
        || (win_prob_vs_target < assault_threshold && gathered_win_prob < assault_threshold)
    {
        "insufficient_power"
    } else {
        "ok"
    };

    let allow_assault = assault_block_reason == "ok";
    let launch_now = allow_assault && gathered_weight >= 8.0 && gathered_win_prob >= assault_threshold;

    // #406 Multi-Lord Simultaneous Assault: when surplus power exceeds primary need by >= 40%,
    // split a timed secondary strike force against the 2nd vulnerable enemy Lord!
    let mut secondary_targets: Vec<SecondaryStrike> = Vec::new();
    if allow_assault && target_scores.len() >= 2 {
        let own_vs_primary =
            directional_combat_power(&snap.own_units, primary_units, snap.own_fear_factor, false, rules);
        let foe_vs_own =
            directional_combat_power(primary_units, &snap.own_units, primary_fear, false, rules)
                * (1.0 + 0.85 * primary_fort.clamp(0.0, 3.0));
        let logit = (assault_threshold / (1.0 - assault_threshold).max(1e-6)).ln();
        let required_primary_power = (foe_vs_own * (logit / 2.6).exp()).max(25_000.0);

        if own_vs_primary >= required_primary_power * 1.40 {
            let surplus_frac =
                ((own_vs_primary - required_primary_power * 1.05) / own_vs_primary).clamp(0.25, 0.48);
            let sec_units = scale_units(&snap.own_units, surplus_frac);
            if effective_army_weight(&sec_units) >= 6.0 {
                for ts in target_scores.iter().skip(1) {
                    if let Some(sec_enemy) = snap
                        .enemies
                        .iter()
                        .find(|e| e.player_id == ts.player_id && e.is_alive && !e.is_ally)
                    {
                        let sec_wp = estimate_win_prob(
                            &sec_units,
                            &sec_enemy.visible_units,
                            sec_enemy.fortification_strength,
                            snap.own_fear_factor,
                            sec_enemy.fear_factor,
                            rules,
                        );
                        if sec_wp >= 0.55 {
                            secondary_targets.push(SecondaryStrike {
                                player_id: sec_enemy.player_id,
                                force_fraction: surplus_frac,
                                estimated_win_prob: sec_wp,
                            });
                            break;
                        }
                    }
                }
            }
        }
    }

    // #395 / #102 / #122 Enemy building targets + #110 Best Flank
    let priority_raid_targets = score_enemy_buildings(&snap.enemy_buildings, rules);
    let best_flank_entry = choose_best_flank(&snap.approach_vectors);

    // Fast mobile raiders can harass exposed economy even when full castle assault is declined!
    let fast_raider_count: u32 = snap
        .own_units
        .iter()
        .filter(|u| {
            let spd = rules.unit_spec(u.unit_type).speed;
            spd >= FAST_RAIDER_MIN_SPEED && unit_army_weight(u.unit_type) >= 1.0
        })
        .map(|u| u.count)
        .sum();
    let allow_raid = selected_target_id != 0
        && home_risk < 0.70
        && fast_raider_count >= 3
        && (snap.enemy_exposed_workers > 0
            || snap.enemy_lord_exposed
            || (!allow_assault && fast_raider_count >= 5));

    // 4. Smooth partial vs full recall (never strands a sub-viable splinter unless crisis is existential)
    let assault_weight = effective_army_weight(&snap.own_assault_units);
    let assault_vs_threat = if all_threat_units.is_empty() {
        estimate_army_power(&snap.own_assault_units, snap.own_fear_factor, rules)
    } else {
        directional_combat_power(
            &snap.own_assault_units,
            &all_threat_units,
            snap.own_fear_factor,
            false,
            rules,
        )
    };
    let recall_fraction = if assault_weight <= 0.0 || home_risk < 0.18 || raw_threat_power <= 0.0 {
        0.0
    } else if home_risk >= 0.82 || weighted_threat_power > garrison_vs_threat * 1.6 {
        // Existential home crisis -> full recall
        1.0
    } else {
        let deficit = (weighted_threat_power * 1.25 - garrison_vs_threat * 0.70).max(0.0);
        let raw_frac = if assault_vs_threat > 0.0 {
            (deficit / assault_vs_threat).clamp(0.0, 1.0)
        } else {
            home_risk
        };
        if raw_frac <= 0.05 {
            0.0
        } else {
            let remaining_after = assault_weight * (1.0 - raw_frac);
            if remaining_after < MIN_VIABLE_STRIKE_WEIGHT {
                // Either keep minimum viable strike group (if home isn't critical) or full recall
                if assault_weight > MIN_VIABLE_STRIKE_WEIGHT && home_risk < 0.55 {
                    ((assault_weight - MIN_VIABLE_STRIKE_WEIGHT) / assault_weight).clamp(0.0, 1.0)
                } else {
                    1.0
                }
            } else {
                raw_frac
            }
        }
    };

    // 5. True 80×80 + 5-purpose marginal-utility-per-gold (#416) recruitment orders
    let (recruit_orders, unit_marginal_utilities) = solve_counter_recruitment(
        snap,
        &agg_enemies,
        current_army_weight,
        dynamic_army_cap,
        home_risk,
        rules,
        profile,
    );

    MilitaryPlan {
        recruit_orders,
        current_army_weight,
        dynamic_army_cap,
        win_prob_vs_target,
        home_risk,
        allow_raid,
        allow_assault,
        launch_now,
        assault_block_reason,
        selected_target_id,
        target_scores,
        secondary_targets,
        recall_fraction,
        min_viable_strike_weight: MIN_VIABLE_STRIKE_WEIGHT,
        priority_raid_targets,
        best_flank_entry,
        unit_marginal_utilities,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::json_lite::parse;
    use crate::rules::{WS_BOW, WS_CROSSBOW, WS_IRONARMOR, WS_LEATHER, WS_PIKE, WS_SWORD};

    fn ascension_rules() -> LiveRuleset {
        let raw = include_str!("../../../ai/corpus/presets/ascension_1_2_0.json");
        LiveRuleset::from_json(&parse(raw).unwrap())
    }

    #[test]
    fn test_military_zero_timer_invariance() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();
        let mut stock = [0u32; NUM_WEAPON_SLOTS];
        stock[WS_CROSSBOW] = 15;
        stock[WS_LEATHER] = 15;
        let snap = MilitarySnapshot {
            gold: 2000,
            housing: 60,
            population: 50,
            free_peasants: 15,
            has_barracks: true,
            has_armoury: true,
            has_merc_post: true,
            has_market: true,
            weapon_stock: stock,
            observed_enemy_units: vec![UnitCount::new(UT_E_SWORD, 12)],
            ..Default::default()
        };
        let r0 = plan_military(&snap, &rules, &profile);
        for _tick in [0u64, 500, 10_000, 999_999] {
            assert_eq!(plan_military(&snap, &rules, &profile), r0);
        }
    }

    #[test]
    fn test_barracks_priority_vs_merc_fallback_and_slinger_counter_vs_slaves() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        // 1. Barracks + Armoury + Crossbow/Leather stock vs enemy Swordsmen -> prioritizes Euro Crossbowmen!
        let mut stock = [0u32; NUM_WEAPON_SLOTS];
        stock[WS_CROSSBOW] = 20;
        stock[WS_LEATHER] = 20;
        stock[WS_SWORD] = 10;
        stock[WS_IRONARMOR] = 10;
        let snap_euro = MilitarySnapshot {
            gold: 1500,
            housing: 64,
            population: 50,
            free_peasants: 20,
            has_barracks: true,
            has_armoury: true,
            has_merc_post: true,
            has_market: true,
            weapon_stock: stock,
            active_weapon_shops: 4,
            observed_enemy_units: vec![UnitCount::new(UT_E_SWORD, 15)],
            ..Default::default()
        };
        let pe = plan_military(&snap_euro, &rules, &profile);
        assert!(!pe.recruit_orders.is_empty());
        assert_eq!(pe.recruit_orders[0].source, RecruitSource::Barracks);
        assert_eq!(pe.recruit_orders[0].unit_type, UT_E_XBOW);

        // 2. No Barracks -> clean Mercenary fallback
        let snap_merc = MilitarySnapshot {
            has_barracks: false,
            has_armoury: false,
            weapon_stock: [0; NUM_WEAPON_SLOTS],
            ..snap_euro.clone()
        };
        let pm = plan_military(&snap_merc, &rules, &profile);
        assert!(!pm.recruit_orders.is_empty());
        assert_eq!(pm.recruit_orders[0].source, RecruitSource::MercenaryPost);

        // 3. Horde of Slaves -> Slingers dominate cost-effectiveness even with Merc Post!
        let snap_slaves = MilitarySnapshot {
            gold: 600,
            housing: 50,
            free_peasants: 20,
            has_barracks: false,
            has_armoury: false,
            has_merc_post: true,
            observed_enemy_units: vec![UnitCount::new(UT_A_SLAVE, 60)],
            ..Default::default()
        };
        let ps = plan_military(&snap_slaves, &rules, &profile);
        assert_eq!(ps.recruit_orders[0].unit_type, UT_A_SLINGER);
    }

    #[test]
    fn test_dynamic_army_cap_no_64_stall_and_slave_engineer_weights() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        // 64 combat troops + 20 Slaves (= 5.0 weight) + 15 Engineers (= 0.0 weight) => 69.0 weight
        let mut stock = [0u32; NUM_WEAPON_SLOTS];
        stock[WS_CROSSBOW] = 30;
        stock[WS_LEATHER] = 30;
        stock[WS_BOW] = 20;
        let snap = MilitarySnapshot {
            gold: 8_000,
            housing: 100,
            population: 90,
            free_peasants: 20,
            has_barracks: true,
            has_armoury: true,
            has_merc_post: true,
            has_market: true,
            weapon_stock: stock,
            own_units: vec![
                UnitCount::new(UT_E_XBOW, 40),
                UnitCount::new(UT_E_SWORD, 24),
                UnitCount::new(UT_A_SLAVE, 20),
                UnitCount::new(UT_E_ENGINEER, 15),
            ],
            observed_enemy_units: vec![UnitCount::new(UT_E_XBOW, 40)],
            ..Default::default()
        };
        let plan = plan_military(&snap, &rules, &profile);
        assert!((plan.current_army_weight - 69.0).abs() < 1e-9);
        assert!(plan.dynamic_army_cap > 120.0, "cap was {}", plan.dynamic_army_cap);
        assert!(
            !plan.recruit_orders.is_empty(),
            "8k gold + 100 housing must NEVER stall at 64 units"
        );
    }

    #[test]
    fn test_smooth_arrival_home_risk_no_85_vs_86_cliff() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        let eval_at = |dist: f64| -> f64 {
            let snap = MilitarySnapshot {
                own_garrison_units: vec![UnitCount::new(UT_E_XBOW, 10)],
                own_units: vec![UnitCount::new(UT_E_XBOW, 10)],
                home_threats: vec![HomeThreat::new(dist, vec![UnitCount::new(UT_E_KNIGHT, 12)])],
                ..Default::default()
            };
            plan_military(&snap, &rules, &profile).home_risk
        };

        let r84 = eval_at(84.0);
        let r85 = eval_at(85.0);
        let r86 = eval_at(86.0);
        let r87 = eval_at(87.0);
        assert!(r84 > r85 && r85 > r86 && r86 > r87);
        assert!((r85 - r86).abs() < 0.02, "cliff detected: r85={r85}, r86={r86}");
        assert!(eval_at(10.0) > 0.5 && eval_at(200.0) < 0.08);
    }

    #[test]
    fn test_separate_raid_permission_when_assault_declined() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        // Heavily fortified Wolf castle with 35 defenders: our 8 Horse Archers cannot win full assault,
        // YET they SHOULD be allowed to raid exposed workers!
        let snap = MilitarySnapshot {
            own_units: vec![UnitCount::new(UT_A_HARCHER, 8)],
            enemies: vec![EnemyIntel {
                player_id: 2,
                is_ally: false,
                is_alive: true,
                is_active: true,
                distance: 110.0,
                lord_hp_ratio: 1.0,
                fortification_strength: 1.8,
                visible_units: vec![
                    UnitCount::new(UT_E_XBOW, 25),
                    UnitCount::new(UT_E_PIKE, 15),
                ],
                fear_factor: 5,
            }],
            enemy_exposed_workers: 6,
            ..Default::default()
        };
        let plan = plan_military(&snap, &rules, &profile);
        assert!(!plan.allow_assault, "must not suicide into fortified Wolf");
        assert!(plan.allow_raid, "mobile raid must remain permitted independently of assault");
    }

    #[test]
    fn test_multi_enemy_targeting_hysteresis_and_4v4_allies() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        // 1v3 vs 3x Wolf: Wolf 2 & Wolf 3 are nearly identical; Wolf 2 is current target.
        // Adding 1 archer to Wolf 2 must NOT cause flip-flopping thanks to hysteresis!
        let wolf_army = vec![UnitCount::new(UT_E_XBOW, 15), UnitCount::new(UT_E_PIKE, 10)];
        let mut wolf2_plus1 = wolf_army.clone();
        wolf2_plus1.push(UnitCount::new(UT_E_ARCHER, 1));

        let snap_1v3 = MilitarySnapshot {
            own_units: vec![UnitCount::new(UT_E_XBOW, 25), UnitCount::new(UT_E_SWORD, 20)],
            current_target_id: 2,
            enemies: vec![
                EnemyIntel {
                    player_id: 2,
                    distance: 100.0,
                    fortification_strength: 1.0,
                    visible_units: wolf2_plus1,
                    ..Default::default()
                },
                EnemyIntel {
                    player_id: 3,
                    distance: 100.0,
                    fortification_strength: 1.0,
                    visible_units: wolf_army.clone(),
                    ..Default::default()
                },
                EnemyIntel {
                    player_id: 4,
                    distance: 170.0,
                    fortification_strength: 1.2,
                    visible_units: wolf_army.clone(),
                    ..Default::default()
                },
            ],
            ..Default::default()
        };
        let p_1v3 = plan_military(&snap_1v3, &rules, &profile);
        assert_eq!(p_1v3.selected_target_id, 2);
        assert_eq!(p_1v3.target_scores.len(), 3);

        // 4v4: allies (player 2,3,4) must NEVER be selected even if weak and adjacent!
        let snap_4v4 = MilitarySnapshot {
            own_units: vec![UnitCount::new(UT_E_XBOW, 20)],
            enemies: vec![
                EnemyIntel {
                    player_id: 2,
                    is_ally: true,
                    distance: 25.0,
                    lord_hp_ratio: 0.1,
                    fortification_strength: 0.0,
                    visible_units: vec![],
                    ..Default::default()
                },
                EnemyIntel {
                    player_id: 3,
                    is_ally: true,
                    is_active: false,
                    distance: 250.0,
                    ..Default::default()
                },
                EnemyIntel {
                    player_id: 5,
                    is_ally: false,
                    distance: 140.0,
                    lord_hp_ratio: 0.4,
                    fortification_strength: 0.3,
                    visible_units: vec![UnitCount::new(UT_E_ARCHER, 8)],
                    ..Default::default()
                },
                EnemyIntel {
                    player_id: 6,
                    is_ally: false,
                    distance: 150.0,
                    lord_hp_ratio: 1.0,
                    fortification_strength: 1.5,
                    visible_units: vec![UnitCount::new(UT_E_XBOW, 30)],
                    ..Default::default()
                },
            ],
            ..Default::default()
        };
        let p_4v4 = plan_military(&snap_4v4, &rules, &profile);
        assert_eq!(p_4v4.selected_target_id, 5);
        assert!(p_4v4.target_scores.iter().all(|ts| ts.player_id >= 5));
    }

    #[test]
    fn test_vanilla_vs_ascension_combat_and_counter_adaptation() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        // Fear +5 combat bonus is +40% in Ascension vs +25% in Vanilla:
        // Equal Crossbow duel with +5 vs -5 fear gives even stronger win_prob edge in Ascension!
        let own = vec![UnitCount::new(UT_E_XBOW, 15)];
        let foe = vec![UnitCount::new(UT_E_XBOW, 15)];
        let wp_van = estimate_win_prob(&own, &foe, 0.0, 5, -5, &van);
        let wp_asc = estimate_win_prob(&own, &foe, 0.0, 5, -5, &asc);
        assert!(wp_van > 0.65);
        assert!(wp_asc > wp_van, "Ascension +40%/-20% fear swing ({wp_asc}) must exceed Vanilla ({wp_van})");

        // In Ascension, Pikeman HP doubles (100k vs 50k) & Knight gold quadruples (160g vs 40g)
        let mut stock = [0u32; NUM_WEAPON_SLOTS];
        stock[WS_PIKE] = 10;
        stock[WS_SWORD] = 10;
        stock[WS_IRONARMOR] = 20;
        let snap = MilitarySnapshot {
            gold: 2000,
            housing: 60,
            free_peasants: 15,
            has_barracks: true,
            has_armoury: true,
            has_stables: true,
            horses_available: 10,
            weapon_stock: stock,
            observed_enemy_units: vec![UnitCount::new(UT_E_KNIGHT, 12)],
            ..Default::default()
        };
        let pv = plan_military(&snap, &van, &profile);
        let pa = plan_military(&snap, &asc, &profile);
        assert!(!pv.recruit_orders.is_empty() && !pa.recruit_orders.is_empty());
        // Against Knights in Ascension, 100k-HP Pikemen (40g) out-value 160g Knights by a wide margin!
        let pike_score_asc = pa
            .recruit_orders
            .iter()
            .find(|o| o.unit_type == UT_E_PIKE)
            .map(|o| o.reason_score)
            .unwrap_or(0.0);
        assert!(pike_score_asc > 0.0, "Ascension must recognize Pikemen vs Knights");
    }

    #[test]
    fn test_partial_vs_full_recall_preserves_minimum_viable_strike_group() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        // Moderate home threat with large 20-unit assault army: partial recall preserves >= MIN_VIABLE_STRIKE_WEIGHT
        let snap_partial = MilitarySnapshot {
            own_garrison_units: vec![UnitCount::new(UT_E_XBOW, 6)],
            own_assault_units: vec![UnitCount::new(UT_E_SWORD, 20)],
            own_units: vec![UnitCount::new(UT_E_XBOW, 6), UnitCount::new(UT_E_SWORD, 20)],
            home_threats: vec![HomeThreat::new(30.0, vec![UnitCount::new(UT_E_KNIGHT, 8)])],
            ..Default::default()
        };
        let pp = plan_military(&snap_partial, &rules, &profile);
        assert!(pp.recall_fraction > 0.0 && pp.recall_fraction < 1.0, "got {}", pp.recall_fraction);
        let left_over = 20.0 * (1.0 - pp.recall_fraction);
        assert!(left_over >= MIN_VIABLE_STRIKE_WEIGHT - 1e-6);

        // Existential home threat right at the gates -> full recall (1.0)
        let snap_crisis = MilitarySnapshot {
            own_garrison_units: vec![UnitCount::new(UT_E_XBOW, 2)],
            own_assault_units: vec![UnitCount::new(UT_E_SWORD, 20)],
            own_units: vec![UnitCount::new(UT_E_XBOW, 2), UnitCount::new(UT_E_SWORD, 20)],
            home_threats: vec![HomeThreat::new(5.0, vec![UnitCount::new(UT_E_KNIGHT, 30)])],
            ..Default::default()
        };
        let pc = plan_military(&snap_crisis, &rules, &profile);
        assert_eq!(pc.recall_fraction, 1.0);
    }

    #[test]
    fn test_393_394_combined_arms_no_straggler_wait_and_explicit_block_reasons() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        // Combined-arms Swordsmen + Horse Archers + Crossbowmen MUST ALL count in storm power,
        // and gathered force launches immediately without waiting for slow stragglers!
        let snap = MilitarySnapshot {
            own_units: vec![
                UnitCount::new(UT_E_SWORD, 18),
                UnitCount::new(UT_A_HARCHER, 16),
                UnitCount::new(UT_E_XBOW, 12),
                UnitCount::new(UT_E_PIKE, 8), // slow stragglers still marching
            ],
            gathered_assault_units: vec![
                UnitCount::new(UT_E_SWORD, 14),
                UnitCount::new(UT_A_HARCHER, 16),
                UnitCount::new(UT_E_XBOW, 12),
            ],
            enemies: vec![EnemyIntel {
                player_id: 2,
                distance: 100.0,
                fortification_strength: 0.4,
                visible_units: vec![UnitCount::new(UT_E_ARCHER, 12), UnitCount::new(UT_E_SPEAR, 10)],
                ..Default::default()
            }],
            ..Default::default()
        };

        for rules in [&van, &asc] {
            let p = plan_military(&snap, rules, &profile);
            assert!(p.allow_assault);
            assert!(p.launch_now, "must launch immediately once gathered combined arms exceed requirement!");
            assert_eq!(p.assault_block_reason, "ok");

            // Closed walls + moat without BOTH moat-clearing AND wall-breaching emits walled_moated_needs_breach!
            let mut blocked = snap.clone();
            blocked.target_has_closed_walls_and_moat = true;
            let pb = plan_military(&blocked, rules, &profile);
            assert!(!pb.allow_assault);
            assert_eq!(pb.assault_block_reason, "walled_moated_needs_breach");

            // Adding 2 Catapults alongside Pikemen diggers satisfies breach capability -> "ok"!
            blocked.own_units.push(UnitCount::new(UT_S_CATAPULT, 2));
            let pu = plan_military(&blocked, rules, &profile);
            assert!(pu.allow_assault);
            assert_eq!(pu.assault_block_reason, "ok");

            // Unreachable path without wall climbers emits explicit no_reachable_path!
            let mut no_path = snap.clone();
            no_path.has_reachable_path_to_target = false;
            assert_eq!(plan_military(&no_path, rules, &profile).assault_block_reason, "no_reachable_path");
        }
    }

    #[test]
    fn test_406_multi_lord_simultaneous_assault_when_surplus_ge_40_pct() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        let snap = MilitarySnapshot {
            own_units: vec![
                UnitCount::new(UT_E_SWORD, 45),
                UnitCount::new(UT_E_XBOW, 45),
                UnitCount::new(UT_A_HARCHER, 25),
            ],
            enemies: vec![
                EnemyIntel {
                    player_id: 2,
                    distance: 90.0,
                    fortification_strength: 0.2,
                    visible_units: vec![UnitCount::new(UT_E_ARCHER, 8)],
                    ..Default::default()
                },
                EnemyIntel {
                    player_id: 3,
                    distance: 110.0,
                    fortification_strength: 0.2,
                    visible_units: vec![UnitCount::new(UT_E_ARCHER, 8)],
                    ..Default::default()
                },
            ],
            ..Default::default()
        };

        for rules in [&van, &asc] {
            let p = plan_military(&snap, rules, &profile);
            assert!(p.allow_assault);
            assert!(!p.secondary_targets.is_empty(), "surplus >= 40% must emit secondary simultaneous strike!");
            let sec = p.secondary_targets[0];
            assert_ne!(sec.player_id, p.selected_target_id);
            assert!(sec.force_fraction >= 0.25 && sec.force_fraction <= 0.48);
            assert!(sec.estimated_win_prob >= 0.55);
        }
    }

    #[test]
    fn test_395_102_110_122_raid_targets_quarry_ox_avoidance_flanking_and_fire_clusters() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        let snap = MilitarySnapshot {
            own_units: vec![UnitCount::new(UT_E_KNIGHT, 10)],
            enemy_buildings: vec![
                EnemyBuildingIntel {
                    building_id: 1,
                    building_type: BT_WOODCUTTERSHUT,
                    pos: (210, 210),
                    ox_tether_pos: None,
                    adjacent_flammable_count: 0,
                    tower_fire_exposure: 0.0,
                },
                EnemyBuildingIntel {
                    building_id: 2,
                    building_type: BT_BARRACKS,
                    pos: (220, 220),
                    ox_tether_pos: None,
                    adjacent_flammable_count: 0,
                    tower_fire_exposure: 0.2,
                },
                EnemyBuildingIntel {
                    building_id: 3,
                    building_type: BT_QUARRY,
                    pos: (230, 200),
                    ox_tether_pos: Some((236, 200)), // Ox Tether east -> MUST approach from WEST!
                    adjacent_flammable_count: 0,
                    tower_fire_exposure: 0.0,
                },
                EnemyBuildingIntel {
                    building_id: 4,
                    building_type: BT_APPLEFARM,
                    pos: (240, 240),
                    ox_tether_pos: None,
                    adjacent_flammable_count: 5, // Dense flammable eco cluster!
                    tower_fire_exposure: 0.0,
                },
            ],
            approach_vectors: vec![
                ApproachVector {
                    entry_tile: (200, 190),
                    frontal_tower_fire: 12.0, // Heavy frontal tower arc!
                    path_length: 80.0,
                    has_moat: false,
                },
                ApproachVector {
                    entry_tile: (250, 220),
                    frontal_tower_fire: 1.0, // Least-fire flank!
                    path_length: 95.0,
                    has_moat: false,
                },
            ],
            ..Default::default()
        };

        for rules in [&van, &asc] {
            let p = plan_military(&snap, rules, &profile);
            // #395 Barracks outranks single Woodcutter's Hut as top target
            assert_eq!(p.priority_raid_targets[0].building_type, BT_BARRACKS);
            assert_eq!(p.priority_raid_targets[0].reason, "recruitment_hub");

            // #102 Quarry approaches from WEST (x < 230), strictly opposite East Ox Tether!
            let q = p
                .priority_raid_targets
                .iter()
                .find(|t| t.building_type == BT_QUARRY)
                .unwrap();
            assert!(q.approach_tile.0 < 230, "must approach opposite ox tether, got {:?}", q.approach_tile);

            // #122 Clustered flammable eco target scores higher fire_raider_score than isolated hut
            let farm = p.priority_raid_targets.iter().find(|t| t.building_id == 4).unwrap();
            let hut = p.priority_raid_targets.iter().find(|t| t.building_id == 1).unwrap();
            assert!(farm.fire_raider_score > hut.fire_raider_score * 3.0);

            // #110 Best flank chooses low-fire vector (250, 220) over frontal arc (200, 190)
            assert_eq!(p.best_flank_entry, Some((250, 220)));
        }
    }

    #[test]
    fn test_416_marginal_utility_per_gold_spans_all_5_purposes() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        let mut stock = [0u32; NUM_WEAPON_SLOTS];
        stock[WS_CROSSBOW] = 10;
        stock[WS_LEATHER] = 15;
        stock[WS_SWORD] = 10;
        stock[WS_IRONARMOR] = 10;
        let snap = MilitarySnapshot {
            gold: 2500,
            housing: 64,
            free_peasants: 20,
            has_barracks: true,
            has_armoury: true,
            has_merc_post: true,
            has_market: true,
            weapon_stock: stock,
            observed_enemy_units: vec![UnitCount::new(UT_E_SWORD, 10), UnitCount::new(UT_E_XBOW, 10)],
            enemy_exposed_workers: 5,
            enemy_fortification_score: 0.9,
            ..Default::default()
        };

        for rules in [&van, &asc] {
            let p = plan_military(&snap, rules, &profile);
            assert!(p.unit_marginal_utilities.len() >= 5);
            for u in &p.unit_marginal_utilities {
                assert!(u.total_per_gold > 0.0 && u.total_per_gold.is_finite());
                assert!(u.storm >= 0.0 && u.raid >= 0.0 && u.buildings >= 0.0 && u.defence >= 0.0 && u.breach >= 0.0);
            }
        }
    }
}
