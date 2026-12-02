
// ================= _HoldStrong::Global::UpdateHovel @ 00410ca0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateHovel(void)

{
  int buildingID;
  
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[buildingID].spriteID =
       DAT_BuildingDefinedData.DAT_SomeSpriteArray1
       [(short)DAT_BuildingsState.buildings[buildingID].hovelVisualStyle];
  if (DAT_BuildingsState.buildings[buildingID].oldVisualActiveState == -1) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    buildingID = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState = 0;
  }
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,buildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  return;
}


// ================= _HoldStrong::Global::UpdateGranary @ 00415110 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateGranary(void)

{
  int *piVar1;
  short *psVar2;
  short sVar3;
  bool bVar4;
  int buildingID;
  uint uVar5;
  int iVar6;
  char cVar7;
  int iVar8;
  int iVar9;
  int iVar10;
  int local_1c;
  int local_18;
  int local_14;
  int local_c;
  int local_8;
  
  iVar8 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  bVar4 = false;
  local_1c = 0;
  local_8 = 0;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  if ((((((byte)DAT_GameCore.mapTimeInTicks & 3) == 0) && (DAT_GameCore.gameMode_2 != GM_EDITOR)) &&
      (DAT_GameCore.gameMode_2 != GM_SIEGE_THAT)) &&
     (DAT_GameState.playerDataArray[iVar8].someCountdown01 == 0)) {
    iVar9 = DAT_GameState.playerDataArray[iVar8].startResources[10];
    if ((0 < iVar9) &&
       (uVar5 = Map::Buildings::BuildingsState::computeResourceSumForBuilding
                          (&DAT_BuildingsState,DAT_CurrentBuildingID), (int)uVar5 < 0xfa)) {
      bVar4 = true;
      piVar1 = DAT_GameState.playerDataArray[iVar8].currentResources + 10;
      *piVar1 = *piVar1 + 1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceBread;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar8].startResources[10] = iVar9 + -1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
    }
    iVar9 = DAT_GameState.playerDataArray[iVar8].startResources[0xb];
    if ((0 < iVar9) &&
       (uVar5 = Map::Buildings::BuildingsState::computeResourceSumForBuilding
                          (&DAT_BuildingsState,buildingID), (int)uVar5 < 0xfa)) {
      DAT_GameState.playerDataArray[iVar8].startResources[0xb] = iVar9 + -1;
      piVar1 = DAT_GameState.playerDataArray[iVar8].currentResources + 0xb;
      *piVar1 = *piVar1 + 1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceCheese;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
      bVar4 = true;
    }
    if ((0 < DAT_GameState.playerDataArray[iVar8].startResources[0xc]) &&
       (uVar5 = Map::Buildings::BuildingsState::computeResourceSumForBuilding
                          (&DAT_BuildingsState,buildingID), (int)uVar5 < 0xfa)) {
      iVar9 = DAT_GameState.playerDataArray[iVar8].startResources[0xc];
      piVar1 = DAT_GameState.playerDataArray[iVar8].currentResources + 0xc;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar8].startResources[0xc] = iVar9 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceMeat;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
      bVar4 = true;
    }
    if ((DAT_GameState.playerDataArray[iVar8].startResources[0xd] < 1) ||
       (uVar5 = Map::Buildings::BuildingsState::computeResourceSumForBuilding
                          (&DAT_BuildingsState,buildingID), 0xf9 < (int)uVar5)) {
      if (!bVar4) goto LAB_004152e5;
    }
    else {
      iVar9 = DAT_GameState.playerDataArray[iVar8].startResources[0xd];
      piVar1 = DAT_GameState.playerDataArray[iVar8].currentResources + 0xd;
      *piVar1 = *piVar1 + 1;
      DAT_GameState.playerDataArray[iVar8].startResources[0xd] = iVar9 + -1;
      piVar1 = &DAT_BuildingsState.buildings[buildingID].resourceApple;
      *piVar1 = *piVar1 + 1;
      DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown = 100;
    }
    Map::Buildings::BuildingsState::countPlayerResources(&DAT_BuildingsState,iVar8);
  }
LAB_004152e5:
  uVar5 = Map::Buildings::BuildingsState::computeResourceSumForBuilding
                    (&DAT_BuildingsState,buildingID);
  if ((int)uVar5 < 0xe6) {
    DAT_GameState.playerDataArray[iVar8].granaryIsAlmostFilledUp = FALSE;
  }
  if ((DAT_GameState.mapAndTime.playerTeams[iVar8] ==
       DAT_GameState.mapAndTime.playerTeams[DAT_GameSynchronyState.currentPlayerSlotID]) ||
     ((sVar3 = DAT_BuildingsState.buildings[buildingID].owner,
      DAT_GameSynchronyState.currentPlayerFullIDArray[sVar3] == -1 &&
      (DAT_GameSynchronyState.currentAIArray[sVar3] != 0)))) {
    if (DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown == 0) {
      if (DAT_BuildingsState.isFirstTickInLoop != FALSE) {
        DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 0;
      }
    }
    else {
      DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 1;
      psVar2 = &DAT_BuildingsState.buildings[buildingID].resourceRelatedCountDown;
      *psVar2 = *psVar2 + -1;
    }
    Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,buildingID);
  }
  DAT_BuildingsState.buildings[buildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[buildingID].field20_0x38 = 0;
  DAT_BuildingsState.buildings[buildingID].field21_0x3c = 0;
  DAT_BuildingsState.buildings[buildingID].field22_0x40 = 0;
  DAT_BuildingsState.buildings[buildingID].field23_0x44 = 0;
  DAT_BuildingsState.buildings[buildingID].field29_0x5c = 0;
  DAT_BuildingsState.buildings[buildingID].shouldRenderRoof = 0;
  DAT_BuildingsState.buildings[buildingID].shouldRenderSomeOverlay = 0;
  DAT_BuildingsState.buildings[buildingID].field32_0x68 = 0;
  DAT_BuildingsState.buildings[buildingID].field33_0x6c = 0;
  sVar3 = DAT_GameState.playerDataArray[iVar8].isFoodTypeBanned[0];
  DAT_BuildingsState.buildings[buildingID].field34_0x70 = 0;
  DAT_BuildingsState.buildings[buildingID].field35_0x74 = 0;
  DAT_BuildingsState.buildings[buildingID].field36_0x78 = 0;
  DAT_BuildingsState.buildings[buildingID].field37_0x7c = 0;
  DAT_BuildingsState.buildings[buildingID].ownerFlagFrame = 0;
  DAT_BuildingsState.buildings[buildingID].field39_0x84 = 0;
  DAT_BuildingsState.buildings[buildingID].field40_0x88 = 0;
  if ((sVar3 == 0) &&
     (local_8 = DAT_BuildingsState.buildings[buildingID].resourceBread, local_8 != 0)) {
    local_1c = local_8;
  }
  if (DAT_GameState.playerDataArray[iVar8].isFoodTypeBanned[1] == 0) {
    iVar9 = DAT_BuildingsState.buildings[buildingID].resourceCheese;
    if (iVar9 != 0) {
      local_1c = local_1c + iVar9;
    }
  }
  else {
    iVar9 = 0;
  }
  if (DAT_GameState.playerDataArray[iVar8].isFoodTypeBanned[2] == 0) {
    iVar10 = DAT_BuildingsState.buildings[buildingID].resourceMeat;
    if (iVar10 != 0) {
      local_1c = local_1c + iVar10;
    }
  }
  else {
    iVar10 = 0;
  }
  if (DAT_GameState.playerDataArray[iVar8].isFoodTypeBanned[3] == 0) {
    iVar6 = DAT_BuildingsState.buildings[buildingID].resourceApple;
    if (iVar6 != 0) {
      local_1c = local_1c + iVar6;
    }
  }
  else {
    iVar6 = 0;
  }
  piVar1 = &DAT_GameState.playerDataArray[iVar8].cheeseCount;
  *piVar1 = *piVar1 + iVar9;
  piVar1 = &DAT_GameState.playerDataArray[iVar8].appleCount;
  *piVar1 = *piVar1 + iVar6;
  piVar1 = &DAT_GameState.playerDataArray[iVar8].breadCount;
  *piVar1 = *piVar1 + local_8;
  piVar1 = &DAT_GameState.playerDataArray[iVar8].meatCount;
  *piVar1 = *piVar1 + iVar10;
  piVar1 = &DAT_GameState.playerDataArray[iVar8].totalFood;
  *piVar1 = *piVar1 + local_1c;
  local_c = DAT_BuildingsState.buildings[buildingID].resourceApple;
  local_14 = DAT_BuildingsState.buildings[buildingID].resourceMeat;
  local_18 = DAT_BuildingsState.buildings[buildingID].resourceCheese;
  iVar8 = DAT_BuildingsState.buildings[buildingID].resourceBread;
  if (DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive !=
      DAT_BuildingsState.buildings[buildingID].oldVisualActiveState) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    buildingID = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  if ((0 < local_c + local_14 + local_18 + iVar8) &&
     (DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive != 0)) {
    iVar9 = 1;
    DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 1;
    iVar10 = 0;
    do {
      cVar7 = 0 < iVar8;
      iVar6 = 0;
      if ((bool)cVar7) {
        iVar6 = iVar8;
      }
      if (iVar6 < local_18) {
        cVar7 = '\x02';
        iVar6 = local_18;
      }
      if (iVar6 < local_14) {
        cVar7 = '\x03';
        iVar6 = local_14;
      }
      if (iVar6 < local_c) {
        cVar7 = '\x04';
        iVar6 = local_c;
LAB_004155af:
        if (iVar6 < 9) goto LAB_004155bb;
        iVar6 = 8;
LAB_004155ed:
        local_c = local_c - iVar6;
        iVar9 = iVar6 + 0x98;
      }
      else {
        if (cVar7 == '\0') {
          return;
        }
        if (cVar7 == '\x01') {
          if (iVar6 < 0x21) goto LAB_004155bb;
          iVar8 = iVar8 + -0x20;
          iVar9 = 0x20;
        }
        else {
          if (cVar7 == '\x02') {
            if (0x10 < iVar6) {
              local_18 = local_18 + -0x10;
              iVar9 = 0xb0;
              goto LAB_004155f9;
            }
          }
          else if (cVar7 == '\x03') {
            if (0x10 < iVar6) {
              local_14 = local_14 + -0x10;
              iVar9 = 0xc0;
              goto LAB_004155f9;
            }
          }
          else if (cVar7 == '\x04') goto LAB_004155af;
LAB_004155bb:
          if (cVar7 == '\x01') {
            iVar8 = iVar8 - iVar6;
            iVar9 = iVar6;
          }
          else if (cVar7 == '\x02') {
            local_18 = local_18 - iVar6;
            iVar9 = iVar6 + 0xa0;
          }
          else if (cVar7 == '\x03') {
            local_14 = local_14 - iVar6;
            iVar9 = iVar6 + 0xb0;
          }
          else if (cVar7 == '\x04') goto LAB_004155ed;
        }
      }
LAB_004155f9:
      if (iVar10 == 0) {
        DAT_BuildingsState.buildings[buildingID].field20_0x38 = iVar9;
      }
      else if (iVar10 == 1) {
        DAT_BuildingsState.buildings[buildingID].field21_0x3c = iVar9;
      }
      else if (iVar10 == 2) {
        DAT_BuildingsState.buildings[buildingID].field22_0x40 = iVar9;
      }
      else if (iVar10 == 3) {
        DAT_BuildingsState.buildings[buildingID].field23_0x44 = iVar9;
      }
      else if (iVar10 == 4) {
        DAT_BuildingsState.buildings[buildingID].field29_0x5c = iVar9;
      }
      else if (iVar10 == 5) {
        DAT_BuildingsState.buildings[buildingID].shouldRenderRoof = iVar9;
      }
      else if (iVar10 == 6) {
        DAT_BuildingsState.buildings[buildingID].shouldRenderSomeOverlay = iVar9;
      }
      else if (iVar10 == 7) {
        DAT_BuildingsState.buildings[buildingID].field32_0x68 = iVar9;
      }
      else if (iVar10 == 8) {
        DAT_BuildingsState.buildings[buildingID].field33_0x6c = iVar9;
      }
      else if (iVar10 == 9) {
        DAT_BuildingsState.buildings[buildingID].field34_0x70 = iVar9;
      }
      else if (iVar10 == 10) {
        DAT_BuildingsState.buildings[buildingID].field35_0x74 = iVar9;
      }
      else if (iVar10 == 0xb) {
        DAT_BuildingsState.buildings[buildingID].field36_0x78 = iVar9;
      }
      else if (iVar10 == 0xc) {
        DAT_BuildingsState.buildings[buildingID].field37_0x7c = iVar9;
      }
      else if (iVar10 == 0xd) {
        DAT_BuildingsState.buildings[buildingID].ownerFlagFrame = iVar9;
      }
      else if (iVar10 == 0xe) {
        DAT_BuildingsState.buildings[buildingID].field39_0x84 = iVar9;
      }
      else if (iVar10 == 0xf) {
        DAT_BuildingsState.buildings[buildingID].field40_0x88 = iVar9;
      }
      iVar10 = iVar10 + 1;
    } while (iVar10 < 0x10);
  }
  return;
}


// ================= _HoldStrong::Global::UpdateInn @ 004156f0 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateInn(void)

{
  int *piVar1;
  short *psVar2;
  byte bVar3;
  short sVar4;
  int iVar5;
  short sVar6;
  int iVar7;
  int iVar8;
  int iVar9;
  
  iVar5 = DAT_CurrentBuildingID;
  sVar4 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 1;
  DAT_BuildingsState.buildings[iVar5].animationFrame = 0;
  DAT_BuildingsState.buildings[iVar5].displayOwnerFlag = 0;
  DAT_BuildingsState.buildings[iVar5].animationIncrement = 1;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar5);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar5 = DAT_CurrentBuildingID;
  iVar9 = DAT_CurrentBuildingID * 0x32c;
  iVar7 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workerID[0];
  if (iVar7 == 0) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive = 0;
  }
  else if ((DAT_BuildingsState.buildings[DAT_CurrentBuildingID].flagonsOfAleOrCheeseOrReleaseDogs ==
            0) && (DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field231_0x28a == 0)) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive = 0;
  }
  else {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive = 1;
  }
  sVar6 = DAT_BuildingsState.buildings[iVar5].buildingIsVisuallyActive;
  Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,iVar5);
  if (sVar6 == 0) {
    DAT_BuildingsState.buildings[iVar5].displayOwnerFlag = 0;
    DAT_BuildingsState.buildings[iVar5].renderAnimation = 0;
    DAT_BuildingsState.buildings[iVar5].campgroundVclock = 0;
    DAT_BuildingsState.buildings[iVar5].field25_0x4c = 0;
    DAT_BuildingsState.buildings[iVar5].field26_0x50 = 0;
    DAT_BuildingsState.buildings[iVar5].field27_0x54 = 0;
    DAT_BuildingsState.buildings[iVar5].field20_0x38 = 0;
    DAT_BuildingsState.buildings[iVar5].field21_0x3c = 0;
    DAT_BuildingsState.buildings[iVar5].field22_0x40 = 0;
    DAT_BuildingsState.buildings[iVar5].field23_0x44 = 0;
  }
  else {
    DAT_BuildingsState.buildings[iVar5].displayOwnerFlag = 1;
    DAT_BuildingsState.buildings[iVar5].field20_0x38 = 0;
    DAT_BuildingsState.buildings[iVar5].field21_0x3c = 0;
    DAT_BuildingsState.buildings[iVar5].field22_0x40 = 0;
    DAT_BuildingsState.buildings[iVar5].field23_0x44 = 0;
    bVar3 = DAT_BuildingDefinedData.field175_0x7da8
            [DAT_BuildingsState.buildings[iVar5].campgroundVclock];
    DAT_BuildingsState.buildings[iVar5].field20_0x38 = (int)(char)bVar3;
    if ((char)bVar3 == 0) {
      iVar8 = (int)(char)DAT_BuildingDefinedData.field175_0x7da8[0];
      DAT_BuildingsState.buildings[iVar5].campgroundVclock = 0;
      DAT_BuildingsState.buildings[iVar5].field20_0x38 = iVar8;
    }
    else if (DAT_BuildingsState.buildings[iVar5].animationActive != 0) {
      piVar1 = &DAT_BuildingsState.buildings[iVar5].campgroundVclock;
      *piVar1 = *piVar1 + 1;
    }
    DAT_BuildingsState.buildings[iVar5].field20_0x38 = 0;
    if (DAT_BuildingsState.buildings[iVar5].field231_0x28a == 0) {
      DAT_BuildingsState.buildings[iVar5].field21_0x3c =
           (int)(char)DAT_BuildingDefinedData.field173_0x7c94
                      [DAT_BuildingsState.buildings[iVar5].field25_0x4c];
    }
    else {
      DAT_BuildingsState.buildings[iVar5].field21_0x3c =
           (int)(char)DAT_BuildingDefinedData.field174_0x7d1c
                      [DAT_BuildingsState.buildings[iVar5].field25_0x4c];
    }
    if (DAT_BuildingsState.buildings[iVar5].field21_0x3c == 0) {
      iVar8 = (int)(char)DAT_BuildingDefinedData.field173_0x7c94[0];
      DAT_BuildingsState.buildings[iVar5].field25_0x4c = 0;
      DAT_BuildingsState.buildings[iVar5].field21_0x3c = iVar8;
    }
    else if (DAT_BuildingsState.buildings[iVar5].animationActive != 0) {
      piVar1 = &DAT_BuildingsState.buildings[iVar5].field25_0x4c;
      *piVar1 = *piVar1 + 1;
    }
    if (DAT_UnitsState.units[iVar7].state.generic == US_AIM_WEAPONUnk) {
      bVar3 = DAT_BuildingDefinedData.field172_0x7c3c
              [DAT_BuildingsState.buildings[iVar5].field26_0x50];
      DAT_BuildingsState.buildings[iVar5].field22_0x40 = (int)(char)bVar3;
      if ((char)bVar3 == 0) {
        iVar8 = (int)(char)DAT_BuildingDefinedData.field172_0x7c3c[0];
        DAT_BuildingsState.buildings[iVar5].field26_0x50 = 0;
        DAT_BuildingsState.buildings[iVar5].field22_0x40 = iVar8;
      }
      else if (DAT_BuildingsState.buildings[iVar5].animationActive != 0) {
        piVar1 = &DAT_BuildingsState.buildings[iVar5].field26_0x50;
        *piVar1 = *piVar1 + 1;
      }
    }
    sVar6 = DAT_BuildingsState.buildings[iVar5].field231_0x28a;
    if (sVar6 != 0) {
      sVar6 = sVar6 + -1;
      DAT_BuildingsState.buildings[iVar5].field231_0x28a = sVar6;
      if (sVar6 == 0) {
        Game::GameStateStructures::spawnDrunkard(&DAT_GameState,DAT_CurrentBuildingID);
      }
      iVar5 = DAT_CurrentBuildingID;
      iVar9 = DAT_CurrentBuildingID * 0x32c;
      bVar3 = DAT_BuildingDefinedData.field176_0x7dcc
              [DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field27_0x54];
      DAT_BuildingsState.buildings[DAT_CurrentBuildingID].field23_0x44 = (int)(char)bVar3;
      if ((char)bVar3 == 0) {
        iVar8 = (int)(char)DAT_BuildingDefinedData.field176_0x7dcc[0];
        DAT_BuildingsState.buildings[iVar5].field27_0x54 = 0;
        DAT_BuildingsState.buildings[iVar5].field23_0x44 = iVar8;
      }
      else if (DAT_BuildingsState.buildings[iVar5].animationActive != 0) {
        piVar1 = &DAT_BuildingsState.buildings[iVar5].field27_0x54;
        *piVar1 = *piVar1 + 1;
      }
    }
  }
  if (0 < *(short *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar9 + -0x1a)) {
    if ((iVar7 != 0) &&
       (psVar2 = (short *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers +
                          iVar9 + -0x18), *psVar2 = *psVar2 + 1,
       DAT_GameState.playerDataArray[sVar4].aleRate <=
       (int)*(short *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar9 + -0x18)))
    {
      *(undefined2 *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar9 + -0x18) =
           0;
      psVar2 = (short *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar9 + -0x1a)
      ;
      *psVar2 = *psVar2 + -1;
    }
    if ((0 < *(short *)((int)DAT_BuildingsState.buildings[0].quarryLinkedOxTethers + iVar9 + -0x1a))
       && (*(short *)((int)DAT_BuildingsState.buildings[0].workerID + iVar9) != 0)) {
      piVar1 = &DAT_GameState.playerDataArray[sVar4].workingInnsCount;
      *piVar1 = *piVar1 + 1;
    }
  }
  sVar6 = *(short *)((int)&DAT_BuildingsState.buildings[0].buildingIsVisuallyActive + iVar9);
  piVar1 = &DAT_GameState.playerDataArray[sVar4].countInns;
  *piVar1 = *piVar1 + 1;
  if (sVar6 != *(short *)((int)DAT_BuildingsState.buildings[0].resourceArray_resourceTypePlus1 +
                         iVar9 + -0x52)) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,DAT_CurrentBuildingID);
    iVar9 = DAT_CurrentBuildingID * 0x32c;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].displayOwnerFlag + iVar9) = 1;
    piVar1 = (int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9);
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) / 2] < '\x01')
    {
      *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) = 0;
    }
    *(int *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar9) =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [*(int *)((int)&DAT_BuildingsState.buildings[0].ownerFlagFrame + iVar9) / 2];
    return;
  }
  *(undefined4 *)((int)&DAT_BuildingsState.buildings[0].field39_0x84 + iVar9) = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateApothecary @ 00415a80 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateApothecary(void)

