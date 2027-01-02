//! Zero-timer pure-Rust unit micro & hazard evasion engine (`#403`, `#404`, `#415`, `#430`).
//!
//! Strictly obeys:
//! 1. **Zero-timer invariance** (`MicroSnapshot` has NO `tick` field).
//! 2. **OpenSHC C++ ground-truth physics**:
//!    - `#404` Wounded-Unit Rotation at Enemy Lord (`processMeleeInitiation` @ `0x00549C70`):
//!      melee attacker adjacent to enemy Lord below `35%` HP with a healthier teammate `>= 60%` HP
//!      within 2 tiles emits a 3-tile step-back move with **`use_game_move = true`**
//!      (`giveTribeMoveInstruction` / `wieKlick` unlocking melee for `4 * pace` ticks, NEVER
//!      `setDestinationForUnit`), and re-engages once the Lord retargets!
//!    - `#403` Archer Stutter-Step / Kite-Advance: grounded in live `LiveRuleset::shot_cycle_ticks`
//!      and unit movement pace — steps only during reload cooldown, holds to fire when shot is ready.
//!    - `#415` Cavalry Field Micro: Horse Archers (`UT_A_HARCHER=74`, only unit firing while moving!)
//!      maintain live `range - margin` standoff orbit; Knights (`UT_E_KNIGHT=28`) intercept pursuers
//!      chasing Horse Archers or raid exposed workers/siege; Portable Shields (`UT_S_SHIELD=60`)
//!      screen clustered ranged/siege squads.
//!    - `#430` Fire, Volley & Plague Protection: detects fire tiles (`37/75` dmg/tick), cow-plague
//!      clouds (`400/200/150` periodic dmg; `0` on walls/towers/gatehouses/keeps per
//!      `processEntityDamageToUnit.cpp:74-103`!), and lethal unshielded volley hotspots -> emits
//!      nearest safe-tile evade orders + `want_well` / `want_water_pot` / `want_apothecary` flags!

use crate::profile::PersonalityProfile;
use crate::rules::{
    BT_APOTHECARY, BT_WATERPOT, BT_WELL, LiveRuleset, UT_A_ARCHER, UT_A_HARCHER, UT_E_ARCHER,
    UT_E_KNIGHT, UT_LORD, UT_S_BATTERINGRAM, UT_S_CATAPULT, UT_S_SHIELD, UT_S_TREBUCHET,
};

const MAP_LIMIT: i32 = 399;
const LORD_ROTATE_HP_MAX: f64 = 0.35;
const LORD_TANK_HP_MIN: f64 = 0.60;
const LORD_REENGAGE_HP_MIN: f64 = 0.25;
const LORD_REENGAGE_TANK_MIN: f64 = 0.50;
const LORD_STEP_BACK_TILES: i32 = 3;

/// Integer map tile coordinate (`0..400`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct TilePos {
    pub x: i32,
    pub y: i32,
}

impl TilePos {
    #[inline]
    pub const fn new(x: i32, y: i32) -> Self {
        Self { x, y }
    }

    #[inline]
    pub const fn chebyshev(self, other: Self) -> u32 {
        let dx = (self.x - other.x).unsigned_abs();
        let dy = (self.y - other.y).unsigned_abs();
        if dx > dy { dx } else { dy }
    }

    #[inline]
    pub fn euclid(self, other: Self) -> f64 {
        let dx = (self.x - other.x) as f64;
        let dy = (self.y - other.y) as f64;
        (dx * dx + dy * dy).sqrt()
    }

    #[inline]
    pub fn clamp_map(self) -> Self {
        Self {
            x: self.x.clamp(0, MAP_LIMIT),
            y: self.y.clamp(0, MAP_LIMIT),
        }
    }

    /// Steps `tiles` away from `threat` along the outward direction vector.
    pub fn step_away_from(self, threat: Self, tiles: i32) -> Self {
        let mut dx = (self.x - threat.x) as f64;
        let mut dy = (self.y - threat.y) as f64;
        let norm = (dx * dx + dy * dy).sqrt();
        if norm < 1e-6 {
            dx = 1.0;
            dy = 0.0;
        } else {
            dx /= norm;
            dy /= norm;
        }
        let scale = tiles as f64;
        Self::new(
            self.x + (dx * scale).round() as i32,
            self.y + (dy * scale).round() as i32,
        )
        .clamp_map()
    }

    /// Steps `tiles` toward `goal`.
    pub fn step_toward(self, goal: Self, tiles: i32) -> Self {
        let dx = (goal.x - self.x) as f64;
        let dy = (goal.y - self.y) as f64;
        let norm = (dx * dx + dy * dy).sqrt();
        if norm < 1e-6 {
            return self;
        }
        let scale = (tiles as f64).min(norm);
        Self::new(
            self.x + (dx / norm * scale).round() as i32,
            self.y + (dy / norm * scale).round() as i32,
        )
        .clamp_map()
    }
}

/// Kind of tactical micro command emitted by `micro.rs`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MicroOrderKind {
    /// `#404` 3-tile step-back off enemy Lord using `giveTribeMoveInstruction` (`wieKlick=true`).
    RotateBack,
    /// `#404` Re-engage enemy Lord after Lord retargeted onto a healthier tank.
    ReengageLord,
    /// `#403` Foot ranged stutter-step (kite back or advance during shot reload cooldown).
    StutterStep,
    /// `#403` Hold position to deliver ready volley without interrupting fire animation.
    HoldAndFire,
    /// `#415` Horse Archer continuous fire-while-moving standoff orbit.
    KiteOrbit,
    /// `#415` Knight raid against exposed enemy worker or siege engine.
    KnightRaid,
    /// `#415` Knight intercept against enemy melee/cavalry pursuing friendly Horse Archers.
    KnightIntercept,
    /// `#415` Portable Shield screening position ahead of clustered ranged/siege squad.
    ShieldScreen,
    /// `#430` Evade fire, cow-plague cloud, or lethal unshielded volley hotspot.
    EvadeHazard,
}

