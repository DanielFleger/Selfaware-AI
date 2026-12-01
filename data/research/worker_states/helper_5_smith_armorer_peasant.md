Everything below is read from the files, with line references. Where something is a conclusion or a guess, it says so.

LEGEND
```
Assigned, read:
 W = C:\Users\danie\Desktop\Games\Stronghold_Crusader\Stronghold Crusader Modding\Tools\Selfaware-AI\data\research\worker_states\workers_logic.c
 H = same folder, helpers_logic.c
 E = ...\data\research\enum_einheitenzustaende.txt
Not assigned, read only to close gaps (each use tagged):
 M    = ...\worker_states\move_logic.c (updateUnits, raw Ghidra)
 Fnnn = ...\data\research\funktionswissen\eingang\spiel_nnn.txt. (g) = raw Ghidra text, (n) = "nachgebaut", a reimplementation, weaker evidence
 EB   = ...\data\research\enums_einheit_gebaeude.txt (UnitType/BuildingType numbers)
 ST   = ...\data\research\strukturen_kern.txt (struct offsets)
```
- "call" means one call of the unit's update function. That is once per tick (M:524-526; updateUnits is called once per unpaused tick at F117:1217).
- tracker = `updateTickTracker`. countdown = `disappearFadeAlphaCountdown`.
- The dumps have graphics and sound lines stripped (e.g. W:9126-9128, 9167-9172, 9339-9340). Some assignments therefore have no left side, and animation-table durations are invisible.
- E names only 0, 1, 4-8, 11, 101, 106, 107, 109-116, 122, 125-129. States 2, 3 and 108 (0x6c) have no enum name. 9 = US_STAND_UPUnk|US_IDLEUnk (8|1). 121 = US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk (112|8|1).
- Searched `-0x54|-0x58\)` in W: 12 hits, none inside W:2128-2626 or W:8924-9806. All state writes in my functions are named `state.generic`.

============================================================
A) WORKERS
============================================================

A0. Shared helpers (H)
- hasUnitReachedDestination H:4149-4160: TRUE if tunnelerFinishedDigging==0 and (climbDataID==0 or destination2==(x,y)).
- setWorkplaceBuildingEntryAsTarget(unit,1) H:4161-4180: needs buildings[workplaceBuildingID_1].uid == unit.workplaceBuildingUID and buildingIsAccessible. It then sets targetX_2/Y_2 to the workshop entry and returns 1; otherwise 0.
- IncrementAndOptionalUpdateAVValueRelated(unit,flag) H:4042-4081:
  - Every call adds 1 to the current of 4 work counters (slot = `working`, raw offset manningEngineerRef+working*2-0x16).
  - With TRUE: av = mean of the counters >0, working=(working+1)%4, next counter zeroed (4048-4078).
  - So av is the average cycle length in calls.
- Break check ConsiderHavingABreakNowUnk(unit,next) H:4083-4104:
  - Returns FALSE unless destinationNeeded==DNE_DESTINATION_NEEDED (4085).
  - Only acts if productivity<100 and av>100 (4090). target=(100-prod)*av/100 (4091-4093).
  - If banked<target: cachedState=next, idle=banked, field170_0x2fe=0, state=121, TRUE (4094-4099). Else banked-=target (4101).
  - ConsiderTakingABreakUnk H:4182-4186 is the same with next = current state.
- Productivity = playerData.fearFactorProductivityUnk, set by updateFearFactorProductivity H:3804-3846 from fearFactorLevel (ST:292):
  - level < -4: 150; < -3: 140; < -2: 130; < -1: 120; -1: 110; 0: 100.
  - 1: 90; 2: 80; 3: 70; 4: 60; >=5: 50.
- State 121 SetRestingForUnit H:4188-4235:
  - idle+=1. First call picks a random positive-fear-factor building and walks there (4198-4207). If none, state=cachedState (4200-4203).
  - On arrival, if idle>target: state=cachedState, banked=idle-target, field170=0, destinationNeeded=2 (4212-4222).
  - Else if field171_0x300>0 and field170==0: animationCycleNumber=0, state=field171_0x300 (=9 for both workers), field170=1 (4224-4229).
  - Else destinationNeeded=NEEDED, field170=0 (4231-4232).
- SetStateToFreetimeWalking(unit,animDone,p3) H:4105-4123: if field170==1, idle+=1; if animDone then substate+=1, animationCycleNumber=0, substate=0 if p3<=substate, state=121, return 1.
- ComputeGoodsProduced(unit,n,boost) H:4125-4148:
  - P=max(prod,100) (4132-4134), +50 if mode != GM_SOLITARY and boost (4135-4137).
  - t=(P-100)*n+units[].productivityMod100; extra=t/100; mod=t%100; returns n+extra (4138-4147).
  - Both workers call it with (n=1, boost=TRUE). In non-solitary mode at productivity 100, P=150: 1,2,1,2,... (comment H:4142-4145).

A1. UpdateBlacksmith W:8924-9377 (UT_SMITH=19 EB:20; workshop BT_BLACKSMITH=13 EB:93)

