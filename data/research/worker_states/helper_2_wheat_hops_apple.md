Everything below is read from the code. I tag inferences "(inference)" and anything from outside the two named files "(supp)". I did not run or change anything.

====================================================================
SOURCES AND CONVENTIONS
====================================================================
Base folder B = C:\Users\danie\Desktop\Games\Stronghold_Crusader\Stronghold Crusader Modding\Tools\Selfaware-AI\data\research

- W = B\worker_states\workers_logic.c. Farmers: UpdateWheatFarmer 5722-6185, UpdateHopsFarmer 6186-6576, UpdateAppleFarmer 6577-6924.
- H = B\worker_states\helpers_logic.c.
- U = B\worker_states\decompiled_workers.c. It holds the same three farmers unstripped (wheat 6861-7416, hops 7419-7884, apple 7887-8305). I read all three fully to see what the stripped lines were. They are only animation-table lookups, gfx numbers, facing calls and sound calls. I found no game logic in them.
- M = B\worker_states\move_logic.c (updateUnits @00579300).
- S29, S31, S50, S53, S54, S90, S160 = B\funktionswissen\eingang\spiel_0NN.txt. These are supplementary dumps, labelled "nachgebaut" (reconstructed source) or "ghidra". I used them only for functions the farmers call.
- ST = B\struktur_Unit.txt, B\struktur_Building.txt, B\strukturen_kern.txt (field offsets).
- H also holds copies of the farmers (H:4762-5225 wheat, H:5226-5616 hops). They have the same length as in W, and four spot-checked lines sit at identical offsets. I did not diff them fully.
- Enum names come from enum_einheitenzustaende.txt.
  - States 2, 3, 10 and 0x6c (108) have no enum name in the code or in the enum file.
  - Values for DNE_*, RT_* and GM_SOLITARY are not in any file I found.
  - The code writes the number 2 and DNE_DESTINATION_NEEDED for the same purpose (W:5736 vs W:5974), so 2 = DNE_DESTINATION_NEEDED (inference).

====================================================================
SHARED MECHANICS (all three farmers)
====================================================================
- **Call model.**
  - updateUnits calls the unit-type function once per unit per pass (decompiled_move.c:571-575, "Update unit state").
  - M:479 sets DAT_UnitHasBecomeIdle = 0 just before. So "DAT_UnitHasBecomeIdle != 0" in a handler means the animation table returned an entry < 1 (end marker) during this call.
  - "Call" below = one handler call. The real-time length of a pass is not in the files.
- **animationCycleNumber.**
  - It rises by 1 whenever animationSpeed + animationLeapTicksTotal < animationTicker, and wraps to 0 above 999 (decompiled_move.c:478-490).
  - animationSpeed = 2 is set only in the idle branches (U:6909, 7467, 7958). I found no other assignment in the three functions, so frame length in other states is not proven.
- **Every call:** field171_0x300 = 1 (W:5727, 6191, 6583). SetRestingForUnit uses it as the state to return to after a rest.
- **Work counter.** IncrementAndOptionalUpdateAVValueRelated(slot, FALSE) (H:4041-4081) adds 1 to one of four per-cycle counters.
  - The counters are workTimer and workRelatedA/B/C at +744..+756, picked by "working" at +764 (ST struktur_Unit.txt:257-264).
  - With TRUE it sets av to the mean of the non-zero counters, advances working (0..3) and zeroes the new slot.
  - The TRUE call ends a work round: W:6159 (wheat), W:6506 (hops), W:6857 (apple).
- **Break check.**
  - ConsiderTakingABreakUnk (H:4181-4186) calls ConsiderHavingABreakNowUnk(slot, current state) (H:4082-4104).
  - It only acts when destinationNeeded == DNE_DESTINATION_NEEDED.
  - If the owner's fearFactorProductivityUnk is below 100 and av is above 100: target = (100 - fear) * av / 100.
    - If banked < target: cachedState = current state, idle = banked, state = 121, return TRUE.
    - Otherwise banked is reduced by target.
  - State 121 runs SetRestingForUnit (H:4187-4235). It walks to a random positive-fear-factor building. On arrival:
    - if idle > target, state = cachedState and destinationNeeded = 2;
    - otherwise state = field171_0x300 (1) with field170_0x2fe = 1.
  - With field170_0x2fe == 1, SetStateToFreetimeWalking (H:4105-4123), called from the idle state, sends the unit back to 121 each time an idle animation ends.
- **ComputeGoodsProduced(unit, count, boost)** (H:4124-4148).
  - f = owner's fearFactorProductivityUnk; if f < 101, f = 100. If mode != GM_SOLITARY and boost, f += 50.
  - x = (f-100)*count + productivityMod100. The result is x/100 + count, and productivityMod100 = x % 100.
  - My arithmetic, assuming mod starts at 0 and f <= 100: no boost gives exactly count. Non-solitary with boost gives count 2 -> 3 every time, and count 3 -> 4, 5, 4, 5...
- **hasUnitReachedDestination** (H:4149-4160) is TRUE iff tunnelerFinishedDigging == 0 and (climbDataID == 0 or destinationX_2Unk/Y_2Unk equal x/y). The field name looks unrelated to walking, so I read it as a "still walking" flag (inference).
- **targetX_2/targetY_2.**
  - None of the three farmer functions writes them, and none calls setWorkplaceBuildingEntryAsTarget.
  - The only writer I found that applies to a worker assignment is assignPeasantToBuilding (W:2107-2111). It copies the building's buildingEntryX/Y. I did not trace later rewrites.
