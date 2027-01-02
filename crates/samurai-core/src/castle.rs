//! Zero-timer, cost-and-map-driven fortress & tower planner.
//!
//! Integrates cleanly with SamurAI's `bastion.py` (Defense Turrets `BT_TOWER3 = 76` + 5-tile
//! stairs covering uncovered moat/perimeter arcs) and `battery.py` (Square `BT_TOWER4 = 77` /
//! Round `BT_TOWER5 = 78` Towers + mounted Ballistae `UT_S_BALLISTA = 61` / Mangonels
//! `UT_S_MANGONEL = 41`).
//!
//! Strictly enforces:
//! 1. **Zero-timer invariance** (`CastleSnapshot` has NO `tick` field).
//! 2. **Live-ruleset adaptation** (HP-per-stone comparison between Square and Round Towers,
//!    live tower stone cost, live Ballista/Mangonel `KOSTEN` and range, live archer reach).
//! 3. **Arrival-time gate safety** (`eta_ticks = distance * 100.0 / max_enemy_speed > gate_open_ticks`,
//!    eliminating any fixed 50-tile cliff).

use crate::profile::PersonalityProfile;
use crate::rules::{
    BT_ENGINEERSGUILD, BT_TOWER3, BT_TOWER4, BT_TOWER5, LiveRuleset, MARKET_BUY_LOT, RT_STONE,
    RT_WOOD, UT_A_ARCHER, UT_E_ARCHER, UT_E_ENGINEER, UT_E_XBOW, UT_S_BALLISTA, UT_S_MANGONEL,
};

/// Exact OpenSHC `ActionGateOpenOrClose` (`0x004654F0`) window during which a manually opened
/// gate stays open before checking enemy proximity again.
pub const GATE_OPEN_TICKS: f64 = 600.0;

/// Extra stone needed for a bastion's 1 high-wall connector tile + 5-tile flight of stairs
/// (matching `bastion.py`: `0.5 + 5 * 0.5 = 3.0` stone).
pub const BASTION_STAIR_STONE: u32 = 3;

/// Distance (tiles) within which enemy melee/assault presence suppresses safe stone repair.
const IMMEDIATE_MELEE_REPAIR_BLOCK_TILES: f64 = 10.0;

/// Nearest enemy threat info for a single castle gatehouse.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct GateThreat {
    /// Distance in tiles from the gatehouse to the nearest enemy threat.
    pub distance: f64,
    /// Fastest approaching enemy speed in tiles per 100 ticks (matching `UnitSpec::speed`).
    pub max_enemy_speed: f64,
}

impl GateThreat {
    #[inline]
    pub const fn new(distance: f64, max_enemy_speed: f64) -> Self {
        Self {
            distance,
            max_enemy_speed,
        }
    }
}

/// Live fortress & perimeter snapshot fed into `plan_castle`.
///
/// Notice there is intentionally NO `tick` field: zero-timer invariance holds by construction.
#[derive(Debug, Clone, PartialEq)]
pub struct CastleSnapshot {
    pub gold: u32,
    pub stone: u32,
    pub wood: u32,
    pub has_market: bool,
    pub own_defense_turrets: u32,
    pub own_square_towers: u32,
    pub own_round_towers: u32,
    pub uncovered_moat_tiles: u32,
    pub total_moat_tiles: u32,
    pub enemy_count: u32,
    pub enemy_siege_engines: u32,
    pub enemy_ranged_count: u32,
    pub enemy_melee_count: u32,
    pub enemy_cavalry_count: u32,
    pub mounted_ballistas: u32,
    pub mounted_mangonels: u32,
    pub active_combat_threat_ratio: f64,
    pub standing_engineers_guild: bool,
    pub gate_threat_distances: Vec<GateThreat>,
    /// Number of damaged towers/gates awaiting stone repair (`GCT_REPAIR_TOWER`).
    pub damaged_fortification_count: u32,
    /// Nearest enemy distance to our fortress core (`INFINITY` when none; inferred from gates if unset).
    pub nearest_enemy_distance: f64,
    /// Gate open duration in game ticks (defaults to exact OpenSHC `GATE_OPEN_TICKS = 600.0`).
    pub gate_open_ticks: f64,
}