{
  int *piVar1;
  int iVar2;
  int iVar3;
  
  iVar2 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar2);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar2 = DAT_CurrentBuildingID;
  iVar3 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workerID[0];
  if ((iVar3 == 0) || (DAT_UnitsState.units[iVar3].state.generic != 2)) {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive = 0;
    DAT_BuildingsState.buildings[iVar2].renderAnimation = 0;
    DAT_BuildingsState.buildings[iVar2].animationIndex = 0;
  }
  else {
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive = 1;
    DAT_BuildingsState.buildings[iVar2].renderAnimation = 1;
  }
  Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,iVar2);
  DAT_BuildingsState.buildings[iVar2].animationIncrement = 1;
  if ((char)DAT_BuildingDefinedData.field171_0x7bd4
            [DAT_BuildingsState.buildings[iVar2].animationIndex] < '\0') {
    DAT_BuildingsState.buildings[iVar2].animationIndex = 0;
    piVar1 = &DAT_BuildingsState.buildings[iVar2].field13_0x28;
    *piVar1 = *piVar1 + 1;
    DAT_BuildingsState.buildings[iVar2].field14_0x2c = 1;
  }
  else {
    DAT_BuildingsState.buildings[iVar2].field14_0x2c = 0;
  }
  DAT_BuildingsState.buildings[iVar2].animationFrame =
       (int)(char)DAT_BuildingDefinedData.field171_0x7bd4
                  [DAT_BuildingsState.buildings[iVar2].animationIndex];
  if (DAT_BuildingsState.buildings[iVar2].buildingIsVisuallyActive !=
      DAT_BuildingsState.buildings[iVar2].oldVisualActiveState) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,iVar2);
    iVar2 = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_BuildingsState.buildings[iVar2].displayOwnerFlag = 1;
    piVar1 = &DAT_BuildingsState.buildings[iVar2].ownerFlagFrame;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [DAT_BuildingsState.buildings[iVar2].ownerFlagFrame / 2] < '\x01') {
      DAT_BuildingsState.buildings[iVar2].ownerFlagFrame = 0;
    }
    DAT_BuildingsState.buildings[iVar2].field39_0x84 =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [DAT_BuildingsState.buildings[iVar2].ownerFlagFrame / 2];
    return;
  }
  DAT_BuildingsState.buildings[iVar2].field39_0x84 = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateWheatFarm @ 00416540 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateWheatFarm(void)

{
  int *piVar1;
  short *psVar2;
  short sVar3;
  int iVar4;
  
  iVar4 = DAT_CurrentBuildingID;
  sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  piVar1 = &DAT_GameState.playerDataArray[sVar3].countFarms;
  *piVar1 = *piVar1 + 1;
  if (DAT_BuildingsState.buildings[iVar4].workers[0] == 0) {
    piVar1 = &DAT_GameState.playerDataArray[sVar3].farmsWithoutWorkers;
    *piVar1 = *piVar1 + 1;
  }
                    /* Two fire related functions. */
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar4);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar4 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  psVar2 = &DAT_BuildingsState.buildings[iVar4].growCounter;
  *psVar2 = *psVar2 + 1;
  if (0x96 < DAT_BuildingsState.buildings[iVar4].growCounter) {
    DAT_BuildingsState.buildings[iVar4].growCounter = 0;
    Map::Buildings::BuildingsState::growWheat(&DAT_BuildingsState,iVar4);
  }
  Map::Buildings::BuildingsState::updateWheatFieldTileGraphics(&DAT_BuildingsState,iVar4);
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_BuildingsState.buildings[iVar4].displayOwnerFlag = 1;
    piVar1 = &DAT_BuildingsState.buildings[iVar4].ownerFlagFrame;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [DAT_BuildingsState.buildings[iVar4].ownerFlagFrame / 2] < '\x01') {
      DAT_BuildingsState.buildings[iVar4].ownerFlagFrame = 0;
    }
    DAT_BuildingsState.buildings[iVar4].field39_0x84 =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [DAT_BuildingsState.buildings[iVar4].ownerFlagFrame / 2];
    return;
  }
  DAT_BuildingsState.buildings[iVar4].field39_0x84 = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateHopsFarm @ 00416630 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateHopsFarm(void)

{
  int *piVar1;
  short *psVar2;
  short sVar3;
  int iVar4;
  
  iVar4 = DAT_CurrentBuildingID;
  sVar3 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  piVar1 = &DAT_GameState.playerDataArray[sVar3].countFarms;
  *piVar1 = *piVar1 + 1;
  if (DAT_BuildingsState.buildings[iVar4].workers[0] == 0) {
    piVar1 = &DAT_GameState.playerDataArray[sVar3].farmsWithoutWorkers;
    *piVar1 = *piVar1 + 1;
  }
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar4);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar4 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  psVar2 = &DAT_BuildingsState.buildings[iVar4].growCounter;
  *psVar2 = *psVar2 + 1;
  if (400 < DAT_BuildingsState.buildings[iVar4].growCounter) {
    DAT_BuildingsState.buildings[iVar4].growCounter = 0;
    Map::Buildings::BuildingsState::growHops(&DAT_BuildingsState,iVar4);
  }
  Map::Buildings::BuildingsState::updateHopsFieldTileGraphics(&DAT_BuildingsState,iVar4);
  if (DAT_GameSynchronyState.currentGameMode != GM_SOLITARY) {
    DAT_BuildingsState.buildings[iVar4].displayOwnerFlag = 1;
    piVar1 = &DAT_BuildingsState.buildings[iVar4].ownerFlagFrame;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [DAT_BuildingsState.buildings[iVar4].ownerFlagFrame / 2] < '\x01') {
      DAT_BuildingsState.buildings[iVar4].ownerFlagFrame = 0;
    }
    DAT_BuildingsState.buildings[iVar4].field39_0x84 =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [DAT_BuildingsState.buildings[iVar4].ownerFlagFrame / 2];
    return;
  }
  DAT_BuildingsState.buildings[iVar4].field39_0x84 = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateAppleFarm @ 00416720 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateAppleFarm(void)

{
  int *piVar1;
  short sVar2;
  int iVar3;
  bool bVar4;
  
  iVar3 = DAT_CurrentBuildingID;
  sVar2 = DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  piVar1 = &DAT_GameState.playerDataArray[sVar2].countFarms;
  *piVar1 = *piVar1 + 1;
  if (DAT_BuildingsState.buildings[iVar3].workers[0] == 0) {
    piVar1 = &DAT_GameState.playerDataArray[sVar2].farmsWithoutWorkers;
    *piVar1 = *piVar1 + 1;
  }
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar3);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar3 = DAT_CurrentBuildingID;
  bVar4 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  if (bVar4) {
    DAT_BuildingsState.buildings[iVar3].displayOwnerFlag = 1;
    piVar1 = &DAT_BuildingsState.buildings[iVar3].ownerFlagFrame;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [DAT_BuildingsState.buildings[iVar3].ownerFlagFrame / 2] < '\x01') {
      DAT_BuildingsState.buildings[iVar3].ownerFlagFrame = 0;
    }
    DAT_BuildingsState.buildings[iVar3].field39_0x84 =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [DAT_BuildingsState.buildings[iVar3].ownerFlagFrame / 2];
    return;
  }
  DAT_BuildingsState.buildings[iVar3].field39_0x84 = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateDairyFarm @ 004167e0 =================

/* WARNING: Type propagation algorithm not settling */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateDairyFarm(void)

