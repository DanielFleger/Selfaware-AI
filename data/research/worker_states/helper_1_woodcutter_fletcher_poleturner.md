Read-only report. Everything below comes from the code, with line numbers. Readings I could not confirm are marked "(reading)" or "(inferred)".

## 0. Files and conventions

Files (absolute):
- W = `C:\Users\danie\Desktop\Games\Stronghold_Crusader\Stronghold Crusader Modding\Tools\Selfaware-AI\data\research\worker_states\workers_logic.c`
- H = `C:\Users\danie\Desktop\Games\Stronghold_Crusader\Stronghold Crusader Modding\Tools\Selfaware-AI\data\research\worker_states\helpers_logic.c`
- E = `C:\Users\danie\Desktop\Games\Stronghold_Crusader\Stronghold Crusader Modding\Tools\Selfaware-AI\data\research\enum_einheitenzustaende.txt`

I used these only to resolve stripped or unclear lines:
- U = `...\worker_states\decompiled_workers.c`. This is the unstripped copy of W.
- S = `...\data\research\funktionswissen\unit_struktur_openshc_20261114.txt` (Unit field offsets).
- B = `...\data\research\struktur_Building.txt` (Building field offsets).
- M = `...\worker_states\decompiled_move.c`.

Read completely:
- W:3254-4321 and W:8454-8923 (the three workers).
- H:169-242, H:650-832, H:1180-1408 (the three buildings).
- Helpers: H:140-168, H:3804-3846, H:4041-4235.
- E (all of it).
- The hut and the fletcher workshop also exist in W (113-186, 187-369). The hut and workshop copies are the same length in both files. Sample identifiers sit at +56 (hut) and +463 (workshop) lines in both. I read the H copies.

Conventions:
- "call" means one run of the worker function for this unit. The dispatcher is not in the files, so one call per game tick is an assumption.
- "tracker" is `updateTickTracker`. "AV" is `IncrementAndOptionalUpdateAVValueRelated`. SET and NEEDED are `DNE_DESTINATION_HAS_BEEN_SET` and `DNE_DESTINATION_NEEDED`.
- "tracker<N return" means the counter is incremented first. The branch passes on the Nth call after the last reset to 0.
- State names in E: 0 DETERMINE_NEXT_STATE, 1 IDLE, 4 RELOAD_WEAPON, 5 AIM_WEAPON, 6 FIRE_WEAPON, 7 LOOK_AROUND, 8 STAND_UP, 109 JESTER_ROAM_TO, 110 DISAPPEAR, 111 DEATH_01, 113 DEATH_03.
- Not in E: 2, 3, 10 and 108 (0x6c). Composite states: 9 = STAND_UP|IDLE (8|1) and 121 = DEATH_02|STAND_UP|IDLE (112|8|1).
- The raw offsets in the code, resolved with S (`manningEngineerRef` is at +788):
  - -0x54 is `state` (+704).
  - -100 is `animationCycleNumber` (+688, int).
  - +0x24 is `workplaceBuildingID_1` (+824).
  - +0x60 is `destinationNeeded` (+884).
  - +0x6c is `substate` (+896).
- Building offsets from B: the raw "-8" from `resourceArray_resourceTypePlus1` (+288) is `state` (+280). The raw "-0x62" is `field66_0xbe` (+190).
- The DNE numeric values are not in E. Inferred from W:4023 (test `!= 0`), W:3386 (raw write 1) and W:4016-4017: SET = 0, NEEDED = 1.

## 1. Shared helpers (H)

**AV, H:4041-4081**
- Each call adds 1 to one of four cycle counters (`workTimer`, `workRelatedA`, `workRelatedB`, `workRelatedC`, chosen by `working`).
- With `updateAV=TRUE` (cycle end): `av` = sum of the four / number of counters above 0. Then `working` advances (0..3) and the next counter is zeroed (4048-4078).
- So `av` is the average number of AV calls per delivery cycle over the last four or fewer cycles. States that do not call AV are not counted.

**ConsiderHavingABreakNowUnk(unit, nextState), H:4082-4104**
- It returns FALSE unless `destinationNeeded == NEEDED` (4085).
- P is the player's `fearFactorProductivityUnk`. Only if P < 100 and `av` > 100: target = (100-P)*av/100 (4091).
- If `banked` < target: `cachedState` = nextState, `idle` = banked, `field170_0x2fe` = 0, state = 121, return TRUE (4094-4099). Otherwise `banked` -= target (4101).
- `ConsiderTakingABreakUnk(unit)` (H:4181-4186) is the same call with nextState = the current state.

**State 121, `SetRestingForUnit`, H:4187-4235**
- `idle`++ per call. The unit walks to a random positive-fear-factor building. If none exists it returns to `cachedState` at once (4200-4203).
- On arrival: if target < `idle`, the break is over. State = `cachedState`, `destinationNeeded` = 2 (4212-4222).
- Otherwise, if `field171_0x300` > 0 and `field170_0x2fe` == 0: state = `field171_0x300`, `field170_0x2fe` = 1 (4224-4229).
- `field171_0x300` is the free-time animation state: woodcutter 10 (W:3261), fletcher 8 (W:3854), poleturner 1 (W:8462).

**`SetStateToFreetimeWalking(unit, animDone, n)`, H:4105-4123**
- It only acts when `field170_0x2fe` == 1, which means during a break. Then `idle`++.
- If `animDone`: `substate`++ (back to 0 when >= n), `animationCycleNumber` = 0, state = 121, return 1.
- Otherwise it returns 0, so it does nothing in normal work.