impl MicroOrderKind {
    #[inline]
    pub const fn as_str(self) -> &'static str {
        match self {
            MicroOrderKind::RotateBack => "rotate_back",
            MicroOrderKind::ReengageLord => "reengage_lord",
            MicroOrderKind::StutterStep => "stutter_step",
            MicroOrderKind::HoldAndFire => "hold_and_fire",
            MicroOrderKind::KiteOrbit => "kite_orbit",
            MicroOrderKind::KnightRaid => "knight_raid",
            MicroOrderKind::KnightIntercept => "knight_intercept",
            MicroOrderKind::ShieldScreen => "shield_screen",
            MicroOrderKind::EvadeHazard => "evade_hazard",
        }
    }
}

/// Single pure-Rust tactical micro order.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct MicroOrder {
    pub unit_id: u32,
    pub kind: MicroOrderKind,
    pub target_tile: TilePos,
    /// Non-zero when targeting an enemy unit (re-engage, intercept, raid, hold-and-fire).
    pub target_unit_id: u32,
    /// `true` -> MUST dispatch via `giveTribeMoveInstruction` (`wieKlick=true`), NEVER `setDestinationForUnit`!
    pub use_game_move: bool,
    /// OpenSHC `movementCooldown` ticks unlocked by `giveTribeMoveInstruction` (`4 * pace`).
    pub unlock_cooldown_ticks: u32,
}

/// Kind of active battlefield hazard zone (`#430`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HazardKind {
    Fire,
    PitchFire,
    PlagueCloud,
    LethalVolley,
}

impl HazardKind {
    pub fn from_str_tag(tag: &str) -> Self {
        match tag {
            "pitch_fire" | "pitch" => HazardKind::PitchFire,
            "plague" | "plague_cloud" | "cow_plague" => HazardKind::PlagueCloud,
            "volley" | "lethal_volley" => HazardKind::LethalVolley,
            _ => HazardKind::Fire,
        }
    }
}

/// Active battlefield hazard tile/zone (`#430`).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct HazardZone {
    pub kind: HazardKind,
    pub pos: TilePos,
    pub radius: u32,
    /// Incoming volley HP damage per 100 ticks (used for `HazardKind::LethalVolley`).
    pub incoming_dps_100t: f64,
}

/// Friendly unit telemetry for micro solvers.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct FriendlyUnitMicro {
    pub unit_id: u32,
    pub unit_type: u16,
    pub pos: TilePos,
    pub hp: f64,
    pub max_hp: f64,
    /// Enemy unit currently struck in melee (`0` if not in melee).
    pub engaged_target_id: u32,
    /// Ticks elapsed since last ranged projectile release (used by `#403` stutter-step).
    pub ticks_since_last_shot: u16,
    /// Standing on wall, tower, gatehouse, or keep (invulnerable to cow plague per OpenSHC!).
    pub on_fortification: bool,
    /// Covered by a nearby Portable Shield.
    pub is_shielded: bool,
}

impl FriendlyUnitMicro {
    #[inline]
    pub fn hp_ratio(&self) -> f64 {
        if self.max_hp > 0.0 {
            (self.hp / self.max_hp).clamp(0.0, 1.0)
        } else {
            1.0
        }
    }
}

/// Observed enemy unit telemetry for micro solvers.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct EnemyUnitMicro {
    pub unit_id: u32,
    pub unit_type: u16,
    pub pos: TilePos,
    pub is_lord: bool,
    pub is_worker: bool,
    /// Friendly unit ID currently being attacked by this enemy (e.g., who the enemy Lord targets).
    pub attacking_unit_id: u32,
}

/// Live tactical micro & hazard snapshot (ZERO `tick` field!).
#[derive(Debug, Clone, PartialEq, Default)]
pub struct MicroSnapshot {
    pub gold: u32,
    pub wood: u32,
    pub stone: u32,
    pub has_market: bool,
    pub settled: bool,
    pub own_buildings: u32,
    pub standing_wells: u32,
    pub standing_water_pots: u32,
    pub standing_apothecaries: u32,
    pub active_fire_count: u32,
    pub active_plague_clouds: u32,
    pub friendly_units: Vec<FriendlyUnitMicro>,
    pub enemy_units: Vec<EnemyUnitMicro>,
    pub hazards: Vec<HazardZone>,
}

/// Unified pure-Rust micro & hazard plan emitted every decision step.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct MicroPlan {
    pub orders: Vec<MicroOrder>,
    pub want_well: bool,
    pub want_water_pot: bool,
    pub want_apothecary: bool,
}

fn is_tile_hazardous_for(
    pos: TilePos,
    u: &FriendlyUnitMicro,
    hazards: &[HazardZone],
    healers: u32,
    rules: &LiveRuleset,
) -> bool {
    let hp = u.hp.max(1.0);
    for h in hazards {
        let dist = pos.chebyshev(h.pos);
        if dist > h.radius {
            continue;
        }
        match h.kind {
            HazardKind::Fire | HazardKind::PitchFire => {
                let is_pitch = matches!(h.kind, HazardKind::PitchFire);
                let dmg_tick = rules.fire_damage_per_tick(u.unit_type, is_pitch);
                // Fire Throwers tolerate minor flames (5/tick) unless low HP; everyone else evades!
                if dmg_tick >= 12.0 || (is_pitch && u.hp_ratio() < 0.50) {
                    return true;
                }
            }
            HazardKind::PlagueCloud => {
                // OpenSHC processEntityDamageToUnit.cpp:74-103: walls/towers/keeps take 0 dmg!
                let dmg = rules.plague_cloud_damage(dist, healers, u.on_fortification);
                if dmg > 0.0 {
                    return true;
                }
            }
            HazardKind::LethalVolley => {
                if !u.is_shielded && h.incoming_dps_100t * 4.0 >= hp {
                    return true;
                }
            }
        }
    }
    false
}

