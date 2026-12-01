# Quarry and iron mine workers: state machines as read from the decompiled code

Static reading only; nothing was run. Line numbers are in the stripped files you named, except where a source says DW or DH (the unstripped copies).

**Paths.** Everything is under `C:\Users\danie\Desktop\Games\Stronghold_Crusader\Stronghold Crusader Modding\Tools\Selfaware-AI\data\research\`.
- W = `worker_states\workers_logic.c`, H = `worker_states\helpers_logic.c`
- DW = `worker_states\decompiled_workers.c`, DH = `worker_states\decompiled_helpers.c` (unstripped; read only to see what the stripping removed)
- M1 = `worker_states\move_logic.c`, M2 = `worker_states\move2_logic.c`
- SB = `struktur_Building.txt` (Building layout, 812 bytes), SK = `strukturen_kern.txt` (Unit layout, 0x490 bytes), EN = `enums_einheit_gebaeude.txt`

"Call" means one invocation of the update function for that unit or building. How many calls happen per game tick is not in these files.

## 0. Defects in the stripped files

1. **H:3752 is a bare `;`.** The distance line is missing. The real code is DH:4225-4228: `setAxisBasedDistanceResult(unit.x, unit.y, pile.x, pile.y)`, then `iVar1 = 400 - distanceHigh`.
2. **W:2867-2869 is misleading.** It reads like `+= 0xc` on a player counter. DW:3391-3394 shows it is `units[..].gfxNumber += 0xc`, so graphics only.
3. **Frame-table lookups lost their left side** (W:2685, 4964, 5292, 5309, 5345, 5413, 10515-10519). They read an animation frame table indexed by `animationCycleNumber`, and a value below 1 means "animation finished" (DW:3177, 5951, 6491, 12506-12515). Everything else removed was graphics or sound (names visible in DH/DW, e.g. `FX_PULLER_*`, `FX_PRYER_LEVER`, `FX_MASON_*`, `FX_IRON_*`).
4. **Enum corrections.** `US_FIRE_WEAPONUnk` is 6 and `US_AIM_WEAPONUnk` is 5.
   - States 2, 3, 102 (0x66) and 108 (0x6c) have no name in the enum file.
   - 121 is `US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk` = 112|8|1 (W:5282).
   - The `DNE_*` numeric values are in no file (0 hits for `DNE_x = n` in the whole Selfaware-AI folder). The code also writes the raw number 2.
5. **Raw offsets resolved.**
   - Unit (SK, `manningEngineerRef` = 0x314): -0x54 is state (0x2C0), -0x56 is stateBasedSpeed, -0x4C is updateTickTracker, -0x64 is animationCycleNumber, +0x60 is destinationNeeded (0x374), +0x82 is workerIndex. `pathPlanStart` (0xFE) + 400 is moveInstructionSpeedDelayTracker (0x28E).
   - Building (SB, `resourceArray_resourceTypePlus1` = +288): -8 is state (+280), -6 is +282, -4 is +284, -2 is +286, -0x48 is own uid (+216), +0x18 is resourceIron (+312). `field_0x1bc` is +444, the third slot of `workers[]` (SB:155, array starts at +440).
   - The comment at DW:3320 calls the Unit +0x60 check "someBreaktakingCountdown == 0". By the struct it is `destinationNeeded == 0`.
6. W and H both contain the same functions. H:4236-4351 and H:4352-4761 are copies of QuarryMason and QuarryWorker (same line counts, 116 and 410). `UpdateOxTether` is in both (W:1602-1690, H:2547-2635).

## 1. Chains in short

**Stone.**
- UpdateQuarry adds +1 stone to its pile building per finished mason animation, when all 3 mason slots are filled (H:3706-3716).
- The tether worker (QuarryWorker) shuttles 1 stone at a time from the best pile to the tether and adds 1 to `tether.resourceStone` (W:5197-5222, 5358-5409).
- At `tether.resourceStone >= 8` it zeroes the counter and loads the ox with `ComputeGoodsProduced(ox, 8, TRUE)` (W:5068, 5103-5106).
- The ox walks to a stockpile and unloads 1 stone per call (W:2752-2761).

**Iron.**
- UpdateIronMine adds +1 iron to the mine's own stock (cap argument 8) when its pour animation ends (H:3067-3070).
- The iron fetcher (UnitType `UT_TRANSPORTMINER`, by inference) takes 1 from the mine and carries `ComputeGoodsProduced(unit, 1, TRUE)` to a store (W:10442-10446).

**Workers per building (W:1-112).**
- A building whose `buildingTypeBasedEmployeeCount == 1` gets one worker of `DAT_WorkerTypeForBuildingType[type]` at index 0 (W:15-23).
- `BT_QUARRY` gets 3x `UT_QUARRYMASON` at indices 0, 1, 2 (W:27-48).
- `BT_IRONMINE` gets `UT_MINER` at index 0 and `UT_TRANSPORTMINER` at index 1 (W:50-63).
- Enum values: UT 7 = QUARRYMASON, 8 = QUARRYWORKER, 9 = QUARRYOX, 31 = MINER, 32 = TRANSPORTMINER. BT 4 = OXTETHER, 5 = IRONMINE, 10 = STOCKPILE, 20 = QUARRY, 21 = QUARRYSTOCKPILE (EN:8-10, 32-33, 84-85, 90, 100-101).
- **Inference, not data-proven:** QuarryWorker works at the OxTether.
  - It reads `workplace.oxTetherRelatedUnitID` (W:5037).
  - In these four files only UpdateOxTether writes that field (H:2611, 2615, 2627).
  - `workplace.resourceStone` is the cart load, and the tether draws sprite + `resourceStone*4` (H:2552-2554).
  - `DAT_WorkerTypeForBuildingType` is not in the files.
  - `UT_QUARRYWORKER` has 0 hits in W, H, M1, M2.
- Unit-type to update-function mapping is by function name only.

**Peasant becomes worker.**
- `assignPeasantToBuilding` (W:2104-2119) sets the workplace, `targetX_2/Y_2` = building entry, `unitTypeToChangeInto`, state 109 and `isDisappearingUnk = 1`.
- UpdatePeasant in state 109 sets `state = cachedState` and `ULS_TRANSITIONING` with fade countdown 0x20 (W:2311-2331).
- The worker then sits in state 0. Who sets `goToRallyPoint` is not visible.

## 2. Shared helpers (H)

- **ComputeGoodsProduced(unit, base, boost)** (H:4124-4148; comments in DH:4685-4717):
  - P = `owner.fearFactorProductivityUnk`.
  - If P < 101 it becomes 100 (H:4132-4134).
  - If the game mode is not `GM_SOLITARY` and boost is set, P += 50 (H:4135-4137).
  - extra = `((P-100)*base*100)/100 + unit.productivityMod100`. It returns `extra/100 + base` and keeps `extra%100` in `productivityMod100` (H:4138-4147).
  - Values computed from that formula: base 8 gives 8 in solitary at P<=100 and 12 in non-solitary at P<=100. Base 1 in non-solitary at P=100 alternates 1, 2 (comment H:4143-4144).
  - P comes from H:3808-3842. The unnamed input value maps as: <=-5 gives 150, -4 gives 140, -3 gives 130, -2 gives 120, -1 gives 110, 0 gives 100, 1 gives 90, 2 gives 80, 3 gives 70, 4 gives 60, >=5 gives 50.
- **IncrementAndOptionalUpdateAVValueRelated(unit, updateAV)** (H:4041-4081):
  - It adds 1 per call to work-timer slot `working` (workTimer, workRelatedA, B, C at 0x2E8 + 4*working).
  - With TRUE, `av` becomes the average of the positive slots, `working` advances mod 4, and the new slot is zeroed.
  - Used only by QuarryWorker and IronFetcher.
- **ConsiderTakingABreakUnk** (H:4181-4186) calls **ConsiderHavingABreakNowUnk** (H:4082-4104):
  - It acts only if `destinationNeeded == DNE_DESTINATION_NEEDED` (H:4085).
  - If P < 100 and av > 100 (H:4090), then target = `(100-P)*av/100`.
  - If `banked < target`, it sets `cachedState` = current state, `idle = banked`, `field170_0x2fe = 0`, state = 121, and returns TRUE (H:4094-4099). Otherwise `banked -= target` and it returns FALSE.
- **SetRestingForUnit** (state 121, H:4187-4235):
  - `idle++` per call. The first call walks to `pickARandomPositiveFearFactorBuilding`'s entry. If there is none, state = `cachedState` (H:4195-4208).
  - On arrival, if `target < idle`: `banked = idle - target`, state = `cachedState`, `field170_0x2fe = 0`, `destinationNeeded = 2`, return 1 (H:4210-4222).
  - Otherwise, if `field171_0x300 > 0` and `field170_0x2fe == 0`: `animationCycleNumber = 0`, state = `field171_0x300`, `field170_0x2fe = 1` (H:4224-4229). Else `destinationNeeded = DNE_DESTINATION_NEEDED` (H:4231-4232).
- **SetStateToFreetimeWalking(unit, ended, n)** (H:4105-4123): only if `field170_0x2fe == 1`: `idle++`, and if `ended`: `substate++`, wrapped to 0 at `>= n`, `animationCycleNumber = 0`, state = 121, return 1. Otherwise return 0.
- **hasUnitReachedDestination** (H:4149-4160): TRUE iff `tunnelerFinishedDigging == 0` and (`climbDataID == 0` or `destinationX_2Unk/Y_2Unk == x/y`).
- **setWorkplaceBuildingEntryAsTarget(unit, 1)** (H:4161-4180): if the workplace uid matches and the building is accessible, it sets `targetX_2/Y_2` = workplace entry and returns 1. Otherwise it returns 0.

## 3. UpdateQuarryMason (W:4914-5029)

Role: walks to the quarry, registers in `workers[]`, stands still. It produces nothing itself. Exactly three masons are assigned (W:27-48).

Header: non-solitary sets `movementSpeed = 1` (W:4919-4921).

- **0 US_DETERMINE_NEXT_STATEUnk** (W:4923-4943).
  - If `isDisappearingUnk == 0` and `goToRallyPoint != 0`: clear it, state = 2, `setDestinationForUnit(targetX_2, targetY_2, 0)` (W:4925-4931). With `goToRallyPoint == 0` it stays in 0.
  - If `isDisappearingUnk != 0`: `disappearFadeAlphaCountdown` goes down by 1 per call. Below 0 (signed), it clears the countdown and `isDisappearingUnk` (W:4934-4941).
- **2 (unnamed)** (W:4944-4951): when `hasUnitReachedDestination`, state = 1 and `commitUnitLocation`.
- **1 US_IDLEUnk** (W:4953-4958): every call `animationCycleNumber = 0` and `buildings[workplace].workers[workerIndex] = unitID`. No exit.
- **108 (0x6c)** (W:4959-4962): `stateBasedSpeed = 0`. Not set by this function.
- **106 US_MELEE_ATTACK** (W:4963-4978): ends when the frame table returns < 1 (DW:5951) or `DAT_UnitHasBecomeIdle != 0`. Then `animationCycleNumber = 0` and `resumeMovementIfNoAttackTarget`.
- **111 US_DEATH_01** (W:4979-4987, 5022-5026): frame < 1 sets state 110 and `DAT_UnitHasBecomeIdle = 1`. Otherwise it waits for `DAT_UnitHasBecomeIdle != 0`, then state 110.
- **Any other state** (W:4988-5021), via `checkIfCitizenUnitIsAliveBasedOnState` (body not in the files):
  - Low value 0 and second value != 0x6e: state = 0 plus `makeUnitStopWalkingByClearingPathProgressState` (W:4990-4994).
  - Second value == 110: fade counter +1 (cap 0x20), `updateTickTracker` +1, and above 0x20 (32) `logicalState = ULS_REMOVE` (plus `setLastEncounteredTroopUnit` if `killedFlagUnk == 0`). Also `workplace.idleTimerUnk = 4000` (W:4996-5012).
  - Non-zero: death animation, then state 110 (W:5014-5026).
- **State 110 is set but has no own test** (W:4982, 5016, 5024); the "any other" branch handles it.
- **Not present:** no break calls, no resource moves, and the only walk target is `targetX_2/Y_2` at W:4928.

## 4. UpdateQuarryWorker (W:5030-5439)

**Header.**
- Reads the workplace (W:5034), the owner (W:5036) and the ox id `workplace.oxTetherRelatedUnitID` (W:5037).
- Sets `movementSpeed = 1` (W:5038) and `field171_0x300 = 7` (W:5039, the rest-animation state used at W:5181 and in H:4224-4228).

**Loop.** 1 -> 101 (to pile) -> 2 (take 1 stone) -> 101 (back, `tether.resourceStone += 1`) -> 1. At `tether.resourceStone >= 8`: 1 -> 3 (walk to a stockpile with the ox loaded) -> 4 (walk back) -> 1. States 6 and 102 form a manual unloading loop with no visible entry (see open points).

- **0 US_DETERMINE_NEXT_STATEUnk** (W:5042-5060). With `isDisappearingUnk == 0` and `goToRallyPoint == 0` it stays. With `goToRallyPoint != 0` it clears it, sets state 4 and `destinationNeeded = 2` (W:5047-5050). Fade branch as in the Mason (W:5052-5058).
- **1 US_IDLEUnk** (W:5061-5111).
  - `field134_0x2ac = 1`. `animationCycleNumber` goes up by 1 per call, and below 0x14 (20) it returns (W:5062-5067).
  - If `workplace.resourceStone < 8` (W:5068):
    - `findQuarryPileThatIsCloseAndHasMostStone(owner, unit.x, unit.y, unitID)` (W:5069-5071).
    - If `buildingIsAccessible(pile, 1)`: target = pile and its uid, `setDestinationForUnit(pile entry)` (result ignored), state = 101, `resourceToDeposit = 0` (W:5072-5082).
    - Then `animationCycleNumber = 0`. With no accessible pile it stays in 1 and retries in 20 calls.
  - Else (stone counter >= 8) (W:5087-5110):
    - `getBuildingThatCanStoreThisResource(RT_STONE, 1, owner)`; if accessible, target = it and `setDestinationForUnit(its entry)`.
    - If that returns non-FALSE: `tracePathFromLadderExitSetDestination`, state = 3, `workplace.resourceStone = 0` (W:5100-5104), and `ox.resourceToDeposit = ComputeGoodsProduced(ox, 8, TRUE)` (W:5105-5106).
    - `animationCycleNumber = 0` (W:5109).
  - No guard for ox id 0: the code would write unit slot 0.
- **2 (unnamed)**, at the pile (W:5358-5409).
  - If `buildings[target].uid == targetUID`: `animationCycleNumber` +1 per call, below 0x14 (20) it returns (W:5359-5365).
  - Pile stone via `getBuildingResourceAmountByUid` (W:5366-5369). If > 0: `animationCycleNumber = 0`. If the workplace is accessible: `addResourceToStockpile(pile, uid, RT_STONE, -1, 0x30, 1)` (W:5374-5377). That is, it takes 1 stone from the pile.
  - Then target = workplace and `setDestinationForUnit(workplace entry)`. If non-FALSE: state = 101, `resourceToDeposit = 1`, and `field317_0x410` is decremented while > 0 (W:5379-5393).
  - If it now carries (`resourceToDeposit != 0`) it returns. Otherwise `animationCycleNumber = 0`, `field317_0x410 = 8`, state = 1 (W:5397-5404).
  - If the pile uid no longer matches: `stateBasedSpeed = 0`, `animationCycleNumber = 0`, `resourceToDeposit = 0`, state = 4, `destinationNeeded = DNE_DESTINATION_NEEDED` (W:5406-5409, 5435-5437).
  - As coded, the stone is removed before `setDestinationForUnit` is checked and is not restored on failure (W:5374-5394).
- **3 (unnamed)**, walk to the stockpile (W:5114-5132). `IncrementAndOptional...(unit, FALSE)` each call (W:5115). `movementSpeed = 3`, or 1 in non-solitary (W:5116-5120). When reached: `IncrementAndOptional...(unit, TRUE)`, `stateBasedSpeed = 0`, `animationCycleNumber = 0`, `resourceToDeposit = 0`, state = 4, `destinationNeeded = DNE_DESTINATION_NEEDED` (W:5121-5130).
- **6 US_FIRE_WEAPONUnk**, hand-unload from the ox (W:5133-5161).
  - `animationCycleNumber` +1 per call, below 5 it returns (W:5134-5139).
  - If `ox.resourceToDeposit < 0` it returns and stays (W:5140-5143).
  - Otherwise `ox.resourceToDeposit -= 1`, own `resourceToDeposit = 1` (W:5144-5145). Stockpile lookup; if accessible, target = it, `setDestinationForUnit(entry)`, state = 102 (W:5146-5157). Then `animationCycleNumber = 0`.
  - With no accessible stockpile the state does not change, but the stone is already taken from the ox.
- **4 US_RELOAD_WEAPONUnk**, walk back to `targetX_2/Y_2` (W:5162-5196).
  - Speed is `(7 < currentIndexInPathPlan)*2 + 1`, or 1 in non-solitary (W:5163-5168). `IncrementAndOptional...(FALSE)` (W:5170).
  - If `destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET` (W:5171):
    - Break check: `ConsiderTakingABreakUnk`; TRUE means state 121 is set and it returns (W:5172-5175).
    - `setDestinationForUnit(targetX_2, targetY_2, 0)`. FALSE sets state = `field171_0x300` (7) (W:5180-5183). TRUE sets `destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET` (W:5185-5186).
  - On `hasUnitReachedDestination`: `animationCycleNumber = 0`, state = 1 (W:5189-5195).
- **7 US_LOOK_AROUNDUnk**, idle animation (W:5411-5438).
  - `field42_0x58 = 1`, `field134_0x2ac = 1`. The frame table (DW:6491-6492) returning < 1 sets `DAT_UnitHasBecomeIdle = 1` and `animationCycleNumber = 0` (W:5411-5420).
  - `SetStateToFreetimeWalking(unit, ended, 7)` (W:5425). If it returns non-zero or the animation has not ended, it returns (W:5426-5428).
  - Otherwise `substate++` with wrap above 6 (W:5429-5433), `animationCycleNumber = 0`, state = 4, `destinationNeeded = DNE_DESTINATION_NEEDED` (W:5434-5437).
- **101 US_MOVE_TO_DESTINATION** (W:5197-5222).
  - `IncrementAndOptional...(FALSE)`. If carrying, speed is 3 (1 in non-solitary) (W:5198-5207).
  - When reached: `stateBasedSpeed = 0`, `animationCycleNumber = 0`.
  - If `resourceToDeposit == 0` it goes to state 2 (W:5214-5216). Otherwise `workplace.resourceStone += 1` and state = 1 (W:5218-5220).
- **102 (0x66)**, walk to a stockpile carrying 1 stone (W:5223-5281).
  - Speed 3 (1 in non-solitary) while carrying (W:5224-5232).
  - When reached: if `resourceToDeposit == 0`, state = 6 (W:5240-5243).
  - Else `canBuildingStoreTheAmount(target, RT_STONE, 0x30)` (W:5244-5247).
    - FALSE: look up another store. If accessible and `setDestinationForUnit` succeeds it stays in 102 (W:5249-5266). Otherwise `resourceToDeposit = 0` (stone dropped) and state = 3 (W:5267-5270).
    - TRUE: `addResourceToStockpile(target, uid, RT_STONE, 1, 0x30, 1)`, `resourceToDeposit = 0`, state = 3 (W:5272-5279).
  - It does not increment `finalStoneProduced`; only the ox does (W:2757).
- **121** (W:5282-5286): `SetRestingForUnit(unit)`.
- **108** (W:5287-5290): `stateBasedSpeed = 0`.
- **106** (W:5291-5307), **111** (W:5308-5321): as in the Mason.
- **Other states** (W:5322-5356): as in the Mason, including `idleTimerUnk = 4000` (W:5341-5342).
- **State 110** is set at W:5311, 5319, 5351, 5354 with no own test; the "other" branch handles it.
- **Breaks** exist only in state 4 (W:5172), 121 and 7.
- **Timers:** 20 calls in state 1, 20 calls in state 2, 5 calls in state 6. The tether counter threshold is 8. `field317_0x410` is reset to 8 (W:5402) and decremented per successful pickup (W:5390-5393). It is written only here and read only in the pile search (H:3753).

## 5. UpdateOx (W:2627-2879)

**Loop.** 4 (at tether, waits for load >= 8) -> 0 -> 1 (walk to stockpile) -> 2 (unload 1 per call) -> 3 (walk back) -> 4.

**Header.**
- If `workplaceBuildingID_1 == 0` or the workplace uid does not match, state = 110 (W:2636-2640). The same call then falls into the "other" branch.
- Non-solitary sets `movementSpeed = 1` (W:2641-2644).
- `playerData[owner].nonInteractiveCitizenCountUnk++` every call (W:2645-2646).

- **0 US_DETERMINE_NEXT_STATEUnk** (W:2650-2677).
  - If `resourceToDeposit < 8`: `destinationNeeded = DNE_DESTINATION_NEEDED`, state = 3 (W:2651-2655).
  - Else `getBuildingThatCanStoreThisResource(RT_STONE, 1, owner)`; if accessible, target = it and `setDestinationForUnit(entry)`.
    - FALSE: `destinationNeeded = DNE_DESTINATION_NEEDED`, state = 3 (W:2668-2672).
    - TRUE: state = 1 and `moveInstructionSpeedDelayTracker = 0x50` (80) (W:2673-2674).
  - If not accessible it stays in 0 and retries each call.
- **4 US_RELOAD_WEAPONUnk**, standing at the tether (W:2679-2708).
  - An animation plays, with the end read from a frame table (DW:3177-3178) and `DAT_UnitHasBecomeIdle`.
  - While it plays: if `resourceToDeposit >= 8` and `field296_0x3f2 == 0`, it sets `animationCycleNumber = 0`, state = 0, `DAT_UnitHasBecomeIdle = 0`, `field296_0x3f2 = 1` and returns (W:2689-2701). If `resourceToDeposit < 8` or `field296_0x3f2 != 0` it just returns (W:2691-2696).
  - At the end of the animation: `animationCycleNumber = 0`, `DAT_UnitHasBecomeIdle = 0`, state = 0 (W:2704-2706).
- **1 US_IDLEUnk**, which is actually walking to the stockpile (W:2709-2730).
  - Speed 3 (1 in non-solitary), `stateBasedSpeed = 0` (W:2710-2714).
  - While `moveInstructionSpeedDelayTracker != 0` it decrements the tracker, sets `stateBasedSpeed = -1`, adds 5 to `movementSpeed`, and returns (W:2715-2721). `processUnitMove` also decrements this tracker (M2:196-200).
  - When reached: `updateTickTracker = 0`, state = 2 (W:2723-2728).
- **2 (unnamed)**, unloading (W:2732-2786).
  - `field296_0x3f2 = 0` (W:2733).
  - If `resourceToDeposit < 1`: `setWorkplaceBuildingEntryAsTarget`. A 0 result sets `ULS_REMOVE` (W:2738-2741). Otherwise state = 3, `destinationNeeded = DNE_DESTINATION_NEEDED`, `moveInstructionSpeedDelayTracker = 2` (W:2742-2745).
  - Else if `canBuildingStoreTheAmount(target, RT_STONE, 0x30)`: `addResourceToStockpile(target, uid, RT_STONE, 1, 0x30, 1)`, `finalStoneProduced[owner]++`, `resourceToDeposit -= 1`, then return (W:2747-2763). That is 1 stone per call.
  - Else it looks up another store. If none is accessible or `setDestinationForUnit` fails, `resourceToDeposit = 0` (the remaining load is discarded) (W:2765-2781). Otherwise it retargets and stays in state 2 (W:2782-2785). State 2 has no arrival check.
- **3 (unnamed)**, walk back to `targetX_2/Y_2` (W:2787-2829).
  - Speed 3 (1 in non-solitary), `stateBasedSpeed = 0` (W:2788-2792).
  - If `destinationNeeded == DNE_DESTINATION_NEEDED`: `setDestinationForUnit(targetX_2, targetY_2)`. FALSE sets `DNE_OX_SPECIFIC_COUNTDOWN`, TRUE sets `DNE_DESTINATION_HAS_BEEN_SET` (W:2793-2807). If > 1 it subtracts `DNE_DESTINATION_NEEDED` per call (W:2809-2811).
  - Raw block (W:2812-2828), only when `destinationNeeded == 0` (HAS_BEEN_SET by inference): if the tracker (0x28E) is non-zero it decrements it, sets `stateBasedSpeed = -1` and returns. When reached it sets `updateTickTracker = 0`, `animationCycleNumber = 0`, state = 4.
- **108** (W:2831-2834): `stateBasedSpeed = 0`.
- **Other states** (W:2835-2874): same alive-check pattern as the Mason. The fade counter (cap 0x20) and `updateTickTracker > 0x20` lead to `ULS_REMOVE` (W:2838-2849). For the alive result, an animation end sets state 110. The `+= 0xc` at W:2867-2869 is graphics (see section 0).
- **Breaks:** none.
- **State 110** is set at W:2639 and W:2871 with no own test.

## 6. UpdateMiner (W:2880-2981)

Role: stands in the mine and registers; the mining animation and iron production are in UpdateIronMine. Index 0 in `workers[]`.

- **0** (W:2890-2910): as in the Mason, with `setDestinationForUnit(targetX_2, targetY_2, 0)` at W:2895.
- **1 US_IDLEUnk** (W:2912-2917): `animationCycleNumber = 0` and `buildings[workplace].workers[workerIndex] = unitID`. This is what UpdateIronMine tests as `workers[0] != 0`.
- **2** (W:2918-2926): when reached, `commitUnitLocation`, then state = 1.
- **108** (W:2927-2930): `stateBasedSpeed = 0`.
- **110 US_DISAPPEAR** (W:2931-2949): fade counter +1 (cap 0x20), `updateTickTracker` +1. Above 0x20 it sets `ULS_REMOVE` and, if `killedFlagUnk == 0`, calls `setLastEncounteredTroopUnit`.
- **111 US_DEATH_01** (W:2950-2956, 2972-2978): frame table end sets `DAT_UnitHasBecomeIdle = 1` and goes to state 110 (`LAB_00540411`, W:2974-2977).
- **Other states** (W:2957-2971): if the alive check returns 0, state = its second value plus `makeUnitStopWalking...`. Otherwise a death animation leads to state 110.
- **Not present:** no 106 handler, no breaks, no resource moves.

## 7. UpdateMinerIronFetcher (W:10336-10599)

**Header.** `field171_0x300 = 5` every call (rest state = US_AIM_WEAPONUnk, W:10344). Non-solitary sets `movementSpeed = 1` (W:10345-10347).

**Loop.** 1 -> 3 (if the mine has iron) -> 4 -> 2 -> 1. State 5 is the idle animation when the mine has no iron.

- **0** (W:10349-10367): with `goToRallyPoint != 0` it clears it, sets `destinationNeeded = 2` and state = 2. Fade branch as in the Mason.
- **1 US_IDLEUnk** (W:10369-10395).
  - `animationCycleNumber` +1 per call. At 20 or more (`0x13 <`, W:10372):
    - Not adjacent to the workplace (`isWorkplaceBuildingOnAdjacentTile == 0`): `setWorkplaceBuildingEntryAsTarget(unit, 1)`. A 0 result sets `ULS_REMOVE` (W:10380). Otherwise `destinationNeeded = DNE_DESTINATION_NEEDED` and state = 2 (W:10383-10384).
    - Adjacent: state = `(workplace.resourceIron == 0)*2 + 3`, that is 5 if the mine has no iron and 3 otherwise (W:10388-10389).
  - Every call: `buildings[workplace].workers[workerIndex (+0x82)] = unitID` (W:10392-10393), so it registers in `workers[1]`.
- **2 (unnamed)**, walking to the workplace (W:10396-10422).
  - `IncrementAndOptional...(FALSE)` (W:10397).
  - If `destinationNeeded != HAS_BEEN_SET` (W:10398): `ConsiderTakingABreakUnk` (TRUE returns, W:10399-10402), then `setDestinationForUnit(targetX_2, targetY_2)`. FALSE sets state 110 and `updateTickTracker = 0` (W:10407-10410). TRUE sets HAS_BEEN_SET (W:10413).
  - When reached it sets `animationCycleNumber = 0` and state = 1 via raw offsets (W:10417-10419).
- **3 (unnamed)**, fetch (W:10423-10451).
  - `updateTickTracker` +1 per call. Above 10 (11th call), it resets the tracker to 0 (W:10424-10427).
  - It looks up `getBuildingThatCanStoreThisResource(RT_IRON, 1, owner)`; if accessible, `setDestinationForUnit(entry)` (W:10428-10435). If that returns non-FALSE:
    - target = it
    - state = 4
    - `workplace.resourceIron -= 1`
    - `resourceToDeposit = ComputeGoodsProduced(unit, 1, TRUE)` (W:10438-10446)
  - Otherwise it stays in 3 and retries every 11 calls. `resourceIron` is not re-checked at this point.
- **4 US_RELOAD_WEAPONUnk**, deliver (W:10452-10511).
  - `IncrementAndOptional...(FALSE)`, `updateTickTracker` +1. Acts only if the tracker is above 4 (5th call) and `hasUnitReachedDestination` (W:10453-10458).
  - Then the tracker is reset to 0 and `canBuildingStoreTheAmount(target, RT_IRON, 0x30)` is checked (W:10459-10463).
    - TRUE: `addResourceToStockpile(target, uid, RT_IRON, 1, 0x30, 1)`, `finalIronProduced[owner]++`, `resourceToDeposit -= 1` (W:10484-10494). That is 1 iron per 5 calls.
    - FALSE: another store. If none is accessible, `resourceToDeposit = 0` (W:10465-10473). Otherwise it retargets and walks (W:10474-10481).
  - If `resourceToDeposit < 1`: `IncrementAndOptional...(TRUE)` and `setWorkplaceBuildingEntryAsTarget`. A 0 result sets `ULS_REMOVE`. Otherwise state = 2 and `destinationNeeded = DNE_DESTINATION_NEEDED` (W:10497-10508).
- **5 US_AIM_WEAPONUnk**, no-iron wait and rest animation (W:10512-10534).
  - The frame table is chosen by unit-slot parity (DW:12506-12514). The end sets `DAT_UnitHasBecomeIdle = 1`.
  - `SetStateToFreetimeWalking(unit, ended, 0)` (W:10528). If it returns 0 and the animation ended: `animationCycleNumber = 0`, state = 1.
- **121** (W:10536-10539): `SetRestingForUnit`.
- **108** (W:10540-10543): `stateBasedSpeed = 0`.
- **110** (W:10544-10559): as in the Miner.
- **111 and other states** (W:10560-10596): death animation leads to state 110. If the alive check returns 0 the unit goes to state 1.
- **Breaks:** `ConsiderTakingABreakUnk` in state 2 (W:10399) only. State 4 has none.

## 8. UpdateQuarry (H:3126-3734)

**Entry.**
- `buildingID = quarryStockpileID` (H:3132). In W, H, M1, M2 it is read only here and never written.
- `countStoneQuarries[owner]++` every call (H:3133-3135).
- A random byte of `SEC_RNG.currentNumber2` is read (H:3130-3131).
- Throttle: `field28_0x58` counts. In `GM_SOLITARY` the rest of the function runs on every 2nd call; in other modes on every call (H:3141-3149).

**Workers.**
- `bVar11 = (workers[0] != 0) + (workers[1] != 0) + (slot +444 != 0)` (H:3150-3157), so 3 masons are needed.
- With `workers[1] == 0` or `bVar11 < 3`, `state` is held at 0. The same gating applies to the +284 machine via `workers[0]` (H:3388-3397) and to the +286 machine via slot +444 (H:3617-3630). Nothing progresses without all three.

**Four coupled sub-machines** (building fields; counters and frames are `campgroundVclock`, `field25_0x4c`, `field26_0x50`, `field27_0x54`):
- Sound names in DH suggest S1 = "puller" (`FX_PULLER_*`, DH:3617-3693, gate `workers[1]`), S3 = "pryer" (`FX_PRYER_LEVER`, DH:3893-3961, gate `workers[0]`), S4 = "mason" (`FX_MASON_CHIP/CRUMBLE`, DH:4096-4132, gate slot +444). S2 has no sound. This role labeling is inference.
- **S3 (+284, the driver)** (H:3398-3612):
  - States 0, 1, 2 are idle animations.
  - At LAB_0041ddf4 they go to a random variant 3..6 (`(rng&3)+3`, H:3581).
  - 3..6 go to 7 (H:3583-3585).
  - 7 waits until S2 == 2, then goes to 8 (H:3586-3590).
  - Then 8 -> 9 -> 10 -> 11, each after its table ends (H:3591-3599).
  - State 11 lasts 10 calls (H:3566-3573).
  - **New cycle gate:** at the end of state 11 it starts a new cycle (0/1/2) only if the pile stone count (via `getBuildingResourceAmountByUid(quarryStockpileID, uid, RT_STONE)`) is **below 0x2f (47)** (H:3600-3604). Otherwise it stays in 11 and re-checks every 10 calls.
  - The next S3 value is 0 if `rng&3 == 0`, 2 if it equals 1, and 1 if it is 2 or 3 (H:3605-3611).
- **S1 (+280)** (H:3168-3295) and **S2 (+282)** (H:3296-3386) follow the same scheme:
  - 0 -> 1 when S3 == 7
  - 1 -> 2 when its table ends
  - 2 -> 3 when S3 == 9
  - 3 -> 4 when its table ends
  - 4 -> 5 when S4 == 0
  - 5 -> 6 -> 0 when its tables end
  - Transitions: H:3265-3294 (S1) and H:3303-3331 (S2).
- **S4 (+286, mason) and production** (H:3631-3718):
  - S4 is armed from 0 to 1 when S2 == 6 (H:3707-3710). Only values 0 and 1 are ever written in this function.
  - In state 1 it steps table `field115_0x5d6c` (H:3636-3640).
  - When the table value is <= 0 the counter resets, and then H:3706-3718 runs: S4 goes to 0 and `addResourceToStockpile(quarryStockpileID, its uid, RT_STONE, 1, 0x30, 1)` adds **1 stone** (H:3714-3716).
  - So each finished mason animation gives +1. The call parameters `(…, 1, 0x30, 1)` are read from the call site; the function body is not in the files.
  - Sound triggers at counter values 42, 52, 65, 100, 115, 142, 150 (H:3647-3674). The allocated size of this table is 376 bytes (SB:388), so the animation is likely well over 100 steps.
  - States 2, 3, 4 of S4 have table branches (H:3677-3705), but they are never reached from this function.

**Timers.** Each table step is one call (or one call per two in solitary). Exact cycle length: not computable, because the table contents are not in the files. Allocated sizes (upper bounds, SB:370-391):
- S1: 28, 64, 20, 24 bytes
- S2: 28, 56, 24, 32 bytes
- S3: 16, 64, 112, 20, 40, 60, 72, 24, 64, 16 bytes
- S4: 376, 264, 304, 384 bytes

## 9. findQuarryPileThatIsCloseAndHasMostStone (H:3735-3772; real code DH:4197-4248)

- It loops over building ids 1 to `maxBuildingsCount-1` (H:3741-3769). A candidate must have all of: `BLS_NORMAL`, `BT_QUARRYSTOCKPILE`, `owner == playerID`, `resourceStone > 0` (+304) and `buildingIsAccessible(id, 1) != 0` (H:3748-3751).
- Score: `400 - distanceHigh` (DH:4225-4228). If the unit's `field317_0x410 != 0` and the pile has more than 7 stone, it adds `stone/2` for under 0x29 (41) stone, otherwise `stone` (H:3753-3760).
- Ties go to the later id (`_maxValue <= iVar1`, H:3761-3764). It returns the id, or 0 if none (H:3771).
- The choice is global per owner. It does not depend on which quarry or tether is asking.

## 10. UpdateOxTether (H:2547-2635; same code at W:1602-1690)

- Sprite = `DAT_Building_Sprite_ID_Array_1[type] + resourceStone * 4` (H:2552-2555). Graphics, and it confirms `resourceStone` is the visible cart load.
- Hold timer: if `outpostRelatedUnk4 > 0`, decrement and return (H:2580-2584). It is set to 300 when the ox's `unitType == UT_BURNING_ANIMAL_BIG` (H:2630-2632).
- **One ox per tether**: the single slots `oxTetherRelatedUnitID/UID`.
- **Spawn** (H:2585-2622):
  - When the ID is below 1, `workerID[0] != 0` and `field28_0x58` has counted above 99 (100 calls), it resets the counter and re-aims the entry tile (H:2586-2593).
  - If the entry X and Y are non-zero it calls `spawnUnit(owner, 0, entryX*8, entryY*8, terrainHeight, UT_QUARRYOX)` (H:2594-2603).
  - On success it sets the ox's `workplaceBuildingUID`, `targetX_2/Y_2` = entry, `workplaceBuildingID_1`, and the tether's ox id and uid (H:2605-2615).
- **Ox lost:** if the stored uid no longer matches the unit's uid, the ID is cleared (H:2625-2629).
- `quarryLinkedOxTethers[3]` (SB:241) is **not read** by any of these functions, and `oxtetherLinkedQuarryID` has 0 hits in W, H, M1, M2. So a limit of three tethers per quarry is **not visible** in this code.

## 11. UpdateIronMine (H:2636-3125)

**Entry.**
- `countIronMines[owner]++` every call (H:2640-2642).
- Throttle: `field28_0x58++`, and below 2 it returns, so the logic runs on every 2nd call in all game modes (H:2649-2654).

**Workers.** `workers[0]` (the Miner) must be non-zero for any machine to run. `workers[1]` (the fetcher) is not read here. With `workers[0] == 0`, all machines are held at 0 (H:2655-2659, 2810-2815, 2885-2890, 3042-3047).

**Four sub-machines** (building fields; +72, +76, +80, +84 are the counters).
- **A (+280)** (H:2655-2770).
  - Per-state tables:

    | A | table | line |
    |---|---|---|
    | 0 | `field119_0x629c` | H:2662-2668 |
    | 1 | `field121_0x6344` | H:2718-2725 |
    | 2 | `field120_0x62f4` | H:2727-2734 |
    | 3 | `field122_0x651c` | H:2736-2749 |
    | 4 | none | advances every call, H:2751 |
    | 5 | `field123_0x658c` | H:2752-2759 |
    | 6 | `field124_0x65f4` | H:2761-2768 |

  - Advance (H:2671-2714): A goes 0 -> 1 -> 2 -> 3 -> 4. **4 -> 5 only if B == 1.** After 5 or 6, A = 0 if the mine's iron stock is below 7, else **A = 6** (`getBuildingResourceAmountByUid(this, own uid, RT_IRON)`, H:2700-2713).
  - In state 3 the sound counter values 0, 24, 48, 72 are tested (H:2738).
- **C (+284)** (H:2810-2884).
  - C 0 -> 1 if A == 3 and the A counter == 0x50 (80) (H:2825-2830).
  - C 1 -> 2 when table `field125_0x66ac` ends (H:2848-2855).
  - C 2 -> 3 if A == 0 (H:2836-2842).
  - C 3 -> 0 when table `field126_0x66c4` ends (H:2858-2864).
- **B (+282)** (H:2885-3041).
  - B 0 -> 1 only if A == 4 (H:2906-2913), after table `field127_0x66d0`.
  - B 1 -> 2 after table `field128_0x670c`.
  - B 2 -> 0 after table `field129_0x68d0`.
  - The sound counter values tested in B == 1 are 20, 55, 65, 100, 190, 280, 370 (H:2926-2942). The last can only fire if the table is longer than 370 entries (allocated 452 bytes, SB:401).
- **D (+286)** (H:3042-3097).
  - D 0 -> 1 if B == 2 (H:3057-3063).
  - D 1 plays table `field130_0x68f4` (H:3073-3086).
  - When the table value is <= 0: D = 0 and `addResourceToStockpile(this building, own uid, RT_IRON, 1, 8, 1)`, so **+1 iron to the mine's own stock** with cap argument 8 (H:3064-3070).
  - The fetcher then draws from the mine's `resourceIron` (W:10442-10444).
- **Pause:** while A sits in 6 with stock >= 7, B stays at 0 (it needs A == 4), so no new cycle starts. A pour already in flight still lands, so the stock can reach 8.

Allocated table sizes (SB:392-403): 88, 472, 80, 112, 104, 184 (A); 24, 12 (C); 60, 452, 36 (B); 84 (D).

## 12. Open points and unclear lines

1. **Table data not in the files.** Contents of `DAT_BuildingDefinedData.field97..130` are missing, so quarry and iron cycle lengths cannot be computed. I have only the allocated sizes (SB:370-403), which are upper bounds, not animation lengths.
2. **DNE_* values and function bodies missing.**
   - The `DNE_*` numeric values are in no file.
   - Bodies missing: `addResourceToStockpile` (meaning of the 5th to 7th arguments is inferred from call sites), `canBuildingStoreTheAmount`, `buildingIsAccessible`, `getBuildingThatCanStoreThisResource`, `getBuildingResourceAmountByUid`, `setDestinationForUnit`, `tracePathFromLadderExitSetDestination`, `isWorkplaceBuildingOnAdjacentTile`, `checkIfCitizenUnitIsAliveBasedOnState`, `setAxisBasedDistanceResult`, `assignWorkerToBuilding`, `hasWorker`, `setUnitValues`, `pickARandomPositiveFearFactorBuilding`, `commitUnitLocation`, `resumeMovementIfNoAttackTarget`.
   - Greps for these over the research folder found call sites only.
3. **QuarryWorker state 6** is set inside the function only from state 102 (W:5241), and 102 only from 6 (W:5157). An outside entry is not visible; `UT_QUARRYWORKER` has 0 hits in W, H, M1, M2. State 108 is handled in all five workers but never set in them.
4. **Initial values not visible** (they come from `setUnitValues`): `field317_0x410`, the ox's `resourceToDeposit`, the ox's start state, and the fade countdown after the type change.
5. **Where `goToRallyPoint` is set to 1** is not visible.
6. **Odd paths as coded:**
   - The quarry worker with ox id 0 writes unit slot 0 (W:5105-5106).
   - A pile stone is removed before the destination check (W:5374-5394).
   - State 6 drains the ox without delivering when no store is accessible (W:5144-5157).
   - Ox state 2 has no arrival check after retargeting (W:2765-2785).
   - The ox discards its load when no store is reachable (W:2769-2771).
7. **Meaning of `stateBasedSpeed = -1` and the ox's 80-call delay** is not resolved. `stateBasedSpeed` feeds a speed comparison and `processUnitMove` (M1:541-555); the delay tracker is also decremented in `processUnitMove` (M2:196-200).
8. **Role labels** for the quarry sub-machines (puller, pryer, mason) come from sound names in DH only. The unit type to update function mapping and the worker type per building (`DAT_WorkerTypeForBuildingType`) are by name only.
9. **Not searched.** Anything outside `Selfaware-AI\data\research` (repo source code, the game binary, the Ghidra project). Within the folder, I searched `worker_states\` (workers_logic.c, helpers_logic.c, decompiled_*.c, move*_logic.c), the struct and enum files, and grepped the rest of the folder for definitions of the called helpers.