impl Default for CastleSnapshot {
    fn default() -> Self {
        Self {
            gold: 0,
            stone: 0,
            wood: 0,
            has_market: false,
            own_defense_turrets: 0,
            own_square_towers: 0,
            own_round_towers: 0,
            uncovered_moat_tiles: 0,
            total_moat_tiles: 0,
            enemy_count: 1,
            enemy_siege_engines: 0,
            enemy_ranged_count: 0,
            enemy_melee_count: 0,
            enemy_cavalry_count: 0,
            mounted_ballistas: 0,
            mounted_mangonels: 0,
            active_combat_threat_ratio: 0.0,
            standing_engineers_guild: false,
            gate_threat_distances: Vec::new(),
            damaged_fortification_count: 0,
            nearest_enemy_distance: f64::INFINITY,
            gate_open_ticks: GATE_OPEN_TICKS,
        }
    }
}

/// Pure, balance-agnostic fortress & gate plan produced from `(CastleSnapshot, LiveRuleset, PersonalityProfile)`.
#[derive(Debug, Clone, PartialEq)]
pub struct CastlePlan {
    pub target_defense_turrets: u32,
    pub target_heavy_towers: u32,
    /// Preferred heavy tower type (`BT_TOWER4` Square or `BT_TOWER5` Round) chosen via live HP-per-stone.
    pub preferred_heavy_tower_bt: u16,
    /// HP-per-stone-equivalent efficiency of `preferred_heavy_tower_bt`.
    pub preferred_heavy_tower_hp_per_stone: f64,
    pub target_ballistas: u32,
    pub target_mangonels: u32,
    pub want_stone_purchase_for_fortress: bool,
    /// Stone quantity to purchase for fortress construction/repair — ALWAYS a multiple of `MARKET_BUY_LOT = 5`.
    pub stone_buy_lots: u32,
    /// Stone reserved for repairing damaged towers/gates when no enemy is in immediate melee range.
    pub repair_priority_stone_reserve: u32,
    /// Per-gate arrival-time safety flags (`distance * 100 / max_enemy_speed > gate_open_ticks`).
    pub safe_to_open_gates: Vec<bool>,
}

/// Computes arrival ETA in game ticks for an enemy at `distance` tiles moving at `speed_tiles_per_100t`.
#[inline]
pub fn gate_arrival_eta_ticks(distance: f64, speed_tiles_per_100t: f64) -> f64 {
    if !distance.is_finite() {
        return f64::INFINITY;
    }
    if distance <= 0.0 {
        return 0.0;
    }
    if !speed_tiles_per_100t.is_finite() || speed_tiles_per_100t <= 0.0 {
        return f64::INFINITY;
    }
    distance * 100.0 / speed_tiles_per_100t
}

/// Arrival-time gate safety check: safe iff no approaching enemy can reach the gate within `gate_open_ticks`.
#[inline]
pub fn is_gate_safe_to_open(threat: GateThreat, gate_open_ticks: f64) -> bool {
    if threat.distance <= 0.0 {
        return false;
    }
    let window = if gate_open_ticks.is_finite() && gate_open_ticks > 0.0 {
        gate_open_ticks
    } else {
        GATE_OPEN_TICKS
    };
    gate_arrival_eta_ticks(threat.distance, threat.max_enemy_speed) > window
}

/// Evaluates HP per stone-equivalent cost for a tower type (`BT_TOWER4` / `BT_TOWER5`) using `LiveRuleset`.
fn tower_hp_per_stone(bt: u16, rules: &LiveRuleset) -> f64 {
    let cost = rules.building_cost(bt);
    let stone_price = rules.market_buy_price(RT_STONE).max(1.0);
    let total_stone_equiv = (cost.stone as f64)
        + (cost.gold as f64) / stone_price
        + (cost.wood as f64) * rules.market_buy_price(RT_WOOD) / stone_price;
    let denom = total_stone_equiv.max(1.0);
    rules.building_hp(bt) / denom
}

