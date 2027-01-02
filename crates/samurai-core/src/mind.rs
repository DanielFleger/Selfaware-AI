//! Unified pure-Rust strategic/tactical decision orchestrator (`mind.rs`).
//!
//! Parses a single JSON snapshot (`rules`, `profile`, `eco`, `tax_rations`, `castle`,
//! `military`, `siege`) -> executes `plan_economy`, `plan_tax_and_rations`, `plan_castle`,
//! `plan_military`, and `plan_siege` -> emits a single compact, deterministic JSON plan with
//! human-readable `explain`, `timing_us`, and `abi_version`.
//!
//! Strictly ignores any extraneous `"tick"` keys in JSON inputs: identical live states always
//! yield bit-for-bit identical strategic decisions!

use std::time::Instant;

use crate::ABI_VERSION;
use crate::castle::{CastlePlan, CastleSnapshot, GateThreat, plan_castle};
use crate::economy::{
    DepositSite, EcoPlan, EcoSnapshot, TaxRationPlan, plan_economy, plan_tax_and_rations,
};
use crate::json_lite::Json;
use crate::micro::{
    EnemyUnitMicro, FriendlyUnitMicro, HazardKind, HazardZone, MicroPlan, MicroSnapshot, TilePos,
    plan_micro,
};
use crate::military::{
    ApproachVector, EnemyBuildingIntel, EnemyIntel, HomeThreat, MilitaryPlan, MilitarySnapshot,
    UnitCount, plan_military,
};
use crate::profile::PersonalityProfile;
use crate::rules::{LiveRuleset, NUM_WEAPON_SLOTS};
use crate::siege::{SiegePlan, SiegeSnapshot, plan_siege};

/// Inputs to `plan_tax_and_rations` parsed from optional `"tax_rations"` (or `"eco"`) section.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct TaxRationInput {
    pub food_stock: u32,
    pub food_produced_monthly: f64,
    pub other_weekly_pop_change: i32,
    pub growing: bool,
    pub use_ai_food_discount: bool,
}

impl Default for TaxRationInput {
    fn default() -> Self {
        Self {
            food_stock: 20,
            food_produced_monthly: 10.0,
            other_weekly_pop_change: 0,
            growing: false,
            use_ai_food_discount: false,
        }
    }
}

/// Complete parsed input bundle for the pure-Rust AI brain (ZERO `tick` field!).
#[derive(Debug, Clone, PartialEq)]
pub struct MindInput {
    pub rules: LiveRuleset,
    pub profile: PersonalityProfile,
    pub eco: EcoSnapshot,
    pub tax_rations: TaxRationInput,
    pub castle: CastleSnapshot,
    pub military: MilitarySnapshot,
    pub siege: SiegeSnapshot,
    pub micro: MicroSnapshot,
    /// When `true`, forces `"timing_us": 0` for bit-identical serialized output in determinism checks.
    pub deterministic: bool,
    /// Whether `siege.planned_ballistas` / `siege.planned_mangonels` were explicitly supplied.
    siege_explicit_planned: bool,
    /// Whether `siege.settled` was explicitly supplied.
    siege_explicit_settled: bool,
    /// Whether `micro.settled` was explicitly supplied.
    micro_explicit_settled: bool,
}

/// Pure, deterministic unified decision bundle across all 6 runtime pillars.
#[derive(Debug, Clone, PartialEq)]
pub struct MindDecision {
    pub profile_id: String,
    pub eco: EcoPlan,
    pub tax_rations: TaxRationPlan,
    pub castle: CastlePlan,
    pub military: MilitaryPlan,
    pub siege: SiegePlan,
    pub micro: MicroPlan,
    pub explain: String,
}

impl MindInput {
    /// Parses a `MindInput` from a `Json` root object.
    ///
    /// Missing sections default cleanly and inherit shared castle/resource fields from `eco`
    /// so thin Python/FFI callers never need to duplicate common state fields.
    pub fn from_json(root: &Json) -> Result<Self, String> {
        if root.as_obj().is_none() {
            return Err("mind input root must be a JSON object".to_string());
        }

        let rules = match root.get("rules") {
            Some(r) if !r.is_null() => LiveRuleset::from_json(r),
            _ => LiveRuleset::vanilla_default(),
        };

        let profile = match root.get("profile") {
            Some(p) if !p.is_null() => PersonalityProfile::from_json(p)?,
            _ => PersonalityProfile::default(),
        };

        let deterministic = root
            .get("deterministic")
            .and_then(Json::as_bool)
            .unwrap_or(false);

        let eco = parse_eco_snapshot(root.get("eco"));
        let tax_rations = parse_tax_ration_input(root.get("tax_rations"), root.get("eco"));
        let castle = parse_castle_snapshot(root.get("castle"), &eco);
        let military = parse_military_snapshot(root.get("military"), &eco);
        let (siege, siege_explicit_planned, siege_explicit_settled) =
            parse_siege_snapshot(root.get("siege"), &eco, &castle);
        let (micro, micro_explicit_settled) = parse_micro_snapshot(root.get("micro"), &eco);

        Ok(Self {
            rules,
            profile,
            eco,
            tax_rations,
            castle,
            military,
            siege,
            micro,
            deterministic,
            siege_explicit_planned,
            siege_explicit_settled,
            micro_explicit_settled,
        })
    }
}

/// Runs all 5 pure-Rust planners deterministically from a `MindInput`.
pub fn decide(input: &MindInput) -> MindDecision {
    let eco_plan = plan_economy(&input.eco, &input.rules, &input.profile);
    let tax_plan = plan_tax_and_rations(
        input.eco.population,
        input.eco.popularity,
        input.tax_rations.food_stock,
        input.tax_rations.food_produced_monthly,
        input.tax_rations.other_weekly_pop_change,
        input.tax_rations.growing,
        input.tax_rations.use_ai_food_discount,
        &input.rules,
    );
    let castle_plan = plan_castle(&input.castle, &input.rules, &input.profile);
    let military_plan = plan_military(&input.military, &input.rules, &input.profile);

    // Couple castle & eco outputs cleanly into siege when not explicitly overridden by caller
    let mut siege_snap = input.siege.clone();
    if !input.siege_explicit_planned {
        siege_snap.planned_ballistas = castle_plan.target_ballistas;
        siege_snap.planned_mangonels = castle_plan.target_mangonels;
    }
    if !input.siege_explicit_settled {
        siege_snap.settled = eco_plan.settled;
    }
    let siege_plan = plan_siege(&siege_snap, &input.rules, &input.profile);

    let mut micro_snap = input.micro.clone();
    if !input.micro_explicit_settled {
        micro_snap.settled = eco_plan.settled;
    }
    let micro_plan = plan_micro(&micro_snap, &input.rules, &input.profile);

    let top_recruit = military_plan
        .recruit_orders
        .first()
        .map(|o| format!("u{}x{}({})", o.unit_type, o.count, o.source.as_str()))
        .unwrap_or_else(|| "none".to_string());

    let explain = format!(
        "settled={} fear={} tax={} rat={} shops={} next_shop={} hov+={} ox={} turrets={} heavy={}({}) bal={} man={} tgt={} wp={:.2} raid={} assault={}({}) risk={:.2} recall={:.2} recruit={} siege=c{}/t{}/s{}/r{} breach={} eng={} micro={}",
        eco_plan.settled,
        eco_plan.target_fear_factor,
        tax_plan.tax_level,
        tax_plan.rations,
        eco_plan.target_weapon_shops,
        eco_plan.next_workshop_kind,
        eco_plan.want_extra_hovels,
        eco_plan.target_ox_tethers,
        castle_plan.target_defense_turrets,
        castle_plan.target_heavy_towers,
        castle_plan.preferred_heavy_tower_bt,
        castle_plan.target_ballistas,
        castle_plan.target_mangonels,
        military_plan.selected_target_id,
        military_plan.win_prob_vs_target,
        military_plan.allow_raid,
        military_plan.allow_assault,
        military_plan.assault_block_reason,
        military_plan.home_risk,
        military_plan.recall_fraction,
        top_recruit,
        siege_plan.target_catapults,
        siege_plan.target_trebuchets,
        siege_plan.target_portable_shields,
        siege_plan.target_battering_rams,
        siege_plan.breach_strategy,
        siege_plan.target_engineers,
        micro_plan.orders.len(),
    );

    MindDecision {
        profile_id: input.profile.id.clone(),
        eco: eco_plan,
        tax_rations: tax_plan,
        castle: castle_plan,
        military: military_plan,
        siege: siege_plan,
        micro: micro_plan,
        explain,
    }
}

