//! Declarative personality profile (`PersonalityProfile`) parsed from `ai.json` v2 JSON.
//!
//! Enforces strict competence floors so no synthetic parameter or authoring typo can
//! lobotomize tower defense, walls, workshops, counter-adaptation, or siege engineering,
//! while leaving valid author choices untouched.

use crate::json_lite::Json;

/// Indices into `PersonalityProfile::role_affinity`.
pub const ROLE_STEALTH_STRIKE: usize = 0;
pub const ROLE_FIRE_RAIDER: usize = 1;
pub const ROLE_MOBILE_SKIRMISH: usize = 2;
pub const ROLE_RANGED_DPS: usize = 3;
pub const ROLE_HEAVY_MELEE: usize = 4;
pub const ROLE_SIEGE_BREACH: usize = 5;

pub const ROLE_NAMES: [&str; 6] = [
    "stealth_strike",
    "fire_raider",
    "mobile_skirmish",
    "ranged_dps",
    "heavy_melee",
    "siege_breach",
];

// Competence floor & ceiling constants (never lobotomize core survival/siege/eco pillars).
pub const MIN_TOWER_INVESTMENT_BIAS: f64 = 0.35;
pub const MAX_TOWER_INVESTMENT_BIAS: f64 = 3.0;
pub const MIN_MOAT_ROI_MULTIPLIER: f64 = 0.25;
pub const MAX_MOAT_ROI_MULTIPLIER: f64 = 3.0;
pub const MIN_GRANARY_RING_PRIORITY: f64 = 0.30;
pub const MAX_GRANARY_RING_PRIORITY: f64 = 3.0;
pub const MIN_ENCLOSE_PERIMETER_TILES: u32 = 40;
pub const MAX_ENCLOSE_PERIMETER_TILES: u32 = 260;
pub const MIN_WEAPON_PROD_VS_MERC_BIAS: f64 = 0.20;
pub const MAX_WEAPON_PROD_VS_MERC_BIAS: f64 = 4.0;
pub const MIN_PAYBACK_MAX_MONTHS: f64 = 3.0;
pub const MAX_PAYBACK_MAX_MONTHS: f64 = 24.0;
pub const MIN_RISK_QUANTILE: f64 = 0.15;
pub const MAX_RISK_QUANTILE: f64 = 0.95;
pub const MIN_COUNTER_ADAPTATION_WEIGHT: f64 = 0.35;
pub const MAX_COUNTER_ADAPTATION_WEIGHT: f64 = 2.5;
pub const MIN_DEFENCE_CHEST_COVERAGE: f64 = 0.25;
pub const MAX_DEFENCE_CHEST_COVERAGE: f64 = 2.0;
pub const MIN_ROLE_AFFINITY: f64 = 0.20;
pub const MIN_CORE_ROLE_AFFINITY: f64 = 0.35; // ranged_dps & siege_breach
pub const MAX_ROLE_AFFINITY: f64 = 3.0;

/// Declarative AI personality & doctrine parameters parsed from `ai.json` v2.
#[derive(Debug, Clone, PartialEq)]
pub struct PersonalityProfile {
    pub id: String,
    pub tower_investment_bias: f64,
    pub moat_roi_multiplier: f64,
    pub granary_ring_priority: f64,
    pub enclose_perimeter_max_tiles: u32,
    pub weapon_prod_vs_merc_bias: f64,
    pub retool_fletchers: bool,
    /// Opt-in `#422` razor-food trick: trims Granary reserve to exact next-consumption-tick need
    /// to liquidate surplus food for gold. Strictly `false` by default (safe cushion preserved)!
    pub allow_razor_food_trick: bool,
    pub payback_max_months: f64,
    pub risk_quantile: f64,
    pub counter_adaptation_weight: f64,
    pub defence_chest_coverage: f64,
    pub fear_factor_eco_target: i8,
    pub fear_factor_combat_target: i8,
    /// `[stealth_strike, fire_raider, mobile_skirmish, ranged_dps, heavy_melee, siege_breach]`.
    pub role_affinity: [f64; 6],
    pub primary_strategy: String,
}