**`ComputeGoodsProduced(unit, base, boost)`, H:4124-4148**
- P < 101 becomes 100. If `currentGameMode != GM_SOLITARY` and boost: P += 50.
- x = (P-100)*base + `productivityMod100`. Result = base + x/100. `productivityMod100` = x%100.
- The leftover comment (H:4142-4145) says base 1 at P=150 gives 1,2,1,2.

**P table, `updateFearFactorProductivity`, H:3804-3846**

| fear value v | P |
|---|---|
| ≤ -5 | 150 |
| -4 | 140 |
| -3 | 130 |
| -2 | 120 |
| -1 | 110 |
| 0 | 100 |
| 1 | 90 |
| 2 | 80 |
| 3 | 70 |
| 4 | 60 |
| ≥ 5 | 50 |

This is as written in the code. Runtime patching was not checked.

**Other helpers**
- `hasUnitReachedDestination` (H:4149-4160): TRUE if `tunnelerFinishedDigging` == 0 and (`climbDataID` == 0 or `destinationX_2Unk`/`Y_2Unk` == x/y).
- `setWorkplaceBuildingEntryAsTarget(unit,1)` (H:4161-4180): if the workplace uid still matches and `buildingIsAccessible(workplace,1)`, then `targetX_2`/`targetY_2` = building entry and it returns 1. Otherwise it returns 0.
- `updateBuildingSignpostCounter(b,p)` (H:140-168):
  - p=2 sets `state`=0, `animationIndex`=0, `field14_0x2c`=0 and returns 0.
  - p=3 holds the building animation (`animationIncrement`=0). Other p set `animationIncrement`=1.
  - `renderAnimation`=p, forced to 0 if `unknownStockpileOrSignpostRelated`==0. In that case the animation fields are reset and it returns 0.
  - It returns `field14_0x2c`, which the building sets to 1 when its animation sequence ends.

**Animation step rule (M:477-496, outside the assigned files)**
- Per tick `animationTicker`++. When `animationSpeed + animationLeapTicksTotal < animationTicker`, `animationCycleNumber`++. That is one step every (`animationSpeed`+1) ticks.
- `animationSpeed` lines were stripped from W. They are in U:
  - Woodcutter: 2 in states 2, 3 and 10 (U:4060, 4141, 4555).
  - Fletcher: state 8 = 5 (U:5102).
  - Poleturner: state 1 = 2 (U:10153).
  - Death branches use 2. The woodcutter melee branch uses 3 (U:4500).

**Default block, shared by all three (reached for state 110 and other unlisted states)**
- It calls `checkIfCitizenUnitIsAliveBasedOnState` (callee not read).
- With return 0 and a second value of 110 (0x6e): the fade counter is capped at 0x20 (32). The tracker is incremented, and tracker > 0x20 (32) sets `logicalState` = ULS_REMOVE. The workplace `idleTimerUnk` is set to 4000 on each call.
  - Lines: woodcutter W:3737-3759, fletcher W:4241-4257, poleturner W:8785-8797.
  - Only the woodcutter also adds 10 to the building's `unknownTickRelatedValue` (W:3747-3748).
- With return 0 and a second value other than 110: the state resets (woodcutter and fletcher to 0, poleturner to 1) and the unit stops walking (W:3733-3735, 4237-4239, 8781-8783). Only the woodcutter tests 106 (0x6a), a melee animation (W:3731, 3761-3780).
- With a non-zero return, a death animation table plays. Woodcutter and fletcher then set state 110 (W:3782-3795, 4259-4272). The poleturner sets ULS_REMOVE (W:8799-8812).

## 2. WOODCUTTER, W:3254-3843

**Setup, W:3257-3263**
- `field171_0x300` = 10 (3261). There is no `movementSpeed` override.
- `iVar15` (`workplaceBuildingTilePosition`) is reused as the tree index, written at 3304. `woodcutterTreeUID` is written at 3305.
- AV(FALSE) runs in states 1, 2, 3, 4, 5, 6, 8 and 9 (3334, 3393, 3453, 3497, 3515, 3530, 3604, 3674). AV(TRUE) runs once, at 3660, when unloading ends. It is not called in states 0, 7 and 10.

**State 0, DETERMINE_NEXT_STATE (W:3264-3332).** Decision: cut logs in the hut, or go to a tree.
- Fade: `isDisappearingUnk` != 0 means `disappearFadeAlphaCountdown`-- per call until negative, then both are cleared (3265-3274).
- `goToRallyPoint` != 0 means clear it, state 9, `destinationNeeded` = 2 (3275-3280).
- Timer: `animationCycleNumber`++ per call and return while < 10 (3281-3285). Reset to 0 at 3338, 3408, 3466, 3838. Set to 10 by state 4 (3501), so there is no wait after a log delivery.
- Logs in hut (`getBuildingResourceAmountByUid(..., RT_LOGS)`) > 2, meaning at least 3: `commitUnitLocation`, state 6, tracker = 0 (3286-3295).
- Otherwise `findTree(owner, x, y)` (3296-3298):
  - It returns 0: state 10 (3300-3303).
  - It finds a tree: store the index and uid (3304-3305). Then `findBestAdjacentClimbTileToTarget` (3306-3310).
  - Already on the climb tile: state 1 and `makeUnitStopWalkingByClearingPathProgressState` (3312-3317).
  - Otherwise `setDestinationForUnit(climbX, climbY)`. Failure gives state 10 (3318-3325). Success gives state 1 and `building.field273_0x2d4` = `totalSizeOfPathPlan` (3326-3331).
- Next states: 1, 6, 9, 10.