impl MindDecision {
    /// Serializes this decision to a canonical `Json` object with given `timing_us`.
    pub fn to_json(&self, timing_us: u64) -> Json {
        let eco_json = Json::object(vec![
            ("settled", Json::Bool(self.eco.settled)),
            ("want_barracks", Json::Bool(self.eco.want_barracks)),
            ("want_armoury", Json::Bool(self.eco.want_armoury)),
            ("want_stables", Json::Bool(self.eco.want_stables)),
            (
                "want_engineers_guild",
                Json::Bool(self.eco.want_engineers_guild),
            ),
            (
                "target_weapon_shops",
                Json::Num(self.eco.target_weapon_shops as f64),
            ),
            (
                "next_workshop_kind",
                Json::Num(self.eco.next_workshop_kind as f64),
            ),
            (
                "next_workshop_roi",
                Json::Num(round4(self.eco.next_workshop_roi)),
            ),
            (
                "workshop_switches",
                Json::object(vec![
                    (
                        "fletcher_ware",
                        Json::Num(self.eco.workshop_switches.fletcher_ware as f64),
                    ),
                    (
                        "blacksmith_ware",
                        Json::Num(self.eco.workshop_switches.blacksmith_ware as f64),
                    ),
                    (
                        "poleturner_ware",
                        Json::Num(self.eco.workshop_switches.poleturner_ware as f64),
                    ),
                ]),
            ),
            (
                "equipment_unit_values",
                Json::array(
                    self.eco
                        .equipment_unit_values
                        .iter()
                        .map(|&v| Json::Num(round4(v)))
                        .collect(),
                ),
            ),
            ("reserved_iron", Json::Num(self.eco.reserved_iron as f64)),
            ("reserved_stone", Json::Num(self.eco.reserved_stone as f64)),
            (
                "reserved_weapons",
                Json::array(
                    self.eco
                        .reserved_weapons
                        .iter()
                        .map(|&v| Json::Num(v as f64))
                        .collect(),
                ),
            ),
            (
                "buy_leather_qty",
                Json::Num(self.eco.buy_leather_qty as f64),
            ),
            (
                "target_fear_factor",
                Json::Num(self.eco.target_fear_factor as f64),
            ),
            (
                "fear_objects_needed",
                Json::Num(self.eco.fear_objects_needed as f64),
            ),
            (
                "defence_chest_floor",
                Json::Num(self.eco.defence_chest_floor as f64),
            ),
            (
                "allow_demolish_gold_buildings",
                Json::Bool(self.eco.allow_demolish_gold_buildings),
            ),
            (
                "want_extra_hovels",
                Json::Num(self.eco.want_extra_hovels as f64),
            ),
            (
                "allow_homebrew_chain",
                Json::Bool(self.eco.allow_homebrew_chain),
            ),
            ("food_kept", Json::Num(self.eco.food_kept as f64)),
            (
                "target_ox_tethers",
                Json::Num(self.eco.target_ox_tethers as f64),
            ),
            (
                "expand_depot_near_freed_deposits",
                Json::Bool(self.eco.expand_depot_near_freed_deposits),
            ),
            (
                "best_expansion_deposit",
                match self.eco.best_expansion_deposit {
                    Some((x, y)) => Json::array(vec![Json::Num(x as f64), Json::Num(y as f64)]),
                    None => Json::Null,
                },
            ),
        ]);

        let tax_json = Json::object(vec![
            ("rations", Json::Num(self.tax_rations.rations as f64)),
            ("tax_level", Json::Num(self.tax_rations.tax_level as f64)),
            (
                "monthly_net_gold",
                Json::Num(round4(self.tax_rations.monthly_net_gold)),
            ),
            (
                "weekly_pop_change",
                Json::Num(self.tax_rations.weekly_pop_change as f64),
            ),
        ]);

        let castle_json = Json::object(vec![
            (
                "target_defense_turrets",
                Json::Num(self.castle.target_defense_turrets as f64),
            ),
            (
                "target_heavy_towers",
                Json::Num(self.castle.target_heavy_towers as f64),
            ),
            (
                "preferred_heavy_tower_bt",
                Json::Num(self.castle.preferred_heavy_tower_bt as f64),
            ),
            (
                "preferred_heavy_tower_hp_per_stone",
                Json::Num(round4(self.castle.preferred_heavy_tower_hp_per_stone)),
            ),
            (
                "target_ballistas",
                Json::Num(self.castle.target_ballistas as f64),
            ),
            (
                "target_mangonels",
                Json::Num(self.castle.target_mangonels as f64),
            ),
            (
                "want_stone_purchase_for_fortress",
                Json::Bool(self.castle.want_stone_purchase_for_fortress),
            ),
            (
                "stone_buy_lots",
                Json::Num(self.castle.stone_buy_lots as f64),
            ),
            (
                "repair_priority_stone_reserve",
                Json::Num(self.castle.repair_priority_stone_reserve as f64),
            ),
            (
                "safe_to_open_gates",
                Json::array(
                    self.castle
                        .safe_to_open_gates
                        .iter()
                        .map(|&b| Json::Bool(b))
                        .collect(),
                ),
            ),
        ]);

        let military_json = Json::object(vec![
            (
                "recruit_orders",
                Json::array(
                    self.military
                        .recruit_orders
                        .iter()
                        .map(|o| {
                            Json::object(vec![
                                ("unit_type", Json::Num(o.unit_type as f64)),
                                ("count", Json::Num(o.count as f64)),
                                ("source", Json::Str(o.source.as_str().to_string())),
                                ("reason_score", Json::Num(round4(o.reason_score))),
                            ])
                        })
                        .collect(),
                ),
            ),
            (
                "current_army_weight",
                Json::Num(round4(self.military.current_army_weight)),
            ),
            (
                "dynamic_army_cap",
                Json::Num(round4(self.military.dynamic_army_cap)),
            ),
            (
                "win_prob_vs_target",
                Json::Num(round4(self.military.win_prob_vs_target)),
            ),
            ("home_risk", Json::Num(round4(self.military.home_risk))),
            ("allow_raid", Json::Bool(self.military.allow_raid)),
            ("allow_assault", Json::Bool(self.military.allow_assault)),
            ("launch_now", Json::Bool(self.military.launch_now)),
            (
                "assault_block_reason",
                Json::Str(self.military.assault_block_reason.to_string()),
            ),
            (
                "selected_target_id",
                Json::Num(self.military.selected_target_id as f64),
            ),
            (
                "target_scores",
                Json::array(
                    self.military
                        .target_scores
                        .iter()
                        .map(|ts| {
                            Json::object(vec![
                                ("player_id", Json::Num(ts.player_id as f64)),
                                ("score", Json::Num(round4(ts.score))),
                                ("win_prob", Json::Num(round4(ts.win_prob))),
                            ])
                        })
                        .collect(),
                ),
            ),
            (
                "secondary_targets",
                Json::array(
                    self.military
                        .secondary_targets
                        .iter()
                        .map(|st| {
                            Json::object(vec![
                                ("player_id", Json::Num(st.player_id as f64)),
                                ("force_fraction", Json::Num(round4(st.force_fraction))),
                                (
                                    "estimated_win_prob",
                                    Json::Num(round4(st.estimated_win_prob)),
                                ),
                            ])
                        })
                        .collect(),
                ),
            ),
            (
                "recall_fraction",
                Json::Num(round4(self.military.recall_fraction)),
            ),
            (
                "min_viable_strike_weight",
                Json::Num(round4(self.military.min_viable_strike_weight)),
            ),
            (
                "priority_raid_targets",
                Json::array(
                    self.military
                        .priority_raid_targets
                        .iter()
                        .map(|rt| {
                            Json::object(vec![
                                ("building_id", Json::Num(rt.building_id as f64)),
                                ("building_type", Json::Num(rt.building_type as f64)),
                                ("priority_score", Json::Num(round4(rt.priority_score))),
                                (
                                    "approach_tile",
                                    Json::array(vec![
                                        Json::Num(rt.approach_tile.0 as f64),
                                        Json::Num(rt.approach_tile.1 as f64),
                                    ]),
                                ),
                                ("fire_raider_score", Json::Num(round4(rt.fire_raider_score))),
                                ("reason", Json::Str(rt.reason.to_string())),
                            ])
                        })
                        .collect(),
                ),
            ),
            (
                "best_flank_entry",
                match self.military.best_flank_entry {
                    Some((x, y)) => Json::array(vec![Json::Num(x as f64), Json::Num(y as f64)]),
                    None => Json::Null,
                },
            ),
            (
                "unit_marginal_utilities",
                Json::array(
                    self.military
                        .unit_marginal_utilities
                        .iter()
                        .map(|u| {
                            Json::object(vec![
                                ("unit_type", Json::Num(u.unit_type as f64)),
                                ("storm", Json::Num(round4(u.storm))),
                                ("raid", Json::Num(round4(u.raid))),
                                ("buildings", Json::Num(round4(u.buildings))),
                                ("defence", Json::Num(round4(u.defence))),
                                ("breach", Json::Num(round4(u.breach))),
                                ("total_per_gold", Json::Num(round4(u.total_per_gold))),
                            ])
                        })
                        .collect(),
                ),
            ),
        ]);

        let siege_json = Json::object(vec![
            (
                "want_engineers_guild",
                Json::Bool(self.siege.want_engineers_guild),
            ),
            (
                "target_engineers",
                Json::Num(self.siege.target_engineers as f64),
            ),
            (
                "target_catapults",
                Json::Num(self.siege.target_catapults as f64),
            ),
            (
                "target_trebuchets",
                Json::Num(self.siege.target_trebuchets as f64),
            ),
            (
                "target_portable_shields",
                Json::Num(self.siege.target_portable_shields as f64),
            ),
            (
                "target_battering_rams",
                Json::Num(self.siege.target_battering_rams as f64),
            ),
            (
                "stone_ammo_reserve",
                Json::Num(self.siege.stone_ammo_reserve as f64),
            ),
            (
                "trebuchet_standoff_advantage",
                Json::Num(round4(self.siege.trebuchet_standoff_advantage)),
            ),
            (
                "catapult_to_trebuchet_ratio",
                Json::Num(round4(self.siege.catapult_to_trebuchet_ratio)),
            ),
            (
                "breach_strategy",
                Json::Str(self.siege.breach_strategy.to_string()),
            ),
            (
                "breach_routes",
                Json::array(
                    self.siege
                        .breach_routes
                        .iter()
                        .map(|br| {
                            Json::object(vec![
                                ("strategy", Json::Str(br.strategy.to_string())),
                                ("feasible", Json::Bool(br.feasible)),
                                ("gold_cost", Json::Num(round4(br.gold_cost))),
                                ("eta_ticks", Json::Num(round4(br.eta_ticks))),
                                (
                                    "expected_losses_gold",
                                    Json::Num(round4(br.expected_losses_gold)),
                                ),
                                ("score", Json::Num(round4(br.score))),
                            ])
                        })
                        .collect(),
                ),
            ),
            (
                "trebuchet_target_kind",
                Json::Str(self.siege.trebuchet_target_kind.to_string()),
            ),
            (
                "catapult_target_kind",
                Json::Str(self.siege.catapult_target_kind.to_string()),
            ),
            (
                "trebuchet_standoff_range",
                Json::Num(round4(self.siege.trebuchet_standoff_range)),
            ),
            (
                "catapult_standoff_range",
                Json::Num(round4(self.siege.catapult_standoff_range)),
            ),
            (
                "shield_escort_count",
                Json::Num(self.siege.shield_escort_count as f64),
            ),
        ]);

        let micro_json = Json::object(vec![
            (
                "orders",
                Json::array(
                    self.micro
                        .orders
                        .iter()
                        .map(|o| {
                            Json::object(vec![
                                ("unit_id", Json::Num(o.unit_id as f64)),
                                ("kind", Json::Str(o.kind.as_str().to_string())),
                                (
                                    "target_tile",
                                    Json::array(vec![
                                        Json::Num(o.target_tile.x as f64),
                                        Json::Num(o.target_tile.y as f64),
                                    ]),
                                ),
                                ("target_unit_id", Json::Num(o.target_unit_id as f64)),
                                ("use_game_move", Json::Bool(o.use_game_move)),
                                (
                                    "unlock_cooldown_ticks",
                                    Json::Num(o.unlock_cooldown_ticks as f64),
                                ),
                            ])
                        })
                        .collect(),
                ),
            ),
            ("want_well", Json::Bool(self.micro.want_well)),
            ("want_water_pot", Json::Bool(self.micro.want_water_pot)),
            ("want_apothecary", Json::Bool(self.micro.want_apothecary)),
        ]);

        Json::object(vec![
            ("abi_version", Json::Num(ABI_VERSION as f64)),
            ("profile_id", Json::Str(self.profile_id.clone())),
            ("eco", eco_json),
            ("tax_rations", tax_json),
            ("castle", castle_json),
            ("military", military_json),
            ("siege", siege_json),
            ("micro", micro_json),
            ("explain", Json::Str(self.explain.clone())),
            ("timing_us", Json::Num(timing_us as f64)),
        ])
    }
}

