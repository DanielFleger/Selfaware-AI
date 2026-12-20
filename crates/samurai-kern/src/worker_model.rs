//! Worker timing and output formulas, read from the game code (01.12.2026, #367). Daniel 18:48: "Ja formeln bauen nachdem du alles im
//! code gelesen hat und danach erst messen im spiel." Sources: data/research/worker_states/worker_states_from_code.json and
//! shared_formulas.md (line references there). Nothing here is fitted to a measurement; animation table lengths are parameters because
//! they are data in the exe, not code.

/// Game mode switch the code tests everywhere: GM_SOLITARY or not.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Mode {
    Solitary,
    Other,
}

/// ComputeGoodsProduced (H:4124-4148): goods for one trip and the carry for the next trip.
pub fn goods_per_trip(base: i32, boost: bool, productivity: i32, mode: Mode, carry: i32) -> (i32, i32) {
    let mut p = productivity.max(100); // source: H:4132-4134, below 101 the game uses 100
    if mode != Mode::Solitary && boost {
        p += 50; // source: H:4135-4137
    }
    let x = (p - 100) * base + carry; // source: H:4138-4141
    (base + x / 100, x % 100)
}

/// Break length in ticks after a work cycle (ConsiderHavingABreakNow H:4082-4104): None when no break is due.
pub fn break_ticks(productivity: i32, av: i32, banked: i32) -> Option<i32> {
    if productivity >= 100 || av <= 100 {
        return None; // source: H:4090
    }
    let target = (100 - productivity) * av / 100; // source: H:4091
    if banked < target { Some(target - banked) } else { None }
}

/// Ticks to walk one tile (updateUnits M:537-565, processUnitMove): one move every (speed + state_speed + delay + 1) ticks,
/// (state_speed + extra + 1) micro steps per move, 8 micro steps per tile, straight and diagonal alike.
pub fn ticks_per_tile(calc_speed: i32, state_speed: i32, move_delay: i32, extra: i32) -> f64 {
    let per_move = (calc_speed + state_speed + move_delay + 1) as f64; // source: decompiled_move.c:591-595 (move_logic.c:541-545)
    let steps_per_move = (state_speed + extra + 1).max(1) as f64; // source: processUnitMove loop 0..=speedCategory+extra
    8.0 * per_move / steps_per_move // source: movementRelated counts to 8 per tile
}

/// Ticks of a walk over `tiles` tiles (8-way path length) at `per_tile` ticks each.
pub fn walk_ticks(tiles: i32, per_tile: f64) -> f64 {
    tiles as f64 * per_tile
}

/// Fixed waits written in the code (calls of the worker update; one call per tick assumed, see open points).
pub mod wait {
    pub const FIND_STORE_WOOD: i32 = 21; // source: W:3569-3574 woodcutter state 7
    pub const FIND_STORE: i32 = 11; // source: W:6003-6007 wheat 9, W:8275-8280 brewer 7, W:4083-4086 fletcher 6
    pub const UNLOAD_PER_ITEM: i32 = 5; // source: W:3607-3612 woodcutter 8, W:8308-8313 brewer 8, W:6100-6104 wheat 10
    pub const SAW_PER_LOG: i32 = 48; // source: W:3531-3538 woodcutter state 6 (0x30)
    pub const WORKSHOP_STEP: i32 = 30; // source: W:4054-4060 fletcher 5, W:8235 brewer 6, W:9089 smith 6 (0x1e)
    pub const FADE: i32 = 17; // source: W:8396 brewer 109, W:9709-9713 armorer 109
    pub const DECIDE_WOOD: i32 = 10; // source: W:3281-3285 woodcutter state 0 (preset to 10 after a log, W:3501)
    pub const QUARRY_WAIT: i32 = 20; // source: W:5062-5067 quarry worker 1, W:5359-5365 state 2
    pub const ASSIGN_PERIOD: i32 = 200; // source: processSingleTimeTick load balancer, peasants assigned every 200 ticks
}