Preamble W:8927-8934: calculatedOwnerPlayerIndex=0 (8929). If mode != GM_SOLITARY then movementSpeed=2 (8928-8932). field171_0x300=9 (8933). Dispatch on state.generic (8934).

States:
- 0 US_DETERMINE_NEXT_STATEUnk W:8935-8953. New worker's start state.
  - isDisappearingUnk==0: goToRallyPoint==0 means nothing (8937-8939). Otherwise goToRallyPoint=0, destinationNeeded=2, state=4 (8940-8943).
  - isDisappearingUnk!=0: countdown (byte) -1 per call. When it goes negative: countdown=0, isDisappearingUnk=0 (8945-8951). That is 33 calls from the start value 0x20 (set at W:2330). The state stays 0.
  - goToRallyPoint is set to 1 only in changeUnitType (F036:125 (g)). All 34 hits of `goToRallyPoint\s*=` in worker_states\*_logic.c are `= 0`.
- 1 US_IDLEUnk W:8954-8978, 9374-9375. Fetch iron.
  - field134_0x2ac=1, resourceToDeposit=0, animationCycleNumber=0 (8955-8957). No timer, no break check.
  - Store = getStorageBuildingForResourceTypeAndAmount(RT_IRON,1,owner) (8958). Per F050:151-166 (n) it is the highest-id own NORMAL storage building with iron >=1.
  - producedItemTypeNext=producedItemType on the workshop (8960-8962).
  - Store not accessible (buildingIsAccessible(store,1)) or setDestinationForUnit(store entry X/Y) fails: state=9 (8965-8967, 8974-8977).
  - Otherwise target=store id/uid (8969-8970) and state=2 (9375).
- 2 (no enum name) W:8980-9018. Walk to store, take iron.
  - Increment(FALSE) every call (8981). Not arrived: return (8982-8985).
  - Arrived: animationCycleNumber=0 (8986). getBuildingResourceAmountByUid(store,uid,RT_IRON) (8987-8990).
  - Iron>0: resourceToDeposit=1 (8992). setWorkplaceBuildingEntryAsTarget(unit,1) (8993).
    - Fails: logicalState=ULS_REMOVE (8995, 9012 -> 9365-9367).
    - OK: state=3 (8996) and setDestinationForUnit(targetX_2,targetY_2) (8997-8999).
      - OK: addResourceToStockpile(store,uid,RT_IRON,-1,0x30,1) (9002-9005).
      - Fails: state=110, tracker=0 (9008-9009).
  - Iron<=0: re-search store (9014-9017) and run common tail T.
- T common tail W:9356-9375 (from state 2 and state 8).
  - Iron store not accessible: setWorkplaceBuildingEntryAsTarget OK means state=4, destinationNeeded=DNE_DESTINATION_NEEDED (9358-9364). Fail means ULS_REMOVE (9365-9367).
  - Accessible: target=store, setDestinationForUnit with the result NOT checked (9369-9373). Then state=2 (9375).
- 3 (no enum name) W:9020-9040. Walk back with iron.
  - Increment(FALSE). Not arrived: return (9021-9025).
  - Arrived: producedItemTypeNext=producedItemType (9026-9028), animationCycleNumber=0, state=6 (9029-9030).
  - addResourceToStockpile(workshop,uid,RT_IRON,+1,0x30,1) (9031-9034). resourceToDeposit=0, commitUnitLocation, tracker=0 (9036-9038).
- 4 US_RELOAD_WEAPONUnk W:9041-9062. Walk to workshop entry (targetX_2/Y_2).
  - Increment(FALSE) (9042).
  - If destinationNeeded != HAS_BEEN_SET: ConsiderTakingABreakUnk, TRUE means return (9044-9047). Else setDestinationForUnit(targetX_2,targetY_2), destinationNeeded=HAS_BEEN_SET (9048-9053).
  - Not arrived: return. Arrived: animationCycleNumber=0, state=1 (9055-9061).
- 5 US_AIM_WEAPONUnk W:9063-9083. Workshop animation.
  - Increment(FALSE), field134=1 (9064-9065). r=updateBuildingSignpostCounter(workshop,1) (9066-9068).
  - r==0: return (9069-9071). By H:140-168 it returns the workshop's field14_0x2c, the "animation done" flag. The workshop sets it to 1 at the end of its last phase (H:985-991).
  - Done: signpost(workshop,0) (9072-9074), resetUnitMovementState (9075), tracker=0 (9077), state=7 (9078).
  - resourceToDeposit=ComputeGoodsProduced(unit,1,TRUE) (9079-9080). field42_0x58=1 (9081).