impl Default for PersonalityProfile {
    fn default() -> Self {
        Self {
            id: "SamurAI".to_string(),
            tower_investment_bias: 1.0,
            moat_roi_multiplier: 1.0,
            granary_ring_priority: 1.0,
            enclose_perimeter_max_tiles: 120,
            weapon_prod_vs_merc_bias: 1.0,
            retool_fletchers: true,
            allow_razor_food_trick: false,
            payback_max_months: 12.0,
            risk_quantile: 0.55,
            counter_adaptation_weight: 1.0,
            defence_chest_coverage: 0.80,
            fear_factor_eco_target: -5,
            fear_factor_combat_target: 5,
            role_affinity: [1.0, 0.9, 1.0, 1.25, 1.15, 1.1],
            primary_strategy: "eco.growth_first".to_string(),
        }
    }
}

impl PersonalityProfile {
    /// Parses a `PersonalityProfile` directly from raw JSON text and validates competence floors.
    pub fn from_json_str(input: &str) -> Result<Self, String> {
        let json = Json::parse(input)?;
        Self::from_json(&json)
    }

    /// Parses a `PersonalityProfile` from an `ai.json` v2 (or v1) `Json` document.
    ///
    /// Supports both flat top-level keys and a nested `"personality"` / `"profile"` object.
    /// Automatically applies competence-floor validation without mutating valid author choices.
    pub fn from_json(json: &Json) -> Result<Self, String> {
        if json.as_obj().is_none() {
            return Err("ai.json root must be a JSON object".to_string());
        }
        let mut p = Self::default();

        // Accept nested "personality" or "profile" section if present, with top-level fallback
        let section = json
            .get("personality")
            .or_else(|| json.get("profile"))
            .filter(|v| v.as_obj().is_some())
            .unwrap_or(json);

        let lookup = |key: &str| section.get(key).or_else(|| json.get(key));

        if let Some(id) = lookup("id")
            .or_else(|| json.get("name"))
            .and_then(Json::as_str)
            .filter(|s| !s.trim().is_empty())
        {
            p.id = id.trim().to_string();
        }
        if let Some(v) = lookup("tower_investment_bias").and_then(Json::as_f64) {
            p.tower_investment_bias = v;
        }
        if let Some(v) = lookup("moat_roi_multiplier").and_then(Json::as_f64) {
            p.moat_roi_multiplier = v;
        }
        if let Some(v) = lookup("granary_ring_priority").and_then(Json::as_f64) {
            p.granary_ring_priority = v;
        }
        if let Some(v) = lookup("enclose_perimeter_max_tiles").and_then(Json::as_u32) {
            p.enclose_perimeter_max_tiles = v;
        }
        if let Some(v) = lookup("weapon_prod_vs_merc_bias").and_then(Json::as_f64) {
            p.weapon_prod_vs_merc_bias = v;
        }
        if let Some(v) = lookup("retool_fletchers").and_then(Json::as_bool) {
            p.retool_fletchers = v;
        }
        if let Some(v) = lookup("allow_razor_food_trick").and_then(Json::as_bool) {
            p.allow_razor_food_trick = v;
        }
        if let Some(v) = lookup("payback_max_months").and_then(Json::as_f64) {
            p.payback_max_months = v;
        }
        if let Some(v) = lookup("risk_quantile").and_then(Json::as_f64) {
            p.risk_quantile = v;
        }
        if let Some(v) = lookup("counter_adaptation_weight").and_then(Json::as_f64) {
            p.counter_adaptation_weight = v;
        }
        if let Some(v) = lookup("defence_chest_coverage").and_then(Json::as_f64) {
            p.defence_chest_coverage = v;
        }
        if let Some(v) = lookup("fear_factor_eco_target").and_then(Json::as_i8) {
            p.fear_factor_eco_target = v;
        }
        if let Some(v) = lookup("fear_factor_combat_target").and_then(Json::as_i8) {
            p.fear_factor_combat_target = v;
        }
        if let Some(ra) = lookup("role_affinity") {
            match ra {
                Json::Arr(items) => {
                    for (i, item) in items.iter().take(6).enumerate() {
                        if let Some(v) = item.as_f64() {
                            p.role_affinity[i] = v;
                        }
                    }
                }
                Json::Obj(_) => {
                    for (i, &name) in ROLE_NAMES.iter().enumerate() {
                        if let Some(v) = ra.get(name).and_then(Json::as_f64) {
                            p.role_affinity[i] = v;
                        }
                    }
                }
                _ => {}
            }
        }
        if let Some(s) = lookup("primary_strategy")
            .and_then(Json::as_str)
            .filter(|s| !s.trim().is_empty())
        {
            p.primary_strategy = s.trim().to_string();
        }

        let _ = p.validate_and_clamp();
        Ok(p)
    }