- **Store helpers (supp).**
  - getBuildingThatCanStoreThisResource(resource, 1, owner) (S54:1064-1102) returns a building id or 0. For stockpile-type storage it takes a stockpile already holding that resource below its limit, else an empty one. For granary-type storage it takes a granary with total < 250 that is accessible.
  - Which storage type holds wheat, hops or apples comes from a data array that is not in the files.
  - canBuildingStoreTheAmount(b, res, cap) (S50:122-136) returns 0 if the building holds any other resource or already holds >= cap. Otherwise it returns cap minus stored.
  - addResourceToStockpile(b, uid, res, n, cap, 1) (S53:724-759) returns FALSE on uid mismatch or if the total would exceed cap. The last argument, recomputeResources, is 1 everywhere here.
  - buildingIsAccessible(id, 1) returns 0 for id <= 0 (S54:778-780). I did not read its remaining checks to the end.
- **Default and death branch** (identical in all three; wheat W:6039-6097, hops W:6514-6571, apple W:6865-6920).
  - 121 calls SetRestingForUnit.
  - 0x6c (108) sets stateBasedSpeed = 0 and returns. Nothing in these three functions sets it.
  - 111 (US_DEATH_01) plays the death animation (table ANIM_Worker_Shared1). At the end marker it sets state 110 (US_DISAPPEAR) and the flag.
  - Any other state calls checkIfCitizenUnitIsAliveBasedOnState.
    - The reconstructed version returns TRUE for states 111..116 (S29:1146-1151).
    - If it returns 0 and the second return word is not 0x6e (110): wheat and hops set state 1, apple sets state 0, then makeUnitStopWalkingByClearingPathProgressState. The 0x6e test reads the upper word of an undefined6 return, which I take to be the unit state (inference).
    - If it returns 0 and the word is 0x6e (US_DISAPPEAR):
      - disappearFadeAlphaCountdown +1, capped at 32 (0x20);
      - updateTickTracker +1; above 32 sets logicalState = ULS_REMOVE;
      - the workplace's idleTimerUnk is set to 4000 (wheat W:6065-6080, hops W:6540-6556, apple W:6890-6906).
    - If it returns TRUE (death states 112..116), the death animation runs and ends in 110 (anim base 0x570; wheat W:6083-6091).
  - M:480-488 forces a dying unit into state 111 unless it is already in 111..117.

====================================================================
1. UpdateWheatFarmer (W:5722-6185)
====================================================================
Setup (W:5725-5728): farm = workplaceBuildingID_1, field171_0x300 = 1, then dispatch on state.generic.

Farm job codes become unit states directly. The unit state is set from the farm's wheatGrowStateRelated (W:5777-5778, 5977, 6164). So unit states 3, 5, 6 and 8 are the farm job codes.

Field tile (the search function sets farmerDestinationTile; see section 4):
  - walk target = (tile minus its row offset, row of tile) (W:5779-5787).
  - TAIL (W:6178-6184, reached after states 1, 4, 7 and 10 choose a tile):
    - changeDestinationByAmount(units, slot, 1) shortens the planned path by 1 step (supp S31:552-605, remainder after line 605 not read), so the unit stops one step before the tile (inference).
    - Then destinationTilePosition = targetedBuildingTile = farmerDestinationTile (W:6182-6183), so tile writes address the field tile.
  - State 5 skips the shortening: its jump to LAB_00552672 (W:5913) bypasses the changeDestinationByAmount call.

STATE 0 US_DETERMINE_NEXT_STATEUnk (W:5729-5747)
  does: waits and picks no work.
  exits: goToRallyPoint != 0 -> goToRallyPoint = 0, state 2, destinationNeeded = 2 (W:5734-5737). Otherwise it stays in 0.
  timers: if isDisappearingUnk != 0, disappearFadeAlphaCountdown drops by 1 per call. Below 0 (signed byte) it becomes 0 and isDisappearingUnk = 0 (W:5739-5746). The start value is set elsewhere.
  resources: none. walking: none. break: none.

STATE 1 US_IDLEUnk (W:5748-5792, TAIL 6178)
  does: idle animation. When it ends, it looks for a field job.
  timers: no counter. The poll interval is one idle-animation cycle (tables field252/field253 by substate, contents not in the files). End = entry < 1 (W:5751-5765).
  flow:
    - SetStateToFreetimeWalking(slot, ended, 0) returned != 0, or the animation has not ended: return (W:5766-5769). This is the break route into 121.
    - animationCycleNumber = 0 (W:5770).
    - isFarmTileReadyForWheatStageChange(farm) == 0: stay in 1 (W:5771-5776).
    - Otherwise state = farm state and walk to the tile (W:5777-5787). If setDestinationForUnit returns FALSE: state 1, return (W:5788-5791). On success, TAIL.

STATE 2 (literal 2) (W:5794-5820): walk to the workplace
  - work counter +1 (W:5795).
  - If destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET (W:5796):
    - break check ConsiderTakingABreakUnk; if TRUE, return (the unit is now in 121) (W:5797-5800);
    - setDestinationForUnit(slot, targetX_2, targetY_2, 0) (W:5801-5803). If FALSE: state 110 (US_DISAPPEAR), updateTickTracker = 0, return (W:5805-5808);
    - destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET (W:5810).
  - animationCycleNumber = 0 (W:5813). Reached -> state 1 (W:5814-5819).
  timers: none. resources: none.