**State 1, IDLE (W:3333-3391).** Walking to the tree's climb tile.
- On arrival `animationCycleNumber` = 0 (3338).
- `unitOrderWhenOnSameTile` == 0 (3339):
  - Tree alive with matching uid: state 2 and `field_0x4c` = 0 (3358-3361).
  - Otherwise, if `isTreeAdult`: state 3 and `field_0x4c` = 0 (3353-3356).
  - Otherwise state 0 (3351).
- `unitOrderWhenOnSameTile` != 0: `findNeighbourTileThatCanServeAsClimbPointClosestToXY`, then `setDestinationForUnit(climb tile)` and stay in state 1 (3365-3383).
- If that finds no tile or fails, raw writes set state 9 and `destinationNeeded` = 1 (3385-3386). The unit walks home with no break check on this path, because NEEDED is 1.
- No timer constant. Next states: 0, 1, 2, 3, 9.

**State 2 (W:3392-3446).** Chopping the standing tree.
- Animation table `field213_0x3ff4[animationCycleNumber]` (value lookup stripped, see U:4078-4080). The sound plays at frame 12 (3402).
- Timer: exit when the animation value is < 1 (3407). Duration is table length x 3 ticks (`animationSpeed` 2). The table is not in the files.
- At the end `animationCycleNumber` = 0 (3408).
  - Tree not alive and not adult: state 0 (3413-3418).
  - Tree not alive but adult: state 3.
  - Tree alive: `damageTreeAndTriggerDeathIfDepleted(tree, 0xffffffff, uid)` (3422-3424). Return 0 stays in state 2 (another chop, 3425-3427). Non-zero gives state 3 and `field_0x4c` = 0 (3440-3441).
- Next states: 0, 2, 3.

**State 3 (W:3447-3495).** Chopping the felled tree, 4 passes, then walking home.
- Table by `field_0x4c`: 0 uses `field214_0x4020`, otherwise `field215_0x404c` (3454-3459). `animationSpeed` 2.
- Timer: `field_0x4c`++ after each finished pass, return while < 4 (3476-3480). That is 4 passes.
- After each pass, `isTreeAdult` false gives state 0 (3467-3474).
- After pass 4:
  - `advanceTreeDecayState` (3481).
  - `setWorkplaceBuildingEntryAsTarget(1)`: 0 gives `logicalState` = ULS_REMOVE (3483-3488).
  - `setDestinationForUnit(targetX_2, targetY_2)` (workplace entry, 3489-3492). Then state 4 (3493), even if that call failed.
- Next states: 0, 4.

**State 4, RELOAD_WEAPON (W:3496-3513).** Carrying the log to the hut.
- On arrival: `animationCycleNumber` = 10, state 0 (3501-3502).
- Resource: `addResourceToStockpile(workplace, uid, RT_LOGS, +1, cap 3, 1)` (3504-3505).

**State 5, AIM_WEAPON (W:3514-3528).** Waiting for the hut's saw animation.
- `updateBuildingSignpostCounter(workplace,1)` returns 0: wait (3516-3521). The wait length is the hut animation length (unknown).
- Then `addResourceToStockpile(workplace, uid, RT_WOOD, +1, cap 3, 1)` (3523-3524) and state 6 (3526).

**State 6, FIRE_WEAPON (W:3529-3566).** Hut work timer and log-to-wood loop.
- Timer: tracker++ and return while < 0x30 (48), holding the hut animation with `signpost(...,3)` (3531-3538).
- After 48 calls, logs = `getBuildingResourceAmountByUid(..., RT_LOGS)`:
  - Logs < 1: `addResourceToStockpile(workplace, uid, RT_WOOD, -3, cap 0, 1)` (3544-3545), `signpost(...,0)`, `resetUnitMovementState`, tracker = 0, state 7 (3553).
  - Logs >= 1: `addResourceToStockpile(workplace, uid, RT_LOGS, -1, cap 3, 1)` (3556-3557), `signpost(...,2)` (3558-3560), tracker = 0, state 5 (3564).
- With 3 logs the hut phase is 4 x 48 calls plus 3 animation waits (derived).
- Next states: 5, 7.

**State 7, LOOK_AROUND (W:3567-3602).** Find a stockpile and compute the load.
- Timer: tracker++ and return while < 0x15 (21) (3569-3574). The tracker is reset to 0 (3575).
- `getBuildingThatCanStoreThisResource(RT_WOOD, 1, owner)` (3576-3577).
  - It returns 0 and owner == current player: `PlayStockpileIsFullWarning` (3578-3582).
  - Not accessible: return and retry after 21 calls (3583-3586).
- `setDestinationForUnit(store buildingEntryX/Y)`. Failure: return (3587-3594).
- Success: target = store, state 8 (3595-3598). `resourceToDeposit` = `ComputeGoodsProduced(unit, base 0xc = 12, boost TRUE)` (3599-3600).
- Result with P <= 100: 12 if `currentGameMode == GM_SOLITARY`, otherwise 18 (P+50: 50*12 = 600, +6).

**State 8, STAND_UP (W:3603-3672).** Unloading wood at the stockpile.
- Timer: tracker++ and return while < 5 (3607-3612). Then the unit must have arrived (3613-3616). Tracker = 0 (3617). So one wood is deposited per 5 calls.
- `canBuildingStoreTheAmount(target, RT_WOOD, 0x30)` (3618-3621):
  - FALSE: look for another store (3623-3626). If none is accessible, `resourceToDeposit` = 0 (the remaining load is dropped, 3629). Otherwise retarget and `setDestinationForUnit(entry)` (3633-3638) and stay in state 8.
  - TRUE: `addResourceToStockpile(target, targetUID, RT_WOOD, +1, cap 0x30 = 48, 1)` (3643-3646), `finalWoodProduced[owner]`++ (3648-3650), `resourceToDeposit`-- (3651-3652).