/// Top-level JSON-in -> JSON-out runtime entrypoint called by `samurai_core_decide_json`.
pub fn decide_json_str(input_str: &str) -> Result<String, String> {
    let t0 = Instant::now();
    let root = Json::parse(input_str)?;
    let mind_in = MindInput::from_json(&root)?;
    let decision = decide(&mind_in);
    let timing_us = if mind_in.deterministic {
        0
    } else {
        t0.elapsed().as_micros() as u64
    };
    Ok(decision.to_json(timing_us).to_json_string())
}

#[inline]
fn round4(v: f64) -> f64 {
    if v.is_finite() {
        (v * 10_000.0).round() / 10_000.0
    } else {
        0.0
    }
}

fn get_u32(node: Option<&Json>, key: &str, default: u32) -> u32 {
    node.and_then(|n| n.get(key))
        .and_then(Json::as_u32)
        .unwrap_or(default)
}

fn get_u16(node: Option<&Json>, key: &str, default: u16) -> u16 {
    node.and_then(|n| n.get(key))
        .and_then(Json::as_u16)
        .unwrap_or(default)
}

fn get_u8(node: Option<&Json>, key: &str, default: u8) -> u8 {
    node.and_then(|n| n.get(key))
        .and_then(Json::as_u32)
        .map(|v| v.min(u8::MAX as u32) as u8)
        .unwrap_or(default)
}