{
  byte *pbVar1;
  byte bVar2;
  uint uVar3;
  int iVar4;
  int iVar5;
  int iVar6;
  int *piVar7;
  int iVar8;
  short sVar9;
  short *psVar10;
  int iVar11;
  
  iVar8 = DAT_CurrentBuildingID;
  iVar6 = (int)DAT_BuildingsState.buildings[DAT_CurrentBuildingID].owner;
  piVar7 = &DAT_GameState.playerDataArray[iVar6].countFarms;
  *piVar7 = *piVar7 + 1;
  if (DAT_BuildingsState.buildings[iVar8].workers[0] == 0) {
    piVar7 = &DAT_GameState.playerDataArray[iVar6].farmsWithoutWorkers;
    *piVar7 = *piVar7 + 1;
  }
  if ('\0' < (char)DAT_BuildingsState.buildings[iVar8].numberOfAnimals) {
    DAT_GameState.playerDataArray[iVar6].someResourceCounter = 0;
  }
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,iVar8);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar8 = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar8].displayOwnerFlag =
       (uint)(DAT_BuildingsState.buildings[iVar8].workers[0] != 0);
  piVar7 = &DAT_BuildingsState.buildings[iVar8].field28_0x58;
  *piVar7 = *piVar7 + 1;
  if (1 < DAT_BuildingsState.buildings[iVar8].field28_0x58) {
    DAT_BuildingsState.buildings[iVar8].field28_0x58 = 0;
    piVar7 = &DAT_BuildingsState.buildings[iVar8].campgroundVclock;
    *piVar7 = *piVar7 + 1;
    piVar7 = &DAT_BuildingsState.buildings[iVar8].field25_0x4c;
    *piVar7 = *piVar7 + 1;
    piVar7 = &DAT_BuildingsState.buildings[iVar8].field26_0x50;
    *piVar7 = *piVar7 + 1;
    piVar7 = &DAT_BuildingsState.buildings[iVar8].field27_0x54;
    *piVar7 = *piVar7 + 1;
  }
  sVar9 = DAT_BuildingsState.buildings[iVar8].flagonsOfAleOrCheeseOrReleaseDogs;
  if (sVar9 != 0) {
    DAT_BuildingsState.buildings[iVar8].flagonsOfAleOrCheeseOrReleaseDogs = sVar9 + -1;
  }
  if (DAT_BuildingsState.buildings[iVar8].workers[0] == 0) {
    DAT_BuildingsState.buildings[iVar8].outpostRelatedUnk4 = 0;
    DAT_BuildingsState.buildings[iVar8].field241_0x298 = 0;
    DAT_BuildingsState.buildings[iVar8].campgroundVclock = 0;
    DAT_BuildingsState.buildings[iVar8].field25_0x4c = 0;
    DAT_BuildingsState.buildings[iVar8].field26_0x50 = 0;
    DAT_BuildingsState.buildings[iVar8].field20_0x38 = 0;
    DAT_BuildingsState.buildings[iVar8].field21_0x3c = 0;
    DAT_BuildingsState.buildings[iVar8].field22_0x40 = 0;
    DAT_BuildingsState.buildings[iVar8].field23_0x44 = 0;
    goto LAB_00416a00;
  }
  bVar2 = DAT_BuildingsState.buildings[iVar8].field241_0x298;
  if (bVar2 == 0) {
    if (((char)DAT_BuildingsState.buildings[iVar8].numberOfAnimals < '\x03') &&
       (DAT_BuildingsState.buildings[iVar8].flagonsOfAleOrCheeseOrReleaseDogs == 0)) {
      psVar10 = &DAT_BuildingsState.buildings[iVar8].outpostRelatedUnk4;
      *psVar10 = *psVar10 + 1;
      if (400 < DAT_BuildingsState.buildings[iVar8].outpostRelatedUnk4) {
        DAT_BuildingsState.buildings[iVar8].field241_0x298 = 1;
        DAT_BuildingsState.buildings[iVar8].outpostRelatedUnk4 = 0;
        DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0x20;
      }
    }
    else if ((DAT_BuildingsState.buildings[iVar8].resourceCheese == 0) &&
            (psVar10 = &DAT_BuildingsState.buildings[iVar8].outpostRelatedUnk4,
            *psVar10 = *psVar10 + 1, 400 < DAT_BuildingsState.buildings[iVar8].outpostRelatedUnk4))
    {
      pbVar1 = &DAT_BuildingsState.buildings[iVar8].field242_0x299;
      *pbVar1 = *pbVar1 + 1;
      if ('\x03' < (char)DAT_BuildingsState.buildings[iVar8].field242_0x299) {
        DAT_BuildingsState.buildings[iVar8].field242_0x299 = 1;
      }
      bVar2 = DAT_BuildingsState.buildings[iVar8].field242_0x299;
      iVar6 = (int)DAT_BuildingsState.buildings[iVar8].workerID[(char)bVar2];
      if (iVar6 == 0) {
        return;
      }
      if (DAT_UnitsState.units[iVar6].uid !=
          DAT_BuildingsState.buildings[iVar8].workerUID[(char)bVar2]) {
        return;
      }
      DAT_BuildingsState.buildings[iVar8].outpostRelatedUnk4 = 0;
      DAT_BuildingsState.buildings[iVar8].field241_0x298 = 3;
      DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0x20;
      DAT_UnitsState.units[iVar6].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[iVar6].animationCycleNumber = 0;
      DAT_UnitsState.units[iVar6].engineerManningSiegeStateRef_checkType = 1;
    }
    goto LAB_00416a00;
  }
  if (bVar2 == 1) {
    DAT_BuildingsState.buildings[iVar8].field20_0x38 = 0x46;
    psVar10 = &DAT_BuildingsState.buildings[iVar8].field66_0xbe;
    *psVar10 = *psVar10 + -1;
    if (DAT_BuildingsState.buildings[iVar8].field66_0xbe < 1) {
      DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0;
      DAT_BuildingsState.buildings[iVar8].campgroundVclock = 0;
      DAT_BuildingsState.buildings[iVar8].field241_0x298 = 2;
    }
    goto LAB_00416a00;
  }
  if (bVar2 != 2) {
    if (bVar2 == 3) {
      DAT_BuildingsState.buildings[iVar8].field20_0x38 = 0x10;
      DAT_BuildingsState.buildings[iVar8].field21_0x3c = 0x1c;
      psVar10 = &DAT_BuildingsState.buildings[iVar8].field66_0xbe;
      *psVar10 = *psVar10 + -1;
      if (DAT_BuildingsState.buildings[iVar8].field66_0xbe < 1) {
        DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0;
        DAT_BuildingsState.buildings[iVar8].campgroundVclock = 0;
        DAT_BuildingsState.buildings[iVar8].field25_0x4c = 0;
        DAT_BuildingsState.buildings[iVar8].field241_0x298 = 4;
      }
    }
    else if (bVar2 == 4) {
      if (DAT_BuildingDefinedData.field145_0x6f04[DAT_BuildingsState.buildings[iVar8].field25_0x4c]
          == 0) {
        DAT_BuildingsState.buildings[iVar8].field22_0x40 = 0x30;
        DAT_BuildingsState.buildings[iVar8].field20_0x38 = 0x10;
        psVar10 = &DAT_BuildingsState.buildings[iVar8].field66_0xbe;
        *psVar10 = *psVar10 + 1;
        if (0x1f < DAT_BuildingsState.buildings[iVar8].field66_0xbe) {
          DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0x20;
          DAT_BuildingsState.buildings[iVar8].field241_0x298 = 5;
          DAT_BuildingsState.buildings[iVar8].field20_0x38 = 0;
          DAT_BuildingsState.buildings[iVar8].campgroundVclock = 0;
          DAT_BuildingsState.buildings[iVar8].field21_0x3c = 0;
          DAT_BuildingsState.buildings[iVar8].field25_0x4c = 0;
          DAT_BuildingsState.buildings[iVar8].field26_0x50 = 0;
        }
      }
      else {
        DAT_BuildingsState.buildings[iVar8].field20_0x38 =
             (int)(char)DAT_BuildingDefinedData.field144_0x6c6c
                        [DAT_BuildingsState.buildings[iVar8].campgroundVclock];
        DAT_BuildingsState.buildings[iVar8].field21_0x3c =
             (char)DAT_BuildingDefinedData.field145_0x6f04
                   [DAT_BuildingsState.buildings[iVar8].field25_0x4c] + 0x10;
        DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0;
        iVar6 = DAT_BuildingsState.buildings[iVar8].field25_0x4c;
        if ((iVar6 / 0xc < 0x1e) && (iVar6 % 0xc == 10)) {
          Audio::SFX::SFXState::playSFXAtLocation
                    (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar8].x,
                     (int)(short)DAT_BuildingsState.buildings[iVar8].y,FX_COW_MILK);
          iVar8 = DAT_CurrentBuildingID;
        }
      }
      if (DAT_BuildingsState.buildings[iVar8].field25_0x4c == 0x170) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar8].x,
                   (int)(short)DAT_BuildingsState.buildings[iVar8].y,FX_MILK_POUR);
        iVar8 = DAT_CurrentBuildingID;
      }
    }
    else if (bVar2 == 5) {
      if (DAT_BuildingDefinedData.field146_0x70c4[DAT_BuildingsState.buildings[iVar8].field26_0x50]
          == 0) {
        DAT_BuildingsState.buildings[iVar8].field22_0x40 = 0x36;
        DAT_BuildingsState.buildings[iVar8].field241_0x298 = 6;
        DAT_BuildingsState.buildings[iVar8].field26_0x50 = 0;
      }
      else {
        DAT_BuildingsState.buildings[iVar8].field22_0x40 =
             (char)DAT_BuildingDefinedData.field146_0x70c4
                   [DAT_BuildingsState.buildings[iVar8].field26_0x50] + 0x2f;
        DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0;
      }
    }
    else if (bVar2 == 6) {
      DAT_BuildingsState.buildings[iVar8].field22_0x40 = 0;
      DAT_BuildingsState.buildings[iVar8].field23_0x44 = 0x37;
      DAT_BuildingsState.buildings[iVar8].resourceCheese = 1;
      DAT_BuildingsState.buildings[iVar8].field241_0x298 = 0;
    }
    else {
      DAT_BuildingsState.buildings[iVar8].campgroundVclock = 0;
      DAT_BuildingsState.buildings[iVar8].field20_0x38 = 0;
      DAT_BuildingsState.buildings[iVar8].field25_0x4c = 0;
      DAT_BuildingsState.buildings[iVar8].field21_0x3c = 0;
      DAT_BuildingsState.buildings[iVar8].field26_0x50 = 0;
      DAT_BuildingsState.buildings[iVar8].field22_0x40 = 0;
    }
    goto LAB_00416a00;
  }
  if (DAT_BuildingDefinedData.field143_0x6b64[DAT_BuildingsState.buildings[iVar8].campgroundVclock]
      != 0x18) {
    DAT_BuildingsState.buildings[iVar8].field20_0x38 =
         (char)DAT_BuildingDefinedData.field143_0x6b64
               [DAT_BuildingsState.buildings[iVar8].campgroundVclock] + 0x37;
    DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0;
    goto LAB_00416a00;
  }
  psVar10 = &DAT_BuildingsState.buildings[iVar8].field66_0xbe;
  *psVar10 = *psVar10 + 1;
  if (DAT_BuildingsState.buildings[iVar8].field66_0xbe < 0x20) goto LAB_00416a00;
  DAT_BuildingsState.buildings[iVar8].field66_0xbe = 0x20;
  psVar10 = DAT_BuildingsState.buildings[iVar8].workerID + 1;
  DAT_BuildingsState.buildings[iVar8].campgroundVclock = 0;
  iVar5 = DAT_CurrentBuildingID;
  if (*psVar10 == 0) {
    iVar11 = 0;
    iVar5 = iVar8;
  }
  else if (DAT_BuildingsState.buildings[iVar8].workerID[2] == 0) {
    iVar11 = 1;
    iVar5 = iVar8;
  }
  else if (DAT_BuildingsState.buildings[iVar8].workerID[3] == 0) {
    iVar11 = 2;
    iVar5 = iVar8;
  }
  else {
    iVar4 = 1;
    iVar11 = 0;
    piVar7 = DAT_BuildingsState.buildings[iVar8].workerUID;
    do {
      piVar7 = piVar7 + 1;
      if ((*piVar7 != DAT_UnitsState.units[*psVar10].uid) ||
         (DAT_UnitsState.units[*psVar10].logicalState == ULS_REMOVE)) {
        DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workerID[iVar4] = 0;
        iVar11 = iVar4 + -1;
        break;
      }
      iVar4 = iVar4 + 1;
      psVar10 = psVar10 + 1;
    } while (iVar4 < 4);
  }
  iVar5 = *(int *)(DAT_BuildingsState.buildings[iVar5].workers + iVar11 * 2 + 8);
  iVar5 = Map::Units::UnitsState::spawnUnit
                    (&DAT_UnitsState,iVar6,0,
                     (iVar5 - DAT_ViewportRenderState.translationMatrix
                              [DAT_ViewportRenderState.tileTranslationMatrix_YComponent[iVar5]].
                              addXgetTile) * 8,
                     DAT_ViewportRenderState.tileTranslationMatrix_YComponent[iVar5] * 8,
                     (int)DAT_BuildingsState.buildings[iVar8].terrainHeightUnk,UT_COW);
  iVar8 = DAT_CurrentBuildingID;
  if (iVar5 == 0) goto LAB_00416a00;
  piVar7 = &DAT_GameState.playerDataArray[iVar6].counter;
  *piVar7 = *piVar7 + 1;
  DAT_UnitsState.units[iVar5].workplaceBuildingUID = DAT_BuildingsState.buildings[iVar8].uid;
  DAT_UnitsState.units[iVar5].engineerManningSiegeStateRef_checkType = 0xff;
  DAT_UnitsState.units[iVar5].substate = -1;
  uVar3 = DAT_UnitsState.units[iVar5].fixedRng;
  DAT_UnitsState.units[iVar5].workplaceBuildingID_1 = (short)iVar8;
  DAT_UnitsState.units[iVar5].idInTribe = (short)iVar11;
  DAT_UnitsState.units[iVar5].state.generic = US_JESTER_ROAM_TO;
  DAT_UnitsState.units[iVar5].disappearFadeAlphaCountdown = 0x20;
  DAT_UnitsState.units[iVar5].facingDirection = (byte)uVar3 & 7;
  DAT_UnitsState.units[iVar5].animationCycleNumber = 0;
  sVar9 = (short)iVar5;
  if (iVar11 == 0) {
    iVar6 = DAT_UnitsState.units[iVar5].uid;
    DAT_BuildingsState.buildings[iVar8].workerID[1] = sVar9;
    DAT_BuildingsState.buildings[iVar8].workerUID[1] = iVar6;
    DAT_UnitsState.units[iVar5].workerIndex = 1;
LAB_00416d22:
    DAT_UnitsState.units[iVar5].buildingID = (short)iVar8;
  }
  else {
    if (iVar11 == 1) {
      iVar6 = DAT_UnitsState.units[iVar5].uid;
      DAT_BuildingsState.buildings[iVar8].workerID[2] = sVar9;
      DAT_BuildingsState.buildings[iVar8].workerUID[2] = iVar6;
      DAT_UnitsState.units[iVar5].workerIndex = 2;
      goto LAB_00416d22;
    }
    if (iVar11 == 2) {
      iVar6 = DAT_UnitsState.units[iVar5].uid;
      DAT_BuildingsState.buildings[iVar8].workerID[3] = sVar9;
      DAT_BuildingsState.buildings[iVar8].workerUID[3] = iVar6;
      DAT_UnitsState.units[iVar5].workerIndex = 3;
      goto LAB_00416d22;
    }
  }
  DAT_BuildingsState.buildings[iVar8].field241_0x298 = 0;
  DAT_BuildingsState.buildings[iVar8].field20_0x38 = 0;
LAB_00416a00:
  if (DAT_BuildingsState.field4_0x10 != 0) {
    Map::Buildings::BuildingsState::updateBuildingAreaTileGraphics(&DAT_BuildingsState,iVar8);
    iVar8 = DAT_CurrentBuildingID;
  }
  DAT_BuildingsState.buildings[iVar8].numberOfAnimals = 0;
  iVar6 = (int)DAT_BuildingsState.buildings[iVar8].workerID[1];
  if ((iVar6 == 0) ||
     (DAT_UnitsState.units[iVar6].uid != DAT_BuildingsState.buildings[iVar8].workerUID[1])) {
    DAT_BuildingsState.buildings[iVar8].workerID[1] = 0;
  }
  iVar6 = (int)DAT_BuildingsState.buildings[iVar8].workerID[2];
  if ((iVar6 == 0) ||
     (DAT_UnitsState.units[iVar6].uid != DAT_BuildingsState.buildings[iVar8].workerUID[2])) {
    DAT_BuildingsState.buildings[iVar8].workerID[2] = 0;
  }
  iVar6 = (int)DAT_BuildingsState.buildings[iVar8].workerID[3];
  if ((iVar6 == 0) ||
     (DAT_UnitsState.units[iVar6].uid != DAT_BuildingsState.buildings[iVar8].workerUID[3])) {
    DAT_BuildingsState.buildings[iVar8].workerID[3] = 0;
  }
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    DAT_BuildingsState.buildings[iVar8].field39_0x84 = 0;
    return;
  }
  DAT_BuildingsState.buildings[iVar8].displayOwnerFlag = 1;
  piVar7 = &DAT_BuildingsState.buildings[iVar8].ownerFlagFrame;
  *piVar7 = *piVar7 + 1;
  if ((char)DAT_BuildingDefinedData.field177_0x7e1c
            [DAT_BuildingsState.buildings[iVar8].ownerFlagFrame / 2] < '\x01') {
    DAT_BuildingsState.buildings[iVar8].ownerFlagFrame = 0;
  }
  DAT_BuildingsState.buildings[iVar8].field39_0x84 =
       (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                  [DAT_BuildingsState.buildings[iVar8].ownerFlagFrame / 2];
  return;
}


// ================= _HoldStrong::Global::UpdateMill @ 00416f80 =================

/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateMill(void)

{
  int *piVar1;
  byte bVar2;
  short sVar3;
  short sVar4;
  int buildingID;
  BOOLEnum BVar5;
  ushort uVar6;
  int iVar7;
  char cVar8;
  bool bVar9;
  
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation =
       (ushort)(DAT_BuildingsState.buildings[DAT_CurrentBuildingID].workers[0] != 0);
  DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 1;
  piVar1 = &DAT_BuildingsState.buildings[buildingID].field28_0x58;
  *piVar1 = *piVar1 + 1;
  iVar7 = DAT_BuildingsState.buildings[buildingID].field28_0x58;
  if (1 < iVar7) {
    DAT_BuildingsState.buildings[buildingID].field28_0x58 = 0;
  }
  if (iVar7 == 1) {
    return;
  }
  cVar8 = DAT_BuildingsState.buildings[buildingID].workers[0] != 0;
  if (DAT_BuildingsState.buildings[buildingID].workers[1] != 0) {
    cVar8 = cVar8 + '\x01';
  }
  if (*(short *)&DAT_BuildingsState.buildings[buildingID].field_0x1bc != 0) {
    cVar8 = cVar8 + '\x01';
  }
  iVar7 = (int)DAT_BuildingsState.buildings[buildingID].unitID;
  if (iVar7 == 0) {
LAB_00417070:
    if (DAT_BuildingsState.buildings[buildingID].unitID != 0) goto LAB_00417079;
    DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 0;
  }
  else {
    if (DAT_UnitsState.units[iVar7].logicalState != ULS_NORMAL) {
      DAT_BuildingsState.buildings[buildingID].unitID = 0;
    }
    if (DAT_UnitsState.units[iVar7].unitType != UT_MILLER) {
      DAT_BuildingsState.buildings[buildingID].unitID = 0;
    }
    if (DAT_UnitsState.units[iVar7].state.generic != US_AIM_WEAPONUnk) {
      DAT_BuildingsState.buildings[buildingID].unitID = 0;
    }
    if (DAT_BuildingsState.buildings[buildingID].unitID == 0) {
      *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].killingPitField = 0;
      goto LAB_00417070;
    }
LAB_00417079:
    DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive = 1;
  }
  BVar5 = DAT_BuildingsState.isFirstTickInLoop;
  DAT_BuildingsState.isFirstTickInLoop = TRUE;
  Map::Buildings::BuildingsState::updateVisuallyActiveState(&DAT_BuildingsState,buildingID);
  sVar3 = DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive;
  DAT_BuildingsState.isFirstTickInLoop = BVar5;
  if (DAT_BuildingsState.buildings[buildingID].buildingIsVisuallyActive !=
      DAT_BuildingsState.buildings[buildingID].oldVisualActiveState) {
    Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
    buildingID = DAT_CurrentBuildingID;
    DAT_BuildingsState.buildings[DAT_CurrentBuildingID].oldVisualActiveState =
         DAT_BuildingsState.buildings[DAT_CurrentBuildingID].buildingIsVisuallyActive;
  }
  if (cVar8 == '\0') {
    DAT_BuildingsState.buildings[buildingID].field27_0x54 = 0;
    DAT_BuildingsState.buildings[buildingID].field23_0x44 = 1;
  }
  else {
    sVar4 = DAT_BuildingsState.buildings[buildingID].outpostRelatedUnk4;
    if (sVar4 < 1) {
      DAT_BuildingsState.buildings[buildingID].field27_0x54 = 0;
      DAT_BuildingsState.buildings[buildingID].field23_0x44 = 1;
    }
    else {
      uVar6 = sVar4 - 1;
      DAT_BuildingsState.buildings[buildingID].outpostRelatedUnk4 = uVar6;
      if ((short)uVar6 < 0x33) {
        if ((short)uVar6 < 0x1f) {
          if ((short)uVar6 < 0x15) {
            bVar9 = (uVar6 & 7) == 0;
          }
          else {
            bVar9 = (uVar6 & 3) == 0;
          }
        }
        else {
          bVar9 = (uVar6 & 1) == 0;
        }
        if (bVar9) goto LAB_0041713a;
      }
      else {
LAB_0041713a:
        piVar1 = &DAT_BuildingsState.buildings[buildingID].field27_0x54;
        *piVar1 = *piVar1 + 1;
      }
      if ((char)DAT_BuildingDefinedData.field134_0x6a1c
                [DAT_BuildingsState.buildings[buildingID].field27_0x54] < '\x01') {
        DAT_BuildingsState.buildings[buildingID].field27_0x54 = 0;
      }
      DAT_BuildingsState.buildings[buildingID].field23_0x44 =
           (int)(char)DAT_BuildingDefinedData.field134_0x6a1c
                      [DAT_BuildingsState.buildings[buildingID].field27_0x54];
    }
  }
  if (((cVar8 == '\0') || (sVar3 != 0)) ||
     (uVar6 = DAT_BuildingsState.buildings[buildingID].outpostRelatedUnk4, uVar6 == 0)) {
    DAT_BuildingsState.buildings[buildingID].campgroundVclock = 0;
    DAT_BuildingsState.buildings[buildingID].field20_0x38 = 0;
  }
  else {
    if ((short)uVar6 < 0x33) {
      if ((short)uVar6 < 0x1f) {
        if ((short)uVar6 < 0x15) {
          bVar9 = (uVar6 & 7) == 0;
        }
        else {
          bVar9 = (uVar6 & 3) == 0;
        }
      }
      else {
        bVar9 = (uVar6 & 1) == 0;
      }
      if (bVar9) goto LAB_004171bf;
    }
    else {
LAB_004171bf:
      piVar1 = &DAT_BuildingsState.buildings[buildingID].campgroundVclock;
      *piVar1 = *piVar1 + 1;
    }
    bVar2 = DAT_BuildingDefinedData.field135_0x6a2c
            [DAT_BuildingsState.buildings[buildingID].campgroundVclock];
    if ((char)bVar2 < '\x01') {
      DAT_BuildingsState.buildings[buildingID].campgroundVclock = 0;
    }
    DAT_BuildingsState.buildings[buildingID].field20_0x38 =
         (char)DAT_BuildingDefinedData.field135_0x6a2c
               [DAT_BuildingsState.buildings[buildingID].campgroundVclock] + 0xf;
    if ((char)bVar2 < '\x01') {
      *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].killingPitField = 0;
    }
  }
  if ((cVar8 == '\0') || (sVar3 == 0)) {
    DAT_BuildingsState.buildings[buildingID].field25_0x4c = 0;
    DAT_BuildingsState.buildings[buildingID].field21_0x3c = 0;
  }
  else {
    piVar1 = &DAT_BuildingsState.buildings[buildingID].field25_0x4c;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field136_0x6a3c
              [DAT_BuildingsState.buildings[buildingID].field25_0x4c] < '\x01') {
      DAT_BuildingsState.buildings[buildingID].field25_0x4c = 0;
    }
    DAT_BuildingsState.buildings[buildingID].field21_0x3c =
         (char)DAT_BuildingDefinedData.field136_0x6a3c
               [DAT_BuildingsState.buildings[buildingID].field25_0x4c] + 0x1e;
    DAT_BuildingsState.buildings[buildingID].field21_0x3c =
         (char)DAT_BuildingDefinedData.field134_0x6a1c
               [DAT_BuildingsState.buildings[buildingID].field27_0x54] + 0x1e;
  }
  if ((cVar8 == '\0') || (DAT_BuildingsState.buildings[buildingID].unitID == 0)) {
    DAT_BuildingsState.buildings[buildingID].field26_0x50 = 0;
    DAT_BuildingsState.buildings[buildingID].field22_0x40 = 0;
    if (DAT_BuildingsState.buildings[buildingID].outpostRelatedUnk4 == 0) {
      *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].killingPitField = 0;
    }
    goto LAB_00417366;
  }
  sVar3 = (short)DAT_BuildingsState.buildings[buildingID].killingPitField;
  if (sVar3 == 0) {
LAB_00417289:
    DAT_BuildingsState.buildings[buildingID].field26_0x50 = 0;
    DAT_BuildingsState.buildings[buildingID].field22_0x40 = 0x2e;
  }
  else {
    if (sVar3 == 1) {
      piVar1 = &DAT_BuildingsState.buildings[buildingID].field26_0x50;
      *piVar1 = *piVar1 + 1;
      bVar2 = DAT_BuildingDefinedData.field137_0x6a4c
              [DAT_BuildingsState.buildings[buildingID].field26_0x50];
      if ((char)bVar2 < '\x01') {
        DAT_BuildingsState.buildings[buildingID].field26_0x50 = 0;
      }
      iVar7 = (char)DAT_BuildingDefinedData.field137_0x6a4c
                    [DAT_BuildingsState.buildings[buildingID].field26_0x50] + 0x2d;
    }
    else {
      if (sVar3 != 2) {
        if (sVar3 != 3) goto LAB_00417366;
        goto LAB_00417289;
      }
      piVar1 = &DAT_BuildingsState.buildings[buildingID].field26_0x50;
      *piVar1 = *piVar1 + 1;
      bVar2 = DAT_BuildingDefinedData.field138_0x6ad4
              [DAT_BuildingsState.buildings[buildingID].field26_0x50];
      if ((char)bVar2 < '\x01') {
        DAT_BuildingsState.buildings[buildingID].field26_0x50 = 0;
      }
      iVar7 = (char)DAT_BuildingDefinedData.field138_0x6ad4
                    [DAT_BuildingsState.buildings[buildingID].field26_0x50] + 0x3d;
    }
    DAT_BuildingsState.buildings[buildingID].field22_0x40 = iVar7;
    if ('\0' < (char)bVar2) goto LAB_00417366;
  }
  sVar3 = (short)DAT_BuildingsState.buildings[buildingID].killingPitField;
  if (sVar3 == 0) {
    *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].killingPitField = 1;
  }
  else if (((sVar3 == 1) || (sVar3 == 2)) || (sVar3 == 3)) {
    *(undefined2 *)&DAT_BuildingsState.buildings[buildingID].killingPitField = 3;
  }