- While `resourceToDeposit` > 0: return (3657-3659).
- Done: AV(TRUE) (3660). `setWorkplaceBuildingEntryAsTarget(1)`: 0 gives ULS_REMOVE (3661-3667). Otherwise state 9 and `destinationNeeded` = NEEDED (3669-3670).

**State 9, STAND_UP|IDLE (W:3673-3702).** Walking home.
- If `destinationNeeded` != SET:
  - `ConsiderTakingABreakUnk`. If TRUE, return (3676-3679). The state becomes 121 with `cachedState` = 9.
  - `setDestinationForUnit(targetX_2, targetY_2)` (workplace entry). Failure: state 110 and tracker = 0 (3680-3689). Success: `destinationNeeded` = SET (3691).
- On arrival, raw writes set `animationCycleNumber` = 10, `substate` = (low byte of `mapTimeInTicks` & 1) + 2, state 10 (3697-3701).
- Next states: 10, 110, 121.

**State 10 (no enum name; U:4554 comment "Freetime at good things"), W:3797-3842**
- Idle animation at the hut. It is also used when no tree is found, and as the break-place animation.
- `substate` 0..6 picks the table (3799-3821). `animationSpeed` 2.
- Animation end (value < 1) sets `DAT_UnitHasBecomeIdle` = 1 (3824-3827). Then `SetStateToFreetimeWalking(unit, ., 7)` returns 0, so `substate`++ (back to 0 when > 6), `animationCycleNumber` = 0, state 0 (3830-3841).
- During a break the same call returns 1 and the state becomes 121.

**Other state blocks**
- State 121 (W:3703-3706) calls `SetRestingForUnit`.
- State 108 / 0x6c (W:3708-3711) sets `stateBasedSpeed` = 0.
- State 111 (W:3712-3727) plays the death animation, then state 110.
- Default block: W:3728-3795.

**Handled but not set here:** 108 and 111 (and 121, set by the helpers at H:4098 and H:4119).
**Set but no own `==` block:** 110 (US_DISAPPEAR). It is set at W:3686 (state 9, `setDestinationForUnit` failed) and at the end of the death animations (3716, 3725, 3785, 3794). The default block handles it.

**Building: UpdateWoodcuttersHut, H:169-242**
- Raw items held: no capacity code in the building. The caps come from the worker calls: logs <= 3 (W:3505, 3557), wood <= 3 (W:3524).
- Worker timing: H:198-204 compares `field54_0x4bac[animationIndex]` < 1. Then `animationIndex` = 0, `field13_0x28`++, `field14_0x2c` = 1. That is the flag worker state 5 waits for.
- The table length and the `animationIndex` advance are not visible in these files.
- H:174-175: `renderAnimation` = (`workers[0]` != 0). The worker's signpost call overwrites it.
- H:187-194: `field273_0x2d4` (path length to the tree, written at W:3329-3330) is zeroed if `field269_0x2c8` != 0. The player's maximum is tracked in `someCount10`/`someCount11`. No effect on the worker.
- H:176-186: player counters. `AI::destroyBuildingIfNoWorker`, if non-zero, skips the rest.
- H:210-226: stack display from `resourceArray_resourceTypePlus1[1]` and `resourceWood`. That is display only.
- Nothing else changes the worker's timing or output.

## 3. FLETCHER, W:3844-4321

**Setup**
- W:3849-3851: if `currentGameMode != GM_SOLITARY`, `movementSpeed` = 2 on every call.
- W:3853-3854: `iVar11` = 8 and `field171_0x300` = 8. W:3904 sets `iVar11` = 1. These are the values the shared label W:3900-3902 writes into state.
- AV(FALSE) runs in states 1, 2, 3, 4, 5 and 7 (3906, 3960, 3999, 4031, 4052, 4119). AV(TRUE) runs at 4183. It is not called in states 0, 6 and 8.

**State 0 (W:3856-3903).** Decision: go for wood.
- `resourceToDeposit` = 0 (3857). Fade (3858-3867). Rally gives state 3 and `destinationNeeded` = 2 (3868-3873).
- `animationCycleNumber` = 0 (3874).
- `poleturner_spearOrPike` = (`producedItemType` != RT_BOW) + 2, so 2 for RT_BOW and 3 otherwise (3875-3877). It is used as the wood threshold at 3987.
- Store = `getStorageBuildingForResourceTypeAndAmount(RT_WOOD, 1, owner)` (3878-3879). `producedItemTypeNext` = `producedItemType` (3880-3882).
- Accessible: tracker = 0, target = store, `setDestinationForUnit(store entry)` (3885-3892). Failure gives state 8 (3894). Success gives state 1 (3897).
- Not accessible: state 8 (3900-3901).
- Next states: 1, 3, 8.

**State 1, IDLE (W:3904-3958).** At the stockpile, take 1 wood.
- On arrival `animationCycleNumber` = 0 (3911).
- Store uid matches and its `resourceWood` > 0 (3914-3915):
  - `addResourceToStockpile(store, uid, RT_WOOD, -1, cap 0x30, 1)` (3916-3917).
  - `resourceToDeposit` = 1 (3919). Tracker = 0 (3920).
  - `setWorkplaceBuildingEntryAsTarget(1)`: non-zero gives state 2 and `destinationNeeded` = NEEDED (3921-3926). Zero gives ULS_REMOVE (3929).
