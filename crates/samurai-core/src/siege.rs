//! Zero-timer, fortification-and-cost-driven siege coordinator.
//!
//! Strictly obeys:
//! 1. **Zero-timer invariance** (`SiegeSnapshot` has NO `tick` field).
//! 2. **Live-ruleset adaptation** — computes Trebuchet vs Catapult standoff advantage, structural
//!    rock damage per gold, crew costs, Portable Shield escorts, Battering Ram viability (respecting
//!    OpenSHC water moat blocking!), and stone ammo reserves directly from `LiveRuleset`.

use crate::profile::{PersonalityProfile, ROLE_SIEGE_BREACH};
use crate::rules::{
    BT_ENGINEERSGUILD, BT_GATEHOUSELARGE, BT_TOWER4, LiveRuleset, RT_STONE, UT_A_ASSASSIN,
    UT_A_SLAVE, UT_E_ARCHER, UT_E_ENGINEER, UT_E_LADDER, UT_E_XBOW, UT_S_BALLISTA,
    UT_S_BATTERINGRAM, UT_S_CATAPULT, UT_S_MANGONEL, UT_S_SHIELD, UT_S_TREBUCHET,
};

/// Live siege & enemy-fortification snapshot fed into `plan_siege`.
///
/// Notice there is intentionally NO `tick` field: zero-timer invariance holds by construction.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct SiegeSnapshot {
    pub gold: u32,
    pub stone: u32,
    pub wood: u32,
    pub iron: u32,
    pub has_market: bool,
    pub has_engineers_guild: bool,
    pub free_peasants: u32,
    pub standing_engineers: u32,
    pub mounted_ballistas: u32,
    pub mounted_mangonels: u32,
    pub planned_ballistas: u32,
    pub planned_mangonels: u32,
    pub active_catapults: u32,
    pub active_trebuchets: u32,
    pub active_shields: u32,
    pub active_rams: u32,
    pub own_ranged_count: u32,
    pub own_assault_melee_count: u32,
    pub enemy_towers: u32,
    pub enemy_walls: u32,
    pub enemy_gatehouses: u32,
    pub enemy_has_moat: bool,
    pub enemy_tower_ballistas: u32,
    pub enemy_ranged_on_walls: u32,
    pub settled: bool,
    /// `#414` Number of water moat tiles blocking the shortest assault corridor (`0` inferred from `enemy_has_moat`).
    pub enemy_moat_tiles: u32,
    /// `#414` Enemy economic buildings standing outside walls (used to evaluate `starve_outer_eco`).
    pub enemy_outer_eco_buildings: u32,
    /// Distance in tiles from staging area to enemy wall face.
    pub distance_to_enemy_walls: f64,
    /// Whether Assassins can be hired/deployed (`ladder_assassin` breach route).
    pub has_assassins_available: bool,
    /// Whether Slaves / cheap moat-fillers can be hired (`moat_fill` breach route).
    pub has_slaves_available: bool,
}

/// `#414` Evaluated fortress breach route comparing live gold cost, ETA ticks, and expected losses.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct BreachRoute {
    pub strategy: &'static str,
    pub feasible: bool,
    pub gold_cost: f64,
    pub eta_ticks: f64,
    pub expected_losses_gold: f64,
    pub score: f64,
}

/// Complete pure-Rust siege engineering, fortress breach solver (`#414`), & emplacement planner (`#419`).
#[derive(Debug, Clone, PartialEq)]
pub struct SiegePlan {
    pub want_engineers_guild: bool,
    pub target_engineers: u32,
    pub target_catapults: u32,
    pub target_trebuchets: u32,
    pub target_portable_shields: u32,
    pub target_battering_rams: u32,
    /// Stone reserved for active stone-firing engines using live `siege_ammo_refill_stone` (`10`).
    pub stone_ammo_reserve: u32,
    /// Live stand-off margin: `trebuchet_range - enemy_ranged_reach` from `LiveRuleset`.
    pub trebuchet_standoff_advantage: f64,
    /// Dynamic Catapult-to-Trebuchet preference ratio (`> 1.0` favors Catapults, `< 1.0` favors Trebuchets).
    pub catapult_to_trebuchet_ratio: f64,
    /// `#414` Chosen multi-path breach strategy (`"moat_fill"`, `"trebuchet_towers"`,
    /// `"catapult_wall"`, `"ram_shields"`, `"ladder_assassin"`, `"starve_outer_eco"`, or `"direct_assault"`).
    pub breach_strategy: &'static str,
    /// `#414` All 6 evaluated breach routes ranked highest score first.
    pub breach_routes: Vec<BreachRoute>,
    /// `#419` Primary Trebuchet target class at live standoff range.
    pub trebuchet_target_kind: &'static str,
    /// `#419` Primary Catapult target class along shortest safe breach corridor.
    pub catapult_target_kind: &'static str,
    /// `#419` Recommended Trebuchet emplacement standoff range (live `UT_S_TREBUCHET.range - margin`).
    pub trebuchet_standoff_range: f64,
    /// `#419` Recommended Catapult emplacement range (live `UT_S_CATAPULT.range - 4.0` overshoot offset).
    pub catapult_standoff_range: f64,
    /// `#419` Exact Portable Shield escort count needed for artillery, moat fillers, and ranged squads.
    pub shield_escort_count: u32,
}