- 6 US_FIRE_WEAPONUnk W:9084-9124. 30-call hold.
  - Increment(FALSE), field134=1, tracker+=1 (9085-9088).
  - tracker<0x1e (30): signpost(workshop,3) and return (9089-9093). So 29 hold calls, action on the 30th.
  - Reads workshop iron (9094-9097).
    - iron<1: addResourceToStockpile(workshop,uid,producedItemTypeNext,-1,0x30,1) (9099-9102), signpost 0, resetUnitMovementState, tracker=0, state=7, resourceToDeposit=ComputeGoodsProduced(1,TRUE), field42_0x58=1 (9103-9112).
    - iron>=1: addResourceToStockpile(workshop,RT_IRON,-1,0x30,1) (9115-9116), signpost 2 (9117-9119), tracker=0, state=5 (9121-9122).
  - Normal path is 3 -> 6 -> 5 -> 7. State 3 adds +1 iron right before entering 6 (9031-9034), so the iron<1 branch is a fallback.
  - Its -1 on the product is a no-op while the workshop holds none: addResourceToStockpile returns FALSE without writing when newAmount<0 (F053:738-740 (n)).
- 7 US_LOOK_AROUNDUnk W:9125-9164. Wait 11 calls, choose armory.
  - field134=1, tracker+=1, tracker<0xb (11) means return (9129-9134). So action on the 11th call. Then tracker=0 (9135).
  - a=getArmoryWithSpaceLeft(0,producedItemTypeNext,owner,resourceToDeposit) (9136-9141). Per F054:1107-1126 (n) it is the first accessible armory by ascending id with room for the whole batch. Capacity is 50 total over all types (F050:185-190 (n)).
  - a==0 and owner==currentPlayerSlotID: PlayArmoryIsFullWarning (9142-9146).
  - Not accessible or setDestinationForUnit fails: return, retry after another 11 calls (9147-9158).
  - Otherwise target=armory id/uid, state=8 (9159-9162).
- 8 US_STAND_UPUnk W:9284-9355. Walk to armory, deposit. (Enclosing test W:9165.)
  - Increment(FALSE) (9284). tracker+=1; tracker<5 means return (9287-9291). Not arrived: return (9292-9295). tracker=0 (9296).
  - getArmoryWithSpaceLeft(targetArmory,type,owner,1) (9297-9302).
    - ==0: other armory for the remaining resourceToDeposit (9304-9310). Not accessible: resourceToDeposit=0, goods are lost (9313-9315). Accessible: new target and setDestinationForUnit, stay in 8 (9316-9321).
    - !=0: addResourceToStockpile(armory,uid,producedItemTypeNext,+1,0x32,1) (9326-9332), finalWeaponsProduced[owner]+=1 (9334-9336), resourceToDeposit-=1 (9337-9338). Sound line stripped (9339).
  - resourceToDeposit>0 means return (next piece after another 5 calls) (9342-9344).
  - Else: destinationNeeded=DNE_DESTINATION_NEEDED (9345), Increment(TRUE) (9346), ConsiderHavingABreakNowUnk(unit,4) (9347-9350). TRUE means return and the unit rests in 121 with cachedState 4.
  - Else re-search iron store (9351-9354), tail T: state 2 / 4 / REMOVE.
- 9 US_STAND_UPUnk|US_IDLEUnk W:9166-9195. Idle animation, entered from 1 when no iron store is reachable.
  - Animation length lookups stripped (9167-9172). SetStateToFreetimeWalking(unit,animDone,2) (9180). Returns !=0: return.
  - Animation not done: return. Done: substate toggles 0/1, animationCycleNumber=0, state=1 (9187-9193).
- 106 US_MELEE_ATTACK W:9196-9211. Waits for the animation, then resumeMovementIfNoAttackTarget (9209). Never set by this function.
- 121 W:9212, 9281-9282: SetRestingForUnit. Set only by the helpers (H:4098, 4119).
- 108 (0x6c) W:9213-9216: stateBasedSpeed=0, return.
- 110 US_DISAPPEAR W:9217-9231.
  - countdown+1 clamped at 0x20 (9218-9222). tracker+=1; tracker>0x20 means logicalState=ULS_REMOVE (9223-9227). That is the 33rd call.
  - Every call writes buildings[workplace].idleTimerUnk=4000 (9228-9229).
  - Set at 9008, 9236, 9260, 9267, 9277.
- 111 US_DEATH_01 W:9232-9241, 9273-9279. Waits for the death animation (lookup stripped), then state=110, tracker=0.
- 113 US_DEATH_03 W:9243, 9264-9279. Same.
- Default branch (all other values, e.g. 112, 114-116, 101) W:9244-9262.
  - checkIfCitizenUnitIsAliveBasedOnState==0: state=1 and makeUnitStopWalkingByClearingPathProgressState (9244-9249).
  - !=0: wait for the animation, then state=110, tracker=0 (9250-9261).
  - F029:1146-1151 (n): the function is just `0x6f <= state <= 0x74`, i.e. 111-116. The name is inverted: TRUE means death states.
- States set without own handler: none. Every value written (4, 9, 2, 3, 6, 1, 7, 5, 8, 110) has a block. 121 is written only by the helpers.

A2. UpdateArmorer W:9378-9806 (UT_ARMORER=20; workshop BT_ARMOURER=15)