- Otherwise find another store (3932-3933):
  - Not accessible: `setWorkplaceBuildingEntryAsTarget`. Zero gives ULS_REMOVE. Otherwise state 3 and NEEDED (3936-3946). The unit walks home empty-handed.
  - Accessible: retarget and `setDestinationForUnit(entry)`. Failure: return. Success: state 1 again (3948-3957).
- Next states: 1, 2, 3.

**State 2 (W:3959-3997).** Carrying 1 wood to the workshop.
- If `destinationNeeded` != SET: `setDestinationForUnit(targetX_2, targetY_2)`. Failure: state 110 and tracker = 0 (3961-3970). Success: SET (3972). There is no break check in this state.
- On arrival: raw `animationCycleNumber` = 0 (3978). `addResourceToStockpile(workplace [raw +0x24], uid, RT_WOOD, +1, cap 0x30, 1)` (3979-3981). `resourceToDeposit` = 0 (3985).
- If `poleturner_spearOrPike` <= `building.resourceWood` (3987-3988): `producedItemTypeNext` = `producedItemType`, state 5, `commitUnitLocation`, tracker = 0 (3989-3993). Otherwise state 0 (3996, raw write at 4319).
- Next states: 0, 5, 110.

**State 3 (W:3998-4029).** Walking to the workshop without wood, or after a rally or break.
- `destinationNeeded` == NEEDED: `setDestinationForUnit(targetX_2, targetY_2)`. Failure sets `destinationNeeded` = DNE_FLETCHER_SPECIFIC_COUNTDOWN. Success sets SET (4001-4014).
- Otherwise, if `destinationNeeded` > 1: it is decremented by 1 (4016-4018), a countdown until NEEDED. The retry delay is DNE_FLETCHER_SPECIFIC_COUNTDOWN - 1 calls (inferred). The constant's value is unknown.
- Reached and raw `destinationNeeded` == 0 (4019-4025): `animationCycleNumber` = 0 and state 0 (4026-4027). If `destinationNeeded` != 0, return.
- Next state: 0.

**State 4, RELOAD_WEAPON (W:4030-4050).** Workshop animation runs, then production.
- `signpost(workplace,1)` returns 0: wait (4033-4038). The wait length is the workshop animation length (unknown).
- Then `signpost(...,0)` (4039-4041), `resetUnitMovementState`, tracker = 0, state 6 (4044-4045).
- `resourceToDeposit` = `ComputeGoodsProduced(unit, base 1, boost TRUE)` (4046-4047). With P <= 100 that is 1 if `GM_SOLITARY`. Otherwise it is 1,2,1,2.

**State 5, AIM_WEAPON (W:4051-4078).** Work timer.
- Timer: tracker++ and return while < 0x1e (30), holding the animation with `signpost(...,3)` (4054-4060). The tracker was reset at 3993.
- After 30 calls, wood in the workshop (`getBuildingResourceAmountByUid`, RT_WOOD):
  - < 1: `resetUnitMovementState`, tracker = 0, state 0 (4065-4070).
  - Otherwise `building.resourceWood` = 0 (4072). This consumes all wood in the workshop. Then `signpost(...,2)` (4073), tracker = 0, state 4 (4074-4076).

**State 6, FIRE_WEAPON (W:4079-4117).** Find an armoury.
- Timer: tracker++ and return while < 0xb (11) (4083-4086). Tracker = 0 (4088).
- `getArmoryWithSpaceLeft(0, producedItemTypeNext, owner, resourceToDeposit)` (4089-4094).
  - It returns 0 and owner == current player: `PlayArmoryIsFullWarning` (4095-4099).
  - Not accessible: return and retry after 11 calls (4100-4103).
- `setDestinationForUnit(armoury entry)`. Failure: return. Success: target = armoury, state 7 (4104-4115).

**State 7, LOOK_AROUND (W:4118-4213).** Unloading at the armoury.
- Timer: tracker++ and return while < 5 (4122-4126). Reached (4127-4130). Tracker = 0 (4131). One item is deposited per 5 calls.
- `resourceToDeposit` != 0 (4132):
  - `getArmoryWithSpaceLeft(targetID, type, owner, 1)` returns 0 (4133-4138): look for another armoury (4140-4147). Not accessible gives `resourceToDeposit` = 0. Accessible gives retarget and `setDestinationForUnit` (4153-4157).
  - Otherwise `addResourceToStockpile(armoury, targetUID, producedItemTypeNext, +1, cap 0x32 = 50, 1)` (4162-4168), `finalWeaponsProduced[owner]`++ (4170-4172), `resourceToDeposit`-- (4173-4174).
- While `resourceToDeposit` > 0: return (4179-4181).
- Then:
  - `destinationNeeded` = NEEDED (4182). AV(TRUE) (4183).
  - `ConsiderHavingABreakNowUnk(unit, 3)`: if TRUE, return (4184-4187). After the break the state is 3.
  - `poleturner_spearOrPike` is recomputed (4188-4190). Wood store: retarget and `setDestinationForUnit` set state 1 (4191-4204).
  - Then, without a return, `setWorkplaceBuildingEntryAsTarget(1)`: non-zero gives state 3 (4206-4210). Zero gives ULS_REMOVE (4212). See open point 4.
- Next states: 1 (as written, overwritten), 3, and 121 via the break.