/// Finds the nearest map tile within `1..=6` rings around `u.pos` that is free of lethal hazards.
fn find_nearest_safe_tile(
    u: &FriendlyUnitMicro,
    hazards: &[HazardZone],
    healers: u32,
    rules: &LiveRuleset,
) -> Option<TilePos> {
    let mut best: Option<(u32, TilePos)> = None;
    for r in 1i32..=6 {
        for dy in -r..=r {
            for dx in -r..=r {
                if dx.abs().max(dy.abs()) != r {
                    continue;
                }
                let cand = TilePos::new(u.pos.x + dx, u.pos.y + dy);
                if cand.x < 0 || cand.x > MAP_LIMIT || cand.y < 0 || cand.y > MAP_LIMIT {
                    continue;
                }
                if !is_tile_hazardous_for(cand, u, hazards, healers, rules) {
                    let score = (dx.unsigned_abs() + dy.unsigned_abs()) * 10 + r as u32;
                    if best.is_none_or(|(b_sc, _)| score < b_sc) {
                        best = Some((score, cand));
                    }
                }
            }
        }
        if best.is_some() {
            break;
        }
    }
    best.map(|(_, t)| t)
}

/// `#404` Wounded-Unit Rotation at Enemy Lord (`processMeleeInitiation` @ `0x00549C70`).
///
/// - When a friendly melee attacker adjacent (`<= 2` tiles) to an enemy Lord drops below `35%` HP
///   AND a healthier friendly melee teammate (`>= 60%` HP) is within `2` tiles of the Lord:
///   emits a 3-tile step-back move with `use_game_move = true` (`giveTribeMoveInstruction` so
///   melee attack unlocks for `4 * pace` ticks, NEVER `setDestinationForUnit`!).
/// - When a rotated melee unit (`3..=6` tiles away, `>= 25%` HP) is no longer targeted by the Lord
///   and a healthier teammate (`>= 50%` HP) is tanking adjacent to the Lord: emits `ReengageLord`!
pub fn plan_lord_rotation(
    friendly: &[FriendlyUnitMicro],
    enemies: &[EnemyUnitMicro],
    hazards: &[HazardZone],
    healers: u32,
    rules: &LiveRuleset,
) -> Vec<MicroOrder> {
    let mut orders = Vec::new();
    let lords: Vec<&EnemyUnitMicro> = enemies
        .iter()
        .filter(|e| e.is_lord || e.unit_type == UT_LORD)
        .collect();
    if lords.is_empty() {
        return orders;
    }

    let is_melee = |u: &FriendlyUnitMicro| -> bool {
        let s = rules.unit_spec(u.unit_type);
        !s.is_ranged && s.melee_dps > 2.0 && u.unit_type != UT_LORD && u.hp > 0.0
    };

    for lord in lords {
        let adj_melee: Vec<&FriendlyUnitMicro> = friendly
            .iter()
            .filter(|u| is_melee(u) && u.pos.chebyshev(lord.pos) <= 2)
            .collect();

        // 1. Rotate wounded melee attackers (< 35% HP) out while a healthy tank (>= 60% HP) holds the Lord
        for u in &adj_melee {
            if u.hp_ratio() >= LORD_ROTATE_HP_MAX {
                continue;
            }
            let has_healthy_tank = adj_melee
                .iter()
                .any(|other| other.unit_id != u.unit_id && other.hp_ratio() >= LORD_TANK_HP_MIN);
            if !has_healthy_tank {
                continue;
            }

            let mut back_tile = u.pos.step_away_from(lord.pos, LORD_STEP_BACK_TILES);
            if is_tile_hazardous_for(back_tile, u, hazards, healers, rules)
                && let Some(safe) = find_nearest_safe_tile(u, hazards, healers, rules)
                && safe.chebyshev(lord.pos) >= 3
            {
                back_tile = safe;
            }
            let pace = rules.unit_pace_ticks_per_tile(u.unit_type);
            let unlock_ticks = if pace.is_finite() {
                (4.0 * pace).ceil().max(16.0) as u32
            } else {
                48
            };
            orders.push(MicroOrder {
                unit_id: u.unit_id,
                kind: MicroOrderKind::RotateBack,
                target_tile: back_tile,
                target_unit_id: 0,
                use_game_move: true, // CRITICAL: giveTribeMoveInstruction unlocks melee!
                unlock_cooldown_ticks: unlock_ticks,
            });
        }

        // 2. Re-engage rotated units once the Lord has retargeted onto a healthier adjacent tank
        let active_tank_exists = adj_melee.iter().any(|t| t.hp_ratio() >= LORD_REENGAGE_TANK_MIN);
        if active_tank_exists {
            for u in friendly {
                if !is_melee(u) {
                    continue;
                }
                let dist = u.pos.chebyshev(lord.pos);
                if (3..=6).contains(&dist)
                    && u.hp_ratio() >= LORD_REENGAGE_HP_MIN
                    && lord.attacking_unit_id != u.unit_id
                {
                    orders.push(MicroOrder {
                        unit_id: u.unit_id,
                        kind: MicroOrderKind::ReengageLord,
                        target_tile: lord.pos,
                        target_unit_id: lord.unit_id,
                        use_game_move: false,
                        unlock_cooldown_ticks: 0,
                    });
                }
            }
        }
    }
    orders
}