/// Data read from the game file (data/research/worker_states/exe_data.json, Ghidra dump of the base exe, 01.12.2026).
pub mod data {
    /// DAT_UNIT_MOVEMENT_SPEED_ARRAY @+0x654, index = UnitType (first 37 entries).
    pub const MOVE_SPEED: [i32; 37] = [1, 1, 1, 2, 3, 1, 1, 2, 2, 3, 1, 1, 1, 1, 1, 1, 2, 3, 3, 3, 3, 3, 1, 2, 1, 2, 1, 4, 1, 1, 1, 2, 2, 2, 1, 5, 3]; // source: data_dump.txt
    /// Ticks per unit animation frame where the code sets animationSpeed 2 (frame every speed + 1 ticks, updateUnits M:477-496).
    pub const TICKS_PER_FRAME: f64 = 3.0; // source: animationSpeed 2 in the worker states (U:4060, 4141, 8670); checked on the apple farmer
    pub const APPLE_PICK_FRAMES: i32 = 24; // source: field261_0x4f40, end at entry 24
    pub const APPLE_IDLE_FRAMES: i32 = 132; // source: DAT_AnimationAppleFarm, end at entry 132
    pub const WOOD_FELL_FRAMES: i32 = 20; // source: field213_0x3ff4 (one fell pass)
    pub const WOOD_CHOP_FIRST_FRAMES: i32 = 20; // source: field214_0x4020
    pub const WOOD_CHOP_NEXT_FRAMES: i32 = 15; // source: field215_0x404c (passes 2-4)
    pub const WOOD_HUT_SAW_FRAMES: i32 = 96; // source: building field54_0x4bac
    /// Building animation: one frame every animAdvanceThrottles[type] updates (updateBuildings 0x00422E20, @0x3de4).
    pub const HUT_THROTTLE: i32 = 4; // source: animAdvanceThrottles[3]
    /// Logs per tree and fell hits by tree stage 0..6 (DAT_TreeRelated1/2, setTreeStageRelatedValues 0x004F2020).
    pub const TREE_LOGS: [i32; 7] = [0, 1, 2, 4, 9, 9, 0]; // source: exe_data.json trees
    pub const TREE_FELL_HITS: [i32; 7] = [0, 2, 3, 4, 5, 5, 0]; // source: exe_data.json trees
    /// Liga productivity by fear level -5..+5 (rebalancer writes it into updateFearFactorProductivity, liga_ai.json).
    pub const LIGA_PRODUCTIVITY: [i32; 11] = [180, 164, 148, 132, 116, 100, 92, 84, 76, 68, 60]; // source: liga_ai.json fear_factor.productivity
    /// Liga resting factor: SetRestingForUnit counts idle += 2 per tick (patch at 0x549B3A), so a break of T ticks ends after T/2.
    pub const LIGA_RESTING_FACTOR: i32 = 2; // source: liga_ai.json fear_factor.resting_factor, rebalancer init.lua:1371
    /// Worker assignment order without fire (DAT_BuildingPrioritiesWhenNoFire), BuildingType, earlier = served first.
    pub const PRIORITY_NO_FIRE: [i32; 21] = [32, 7, 33, 30, 17, 34, 3, 20, 4, 5, 6, 12, 13, 14, 15, 16, 70, 27, 31, 18, 22]; // source: data_dump_tables.txt

    /// Ticks per tile on plain ground for a unit type with the code's per-mode override.
    pub fn ticks_per_tile_for(unit_type: usize, speed_override: Option<i32>) -> f64 {
        let s = speed_override.unwrap_or(MOVE_SPEED[unit_type]);
        super::ticks_per_tile(s, 0, 0, 0)
    }
}

/// Liga break length in ticks (the break target is counted down `resting_factor` per tick).
pub fn liga_break_ticks(productivity: i32, av: i32, banked: i32) -> Option<i32> {
    break_ticks(productivity, av, banked).map(|t| (t + data::LIGA_RESTING_FACTOR - 1) / data::LIGA_RESTING_FACTOR)
}

/// One woodcutter round trip, all code parts known except the animation lengths (parameters):
/// walk to tree + fell + 4 chops + walk home, three times, then 3 saw steps, store search, walk, unload, walk home.
pub struct WoodcutterTrip {
    pub tiles_to_tree: i32,
    pub tiles_to_store: i32,
    pub per_tile: f64,
    pub fell_anim: f64,
    pub chop_anim: f64,
    pub hut_anim: f64,
    pub idle_anim: f64,
}