fn get_i8(node: Option<&Json>, key: &str, default: i8) -> i8 {
    node.and_then(|n| n.get(key))
        .and_then(Json::as_i8)
        .unwrap_or(default)
}

fn get_i32(node: Option<&Json>, key: &str, default: i32) -> i32 {
    node.and_then(|n| n.get(key))
        .and_then(Json::as_i64)
        .map(|v| v.clamp(i32::MIN as i64, i32::MAX as i64) as i32)
        .unwrap_or(default)
}

fn get_f64(node: Option<&Json>, key: &str, default: f64) -> f64 {
    node.and_then(|n| n.get(key))
        .and_then(Json::as_f64)
        .unwrap_or(default)
}

fn get_bool(node: Option<&Json>, key: &str, default: bool) -> bool {
    node.and_then(|n| n.get(key))
        .and_then(Json::as_bool)
        .unwrap_or(default)
}

fn parse_weapon_stock(node: Option<&Json>, default: [u32; NUM_WEAPON_SLOTS]) -> [u32; NUM_WEAPON_SLOTS] {
    let mut stock = default;
    if let Some(ws) = node.and_then(|n| n.get("weapon_stock"))
        && let Some(arr) = ws.as_arr()
    {
        for (i, item) in arr.iter().take(NUM_WEAPON_SLOTS).enumerate() {
            if let Some(v) = item.as_u32() {
                stock[i] = v;
            }
        }
    }
    stock
}

fn parse_unit_counts(node: Option<&Json>) -> Vec<UnitCount> {
    let mut out = Vec::new();
    let Some(v) = node else {
        return out;
    };
    match v {
        Json::Arr(items) => {
            for item in items {
                match item {
                    Json::Arr(pair) if pair.len() >= 2 => {
                        if let (Some(ut), Some(cnt)) = (pair[0].as_u16(), pair[1].as_u32())
                            && cnt > 0
                        {
                            out.push(UnitCount::new(ut, cnt));
                        }
                    }
                    Json::Obj(_) => {
                        if let (Some(ut), Some(cnt)) = (
                            item.get("unit_type").and_then(Json::as_u16),
                            item.get("count").and_then(Json::as_u32),
                        ) && cnt > 0
                        {
                            out.push(UnitCount::new(ut, cnt));
                        }
                    }
                    _ => {}
                }
            }
        }
        Json::Obj(pairs) => {
            for (k, val) in pairs {
                if let (Ok(ut), Some(cnt)) = (k.parse::<u16>(), val.as_u32())
                    && cnt > 0
                {
                    out.push(UnitCount::new(ut, cnt));
                }
            }
        }
        _ => {}
    }
    out
}

fn parse_eco_snapshot(node: Option<&Json>) -> EcoSnapshot {
    let d = EcoSnapshot::default();
    EcoSnapshot {
        gold: get_u32(node, "gold", d.gold),
        wood: get_u32(node, "wood", d.wood),
        stone: get_u32(node, "stone", d.stone),
        iron: get_u32(node, "iron", d.iron),
        pitch: get_u32(node, "pitch", d.pitch),
        population: get_u32(node, "population", d.population),
        housing: get_u32(node, "housing", d.housing),
        free_peasants: get_u32(node, "free_peasants", d.free_peasants),
        open_jobs: get_u32(node, "open_jobs", d.open_jobs),
        popularity: get_f64(node, "popularity", d.popularity),
        has_granary: get_bool(node, "has_granary", d.has_granary),
        has_market: get_bool(node, "has_market", d.has_market),
        has_barracks: get_bool(node, "has_barracks", d.has_barracks),
        has_armoury: get_bool(node, "has_armoury", d.has_armoury),
        has_merc_post: get_bool(node, "has_merc_post", d.has_merc_post),
        has_stables: get_bool(node, "has_stables", d.has_stables),
        has_engineers_guild: get_bool(node, "has_engineers_guild", d.has_engineers_guild),
        standing_woodcutters: get_u32(node, "standing_woodcutters", d.standing_woodcutters),
        standing_quarries: get_u32(node, "standing_quarries", d.standing_quarries),
        standing_iron_mines: get_u32(node, "standing_iron_mines", d.standing_iron_mines),
        standing_fletchers: get_u32(node, "standing_fletchers", d.standing_fletchers),
        standing_blacksmiths: get_u32(node, "standing_blacksmiths", d.standing_blacksmiths),
        standing_armourers: get_u32(node, "standing_armourers", d.standing_armourers),
        standing_poleturners: get_u32(node, "standing_poleturners", d.standing_poleturners),
        standing_tanners: get_u32(node, "standing_tanners", d.standing_tanners),
        weapon_stock: parse_weapon_stock(node, d.weapon_stock),
        own_towers: get_u32(node, "own_towers", d.own_towers),
        planned_towers: get_u32(node, "planned_towers", d.planned_towers),
        enemy_count: get_u32(node, "enemy_count", d.enemy_count),
        active_combat_threat_ratio: get_f64(
            node,
            "active_combat_threat_ratio",
            d.active_combat_threat_ratio,
        ),
        monthly_income: get_f64(node, "monthly_income", d.monthly_income),
        uncovered_threat_gold: get_f64(node, "uncovered_threat_gold", d.uncovered_threat_gold),
        planned_wall_stone: get_u32(node, "planned_wall_stone", d.planned_wall_stone),
        planned_tower_bt: get_u16(node, "planned_tower_bt", d.planned_tower_bt),
        active_siege_engines: get_u32(node, "active_siege_engines", d.active_siege_engines),
        standing_dairy_farms: get_u32(node, "standing_dairy_farms", d.standing_dairy_farms),
        avg_shop_walk_stock: get_f64(node, "avg_shop_walk_stock", d.avg_shop_walk_stock),
        avg_shop_walk_armory: get_f64(node, "avg_shop_walk_armory", d.avg_shop_walk_armory),
        quarry_walk_distances: parse_f64_vec(node.and_then(|n| n.get("quarry_walk_distances"))),
        standing_ox_tethers: get_u32(node, "standing_ox_tethers", d.standing_ox_tethers),
        standing_inns: get_u32(node, "standing_inns", d.standing_inns),
        buying_ale: get_bool(node, "buying_ale", d.buying_ale),
        eliminated_enemy_count: get_u32(
            node,
            "eliminated_enemy_count",
            d.eliminated_enemy_count,
        ),
        freed_rich_deposits: parse_deposit_sites(node.and_then(|n| n.get("freed_rich_deposits"))),
        food_ration_level: get_u8(node, "food_ration_level", d.food_ration_level),
        food_tick_window: get_f64(node, "food_tick_window", d.food_tick_window),
        ally_exclusion_radius: get_f64(node, "ally_exclusion_radius", d.ally_exclusion_radius),
    }
}

fn parse_f64_vec(node: Option<&Json>) -> Vec<f64> {
    let mut out = Vec::new();
    if let Some(arr) = node.and_then(Json::as_arr) {
        for item in arr {
            if let Some(v) = item.as_f64() {
                out.push(v);
            }
        }
    }
    out
}

fn parse_tile_pair(node: Option<&Json>) -> Option<(i32, i32)> {
    let arr = node?.as_arr()?;
    if arr.len() >= 2
        && let (Some(x), Some(y)) = (arr[0].as_i64(), arr[1].as_i64())
    {
        return Some((x as i32, y as i32));
    }
    None
}