/// `#403` Archer Stutter-Step / Kite-Advance grounded in live OpenSHC shot reload cycles.
///
/// Foot shooters (`UT_E_ARCHER`, `UT_E_XBOW`, `UT_A_ARCHER`, `UT_A_SLINGER`) step ONLY during
/// the free reload window between shots without delaying their next volley, and hold position
/// when their shot is ready to fire!
pub fn plan_archer_stutter_step(
    friendly: &[FriendlyUnitMicro],
    enemies: &[EnemyUnitMicro],
    hazards: &[HazardZone],
    healers: u32,
    rules: &LiveRuleset,
) -> Vec<MicroOrder> {
    let mut orders = Vec::new();
    if enemies.is_empty() {
        return orders;
    }

    for u in friendly {
        if u.hp <= 0.0 || u.unit_type == UT_A_HARCHER || u.on_fortification {
            continue;
        }
        let spec = rules.unit_spec(u.unit_type);
        let cycle = rules.shot_cycle_ticks(u.unit_type);
        if !spec.is_ranged || cycle == 0 || spec.speed <= 0.0 || spec.range <= 0.0 {
            continue;
        }

        // Nearest enemy combatant & nearest enemy melee threat
        let mut nearest_enemy: Option<(f64, &EnemyUnitMicro)> = None;
        let mut nearest_melee: Option<(f64, &EnemyUnitMicro)> = None;
        for e in enemies {
            let d = u.pos.euclid(e.pos);
            if nearest_enemy.is_none_or(|(bd, _)| d < bd) {
                nearest_enemy = Some((d, e));
            }
            let es = rules.unit_spec(e.unit_type);
            if !es.is_ranged && !e.is_worker && nearest_melee.is_none_or(|(bd, _)| d < bd) {
                nearest_melee = Some((d, e));
            }
        }
        let Some((target_dist, target)) = nearest_enemy else {
            continue;
        };

        let cycle_f = cycle as f64;
        let fire_lock = (cycle_f * 0.30).max(24.0);
        let move_window = (cycle_f - fire_lock).max(0.0);
        let pace = rules.unit_pace_ticks_per_tile(u.unit_type);
        let elapsed = u.ticks_since_last_shot as f64;

        // Shot is ready -> HOLD position and fire so volley is NEVER delayed!
        if elapsed >= move_window {
            if target_dist <= spec.range {
                orders.push(MicroOrder {
                    unit_id: u.unit_id,
                    kind: MicroOrderKind::HoldAndFire,
                    target_tile: u.pos,
                    target_unit_id: target.unit_id,
                    use_game_move: false,
                    unlock_cooldown_ticks: 0,
                });
            }
            continue;
        }

        // Free reload cooldown window -> compute exact steps achievable before next volley
        let rem_cooldown = (move_window - elapsed).max(0.0);
        let free_steps = (rem_cooldown / pace.max(1.0)).floor() as i32;
        if free_steps <= 0 {
            continue;
        }
        let step_tiles = free_steps.clamp(1, 2);
        let danger_dist = (spec.range * 0.65).max(8.0);

        // Priority 1: stutter-kite away from closing melee threat
        if let Some((m_dist, melee)) = nearest_melee
            && m_dist <= danger_dist
        {
            let dest = u.pos.step_away_from(melee.pos, step_tiles);
            if dest != u.pos && !is_tile_hazardous_for(dest, u, hazards, healers, rules) {
                orders.push(MicroOrder {
                    unit_id: u.unit_id,
                    kind: MicroOrderKind::StutterStep,
                    target_tile: dest,
                    target_unit_id: 0,
                    use_game_move: false,
                    unlock_cooldown_ticks: 0,
                });
            }
            continue;
        }

        // Priority 2: kite-advance toward enemy just outside live range during reload
        if target_dist > spec.range && target_dist <= spec.range + 14.0 {
            let dest = u.pos.step_toward(target.pos, step_tiles);
            if dest != u.pos && !is_tile_hazardous_for(dest, u, hazards, healers, rules) {
                orders.push(MicroOrder {
                    unit_id: u.unit_id,
                    kind: MicroOrderKind::StutterStep,
                    target_tile: dest,
                    target_unit_id: 0,
                    use_game_move: false,
                    unlock_cooldown_ticks: 0,
                });
            }
        }
    }
    orders
}