    /// Enforces competence floor and safety ceiling bounds on every knob.
    ///
    /// Returns a list of human-readable notices for any field that had to be clamped.
    /// Valid author values within competence bounds are never mutated.
    pub fn validate_and_clamp(&mut self) -> Vec<String> {
        let mut notes = Vec::new();
        if self.id.trim().is_empty() {
            self.id = "SamurAI".to_string();
            notes.push("id defaulted to SamurAI".to_string());
        }
        if self.primary_strategy.trim().is_empty() {
            self.primary_strategy = "eco.growth_first".to_string();
            notes.push("primary_strategy defaulted to eco.growth_first".to_string());
        }

        clamp_f64(
            &mut self.tower_investment_bias,
            MIN_TOWER_INVESTMENT_BIAS,
            MAX_TOWER_INVESTMENT_BIAS,
            1.0,
            "tower_investment_bias",
            &mut notes,
        );
        clamp_f64(
            &mut self.moat_roi_multiplier,
            MIN_MOAT_ROI_MULTIPLIER,
            MAX_MOAT_ROI_MULTIPLIER,
            1.0,
            "moat_roi_multiplier",
            &mut notes,
        );
        clamp_f64(
            &mut self.granary_ring_priority,
            MIN_GRANARY_RING_PRIORITY,
            MAX_GRANARY_RING_PRIORITY,
            1.0,
            "granary_ring_priority",
            &mut notes,
        );
        let clamped_perim = self
            .enclose_perimeter_max_tiles
            .clamp(MIN_ENCLOSE_PERIMETER_TILES, MAX_ENCLOSE_PERIMETER_TILES);
        if clamped_perim != self.enclose_perimeter_max_tiles {
            notes.push(format!(
                "enclose_perimeter_max_tiles clamped {} -> {clamped_perim}",
                self.enclose_perimeter_max_tiles
            ));
            self.enclose_perimeter_max_tiles = clamped_perim;
        }
        clamp_f64(
            &mut self.weapon_prod_vs_merc_bias,
            MIN_WEAPON_PROD_VS_MERC_BIAS,
            MAX_WEAPON_PROD_VS_MERC_BIAS,
            1.0,
            "weapon_prod_vs_merc_bias",
            &mut notes,
        );
        clamp_f64(
            &mut self.payback_max_months,
            MIN_PAYBACK_MAX_MONTHS,
            MAX_PAYBACK_MAX_MONTHS,
            12.0,
            "payback_max_months",
            &mut notes,
        );
        clamp_f64(
            &mut self.risk_quantile,
            MIN_RISK_QUANTILE,
            MAX_RISK_QUANTILE,
            0.55,
            "risk_quantile",
            &mut notes,
        );
        clamp_f64(
            &mut self.counter_adaptation_weight,
            MIN_COUNTER_ADAPTATION_WEIGHT,
            MAX_COUNTER_ADAPTATION_WEIGHT,
            1.0,
            "counter_adaptation_weight",
            &mut notes,
        );
        clamp_f64(
            &mut self.defence_chest_coverage,
            MIN_DEFENCE_CHEST_COVERAGE,
            MAX_DEFENCE_CHEST_COVERAGE,
            0.80,
            "defence_chest_coverage",
            &mut notes,
        );

        let clamped_eco_fear = self.fear_factor_eco_target.clamp(-5, 2);
        if clamped_eco_fear != self.fear_factor_eco_target {
            notes.push(format!(
                "fear_factor_eco_target clamped {} -> {clamped_eco_fear}",
                self.fear_factor_eco_target
            ));
            self.fear_factor_eco_target = clamped_eco_fear;
        }
        let clamped_combat_fear = self.fear_factor_combat_target.clamp(0, 5);
        if clamped_combat_fear != self.fear_factor_combat_target {
            notes.push(format!(
                "fear_factor_combat_target clamped {} -> {clamped_combat_fear}",
                self.fear_factor_combat_target
            ));
            self.fear_factor_combat_target = clamped_combat_fear;
        }

        for (i, val) in self.role_affinity.iter_mut().enumerate() {
            let min_bound = if i == ROLE_RANGED_DPS || i == ROLE_SIEGE_BREACH {
                MIN_CORE_ROLE_AFFINITY
            } else {
                MIN_ROLE_AFFINITY
            };
            clamp_f64(
                val,
                min_bound,
                MAX_ROLE_AFFINITY,
                1.0,
                ROLE_NAMES[i],
                &mut notes,
            );
        }

        notes
    }