fn parse_deposit_sites(node: Option<&Json>) -> Vec<DepositSite> {
    let mut out = Vec::new();
    if let Some(arr) = node.and_then(Json::as_arr) {
        for item in arr {
            let dd = DepositSite::default();
            let pos = parse_tile_pair(item.get("pos")).unwrap_or(dd.pos);
            out.push(DepositSite {
                pos,
                wood_tiles: get_u32(Some(item), "wood_tiles", dd.wood_tiles),
                stone_tiles: get_u32(Some(item), "stone_tiles", dd.stone_tiles),
                iron_tiles: get_u32(Some(item), "iron_tiles", dd.iron_tiles),
                nearest_ally_keep_dist: get_f64(
                    Some(item),
                    "nearest_ally_keep_dist",
                    dd.nearest_ally_keep_dist,
                ),
                nearest_enemy_keep_dist: get_f64(
                    Some(item),
                    "nearest_enemy_keep_dist",
                    dd.nearest_enemy_keep_dist,
                ),
                own_keep_dist: get_f64(Some(item), "own_keep_dist", dd.own_keep_dist),
            });
        }
    }
    out
}

fn parse_tax_ration_input(tax_node: Option<&Json>, eco_node: Option<&Json>) -> TaxRationInput {
    let d = TaxRationInput::default();
    let src = tax_node.or(eco_node);
    TaxRationInput {
        food_stock: get_u32(src, "food_stock", d.food_stock),
        food_produced_monthly: get_f64(src, "food_produced_monthly", d.food_produced_monthly),
        other_weekly_pop_change: get_i32(src, "other_weekly_pop_change", d.other_weekly_pop_change),
        growing: get_bool(src, "growing", d.growing),
        use_ai_food_discount: get_bool(src, "use_ai_food_discount", d.use_ai_food_discount),
    }
}

fn parse_castle_snapshot(node: Option<&Json>, eco: &EcoSnapshot) -> CastleSnapshot {
    let d = CastleSnapshot::default();
    let mut gate_threats = Vec::new();
    if let Some(arr) = node
        .and_then(|n| n.get("gate_threat_distances"))
        .and_then(Json::as_arr)
    {
        for item in arr {
            match item {
                Json::Arr(pair) if pair.len() >= 2 => {
                    if let (Some(dist), Some(spd)) = (pair[0].as_f64(), pair[1].as_f64()) {
                        gate_threats.push(GateThreat::new(dist, spd));
                    }
                }
                Json::Obj(_) => {
                    let dist = item
                        .get("distance")
                        .and_then(Json::as_f64)
                        .unwrap_or(f64::INFINITY);
                    let spd = item
                        .get("max_enemy_speed")
                        .or_else(|| item.get("speed"))
                        .and_then(Json::as_f64)
                        .unwrap_or(0.0);
                    gate_threats.push(GateThreat::new(dist, spd));
                }
                _ => {}
            }
        }
    }

    CastleSnapshot {
        gold: get_u32(node, "gold", eco.gold),
        stone: get_u32(node, "stone", eco.stone),
        wood: get_u32(node, "wood", eco.wood),
        has_market: get_bool(node, "has_market", eco.has_market),
        own_defense_turrets: get_u32(node, "own_defense_turrets", d.own_defense_turrets),
        own_square_towers: get_u32(node, "own_square_towers", d.own_square_towers),
        own_round_towers: get_u32(node, "own_round_towers", d.own_round_towers),
        uncovered_moat_tiles: get_u32(node, "uncovered_moat_tiles", d.uncovered_moat_tiles),
        total_moat_tiles: get_u32(node, "total_moat_tiles", d.total_moat_tiles),
        enemy_count: get_u32(node, "enemy_count", eco.enemy_count),
        enemy_siege_engines: get_u32(node, "enemy_siege_engines", d.enemy_siege_engines),
        enemy_ranged_count: get_u32(node, "enemy_ranged_count", d.enemy_ranged_count),
        enemy_melee_count: get_u32(node, "enemy_melee_count", d.enemy_melee_count),
        enemy_cavalry_count: get_u32(node, "enemy_cavalry_count", d.enemy_cavalry_count),
        mounted_ballistas: get_u32(node, "mounted_ballistas", d.mounted_ballistas),
        mounted_mangonels: get_u32(node, "mounted_mangonels", d.mounted_mangonels),
        active_combat_threat_ratio: get_f64(
            node,
            "active_combat_threat_ratio",
            eco.active_combat_threat_ratio,
        ),
        standing_engineers_guild: get_bool(
            node,
            "standing_engineers_guild",
            eco.has_engineers_guild,
        ),
        gate_threat_distances: gate_threats,
        damaged_fortification_count: get_u32(
            node,
            "damaged_fortification_count",
            d.damaged_fortification_count,
        ),
        nearest_enemy_distance: get_f64(node, "nearest_enemy_distance", d.nearest_enemy_distance),
        gate_open_ticks: get_f64(node, "gate_open_ticks", d.gate_open_ticks),
    }
}

fn parse_military_snapshot(node: Option<&Json>, eco: &EcoSnapshot) -> MilitarySnapshot {
    let d = MilitarySnapshot::default();
    let default_shops = eco.standing_fletchers
        + eco.standing_blacksmiths
        + eco.standing_armourers
        + eco.standing_poleturners
        + eco.standing_tanners;

    let mut enemies = Vec::new();
    if let Some(arr) = node.and_then(|n| n.get("enemies")).and_then(Json::as_arr) {
        for item in arr {
            let ed = EnemyIntel::default();
            enemies.push(EnemyIntel {
                player_id: get_u8(Some(item), "player_id", ed.player_id),
                is_ally: get_bool(Some(item), "is_ally", ed.is_ally),
                is_alive: get_bool(Some(item), "is_alive", ed.is_alive),
                is_active: get_bool(Some(item), "is_active", ed.is_active),
                distance: get_f64(Some(item), "distance", ed.distance),
                lord_hp_ratio: get_f64(Some(item), "lord_hp_ratio", ed.lord_hp_ratio),
                fortification_strength: get_f64(
                    Some(item),
                    "fortification_strength",
                    ed.fortification_strength,
                ),
                visible_units: parse_unit_counts(item.get("visible_units")),
                fear_factor: get_i8(Some(item), "fear_factor", ed.fear_factor),
            });
        }
    }

    let mut home_threats = Vec::new();
    if let Some(arr) = node
        .and_then(|n| n.get("home_threats"))
        .and_then(Json::as_arr)
    {
        for item in arr {
            let dist = get_f64(Some(item), "distance", f64::INFINITY);
            let units = parse_unit_counts(item.get("units"));
            let max_spd = get_f64(Some(item), "max_enemy_speed", 0.0);
            home_threats.push(HomeThreat {
                distance: dist,
                units,
                max_enemy_speed: max_spd,
            });
        }
    }

    MilitarySnapshot {
        gold: get_u32(node, "gold", eco.gold),
        housing: get_u32(node, "housing", eco.housing),
        population: get_u32(node, "population", eco.population),
        free_peasants: get_u32(node, "free_peasants", eco.free_peasants),
        has_barracks: get_bool(node, "has_barracks", eco.has_barracks),
        has_armoury: get_bool(node, "has_armoury", eco.has_armoury),
        has_stables: get_bool(node, "has_stables", eco.has_stables),
        has_merc_post: get_bool(node, "has_merc_post", eco.has_merc_post),
        has_market: get_bool(node, "has_market", eco.has_market),
        weapon_stock: parse_weapon_stock(node, eco.weapon_stock),
        active_weapon_shops: get_u32(node, "active_weapon_shops", default_shops),
        horses_available: get_u32(node, "horses_available", d.horses_available),
        own_fear_factor: get_i8(node, "own_fear_factor", d.own_fear_factor),
        own_units: parse_unit_counts(node.and_then(|n| n.get("own_units"))),
        own_garrison_units: parse_unit_counts(node.and_then(|n| n.get("own_garrison_units"))),
        own_assault_units: parse_unit_counts(node.and_then(|n| n.get("own_assault_units"))),
        observed_enemy_units: parse_unit_counts(node.and_then(|n| n.get("observed_enemy_units"))),
        enemy_fortification_score: get_f64(
            node,
            "enemy_fortification_score",
            d.enemy_fortification_score,
        ),
        enemy_count: get_u32(node, "enemy_count", eco.enemy_count),
        enemies,
        current_target_id: get_u8(node, "current_target_id", d.current_target_id),
        home_threats,
        enemy_exposed_workers: get_u32(node, "enemy_exposed_workers", d.enemy_exposed_workers),
        enemy_lord_exposed: get_bool(node, "enemy_lord_exposed", d.enemy_lord_exposed),
        reaction_ticks: get_f64(node, "reaction_ticks", d.reaction_ticks),
        gathered_assault_units: parse_unit_counts(
            node.and_then(|n| n.get("gathered_assault_units")),
        ),
        target_has_closed_walls_and_moat: get_bool(
            node,
            "target_has_closed_walls_and_moat",
            d.target_has_closed_walls_and_moat,
        ),
        has_reachable_path_to_target: get_bool(
            node,
            "has_reachable_path_to_target",
            d.has_reachable_path_to_target,
        ),
        enemy_buildings: parse_enemy_buildings(node.and_then(|n| n.get("enemy_buildings"))),
        approach_vectors: parse_approach_vectors(node.and_then(|n| n.get("approach_vectors"))),
    }
}