/// `#415` Cavalry Field Micro:
/// - Horse Archers (`UT_A_HARCHER=74`) maintain live `range - margin` standoff kite orbit while firing.
/// - Knights (`UT_E_KNIGHT=28`) intercept enemy melee pursuing Horse Archers or raid exposed workers/siege.
/// - Portable Shields (`UT_S_SHIELD=60`) screen clustered ranged/siege squads toward enemy missile fire.
pub fn plan_cavalry_micro(
    friendly: &[FriendlyUnitMicro],
    enemies: &[EnemyUnitMicro],
    hazards: &[HazardZone],
    healers: u32,
    rules: &LiveRuleset,
) -> Vec<MicroOrder> {
    let mut orders = Vec::new();
    if enemies.is_empty() {
        return orders;
    }

    let horse_archers: Vec<&FriendlyUnitMicro> = friendly
        .iter()
        .filter(|u| u.unit_type == UT_A_HARCHER && u.hp > 0.0)
        .collect();

    // 1. Horse Archers: fire-while-moving standoff orbit
    let ha_range = rules.unit_spec(UT_A_HARCHER).range.max(18.0);
    let ha_margin = (ha_range * 0.14).clamp(4.0, 8.0);
    let standoff = (ha_range - ha_margin).max(10.0);

    for (idx, ha) in horse_archers.iter().enumerate() {
        let nearest = enemies
            .iter()
            .min_by(|a, b| {
                ha.pos
                    .euclid(a.pos)
                    .total_cmp(&ha.pos.euclid(b.pos))
                    .then_with(|| a.unit_id.cmp(&b.unit_id))
            });
        let Some(target) = nearest else {
            continue;
        };
        let dist = ha.pos.euclid(target.pos);
        let dx = (ha.pos.x - target.pos.x) as f64;
        let dy = (ha.pos.y - target.pos.y) as f64;
        let norm = (dx * dx + dy * dy).sqrt().max(1.0);
        // Unit radial (away from target) and perpendicular tangent (orbiting left/right)
        let rx = dx / norm;
        let ry = dy / norm;
        let sign = if idx % 2 == 0 { 1.0 } else { -1.0 };
        let tx = -ry * sign;
        let ty = rx * sign;

        let dest = if dist < standoff - 4.0 {
            // Too close -> push radially out + slight tangent orbit so Horse Archer never gets cornered
            let step = (standoff - dist).clamp(3.0, 8.0);
            TilePos::new(
                ha.pos.x + (rx * step + tx * 2.5).round() as i32,
                ha.pos.y + (ry * step + ty * 2.5).round() as i32,
            )
            .clamp_map()
        } else if dist > standoff + 4.0 {
            // Outside optimal standoff -> glide inward onto orbit ring
            let step = (dist - standoff).clamp(3.0, 8.0);
            TilePos::new(
                ha.pos.x + (-rx * step + tx * 2.0).round() as i32,
                ha.pos.y + (-ry * step + ty * 2.0).round() as i32,
            )
            .clamp_map()
        } else {
            // On ideal orbit ring -> tangential kite step to dodge return arrows while firing
            TilePos::new(
                ha.pos.x + (tx * 4.0).round() as i32,
                ha.pos.y + (ty * 4.0).round() as i32,
            )
            .clamp_map()
        };

        if !is_tile_hazardous_for(dest, ha, hazards, healers, rules) {
            orders.push(MicroOrder {
                unit_id: ha.unit_id,
                kind: MicroOrderKind::KiteOrbit,
                target_tile: dest,
                target_unit_id: target.unit_id,
                use_game_move: false,
                unlock_cooldown_ticks: 0,
            });
        }
    }

    // 2. Knights: Priority 1 intercept enemy melee chasing our Horse Archers; Priority 2 raid workers/siege
    let knights: Vec<&FriendlyUnitMicro> = friendly
        .iter()
        .filter(|u| u.unit_type == UT_E_KNIGHT && u.hp > 0.0)
        .collect();

    for kn in knights {
        // Look for enemy melee/cavalry within 12 tiles of any friendly Horse Archer
        let mut pursuer: Option<(f64, &EnemyUnitMicro)> = None;
        if !horse_archers.is_empty() {
            for e in enemies {
                let es = rules.unit_spec(e.unit_type);
                if es.is_ranged || e.is_worker || e.is_lord {
                    continue;
                }
                let near_ha = horse_archers
                    .iter()
                    .any(|ha| ha.pos.chebyshev(e.pos) <= 12);
                if near_ha {
                    let d = kn.pos.euclid(e.pos);
                    if pursuer.is_none_or(|(bd, _)| d < bd) {
                        pursuer = Some((d, e));
                    }
                }
            }
        }
        if let Some((_, p)) = pursuer {
            orders.push(MicroOrder {
                unit_id: kn.unit_id,
                kind: MicroOrderKind::KnightIntercept,
                target_tile: p.pos,
                target_unit_id: p.unit_id,
                use_game_move: false,
                unlock_cooldown_ticks: 0,
            });
            continue;
        }

        // Priority 2: raid exposed workers or undefended enemy field siege engines
        let raid_target = enemies
            .iter()
            .filter(|e| {
                e.is_worker
                    || matches!(
                        e.unit_type,
                        UT_S_CATAPULT | UT_S_TREBUCHET | UT_S_BATTERINGRAM
                    )
            })
            .min_by(|a, b| {
                // Prefer siege engines slightly over workers at comparable distance
                let aw = if a.is_worker { 1.0 } else { 0.7 };
                let bw = if b.is_worker { 1.0 } else { 0.7 };
                (kn.pos.euclid(a.pos) * aw)
                    .total_cmp(&(kn.pos.euclid(b.pos) * bw))
                    .then_with(|| a.unit_id.cmp(&b.unit_id))
            });
        if let Some(rt) = raid_target {
            orders.push(MicroOrder {
                unit_id: kn.unit_id,
                kind: MicroOrderKind::KnightRaid,
                target_tile: rt.pos,
                target_unit_id: rt.unit_id,
                use_game_move: false,
                unlock_cooldown_ticks: 0,
            });
        }
    }

    // 3. Portable Shields: screen clustered friendly ranged & siege units facing enemy shooters
    let shields: Vec<&FriendlyUnitMicro> = friendly
        .iter()
        .filter(|u| u.unit_type == UT_S_SHIELD && u.hp > 0.0)
        .collect();
    if !shields.is_empty() {
        let protected: Vec<&FriendlyUnitMicro> = friendly
            .iter()
            .filter(|u| {
                u.hp > 0.0
                    && !u.on_fortification
                    && (rules.unit_spec(u.unit_type).is_ranged
                        || matches!(
                            u.unit_type,
                            UT_S_CATAPULT | UT_S_TREBUCHET | UT_S_BATTERINGRAM
                        ))
                    && u.unit_type != UT_A_HARCHER
            })
            .collect();
        let enemy_shooters: Vec<&EnemyUnitMicro> = enemies
            .iter()
            .filter(|e| rules.unit_spec(e.unit_type).is_ranged)
            .collect();
        let threat_ref: Option<&EnemyUnitMicro> = enemy_shooters
            .first()
            .copied()
            .or_else(|| enemies.first());

        if !protected.is_empty()
            && let Some(first_threat) = threat_ref
        {
            let cx = (protected.iter().map(|u| u.pos.x as f64).sum::<f64>()
                / (protected.len() as f64))
                .round() as i32;
            let cy = (protected.iter().map(|u| u.pos.y as f64).sum::<f64>()
                / (protected.len() as f64))
                .round() as i32;
            let centroid = TilePos::new(cx, cy);

            // Nearest enemy shooter to the protected cluster centroid
            let threat = enemy_shooters
                .iter()
                .copied()
                .min_by(|a, b| {
                    centroid
                        .euclid(a.pos)
                        .total_cmp(&centroid.euclid(b.pos))
                        .then_with(|| a.unit_id.cmp(&b.unit_id))
                })
                .unwrap_or(first_threat);

            let base_screen = centroid.step_toward(threat.pos, 2);
            let dx = (threat.pos.x - centroid.x) as f64;
            let dy = (threat.pos.y - centroid.y) as f64;
            let norm = (dx * dx + dy * dy).sqrt().max(1.0);
            let px = -dy / norm;
            let py = dx / norm;

            for (i, sh) in shields.iter().enumerate() {
                let offset = (i as i32) - (shields.len() as i32 / 2);
                let screen_tile = TilePos::new(
                    base_screen.x + (px * (offset as f64) * 1.5).round() as i32,
                    base_screen.y + (py * (offset as f64) * 1.5).round() as i32,
                )
                .clamp_map();
                if sh.pos.chebyshev(screen_tile) >= 1 {
                    orders.push(MicroOrder {
                        unit_id: sh.unit_id,
                        kind: MicroOrderKind::ShieldScreen,
                        target_tile: screen_tile,
                        target_unit_id: 0,
                        use_game_move: false,
                        unlock_cooldown_ticks: 0,
                    });
                }
            }
        }
    }

    orders
}