STATE 3 (literal 3) (W:5821-5840): walk to the tile for hoeing
  - work counter +1.
  - Reached: animationCycleNumber = 0, state 4, DAT_UnitHasBecomeIdle = 0, face the tile (stripped) (W:5829-5837).
  walking: the destination was set when the state was entered. timers, break, resources: none.

STATE 4 US_RELOAD_WEAPONUnk (W:5841-5882): hoe animation
  timers:
    - animationCycleNumber == 8 -> DamageLayer[destinationTilePosition] = 1 (W:5852-5855).
    - animationCycleNumber == 4 -> sound only (W:5856-5858; U:7040-7045 shows FX_HOE).
    - The counter starts at 0 (W:5829). End = table field254 entry < 1 (W:5846-5849); return while the flag is 0 (W:5859-5861).
  exit after the end:
    - isFarmTileReady false, or farm state != 3 -> state 2, destinationNeeded = 2, animationCycleNumber = 0 (W:5862-5870).
    - Otherwise state 3, walk to the next hoe tile (return value not checked), then TAIL (W:5872-5881).
  resources: none. break: none.

STATE 5 US_AIM_WEAPONUnk (W:5884-5914): walk onto the tile to sow
  - Each call: work counter +1, substate = 0, animationCycleNumber = 0 (W:5885-5888).
  - On arrival: DamageLayer[destinationTilePosition] = 2 (W:5893).
  - Then isFarmTileReady(farm) is called (W:5894):
    - false, or farm state != 5 -> state 2, destinationNeeded = 2 (W:5898-5903);
    - else walk to the next tile (result not checked) and jump to LAB_00552672. The state stays 5 (W:5904-5913).
  timers: none. resources: none. break: none.

STATE 6 US_FIRE_WEAPONUnk (W:5915-5937): walk to a ripe tile
  - On arrival: animationCycleNumber = 0, state 7, DAT_UnitHasBecomeIdle = 0, face the tile (W:5924-5932).
  - The sound at W:5935 is FX_HARVEST (U:7132-7134).
  timers, resources, break: none.

STATE 7 US_LOOK_AROUNDUnk (W:5938-5987): cut animation
  timers:
    - animationCycleNumber == 1 and signed DamageLayer[tile] < 120 (0x78) (W:5949-5951) -> resourcesGatheredCount +1.
    - If resourcesGatheredCount < 3: tile = 120 (0x78). Otherwise resourcesGatheredCount = 0 and tile = 121 (0x79) (W:5952-5962). So the 3rd cut tile becomes a sheaf tile.
    - The end marker is table field255 entry < 1 (W:5942-5948). Return while the flag is 0 (W:5964).
  exit:
    - isFarmTileReady false, or farm state not 6 and not 8 -> state 2, destinationNeeded = DNE_DESTINATION_NEEDED (W:5967-5976).
    - Otherwise state = farm state (6 or 8) and walk to farmerDestinationTile (return value not checked), then TAIL (W:5977-5986).
  resources: none. break: none.

STATE 8 US_STAND_UPUnk (W:5989-6000): walk to a sheaf tile
  - Work counter +1.
  - On arrival: state 9, animationCycleNumber = 0, DamageLayer[destinationTilePosition] = 120 (0x78) (W:5995-5998).
  timers, break: none.

STATE 9 US_STAND_UPUnk|US_IDLEUnk = 9 (W:6001-6037): carry pause, then find a store
  timers: updateTickTracker +1 per call. Below 11 (0xb) it returns (W:6003-6007). So it acts on the 11th call. It is reset to 0 at W:6008, but not on entry from state 8 (inference: it is 0 in normal flow).
  does:
    - store = getBuildingThatCanStoreThisResource(RT_WHEAT, 1, owner) (W:6009-6011).
    - No store and owner == local player -> PlayStockpileIsFullWarning() (W:6012-6016).
    - Store not accessible -> return, stay in 9 and retry after 11 more calls (W:6017-6021).
  walking: setDestinationForUnit(slot, store buildingEntryX, buildingEntryY, 0). FALSE -> return, stay (W:6022-6029).
  on success (W:6030-6035): targetID = store id, targetUID = store uid, state 10, resourceToDeposit = ComputeGoodsProduced(slot, 2, FALSE). That is base 2, no boost.

STATE 10 (literal 10) (W:6099-6175): deposit
  - Work counter +1.
  timers: updateTickTracker +1 per call; below 5 -> return (W:6100-6104). Then hasUnitReachedDestination is required (W:6105-6108). The tracker is reset to 0 at W:6109. So there is one deposit step per at least 5 calls, after arrival.
  does:
    - If canBuildingStoreTheAmount(target, RT_WHEAT, 0x20) == 0 (W:6110-6113):
      - look for another store (W:6115-6119);
      - not accessible -> resourceToDeposit = 0 (the rest of the load is dropped) (W:6121-6123);
      - else retarget (id and uid) and walk to that store's entry. If FALSE, resourceToDeposit = 0 (W:6124-6135).
    - Otherwise addResourceToStockpile(target id, target uid, RT_WHEAT, 1, 0x20 = 32, 1) (W:6138-6141). It goes into the STORE, never the farm. Then resourceToDeposit -1 (W:6143-6144). The sound is FX_STOCK_WHEAT (U:7374-7376).
  exit:
    - resourceToDeposit > 0 -> stay (W:6147-6149).
    - Otherwise farm = workplaceBuildingID_1 and isFarmTileReady (W:6150-6153):
      - not ready, or farm state not 6/8, or setDestinationForUnit FALSE -> LAB_00552d9d: work counter TRUE (updates av), state 2, destinationNeeded = DNE_DESTINATION_NEEDED (W:6157-6162, 6174);
      - else state = 6 or 8, walk to the tile, then TAIL (W:6164-6173).
  So hoeing (3) and sowing (5) never start directly after a delivery. Only the idle state starts them.