LAB_00417366:
  if (DAT_GameSynchronyState.currentGameMode == GM_SOLITARY) {
    DAT_BuildingsState.buildings[buildingID].field39_0x84 = 0;
    return;
  }
  DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 1;
  piVar1 = &DAT_BuildingsState.buildings[buildingID].ownerFlagFrame;
  *piVar1 = *piVar1 + 1;
  if ((char)DAT_BuildingDefinedData.field177_0x7e1c
            [DAT_BuildingsState.buildings[buildingID].ownerFlagFrame / 2] < '\x01') {
    DAT_BuildingsState.buildings[buildingID].ownerFlagFrame = 0;
  }
  DAT_BuildingsState.buildings[buildingID].field39_0x84 =
       (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                  [DAT_BuildingsState.buildings[buildingID].ownerFlagFrame / 2];
  return;
}


// ================= _HoldStrong::Global::UpdateBuildingShared2 @ 00417740 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBuildingShared2(void)

{
  int *piVar1;
  int iVar2;
  bool bVar3;
  
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar2 = DAT_CurrentBuildingID;
  bVar3 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  if (bVar3) {
    DAT_BuildingsState.buildings[iVar2].displayOwnerFlag = 1;
    piVar1 = &DAT_BuildingsState.buildings[iVar2].ownerFlagFrame;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [DAT_BuildingsState.buildings[iVar2].ownerFlagFrame / 2] < '\x01') {
      DAT_BuildingsState.buildings[iVar2].ownerFlagFrame = 0;
    }
    DAT_BuildingsState.buildings[iVar2].field39_0x84 =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [DAT_BuildingsState.buildings[iVar2].ownerFlagFrame / 2];
    return;
  }
  DAT_BuildingsState.buildings[iVar2].field39_0x84 = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateCathedral @ 004177e0 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateCathedral(void)

{
  int *piVar1;
  int buildingID;
  bool bVar2;
  
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  buildingID = DAT_CurrentBuildingID;
  bVar2 = DAT_GameSynchronyState.currentGameMode == GM_SOLITARY;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  if (bVar2) {
    DAT_BuildingsState.buildings[buildingID].field39_0x84 = 0;
  }
  else {
    DAT_BuildingsState.buildings[buildingID].displayOwnerFlag = 1;
    piVar1 = &DAT_BuildingsState.buildings[buildingID].ownerFlagFrame;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [DAT_BuildingsState.buildings[buildingID].ownerFlagFrame / 2] < '\x01') {
      DAT_BuildingsState.buildings[buildingID].ownerFlagFrame = 0;
    }
    DAT_BuildingsState.buildings[buildingID].field39_0x84 =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [DAT_BuildingsState.buildings[buildingID].ownerFlagFrame / 2];
  }
  if ((DAT_GameCore.gameMode_2 == GM_CAMPAIGN_MISSION) && (DAT_GameCore.missionNumber1to20 == 7)) {
    if ((DAT_BuildingsState.buildings[buildingID].maxHealth * 3) / 10 <
        (int)DAT_BuildingsState.buildings[buildingID].currentHealth) {
      DAT_BuildingsState.buildings[buildingID].field276_0x2da = 0;
    }
    else if ((DAT_BuildingsState.buildings[buildingID].field276_0x2da == 0) ||
            (DAT_BuildingsState.buildings[buildingID].spriteID != 0x11f)) {
      DAT_BuildingsState.buildings[buildingID].field276_0x2da = 1;
      DAT_BuildingsState.buildings[buildingID].spriteID = 0x11f;
      Map::TileMapState::updateBuildingGraphicsLayer(&DAT_TileMapState,buildingID);
      return;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdateBuildingShared1 @ 004180e0 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateBuildingShared1(void)

{
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateWellOrWaterpot @ 00418900 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateWellOrWaterpot(void)

{
  int *piVar1;
  int iVar2;
  bool bVar3;
  
  AI::AICState::addBuildingToTargetableBuildings(&DAT_AICState,DAT_CurrentBuildingID);
  Game::GameStateStructures::addBuildingInRegistry(&DAT_GameState,DAT_CurrentBuildingID);
  iVar2 = DAT_CurrentBuildingID;
  bVar3 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
  DAT_BuildingsState.buildings[DAT_CurrentBuildingID].renderAnimation = 0;
  DAT_BuildingsState.buildings[iVar2].animationIncrement = 0;
  DAT_BuildingsState.buildings[iVar2].displayOwnerFlag = 0;
  if (bVar3) {
    DAT_BuildingsState.buildings[iVar2].displayOwnerFlag = 1;
    piVar1 = &DAT_BuildingsState.buildings[iVar2].ownerFlagFrame;
    *piVar1 = *piVar1 + 1;
    if ((char)DAT_BuildingDefinedData.field177_0x7e1c
              [DAT_BuildingsState.buildings[iVar2].ownerFlagFrame / 2] < '\x01') {
      DAT_BuildingsState.buildings[iVar2].ownerFlagFrame = 0;
    }
    DAT_BuildingsState.buildings[iVar2].field39_0x84 =
         (int)(char)DAT_BuildingDefinedData.field177_0x7e1c
                    [DAT_BuildingsState.buildings[iVar2].ownerFlagFrame / 2];
    return;
  }
  DAT_BuildingsState.buildings[iVar2].field39_0x84 = 0;
  return;
}


// ================= _HoldStrong::Global::UpdateHealer @ 00540440 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateHealer(void)

{
  int *piVar1;
  byte *pbVar2;
  short *psVar3;
  UnitStateShort UVar4;
  short sVar5;
  byte bVar6;
  BOOLEnum BVar7;
  uint uVar8;
  uint uVar9;
  int iVar10;
  int iVar11;
  bool bVar12;
  undefined6 uVar13;
  
  uVar9 = DAT_CurrentUnitSlotID;
  iVar11 = DAT_CurrentUnitSlotID * 0x490;
  iVar10 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
  piVar1 = &DAT_GameState.playerDataArray[iVar10].healerCount;
  *piVar1 = *piVar1 + 1;
  DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
  if (1 < DAT_UnitsState.units[uVar9].field297_0x3f4) {
    DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
  }
  UVar4 = DAT_UnitsState.units[uVar9].state.generic;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar9].gfxNumber =
         DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 1;
    if (DAT_UnitsState.units[uVar9].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar9].goToRallyPoint == 0) {
        return;
      }
      DAT_UnitsState.units[uVar9].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    pbVar2 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
    *pbVar2 = *pbVar2 - 1;
    if (-1 < (char)*pbVar2) {
      return;
    }
    DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar9].isDisappearingUnk = 0;
    return;
  }
  if (UVar4 == US_IDLEUnk) {
    if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      iVar10 = Map::Entities::EntityState::somethingWithSeparateAreas1(&DAT_EntityState,uVar9);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar10 == 0) {
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetX_2,
                   (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetY_2,0);
        uVar9 = DAT_CurrentUnitSlotID;
        iVar11 = DAT_CurrentUnitSlotID * 0x490;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
      else {
        iVar11 = DAT_CurrentUnitSlotID * 0x490;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_AIM_WEAPONUnk;
        DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef = (short)iVar10
        ;
        DAT_UnitsState.units[uVar9].
        targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
             DAT_EntityState.entityArray[iVar10].uid;
        DAT_EntityState.entityArray[iVar10].velocityUnk = -10000;
      }
    }
    *(undefined4 *)((int)&DAT_UnitsState.units[0].animationSheetFrameOffset + iVar11) = 1;
    *(undefined4 *)((int)&DAT_UnitsState.units[0].field_0x30_animRelated + iVar11) = 0x10;
    BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
    if ((BVar7 != FALSE) &&
       (*(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + 0x60) == 0)) {
      iVar10 = Map::Entities::EntityState::somethingWithSeparateAreas1(&DAT_EntityState,uVar9);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar10 != 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_AIM_WEAPONUnk;
        DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef = (short)iVar10
        ;
        DAT_UnitsState.units[uVar9].
        targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
             DAT_EntityState.entityArray[iVar10].uid;
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
        DAT_EntityState.entityArray[iVar10].velocityUnk = -10000;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType = 2;
      DAT_UnitsState.units[uVar9].cachedState = 2;
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      return;
    }
LAB_00540655:
    uVar8 = DAT_GameState.mapAndTime.totalGameTicksUnk & 0x80000007;
    bVar12 = uVar8 == 0;
    if ((int)uVar8 < 0) {
      bVar12 = (uVar8 - 1 | 0xfffffff8) == 0xffffffff;
    }
    if ((bVar12) &&
       (iVar10 = Map::Entities::EntityState::somethingWithSeparateAreas1(&DAT_EntityState,uVar9),
       iVar10 != 0)) {
      Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(DAT_CurrentUnitSlotID);
      return;
    }
    return;
  }
  if (UVar4 != 2) {
    if (UVar4 == US_RELOAD_WEAPONUnk) {
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        iVar10 = Map::Units::UnitsState::computeLadderClimbPath(&DAT_UnitsState,uVar9,2,0,1);
        if (iVar10 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
          return;
        }
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
        return;
      }
      BVar7 = Map::Units::UnitsState::hasTunnelerNotFinishedDigging(&DAT_UnitsState,uVar9);
      if (BVar7 != FALSE) {
        iVar10 = Map::Entities::EntityState::somethingWithSeparateAreas1(&DAT_EntityState,uVar9);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar10 != 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_AIM_WEAPONUnk;
          DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef =
               (short)iVar10;
          DAT_UnitsState.units[uVar9].
          targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
               DAT_EntityState.entityArray[iVar10].uid;
          DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
          DAT_EntityState.entityArray[iVar10].velocityUnk = -10000;
          DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
        psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit;
        *psVar3 = *psVar3 + -1;
        if (DAT_UnitsState.units[uVar9].resourceToDeposit < 1) {
          DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
          DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
        }
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
    }
    else {
      if (UVar4 != 3) {
        if (UVar4 == US_AIM_WEAPONUnk) {
          DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
          DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
          if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
            iVar10 = (int)DAT_UnitsState.units[uVar9].
                          targetedUnitID__OR__engineerMannedSiegeEngineRef;
            if ((iVar10 == 0) ||
               (DAT_UnitsState.units[uVar9].
                targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID
                != DAT_EntityState.entityArray[iVar10].uid)) {
              DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
            }
            else {
              Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar9,(int)DAT_EntityState.entityArray[iVar10].xPosition,
                         (int)DAT_EntityState.entityArray[iVar10].yPosition,0);
              uVar9 = DAT_CurrentUnitSlotID;
              iVar11 = DAT_CurrentUnitSlotID * 0x490;
              DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded =
                   DNE_DESTINATION_HAS_BEEN_SET;
            }
          }
          BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
          if (BVar7 == FALSE) {
            return;
          }
          *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -0x56) = 0;
          *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -100) = 0;
          *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -0x54) = 6;
          return;
        }
        if (UVar4 == US_FIRE_WEAPONUnk) {
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          DAT_UnitsState.units[uVar9].animationSpeed = 4;
          iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                              field408_0x8208[DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar11;
          if (iVar11 < 1) {
            DAT_UnitHasBecomeIdle = 1;
          }
          else {
            bVar12 = DAT_UnitHasBecomeIdle == 0;
            DAT_UnitsState.units[uVar9].gfxNumber =
                 DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0x79 +
                 iVar11 * 8;
            if (bVar12) {
              return;
            }
          }
          DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
          DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
          DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
          iVar11 = (int)DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef
          ;
          if ((iVar11 != 0) &&
             (DAT_UnitsState.units[uVar9].
              targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID
              == DAT_EntityState.entityArray[iVar11].uid)) {
            DAT_EntityState.entityArray[iVar11].unknownAnimationFrameRelated = 0x3f8;
          }
          Map::Entities::EntityState::refreshPoisonCloudNearUnit(&DAT_EntityState,uVar9);
          uVar9 = DAT_CurrentUnitSlotID;
          piVar1 = &DAT_GameState.playerDataArray[iVar10].someCount60;
          *piVar1 = *piVar1 + 2;
          iVar10 = Map::Entities::EntityState::somethingWithSeparateAreas1(&DAT_EntityState,uVar9);
          uVar9 = DAT_CurrentUnitSlotID;
          if (iVar10 == 0) {
            return;
          }
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_AIM_WEAPONUnk;
          DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef =
               (short)iVar10;
          DAT_UnitsState.units[uVar9].
          targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
               DAT_EntityState.entityArray[iVar10].uid;
          DAT_EntityState.entityArray[iVar10].velocityUnk = -10000;
          DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
        if (UVar4 == 0x6c) {
          DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
          return;
        }
        if (UVar4 == US_JESTER_ROAM_TO) {
          pbVar2 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
          *pbVar2 = *pbVar2 + DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType;
          if ((char)*pbVar2 < '\0') {
            DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
          }
          else if ('\x1f' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
            DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x1f;
          }
          psVar3 = &DAT_UnitsState.units[uVar9].updateTickTracker;
          *psVar3 = *psVar3 + 1;
          if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x11) {
            return;
          }
          DAT_UnitsState.units[uVar9].updateTickTracker = 0;
          DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
          DAT_UnitsState.units[uVar9].state =
               (UnitStateUnion)DAT_UnitsState.units[uVar9].cachedState;
          if ((char)DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType < '\x01') {
            return;
          }
          Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar9);
          return;
        }
        if (UVar4 == US_DEATH_01) {
          DAT_UnitsState.units[uVar9].animationSpeed = 2;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                              field406_0x816c[DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar10;
          if (iVar10 < 1) {
            DAT_UnitsState.units[uVar9].gfxNumber = 0x118;
            DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar10 = iVar10 + 0x100;
        }
        else {
          uVar13 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar9);
          if ((int)uVar13 == 0) {
            if ((short)((uint6)uVar13 >> 0x20) != 0x6e) {
              DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
              DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
              Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar9);
              return;
            }
            pbVar2 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
            *pbVar2 = *pbVar2 + 1;
            if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
              DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
            }
            psVar3 = &DAT_UnitsState.units[uVar9].updateTickTracker;
            *psVar3 = *psVar3 + 1;
            if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x21) {
              return;
            }
            DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            return;
          }
          DAT_UnitsState.units[uVar9].facingDirection = 0;
          DAT_UnitsState.units[uVar9].animationSpeed = 2;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          iVar10 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                              field407_0x81bc[DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar10;
          if (iVar10 < 1) {
            DAT_UnitsState.units[uVar9].gfxNumber = 0x130;
            DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          iVar10 = iVar10 + 0x118;
        }
        bVar12 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar9].gfxNumber = iVar10;
        if (bVar12) {
          return;
        }
        DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
        return;
      }
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        DAT_UnitsState.units[uVar9].gfxNumber =
             (int)DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected;
        sVar5 = DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID;
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar9,(int)DAT_BuildingsState.buildings[sVar5].buildingEntryX,
                   (int)DAT_BuildingsState.buildings[sVar5].buildingEntryY,0);
        uVar9 = DAT_CurrentUnitSlotID;
        iVar11 = DAT_CurrentUnitSlotID * 0x490;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
      BVar7 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
      if ((BVar7 != FALSE) &&
         (*(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + 0x60) == 0)) {
        *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -100) = 0;
        iVar11 = Map::Entities::EntityState::somethingWithSeparateAreas1(&DAT_EntityState,uVar9);
        uVar9 = DAT_CurrentUnitSlotID;
        if (iVar11 != 0) {
          iVar10 = DAT_EntityState.entityArray[iVar11].uid;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_AIM_WEAPONUnk;
          DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef =
               (short)iVar11;
          DAT_UnitsState.units[uVar9].
          targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
               iVar10;
          DAT_EntityState.entityArray[iVar11].unitUID = DAT_UnitsState.units[uVar9].uid;
          DAT_EntityState.entityArray[iVar11].velocityUnk = -10000;
          DAT_EntityState.entityArray[iVar11].unitID_healer = (short)uVar9;
          Map::Entities::EntityState::assignPoisonCloudTargetEntity(&DAT_EntityState,iVar11);
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
        psVar3 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].resourceToDeposit;
        *psVar3 = *psVar3 + -1;
        if (DAT_UnitsState.units[uVar9].resourceToDeposit < 1) {
          DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
          DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
          return;
        }
        iVar10 = Map::Buildings::BuildingsState::findNextBuildingIDForOwnerAndType
                           (&DAT_BuildingsState,iVar10,0x42,
                            (int)DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID);
        uVar9 = DAT_CurrentUnitSlotID;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID = (short)iVar10;
        iVar10 = Map::Entities::EntityState::somethingWithSeparateAreas1(&DAT_EntityState,uVar9);
        uVar9 = DAT_CurrentUnitSlotID;
        if ((DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetID_OR_targetBuildingID == 0) ||
           (iVar10 != 0)) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
        }
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
    }
    goto LAB_00540655;
  }
  DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
  DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
  psVar3 = &DAT_UnitsState.units[uVar9].updateTickTracker;
  *psVar3 = *psVar3 + 1;
  bVar6 = (byte)SEC_RNG.currentNumber2;
  sVar5 = DAT_UnitsState.units[uVar9].updateTickTracker;
  if (sVar5 < 0x12d) {
    if ((int)sVar5 % 10 != 0) {
      return;
    }
    iVar10 = Map::Entities::EntityState::somethingWithSeparateAreas1(&DAT_EntityState,uVar9);
    uVar9 = DAT_CurrentUnitSlotID;
    if (iVar10 == 0) {
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].cachedState = US_AIM_WEAPONUnk;
    DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef = (short)iVar10;
    DAT_UnitsState.units[uVar9].
    targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
         DAT_EntityState.entityArray[iVar10].uid;
    DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
    DAT_EntityState.entityArray[iVar10].velocityUnk = -10000;
    Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar9);
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
    return;
  }
  DAT_UnitsState.units[uVar9].updateTickTracker = 0;
  DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
  DAT_UnitsState.units[uVar9].state.generic = US_JESTER_ROAM_TO;
  DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
  DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType = 0xfe;
  DAT_UnitsState.units[uVar9].substate = 0;
  iVar11 = Map::Entities::EntityState::somethingWithSeparateAreas1(&DAT_EntityState,uVar9);
  uVar9 = DAT_CurrentUnitSlotID;
  if (iVar11 != 0) {
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].cachedState = US_AIM_WEAPONUnk;
    DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef = (short)iVar11;
    DAT_UnitsState.units[uVar9].
    targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
         DAT_EntityState.entityArray[iVar11].uid;
    DAT_EntityState.entityArray[iVar11].velocityUnk = -10000;
    goto LAB_005407a3;
  }
  if (3 < (bVar6 & 7)) {
    if (7 < (bVar6 & 7)) goto LAB_005407a3;
    iVar10 = Map::Buildings::BuildingsState::pickARandomBuildingOfType
                       (&DAT_BuildingsState,iVar10,BT_GARDEN);
    uVar9 = DAT_CurrentUnitSlotID;
    if (iVar10 != 0) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].cachedState = 3;
      DAT_UnitsState.units[uVar9].targetID_OR_targetBuildingID = (short)iVar10;
      goto LAB_005407a3;
    }
  }
  uVar9 = DAT_CurrentUnitSlotID;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].cachedState = US_RELOAD_WEAPONUnk;
