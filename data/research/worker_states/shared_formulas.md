# Shared worker formulas, read from the game code (01.12.2026, SAI)

Source: OpenSHC-named decompile of the base StrongholdCrusader.exe (Ghidra project OpenSHC-ref), dumped with
tools/research/ghidra/DumpFunktionen.java into decompiled_helpers.c, decompiled_move.c, decompiled_move2.c (stripped *_logic.c).
Read by hand. Not measured in the game yet. Liga values (rebalancer) may replace tables - noted where.

## 1. Goods per trip - ComputeGoodsProduced @ 0x00530D70

    P = player.fearFactorProductivity; if P < 101: P = 100
    if game mode != GM_SOLITARY and boost: P += 50
    x = (P - 100) * base + unit.productivityMod100        # (P-100)*base*100/100
    goods = base + x // 100 ; unit.productivityMod100 = x % 100   # remainder carried to the next trip

Bad things (P > 100) raise goods per trip; good things never lower it (they cause breaks, section 2).

## 2. Breaks - ConsiderHavingABreakNowUnk @ 0x00530C40, SetRestingForUnit @ 0x00549B30

Checked when the worker sets out to his workplace (ConsiderTakingABreakUnk) and after unloading (ConsiderHavingABreakNow).

    if destinationNeeded == NEEDED and P < 100 and unit.av > 100:
        target = (100 - P) * av / 100            # break length in ticks
        if banked < target: go to break (state 121, see note) and remember the state to return to
        else banked -= target
    SetRestingForUnit: walks to a random building with positive fear factor (pickARandomPositiveFearFactorBuilding);
    none -> no break, back to the saved state. Break ends when idle > target; overshoot is banked.

av = ticks counted while working (IncrementAndOptionalUpdateAVValueRelated @ 0x00530B40 adds 1 per call to a per-activity
counter; with updateAV the counters are summed into av).
Note: ConsiderHavingABreakNow sets state US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk = 112|8|1 = 121 -> state 121 is the break.

## 3. Productivity P from the fear factor - updateFearFactorProductivity @ 0x00458EC0 (base game values)

    fear -5 or lower: 150, -4: 140, -3: 130, -2: 120, -1: 110, 0: 100, 1: 90, 2: 80, 3: 70, 4: 60, 5+: 50
Liga file liga_ai.json fear_factor.productivity says [180,164,148,132,116,100,92,84,76,68,60]; the rebalancer patches this.
The live values must be read from the running game (code bytes at 0x00458EC0 or the player field), not assumed.

## 4. Walking - updateUnits @ 0x00579300 (movement part), processUnitMove @ 0x00578C40, calculateUnitMovementSpeed @ 0x0052F7E0

Per tick: counter += 1. When  S = calculatedMovementSpeed + stateBasedSpeed + moveDelay  is smaller than ticks since the
last move, processUnitMove runs: one move every (S + 1) ticks.
processUnitMove does (stateBasedSpeed + extra(+0x3D2) + 1) micro steps; every 8 micro steps the unit enters the next tile
of its path plan, straight and diagonal alike (8 micro steps per tile in both cases).

    ticks_per_tile = 8 * (S + 1) / (stateBasedSpeed + extra + 1)

calculatedMovementSpeed = unit type movementSpeed (data table) + terrain: climbing +1/+3/+4/+5 by height step,
some ground flags +2 / +4 / +6, otherwise +3 when the unit had negativeHeight; recalculated after a move only every 8th move
on plain ground, every 4th on building tiles/special logic flags (0x10000500).
moveDelay drops by 2 per move.
Check against measurement: apple farmer 16 ticks per tile on plain ground (30.11., lauf10q/lauf40o) = 8 * 2 / 1, i.e. S = 1
with one micro step per move. The per-type movementSpeed and stateBasedSpeed values are data - read them from the game.

## 5. Path length

Paths are tile sequences from the path planner (8 directions); time = tiles * ticks_per_tile. The Kern already computes
8-way shortest paths around building footprints (bauer_sim::Wege, BFS) - median 0 ticks off on 439 measured apple carries.