fn parse_enemy_buildings(node: Option<&Json>) -> Vec<EnemyBuildingIntel> {
    let mut out = Vec::new();
    if let Some(arr) = node.and_then(Json::as_arr) {
        for item in arr {
            let pos = parse_tile_pair(item.get("pos")).unwrap_or((0, 0));
            let ox_tether_pos = parse_tile_pair(item.get("ox_tether_pos"));
            out.push(EnemyBuildingIntel {
                building_id: get_u32(Some(item), "building_id", 0),
                building_type: get_u16(Some(item), "building_type", 0),
                pos,
                ox_tether_pos,
                adjacent_flammable_count: get_u32(Some(item), "adjacent_flammable_count", 0),
                tower_fire_exposure: get_f64(Some(item), "tower_fire_exposure", 0.0),
            });
        }
    }
    out
}

fn parse_approach_vectors(node: Option<&Json>) -> Vec<ApproachVector> {
    let mut out = Vec::new();
    if let Some(arr) = node.and_then(Json::as_arr) {
        for item in arr {
            let entry_tile = parse_tile_pair(item.get("entry_tile")).unwrap_or((0, 0));
            out.push(ApproachVector {
                entry_tile,
                frontal_tower_fire: get_f64(Some(item), "frontal_tower_fire", 0.0),
                path_length: get_f64(Some(item), "path_length", 100.0),
                has_moat: get_bool(Some(item), "has_moat", false),
            });
        }
    }
    out
}

fn parse_siege_snapshot(
    node: Option<&Json>,
    eco: &EcoSnapshot,
    castle: &CastleSnapshot,
) -> (SiegeSnapshot, bool, bool) {
    let d = SiegeSnapshot::default();
    let explicit_planned = node.is_some_and(|n| {
        n.get("planned_ballistas").is_some() || n.get("planned_mangonels").is_some()
    });
    let explicit_settled = node.is_some_and(|n| n.get("settled").is_some());

    let snap = SiegeSnapshot {
        gold: get_u32(node, "gold", eco.gold),
        stone: get_u32(node, "stone", eco.stone),
        wood: get_u32(node, "wood", eco.wood),
        iron: get_u32(node, "iron", eco.iron),
        has_market: get_bool(node, "has_market", eco.has_market),
        has_engineers_guild: get_bool(node, "has_engineers_guild", eco.has_engineers_guild),
        free_peasants: get_u32(node, "free_peasants", eco.free_peasants),
        standing_engineers: get_u32(node, "standing_engineers", d.standing_engineers),
        mounted_ballistas: get_u32(node, "mounted_ballistas", castle.mounted_ballistas),
        mounted_mangonels: get_u32(node, "mounted_mangonels", castle.mounted_mangonels),
        planned_ballistas: get_u32(node, "planned_ballistas", d.planned_ballistas),
        planned_mangonels: get_u32(node, "planned_mangonels", d.planned_mangonels),
        active_catapults: get_u32(node, "active_catapults", d.active_catapults),
        active_trebuchets: get_u32(node, "active_trebuchets", d.active_trebuchets),
        active_shields: get_u32(node, "active_shields", d.active_shields),
        active_rams: get_u32(node, "active_rams", d.active_rams),
        own_ranged_count: get_u32(node, "own_ranged_count", d.own_ranged_count),
        own_assault_melee_count: get_u32(
            node,
            "own_assault_melee_count",
            d.own_assault_melee_count,
        ),
        enemy_towers: get_u32(node, "enemy_towers", d.enemy_towers),
        enemy_walls: get_u32(node, "enemy_walls", d.enemy_walls),
        enemy_gatehouses: get_u32(node, "enemy_gatehouses", d.enemy_gatehouses),
        enemy_has_moat: get_bool(node, "enemy_has_moat", d.enemy_has_moat),
        enemy_tower_ballistas: get_u32(node, "enemy_tower_ballistas", d.enemy_tower_ballistas),
        enemy_ranged_on_walls: get_u32(node, "enemy_ranged_on_walls", d.enemy_ranged_on_walls),
        settled: get_bool(node, "settled", d.settled),
        enemy_moat_tiles: get_u32(node, "enemy_moat_tiles", d.enemy_moat_tiles),
        enemy_outer_eco_buildings: get_u32(
            node,
            "enemy_outer_eco_buildings",
            d.enemy_outer_eco_buildings,
        ),
        distance_to_enemy_walls: get_f64(
            node,
            "distance_to_enemy_walls",
            d.distance_to_enemy_walls,
        ),
        has_assassins_available: get_bool(node, "has_assassins_available", eco.has_merc_post),
        has_slaves_available: get_bool(node, "has_slaves_available", eco.has_merc_post),
    };
    (snap, explicit_planned, explicit_settled)
}