It uses the same dispatch and the same tail T (W:9785-9804). It has no calculatedOwnerPlayerIndex write. Differences from the Blacksmith:
- 0 W:9387-9405: identical to the Blacksmith's.
- 1 US_IDLEUnk W:9406-9432.
  - animationCycleNumber+=1; <0x14 (20) means return (9409-9413). So it waits 20 calls, then animationCycleNumber=0 (9414).
  - Store search and accessibility (9415-9417). Not OK: state=9 (9419-9422, 9428-9431). Else state=2 (9804). No producedItemTypeNext latch.
- 2 W:9434-9472, 3 W:9474-9493. State 2 is the same flow as the Blacksmith's (iron -1 at the store 9456-9459; fail means ULS_REMOVE at 9466 -> 9794-9796).
  - State 3 on arrival: animationCycleNumber=0, state=109 US_JESTER_ROAM_TO, countdown=0, engineerManningSiegeStateRef_checkType=2, cachedState=6 (9480-9484).
  - addResourceToStockpile(workshop,RT_IRON,+1,0x30,1) (9485-9488). resourceToDeposit=0, tracker=0 (9490-9491). commitUnitLocation happens at the end of the 109 fade (9717-9719).
- 4 W:9494-9515: identical to the Blacksmith's.
- 5 US_AIM_WEAPONUnk W:9516-9531. signpost(workshop,1)==0 means return (9519-9524). Done: addResourceToStockpile(workshop,uid,RT_IRONARMOR,+1,0x30,1) (9525-9528), state=6 (9529).
- 6 US_FIRE_WEAPONUnk W:9532-9578.
  - tracker+=1. tracker<30 (`0x1d < tracker` is false): signpost(workshop,3) and return (9535-9537, 9572-9577). Action on the 30th call.
  - Workshop iron >=1: addResourceToStockpile(workshop,RT_IRON,-1,0x30,1) (9562-9563), signpost 2, tracker=0, state=5 (9564-9569).
  - Workshop iron <1: addResourceToStockpile(workshop,RT_IRONARMOR,-1,0x30,1) (9543-9544), signpost 0.
    - animationCycleNumber=0, state=109, countdown=0x20, checkType=0xfe (-2), cachedState=7, tracker=0 (9549-9554).
    - resourceToDeposit=ComputeGoodsProduced(1,TRUE) (9555-9556). field42_0x58=1, resetUnitMovementState (9557-9558).
  - So the Armorer loops 6 -> 5 -> 6 while the workshop has iron. The normal 1-iron cycle is 3 -> 109 -> 6 -> 5 -> 6 -> 109 -> 7.
- 7 W:9579-9612: same as the Blacksmith's, but the item is the literal 0x18 (iron armor) (9587-9589).
- 8 W:9723-9784 and tail 9785-9803: same as the Blacksmith's with 0x18 (9734-9753). The deposit is addResourceToStockpile(armory,RT_IRONARMOR,+1,0x32,1) (9758-9761). finalWeaponsProduced+=1 (9763-9765). Break check (9775-9779).
- 9 W:9613-9645: also sets field42_0x58=1 (9615). SetStateToFreetimeWalking(unit,animDone,0) (9630). With p3=0 substate is always reset to 0 (H:4116-4118).
- 121 W:9646-9649 (SetRestingForUnit). 108 W:9650-9653.
- 109 US_JESTER_ROAM_TO W:9701-9721. Handler is below the `!= US_JESTER_ROAM_TO` test at 9654. It is used as the fade into and out of the building.
  - countdown += checkType (byte arithmetic), clamped to 0..0x1f (9701-9708). tracker+=1; tracker<0x11 (17) means return (9709-9713).
  - On the 17th call: tracker=0, countdown=0, state=cachedState (9714-9716). If (char)checkType>0, commitUnitLocation (9717-9719). Then signpost(workshop,2) (9720-9721, 9573-9576).
- 111 US_DEATH_01 W:9655-9663, 9694-9699: after the animation logicalState=ULS_REMOVE directly (no 110).
- Default W:9664-9693.
  - checkIfCitizen...==0 and high part of the return value != 0x6e: state=1 and stop walking (9666-9671).
  - ==0 and high part ==0x6e (=110): the DISAPPEAR logic. countdown+1 clamp 0x20, tracker+1, >0x20 means ULS_REMOVE, idleTimerUnk=4000 (9672-9684).
  - !=0: wait for the death animation, then ULS_REMOVE (9686-9699).
- States set without own handler:
  - 110 (set at 9462) has no `== US_DISAPPEAR` test. It is processed only through the default branch, if the high part of the return value is the unit state (inference).
  - 106 US_MELEE_ATTACK has no block. It falls into the default branch (same inference).
  - 109 and 121 have handlers.

Fixed waits per normal cycle (derived from the lines above, excluding walking and animation-table time):
- Blacksmith: 30 (state 6) + workshop animation (state 5) + 11 (state 7) + 5 per deposited piece (state 8).
- Armorer: 20 (state 1) + 17 (fade after 3) + 30 + animation + 30 + 17 (fade after 6) + 11 + 5 per piece.