LAB_005407a3:
  DAT_UnitsState.units[uVar9].resourceToDeposit = (char)(SEC_RNG.currentNumber2._1_1_ & 7) + 1;
  DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
  Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar9);
  return;
}


// ================= _HoldStrong::Global::UpdateCow @ 00542d10 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateCow(void)

{
  int *piVar1;
  byte *pbVar2;
  short *psVar3;
  byte bVar4;
  short sVar5;
  UnitStateShort UVar6;
  int iVar7;
  short sVar8;
  BOOLEnum BVar9;
  BOOLEnum extraout_EDX;
  int extraout_EDX_00;
  uint uVar10;
  int iVar11;
  bool bVar12;
  
  uVar10 = DAT_CurrentUnitSlotID;
  iVar11 = DAT_CurrentUnitSlotID * 0x490;
  sVar5 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
  iVar7 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  piVar1 = &DAT_GameState.playerDataArray[sVar5].nonInteractiveCitizenCountUnk;
  *piVar1 = *piVar1 + 1;
  bVar12 = DAT_GameSynchronyState.currentGameMode != GM_SOLITARY;
  DAT_UnitsState.units[uVar10].calculatedOwnerPlayerIndex = 0;
  DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
  DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
  if (bVar12) {
    DAT_UnitsState.units[uVar10].movementSpeed = 2;
  }
  if (iVar7 == 0) {
    DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
  }
  else if (DAT_BuildingsState.buildings[iVar7].uid ==
           DAT_UnitsState.units[uVar10].workplaceBuildingUID) {
    if (DAT_BuildingsState.buildings[iVar7].sleeping == false) {
      if (DAT_BuildingsState.buildings[iVar7].workerID[0] == 0) {
        DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
      }
      else {
        UVar6 = DAT_UnitsState.units[uVar10].state.generic;
        if ((((UVar6 == US_RELOAD_WEAPONUnk) || (UVar6 == US_AIM_WEAPONUnk)) ||
            (UVar6 == US_FIRE_WEAPONUnk)) || (UVar6 == US_DISAPPEAR)) {
          sVar8 = DAT_UnitsState.units[uVar10].workerIndex;
          if ((int)DAT_BuildingsState.buildings[iVar7].workerID[sVar8] == uVar10) {
            DAT_BuildingsState.buildings[iVar7].workerID[sVar8] = 0;
          }
        }
        else {
          pbVar2 = &DAT_BuildingsState.buildings[iVar7].numberOfAnimals;
          *pbVar2 = *pbVar2 + 1;
        }
      }
    }
    else {
      DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
    }
  }
  else {
    DAT_UnitsState.units[uVar10].logicalState = ULS_REMOVE;
  }
  sVar8 = DAT_UnitsState.units[uVar10].
          digTileX__OR__countCurrentlyManningEnginers__OR__forCowsRandomBelow300;
  BVar9 = FALSE;
  if ((sVar8 != 0) &&
     (sVar8 = sVar8 + -1,
     DAT_UnitsState.units[uVar10].
     digTileX__OR__countCurrentlyManningEnginers__OR__forCowsRandomBelow300 = sVar8, sVar8 == 0)) {
    piVar1 = &DAT_GameState.playerDataArray[sVar5].counter;
    *piVar1 = *piVar1 + -1;
    DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
  }
  UVar6 = DAT_UnitsState.units[uVar10].state.generic;
  if (UVar6 != US_DETERMINE_NEXT_STATEUnk) {
    if (UVar6 == 3) {
      bVar4 = DAT_BuildingsState.buildings[iVar7].field241_0x298;
      DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x20;
      if (('\x02' < (char)bVar4) && ((char)bVar4 < '\x05')) {
        return;
      }
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar10);
      uVar10 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType = 0xff;
      return;
    }
    if (UVar6 == US_RELOAD_WEAPONUnk) {
      DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 8;
      sVar8 = DAT_UnitsState.units[uVar10].targetedUnitID__OR__engineerMannedSiegeEngineRef;
      if ((DAT_UnitsState.units[uVar10].
           targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID ==
           DAT_UnitsState.units[sVar8].uid) && (DAT_UnitsState.units[sVar8].dying == 0)) {
        BVar9 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar10);
        if (BVar9 == FALSE) {
          return;
        }
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar10].substate = 0;
        DAT_UnitsState.units[uVar10].state.generic = US_AIM_WEAPONUnk;
        DAT_UnitsState.units[uVar10].updateTickTracker = 0;
        return;
      }
      Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar10);
      piVar1 = &DAT_GameState.playerDataArray[sVar5].counter;
      *piVar1 = *piVar1 + -1;
      DAT_UnitsState.units[uVar10].animationCycleNumber = extraout_EDX_00;
      DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
      return;
    }
    if (UVar6 == US_AIM_WEAPONUnk) {
      DAT_UnitsState.units[uVar10].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0x10;
      DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
      psVar3 = &DAT_UnitsState.units[uVar10].updateTickTracker;
      *psVar3 = *psVar3 + 1;
      if (DAT_UnitsState.units[uVar10].updateTickTracker < 0x3e9) {
        return;
      }
      DAT_UnitsState.units[uVar10].state.generic = US_FIRE_WEAPONUnk;
      return;
    }
    if (UVar6 != US_JESTER_ROAM_TO) {
      if (((UVar6 == US_FIRE_WEAPONUnk) || (UVar6 == US_DEATH_03)) ||
         ((UVar6 == US_STONE_DEATH_01 || (UVar6 == US_DEATH_01)))) {
        DAT_UnitsState.units[uVar10].animationSpeed = 4;
        DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
        DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
        iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field330_0x66cc[DAT_UnitsState.units[uVar10].animationCycleNumber];
        DAT_UnitsState.units[uVar10].animationFrame = iVar7;
        if (iVar7 < 1) {
          DAT_UnitHasBecomeIdle = TRUE;
        }
        else {
          DAT_UnitsState.units[uVar10].gfxNumber = iVar7 + 0x180;
        }
        if ((DAT_UnitsState.units[uVar10].state.generic != US_FIRE_WEAPONUnk) &&
           (DAT_UnitsState.units[uVar10].animationCycleNumberHasJustIncremented != FALSE)) {
          if (DAT_UnitsState.units[uVar10].animationFrame == 2) {
            Audio::SFX::SFXState::playSFXAtLocation
                      (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,
                       (int)DAT_UnitsState.units[uVar10].y,FX_COW_MOO);
            uVar10 = DAT_CurrentUnitSlotID;
          }
          if (DAT_UnitsState.units[uVar10].animationFrame == 10) {
            Audio::SFX::SFXState::playSFXAtLocation
                      (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,
                       (int)DAT_UnitsState.units[uVar10].y,FX_HORSE_FALL);
            uVar10 = DAT_CurrentUnitSlotID;
          }
        }
        if (DAT_UnitHasBecomeIdle == FALSE) {
          return;
        }
        piVar1 = &DAT_GameState.playerDataArray[sVar5].counter;
        *piVar1 = *piVar1 + -1;
        DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
        DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar10].state.generic = US_DISAPPEAR;
        return;
      }
      if (UVar6 != US_DISAPPEAR) {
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
    DAT_UnitsState.units[uVar10].gfxNumber =
         DAT_UnitsState.units[uVar10].facingDirectionMapOrientationCorrected + 1;
    pbVar2 = &DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown;
    *pbVar2 = *pbVar2 + DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType;
    if ((char)*pbVar2 < '\0') {
      DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
    }
    else if ('\x1f' < (char)DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown) {
      DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0x1f;
    }
    psVar3 = &DAT_UnitsState.units[uVar10].updateTickTracker;
    *psVar3 = *psVar3 + 1;
    if (DAT_UnitsState.units[uVar10].updateTickTracker < 0x21) {
      return;
    }
    DAT_UnitsState.units[uVar10].updateTickTracker = 0;
    DAT_UnitsState.units[uVar10].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar10].animationCycleNumber = 0;
    bVar4 = DAT_UnitsState.units[uVar10].engineerManningSiegeStateRef_checkType;
    if ((char)bVar4 < '\0') {
      DAT_UnitsState.units[uVar10].state.generic = US_DETERMINE_NEXT_STATEUnk;
      return;
    }
    if ((char)bVar4 < '\x01') {
      return;
    }
    Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar10);
    DAT_UnitsState.units[uVar10].state.generic = 3;
    return;
  }
  DAT_UnitsState.units[uVar10].animationSpeed = 2;
  DAT_UnitsState.units[uVar10].field_0x30_animRelated = 0;
  DAT_UnitsState.units[uVar10].stateBasedSpeed = 0;
  if (DAT_UnitsState.units[uVar10].substate == -1) {
    Map::Units::UnitsState::sitDownIfStanding(&DAT_UnitsState,uVar10);
    BVar9 = extraout_EDX;
  }
  sVar5 = DAT_UnitsState.units[uVar10].substate;
  if (sVar5 == 100) {
    if ((DAT_UnitsState.units[uVar10].animationCycleNumber == 8) &&
       (DAT_UnitsState.units[uVar10].animationCycleNumberHasJustIncremented != BVar9)) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)DAT_UnitsState.units[uVar10].x,
                 (int)DAT_UnitsState.units[uVar10].y,FX_COW_MOO);
      BVar9 = FALSE;
      uVar10 = DAT_CurrentUnitSlotID;
    }
    iVar11 = uVar10 * 0x490;
    iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field325_0x641c[DAT_UnitsState.units[uVar10].animationCycleNumber];
  }
  else if (sVar5 == 0x65) {
    iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field326_0x6440[DAT_UnitsState.units[uVar10].animationCycleNumber];
  }
  else if (sVar5 == 0x6a) {
    iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field327_0x646c[DAT_UnitsState.units[uVar10].animationCycleNumber];
  }
  else if (sVar5 == 0x66) {
    iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field328_0x64fc[DAT_UnitsState.units[uVar10].animationCycleNumber];
  }
  else {
    if (sVar5 != 0x67) goto LAB_00542f29;
    iVar7 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                       field329_0x657c[DAT_UnitsState.units[uVar10].animationCycleNumber];
  }
  *(int *)((int)&DAT_UnitsState.units[0].animationFrame + iVar11) = iVar7;
LAB_00542f29:
  iVar7 = *(int *)((int)&DAT_UnitsState.units[0].animationFrame + iVar11);
  if ((int)BVar9 < iVar7) {
    bVar12 = DAT_UnitHasBecomeIdle == BVar9;
    *(int *)((int)&DAT_UnitsState.units[0].gfxNumber + iVar11) =
         *(short *)((int)&DAT_UnitsState.units[0].facingDirectionMapOrientationCorrected + iVar11) +
         0x79 + iVar7 * 8;
    if (bVar12) {
      return;
    }
  }
  else {
    DAT_UnitHasBecomeIdle = TRUE;
  }
  sVar5 = *(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + 0x6c);
  if (sVar5 == 0x65) {
    *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + 0x6c) = 0x6a;
    *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + 0x7e) = 1;
    *(BOOLEnum *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -100) = BVar9;
    return;
  }
  if (sVar5 == 100) {
    *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + 0x6c) = 0x66;
    *(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + 0x7e) = (short)BVar9;
    *(BOOLEnum *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -100) = BVar9;
    return;
  }
  if (sVar5 != 0x6a) {
    if (sVar5 != 0x66) {
      if (sVar5 == 0x67) {
        *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + 0x6c) = 0x65;
      }
      *(BOOLEnum *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -100) = BVar9;
      return;
    }
    *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + 0x6c) = 0x67;
    *(BOOLEnum *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -100) = BVar9;
    return;
  }
  *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + 0x6c) = 100;
  *(BOOLEnum *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar11 + -100) = BVar9;
  return;
}


// ================= _HoldStrong::Global::UpdateFireWatch @ 00543340 =================

/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateFireWatch(void)

{
  byte *pbVar1;
  short *psVar2;
  short sVar3;
  UnitStateShort UVar4;
  BOOLEnum BVar5;
  int iVar6;
  int *piVar7;
  int iVar8;
  uint uVar9;
  bool bVar10;
  undefined6 uVar11;
  
  uVar9 = DAT_CurrentUnitSlotID;
  iVar8 = DAT_CurrentUnitSlotID * 0x490;
  sVar3 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].field312_0x40a = 1;
  UVar4 = DAT_UnitsState.units[uVar9].state.generic;
  DAT_BuildingsState.buildings[sVar3].workers[DAT_UnitsState.units[uVar9].workerIndex] =
       (short)uVar9;
  if (UVar4 == US_DETERMINE_NEXT_STATEUnk) {
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar9].gfxNumber = 0x18b;
    if (DAT_UnitsState.units[uVar9].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar9].goToRallyPoint == 0) {
        return;
      }
      DAT_UnitsState.units[uVar9].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef = 0;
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
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x81;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar9].stateBasedSpeed = 1;
    if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      BVar5 = Map::Units::UnitsState::setDestinationForUnit
                        (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].targetX_2,
                         (int)DAT_UnitsState.units[uVar9].targetY_2,0);
      uVar9 = DAT_CurrentUnitSlotID;
      if (BVar5 == FALSE) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DISAPPEAR;
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar9].updateTickTracker = 0;
        return;
      }
      iVar8 = DAT_CurrentUnitSlotID * 0x490;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
      DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef = 0;
    }
    BVar5 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
    if (BVar5 == FALSE) {
      return;
    }
    if (*(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar8 + 0x60) != 0) {
      return;
    }
    *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar8 + -100) = 0;
    iVar8 = Map::Buildings::BuildingsState::findClosestReachableAlliedBuilding
                      (&DAT_BuildingsState,uVar9);
    uVar9 = DAT_CurrentUnitSlotID;
    if (iVar8 == 0) {
      if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].
          targetedUnitID__OR__engineerMannedSiegeEngineRef == 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 2;
        return;
      }
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
    DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef = (short)iVar8;
    DAT_UnitsState.units[uVar9].
    targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
         DAT_BuildingsState.buildings[iVar8].uid;
    DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
    return;
  }
  if (UVar4 == 2) {
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar9].animationSpeed = 8;
    sVar3 = DAT_UnitsState.units[uVar9].substate;
    if (sVar3 == 0) {
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field412_0x82f8[DAT_UnitsState.units[uVar9].animationCycleNumber];
    }
    else if (sVar3 == 1) {
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field413_0x8320[DAT_UnitsState.units[uVar9].animationCycleNumber];
    }
    else {
      iVar8 = DAT_UnitsState.units[uVar9].animationCycleNumber;
      if (sVar3 == 2) {
        iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field414_0x834c[iVar8];
      }
      else {
        iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                           field415_0x837c[iVar8];
      }
    }
    DAT_UnitsState.units[uVar9].animationFrame = iVar8;
    if (iVar8 < 1) {
      DAT_UnitsState.units[uVar9].gfxNumber = 0x18b;
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      bVar10 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar9].gfxNumber = iVar8 + 0x180;
      if (bVar10) {
        return;
      }
    }
    psVar2 = &DAT_UnitsState.units[uVar9].substate;
    *psVar2 = *psVar2 + 1;
    if (3 < DAT_UnitsState.units[uVar9].substate) {
      DAT_UnitsState.units[uVar9].substate = 0;
    }
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    iVar8 = Map::Buildings::BuildingsState::findClosestReachableAlliedBuilding
                      (&DAT_BuildingsState,uVar9);
    uVar9 = DAT_CurrentUnitSlotID;
    if (iVar8 == 0) {
      return;
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
    DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef = (short)iVar8;
    DAT_UnitsState.units[uVar9].
    targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
         DAT_BuildingsState.buildings[iVar8].uid;
    DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
    return;
  }
  if (UVar4 == 3) {
    DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
    if (DAT_UnitsState.units[uVar9].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      iVar8 = (int)DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef;
      if ((((iVar8 == 0) ||
           (DAT_UnitsState.units[uVar9].
            targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID !=
            DAT_BuildingsState.buildings[iVar8].uid)) ||
          (DAT_BuildingsState.buildings[iVar8].fireDuration == 0)) ||
         (BVar5 = Map::Units::UnitsState::setDestinationForUnit
                            (&DAT_UnitsState,uVar9,
                             (int)DAT_BuildingsState.buildings[iVar8].buildingEntryX,
                             (int)DAT_BuildingsState.buildings[iVar8].buildingEntryY,0),
         uVar9 = DAT_CurrentUnitSlotID, BVar5 == FALSE)) {
        iVar6 = Map::Buildings::BuildingsState::findClosestReachableAlliedBuilding
                          (&DAT_BuildingsState,uVar9);
        uVar9 = DAT_CurrentUnitSlotID;
        iVar8 = DAT_CurrentUnitSlotID * 0x490;
        if (iVar6 == 0) {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
        }
        else {
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = 3;
          DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef =
               (short)iVar6;
          DAT_UnitsState.units[uVar9].
          targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
               DAT_BuildingsState.buildings[iVar6].uid;
          DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        }
      }
      else {
        iVar8 = DAT_CurrentUnitSlotID * 0x490;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
    }
    BVar5 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar9);
    if ((BVar5 != FALSE) &&
       (*(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar8 + 0x60) == 0)) {
      *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar8 + -100) = 0;
      iVar6 = (int)*(short *)((int)&DAT_UnitsState.units[0].
                                    targetedUnitID__OR__engineerMannedSiegeEngineRef + iVar8);
      if ((iVar6 != 0) &&
         ((*(int *)((int)&DAT_UnitsState.units[0].
                          targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID
                   + iVar8) == DAT_BuildingsState.buildings[iVar6].uid &&
          (DAT_BuildingsState.buildings[iVar6].fireDuration != 0)))) {
        *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar8 + -0x54) = 4;
        return;
      }
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar8 + 0x60) = 1;
      return;
    }
    iVar6 = (int)*(short *)((int)&DAT_UnitsState.units[0].
                                  targetedUnitID__OR__engineerMannedSiegeEngineRef + iVar8);
    if ((iVar6 != 0) &&
       (*(int *)((int)&DAT_UnitsState.units[0].
                       targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID
                + iVar8) == DAT_BuildingsState.buildings[iVar6].uid)) {
      if (DAT_BuildingsState.buildings[iVar6].fireDuration != 0) {
        return;
      }
      Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar9);
      return;
    }