STATES 121 / 108 / 111 / default: see SHARED, at W:6039-6097.

SET but with no own block: US_DISAPPEAR (110), set at W:5806 (cannot path to workplace) and W:6051, 6086, 6096 (death end). It is handled only by the default branch.

Break checks in this farmer:
  - ConsiderTakingABreakUnk in state 2 only (W:5797).
  - SetStateToFreetimeWalking in state 1 (W:5766).

====================================================================
2. UpdateHopsFarmer (W:6186-6576)
====================================================================
Setup (W:6189-6192): farm = workplaceBuildingID_1 (iVar10), field171_0x300 = 1.

Differences from the wheat farmer:
  - The tile search is setNewOnFarmDestination(farm).
  - The unit walks to the tile plus (hopFarmerDestinationOffsetX/Y), i.e. a connected neighbour tile, not the tile itself. Offsets are written by the search; see section 4.
  - There is no changeDestinationByAmount tail. After each walk the code does LAB_00553594: destinationTilePosition = targetedBuildingTile = farmerDestinationTile (W:6251-6257).
  - Farm job codes are only 3 and 5.
  - There are no states 9 and 10 (they fall into the default branch -> state 1). Hops use 6 -> 7 -> 8.

STATE 0 US_DETERMINE_NEXT_STATEUnk (W:6193-6211)
  - Same as wheat state 0: rally -> state 2, destinationNeeded = 2 (W:6195-6199); fade counter (W:6202-6209).
  - With goToRallyPoint == 0 and isDisappearingUnk == 0 nothing happens.

STATE 1 US_IDLEUnk (W:6212-6260)
  - Idle table field256/field257 by substate. Ended -> DAT_UnitHasBecomeIdle = 1 (W:6215-6225).
  - SetStateToFreetimeWalking(slot, flag, 0) == 0 and flag set (W:6228-6229):
    - animationCycleNumber = 0;
    - setNewOnFarmDestination(farm) != 0 -> state = farm state (3 or 5), setDestinationForUnit(slot, tileX + offX, tileY + offY, 0) (W:6234-6246). FALSE -> state 1, return (W:6247-6250). On success LAB_00553594.
    - It returns 0 -> stay in 1.

STATE 2 (literal 2) (W:6261-6285): identical to wheat state 2.
  - Break check at W:6264.
  - setDestinationForUnit(targetX_2, targetY_2) at W:6268-6270. FALSE -> state 110, updateTickTracker = 0 (W:6273-6274).
  - Reached -> state 1 (W:6280-6283).

STATE 3 (literal 3) (W:6286-6299): walk to the plant spot
  - Work counter +1; substate = 0; animationCycleNumber = 0 (W:6287-6290).
  - Reached -> state 4, face the tile (W:6293, LAB_00553414).
  timers, break: none.

STATE 4 US_RELOAD_WEAPONUnk (W:6301-6342): planting animation
  - End marker is table field258 entry < 1 (W:6305-6314). Otherwise return.
  - Then: DamageLayer[targetedBuildingTile] = 2 (W:6315).
  - setNewOnFarmDestination(farm) (W:6316):
    - found and farm state == 3 -> walk to the next tile + offsets (result not checked), destinationTilePosition = targetedBuildingTile = tile, state 3, resourceToDeposit = 0 (W:6319-6337);
    - otherwise state 2, destinationNeeded = 2 (W:6339-6341).
  timers: none beyond the animation end. resources: none. break: none.

STATE 5 US_AIM_WEAPONUnk (W:6343-6353): walk to a ripe tile
  - On arrival: animationCycleNumber = 0, flag = 0, state 6 (US_FIRE_WEAPONUnk), face the tile (W:6347-6351).
  timers, break: none.

STATE 6 US_FIRE_WEAPONUnk (W:6355-6397): picking animation
  - End marker is table field259 entry < 1 (W:6359-6368).
  - Then: animationCycleNumber = 0; resourceToDeposit +1; DamageLayer[targetedBuildingTile] = 80 (0x50) (W:6369-6372).
  - setNewOnFarmDestination(farm) is called (W:6373). Then:
    - resourceToDeposit > 5 (the 6th pick) -> state 7 (US_LOOK_AROUNDUnk) (W:6375-6378);
    - no tile, or farm state != 5 -> state 2, destinationNeeded = DNE_DESTINATION_NEEDED (W:6379-6384);
    - else state 5, walk to the next tile + offsets (result not checked), LAB_00553594 (W:6385-6396).
  Here resourceToDeposit is used as the pick counter.

