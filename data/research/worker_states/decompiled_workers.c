// ================= _HoldStrong::Map::Buildings::BuildingsState::processBuildingIDsNeedPeasantsQueue @ 0040f9d0 =================

/* Loops through the buildingID queue and assignes peasants to them
   decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::processBuildingIDsNeedPeasantsQueue
          (BuildingsState *this,int playerID)

{
  BuildingTypeShort BVar1;
  UnitTypeInt unitType;
  int iVar2;
  int buildingID;
  UnitType unitType_00;
  int workerIndex;
  short *_buildingIDToBeProcessedPtr;
  int i;
  
  i = 0;
  if (0 < DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants) {
    _buildingIDToBeProcessedPtr = DAT_BuildingsState.DAT_BuildingIDsNeedPeasantsQueue;
    do {
      unitType = DAT_BuildingDefinedData.DAT_WorkerTypeForBuildingType[0x25];
      buildingID = (int)*_buildingIDToBeProcessedPtr;
      if (DAT_BuildingsState.buildings[buildingID].buildingTypeBasedEmployeeCount == 1) {
        iVar2 = Units::UnitsState::assignPeasantToBuilding
                          (&DAT_UnitsState,
                           DAT_BuildingDefinedData.DAT_WorkerTypeForBuildingType
                           [(short)DAT_BuildingsState.buildings[buildingID].buildingType],buildingID
                           ,playerID,0);
        workerIndex = 0;
LAB_0040fc05:
        assignWorkerToBuilding(&DAT_BuildingsState,buildingID,iVar2,workerIndex);
      }
      else {
        BVar1 = DAT_BuildingsState.buildings[buildingID].buildingType;
        if (BVar1 == BT_QUARRY) {
          iVar2 = hasWorker(buildingID,0);
          if (iVar2 == 0) {
            iVar2 = Units::UnitsState::assignPeasantToBuilding
                              (&DAT_UnitsState,UT_QUARRYMASON,buildingID,playerID,0);
            assignWorkerToBuilding(&DAT_BuildingsState,buildingID,iVar2,0);
          }
          iVar2 = hasWorker(buildingID,1);
          if (iVar2 == 0) {
            iVar2 = Units::UnitsState::assignPeasantToBuilding
                              (&DAT_UnitsState,UT_QUARRYMASON,buildingID,playerID,1);
            assignWorkerToBuilding(&DAT_BuildingsState,buildingID,iVar2,1);
          }
          iVar2 = hasWorker(buildingID,2);
          if (iVar2 == 0) {
            unitType_00 = UT_QUARRYMASON;
LAB_0040fbf9:
            iVar2 = Units::UnitsState::assignPeasantToBuilding
                              (&DAT_UnitsState,unitType_00,buildingID,playerID,2);
            workerIndex = 2;
            goto LAB_0040fc05;
          }
        }
        else if (BVar1 == BT_IRONMINE) {
          iVar2 = hasWorker(buildingID,0);
          if (iVar2 == 0) {
            iVar2 = Units::UnitsState::assignPeasantToBuilding
                              (&DAT_UnitsState,UT_MINER,buildingID,playerID,0);
            assignWorkerToBuilding(&DAT_BuildingsState,buildingID,iVar2,0);
          }
          iVar2 = hasWorker(buildingID,1);
          if (iVar2 == 0) {
            iVar2 = Units::UnitsState::assignPeasantToBuilding
                              (&DAT_UnitsState,UT_TRANSPORTMINER,buildingID,playerID,1);
            workerIndex = 1;
            goto LAB_0040fc05;
          }
        }
        else {
          unitType_00 = DAT_BuildingDefinedData.DAT_WorkerTypeForBuildingType[0x22];
          if ((BVar1 == BT_MILL) ||
             (unitType_00 = DAT_BuildingDefinedData.DAT_WorkerTypeForBuildingType[0x46],
             BVar1 == BT_WATERPOT)) {
LAB_0040fb97:
            iVar2 = hasWorker(buildingID,0);
            if (iVar2 == 0) {
              iVar2 = Units::UnitsState::assignPeasantToBuilding
                                (&DAT_UnitsState,unitType_00,buildingID,playerID,0);
              assignWorkerToBuilding(&DAT_BuildingsState,buildingID,iVar2,0);
            }
            iVar2 = hasWorker(buildingID,1);
            if (iVar2 == 0) {
              iVar2 = Units::UnitsState::assignPeasantToBuilding
                                (&DAT_UnitsState,unitType_00,buildingID,playerID,1);
              assignWorkerToBuilding(&DAT_BuildingsState,buildingID,iVar2,1);
            }
            iVar2 = hasWorker(buildingID,2);
            if (iVar2 == 0) goto LAB_0040fbf9;
          }
          else if (BVar1 == BT_CHURCH) {
            iVar2 = hasWorker(buildingID,0);
            if (iVar2 == 0) {
              iVar2 = Units::UnitsState::assignPeasantToBuilding
                                (&DAT_UnitsState,unitType,buildingID,playerID,0);
              assignWorkerToBuilding(&DAT_BuildingsState,buildingID,iVar2,0);
            }
            iVar2 = hasWorker(buildingID,1);
            if (iVar2 == 0) {
              iVar2 = Units::UnitsState::assignPeasantToBuilding
                                (&DAT_UnitsState,unitType,buildingID,playerID,1);
              workerIndex = 1;
              goto LAB_0040fc05;
            }
          }
          else {
            unitType_00 = DAT_BuildingDefinedData.DAT_WorkerTypeForBuildingType[0x26];
            if (BVar1 == BT_CATHEDRAL) goto LAB_0040fb97;
          }
        }
      }
      _buildingIDToBeProcessedPtr = _buildingIDToBeProcessedPtr + 1;
      i = i + 1;
    } while (i < DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants);
  }
  return;
}


// ================= _HoldStrong::Global::UpdateWoodcuttersHut @ 00410d20 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateWoodcuttersHut(void)

{
  int *piVar1;
  byte bVar2;
  short sVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  
  iVar4 = DAT_CurrentBuildingID;
  sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation =
       (ushort)(DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workers[0] != 0);
  if (DAT_BuildingsState.buildings[iVar4].currentlyNeededEmployeeCount == 0) {
    piVar1 = &DAT_GameState.playerDataArray[sVar3].noLabourerBuildingCount;
    *piVar1 = *piVar1 + 1;
  }
  else {
    piVar1 = &DAT_GameState.playerDataArray[sVar3].countWoodcutters;
    *piVar1 = *piVar1 + 1;
  }
  iVar6 = AI::AICState::destroyBuildingIfNoWorker(&DAT_AICState,iVar4);
  iVar4 = DAT_CurrentBuildingID;
  if (iVar6 == 0) {
    if (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field269_0x2c8 != 0) {
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field273_0x2d4 = 0;
    }
    iVar6 = (int)DAT_BuildingsState.buildings[iVar4].field273_0x2d4;
    if (DAT_GameState.playerDataArray[sVar3].someCount10 < iVar6) {
      DAT_GameState.playerDataArray[sVar3].someCount10 = iVar6;
      DAT_GameState.playerDataArray[sVar3].someCount11 = iVar4;
    }
    AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar4);
    Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
    iVar4 = DAT_CurrentBuildingID;
    if ((char)DAT_BuildingDefinedData.field54_0x4bac
              [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex] < '\x01') {
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].animationIndex = 0;
      piVar1 = &DAT_BuildingsState.buildings[iVar4].field13_0x28;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[iVar4].field14_0x2c = 1;
    }
    bVar2 = DAT_BuildingDefinedData.field54_0x4bac
            [DAT_BuildingsState.buildings[iVar4].animationIndex];
    DAT_BuildingsState.buildings[iVar4].animationFrame = (int)(char)bVar2;
    if (((char)bVar2 == 0x10) && (DAT_BuildingsState.buildings[iVar4].animationActive != 0)) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar4].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar4].y,FX_SAW);
    }
    iVar5 = GMTotalPicturesProcessed[0x43];
    iVar6 = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 1;
    iVar4 = DAT_BuildingsState.buildings[iVar6].resourceArray_resourceTypePlus1[1];
    if (iVar4 == 0) {
      DAT_BuildingsState.buildings[iVar6].field20_0x38 = 0;
    }
    else {
      DAT_BuildingsState.buildings[iVar6].field20_0x38 = iVar4 + 0x12 + iVar5;
    }
    iVar4 = DAT_BuildingsState.buildings[iVar6].resourceWood;
    if (iVar4 == 0) {
      DAT_BuildingsState.buildings[iVar6].field21_0x3c = 0;
    }
    else {
      DAT_BuildingsState.buildings[iVar6].field21_0x3c = iVar4 + 0x15 + iVar5;
    }
    if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
      piVar1 = &DAT_BuildingsState.buildings[iVar6].ownerFlagFrame;
      *piVar1 = *piVar1 + 1;
      if ((char)DAT_BuildingDefinedData.field177_0x7e1c
                [DAT_BuildingsState.buildings[iVar6].ownerFlagFrame / 2] < '\x01') {
        DAT_BuildingsState.buildings[iVar6].ownerFlagFrame = 0;
      }
      DAT_BuildingsState.buildings[iVar6].field39_0x84 =
           (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                      [DAT_BuildingsState.buildings[iVar6].ownerFlagFrame / 2];
      return;
    }
    DAT_BuildingsState.buildings[iVar6].field39_0x84 = 0;
  }
  return;
}


// ================= _HoldStrong::Global::UpdateFletchersWorkshop @ 00412d50 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateFletchersWorkshop(void)

{
  int *piVar1;
  short *psVar2;
  short sVar3;
  short sVar4;
  UnitStateShort UVar5;
  bool bVar6;
  byte bVar7;
  int iVar8;
  int buildingID;
  int iVar9;
  
  sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field165_0x1c2 = 1;
  sVar4 = DAT_BuildingsState.buildings[buildingID].workers[0];
  piVar1 = &DAT_GameState.playerDataArray[sVar3].countFletchersPoleturners;
  *piVar1 = *piVar1 + 1;
  DAT_BuildingsState.buildings[buildingID].renderAnimation = (ushort)(sVar4 != 0);
  DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 0;
  if ((char)((char)DAT_BuildingsState.buildings[buildingID].uid + (char)DAT_GameCore.mapTimeInTicks)
      == '\0') {
    Map::TileMapState::updateBuildingPlacementRotationPreview
              (&DAT_TileMapState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
               (int)(short)DAT_BuildingsState.buildings[buildingID].y);
    buildingID = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingVariation =
         (short)DAT_TileMapState.uiBuildingRotation;
  }
  iVar9 = buildingID * 0x32c;
  bVar6 = true;
  sVar3 = DAT_BuildingsState.buildings[buildingID].state;
  if (DAT_BuildingsState.buildings[buildingID].producedItemTypeNext == RT_BOW) {
    if (sVar3 == 0) {
      if ((DAT_BuildingsState.buildings[buildingID].animationActive != 0) &&
         ((sVar3 = DAT_BuildingsState.buildings[buildingID].animationIndex, sVar3 == 8 ||
          (sVar3 == 0x3a)))) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_FLETCH_LONG);
        buildingID = DAT_CurrentBuildingID;
      }
      bVar6 = true;
      iVar9 = buildingID * 0x32c;
      sVar3 = DAT_BuildingsState.buildings[buildingID].animationIndex;
      if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
        bVar7 = DAT_BuildingDefinedData.field43_0x430c[sVar3];
      }
      else {
        bVar7 = DAT_BuildingDefinedData.DAT_FletcherWorkshopAnimationCycle[sVar3];
      }
      if ('\0' < (char)bVar7) {
        iVar8 = (int)(char)bVar7;
LAB_00412f15:
        *(int *)((int)&DAT_BuildingsState.buildings[0].animationFrame + iVar9) = iVar8;
        bVar6 = false;
      }
LAB_00412f1b:
      sVar3 = *(short *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar9);
      if (sVar3 == 0) {
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].animationFrame + iVar9) = 0;
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -0x62) =
             0x1f;
      }
      else if (sVar3 < 0x1e) {
        psVar2 = (short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                          iVar9 + -0x62);
        *psVar2 = *psVar2 + -1;
      }
      else {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -0x62) = 0;
      }
    }
    else {
      if (sVar3 != 1) goto LAB_00412fc8;
      if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
        if ((char)DAT_BuildingDefinedData.field0_0x0
                  [DAT_BuildingsState.buildings[buildingID].animationIndex] < '\x01') {
          bVar6 = true;
        }
        else {
          iVar8 = (int)(char)DAT_BuildingDefinedData.field0_0x0
                             [DAT_BuildingsState.buildings[buildingID].animationIndex];
LAB_00412f7b:
          DAT_BuildingsState.buildings[buildingID].animationFrame = iVar8;
          bVar6 = false;
        }
      }
LAB_00412f81:
      DAT_BuildingsState.buildings[buildingID].field66_0xbe =
           DAT_BuildingsState.buildings[buildingID].animationIndex;
    }
    if (bVar6) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar9) = 0;
      sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                        iVar9 + -8);
      if (sVar3 == 0) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 1;
      }
      else if (sVar3 == 1) {
        piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field13_0x28 + iVar9);
                    /* Done working on product */
        *piVar1 = *piVar1 + 1;
        *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].field14_0x2c + iVar9) = 1;
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 0;
      }
    }
  }
  else {
    if (sVar3 == 0) {
      sVar3 = DAT_BuildingsState.buildings[buildingID].animationIndex;
      if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
        bVar7 = DAT_BuildingDefinedData.field45_0x44e4[sVar3];
      }
      else {
        bVar7 = DAT_BuildingDefinedData.field46_0x4674[sVar3];
      }
      if ('\0' < (char)bVar7) {
        iVar8 = (char)bVar7 + 0x24;
        goto LAB_00412f15;
      }
      bVar6 = true;
      goto LAB_00412f1b;
    }
    if (sVar3 == 1) {
      if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
        if ('\0' < (char)DAT_BuildingDefinedData.field47_0x48d4
                         [DAT_BuildingsState.buildings[buildingID].animationIndex]) {
          iVar8 = (char)DAT_BuildingDefinedData.field47_0x48d4
                        [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0x24;
          goto LAB_00412f7b;
        }
        bVar6 = true;
      }
      else {
        bVar6 = true;
      }
      goto LAB_00412f81;
    }
  }
LAB_00412fc8:
  sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar9 + -0x62);
  if (sVar3 < 0x20) {
    if (sVar3 < 0) {
      *(undefined2 *)
       ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -0x62) = 0;
    }
  }
  else {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -0x62) = 0x1f;
  }
  iVar8 = (int)*(short *)((int)DAT_BuildingsState.buildings[0].workerID + iVar9);
  if (iVar8 != 0) {
    UVar5 = DAT_UnitsState.units[iVar8].state.generic;
    if (UVar5 == US_AIM_WEAPONUnk) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) = 1;
      goto LAB_00413026;
    }
    if (UVar5 == US_RELOAD_WEAPONUnk) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) = 1;
      goto LAB_00413026;
    }
  }
  *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) = 0;
LAB_00413026:
  Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,buildingID);
  if (*(short *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) !=
      *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                iVar9 + -0x52)) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,DAT_CurrentBuildingID);
    iVar9 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar9) = 0;
    return;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar9) = 1;
  piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9);
  *piVar1 = *piVar1 + 1;
  if ((char)DAT_BuildingDefinedData.field177_0x7e1c
            [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) / 2] < '\x01') {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) = 0;
  }
  *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar9) =
       (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                  [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) / 2];
  return;
}


// ================= _HoldStrong::Global::UpdateBlacksmithsWorkshop @ 004130d0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBlacksmithsWorkshop(void)

{
  int *piVar1;
  short sVar2;
  short sVar3;
  ResourceTypeShort RVar4;
  UnitStateShort UVar5;
  int iVar6;
  int iVar7;
  int iVar8;
  bool bVar9;
  
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar7 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field165_0x1c2 = 1;
  sVar3 = DAT_BuildingsState.buildings[iVar7].workers[0];
  piVar1 = &DAT_GameState.playerDataArray[sVar2].countArmorersAndBlacksmiths;
  *piVar1 = *piVar1 + 1;
  DAT_BuildingsState.buildings[iVar7].renderAnimation = (ushort)(sVar3 != 0);
  if ((char)((char)DAT_BuildingsState.buildings[iVar7].uid + (char)DAT_GameCore.mapTimeInTicks) ==
      '\0') {
    Map::TileMapState::updateBuildingPlacementRotationPreview
              (&DAT_TileMapState,(int)(short)DAT_BuildingsState.buildings[iVar7].x,
               (int)(short)DAT_BuildingsState.buildings[iVar7].y);
    iVar7 = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingVariation =
         (short)DAT_TileMapState.uiBuildingRotation;
  }
  iVar8 = iVar7 * 0x32c;
  RVar4 = DAT_BuildingsState.buildings[iVar7].producedItemTypeNext;
  if (RVar4 == RT_SWORD) {
    sVar2 = DAT_BuildingsState.buildings[iVar7].state;
    if (sVar2 == 0) {
      if ((char)DAT_BuildingDefinedData.field64_0x503c
                [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') goto LAB_0041338d;
      DAT_BuildingsState.buildings[iVar7].animationFrame =
           (char)DAT_BuildingDefinedData.field64_0x503c
                 [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0x18;
    }
    else if (sVar2 == 1) {
LAB_004131d2:
      if ((DAT_BuildingsState.buildings[iVar7].animationActive != 0) &&
         (((sVar2 = DAT_BuildingsState.buildings[iVar7].animationIndex, sVar2 == 0x18 ||
           (sVar2 == 0x22)) || (sVar2 == 0x2c)))) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar7].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar7].y,FX_BS_ANVIL);
        iVar7 = DAT_CurrentBuildingID;
      }
      iVar8 = iVar7 * 0x32c;
      if ((char)DAT_BuildingDefinedData.field67_0x50cc
                [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') {
LAB_0041338d:
        *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar8) = 0;
        sVar2 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                          iVar8 + -8);
        if (sVar2 == 0) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) = 1;
        }
        else if (sVar2 == 1) {
          *(ushort *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) =
               (ushort)(DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) * 4 + 2;
        }
        else if (sVar2 == 2) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) = 3;
        }
        else if (sVar2 == 3) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) = 4;
        }
        else if (sVar2 == 4) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) = 5;
        }
        else if (sVar2 == 5) {
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) = 6;
        }
        else {
          if (sVar2 != 6) {
            bVar9 = sVar2 == 7;
            goto LAB_0041363b;
          }
          *(undefined2 *)
           ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) = 7;
        }
      }
      else {
        DAT_BuildingsState.buildings[iVar7].animationFrame =
             (char)DAT_BuildingDefinedData.field67_0x50cc
                   [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0x18;
      }
    }
    else if (sVar2 == 2) {
      if ((char)DAT_BuildingDefinedData.field65_0x5094
                [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') goto LAB_0041338d;
      DAT_BuildingsState.buildings[iVar7].animationFrame =
           (char)DAT_BuildingDefinedData.field65_0x5094
                 [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0x18;
    }
    else {
      if (sVar2 == 3) goto LAB_004131d2;
      if (sVar2 == 4) {
        if ((char)DAT_BuildingDefinedData.field66_0x50c0
                  [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') goto LAB_0041338d;
        DAT_BuildingsState.buildings[iVar7].animationFrame =
             (char)DAT_BuildingDefinedData.field66_0x50c0
                   [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0x18;
        goto LAB_00413651;
      }
      if (sVar2 == 5) goto LAB_004131d2;
      if (sVar2 == 6) {
        if ((DAT_BuildingsState.buildings[iVar7].animationActive != 0) &&
           (((sVar2 = DAT_BuildingsState.buildings[iVar7].animationIndex, sVar2 == 0x18 ||
             (sVar2 == 0x22)) || (sVar2 == 0x2c)))) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar7].x,
                     (int)(short)DAT_BuildingsState.buildings[iVar7].y,FX_BS_ANVIL);
          iVar7 = DAT_CurrentBuildingID;
        }
        iVar8 = iVar7 * 0x32c;
        if ((char)DAT_BuildingDefinedData.field67_0x50cc
                  [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') goto LAB_0041338d;
        DAT_BuildingsState.buildings[iVar7].animationFrame =
             (char)DAT_BuildingDefinedData.field67_0x50cc
                   [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0x18;
      }
      else if (sVar2 == 7) {
        if ((DAT_BuildingsState.buildings[iVar7].animationActive != 0) &&
           (DAT_BuildingsState.buildings[iVar7].animationIndex == 0x1e)) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar7].x,
                     (int)(short)DAT_BuildingsState.buildings[iVar7].y,FX_BS_COOL);
          iVar7 = DAT_CurrentBuildingID;
        }
        iVar8 = iVar7 * 0x32c;
        if ((char)DAT_BuildingDefinedData.field68_0x510c
                  [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') goto LAB_0041338d;
        DAT_BuildingsState.buildings[iVar7].animationFrame =
             (char)DAT_BuildingDefinedData.field68_0x510c
                   [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0x18;
      }
    }
  }
  else if (RVar4 == RT_MACE) {
    sVar2 = DAT_BuildingsState.buildings[iVar7].state;
    if (sVar2 == 0) {
      if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
        if ((char)DAT_BuildingDefinedData.field69_0x5144
                  [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') {
LAB_00413604:
          *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar8) = 0;
          sVar2 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                            iVar8 + -8);
          if (sVar2 == 0) {
            *(undefined2 *)
             ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) = 1
            ;
          }
          else if (sVar2 == 1) {
            *(undefined2 *)
             ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) = 2
            ;
          }
          else {
            bVar9 = sVar2 == 2;
LAB_0041363b:
            if (bVar9) {
              piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field13_0x28 + iVar8);
              *piVar1 = *piVar1 + 1;
              *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].field14_0x2c + iVar8) = 1;
              *(undefined2 *)
               ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) =
                   0;
            }
          }
        }
        else {
          DAT_BuildingsState.buildings[iVar7].animationFrame =
               (char)DAT_BuildingDefinedData.field69_0x5144
                     [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0x6e;
        }
      }
      else {
        if ((char)DAT_BuildingDefinedData.field72_0x52d0
                  [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') goto LAB_00413604;
        DAT_BuildingsState.buildings[iVar7].animationFrame =
             (char)DAT_BuildingDefinedData.field72_0x52d0
                   [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0x6e;
      }
    }
    else if (sVar2 == 1) {
      if ((DAT_BuildingsState.buildings[iVar7].animationActive != 0) &&
         (DAT_BuildingsState.buildings[iVar7].animationIndex == 0x18)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar7].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar7].y,FX_BS_POUR);
        iVar7 = DAT_CurrentBuildingID;
      }
      if ((DAT_BuildingsState.buildings[iVar7].animationActive != 0) &&
         (DAT_BuildingsState.buildings[iVar7].animationIndex == 0x3c)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar7].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar7].y,FX_BS_OPEN);
        iVar7 = DAT_CurrentBuildingID;
      }
      iVar8 = iVar7 * 0x32c;
      if ((char)DAT_BuildingDefinedData.field70_0x518c
                [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') goto LAB_00413604;
      DAT_BuildingsState.buildings[iVar7].animationFrame =
           (char)DAT_BuildingDefinedData.field70_0x518c
                 [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0x6e;
    }
    else if (sVar2 == 2) {
      if ((DAT_BuildingsState.buildings[iVar7].animationActive != 0) &&
         ((((sVar2 = DAT_BuildingsState.buildings[iVar7].animationIndex, sVar2 == 5 ||
            (sVar2 == 0x1e)) || (sVar2 == 0x37)) || ((sVar2 == 0x50 || (sVar2 == 0x6d)))))) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar7].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar7].y,FX_BS_FILE);
        iVar7 = DAT_CurrentBuildingID;
      }
      iVar8 = iVar7 * 0x32c;
      if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
        if ((char)DAT_BuildingDefinedData.field71_0x51dc
                  [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') goto LAB_00413604;
        DAT_BuildingsState.buildings[iVar7].animationFrame =
             (char)DAT_BuildingDefinedData.field71_0x51dc
                   [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0xaf;
      }
      else {
        if ((char)DAT_BuildingDefinedData.field73_0x52f4
                  [DAT_BuildingsState.buildings[iVar7].animationIndex] < '\x01') goto LAB_00413604;
        DAT_BuildingsState.buildings[iVar7].animationFrame =
             (char)DAT_BuildingDefinedData.field73_0x52f4
                   [DAT_BuildingsState.buildings[iVar7].animationIndex] + 0xaf;
      }
    }
  }
LAB_00413651:
  iVar6 = (int)*(short *)((int)DAT_BuildingsState.buildings[0].workerID + iVar8);
  if (iVar6 == 0) {
LAB_0041368b:
    *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar8) = 0;
  }
  else {
    UVar5 = DAT_UnitsState.units[iVar6].state.generic;
    if (UVar5 == US_FIRE_WEAPONUnk) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar8) = 1;
    }
    else {
      if (UVar5 != US_AIM_WEAPONUnk) goto LAB_0041368b;
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar8) = 1;
    }
  }
  sVar2 = *(short *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar8);
  Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,iVar7);
  if (*(short *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar8) !=
      *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                iVar8 + -0x52)) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,iVar7);
    iVar7 = DAT_CurrentBuildingID;
    iVar8 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar8) = 1;
  if (sVar2 == 0) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar8) = 0;
    goto LAB_00413819;
  }
  if (*(short *)((int)&DAT_BuildingsState.buildings[0].animationActive + iVar8) != 0) {
    piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar8);
    *piVar1 = *piVar1 + 1;
  }
  if (*(int *)((int)&DAT_BuildingsState.buildings[0].field27_0x54 + iVar8) == 0) {
    if ((char)DAT_BuildingDefinedData.field62_0x4ffc
              [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar8)] < '\x01') {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar8) = 0;
      sVar2 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                        iVar8 + -8);
      if (sVar2 == 0) {
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field27_0x54 + iVar8) = 0;
        iVar7 = (int)(char)DAT_BuildingDefinedData.field62_0x4ffc
                           [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar8)
                           ];
      }
      else {
        if (sVar2 != 2) {
          *(uint *)((int)&DAT_BuildingsState.buildings[0].field27_0x54 + iVar8) = (uint)(sVar2 != 4)
          ;
          goto LAB_00413771;
        }
        *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field27_0x54 + iVar8) = 0;
        iVar7 = (int)(char)DAT_BuildingDefinedData.field62_0x4ffc
                           [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar8)
                           ];
      }
    }
    else {
LAB_00413771:
      iVar7 = (int)(char)DAT_BuildingDefinedData.field62_0x4ffc
                         [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar8)];
    }
  }
  else {
    iVar6 = *(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar8);
    if ((iVar6 == 0) || (iVar6 == 0x10)) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,
                 (int)*(short *)((int)DAT_BuildingsState.buildings[0].
                                      resourceArray_resourceTypePlus1 + iVar8 + -0x32),
                 (int)*(short *)((int)DAT_BuildingsState.buildings[0].
                                      resourceArray_resourceTypePlus1 + iVar8 + -0x30),FX_BS_BELLOW)
      ;
      iVar7 = DAT_CurrentBuildingID;
    }
    iVar8 = iVar7 * 0x32c;
    if ((char)DAT_BuildingDefinedData.field63_0x5010
              [DAT_BuildingsState.buildings[iVar7].campgroundVclock] < '\x01') {
      DAT_BuildingsState.buildings[iVar7].campgroundVclock = 0;
      sVar2 = DAT_BuildingsState.buildings[iVar7].state;
      if (sVar2 == 0) {
        DAT_BuildingsState.buildings[iVar7].field27_0x54 = 0;
      }
      else if (sVar2 == 2) {
        DAT_BuildingsState.buildings[iVar7].field27_0x54 = 0;
      }
      else {
        DAT_BuildingsState.buildings[iVar7].field27_0x54 = (uint)(sVar2 != 4);
      }
    }
    iVar7 = (int)(char)DAT_BuildingDefinedData.field63_0x5010
                       [DAT_BuildingsState.buildings[iVar7].campgroundVclock];
  }
  *(int *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar8) = iVar7;
LAB_00413819:
  piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar8);
  *piVar1 = *piVar1 + 1;
  if (3 < *(int *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar8)) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar8) = 0;
  }
  if (*(short *)((int)DAT_BuildingsState.buildings[0].workerID + iVar8) == 0) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar8) = 0;
  }
  else {
    if (*(int *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar8) == 0) {
      piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar8);
      *piVar1 = *piVar1 + 1;
    }
    if ((char)DAT_BuildingDefinedData.field81_0x55c0
              [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar8)] < '\x01') {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar8) = 0;
    }
    *(int *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar8) =
         (char)DAT_BuildingDefinedData.field81_0x55c0
               [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar8)] + 0x10;
  }
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar8) = 1;
    piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar8);
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar8) / 2] < '\x01')
    {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar8) = 0;
    }
    *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar8) =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar8) / 2];
    return;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar8) = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateArmorersWorkshop @ 00413dc0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateArmorersWorkshop(void)

{
  int *piVar1;
  short sVar2;
  UnitStateShort UVar3;
  bool bVar4;
  byte bVar5;
  short sVar6;
  int iVar7;
  int buildingID;
  int iVar8;
  
  sVar6 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field165_0x1c2 = 1;
  sVar2 = DAT_BuildingsState.buildings[buildingID].workers[0];
  piVar1 = &DAT_GameState.playerDataArray[sVar6].countArmorersAndBlacksmiths;
  *piVar1 = *piVar1 + 1;
  DAT_BuildingsState.buildings[buildingID].renderAnimation = (ushort)(sVar2 != 0);
  if ((char)((char)DAT_BuildingsState.buildings[buildingID].uid + (char)DAT_GameCore.mapTimeInTicks)
      == '\0') {
    Map::TileMapState::updateBuildingPlacementRotationPreview
              (&DAT_TileMapState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
               (int)(short)DAT_BuildingsState.buildings[buildingID].y);
    buildingID = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingVariation =
         (short)DAT_TileMapState.uiBuildingRotation;
  }
  iVar8 = buildingID * 0x32c;
  sVar6 = DAT_BuildingsState.buildings[buildingID].state;
  if (sVar6 == 0) {
    if ((DAT_BuildingsState.buildings[buildingID].animationActive != 0) &&
       (DAT_BuildingDefinedData.field48_0x490c
        [DAT_BuildingsState.buildings[buildingID].animationIndex] == 5)) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                 (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_ARMOUR_HIT);
      buildingID = DAT_CurrentBuildingID;
    }
    iVar8 = buildingID * 0x32c;
    sVar6 = DAT_BuildingsState.buildings[buildingID].animationIndex;
    if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
      bVar5 = DAT_BuildingDefinedData.field48_0x490c[sVar6];
    }
    else {
      bVar5 = DAT_BuildingDefinedData.field49_0x4acc[sVar6];
    }
    if ('\0' < (char)bVar5) {
      DAT_BuildingsState.buildings[buildingID].animationFrame = (int)(char)bVar5;
    }
    bVar4 = '\0' >= (char)bVar5;
    if (DAT_BuildingsState.buildings[buildingID].animationIndex == 0) {
      DAT_BuildingsState.buildings[buildingID].field66_0xbe = 0x1f;
    }
    else {
      sVar6 = DAT_BuildingsState.buildings[buildingID].field66_0xbe;
      if (0 < sVar6) {
        sVar6 = sVar6 + -1;
        goto LAB_00413f5c;
      }
    }
LAB_00413f63:
    if (bVar4) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar8) = 0;
      if (*(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar8 + -8) == 0) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) = 1;
      }
      else {
        piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field13_0x28 + iVar8);
        *piVar1 = *piVar1 + 1;
        *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].field14_0x2c + iVar8) = 1;
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -8) = 0;
      }
    }
  }
  else if (sVar6 == 1) {
    bVar5 = DAT_BuildingDefinedData.field50_0x4b3c
            [DAT_BuildingsState.buildings[buildingID].animationIndex];
    if ('\0' < (char)bVar5) {
      DAT_BuildingsState.buildings[buildingID].animationFrame = (int)(char)bVar5;
    }
    bVar4 = '\0' >= (char)bVar5;
    sVar6 = DAT_BuildingsState.buildings[buildingID].animationIndex * 2;
LAB_00413f5c:
    *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -0x62)
         = sVar6;
    goto LAB_00413f63;
  }
  sVar6 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar8 + -0x62);
  if (sVar6 < 0x20) {
    if (sVar6 < 0) {
      *(undefined2 *)
       ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -0x62) = 0;
    }
  }
  else {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar8 + -0x62) = 0x1f;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar8) = 0;
  iVar7 = (int)*(short *)((int)DAT_BuildingsState.buildings[0].workerID + iVar8);
  if (iVar7 != 0) {
    UVar3 = DAT_UnitsState.units[iVar7].state.generic;
    if (UVar3 == US_FIRE_WEAPONUnk) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar8) = 1;
      goto LAB_00414007;
    }
    if (UVar3 == US_AIM_WEAPONUnk) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar8) = 1;
      goto LAB_00414007;
    }
    if (UVar3 == US_JESTER_ROAM_TO) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar8) = 1;
      goto LAB_00414007;
    }
  }
  *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar8) = 0;
LAB_00414007:
  Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,buildingID);
  if (*(short *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar8) !=
      *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                iVar8 + -0x52)) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    iVar8 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar8) = 0;
    return;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar8) = 1;
  piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar8);
  *piVar1 = *piVar1 + 1;
  if ((char)DAT_BuildingDefinedData.field177_0x7e1c
            [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar8) / 2] < '\x01') {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar8) = 0;
  }
  *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar8) =
       (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                  [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar8) / 2];
  return;
}


// ================= _HoldStrong::Global::UpdateTannersWorkshop @ 004140b0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateTannersWorkshop(void)

{
  int *piVar1;
  UnitStateShort UVar2;
  bool bVar3;
  byte bVar4;
  short sVar5;
  int iVar6;
  int buildingID;
  int iVar7;
  
  bVar3 = false;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field165_0x1c2 = 1;
  DAT_BuildingsState.buildings[buildingID].renderAnimation =
       (ushort)(DAT_BuildingsState.buildings[buildingID].workers[0] != 0);
  if ((char)((char)DAT_BuildingsState.buildings[buildingID].uid + (char)DAT_GameCore.mapTimeInTicks)
      == '\0') {
    Map::TileMapState::updateBuildingPlacementRotationPreview
              (&DAT_TileMapState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
               (int)(short)DAT_BuildingsState.buildings[buildingID].y);
    buildingID = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingVariation =
         (short)DAT_TileMapState.uiBuildingRotation;
  }
  iVar7 = buildingID * 0x32c;
  if (DAT_BuildingsState.buildings[buildingID].state < 7) {
    DAT_BuildingsState.buildings[buildingID].spriteOffetX =
         DAT_BuildingDefinedData.spriteOffsets1
         [(short)DAT_BuildingsState.buildings[buildingID].buildingType][0][0] + 1;
    DAT_BuildingsState.buildings[buildingID].spriteOffetY =
         DAT_BuildingDefinedData.spriteOffsets1
         [(short)DAT_BuildingsState.buildings[buildingID].buildingType][1][0] + 1;
  }
  else {
    DAT_BuildingsState.buildings[buildingID].spriteOffetX =
         DAT_BuildingDefinedData.spriteOffsets1
         [(short)DAT_BuildingsState.buildings[buildingID].buildingType][0][0];
    DAT_BuildingsState.buildings[buildingID].spriteOffetY =
         DAT_BuildingDefinedData.spriteOffsets1
         [(short)DAT_BuildingsState.buildings[buildingID].buildingType][1][0];
  }
  sVar5 = DAT_BuildingsState.buildings[buildingID].state;
  if (sVar5 == 0) {
    sVar5 = DAT_BuildingsState.buildings[buildingID].animationIndex;
    if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
      bVar4 = DAT_BuildingDefinedData.animTannerSolitary[sVar5];
    }
    else {
      bVar4 = DAT_BuildingDefinedData.animTanner[sVar5];
    }
    if ('\0' < (char)bVar4) {
      DAT_BuildingsState.buildings[buildingID].animationFrame = (int)(char)bVar4;
    }
    bVar3 = (char)bVar4 < '\x01';
    if (DAT_BuildingsState.buildings[buildingID].animationIndex != 0) goto LAB_004143b4;
    DAT_BuildingsState.buildings[buildingID].field66_0xbe = 0x1f;
    goto LAB_00414528;
  }
  if (((sVar5 == 1) || (sVar5 == 3)) || (sVar5 == 5)) {
    if (DAT_BuildingsState.buildings[buildingID].animationActive != 0) {
      sVar5 = DAT_BuildingsState.buildings[buildingID].animationIndex;
      if (((sVar5 == 0) || (sVar5 == 0xe)) || ((sVar5 == 0x1a || (sVar5 == 0x29)))) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_TANNER_BRUSH1);
        buildingID = DAT_CurrentBuildingID;
      }
      sVar5 = DAT_BuildingsState.buildings[buildingID].animationIndex;
      if (((sVar5 == 7) || (sVar5 == 0x15)) || ((sVar5 == 0x21 || (sVar5 == 0x2f)))) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_TANNER_BRUSH2);
        buildingID = DAT_CurrentBuildingID;
      }
    }
    iVar7 = buildingID * 0x32c;
    if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
      if ((char)DAT_BuildingDefinedData.animTannerSolitary2
                [DAT_BuildingsState.buildings[buildingID].animationIndex] < '\x01')
      goto LAB_00414530;
      DAT_BuildingsState.buildings[buildingID].animationFrame =
           (char)DAT_BuildingDefinedData.animTannerSolitary2
                 [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0xc;
    }
    else {
      if ((char)DAT_BuildingDefinedData.animTanner2
                [DAT_BuildingsState.buildings[buildingID].animationIndex] < '\x01')
      goto LAB_00414530;
      DAT_BuildingsState.buildings[buildingID].animationFrame =
           (char)DAT_BuildingDefinedData.animTanner2
                 [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0xc;
    }
  }
  else {
    if ((sVar5 == 2) || (sVar5 == 4)) {
      if ((char)DAT_BuildingDefinedData.animTanner3
                [DAT_BuildingsState.buildings[buildingID].animationIndex] < '\x01')
      goto LAB_00414530;
      DAT_BuildingsState.buildings[buildingID].animationFrame =
           (int)(char)DAT_BuildingDefinedData.animTanner3
                      [DAT_BuildingsState.buildings[buildingID].animationIndex];
      goto LAB_00414611;
    }
    if (sVar5 == 6) {
      if ((char)DAT_BuildingDefinedData.animTanner4
                [DAT_BuildingsState.buildings[buildingID].animationIndex] < '\x01') {
LAB_00414515:
        bVar3 = true;
      }
      else {
        DAT_BuildingsState.buildings[buildingID].animationFrame =
             (int)(char)DAT_BuildingDefinedData.animTanner4
                        [DAT_BuildingsState.buildings[buildingID].animationIndex];
      }
LAB_0041451a:
      sVar5 = DAT_BuildingsState.buildings[buildingID].animationIndex;
LAB_00414521:
      *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                iVar7 + -0x62) = sVar5;
    }
    else {
      if (sVar5 != 7) {
        if (sVar5 == 8) {
          if ((char)DAT_BuildingDefinedData.animTanner5
                    [DAT_BuildingsState.buildings[buildingID].animationIndex] < '\x01')
          goto LAB_00414515;
          DAT_BuildingsState.buildings[buildingID].animationFrame =
               (char)DAT_BuildingDefinedData.animTanner5
                     [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0x19;
        }
        else {
          if (sVar5 == 9) {
            sVar5 = DAT_BuildingsState.buildings[buildingID].animationIndex;
            if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
              bVar4 = DAT_BuildingDefinedData.animTannerSolitary4[sVar5];
            }
            else {
              bVar4 = DAT_BuildingDefinedData.animTanner6[sVar5];
            }
            if ('\0' < (char)bVar4) {
              DAT_BuildingsState.buildings[buildingID].animationFrame = (char)bVar4 + 0x33;
            }
            bVar3 = (char)bVar4 < '\x01';
            if (DAT_BuildingsState.buildings[buildingID].animationIndex != 0) goto LAB_004143b4;
            DAT_BuildingsState.buildings[buildingID].field66_0xbe = 0x1f;
            goto LAB_00414528;
          }
          if (sVar5 != 10) goto LAB_00414611;
          if ((DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) ||
             ((char)DAT_BuildingDefinedData.animTanner7
                    [DAT_BuildingsState.buildings[buildingID].animationIndex] < '\x01'))
          goto LAB_00414515;
          DAT_BuildingsState.buildings[buildingID].animationFrame =
               (char)DAT_BuildingDefinedData.animTanner7
                     [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0x33;
        }
        goto LAB_0041451a;
      }
      if ((DAT_BuildingsState.buildings[buildingID].animationActive != 0) &&
         ((((sVar5 = DAT_BuildingsState.buildings[buildingID].animationIndex, sVar5 == 0xf ||
            (sVar5 == 0x18)) || (sVar5 == 0x1e)) || ((sVar5 == 0x28 || (sVar5 == 0x2e)))))) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_TANNER_CUT);
        buildingID = DAT_CurrentBuildingID;
      }
      iVar7 = buildingID * 0x32c;
      if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
        if ((char)DAT_BuildingDefinedData.field89_0x5794
                  [DAT_BuildingsState.buildings[buildingID].animationIndex] < '\x01') {
          bVar3 = true;
        }
        else {
          DAT_BuildingsState.buildings[buildingID].animationFrame =
               (char)DAT_BuildingDefinedData.field89_0x5794
                     [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0x19;
        }
      }
      else if ((char)DAT_BuildingDefinedData.field90_0x57f0
                     [DAT_BuildingsState.buildings[buildingID].animationIndex] < '\x01') {
        bVar3 = true;
      }
      else {
        DAT_BuildingsState.buildings[buildingID].animationFrame =
             (char)DAT_BuildingDefinedData.field90_0x57f0
                   [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0x19;
      }
      if (DAT_BuildingsState.buildings[buildingID].animationIndex != 0) {
LAB_004143b4:
        sVar5 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                          iVar7 + -0x62);
        if (sVar5 < 1) goto LAB_00414528;
        sVar5 = sVar5 + -1;
        goto LAB_00414521;
      }
      DAT_BuildingsState.buildings[buildingID].field66_0xbe = 0x1f;
    }
LAB_00414528:
    if (bVar3) {
LAB_00414530:
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar7) = 0;
      sVar5 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                        iVar7 + -8);
      if (sVar5 == 0) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 1;
      }
      else if (sVar5 == 1) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 2;
      }
      else if (sVar5 == 2) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 3;
      }
      else if (sVar5 == 3) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 4;
      }
      else if (sVar5 == 4) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 5;
      }
      else if (sVar5 == 5) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 6;
      }
      else if (sVar5 == 6) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 7;
      }
      else if (sVar5 == 7) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 8;
      }
      else if (sVar5 == 8) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 9;
      }
      else if (sVar5 == 9) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 10;
      }
      else if (sVar5 == 10) {
        piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field13_0x28 + iVar7);
        *piVar1 = *piVar1 + 1;
        *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].field14_0x2c + iVar7) = 1;
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 0;
      }
    }
  }
LAB_00414611:
  sVar5 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar7 + -0x62);
  if (sVar5 < 0x20) {
    if (sVar5 < 0) {
      *(undefined2 *)
       ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -0x62) = 0;
    }
  }
  else {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -0x62) = 0x1f;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar7) = 0;
  iVar6 = (int)*(short *)((int)DAT_BuildingsState.buildings[0].workerID + iVar7);
  if (iVar6 != 0) {
    UVar2 = DAT_UnitsState.units[iVar6].state.generic;
    if (UVar2 == US_FIRE_WEAPONUnk) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar7) = 1;
      goto LAB_0041467c;
    }
    if (UVar2 == US_AIM_WEAPONUnk) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar7) = 1;
      goto LAB_0041467c;
    }
  }
  *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar7) = 0;
LAB_0041467c:
  Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,buildingID);
  if (*(short *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar7) !=
      *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                iVar7 + -0x52)) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    iVar7 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar7) = 0;
    return;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar7) = 1;
  piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar7);
  *piVar1 = *piVar1 + 1;
  if ((char)DAT_BuildingDefinedData.field177_0x7e1c
            [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar7) / 2] < '\x01') {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar7) = 0;
  }
  *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar7) =
       (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                  [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar7) / 2];
  return;
}


// ================= _HoldStrong::Global::UpdateBakery @ 00414720 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBakery(void)

{
  undefined4 *puVar1;
  int *piVar2;
  short *psVar3;
  byte bVar4;
  short sVar5;
  UnitStateShort UVar6;
  bool bVar7;
  int iVar8;
  int iVar9;
  int iVar10;
  
  sVar5 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar8 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field165_0x1c2 = 1;
  DAT_BuildingsState.buildings[iVar8].renderAnimation =
       (ushort)(DAT_BuildingsState.buildings[iVar8].workers[0] != 0);
  if ((char)((char)DAT_BuildingsState.buildings[iVar8].uid + (char)DAT_GameCore.mapTimeInTicks) ==
      '\0') {
    Map::TileMapState::updateBuildingPlacementRotationPreview
              (&DAT_TileMapState,(int)(short)DAT_BuildingsState.buildings[iVar8].x,
               (int)(short)DAT_BuildingsState.buildings[iVar8].y);
    iVar8 = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingVariation =
         (short)DAT_TileMapState.uiBuildingRotation;
  }
  iVar9 = iVar8 * 0x32c;
  if (DAT_BuildingsState.buildings[iVar8].currentlyNeededEmployeeCount == 0) {
    puVar1 = &DAT_GameState.playerDataArray[sVar5].someCount13;
    *puVar1 = *puVar1 + 1;
  }
  piVar2 = &DAT_GameState.playerDataArray[sVar5].countBakers;
  *piVar2 = *piVar2 + 1;
  sVar5 = DAT_BuildingsState.buildings[iVar8].state;
  if (sVar5 == 0) {
    if (DAT_BuildingsState.buildings[iVar8].animationActive != 0) {
      sVar5 = DAT_BuildingsState.buildings[iVar8].animationIndex;
      if ((((sVar5 == 0x15) || (sVar5 == 0x62)) || (sVar5 == 0x73)) ||
         (((sVar5 == 0xc0 || (sVar5 == 0xd1)) ||
          ((sVar5 == 0x11e || ((sVar5 == 0x12f || (sVar5 == 0x17c)))))))) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar8].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar8].y,FX_BAKE2);
        iVar8 = DAT_CurrentBuildingID;
      }
      sVar5 = DAT_BuildingsState.buildings[iVar8].animationIndex;
      if ((((sVar5 == 0x23) || (sVar5 == 0x81)) || (sVar5 == 0xdf)) || (sVar5 == 0x13d)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar8].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar8].y,FX_BAKE);
        iVar8 = DAT_CurrentBuildingID;
      }
    }
    iVar9 = iVar8 * 0x32c;
    bVar4 = DAT_BuildingDefinedData.field55_0x4c14
            [DAT_BuildingsState.buildings[iVar8].animationIndex];
    if ('\0' < (char)bVar4) {
      DAT_BuildingsState.buildings[iVar8].animationFrame = (int)(char)bVar4;
    }
    bVar7 = '\0' >= (char)bVar4;
    sVar5 = DAT_BuildingsState.buildings[iVar8].animationIndex;
    if (sVar5 == 0) {
      DAT_BuildingsState.buildings[iVar8].animationFrame = 0;
      DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0x1f;
    }
    else if (sVar5 < 0xf) {
      psVar3 = &DAT_BuildingsState.buildings[iVar8].field66_0xbe;
      *psVar3 = *psVar3 + -2;
    }
    else {
      DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0;
    }
LAB_0041495c:
    if (bVar7) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar9) = 0;
      sVar5 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                        iVar9 + -8);
      if (sVar5 == 0) {
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 1;
      }
      else if (sVar5 == 1) {
        piVar2 = (int *)((int)&DAT_BuildingsState.buildings[0].field13_0x28 + iVar9);
        *piVar2 = *piVar2 + 1;
        *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].field14_0x2c + iVar9) = 1;
        *(undefined2 *)
         ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 0;
      }
    }
  }
  else if (sVar5 == 1) {
    bVar4 = DAT_BuildingDefinedData.field56_0x4da0
            [DAT_BuildingsState.buildings[iVar8].animationIndex];
    if ('\0' < (char)bVar4) {
      DAT_BuildingsState.buildings[iVar8].animationFrame = (int)(char)bVar4;
    }
    bVar7 = '\0' >= (char)bVar4;
    DAT_BuildingsState.buildings[iVar8].field66_0xbe =
         DAT_BuildingsState.buildings[iVar8].animationIndex * 2;
    goto LAB_0041495c;
  }
  sVar5 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar9 + -0x62);
  if (sVar5 < 0x20) {
    if (sVar5 < 0) {
      *(undefined2 *)
       ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -0x62) = 0;
    }
  }
  else {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -0x62) = 0x1f;
  }
  iVar10 = (int)*(short *)((int)DAT_BuildingsState.buildings[0].workerID + iVar9);
  if (iVar10 != 0) {
    UVar6 = DAT_UnitsState.units[iVar10].state.generic;
    if (UVar6 == US_RELOAD_WEAPONUnk) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) = 1;
      goto LAB_004149f5;
    }
    if (UVar6 == 3) {
      *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) = 1;
      goto LAB_004149f5;
    }
  }
  *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) = 0;
LAB_004149f5:
  Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,iVar8);
  if (*(short *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9) !=
      *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                iVar9 + -0x52)) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,iVar8);
    iVar9 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  iVar8 = 0;
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar9) = 1;
  if (iVar10 == 0) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = 0;
  }
  else if (*(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                     iVar9 + -8) == 1) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = 0x44;
  }
  else {
    sVar5 = *(short *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar9);
    if (sVar5 < 100) {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = 0;
    }
    else if (sVar5 < 0xc2) {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = 0x41;
    }
    else if (sVar5 < 0x120) {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = 0x42;
    }
    else {
      *(uint *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = (0x17d < sVar5) + 0x43
      ;
    }
  }
  piVar2 = (int *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar9);
  *piVar2 = *piVar2 + 1;
  if (3 < *(int *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar9)) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar9) = 0;
  }
  if (*(short *)((int)DAT_BuildingsState.buildings[0].workerID + iVar9) == 0) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar9) = 0;
  }
  else {
    if (*(int *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar9) == 0) {
      piVar2 = (int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar9);
      *piVar2 = *piVar2 + 1;
    }
    if ((char)DAT_BuildingDefinedData.field81_0x55c0
              [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar9)] < '\x01') {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar9) = 0;
    }
    *(int *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar9) =
         (char)DAT_BuildingDefinedData.field81_0x55c0
               [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar9)] + 0x10;
  }
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar9) = 1;
    piVar2 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9);
    *piVar2 = *piVar2 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) / 2] < '\x01')
    {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) = 0;
    }
    iVar8 = (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                       [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) / 2];
  }
  *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar9) = iVar8;
  return;
}


// ================= _HoldStrong::Global::UpdateBrewery @ 00414b60 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBrewery(void)

{
  undefined4 *puVar1;
  int *piVar2;
  short sVar3;
  UnitStateShort UVar4;
  short sVar5;
  byte bVar6;
  int buildingID;
  int iVar7;
  bool bVar8;
  
  sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field165_0x1c2 = 1;
  iVar7 = (int)DAT_BuildingsState.buildings[buildingID].workerID[0];
  if (iVar7 == 0) {
LAB_00414bea:
    DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 0;
  }
  else {
    UVar4 = DAT_UnitsState.units[iVar7].state.generic;
    if (UVar4 == US_FIRE_WEAPONUnk) {
      DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 1;
    }
    else {
      if (UVar4 != US_AIM_WEAPONUnk) goto LAB_00414bea;
      DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 1;
    }
  }
  if (DAT_BuildingsState.buildings[buildingID].currentlyNeededEmployeeCount == 0) {
    puVar1 = &DAT_GameState.playerDataArray[sVar3].someCount12;
    *puVar1 = *puVar1 + 1;
  }
  sVar5 = DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive;
  piVar2 = &DAT_GameState.playerDataArray[sVar3].countBrewers;
  *piVar2 = *piVar2 + 1;
  Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,buildingID);
  if (DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive !=
      DAT_BuildingsState.buildings[buildingID].oldVisualActiveState) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    buildingID = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  if (sVar5 == 0) {
    DAT_BuildingsState.buildings[buildingID].renderAnimation = 0;
  }
  else {
    DAT_BuildingsState.buildings[buildingID].renderAnimation =
         (ushort)(DAT_BuildingsState.buildings[buildingID].workers[0] != 0);
  }
  DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 1;
  if ((char)((char)DAT_BuildingsState.buildings[buildingID].uid + (char)DAT_GameCore.mapTimeInTicks)
      == '\0') {
    Map::TileMapState::updateBuildingPlacementRotationPreview
              (&DAT_TileMapState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
               (int)(short)DAT_BuildingsState.buildings[buildingID].y);
    buildingID = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingVariation =
         (short)DAT_TileMapState.uiBuildingRotation;
  }
  iVar7 = buildingID * 0x32c;
  sVar3 = DAT_BuildingsState.buildings[buildingID].state;
  if (sVar3 == 0) {
    if ((DAT_BuildingsState.buildings[buildingID].animationActive != 0) &&
       ((((((sVar3 = DAT_BuildingsState.buildings[buildingID].animationIndex, sVar3 == 5 ||
            (sVar3 == 0x34)) || (sVar3 == 100)) || ((sVar3 == 0x96 || (sVar3 == 200)))) ||
         ((sVar3 == 0xfa || ((sVar3 == 300 || (sVar3 == 0x15e)))))) || (sVar3 == 400)))) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                 (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_STIR);
      buildingID = DAT_CurrentBuildingID;
    }
    bVar6 = DAT_BuildingDefinedData.field57_0x4db4
            [DAT_BuildingsState.buildings[buildingID].animationIndex];
LAB_00414d7d:
    iVar7 = buildingID * 0x32c;
    if ('\0' < (char)bVar6) {
      DAT_BuildingsState.buildings[buildingID].animationFrame = (int)(char)bVar6;
      goto LAB_00415004;
    }
  }
  else if (sVar3 == 1) {
    if ('\0' < (char)DAT_BuildingDefinedData.field60_0x4fb4
                     [DAT_BuildingsState.buildings[buildingID].animationIndex]) {
      DAT_BuildingsState.buildings[buildingID].animationFrame =
           (char)DAT_BuildingDefinedData.field60_0x4fb4
                 [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0x10;
      goto LAB_00415004;
    }
  }
  else if (sVar3 == 2) {
    if ((DAT_BuildingsState.buildings[buildingID].animationActive != 0) &&
       (DAT_BuildingsState.buildings[buildingID].animationIndex == 5)) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                 (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_STIR);
      buildingID = DAT_CurrentBuildingID;
    }
    bVar6 = DAT_BuildingDefinedData.field58_0x4f58
            [DAT_BuildingsState.buildings[buildingID].animationIndex];
LAB_00414e12:
    iVar7 = buildingID * 0x32c;
    if ('\0' < (char)bVar6) {
      DAT_BuildingsState.buildings[buildingID].animationFrame = (int)(char)bVar6;
      goto LAB_00415004;
    }
  }
  else if (sVar3 == 3) {
    if ('\0' < (char)DAT_BuildingDefinedData.field60_0x4fb4
                     [DAT_BuildingsState.buildings[buildingID].animationIndex]) {
      DAT_BuildingsState.buildings[buildingID].animationFrame =
           (char)DAT_BuildingDefinedData.field60_0x4fb4
                 [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0x10;
      goto LAB_00415004;
    }
  }
  else {
    if (sVar3 == 4) {
      if ((DAT_BuildingsState.buildings[buildingID].animationActive != 0) &&
         (DAT_BuildingsState.buildings[buildingID].animationIndex == 5)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                   (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_STIR);
        buildingID = DAT_CurrentBuildingID;
      }
      bVar6 = DAT_BuildingDefinedData.field58_0x4f58
              [DAT_BuildingsState.buildings[buildingID].animationIndex];
      goto LAB_00414d7d;
    }
    if (sVar3 == 5) {
      if ('\0' < (char)DAT_BuildingDefinedData.field60_0x4fb4
                       [DAT_BuildingsState.buildings[buildingID].animationIndex]) {
        DAT_BuildingsState.buildings[buildingID].animationFrame =
             (char)DAT_BuildingDefinedData.field60_0x4fb4
                   [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0x10;
        goto LAB_00415004;
      }
    }
    else {
      if (sVar3 != 6) {
        if (sVar3 != 7) goto LAB_00415004;
        if ((DAT_BuildingsState.buildings[buildingID].animationActive != 0) &&
           (DAT_BuildingsState.buildings[buildingID].animationIndex == 5)) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[buildingID].x,
                     (int)(short)DAT_BuildingsState.buildings[buildingID].y,FX_STIR);
          buildingID = DAT_CurrentBuildingID;
        }
        bVar6 = DAT_BuildingDefinedData.field59_0x4f84
                [DAT_BuildingsState.buildings[buildingID].animationIndex];
        goto LAB_00414e12;
      }
      if ('\0' < (char)DAT_BuildingDefinedData.field61_0x4fd8
                       [DAT_BuildingsState.buildings[buildingID].animationIndex]) {
        DAT_BuildingsState.buildings[buildingID].animationFrame =
             (char)DAT_BuildingDefinedData.field61_0x4fd8
                   [DAT_BuildingsState.buildings[buildingID].animationIndex] + 0x20;
        goto LAB_00415004;
      }
    }
  }
  *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar7) = 0;
  sVar3 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar7 + -8);
  if (sVar3 == 0) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 1;
  }
  else if (sVar3 == 1) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 2;
  }
  else if (sVar3 == 2) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 3;
  }
  else if (sVar3 == 3) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 4;
  }
  else if (sVar3 == 4) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 5;
  }
  else if (sVar3 == 5) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 6;
  }
  else if (sVar3 == 6) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) = 7;
  }
  else if (sVar3 == 7) {
    piVar2 = (int *)((int)&DAT_BuildingsState.buildings[0].field13_0x28 + iVar7);
    *piVar2 = *piVar2 + 1;
    bVar8 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
    *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].field14_0x2c + iVar7) = 1;
    *(ushort *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar7 + -8) =
         -(ushort)bVar8 & 4;
  }
LAB_00415004:
  if (sVar5 == 0) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar7) = 0;
  }
  else {
    if (*(short *)((int)&DAT_BuildingsState.buildings[0].animationActive + iVar7) != 0) {
      piVar2 = (int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar7);
      *piVar2 = *piVar2 + 1;
    }
    if ((char)DAT_BuildingDefinedData.field82_0x55d4
              [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar7)] < '\x01') {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar7) = 0;
    }
    *(int *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar7) =
         (char)DAT_BuildingDefinedData.field82_0x55d4
               [*(int *)((int)&DAT_BuildingsState.buildings[0].campgroundVclock + iVar7)] + 0x30;
  }
  piVar2 = (int *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar7);
  *piVar2 = *piVar2 + 1;
  if (3 < *(int *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar7)) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar7) = 0;
  }
  if (*(short *)((int)DAT_BuildingsState.buildings[0].workerID + iVar7) == 0) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar7) = 0;
  }
  else {
    if (*(int *)((int)&DAT_BuildingsState.buildings[0].field28_0x58 + iVar7) == 0) {
      piVar2 = (int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar7);
      *piVar2 = *piVar2 + 1;
    }
    if ((char)DAT_BuildingDefinedData.field81_0x55c0
              [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar7)] < '\x01') {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar7) = 0;
    }
    *(int *)((int)&DAT_BuildingsState.buildings[0].field21_0x3c + iVar7) =
         (char)DAT_BuildingDefinedData.field81_0x55c0
               [*(int *)((int)&DAT_BuildingsState.buildings[0].field25_0x4c + iVar7)] + 0x10;
  }
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar7) = 1;
    piVar2 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar7);
    *piVar2 = *piVar2 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar7) / 2] < '\x01')
    {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar7) = 0;
    }
    *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar7) =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar7) / 2];
    return;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar7) = 0;
  return;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::sortBuildingIDsNeedPeasantsQueue @ 0041c6f0 =================

/* Sorts the buildingID queue by their building priorities
   decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::sortBuildingIDsNeedPeasantsQueue
          (BuildingsState *this,int playerID)

{
  short sVar1;
  short sVar2;
  short sVar3;
  bool bVar4;
  short sVar5;
  int hasBurningBuilding;
  int iVar6;
  int iVar7;
  short *psVar8;
  int i;
  
  iVar6 = DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants;
  if (1 < DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants) {
    hasBurningBuilding = playerHasBurningBuilding(&DAT_BuildingsState,playerID);
    do {
      bVar4 = false;
      i = 0;
      if (iVar6 == 1 || iVar6 + -1 < 0) {
        return;
      }
      psVar8 = DAT_BuildingsState.DAT_BuildingIDsNeedPeasantsQueue;
      do {
        psVar8 = psVar8 + 1;
        sVar5 = *psVar8;
        sVar1 = psVar8[-1];
        sVar2 = DAT_BuildingsState.buildings[sVar5].idleTimerUnk;
        sVar3 = DAT_BuildingsState.buildings[sVar1].idleTimerUnk;
        if (sVar2 < sVar3) {
LAB_0041c7c3:
          bVar4 = true;
                    /* swap buildings in queue */
          *psVar8 = sVar1;
          psVar8[-1] = sVar5;
        }
        else {
          iVar6 = getBuildingPriority(&DAT_BuildingsState,
                                      (int)(short)DAT_BuildingsState.buildings[sVar1].buildingType,
                                      hasBurningBuilding);
          iVar7 = getBuildingPriority(&DAT_BuildingsState,
                                      (int)(short)DAT_BuildingsState.buildings[sVar5].buildingType,
                                      hasBurningBuilding);
          if ((iVar7 < iVar6) && (sVar2 <= sVar3)) {
            sVar5 = *psVar8;
            goto LAB_0041c7c3;
          }
        }
        i = i + 1;
      } while (i < DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants + -1);
      iVar6 = DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants;
    } while (bVar4);
  }
  return;
}


// ================= _HoldStrong::Global::UpdateOxTether @ 0041ca00 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateOxTether(void)

{
  int *piVar1;
  short sVar2;
  short sVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  
  iVar5 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  iVar6 = DAT_BuildingDefinedData.DAT_Building_Sprite_ID_Array_1
          [(short)DAT_BuildingsState.buildings[iVar5].buildingType] +
          DAT_BuildingsState.buildings[iVar5].resourceStone * 4;
  DAT_BuildingsState.buildings[iVar5].spriteID = iVar6;
  if (iVar6 != DAT_BuildingsState.buildings[iVar5].oldVisualActiveState) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,iVar5);
    iVar5 = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         (short)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].spriteID;
  }
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar5);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar6 = DAT_CurrentBuildingID;
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field39_0x84 = 0;
  }
  else {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].displayOwnerFlag = 1;
    piVar1 = &DAT_BuildingsState.buildings[iVar6].ownerFlagFrame;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [DAT_BuildingsState.buildings[iVar6].ownerFlagFrame / 2] < '\x01') {
      DAT_BuildingsState.buildings[iVar6].ownerFlagFrame = 0;
    }
    DAT_BuildingsState.buildings[iVar6].field39_0x84 =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [DAT_BuildingsState.buildings[iVar6].ownerFlagFrame / 2];
  }
  sVar2 = DAT_BuildingsState.buildings[iVar6].outpostRelatedUnk4;
  if (0 < sVar2) {
    DAT_BuildingsState.buildings[iVar6].outpostRelatedUnk4 = sVar2 + -1;
    return;
  }
  sVar2 = DAT_BuildingsState.buildings[iVar6].oxTetherRelatedUnitID;
  if (sVar2 < 1) {
    if ((DAT_BuildingsState.buildings[iVar6].workerID[0] != 0) &&
       (piVar1 = &DAT_BuildingsState.buildings[iVar6].field28_0x58, *piVar1 = *piVar1 + 1,
       99 < DAT_BuildingsState.buildings[iVar6].field28_0x58)) {
      DAT_BuildingsState.buildings[iVar6].field28_0x58 = 0;
      Map::Buildings::BuildingsState::setBuildingInitialEntryTileTry(&DAT_BuildingsState,iVar6,1);
      Map::Buildings::BuildingsState::determineBuildingEntranceFromKeepArea
                (&DAT_BuildingsState,iVar6,1,TRUE);
      sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryX;
      iVar6 = DAT_CurrentBuildingID;
      if ((sVar2 != 0) &&
         (sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryY, sVar3 != 0)) {
        iVar5 = Map::Units::UnitsState::spawnUnit
                          (&DAT_UnitsState,
                           (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner,0,
                           sVar2 * 8,sVar3 * 8,
                           (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].terrainHeightUnk
                           ,UT_QUARRYOX);
        iVar6 = DAT_CurrentBuildingID;
        if (iVar5 != 0) {
          DAT_UnitsState.units[iVar5].workplaceBuildingUID =
               DAT_BuildingsState.buildings[DAT_CurrentBuildingID].uid;
          DAT_UnitsState.units[iVar5].targetX_2 = DAT_BuildingsState.buildings[iVar6].buildingEntryX
          ;
          sVar2 = DAT_BuildingsState.buildings[iVar6].buildingEntryY;
          DAT_BuildingsState.buildings[iVar6].oxTetherRelatedUnitID = (short)iVar5;
          iVar4 = DAT_UnitsState.units[iVar5].uid;
          DAT_UnitsState.units[iVar5].targetY_2 = sVar2;
          DAT_UnitsState.units[iVar5].workplaceBuildingID_1 = (short)iVar6;
          DAT_BuildingsState.buildings[iVar6].oxTetherRelatedUnitUID = iVar4;
        }
      }
      Map::Buildings::BuildingsState::setBuildingInitialEntryTileTry(&DAT_BuildingsState,iVar6,0);
      Map::Buildings::BuildingsState::determineBuildingEntranceFromKeepArea
                (&DAT_BuildingsState,iVar6,1,FALSE);
      return;
    }
  }
  else {
    if (DAT_BuildingsState.buildings[iVar6].oxTetherRelatedUnitUID !=
        DAT_UnitsState.units[sVar2].uid) {
      DAT_BuildingsState.buildings[iVar6].oxTetherRelatedUnitID = 0;
      return;
    }
    if (DAT_UnitsState.units[sVar2].unitType == UT_BURNING_ANIMAL_BIG) {
      DAT_BuildingsState.buildings[iVar6].outpostRelatedUnk4 = 300;
    }
  }
  return;
}


// ================= _HoldStrong::Map::Buildings::BuildingsState::checkBuildingsNeedPeasants @ 00422b80 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Map::Buildings::BuildingsState::checkBuildingsNeedPeasants
          (BuildingsState *this,int playerID)

{
  ushort uVar1;
  int iVar2;
  BuildingTypeShort *pBVar3;
  int buildingID;
  
  uVar1 = DAT_TileMapState.PathConnectionLayer
          [DAT_GameState.playerDataArray[playerID].campground.tileEntry];
  buildingID = 1;
                    /* loop through all buildings of playerID, add buildingID to array if it needs
                       peasants */
  DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants = 0;
  if (1 < DAT_BuildingsState.maxBuildingsCount) {
    pBVar3 = &DAT_BuildingsState.buildings[1].buildingType;
    do {
                    /* check if 0 < building.requiredEmployeeCount && building.ownerPlayerID ==
                       playerID */
      if ((((pBVar3[-1] == BLS_NORMAL) && ((short)pBVar3[2] == playerID)) &&
          (0 < (short)pBVar3[0x65])) && ((*pBVar3 != BT_MERCENARYPOST && (*pBVar3 != BT_BARRACKS))))
      {
        buildingIsAccessible(&DAT_BuildingsState,buildingID,0);
        iVar2 = Navigation::PathFindingState::calculateCanPlayerUnitsNavigateToAreaFromArea
                          (&DAT_PathFindingState,(int)(short)pBVar3[2],
                           (int)(short)DAT_TileMapState.PathConnectionLayer
                                       [DAT_ViewportRenderState.translationMatrix
                                        [(short)pBVar3[0x17]].addXgetTile + (int)(short)pBVar3[0x16]
                                       ],(int)(short)uVar1,0);
        if (iVar2 != 0) {
          DAT_BuildingsState.DAT_BuildingIDsNeedPeasantsQueue
          [DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants] = (short)buildingID;
          DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants =
               DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants + 1;
        }
      }
      buildingID = buildingID + 1;
      pBVar3 = pBVar3 + 0x196;
    } while (buildingID < DAT_BuildingsState.maxBuildingsCount);
  }
  return;
}


// ================= _HoldStrong::Global::UpdateHuntersPost @ 00423370 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateHuntersPost(void)

{
  int *piVar1;
  byte bVar2;
  UnitTypeShort UVar3;
  short sVar4;
  short sVar5;
  int iVar6;
  bool bVar7;
  bool bVar8;
  int iVar9;
  int iVar10;
  
  bVar7 = false;
  bVar8 = false;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar10 = DAT_CurrentBuildingID;
  iVar9 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workerID[0];
  if ((iVar9 != 0) &&
     (DAT_UnitsState.units[iVar9].uid ==
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workerUID[0])) {
    bVar8 = true;
  }
  iVar9 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workerID[1];
  if (((iVar9 != 0) &&
      (DAT_UnitsState.units[iVar9].uid ==
       DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workerUID[1])) &&
     ((UVar3 = DAT_UnitsState.units[iVar9].unitType, UVar3 == UT_BURNINGMAN ||
      ((UVar3 == UT_BURNING_ANIMAL_BIG || (UVar3 == UT_BURNING_ANIMAL_SMALL)))))) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field212_0x264 = 400;
  }
  sVar4 = DAT_BuildingsState.buildings[iVar10].field212_0x264;
  if (0 < sVar4) {
    DAT_BuildingsState.buildings[iVar10].field212_0x264 = sVar4 + -1;
  }
  DAT_BuildingsState.buildings[iVar10].renderAnimation =
       (ushort)(DAT_BuildingsState.buildings[iVar10].workers[0] != 0);
  DAT_BuildingsState.buildings[iVar10].displayOwnerFlag = 1;
  if (((DAT_BuildingsState.buildings[iVar10].numberOfAnimals == 0) && (bVar8)) &&
     (DAT_BuildingsState.buildings[iVar10].field212_0x264 == 0)) {
    Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar10,0);
    Map::Buildings::BuildingsState::determineBuildingEntranceFromKeepArea
              (&DAT_BuildingsState,DAT_CurrentBuildingID,2,FALSE);
    sVar4 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryX;
    iVar10 = DAT_CurrentBuildingID;
    if (((sVar4 != 0) &&
        (sVar5 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryY, sVar5 != 0)) &&
       (iVar9 = Map::Units::UnitsState::spawnUnit
                          (&DAT_UnitsState,
                           (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner,0,
                           sVar4 * 8,sVar5 * 8,
                           (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].terrainHeightUnk
                           ,UT_HUNTERDOG), iVar10 = DAT_CurrentBuildingID, iVar9 != 0)) {
      sVar4 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryY;
      DAT_UnitsState.units[iVar9].targetX_2 =
           DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingEntryX;
      DAT_UnitsState.units[iVar9].targetY_2 = sVar4;
      Map::Buildings::BuildingsState::determineBuildingEntranceFromKeepArea
                (&DAT_BuildingsState,iVar10,1,FALSE);
      iVar10 = DAT_CurrentBuildingID;
      DAT_UnitsState.units[iVar9].workplaceBuildingUID =
           DAT_BuildingsState.buildings[DAT_CurrentBuildingID].uid;
      iVar6 = DAT_UnitsState.units[iVar9].uid;
      DAT_BuildingsState.buildings[iVar10].workerID[1] = (short)iVar9;
      DAT_UnitsState.units[iVar9].workplaceBuildingID_1 = (short)iVar10;
      DAT_UnitsState.units[iVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
      DAT_UnitsState.units[iVar9].substate = -1;
      DAT_UnitsState.units[iVar9].facingDirection = 4;
      DAT_UnitsState.units[iVar9].disappearFadeAlphaCountdown = 0x20;
      DAT_BuildingsState.buildings[iVar10].workerUID[1] = iVar6;
      DAT_UnitsState.units[iVar9].workerIndex = 1;
      DAT_UnitsState.units[iVar9].buildingID = (short)iVar10;
    }
  }
  iVar9 = iVar10 * 0x32c;
  if (DAT_BuildingsState.buildings[iVar10].renderAnimation == 0) goto LAB_004237a8;
  sVar4 = DAT_BuildingsState.buildings[iVar10].state;
  if (sVar4 == 0) {
    bVar2 = DAT_BuildingDefinedData.field51_0x4b50
            [DAT_BuildingsState.buildings[iVar10].animationIndex];
    if ('\0' < (char)bVar2) {
      DAT_BuildingsState.buildings[iVar10].animationFrame = (int)(char)bVar2;
    }
    bVar7 = (char)bVar2 < '\x01';
    sVar4 = (0x10 - DAT_BuildingsState.buildings[iVar10].animationIndex) * 2;
    DAT_BuildingsState.buildings[iVar10].field66_0xbe = sVar4;
    if (0 < sVar4) goto LAB_004236b1;
    DAT_BuildingsState.buildings[iVar10].field66_0xbe = 0;
  }
  else {
    if ((sVar4 < 1) || (6 < sVar4)) {
      if (sVar4 != 7) goto LAB_004237a8;
      bVar2 = DAT_BuildingDefinedData.field53_0x4b90
              [DAT_BuildingsState.buildings[iVar10].animationIndex];
      if ('\0' < (char)bVar2) {
        DAT_BuildingsState.buildings[iVar10].animationFrame = (int)(char)bVar2;
      }
      bVar7 = (char)bVar2 < '\x01';
      sVar4 = DAT_BuildingsState.buildings[iVar10].animationIndex * 2;
      DAT_BuildingsState.buildings[iVar10].field66_0xbe = sVar4;
      if (0x1f < sVar4) {
        DAT_BuildingsState.buildings[iVar10].field66_0xbe = 0x20;
        goto LAB_004236b9;
      }
    }
    else {
      sVar4 = DAT_BuildingsState.buildings[iVar10].animationIndex;
      if ((char)DAT_BuildingDefinedData.field52_0x4b68[sVar4] < '\x01') {
        bVar7 = true;
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,iVar10,DAT_BuildingsState.buildings[iVar10].uid,RT_MEAT,1,6,1
                  );
        iVar10 = DAT_CurrentBuildingID;
      }
      else {
        if ((DAT_BuildingsState.buildings[iVar10].animationActive != 0) && (sVar4 == 4)) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar10].x,
                     (int)(short)DAT_BuildingsState.buildings[iVar10].y,FX_HUNTER_CUT);
          iVar10 = DAT_CurrentBuildingID;
        }
        DAT_BuildingsState.buildings[iVar10].animationFrame =
             (int)(char)DAT_BuildingDefinedData.field52_0x4b68
                        [DAT_BuildingsState.buildings[iVar10].animationIndex];
      }
      iVar9 = iVar10 * 0x32c;
      DAT_BuildingsState.buildings[iVar10].field66_0xbe = 0;
    }
LAB_004236b1:
    if (!bVar7) goto LAB_004237a8;
  }
LAB_004236b9:
  *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].animationIndex + iVar9) = 0;
  sVar4 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar9 + -8);
  if (sVar4 == 0) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 1;
  }
  else if (sVar4 == 1) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 2;
  }
  else if (sVar4 == 2) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 3;
  }
  else if (sVar4 == 3) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 4;
  }
  else if (sVar4 == 4) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 5;
  }
  else if (sVar4 == 5) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 6;
  }
  else if (sVar4 == 6) {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 7;
  }
  else if (sVar4 == 7) {
    piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].field13_0x28 + iVar9);
    *piVar1 = *piVar1 + 1;
    *(undefined2 *)((int)&DAT_BuildingsState.buildings[0].field14_0x2c + iVar9) = 1;
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -8) = 0;
  }
LAB_004237a8:
  sVar4 = *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                    iVar9 + -0x62);
  if (sVar4 < 0x20) {
    if (sVar4 < 0) {
      *(undefined2 *)
       ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -0x62) = 0;
    }
  }
  else {
    *(undefined2 *)
     ((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 + iVar9 + -0x62) = 0x1f;
  }
  iVar10 = *(int *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                   iVar9 + 0x30);
  if (iVar10 == 1) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = 0x14;
  }
  else if (iVar10 == 2) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = 0x15;
  }
  else if (iVar10 == 3) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = 0x16;
  }
  else if (iVar10 == 4) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = 0x17;
  }
  else if (iVar10 == 5) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = 0x18;
  }
  else {
    *(uint *)((int)&DAT_BuildingsState.buildings[0].field20_0x38 + iVar9) = (iVar10 != 6) - 1 & 0x19
    ;
  }
  *(undefined1 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar9 + -0x33) = 0;
  if (*(short *)((int)DAT_BuildingsState.buildings[0].workerID + iVar9 + 2) == 0) {
    *(undefined2 *)((int)DAT_BuildingsState.buildings[0].workerID + iVar9 + 2) = 0;
  }
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar9) = 0;
    return;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar9) = 1;
  piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9);
  *piVar1 = *piVar1 + 1;
  if ((char)DAT_BuildingDefinedData.field177_0x7e1c
            [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) / 2] < '\x01') {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) = 0;
  }
  *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar9) =
       (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                  [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) / 2];
  return;
}


// ================= _HoldStrong::Game::GameStateStructures::processPeasantsForBuildings @ 004589e0 =================

/* Checks each player's buildings and assignes corresponding peasants if they need workers
   decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Game::GameStateStructures::processPeasantsForBuildings(GameStateStructures *this)

{
  int playerID;
  BuildingEntryInfo *pBVar1;
  
  if (DAT_GameCore.gameMode_2 != GM_SIEGE_THAT) {
    playerID = 1;
    pBVar1 = &DAT_GameState.playerDataArray[1].campground;
    do {
      if ((((0 < pBVar1[-8].id) && (0 < pBVar1->id)) &&
          (Map::Buildings::BuildingsState::updateLordLadyJesterAndGhostUnits
                     (&DAT_BuildingsState,playerID), DAT_GameCore.gameMode_2 != GM_EDITOR)) &&
         (((0 < *(int *)((int)(pBVar1 + -10) + 0x24) && (0 < *(int *)((int)(pBVar1 + -9) + 0x1c)))
          && (Map::Buildings::BuildingsState::checkBuildingsNeedPeasants
                        (&DAT_BuildingsState,playerID),
             0 < DAT_BuildingsState.DAT_CountOfBuildingsNeedPeasants)))) {
        Map::Buildings::BuildingsState::sortBuildingIDsNeedPeasantsQueue
                  (&DAT_BuildingsState,playerID);
        Map::Buildings::BuildingsState::processBuildingIDsNeedPeasantsQueue
                  (&DAT_BuildingsState,playerID);
      }
      playerID = playerID + 1;
      pBVar1 = (BuildingEntryInfo *)((int)(pBVar1 + 0x172) + 0x24);
    } while (playerID < 9);
  }
  return;
}


// ================= _HoldStrong::Game::GameStateStructures::despawnPeasantOrWorker @ 004591f0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void __thiscall
_HoldStrong::Game::GameStateStructures::despawnPeasantOrWorker
          (GameStateStructures *this,int playerID)

{
  short *psVar1;
  uint uVar2;
  int iVar3;
  uint uVar4;
  int iVar5;
  
  iVar3 = 1;
  iVar5 = 1;
  if (1 < (int)DAT_UnitsState.maxUnitCount) {
    psVar1 = &DAT_UnitsState.units[1].dying;
    do {
      if ((((psVar1[-0x10a] == ULS_NORMAL) && (*psVar1 == 0)) && (psVar1[-0x105] == playerID)) &&
         (psVar1[-0x109] == UT_PEASANT)) {
        Map::Units::UnitsState::clearHiddenFlagAndUpdatePosition(&DAT_UnitsState,iVar5);
        Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(iVar5);
        DAT_UnitsState.units[iVar5].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[iVar5].buildingID = 0;
        DAT_UnitsState.units[iVar5].updateTickTracker = 0;
        return;
      }
      iVar5 = iVar5 + 1;
      psVar1 = psVar1 + 0x248;
    } while (iVar5 < (int)DAT_UnitsState.maxUnitCount);
  }
  iVar5 = 0;
  uVar4 = 0;
  if (1 < (int)DAT_UnitsState.maxUnitCount) {
    psVar1 = &DAT_UnitsState.units[1].dying;
    do {
      if ((((psVar1[-0x10a] == ULS_NORMAL) && (*psVar1 == 0)) &&
          ((psVar1[-0x105] == playerID && ((psVar1[2] == 0 && (psVar1[-0x108] == 0)))))) &&
         (*(byte *)(psVar1 + 0x46) == 0)) {
        switch(psVar1[-0x109]) {
        case 3:
          uVar2 = 7;
          break;
        case 4:
          uVar2 = 0xf;
          break;
        default:
          goto switchD_004592c7_caseD_5;
        case 6:
          uVar2 = 3;
          break;
        case 7:
          uVar2 = 8;
          break;
        case 8:
          uVar2 = 9;
          break;
        case 10:
          uVar2 = 0xc;
          break;
        case 0xb:
          uVar2 = 4;
          break;
        case 0xc:
          uVar2 = 0xe;
          break;
        case 0xd:
          uVar2 = 2;
          break;
        case 0xe:
          uVar2 = 1;
          break;
        case 0xf:
          uVar2 = 5;
          break;
        case 0x10:
          uVar2 = 6;
          break;
        case 0x11:
          uVar2 = 0x14;
          break;
        case 0x12:
          uVar2 = 0x10;
          break;
        case 0x13:
          uVar2 = 0x11;
          break;
        case 0x14:
          uVar2 = 0x12;
          break;
        case 0x15:
          uVar2 = 0x13;
          break;
        case 0x1f:
          uVar2 = 0xb;
          break;
        case 0x20:
          uVar2 = 10;
          break;
        case 0x21:
          uVar2 = 0x16;
          break;
        case 0x22:
          uVar2 = 0x17;
          break;
        case 0x24:
          uVar2 = 0x15;
        }
        if (uVar4 < uVar2) {
          uVar4 = uVar2;
          iVar5 = iVar3;
        }
      }
switchD_004592c7_caseD_5:
      iVar3 = iVar3 + 1;
      psVar1 = psVar1 + 0x248;
    } while (iVar3 < (int)DAT_UnitsState.maxUnitCount);
    if (iVar5 != 0) {
      Map::Units::UnitsState::clearHiddenFlagAndUpdatePosition(&DAT_UnitsState,iVar5);
      Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(iVar5);
      DAT_UnitsState.units[iVar5].state.generic = US_DISAPPEAR;
      DAT_UnitsState.units[iVar5].buildingID = 0;
      DAT_UnitsState.units[iVar5].updateTickTracker = 0;
    }
  }
  return;
}


// ================= _HoldStrong::Map::Units::UnitsState::assignPeasantToBuilding @ 0052e830 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

int __thiscall
_HoldStrong::Map::Units::UnitsState::assignPeasantToBuilding
          (UnitsState *this,UnitType unitType,int buildingID,int playerID,int workerIndex)

{
  UnitStateShort UVar1;
  short sVar2;
  UnitStateUnion *pUVar3;
  int iVar4;
  
  iVar4 = 1;
                    /* Finds a valid peasant, changes them into specified workertype and assignes
                       them to building */
  if (1 < (int)DAT_UnitsState.maxUnitCount) {
    pUVar3 = &DAT_UnitsState.units[1].state;
    do {
      if ((((((short)pUVar3[-0x115].generic == playerID) && (pUVar3[-0x119].generic == UT_PEASANT))
           && (pUVar3[-0x10].generic == 0)) &&
          ((pUVar3[-0x11a].generic == ULS_NORMAL &&
           (UVar1 = pUVar3->generic, UVar1 != US_RELOAD_WEAPONUnk)))) &&
         ((UVar1 != US_AIM_WEAPONUnk && ((UVar1 != US_JESTER_ROAM_TO && (UVar1 != US_MELEE_ATTACK)))
          ))) {
        Buildings::BuildingsState::determineBuildingEntranceFromKeepArea
                  (&DAT_BuildingsState,buildingID,workerIndex + 1,FALSE);
        DAT_UnitsState.units[iVar4].workplaceBuildingID_1 = (short)buildingID;
        DAT_UnitsState.units[iVar4].workplaceBuildingUID =
             DAT_BuildingsState.buildings[buildingID].uid;
        DAT_UnitsState.units[iVar4].targetX_2 =
             DAT_BuildingsState.buildings[buildingID].buildingEntryX;
        sVar2 = DAT_BuildingsState.buildings[buildingID].buildingEntryY;
        DAT_UnitsState.units[iVar4].unitTypeToChangeInto = (undefined2)unitType;
        DAT_UnitsState.units[iVar4].targetY_2 = sVar2;
        DAT_UnitsState.units[iVar4].state_2 = 0;
        Buildings::BuildingsState::determineBuildingEntranceFromKeepArea
                  (&DAT_BuildingsState,buildingID,1,FALSE);
        DAT_UnitsState.units[iVar4].state.generic = US_JESTER_ROAM_TO;
        DAT_UnitsState.units[iVar4].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[iVar4].engineerManningSiegeStateRef_checkType = 1;
        DAT_UnitsState.units[iVar4].cachedState = US_DETERMINE_NEXT_STATEUnk;
        DAT_UnitsState.units[iVar4].isDisappearingUnk = 1;
        return iVar4;
      }
      iVar4 = iVar4 + 1;
      pUVar3 = pUVar3 + 0x248;
    } while (iVar4 < (int)DAT_UnitsState.maxUnitCount);
  }
  return 0;
}


// ================= _HoldStrong::Global::UpdatePeasant @ 0053eaa0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdatePeasant(void)

{
  int *piVar1;
  byte *pbVar2;
  short *psVar3;
  byte bVar4;
  UnitStateShort UVar5;
  short sVar6;
  int iVar7;
  BOOLEnum BVar8;
  uint uVar9;
  uint uVar10;
  int iVar11;
  int iVar12;
  int playerID;
  bool bVar13;
  undefined6 uVar14;
  
  uVar10 = DAT_CurrentUnitSlotID;
  playerID = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
  iVar7 = DAT_GameState.playerDataArray[playerID].campground.id;
  piVar1 = &DAT_GameState.playerDataArray[playerID].availablePeasantsOrHousedPeasants;
  *piVar1 = *piVar1 + 1;
  Map::Units::UnitsState::clearHiddenFlagAndUpdatePosition(&DAT_UnitsState,uVar10);
  uVar10 = DAT_CurrentUnitSlotID;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].calculatedOwnerPlayerIndex =
       DAT_UnitsState.units[DAT_CurrentUnitSlotID].fixedRng & 7;
  UVar5 = DAT_UnitsState.units[uVar10].state.generic;
  if (UVar5 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar10].facingDirection = 4;
    DAT_UnitsState.units[uVar10].tribeID = 0;
    DAT_UnitsState.units[uVar10].animationSpeed = 2;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    sVar6 = DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected;
    piVar1 = &DAT_GameState.playerDataArray[playerID].availablePeasantsAtFire;
    *piVar1 = *piVar1 + 1;
    DAT_UnitsState.units[uVar10].gfxNumber = (int)sVar6 / 2 + 0x81;
    if (DAT_UnitsState.units[uVar10].isDisappearingUnk != 0) {
      piVar1 = &DAT_GameState.playerDataArray[playerID].count;
      *piVar1 = *piVar1 + 1;
      DAT_UnitsState.units[uVar10].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x20;
      DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType = 0xff;
      DAT_UnitsState.units[uVar10].cachedState = US_RELOAD_WEAPONUnk;
      return;
    }
    iVar7 = Game::GameStateStructures::moveUnitAroundCampfire
                      (&DAT_GameState,uVar10,
                       DAT_GameState.playerDataArray[playerID].availablePeasantsOrHousedPeasants);
    if (iVar7 == -1) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
      return;
    }
    iVar7 = Game::GameStateStructures::moveUnitAroundCampfire
                      (&DAT_GameState,DAT_CurrentUnitSlotID,
                       DAT_GameState.playerDataArray[playerID].availablePeasantsOrHousedPeasants);
    uVar10 = DAT_CurrentUnitSlotID;
    if (0 < iVar7) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].idInTribe =
           (short)DAT_GameState.playerDataArray[playerID].availablePeasantsOrHousedPeasants;
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].targetX_2,
                 (int)DAT_UnitsState.units[uVar10].targetY_2,0);
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_LOOK_AROUNDUnk;
      return;
    }
LAB_0053f215:
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar10].state.generic = US_STAND_UPUnk;
    DAT_UnitsState.units[uVar10].substate = -1;
    return;
  }
  if (UVar5 == US_RELOAD_WEAPONUnk) {
    piVar1 = &DAT_GameState.playerDataArray[playerID].count;
    *piVar1 = *piVar1 + 1;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar8 == FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar10].isDisappearingUnk = 0;
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar10].state.generic = US_AIM_WEAPONUnk;
    DAT_UnitsState.units[uVar10].facingDirection = 0;
    return;
  }
  if (UVar5 == US_AIM_WEAPONUnk) {
    DAT_UnitsState.units[uVar10].animationSpeed = 2;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar10].seated = 0;
    iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.useWeapon
                        [DAT_UnitsState.units[uVar10].animationCycleNumber];
    piVar1 = &DAT_GameState.playerDataArray[playerID].count;
    *piVar1 = *piVar1 + 1;
    DAT_UnitsState.units[uVar10].animationFrame = iVar11;
    if (iVar11 < 1) {
      DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
      DAT_UnitHasBecomeIdle = 1;
      return;
    }
    sVar6 = DAT_BuildingsState.buildings[iVar7].orientation;
    uVar9 = (uint)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected;
    if (sVar6 == 4) {
      uVar9 = uVar9 + 4;
    }
    else {
      if (sVar6 == 2) {
        uVar9 = uVar9 + 6 & 0x80000007;
        if ((int)uVar9 < 0) {
          uVar9 = (uVar9 - 1 | 0xfffffff8) + 1;
        }
        DAT_UnitsState.units[uVar10].gfxNumber = (int)uVar9 / 2 + 0x155 + iVar11 * 4;
        goto LAB_0053ed2a;
      }
      if (sVar6 == 6) {
        uVar9 = uVar9 + 2 & 0x80000007;
        if ((int)uVar9 < 0) {
          uVar9 = (uVar9 - 1 | 0xfffffff8) + 1;
        }
        DAT_UnitsState.units[uVar10].gfxNumber = (int)uVar9 / 2 + 0x155 + iVar11 * 4;
        goto LAB_0053ed2a;
      }
    }
    uVar9 = uVar9 & 0x80000007;
    if ((int)uVar9 < 0) {
      uVar9 = (uVar9 - 1 | 0xfffffff8) + 1;
    }
    DAT_UnitsState.units[uVar10].gfxNumber = (int)uVar9 / 2 + 0x155 + iVar11 * 4;
LAB_0053ed2a:
    if (DAT_UnitHasBecomeIdle == 0) {
      return;
    }
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
    return;
  }
  if (UVar5 == US_MOVE_TO_DESTINATION) {
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    if (DAT_UnitsState.units[uVar10].moveInstructionSpeedDelayTracker == 0) {
      DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    }
    else {
      DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
      if (0x46 < DAT_UnitsState.units[uVar10].moveInstructionSpeedDelayTracker) {
        DAT_UnitsState.units[uVar10].stateBasedSpeed = -1;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
        goto LAB_0053edfa;
      }
    }
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
LAB_0053edfa:
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar8 == FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar10].state = (UnitStateUnion)DAT_UnitsState.units[uVar10].cachedState;
    return;
  }
  if (UVar5 == 0x6c) {
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    return;
  }
  if (UVar5 == US_JESTER_ROAM_TO) {
    pbVar2 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
    *pbVar2 = *pbVar2 + DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType;
    if ((char)*pbVar2 < '\0') {
      DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
    }
    else if ('\x1f' < (char)DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown) {
      DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x1f;
    }
    if (DAT_UnitsState.units[uVar10].cachedState == US_RELOAD_WEAPONUnk) {
      piVar1 = &DAT_GameState.playerDataArray[playerID].count;
      *piVar1 = *piVar1 + 1;
    }
    if (('\0' < (char)DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType) &&
       (DAT_UnitsState.units[uVar10].isDisappearingUnk != 0)) {
      switch(DAT_UnitsState.units[uVar10].unitTypeToChangeInto) {
      case UT_TUNNELER:
      case UT_E_ARCHER:
      case UT_E_XBOW:
      case UT_E_SPEAR:
      case UT_E_PIKE:
      case UT_E_MACE:
      case UT_E_SWORD:
      case UT_E_KNIGHT:
      case UT_E_LADDER:
      case UT_E_ENGINEER:
      case UT_E_MONK:
      case UT_S_CATAPULT:
      case UT_S_TOWER:
      case UT_S_BATTERINGRAM:
      case UT_S_SHIELD:
      case UT_S_BALLISTA:
      case UT_A_ARCHER:
      case UT_A_SLAVE:
      case UT_A_SLINGER:
      case UT_A_ASSASSIN:
      case UT_A_HARCHER:
      case UT_A_SWORDSMAN:
      case UT_A_FIRETHROWER:
      case UT_S_FBALLISTA:
        piVar1 = &DAT_GameState.playerDataArray[playerID].count_2;
        *piVar1 = *piVar1 + 1;
      }
    }
    psVar3 = &DAT_UnitsState.units[uVar10].updateTickTracker;
    *psVar3 = *psVar3 + 1;
    if (DAT_UnitsState.units[uVar10].updateTickTracker < 0x21) {
      return;
    }
    DAT_UnitsState.units[uVar10].updateTickTracker = 0;
    DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar10].state = (UnitStateUnion)DAT_UnitsState.units[uVar10].cachedState;
    bVar4 = DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType;
    if ((char)bVar4 < '\0') {
      if (DAT_UnitsState.units[uVar10].isDisappearingUnk == 0) {
        return;
      }
      Map::Buildings::BuildingsState::prepareCampgroundCoords(&DAT_BuildingsState,playerID);
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,DAT_CurrentUnitSlotID,DAT_BuildingsState.DAT_TempXOffset,
                 DAT_BuildingsState.DAT_TempYOffset,0);
      return;
    }
    if ((char)bVar4 < '\x01') {
      return;
    }
    if (DAT_UnitsState.units[uVar10].isDisappearingUnk == 0) {
      return;
    }
    DAT_UnitsState.units[uVar10].logicalState = ULS_TRANSITIONING;
    DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x20;
    return;
  }
  if (UVar5 == US_DISAPPEAR) {
    pbVar2 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
    *pbVar2 = *pbVar2 + 1;
    if (' ' < (char)DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown) {
      DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x20;
    }
    psVar3 = &DAT_UnitsState.units[uVar10].updateTickTracker;
    *psVar3 = *psVar3 + 1;
    if (DAT_UnitsState.units[uVar10].updateTickTracker < 0x21) {
      return;
    }
    DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
    return;
  }
  if (UVar5 == US_DEATH_01) {
    DAT_UnitsState.units[uVar10].facingDirection = 0;
    DAT_UnitsState.units[uVar10].animationSpeed = 2;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       ANIM_Frames_UnitDeath[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar7;
    if (iVar7 < 1) {
      DAT_UnitsState.units[uVar10].gfxNumber = 0x1a0;
      DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
      DAT_UnitsState.units[uVar10].updateTickTracker = 0;
      DAT_UnitHasBecomeIdle = 1;
      return;
    }
    iVar7 = iVar7 + 0x188;
LAB_0053f094:
    bVar13 = DAT_UnitHasBecomeIdle == 0;
    DAT_UnitsState.units[uVar10].gfxNumber = iVar7;
    if (bVar13) {
      return;
    }
    DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
    DAT_UnitsState.units[uVar10].updateTickTracker = 0;
    return;
  }
  if (UVar5 == US_DEATH_03) {
    DAT_UnitsState.units[uVar10].facingDirection = 0;
    DAT_UnitsState.units[uVar10].animationSpeed = 2;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       ANIM_Frames_UnitDeath[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar7;
    if (iVar7 < 1) {
      DAT_UnitsState.units[uVar10].gfxNumber = 0x1b8;
      DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
      DAT_UnitsState.units[uVar10].updateTickTracker = 0;
      DAT_UnitHasBecomeIdle = 1;
      return;
    }
    iVar7 = iVar7 + 0x1a0;
    goto LAB_0053f094;
  }
  uVar14 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar10);
  sVar6 = (short)((uint6)uVar14 >> 0x20);
  if ((int)uVar14 != 0) {
    DAT_UnitsState.units[uVar10].facingDirection = 0;
    DAT_UnitsState.units[uVar10].animationSpeed = 2;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       ANIM_Frames_UnitDeath[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar7;
    if (iVar7 < 1) {
      DAT_UnitsState.units[uVar10].gfxNumber = 0x1d0;
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      bVar13 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar10].gfxNumber = iVar7 + 0x1b8;
      if (bVar13) {
        return;
      }
    }
    DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
    DAT_UnitsState.units[uVar10].updateTickTracker = 0;
    return;
  }
  if (sVar6 == 7) {
    psVar3 = &DAT_BuildingsState.buildings[iVar7].field220_0x272;
    *psVar3 = *psVar3 + 1;
    piVar1 = &DAT_GameState.playerDataArray[playerID].idlePeasantsCount;
    *piVar1 = *piVar1 + 1;
    piVar1 = &DAT_GameState.playerDataArray[playerID].availablePeasantsAtFire;
    *piVar1 = *piVar1 + 1;
    iVar7 = DAT_GameState.playerDataArray[playerID].availablePeasantsOrHousedPeasants;
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    iVar7 = Game::GameStateStructures::moveUnitAroundCampfire(&DAT_GameState,uVar10,iVar7);
    uVar10 = DAT_CurrentUnitSlotID;
    if (iVar7 == -1) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
    }
    BVar8 = Map::Units::UnitsState::getDestination2EqualsGivenCoordinates
                      (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].targetX_2,
                       (int)DAT_UnitsState.units[uVar10].targetY_2);
    if (BVar8 != FALSE) {
      DAT_UnitsState.units[uVar10].idInTribe =
           (short)DAT_GameState.playerDataArray[playerID].availablePeasantsOrHousedPeasants;
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].targetX_2,
                 (int)DAT_UnitsState.units[uVar10].targetY_2,0);
      uVar10 = DAT_CurrentUnitSlotID;
    }
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar8 == FALSE) {
      return;
    }
    goto LAB_0053f215;
  }
  if (sVar6 != 8) {
    return;
  }
  sVar6 = DAT_UnitsState.units[uVar10].field41_0x56;
  piVar1 = &DAT_GameState.playerDataArray[playerID].idlePeasantsCount;
  *piVar1 = *piVar1 + 1;
  piVar1 = &DAT_GameState.playerDataArray[playerID].availablePeasantsAtFire;
  *piVar1 = *piVar1 + 1;
  psVar3 = &DAT_BuildingsState.buildings[iVar7].field219_0x270;
  *psVar3 = *psVar3 + 1;
  DAT_UnitsState.units[uVar10].facingDirection = sVar6;
  DAT_UnitsState.units[uVar10].animationSpeed = 2;
  DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
  if (DAT_UnitsState.units[uVar10].substate == -1) {
    DAT_UnitsState.units[uVar10].substate = 0x66;
  }
  sVar6 = DAT_UnitsState.units[uVar10].substate;
  if (sVar6 == 0x66) {
    DAT_UnitsState.units[uVar10].seated = 0;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field233_0x451c[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) {
LAB_0053f484:
      DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x7d + iVar12 * 4;
      goto LAB_0053f71c;
    }
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x81;
  }
  else if (sVar6 == 0x67) {
    DAT_UnitsState.units[uVar10].seated = 0;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field234_0x45ac[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) {
LAB_0053f4d3:
      DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x7d + iVar12 * 4;
      goto LAB_0053f71c;
    }
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x81;
  }
  else if (sVar6 == 0x65) {
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field235_0x4610[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) {
LAB_0053f435:
      DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x7d + iVar12 * 4;
      goto LAB_0053f71c;
    }
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xad;
    DAT_UnitsState.units[uVar10].seated = 1;
  }
  else if (sVar6 == 100) {
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field236_0x4638[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) goto LAB_0053f484;
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x81;
    DAT_UnitsState.units[uVar10].seated = 0;
  }
  else if (sVar6 == 0x6a) {
    DAT_UnitsState.units[uVar10].seated = 1;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field237_0x466c[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) goto LAB_0053f4d3;
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xad;
  }
  else if (sVar6 == 0x6b) {
    DAT_UnitsState.units[uVar10].seated = 1;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field238_0x46c4[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) goto LAB_0053f435;
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xad;
  }
  else if (sVar6 == 0x6e) {
    DAT_UnitsState.units[uVar10].seated = 1;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field239_0x4724[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) goto LAB_0053f484;
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xad;
  }
  else if (sVar6 == 0x6f) {
    DAT_UnitsState.units[uVar10].seated = 1;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field240_0x4794[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) goto LAB_0053f4d3;
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xad;
  }
  else if (sVar6 == 0x72) {
    DAT_UnitsState.units[uVar10].seated = 0;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field241_0x4804[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) {
LAB_0053f60a:
      DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xb1 + iVar12 * 4;
      goto LAB_0053f71c;
    }
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xb5;
  }
  else if (sVar6 == 0x73) {
    DAT_UnitsState.units[uVar10].seated = 0;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field242_0x485c[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) {
      DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xb1 + iVar12 * 4;
      goto LAB_0053f71c;
    }
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xb5;
  }
  else if (sVar6 == 0x74) {
    DAT_UnitsState.units[uVar10].seated = 0;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field243_0x489c[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) {
      DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xb1 + iVar12 * 4;
      goto LAB_0053f71c;
    }
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xb5;
  }
  else if (sVar6 == 0x75) {
    DAT_UnitsState.units[uVar10].seated = 0;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field244_0x4904[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if (0 < iVar12) goto LAB_0053f60a;
    DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xb5;
  }
  else if (sVar6 == 0x76) {
    DAT_UnitsState.units[uVar10].seated = 0;
    iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
    if ((DAT_UnitsState.units[uVar10].fixedRng & 1) != 0) {
      iVar11 = iVar11 + 1;
    }
    if (3 < iVar11) {
      iVar11 = 0;
    }
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field245_0x498c[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar12;
    if (iVar12 < 1) {
      DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x141;
    }
    else {
      DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x13d + iVar12 * 4;
LAB_0053f71c:
      if (DAT_UnitHasBecomeIdle == 0) {
        return;
      }
    }
  }
  else {
    if (sVar6 == 0x77) {
      DAT_UnitsState.units[uVar10].seated = 0;
      iVar12 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
      iVar11 = iVar12 + 1;
      if (3 < iVar11) {
        iVar11 = 0;
      }
      if ((DAT_UnitsState.units[uVar10].fixedRng & 1) == 0) {
        DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x155;
      }
      else {
        DAT_UnitsState.units[uVar10].gfxNumber = iVar12 + 0x155;
      }
      goto LAB_0053f71c;
    }
    if (sVar6 == 0x78) {
      DAT_UnitsState.units[uVar10].seated = 0;
      iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field246_0x49c4[DAT_UnitsState.units[uVar10].animationCycleNumber];
      DAT_UnitsState.units[uVar10].animationFrame = iVar12;
      iVar11 = (int)DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected / 2;
      if (0 < iVar12) {
        DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xed + iVar12 * 4;
        goto LAB_0053f71c;
      }
      DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0xf1;
    }
    else if (DAT_UnitsState.units[uVar10].animationCycleNumber < 0x11) goto LAB_0053f71c;
  }
  DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
  DAT_UnitHasBecomeIdle = 0;
  if (DAT_UnitsState.units[uVar10].workplaceBuildingUID != DAT_BuildingsState.buildings[iVar7].uid)
  {
    DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
  }
  if ((int)DAT_UnitsState.units[uVar10].idInTribe !=
      DAT_GameState.playerDataArray[playerID].availablePeasantsOrHousedPeasants) {
    DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
  }
  sVar6 = DAT_BuildingsState.buildings[iVar7].field221_0x274;
  if (sVar6 == 1) {
    DAT_UnitsState.units[uVar10].substate = 0x66;
  }
  else if (sVar6 == 2) {
    if (DAT_UnitsState.units[uVar10].seated == 0) {
      DAT_UnitsState.units[uVar10].substate = (DAT_UnitsState.units[uVar10].substate == 0x66) + 0x66
      ;
    }
    else {
      DAT_UnitsState.units[uVar10].substate = 100;
    }
  }
  else if (sVar6 == 4) {
    DAT_UnitsState.units[uVar10].substate =
         (-(ushort)(DAT_UnitsState.units[uVar10].seated != 0) & 0xffec) + 0x78;
  }
  else {
    if (sVar6 == 3) {
      if (DAT_UnitsState.units[uVar10].seated == 0) {
        DAT_UnitsState.units[uVar10].substate = 0x65;
        goto LAB_0053f8b2;
      }
      sVar6 = (DAT_UnitsState.units[uVar10].substate == 0x6a) + 0x6a;
    }
    else {
      if ((sVar6 != 5) && (sVar6 != 6)) goto LAB_0053f8b2;
      if (*(short *)&DAT_UnitsState.units[uVar10].field_0x38e == 0) {
        if (DAT_UnitsState.units[uVar10].seated == 0) {
          DAT_UnitsState.units[uVar10].substate = 0x65;
          goto LAB_0053f8b2;
        }
        sVar6 = DAT_UnitsState.units[uVar10].substate;
        if (sVar6 == 0x6a) {
          DAT_UnitsState.units[uVar10].substate = 0x6e;
          goto LAB_0053f8b2;
        }
        sVar6 = (-(ushort)(sVar6 != 0x6e) & 0xfffb) + 0x6f;
      }
      else {
        if (DAT_UnitsState.units[uVar10].seated != 0) {
          DAT_UnitsState.units[uVar10].substate = 100;
          goto LAB_0053f8b2;
        }
        sVar6 = DAT_UnitsState.units[uVar10].substate;
        if (sVar6 == 0x72) {
          DAT_UnitsState.units[uVar10].substate = 0x73;
          goto LAB_0053f8b2;
        }
        if (sVar6 == 0x73) {
          DAT_UnitsState.units[uVar10].substate = 0x74;
          goto LAB_0053f8b2;
        }
        sVar6 = (-(ushort)(sVar6 != 0x74) & 0xfffd) + 0x75;
      }
    }
    DAT_UnitsState.units[uVar10].substate = sVar6;
  }
LAB_0053f8b2:
  if (DAT_TileMapState.PathConnectionLayer[DAT_UnitsState.units[uVar10].tile] != 0) {
    return;
  }
  DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
  DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
  DAT_UnitsState.units[uVar10].updateTickTracker = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateOx @ 0053f940 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateOx(void)

{
  int *piVar1;
  short *psVar2;
  byte *pbVar3;
  short sVar4;
  UnitStateShort UVar5;
  ushort uVar6;
  ushort uVar7;
  DestinationNeededEnumShort DVar8;
  uint uVar9;
  GameModeInt GVar10;
  int iVar11;
  BOOLEnum BVar12;
  int iVar13;
  uint uVar14;
  bool bVar15;
  undefined6 uVar16;
  
  uVar9 = DAT_CurrentUnitSlotID;
  iVar13 = DAT_CurrentUnitSlotID * 0x490;
  iVar11 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  sVar4 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
  if ((iVar11 == 0) ||
     (DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingUID !=
      DAT_BuildingsState.buildings[iVar11].uid)) {
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
  }
  GVar10 = DAT_GameSynchronyState.currentGameMode;
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_UnitsState.units[uVar9].movementSpeed = 1;
  }
  piVar1 = &DAT_GameState.playerDataArray[sVar4].nonInteractiveCitizenCountUnk;
  *piVar1 = *piVar1 + 1;
  DAT_UnitsState.units[uVar9].calculatedOwnerPlayerIndex = 0;
  uVar14 = DAT_CurrentUnitSlotID;
  UVar5 = DAT_UnitsState.units[uVar9].state.generic;
  if (UVar5 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar9].animationSpeed = 4;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    if (DAT_UnitsState.units[uVar9].resourceToDeposit < 8) {
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      DAT_UnitsState.units[uVar9].state.generic = 3;
      return;
    }
    iVar11 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                       (&DAT_BuildingsState,RT_STONE,1,(int)DAT_UnitsState.units[uVar9].owner);
    iVar13 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar11,1);
    uVar9 = DAT_CurrentUnitSlotID;
    if (iVar13 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar11;
      DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar11].uid;
      BVar12 = Map::Units::UnitsState::setDestinationForUnit
                         (&DAT_UnitsState,uVar9,
                          (int)DAT_BuildingsState.buildings[iVar11].buildingEntryX,
                          (int)DAT_BuildingsState.buildings[iVar11].buildingEntryY,0);
      uVar9 = DAT_CurrentUnitSlotID;
      if (BVar12 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_NEEDED;
        DAT_UnitsState.units[uVar9].state.generic = 3;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
      DAT_UnitsState.units[uVar9].moveInstructionSpeedDelayTracker = 0x50;
      return;
    }
  }
  else {
    if (UVar5 == US_RELOAD_WEAPONUnk) {
      uVar6 = DAT_BuildingsState.buildings[iVar11].y;
      uVar7 = DAT_BuildingsState.buildings[iVar11].x;
      DAT_UnitsState.units[uVar9].animationSpeed = 4;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      Map::Navigation::DirectionAlgorithmState::calculateOrientation
                (&DAT_DirectionAlgorithmState,(int)DAT_UnitsState.units[uVar9].x,
                 (int)DAT_UnitsState.units[uVar9].y,(int)(short)uVar7,(int)(short)uVar6);
      uVar9 = DAT_CurrentUnitSlotID;
      if (DAT_DirectionAlgorithmState.orientation == 0xf) {
        DAT_DirectionAlgorithmState.orientation = 4;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection =
           (short)DAT_DirectionAlgorithmState.orientation;
      iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field250_0x4b1c[DAT_UnitsState.units[uVar9].animationCycleNumber];
      DAT_UnitsState.units[uVar9].animationFrame = iVar11;
      if (iVar11 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber =
             DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0x101;
      }
      else {
        bVar15 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar9].gfxNumber =
             DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0xf9 + iVar11 * 8;
        if (bVar15) {
          if (DAT_UnitsState.units[uVar9].resourceToDeposit < 8) {
            return;
          }
          if (DAT_UnitsState.units[uVar9].field296_0x3f2 != 0) {
            return;
          }
          DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
          DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
          DAT_UnitHasBecomeIdle = 0;
          DAT_UnitsState.units[uVar9].field296_0x3f2 = 1;
          return;
        }
      }
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      DAT_UnitHasBecomeIdle = 0;
      DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
      return;
    }
    if (UVar5 == US_IDLEUnk) {
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      DAT_UnitsState.units[uVar9].movementSpeed = 3;
      if (GVar10 != GM_SOLITARY) {
        DAT_UnitsState.units[uVar9].movementSpeed = 1;
      }
      DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
      sVar4 = DAT_UnitsState.units[uVar9].moveInstructionSpeedDelayTracker;
      if (sVar4 != 0) {
        DAT_UnitsState.units[uVar9].moveInstructionSpeedDelayTracker = sVar4 + -1;
        DAT_UnitsState.units[uVar9].stateBasedSpeed = -1;
        psVar2 = &DAT_UnitsState.units[uVar9].movementSpeed;
        *psVar2 = *psVar2 + 5;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
        return;
      }
      BVar12 = Map::Units::UnitsState::hasUnitReachedDestination
                         (&DAT_UnitsState,DAT_CurrentUnitSlotID);
      if (BVar12 != FALSE) {
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        DAT_UnitsState.units[uVar9].state.generic = 2;
        return;
      }
    }
    else {
      if (UVar5 == 2) {
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        DAT_UnitsState.units[uVar9].field296_0x3f2 = 0;
        if (DAT_UnitsState.units[uVar9].resourceToDeposit < 1) {
          iVar11 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                             (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
          uVar9 = DAT_CurrentUnitSlotID;
          if (iVar11 == 0) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
            return;
          }
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
          DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
          DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
          DAT_UnitsState.units[uVar9].moveInstructionSpeedDelayTracker = 2;
          return;
        }
        iVar11 = Map::Buildings::BuildingsState::canBuildingStoreTheAmount
                           (&DAT_BuildingsState,
                            (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID,RT_STONE,
                            0x30);
        if (iVar11 != 0) {
          Map::Buildings::BuildingsState::addResourceToStockpile
                    (&DAT_BuildingsState,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                     DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_STONE,1,0x30,1);
          uVar9 = DAT_CurrentUnitSlotID;
          piVar1 = DAT_GameSynchronyState.finalResults.finalStoneProduced +
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
          *piVar1 = *piVar1 + 1;
          psVar2 = &DAT_UnitsState.units[uVar9].resourceToDeposit;
          *psVar2 = *psVar2 + -1;
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                     (int)DAT_UnitsState.units[uVar9].y,FX_STOCK_STONE);
          return;
        }
        iVar11 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                           (&DAT_BuildingsState,RT_STONE,1,
                            (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
        iVar13 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar11,1);
        if (iVar13 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
          return;
        }
        BVar12 = Map::Units::UnitsState::setDestinationForUnit
                           (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                            (int)DAT_BuildingsState.buildings[iVar11].buildingEntryX,
                            (int)DAT_BuildingsState.buildings[iVar11].buildingEntryY,0);
        uVar9 = DAT_CurrentUnitSlotID;
        if (BVar12 == FALSE) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
          return;
        }
        iVar13 = DAT_BuildingsState.buildings[iVar11].uid;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar11;
        DAT_UnitsState.units[uVar9].targetUID = iVar13;
        return;
      }
      if (UVar5 == 3) {
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        DAT_UnitsState.units[uVar9].movementSpeed = 3;
        if (GVar10 != GM_SOLITARY) {
          DAT_UnitsState.units[uVar9].movementSpeed = 1;
        }
        DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
        DVar8 = DAT_UnitsState.units[uVar9].destinationNeeded;
        if (DVar8 == DNE_DESTINATION_NEEDED) {
          BVar12 = Map::Units::UnitsState::setDestinationForUnit
                             (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                              (int)DAT_UnitsState.units[uVar9].targetX_2,
                              (int)DAT_UnitsState.units[uVar9].targetY_2,0);
          iVar13 = DAT_CurrentUnitSlotID * 0x490;
          if (BVar12 == FALSE) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded =
                 DNE_OX_SPECIFIC_COUNTDOWN;
          }
          else {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded =
                 DNE_DESTINATION_HAS_BEEN_SET;
          }
        }
        else if (1 < (short)DVar8) {
          DAT_UnitsState.units[uVar9].destinationNeeded = DVar8 - DNE_DESTINATION_NEEDED;
        }
                    /* someBreaktakingCountdown == 0 */
        if (*(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar13 + 0x60) == 0) {
          sVar4 = *(short *)(DAT_UnitsState.units[0].pathPlanStart + iVar13 + 400);
          if (sVar4 != 0) {
            *(short *)(DAT_UnitsState.units[0].pathPlanStart + iVar13 + 400) = sVar4 + -1;
            *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar13 + -0x56) =
                 0xffff;
            *(undefined4 *)((int)&DAT_UnitsState.units[0].field_0x30_animRelated + iVar13) = 0;
            return;
          }
          BVar12 = Map::Units::UnitsState::hasUnitReachedDestination
                             (&DAT_UnitsState,DAT_CurrentUnitSlotID);
          if (BVar12 != FALSE) {
            *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar13 + -0x4c) = 0;
            *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar13 + -100) = 0;
                    /* state = 4 */
            *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar13 + -0x54) = 4;
            return;
          }
        }
      }
      else {
        if (UVar5 == 0x6c) {
          DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
          DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
          return;
        }
        uVar16 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState
                           (DAT_CurrentUnitSlotID);
        if ((int)uVar16 == 0) {
          if ((short)((uint6)uVar16 >> 0x20) == 0x6e) {
            pbVar3 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
            *pbVar3 = *pbVar3 + 1;
            if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
              DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
            }
            psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
            *psVar2 = *psVar2 + 1;
            if (0x20 < DAT_UnitsState.units[uVar9].updateTickTracker) {
              DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
              return;
            }
          }
          else {
            DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
            Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar14);
          }
        }
        else {
          DAT_UnitsState.units[uVar9].facingDirection = 0;
          DAT_UnitsState.units[uVar9].animationSpeed = 4;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          DAT_UnitsState.units[uVar9].animationFrame =
               (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field251_0x4bc4[DAT_UnitsState.units[uVar9].animationCycleNumber];
          if ((DAT_UnitsState.units[uVar9].animationCycleNumber == 1) &&
             (DAT_UnitsState.units[uVar9].animationCycleNumberHasJustIncremented != FALSE)) {
            Audio::SFX::SFXState::playSFXAtLocation
                      (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                       (int)DAT_UnitsState.units[uVar9].y,FX_OX_DIE);
            uVar14 = DAT_CurrentUnitSlotID;
          }
          iVar11 = DAT_UnitsState.units[uVar14].animationFrame;
          if (iVar11 < 1) {
            DAT_UnitsState.units[uVar14].gfxNumber = 0x14c;
            DAT_UnitHasBecomeIdle = 1;
          }
          else {
            DAT_UnitsState.units[uVar14].gfxNumber = iVar11 + 0x140;
          }
          if (DAT_UnitsState.units[uVar14].resourceToDeposit != 0) {
            piVar1 = &DAT_UnitsState.units[uVar14].gfxNumber;
            *piVar1 = *piVar1 + 0xc;
          }
          if (DAT_UnitHasBecomeIdle != 0) {
            DAT_UnitsState.units[uVar14].state.generic = US_DISAPPEAR;
            return;
          }
        }
      }
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateMiner @ 005401d0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateMiner(void)

{
  byte *pbVar1;
  short *psVar2;
  short sVar3;
  uint unitID;
  BOOLEnum BVar4;
  int iVar5;
  UnitStateShort UVar6;
  int iVar7;
  bool bVar8;
  undefined8 uVar9;
  
  unitID = DAT_CurrentUnitSlotID;
  sVar3 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  iVar7 = 0;
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementSpeed = 1;
  }
  UVar6 = DAT_UnitsState.units[unitID].state.generic;
  if (UVar6 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[unitID].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[unitID].field_0x30_animRelated = 0x10;
    if (DAT_UnitsState.units[unitID].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[unitID].goToRallyPoint != 0) {
        DAT_UnitsState.units[unitID].goToRallyPoint = 0;
        DAT_UnitsState.units[unitID].state.generic = 2;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,unitID,(int)DAT_UnitsState.units[unitID].targetX_2,
                   (int)DAT_UnitsState.units[unitID].targetY_2,0);
        return;
      }
    }
    else {
      pbVar1 = &DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[unitID].isDisappearingUnk = 0;
        return;
      }
    }
  }
  else {
    if (UVar6 == US_IDLEUnk) {
      DAT_UnitsState.units[unitID].animationCycleNumber = 0;
      DAT_BuildingsState.buildings[sVar3].workers[DAT_UnitsState.units[unitID].workerIndex] =
           (short)unitID;
      return;
    }
    if (UVar6 == 2) {
      DAT_UnitsState.units[unitID].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[unitID].field_0x30_animRelated = 0x10;
      BVar4 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,unitID);
      if (BVar4 == FALSE) {
        return;
      }
      Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,unitID);
      DAT_UnitsState.units[unitID].state.generic = US_IDLEUnk;
      return;
    }
    if (UVar6 == 0x6c) {
      DAT_UnitsState.units[unitID].stateBasedSpeed = 0;
      DAT_UnitsState.units[unitID].field_0x30_animRelated = 0;
      DAT_UnitsState.units[unitID].animationSheetFrameOffset = 1;
      return;
    }
    if (UVar6 == US_DISAPPEAR) {
      pbVar1 = &DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 + 1;
      if (' ' < (char)DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown) {
        DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown = 0x20;
      }
      psVar2 = &DAT_UnitsState.units[unitID].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[unitID].updateTickTracker < 0x21) {
        return;
      }
      DAT_UnitsState.units[unitID].logicalState = ULS_REMOVE;
      if (DAT_UnitsState.units[unitID].killedFlagUnk != 0) {
        return;
      }
      Game::GameStateStructures::setLastEncounteredTroopUnit
                (&DAT_GameState,(int)DAT_UnitsState.units[unitID].owner,unitID);
      return;
    }
    if (UVar6 == US_DEATH_01) {
      DAT_UnitsState.units[unitID].facingDirection = 0;
      DAT_UnitsState.units[unitID].animationSpeed = 2;
      DAT_UnitsState.units[unitID].field_0x30_animRelated = 0;
      iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Frames_UnitDeath[DAT_UnitsState.units[unitID].animationCycleNumber];
      DAT_UnitsState.units[unitID].animationFrame = iVar5;
      if (iVar5 < 1) {
        DAT_UnitsState.units[unitID].gfxNumber = 0x118;
        DAT_UnitHasBecomeIdle = 1;
        goto LAB_00540411;
      }
      iVar5 = iVar5 + 0x100;
    }
    else {
      uVar9 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(unitID);
      iVar7 = (int)((ulonglong)uVar9 >> 0x20);
      UVar6 = (UnitStateShort)((ulonglong)uVar9 >> 0x20);
      if ((int)uVar9 == 0) {
        DAT_UnitsState.units[unitID].state.generic = UVar6;
        Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(unitID);
        return;
      }
      DAT_UnitsState.units[unitID].facingDirection = UVar6;
      DAT_UnitsState.units[unitID].animationSpeed = 2;
      DAT_UnitsState.units[unitID].field_0x30_animRelated = iVar7;
      iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Frames_UnitDeath[DAT_UnitsState.units[unitID].animationCycleNumber];
      DAT_UnitsState.units[unitID].animationFrame = iVar5;
      if (iVar5 <= iVar7) {
        DAT_UnitsState.units[unitID].gfxNumber = 0x130;
        DAT_UnitHasBecomeIdle = 1;
        goto LAB_00540411;
      }
      iVar5 = iVar5 + 0x118;
    }
    bVar8 = DAT_UnitHasBecomeIdle != iVar7;
    DAT_UnitsState.units[unitID].gfxNumber = iVar5;
    if (bVar8) {
LAB_00540411:
      DAT_UnitsState.units[unitID].state.generic = US_DISAPPEAR;
      DAT_UnitsState.units[unitID].updateTickTracker = (short)iVar7;
      return;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateInnkeeper @ 00540ec0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateInnkeeper(void)

{
  byte *pbVar1;
  short *psVar2;
  byte bVar3;
  UnitStateShort UVar4;
  short sVar5;
  short sVar6;
  uint uVar7;
  int iVar8;
  int iVar9;
  BOOLEnum BVar10;
  bool bVar11;
  undefined8 uVar12;
  
  uVar7 = DAT_CurrentUnitSlotID;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].calculatedOwnerPlayerIndex = 3;
  DAT_UnitsState.units[uVar7].movementSpeed = 3;
  DAT_UnitsState.units[uVar7].stateBasedSpeed = 0;
  UVar4 = DAT_UnitsState.units[uVar7].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar7].gfxNumber = 1;
    DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
    if (DAT_UnitsState.units[uVar7].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar7].goToRallyPoint == 0) {
        return;
      }
      DAT_UnitsState.units[uVar7].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar7].state.generic = US_RELOAD_WEAPONUnk;
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,uVar7,(int)DAT_UnitsState.units[uVar7].targetX_2,
                 (int)DAT_UnitsState.units[uVar7].targetY_2,0);
      return;
    }
    pbVar1 = &DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown;
    *pbVar1 = *pbVar1 - 1;
    if (-1 < (char)*pbVar1) {
      return;
    }
    DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar7].isDisappearingUnk = 0;
    return;
  }
  if (UVar4 != US_IDLEUnk) {
    if (UVar4 == 2) {
      DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
      if (DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar7].workplaceBuildingID_1].
          flagonsOfAleOrCheeseOrReleaseDogs < 0xc9) {
        DAT_UnitsState.units[uVar7].movementSpeed = 1;
      }
      BVar10 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
      if (BVar10 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
      iVar8 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar7].targetID_OR_targetBuildingID,
                         DAT_UnitsState.units[uVar7].targetUID,RT_ALE);
      if (iVar8 < 1) {
        iVar8 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                          (&DAT_BuildingsState,RT_ALE,1,(int)DAT_UnitsState.units[uVar7].owner);
        iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
        uVar7 = DAT_CurrentUnitSlotID;
        if (iVar9 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar8;
          DAT_UnitsState.units[uVar7].targetUID = DAT_BuildingsState.buildings[iVar8].uid;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar7,(int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                     (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0);
          return;
        }
        iVar8 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                          (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
        uVar7 = DAT_CurrentUnitSlotID;
        if (iVar8 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar7,(int)DAT_UnitsState.units[uVar7].targetX_2,
                     (int)DAT_UnitsState.units[uVar7].targetY_2,0);
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        return;
      }
      DAT_UnitsState.units[uVar7].resourceToDeposit = 1;
      iVar8 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar7,1);
      uVar7 = DAT_CurrentUnitSlotID;
      if (iVar8 == 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
      BVar10 = Map::Units::UnitsState::setDestinationForUnit
                         (&DAT_UnitsState,uVar7,(int)DAT_UnitsState.units[uVar7].targetX_2,
                          (int)DAT_UnitsState.units[uVar7].targetY_2,0);
      uVar7 = DAT_CurrentUnitSlotID;
      if (BVar10 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[uVar7].updateTickTracker = 0;
        return;
      }
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_ALE,-1,0x10,1);
      return;
    }
    if (UVar4 == 3) {
      DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
      if (DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar7].workplaceBuildingID_1].
          flagonsOfAleOrCheeseOrReleaseDogs < 0x97) {
        DAT_UnitsState.units[uVar7].movementSpeed = 1;
        DAT_UnitsState.units[uVar7].stateBasedSpeed = 1;
      }
      BVar10 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
      if (BVar10 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar7].state.generic = US_AIM_WEAPONUnk;
      psVar2 = &DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar7].workplaceBuildingID_1].
                flagonsOfAleOrCheeseOrReleaseDogs;
      *psVar2 = *psVar2 + 0xa0;
      DAT_UnitsState.units[uVar7].resourceToDeposit = 0;
      DAT_UnitsState.units[uVar7].updateTickTracker = 0;
      sVar5 = DAT_UnitsState.units[uVar7].workplaceBuildingID_1;
      if (399 < DAT_BuildingsState.buildings[sVar5].flagonsOfAleOrCheeseOrReleaseDogs) {
        Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar7);
        return;
      }
      sVar6 = DAT_UnitsState.units[uVar7].owner;
      DAT_BuildingsState.buildings[sVar5].field231_0x28a = 300;
      iVar8 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_ALE,1,(int)sVar6);
      iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
      if (iVar9 == 0) {
        Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,DAT_CurrentUnitSlotID);
        return;
      }
LAB_005414ca:
      uVar7 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar8;
      DAT_UnitsState.units[uVar7].targetUID = DAT_BuildingsState.buildings[iVar8].uid;
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,uVar7,(int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                 (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0);
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
      return;
    }
    if (UVar4 == US_RELOAD_WEAPONUnk) {
      DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
      BVar10 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
      if (BVar10 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar7].state.generic = US_IDLEUnk;
      return;
    }
    if (UVar4 == US_AIM_WEAPONUnk) {
      DAT_UnitsState.units[uVar7].gfxNumber = 1;
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
      sVar5 = DAT_UnitsState.units[uVar7].workplaceBuildingID_1;
      DAT_BuildingsState.buildings[sVar5].field231_0x28a = 300;
      sVar5 = DAT_BuildingsState.buildings[sVar5].flagonsOfAleOrCheeseOrReleaseDogs;
      if (sVar5 < 1) {
        Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar7);
        uVar7 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar7].state.generic = US_IDLEUnk;
        return;
      }
      if (399 < sVar5) {
        return;
      }
      iVar8 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_ALE,1,(int)DAT_UnitsState.units[uVar7].owner);
      iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
      if (iVar9 == 0) {
        return;
      }
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,DAT_CurrentUnitSlotID);
      goto LAB_005414ca;
    }
    if (UVar4 == 0x6c) {
      DAT_UnitsState.units[uVar7].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 1;
      return;
    }
    if (UVar4 == US_DISAPPEAR) {
      pbVar1 = &DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 + 1;
      if (' ' < (char)DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown) {
        DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown = 0x20;
      }
      psVar2 = &DAT_UnitsState.units[uVar7].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar7].updateTickTracker < 0x21) {
        return;
      }
      DAT_UnitsState.units[uVar7].logicalState = ULS_REMOVE;
      return;
    }
    if (UVar4 == US_DEATH_01) {
      DAT_UnitsState.units[uVar7].facingDirection = 0;
      DAT_UnitsState.units[uVar7].animationSpeed = 2;
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Frames_UnitDeath[DAT_UnitsState.units[uVar7].animationCycleNumber];
      DAT_UnitsState.units[uVar7].animationFrame = iVar8;
      if (iVar8 < 1) {
        DAT_UnitsState.units[uVar7].gfxNumber = 0x138;
        DAT_UnitHasBecomeIdle = 1;
        goto LAB_00541679;
      }
      iVar8 = iVar8 + 0x120;
    }
    else if (UVar4 == US_DEATH_03) {
      DAT_UnitsState.units[uVar7].facingDirection = 0;
      DAT_UnitsState.units[uVar7].animationSpeed = 2;
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Frames_UnitDeath[DAT_UnitsState.units[uVar7].animationCycleNumber];
      DAT_UnitsState.units[uVar7].animationFrame = iVar8;
      if (iVar8 < 1) {
        DAT_UnitsState.units[uVar7].gfxNumber = 0x168;
        DAT_UnitHasBecomeIdle = 1;
        goto LAB_00541679;
      }
      iVar8 = iVar8 + 0x150;
    }
    else {
      uVar12 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar7);
      if ((int)uVar12 == 0) {
        DAT_UnitsState.units[uVar7].state.generic = US_IDLEUnk;
        Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar7);
        return;
      }
      DAT_UnitsState.units[uVar7].facingDirection = 0;
      DAT_UnitsState.units[uVar7].animationSpeed = (int)((ulonglong)uVar12 >> 0x20);
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Frames_UnitDeath[DAT_UnitsState.units[uVar7].animationCycleNumber];
      DAT_UnitsState.units[uVar7].animationFrame = iVar8;
      if (iVar8 < 1) {
        DAT_UnitsState.units[uVar7].gfxNumber = 0x150;
        DAT_UnitHasBecomeIdle = 1;
        goto LAB_00541679;
      }
      iVar8 = iVar8 + 0x138;
    }
    bVar11 = DAT_UnitHasBecomeIdle == 0;
    DAT_UnitsState.units[uVar7].gfxNumber = iVar8;
    if (bVar11) {
      return;
    }
LAB_00541679:
    DAT_UnitsState.units[uVar7].state.generic = US_DISAPPEAR;
    DAT_UnitsState.units[uVar7].updateTickTracker = 0;
    return;
  }
  DAT_UnitsState.units[uVar7].animationSpeed = 2;
  DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
  sVar5 = DAT_UnitsState.units[uVar7].substate;
  if (sVar5 == 0) {
    bVar3 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field286_0x5a70
            [DAT_UnitsState.units[uVar7].animationCycleNumber];
  }
  else {
    if (sVar5 == 1) {
      DAT_UnitsState.units[uVar7].animationFrame =
           (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                      field287_0x5aa4[DAT_UnitsState.units[uVar7].animationCycleNumber];
      goto LAB_00540ff2;
    }
    if (sVar5 == 2) {
      DAT_UnitsState.units[uVar7].animationFrame =
           (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                      field288_0x5b10[DAT_UnitsState.units[uVar7].animationCycleNumber];
      goto LAB_00540ff2;
    }
    bVar3 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
            DAT_InnKeeperAnimationIndices[DAT_UnitsState.units[uVar7].animationCycleNumber];
  }
  DAT_UnitsState.units[uVar7].animationFrame = (int)(char)bVar3;
LAB_00540ff2:
  iVar8 = DAT_UnitsState.units[uVar7].animationFrame;
  if (iVar8 < 1) {
    DAT_UnitsState.units[uVar7].gfxNumber = 0x101;
    DAT_UnitHasBecomeIdle = 1;
  }
  else {
    bVar11 = DAT_UnitHasBecomeIdle == 0;
    DAT_UnitsState.units[uVar7].gfxNumber = iVar8 + 0x100;
    if (bVar11) {
      return;
    }
  }
  DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
  psVar2 = &DAT_UnitsState.units[uVar7].substate;
  *psVar2 = *psVar2 + 1;
  if (3 < DAT_UnitsState.units[uVar7].substate) {
    DAT_UnitsState.units[uVar7].substate = 0;
  }
  iVar8 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                    (&DAT_BuildingsState,RT_ALE,1,(int)DAT_UnitsState.units[uVar7].owner);
  iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
  if (iVar9 == 0) {
    return;
  }
  BVar10 = Map::Units::UnitsState::setDestinationForUnit
                     (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                      (int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                      (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0);
  uVar7 = DAT_CurrentUnitSlotID;
  if (BVar10 != FALSE) {
    iVar9 = DAT_BuildingsState.buildings[iVar8].uid;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar8;
    DAT_UnitsState.units[uVar7].targetUID = iVar9;
    DAT_UnitsState.units[uVar7].state.generic = 2;
    return;
  }
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateWoodcutter @ 0054c710 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

BOOLEnum _HoldStrong::Global::UpdateWoodcutter(void)

{
  byte *pbVar1;
  int *piVar2;
  undefined1 *puVar3;
  short *psVar4;
  UnitStateShort UVar5;
  short sVar6;
  ushort uVar7;
  BOOLEnum BVar8;
  BOOLEnum extraout_EAX;
  BOOLEnum BVar9;
  BOOL BVar10;
  uint uVar11;
  BOOLEnum extraout_EAX_00;
  BOOLEnum extraout_EAX_01;
  BOOLEnum extraout_EAX_02;
  BOOLEnum extraout_EAX_03;
  ushort uVar12;
  short sVar13;
  int iVar14;
  int iVar15;
  int iVar16;
  bool bVar17;
  undefined6 uVar18;
  eSFX sfxOffsetInArray;
  
  uVar11 = DAT_CurrentUnitSlotID;
  iVar16 = DAT_CurrentUnitSlotID * 0x490;
  iVar15 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingTilePosition;
  iVar14 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].field171_0x300 = 10;
  UVar5 = DAT_UnitsState.units[uVar11].state.generic;
  BVar8 = FALSE;
  if (UVar5 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar11].gfxNumber = 0x3d8;
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
    if (DAT_UnitsState.units[uVar11].isDisappearingUnk != 0) {
      pbVar1 = &DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if (-1 < (char)*pbVar1) {
        return FALSE;
      }
      DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar11].isDisappearingUnk = 0;
      return BVar8;
    }
    if (DAT_UnitsState.units[uVar11].goToRallyPoint != 0) {
      DAT_UnitsState.units[uVar11].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar11].state.generic = US_STAND_UPUnk|US_IDLEUnk;
      DAT_UnitsState.units[uVar11].destinationNeeded = 2;
      return BVar8;
    }
    piVar2 = &DAT_UnitsState.units[uVar11].animationCycleNumber;
    *piVar2 = *piVar2 + 1;
    if (DAT_UnitsState.units[uVar11].animationCycleNumber < 10) {
      return FALSE;
    }
    iVar14 = (int)DAT_UnitsState.units[uVar11].workplaceBuildingID_1;
    iVar14 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                       (&DAT_BuildingsState,iVar14,DAT_BuildingsState.buildings[iVar14].uid,RT_LOGS)
    ;
    if (2 < iVar14) {
      Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar11);
      DAT_UnitsState.units[uVar11].state.generic = US_FIRE_WEAPONUnk;
      DAT_UnitsState.units[uVar11].updateTickTracker = 0;
      return extraout_EAX;
    }
    iVar14 = Map::LandscapeState::findTree
                       (&DAT_LandscapeState,(int)DAT_UnitsState.units[uVar11].owner,
                        (int)DAT_UnitsState.units[uVar11].x,(int)DAT_UnitsState.units[uVar11].y);
    uVar11 = DAT_CurrentUnitSlotID;
    if (iVar14 == 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 10;
      return FALSE;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingTilePosition = (short)iVar14;
    DAT_UnitsState.units[uVar11].woodcutterTreeUID = DAT_LandscapeState.trees[iVar14].uid;
    Map::Navigation::PathFindingState::findBestAdjacentClimbTileToTarget
              (&DAT_PathFindingState,(int)DAT_UnitsState.units[uVar11].owner,
               (int)DAT_UnitsState.units[uVar11].x,(int)DAT_UnitsState.units[uVar11].y,
               (int)(short)DAT_LandscapeState.trees[iVar14].xPosition,
               (int)(short)DAT_LandscapeState.trees[iVar14].yPosition);
    uVar11 = DAT_CurrentUnitSlotID;
    if ((DAT_PathFindingState.climbX == (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].x) &&
       (DAT_PathFindingState.climbY == (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].y)) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
      BVar8 = Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar11);
      return BVar8;
    }
    BVar8 = Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,DAT_CurrentUnitSlotID,DAT_PathFindingState.climbX,
                       DAT_PathFindingState.climbY,0);
    uVar11 = DAT_CurrentUnitSlotID;
    if (BVar8 == FALSE) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 10;
      return FALSE;
    }
    iVar14 = DAT_CurrentUnitSlotID * 0x490;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
    sVar13 = DAT_UnitsState.units[uVar11].totalSizeOfPathPlan;
    DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar11].workplaceBuildingID_1].field273_0x2d4
         = sVar13;
    return CONCAT22((short)((uint)iVar14 >> 0x10),sVar13);
  }
  if (UVar5 == US_IDLEUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    BVar9 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11);
    BVar8 = FALSE;
    if (BVar9 != FALSE) {
      DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
      if (DAT_UnitsState.units[uVar11].unitOrderWhenOnSameTile == 0) {
        BVar8 = Map::LandscapeState::isTreeAliveAndMatchingUID
                          (&DAT_LandscapeState,iVar15,DAT_UnitsState.units[uVar11].woodcutterTreeUID
                          );
        uVar11 = DAT_CurrentUnitSlotID;
        if (BVar8 == FALSE) {
          BVar8 = Map::LandscapeState::isTreeAdult
                            (&DAT_LandscapeState,iVar15,
                             DAT_UnitsState.units[DAT_CurrentUnitSlotID].woodcutterTreeUID);
          uVar11 = DAT_CurrentUnitSlotID;
          iVar16 = DAT_CurrentUnitSlotID * 0x490;
          if (BVar8 == FALSE) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
          }
          else {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
            *(undefined4 *)&DAT_UnitsState.units[uVar11].field_0x4c = 0;
          }
        }
        else {
          iVar16 = DAT_CurrentUnitSlotID * 0x490;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
          *(undefined4 *)&DAT_UnitsState.units[uVar11].field_0x4c = 0;
        }
      }
      else {
        BVar10 = Map::Navigation::PathFindingState::
                 findNeighbourTileThatCanServeAsClimbPointClosestToXY
                           (&DAT_PathFindingState,(int)DAT_UnitsState.units[uVar11].x,
                            (int)DAT_UnitsState.units[uVar11].y,
                            (int)(short)DAT_LandscapeState.trees[iVar15].xPosition,
                            (int)(short)DAT_LandscapeState.trees[iVar15].yPosition);
        if (BVar10 == 0) {
          iVar16 = DAT_CurrentUnitSlotID * 0x490;
          BVar8 = FALSE;
        }
        else {
          BVar8 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,DAT_CurrentUnitSlotID,DAT_PathFindingState.climbX,
                             DAT_PathFindingState.climbY,0);
          iVar16 = DAT_CurrentUnitSlotID * 0x490;
          if (BVar8 != FALSE) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
            goto LAB_0054ca95;
          }
        }
        *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar16 + -0x54) = 9;
        *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar16 + 0x60) = 1;
      }
    }
LAB_0054ca95:
    *(undefined4 *)((int)&DAT_UnitsState.units[0].animationSheetFrameOffset + iVar16) = 1;
    *(undefined4 *)((int)&DAT_UnitsState.units[0].field_0x30_animRelated + iVar16) = 0x10;
    return BVar8;
  }
  if (UVar5 == 2) {
    DAT_UnitsState.units[uVar11].animationSpeed = 2;
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    Map::Navigation::DirectionAlgorithmState::calculateOrientation
              (&DAT_DirectionAlgorithmState,(int)DAT_UnitsState.units[uVar11].x,
               (int)DAT_UnitsState.units[uVar11].y,
               (int)(short)DAT_LandscapeState.trees[iVar15].xPosition,
               (int)(short)DAT_LandscapeState.trees[iVar15].yPosition);
    uVar11 = DAT_CurrentUnitSlotID;
    if (DAT_DirectionAlgorithmState.orientation == 0xf) {
      DAT_DirectionAlgorithmState.orientation = 4;
    }
    iVar14 = DAT_DirectionAlgorithmState.orientation + 2;
    if (7 < iVar14) {
      iVar14 = DAT_DirectionAlgorithmState.orientation + -6;
    }
    DAT_DirectionAlgorithmState.orientation = iVar14;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection = (short)iVar14;
    iVar14 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field213_0x3ff4[DAT_UnitsState.units[uVar11].animationCycleNumber];
    DAT_UnitsState.units[uVar11].animationFrame = iVar14;
    if ((iVar14 == 0xc) &&
       (DAT_UnitsState.units[uVar11].animationCycleNumberHasJustIncremented != FALSE)) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)DAT_UnitsState.units[uVar11].x,
                 (int)DAT_UnitsState.units[uVar11].y,FX_CHOP);
    }
    uVar11 = DAT_CurrentUnitSlotID;
    BVar8 = DAT_CurrentUnitSlotID * 0x490;
    iVar14 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationFrame;
    if (iVar14 < 1) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationFrame = 1;
      DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar11].gfxNumber =
           DAT_UnitsState.units[uVar11].facingDirectionMapOrientationCorrected + 0x359;
      uVar11 = Map::LandscapeState::isTreeAliveAndMatchingUID
                         (&DAT_LandscapeState,iVar15,DAT_UnitsState.units[uVar11].woodcutterTreeUID)
      ;
      if (uVar11 == 0) {
        BVar8 = Map::LandscapeState::isTreeAdult
                          (&DAT_LandscapeState,iVar15,
                           DAT_UnitsState.units[DAT_CurrentUnitSlotID].woodcutterTreeUID);
        if (BVar8 == FALSE) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
          return FALSE;
        }
      }
      else {
        iVar14 = Map::LandscapeState::damageTreeAndTriggerDeathIfDepleted
                           (&DAT_LandscapeState,iVar15,0xffffffff,
                            DAT_UnitsState.units[DAT_CurrentUnitSlotID].woodcutterTreeUID);
        if (iVar14 == 0) {
          return FALSE;
        }
        if (DAT_LandscapeState.trees[iVar15].stage < 2) {
          sVar13 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].y;
          sVar6 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].x;
          sfxOffsetInArray = FX_LILTREE_FALL;
        }
        else {
          sVar13 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].y;
          sVar6 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].x;
          sfxOffsetInArray = FX_TREE_FALL;
        }
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)sVar6,(int)sVar13,sfxOffsetInArray);
      }
      uVar11 = DAT_CurrentUnitSlotID;
      BVar8 = DAT_CurrentUnitSlotID * 0x490;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
      *(undefined4 *)&DAT_UnitsState.units[uVar11].field_0x4c = 0;
      return BVar8;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].gfxNumber =
         DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirectionMapOrientationCorrected + 0x2f9
         + iVar14 * 8;
    return BVar8;
  }
  if (UVar5 == 3) {
    uVar12 = DAT_LandscapeState.trees[iVar15].yPosition;
    uVar7 = DAT_LandscapeState.trees[iVar15].xPosition;
    DAT_UnitsState.units[uVar11].animationSpeed = 2;
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
    Map::Navigation::DirectionAlgorithmState::calculateOrientation
              (&DAT_DirectionAlgorithmState,(int)DAT_UnitsState.units[uVar11].x,
               (int)DAT_UnitsState.units[uVar11].y,(int)(short)uVar7,(int)(short)uVar12);
    uVar11 = DAT_CurrentUnitSlotID;
    if (DAT_DirectionAlgorithmState.orientation == 0xf) {
      DAT_DirectionAlgorithmState.orientation = 4;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection =
         (short)DAT_DirectionAlgorithmState.orientation;
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    if (*(int *)&DAT_UnitsState.units[uVar11].field_0x4c == 0) {
      DAT_UnitsState.units[uVar11].animationFrame =
           (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                      field214_0x4020[DAT_UnitsState.units[uVar11].animationCycleNumber];
    }
    else {
      DAT_UnitsState.units[uVar11].animationFrame =
           (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                      field215_0x404c[DAT_UnitsState.units[uVar11].animationCycleNumber];
    }
    if ((DAT_UnitsState.units[uVar11].animationFrame == 7) &&
       (DAT_UnitsState.units[uVar11].animationCycleNumberHasJustIncremented != FALSE)) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)DAT_UnitsState.units[uVar11].x,
                 (int)DAT_UnitsState.units[uVar11].y,FX_CHOP);
      uVar11 = DAT_CurrentUnitSlotID;
    }
    iVar14 = DAT_UnitsState.units[uVar11].animationFrame;
    if (0 < iVar14) {
      DAT_UnitsState.units[uVar11].gfxNumber =
           DAT_UnitsState.units[uVar11].facingDirectionMapOrientationCorrected + 0x359 + iVar14 * 8;
      return uVar11 * 0x490;
    }
    DAT_UnitsState.units[uVar11].animationFrame = 1;
    DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar11].gfxNumber =
         DAT_UnitsState.units[uVar11].facingDirectionMapOrientationCorrected + 0x3b1;
    BVar8 = Map::LandscapeState::isTreeAdult
                      (&DAT_LandscapeState,iVar15,DAT_UnitsState.units[uVar11].woodcutterTreeUID);
    uVar11 = DAT_CurrentUnitSlotID;
    if (BVar8 == FALSE) {
      BVar8 = DAT_CurrentUnitSlotID * 0x490;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
      return BVar8;
    }
    BVar8 = DAT_CurrentUnitSlotID * 0x490;
    puVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].field_0x4c;
    *(int *)puVar3 = *(int *)puVar3 + 1;
    if (*(int *)&DAT_UnitsState.units[uVar11].field_0x4c < 4) {
      return BVar8;
    }
    Map::LandscapeState::advanceTreeDecayState
              (&DAT_LandscapeState,iVar15,DAT_UnitsState.units[uVar11].woodcutterTreeUID);
    iVar14 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                       (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
    if (iVar14 == 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
      return FALSE;
    }
    BVar8 = Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                       (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetX_2,
                       (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetY_2,0);
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
    return BVar8;
  }
  if (UVar5 == US_RELOAD_WEAPONUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    BVar9 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11);
    BVar8 = FALSE;
    if (BVar9 != FALSE) {
      DAT_UnitsState.units[uVar11].animationCycleNumber = 10;
      DAT_UnitsState.units[uVar11].state.generic = US_DETERMINE_NEXT_STATEUnk;
      iVar14 = (int)DAT_UnitsState.units[uVar11].workplaceBuildingID_1;
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,iVar14,DAT_BuildingsState.buildings[iVar14].uid,RT_LOGS,1,3,1);
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].x,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].y,FX_DROP_LOG);
      BVar8 = extraout_EAX_00;
      uVar11 = DAT_CurrentUnitSlotID;
    }
    DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 0x101;
    if (DAT_UnitsState.units[uVar11].movementRunUpTime != 0) {
      DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 0x181;
    }
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
    return BVar8;
  }
  if (UVar5 == US_AIM_WEAPONUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    iVar14 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                       (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar11].workplaceBuildingID_1,
                        1);
    if (iVar14 == 0) {
      return FALSE;
    }
    iVar14 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
    Map::Buildings::BuildingsState::addResourceToStockpile
              (&DAT_BuildingsState,iVar14,DAT_BuildingsState.buildings[iVar14].uid,RT_WOOD,1,3,1);
    BVar8 = DAT_CurrentUnitSlotID * 0x490;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_FIRE_WEAPONUnk;
    return BVar8;
  }
  if (UVar5 == US_FIRE_WEAPONUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    psVar4 = &DAT_UnitsState.units[uVar11].updateTickTracker;
    *psVar4 = *psVar4 + 1;
    if (DAT_UnitsState.units[uVar11].updateTickTracker < 0x30) {
      BVar8 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                        (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar11].workplaceBuildingID_1
                         ,3);
      return BVar8;
    }
    iVar16 = (int)DAT_UnitsState.units[uVar11].workplaceBuildingID_1;
    iVar14 = DAT_BuildingsState.buildings[iVar16].uid;
    iVar15 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                       (&DAT_BuildingsState,iVar16,iVar14,RT_LOGS);
    if (iVar15 < 1) {
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,iVar16,iVar14,RT_WOOD,-3,0,1);
      Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                (&DAT_BuildingsState,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,0);
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,DAT_CurrentUnitSlotID);
      uVar11 = DAT_CurrentUnitSlotID;
      BVar8 = DAT_CurrentUnitSlotID * 0x490;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
      DAT_UnitsState.units[uVar11].state.generic = US_LOOK_AROUNDUnk;
      return BVar8;
    }
    Map::Buildings::BuildingsState::addResourceToStockpile
              (&DAT_BuildingsState,iVar16,iVar14,RT_LOGS,-1,3,1);
    Map::Buildings::BuildingsState::updateBuildingSignpostCounter
              (&DAT_BuildingsState,
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,2);
    uVar11 = DAT_CurrentUnitSlotID;
    BVar8 = DAT_CurrentUnitSlotID * 0x490;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
    DAT_UnitsState.units[uVar11].state.generic = US_AIM_WEAPONUnk;
    return BVar8;
  }
  if (UVar5 == US_LOOK_AROUNDUnk) {
    DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 0x201;
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar11].field134_0x2ac = 1;
    psVar4 = &DAT_UnitsState.units[uVar11].updateTickTracker;
    *psVar4 = *psVar4 + 1;
    uVar12 = DAT_UnitsState.units[uVar11].updateTickTracker;
    if ((short)uVar12 < 0x15) {
      return (uint)uVar12;
    }
    DAT_UnitsState.units[uVar11].updateTickTracker = 0;
    iVar14 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                       (&DAT_BuildingsState,RT_WOOD,1,(int)DAT_UnitsState.units[uVar11].owner);
    if ((iVar14 == 0) &&
       (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
        DAT_GameSynchronyState.currentPlayerSlotID)) {
      PlayStockpileIsFullWarning();
    }
    iVar15 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar14,1);
    if (iVar15 == 0) {
      return FALSE;
    }
    BVar8 = Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                       (int)DAT_BuildingsState.buildings[iVar14].buildingEntryX,
                       (int)DAT_BuildingsState.buildings[iVar14].buildingEntryY,0);
    uVar11 = DAT_CurrentUnitSlotID;
    if (BVar8 == FALSE) {
      return FALSE;
    }
    iVar15 = DAT_BuildingsState.buildings[iVar14].uid;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar14;
    DAT_UnitsState.units[uVar11].targetUID = iVar15;
    DAT_UnitsState.units[uVar11].state.generic = US_STAND_UPUnk;
    BVar8 = ComputeGoodsProduced(uVar11,0xc,TRUE);
    DAT_UnitsState.units[uVar11].resourceToDeposit = (short)BVar8;
    return BVar8;
  }
  if (UVar5 == US_STAND_UPUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 0x201;
    if (DAT_UnitsState.units[uVar11].movementRunUpTime != 0) {
      DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 0x281;
    }
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
    psVar4 = &DAT_UnitsState.units[uVar11].updateTickTracker;
    *psVar4 = *psVar4 + 1;
    uVar12 = DAT_UnitsState.units[uVar11].updateTickTracker;
    if ((short)uVar12 < 5) {
      return (uint)uVar12;
    }
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11);
    if (BVar8 == FALSE) {
      return FALSE;
    }
    DAT_UnitsState.units[uVar11].updateTickTracker = 0;
    iVar14 = Map::Buildings::BuildingsState::canBuildingStoreTheAmount
                       (&DAT_BuildingsState,
                        (int)DAT_UnitsState.units[uVar11].targetID_OR_targetBuildingID,RT_WOOD,0x30)
    ;
    if (iVar14 == 0) {
      iVar14 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                         (&DAT_BuildingsState,RT_WOOD,1,
                          (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
      iVar15 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar14,1);
      uVar11 = DAT_CurrentUnitSlotID;
      if (iVar15 == 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        BVar8 = FALSE;
      }
      else {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar14;
        DAT_UnitsState.units[uVar11].targetUID = DAT_BuildingsState.buildings[iVar14].uid;
        BVar8 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,uVar11,
                           (int)DAT_BuildingsState.buildings[iVar14].buildingEntryX,
                           (int)DAT_BuildingsState.buildings[iVar14].buildingEntryY,0);
        uVar11 = DAT_CurrentUnitSlotID;
      }
    }
    else {
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_WOOD,1,0x30,1);
      uVar11 = DAT_CurrentUnitSlotID;
      piVar2 = DAT_GameSynchronyState.finalResults.finalWoodProduced +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
      *piVar2 = *piVar2 + 1;
      psVar4 = &DAT_UnitsState.units[uVar11].resourceToDeposit;
      *psVar4 = *psVar4 + -1;
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)DAT_UnitsState.units[uVar11].x,
                 (int)DAT_UnitsState.units[uVar11].y,FX_STOCK_WOOD);
      BVar8 = extraout_EAX_01;
      uVar11 = DAT_CurrentUnitSlotID;
    }
    if (0 < DAT_UnitsState.units[uVar11].resourceToDeposit) {
      return BVar8;
    }
    IncrementAndOptionalUpdateAVValueRelated(uVar11,TRUE);
    iVar14 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar11,1);
    uVar11 = DAT_CurrentUnitSlotID;
    if (iVar14 == 0) {
      BVar8 = DAT_CurrentUnitSlotID * 0x490;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
      return BVar8;
    }
    BVar8 = DAT_CurrentUnitSlotID * 0x490;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk|US_IDLEUnk;
    DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
    DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
    return BVar8;
  }
  if (UVar5 == (US_STAND_UPUnk|US_IDLEUnk)) {
    DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    if (DAT_UnitsState.units[uVar11].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      BVar8 = ConsiderTakingABreakUnk(uVar11);
      if (BVar8 != FALSE) {
        return BVar8;
      }
      BVar8 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar11,(int)DAT_UnitsState.units[uVar11].targetX_2,
                         (int)DAT_UnitsState.units[uVar11].targetY_2,0);
      uVar11 = DAT_CurrentUnitSlotID;
      if (BVar8 == FALSE) {
        BVar8 = DAT_CurrentUnitSlotID * 0x490;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[uVar11].updateTickTracker = 0;
        return BVar8;
      }
      iVar16 = DAT_CurrentUnitSlotID * 0x490;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    }
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11);
    if (BVar8 == FALSE) {
      return FALSE;
    }
    uVar12 = (ushort)(byte)DAT_GameCore.mapTimeInTicks;
    *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar16 + -100) = 10;
    *(ushort *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar16 + 0x6c) = (uVar12 & 1) + 2;
    *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar16 + -0x54) = 10;
    return 10;
  }
  if (UVar5 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
    DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
    BVar8 = SetRestingForUnit(uVar11);
    return BVar8;
  }
  if (UVar5 != 10) {
    if (UVar5 == 0x6c) {
      DAT_UnitsState.units[uVar11].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
      return BVar8;
    }
    if (UVar5 == US_DEATH_01) {
      DAT_UnitsState.units[uVar11].facingDirection = 0;
      DAT_UnitsState.units[uVar11].animationSpeed = 2;
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      BVar8 = (BOOLEnum)
              (char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                    ANIM_Worker_Shared1[DAT_UnitsState.units[uVar11].animationCycleNumber];
      DAT_UnitsState.units[uVar11].animationFrame = BVar8;
      if ((int)BVar8 < 1) {
        DAT_UnitsState.units[uVar11].gfxNumber = 0x3f0;
        DAT_UnitsState.units[uVar11].state.generic = US_DISAPPEAR;
        DAT_UnitHasBecomeIdle = 1;
        return BVar8;
      }
      BVar8 = BVar8 + 0x3d8;
      bVar17 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar11].gfxNumber = BVar8;
      if (bVar17) {
        return BVar8;
      }
      DAT_UnitsState.units[uVar11].state.generic = US_DISAPPEAR;
      return BVar8;
    }
    uVar18 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar11);
    sVar13 = (short)((uint6)uVar18 >> 0x20);
    if ((int)uVar18 == 0) {
      if (sVar13 != 0x6a) {
        if (sVar13 != 0x6e) {
          DAT_UnitsState.units[uVar11].state.generic = US_DETERMINE_NEXT_STATEUnk;
          BVar8 = Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar11);
          return BVar8;
        }
        pbVar1 = &DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown;
        *pbVar1 = *pbVar1 + 1;
        if (' ' < (char)DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown) {
          DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0x20;
        }
        psVar4 = &DAT_UnitsState.units[uVar11].updateTickTracker;
        *psVar4 = *psVar4 + 1;
        uVar12 = DAT_UnitsState.units[uVar11].updateTickTracker;
        BVar8 = (BOOLEnum)uVar12;
        if (0x20 < (short)uVar12) {
          psVar4 = &DAT_BuildingsState.buildings[iVar14].unknownTickRelatedValue;
          *psVar4 = *psVar4 + 10;
          BVar8 = iVar14 * 0x32c + 0xf98810;
          DAT_UnitsState.units[uVar11].logicalState = ULS_REMOVE;
          if (DAT_UnitsState.units[uVar11].killedFlagUnk == 0) {
            BVar8 = Game::GameStateStructures::setLastEncounteredTroopUnit
                              (&DAT_GameState,(int)DAT_UnitsState.units[uVar11].owner,uVar11);
            uVar11 = DAT_CurrentUnitSlotID;
          }
        }
        DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar11].workplaceBuildingID_1].
        idleTimerUnk = 4000;
        return BVar8;
      }
      DAT_UnitsState.units[uVar11].animationSpeed = 3;
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      BVar8 = (BOOLEnum)
              (char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field216_0x4070
                    [DAT_UnitsState.units[uVar11].animationCycleNumber];
      DAT_UnitsState.units[uVar11].animationFrame = BVar8;
      if ((int)BVar8 < 1) {
        DAT_UnitsState.units[uVar11].gfxNumber =
             DAT_UnitsState.units[uVar11].facingDirectionMapOrientationCorrected + 0x361;
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        BVar8 = DAT_UnitsState.units[uVar11].facingDirectionMapOrientationCorrected + 0x359 +
                BVar8 * 8;
        DAT_UnitsState.units[uVar11].gfxNumber = BVar8;
      }
      if (((DAT_UnitsState.units[uVar11].attackedUnitID != 0) &&
          (DAT_UnitsState.units[uVar11].animationCycleNumberHasJustIncremented != FALSE)) &&
         (DAT_UnitsState.units[uVar11].animationCycleNumber == 5)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar11].x,
                   (int)DAT_UnitsState.units[uVar11].y,FX_SWISH);
        BVar8 = extraout_EAX_02;
        uVar11 = DAT_CurrentUnitSlotID;
      }
      if (DAT_UnitHasBecomeIdle == 0) {
        return BVar8;
      }
      DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
      Map::Units::UnitsState::resumeMovementIfNoAttackTarget(&DAT_UnitsState,uVar11);
      return extraout_EAX_03;
    }
    DAT_UnitsState.units[uVar11].facingDirection = 0;
    DAT_UnitsState.units[uVar11].animationSpeed = 2;
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
    BVar8 = (BOOLEnum)
            (char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                  ANIM_Worker_Shared1[DAT_UnitsState.units[uVar11].animationCycleNumber];
    DAT_UnitsState.units[uVar11].animationFrame = BVar8;
    if ((int)BVar8 < 1) {
      DAT_UnitsState.units[uVar11].gfxNumber = 0x408;
      DAT_UnitsState.units[uVar11].state.generic = US_DISAPPEAR;
      DAT_UnitHasBecomeIdle = 1;
      return BVar8;
    }
    BVar8 = BVar8 + 0x3f0;
    bVar17 = DAT_UnitHasBecomeIdle == 0;
    DAT_UnitsState.units[uVar11].gfxNumber = BVar8;
    if (bVar17) {
      return BVar8;
    }
    DAT_UnitsState.units[uVar11].state.generic = US_DISAPPEAR;
    return BVar8;
  }
                    /* -- Freetime at good things -- */
  DAT_UnitsState.units[uVar11].animationSpeed = 2;
  DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
  DAT_UnitsState.units[uVar11].field42_0x58 = 1;
  DAT_UnitsState.units[uVar11].field134_0x2ac = 1;
  sVar13 = DAT_UnitsState.units[uVar11].substate;
  if (sVar13 == 0) {
    iVar14 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field206_0x3d70[DAT_UnitsState.units[uVar11].animationCycleNumber];
  }
  else if (sVar13 == 1) {
    iVar14 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field207_0x3da4[DAT_UnitsState.units[uVar11].animationCycleNumber];
  }
  else if (sVar13 == 2) {
    iVar14 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field208_0x3e20[DAT_UnitsState.units[uVar11].animationCycleNumber];
  }
  else if (sVar13 == 3) {
    iVar14 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field209_0x3e54[DAT_UnitsState.units[uVar11].animationCycleNumber];
  }
  else if (sVar13 == 4) {
    iVar14 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field210_0x3e84[DAT_UnitsState.units[uVar11].animationCycleNumber];
  }
  else if (sVar13 == 5) {
    iVar14 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field211_0x3f04[DAT_UnitsState.units[uVar11].animationCycleNumber];
  }
  else {
    if (sVar13 != 6) goto LAB_0054d5cd;
    iVar14 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field212_0x3f5c[DAT_UnitsState.units[uVar11].animationCycleNumber];
  }
  DAT_UnitsState.units[uVar11].animationFrame = iVar14;
LAB_0054d5cd:
  iVar15 = DAT_UnitHasBecomeIdle;
  iVar14 = DAT_UnitsState.units[uVar11].animationFrame;
  if (iVar14 < 1) {
    iVar15 = 1;
    DAT_UnitsState.units[uVar11].gfxNumber = 0x3d8;
    DAT_UnitHasBecomeIdle = 1;
  }
  else {
    DAT_UnitsState.units[uVar11].gfxNumber = iVar14 + 0x3c0;
  }
  BVar8 = SetStateToFreetimeWalking(uVar11,iVar15,7);
  if ((BVar8 == FALSE) && (iVar15 != 0)) {
    psVar4 = &DAT_UnitsState.units[uVar11].substate;
    *psVar4 = *psVar4 + 1;
    uVar12 = DAT_UnitsState.units[uVar11].substate;
    if (6 < (short)uVar12) {
      DAT_UnitsState.units[uVar11].substate = 0;
    }
    DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar11].state.generic = US_DETERMINE_NEXT_STATEUnk;
    return (uint)uVar12;
  }
  return BVar8;
}


// ================= _HoldStrong::Global::UpdateFletcher @ 0054d8f0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateFletcher(void)

{
  byte *pbVar1;
  short *psVar2;
  int *piVar3;
  UnitStateShort UVar4;
  short sVar5;
  DestinationNeededEnumShort DVar6;
  int iVar7;
  BOOLEnum BVar8;
  uint uVar9;
  uint uVar10;
  int iVar11;
  int shouldFindNewGoodThing;
  int iVar12;
  bool bVar13;
  undefined6 uVar14;
  
  uVar9 = DAT_CurrentUnitSlotID;
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementSpeed = 2;
  }
  iVar12 = uVar9 * 0x490;
  iVar11 = 8;
  DAT_UnitsState.units[uVar9].field171_0x300 = 8;
  UVar4 = DAT_UnitsState.units[uVar9].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar9].resourceToDeposit = 0;
    if (DAT_UnitsState.units[uVar9].isDisappearingUnk != 0) {
      pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if (-1 < (char)*pbVar1) {
        return;
      }
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar9].isDisappearingUnk = 0;
      return;
    }
    if (DAT_UnitsState.units[uVar9].goToRallyPoint != 0) {
      DAT_UnitsState.units[uVar9].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar9].state.generic = 3;
      DAT_UnitsState.units[uVar9].destinationNeeded = 2;
      return;
    }
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar9].poleturner_spearOrPike =
         (DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
          producedItemType != RT_BOW) + '\x02';
    iVar12 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                       (&DAT_BuildingsState,RT_WOOD,1,(int)DAT_UnitsState.units[uVar9].owner);
    sVar5 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
    DAT_BuildingsState.buildings[sVar5].producedItemTypeNext =
         DAT_BuildingsState.buildings[sVar5].producedItemType;
    iVar7 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar12,1);
    uVar9 = DAT_CurrentUnitSlotID;
    if (iVar7 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
      DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID = (short)iVar12;
      DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar12].uid;
      BVar8 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar9,
                         (int)DAT_BuildingsState.buildings[iVar12].buildingEntryX,
                         (int)DAT_BuildingsState.buildings[iVar12].buildingEntryY,0);
      if (BVar8 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
      return;
    }
LAB_0054db67:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = (UnitStateShort)iVar11;
    return;
  }
  iVar11 = 1;
  if (UVar4 == US_IDLEUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
    if (BVar8 == FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    iVar7 = (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID;
    iVar12 = DAT_UnitsState.units[uVar9].targetUID;
    if ((DAT_BuildingsState.buildings[iVar7].uid == iVar12) &&
       (0 < DAT_BuildingsState.buildings[iVar7].resourceWood)) {
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,iVar7,iVar12,RT_WOOD,-1,0x30,1);
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 1;
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      iVar11 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar9,1);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar11 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
LAB_0054e394:
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
      return;
    }
    iVar12 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                       (&DAT_BuildingsState,RT_WOOD,1,(int)DAT_UnitsState.units[uVar9].owner);
    iVar7 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar12,1);
    uVar9 = DAT_CurrentUnitSlotID;
    if (iVar7 == 0) {
      iVar11 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                         (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar11 == 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar12;
    DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar12].uid;
    BVar8 = Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,uVar9,
                       (int)DAT_BuildingsState.buildings[iVar12].buildingEntryX,
                       (int)DAT_BuildingsState.buildings[iVar12].buildingEntryY,0);
    if (BVar8 == FALSE) {
      return;
    }
    goto LAB_0054db67;
  }
  if (UVar4 == 2) {
    IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      BVar8 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                         (int)DAT_UnitsState.units[uVar9].targetY_2,0);
      uVar9 = DAT_CurrentUnitSlotID;
      if (BVar8 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        return;
      }
      iVar12 = DAT_CurrentUnitSlotID * 0x490;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    }
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
    if (BVar8 == FALSE) {
      return;
    }
    *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -100) = 0;
    iVar11 = (int)*(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + 0x24);
    Map::Buildings::BuildingsState::addResourceToStockpile
              (&DAT_BuildingsState,iVar11,DAT_BuildingsState.buildings[iVar11].uid,RT_WOOD,1,0x30,1)
    ;
    uVar9 = DAT_CurrentUnitSlotID;
    iVar12 = DAT_CurrentUnitSlotID * 0x490;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
    sVar5 = DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
    if ((int)(char)DAT_UnitsState.units[uVar9].poleturner_spearOrPike <=
        DAT_BuildingsState.buildings[sVar5].resourceWood) {
      DAT_BuildingsState.buildings[sVar5].producedItemTypeNext =
           DAT_BuildingsState.buildings[sVar5].producedItemType;
      DAT_UnitsState.units[uVar9].state.generic = US_AIM_WEAPONUnk;
      Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar9);
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      return;
    }
    goto LAB_0054e51e;
  }
  if (UVar4 == 3) {
                    /* Going to workplace */
    IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    DVar6 = DAT_UnitsState.units[uVar9].destinationNeeded;
    if (DVar6 == DNE_DESTINATION_NEEDED) {
      BVar8 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                         (int)DAT_UnitsState.units[uVar9].targetY_2,0);
      uVar9 = DAT_CurrentUnitSlotID;
      iVar12 = DAT_CurrentUnitSlotID * 0x490;
      if (BVar8 == FALSE) {
                    /* Cannot reach destination */
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded =
             DNE_FLETCHER_SPECIFIC_COUNTDOWN;
      }
      else {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
    }
    else if (1 < (short)DVar6) {
      DAT_UnitsState.units[uVar9].destinationNeeded = DVar6 - DNE_DESTINATION_NEEDED;
    }
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
    if (BVar8 == FALSE) {
      return;
    }
                    /* .field643_0x374 != 0 */
    if (*(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + 0x60) != 0) {
      return;
    }
    *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -100) = 0;
                    /* state = 0 */
    *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x54) = 0;
    return;
  }
  if (UVar4 == US_RELOAD_WEAPONUnk) {
                    /* Work on product */
    IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
    DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
    iVar11 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                       (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1,1
                       );
    if (iVar11 == 0) {
      return;
    }
    Map::Buildings::BuildingsState::updateBuildingSignpostCounter
              (&DAT_BuildingsState,
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,0);
    Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,DAT_CurrentUnitSlotID);
    uVar9 = DAT_CurrentUnitSlotID;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
    DAT_UnitsState.units[uVar9].state.generic = US_FIRE_WEAPONUnk;
    iVar11 = ComputeGoodsProduced(uVar9,1,TRUE);
    DAT_UnitsState.units[uVar9].resourceToDeposit = (short)iVar11;
    DAT_UnitsState.units[uVar9].field42_0x58 = 1;
    return;
  }
  if (UVar4 == US_AIM_WEAPONUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
    DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
    psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
    *psVar2 = *psVar2 + 1;
    if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x1e) {
      Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1,3);
      return;
    }
    iVar12 = (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
    iVar11 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                       (&DAT_BuildingsState,iVar12,DAT_BuildingsState.buildings[iVar12].uid,RT_WOOD)
    ;
    if (iVar11 < 1) {
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar9);
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
      DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
      return;
    }
    DAT_BuildingsState.buildings[iVar12].resourceWood = 0;
    Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,iVar12,2);
    uVar9 = DAT_CurrentUnitSlotID;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
    DAT_UnitsState.units[uVar9].state.generic = US_RELOAD_WEAPONUnk;
    return;
  }
  if (UVar4 == US_FIRE_WEAPONUnk) {
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset =
         (-(uint)(DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
                  producedItemTypeNext != RT_BOW) & 0x80) + 0x101;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
    psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
    *psVar2 = *psVar2 + 1;
    if (DAT_UnitsState.units[uVar9].updateTickTracker < 0xb) {
      return;
    }
    DAT_UnitsState.units[uVar9].updateTickTracker = 0;
    uVar9 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                      (&DAT_BuildingsState,0,
                       (int)(short)DAT_BuildingsState.buildings
                                   [DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
                                   producedItemTypeNext,(int)DAT_UnitsState.units[uVar9].owner,
                       (int)DAT_UnitsState.units[uVar9].resourceToDeposit);
    if ((uVar9 == 0) &&
       (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
        DAT_GameSynchronyState.currentPlayerSlotID)) {
      PlayArmoryIsFullWarning();
    }
    iVar11 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,uVar9,1);
    if (iVar11 == 0) {
      return;
    }
    BVar8 = Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                       (int)DAT_BuildingsState.buildings[uVar9].buildingEntryX,
                       (int)DAT_BuildingsState.buildings[uVar9].buildingEntryY,0);
    uVar10 = DAT_CurrentUnitSlotID;
    if (BVar8 == FALSE) {
      return;
    }
    iVar11 = DAT_BuildingsState.buildings[uVar9].uid;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)uVar9;
    DAT_UnitsState.units[uVar10].targetUID = iVar11;
    DAT_UnitsState.units[uVar10].state.generic = US_LOOK_AROUNDUnk;
    return;
  }
  if (UVar4 == US_LOOK_AROUNDUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset =
         (-(uint)(DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
                  producedItemTypeNext != RT_BOW) & 0x80) + 0x101;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
    *psVar2 = *psVar2 + 1;
    if (DAT_UnitsState.units[uVar9].updateTickTracker < 5) {
      return;
    }
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
    if (BVar8 == FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar9].updateTickTracker = 0;
    if (DAT_UnitsState.units[uVar9].resourceToDeposit != 0) {
      uVar9 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID,
                         (int)(short)DAT_BuildingsState.buildings
                                     [DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
                                     producedItemTypeNext,(int)DAT_UnitsState.units[uVar9].owner,1);
      if (uVar9 == 0) {
        uVar10 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                           (&DAT_BuildingsState,0,
                            (int)(short)DAT_BuildingsState.buildings
                                        [DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                                         workplaceBuildingID_1].producedItemTypeNext,
                            (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner,
                            (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit);
        iVar11 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,uVar10,1);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar11 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)uVar10;
          DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[uVar10].uid;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[uVar10].buildingEntryX,
                     (int)DAT_BuildingsState.buildings[uVar10].buildingEntryY,0);
          uVar9 = DAT_CurrentUnitSlotID;
        }
      }
      else {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,
                   (int)(short)DAT_BuildingsState.buildings
                               [DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1].
                               producedItemTypeNext,1,0x32,1);
        uVar9 = DAT_CurrentUnitSlotID;
        piVar3 = DAT_GameSynchronyState.finalResults.finalWeaponsProduced +
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
        *piVar3 = *piVar3 + 1;
        psVar2 = &DAT_UnitsState.units[uVar9].resourceToDeposit;
        *psVar2 = *psVar2 + -1;
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                   (int)DAT_UnitsState.units[uVar9].y,FX_STOCK_WEAPON);
        uVar9 = DAT_CurrentUnitSlotID;
      }
    }
    if (0 < DAT_UnitsState.units[uVar9].resourceToDeposit) {
      return;
    }
    DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
    IncrementAndOptionalUpdateAVValueRelated(uVar9,TRUE);
    BVar8 = ConsiderHavingABreakNowUnk(uVar9,3);
    if (BVar8 != FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar9].poleturner_spearOrPike =
         (DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
          producedItemType != RT_BOW) + '\x02';
    iVar11 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                       (&DAT_BuildingsState,RT_WOOD,1,(int)DAT_UnitsState.units[uVar9].owner);
    iVar12 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar11,1);
    uVar9 = DAT_CurrentUnitSlotID;
    if (iVar12 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar11;
      DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar11].uid;
      BVar8 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar9,
                         (int)DAT_BuildingsState.buildings[iVar11].buildingEntryX,
                         (int)DAT_BuildingsState.buildings[iVar11].buildingEntryY,0);
      if (BVar8 != FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
      }
    }
    iVar11 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                       (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
    if (iVar11 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
      return;
    }
    goto LAB_0054e394;
  }
  if (UVar4 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset =
         (-(uint)(DAT_UnitsState.units[uVar9].resourceToDeposit != 0) & 0x80) + 1;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    SetRestingForUnit(uVar9);
    return;
  }
  if (UVar4 != US_STAND_UPUnk) {
    if (UVar4 == 0x6c) {
      DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      return;
    }
    if (UVar4 == US_DEATH_01) {
      DAT_UnitsState.units[uVar9].facingDirection = 0;
      DAT_UnitsState.units[uVar9].animationSpeed = 2;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          ANIM_Worker_Shared1[DAT_UnitsState.units[uVar9].animationCycleNumber];
      DAT_UnitsState.units[uVar9].animationFrame = iVar11;
      if (iVar11 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber = 0x228;
        DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar11 = iVar11 + 0x210;
    }
    else {
      uVar14 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar9);
      if ((int)uVar14 == 0) {
        if ((short)((uint6)uVar14 >> 0x20) != 0x6e) {
          DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
          Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar9);
          return;
        }
        pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
        *pbVar1 = *pbVar1 + 1;
        if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
          DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
        }
        psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if ((0x20 < DAT_UnitsState.units[uVar9].updateTickTracker) &&
           (DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE,
           DAT_UnitsState.units[uVar9].killedFlagUnk == 0)) {
          Game::GameStateStructures::setLastEncounteredTroopUnit
                    (&DAT_GameState,(int)DAT_UnitsState.units[uVar9].owner,uVar9);
          uVar9 = DAT_CurrentUnitSlotID;
        }
        DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].idleTimerUnk
             = 4000;
        return;
      }
      DAT_UnitsState.units[uVar9].facingDirection = 0;
      DAT_UnitsState.units[uVar9].animationSpeed = 2;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          ANIM_Worker_Shared1[DAT_UnitsState.units[uVar9].animationCycleNumber];
      DAT_UnitsState.units[uVar9].animationFrame = iVar11;
      if (iVar11 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber = 0x240;
        DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar11 = iVar11 + 0x228;
    }
    bVar13 = DAT_UnitHasBecomeIdle == 0;
    DAT_UnitsState.units[uVar9].gfxNumber = iVar11;
    if (bVar13) {
      return;
    }
    DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
    return;
  }
  DAT_UnitsState.units[uVar9].animationSpeed = 5;
  DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
  DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
  sVar5 = DAT_UnitsState.units[uVar9].substate;
  if (sVar5 == 0) {
    DAT_UnitsState.units[uVar9].animationFrame =
         (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field221_0x41e4
                    [DAT_UnitsState.units[uVar9].animationCycleNumber];
  }
  else if (sVar5 == 1) {
    iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field222_0x4208[DAT_UnitsState.units[uVar9].animationCycleNumber];
LAB_0054e4b8:
    DAT_UnitsState.units[uVar9].animationFrame = iVar7;
  }
  else if (sVar5 == 2) {
LAB_0054e47b:
    DAT_UnitsState.units[uVar9].animationFrame =
         (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field223_0x4234
                    [DAT_UnitsState.units[uVar9].animationCycleNumber];
  }
  else {
    if (sVar5 != 3) {
      if (sVar5 == 4) {
        iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field222_0x4208[DAT_UnitsState.units[uVar9].animationCycleNumber];
      }
      else {
        if (sVar5 == 5) goto LAB_0054e47b;
        if (sVar5 == 6) {
          DAT_UnitsState.units[uVar9].animationFrame =
               (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field222_0x4208[DAT_UnitsState.units[uVar9].animationCycleNumber];
          goto LAB_0054e4be;
        }
        iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field224_0x4260[DAT_UnitsState.units[uVar9].animationCycleNumber];
      }
      goto LAB_0054e4b8;
    }
    DAT_UnitsState.units[uVar9].animationFrame =
         (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field224_0x4260
                    [DAT_UnitsState.units[uVar9].animationCycleNumber];
  }
LAB_0054e4be:
  shouldFindNewGoodThing = DAT_UnitHasBecomeIdle;
  iVar7 = DAT_UnitsState.units[uVar9].animationFrame;
  if (iVar7 < 1) {
    DAT_UnitsState.units[uVar9].gfxNumber = 0x201;
    DAT_UnitHasBecomeIdle = 1;
    shouldFindNewGoodThing = iVar11;
  }
  else {
    DAT_UnitsState.units[uVar9].gfxNumber = iVar7 + 0x200;
  }
  iVar11 = SetStateToFreetimeWalking(uVar9,shouldFindNewGoodThing,8);
  if ((iVar11 != 0) || (shouldFindNewGoodThing == 0)) {
    return;
  }
  DAT_UnitsState.units[uVar9].substate = (byte)SEC_RNG.currentNumber2 & 7;
  DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
LAB_0054e51e:
  *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x54) = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateHunter @ 0054f860 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateHunter(void)

{
  byte *pbVar1;
  short *psVar2;
  int *piVar3;
  UnitStateShort UVar4;
  ushort uVar5;
  int extraout_EAX;
  BOOLEnum BVar6;
  int extraout_EAX_00;
  int iVar7;
  int extraout_EAX_01;
  int extraout_EAX_02;
  int extraout_EAX_03;
  short sVar8;
  int iVar9;
  uint uVar10;
  bool bVar11;
  undefined6 uVar12;
  
  uVar10 = DAT_CurrentUnitSlotID;
  iVar9 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].stateBasedSpeed = 0;
  DAT_UnitsState.units[uVar10].field171_0x300 = 7;
  UVar4 = DAT_UnitsState.units[uVar10].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar10].gfxNumber = 0x291;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    if (DAT_UnitsState.units[uVar10].isDisappearingUnk != 0) {
      pbVar1 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if (-1 < (char)*pbVar1) {
        return;
      }
      DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar10].isDisappearingUnk = 0;
      return;
    }
    if (DAT_UnitsState.units[uVar10].goToRallyPoint != 0) {
      DAT_UnitsState.units[uVar10].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar10].state.generic = US_FIRE_WEAPONUnk;
      DAT_UnitsState.units[uVar10].destinationNeeded = 2;
      return;
    }
    if (DAT_BuildingsState.buildings[iVar9].resourceMeat == 0) {
      Map::Units::UnitsState::findNearestShootableDeer(&DAT_UnitsState,uVar10);
      uVar10 = DAT_CurrentUnitSlotID;
      if (DAT_UnitsState.units[DAT_BuildingsState.buildings[iVar9].workerID[1]].uid ==
          DAT_BuildingsState.buildings[iVar9].workerUID[1]) {
        if (extraout_EAX != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].
          targetedUnitID__OR__engineerMannedSiegeEngineRef = (short)extraout_EAX;
          DAT_UnitsState.units[uVar10].
          targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
               DAT_UnitsState.units[extraout_EAX].uid;
          DAT_UnitsState.units[uVar10].woodcutterTreeUID = DAT_UnitsState.units[extraout_EAX].uid;
          BVar6 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[extraout_EAX].x,
                             (int)DAT_UnitsState.units[extraout_EAX].y,0);
          if (BVar6 != FALSE) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
            return;
          }
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_LOOK_AROUNDUnk;
          return;
        }
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].closestEnemyMicroDistance < 0x191) {
                    /* old code: if (((DAT_CurrentGameType == 0) && (_unitID =
                       FUN_0054b0d0(DAT_00ee0fc8), _unitID != 0) */
          if (((DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) &&
              (BVar6 = Map::Units::UnitsState::acquireShootTarget
                                 (&DAT_UnitsState,(short *)DAT_CurrentUnitSlotID), BVar6 != FALSE))
             && (DAT_UnitsState.units[DAT_CurrentUnitSlotID].unknownCountdown_0x402 == 0)) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk|US_IDLEUnk;
            return;
          }
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk;
          return;
        }
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_LOOK_AROUNDUnk;
      return;
    }
    iVar7 = DAT_BuildingsState.buildings[iVar9].uid;
    DAT_UnitsState.units[uVar10].state.generic = US_RELOAD_WEAPONUnk;
    Map::Buildings::BuildingsState::addResourceToStockpile
              (&DAT_BuildingsState,iVar9,iVar7,RT_MEAT,-6,0,1);
    return;
  }
  if (UVar4 == US_IDLEUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    sVar8 = DAT_UnitsState.units[uVar10].targetedUnitID__OR__engineerMannedSiegeEngineRef;
    if (DAT_UnitsState.units[sVar8].uid ==
        DAT_UnitsState.units[uVar10].
        targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID) {
      iVar9 = Map::Navigation::DirectionAlgorithmState::setAxisBasedDistanceResult
                        (&DAT_DirectionAlgorithmState,(int)DAT_UnitsState.units[uVar10].x,
                         (int)DAT_UnitsState.units[uVar10].y,(int)DAT_UnitsState.units[sVar8].x,
                         (int)DAT_UnitsState.units[sVar8].y);
      Map::Navigation::DirectionAlgorithmState::setAxisBasedDistanceResult
                (&DAT_DirectionAlgorithmState,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].microXPosition,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].microYPosition,
                 (int)DAT_UnitsState.units[sVar8].microXPosition,
                 (int)DAT_UnitsState.units[sVar8].microYPosition);
      uVar10 = DAT_CurrentUnitSlotID;
      if (0x14 < DAT_DirectionAlgorithmState.distanceHigh) {
        if ((0x1e < iVar9) &&
           (BVar6 = Map::Units::UnitsState::hasUnitReachedDestination
                              (&DAT_UnitsState,DAT_CurrentUnitSlotID), BVar6 != FALSE)) {
          DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
          return;
        }
        if (0x28 < iVar9) {
          DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
          DAT_UnitsState.units[uVar10].movementSpeed = 1;
          return;
        }
        if (0x24 < iVar9) {
          DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
          DAT_UnitsState.units[uVar10].movementSpeed = 2;
          return;
        }
        if (0x22 < iVar9) {
          DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
          DAT_UnitsState.units[uVar10].movementSpeed = 3;
          return;
        }
        if (0x20 < iVar9) {
          DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
          DAT_UnitsState.units[uVar10].movementSpeed = 4;
          return;
        }
        if (0x1e < iVar9) {
          DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
          DAT_UnitsState.units[uVar10].movementSpeed = 6;
          return;
        }
        if (0x1c < iVar9) {
          DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
          DAT_UnitsState.units[uVar10].movementSpeed = 8;
          return;
        }
        DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
        DAT_UnitsState.units[uVar10].movementSpeed = 10;
        if ((DAT_UnitsState.units[uVar10].movementRelated != 0) &&
           (DAT_UnitsState.units[uVar10].tunnelerFinishedDigging == 2)) {
          return;
        }
        DAT_UnitsState.units[uVar10].targetingType = UIT_UNIT_ATTACK_UNIT;
        BVar6 = Map::Units::UnitsState::acquireShootTarget(&DAT_UnitsState,(short *)uVar10);
        uVar10 = DAT_CurrentUnitSlotID;
        if ((BVar6 != FALSE) &&
           (DAT_UnitsState.units[DAT_CurrentUnitSlotID].unknownCountdown_0x402 == 0)) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk|US_IDLEUnk;
          Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar10);
          return;
        }
        goto LAB_0054fada;
      }
    }
    Map::Units::UnitsState::findNearestShootableDeer(&DAT_UnitsState,uVar10);
    if (extraout_EAX_00 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
      return;
    }
LAB_0054fada:
    uVar10 = DAT_CurrentUnitSlotID;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_FIRE_WEAPONUnk;
    DAT_UnitsState.units[uVar10].destinationNeeded = DNE_DESTINATION_NEEDED;
    return;
  }
  if (UVar4 == (US_STAND_UPUnk|US_IDLEUnk)) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar10].movementSpeed = 10;
    if (DAT_UnitsState.units[uVar10].tunnelerFinishedDigging != 0) {
      return;
    }
    iVar9 = Map::Units::UnitsState::setUnitFacingDirectionTowardsTarget
                      (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].shootTargetedUnit);
    uVar10 = DAT_CurrentUnitSlotID;
    if (iVar9 != 0) {
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 10;
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    return;
  }
  if (UVar4 == 10) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    DAT_UnitsState.units[uVar10].animationSpeed = 2;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field205_0x3d2c[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar9;
    if (0 < iVar9) {
      DAT_UnitsState.units[uVar10].gfxNumber =
           DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0x301 + iVar9 * 8;
    }
    if ((DAT_UnitsState.units[uVar10].animationFrame == 0x16) &&
       (DAT_UnitsState.units[uVar10].animationCycleNumberHasJustIncremented != FALSE)) {
      iVar9 = (int)DAT_UnitsState.units[uVar10].shootTargetedUnit;
                    /* fixme: why is this variable now used for unitID value? */
      if ((iVar9 < 1) ||
         (((iVar7 = Map::Entities::EntityState::arrowShootingRelated
                              (&DAT_EntityState,(int)DAT_UnitsState.units[uVar10].microXPosition,
                               (int)DAT_UnitsState.units[uVar10].microYPosition,
                               DAT_UnitsState.units[uVar10].buildingHeight + 0x1e +
                               (int)DAT_UnitsState.units[uVar10].terrainOrClimbHeight,
                               (int)DAT_UnitsState.units[iVar9].microXPosition,
                               (int)DAT_UnitsState.units[iVar9].microYPosition,
                               DAT_UnitsState.units[iVar9].buildingHeight + 0x1a +
                               (int)DAT_UnitsState.units[iVar9].terrainOrClimbHeight),
           uVar10 = DAT_CurrentUnitSlotID, iVar7 < 1 ||
           (DAT_UnitsState.units[iVar9].uid != DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID
           )) || (DAT_UnitsState.units[iVar9].logicalState != ULS_NORMAL)))) {
        Map::Units::UnitsState::findNearestShootableDeer(&DAT_UnitsState,uVar10);
        if (extraout_EAX_01 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
          return;
        }
        goto LAB_0054fada;
      }
      Map::Units::UnitsState::prepareProjectileTarget
                (&DAT_UnitsState,DAT_CurrentUnitSlotID,iVar9,iVar7);
      Map::Units::UnitsState::shootProjectile
                (&DAT_UnitsState,DAT_CurrentUnitSlotID,ET_ARROW_AND_DEFAULT,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].shootTargetMicroX,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].shootTargetMicroY,
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].shootTargetZ + 0x1e);
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].x,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].y,FX_ARROW_FIRE);
      uVar10 = DAT_CurrentUnitSlotID;
    }
    if (0 < DAT_UnitsState.units[uVar10].animationFrame) {
      return;
    }
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    sVar8 = DAT_UnitsState.units[uVar10].shootTargetedUnit;
    if ((DAT_UnitsState.units[sVar8].uid ==
         DAT_UnitsState.units[uVar10].
         targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID) &&
       (DAT_UnitsState.units[sVar8].dying != 0)) {
      DAT_UnitsState.units[uVar10].state.generic = US_SIT_DOWNUnk;
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[sVar8].x,
                 (int)DAT_UnitsState.units[sVar8].y,0);
      return;
    }
    Map::Units::UnitsState::findNearestShootableDeer(&DAT_UnitsState,uVar10);
    if (extraout_EAX_02 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
      return;
    }
    goto LAB_0054fada;
  }
  if (UVar4 == US_SIT_DOWNUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x201;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar10].movementSpeed = 1;
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 1;
    BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar6 == FALSE) {
      return;
    }
    Map::Units::UnitsState::setDestinationForUnit
              (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].targetX_2,
               (int)DAT_UnitsState.units[uVar10].targetY_2,0);
    uVar10 = DAT_CurrentUnitSlotID;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
    sVar8 = DAT_UnitsState.units[uVar10].shootTargetedUnit;
    if (DAT_UnitsState.units[sVar8].uid !=
        DAT_UnitsState.units[uVar10].
        targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID) {
      Map::Units::UnitsState::findNearestShootableDeer(&DAT_UnitsState,uVar10);
      uVar10 = DAT_CurrentUnitSlotID;
      if (extraout_EAX_03 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_FIRE_WEAPONUnk;
      DAT_UnitsState.units[uVar10].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    DAT_UnitsState.units[sVar8].updateTickTracker = 1000;
    return;
  }
  if (UVar4 == 2) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x101;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar10].movementSpeed = 2;
    BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar6 == FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar10].state.generic = US_JESTER_ROAM_TO;
    DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType = 2;
    DAT_UnitsState.units[uVar10].cachedState = 3;
    DAT_UnitsState.units[uVar10].updateTickTracker = 0;
    return;
  }
  if (UVar4 == 3) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    sVar8 = DAT_UnitsState.units[uVar10].workplaceBuildingID_1;
    DAT_BuildingsState.buildings[iVar9].workers[DAT_UnitsState.units[uVar10].workerIndex] =
         (short)uVar10;
    iVar9 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                      (&DAT_BuildingsState,(int)sVar8,1);
    uVar10 = DAT_CurrentUnitSlotID;
    if (iVar9 == 0) {
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_JESTER_ROAM_TO;
    DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x20;
    DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType = 0xfe;
    DAT_UnitsState.units[uVar10].cachedState = US_DETERMINE_NEXT_STATEUnk;
    Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar10);
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
    return;
  }
  if (UVar4 == US_RELOAD_WEAPONUnk) {
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x181;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar10].movementSpeed = 1;
    DAT_UnitsState.units[uVar10].field134_0x2ac = 1;
    psVar2 = &DAT_UnitsState.units[uVar10].updateTickTracker;
    *psVar2 = *psVar2 + 1;
    if (DAT_UnitsState.units[uVar10].updateTickTracker < 0x15) {
      return;
    }
    DAT_UnitsState.units[uVar10].updateTickTracker = 0;
    iVar9 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                      (&DAT_BuildingsState,RT_MEAT,1,(int)DAT_UnitsState.units[uVar10].owner);
    if ((iVar9 == 0) &&
       (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
        DAT_GameSynchronyState.currentPlayerSlotID)) {
      WarnIfPlayersGranaryIsFull();
    }
    iVar7 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar9,1);
    if (iVar7 == 0) {
      return;
    }
    BVar6 = Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                       (int)DAT_BuildingsState.buildings[iVar9].buildingEntryX,
                       (int)DAT_BuildingsState.buildings[iVar9].buildingEntryY,0);
    uVar10 = DAT_CurrentUnitSlotID;
    if (BVar6 == FALSE) {
      return;
    }
    iVar7 = DAT_BuildingsState.buildings[iVar9].uid;
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar9;
    DAT_UnitsState.units[uVar10].targetUID = iVar7;
    DAT_UnitsState.units[uVar10].state.generic = US_AIM_WEAPONUnk;
    iVar9 = ComputeGoodsProduced(uVar10,6,TRUE);
    DAT_UnitsState.units[uVar10].resourceToDeposit = (short)iVar9;
    return;
  }
  if (UVar4 == US_AIM_WEAPONUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x181;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    psVar2 = &DAT_UnitsState.units[uVar10].updateTickTracker;
    *psVar2 = *psVar2 + 1;
    if (DAT_UnitsState.units[uVar10].updateTickTracker < 5) {
      return;
    }
    BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar6 == FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar10].updateTickTracker = 0;
    iVar9 = Map::Buildings::BuildingsState::getResourceCountThatCanBeDeposited
                      ((int)DAT_UnitsState.units[uVar10].targetID_OR_targetBuildingID,0xc,0xfa);
    if (iVar9 == 0) {
      iVar9 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                        (&DAT_BuildingsState,RT_MEAT,1,
                         (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
      iVar7 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar9,1);
      uVar10 = DAT_CurrentUnitSlotID;
      if (iVar7 == 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
      }
      else {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar9;
        DAT_UnitsState.units[uVar10].targetUID = DAT_BuildingsState.buildings[iVar9].uid;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar10,(int)DAT_BuildingsState.buildings[iVar9].buildingEntryX,
                   (int)DAT_BuildingsState.buildings[iVar9].buildingEntryY,0);
        uVar10 = DAT_CurrentUnitSlotID;
      }
    }
    else {
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_MEAT,1,0xfa,1);
      uVar10 = DAT_CurrentUnitSlotID;
      piVar3 = DAT_GameSynchronyState.finalResults.finalFoodProduced +
               DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
      *piVar3 = *piVar3 + 1;
      psVar2 = &DAT_UnitsState.units[uVar10].resourceToDeposit;
      *psVar2 = *psVar2 + -1;
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,
                 (int)DAT_UnitsState.units[uVar10].y,FX_STOCK_FOOD);
      uVar10 = DAT_CurrentUnitSlotID;
    }
    if (0 < DAT_UnitsState.units[uVar10].resourceToDeposit) {
      return;
    }
    IncrementAndOptionalUpdateAVValueRelated(uVar10,TRUE);
    iVar9 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar10,1);
    uVar10 = DAT_CurrentUnitSlotID;
    if (iVar9 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_FIRE_WEAPONUnk;
      DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar10].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
    return;
  }
  if (UVar4 == US_FIRE_WEAPONUnk) {
    DAT_UnitsState.units[uVar10].movementSpeed = 1;
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    if (DAT_UnitsState.units[uVar10].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      BVar6 = ConsiderTakingABreakUnk(uVar10);
      if (BVar6 != FALSE) {
        return;
      }
      BVar6 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].targetX_2,
                         (int)DAT_UnitsState.units[uVar10].targetY_2,0);
      uVar10 = DAT_CurrentUnitSlotID;
      if (BVar6 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[uVar10].updateTickTracker = 0;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    }
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar6 == FALSE) {
      return;
    }
    uVar5 = (ushort)(byte)DAT_GameCore.mapTimeInTicks;
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar10].substate = (uVar5 & 1) + 2;
    DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
    return;
  }
  if (UVar4 == US_LOOK_AROUNDUnk) {
    DAT_UnitsState.units[uVar10].animationSpeed = 2;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar10].field42_0x58 = 1;
    DAT_UnitsState.units[uVar10].field134_0x2ac = 1;
    sVar8 = DAT_UnitsState.units[uVar10].substate;
    iVar9 = DAT_UnitsState.units[uVar10].animationCycleNumber;
    if (sVar8 == 0) {
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field198_0x3984[iVar9];
    }
    else if (sVar8 == 1) {
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field199_0x3a1c[iVar9];
    }
    else if (sVar8 == 2) {
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field200_0x3a9c[iVar9];
    }
    else {
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field201_0x3b5c[iVar9];
    }
    DAT_UnitsState.units[uVar10].animationFrame = iVar9;
    iVar7 = DAT_UnitHasBecomeIdle;
    if (iVar9 < 1) {
      iVar7 = 1;
      DAT_UnitsState.units[uVar10].gfxNumber = 0x291;
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      DAT_UnitsState.units[uVar10].gfxNumber = iVar9 + 0x290;
    }
    iVar9 = SetStateToFreetimeWalking(uVar10,iVar7,2);
    if (iVar9 != 0) {
      return;
    }
    if (iVar7 == 0) {
      return;
    }
    psVar2 = &DAT_UnitsState.units[uVar10].substate;
    *psVar2 = *psVar2 + 1;
    if (1 < DAT_UnitsState.units[uVar10].substate) {
      DAT_UnitsState.units[uVar10].substate = 0;
      DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
      return;
    }
    goto LAB_0055072c;
  }
  if (UVar4 != US_STAND_UPUnk) {
    if (UVar4 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
      DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
      SetRestingForUnit(uVar10);
      return;
    }
    if (UVar4 == 0x6c) {
      DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
      return;
    }
    if (UVar4 == US_MELEE_ATTACK) {
      DAT_UnitsState.units[uVar10].animationSpeed = 2;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field204_0x3d08[DAT_UnitsState.units[uVar10].animationCycleNumber];
      DAT_UnitsState.units[uVar10].animationFrame = iVar9;
      if (iVar9 < 1) {
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        bVar11 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar10].gfxNumber =
             DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0x3c1 + iVar9 * 8
        ;
        if (bVar11) {
          return;
        }
      }
      DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
      Map::Units::UnitsState::resumeMovementIfNoAttackTarget(&DAT_UnitsState,uVar10);
      return;
    }
    if (UVar4 == US_DEATH_01) {
      DAT_UnitsState.units[uVar10].facingDirection = 0;
      DAT_UnitsState.units[uVar10].animationSpeed = 3;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Worker_Shared1[DAT_UnitsState.units[uVar10].animationCycleNumber];
      DAT_UnitsState.units[uVar10].animationFrame = iVar9;
      if (iVar9 < 1) {
        DAT_UnitsState.units[uVar10].gfxNumber = 0x2d8;
        DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar9 = iVar9 + 0x2c0;
    }
    else if (UVar4 == US_DEATH_03) {
      DAT_UnitsState.units[uVar10].facingDirection = 0;
      DAT_UnitsState.units[uVar10].animationSpeed = 3;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Worker_Shared1[DAT_UnitsState.units[uVar10].animationCycleNumber];
      DAT_UnitsState.units[uVar10].animationFrame = iVar9;
      if (iVar9 < 1) {
        DAT_UnitsState.units[uVar10].gfxNumber = 0x2f0;
        DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar9 = iVar9 + 0x2d8;
    }
    else {
      uVar12 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar10);
      sVar8 = (short)((uint6)uVar12 >> 0x20);
      if ((int)uVar12 == 0) {
        if (sVar8 == 0x6d) {
          pbVar1 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
          *pbVar1 = *pbVar1 + DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType;
          if ((char)*pbVar1 < '\0') {
            DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
          }
          else if ('\x1f' < (char)DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown) {
            DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x1f;
          }
          psVar2 = &DAT_UnitsState.units[uVar10].updateTickTracker;
          *psVar2 = *psVar2 + 1;
          if (DAT_UnitsState.units[uVar10].updateTickTracker < 0x11) {
            return;
          }
          DAT_UnitsState.units[uVar10].updateTickTracker = 0;
          DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
          DAT_UnitsState.units[uVar10].state =
               (UnitStateUnion)DAT_UnitsState.units[uVar10].cachedState;
          if ('\0' < (char)DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType) {
            Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar10);
            Map::Buildings::BuildingsState::setBuildingToAppleFarm
                      (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar10].workplaceBuildingID_1);
            uVar10 = DAT_CurrentUnitSlotID;
          }
          Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                    (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar10].workplaceBuildingID_1,2);
          return;
        }
        if (sVar8 != 0x6e) {
          DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
          Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar10);
          return;
        }
        pbVar1 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
        *pbVar1 = *pbVar1 + 1;
        if (' ' < (char)DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown) {
          DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x20;
        }
        psVar2 = &DAT_UnitsState.units[uVar10].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if (DAT_UnitsState.units[uVar10].updateTickTracker < 0x21) {
          return;
        }
        DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
        if (DAT_UnitsState.units[uVar10].killedFlagUnk != 0) {
          return;
        }
        Game::GameStateStructures::setLastEncounteredTroopUnit
                  (&DAT_GameState,(int)DAT_UnitsState.units[uVar10].owner,uVar10);
        return;
      }
      DAT_UnitsState.units[uVar10].facingDirection = 0;
      DAT_UnitsState.units[uVar10].animationSpeed = 3;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Worker_Shared1[DAT_UnitsState.units[uVar10].animationCycleNumber];
      DAT_UnitsState.units[uVar10].animationFrame = iVar9;
      if (iVar9 < 1) {
        DAT_UnitsState.units[uVar10].gfxNumber = 0x308;
        DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar9 = iVar9 + 0x2f0;
    }
    bVar11 = DAT_UnitHasBecomeIdle == 0;
    DAT_UnitsState.units[uVar10].gfxNumber = iVar9;
    if (bVar11) {
      return;
    }
    DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
    return;
  }
  DAT_UnitsState.units[uVar10].animationSpeed = 2;
  DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
  DAT_UnitsState.units[uVar10].field42_0x58 = 1;
  if (1 < DAT_UnitsState.units[uVar10].substate) {
    DAT_UnitsState.units[uVar10].substate = 0;
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
  }
  if (DAT_UnitsState.units[uVar10].substate == 0) {
    iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field202_0x3c6c[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar9;
    if (iVar9 < 1) {
      DAT_UnitsState.units[uVar10].gfxNumber = 0x290;
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      iVar9 = iVar9 + 0x280;
LAB_005506fe:
      bVar11 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar10].gfxNumber = iVar9;
      if (bVar11) {
        return;
      }
    }
  }
  else {
    iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field203_0x3c94[DAT_UnitsState.units[uVar10].animationCycleNumber];
    DAT_UnitsState.units[uVar10].animationFrame = iVar9;
    if (0 < iVar9) {
      iVar9 = iVar9 + 0x2b1;
      goto LAB_005506fe;
    }
    DAT_UnitsState.units[uVar10].gfxNumber = 0x2c0;
    DAT_UnitHasBecomeIdle = 1;
  }
  psVar2 = &DAT_UnitsState.units[uVar10].substate;
  *psVar2 = *psVar2 + 1;
  if (1 < DAT_UnitsState.units[uVar10].substate) {
    DAT_UnitsState.units[uVar10].substate = 0;
  }
LAB_0055072c:
  DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
  DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
  return;
}


// ================= _HoldStrong::Global::UpdateQuarryMason @ 00550a50 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateQuarryMason(void)

{
  byte *pbVar1;
  short *psVar2;
  short sVar3;
  UnitStateShort UVar4;
  BOOLEnum BVar5;
  int iVar6;
  uint unitID;
  bool bVar7;
  undefined6 uVar8;
  
  unitID = DAT_CurrentUnitSlotID;
  sVar3 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementSpeed = 1;
  }
  UVar4 = DAT_UnitsState.units[unitID].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[unitID].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[unitID].field_0x30_animRelated = 0x10;
    if (DAT_UnitsState.units[unitID].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[unitID].goToRallyPoint != 0) {
        DAT_UnitsState.units[unitID].goToRallyPoint = 0;
        DAT_UnitsState.units[unitID].state.generic = 2;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,unitID,(int)DAT_UnitsState.units[unitID].targetX_2,
                   (int)DAT_UnitsState.units[unitID].targetY_2,0);
        return;
      }
    }
    else {
      pbVar1 = &DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[unitID].isDisappearingUnk = 0;
        return;
      }
    }
  }
  else if (UVar4 == 2) {
    DAT_UnitsState.units[unitID].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[unitID].field_0x30_animRelated = 0x10;
    BVar5 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,unitID);
    if (BVar5 != FALSE) {
      DAT_UnitsState.units[unitID].state.generic = US_IDLEUnk;
      Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,unitID);
      return;
    }
  }
  else {
    if (UVar4 == US_IDLEUnk) {
      DAT_UnitsState.units[unitID].animationCycleNumber = 0;
      DAT_BuildingsState.buildings[sVar3].workers[DAT_UnitsState.units[unitID].workerIndex] =
           (short)unitID;
      return;
    }
    if (UVar4 == 0x6c) {
      DAT_UnitsState.units[unitID].stateBasedSpeed = 0;
      DAT_UnitsState.units[unitID].field_0x30_animRelated = 0;
      DAT_UnitsState.units[unitID].animationSheetFrameOffset = 1;
      return;
    }
    if (UVar4 == US_MELEE_ATTACK) {
      DAT_UnitsState.units[unitID].animationSpeed = 3;
      DAT_UnitsState.units[unitID].field_0x30_animRelated = 0;
      iVar6 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field220_0x41bc[DAT_UnitsState.units[unitID].animationCycleNumber];
      DAT_UnitsState.units[unitID].animationFrame = iVar6;
      if (iVar6 < 1) {
        DAT_UnitsState.units[unitID].gfxNumber =
             DAT_UnitsState.units[unitID].facingDirectionMapOrientationCorrected + 0x131;
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        bVar7 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[unitID].gfxNumber =
             DAT_UnitsState.units[unitID].facingDirectionMapOrientationCorrected + 0x129 + iVar6 * 8
        ;
        if (bVar7) {
          return;
        }
      }
      DAT_UnitsState.units[unitID].animationCycleNumber = 0;
      Map::Units::UnitsState::resumeMovementIfNoAttackTarget(&DAT_UnitsState,unitID);
      return;
    }
    if (UVar4 == US_DEATH_01) {
      DAT_UnitsState.units[unitID].facingDirection = 0;
      DAT_UnitsState.units[unitID].animationSpeed = 3;
      DAT_UnitsState.units[unitID].field_0x30_animRelated = 0;
      iVar6 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field248_0x4ab0[DAT_UnitsState.units[unitID].animationCycleNumber];
      DAT_UnitsState.units[unitID].animationFrame = iVar6;
      if (iVar6 < 1) {
        DAT_UnitsState.units[unitID].gfxNumber = 0x118;
        DAT_UnitsState.units[unitID].state.generic = US_DISAPPEAR;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar6 = iVar6 + 0x100;
    }
    else {
      uVar8 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(unitID);
      if ((int)uVar8 == 0) {
        if ((short)((uint6)uVar8 >> 0x20) != 0x6e) {
          DAT_UnitsState.units[unitID].state.generic = US_DETERMINE_NEXT_STATEUnk;
          Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(unitID);
          return;
        }
        pbVar1 = &DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown;
        *pbVar1 = *pbVar1 + 1;
        if (' ' < (char)DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown) {
          DAT_UnitsState.units[unitID].disappearFadeAlphaCountdown = 0x20;
        }
        psVar2 = &DAT_UnitsState.units[unitID].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if ((0x20 < DAT_UnitsState.units[unitID].updateTickTracker) &&
           (DAT_UnitsState.units[unitID].logicalState = ULS_REMOVE,
           DAT_UnitsState.units[unitID].killedFlagUnk == 0)) {
          Game::GameStateStructures::setLastEncounteredTroopUnit
                    (&DAT_GameState,(int)DAT_UnitsState.units[unitID].owner,unitID);
          unitID = DAT_CurrentUnitSlotID;
        }
        DAT_BuildingsState.buildings[DAT_UnitsState.units[unitID].workplaceBuildingID_1].
        idleTimerUnk = 4000;
        return;
      }
      DAT_UnitsState.units[unitID].facingDirection = 0;
      DAT_UnitsState.units[unitID].animationSpeed = 3;
      DAT_UnitsState.units[unitID].field_0x30_animRelated = 0;
      iVar6 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field248_0x4ab0[DAT_UnitsState.units[unitID].animationCycleNumber];
      DAT_UnitsState.units[unitID].animationFrame = iVar6;
      if (iVar6 < 1) {
        DAT_UnitsState.units[unitID].gfxNumber = 0x130;
        DAT_UnitsState.units[unitID].state.generic = US_DISAPPEAR;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar6 = iVar6 + 0x118;
    }
    bVar7 = DAT_UnitHasBecomeIdle != 0;
    DAT_UnitsState.units[unitID].gfxNumber = iVar6;
    if (bVar7) {
      DAT_UnitsState.units[unitID].state.generic = US_DISAPPEAR;
      return;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateQuarryWorker @ 00550d70 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateQuarryWorker(void)

{
  byte *pbVar1;
  int *piVar2;
  short *psVar3;
  byte bVar4;
  short sVar5;
  short sVar6;
  UnitStateShort UVar7;
  int iVar8;
  BOOLEnum BVar9;
  uint uVar10;
  int iVar11;
  int iVar12;
  uint uVar13;
  bool bVar14;
  undefined6 uVar15;
  
  uVar10 = DAT_CurrentUnitSlotID;
  sVar5 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  iVar11 = (int)sVar5;
  sVar6 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
  iVar12 = (int)DAT_BuildingsState.buildings[iVar11].oxTetherRelatedUnitID;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementSpeed = 1;
  DAT_UnitsState.units[uVar10].field171_0x300 = 7;
  uVar13 = DAT_CurrentUnitSlotID;
  UVar7 = DAT_UnitsState.units[uVar10].state.generic;
  if (UVar7 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    if (DAT_UnitsState.units[uVar10].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar10].goToRallyPoint == 0) {
        return;
      }
      DAT_UnitsState.units[uVar10].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar10].state.generic = US_RELOAD_WEAPONUnk;
      DAT_UnitsState.units[uVar10].destinationNeeded = 2;
      return;
    }
    pbVar1 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
    *pbVar1 = *pbVar1 - 1;
    if (-1 < (char)*pbVar1) {
      return;
    }
    DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar10].isDisappearingUnk = 0;
    return;
  }
  if (UVar7 == US_IDLEUnk) {
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar10].field134_0x2ac = 1;
    piVar2 = &DAT_UnitsState.units[uVar10].animationCycleNumber;
    *piVar2 = *piVar2 + 1;
    if (DAT_UnitsState.units[uVar10].animationCycleNumber < 0x14) {
      return;
    }
    if (DAT_BuildingsState.buildings[iVar11].resourceStone < 8) {
      iVar11 = Map::Buildings::BuildingsState::findQuarryPileThatIsCloseAndHasMostStone
                         (&DAT_BuildingsState,(int)sVar6,(int)DAT_UnitsState.units[uVar10].x,
                          (int)DAT_UnitsState.units[uVar10].y,DAT_CurrentUnitSlotID);
      iVar12 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar11,1);
      uVar10 = DAT_CurrentUnitSlotID;
      if (iVar12 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar11;
        DAT_UnitsState.units[uVar10].targetUID = DAT_BuildingsState.buildings[iVar11].uid;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar10,(int)DAT_BuildingsState.buildings[iVar11].buildingEntryX,
                   (int)DAT_BuildingsState.buildings[iVar11].buildingEntryY,0);
        uVar10 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_MOVE_TO_DESTINATION;
        DAT_UnitsState.units[uVar10].resourceToDeposit = 0;
      }
      DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
      return;
    }
    iVar11 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                       (&DAT_BuildingsState,RT_STONE,1,(int)DAT_UnitsState.units[uVar10].owner);
    iVar8 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar11,1);
    uVar10 = DAT_CurrentUnitSlotID;
    if (iVar8 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar11;
      DAT_UnitsState.units[uVar10].targetUID = DAT_BuildingsState.buildings[iVar11].uid;
      BVar9 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar10,
                         (int)DAT_BuildingsState.buildings[iVar11].buildingEntryX,
                         (int)DAT_BuildingsState.buildings[iVar11].buildingEntryY,0);
      uVar10 = DAT_CurrentUnitSlotID;
      if (BVar9 != FALSE) {
        Map::Units::UnitsState::tracePathFromLadderExitSetDestination
                  (&DAT_UnitsState,DAT_CurrentUnitSlotID);
        DAT_UnitsState.units[uVar10].state.generic = 3;
        DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar10].workplaceBuildingID_1].
        resourceStone = 0;
        iVar11 = ComputeGoodsProduced(iVar12,8,TRUE);
        DAT_UnitsState.units[iVar12].resourceToDeposit = (short)iVar11;
      }
    }
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    return;
  }
  if (UVar7 != US_LOOK_AROUNDUnk) {
    if (UVar7 != 2) {
      if (UVar7 == 3) {
        IncrementAndOptionalUpdateAVValueRelated(DAT_CurrentUnitSlotID,FALSE);
        DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
        bVar14 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
        DAT_UnitsState.units[uVar10].movementSpeed = 3;
        if (bVar14) {
          DAT_UnitsState.units[uVar10].movementSpeed = 1;
        }
        BVar9 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar13);
        if (BVar9 == FALSE) {
          return;
        }
        IncrementAndOptionalUpdateAVValueRelated(uVar13,TRUE);
        DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar10].resourceToDeposit = 0;
        DAT_UnitsState.units[uVar10].state.generic = US_RELOAD_WEAPONUnk;
        DAT_UnitsState.units[uVar10].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
      if (UVar7 == US_FIRE_WEAPONUnk) {
        DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
        DAT_UnitsState.units[uVar10].field134_0x2ac = 1;
        piVar2 = &DAT_UnitsState.units[uVar10].animationCycleNumber;
        *piVar2 = *piVar2 + 1;
        if (DAT_UnitsState.units[uVar10].animationCycleNumber < 5) {
          return;
        }
        sVar5 = DAT_UnitsState.units[iVar12].resourceToDeposit;
        if (sVar5 < 0) {
          return;
        }
        DAT_UnitsState.units[iVar12].resourceToDeposit = sVar5 + -1;
        DAT_UnitsState.units[uVar10].resourceToDeposit = 1;
        iVar11 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                           (&DAT_BuildingsState,RT_STONE,1,(int)DAT_UnitsState.units[uVar10].owner);
        iVar12 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar11,1);
        uVar10 = DAT_CurrentUnitSlotID;
        if (iVar12 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar11;
          DAT_UnitsState.units[uVar10].targetUID = DAT_BuildingsState.buildings[iVar11].uid;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar10,(int)DAT_BuildingsState.buildings[iVar11].buildingEntryX
                     ,(int)DAT_BuildingsState.buildings[iVar11].buildingEntryY,0);
          uVar10 = DAT_CurrentUnitSlotID;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 0x66;
        }
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        return;
      }
      if (UVar7 == US_RELOAD_WEAPONUnk) {
        DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
        bVar14 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
        DAT_UnitsState.units[uVar10].movementSpeed =
             (ushort)(7 < DAT_UnitsState.units[uVar10].currentIndexInPathPlan) * 2 + 1;
        if (bVar14) {
          DAT_UnitsState.units[uVar10].movementSpeed = 1;
        }
        uVar13 = DAT_CurrentUnitSlotID;
        IncrementAndOptionalUpdateAVValueRelated(DAT_CurrentUnitSlotID,FALSE);
        if (DAT_UnitsState.units[uVar10].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
          BVar9 = ConsiderTakingABreakUnk(uVar13);
          if (BVar9 != FALSE) {
            return;
          }
          BVar9 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar13,(int)DAT_UnitsState.units[uVar10].targetX_2,
                             (int)DAT_UnitsState.units[uVar10].targetY_2,0);
          uVar13 = DAT_CurrentUnitSlotID;
          if (BVar9 == FALSE) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].state =
                 (UnitStateUnion)DAT_UnitsState.units[DAT_CurrentUnitSlotID].field171_0x300;
            return;
          }
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded =
               DNE_DESTINATION_HAS_BEEN_SET;
          uVar10 = uVar13;
        }
        BVar9 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar13);
        if (BVar9 == FALSE) {
          return;
        }
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar10].state.generic = US_IDLEUnk;
        return;
      }
      if (UVar7 == US_MOVE_TO_DESTINATION) {
        IncrementAndOptionalUpdateAVValueRelated(DAT_CurrentUnitSlotID,FALSE);
        if (DAT_UnitsState.units[uVar10].resourceToDeposit == 0) {
          DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
        }
        else {
          bVar14 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
          DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
          DAT_UnitsState.units[uVar10].movementSpeed = 3;
          if (bVar14) {
            DAT_UnitsState.units[uVar10].movementSpeed = 1;
          }
        }
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
        BVar9 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar13);
        if (BVar9 == FALSE) {
          return;
        }
        DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        if (DAT_UnitsState.units[uVar10].resourceToDeposit == 0) {
          DAT_UnitsState.units[uVar10].state.generic = 2;
          return;
        }
        piVar2 = &DAT_BuildingsState.buildings[iVar11].resourceStone;
        *piVar2 = *piVar2 + 1;
        DAT_UnitsState.units[uVar10].state.generic = US_IDLEUnk;
        return;
      }
      if (UVar7 == 0x66) {
        if (DAT_UnitsState.units[uVar10].resourceToDeposit == 0) {
          DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
        }
        else {
          bVar14 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
          DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
          DAT_UnitsState.units[uVar10].movementSpeed = 3;
          if (bVar14) {
            DAT_UnitsState.units[uVar10].movementSpeed = 1;
          }
        }
        uVar13 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
        BVar9 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar13);
        if (BVar9 == FALSE) {
          return;
        }
        DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        if (DAT_UnitsState.units[uVar10].resourceToDeposit == 0) {
          DAT_UnitsState.units[uVar10].state.generic = US_FIRE_WEAPONUnk;
          return;
        }
        iVar11 = Map::Buildings::BuildingsState::canBuildingStoreTheAmount
                           (&DAT_BuildingsState,
                            (int)DAT_UnitsState.units[uVar10].targetID_OR_targetBuildingID,RT_STONE,
                            0x30);
        if (iVar11 == 0) {
          iVar11 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                             (&DAT_BuildingsState,RT_STONE,1,
                              (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
          iVar12 = Map::Buildings::BuildingsState::buildingIsAccessible
                             (&DAT_BuildingsState,iVar11,1);
          uVar10 = DAT_CurrentUnitSlotID;
          if (iVar12 != 0) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar11
            ;
            DAT_UnitsState.units[uVar10].targetUID = DAT_BuildingsState.buildings[iVar11].uid;
            BVar9 = Map::Units::UnitsState::setDestinationForUnit
                              (&DAT_UnitsState,uVar10,
                               (int)DAT_BuildingsState.buildings[iVar11].buildingEntryX,
                               (int)DAT_BuildingsState.buildings[iVar11].buildingEntryY,0);
            if (BVar9 != FALSE) {
              return;
            }
          }
          uVar10 = DAT_CurrentUnitSlotID;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
          DAT_UnitsState.units[uVar10].state.generic = 3;
          return;
        }
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_STONE,1,0x30,1);
        uVar10 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,
                   (int)DAT_UnitsState.units[uVar10].y,FX_DROP_PLANK);
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
        return;
      }
      if (UVar7 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
        DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
        uVar13 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
        SetRestingForUnit(uVar13);
        return;
      }
      if (UVar7 == 0x6c) {
        DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
        DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
        return;
      }
      if (UVar7 == US_MELEE_ATTACK) {
        DAT_UnitsState.units[uVar10].animationSpeed = 3;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
        iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field220_0x41bc[DAT_UnitsState.units[uVar10].animationCycleNumber];
        DAT_UnitsState.units[uVar10].animationFrame = iVar11;
        if (iVar11 < 1) {
          DAT_UnitsState.units[uVar10].gfxNumber =
               DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0x131;
          DAT_UnitHasBecomeIdle = 1;
        }
        else {
          bVar14 = DAT_UnitHasBecomeIdle == 0;
          DAT_UnitsState.units[uVar10].gfxNumber =
               DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0x129 +
               iVar11 * 8;
          if (bVar14) {
            return;
          }
        }
        uVar13 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        Map::Units::UnitsState::resumeMovementIfNoAttackTarget(&DAT_UnitsState,uVar13);
        return;
      }
      if (UVar7 == US_DEATH_01) {
        DAT_UnitsState.units[uVar10].facingDirection = 0;
        DAT_UnitsState.units[uVar10].animationSpeed = 3;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
        iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field248_0x4ab0[DAT_UnitsState.units[uVar10].animationCycleNumber];
        DAT_UnitsState.units[uVar10].animationFrame = iVar11;
        if (iVar11 < 1) {
          DAT_UnitsState.units[uVar10].gfxNumber = 0x118;
          DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
          DAT_UnitHasBecomeIdle = 1;
          return;
        }
        bVar14 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x100;
        if (bVar14) {
          return;
        }
        DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
        return;
      }
      uVar15 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(DAT_CurrentUnitSlotID);
      if ((int)uVar15 == 0) {
        if ((short)((uint6)uVar15 >> 0x20) != 0x6e) {
          return;
        }
        pbVar1 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
        *pbVar1 = *pbVar1 + 1;
        if (' ' < (char)DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown) {
          DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x20;
        }
        psVar3 = &DAT_UnitsState.units[uVar10].updateTickTracker;
        *psVar3 = *psVar3 + 1;
        if ((0x20 < DAT_UnitsState.units[uVar10].updateTickTracker) &&
           (DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE,
           DAT_UnitsState.units[uVar10].killedFlagUnk == 0)) {
          Game::GameStateStructures::setLastEncounteredTroopUnit
                    (&DAT_GameState,(int)DAT_UnitsState.units[uVar10].owner,uVar13);
          uVar13 = DAT_CurrentUnitSlotID;
        }
        DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar13].workplaceBuildingID_1].
        idleTimerUnk = 4000;
        return;
      }
      DAT_UnitsState.units[uVar10].facingDirection = 0;
      DAT_UnitsState.units[uVar10].animationSpeed = 3;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
      iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field248_0x4ab0[DAT_UnitsState.units[uVar10].animationCycleNumber];
      DAT_UnitsState.units[uVar10].animationFrame = iVar11;
      if (0 < iVar11) {
        bVar14 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar10].gfxNumber = iVar11 + 0x118;
        if (bVar14) {
          return;
        }
        DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
        return;
      }
      DAT_UnitsState.units[uVar10].gfxNumber = 0x130;
      DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
      DAT_UnitHasBecomeIdle = 1;
      return;
    }
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar10].field134_0x2ac = 1;
    if (DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar10].targetID_OR_targetBuildingID].uid
        == DAT_UnitsState.units[uVar10].targetUID) {
      piVar2 = &DAT_UnitsState.units[uVar10].animationCycleNumber;
      *piVar2 = *piVar2 + 1;
      if (DAT_UnitsState.units[uVar10].animationCycleNumber < 0x14) {
        return;
      }
      iVar12 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                         (&DAT_BuildingsState,
                          (int)DAT_UnitsState.units[uVar10].targetID_OR_targetBuildingID,
                          DAT_UnitsState.units[uVar10].targetUID,RT_STONE);
      if (0 < iVar12) {
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        iVar12 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar11,1);
        if (iVar12 != 0) {
          Map::Buildings::BuildingsState::addResourceToStockpile
                    (&DAT_BuildingsState,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                     DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_STONE,-1,0x30,1);
          uVar10 = DAT_CurrentUnitSlotID;
          iVar12 = DAT_BuildingsState.buildings[iVar11].uid;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = sVar5;
          DAT_UnitsState.units[uVar10].targetUID = iVar12;
          BVar9 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar10,
                             (int)DAT_BuildingsState.buildings[iVar11].buildingEntryX,
                             (int)DAT_BuildingsState.buildings[iVar11].buildingEntryY,0);
          uVar10 = DAT_CurrentUnitSlotID;
          if (BVar9 != FALSE) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_MOVE_TO_DESTINATION;
            DAT_UnitsState.units[uVar10].resourceToDeposit = 1;
            bVar4 = DAT_UnitsState.units[uVar10].field317_0x410;
            if ('\0' < (char)bVar4) {
              DAT_UnitsState.units[uVar10].field317_0x410 = bVar4 - 1;
            }
          }
        }
      }
      uVar10 = DAT_CurrentUnitSlotID;
      if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit != 0) {
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar10].field317_0x410 = 8;
      DAT_UnitsState.units[uVar10].state.generic = US_IDLEUnk;
      return;
    }
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar10].resourceToDeposit = 0;
    goto LAB_005510bc;
  }
  DAT_UnitsState.units[uVar10].animationSpeed = 2;
  DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
  DAT_UnitsState.units[uVar10].field42_0x58 = 1;
  DAT_UnitsState.units[uVar10].field134_0x2ac = 1;
  iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                      field249_0x4ad4[DAT_UnitsState.units[uVar10].animationCycleNumber];
  DAT_UnitsState.units[uVar10].animationFrame = iVar12;
  iVar11 = DAT_UnitHasBecomeIdle;
  if (iVar12 < 1) {
    iVar11 = 1;
    DAT_UnitsState.units[uVar10].gfxNumber = 0x18;
    DAT_UnitHasBecomeIdle = 1;
LAB_00551069:
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
  }
  else {
    bVar14 = DAT_UnitHasBecomeIdle != 0;
    DAT_UnitsState.units[uVar10].gfxNumber = iVar12;
    if (bVar14) goto LAB_00551069;
  }
  iVar12 = SetStateToFreetimeWalking(DAT_CurrentUnitSlotID,iVar11,7);
  if ((iVar12 != 0) || (iVar11 == 0)) {
    return;
  }
  psVar3 = &DAT_UnitsState.units[uVar10].substate;
  *psVar3 = *psVar3 + 1;
  if (6 < DAT_UnitsState.units[uVar10].substate) {
    DAT_UnitsState.units[uVar10].substate = 0;
  }
  DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
LAB_005510bc:
  DAT_UnitsState.units[uVar10].state.generic = US_RELOAD_WEAPONUnk;
  DAT_UnitsState.units[uVar10].destinationNeeded = DNE_DESTINATION_NEEDED;
  return;
}


// ================= _HoldStrong::Global::UpdatePitchman @ 00551980 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdatePitchman(void)

{
  byte *pbVar1;
  int *piVar2;
  short *psVar3;
  UnitStateShort UVar4;
  int iVar5;
  int iVar6;
  BOOLEnum BVar7;
  uint uVar8;
  bool bVar9;
  undefined6 uVar10;
  
  uVar8 = DAT_CurrentUnitSlotID;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].field171_0x300 = 5;
  UVar4 = DAT_UnitsState.units[uVar8].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar8].resourceToDeposit = 0;
    if (DAT_UnitsState.units[uVar8].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar8].goToRallyPoint != 0) {
        DAT_UnitsState.units[uVar8].goToRallyPoint = 0;
        DAT_UnitsState.units[uVar8].state.generic = US_RELOAD_WEAPONUnk;
        DAT_UnitsState.units[uVar8].destinationNeeded = 2;
        return;
      }
      piVar2 = &DAT_UnitsState.units[uVar8].animationCycleNumber;
      *piVar2 = *piVar2 + 1;
      if (9 < DAT_UnitsState.units[uVar8].animationCycleNumber) {
        iVar5 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar8,1);
        uVar8 = DAT_CurrentUnitSlotID;
        if (iVar5 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID =
             DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
        DAT_UnitsState.units[uVar8].targetUID =
             DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar8].workplaceBuildingID_1].uid;
        DAT_UnitsState.units[uVar8].state.generic = US_RELOAD_WEAPONUnk;
        DAT_UnitsState.units[uVar8].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
    }
    else {
      pbVar1 = &DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar8].isDisappearingUnk = 0;
        return;
      }
    }
  }
  else if (UVar4 == US_AIM_WEAPONUnk) {
    DAT_UnitsState.units[uVar8].animationSpeed = 2;
    DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar8].field42_0x58 = 1;
    DAT_UnitsState.units[uVar8].field134_0x2ac = 1;
    iVar6 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field247_0x4a34[DAT_UnitsState.units[uVar8].animationCycleNumber];
    DAT_UnitsState.units[uVar8].animationFrame = iVar6;
    iVar5 = DAT_UnitHasBecomeIdle;
    if (iVar6 < 1) {
      DAT_UnitsState.units[uVar8].gfxNumber = 0x128;
      DAT_UnitHasBecomeIdle = 1;
      iVar5 = 1;
    }
    else {
      DAT_UnitsState.units[uVar8].gfxNumber = iVar6 + 0x120;
    }
    iVar6 = SetStateToFreetimeWalking(uVar8,iVar5,7);
    if ((iVar6 == 0) && (iVar5 != 0)) {
      DAT_UnitsState.units[uVar8].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar8].state.generic = US_RELOAD_WEAPONUnk;
      return;
    }
  }
  else if (UVar4 == US_RELOAD_WEAPONUnk) {
    DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
    IncrementAndOptionalUpdateAVValueRelated(uVar8,FALSE);
    if (DAT_UnitsState.units[uVar8].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      BVar7 = ConsiderTakingABreakUnk(uVar8);
      if (BVar7 != FALSE) {
        return;
      }
      BVar7 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar8,(int)DAT_UnitsState.units[uVar8].targetX_2,
                         (int)DAT_UnitsState.units[uVar8].targetY_2,0);
      uVar8 = DAT_CurrentUnitSlotID;
      if (BVar7 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[uVar8].updateTickTracker = 0;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    }
    BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar8);
    if (BVar7 != FALSE) {
      DAT_UnitsState.units[uVar8].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar8].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar8].engineerManningSiegeStateRef_checkType = 2;
      DAT_UnitsState.units[uVar8].cachedState = US_IDLEUnk;
      DAT_UnitsState.units[uVar8].updateTickTracker = 0;
      return;
    }
  }
  else if (UVar4 == US_IDLEUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar8,FALSE);
    iVar5 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                      (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar8].workplaceBuildingID_1,1)
    ;
    if (iVar5 != 0) {
      Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                (&DAT_BuildingsState,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,3);
      uVar8 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar8].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0x20;
      DAT_UnitsState.units[uVar8].engineerManningSiegeStateRef_checkType = 0xfe;
      DAT_UnitsState.units[uVar8].cachedState = 2;
      DAT_UnitsState.units[uVar8].updateTickTracker = 0;
      DAT_UnitsState.units[uVar8].resourceToDeposit = 1;
      DAT_UnitsState.units[uVar8].field42_0x58 = 1;
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar8);
      uVar8 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
      return;
    }
  }
  else if (UVar4 == 2) {
    DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
    psVar3 = &DAT_UnitsState.units[uVar8].updateTickTracker;
    *psVar3 = *psVar3 + 1;
    if (0x14 < DAT_UnitsState.units[uVar8].updateTickTracker) {
      DAT_UnitsState.units[uVar8].updateTickTracker = 0;
      iVar5 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                        (&DAT_BuildingsState,RT_PITCH,1,(int)DAT_UnitsState.units[uVar8].owner);
      iVar6 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar5,1);
      if (iVar6 != 0) {
        BVar7 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                           (int)DAT_BuildingsState.buildings[iVar5].buildingEntryX,
                           (int)DAT_BuildingsState.buildings[iVar5].buildingEntryY,0);
        uVar8 = DAT_CurrentUnitSlotID;
        if (BVar7 != FALSE) {
          iVar6 = DAT_BuildingsState.buildings[iVar5].uid;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar5;
          DAT_UnitsState.units[uVar8].targetUID = iVar6;
          DAT_UnitsState.units[uVar8].state.generic = 3;
          iVar5 = ComputeGoodsProduced(uVar8,1,TRUE);
          DAT_UnitsState.units[uVar8].resourceToDeposit = (short)iVar5;
          return;
        }
      }
    }
  }
  else if (UVar4 == 3) {
    DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
    IncrementAndOptionalUpdateAVValueRelated(uVar8,FALSE);
    psVar3 = &DAT_UnitsState.units[uVar8].updateTickTracker;
    *psVar3 = *psVar3 + 1;
    if ((4 < DAT_UnitsState.units[uVar8].updateTickTracker) &&
       (BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar8),
       BVar7 != FALSE)) {
      DAT_UnitsState.units[uVar8].updateTickTracker = 0;
      iVar5 = Map::Buildings::BuildingsState::canBuildingStoreTheAmount
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar8].targetID_OR_targetBuildingID,RT_PITCH,0x10
                        );
      if (iVar5 == 0) {
        iVar5 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                          (&DAT_BuildingsState,RT_PITCH,1,
                           (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
        iVar6 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar5,1);
        uVar8 = DAT_CurrentUnitSlotID;
        if (iVar6 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar5;
          DAT_UnitsState.units[uVar8].targetUID = DAT_BuildingsState.buildings[iVar5].uid;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar8,(int)DAT_BuildingsState.buildings[iVar5].buildingEntryX,
                     (int)DAT_BuildingsState.buildings[iVar5].buildingEntryY,0);
          uVar8 = DAT_CurrentUnitSlotID;
        }
      }
      else {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_PITCH,1,0x10,1);
        uVar8 = DAT_CurrentUnitSlotID;
        piVar2 = DAT_GameSynchronyState.finalResults.finalPitchProduced +
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
        *piVar2 = *piVar2 + 1;
        psVar3 = &DAT_UnitsState.units[uVar8].resourceToDeposit;
        *psVar3 = *psVar3 + -1;
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar8].x,
                   (int)DAT_UnitsState.units[uVar8].y,FX_STOCK_PITCH);
        uVar8 = DAT_CurrentUnitSlotID;
      }
      if (DAT_UnitsState.units[uVar8].resourceToDeposit < 1) {
        IncrementAndOptionalUpdateAVValueRelated(uVar8,TRUE);
        iVar5 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar8,1);
        uVar8 = DAT_CurrentUnitSlotID;
        if (iVar5 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
        DAT_UnitsState.units[uVar8].destinationNeeded = DNE_DESTINATION_NEEDED;
        DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 1;
        return;
      }
    }
  }
  else {
    if (UVar4 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
      DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
      SetRestingForUnit(uVar8);
      return;
    }
    if (UVar4 == 0x6c) {
      DAT_UnitsState.units[uVar8].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 1;
      return;
    }
    if (UVar4 == US_JESTER_ROAM_TO) {
      pbVar1 = &DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 + DAT_UnitsState.units[uVar8].engineerManningSiegeStateRef_checkType;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0;
      }
      else if ('\x1f' < (char)DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown) {
        DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0x1f;
      }
      psVar3 = &DAT_UnitsState.units[uVar8].updateTickTracker;
      *psVar3 = *psVar3 + 1;
      if (0x10 < DAT_UnitsState.units[uVar8].updateTickTracker) {
        DAT_UnitsState.units[uVar8].updateTickTracker = 0;
        DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar8].state = (UnitStateUnion)DAT_UnitsState.units[uVar8].cachedState;
        if ('\0' < (char)DAT_UnitsState.units[uVar8].engineerManningSiegeStateRef_checkType) {
          Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar8);
        }
        Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                  (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar8].workplaceBuildingID_1,2);
        return;
      }
    }
    else {
      if (UVar4 == US_DEATH_01) {
        DAT_UnitsState.units[uVar8].facingDirection = 0;
        DAT_UnitsState.units[uVar8].animationSpeed = 2;
        DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0;
        iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field16_0xac4[DAT_UnitsState.units[uVar8].animationCycleNumber];
        DAT_UnitsState.units[uVar8].animationFrame = iVar5;
        if (iVar5 < 1) {
          DAT_UnitsState.units[uVar8].gfxNumber = 0x110;
          DAT_UnitsState.units[uVar8].state.generic = US_DISAPPEAR;
          DAT_UnitHasBecomeIdle = 1;
          return;
        }
        iVar5 = iVar5 + 0x100;
      }
      else {
        uVar10 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar8);
        if ((int)uVar10 == 0) {
          if ((short)((uint6)uVar10 >> 0x20) != 0x6e) {
            DAT_UnitsState.units[uVar8].state.generic = US_DETERMINE_NEXT_STATEUnk;
            Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar8);
            return;
          }
          pbVar1 = &DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown;
          *pbVar1 = *pbVar1 + 1;
          if (' ' < (char)DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown) {
            DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0x20;
          }
          psVar3 = &DAT_UnitsState.units[uVar8].updateTickTracker;
          *psVar3 = *psVar3 + 1;
          if ((0x20 < DAT_UnitsState.units[uVar8].updateTickTracker) &&
             (DAT_UnitsState.units[uVar8].logicalState = ULS_REMOVE,
             DAT_UnitsState.units[uVar8].killedFlagUnk == 0)) {
            Game::GameStateStructures::setLastEncounteredTroopUnit
                      (&DAT_GameState,(int)DAT_UnitsState.units[uVar8].owner,uVar8);
            uVar8 = DAT_CurrentUnitSlotID;
          }
          DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar8].workplaceBuildingID_1].
          idleTimerUnk = 4000;
          return;
        }
        DAT_UnitsState.units[uVar8].facingDirection = 0;
        DAT_UnitsState.units[uVar8].animationSpeed = 2;
        DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0;
        iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field16_0xac4[DAT_UnitsState.units[uVar8].animationCycleNumber];
        DAT_UnitsState.units[uVar8].animationFrame = iVar5;
        if (iVar5 < 1) {
          DAT_UnitsState.units[uVar8].gfxNumber = 0x120;
          DAT_UnitsState.units[uVar8].state.generic = US_DISAPPEAR;
          DAT_UnitHasBecomeIdle = 1;
          return;
        }
        iVar5 = iVar5 + 0x110;
      }
      bVar9 = DAT_UnitHasBecomeIdle != 0;
      DAT_UnitsState.units[uVar8].gfxNumber = iVar5;
      if (bVar9) {
        DAT_UnitsState.units[uVar8].state.generic = US_DISAPPEAR;
        return;
      }
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateWheatFarmer @ 005521d0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateWheatFarmer(void)

{
  byte *pbVar1;
  short *psVar2;
  byte bVar3;
  UnitStateShort UVar4;
  uint uVar5;
  BOOLEnum BVar6;
  uint uVar7;
  short sVar8;
  int iVar9;
  int iVar10;
  int iVar11;
  bool bVar12;
  undefined6 uVar13;
  
  uVar7 = DAT_CurrentUnitSlotID;
  iVar11 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].field171_0x300 = 1;
  UVar4 = DAT_UnitsState.units[uVar7].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar7].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar7].goToRallyPoint == 0) {
        return;
      }
      DAT_UnitsState.units[uVar7].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar7].state.generic = 2;
      DAT_UnitsState.units[uVar7].destinationNeeded = 2;
      return;
    }
    pbVar1 = &DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown;
    *pbVar1 = *pbVar1 - 1;
    if (-1 < (char)*pbVar1) {
      return;
    }
    DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar7].isDisappearingUnk = 0;
    return;
  }
  if (UVar4 == US_IDLEUnk) {
    DAT_UnitsState.units[uVar7].animationSpeed = 2;
    DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar7].field42_0x58 = 1;
    DAT_UnitsState.units[uVar7].field134_0x2ac = 1;
    iVar10 = DAT_UnitsState.units[uVar7].animationCycleNumber;
    if (DAT_UnitsState.units[uVar7].substate == 0) {
      bVar3 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field252_0x4bf4
              [iVar10];
    }
    else {
      bVar3 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field253_0x4c9c
              [iVar10];
    }
    iVar9 = (int)(char)bVar3;
    DAT_UnitsState.units[uVar7].animationFrame = iVar9;
    iVar10 = DAT_UnitHasBecomeIdle;
    if (iVar9 < 1) {
      iVar10 = 1;
      DAT_UnitsState.units[uVar7].gfxNumber = 0x300;
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      DAT_UnitsState.units[uVar7].gfxNumber = iVar9 + 0x300;
    }
    iVar9 = SetStateToFreetimeWalking(uVar7,iVar10,0);
    if ((iVar9 != 0) || (iVar10 == 0)) {
      return;
    }
    DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
    iVar10 = Map::Buildings::BuildingsState::isFarmTileReadyForWheatStageChange
                       (&DAT_BuildingsState,iVar11);
    uVar7 = DAT_CurrentUnitSlotID;
    if (iVar10 == 0) {
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state =
         *(UnitStateUnion *)&DAT_BuildingsState.buildings[iVar11].wheatGrowStateRelated;
    uVar5 = DAT_BuildingsState.farmerDestinationTile;
    sVar8 = DAT_ViewportRenderState.tileTranslationMatrix_YComponent
            [DAT_BuildingsState.farmerDestinationTile];
    DAT_UnitsState.units[uVar7].destinationYPosition = sVar8;
    sVar8 = (short)uVar5 - (short)DAT_ViewportRenderState.translationMatrix[sVar8].addXgetTile;
    DAT_UnitsState.units[uVar7].destinationXPosition = sVar8;
    BVar6 = Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,uVar7,(int)sVar8,
                       (int)DAT_UnitsState.units[uVar7].destinationYPosition,0);
    if (BVar6 == FALSE) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
      return;
    }
  }
  else {
    if (UVar4 == 2) {
      IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
      if (DAT_UnitsState.units[uVar7].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        BVar6 = ConsiderTakingABreakUnk(uVar7);
        if (BVar6 != FALSE) {
          return;
        }
        BVar6 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,uVar7,(int)DAT_UnitsState.units[uVar7].targetX_2,
                           (int)DAT_UnitsState.units[uVar7].targetY_2,0);
        uVar7 = DAT_CurrentUnitSlotID;
        if (BVar6 == FALSE) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
          DAT_UnitsState.units[uVar7].updateTickTracker = 0;
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
      DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
      DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
      BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
      if (BVar6 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar7].state.generic = US_IDLEUnk;
      return;
    }
    if (UVar4 == 3) {
      IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
      DAT_UnitsState.units[uVar7].animationSheetFrameOffset =
           ((DAT_UnitsState.units[uVar7].totalSizeOfPathPlan <=
            DAT_UnitsState.units[uVar7].currentIndexInPathPlan) - 1 & 0xffffff80) + 0x81;
      BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
      if (BVar6 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar7].state.generic = US_RELOAD_WEAPONUnk;
      iVar11 = DAT_UnitsState.units[uVar7].destinationTilePosition;
      DAT_UnitHasBecomeIdle = 0;
      Map::Navigation::DirectionAlgorithmState::calculateOrientation
                (&DAT_DirectionAlgorithmState,(int)DAT_UnitsState.units[uVar7].x,
                 (int)DAT_UnitsState.units[uVar7].y,
                 iVar11 - DAT_ViewportRenderState.translationMatrix
                          [DAT_ViewportRenderState.tileTranslationMatrix_YComponent[iVar11]].
                          addXgetTile,
                 (int)DAT_ViewportRenderState.tileTranslationMatrix_YComponent[iVar11]);
      if (DAT_DirectionAlgorithmState.orientation == 0xf) {
        DAT_DirectionAlgorithmState.orientation = 4;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection =
           (short)DAT_DirectionAlgorithmState.orientation;
      return;
    }
    if (UVar4 == US_RELOAD_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar7].field42_0x58 = 0;
      DAT_UnitsState.units[uVar7].field234_0x37e = 0;
      DAT_UnitsState.units[uVar7].substate = 1;
      iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field254_0x4ce8[DAT_UnitsState.units[uVar7].animationCycleNumber];
      DAT_UnitsState.units[uVar7].animationFrame = iVar10;
      if (iVar10 < 1) {
        DAT_UnitsState.units[uVar7].gfxNumber =
             DAT_UnitsState.units[uVar7].facingDirectionMapOrientationCorrected + 0x81;
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        DAT_UnitsState.units[uVar7].gfxNumber =
             DAT_UnitsState.units[uVar7].facingDirectionMapOrientationCorrected + 0x81 + iVar10 * 8;
      }
      iVar10 = DAT_UnitsState.units[uVar7].animationCycleNumber;
      if (iVar10 == 8) {
        DAT_TileMapState.DamageLayer[DAT_UnitsState.units[uVar7].destinationTilePosition] = 1;
      }
      if ((iVar10 == 4) &&
         (DAT_UnitsState.units[uVar7].animationCycleNumberHasJustIncremented != FALSE)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar7].x,
                   (int)DAT_UnitsState.units[uVar7].y,FX_HOE);
      }
      if (DAT_UnitHasBecomeIdle == 0) {
        return;
      }
      iVar10 = Map::Buildings::BuildingsState::isFarmTileReadyForWheatStageChange
                         (&DAT_BuildingsState,iVar11);
      uVar7 = DAT_CurrentUnitSlotID;
      if ((iVar10 == 0) ||
         (*(short *)&DAT_BuildingsState.buildings[iVar11].wheatGrowStateRelated != 3)) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
        DAT_UnitsState.units[uVar7].destinationNeeded = 2;
        DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
      uVar5 = DAT_BuildingsState.farmerDestinationTile;
      sVar8 = DAT_ViewportRenderState.tileTranslationMatrix_YComponent
              [DAT_BuildingsState.farmerDestinationTile];
      DAT_UnitsState.units[uVar7].destinationYPosition = sVar8;
      sVar8 = (short)uVar5 - (short)DAT_ViewportRenderState.translationMatrix[sVar8].addXgetTile;
      DAT_UnitsState.units[uVar7].destinationXPosition = sVar8;
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,uVar7,(int)sVar8,
                 (int)DAT_UnitsState.units[uVar7].destinationYPosition,0);
    }
    else {
      if (UVar4 == US_AIM_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
        DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 0x101;
        DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
        DAT_UnitsState.units[uVar7].field42_0x58 = 0;
        DAT_UnitsState.units[uVar7].substate = 0;
        DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
        BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
        if (BVar6 == FALSE) {
          return;
        }
        DAT_TileMapState.DamageLayer[DAT_UnitsState.units[uVar7].destinationTilePosition] = 2;
        iVar10 = Map::Buildings::BuildingsState::isFarmTileReadyForWheatStageChange
                           (&DAT_BuildingsState,iVar11);
        uVar5 = DAT_BuildingsState.farmerDestinationTile;
        uVar7 = DAT_CurrentUnitSlotID;
        if ((iVar10 == 0) ||
           (*(short *)&DAT_BuildingsState.buildings[iVar11].wheatGrowStateRelated != 5)) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
          DAT_UnitsState.units[uVar7].destinationNeeded = 2;
          return;
        }
        sVar8 = DAT_ViewportRenderState.tileTranslationMatrix_YComponent
                [DAT_BuildingsState.farmerDestinationTile];
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationYPosition = sVar8;
        sVar8 = (short)uVar5 - (short)DAT_ViewportRenderState.translationMatrix[sVar8].addXgetTile;
        DAT_UnitsState.units[uVar7].destinationXPosition = sVar8;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar7,(int)sVar8,
                   (int)DAT_UnitsState.units[uVar7].destinationYPosition,0);
        uVar7 = DAT_CurrentUnitSlotID;
        goto LAB_00552672;
      }
      if (UVar4 == US_FIRE_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
        DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
        DAT_UnitsState.units[uVar7].field42_0x58 = 0;
        DAT_UnitsState.units[uVar7].animationSheetFrameOffset =
             ((DAT_UnitsState.units[uVar7].totalSizeOfPathPlan <=
              DAT_UnitsState.units[uVar7].currentIndexInPathPlan) - 1 & 0xffffff80) + 0x201;
        BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
        if (BVar6 == FALSE) {
          return;
        }
        DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar7].state.generic = US_LOOK_AROUNDUnk;
        iVar11 = DAT_UnitsState.units[uVar7].destinationTilePosition;
        DAT_UnitHasBecomeIdle = 0;
        Map::Navigation::DirectionAlgorithmState::calculateOrientation
                  (&DAT_DirectionAlgorithmState,(int)DAT_UnitsState.units[uVar7].x,
                   (int)DAT_UnitsState.units[uVar7].y,
                   iVar11 - DAT_ViewportRenderState.translationMatrix
                            [DAT_ViewportRenderState.tileTranslationMatrix_YComponent[iVar11]].
                            addXgetTile,
                   (int)DAT_ViewportRenderState.tileTranslationMatrix_YComponent[iVar11]);
        uVar7 = DAT_CurrentUnitSlotID;
        if (DAT_DirectionAlgorithmState.orientation == 0xf) {
          DAT_DirectionAlgorithmState.orientation = 4;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection =
             (short)DAT_DirectionAlgorithmState.orientation;
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar7].x,
                   (int)DAT_UnitsState.units[uVar7].y,FX_HARVEST);
        return;
      }
      if (UVar4 == US_LOOK_AROUNDUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
        DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
        DAT_UnitsState.units[uVar7].field42_0x58 = 0;
        DAT_UnitsState.units[uVar7].field234_0x37e = 0;
        iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field255_0x4d10[DAT_UnitsState.units[uVar7].animationCycleNumber];
        DAT_UnitsState.units[uVar7].animationFrame = iVar10;
        if (iVar10 < 1) {
          DAT_UnitsState.units[uVar7].gfxNumber =
               DAT_UnitsState.units[uVar7].facingDirectionMapOrientationCorrected + 0x201;
          DAT_UnitHasBecomeIdle = 1;
        }
        else {
          DAT_UnitsState.units[uVar7].gfxNumber =
               DAT_UnitsState.units[uVar7].facingDirectionMapOrientationCorrected + 0x201 +
               iVar10 * 8;
        }
        if ((DAT_UnitsState.units[uVar7].animationCycleNumber == 1) &&
           ((char)DAT_TileMapState.DamageLayer[DAT_UnitsState.units[uVar7].destinationTilePosition]
            < 'x')) {
          psVar2 = &DAT_UnitsState.units[uVar7].resourcesGatheredCount;
          *psVar2 = *psVar2 + 1;
          if (DAT_UnitsState.units[uVar7].resourcesGatheredCount < 3) {
            DAT_TileMapState.DamageLayer[DAT_UnitsState.units[uVar7].destinationTilePosition] = 0x78
            ;
          }
          else {
            DAT_UnitsState.units[uVar7].resourcesGatheredCount = 0;
            DAT_TileMapState.DamageLayer[DAT_UnitsState.units[uVar7].destinationTilePosition] = 0x79
            ;
          }
        }
        if (DAT_UnitHasBecomeIdle == 0) {
          return;
        }
        iVar10 = Map::Buildings::BuildingsState::isFarmTileReadyForWheatStageChange
                           (&DAT_BuildingsState,iVar11);
        uVar7 = DAT_CurrentUnitSlotID;
        if ((iVar10 == 0) ||
           ((UVar4 = *(UnitStateShort *)&DAT_BuildingsState.buildings[iVar11].wheatGrowStateRelated,
            UVar4 != US_FIRE_WEAPONUnk && (UVar4 != US_STAND_UPUnk)))) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
          DAT_UnitsState.units[uVar7].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = UVar4;
        uVar5 = DAT_BuildingsState.farmerDestinationTile;
        sVar8 = DAT_ViewportRenderState.tileTranslationMatrix_YComponent
                [DAT_BuildingsState.farmerDestinationTile];
        DAT_UnitsState.units[uVar7].destinationYPosition = sVar8;
        sVar8 = (short)uVar5 - (short)DAT_ViewportRenderState.translationMatrix[sVar8].addXgetTile;
        DAT_UnitsState.units[uVar7].destinationXPosition = sVar8;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar7,(int)sVar8,
                   (int)DAT_UnitsState.units[uVar7].destinationYPosition,0);
      }
      else {
        if (UVar4 == US_STAND_UPUnk) {
          IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
          DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 1;
          DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
          BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
          if (BVar6 == FALSE) {
            return;
          }
          iVar11 = DAT_UnitsState.units[uVar7].destinationTilePosition;
          DAT_UnitsState.units[uVar7].state.generic = US_STAND_UPUnk|US_IDLEUnk;
          DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
          DAT_TileMapState.DamageLayer[iVar11] = 0x78;
          return;
        }
        if (UVar4 == (US_STAND_UPUnk|US_IDLEUnk)) {
          DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 0x281;
          DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
          DAT_UnitsState.units[uVar7].field134_0x2ac = 1;
          psVar2 = &DAT_UnitsState.units[uVar7].updateTickTracker;
          *psVar2 = *psVar2 + 1;
          if (DAT_UnitsState.units[uVar7].updateTickTracker < 0xb) {
            return;
          }
          DAT_UnitsState.units[uVar7].updateTickTracker = 0;
          iVar11 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                             (&DAT_BuildingsState,RT_WHEAT,1,(int)DAT_UnitsState.units[uVar7].owner)
          ;
          if ((iVar11 == 0) &&
             (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
              DAT_GameSynchronyState.currentPlayerSlotID)) {
            PlayStockpileIsFullWarning();
          }
          iVar10 = Map::Buildings::BuildingsState::buildingIsAccessible
                             (&DAT_BuildingsState,iVar11,1);
          if (iVar10 == 0) {
            return;
          }
          BVar6 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                             (int)DAT_BuildingsState.buildings[iVar11].buildingEntryX,
                             (int)DAT_BuildingsState.buildings[iVar11].buildingEntryY,0);
          uVar7 = DAT_CurrentUnitSlotID;
          if (BVar6 == FALSE) {
            return;
          }
          iVar10 = DAT_BuildingsState.buildings[iVar11].uid;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar11;
          DAT_UnitsState.units[uVar7].targetUID = iVar10;
          DAT_UnitsState.units[uVar7].state.generic = 10;
          iVar11 = ComputeGoodsProduced(uVar7,2,FALSE);
          DAT_UnitsState.units[uVar7].resourceToDeposit = (short)iVar11;
          return;
        }
        if (UVar4 != 10) {
          if (UVar4 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
            DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 1;
            DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
            SetRestingForUnit(uVar7);
            return;
          }
          if (UVar4 == 0x6c) {
            DAT_UnitsState.units[uVar7].stateBasedSpeed = 0;
            DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
            DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 1;
            return;
          }
          if (UVar4 == US_DEATH_01) {
            DAT_UnitsState.units[uVar7].facingDirection = 0;
            DAT_UnitsState.units[uVar7].animationSpeed = 2;
            DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
            iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                                ANIM_Worker_Shared1
                                [DAT_UnitsState.units[uVar7].animationCycleNumber];
            DAT_UnitsState.units[uVar7].animationFrame = iVar11;
            if (iVar11 < 1) {
              DAT_UnitsState.units[uVar7].gfxNumber = 0x5a0;
              DAT_UnitsState.units[uVar7].state.generic = US_DISAPPEAR;
              DAT_UnitHasBecomeIdle = 1;
              return;
            }
            iVar11 = iVar11 + 0x588;
          }
          else {
            uVar13 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar7);
            if ((int)uVar13 == 0) {
              if ((short)((uint6)uVar13 >> 0x20) != 0x6e) {
                DAT_UnitsState.units[uVar7].state.generic = US_IDLEUnk;
                Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar7);
                return;
              }
              pbVar1 = &DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown;
              *pbVar1 = *pbVar1 + 1;
              if (' ' < (char)DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown) {
                DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown = 0x20;
              }
              psVar2 = &DAT_UnitsState.units[uVar7].updateTickTracker;
              *psVar2 = *psVar2 + 1;
              if ((0x20 < DAT_UnitsState.units[uVar7].updateTickTracker) &&
                 (DAT_UnitsState.units[uVar7].logicalState = ULS_REMOVE,
                 DAT_UnitsState.units[uVar7].killedFlagUnk == 0)) {
                Game::GameStateStructures::setLastEncounteredTroopUnit
                          (&DAT_GameState,(int)DAT_UnitsState.units[uVar7].owner,uVar7);
                uVar7 = DAT_CurrentUnitSlotID;
              }
              DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar7].workplaceBuildingID_1].
              idleTimerUnk = 4000;
              return;
            }
            DAT_UnitsState.units[uVar7].facingDirection = 0;
            DAT_UnitsState.units[uVar7].animationSpeed = 2;
            DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
            iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                                ANIM_Worker_Shared1
                                [DAT_UnitsState.units[uVar7].animationCycleNumber];
            DAT_UnitsState.units[uVar7].animationFrame = iVar11;
            if (iVar11 < 1) {
              DAT_UnitsState.units[uVar7].gfxNumber = 0x588;
              DAT_UnitsState.units[uVar7].state.generic = US_DISAPPEAR;
              DAT_UnitHasBecomeIdle = 1;
              return;
            }
            iVar11 = iVar11 + 0x570;
          }
          bVar12 = DAT_UnitHasBecomeIdle == 0;
          DAT_UnitsState.units[uVar7].gfxNumber = iVar11;
          if (bVar12) {
            return;
          }
          DAT_UnitsState.units[uVar7].state.generic = US_DISAPPEAR;
          return;
        }
        IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
        DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 0x281;
        DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
        psVar2 = &DAT_UnitsState.units[uVar7].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if (DAT_UnitsState.units[uVar7].updateTickTracker < 5) {
          return;
        }
        BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
        if (BVar6 == FALSE) {
          return;
        }
        DAT_UnitsState.units[uVar7].updateTickTracker = 0;
        iVar11 = Map::Buildings::BuildingsState::canBuildingStoreTheAmount
                           (&DAT_BuildingsState,
                            (int)DAT_UnitsState.units[uVar7].targetID_OR_targetBuildingID,RT_WHEAT,
                            0x20);
        if (iVar11 == 0) {
          iVar11 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                             (&DAT_BuildingsState,RT_WHEAT,1,
                              (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
          iVar10 = Map::Buildings::BuildingsState::buildingIsAccessible
                             (&DAT_BuildingsState,iVar11,1);
          uVar7 = DAT_CurrentUnitSlotID;
          if (iVar10 == 0) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
          }
          else {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar11
            ;
            DAT_UnitsState.units[uVar7].targetUID = DAT_BuildingsState.buildings[iVar11].uid;
            BVar6 = Map::Units::UnitsState::setDestinationForUnit
                              (&DAT_UnitsState,uVar7,
                               (int)DAT_BuildingsState.buildings[iVar11].buildingEntryX,
                               (int)DAT_BuildingsState.buildings[iVar11].buildingEntryY,0);
            if (BVar6 == FALSE) {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
            }
          }
        }
        else {
          Map::Buildings::BuildingsState::addResourceToStockpile
                    (&DAT_BuildingsState,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                     DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_WHEAT,1,0x20,1);
          uVar7 = DAT_CurrentUnitSlotID;
          psVar2 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit;
          *psVar2 = *psVar2 + -1;
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)DAT_UnitsState.units[uVar7].x,
                     (int)DAT_UnitsState.units[uVar7].y,FX_STOCK_WHEAT);
        }
        if (0 < DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit) {
          return;
        }
        iVar10 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
        iVar11 = Map::Buildings::BuildingsState::isFarmTileReadyForWheatStageChange
                           (&DAT_BuildingsState,iVar10);
        uVar7 = DAT_CurrentUnitSlotID;
        if ((iVar11 == 0) ||
           ((UVar4 = *(UnitStateShort *)&DAT_BuildingsState.buildings[iVar10].wheatGrowStateRelated,
            UVar4 != US_FIRE_WEAPONUnk && (UVar4 != US_STAND_UPUnk)))) {
LAB_00552d9d:
          uVar7 = DAT_CurrentUnitSlotID;
          IncrementAndOptionalUpdateAVValueRelated(DAT_CurrentUnitSlotID,TRUE);
          DAT_UnitsState.units[uVar7].state.generic = 2;
          DAT_UnitsState.units[uVar7].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = UVar4;
        uVar5 = DAT_BuildingsState.farmerDestinationTile;
        sVar8 = DAT_ViewportRenderState.tileTranslationMatrix_YComponent
                [DAT_BuildingsState.farmerDestinationTile];
        DAT_UnitsState.units[uVar7].destinationYPosition = sVar8;
        sVar8 = (short)uVar5 - (short)DAT_ViewportRenderState.translationMatrix[sVar8].addXgetTile;
        DAT_UnitsState.units[uVar7].destinationXPosition = sVar8;
        BVar6 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,uVar7,(int)sVar8,
                           (int)DAT_UnitsState.units[uVar7].destinationYPosition,0);
        if (BVar6 == FALSE) goto LAB_00552d9d;
      }
    }
  }
  uVar7 = DAT_CurrentUnitSlotID;
  Map::Units::UnitsState::changeDestinationByAmount(&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
LAB_00552672:
  uVar5 = DAT_BuildingsState.farmerDestinationTile;
  DAT_UnitsState.units[uVar7].destinationTilePosition = DAT_BuildingsState.farmerDestinationTile;
  DAT_UnitsState.units[uVar7].targetedBuildingTile = uVar5;
  return;
}


// ================= _HoldStrong::Global::UpdateHopsFarmer @ 00552f80 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateHopsFarmer(void)

{
  byte *pbVar1;
  short *psVar2;
  byte bVar3;
  UnitStateShort UVar4;
  uint uVar5;
  BOOLEnum BVar6;
  short sVar7;
  int iVar8;
  int iVar9;
  int iVar10;
  uint uVar11;
  bool bVar12;
  undefined6 uVar13;
  
  uVar11 = DAT_CurrentUnitSlotID;
  iVar10 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].field171_0x300 = 1;
  UVar4 = DAT_UnitsState.units[uVar11].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar11].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar11].goToRallyPoint != 0) {
        DAT_UnitsState.units[uVar11].goToRallyPoint = 0;
        DAT_UnitsState.units[uVar11].state.generic = 2;
        DAT_UnitsState.units[uVar11].destinationNeeded = 2;
        return;
      }
    }
    else {
      pbVar1 = &DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar11].isDisappearingUnk = 0;
        return;
      }
    }
  }
  else if (UVar4 == US_IDLEUnk) {
    DAT_UnitsState.units[uVar11].animationSpeed = 2;
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar11].field42_0x58 = 1;
    DAT_UnitsState.units[uVar11].field134_0x2ac = 1;
    iVar9 = DAT_UnitsState.units[uVar11].animationCycleNumber;
    if (DAT_UnitsState.units[uVar11].substate == 0) {
      bVar3 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field256_0x4d3c[iVar9]
      ;
    }
    else {
      bVar3 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field257_0x4de4[iVar9]
      ;
    }
    iVar9 = (int)(char)bVar3;
    DAT_UnitsState.units[uVar11].animationFrame = iVar9;
    if (iVar9 < 1) {
      DAT_UnitsState.units[uVar11].gfxNumber = 0x301;
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      DAT_UnitsState.units[uVar11].gfxNumber = iVar9 + 0x300;
    }
    iVar9 = SetStateToFreetimeWalking(uVar11,DAT_UnitHasBecomeIdle,0);
    if ((iVar9 == 0) && (DAT_UnitHasBecomeIdle != 0)) {
      DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
      iVar9 = Map::Buildings::BuildingsState::setNewOnFarmDestination(&DAT_BuildingsState,iVar10);
      uVar11 = DAT_CurrentUnitSlotID;
      if (iVar9 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state =
             *(UnitStateUnion *)&DAT_BuildingsState.buildings[iVar10].wheatGrowStateRelated;
        uVar5 = DAT_BuildingsState.farmerDestinationTile;
        sVar7 = DAT_ViewportRenderState.tileTranslationMatrix_YComponent
                [DAT_BuildingsState.farmerDestinationTile];
        DAT_UnitsState.units[uVar11].destinationYPosition = sVar7;
        sVar7 = (short)uVar5 - (short)DAT_ViewportRenderState.translationMatrix[sVar7].addXgetTile;
        DAT_UnitsState.units[uVar11].destinationXPosition = sVar7;
        BVar6 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,uVar11,
                           sVar7 + DAT_BuildingsState.hopFarmerDestinationOffsetX,
                           DAT_UnitsState.units[uVar11].destinationYPosition +
                           DAT_BuildingsState.hopFarmerDestinationOffsetY,0);
        if (BVar6 == FALSE) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
          return;
        }
LAB_00553594:
        uVar5 = DAT_BuildingsState.farmerDestinationTile;
        uVar11 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationTilePosition =
             DAT_BuildingsState.farmerDestinationTile;
        DAT_UnitsState.units[uVar11].targetedBuildingTile = uVar5;
        return;
      }
    }
  }
  else if (UVar4 == 2) {
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    if (DAT_UnitsState.units[uVar11].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      BVar6 = ConsiderTakingABreakUnk(uVar11);
      if (BVar6 != FALSE) {
        return;
      }
      BVar6 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar11,(int)DAT_UnitsState.units[uVar11].targetX_2,
                         (int)DAT_UnitsState.units[uVar11].targetY_2,0);
      uVar11 = DAT_CurrentUnitSlotID;
      if (BVar6 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[uVar11].updateTickTracker = 0;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    }
    DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
    BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11);
    if (BVar6 != FALSE) {
      DAT_UnitsState.units[uVar11].state.generic = US_IDLEUnk;
      return;
    }
  }
  else if (UVar4 == 3) {
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar11].field42_0x58 = 0;
    DAT_UnitsState.units[uVar11].substate = 0;
    DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
    BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11);
    if (BVar6 != FALSE) {
      DAT_UnitsState.units[uVar11].state.generic = US_RELOAD_WEAPONUnk;
LAB_00553414:
      Map::Navigation::DirectionAlgorithmState::calculateOrientationFromTiles
                (&DAT_DirectionAlgorithmState,DAT_UnitsState.units[uVar11].tile,
                 DAT_UnitsState.units[uVar11].destinationTilePosition);
      if (DAT_DirectionAlgorithmState.orientation == 0xf) {
        DAT_DirectionAlgorithmState.orientation = 4;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection =
           (short)DAT_DirectionAlgorithmState.orientation;
      return;
    }
  }
  else {
    if (UVar4 == US_RELOAD_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar11].field42_0x58 = 0;
      DAT_UnitsState.units[uVar11].field234_0x37e = 0;
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field258_0x4e30[DAT_UnitsState.units[uVar11].animationCycleNumber];
      DAT_UnitsState.units[uVar11].animationFrame = iVar8;
      iVar9 = (int)DAT_UnitsState.units[uVar11].facingDirectionMapOrientationCorrected / 2;
      if (iVar8 < 1) {
        DAT_UnitsState.units[uVar11].gfxNumber = iVar9 + 0x350;
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        bVar12 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar11].gfxNumber = iVar9 + 0x34d + iVar8 * 4;
        if (bVar12) {
          return;
        }
      }
      DAT_TileMapState.DamageLayer[DAT_UnitsState.units[uVar11].targetedBuildingTile] = 2;
      iVar9 = Map::Buildings::BuildingsState::setNewOnFarmDestination(&DAT_BuildingsState,iVar10);
      uVar5 = DAT_BuildingsState.farmerDestinationTile;
      uVar11 = DAT_CurrentUnitSlotID;
      if ((iVar9 != 0) &&
         (*(short *)&DAT_BuildingsState.buildings[iVar10].wheatGrowStateRelated == 3)) {
        sVar7 = DAT_ViewportRenderState.tileTranslationMatrix_YComponent
                [DAT_BuildingsState.farmerDestinationTile];
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationYPosition = sVar7;
        sVar7 = (short)uVar5 - (short)DAT_ViewportRenderState.translationMatrix[sVar7].addXgetTile;
        DAT_UnitsState.units[uVar11].destinationXPosition = sVar7;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar11,sVar7 + DAT_BuildingsState.hopFarmerDestinationOffsetX,
                   DAT_UnitsState.units[uVar11].destinationYPosition +
                   DAT_BuildingsState.hopFarmerDestinationOffsetY,0);
        uVar5 = DAT_BuildingsState.farmerDestinationTile;
        uVar11 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationTilePosition =
             DAT_BuildingsState.farmerDestinationTile;
        DAT_UnitsState.units[uVar11].targetedBuildingTile = uVar5;
        DAT_UnitsState.units[uVar11].state.generic = 3;
        DAT_UnitsState.units[uVar11].resourceToDeposit = 0;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
      DAT_UnitsState.units[uVar11].destinationNeeded = 2;
      return;
    }
    if (UVar4 == US_AIM_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
      DAT_UnitsState.units[uVar11].field42_0x58 = 0;
      DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
      BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11);
      if (BVar6 != FALSE) {
        DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
        DAT_UnitHasBecomeIdle = 0;
        DAT_UnitsState.units[uVar11].state.generic = US_FIRE_WEAPONUnk;
        goto LAB_00553414;
      }
    }
    else {
      if (UVar4 == US_FIRE_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
        DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
        DAT_UnitsState.units[uVar11].field42_0x58 = 0;
        DAT_UnitsState.units[uVar11].field234_0x37e = 0;
        iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field259_0x4e68[DAT_UnitsState.units[uVar11].animationCycleNumber];
        DAT_UnitsState.units[uVar11].animationFrame = iVar8;
        iVar9 = (int)DAT_UnitsState.units[uVar11].facingDirectionMapOrientationCorrected / 2;
        if (iVar8 < 1) {
          DAT_UnitsState.units[uVar11].gfxNumber = iVar9 + 0x310;
          DAT_UnitHasBecomeIdle = 1;
        }
        else {
          bVar12 = DAT_UnitHasBecomeIdle == 0;
          DAT_UnitsState.units[uVar11].gfxNumber = iVar9 + 0x30c + iVar8 * 4;
          if (bVar12) {
            return;
          }
        }
        DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
        psVar2 = &DAT_UnitsState.units[uVar11].resourceToDeposit;
        *psVar2 = *psVar2 + 1;
        DAT_TileMapState.DamageLayer[DAT_UnitsState.units[uVar11].targetedBuildingTile] = 0x50;
        iVar9 = Map::Buildings::BuildingsState::setNewOnFarmDestination(&DAT_BuildingsState,iVar10);
        uVar11 = DAT_CurrentUnitSlotID;
        if (5 < DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_LOOK_AROUNDUnk;
          return;
        }
        if ((iVar9 == 0) ||
           (*(short *)&DAT_BuildingsState.buildings[iVar10].wheatGrowStateRelated != 5)) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
          DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_AIM_WEAPONUnk;
        uVar5 = DAT_BuildingsState.farmerDestinationTile;
        sVar7 = DAT_ViewportRenderState.tileTranslationMatrix_YComponent
                [DAT_BuildingsState.farmerDestinationTile];
        DAT_UnitsState.units[uVar11].destinationYPosition = sVar7;
        sVar7 = (short)uVar5 - (short)DAT_ViewportRenderState.translationMatrix[sVar7].addXgetTile;
        DAT_UnitsState.units[uVar11].destinationXPosition = sVar7;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar11,sVar7 + DAT_BuildingsState.hopFarmerDestinationOffsetX,
                   DAT_UnitsState.units[uVar11].destinationYPosition +
                   DAT_BuildingsState.hopFarmerDestinationOffsetY,0);
        goto LAB_00553594;
      }
      if (UVar4 == US_LOOK_AROUNDUnk) {
        DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 0x391;
        DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
        DAT_UnitsState.units[uVar11].field134_0x2ac = 1;
        psVar2 = &DAT_UnitsState.units[uVar11].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if (10 < DAT_UnitsState.units[uVar11].updateTickTracker) {
          DAT_UnitsState.units[uVar11].updateTickTracker = 0;
          iVar10 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                             (&DAT_BuildingsState,RT_HOPS,1,(int)DAT_UnitsState.units[uVar11].owner)
          ;
          if ((iVar10 == 0) &&
             (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
              DAT_GameSynchronyState.currentPlayerSlotID)) {
            PlayStockpileIsFullWarning();
          }
          iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar10,1)
          ;
          if ((iVar9 != 0) &&
             (BVar6 = Map::Units::UnitsState::setDestinationForUnit
                                (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                                 (int)DAT_BuildingsState.buildings[iVar10].buildingEntryX,
                                 (int)DAT_BuildingsState.buildings[iVar10].buildingEntryY,0),
             uVar11 = DAT_CurrentUnitSlotID, BVar6 != FALSE)) {
            iVar9 = DAT_BuildingsState.buildings[iVar10].uid;
            bVar12 = DAT_GameSynchronyState.currentGameMode == GM_SOLITARY;
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar10
            ;
            DAT_UnitsState.units[uVar11].targetUID = iVar9;
            DAT_UnitsState.units[uVar11].state.generic = US_STAND_UPUnk;
            if (bVar12) {
              iVar10 = 1;
            }
            else {
              iVar10 = 2;
            }
            iVar10 = ComputeGoodsProduced(uVar11,iVar10,TRUE);
            DAT_UnitsState.units[uVar11].resourceToDeposit = (short)iVar10;
            return;
          }
        }
      }
      else if (UVar4 == US_STAND_UPUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
        DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 0x391;
        DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
        psVar2 = &DAT_UnitsState.units[uVar11].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if ((4 < DAT_UnitsState.units[uVar11].updateTickTracker) &&
           (BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11),
           BVar6 != FALSE)) {
          DAT_UnitsState.units[uVar11].updateTickTracker = 0;
          iVar10 = Map::Buildings::BuildingsState::canBuildingStoreTheAmount
                             (&DAT_BuildingsState,
                              (int)DAT_UnitsState.units[uVar11].targetID_OR_targetBuildingID,RT_HOPS
                              ,0x10);
          if (iVar10 == 0) {
            iVar10 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                               (&DAT_BuildingsState,RT_HOPS,1,
                                (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
            iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible
                              (&DAT_BuildingsState,iVar10,1);
            uVar11 = DAT_CurrentUnitSlotID;
            if (iVar9 == 0) {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
            }
            else {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID =
                   (short)iVar10;
              DAT_UnitsState.units[uVar11].targetUID = DAT_BuildingsState.buildings[iVar10].uid;
              BVar6 = Map::Units::UnitsState::setDestinationForUnit
                                (&DAT_UnitsState,uVar11,
                                 (int)DAT_BuildingsState.buildings[iVar10].buildingEntryX,
                                 (int)DAT_BuildingsState.buildings[iVar10].buildingEntryY,0);
              if (BVar6 == FALSE) {
                DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
              }
            }
          }
          else {
            Map::Buildings::BuildingsState::addResourceToStockpile
                      (&DAT_BuildingsState,
                       (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID
                       ,DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_HOPS,1,0x10,1);
            uVar11 = DAT_CurrentUnitSlotID;
            psVar2 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit;
            *psVar2 = *psVar2 + -1;
            Audio::SFX::SFXState::playSFXAtLocation
                      (&DAT_SFXState,(int)DAT_UnitsState.units[uVar11].x,
                       (int)DAT_UnitsState.units[uVar11].y,FX_STOCK_HOPS);
          }
          if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit < 1) {
            iVar9 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
            iVar10 = Map::Buildings::BuildingsState::setNewOnFarmDestination
                               (&DAT_BuildingsState,iVar9);
            uVar11 = DAT_CurrentUnitSlotID;
            if ((iVar10 != 0) &&
               (*(short *)&DAT_BuildingsState.buildings[iVar9].wheatGrowStateRelated == 5)) {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_AIM_WEAPONUnk;
              uVar5 = DAT_BuildingsState.farmerDestinationTile;
              sVar7 = DAT_ViewportRenderState.tileTranslationMatrix_YComponent
                      [DAT_BuildingsState.farmerDestinationTile];
              DAT_UnitsState.units[uVar11].destinationYPosition = sVar7;
              sVar7 = (short)uVar5 -
                      (short)DAT_ViewportRenderState.translationMatrix[sVar7].addXgetTile;
              DAT_UnitsState.units[uVar11].destinationXPosition = sVar7;
              BVar6 = Map::Units::UnitsState::setDestinationForUnit
                                (&DAT_UnitsState,uVar11,
                                 sVar7 + DAT_BuildingsState.hopFarmerDestinationOffsetX,
                                 DAT_UnitsState.units[uVar11].destinationYPosition +
                                 DAT_BuildingsState.hopFarmerDestinationOffsetY,0);
              if (BVar6 != FALSE) goto LAB_00553594;
            }
            uVar11 = DAT_CurrentUnitSlotID;
            IncrementAndOptionalUpdateAVValueRelated(DAT_CurrentUnitSlotID,TRUE);
            DAT_UnitsState.units[uVar11].state.generic = 2;
            DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
            return;
          }
        }
      }
      else {
        if (UVar4 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
          DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
          DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
          SetRestingForUnit(uVar11);
          return;
        }
        if (UVar4 == 0x6c) {
          DAT_UnitsState.units[uVar11].stateBasedSpeed = 0;
          DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
          DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
          return;
        }
        if (UVar4 == US_DEATH_01) {
          DAT_UnitsState.units[uVar11].facingDirection = 0;
          DAT_UnitsState.units[uVar11].animationSpeed = 2;
          DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
          iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                              ANIM_Worker_Shared1[DAT_UnitsState.units[uVar11].animationCycleNumber]
          ;
          DAT_UnitsState.units[uVar11].animationFrame = iVar10;
          if (iVar10 < 1) {
            DAT_UnitsState.units[uVar11].gfxNumber = 0x5a0;
            DAT_UnitsState.units[uVar11].state.generic = US_DISAPPEAR;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar10 = iVar10 + 0x588;
        }
        else {
          uVar13 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar11);
          if ((int)uVar13 == 0) {
            if ((short)((uint6)uVar13 >> 0x20) != 0x6e) {
              DAT_UnitsState.units[uVar11].state.generic = US_IDLEUnk;
              Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar11);
              return;
            }
            pbVar1 = &DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown;
            *pbVar1 = *pbVar1 + 1;
            if (' ' < (char)DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown) {
              DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0x20;
            }
            psVar2 = &DAT_UnitsState.units[uVar11].updateTickTracker;
            *psVar2 = *psVar2 + 1;
            if ((0x20 < DAT_UnitsState.units[uVar11].updateTickTracker) &&
               (DAT_UnitsState.units[uVar11].logicalState = ULS_REMOVE,
               DAT_UnitsState.units[uVar11].killedFlagUnk == 0)) {
              Game::GameStateStructures::setLastEncounteredTroopUnit
                        (&DAT_GameState,(int)DAT_UnitsState.units[uVar11].owner,uVar11);
              uVar11 = DAT_CurrentUnitSlotID;
            }
            DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar11].workplaceBuildingID_1].
            idleTimerUnk = 4000;
            return;
          }
          DAT_UnitsState.units[uVar11].facingDirection = 0;
          DAT_UnitsState.units[uVar11].animationSpeed = 2;
          DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
          iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                              ANIM_Worker_Shared1[DAT_UnitsState.units[uVar11].animationCycleNumber]
          ;
          DAT_UnitsState.units[uVar11].animationFrame = iVar10;
          if (iVar10 < 1) {
            DAT_UnitsState.units[uVar11].gfxNumber = 0x588;
            DAT_UnitsState.units[uVar11].state.generic = US_DISAPPEAR;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar10 = iVar10 + 0x570;
        }
        bVar12 = DAT_UnitHasBecomeIdle != 0;
        DAT_UnitsState.units[uVar11].gfxNumber = iVar10;
        if (bVar12) {
          DAT_UnitsState.units[uVar11].state.generic = US_DISAPPEAR;
          return;
        }
      }
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateAppleFarmer @ 00553ae0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateAppleFarmer(void)

{
  byte *pbVar1;
  short *psVar2;
  int *piVar3;
  short sVar4;
  UnitStateShort UVar5;
  short sVar6;
  BOOLEnum BVar7;
  int iVar8;
  uint uVar9;
  int iVar10;
  bool bVar11;
  undefined6 uVar12;
  
  uVar9 = DAT_CurrentUnitSlotID;
  iVar10 = DAT_CurrentUnitSlotID * 0x490;
  sVar4 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].field171_0x300 = 1;
  UVar5 = DAT_UnitsState.units[uVar9].state.generic;
  if (UVar5 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar9].isDisappearingUnk != 0) {
      DAT_UnitsState.units[uVar9].gfxNumber = 1;
    }
    DAT_UnitsState.units[uVar9].resourcesGatheredCount = 0;
    sVar6 = DAT_UnitsState.units[uVar9].isDisappearingUnk;
    DAT_BuildingsState.buildings[sVar4].workers[DAT_UnitsState.units[uVar9].workerIndex] =
         (short)uVar9;
    if (sVar6 == 0) {
      if (DAT_UnitsState.units[uVar9].goToRallyPoint != 0) {
        DAT_UnitsState.units[uVar9].goToRallyPoint = 0;
LAB_00553b7c:
        DAT_UnitsState.units[uVar9].state.generic = US_AIM_WEAPONUnk;
        DAT_UnitsState.units[uVar9].destinationNeeded = 2;
        return;
      }
      iVar10 = Map::LandscapeState::selectClosestTree
                         (&DAT_LandscapeState,(int)DAT_UnitsState.units[uVar9].x,
                          (int)DAT_UnitsState.units[uVar9].y,0);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar10 == 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
      DAT_UnitsState.units[uVar9].workplaceBuildingTilePosition = (short)iVar10;
      BVar7 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar9,DAT_LandscapeState.x,DAT_LandscapeState.y,0);
      if (BVar7 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
        return;
      }
    }
    else {
      pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar9].isDisappearingUnk = 0;
        return;
      }
    }
  }
  else if (UVar5 == US_IDLEUnk) {
    DAT_UnitsState.units[uVar9].animationSpeed = 2;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar9].field42_0x58 = 1;
    DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
    iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       DAT_AnimationAppleFarm[DAT_UnitsState.units[uVar9].animationCycleNumber];
    DAT_BuildingsState.buildings[sVar4].workers[DAT_UnitsState.units[uVar9].workerIndex] =
         (short)uVar9;
    DAT_UnitsState.units[uVar9].animationFrame = iVar8;
    iVar10 = DAT_UnitHasBecomeIdle;
    if (iVar8 < 1) {
      DAT_UnitsState.units[uVar9].gfxNumber = 0x301;
      DAT_UnitHasBecomeIdle = 1;
      iVar10 = 1;
    }
    else {
      DAT_UnitsState.units[uVar9].gfxNumber = iVar8 + 0x300;
    }
    iVar8 = SetStateToFreetimeWalking(uVar9,iVar10,0);
    if ((iVar8 == 0) && (iVar10 != 0)) {
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
      return;
    }
  }
  else if (UVar5 == 2) {
    IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
    if (BVar7 != FALSE) {
      if (DAT_LandscapeState.trees[DAT_UnitsState.units[uVar9].workplaceBuildingTilePosition].stage
          != 3) goto LAB_00553b7c;
LAB_00553d17:
      DAT_UnitsState.units[uVar9].state.generic = 3;
      return;
    }
  }
  else if (UVar5 == US_STAND_UPUnk) {
                    /* Gathering apples */
    IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x411;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
    if (BVar7 != FALSE) {
                    /* Do not gather fruits if the apple farm's season state is not 3 */
      if (DAT_LandscapeState.trees[DAT_UnitsState.units[uVar9].workplaceBuildingTilePosition].stage
          != 3) {
        DAT_UnitsState.units[uVar9].state.generic = US_RELOAD_WEAPONUnk;
        DAT_UnitsState.units[uVar9].destinationNeeded = 2;
        return;
      }
      goto LAB_00553d17;
    }
  }
  else {
    if (UVar5 == 3) {
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field261_0x4f40[DAT_UnitsState.units[uVar9].animationCycleNumber];
      DAT_UnitsState.units[uVar9].animationFrame = iVar10;
      if (iVar10 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber =
             DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0x491;
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        bVar11 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar9].gfxNumber =
             DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0x489 + iVar10 * 8
        ;
        if (bVar11) {
          return;
        }
      }
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      psVar2 = &DAT_UnitsState.units[uVar9].resourcesGatheredCount;
      *psVar2 = *psVar2 + 1;
      sVar4 = DAT_UnitsState.units[uVar9].resourcesGatheredCount;
      if (sVar4 < 4) {
        iVar10 = Map::LandscapeState::selectClosestTree
                           (&DAT_LandscapeState,(int)DAT_UnitsState.units[uVar9].x,
                            (int)DAT_UnitsState.units[uVar9].y,(int)sVar4);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar10 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk;
          DAT_UnitsState.units[uVar9].workplaceBuildingTilePosition = (short)iVar10;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar9,DAT_LandscapeState.x,DAT_LandscapeState.y,0);
          return;
        }
      }
      else {
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        iVar10 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                           (&DAT_BuildingsState,RT_APPLE,1,(int)DAT_UnitsState.units[uVar9].owner);
        if ((iVar10 == 0) &&
           (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
            DAT_GameSynchronyState.currentPlayerSlotID)) {
          WarnIfPlayersGranaryIsFull();
        }
        iVar8 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar10,1);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar8 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar10;
          DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar10].uid;
          BVar7 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar9,
                             (int)DAT_BuildingsState.buildings[iVar10].buildingEntryX,
                             (int)DAT_BuildingsState.buildings[iVar10].buildingEntryY,0);
          uVar9 = DAT_CurrentUnitSlotID;
          if (BVar7 != FALSE) {
LAB_00554170:
                    /* DAT_UnitsState.SEC_Units[0].state */
            DAT_UnitsState.units[uVar9].state.generic = US_LOOK_AROUNDUnk;
            iVar10 = ComputeGoodsProduced(uVar9,3,TRUE);
                    /* DAT_UnitsState.SEC_Units[0].resourceToDeposit */
            DAT_UnitsState.units[uVar9].resourceToDeposit = (short)iVar10;
            return;
          }
        }
      }
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    if (UVar5 == US_RELOAD_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                   (int)DAT_UnitsState.units[uVar9].targetY_2,0);
        uVar9 = DAT_CurrentUnitSlotID;
        iVar10 = DAT_CurrentUnitSlotID * 0x490;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
      *(undefined4 *)((int)&DAT_UnitsState.units[0].animationSheetFrameOffset + iVar10) = 0x411;
      *(undefined4 *)((int)&DAT_UnitsState.units[0].field_0x30_animRelated + iVar10) = 0x10;
      *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar10 + -100) = 0;
      BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar7 != FALSE) {
        *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar10 + -0x54) = 6;
        return;
      }
    }
    else if (UVar5 == US_AIM_WEAPONUnk) {
                    /* Going to workplace */
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        BVar7 = ConsiderTakingABreakUnk(uVar9);
        if (BVar7 != FALSE) {
          return;
        }
        BVar7 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                           (int)DAT_UnitsState.units[uVar9].targetY_2,0);
        uVar9 = DAT_CurrentUnitSlotID;
        if (BVar7 == FALSE) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
          DAT_UnitsState.units[uVar9].updateTickTracker = 0;
          return;
        }
        iVar10 = DAT_CurrentUnitSlotID * 0x490;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
      *(undefined4 *)((int)&DAT_UnitsState.units[0].animationSheetFrameOffset + iVar10) = 1;
      *(undefined4 *)((int)&DAT_UnitsState.units[0].field_0x30_animRelated + iVar10) = 0x10;
      *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar10 + -100) = 0;
      BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar7 != FALSE) {
        *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar10 + -0x54) = 0;
        return;
      }
    }
    else if (UVar5 == US_FIRE_WEAPONUnk) {
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x411;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (10 < DAT_UnitsState.units[uVar9].updateTickTracker) {
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        iVar10 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                           (&DAT_BuildingsState,RT_APPLE,1,(int)DAT_UnitsState.units[uVar9].owner);
        if ((iVar10 == 0) &&
           (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
            DAT_GameSynchronyState.currentPlayerSlotID)) {
          WarnIfPlayersGranaryIsFull();
        }
        iVar8 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar10,1);
        if ((iVar8 != 0) &&
           (BVar7 = Map::Units::UnitsState::setDestinationForUnit
                              (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                               (int)DAT_BuildingsState.buildings[iVar10].buildingEntryX,
                               (int)DAT_BuildingsState.buildings[iVar10].buildingEntryY,0),
           uVar9 = DAT_CurrentUnitSlotID, BVar7 != FALSE)) {
          iVar8 = DAT_BuildingsState.buildings[iVar10].uid;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar10;
          DAT_UnitsState.units[uVar9].targetUID = iVar8;
          goto LAB_00554170;
        }
      }
    }
    else if (UVar5 == US_LOOK_AROUNDUnk) {
                    /* Taking resource to granary */
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x411;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if ((4 < DAT_UnitsState.units[uVar9].updateTickTracker) &&
         (BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9),
         BVar7 != FALSE)) {
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        iVar10 = Map::Buildings::BuildingsState::getResourceCountThatCanBeDeposited
                           ((int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID,0xd,0xfa);
        if (iVar10 == 0) {
                    /* building ID for storage building */
          iVar10 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                             (&DAT_BuildingsState,RT_APPLE,1,
                              (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
          iVar8 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar10,1)
          ;
          uVar9 = DAT_CurrentUnitSlotID;
          if (iVar8 == 0) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
          }
          else {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar10
            ;
            DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar10].uid;
            BVar7 = Map::Units::UnitsState::setDestinationForUnit
                              (&DAT_UnitsState,uVar9,
                               (int)DAT_BuildingsState.buildings[iVar10].buildingEntryX,
                               (int)DAT_BuildingsState.buildings[iVar10].buildingEntryY,0);
            if (BVar7 == FALSE) {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
            }
          }
        }
        else {
          Map::Buildings::BuildingsState::addResourceToStockpile
                    (&DAT_BuildingsState,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                     DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_APPLE,1,0xfa,1);
          uVar9 = DAT_CurrentUnitSlotID;
          piVar3 = DAT_GameSynchronyState.finalResults.finalFoodProduced +
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
          *piVar3 = *piVar3 + 1;
          psVar2 = &DAT_UnitsState.units[uVar9].resourceToDeposit;
          *psVar2 = *psVar2 + -1;
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                     (int)DAT_UnitsState.units[uVar9].y,FX_STOCK_FOOD);
        }
        uVar9 = DAT_CurrentUnitSlotID;
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit < 1) {
          IncrementAndOptionalUpdateAVValueRelated(DAT_CurrentUnitSlotID,TRUE);
          DAT_UnitsState.units[uVar9].state.generic = US_AIM_WEAPONUnk;
          DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
      }
    }
    else {
      if (UVar5 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        SetRestingForUnit(uVar9);
        return;
      }
      if (UVar5 == 0x6c) {
        DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
        return;
      }
      if (UVar5 == US_DEATH_01) {
        DAT_UnitsState.units[uVar9].facingDirection = 0;
        DAT_UnitsState.units[uVar9].animationSpeed = 2;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
        iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            ANIM_Worker_Shared1[DAT_UnitsState.units[uVar9].animationCycleNumber];
        DAT_UnitsState.units[uVar9].animationFrame = iVar10;
        if (iVar10 < 1) {
          DAT_UnitsState.units[uVar9].gfxNumber = 0x5a0;
          DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
          DAT_UnitHasBecomeIdle = 1;
          return;
        }
        iVar10 = iVar10 + 0x588;
      }
      else {
        uVar12 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar9);
        if ((int)uVar12 == 0) {
          if ((short)((uint6)uVar12 >> 0x20) != 0x6e) {
            DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
            Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar9);
            return;
          }
          pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
          *pbVar1 = *pbVar1 + 1;
          if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
            DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
          }
          psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
          *psVar2 = *psVar2 + 1;
          if ((0x20 < DAT_UnitsState.units[uVar9].updateTickTracker) &&
             (DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE,
             DAT_UnitsState.units[uVar9].killedFlagUnk == 0)) {
            Game::GameStateStructures::setLastEncounteredTroopUnit
                      (&DAT_GameState,(int)DAT_UnitsState.units[uVar9].owner,uVar9);
            uVar9 = DAT_CurrentUnitSlotID;
          }
          DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
          idleTimerUnk = 4000;
          return;
        }
        DAT_UnitsState.units[uVar9].facingDirection = 0;
        DAT_UnitsState.units[uVar9].animationSpeed = 2;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
        iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            ANIM_Worker_Shared1[DAT_UnitsState.units[uVar9].animationCycleNumber];
        DAT_UnitsState.units[uVar9].animationFrame = iVar10;
        if (iVar10 < 1) {
          DAT_UnitsState.units[uVar9].gfxNumber = 0x588;
          DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
          DAT_UnitHasBecomeIdle = 1;
          return;
        }
        iVar10 = iVar10 + 0x570;
      }
      bVar11 = DAT_UnitHasBecomeIdle != 0;
      DAT_UnitsState.units[uVar9].gfxNumber = iVar10;
      if (bVar11) {
        DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
        return;
      }
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateDairyFarmer @ 00554500 =================

/* WARNING: Inlined function: CheckUnitProductionPaused */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateDairyFarmer(void)

{
  byte *pbVar1;
  short *psVar2;
  int *piVar3;
  byte bVar4;
  short sVar5;
  UnitStateShort UVar6;
  short sVar7;
  int iVar8;
  BOOLEnum BVar9;
  int iVar10;
  short sVar11;
  uint uVar12;
  bool bVar13;
  undefined6 uVar14;
  
  uVar12 = DAT_CurrentUnitSlotID;
  sVar5 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].field171_0x300 = 1;
  UVar6 = DAT_UnitsState.units[uVar12].state.generic;
  sVar11 = (short)uVar12;
  if (UVar6 == US_DETERMINE_NEXT_STATEUnk) {
    sVar7 = DAT_UnitsState.units[uVar12].isDisappearingUnk;
    DAT_BuildingsState.buildings[sVar5].workers[DAT_UnitsState.units[uVar12].workerIndex] = sVar11;
    if (sVar7 == 0) {
      if (DAT_UnitsState.units[uVar12].goToRallyPoint != 0) {
        DAT_UnitsState.units[uVar12].goToRallyPoint = 0;
        DAT_UnitsState.units[uVar12].destinationNeeded = 2;
        DAT_UnitsState.units[uVar12].state.generic = 2;
        return;
      }
    }
    else {
      pbVar1 = &DAT_UnitsState.units[uVar12].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar12].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar12].isDisappearingUnk = 0;
        return;
      }
    }
  }
  else if (UVar6 == US_IDLEUnk) {
    DAT_UnitsState.units[uVar12].animationSpeed = 2;
    DAT_UnitsState.units[uVar12].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar12].field42_0x58 = 1;
    DAT_UnitsState.units[uVar12].field134_0x2ac = 1;
    DAT_BuildingsState.buildings[sVar5].workers[DAT_UnitsState.units[uVar12].workerIndex] = sVar11;
    iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field262_0x4f74[DAT_UnitsState.units[uVar12].animationCycleNumber];
    DAT_UnitsState.units[uVar12].animationFrame = iVar8;
    if (iVar8 < 1) {
      DAT_UnitsState.units[uVar12].gfxNumber = 0x301;
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      DAT_UnitsState.units[uVar12].gfxNumber = iVar8 + 0x300;
    }
    iVar8 = SetStateToFreetimeWalking(uVar12,DAT_UnitHasBecomeIdle,0);
    if ((iVar8 == 0) && (DAT_UnitsState.units[uVar12].field170_0x2fe != 1)) {
      if (DAT_UnitHasBecomeIdle != 0) {
        DAT_UnitsState.units[uVar12].animationCycleNumber = 0;
      }
      if (DAT_UnitsState.units[uVar12].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        DAT_UnitsState.units[uVar12].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar12].state.generic = 2;
        return;
      }
      if (DAT_BuildingsState.buildings[sVar5].resourceCheese != 0) {
        DAT_UnitsState.units[uVar12].state.generic = US_RELOAD_WEAPONUnk;
        DAT_BuildingsState.buildings[sVar5].resourceCheese = 0;
        DAT_BuildingsState.buildings[sVar5].field23_0x44 = 0;
        return;
      }
      bVar4 = DAT_BuildingsState.buildings[sVar5].field241_0x298;
      if ((('\x02' < (char)bVar4) && ((char)bVar4 < '\x05')) &&
         (pbVar1 = &DAT_UnitsState.units[uVar12].disappearFadeAlphaCountdown, *pbVar1 = *pbVar1 + 1,
         ' ' < (char)DAT_UnitsState.units[uVar12].disappearFadeAlphaCountdown)) {
        DAT_UnitsState.units[uVar12].state.generic = 3;
        DAT_UnitsState.units[uVar12].disappearFadeAlphaCountdown = 0x20;
        Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar12);
        return;
      }
    }
  }
  else if (UVar6 == 2) {
    IncrementAndOptionalUpdateAVValueRelated(uVar12,FALSE);
    if (DAT_UnitsState.units[uVar12].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      BVar9 = ConsiderTakingABreakUnk(uVar12);
      if (BVar9 != FALSE) {
        return;
      }
      BVar9 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar12,(int)DAT_UnitsState.units[uVar12].targetX_2,
                         (int)DAT_UnitsState.units[uVar12].targetY_2,0);
      uVar12 = DAT_CurrentUnitSlotID;
      if (BVar9 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_NEEDED;
        DAT_UnitsState.units[uVar12].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar12].state.generic = US_IDLEUnk;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    }
    DAT_UnitsState.units[uVar12].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar12].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar12].animationCycleNumber = 0;
    BVar9 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar12);
    if (BVar9 != FALSE) {
      DAT_UnitsState.units[uVar12].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
      DAT_UnitsState.units[uVar12].state.generic = US_IDLEUnk;
      return;
    }
  }
  else if (UVar6 == 3) {
    IncrementAndOptionalUpdateAVValueRelated(uVar12,FALSE);
    DAT_BuildingsState.buildings[sVar5].workers[DAT_UnitsState.units[uVar12].workerIndex] = sVar11;
    bVar4 = DAT_BuildingsState.buildings[sVar5].field241_0x298;
    DAT_UnitsState.units[uVar12].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar12].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar12].animationCycleNumber = 0;
    if (((char)bVar4 < '\x03') || ('\x04' < (char)bVar4)) {
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar12);
      uVar12 = DAT_CurrentUnitSlotID;
      pbVar1 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)DAT_UnitsState.units[uVar12].disappearFadeAlphaCountdown < '\x01') {
        DAT_UnitsState.units[uVar12].state.generic = US_IDLEUnk;
        DAT_UnitsState.units[uVar12].disappearFadeAlphaCountdown = 0;
        return;
      }
    }
  }
  else if (UVar6 == US_RELOAD_WEAPONUnk) {
    DAT_UnitsState.units[uVar12].animationSheetFrameOffset = 0x4f1;
    DAT_UnitsState.units[uVar12].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar12].field134_0x2ac = 1;
    psVar2 = &DAT_UnitsState.units[uVar12].updateTickTracker;
    *psVar2 = *psVar2 + 1;
    if (10 < DAT_UnitsState.units[uVar12].updateTickTracker) {
      DAT_UnitsState.units[uVar12].updateTickTracker = 0;
      iVar8 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                        (&DAT_BuildingsState,RT_CHEESE,1,(int)DAT_UnitsState.units[uVar12].owner);
      if ((iVar8 == 0) &&
         (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
          DAT_GameSynchronyState.currentPlayerSlotID)) {
        WarnIfPlayersGranaryIsFull();
      }
      iVar10 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
      if (iVar10 != 0) {
        BVar9 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                           (int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                           (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0);
        uVar12 = DAT_CurrentUnitSlotID;
        if (BVar9 != FALSE) {
          iVar10 = DAT_BuildingsState.buildings[iVar8].uid;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar8;
          DAT_UnitsState.units[uVar12].targetUID = iVar10;
          DAT_UnitsState.units[uVar12].state.generic = US_AIM_WEAPONUnk;
          iVar8 = ComputeGoodsProduced(uVar12,3,TRUE);
          DAT_UnitsState.units[uVar12].resourceToDeposit = (short)iVar8;
          return;
        }
      }
    }
  }
  else if (UVar6 == US_AIM_WEAPONUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar12,FALSE);
    DAT_UnitsState.units[uVar12].animationSheetFrameOffset = 0x4f1;
    DAT_UnitsState.units[uVar12].field_0x30_animRelated = 0x10;
    psVar2 = &DAT_UnitsState.units[uVar12].updateTickTracker;
    *psVar2 = *psVar2 + 1;
    if ((4 < DAT_UnitsState.units[uVar12].updateTickTracker) &&
       (BVar9 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar12),
       BVar9 != FALSE)) {
      DAT_UnitsState.units[uVar12].updateTickTracker = 0;
      iVar8 = Map::Buildings::BuildingsState::getResourceCountThatCanBeDeposited
                        ((int)DAT_UnitsState.units[uVar12].targetID_OR_targetBuildingID,0xb,0xfa);
      if (iVar8 == 0) {
        iVar8 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                          (&DAT_BuildingsState,RT_CHEESE,1,
                           (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
        iVar10 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
        uVar12 = DAT_CurrentUnitSlotID;
        if (iVar10 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar8;
          DAT_UnitsState.units[uVar12].targetUID = DAT_BuildingsState.buildings[iVar8].uid;
          BVar9 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar12,
                             (int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                             (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0);
          if (BVar9 == FALSE) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
          }
        }
      }
      else {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_CHEESE,1,0xfa,1);
        uVar12 = DAT_CurrentUnitSlotID;
        piVar3 = DAT_GameSynchronyState.finalResults.finalFoodProduced +
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
        *piVar3 = *piVar3 + 1;
        psVar2 = &DAT_UnitsState.units[uVar12].resourceToDeposit;
        *psVar2 = *psVar2 + -1;
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar12].x,
                   (int)DAT_UnitsState.units[uVar12].y,FX_STOCK_FOOD);
      }
      uVar12 = DAT_CurrentUnitSlotID;
      if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit < 1) {
        IncrementAndOptionalUpdateAVValueRelated(DAT_CurrentUnitSlotID,TRUE);
        DAT_UnitsState.units[uVar12].state.generic = 2;
        DAT_UnitsState.units[uVar12].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
    }
  }
  else {
    if (UVar6 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
      DAT_UnitsState.units[uVar12].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar12].field_0x30_animRelated = 0x10;
      SetRestingForUnit(uVar12);
      return;
    }
    if (UVar6 == 0x6c) {
      DAT_UnitsState.units[uVar12].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar12].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar12].animationSheetFrameOffset = 1;
      return;
    }
    if (UVar6 == US_DEATH_01) {
      DAT_UnitsState.units[uVar12].facingDirection = 0;
      DAT_UnitsState.units[uVar12].animationSpeed = 2;
      DAT_UnitsState.units[uVar12].field_0x30_animRelated = 0;
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Worker_Shared1[DAT_UnitsState.units[uVar12].animationCycleNumber];
      DAT_UnitsState.units[uVar12].animationFrame = iVar8;
      if (iVar8 < 1) {
        DAT_UnitsState.units[uVar12].gfxNumber = 0x5a0;
        DAT_UnitsState.units[uVar12].state.generic = US_DISAPPEAR;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar8 = iVar8 + 0x588;
    }
    else {
      uVar14 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar12);
      if ((int)uVar14 == 0) {
        if ((short)((uint6)uVar14 >> 0x20) != 0x6e) {
          DAT_UnitsState.units[uVar12].state.generic = US_IDLEUnk;
          Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar12);
          return;
        }
        pbVar1 = &DAT_UnitsState.units[uVar12].disappearFadeAlphaCountdown;
        *pbVar1 = *pbVar1 + 1;
        if (' ' < (char)DAT_UnitsState.units[uVar12].disappearFadeAlphaCountdown) {
          DAT_UnitsState.units[uVar12].disappearFadeAlphaCountdown = 0x20;
        }
        psVar2 = &DAT_UnitsState.units[uVar12].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if ((0x20 < DAT_UnitsState.units[uVar12].updateTickTracker) &&
           (DAT_UnitsState.units[uVar12].logicalState = ULS_REMOVE,
           DAT_UnitsState.units[uVar12].killedFlagUnk == 0)) {
          Game::GameStateStructures::setLastEncounteredTroopUnit
                    (&DAT_GameState,(int)DAT_UnitsState.units[uVar12].owner,uVar12);
          uVar12 = DAT_CurrentUnitSlotID;
        }
        DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar12].workplaceBuildingID_1].
        idleTimerUnk = 4000;
        return;
      }
      DAT_UnitsState.units[uVar12].facingDirection = 0;
      DAT_UnitsState.units[uVar12].animationSpeed = 2;
      DAT_UnitsState.units[uVar12].field_0x30_animRelated = 0;
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Worker_Shared1[DAT_UnitsState.units[uVar12].animationCycleNumber];
      DAT_UnitsState.units[uVar12].animationFrame = iVar8;
      if (iVar8 < 1) {
        DAT_UnitsState.units[uVar12].gfxNumber = 0x588;
        DAT_UnitsState.units[uVar12].state.generic = US_DISAPPEAR;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar8 = iVar8 + 0x570;
    }
    bVar13 = DAT_UnitHasBecomeIdle != 0;
    DAT_UnitsState.units[uVar12].gfxNumber = iVar8;
    if (bVar13) {
      DAT_UnitsState.units[uVar12].state.generic = US_DISAPPEAR;
      return;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateMiller @ 00554cc0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateMiller(void)

{
  byte *pbVar1;
  short *psVar2;
  short sVar3;
  UnitStateShort UVar4;
  short sVar5;
  BOOLEnum BVar6;
  uint uVar7;
  int iVar8;
  uint extraout_EDX;
  int iVar9;
  int buildingID;
  short sVar10;
  bool bVar11;
  undefined6 uVar12;
  
  uVar7 = DAT_CurrentUnitSlotID;
  sVar3 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].field171_0x300 = 1;
  UVar4 = DAT_UnitsState.units[uVar7].state.generic;
  sVar10 = (short)uVar7;
  DAT_BuildingsState.buildings[sVar3].workers[DAT_UnitsState.units[uVar7].workerIndex] = sVar10;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar7].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar7].goToRallyPoint != 0) {
        DAT_UnitsState.units[uVar7].goToRallyPoint = 0;
        DAT_UnitsState.units[uVar7].destinationNeeded = 2;
        DAT_UnitsState.units[uVar7].state.generic = 2;
        return;
      }
    }
    else {
      pbVar1 = &DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar7].isDisappearingUnk = 0;
        return;
      }
    }
  }
  else if (UVar4 == US_IDLEUnk) {
    DAT_UnitsState.units[uVar7].animationSpeed = 2;
    DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar7].field42_0x58 = 1;
    DAT_UnitsState.units[uVar7].resourceToDeposit = 0;
    DAT_UnitsState.units[uVar7].field134_0x2ac = 1;
    DAT_UnitsState.units[uVar7].stateBasedSpeed = 0;
    if (DAT_UnitsState.units[uVar7].substate == -1) {
      Map::Units::UnitsState::sitDownIfStanding(&DAT_UnitsState,uVar7);
    }
    sVar3 = DAT_UnitsState.units[uVar7].substate;
    if (sVar3 == 100) {
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field290_0x5ba0[DAT_UnitsState.units[uVar7].animationCycleNumber];
    }
    else if (sVar3 == 0x65) {
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field291_0x5bc0[DAT_UnitsState.units[uVar7].animationCycleNumber];
    }
    else if ((sVar3 == 0x6a) || (sVar3 != 0x6b)) {
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field292_0x5be0[DAT_UnitsState.units[uVar7].animationCycleNumber];
    }
    else {
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field293_0x5c24[DAT_UnitsState.units[uVar7].animationCycleNumber];
    }
    DAT_UnitsState.units[uVar7].animationFrame = iVar8;
    iVar9 = DAT_UnitHasBecomeIdle;
    if (iVar8 < 1) {
      iVar9 = 1;
      DAT_UnitsState.units[uVar7].gfxNumber = 0x189;
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      DAT_UnitsState.units[uVar7].gfxNumber = iVar8 + 0x180;
    }
    iVar8 = SetStateToFreetimeWalking(uVar7,iVar9,0);
    if ((iVar8 == 0) && (iVar9 != 0)) {
      sVar3 = DAT_UnitsState.units[uVar7].substate;
      if (sVar3 == 0x65) {
        DAT_UnitsState.units[uVar7].substate = 0x6a;
        DAT_UnitsState.units[uVar7].seated = 1;
      }
      else if (sVar3 == 100) {
        DAT_UnitsState.units[uVar7].substate = 0x6a;
        DAT_UnitsState.units[uVar7].seated = 0;
      }
      else {
        DAT_UnitsState.units[uVar7].substate = sVar3 + 1;
        if (0x6b < (short)(sVar3 + 1)) {
          DAT_UnitsState.units[uVar7].substate = 0x6a;
        }
      }
      DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
      iVar8 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_WHEAT,1,(int)DAT_UnitsState.units[uVar7].owner);
      iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
      if ((iVar9 != 0) &&
         (iVar9 = Map::Units::UnitsState::standUpIfSeated(&DAT_UnitsState,DAT_CurrentUnitSlotID),
         uVar7 = extraout_EDX, iVar9 == 0)) {
LAB_00554ef2:
        DAT_UnitsState.units[uVar7].targetID_OR_targetBuildingID = (short)iVar8;
        DAT_UnitsState.units[uVar7].targetUID = DAT_BuildingsState.buildings[iVar8].uid;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar7,(int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                   (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0);
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
        return;
      }
    }
  }
  else if (UVar4 == 2) {
    IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
    if (DAT_UnitsState.units[uVar7].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      BVar6 = ConsiderTakingABreakUnk(uVar7);
      if (BVar6 != FALSE) {
        return;
      }
      BVar6 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar7,(int)DAT_UnitsState.units[uVar7].targetX_2,
                         (int)DAT_UnitsState.units[uVar7].targetY_2,0);
      uVar7 = DAT_CurrentUnitSlotID;
      if (BVar6 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[uVar7].updateTickTracker = 0;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    }
    DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar7].stateBasedSpeed = 1;
    BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
    if (BVar6 != FALSE) {
      DAT_UnitsState.units[uVar7].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar7].state.generic = US_IDLEUnk;
      DAT_UnitsState.units[uVar7].substate = -1;
      return;
    }
  }
  else if (UVar4 == 3) {
    IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
    DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar7].stateBasedSpeed = 1;
    BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
    if (BVar6 != FALSE) {
      DAT_UnitsState.units[uVar7].stateBasedSpeed = 0;
      iVar8 = DAT_UnitsState.units[uVar7].targetUID;
      buildingID = (int)DAT_UnitsState.units[uVar7].targetID_OR_targetBuildingID;
      iVar9 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                        (&DAT_BuildingsState,buildingID,iVar8,RT_WHEAT);
      if (0 < iVar9) {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,buildingID,iVar8,RT_WHEAT,-1,0x20,1);
        uVar7 = DAT_CurrentUnitSlotID;
        iVar8 = ComputeGoodsProduced(DAT_CurrentUnitSlotID,1,FALSE);
        DAT_UnitsState.units[uVar7].resourceToDeposit = (short)iVar8;
        iVar8 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                          (&DAT_UnitsState,uVar7,DAT_UnitsState.units[uVar7].workerIndex + 1);
        uVar7 = DAT_CurrentUnitSlotID;
        if (iVar8 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar7,(int)DAT_UnitsState.units[uVar7].targetX_2,
                     (int)DAT_UnitsState.units[uVar7].targetY_2,0);
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        return;
      }
      iVar8 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_WHEAT,1,(int)DAT_UnitsState.units[uVar7].owner);
      iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
      uVar7 = DAT_CurrentUnitSlotID;
      if (iVar9 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar8;
        DAT_UnitsState.units[uVar7].targetUID = DAT_BuildingsState.buildings[iVar8].uid;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar7,(int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                   (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0);
        return;
      }
      iVar8 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                        (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                         DAT_UnitsState.units[DAT_CurrentUnitSlotID].workerIndex + 1);
      uVar7 = DAT_CurrentUnitSlotID;
      if (iVar8 == 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        return;
      }
LAB_005555e4:
      DAT_UnitsState.units[uVar7].state.generic = 2;
      DAT_UnitsState.units[uVar7].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
  }
  else if (UVar4 == US_RELOAD_WEAPONUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
    DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
    BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
    if (BVar6 != FALSE) {
      if ((DAT_BuildingsState.buildings[sVar3].unitID != 0) ||
         ((short)DAT_BuildingsState.buildings[sVar3].killingPitField != 0)) {
        DAT_UnitsState.units[uVar7].state.generic = US_FIRE_WEAPONUnk;
        return;
      }
LAB_005552e8:
      DAT_BuildingsState.buildings[sVar3].unitID = sVar10;
      DAT_BuildingsState.buildings[sVar3].outpostRelatedUnk4 = 300;
      DAT_UnitsState.units[uVar7].state.generic = US_AIM_WEAPONUnk;
      Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar7);
      return;
    }
  }
  else if (UVar4 == US_AIM_WEAPONUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
    iVar8 = DAT_BuildingsState.buildings[sVar3].killingPitField;
    DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
    DAT_BuildingsState.buildings[sVar3].unitID = sVar10;
    if ((short)iVar8 == 3) {
      DAT_BuildingsState.buildings[sVar3].unitID = 0;
      DAT_UnitsState.units[uVar7].state.generic = US_LOOK_AROUNDUnk;
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar7);
      return;
    }
  }
  else if (UVar4 == US_FIRE_WEAPONUnk) {
    sVar5 = DAT_BuildingsState.buildings[sVar3].unitID;
    DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
    if ((sVar5 == 0) && ((short)DAT_BuildingsState.buildings[sVar3].killingPitField == 0))
    goto LAB_005552e8;
  }
  else if (UVar4 == US_LOOK_AROUNDUnk) {
    DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 0x101;
    DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar7].animationSpeed = 0;
    if (DAT_UnitsState.units[uVar7].animationCycleNumber < 0x14) {
      if (DAT_UnitHasBecomeIdle == 0) {
        return;
      }
    }
    else {
      DAT_UnitHasBecomeIdle = 1;
    }
    DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
    iVar8 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                      (&DAT_BuildingsState,RT_FLOUR,1,(int)DAT_UnitsState.units[uVar7].owner);
    if ((iVar8 == 0) &&
       (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
        DAT_GameSynchronyState.currentPlayerSlotID)) {
      PlayStockpileIsFullWarning();
    }
    iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
    if ((iVar9 != 0) &&
       (BVar6 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                           (int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                           (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0),
       uVar7 = DAT_CurrentUnitSlotID, BVar6 != FALSE)) {
      iVar9 = DAT_BuildingsState.buildings[iVar8].uid;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar8;
      DAT_UnitsState.units[uVar7].targetUID = iVar9;
      DAT_UnitsState.units[uVar7].state.generic = US_STAND_UPUnk;
                    /* Why the f*ck do millers not carry any goods? */
      iVar8 = ComputeGoodsProduced(uVar7,0,TRUE);
      DAT_UnitsState.units[uVar7].resourceToDeposit = (short)iVar8;
      return;
    }
  }
  else if (UVar4 == US_STAND_UPUnk) {
    DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 0x101;
    DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
    IncrementAndOptionalUpdateAVValueRelated(uVar7,FALSE);
    BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar7);
    if (BVar6 != FALSE) {
      DAT_UnitsState.units[uVar7].animationCycleNumber = 0;
      iVar8 = Map::Buildings::BuildingsState::canBuildingStoreTheAmount
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar7].targetID_OR_targetBuildingID,RT_FLOUR,0x20
                        );
      if (iVar8 == 0) {
        iVar8 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                          (&DAT_BuildingsState,RT_FLOUR,1,
                           (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
        iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
        uVar7 = DAT_CurrentUnitSlotID;
        if (iVar9 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar8;
          DAT_UnitsState.units[uVar7].targetUID = DAT_BuildingsState.buildings[iVar8].uid;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar7,(int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                     (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0);
        }
      }
      else {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_FLOUR,1,0x20,1);
        uVar7 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar7].x,
                   (int)DAT_UnitsState.units[uVar7].y,FX_STOCK_HOPS);
      }
      if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit < 1) {
        iVar8 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                          (&DAT_BuildingsState,RT_WHEAT,1,
                           (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
        iVar9 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
        uVar7 = DAT_CurrentUnitSlotID;
        if (iVar9 != 0) goto LAB_00554ef2;
        iVar8 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                          (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                           DAT_UnitsState.units[DAT_CurrentUnitSlotID].workerIndex + 1);
        uVar7 = DAT_CurrentUnitSlotID;
        if (iVar8 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
          return;
        }
        IncrementAndOptionalUpdateAVValueRelated(DAT_CurrentUnitSlotID,TRUE);
        goto LAB_005555e4;
      }
    }
  }
  else if (UVar4 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
    iVar8 = SetRestingForUnit(uVar7);
    uVar7 = DAT_CurrentUnitSlotID;
    if (iVar8 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0x10;
      return;
    }
  }
  else {
    if (UVar4 == 0x6c) {
      DAT_UnitsState.units[uVar7].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar7].animationSheetFrameOffset = 1;
      return;
    }
    if (UVar4 == US_JESTER_ROAM_TO) {
      pbVar1 = &DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 + DAT_UnitsState.units[uVar7].engineerManningSiegeStateRef_checkType;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown = 0;
      }
      else if ('\x1f' < (char)DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown) {
        DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown = 0x1f;
      }
      psVar2 = &DAT_UnitsState.units[uVar7].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (0x10 < DAT_UnitsState.units[uVar7].updateTickTracker) {
        DAT_UnitsState.units[uVar7].updateTickTracker = 0;
        DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar7].state = (UnitStateUnion)DAT_UnitsState.units[uVar7].cachedState;
        if ('\0' < (char)DAT_UnitsState.units[uVar7].engineerManningSiegeStateRef_checkType) {
          Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar7);
        }
        Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                  (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar7].workplaceBuildingID_1,2);
        return;
      }
    }
    else {
      if (UVar4 == US_DEATH_01) {
        DAT_UnitsState.units[uVar7].facingDirection = 0;
        DAT_UnitsState.units[uVar7].animationSpeed = 2;
        DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
        iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           ANIM_Worker_Shared1[DAT_UnitsState.units[uVar7].animationCycleNumber];
        DAT_UnitsState.units[uVar7].animationFrame = iVar8;
        if (iVar8 < 1) {
          DAT_UnitsState.units[uVar7].gfxNumber = 0x1a4;
          DAT_UnitsState.units[uVar7].state.generic = US_DISAPPEAR;
          DAT_UnitHasBecomeIdle = 1;
          return;
        }
        iVar8 = iVar8 + 0x18c;
      }
      else {
        uVar12 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar7);
        if ((int)uVar12 == 0) {
          if ((short)((uint6)uVar12 >> 0x20) != 0x6e) {
            DAT_UnitsState.units[uVar7].state.generic = US_IDLEUnk;
            Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar7);
            return;
          }
          pbVar1 = &DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown;
          *pbVar1 = *pbVar1 + 1;
          if (' ' < (char)DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown) {
            DAT_UnitsState.units[uVar7].disappearFadeAlphaCountdown = 0x20;
          }
          psVar2 = &DAT_UnitsState.units[uVar7].updateTickTracker;
          *psVar2 = *psVar2 + 1;
          if ((0x20 < DAT_UnitsState.units[uVar7].updateTickTracker) &&
             (DAT_UnitsState.units[uVar7].logicalState = ULS_REMOVE,
             DAT_UnitsState.units[uVar7].killedFlagUnk == 0)) {
            Game::GameStateStructures::setLastEncounteredTroopUnit
                      (&DAT_GameState,(int)DAT_UnitsState.units[uVar7].owner,uVar7);
            uVar7 = DAT_CurrentUnitSlotID;
          }
          DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar7].workplaceBuildingID_1].
          idleTimerUnk = 4000;
          return;
        }
        DAT_UnitsState.units[uVar7].facingDirection = 0;
        DAT_UnitsState.units[uVar7].animationSpeed = 2;
        DAT_UnitsState.units[uVar7].field_0x30_animRelated = 0;
        iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           ANIM_Worker_Shared1[DAT_UnitsState.units[uVar7].animationCycleNumber];
        DAT_UnitsState.units[uVar7].animationFrame = iVar8;
        if (iVar8 < 1) {
          DAT_UnitsState.units[uVar7].gfxNumber = 0x1bc;
          DAT_UnitsState.units[uVar7].state.generic = US_DISAPPEAR;
          DAT_UnitHasBecomeIdle = 1;
          return;
        }
        iVar8 = iVar8 + 0x1a4;
      }
      bVar11 = DAT_UnitHasBecomeIdle != 0;
      DAT_UnitsState.units[uVar7].gfxNumber = iVar8;
      if (bVar11) {
        DAT_UnitsState.units[uVar7].state.generic = US_DISAPPEAR;
        return;
      }
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateBaker @ 00555880 =================

/* WARNING: Inlined function: CheckUnitProductionPaused */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBaker(void)

{
  byte *pbVar1;
  short *psVar2;
  int *piVar3;
  short sVar4;
  UnitStateShort UVar5;
  short sVar6;
  BOOLEnum BVar7;
  int unitID;
  int iVar8;
  int buildingID;
  int iVar9;
  uint uVar10;
  bool bVar11;
  undefined8 uVar12;
  
  uVar10 = DAT_CurrentUnitSlotID;
  iVar9 = DAT_CurrentUnitSlotID * 0x490;
  sVar4 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].field42_0x58 = 0;
  DAT_UnitsState.units[uVar10].field171_0x300 = 1;
  UVar5 = DAT_UnitsState.units[uVar10].state.generic;
  if (UVar5 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar10].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar10].goToRallyPoint != 0) {
        DAT_UnitsState.units[uVar10].goToRallyPoint = 0;
        DAT_UnitsState.units[uVar10].destinationNeeded = 2;
        DAT_UnitsState.units[uVar10].state.generic = 2;
        return;
      }
    }
    else {
      pbVar1 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar10].isDisappearingUnk = 0;
        return;
      }
    }
  }
  else if (UVar5 == US_IDLEUnk) {
    DAT_UnitsState.units[uVar10].animationSpeed = 2;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar10].field42_0x58 = 1;
    DAT_UnitsState.units[uVar10].resourceToDeposit = 0;
    DAT_UnitsState.units[uVar10].field134_0x2ac = 1;
    if (DAT_UnitsState.units[uVar10].substate == -1) {
      Map::Units::UnitsState::sitDownIfStanding(&DAT_UnitsState,uVar10);
    }
    if (DAT_UnitsState.units[uVar10].field170_0x2fe == 1) {
      DAT_UnitsState.units[uVar10].animationFrame =
           (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                      field265_0x5174[DAT_UnitsState.units[uVar10].animationCycleNumber];
    }
    else {
      sVar4 = DAT_UnitsState.units[uVar10].substate;
      if (sVar4 == 100) {
        DAT_UnitsState.units[uVar10].animationFrame =
             (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field263_0x5150[DAT_UnitsState.units[uVar10].animationCycleNumber];
      }
      else if (sVar4 == 0x65) {
        DAT_UnitsState.units[uVar10].animationFrame =
             (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field264_0x5160[DAT_UnitsState.units[uVar10].animationCycleNumber];
      }
      else if (sVar4 == 0x6a) {
        DAT_UnitsState.units[uVar10].animationFrame =
             (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field266_0x51ec[DAT_UnitsState.units[uVar10].animationCycleNumber];
      }
      else if (sVar4 == 0x6b) {
        DAT_UnitsState.units[uVar10].animationFrame =
             (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field267_0x52b4[DAT_UnitsState.units[uVar10].animationCycleNumber];
      }
      else if (sVar4 == 0x6c) {
        DAT_UnitsState.units[uVar10].animationFrame =
             (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field268_0x5324[DAT_UnitsState.units[uVar10].animationCycleNumber];
      }
      else if (sVar4 == 0x6d) {
        DAT_UnitsState.units[uVar10].animationFrame =
             (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field269_0x53dc[DAT_UnitsState.units[uVar10].animationCycleNumber];
      }
      else {
        DAT_UnitsState.units[uVar10].animationFrame = 0;
      }
    }
    iVar8 = DAT_UnitHasBecomeIdle;
    iVar9 = DAT_UnitsState.units[uVar10].animationFrame;
    if (iVar9 < 1) {
      iVar8 = 1;
      DAT_UnitsState.units[uVar10].gfxNumber = 0x10c;
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      DAT_UnitsState.units[uVar10].gfxNumber = iVar9 + 0x100;
    }
    iVar9 = SetStateToFreetimeWalking(uVar10,iVar8,0);
    if (iVar9 != 0) {
      DAT_UnitsState.units[uVar10].seated = 0;
      return;
    }
    if (iVar8 != 0) {
      sVar4 = DAT_UnitsState.units[uVar10].substate;
      if (sVar4 == 0x65) {
        DAT_UnitsState.units[uVar10].substate = 0x6a;
        DAT_UnitsState.units[uVar10].seated = 1;
      }
      else if (sVar4 == 100) {
        DAT_UnitsState.units[uVar10].substate = 0x6a;
        DAT_UnitsState.units[uVar10].seated = 0;
      }
      else {
        DAT_UnitsState.units[uVar10].substate = sVar4 + 1;
        if (0x6d < (short)(sVar4 + 1)) {
          DAT_UnitsState.units[uVar10].substate = 0x6a;
        }
      }
      DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
      iVar9 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_FLOUR,1,(int)DAT_UnitsState.units[uVar10].owner);
      iVar8 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar9,1);
      if ((iVar8 != 0) &&
         (iVar8 = Map::Units::UnitsState::standUpIfSeated(&DAT_UnitsState,DAT_CurrentUnitSlotID),
         iVar8 == 0)) {
        DAT_UnitsState.units[unitID].targetID_OR_targetBuildingID = (short)iVar9;
        DAT_UnitsState.units[unitID].targetUID = DAT_BuildingsState.buildings[iVar9].uid;
        BVar7 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,unitID,
                           (int)DAT_BuildingsState.buildings[iVar9].buildingEntryX,
                           (int)DAT_BuildingsState.buildings[iVar9].buildingEntryY,0);
        if (BVar7 != FALSE) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_LOOK_AROUNDUnk;
          return;
        }
      }
    }
  }
  else if (UVar5 == 2) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    if (DAT_UnitsState.units[uVar10].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      BVar7 = ConsiderTakingABreakUnk(uVar10);
      if (BVar7 != FALSE) {
        return;
      }
      BVar7 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].targetX_2,
                         (int)DAT_UnitsState.units[uVar10].targetY_2,0);
      uVar10 = DAT_CurrentUnitSlotID;
      if (BVar7 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[uVar10].updateTickTracker = 0;
        return;
      }
      iVar9 = DAT_CurrentUnitSlotID * 0x490;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    }
    BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar7 != FALSE) {
      *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar9 + -100) = 0;
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar9 + -0x54) = 1;
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar9 + 0x6c) = 0xffff;
      return;
    }
  }
  else if (UVar5 == US_LOOK_AROUNDUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar7 != FALSE) {
      DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
      iVar9 = DAT_UnitsState.units[uVar10].targetUID;
      buildingID = (int)DAT_UnitsState.units[uVar10].targetID_OR_targetBuildingID;
      iVar8 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                        (&DAT_BuildingsState,buildingID,iVar9,RT_FLOUR);
      if (iVar8 < 1) {
        iVar9 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                          (&DAT_BuildingsState,RT_FLOUR,1,(int)DAT_UnitsState.units[uVar10].owner);
        iVar8 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar9,1);
        uVar10 = DAT_CurrentUnitSlotID;
        if (iVar8 == 0) {
          iVar9 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                            (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
          if (iVar9 == 0) {
LAB_00555d75:
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
            return;
          }
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar9;
          DAT_UnitsState.units[uVar10].targetUID = DAT_BuildingsState.buildings[iVar9].uid;
          BVar7 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar10,
                             (int)DAT_BuildingsState.buildings[iVar9].buildingEntryX,
                             (int)DAT_BuildingsState.buildings[iVar9].buildingEntryY,0);
          if (BVar7 != FALSE) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
            return;
          }
        }
        uVar10 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
        DAT_UnitsState.units[uVar10].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,buildingID,iVar9,RT_FLOUR,-1,0x20,1);
      uVar10 = DAT_CurrentUnitSlotID;
                    /* why the f*ck do bakers produce 0 goods? */
      iVar9 = ComputeGoodsProduced(DAT_CurrentUnitSlotID,0,TRUE);
      DAT_UnitsState.units[uVar10].resourceToDeposit = (short)iVar9;
      iVar9 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar10,1);
      if (iVar9 != 0) {
        BVar7 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                           (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetX_2,
                           (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetY_2,0);
        if (BVar7 != FALSE) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk;
          return;
        }
LAB_0055638f:
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        return;
      }
    }
  }
  else if (UVar5 == US_STAND_UPUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x146;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
    if (DAT_UnitsState.units[uVar10].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      BVar7 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].targetX_2,
                         (int)DAT_UnitsState.units[uVar10].targetY_2,0);
      uVar10 = DAT_CurrentUnitSlotID;
      if (BVar7 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
      }
      iVar9 = uVar10 * 0x490;
      DAT_UnitsState.units[uVar10].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    }
    BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar7 != FALSE) {
      *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar9 + -100) = 0;
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar9 + -0x54) = 0x6d;
      *(undefined1 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar9 + 0x1a) = 0;
      *(undefined1 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar9 + 0x1b) = 2;
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar9 + -0x52) = 4;
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar9 + -0x4c) = 0;
      return;
    }
  }
  else if (UVar5 == 3) {
    IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
    sVar6 = DAT_UnitsState.units[uVar10].workplaceBuildingID_1;
    DAT_BuildingsState.buildings[sVar4].workers[0] = (short)uVar10;
    iVar9 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                      (&DAT_BuildingsState,(int)sVar6,1);
    if (iVar9 != 0) {
      Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                (&DAT_BuildingsState,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,0);
      uVar10 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar10].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x20;
      DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType = 0xfe;
      DAT_UnitsState.units[uVar10].cachedState = US_AIM_WEAPONUnk;
      DAT_UnitsState.units[uVar10].updateTickTracker = 0;
      iVar9 = ComputeGoodsProduced(uVar10,8,FALSE);
      DAT_UnitsState.units[uVar10].resourceToDeposit = (short)iVar9;
      DAT_UnitsState.units[uVar10].field42_0x58 = 1;
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar10);
      uVar10 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
      return;
    }
  }
  else {
    if (UVar5 == US_RELOAD_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
      sVar6 = DAT_UnitsState.units[uVar10].workplaceBuildingID_1;
      DAT_BuildingsState.buildings[sVar4].workers[0] = (short)uVar10;
      Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                (&DAT_BuildingsState,(int)sVar6,2);
      uVar10 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
      DAT_UnitsState.units[uVar10].state.generic = 3;
      return;
    }
    if (UVar5 == US_AIM_WEAPONUnk) {
      DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
      DAT_UnitsState.units[uVar10].field134_0x2ac = 1;
      psVar2 = &DAT_UnitsState.units[uVar10].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (10 < DAT_UnitsState.units[uVar10].updateTickTracker) {
        DAT_UnitsState.units[uVar10].updateTickTracker = 0;
        iVar9 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                          (&DAT_BuildingsState,RT_BREAD,1,(int)DAT_UnitsState.units[uVar10].owner);
        if ((iVar9 == 0) &&
           (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
            DAT_GameSynchronyState.currentPlayerSlotID)) {
          WarnIfPlayersGranaryIsFull();
        }
        iVar8 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar9,1);
        if ((iVar8 != 0) &&
           (BVar7 = Map::Units::UnitsState::setDestinationForUnit
                              (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                               (int)DAT_BuildingsState.buildings[iVar9].buildingEntryX,
                               (int)DAT_BuildingsState.buildings[iVar9].buildingEntryY,0),
           uVar10 = DAT_CurrentUnitSlotID, BVar7 != FALSE)) {
          iVar8 = DAT_BuildingsState.buildings[iVar9].uid;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar9;
          DAT_UnitsState.units[uVar10].targetUID = iVar8;
          DAT_UnitsState.units[uVar10].state.generic = US_FIRE_WEAPONUnk;
          return;
        }
      }
    }
    else if (UVar5 == US_FIRE_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar10,FALSE);
      DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
      psVar2 = &DAT_UnitsState.units[uVar10].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if ((4 < DAT_UnitsState.units[uVar10].updateTickTracker) &&
         (BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10),
         BVar7 != FALSE)) {
        DAT_UnitsState.units[uVar10].updateTickTracker = 0;
        iVar9 = Map::Buildings::BuildingsState::getResourceCountThatCanBeDeposited
                          ((int)DAT_UnitsState.units[uVar10].targetID_OR_targetBuildingID,10,0xfa);
        if (iVar9 == 0) {
          iVar9 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                            (&DAT_BuildingsState,RT_BREAD,1,
                             (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
          iVar8 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar9,1);
          uVar10 = DAT_CurrentUnitSlotID;
          if (iVar8 == 0) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
          }
          else {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar9;
            DAT_UnitsState.units[uVar10].targetUID = DAT_BuildingsState.buildings[iVar9].uid;
            BVar7 = Map::Units::UnitsState::setDestinationForUnit
                              (&DAT_UnitsState,uVar10,
                               (int)DAT_BuildingsState.buildings[iVar9].buildingEntryX,
                               (int)DAT_BuildingsState.buildings[iVar9].buildingEntryY,0);
            if (BVar7 != FALSE) {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = -0x1e;
            }
          }
        }
        else {
          Map::Buildings::BuildingsState::addResourceToStockpile
                    (&DAT_BuildingsState,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                     DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_BREAD,1,0xfa,1);
          uVar10 = DAT_CurrentUnitSlotID;
          piVar3 = DAT_GameSynchronyState.finalResults.finalFoodProduced +
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
          *piVar3 = *piVar3 + 1;
          psVar2 = &DAT_UnitsState.units[uVar10].resourceToDeposit;
          *psVar2 = *psVar2 + -1;
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,
                     (int)DAT_UnitsState.units[uVar10].y,FX_STOCK_FOOD);
        }
        uVar10 = DAT_CurrentUnitSlotID;
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit < 1) {
          IncrementAndOptionalUpdateAVValueRelated(DAT_CurrentUnitSlotID,TRUE);
          iVar9 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                            (&DAT_BuildingsState,RT_FLOUR,1,(int)DAT_UnitsState.units[uVar10].owner)
          ;
          iVar8 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar9,1);
          if (iVar8 == 0) {
            iVar9 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                              (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
            if (iVar9 == 0) goto LAB_0055638f;
          }
          else {
            BVar7 = Map::Units::UnitsState::setDestinationForUnit
                              (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                               (int)DAT_BuildingsState.buildings[iVar9].buildingEntryX,
                               (int)DAT_BuildingsState.buildings[iVar9].buildingEntryY,0);
            uVar10 = DAT_CurrentUnitSlotID;
            if (BVar7 != FALSE) {
              iVar8 = DAT_BuildingsState.buildings[iVar9].uid;
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_LOOK_AROUNDUnk;
              DAT_UnitsState.units[uVar10].targetID_OR_targetBuildingID = (short)iVar9;
              DAT_UnitsState.units[uVar10].targetUID = iVar8;
              return;
            }
            iVar9 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                              (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
            if (iVar9 == 0) goto LAB_00555d75;
          }
          uVar10 = DAT_CurrentUnitSlotID;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
          DAT_UnitsState.units[uVar10].substate = -1;
          DAT_UnitsState.units[uVar10].seated = 0;
          DAT_UnitsState.units[uVar10].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
      }
    }
    else {
      if (UVar5 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
        DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
        SetRestingForUnit(uVar10);
        return;
      }
      if (UVar5 == 0x6c) {
        DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
        DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
        return;
      }
      if (UVar5 == US_JESTER_ROAM_TO) {
        pbVar1 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
        *pbVar1 = *pbVar1 + DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType;
        if ((char)*pbVar1 < '\0') {
          DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
        }
        else if ('\x1f' < (char)DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown) {
          DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x1f;
        }
        psVar2 = &DAT_UnitsState.units[uVar10].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if (0x10 < DAT_UnitsState.units[uVar10].updateTickTracker) {
          DAT_UnitsState.units[uVar10].updateTickTracker = 0;
          DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
          DAT_UnitsState.units[uVar10].state =
               (UnitStateUnion)DAT_UnitsState.units[uVar10].cachedState;
          if ('\0' < (char)DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType) {
            Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar10);
          }
          Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                    (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar10].workplaceBuildingID_1,2);
          return;
        }
      }
      else {
        if (UVar5 == US_DISAPPEAR) {
          pbVar1 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
          *pbVar1 = *pbVar1 + 1;
          if (' ' < (char)DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown) {
            DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x20;
          }
          psVar2 = &DAT_UnitsState.units[uVar10].updateTickTracker;
          *psVar2 = *psVar2 + 1;
          if (0x20 < DAT_UnitsState.units[uVar10].updateTickTracker) {
            DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
          }
          DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar10].workplaceBuildingID_1].
          idleTimerUnk = 4000;
          return;
        }
        if (UVar5 == US_DEATH_01) {
          DAT_UnitsState.units[uVar10].facingDirection = 0;
          DAT_UnitsState.units[uVar10].animationSpeed = 2;
          DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
          iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                             ANIM_Frames_UnitDeath
                             [DAT_UnitsState.units[uVar10].animationCycleNumber];
          DAT_UnitsState.units[uVar10].animationFrame = iVar9;
          if (iVar9 < 1) {
            DAT_UnitsState.units[uVar10].gfxNumber = 0x12d;
            DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
            DAT_UnitsState.units[uVar10].updateTickTracker = 0;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar9 = iVar9 + 0x115;
        }
        else {
          uVar12 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar10);
          if ((int)uVar12 == 0) {
            DAT_UnitsState.units[uVar10].state.generic = US_IDLEUnk;
            Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar10);
            return;
          }
          DAT_UnitsState.units[uVar10].facingDirection = 0;
          DAT_UnitsState.units[uVar10].animationSpeed = (int)((ulonglong)uVar12 >> 0x20);
          DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
          iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                             ANIM_Frames_UnitDeath
                             [DAT_UnitsState.units[uVar10].animationCycleNumber];
          DAT_UnitsState.units[uVar10].animationFrame = iVar9;
          if (iVar9 < 1) {
            DAT_UnitsState.units[uVar10].gfxNumber = 0x145;
            DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
            DAT_UnitsState.units[uVar10].updateTickTracker = 0;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar9 = iVar9 + 0x12d;
        }
        bVar11 = DAT_UnitHasBecomeIdle != 0;
        DAT_UnitsState.units[uVar10].gfxNumber = iVar9;
        if (bVar11) {
          DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
          DAT_UnitsState.units[uVar10].updateTickTracker = 0;
          return;
        }
      }
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateBrewer @ 005565d0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBrewer(void)

{
  byte *pbVar1;
  short *psVar2;
  UnitStateShort UVar3;
  short sVar4;
  int iVar5;
  int iVar6;
  BOOLEnum BVar7;
  int iVar8;
  uint uVar9;
  bool bVar10;
  undefined8 uVar11;
  
  uVar9 = DAT_CurrentUnitSlotID;
  bVar10 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
  DAT_BuildingsState.buildings[DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1].
  workers[0] = (short)DAT_CurrentUnitSlotID;
  if (bVar10) {
    DAT_UnitsState.units[uVar9].movementSpeed = 1;
  }
  DAT_UnitsState.units[uVar9].field171_0x300 = 1;
  UVar3 = DAT_UnitsState.units[uVar9].state.generic;
  if (UVar3 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar9].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar9].goToRallyPoint != 0) {
        DAT_UnitsState.units[uVar9].goToRallyPoint = 0;
        DAT_UnitsState.units[uVar9].destinationNeeded = 2;
        DAT_UnitsState.units[uVar9].state.generic = US_RELOAD_WEAPONUnk;
        return;
      }
    }
    else {
      pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar9].isDisappearingUnk = 0;
        return;
      }
    }
  }
  else {
    if (UVar3 == US_IDLEUnk) {
      DAT_UnitsState.units[uVar9].animationSpeed = 2;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar9].field42_0x58 = 1;
      DAT_UnitsState.units[uVar9].resourceToDeposit = 0;
      DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
      sVar4 = DAT_UnitsState.units[uVar9].substate;
      iVar5 = DAT_UnitsState.units[uVar9].animationCycleNumber;
      if (sVar4 == 0x66) {
        iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field282_0x58b4[iVar5];
      }
      else if (sVar4 == 0x67) {
        iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field283_0x590c[iVar5];
      }
      else if (sVar4 == 0x68) {
        iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field284_0x5954[iVar5];
      }
      else {
        iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field285_0x59c4[iVar5];
      }
      DAT_UnitsState.units[uVar9].animationFrame = iVar5;
      if ((iVar5 == 2) &&
         (DAT_UnitsState.units[uVar9].animationCycleNumberHasJustIncremented != FALSE)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                   (int)DAT_UnitsState.units[uVar9].y,FX_BROOM);
        uVar9 = DAT_CurrentUnitSlotID;
      }
      iVar6 = DAT_UnitHasBecomeIdle;
      iVar5 = DAT_UnitsState.units[uVar9].animationFrame;
      if (iVar5 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber = 400;
        DAT_UnitHasBecomeIdle = 1;
        iVar6 = 1;
      }
      else {
        DAT_UnitsState.units[uVar9].gfxNumber = iVar5 + 0x180;
      }
      iVar5 = SetStateToFreetimeWalking(uVar9,iVar6,0);
      if (iVar5 != 0) {
        return;
      }
      if (iVar6 == 0) {
        return;
      }
      sVar4 = DAT_UnitsState.units[uVar9].substate;
      if (sVar4 == 0x66) {
        DAT_UnitsState.units[uVar9].substate = 0x67;
      }
      else if (sVar4 == 0x67) {
        DAT_UnitsState.units[uVar9].substate = 0x68;
      }
      else {
        DAT_UnitsState.units[uVar9].substate = (-(ushort)(sVar4 != 0x68) & 0xfffd) + 0x69;
      }
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      iVar6 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_HOPS,1,(int)DAT_UnitsState.units[uVar9].owner);
      iVar5 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar6,1);
      if (iVar5 == 0) {
        return;
      }
LAB_005567de:
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar6;
      DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar6].uid;
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[iVar6].buildingEntryX,
                 (int)DAT_BuildingsState.buildings[iVar6].buildingEntryY,0);
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
      return;
    }
    if (UVar3 == 2) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar7 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      iVar5 = DAT_UnitsState.units[uVar9].targetUID;
      iVar8 = (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID;
      iVar6 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                        (&DAT_BuildingsState,iVar8,iVar5,RT_HOPS);
      if (0 < iVar6) {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,iVar8,iVar5,RT_HOPS,-1,0x10,1);
        uVar9 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 1;
        iVar5 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar9,1);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar5 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                     (int)DAT_UnitsState.units[uVar9].targetY_2,0);
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        return;
      }
      iVar5 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_HOPS,1,(int)DAT_UnitsState.units[uVar9].owner);
      iVar6 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar5,1);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar6 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar5;
        DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar5].uid;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[iVar5].buildingEntryX,
                   (int)DAT_BuildingsState.buildings[iVar5].buildingEntryY,0);
        return;
      }
      iVar5 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                        (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar5 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
      return;
    }
    if (UVar3 == 3) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x101;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar7 == FALSE) {
        return;
      }
      iVar5 = (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,iVar5,DAT_BuildingsState.buildings[iVar5].uid,RT_HOPS,1,0x10,1)
      ;
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar9].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType = 2;
      DAT_UnitsState.units[uVar9].cachedState = US_FIRE_WEAPONUnk;
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      return;
    }
    if (UVar3 == US_RELOAD_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        BVar7 = ConsiderTakingABreakUnk(uVar9);
        if (BVar7 != FALSE) {
          return;
        }
        BVar7 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                           (int)DAT_UnitsState.units[uVar9].targetY_2,0);
        uVar9 = DAT_CurrentUnitSlotID;
        if (BVar7 == FALSE) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
          DAT_UnitsState.units[uVar9].updateTickTracker = 0;
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
      BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar7 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
      return;
    }
    if (UVar3 == US_AIM_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
      iVar5 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                        (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1,
                         1);
      if (iVar5 == 0) {
        return;
      }
      iVar5 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,iVar5,DAT_BuildingsState.buildings[iVar5].uid,RT_ALE,1,0x10,1);
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_FIRE_WEAPONUnk;
      return;
    }
    if (UVar3 == US_FIRE_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x1e) {
        Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                  (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1,3);
        return;
      }
      iVar8 = (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
      iVar5 = DAT_BuildingsState.buildings[iVar8].uid;
      iVar6 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                        (&DAT_BuildingsState,iVar8,iVar5,RT_HOPS);
      if (0 < iVar6) {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,iVar8,iVar5,RT_HOPS,-1,0x10,1);
        Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,2);
        uVar9 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
        DAT_UnitsState.units[uVar9].state.generic = US_AIM_WEAPONUnk;
        return;
      }
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,iVar8,iVar5,RT_ALE,-1,0x10,1);
      Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                (&DAT_BuildingsState,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,0);
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar9].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
      DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType = 0xfe;
      DAT_UnitsState.units[uVar9].cachedState = US_LOOK_AROUNDUnk;
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      iVar5 = ComputeGoodsProduced(uVar9,1,TRUE);
      DAT_UnitsState.units[uVar9].resourceToDeposit = (short)iVar5;
      DAT_UnitsState.units[uVar9].field42_0x58 = 1;
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar9);
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      return;
    }
    if (UVar3 == US_LOOK_AROUNDUnk) {
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar9].updateTickTracker < 0xb) {
        return;
      }
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      iVar5 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                        (&DAT_BuildingsState,RT_ALE,1,(int)DAT_UnitsState.units[uVar9].owner);
      if ((iVar5 == 0) &&
         (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
          DAT_GameSynchronyState.currentPlayerSlotID)) {
        PlayStockpileIsFullWarning();
      }
      iVar6 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar5,1);
      if (iVar6 == 0) {
        return;
      }
      BVar7 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                         (int)DAT_BuildingsState.buildings[iVar5].buildingEntryX,
                         (int)DAT_BuildingsState.buildings[iVar5].buildingEntryY,0);
      uVar9 = DAT_CurrentUnitSlotID;
      if (BVar7 == FALSE) {
        return;
      }
      iVar6 = DAT_BuildingsState.buildings[iVar5].uid;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar5;
      DAT_UnitsState.units[uVar9].targetUID = iVar6;
      DAT_UnitsState.units[uVar9].state.generic = US_STAND_UPUnk;
      return;
    }
    if (UVar3 == US_STAND_UPUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar9].updateTickTracker < 5) {
        return;
      }
      BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar7 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      iVar5 = Map::Buildings::BuildingsState::canBuildingStoreTheAmount
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID,RT_ALE,0x10);
      if (iVar5 == 0) {
        iVar5 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                          (&DAT_BuildingsState,RT_ALE,1,
                           (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
        iVar6 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar5,1);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar6 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar5;
          DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar5].uid;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[iVar5].buildingEntryX,
                     (int)DAT_BuildingsState.buildings[iVar5].buildingEntryY,0);
          uVar9 = DAT_CurrentUnitSlotID;
        }
      }
      else {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_ALE,1,0x10,1);
        uVar9 = DAT_CurrentUnitSlotID;
        psVar2 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit;
        *psVar2 = *psVar2 + -1;
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                   (int)DAT_UnitsState.units[uVar9].y,FX_STOCK_ALE);
        uVar9 = DAT_CurrentUnitSlotID;
      }
      if (0 < DAT_UnitsState.units[uVar9].resourceToDeposit) {
        return;
      }
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      IncrementAndOptionalUpdateAVValueRelated(uVar9,TRUE);
      BVar7 = ConsiderHavingABreakNowUnk(uVar9,US_RELOAD_WEAPONUnk);
      if (BVar7 != FALSE) {
        return;
      }
      iVar6 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_HOPS,1,(int)DAT_UnitsState.units[uVar9].owner);
      iVar5 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar6,1);
      if (iVar5 == 0) {
        iVar5 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                          (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar5 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
          DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        return;
      }
      goto LAB_005567de;
    }
    if (UVar3 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      SetRestingForUnit(uVar9);
      return;
    }
    if (UVar3 == 0x6c) {
      DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      return;
    }
    if (UVar3 == US_JESTER_ROAM_TO) {
      pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 + DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
      }
      else if ('\x1f' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x1f;
      }
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x11) {
        return;
      }
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar9].state = (UnitStateUnion)DAT_UnitsState.units[uVar9].cachedState;
      if ('\0' < (char)DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType) {
        Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar9);
      }
      Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1,2);
      return;
    }
    if (UVar3 == US_DISAPPEAR) {
      pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 + 1;
      if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
      }
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (0x20 < DAT_UnitsState.units[uVar9].updateTickTracker) {
        DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
      }
      DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].idleTimerUnk =
           4000;
      return;
    }
    if (UVar3 == US_DEATH_01) {
      DAT_UnitsState.units[uVar9].facingDirection = 0;
      DAT_UnitsState.units[uVar9].animationSpeed = 2;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Frames_UnitDeath[DAT_UnitsState.units[uVar9].animationCycleNumber];
      DAT_UnitsState.units[uVar9].animationFrame = iVar5;
      if (iVar5 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber = 0x1a8;
        DAT_UnitHasBecomeIdle = 1;
        goto LAB_005571f9;
      }
      iVar5 = iVar5 + 400;
    }
    else {
      uVar11 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar9);
      if ((int)uVar11 == 0) {
        DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
        Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar9);
        return;
      }
      DAT_UnitsState.units[uVar9].facingDirection = 0;
      DAT_UnitsState.units[uVar9].animationSpeed = (int)((ulonglong)uVar11 >> 0x20);
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         ANIM_Frames_UnitDeath[DAT_UnitsState.units[uVar9].animationCycleNumber];
      DAT_UnitsState.units[uVar9].animationFrame = iVar5;
      if (iVar5 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber = 0x1c0;
        DAT_UnitHasBecomeIdle = 1;
        goto LAB_005571f9;
      }
      iVar5 = iVar5 + 0x1a8;
    }
    bVar10 = DAT_UnitHasBecomeIdle != 0;
    DAT_UnitsState.units[uVar9].gfxNumber = iVar5;
    if (bVar10) {
LAB_005571f9:
      DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      return;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdatePoleTurner @ 00557230 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdatePoleTurner(void)

{
  byte *pbVar1;
  short *psVar2;
  int *piVar3;
  UnitStateShort UVar4;
  short sVar5;
  ResourceTypeShort RVar6;
  int iVar7;
  BOOLEnum BVar8;
  uint uVar9;
  uint uVar10;
  int iVar11;
  bool bVar12;
  undefined6 uVar13;
  
  uVar9 = DAT_CurrentUnitSlotID;
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementSpeed = 2;
  }
  DAT_UnitsState.units[uVar9].field171_0x300 = 1;
  UVar4 = DAT_UnitsState.units[uVar9].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar9].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar9].goToRallyPoint == 0) {
        return;
      }
      DAT_UnitsState.units[uVar9].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar9].destinationNeeded = 2;
      DAT_UnitsState.units[uVar9].state.generic = US_RELOAD_WEAPONUnk;
      return;
    }
    pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
    *pbVar1 = *pbVar1 - 1;
    if (-1 < (char)*pbVar1) {
      return;
    }
    DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar9].isDisappearingUnk = 0;
    return;
  }
  if (UVar4 == US_IDLEUnk) {
    DAT_UnitsState.units[uVar9].animationSpeed = 2;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar9].field42_0x58 = 1;
    DAT_UnitsState.units[uVar9].resourceToDeposit = 0;
    DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
    sVar5 = DAT_UnitsState.units[uVar9].substate;
    iVar7 = DAT_UnitsState.units[uVar9].animationCycleNumber;
    if (sVar5 == 0x66) {
      iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field278_0x56fc[iVar7];
    }
    else if (sVar5 == 0x67) {
      iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field279_0x5748[iVar7];
    }
    else if (sVar5 == 0x68) {
      iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field280_0x577c[iVar7];
    }
    else {
      iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field281_0x57fc[iVar7];
    }
    DAT_UnitsState.units[uVar9].animationFrame = iVar7;
    iVar11 = DAT_UnitHasBecomeIdle;
    if (iVar7 < 1) {
      iVar11 = 1;
      DAT_UnitsState.units[uVar9].gfxNumber = 0x281;
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      DAT_UnitsState.units[uVar9].gfxNumber = iVar7 + 0x280;
    }
    DAT_UnitsState.units[uVar9].resourceToDeposit = 0;
    iVar7 = SetStateToFreetimeWalking(uVar9,iVar11,0);
    if (iVar7 != 0) {
      return;
    }
    if (iVar11 == 0) {
      return;
    }
    sVar5 = DAT_UnitsState.units[uVar9].substate;
    if (sVar5 == 0x66) {
      DAT_UnitsState.units[uVar9].substate = 0x67;
    }
    else if (sVar5 == 0x67) {
      DAT_UnitsState.units[uVar9].substate = 0x68;
    }
    else {
      DAT_UnitsState.units[uVar9].substate = (-(ushort)(sVar5 != 0x68) & 0xfffd) + 0x69;
    }
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar9].poleturner_spearOrPike =
         (DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
          producedItemType != RT_SPEAR) + '\x01';
    iVar7 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                      (&DAT_BuildingsState,RT_WOOD,1,(int)DAT_UnitsState.units[uVar9].owner);
    sVar5 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
    DAT_BuildingsState.buildings[sVar5].producedItemTypeNext =
         DAT_BuildingsState.buildings[sVar5].producedItemType;
    iVar11 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar7,1);
    if (iVar11 == 0) {
      return;
    }
  }
  else {
    if (UVar4 == 2) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar8 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      iVar7 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID,
                         DAT_UnitsState.units[uVar9].targetUID,RT_WOOD);
      if (0 < iVar7) {
        DAT_UnitsState.units[uVar9].resourceToDeposit = 1;
        iVar7 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar9,1);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar7 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
          BVar8 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                             (int)DAT_UnitsState.units[uVar9].targetY_2,0);
          uVar9 = DAT_CurrentUnitSlotID;
          if (BVar8 == FALSE) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
            DAT_UnitsState.units[uVar9].updateTickTracker = 0;
            return;
          }
          Map::Buildings::BuildingsState::addResourceToStockpile
                    (&DAT_BuildingsState,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                     DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_WOOD,-1,0x30,1);
          return;
        }
        goto LAB_005575b9;
      }
      sVar5 = DAT_UnitsState.units[uVar9].owner;
    }
    else {
      if (UVar4 == 3) {
        IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x181;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
        if (BVar8 == FALSE) {
          return;
        }
        iVar7 = (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,iVar7,DAT_BuildingsState.buildings[iVar7].uid,RT_WOOD,1,0x30,
                   1);
        uVar9 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        sVar5 = DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
        if ((int)(char)DAT_UnitsState.units[uVar9].poleturner_spearOrPike <=
            DAT_BuildingsState.buildings[sVar5].resourceWood) {
          RVar6 = DAT_BuildingsState.buildings[sVar5].producedItemType;
          DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
          DAT_UnitsState.units[uVar9].state.generic = US_JESTER_ROAM_TO;
          DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
          DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType = 2;
          DAT_UnitsState.units[uVar9].cachedState = US_FIRE_WEAPONUnk;
          DAT_UnitsState.units[uVar9].updateTickTracker = 0;
          DAT_BuildingsState.buildings[sVar5].producedItemTypeNext = RVar6;
          return;
        }
        DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
        return;
      }
      if (UVar4 == US_RELOAD_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
          BVar8 = ConsiderTakingABreakUnk(uVar9);
          if (BVar8 != FALSE) {
            return;
          }
          BVar8 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                             (int)DAT_UnitsState.units[uVar9].targetY_2,0);
          uVar9 = DAT_CurrentUnitSlotID;
          if (BVar8 != FALSE) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded =
                 DNE_DESTINATION_HAS_BEEN_SET;
          }
        }
        BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
        if (BVar8 == FALSE) {
          return;
        }
        DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
        return;
      }
      if (UVar4 == US_AIM_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
        DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
        iVar7 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                          (&DAT_BuildingsState,
                           (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1,1);
        if (iVar7 == 0) {
          return;
        }
        Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,0);
        uVar9 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar9].state.generic = US_JESTER_ROAM_TO;
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
        DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType = 0xfe;
        DAT_UnitsState.units[uVar9].cachedState = US_LOOK_AROUNDUnk;
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        iVar7 = ComputeGoodsProduced(uVar9,1,TRUE);
        DAT_UnitsState.units[uVar9].resourceToDeposit = (short)iVar7;
        DAT_UnitsState.units[uVar9].field42_0x58 = 1;
LAB_005578c9:
        Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar9);
        uVar9 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset = 0x101;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        return;
      }
      if (UVar4 == US_FIRE_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
        DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
        psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        iVar7 = (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
        if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x1e) {
          Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,iVar7,3)
          ;
          return;
        }
        iVar11 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                           (&DAT_BuildingsState,iVar7,DAT_BuildingsState.buildings[iVar7].uid,
                            RT_WOOD);
        if (0 < iVar11) {
          DAT_BuildingsState.buildings[iVar7].resourceWood = 0;
          Map::Buildings::BuildingsState::updateBuildingSignpostCounter(&DAT_BuildingsState,iVar7,2)
          ;
          uVar9 = DAT_CurrentUnitSlotID;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
          DAT_UnitsState.units[uVar9].state.generic = US_AIM_WEAPONUnk;
          return;
        }
        DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        goto LAB_005578c9;
      }
      if (UVar4 == US_LOOK_AROUNDUnk) {
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset =
             (-(uint)(DAT_BuildingsState.buildings
                      [DAT_UnitsState.units[uVar9].workplaceBuildingID_1].producedItemTypeNext !=
                     RT_SPEAR) & 0x80) + 0x81;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
        psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if (DAT_UnitsState.units[uVar9].updateTickTracker < 0xb) {
          return;
        }
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        uVar9 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                          (&DAT_BuildingsState,0,
                           (int)(short)DAT_BuildingsState.buildings
                                       [DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
                                       producedItemTypeNext,(int)DAT_UnitsState.units[uVar9].owner,
                           (int)DAT_UnitsState.units[uVar9].resourceToDeposit);
        if ((uVar9 == 0) &&
           (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
            DAT_GameSynchronyState.currentPlayerSlotID)) {
          PlayArmoryIsFullWarning();
        }
        iVar7 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,uVar9,1);
        if (iVar7 == 0) {
          return;
        }
        BVar8 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                           (int)DAT_BuildingsState.buildings[uVar9].buildingEntryX,
                           (int)DAT_BuildingsState.buildings[uVar9].buildingEntryY,0);
        uVar10 = DAT_CurrentUnitSlotID;
        if (BVar8 == FALSE) {
          return;
        }
        iVar7 = DAT_BuildingsState.buildings[uVar9].uid;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)uVar9;
        DAT_UnitsState.units[uVar10].targetUID = iVar7;
        DAT_UnitsState.units[uVar10].state.generic = US_STAND_UPUnk;
        return;
      }
      if (UVar4 != US_STAND_UPUnk) {
        if (UVar4 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
          DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
          SetRestingForUnit(uVar9);
          return;
        }
        if (UVar4 == 0x6c) {
          DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
          return;
        }
        if (UVar4 == US_JESTER_ROAM_TO) {
          pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
          *pbVar1 = *pbVar1 + DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType;
          if ((char)*pbVar1 < '\0') {
            DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
          }
          else if ('\x1f' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
            DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x1f;
          }
          psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
          *psVar2 = *psVar2 + 1;
          if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x11) {
            return;
          }
          DAT_UnitsState.units[uVar9].updateTickTracker = 0;
          DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
          DAT_UnitsState.units[uVar9].state =
               (UnitStateUnion)DAT_UnitsState.units[uVar9].cachedState;
          if ('\0' < (char)DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType) {
            Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar9);
          }
          Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                    (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1,2);
          return;
        }
        if (UVar4 == US_DEATH_01) {
          DAT_UnitsState.units[uVar9].facingDirection = 0;
          DAT_UnitsState.units[uVar9].animationSpeed = 2;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                             field6_0x6d4[DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar7;
          if (iVar7 < 1) {
            DAT_UnitsState.units[uVar9].gfxNumber = 0x2c0;
            DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar7 = iVar7 + 0x2a8;
        }
        else if (UVar4 == US_DEATH_03) {
          DAT_UnitsState.units[uVar9].facingDirection = 0;
          DAT_UnitsState.units[uVar9].animationSpeed = 2;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                             field6_0x6d4[DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar7;
          if (iVar7 < 1) {
            DAT_UnitsState.units[uVar9].gfxNumber = 0x2a8;
            DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar7 = iVar7 + 0x290;
        }
        else {
          uVar13 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar9);
          if ((int)uVar13 == 0) {
            if ((short)((uint6)uVar13 >> 0x20) != 0x6e) {
              DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
              Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar9);
              return;
            }
            pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
            *pbVar1 = *pbVar1 + 1;
            if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
              DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
            }
            psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
            *psVar2 = *psVar2 + 1;
            if (0x20 < DAT_UnitsState.units[uVar9].updateTickTracker) {
              DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            }
            DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
            idleTimerUnk = 4000;
            return;
          }
          DAT_UnitsState.units[uVar9].facingDirection = 0;
          DAT_UnitsState.units[uVar9].animationSpeed = 2;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                             field6_0x6d4[DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar7;
          if (iVar7 < 1) {
            DAT_UnitsState.units[uVar9].gfxNumber = 0x2d8;
            DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar7 = iVar7 + 0x2c0;
        }
        bVar12 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar9].gfxNumber = iVar7;
        if (bVar12) {
          return;
        }
        DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
        return;
      }
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset =
           (-(uint)(DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
                    producedItemTypeNext != RT_SPEAR) & 0x80) + 0x81;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar9].updateTickTracker < 5) {
        return;
      }
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar8 == FALSE) {
        return;
      }
      if (DAT_UnitsState.units[uVar9].resourceToDeposit != 0) {
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        uVar9 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                          (&DAT_BuildingsState,
                           (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID,
                           (int)(short)DAT_BuildingsState.buildings
                                       [DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
                                       producedItemTypeNext,(int)DAT_UnitsState.units[uVar9].owner,1
                          );
        if (uVar9 == 0) {
          uVar10 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                             (&DAT_BuildingsState,0,
                              (int)(short)DAT_BuildingsState.buildings
                                          [DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                                           workplaceBuildingID_1].producedItemTypeNext,
                              (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner,
                              (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit);
          iVar7 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,uVar10,1)
          ;
          uVar9 = DAT_CurrentUnitSlotID;
          if (iVar7 == 0) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
          }
          else {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)uVar10
            ;
            DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[uVar10].uid;
            BVar8 = Map::Units::UnitsState::setDestinationForUnit
                              (&DAT_UnitsState,uVar9,
                               (int)DAT_BuildingsState.buildings[uVar10].buildingEntryX,
                               (int)DAT_BuildingsState.buildings[uVar10].buildingEntryY,0);
            uVar9 = DAT_CurrentUnitSlotID;
            if (BVar8 == FALSE) {
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
            }
          }
        }
        else {
          Map::Buildings::BuildingsState::addResourceToStockpile
                    (&DAT_BuildingsState,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                     DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,
                     (int)(short)DAT_BuildingsState.buildings
                                 [DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1]
                                 .producedItemTypeNext,1,0x32,1);
          uVar9 = DAT_CurrentUnitSlotID;
          piVar3 = DAT_GameSynchronyState.finalResults.finalWeaponsProduced +
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
          *piVar3 = *piVar3 + 1;
          psVar2 = &DAT_UnitsState.units[uVar9].resourceToDeposit;
          *psVar2 = *psVar2 + -1;
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                     (int)DAT_UnitsState.units[uVar9].y,FX_STOCK_WEAPON);
          uVar9 = DAT_CurrentUnitSlotID;
        }
      }
      if (0 < DAT_UnitsState.units[uVar9].resourceToDeposit) {
        return;
      }
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      IncrementAndOptionalUpdateAVValueRelated(uVar9,TRUE);
      BVar8 = ConsiderHavingABreakNowUnk(uVar9,US_RELOAD_WEAPONUnk);
      if (BVar8 != FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar9].poleturner_spearOrPike =
           (DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
            producedItemType != RT_SPEAR) + '\x01';
      sVar5 = DAT_UnitsState.units[uVar9].owner;
    }
    iVar7 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                      (&DAT_BuildingsState,RT_WOOD,1,(int)sVar5);
    iVar11 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar7,1);
    if (iVar11 == 0) {
      iVar7 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget
                        (&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar7 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
LAB_005575b9:
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
      return;
    }
  }
  uVar9 = DAT_CurrentUnitSlotID;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar7;
  DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar7].uid;
  BVar8 = Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[iVar7].buildingEntryX,
                     (int)DAT_BuildingsState.buildings[iVar7].buildingEntryY,0);
  if (BVar8 == FALSE) {
    return;
  }
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
  return;
}


// ================= _HoldStrong::Global::UpdateBlacksmith @ 00557f70 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBlacksmith(void)

{
  byte *pbVar1;
  short *psVar2;
  int *piVar3;
  UnitStateShort UVar4;
  short sVar5;
  int iVar6;
  int iVar7;
  BOOLEnum BVar8;
  uint uVar9;
  uint uVar10;
  int buildingID;
  bool bVar11;
  undefined8 uVar12;
  
  uVar9 = DAT_CurrentUnitSlotID;
  bVar11 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].calculatedOwnerPlayerIndex = 0;
  if (bVar11) {
    DAT_UnitsState.units[uVar9].movementSpeed = 2;
  }
  DAT_UnitsState.units[uVar9].field171_0x300 = 9;
  UVar4 = DAT_UnitsState.units[uVar9].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar9].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar9].goToRallyPoint == 0) {
        return;
      }
      DAT_UnitsState.units[uVar9].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar9].destinationNeeded = 2;
      DAT_UnitsState.units[uVar9].state.generic = US_RELOAD_WEAPONUnk;
      return;
    }
    pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
    *pbVar1 = *pbVar1 - 1;
    if (-1 < (char)*pbVar1) {
      return;
    }
    DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar9].isDisappearingUnk = 0;
    return;
  }
  if (UVar4 == US_IDLEUnk) {
    DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
    DAT_UnitsState.units[uVar9].resourceToDeposit = 0;
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    iVar6 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                      (&DAT_BuildingsState,RT_IRON,1,(int)DAT_UnitsState.units[uVar9].owner);
    sVar5 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
    DAT_BuildingsState.buildings[sVar5].producedItemTypeNext =
         DAT_BuildingsState.buildings[sVar5].producedItemType;
    iVar7 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar6,1);
    uVar9 = DAT_CurrentUnitSlotID;
    if (iVar7 == 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk|US_IDLEUnk;
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar6;
    DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar6].uid;
    BVar8 = Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[iVar6].buildingEntryX
                       ,(int)DAT_BuildingsState.buildings[iVar6].buildingEntryY,0);
    if (BVar8 == FALSE) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk|US_IDLEUnk;
      return;
    }
  }
  else {
    if (UVar4 == 2) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar8 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      iVar6 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID,
                         DAT_UnitsState.units[uVar9].targetUID,RT_IRON);
      if (0 < iVar6) {
        DAT_UnitsState.units[uVar9].resourceToDeposit = 1;
        iVar6 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar9,1);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar6 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
          BVar8 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                             (int)DAT_UnitsState.units[uVar9].targetY_2,0);
          uVar9 = DAT_CurrentUnitSlotID;
          if (BVar8 != FALSE) {
            Map::Buildings::BuildingsState::addResourceToStockpile
                      (&DAT_BuildingsState,
                       (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID
                       ,DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_IRON,-1,0x30,1);
            return;
          }
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
          DAT_UnitsState.units[uVar9].updateTickTracker = 0;
          return;
        }
        goto LAB_00558252;
      }
      iVar6 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_IRON,1,(int)DAT_UnitsState.units[uVar9].owner);
      iVar7 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar6,1);
      uVar9 = DAT_CurrentUnitSlotID;
    }
    else {
      if (UVar4 == 3) {
        IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x181;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
        if (BVar8 == FALSE) {
          return;
        }
        sVar5 = DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
        DAT_BuildingsState.buildings[sVar5].producedItemTypeNext =
             DAT_BuildingsState.buildings[sVar5].producedItemType;
        DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar9].state.generic = US_FIRE_WEAPONUnk;
        iVar6 = (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,iVar6,DAT_BuildingsState.buildings[iVar6].uid,RT_IRON,1,0x30,
                   1);
        uVar9 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar9);
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        return;
      }
      if (UVar4 == US_RELOAD_WEAPONUnk) {
                    /* Going to workplace */
        IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
          BVar8 = ConsiderTakingABreakUnk(uVar9);
          if (BVar8 != FALSE) {
            return;
          }
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                     (int)DAT_UnitsState.units[uVar9].targetY_2,0);
          uVar9 = DAT_CurrentUnitSlotID;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded =
               DNE_DESTINATION_HAS_BEEN_SET;
        }
        BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
        if (BVar8 == FALSE) {
          return;
        }
        DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
                    /* state = 1 */
        DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
        return;
      }
      if (UVar4 == US_AIM_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
        DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
        iVar6 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                          (&DAT_BuildingsState,
                           (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1,1);
        if (iVar6 == 0) {
          return;
        }
        Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,0);
        Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,DAT_CurrentUnitSlotID);
        uVar9 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
        DAT_UnitsState.units[uVar9].state.generic = US_LOOK_AROUNDUnk;
        iVar6 = ComputeGoodsProduced(uVar9,1,TRUE);
        DAT_UnitsState.units[uVar9].resourceToDeposit = (short)iVar6;
        DAT_UnitsState.units[uVar9].field42_0x58 = 1;
        return;
      }
      if (UVar4 == US_FIRE_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
        DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
        psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x1e) {
          Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                    (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1,3);
          return;
        }
        buildingID = (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
        iVar6 = DAT_BuildingsState.buildings[buildingID].uid;
        iVar7 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                          (&DAT_BuildingsState,buildingID,iVar6,RT_IRON);
        if (iVar7 < 1) {
          Map::Buildings::BuildingsState::addResourceToStockpile
                    (&DAT_BuildingsState,buildingID,iVar6,
                     (int)(short)DAT_BuildingsState.buildings[buildingID].producedItemTypeNext,-1,
                     0x30,1);
          Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                    (&DAT_BuildingsState,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,0);
          Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,DAT_CurrentUnitSlotID);
          uVar9 = DAT_CurrentUnitSlotID;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
          DAT_UnitsState.units[uVar9].state.generic = US_LOOK_AROUNDUnk;
          iVar6 = ComputeGoodsProduced(uVar9,1,TRUE);
          DAT_UnitsState.units[uVar9].resourceToDeposit = (short)iVar6;
          DAT_UnitsState.units[uVar9].field42_0x58 = 1;
          return;
        }
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,buildingID,iVar6,RT_IRON,-1,0x30,1);
        Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,2);
        uVar9 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
        DAT_UnitsState.units[uVar9].state.generic = US_AIM_WEAPONUnk;
        return;
      }
      if (UVar4 == US_LOOK_AROUNDUnk) {
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset =
             (-(uint)(DAT_BuildingsState.buildings
                      [DAT_UnitsState.units[uVar9].workplaceBuildingID_1].producedItemTypeNext !=
                     RT_SWORD) & 0x80) + 0x81;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
        psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
        *psVar2 = *psVar2 + 1;
        if (DAT_UnitsState.units[uVar9].updateTickTracker < 0xb) {
          return;
        }
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        uVar9 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                          (&DAT_BuildingsState,0,
                           (int)(short)DAT_BuildingsState.buildings
                                       [DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
                                       producedItemTypeNext,(int)DAT_UnitsState.units[uVar9].owner,
                           (int)DAT_UnitsState.units[uVar9].resourceToDeposit);
        if ((uVar9 == 0) &&
           (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
            DAT_GameSynchronyState.currentPlayerSlotID)) {
          PlayArmoryIsFullWarning();
        }
        iVar6 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,uVar9,1);
        if (iVar6 == 0) {
          return;
        }
        BVar8 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                           (int)DAT_BuildingsState.buildings[uVar9].buildingEntryX,
                           (int)DAT_BuildingsState.buildings[uVar9].buildingEntryY,0);
        uVar10 = DAT_CurrentUnitSlotID;
        if (BVar8 == FALSE) {
          return;
        }
        iVar6 = DAT_BuildingsState.buildings[uVar9].uid;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)uVar9;
        DAT_UnitsState.units[uVar10].targetUID = iVar6;
        DAT_UnitsState.units[uVar10].state.generic = US_STAND_UPUnk;
        return;
      }
      if (UVar4 != US_STAND_UPUnk) {
        if (UVar4 == (US_STAND_UPUnk|US_IDLEUnk)) {
          DAT_UnitsState.units[uVar9].animationSpeed = 4;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          if (DAT_UnitsState.units[uVar9].substate == 0) {
            DAT_UnitsState.units[uVar9].animationFrame =
                 (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field217_0x40b4[DAT_UnitsState.units[uVar9].animationCycleNumber];
          }
          else {
            DAT_UnitsState.units[uVar9].animationFrame =
                 (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field218_0x4144[DAT_UnitsState.units[uVar9].animationCycleNumber];
          }
          iVar7 = DAT_UnitHasBecomeIdle;
          iVar6 = DAT_UnitsState.units[uVar9].animationFrame;
          if (iVar6 < 1) {
            DAT_UnitsState.units[uVar9].gfxNumber = 0x2b0;
            DAT_UnitHasBecomeIdle = 1;
            iVar7 = 1;
          }
          else {
            DAT_UnitsState.units[uVar9].gfxNumber = iVar6 + 0x2a0;
          }
          iVar6 = SetStateToFreetimeWalking(uVar9,iVar7,2);
          if (iVar6 != 0) {
            return;
          }
          if (iVar7 == 0) {
            return;
          }
          psVar2 = &DAT_UnitsState.units[uVar9].substate;
          *psVar2 = *psVar2 + 1;
          if (1 < DAT_UnitsState.units[uVar9].substate) {
            DAT_UnitsState.units[uVar9].substate = 0;
          }
          DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
          DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
          return;
        }
        if (UVar4 == US_MELEE_ATTACK) {
          DAT_UnitsState.units[uVar9].animationSpeed = 3;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          iVar6 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                             field219_0x419c[DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar6;
          if (iVar6 < 1) {
            DAT_UnitsState.units[uVar9].gfxNumber =
                 DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0x241;
            DAT_UnitHasBecomeIdle = 1;
          }
          else {
            bVar11 = DAT_UnitHasBecomeIdle == 0;
            DAT_UnitsState.units[uVar9].gfxNumber =
                 DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0x239 +
                 iVar6 * 8;
            if (bVar11) {
              return;
            }
          }
          DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
          Map::Units::UnitsState::resumeMovementIfNoAttackTarget(&DAT_UnitsState,uVar9);
          return;
        }
        if (UVar4 != (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
          if (UVar4 == 0x6c) {
            DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
            DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
            DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
            return;
          }
          if (UVar4 == US_DISAPPEAR) {
            pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
            *pbVar1 = *pbVar1 + 1;
            if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
              DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
            }
            psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
            *psVar2 = *psVar2 + 1;
            if (0x20 < DAT_UnitsState.units[uVar9].updateTickTracker) {
              DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            }
            DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
            idleTimerUnk = 4000;
            return;
          }
          if (UVar4 == US_DEATH_01) {
            DAT_UnitsState.units[uVar9].facingDirection = 0;
            DAT_UnitsState.units[uVar9].animationSpeed = 2;
            DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
            iVar6 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                               ANIM_Frames_UnitDeath
                               [DAT_UnitsState.units[uVar9].animationCycleNumber];
            DAT_UnitsState.units[uVar9].animationFrame = iVar6;
            if (iVar6 < 1) {
              DAT_UnitsState.units[uVar9].gfxNumber = 0x228;
              DAT_UnitHasBecomeIdle = 1;
              DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
              DAT_UnitsState.units[uVar9].updateTickTracker = 0;
              return;
            }
            iVar6 = iVar6 + 0x210;
          }
          else {
            if (UVar4 != US_DEATH_03) {
              uVar12 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar9);
              if ((int)uVar12 == 0) {
                DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
                Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar9);
                return;
              }
              DAT_UnitsState.units[uVar9].facingDirection = 0;
              DAT_UnitsState.units[uVar9].animationSpeed = (int)((ulonglong)uVar12 >> 0x20);
              DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
              iVar6 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                                 ANIM_Frames_UnitDeath
                                 [DAT_UnitsState.units[uVar9].animationCycleNumber];
              DAT_UnitsState.units[uVar9].animationFrame = iVar6;
              if (iVar6 < 1) {
                DAT_UnitsState.units[uVar9].gfxNumber = 0x2c8;
                DAT_UnitHasBecomeIdle = 1;
              }
              else {
                bVar11 = DAT_UnitHasBecomeIdle == 0;
                DAT_UnitsState.units[uVar9].gfxNumber = iVar6 + 0x2b0;
                if (bVar11) {
                  return;
                }
              }
              DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
              DAT_UnitsState.units[uVar9].updateTickTracker = 0;
              return;
            }
            DAT_UnitsState.units[uVar9].facingDirection = 0;
            DAT_UnitsState.units[uVar9].animationSpeed = 2;
            DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
            iVar6 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                               ANIM_Frames_UnitDeath
                               [DAT_UnitsState.units[uVar9].animationCycleNumber];
            DAT_UnitsState.units[uVar9].animationFrame = iVar6;
            if (iVar6 < 1) {
              DAT_UnitsState.units[uVar9].gfxNumber = 0x240;
              DAT_UnitHasBecomeIdle = 1;
              DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
              DAT_UnitsState.units[uVar9].updateTickTracker = 0;
              return;
            }
            iVar6 = iVar6 + 0x228;
          }
          bVar11 = DAT_UnitHasBecomeIdle == 0;
          DAT_UnitsState.units[uVar9].gfxNumber = iVar6;
          if (bVar11) {
            return;
          }
          DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
          DAT_UnitsState.units[uVar9].updateTickTracker = 0;
          return;
        }
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        SetRestingForUnit(uVar9);
        return;
      }
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset =
           (-(uint)(DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
                    producedItemTypeNext != RT_SWORD) & 0x80) + 0x81;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar9].updateTickTracker < 5) {
        return;
      }
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar8 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      uVar9 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID,
                         (int)(short)DAT_BuildingsState.buildings
                                     [DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
                                     producedItemTypeNext,(int)DAT_UnitsState.units[uVar9].owner,1);
      if (uVar9 == 0) {
        uVar10 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                           (&DAT_BuildingsState,0,
                            (int)(short)DAT_BuildingsState.buildings
                                        [DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                                         workplaceBuildingID_1].producedItemTypeNext,
                            (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner,
                            (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit);
        iVar6 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,uVar10,1);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar6 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)uVar10;
          DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[uVar10].uid;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[uVar10].buildingEntryX,
                     (int)DAT_BuildingsState.buildings[uVar10].buildingEntryY,0);
          uVar9 = DAT_CurrentUnitSlotID;
        }
      }
      else {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,
                   (int)(short)DAT_BuildingsState.buildings
                               [DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1].
                               producedItemTypeNext,1,0x32,1);
        uVar9 = DAT_CurrentUnitSlotID;
        piVar3 = DAT_GameSynchronyState.finalResults.finalWeaponsProduced +
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
        *piVar3 = *piVar3 + 1;
        psVar2 = &DAT_UnitsState.units[uVar9].resourceToDeposit;
        *psVar2 = *psVar2 + -1;
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                   (int)DAT_UnitsState.units[uVar9].y,FX_STOCK_WEAPON);
        uVar9 = DAT_CurrentUnitSlotID;
      }
      if (0 < DAT_UnitsState.units[uVar9].resourceToDeposit) {
        return;
      }
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      IncrementAndOptionalUpdateAVValueRelated(uVar9,TRUE);
      BVar8 = ConsiderHavingABreakNowUnk(uVar9,US_RELOAD_WEAPONUnk);
      if (BVar8 != FALSE) {
        return;
      }
      iVar6 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_IRON,1,(int)DAT_UnitsState.units[uVar9].owner);
      iVar7 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar6,1);
      uVar9 = DAT_CurrentUnitSlotID;
    }
    DAT_CurrentUnitSlotID = uVar9;
    if (iVar7 == 0) {
      iVar6 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar9,1);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar6 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
LAB_00558252:
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
      return;
    }
    DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID = (short)iVar6;
    DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar6].uid;
    Map::Units::UnitsState::setDestinationForUnit
              (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[iVar6].buildingEntryX,
               (int)DAT_BuildingsState.buildings[iVar6].buildingEntryY,0);
  }
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
  return;
}


// ================= _HoldStrong::Global::UpdateArmorer @ 00558cb0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateArmorer(void)

{
  byte *pbVar1;
  int *piVar2;
  short *psVar3;
  UnitStateShort UVar4;
  int iVar5;
  int iVar6;
  BOOLEnum BVar7;
  uint uVar8;
  uint uVar9;
  int buildingID;
  bool bVar10;
  undefined6 uVar11;
  
  uVar8 = DAT_CurrentUnitSlotID;
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementSpeed = 2;
  }
  DAT_UnitsState.units[uVar8].field171_0x300 = 9;
  UVar4 = DAT_UnitsState.units[uVar8].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar8].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar8].goToRallyPoint == 0) {
        return;
      }
      DAT_UnitsState.units[uVar8].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar8].destinationNeeded = 2;
      DAT_UnitsState.units[uVar8].state.generic = US_RELOAD_WEAPONUnk;
      return;
    }
    pbVar1 = &DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown;
    *pbVar1 = *pbVar1 - 1;
    if (-1 < (char)*pbVar1) {
      return;
    }
    DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar8].isDisappearingUnk = 0;
    return;
  }
  if (UVar4 == US_IDLEUnk) {
    DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar8].field134_0x2ac = 1;
    DAT_UnitsState.units[uVar8].resourceToDeposit = 0;
    piVar2 = &DAT_UnitsState.units[uVar8].animationCycleNumber;
    *piVar2 = *piVar2 + 1;
    if (DAT_UnitsState.units[uVar8].animationCycleNumber < 0x14) {
      return;
    }
    DAT_UnitsState.units[uVar8].animationCycleNumber = 0;
    iVar5 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                      (&DAT_BuildingsState,RT_IRON,1,(int)DAT_UnitsState.units[uVar8].owner);
    iVar6 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar5,1);
    uVar8 = DAT_CurrentUnitSlotID;
    if (iVar6 == 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk|US_IDLEUnk;
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar5;
    DAT_UnitsState.units[uVar8].targetUID = DAT_BuildingsState.buildings[iVar5].uid;
    BVar7 = Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,uVar8,(int)DAT_BuildingsState.buildings[iVar5].buildingEntryX
                       ,(int)DAT_BuildingsState.buildings[iVar5].buildingEntryY,0);
    if (BVar7 == FALSE) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk|US_IDLEUnk;
      return;
    }
  }
  else {
    if (UVar4 == 2) {
      IncrementAndOptionalUpdateAVValueRelated(uVar8,FALSE);
      DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
      BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar8);
      if (BVar7 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar8].animationCycleNumber = 0;
      iVar5 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar8].targetID_OR_targetBuildingID,
                         DAT_UnitsState.units[uVar8].targetUID,RT_IRON);
      if (0 < iVar5) {
        DAT_UnitsState.units[uVar8].resourceToDeposit = 1;
        iVar5 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar8,1);
        uVar8 = DAT_CurrentUnitSlotID;
        if (iVar5 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
          BVar7 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar8,(int)DAT_UnitsState.units[uVar8].targetX_2,
                             (int)DAT_UnitsState.units[uVar8].targetY_2,0);
          uVar8 = DAT_CurrentUnitSlotID;
          if (BVar7 != FALSE) {
            Map::Buildings::BuildingsState::addResourceToStockpile
                      (&DAT_BuildingsState,
                       (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID
                       ,DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_IRON,-1,0x30,1);
            return;
          }
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
          DAT_UnitsState.units[uVar8].updateTickTracker = 0;
          return;
        }
        goto LAB_00558f8a;
      }
      iVar5 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_IRON,1,(int)DAT_UnitsState.units[uVar8].owner);
      iVar6 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar5,1);
      uVar8 = DAT_CurrentUnitSlotID;
    }
    else {
      if (UVar4 == 3) {
        IncrementAndOptionalUpdateAVValueRelated(uVar8,FALSE);
        DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 0x101;
        DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
        BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar8);
        if (BVar7 == FALSE) {
          return;
        }
        DAT_UnitsState.units[uVar8].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar8].state.generic = US_JESTER_ROAM_TO;
        DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar8].engineerManningSiegeStateRef_checkType = 2;
        DAT_UnitsState.units[uVar8].cachedState = US_FIRE_WEAPONUnk;
        iVar5 = (int)DAT_UnitsState.units[uVar8].workplaceBuildingID_1;
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,iVar5,DAT_BuildingsState.buildings[iVar5].uid,RT_IRON,1,0x30,
                   1);
        uVar8 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        DAT_UnitsState.units[uVar8].updateTickTracker = 0;
        return;
      }
      if (UVar4 == US_RELOAD_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar8,FALSE);
        DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
        if (DAT_UnitsState.units[uVar8].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
          BVar7 = ConsiderTakingABreakUnk(uVar8);
          if (BVar7 != FALSE) {
            return;
          }
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar8,(int)DAT_UnitsState.units[uVar8].targetX_2,
                     (int)DAT_UnitsState.units[uVar8].targetY_2,0);
          uVar8 = DAT_CurrentUnitSlotID;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded =
               DNE_DESTINATION_HAS_BEEN_SET;
        }
        BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar8);
        if (BVar7 == FALSE) {
          return;
        }
        DAT_UnitsState.units[uVar8].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar8].state.generic = US_IDLEUnk;
        return;
      }
      if (UVar4 == US_AIM_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar8,FALSE);
        DAT_UnitsState.units[uVar8].field134_0x2ac = 1;
        iVar5 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                          (&DAT_BuildingsState,
                           (int)DAT_UnitsState.units[uVar8].workplaceBuildingID_1,1);
        if (iVar5 == 0) {
          return;
        }
        iVar5 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,iVar5,DAT_BuildingsState.buildings[iVar5].uid,RT_IRONARMOR,1,
                   0x30,1);
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_FIRE_WEAPONUnk;
        return;
      }
      if (UVar4 == US_FIRE_WEAPONUnk) {
        IncrementAndOptionalUpdateAVValueRelated(uVar8,FALSE);
        DAT_UnitsState.units[uVar8].field134_0x2ac = 1;
        psVar3 = &DAT_UnitsState.units[uVar8].updateTickTracker;
        *psVar3 = *psVar3 + 1;
        if (0x1d < DAT_UnitsState.units[uVar8].updateTickTracker) {
          buildingID = (int)DAT_UnitsState.units[uVar8].workplaceBuildingID_1;
          iVar5 = DAT_BuildingsState.buildings[buildingID].uid;
          iVar6 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                            (&DAT_BuildingsState,buildingID,iVar5,RT_IRON);
          if (iVar6 < 1) {
            Map::Buildings::BuildingsState::addResourceToStockpile
                      (&DAT_BuildingsState,buildingID,iVar5,RT_IRONARMOR,-1,0x30,1);
            Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                      (&DAT_BuildingsState,
                       (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,0);
            uVar8 = DAT_CurrentUnitSlotID;
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
            DAT_UnitsState.units[uVar8].state.generic = US_JESTER_ROAM_TO;
            DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0x20;
            DAT_UnitsState.units[uVar8].engineerManningSiegeStateRef_checkType = 0xfe;
            DAT_UnitsState.units[uVar8].cachedState = US_LOOK_AROUNDUnk;
            DAT_UnitsState.units[uVar8].updateTickTracker = 0;
            iVar5 = ComputeGoodsProduced(uVar8,1,TRUE);
            DAT_UnitsState.units[uVar8].resourceToDeposit = (short)iVar5;
            DAT_UnitsState.units[uVar8].field42_0x58 = 1;
            Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar8);
            uVar8 = DAT_CurrentUnitSlotID;
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset = 0x81;
            DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
            return;
          }
          Map::Buildings::BuildingsState::addResourceToStockpile
                    (&DAT_BuildingsState,buildingID,iVar5,RT_IRON,-1,0x30,1);
          Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                    (&DAT_BuildingsState,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,2);
          uVar8 = DAT_CurrentUnitSlotID;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
          DAT_UnitsState.units[uVar8].state.generic = US_AIM_WEAPONUnk;
          return;
        }
        iVar5 = 3;
LAB_00559773:
        Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                  (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar8].workplaceBuildingID_1,iVar5)
        ;
        return;
      }
      if (UVar4 == US_LOOK_AROUNDUnk) {
        DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 0x81;
        DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
        DAT_UnitsState.units[uVar8].field134_0x2ac = 1;
        psVar3 = &DAT_UnitsState.units[uVar8].updateTickTracker;
        *psVar3 = *psVar3 + 1;
        if (DAT_UnitsState.units[uVar8].updateTickTracker < 0xb) {
          return;
        }
        DAT_UnitsState.units[uVar8].updateTickTracker = 0;
        uVar8 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                          (&DAT_BuildingsState,0,0x18,(int)DAT_UnitsState.units[uVar8].owner,
                           (int)DAT_UnitsState.units[uVar8].resourceToDeposit);
        if ((uVar8 == 0) &&
           (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
            DAT_GameSynchronyState.currentPlayerSlotID)) {
          PlayArmoryIsFullWarning();
        }
        iVar5 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,uVar8,1);
        if (iVar5 == 0) {
          return;
        }
        BVar7 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                           (int)DAT_BuildingsState.buildings[uVar8].buildingEntryX,
                           (int)DAT_BuildingsState.buildings[uVar8].buildingEntryY,0);
        uVar9 = DAT_CurrentUnitSlotID;
        if (BVar7 == FALSE) {
          return;
        }
        iVar5 = DAT_BuildingsState.buildings[uVar8].uid;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)uVar8;
        DAT_UnitsState.units[uVar9].targetUID = iVar5;
        DAT_UnitsState.units[uVar9].state.generic = US_STAND_UPUnk;
        return;
      }
      if (UVar4 != US_STAND_UPUnk) {
        if (UVar4 == (US_STAND_UPUnk|US_IDLEUnk)) {
          DAT_UnitsState.units[uVar8].animationSpeed = 2;
          DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0;
          DAT_UnitsState.units[uVar8].field42_0x58 = 1;
          DAT_UnitsState.units[uVar8].field134_0x2ac = 1;
          if (DAT_UnitsState.units[uVar8].substate == 0) {
            DAT_UnitsState.units[uVar8].animationFrame =
                 (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field276_0x55c4[DAT_UnitsState.units[uVar8].animationCycleNumber];
          }
          else {
            DAT_UnitsState.units[uVar8].animationFrame =
                 (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field277_0x5674[DAT_UnitsState.units[uVar8].animationCycleNumber];
          }
          iVar6 = DAT_UnitHasBecomeIdle;
          iVar5 = DAT_UnitsState.units[uVar8].animationFrame;
          if (iVar5 < 1) {
            DAT_UnitsState.units[uVar8].gfxNumber = 0x181;
            DAT_UnitHasBecomeIdle = 1;
            iVar6 = 1;
          }
          else {
            DAT_UnitsState.units[uVar8].gfxNumber = iVar5 + 0x180;
          }
          iVar5 = SetStateToFreetimeWalking(uVar8,iVar6,0);
          if (iVar5 != 0) {
            return;
          }
          if (iVar6 == 0) {
            return;
          }
          psVar3 = &DAT_UnitsState.units[uVar8].substate;
          *psVar3 = *psVar3 + 1;
          if (1 < DAT_UnitsState.units[uVar8].substate) {
            DAT_UnitsState.units[uVar8].substate = 0;
          }
          DAT_UnitsState.units[uVar8].animationCycleNumber = 0;
          DAT_UnitsState.units[uVar8].state.generic = US_IDLEUnk;
          return;
        }
        if (UVar4 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
          DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 1;
          DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
          SetRestingForUnit(uVar8);
          return;
        }
        if (UVar4 == 0x6c) {
          DAT_UnitsState.units[uVar8].stateBasedSpeed = 0;
          DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0;
          DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 1;
          return;
        }
        if (UVar4 != US_JESTER_ROAM_TO) {
          if (UVar4 == US_DEATH_01) {
            DAT_UnitsState.units[uVar8].facingDirection = 0;
            DAT_UnitsState.units[uVar8].animationSpeed = 2;
            DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0;
            iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                               field6_0x6d4[DAT_UnitsState.units[uVar8].animationCycleNumber];
            DAT_UnitsState.units[uVar8].animationFrame = iVar5;
            if (iVar5 < 1) {
              DAT_UnitHasBecomeIdle = 1;
              DAT_UnitsState.units[uVar8].gfxNumber = 0x1a8;
              DAT_UnitsState.units[uVar8].logicalState = ULS_REMOVE;
              return;
            }
            iVar5 = iVar5 + 400;
          }
          else {
            uVar11 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar8);
            if ((int)uVar11 == 0) {
              if ((short)((uint6)uVar11 >> 0x20) != 0x6e) {
                DAT_UnitsState.units[uVar8].state.generic = US_IDLEUnk;
                Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar8);
                return;
              }
              pbVar1 = &DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown;
              *pbVar1 = *pbVar1 + 1;
              if (' ' < (char)DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown) {
                DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0x20;
              }
              psVar3 = &DAT_UnitsState.units[uVar8].updateTickTracker;
              *psVar3 = *psVar3 + 1;
              if (0x20 < DAT_UnitsState.units[uVar8].updateTickTracker) {
                DAT_UnitsState.units[uVar8].logicalState = ULS_REMOVE;
              }
              DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar8].workplaceBuildingID_1].
              idleTimerUnk = 4000;
              return;
            }
            DAT_UnitsState.units[uVar8].facingDirection = 0;
            DAT_UnitsState.units[uVar8].animationSpeed = 2;
            DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0;
            iVar5 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                               field6_0x6d4[DAT_UnitsState.units[uVar8].animationCycleNumber];
            DAT_UnitsState.units[uVar8].animationFrame = iVar5;
            if (iVar5 < 1) {
              DAT_UnitHasBecomeIdle = 1;
              DAT_UnitsState.units[uVar8].gfxNumber = 0x1c0;
              DAT_UnitsState.units[uVar8].logicalState = ULS_REMOVE;
              return;
            }
            iVar5 = iVar5 + 0x1a8;
          }
          bVar10 = DAT_UnitHasBecomeIdle == 0;
          DAT_UnitsState.units[uVar8].gfxNumber = iVar5;
          if (bVar10) {
            return;
          }
          DAT_UnitsState.units[uVar8].logicalState = ULS_REMOVE;
          return;
        }
        pbVar1 = &DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown;
        *pbVar1 = *pbVar1 + DAT_UnitsState.units[uVar8].engineerManningSiegeStateRef_checkType;
        if ((char)*pbVar1 < '\0') {
          DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0;
        }
        else if ('\x1f' < (char)DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown) {
          DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0x1f;
        }
        psVar3 = &DAT_UnitsState.units[uVar8].updateTickTracker;
        *psVar3 = *psVar3 + 1;
        if (DAT_UnitsState.units[uVar8].updateTickTracker < 0x11) {
          return;
        }
        DAT_UnitsState.units[uVar8].updateTickTracker = 0;
        DAT_UnitsState.units[uVar8].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar8].state = (UnitStateUnion)DAT_UnitsState.units[uVar8].cachedState;
        if ('\0' < (char)DAT_UnitsState.units[uVar8].engineerManningSiegeStateRef_checkType) {
          Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar8);
        }
        iVar5 = 2;
        goto LAB_00559773;
      }
      IncrementAndOptionalUpdateAVValueRelated(uVar8,FALSE);
      DAT_UnitsState.units[uVar8].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar8].field_0x30_animRelated = 0x10;
      psVar3 = &DAT_UnitsState.units[uVar8].updateTickTracker;
      *psVar3 = *psVar3 + 1;
      if (DAT_UnitsState.units[uVar8].updateTickTracker < 5) {
        return;
      }
      BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar8);
      if (BVar7 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar8].updateTickTracker = 0;
      uVar8 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar8].targetID_OR_targetBuildingID,0x18,
                         (int)DAT_UnitsState.units[uVar8].owner,1);
      if (uVar8 == 0) {
        uVar9 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                          (&DAT_BuildingsState,0,0x18,
                           (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner,
                           (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit);
        iVar5 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,uVar9,1);
        uVar8 = DAT_CurrentUnitSlotID;
        if (iVar5 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)uVar9;
          DAT_UnitsState.units[uVar8].targetUID = DAT_BuildingsState.buildings[uVar9].uid;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar8,(int)DAT_BuildingsState.buildings[uVar9].buildingEntryX,
                     (int)DAT_BuildingsState.buildings[uVar9].buildingEntryY,0);
          uVar8 = DAT_CurrentUnitSlotID;
        }
      }
      else {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_IRONARMOR,1,0x32,1);
        uVar8 = DAT_CurrentUnitSlotID;
        piVar2 = DAT_GameSynchronyState.finalResults.finalWeaponsProduced +
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
        *piVar2 = *piVar2 + 1;
        psVar3 = &DAT_UnitsState.units[uVar8].resourceToDeposit;
        *psVar3 = *psVar3 + -1;
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar8].x,
                   (int)DAT_UnitsState.units[uVar8].y,FX_STOCK_WEAPON);
        uVar8 = DAT_CurrentUnitSlotID;
      }
      if (0 < DAT_UnitsState.units[uVar8].resourceToDeposit) {
        return;
      }
      DAT_UnitsState.units[uVar8].destinationNeeded = DNE_DESTINATION_NEEDED;
      IncrementAndOptionalUpdateAVValueRelated(uVar8,TRUE);
      BVar7 = ConsiderHavingABreakNowUnk(uVar8,US_RELOAD_WEAPONUnk);
      if (BVar7 != FALSE) {
        return;
      }
      iVar5 = Map::Buildings::BuildingsState::getStorageBuildingForResourceTypeAndAmount
                        (&DAT_BuildingsState,RT_IRON,1,(int)DAT_UnitsState.units[uVar8].owner);
      iVar6 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar5,1);
      uVar8 = DAT_CurrentUnitSlotID;
    }
    DAT_CurrentUnitSlotID = uVar8;
    if (iVar6 == 0) {
      iVar5 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar8,1);
      uVar8 = DAT_CurrentUnitSlotID;
      if (iVar5 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
        DAT_UnitsState.units[uVar8].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
LAB_00558f8a:
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
      return;
    }
    DAT_UnitsState.units[uVar8].targetID_OR_targetBuildingID = (short)iVar5;
    DAT_UnitsState.units[uVar8].targetUID = DAT_BuildingsState.buildings[iVar5].uid;
    Map::Units::UnitsState::setDestinationForUnit
              (&DAT_UnitsState,uVar8,(int)DAT_BuildingsState.buildings[iVar5].buildingEntryX,
               (int)DAT_BuildingsState.buildings[iVar5].buildingEntryY,0);
  }
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
  return;
}


// ================= _HoldStrong::Global::UpdateTanner @ 005598d0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateTanner(void)

{
  byte *pbVar1;
  short *psVar2;
  int *piVar3;
  byte bVar4;
  UnitStateShort UVar5;
  short sVar6;
  int iVar7;
  BOOLEnum BVar8;
  uint uVar9;
  uint uVar10;
  int iVar11;
  int buildingID;
  bool bVar12;
  undefined6 uVar13;
  
  uVar9 = DAT_CurrentUnitSlotID;
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].movementSpeed = 2;
  }
  iVar11 = uVar9 * 0x490;
  DAT_UnitsState.units[uVar9].field171_0x300 = 1;
  UVar5 = DAT_UnitsState.units[uVar9].state.generic;
  if (UVar5 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar9].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar9].goToRallyPoint == 0) {
        DAT_UnitsState.units[uVar9].state.generic = US_RELOAD_WEAPONUnk;
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
      DAT_UnitsState.units[uVar9].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar9].destinationNeeded = 2;
      DAT_UnitsState.units[uVar9].state.generic = US_RELOAD_WEAPONUnk;
      return;
    }
    pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
    *pbVar1 = *pbVar1 - 1;
    if (-1 < (char)*pbVar1) {
      return;
    }
    DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar9].isDisappearingUnk = 0;
    return;
  }
  if (UVar5 != US_IDLEUnk) {
    if (UVar5 == 2) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        iVar7 = (int)DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef;
        if ((iVar7 == 0) ||
           (DAT_UnitsState.units[uVar9].
            targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID !=
            DAT_UnitsState.units[iVar7].uid)) {
          DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
        }
        else {
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[iVar7].x,
                     (int)DAT_UnitsState.units[iVar7].y,0);
          uVar9 = DAT_CurrentUnitSlotID;
          Map::Units::UnitsState::changeDestinationByAmount(&DAT_UnitsState,DAT_CurrentUnitSlotID,2)
          ;
          iVar11 = uVar9 * 0x490;
          DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
        }
      }
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar8 == FALSE) {
        return;
      }
      iVar7 = (int)*(short *)((int)&DAT_UnitsState.units[0].
                                    targetedUnitID__OR__engineerMannedSiegeEngineRef + iVar11);
      if (((iVar7 != 0) &&
          (*(int *)((int)&DAT_UnitsState.units[0].
                          targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID
                   + iVar11) == DAT_UnitsState.units[iVar7].uid)) &&
         (DAT_UnitsState.units[iVar7].state.generic == US_DETERMINE_NEXT_STATEUnk)) {
        iVar11 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar9,1);
        if (iVar11 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
          return;
        }
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetX_2,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetY_2,0);
        uVar9 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        DAT_UnitsState.units[iVar7].targetedUnitID__OR__engineerMannedSiegeEngineRef = (short)uVar9;
        DAT_UnitsState.units[iVar7].
        targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
             DAT_UnitsState.units[uVar9].uid;
        DAT_UnitsState.units[iVar7].state.generic = US_RELOAD_WEAPONUnk;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,iVar7,(int)DAT_UnitsState.units[uVar9].targetX_2,
                   (int)DAT_UnitsState.units[uVar9].targetY_2,0);
        Map::Units::UnitsState::changeDestinationByAmount(&DAT_UnitsState,iVar7,2);
        return;
      }
      iVar11 = Map::Units::UnitsState::findNearestIdleCowForPlayer
                         (&DAT_UnitsState,
                          (int)*(short *)(DAT_UnitsState.units[0].pathPlanStart + iVar11 + -0x68),
                          (int)*(short *)(DAT_UnitsState.units[0].pathPlanStart + iVar11 + -0x3a),
                          (int)*(short *)(DAT_UnitsState.units[0].pathPlanStart + iVar11 + -0x38));
      if (iVar11 == 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    if (UVar5 == 3) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        iVar11 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar9,1);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar11 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        }
        else {
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetX_2,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetY_2,0);
          uVar9 = DAT_CurrentUnitSlotID;
        }
        iVar11 = uVar9 * 0x490;
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
      }
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar8 == FALSE) {
        return;
      }
      *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -100) = 0;
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -0x4c) = 0;
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -0x54) = 9;
      sVar6 = *(short *)((int)&DAT_UnitsState.units[0].
                               targetedUnitID__OR__engineerMannedSiegeEngineRef + iVar11);
      Map::Navigation::DirectionAlgorithmState::calculatePreferredRelativeOrientation
                (&DAT_DirectionAlgorithmState,
                 (int)*(short *)(DAT_UnitsState.units[0].pathPlanStart + iVar11 + -0x3a),
                 (int)*(short *)(DAT_UnitsState.units[0].pathPlanStart + iVar11 + -0x38),
                 (int)DAT_UnitsState.units[sVar6].x,(int)DAT_UnitsState.units[sVar6].y);
      if (DAT_DirectionAlgorithmState.orientation == 0xf) {
        return;
      }
      psVar2 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection;
      *psVar2 = (short)DAT_DirectionAlgorithmState.orientation;
      *psVar2 = *psVar2 + 1;
      if (*psVar2 < 8) {
        return;
      }
      *psVar2 = *psVar2 + -8;
      return;
    }
    if (UVar5 == (US_STAND_UPUnk|US_IDLEUnk)) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSpeed = 3;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar9].resourceToDeposit = 0;
      DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
      iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field275_0x558c[DAT_UnitsState.units[uVar9].animationCycleNumber];
      DAT_UnitsState.units[uVar9].animationFrame = iVar11;
      if (iVar11 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber =
             DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0x80;
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        DAT_UnitsState.units[uVar9].gfxNumber =
             DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0x78 + iVar11 * 8;
      }
      DAT_UnitsState.units[uVar9].resourceToDeposit = 0;
      if (DAT_UnitsState.units[uVar9].animationFrame == 8) {
        iVar11 = (int)DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef;
        if (iVar11 != 0) {
          DAT_UnitsState.units[iVar11].state.generic = US_FIRE_WEAPONUnk;
        }
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                   (int)DAT_UnitsState.units[uVar9].y,FX_COW_SLAUGHTER);
        uVar9 = DAT_CurrentUnitSlotID;
      }
      if (DAT_UnitHasBecomeIdle == 0) {
        return;
      }
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      iVar11 = (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,iVar11,DAT_BuildingsState.buildings[iVar11].uid,RT_PARTIALSTONE
                 ,3,3,1);
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType = 2;
      DAT_UnitsState.units[uVar9].cachedState = US_FIRE_WEAPONUnk;
      return;
    }
    if (UVar5 == US_RELOAD_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        BVar8 = ConsiderTakingABreakUnk(uVar9);
        if (BVar8 != FALSE) {
          return;
        }
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                   (int)DAT_UnitsState.units[uVar9].targetY_2,0);
        uVar9 = DAT_CurrentUnitSlotID;
        iVar11 = DAT_CurrentUnitSlotID * 0x490;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar8 == FALSE) {
        return;
      }
      *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -100) = 0;
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -0x54) = 1;
      return;
    }
    if (UVar5 == US_AIM_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
      iVar11 = Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                         (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1
                          ,1);
      if (iVar11 == 0) {
        return;
      }
      Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                (&DAT_BuildingsState,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,0);
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,DAT_CurrentUnitSlotID);
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
      iVar11 = ComputeGoodsProduced(uVar9,1,TRUE);
      DAT_UnitsState.units[uVar9].resourceToDeposit = (short)iVar11;
      DAT_UnitsState.units[uVar9].field42_0x58 = 1;
      DAT_UnitsState.units[uVar9].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
      DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType = 0xfe;
      DAT_UnitsState.units[uVar9].cachedState = US_LOOK_AROUNDUnk;
      return;
    }
    if (UVar5 == US_FIRE_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x1e) {
        Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                  (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1,3);
        return;
      }
      buildingID = (int)DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
      iVar11 = DAT_BuildingsState.buildings[buildingID].uid;
      iVar7 = Map::Buildings::BuildingsState::getBuildingResourceAmountByUid
                        (&DAT_BuildingsState,buildingID,iVar11,RT_PARTIALSTONE);
      if (iVar7 < 1) {
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        DAT_UnitsState.units[uVar9].cachedState = US_DETERMINE_NEXT_STATEUnk;
        return;
      }
      Map::Buildings::BuildingsState::addResourceToStockpile
                (&DAT_BuildingsState,buildingID,iVar11,RT_PARTIALSTONE,-1,0x30,1);
      Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                (&DAT_BuildingsState,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1,2);
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].updateTickTracker = 0;
      DAT_UnitsState.units[uVar9].state.generic = US_AIM_WEAPONUnk;
      return;
    }
    if (UVar5 == US_LOOK_AROUNDUnk) {
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0xe1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar9].updateTickTracker < 0xb) {
        return;
      }
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      uVar9 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                        (&DAT_BuildingsState,0,0x17,(int)DAT_UnitsState.units[uVar9].owner,
                         (int)DAT_UnitsState.units[uVar9].resourceToDeposit);
      if ((uVar9 == 0) &&
         (DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner ==
          DAT_GameSynchronyState.currentPlayerSlotID)) {
        PlayArmoryIsFullWarning();
      }
      iVar11 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,uVar9,1);
      if (iVar11 == 0) {
        return;
      }
      BVar8 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                         (int)DAT_BuildingsState.buildings[uVar9].buildingEntryX,
                         (int)DAT_BuildingsState.buildings[uVar9].buildingEntryY,0);
      uVar10 = DAT_CurrentUnitSlotID;
      if (BVar8 == FALSE) {
        return;
      }
      iVar11 = DAT_BuildingsState.buildings[uVar9].uid;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)uVar9;
      DAT_UnitsState.units[uVar10].targetUID = iVar11;
      DAT_UnitsState.units[uVar10].state.generic = US_STAND_UPUnk;
      return;
    }
    if (UVar5 == US_STAND_UPUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0xe1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar9].updateTickTracker < 5) {
        return;
      }
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar8 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      uVar9 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                        (&DAT_BuildingsState,
                         (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID,0x17,
                         (int)DAT_UnitsState.units[uVar9].owner,1);
      if (uVar9 == 0) {
        uVar10 = Map::Buildings::BuildingsState::getArmoryWithSpaceLeft
                           (&DAT_BuildingsState,0,0x17,
                            (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner,
                            (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit);
        iVar11 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,uVar10,1);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar11 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)uVar10;
          DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[uVar10].uid;
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[uVar10].buildingEntryX,
                     (int)DAT_BuildingsState.buildings[uVar10].buildingEntryY,0);
          uVar9 = DAT_CurrentUnitSlotID;
        }
      }
      else {
        Map::Buildings::BuildingsState::addResourceToStockpile
                  (&DAT_BuildingsState,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_LEATHERARMOR,1,0x32,1);
        uVar9 = DAT_CurrentUnitSlotID;
        piVar3 = DAT_GameSynchronyState.finalResults.finalWeaponsProduced +
                 DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
        *piVar3 = *piVar3 + 1;
        psVar2 = &DAT_UnitsState.units[uVar9].resourceToDeposit;
        *psVar2 = *psVar2 + -1;
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                   (int)DAT_UnitsState.units[uVar9].y,FX_STOCK_WEAPON);
        uVar9 = DAT_CurrentUnitSlotID;
      }
      if (0 < DAT_UnitsState.units[uVar9].resourceToDeposit) {
        return;
      }
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      IncrementAndOptionalUpdateAVValueRelated(uVar9,TRUE);
      BVar8 = ConsiderHavingABreakNowUnk(uVar9,US_RELOAD_WEAPONUnk);
      if (BVar8 != FALSE) {
        return;
      }
      iVar11 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar9,1);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar11 == 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    if (UVar5 == US_JESTER_ROAM_TO) {
      pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 + DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
      }
      else if ('\x1f' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x1f;
      }
      psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar2 = *psVar2 + 1;
      if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x11) {
        return;
      }
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar9].state = (UnitStateUnion)DAT_UnitsState.units[uVar9].cachedState;
      if ((char)DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType < '\x01') {
        return;
      }
      Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar9);
      return;
    }
    if (UVar5 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      SetRestingForUnit(uVar9);
      return;
    }
    if (UVar5 != 0x6c) {
      if (UVar5 == US_MELEE_ATTACK) {
        DAT_UnitsState.units[uVar9].animationSpeed = 3;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
        iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.drunkard
                            [DAT_UnitsState.units[uVar9].animationCycleNumber];
        DAT_UnitsState.units[uVar9].animationFrame = iVar11;
        if (iVar11 < 1) {
          DAT_UnitsState.units[uVar9].gfxNumber =
               DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 1;
          DAT_UnitHasBecomeIdle = 1;
        }
        else {
          bVar12 = DAT_UnitHasBecomeIdle == 0;
          DAT_UnitsState.units[uVar9].gfxNumber =
               DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + -7 + iVar11 * 8;
          if (bVar12) {
            return;
          }
        }
        DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
        Map::Units::UnitsState::resumeMovementIfNoAttackTarget(&DAT_UnitsState,uVar9);
        return;
      }
      if (UVar5 == US_DEATH_01) {
        DAT_UnitsState.units[uVar9].facingDirection = 0;
        DAT_UnitsState.units[uVar9].animationSpeed = 2;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
        iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            ANIM_Worker_Shared1[DAT_UnitsState.units[uVar9].animationCycleNumber];
        DAT_UnitsState.units[uVar9].animationFrame = iVar11;
        if (iVar11 < 1) {
          DAT_UnitsState.units[uVar9].gfxNumber = 0x188;
          DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
          DAT_UnitHasBecomeIdle = 1;
          return;
        }
        iVar11 = iVar11 + 0x170;
      }
      else {
        if (UVar5 != US_DEATH_03) {
          uVar13 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar9);
          if ((int)uVar13 == 0) {
            if ((short)((uint6)uVar13 >> 0x20) != 0x6e) {
              DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
              Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar9);
              return;
            }
            pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
            *pbVar1 = *pbVar1 + 1;
            if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
              DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
            }
            psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
            *psVar2 = *psVar2 + 1;
            if (0x20 < DAT_UnitsState.units[uVar9].updateTickTracker) {
              DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            }
            DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
            idleTimerUnk = 4000;
            return;
          }
          DAT_UnitsState.units[uVar9].facingDirection = 0;
          DAT_UnitsState.units[uVar9].animationSpeed = 2;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                              ANIM_Worker_Shared1[DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar11;
          if (0 < iVar11) {
            bVar12 = DAT_UnitHasBecomeIdle == 0;
            DAT_UnitsState.units[uVar9].gfxNumber = iVar11 + 0x1a0;
            if (bVar12) {
              return;
            }
            DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            return;
          }
          DAT_UnitsState.units[uVar9].gfxNumber = 0x1b8;
          DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
          DAT_UnitHasBecomeIdle = 1;
          return;
        }
        DAT_UnitsState.units[uVar9].facingDirection = 0;
        DAT_UnitsState.units[uVar9].animationSpeed = 2;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
        iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            ANIM_Worker_Shared1[DAT_UnitsState.units[uVar9].animationCycleNumber];
        DAT_UnitsState.units[uVar9].animationFrame = iVar11;
        if (iVar11 < 1) {
          DAT_UnitsState.units[uVar9].gfxNumber = 0x1a0;
          DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
          DAT_UnitHasBecomeIdle = 1;
          return;
        }
        iVar11 = iVar11 + 0x188;
      }
      bVar12 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar9].gfxNumber = iVar11;
      if (bVar12) {
        return;
      }
      DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
      return;
    }
    DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
    return;
  }
  DAT_UnitsState.units[uVar9].animationSpeed = 2;
  DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
  DAT_UnitsState.units[uVar9].field42_0x58 = 1;
  DAT_UnitsState.units[uVar9].resourceToDeposit = 0;
  DAT_UnitsState.units[uVar9].field134_0x2ac = 1;
  sVar6 = DAT_UnitsState.units[uVar9].substate;
  if (sVar6 == 0x66) {
    DAT_UnitsState.units[uVar9].animationFrame =
         (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field270_0x5480
                    [DAT_UnitsState.units[uVar9].animationCycleNumber];
    goto LAB_00559a25;
  }
  if (sVar6 == 0x67) {
    bVar4 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field271_0x54a8
            [DAT_UnitsState.units[uVar9].animationCycleNumber];
  }
  else {
    if (sVar6 == 0x68) {
      DAT_UnitsState.units[uVar9].animationFrame =
           (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                      field272_0x54e0[DAT_UnitsState.units[uVar9].animationCycleNumber];
      goto LAB_00559a25;
    }
    if (sVar6 == 0x69) {
      DAT_UnitsState.units[uVar9].animationFrame =
           (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                      field273_0x550c[DAT_UnitsState.units[uVar9].animationCycleNumber];
      goto LAB_00559a25;
    }
    bVar4 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field274_0x5544
            [DAT_UnitsState.units[uVar9].animationCycleNumber];
  }
  DAT_UnitsState.units[uVar9].animationFrame = (int)(char)bVar4;
LAB_00559a25:
  if ((DAT_UnitsState.units[uVar9].animationCycleNumberHasJustIncremented != FALSE) &&
     ((iVar11 = DAT_UnitsState.units[uVar9].animationFrame, iVar11 == 3 || (iVar11 == 0xb)))) {
    Audio::SFX::SFXState::playSFXAtLocation
              (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,(int)DAT_UnitsState.units[uVar9].y,
               FX_SHARPEN);
    uVar9 = DAT_CurrentUnitSlotID;
  }
  iVar7 = DAT_UnitHasBecomeIdle;
  iVar11 = DAT_UnitsState.units[uVar9].animationFrame;
  if (iVar11 < 1) {
    DAT_UnitsState.units[uVar9].gfxNumber = 0x170;
    DAT_UnitHasBecomeIdle = 1;
    iVar7 = 1;
  }
  else {
    DAT_UnitsState.units[uVar9].gfxNumber = iVar11 + 0x160;
  }
  DAT_UnitsState.units[uVar9].resourceToDeposit = 0;
  iVar11 = SetStateToFreetimeWalking(uVar9,iVar7,0);
  if ((iVar11 == 0) && (iVar7 != 0)) {
    sVar6 = DAT_UnitsState.units[uVar9].substate;
    if (sVar6 == 0x66) {
      DAT_UnitsState.units[uVar9].substate = 0x67;
    }
    else if (sVar6 == 0x67) {
      DAT_UnitsState.units[uVar9].substate = 0x68;
    }
    else if (sVar6 == 0x68) {
      DAT_UnitsState.units[uVar9].substate = 0x69;
    }
    else {
      DAT_UnitsState.units[uVar9].substate = (-(ushort)(sVar6 != 0x69) & 0xffec) + 0x7a;
    }
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    if (0 < DAT_BuildingsState.buildings[DAT_UnitsState.units[uVar9].workplaceBuildingID_1].
            resourcePartialStone) {
      DAT_UnitsState.units[uVar9].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType = 2;
      DAT_UnitsState.units[uVar9].cachedState = US_FIRE_WEAPONUnk;
      return;
    }
    iVar11 = Map::Units::UnitsState::findNearestIdleCowForPlayer
                       (&DAT_UnitsState,(int)DAT_UnitsState.units[uVar9].owner,
                        (int)DAT_UnitsState.units[uVar9].x,(int)DAT_UnitsState.units[uVar9].y);
    uVar9 = DAT_CurrentUnitSlotID;
    if (iVar11 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetedUnitID__OR__engineerMannedSiegeEngineRef =
           (short)iVar11;
      DAT_UnitsState.units[uVar9].
      targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
           DAT_UnitsState.units[iVar11].uid;
      DAT_UnitsState.units[uVar9].state.generic = 2;
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateMinerIronFetcher @ 00566010 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateMinerIronFetcher(void)

{
  byte *pbVar1;
  int *piVar2;
  short *psVar3;
  byte bVar4;
  UnitStateShort UVar5;
  BOOLEnum BVar6;
  short sVar7;
  int iVar8;
  uint uVar9;
  int iVar10;
  bool bVar11;
  undefined8 uVar12;
  
  uVar9 = DAT_CurrentUnitSlotID;
  iVar10 = DAT_CurrentUnitSlotID * 0x490;
  iVar8 = 0;
  bVar11 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
  sVar7 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].field171_0x300 = 5;
  if (bVar11) {
    DAT_UnitsState.units[uVar9].movementSpeed = 1;
  }
  UVar5 = DAT_UnitsState.units[uVar9].state.generic;
  if (UVar5 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    if (DAT_UnitsState.units[uVar9].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar9].goToRallyPoint != 0) {
        DAT_UnitsState.units[uVar9].goToRallyPoint = 0;
        DAT_UnitsState.units[uVar9].destinationNeeded = 2;
        DAT_UnitsState.units[uVar9].state.generic = 2;
        return;
      }
    }
    else {
      pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
      *pbVar1 = *pbVar1 - 1;
      if ((char)*pbVar1 < '\0') {
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar9].isDisappearingUnk = 0;
        return;
      }
    }
  }
  else {
    if (UVar5 == US_IDLEUnk) {
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      piVar2 = &DAT_UnitsState.units[uVar9].animationCycleNumber;
      *piVar2 = *piVar2 + 1;
      if (0x13 < DAT_UnitsState.units[uVar9].animationCycleNumber) {
        iVar8 = Map::Units::UnitsState::isWorkplaceBuildingOnAdjacentTile(&DAT_UnitsState,uVar9);
        if (iVar8 == 0) {
          iVar8 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar9,1)
          ;
          uVar9 = DAT_CurrentUnitSlotID;
          iVar10 = DAT_CurrentUnitSlotID * 0x490;
          if (iVar8 == 0) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
          }
          else {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_NEEDED;
            DAT_UnitsState.units[uVar9].state.generic = 2;
          }
        }
        else {
          DAT_UnitsState.units[uVar9].state.generic =
               (ushort)(DAT_BuildingsState.buildings[sVar7].resourceIron == 0) * 2 + 3;
        }
      }
      DAT_BuildingsState.buildings[sVar7].workers
      [*(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar10 + 0x82)] = (short)uVar9;
      return;
    }
    if (UVar5 == 2) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        BVar6 = ConsiderTakingABreakUnk(uVar9);
        if (BVar6 != FALSE) {
          return;
        }
        BVar6 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                           (int)DAT_UnitsState.units[uVar9].targetY_2,0);
        uVar9 = DAT_CurrentUnitSlotID;
        if (BVar6 == FALSE) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
          DAT_UnitsState.units[uVar9].updateTickTracker = 0;
          return;
        }
        iVar10 = DAT_CurrentUnitSlotID * 0x490;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
      BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if (BVar6 != FALSE) {
        *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar10 + -100) = 0;
        *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar10 + -0x54) = 1;
        return;
      }
    }
    else if (UVar5 == 3) {
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      psVar3 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar3 = *psVar3 + 1;
      if (10 < DAT_UnitsState.units[uVar9].updateTickTracker) {
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        iVar8 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                          (&DAT_BuildingsState,RT_IRON,1,(int)DAT_UnitsState.units[uVar9].owner);
        iVar10 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1);
        if (iVar10 != 0) {
          BVar6 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                             (int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                             (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0);
          uVar9 = DAT_CurrentUnitSlotID;
          if (BVar6 != FALSE) {
            iVar10 = DAT_BuildingsState.buildings[iVar8].uid;
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar8;
            DAT_UnitsState.units[uVar9].targetUID = iVar10;
            DAT_UnitsState.units[uVar9].state.generic = US_RELOAD_WEAPONUnk;
            piVar2 = &DAT_BuildingsState.buildings
                      [DAT_UnitsState.units[uVar9].workplaceBuildingID_1].resourceIron;
            *piVar2 = *piVar2 + -1;
            iVar8 = ComputeGoodsProduced(uVar9,1,TRUE);
            DAT_UnitsState.units[uVar9].resourceToDeposit = (short)iVar8;
            return;
          }
        }
      }
    }
    else if (UVar5 == US_RELOAD_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar9,FALSE);
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      psVar3 = &DAT_UnitsState.units[uVar9].updateTickTracker;
      *psVar3 = *psVar3 + 1;
      if ((4 < DAT_UnitsState.units[uVar9].updateTickTracker) &&
         (BVar6 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9),
         BVar6 != FALSE)) {
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        iVar8 = Map::Buildings::BuildingsState::canBuildingStoreTheAmount
                          (&DAT_BuildingsState,
                           (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID,RT_IRON,
                           0x30);
        if (iVar8 == 0) {
          iVar8 = Map::Buildings::BuildingsState::getBuildingThatCanStoreThisResource
                            (&DAT_BuildingsState,RT_IRON,1,
                             (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner);
          iVar10 = Map::Buildings::BuildingsState::buildingIsAccessible(&DAT_BuildingsState,iVar8,1)
          ;
          uVar9 = DAT_CurrentUnitSlotID;
          if (iVar10 == 0) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit = 0;
          }
          else {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar8;
            DAT_UnitsState.units[uVar9].targetUID = DAT_BuildingsState.buildings[iVar8].uid;
            Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[iVar8].buildingEntryX
                       ,(int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0);
            uVar9 = DAT_CurrentUnitSlotID;
          }
        }
        else {
          Map::Buildings::BuildingsState::addResourceToStockpile
                    (&DAT_BuildingsState,
                     (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID,
                     DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetUID,RT_IRON,1,0x30,1);
          uVar9 = DAT_CurrentUnitSlotID;
          piVar2 = DAT_GameSynchronyState.finalResults.finalIronProduced +
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
          *piVar2 = *piVar2 + 1;
          psVar3 = &DAT_UnitsState.units[uVar9].resourceToDeposit;
          *psVar3 = *psVar3 + -1;
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                     (int)DAT_UnitsState.units[uVar9].y,FX_STOCK_IRON);
          uVar9 = DAT_CurrentUnitSlotID;
        }
        if (DAT_UnitsState.units[uVar9].resourceToDeposit < 1) {
          IncrementAndOptionalUpdateAVValueRelated(uVar9,TRUE);
          iVar8 = Map::Units::UnitsState::setWorkplaceBuildingEntryAsTarget(&DAT_UnitsState,uVar9,1)
          ;
          uVar9 = DAT_CurrentUnitSlotID;
          if (iVar8 == 0) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].logicalState = ULS_REMOVE;
            return;
          }
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
          DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
      }
    }
    else if (UVar5 == US_AIM_WEAPONUnk) {
      DAT_UnitsState.units[uVar9].animationSpeed = 5;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      iVar8 = DAT_UnitsState.units[uVar9].animationCycleNumber;
      if ((uVar9 & 1) == 0) {
        bVar4 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field295_0x5ce4
                [iVar8];
      }
      else {
        bVar4 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field294_0x5c94
                [iVar8];
      }
      iVar10 = (int)(char)bVar4;
      DAT_UnitsState.units[uVar9].animationFrame = iVar10;
      iVar8 = DAT_UnitHasBecomeIdle;
      if (iVar10 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber = 0x81;
        DAT_UnitHasBecomeIdle = 1;
        iVar8 = 1;
      }
      else {
        DAT_UnitsState.units[uVar9].gfxNumber = iVar10 + 0x80;
      }
      DAT_UnitsState.units[uVar9].gfxNumber =
           DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 1;
      iVar10 = SetStateToFreetimeWalking(uVar9,iVar8,0);
      if ((iVar10 == 0) && (iVar8 != 0)) {
        DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
        return;
      }
    }
    else {
      if (UVar5 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
        SetRestingForUnit(uVar9);
        return;
      }
      if (UVar5 == 0x6c) {
        DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
        return;
      }
      if (UVar5 == US_DISAPPEAR) {
        pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
        *pbVar1 = *pbVar1 + 1;
        if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
          DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
        }
        psVar3 = &DAT_UnitsState.units[uVar9].updateTickTracker;
        *psVar3 = *psVar3 + 1;
        if ((0x20 < DAT_UnitsState.units[uVar9].updateTickTracker) &&
           (DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE,
           DAT_UnitsState.units[uVar9].killedFlagUnk == 0)) {
          Game::GameStateStructures::setLastEncounteredTroopUnit
                    (&DAT_GameState,(int)DAT_UnitsState.units[uVar9].owner,uVar9);
          return;
        }
      }
      else {
        if (UVar5 == US_DEATH_01) {
          DAT_UnitsState.units[uVar9].facingDirection = 0;
          DAT_UnitsState.units[uVar9].animationSpeed = 2;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                              ANIM_Frames_UnitDeath
                              [DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar10;
          if (iVar10 < 1) {
            DAT_UnitsState.units[uVar9].gfxNumber = 0x118;
            DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
            DAT_UnitsState.units[uVar9].updateTickTracker = 0;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar10 = iVar10 + 0x100;
        }
        else {
          uVar12 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar9);
          iVar8 = (int)((ulonglong)uVar12 >> 0x20);
          if ((int)uVar12 == 0) {
            DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
            Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar9);
            return;
          }
          sVar7 = (short)((ulonglong)uVar12 >> 0x20);
          DAT_UnitsState.units[uVar9].facingDirection = sVar7;
          DAT_UnitsState.units[uVar9].animationSpeed = 2;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = iVar8;
          iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                              ANIM_Frames_UnitDeath
                              [DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar10;
          if (iVar10 <= iVar8) {
            DAT_UnitsState.units[uVar9].gfxNumber = 0x130;
            DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
            DAT_UnitsState.units[uVar9].updateTickTracker = sVar7;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar10 = iVar10 + 0x118;
        }
        bVar11 = DAT_UnitHasBecomeIdle != iVar8;
        DAT_UnitsState.units[uVar9].gfxNumber = iVar10;
        if (bVar11) {
          DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
          DAT_UnitsState.units[uVar9].updateTickTracker = (short)iVar8;
          return;
        }
      }
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateHunterDog @ 0056b970 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateHunterDog(void)

{
  int *piVar1;
  byte *pbVar2;
  short *psVar3;
  byte bVar4;
  short sVar5;
  UnitStateShort UVar6;
  short sVar7;
  BOOLEnum BVar8;
  int iVar9;
  uint uVar10;
  bool bVar11;
  undefined6 uVar12;
  
  uVar10 = DAT_CurrentUnitSlotID;
  iVar9 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  piVar1 = &DAT_GameState.playerDataArray[DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner].
            nonInteractiveCitizenCountUnk;
  *piVar1 = *piVar1 + 1;
  if (1 < DAT_UnitsState.units[uVar10].field297_0x3f4) {
    DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
  }
  if (iVar9 == 0) {
    DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
  }
  else if (DAT_BuildingsState.buildings[iVar9].uid ==
           DAT_UnitsState.units[uVar10].workplaceBuildingUID) {
    if (DAT_BuildingsState.buildings[iVar9].sleeping == false) {
      if (DAT_BuildingsState.buildings[iVar9].workerID[0] == 0) {
        DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
      }
      else {
        pbVar2 = &DAT_BuildingsState.buildings[iVar9].numberOfAnimals;
        *pbVar2 = *pbVar2 + 1;
      }
    }
    else {
      DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
    }
  }
  else {
    DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
  }
  sVar5 = DAT_BuildingsState.buildings[iVar9].workerID[0];
  if (DAT_UnitsState.units[sVar5].uid != DAT_BuildingsState.buildings[iVar9].workerUID[0]) {
    DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
    return;
  }
  DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
  bVar4 = DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
  if ('\0' < (char)bVar4) {
    DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = bVar4 - 1;
  }
  UVar6 = DAT_UnitsState.units[uVar10].state.generic;
  if (UVar6 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
    if (DAT_UnitsState.units[uVar10].isDisappearingUnk != 0) {
      DAT_UnitsState.units[uVar10].gfxNumber = 0x199;
    }
    if (((byte)SEC_RNG.currentNumber2 & 3) == 0) {
      iVar9 = Map::Units::UnitsState::computeLadderClimbPath(&DAT_UnitsState,uVar10,3,1,1);
      if (iVar9 == 0) {
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DEATH_02|US_STAND_UPUnk;
      return;
    }
    sVar5 = DAT_UnitsState.units[uVar10].closestEnemyMicroDistance;
    if (sVar5 < 0xc9) {
      DAT_UnitsState.units[uVar10].state.generic = (0 < sVar5) + US_IDLEUnk;
      return;
    }
    DAT_UnitsState.units[uVar10].state.generic = US_IDLEUnk;
    return;
  }
  if (UVar6 == (US_DEATH_02|US_STAND_UPUnk)) {
    DAT_UnitsState.units[uVar10].movementSpeed = 2;
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 1;
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0xe;
    BVar8 = Map::Units::UnitsState::hasTunnelerNotFinishedDigging(&DAT_UnitsState,uVar10);
    if (BVar8 != FALSE) {
      DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar10].substate = 0;
      DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
      return;
    }
    UVar6 = DAT_UnitsState.units[sVar5].state.generic;
    if ((((UVar6 != US_IDLEUnk) && (UVar6 != (US_STAND_UPUnk|US_IDLEUnk))) && (UVar6 != 10)) &&
       (UVar6 != US_SIT_DOWNUnk)) {
      return;
    }
    Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar10);
    if (DAT_UnitsState.units[uVar10].movementRelated < 8) {
      return;
    }
    DAT_UnitsState.units[uVar10].state.generic = 3;
    DAT_UnitsState.units[uVar10].destinationNeeded = DNE_DESTINATION_NEEDED;
    return;
  }
  if (UVar6 == US_RELOAD_WEAPONUnk) {
    DAT_UnitsState.units[uVar10].movementSpeed = 2;
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 8;
LAB_0056bbef:
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar8 == FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar10].state.generic = 3;
    return;
  }
  if (UVar6 == US_AIM_WEAPONUnk) {
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 1;
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0xe;
    DAT_UnitsState.units[uVar10].movementSpeed = 1;
    goto LAB_0056bbef;
  }
  if (UVar6 == US_LOOK_AROUNDUnk) {
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 3;
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0xe;
    DAT_UnitsState.units[uVar10].movementSpeed = 1;
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar8 == FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    iVar9 = Map::Units::UnitsState::computeLadderClimbPath(&DAT_UnitsState,uVar10,2,1,0);
    uVar10 = DAT_CurrentUnitSlotID;
    if (iVar9 == 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk;
    Audio::SFX::SFXState::playSFXAtLocation
              (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,(int)DAT_UnitsState.units[uVar10].y
               ,FX_DOG_BARK);
    return;
  }
  if (UVar6 == US_STAND_UPUnk) {
    DAT_UnitsState.units[uVar10].movementSpeed = 2;
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 1;
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0xe;
    BVar8 = Map::Units::UnitsState::hasTunnelerNotFinishedDigging(&DAT_UnitsState,uVar10);
    if (BVar8 == FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    psVar3 = &DAT_UnitsState.units[uVar10].resourceToDeposit;
    *psVar3 = *psVar3 + 1;
    if (1 < DAT_UnitsState.units[uVar10].resourceToDeposit) {
      DAT_UnitsState.units[uVar10].resourceToDeposit = 0;
      DAT_UnitsState.units[uVar10].state.generic = 10;
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,
                 (int)DAT_UnitsState.units[uVar10].y,FX_DOG_WHIMPER);
      return;
    }
    goto LAB_0056bd50;
  }
  if (UVar6 == (US_STAND_UPUnk|US_IDLEUnk)) {
    DAT_UnitsState.units[uVar10].movementSpeed = 2;
    DAT_UnitsState.units[uVar10].stateBasedSpeed = 1;
    DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0xe;
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
    if (BVar8 == FALSE) {
      return;
    }
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
    Audio::SFX::SFXState::playSFXAtLocation
              (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,(int)DAT_UnitsState.units[uVar10].y
               ,FX_DOG_PANT);
    return;
  }
  if (UVar6 != US_IDLEUnk) {
    if (UVar6 == 3) {
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar10].animationSpeed = 2;
      sVar7 = DAT_UnitsState.units[uVar10].substate;
      if (sVar7 == 0) {
        DAT_UnitsState.units[uVar10].animationFrame =
             (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field375_0x78ec[DAT_UnitsState.units[uVar10].animationCycleNumber];
      }
      else if (sVar7 == 1) {
        bVar4 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field376_0x792c
                [DAT_UnitsState.units[uVar10].animationCycleNumber];
LAB_0056bfb5:
        DAT_UnitsState.units[uVar10].animationFrame = (int)(char)bVar4;
      }
      else if (sVar7 == 2) {
        DAT_UnitsState.units[uVar10].animationFrame =
             (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field377_0x7984[DAT_UnitsState.units[uVar10].animationCycleNumber];
      }
      else if (sVar7 == 3) {
        DAT_UnitsState.units[uVar10].animationFrame =
             (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field376_0x792c[DAT_UnitsState.units[uVar10].animationCycleNumber];
      }
      else if (sVar7 == 4) {
        bVar4 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field375_0x78ec
                [DAT_UnitsState.units[uVar10].animationCycleNumber];
        goto LAB_0056bfb5;
      }
      iVar9 = DAT_UnitsState.units[uVar10].animationFrame;
      if (iVar9 < 1) {
        DAT_UnitsState.units[uVar10].gfxNumber =
             DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0xf1;
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        bVar11 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar10].gfxNumber =
             DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0xe9 + iVar9 * 8;
        if (bVar11) {
          return;
        }
      }
      DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
      psVar3 = &DAT_UnitsState.units[uVar10].substate;
      *psVar3 = *psVar3 + 1;
      if (4 < DAT_UnitsState.units[uVar10].substate) {
        DAT_UnitsState.units[uVar10].substate = 0;
      }
      UVar6 = DAT_UnitsState.units[sVar5].state.generic;
      if (UVar6 == US_IDLEUnk) {
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[sVar5].x,
                   (int)DAT_UnitsState.units[sVar5].y,0);
        uVar10 = DAT_CurrentUnitSlotID;
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].totalSizeOfPathPlan < 9) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_RELOAD_WEAPONUnk;
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_AIM_WEAPONUnk;
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,
                     (int)DAT_UnitsState.units[uVar10].y,FX_DOG_BARK);
        }
        goto LAB_0056bf04;
      }
      if ((UVar6 == (US_STAND_UPUnk|US_IDLEUnk)) || (UVar6 == 10)) {
LAB_0056c2d7:
        DAT_UnitsState.units[uVar10].state.generic = US_FIRE_WEAPONUnk;
        return;
      }
      if (UVar6 == US_SIT_DOWNUnk) {
        sVar7 = DAT_UnitsState.units[sVar5].shootTargetedUnit;
        if ((DAT_UnitsState.units[sVar7].uid ==
             DAT_UnitsState.units[sVar5].
             targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID)
           && (DAT_UnitsState.units[sVar7].dying != 0)) {
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[sVar7].x,
                     (int)DAT_UnitsState.units[sVar7].y,0);
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_LOOK_AROUNDUnk;
          return;
        }
LAB_0056bd50:
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].targetX_2,
                   (int)DAT_UnitsState.units[uVar10].targetY_2,0);
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk|US_IDLEUnk;
        return;
      }
    }
    else {
      if (UVar6 == 10) {
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
        DAT_UnitsState.units[uVar10].animationSpeed = 2;
        iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field379_0x79e4[DAT_UnitsState.units[uVar10].animationCycleNumber];
        DAT_UnitsState.units[uVar10].animationFrame = iVar9;
        if (iVar9 < 1) {
          DAT_UnitsState.units[uVar10].gfxNumber = 0x1ce;
          DAT_UnitHasBecomeIdle = 1;
        }
        else {
          bVar11 = DAT_UnitHasBecomeIdle == 0;
          DAT_UnitsState.units[uVar10].gfxNumber = iVar9 + 0x1cd;
          if (bVar11) {
            return;
          }
        }
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].targetX_2,
                   (int)DAT_UnitsState.units[uVar10].targetY_2,0);
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk|US_IDLEUnk;
        return;
      }
      if (UVar6 == US_FIRE_WEAPONUnk) {
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
        DAT_UnitsState.units[uVar10].animationSpeed = 2;
        iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field378_0x79c8[DAT_UnitsState.units[uVar10].animationCycleNumber];
        DAT_UnitsState.units[uVar10].animationFrame = iVar9;
        if (iVar9 < 1) {
          DAT_UnitsState.units[uVar10].gfxNumber =
               DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0x171;
          DAT_UnitHasBecomeIdle = 1;
        }
        else {
          bVar11 = DAT_UnitHasBecomeIdle == 0;
          DAT_UnitsState.units[uVar10].gfxNumber =
               DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0x169 +
               iVar9 * 8;
          if (bVar11) {
            return;
          }
        }
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        UVar6 = DAT_UnitsState.units[sVar5].state.generic;
        if ((UVar6 == (US_STAND_UPUnk|US_IDLEUnk)) || (UVar6 == 10)) goto LAB_0056c2d7;
        if (UVar6 == US_SIT_DOWNUnk) {
          sVar7 = DAT_UnitsState.units[sVar5].shootTargetedUnit;
          if ((DAT_UnitsState.units[sVar7].uid ==
               DAT_UnitsState.units[sVar5].
               targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID)
             && (DAT_UnitsState.units[sVar7].dying != 0)) {
            Map::Units::UnitsState::setDestinationForUnit
                      (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[sVar7].x,
                       (int)DAT_UnitsState.units[sVar7].y,0);
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_LOOK_AROUNDUnk;
            return;
          }
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[uVar10].targetX_2,
                     (int)DAT_UnitsState.units[uVar10].targetY_2,0);
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk|US_IDLEUnk;
          return;
        }
        goto LAB_0056c36a;
      }
      if (UVar6 != 2) {
        if (UVar6 == US_MELEE_ATTACK) {
          DAT_UnitsState.units[uVar10].animationSpeed = 2;
          DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
          iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                             field380_0x7a2c[DAT_UnitsState.units[uVar10].animationCycleNumber];
          DAT_UnitsState.units[uVar10].animationFrame = iVar9;
          if (iVar9 < 1) {
            DAT_UnitHasBecomeIdle = 1;
          }
          else {
            bVar11 = DAT_UnitHasBecomeIdle == 0;
            DAT_UnitsState.units[uVar10].gfxNumber =
                 DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0xf1 +
                 iVar9 * 8;
            if (bVar11) {
              return;
            }
          }
          DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
          Map::Units::UnitsState::resumeMovementIfNoAttackTarget(&DAT_UnitsState,uVar10);
          return;
        }
        if (UVar6 == US_DEATH_01) {
          DAT_UnitsState.units[uVar10].facingDirection = 0;
          DAT_UnitsState.units[uVar10].animationSpeed = 1;
          DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
          if ((DAT_UnitsState.units[uVar10].animationCycleNumber == 1) &&
             (DAT_UnitsState.units[uVar10].animationCycleNumberHasJustIncremented != FALSE)) {
            Audio::SFX::SFXState::playSFXAtLocation
                      (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,
                       (int)DAT_UnitsState.units[uVar10].y,FX_DOG_DIE);
            uVar10 = DAT_CurrentUnitSlotID;
          }
          iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                             field381_0x7a54[DAT_UnitsState.units[uVar10].animationCycleNumber];
          DAT_UnitsState.units[uVar10].animationFrame = iVar9;
          if (iVar9 < 1) {
            DAT_UnitsState.units[uVar10].gfxNumber = 0x1c8;
            DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
          }
          else {
            DAT_UnitsState.units[uVar10].gfxNumber = iVar9 + 0x1b0;
          }
          if (DAT_UnitHasBecomeIdle == 0) {
            return;
          }
          DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
          return;
        }
        uVar12 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar10);
        if ((int)uVar12 != 0) {
          DAT_UnitsState.units[uVar10].facingDirection = 0;
          DAT_UnitsState.units[uVar10].animationSpeed = 1;
          DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
          iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                             field382_0x7aac[DAT_UnitsState.units[uVar10].animationCycleNumber];
          DAT_UnitsState.units[uVar10].animationFrame = iVar9;
          if (iVar9 < 1) {
            DAT_UnitsState.units[uVar10].gfxNumber = 0x1cd;
            DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
          }
          else {
            DAT_UnitsState.units[uVar10].gfxNumber = iVar9 + 0x1c9;
          }
          if (DAT_UnitHasBecomeIdle == 0) {
            return;
          }
          DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
          return;
        }
        if ((short)((uint6)uVar12 >> 0x20) != 0x6e) {
          DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
          Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar10);
          return;
        }
        pbVar2 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
        *pbVar2 = *pbVar2 + 1;
        if (' ' < (char)DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown) {
          DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x20;
        }
        psVar3 = &DAT_UnitsState.units[uVar10].updateTickTracker;
        *psVar3 = *psVar3 + 1;
        if (DAT_UnitsState.units[uVar10].updateTickTracker < 0x21) {
          return;
        }
        DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
        return;
      }
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar10].animationSpeed = 2;
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field378_0x79c8[DAT_UnitsState.units[uVar10].animationCycleNumber];
      DAT_UnitsState.units[uVar10].animationFrame = iVar9;
      if (iVar9 < 1) {
        DAT_UnitsState.units[uVar10].gfxNumber =
             DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0x171;
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      bVar11 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar10].gfxNumber =
           DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 0x169 + iVar9 * 8;
      if (bVar11) {
        return;
      }
    }
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
LAB_0056c36a:
    DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
    return;
  }
  DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
  DAT_UnitsState.units[uVar10].animationSpeed = 2;
  sVar7 = DAT_UnitsState.units[uVar10].substate;
  if (sVar7 == 0) {
    iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field370_0x75e4[DAT_UnitsState.units[uVar10].animationCycleNumber];
LAB_0056be7f:
    DAT_UnitsState.units[uVar10].animationFrame = iVar9;
  }
  else {
    if (sVar7 == 1) {
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field371_0x76d4[DAT_UnitsState.units[uVar10].animationCycleNumber];
      goto LAB_0056be7f;
    }
    if (sVar7 == 2) {
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field372_0x774c[DAT_UnitsState.units[uVar10].animationCycleNumber];
      goto LAB_0056be7f;
    }
    if (sVar7 == 3) {
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field373_0x77bc[DAT_UnitsState.units[uVar10].animationCycleNumber];
      goto LAB_0056be7f;
    }
    if (sVar7 == 4) {
      iVar9 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field374_0x7834[DAT_UnitsState.units[uVar10].animationCycleNumber];
      goto LAB_0056be7f;
    }
  }
  iVar9 = DAT_UnitsState.units[uVar10].animationFrame;
  if (iVar9 < 1) {
    DAT_UnitHasBecomeIdle = 1;
LAB_0056beaa:
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    psVar3 = &DAT_UnitsState.units[uVar10].substate;
    *psVar3 = *psVar3 + 1;
    if (4 < DAT_UnitsState.units[uVar10].substate) {
      DAT_UnitsState.units[uVar10].substate = 0;
    }
    DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
  }
  else {
    bVar11 = DAT_UnitHasBecomeIdle != 0;
    DAT_UnitsState.units[uVar10].gfxNumber = iVar9 + 0x198;
    if (bVar11) goto LAB_0056beaa;
  }
  if (DAT_UnitsState.units[sVar5].state.generic != US_IDLEUnk) {
    return;
  }
  DAT_UnitsState.units[uVar10].state.generic = US_RELOAD_WEAPONUnk;
  Map::Units::UnitsState::setDestinationForUnit
            (&DAT_UnitsState,uVar10,(int)DAT_UnitsState.units[sVar5].x,
             (int)DAT_UnitsState.units[sVar5].y,0);
LAB_0056bf04:
  Map::Units::UnitsState::changeDestinationByAmount(&DAT_UnitsState,DAT_CurrentUnitSlotID,1);
  return;
}