A3. Buildings (H; the copies at W:370-716 and W:717-852 matched at 9 and 5 spot-checked anchor lines with constant offsets 463 and 692; I read the H copies in full)
- UpdateBlacksmithsWorkshop H:833-1179. No stock logic, only animation and flags.
  - countArmorersAndBlacksmiths+=1 per tick (843-844). renderAnimation=(workers[0]!=0) (842, 845).
  - Every 256th tick per building (uid+mapTimeInTicks low byte==0) it refreshes buildingVariation from uiBuildingRotation (846-854).
  - Animation phases by producedItemTypeNext. RT_SWORD (857): building states 0-7; non-solitary jumps 1 -> 6 (887). RT_MACE (962): states 0-2. The last phase sets field13_0x28+=1 and field14_0x2c=1, state=0 (985-991).
  - Phase lengths are in DAT_BuildingDefinedData tables (not in the files).
  - buildingIsVisuallyActive=1 iff worker state is 6 or 5 (1047-1061).
- UpdateArmorersWorkshop H:1409-1544.
  - Same counter and rotation block (1416-1429). Two phases, state 0 -> 1 -> done flag field14_0x2c=1 (1431-1473).
  - Visually active iff worker state is 6, 5 or 109 (1502-1517).
- UpdateArmory H:384-649.
  - Every 4th tick ((mapTimeInTicks&3)==0), not editor / siege-that, someCountdown01==0 (395-397): for index 0x11..0x18 it moves 1 item per tick from startResources[idx]>0 into the armory if getArmoryIDIfSpaceLeft!=0 (398-494). Indices: bow, crossbow, spear, pike, mace, sword, leather armor, iron armor.
    - It increments the matching resource field and currentResources, sets resourceRelatedCountDown=100. For iron armor currentResources[0x18] is assigned =1, not incremented (492).
  - countPlayerResources if anything moved (495). computeResourceSumForBuilding<10 means isArmouryAlmostFilledUp=0 (498-502). F113:1062 (g) sets that flag to 1 every tick before the building updates.
  - The rest is pile display (503-647). Workers never call into the armory update.

============================================================
B) FREE PEASANT AND PEASANT -> WORKER
============================================================

B1. When it runs
- processSingleTimeTick (F117:943 (g)) increments gameTicksLoadBalancer once per call and wraps at 200 (F117:1034-1036). It calls processPeasantsForBuildings when the counter ==95 (F117:973-974). So it runs once per 200 ticks.
- processSingleTimeTick is called once per unpaused tick together with mapTimeInTicks+=1 (F117:1154-1155).
- In the same tick, resetCountsAndStatistics (F117:1205) zeroes the per-player counters (F113:1031-1036 (g)), then updateBuildings (1210) and updateUnits (1217) refill them. So the counters read in B2 are last tick's.

B2. processPeasantsForBuildings W:1939-1965
- Skipped if gameMode_2==GM_SIEGE_THAT (1944). Loops playerID 1..8 (1945, 1960-1962).
- Per player, short-circuit chain (1948-1954):
  - keep.id>0 and campground.id>0.
  - updateLordLadyJesterAndGhostUnits(player). This is a side effect inside the condition.
  - gameMode_2 != GM_EDITOR.
  - countEconomyBuilding_fixme>0 and availablePeasantsAtFire>0.
  - checkBuildingsNeedPeasants, then count>0. Then sort (1955-1956), then process (1957-1958).
- Raw offsets resolved with ST:184-226. PlayerData is 14836 bytes; BuildingEntryInfo is 40 bytes. pBVar1[-8] = campground(+0x1D4)-320 = keep(+0x94). `(pBVar1-10)+0x24` = +0x68 = countEconomyBuilding_fixme. `(pBVar1-9)+0x1c` = +0x88 = availablePeasantsAtFire. The typed version F115:656-660 (g) confirms.
- countEconomyBuilding_fixme is the sum of needed employees:
  - per building and tick updateNeededEmployeeCount runs (F055:507 (g), in updateBuildings).
  - Its body (F051:889-920 (n)): need = buildingTypeBasedEmployeeCount - number of slots where hasWorker()==TRUE. Need=0 for sleeping, BT_MERCENARYPOST and BT_BARRACKS buildings. need is added to countEconomyBuilding_fixme.
- availablePeasantsAtFire counts peasants in state 0, 7 or 8 (W:2143-2144, 2395-2396, 2426-2427).

B3. Queue, sort, assignment
- checkBuildingsNeedPeasants W:1691-1728 (F055:285-318 (n) matches).
  - Count=0, then buildingIDs 1..maxBuildingsCount-1 in ascending order (1699-1725).
  - Queued if: logicalState==BLS_NORMAL, owner==player, currentlyNeededEmployeeCount>0 (pBVar3[0x65] = +0x19C, ST:695), type not BT_MERCENARYPOST/BT_BARRACKS (1706-1707).
  - buildingIsAccessible(b,0) is called and its result discarded (1709).
  - calculateCanPlayerUnitsNavigateToAreaFromArea(owner, area of the building entry tile, area of the campfire entry tile, 0) != 0 (1710-1716). Then append (1717-1721).