STATE 7 US_LOOK_AROUNDUnk (W:6398-6437): find a store
  timers: updateTickTracker +1 per call; the search runs when it exceeds 10 (W:6400-6402), then the tracker is reset to 0 (W:6403). It acts on the 11th call. This state has no work-counter call.
  does:
    - store = getBuildingThatCanStoreThisResource(RT_HOPS, 1, owner). No store and owner == local player -> PlayStockpileIsFullWarning() (W:6404-6411).
    - Accessible and setDestinationForUnit(store buildingEntryX/Y, 0) succeeds (W:6412-6419):
      - targetID and targetUID are set;
      - state 8 (US_STAND_UPUnk);
      - resourceToDeposit = ComputeGoodsProduced(slot, base, TRUE), where base = 1 if currentGameMode == GM_SOLITARY, else 2 (W:6421-6433).
    - Otherwise it stays in 7 and retries after 11 more calls.
  The pick counter in resourceToDeposit is overwritten here. The 6 picks only decide when to go to the store.

STATE 8 US_STAND_UPUnk (W:6438-6512): deposit
  - Work counter +1.
  timers: updateTickTracker +1 per call; acts when it is above 4 (at least 5) and hasUnitReachedDestination (W:6440-6444). Reset to 0 at W:6445.
  does:
    - canBuildingStoreTheAmount(target, RT_HOPS, 0x10) == 0 (W:6446-6449) -> find another store (W:6451-6455); not accessible -> resourceToDeposit = 0; else retarget and walk to its entry, FALSE -> resourceToDeposit = 0 (W:6456-6471).
    - Otherwise addResourceToStockpile(target id, target uid, RT_HOPS, 1, 0x10 = 16, 1) into the store (W:6474-6477). Then resourceToDeposit -1 (W:6479-6480). The sound is FX_STOCK_HOPS (U:7770-7772).
  exit when resourceToDeposit < 1 (W:6483):
    - setNewOnFarmDestination(farm) != 0 and farm state == 5 -> state 5, walk to the next tile + offsets. If that succeeds, LAB_00553594 (W:6484-6503).
    - Otherwise: work counter TRUE (updates av), state 2, destinationNeeded = DNE_DESTINATION_NEEDED (W:6505-6509).
  After a delivery the farmer returns directly only to picking (5), never to planting (3).

STATES 121 / 108 / 111 / default: see SHARED (W:6514-6571). States 9 and 10 land in default -> state 1.

SET but with no own block: US_DISAPPEAR (110), set at W:6273 (cannot path to workplace) and W:6526, 6561, 6569.

Break checks in this farmer:
  - ConsiderTakingABreakUnk in state 2 only (W:6264).
  - SetStateToFreetimeWalking in state 1 (W:6228).

====================================================================
3. UpdateAppleFarmer (W:6577-6924)
====================================================================
Setup (W:6580-6584): slot, iVar10 = slot * 0x490 (unit struct size), sVar4 = workplaceBuildingID_1, field171_0x300 = 1.

This farmer does not use farm tiles. It uses landscape trees: Map::LandscapeState::selectClosestTree(x, y, k).
  - Supp: the dump at S90:1081-1127 is labelled selectClosestTree but its body is selectClosestAppleTree. It picks the closest tree with state == 2, treeType == TT_APPLEUnk and stage == 3, but only if the distance is below 30.
  - It sets LandscapeState.x/y to the tree position shifted by k: 0 -> x-2, 1 -> y+2, 2 -> x+2, 3 -> y-2. It returns the tree id, or 0.

Writes to workers[]: the farmer registers itself with buildings[workplace].workers[workerIndex] = slot (W:6590-6591 in state 0, W:6631-6632 in state 1).

The farmer never writes a tree record. Its only trees[] accesses are the two reads of .stage at W:6652 and W:6664.

Raw-offset writes, resolved with ST struktur_Unit.txt (manningEngineerRef is +788):
  - "-100" = +688 = animationCycleNumber (W:6748, 6775).
  - "-0x54" = +704 = state (W:6751, 6778).

STATE 0 US_DETERMINE_NEXT_STATEUnk (W:6585-6626)
  - resourcesGatheredCount = 0 (W:6588). Registers in workers[] (W:6590-6591).
  - If isDisappearingUnk != 0: fade counter (W:6617-6625), same as the others.
  - Otherwise:
    - goToRallyPoint != 0 -> goToRallyPoint = 0, then LAB_00553b7c: state 5, destinationNeeded = 2 (W:6593-6598).
    - Else tree = selectClosestTree(unit x, y, 0) (W:6600-6602). No tree -> state 1 (W:6604-6607).
    - Tree found -> state 2, workplaceBuildingTilePosition = tree id (the field is reused as the tree id), setDestinationForUnit(slot, LandscapeState.x, LandscapeState.y, 0). FALSE -> state 1 (W:6608-6615).

STATE 1 US_IDLEUnk (W:6627-6646)
  - Idle table DAT_AnimationAppleFarm (U:7962-7963). Registers in workers[] (W:6631-6632).
  - Animation ended and SetStateToFreetimeWalking == 0 -> animationCycleNumber = 0, state 0, return (W:6640-6645). So it re-polls for a ripe tree once per idle cycle.

STATE 2 (literal 2) (W:6647-6658): walk to the tree
  - Work counter +1; animationCycleNumber = 0 (W:6648-6649).
  - Reached: if tree.stage != 3 -> LAB_00553b7c (state 5, destinationNeeded = 2). Otherwise state 3 (W:6650-6656).
  break: none.