    /// Serializes this profile back into a canonical `ai.json` v2 `Json` object.
    pub fn to_json(&self) -> Json {
        Json::object(vec![
            ("id", Json::Str(self.id.clone())),
            (
                "tower_investment_bias",
                Json::Num(self.tower_investment_bias),
            ),
            ("moat_roi_multiplier", Json::Num(self.moat_roi_multiplier)),
            (
                "granary_ring_priority",
                Json::Num(self.granary_ring_priority),
            ),
            (
                "enclose_perimeter_max_tiles",
                Json::Num(self.enclose_perimeter_max_tiles as f64),
            ),
            (
                "weapon_prod_vs_merc_bias",
                Json::Num(self.weapon_prod_vs_merc_bias),
            ),
            ("retool_fletchers", Json::Bool(self.retool_fletchers)),
            (
                "allow_razor_food_trick",
                Json::Bool(self.allow_razor_food_trick),
            ),
            ("payback_max_months", Json::Num(self.payback_max_months)),
            ("risk_quantile", Json::Num(self.risk_quantile)),
            (
                "counter_adaptation_weight",
                Json::Num(self.counter_adaptation_weight),
            ),
            (
                "defence_chest_coverage",
                Json::Num(self.defence_chest_coverage),
            ),
            (
                "fear_factor_eco_target",
                Json::Num(self.fear_factor_eco_target as f64),
            ),
            (
                "fear_factor_combat_target",
                Json::Num(self.fear_factor_combat_target as f64),
            ),
            (
                "role_affinity",
                Json::Arr(self.role_affinity.iter().map(|&x| Json::Num(x)).collect()),
            ),
            ("primary_strategy", Json::Str(self.primary_strategy.clone())),
        ])
    }
}