**State 8, STAND_UP (W:4274-4320).** Waiting for wood (no accessible store), and also the break-place animation.
- `substate` 0..7 picks the table (4275-4303). `animationSpeed` 5, so one step every 6 ticks (U:5102).
- Animation end sets `DAT_UnitHasBecomeIdle` = 1. `shouldFindNewGoodThing` is `iVar11`, which is 1 (4305-4309).
- `SetStateToFreetimeWalking(unit, ., 8)` (4312). If it returns 0 and the animation ended, `substate` = (`SEC_RNG.currentNumber2` & 7), `animationCycleNumber` = 0, state 0 (4316-4319).
- Next state: 0.

**Other state blocks**
- 121: W:4214-4218.
- 108: W:4220-4223.
- 111: W:4224-4232.
- Default: W:4233-4266.

**Handled but not set here:** 108, 111 and 121.
**Set but no own `==` block:** 110. It is set at W:3967 (state 2, `setDestinationForUnit` failed) and at the end of the death animations (4227, 4261, 4271).

**Building: UpdateFletchersWorkshop, H:650-832**
- Raw items held: no capacity or consumption code in the building. Caps and consumption come from the worker:
  - +1 wood per trip, cap 0x30 = 48 (W:3980-3981).
  - Wood needed: 2 for RT_BOW, 3 otherwise (W:3875-3877, 3987).
  - `resourceWood` = 0 when work starts (W:4072).
- H:675-780 choose the animation by `producedItemTypeNext` (RT_BOW or other) and building `state` (0 or 1):

| Item | State | Tables |
|---|---|---|
| bow | 0 | `field43_0x430c` if GM_SOLITARY, otherwise `DAT_FletcherWorkshopAnimationCycle` (686-691) |
| bow | 1 | `field0_0x0` if GM_SOLITARY (716-727) |
| other (crossbow) | 0 | `field45_0x44e4` (solitary) or `field46_0x4674` (752-757) |
| other (crossbow) | 1 | `field47_0x48d4` (solitary only, 766-772) |

- Outside GM_SOLITARY, state 1 ends at once (`bVar6` stays true: 673, 775-777).
- On a table end (H:732-747): `animationIndex` = 0. State 0 becomes 1. State 1 sets `field13_0x28`++, `field14_0x2c` = 1 (the done flag the worker waits for) and state back to 0.
- So worker state 4's wait (4033-4038) is two table passes in GM_SOLITARY. Outside it, it is one pass plus 1 call. The table lengths are unknown.
- H:794-806: building `buildingIsVisuallyActive` = 1 if the worker state is 5 or 4 (display only).
- H:659-662, H:663-671 and H:817-830 are counters and display only. H:659-660 increments `countFletchersPoleturners`.

## 4. POLETURNER, W:8454-8923

**Setup**
- W:8459-8461: `movementSpeed` = 2 when `currentGameMode != GM_SOLITARY`. W:8462: `field171_0x300` = 1.
- AV(FALSE) runs in states 2, 3, 4, 5, 6 and 8 (8542, 8579, 8607, 8631, 8658, 8814). AV(TRUE) runs at 8885. It is not called in states 0, 1, 7 and 109.

**State 0 (W:8464-8482).** Does no work.
- `isDisappearingUnk` == 0 and `goToRallyPoint` == 0: return (8465-8468).
- Rally: clear, `destinationNeeded` = 2, state 4 (8469-8472).
- Fade countdown (8474-8481).
- This function never writes state 0 anywhere.

**State 1, IDLE (W:8483-8539 plus tail 8912-8921).** Idle animation, then pick a wood store.
- Writes `field42_0x58` = 1, `resourceToDeposit` = 0, `field134_0x2ac` = 1 (8484-8486). Table by `substate`: 0x66, 0x67, 0x68, else (8487-8500). `animationSpeed` 2.
- Animation end sets `DAT_UnitHasBecomeIdle` = 1 (8501-8507). `SetStateToFreetimeWalking(unit, ., 0)` (8509). Non-zero return, or animation not finished: return (8510-8515).
- On animation end:
  - `substate` cycles 0x66 -> 0x67 -> 0x68 -> 0x69 -> 0x66. Any other value goes to 0x66 (8516-8525).
  - `animationCycleNumber` = 0 (8526).
  - `poleturner_spearOrPike` = (`producedItemType` != RT_SPEAR) + 1, so 1 for spear and 2 otherwise (8527-8529).
  - Store = `getStorageBuildingForResourceTypeAndAmount(RT_WOOD, 1, owner)` (8530-8531). `producedItemTypeNext` = `producedItemType` (8532-8534).
  - Not accessible: return and stay in state 1 (8535-8538).
- Tail: target = store, `setDestinationForUnit(store entry)`. Failure: return. Success: state 2 (8912-8921).

**State 2 (W:8541-8576 plus tail 8895-8911).** At the stockpile, take 1 wood.
- Reached (8543-8546). `animationCycleNumber` = 0 (8547).
- `getBuildingResourceAmountByUid(targetID, targetUID, RT_WOOD)` > 0 (8548-8552):
  - `resourceToDeposit` = 1 (8553).
  - `setWorkplaceBuildingEntryAsTarget(1)`: non-zero gives state 3 and `setDestinationForUnit(targetX_2, targetY_2)` (8554-8560). Failure gives state 110 and tracker = 0 (8562-8566). Success gives `addResourceToStockpile(store, uid, RT_WOOD, -1, cap 0x30, 1)` (8567-8570).
  - Zero gives ULS_REMOVE (8573 to 8908).
- Otherwise (8575) the tail at 8895-8911 runs: find another store. If it is not accessible, `setWorkplaceBuildingEntryAsTarget`: non-zero gives state 4 and `destinationNeeded` = NEEDED (8899-8905), zero gives ULS_REMOVE (8908). If it is accessible, retarget as in state 1's tail (8912-8921).
- Next states: 2, 3, 4, 110.