STATE 8 US_STAND_UPUnk (W:6659-6672): walk to the next tree after a pick
  - Work counter +1; animationCycleNumber = 0.
  - Reached: if tree.stage != 3 -> state 4 (US_RELOAD_WEAPONUnk), destinationNeeded = 2. Otherwise state 3 (W:6663-6670).
  - The comment at U:7998 reads "Gathering apples", but the code only walks and re-checks the stage.

STATE 3 (literal 3) (W:6674-6736): picking animation
  - Work counter +1 (W:6675).
  - End marker is table field261 entry < 1 (W:6676-6686). Otherwise return.
  - Then: animationCycleNumber = 0; resourcesGatheredCount +1 (W:6687-6690).
  timers: resourcesGatheredCount < 4 (W:6691), i.e. four picks per tour (counts 1..4).
  does:
    - Count < 4: tree = selectClosestTree(x, y, count) with count = 1, 2 or 3 (W:6692-6694). Found -> state 8, workplaceBuildingTilePosition = tree, setDestinationForUnit(LandscapeState.x, .y) (result not checked), return (W:6696-6701).
    - Count >= 4: updateTickTracker = 0 (W:6705). store = getBuildingThatCanStoreThisResource(RT_APPLE, 1, owner). No store and owner == local player -> WarnIfPlayersGranaryIsFull() (W:6706-6712).
    - If the store is accessible, set targetID and targetUID and walk to its entry (W:6713-6721). On success LAB_00554170 (W:6724-6728):
      - state 7 (US_LOOK_AROUNDUnk);
      - resourceToDeposit = ComputeGoodsProduced(slot, 3, TRUE), i.e. base 3 with boost.
    - Every other outcome (no further tree, or no store): state 4 (US_RELOAD_WEAPONUnk), destinationNeeded = DNE_DESTINATION_NEEDED (W:6732-6735).
  The amount is not tied to resourcesGatheredCount.

STATE 4 US_RELOAD_WEAPONUnk (W:6737-6754): walk home without a break check
  - Work counter +1.
  - If destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET: setDestinationForUnit(slot, targetX_2, targetY_2, 0) (result not checked), destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET (W:6739-6746).
  - animationCycleNumber = 0 (raw write, W:6748).
  - Reached -> state 6 (raw write, W:6751).

STATE 5 US_AIM_WEAPONUnk (W:6755-6781): walk to the workplace
  - Work counter +1.
  - If destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET:
    - break check ConsiderTakingABreakUnk; if TRUE, return (W:6758-6761);
    - setDestinationForUnit(targetX_2, targetY_2, 0). FALSE -> state 110, updateTickTracker = 0 (W:6762-6770);
    - destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET (W:6772).
  - animationCycleNumber = 0 (W:6775). Reached -> state 0 (raw write, W:6778).
  - This is the only break check in this farmer.

STATE 6 US_FIRE_WEAPONUnk (W:6782-6808): wait at the workplace for a granary
  timers: updateTickTracker +1 per call; acts above 10 (the 11th call) (W:6784-6786). Reset to 0 at W:6787.
  does:
    - store = getBuildingThatCanStoreThisResource(RT_APPLE, 1, owner). No store and owner == local player -> WarnIfPlayersGranaryIsFull() (W:6788-6794).
    - Accessible and the walk to its entry succeeds -> targetID and targetUID set, then LAB_00554170: state 7 and resourceToDeposit = ComputeGoodsProduced(slot, 3, TRUE) (W:6795-6805).
    - Otherwise it stays and retries after 11 more calls.
  There is no work-counter call in this state.

STATE 7 US_LOOK_AROUNDUnk (W:6809-6863): deposit
  - Work counter +1.
  timers: updateTickTracker +1 per call; acts above 4 (at least 5) and hasUnitReachedDestination (W:6811-6815). Reset to 0 at W:6816.
  does:
    - getResourceCountThatCanBeDeposited(target, 0xd, 0xfa) == 0 (W:6817-6818). Supp S160:421-430: it compares the building's currentNumberOfResource to 250. The resource argument is unused in that version.
      - Full: find another store (W:6820-6823); not accessible -> resourceToDeposit = 0; else retarget and walk to its entry, FALSE -> resourceToDeposit = 0 (W:6824-6840).
    - Otherwise addResourceToStockpile(target id, target uid, RT_APPLE, 1, 0xfa = 250, 1) into the store (W:6843-6846). Then:
      - finalFoodProduced[owner] +1 (W:6848-6850), which the other two farmers do not do;
      - resourceToDeposit -1 (W:6851-6852);
      - the sound is FX_STOCK_FOOD (U:8215-8217).
  exit: resourceToDeposit < 1 -> work counter TRUE (updates av), state 5, destinationNeeded = DNE_DESTINATION_NEEDED (W:6855-6860).

STATES 121 / 108 / 111 / default: W:6865-6920. Default sets state 0 here (W:6886), not 1.

SET but with no own block: US_DISAPPEAR (110) at W:6767 (cannot path to workplace) and W:6876, 6910, 6918.

Break checks: ConsiderTakingABreakUnk only in state 5 (W:6758). SetStateToFreetimeWalking in state 1 (W:6640).