impl WoodcutterTrip {
    pub fn ticks(&self, load: i32) -> f64 {
        let to_tree = walk_ticks(self.tiles_to_tree, self.per_tile);
        // after a delivered log the decide wait is preset to its end (W:3501), so only the first log waits DECIDE_WOOD
        let one_log = to_tree + self.fell_anim + 4.0 * self.chop_anim + to_tree;
        let logs = 3.0 * one_log + wait::DECIDE_WOOD as f64; // the first decide waits 10, the next ones 0
        let saw = 3.0 * (wait::SAW_PER_LOG as f64 + self.hut_anim);
        let deliver = wait::FIND_STORE_WOOD as f64 + 2.0 * walk_ticks(self.tiles_to_store, self.per_tile) + (load * wait::UNLOAD_PER_ITEM) as f64;
        logs + saw + deliver + self.idle_anim
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn goods_match_the_code_comment_and_measurement() {
        // woodcutter base 12: 12 in solitary at P 100 (measured 30.11.: 12 per trip), 18 in other modes
        assert_eq!(goods_per_trip(12, true, 100, Mode::Solitary, 0), (12, 0));
        assert_eq!(goods_per_trip(12, true, 100, Mode::Other, 0), (18, 0));
        // the code's own comment: base 1, P 150 -> 1, 2, 1, 2
        let (a, c) = goods_per_trip(1, true, 100, Mode::Other, 0);
        let (b, c2) = goods_per_trip(1, true, 100, Mode::Other, c);
        let (d, _) = goods_per_trip(1, true, 100, Mode::Other, c2);
        assert_eq!((a, b, d), (1, 2, 1));
        // good things never lower the goods: P 60 counts as 100
        assert_eq!(goods_per_trip(8, false, 60, Mode::Solitary, 0), (8, 0));
        // bad things raise them: wheat base 2 at P 150 -> 3
        assert_eq!(goods_per_trip(2, false, 150, Mode::Solitary, 0), (3, 0));
    }

    #[test]
    fn breaks_only_with_good_things() {
        assert_eq!(break_ticks(100, 500, 0), None);
        assert_eq!(break_ticks(150, 500, 0), None);
        assert_eq!(break_ticks(80, 100, 0), None); // av must exceed 100
        assert_eq!(break_ticks(80, 500, 0), Some(100)); // (100-80)*500/100
        assert_eq!(break_ticks(80, 500, 40), Some(60));
        assert_eq!(break_ticks(80, 500, 200), None); // banked covers it
    }

    #[test]
    fn walking_matches_the_apple_farmer_measurement() {
        // 30.11. measured 16 ticks per tile on plain ground: speed sum 1, one micro step per move
        assert_eq!(ticks_per_tile(1, 0, 0, 0), 16.0);
        assert_eq!(ticks_per_tile(3, 0, 0, 0), 32.0);
        assert_eq!(walk_ticks(10, 16.0), 160.0);
    }

    #[test]
    fn liga_values() {
        // fear -5 -> 180, 0 -> 100, +5 -> 60
        assert_eq!((data::LIGA_PRODUCTIVITY[0], data::LIGA_PRODUCTIVITY[5], data::LIGA_PRODUCTIVITY[10]), (180, 100, 60));
        // woodcutter base 12 at the worst fear factor in the Liga: 12 + 80*12/100 = 21 (9 + carry 60)
        assert_eq!(goods_per_trip(12, true, data::LIGA_PRODUCTIVITY[0], Mode::Solitary, 0), (21, 60));
        // break (100-60)*500/100 = 200 ticks of target, counted twice as fast -> 100 ticks
        assert_eq!(liga_break_ticks(60, 500, 0), Some(100));
        // a full-grown tree gives 9 logs after 5 hits; one board in the hut takes 96 frames x 4
        assert_eq!((data::TREE_LOGS[4], data::TREE_FELL_HITS[4]), (9, 5));
        assert_eq!(data::WOOD_HUT_SAW_FRAMES * data::HUT_THROTTLE, 384);
    }

    #[test]
    fn exe_data_matches_the_measurements() {
        // apple farmer: speed 1 -> 16 ticks/tile, pick 24 frames x 3 = 72 (measured median 75), idle 132 x 3 = 396 (measured 395)
        assert_eq!(data::ticks_per_tile_for(13, None), 16.0);
        assert_eq!(data::APPLE_PICK_FRAMES as f64 * data::TICKS_PER_FRAME, 72.0);
        assert_eq!(data::APPLE_IDLE_FRAMES as f64 * data::TICKS_PER_FRAME, 396.0);
        // woodcutter speed 2 -> 24 ticks/tile, brewer 3 -> 32, 16 with the non-solitary override 1
        assert_eq!(data::ticks_per_tile_for(3, None), 24.0);
        assert_eq!(data::ticks_per_tile_for(17, None), 32.0);
        assert_eq!(data::ticks_per_tile_for(17, Some(1)), 16.0);
        // wheat farms are served before woodcutters, woodcutters before fletchers
        let pos = |t: i32| data::PRIORITY_NO_FIRE.iter().position(|&x| x == t).unwrap();
        assert!(pos(30) < pos(3) && pos(3) < pos(12));
    }

    #[test]
    fn woodcutter_trip_adds_the_code_parts() {
        let t = WoodcutterTrip { tiles_to_tree: 0, tiles_to_store: 0, per_tile: 16.0, fell_anim: 0.0, chop_anim: 0.0, hut_anim: 0.0, idle_anim: 0.0 };
        // without walking and animations: decide 10 + saw 3*48 + store search 21 + unload 12*5
        assert_eq!(t.ticks(12), 10.0 + 144.0 + 21.0 + 60.0);
    }
}