**State 3 (W:8578-8605).** Delivering wood to the workshop.
- Reached (8580-8583). `addResourceToStockpile(workplace, uid, RT_WOOD, +1, cap 0x30, 1)` (8585-8587). `resourceToDeposit` = 0 (8589).
- If `poleturner_spearOrPike` <= `building.resourceWood` (8591-8592): `animationCycleNumber` = 0, state 109, `disappearFadeAlphaCountdown` = 0, `engineerManningSiegeStateRef_checkType` = 2, `cachedState` = 6, tracker = 0, `producedItemTypeNext` = `producedItemType` (8593-8600).
- Otherwise state 1 (8603), which plays an idle animation before the next wood trip.

**State 4, RELOAD_WEAPON (W:8606-8629).** Walking back to the workshop entry (after a rally, a break, or with no wood store).
- If `destinationNeeded` != SET:
  - `ConsiderTakingABreakUnk`. If TRUE, return (8608-8612).
  - `setDestinationForUnit(targetX_2, targetY_2)`. Success sets SET (8613-8620). Failure changes nothing and retries.
- Reached: `animationCycleNumber` = 0, state 1 (8622-8627).

**State 5, AIM_WEAPON (W:8630-8656).** Workshop animation runs, then production.
- `signpost(...,1)` returns 0: wait (8633-8638).
- Then `signpost(...,0)` (8639-8641). `animationCycleNumber` = 0. State 109, countdown = 0x20 (32), `checkType` = 0xfe (-2), `cachedState` = 7, tracker = 0 (8643-8648).
- `resourceToDeposit` = `ComputeGoodsProduced(unit, base 1, boost TRUE)` (8649-8650). `field42_0x58` = 1. `resetUnitMovementState` (8651-8653).

**State 6, FIRE_WEAPON (W:8657-8684).** Work timer.
- Timer: tracker++ and return while < 0x1e (30), holding the animation with `signpost(...,3)` (8660-8667).
- After 30 calls, wood > 0 (8668-8671): `building.resourceWood` = 0 (8672). `signpost(...,2)` (8673). Tracker = 0. State 5 (8675-8677).
- Otherwise `animationCycleNumber` = 0, state 1, tracker = 0, `resetUnitMovementState` (8680-8683).

**State 7, LOOK_AROUND (W:8685-8724).** Find an armoury.
- Timer: tracker++ and return while < 0xb (11) (8690-8694). Tracker = 0 (8695).
- `getArmoryWithSpaceLeft(0, producedItemTypeNext, owner, resourceToDeposit)` (8696-8701). Full-warning (8702-8706). Not accessible: return (8707-8710).
- `setDestinationForUnit(armoury entry)`. Failure: return. Success: target = armoury, state 8 (8711-8722).

**State 8, STAND_UP (W:8814-8894 plus tail 8895-8921).** Unloading, then fetching wood.
- Timer: tracker++ and return while < 5 (8817-8821). Reached (8822-8825). One item is deposited per 5 calls.
- `resourceToDeposit` != 0 (8826):
  - Tracker = 0 (8827). `getArmoryWithSpaceLeft(targetID, type, owner, 1)` (8828-8834).
  - If it returns 0, look for another armoury. Not accessible, or `setDestinationForUnit` failed: `resourceToDeposit` = 0 (8836-8861).
  - Otherwise `addResourceToStockpile(armoury, targetUID, producedItemTypeNext, +1, cap 0x32 = 50, 1)` (8864-8870), `finalWeaponsProduced[owner]`++ (8872-8874), `resourceToDeposit`-- (8875-8876).
- `resourceToDeposit` > 0: return (8881-8883).
- Done:
  - `destinationNeeded` = NEEDED (8884). AV(TRUE) (8885).
  - `ConsiderHavingABreakNowUnk(unit, 4)`: if TRUE, return (8886-8889). After the break the state is 4, the walk to the workshop entry.
  - `poleturner_spearOrPike` is recomputed (8890-8892). Then the tail: wood store gives state 2 (8912-8921), or the workshop entry gives state 4 and NEEDED (8898-8905).

**State 109, US_JESTER_ROAM_TO (W:8734-8758).** Transition used when going into and out of the workshop (reading).
- `disappearFadeAlphaCountdown` += `checkType`, clamped to 0..0x1f (8735-8742).
- Timer: tracker++ and return while < 0x11 (17) (8743-8747).
- Then tracker = 0, countdown = 0, state = `cachedState` (6 on entry, 7 on exit). If `checkType` > 0, `commitUnitLocation` (8748-8754). `signpost(...,2)` (8755-8756).

**Other state blocks**
- 121: W:8726-8729.
- 108: W:8730-8733.
- 111: W:8759-8767.
- 113: W:8768-8776.
- Default: W:8777-8806.
- The death states end with ULS_REMOVE instead of state 110 (8762, 8771, 8801, 8811).

**Handled but not set here:** 108, 111, 113 and 121.
**Set but no own `==` block:** 110. It is set at W:8563 only (state 2, `setDestinationForUnit` failed).

Derived cycle (counts with unknown animation lengths marked A): fade-in 17, work 30, A in state 5, fade-out 17, find armoury 11, walk, 5 per deposited item, then idle A and walk to the stockpile.

**Building: UpdatePoleturnersWorkshop, H:1180-1408**
- Raw items held: no capacity or consumption code in the building. From the worker:
  - +1 wood per trip, cap 0x30 = 48 (W:8585-8587).
  - Wood needed: 1 for RT_SPEAR, 2 otherwise (W:8527-8529, 8591).
  - `resourceWood` = 0 when work starts (W:8672).