fn clamp_f64(
    slot: &mut f64,
    min: f64,
    max: f64,
    fallback: f64,
    name: &str,
    notes: &mut Vec<String>,
) {
    if !slot.is_finite() {
        notes.push(format!("{name} non-finite -> {fallback}"));
        *slot = fallback;
        return;
    }
    let c = slot.clamp(min, max);
    if (c - *slot).abs() > 1e-12 {
        notes.push(format!("{name} clamped {} -> {c}", *slot));
        *slot = c;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_valid_author_profile_not_mutated_and_roundtrips() {
        let raw = r#"{
            "id": "WolfBastion",
            "tower_investment_bias": 1.6,
            "moat_roi_multiplier": 1.4,
            "granary_ring_priority": 1.2,
            "enclose_perimeter_max_tiles": 160,
            "weapon_prod_vs_merc_bias": 1.8,
            "retool_fletchers": true,
            "payback_max_months": 10.0,
            "risk_quantile": 0.65,
            "counter_adaptation_weight": 1.3,
            "defence_chest_coverage": 0.95,
            "fear_factor_eco_target": -5,
            "fear_factor_combat_target": 5,
            "role_affinity": {
                "stealth_strike": 0.6,
                "fire_raider": 0.5,
                "mobile_skirmish": 0.8,
                "ranged_dps": 1.5,
                "heavy_melee": 1.4,
                "siege_breach": 1.6
            },
            "primary_strategy": "fortress.siege_push"
        }"#;
        let mut p = PersonalityProfile::from_json_str(raw).unwrap();
        assert_eq!(p.id, "WolfBastion");
        assert_eq!(p.tower_investment_bias, 1.6);
        assert_eq!(p.enclose_perimeter_max_tiles, 160);
        assert_eq!(p.role_affinity[ROLE_RANGED_DPS], 1.5);
        assert_eq!(p.role_affinity[ROLE_SIEGE_BREACH], 1.6);
        assert!(p.validate_and_clamp().is_empty());

        let round = PersonalityProfile::from_json(&p.to_json()).unwrap();
        assert_eq!(p, round);
    }

    #[test]
    fn test_competence_floor_blocks_lobotomizing_knobs() {
        let hostile = r#"{
            "id": "BrokenMod",
            "tower_investment_bias": 0.0,
            "moat_roi_multiplier": -5.0,
            "enclose_perimeter_max_tiles": 0,
            "weapon_prod_vs_merc_bias": 0.0,
            "counter_adaptation_weight": 0.0,
            "defence_chest_coverage": 0.0,
            "fear_factor_combat_target": -5,
            "role_affinity": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        }"#;
        let p = PersonalityProfile::from_json_str(hostile).unwrap();
        assert!(p.tower_investment_bias >= MIN_TOWER_INVESTMENT_BIAS);
        assert!(p.moat_roi_multiplier >= MIN_MOAT_ROI_MULTIPLIER);
        assert!(p.enclose_perimeter_max_tiles >= MIN_ENCLOSE_PERIMETER_TILES);
        assert!(p.weapon_prod_vs_merc_bias >= MIN_WEAPON_PROD_VS_MERC_BIAS);
        assert!(p.counter_adaptation_weight >= MIN_COUNTER_ADAPTATION_WEIGHT);
        assert!(p.defence_chest_coverage >= MIN_DEFENCE_CHEST_COVERAGE);
        assert!(p.fear_factor_combat_target >= 0);
        assert!(p.role_affinity[ROLE_RANGED_DPS] >= MIN_CORE_ROLE_AFFINITY);
        assert!(p.role_affinity[ROLE_SIEGE_BREACH] >= MIN_CORE_ROLE_AFFINITY);
    }

    #[test]
    fn test_v1_samurai_ai_json_compatible() {
        let v1 = r#"{"name": "SamurAI", "retool_fletchers": false, "abilities": "all"}"#;
        let p = PersonalityProfile::from_json_str(v1).unwrap();
        assert_eq!(p.id, "SamurAI");
        assert!(!p.retool_fletchers);
        assert!(!p.allow_razor_food_trick);
        assert_eq!(p.tower_investment_bias, 1.0);
    }

    #[test]
    fn test_razor_food_trick_is_strictly_opt_in() {
        assert!(!PersonalityProfile::default().allow_razor_food_trick);
        let opt_in = PersonalityProfile::from_json_str(
            r#"{"id": "HighTricks", "allow_razor_food_trick": true}"#,
        )
        .unwrap();
        assert!(opt_in.allow_razor_food_trick);
        let round = PersonalityProfile::from_json(&opt_in.to_json()).unwrap();
        assert!(round.allow_razor_food_trick);
    }
}