====================================================================
4. FIELD LOGIC (wheat and hops farm buildings)
====================================================================
A) Farm building timers (W-independent; H:2247-2322)
  - UpdateWheatFarm (H:2247-2284) and UpdateHopsFarm (H:2285-2322) run once per building update.
  - They do bookkeeping: countFarms +1, farmsWithoutWorkers +1 if workers[0] == 0, plus AI/registry calls.
  - growCounter (short, +452 in the Building struct) rises by 1 per call.
    - Wheat: if growCounter > 150 (0x96) -> reset to 0, call growWheat(farm) (H:2262-2267). That is every 151st call.
    - Hops: if growCounter > 400 -> reset to 0, call growHops(farm) (H:2300-2305). That is every 401st call.
  - The tile-graphics update is called every call (H:2268, 2306). It is graphics only (supp S50:730-819, S51:603-660).
  - The real-time length of a building call is not in the files.

B) Field tiles and the farm state field
  - The farm's tile list starts at tileRef1 (+456) and runs 36 entries (+456..+599). wheatGrowStateRelated is +600 (ST struktur_Building.txt:159, 195). A farm's tiles are its own list, one DamageLayer byte each.
  - Wheat scans 36 tiles (H:6-55, indexes 0..35). Hops scans 24 (H:70-135, indexes 0..23). Both counts are loop bounds, not a search count.
  - The address 0xf986fc at H:70 = DAT_BuildingsState 0xf98520 + buildings at +0x14 + tileRef1 at +0x1c8, plus index * 0x32c (ST strukturen_kern.txt:823, 858).
  - wheatGrowStateRelated is declared 1 byte but read and copied as 2 bytes (W:5777-5778, H:11).
  - The farm's state is the job code for the whole farm. It is only recomputed by growWheat/growHops, i.e. every 151 (wheat) or 401 (hops) building calls. The farmers act on it until the scan finds no tile.

C) isFarmTileReadyForWheatStageChange (H:1-56, wheat farmer only)
  - It scans tiles 0..35 in list order and returns 1 at the first match. It sets farmerDestinationTile to every tile it examines, so after a miss it holds the last tile.
  - Matching rule by farm state, decoded from the SBORROW pattern (signed compare, inference only for the decoding):
    - state 3: tile value 0, or 120 (0x78), or 101..119 (H:25-38).
    - state 5: value 1 only (H:44-48).
    - state 6: value 11..100 (H:12-17).
    - state 8: value 121 (0x79) (H:19-23).
    - any other farm state (2 included): return 0 immediately (H:41-43).

D) setNewOnFarmDestination (H:57-139, hops farmer only)
  - It first requires entryX and entryY below 400 and a byte layer at 0x21aec98 + entryY*400 + entryX to be non-zero (H:64-66). That layer is not named in any file I found.
  - It reads uVar2 = PathConnectionLayer at the farm's entry (H:67-68).
  - Start direction index iVar12 is 4 if field_0x26e == 0x51 (81), else 2 (H:72). Meaning not known.
  - For each of the 24 tiles in list order it sets farmerDestinationTile and checks the farm state:
    - farm state 5: only if tile value is 14..27 ((value - 14) < 14 unsigned) (H:80-81).
    - farm state 3: only if tile value is 0 or 1 (H:105-108).
    - any other farm state: return 0 at once (H:105-107).
  - For a candidate tile it tries 4 cardinal directions (index +2, wrapping 6 -> 0). For each it writes hopFarmerDestinationOffsetX/Y and takes the neighbour tile. It returns 1 at the first neighbour that:
    - has the same PathConnectionLayer value as the entry, and
    - differs in total height by less than 16 (H:84-94, 111-121).
  - It returns 0 after the 24th tile (H:133-135).
  - Result: the hops farmer stands on a connected neighbour tile, not on the crop tile.

E) Tile value lives (DamageLayer byte per tile)
  - Wheat, writes made by the farmer (W):
    - hoe animation frame 8: -> 1 (W:5854)
    - sow arrival: -> 2 (W:5893)
    - 1st and 2nd cut: -> 120 (W:5955)
    - 3rd cut: -> 121 (W:5960)
    - sheaf pickup arrival: -> 120 (W:5998)
  - Hops, writes made by the farmer:
    - after planting animation: -> 2 (W:6315)
    - after picking animation: -> 80 (W:6372)
  - Growth between farmer writes (supp, "nachgebaut", S50:652-723 and S51:552-596; not raw Ghidra):
    - growWheat: for each of 36 tiles, if 2 <= value < 103 then value +1.
    - growHops: for each of 24 tiles, if value >= 2: > 84 -> 0; 32..79 -> 0; otherwise +1.
    - Wheat tile therefore runs 1 (hoed), 2 (sown), +1 per growWheat, ripe (cuttable) at 11..100, overripe from 101, capped at 103. Hoeable again when 0, 101..119 or 120.
    - Hops tile: plant -> 2, picks at 14..27, wilts to 0 at the call after reaching 32, after a pick 80 -> 85 -> 0, plantable at 0 or 1.
  - My arithmetic from those rules: wheat is cuttable after 9 growWheat calls from value 2 and stays cuttable for 90 calls. Hops is pickable after 12 growHops calls and for 14 calls.

F) Farm job choice (supp growWheat / growHops, S50:652-723, S51:552-596)
  - Wheat, tile counts: empty (<1), seeded (==1), growing (11..100), stage120, stage121, others. Priority:
    - stage121 >= 4 -> 8
    - growing >= 12, or (growing != 0 and stage120 != 0) -> 6
    - stage121 != 0 -> 8
    - empty != 0, or stage120 != 0, or stage102 != 0, or stage103..119 != 0 -> 3
    - else seeded != 0 -> 5, else 2.
  - Hops: growing (14..27) >= 6, or (growing != 0 and ripe(>80) != 0) -> 5. Otherwise empty (<2) != 0 -> 3, else 2.
  - harmWheatFarmsOfPlayer and harmHopFarmsOfPlayer (S50:824-838, S51:665-681) reset tiles, set growCounter to -1200 / -1800 and farm state 2. I did not look for their callers.