LAB_00543b61:
    Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar9);
  }
  else {
    if (UVar4 == US_RELOAD_WEAPONUnk) {
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar9].animationSpeed = 3;
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field411_0x82d0[DAT_UnitsState.units[uVar9].animationCycleNumber];
      DAT_UnitsState.units[uVar9].animationFrame = iVar8;
      if (iVar8 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber =
             DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0x101;
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        DAT_UnitsState.units[uVar9].gfxNumber =
             DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0xf9 + iVar8 * 8;
      }
      if ((DAT_UnitsState.units[uVar9].animationCycleNumber == 5) &&
         (DAT_UnitsState.units[uVar9].animationCycleNumberHasJustIncremented != FALSE)) {
        Audio::SFX::SFXState::playSFXAtLocation
                  (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,
                   (int)DAT_UnitsState.units[uVar9].y,FX_THROW_WATER);
        uVar9 = DAT_CurrentUnitSlotID;
      }
      if (DAT_UnitHasBecomeIdle == 0) {
        return;
      }
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      iVar6 = 1;
      DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
      DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
      iVar8 = (int)DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef;
      if (iVar8 == 0) {
        return;
      }
      if (DAT_UnitsState.units[uVar9].
          targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID !=
          DAT_BuildingsState.buildings[iVar8].uid) {
        return;
      }
      Map::Buildings::BuildingsState::extinguishBuildingFire(&DAT_BuildingsState,iVar8);
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[iVar8].x,
                 (int)(short)DAT_BuildingsState.buildings[iVar8].y,FX_FIRE_OUT);
      iVar8 = DAT_BuildingsState.buildings[iVar8].uidWhenPlaced;
      if (iVar8 == 0) {
        return;
      }
      if (DAT_BuildingsState.maxBuildingsCount < 2) {
        return;
      }
      piVar7 = &DAT_BuildingsState.buildings[1].uidWhenPlaced;
      do {
        if ((*(BuildingLogicalStateShort *)(piVar7 + -0x76) != 0) && (*piVar7 == iVar8)) {
          Map::Buildings::BuildingsState::extinguishBuildingFire(&DAT_BuildingsState,iVar6);
        }
        iVar6 = iVar6 + 1;
        piVar7 = piVar7 + 0xcb;
      } while (iVar6 < DAT_BuildingsState.maxBuildingsCount);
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
      DAT_UnitsState.units[uVar9].state = (UnitStateUnion)DAT_UnitsState.units[uVar9].cachedState;
      if ((char)DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType < '\x01') {
        return;
      }
      Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar9);
      return;
    }
    if (UVar4 == US_DEATH_01) {
      DAT_UnitsState.units[uVar9].animationSpeed = 2;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field409_0x8234[DAT_UnitsState.units[uVar9].animationCycleNumber];
      DAT_UnitsState.units[uVar9].animationFrame = iVar8;
      if (iVar8 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber = 0x1ac;
        DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar8 = iVar8 + 0x194;
    }
    else {
      if (UVar4 != US_DEATH_03) {
        uVar11 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar9);
        if ((int)uVar11 != 0) {
          DAT_UnitsState.units[uVar9].facingDirection = 0;
          DAT_UnitsState.units[uVar9].animationSpeed = 2;
          DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
          iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                             field410_0x8284[DAT_UnitsState.units[uVar9].animationCycleNumber];
          DAT_UnitsState.units[uVar9].animationFrame = iVar8;
          if (iVar8 < 1) {
            DAT_UnitsState.units[uVar9].gfxNumber = 0x1dc;
            DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
            DAT_UnitHasBecomeIdle = 1;
            return;
          }
          bVar10 = DAT_UnitHasBecomeIdle == 0;
          DAT_UnitsState.units[uVar9].gfxNumber = iVar8 + 0x1c4;
          if (bVar10) {
            return;
          }
          DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
          return;
        }
        if ((short)((uint6)uVar11 >> 0x20) == 0x6e) {
          pbVar1 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
          *pbVar1 = *pbVar1 + 1;
          if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
            DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
          }
          psVar2 = &DAT_UnitsState.units[uVar9].updateTickTracker;
          *psVar2 = *psVar2 + 1;
          if (DAT_UnitsState.units[uVar9].updateTickTracker < 0x21) {
            return;
          }
          DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
          return;
        }
        DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
        DAT_UnitsState.units[uVar9].destinationNeeded = DNE_DESTINATION_NEEDED;
        DAT_UnitsState.units[uVar9].targetedUnitID__OR__engineerMannedSiegeEngineRef = 0;
        goto LAB_00543b61;
      }
      DAT_UnitsState.units[uVar9].animationSpeed = 2;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      iVar8 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                         field409_0x8234[DAT_UnitsState.units[uVar9].animationCycleNumber];
      DAT_UnitsState.units[uVar9].animationFrame = iVar8;
      if (iVar8 < 1) {
        DAT_UnitsState.units[uVar9].gfxNumber = 0x1c4;
        DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      iVar8 = iVar8 + 0x1ac;
    }
    bVar10 = DAT_UnitHasBecomeIdle != 0;
    DAT_UnitsState.units[uVar9].gfxNumber = iVar8;
    if (bVar10) {
      DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
      return;
    }
  }
  return;
}


// ================= _HoldStrong::Global::UpdatePriest @ 00566750 =================

/* WARNING: Variable defined which should be unmapped: local_18 */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdatePriest(void)

{
  int *piVar1;
  byte *pbVar2;
  short *psVar3;
  short sVar4;
  short sVar5;
  UnitStateShort UVar6;
  BuildingTypeShort BVar7;
  BOOLEnum BVar8;
  int iVar9;
  byte bVar10;
  int extraout_EDX;
  uint uVar11;
  int iVar12;
  bool bVar13;
  undefined8 uVar14;
  SoundEffectIDInt local_18;
  
  uVar11 = DAT_CurrentUnitSlotID;
  iVar12 = DAT_CurrentUnitSlotID * 0x490;
  sVar4 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
  sVar5 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].workplaceBuildingID_1;
  piVar1 = &DAT_GameState.playerDataArray[sVar4].priestCountUnk;
  *piVar1 = *piVar1 + 1;
  DAT_UnitsState.units[uVar11].stateBasedSpeed = 0;
  if (1 < DAT_UnitsState.units[uVar11].field297_0x3f4) {
    DAT_UnitsState.units[uVar11].state.generic = US_DISAPPEAR;
  }
  UVar6 = DAT_UnitsState.units[uVar11].state.generic;
  if (UVar6 == US_DETERMINE_NEXT_STATEUnk) {
    if (DAT_UnitsState.units[uVar11].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar11].goToRallyPoint == 0) {
        return;
      }
      DAT_UnitsState.units[uVar11].goToRallyPoint = 0;
      DAT_UnitsState.units[uVar11].state.generic = US_IDLEUnk;
      DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    pbVar2 = &DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown;
    *pbVar2 = *pbVar2 - 1;
    if (-1 < (char)*pbVar2) {
      return;
    }
    DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0;
    DAT_UnitsState.units[uVar11].isDisappearingUnk = 0;
    return;
  }
  if (UVar6 == US_IDLEUnk) {
    IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
    if (DAT_UnitsState.units[uVar11].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,uVar11,(int)DAT_UnitsState.units[uVar11].targetX_2,
                 (int)DAT_UnitsState.units[uVar11].targetY_2,0);
      uVar11 = DAT_CurrentUnitSlotID;
      iVar12 = DAT_CurrentUnitSlotID * 0x490;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
    }
    *(undefined4 *)((int)&DAT_UnitsState.units[0].animationSheetFrameOffset + iVar12) = 1;
    *(undefined4 *)((int)&DAT_UnitsState.units[0].field_0x30_animRelated + iVar12) = 0x10;
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11);
    if (BVar8 == FALSE) {
      return;
    }
    BVar7 = DAT_BuildingsState.buildings[sVar5].buildingType;
                    /* animationCycleNumber */
    *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -100) = 0;
                    /* state */
    *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x54) = 0x6d;
                    /* disappearFadeAlpha */
    *(undefined1 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + 0x1a) = 0;
    *(undefined1 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + 0x1b) = 2;
                    /* cachedState */
    *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x52) = 2;
                    /* workshopTimer */
    *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x4c) = 0;
    if (BVar7 == BT_CHAPEL) {
      local_18 = SEID_CHAPEL_BELL;
    }
    else if (BVar7 == BT_CHURCH) {
      local_18 = SEID_CHURCH_BELL;
    }
    else {
      if (BVar7 != BT_CATHEDRAL) {
        return;
      }
      local_18 = SEID_CATHEDRAL_BELL;
    }
    Audio::SFX::SFXState::playSFXAtLocation
              (&DAT_SFXState,(int)(short)DAT_BuildingsState.buildings[sVar5].x,
               (int)(short)DAT_BuildingsState.buildings[sVar5].y,local_18);
    return;
  }
  if (UVar6 != 2) {
    if (UVar6 == US_SIT_DOWNUnk) {
      DAT_UnitsState.units[uVar11].animationSpeed = 6;
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      sVar4 = DAT_UnitsState.units[uVar11].substate;
      if (sVar4 == 0) {
        iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field300_0x5de8[DAT_UnitsState.units[uVar11].animationCycleNumber];
      }
      else if (sVar4 == 1) {
        iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field301_0x5e0c[DAT_UnitsState.units[uVar11].animationCycleNumber];
      }
      else if (sVar4 == 2) {
        iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field302_0x5e38[DAT_UnitsState.units[uVar11].animationCycleNumber];
      }
      else {
        if (sVar4 != 3) goto LAB_00566aa2;
        iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field303_0x5e6c[DAT_UnitsState.units[uVar11].animationCycleNumber];
      }
      DAT_UnitsState.units[uVar11].animationFrame = iVar12;
LAB_00566aa2:
      iVar12 = DAT_UnitsState.units[uVar11].animationFrame;
      if (iVar12 < 1) {
        DAT_UnitsState.units[uVar11].gfxNumber = 0x101;
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        bVar13 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar11].gfxNumber = iVar12 + 0x100;
        if (bVar13) {
          return;
        }
      }
      DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar11].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar11].engineerManningSiegeStateRef_checkType = 2;
      DAT_UnitsState.units[uVar11].cachedState = 2;
      DAT_UnitsState.units[uVar11].updateTickTracker = 0;
      return;
    }
    if (UVar6 == 3) {
                    /* Going to the keep */
      IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
      if (DAT_UnitsState.units[uVar11].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,uVar11,DAT_GameState.playerDataArray[sVar4].campground.xEntry,
                   DAT_GameState.playerDataArray[sVar4].campground.yEntry - 1,0);
        uVar11 = DAT_CurrentUnitSlotID;
        iVar12 = DAT_CurrentUnitSlotID * 0x490;
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET
        ;
      }
      *(undefined4 *)((int)&DAT_UnitsState.units[0].animationSheetFrameOffset + iVar12) = 1;
      *(undefined4 *)((int)&DAT_UnitsState.units[0].field_0x30_animRelated + iVar12) = 0x10;
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11);
      if (BVar8 == FALSE) {
        return;
      }
                    /* animationCycle */
      *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -100) = 0;
                    /* state */
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x54) = 0x6d;
                    /* disappearfadealpha */
      *(undefined1 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + 0x1a) = 0;
                    /* engineerManning... */
      *(undefined1 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + 0x1b) = 2;
                    /* cachedState */
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x52) = 4;
                    /* workshopTimer */
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x4c) = 0;
      return;
    }
    if (UVar6 == US_RELOAD_WEAPONUnk) {
                    /* Inside the keep */
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
      IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
      psVar3 = &DAT_UnitsState.units[uVar11].updateTickTracker;
      *psVar3 = *psVar3 + 1;
      if (DAT_UnitsState.units[uVar11].updateTickTracker < 0xc9) {
        return;
      }
      DAT_UnitsState.units[uVar11].updateTickTracker = 0;
      DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar11].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0x20;
      DAT_UnitsState.units[uVar11].engineerManningSiegeStateRef_checkType = 0xfe;
      DAT_UnitsState.units[uVar11].cachedState = US_IDLEUnk;
      DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar11);
      return;
    }
    if (UVar6 == US_STAND_UPUnk) {
                    /* roaming to target */
      IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
      if (DAT_UnitsState.units[uVar11].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        sVar4 = DAT_UnitsState.units[uVar11].targetedUnitID__OR__engineerMannedSiegeEngineRef;
        BVar8 = Map::Units::UnitsState::setDestinationForUnit
                          (&DAT_UnitsState,uVar11,(int)DAT_UnitsState.units[sVar4].x,
                           (int)DAT_UnitsState.units[sVar4].y,0);
        uVar11 = DAT_CurrentUnitSlotID;
        if (BVar8 == FALSE) {
          iVar12 = DAT_CurrentUnitSlotID * 0x490;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_IDLEUnk;
          DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
        }
        else {
          Map::Units::UnitsState::changeDestinationByAmount(&DAT_UnitsState,DAT_CurrentUnitSlotID,1)
          ;
          iVar12 = uVar11 * 0x490;
          DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_HAS_BEEN_SET;
        }
      }
      *(undefined4 *)((int)&DAT_UnitsState.units[0].animationSheetFrameOffset + iVar12) = 1;
      *(undefined4 *)((int)&DAT_UnitsState.units[0].field_0x30_animRelated + iVar12) = 0x10;
      iVar9 = (int)*(short *)((int)&DAT_UnitsState.units[0].
                                    targetedUnitID__OR__engineerMannedSiegeEngineRef + iVar12);
      if ((iVar9 == 0) ||
         (*(int *)((int)&DAT_UnitsState.units[0].
                         targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID
                  + iVar12) != DAT_UnitsState.units[iVar9].uid)) {
        Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar11);
        if (*(short *)(DAT_UnitsState.units[0].pathPlanStart + iVar12 + -6) < 8) {
          return;
        }
                    /* state */
        *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x54) = 1;
                    /* field_0x374 */
        *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + 0x60) = 1;
        return;
      }
      Map::Navigation::DirectionAlgorithmState::setAxisBasedDistanceResult
                (&DAT_DirectionAlgorithmState,
                 (int)*(short *)(DAT_UnitsState.units[0].pathPlanStart + iVar12 + -0x3a),
                 (int)*(short *)(DAT_UnitsState.units[0].pathPlanStart + iVar12 + -0x38),
                 (int)DAT_UnitsState.units[iVar9].x,(int)DAT_UnitsState.units[iVar9].y);
      uVar11 = DAT_CurrentUnitSlotID;
      if (DAT_DirectionAlgorithmState.distanceHigh < 5) {
        Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState
                  (DAT_CurrentUnitSlotID);
        DAT_UnitsState.units[extraout_EDX].state.generic = US_STAND_UPUnk|US_IDLEUnk;
        DAT_UnitsState.units[extraout_EDX].animationCycleNumber = 0;
        DAT_UnitsState.units[iVar9].blessedAmount = 8000;
        return;
      }
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination
                        (&DAT_UnitsState,DAT_CurrentUnitSlotID);
      if (BVar8 == FALSE) {
        return;
      }
      DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    if (UVar6 == (US_STAND_UPUnk|US_IDLEUnk)) {
                    /* blessing people */
      IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
      if (DAT_UnitsState.units[uVar11].movementRelated < 8) {
        DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
        DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
        return;
      }
      Map::Units::UnitsState::setUnitFacingDirectionTowardsTarget
                (&DAT_UnitsState,uVar11,
                 (int)DAT_UnitsState.units[uVar11].targetedUnitID__OR__engineerMannedSiegeEngineRef)
      ;
      uVar11 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSpeed = 6;
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      sVar4 = DAT_UnitsState.units[uVar11].substate;
      if (sVar4 == 0) {
        iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field296_0x5d28[DAT_UnitsState.units[uVar11].animationCycleNumber];
      }
      else if (sVar4 == 1) {
        iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field297_0x5d50[DAT_UnitsState.units[uVar11].animationCycleNumber];
      }
      else {
        iVar12 = DAT_UnitsState.units[uVar11].animationCycleNumber;
        if (sVar4 == 2) {
          iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                              field298_0x5d78[iVar12];
        }
        else {
          iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                              field299_0x5db0[iVar12];
        }
      }
      DAT_UnitsState.units[uVar11].animationFrame = iVar12;
      if (iVar12 < 1) {
        DAT_UnitsState.units[uVar11].gfxNumber =
             DAT_UnitsState.units[uVar11].facingDirectionMapOrientationCorrected + 0x81;
        DAT_UnitHasBecomeIdle = 1;
      }
      else {
        bVar13 = DAT_UnitHasBecomeIdle == 0;
        DAT_UnitsState.units[uVar11].gfxNumber =
             DAT_UnitsState.units[uVar11].facingDirectionMapOrientationCorrected + 0x79 + iVar12 * 8
        ;
        if (bVar13) {
          return;
        }
      }
      psVar3 = &DAT_UnitsState.units[uVar11].substate;
      *psVar3 = *psVar3 + 1;
      if (3 < DAT_UnitsState.units[uVar11].substate) {
        DAT_UnitsState.units[uVar11].substate = 0;
      }
      DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
      psVar3 = &DAT_UnitsState.units[uVar11].resourceToDeposit;
                    /* ResourceToDeposit is reused for Priest to keep track of blessed people! */
      *psVar3 = *psVar3 + 1;
      if ((DAT_UnitsState.units[uVar11].resourceToDeposit < 4) &&
         (iVar12 = Map::Units::UnitsState::selectNewBlessingTarget(&DAT_UnitsState,uVar11),
         uVar11 = DAT_CurrentUnitSlotID, iVar12 != 0)) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_STAND_UPUnk;
        DAT_UnitsState.units[uVar11].targetedUnitID__OR__engineerMannedSiegeEngineRef =
             (short)iVar12;
        DAT_UnitsState.units[uVar11].
        targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
             DAT_UnitsState.units[iVar12].uid;
        DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
        return;
      }
      DAT_UnitsState.units[uVar11].state.generic = US_IDLEUnk;
      DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    if (UVar6 == US_AIM_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
      if (DAT_UnitsState.units[uVar11].destinationNeeded != DNE_DESTINATION_HAS_BEEN_SET) {
        iVar12 = Map::Buildings::BuildingsState::findClosestInnBuildingID
                           (&DAT_BuildingsState,uVar11);
        uVar11 = DAT_CurrentUnitSlotID;
        if (iVar12 == 0) {
          iVar12 = DAT_CurrentUnitSlotID * 0x490;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_SIT_DOWNUnk;
        }
        else {
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                     (int)DAT_BuildingsState.buildings[iVar12].buildingEntryX,
                     (int)DAT_BuildingsState.buildings[iVar12].buildingEntryY,0);
          uVar11 = DAT_CurrentUnitSlotID;
          iVar12 = DAT_CurrentUnitSlotID * 0x490;
          DAT_UnitsState.units[DAT_CurrentUnitSlotID].destinationNeeded =
               DNE_DESTINATION_HAS_BEEN_SET;
        }
      }
      *(undefined4 *)((int)&DAT_UnitsState.units[0].animationSheetFrameOffset + iVar12) = 1;
      *(undefined4 *)((int)&DAT_UnitsState.units[0].field_0x30_animRelated + iVar12) = 0x10;
      BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,uVar11);
      if (BVar8 == FALSE) {
        return;
      }
                    /* field_0x374 */
      if (*(short *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + 0x60) != 0) {
        return;
      }
      *(undefined4 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -100) = 0;
                    /* state */
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x54) = 0x6d;
      *(undefined1 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + 0x1a) = 0;
      *(undefined1 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + 0x1b) = 2;
                    /* cachedState */
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x52) = 6;
                    /* workshopTimer */
      *(undefined2 *)((int)DAT_UnitsState.units[0].manningEngineerRef + iVar12 + -0x4c) = 0;
      return;
    }
    if (UVar6 == US_FIRE_WEAPONUnk) {
      IncrementAndOptionalUpdateAVValueRelated(uVar11,FALSE);
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
      psVar3 = &DAT_UnitsState.units[uVar11].updateTickTracker;
      *psVar3 = *psVar3 + 1;
      if (DAT_UnitsState.units[uVar11].updateTickTracker < 0x1f5) {
        return;
      }
      DAT_UnitsState.units[uVar11].updateTickTracker = 0;
      DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar11].state.generic = US_JESTER_ROAM_TO;
      DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0x20;
      DAT_UnitsState.units[uVar11].engineerManningSiegeStateRef_checkType = 0xfe;
      DAT_UnitsState.units[uVar11].cachedState = US_LOOK_AROUNDUnk;
      DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
      Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar11);
      return;
    }
    if (UVar6 == US_LOOK_AROUNDUnk) {
      DAT_UnitsState.units[uVar11].animationSpeed = 8;
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field303_0x5e6c[DAT_UnitsState.units[uVar11].animationCycleNumber];
      DAT_UnitsState.units[uVar11].animationFrame = iVar12;
      if (iVar12 < 1) {
        DAT_UnitsState.units[uVar11].gfxNumber = 0x101;
        DAT_UnitsState.units[uVar11].state.generic = US_IDLEUnk;
        DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
        DAT_UnitHasBecomeIdle = 1;
        return;
      }
      bVar13 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar11].gfxNumber = iVar12 + 0x100;
      if (bVar13) {
        return;
      }
      DAT_UnitsState.units[uVar11].state.generic = US_IDLEUnk;
      DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
      return;
    }
    if (UVar6 == (US_DEATH_02|US_STAND_UPUnk|US_IDLEUnk)) {
      DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0x10;
      SetRestingForUnit(uVar11);
      return;
    }
    if (UVar6 == 0x6c) {
      DAT_UnitsState.units[uVar11].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
      return;
    }
    if (UVar6 == US_JESTER_ROAM_TO) {
      pbVar2 = &DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown;
      *pbVar2 = *pbVar2 + DAT_UnitsState.units[uVar11].engineerManningSiegeStateRef_checkType;
      if ((char)*pbVar2 < '\0') {
        DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0;
      }
      else if ('\x1f' < (char)DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown) {
        DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0x1f;
      }
      psVar3 = &DAT_UnitsState.units[uVar11].updateTickTracker;
      *psVar3 = *psVar3 + 1;
      if (DAT_UnitsState.units[uVar11].updateTickTracker < 0x11) {
        return;
      }
      DAT_UnitsState.units[uVar11].updateTickTracker = 0;
      DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar11].state = (UnitStateUnion)DAT_UnitsState.units[uVar11].cachedState;
      if ('\0' < (char)DAT_UnitsState.units[uVar11].engineerManningSiegeStateRef_checkType) {
        Map::Units::UnitsState::commitUnitLocation(&DAT_UnitsState,uVar11);
      }
      Map::Buildings::BuildingsState::updateBuildingSignpostCounter
                (&DAT_BuildingsState,(int)DAT_UnitsState.units[uVar11].workplaceBuildingID_1,2);
      return;
    }
    if (UVar6 == US_DISAPPEAR) {
      pbVar2 = &DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown;
      *pbVar2 = *pbVar2 + 1;
      if (' ' < (char)DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown) {
        DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0x20;
      }
      psVar3 = &DAT_UnitsState.units[uVar11].updateTickTracker;
      *psVar3 = *psVar3 + 1;
      if (DAT_UnitsState.units[uVar11].updateTickTracker < 0x21) {
        return;
      }
      DAT_UnitsState.units[uVar11].logicalState = ULS_REMOVE;
      return;
    }
    if (UVar6 == US_DEATH_01) {
      DAT_UnitsState.units[uVar11].facingDirection = 0;
      DAT_UnitsState.units[uVar11].animationSpeed = 2;
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          ANIM_Frames_UnitDeath[DAT_UnitsState.units[uVar11].animationCycleNumber];
      DAT_UnitsState.units[uVar11].animationFrame = iVar12;
      if (iVar12 < 1) {
        DAT_UnitsState.units[uVar11].gfxNumber = 0x128;
        DAT_UnitHasBecomeIdle = 1;
        goto LAB_005672f2;
      }
      iVar12 = iVar12 + 0x110;
    }
    else {
      uVar14 = Map::Units::UnitsState::checkIfCitizenUnitIsAliveBasedOnState(uVar11);
      if ((int)uVar14 == 0) {
        DAT_UnitsState.units[uVar11].state.generic = (UnitStateShort)((ulonglong)uVar14 >> 0x20);
        Map::Units::UnitsState::makeUnitStopWalkingByClearingPathProgressState(uVar11);
        return;
      }
      DAT_UnitsState.units[uVar11].facingDirection = 0;
      DAT_UnitsState.units[uVar11].animationSpeed = 2;
      DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
      iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          ANIM_Frames_UnitDeath[DAT_UnitsState.units[uVar11].animationCycleNumber];
      DAT_UnitsState.units[uVar11].animationFrame = iVar12;
      if (iVar12 < 1) {
        DAT_UnitsState.units[uVar11].gfxNumber = 0x140;
        DAT_UnitHasBecomeIdle = (int)((ulonglong)uVar14 >> 0x20);
        goto LAB_005672f2;
      }
      iVar12 = iVar12 + 0x128;
    }
    bVar13 = DAT_UnitHasBecomeIdle == 0;
    DAT_UnitsState.units[uVar11].gfxNumber = iVar12;
    if (bVar13) {
      return;
    }