- sortBuildingIDsNeedPeasantsQueue W:1556-1601. Only if count>1 (1562). Bubble sort until no swap (1564-1598). Neighbour k (earlier) vs k+1 (later):
  - If later.idleTimerUnk < earlier.idleTimerUnk, swap (1575-1582).
  - Else if getBuildingPriority(type(later),burning) < getBuildingPriority(type(earlier),burning) and later.idleTimerUnk <= earlier.idleTimerUnk, swap (1584-1593).
  - Result: ascending idleTimerUnk, ties ascending priority index, still-tied entries keep ascending building-id order.
  - getBuildingPriority F051:925-943 (n): index of the type in DAT_BuildingPrioritiesWhenFire (player has a burning building, F052:632-644 (n)) or WhenNoFire, 30 if absent. Table contents are not in the files.
  - idleTimerUnk is written 4000 by the workers' DISAPPEAR handlers (e.g. W:9228-9229, 9682-9683). F055:498-506 (g): only for an owner with no human id and AI flag set (`currentPlayerFullIDArray==-1 && currentAIArray!=0`) it counts down 1 per tick. For all other owners it is reset to 0 every tick, so for them the order is by priority index and then building id.
- processBuildingIDsNeedPeasantsQueue W:1-112. Iterates the queue front to back (10-11, 107-109).
  - buildingTypeBasedEmployeeCount==1 (15): assignPeasantToBuilding(DAT_WorkerTypeForBuildingType[buildingType], b, player, 0) is called with no hasWorker check (16-20). Then assignWorkerToBuilding(b,unit,0) (23).
  - Multi-slot buildings, each slot only if hasWorker(b,slot)==0:
    - BT_QUARRY: 3 slots, all UT_QUARRYMASON (27-48).
    - BT_IRONMINE: slot 0 UT_MINER, slot 1 UT_TRANSPORTMINER (50-64).
    - BT_MILL: 3 slots of table[34]; BT_WATERPOT: 3 slots of table[70] (66-85).
    - BT_CHURCH: 2 slots of table[37] (86-100). BT_CATHEDRAL: 3 slots of table[38] (101-103).
    - Any other building with count != 1: nothing.
  - Blacksmith (BT 13) and Armorer (BT 15) workshops are covered only if their employee count is 1. That count and the table contents are data, not in the files.
  - The return value 0 (no peasant found) is never checked (23, 32, 38, 55, 75, 81, 91). The loop does not stop when peasants run out.
  - assignWorkerToBuilding F051:876-884 (n): workerID[idx]=unit, workerUID[idx]=units[unit].uid, units[unit].workerIndex=idx, units[unit].buildingID=b.
  - hasWorker F009:101-119 (n): FALSE if unit<=0, ULS_REMOVE, ULS_INVISIBLE, units[].buildingID != b, or uid != workerUID[slot].
- assignPeasantToBuilding W:2085-2127.
  - Chooses the first unit by ascending slot index with owner==player, unitType==UT_PEASANT, dying==0, logicalState==ULS_NORMAL and state not in {4, 5, 109, 106} (2096-2101). Distance plays no role.
  - Writes (2102-2119): workplaceBuildingID_1=b, workplaceBuildingUID=building.uid, targetX_2/Y_2=building entry for slot index+1 (entry then reset to angle 1), unitTypeToChangeInto=type, state_2=0, state=109, countdown=0, checkType=1, cachedState=0, isDisappearingUnk=1. Returns the slot, or 0 (2120, 2126).
  - State 109 is excluded, so one run never picks the same peasant twice.
- Type change:
  - Peasant state 109 handler W:2260-2332: countdown rises by 1 per call (clamped 0x1f). tracker+=1; <0x21 means return, so it proceeds on the 33rd call (2304-2308).
  - Then tracker=0, countdown=0, state=cachedState=0 (2309-2311). If checkType>0 and isDisappearingUnk!=0: logicalState=ULS_TRANSITIONING, countdown=0x20 (2326-2330).
  - updateUnits then calls changeUnitType(slot) (M:436-437). changeUnitType F036:117-156 (g): state=state_2 (0), logicalState=ULS_NORMAL, goToRallyPoint=1, substate=-1, setUnitValues(slot,unitTypeToChangeInto).
  - setUnitValues F035:3-87 (g) rewrites type, movementSpeed, maxHealth=health=BASE_HP[type], sprite, isSelectable_OR_matchTime=0 and others.
  - Neither function writes uid, owner, workplaceBuilding*, buildingID or targetX_2/Y_2. deleteUnit (zero-fills 0x490 bytes, F036:173-174) is not involved. So slot and uid are kept (inference from these two bodies).
  - New worker: state 0 with isDisappearingUnk=1 fades in for 33 calls, then goToRallyPoint!=0 sends it to state 4, which walks to targetX_2/Y_2 (the workshop entry).