/// `#430` Fire, Volley & Plague Protection:
/// - Emits nearest safe-tile evade orders for units in fire, ground cow-plague clouds, or lethal
///   unshielded volley hotspots (NEVER pulls fortification defenders off walls for plague clouds!).
/// - Evaluates live affordability & need for Wells, Water Pots, and Apothecaries.
pub fn plan_hazard_evasion(
    snap: &MicroSnapshot,
    rules: &LiveRuleset,
) -> (Vec<MicroOrder>, bool, bool, bool) {
    let mut orders = Vec::new();
    let healers = snap.standing_apothecaries;

    for u in &snap.friendly_units {
        if u.hp <= 0.0 {
            continue;
        }
        if is_tile_hazardous_for(u.pos, u, &snap.hazards, healers, rules)
            && let Some(safe) = find_nearest_safe_tile(u, &snap.hazards, healers, rules)
        {
            let pace = rules.unit_pace_ticks_per_tile(u.unit_type);
            let in_melee = u.engaged_target_id != 0;
            orders.push(MicroOrder {
                unit_id: u.unit_id,
                kind: MicroOrderKind::EvadeHazard,
                target_tile: safe,
                target_unit_id: 0,
                use_game_move: in_melee,
                unlock_cooldown_ticks: if in_melee && pace.is_finite() {
                    (4.0 * pace).ceil().max(16.0) as u32
                } else {
                    0
                },
            });
        }
    }

    let can_pay_bldg = |bt: u16, extra_safety: f64| -> bool {
        let c = rules.building_cost(bt);
        let miss_w = c.wood.saturating_sub(snap.wood);
        let miss_s = c.stone.saturating_sub(snap.stone);
        if (miss_w > 0 || miss_s > 0) && !snap.has_market {
            return false;
        }
        let needed_gold = c.gold as f64
            + (miss_w as f64) * rules.market_buy_price(crate::rules::RT_WOOD)
            + (miss_s as f64) * rules.market_buy_price(crate::rules::RT_STONE);
        (snap.gold as f64) >= needed_gold + extra_safety
    };

    let safety = rules
        .effective_unit_full_cost(UT_A_ARCHER, false)
        .min(rules.effective_unit_full_cost(UT_E_ARCHER, false))
        .max(12.0);

    let fire_zones = snap.active_fire_count.max(
        snap.hazards
            .iter()
            .filter(|h| matches!(h.kind, HazardKind::Fire | HazardKind::PitchFire))
            .count() as u32,
    );
    let plague_zones = snap.active_plague_clouds.max(
        snap.hazards
            .iter()
            .filter(|h| matches!(h.kind, HazardKind::PlagueCloud))
            .count() as u32,
    );

    let desired_wells = if fire_zones > 0 {
        (fire_zones.div_ceil(2) + 1).min(4)
    } else if snap.settled && snap.own_buildings >= 12 {
        1
    } else {
        0
    };
    let want_well = snap.standing_wells < desired_wells && can_pay_bldg(BT_WELL, 0.0);

    let want_water_pot =
        fire_zones >= 2 && snap.standing_water_pots < 2 && can_pay_bldg(BT_WATERPOT, safety);

    let desired_apothecaries = if plague_zones > 0 {
        plague_zones.min(3)
    } else {
        0
    };
    let want_apothecary =
        snap.standing_apothecaries < desired_apothecaries && can_pay_bldg(BT_APOTHECARY, safety);

    (orders, want_well, want_water_pot, want_apothecary)
}