/// Computes the pure-Rust siege coordinator plan from `(SiegeSnapshot, LiveRuleset, PersonalityProfile)`.
pub fn plan_siege(
    snap: &SiegeSnapshot,
    rules: &LiveRuleset,
    profile: &PersonalityProfile,
) -> SiegePlan {
    let siege_affinity = profile.role_affinity[ROLE_SIEGE_BREACH];
    let eng_cost = rules.effective_unit_full_cost(UT_E_ENGINEER, false).max(10.0);

    // 1. Live ranges & costs from LiveRuleset (adapts automatically to Vanilla vs Ascension vs custom mods!)
    let treb_range = rules.unit_spec(UT_S_TREBUCHET).range;
    let cat_range = rules.unit_spec(UT_S_CATAPULT).range;
    let enemy_ranged_reach = rules
        .unit_spec(UT_E_XBOW)
        .range
        .max(rules.unit_spec(UT_E_ARCHER).range)
        .max(20.0);

    let trebuchet_standoff_advantage = treb_range - enemy_ranged_reach;
    let catapult_standoff_advantage = cat_range - enemy_ranged_reach;

    let cat_cost = rules.siege_engine_gold_equiv(UT_S_CATAPULT)
        + (LiveRuleset::siege_crew_required(UT_S_CATAPULT) as f64) * eng_cost;
    let treb_cost = rules.siege_engine_gold_equiv(UT_S_TREBUCHET)
        + (LiveRuleset::siege_crew_required(UT_S_TREBUCHET) as f64) * eng_cost;
    let shield_cost = rules.siege_engine_gold_equiv(UT_S_SHIELD)
        + (LiveRuleset::siege_crew_required(UT_S_SHIELD) as f64) * eng_cost;
    let ram_cost = rules.siege_engine_gold_equiv(UT_S_BATTERINGRAM)
        + (LiveRuleset::siege_crew_required(UT_S_BATTERINGRAM) as f64) * eng_cost;

    let cat_dmg = rules.siege_rock_damage(UT_S_CATAPULT).max(1.0);
    let treb_dmg = rules.siege_rock_damage(UT_S_TREBUCHET).max(1.0);

    // Evaluate Catapult vs Trebuchet value per gold from live range margin, rock damage, mobility,
    // and enemy moat/tower profile.
    let treb_range_mult = if trebuchet_standoff_advantage >= 24.0 {
        1.35
    } else if trebuchet_standoff_advantage >= 12.0 {
        1.0 + 0.35 * ((trebuchet_standoff_advantage - 12.0) / 12.0)
    } else {
        (0.55 + 0.45 * (trebuchet_standoff_advantage / 12.0).clamp(-0.5, 1.0)).max(0.25)
    };
    let cat_range_mult = if catapult_standoff_advantage >= 18.0 {
        1.15
    } else if catapult_standoff_advantage >= 5.0 {
        0.85 + 0.30 * ((catapult_standoff_advantage - 5.0) / 13.0)
    } else {
        0.65
    };
    // Catapults have mobility & lower stone/gold overhead; Trebuchets shine against moated heavy towers
    let moat_treb_bonus = if snap.enemy_has_moat { 1.25 } else { 1.0 };
    let tower_treb_bonus = 1.0 + (snap.enemy_towers.min(5) as f64) * 0.08;
    let cat_mobility_bonus = 1.45;

    let treb_value = (treb_dmg * treb_range_mult * moat_treb_bonus * tower_treb_bonus) / treb_cost.max(1.0);
    let cat_value = (cat_dmg * cat_range_mult * cat_mobility_bonus) / cat_cost.max(1.0);
    let catapult_to_trebuchet_ratio = (cat_value / treb_value.max(1e-6)).clamp(0.15, 6.0);

    // 2. Engineers' Guild desire (cost-driven, ZERO tick gate!)
    let guild_cost = rules.building_cost(BT_ENGINEERSGUILD);
    let guild_gold_need = guild_cost.gold as f64
        + if snap.wood >= guild_cost.wood {
            0.0
        } else if snap.has_market {
            (guild_cost.wood - snap.wood) as f64 * rules.market_buy_price(crate::rules::RT_WOOD)
        } else {
            f64::INFINITY
        };
    let fort_pressure =
        snap.enemy_towers + snap.enemy_gatehouses + u32::from(snap.enemy_walls >= 10);
    let tower_crew_need = snap.mounted_ballistas.max(snap.planned_ballistas)
        + snap.mounted_mangonels.max(snap.planned_mangonels);

    let want_engineers_guild = !snap.has_engineers_guild
        && (snap.settled || tower_crew_need > 0 || fort_pressure > 0)
        && (snap.gold as f64) >= guild_gold_need + 2.0 * eng_cost;

    // 3. Budget available for field siege (leave a safety buffer of 2 engineers + small gold cushion)
    let tower_ballistas_total = snap.mounted_ballistas.max(snap.planned_ballistas);
    let tower_mangonels_total = snap.mounted_mangonels.max(snap.planned_mangonels);
    let tower_engineers_needed = tower_ballistas_total
        * LiveRuleset::siege_crew_required(UT_S_BALLISTA)
        + tower_mangonels_total * LiveRuleset::siege_crew_required(UT_S_MANGONEL);

    let missing_tower_eng = tower_engineers_needed.saturating_sub(snap.standing_engineers);
    let tower_eng_gold = (missing_tower_eng as f64) * eng_cost;
    let guild_reserve = if want_engineers_guild {
        guild_gold_need
    } else {
        0.0
    };
    let mut field_budget = ((snap.gold as f64) - guild_reserve - tower_eng_gold).max(0.0);
    if !snap.has_engineers_guild && !want_engineers_guild {
        field_budget = 0.0;
    }

    // 4. Field Artillery (Catapults + Trebuchets) driven by observed enemy fortifications & live costs
    let fort_intensity = (snap.enemy_towers as f64) * 0.9
        + (snap.enemy_gatehouses as f64) * 0.65
        + ((snap.enemy_walls as f64) / 25.0).min(2.5)
        + if snap.enemy_has_moat { 0.8 } else { 0.0 };

    let raw_artillery_slots = if fort_intensity <= 0.25 {
        0
    } else {
        ((fort_intensity * 0.65 * siege_affinity).ceil() as u32).clamp(1, 6)
    };

    // Split artillery slots between Catapults and Trebuchets using `catapult_to_trebuchet_ratio`
    let cat_share = catapult_to_trebuchet_ratio / (1.0 + catapult_to_trebuchet_ratio);
    let mut desired_cats = ((raw_artillery_slots as f64) * cat_share).round() as u32;
    let mut desired_trebs = raw_artillery_slots.saturating_sub(desired_cats);
    // Ensure at least 1 Trebuchet if enemy has moat + multiple towers and Trebuchet has positive standoff
    if snap.enemy_has_moat
        && snap.enemy_towers >= 2
        && trebuchet_standoff_advantage >= 10.0
        && desired_trebs == 0
        && raw_artillery_slots >= 2
    {
        desired_trebs = 1;
        desired_cats = raw_artillery_slots - 1;
    }

    let mut target_catapults = snap.active_catapults;
    let mut target_trebuchets = snap.active_trebuchets;

    // Allocate affordable new artillery engines cleanly
    let can_pay_stone = |eng_ut: u16, gold_avail: f64| -> bool {
        let c = rules.siege_engine_cost(eng_ut);
        if c.stone > snap.stone && !snap.has_market {
            return false;
        }
        let total = if eng_ut == UT_S_TREBUCHET {
            treb_cost
        } else {
            cat_cost
        };
        gold_avail >= total * 1.15
    };

    // Prioritize higher value-per-gold artillery first
    let prefer_cat_first = catapult_to_trebuchet_ratio >= 1.0;
    for round in 0..2 {
        let do_cat = (round == 0 && prefer_cat_first) || (round == 1 && !prefer_cat_first);
        if do_cat {
            while target_catapults < desired_cats && can_pay_stone(UT_S_CATAPULT, field_budget) {
                field_budget -= cat_cost;
                target_catapults += 1;
            }
        } else {
            while target_trebuchets < desired_trebs && can_pay_stone(UT_S_TREBUCHET, field_budget) {
                field_budget -= treb_cost;
                target_trebuchets += 1;
            }
        }
    }

    // 5. Portable Shields (`UT_S_SHIELD = 60`): counter wall archers/crossbows & enemy Tower Ballistas
    let missile_pressure = snap.enemy_ranged_on_walls + snap.enemy_tower_ballistas * 6 + snap.enemy_towers * 3;
    let own_escort_need = (snap.own_ranged_count / 6)
        + target_catapults
        + target_trebuchets
        + snap.enemy_tower_ballistas;
    let desired_shields = if missile_pressure > 0 && own_escort_need > 0 {
        (((own_escort_need as f64) * siege_affinity.clamp(0.6, 1.5)).round() as u32).clamp(1, 8)
    } else {
        0
    };
    let mut target_portable_shields = snap.active_shields;
    while target_portable_shields < desired_shields && field_budget >= shield_cost * 1.1 {
        let sc = rules.siege_engine_cost(UT_S_SHIELD);
        if sc.wood > snap.wood && !snap.has_market {
            break;
        }
        field_budget -= shield_cost;
        target_portable_shields += 1;
    }

    // 6. Battering Rams (`UT_S_BATTERINGRAM = 59`): ONLY when no moat blocks them, enemy has
    //    gatehouses/walls, we have assault melee to exploit the breach, and Tower Ballistas aren't overwhelming.
    let ram_viable = !snap.enemy_has_moat
        && (snap.enemy_gatehouses > 0 || snap.enemy_walls >= 15)
        && snap.own_assault_melee_count >= 10
        && (snap.enemy_tower_ballistas == 0 || target_portable_shields >= 2);
    let desired_rams = if ram_viable {
        ((1.0 + (snap.enemy_gatehouses.saturating_sub(1) as f64) * 0.5) * siege_affinity)
            .round()
            .clamp(1.0, 2.0) as u32
    } else {
        0
    };
    let mut target_battering_rams = snap.active_rams;
    while target_battering_rams < desired_rams && field_budget >= ram_cost * 1.2 {
        let rc = rules.siege_engine_cost(UT_S_BATTERINGRAM);
        if (rc.wood > snap.wood || rc.iron > snap.iron) && !snap.has_market {
            break;
        }
        field_budget -= ram_cost;
        target_battering_rams += 1;
    }

    // 7. Target Engineers: crew for mounted tower engines + field siege + safety reserve, capped by affordability
    let field_engineers_needed = target_catapults * LiveRuleset::siege_crew_required(UT_S_CATAPULT)
        + target_trebuchets * LiveRuleset::siege_crew_required(UT_S_TREBUCHET)
        + target_portable_shields * LiveRuleset::siege_crew_required(UT_S_SHIELD)
        + target_battering_rams * LiveRuleset::siege_crew_required(UT_S_BATTERINGRAM);

    let total_crew_needed = tower_engineers_needed + field_engineers_needed;
    let safety_reserve = if total_crew_needed > 0 && (snap.gold as f64) >= guild_reserve + 4.0 * eng_cost {
        2
    } else {
        0
    };
    let raw_target_eng = total_crew_needed + safety_reserve;
    let affordable_new_eng = if snap.has_engineers_guild || want_engineers_guild {
        (((snap.gold as f64 - guild_reserve).max(0.0)) / eng_cost).floor() as u32
    } else {
        0
    };
    let target_engineers = snap
        .standing_engineers
        .max(raw_target_eng.min(snap.standing_engineers + affordable_new_eng));

    // 8. Stone ammo reserve using live `siege_ammo_refill_stone` (10) × active stone engines
    //    (scales refill count when half-ammo like Ascension `shots=10` is active!)
    let active_stone_engines = snap.active_catapults + snap.active_trebuchets;
    let refills_per_engine = if rules.siege_ammo_refill_shots < 15 { 2 } else { 1 };
    let stone_ammo_reserve =
        active_stone_engines * rules.siege_ammo_refill_stone * refills_per_engine;

    // 9. #414 Multi-Path Fortress Breach Solver & #419 Emplacement Planner
    let (
        breach_strategy,
        breach_routes,
        trebuchet_target_kind,
        catapult_target_kind,
        trebuchet_standoff_range,
        catapult_standoff_range,
        shield_escort_count,
    ) = plan_fortress_breach(
        snap,
        rules,
        profile,
        treb_cost,
        cat_cost,
        shield_cost,
        ram_cost,
        trebuchet_standoff_advantage,
        catapult_standoff_advantage,
        target_catapults,
        target_trebuchets,
        target_portable_shields,
    );

    SiegePlan {
        want_engineers_guild,
        target_engineers,
        target_catapults,
        target_trebuchets,
        target_portable_shields,
        target_battering_rams,
        stone_ammo_reserve,
        trebuchet_standoff_advantage,
        catapult_to_trebuchet_ratio,
        breach_strategy,
        breach_routes,
        trebuchet_target_kind,
        catapult_target_kind,
        trebuchet_standoff_range,
        catapult_standoff_range,
        shield_escort_count,
    }
}