B4. UpdatePeasant W:2128-2626
- Preamble 2131-2140: availablePeasantsOrHousedPeasants+=1 on every call (2134-2135), clearHiddenFlagAndUpdatePosition, calculatedOwnerPlayerIndex=fixedRng&7.
- 0 US_DETERMINE_NEXT_STATEUnk W:2141-2178: tribeID=0, availablePeasantsAtFire+=1.
  - isDisappearingUnk!=0 (new or returned peasant): count+=1, state=109, countdown=0x20, checkType=0xff (-1), cachedState=4 (2145-2152).
  - Else moveUnitAroundCampfire (2154-2156):
    - -1 means logicalState=ULS_REMOVE (2157-2160).
    - >0 means idInTribe=rank, setDestinationForUnit(targetX_2/Y_2), state=7 (2165-2172).
    - 0 means animationCycleNumber=0, state=8, substate=-1 (2174-2177).
- 4 US_RELOAD_WEAPONUnk W:2180-2192: count+=1, stateBasedSpeed=0. On arrival: isDisappearingUnk=0, animationCycleNumber=0, state=5.
- 5 US_AIM_WEAPONUnk W:2193-2235: seated=0, count+=1. Plays the arrival animation (lookup stripped), then animationCycleNumber=0, state=0, DAT_UnitHasBecomeIdle=1 (2198-2203, 2229-2234).
- 101 US_MOVE_TO_DESTINATION W:2236-2255: stateBasedSpeed 0, or -1 if moveInstructionSpeedDelayTracker>0x46 (70). On arrival state=cachedState. Nothing in these files sets 101 for a peasant.
- 108 W:2256-2259: stateBasedSpeed=0.
- 109 US_JESTER_ROAM_TO W:2260-2332. Fade, 33 calls (2304-2308).
  - count+=1 if cachedState==4 (2269-2272). count_2+=1 if checkType>0, isDisappearingUnk!=0 and the target type is a military, siege, engineer or Arab type (2273-2302).
  - End: state=cachedState (2311).
    - checkType<0 (fade-in): if isDisappearingUnk!=0, prepareCampgroundCoords and setDestinationForUnit(DAT_TempXOffset,DAT_TempYOffset) (2313-2321).
    - checkType>0 (fade-out): ULS_TRANSITIONING as in B3.
- 110 US_DISAPPEAR W:2333-2346: countdown+1 clamp 0x20, tracker+=1; <0x21 means return, else ULS_REMOVE (33 calls).
- 111 W:2347-2363, 113 W:2364-2373: death animation, then state=110.
- Default W:2374-2625: result r=checkIfCitizenUnitIsAliveBasedOnState, s=high part of the return value.
  - r!=0: wait for the animation, then state=110 (2376-2388).
  - s==7 (2390-2419) and s==8 (2420-2625) match the states this function sets itself (US_LOOK_AROUNDUnk 7 at 2171, US_STAND_UPUnk 8 at 2176). So s is probably the unit's state (inference; F029:1146-1151 (n) returns only a bool).
  - State 7 path: counters idlePeasantsCount+=1, availablePeasantsAtFire+=1, campground.field220_0x272+=1. moveUnitAroundCampfire (-1 means ULS_REMOVE). Re-issues setDestinationForUnit if getDestination2EqualsGivenCoordinates(...) is TRUE (2403-2412). On arrival goes to state 8 (2414-2418).
  - State 8 path: counters +=1 (2424-2429). substate==-1 becomes 0x66. Dispatch on substate 0x65-0x78 (campfire idle animations, 2430-2549). When the animation ends:
    - animationCycleNumber=0, DAT_UnitHasBecomeIdle=0 (2550-2551).
    - If workplaceBuildingUID != campground.uid, or idInTribe != availablePeasantsOrHousedPeasants: state=0 (2552-2559). This is the re-pick of the sit spot.
    - Next substate chosen by campground.field221_0x274 (1-6) (2560-2617).
    - If PathConnectionLayer[units[].tile]==0: state=110, countdown=0, tracker=0 (2618-2624).

B5. moveUnitAroundCampfire H:3773-3803
- campfire = playerData[owner].campground.id (3779). If id>0, building owner==unit owner and type==BT_CAMPGROUND (3780-3782):
  - It sets workplaceBuildingUID/ID_1 to the campground (3783-3785).
  - determinePeasantSitPosition(campfire, availablePeasants-1) (3786-3787). The argument is the running peasant count of this tick, so the spot index is the peasant's rank in unit order.
  - targetX_2/Y_2=spot, field41_0x56=orientation (3788-3794). Returns 0 if already there, else 1 (3795-3799). Returns -1 otherwise (3802).