/// Runs the complete zero-timer micro & hazard engine with clean per-unit priority:
/// `EvadeHazard (#430) > LordRotation (#404) > Cavalry/Shield (#415) > StutterStep (#403)`.
pub fn plan_micro(
    snap: &MicroSnapshot,
    rules: &LiveRuleset,
    _profile: &PersonalityProfile,
) -> MicroPlan {
    let (evade_orders, want_well, want_water_pot, want_apothecary) =
        plan_hazard_evasion(snap, rules);
    let lord_orders = plan_lord_rotation(
        &snap.friendly_units,
        &snap.enemy_units,
        &snap.hazards,
        snap.standing_apothecaries,
        rules,
    );
    let cav_orders = plan_cavalry_micro(
        &snap.friendly_units,
        &snap.enemy_units,
        &snap.hazards,
        snap.standing_apothecaries,
        rules,
    );
    let archer_orders = plan_archer_stutter_step(
        &snap.friendly_units,
        &snap.enemy_units,
        &snap.hazards,
        snap.standing_apothecaries,
        rules,
    );

    let mut assigned = Vec::with_capacity(snap.friendly_units.len());
    let mut orders = Vec::new();
    for batch in [evade_orders, lord_orders, cav_orders, archer_orders] {
        for o in batch {
            if !assigned.contains(&o.unit_id) {
                assigned.push(o.unit_id);
                orders.push(o);
            }
        }
    }

    MicroPlan {
        orders,
        want_well,
        want_water_pot,
        want_apothecary,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::json_lite::parse;
    use crate::rules::{UT_A_ASSASSIN, UT_E_SWORD, UT_E_XBOW};

    fn ascension_rules() -> LiveRuleset {
        let raw = include_str!("../../../ai/corpus/presets/ascension_1_2_0.json");
        LiveRuleset::from_json(&parse(raw).unwrap())
    }

    #[test]
    fn test_404_wounded_unit_rotation_uses_game_move_and_reengages() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let lord = EnemyUnitMicro {
            unit_id: 900,
            unit_type: UT_LORD,
            pos: TilePos::new(200, 200),
            is_lord: true,
            is_worker: false,
            attacking_unit_id: 102, // Lord now targeting healthy tank 102
        };

        let friendly = vec![
            // Wounded Assassin adjacent to Lord (< 35% HP) -> MUST rotate back 3 tiles with use_game_move=true!
            FriendlyUnitMicro {
                unit_id: 101,
                unit_type: UT_A_ASSASSIN,
                pos: TilePos::new(199, 200),
                hp: 4_500.0,
                max_hp: 15_000.0,
                engaged_target_id: 900,
                ticks_since_last_shot: 0,
                on_fortification: false,
                is_shielded: false,
            },
            // Healthy Swordsman tanking adjacent (>= 60% HP)
            FriendlyUnitMicro {
                unit_id: 102,
                unit_type: UT_E_SWORD,
                pos: TilePos::new(201, 200),
                hp: 22_000.0,
                max_hp: 25_000.0,
                engaged_target_id: 900,
                ticks_since_last_shot: 0,
                on_fortification: false,
                is_shielded: false,
            },
            // Previously rotated Assassin at 3 tiles, >= 25% HP, NOT targeted by Lord -> MUST re-engage!
            FriendlyUnitMicro {
                unit_id: 103,
                unit_type: UT_A_ASSASSIN,
                pos: TilePos::new(197, 200),
                hp: 4_800.0,
                max_hp: 15_000.0,
                engaged_target_id: 0,
                ticks_since_last_shot: 0,
                on_fortification: false,
                is_shielded: false,
            },
        ];

        for rules in [&van, &asc] {
            let orders = plan_lord_rotation(&friendly, &[lord], &[], 0, rules);
            let rot = orders.iter().find(|o| o.unit_id == 101).expect("wounded attacker must rotate");
            assert_eq!(rot.kind, MicroOrderKind::RotateBack);
            assert!(rot.use_game_move, "MUST use giveTribeMoveInstruction (wieKlick=true)!");
            assert_eq!(rot.target_tile.chebyshev(lord.pos), 4); // 1 tile away + 3 step-back = 4 tiles from Lord
            assert!(rot.unlock_cooldown_ticks >= 32);

            let reeng = orders.iter().find(|o| o.unit_id == 103).expect("rotated unit must re-engage");
            assert_eq!(reeng.kind, MicroOrderKind::ReengageLord);
            assert_eq!(reeng.target_unit_id, 900);
        }
    }

    #[test]
    fn test_403_archer_stutter_step_respects_live_reload_window() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let enemy = EnemyUnitMicro {
            unit_id: 500,
            unit_type: UT_E_SWORD,
            pos: TilePos::new(120, 100),
            is_lord: false,
            is_worker: false,
            attacking_unit_id: 0,
        };

        // Crossbowman (cycle=228t): just fired (ticks=10) -> steps away from closing Swordsman
        let xbow_reloading = FriendlyUnitMicro {
            unit_id: 201,
            unit_type: UT_E_XBOW,
            pos: TilePos::new(105, 100),
            hp: 15_000.0,
            max_hp: 15_000.0,
            engaged_target_id: 0,
            ticks_since_last_shot: 10,
            on_fortification: false,
            is_shielded: false,
        };
        // Crossbowman ready to shoot (ticks=200 >= 159.6 move window) -> holds & fires!
        let xbow_ready = FriendlyUnitMicro {
            unit_id: 202,
            ticks_since_last_shot: 200,
            ..xbow_reloading
        };

        for rules in [&van, &asc] {
            let orders = plan_archer_stutter_step(&[xbow_reloading, xbow_ready], &[enemy], &[], 0, rules);
            let o1 = orders.iter().find(|o| o.unit_id == 201).expect("reloading xbow must stutter-step");
            assert_eq!(o1.kind, MicroOrderKind::StutterStep);
            assert!(o1.target_tile.x < xbow_reloading.pos.x, "must step away from enemy");

            let o2 = orders.iter().find(|o| o.unit_id == 202).expect("ready xbow must hold and fire");
            assert_eq!(o2.kind, MicroOrderKind::HoldAndFire);
            assert_eq!(o2.target_unit_id, 500);
        }
    }

    #[test]
    fn test_415_cavalry_horse_archer_knight_and_shield_micro() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();

        let friendly = vec![
            // Horse Archer too close (12 tiles) -> must kite back toward standoff range
            FriendlyUnitMicro {
                unit_id: 301,
                unit_type: UT_A_HARCHER,
                pos: TilePos::new(112, 100),
                hp: 10_000.0,
                max_hp: 10_000.0,
                engaged_target_id: 0,
                ticks_since_last_shot: 0,
                on_fortification: false,
                is_shielded: false,
            },
            // Knight near Horse Archer -> must intercept Swordsman chasing Horse Archer!
            FriendlyUnitMicro {
                unit_id: 302,
                unit_type: UT_E_KNIGHT,
                pos: TilePos::new(118, 104),
                hp: 20_000.0,
                max_hp: 20_000.0,
                engaged_target_id: 0,
                ticks_since_last_shot: 0,
                on_fortification: false,
                is_shielded: false,
            },
            // Clustered Crossbowmen + Portable Shield screening them
            FriendlyUnitMicro {
                unit_id: 303,
                unit_type: UT_E_XBOW,
                pos: TilePos::new(90, 100),
                hp: 15_000.0,
                max_hp: 15_000.0,
                engaged_target_id: 0,
                ticks_since_last_shot: 0,
                on_fortification: false,
                is_shielded: false,
            },
            FriendlyUnitMicro {
                unit_id: 304,
                unit_type: UT_S_SHIELD,
                pos: TilePos::new(84, 100),
                hp: 10_000.0,
                max_hp: 10_000.0,
                engaged_target_id: 0,
                ticks_since_last_shot: 0,
                on_fortification: false,
                is_shielded: false,
            },
        ];
        let enemies = vec![
            // Enemy Swordsman chasing Horse Archer (within 12 tiles)
            EnemyUnitMicro {
                unit_id: 701,
                unit_type: UT_E_SWORD,
                pos: TilePos::new(105, 100),
                is_lord: false,
                is_worker: false,
                attacking_unit_id: 301,
            },
            // Enemy Archer threatening our Crossbow cluster
            EnemyUnitMicro {
                unit_id: 702,
                unit_type: UT_E_ARCHER,
                pos: TilePos::new(125, 100),
                is_lord: false,
                is_worker: false,
                attacking_unit_id: 0,
            },
        ];

        for rules in [&van, &asc] {
            let orders = plan_cavalry_micro(&friendly, &enemies, &[], 0, rules);
            let ha = orders.iter().find(|o| o.unit_id == 301).unwrap();
            assert_eq!(ha.kind, MicroOrderKind::KiteOrbit);
            assert!(ha.target_tile.x > 112, "Horse Archer must kite away from pursuer at x=105");

            let kn = orders.iter().find(|o| o.unit_id == 302).unwrap();
            assert_eq!(kn.kind, MicroOrderKind::KnightIntercept);
            assert_eq!(kn.target_unit_id, 701);

            let sh = orders.iter().find(|o| o.unit_id == 304).unwrap();
            assert_eq!(sh.kind, MicroOrderKind::ShieldScreen);
            assert!(sh.target_tile.x >= 91, "Portable Shield must move ahead of xbow toward enemy archer");
        }

        // Without Horse Archer pursuer, Knight raids exposed worker!
        let worker = EnemyUnitMicro {
            unit_id: 799,
            unit_type: 1,
            pos: TilePos::new(160, 120),
            is_lord: false,
            is_worker: true,
            attacking_unit_id: 0,
        };
        let raid_orders = plan_cavalry_micro(&[friendly[1]], &[worker], &[], 0, &van);
        assert_eq!(raid_orders.len(), 1);
        assert_eq!(raid_orders[0].kind, MicroOrderKind::KnightRaid);
        assert_eq!(raid_orders[0].target_unit_id, 799);
    }

    #[test]
    fn test_430_hazard_evasion_fire_plague_volley_and_buildings() {
        let van = LiveRuleset::vanilla_default();
        let asc = ascension_rules();
        let profile = PersonalityProfile::default();

        let snap = MicroSnapshot {
            gold: 1000,
            wood: 60,
            stone: 20,
            has_market: true,
            settled: true,
            own_buildings: 20,
            standing_wells: 0,
            standing_water_pots: 0,
            standing_apothecaries: 0,
            active_fire_count: 3,
            active_plague_clouds: 1,
            friendly_units: vec![
                // Unit standing in fire -> MUST evade
                FriendlyUnitMicro {
                    unit_id: 401,
                    unit_type: UT_E_SWORD,
                    pos: TilePos::new(100, 100),
                    hp: 25_000.0,
                    max_hp: 25_000.0,
                    engaged_target_id: 0,
                    ticks_since_last_shot: 0,
                    on_fortification: false,
                    is_shielded: false,
                },
                // Ground unit in cow-plague cloud -> MUST evade
                FriendlyUnitMicro {
                    unit_id: 402,
                    unit_type: UT_E_ARCHER,
                    pos: TilePos::new(130, 130),
                    hp: 10_000.0,
                    max_hp: 10_000.0,
                    engaged_target_id: 0,
                    ticks_since_last_shot: 0,
                    on_fortification: false,
                    is_shielded: false,
                },
                // Wall unit in cow-plague cloud -> 0 damage per OpenSHC, must NOT leave wall!
                FriendlyUnitMicro {
                    unit_id: 403,
                    unit_type: UT_E_XBOW,
                    pos: TilePos::new(130, 130),
                    hp: 15_000.0,
                    max_hp: 15_000.0,
                    engaged_target_id: 0,
                    ticks_since_last_shot: 0,
                    on_fortification: true,
                    is_shielded: false,
                },
                // Unshielded unit in lethal volley -> MUST evade
                FriendlyUnitMicro {
                    unit_id: 404,
                    unit_type: UT_E_ARCHER,
                    pos: TilePos::new(160, 160),
                    hp: 6_000.0,
                    max_hp: 10_000.0,
                    engaged_target_id: 0,
                    ticks_since_last_shot: 0,
                    on_fortification: false,
                    is_shielded: false,
                },
            ],
            enemy_units: Vec::new(),
            hazards: vec![
                HazardZone {
                    kind: HazardKind::PitchFire,
                    pos: TilePos::new(100, 100),
                    radius: 1,
                    incoming_dps_100t: 0.0,
                },
                HazardZone {
                    kind: HazardKind::PlagueCloud,
                    pos: TilePos::new(130, 130),
                    radius: 2,
                    incoming_dps_100t: 0.0,
                },
                HazardZone {
                    kind: HazardKind::LethalVolley,
                    pos: TilePos::new(160, 160),
                    radius: 1,
                    incoming_dps_100t: 3_000.0,
                },
            ],
        };

        for rules in [&van, &asc] {
            let plan = plan_micro(&snap, rules, &profile);
            assert!(plan.want_well);
            assert!(plan.want_water_pot);
            assert!(plan.want_apothecary);
            assert!(plan.orders.iter().any(|o| o.unit_id == 401 && o.kind == MicroOrderKind::EvadeHazard));
            assert!(plan.orders.iter().any(|o| o.unit_id == 402 && o.kind == MicroOrderKind::EvadeHazard));
            assert!(
                !plan.orders.iter().any(|o| o.unit_id == 403),
                "OpenSHC: wall/tower units take 0 cow-plague damage and must stay on wall!"
            );
            assert!(plan.orders.iter().any(|o| o.unit_id == 404 && o.kind == MicroOrderKind::EvadeHazard));
        }

        // Zero-timer invariance: identical MicroSnapshot always produces identical MicroPlan
        let ref_plan = plan_micro(&snap, &van, &profile);
        for _tick in [0u64, 500, 25_000, 120_000] {
            assert_eq!(plan_micro(&snap, &van, &profile), ref_plan);
        }
    }
}