LAB_005672f2:
    DAT_UnitsState.units[uVar11].state.generic = US_DISAPPEAR;
    DAT_UnitsState.units[uVar11].updateTickTracker = 0;
    return;
  }
  DAT_UnitsState.units[uVar11].field_0x30_animRelated = 0;
  DAT_UnitsState.units[uVar11].animationSheetFrameOffset = 1;
  psVar3 = &DAT_UnitsState.units[uVar11].updateTickTracker;
  *psVar3 = *psVar3 + 1;
  if (DAT_UnitsState.units[uVar11].updateTickTracker < 0x12d) {
    return;
  }
  DAT_UnitsState.units[uVar11].updateTickTracker = 0;
  DAT_UnitsState.units[uVar11].animationCycleNumber = 0;
  DAT_UnitsState.units[uVar11].state.generic = US_JESTER_ROAM_TO;
  DAT_UnitsState.units[uVar11].disappearFadeAlphaCountdown = 0x20;
  DAT_UnitsState.units[uVar11].engineerManningSiegeStateRef_checkType = 0xfe;
  DAT_UnitsState.units[uVar11].substate = 0;
  iVar12 = Map::Units::UnitsState::selectNewBlessingTarget(&DAT_UnitsState,uVar11);
  iVar9 = Map::Buildings::BuildingsState::findClosestInnBuildingID
                    (&DAT_BuildingsState,DAT_CurrentUnitSlotID);
  uVar11 = DAT_CurrentUnitSlotID;
  bVar10 = (byte)SEC_RNG.currentNumber2 & 7;
  if (iVar12 == 0) {
    if ((1 < bVar10) || (iVar9 == 0)) {
      if (bVar10 < 5) {
                    /* go to the keep */
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].cachedState = 3;
      }
      else {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].cachedState = US_SIT_DOWNUnk;
      }
      goto LAB_00566a00;
    }
  }
  else if ((bVar10 != 0) || (iVar9 == 0)) {
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].cachedState = US_STAND_UPUnk;
    DAT_UnitsState.units[uVar11].targetedUnitID__OR__engineerMannedSiegeEngineRef = (short)iVar12;
    DAT_UnitsState.units[uVar11].
    targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID =
         DAT_UnitsState.units[iVar12].uid;
    goto LAB_00566a00;
  }
  DAT_UnitsState.units[DAT_CurrentUnitSlotID].cachedState = US_AIM_WEAPONUnk;
LAB_00566a00:
  DAT_UnitsState.units[uVar11].resourceToDeposit = 0;
  IncrementAndOptionalUpdateAVValueRelated(uVar11,TRUE);
  DAT_UnitsState.units[uVar11].destinationNeeded = DNE_DESTINATION_NEEDED;
  Map::Units::UnitsState::resetUnitMovementState(&DAT_UnitsState,uVar11);
  return;
}


// ================= _HoldStrong::Global::UpdateMonk @ 00567640 =================

/* WARNING: Enum "DPSEND_EnumInt": Some values do not have unique names */
/* WARNING: Enum "DPERRInt": Some values do not have unique names */
/* WARNING: Enum "MappersEnum": Some values do not have unique names */
/* decompilerscript: committed: 2025-01-30 21:57:43.216000 */

void _HoldStrong::Global::UpdateMonk(void)

