# Miller, Baker, Brewer, Innkeeper - state machines from the decompiled code

English rendering (01.12.2026, SAI) of the read-only report of helper 3 (sucher, Sonnet), which was written in German. Content and line
references unchanged; "(inference)" marks derivations, everything else is in the code. Spot-checked against the code by SAI:
W:7806 ComputeGoodsProduced(unit,8,FALSE), W:7451 flour deposit, W:8235 tracker < 0x1e, W:3087-3089 flagons += 0xa0, W:8029-8031
movementSpeed = 1 outside GM_SOLITARY - all matched.

## Legend
- Files under `Selfaware-AI\data\research\`: W = worker_states\workers_logic.c, H = worker_states\helpers_logic.c, M = worker_states\move_logic.c
  (updateUnits, M:30-748), E = enum_einheitenzustaende.txt, R/RM = unstripped decompiled_workers.c / decompiled_move.c (only used to read
  stripped lines).
- Inc(F)/Inc(T) = IncrementAndOptionalUpdateAVValueRelated(unit, FALSE/TRUE). NEEDED/SET = DNE_DESTINATION_NEEDED / DNE_DESTINATION_HAS_BEEN_SET.
- "call" = one call of the unit's update function. Constants decimal, hex in brackets.

## Common facts (all four workers)
- C1 call rhythm: updateUnits sets DAT_UnitHasBecomeIdle = 0 per unit (M:479) and calls the unit type's update once per pass (M:524-526),
  slots ascending from 1 (M:422-425, 739-740). Whether 1 call = 1 game tick: caller of updateUnits not seen.
- C2 animationCycleNumber: never raised by the worker functions; updateUnits raises it by 1 when animationSpeed + animationLeapTicksTotal <
  animationTicker (M:439-449, condition RM:481-486) = one step per (animationSpeed+1) calls. Idle sets animationSpeed = 2 (R:8670, R:9124,
  R:9657, R:3820); the miller sets 0 in state 7 (R:8873). End of the idle table (value < 1) sets DAT_UnitHasBecomeIdle = 1.
- C3 movement: a step when calculatedMovementSpeed + stateBasedSpeed + moveDelay < (field216 - field215) (M:537-545); larger sum = more calls
  per step; calculatedMovementSpeed = movementSpeed + terrain (H:3847-4040).
- C4 hasUnitReachedDestination (H:4149-4160): TRUE when tunnelerFinishedDigging == 0 and (climbDataID == 0 or (x,y) == target).
- C5 setWorkplaceBuildingEntryAsTarget(unit,k) (H:4161-4180): sets targetX_2/Y_2 to the workplace entry if uid matches and
  buildingIsAccessible(building,k); returns 1, else 0. On 0 all four workers set logicalState = ULS_REMOVE (unit deleted, M:433-435).
- C6 breaks: ConsiderHavingABreakNowUnk (H:4082-4104) only when destinationNeeded == NEEDED; P < 100 and av > 100: target = (100-P)*av/100;
  banked < target -> state 121 (cachedState = next, idle = banked), TRUE; else banked -= target. ConsiderTakingABreakUnk = same with the
  current state. av = mean of the positive counters of a ring of 4 (Inc(F) +1, Inc(T) computes av and advances, H:4041-4081). State 121 =
  SetRestingForUnit (H:4187-4235): random building with positive fear factor; on arrival with idle > target back to cachedState,
  destinationNeeded = 2, banked = idle - target; else to field171_0x300 (= 1, idle) with flag field170_0x2fe = 1; in idle
  SetStateToFreetimeWalking counts idle += 1 per call and sends back to 121 after the animation (H:4107-4120).
- C7 ComputeGoodsProduced(unit,n,boost) (H:4124-4148): P = max(P,100); not GM_SOLITARY and boost: P += 50; t = (P-100)*n + mod; result
  n + t/100, rest t%100 kept. n = 0 always gives 0. P = 100 without boost gives exactly n.
- C8 updateBuildingSignpostCounter(building,mode) (H:140-168): mode 2 sets field14_0x2c = 0, state = 0, animationIndex = 0, returns 0; mode 3
  animationIncrement = 0, other modes 1; renderAnimation = mode, but 0 if unknownStockpileOrSignpostRelated == 0, then animationIndex,
  field13_0x28, field14_0x2c = 0. Returns field14_0x2c, which the building sets to 1 at the end of its animation cycle (Bakery H:1613-1618,
  Brewery H:1901-1907).
- C9 shared states:
  - 0: with isDisappearingUnk == 0 and goToRallyPoint != 0 clear the flag; Miller/Baker destinationNeeded = 2 and state 2 (W:7191-7196,
    7578-7583), Brewer destinationNeeded = 2 and state 4 (W:8036-8041), Innkeeper state 4 and setDestinationForUnit(targetX_2,targetY_2)
    (W:2992-3000). With isDisappearingUnk != 0 the fade countdown -1 per call, below 0 -> 0 and isDisappearingUnk = 0. M:70-76 deletes a unit
    in state 0 not registered on its own tile. assignPeasantToBuilding (W:2085-2127) sets workplace, target = building entry (W:2104-2111),
    state 109 with cachedState 0, checkType 1, isDisappearingUnk 1 (W:2115-2119).
  - 108 (0x6c): stateBasedSpeed = 0, return (Miller W:7487-7490, Baker 7941-7944, Brewer 8381-8384, Innkeeper 3148-3151); never set (grep 0 hits).
  - 109 fade in/out (Miller W:7491-7513, Baker 7945-7968, Brewer 8385-8408; none for the innkeeper): countdown += checkType clamped 0..31,
    tracker +1, at the 17th call tracker 0, countdown 0, state = cachedState, commitUnitLocation if checkType > 0, signpost(workplace,2).
  - 110 disappear: own block for Baker (W:7970-7984), Brewer (W:8409-8423), Innkeeper (W:3152-3165); Miller via the else branch
    (W:7524-7548). Countdown +1 (cap 32), tracker +1, removed on the 33rd call. Baker, Brewer, Miller write workplace.idleTimerUnk = 4000 per call.
  - 111 death: set by updateUnits when dying (M:480-488); death table, then 110.
  - 121 = 112|8|1: SetRestingForUnit.

## MILLER (UpdateMiller @00554cc0, W:7180-7566) and UpdateMill (H:2323-2546)
- Prolog: field171_0x300 = 1 (W:7185); every call workers[workerIndex] = slot (W:7188).
- 1 idle (W:7208-7270): field42_0x58 = 1, resourceToDeposit = 0, stateBasedSpeed = 0; sitDownIfStanding if substate == -1; idle animation by
  substate 100/101/106/107; cycle 106 -> 107 -> 106; then getStorageBuildingForResourceTypeAndAmount(RT_WHEAT,1,owner), accessible and
  standUpIfSeated == 0 -> target store, setDestinationForUnit (result ignored), state 3. No timer besides the idle animation end.
- 2 walk home (W:7271-7298): Inc(F); if destinationNeeded != SET: ConsiderTakingABreakUnk (TRUE -> return), setDestinationForUnit(targetX_2,
  targetY_2), FALSE -> 110 with tracker 0, else SET; animationCycleNumber 0, stateBasedSpeed 1; arrival: stateBasedSpeed 0, state 1, substate -1.
- 3 walk to the wheat store and take wheat (W:7299-7354): Inc(F); on arrival with wheat > 0: addResourceToStockpile(store,uid,RT_WHEAT,-1,32,1),
  resourceToDeposit = ComputeGoodsProduced(unit,1,FALSE), setWorkplaceBuildingEntryAsTarget(unit, workerIndex+1), success -> state 4 and walk,
  else ULS_REMOVE. No wheat: other accessible store -> retarget and stay in 3; else workplace entry: fail -> REMOVE, success -> state 2, NEEDED.
- 4 walk to the mill with wheat (W:7355-7372): on arrival mill.unitID != 0 or killingPitField != 0 -> state 6; else mill.unitID = this unit,
  outpostRelatedUnk4 = 300, state 5, commitUnitLocation.
- 5 grind (W:7373-7384): mill.unitID set every call; when mill.killingPitField == 3: unitID = 0, state 7, resetUnitMovementState. Duration from UpdateMill.
- 6 wait at the entry (W:7385-7390): when unitID == 0 and killingPitField == 0 -> same code as 4 -> 5.
- 7 after grinding (W:7391-7423): wait until animationCycleNumber >= 20 (animationSpeed 0, R:8873, ~1 step per call); then
  getBuildingThatCanStoreThisResource(RT_FLOUR,1,owner), full warning for the local player; accessible and walk OK -> state 8,
  resourceToDeposit = ComputeGoodsProduced(unit,0,TRUE) = 0; else retry after 20 more steps.
- 8 deliver flour (W:7424-7478): Inc(F); on arrival canBuildingStoreTheAmount(target,RT_FLOUR,32); no room: other store or resourceToDeposit
  = 0 (flour lost); room: addResourceToStockpile(+1 flour, cap 32), resourceToDeposit = 0; then wheat store accessible -> state 3; else
  workplace entry: fail REMOVE, success Inc(T), state 2, NEEDED.
- Timers: 20 anim steps in 7 (W:7392), fade 17th call, disappear 33rd call, outpostRelatedUnk4 300 (W:7367).
- Resources: 1 wheat out (cap 32), 1 flour in (cap 32); the amount is the literal 1 (the ComputeGoodsProduced results are overwritten).
- Breaks: only in state 2 (W:7274); Inc(T) only at W:7474; while wheat is available the loop 3->4->5->7->8->3 has no break check.
- Three millers: BT_MILL gets 3 slots (workerIndex 0,1,2, W:67-84); each uses setWorkplaceBuildingEntryAsTarget(unit, workerIndex+1)
  (own entrance index, inference); one grinding place: mill.unitID is the lock, killingPitField the phase; the others wait in state 6; lower
  slot id wins a free place (W:7366 + M:422-425).
- UpdateMill (H:2323-2546): logic every 2nd call (H:2332-2340); lock check resets unitID/killingPitField if the owner is not a normal miller
  in state 5 (H:2348-2367); outpostRelatedUnk4 counts down while a miller is registered (H:2388-2395); phase 0 -> 1 at once, phase 1 runs
  table field137_0x6a4c to <= 0, then 3 (H:2494-2528); back to 0 via the run-out animation field135 (H:2457-2459), unitID == 0 and
  outpostRelatedUnk4 == 0 (H:2482-2484) or invalid owner; phase 2 (field138) never written here.

## BAKER (UpdateBaker @00555880, W:7567-8021) and UpdateBakery (H:1545-1727)
- Prolog: field42_0x58 = 0, field171_0x300 = 1; workers[0] = slot only in states 3 and 4.
- 1 idle (W:7595-7675): substate 100/101/106..109, cycle 106->107->108->109; then flour store accessible -> walk, state 7.
- 2 walk home (W:7676-7702): like the miller's 2 (break check W:7679); arrival via raw writes: state 1, stateBasedSpeed 0, substate -1 (inference).
- 7 take flour (W:7703-7764): on arrival with flour: addResourceToStockpile(store,RT_FLOUR,-1,32,1), resourceToDeposit =
  ComputeGoodsProduced(unit,0,TRUE) = 0 (R:9299 comment "why do bakers produce 0 goods?"), walk to workplace -> state 8; no flour:
  workplace entry -> state 2, NEEDED. Oddities: W:7730-7737 sets ULS_REMOVE after a successful setDestinationForUnit (also in R:9282-9289);
  W:7750 has no else branch.
- 8 carry flour (W:7765-7788): on arrival state 109 (fade in), cachedState 4 (inference from the raw writes).
- 4 (W:7815-7825): one call, signpost mode 2, tracker 0, state 3.
- 3 bake (W:7789-7813): r = signpost(workplace,1); r != 0 -> mode 0, state 109 fade out (countdown 32, checkType -2, cachedState 5),
  resourceToDeposit = ComputeGoodsProduced(unit,8,FALSE). Bake time = until the bakery sets field14_0x2c.
- 5 find granary every 11 calls (W:7826-7853), WarnIfPlayersGranaryIsFull; no bread lost.
- 6 deliver bread (W:7854-7935): one bread per 5 calls after arrival; getResourceCountThatCanBeDeposited(target,10,250); no room: other
  granary or bread lost; retarget sets tracker -30 (W:7881); addResourceToStockpile(+1 bread, cap 250), finalFoodProduced += 1; done:
  Inc(T), flour store -> state 7, else state 2, NEEDED.
- Timers: 11 (state 5), 5 per bread (state 6), -30 after retarget, fade 17, disappear 33.
- Resources: 1 flour in, 8 bread out (base 8, no boost), bakery holds no flour.
- Breaks: only state 2 (W:7679); Inc(T) only W:7900.
- UpdateBakery: no resources; state 0 ends at field55_0x4c14[animationIndex] <= 0 (H:1588-1592), state 1 at field56_0x4da0 (H:1623-1627);
  end of state 1: field14_0x2c = 1 (H:1613-1619); visually active when the baker is in 4 or 3.

## BREWER (UpdateBrewer @005565d0, W:8022-8453) and UpdateBrewery (H:1728-1963)
- Prolog: workers[0] = slot every call; outside GM_SOLITARY movementSpeed = 1 (W:8029-8031); field171_0x300 = 1.
- 0: rally -> state 4.
- 1 idle (W:8054-8116): substate 102..105; hops store accessible -> walk, state 2; else stay.
- 2 take hops (W:8117-8167): on arrival addResourceToStockpile(store,RT_HOPS,-1,16,1), resourceToDeposit = 1, walk to workplace -> 3; no hops:
  other store or workplace entry -> state 4, NEEDED.
- 3 carry hops (W:8168-8187): addResourceToStockpile(workplace,RT_HOPS,+1,16,1), state 109 fade in (cachedState 6).
- 4 walk home (W:8188-8214): break check, arrival -> 1.
- 5 wait brewery animation (W:8215-8229): signpost(workplace,1) != 0 -> addResourceToStockpile(workplace,RT_ALE,+1,16,1), state 6.
- 6 brew (W:8230-8273): tracker < 30 -> signpost mode 3 (freeze), return; at the 30th call: hops in brewery > 0 -> hops -1, mode 2, state 5;
  else ale -1 from the brewery, fade out (cachedState 7), resourceToDeposit = ComputeGoodsProduced(unit,1,TRUE).
- 7 find store every 11 calls (W:8274-8306).
- 8 deliver ale (W:8307-8376): one ale per 5 calls, canBuildingStoreTheAmount(target,RT_ALE,16); done: NEEDED, Inc(T),
  ConsiderHavingABreakNowUnk(unit,4); hops store -> 2, else workplace -> 4.
- Resources (cap 16): one hops per trip; the brewery holds at most 1 hops and 1 ale in normal flow; ale delivered = ComputeGoodsProduced(1,TRUE)
  (1 solitary, 1/2 alternating otherwise).
- UpdateBrewery: active only when worker 0 is in 5 or 6 (H:1736-1750); stages 0..7 with tables field57 (0), field60 (1,3,5), field58 (2,4),
  field61 (6), field59 (7); end of stage 7: field14_0x2c = 1, then state 4 outside GM_SOLITARY, else 0 (H:1901-1907); the brewer resets
  state 0 with mode 2 before each brew.

## INNKEEPER (UpdateInnkeeper @00540ec0, W:2982-3253)
- Prolog every call: calculatedOwnerPlayerIndex = 3, movementSpeed = 3, stateBasedSpeed = 0; no workers[] entry, no break checks, no Inc,
  no 109/121.
- 1 idle (W:3202-3252): substate 0..3, animationSpeed 2; ale store accessible and walk OK -> state 2.
- 2 walk to the ale store (W:3012-3074): flagons < 201 -> movementSpeed 1 (faster); on arrival ale < 1 -> other store or workplace -> 4;
  ale: resourceToDeposit = 1, walk to the inn -> 3, addResourceToStockpile(store,RT_ALE,-1,16,1).
- 3 carry ale (W:3075-3115): flagons < 151 -> movementSpeed 1, stateBasedSpeed 1; on arrival state 5, flagons += 160, then flagons > 399 ->
  stay in 5; else field231_0x28a = 300 and next trip -> 2.
- 4 walk home -> 1. 5 at the inn: field231_0x28a = 300 every call; flagons < 1 -> 1; > 399 stay; else next trip -> 2.
- Thresholds: 201, 151, 400, +160 per ale, reset value 300. Flagon consumption is in UpdateInn (not in the files).

## Granary and stockpile (only as far as they touch these workers)
- UpdateStockpile (H:243-383) writes start resources every 4 ticks; UpdateGranary (H:1964-2246) the same for food; neither controls the workers.
- RT numbers (inference): HOPS 3, WHEAT 9, ALE 14, FLOUR 16, BREAD 10. Granary total < 250 (0xfa); granaryIsAlmostFilledUp = FALSE below 230.

## Open points (as reported)
1. Not decompiled (calls only): checkIfCitizenUnitIsAliveBasedOnState, sitDownIfStanding, standUpIfSeated, addResourceToStockpile,
   getBuildingResourceAmountByUid, getResourceCountThatCanBeDeposited, canBuildingStoreTheAmount, getStorageBuildingForResourceTypeAndAmount,
   getBuildingThatCanStoreThisResource, buildingIsAccessible, commitUnitLocation, resetUnitMovementState, setDestinationForUnit,
   pickARandomPositiveFearFactorBuilding, UpdateInn, changeUnitType, assignWorkerToBuilding, hasWorker.
2. Animation table lengths - closed later: exe_data.json (game file, 01.12.2026).
3. unknownStockpileOrSignpostRelated (H:157) is set nowhere in these files.
4. DNE_* values and GM_SOLITARY numbers not in the files.
5. goToRallyPoint = 1 not found in these files (helper 5 found it in changeUnitType).
6. Baker state 7 W:7730-7737 REMOVE after successful walk (as decompiled); W:7750 no else.
7. Baker raw-offset writes read by analogy (inference).
8. Miller state 8: a flour that does not fit is lost when another store is accessible (as coded).
9. checkIfCitizenUnitIsAliveBasedOnState upper half used differently by miller and innkeeper.
10. Mill workers[2] read as field_0x1bc (inference); phase 2 unreachable here.
11. updateUnits M:489-519 turns workers back into peasants when the building uid changes or it sleeps (DAT_COMPUTER_CONTROLLED).
12. UpdateInn missing.
13. timers.txt (early derived file) misses constant-first comparisons - not a source.