/// Gold needed to buy missing stone (in exact `MARKET_BUY_LOT = 5` batches) + direct building gold.
fn extra_gold_for_stone_structure(
    stone_need: u32,
    direct_gold: u32,
    available_stone: u32,
    has_market: bool,
    rules: &LiveRuleset,
) -> Option<f64> {
    let missing_stone = stone_need.saturating_sub(available_stone);
    if missing_stone > 0 && !has_market {
        return None;
    }
    let buy_stone = missing_stone.div_ceil(MARKET_BUY_LOT) * MARKET_BUY_LOT;
    Some(direct_gold as f64 + (buy_stone as f64) * rules.market_buy_price(RT_STONE))
}

/// Computes the pure-Rust fortress, tower, mounted-battery, stone-logistics, and gate-safety plan.
pub fn plan_castle(
    snap: &CastleSnapshot,
    rules: &LiveRuleset,
    profile: &PersonalityProfile,
) -> CastlePlan {
    let bias = profile.tower_investment_bias;
    let stone_buy = rules.market_buy_price(RT_STONE).max(1.0);
    let own_heavy_towers = snap.own_square_towers + snap.own_round_towers;
    let total_owned_towers = snap.own_defense_turrets + own_heavy_towers;

    // 1. Gate safety via smooth arrival-time check (NEVER a fixed 50-tile cliff!)
    let gate_window = if snap.gate_open_ticks.is_finite() && snap.gate_open_ticks > 0.0 {
        snap.gate_open_ticks
    } else {
        GATE_OPEN_TICKS
    };
    let safe_to_open_gates: Vec<bool> = snap
        .gate_threat_distances
        .iter()
        .map(|&gt| is_gate_safe_to_open(gt, gate_window))
        .collect();

    // 2. Nearest enemy distance for safe stone repair prioritization
    let min_gate_dist = snap
        .gate_threat_distances
        .iter()
        .map(|g| g.distance)
        .filter(|d| d.is_finite())
        .fold(f64::INFINITY, f64::min);
    let nearest_enemy = if snap.nearest_enemy_distance.is_finite() {
        snap.nearest_enemy_distance.min(min_gate_dist)
    } else {
        min_gate_dist
    };

    // Repair priority stone reserve: reserve stone when towers/gates are damaged (or under ranged
    // pressure) AND no enemy is in immediate melee range (`> 10` tiles).
    let repair_priority_stone_reserve = if nearest_enemy <= IMMEDIATE_MELEE_REPAIR_BLOCK_TILES {
        0
    } else if snap.damaged_fortification_count > 0 {
        let per_repair = (rules.building_cost(BT_TOWER3).stone / 2).max(5);
        (snap.damaged_fortification_count * per_repair).min(30)
    } else if total_owned_towers > 0 && snap.active_combat_threat_ratio > 0.25 {
        (total_owned_towers.min(4) * 5).min(20)
    } else {
        0
    };

    // 3. Compare Square Tower (BT_TOWER4) vs Round Tower (BT_TOWER5) via live HP-per-stone
    let eff4 = tower_hp_per_stone(BT_TOWER4, rules);
    let eff5 = tower_hp_per_stone(BT_TOWER5, rules);
    let cost4 = rules.building_cost(BT_TOWER4);
    let cost5 = rules.building_cost(BT_TOWER5);

    let emergency_unit_cost = rules
        .effective_unit_full_cost(UT_A_ARCHER, false)
        .min(rules.effective_unit_full_cost(UT_E_ARCHER, false))
        .max(12.0);
    let safety_gold_floor = 2.0 * emergency_unit_cost;

    let can_afford_bt5 = extra_gold_for_stone_structure(
        cost5.stone + BASTION_STAIR_STONE,
        cost5.gold,
        snap.stone,
        snap.has_market,
        rules,
    )
    .is_some_and(|need| (snap.gold as f64) >= need + safety_gold_floor);
    let can_afford_bt4 = extra_gold_for_stone_structure(
        cost4.stone + BASTION_STAIR_STONE,
        cost4.gold,
        snap.stone,
        snap.has_market,
        rules,
    )
    .is_some_and(|need| (snap.gold as f64) >= need + safety_gold_floor);

    let (preferred_heavy_tower_bt, preferred_heavy_tower_hp_per_stone) =
        if eff5 >= eff4 && (can_afford_bt5 || !can_afford_bt4 || snap.active_combat_threat_ratio < 0.75) {
            (BT_TOWER5, eff5)
        } else {
            (BT_TOWER4, eff4)
        };

    let heavy_cost = rules.building_cost(preferred_heavy_tower_bt);
    let heavy_tower_stone = heavy_cost.stone + BASTION_STAIR_STONE;
    let heavy_tower_gold_equiv = (heavy_tower_stone as f64) * stone_buy + (heavy_cost.gold as f64);

    // 4. Defense Turrets (BT_TOWER3 + 5-tile stairs covering uncovered moat/perimeter arcs)
    let turret_cost = rules.building_cost(BT_TOWER3);
    let turret_stone = turret_cost.stone + BASTION_STAIR_STONE;
    let turret_gold_equiv = ((turret_stone as f64) * stone_buy + (turret_cost.gold as f64)).max(1.0);

    // Archer/Xbow reach determines how much perimeter/moat arc one Defense Turret covers
    let defender_range = rules
        .unit_spec(UT_E_XBOW)
        .range
        .max(rules.unit_spec(UT_E_ARCHER).range)
        .max(24.0);
    let moat_tiles_per_turret = (1.6 * defender_range).max(24.0);

    let liquid_fortress_gold = (snap.stone.saturating_sub(repair_priority_stone_reserve) as f64)
        * stone_buy
        + if snap.has_market {
            (snap.gold as f64 - safety_gold_floor).max(0.0)
        } else {
            0.0
        };

    let uncovered_turrets_needed = if snap.uncovered_moat_tiles > 0 {
        (((snap.uncovered_moat_tiles as f64) / moat_tiles_per_turret).ceil() * bias)
            .round()
            .max(1.0) as u32
    } else if snap.total_moat_tiles == 0
        && snap.enemy_count > 0
        && snap.own_defense_turrets == 0
        && liquid_fortress_gold >= 2.0 * turret_gold_equiv
    {
        // Baseline early perimeter anchor when rich and moat is not yet dug
        ((1.0 + 0.5 * (snap.enemy_count.saturating_sub(1).min(4) as f64)) * bias)
            .round()
            .clamp(1.0, 4.0) as u32
    } else {
        0
    };

    let pressure_turret_bonus = if snap.enemy_ranged_count + snap.enemy_melee_count >= 25
        && liquid_fortress_gold >= 3.0 * turret_gold_equiv
    {
        1
    } else {
        0
    };

    let max_turrets = (4 + snap.enemy_count.min(4) * 2).min(10);
    let affordable_new_turrets = if snap.has_market {
        (liquid_fortress_gold / turret_gold_equiv).floor().max(0.0) as u32
    } else {
        snap.stone.saturating_sub(repair_priority_stone_reserve) / turret_stone.max(1)
    };
    let desired_new_turrets =
        (uncovered_turrets_needed + pressure_turret_bonus).min(affordable_new_turrets);
    let target_defense_turrets = snap
        .own_defense_turrets
        .saturating_add(desired_new_turrets)
        .min(max_turrets.max(snap.own_defense_turrets));

    // 5. Mounted Ballistas (anti-siege & anti-cavalry priority #1) and Mangonels (anti-infantry #2)
    let eng_cost = rules.effective_unit_full_cost(UT_E_ENGINEER, false);
    let ballista_unit_total = rules.siege_engine_gold_equiv(UT_S_BALLISTA)
        + (LiveRuleset::siege_crew_required(UT_S_BALLISTA) as f64) * eng_cost;
    let mangonel_unit_total = rules.siege_engine_gold_equiv(UT_S_MANGONEL)
        + (LiveRuleset::siege_crew_required(UT_S_MANGONEL) as f64) * eng_cost;
    let guild_overhead = if snap.standing_engineers_guild {
        0.0
    } else {
        rules.building_gold_equivalent(BT_ENGINEERSGUILD)
    };

    // Remaining liquid wealth after committing at most 1 priority defense turret
    let reserved_for_turret = if target_defense_turrets > snap.own_defense_turrets {
        turret_gold_equiv
    } else {
        0.0
    };
    let battery_budget = (liquid_fortress_gold - reserved_for_turret - guild_overhead).max(0.0);

    // Raw tactical demand for Ballistas:
    // - Scales with enemy_count (2 baseline for alternating reload coverage like battery.py),
    //   enemy_siege_engines (hard counter), and enemy_cavalry_count (anti-harass vs Horse Archers/Knights).
    let siege_demand = (snap.enemy_siege_engines as f64 * 0.65).ceil();
    let cav_demand = if snap.enemy_cavalry_count >= 4 {
        ((snap.enemy_cavalry_count as f64) / 8.0).ceil().min(3.0)
    } else {
        0.0
    };
    let base_ballista_need = if snap.enemy_count > 0 {
        (1.5 + 0.5 * (snap.enemy_count.min(4) as f64)).max(2.0)
    } else {
        0.0
    };
    let desired_ballistas = ((base_ballista_need + siege_demand + cav_demand) * bias)
        .round()
        .clamp(0.0, 6.0) as u32;

    // Raw tactical demand for Mangonels (secondary anti-massed-infantry):
    let enemy_infantry = snap.enemy_melee_count + snap.enemy_ranged_count;
    let desired_mangonels = if enemy_infantry >= 20 {
        (((enemy_infantry as f64 - 12.0) / 22.0) * bias)
            .floor()
            .clamp(1.0, 3.0) as u32
    } else {
        0
    };

    // Compute how many additional mounted engines (and heavy towers to host them!) we can afford.
    // OpenSHC rule: max 1 mounted engine per Square/Round Tower (`BT_TOWER4`/`BT_TOWER5`).
    let mut rem_budget = battery_budget;
    let mut free_heavy_slots =
        own_heavy_towers.saturating_sub(snap.mounted_ballistas + snap.mounted_mangonels);

    let mut target_ballistas = snap.mounted_ballistas;
    while target_ballistas < desired_ballistas {
        let tower_add = if free_heavy_slots > 0 {
            0.0
        } else {
            heavy_tower_gold_equiv
        };
        let step_cost = ballista_unit_total + tower_add;
        // Require a healthy buffer unless we already have the heavy tower or enemy siege is active
        let min_ratio = if free_heavy_slots > 0 || snap.enemy_siege_engines > 0 {
            1.0
        } else {
            1.35
        };
        if rem_budget >= step_cost * min_ratio && (snap.has_market || free_heavy_slots > 0 || snap.stone >= heavy_tower_stone) {
            rem_budget -= step_cost;
            free_heavy_slots = free_heavy_slots.saturating_sub(1);
            target_ballistas += 1;
        } else {
            break;
        }
    }

    let mut target_mangonels = snap.mounted_mangonels;
    // Only add Mangonels once primary anti-siege Ballista floor (>= 1) is satisfied
    if target_ballistas >= 1 {
        while target_mangonels < desired_mangonels {
            let tower_add = if free_heavy_slots > 0 {
                0.0
            } else {
                heavy_tower_gold_equiv
            };
            let step_cost = mangonel_unit_total + tower_add;
            if rem_budget >= step_cost * 1.25 && (snap.has_market || free_heavy_slots > 0 || snap.stone >= heavy_tower_stone) {
                rem_budget -= step_cost;
                free_heavy_slots = free_heavy_slots.saturating_sub(1);
                target_mangonels += 1;
            } else {
                break;
            }
        }
    }

    let target_heavy_towers = own_heavy_towers.max(target_ballistas + target_mangonels);

    // 6. Stone purchasing for fortress (ALWAYS exact multiples of MARKET_BUY_LOT = 5!)
    let need_turret_stone = if target_defense_turrets > snap.own_defense_turrets {
        turret_stone
    } else {
        0
    };
    let need_heavy_stone = if target_heavy_towers > own_heavy_towers {
        heavy_tower_stone
    } else {
        0
    };
    let next_fortress_stone_need =
        repair_priority_stone_reserve + need_turret_stone.max(need_heavy_stone);
    let stone_deficit = next_fortress_stone_need.saturating_sub(snap.stone);
    let lot_cost = rules.market_lot_buy_cost(RT_STONE);

    let stone_buy_lots = if snap.has_market && stone_deficit > 0 && lot_cost > 0.0 {
        let spendable_gold = (snap.gold as f64 - safety_gold_floor).max(0.0);
        let lots_needed = stone_deficit.div_ceil(MARKET_BUY_LOT);
        let lots_affordable = (spendable_gold / lot_cost).floor().max(0.0) as u32;
        lots_needed.min(lots_affordable) * MARKET_BUY_LOT
    } else {
        0
    };

    CastlePlan {
        target_defense_turrets,
        target_heavy_towers,
        preferred_heavy_tower_bt,
        preferred_heavy_tower_hp_per_stone,
        target_ballistas,
        target_mangonels,
        want_stone_purchase_for_fortress: stone_buy_lots > 0,
        stone_buy_lots,
        repair_priority_stone_reserve,
        safe_to_open_gates,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::json_lite::parse;
    use crate::rules::{UT_E_KNIGHT, UT_E_SWORD, UT_E_XBOW};

    fn ascension_rules() -> LiveRuleset {
        let raw = include_str!("../../../ai/corpus/presets/ascension_1_2_0.json");
        LiveRuleset::from_json(&parse(raw).unwrap())
    }

    #[test]
    fn test_castle_zero_timer_invariance() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();
        let snap = CastleSnapshot {
            gold: 3000,
            stone: 20,
            wood: 40,
            has_market: true,
            uncovered_moat_tiles: 100,
            total_moat_tiles: 120,
            enemy_count: 2,
            enemy_siege_engines: 2,
            enemy_cavalry_count: 8,
            standing_engineers_guild: true,
            gate_threat_distances: vec![GateThreat::new(45.0, 9.35)],
            ..Default::default()
        };
        let reference = plan_castle(&snap, &rules, &profile);
        for _tick in [0u64, 100, 1000, 50_000] {
            assert_eq!(plan_castle(&snap, &rules, &profile), reference);
        }
    }

    #[test]
    fn test_arrival_time_gate_safety_no_50_tile_cliff() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();
        let knight_spd = rules.unit_spec(UT_E_KNIGHT).speed; // ~9.35 tiles/100t
        let sword_spd = rules.unit_spec(UT_E_SWORD).speed; // 2.50 tiles/100t
        let xbow_spd = rules.unit_spec(UT_E_XBOW).speed; // ~4.17 tiles/100t

        // At 40 tiles:
        // - Knight ETA = 40*100/9.346 = 428 ticks <= 600 -> UNSAFE (false)
        // - Euro Swordsman ETA = 40*100/2.5 = 1600 ticks > 600 -> SAFE (true)
        // - Crossbowman ETA = 40*100/4.167 = 960 ticks > 600 -> SAFE (true)
        // At 51 tiles (past old hardcoded 50 cliff!):
        // - Knight ETA = 51*100/9.346 = 545.7 ticks <= 600 -> STILL UNSAFE (false)!
        // At 60 tiles:
        // - Knight ETA = 60*100/9.346 = 642 ticks > 600 -> SAFE (true)!
        let snap = CastleSnapshot {
            gate_threat_distances: vec![
                GateThreat::new(40.0, knight_spd),
                GateThreat::new(40.0, sword_spd),
                GateThreat::new(40.0, xbow_spd),
                GateThreat::new(51.0, knight_spd),
                GateThreat::new(60.0, knight_spd),
            ],
            ..Default::default()
        };
        let plan = plan_castle(&snap, &rules, &profile);
        assert_eq!(plan.safe_to_open_gates, vec![false, true, true, false, true]);
    }

    #[test]
    fn test_heavy_tower_preference_adapts_to_live_hp_per_stone() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();
        let rich = CastleSnapshot {
            gold: 10_000,
            stone: 50,
            has_market: true,
            enemy_count: 2,
            standing_engineers_guild: true,
            ..Default::default()
        };

        // Vanilla: BT_TOWER5 (2000/40 = 50.0) > BT_TOWER4 (1600/35 = 45.7) -> Round Tower
        let pv = plan_castle(&rich, &van, &profile);
        assert_eq!(pv.preferred_heavy_tower_bt, BT_TOWER5);

        // Ascension: BT_TOWER5 (3600/40 = 90.0) > BT_TOWER4 (2000/25 = 80.0) -> Round Tower
        let pa = plan_castle(&rich, &asc, &profile);
        assert_eq!(pa.preferred_heavy_tower_bt, BT_TOWER5);
        assert!(pa.preferred_heavy_tower_hp_per_stone > pv.preferred_heavy_tower_hp_per_stone);

        // Custom mod where Square Tower gives better HP/stone (2600 / 20 = 130 vs Round 3000 / 40 = 75)
        let custom = LiveRuleset::from_json(
            &parse(r#"{"building_costs": {"77": [0, 20, 0, 0, 0]}, "building_hp": {"77": 2600, "78": 3000}}"#).unwrap(),
        );
        let pc = plan_castle(&rich, &custom, &profile);
        assert_eq!(pc.preferred_heavy_tower_bt, BT_TOWER4);
    }

    #[test]
    fn test_start_gold_ladder_and_stone_lot_multiples() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        // 0g start: zero fortress demand, zero stone buy
        let p0 = plan_castle(
            &CastleSnapshot {
                gold: 0,
                stone: 0,
                has_market: false,
                uncovered_moat_tiles: 80,
                ..Default::default()
            },
            &rules,
            &profile,
        );
        assert_eq!(p0.target_defense_turrets, 0);
        assert_eq!(p0.target_heavy_towers, 0);
        assert_eq!(p0.target_ballistas, 0);
        assert_eq!(p0.stone_buy_lots, 0);
        assert!(!p0.want_stone_purchase_for_fortress);

        // 10,000g start: builds Defense Turrets + Heavy Towers + Ballistas + Mangonels (vs massed infantry)
        let p10k = plan_castle(
            &CastleSnapshot {
                gold: 10_000,
                stone: 10,
                wood: 80,
                has_market: true,
                uncovered_moat_tiles: 180,
                total_moat_tiles: 180,
                enemy_count: 2,
                enemy_siege_engines: 3,
                enemy_melee_count: 35,
                enemy_cavalry_count: 10,
                standing_engineers_guild: true,
                ..Default::default()
            },
            &rules,
            &profile,
        );
        assert!(p10k.target_defense_turrets >= 2);
        assert!(p10k.target_heavy_towers >= 2);
        assert!(p10k.target_ballistas >= 2);
        assert!(p10k.target_mangonels >= 1);
        assert!(p10k.want_stone_purchase_for_fortress);
        assert_eq!(p10k.stone_buy_lots % MARKET_BUY_LOT, 0);
        assert!(p10k.target_ballistas + p10k.target_mangonels <= p10k.target_heavy_towers);
    }

    #[test]
    fn test_repair_reserve_suppressed_when_enemy_in_melee_range() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        let safe_snap = CastleSnapshot {
            own_defense_turrets: 2,
            damaged_fortification_count: 2,
            nearest_enemy_distance: 45.0,
            ..Default::default()
        };
        assert!(plan_castle(&safe_snap, &rules, &profile).repair_priority_stone_reserve >= 10);

        let melee_snap = CastleSnapshot {
            nearest_enemy_distance: 5.0,
            ..safe_snap
        };
        assert_eq!(plan_castle(&melee_snap, &rules, &profile).repair_priority_stone_reserve, 0);
    }
}