B6. Worker turned back or despawned
- Turned back to peasant (M:489-519, outside the assigned files).
  - Only for unit types with DAT_COMPUTER_CONTROLLED[type]!=0 (489-490).
  - Case a: the workplace uid still matches and buildings[].sleeping!=false (492-494).
  - Case b: the workplace uid no longer matches (507).
  - Both cases, with movementRelated>7 (496, 510): makeUnitStopWalking..., logicalState=ULS_TRANSITIONING, unitTypeToChangeInto=UT_PEASANT, state_2=0, workplaceBuildingID_1=0, clearHiddenFlagAndUpdatePosition.
  - commitUnitLocation sets movementRelated=8 (F036:189 (n)).
  - A sleeping building also gets need 0 (F051:897-899 (n)).
  - The peasant then re-enters state 0 and walks to the fire (B4).
- Removed (ULS_REMOVE) inside the two workers: Blacksmith W:9012/9365-9367 (workshop entry unreachable) and W:9226 (end of DISAPPEAR); Armorer W:9466/9794-9796, 9659, 9680, 9689, 9698.
- despawnPeasantOrWorker W:1966-2084 (typed F115:1097-1221 (g)).
  - Pass 1 (1971-1988): first unit by slot index with ULS_NORMAL, dying==0, owner==player, unitType==UT_PEASANT, no state check. Gets clearHiddenFlagAndUpdatePosition, makeUnitStopWalking..., state=110, buildingID=0, tracker=0; return (1978-1983).
  - Pass 2 only if no peasant (1989-2082). Conditions: ULS_NORMAL, dying==0, owner, isSelectable_OR_matchTime==0, field64_0x90==0, isStalked==0 (1994-1996). Highest priority number wins, first one on ties (2066-2069), same DISAPPEAR treatment (2075-2080).
  - Priorities (switch 1997-2065, names from F115:1135-1202): Dairy 1, Apple 2, Hunter 3, Wheat 4, Miller 5, Baker 6, Woodcutter 7, QuarryMason 8, QuarryWorker 9, TransportMiner 10, Miner 11, Pitchman 12, Hops 14, Fletcher 15, Poleturner 16, Smith 17, Armorer 18, Tanner 19, Brewer 20, Innkeeper 21, Priest 22, Healer 23. Other types are skipped.
  - buildingID=0 makes hasWorker FALSE at once (F009:115-116 (n)). The building is re-queued at the next 200-tick run.
  - A worker in state 110 writes idleTimerUnk=4000 on its workplace (Blacksmith 9228-9229, Armorer 9682-9683).

============================================================
OPEN POINTS / UNCLEAR LINES
============================================================
1. Data tables not in the files: DAT_WorkerTypeForBuildingType contents, DAT_BuildingPrioritiesWhenNoFire/WhenFire contents (ST: struktur_Building.txt:275-277), buildingTypeBasedEmployeeCount for BT 13/15, and DAT_COMPUTER_CONTROLLED (M:489). So I could not say whether the Blacksmith is queued before the Armorer, or that BT 13/15 map to UT_SMITH/UT_ARMORER. Both are presumed only.
2. High part of checkIfCitizenUnitIsAliveBasedOnState (W:2374-2375, 9667): I read it as the unit's state (inference). The reimplementation returns only a bool (F029:1150).
3. Stripped graphics lines hide animation-table timers: workshop phase lengths (state 5), idle animation (state 9), death animations, peasant substate animations.
4. Nobody found who calls despawnPeasantOrWorker. Pattern `despawnPeasantOrWorker\s*\(` in data\research *.c and *.txt found only the definition (F115:1099). When it triggers is unknown. The checklist note at auge_plan\Checkliste_Auge.md:232 ("Bevölkerung bei null freien Bauern verringern") is a plan note, not code.
5. W:2403-2406: getDestination2EqualsGivenCoordinates is used to decide re-issuing the destination. Its body was not read, so the intended polarity is unclear.
6. buildingIsAccessible(b,0) result is discarded at W:1709 and F055:299. Any side effect (refreshing the entry coordinates?) is unverified.
7. assignPeasantToBuilding does not exclude state 110 (W:2099-2101). A peasant already being despawned could be picked. This is a literal reading, not tested.
8. Who sets state 101 for a peasant, and what `sleeping` means in the game (F051:948 updateAllBuildingsSnoozedState exists, body not read): not found.
9. GM_SOLITARY vs GM_SKIRMISH_SINGLE_PLAYER: F117:1030-1031 treats them as different modes. The workers test only `!= GM_SOLITARY`, so skirmish gets movementSpeed=2 and the +50 boost. Their numeric values are not in the files.
10. Whether a SamurAI-controlled slot counts as AI in the idleTimerUnk logic (F055:499-500) was not determined.
11. Evidence quality: (n) bodies are reimplementations. That covers assignWorkerToBuilding, hasWorker, getBuildingPriority, getArmoryWithSpaceLeft, addResourceToStockpile, updateNeededEmployeeCount, checkIfCitizenUnitIsAliveBasedOnState and playerHasBurningBuilding. I did not compare them to the original binary.
12. Not searched: the Ghidra project itself, and the jsonl/json/md summaries (only one hit in Checkliste_Auge.md was looked at).