{
  int *piVar1;
  byte *pbVar2;
  undefined2 *puVar3;
  char *pcVar4;
  short *psVar5;
  byte bVar6;
  short sVar7;
  BOOLEnum BVar8;
  uint uVar9;
  int extraout_EAX;
  uint uVar10;
  int iVar11;
  int iVar12;
  uint uVar13;
  bool bVar14;
  eSFX sfxOffsetInArray;
  
  uVar9 = DAT_CurrentUnitSlotID;
  iVar12 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
  piVar1 = &DAT_GameState.playerDataArray[iVar12].armySize;
  *piVar1 = *piVar1 + 1;
  iVar11 = 0;
  DAT_UnitsState.units[uVar9].isSelectable_OR_matchTime = 1;
  Map::Units::TribesState::addUnitToNewTribe(&DAT_TribesState,uVar9);
  uVar9 = DAT_CurrentUnitSlotID;
  switch(DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic) {
  case US_DETERMINE_NEXT_STATEUnk:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].stateBasedSpeed = 0;
    if (DAT_UnitsState.units[uVar9].isDisappearingUnk == 0) {
      if (DAT_UnitsState.units[uVar9].goToRallyPoint == 0) {
        if (0 < DAT_GameState.playerDataArray[iVar12].totalEnemyUnitsCount) {
          DAT_UnitsState.units[uVar9].state.generic =
               (DAT_UnitsState.units[uVar9].closestEnemyMicroDistance < 0x191) + US_IDLEUnk;
          return;
        }
        DAT_UnitsState.units[uVar9].state.generic = US_IDLEUnk;
        return;
      }
      DAT_UnitsState.units[uVar9].goToRallyPoint = 0;
      uVar10 = DAT_CurrentUnitSlotID;
      sVar7 = DAT_UnitsState.units[uVar9].workplaceBuildingID_1;
      if (DAT_BuildingsState.buildings[sVar7].buildingType == BT_CATHEDRAL) {
        DAT_UnitsState.units[uVar9].state.generic = 0x69;
        iVar11 = Map::Buildings::BuildingsState::findFreeCathedralAssemblyTile
                           (&DAT_BuildingsState,iVar12,uVar10);
        uVar9 = DAT_BuildingsState.DAT_TempXOffset;
        uVar10 = DAT_BuildingsState.DAT_TempYOffset;
        if (iVar11 == 0) {
          uVar9 = (int)DAT_BuildingsState.buildings[sVar7].buildingEntryX;
          uVar10 = (int)DAT_BuildingsState.buildings[sVar7].buildingEntryY;
        }
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,DAT_CurrentUnitSlotID,uVar9,uVar10,0);
        puVar3 = &DAT_GameState.playerDataArray[iVar12].someCount30;
        *puVar3 = *puVar3 + 1;
        return;
      }
    }
    else {
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
      DAT_UnitsState.units[uVar9].gfxNumber = 1;
      pbVar2 = &DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown;
      *pbVar2 = *pbVar2 - 1;
      if ((char)*pbVar2 < '\0') {
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
        DAT_UnitsState.units[uVar9].isDisappearingUnk = 0;
        return;
      }
    }
    break;
  case US_IDLEUnk:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].seated = 0;
    DAT_UnitsState.units[uVar9].animationSpeed = 2;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar9].field134_0x2ac = 10;
    DAT_UnitsState.units[uVar9].SA = 1;
    if ((DAT_UnitsState.units[uVar9].closestEnemyMicroDistance < 0xc0) &&
       (DAT_GameState.playerDataArray[iVar12].totalEnemyUnitsCount != 0)) {
      DAT_UnitHasBecomeIdle = 1;
    }
    iVar11 = DAT_UnitsState.units[uVar9].animationCycleNumber;
    if ((DAT_UnitsState.units[uVar9].fixedRng & 1) == 0) {
      bVar6 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field69_0x1704[iVar11]
      ;
    }
    else {
      bVar6 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field68_0x16cc[iVar11]
      ;
    }
    iVar11 = (int)(char)bVar6;
    DAT_UnitsState.units[uVar9].animationFrame = iVar11;
    if (iVar11 < 1) {
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      bVar14 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar9].gfxNumber = iVar11 + 400;
      if (bVar14) {
        return;
      }
    }
    uVar10 = DAT_CurrentUnitSlotID;
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
    Map::Units::UnitsState::moveToFreeTileNearby(&DAT_UnitsState,uVar10);
    return;
  case 2:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].seated = 0;
    DAT_UnitsState.units[uVar9].animationSpeed = 3;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar9].field134_0x2ac = 10;
    DAT_UnitsState.units[uVar9].SA = 1;
    iVar11 = DAT_UnitsState.units[uVar9].animationCycleNumber;
    if ((DAT_UnitsState.units[uVar9].fixedRng & 1) == 0) {
      bVar6 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field67_0x16a4[iVar11]
      ;
    }
    else {
      bVar6 = DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.field66_0x166c[iVar11]
      ;
    }
    iVar11 = (int)(char)bVar6;
    DAT_UnitsState.units[uVar9].animationFrame = iVar11;
    if (iVar11 < 1) {
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      bVar14 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar9].gfxNumber = iVar11 + 0x180;
      if (bVar14) {
        return;
      }
    }
    uVar10 = DAT_CurrentUnitSlotID;
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
    Map::Units::UnitsState::moveToFreeTileNearby(&DAT_UnitsState,uVar10);
    return;
  case US_MOVE_TO_DESTINATION:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].stateBasedSpeed = 0;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    if ((DAT_TribesState.tribes[DAT_UnitsState.units[uVar9].tribeID].isRallyingUnk != 0) ||
       (DAT_UnitsState.units[uVar9].movementType_OR_targetUnitID != 0)) {
      DAT_UnitsState.units[uVar9].SA = 1;
    }
    if (DAT_UnitsState.units[uVar9].moveInstructionSpeedDelayTracker == 0) {
      if ((DAT_UnitsState.units[uVar9].movementRunUpTime != 0) ||
         (DAT_UnitsState.units[uVar9].movementType_OR_targetUnitID == 0)) {
        DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
        goto LAB_005678f4;
      }
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x81;
      DAT_UnitsState.units[uVar9].stateBasedSpeed = 1;
    }
    else {
      DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
      if (DAT_UnitsState.units[uVar9].moveInstructionSpeedDelayTracker < 0x47) {
LAB_005678f4:
        DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
      }
      else {
        DAT_UnitsState.units[uVar9].stateBasedSpeed = -1;
        DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
      }
    }
    uVar10 = DAT_CurrentUnitSlotID;
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,DAT_CurrentUnitSlotID)
    ;
    if (BVar8 != FALSE) {
      DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
      DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
      DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
      DAT_UnitsState.units[uVar9].substate = -1;
      if (DAT_TribesState.tribes[DAT_UnitsState.units[uVar9].tribeID].tribeBehaviorType ==
          STBT_0x400) {
        DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
      }
    }
    iVar11 = Map::Units::UnitsState::handleUnitMovementWhenTargetingBuildings
                       (&DAT_UnitsState,uVar10);
    if (0 < iVar11) {
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_MELEE_ATTACK_WALL;
      return;
    }
    break;
  case 0x68:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].stateBasedSpeed = 0;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 0x101;
    return;
  case 0x69:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSheetFrameOffset = 1;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    DAT_UnitsState.units[uVar9].SA = 1;
    DAT_UnitsState.units[uVar9].calculatedMovementSpeed = DAT_UnitsState.units[uVar9].movementSpeed;
    uVar9 = DAT_CurrentUnitSlotID;
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,DAT_CurrentUnitSlotID)
    ;
    if (BVar8 != FALSE) {
      Map::Units::UnitsState::moveToFreeTileNearby(&DAT_UnitsState,uVar9);
      uVar9 = DAT_CurrentUnitSlotID;
      iVar11 = DAT_GameCore.mapTimeInTicks + DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection = 4;
      if ((iVar11 % 0x28 == 0) &&
         (iVar11 = Map::Buildings::BuildingsState::findFreeCathedralAssemblyTile
                             (&DAT_BuildingsState,iVar12,uVar9), iVar11 != 0)) {
        Map::Units::UnitsState::setDestinationForUnit
                  (&DAT_UnitsState,DAT_CurrentUnitSlotID,DAT_BuildingsState.DAT_TempXOffset,
                   DAT_BuildingsState.DAT_TempYOffset,0);
      }
    }
    puVar3 = &DAT_GameState.playerDataArray[iVar12].someCount30;
    *puVar3 = *puVar3 + 1;
    return;
  case US_MELEE_ATTACK:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSpeed = 2;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    if ((DAT_UnitsState.units[uVar9].animationCycleNumberHasJustIncremented != FALSE) &&
       (DAT_UnitsState.units[uVar9].animationCycleNumber == 4)) {
      Audio::SFX::SFXState::playSFXAtLocation
                (&DAT_SFXState,(int)DAT_UnitsState.units[uVar9].x,(int)DAT_UnitsState.units[uVar9].y
                 ,FX_SWISH);
    }
    uVar9 = DAT_CurrentUnitSlotID;
    sVar7 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].substate;
    iVar11 = DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber;
    if ((DAT_UnitsState.units[DAT_CurrentUnitSlotID].fixedRng & 1) == 0) {
      if (sVar7 == 0) {
        iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field70_0x172c[iVar11];
      }
      else if (sVar7 == 1) {
        iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field71_0x1748[iVar11];
      }
      else if (sVar7 == 2) {
        iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field70_0x172c[iVar11];
      }
      else {
        iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                            field72_0x1768[iVar11];
      }
    }
    else if ((sVar7 == 0) || (sVar7 != 1)) {
      iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field70_0x172c[iVar11];
    }
    else {
      iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                          field71_0x1748[iVar11];
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationFrame = iVar11;
    if (iVar11 < 1) {
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      bVar14 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar9].gfxNumber =
           DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0xf9 + iVar11 * 8;
      if (bVar14) {
        return;
      }
    }
    psVar5 = &DAT_UnitsState.units[uVar9].substate;
    *psVar5 = *psVar5 + 1;
    if (3 < DAT_UnitsState.units[uVar9].substate) {
      DAT_UnitsState.units[uVar9].substate = 0;
    }
    uVar10 = DAT_CurrentUnitSlotID;
    DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
    Map::Units::UnitsState::resumeMovementIfNoAttackTarget(&DAT_UnitsState,uVar10);
    return;
  case US_MELEE_ATTACK_WALL:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationSpeed = 3;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    Map::Units::UnitsState::setUnitFacingDirectionForTargetXandY
              (&DAT_UnitsState,uVar9,(int)DAT_UnitsState.units[uVar9].attackAtTileX,
               (int)DAT_UnitsState.units[uVar9].attackAtTileY);
    uVar9 = DAT_CurrentUnitSlotID;
    iVar12 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        field70_0x172c
                        [DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber];
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationFrame = iVar12;
    if (iVar12 < 1) {
      DAT_UnitHasBecomeIdle = 1;
    }
    else {
      bVar14 = DAT_UnitHasBecomeIdle == 0;
      DAT_UnitsState.units[uVar9].gfxNumber =
           DAT_UnitsState.units[uVar9].facingDirectionMapOrientationCorrected + 0xf9 + iVar12 * 8;
      if (bVar14) {
        return;
      }
    }
    uVar9 = Map::TileMapState::getBuildingHurtSFXID
                      (&DAT_TileMapState,DAT_UnitsState.units[uVar9].targetedBuildingTile);
    if (uVar9 == 1) {
      sfxOffsetInArray = FX_ATTACK_WOOD;
    }
    else {
      if (uVar9 != 2) goto LAB_00567b25;
      sfxOffsetInArray = FX_ATTACK_STONE;
    }
    Audio::SFX::SFXState::playSFXAtLocation
              (&DAT_SFXState,(int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].x,
               (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].y,sfxOffsetInArray);
LAB_00567b25:
    uVar9 = DAT_CurrentUnitSlotID;
    pcVar4 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].nextAttackHurtsWall;
    *pcVar4 = *pcVar4 + '\x01';
    if ('\x01' < DAT_UnitsState.units[uVar9].nextAttackHurtsWall) {
      DAT_UnitsState.units[uVar9].nextAttackHurtsWall = '\0';
    }
    uVar10 = DAT_UnitsState.units[uVar9].targetedBuildingTile;
    uVar13 = DAT_TileMapState.LogicLayer[uVar10] & 0x100;
    if (uVar13 == 0) {
      iVar11 = (int)(short)DAT_TileMapState.BuildingLayer[uVar10];
      if (iVar11 < 1) {
        DAT_UnitsState.units[uVar9].state.generic = US_DETERMINE_NEXT_STATEUnk;
        return;
      }
      iVar12 = (-(uint)(DAT_BuildingDefinedData.DAT_IsGateOrTowerArray
                        [(short)DAT_BuildingsState.buildings[iVar11].buildingType] != FALSE) &
               0xffffffef) + 0x14;
    }
    else {
      iVar12 = 4;
    }
    Map::TileMapState::processDamageToBuildingThunk
              (&DAT_TileMapState,uVar10,(int)DAT_UnitsState.units[uVar9].attackAtTileX,
               (int)DAT_UnitsState.units[uVar9].attackAtTileY,iVar12,
               (int)DAT_UnitsState.units[uVar9].nextAttackHurtsWall,
               (int)DAT_UnitsState.units[uVar9].owner,TRUE);
    if (extraout_EAX == 0) {
      iVar12 = (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].owner;
      if (DAT_GameSynchronyState.currentPlayerFullIDArray[iVar12] == -1) {
        if (uVar13 == 0) {
          if (((DAT_BuildingDefinedData.DAT_IsGateOrTowerArray
                [(short)DAT_BuildingsState.buildings[iVar11].buildingType] != FALSE) &&
              (*(int *)((int)DAT_TroopValueState.attackInfo.scaleValuesArray +
                       iVar12 * 0x177bc + -0x1c) + 10 <
               (int)(uint)*(byte *)(*(int *)((int)DAT_TroopValueState.attackInfo.hackValuesArray +
                                            iVar12 * 0x177bc + -0x10) * 0x13a10 + 0x1ee2998 +
                                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetedBuildingTile)
              )) && (iVar11 = Map::Units::TribesState::moveUnitToBehaviorTarget
                                        (&DAT_TribesState,DAT_CurrentUnitSlotID,
                                         (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                                              unknownDigMoatOrWallAttackFlag1015),
                    uVar9 = DAT_CurrentUnitSlotID, iVar11 == 0)) {
            DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
            DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
            return;
          }
        }
        else if ((*(int *)((int)DAT_TroopValueState.attackInfo.scaleValuesArray +
                          iVar12 * 0x177bc + -0x1c) + 0xf <
                  (int)(uint)*(byte *)(*(int *)((int)DAT_TroopValueState.attackInfo.hackValuesArray
                                               + iVar12 * 0x177bc + -0x10) * 0x13a10 + 0x1ee2998 +
                                      DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                                      targetedBuildingTile)) &&
                (iVar11 = Map::Units::UnitsState::setDestinationNearTargetedBuilding
                                    (&DAT_UnitsState,DAT_CurrentUnitSlotID,1), iVar11 != 0)) {
          return;
        }
      }
    }
    else {
      if ((uVar13 != 0) &&
         (iVar11 = Map::Units::UnitsState::setDestinationNearTargetedBuilding
                             (&DAT_UnitsState,DAT_CurrentUnitSlotID,1), iVar11 != 0)) {
        return;
      }
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].targetedBuildingTile = 0;
      iVar11 = Map::Units::TribesState::moveUnitToBehaviorTarget
                         (&DAT_TribesState,uVar9,
                          (int)DAT_UnitsState.units[uVar9].unknownDigMoatOrWallAttackFlag1015);
      uVar9 = DAT_CurrentUnitSlotID;
      if (iVar11 == 0) {
        DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_DETERMINE_NEXT_STATEUnk;
        DAT_UnitsState.units[uVar9].animationCycleNumber = 0;
        return;
      }
    }
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].animationCycleNumber = 0;
    return;
  case 0x6c:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].stateBasedSpeed = 0;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
    return;
  case US_JESTER_ROAM_TO:
    pbVar2 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].disappearFadeAlphaCountdown;
    *pbVar2 = *pbVar2 + DAT_UnitsState.units[DAT_CurrentUnitSlotID].
                        engineerManningSiegeStateRef_checkType;
    if ((char)*pbVar2 < '\0') {
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
    }
    else if ('\x1f' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x1f;
    }
    psVar5 = &DAT_UnitsState.units[uVar9].updateTickTracker;
    *psVar5 = *psVar5 + 1;
    if (0x20 < DAT_UnitsState.units[uVar9].updateTickTracker) {
      DAT_UnitsState.units[uVar9].updateTickTracker = 0;
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0;
      DAT_UnitsState.units[uVar9].state = (UnitStateUnion)DAT_UnitsState.units[uVar9].cachedState;
      bVar6 = DAT_UnitsState.units[uVar9].engineerManningSiegeStateRef_checkType;
      if ((char)bVar6 < '\0') {
        if (DAT_UnitsState.units[uVar9].isDisappearingUnk != 0) {
          Map::Buildings::BuildingsState::prepareCampgroundCoords(&DAT_BuildingsState,iVar12);
          Map::Units::UnitsState::setDestinationForUnit
                    (&DAT_UnitsState,DAT_CurrentUnitSlotID,DAT_BuildingsState.DAT_TempXOffset,
                     DAT_BuildingsState.DAT_TempYOffset,0);
          return;
        }
      }
      else if (('\0' < (char)bVar6) && (DAT_UnitsState.units[uVar9].isDisappearingUnk != 0)) {
        DAT_UnitsState.units[uVar9].logicalState = ULS_TRANSITIONING;
        DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
        return;
      }
    }
    break;
  case US_DISAPPEAR:
    pbVar2 = &DAT_UnitsState.units[DAT_CurrentUnitSlotID].disappearFadeAlphaCountdown;
    *pbVar2 = *pbVar2 + 1;
    if (' ' < (char)DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown) {
      DAT_UnitsState.units[uVar9].disappearFadeAlphaCountdown = 0x20;
      DAT_UnitsState.units[uVar9].logicalState = ULS_REMOVE;
      if (DAT_UnitsState.units[uVar9].killedFlagUnk == 0) {
        Game::GameStateStructures::processUnitLossStatistic
                  (&DAT_GameState,iVar12,DAT_CurrentUnitSlotID);
        if (iVar12 == DAT_GameSynchronyState.currentPlayerSlotID) {
          piVar1 = DAT_GameState.mapAndTime.emenyHitArray +
                   DAT_UnitsState.units[DAT_CurrentUnitSlotID].lastEncounteredEnemyPlayerID + -9;
          *piVar1 = *piVar1 + 1;
          return;
        }
        if (DAT_UnitsState.units[DAT_CurrentUnitSlotID].lastEncounteredEnemyPlayerID ==
            DAT_GameSynchronyState.currentPlayerSlotID) {
          piVar1 = DAT_GameState.mapAndTime.emenyHitArray + iVar12;
          *piVar1 = *piVar1 + 1;
        }
      }
    }
    break;
  case US_DEATH_01:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection = 0;
    DAT_UnitsState.units[uVar9].animationSpeed = 2;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        ANIM_Worker_Shared1[DAT_UnitsState.units[uVar9].animationCycleNumber];
    DAT_UnitsState.units[uVar9].animationFrame = iVar11;
    if (iVar11 < 1) {
      DAT_UnitsState.units[uVar9].gfxNumber = 0x1b8;
      DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
      DAT_UnitHasBecomeIdle = 1;
      return;
    }
    iVar11 = iVar11 + 0x1a0;
    goto LAB_00567fe6;
  case US_DEATH_02:
  case US_STONE_DEATH_01:
  case US_STONE_DEATH_02:
  case US_STONE_DEATH_03:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection = 0;
    DAT_UnitsState.units[uVar9].animationSpeed = 2;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        ANIM_Worker_Shared1[DAT_UnitsState.units[uVar9].animationCycleNumber];
    DAT_UnitsState.units[uVar9].animationFrame = iVar11;
    if (iVar11 < 1) {
      DAT_UnitsState.units[uVar9].gfxNumber = 0x1e8;
      DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
      DAT_UnitHasBecomeIdle = 1;
      return;
    }
    iVar11 = iVar11 + 0x1d0;
    goto LAB_00567fe6;
  case US_DEATH_03:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].facingDirection = 0;
    DAT_UnitsState.units[uVar9].animationSpeed = 2;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    iVar11 = (int)(char)DAT_UnitPropertiesDefinedData.ANIM_Frames_Shared_UnitClimbingUp.
                        ANIM_Worker_Shared1[DAT_UnitsState.units[uVar9].animationCycleNumber];
    DAT_UnitsState.units[uVar9].animationFrame = iVar11;
    if (iVar11 < 1) {
      DAT_UnitsState.units[uVar9].gfxNumber = 0x1d0;
      DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
      DAT_UnitHasBecomeIdle = 1;
      return;
    }
    iVar11 = iVar11 + 0x1b8;
LAB_00567fe6:
    bVar14 = DAT_UnitHasBecomeIdle != 0;
    DAT_UnitsState.units[uVar9].gfxNumber = iVar11;
    if (bVar14) {
      DAT_UnitsState.units[uVar9].state.generic = US_DISAPPEAR;
      return;
    }
    break;
  case US_APPEAR:
    DAT_UnitsState.units[DAT_CurrentUnitSlotID].stateBasedSpeed = 0;
    DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0x10;
    sVar7 = DAT_UnitsState.units[uVar9].moveInstructionSpeedDelayTracker;
    DAT_UnitsState.units[uVar9].animationSheetFrameOffset = 1;
    if ((sVar7 == 0) || (DAT_UnitsState.units[uVar9].moveInstructionSpeedDelayTracker < 0x47)) {
      DAT_UnitsState.units[uVar9].stateBasedSpeed = 0;
    }
    else {
      DAT_UnitsState.units[uVar9].stateBasedSpeed = -1;
      DAT_UnitsState.units[uVar9].field_0x30_animRelated = 0;
    }
    uVar10 = DAT_CurrentUnitSlotID;
    BVar8 = Map::Units::UnitsState::hasUnitReachedDestination(&DAT_UnitsState,DAT_CurrentUnitSlotID)
    ;
    if (BVar8 != FALSE) {
      iVar11 = DAT_UnitsState.units[uVar9].
               targetedUnitUIDUnk_OR_someAppearTileUnk_OR_buildingUID_OR_pitchDitchUID_OR_entityUID;
      Map::Units::UnitsState::setPositionOfUnit
                (&DAT_UnitsState,uVar10,
                 iVar11 - DAT_ViewportRenderState.translationMatrix
                          [DAT_ViewportRenderState.tileTranslationMatrix_YComponent[iVar11]].
                          addXgetTile,
                 (int)DAT_ViewportRenderState.tileTranslationMatrix_YComponent[iVar11],
                 (uint)DAT_TileMapState.HeightLayer[iVar11]);
      Map::Units::UnitsState::setDestinationForUnit
                (&DAT_UnitsState,DAT_CurrentUnitSlotID,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].plannedDestinationX,
                 (int)DAT_UnitsState.units[DAT_CurrentUnitSlotID].plannedDestinationY,0);
      uVar9 = DAT_CurrentUnitSlotID;
      DAT_UnitsState.units[DAT_CurrentUnitSlotID].state.generic = US_MOVE_TO_DESTINATION;
      DAT_UnitsState.units[uVar9].fadeType = 1;
      DAT_UnitsState.units[uVar9].fadeCounter = 0;
      return;
    }
  }
  return;
}