G) Loads per trip (from the farmer code)
  - Wheat:
    - 3 cut tiles make 1 sheaf tile (resourcesGatheredCount reaches 3, W:5954-5962).
    - One sheaf pickup (state 8 -> 9 -> 10) carries ComputeGoodsProduced(slot, 2, FALSE). That is exactly 2 at f <= 100 (my arithmetic).
    - The deposit is 1 wheat per step into a store with cap 32.
    - After a delivery the farmer continues directly while the farm state is 6 or 8.
  - Hops:
    - 6 pick animations trigger the store trip (resourceToDeposit > 5, W:6375).
    - The amount is then ComputeGoodsProduced(slot, 1 in GM_SOLITARY else 2, TRUE) (W:6421-6433).
    - The deposit is 1 per step into a store with cap 16.
    - For non-solitary, count 2 with boost gives 3 (my arithmetic).
  - Apple:
    - 4 picks around trees (resourcesGatheredCount reaches 4, W:6691) trigger the store trip.
    - If no further tree is found earlier, the farmer goes home anyway and delivers the same amount.
    - The amount is ComputeGoodsProduced(slot, 3, TRUE), 4 or 5 in non-solitary (my arithmetic).
    - The deposit is 1 per step into a store with cap 250.
    - Apple trees are not written by the farmer, so the same tree can be picked repeatedly (inference). The code only varies the approach side k = 0..3.

====================================================================
OPEN POINTS / UNCLEAR LINES
====================================================================
 1. Bodies of growWheat, growHops and the field graphics functions are not in either named file. Only call sites exist (H:2266, 2268, 2304, 2306; grep 'growWheat|growHops' in worker_states\*.c found nothing else). I read reconstructed versions in S50 and S51; they should be checked against the binary before anyone relies on the exact thresholds. That farmGrowState (reconstructed) is the same field as wheatGrowStateRelated (+600) is assumed from behaviour, not verified by offset.
 2. Animation-table contents (idle field252/253, hoe field254, cut field255, hops field256-259, apple DAT_AnimationAppleFarm and field261) are data and not in any file I read. So the real-time duration of each animation state is unknown. In wheat state 4 the tile only becomes 1 at frame 8, so if the hoe table ended before frame 8, the tile would never be set (cannot tell without the table).
 3. The real-time length of one updateUnits pass and of one building update is not in the files.
 4. The byte layer at 0x21aec98 (H:66) and field_0x26e == 0x51 (H:72) are unnamed.
 5. Meaning of state 108 (0x6c) and who sets it are not known. Its handler only sets stateBasedSpeed = 0.
 6. setDestinationForUnit return value is not checked at: wheat W:5879-5881 (state 4), 5909-5911 (state 5), 5984-5986 (state 7); hops W:6326-6329 (state 4), 6392-6395 (state 6); apple W:6699-6700 (state 3), 6740-6742 (state 4). The state is already changed at those points. I did not test what happens on a failed path.
 7. The 0x6e test in the default branch reads the upper word of an undefined6 return. I interpret it as the unit state (inference). The reconstructed checkIfCitizenUnitIsAliveBasedOnState returns TRUE for 111..116 despite its name (S29:1146-1151).
 8. changeDestinationByAmount: I read only up to S31:605. The branch when the path is shorter than the cut is not read.
 9. Hops state 6/4: resourceToDeposit is both the pick counter and the load amount. It is zeroed only at W:6336 and overwritten at W:6433. After a short trip home (fewer than 6 picks) the old count stays.
10. Enums DNE_*, RT_*, GM_SOLITARY have no value in any file I found. Which store type holds wheat, hops and apples is data, not read. selectClosestTree vs selectClosestAppleTree is matched by section name only.
11. Earlier derived summaries in the same folder do not match the code:
    - timers.txt:11 puts "ticks<5" on state 111 for the wheat farmer; the code has it in state 10 (W:6099-6104).
    - timers.txt:12-13 list no timers for hops or apple. The code has 10 < and 4 < trackers (W:6402, 6442, 6786, 6813) and resourcesGatheredCount < 4 (W:6691).
    - compact.txt:83-116 gives no state 10 line for wheat.
12. Not searched: the callers of the farmer functions (function table), who sets goToRallyPoint and the initial fade counter, the worker spawn code, apple tree stage progression and the callers of harmWheatFarmsOfPlayer / harmHopFarmsOfPlayer.
13. UpdateAppleFarm (building) not read, as instructed.

Files used:
  B\worker_states\workers_logic.c, B\worker_states\helpers_logic.c, B\enum_einheitenzustaende.txt
  B\worker_states\decompiled_workers.c, B\worker_states\decompiled_move.c, B\worker_states\move_logic.c
  B\funktionswissen\eingang\spiel_029.txt, spiel_031.txt, spiel_050.txt, spiel_051.txt, spiel_053.txt, spiel_054.txt, spiel_090.txt, spiel_160.txt
  B\struktur_Unit.txt, B\struktur_Building.txt, B\strukturen_kern.txt
  B\worker_states\compact.txt, B\worker_states\timers.txt