- Animation sequence by `producedItemTypeNext`:

| Item | State | Tables |
|---|---|---|
| RT_SPEAR (1205) | 0 | `field78_0x54cc` (solitary) or `field79_0x555c` (1217-1222) |
| RT_SPEAR | 1 | `field80_0x55a4` (1240) |
| RT_PIKE (1269) | 0 | `field74_0x5364` (1272) |
| RT_PIKE | 1 and 2 | `field75_0x53bc` (solitary) or `field76_0x5484` (1290-1307) |
| RT_PIKE | 3 | `field77_0x54a8` (1320) |

- A table end (H:1248-1266, H:1333-1353) advances `state` one phase. After the last phase it sets `field13_0x28`++, `field14_0x2c` = 1 (the done flag) and `state` = 0. That is two table passes for spear and four for pike.
- Neither RT_SPEAR nor RT_PIKE: no animation branch, so the done flag is never set (reading).
- H:1368-1379: `buildingIsVisuallyActive` = 1 if the worker state is 6 or 5 (display only).
- H:1191-1192 (`countFletchersPoleturners`++) and the display code are not relevant to the worker.

## 5. Open points and unclear lines

1. **Animation lengths are not in the files.**
   - Worker tables: W:3401 (`field213_0x3ff4`), W:3455 and W:3458 (`field214_0x4020`, `field215_0x404c`), the idle tables in woodcutter state 10 (3799-3821), fletcher state 8 (4275-4303) and poleturner state 1 (8487-8500).
   - Building tables: `field54_0x4bac`, `field43_0x430c`, `DAT_FletcherWorkshopAnimationCycle`, `field0_0x0`, `field45` to `field47`, `field74` to `field80`.
   - So the durations of woodcutter states 2, 3, 5 and 10, fletcher states 4 and 8, and poleturner states 1 and 5 cannot be given in ticks.
   - Where `animationIncrement` is added to the building's `animationIndex` is not in these files. `animationIncrement` is only written in `updateBuildingSignpostCounter` (H:152, 155).
2. **Enum numbers are missing.**
   - E has only UnitState values. I found no numeric values for DNE_*, GM_* or RT_*.
   - Searched with `DNE_[A-Z_]+[ ="':]{1,4}-?[0-9]+`, `GM_SOLITARY...` and `FLETCHER_SPECIFIC_COUNTDOWN` over `data\research` and the `Stronghold_Crusader` tree. I found code uses and notes only, no definitions.
   - The value of DNE_FLETCHER_SPECIFIC_COUNTDOWN is unknown, so the retry delay in fletcher state 3 is unknown.
3. **Which game mode branch applies is not decided by these files.** The `GM_SOLITARY` split matters because it controls `movementSpeed` = 2 (fletcher and poleturner), the +50 boost in `ComputeGoodsProduced`, and the building animation tables. A sibling note, `funktionswissen\checkliste.md:205`, calls GM_SOLITARY a single-player mission. That is unverified.
4. **Fletcher state 7 ending, W:4195-4212.** As decompiled, the wood-store branch sets state 1 (4203). There is no `return`, and the next block sets state 3 whenever `setWorkplaceBuildingEntryAsTarget` returns non-zero (4206-4210). The same code is in U:5006-5023. As written, the fletcher always walks back to the workshop first. Whether the binary differs is not verified.
5. **Poleturner state 0.** No line of the function writes state 0. State 0 only handles the rally point and the fade. The initial state is set by the code that creates the unit, which is not in these files.
6. **Callees not read.**
   - Searched `data\research` for the definition headers of `addResourceToStockpile`, `getStorageBuildingForResourceTypeAndAmount`, `getArmoryWithSpaceLeft`, `canBuildingStoreTheAmount`, `getBuildingThatCanStoreThisResource`, `getBuildingResourceAmountByUid`, `buildingIsAccessible` and `checkIfCitizenUnitIsAliveBasedOnState`. 0 hits.
   - Not read either: `findTree`, `damageTreeAndTriggerDeathIfDepleted` (what a non-zero return means), `commitUnitLocation`, `resetUnitMovementState`, `pickARandomPositiveFearFactorBuilding`.
   - So the default-block semantics (second return value 106 or 110) are only as written in W:3728-3795, W:4233-4266 and W:8777-8806.
7. **Per-tick dispatch and "reached".** How often the dispatcher calls these functions is not in the files. `hasUnitReachedDestination` returns TRUE whenever `climbDataID` == 0 (H:4153-4156).
8. **`unknownStockpileOrSignpostRelated` (B +36).** If it is 0, `updateBuildingSignpostCounter(b,1)` can never return non-zero (H:157-161, 162-166). Where it is set is not in the files.
9. **Woodcutter state 3 exit.** The `setDestinationForUnit` result is ignored. State 4 is set even if it failed (W:3489-3493).
10. **Existing summary file has a wrong attribution.** `...\worker_states\timers.txt` line 18 lists `PoleTurner 113:ticks<5`. That counter belongs to state 8 (the block after `if (UVar4 != US_STAND_UPUnk)` closes at W:8813; the test is at W:8819). The woodcutter line in `timers.txt` lacks state 7 (<21), state 8 (<5) and the 110 timers. This file is a hint, not evidence.
11. **Unknown fields.** `field42_0x58`, `field134_0x2ac` and `field165_0x1c2` are written in these functions. Their purpose is not visible.

Nothing was run or measured in the game. I did not do the repo's "register task" step from its CLAUDE.md, because this agent is read-only.