fn parse_micro_snapshot(node: Option<&Json>, eco: &EcoSnapshot) -> (MicroSnapshot, bool) {
    let d = MicroSnapshot::default();
    let explicit_settled = node.is_some_and(|n| n.get("settled").is_some());
    let mut friendly_units = Vec::new();
    if let Some(arr) = node
        .and_then(|n| n.get("friendly_units"))
        .and_then(Json::as_arr)
    {
        for item in arr {
            let (x, y) = parse_tile_pair(item.get("pos")).unwrap_or((0, 0));
            friendly_units.push(FriendlyUnitMicro {
                unit_id: get_u32(Some(item), "unit_id", 0),
                unit_type: get_u16(Some(item), "unit_type", 0),
                pos: TilePos::new(x, y),
                hp: get_f64(Some(item), "hp", 10_000.0),
                max_hp: get_f64(Some(item), "max_hp", 10_000.0),
                engaged_target_id: get_u32(Some(item), "engaged_target_id", 0),
                ticks_since_last_shot: get_u16(Some(item), "ticks_since_last_shot", 0),
                on_fortification: get_bool(Some(item), "on_fortification", false),
                is_shielded: get_bool(Some(item), "is_shielded", false),
            });
        }
    }

    let mut enemy_units = Vec::new();
    if let Some(arr) = node
        .and_then(|n| n.get("enemy_units"))
        .and_then(Json::as_arr)
    {
        for item in arr {
            let (x, y) = parse_tile_pair(item.get("pos")).unwrap_or((0, 0));
            enemy_units.push(EnemyUnitMicro {
                unit_id: get_u32(Some(item), "unit_id", 0),
                unit_type: get_u16(Some(item), "unit_type", 0),
                pos: TilePos::new(x, y),
                is_lord: get_bool(Some(item), "is_lord", false),
                is_worker: get_bool(Some(item), "is_worker", false),
                attacking_unit_id: get_u32(Some(item), "attacking_unit_id", 0),
            });
        }
    }

    let mut hazards = Vec::new();
    if let Some(arr) = node.and_then(|n| n.get("hazards")).and_then(Json::as_arr) {
        for item in arr {
            let (x, y) = parse_tile_pair(item.get("pos")).unwrap_or((0, 0));
            let kind = item
                .get("kind")
                .and_then(Json::as_str)
                .map_or(HazardKind::Fire, HazardKind::from_str_tag);
            hazards.push(HazardZone {
                kind,
                pos: TilePos::new(x, y),
                radius: get_u32(Some(item), "radius", 1),
                incoming_dps_100t: get_f64(Some(item), "incoming_dps_100t", 0.0),
            });
        }
    }

    let snap = MicroSnapshot {
        gold: get_u32(node, "gold", eco.gold),
        wood: get_u32(node, "wood", eco.wood),
        stone: get_u32(node, "stone", eco.stone),
        has_market: get_bool(node, "has_market", eco.has_market),
        settled: get_bool(node, "settled", d.settled),
        own_buildings: get_u32(node, "own_buildings", d.own_buildings),
        standing_wells: get_u32(node, "standing_wells", d.standing_wells),
        standing_water_pots: get_u32(node, "standing_water_pots", d.standing_water_pots),
        standing_apothecaries: get_u32(node, "standing_apothecaries", d.standing_apothecaries),
        active_fire_count: get_u32(node, "active_fire_count", d.active_fire_count),
        active_plague_clouds: get_u32(node, "active_plague_clouds", d.active_plague_clouds),
        friendly_units,
        enemy_units,
        hazards,
    };
    (snap, explicit_settled)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_mind_zero_timer_invariance_bit_identical_json() {
        let base_a = r#"{
            "deterministic": true,
            "tick": 12,
            "eco": {
                "gold": 3000, "wood": 60, "stone": 35, "iron": 15,
                "population": 48, "housing": 64, "free_peasants": 12, "popularity": 95,
                "has_granary": true, "has_market": true, "has_barracks": true,
                "has_armoury": true, "has_merc_post": true,
                "standing_woodcutters": 6, "standing_iron_mines": 2,
                "standing_fletchers": 2, "weapon_stock": [5, 14, 0, 0, 0, 8, 14, 8],
                "enemy_count": 2
            },
            "castle": {"uncovered_moat_tiles": 90, "total_moat_tiles": 110, "enemy_siege_engines": 1},
            "military": {"observed_enemy_units": [[27, 10], [23, 12]]},
            "siege": {"enemy_towers": 2, "enemy_walls": 30, "enemy_gatehouses": 1, "own_ranged_count": 18}
        }"#;
        let base_b = base_a.replace("\"tick\": 12", "\"tick\": 999999");

        let out_a = decide_json_str(base_a).unwrap();
        let out_b = decide_json_str(&base_b).unwrap();
        assert_eq!(out_a, out_b, "identical state at different ticks MUST be bit-identical");

        let parsed = Json::parse(&out_a).unwrap();
        assert_eq!(parsed.get("abi_version").and_then(Json::as_u32), Some(ABI_VERSION));
        assert!(parsed.get("explain").and_then(Json::as_str).is_some_and(|s| !s.is_empty()));
    }

    #[test]
    fn test_mind_start_gold_ladder_0_500_3000_10000() {
        // 0g start: clean survival, no premature castle/siege stalling
        let p0 = Json::parse(
            &decide_json_str(
                r#"{
                    "deterministic": true,
                    "eco": {"gold": 0, "wood": 12, "stone": 0, "population": 8, "housing": 8, "standing_woodcutters": 2}
                }"#,
            )
            .unwrap(),
        )
        .unwrap();
        assert_eq!(p0.get_path(&["eco", "settled"]).and_then(Json::as_bool), Some(false));
        assert_eq!(
            p0.get_path(&["castle", "target_defense_turrets"]).and_then(Json::as_u32),
            Some(0)
        );
        assert_eq!(
            p0.get_path(&["siege", "target_trebuchets"]).and_then(Json::as_u32),
            Some(0)
        );

        // 500g start: early settled castle begins basic infrastructure
        let p500 = Json::parse(
            &decide_json_str(
                r#"{
                    "deterministic": true,
                    "eco": {
                        "gold": 500, "wood": 30, "stone": 20, "population": 28, "housing": 32,
                        "free_peasants": 8, "has_granary": true, "has_market": true,
                        "has_merc_post": true, "standing_woodcutters": 5
                    },
                    "castle": {"uncovered_moat_tiles": 60, "total_moat_tiles": 60}
                }"#,
            )
            .unwrap(),
        )
        .unwrap();
        assert_eq!(p500.get_path(&["eco", "settled"]).and_then(Json::as_bool), Some(true));
        assert_eq!(p500.get_path(&["eco", "want_barracks"]).and_then(Json::as_bool), Some(true));
        assert!(
            p500.get_path(&["castle", "target_defense_turrets"])
                .and_then(Json::as_u32)
                .unwrap_or(0)
                >= 1
        );

        // 10,000g start: unlocks full European war machine (Barracks, Armoury, Stables, Guild,
        // Workshops, Turrets, Heavy Towers, Ballistas, Euro Troops, Field Siege)!
        let p10k_pre = Json::parse(
            &decide_json_str(
                r#"{
                    "deterministic": true,
                    "eco": {
                        "gold": 10000, "wood": 120, "stone": 60, "iron": 25,
                        "population": 60, "housing": 80, "free_peasants": 24, "popularity": 95,
                        "has_granary": true, "has_market": true, "has_barracks": false,
                        "has_armoury": false, "has_merc_post": true, "has_stables": false,
                        "has_engineers_guild": false, "standing_woodcutters": 8,
                        "standing_quarries": 2, "standing_iron_mines": 2,
                        "enemy_count": 2, "monthly_income": 400
                    },
                    "castle": {
                        "uncovered_moat_tiles": 160, "total_moat_tiles": 160,
                        "enemy_siege_engines": 2, "enemy_cavalry_count": 8
                    },
                    "military": {
                        "observed_enemy_units": [[27, 15], [23, 18]],
                        "enemies": [{"player_id": 2, "distance": 120, "visible_units": [[27, 15], [23, 18]]}]
                    },
                    "siege": {
                        "own_ranged_count": 24, "own_assault_melee_count": 20,
                        "enemy_towers": 3, "enemy_walls": 40, "enemy_gatehouses": 2,
                        "enemy_ranged_on_walls": 18
                    }
                }"#,
            )
            .unwrap(),
        )
        .unwrap();
        assert_eq!(p10k_pre.get_path(&["eco", "want_barracks"]).and_then(Json::as_bool), Some(true));
        assert_eq!(p10k_pre.get_path(&["eco", "want_armoury"]).and_then(Json::as_bool), Some(true));
        assert_eq!(
            p10k_pre.get_path(&["eco", "want_engineers_guild"]).and_then(Json::as_bool),
            Some(true)
        );
        assert!(
            p10k_pre.get_path(&["eco", "target_weapon_shops"]).and_then(Json::as_u32).unwrap() >= 8
        );
        assert!(
            p10k_pre.get_path(&["castle", "target_defense_turrets"]).and_then(Json::as_u32).unwrap() >= 2
        );
        assert!(
            p10k_pre.get_path(&["castle", "target_heavy_towers"]).and_then(Json::as_u32).unwrap() >= 2
        );
        assert!(
            p10k_pre.get_path(&["castle", "target_ballistas"]).and_then(Json::as_u32).unwrap() >= 2
        );
        assert!(
            p10k_pre.get_path(&["siege", "target_catapults"]).and_then(Json::as_u32).unwrap()
                + p10k_pre.get_path(&["siege", "target_trebuchets"]).and_then(Json::as_u32).unwrap()
                >= 2
        );

        // Once Barracks + Armoury stand with 10,000g & stocked weapons, wants Stables & Euro troops!
        let p10k_post = Json::parse(
            &decide_json_str(
                r#"{
                    "deterministic": true,
                    "eco": {
                        "gold": 10000, "wood": 120, "stone": 60, "iron": 25,
                        "population": 60, "housing": 80, "free_peasants": 24, "popularity": 95,
                        "has_granary": true, "has_market": true, "has_barracks": true,
                        "has_armoury": true, "has_merc_post": true, "has_stables": false,
                        "has_engineers_guild": true, "standing_woodcutters": 8,
                        "standing_iron_mines": 2, "standing_blacksmiths": 2, "standing_armourers": 2,
                        "weapon_stock": [4, 20, 0, 10, 0, 12, 20, 16], "enemy_count": 2, "monthly_income": 400
                    },
                    "military": {"observed_enemy_units": [[27, 15], [23, 18]]}
                }"#,
            )
            .unwrap(),
        )
        .unwrap();
        assert_eq!(p10k_post.get_path(&["eco", "want_stables"]).and_then(Json::as_bool), Some(true));
        let top_src = p10k_post
            .get_path(&["military", "recruit_orders"])
            .and_then(|a| a.get_index(0))
            .and_then(|o| o.get("source"))
            .and_then(Json::as_str);
        assert_eq!(top_src, Some("barracks"));
    }

    #[test]
    fn test_mind_loads_full_ascension_1_2_0_overlay_end_to_end() {
        let asc_raw = include_str!("../../../ai/corpus/presets/ascension_1_2_0.json");
        let payload = format!(
            r#"{{
                "deterministic": true,
                "rules": {asc_raw},
                "eco": {{
                    "gold": 4000, "wood": 60, "stone": 40, "iron": 20,
                    "population": 50, "housing": 64, "free_peasants": 16, "popularity": 88,
                    "has_granary": true, "has_market": true, "has_barracks": true,
                    "has_armoury": true, "has_engineers_guild": true,
                    "standing_woodcutters": 6, "standing_iron_mines": 2,
                    "weapon_stock": [0, 12, 0, 10, 0, 8, 12, 16], "enemy_count": 2
                }},
                "tax_rations": {{"food_stock": 80, "food_produced_monthly": 25, "growing": true}},
                "castle": {{"uncovered_moat_tiles": 100, "total_moat_tiles": 120, "enemy_siege_engines": 2}},
                "military": {{"observed_enemy_units": [[28, 10], [23, 12]]}},
                "siege": {{"active_catapults": 1, "active_trebuchets": 1, "enemy_towers": 3, "enemy_walls": 35, "enemy_has_moat": true}}
            }}"#
        );

        let out = Json::parse(&decide_json_str(&payload).unwrap()).unwrap();
        // Ascension neutral tax level is 2 (vs Vanilla 3)
        assert_eq!(out.get_path(&["tax_rations", "tax_level"]).and_then(Json::as_u32), Some(2));
        // Ascension Trebuchet range 68 - Xbow 40 = 28.0
        assert_eq!(
            out.get_path(&["siege", "trebuchet_standoff_advantage"]).and_then(Json::as_f64),
            Some(28.0)
        );
        // Ascension half-ammo doubles active stone ammo reserve (2 engines * 10 * 2 = 40)
        assert_eq!(
            out.get_path(&["siege", "stone_ammo_reserve"]).and_then(Json::as_u32),
            Some(40)
        );
    }

    #[test]
    fn test_mind_end_to_end_micro_breach_eco_military_backlog() {
        let payload = r#"{
            "deterministic": true,
            "eco": {
                "gold": 28000, "wood": 100, "stone": 40, "iron": 20,
                "population": 54, "housing": 56, "free_peasants": 1, "popularity": 95,
                "has_granary": true, "has_market": true, "has_barracks": true,
                "has_armoury": true, "has_merc_post": true,
                "standing_woodcutters": 8, "standing_quarries": 2,
                "quarry_walk_distances": [15, 60], "buying_ale": true,
                "eliminated_enemy_count": 1,
                "freed_rich_deposits": [
                    {"pos": [240, 180], "wood_tiles": 10, "stone_tiles": 12, "iron_tiles": 8, "nearest_ally_keep_dist": 120, "own_keep_dist": 65}
                ]
            },
            "military": {
                "own_units": [[27, 20], [74, 15], [23, 15]],
                "gathered_assault_units": [[27, 16], [74, 15], [23, 15]],
                "enemies": [{"player_id": 2, "distance": 95, "visible_units": [[22, 10]]}],
                "enemy_buildings": [
                    {"building_id": 50, "building_type": 9, "pos": [220, 200], "adjacent_flammable_count": 0, "tower_fire_exposure": 0.1}
                ]
            },
            "siege": {
                "enemy_towers": 3, "enemy_walls": 40, "enemy_gatehouses": 1,
                "enemy_has_moat": true, "enemy_ranged_on_walls": 15
            },
            "micro": {
                "active_fire_count": 2, "active_plague_clouds": 1,
                "friendly_units": [
                    {"unit_id": 10, "unit_type": 73, "pos": [199, 200], "hp": 4000, "max_hp": 15000, "engaged_target_id": 999},
                    {"unit_id": 11, "unit_type": 27, "pos": [201, 200], "hp": 22000, "max_hp": 25000, "engaged_target_id": 999}
                ],
                "enemy_units": [
                    {"unit_id": 999, "unit_type": 55, "pos": [200, 200], "is_lord": true, "attacking_unit_id": 10}
                ]
            }
        }"#;
        let out = Json::parse(&decide_json_str(payload).unwrap()).unwrap();
        assert!(out.get_path(&["eco", "want_extra_hovels"]).and_then(Json::as_u32).unwrap() >= 1);
        assert_eq!(out.get_path(&["eco", "allow_homebrew_chain"]).and_then(Json::as_bool), Some(false));
        assert_eq!(out.get_path(&["eco", "food_kept"]).and_then(Json::as_u32), Some(20)); // safe default: 10 + 2*(54/10)
        assert!(out.get_path(&["eco", "target_ox_tethers"]).and_then(Json::as_u32).unwrap() >= 4);
        assert_eq!(out.get_path(&["eco", "expand_depot_near_freed_deposits"]).and_then(Json::as_bool), Some(true));
        assert_eq!(out.get_path(&["military", "assault_block_reason"]).and_then(Json::as_str), Some("ok"));
        assert_eq!(out.get_path(&["military", "launch_now"]).and_then(Json::as_bool), Some(true));
        assert_eq!(out.get_path(&["siege", "trebuchet_target_kind"]).and_then(Json::as_str), Some("towers_and_ballistas"));
        assert_eq!(out.get_path(&["micro", "want_well"]).and_then(Json::as_bool), Some(true));
        assert_eq!(out.get_path(&["micro", "want_water_pot"]).and_then(Json::as_bool), Some(true));
        assert_eq!(out.get_path(&["micro", "want_apothecary"]).and_then(Json::as_bool), Some(true));
        let rot = out
            .get_path(&["micro", "orders"])
            .and_then(|a| a.get_index(0))
            .expect("must emit rotate_back order");
        assert_eq!(rot.get("kind").and_then(Json::as_str), Some("rotate_back"));
        assert_eq!(rot.get("use_game_move").and_then(Json::as_bool), Some(true));
    }
}