/// `#414` & `#419` Compares all 6 breach routes (`moat_fill`, `trebuchet_towers`, `catapult_wall`,
/// `ram_shields`, `ladder_assassin`, `starve_outer_eco`) strictly from live `LiveRuleset` costs,
/// structural HP, shot cycles, and OpenSHC moat/ballista physics, plus emits emplacement plans.
#[allow(clippy::too_many_arguments)]
fn plan_fortress_breach(
    snap: &SiegeSnapshot,
    rules: &LiveRuleset,
    profile: &PersonalityProfile,
    treb_cost: f64,
    cat_cost: f64,
    shield_cost: f64,
    ram_cost: f64,
    treb_standoff_adv: f64,
    cat_standoff_adv: f64,
    target_catapults: u32,
    target_trebuchets: u32,
    target_portable_shields: u32,
) -> (
    &'static str,
    Vec<BreachRoute>,
    &'static str,
    &'static str,
    f64,
    f64,
    u32,
) {
    let stone_price = rules.market_buy_price(RT_STONE).max(1.0);
    let refill_cost = (rules.siege_ammo_refill_stone as f64) * stone_price;
    let shots_per_refill = (rules.siege_ammo_refill_shots.max(1)) as f64;
    let dist = if snap.distance_to_enemy_walls > 0.0 {
        snap.distance_to_enemy_walls
    } else {
        80.0
    };
    let enemy_fire_factor = (snap.enemy_ranged_on_walls as f64) * 18.0
        + (snap.enemy_tower_ballistas as f64) * 140.0
        + (snap.enemy_towers as f64) * 35.0;

    let fortified =
        snap.enemy_towers > 0 || snap.enemy_walls > 0 || snap.enemy_gatehouses > 0 || snap.enemy_has_moat;

    // 1. moat_fill: Slaves/diggers + Portable Shields clear a 6-tile wide corridor through moat
    let moat_tiles = if snap.enemy_moat_tiles > 0 {
        snap.enemy_moat_tiles
    } else if snap.enemy_has_moat {
        12
    } else {
        0
    };
    let slave_cost = rules.effective_unit_full_cost(UT_A_SLAVE, false).max(5.0);
    let diggers_needed = (moat_tiles.min(18) * 2).max(8) as f64;
    let moat_shields = if enemy_fire_factor > 50.0 { 3.0 } else { 1.0 };
    let moat_feasible = snap.enemy_has_moat && (snap.has_slaves_available || snap.settled);
    let moat_cost = diggers_needed * slave_cost + moat_shields * shield_cost;
    let moat_eta = dist * rules.unit_pace_ticks_per_tile(UT_A_SLAVE).min(20.0)
        + (moat_tiles as f64) * 140.0; // OpenSHC: 4 dig cycles per moat tile!
    let moat_loss = (enemy_fire_factor * 0.35 * (moat_eta / 800.0)).min(moat_cost * 0.9);

    // 2. trebuchet_towers: Trebuchets smash towers/ballistas from live standoff range
    let tower_hp = rules.building_hp(BT_TOWER4).max(1000.0);
    let treb_dmg = rules.siege_rock_damage(UT_S_TREBUCHET).max(1.0);
    let treb_shots = ((snap.enemy_towers.clamp(1, 3) as f64) * tower_hp / treb_dmg).ceil();
    let treb_cycle = (rules.shot_cycle_ticks(UT_S_TREBUCHET).max(200)) as f64;
    let treb_count = target_trebuchets.max(2) as f64;
    let treb_ammo_cost = (treb_shots / shots_per_refill).ceil() * refill_cost;
    let treb_shields = (snap.enemy_tower_ballistas.clamp(1, 4) as f64) * 1.5;
    let treb_feasible = snap.enemy_towers > 0 || snap.enemy_gatehouses > 0 || snap.enemy_walls > 0;
    let treb_total_cost = treb_count * treb_cost + treb_ammo_cost + treb_shields * shield_cost;
    let treb_eta = 450.0 + (treb_shots / treb_count) * treb_cycle;
    let treb_exposure = if treb_standoff_adv >= 12.0 {
        0.12 + 0.12 * (snap.enemy_tower_ballistas as f64)
    } else {
        0.55
    };
    let treb_loss = (treb_total_cost * treb_exposure).min(treb_total_cost);

    // 3. catapult_wall: Catapults breach shortest safe stone wall segment (4-tile overshoot offset)
    let wall_breach_hp = 1200.0; // ~4 adjacent stone wall tiles opened into a breach corridor
    let cat_dmg = rules.siege_rock_damage(UT_S_CATAPULT).max(1.0);
    let cat_shots = (wall_breach_hp / cat_dmg).ceil();
    let cat_cycle = (rules.shot_cycle_ticks(UT_S_CATAPULT).max(180)) as f64;
    let cat_count = target_catapults.max(2) as f64;
    let cat_ammo_cost = (cat_shots / shots_per_refill).ceil() * refill_cost;
    let cat_shields = (if enemy_fire_factor > 60.0 { 2.0 } else { 1.0 })
        + (snap.enemy_tower_ballistas.min(3) as f64);
    let cat_feasible = snap.enemy_walls > 0 || snap.enemy_gatehouses > 0 || snap.enemy_towers > 0;
    let cat_total_cost = cat_count * cat_cost + cat_ammo_cost + cat_shields * shield_cost;
    let cat_eta = dist * rules.unit_pace_ticks_per_tile(UT_S_CATAPULT).min(40.0)
        + (cat_shots / cat_count) * cat_cycle;
    let cat_exposure = if cat_standoff_adv >= 10.0 {
        0.20 + 0.15 * (snap.enemy_tower_ballistas as f64)
    } else {
        0.65
    };
    let cat_loss = (cat_total_cost * cat_exposure).min(cat_total_cost);

    // 4. ram_shields: Battering Ram + Portable Shields smash gatehouse/wall (BLOCKED BY MOAT!)
    let ram_feasible = !snap.enemy_has_moat && (snap.enemy_gatehouses > 0 || snap.enemy_walls > 0);
    let gate_hp = rules.building_hp(BT_GATEHOUSELARGE).max(1000.0);
    let ram_total_cost = ram_cost + 3.0 * shield_cost;
    let ram_eta = dist * rules.unit_pace_ticks_per_tile(UT_S_BATTERINGRAM).min(40.0)
        + (gate_hp / 80.0) * 40.0;
    let ram_loss = if snap.enemy_tower_ballistas > 0 {
        // OpenSHC: Tower Ballista deals 20,000 dmg to Battering Rams!
        ram_total_cost * (0.45 + 0.25 * (snap.enemy_tower_ballistas.min(3) as f64)).min(1.0)
    } else {
        ram_total_cost * 0.18
    };

    // 5. ladder_assassin: Stealth Assassins / Laddermen climb unmoated walls (BLOCKED BY MOAT!)
    let assassin_cost = rules.effective_unit_full_cost(UT_A_ASSASSIN, false).max(30.0);
    let ladder_cost = rules.effective_unit_full_cost(UT_E_LADDER, false).max(4.0);
    let lad_feasible = !snap.enemy_has_moat
        && (snap.enemy_walls > 0 || snap.enemy_gatehouses > 0)
        && snap.has_assassins_available;
    let lad_total_cost = 12.0 * assassin_cost + 6.0 * ladder_cost;
    let lad_eta = dist * rules.unit_pace_ticks_per_tile(UT_A_ASSASSIN).min(20.0) + 180.0;
    let lad_loss = (enemy_fire_factor * 0.45).min(lad_total_cost * 0.95);

    // 6. starve_outer_eco: Burn & raid exposed outer eco when breaching is prohibitively expensive
    let starve_feasible = snap.enemy_outer_eco_buildings >= 3;
    let starve_cost = 12.0 * slave_cost + 4.0 * rules.effective_unit_full_cost(UT_E_ARCHER, false);
    let starve_eta = dist * 14.0 + 350.0;
    let starve_loss = (enemy_fire_factor * 0.12).min(starve_cost * 0.5);

    let score_route = |feasible: bool, cost: f64, eta: f64, loss: f64, strategic_bonus: f64| -> f64 {
        if !feasible {
            return 0.0;
        }
        let denom = (cost + 1.35 * loss + 0.35 * eta).max(50.0);
        (100_000.0 * strategic_bonus) / denom
    };

    let siege_bias = profile.role_affinity[ROLE_SIEGE_BREACH].clamp(0.5, 2.0);
    let mut routes = vec![
        BreachRoute {
            strategy: "moat_fill",
            feasible: moat_feasible,
            gold_cost: moat_cost,
            eta_ticks: moat_eta,
            expected_losses_gold: moat_loss,
            score: score_route(
                moat_feasible,
                moat_cost,
                moat_eta,
                moat_loss,
                if snap.enemy_has_moat && snap.enemy_towers <= 2 { 1.35 } else { 1.05 },
            ),
        },
        BreachRoute {
            strategy: "trebuchet_towers",
            feasible: treb_feasible,
            gold_cost: treb_total_cost,
            eta_ticks: treb_eta,
            expected_losses_gold: treb_loss,
            score: score_route(
                treb_feasible,
                treb_total_cost,
                treb_eta,
                treb_loss,
                siege_bias * if snap.enemy_towers >= 2 { 1.55 } else { 1.05 },
            ),
        },
        BreachRoute {
            strategy: "catapult_wall",
            feasible: cat_feasible,
            gold_cost: cat_total_cost,
            eta_ticks: cat_eta,
            expected_losses_gold: cat_loss,
            score: score_route(
                cat_feasible,
                cat_total_cost,
                cat_eta,
                cat_loss,
                siege_bias * if snap.enemy_walls >= 15 && !snap.enemy_has_moat { 1.45 } else { 1.15 },
            ),
        },
        BreachRoute {
            strategy: "ram_shields",
            feasible: ram_feasible,
            gold_cost: ram_total_cost,
            eta_ticks: ram_eta,
            expected_losses_gold: ram_loss,
            score: score_route(
                ram_feasible,
                ram_total_cost,
                ram_eta,
                ram_loss,
                if snap.enemy_gatehouses > 0 && snap.enemy_tower_ballistas == 0 { 1.35 } else { 0.90 },
            ),
        },
        BreachRoute {
            strategy: "ladder_assassin",
            feasible: lad_feasible,
            gold_cost: lad_total_cost,
            eta_ticks: lad_eta,
            expected_losses_gold: lad_loss,
            score: score_route(
                lad_feasible,
                lad_total_cost,
                lad_eta,
                lad_loss,
                if snap.enemy_ranged_on_walls <= 12 { 1.30 } else { 0.85 },
            ),
        },
        BreachRoute {
            strategy: "starve_outer_eco",
            feasible: starve_feasible,
            gold_cost: starve_cost,
            eta_ticks: starve_eta,
            expected_losses_gold: starve_loss,
            score: score_route(
                starve_feasible,
                starve_cost,
                starve_eta,
                starve_loss,
                if snap.enemy_outer_eco_buildings >= 6 && (snap.gold < 1200 || snap.enemy_tower_ballistas >= 3) {
                    1.65
                } else {
                    0.70
                },
            ),
        },
    ];

    routes.sort_by(|a, b| {
        b.score
            .total_cmp(&a.score)
            .then_with(|| a.strategy.cmp(b.strategy))
    });

    let breach_strategy = if !fortified {
        "direct_assault"
    } else {
        routes
            .iter()
            .find(|r| r.feasible && r.score > 0.0)
            .map_or("direct_assault", |r| r.strategy)
    };

    // #419 Emplacement targeting & live standoff ranges
    let trebuchet_target_kind = if snap.enemy_tower_ballistas > 0 || snap.enemy_towers > 0 {
        "towers_and_ballistas"
    } else if snap.enemy_gatehouses > 0 {
        "gatehouse"
    } else if snap.enemy_outer_eco_buildings > 0 {
        "economy_clusters"
    } else {
        "none"
    };
    let catapult_target_kind = if snap.enemy_walls > 0 {
        "wall_breach_shortest_safe_path"
    } else if snap.enemy_gatehouses > 0 {
        "gatehouse"
    } else if snap.enemy_towers > 0 {
        "towers"
    } else {
        "none"
    };

    let trebuchet_standoff_range = (rules.unit_spec(UT_S_TREBUCHET).range - 3.0).max(20.0);
    // OpenSHC Catapult longitudinal scatter overshoots by ~4 tiles on average -> aim 4 tiles short!
    let catapult_standoff_range = (rules.unit_spec(UT_S_CATAPULT).range - 4.0).max(16.0);
    let shield_escort_count = target_portable_shields.max(
        if fortified && (snap.enemy_ranged_on_walls > 0 || snap.enemy_tower_ballistas > 0) {
            (target_catapults + target_trebuchets + snap.enemy_tower_ballistas + u32::from(snap.enemy_has_moat))
                .clamp(1, 8)
        } else {
            0
        },
    );

    (
        breach_strategy,
        routes,
        trebuchet_target_kind,
        catapult_target_kind,
        trebuchet_standoff_range,
        catapult_standoff_range,
        shield_escort_count,
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::json_lite::parse;

    fn ascension_rules() -> LiveRuleset {
        let raw = include_str!("../../../ai/corpus/presets/ascension_1_2_0.json");
        LiveRuleset::from_json(&parse(raw).unwrap())
    }

    #[test]
    fn test_siege_zero_timer_invariance() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();
        let snap = SiegeSnapshot {
            gold: 3000,
            stone: 30,
            wood: 40,
            has_market: true,
            has_engineers_guild: true,
            free_peasants: 15,
            planned_ballistas: 2,
            own_ranged_count: 24,
            own_assault_melee_count: 20,
            enemy_towers: 3,
            enemy_walls: 40,
            enemy_gatehouses: 2,
            enemy_ranged_on_walls: 18,
            settled: true,
            ..Default::default()
        };
        let reference = plan_siege(&snap, &rules, &profile);
        for _tick in [0u64, 100, 5_000, 100_000] {
            assert_eq!(plan_siege(&snap, &rules, &profile), reference);
        }
    }

    #[test]
    fn test_vanilla_vs_ascension_trebuchet_range_and_cost_adaptation() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        let snap = SiegeSnapshot {
            gold: 5000,
            stone: 40,
            wood: 60,
            iron: 10,
            has_market: true,
            has_engineers_guild: true,
            free_peasants: 20,
            planned_ballistas: 2,
            active_catapults: 1,
            active_trebuchets: 1,
            own_ranged_count: 25,
            own_assault_melee_count: 20,
            enemy_towers: 3,
            enemy_walls: 35,
            enemy_gatehouses: 2,
            enemy_has_moat: true,
            enemy_ranged_on_walls: 20,
            settled: true,
            ..Default::default()
        };

        let pv = plan_siege(&snap, &van, &profile);
        let pa = plan_siege(&snap, &asc, &profile);

        // Vanilla: Trebuchet range 85 - Xbow 54 = 31.0; Ascension: 68 - 40 = 28.0
        assert!((pv.trebuchet_standoff_advantage - 31.0).abs() < 1e-9);
        assert!((pa.trebuchet_standoff_advantage - 28.0).abs() < 1e-9);

        // Ascension hikes Trebuchet cost (250g+15s+3*100g=760g vs Vanilla 240g) faster than Catapult
        // -> catapult_to_trebuchet_ratio rises automatically!
        assert!(pa.catapult_to_trebuchet_ratio > pv.catapult_to_trebuchet_ratio);

        // Stone ammo reserve: Vanilla 2 active * 10 * 1 = 20; Ascension half-ammo 2 active * 10 * 2 = 40
        assert_eq!(pv.stone_ammo_reserve, 20);
        assert_eq!(pa.stone_ammo_reserve, 40);

        // Moat blocks Battering Rams on both balances!
        assert_eq!(pv.target_battering_rams, 0);
        assert_eq!(pa.target_battering_rams, 0);

        // Custom mod nerfing Trebuchet range from 85 to 52 shifts ratio strongly toward Catapults!
        let nerf = LiveRuleset::from_json(
            &parse(r#"{"units": {"40": {"range": 52, "gold": 300}}}"#).unwrap(),
        );
        let pn = plan_siege(&snap, &nerf, &profile);
        assert!(pn.trebuchet_standoff_advantage < 0.0);
        assert!(pn.catapult_to_trebuchet_ratio > pv.catapult_to_trebuchet_ratio * 2.0);
    }

    #[test]
    fn test_0g_vs_10k_gold_and_battering_ram_without_moat() {
        let rules = LiveRuleset::vanilla_default();
        let profile = PersonalityProfile::default();

        // 0g start: zero guild, zero engines, zero engineers
        let p0 = plan_siege(&SiegeSnapshot::default(), &rules, &profile);
        assert!(!p0.want_engineers_guild);
        assert_eq!(p0.target_engineers, 0);
        assert_eq!(p0.target_catapults, 0);
        assert_eq!(p0.target_trebuchets, 0);
        assert_eq!(p0.target_portable_shields, 0);
        assert_eq!(p0.target_battering_rams, 0);

        // 10k rich assault vs unmoated fortified gatehouse: wants guild, artillery, shields, AND rams!
        let p10k = plan_siege(
            &SiegeSnapshot {
                gold: 10_000,
                stone: 40,
                wood: 80,
                iron: 10,
                has_market: true,
                has_engineers_guild: false,
                free_peasants: 25,
                planned_ballistas: 2,
                own_ranged_count: 24,
                own_assault_melee_count: 24,
                enemy_towers: 3,
                enemy_walls: 40,
                enemy_gatehouses: 2,
                enemy_has_moat: false,
                enemy_ranged_on_walls: 18,
                settled: true,
                ..Default::default()
            },
            &rules,
            &profile,
        );
        assert!(p10k.want_engineers_guild);
        assert!(p10k.target_catapults + p10k.target_trebuchets >= 2);
        assert!(p10k.target_portable_shields >= 2);
        assert!(p10k.target_battering_rams >= 1);
        assert!(p10k.target_engineers >= 10);
    }

    #[test]
    fn test_414_419_multi_path_fortress_breach_solver_and_emplacement() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        // Fully walled + moated fortress: ram_shields & ladder_assassin MUST be infeasible;
        // trebuchet_towers / moat_fill / catapult_wall are feasible and ranked cleanly!
        let walled_moated = SiegeSnapshot {
            gold: 6000,
            stone: 50,
            wood: 80,
            has_market: true,
            has_engineers_guild: true,
            free_peasants: 20,
            own_ranged_count: 24,
            own_assault_melee_count: 24,
            enemy_towers: 4,
            enemy_walls: 50,
            enemy_gatehouses: 2,
            enemy_has_moat: true,
            enemy_moat_tiles: 14,
            enemy_tower_ballistas: 2,
            enemy_ranged_on_walls: 24,
            enemy_outer_eco_buildings: 2,
            distance_to_enemy_walls: 90.0,
            has_assassins_available: true,
            has_slaves_available: true,
            settled: true,
            ..Default::default()
        };

        for rules in [&van, &asc] {
            let p = plan_siege(&walled_moated, rules, &profile);
            assert_eq!(p.breach_routes.len(), 6);
            assert!(
                !p.breach_routes.iter().find(|r| r.strategy == "ram_shields").unwrap().feasible,
                "OpenSHC: moat blocks Battering Rams!"
            );
            assert!(
                !p.breach_routes.iter().find(|r| r.strategy == "ladder_assassin").unwrap().feasible,
                "OpenSHC: moat blocks Ladders & Assassins!"
            );
            assert!(matches!(
                p.breach_strategy,
                "moat_fill" | "trebuchet_towers" | "catapult_wall"
            ));
            assert_eq!(p.trebuchet_target_kind, "towers_and_ballistas");
            assert_eq!(p.catapult_target_kind, "wall_breach_shortest_safe_path");
            assert!(p.shield_escort_count >= 2);
        }

        // Verify live standoff emplacement ranges adapt between Vanilla (85/75) and Ascension (68/57)!
        let pv = plan_siege(&walled_moated, &van, &profile);
        let pa = plan_siege(&walled_moated, &asc, &profile);
        assert!((pv.trebuchet_standoff_range - 82.0).abs() < 1e-9);
        assert!((pa.trebuchet_standoff_range - 65.0).abs() < 1e-9);
        assert!((pv.catapult_standoff_range - 71.0).abs() < 1e-9);
        assert!((pa.catapult_standoff_range - 53.0).abs() < 1e-9);

        // Unmoated gatehouse without tower ballistas makes ram_shields & ladder_assassin feasible!
        let unmoated = SiegeSnapshot {
            enemy_has_moat: false,
            enemy_tower_ballistas: 0,
            enemy_ranged_on_walls: 6,
            ..walled_moated
        };
        let pu = plan_siege(&unmoated, &van, &profile);
        assert!(pu.breach_routes.iter().find(|r| r.strategy == "ram_shields").unwrap().feasible);
        assert!(pu.breach_routes.iter().find(|r| r.strategy == "ladder_assassin").unwrap().feasible);

        // Low gold + heavy enemy tower ballistas + rich exposed outer eco prefers starve_outer_eco!
        let starve = SiegeSnapshot {
            gold: 600,
            enemy_towers: 4,
            enemy_walls: 40,
            enemy_gatehouses: 2,
            enemy_has_moat: true,
            enemy_tower_ballistas: 4,
            enemy_ranged_on_walls: 30,
            enemy_outer_eco_buildings: 12,
            has_slaves_available: true,
            settled: true,
            ..Default::default()
        };
        let ps = plan_siege(&starve, &van, &profile);
        assert_eq!(ps.breach_strategy, "starve_outer_eco");
    }
}
